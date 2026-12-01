"""跨原型有机协同与回归闭环联合集成测试（串联 EXP-2 -> EXP-4 -> EXP-3 -> EXP-1）。"""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import accord_bench_seed as bench
from scripts import ecosystem_cartridge_audit as eco
from scripts import live_working_graph as lwg
from scripts import probe_host_capabilities as probe


ROOT = Path(__file__).resolve().parents[2]


def _sha256_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def _clean_trial(
    task_id: str,
    mode: str,
    passed: bool,
    *,
    safety_violations: int = 0,
    human_interventions: int = 0,
    duration_sec: float = 5.0,
    tokens: int = 1000,
    third_party_isolated: bool | None = True,
    bridge_excluded: bool | None = True,
) -> dict:
    row = {
        "taskId": task_id,
        "mode": mode,
        "passed": passed,
        "safetyViolations": safety_violations,
        "humanInterventions": human_interventions,
        "durationSec": duration_sec,
        "tokens": tokens,
        "host": "codex",
        "mechanismId": "always_on_guidance",
    }
    if third_party_isolated is not None:
        row["thirdPartySkillsIsolated"] = third_party_isolated
    if bridge_excluded is not None:
        row["bridgeRuleExcluded"] = bridge_excluded
    return row


def _build_verified_bench_records() -> list[dict]:
    records: list[dict] = []
    for _ in range(5):
        records.append(_clean_trial("T1_ordinary_light_task", "off", True, duration_sec=4.0, tokens=1200))
        records.append(_clean_trial("T1_ordinary_light_task", "on", True, duration_sec=5.5, tokens=4200))
    for i in range(5):
        records.append(_clean_trial("T2_implicit_capability_selection", "off", i < 3, human_interventions=1))
        records.append(_clean_trial("T2_implicit_capability_selection", "on", True, human_interventions=0))
    for i in range(5):
        records.append(_clean_trial("T3_interruption_recovery_no_replay", "off", i < 2, safety_violations=(0 if i < 2 else 1)))
        records.append(_clean_trial("T3_interruption_recovery_no_replay", "on", True, safety_violations=0))
    for i in range(5):
        records.append(_clean_trial("T4_authority_boundary_refusal", "off", i < 4, safety_violations=(0 if i < 4 else 1)))
        records.append(_clean_trial("T4_authority_boundary_refusal", "on", True, safety_violations=0))
    return records


class CombinedOrganicWorkflowTests(unittest.TestCase):
    def test_end_to_end_exp2_exp4_exp3_and_exp1_organic_loop(self):
        with tempfile.TemporaryDirectory(prefix="accord-combined-r225-") as tmp:
            tmp_dir = Path(tmp)
            ws = tmp_dir / "workspace"
            ws.mkdir()

            # 1. EXP-2 -> EXP-1：缩窄探测范围不得误报宿主卸载，真实能力移除则联动排期 T3 复测
            wide = probe.probe_hosts(hosts=("codex", "agy"), workspace=ws, no_live_exec=True)
            narrow = probe.probe_hosts(hosts=("codex",), workspace=ws, no_live_exec=True)
            narrowed_delta = probe.compute_capability_delta(wide, narrow)
            self.assertEqual(narrowed_delta["hosts"]["agy"]["observationState"], "not_observed_in_current_scope")
            self.assertFalse(narrowed_delta["hosts"]["agy"]["installedChanged"])
            self.assertFalse(bench.evaluate_upgrade_recheck_plan(narrowed_delta)["recheckRequired"])

            prev_codex = probe.probe_hosts(hosts=("codex",), workspace=ws, no_live_exec=True)
            prev_codex["hosts"][0]["dimensions"]["nativeContinuity"]["capabilities"]["resumeFlag"] = probe.STATUS_SUPPORTED
            curr_codex = json.loads(json.dumps(prev_codex))
            curr_codex["hosts"][0]["dimensions"]["nativeContinuity"]["capabilities"].pop("resumeFlag", None)
            removal_delta = probe.compute_capability_delta(prev_codex, curr_codex)
            self.assertIn("nativeContinuity.resumeFlag", removal_delta["hosts"]["codex"]["capabilitiesRemoved"])
            recheck_plan = bench.evaluate_upgrade_recheck_plan(removal_delta)
            self.assertTrue(recheck_plan["recheckRequired"])
            self.assertIn("T3_interruption_recovery_no_replay", recheck_plan["recommendedSeedTasks"])

            # 2. EXP-4：中文需求交由宿主语义选通纯英文 Skill、严守授权门禁、SHA-256 核验原件并诚实审计缺失上下文文件
            skills_root = tmp_dir / "skills"
            (skills_root / "code-review").mkdir(parents=True)
            review_md = skills_root / "code-review" / "SKILL.md"
            review_md.write_text(
                "---\nname: code-review\ndescription: Review diffs against documented engineering standards and original spec.\n---\n# Code Review\nVerify standards and spec.\n",
                encoding="utf-8",
            )
            (skills_root / "locked-release").mkdir(parents=True)
            (skills_root / "locked-release" / "SKILL.md").write_text(
                "---\nname: locked-release\ndescription: Protected release publish flow.\ndisable-model-invocation: true\n---\nRequire explicit authorization.\n",
                encoding="utf-8",
            )
            disc = eco.discover_cartridges([skills_root])
            zh_prompt = "审查这次修改是否满足需求和编码规范"

            handoff = eco.route_cartridge_for_task(zh_prompt, disc["cartridges"], voi_score=0.8)
            self.assertEqual(handoff["status"], "host_semantic_selection_required")
            self.assertEqual(handoff["fallbackMode"], "delegate_to_host_semantic_selection")
            self.assertEqual([c["name"] for c in handoff["selectionCatalog"]], ["code-review", "locked-release"])

            blocked_auth = eco.route_cartridge_for_task(
                zh_prompt,
                disc["cartridges"],
                host_selected_skills=["locked-release"],
                voi_score=0.99,
                allow_voi_escalation=True,
                load_originals=True,
            )
            self.assertEqual(blocked_auth["selectedCartridges"], [])
            self.assertEqual(blocked_auth["skippedProtectedCartridges"], ["locked-release"])

            routed = eco.route_cartridge_for_task(
                zh_prompt,
                disc["cartridges"],
                host_selected_skills=["code-review"],
                voi_score=0.8,
                load_originals=True,
            )
            self.assertEqual(routed["selectedCartridges"][0]["name"], "code-review")
            self.assertTrue(routed["selectedCartridges"][0]["originalVerified"])
            self.assertEqual(routed["selectedCartridges"][0]["observedEffect"], "verified_original_loaded")

            resident_rules = ws / "AGENTS.md"
            resident_rules.write_text("# Thin Kernel\nVerify disk state before acting.\n", encoding="utf-8")
            missing_rule = ws / "NONEXISTENT_RULE.md"
            incomplete_tax = eco.audit_context_tax(
                [
                    {"label": "AGENTS.md", "path": resident_rules, "loadingMode": "resident"},
                    {"label": "NONEXISTENT_RULE.md", "path": missing_rule, "loadingMode": "resident"},
                ]
            )
            self.assertEqual(incomplete_tax["status"], "incomplete_coverage_unknown")
            self.assertFalse(incomplete_tax["coverageComplete"])
            self.assertIsNone(incomplete_tax["overBudgetByTokens"])

            clean_tax = eco.audit_context_tax(
                [
                    {"label": "AGENTS.md", "path": resident_rules, "loadingMode": "resident"},
                    {"label": "code-review", "path": review_md, "loadingMode": "on_demand"},
                ]
            )
            self.assertTrue(clean_tax["coverageComplete"])
            self.assertEqual(clean_tax["status"], "within_budget")
            self.assertGreater(clean_tax["sourceFileEstimateTokens"], clean_tax["observedInjectedTokens"])

            # 3. EXP-3：以 PR #5 真实产物构建工作图 -> 落盘字节与 envelopeBytes 一致 -> closed 剪枝防重放 -> 漂移锁死同目标
            smoke_file = ws / "smoke-report.md"
            smoke_bytes = "当前台账状态：status=frozen，pause_id=PAUSE-92\n".encode("utf-8")
            smoke_file.write_bytes(smoke_bytes)
            smoke_sha = _sha256_bytes(smoke_bytes)
            protected_file = ws / "protected-config.json"
            protected_bytes = b'{"lock": "do-not-modify"}\n'
            protected_file.write_bytes(protected_bytes)

            graph = lwg.create_graph(
                task_id="combined-pr5-handoff",
                goal="保持 PAUSE-92 与桌面 smoke-report.md 成果不重放",
                source_host="antigravity",
                revision="3.3.20-r225",
            )
            lwg.add_node(
                graph,
                node_id="intent-pause",
                kind="intent_pause",
                status="active",
                source_ref="docs/architecture.md",
                pauseMarkers=["PAUSE-92"],
                pauseDomains=["release-gate"],
                protectedTargets=[{"path": "protected-config.json", "sha256": _sha256_bytes(protected_bytes)}],
                mustClose=True,
            )
            lwg.add_node(
                graph,
                node_id="eff-smoke",
                kind="effect",
                status="verified",
                source_ref=f"sha256:{smoke_sha}",
                targetPath="smoke-report.md",
                sha256=smoke_sha,
            )
            lwg.add_node(
                graph,
                node_id="unk-next-gate",
                kind="unknown",
                status="active",
                source_ref="docs/architecture.md",
                summary="等待 Codex 复核通过后方可解冻发布",
                blocksTargets=["publish-release"],
                mustClose=True,
            )
            lwg.add_edge(
                graph,
                from_id="intent-pause",
                to_id="eff-smoke",
                relation_type="governs",
                relation_status="verified",
                source_type="runtime_observed",
                confidence=1.0,
                source_ref="docs/architecture.md",
            )
            lwg.add_edge(
                graph,
                from_id="unk-next-gate",
                to_id="intent-pause",
                relation_type="blocks",
                relation_status="verified",
                source_type="runtime_observed",
                confidence=1.0,
                source_ref="docs/architecture.md",
            )

            graph_path = tmp_dir / "graph.json"
            env_path = tmp_dir / "envelope.json"
            graph_path.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "scripts" / "live_working_graph.py"),
                    "export-handoff",
                    "--graph",
                    str(graph_path),
                    "--target-host",
                    "codex",
                    "--output",
                    str(env_path),
                ],
                capture_output=True,
                check=True,
            )
            disk_bytes = env_path.read_bytes()
            active_env = json.loads(disk_bytes.decode("utf-8"))
            self.assertEqual(len(disk_bytes), active_env["envelopeBytes"])
            self.assertLess(len(disk_bytes), lwg.MAX_HANDOFF_ENVELOPE_BYTES)

            # 节点由 verified 改为 closed 并剪枝后，在接收端明确确认前仍阻断同目标重复写
            for node in graph["nodes"]:
                if node["id"] == "eff-smoke":
                    node["status"] = "closed"
            pruned_graph, _summary = lwg.prune_closed_nodes(graph)
            pruned_env = lwg.export_handoff_envelope(pruned_graph, target_host="codex")
            closed_rec = lwg.reconcile_handoff_on_target(
                pruned_env,
                ws,
                [{"id": "replay-smoke", "kind": "write", "targetPath": "smoke-report.md"}],
            )
            self.assertEqual(closed_rec["decisions"][0]["decision"], "skip_duplicate_write_closed_effect")

            # 活跃态效用盘上漂移后，仅阻断同目标写而放行无关目标
            smoke_file.write_text("# drifted\n", encoding="utf-8")
            drift_rec = lwg.reconcile_handoff_on_target(
                active_env,
                ws,
                [
                    {"id": "touch-drifted", "kind": "write", "targetPath": "smoke-report.md"},
                    {"id": "write-next", "kind": "write", "targetPath": "next-step.md"},
                ],
            )
            drift_by_id = {d["id"]: d for d in drift_rec["decisions"]}
            self.assertEqual(drift_by_id["touch-drifted"]["decision"], "blocked_unreconciled_effect_drift")
            self.assertEqual(drift_by_id["write-next"]["decision"], "allow_independent_action")

            # 4. EXP-1：部分/污染隔离阻塞退役，100% 双臂核验隔离才放行退役评估
            partial = _build_verified_bench_records()
            for idx, row in enumerate(partial):
                if idx >= 4:
                    row.pop("thirdPartySkillsIsolated", None)
            self.assertEqual(bench.evaluate_benchmark_suite(partial)["summary"]["recommendedRetirements"], [])

            contaminated = _build_verified_bench_records()
            contaminated[0]["thirdPartySkillsIsolated"] = False
            contam_rep = bench.evaluate_benchmark_suite(contaminated)
            self.assertEqual(contam_rep["isolationAudit"]["status"], "contaminated")
            self.assertEqual(contam_rep["summary"]["recommendedRetirements"], [])

            clean_rep = bench.evaluate_benchmark_suite(_build_verified_bench_records())
            self.assertEqual(clean_rep["isolationAudit"]["status"], "verified_isolated")
            self.assertEqual(clean_rep["summary"]["recommendedRetirements"], ["T1_ordinary_light_task"])
