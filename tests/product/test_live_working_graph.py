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


def graph_cli(command, *args, env=None):
    return subprocess.run(
        [sys.executable, "-B", ROOT / "scripts" / "live_working_graph.py", command, *args],
        capture_output=True, check=True, env=env,
    ).stdout


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def export_graph_file(graph_path, envelope_path, *, env=None):
    return graph_cli(
        "export-handoff", "--graph", graph_path, "--target-host", "antigravity",
        "--output", envelope_path, env=env,
    )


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
        ).decode("utf-8"))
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
        zone = graph_cli("smart-zone", "--tokens", "120000", "--turns", "10", env=env)
        self.assertEqual(json.loads(zone.decode("utf-8"))["status"], "recommend_slice_and_handoff")
        brief = graph_cli("render-brief", "--graph", graph_file, "--output", brief_file, env=env)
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
                {"id": "slash-prot", "kind": "write", "targetPath": r".\sub\.\protected-config.json"},
                {"id": "slash-ver", "kind": "write", "targetPath": "./sub//verified-effect.md"},
                {"id": "slash-drift", "kind": "write", "targetPath": r"sub\./drifted-effect.md"},
                {"id": "slash-closed", "kind": "write", "targetPath": "./sub//closed-effect.md"},
                {"id": "slash-unk-path", "kind": "write", "targetPath": r".\sub\locked-target.md"},
                {"id": "publish-release", "kind": "write", "targetPath": "unrelated-ok.md"},
                {"id": "Publish-Release", "kind": "write", "targetPath": "other-safe.md"},
                {"id": "unrelated-allow", "kind": "write", "targetPath": "sub/brand-new-file.md"},
            ]
            if hardlink_created:
                actions.append({"id": "hardlink-ver", "kind": "write", "targetPath": "sub/verified-hardlink-alias.md"})

            case_insensitive = lwg._workspace_is_case_insensitive(ws)
            if case_insensitive:
                actions.extend([
                    {"id": "ci-prot", "kind": "write", "targetPath": "SUB/Protected-Config.JSON"},
                    {"id": "ci-ver", "kind": "write", "targetPath": "SUB/Verified-Effect.md"},
                    {"id": "ci-drift", "kind": "write", "targetPath": "SUB/Drifted-Effect.md"},
                    {"id": "ci-closed", "kind": "write", "targetPath": "SUB/Closed-Effect.md"},
                    {"id": "ci-unk-path", "kind": "write", "targetPath": "SUB/Locked-Target.md"},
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
                env,
                ws,
                [{"id": "after-compat-receipt", "kind": "write", "targetPath": "sub/closed-effect.md"}],
                confirmed_closed_effect_ids=[matched_receipt],
            )
            self.assertEqual(released["decisions"][0]["decision"], "allow_independent_action")

    def test_export_handoff_hard_caps_max_bytes_under_4kb_in_api_and_cli(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-cap-") as tmp:
            tmp_dir = Path(tmp)
            graph = lwg.create_graph(task_id="cap-01", goal="强制封顶 4096 字节上限", source_host="codex", revision="r227")
            lwg.add_node(
                graph,
                node_id="intent-p",
                kind="intent_pause",
                status="active",
                source_ref="docs/architecture.md",
                pauseMarkers=["PAUSE-CAP"],
                mustClose=True,
            )
            lwg.add_node(
                graph,
                node_id="cap-small",
                kind="capability",
                status="exploratory",
                source_ref="docs/architecture.md",
                summary="small exploratory node",
                allowIsolated=True,
                carryAcrossHandoff=True,
            )
            lwg.add_edge(
                graph,
                from_id="intent-p",
                to_id="cap-small",
                relation_type="governs",
                relation_status="verified",
                source_type="runtime_observed",
                confidence=1.0,
                source_ref="docs/architecture.md",
            )
            small_graph_file = tmp_dir / "small.json"
            small_graph_file.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")

            # 1) API 与 CLI 均严禁将 max_bytes 放宽超过 MAX_HANDOFF_ENVELOPE_BYTES (4096)
            with self.assertRaises(ValueError):
                lwg.export_handoff_envelope(graph, target_host="antigravity", max_bytes=5000)

            script = str(ROOT / "scripts" / "live_working_graph.py")
            relaxed_cli = subprocess.run(
                [sys.executable, "-B", script, "export-handoff", "--graph", str(small_graph_file), "--target-host", "antigravity", "--max-bytes", "5000"],
                capture_output=True,
            )
            self.assertNotEqual(relaxed_cli.returncode, 0)

            # 2) 收紧上限（如 2048 B）：小图可通过、超限图（>4096 B 或 >2048 B）必须拒绝
            lwg.add_node(
                graph,
                node_id="big-note",
                kind="capability",
                status="exploratory",
                source_ref="docs/architecture.md",
                summary="B" * 2400,
                allowIsolated=True,
                carryAcrossHandoff=True,
            )
            big_graph_file = tmp_dir / "big.json"
            big_graph_file.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")

            with self.assertRaises(ValueError):
                lwg.export_handoff_envelope(graph, target_host="antigravity", max_bytes=6000)
            over_cli = subprocess.run(
                [sys.executable, "-B", script, "export-handoff", "--graph", str(big_graph_file), "--target-host", "antigravity", "--max-bytes", "6000"],
                capture_output=True,
            )
            self.assertNotEqual(over_cli.returncode, 0)

            tight_out = tmp_dir / "tight.json"
            tight_ok = subprocess.run(
                [sys.executable, "-B", script, "export-handoff", "--graph", str(small_graph_file), "--target-host", "antigravity", "--max-bytes", "2048", "--output", str(tight_out)],
                capture_output=True,
            )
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

            # 1) 验证单目录探测不依赖工作区在父目录中的表现：即使父目录存在大小写混名或探测不敏感，也按子目录自身规则判断
            if os.name == "nt":
                with mock.patch.object(lwg, "_windows_directory_case_insensitive", side_effect=lambda d: Path(d) != cs_dir.resolve()):
                    self.assertTrue(lwg._directory_is_case_insensitive(ws))
                    self.assertFalse(lwg._directory_is_case_insensitive(cs_dir))
                    self.assertTrue(lwg._directory_is_case_insensitive(ci_dir))
            else:
                (ws / "MixedEntry.txt").write_bytes(b"entry\n")
                self.assertFalse(lwg._directory_is_case_insensitive(cs_dir))

            # 2) 按当前真实文件系统独立核对双文件身份（在区分大小写的真目录下必须互不误阻断）
            probe_upper = cs_dir / "CaseProbe.md"
            probe_lower = cs_dir / "caseprobe.md"
            probe_upper.write_bytes(b"# Upper\n")
            if not probe_lower.exists():
                probe_lower.write_bytes(b"# Lower\n")
                self.assertFalse(os.path.samefile(probe_upper, probe_lower))
                self.assertNotEqual(probe_upper.stat().st_ino, probe_lower.stat().st_ino)
                graph = lwg.create_graph(task_id="dircase-real", goal="验证真实大小写敏感目录互不误阻", source_host="codex", revision="r228")
                lwg.add_node(
                    graph,
                    node_id="intent-p",
                    kind="intent_pause",
                    status="active",
                    source_ref="docs/architecture.md",
                    pauseMarkers=[],
                    protectedTargets=[{"path": "cs_sub/CaseProbe.md", "sha256": _sha256_bytes(b"# Upper\n")}],
                    mustClose=True,
                )
                lwg.add_node(
                    graph,
                    node_id="unknown-p",
                    kind="unknown",
                    status="active",
                    source_ref="docs/architecture.md",
                    blocksTargets=["cs_sub/PendingOnly.md"],
                    mustClose=True,
                )
                lwg.add_edge(graph, "unknown-p", "intent-p", "blocks", "verified", "user_bound", 1.0, "docs/architecture.md")
                env = lwg.export_handoff_envelope(graph, target_host="antigravity")
                res = lwg.reconcile_handoff_on_target(
                    env,
                    ws,
                    [
                        {"id": "write-lower-real", "kind": "write", "targetPath": "cs_sub/caseprobe.md"},
                        {"id": "write-upper-real", "kind": "write", "targetPath": "cs_sub/CaseProbe.md"},
                        {"id": "write-pending-diffcase", "kind": "write", "targetPath": "cs_sub/pendingonly.md"},
                        {"id": "write-pending-samecase", "kind": "write", "targetPath": "cs_sub/PendingOnly.md"},
                    ],
                )
                by_id = {d["id"]: d["decision"] for d in res["decisions"]}
                self.assertEqual(by_id["write-lower-real"], "allow_independent_action")
                self.assertEqual(by_id["write-upper-real"], "blocked_protected_target")
                self.assertEqual(by_id["write-pending-diffcase"], "allow_independent_action")
                self.assertEqual(by_id["write-pending-samecase"], "blocked_by_unknown_lock")

            # 3) 无论在 Windows 还是 POSIX：已有文件以 st_ino 为唯一身份且不同子目录的未创建输出按各自父目录规则判别
            existing_a = ci_dir / "Alpha.md"
            existing_b = ci_dir / "Beta.md"
            existing_a.write_bytes(b"alpha\n")
            existing_b.write_bytes(b"beta\n")
            self.assertFalse(os.path.samefile(existing_a, existing_b))
            with mock.patch.object(lwg, "_directory_is_case_insensitive", side_effect=lambda d: Path(d).name != "cs_sub"):
                # 验证两个已有独立 inode 的文件绝不因任何折叠逻辑混为一谈
                keys_a, _, ok_a = lwg._workspace_path_keys(ws, "ci_sub/Alpha.md")
                keys_b, _, ok_b = lwg._workspace_path_keys(ws, "ci_sub/Beta.md")
                self.assertTrue(ok_a and ok_b)
                self.assertEqual(keys_a, frozenset({("stat", existing_a.resolve().stat().st_dev, existing_a.resolve().stat().st_ino)}))
                self.assertFalse(bool(keys_a & keys_b))

                # 验证尚未创建文件按各自实际父目录独立确定大小写语义：cs_sub 区分、ci_sub 不区分
                graph_pending = lwg.create_graph(task_id="dircase-pending", goal="按实际父目录独立判断未创建输出", source_host="codex", revision="r228")
                lwg.add_node(
                    graph_pending,
                    node_id="intent-p",
                    kind="intent_pause",
                    status="active",
                    source_ref="docs/architecture.md",
                    pauseMarkers=[],
                    mustClose=True,
                )
                lwg.add_node(
                    graph_pending,
                    node_id="unk-dirs",
                    kind="unknown",
                    status="active",
                    source_ref="docs/architecture.md",
                    blocksTargets=["cs_sub/NewOutput.md", "ci_sub/SharedOut.md"],
                    mustClose=True,
                )
                lwg.add_edge(graph_pending, "unk-dirs", "intent-p", "blocks", "verified", "user_bound", 1.0, "docs/architecture.md")
                env_pending = lwg.export_handoff_envelope(graph_pending, target_host="antigravity")
                res_pending = lwg.reconcile_handoff_on_target(
                    env_pending,
                    ws,
                    [
                        {"id": "cs-diff-case", "kind": "write", "targetPath": "cs_sub/newoutput.md"},
                        {"id": "cs-exact-case", "kind": "write", "targetPath": "cs_sub/NewOutput.md"},
                        {"id": "ci-diff-case", "kind": "write", "targetPath": "ci_sub/sharedout.md"},
                    ],
                )
                by_pending = {d["id"]: d["decision"] for d in res_pending["decisions"]}
                self.assertEqual(by_pending["cs-diff-case"], "allow_independent_action")
                self.assertEqual(by_pending["cs-exact-case"], "blocked_by_unknown_lock")
                self.assertEqual(by_pending["ci-diff-case"], "blocked_by_unknown_lock")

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
            strict_cli = subprocess.run(
                [sys.executable, "-B", script, "reconcile", "--envelope", str(legacy_file), "--workspace", str(ws)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertNotEqual(strict_cli.returncode, 0)
            self.assertIn("budget", strict_cli.stderr.lower())

            compat_cli = subprocess.run(
                [sys.executable, "-B", script, "reconcile", "--envelope", str(legacy_file), "--workspace", str(ws), "--allow-legacy-oversize"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            compat_json = json.loads(compat_cli.stdout)
            self.assertEqual(compat_json["envelopeBytes"], legacy_final_len)
            self.assertTrue(compat_json["legacyOversizeRead"])
            self.assertFalse(compat_json["compactEnvelopeContractMet"])
            self.assertEqual(compat_json["envelopeCompliance"], "legacy_oversize_compat")

            huge_file = tmp_dir / "huge.json"
            huge_file.write_bytes(b"{" + b" " * 70000 + b"}")
            huge_cli = subprocess.run(
                [sys.executable, "-B", script, "reconcile", "--envelope", str(huge_file), "--workspace", str(ws), "--allow-legacy-oversize"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertNotEqual(huge_cli.returncode, 0)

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
