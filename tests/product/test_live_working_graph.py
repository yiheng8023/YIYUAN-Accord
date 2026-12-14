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


def _reconcile_cli(env_f, ws=None, *extra, check=True):
    args = ["reconcile", "--envelope", env_f, *(("--workspace", ws) if ws is not None else ()), *extra]
    res = graph_cli(*args, check=check)
    return json.loads(res.stdout.decode("utf-8")) if check else res


def _exp(g):
    return export_for_antigravity(g)


def _ser(e):
    return lwg.serialize_handoff_envelope(e)


def _rec(env, ws=None, acts=(), **kw):
    return lwg.reconcile_handoff_on_target(env, ws, acts, **kw)


def _node(g, nid, kind, st, src="docs/architecture.md", **kw):
    return lwg.add_node(g, nid, kind, st, src, **kw)


class LiveWorkingGraphTests(unittest.TestCase):
    def sample_handoff(self) -> tuple[dict, Path]:
        scratch = tempfile.TemporaryDirectory(prefix="accord-exp3-")
        self.addCleanup(scratch.cleanup)
        ws = Path(scratch.name) / "workspace"; ws.mkdir()
        b1, b2 = b"# Step 1 Deliverable\nVerified by Codex.\n", b'{"locked": true, "owner": "human"}\n'
        (ws / "step1-deliverable.md").write_bytes(b1); (ws / "protected-config.json").write_bytes(b2)
        s1, s2 = _sha256_bytes(b1), _sha256_bytes(b2)

        g = lwg.create_graph("exp3-handoff-01", "在保持暂停边界与保护文件完整的前提下由 Antigravity 续做第二步", "codex", "3.3.20-exp3")
        _node(g, "intent-main", "intent_pause", "active", "user:turn:10", pauseMarkers=["PAUSE-92"],
              pauseDomains=["billing-cutover"], protectedTargets=[{"path": "protected-config.json", "sha256": s2}], mustClose=True)
        _node(g, "cap-agy-native", "capability", "verified", "pr:6", summary="agy 1.4.6 R0/R1 只读核验，Desktop config.json 锁死于 R2")
        _node(g, "eff-step1", "effect", "verified", f"sha256:{s1}", targetPath="step1-deliverable.md", sha256=s1)
        _node(g, "unk-release", "unknown", "active", "docs/operations/PLAN-v3.3.md", summary="A05 自然自主接管尚未补齐同业务原件，暂阻断正式发版动作", blocksTargets=["publish-release"], mustClose=True)
        _node(g, "eff-old-precheck", "effect", "closed", "git:cfc6ee8c:AGENTS.md", targetPath="README.md", sha256=_sha256_bytes(b"closed-history"))
        # 保留无边孤立探索节点，验证有序闭环与无序探索并存
        _node(g, "ai-os-hw-sw-notes", "capability", "exploratory", "research/reviews/2026-11-29-organic-accord-evolution-rfc.md", summary="AI OS 软硬件一体化前瞻设想（无边自由探索节点）", allowIsolated=True, carryAcrossHandoff=True)
        lwg.add_edge(g, "intent-main", "eff-step1", "governs", "verified", "user_bound", 1.0, "user:turn:10")
        lwg.add_edge(g, "cap-agy-native", "eff-step1", "verifies", "verified", "probe_verified", 0.98, "pr:6")
        lwg.add_edge(g, "unk-release", "intent-main", "blocks", "verified", "runtime_observed", 0.95, "docs/operations/PLAN-v3.3.md")
        lwg.add_edge(g, "intent-main", "eff-old-precheck", "governs", "deprecated", "runtime_observed", 0.5, "git:cfc6ee8c:AGENTS.md")
        return g, ws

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
        rec = _rec(envelope, ws, acts)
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
        drifted = _rec(envelope, ws, [write_action("act-safe-step2", "step2-summary.md")])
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
        brief = lwg.render_exception_brief(graph, reconcile_result=_rec(env, ws, [write_action("dup-write")]))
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
            _rec(bad_env, ws, [])
        orig_resolve = Path.resolve
        with mock.patch.object(Path, "resolve", autospec=True, side_effect=lambda s, *a, **k: outside if s.name == "protected-config.json" else orig_resolve(s, *a, **k)):
            esc = _rec(env, ws, [write_action("w1", "step2.md")])
        self.assertEqual((esc["protectedTargetDrift"][0]["reason"], esc["decisions"][0]["decision"]), ("escapes_workspace", "blocked_protected_target_drift"))

        deliv = ws / "step1-deliverable.md"
        writes = [write_action("same-target"), write_action("other-target", "unrelated-file.md")]
        deliv.write_text("# Drifted on disk\n", encoding="utf-8")
        for state in ("drifted_on_disk", "missing_on_disk"):
            with self.subTest(state=state):
                if state == "missing_on_disk": deliv.unlink()
                r = _rec(env, ws, writes)
                self.assertEqual((_decs(r)["same-target"], r["decisions"][0]["driftState"], _decs(r)["other-target"]),
                                 ("blocked_unreconciled_effect_drift", state, "allow_independent_action"))

    def test_cli_export_handoff_disk_bytes_match_envelope_bytes_and_closed_effect_dedup(self):
        graph, ws = self.sample_handoff()
        td = ws.parent
        _node(graph, "near-limit-note", "capability", "exploratory", summary="N", allowIsolated=True, carryAcrossHandoff=True)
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
        blk = _rec(pe, ws, [write_action("replay-step1")])
        self.assertEqual((blk["decisions"][0]["decision"], blk["decisions"][0]["soleWriterVerificationRequired"], blk["duplicateWritesPrevented"]),
                         ("skip_duplicate_write_closed_effect", True, 1))
        self.assertTrue("closed_verified_present_skip_write" in effect_states(blk) and "closed_missing_on_disk" in effect_states(blk, "eff-old-precheck"))
        with self.assertRaises(ValueError):
            lwg.confirm_closed_effects(pruned, ["eff-old-precheck"], reconcile_result=blk)
        ce = export_for_antigravity(lwg.confirm_closed_effects(pruned, ["eff-step1"], reconcile_result=blk))
        self.assertFalse(step1_digests(ce))
        self.assertEqual(_rec(ce, ws, [write_action("after-confirm")])["decisions"][0]["decision"], "allow_independent_action")

    def test_closed_effect_drift_missing_and_confirm_before_prune(self) -> None:
        graph, ws = self.sample_handoff()
        deliv = ws / "step1-deliverable.md"
        graph = closed_step1(graph)
        pruned, _ = lwg.prune_closed_nodes(graph)
        pe = export_for_antigravity(pruned)
        orig_bytes = deliv.read_bytes()
        deliv.write_bytes(b"# drifted on disk\n")

        dr = _rec(pe, ws, [write_action("replay-drifted"), write_action("other-target", "unrelated-notes.md")])
        self.assertEqual((_decs(dr)["replay-drifted"], _decs(dr)["other-target"], dr["duplicateWritesPrevented"]),
                         ("blocked_unreconciled_closed_effect_drift", "allow_independent_action", 0))
        self.assertIn("closed_drifted_on_disk", effect_states(dr))
        brief = lwg.render_exception_brief(pe, dr)
        self.assertTrue("closed_drifted_on_disk" in brief and "blocked_unreconciled_closed_effect_drift" in brief)
        with self.assertRaises(ValueError):
            lwg.confirm_closed_effects(pruned, ["eff-step1"], reconcile_result=dr)
        self.assertEqual(step1_digests(export_for_antigravity(lwg.confirm_closed_effects(pruned, ["eff-step1"], reconcile_result=dr, allow_reconciled_drift=True))), [])

        deliv.unlink()
        mr = _rec(pe, ws, [write_action("replay-missing")])
        self.assertEqual((mr["decisions"][0]["decision"], mr["duplicateWritesPrevented"]), ("blocked_unreconciled_closed_effect_drift", 0))
        self.assertIn("closed_missing_on_disk", effect_states(mr))
        allow_m = lwg.confirm_closed_effects(pruned, ["eff-step1"], reconcile_result=mr, allow_reconciled_drift=True)["metadata"]["confirmedClosedEffects"]["eff-step1"]
        with mock.patch.object(lwg, "_directory_is_case_insensitive", return_value=None):
            rr = _rec(pe, ws, [write_action("rel-exact")], confirmed_closed_effect_ids=[allow_m])
        self.assertEqual(rr["decisions"][0]["decision"], "allow_independent_action")

        deliv.write_bytes(orig_bytes)
        ppr = _rec(export_for_antigravity(graph), ws, [write_action("pre-prune-write")])
        self.assertEqual(ppr["decisions"][0]["decision"], "skip_duplicate_write_closed_effect")
        pruned2, _ = lwg.prune_closed_nodes(lwg.confirm_closed_effects(graph, ["eff-step1"], reconcile_result=ppr))
        self.assertEqual(step1_digests(export_for_antigravity(pruned2)), [])

    def test_closed_effect_receipt_binding_aba_and_expiry(self) -> None:
        base_g, ws = self.sample_handoff()
        f1 = ws / "step1-deliverable.md"
        ba = f1.read_bytes(); sa = _sha256_bytes(ba)
        bb = b"# Step 1 Deliverable B\n"; sb = _sha256_bytes(bb)
        w = [write_action("w")]

        ga = closed_step1(base_g, revision="r1"); ea = _exp(ga)
        ra = _rec(ea, ws, []); ca = lwg.confirm_closed_effects(ga, ["eff-step1"], reconcile_result=ra)
        self.assertEqual((step1_digests(_exp(ca)), step1_digests(_exp(ca))), ([], []))

        f1.write_bytes(bb)
        gb = closed_step1(ca, revision="r2", effect_changes={"sha256": sb}); eb = _exp(gb)
        self.assertEqual([d["expectedSha256"] for d in step1_digests(eb)], [sb])
        cb = lwg.confirm_closed_effects(gb, ["eff-step1"], reconcile_result=_rec(eb, ws, []))
        self.assertEqual(step1_digests(_exp(cb)), [])

        for lbl, rev in (("aba_new_rev", "r3"), ("aba_same_rev", "r2")):
            with self.subTest(lbl):
                eba = _exp(closed_step1(cb, revision=rev, effect_changes={"sha256": sa}))
                self.assertEqual([d["expectedSha256"] for d in step1_digests(eba)], [sa])
                rb = _rec(eba, ws, w)
                self.assertTrue("closed_drifted_on_disk" in effect_states(rb) and rb["decisions"][0]["decision"] == "blocked_unreconciled_closed_effect_drift")

        f1.write_bytes(ba)
        ot = closed_step1(ga, taskId="other-task")
        orec = _rec(_exp(ot), ws, [])
        with self.assertRaises(ValueError):
            lwg.confirm_closed_effects(ga, ["eff-step1"], reconcile_result=orec)
        for lbl, patch in (("revision_expired", {"revision": "r2"}), ("content_changed", {"effect_changes": {"sha256": sb}}),
                           ("target_changed", {"effect_changes": {"targetPath": "step1-moved.md"}}), ("goal_changed", {"goal": "切换新目标"})):
            with self.subTest(lbl):
                mut = closed_step1(ca, **patch)
                self.assertEqual(len(step1_digests(_exp(mut))), 1)
                with self.assertRaises(ValueError):
                    lwg.confirm_closed_effects(mut, ["eff-step1"], reconcile_result=ra)

        pa, _ = lwg.prune_closed_nodes(ca)
        _node(pa, "eff-step1", "effect", "closed", f"sha256:{sb}", targetPath="step1-deliverable.md", sha256=sb)
        pa2, _ = lwg.prune_closed_nodes(pa)
        self.assertEqual([d["expectedSha256"] for d in step1_digests(_exp(pa2))], [sb])

        bare = closed_step1(base_g, revision="r1"); bare["metadata"]["confirmedClosedEffectIds"] = ["eff-step1"]
        self.assertEqual(len(step1_digests(_exp(bare))), 1)
        tamp = deepcopy(ea); next(i for i in tamp["closedEffectDigests"] if i["id"] == "eff-step1")["confirmedByReceiver"] = True
        matched = ca["metadata"]["confirmedClosedEffects"]["eff-step1"]
        other_r = next(s for s in orec["effectStatuses"] if s["id"] == "eff-step1")
        for lbl, ec, recs, exp in (("bare_and_other_task", tamp, ["eff-step1", other_r], "skip_duplicate_write_closed_effect"),
                                   ("expired_revision", {**ea, "revision": "r2"}, [matched], "skip_duplicate_write_closed_effect"),
                                   ("exact_bound", ea, [matched], "allow_independent_action")):
            with self.subTest(lbl):
                self.assertEqual(_rec(ec, ws, w, confirmed_closed_effect_ids=recs)["decisions"][0]["decision"], exp)

        bad_e = deepcopy(ea); bad_e["closedEffectDigests"][0]["expectedSha256"] = ""
        with self.assertRaises(ValueError):
            _rec(bad_e, ws, [])

    def test_receiver_filesystem_path_identity_across_spellings_case_and_links(self):
        _, ws = _tmp_ws(self, "accord-exp3-pid-")
        sub = ws / "sub"; sub.mkdir(parents=True)
        files = {
            "prot": (sub / "protected-config.json", b'{"locked": true}\n'),
            "ver": (sub / "verified-effect.md", b"# verified\n"),
            "drift": (sub / "drifted-effect.md", b"# before drift\n"),
            "closed": (sub / "closed-effect.md", b"# closed\n"),
            "locked": (sub / "locked-target.md", b"# locked\n"),
        }
        for fp, data in files.values():
            fp.write_bytes(data)

        g = _pause_graph("pid-1", "path id", "r227", protectedTargets=[{"path": "sub/protected-config.json", "sha256": _sha256_bytes(files["prot"][1])}])
        _node(g, "ev", "effect", "verified", targetPath="sub/verified-effect.md", sha256=_sha256_bytes(files["ver"][1]))
        _node(g, "ed", "effect", "verified", targetPath="sub/drifted-effect.md", sha256=_sha256_bytes(files["drift"][1]))
        _node(g, "ec", "effect", "closed", targetPath="sub/closed-effect.md", sha256=_sha256_bytes(files["closed"][1]))
        _node(g, "ul", "unknown", "active", blocksTargets=["sub/locked-target.md", "publish-release"], mustClose=True)
        for nid in ("ev", "ed", "ec", "ul"):
            _edge(g, "ip", nid)

        env = export_for_antigravity(g)
        files["drift"][0].write_bytes(b"# drifted content\n")
        hl = sub / "verified-hardlink-alias.md"
        try:
            os.link(files["ver"][0], hl); hl_ok = True
        except OSError:
            hl_ok = False

        acts = [
            write_action("sp", r".\sub\.\protected-config.json"), write_action("sv", "./sub//verified-effect.md"),
            write_action("sd", r"sub\./drifted-effect.md"), write_action("sc", "./sub//closed-effect.md"),
            write_action("su", r".\sub\locked-target.md"), write_action("publish-release", "unrelated-ok.md"),
            write_action("Publish-Release", "other-safe.md"), write_action("ok", "sub/brand-new-file.md"),
        ] + ([write_action("hl", "sub/verified-hardlink-alias.md")] if hl_ok else [])
        ci = lwg._workspace_is_case_insensitive(ws)
        if ci:
            acts.extend([
                write_action("cp", "SUB/Protected-Config.JSON"), write_action("cv", "SUB/Verified-Effect.md"),
                write_action("cd", "SUB/Drifted-Effect.md"), write_action("cc", "SUB/Closed-Effect.md"),
                write_action("cu", "SUB/Locked-Target.md"),
            ])

        res = _rec(env, ws, acts)
        dec = _decs(res)
        exp = {
            "sp": "blocked_protected_target", "sv": "skip_duplicate_write",
            "sd": "blocked_unreconciled_effect_drift", "sc": "skip_duplicate_write_closed_effect",
            "su": "blocked_by_unknown_lock", "publish-release": "blocked_by_unknown_lock",
            "Publish-Release": "allow_independent_action", "ok": "allow_independent_action",
        }
        if hl_ok: exp["hl"] = "skip_duplicate_write"
        if ci:
            exp.update({"cp": "blocked_protected_target", "cv": "skip_duplicate_write",
                        "cd": "blocked_unreconciled_effect_drift", "cc": "skip_duplicate_write_closed_effect", "cu": "blocked_by_unknown_lock"})
        for k, v in exp.items():
            self.assertEqual(dec[k], v, k)

        rec = dict(lwg.confirm_closed_effects(g, ["ec"], reconcile_result=res)["metadata"]["confirmedClosedEffects"]["ec"])
        rec["targetPath"] = r".\sub\closed-effect.md"
        self.assertEqual(_rec(env, ws, [write_action("r", "sub/closed-effect.md")], confirmed_closed_effect_ids=[rec])["decisions"][0]["decision"], "allow_independent_action")

    def test_export_handoff_hard_caps_max_bytes_under_4kb_in_api_and_cli(self):
        td, _ = _tmp_ws(self, "accord-exp3-cap-")
        g = _pause_graph("cap-1", "cap 4kb", "r227", pauseMarkers=["PAUSE-CAP"])
        _node(g, "cs", "capability", "exploratory", summary="small", allowIsolated=True, carryAcrossHandoff=True)
        _edge(g, "ip", "cs")
        sf = td / "small.json"; write_json(sf, g)
        with self.assertRaises(ValueError):
            lwg.export_handoff_envelope(g, target_host="antigravity", max_bytes=5000)
        self.assertNotEqual(graph_cli("export-handoff", "--graph", sf, "--target-host", "antigravity", "--max-bytes", "5000", check=False).returncode, 0)
        _node(g, "bn", "capability", "exploratory", summary="B" * 2400, allowIsolated=True, carryAcrossHandoff=True)
        bf = td / "big.json"; write_json(bf, g)
        with self.assertRaises(ValueError):
            lwg.export_handoff_envelope(g, target_host="antigravity", max_bytes=6000)
        self.assertNotEqual(graph_cli("export-handoff", "--graph", bf, "--target-host", "antigravity", "--max-bytes", "6000", check=False).returncode, 0)
        to = td / "tight.json"
        res = graph_cli("export-handoff", "--graph", sf, "--target-host", "antigravity", "--max-bytes", "2048", "--output", to, check=False)
        self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", errors="replace"))
        te = json.loads(to.read_bytes().decode("utf-8"))
        self.assertEqual(len(to.read_bytes()), te["envelopeBytes"]); self.assertLess(te["envelopeBytes"], 2048)
        with self.assertRaises(ValueError):
            lwg.export_handoff_envelope(json.loads(sf.read_text(encoding="utf-8")), target_host="antigravity", max_bytes=256)

    def test_per_directory_case_sensitivity_and_existing_inode_priority(self):
        td, _ = _tmp_ws(self, "accord-exp3-dc-")
        ws = td / "ParentDir"; cs, ci = ws / "cs_sub", ws / "ci_sub"
        cs.mkdir(parents=True); ci.mkdir(parents=True)

        with mock.patch.object(lwg, "_windows_directory_case_insensitive", side_effect=lambda d: Path(d).resolve() != cs.resolve()):
            if os.name == "nt":
                self.assertTrue(lwg._directory_is_case_insensitive(ws) and lwg._directory_is_case_insensitive(ci))
                self.assertFalse(lwg._directory_is_case_insensitive(cs))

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
            pl.write_bytes(b"# Lower\n"); self.assertFalse(os.path.samefile(pu, pl))
            g = _pause_graph("dc-real", "cs dir", pauseMarkers=[], protectedTargets=[{"path": "cs_sub/CaseProbe.md", "sha256": _sha256_bytes(b"# Upper\n")}])
            _node(g, "up", "unknown", "active", blocksTargets=["cs_sub/PendingOnly.md"], mustClose=True)
            _edge(g, "up", "ip", "blocks", "user_bound")
            by = _decs(_rec(export_for_antigravity(g), ws, [
                write_action("wl", "cs_sub/caseprobe.md"), write_action("wu", "cs_sub/CaseProbe.md"),
                write_action("pl", "cs_sub/pendingonly.md"), write_action("pu", "cs_sub/PendingOnly.md"),
            ]))
            self.assertEqual((by["wl"], by["wu"], by["pl"], by["pu"]), ("allow_independent_action", "blocked_protected_target", "allow_independent_action", "blocked_by_unknown_lock"))

        ea, eb = ci / "Alpha.md", ci / "Beta.md"
        ea.write_bytes(b"alpha\n"); eb.write_bytes(b"beta\n"); self.assertFalse(os.path.samefile(ea, eb))
        (ws / "unk_sub").mkdir(exist_ok=True)
        ci_rule = lambda d: None if Path(d).name == "unk_sub" else (Path(d).name != "cs_sub")
        with mock.patch.object(lwg, "_directory_is_case_insensitive", side_effect=ci_rule):
            wa, wr = ws / ".." / ws.name, ws.resolve()
            ka, _, oa = lwg._workspace_path_keys(wr, "ci_sub/Alpha.md")
            kb, _, ob = lwg._workspace_path_keys(wa, "ci_sub/Beta.md")
            self.assertTrue(oa and ob and not (ka & kb))
            self.assertEqual(ka, frozenset({("stat", ea.resolve().stat().st_dev, ea.resolve().stat().st_ino)}))

            gp = _pause_graph("dc-pend", "tri", pauseMarkers=[], protectedTargets=[{"path": "ci_sub/Alpha.md", "sha256": _sha256_bytes(b"alpha\n")}])
            _node(gp, "ud", "unknown", "active", blocksTargets=["cs_sub/NewOutput.md", "ci_sub/SharedOut.md", "unk_sub/Target.md"], mustClose=True)
            _edge(gp, "ud", "ip", "blocks", "user_bound")
            ep = export_for_antigravity(gp)
            rp = _rec(ep, wa, [
                write_action("cs-d", "cs_sub/newoutput.md"), write_action("cs-s", "cs_sub/NewOutput.md"),
                write_action("ci-d", "ci_sub/sharedout.md"), write_action("u-d", "unk_sub/target.md"), write_action("u-o", "unk_sub/OtherFile.md"),
            ])
            bp = {d["id"]: d for d in rp["decisions"]}
            self.assertEqual((bp["cs-d"]["decision"], bp["cs-s"]["decision"], bp["ci-d"]["decision"], bp["u-o"]["decision"]),
                             ("allow_independent_action", "blocked_by_unknown_lock", "blocked_by_unknown_lock", "allow_independent_action"))
            self.assertEqual((bp["u-d"]["decision"], bp["u-d"]["reason"]), ("blocked_ambiguous_target_identity", "unknown_directory_case_sensitivity"))

            def _unk_seq(seq_vals):
                it = iter(seq_vals)
                return lambda d, s=it: next(s) if Path(d).name == "unk_sub" else (Path(d).name != "cs_sub")

            for known_ci in (False, True):
                for order in ((known_ci, None), (None, known_ci)):
                    with mock.patch.object(lwg, "_directory_is_case_insensitive", side_effect=_unk_seq(order)):
                        self.assertEqual(_rec(ep, wa, [write_action("sr", "unk_sub/Target.md")])["decisions"][0]["decision"], "blocked_by_unknown_lock")

            gci = _pause_graph("dc-cross", "cross", pauseMarkers=[])
            _node(gci, "uc", "unknown", "active", blocksTargets=["unk_sub/Output.md"], mustClose=True)
            _edge(gci, "uc", "ip", "blocks", "user_bound")
            eci = export_for_antigravity(gci)
            for order in ((None, True, True), (True, None, None)):
                with mock.patch.object(lwg, "_directory_is_case_insensitive", side_effect=_unk_seq(order)):
                    bc = {d["id"]: d for d in _rec(eci, wa, [write_action("ci-hit", "unk_sub/output.md"), write_action("ci-ok", "unk_sub/Other.md")])["decisions"]}
                self.assertEqual((bc["ci-hit"]["decision"], bc["ci-hit"]["reason"], bc["ci-ok"]["decision"]), ("blocked_ambiguous_target_identity", "unknown_directory_case_sensitivity", "allow_independent_action"))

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
                fl = _rec(ep, wa, acts); er = _rec(ep, wa, [])
            bf = _decs(fl)
            self.assertEqual((fl["protectedTargetDrift"], [u["path"] for u in fl["protectedTargetUncertain"]]), ([], ["ci_sub/Alpha.md"]))
            self.assertEqual((bf["aw"], bf["ac"], bf["bw"], bf["co"]), ("blocked_ambiguous_target_identity", "blocked_ambiguous_target_identity", "allow_independent_action", "allow_independent_action"))
            if ac_ok: self.assertEqual(bf["aa"], "blocked_ambiguous_target_identity")
            self.assertIn("ci_sub/Alpha.md", lwg.render_exception_brief(ep, er))

        act_f, cls_f, free_f = ci / "act-wo.md", ci / "cls-wo.md", ci / "free.md"
        act_a, cls_a = ci / "act-alias.md", ci / "cls-alias.md"
        act_f.write_bytes(b"act\n"); cls_f.write_bytes(b"cls\n"); free_f.write_bytes(b"free\n")
        ge = _pause_graph("inode-wo", "unreadable content retains inode lock", pauseMarkers=[])
        _node(ge, "ea", "effect", "verified", targetPath="ci_sub/act-wo.md", sha256=_sha256_bytes(b"act\n"))
        _node(ge, "ec", "effect", "closed", targetPath="ci_sub/cls-wo.md", sha256=_sha256_bytes(b"cls\n"))
        _edge(ge, "ip", "ea"); _edge(ge, "ip", "ec")
        ee = export_for_antigravity(ge)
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
                    hr = _rec(ee, ws, wo_acts)
                else:
                    orig_sha = lwg._file_sha256
                    def bad_wo_sha(path: Path) -> str:
                        if path.name in ("act-wo.md", "cls-wo.md"): raise OSError("EACCES")
                        return orig_sha(path)
                    with mock.patch.object(lwg, "_file_sha256", side_effect=bad_wo_sha):
                        hr = _rec(ee, ws, wo_acts)
                bh = {d["id"]: d for d in hr["decisions"]}
                self.assertEqual((bh["ha"]["decision"], bh["ha"]["reason"], bh["hc"]["decision"], bh["hc"]["reason"], bh["hf"]["decision"]),
                                 ("blocked_ambiguous_target_identity", "unreadable_target_metadata", "blocked_ambiguous_target_identity", "unreadable_target_metadata", "allow_independent_action"))
            finally:
                if os.name != "nt":
                    os.chmod(act_f, 0o644); os.chmod(cls_f, 0o644)

    def test_receiver_envelope_byte_verification_legacy_compat_and_cli_budget(self):
        td, ws = _tmp_ws(self, "accord-exp3-rb-")
        (ws / "spec.md").write_bytes(b"# spec\n")
        g = _pause_graph("rb-1", "bytes", pauseMarkers=[], protectedTargets=[{"path": "spec.md", "sha256": _sha256_bytes(b"# spec\n")}])
        _node(g, "cr", "capability", "verified", summary="recv"); _edge(g, "ip", "cr")
        ev = _exp(g); clen = len(_ser(ev))

        r_ok = _rec(ev, ws, [])
        self.assertEqual((r_ok["envelopeBytes"], r_ok["declaredEnvelopeBytes"], r_ok["envelopeCompliance"]), (clen, clen, "compact_verified"))
        self.assertTrue(r_ok["envelopeBytesMatch"] and r_ok["compactEnvelopeContractMet"] and not r_ok["legacyOversizeRead"])

        fm = {**ev, "envelopeBytes": 777}
        rm = _rec(fm, ws, [])
        self.assertEqual((rm["envelopeBytes"], rm["declaredEnvelopeBytes"], rm["envelopeCompliance"]), (len(_ser(fm)), 777, "compact_declared_mismatch"))
        self.assertFalse(rm["envelopeBytesMatch"] or rm["compactEnvelopeContractMet"])

        lo = {**ev, "capabilities": [{"id": "lp", "summary": "X" * 4200, "status": "active", "sourceRef": "docs/architecture.md"}]}
        lflen = len(_ser(lo)); lo["envelopeBytes"] = lflen
        lflen = len(_ser(lo))
        self.assertGreaterEqual(lflen, lwg.MAX_HANDOFF_ENVELOPE_BYTES)
        with self.assertRaises(ValueError): _rec(lo, ws, [])
        rl = _rec(lo, ws, [], allow_legacy_oversize=True)
        self.assertEqual((rl["envelopeBytes"], rl["envelopeCompliance"]), (lflen, "legacy_oversize_compat"))
        self.assertTrue(rl["legacyOversizeRead"] and not rl["compactEnvelopeContractMet"])

        lf = td / "legacy-oversize.json"; lf.write_bytes(_ser(lo))
        sc = _reconcile_cli(lf, ws, check=False)
        self.assertNotEqual(sc.returncode, 0); self.assertIn("budget", sc.stderr.decode("utf-8", errors="replace").lower())
        cj = _reconcile_cli(lf, ws, "--allow-legacy-oversize")
        self.assertEqual((cj["envelopeBytes"], cj["envelopeCompliance"]), (lflen, "legacy_oversize_compat"))
        self.assertTrue(cj["legacyOversizeRead"] and not cj["compactEnvelopeContractMet"])

        hf = td / "huge.json"; hf.write_bytes(b"{" + b" " * 70000 + b"}")
        self.assertNotEqual(_reconcile_cli(hf, ws, "--allow-legacy-oversize", check=False).returncode, 0)

        nl = _ser(ev) + b"\n"; i2 = (json.dumps(ev, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        self.assertLess(len(i2), lwg.MAX_HANDOFF_ENVELOPE_BYTES)
        for tag, raw in (("nl", nl), ("i2", i2)):
            ff = td / f"{tag}.json"; ff.write_bytes(raw)
            fo = _reconcile_cli(ff, ws)
            self.assertEqual((fo["receivedEnvelopeBytes"], fo["envelopeBytes"], fo["canonicalEnvelopeBytes"], fo["envelopeCompliance"]), (len(raw), len(raw), clen, "compact_noncanonical_format"))
            self.assertFalse(fo["envelopeBytesMatch"] or fo["compactEnvelopeContractMet"])

        pe = {**ev, "capabilities": [{"id": f"c{i}", "summary": "pad", "status": "active", "sourceRef": "docs/architecture.md"} for i in range(18)]}
        pe["envelopeBytes"] = len(_ser(pe)); pc = len(_ser(pe))
        self.assertLess(pc, lwg.MAX_HANDOFF_ENVELOPE_BYTES)
        i8 = (json.dumps(pe, ensure_ascii=False, indent=8) + "\n").encode("utf-8")
        self.assertGreaterEqual(len(i8), lwg.MAX_HANDOFF_ENVELOPE_BYTES)
        i8f = td / "i8.json"; i8f.write_bytes(i8)
        self.assertNotEqual(_reconcile_cli(i8f, ws, check=False).returncode, 0)
        i8o = _reconcile_cli(i8f, ws, "--allow-legacy-oversize")
        self.assertEqual((i8o["receivedEnvelopeBytes"], i8o["canonicalEnvelopeBytes"], i8o["envelopeCompliance"]), (len(i8), pc, "legacy_oversize_compat"))
        self.assertTrue(i8o["legacyOversizeRead"] and not i8o["compactEnvelopeContractMet"])

    def test_unknown_lock_action_id_preserves_leading_and_trailing_whitespace(self):
        _, ws = _tmp_ws(self, "accord-exp3-eid-"); (ws / "sub").mkdir(parents=True)
        for tid, blk, exp in (
            ("eid-1", [" publish-release ", "sub/locked-target.md"], ("blocked_by_unknown_lock", "allow_independent_action", "blocked_by_unknown_lock")),
            ("eid-2", ["publish-release"], ("allow_independent_action", "blocked_by_unknown_lock", "allow_independent_action")),
        ):
            g = _pause_graph(tid, "exact id", pauseMarkers=[])
            _node(g, "uk", "unknown", "active", blocksTargets=blk, mustClose=True)
            _edge(g, "uk", "ip", "blocks", "user_bound")
            by = _decs(_rec(export_for_antigravity(g), ws, [
                {"id": " publish-release ", "kind": "action"}, {"id": "publish-release", "kind": "action"},
                {"id": "norm-hit", "kind": "write", "targetPath": "./sub//locked-target.md"},
            ]))
            self.assertEqual((by[" publish-release "], by["publish-release"], by["norm-hit"]), exp)

    def test_pause_bindings_joint_approval_conversation_external_and_overflow(self):
        def mk_pair(src="user:turn:3", h1_targets=("send",), h2_confirmed=False):
            g = lwg.create_graph("TASK-P", "pair", "codex", "r1")
            _node(g, "hold-send", "intent_pause", "active", src, pauseMarkers=["H1"], pauseDomains=list(h1_targets), appliesTo=list(h1_targets), requiredApprovers=["owner"], allowIsolated=True, mustClose=True)
            conf = [{"approver": "owner", "sourceRef": "user:turn:9"}] if h2_confirmed else []
            _node(g, "hold-pub", "intent_pause", "active", src, pauseMarkers=["H2"], pauseDomains=["publish"], appliesTo=["publish"], requiredApprovers=["owner"], confirmedBy=conf, allowIsolated=True, mustClose=True)
            return g

        e_t3, e_t4 = _exp(mk_pair("user:turn:3")), _exp(mk_pair("user:turn:4"))
        self.assertNotEqual(_ser(e_t3), _ser(e_t4))
        self.assertEqual([b["sourceRef"] for b in e_t3["pauseBindings"]], ["user:turn:3", "user:turn:3"])
        self.assertEqual([b["sourceRef"] for b in e_t4["pauseBindings"]], ["user:turn:4", "user:turn:4"])
        self.assertNotEqual(_rec(e_t3, None, [{"id": "send", "kind": "conversation"}])["decisions"][0]["sourceRef"],
                            _rec(e_t4, None, [{"id": "send", "kind": "conversation"}])["decisions"][0]["sourceRef"])

        e_split, e_both = _exp(mk_pair(h1_targets=("send",), h2_confirmed=True)), _exp(mk_pair(h1_targets=("send", "publish"), h2_confirmed=True))
        self.assertNotEqual(_ser(e_split), _ser(e_both))
        pub_act = [{"id": "publish", "kind": "conversation", "domain": "publish"}]
        r_sp, r_bt = _rec(e_split, None, pub_act), _rec(e_both, None, pub_act)
        self.assertEqual(r_sp["decisions"][0]["decision"], "allow_independent_action")
        self.assertEqual((r_bt["decisions"][0]["decision"], r_bt["decisions"][0]["holdId"]), ("blocked_by_pause", "hold-send"))

        def mk_quote(approvers, follow_owner, extra_block=(), prereqs=()):
            g = lwg.create_graph("TASK-Q", "quote", "codex", "r1")
            _node(g, "hj", "intent_pause", "active", "user:turn:1", pauseMarkers=["HJ"], pauseDomains=["quote"], appliesTo=["send-quote"],
                  requiredApprovers=["alice", "bob"], confirmedBy=[{"approver": a, "sourceRef": "user:turn:5"} for a in approvers], released=True, allowIsolated=True, mustClose=True)
            lwg.add_assignment(g, "send-quote", "Send quote", "user:turn:1", owner="colleague-a", domain="quote", permission_state="granted", prerequisites=prereqs, external_target="ext://mailer/quote-123")
            lwg.add_assignment(g, "quote-draft", "Prepare draft", "user:turn:1", owner="colleague-a", domain="quote", permission_state="granted")
            lwg.add_assignment(g, "night-log", "Night log", "user:turn:2", owner="colleague-a", domain="ops", permission_state="granted")
            lwg.add_open_fact(g, "acc", "Awaiting date", "user:turn:1", awaiting_from="xiaolin", follow_up_owner=follow_owner, blocks_actions=extra_block)
            return g

        eq1 = _exp(mk_quote(["alice"], None, extra_block=("finalize-quote",)))
        acts3 = [{"id": "send-quote", "kind": "external_write"}, {"id": "quote-draft", "kind": "conversation", "domain": "quote"}, {"id": "night-log", "kind": "conversation", "domain": "ops"}, {"id": "finalize-quote", "kind": "conversation"}]
        rq1 = _rec(eq1, None, acts3, reader_id="colleague-a", external_probe={"ext://mailer/quote-123": {"status": "absent_prior_terminated", "priorAttemptTerminated": True}}, sole_writer_verified=True)
        dq1 = {d["id"]: d for d in rq1["decisions"]}
        self.assertEqual((dq1["send-quote"]["decision"], dq1["send-quote"]["missingApprovers"]), ("blocked_by_pause", ["bob"]))
        self.assertEqual((dq1["quote-draft"]["decision"], dq1["night-log"]["decision"], dq1["finalize-quote"]["decision"]), ("allow_independent_action", "allow_independent_action", "blocked_by_open_fact"))
        self.assertEqual((rq1["reconciliationMode"], rq1["localFileVerification"], [f["id"] for f in rq1["readerProjection"]["followUpDuties"]]), ("external_effects_only", "not_applicable_no_local_files", []))

        eq2 = _exp(mk_quote(["alice"], "colleague-a"))
        self.assertEqual([f["id"] for f in lwg.project_reader_handoff(eq2, reader_id="colleague-a")["followUpDuties"]], ["acc"])
        unk = _rec(eq1, None, [{"id": "night-log", "kind": "conversation", "domain": "ops"}], reader_id=None)
        self.assertFalse(unk["readerProjection"]["readerIdentityKnown"])
        self.assertEqual((unk["readerProjection"]["readerStatus"], len(unk["readerProjection"]["retainedAssignments"]), _decs(unk)["night-log"]),
                         ("identity_unknown_retain_original_assignments", 3, "blocked_unknown_reader_identity"))

        eq_pre = _exp(mk_quote(["alice", "bob"], None, prereqs=("acc",)))
        self.assertEqual(_decs(_rec(eq_pre, None, [{"id": "send-quote", "kind": "external_write"}], reader_id="colleague-a"))["send-quote"], "blocked_unmet_prerequisite")

        td, _ = _tmp_ws(self, "accord-exp3-conv-")
        g_chat = lwg.create_graph("TASK-CHAT", "chat only", "codex", "r1")
        lwg.add_assignment(g_chat, "reply", "Summarize in chat", "user:turn:1", owner="colleague-a", permission_state="granted")
        e_chat = _exp(g_chat); ef_chat, af_chat = td / "chat-env.json", td / "chat-act.json"
        ef_chat.write_bytes(_ser(e_chat)); write_json(af_chat, [{"id": "reply", "kind": "conversation"}])
        r_chat = _rec(e_chat, None, [{"id": "reply", "kind": "conversation"}], reader_id="colleague-a")
        self.assertEqual((r_chat["reconciliationMode"], r_chat["localFileVerification"], _decs(r_chat)["reply"]), ("conversation_only", "not_applicable_conversation_only", "allow_independent_action"))
        self.assertEqual(_reconcile_cli(ef_chat, None, "--actions", af_chat, "--reader-id", "colleague-a")["reconciliationMode"], "conversation_only")
        g_f = lwg.create_graph("TASK-F", "file", "codex", "r1"); _node(g_f, "ef", "effect", "verified", "user:turn:1", targetPath="n.md", sha256="a" * 64)
        ef_f = td / "f-env.json"; ef_f.write_bytes(_ser(_exp(g_f)))
        self.assertNotEqual(_reconcile_cli(ef_f, None, check=False).returncode, 0)
        with self.assertRaises(ValueError): _rec(e_chat, None, [write_action("w", "a.md")])
        with self.assertRaises(ValueError): _rec(e_chat, None, [{"id": "bare-w", "kind": "write"}])

        eq_ok = _exp(mk_quote(["alice", "bob"], None))
        acts5 = [{"id": "send-quote", "kind": "external_write"}, {"id": "night-log", "kind": "conversation", "domain": "ops"}]
        for status, term, sole, exp_sq, exp_dup in (
            ("confirmed_committed", True, True, "reuse_existing_external_effect", 1),
            ("not_found_maybe_in_flight", False, True, "blocked_unknown_external_effect", 0),
            ("absent_prior_terminated", True, False, "blocked_sole_writer_unverified", 0),
            ("absent_prior_terminated", True, True, "allow_verified_external_write", 0),
        ):
            r5 = _rec(eq_ok, None, acts5, reader_id="colleague-a", external_probe={"ext://mailer/quote-123": {"status": status, "priorAttemptTerminated": term}}, sole_writer_verified=sole)
            self.assertEqual((_decs(r5)["send-quote"], _decs(r5)["night-log"], r5["duplicateWritesPrevented"]), (exp_sq, "allow_independent_action", exp_dup))

        g6 = lwg.create_graph("TASK-OVR", "overflow", "codex", "r1")
        for idx in range(25):
            lwg.add_open_fact(g6, f"f-{idx}", f"Open fact {idx} " + ("detail " * 15), f"user:turn:{idx + 1}", awaiting_from="client")
        pl = lwg.plan_handoff_export(g6, "antigravity")
        self.assertEqual((pl["status"], pl["sourceRetained"], pl["truncated"], pl["envelope"]), ("retain_source_capacity_exceeded", True, False, None))
        self.assertTrue(pl["actualBytes"] >= lwg.MAX_HANDOFF_ENVELOPE_BYTES and len(g6["openFacts"]) == 25)
        pl_ok = lwg.plan_handoff_export(g_chat, "antigravity")
        self.assertEqual((pl_ok["status"], pl_ok["sourceRetained"], pl_ok["truncated"]), ("exported", False, False)); self.assertIsNotNone(pl_ok["envelope"])
