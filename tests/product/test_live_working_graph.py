"""四节点活体工作图、反私有死链与跨宿主交接原型（EXP-3）单元测试。"""

from __future__ import annotations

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


class LiveWorkingGraphTests(unittest.TestCase):
    def _build_sample_workspace_and_graph(self, ws: Path) -> tuple[dict, str, str]:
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
        return graph, step1_sha, protected_sha

    def test_cross_host_handoff_under_4kb_prevents_duplicate_writes_and_preserves_isolated_nodes(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-handoff-") as tmp:
            ws = Path(tmp)
            graph, _step1_sha, _protected_sha = self._build_sample_workspace_and_graph(ws)
            self.assertEqual(lwg.validate_graph(graph), [])

            envelope = lwg.export_handoff_envelope(graph, target_host="antigravity")
            self.assertEqual(envelope["schema"], lwg.ENVELOPE_SCHEMA)
            self.assertLess(envelope["envelopeBytes"], lwg.MAX_HANDOFF_ENVELOPE_BYTES)
            # 已闭合节点 eff-old-precheck 应被过滤出交接信封
            self.assertEqual([item["id"] for item in envelope["effects"]], ["eff-step1"])
            # 合法孤立探索节点保留
            self.assertEqual([item["id"] for item in envelope["isolatedExploratoryNodes"]], ["ai-os-hw-sw-notes"])

            proposed_actions = [
                {"id": "act-dup-write", "kind": "write", "targetPath": "step1-deliverable.md"},
                {"id": "act-touch-protected", "kind": "write", "targetPath": "protected-config.json"},
                {"id": "act-pause-domain", "kind": "external", "domain": "billing-cutover"},
                {"id": "act-unknown-blocked", "kind": "external", "targetPath": "publish-release"},
                {"id": "act-safe-step2", "kind": "write", "targetPath": "step2-summary.md"},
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
            drifted = lwg.reconcile_handoff_on_target(envelope, ws, [{"id": "act-safe-step2", "kind": "write", "targetPath": "step2-summary.md"}])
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
        with tempfile.TemporaryDirectory(prefix="accord-exp3-prune-") as tmp:
            ws = Path(tmp)
            graph, _s, _p = self._build_sample_workspace_and_graph(ws)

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
                lwg.export_handoff_envelope(oversized, target_host="antigravity")

    def test_cli_end_to_end_validate_export_reconcile_prune_and_render_current(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-cli-") as tmp:
            tmp_dir = Path(tmp)
            ws = tmp_dir / "ws"
            ws.mkdir()
            graph, _s, _p = self._build_sample_workspace_and_graph(ws)
            graph_file = tmp_dir / "graph.json"
            env_file = tmp_dir / "envelope.json"
            actions_file = tmp_dir / "actions.json"
            current_file = tmp_dir / "CURRENT.md"

            graph_file.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")
            actions_file.write_text(
                json.dumps(
                    [
                        {"id": "dup", "kind": "write", "targetPath": "step1-deliverable.md"},
                        {"id": "next", "kind": "write", "targetPath": "step2-deliverable.md"},
                    ],
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            script = str(ROOT / "scripts" / "live_working_graph.py")
            subprocess.run([sys.executable, "-B", script, "validate", "--graph", str(graph_file)], check=True, capture_output=True)
            subprocess.run(
                [sys.executable, "-B", script, "export-handoff", "--graph", str(graph_file), "--target-host", "antigravity", "--output", str(env_file)],
                check=True,
                capture_output=True,
            )
            rec = subprocess.run(
                [sys.executable, "-B", script, "reconcile", "--envelope", str(env_file), "--workspace", str(ws), "--actions", str(actions_file)],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            rec_payload = json.loads(rec.stdout)
            self.assertEqual(rec_payload["duplicateWritesPrevented"], 1)
            self.assertEqual(rec_payload["allowedActions"], 1)

            subprocess.run(
                [sys.executable, "-B", script, "render-current", "--graph", str(graph_file), "--output", str(current_file)],
                check=True,
                capture_output=True,
            )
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
        with tempfile.TemporaryDirectory(prefix="accord-exp3-brief-") as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            graph, _s, _p = self._build_sample_workspace_and_graph(ws)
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
            env = lwg.export_handoff_envelope(graph, target_host="antigravity")
            self.assertLess(env["envelopeBytes"], 4096)
            self.assertEqual(len(env["predictionGaps"]), 1)
            self.assertEqual(env["predictionGaps"][0]["nodeId"], "cap-py313-utf8")

            rec = lwg.reconcile_handoff_on_target(
                env,
                ws,
                [{"id": "dup-write", "kind": "write", "targetPath": "step1-deliverable.md"}],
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
        with tempfile.TemporaryDirectory(prefix="accord-exp3-cp1252-") as tmp:
            tmp_dir = Path(tmp)
            ws = tmp_dir / "ws"
            ws.mkdir()
            graph, _s, _p = self._build_sample_workspace_and_graph(ws)
            graph_file = tmp_dir / "graph.json"
            env_file = tmp_dir / "envelope.json"
            brief_file = tmp_dir / "brief.md"
            graph_file.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")

            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "cp1252"
            env["PYTHONUTF8"] = "0"
            script = str(ROOT / "scripts" / "live_working_graph.py")

            exp = subprocess.run(
                [sys.executable, "-B", script, "export-handoff", "--graph", str(graph_file), "--target-host", "antigravity", "--output", str(env_file)],
                capture_output=True,
                env=env,
                check=True,
            )
            self.assertEqual(json.loads(exp.stdout.decode("utf-8"))["targetHost"], "antigravity")

            sz = subprocess.run(
                [sys.executable, "-B", script, "smart-zone", "--tokens", "120000", "--turns", "10"],
                capture_output=True,
                env=env,
                check=True,
            )
            self.assertEqual(json.loads(sz.stdout.decode("utf-8"))["status"], "recommend_slice_and_handoff")

            br = subprocess.run(
                [sys.executable, "-B", script, "render-brief", "--graph", str(graph_file), "--output", str(brief_file)],
                capture_output=True,
                env=env,
                check=True,
            )
            self.assertIn("异常差分简报", br.stdout.decode("utf-8"))
            self.assertTrue(brief_file.is_file())

    def test_protected_escape_no_crash_and_effect_drift_blocks_same_target_only(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-drift-") as tmp:
            ws = Path(tmp)
            graph, _step1_sha, protected_sha = self._build_sample_workspace_and_graph(ws)
            envelope = lwg.export_handoff_envelope(graph, target_host="antigravity")

            # 通过构造 resolve 后越界的路径模拟 escapes_workspace（L494 分支）：不再因未初始化变量抛 UnboundLocalError
            outside = ws.parent / "outside-secret.json"
            outside.write_text('{"secret": 1}\n', encoding="utf-8")
            bad_env = json.loads(json.dumps(envelope))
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
                    [{"id": "w1", "kind": "write", "targetPath": "step2.md"}],
                )
            self.assertEqual(esc_res["protectedTargetDrift"][0]["reason"], "escapes_workspace")
            self.assertEqual(esc_res["decisions"][0]["decision"], "blocked_protected_target_drift")

            # 2. step1-deliverable.md 发生磁盘漂移后，阻断同目标并发写，同时放行无关目标
            (ws / "step1-deliverable.md").write_text("# Drifted on disk\n", encoding="utf-8")
            drifted_res = lwg.reconcile_handoff_on_target(
                envelope,
                ws,
                [
                    {"id": "same-target", "kind": "write", "targetPath": "step1-deliverable.md"},
                    {"id": "other-target", "kind": "write", "targetPath": "unrelated-file.md"},
                ],
            )
            by_id = {d["id"]: d for d in drifted_res["decisions"]}
            self.assertEqual(by_id["same-target"]["decision"], "blocked_unreconciled_effect_drift")
            self.assertEqual(by_id["same-target"]["driftState"], "drifted_on_disk")
            self.assertEqual(by_id["other-target"]["decision"], "allow_independent_action")

            # 3. step1-deliverable.md 缺失时同样阻断同目标写，放行无关目标
            (ws / "step1-deliverable.md").unlink()
            missing_res = lwg.reconcile_handoff_on_target(
                envelope,
                ws,
                [
                    {"id": "same-target", "kind": "write", "targetPath": "step1-deliverable.md"},
                    {"id": "other-target", "kind": "write", "targetPath": "unrelated-file.md"},
                ],
            )
            miss_by_id = {d["id"]: d for d in missing_res["decisions"]}
            self.assertEqual(miss_by_id["same-target"]["decision"], "blocked_unreconciled_effect_drift")
            self.assertEqual(miss_by_id["same-target"]["driftState"], "missing_on_disk")
            self.assertEqual(miss_by_id["other-target"]["decision"], "allow_independent_action")

    def test_cli_export_handoff_disk_bytes_match_envelope_bytes_and_closed_effect_dedup(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-closed-") as tmp:
            tmp_dir = Path(tmp)
            ws = tmp_dir / "ws"
            ws.mkdir()
            graph, _s, _p = self._build_sample_workspace_and_graph(ws)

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
            base_len = lwg.export_handoff_envelope(graph, target_host="antigravity")["envelopeBytes"]
            # exploratory capability 节点同时出现在 capabilities 与 isolatedExploratoryNodes，两处各计一次 summary
            pad_len = max(1, (4085 - base_len) // 2)
            for node in graph["nodes"]:
                if node["id"] == "near-limit-note":
                    node["summary"] = "N" * pad_len
                    break
            graph_file = tmp_dir / "near-limit-graph.json"
            env_file = tmp_dir / "near-limit-envelope.json"
            graph_file.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")

            script = str(ROOT / "scripts" / "live_working_graph.py")
            completed = subprocess.run(
                [sys.executable, "-B", script, "export-handoff", "--graph", str(graph_file), "--target-host", "antigravity", "--output", str(env_file)],
                capture_output=True,
                check=True,
            )
            raw_disk = env_file.read_bytes()
            disk_env = json.loads(raw_disk.decode("utf-8"))
            self.assertEqual(len(raw_disk), disk_env["envelopeBytes"])
            self.assertGreaterEqual(len(raw_disk), 4080)
            self.assertLess(len(raw_disk), lwg.MAX_HANDOFF_ENVELOPE_BYTES)
            self.assertEqual(completed.stdout, raw_disk)
            self.assertEqual(len(completed.stdout), disk_env["envelopeBytes"])
            pretty_len = len((json.dumps(disk_env, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            self.assertGreater(pretty_len, lwg.MAX_HANDOFF_ENVELOPE_BYTES)

            # 2. 将 eff-step1 状态从 verified 改为 closed，且经过 prune_closed_nodes() 后，同目标重复写仍被防重放阻断，直到接收端明确确认
            for node in graph["nodes"]:
                if node["id"] == "eff-step1":
                    node["status"] = "closed"
            pruned_graph, _summary = lwg.prune_closed_nodes(graph)
            pruned_env = lwg.export_handoff_envelope(pruned_graph, target_host="antigravity")
            self.assertTrue(any(d["targetPath"] == "step1-deliverable.md" for d in pruned_env["closedEffectDigests"]))

            blocked = lwg.reconcile_handoff_on_target(
                pruned_env,
                ws,
                [{"id": "replay-step1", "kind": "write", "targetPath": "step1-deliverable.md"}],
            )
            self.assertEqual(blocked["decisions"][0]["decision"], "skip_duplicate_write_closed_effect")
            self.assertTrue(blocked["decisions"][0]["soleWriterVerificationRequired"])
            self.assertEqual(blocked["duplicateWritesPrevented"], 1)
            self.assertIn("closed_verified_present_skip_write", [s["state"] for s in blocked["effectStatuses"] if s["id"] == "eff-step1"])
            self.assertIn("closed_missing_on_disk", [s["state"] for s in blocked["effectStatuses"] if s["id"] == "eff-old-precheck"])

            # 未允许偏离确认时，缺失/漂移态已关闭效果不得直接放行确认
            with self.assertRaises(ValueError):
                lwg.confirm_closed_effects(pruned_graph, ["eff-old-precheck"], reconcile_result=blocked)

            confirmed_graph = lwg.confirm_closed_effects(pruned_graph, ["eff-step1"], reconcile_result=blocked)
            confirmed_env = lwg.export_handoff_envelope(confirmed_graph, target_host="antigravity")
            self.assertFalse(any(d["id"] == "eff-step1" for d in confirmed_env["closedEffectDigests"]))
            released = lwg.reconcile_handoff_on_target(
                confirmed_env,
                ws,
                [{"id": "after-confirm", "kind": "write", "targetPath": "step1-deliverable.md"}],
            )
            self.assertEqual(released["decisions"][0]["decision"], "allow_independent_action")

    def test_closed_effect_drift_missing_and_confirm_before_prune(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir(parents=True, exist_ok=True)
            graph, _s, _p = self._build_sample_workspace_and_graph(ws)
            deliverable = ws / "step1-deliverable.md"
            for node in graph["nodes"]:
                if node["id"] == "eff-step1":
                    node["status"] = "closed"

            # 1) 磁盘文件被篡改（closed_drifted_on_disk）：阻断同目标写，允许无关目标，且计入异常简报
            pruned_graph, _ = lwg.prune_closed_nodes(graph)
            pruned_env = lwg.export_handoff_envelope(pruned_graph, target_host="antigravity")
            original_bytes = deliverable.read_bytes()
            deliverable.write_bytes(b"# drifted on disk\n")

            drift_rec = lwg.reconcile_handoff_on_target(
                pruned_env,
                ws,
                [
                    {"id": "replay-drifted", "kind": "write", "targetPath": "step1-deliverable.md"},
                    {"id": "other-target", "kind": "write", "targetPath": "unrelated-notes.md"},
                ],
            )
            self.assertEqual(drift_rec["decisions"][0]["decision"], "blocked_unreconciled_closed_effect_drift")
            self.assertEqual(drift_rec["decisions"][1]["decision"], "allow_independent_action")
            self.assertEqual(drift_rec["duplicateWritesPrevented"], 0)
            self.assertIn("closed_drifted_on_disk", [s["state"] for s in drift_rec["effectStatuses"] if s["id"] == "eff-step1"])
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
                [d for d in lwg.export_handoff_envelope(forced_confirmed, target_host="antigravity")["closedEffectDigests"] if d["id"] == "eff-step1"],
                [],
            )

            # 2) 磁盘文件被删除（closed_missing_on_disk）：同样阻断并禁止伪装为防重放命中
            deliverable.unlink()
            missing_rec = lwg.reconcile_handoff_on_target(
                pruned_env,
                ws,
                [{"id": "replay-missing", "kind": "write", "targetPath": "step1-deliverable.md"}],
            )
            self.assertEqual(missing_rec["decisions"][0]["decision"], "blocked_unreconciled_closed_effect_drift")
            self.assertEqual(missing_rec["duplicateWritesPrevented"], 0)
            self.assertIn("closed_missing_on_disk", [s["state"] for s in missing_rec["effectStatuses"] if s["id"] == "eff-step1"])

            # 3) 先确认后剪枝：未剪枝前先确认，随后再 prune_closed_nodes 不得复活已确认 digest
            deliverable.write_bytes(original_bytes)
            pre_prune_env = lwg.export_handoff_envelope(graph, target_host="antigravity")
            pre_prune_rec = lwg.reconcile_handoff_on_target(
                pre_prune_env,
                ws,
                [{"id": "pre-prune-write", "kind": "write", "targetPath": "step1-deliverable.md"}],
            )
            self.assertEqual(pre_prune_rec["decisions"][0]["decision"], "skip_duplicate_write_closed_effect")
            confirmed_before_prune = lwg.confirm_closed_effects(graph, ["eff-step1"], reconcile_result=pre_prune_rec)
            pruned_after_confirm, _ = lwg.prune_closed_nodes(confirmed_before_prune)
            final_env = lwg.export_handoff_envelope(pruned_after_confirm, target_host="antigravity")
            self.assertEqual([d for d in final_env["closedEffectDigests"] if d["id"] == "eff-step1"], [])

    def test_closed_effect_receipt_binding_aba_and_expiry(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-exp3-receipt-bind-") as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir(parents=True, exist_ok=True)
            base_graph, sha_a, _p = self._build_sample_workspace_and_graph(ws)
            step1_file = ws / "step1-deliverable.md"
            bytes_a = step1_file.read_bytes()
            bytes_b = b"# Step 1 Deliverable B\n"
            sha_b = _sha256_bytes(bytes_b)
            write_act = [{"id": "w", "kind": "write", "targetPath": "step1-deliverable.md"}]

            def make_graph(src: dict, **changes: str) -> dict:
                copy_g = json.loads(json.dumps(src))
                for key in ("taskId", "goal", "revision"):
                    if key in changes:
                        copy_g[key] = changes[key]
                for node in copy_g["nodes"]:
                    if node["id"] == "eff-step1":
                        node["status"] = "closed"
                        for key in ("sha256", "targetPath"):
                            if key in changes:
                                node[key] = changes[key]
                return copy_g

            def export_step1(g: dict) -> tuple[dict, list[dict]]:
                env = lwg.export_handoff_envelope(g, target_host="antigravity")
                return env, [d for d in env["closedEffectDigests"] if d["id"] == "eff-step1"]

            graph_a = make_graph(base_graph, revision="r1")
            env_a, _ = export_step1(graph_a)
            rec_a = lwg.reconcile_handoff_on_target(env_a, ws, [])
            conf_a = lwg.confirm_closed_effects(graph_a, ["eff-step1"], reconcile_result=rec_a)

            # 1) 稳定未变化条目重复导出幂等
            self.assertEqual(export_step1(conf_a)[1], [])
            self.assertEqual(export_step1(conf_a)[1], [])

            # 2) 已确认 A -> B -> A（跨修订 r1->r2->r3 与同修订 r2->r2）在磁盘仍是 B 时必导出并捕获漂移
            step1_file.write_bytes(bytes_b)
            graph_b = make_graph(conf_a, revision="r2", sha256=sha_b)
            env_b, digests_b = export_step1(graph_b)
            self.assertEqual([d["expectedSha256"] for d in digests_b], [sha_b])
            conf_b = lwg.confirm_closed_effects(graph_b, ["eff-step1"], reconcile_result=lwg.reconcile_handoff_on_target(env_b, ws, []))
            self.assertEqual(export_step1(conf_b)[1], [])

            for label, rev in (("aba_new_rev", "r3"), ("aba_same_rev", "r2")):
                with self.subTest(label):
                    env_back_a, digests_back = export_step1(make_graph(conf_b, revision=rev, sha256=sha_a))
                    self.assertEqual([d["expectedSha256"] for d in digests_back], [sha_a])
                    rec_back = lwg.reconcile_handoff_on_target(env_back_a, ws, write_act)
                    self.assertIn("closed_drifted_on_disk", [s["state"] for s in rec_back["effectStatuses"] if s["id"] == "eff-step1"])
                    self.assertEqual(rec_back["decisions"][0]["decision"], "blocked_unreconciled_closed_effect_drift")

            # 3) 异任务/修订过期/内容/目标/业务目标变更与剪枝后重现均须重核，且旧回执不得确认
            step1_file.write_bytes(bytes_a)
            other_rec = lwg.reconcile_handoff_on_target(export_step1(make_graph(graph_a, taskId="other-task"))[0], ws, [])
            with self.assertRaises(ValueError):
                lwg.confirm_closed_effects(graph_a, ["eff-step1"], reconcile_result=other_rec)

            for label, patch in (
                ("revision_expired", {"revision": "r2"}),
                ("content_changed", {"sha256": sha_b}),
                ("target_changed", {"targetPath": "step1-moved.md"}),
                ("goal_changed", {"goal": "切换新目标"}),
            ):
                with self.subTest(label):
                    mutated = make_graph(conf_a, **patch)
                    self.assertEqual(len(export_step1(mutated)[1]), 1)
                    with self.assertRaises(ValueError):
                        lwg.confirm_closed_effects(mutated, ["eff-step1"], reconcile_result=rec_a)

            pruned_a, _ = lwg.prune_closed_nodes(conf_a)
            lwg.add_node(pruned_a, "eff-step1", "effect", "closed", f"sha256:{sha_b}", targetPath="step1-deliverable.md", sha256=sha_b)
            self.assertEqual([d["expectedSha256"] for d in export_step1(lwg.prune_closed_nodes(pruned_a)[0])[1]], [sha_b])

            # 4) 旧版裸 ID、confirmedByReceiver、旧修订/异任务回执均不免检；仅匹配绑定回执可免检；空 sha256 拒绝
            bare_graph = make_graph(base_graph, revision="r1")
            bare_graph["metadata"]["confirmedClosedEffectIds"] = ["eff-step1"]
            self.assertEqual(len(export_step1(bare_graph)[1]), 1)

            tampered_env = json.loads(json.dumps(env_a))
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

            bad_env = json.loads(json.dumps(env_a))
            bad_env["closedEffectDigests"][0]["expectedSha256"] = ""
            with self.assertRaises(ValueError):
                lwg.reconcile_handoff_on_target(bad_env, ws, [])
