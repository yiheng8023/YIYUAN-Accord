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

    _EXT_URI = "ext://mailer/quote-123"
    _SEND_OP = {"id": "send-quote", "kind": "external_write"}
    _NIGHT_OP = {"id": "night-log", "kind": "conversation", "domain": "ops"}

    def _quote_graph(self, approvers=("alice", "bob"), target=_EXT_URI, *, required=("alice", "bob"), locks=(), prereqs=(), sat_prereqs=None, src_digest=None, conf_digest=None, **hold_fields):
        graph = lwg.create_graph("T-Q", "quote", "codex", "r1")
        confs = [{"approver": who, "sourceRef": "user:turn:5", **({"sourceDigest": conf_digest} if conf_digest else {})} for who in approvers]
        lwg.add_node(graph, "hold-joint", "intent_pause", "active", "user:turn:1", pauseDomains=["quote"], appliesTo=["send-quote"], requiredApprovers=list(required), confirmedBy=confs, allowIsolated=True, mustClose=True, sourceDigest=src_digest, **hold_fields)
        lwg.add_assignment(graph, "send-quote", "Send", "user:turn:1", owner="reader", domain="quote", permission_state="granted", prerequisites=prereqs, external_target=target, source_digest=src_digest)
        lwg.add_assignment(graph, "night-log", "Night", "user:turn:2", owner="reader", domain="ops", permission_state="granted")
        if locks:
            lwg.add_node(graph, "lock-ext", "unknown", "active", "user:turn:1", blocksTargets=locks, allowIsolated=True, mustClose=True)
        if sat_prereqs:
            graph["satisfiedPrerequisites"] = sat_prereqs
        return graph

    def _reconcile(self, env, actions=None, *, ws=None, sole=True, probe=None, term=True, target=_EXT_URI, sources=None, prior=None):
        ext_probe = {target: {"status": probe, "priorAttemptTerminated": term}} if probe else None
        return lwg.reconcile_handoff_on_target(env, ws, [self._SEND_OP, self._NIGHT_OP] if actions is None else actions, reader_id="reader", sole_writer_verified=sole, external_probe=ext_probe, permitted_sources=sources, prior_reconcile=prior)

    def _takeover_ok(self, graph, res, **kw):
        return lwg.confirm_handoff_takeover(graph, res, **kw)["takeoverConfirmed"]

    def test_takeover_grounding_sole_writer_and_plan_binding(self):
        plan_env = lambda graph: lwg.plan_handoff_export(graph, "antigravity")["envelope"]
        pause_only = _pause_graph("T-P", pauseDomains=["quote"], appliesTo=["send-quote"], requiredApprovers=["bob"], allowIsolated=True)
        cap_only, fact_only = lwg.create_graph("T-C", "c", "codex", "r1"), lwg.create_graph("T-F", "f", "codex", "r1")
        lwg.add_node(cap_only, "cap", "capability", "verified", "user:turn:1", summary="ok", allowIsolated=True)
        lwg.add_open_fact(fact_only, "fact", "Wait", "user:turn:1")
        for graph_item in (pause_only, cap_only, fact_only):
            self.assertFalse(self._takeover_ok(graph_item, self._reconcile(plan_env(graph_item), [self._NIGHT_OP])))

        quote_wait = self._quote_graph(["alice"])
        plan_env(quote_wait)
        _, ws = _tmp_ws(self, "accord-r4-")
        (ws / "note.md").write_bytes(b"note\n")
        for graph_item, want in ((quote_wait, "blocked_action_domain_mismatch"), (pause_only, "allow_read")):
            res = self._reconcile(export_for_antigravity(graph_item), [{"id": "send-quote", "kind": "read", "domain": "ops", "targetPath": "note.md"}], ws=ws)
            self.assertEqual((_decs(res)["send-quote"], self._takeover_ok(graph_item, res)), (want, False))
        body = b"done\n"
        digest = _sha256_bytes(body)
        (ws / "deliv.md").write_bytes(body)
        local_graph = lwg.create_graph("T-L", "local", "codex", "r1")
        lwg.add_node(local_graph, "eff", "effect", "closed", f"sha256:{digest}", targetPath="deliv.md", sha256=digest, allowIsolated=True)
        local_env = plan_env(local_graph)
        plan_graph = self._quote_graph()
        pi_plan, agy_plan = lwg.plan_handoff_export(plan_graph, "pi"), lwg.plan_handoff_export(plan_graph, "antigravity")
        for graph_item, env, actions, work_ws, probe in (
            (local_graph, local_env, [write_action("w1", "deliv.md")], ws, None),
            (plan_graph, agy_plan["envelope"], None, None, "confirmed_committed"),
        ):
            for sole in (False, True):
                self.assertEqual(self._takeover_ok(graph_item, self._reconcile(env, actions, ws=work_ws, probe=probe, sole=sole)), sole)

        self.assertFalse(self._takeover_ok(plan_graph, self._reconcile(pi_plan["envelope"], probe="absent_prior_terminated"), export_plan=pi_plan))
        self.assertIn(f"external_write_authorized_not_yet_executed:{self._EXT_URI}", lwg.confirm_handoff_takeover(plan_graph, self._reconcile(agy_plan["envelope"], probe="absent_prior_terminated"))["blockingReasons"])
        lwg.add_node(plan_graph, "hold-2", "intent_pause", "active", "user:turn:9", appliesTo=["send-quote"], allowIsolated=True)
        self.assertIn("active_plan_stale_for_current_graph", lwg.confirm_handoff_takeover(plan_graph, self._reconcile(export_for_antigravity(plan_graph)), export_plan=agy_plan)["blockingReasons"])
        self.assertTrue(self._takeover_ok(plan_graph, self._reconcile(plan_env(plan_graph))))

    def test_pause_unknown_lock_independence_and_authorization(self):
        committed, paused = "confirmed_committed", "blocked_by_pause"
        for target_uri, locks in (("mailer:quote-123", ["mailer:quote-123"]), (self._EXT_URI, ["send-quote"])):
            wait_g, ok_g = self._quote_graph(["alice"], target_uri, locks=locks), self._quote_graph(["alice", "bob"], target_uri, locks=locks)
            wait_env = lwg.plan_handoff_export(wait_g, "antigravity")["envelope"]
            ok_env = lwg.plan_handoff_export(ok_g, "antigravity")["envelope"]
            unsettled = self._reconcile(wait_env)
            settled = self._reconcile(wait_env, probe=committed, target=target_uri)
            self.assertEqual((_decs(unsettled)["send-quote"], bool(unsettled["unresolvedInFlightEffects"]), self._takeover_ok(wait_g, unsettled)), (paused, True, False))
            self.assertEqual((_decs(settled)["send-quote"], len(settled["convergedUnknownLocks"]), self._takeover_ok(wait_g, settled)), (paused, 1, True))
            locked = self._reconcile(ok_env, probe="not_found_maybe_in_flight", term=False, target=target_uri)
            self.assertEqual((_decs(locked)["send-quote"], bool(self._reconcile(ok_env, [self._NIGHT_OP], prior=locked)["unresolvedInFlightEffects"])), ("blocked_by_unknown_lock", True))
            self.assertTrue(self._takeover_ok(ok_g, self._reconcile(ok_env, probe=committed, target=target_uri, prior=locked)))

        for bad in ({"authorizedApprovers": "alice"}, {"releaseOwners": "alice"}):
            with self.assertRaises(ValueError):
                lwg.add_node(lwg.create_graph("T-A", "bad", "codex", "r1"), "h", "intent_pause", "active", "user:turn:1", allowIsolated=True, **bad)
        crafted = export_for_antigravity(self._quote_graph([], required=(), authorizedApprovers=["alice"], releaseCondition="explicit_release_by_owner", released=False))
        crafted["pauseBindings"][0]["authorizedApprovers"] = "alice"
        crafted["pauseBindings"][0]["confirmedBy"] = [{"approver": "a", "sourceRef": "user:turn:5"}]
        self.assertEqual(_decs(self._reconcile(crafted, [self._SEND_OP]))["send-quote"], paused)
        for auth_field in ({"owner": "alice"}, {"releaseOwners": ["alice"]}):
            self.assertEqual(_decs(self._reconcile(export_for_antigravity(self._quote_graph(["alice"], required=(), releaseCondition="explicit_release_by_owner", released=False, **auth_field)), [self._SEND_OP], probe="absent_prior_terminated"))["send-quote"], "allow_verified_external_write")

    def test_dependency_digests_and_single_read_source_cache(self):
        from collections.abc import Mapping

        turn1_txt, pre_txt, conf_txt = "Legal ok.", "Prereq ok.", "Alice+Bob ok."
        t1_dig, pre_dig, conf_dig = _sha256_bytes(turn1_txt.encode()), _sha256_bytes(pre_txt.encode()), _sha256_bytes(conf_txt.encode())
        dep_env = export_for_antigravity(self._quote_graph(prereqs=("pre-1",), sat_prereqs=[{"id": "pre-1", "sourceRef": "pr:44", "sourceDigest": pre_dig}], src_digest=t1_dig, conf_digest=conf_dig))
        self.assertEqual(dep_env["satisfiedPrerequisites"][0].get("sourceDigest"), pre_dig)

        class FlippingSources(Mapping):
            reads = 0
            def __getitem__(self, key):
                if key == "user:turn:5": return conf_txt
                if key == "pr:44": return pre_txt
                self.reads += 1
                return "bad" if self.reads == 1 else turn1_txt
            def __iter__(self): return iter(("user:turn:1", "user:turn:5", "pr:44"))
            def __len__(self): return 3

        flip_map, flip_call = FlippingSources(), FlippingSources()
        for store in ({"user:turn:1": turn1_txt, "user:turn:5": conf_txt, "pr:44": "bad"}, {"user:turn:1": turn1_txt, "user:turn:5": "bad", "pr:44": pre_txt}, flip_map, flip_call.__getitem__):
            self.assertEqual(_decs(self._reconcile(dep_env, probe="absent_prior_terminated", sources=store)), {"send-quote": "blocked_source_evidence_drifted", "night-log": "allow_independent_action"})
        self.assertEqual((flip_map.reads, flip_call.reads, _decs(self._reconcile(dep_env, probe="absent_prior_terminated", sources={"user:turn:1": turn1_txt, "user:turn:5": conf_txt, "pr:44": pre_txt}))), (1, 1, {"send-quote": "allow_verified_external_write", "night-log": "allow_independent_action"}))
