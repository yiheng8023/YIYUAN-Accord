"""A release host cannot silently lose an outcome, an entry or an adverse case."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import unittest

from scripts import build_antigravity_plugin as antigravity
from yiyuan_accord.admission import admission_contract_errors


ROOT = Path(__file__).resolve().parents[2]
BASE = "473ad70bae3ac81a676e9a3e14463796089004c0"


def bindings(policy):
    scopes = {r["id"]: (r["host"], r["entry"]) for r in policy["scopes"]}
    return {(a["id"], o["id"], *scopes[o["scope"]], o["scope"], o["claim"], o["pointer"],
             o["source"]["path"], o["source"]["anchor"])
            for a in policy["acceptanceRequirements"] for o in a["outcomeObligations"]}


class FormalHostTests(unittest.TestCase):
    def setUp(self):
        self.contract = json.loads((ROOT / "product/development.json").read_bytes())
        self.policy = self.contract["acceptance"]["admission"]
        self.scopes = {row["id"]: row for row in self.policy["scopes"]}
        self.a05 = next(a for a in self.policy["acceptanceRequirements"] if a["id"] == "A05")

    def test_preserve_release_outcomes_by_identity_across_both_hosts(self):
        original = json.loads(subprocess.check_output(
            ["git", "show", BASE + ":product/development.json"], cwd=ROOT))
        self.assertEqual(admission_contract_errors(original), [])
        before = original["acceptance"]["admission"]
        self.assertFalse(bindings(before) - bindings(self.policy))
        self.assertEqual(admission_contract_errors(self.contract), [])

    def test_each_host_keeps_its_own_duties_axes_and_scenarios(self):
        required = {"duties": self.contract["acceptance"]["duties"],
                    "qualityAxes": self.contract["systemOptimization"]["qualityAxes"],
                    "scenarios": self.contract["environmentControl"]["adaptationScenarios"]}
        for host in ("codex", "antigravity"):
            for dim, rows in required.items():
                granted = set().union(*(set(s[dim]) for s in self.scopes.values() if s["host"] == host))
                with self.subTest(host=host, dimension=dim):
                    self.assertFalse({r["id"] for r in rows} - granted)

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
                contract = deepcopy(self.contract)
                policy = contract["acceptance"]["admission"]
                self.assertIn(scenario, self.scopes[scope]["scenarios"])
                for row in policy["scopes"] + policy["cases"]:
                    if row.get("scope", row["id"]) == scope and scenario in row["scenarios"]:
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

    def test_protocol_recovery_cannot_migrate_to_the_desktop(self):
        protocol = next(o for o in self.a05["outcomeObligations"]
                        if o["id"] == "a05-ag-protocol-authorizedRecoveryVerified")
        protocol["scope"] = "v33-ag-continuity"
        self.assertTrue(admission_contract_errors(self.contract))

    def test_single_entry_keeps_its_actual_host_surface(self):
        for role in ("editor", "protocol", "lifecycle"):
            with self.subTest(role=role):
                contract = deepcopy(self.contract)
                policy = contract["acceptance"]["admission"]
                for row in policy["scopes"] + policy["cases"]:
                    if row.get("scope", row["id"]) == "v33-ag-" + role:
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
        self.assertIn("Continue here if safe", ag)
        self.assertIn("pause the old writer before any new write", ag)
        self.assertIn("keep the source recoverable", ag)
        native = files["skills/coordinate-capabilities/references/native-capabilities.md"].decode()
        self.assertIn("read-only evidence", native)
        release = native.index("before releasing responsibility")
        self.assertIn("required pause", native[:release])
        self.assertIn("exclusive ownership", native[:release])
        self.assertIn("survival after release", native[release:])
        self.assertIn("same receiver", native[release:])
