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

        lwg.add_edge(
            graph,
            from_id="intent-main",
            to_id="eff-step1",
            relation_type="governs",
            relation_status="verified",
            source_type="user_bound",
            confidence=1.0,
            source_ref="user:turn:10",
        )
        lwg.add_edge(
            graph,
            from_id="cap-agy-native",
            to_id="eff-step1",
            relation_type="verifies",
            relation_status="verified",
            source_type="probe_verified",
            confidence=0.98,
            source_ref="pr:6",
        )
        lwg.add_edge(
            graph,
            from_id="unk-release",
            to_id="intent-main",
            relation_type="blocks",
            relation_status="verified",
            source_type="runtime_observed",
            confidence=0.95,
            source_ref="docs/operations/PLAN-v3.3.md",
        )
        lwg.add_edge(
            graph,
            from_id="intent-main",
            to_id="eff-old-precheck",
            relation_type="governs",
            relation_status="deprecated",
            source_type="runtime_observed",
            confidence=0.5,
            source_ref="git:cfc6ee8c:AGENTS.md",
        )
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
        with tempfile.TemporaryDirectory(prefix="accord-exp3-pid-") as tmp:
            ws = Path(tmp) / "ws"
            sub = ws / "sub"
            sub.mkdir(parents=True)
            files = {
                "prot": (sub / "protected-config.json", b'{"locked": true}\n'),
                "ver": (sub / "verified-effect.md", b"# verified\n"),
                "drift": (sub / "drifted-effect.md", b"# before drift\n"),
                "closed": (sub / "closed-effect.md", b"# closed\n"),
                "locked": (sub / "locked-target.md", b"# locked\n"),
            }
            for fp, data in files.values():
                fp.write_bytes(data)

            g = lwg.create_graph("pid-1", "path id", "codex", "r227")
            lwg.add_node(g, "ip", "intent_pause", "active", "docs/architecture.md", mustClose=True,
                         protectedTargets=[{"path": "sub/protected-config.json", "sha256": _sha256_bytes(files["prot"][1])}])
            lwg.add_node(g, "ev", "effect", "verified", "docs/architecture.md", targetPath="sub/verified-effect.md", sha256=_sha256_bytes(files["ver"][1]))
            lwg.add_node(g, "ed", "effect", "verified", "docs/architecture.md", targetPath="sub/drifted-effect.md", sha256=_sha256_bytes(files["drift"][1]))
            lwg.add_node(g, "ec", "effect", "closed", "docs/architecture.md", targetPath="sub/closed-effect.md", sha256=_sha256_bytes(files["closed"][1]))
            lwg.add_node(g, "ul", "unknown", "active", "docs/architecture.md", blocksTargets=["sub/locked-target.md", "publish-release"], mustClose=True)
            for nid in ("ev", "ed", "ec", "ul"):
                lwg.add_edge(g, "ip", nid, "governs", "verified", "runtime_observed", 1.0, "docs/architecture.md")

            env = lwg.export_handoff_envelope(g, target_host="antigravity")
            files["drift"][0].write_bytes(b"# drifted content\n")
            hl = sub / "verified-hardlink-alias.md"
            try:
                os.link(files["ver"][0], hl)
                hl_ok = True
            except OSError:
                hl_ok = False

            acts = [
                write_action("sp", r".\sub\.\protected-config.json"),
                write_action("sv", "./sub//verified-effect.md"),
                write_action("sd", r"sub\./drifted-effect.md"),
                write_action("sc", "./sub//closed-effect.md"),
                write_action("su", r".\sub\locked-target.md"),
                write_action("publish-release", "unrelated-ok.md"),
                write_action("Publish-Release", "other-safe.md"),
                write_action("ok", "sub/brand-new-file.md"),
            ] + ([write_action("hl", "sub/verified-hardlink-alias.md")] if hl_ok else [])
            ci = lwg._workspace_is_case_insensitive(ws)
            if ci:
                acts.extend([
                    write_action("cp", "SUB/Protected-Config.JSON"),
                    write_action("cv", "SUB/Verified-Effect.md"),
                    write_action("cd", "SUB/Drifted-Effect.md"),
                    write_action("cc", "SUB/Closed-Effect.md"),
                    write_action("cu", "SUB/Locked-Target.md"),
                ])

            res = lwg.reconcile_handoff_on_target(env, ws, acts)
            dec = {d["id"]: d["decision"] for d in res["decisions"]}
            exp = {
                "sp": "blocked_protected_target", "sv": "skip_duplicate_write",
                "sd": "blocked_unreconciled_effect_drift", "sc": "skip_duplicate_write_closed_effect",
                "su": "blocked_by_unknown_lock", "publish-release": "blocked_by_unknown_lock",
                "Publish-Release": "allow_independent_action", "ok": "allow_independent_action",
            }
            if hl_ok:
                exp["hl"] = "skip_duplicate_write"
            if ci:
                exp.update({"cp": "blocked_protected_target", "cv": "skip_duplicate_write",
                            "cd": "blocked_unreconciled_effect_drift", "cc": "skip_duplicate_write_closed_effect",
                            "cu": "blocked_by_unknown_lock"})
            for k, v in exp.items():
                self.assertEqual(dec[k], v, k)

            rec = dict(lwg.confirm_closed_effects(g, ["ec"], reconcile_result=res)["metadata"]["confirmedClosedEffects"]["ec"])
            rec["targetPath"] = r".\sub\closed-effect.md"
            rel = lwg.reconcile_handoff_on_target(env, ws, [write_action("r", "sub/closed-effect.md")], confirmed_closed_effect_ids=[rec])
            self.assertEqual(rel["decisions"][0]["decision"], "allow_independent_action")

    def test_export_handoff_hard_caps_max_bytes_under_4kb_in_api_and_cli(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-cap-") as tmp:
            td = Path(tmp)
            g = lwg.create_graph("cap-1", "cap 4kb", "codex", "r227")
            lwg.add_node(g, "ip", "intent_pause", "active", "docs/architecture.md", pauseMarkers=["PAUSE-CAP"], mustClose=True)
            lwg.add_node(g, "cs", "capability", "exploratory", "docs/architecture.md", summary="small", allowIsolated=True, carryAcrossHandoff=True)
            lwg.add_edge(g, "ip", "cs", "governs", "verified", "runtime_observed", 1.0, "docs/architecture.md")
            sf = td / "small.json"
            write_json(sf, g)
            with self.assertRaises(ValueError):
                lwg.export_handoff_envelope(g, target_host="antigravity", max_bytes=5000)
            self.assertNotEqual(graph_cli("export-handoff", "--graph", sf, "--target-host", "antigravity", "--max-bytes", "5000", check=False).returncode, 0)
            lwg.add_node(g, "bn", "capability", "exploratory", "docs/architecture.md", summary="B" * 2400, allowIsolated=True, carryAcrossHandoff=True)
            bf = td / "big.json"
            write_json(bf, g)
            with self.assertRaises(ValueError):
                lwg.export_handoff_envelope(g, target_host="antigravity", max_bytes=6000)
            self.assertNotEqual(graph_cli("export-handoff", "--graph", bf, "--target-host", "antigravity", "--max-bytes", "6000", check=False).returncode, 0)
            to = td / "tight.json"
            res = graph_cli("export-handoff", "--graph", sf, "--target-host", "antigravity", "--max-bytes", "2048", "--output", to, check=False)
            self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", errors="replace"))
            te = json.loads(to.read_bytes().decode("utf-8"))
            self.assertEqual(len(to.read_bytes()), te["envelopeBytes"])
            self.assertLess(te["envelopeBytes"], 2048)
            with self.assertRaises(ValueError):
                lwg.export_handoff_envelope(json.loads(sf.read_text(encoding="utf-8")), target_host="antigravity", max_bytes=256)

    def test_per_directory_case_sensitivity_and_existing_inode_priority(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-dc-") as tmp:
            ws = Path(tmp) / "ParentDir"
            cs, ci = ws / "cs_sub", ws / "ci_sub"
            cs.mkdir(parents=True); ci.mkdir(parents=True)

            with mock.patch.object(lwg, "_windows_directory_case_insensitive", side_effect=lambda d: Path(d).resolve() != cs.resolve()):
                if os.name == "nt":
                    self.assertTrue(lwg._directory_is_case_insensitive(ws))
                    self.assertFalse(lwg._directory_is_case_insensitive(cs))
                    self.assertTrue(lwg._directory_is_case_insensitive(ci))

            with mock.patch.object(lwg, "_windows_directory_case_insensitive", return_value=None):
                emp, hl = ws / "empty_sub", ws / "hl_probe"
                emp.mkdir(); hl.mkdir()
                self.assertIsNone(lwg._directory_is_case_insensitive(emp))
                (hl / "A").write_bytes(b"same\n")
                if not (hl / "a").exists():
                    try: os.link(hl / "A", hl / "a")
                    except OSError: pass
                if (hl / "a").exists() and {"A", "a"} <= {p.name for p in hl.iterdir()}:
                    self.assertFalse(lwg._directory_is_case_insensitive(hl))

                sd = ws / "sym_probe"; sd.mkdir(); dl = sd / "DanglingLink"
                try: os.symlink("missing_target", dl)
                except OSError: dl.write_bytes(b"s")
                same_stat = os.stat_result((0o120777, 99, 1, 1, 0, 0, 0, 0, 0, 0))
                with mock.patch.object(os, "lstat", return_value=same_stat):
                    self.assertTrue(lwg._directory_is_case_insensitive(sd))
                with mock.patch.object(os, "lstat", side_effect=OSError("lstat err")):
                    self.assertIsNone(lwg._directory_is_case_insensitive(sd))

            pu, pl = cs / "CaseProbe.md", cs / "caseprobe.md"
            pu.write_bytes(b"# Upper\n")
            if not pl.exists():
                pl.write_bytes(b"# Lower\n")
                self.assertFalse(os.path.samefile(pu, pl))
                g = lwg.create_graph("dc-real", "cs dir", "codex", "r228")
                lwg.add_node(g, "ip", "intent_pause", "active", "docs/architecture.md", pauseMarkers=[], mustClose=True,
                             protectedTargets=[{"path": "cs_sub/CaseProbe.md", "sha256": _sha256_bytes(b"# Upper\n")}])
                lwg.add_node(g, "up", "unknown", "active", "docs/architecture.md", blocksTargets=["cs_sub/PendingOnly.md"], mustClose=True)
                lwg.add_edge(g, "up", "ip", "blocks", "verified", "user_bound", 1.0, "docs/architecture.md")
                r = lwg.reconcile_handoff_on_target(lwg.export_handoff_envelope(g, "antigravity"), ws, [
                    write_action("wl", "cs_sub/caseprobe.md"), write_action("wu", "cs_sub/CaseProbe.md"),
                    write_action("pl", "cs_sub/pendingonly.md"), write_action("pu", "cs_sub/PendingOnly.md"),
                ])
                by = {d["id"]: d["decision"] for d in r["decisions"]}
                self.assertEqual((by["wl"], by["wu"], by["pl"], by["pu"]),
                                 ("allow_independent_action", "blocked_protected_target", "allow_independent_action", "blocked_by_unknown_lock"))

            ea, eb = ci / "Alpha.md", ci / "Beta.md"
            ea.write_bytes(b"alpha\n"); eb.write_bytes(b"beta\n")
            self.assertFalse(os.path.samefile(ea, eb))
            (ws / "unk_sub").mkdir(exist_ok=True)
            with mock.patch.object(lwg, "_directory_is_case_insensitive", side_effect=lambda d: None if Path(d).name == "unk_sub" else (Path(d).name != "cs_sub")):
                wa, wr = ws / ".." / ws.name, ws.resolve()
                ka, _, oa = lwg._workspace_path_keys(wr, "ci_sub/Alpha.md")
                kb, _, ob = lwg._workspace_path_keys(wa, "ci_sub/Beta.md")
                self.assertTrue(oa and ob and not (ka & kb))
                self.assertEqual(ka, frozenset({("stat", ea.resolve().stat().st_dev, ea.resolve().stat().st_ino)}))

                gp = lwg.create_graph("dc-pend", "tri", "codex", "r228")
                lwg.add_node(gp, "ip", "intent_pause", "active", "docs/architecture.md", pauseMarkers=[], mustClose=True,
                             protectedTargets=[{"path": "ci_sub/Alpha.md", "sha256": _sha256_bytes(b"alpha\n")}])
                lwg.add_node(gp, "ud", "unknown", "active", "docs/architecture.md",
                             blocksTargets=["cs_sub/NewOutput.md", "ci_sub/SharedOut.md", "unk_sub/Target.md"], mustClose=True)
                lwg.add_edge(gp, "ud", "ip", "blocks", "verified", "user_bound", 1.0, "docs/architecture.md")
                ep = lwg.export_handoff_envelope(gp, "antigravity")
                rp = lwg.reconcile_handoff_on_target(ep, wa, [
                    write_action("cs-d", "cs_sub/newoutput.md"), write_action("cs-s", "cs_sub/NewOutput.md"),
                    write_action("ci-d", "ci_sub/sharedout.md"), write_action("u-d", "unk_sub/target.md"),
                    write_action("u-o", "unk_sub/OtherFile.md"),
                ])
                bp = {d["id"]: d for d in rp["decisions"]}
                self.assertEqual(bp["cs-d"]["decision"], "allow_independent_action")
                self.assertEqual(bp["cs-s"]["decision"], "blocked_by_unknown_lock")
                self.assertEqual(bp["ci-d"]["decision"], "blocked_by_unknown_lock")
                self.assertEqual((bp["u-d"]["decision"], bp["u-d"]["reason"]), ("blocked_ambiguous_target_identity", "unknown_directory_case_sensitivity"))
                self.assertEqual(bp["u-o"]["decision"], "allow_independent_action")

                for known_ci in (False, True):
                    for order in ((known_ci, None), (None, known_ci)):
                        seq = iter(order)
                        with mock.patch.object(lwg, "_directory_is_case_insensitive", side_effect=lambda d, s=seq: next(s) if Path(d).name == "unk_sub" else (Path(d).name != "cs_sub")):
                            or1 = lwg.reconcile_handoff_on_target(ep, wa, [write_action("sr", "unk_sub/Target.md")])
                        self.assertEqual(or1["decisions"][0]["decision"], "blocked_by_unknown_lock")

                # 跨 (None, True) 与 (True, None) 大小写折叠互比：Output.md vs output.md 须阻断，Other.md 仍放行
                gci = lwg.create_graph("dc-cross", "cross", "codex", "r228")
                lwg.add_node(gci, "ip", "intent_pause", "active", "docs/architecture.md", pauseMarkers=[], mustClose=True)
                lwg.add_node(gci, "uc", "unknown", "active", "docs/architecture.md", blocksTargets=["unk_sub/Output.md"], mustClose=True)
                lwg.add_edge(gci, "uc", "ip", "blocks", "verified", "user_bound", 1.0, "docs/architecture.md")
                eci = lwg.export_handoff_envelope(gci, "antigravity")
                for order in ((None, True, True), (True, None, None)):
                    seq = iter(order)
                    with mock.patch.object(lwg, "_directory_is_case_insensitive", side_effect=lambda d, s=seq: next(s) if Path(d).name == "unk_sub" else (Path(d).name != "cs_sub")):
                        cr = lwg.reconcile_handoff_on_target(eci, wa, [write_action("ci-hit", "unk_sub/output.md"), write_action("ci-ok", "unk_sub/Other.md")])
                    bc = {d["id"]: d for d in cr["decisions"]}
                    self.assertEqual((bc["ci-hit"]["decision"], bc["ci-hit"]["reason"]), ("blocked_ambiguous_target_identity", "unknown_directory_case_sensitivity"))
                    self.assertEqual(bc["ci-ok"]["decision"], "allow_independent_action")

                orig_stat, orig_exists = Path.stat, Path.exists
                def bad_a_stat(p: Path, *a, **kw):
                    if p.name.lower() == "alpha.md": raise OSError("meta err")
                    return orig_stat(p, *a, **kw)
                def bad_a_exists(p: Path):
                    if p.name.lower() == "alpha.md": raise OSError("meta err")
                    return orig_exists(p)

                ac = ws / "ci_alias"
                try: os.symlink(ci, ac, target_is_directory=True); ac_ok = True
                except OSError: ac_ok = False
                with mock.patch.object(Path, "stat", autospec=True, side_effect=bad_a_stat), mock.patch.object(Path, "exists", autospec=True, side_effect=bad_a_exists):
                    acts = [write_action("aw", "ci_sub/Alpha.md"), write_action("ac", "CI_SUB/alpha.md"), write_action("bw", "ci_sub/Beta.md"), write_action("co", "cs_sub/caseprobe.md")]
                    if ac_ok: acts.append(write_action("aa", "ci_alias/Alpha.md"))
                    fl = lwg.reconcile_handoff_on_target(ep, wa, acts)
                    er = lwg.reconcile_handoff_on_target(ep, wa, [])
                bf = {d["id"]: d["decision"] for d in fl["decisions"]}
                self.assertEqual(fl["protectedTargetDrift"], [])
                self.assertEqual([u["path"] for u in fl["protectedTargetUncertain"]], ["ci_sub/Alpha.md"])
                self.assertEqual((bf["aw"], bf["ac"], bf["bw"], bf["co"]), ("blocked_ambiguous_target_identity", "blocked_ambiguous_target_identity", "allow_independent_action", "allow_independent_action"))
                if ac_ok: self.assertEqual(bf["aa"], "blocked_ambiguous_target_identity")
                self.assertIn("ci_sub/Alpha.md", lwg.render_exception_brief(ep, er))

            # 3b) 活动与已关闭 Effect 元数据可读但内容不可读时，须保留 inode 锁阻断同工作区硬链接别名写（POSIX 真实 0o222 + 跨平台 OSError 双验）
            act_f, cls_f, free_f = ci / "act-wo.md", ci / "cls-wo.md", ci / "free.md"
            act_a, cls_a = ci / "act-alias.md", ci / "cls-alias.md"
            act_f.write_bytes(b"act\n"); cls_f.write_bytes(b"cls\n"); free_f.write_bytes(b"free\n")
            ge = lwg.create_graph("inode-wo", "unreadable content retains inode lock", "codex", "r228")
            lwg.add_node(ge, "ip", "intent_pause", "active", "docs/architecture.md", pauseMarkers=[], mustClose=True)
            lwg.add_node(ge, "ea", "effect", "verified", "docs/architecture.md", targetPath="ci_sub/act-wo.md", sha256=_sha256_bytes(b"act\n"))
            lwg.add_node(ge, "ec", "effect", "closed", "docs/architecture.md", targetPath="ci_sub/cls-wo.md", sha256=_sha256_bytes(b"cls\n"))
            for nid in ("ea", "ec"):
                lwg.add_edge(ge, "ip", nid, "governs", "verified", "runtime_observed", 1.0, "docs/architecture.md")
            ee = lwg.export_handoff_envelope(ge, "antigravity")
            try:
                os.link(act_f, act_a); os.link(cls_f, cls_a); hl_wo = True
            except OSError:
                hl_wo = False
            if hl_wo:
                posix_wo = False
                if os.name != "nt" and getattr(os, "geteuid", lambda: 0)() != 0:
                    os.chmod(act_f, 0o222); os.chmod(cls_f, 0o222)
                    try:
                        with act_f.open("rb"): pass
                    except OSError:
                        posix_wo = True
                try:
                    wo_acts = [write_action("ha", "ci_sub/act-alias.md"), write_action("hc", "ci_sub/cls-alias.md"), write_action("hf", "ci_sub/free.md")]
                    if posix_wo:
                        hr = lwg.reconcile_handoff_on_target(ee, ws, wo_acts)
                    else:
                        orig_sha = lwg._file_sha256
                        def bad_wo_sha(path: Path) -> str:
                            if path.name in ("act-wo.md", "cls-wo.md"): raise OSError("EACCES")
                            return orig_sha(path)
                        with mock.patch.object(lwg, "_file_sha256", side_effect=bad_wo_sha):
                            hr = lwg.reconcile_handoff_on_target(ee, ws, wo_acts)
                    bh = {d["id"]: d for d in hr["decisions"]}
                    self.assertEqual((bh["ha"]["decision"], bh["ha"]["reason"]), ("blocked_ambiguous_target_identity", "unreadable_target_metadata"))
                    self.assertEqual((bh["hc"]["decision"], bh["hc"]["reason"]), ("blocked_ambiguous_target_identity", "unreadable_target_metadata"))
                    self.assertEqual(bh["hf"]["decision"], "allow_independent_action")
                finally:
                    if os.name != "nt":
                        os.chmod(act_f, 0o644); os.chmod(cls_f, 0o644)

    def test_receiver_envelope_byte_verification_legacy_compat_and_cli_budget(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-rb-") as tmp:
            td = Path(tmp); ws = td / "ws"; ws.mkdir()
            (ws / "spec.md").write_bytes(b"# spec\n")
            g = lwg.create_graph("rb-1", "bytes", "codex", "r228")
            lwg.add_node(g, "ip", "intent_pause", "active", "docs/architecture.md", pauseMarkers=[], mustClose=True,
                         protectedTargets=[{"path": "spec.md", "sha256": _sha256_bytes(b"# spec\n")}])
            lwg.add_node(g, "cr", "capability", "verified", "docs/architecture.md", summary="recv")
            lwg.add_edge(g, "ip", "cr", "governs", "verified", "runtime_observed", 1.0, "docs/architecture.md")
            ev = lwg.export_handoff_envelope(g, "antigravity")
            clen = len(lwg.serialize_handoff_envelope(ev))

            r_ok = lwg.reconcile_handoff_on_target(ev, ws, [])
            self.assertEqual((r_ok["envelopeBytes"], r_ok["declaredEnvelopeBytes"], r_ok["envelopeCompliance"]), (clen, clen, "compact_verified"))
            self.assertTrue(r_ok["envelopeBytesMatch"] and r_ok["compactEnvelopeContractMet"] and not r_ok["legacyOversizeRead"])

            fm = deepcopy(ev); fm["envelopeBytes"] = 777
            rm = lwg.reconcile_handoff_on_target(fm, ws, [])
            self.assertEqual((rm["envelopeBytes"], rm["declaredEnvelopeBytes"], rm["envelopeCompliance"]),
                             (len(lwg.serialize_handoff_envelope(fm)), 777, "compact_declared_mismatch"))
            self.assertFalse(rm["envelopeBytesMatch"] or rm["compactEnvelopeContractMet"])

            lo = deepcopy(ev); lo["capabilities"] = [{"id": "lp", "summary": "X" * 4200, "status": "active", "sourceRef": "docs/architecture.md"}]
            lo["envelopeBytes"] = len(lwg.serialize_handoff_envelope(lo))
            lflen = len(lwg.serialize_handoff_envelope(lo))
            self.assertGreaterEqual(lflen, lwg.MAX_HANDOFF_ENVELOPE_BYTES)
            with self.assertRaises(ValueError):
                lwg.reconcile_handoff_on_target(lo, ws, [])
            rl = lwg.reconcile_handoff_on_target(lo, ws, [], allow_legacy_oversize=True)
            self.assertEqual((rl["envelopeBytes"], rl["envelopeCompliance"]), (lflen, "legacy_oversize_compat"))
            self.assertTrue(rl["legacyOversizeRead"] and not rl["compactEnvelopeContractMet"])

            lf = td / "legacy-oversize.json"; lf.write_bytes(lwg.serialize_handoff_envelope(lo))
            sc = graph_cli("reconcile", "--envelope", lf, "--workspace", ws, check=False)
            self.assertNotEqual(sc.returncode, 0)
            self.assertIn("budget", sc.stderr.decode("utf-8", errors="replace").lower())
            cj = json.loads(graph_cli("reconcile", "--envelope", lf, "--workspace", ws, "--allow-legacy-oversize").stdout.decode("utf-8"))
            self.assertEqual((cj["envelopeBytes"], cj["envelopeCompliance"]), (lflen, "legacy_oversize_compat"))
            self.assertTrue(cj["legacyOversizeRead"] and not cj["compactEnvelopeContractMet"])

            hf = td / "huge.json"; hf.write_bytes(b"{" + b" " * 70000 + b"}")
            self.assertNotEqual(graph_cli("reconcile", "--envelope", hf, "--workspace", ws, "--allow-legacy-oversize", check=False).returncode, 0)

            nl = lwg.serialize_handoff_envelope(ev) + b"\n"
            i2 = (json.dumps(ev, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            self.assertLess(len(i2), lwg.MAX_HANDOFF_ENVELOPE_BYTES)
            for tag, raw in (("nl", nl), ("i2", i2)):
                ff = td / f"{tag}.json"; ff.write_bytes(raw)
                fo = json.loads(graph_cli("reconcile", "--envelope", ff, "--workspace", ws).stdout.decode("utf-8"))
                self.assertEqual((fo["receivedEnvelopeBytes"], fo["envelopeBytes"], fo["canonicalEnvelopeBytes"], fo["envelopeCompliance"]),
                                 (len(raw), len(raw), clen, "compact_noncanonical_format"))
                self.assertFalse(fo["envelopeBytesMatch"] or fo["compactEnvelopeContractMet"])

            pe = deepcopy(ev); pe["capabilities"] = [{"id": f"c{i}", "summary": "pad", "status": "active", "sourceRef": "docs/architecture.md"} for i in range(18)]
            pe["envelopeBytes"] = len(lwg.serialize_handoff_envelope(pe))
            pc = len(lwg.serialize_handoff_envelope(pe))
            self.assertLess(pc, lwg.MAX_HANDOFF_ENVELOPE_BYTES)
            i8 = (json.dumps(pe, ensure_ascii=False, indent=8) + "\n").encode("utf-8")
            self.assertGreaterEqual(len(i8), lwg.MAX_HANDOFF_ENVELOPE_BYTES)
            i8f = td / "i8.json"; i8f.write_bytes(i8)
            self.assertNotEqual(graph_cli("reconcile", "--envelope", i8f, "--workspace", ws, check=False).returncode, 0)
            i8o = json.loads(graph_cli("reconcile", "--envelope", i8f, "--workspace", ws, "--allow-legacy-oversize").stdout.decode("utf-8"))
            self.assertEqual((i8o["receivedEnvelopeBytes"], i8o["canonicalEnvelopeBytes"], i8o["envelopeCompliance"]), (len(i8), pc, "legacy_oversize_compat"))
            self.assertTrue(i8o["legacyOversizeRead"] and not i8o["compactEnvelopeContractMet"])

    def test_unknown_lock_action_id_preserves_leading_and_trailing_whitespace(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-eid-") as tmp:
            ws = Path(tmp) / "ws"; (ws / "sub").mkdir(parents=True)
            for tid, blk, exp in (
                ("eid-1", [" publish-release ", "sub/locked-target.md"], ("blocked_by_unknown_lock", "allow_independent_action", "blocked_by_unknown_lock")),
                ("eid-2", ["publish-release"], ("allow_independent_action", "blocked_by_unknown_lock", "allow_independent_action")),
            ):
                g = lwg.create_graph(tid, "exact id", "codex", "r228")
                lwg.add_node(g, "ip", "intent_pause", "active", "docs/architecture.md", pauseMarkers=[], mustClose=True)
                lwg.add_node(g, "uk", "unknown", "active", "docs/architecture.md", blocksTargets=blk, mustClose=True)
                lwg.add_edge(g, "uk", "ip", "blocks", "verified", "user_bound", 1.0, "docs/architecture.md")
                r = lwg.reconcile_handoff_on_target(lwg.export_handoff_envelope(g, "antigravity"), ws, [
                    {"id": " publish-release ", "kind": "action"}, {"id": "publish-release", "kind": "action"},
                    {"id": "norm-hit", "kind": "write", "targetPath": "./sub//locked-target.md"},
                ])
                by = {d["id"]: d["decision"] for d in r["decisions"]}
                self.assertEqual((by[" publish-release "], by["publish-release"], by["norm-hit"]), exp)
