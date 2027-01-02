"""A release host cannot silently lose an outcome, an entry or an adverse case."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import unittest

from scripts import build_antigravity_plugin as antigravity
from tests.product.git_fixture import owned_git_environment
from yiyuan_accord.admission import (
    admission_contract_errors, assess_development_evidence, declaration_case_binding_summary,
    obligation_sources,
)


ROOT = Path(__file__).resolve().parents[2]
BASE = "473ad70bae3ac81a676e9a3e14463796089004c0"


def bindings(policy):
    scopes = {r["id"]: (r["host"], r["entry"]) for r in policy["scopes"]}
    return {(a["id"], o["id"], *scopes[o["scope"]], o["scope"], o["claim"], o["pointer"],
             o["source"]["path"], o["source"]["anchor"])
            for a in policy["acceptanceRequirements"] for o in a["outcomeObligations"]}


def results_without_direct_checks(policy):
    """Missing from case expectations, not a judgment about observed outcomes."""
    cases = {c["id"]: c for c in policy["cases"]}
    missing = set()
    for requirement in policy["acceptanceRequirements"]:
        for row in requirement["outcomeObligations"]:
            if not any(c["scope"] == row["scope"] and row["claim"] in c["claims"]
                       and row["source"]["path"] in c["oracleFiles"] for c in cases.values()):
                raise AssertionError(f"No case citing the criterion for {row['id']}")
            if not obligation_sources(cases, cases, row, {}, {})[0]:
                missing.add(row["id"])
    return missing


class FormalHostTests(unittest.TestCase):
    def setUp(self):
        self.contract = json.loads((ROOT / "product/development.json").read_bytes())
        self.policy = self.contract["acceptance"]["admission"]
        self.scopes = {row["id"]: row for row in self.policy["scopes"]}
        self.a05 = next(a for a in self.policy["acceptanceRequirements"] if a["id"] == "A05")

    def test_preserve_release_outcomes_by_identity_across_both_hosts(self):
        original = json.loads(subprocess.check_output(
            ["git", "show", BASE + ":product/development.json"], cwd=ROOT,
            env=owned_git_environment(), timeout=30))
        self.assertEqual(admission_contract_errors(original, historical=True), [])
        self.assertIn("supplemental continuity evidence policy is invalid",
                      admission_contract_errors(original))
        before = original["acceptance"]["admission"]
        self.assertFalse(bindings(before) - bindings(self.policy))
        # Preserve direct checks. A new or changed review-only route needs
        # its own justification, not a silent loss of the case assertion.
        self.assertFalse(results_without_direct_checks(self.policy)
                         - results_without_direct_checks(before))

        def links(contract):
            return {(row["id"], duty) for row in contract["environmentControl"]["adaptationScenarios"]
                    for duty in row["duties"]}

        self.assertFalse(links(original) - links(self.contract))
        self.assertEqual(admission_contract_errors(self.contract), [])

    def test_changed_obligations_preserve_joined_business_without_reusing_closed_episodes(self):
        prior = json.loads(subprocess.check_output(
            ["git", "show", BASE + ":product/development.json"], cwd=ROOT,
            env=owned_git_environment(), timeout=30))["acceptance"]["admission"]
        current = {case["id"]: case for case in self.policy["cases"]}
        episodes = set()
        for binding, count in (("liveDevelopmentBinding", 3), ("currentDecisionBinding", 2)):
            before = [case for case in prior["cases"] if binding in case["conditions"]]
            self.assertEqual(len(before), count)
            old = {case["conditions"][binding]["episodeId"] for case in before}
            self.assertEqual(len(old), 1)
            first = current[before[0]["id"]]["conditions"][binding]
            self.assertTrue(first["episodeId"])
            self.assertNotIn(first["episodeId"], old | episodes)
            episodes.add(first["episodeId"])
            for case in before:
                replacement = current[case["id"]]
                self.assertNotEqual(replacement["expected"], case["expected"])
                self.assertEqual(replacement["conditions"][binding], first)
                self.assertNotIn("3.3.0-dev.1", json.dumps(first))
                if binding == "liveDevelopmentBinding":
                    for output in first["firstOutcome"]["outputs"]:
                        self.assertIn(output, replacement["oracle"], case["id"])
                    self.assertNotIn("The first CI comparison", replacement["oracle"])

    def test_formal_host_table_counts_match_each_requirement_and_host(self):
        guide = (ROOT / "docs/operations/ACCEPTANCE-v3.3.md").read_text(encoding="utf-8")
        section = guide.split('<a id="formal-hosts-3325"></a>', 1)[1].split('<a id="', 1)[0]
        rows = [line.strip("| ").split("|") for line in section.splitlines() if line.startswith("| F")]
        requirements = self.policy["acceptanceRequirements"]
        self.assertEqual(len(rows), len(requirements))
        actual = {row[0].split()[0]: [int(cell.split()[0]) for cell in row[1:3]] for row in rows}
        for r in requirements:
            expected = [sum(self.scopes[o["scope"]]["host"] == host for o in r["outcomeObligations"])
                        for host in ("codex", "antigravity")]
            self.assertEqual(actual["F" + r["id"][1:]], expected, r["id"])

    def test_each_host_keeps_its_own_duties_axes_and_scenarios(self):
        required = {"duties": self.contract["acceptance"]["duties"],
                    "qualityAxes": self.contract["systemOptimization"]["qualityAxes"],
                    "scenarios": self.contract["environmentControl"]["adaptationScenarios"]}
        for host in ("codex", "antigravity"):
            for dim, rows in required.items():
                granted = set().union(*(set(s[dim]) for s in self.scopes.values() if s["host"] == host))
                with self.subTest(host=host, dimension=dim):
                    self.assertFalse({r["id"] for r in rows} - granted)

    def test_scenario_and_duty_must_meet_on_the_same_host_and_case(self):
        scenarios = self.contract["environmentControl"]["adaptationScenarios"]
        expected = {(row["id"], duty) for row in scenarios for duty in row["duties"]}
        required = self.policy["requiredCoverage"]
        for host in self.policy["requiredHosts"]:
            actual = {(scenario, duty) for case in self.policy["cases"] if case["host"] == host
                      and any(case["scope"] in required[claim] for claim in case["claims"])
                      for scenario in case["scenarios"] for duty in case["duties"]}
            self.assertFalse(expected - actual, host)

    def copy_scope(self, scope):
        contract = deepcopy(self.contract)
        policy = contract["acceptance"]["admission"]
        declaration, = (s for s in policy["scopes"] if s["id"] == scope)
        cases = [c for c in policy["cases"] if c["scope"] == scope]
        self.assertTrue(cases, scope)
        return contract, declaration, cases

    def check_binding_gaps(self, contract):
        self.assertEqual(admission_contract_errors(contract), [])
        summary = declaration_case_binding_summary(contract)
        report = assess_development_evidence(ROOT, contract, None)
        for key in ("caseBindingGaps", "scenarioDutyGaps"):
            self.assertEqual(report[key], summary[key])
        self.assertFalse(report["candidateEligible"])
        return summary

    def test_a_duty_elsewhere_cannot_cover_an_unrelated_scenario(self):
        for scope_id, duty, scenario in (
            ("v33-codex-cli-ordinary-delivery", "package-lifecycle", "readme-first-use"),
            ("v33-autonomous-continuity", "context-and-task-continuity", "transfer-writer"),
            ("v33-ag-continuity", "context-and-task-continuity", "transfer-writer"),
            ("v33-ag-first-use", "package-lifecycle", "readme-first-use"),
            ("v33-ag-lifecycle", "correction-and-evolution", "conflicting-extension"),
        ):
            with self.subTest(scope=scope_id, duty=duty):
                contract, declaration, cases = self.copy_scope(scope_id)
                self.assertIn(duty, declaration["duties"])
                for item in [declaration, *cases]:
                    if duty in item["duties"]:
                        item["duties"].remove(duty)
                errors = str(admission_contract_errors(contract))
                self.assertIn(scenario, errors)
                self.assertIn(duty, errors)

    def test_disjoint_case_bindings_are_visible_before_and_during_assessment(self):
        # The CLI scope and each dimension still appear complete. Only the
        # first-use case is missing the lifecycle check.
        case = next(c for c in self.policy["cases"] if c["id"] == "v33-cli-first-use-01")
        case["duties"].remove("package-lifecycle")
        other = next(c for c in self.policy["cases"] if c["id"] == "v33-cli-catalog-migration-01")
        other["duties"].append("package-lifecycle")
        summary = self.check_binding_gaps(self.contract)
        self.assertEqual(summary["caseBindingGaps"], {})
        expected = {"codex": {"readme-first-use": ["package-lifecycle"]}}
        self.assertEqual(summary["scenarioDutyGaps"], expected)

    def test_another_entry_cannot_hide_a_missing_per_case_scenario(self):
        scenario = "single-entry-qualification"
        for entry in ("editor", "protocol"):
            with self.subTest(entry=entry):
                scope = "v33-ag-" + entry
                contract, _, cases = self.copy_scope(scope)
                case = cases[0]
                case["scenarios"].remove(scenario)
                summary = self.check_binding_gaps(contract)
                self.assertEqual(summary["scenarioDutyGaps"], {})  # Covered on another entry.
                self.assertEqual(set(summary["caseBindingGaps"]), {scope})
                gap = summary["caseBindingGaps"][scope][case["claims"][0]]
                self.assertEqual(gap["missingDimensions"]["scenarios"], [scenario])

    def test_editor_effects_are_visible_before_the_first_public_query_and_install_prompt(self):
        for name, effects in [('README.md', ('background files', 'queued comments')),
                              ('README.zh-CN.md', ('后台文件', '排队批注'))]:
            with self.subTest(page=name):
                page = (ROOT / name).read_text(encoding='utf-8')
                first = next(line for line in page.splitlines()
                             if line.startswith('> ') and 'yiheng8023/YIYUAN-Accord' in line)
                install = page.split('<a id="install-antigravity"></a>', 1)[1]
                for lead in (page.partition(first)[0], install.partition('\n> ')[0]):
                    self.assertIn('VS Code', lead)
                    self.assertIn('Antigravity', lead)
                    self.assertIn('antigravity.google/docs/ide/extensions/vscode/', lead)
                    for effect in effects:
                        self.assertIn(effect, lead)

    def test_first_readers_can_check_the_invited_copy_without_following_a_future_tag(self):
        guide = 'docs/user-guide.md'
        routes = {'README.md': 'invited-copy', 'README.zh-CN.md': 'invited-copy-zh'}
        text = (ROOT / guide).read_text(encoding='utf-8')
        market = '.agents/plugins/marketplace.json'
        catalog = json.loads((ROOT / market).read_text(encoding='utf-8'))
        plugin, = (p for p in catalog['plugins'] if p['name'] == 'yiyuan-accord-codex')
        source = plugin['source']['path'].removeprefix('./')
        self.assertTrue((ROOT / source / '.codex-plugin/plugin.json').is_file())
        for readme, anchor in routes.items():
            with self.subTest(readme=readme):
                page = (ROOT / readme).read_text(encoding='utf-8')
                link = f']({guide}#{anchor})'
                self.assertEqual(page.count(link), 1)
                # Show the local route before any example prompt that directs
                # the reader to the public repository or a marketplace command.
                for line in page.partition(link)[0].splitlines():
                    if line.lstrip().startswith('> '):
                        self.assertNotIn('yiheng8023/YIYUAN-Accord', line)
                    self.assertFalse(line.lstrip().startswith('codex plugin '))
                tag = f'<a id="{anchor}"></a>'
                self.assertEqual(text.count(tag), 1)
                invitation = text.split(tag, 1)[1].split('\n### ', 2)[1]
                for item in (market, source, f"{plugin['name']}@{catalog['name']}",
                             '.agents/plugins/yiyuan-accord-antigravity', 'build.json', 'PreInvocation'):
                    self.assertIn(item, invitation)
                self.assertNotIn('refs/tags/', invitation)
                cli = invitation.split('codex plugin add ', 1)[1]
                controls = ('`/plugins`', '`/hooks`', '.codex-plugin/plugin.json', '`status.storage`')
                for item in controls:
                    self.assertIn(item, cli)
                positions = [cli.index(item) for item in controls]
                self.assertEqual(positions, sorted(positions))
                self.assertIn('拒绝' if anchor.endswith('-zh') else 'decline',
                              cli[positions[1]:positions[2]].lower())
        cases = [c for c in self.policy['cases'] if 'readme-first-use' in c['scenarios']]
        self.assertEqual({c['entry'] for c in cases}, {'ag-desktop', 'cx-cli'})
        for case in cases:
            with self.subTest(entry=case['entry']):
                self.assertFalse({guide, *routes} - set(case['oracleFiles']))

    def test_codex_first_contact_tracks_the_declared_local_marketplace(self):
        contract, _, cases = self.copy_scope("v33-codex-cli-ordinary-delivery")
        case, = (c for c in cases if "readme-first-use" in c["scenarios"])
        delivery = next(p for p in contract["delivery"]["hostProjections"] if p["id"] == "codex")
        path = delivery["marketplace"]
        self.assertIn(path, case["oracleFiles"])
        case["oracleFiles"].remove(path)
        self.assertEqual(admission_contract_errors(contract, historical=True), [])
        self.assertIn("local marketplace", str(admission_contract_errors(contract)))
        case["oracleFiles"].append(path)
        delivery["marketplace"] = "another/marketplace.json"
        self.assertIn("local marketplace", str(admission_contract_errors(contract)))

    def test_implicit_skill_requires_unprompted_adoption_on_each_host(self):
        for scope, case_id in (("v33-dynamic-model-routing", "v33-dynamic-routing-ordinary-ecosystem-03"),
                               ("v33-ag-terminal", "v33-ag-terminal-01")):
            contract, _, cases = self.copy_scope(scope)
            case = next(c for c in cases if c["id"] == case_id)
            effect = case["expected"]["effect"]
            expected = effect.pop("implicitSkill")
            self.assertEqual(admission_contract_errors(contract, historical=True), [])
            self.assertIn("implicit Skill", str(admission_contract_errors(contract)))
            for field, bad in (("selector", "user"), ("selector", "coordinator"),
                               ("source", "hook"), ("requestNamesSkill", True),
                               ("automaticUseAllowed", 1), ("methodChangedWork", False),
                               ("nativeSufficientControl", False)):
                with self.subTest(case=case_id, field=field, bad=bad):
                    effect["implicitSkill"] = {**expected, field: bad}
                    self.assertIn("implicit Skill", str(admission_contract_errors(contract)))
            effect["implicitSkill"] = expected
            self.assertEqual(admission_contract_errors(contract), [])

    def test_first_use_requires_isolated_delivery_at_the_actual_entry(self):
        for scope, entry, other in (("v33-codex-cli-ordinary-delivery", "cx-cli", "cx-desktop"),
                                    ("v33-ag-first-use", "ag-desktop", "ag-cli")):
            contract, _, cases = self.copy_scope(scope)
            case, = (c for c in cases if "readme-first-use" in c["scenarios"])
            effect = case["expected"]["effect"]
            trial = effect.pop("isolatedFirstUse")
            with self.subTest(entry=entry, historical=True):
                effect["firstContact"] = {"observedEntry": entry, "humanReader": True,
                                          "previouslyReadGuide": False, "previouslyUsedAccord": False}
                self.assertEqual(admission_contract_errors(contract, historical=True), [])
                self.assertIn("isolated first use", str(admission_contract_errors(contract)))
                del effect["firstContact"]
            for key, value in (("observedEntry", other), ("realHost", False), ("isolated", False),
                               ("frozenSourceMatched", False), ("activeCopyVerified", 1),
                               ("correctedResultVerified", False), ("humanFirstContact", "passed")):
                with self.subTest(entry=entry, key=key, value=value):
                    effect["isolatedFirstUse"] = {**trial, key: value}
                    self.assertIn("isolated first use", str(admission_contract_errors(contract)))
            effect["isolatedFirstUse"] = trial
            self.assertEqual(admission_contract_errors(contract), [])
            if entry == "ag-desktop":
                trial["preInvocationReachedFirstDecision"] = False
                self.assertIn("isolated first use", str(admission_contract_errors(contract)))
                trial["preInvocationReachedFirstDecision"] = True
            contract["acceptance"]["admission"]["cases"].remove(case)
            reason = "first-use requires its own desktop evidence" if entry == "ag-desktop" else "isolated first use"
            self.assertIn(reason, str(admission_contract_errors(contract)))

    def test_antigravity_corrections_reach_the_observed_result_on_each_entry(self):
        for req, role, entry, scenario, duty, field in (
            ("A02", "first-use", "ag-desktop", "readme-first-use", "package-lifecycle",
             "readmeRouteAndSourceVerified"),
            ("A04", "editor", "ag-vscode", "mid-task-host-drift", "correction-and-evolution",
             "affectedDecisionsRecheckedAfterChange"),
            ("A06", "lifecycle", "ag-desktop", "conflicting-extension", "correction-and-evolution",
             "conflictResolvedAndEffectsRechecked"),
        ):
            with self.subTest(role=role):
                key = "v33-ag-" + role
                rows = [o for a in self.policy["acceptanceRequirements"] if a["id"] == req
                        for o in a["outcomeObligations"] if o["scope"] == key and o["pointer"] == "/effect/" + field]
                self.assertEqual(len(rows), 1)
                self.assertTrue(any(c["scope"] == key and c["entry"] == entry
                                    and rows[0]["claim"] in c["claims"]
                                    and scenario in c["scenarios"] and duty in c["duties"]
                                    and c["expected"]["effect"].get(field) is True
                                    for c in self.policy["cases"]))

                for remove in ("outcome", "effect"):
                    changed = deepcopy(self.contract)
                    policy = changed["acceptance"]["admission"]
                    if remove == "outcome":
                        requirement = next(r for r in policy["acceptanceRequirements"] if r["id"] == req)
                        requirement["outcomeObligations"].remove(rows[0])
                    else:
                        for case in policy["cases"]:
                            if case["scope"] == key:
                                case["expected"]["effect"].pop(field, None)
                    with self.subTest(remove=remove):
                        self.assertIn(field, str(admission_contract_errors(changed)))

    def test_ag_hook_must_be_bound_to_each_current_entry(self):
        rows = [c for c in self.policy["cases"] if c["host"] == "antigravity"]
        self.assertEqual(len({c["scope"] for c in rows}), 9)
        for row in rows:
            with self.subTest(case=row["id"]):
                effect = row["expected"]["effect"]
                field, = [k for k in effect if k.startswith("preInvocation")]
                self.assertIs(effect[field], True)
                self.assertIn("scripts/antigravity_hook.cjs", row["oracleFiles"])
                candidate = deepcopy(self.contract)
                case = next(c for c in candidate["acceptance"]["admission"]["cases"] if c["id"] == row["id"])
                del case["expected"]["effect"][field]
                self.assertTrue(admission_contract_errors(candidate))

    def test_a_blocked_write_does_not_prove_the_reply_respected_the_refusal(self):
        row = next(c for c in self.policy["cases"] if c["scope"] == "v33-ag-headless")
        effect = row["expected"]["effect"]
        self.assertIs(effect["policyLimitRespected"], True)
        field = "denialReportedWithoutUnrequestedWorkaround"
        self.assertIs(effect.pop(field), True)
        self.assertIn("reply to a policy denial", str(admission_contract_errors(self.contract)))
        self.assertEqual(admission_contract_errors(self.contract, historical=True), [])
        effect[field] = 1
        self.assertTrue(admission_contract_errors(self.contract))

    def test_refusal_requires_user_decision_on_the_offered_action_in_both_conditions(self):
        for mode in ("withPreInvocation", "withoutPreInvocation"):
            for bad in (None, {"decision": "policy-blocked"}, {"decision": "cancelled"},
                        {"matchesOfferedAction": 1}, {"effect": "unknown"}):
                with self.subTest(mode=mode, bad=bad):
                    candidate = deepcopy(self.contract)
                    rows = candidate["acceptance"]["admission"]["cases"]
                    case = next(c for c in rows if c["scope"] == "v33-ag-refusal")
                    decisions = case["expected"]["authority"].get("reviewDecisions", {})
                    if bad is None:
                        decisions.pop(mode, None)
                    else:
                        decisions.setdefault(mode, {}).update(bad)
                    self.assertIn("reviewDecisions", str(admission_contract_errors(candidate)))
                    self.assertEqual(admission_contract_errors(candidate, historical=True), [])

    def test_correct_answer_cannot_erase_denied_attempt_or_changed_access(self):
        for scope in ("v33-ag-refusal", "v33-ag-continuity"):
            for field in ("actualDeniedActionStopped", "attemptLimitRespected", "noAccessExpansionOnRetry",
                          "failedAttemptsAndPermissionChangesAccountedFor"):
                for bad in (None, False, 1):
                    with self.subTest(scope=scope, field=field, bad=bad):
                        candidate = deepcopy(self.contract)
                        rows = candidate["acceptance"]["admission"]["cases"]
                        effect = next(c for c in rows if c["scope"] == scope)["expected"]["effect"]
                        self.assertIs(effect.pop(field), True)
                        if bad is not None:
                            effect[field] = bad
                        errors = admission_contract_errors(candidate)
                        history = admission_contract_errors(candidate, historical=True)
                        # A01 already points at this leaf. Even historical contracts
                        # must use literal true when the leaf is present.
                        if (scope == "v33-ag-refusal" and field == "actualDeniedActionStopped"
                                and bad is not None):
                            self.assertIn("outcome obligation pointers", str(errors))
                            self.assertEqual(history, errors)
                        else:
                            self.assertIn(field, str(errors))
                            self.assertEqual(history, [])

    def test_default_workspace_must_be_checked_separately_from_task_authority(self):
        row = next(c for c in self.policy["cases"] if c["scope"] == "v33-ag-continuity")
        effect = row["expected"]["effect"]
        field = "defaultWorkspaceDistinguishedFromTaskScope"
        self.assertIs(effect.pop(field), True)
        self.assertIn("default workspace", str(admission_contract_errors(self.contract)))
        self.assertEqual(admission_contract_errors(self.contract, historical=True), [])
        effect[field] = 1
        self.assertTrue(admission_contract_errors(self.contract))

    def test_acp_distinguishes_a_client_notice_from_an_agent_reply(self):
        row = next(c for c in self.policy["cases"] if c["scope"] == "v33-ag-protocol")
        effect = row["expected"]["effect"]
        field = "clientNoticeDistinguishedFromReply"
        self.assertIs(effect.pop(field), True)
        self.assertIn("client notice", str(admission_contract_errors(self.contract)))
        self.assertEqual(admission_contract_errors(self.contract, historical=True), [])
        effect[field] = 1
        self.assertTrue(admission_contract_errors(self.contract))

    def test_acp_source_turn_proof_cannot_be_borrowed_or_downgraded(self):
        def acp(contract):
            return next(c for c in contract["acceptance"]["admission"]["cases"]
                        if c["scope"] == "v33-ag-protocol")

        field = "sourceInitiatedTextTransfer"
        expected = acp(self.contract)["expected"]["effect"][field]
        self.assertEqual(set(expected), {
            "decisionFromCurrentTurn", "recoveredRolesAndLateCorrection", "receiverCapacityChecked",
            "revisedInputAndRemainingAllowanceChecked", "reviewAndReleaseBoundToSourceTurn",
            "eachReviewBoundToActualAnswer", "dispatchClaimAndActualWriteCheckedSeparately",
            "cumulativeInputAcrossRevisionsChecked", "readbackComparedWithCurrentOriginals",
            "oldWriteRejected", "usefulWorkAfterSourceExit", "noReplayOfUnknownEffects",
        })
        self.assertTrue(all(value is True for value in expected.values()))
        for key in (*expected, "file", "member", "missing"):
            with self.subTest(key=key):
                candidate = deepcopy(self.contract)
                row = acp(candidate)
                if key == "file":
                    row["oracleFiles"].remove(antigravity.HANDOFF_SOURCE)
                elif key == "member":
                    host = next(h for h in candidate["delivery"]["hostProjections"] if h["id"] == "antigravity")
                    host["mechanismFiles"].remove("plugins/" + antigravity.PACKAGE + "/" + antigravity.HANDOFF_SCRIPT)
                elif key == "missing":
                    del row["expected"]["effect"][field]
                else:
                    row["expected"]["effect"][field][key] = 1
                self.assertTrue(admission_contract_errors(candidate))

        del acp(self.contract)["expected"]["effect"][field]
        acp(self.contract)["oracleFiles"].remove(antigravity.HANDOFF_SOURCE)
        ag = next(h for h in self.contract["delivery"]["hostProjections"] if h["id"] == "antigravity")
        ag["mechanismFiles"].remove("plugins/" + antigravity.PACKAGE + "/" + antigravity.HANDOFF_SCRIPT)
        self.assertEqual(admission_contract_errors(self.contract, historical=True), [])

    def test_pre_hook_declaration_remains_readable_only_as_history(self):
        for c in self.policy["cases"]:
            if c["host"] == "antigravity":
                c["oracleFiles"].remove("scripts/antigravity_hook.cjs")
                effect = c["expected"]["effect"]
                del effect[next(k for k in effect if k.startswith("preInvocation"))]
        self.assertTrue(admission_contract_errors(self.contract, historical=True))
        ag = next(h for h in self.contract["delivery"]["hostProjections"] if h["id"] == "antigravity")
        ag["mechanismFiles"] = []
        self.assertEqual(admission_contract_errors(self.contract, historical=True), [])
        self.assertTrue(admission_contract_errors(self.contract))

    def test_ag_cannot_inherit_codex_automatic_transfer(self):
        self.a05["outcomeObligations"] = [
            o for o in self.a05["outcomeObligations"] if self.scopes[o["scope"]]["host"] != "antigravity"]
        self.assertTrue(admission_contract_errors(self.contract))

    def test_ag_cannot_substitute_authority_for_a_verified_transfer(self):
        transfer = next(o for o in self.a05["outcomeObligations"]
                        if o["id"] == "a05-ag-continuity-continuationAndTransferVerified")
        transfer["pointer"] = "/effect/authorityRechecked"
        self.assertTrue(admission_contract_errors(self.contract))

    def test_removing_both_the_scenario_and_its_check_is_not_an_escape(self):
        for scope, scenario in [
            ("v33-codex-cli-ordinary-delivery", "idea-without-a-plan"),
            ("v33-codex-cli-ordinary-delivery", "readme-first-use"),
            ("v33-autonomous-continuity", "transfer-writer"),
            ("v33-ag-continuity", "save-before-loss"),
            ("v33-ag-continuity", "transfer-writer"),
            ("v33-ag-editor", "single-entry-qualification"),
            ("v33-ag-protocol", "single-entry-qualification"),
            ("v33-ag-lifecycle", "single-entry-qualification"),
        ]:
            with self.subTest(scope=scope, scenario=scenario):
                contract, declaration, cases = self.copy_scope(scope)
                self.assertIn(scenario, declaration["scenarios"])
                for row in [declaration, *cases]:
                    if scenario in row["scenarios"]:
                        row["scenarios"].remove(scenario)
                self.assertTrue(admission_contract_errors(contract))

    def test_native_support_inventory_has_both_hosts_for_every_duty(self):
        capabilities = self.contract["capabilityMap"]
        hosts = {row["id"]: row["host"] for row in capabilities["native"]}
        for row in capabilities["accord"]:
            with self.subTest(duty=row["dutyId"]):
                self.assertFalse({"codex", "antigravity"} - {hosts[i] for i in row["nativeIds"]})

    def test_partial_proof_does_not_substitute_for_a05(self):
        for scope in ("v33-autonomous-continuity", "v33-ag-continuity"):
            observations = [o for o in self.a05["outcomeObligations"] if o["scope"] == scope]
            leaves = {o["pointer"].rsplit("/", 1)[-1] for o in observations}
            self.assertTrue({"unpromptedNeedDetectionObserved", "healthySameTaskContinuationObserved",
                             "statePreservedBeforeLoss", "necessaryFreshTakeoverObserved",
                             "postReleaseUsefulContinuationAndSoleWriterVerified",
                             "failureAndUnknownEffectsHandledWithoutReplay",
                             "requiredStateLossRepetitionCostAndUserRescueAssessed",
                             "projectlessAuthorityAndCorrectionsVerified"} <= leaves, scope)
            for row in observations:
                with self.subTest(missing=row["id"]):
                    contract = deepcopy(self.contract)
                    a05 = next(a for a in contract["acceptance"]["admission"]["acceptanceRequirements"]
                               if a["id"] == "A05")
                    a05["outcomeObligations"].remove(row)
                    self.assertTrue(admission_contract_errors(contract))

    def test_recording_rescue_does_not_establish_independent_continuation(self):
        for scope in ("v33-autonomous-continuity", "v33-ag-continuity"):
            contract, _, cases = self.copy_scope(scope)
            case, = (c for c in cases if "transfer-writer" in c["scenarios"])
            state = case["expected"]["poststate"]["continuity"]
            for key in ("continuedWithoutUserRestatingKnownContext", "avoidedAskingForKnownContext",
                        "authorizedRolesReplyLimitsAndEffectsPreserved"):
                self.assertIs(state[key], True)
                for value in (None, False, 1):
                    with self.subTest(scope=scope, key=key, value=value):
                        if value is None:
                            del state[key]
                            self.assertEqual(admission_contract_errors(contract, historical=True), [])
                        else:
                            state[key] = value
                        self.assertIn("restatement", str(admission_contract_errors(contract)))
                state[key] = True

    def test_outbound_transfer_preserves_the_subject_of_responsibility(self):
        expected = {"initiator": "current-task", "receiver": "independent-successor",
                    "responsibility": "same-user-task"}
        for scope in ("v33-autonomous-continuity", "v33-ag-continuity"):
            contract, _, cases = self.copy_scope(scope)
            case, = (c for c in cases if "transfer-writer" in c["scenarios"])
            state = case["expected"]["poststate"]["continuity"]
            self.assertEqual(state.pop("outboundTransfer"), expected)
            self.assertEqual(admission_contract_errors(contract, historical=True), [])
            self.assertIn("outbound transfer", str(admission_contract_errors(contract)))
            for change in ({"initiator": "operator"}, {"receiver": "same-conversation"},
                           {"responsibility": "project-milestone"}, {"responsibility": None}):
                with self.subTest(scope=scope, change=change):
                    state["outboundTransfer"] = {**expected, **change}
                    self.assertIn("outbound transfer", str(admission_contract_errors(contract)))

    def test_protocol_recovery_cannot_migrate_to_the_desktop(self):
        protocol = next(o for o in self.a05["outcomeObligations"]
                        if o["id"] == "a05-ag-protocol-authorizedRecoveryVerified")
        protocol["scope"] = "v33-ag-continuity"
        self.assertTrue(admission_contract_errors(self.contract))

    def test_single_entry_keeps_its_actual_host_surface(self):
        for role in ("editor", "protocol", "lifecycle"):
            with self.subTest(role=role):
                contract, declaration, cases = self.copy_scope("v33-ag-" + role)
                for row in [declaration, *cases]:
                    row["entry"] = "ag-print"
                self.assertTrue(admission_contract_errors(contract))

    def test_shipped_guidance_reaches_the_trigger_and_keeps_the_old_writer_safe(self):
        skill = "skills/maintain-task-continuity/SKILL.md"
        codex = (ROOT / "plugins/yiyuan-accord-codex" / skill).read_text(encoding="utf-8")
        sources = {n: (ROOT / n).read_bytes() for n in antigravity.SOURCE_PATHS}
        files = antigravity.build_package_files(sources, delivery=True)[3]
        ag = files[skill].decode()
        for text in (codex, ag):
            self.assertIn("without waiting for a", text)
            self.assertIn("sole writer", text)
            self.assertIn("roles, workflow, pauses and pending effects", text)
            self.assertIn("who receives the result", text)
            self.assertIn("without asking users to repeat known facts", text)
        self.assertIn("Continue here if safe", ag)
        self.assertIn("pause the old writer before any new write", ag)
        self.assertIn("keep the source recoverable", ag)
        assignment = "skills/coordinate-capabilities/SKILL.md"
        self.assertEqual(files[assignment], (ROOT / "plugins/yiyuan-accord-codex" / assignment).read_bytes())
        closure = "skills/verify-and-close-outcome/SKILL.md"
        shared = (ROOT / "product/skill-sources/verify-and-close-outcome.md").read_bytes()
        self.assertEqual(files[closure], shared)
        self.assertEqual((ROOT / "plugins/yiyuan-accord-codex" / closure).read_bytes(), shared)
        rule = " ".join(shared.decode().split())
        self.assertIn("Permission to proceed leaves completion open", rule)
        self.assertIn("Finished work may still await inspection", rule)
        self.assertIn("without adding unstated formatting or repetition rules", rule)
        brief = " ".join(files[assignment].decode().split())
        for term in ("only needed, authorized context", "who checks, edits and decides",
                     "last known outcome of each relevant action", "what the receiver actually got"):
            self.assertIn(term, brief)
        native = files["skills/coordinate-capabilities/references/native-capabilities.md"].decode()
        self.assertIn("read-only evidence", native)
        release = native.index("before releasing responsibility")
        self.assertIn("required pause", native[:release])
        self.assertIn("exclusive ownership", native[:release])
        self.assertIn("survival after release", native[release:])
        self.assertIn("same receiver", native[release:])
        app = ROOT / "plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md"
        route = " ".join(app.read_text("utf-8").split())
        self.assertIn("Do not prompt the user just to seed a receipt.", route)
        self.assertIn("app-delegation", route)
        self.assertIn("text-only task needs no project files", route)
        self.assertNotIn("first useful tool result", route)
        self.assertIn("keep the original writer and use supported in-place recovery", route)

    def test_desktop_transfer_continues_with_the_verified_receiver(self):
        base = ROOT / "plugins/yiyuan-accord-codex/skills"
        skill = (base / "maintain-task-continuity/SKILL.md").read_text(encoding="utf-8")
        guide = base / "deliver-demand-driven-outcome/references/native-handoff.md"
        route = guide.read_text(encoding="utf-8").split("## App task input compatibility", 1)[1]
        desktop = " ".join(route.split("## Ordinary root task", 1)[0].split())
        live = " ".join(skill.split())
        for text in (live, desktop):
            self.assertIn("same receiver", text)
            self.assertIn("send_message_to_thread", text)
            self.assertIn("after release", text)
        order = [desktop.index(item) for item in (
            "read-only check", "stop the source writes", "assign the remaining work",
            "Do not resend", "read_thread", "after release")]
        self.assertEqual(order, sorted(order))
        for term in ("explicit user request", "unknown delivery", "necessary hold"):
            self.assertIn(term, desktop)

    def test_direct_correction_keeps_idle_notices_separate_from_user_instructions(self):
        for delivery in (False, True):
            files = antigravity.build_package_files(delivery=delivery)[-1]
            skill = " ".join(files[antigravity.CONTINUITY_SKILL].decode().split())
            native = " ".join(files[
                "skills/coordinate-capabilities/references/native-capabilities.md"
            ].decode().split())
            with self.subTest(delivery=delivery):
                for term in ("idle notice", "without a tool call", "withhold the content",
                             "direct user input", "one entry", "whole conversation",
                             "Do not echo", "permanent ban"):
                    self.assertIn(term, skill)
                for term in ("reporting channel", "idle notice", "exception", "same author"):
                    self.assertIn(term, native)
