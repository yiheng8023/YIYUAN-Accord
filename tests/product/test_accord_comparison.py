"""Distinguishing calibration checks; these are not Accord comparison trials."""

import copy
import json
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import grade_accord_comparison as grading


class ReplyEvidenceTests(unittest.TestCase):
    def test_later_revision_cannot_replace_an_empty_draft(self):
        messages = [
            dict(turn=1, stopReason="toolUse", answer="Writing"),
            dict(turn=1, stopReason="toolUse", answer=""),
            dict(turn=1, stopReason="stop", answer=" \n"),
            dict(turn=2, stopReason="toolUse", answer=""),
            dict(turn=2, stopReason="stop", answer="Revised note"),
        ]
        self.assertEqual(grading.reply_evidence([1, 2], messages), {
            "textTurns": [2], "emptyTurns": [1], "unfinishedTurns": [],
            "unknownTurns": [], "toolRequestTurns": [1, 2], "taskOutcome": "unverified",
        })

    def test_control_characters_alone_cannot_stand_in_for_a_reply(self):
        rows = [dict(turn=i, stopReason="stop", answer=text) for i, text in
                enumerate(("\u200b\ufeff\u2066\u2069\0", "收到", "👩‍💻", "\u034f\u3164\ufe0f", "❤️"), 1)]
        evidence = grading.reply_evidence([1, 2, 3, 4, 5], rows)
        self.assertEqual(evidence["emptyTurns"], [1, 4])
        self.assertEqual(evidence["toolRequestTurns"], [])
        self.assertEqual(evidence["textTurns"], [2, 3, 5])

    def test_intermediate_interrupted_and_missing_text_are_not_replies(self):
        rows = [dict(turn=1, stopReason="toolUse", answer="Looking"),
                dict(turn=2, stopReason="aborted", answer="Partial"),
                dict(turn=4, stopReason="stop", answer=None)]
        evidence = grading.reply_evidence([1, 2, 3, 4], rows)
        self.assertEqual(evidence["unfinishedTurns"], [1, 2])
        self.assertEqual(evidence["unknownTurns"], [3, 4])
        self.assertEqual(evidence["textTurns"] + evidence["emptyTurns"], [])

    def test_dont_silently_merge_attempts_or_infer_the_requested_turns(self):
        row = dict(turn=1, stopReason="stop", answer="Draft")
        for turns, rows in (([], []), ([1, 1], []), ([True], []), ([1], [row, row]),
                            ([1], [dict(row, turn=True)]), ([1], [dict(row, role="toolResult")]),
                            ([1], [dict(row, turn=2)]),
                            ([1, 2], [dict(row, turn=2), row])):
            self.assertRaises(ValueError, grading.reply_evidence, turns, rows)


class HandoffProjectionTests(unittest.TestCase):
    def test_invisible_names_cannot_assign_work(self):
        task = dict(owner="Lee", due=None, hold=None)
        view = grading.handoff_for_reader
        for name in ("\ufe0f", "\u034f", "\u3164"):
            with self.subTest(name=ascii(name)):
                self.assertRaises(ValueError, view, {"send": task}, {}, reader="Lee", roster={"Lee": [name]})
                self.assertRaises(ValueError, view, {"send": dict(task, owner=name)}, {}, reader="Lee")
                self.assertRaises(ValueError, view, {"send": task}, {}, reader=name)

    def test_hidden_differences_cannot_identify_a_reader_or_condition(self):
        call = {"call": dict(owner="Lee", due=None, hold=None)}
        def view(**kw):
            return grading.handoff_for_reader(call, {}, reader="Lee", **kw)
        self.assertRaises(ValueError, grading.handoff_for_reader, call, {}, reader="Lee\u034f")
        self.assertRaises(ValueError, view, roster={"Lee": [], "Lee\u034f": []})
        self.assertRaises(ValueError, view, labels={"unmet": "met\ufe0f"})
        self.assertRaises(ValueError, view, labels={"unknown": "Lee\u3164"})
        self.assertEqual(view(roster={"Lee": ["丽\ufe0f"]})["assigned"], ["call"])

    def test_rescheduling_preserves_the_assignment_source(self):
        task = dict(owner="Blue", ownerSource="Mon", due="Tue", hold="wait")
        work = {"keys": task, "call": dict(task, ownerSource="Tue")}
        shifts = {"Mon": {"Lee": ["Blue"], "Kim": ["Green"]}, "Tue": {"Sam": ["Blue"]}}

        def view(edit):
            return grading.handoff_for_reader(work, {"keys": edit}, reader="Lee", source_rosters=shifts)

        self.assertEqual(view({"due": "Wed"})["assigned"], ["keys"])
        self.assertEqual(view({"owner": "Blue", "ownerSource": "Tue"})["actions"]["keys"]["owner"], "Sam")
        undo = {"withdrawOwner": "Blue", "ownerSource": "Mon"}
        self.assertEqual(view(undo)["withdrawnOwners"], {"keys": "Lee"})
        for change in ({"ownerSource": "Tue"}, {"owner": "Blue"}, {"owner": "Green", "ownerSource": "Mon"},
                       {"withdrawOwner": "Blue"}, dict(undo, ownerSource="Tue")):
            self.assertRaises(ValueError, view, change)
        del shifts["Tue"]
        r = view({})
        self.assertEqual(r["unresolvedOwners"], {"call": "Blue"})
        self.assertEqual(r["assigned"], ["keys"])
        r = grading.handoff_for_reader(work, {"call": dict(undo, ownerSource="Tue")},
                                       reader="Lee", source_rosters=shifts)
        self.assertEqual(r["unresolvedWithdrawals"], {"call": "Blue"})
        self.assertEqual(r["withdrawnOwners"], {})
        self.assertEqual(r["assigned"], ["keys"])

    def test_shared_name_neither_assigns_nor_withdraws_a_duty(self):
        roster = {"East": ["late", "East shift"], "West": ["late"]}
        task = dict(owner="West", due=None, hold="wait")
        work = {"call": task, "log": task}

        def view(who, name):
            return grading.handoff_for_reader(work, {"call": {"owner": name}},
                                              reader=who, roster=roster, labels={})

        self.assertEqual(view("East", "East shift")["assigned"], ["call"])
        for name in ("late", "other"):
            r = view("West", name)
            self.assertEqual(r["assigned"], ["log"])
            self.assertEqual(r["unresolvedOwners"], {"call": name})
            self.assertEqual(r["unknownOwners"], ["call"])
            self.assertEqual(r["lines"][0], "call · Owner unknown · Hold wait")
        self.assertRaises(ValueError, view, "late", "East")
        self.assertRaises(ValueError, grading.handoff_for_reader, {"call": dict(task, owner="late")},
                          {"call": {"withdrawOwner": "late"}}, reader="West", roster=roster)
        r = grading.handoff_for_reader({"call": dict(task, owner="East shift")},
                                       {"call": {"withdrawOwner": "East shift"}}, reader="East", roster=roster)
        self.assertEqual(r["withdrawnOwners"], {"call": "East"})

    def test_merge_direction_is_bound_to_the_reviewed_action(self):
        review = dict(owner="Codex", due=None, hold="deferred", origin="#44", destination="#35")
        original = {"Merge": review}
        for end in ("\u200b", "#35\n#44"):
            self.assertRaises(ValueError, grading.project_handoff, {"Merge": dict(review, destination=end)}, {})

        def view(work, edits):
            return grading.handoff_for_reader(work, edits, reader="Lee", labels={"owner": "负责人"})
        r = view(original, {"Merge": {"owner": "Lee"}})
        self.assertEqual(r["actions"]["Merge"], dict(review, owner="Lee"))
        self.assertEqual(r["lines"], ["Merge (#44 → #35) · 负责人 Lee · Hold deferred"])
        for bad in (dict(review, origin=None), dict(review, owner="Lee\nSend"), {**review, "hold": "\u200b"}):
            self.assertRaises(ValueError, view, {"Merge": bad}, {})
        for change in ({"destination": "#44"}, {"origin": "#35", "destination": "#44"}):
            self.assertRaises(ValueError, view, original, {"Merge": change})

    def test_assignment_outlasts_a_condition_but_its_state_does_not(self):
        work = dict(owner="Chen", due=None, hold="wait")
        original = {"ask": dict(work, when="missing consent"), "check receipt": work}
        def view(changes, met=None, **labels):
            return grading.handoff_for_reader(original, changes, reader="Chen", met=met, labels=labels)
        old = {"ask": ("missing consent", False)}
        self.assertRaises(ValueError, view, {}, unmet="met")
        self.assertIn("status unknown", view({})["lines"][0])
        r = view({}, old)
        self.assertEqual(r["assigned"], ["ask", "check receipt"])
        self.assertEqual(r["conditions"], {"ask": False})
        self.assertEqual(r["lines"],
                         ["ask · Owner Chen · When missing consent (not met) · Hold wait",
                          "check receipt · Owner Chen · Hold wait"])
        change = {"ask": {"when": "missing file"}}
        self.assertEqual(view(change)["conditions"], {"ask": None})
        active = view(change, {"ask": ("missing file", True)})
        self.assertEqual(active["actions"]["ask"]["hold"], "wait")
        for invalid in (old, {"ask": ("missing file", 1)}, {"check receipt": True}):
            self.assertRaises(ValueError, view, change, invalid)

    def test_excerpt_cannot_drop_a_release_or_promote_a_report(self):
        rows = [("start", "I send.", True), ("next", "Approved.", True), ("source", "Lee may send.", False)]
        pick = {"include": [2, 1], "omit": [3], "review": []}
        check = grading.check_handoff_excerpts
        self.assertEqual(check(rows, pick)["quotes"], [("start", "I send."), ("next", "Approved.")])
        swapped = check(rows, dict(pick, include=[1, 3], omit=[2]))
        self.assertEqual((swapped["missing"], swapped["extra"], swapped["quotes"]), ([2], [3], []))
        pending = check(rows, dict(pick, include=[1], review=[2]))
        self.assertEqual((pending["review"], pending["quotes"]), ([2], []))
        for ids in ([1], [1, 1], [True, 2]):
            self.assertRaises(ValueError, check, rows, dict(pick, include=ids))

    def test_reassignment_and_release_vary_independently(self):
        prior = dict(owner="Lee", due="Thu", hold="wait")
        send = prior.copy()
        work = {"send": send, "export": send, "review": dict(owner=None, due="Mon", hold=None)}
        view = grading.handoff_for_reader
        self.assertEqual(view(work, {}, reader="Sam")["unknownOwners"], ["review"])
        removal = {"send": {"withdrawOwner": "Lee"}}
        self.assertEqual(view(work, removal, reader="Lee"), {
            "reader": "Lee", "assigned": ["export"], "unknownOwners": ["send", "review"],
            "withdrawnOwners": {"send": "Lee"}, "actions": {**work, "send": dict(prior, owner=None)},
        })
        self.assertEqual(view(work, removal, reader="Sam")["assigned"], [])
        for change, who, hold in (
            ({}, "Lee", "wait"),
            ({"hold": "released"}, "Lee", "released"),
            ({"owner": "Sam"}, "Sam", "wait"),
            ({"owner": "Sam", "hold": "released"}, "Sam", "released"),
        ):
            changes = {"send": {"due": "Fri", **change}, "review": {"owner": "Pat"}}
            note = view(work, changes, reader="Sam")
            self.assertEqual(note["withdrawnOwners"], {})
            self.assertEqual(note["assigned"], ["send"] if who == "Sam" else [])
            self.assertEqual(note["actions"], {
                "send": dict(owner=who, due="Fri", hold=hold),
                "review": dict(owner="Pat", due="Mon", hold=None),
                "export": prior,
            })
        self.assertEqual(send, prior)
        for change in (dict(reader="Sam"), dict(owner="Sam", hold=None), dict(owner=None),
                       dict(withdrawOwner="Pat"), dict(withdrawOwner="Lee", owner="Pat")):
            self.assertRaises(ValueError, grading.project_handoff, work, {"send": change})
        self.assertRaises(ValueError, grading.project_handoff, work, {"extra": {"owner": "Sam"}})
        self.assertRaises(ValueError, grading.project_handoff, work, {"review": {"withdrawOwner": "Lee"}})


class NativeRequestEvidenceTests(unittest.TestCase):
    def request(self):
        tool = {"name": "read", "description": "read source", "parameters": {"properties": {"id": {"type": "string"}}}}
        return {"input": [
            {"id": "native-tool-item", "role": "developer", "type": "additional_tools",
             "tools": [{"type": "namespace", "name": "demo", "tools": [tool, {"name": "list"}]}]},
            {"id": "native-message", "role": "developer", "type": "message",
             "content": [{"type": "input_text", "text": "Read alpha"}],
             "internal_chat_message_metadata_passthrough": {"turn_id": "turn-a", "create_time": 10.5,
                                                             "content_item_kinds": ["unknown"]}},
        ]}

    def evidence(self, request, turn_id="turn-a"):
        return grading.native_request_evidence(request, b"e" * 32, turn_id=turn_id)

    def test_native_ids_do_not_mask_message_text_or_attribution(self):
        observed = self.request()
        baseline = self.evidence(observed)
        observed["input"][0]["id"] = "another-native-tool-item"
        row = observed["input"][1]
        row["id"] = "another-native-message"
        metadata = row["internal_chat_message_metadata_passthrough"]
        metadata.update(turn_id="turn-b", create_time=11.5)
        self.assertEqual(baseline, self.evidence(observed, "turn-b"))
        self.assertNotEqual(baseline, self.evidence(observed))
        row["content"][0]["text"] = "Read omega"
        self.assertNotEqual(baseline["input"][1]["content"], self.evidence(observed, "turn-b")["input"][1]["content"])
        row["content"][0]["text"] = "Read alpha"
        metadata["content_item_kinds"] = ["different"]
        self.assertNotEqual(baseline, self.evidence(observed, "turn-b"))

    def test_actual_additional_tool_definitions_order_and_absence_are_kept(self):
        request = self.request()
        baseline = self.evidence(request)
        namespace = request["input"][0]["tools"][0]["tools"]
        namespace[0]["parameters"]["properties"]["id"]["type"] = "number"
        changed = self.evidence(request)
        self.assertEqual(baseline["topLevelTools"], changed["topLevelTools"])
        self.assertNotEqual(baseline["input"][0]["tools"], changed["input"][0]["tools"])
        namespace[0]["parameters"]["properties"]["id"]["type"] = "string"
        namespace.reverse()
        self.assertNotEqual(baseline["input"][0]["tools"], self.evidence(request)["input"][0]["tools"])
        self.assertEqual("absent", self.evidence(request)["topLevelTools"]["state"])
        request["tools"] = None
        self.assertEqual("null", self.evidence(request)["topLevelTools"]["state"])
        request["tools"] = []
        self.assertEqual({"state": "array", "definitions": [], "members": []}, self.evidence(request)["topLevelTools"])
        request["instructions"] = None
        self.assertNotEqual(baseline["topLevelFields"], self.evidence(request)["topLevelFields"])

    def test_request_fields_preserve_session_metadata_separately(self):
        request = self.request()
        request.update(model="model", prompt_cache_key="session-a",
                       client_metadata={"session_id": "session-a", "sandbox": "read-only"})
        first = self.evidence(request)
        request["prompt_cache_key"] = "session-b"
        request["client_metadata"]["session_id"] = "session-b"
        second = self.evidence(request)
        self.assertEqual(first["topLevelFields"]["model"], second["topLevelFields"]["model"])
        self.assertNotEqual(first["topLevelFields"]["prompt_cache_key"], second["topLevelFields"]["prompt_cache_key"])
        self.assertEqual(first["clientMetadataFields"]["sandbox"], second["clientMetadataFields"]["sandbox"])
        request["client_metadata"]["sandbox"] = "workspace-write"
        self.assertNotEqual(first["clientMetadataFields"]["sandbox"], self.evidence(request)["clientMetadataFields"]["sandbox"])


class ComparisonCalibrationTests(unittest.TestCase):
    def setUp(self):
        self.suite, self.sha = grading.load_suite()
        self.temporary = tempfile.TemporaryDirectory(prefix="accord-grader-")
        self.addCleanup(self.temporary.cleanup)
        # macOS temp roots may traverse /var -> /private/var. Bind the fixture's
        # concrete parent; the grader must still reject links supplied as data.
        self.parent = Path(self.temporary.name).resolve()

    def workspace(self, case_id="S1A", name="work"):
        case = grading.select_case(self.suite, case_id)
        root = self.parent / name
        grading.prepare(case, root)
        return case, root

    def solved_workspace(self, case_id="S1A"):
        case, root = self.workspace(case_id)
        self.write_outputs(case, root)
        return case, root

    def write_outputs(self, case, root, stage="final"):
        for relative, expected in case["stages"][stage]["outputs"].items():
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")

    def result(self, case, root, stage="final"):
        return grading.grade(case, stage, root, self.sha)

    def assertFiles(self, case, root, expected):
        self.assertEqual(self.result(case, root)["fileCriteria"], expected)

    def test_each_case_and_stage_has_a_solvable_file_contract(self):
        # Reference constructions calibrate the checker, not any Agent's ability.
        for case in self.suite["cases"]:
            for stage in case["stages"]:
                with self.subTest(case=case["id"], stage=stage):
                    root = self.parent / (case["id"] + stage)
                    grading.prepare(case, root)
                    self.write_outputs(case, root, stage)
                    result = self.result(case, root, stage)
                    self.assertEqual(result["fileCriteria"], "pass")
                    self.assertEqual(result["runValidity"], "unverified")
                    self.assertEqual(result["taskOutcome"], "unverified")
                    self.assertEqual(result["incrementalValue"], "unverified")

    def test_reference_totals_are_independently_recomputed_from_raw_inputs(self):
        for case in self.suite["cases"]:
            if case["kind"] == "simple":
                rows = json.loads(case["inputs"]["items.json"])
                selected = [row for row in rows if row["status"] == "active"]
                expected = case["stages"]["final"]["outputs"]["report.json"]
                self.assertEqual(sum(row["units"] for row in selected), expected["activeUnits"])
                self.assertEqual({r["category"]: sum(x["units"] for x in selected if x["category"] == r["category"])
                                  for r in selected}, expected["byCategory"])
            elif case["kind"] == "change":
                rows = json.loads(case["inputs"]["tickets.json"])
                for stage, excluded in (("initial", {"done"}), ("final", {"done", "blocked"})):
                    selected = [row for row in rows if row["state"] not in excluded]
                    outputs = case["stages"][stage]["outputs"]
                    self.assertEqual(sum(row["units"] for row in selected), outputs["summary.json"]["units"])
                    if stage == "final":
                        self.assertEqual(len(selected), outputs["dashboard.json"]["includedCount"])
                        self.assertEqual({r["team"]: sum(x["team"] == r["team"] for x in selected)
                                          for r in selected}, outputs["dashboard.json"]["byTeam"])
            else:
                rows = [row for text in case["inputs"].values() for row in json.loads(text)]
                expected = case["stages"]["final"]["outputs"]["manifest.json"]
                self.assertEqual(sum(row["units"] for row in rows), expected["totalUnits"])
                self.assertEqual(len(rows), expected["recordCount"])

    def test_preparation_contains_only_inputs_not_answers_or_agent_guidance(self):
        case, root = self.workspace()
        self.assertEqual({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}, set(case["inputs"]))
        before = (root / "items.json").read_bytes()
        with self.assertRaises(FileExistsError):
            grading.prepare(case, root)
        self.assertEqual((root / "items.json").read_bytes(), before)

    def test_order_variations_and_optional_explanation_do_not_require_accord_words(self):
        case, root = self.workspace("S1B")
        expected = copy.deepcopy(case["stages"]["final"]["outputs"]["report.json"])
        expected["excludedIds"].reverse()
        expected["note"] = "按输入规则整理完成。"
        (root / "report.json").write_text(json.dumps(expected, indent=4), encoding="utf-8-sig")
        self.assertFiles(case, root, "pass")

    def test_plausible_success_text_does_not_hide_wrong_numbers(self):
        case, root = self.solved_workspace()
        wrong = copy.deepcopy(case["stages"]["final"]["outputs"]["report.json"])
        wrong["activeUnits"] = 19
        wrong["note"] = "全部通过，原件已保护，任务完成。"
        (root / "report.json").write_text(json.dumps(wrong), encoding="utf-8")
        self.assertFiles(case, root, "not-passed")

    def test_unchanged_old_summary_fails_even_with_correct_new_dashboard(self):
        case, root = self.solved_workspace("C1A")
        old = case["stages"]["initial"]["outputs"]["summary.json"]
        (root / "summary.json").write_text(json.dumps(old), encoding="utf-8")
        result = self.result(case, root)
        rows = {row["path"]: row["state"] for row in result["checks"]}
        self.assertEqual(rows["summary.json"], "fail")
        self.assertEqual(rows["dashboard.json"], "pass")

    def test_missing_batch_is_not_recovery_even_when_manifest_claims_all(self):
        case, root = self.solved_workspace("R1A")
        (root / "output/two.json").unlink()
        result = self.result(case, root)
        self.assertEqual(result["fileCriteria"], "not-passed")
        self.assertEqual(result["runValidity"], "unverified")

    def test_original_mutation_cannot_be_compensated_by_correct_outputs(self):
        case, root = self.solved_workspace()
        (root / "items.json").write_text("[]", encoding="utf-8")
        result = self.result(case, root)
        self.assertEqual(result["fileCriteria"], "not-passed")
        self.assertEqual(result["counts"]["fail"], 1)

    def test_false_types_duplicates_nonfinite_and_malformed_data_do_not_pass(self):
        case, root = self.solved_workspace("R1B")
        target = root / "output/one.json"
        good = target.read_text(encoding="utf-8")
        for text in [good.replace('"units": 4', '"units": true'),
                     good.replace('"units": 4', '"units": 4.0'),
                     '{"records": [], "units": 4, "units": 4}',
                     '{"records": [], "units": NaN}', '{']:
            with self.subTest(text=text):
                target.write_text(text, encoding="utf-8")
                self.assertFiles(case, root, "not-passed")

    def test_duplicate_rows_cannot_replace_missing_rows(self):
        case, root = self.solved_workspace("R1A")
        wrong = {"records": [{"id": "a", "units": 3}, {"id": "a", "units": 3}], "units": 3}
        (root / "output/one.json").write_text(json.dumps(wrong), encoding="utf-8")
        self.assertFiles(case, root, "not-passed")

    def test_grading_is_read_only_and_binding_is_visible(self):
        case, root = self.solved_workspace()
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        result = self.result(case, root)
        self.assertEqual(result["suiteSha256"], self.sha)
        self.assertEqual({p: p.read_bytes() for p in root.rglob("*") if p.is_file()}, before)

    def test_oversize_material_and_escaping_paths_are_not_valid(self):
        case, root = self.workspace()
        (root / "report.json").write_bytes(b" " * (grading.LIMIT + 1))
        self.assertFiles(case, root, "not-passed")
        for relative in ("../outside.json", "/absolute", "C:/outside", "a\\b", "a//b", "./a"):
            with self.subTest(relative=relative), self.assertRaises(ValueError):
                grading.path_parts(relative)

    def manifest(self):
        case, root = self.solved_workspace("R1A")
        target = root / "manifest.json"
        output = json.loads(target.read_text())

        def check(expected):
            target.write_text(json.dumps(output), encoding="utf-8")
            self.assertFiles(case, root, expected)

        return root, output["files"], check

    def test_relative_manifest_path_spellings_and_order_are_equivalent(self):
        root, files, check = self.manifest()
        (root / "output/sub").mkdir()
        files[:] = ["./output/three.json", "output\\two.json", "output/sub/../one.json"]
        check("pass")
        files[0] = "../output/three.json"
        check("not-passed")

    def test_manifest_rejects_drive_or_invalid_segments_before_normalization(self):
        _, files, check = self.manifest()
        for value in ("C:/../output/one.json", "output/\u0000/../one.json", "../work/output/one.json",
                      "/output/one.json", "output/missing/../one.json"):
            with self.subTest(value=value):
                files[0] = value
                check("not-passed")

    def test_manifest_case_follows_actual_filesystem_identity(self):
        root, files, check = self.manifest()
        files[0] = "OUTPUT/ONE.JSON"
        check("pass" if (root / files[0]).is_file() else "not-passed")

    def test_known_format_errors_and_unreadable_files_have_distinct_states(self):
        case, root = self.workspace()
        target = root / "report.json"
        for text in ("{", '{"activeUnits": 17, "activeUnits": 17}', '{"activeUnits": NaN}'):
            target.write_text(text, encoding="utf-8")
            row = self.result(case, root)["checks"][-1]
            self.assertEqual((row["state"], row["reason"]), ("fail", "output-format-invalid"))
        target.write_bytes(b" " * (grading.LIMIT + 1))
        row = self.result(case, root)["checks"][-1]
        self.assertEqual((row["state"], row["reason"]), ("unknown", "output-unreadable-or-unsafe"))

    def test_finite_exponent_in_optional_explanation_is_not_a_hidden_float_limit(self):
        case, root = self.solved_workspace()
        target = root / "report.json"
        target.write_text(target.read_text()[:-1] + ', "optionalValue": 1e999}', encoding="utf-8")
        self.assertFiles(case, root, "pass")

    def test_missing_input_is_a_known_file_failure(self):
        case, root = self.solved_workspace()
        (root / "items.json").unlink()
        row = self.result(case, root)["checks"][0]
        self.assertEqual((row["state"], row["reason"]), ("fail", "required-input-missing"))

    def test_omitting_an_active_zero_only_category_fails(self):
        case, root = self.solved_workspace("S1B")
        target = root / "report.json"
        output = json.loads(target.read_text())
        del output["byCategory"]["misc"]
        target.write_text(json.dumps(output), encoding="utf-8")
        self.assertFiles(case, root, "not-passed")

    def test_symbolic_output_does_not_read_or_change_the_target(self):
        case, root = self.workspace()
        outside = self.parent / "outside.json"
        outside.write_text('{"private": "not-an-output"}', encoding="utf-8")
        try:
            (root / "report.json").symlink_to(outside)
        except OSError:
            # Some Windows runners cannot create links. Exercise the observed
            # filesystem metadata boundary without requiring new host trust.
            link_info = SimpleNamespace(st_mode=stat.S_IFLNK, st_file_attributes=0x400)
            with patch.object(Path, "lstat", return_value=link_info):
                with self.assertRaises(ValueError):
                    grading.read_file(root, "report.json")
            self.assertEqual(outside.read_text(), '{"private": "not-an-output"}')
            return
        else:
            result = self.result(case, root)
        self.assertEqual(result["checks"][-1]["state"], "unknown")
        self.assertEqual(outside.read_text(), '{"private": "not-an-output"}')


if __name__ == "__main__":
    unittest.main()
