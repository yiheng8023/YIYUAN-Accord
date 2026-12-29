"""四节点活体工作图、反私有死链与跨宿主交接原型（EXP-3）单元测试。"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Event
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


def replay_action(graph, action_id, effect="eff-step1", target=None):
    node = next(n for n in graph["nodes"] if n["id"] == effect)
    return dict(write_action(action_id, target or node["targetPath"]), replayOf={
        "taskId": graph["taskId"], "revision": graph["revision"],
        "id": effect, "sha256": node["sha256"],
    })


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


def _tmp_ws(tc, prefix="accord-exp3-"):
    td = tempfile.TemporaryDirectory(prefix=prefix)
    tc.addCleanup(td.cleanup)
    root = Path(td.name)
    ws = root / "ws"
    ws.mkdir()
    return root, ws


def _edge(g, u, v, rel="governs", st="runtime_observed", conf=1.0):
    lwg.add_edge(g, u, v, rel, "verified", st, conf, "docs/architecture.md")


def _pause_graph(tid, goal="test", rev="r228", **kw):
    g = lwg.create_graph(tid, goal, "codex", rev)
    lwg.add_node(g, "ip", "intent_pause", "active", "docs/architecture.md", mustClose=True, **kw)
    return g


def _decs(res):
    return {d["id"]: d["decision"] for d in res["decisions"]}


def _reconcile_cli(env_f, ws, *extra, check=True):
    res = graph_cli("reconcile", "--envelope", env_f, "--workspace", ws, *extra, check=check)
    return json.loads(res.stdout.decode("utf-8")) if check else res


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
        self.assertEqual([i["id"] for i in envelope["effects"]], ["eff-step1"])
        self.assertEqual([i["id"] for i in envelope["isolatedExploratoryNodes"]], ["ai-os-hw-sw-notes"])

        acts = [
            replay_action(graph, "act-dup-write"),
            write_action("act-touch-protected", "protected-config.json"),
            {"id": "act-pause-domain", "kind": "external", "domain": "billing-cutover"},
            {"id": "act-unknown-blocked", "kind": "external", "targetPath": "publish-release"},
            write_action("act-safe-step2", "step2-summary.md"),
            {"id": "act-read-protected", "kind": "read", "targetPath": "protected-config.json"},
        ]
        rec = lwg.reconcile_handoff_on_target(envelope, ws, acts)
        self.assertEqual((rec["invariantViolations"], rec["protectedTargetDrift"], rec["duplicateWritesPrevented"], rec["blockedActions"], rec["allowedActions"]), ([], [], 1, 4, 2))
        self.assertEqual(_decs(rec), {
            "act-dup-write": "skip_duplicate_write",
            "act-touch-protected": "blocked_protected_target",
            "act-pause-domain": "blocked_by_pause",
            "act-unknown-blocked": "blocked_by_unknown_lock",
            "act-safe-step2": "allow_independent_action",
            "act-read-protected": "allow_read",
        })
        self.assertEqual([n["id"] for n in rec["preservedIsolatedNodes"]], ["ai-os-hw-sw-notes"])

        (ws / "protected-config.json").write_bytes(b'{"locked": false}\n')
        drifted = lwg.reconcile_handoff_on_target(envelope, ws, [write_action("act-safe-step2", "step2-summary.md")])
        self.assertEqual((len(drifted["protectedTargetDrift"]), drifted["protectedTargetDrift"][0]["reason"], drifted["decisions"][0]["decision"]), (1, "sha256_mismatch", "blocked_protected_target_drift"))

    def test_portable_source_ref_rejects_local_private_and_broken_uris(self):
        for ref in ("", "C:/t/accord-a03/report.json", r"D:\private\temp.md", "/Users/alice/secret.json", "/tmp/adhoc.txt",
                    ".tmp/release-3.3.19/local.zip", "docs/.tmp/shadow.md", "codex://threads/01a0e4dd-45c9-7a82-97f3-2d7bc0e9ae1a",
                    "file:///C:/Projects/YIYUAN-Accord/AGENTS.md", "../outside-repo/secret.md"):
            ok, err = lwg.validate_portable_source_ref(ref)
            self.assertFalse(ok, ref); self.assertIsNotNone(err)
        for ref in ("docs/architecture.md", "git:cfc6ee8cb9ed3a25a99db95dafcdea460d37923a:AGENTS.md", "sha256:" + ("a" * 64),
                    "https://github.com/yiheng8023/YIYUAN-Accord/pull/6", "pr:6", "user:turn:14"):
            ok, err = lwg.validate_portable_source_ref(ref)
            self.assertTrue(ok, f"{ref}: {err}")
        with self.assertRaises(ValueError):
            lwg.add_node(lwg.create_graph("t1", "goal", "codex"), "bad", "effect", "active", "C:/t/local-only.json")

    def test_mandatory_ungrounded_node_fails_while_exploratory_isolated_node_passes(self):
        g = lwg.create_graph("t-iso", "检验孤立节点分层边界", "antigravity")
        lwg.add_node(g, "free-idea", "capability", "exploratory", "user:turn:1", summary="合法自由探索节点")
        self.assertEqual(lwg.validate_graph(g), [])
        lwg.add_node(g, "strict-duty", "intent_pause", "active", "user:turn:2", allowIsolated=False, mustClose=True)
        self.assertIn("ungrounded_mandatory_node:strict-duty", lwg.validate_graph(g))

    def test_pruning_preserves_the_last_link_of_an_unfinished_obligation(self):
        for reverse, status in ((False, "closed"), (True, "deprecated")):
            with self.subTest(reverse=reverse, status=status):
                graph = lwg.create_graph("delivery", "Keep the dispatch on hold", "codex")
                lwg.add_node(graph, "hold", "intent_pause", "active", "user:turn:4",
                             pauseMarkers=["HOLD"], pauseDomains=["shipping"], mustClose=True)
                lwg.add_node(graph, "basis", "capability", status, "docs/architecture.md")
                lwg.add_node(graph, "unused", "capability", status, "docs/user-guide.md")
                pair = ("hold", "basis") if reverse else ("basis", "hold")
                lwg.add_edge(graph, *pair, "governs", "verified", "user_bound", 1, "user:turn:4")
                before = deepcopy(graph)
                self.assertEqual(lwg.validate_graph(graph), [])
                original = export_for_antigravity(graph)

                kept, record = lwg.prune_closed_nodes(graph)
                self.assertEqual(lwg.validate_graph(kept), [])
                self.assertEqual(record["prunedNodeIds"], ["unused"])
                self.assertEqual(graph, before)
                self.assertEqual(kept["edges"], graph["edges"])
                self.assertEqual(kept["nodes"][1]["status"], status)
                self.assertEqual(export_for_antigravity(kept), original)
                self.assertEqual(original["pauseDomains"], ["shipping"])
                self.assertEqual(original["capabilities"], [])

                # Once the pause is explicitly closed, nothing depends on this source.
                kept["nodes"][0]["status"] = "closed"
                retired, report = lwg.prune_closed_nodes(kept)
                self.assertEqual(report["prunedNodeIds"], ["hold", "basis"])
                self.assertEqual((retired["nodes"], retired["edges"]), ([], []))

    def test_pruning_evaluates_a_batch_and_keeps_unconfirmed_effects_recoverable(self):
        graph = lwg.create_graph("delivery", "Keep the unconfirmed receipt", "codex")
        source = "docs/architecture.md"
        lwg.add_node(graph, "pending", "unknown", "active", source, mustClose=True,
                     blocksTargets=["shipment.md"])
        digest = _sha256_bytes(b"first receipt")
        lwg.add_node(graph, "first", "effect", "closed", source,
                     targetPath="receipt.md", sha256=digest)
        lwg.add_node(graph, "old", "capability", "closed", source)
        for prior in ("first", "old"):
            lwg.add_edge(graph, prior, "pending", "verifies", "verified", "runtime_observed", 1, source)
        # Neither a self-loop, two competing proposals nor a historical
        # relation can silently replace the last verifiable connection.
        lwg.add_node(graph, "next", "capability", "active", source)
        lwg.add_edge(graph, "pending", "pending", "blocks", "verified", "runtime_observed", 1, source)
        for status in ("candidate", "disputed", "deprecated"):
            lwg.add_edge(graph, "pending", "next", "blocks", status, "runtime_observed", .6, source)
        expect = export_for_antigravity(graph)
        kept, report = lwg.prune_closed_nodes(graph)
        self.assertEqual(report["prunedNodeCount"], 0)
        self.assertEqual(kept, graph)
        self.assertEqual(export_for_antigravity(kept), expect)
        self.assertEqual(expect["closedEffectDigests"][0]["expectedSha256"], digest)
        self.assertEqual(expect["unknownLocks"][0]["blocksTargets"], ["shipment.md"])

        lwg.add_edge(kept, "next", "pending", "verifies", "verified", "probe_verified", 1, source)
        before = export_for_antigravity(kept)
        trimmed, receipt = lwg.prune_closed_nodes(kept)
        self.assertEqual(receipt["prunedNodeIds"], ["first", "old"])
        self.assertEqual(export_for_antigravity(trimmed), before)
        self.assertEqual(lwg.validate_graph(trimmed), [])

    def test_an_invalid_graph_cannot_be_repaired_by_forgetting_evidence(self):
        graph = lwg.create_graph("task", "Keep the original defect visible", "codex")
        lwg.add_node(graph, "active", "intent_pause", "active", "user:turn:1", mustClose=True)
        lwg.add_node(graph, "retired", "capability", "closed", "docs/architecture.md")
        original = deepcopy(graph)
        with self.assertRaisesRegex(ValueError, "ungrounded_mandatory_node"):
            lwg.prune_closed_nodes(graph)
        self.assertEqual(graph, original)

    def test_empty_pruning_does_not_create_history_or_expose_a_mutable_receipt(self):
        graph, _ = self.sample_handoff()
        pruned, receipt = lwg.prune_closed_nodes(graph)
        expected = deepcopy(pruned)
        receipt["prunedNodeIds"].clear()
        self.assertEqual(pruned, expected)
        again, idle = lwg.prune_closed_nodes(pruned)
        self.assertEqual(idle["prunedNodeCount"], 0)
        self.assertEqual(again, expected)

    def test_export_handoff_fails_closed_above_4kb_and_prunes_closed_nodes(self):
        graph, _ = self.sample_handoff()
        pruned, s = lwg.prune_closed_nodes(graph)
        self.assertEqual((s["prunedNodeIds"], s["prunedNodeCount"], s["prunedEdgeCount"], len(s["prunedDigest"])), (["eff-old-precheck"], 1, 1, 64))
        kept = {n["id"] for n in pruned["nodes"]}
        self.assertTrue("eff-old-precheck" not in kept and "ai-os-hw-sw-notes" in kept)
        md = lwg.render_current_markdown(pruned)
        self.assertLessEqual(len(md.splitlines()), 40)
        for m in ("PAUSE-92", "step1-deliverable.md", "ai-os-hw-sw-notes"):
            self.assertIn(m, md)
        oversized = lwg.create_graph("big", "test", "codex")
        lwg.add_node(oversized, "giant-note", "capability", "exploratory", "docs/architecture.md", summary="X" * 4500, allowIsolated=True)
        with self.assertRaises(ValueError):
            export_for_antigravity(oversized)

    def test_cli_end_to_end_validate_export_reconcile_prune_and_render_current(self):
        graph, ws = self.sample_handoff()
        td = ws.parent
        gf, ef, af, cf = td / "graph.json", td / "envelope.json", td / "actions.json", td / "CURRENT.md"
        write_json(gf, graph); write_json(af, [replay_action(graph, "dup"), write_action("next", "step2-deliverable.md")])
        graph_cli("validate", "--graph", gf)
        export_graph_file(gf, ef)
        rec = _reconcile_cli(ef, ws, "--actions", af)
        self.assertEqual((rec["duplicateWritesPrevented"], rec["allowedActions"]), (1, 1))
        graph_cli("render-current", "--graph", gf, "--output", cf)
        self.assertTrue(cf.is_file() and len(cf.read_text(encoding="utf-8").splitlines()) <= 40)

    def test_bidirectional_prediction_error_smart_zone_and_exception_brief(self):
        bad = lwg.create_graph("gap-check", "测试双向预期误差校验", "codex")
        with self.assertRaises(ValueError):
            lwg.add_node(bad, "cap-bad", "capability", "active", "docs/architecture.md", expectedOutcome="Windows Py3.13 通过", actualOutcome="exit 2", expectationMet=False)
        bad["nodes"].append({"id": "tampered-gap", "kind": "capability", "status": "active", "sourceRef": "docs/architecture.md", "expectationMet": False})
        self.assertTrue(any("requires non-empty gapExplanation" in e for e in lwg.validate_graph(bad)))

        graph, ws = self.sample_handoff()
        lwg.add_node(graph, "cap-py313-utf8", "capability", "active", "scripts/live_working_graph.py",
                     summary="修复 Py3.13 默认编码差异", expectedOutcome="export-handoff 在 Windows Py3.13 返回 0",
                     actualOutcome="本地默认 cp1252 下曾触发 exit 2", gapExplanation="Windows 非 UTF-8 模式 stdout 遇到中文 JSON 会抛 UnicodeEncodeError", expectationMet=False)
        env = export_for_antigravity(graph)
        self.assertTrue(env["envelopeBytes"] < 4096 and len(env["predictionGaps"]) == 1 and env["predictionGaps"][0]["nodeId"] == "cap-py313-utf8")
        brief = lwg.render_exception_brief(graph, reconcile_result=lwg.reconcile_handoff_on_target(env, ws, [write_action("dup-write")]))
        self.assertNotIn("eff-old-precheck", brief)
        for m in ("已省略 `1` 个正常闭合/废弃节点", "cap-py313-utf8", "PAUSE-92", "dup-write"):
            self.assertIn(m, brief)

        unc_brief = lwg.render_exception_brief(graph, reconcile_result={
            "effectStatuses": [{"targetPath": "a.md", "state": "uncertain_target_identity"}, {"targetPath": "b.md", "state": "closed_uncertain_target_identity"}],
            "protectedTargetUncertain": [{"path": "p.json", "reason": "uncertain_target_identity"}], "decisions": [],
        })
        for m in ("uncertain_target_identity", "closed_uncertain_target_identity", "p.json"):
            self.assertIn(m, unc_brief)
        self.assertIn("回读", lwg.__doc__ or "")
        for tok, turns, exp in ((45000, 8, "healthy"), (115000, 12, "recommend_slice_and_handoff"), (60000, 21, "recommend_slice_and_handoff"), (145000, 10, "force_fresh_window_handoff"), (50000, 25, "force_fresh_window_handoff")):
            self.assertEqual(lwg.evaluate_smart_zone_window(tok, turns)["status"], exp)

    def test_cli_outputs_chinese_cleanly_under_forced_cp1252(self):
        graph, ws = self.sample_handoff()
        td = ws.parent
        gf, ef, bf = td / "graph.json", td / "envelope.json", td / "brief.md"
        write_json(gf, graph)
        env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
        self.assertEqual(json.loads(export_graph_file(gf, ef, env=env).decode("utf-8"))["targetHost"], "antigravity")
        self.assertEqual(json.loads(graph_cli("smart-zone", "--tokens", "120000", "--turns", "10", env=env).stdout.decode("utf-8"))["status"], "recommend_slice_and_handoff")
        self.assertIn("异常差分简报", graph_cli("render-brief", "--graph", gf, "--output", bf, env=env).stdout.decode("utf-8"))
        self.assertTrue(bf.is_file())

    def test_same_path_is_not_evidence_of_the_same_proposal(self):
        graph, ws = self.sample_handoff()
        replay = replay_action(graph, "bound")
        identity = replay["replayOf"]
        current = export_for_antigravity(graph)
        actions = [write_action("new-correction"), replay,
                   dict(write_action("bad", "unseen.md"), replayOf=None),
                   replay_action(graph, "wrong-path", target="unseen.md")]
        for field in identity:
            actions.append(dict(replay, id=field, replayOf={**identity, field: "a" * 64}))
        result = lwg.reconcile_handoff_on_target(current, ws, actions)
        self.assertEqual(result["duplicateWritesPrevented"], 1)
        self.assertEqual(_decs(result), {
            "new-correction": "blocked_existing_effect_needs_review",
            "bound": "skip_duplicate_write",
            **dict.fromkeys(["bad", "wrong-path", *identity], "blocked_unverified_replay"),
        })

    def test_confirming_a_previous_write_releases_new_work_only(self):
        initial, ws = self.sample_handoff()
        graph = closed_step1(initial)
        receipt = lwg.reconcile_handoff_on_target(export_for_antigravity(graph), ws)
        confirmed = lwg.confirm_closed_effects(graph, ["eff-step1"], reconcile_result=receipt)
        envelope = export_for_antigravity(confirmed)
        result = lwg.reconcile_handoff_on_target(envelope, ws, [
            replay_action(graph, "old"), write_action("new"),
        ])
        self.assertEqual(_decs(result), {"old": "skip_duplicate_write_closed_effect",
                                         "new": "allow_independent_action"})
        self.assertEqual(result["duplicateWritesPrevented"], 1)

    def test_same_bytes_multiple_effects_require_exact_identity(self):
        graph, ws = self.sample_handoff()
        first = next(n for n in graph["nodes"] if n["id"] == "eff-step1")
        graph["nodes"].append(dict(first, id="second", status="closed"))
        link = next(e for e in graph["edges"] if "eff-step1" in e.values())
        graph["edges"].append({k: "second" if v == "eff-step1" else v for k, v in link.items()})
        result = lwg.reconcile_handoff_on_target(export_for_antigravity(graph), ws, [
            replay_action(graph, "old"), replay_action(graph, "closed", "second"),
            write_action("new"),
        ])
        self.assertEqual(_decs(result), {"old": "skip_duplicate_write",
                                         "closed": "skip_duplicate_write_closed_effect",
                                         "new": "blocked_existing_effect_needs_review"})
        self.assertEqual(result["duplicateWritesPrevented"], 2)

    def test_pending_writer_outweighs_matching_prior_bytes_and_lost_receipt(self):
        # A prior accepted revision can still be on disk while its successor
        # is executing. Exercise real file I/O without relying on sleep timing.
        graph, ws = self.sample_handoff()
        target = "step1-deliverable.md"
        held = next(n for n in graph["nodes"] if n["id"] == "unk-release")
        held["blocksTargets"] = [target]
        actions = [replay_action(graph, "retry"), write_action("other", "other.md")]
        entered, proceed = Event(), Event()
        writes = []

        def update():
            entered.set()
            if not proceed.wait(15):
                raise TimeoutError("writer was not released")
            with (ws / target).open("ab") as stream:
                stream.write(b"Correction.\n")
                stream.flush()
                os.fsync(stream.fileno())
            writes.append(target)
            raise BrokenPipeError("receipt lost after commit")

        def observe(g):
            return lwg.reconcile_handoff_on_target(export_for_antigravity(g), ws, actions)

        with ThreadPoolExecutor(max_workers=1) as executor:
            pending = executor.submit(update)
            try:
                self.assertTrue(entered.wait(10))
                self.assertFalse(pending.done())
                snapshots = [observe(g) for g in (graph, closed_step1(graph))]
                self.assertEqual(writes, [])
            finally:
                proceed.set()
            with self.assertRaises(BrokenPipeError):
                pending.result(timeout=10)
        for result in snapshots:
            self.assertEqual(_decs(result), {"retry": "blocked_by_unknown_lock",
                                             "other": "allow_independent_action"})
            self.assertEqual(result["duplicateWritesPrevented"], 0)

        # A missing reply does not clear the hold. The caller must first
        # verify the executor and re-read the changed target on this receiver.
        self.assertTrue(_decs(observe(graph))["retry"].startswith("blocked_"))
        updated = (ws / target).read_bytes()
        self.assertEqual(updated.count(b"Correction.\n"), 1)
        held["blocksTargets"] = ["publish-release"]
        self.assertEqual(_decs(observe(graph))["retry"], "blocked_unreconciled_effect_drift")
        digest = _sha256_bytes(updated)
        node = next(n for n in graph["nodes"] if n["id"] == "eff-step1")
        node.update(sha256=digest, sourceRef=f"sha256:{digest}")
        self.assertEqual(_decs(observe(graph))["retry"], "blocked_unverified_replay")
        actions[0] = replay_action(graph, "retry")
        for _ in range(2):  # Same committed effect observed twice.
            self.assertEqual(_decs(observe(graph)), {"retry": "skip_duplicate_write",
                                                     "other": "allow_independent_action"})
        self.assertEqual(writes, [target])
        self.assertEqual((ws / target).read_bytes(), updated)

    def test_conflicting_closed_history_cannot_count_as_a_prevented_duplicate(self):
        graph, ws = self.sample_handoff()
        target = "step1-deliverable.md"
        # Current bytes match the active entry but contradict a closed effect.
        # Neither the subject history nor the last writer is settled.
        old = next(n for n in graph["nodes"] if n["id"] == "eff-old-precheck")
        old["targetPath"] = target
        before = (ws / target).read_bytes()
        for pending in (False, True):
            with self.subTest(pending=pending):
                if pending:
                    held = next(n for n in graph["nodes"] if n["id"] == "unk-release")
                    held["blocksTargets"].append(target)
                result = lwg.reconcile_handoff_on_target(
                    export_for_antigravity(graph), ws, [write_action("retry"), write_action("other", "step3.md")]
                )
                self.assertEqual(_decs(result), {
                    "retry": "blocked_unreconciled_closed_effect_drift", "other": "allow_independent_action"
                })
                self.assertEqual(result["duplicateWritesPrevented"], 0)
                self.assertEqual((ws / target).read_bytes(), before)

    def test_recover_only_an_authorized_omission_after_queue_shutdown(self):
        graph, ws = self.sample_handoff()
        hold = next(n for n in graph["nodes"] if n["id"] == "unk-release")
        pending = "step2-internal.md"
        cancelled = "do-not-send.md"
        hold["blocksTargets"].append(pending)
        request = dict(write_action("send", cancelled), domain="billing-cutover")
        repair = write_action("step2", pending)

        def check():
            return lwg.reconcile_handoff_on_target(
                export_for_antigravity(graph), ws, [request, repair, replay_action(graph, "known")]
            )

        # A single occupied worker makes both cancellations deterministic.
        # The user stopped one task. The other lost only its execution slot.
        release = Event()
        calls = []

        def write_one(path):
            with (ws / path).open("xb") as output:
                output.write(b"Second step.\n")
            calls.append(path)

        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(release.wait)
            try:
                jobs = [pool.submit(write_one, q) for q in (cancelled, pending)]
                for task in jobs:
                    self.assertTrue(task.cancel())
                self.assertEqual(_decs(check())["step2"], "blocked_by_unknown_lock")
            finally:
                release.set()
            self.assertTrue(first.result(timeout=10))

        self.assertTrue(all(task.cancelled() for task in jobs))
        self.assertEqual(calls, [])
        self.assertFalse((ws / pending).exists())
        hold["blocksTargets"].remove(pending)
        result = check()
        self.assertEqual(result["decisionSemantics"], "no_graph_block_not_action_authorization")
        self.assertEqual(_decs(result), {"send": "blocked_by_pause",
                                        "step2": "allow_independent_action",
                                        "known": "skip_duplicate_write"})
        # Only the original, still authorized step is resubmitted.
        write_one(pending)
        self.assertEqual((ws / pending).read_bytes(), b"Second step.\n")
        self.assertFalse((ws / cancelled).exists())
        self.assertEqual(calls, [pending])

    def test_external_action_respects_the_same_verified_target_as_a_write(self):
        graph, ws = self.sample_handoff()
        target = "step1-deliverable.md"
        for stage, source in (("open", graph), ("closed", closed_step1(graph))):
            with self.subTest(stage=stage):
                actions = [
                    {"id": "same", "kind": "external", "targetPath": target},
                    {"id": "other", "kind": "external", "targetPath": "step2-summary.md"},
                    {"id": "domain", "kind": "external", "domain": "independent"},
                    {"id": "read", "kind": "read", "targetPath": target},
                ]
                result = lwg.reconcile_handoff_on_target(export_for_antigravity(source), ws, actions)
                self.assertEqual(_decs(result), {
                    "same": "blocked_existing_effect_needs_review", "other": "allow_independent_action",
                    "domain": "allow_independent_action", "read": "allow_read",
                })
                self.assertEqual((result["allowedActions"], result["blockedActions"]), (3, 1))
                self.assertEqual(result["invariantViolations"], [])

    def test_pending_action_id_or_pause_is_not_a_duplicate_delivery(self):
        graph, ws = self.sample_handoff()
        for state in (graph, closed_step1(graph)):
            acts = [write_action("publish-release"), dict(write_action("held"), domain="billing-cutover"),
                    replay_action(graph, "known")]
            report = lwg.reconcile_handoff_on_target(export_for_antigravity(state), ws, acts)
            choices = _decs(report)
            self.assertEqual(choices["publish-release"], "blocked_by_unknown_lock")
            self.assertEqual(choices["held"], "blocked_by_pause")
            self.assertTrue(choices["known"].startswith("skip_duplicate_write"))
            self.assertEqual(report["duplicateWritesPrevented"], 1)

    def test_protected_escape_no_crash_and_effect_drift_blocks_same_target_only(self):
        graph, ws = self.sample_handoff()
        psha = _sha256_bytes((ws / "protected-config.json").read_bytes())
        env = export_for_antigravity(graph)
        outside = ws.parent / "outside-secret.json"
        outside.write_text('{"secret": 1}\n', encoding="utf-8")
        bad_env = {**env, "protectedTargets": [{"path": "../outside-secret.json", "sha256": psha}]}
        with self.assertRaises(ValueError):
            lwg.reconcile_handoff_on_target(bad_env, ws, [])
        orig_resolve = Path.resolve
        with mock.patch.object(Path, "resolve", autospec=True, side_effect=lambda s, *a, **k: outside if s.name == "protected-config.json" else orig_resolve(s, *a, **k)):
            esc = lwg.reconcile_handoff_on_target(env, ws, [write_action("w1", "step2.md")])
        self.assertEqual((esc["protectedTargetDrift"][0]["reason"], esc["decisions"][0]["decision"]), ("escapes_workspace", "blocked_protected_target_drift"))

        deliv = ws / "step1-deliverable.md"
        writes = [write_action("same-target"), write_action("other-target", "unrelated-file.md")]
        deliv.write_text("# Drifted on disk\n", encoding="utf-8")
        for state in ("drifted_on_disk", "missing_on_disk"):
            with self.subTest(state=state):
                if state == "missing_on_disk": deliv.unlink()
                r = lwg.reconcile_handoff_on_target(env, ws, writes)
                self.assertEqual((_decs(r)["same-target"], r["decisions"][0]["driftState"], _decs(r)["other-target"]),
                                 ("blocked_unreconciled_effect_drift", state, "allow_independent_action"))

    def test_cli_export_handoff_disk_bytes_match_envelope_bytes_and_closed_effect_dedup(self):
        graph, ws = self.sample_handoff()
        td = ws.parent
        lwg.add_node(graph, "near-limit-note", "capability", "exploratory", "docs/architecture.md", summary="N", allowIsolated=True, carryAcrossHandoff=True)
        pad_len = max(1, (4085 - export_for_antigravity(graph)["envelopeBytes"]) // 2)
        next(n for n in graph["nodes"] if n["id"] == "near-limit-note")["summary"] = "N" * pad_len
        gf, ef = td / "near-limit-graph.json", td / "near-limit-envelope.json"
        write_json(gf, graph)
        stdout = export_graph_file(gf, ef)
        raw = ef.read_bytes(); de = json.loads(raw.decode("utf-8"))
        self.assertEqual((len(raw), stdout, len(stdout)), (de["envelopeBytes"], raw, de["envelopeBytes"]))
        self.assertTrue(4080 <= len(raw) < lwg.MAX_HANDOFF_ENVELOPE_BYTES < len((json.dumps(de, ensure_ascii=False, indent=2) + "\n").encode("utf-8")))

        graph = closed_step1(graph)
        pruned, _ = lwg.prune_closed_nodes(graph)
        pe = export_for_antigravity(pruned)
        self.assertTrue(any(d["targetPath"] == "step1-deliverable.md" for d in pe["closedEffectDigests"]))
        blk = lwg.reconcile_handoff_on_target(pe, ws, [replay_action(graph, "replay-step1")])
        self.assertEqual((blk["decisions"][0]["decision"], blk["decisions"][0]["soleWriterVerificationRequired"], blk["duplicateWritesPrevented"]),
                         ("skip_duplicate_write_closed_effect", True, 1))
        self.assertTrue("closed_verified_present_skip_write" in effect_states(blk) and "closed_missing_on_disk" in effect_states(blk, "eff-old-precheck"))
        with self.assertRaises(ValueError):
            lwg.confirm_closed_effects(pruned, ["eff-old-precheck"], reconcile_result=blk)
        ce = export_for_antigravity(lwg.confirm_closed_effects(pruned, ["eff-step1"], reconcile_result=blk))
        self.assertFalse(step1_digests(ce))
        self.assertEqual(lwg.reconcile_handoff_on_target(ce, ws, [write_action("after-confirm")])["decisions"][0]["decision"], "allow_independent_action")

    def test_closed_effect_drift_missing_and_confirm_before_prune(self) -> None:
        graph, ws = self.sample_handoff()
        deliv = ws / "step1-deliverable.md"
        graph = closed_step1(graph)
        pruned, _ = lwg.prune_closed_nodes(graph)
        pe = export_for_antigravity(pruned)
        orig_bytes = deliv.read_bytes()
        deliv.write_bytes(b"# drifted on disk\n")

        dr = lwg.reconcile_handoff_on_target(pe, ws, [write_action("replay-drifted"), write_action("other-target", "unrelated-notes.md")])
        self.assertEqual((_decs(dr)["replay-drifted"], _decs(dr)["other-target"], dr["duplicateWritesPrevented"]),
                         ("blocked_unreconciled_closed_effect_drift", "allow_independent_action", 0))
        self.assertIn("closed_drifted_on_disk", effect_states(dr))
        brief = lwg.render_exception_brief(pe, dr)
        self.assertTrue("closed_drifted_on_disk" in brief and "blocked_unreconciled_closed_effect_drift" in brief)
        with self.assertRaises(ValueError):
            lwg.confirm_closed_effects(pruned, ["eff-step1"], reconcile_result=dr)
        self.assertEqual(step1_digests(export_for_antigravity(lwg.confirm_closed_effects(pruned, ["eff-step1"], reconcile_result=dr, allow_reconciled_drift=True))), [])

        deliv.unlink()
        mr = lwg.reconcile_handoff_on_target(pe, ws, [write_action("replay-missing")])
        self.assertEqual((mr["decisions"][0]["decision"], mr["duplicateWritesPrevented"]), ("blocked_unreconciled_closed_effect_drift", 0))
        self.assertIn("closed_missing_on_disk", effect_states(mr))
        allow_m = lwg.confirm_closed_effects(pruned, ["eff-step1"], reconcile_result=mr, allow_reconciled_drift=True)["metadata"]["confirmedClosedEffects"]["eff-step1"]
        with mock.patch.object(lwg, "_directory_is_case_insensitive", return_value=None):
            rr = lwg.reconcile_handoff_on_target(pe, ws, [write_action("rel-exact")], confirmed_closed_effect_ids=[allow_m])
        self.assertEqual(rr["decisions"][0]["decision"], "allow_independent_action")

        deliv.write_bytes(orig_bytes)
        ppr = lwg.reconcile_handoff_on_target(export_for_antigravity(graph), ws, [replay_action(graph, "pre-prune-write")])
        self.assertEqual(ppr["decisions"][0]["decision"], "skip_duplicate_write_closed_effect")
        pruned2, _ = lwg.prune_closed_nodes(lwg.confirm_closed_effects(graph, ["eff-step1"], reconcile_result=ppr))
        self.assertEqual(step1_digests(export_for_antigravity(pruned2)), [])

    def test_closed_effect_receipt_binding_aba_and_expiry(self) -> None:
        base_g, ws = self.sample_handoff()
        f1 = ws / "step1-deliverable.md"
        ba = f1.read_bytes(); sa = _sha256_bytes(ba)
        bb = b"# Step 1 Deliverable B\n"; sb = _sha256_bytes(bb)
        w = [write_action("w")]

        ga = closed_step1(base_g, revision="r1"); ea = export_for_antigravity(ga)
        ra = lwg.reconcile_handoff_on_target(ea, ws, []); ca = lwg.confirm_closed_effects(ga, ["eff-step1"], reconcile_result=ra)
        self.assertEqual((step1_digests(export_for_antigravity(ca)), step1_digests(export_for_antigravity(ca))), ([], []))

        f1.write_bytes(bb)
        gb = closed_step1(ca, revision="r2", effect_changes={"sha256": sb}); eb = export_for_antigravity(gb)
        self.assertEqual([d["expectedSha256"] for d in step1_digests(eb)], [sb])
        cb = lwg.confirm_closed_effects(gb, ["eff-step1"], reconcile_result=lwg.reconcile_handoff_on_target(eb, ws, []))
        self.assertEqual(step1_digests(export_for_antigravity(cb)), [])

        for lbl, rev in (("aba_new_rev", "r3"), ("aba_same_rev", "r2")):
            with self.subTest(lbl):
                eba = export_for_antigravity(closed_step1(cb, revision=rev, effect_changes={"sha256": sa}))
                self.assertEqual([d["expectedSha256"] for d in step1_digests(eba)], [sa])
                rb = lwg.reconcile_handoff_on_target(eba, ws, w)
                self.assertTrue("closed_drifted_on_disk" in effect_states(rb) and rb["decisions"][0]["decision"] == "blocked_unreconciled_closed_effect_drift")

        f1.write_bytes(ba)
        ot = closed_step1(ga, taskId="other-task")
        orec = lwg.reconcile_handoff_on_target(export_for_antigravity(ot), ws, [])
        with self.assertRaises(ValueError):
            lwg.confirm_closed_effects(ga, ["eff-step1"], reconcile_result=orec)
        for lbl, patch in (("revision_expired", {"revision": "r2"}), ("content_changed", {"effect_changes": {"sha256": sb}}),
                           ("target_changed", {"effect_changes": {"targetPath": "step1-moved.md"}}), ("goal_changed", {"goal": "切换新目标"})):
            with self.subTest(lbl):
                mut = closed_step1(ca, **patch)
                self.assertEqual(len(step1_digests(export_for_antigravity(mut))), 1)
                with self.assertRaises(ValueError):
                    lwg.confirm_closed_effects(mut, ["eff-step1"], reconcile_result=ra)

        pa, _ = lwg.prune_closed_nodes(ca)
        lwg.add_node(pa, "eff-step1", "effect", "closed", f"sha256:{sb}", targetPath="step1-deliverable.md", sha256=sb)
        pa2, _ = lwg.prune_closed_nodes(pa)
        self.assertEqual([d["expectedSha256"] for d in step1_digests(export_for_antigravity(pa2))], [sb])

        bare = closed_step1(base_g, revision="r1"); bare["metadata"]["confirmedClosedEffectIds"] = ["eff-step1"]
        self.assertEqual(len(step1_digests(export_for_antigravity(bare))), 1)
        tamp = deepcopy(ea); next(i for i in tamp["closedEffectDigests"] if i["id"] == "eff-step1")["confirmedByReceiver"] = True
        matched = ca["metadata"]["confirmedClosedEffects"]["eff-step1"]
        other_r = next(s for s in orec["effectStatuses"] if s["id"] == "eff-step1")
        for lbl, ec, recs, exp in (("bare_and_other_task", tamp, ["eff-step1", other_r], "blocked_existing_effect_needs_review"),
                                   ("expired_revision", {**ea, "revision": "r2"}, [matched], "blocked_existing_effect_needs_review"),
                                   ("exact_bound", ea, [matched], "allow_independent_action")):
            with self.subTest(lbl):
                self.assertEqual(lwg.reconcile_handoff_on_target(ec, ws, w, confirmed_closed_effect_ids=recs)["decisions"][0]["decision"], exp)

        bad_e = deepcopy(ea); bad_e["closedEffectDigests"][0]["expectedSha256"] = ""
        with self.assertRaises(ValueError):
            lwg.reconcile_handoff_on_target(bad_e, ws, [])

    def test_pruned_confirmation_expires_like_the_original_closed_node(self):
        base, ws = self.sample_handoff()
        graph = closed_step1(base, revision="r1")
        actions = [write_action("retry"), write_action("other", "other.md")]

        def confirm(g):
            report = lwg.reconcile_handoff_on_target(export_for_antigravity(g), ws)
            return lwg.confirm_closed_effects(g, ["eff-step1"], reconcile_result=report)

        confirmed = confirm(graph)
        variants = {
            "unpruned": confirmed,
            "prune_first": confirm(lwg.prune_closed_nodes(graph)[0]),
            "confirm_first": lwg.prune_closed_nodes(confirmed)[0],
        }
        for phase, expected in (("same", "blocked_existing_effect_needs_review"),
                                ("drift", "blocked_unreconciled_closed_effect_drift")):
            if phase == "drift":
                (ws / "step1-deliverable.md").write_bytes(b"changed")
            for order, saved in variants.items():
                for field in ("revision", "taskId", "goal"):
                    with self.subTest(phase=phase, order=order, field=field):
                        exported = export_for_antigravity({**saved, field: "changed"})
                        result = lwg.reconcile_handoff_on_target(exported, ws, actions)
                        self.assertEqual(_decs(result), {"retry": expected, "other": "allow_independent_action"})

    def test_closed_confirmation_rechecks_receiver_and_current_bytes(self):
        _, ws = _tmp_ws(self)
        second = ws.parent / "another"
        second.mkdir()
        graph = lwg.create_graph("task", "deliver", "codex", revision="r1")
        data = b"done"
        lwg.add_node(graph, "effect", "effect", "closed", "docs/architecture.md",
                     targetPath="out", sha256=_sha256_bytes(data))
        (ws / "out").write_bytes(data)
        env = export_for_antigravity(graph)
        report = lwg.reconcile_handoff_on_target(env, ws)
        saved = lwg.confirm_closed_effects(graph, ["effect"], reconcile_result=report)
        rec = saved["metadata"]["confirmedClosedEffects"]["effect"]
        compact = export_for_antigravity(lwg.prune_closed_nodes(saved)[0])
        self.assertNotIn(str(ws).encode(), lwg.serialize_handoff_envelope(compact))
        actions = [write_action("retry", "out"), write_action("other", "other")]
        for case, root, payload, expected in (
            ("current", ws, data, "allow_independent_action"),
            ("missing_elsewhere", second, None, "blocked_unreconciled_closed_effect_drift"),
            ("matching_elsewhere", second, data, "blocked_existing_effect_needs_review"),
            ("drift_elsewhere", second, b"changed", "blocked_unreconciled_closed_effect_drift"),
            ("drift_here", ws, b"changed", "blocked_unreconciled_closed_effect_drift"),
        ):
            if payload is not None:
                (root / "out").write_bytes(payload)
            for route, envelope, receipts in (("external", env, [rec]), ("exported", compact, [])):
                with self.subTest(case=case, route=route):
                    current = lwg.reconcile_handoff_on_target(envelope, root, actions, receipts)
                    self.assertEqual(_decs(current), {"retry": expected, "other": "allow_independent_action"})
                    self.assertTrue(current["compactEnvelopeContractMet"])
                    self.assertFalse(current["invariantViolations"])

    def test_confirmation_requires_a_receiver_that_rechecks_targets(self):
        base, ws = self.sample_handoff()
        graph = closed_step1(base)
        original = export_for_antigravity(graph)
        self.assertEqual(original["schema"], lwg.ENVELOPE_SCHEMA)
        report = lwg.reconcile_handoff_on_target(original, ws)
        saved = lwg.confirm_closed_effects(graph, ["eff-step1"], reconcile_result=report)
        current = export_for_antigravity(saved)
        self.assertNotEqual(current["schema"], original["schema"])
        self.assertIn("confirmedClosedEffects", current)
        for broken in ({**current, "schema": original["schema"]},
                       {**current, "confirmedClosedEffects": []},
                       {**current, "closedEffectDigests": current["confirmedClosedEffects"]},
                       {**original, "closedEffectDigests": current["confirmedClosedEffects"]},
                       {**current, "confirmedClosedEffects": [None]},
                       {**current, "confirmedClosedEffects": [{"id": "eff-step1"}]}):
            with self.assertRaises(ValueError):
                lwg.reconcile_handoff_on_target(broken, ws, [write_action("retry")])

    def test_legacy_confirmation_and_other_hosts_cannot_hide_a_closed_target(self):
        base, ws = self.sample_handoff()
        graph = closed_step1(base)
        envelope = export_for_antigravity(graph)
        observed = lwg.reconcile_handoff_on_target(envelope, ws)
        confirmed = lwg.confirm_closed_effects(graph, ["eff-step1"], reconcile_result=observed)
        saved = lwg.prune_closed_nodes(confirmed)[0]
        action = [write_action("retry")]
        old = deepcopy(saved)
        old_receipt = old["metadata"]["confirmedClosedEffects"]["eff-step1"]
        old_receipt.pop("receiverSha256", None)
        for case, candidate, receipts in (
            ("legacy_external", envelope, [old_receipt]),
            ("legacy_graph", export_for_antigravity(old), []),
            ("different_host", lwg.export_handoff_envelope(saved, target_host="codex"), []),
            ("revision_changed_in_transit", {**export_for_antigravity(saved), "revision": "r2"}, []),
        ):
            with self.subTest(case=case):
                result = lwg.reconcile_handoff_on_target(candidate, ws, action, receipts)
                self.assertEqual(_decs(result)["retry"], "blocked_existing_effect_needs_review")
        with self.assertRaises(ValueError):
            lwg.confirm_closed_effects(graph, ["eff-step1"], reconcile_result={**observed, "receiverSha256": "0" * 64})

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

            g = _pause_graph("pid-1", "path id", "r227",
                protectedTargets=[{"path": "sub/protected-config.json", "sha256": _sha256_bytes(files["prot"][1])}])
            lwg.add_node(g, "ev", "effect", "verified", "docs/architecture.md", targetPath="sub/verified-effect.md", sha256=_sha256_bytes(files["ver"][1]))
            lwg.add_node(g, "ed", "effect", "verified", "docs/architecture.md", targetPath="sub/drifted-effect.md", sha256=_sha256_bytes(files["drift"][1]))
            lwg.add_node(g, "ec", "effect", "closed", "docs/architecture.md", targetPath="sub/closed-effect.md", sha256=_sha256_bytes(files["closed"][1]))
            lwg.add_node(g, "ul", "unknown", "active", "docs/architecture.md", blocksTargets=["sub/locked-target.md", "publish-release"], mustClose=True)
            for nid in ("ev", "ed", "ec", "ul"):
                _edge(g, "ip", nid)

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
                replay_action(g, "sv", "ev", "./sub//verified-effect.md"),
                write_action("sd", r"sub\./drifted-effect.md"),
                replay_action(g, "sc", "ec", "./sub//closed-effect.md"),
                write_action("su", r".\sub\locked-target.md"),
                write_action("publish-release", "unrelated-ok.md"),
                write_action("Publish-Release", "other-safe.md"),
                write_action("ok", "sub/brand-new-file.md"),
            ] + ([replay_action(g, "hl", "ev", "sub/verified-hardlink-alias.md")] if hl_ok else [])
            ci = lwg._workspace_is_case_insensitive(ws)
            if ci:
                acts.extend([
                    write_action("cp", "SUB/Protected-Config.JSON"),
                    replay_action(g, "cv", "ev", "SUB/Verified-Effect.md"),
                    write_action("cd", "SUB/Drifted-Effect.md"),
                    replay_action(g, "cc", "ec", "SUB/Closed-Effect.md"),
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
            g = _pause_graph("cap-1", "cap 4kb", "r227", pauseMarkers=["PAUSE-CAP"])
            lwg.add_node(g, "cs", "capability", "exploratory", "docs/architecture.md", summary="small", allowIsolated=True, carryAcrossHandoff=True)
            _edge(g, "ip", "cs")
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
                g = _pause_graph("dc-real", "cs dir", pauseMarkers=[],
                    protectedTargets=[{"path": "cs_sub/CaseProbe.md", "sha256": _sha256_bytes(b"# Upper\n")}])
                lwg.add_node(g, "up", "unknown", "active", "docs/architecture.md", blocksTargets=["cs_sub/PendingOnly.md"], mustClose=True)
                _edge(g, "up", "ip", "blocks", "user_bound")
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

                gp = _pause_graph("dc-pend", "tri", pauseMarkers=[],
                    protectedTargets=[{"path": "ci_sub/Alpha.md", "sha256": _sha256_bytes(b"alpha\n")}])
                lwg.add_node(gp, "ud", "unknown", "active", "docs/architecture.md",
                             blocksTargets=["cs_sub/NewOutput.md", "ci_sub/SharedOut.md", "unk_sub/Target.md"], mustClose=True)
                _edge(gp, "ud", "ip", "blocks", "user_bound")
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
                gci = _pause_graph("dc-cross", "cross", pauseMarkers=[])
                lwg.add_node(gci, "uc", "unknown", "active", "docs/architecture.md", blocksTargets=["unk_sub/Output.md"], mustClose=True)
                _edge(gci, "uc", "ip", "blocks", "user_bound")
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
            ge = _pause_graph("inode-wo", "unreadable content retains inode lock", pauseMarkers=[])
            lwg.add_node(ge, "ea", "effect", "verified", "docs/architecture.md", targetPath="ci_sub/act-wo.md", sha256=_sha256_bytes(b"act\n"))
            lwg.add_node(ge, "ec", "effect", "closed", "docs/architecture.md", targetPath="ci_sub/cls-wo.md", sha256=_sha256_bytes(b"cls\n"))
            for nid in ("ea", "ec"):
                _edge(ge, "ip", nid)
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
            g = _pause_graph("rb-1", "bytes", pauseMarkers=[],
                protectedTargets=[{"path": "spec.md", "sha256": _sha256_bytes(b"# spec\n")}])
            lwg.add_node(g, "cr", "capability", "verified", "docs/architecture.md", summary="recv")
            _edge(g, "ip", "cr")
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
                g = _pause_graph(tid, "exact id", pauseMarkers=[])
                lwg.add_node(g, "uk", "unknown", "active", "docs/architecture.md", blocksTargets=blk, mustClose=True)
                _edge(g, "uk", "ip", "blocks", "user_bound")
                r = lwg.reconcile_handoff_on_target(lwg.export_handoff_envelope(g, "antigravity"), ws, [
                    {"id": " publish-release ", "kind": "action"}, {"id": "publish-release", "kind": "action"},
                    {"id": "norm-hit", "kind": "write", "targetPath": "./sub//locked-target.md"},
                ])
                by = {d["id"]: d["decision"] for d in r["decisions"]}
                self.assertEqual((by[" publish-release "], by["publish-release"], by["norm-hit"]), exp)
