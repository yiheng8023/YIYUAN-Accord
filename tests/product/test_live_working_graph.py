"""四节点活体工作图、反私有死链与跨宿主交接原型（EXP-3）单元测试。"""

from __future__ import annotations

from collections import UserDict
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
            write_action("act-dup-write"),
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
        write_json(gf, graph); write_json(af, [write_action("dup"), write_action("next", "step2-deliverable.md")])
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
        blk = lwg.reconcile_handoff_on_target(pe, ws, [write_action("replay-step1")])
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
        ppr = lwg.reconcile_handoff_on_target(export_for_antigravity(graph), ws, [write_action("pre-prune-write")])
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
        for lbl, ec, recs, exp in (("bare_and_other_task", tamp, ["eff-step1", other_r], "skip_duplicate_write_closed_effect"),
                                   ("expired_revision", {**ea, "revision": "r2"}, [matched], "skip_duplicate_write_closed_effect"),
                                   ("exact_bound", ea, [matched], "allow_independent_action")):
            with self.subTest(lbl):
                self.assertEqual(lwg.reconcile_handoff_on_target(ec, ws, w, confirmed_closed_effect_ids=recs)["decisions"][0]["decision"], exp)

        bad_e = deepcopy(ea); bad_e["closedEffectDigests"][0]["expectedSha256"] = ""
        with self.assertRaises(ValueError):
            lwg.reconcile_handoff_on_target(bad_e, ws, [])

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

    _EXT_URI = "ext://mailer/quote-123"
    _SEND_OP = {"id": "send-quote", "kind": "external_write"}
    _NIGHT_OP = {"id": "night-log", "kind": "conversation", "domain": "ops"}
    _QUOTE_OPS = [_SEND_OP, _NIGHT_OP]

    @staticmethod
    def _pair_graph(source_ref="user:turn:3", hold_one_targets=("send",), hold_two_confirmed=False):
        graph = lwg.create_graph("TASK-PAIR", "pair pause isolation", "codex", "r1")
        lwg.add_node(
            graph, "hold-send", "intent_pause", "active", source_ref,
            pauseMarkers=["H1"], pauseDomains=list(hold_one_targets), appliesTo=list(hold_one_targets),
            requiredApprovers=["owner"], allowIsolated=True, mustClose=True,
        )
        confirmations = [{"approver": "owner", "sourceRef": "user:turn:9"}] if hold_two_confirmed else []
        lwg.add_node(
            graph, "hold-pub", "intent_pause", "active", source_ref,
            pauseMarkers=["H2"], pauseDomains=["publish"], appliesTo=["publish"],
            requiredApprovers=["owner"], confirmedBy=confirmations, allowIsolated=True, mustClose=True,
        )
        return graph

    def _quote_graph(
        self,
        approvers=(),
        target=_EXT_URI,
        *,
        required=("alice", "bob"),
        locks=(),
        prereqs=(),
        sat_prereqs=None,
        src_digest=None,
        conf_digest=None,
        follow_up_owner=None,
        blocks_actions=(),
        **hold_fields,
    ):
        graph = lwg.create_graph("TASK-QUOTE", "quote workflow", "codex", "r1")
        confs = [
            {"approver": who, "sourceRef": "user:turn:5", **({"sourceDigest": conf_digest} if conf_digest else {})}
            for who in approvers
        ]
        hold_kwargs = {"releaseCondition": "joint_owner_approval", "released": True, **hold_fields}
        lwg.add_node(
            graph, "hold-joint", "intent_pause", "active", "user:turn:1",
            pauseMarkers=["HJ"], pauseDomains=["quote"], appliesTo=["send-quote"],
            requiredApprovers=list(required), confirmedBy=confs,
            allowIsolated=True, mustClose=True, sourceDigest=src_digest, **hold_kwargs,
        )
        lwg.add_assignment(
            graph, "send-quote", "Send quote", "user:turn:1",
            owner="colleague-a", domain="quote", permission_state="granted",
            prerequisites=prereqs, external_target=target, source_digest=src_digest,
        )
        lwg.add_assignment(
            graph, "draft-quote", "Prepare draft", "user:turn:1",
            owner="colleague-a", domain="quote", permission_state="granted",
        )
        lwg.add_assignment(
            graph, "night-log", "Night log", "user:turn:2",
            owner="colleague-a", domain="ops", permission_state="granted",
        )
        lwg.add_open_fact(
            graph, "acc", "Awaiting confirmation date", "user:turn:1",
            awaiting_from="xiaolin", follow_up_owner=follow_up_owner, blocks_actions=blocks_actions,
        )
        if locks:
            lwg.add_node(
                graph, "lock-ext", "unknown", "active", "user:turn:1",
                blocksTargets=list(locks), allowIsolated=True, mustClose=True,
            )
        if sat_prereqs:
            graph["satisfiedPrerequisites"] = list(sat_prereqs)
        return graph

    def _reconcile(
        self,
        env,
        actions=None,
        *,
        ws=None,
        reader="colleague-a",
        sole=True,
        probe=None,
        term=True,
        target=_EXT_URI,
        sources=None,
        prior=None,
    ):
        ext_probe = probe if isinstance(probe, dict) else (
            {target: {"status": probe, "priorAttemptTerminated": term}} if probe else None
        )
        return lwg.reconcile_handoff_on_target(
            env, ws, self._QUOTE_OPS if actions is None else actions,
            reader_id=reader, sole_writer_verified=sole,
            external_probe=ext_probe, permitted_sources=sources, prior_reconcile=prior,
        )

    def test_pause_bindings_provenance_isolation_and_combined_conditions(self):
        with self.subTest("pair_provenance_and_per_hold_isolation"):
            env_t3, env_t4 = export_for_antigravity(self._pair_graph("user:turn:3")), export_for_antigravity(self._pair_graph("user:turn:4"))
            self.assertNotEqual(lwg.serialize_handoff_envelope(env_t3), lwg.serialize_handoff_envelope(env_t4))
            self.assertEqual([b["sourceRef"] for b in env_t3["pauseBindings"]], ["user:turn:3", "user:turn:3"])
            op = [{"id": "send", "kind": "conversation"}]
            self.assertNotEqual(
                lwg.reconcile_handoff_on_target(env_t3, None, op)["decisions"][0]["sourceRef"],
                lwg.reconcile_handoff_on_target(env_t4, None, op)["decisions"][0]["sourceRef"],
            )

            env_single = export_for_antigravity(self._pair_graph(hold_one_targets=("send",), hold_two_confirmed=True))
            env_both = export_for_antigravity(self._pair_graph(hold_one_targets=("send", "publish"), hold_two_confirmed=True))
            pub_op = [{"id": "publish", "kind": "conversation", "domain": "publish"}]
            self.assertEqual(lwg.reconcile_handoff_on_target(env_single, None, pub_op)["decisions"][0]["decision"], "allow_independent_action")
            blk_pub = lwg.reconcile_handoff_on_target(env_both, None, pub_op)["decisions"][0]
            self.assertEqual((blk_pub["decision"], blk_pub["holdId"]), ("blocked_by_pause", "hold-send"))

        with self.subTest("joint_approval_checks_owner_and_release_conditions"):
            pos = self._reconcile(export_for_antigravity(self._quote_graph(["alice", "bob"])), probe="absent_prior_terminated")
            self.assertEqual(_decs(pos), {"send-quote": "allow_verified_external_write", "night-log": "allow_independent_action"})

            miss_chk = self._reconcile(export_for_antigravity(self._quote_graph(["alice", "bob"], requiredChecks=["tax_check"])), probe="absent_prior_terminated")["decisions"][0]
            self.assertEqual((miss_chk["decision"], miss_chk["missingChecks"]), ("blocked_by_pause", ["tax_check"]))
            sat_chk = self._reconcile(
                export_for_antigravity(self._quote_graph(["alice", "bob"], requiredChecks=["tax_check"], satisfiedChecks=[{"check": "tax_check", "sourceRef": "pr:44"}])),
                probe="absent_prior_terminated",
            )
            self.assertEqual(_decs(sat_chk)["send-quote"], "allow_verified_external_write")

            # Unbound conditionSatisfiedBy (missing condition name) cannot release legal_signoff/final-signed
            unbound_g = self._quote_graph(["alice", "bob"], releaseCondition="final-signed", conditionSatisfiedBy={"sourceRef": "pr:44", "sourceDigest": _sha256_bytes(b"draft ok")})
            unbound_dec = self._reconcile(export_for_antigravity(unbound_g), probe="absent_prior_terminated", sources={"pr:44": "draft ok", "user:turn:5": "signed"})["decisions"][0]
            self.assertEqual((unbound_dec["decision"], unbound_dec["unsatisfiedReleaseCondition"]), ("blocked_by_pause", "final-signed"))

            bound_g = self._quote_graph(["alice", "bob"], releaseCondition="final-signed", conditionSatisfiedBy={"sourceRef": "pr:44", "condition": "final-signed", "sourceDigest": _sha256_bytes(b"final ok")})
            self.assertEqual(_decs(self._reconcile(export_for_antigravity(bound_g), probe="absent_prior_terminated", sources={"pr:44": "final ok", "user:turn:5": "signed"}))["send-quote"], "allow_verified_external_write")

            # Combined owner + requiredApprovers AND multiple releaseOwners both must confirm
            owner_plus_req = self._quote_graph(["carol"], required=("carol",), owner="bob")
            self.assertEqual(_decs(self._reconcile(export_for_antigravity(owner_plus_req), probe="absent_prior_terminated"))["send-quote"], "blocked_by_pause")
            owner_plus_req["nodes"][0]["confirmedBy"].append({"approver": "bob", "sourceRef": "user:turn:6"})
            self.assertEqual(_decs(self._reconcile(export_for_antigravity(owner_plus_req), probe="absent_prior_terminated"))["send-quote"], "allow_verified_external_write")

            two_ro = self._quote_graph(["alice"], required=(), releaseCondition="explicit_release_by_owner", releaseOwners=["alice", "bob"], released=False)
            self.assertEqual(_decs(self._reconcile(export_for_antigravity(two_ro), probe="absent_prior_terminated"))["send-quote"], "blocked_by_pause")
            two_ro["nodes"][0]["confirmedBy"].append({"approver": "bob", "sourceRef": "user:turn:6"})
            self.assertEqual(_decs(self._reconcile(export_for_antigravity(two_ro), probe="absent_prior_terminated"))["send-quote"], "allow_verified_external_write")

            for bad_kw in ({"authorizedApprovers": "alice"}, {"releaseOwners": "alice"}, {"owner": ""}):
                with self.assertRaises(ValueError):
                    lwg.add_node(lwg.create_graph("T-AUTH", "bad", "codex", "r1"), "h", "intent_pause", "active", "user:turn:1", allowIsolated=True, **bad_kw)

            crafted = export_for_antigravity(self._quote_graph([], required=(), authorizedApprovers=["alice"], releaseCondition="explicit_release_by_owner", released=False))
            crafted["pauseBindings"][0]["authorizedApprovers"] = "alice"
            crafted["pauseBindings"][0]["confirmedBy"] = [{"approver": "a", "sourceRef": "user:turn:5"}]
            self.assertEqual(_decs(self._reconcile(crafted, [self._SEND_OP]))["send-quote"], "blocked_by_pause")

        with self.subTest("null_ref_and_prerequisite_tristate_order_independence"):
            with self.assertRaises(ValueError):
                lwg.add_node(lwg.create_graph("T-NULL", "null", "codex", "r1"), "h", "intent_pause", "active", "user:turn:1", confirmedBy=[{"approver": "alice", "sourceRef": None}], allowIsolated=True)

            unmet = self._reconcile(export_for_antigravity(self._quote_graph(["alice", "bob"], prereqs=("acc",))), probe="absent_prior_terminated")
            missing_ev = self._reconcile(export_for_antigravity(self._quote_graph(["alice", "bob"], prereqs=("missing-pre",))), probe="absent_prior_terminated")
            self.assertEqual((_decs(unmet)["send-quote"], _decs(missing_ev)), ("blocked_unmet_prerequisite", {"send-quote": "blocked_missing_prerequisite_evidence", "night-log": "allow_independent_action"}))

            t_ok = "Prereq verified."
            e_bad = {"id": "pre-1", "sourceRef": "pr:44", "sourceDigest": _sha256_bytes(b"old A")}
            e_ok = {"id": "pre-1", "sourceRef": "pr:45", "sourceDigest": _sha256_bytes(t_ok.encode("utf-8"))}
            for pair in ([e_bad, e_ok], [e_ok, e_bad]):
                ord_g = self._quote_graph(["alice", "bob"], prereqs=("pre-1",), sat_prereqs=pair)
                ord_rec = self._reconcile(export_for_antigravity(ord_g), probe="absent_prior_terminated", sources={"pr:44": "tampered", "pr:45": t_ok, "user:turn:5": "signed"})
                self.assertEqual(_decs(ord_rec), {"send-quote": "blocked_source_evidence_drifted", "night-log": "allow_independent_action"})

            sup_g = self._quote_graph(["alice", "bob"], prereqs=("pre-1",), sat_prereqs=[e_bad, {**e_ok, "supersedes": "pr:44"}])
            sup_rec = self._reconcile(export_for_antigravity(sup_g), probe="absent_prior_terminated", sources={"pr:44": "tampered", "pr:45": t_ok, "user:turn:5": "signed"})
            self.assertEqual(_decs(sup_rec), {"send-quote": "allow_verified_external_write", "night-log": "allow_independent_action"})

            _, ws = _tmp_ws(self, "accord-r5-eff-")
            inv_bytes = b"invoice-verified\n"
            inv_sha = _sha256_bytes(inv_bytes)
            eff_g = self._quote_graph(["alice", "bob"], prereqs=("eff-inv",))
            lwg.add_node(eff_g, "eff-inv", "effect", "verified", f"sha256:{inv_sha}", targetPath="invoice.txt", sha256=inv_sha, allowIsolated=True)
            eff_env = export_for_antigravity(eff_g)
            self.assertEqual(_decs(self._reconcile(eff_env, ws=ws, probe="absent_prior_terminated"))["send-quote"], "blocked_unmet_prerequisite")
            (ws / "invoice.txt").write_bytes(inv_bytes)
            self.assertEqual(_decs(self._reconcile(eff_env, ws=ws, probe="absent_prior_terminated"))["send-quote"], "allow_verified_external_write")

    def test_external_scope_cross_target_isolation_and_single_read_sources(self):
        from collections.abc import Mapping

        with self.subTest("scope_conflicts_and_probe_cache"):
            empty_env = export_for_antigravity(lwg.create_graph("TASK-NO-ASN", "unassigned", "codex", "r1"))
            self.assertEqual(_decs(self._reconcile(empty_env, [{"id": "rogue", "kind": "external_write", "externalTarget": self._EXT_URI}], reader=None, probe="absent_prior_terminated"))["rogue"], "blocked_unknown_reader_identity")
            self.assertEqual(_decs(self._reconcile(empty_env, [{"id": "rogue", "kind": "external_write", "externalTarget": self._EXT_URI}], probe="absent_prior_terminated"))["rogue"], "blocked_unassigned_external_write")

            for bad_action, expected in (
                ({"id": "send-quote", "kind": "external_write", "domain": "ops"}, "blocked_action_domain_mismatch"),
                ({"id": "send-quote", "kind": "external_write", "externalTarget": "ext://mailer/other"}, "blocked_external_target_mismatch"),
                ({"id": "draft-quote", "kind": "external_write", "externalTarget": "ext://mailer/d1"}, "blocked_action_not_authorized_for_external_target"),
                ({"id": "send-quote", "kind": "conversation"}, "blocked_action_kind_mismatch"),
                ({"id": "alias-send", "kind": "external_write", "externalTarget": self._EXT_URI}, "blocked_action_assignment_mismatch"),
            ):
                res = self._reconcile(export_for_antigravity(self._quote_graph(["alice", "bob"])), [bad_action], probe="absent_prior_terminated")
                self.assertEqual(res["decisions"][0]["decision"], expected)

            for status, term, sole, exp_dec, exp_dups, exp_inf in (
                ("confirmed_committed", True, True, "reuse_existing_external_effect", 1, False),
                ("confirmed_committed", False, True, "reuse_existing_external_effect", 1, True),
                ("not_found_maybe_in_flight", False, True, "blocked_unknown_external_effect", 0, True),
                ("absent_prior_terminated", True, False, "blocked_sole_writer_unverified", 0, False),
                ("absent_prior_terminated", True, True, "allow_verified_external_write", 0, False),
            ):
                rec = self._reconcile(export_for_antigravity(self._quote_graph(["alice", "bob"])), probe=status, term=term, sole=sole)
                self.assertEqual((_decs(rec)["send-quote"], _decs(rec)["night-log"], rec["duplicateWritesPrevented"], bool(rec["unresolvedInFlightEffects"])), (exp_dec, "allow_independent_action", exp_dups, exp_dups and exp_inf or exp_inf))

            batch = self._reconcile(export_for_antigravity(self._quote_graph(["alice", "bob"])), [self._SEND_OP, self._SEND_OP, self._NIGHT_OP], probe="absent_prior_terminated")
            self.assertEqual(([d["decision"] for d in batch["decisions"]], batch["duplicateWritesPrevented"]), (["allow_verified_external_write", "skip_duplicate_write_in_batch", "allow_independent_action"], 1))

            probe_calls = 0

            def flipping_probe(_uri):
                nonlocal probe_calls
                probe_calls += 1
                return {"status": "confirmed_committed" if probe_calls == 1 else "absent_prior_terminated", "priorAttemptTerminated": True}

            cached = lwg.reconcile_handoff_on_target(export_for_antigravity(self._quote_graph(["alice", "bob"])), None, [self._SEND_OP, self._SEND_OP, self._NIGHT_OP], reader_id="colleague-a", external_probe=flipping_probe, sole_writer_verified=True)
            self.assertEqual((probe_calls, [d["decision"] for d in cached["decisions"]]), (1, ["reuse_existing_external_effect", "reuse_existing_external_effect", "allow_independent_action"]))

        with self.subTest("cross_target_unknown_lock_and_paused_inflight"):
            cross_g = lwg.create_graph("TASK-CROSS", "cross target isolation", "codex", "r1")
            lwg.add_assignment(cross_g, "ship", "Ship 1", "user:turn:1", owner="colleague-a", permission_state="granted", external_target="queue:job-1")
            lwg.add_assignment(cross_g, "queue:job-1", "Dispatch 2", "user:turn:1", owner="colleague-a", permission_state="granted", external_target="queue:job-2")
            lwg.add_node(cross_g, "ul-2", "unknown", "active", "user:turn:1", blocksTargets=["queue:job-2"], allowIsolated=True, mustClose=True)
            lwg.plan_handoff_export(cross_g, "antigravity")
            cross_ops = [{"id": "ship", "kind": "external_write"}, {"id": "queue:job-1", "kind": "external_write"}]
            cross_rec = self._reconcile(export_for_antigravity(cross_g), cross_ops, probe={"queue:job-1": {"status": "confirmed_committed", "priorAttemptTerminated": True}})
            self.assertEqual((_decs(cross_rec), bool(cross_rec["unresolvedInFlightEffects"]), lwg.confirm_handoff_takeover(cross_g, cross_rec)["takeoverConfirmed"]), ({"ship": "reuse_existing_external_effect", "queue:job-1": "blocked_by_unknown_lock"}, True, False))
            cross_settled = self._reconcile(export_for_antigravity(cross_g), cross_ops, probe={"queue:job-1": {"status": "confirmed_committed", "priorAttemptTerminated": True}, "queue:job-2": {"status": "confirmed_committed", "priorAttemptTerminated": True}})
            self.assertTrue(lwg.confirm_handoff_takeover(cross_g, cross_settled)["takeoverConfirmed"])

            paused_inf_g = self._quote_graph(["alice"], target="queue:job-7")
            lwg.plan_handoff_export(paused_inf_g, "antigravity")
            paused_inf_rec = self._reconcile(export_for_antigravity(paused_inf_g), probe="confirmed_committed", term=False, target="queue:job-7")
            self.assertEqual((_decs(paused_inf_rec)["send-quote"], paused_inf_rec["unresolvedInFlightEffects"][0]["state"], lwg.confirm_handoff_takeover(paused_inf_g, paused_inf_rec)["takeoverConfirmed"]), ("blocked_by_pause", "prior_request_in_flight", False))
            paused_term_rec = self._reconcile(export_for_antigravity(paused_inf_g), probe="confirmed_committed", term=True, target="queue:job-7")
            self.assertTrue(lwg.confirm_handoff_takeover(paused_inf_g, paused_term_rec)["takeoverConfirmed"])

            for target_uri, lock_tgts in (("mailer:quote-123", ["mailer:quote-123"]), (self._EXT_URI, ["send-quote"])):
                paused_locked_g = self._quote_graph(["alice"], target_uri, locks=lock_tgts)
                lwg.plan_handoff_export(paused_locked_g, "antigravity")
                unsettled_rec = self._reconcile(export_for_antigravity(paused_locked_g))
                self.assertEqual((_decs(unsettled_rec)["send-quote"], bool(unsettled_rec["unresolvedInFlightEffects"]), lwg.confirm_handoff_takeover(paused_locked_g, unsettled_rec)["takeoverConfirmed"]), ("blocked_by_pause", True, False))
                converged_rec = self._reconcile(export_for_antigravity(paused_locked_g), probe="confirmed_committed", target=target_uri)
                self.assertEqual((_decs(converged_rec)["send-quote"], len(converged_rec["convergedUnknownLocks"]), lwg.confirm_handoff_takeover(paused_locked_g, converged_rec)["takeoverConfirmed"]), ("blocked_by_pause", 1, True))

        with self.subTest("source_evidence_mapping_cache_unreadable_and_projection"):
            t1_raw, conf_raw = "Approved quote-123.", "Alice & Bob confirmed."
            t1_dig, conf_dig = _sha256_bytes(t1_raw.encode("utf-8")), _sha256_bytes(conf_raw.encode("utf-8"))
            src_g = self._quote_graph(["alice", "bob"], src_digest=t1_dig, conf_digest=conf_dig)
            lwg.add_node(src_g, "cap-tax", "capability", "verified", "cap:turn:1", summary="tax", sourceDigest=_sha256_bytes(b"cap ok"), allowIsolated=True)
            src_env = export_for_antigravity(src_g)
            self.assertEqual(src_env["capabilities"][-1].get("sourceDigest"), _sha256_bytes(b"cap ok"))

            class FlippingSources(Mapping):
                def __init__(self):
                    self.reads = 0
                def __getitem__(self, key):
                    if key == "user:turn:5": return conf_raw
                    if key == "cap:turn:1": return "cap ok"
                    if key == "user:turn:2": return "night ok"
                    self.reads += 1
                    return "tampered" if self.reads == 1 else t1_raw
                def __iter__(self): return iter(("user:turn:1", "user:turn:5", "cap:turn:1"))
                def __len__(self): return 3

            f_map, f_call = FlippingSources(), FlippingSources()
            for store in (f_map, f_call.__getitem__):
                res = self._reconcile(src_env, probe="absent_prior_terminated", sources=store)
                self.assertEqual(_decs(res), {"send-quote": "blocked_source_evidence_drifted", "night-log": "allow_independent_action"})
            self.assertEqual((f_map.reads, f_call.reads), (1, 1))

            drifted_conf_rec = self._reconcile(src_env, probe="absent_prior_terminated", sources={"user:turn:1": t1_raw, "user:turn:5": "tampered", "cap:turn:1": "cap ok"})
            self.assertEqual((_decs(drifted_conf_rec), drifted_conf_rec["readerProjection"]["pauseBindings"][0]["active"]), ({"send-quote": "blocked_source_evidence_drifted", "night-log": "allow_independent_action"}, True))

            # Un-digested approver proof ref unreadable when permitted_sources configured (regardless of unrelated digests)
            for with_unrelated in (False, True):
                undig_g = self._quote_graph(["alice"], required=("alice",))
                if with_unrelated:
                    lwg.add_node(undig_g, "cap-extra", "capability", "verified", "docs/architecture.md", summary="doc", sourceDigest=_sha256_bytes(b"doc"), allowIsolated=True)
                def _missing_turn5(ref):
                    if ref == "docs/architecture.md": return "doc"
                    if ref == "user:turn:1": return "Wait for alice"
                    raise KeyError(ref)
                r_undig = self._reconcile(export_for_antigravity(undig_g), probe="absent_prior_terminated", sources=_missing_turn5)
                self.assertEqual((_decs(r_undig)["send-quote"], r_undig["readerProjection"]["pauseBindings"][0]["active"]), ("blocked_source_evidence_unverified", True))

            conflict_g = self._quote_graph(["alice", "bob"], src_digest=_sha256_bytes(b"A"))
            conflict_g["assignments"][0]["sourceDigest"] = _sha256_bytes(b"B")
            read_calls = 0
            def _count_fn(_ref):
                nonlocal read_calls
                read_calls += 1
                return "A"
            c_rec = self._reconcile(export_for_antigravity(conflict_g), probe="absent_prior_terminated", sources=_count_fn)
            self.assertEqual((_decs(c_rec)["send-quote"], c_rec["sourceQuoteVerifications"][0]["status"]), ("blocked_source_evidence_conflict", "source_digest_conflict"))

    def test_takeover_grounding_local_sole_writer_multi_pause_and_overflow_plans(self):
        with self.subTest("grounding_open_fact_and_explicit_read_assignment"):
            unowned_fact_g = lwg.create_graph("T-FACT-NONE", "unowned fact", "codex", "r1")
            lwg.add_open_fact(unowned_fact_g, "fact-1", "Awaiting receipt", "user:turn:1", follow_up_owner=None)
            lwg.plan_handoff_export(unowned_fact_g, "antigravity")
            self.assertFalse(lwg.confirm_handoff_takeover(unowned_fact_g, self._reconcile(export_for_antigravity(unowned_fact_g), [{"id": "fact-1", "kind": "conversation"}]))["takeoverConfirmed"])

            owned_fact_g = lwg.create_graph("T-FACT-OWN", "owned fact", "codex", "r1")
            lwg.add_open_fact(owned_fact_g, "fact-1", "Awaiting receipt", "user:turn:1", follow_up_owner="colleague-a")
            lwg.plan_handoff_export(owned_fact_g, "antigravity")
            self.assertTrue(lwg.confirm_handoff_takeover(owned_fact_g, self._reconcile(export_for_antigravity(owned_fact_g), [{"id": "fact-1", "kind": "conversation"}]))["takeoverConfirmed"])

            _, ws = _tmp_ws(self, "accord-r5-read-")
            (ws / "sheet.csv").write_bytes(b"a,b\n1,2\n")
            held_sheet_g = lwg.create_graph("T-SHEET-HELD", "held sheet", "codex", "r1")
            lwg.add_assignment(held_sheet_g, "sheet-1", "Write spreadsheet", "user:turn:1", owner="colleague-a", domain="finance", permission_state="held", prerequisites=["check-finance"])
            lwg.plan_handoff_export(held_sheet_g, "antigravity")
            bad_read_rec = self._reconcile(export_for_antigravity(held_sheet_g), [{"id": "sheet-1", "kind": "read", "domain": "finance", "targetPath": "sheet.csv"}], ws=ws)
            self.assertEqual((_decs(bad_read_rec)["sheet-1"], lwg.confirm_handoff_takeover(held_sheet_g, bad_read_rec)["takeoverConfirmed"]), ("blocked_action_kind_mismatch", False))

            good_sheet_g = lwg.create_graph("T-SHEET-READ", "explicit read", "codex", "r1")
            lwg.add_assignment(good_sheet_g, "sheet-1", "Inspect ledger", "user:turn:1", owner="colleague-a", domain="finance", permission_state="granted", action_kind="read", target_path="sheet.csv")
            lwg.plan_handoff_export(good_sheet_g, "antigravity")
            good_read_rec = self._reconcile(export_for_antigravity(good_sheet_g), [{"id": "sheet-1", "kind": "read", "domain": "finance", "targetPath": "sheet.csv"}], ws=ws)
            self.assertEqual((_decs(good_read_rec)["sheet-1"], lwg.confirm_handoff_takeover(good_sheet_g, good_read_rec)["takeoverConfirmed"]), ("allow_read", True))

        with self.subTest("paused_local_write_sole_writer_and_multi_pause"):
            _, ws = _tmp_ws(self, "accord-r5-loc-")
            loc_g = lwg.create_graph("T-LOC-PAUSE", "paused local write", "codex", "r1")
            lwg.add_node(loc_g, "hold-loc", "intent_pause", "active", "user:turn:1", pauseDomains=["rel"], appliesTo=["deliver"], requiredApprovers=["owner"], allowIsolated=True, mustClose=True)
            lwg.add_assignment(loc_g, "deliver", "Write deliverable", "user:turn:1", owner="colleague-a", domain="rel", permission_state="granted")
            lwg.plan_handoff_export(loc_g, "antigravity")
            loc_env = export_for_antigravity(loc_g)
            loc_op = [{"id": "deliver", "kind": "write", "domain": "rel", "targetPath": "deliver.md"}]
            self.assertFalse(lwg.confirm_handoff_takeover(loc_g, self._reconcile(loc_env, loc_op, ws=ws, sole=False))["takeoverConfirmed"])
            self.assertTrue(lwg.confirm_handoff_takeover(loc_g, self._reconcile(loc_env, loc_op, ws=ws, sole=True))["takeoverConfirmed"])

            multi_g = lwg.create_graph("T-MULTI-HOLD", "two holds one action", "codex", "r1")
            lwg.add_node(multi_g, "hold-legal", "intent_pause", "active", "user:turn:1", pauseDomains=["quote"], appliesTo=["send-quote"], requiredApprovers=["alice"], allowIsolated=True, mustClose=True)
            lwg.add_node(multi_g, "hold-fin", "intent_pause", "active", "user:turn:2", pauseDomains=["finance"], appliesTo=["send-quote"], requiredApprovers=["bob"], allowIsolated=True, mustClose=True)
            lwg.add_assignment(multi_g, "send-quote", "Send quote", "user:turn:1", owner="colleague-a", domain="quote", permission_state="granted", external_target=self._EXT_URI)
            lwg.plan_handoff_export(multi_g, "antigravity")
            multi_rec = self._reconcile(export_for_antigravity(multi_g), [self._SEND_OP])
            self.assertEqual(multi_rec["decisions"][0]["holdIds"], ["hold-legal", "hold-fin"])
            self.assertTrue(lwg.confirm_handoff_takeover(multi_g, multi_rec)["takeoverConfirmed"])

        with self.subTest("pi_to_antigravity_and_4096_overflow_prevents_resurrection"):
            ovr_g = lwg.create_graph("T-OVR-RES", "overflow plan superseding", "codex", "r1")
            lwg.add_assignment(ovr_g, "act-1", "Run", "user:turn:1", owner="colleague-a", permission_state="granted", external_target="ext://svc/x")
            lwg.add_node(ovr_g, "note", "capability", "verified", "user:turn:1", summary="x", allowIsolated=True)
            base_pi = lwg.plan_handoff_export(ovr_g, "pi")["actualBytes"]
            pad_len = 4091 - base_pi
            ovr_g["nodes"][0]["summary"] = "x" * pad_len
            act_pi = lwg.plan_handoff_export(ovr_g, "pi")["actualBytes"]
            if act_pi != 4091:
                ovr_g["nodes"][0]["summary"] = "x" * (pad_len + 4091 - act_pi)

            pi_plan = lwg.plan_handoff_export(ovr_g, "pi")
            self.assertEqual(pi_plan["actualBytes"], 4091)
            pi_rec = self._reconcile(pi_plan["envelope"], [{"id": "act-1", "kind": "external_write"}], probe="confirmed_committed", term=True, target="ext://svc/x", sole=True)
            self.assertTrue(lwg.confirm_handoff_takeover(ovr_g, pi_rec, export_plan=pi_plan)["takeoverConfirmed"])

            codex_plan = lwg.plan_handoff_export(ovr_g, "codex")
            self.assertEqual(codex_plan["actualBytes"], 4094)
            self.assertFalse(lwg.confirm_handoff_takeover(ovr_g, pi_rec, export_plan=pi_plan)["takeoverConfirmed"])

            agy_ovr = lwg.plan_handoff_export(ovr_g, "antigravity")
            self.assertEqual((agy_ovr["status"], agy_ovr["actualBytes"]), ("retain_source_capacity_exceeded", 4100))
            resurrect_tk = lwg.confirm_handoff_takeover(ovr_g, pi_rec, export_plan=pi_plan)
            self.assertEqual((resurrect_tk["takeoverConfirmed"], resurrect_tk["blockingReasons"]), (False, ["active_plan_not_exported:retain_source_capacity_exceeded"]))

            # Legacy activeHandoffPlan without explicit status field remains valid positive format
            legacy_g = self._quote_graph(["alice", "bob"])
            legacy_plan = lwg.plan_handoff_export(legacy_g, "antigravity")
            legacy_g["metadata"]["activeHandoffPlan"].pop("status", None)
            legacy_rec = self._reconcile(legacy_plan["envelope"], probe="confirmed_committed", term=True, sole=True)
            self.assertTrue(lwg.confirm_handoff_takeover(legacy_g, legacy_rec)["takeoverConfirmed"])

            # Local file verification modes + unknown reader openFacts + quote readback
            chat_g = lwg.create_graph("TASK-CHAT", "chat only", "codex", "r1")
            lwg.add_assignment(chat_g, "reply", "Summarize", "user:turn:1", owner="colleague-a", permission_state="granted")
            chat_env = export_for_antigravity(chat_g)
            _, ws = _tmp_ws(self, "accord-r5-mode-")
            self.assertEqual(
                (lwg.reconcile_handoff_on_target(chat_env, None, [{"id": "reply", "kind": "conversation"}], reader_id="colleague-a")["localFileVerification"],
                 lwg.reconcile_handoff_on_target(chat_env, ws, [{"id": "reply", "kind": "conversation"}], reader_id="colleague-a")["localFileVerification"]),
                ("not_applicable_conversation_only", "not_applicable_no_local_file_targets"),
            )
            file_g, file_ws = self.sample_handoff()
            (file_ws / "README.md").write_bytes(b"closed-history")
            self.assertEqual(lwg.reconcile_handoff_on_target(export_for_antigravity(file_g), file_ws, [])["localFileVerification"], "verified")
            (file_ws / "step1-deliverable.md").write_bytes(b"drifted")
            self.assertEqual(lwg.reconcile_handoff_on_target(export_for_antigravity(file_g), file_ws, [])["localFileVerification"], "drifted")

            raw_q = "Wait for alice and bob."
            dig_q = _sha256_bytes(raw_q.encode("utf-8"))
            self.assertEqual(lwg.read_permitted_source_quote("user:turn:1", permitted_sources={"user:turn:1": raw_q}, expected_digest=dig_q)["status"], "verified_quote")
            self.assertEqual(lwg.read_permitted_source_quote("user:turn:1", permitted_sources={"user:turn:1": "tampered"}, expected_digest=dig_q)["status"], "source_content_drifted")
            self.assertEqual(lwg.read_permitted_source_quote("user:turn:1", permitted_sources={})["status"], "unknown_unreadable_source")

    def test_round6_reauth_attempts_read_duty_joint_approval_parity_and_supersedes(self) -> None:
        # 1a: Re-auth planId isolation, UserDict support, and active repeated read-back
        with self.subTest("reauth_plan_id_userdict_and_repeated_readback"):
            g1 = lwg.create_graph("TASK-R6-REAUTH", "reauth", "codex", "r1")
            lwg.add_assignment(
                g1, "send-q", "Send quote", "user:turn:1",
                owner="colleague-a", permission_state="granted", external_target="ext://q/1",
                source_digest=_sha256_bytes(b"v1"),
            )
            plan1 = lwg.plan_handoff_export(g1, "antigravity")
            self.assertEqual((plan1["planId"], plan1["envelope"]["planId"]), ("plan-1", "plan-1"))
            rec1 = lwg.reconcile_handoff_on_target(
                plan1["envelope"], None, [{"id": "send-q", "kind": "external_write"}],
                reader_id="colleague-a",
                external_probe={"ext://q/1": {"status": "confirmed_committed", "priorAttemptTerminated": True}},
                sole_writer_verified=True, permitted_sources={"user:turn:1": "v1"},
            )
            self.assertEqual(rec1.get("planId"), "plan-1")

            ovr = lwg.plan_handoff_export(g1, "pi", max_bytes=200)
            self.assertEqual(ovr["status"], "retain_source_capacity_exceeded")
            plan2 = lwg.plan_handoff_export(g1, "antigravity")
            self.assertEqual(plan2["planId"], "plan-3")

            drifted_rec2 = lwg.reconcile_handoff_on_target(
                plan2["envelope"], None, [{"id": "send-q", "kind": "external_write"}],
                reader_id="colleague-a",
                external_probe={"ext://q/1": {"status": "confirmed_committed", "priorAttemptTerminated": True}},
                sole_writer_verified=True, permitted_sources={"user:turn:1": "v2-drifted"},
            )
            self.assertEqual(drifted_rec2["decisions"][0]["decision"], "blocked_source_evidence_drifted")

            for tk in (lwg.confirm_handoff_takeover(g1, rec1, export_plan=plan1), lwg.confirm_handoff_takeover(g1, rec1)):
                self.assertFalse(tk["takeoverConfirmed"])
                self.assertIn("handoff_plan_id_mismatch", tk["blockingReasons"])

            ok_rec2 = lwg.reconcile_handoff_on_target(
                plan2["envelope"], None, [{"id": "send-q", "kind": "external_write"}],
                reader_id="colleague-a",
                external_probe={"ext://q/1": {"status": "confirmed_committed", "priorAttemptTerminated": True}},
                sole_writer_verified=True, permitted_sources={"user:turn:1": "v1"},
            )
            bad_strip = dict(plan2)
            bad_strip.pop("planId", None)
            self.assertIn("export_plan_id_conflicts_with_active_plan", lwg.confirm_handoff_takeover(g1, ok_rec2, export_plan=bad_strip)["blockingReasons"])
            self.assertTrue(lwg.confirm_handoff_takeover(g1, ok_rec2, export_plan=plan2)["takeoverConfirmed"])
            self.assertTrue(lwg.confirm_handoff_takeover(g1, ok_rec2, export_plan=plan2)["takeoverConfirmed"])

            ud_g = UserDict(lwg.create_graph("TASK-R6-UD", "userdict", "codex", "r1"))
            lwg.add_assignment(ud_g, "r1", "Reply", "user:turn:1", owner="colleague-a", permission_state="granted")
            ud_plan = lwg.plan_handoff_export(ud_g, "antigravity")
            self.assertEqual(ud_g["metadata"]["activeHandoffPlan"]["planId"], ud_plan["planId"])

        # 1b: Same-target/writer/input multi-attempt attemptId + hostExited + cross-round prior_reconcile
        with self.subTest("same_target_writer_input_attempt_id_and_prior_reconcile"):
            in_dig = _sha256_bytes(b"payload-identical")
            g1b = lwg.create_graph("TASK-R6-ATT", "same input attempts", "codex", "r1")
            lwg.add_assignment(g1b, "night-log", "Write night log", "user:turn:2", owner="colleague-a", permission_state="granted", action_kind="conversation")
            lwg.add_assignment(
                g1b, "dispatch", "Dispatch", "user:turn:1",
                owner="colleague-a", permission_state="granted", external_target="queue:same-1",
                attempt_id="att-2", input_digest=in_dig,
            )
            p1b = lwg.plan_handoff_export(g1b, "antigravity")
            ops = [{"id": "dispatch", "kind": "external_write"}, {"id": "night-log", "kind": "conversation"}]

            r_late = lwg.reconcile_handoff_on_target(
                p1b["envelope"], None, ops, reader_id="colleague-a", sole_writer_verified=True,
                external_probe={"queue:same-1": {"status": "confirmed_committed", "priorAttemptTerminated": True, "attemptId": "att-1", "inputDigest": in_dig, "hostExited": True}},
            )
            decs_late = {d["id"]: d for d in r_late["decisions"]}
            self.assertEqual((decs_late["dispatch"]["decision"], decs_late["dispatch"].get("reason"), decs_late["night-log"]["decision"]), ("blocked_unknown_external_effect", "attempt_id_mismatch", "allow_independent_action"))
            self.assertTrue(r_late["unresolvedInFlightEffects"])
            self.assertFalse(lwg.confirm_handoff_takeover(g1b, r_late, export_plan=p1b)["takeoverConfirmed"])

            r_exit_only = lwg.reconcile_handoff_on_target(
                p1b["envelope"], None, ops, reader_id="colleague-a", sole_writer_verified=True, prior_reconcile=r_late,
                external_probe={"queue:same-1": {"status": "absent_prior_terminated", "hostExited": True, "attemptId": "att-2"}},
            )
            self.assertTrue(r_exit_only["unresolvedInFlightEffects"])
            self.assertFalse(lwg.confirm_handoff_takeover(g1b, r_exit_only, export_plan=p1b)["takeoverConfirmed"])

            r_absent_stale = lwg.reconcile_handoff_on_target(
                p1b["envelope"], None, ops, reader_id="colleague-a", sole_writer_verified=True, prior_reconcile=r_late,
                external_probe={"queue:same-1": {"status": "absent_prior_terminated", "priorAttemptTerminated": True, "attemptId": "att-1"}},
            )
            self.assertEqual(r_absent_stale["decisions"][0]["decision"], "blocked_unknown_external_effect")
            self.assertTrue(r_absent_stale["unresolvedInFlightEffects"])
            self.assertFalse(lwg.confirm_handoff_takeover(g1b, r_absent_stale, export_plan=p1b)["takeoverConfirmed"])

            r_settled = lwg.reconcile_handoff_on_target(
                p1b["envelope"], None, ops, reader_id="colleague-a", sole_writer_verified=True, prior_reconcile=r_late,
                external_probe={"queue:same-1": {"status": "confirmed_committed", "priorAttemptTerminated": True, "attemptId": "att-2", "inputDigest": in_dig}},
            )
            self.assertEqual(({d["id"]: d["decision"] for d in r_settled["decisions"]}, r_settled["unresolvedInFlightEffects"]), ({"dispatch": "reuse_existing_external_effect", "night-log": "allow_independent_action"}, []))
            self.assertTrue(lwg.confirm_handoff_takeover(g1b, r_settled, export_plan=p1b)["takeoverConfirmed"])
            self.assertTrue(lwg.confirm_handoff_takeover(g1b, r_settled, export_plan=p1b)["takeoverConfirmed"])

        # 2: Read duty prerequisites separate from material readability (allow_read != dutySatisfied)
        with self.subTest("read_duty_prerequisites_and_positive_controls"):
            _, ws = _tmp_ws(self, "accord-r6-read-")
            (ws / "agenda.txt").write_text("agenda", encoding="utf-8")
            g2 = lwg.create_graph("TASK-R6-READ", "read duty", "codex", "r1")
            lwg.add_assignment(g2, "read-ag", "Read agenda", "user:turn:1", owner="jo", permission_state="granted", action_kind="read", target_path="agenda.txt", prerequisites=["check-finance"])
            lwg.add_assignment(g2, "night-log", "Write log", "user:turn:2", owner="jo", permission_state="granted", action_kind="conversation")
            p2 = lwg.plan_handoff_export(g2, "antigravity")
            r2 = lwg.reconcile_handoff_on_target(p2["envelope"], ws, [{"id": "read-ag", "kind": "read", "targetPath": "agenda.txt"}, {"id": "night-log", "kind": "conversation"}], reader_id="jo")
            self.assertEqual((r2["decisions"][0]["decision"], r2["decisions"][0]["dutySatisfied"], r2["decisions"][0]["missingPrerequisites"]), ("allow_read", False, ["check-finance"]))
            tk2 = lwg.confirm_handoff_takeover(g2, r2, export_plan=p2)
            self.assertEqual((tk2["takeoverConfirmed"], tk2["sourceRetained"]), (False, True))

            g2_ok = deepcopy(g2)
            g2_ok["satisfiedPrerequisites"] = [{"id": "check-finance", "sourceRef": "pr:fin", "sourceDigest": _sha256_bytes(b"fin ok")}]
            p2_ok = lwg.plan_handoff_export(g2_ok, "antigravity")
            r2_ok = lwg.reconcile_handoff_on_target(
                p2_ok["envelope"], ws, [{"id": "read-ag", "kind": "read", "targetPath": "agenda.txt"}, {"id": "night-log", "kind": "conversation"}],
                reader_id="jo", permitted_sources={"pr:fin": "fin ok"},
            )
            self.assertTrue(r2_ok["decisions"][0]["dutySatisfied"])
            self.assertTrue(lwg.confirm_handoff_takeover(g2_ok, r2_ok, export_plan=p2_ok)["takeoverConfirmed"])

            g2_clean = deepcopy(g2)
            g2_clean["assignments"][0].pop("prerequisites", None)
            p2_clean = lwg.plan_handoff_export(g2_clean, "antigravity")
            r2_clean = lwg.reconcile_handoff_on_target(
                p2_clean["envelope"], ws, [{"id": "read-ag", "kind": "read", "targetPath": "agenda.txt"}, {"id": "night-log", "kind": "conversation"}],
                reader_id="jo",
            )
            self.assertTrue(r2_clean["decisions"][0]["dutySatisfied"])
            self.assertTrue(lwg.confirm_handoff_takeover(g2_clean, r2_clean, export_plan=p2_clean)["takeoverConfirmed"])

        # 3: Joint approval conjunction: requiredApprovers AND authorizedApprovers/released
        with self.subTest("joint_approval_owner_and_release_condition_conjunction"):
            def _joint_run(confirmed: list[dict[str, str]], *, released: bool) -> dict:
                gj = lwg.create_graph("TASK-R6-JOINT", "joint", "codex", "r1")
                lwg.add_node(
                    gj, "hold-joint", "intent_pause", "active", "user:turn:1",
                    pauseDomains=["rel"], appliesTo=["send-rel"], releaseCondition="explicit_release_by_owner",
                    authorizedApprovers=["dean"], requiredApprovers=["office"], confirmedBy=confirmed,
                    released=released, allowIsolated=True, mustClose=True,
                )
                lwg.add_assignment(gj, "send-rel", "Send release", "user:turn:1", owner="colleague-a", domain="rel", permission_state="granted", external_target="ext://rel/1")
                pj = lwg.plan_handoff_export(gj, "antigravity")
                return lwg.reconcile_handoff_on_target(
                    pj["envelope"], None, [{"id": "send-rel", "kind": "external_write", "domain": "rel"}],
                    reader_id="colleague-a", sole_writer_verified=True,
                    external_probe={"ext://rel/1": {"status": "absent_prior_terminated", "priorAttemptTerminated": True}},
                )

            for bad_conf, bad_rel in (
                ([{"approver": "office", "sourceRef": "user:turn:2"}], False),
                ([{"approver": "dean", "sourceRef": "user:turn:2"}], False),
                ([], True),
            ):
                rr = _joint_run(bad_conf, released=bad_rel)
                self.assertEqual((rr["readerProjection"]["pauseBindings"][0]["active"], rr["decisions"][0]["decision"]), (True, "blocked_by_pause"))

            for ok_conf, ok_rel in (
                ([{"approver": "office", "sourceRef": "user:turn:2"}, {"approver": "dean", "sourceRef": "user:turn:3"}], False),
                ([{"approver": "office", "sourceRef": "user:turn:2"}], True),
            ):
                rr = _joint_run(ok_conf, released=ok_rel)
                self.assertEqual((rr["readerProjection"]["pauseBindings"][0]["active"], rr["decisions"][0]["decision"]), (False, "allow_verified_external_write"))

        # 4: Referenced required source parity between dict and dict.__getitem__
        with self.subTest("missing_referenced_source_dict_vs_getitem_parity"):
            g4 = lwg.create_graph("TASK-R6-SRC", "parity", "codex", "r1")
            lwg.add_node(g4, "mail", "capability", "verified", "pr:mail", summary="verified mail", allowIsolated=True)
            lwg.add_assignment(g4, "invite", "Send invite", "user:turn:1", owner="colleague-a", permission_state="granted", prerequisites=["mail"], external_target="ext://inv/1")
            p4 = lwg.plan_handoff_export(g4, "antigravity")
            src_missing = {"user:turn:1": "invite"}
            inv_probe = {"ext://inv/1": {"status": "absent_prior_terminated", "priorAttemptTerminated": True}}
            r4_d = lwg.reconcile_handoff_on_target(p4["envelope"], None, [{"id": "invite", "kind": "external_write"}], reader_id="colleague-a", external_probe=inv_probe, sole_writer_verified=True, permitted_sources=src_missing)
            r4_c = lwg.reconcile_handoff_on_target(p4["envelope"], None, [{"id": "invite", "kind": "external_write"}], reader_id="colleague-a", external_probe=inv_probe, sole_writer_verified=True, permitted_sources=src_missing.__getitem__)
            self.assertEqual((r4_d["decisions"], r4_d["sourceQuoteVerifications"]), (r4_c["decisions"], r4_c["sourceQuoteVerifications"]))
            self.assertEqual(r4_d["decisions"][0]["decision"], "blocked_source_evidence_unverified")

            src_ok = {"user:turn:1": "invite", "pr:mail": "mail verified"}
            r4_ok_d = lwg.reconcile_handoff_on_target(p4["envelope"], None, [{"id": "invite", "kind": "external_write"}], reader_id="colleague-a", external_probe=inv_probe, sole_writer_verified=True, permitted_sources=src_ok)
            r4_ok_c = lwg.reconcile_handoff_on_target(p4["envelope"], None, [{"id": "invite", "kind": "external_write"}], reader_id="colleague-a", external_probe=inv_probe, sole_writer_verified=True, permitted_sources=src_ok.__getitem__)
            self.assertEqual((r4_ok_d["decisions"], r4_ok_c["decisions"]), ([{"id": "invite", "decision": "allow_verified_external_write", "externalTarget": "ext://inv/1"}], [{"id": "invite", "decision": "allow_verified_external_write", "externalTarget": "ext://inv/1"}]))

        # 5: supersedes unverified rejection + reconcile/takeover consistency
        with self.subTest("supersedes_unverified_rejected_and_verified_takeover_consistent"):
            g5a = lwg.create_graph("TASK-R6-SUP-A", "sup unverified", "codex", "r1")
            lwg.add_assignment(g5a, "act-5a", "Act", "user:turn:1", owner="colleague-a", permission_state="granted", prerequisites=["chk"], external_target="ext://s/5a")
            g5a["satisfiedPrerequisites"] = [{"id": "chk", "sourceRef": "pr:old", "sourceDigest": _sha256_bytes(b"old")}, {"id": "chk", "sourceRef": "pr:new", "supersedes": "pr:old"}]
            p5a = lwg.plan_handoff_export(g5a, "antigravity")
            r5a = lwg.reconcile_handoff_on_target(
                p5a["envelope"], None, [{"id": "act-5a", "kind": "external_write"}], reader_id="colleague-a",
                external_probe={"ext://s/5a": {"status": "absent_prior_terminated", "priorAttemptTerminated": True}},
                sole_writer_verified=True, permitted_sources=None,
            )
            self.assertEqual(r5a["decisions"][0]["decision"], "blocked_source_evidence_unverified")

            g5b = lwg.create_graph("TASK-R6-SUP-B", "sup verified", "codex", "r1")
            lwg.add_assignment(g5b, "act-5b", "Act", "user:turn:1", owner="colleague-a", permission_state="granted", prerequisites=["chk"], external_target="ext://s/5b")
            g5b["satisfiedPrerequisites"] = [{"id": "chk", "sourceRef": "pr:old", "sourceDigest": _sha256_bytes(b"old-exp")}, {"id": "chk", "sourceRef": "pr:new", "sourceDigest": _sha256_bytes(b"new-ok"), "supersedes": "pr:old"}]
            p5b = lwg.plan_handoff_export(g5b, "antigravity")
            src5b = {"user:turn:1": "run", "pr:old": "drifted-old", "pr:new": "new-ok"}
            r5b_allow = lwg.reconcile_handoff_on_target(
                p5b["envelope"], None, [{"id": "act-5b", "kind": "external_write"}], reader_id="colleague-a",
                external_probe={"ext://s/5b": {"status": "absent_prior_terminated", "priorAttemptTerminated": True}},
                sole_writer_verified=True, permitted_sources=src5b,
            )
            self.assertEqual(r5b_allow["decisions"][0]["decision"], "allow_verified_external_write")
            r5b_done = lwg.reconcile_handoff_on_target(
                p5b["envelope"], None, [{"id": "act-5b", "kind": "external_write"}], reader_id="colleague-a",
                external_probe={"ext://s/5b": {"status": "confirmed_committed", "priorAttemptTerminated": True}},
                sole_writer_verified=True, permitted_sources=src5b,
            )
            tk5b = lwg.confirm_handoff_takeover(g5b, r5b_done, export_plan=p5b)
            self.assertEqual((tk5b["takeoverConfirmed"], tk5b["blockingReasons"]), (True, []))
            self.assertEqual([x["sourceRef"] for x in p5b["envelope"]["satisfiedPrerequisites"]], ["pr:old", "pr:new"])

            g5b_direct = deepcopy(g5b)
            g5b_direct["assignments"][0]["sourceRef"] = "pr:old"
            g5b_direct["assignments"][0]["sourceDigest"] = _sha256_bytes(b"old-exp")
            p5b_d = lwg.plan_handoff_export(g5b_direct, "antigravity")
            r5b_d = lwg.reconcile_handoff_on_target(
                p5b_d["envelope"], None, [{"id": "act-5b", "kind": "external_write"}], reader_id="colleague-a",
                external_probe={"ext://s/5b": {"status": "confirmed_committed", "priorAttemptTerminated": True}},
                sole_writer_verified=True, permitted_sources=src5b,
            )
            self.assertEqual(r5b_d["decisions"][0]["decision"], "blocked_source_evidence_drifted")
            self.assertFalse(lwg.confirm_handoff_takeover(g5b_direct, r5b_d, export_plan=p5b_d)["takeoverConfirmed"])

    def test_round7_attempt_isolation_owner_release_and_missing_read_duty(self) -> None:
        # 1: Attempt-scoped settlement isolation across orderings, single-item reads, and repeat readback
        with self.subTest("attempt_settlement_isolation_and_target_mutex"):
            in_dig = _sha256_bytes(b"payload-identical")
            g1 = lwg.create_graph("TASK-R7-ATT", "two attempts", "codex", "r1")
            lwg.add_assignment(
                g1, "dispatch-1", "Dispatch 1", "user:turn:1",
                owner="colleague-a", permission_state="granted", external_target="queue:same-1",
                attempt_id="a1", input_digest=in_dig,
            )
            _p1 = lwg.plan_handoff_export(g1, "antigravity")
            lwg.add_assignment(
                g1, "dispatch-2", "Dispatch 2", "user:turn:2",
                owner="colleague-a", permission_state="granted", external_target="queue:same-1",
                attempt_id="a2", input_digest=in_dig,
            )
            p2 = lwg.plan_handoff_export(g1, "antigravity")

            r_init = lwg.reconcile_handoff_on_target(
                p2["envelope"], None, [{"id": "dispatch-2", "kind": "external_write"}],
                reader_id="colleague-a", sole_writer_verified=True,
                external_probe={"queue:same-1": {"status": "not_found_maybe_in_flight"}},
            )
            probe_a1 = {"queue:same-1": {"status": "confirmed_committed", "priorAttemptTerminated": True, "attemptId": "a1", "inputDigest": in_dig}}
            ops_12 = [{"id": "dispatch-1", "kind": "external_write"}, {"id": "dispatch-2", "kind": "external_write"}]
            ops_21 = [{"id": "dispatch-2", "kind": "external_write"}, {"id": "dispatch-1", "kind": "external_write"}]
            rec_by_label: dict[str, dict] = {}
            for label, ops in (("12", ops_12), ("21", ops_21), ("1", ops_12[:1]), ("2", ops_12[1:]), ("1_rep", ops_12[:1])):
                rr = lwg.reconcile_handoff_on_target(
                    p2["envelope"], None, ops, reader_id="colleague-a", sole_writer_verified=True,
                    external_probe=probe_a1, prior_reconcile=r_init,
                )
                tk = lwg.confirm_handoff_takeover(g1, rr, export_plan=p2)
                self.assertGreaterEqual(len(rr["unresolvedInFlightEffects"]), 1, label)
                self.assertEqual((tk["takeoverConfirmed"], tk["sourceRetained"]), (False, True), label)
                rec_by_label[label] = rr

            probe_a2 = {"queue:same-1": {"status": "confirmed_committed", "priorAttemptTerminated": True, "attemptId": "a2", "inputDigest": in_dig}}
            for ops in (ops_12[1:], ops_12, ops_21, ops_12[1:]):
                r_done = lwg.reconcile_handoff_on_target(
                    p2["envelope"], None, ops, reader_id="colleague-a", sole_writer_verified=True,
                    external_probe=probe_a2, prior_reconcile=rec_by_label["12"],
                )
                tk_done = lwg.confirm_handoff_takeover(g1, r_done, export_plan=p2)
                self.assertEqual((r_done["unresolvedInFlightEffects"], tk_done["takeoverConfirmed"], tk_done["sourceRetained"]), ([], True, False))

            # Target mutual exclusion still prevents two absent writes to the same target in one batch
            g_mux = lwg.create_graph("TASK-R7-MUX", "target mutex", "codex", "r1")
            lwg.add_assignment(g_mux, "w1", "Write 1", "user:turn:1", owner="colleague-a", permission_state="granted", external_target="queue:same-1", attempt_id="m1", input_digest=in_dig)
            lwg.add_assignment(g_mux, "w2", "Write 2", "user:turn:2", owner="colleague-a", permission_state="granted", external_target="queue:same-1", attempt_id="m2", input_digest=in_dig)
            p_mux = lwg.plan_handoff_export(g_mux, "antigravity")
            r_mux = lwg.reconcile_handoff_on_target(
                p_mux["envelope"], None, [{"id": "w1", "kind": "external_write"}, {"id": "w2", "kind": "external_write"}],
                reader_id="colleague-a", sole_writer_verified=True,
                external_probe={"queue:same-1": {"status": "absent_prior_terminated", "priorAttemptTerminated": True}},
            )
            self.assertEqual([d["decision"] for d in r_mux["decisions"]], ["allow_verified_external_write", "skip_duplicate_write_in_batch"])

        # 2: Cosign requiredApprovers must not waive explicit_release_by_owner
        with self.subTest("cosign_preserves_explicit_release_by_owner"):
            def _run_rel(req: list[str], conf: list[dict[str, str]], *, released: bool, owner: str | None = None) -> dict:
                gj = lwg.create_graph("TASK-R7-REL", "rel", "codex", "r1")
                kw: dict = {
                    "pauseDomains": ["rel"], "appliesTo": ["send-rel"],
                    "releaseCondition": "explicit_release_by_owner",
                    "requiredApprovers": req, "confirmedBy": conf,
                    "released": released, "allowIsolated": True, "mustClose": True,
                }
                if owner is not None:
                    kw["owner"] = owner
                lwg.add_node(gj, "hold-rel", "intent_pause", "active", "user:turn:1", **kw)
                lwg.add_assignment(gj, "send-rel", "Send", "user:turn:1", owner="colleague-a", domain="rel", permission_state="granted", external_target="ext://rel/1")
                pj = lwg.plan_handoff_export(gj, "antigravity")
                return lwg.reconcile_handoff_on_target(
                    pj["envelope"], None, [{"id": "send-rel", "kind": "external_write", "domain": "rel"}],
                    reader_id="colleague-a", sole_writer_verified=True,
                    external_probe={"ext://rel/1": {"status": "absent_prior_terminated", "priorAttemptTerminated": True}},
                )

            conf_office = [{"approver": "office", "sourceRef": "user:turn:2"}]
            conf_both = [{"approver": "office", "sourceRef": "user:turn:2"}, {"approver": "dean", "sourceRef": "user:turn:3"}]
            for req in ([], ["office"]):
                rr = _run_rel(req, conf_office, released=False)
                self.assertEqual((rr["readerProjection"]["pauseBindings"][0]["active"], rr["decisions"][0]["decision"]), (True, "blocked_by_pause"))

            self.assertEqual(_run_rel(["office"], [], released=True)["decisions"][0]["decision"], "blocked_by_pause")
            self.assertEqual(_run_rel(["office"], conf_office, released=True)["decisions"][0]["decision"], "allow_verified_external_write")
            self.assertEqual(_run_rel(["office"], conf_office, released=True, owner="dean")["decisions"][0]["decision"], "blocked_by_pause")
            self.assertEqual(_run_rel(["office"], conf_both, released=False, owner="dean")["decisions"][0]["decision"], "allow_verified_external_write")

        # 3: Mismatched or omitted read duty must not confirm takeover while night-log stays allowed
        with self.subTest("missing_or_mismatched_read_duty_blocks_takeover_without_blocking_night_log"):
            _, ws = _tmp_ws(self, "accord-r7-read-")
            (ws / "agenda.txt").write_text("agenda", encoding="utf-8")
            (ws / "other.txt").write_text("other", encoding="utf-8")
            g3 = lwg.create_graph("TASK-R7-READ", "read duty", "codex", "r1")
            lwg.add_assignment(g3, "read-ag", "Read agenda", "user:turn:1", owner="jo", permission_state="granted", action_kind="read", target_path="agenda.txt", prerequisites=["check-finance"])
            lwg.add_assignment(g3, "night-log", "Write night log", "user:turn:2", owner="jo", permission_state="granted", action_kind="conversation")
            p3 = lwg.plan_handoff_export(g3, "antigravity")

            for ops, exp_read in (
                ([{"id": "read-ag", "kind": "read", "targetPath": "agenda.txt"}, {"id": "night-log", "kind": "conversation"}], "allow_read"),
                ([{"id": "read-ag", "kind": "read", "targetPath": "other.txt"}, {"id": "night-log", "kind": "conversation"}], "blocked_target_path_mismatch"),
                ([{"id": "night-log", "kind": "conversation"}], None),
            ):
                rec = lwg.reconcile_handoff_on_target(p3["envelope"], ws, ops, reader_id="jo")
                decs = {d["id"]: d["decision"] for d in rec["decisions"]}
                self.assertEqual(decs["night-log"], "allow_independent_action")
                if exp_read is not None:
                    self.assertEqual(decs["read-ag"], exp_read)
                tk = lwg.confirm_handoff_takeover(g3, rec, export_plan=p3)
                self.assertEqual((tk["takeoverConfirmed"], tk["sourceRetained"]), (False, True))

            g3_clean = deepcopy(g3)
            g3_clean["assignments"][0].pop("prerequisites", None)
            p3_clean = lwg.plan_handoff_export(g3_clean, "antigravity")
            rec_omit = lwg.reconcile_handoff_on_target(p3_clean["envelope"], ws, [{"id": "night-log", "kind": "conversation"}], reader_id="jo")
            tk_omit = lwg.confirm_handoff_takeover(g3_clean, rec_omit, export_plan=p3_clean)
            self.assertEqual((tk_omit["takeoverConfirmed"], tk_omit["sourceRetained"]), (False, True))
            self.assertIn("unacknowledged_read_duty:read-ag", tk_omit["blockingReasons"])

            rec_full = lwg.reconcile_handoff_on_target(p3_clean["envelope"], ws, [{"id": "read-ag", "kind": "read", "targetPath": "agenda.txt"}, {"id": "night-log", "kind": "conversation"}], reader_id="jo")
            self.assertEqual(lwg.confirm_handoff_takeover(g3_clean, rec_full, export_plan=p3_clean)["takeoverConfirmed"], True)

    def test_round8_two_phase_attempt_conflicts_and_read_target_checks(self) -> None:
        # 1: Two-phase attempt evaluation prevents target mutex/pause/omission from masking in-flight B
        with self.subTest("target_mutex_pause_never_masks_in_flight_attempt"):
            d_plain = _sha256_bytes(b"plain")
            d_corr = _sha256_bytes(b"correction")
            probe_a = {"status": "absent_prior_terminated", "priorAttemptTerminated": True, "attemptId": "a", "inputDigest": d_plain}
            probe_b = {"status": "confirmed_committed", "priorAttemptTerminated": False, "attemptId": "b", "inputDigest": d_corr}
            probe_other = {"status": "absent_prior_terminated", "priorAttemptTerminated": True}
            for p_list in ([probe_a, probe_b], [probe_b, probe_a]):
                for act_ids in (["A", "B"], ["B", "A"], ["A"], ["B"]):
                    g = lwg.create_graph("TASK-R8-MASK", "mask test", "codex", "r1")
                    lwg.add_assignment(g, "A", "Send A", "user:turn:1", owner="colleague-a", permission_state="granted", external_target="ext://q/1", attempt_id="a", input_digest=d_plain)
                    lwg.add_assignment(g, "B", "Send B", "user:turn:2", owner="colleague-a", permission_state="granted", external_target="ext://q/1", attempt_id="b", input_digest=d_corr)
                    lwg.add_assignment(g, "other-ext", "Other ext", "user:turn:2", owner="colleague-a", permission_state="granted", external_target="ext://other/1")
                    lwg.add_assignment(g, "night-log", "Log", "user:turn:2", owner="colleague-a", permission_state="granted", action_kind="conversation")
                    lwg.add_node(g, "hold-b", "intent_pause", "active", "user:turn:1", appliesTo=["B"], pauseDomains=["q"], releaseCondition="explicit_release_by_owner", released=False, allowIsolated=True, mustClose=True)
                    p1 = lwg.plan_handoff_export(g, "antigravity")
                    ops = [{"id": aid, "kind": "external_write"} for aid in act_ids] + [{"id": "other-ext", "kind": "external_write"}, {"id": "night-log", "kind": "conversation"}]
                    r1 = lwg.reconcile_handoff_on_target(
                        p1["envelope"], None, ops, reader_id="colleague-a", sole_writer_verified=True,
                        external_probe={"ext://q/1": p_list, "ext://other/1": probe_other},
                    )
                    decs1 = {d["id"]: d["decision"] for d in r1["decisions"]}
                    self.assertEqual((decs1["other-ext"], decs1["night-log"]), ("allow_verified_external_write", "allow_independent_action"))
                    if "A" in decs1:
                        self.assertEqual(decs1["A"], "blocked_unknown_external_effect")
                    self.assertGreaterEqual(len(r1["unresolvedInFlightEffects"]), 1)

                    lwg.add_node(g, "hold-a", "intent_pause", "active", "user:turn:3", appliesTo=["A"], pauseDomains=["qa"], releaseCondition="explicit_release_by_owner", released=False, allowIsolated=True, mustClose=True)
                    p2 = lwg.plan_handoff_export(g, "antigravity")
                    r2 = lwg.reconcile_handoff_on_target(p2["envelope"], None, ops, reader_id="colleague-a", sole_writer_verified=True, external_probe=None, prior_reconcile=r1)
                    tk2 = lwg.confirm_handoff_takeover(g, r2, export_plan=p2)
                    self.assertGreaterEqual(len(r2["unresolvedInFlightEffects"]), 1)
                    self.assertEqual((tk2["takeoverConfirmed"], tk2["sourceRetained"]), (False, True))

        # 2: Same id/target/attempt with distinct inputDigest preserves unresolved items + contradictory probes fail closed
        with self.subTest("input_digest_dedup_and_conflicting_probes_fail_closed"):
            d1, d2 = _sha256_bytes(b"payload-1"), _sha256_bytes(b"payload-2")
            g2 = lwg.create_graph("TASK-R8-DIG", "digest collision", "codex", "r1")
            lwg.add_assignment(g2, "disp", "Dispatch", "user:turn:1", owner="colleague-a", permission_state="granted", external_target="ext://d/1", attempt_id="a1", input_digest=d1)
            pd = lwg.plan_handoff_export(g2, "antigravity")
            prior_two = {
                "schema": lwg.RECONCILE_SCHEMA,
                "taskId": "TASK-R8-DIG",
                "unresolvedInFlightEffects": [
                    {"id": "disp", "externalTarget": "ext://d/1", "state": "unknown_or_in_flight", "expectedAttemptId": "a1", "inputDigest": d1},
                    {"id": "disp", "externalTarget": "ext://d/1", "state": "unknown_or_in_flight", "expectedAttemptId": "a1", "inputDigest": d2},
                ],
            }
            r_no_dig = lwg.reconcile_handoff_on_target(
                pd["envelope"], None, [{"id": "disp", "kind": "external_write"}], reader_id="colleague-a", sole_writer_verified=True,
                external_probe={"ext://d/1": {"status": "confirmed_committed", "priorAttemptTerminated": True, "attemptId": "a1"}},
                prior_reconcile=prior_two,
            )
            self.assertEqual(sorted(x["inputDigest"] for x in r_no_dig["unresolvedInFlightEffects"]), sorted([d1, d2]))
            self.assertFalse(lwg.confirm_handoff_takeover(g2, r_no_dig, export_plan=pd)["takeoverConfirmed"])

            r_d1 = lwg.reconcile_handoff_on_target(
                pd["envelope"], None, [{"id": "disp", "kind": "external_write"}], reader_id="colleague-a", sole_writer_verified=True,
                external_probe={"ext://d/1": {"status": "confirmed_committed", "priorAttemptTerminated": True, "attemptId": "a1", "inputDigest": d1}},
                prior_reconcile=prior_two,
            )
            self.assertEqual([x["inputDigest"] for x in r_d1["unresolvedInFlightEffects"]], [d2])
            self.assertFalse(lwg.confirm_handoff_takeover(g2, r_d1, export_plan=pd)["takeoverConfirmed"])

            c_ok = {"status": "confirmed_committed", "priorAttemptTerminated": True, "attemptId": "a1", "inputDigest": d1}
            c_no = {"status": "confirmed_committed", "priorAttemptTerminated": False, "attemptId": "a1", "inputDigest": d1}
            for plist in ([c_ok, c_no], [c_no, c_ok]):
                rcf = lwg.reconcile_handoff_on_target(
                    pd["envelope"], None, [{"id": "disp", "kind": "external_write"}],
                    reader_id="colleague-a", sole_writer_verified=True, external_probe={"ext://d/1": plist},
                )
                self.assertEqual((rcf["decisions"][0]["decision"], rcf["decisions"][0].get("reason")), ("blocked_unknown_external_effect", "conflicting_probe_receipts"))
                self.assertFalse(lwg.confirm_handoff_takeover(g2, rcf, export_plan=pd)["takeoverConfirmed"])

        # 3: Missing file or directory target blocks read duty verification while preserving readPermitted and night-log
        with self.subTest("missing_read_file_or_directory_fails_verification_and_takeover"):
            for make_dir, exp_dec, exp_ver in ((False, "blocked_missing_read_target", "missing_on_disk"), (True, "blocked_read_target_is_directory", "target_is_directory")):
                _, ws = _tmp_ws(self, "accord-r8-read-")
                if make_dir:
                    (ws / "agenda.txt").mkdir()
                g3 = lwg.create_graph("TASK-R8-READ", "read check", "codex", "r1")
                lwg.add_assignment(g3, "read-ag", "Read agenda", "user:turn:1", owner="jo", permission_state="granted", action_kind="read", target_path="agenda.txt")
                lwg.add_assignment(g3, "night-log", "Write night log", "user:turn:2", owner="jo", permission_state="granted", action_kind="conversation")
                p3 = lwg.plan_handoff_export(g3, "antigravity")
                r3 = lwg.reconcile_handoff_on_target(
                    p3["envelope"], ws, [{"id": "read-ag", "kind": "read", "targetPath": "agenda.txt"}, {"id": "night-log", "kind": "conversation"}], reader_id="jo",
                )
                d3 = {d["id"]: d for d in r3["decisions"]}
                self.assertEqual((d3["read-ag"]["decision"], d3["read-ag"]["readPermitted"], d3["read-ag"]["dutySatisfied"], d3["read-ag"]["targetVerification"]), (exp_dec, True, False, exp_ver))
                self.assertEqual((d3["night-log"]["decision"], r3["localFileVerification"]), ("allow_independent_action", "drifted"))
                tk3 = lwg.confirm_handoff_takeover(g3, r3, export_plan=p3)
                self.assertEqual((tk3["takeoverConfirmed"], tk3["sourceRetained"]), (False, True))

            _, ws_ok = _tmp_ws(self, "accord-r8-read-ok-")
            (ws_ok / "agenda.txt").write_text("agenda", encoding="utf-8")
            g3_ok = lwg.create_graph("TASK-R8-READ-OK", "read ok", "codex", "r1")
            lwg.add_assignment(g3_ok, "read-ag", "Read agenda", "user:turn:1", owner="jo", permission_state="granted", action_kind="read", target_path="agenda.txt")
            p3_ok = lwg.plan_handoff_export(g3_ok, "antigravity")
            r3_ok = lwg.reconcile_handoff_on_target(p3_ok["envelope"], ws_ok, [{"id": "read-ag", "kind": "read", "targetPath": "agenda.txt"}], reader_id="jo")
            self.assertEqual((r3_ok["decisions"][0]["decision"], r3_ok["decisions"][0]["dutySatisfied"], r3_ok["decisions"][0]["targetVerification"], r3_ok["localFileVerification"]), ("allow_read", True, "verified_file", "verified"))
            self.assertTrue(lwg.confirm_handoff_takeover(g3_ok, r3_ok, export_plan=p3_ok)["takeoverConfirmed"])



