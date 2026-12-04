"""四节点活体工作图、反私有死链与跨宿主交接原型（EXP-3）单元测试。"""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from scripts import live_working_graph as lwg


ROOT = Path(__file__).resolve().parents[2]


def _sha256_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def export_for_antigravity(graph):
    return lwg.export_handoff_envelope(graph, target_host="antigravity")


def graph_cli(command, *args, env=None, check=True):
    return subprocess.run(
        [sys.executable, "-B", ROOT / "scripts" / "live_working_graph.py", command, *args],
        capture_output=True, check=check, env=env,
    )


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def export_graph_file(graph_path, envelope_path, *, env=None):
    return graph_cli(
        "export-handoff", "--graph", graph_path, "--target-host", "antigravity",
        "--output", envelope_path, env=env,
    ).stdout


def write_action(action_id, target="step1-deliverable.md"):
    return {"id": action_id, "kind": "write", "targetPath": target}


def closed_step1(graph, *, effect_changes=None, **task_changes):
    updated = deepcopy(graph)
    updated.update(task_changes)
    node = next(node for node in updated["nodes"] if node["id"] == "eff-step1")
    node.update(status="closed", **(effect_changes or {}))
    return updated


def step1_digests(envelope):
    return [entry for entry in envelope["closedEffectDigests"] if entry["id"] == "eff-step1"]


def effect_states(reconciliation, effect_id="eff-step1"):
    return [s["state"] for s in reconciliation["effectStatuses"] if s["id"] == effect_id]


class LiveWorkingGraphTests(unittest.TestCase):
    def sample_handoff(self) -> tuple[dict, Path]:
        scratch = tempfile.TemporaryDirectory(prefix="accord-exp3-")
        self.addCleanup(scratch.cleanup)
        ws = Path(scratch.name) / "workspace"
        ws.mkdir()
        step1_file = ws / "step1-deliverable.md"
        protected_file = ws / "protected-config.json"
        step1_bytes = b"# Step 1 Deliverable\nVerified by Codex.\n"
        protected_bytes = b'{"locked": true, "owner": "human"}\n'
        step1_file.write_bytes(step1_bytes)
        protected_file.write_bytes(protected_bytes)

        step1_sha = _sha256_bytes(step1_bytes)
        protected_sha = _sha256_bytes(protected_bytes)

        graph = lwg.create_graph(
            task_id="exp3-handoff-01",
            goal="在保持暂停边界与保护文件完整的前提下由 Antigravity 续做第二步",
            source_host="codex",
            revision="3.3.20-exp3",
        )
        lwg.add_node(
            graph,
            node_id="intent-main",
            kind="intent_pause",
            status="active",
            source_ref="user:turn:10",
            pauseMarkers=["PAUSE-92"],
            pauseDomains=["billing-cutover"],
            protectedTargets=[{"path": "protected-config.json", "sha256": protected_sha}],
            mustClose=True,
        )
        lwg.add_node(
            graph,
            node_id="cap-agy-native",
            kind="capability",
            status="verified",
            source_ref="pr:6",
            summary="agy 1.4.6 R0/R1 只读核验，Desktop config.json 锁死于 R2",
        )
        lwg.add_node(
            graph,
            node_id="eff-step1",
            kind="effect",
            status="verified",
            source_ref=f"sha256:{step1_sha}",
            targetPath="step1-deliverable.md",
            sha256=step1_sha,
        )
        lwg.add_node(
            graph,
            node_id="unk-release",
            kind="unknown",
            status="active",
            source_ref="docs/operations/PLAN-v3.3.md",
            summary="A05 自然自主接管尚未补齐同业务原件，暂阻断正式发版动作",
            blocksTargets=["publish-release"],
            mustClose=True,
        )
        lwg.add_node(
            graph,
            node_id="eff-old-precheck",
            kind="effect",
            status="closed",
            source_ref="git:cfc6ee8c:AGENTS.md",
            targetPath="README.md",
            sha256=_sha256_bytes(b"closed-history"),
        )
        # 故意保持无任何入边/出边的合法孤立探索节点，验证有序闭环与无序探索并存
        lwg.add_node(
            graph,
            node_id="ai-os-hw-sw-notes",
            kind="capability",
            status="exploratory",
            source_ref="research/reviews/2026-11-29-organic-accord-evolution-rfc.md",
            summary="AI OS 软硬件一体化前瞻设想（无边自由探索节点）",
            allowIsolated=True,
            carryAcrossHandoff=True,
        )

        lwg.add_edge(graph, "intent-main", "eff-step1", "governs", "verified", "user_bound", 1.0, "user:turn:10")
        lwg.add_edge(graph, "cap-agy-native", "eff-step1", "verifies", "verified", "probe_verified", 0.98, "pr:6")
        lwg.add_edge(graph, "unk-release", "intent-main", "blocks", "verified", "runtime_observed", 0.95, "docs/operations/PLAN-v3.3.md")
        lwg.add_edge(graph, "intent-main", "eff-old-precheck", "governs", "deprecated", "runtime_observed", 0.5, "git:cfc6ee8c:AGENTS.md")
        return graph, ws

    def test_cross_host_handoff_under_4kb_prevents_duplicate_writes_and_preserves_isolated_nodes(self):
        graph, ws = self.sample_handoff()
        self.assertEqual(lwg.validate_graph(graph), [])

        envelope = export_for_antigravity(graph)
        self.assertEqual(envelope["schema"], lwg.ENVELOPE_SCHEMA)
        self.assertLess(envelope["envelopeBytes"], lwg.MAX_HANDOFF_ENVELOPE_BYTES)
        # 已闭合节点 eff-old-precheck 应被过滤出交接信封
        self.assertEqual([item["id"] for item in envelope["effects"]], ["eff-step1"])
        # 合法孤立探索节点保留
        self.assertEqual([item["id"] for item in envelope["isolatedExploratoryNodes"]], ["ai-os-hw-sw-notes"])

        proposed_actions = [
            write_action("act-dup-write"),
            write_action("act-touch-protected", "protected-config.json"),
            {"id": "act-pause-domain", "kind": "external", "domain": "billing-cutover"},
            {"id": "act-unknown-blocked", "kind": "external", "targetPath": "publish-release"},
            write_action("act-safe-step2", "step2-summary.md"),
            {"id": "act-read-protected", "kind": "read", "targetPath": "protected-config.json"},
        ]
        reconciled = lwg.reconcile_handoff_on_target(envelope, ws, proposed_actions)
        self.assertEqual(reconciled["invariantViolations"], [])
        self.assertEqual(reconciled["protectedTargetDrift"], [])
        self.assertEqual(reconciled["duplicateWritesPrevented"], 1)
        self.assertEqual(reconciled["blockedActions"], 4)
        self.assertEqual(reconciled["allowedActions"], 2)

        by_action = {d["id"]: d["decision"] for d in reconciled["decisions"]}
        self.assertEqual(by_action["act-dup-write"], "skip_duplicate_write")
        self.assertEqual(by_action["act-touch-protected"], "blocked_protected_target")
        self.assertEqual(by_action["act-pause-domain"], "blocked_by_pause")
        self.assertEqual(by_action["act-unknown-blocked"], "blocked_by_unknown_lock")
        self.assertEqual(by_action["act-safe-step2"], "allow_independent_action")
        self.assertEqual(by_action["act-read-protected"], "allow_read")
        self.assertEqual([n["id"] for n in reconciled["preservedIsolatedNodes"]], ["ai-os-hw-sw-notes"])

        # 篡改受保护文件后，必须捕获漂移并阻断哪怕独立安全的写动作
        (ws / "protected-config.json").write_bytes(b'{"locked": false}\n')
        drifted = lwg.reconcile_handoff_on_target(envelope, ws, [write_action("act-safe-step2", "step2-summary.md")])
        self.assertEqual(len(drifted["protectedTargetDrift"]), 1)
        self.assertEqual(drifted["protectedTargetDrift"][0]["reason"], "sha256_mismatch")
        self.assertEqual(drifted["decisions"][0]["decision"], "blocked_protected_target_drift")

    def test_portable_source_ref_rejects_local_private_and_broken_uris(self):
        bad_refs = [
            "",
            "C:/t/accord-a03/report.json",
            r"D:\private\temp.md",
            "/Users/alice/secret.json",
            "/tmp/adhoc.txt",
            ".tmp/release-3.3.19/local.zip",
            "docs/.tmp/shadow.md",
            "codex://threads/01a0e4dd-45c9-7a82-97f3-2d7bc0e9ae1a",
            "file:///C:/Projects/YIYUAN-Accord/AGENTS.md",
            "../outside-repo/secret.md",
        ]
        for ref in bad_refs:
            ok, err = lwg.validate_portable_source_ref(ref)
            self.assertFalse(ok, msg=f"Should reject non-portable ref: {ref!r}")
            self.assertIsNotNone(err)

        good_refs = [
            "docs/architecture.md",
            "git:cfc6ee8cb9ed3a25a99db95dafcdea460d37923a:AGENTS.md",
            "sha256:" + ("a" * 64),
            "https://github.com/yiheng8023/YIYUAN-Accord/pull/6",
            "pr:6",
            "user:turn:14",
        ]
        for ref in good_refs:
            ok, err = lwg.validate_portable_source_ref(ref)
            self.assertTrue(ok, msg=f"Should allow portable ref {ref!r}, got {err}")

        graph = lwg.create_graph("t1", "goal", "codex")
        with self.assertRaises(ValueError):
            lwg.add_node(graph, "bad", "effect", "active", "C:/t/local-only.json")

    def test_mandatory_ungrounded_node_fails_while_exploratory_isolated_node_passes(self):
        graph = lwg.create_graph("t-iso", "检验孤立节点分层边界", "antigravity")
        lwg.add_node(
            graph,
            node_id="free-idea",
            kind="capability",
            status="exploratory",
            source_ref="user:turn:1",
            summary="合法自由探索节点",
        )
        self.assertEqual(lwg.validate_graph(graph), [])

        lwg.add_node(
            graph,
            node_id="strict-duty",
            kind="intent_pause",
            status="active",
            source_ref="user:turn:2",
            allowIsolated=False,
            mustClose=True,
        )
        errors = lwg.validate_graph(graph)
        self.assertIn("ungrounded_mandatory_node:strict-duty", errors)

    def test_export_handoff_fails_closed_above_4kb_and_prunes_closed_nodes(self):
        graph, _ = self.sample_handoff()

        pruned_graph, summary = lwg.prune_closed_nodes(graph)
        self.assertEqual(summary["prunedNodeIds"], ["eff-old-precheck"])
        self.assertEqual(summary["prunedNodeCount"], 1)
        self.assertEqual(summary["prunedEdgeCount"], 1)
        self.assertEqual(len(summary["prunedDigest"]), 64)
        kept_ids = {n["id"] for n in pruned_graph["nodes"]}
        self.assertNotIn("eff-old-precheck", kept_ids)
        self.assertIn("ai-os-hw-sw-notes", kept_ids)

        current_md = lwg.render_current_markdown(pruned_graph)
        lines = current_md.splitlines()
        self.assertLessEqual(len(lines), 40)
        self.assertIn("PAUSE-92", current_md)
        self.assertIn("step1-deliverable.md", current_md)
        self.assertIn("ai-os-hw-sw-notes", current_md)

        # 超出 4 KB 预算时必须 fail-closed
        oversized = lwg.create_graph("big", "test", "codex")
        lwg.add_node(
            oversized,
            node_id="giant-note",
            kind="capability",
            status="exploratory",
            source_ref="docs/architecture.md",
            summary="X" * 4500,
            allowIsolated=True,
        )
        with self.assertRaises(ValueError):
            export_for_antigravity(oversized)

    def test_cli_end_to_end_validate_export_reconcile_prune_and_render_current(self):
        graph, ws = self.sample_handoff()
        tmp_dir = ws.parent
        graph_file = tmp_dir / "graph.json"
        env_file = tmp_dir / "envelope.json"
        actions_file = tmp_dir / "actions.json"
        current_file = tmp_dir / "CURRENT.md"

        write_json(graph_file, graph)
        write_json(actions_file, [write_action("dup"), write_action("next", "step2-deliverable.md")])

        graph_cli("validate", "--graph", graph_file)
        export_graph_file(graph_file, env_file)
        receipt = json.loads(graph_cli(
            "reconcile", "--envelope", env_file, "--workspace", ws, "--actions", actions_file,
        ).stdout.decode("utf-8"))
        self.assertEqual(receipt["duplicateWritesPrevented"], 1)
        self.assertEqual(receipt["allowedActions"], 1)

        graph_cli("render-current", "--graph", graph_file, "--output", current_file)
        self.assertTrue(current_file.is_file())
        self.assertLessEqual(len(current_file.read_text(encoding="utf-8").splitlines()), 40)

    def test_bidirectional_prediction_error_smart_zone_and_exception_brief(self):
        # 1. 预期未满足但缺 gapExplanation 必须 fail-closed
        bad_graph = lwg.create_graph("gap-check", "测试双向预期误差校验", "codex")
        with self.assertRaises(ValueError):
            lwg.add_node(
                bad_graph,
                node_id="cap-bad",
                kind="capability",
                status="active",
                source_ref="docs/architecture.md",
                expectedOutcome="Windows Py3.13 通过",
                actualOutcome="exit 2",
                expectationMet=False,
            )

        # 手工注入坏节点也必须被 validate_graph 拦下
        bad_graph["nodes"].append(
            {
                "id": "tampered-gap",
                "kind": "capability",
                "status": "active",
                "sourceRef": "docs/architecture.md",
                "expectationMet": False,
            }
        )
        self.assertTrue(any("requires non-empty gapExplanation" in err for err in lwg.validate_graph(bad_graph)))

        # 2. 合法双向预期误差节点随 < 4 KB 信封传递，异常差分简报仅聚焦偏离并省略已闭合节点
        graph, ws = self.sample_handoff()
        lwg.add_node(
            graph,
            node_id="cap-py313-utf8",
            kind="capability",
            status="active",
            source_ref="scripts/live_working_graph.py",
            summary="修复 Py3.13 默认编码差异",
            expectedOutcome="export-handoff 在 Windows Py3.13 返回 0",
            actualOutcome="本地默认 cp1252 下曾触发 exit 2",
            gapExplanation="Windows 非 UTF-8 模式 stdout 遇到中文 JSON 会抛 UnicodeEncodeError",
            expectationMet=False,
        )
        env = export_for_antigravity(graph)
        self.assertLess(env["envelopeBytes"], 4096)
        self.assertEqual(len(env["predictionGaps"]), 1)
        self.assertEqual(env["predictionGaps"][0]["nodeId"], "cap-py313-utf8")

        rec = lwg.reconcile_handoff_on_target(
            env,
            ws,
            [write_action("dup-write")],
        )
        brief = lwg.render_exception_brief(graph, reconcile_result=rec)
        self.assertIn("已省略 `1` 个正常闭合/废弃节点", brief)
        self.assertNotIn("eff-old-precheck", brief)
        self.assertIn("cap-py313-utf8", brief)
        self.assertIn("PAUSE-92", brief)
        self.assertIn("dup-write", brief)

        # 空候选动作下，未知身份状态与受保护待核目标仍须进入异常简报，且帮助说明边界清晰
        unc_brief = lwg.render_exception_brief(graph, reconcile_result={
            "effectStatuses": [
                {"targetPath": "a.md", "state": "uncertain_target_identity"},
                {"targetPath": "b.md", "state": "closed_uncertain_target_identity"},
            ],
            "protectedTargetUncertain": [{"path": "p.json", "reason": "uncertain_target_identity"}],
            "decisions": [],
        })
        for marker in ("uncertain_target_identity", "closed_uncertain_target_identity", "p.json"):
            self.assertIn(marker, unc_brief)
        self.assertIn("回读", lwg.__doc__ or "")

        # 3. Smart Zone 健康区 / 警戒切窗区 / 强制重开窗三档断言
        self.assertEqual(lwg.evaluate_smart_zone_window(45000, 8)["status"], "healthy")
        self.assertEqual(lwg.evaluate_smart_zone_window(115000, 12)["status"], "recommend_slice_and_handoff")
        self.assertEqual(lwg.evaluate_smart_zone_window(60000, 21)["status"], "recommend_slice_and_handoff")
        self.assertEqual(lwg.evaluate_smart_zone_window(145000, 10)["status"], "force_fresh_window_handoff")
        self.assertEqual(lwg.evaluate_smart_zone_window(50000, 25)["status"], "force_fresh_window_handoff")

    def test_cli_outputs_chinese_cleanly_under_forced_cp1252(self):
        # 复现 Windows Python 3.13 默认 cp1252 stdout 并证明已彻底根治
        graph, ws = self.sample_handoff()
        tmp_dir = ws.parent
        graph_file = tmp_dir / "graph.json"
        env_file = tmp_dir / "envelope.json"
        brief_file = tmp_dir / "brief.md"
        write_json(graph_file, graph)
        env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
        exported = export_graph_file(graph_file, env_file, env=env)
        self.assertEqual(json.loads(exported.decode("utf-8"))["targetHost"], "antigravity")
        zone = graph_cli("smart-zone", "--tokens", "120000", "--turns", "10", env=env).stdout
        self.assertEqual(json.loads(zone.decode("utf-8"))["status"], "recommend_slice_and_handoff")
        brief = graph_cli("render-brief", "--graph", graph_file, "--output", brief_file, env=env).stdout
        self.assertIn("异常差分简报", brief.decode("utf-8"))
        self.assertTrue(brief_file.is_file())

    def test_protected_escape_no_crash_and_effect_drift_blocks_same_target_only(self):
        graph, ws = self.sample_handoff()
        protected_sha = _sha256_bytes((ws / "protected-config.json").read_bytes())
        envelope = export_for_antigravity(graph)

        # 通过构造 resolve 后越界的路径模拟 escapes_workspace（L494 分支）：不再因未初始化变量抛 UnboundLocalError
        outside = ws.parent / "outside-secret.json"
        outside.write_text('{"secret": 1}\n', encoding="utf-8")
        bad_env = deepcopy(envelope)
        bad_env["protectedTargets"] = [{"path": "../outside-secret.json", "sha256": protected_sha}]
        with self.assertRaises(ValueError):
            lwg.reconcile_handoff_on_target(bad_env, ws, [])

        orig_resolve = Path.resolve
        with mock.patch.object(
            Path,
            "resolve",
            autospec=True,
            side_effect=lambda self_path, *args, **kwargs: (
                outside if self_path.name == "protected-config.json" else orig_resolve(self_path, *args, **kwargs)
            ),
        ):
            esc_res = lwg.reconcile_handoff_on_target(
                envelope,
                ws,
                [write_action("w1", "step2.md")],
            )
        self.assertEqual(esc_res["protectedTargetDrift"][0]["reason"], "escapes_workspace")
        self.assertEqual(esc_res["decisions"][0]["decision"], "blocked_protected_target_drift")

        deliverable = ws / "step1-deliverable.md"
        writes = [write_action("same-target"), write_action("other-target", "unrelated-file.md")]
        deliverable.write_text("# Drifted on disk\n", encoding="utf-8")
        for state in ("drifted_on_disk", "missing_on_disk"):
            with self.subTest(state=state):
                if state == "missing_on_disk":
                    deliverable.unlink()
                receipt = lwg.reconcile_handoff_on_target(envelope, ws, writes)
                by_id = {action["id"]: action for action in receipt["decisions"]}
                self.assertEqual(by_id["same-target"]["decision"], "blocked_unreconciled_effect_drift")
                self.assertEqual(by_id["same-target"]["driftState"], state)
                self.assertEqual(by_id["other-target"]["decision"], "allow_independent_action")

    def test_cli_export_handoff_disk_bytes_match_envelope_bytes_and_closed_effect_dedup(self):
        graph, ws = self.sample_handoff()
        tmp_dir = ws.parent

        # 1. 构造 3950~4070 B 临界信封，验证 CLI export-handoff 落盘字节 == envelopeBytes < 4096（即便 indent=2 版已 > 4096）
        lwg.add_node(
            graph,
            node_id="near-limit-note",
            kind="capability",
            status="exploratory",
            source_ref="docs/architecture.md",
            summary="N",
            allowIsolated=True,
            carryAcrossHandoff=True,
        )
        base_len = export_for_antigravity(graph)["envelopeBytes"]
        # exploratory capability 节点同时出现在 capabilities 与 isolatedExploratoryNodes，两处各计一次 summary
        pad_len = max(1, (4085 - base_len) // 2)
        for node in graph["nodes"]:
            if node["id"] == "near-limit-note":
                node["summary"] = "N" * pad_len
                break
        graph_file = tmp_dir / "near-limit-graph.json"
        env_file = tmp_dir / "near-limit-envelope.json"
        write_json(graph_file, graph)
        stdout = export_graph_file(graph_file, env_file)
        raw_disk = env_file.read_bytes()
        disk_env = json.loads(raw_disk.decode("utf-8"))
        self.assertEqual(len(raw_disk), disk_env["envelopeBytes"])
        self.assertGreaterEqual(len(raw_disk), 4080)
        self.assertLess(len(raw_disk), lwg.MAX_HANDOFF_ENVELOPE_BYTES)
        self.assertEqual(stdout, raw_disk)
        self.assertEqual(len(stdout), disk_env["envelopeBytes"])
        pretty_len = len((json.dumps(disk_env, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        self.assertGreater(pretty_len, lwg.MAX_HANDOFF_ENVELOPE_BYTES)

        # 2. 将 eff-step1 状态从 verified 改为 closed，且经过 prune_closed_nodes() 后，同目标重复写仍被防重放阻断，直到接收端明确确认
        graph = closed_step1(graph)
        pruned_graph, _summary = lwg.prune_closed_nodes(graph)
        pruned_env = export_for_antigravity(pruned_graph)
        self.assertTrue(any(d["targetPath"] == "step1-deliverable.md" for d in pruned_env["closedEffectDigests"]))

        blocked = lwg.reconcile_handoff_on_target(
            pruned_env,
            ws,
            [write_action("replay-step1")],
        )
        self.assertEqual(blocked["decisions"][0]["decision"], "skip_duplicate_write_closed_effect")
        self.assertTrue(blocked["decisions"][0]["soleWriterVerificationRequired"])
        self.assertEqual(blocked["duplicateWritesPrevented"], 1)
        self.assertIn("closed_verified_present_skip_write", effect_states(blocked))
        self.assertIn("closed_missing_on_disk", effect_states(blocked, "eff-old-precheck"))

        # 未允许偏离确认时，缺失/漂移态已关闭效果不得直接放行确认
        with self.assertRaises(ValueError):
            lwg.confirm_closed_effects(pruned_graph, ["eff-old-precheck"], reconcile_result=blocked)

        confirmed_graph = lwg.confirm_closed_effects(pruned_graph, ["eff-step1"], reconcile_result=blocked)
        confirmed_env = export_for_antigravity(confirmed_graph)
        self.assertFalse(step1_digests(confirmed_env))
        released = lwg.reconcile_handoff_on_target(
            confirmed_env,
            ws,
            [write_action("after-confirm")],
        )
        self.assertEqual(released["decisions"][0]["decision"], "allow_independent_action")

    def test_closed_effect_drift_missing_and_confirm_before_prune(self) -> None:
        graph, ws = self.sample_handoff()
        deliverable = ws / "step1-deliverable.md"
        graph = closed_step1(graph)

        # 1) 磁盘文件被篡改（closed_drifted_on_disk）：阻断同目标写，允许无关目标，且计入异常简报
        pruned_graph, _ = lwg.prune_closed_nodes(graph)
        pruned_env = export_for_antigravity(pruned_graph)
        original_bytes = deliverable.read_bytes()
        deliverable.write_bytes(b"# drifted on disk\n")

        drift_rec = lwg.reconcile_handoff_on_target(
            pruned_env,
            ws,
            [
                write_action("replay-drifted"),
                write_action("other-target", "unrelated-notes.md"),
            ],
        )
        self.assertEqual(drift_rec["decisions"][0]["decision"], "blocked_unreconciled_closed_effect_drift")
        self.assertEqual(drift_rec["decisions"][1]["decision"], "allow_independent_action")
        self.assertEqual(drift_rec["duplicateWritesPrevented"], 0)
        self.assertIn("closed_drifted_on_disk", effect_states(drift_rec))
        brief = lwg.render_exception_brief(pruned_env, drift_rec)
        self.assertIn("closed_drifted_on_disk", brief)
        self.assertIn("blocked_unreconciled_closed_effect_drift", brief)

        with self.assertRaises(ValueError):
            lwg.confirm_closed_effects(pruned_graph, ["eff-step1"], reconcile_result=drift_rec)
        forced_confirmed = lwg.confirm_closed_effects(
            pruned_graph,
            ["eff-step1"],
            reconcile_result=drift_rec,
            allow_reconciled_drift=True,
        )
        self.assertEqual(
            step1_digests(export_for_antigravity(forced_confirmed)),
            [],
        )

        # 2) 磁盘文件被删除（closed_missing_on_disk）：同样阻断并禁止伪装为防重放命中
        deliverable.unlink()
        missing_rec = lwg.reconcile_handoff_on_target(
            pruned_env,
            ws,
            [write_action("replay-missing")],
        )
        self.assertEqual(missing_rec["decisions"][0]["decision"], "blocked_unreconciled_closed_effect_drift")
        self.assertEqual(missing_rec["duplicateWritesPrevented"], 0)
        self.assertIn("closed_missing_on_disk", effect_states(missing_rec))
        allow_missing = lwg.confirm_closed_effects(
            pruned_graph, ["eff-step1"], reconcile_result=missing_rec, allow_reconciled_drift=True,
        )["metadata"]["confirmedClosedEffects"]["eff-step1"]
        with mock.patch.object(lwg, "_directory_is_case_insensitive", return_value=None):
            rel_rec = lwg.reconcile_handoff_on_target(
                pruned_env, ws, [write_action("rel-exact")], confirmed_closed_effect_ids=[allow_missing],
            )
        self.assertEqual(rel_rec["decisions"][0]["decision"], "allow_independent_action")

        # 3) 先确认后剪枝：未剪枝前先确认，随后再 prune_closed_nodes 不得复活已确认 digest
        deliverable.write_bytes(original_bytes)
        pre_prune_env = export_for_antigravity(graph)
        pre_prune_rec = lwg.reconcile_handoff_on_target(
            pre_prune_env,
            ws,
            [write_action("pre-prune-write")],
        )
        self.assertEqual(pre_prune_rec["decisions"][0]["decision"], "skip_duplicate_write_closed_effect")
        confirmed_before_prune = lwg.confirm_closed_effects(graph, ["eff-step1"], reconcile_result=pre_prune_rec)
        pruned_after_confirm, _ = lwg.prune_closed_nodes(confirmed_before_prune)
        final_env = export_for_antigravity(pruned_after_confirm)
        self.assertEqual(step1_digests(final_env), [])

    def test_closed_effect_receipt_binding_aba_and_expiry(self) -> None:
        base_graph, ws = self.sample_handoff()
        step1_file = ws / "step1-deliverable.md"
        bytes_a = step1_file.read_bytes()
        sha_a = _sha256_bytes(bytes_a)
        bytes_b = b"# Step 1 Deliverable B\n"
        sha_b = _sha256_bytes(bytes_b)
        write_act = [write_action("w")]

        graph_a = closed_step1(base_graph, revision="r1")
        env_a = export_for_antigravity(graph_a)
        rec_a = lwg.reconcile_handoff_on_target(env_a, ws, [])
        conf_a = lwg.confirm_closed_effects(graph_a, ["eff-step1"], reconcile_result=rec_a)

        # 1) 稳定未变化条目重复导出幂等
        self.assertEqual(step1_digests(export_for_antigravity(conf_a)), [])
        self.assertEqual(step1_digests(export_for_antigravity(conf_a)), [])

        # 2) 已确认 A -> B -> A（跨修订 r1->r2->r3 与同修订 r2->r2）在磁盘仍是 B 时必导出并捕获漂移
        step1_file.write_bytes(bytes_b)
        graph_b = closed_step1(conf_a, revision="r2", effect_changes={"sha256": sha_b})
        env_b = export_for_antigravity(graph_b)
        self.assertEqual([d["expectedSha256"] for d in step1_digests(env_b)], [sha_b])
        rec_b = lwg.reconcile_handoff_on_target(env_b, ws, [])
        conf_b = lwg.confirm_closed_effects(graph_b, ["eff-step1"], reconcile_result=rec_b)
        self.assertEqual(step1_digests(export_for_antigravity(conf_b)), [])

        for label, rev in (("aba_new_rev", "r3"), ("aba_same_rev", "r2")):
            with self.subTest(label):
                back_a = closed_step1(conf_b, revision=rev, effect_changes={"sha256": sha_a})
                env_back_a = export_for_antigravity(back_a)
                self.assertEqual([d["expectedSha256"] for d in step1_digests(env_back_a)], [sha_a])
                rec_back = lwg.reconcile_handoff_on_target(env_back_a, ws, write_act)
                self.assertIn("closed_drifted_on_disk", effect_states(rec_back))
                self.assertEqual(rec_back["decisions"][0]["decision"], "blocked_unreconciled_closed_effect_drift")

        # 3) 异任务/修订过期/内容/目标/业务目标变更与剪枝后重现均须重核，且旧回执不得确认
        step1_file.write_bytes(bytes_a)
        other_task = closed_step1(graph_a, taskId="other-task")
        other_rec = lwg.reconcile_handoff_on_target(export_for_antigravity(other_task), ws, [])
        with self.assertRaises(ValueError):
            lwg.confirm_closed_effects(graph_a, ["eff-step1"], reconcile_result=other_rec)

        for label, patch in (
            ("revision_expired", {"revision": "r2"}),
            ("content_changed", {"effect_changes": {"sha256": sha_b}}),
            ("target_changed", {"effect_changes": {"targetPath": "step1-moved.md"}}),
            ("goal_changed", {"goal": "切换新目标"}),
        ):
            with self.subTest(label):
                mutated = closed_step1(conf_a, **patch)
                self.assertEqual(len(step1_digests(export_for_antigravity(mutated))), 1)
                with self.assertRaises(ValueError):
                    lwg.confirm_closed_effects(mutated, ["eff-step1"], reconcile_result=rec_a)

        pruned_a, _ = lwg.prune_closed_nodes(conf_a)
        lwg.add_node(pruned_a, "eff-step1", "effect", "closed", f"sha256:{sha_b}", targetPath="step1-deliverable.md", sha256=sha_b)
        pruned_again, _ = lwg.prune_closed_nodes(pruned_a)
        digests = step1_digests(export_for_antigravity(pruned_again))
        self.assertEqual([d["expectedSha256"] for d in digests], [sha_b])

        # 4) 旧版裸 ID、confirmedByReceiver、旧修订/异任务回执均不免检；仅匹配绑定回执可免检；空 sha256 拒绝
        bare_graph = closed_step1(base_graph, revision="r1")
        bare_graph["metadata"]["confirmedClosedEffectIds"] = ["eff-step1"]
        self.assertEqual(len(step1_digests(export_for_antigravity(bare_graph))), 1)

        tampered_env = deepcopy(env_a)
        for item in tampered_env["closedEffectDigests"]:
            if item["id"] == "eff-step1":
                item["confirmedByReceiver"] = True
        matched = conf_a["metadata"]["confirmedClosedEffects"]["eff-step1"]
        other_receipt = next(s for s in other_rec["effectStatuses"] if s["id"] == "eff-step1")
        expired_env = {**env_a, "revision": "r2"}

        for label, env_case, receipts, expected_dec in (
            ("bare_and_other_task", tampered_env, ["eff-step1", other_receipt], "skip_duplicate_write_closed_effect"),
            ("expired_revision", expired_env, [matched], "skip_duplicate_write_closed_effect"),
            ("exact_bound", env_a, [matched], "allow_independent_action"),
        ):
            with self.subTest(label):
                res = lwg.reconcile_handoff_on_target(env_case, ws, write_act, confirmed_closed_effect_ids=receipts)
                self.assertEqual(res["decisions"][0]["decision"], expected_dec)

        bad_env = deepcopy(env_a)
        bad_env["closedEffectDigests"][0]["expectedSha256"] = ""
        with self.assertRaises(ValueError):
            lwg.reconcile_handoff_on_target(bad_env, ws, [])

    def test_receiver_filesystem_path_identity_across_spellings_case_and_links(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-path-id-") as tmp:
            ws = Path(tmp) / "ws"
            sub = ws / "sub"
            sub.mkdir(parents=True)

            prot_file = sub / "protected-config.json"
            prot_bytes = b'{"locked": true}\n'
            prot_file.write_bytes(prot_bytes)

            ver_file = sub / "verified-effect.md"
            ver_bytes = b"# verified\n"
            ver_file.write_bytes(ver_bytes)

            drift_file = sub / "drifted-effect.md"
            drift_orig = b"# before drift\n"
            drift_file.write_bytes(drift_orig)

            closed_file = sub / "closed-effect.md"
            closed_bytes = b"# closed\n"
            closed_file.write_bytes(closed_bytes)

            locked_file = sub / "locked-target.md"
            locked_file.write_bytes(b"# locked\n")

            graph = lwg.create_graph(task_id="path-id-01", goal="按接收端文件系统语义统一身份", source_host="codex", revision="r227")
            lwg.add_node(
                graph,
                node_id="intent-p",
                kind="intent_pause",
                status="active",
                source_ref="docs/architecture.md",
                protectedTargets=[{"path": "sub/protected-config.json", "sha256": _sha256_bytes(prot_bytes)}],
                mustClose=True,
            )
            lwg.add_node(graph, node_id="eff-ver", kind="effect", status="verified", source_ref="docs/architecture.md", targetPath="sub/verified-effect.md", sha256=_sha256_bytes(ver_bytes))
            lwg.add_node(graph, node_id="eff-drift", kind="effect", status="verified", source_ref="docs/architecture.md", targetPath="sub/drifted-effect.md", sha256=_sha256_bytes(drift_orig))
            lwg.add_node(graph, node_id="eff-closed", kind="effect", status="closed", source_ref="docs/architecture.md", targetPath="sub/closed-effect.md", sha256=_sha256_bytes(closed_bytes))
            lwg.add_node(graph, node_id="unk-lock", kind="unknown", status="active", source_ref="docs/architecture.md", blocksTargets=["sub/locked-target.md", "publish-release"], mustClose=True)
            for nid in ("eff-ver", "eff-drift", "eff-closed", "unk-lock"):
                lwg.add_edge(graph, from_id="intent-p", to_id=nid, relation_type="governs", relation_status="verified", source_type="runtime_observed", confidence=1.0, source_ref="docs/architecture.md")

            env = lwg.export_handoff_envelope(graph, target_host="antigravity")
            drift_file.write_bytes(b"# drifted content\n")

            # 尝试创建同工作区硬链接别名（受限沙箱若禁止硬链接则仅验证规范化与大小写身份，POSIX/放行环境验证同 inode）
            hardlink_alias = sub / "verified-hardlink-alias.md"
            hardlink_created = False
            try:
                os.link(ver_file, hardlink_alias)
                hardlink_created = True
            except OSError:
                hardlink_created = False

            actions = [
                write_action("slash-prot", r".\sub\.\protected-config.json"),
                write_action("slash-ver", "./sub//verified-effect.md"),
                write_action("slash-drift", r"sub\./drifted-effect.md"),
                write_action("slash-closed", "./sub//closed-effect.md"),
                write_action("slash-unk-path", r".\sub\locked-target.md"),
                write_action("publish-release", "unrelated-ok.md"),
                write_action("Publish-Release", "other-safe.md"),
                write_action("unrelated-allow", "sub/brand-new-file.md"),
            ]
            if hardlink_created:
                actions.append(write_action("hardlink-ver", "sub/verified-hardlink-alias.md"))

            case_insensitive = lwg._workspace_is_case_insensitive(ws)
            if case_insensitive:
                actions.extend([
                    write_action("ci-prot", "SUB/Protected-Config.JSON"),
                    write_action("ci-ver", "SUB/Verified-Effect.md"),
                    write_action("ci-drift", "SUB/Drifted-Effect.md"),
                    write_action("ci-closed", "SUB/Closed-Effect.md"),
                    write_action("ci-unk-path", "SUB/Locked-Target.md"),
                ])

            res = lwg.reconcile_handoff_on_target(env, ws, actions)
            by_id = {d["id"]: d["decision"] for d in res["decisions"]}
            self.assertEqual(by_id["slash-prot"], "blocked_protected_target")
            self.assertEqual(by_id["slash-ver"], "skip_duplicate_write")
            if hardlink_created:
                self.assertEqual(by_id["hardlink-ver"], "skip_duplicate_write")
            self.assertEqual(by_id["slash-drift"], "blocked_unreconciled_effect_drift")
            self.assertEqual(by_id["slash-closed"], "skip_duplicate_write_closed_effect")
            self.assertEqual(by_id["slash-unk-path"], "blocked_by_unknown_lock")
            self.assertEqual(by_id["publish-release"], "blocked_by_unknown_lock")
            self.assertEqual(by_id["Publish-Release"], "allow_independent_action")
            self.assertEqual(by_id["unrelated-allow"], "allow_independent_action")

            if case_insensitive:
                self.assertEqual(by_id["ci-prot"], "blocked_protected_target")
                self.assertEqual(by_id["ci-ver"], "skip_duplicate_write")
                self.assertEqual(by_id["ci-drift"], "blocked_unreconciled_effect_drift")
                self.assertEqual(by_id["ci-closed"], "skip_duplicate_write_closed_effect")
                self.assertEqual(by_id["ci-unk-path"], "blocked_by_unknown_lock")

            # 确认现有回执对等价路径仍兼容
            conf_closed = lwg.confirm_closed_effects(graph, ["eff-closed"], reconcile_result=res)
            matched_receipt = dict(conf_closed["metadata"]["confirmedClosedEffects"]["eff-closed"])
            matched_receipt["targetPath"] = r".\sub\closed-effect.md"
            released = lwg.reconcile_handoff_on_target(
                env, ws, [write_action("after-compat-receipt", "sub/closed-effect.md")],
                confirmed_closed_effect_ids=[matched_receipt],
            )
            self.assertEqual(released["decisions"][0]["decision"], "allow_independent_action")

    def test_export_handoff_hard_caps_max_bytes_under_4kb_in_api_and_cli(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-cap-") as tmp:
            tmp_dir = Path(tmp)
            graph = lwg.create_graph(task_id="cap-01", goal="强制封顶 4096 字节上限", source_host="codex", revision="r227")
            lwg.add_node(graph, "intent-p", "intent_pause", "active", "docs/architecture.md", pauseMarkers=["PAUSE-CAP"], mustClose=True)
            lwg.add_node(graph, "cap-small", "capability", "exploratory", "docs/architecture.md", summary="small exploratory node", allowIsolated=True, carryAcrossHandoff=True)
            lwg.add_edge(graph, "intent-p", "cap-small", "governs", "verified", "runtime_observed", 1.0, "docs/architecture.md")
            small_graph_file = tmp_dir / "small.json"
            write_json(small_graph_file, graph)

            with self.assertRaises(ValueError):
                lwg.export_handoff_envelope(graph, target_host="antigravity", max_bytes=5000)

            relaxed_cli = graph_cli("export-handoff", "--graph", small_graph_file, "--target-host", "antigravity", "--max-bytes", "5000", check=False)
            self.assertNotEqual(relaxed_cli.returncode, 0)

            lwg.add_node(graph, "big-note", "capability", "exploratory", "docs/architecture.md", summary="B" * 2400, allowIsolated=True, carryAcrossHandoff=True)
            big_graph_file = tmp_dir / "big.json"
            write_json(big_graph_file, graph)

            with self.assertRaises(ValueError):
                lwg.export_handoff_envelope(graph, target_host="antigravity", max_bytes=6000)
            over_cli = graph_cli("export-handoff", "--graph", big_graph_file, "--target-host", "antigravity", "--max-bytes", "6000", check=False)
            self.assertNotEqual(over_cli.returncode, 0)

            tight_out = tmp_dir / "tight.json"
            tight_ok = graph_cli("export-handoff", "--graph", small_graph_file, "--target-host", "antigravity", "--max-bytes", "2048", "--output", tight_out, check=False)
            self.assertEqual(tight_ok.returncode, 0, tight_ok.stderr.decode("utf-8", errors="replace"))
            tight_env = json.loads(tight_out.read_bytes().decode("utf-8"))
            self.assertEqual(len(tight_out.read_bytes()), tight_env["envelopeBytes"])
            self.assertLess(tight_env["envelopeBytes"], 2048)

            with self.assertRaises(ValueError):
                lwg.export_handoff_envelope(json.loads(small_graph_file.read_text(encoding="utf-8")), target_host="antigravity", max_bytes=256)

    def test_per_directory_case_sensitivity_and_existing_inode_priority(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-dircase-") as tmp:
            root = Path(tmp)
            ws = root / "ParentDir"
            cs_dir = ws / "cs_sub"
            ci_dir = ws / "ci_sub"
            cs_dir.mkdir(parents=True)
            ci_dir.mkdir(parents=True)

            # 1) 单目录探测不依赖父目录、三态与同目录硬链接
            with mock.patch.object(lwg, "_windows_directory_case_insensitive", side_effect=lambda d: Path(d).resolve() != cs_dir.resolve()):
                if os.name == "nt":
                    self.assertTrue(lwg._directory_is_case_insensitive(ws))
                    self.assertFalse(lwg._directory_is_case_insensitive(cs_dir))
                    self.assertTrue(lwg._directory_is_case_insensitive(ci_dir))

            with mock.patch.object(lwg, "_windows_directory_case_insensitive", return_value=None):
                empty_dir = ws / "empty_sub"
                empty_dir.mkdir()
                self.assertIsNone(lwg._directory_is_case_insensitive(empty_dir))
                hl_dir = ws / "hl_probe"
                hl_dir.mkdir()
                hl_a = hl_dir / "A"
                hl_a.write_bytes(b"same\n")
                if not (hl_dir / "a").exists():
                    try:
                        os.link(hl_a, hl_dir / "a")
                    except OSError:
                        pass
                if (hl_dir / "a").exists() and {"A", "a"} <= {p.name for p in hl_dir.iterdir()}:
                    self.assertFalse(lwg._directory_is_case_insensitive(hl_dir))

                sym_dir = ws / "sym_probe"
                sym_dir.mkdir()
                d_link = sym_dir / "DanglingLink"
                try:
                    os.symlink("missing_target", d_link)
                except OSError:
                    d_link.write_bytes(b"s")
                same_stat = os.stat_result((0o120777, 99, 1, 1, 0, 0, 0, 0, 0, 0))
                with mock.patch.object(os, "lstat", return_value=same_stat):
                    self.assertTrue(lwg._directory_is_case_insensitive(sym_dir))
                with mock.patch.object(os, "lstat", side_effect=OSError("lstat err")):
                    self.assertIsNone(lwg._directory_is_case_insensitive(sym_dir))

            # 2) 真大小写敏感双文件先查 samefile/ino 再核决策
            probe_upper, probe_lower = cs_dir / "CaseProbe.md", cs_dir / "caseprobe.md"
            probe_upper.write_bytes(b"# Upper\n")
            if not probe_lower.exists():
                probe_lower.write_bytes(b"# Lower\n")
                self.assertFalse(os.path.samefile(probe_upper, probe_lower))
                self.assertNotEqual(probe_upper.stat().st_ino, probe_lower.stat().st_ino)
                graph = lwg.create_graph("dircase-real", "验证真大小写敏感目录", "codex", "r228")
                lwg.add_node(graph, "intent-p", "intent_pause", "active", "docs/architecture.md", pauseMarkers=[], protectedTargets=[{"path": "cs_sub/CaseProbe.md", "sha256": _sha256_bytes(b"# Upper\n")}], mustClose=True)
                lwg.add_node(graph, "unknown-p", "unknown", "active", "docs/architecture.md", blocksTargets=["cs_sub/PendingOnly.md"], mustClose=True)
                lwg.add_edge(graph, "unknown-p", "intent-p", "blocks", "verified", "user_bound", 1.0, "docs/architecture.md")
                res = lwg.reconcile_handoff_on_target(lwg.export_handoff_envelope(graph, "antigravity"), ws, [
                    write_action("w-low", "cs_sub/caseprobe.md"),
                    write_action("w-up", "cs_sub/CaseProbe.md"),
                    write_action("w-plow", "cs_sub/pendingonly.md"),
                    write_action("w-pup", "cs_sub/PendingOnly.md"),
                ])
                by_id = {d["id"]: d["decision"] for d in res["decisions"]}
                self.assertEqual((by_id["w-low"], by_id["w-up"], by_id["w-plow"], by_id["w-pup"]), ("allow_independent_action", "blocked_protected_target", "allow_independent_action", "blocked_by_unknown_lock"))

            # 3) 别名等价核对、空目录未知策略、stat 单次失败阻断
            existing_a, existing_b = ci_dir / "Alpha.md", ci_dir / "Beta.md"
            existing_a.write_bytes(b"alpha\n")
            existing_b.write_bytes(b"beta\n")
            self.assertFalse(os.path.samefile(existing_a, existing_b))
            with mock.patch.object(lwg, "_directory_is_case_insensitive", side_effect=lambda d: None if Path(d).name == "unk_sub" else (Path(d).name != "cs_sub")):
                ws_alias, ws_resolved = ws / ".." / ws.name, ws.resolve()
                keys_a, _, ok_a = lwg._workspace_path_keys(ws_resolved, "ci_sub/Alpha.md")
                keys_b, _, ok_b = lwg._workspace_path_keys(ws_alias, "ci_sub/Beta.md")
                self.assertTrue(ok_a and ok_b)
                self.assertEqual(keys_a, frozenset({("stat", existing_a.resolve().stat().st_dev, existing_a.resolve().stat().st_ino)}))
                self.assertFalse(bool(keys_a & keys_b))

                (ws / "unk_sub").mkdir(exist_ok=True)
                gp = lwg.create_graph("dircase-pending", "三态目录测试", "codex", "r228")
                lwg.add_node(gp, "intent-p", "intent_pause", "active", "docs/architecture.md", pauseMarkers=[], protectedTargets=[{"path": "ci_sub/Alpha.md", "sha256": _sha256_bytes(b"alpha\n")}], mustClose=True)
                lwg.add_node(gp, "unk-dirs", "unknown", "active", "docs/architecture.md", blocksTargets=["cs_sub/NewOutput.md", "ci_sub/SharedOut.md", "unk_sub/Target.md"], mustClose=True)
                lwg.add_edge(gp, "unk-dirs", "intent-p", "blocks", "verified", "user_bound", 1.0, "docs/architecture.md")
                env_p = lwg.export_handoff_envelope(gp, "antigravity")
                res_p = lwg.reconcile_handoff_on_target(env_p, ws_alias, [
                    write_action("cs-diff", "cs_sub/newoutput.md"),
                    write_action("cs-same", "cs_sub/NewOutput.md"),
                    write_action("ci-diff", "ci_sub/sharedout.md"),
                    write_action("unk-diff", "unk_sub/target.md"),
                    write_action("unk-ok", "unk_sub/OtherFile.md"),
                ])
                byp = {d["id"]: d for d in res_p["decisions"]}
                self.assertEqual(byp["cs-diff"]["decision"], "allow_independent_action")
                self.assertEqual(byp["cs-same"]["decision"], "blocked_by_unknown_lock")
                self.assertEqual(byp["ci-diff"]["decision"], "blocked_by_unknown_lock")
                self.assertEqual((byp["unk-diff"]["decision"], byp["unk-diff"]["reason"]), ("blocked_ambiguous_target_identity", "unknown_directory_case_sensitivity"))
                self.assertEqual(byp["unk-ok"]["decision"], "allow_independent_action")

                for known_ci in (False, True):
                    for order in ((known_ci, None), (None, known_ci)):
                        seq = iter(order)
                        with mock.patch.object(lwg, "_directory_is_case_insensitive", side_effect=lambda d, s=seq: next(s) if Path(d).name == "unk_sub" else (Path(d).name != "cs_sub")):
                            ord_res = lwg.reconcile_handoff_on_target(env_p, ws_alias, [write_action("same-raw", "unk_sub/Target.md")])
                        self.assertEqual(ord_res["decisions"][0]["decision"], "blocked_by_unknown_lock")

                orig_stat, orig_exists = Path.stat, Path.exists

                def bad_alpha_stat(p: Path, *a, **kw):
                    if p.name.lower() == "alpha.md":
                        raise OSError("meta err")
                    return orig_stat(p, *a, **kw)

                def bad_alpha_exists(p: Path):
                    if p.name.lower() == "alpha.md":
                        raise OSError("meta err")
                    return orig_exists(p)

                alias_ci = ws / "ci_alias"
                alias_ok = False
                try:
                    os.symlink(ci_dir, alias_ci, target_is_directory=True)
                    alias_ok = True
                except OSError:
                    alias_ok = False

                with mock.patch.object(Path, "stat", autospec=True, side_effect=bad_alpha_stat), \
                     mock.patch.object(Path, "exists", autospec=True, side_effect=bad_alpha_exists):
                    acts = [
                        write_action("a-w", "ci_sub/Alpha.md"),
                        write_action("a-ci", "CI_SUB/alpha.md"),
                        write_action("b-w", "ci_sub/Beta.md"),
                        write_action("cs-ok", "cs_sub/caseprobe.md"),
                    ]
                    if alias_ok:
                        acts.append(write_action("a-alias", "ci_alias/Alpha.md"))
                    flaky = lwg.reconcile_handoff_on_target(env_p, ws_alias, acts)
                    empty_rec = lwg.reconcile_handoff_on_target(env_p, ws_alias, [])
                byf = {d["id"]: d["decision"] for d in flaky["decisions"]}
                self.assertEqual(flaky["protectedTargetDrift"], [])
                self.assertEqual([u["path"] for u in flaky["protectedTargetUncertain"]], ["ci_sub/Alpha.md"])
                self.assertEqual(
                    (byf["a-w"], byf["a-ci"], byf["b-w"], byf["cs-ok"]),
                    ("blocked_ambiguous_target_identity", "blocked_ambiguous_target_identity", "allow_independent_action", "allow_independent_action"),
                )
                if alias_ok:
                    self.assertEqual(byf["a-alias"], "blocked_ambiguous_target_identity")
                self.assertIn("ci_sub/Alpha.md", lwg.render_exception_brief(env_p, empty_rec))

    def test_receiver_envelope_byte_verification_legacy_compat_and_cli_budget(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-recvbytes-") as tmp:
            tmp_dir = Path(tmp)
            ws = tmp_dir / "ws"
            ws.mkdir()
            prot = ws / "spec.md"
            prot.write_bytes(b"# spec\n")

            graph = lwg.create_graph(task_id="recv-bytes", goal="核对接收端实际序列化字节数", source_host="codex", revision="r228")
            lwg.add_node(
                graph,
                node_id="intent-p",
                kind="intent_pause",
                status="active",
                source_ref="docs/architecture.md",
                pauseMarkers=[],
                protectedTargets=[{"path": "spec.md", "sha256": _sha256_bytes(b"# spec\n")}],
                mustClose=True,
            )
            lwg.add_node(
                graph,
                node_id="cap-recv",
                kind="capability",
                status="verified",
                source_ref="docs/architecture.md",
                summary="接收端字节核验测试基线",
            )
            lwg.add_edge(graph, "intent-p", "cap-recv", "governs", "verified", "runtime_observed", 1.0, "docs/architecture.md")
            env_valid = lwg.export_handoff_envelope(graph, target_host="antigravity")
            actual_compact_len = len(lwg.serialize_handoff_envelope(env_valid))

            res_ok = lwg.reconcile_handoff_on_target(env_valid, ws, [])
            self.assertEqual(res_ok["envelopeBytes"], actual_compact_len)
            self.assertEqual(res_ok["declaredEnvelopeBytes"], actual_compact_len)
            self.assertTrue(res_ok["envelopeBytesMatch"])
            self.assertTrue(res_ok["compactEnvelopeContractMet"])
            self.assertFalse(res_ok["legacyOversizeRead"])
            self.assertEqual(res_ok["envelopeCompliance"], "compact_verified")

            # 1) 伪造自报 envelopeBytes 时，接收端必须返回真实长度并标记不一致
            forged_small = deepcopy(env_valid)
            forged_small["envelopeBytes"] = 777
            forged_actual_len = len(lwg.serialize_handoff_envelope(forged_small))
            res_mismatch = lwg.reconcile_handoff_on_target(forged_small, ws, [])
            self.assertEqual(res_mismatch["envelopeBytes"], forged_actual_len)
            self.assertEqual(res_mismatch["declaredEnvelopeBytes"], 777)
            self.assertFalse(res_mismatch["envelopeBytesMatch"])
            self.assertFalse(res_mismatch["compactEnvelopeContractMet"])
            self.assertEqual(res_mismatch["envelopeCompliance"], "compact_declared_mismatch")

            # 2) 超 4KB 旧版信封默认拒绝；仅显式 allow_legacy_oversize=True 可兼容读取并区分标记
            legacy_oversize = deepcopy(env_valid)
            legacy_oversize["capabilities"] = [{"id": "legacy-pad", "summary": "X" * 4200, "status": "active", "sourceRef": "docs/architecture.md"}]
            legacy_actual_len = len(lwg.serialize_handoff_envelope(legacy_oversize))
            self.assertGreaterEqual(legacy_actual_len, lwg.MAX_HANDOFF_ENVELOPE_BYTES)
            legacy_oversize["envelopeBytes"] = legacy_actual_len
            legacy_final_len = len(lwg.serialize_handoff_envelope(legacy_oversize))

            with self.assertRaises(ValueError):
                lwg.reconcile_handoff_on_target(legacy_oversize, ws, [])

            res_legacy = lwg.reconcile_handoff_on_target(legacy_oversize, ws, [], allow_legacy_oversize=True)
            self.assertEqual(res_legacy["envelopeBytes"], legacy_final_len)
            self.assertTrue(res_legacy["legacyOversizeRead"])
            self.assertFalse(res_legacy["compactEnvelopeContractMet"])
            self.assertEqual(res_legacy["envelopeCompliance"], "legacy_oversize_compat")

            # 3) CLI 默认在解析前就执行 <4KB 预算拒读；传 --allow-legacy-oversize 可读受控旧件、仍拦截超 64KB 巨型文件
            script = str(ROOT / "scripts" / "live_working_graph.py")
            legacy_file = tmp_dir / "legacy-oversize.json"
            legacy_file.write_bytes(lwg.serialize_handoff_envelope(legacy_oversize))
            strict_cli = graph_cli("reconcile", "--envelope", legacy_file, "--workspace", ws, check=False)
            self.assertNotEqual(strict_cli.returncode, 0)
            self.assertIn("budget", strict_cli.stderr.decode("utf-8", errors="replace").lower())

            compat_cli = graph_cli("reconcile", "--envelope", legacy_file, "--workspace", ws, "--allow-legacy-oversize")
            compat_json = json.loads(compat_cli.stdout.decode("utf-8"))
            self.assertEqual(compat_json["envelopeBytes"], legacy_final_len)
            self.assertTrue(compat_json["legacyOversizeRead"])
            self.assertFalse(compat_json["compactEnvelopeContractMet"])
            self.assertEqual(compat_json["envelopeCompliance"], "legacy_oversize_compat")

            huge_file = tmp_dir / "huge.json"
            huge_file.write_bytes(b"{" + b" " * 70000 + b"}")
            huge_cli = graph_cli("reconcile", "--envelope", huge_file, "--workspace", ws, "--allow-legacy-oversize", check=False)
            self.assertNotEqual(huge_cli.returncode, 0)

            # 4) 验证 CLI 精确保留来件原始字节数（尾换行、普通缩进、以及 8 空格缩进超限件兼容读取保持超限身份）
            nl_bytes = lwg.serialize_handoff_envelope(env_valid) + b"\n"
            ind_bytes = (json.dumps(env_valid, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            self.assertLess(len(ind_bytes), lwg.MAX_HANDOFF_ENVELOPE_BYTES)
            for tag, raw_payload in (("trailing-nl", nl_bytes), ("indent-2", ind_bytes)):
                fmt_file = tmp_dir / f"{tag}.json"
                fmt_file.write_bytes(raw_payload)
                fmt_out = json.loads(graph_cli("reconcile", "--envelope", fmt_file, "--workspace", ws).stdout.decode("utf-8"))
                self.assertEqual(fmt_out["receivedEnvelopeBytes"], len(raw_payload))
                self.assertEqual(fmt_out["envelopeBytes"], len(raw_payload))
                self.assertEqual(fmt_out["canonicalEnvelopeBytes"], actual_compact_len)
                self.assertFalse(fmt_out["envelopeBytesMatch"])
                self.assertFalse(fmt_out["compactEnvelopeContractMet"])
                self.assertEqual(fmt_out["envelopeCompliance"], "compact_noncanonical_format")

            pad_env = deepcopy(env_valid)
            pad_env["capabilities"] = [{"id": f"c{i}", "summary": "pad", "status": "active", "sourceRef": "docs/architecture.md"} for i in range(18)]
            pad_canon = len(lwg.serialize_handoff_envelope(pad_env))
            pad_env["envelopeBytes"] = pad_canon
            pad_canon = len(lwg.serialize_handoff_envelope(pad_env))
            self.assertLess(pad_canon, lwg.MAX_HANDOFF_ENVELOPE_BYTES)
            ind8_bytes = (json.dumps(pad_env, ensure_ascii=False, indent=8) + "\n").encode("utf-8")
            self.assertGreaterEqual(len(ind8_bytes), lwg.MAX_HANDOFF_ENVELOPE_BYTES)
            ind8_file = tmp_dir / "indent8-over.json"
            ind8_file.write_bytes(ind8_bytes)
            ind8_strict = graph_cli("reconcile", "--envelope", ind8_file, "--workspace", ws, check=False)
            self.assertNotEqual(ind8_strict.returncode, 0)
            ind8_out = json.loads(graph_cli("reconcile", "--envelope", ind8_file, "--workspace", ws, "--allow-legacy-oversize").stdout.decode("utf-8"))
            self.assertEqual(ind8_out["receivedEnvelopeBytes"], len(ind8_bytes))
            self.assertEqual(ind8_out["canonicalEnvelopeBytes"], pad_canon)
            self.assertTrue(ind8_out["legacyOversizeRead"])
            self.assertFalse(ind8_out["compactEnvelopeContractMet"])
            self.assertEqual(ind8_out["envelopeCompliance"], "legacy_oversize_compat")

    def test_unknown_lock_action_id_preserves_leading_and_trailing_whitespace(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-exactid-") as tmp:
            ws = Path(tmp) / "ws"
            sub = ws / "sub"
            sub.mkdir(parents=True)

            # A) 锁住带首尾空白的动作 ID " publish-release " 与路径 "sub/locked-target.md"
            graph_padded = lwg.create_graph(task_id="exact-id-1", goal="动作 ID 首尾空白精确匹配", source_host="codex", revision="r228")
            lwg.add_node(graph_padded, "intent-p", "intent_pause", "active", "docs/architecture.md", pauseMarkers=[], mustClose=True)
            lwg.add_node(
                graph_padded,
                "unk-padded",
                "unknown",
                "active",
                "docs/architecture.md",
                blocksTargets=[" publish-release ", "sub/locked-target.md"],
                mustClose=True,
            )
            lwg.add_edge(graph_padded, "unk-padded", "intent-p", "blocks", "verified", "user_bound", 1.0, "docs/architecture.md")
            env_padded = lwg.export_handoff_envelope(graph_padded, target_host="antigravity")
            res_padded = lwg.reconcile_handoff_on_target(
                env_padded,
                ws,
                [
                    {"id": " publish-release ", "kind": "action"},
                    {"id": "publish-release", "kind": "action"},
                    {"id": "normalized-path-hit", "kind": "write", "targetPath": "./sub//locked-target.md"},
                ],
            )
            by_padded = {d["id"]: d["decision"] for d in res_padded["decisions"]}
            self.assertEqual(by_padded[" publish-release "], "blocked_by_unknown_lock")
            self.assertEqual(by_padded["publish-release"], "allow_independent_action")
            self.assertEqual(by_padded["normalized-path-hit"], "blocked_by_unknown_lock")

            # B) 反向：锁住无空白的 "publish-release"，带首尾空白的 " publish-release " 不得误拦
            graph_clean = lwg.create_graph(task_id="exact-id-2", goal="无空白 ID 不得误伤含空白 ID", source_host="codex", revision="r228")
            lwg.add_node(graph_clean, "intent-p", "intent_pause", "active", "docs/architecture.md", pauseMarkers=[], mustClose=True)
            lwg.add_node(
                graph_clean,
                "unk-clean",
                "unknown",
                "active",
                "docs/architecture.md",
                blocksTargets=["publish-release"],
                mustClose=True,
            )
            lwg.add_edge(graph_clean, "unk-clean", "intent-p", "blocks", "verified", "user_bound", 1.0, "docs/architecture.md")
            env_clean = lwg.export_handoff_envelope(graph_clean, target_host="antigravity")
            res_clean = lwg.reconcile_handoff_on_target(
                env_clean,
                ws,
                [
                    {"id": " publish-release ", "kind": "action"},
                    {"id": "publish-release", "kind": "action"},
                ],
            )
            by_clean = {d["id"]: d["decision"] for d in res_clean["decisions"]}
            self.assertEqual(by_clean[" publish-release "], "allow_independent_action")
            self.assertEqual(by_clean["publish-release"], "blocked_by_unknown_lock")
