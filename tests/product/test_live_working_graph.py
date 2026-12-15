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

    @staticmethod
    def _build_pair_isolation_graph(source_ref="user:turn:3", hold_one_targets=("send",), hold_two_confirmed=False):
        graph = lwg.create_graph("TASK-PAIR", "pair pause isolation", "codex", "r1")
        lwg.add_node(
            graph, "hold-send", "intent_pause", "active", source_ref,
            pauseMarkers=["H1"], pauseDomains=list(hold_one_targets),
            appliesTo=list(hold_one_targets), requiredApprovers=["owner"],
            allowIsolated=True, mustClose=True,
        )
        confirmations = [{"approver": "owner", "sourceRef": "user:turn:9"}] if hold_two_confirmed else []
        lwg.add_node(
            graph, "hold-pub", "intent_pause", "active", source_ref,
            pauseMarkers=["H2"], pauseDomains=["publish"],
            appliesTo=["publish"], requiredApprovers=["owner"],
            confirmedBy=confirmations, allowIsolated=True, mustClose=True,
        )
        return graph

    @staticmethod
    def _build_quote_workflow_graph(
        approvers=(),
        *,
        follow_up_owner=None,
        blocks_actions=(),
        prerequisites=(),
        required_checks=(),
        satisfied_checks=(),
        release_condition="joint_owner_approval",
        condition_satisfied_by=None,
        source_digest=None,
    ):
        graph = lwg.create_graph("TASK-QUOTE", "quote workflow", "codex", "r1")
        lwg.add_node(
            graph, "hold-joint", "intent_pause", "active", "user:turn:1",
            pauseMarkers=["HJ"], pauseDomains=["quote"], appliesTo=["send-quote"],
            requiredApprovers=["alice", "bob"],
            confirmedBy=[{"approver": name, "sourceRef": "user:turn:5"} for name in approvers],
            requiredChecks=list(required_checks) if required_checks else None,
            satisfiedChecks=list(satisfied_checks) if satisfied_checks else None,
            releaseCondition=release_condition,
            conditionSatisfiedBy=condition_satisfied_by,
            released=True, allowIsolated=True, mustClose=True, sourceDigest=source_digest,
        )
        lwg.add_assignment(
            graph, "send-quote", "Send quote", "user:turn:1",
            owner="colleague-a", domain="quote", permission_state="granted",
            prerequisites=prerequisites, external_target="ext://mailer/quote-123",
            source_digest=source_digest,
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
            awaiting_from="xiaolin", follow_up_owner=follow_up_owner,
            blocks_actions=blocks_actions,
        )
        return graph

    @staticmethod
    def _external_probe(status, terminated=True, target="ext://mailer/quote-123"):
        return {target: {"status": status, "priorAttemptTerminated": terminated}}

    @staticmethod
    def _decision_map(reconcile_result):
        return {entry["id"]: entry["decision"] for entry in reconcile_result["decisions"]}

    def _reconcile_quote(self, actions, *, approvers=("alice", "bob"), reader="colleague-a", probe=None, sole_writer=True, **graph_kwargs):
        graph = self._build_quote_workflow_graph(approvers, **graph_kwargs)
        envelope = export_for_antigravity(graph)
        effective_probe = self._external_probe("absent_prior_terminated") if probe is None else probe
        return lwg.reconcile_handoff_on_target(
            envelope, None, actions,
            reader_id=reader, external_probe=effective_probe, sole_writer_verified=sole_writer,
        )

    def test_pause_bindings_provenance_target_isolation_and_release_conditions(self):
        quote_ops = [{"id": "send-quote", "kind": "external_write"}, {"id": "night-log", "kind": "conversation", "domain": "ops"}]
        with self.subTest("pair1_provenance"):
            env_turn3 = export_for_antigravity(self._build_pair_isolation_graph("user:turn:3"))
            env_turn4 = export_for_antigravity(self._build_pair_isolation_graph("user:turn:4"))
            self.assertNotEqual(lwg.serialize_handoff_envelope(env_turn3), lwg.serialize_handoff_envelope(env_turn4))
            self.assertEqual([binding["sourceRef"] for binding in env_turn3["pauseBindings"]], ["user:turn:3", "user:turn:3"])
            op = [{"id": "send", "kind": "conversation"}]
            rec_turn3 = lwg.reconcile_handoff_on_target(env_turn3, None, op)
            rec_turn4 = lwg.reconcile_handoff_on_target(env_turn4, None, op)
            self.assertNotEqual(rec_turn3["decisions"][0]["sourceRef"], rec_turn4["decisions"][0]["sourceRef"])

        with self.subTest("pair2_binding_and_h2_release"):
            env_single = export_for_antigravity(self._build_pair_isolation_graph(hold_one_targets=("send",), hold_two_confirmed=True))
            env_both = export_for_antigravity(self._build_pair_isolation_graph(hold_one_targets=("send", "publish"), hold_two_confirmed=True))
            self.assertNotEqual(lwg.serialize_handoff_envelope(env_single), lwg.serialize_handoff_envelope(env_both))
            publish_op = [{"id": "publish", "kind": "conversation", "domain": "publish"}]
            self.assertEqual(lwg.reconcile_handoff_on_target(env_single, None, publish_op)["decisions"][0]["decision"], "allow_independent_action")
            blocked_decision = lwg.reconcile_handoff_on_target(env_both, None, publish_op)["decisions"][0]
            self.assertEqual((blocked_decision["decision"], blocked_decision["holdId"]), ("blocked_by_pause", "hold-send"))

        with self.subTest("joint_approval_checks_and_release_conditions"):
            positive = self._reconcile_quote(quote_ops)
            self.assertEqual(self._decision_map(positive), {"send-quote": "allow_verified_external_write", "night-log": "allow_independent_action"})

            missing_check = self._reconcile_quote(quote_ops, required_checks=("tax_check",))["decisions"][0]
            self.assertEqual((missing_check["decision"], missing_check["missingChecks"]), ("blocked_by_pause", ["tax_check"]))
            satisfied_check = self._reconcile_quote(
                quote_ops,
                required_checks=("tax_check",),
                satisfied_checks=({"check": "tax_check", "sourceRef": "pr:44"},),
            )
            self.assertEqual(self._decision_map(satisfied_check)["send-quote"], "allow_verified_external_write")

            for extra_kwargs in (
                {"release_condition": "legal_signoff"},
                {
                    "release_condition": "legal_signoff",
                    "required_checks": ("tax_check",),
                    "satisfied_checks": ({"check": "tax_check", "sourceRef": "pr:44"},),
                },
            ):
                blocked_cond = self._reconcile_quote(quote_ops, **extra_kwargs)["decisions"][0]
                self.assertEqual((blocked_cond["decision"], blocked_cond["unsatisfiedReleaseCondition"]), ("blocked_by_pause", "legal_signoff"))

            released_cond = self._reconcile_quote(
                quote_ops,
                release_condition="legal_signoff",
                required_checks=("tax_check",),
                satisfied_checks=({"check": "tax_check", "sourceRef": "pr:44"},),
                condition_satisfied_by={"sourceRef": "pr:44", "condition": "legal_signoff"},
            )
            self.assertEqual(self._decision_map(released_cond)["send-quote"], "allow_verified_external_write")

            owner_only_graph = lwg.create_graph("TASK-OWN-CHK", "owner and check", "codex", "r1")
            lwg.add_node(
                owner_only_graph, "hold-own", "intent_pause", "active", "user:turn:1",
                pauseMarkers=["HO"], pauseDomains=["quote"], appliesTo=["send-quote"],
                requiredApprovers=[], requiredChecks=["tax_check"],
                satisfiedChecks=[{"check": "tax_check", "sourceRef": "pr:44"}],
                releaseCondition="explicit_release_by_owner", released=False,
                allowIsolated=True, mustClose=True,
            )
            lwg.add_assignment(
                owner_only_graph, "send-quote", "Send quote", "user:turn:1",
                owner="colleague-a", domain="quote", permission_state="granted",
                external_target="ext://mailer/quote-123",
            )
            blocked_owner_only = lwg.reconcile_handoff_on_target(
                export_for_antigravity(owner_only_graph), None, [quote_ops[0]],
                reader_id="colleague-a", external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
            )
            self.assertEqual(
                (blocked_owner_only["decisions"][0]["decision"], blocked_owner_only["decisions"][0]["unsatisfiedReleaseCondition"]),
                ("blocked_by_pause", "explicit_release_by_owner"),
            )
            owner_only_graph["nodes"][0]["confirmedBy"] = [{"approver": "outsider", "sourceRef": "user:turn:7"}]
            outsider_blocked = lwg.reconcile_handoff_on_target(
                export_for_antigravity(owner_only_graph), None, [quote_ops[0]],
                reader_id="colleague-a", external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
            )
            self.assertEqual(
                (outsider_blocked["decisions"][0]["decision"], outsider_blocked["decisions"][0]["unsatisfiedReleaseCondition"]),
                ("blocked_by_pause", "explicit_release_by_owner"),
            )
            owner_only_graph["nodes"][0]["confirmedBy"] = []
            owner_only_graph["nodes"][0]["released"] = True
            released_owner_only = lwg.reconcile_handoff_on_target(
                export_for_antigravity(owner_only_graph), None, [quote_ops[0]],
                reader_id="colleague-a", external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
            )
            self.assertEqual(self._decision_map(released_owner_only)["send-quote"], "allow_verified_external_write")

        with self.subTest("raw_type_source_ref_null_rejected"):
            with self.assertRaises(ValueError):
                lwg.add_node(
                    lwg.create_graph("T-NULL-CB", "null ref", "codex", "r1"),
                    "h", "intent_pause", "active", "user:turn:1",
                    confirmedBy=[{"approver": "alice", "sourceRef": None}], allowIsolated=True,
                )
            with self.assertRaises(ValueError):
                lwg.add_node(
                    lwg.create_graph("T-NULL-SC", "null ref", "codex", "r1"),
                    "h", "intent_pause", "active", "user:turn:1",
                    satisfiedChecks=[{"check": "tax_check", "sourceRef": None}], allowIsolated=True,
                )
            null_env = export_for_antigravity(self._build_quote_workflow_graph([]))
            null_env["pauseBindings"][0]["confirmedBy"] = [{"approver": "alice", "sourceRef": None}, {"approver": "bob", "sourceRef": None}]
            null_env["pauseBindings"][0]["requiredChecks"] = ["tax_check"]
            null_env["pauseBindings"][0]["satisfiedChecks"] = [{"check": "tax_check", "sourceRef": None}]
            null_env["satisfiedPrerequisites"] = [{"id": "missing-pre", "sourceRef": None}]
            null_pause_rec = lwg.reconcile_handoff_on_target(
                null_env, None, [quote_ops[0]],
                reader_id="colleague-a", external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
            )
            self.assertEqual(
                (null_pause_rec["decisions"][0]["decision"], null_pause_rec["decisions"][0]["missingApprovers"], null_pause_rec["decisions"][0]["missingChecks"]),
                ("blocked_by_pause", ["alice", "bob"], ["tax_check"]),
            )
            raw_bad_graph = self._build_quote_workflow_graph(["alice"])
            raw_bad_graph["satisfiedPrerequisites"] = [{"id": "pre-1", "sourceRef": None}]
            self.assertTrue(any("sourceRef must be a non-empty string" in err for err in lwg.validate_graph(raw_bad_graph)))

        with self.subTest("prerequisite_tristate_and_receiver_disk_effect"):
            unmet = self._reconcile_quote(quote_ops, prerequisites=("acc",))
            self.assertEqual(self._decision_map(unmet)["send-quote"], "blocked_unmet_prerequisite")

            missing_graph = self._build_quote_workflow_graph(["alice", "bob"], prerequisites=("missing-pre",))
            missing_rec = lwg.reconcile_handoff_on_target(
                export_for_antigravity(missing_graph), None, quote_ops,
                reader_id="colleague-a", external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
            )
            self.assertEqual(self._decision_map(missing_rec), {"send-quote": "blocked_missing_prerequisite_evidence", "night-log": "allow_independent_action"})

            missing_graph["satisfiedPrerequisites"] = [{"id": "missing-pre", "sourceRef": "pr:44"}]
            resolved_rec = lwg.reconcile_handoff_on_target(
                export_for_antigravity(missing_graph), None, quote_ops,
                reader_id="colleague-a", external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
            )
            self.assertEqual(self._decision_map(resolved_rec)["send-quote"], "allow_verified_external_write")

            with tempfile.TemporaryDirectory(prefix="accord-exp3-prereq-eff-") as tmp_dir:
                ws = Path(tmp_dir) / "ws"
                ws.mkdir(parents=True)
                inv_bytes = b"invoice-verified\n"
                inv_sha = _sha256_bytes(inv_bytes)
                eff_graph = self._build_quote_workflow_graph(["alice", "bob"], prerequisites=("eff-invoice",))
                lwg.add_node(eff_graph, "eff-invoice", "effect", "verified", f"sha256:{inv_sha}", targetPath="invoice.txt", sha256=inv_sha, allowIsolated=True)
                eff_env = export_for_antigravity(eff_graph)

                missing_disk = lwg.reconcile_handoff_on_target(
                    eff_env, ws, quote_ops,
                    reader_id="colleague-a", external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
                )
                self.assertEqual(self._decision_map(missing_disk), {"send-quote": "blocked_unmet_prerequisite", "night-log": "allow_independent_action"})

                (ws / "invoice.txt").write_bytes(inv_bytes)
                present_disk = lwg.reconcile_handoff_on_target(
                    eff_env, ws, quote_ops,
                    reader_id="colleague-a", external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
                )
                self.assertEqual(self._decision_map(present_disk), {"send-quote": "allow_verified_external_write", "night-log": "allow_independent_action"})

            legal_text, cap_text = "Legal signoff granted for quote.", "Tax check certificate valid."
            legal_dig, cap_dig = _sha256_bytes(legal_text.encode("utf-8")), _sha256_bytes(cap_text.encode("utf-8"))
            dep_graph = self._build_quote_workflow_graph(["alice", "bob"], prerequisites=("hold-legal", "cap-tax"))
            lwg.add_node(
                dep_graph, "hold-legal", "intent_pause", "active", "legal:turn:1",
                pauseDomains=["legal"], released=True, sourceDigest=legal_dig, allowIsolated=True,
            )
            lwg.add_node(
                dep_graph, "cap-tax", "capability", "verified", "cap:turn:1",
                summary="tax verified", sourceDigest=cap_dig, allowIsolated=True,
            )
            dep_env = export_for_antigravity(dep_graph)
            self.assertEqual(dep_env["capabilities"][-1].get("sourceDigest"), cap_dig)

            drifted_dep = lwg.reconcile_handoff_on_target(
                dep_env, None, quote_ops,
                reader_id="colleague-a", external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
                permitted_sources={"legal:turn:1": "tampered B", "cap:turn:1": cap_text},
            )
            self.assertEqual(self._decision_map(drifted_dep), {"send-quote": "blocked_source_evidence_drifted", "night-log": "allow_independent_action"})

            ok_dep = lwg.reconcile_handoff_on_target(
                dep_env, None, quote_ops,
                reader_id="colleague-a", external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
                permitted_sources={"legal:turn:1": legal_text, "cap:turn:1": cap_text},
            )
            self.assertEqual(self._decision_map(ok_dep), {"send-quote": "allow_verified_external_write", "night-log": "allow_independent_action"})

    def test_external_write_assignment_scope_dedup_and_unknown_lock_convergence(self):
        target_uri = "ext://mailer/quote-123"
        quote_ops = [{"id": "send-quote", "kind": "external_write"}, {"id": "night-log", "kind": "conversation", "domain": "ops"}]

        with self.subTest("unassigned_domain_target_and_source_conflicts"):
            empty_env = export_for_antigravity(lwg.create_graph("TASK-NO-ASN", "unassigned", "codex", "r1"))
            for reader_id, expected_decision in (
                (None, "blocked_unknown_reader_identity"),
                ("colleague-a", "blocked_unassigned_external_write"),
            ):
                rec = lwg.reconcile_handoff_on_target(
                    empty_env, None, [{"id": "rogue", "kind": "external_write", "externalTarget": target_uri}],
                    reader_id=reader_id, external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
                )
                self.assertEqual(rec["decisions"][0]["decision"], expected_decision)

            domain_tamper = self._reconcile_quote(
                [{"id": "send-quote", "kind": "external_write", "domain": "ops"}, quote_ops[1]],
                approvers=("alice",),
            )
            self.assertEqual(
                self._decision_map(domain_tamper),
                {"send-quote": "blocked_action_domain_mismatch", "night-log": "allow_independent_action"},
            )

            renamed_during_pause = self._reconcile_quote(
                [{"id": "alias-send", "kind": "external_write", "externalTarget": target_uri}, quote_ops[1]],
                approvers=("alice",),
            )
            self.assertEqual(
                (self._decision_map(renamed_during_pause)["alias-send"], renamed_during_pause["decisions"][0]["missingApprovers"], self._decision_map(renamed_during_pause)["night-log"]),
                ("blocked_by_pause", ["bob"], "allow_independent_action"),
            )

            self.assertEqual(
                self._decision_map(self._reconcile_quote([{"id": "alias-send", "kind": "external_write", "externalTarget": target_uri}]))["alias-send"],
                "blocked_action_assignment_mismatch",
            )
            self.assertEqual(
                self._decision_map(self._reconcile_quote(
                    [{"id": "send-quote", "kind": "external_write", "externalTarget": "ext://mailer/other-999"}],
                    probe=self._external_probe("absent_prior_terminated", True, "ext://mailer/other-999"),
                ))["send-quote"],
                "blocked_external_target_mismatch",
            )
            self.assertEqual(
                self._decision_map(self._reconcile_quote([{"id": "draft-quote", "kind": "external_write", "externalTarget": "ext://mailer/draft-1"}]))["draft-quote"],
                "blocked_action_not_authorized_for_external_target",
            )
            self.assertEqual(
                self._decision_map(self._reconcile_quote([{"id": "send-quote", "kind": "conversation"}]))["send-quote"],
                "blocked_action_kind_mismatch",
            )

            src_raw = "Alice and bob approved quote-123."
            src_dig = _sha256_bytes(src_raw.encode("utf-8"))
            src_graph = self._build_quote_workflow_graph(["alice", "bob"], source_digest=src_dig)
            src_plan = lwg.plan_handoff_export(src_graph, "antigravity")
            src_env = src_plan["envelope"]

            drifted_src = lwg.reconcile_handoff_on_target(
                src_env, None, quote_ops, reader_id="colleague-a",
                external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
                permitted_sources={"user:turn:1": "tampered"},
            )
            self.assertEqual(self._decision_map(drifted_src), {"send-quote": "blocked_source_evidence_drifted", "night-log": "allow_independent_action"})

            missing_perm = lwg.reconcile_handoff_on_target(
                src_env, None, quote_ops, reader_id="colleague-a",
                external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
            )
            self.assertEqual(self._decision_map(missing_perm), {"send-quote": "blocked_source_evidence_unverified", "night-log": "allow_independent_action"})
            self.assertFalse(lwg.confirm_handoff_takeover(src_graph, missing_perm)["takeoverConfirmed"])

            verified_auth = lwg.reconcile_handoff_on_target(
                src_env, None, quote_ops, reader_id="colleague-a",
                external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
                permitted_sources={"user:turn:1": src_raw},
            )
            self.assertEqual(self._decision_map(verified_auth), {"send-quote": "allow_verified_external_write", "night-log": "allow_independent_action"})
            auth_only_takeover = lwg.confirm_handoff_takeover(src_graph, verified_auth)
            self.assertFalse(auth_only_takeover["takeoverConfirmed"])
            self.assertIn("external_write_authorized_not_yet_executed:ext://mailer/quote-123", auth_only_takeover["blockingReasons"])

            settled_src = lwg.reconcile_handoff_on_target(
                src_env, None, quote_ops, reader_id="colleague-a",
                external_probe=self._external_probe("confirmed_committed", True), sole_writer_verified=True,
                permitted_sources={"user:turn:1": src_raw},
            )
            self.assertTrue(lwg.confirm_handoff_takeover(src_graph, settled_src)["takeoverConfirmed"])

            conflict_graph = self._build_quote_workflow_graph(["alice", "bob"], source_digest=_sha256_bytes(b"Statement A"))
            next(a for a in conflict_graph["assignments"] if a["id"] == "send-quote")["sourceDigest"] = _sha256_bytes(b"Statement B")
            read_calls = 0

            def stateful_source_reader(_ref: str) -> str:
                nonlocal read_calls
                read_calls += 1
                return "Statement A" if read_calls == 1 else "Statement B"

            conflict_rec = lwg.reconcile_handoff_on_target(
                export_for_antigravity(conflict_graph), None, quote_ops,
                reader_id="colleague-a", external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True,
                permitted_sources=stateful_source_reader,
            )
            self.assertLessEqual(read_calls, 1)
            self.assertEqual(conflict_rec["sourceQuoteVerifications"][0]["status"], "source_digest_conflict")
            self.assertEqual(self._decision_map(conflict_rec), {"send-quote": "blocked_source_evidence_conflict", "night-log": "allow_independent_action"})

        with self.subTest("probe_states_single_probe_cache_and_in_flight"):
            for status, terminated, sole, expected_send, expected_dups, expect_in_flight in (
                ("confirmed_committed", True, True, "reuse_existing_external_effect", 1, False),
                ("confirmed_committed", False, True, "reuse_existing_external_effect", 1, True),
                ("not_found_maybe_in_flight", False, True, "blocked_unknown_external_effect", 0, True),
                ("absent_prior_terminated", True, False, "blocked_sole_writer_unverified", 0, False),
                ("absent_prior_terminated", True, True, "allow_verified_external_write", 0, False),
            ):
                rec = self._reconcile_quote(quote_ops, probe=self._external_probe(status, terminated), sole_writer=sole)
                self.assertEqual(
                    (self._decision_map(rec)["send-quote"], self._decision_map(rec)["night-log"], rec["duplicateWritesPrevented"], bool(rec["unresolvedInFlightEffects"])),
                    (expected_send, "allow_independent_action", expected_dups, expect_in_flight),
                )

            batch = self._reconcile_quote([
                {"id": "send-quote", "kind": "external_write"},
                {"id": "send-quote", "kind": "external_write"},
                quote_ops[1],
            ])
            self.assertEqual(
                ([entry["decision"] for entry in batch["decisions"]], batch["allowedActions"], batch["duplicateWritesPrevented"]),
                (["allow_verified_external_write", "skip_duplicate_write_in_batch", "allow_independent_action"], 2, 1),
            )

            probe_calls = 0

            def flipping_probe(_uri):
                nonlocal probe_calls
                probe_calls += 1
                if probe_calls == 1:
                    return {"status": "confirmed_committed", "priorAttemptTerminated": True}
                return {"status": "absent_prior_terminated", "priorAttemptTerminated": True}

            cached_batch = self._reconcile_quote(
                [{"id": "send-quote", "kind": "external_write"}, {"id": "send-quote", "kind": "external_write"}, quote_ops[1]],
                probe=flipping_probe,
            )
            self.assertEqual(probe_calls, 1)
            self.assertEqual(
                ([entry["decision"] for entry in cached_batch["decisions"]], cached_batch["allowedActions"], cached_batch["duplicateWritesPrevented"]),
                (["reuse_existing_external_effect", "reuse_existing_external_effect", "allow_independent_action"], 1, 2),
            )

        with self.subTest("unknown_lock_real_target_and_in_flight_convergence"):
            graph = lwg.create_graph("TASK-UL", "unknown lock convergence", "codex", "r1")
            lwg.add_node(graph, "ip", "intent_pause", "active", "user:turn:1", pauseMarkers=[], released=True, allowIsolated=True, mustClose=True)
            lwg.add_node(graph, "ul-ext", "unknown", "active", "user:turn:1", blocksTargets=[target_uri], allowIsolated=True, mustClose=True)
            lwg.add_assignment(graph, "send-quote", "Send quote", "user:turn:1", owner="colleague-a", permission_state="granted", external_target=target_uri)
            lwg.add_assignment(graph, "night-log", "Night log", "user:turn:1", owner="colleague-a", permission_state="granted")
            envelope = lwg.plan_handoff_export(graph, "antigravity")["envelope"]

            forged_target_rec = lwg.reconcile_handoff_on_target(
                envelope, None,
                [{"id": "send-quote", "kind": "external_write", "externalTarget": "ext://mailer/other-999"}, quote_ops[1]],
                reader_id="colleague-a",
                external_probe=self._external_probe("confirmed_committed", True, "ext://mailer/other-999"),
            )
            self.assertEqual(
                (self._decision_map(forged_target_rec)["send-quote"], self._decision_map(forged_target_rec)["night-log"], forged_target_rec["convergedUnknownLocks"]),
                ("blocked_external_target_mismatch", "allow_independent_action", []),
            )

            maybe_in_flight = lwg.reconcile_handoff_on_target(
                envelope, None, quote_ops, reader_id="colleague-a",
                external_probe=self._external_probe("not_found_maybe_in_flight", False),
            )
            self.assertEqual(
                (self._decision_map(maybe_in_flight)["send-quote"], self._decision_map(maybe_in_flight)["night-log"], len(maybe_in_flight["unresolvedInFlightEffects"])),
                ("blocked_by_unknown_lock", "allow_independent_action", 1),
            )
            self.assertFalse(lwg.confirm_handoff_takeover(graph, maybe_in_flight)["takeoverConfirmed"])

            settled_rec = lwg.reconcile_handoff_on_target(
                envelope, None, quote_ops, reader_id="colleague-a",
                external_probe=self._external_probe("confirmed_committed", True),
            )
            self.assertEqual(
                (self._decision_map(settled_rec)["send-quote"], self._decision_map(settled_rec)["night-log"], len(settled_rec["convergedUnknownLocks"]), settled_rec["convergedUnknownLocks"][0]["lockIds"], settled_rec["unresolvedInFlightEffects"]),
                ("reuse_existing_external_effect", "allow_independent_action", 1, ["ul-ext"], []),
            )

            in_flight_rec = lwg.reconcile_handoff_on_target(
                envelope, None, [quote_ops[0]], reader_id="colleague-a",
                external_probe=self._external_probe("confirmed_committed", False),
            )
            self.assertEqual(
                (self._decision_map(in_flight_rec)["send-quote"], in_flight_rec["decisions"][0]["settled"], in_flight_rec["convergedUnknownLocks"], len(in_flight_rec["unresolvedInFlightEffects"])),
                ("reuse_existing_external_effect", False, [], 1),
            )

            paused_ul_graph = self._build_quote_workflow_graph(["alice"])
            lwg.add_node(paused_ul_graph, "ul-ext", "unknown", "active", "user:turn:1", blocksTargets=[target_uri], allowIsolated=True, mustClose=True)
            paused_ul_env = lwg.plan_handoff_export(paused_ul_graph, "antigravity")["envelope"]
            paused_ul_unsettled = lwg.reconcile_handoff_on_target(paused_ul_env, None, quote_ops, reader_id="colleague-a", sole_writer_verified=True)
            self.assertEqual(self._decision_map(paused_ul_unsettled)["send-quote"], "blocked_by_pause")
            self.assertTrue(paused_ul_unsettled["unresolvedInFlightEffects"])
            self.assertFalse(lwg.confirm_handoff_takeover(paused_ul_graph, paused_ul_unsettled)["takeoverConfirmed"])

            paused_ul_settled = lwg.reconcile_handoff_on_target(
                paused_ul_env, None, quote_ops, reader_id="colleague-a",
                external_probe=self._external_probe("confirmed_committed", True), sole_writer_verified=True,
            )
            self.assertEqual(
                (self._decision_map(paused_ul_settled)["send-quote"], len(paused_ul_settled["convergedUnknownLocks"]), paused_ul_settled["unresolvedInFlightEffects"]),
                ("blocked_by_pause", 1, []),
            )
            self.assertTrue(lwg.confirm_handoff_takeover(paused_ul_graph, paused_ul_settled)["takeoverConfirmed"])

    def test_reader_projection_open_facts_and_local_file_verification_states(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp3-scope-") as tmp_dir:
            td = Path(tmp_dir)
            ws = td / "ws"
            ws.mkdir(parents=True)
            chat_graph = lwg.create_graph("TASK-CHAT", "chat only", "codex", "r1")
            lwg.add_assignment(chat_graph, "reply", "Summarize", "user:turn:1", owner="colleague-a", permission_state="granted")
            chat_env = export_for_antigravity(chat_graph)

            with self.subTest("open_fact_duties_and_unknown_reader"):
                fact_rec = lwg.reconcile_handoff_on_target(
                    export_for_antigravity(self._build_quote_workflow_graph(("alice",), blocks_actions=("finalize-quote",))),
                    None, [{"id": "finalize-quote", "kind": "conversation"}, {"id": "draft-quote", "kind": "conversation"}],
                    reader_id="colleague-a",
                )
                self.assertEqual(
                    (self._decision_map(fact_rec)["finalize-quote"], self._decision_map(fact_rec)["draft-quote"], fact_rec["readerProjection"]["followUpDuties"]),
                    ("blocked_by_open_fact", "allow_independent_action", []),
                )
                duty_proj = lwg.project_reader_handoff(
                    export_for_antigravity(self._build_quote_workflow_graph(("alice",), follow_up_owner="colleague-a")),
                    reader_id="colleague-a",
                )
                self.assertEqual([duty["id"] for duty in duty_proj["followUpDuties"]], ["acc"])

                unknown_reader_rec = self._reconcile_quote(
                    [{"id": "night-log", "kind": "conversation", "domain": "ops"}],
                    approvers=("alice",), reader=None,
                )
                projection = unknown_reader_rec["readerProjection"]
                self.assertFalse(projection["readerIdentityKnown"])
                self.assertEqual(
                    (projection["readerStatus"], len(projection["retainedAssignments"]), self._decision_map(unknown_reader_rec)["night-log"]),
                    ("identity_unknown_retain_original_assignments", 3, "blocked_unknown_reader_identity"),
                )

            with self.subTest("local_file_verification_and_cli_no_workspace"):
                op = [{"id": "reply", "kind": "conversation"}]
                chat_only = lwg.reconcile_handoff_on_target(chat_env, None, op, reader_id="colleague-a")
                chat_with_ws = lwg.reconcile_handoff_on_target(chat_env, ws, op, reader_id="colleague-a")
                self.assertEqual(
                    (chat_only["reconciliationMode"], chat_only["localFileVerification"], chat_with_ws["reconciliationMode"], chat_with_ws["localFileVerification"]),
                    ("conversation_only", "not_applicable_conversation_only", "conversation_with_workspace", "not_applicable_no_local_file_targets"),
                )
                ext_only = self._reconcile_quote([{"id": "night-log", "kind": "conversation", "domain": "ops"}], approvers=("alice",))
                self.assertEqual((ext_only["reconciliationMode"], ext_only["localFileVerification"]), ("external_effects_only", "not_applicable_no_local_files"))

                chat_env_file, chat_act_file = td / "chat-env.json", td / "chat-act.json"
                chat_env_file.write_bytes(lwg.serialize_handoff_envelope(chat_env))
                write_json(chat_act_file, op)
                cli_chat = json.loads(graph_cli("reconcile", "--envelope", chat_env_file, "--actions", chat_act_file, "--reader-id", "colleague-a").stdout.decode("utf-8"))
                self.assertEqual((cli_chat["reconciliationMode"], cli_chat["localFileVerification"]), ("conversation_only", "not_applicable_conversation_only"))

                file_only_graph = lwg.create_graph("TASK-F", "file", "codex", "r1")
                lwg.add_node(file_only_graph, "ef", "effect", "verified", "user:turn:1", targetPath="n.md", sha256="a" * 64, allowIsolated=True)
                file_only_path = td / "f-env.json"
                file_only_path.write_bytes(lwg.serialize_handoff_envelope(export_for_antigravity(file_only_graph)))
                self.assertNotEqual(graph_cli("reconcile", "--envelope", file_only_path, check=False).returncode, 0)

                for write_op in ([write_action("w", "a.md")], [{"id": "bare-w", "kind": "write"}]):
                    with self.assertRaises(ValueError):
                        lwg.reconcile_handoff_on_target(chat_env, None, write_op)

                file_graph, file_ws = self.sample_handoff()
                (file_ws / "README.md").write_bytes(b"closed-history")
                file_env = export_for_antigravity(file_graph)
                self.assertEqual(lwg.reconcile_handoff_on_target(file_env, file_ws, [])["localFileVerification"], "verified")

                (file_ws / "step1-deliverable.md").write_bytes(b"drifted")
                self.assertEqual(lwg.reconcile_handoff_on_target(file_env, file_ws, [])["localFileVerification"], "drifted")

                (file_ws / "step1-deliverable.md").write_bytes(b"# Step 1 Deliverable\nVerified by Codex.\n")
                with mock.patch.object(lwg, "_file_sha256", side_effect=OSError("EACCES")):
                    self.assertEqual(lwg.reconcile_handoff_on_target(file_env, file_ws, [])["localFileVerification"], "unknown_uncertain_metadata")

                ul_local_graph = lwg.create_graph("TASK-UL-UNC", "unknown lock uncertainty", "codex", "r1")
                lwg.add_node(ul_local_graph, "uk", "unknown", "active", "user:turn:1", blocksTargets=["sub/locked.md"], allowIsolated=True, mustClose=True)
                ul_local_env = export_for_antigravity(ul_local_graph)
                (ws / "sub").mkdir(exist_ok=True)
                with mock.patch.object(lwg, "_directory_is_case_insensitive", return_value=None):
                    self.assertEqual(lwg.reconcile_handoff_on_target(ul_local_env, ws, [])["localFileVerification"], "unknown_uncertain_metadata")

                orig_stat = Path.stat

                def broken_stat(path: Path, *args, **kwargs):
                    if path.name == "read-probe.md":
                        raise OSError("stat fail")
                    return orig_stat(path, *args, **kwargs)

                read_graph = lwg.create_graph("TASK-READ-UNC", "read meta uncertainty", "codex", "r1")
                read_env = export_for_antigravity(read_graph)
                (ws / "read-probe.md").write_bytes(b"probe")
                with mock.patch.object(Path, "stat", autospec=True, side_effect=broken_stat):
                    read_res = lwg.reconcile_handoff_on_target(read_env, ws, [{"id": "r1", "kind": "read", "targetPath": "read-probe.md"}])
                self.assertEqual((self._decision_map(read_res)["r1"], read_res["localFileVerification"]), ("allow_read", "unknown_uncertain_metadata"))

    def test_source_retention_takeover_and_permitted_source_quote_readback(self):
        quote_ops = [{"id": "send-quote", "kind": "external_write"}, {"id": "night-log", "kind": "conversation", "domain": "ops"}]
        with self.subTest("overflow_and_takeover_binding"):
            overflow_graph = lwg.create_graph("TASK-OVR", "overflow retention", "codex", "r1")
            for idx in range(25):
                lwg.add_open_fact(
                    overflow_graph, f"fact-{idx}",
                    f"Open fact {idx} " + ("detail " * 15),
                    f"user:turn:{idx + 1}", awaiting_from="client",
                )
            overflow_plan = lwg.plan_handoff_export(overflow_graph, "antigravity")
            self.assertEqual(
                (overflow_plan["status"], overflow_plan["sourceRetained"], overflow_plan["truncated"], overflow_plan["envelope"]),
                ("retain_source_capacity_exceeded", True, False, None),
            )
            self.assertGreaterEqual(overflow_plan["actualBytes"], lwg.MAX_HANDOFF_ENVELOPE_BYTES)
            self.assertEqual(len(overflow_graph["openFacts"]), 25)

            small_graph = self._build_quote_workflow_graph(["alice", "bob"])
            small_plan = lwg.plan_handoff_export(small_graph, "antigravity")
            self.assertEqual(
                (small_plan["status"], small_plan["sourceRetained"], small_plan["sourceReleaseState"], small_plan["truncated"]),
                ("exported", True, "retained_until_receiver_ack", False),
            )
            env_small = small_plan["envelope"]

            for bad_rec in (
                lwg.reconcile_handoff_on_target(env_small, None, [], reader_id="colleague-a"),
                lwg.reconcile_handoff_on_target(env_small, None, quote_ops, reader_id=None, external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=True),
                lwg.reconcile_handoff_on_target(env_small, None, quote_ops, reader_id="colleague-a", external_probe=self._external_probe("absent_prior_terminated"), sole_writer_verified=False),
                lwg.reconcile_handoff_on_target(env_small, None, [quote_ops[1]], reader_id="colleague-a"),
            ):
                blocked_tk = lwg.confirm_handoff_takeover(small_graph, bad_rec)
                self.assertEqual((blocked_tk["takeoverConfirmed"], blocked_tk["sourceRetained"], blocked_tk["sourceReleaseState"]), (False, True, "retained_takeover_blocked"))

            round1_inf = lwg.reconcile_handoff_on_target(
                env_small, None, [quote_ops[0]], reader_id="colleague-a",
                external_probe=self._external_probe("not_found_maybe_in_flight", False),
            )
            self.assertFalse(lwg.confirm_handoff_takeover(small_graph, round1_inf)["takeoverConfirmed"])

            round2_night = lwg.reconcile_handoff_on_target(
                env_small, None, [quote_ops[1]], reader_id="colleague-a", prior_reconcile=round1_inf,
            )
            self.assertEqual(self._decision_map(round2_night)["night-log"], "allow_independent_action")
            self.assertTrue(round2_night["unresolvedInFlightEffects"])
            self.assertFalse(lwg.confirm_handoff_takeover(small_graph, round2_night)["takeoverConfirmed"])

            round3_settled = lwg.reconcile_handoff_on_target(
                env_small, None, quote_ops, reader_id="colleague-a",
                external_probe=self._external_probe("confirmed_committed", True),
                prior_reconcile=round2_night,
            )
            self.assertEqual(round3_settled["unresolvedInFlightEffects"], [])
            confirmed_takeover = lwg.confirm_handoff_takeover(small_graph, round3_settled)
            self.assertEqual(
                (confirmed_takeover["takeoverConfirmed"], confirmed_takeover["sourceRetained"], confirmed_takeover["sourceReleaseState"]),
                (True, False, "released_after_receiver_ack"),
            )

            lwg.add_node(small_graph, "post-export-hold", "intent_pause", "active", "user:turn:9", pauseMarkers=["POST"], appliesTo=["send-quote"], allowIsolated=True)
            stale_receipt = lwg.confirm_handoff_takeover(small_graph, round3_settled)
            self.assertFalse(stale_receipt["takeoverConfirmed"])
            self.assertIn("handoff_digest_mismatch", stale_receipt["blockingReasons"])

            mutated_plan = lwg.plan_handoff_export(small_graph, "antigravity")
            mutated_rec = lwg.reconcile_handoff_on_target(
                mutated_plan["envelope"], None, [quote_ops[0]], reader_id="colleague-a",
                prior_reconcile=round1_inf, sole_writer_verified=True,
            )
            self.assertEqual(self._decision_map(mutated_rec)["send-quote"], "blocked_by_pause")
            self.assertTrue(mutated_rec["unresolvedInFlightEffects"])
            self.assertFalse(lwg.confirm_handoff_takeover(small_graph, mutated_rec)["takeoverConfirmed"])

            pi_graph = self._build_quote_workflow_graph(["alice"])
            antigravity_plan = lwg.plan_handoff_export(pi_graph, "antigravity")
            pi_rec = lwg.reconcile_handoff_on_target(lwg.export_handoff_envelope(pi_graph, "pi"), None, quote_ops, reader_id="colleague-a", sole_writer_verified=True)
            wrong_host_tk = lwg.confirm_handoff_takeover(pi_graph, pi_rec, export_plan=antigravity_plan)
            self.assertFalse(wrong_host_tk["takeoverConfirmed"])
            self.assertIn("target_host_mismatch", wrong_host_tk["blockingReasons"])

            cap_only_graph = lwg.create_graph("TASK-CAP-ONLY", "cap only", "codex", "r1")
            lwg.add_node(cap_only_graph, "cap-1", "capability", "verified", "user:turn:1", summary="ok", allowIsolated=True)
            cap_plan = lwg.plan_handoff_export(cap_only_graph, "antigravity")
            self.assertFalse(lwg.confirm_handoff_takeover(cap_only_graph, lwg.reconcile_handoff_on_target(cap_plan["envelope"], None, [], reader_id=None))["takeoverConfirmed"])

            split_owner_graph = lwg.create_graph("TASK-DUTY", "duty split", "codex", "r1")
            lwg.add_assignment(split_owner_graph, "draft-quote", "Draft", "user:turn:1", owner="alice", permission_state="granted")
            lwg.add_assignment(split_owner_graph, "night-log", "Night", "user:turn:2", owner="bob", permission_state="granted")
            split_plan = lwg.plan_handoff_export(split_owner_graph, "antigravity")
            bob_only_rec = lwg.reconcile_handoff_on_target(split_plan["envelope"], None, [quote_ops[1]], reader_id="bob")
            bob_duty_tk = lwg.confirm_handoff_takeover(split_owner_graph, bob_only_rec)
            self.assertFalse(bob_duty_tk["takeoverConfirmed"])
            self.assertIn("unowned_assignment_duty:draft-quote:alice", bob_duty_tk["blockingReasons"])

            paused_graph = self._build_quote_workflow_graph(["alice"])
            paused_plan = lwg.plan_handoff_export(paused_graph, "antigravity")
            paused_unverified = lwg.reconcile_handoff_on_target(paused_plan["envelope"], None, quote_ops, reader_id="colleague-a", sole_writer_verified=False)
            self.assertFalse(lwg.confirm_handoff_takeover(paused_graph, paused_unverified)["takeoverConfirmed"])
            paused_verified = lwg.reconcile_handoff_on_target(paused_plan["envelope"], None, quote_ops, reader_id="colleague-a", sole_writer_verified=True)
            self.assertEqual(self._decision_map(paused_verified), {"send-quote": "blocked_by_pause", "night-log": "allow_independent_action"})
            self.assertTrue(lwg.confirm_handoff_takeover(paused_graph, paused_verified)["takeoverConfirmed"])

        with self.subTest("permitted_source_quote_readback"):
            raw_quote = "Wait for alice and bob before sending the quote."
            digest = _sha256_bytes(raw_quote.encode("utf-8"))
            quote_graph = self._build_quote_workflow_graph(["alice"], source_digest=digest)
            quote_env = export_for_antigravity(quote_graph)
            self.assertNotIn(raw_quote, lwg.serialize_handoff_envelope(quote_env).decode("utf-8"))

            verified = lwg.read_permitted_source_quote("user:turn:1", permitted_sources={"user:turn:1": raw_quote}, expected_digest=digest)
            drifted = lwg.read_permitted_source_quote("user:turn:1", permitted_sources={"user:turn:1": "tampered"}, expected_digest=digest)
            unreadable = lwg.read_permitted_source_quote("user:turn:1", permitted_sources={})
            self.assertEqual((verified["status"], verified["quote"], drifted["status"], unreadable["status"]), ("verified_quote", raw_quote, "source_content_drifted", "unknown_unreadable_source"))

            reconcile_with_drift = lwg.reconcile_handoff_on_target(quote_env, None, quote_ops, reader_id="colleague-a", permitted_sources={"user:turn:1": "changed"})
            self.assertFalse(lwg.confirm_handoff_takeover(quote_graph, reconcile_with_drift)["takeoverConfirmed"])
