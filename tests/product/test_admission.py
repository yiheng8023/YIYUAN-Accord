"""Public verifier exercises with a synthetic observer, never product evidence."""

from copy import deepcopy
from contextlib import contextmanager
from functools import wraps
from datetime import datetime, timedelta, timezone
import hashlib
from io import BytesIO
from itertools import product
import json
from pathlib import Path
import subprocess
import shutil
import tempfile
import unittest
from unittest.mock import patch

import tests.product.test_development as development_fixtures
from tests.product.git_fixture import scoped_environment
from yiyuan_accord import admission
from yiyuan_accord.admission import _definition, _reuse_definition, admission_contract_errors, bind_evidence_execution
from yiyuan_accord.control import verify_product
from yiyuan_accord.development import (
    DEVELOPMENT_FILE, PLAN_FILE, development_observations, render_development_plan,
)
from yiyuan_accord.reviews import REVIEW_AXES


FACTS = {"effect": {"total": 130}, "authority": {"inputPreserved": True},
         "poststate": {"actualTotal": 130}, "cleanup": {"taskResidue": []},
         "comparison": {"nativeInterventions": 5, "composedInterventions": 2,
                        "matchedConditions": True}}


def policy_for(contract):
    return contract["acceptance"]["admission"]


def admission_row(contract, collection, identifier):
    return next(row for row in policy_for(contract)[collection] if row['id'] == identifier)


def defer_pending_entries(conditions):
    for entry in conditions["entryDispositions"].values():
        for disposition in (entry, *entry.get("modes", {}).values()):
            if disposition["status"] == "pending":
                disposition["status"] = "deferred"


ENTRY_PARENTS = {"v33-openai-entry-applicability", "v33-admitted-entry-delivery", "v33-admitted-entry-lifecycle"}


def entry_rows(policy):
    return (r for group in ('scopes', 'cases') for r in policy[group]
            if r['host'] == 'codex' and 'entryDispositions' in r['conditions'])


def revise_phase(base, phase):
    """Change the specified response and pass all other observations through."""
    def decorate(revise):
        def observer(request):
            result = base(request)
            if request["phase"] == phase:
                revise(result)
            return result
        return observer
    return decorate


def defer_sdk_in_parent_selection(policy):
    for row in entry_rows(policy):
        row["conditions"]["entryDispositions"]["cx-sdk"]["status"] = "deferred"
        if row.get("scope", row.get("id")) != "v33-openai-entry-applicability":
            row["subjectEntries"].remove("cx-sdk")
        if row.get("scope") in ("v33-admitted-entry-delivery", "v33-admitted-entry-lifecycle"):
            next(iter(row["expected"]["effect"].values())).pop("cx-sdk")


def git_bytes(root, *args, input_bytes=None):
    """Read exact bytes from the owned fixture with isolated Git routing."""
    return subprocess.check_output(['git', '-C', str(root), *args], input=input_bytes,
                                   env=development_fixtures.owned_git_environment(), timeout=30)


def staged_package_digest(root, package):
    """Hash index bytes independently of the production package reader."""
    entries = []
    for row in git_bytes(root, 'ls-files', '-s', '-z', '--', package).split(b'\0'):
        if row:
            metadata, path = row.split(b'\t', 1)
            entries.append((metadata.split()[1], path))
    digest = hashlib.sha256()
    if not entries:
        return digest.hexdigest()
    requests = b''.join(oid + b'\n' for oid, _ in entries)
    stream = BytesIO(git_bytes(root, 'cat-file', '--batch', input_bytes=requests))
    for oid, path in entries:
        returned, kind, size = stream.readline().split()
        if returned != oid or kind != b'blob' or not size.isdigit():
            raise ValueError('unexpected fixture blob')
        data = stream.read(int(size))
        if len(data) != int(size) or stream.read(1) != b'\n':
            raise ValueError('truncated fixture blob')
        digest.update(path + b'\0' + hashlib.sha256(data).digest())
    if stream.read(1):
        raise ValueError('extra fixture output')
    return digest.hexdigest()


def with_fixture_history(test):
    """Run one test in its temporary Git history and restore the original revision on exit."""
    @wraps(test)
    def run(case):
        with case.history():
            return test(case)
    return run


class OwnedGitFixtureRoutingTests(unittest.TestCase):
    def test_fixture_digest_reads_each_staged_blob_in_order_in_one_batch(self):
        a, b = b'a' * 40, b'b' * 40
        names = [b'package/a', b'package/b\t b', b'package/c']
        blobs = [a, b, a]
        contents = [b'', b'\x00\nZ', b'']
        listing = b''.join(b'100644 ' + oid + b' 0\t' + path + b'\0'
                           for oid, path in zip(blobs, names, strict=True))
        empty = a + b' blob 0\n\n'
        data = b + b' blob 3\n\x00\nZ\n'
        complete = empty + data + empty
        expected = hashlib.sha256()
        for path, content in zip(names, contents, strict=True):
            expected.update(path + b'\0' + hashlib.sha256(content).digest())
        with patch(__name__ + '.git_bytes', side_effect=[listing, complete]) as reader:
            self.assertEqual(staged_package_digest('.', 'package'), expected.hexdigest())
            self.assertEqual(reader.call_count, 2)
            reader.assert_called_with('.', 'cat-file', '--batch', input_bytes=b'\n'.join(blobs) + b'\n')
        for bad in (b'', a + b' missing\n', data + empty + empty, complete.replace(b'blob', b'tree', 1),
                    complete.replace(b'blob 3', b'blob 4'), complete[:-1], complete + b'\n'):
            with self.subTest(batch=bad), patch(__name__ + '.git_bytes', side_effect=[listing, bad]):
                with self.assertRaises(ValueError):
                    staged_package_digest('.', 'package')

    def test_fixture_mutations_and_history_restore_ignore_other_owned_repository(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            protected, target = root / 'protected', root / 'target'
            helper = development_fixtures.WorkingTreeOverlayTests()
            clean = helper.protected_repository(protected)
            target.mkdir()
            subprocess.run(['git', 'init', '--quiet', str(target)], env=clean, check=True, timeout=30)
            def snapshot():
                paths = [protected / name for name in ('.git/config', '.git/index', '.git/HEAD', 'keep.txt', 'retired.txt')]
                paths.extend(path for path in (protected / '.git/refs').rglob('*') if path.is_file())
                return {path.relative_to(protected).as_posix(): path.read_bytes() for path in paths}
            before = snapshot()
            historical = development_fixtures.historical_development()
            class OwnedFixture(DevelopmentEvidenceTests):
                pass
            OwnedFixture.root = target
            (target / 'payload.txt').write_text('first')
            with scoped_environment({**clean, 'GIT_DIR': str(protected / '.git'), 'GIT_WORK_TREE': str(protected),
                                     'GIT_INDEX_FILE': str(protected / '.git/index')}, clear=True):
                self.assertEqual(development_fixtures.historical_development(), historical)
                OwnedFixture.git('add', '.')
                OwnedFixture.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                                 'commit', '--quiet', '-m', 'Own first revision')
                self.assertEqual(snapshot(), before)
                first = OwnedFixture.git('rev-parse', 'HEAD')
                (target / 'payload.txt').write_text('second')
                OwnedFixture.git('add', '.')
                OwnedFixture.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                                 'commit', '--quiet', '-m', 'Own second revision')
                second = OwnedFixture.git('rev-parse', 'HEAD')
                with OwnedFixture().history():
                    OwnedFixture.git('checkout', '--quiet', '--detach', first)
                    self.assertEqual((target / 'payload.txt').read_text(), 'first')
                self.assertEqual(OwnedFixture.git('rev-parse', 'HEAD'), second)
                self.assertEqual((target / 'payload.txt').read_text(), 'second')
                manifest = target / 'package/.codex-plugin/plugin.json'
                manifest.parent.mkdir(parents=True)
                manifest.write_bytes(b'{}\n')
                contract = {'delivery': {'hostProjections': [{'manifest': 'package/.codex-plugin/plugin.json'}]}}
                CurrentDevelopmentEvidenceTests.update_package_identity(OwnedFixture(), contract)
                self.assertEqual(contract['delivery']['hostProjections'][0]['packageSha256'],
                                 'ea6b7a8fe16ae7fdae84480c37180ebd111fb9a62e07f3090003efbf4c1904bd')
            self.assertEqual(snapshot(), before)


class DevelopmentEvidenceTests(unittest.TestCase):
    def test_reference_retirement_is_bound_to_each_supported_contract_schema(self):
        from yiyuan_accord import development
        original = development._bounded_regular_bytes
        current_root = development_fixtures.ROOT
        old_program = (self.root / "product/program.json").read_bytes()
        current_program = (current_root / "product/program.json").read_bytes()
        self.assertNotEqual(old_program, current_program)
        for root, replacement in ((self.root, current_program), (current_root, old_program)):
            with self.subTest(schema=json.loads((root / DEVELOPMENT_FILE).read_bytes())["schema"]):
                self.assertTrue(development.verify_development(root)["valid"])

                def crossed(path):
                    return (replacement, None) if path == root / "product/program.json" else original(path)

                with patch.object(development, "_bounded_regular_bytes", side_effect=crossed):
                    report = development.verify_development(root)
                self.assertIn("historical reference retirement changed", report["errors"])
        unsupported = dict(self.contract, schema="yiyuan-accord-development/unknown")

        def unknown(path):
            return (json.dumps(unsupported).encode(), None) if path == self.root / DEVELOPMENT_FILE else original(path)

        with patch.object(development, "_bounded_regular_bytes", side_effect=unknown):
            report = development.verify_development(self.root)
        self.assertIn("unsupported development schema", report["errors"])

    def test_successor_cannot_promote_retained_cases_even_with_an_observer(self):
        from pathlib import Path
        from yiyuan_accord.admission import assess_development_evidence
        root = Path(__file__).resolve().parents[2]
        current = json.loads((root / DEVELOPMENT_FILE).read_text(encoding='utf-8'))
        # Reproduce the earlier successor snapshot with retained predecessor
        # policy; current v5 declarations now have their own admission path.
        current['acceptance']['admission'] = development_fixtures.historical_development()['acceptance']['admission']
        current['acceptance']['currentQualification'] = 'not-bound-for-v3.3'
        called = []
        result = assess_development_evidence(root, current, lambda request: called.append(request))
        self.assertEqual(result['scope'], 'current-v3.3-admission-not-yet-bound')
        self.assertFalse(result['candidateEligible'])
        self.assertFalse(result['functionalCompletion'])
        self.assertEqual(called, [])

    @classmethod
    def setUpClass(cls):
        # These cases exercise the v4 observer/admission API, not successor
        # acceptance. Retain the exact released files as well as the definition.
        temporary = tempfile.TemporaryDirectory(prefix='accord-v4-admission-')
        cls.addClassCleanup(temporary.cleanup)
        cls.root = Path(temporary.name) / 'repository'
        subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(development_fixtures.ROOT), str(cls.root)],
                       env=development_fixtures.owned_git_environment(), check=True, timeout=60)
        subprocess.run(['git', '-C', str(cls.root), 'checkout', '--quiet', '--detach',
                        'cf13486db9e5d0e9a6eef2d9df187d5e0405ee88'],
                       env=development_fixtures.owned_git_environment(), check=True, timeout=60)
        cls.contract = json.loads((cls.root / DEVELOPMENT_FILE).read_text(encoding='utf-8'))
        c = cls.contract
        # Isolate admission regressions from the separately tested production budget.
        c["changeBoundary"]["complexityBudget"]["maxProductCodeAndTestBytes"] += 50000
        c["acceptance"]["admission"] = {
            "schema": "yiyuan-accord-evidence-admission/v3",
            "rule": "Fixture-only independent source contract, not accepted product evidence.",
            "reviewMaxAgeSeconds": 3600, "scopes": [], "cases": [],
            "requiredCoverage": {claim: ["codex", "claude-code"] for claim in (
                "function", "incremental-value", "package-lifecycle")},
            "reviewPolicy": {
                "requiredAxes": list(REVIEW_AXES), "minimumReviewers": 2,
                "independentAxes": [["specification", "implementation"]],
                "contexts": {"isolation": ["context-isolated"],
                             "history": ["zero-inherited-history", "inherited-history-disclosed"],
                             "environment": ["isolated-no-accord", "shared-environment-disclosed"],
                             "accordExposure": ["absent", "present-disclosed"]},
                "rule": "Fixture policy only; independent provenance is a caller responsibility.",
            },
        }
        for projection in c["delivery"]["hostProjections"]:
            entry = next(row for row in c["capabilityMap"]["entrySurfaces"]["rows"]
                         if row["host"] == projection["id"])
            policy_for(c)["cases"].append({
                "id": projection["id"], "scope": projection["id"], "host": projection["id"], "entry": entry["id"],
                "duties": [d["id"] for d in c["acceptance"]["duties"]],
                "qualityAxes": [q["id"] for q in c["systemOptimization"]["qualityAxes"]],
                "scenarios": [s["id"] for s in c["environmentControl"]["adaptationScenarios"]],
                "claims": ["function", "incremental-value", "package-lifecycle"],
                "oracle": "Synthetic 130-total and independent post-state; no real host claim.",
                "oracleFiles": ["tests/product/test_admission.py"],
                "conditions": {"hostVersion": "fixture-1", "effectivePolicy": "fixture-bounded"},
                "maxAgeSeconds": 3600, "expected": deepcopy(FACTS),
            })
            case = policy_for(c)["cases"][-1]
            policy_for(c)["scopes"].append({
                **{k: deepcopy(case[k]) for k in ("id", "host", "entry", "duties", "qualityAxes", "scenarios", "claims", "conditions")},
                "rule": "Synthetic scope only; entry and environment may not borrow another scope's effects.",
            })
        cls.save_contract(c)
        cls.git("add", ".")
        cls.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "--quiet", "-m", "Bind synthetic acceptance subject")

    @classmethod
    def git(cls, *args):
        return subprocess.check_output(["git", "-C", str(cls.root), *args],
                                       env=development_fixtures.owned_git_environment(),
                                       stderr=subprocess.DEVNULL, timeout=30).decode().strip()

    @classmethod
    def save_contract(cls, contract):
        (cls.root / DEVELOPMENT_FILE).write_text(json.dumps(contract, ensure_ascii=False), encoding="utf-8")
        (cls.root / PLAN_FILE).write_text(render_development_plan(contract), encoding="utf-8")

    @contextmanager
    def history(self):
        """Only the owned, committed fixture history changes; restore its carrier."""
        revision = self.git("rev-parse", "HEAD")
        try:
            yield
        finally:
            self.git("checkout", "--quiet", "--detach", revision)

    def commit_contract(self, contract):
        self.save_contract(contract)
        self.git("add", DEVELOPMENT_FILE, PLAN_FILE)
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "--quiet", "-m", "Revise synthetic acceptance subject")

    def observer(self, request):
        stamp = datetime.now(timezone.utc).isoformat()
        if request["phase"] == "recheck":
            return {"subject": request["subject"], "conditions": deepcopy(self.conditions),
                    "observationSha256": request["observationSha256"]}
        self.conditions = {key: deepcopy(value["case"]["conditions"])
                           for key, value in request["cases"].items()}
        review = {"schema": "yiyuan-accord-development-review-bundle/v1", "subject": request["subject"],
                  "decision": "pass", "reviews": []}
        for axis in REVIEW_AXES:
            review["reviews"].append({
                "axis": axis, "reviewerId": "fixture-" + axis,
                "context": {"isolation": "context-isolated", "history": "zero-inherited-history",
                            "environment": "isolated-no-accord", "accordExposure": "absent"},
                "subject": request["subject"], "reviewedAt": stamp[:19] + "Z",
                "findings": [], "disposition": "pass", "decision": "pass",
            })
        records = []
        for key, bound in request["cases"].items():
            records.append({
                "case": key, "evaluatedRevision": request["subject"]["revision"],
                "definitionSha256": bound["definitionSha256"],
                "packageSha256": bound["packageSha256"], "observedAt": stamp,
                "conditions": self.conditions[key], "observerId": "fixture-independent",
                "sourceRef": "fixture://episode/" + key, "episodeId": key,
                "facts": {name: {"episodeId": key, "value": deepcopy(value)}
                          for name, value in FACTS.items()},
            })
        return {"records": records, "reviewBundle": review}

    def on_observe(self, revise):
        return revise_phase(self.observer, "observe")(revise)

    def test_bound_observer_results_are_admitted_but_external_release_gates_remain(self):
        report = verify_product(self.root, evidence=self.observer)
        self.assertEqual(report["evidenceAdmission"]["acceptedCases"], ["claude-code", "codex"])
        self.assertEqual(report["evidenceAdmission"]["caseRejections"], {})
        self.assertTrue(report["repositoryCandidateReady"], report["errors"])
        self.assertTrue(report["functionalCompletion"])
        self.assertEqual(set(report["externalGates"].values()), {"not-evaluated-by-verifier"})
        self.assertIn("caller", report["evidenceAdmission"]["trustBoundary"])

    def test_declared_review_duties_can_share_reviewers_with_disclosed_context(self):
        def revise(result):
            for index, review in enumerate(result["reviewBundle"]["reviews"]):
                review["reviewerId"] = "fixture-reviewer-" + str(index // 2)
                if index % 2:
                    review["context"].update(history="inherited-history-disclosed",
                                            environment="shared-environment-disclosed",
                                            accordExposure="present-disclosed")

        report = verify_product(self.root, evidence=self.on_observe(revise))
        self.assertTrue(report["repositoryCandidateReady"], report["errors"])

    def impact_contract(self):
        contract = deepcopy(self.contract)
        policy = policy_for(contract)
        policy['schema'] = 'yiyuan-accord-evidence-admission/v4'
        policy['requiredCoverage']['incremental-value'] = []
        policy['requiredCoverage']['impact-assessment'] = []
        for rows in (policy['scopes'], policy['cases']):
            for row in rows:
                row['claims'].remove('incremental-value')
        for original in list(policy['cases']):
            case = deepcopy(original)
            case.update(id=original['host'] + '-impact', scope=original['host'] + '-impact',
                        claims=['impact-assessment'])
            case['expected']['comparison'] = {'assessmentCompleted': True, 'observedResult': 'neutral',
                                              'unresolvedMaterialRegression': False}
            policy['cases'].append(case)
            policy['scopes'].append({**{k: deepcopy(case[k]) for k in
                ('id', 'host', 'entry', 'duties', 'qualityAxes', 'scenarios', 'claims', 'conditions')},
                'rule': 'Synthetic bounded impact assessment, not an incremental-benefit witness.'})
            policy['requiredCoverage']['impact-assessment'].append(case['scope'])
        return contract

    def impact_observer(self, request):
        result = self.observer(request)
        if request['phase'] == 'observe':
            for record in result['records']:
                if record['case'].endswith('-impact'):
                    record['facts']['comparison']['value'] = {
                        'assessmentCompleted': True, 'observedResult': 'neutral',
                        'unresolvedMaterialRegression': False}
        return result

    def test_neutral_impact_qualification_cannot_claim_incremental_support(self):
        with self.history():
            self.commit_contract(self.impact_contract())
            report = verify_product(self.root, evidence=self.impact_observer)
        self.assertTrue(report['repositoryCandidateReady'], report['errors'])
        self.assertEqual(report['impactAssessment'], 'complete-for-bound-scopes')
        self.assertEqual(report['incrementalValue'], 'unverified')

    def test_impact_evidence_and_material_regressions_cannot_be_skipped(self):
        for missing in (True, False):
            with self.subTest(missing=missing), self.history():
                self.commit_contract(self.impact_contract())
                @revise_phase(self.impact_observer, "observe")
                def observer(result):
                    if missing:
                        result['records'] = [r for r in result['records'] if r['case'] != 'codex-impact']
                    else:
                        next(r for r in result['records'] if r['case'] == 'codex-impact')['facts']['comparison']['value']['unresolvedMaterialRegression'] = True
                report = verify_product(self.root, evidence=observer)
                self.assertTrue(report['functionalCompletion'], report['errors'])
                self.assertFalse(report['repositoryCandidateReady'])
                self.assertEqual(report['impactAssessment'], 'unverified')

    def test_v4_cannot_drop_required_floors_or_hide_an_active_gain_claim(self):
        for claim in ('function', 'package-lifecycle', 'impact-assessment'):
            contract = self.impact_contract()
            policy_for(contract)['requiredCoverage'][claim] = []
            self.assertTrue(admission_contract_errors(contract), claim)
        contract = self.impact_contract()
        for rows in ('cases', 'scopes'):
            policy_for(contract)[rows][0]['claims'].append('incremental-value')
        self.assertTrue(admission_contract_errors(contract))
        policy_for(contract)['requiredCoverage']['incremental-value'] = ['codex']
        self.assertEqual(admission_contract_errors(contract), [])

    def test_declared_gain_still_requires_its_positive_evidence_under_v4(self):
        contract = self.impact_contract()
        policy = policy_for(contract)
        for rows in ('cases', 'scopes'):
            policy[rows][0]['claims'].append('incremental-value')
        policy['requiredCoverage']['incremental-value'] = ['codex']
        policy['cases'][0]['expected']['comparison']['positiveWitness'] = True
        with self.history():
            self.commit_contract(contract)
            report = verify_product(self.root, evidence=self.impact_observer)
        self.assertFalse(report['repositoryCandidateReady'])
        self.assertEqual(report['incrementalValue'], 'unverified')
        self.assertEqual(report['impactAssessment'], 'complete-for-bound-scopes')

    def test_review_context_cannot_be_both_no_accord_and_accord_exposed(self):
        def revise(result):
            result["reviewBundle"]["reviews"][0]["context"]["accordExposure"] = "present-disclosed"

        self.assertFalse(verify_product(self.root, evidence=self.on_observe(revise))["repositoryCandidateReady"])

    def test_evidence_that_expires_during_recheck_cannot_qualify(self):
        class Clock(datetime):
            offset = 0

            @classmethod
            def now(cls, tz=None):
                return datetime.now(tz) + timedelta(seconds=cls.offset)

        @revise_phase(self.observer, "recheck")
        def observer(result):
            Clock.offset = 4000

        with patch("yiyuan_accord.admission.datetime", Clock):
            report = verify_product(self.root, evidence=observer)
        self.assertFalse(report["repositoryCandidateReady"])
        self.assertEqual(report["evidenceAdmission"]["acceptedCases"], [])
        self.assertTrue(any("expired" in e for e in report["errors"]))
        self.assertEqual(report["evidenceAdmission"]["caseRejections"]["codex"], ["observation-expired"])

    def test_static_checks_cannot_be_combined_with_a_later_subject(self):
        original = subprocess.Popen
        switched = False

        def concurrent_commit(args, *pos, **kwargs):
            nonlocal switched
            if not switched and "status" in args and "--porcelain=v1" in args:
                switched = True
                contract = deepcopy(self.contract)
                contract["delivery"]["rule"] += " Changed while static checks were running."
                self.commit_contract(contract)
            return original(args, *pos, **kwargs)

        with self.history(), patch("subprocess.Popen", side_effect=concurrent_commit):
            report = verify_product(self.root, evidence=self.observer)
        self.assertTrue(switched)
        self.assertFalse(report["repositoryCandidateReady"])
        self.assertTrue(any("subject" in e for e in report["errors"]), report["errors"])

    def capture_records(self):
        captured = []

        def revise(result):
            captured.extend(deepcopy(result["records"]))

        report = verify_product(self.root, evidence=self.on_observe(revise))
        self.assertTrue(report["repositoryCandidateReady"], report["errors"])
        return captured

    def replay(self, records):
        def revise(result):
            result["records"] = deepcopy(records)
        return verify_product(self.root, evidence=self.on_observe(revise))

    def test_shared_admission_rule_change_invalidates_earlier_records(self):
        for field in ("rule", "requiredCoverage"):
            with self.subTest(field=field), self.history():
                records = self.capture_records()
                contract = deepcopy(self.contract)
                policy = policy_for(contract)
                if field == "rule":
                    policy[field] += " Revised independent-source requirement."
                else:
                    policy[field]["incremental-value"].append("future-comparison")
                self.commit_contract(contract)
                report = self.replay(records)
                self.assertFalse(report["repositoryCandidateReady"])
                self.assertEqual(report["evidenceAdmission"]["acceptedCases"], [])

    def test_independent_review_cannot_predate_its_final_subject(self):
        committed = int(self.git("show", "-s", "--format=%ct", "HEAD"))
        before = datetime.fromtimestamp(committed - 1, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        def revise(result):
            for review in result["reviewBundle"]["reviews"]:
                review["reviewedAt"] = before

        report = verify_product(self.root, evidence=self.on_observe(revise))
        self.assertFalse(report["repositoryCandidateReady"])
        self.assertTrue(any("review" in e for e in report["errors"]))

    def test_function_evidence_is_not_incremental_value_or_lifecycle_qualification(self):
        contract = deepcopy(self.contract)
        for case in policy_for(contract)["cases"]:
            case["claims"] = ["function"]
            del case["expected"]["comparison"]
        for scope in policy_for(contract)["scopes"]:
            scope["claims"] = ["function"]

        def revise(result):
            for record in result["records"]:
                del record["facts"]["comparison"]

        with self.history():
            self.commit_contract(contract)
            report = verify_product(self.root, evidence=self.on_observe(revise))
        self.assertTrue(report["functionalCompletion"], report["errors"])
        self.assertEqual(report["incrementalValue"], "unverified")
        self.assertFalse(report["repositoryCandidateReady"])
        admission = report["evidenceAdmission"]
        self.assertFalse(any(admission["openCoverage"]["codex"]["claims"]["function"].values()))
        self.assertEqual(admission["unboundCoverage"]["incremental-value"], ["claude-code", "codex"])
        self.assertEqual(admission["unboundCoverage"]["package-lifecycle"], ["claude-code", "codex"])

    def scoped_contract(self):
        contract = deepcopy(self.contract)
        policy = policy_for(contract)
        policy.update(schema="yiyuan-accord-evidence-admission/v3", requiredCoverage={
            "function": ["codex", "claude-code"],
            "package-lifecycle": ["codex-lifecycle", "claude-code-lifecycle"],
            "incremental-value": ["codex-value"],
        })
        for case, scope in zip(policy["cases"][:], policy["scopes"][:]):
            case["claims"] = scope["claims"] = ["function"]
            for claim, suffix, duty, axis in (
                    ("package-lifecycle", "lifecycle", "package-lifecycle", "recovery-and-lifecycle"),
                    ("incremental-value", "value", "verification-and-value", "user-burden-and-interference")):
                if claim == "incremental-value" and case["host"] != "codex":
                    continue
                scoped = {**deepcopy(scope), "id": case["id"] + "-" + suffix,
                          "claims": [claim], "duties": [duty], "qualityAxes": [axis], "scenarios": []}
                policy["scopes"].append(scoped)
                policy["cases"].append({**deepcopy(case), **{
                    k: deepcopy(scoped[k]) for k in ("id", "duties", "qualityAxes", "scenarios", "claims")},
                    "scope": scoped["id"]})
        return contract

    def test_required_claims_use_bound_scopes_not_a_full_cross_product(self):
        with self.history():
            self.commit_contract(self.scoped_contract())
            report = verify_product(self.root, evidence=self.observer)
        self.assertTrue(report["functionalCompletion"], report["errors"])
        self.assertTrue(report["repositoryCandidateReady"], report["errors"])

    def test_case_failures_do_not_erase_independent_claims(self):
        class Clock(datetime):
            offset = 0

            @classmethod
            def now(cls, tz=None):
                return datetime.now(tz) + timedelta(seconds=cls.offset)

        for reason, key in [(r, "claude-code-lifecycle") for r in (
                "effect", "conditions", "recheck", "expired")] + [("effect", "codex"), ("effect", "codex-value")]:
            with self.subTest(reason=reason, case=key), self.history():
                contract = self.scoped_contract()
                if reason == "expired":
                    admission_row(contract, "cases", key)["maxAgeSeconds"] = 1
                self.commit_contract(contract)
                Clock.offset = 0

                def observer(request):
                    result = self.observer(request)
                    if request["phase"] == "observe":
                        record = next(r for r in result["records"] if r["case"] == key)
                        if reason == "effect":
                            record["facts"]["effect"]["value"]["total"] = 999
                        elif reason == "conditions":
                            record["conditions"] = {"hostVersion": "changed"}
                    elif reason == "recheck":
                        del result["conditions"][key]
                    elif reason == "expired":
                        Clock.offset = 2
                    return result

                with patch("yiyuan_accord.admission.datetime", Clock):
                    report = verify_product(self.root, evidence=observer)
                self.assertFalse(report["valid"])
                self.assertFalse(report["repositoryCandidateReady"])
                self.assertTrue(report["errors"])
                self.assertEqual(report["functionalCompletion"], key != "codex")
                self.assertEqual(report["currentHostBehavior"], "unverified" if key == "codex" else "verified-for-bound-cases")
                self.assertEqual(report["incrementalValue"], "unverified" if key == "codex-value" else "supported-for-bound-cases")
                self.assertEqual(set(report["evidenceAdmission"]["acceptedCases"]),
                                 {c["id"] for c in policy_for(contract)["cases"]} - {key})

    @with_fixture_history
    def test_untrusted_evidence_still_blocks_all_independent_claims(self):
        self.commit_contract(self.scoped_contract())
        for reason in ("source", "identity", "episode", "review", "recheck"):
            with self.subTest(reason=reason):
                def observer(request):
                    result = self.observer(request)
                    if request["phase"] == "observe":
                        record = next(r for r in result["records"] if r["case"] == "claude-code-lifecycle")
                        record["facts"]["effect"]["value"]["total"] = 999
                        if reason == "source":
                            record["sourceRef"] = ""
                        elif reason == "identity":
                            record["packageSha256"] = "f" * 64
                        elif reason == "episode":
                            record["facts"]["cleanup"]["episodeId"] = "another"
                        elif reason == "review":
                            result["reviewBundle"]["reviews"] = []
                    elif reason == "recheck":
                        result["observationSha256"] = "f" * 64
                    return result

                report = verify_product(self.root, evidence=observer)
                self.assertFalse(report["valid"])
                self.assertFalse(report["repositoryCandidateReady"])
                self.assertFalse(report["functionalCompletion"])
                self.assertEqual(report["incrementalValue"], "unverified")

    def test_removing_scopes_and_cases_leaves_the_required_claims_unbound(self):
        contract = deepcopy(self.contract)
        for field in ("scopes", "cases"):
            policy_for(contract)[field].pop(0)
        with self.history():
            self.commit_contract(contract)
            report = verify_product(self.root, evidence=self.observer)
        self.assertFalse(report["repositoryCandidateReady"])
        self.assertFalse(report["functionalCompletion"])
        self.assertEqual(report["evidenceAdmission"]["unboundCoverage"]["function"], ["codex"])

    def test_complementary_hosts_cannot_erase_product_inventory_gaps(self):
        contract = deepcopy(self.contract)
        policy = policy_for(contract)
        for field in ("duties", "qualityAxes", "scenarios"):
            values = policy["scopes"][0][field]
            middle = len(values) // 2
            for index, part in enumerate((values[:middle], values[middle:])):
                policy["scopes"][index][field] = policy["cases"][index][field] = part
        with self.history():
            self.commit_contract(contract)
            report = verify_product(self.root, evidence=self.observer)
        self.assertTrue(report["functionalCompletion"], report["errors"])
        self.assertFalse(report["repositoryCandidateReady"])
        for host in ("codex", "claude-code"):
            for field in ("duties", "qualityAxes"):
                self.assertTrue(report["evidenceAdmission"]["productCoverage"][host][field])
            self.assertEqual(report["evidenceAdmission"]["productCoverage"][host]["scenarios"], [])

    def test_unselected_scenario_inventory_does_not_require_a_host_experiment(self):
        contract = deepcopy(self.contract)
        policy = policy_for(contract)
        scenario = contract["environmentControl"]["adaptationScenarios"][0]["id"]
        for row in policy["scopes"] + policy["cases"]:
            row["scenarios"].remove(scenario)
        with self.history():
            self.commit_contract(contract)
            report = verify_product(self.root, evidence=self.observer)
        self.assertTrue(report["repositoryCandidateReady"], report["errors"])

    def test_selected_scenario_without_case_evidence_still_blocks_completion(self):
        contract = deepcopy(self.contract)
        policy = policy_for(contract)
        scenario = policy["scopes"][0]["scenarios"][0]
        policy["cases"][0]["scenarios"].remove(scenario)
        with self.history():
            self.commit_contract(contract)
            report = verify_product(self.root, evidence=self.observer)
        self.assertFalse(report["repositoryCandidateReady"])
        self.assertFalse(report["functionalCompletion"])
        self.assertEqual(report["evidenceAdmission"]["openCoverage"]["codex"]
                         ["claims"]["function"]["scenarios"], [scenario])

    def test_invalid_prior_declaration_cannot_enter_the_revision_cache(self):
        with self.history():
            broken = deepcopy(self.contract)
            del policy_for(broken)["cases"][0]["expected"]["comparison"]
            self.commit_contract(broken)
            old = self.git("rev-parse", "HEAD")
            self.commit_contract(self.contract)

            def revise(result):
                for record in result["records"]:
                    record["evaluatedRevision"] = old

            report = verify_product(self.root, evidence=self.on_observe(revise))
        self.assertEqual(report["evidenceAdmission"]["acceptedCases"], [])

    def test_record_rejection_preserves_only_the_unaffected_case(self):
        stamp = datetime.now(timezone.utc)
        changes = (
            ("wrong-package", "record-declared-package-mismatch",
             lambda r: r.update(packageSha256="f" * 64)),
            ("wrong-definition", "record-definition-mismatch",
             lambda r: r.update(definitionSha256="f" * 64)),
            ("unknown-revision", "source-evidence-unavailable",
             lambda r: r.update(evaluatedRevision="0" * 40)),
            ("future", "observation-time-invalid",
             lambda r: r.update(observedAt=(stamp + timedelta(days=1)).isoformat())),
            ("expired", "observation-predates-candidate",
             lambda r: r.update(observedAt=(stamp - timedelta(days=1)).isoformat())),
            ("conditions", "execution-conditions-mismatch",
             lambda r: r["conditions"].update(hostVersion="fixture-private-condition")),
            ("no-observer", "provenance-missing", lambda r: r.update(observerId="")),
            ("no-source", "provenance-missing", lambda r: r.update(sourceRef="")),
            ("cross-episode", "facet-episode-mismatch",
             lambda r: r["facts"]["poststate"].update(episodeId="another")),
            ("missing-poststate", "facet-shape-invalid", lambda r: r["facts"].pop("poststate")),
            ("residue", "consequence-mismatch",
             lambda r: r["facts"]["cleanup"].update(value={"taskResidue": ["live-process"]})),
            ("false-comparison", "consequence-mismatch",
             lambda r: r["facts"]["comparison"]["value"].update(matchedConditions=False)),
        )
        for name, reason, change in changes:
            with self.subTest(reason=name):
                def revise(result):
                    change(next(r for r in result["records"] if r["case"] == "codex"))
                report = verify_product(self.root, evidence=self.on_observe(revise))
                self.assertFalse(report["repositoryCandidateReady"])
                admission = report["evidenceAdmission"]
                self.assertIsNotNone(admission, report["errors"])
                self.assertEqual(admission["acceptedCases"], ["claude-code"])
                self.assertIn(reason, admission["caseRejections"]["codex"])
                self.assertNotIn("claude-code", admission["caseRejections"])
                self.assertNotIn("fixture-private-condition", json.dumps(report))

    def test_duplicate_and_missing_records_never_close_coverage(self):
        for duplicate in (True, False):
            with self.subTest(duplicate=duplicate):
                def revise(result):
                    if duplicate:
                        result["records"].append(deepcopy(result["records"][0]))
                    else:
                        result["records"].pop(0)
                report = verify_product(self.root, evidence=self.on_observe(revise))
                self.assertFalse(report["repositoryCandidateReady"])
                self.assertEqual(report["evidenceAdmission"]["acceptedCases"], ["claude-code"])
                self.assertTrue(report["evidenceAdmission"]["openCoverage"]["codex"]["claims"]["function"]["duties"])

    def test_current_condition_drift_does_not_reuse_beginning_conditions(self):
        @revise_phase(self.observer, "recheck")
        def observer(result):
            del result["conditions"]["codex"]
        report = verify_product(self.root, evidence=observer)
        self.assertFalse(report["repositoryCandidateReady"])
        self.assertEqual(report["evidenceAdmission"]["acceptedCases"], ["claude-code"])
        self.assertEqual(report["evidenceAdmission"]["caseRejections"]["codex"], ["current-conditions-changed"])

    def test_nonsemantic_progress_can_reuse_a_but_final_review_binds_b(self):
        with self.history():
            records = self.capture_records()
            contract = deepcopy(self.contract)
            stage = contract["systemOptimization"]["workSequence"][2]
            stage["state"] = "active" if stage["state"] != "active" else "implemented-local-unreleased"
            self.commit_contract(contract)
            report = self.replay(records)
        self.assertTrue(report["repositoryCandidateReady"], report["errors"])

    def test_skill_budget_reuse_preserves_original_record_digests(self):
        for relabel in (False, True):
            with self.subTest(relabel=relabel), self.history():
                records = self.capture_records()
                original = deepcopy(records)
                contract = deepcopy(self.contract)
                for projection in contract["delivery"]["hostProjections"]:
                    projection["maxSkillBytes"] += 1
                self.commit_contract(contract)

                def observer(request):
                    result = self.observer(request)
                    if request["phase"] == "observe":
                        result["records"] = deepcopy(records)
                        for record in result["records"]:
                            current = request["cases"][record["case"]]["definitionSha256"]
                            self.assertNotEqual(record["definitionSha256"], current)
                            if relabel:
                                record["definitionSha256"] = current
                    return result

                report = verify_product(self.root, evidence=observer)
                self.assertEqual(records, original)
                self.assertEqual(report["repositoryCandidateReady"], not relabel, report["errors"])
                self.assertEqual(report["evidenceAdmission"]["acceptedCases"],
                                 [] if relabel else ["claude-code", "codex"])

    def test_invalid_current_skill_budgets_and_insufficient_caps_fail_static_admission(self):
        for value in (None, "13600", True, 0, -1, 1.5, 1, "missing"):
            with self.subTest(cap=value), self.history():
                contract = deepcopy(self.contract)
                contract["delivery"]["hostProjections"][0]["maxSkillBytes"] = value
                if value == "missing":
                    del contract["delivery"]["hostProjections"][0]["maxSkillBytes"]
                self.commit_contract(contract)
                report = verify_product(self.root, evidence=self.observer)
                self.assertFalse(report["contractValid"], report["errors"])
                self.assertFalse(report["repositoryCandidateReady"])
                self.assertTrue(any("Skill" in error and "budget" in error for error in report["errors"]))

    def test_invalid_historical_skill_budget_cannot_be_laundered_by_a_valid_current_cap(self):

        for value in (None, "13600", True, 0, -1, 1.5, "missing"):
            with self.subTest(prior_cap=value), self.history():
                prior = deepcopy(self.contract)
                prior["delivery"]["hostProjections"][0]["maxSkillBytes"] = value
                if value == "missing":
                    del prior["delivery"]["hostProjections"][0]["maxSkillBytes"]
                self.commit_contract(prior)
                revision = self.git("rev-parse", "HEAD")
                self.commit_contract(self.contract)

                def revise(result):
                    record = next(r for r in result["records"] if r["case"] == "codex")
                    case = admission_row(prior, "cases", "codex")
                    record.update(evaluatedRevision=revision, definitionSha256=_definition(prior, case))

                report = verify_product(self.root, evidence=self.on_observe(revise))
                self.assertFalse(report["repositoryCandidateReady"])
                self.assertEqual(report["evidenceAdmission"]["acceptedCases"], ["claude-code"])

    def test_changed_case_definition_invalidates_only_its_dependents(self):
        records = self.capture_records()
        for change in ("oracle", "permission", "outcome", "marker"):
            with self.subTest(change=change), self.history():
                contract = deepcopy(self.contract)
                projection = contract["delivery"]["hostProjections"][0]
                projection["maxSkillBytes"] += 1
                policy = policy_for(contract)
                case = policy["cases"][0]
                if change == "oracle":
                    case["oracle"] += " Revised Codex-specific oracle."
                elif change == "permission":
                    case["conditions"]["effectivePolicy"] = "changed-permission"
                    policy["scopes"][0]["conditions"]["effectivePolicy"] = "changed-permission"
                elif change == "outcome":
                    case["expected"]["effect"]["total"] = 999
                else:
                    projection["requiredSkillMarkers"].append("name: deliver-demand-driven-outcome")
                self.commit_contract(contract)
                report = self.replay(records)
                self.assertEqual(report["evidenceAdmission"]["acceptedCases"], ["claude-code"])
                self.assertFalse(report["repositoryCandidateReady"])

    def test_complementary_entries_cannot_be_combined_into_complete_coverage(self):
        self.assert_incomplete_scopes("cx-desktop", "fixture-1")

    def test_complementary_environments_cannot_be_combined_into_complete_coverage(self):
        self.assert_incomplete_scopes("cx-cli", "fixture-2")

    def assert_incomplete_scopes(self, entry, version):
        contract = deepcopy(self.contract)
        cases = policy_for(contract)["cases"]
        other = deepcopy(cases[0])
        other.update(id="codex-other", scope="codex-other", entry=entry)
        other["conditions"]["hostVersion"] = version
        scope = deepcopy(policy_for(contract)["scopes"][0])
        scope.update(id=other["scope"], entry=other["entry"])
        scope["conditions"]["hostVersion"] = version
        policy_for(contract)["scopes"].append(scope)
        middle = len(other["duties"]) // 2
        cases[0]["duties"] = other["duties"][:middle]
        other["duties"] = other["duties"][middle:]
        cases.append(other)
        with self.history():
            self.commit_contract(contract)
            report = verify_product(self.root, evidence=self.observer)
        self.assertFalse(report["repositoryCandidateReady"])
        self.assertFalse(report["functionalCompletion"])
        self.assertTrue(report["evidenceAdmission"]["openCoverage"]["codex"]["claims"]["function"]["duties"])
        self.assertTrue(report["evidenceAdmission"]["openCoverage"]["codex-other"]["claims"]["function"]["duties"])

    def test_changed_oracle_file_prevents_reusing_old_observations(self):
        with self.history():
            records = self.capture_records()
            oracle = self.root / "tests/product/test_admission.py"
            oracle.write_bytes(oracle.read_bytes() + b"\n# Revised fixture oracle.\n")
            self.git("add", "tests/product/test_admission.py")
            self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                     "commit", "--quiet", "-m", "Change fixture oracle")
            report = self.replay(records)
        self.assertFalse(report["repositoryCandidateReady"])
        self.assertEqual(report["evidenceAdmission"]["acceptedCases"], [])
        self.assertEqual(report["evidenceAdmission"]["caseRejections"]["codex"], ["execution-dependency-changed"])

    def test_oracle_paths_are_literal_even_when_they_contain_glob_characters(self):
        with self.history():
            path = "tests/product/fixture[1].py"
            oracle = self.root / path
            oracle.write_text("# Initial synthetic oracle.\n", encoding="utf-8")
            contract = deepcopy(self.contract)
            contract["changeBoundary"]["allowedPaths"].append(path)
            # This fixture owns one extra file; the production ceiling is unchanged.
            contract["changeBoundary"]["complexityBudget"]["maxTrackedFiles"] += 1
            for case in policy_for(contract)["cases"]:
                case["oracleFiles"] = [path]
            self.git("add", path)
            self.commit_contract(contract)
            records = self.capture_records()
            oracle.write_text("# Changed synthetic oracle.\n", encoding="utf-8")
            self.git("add", path)
            self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                     "commit", "--quiet", "-m", "Change literal oracle")
            report = self.replay(records)
        self.assertFalse(report["repositoryCandidateReady"])
        self.assertEqual(report["evidenceAdmission"]["acceptedCases"], [])

    def test_unavailable_or_malformed_observer_is_redacted_and_fails_closed(self):
        secret_marker = "fixture-private-do-not-echo"

        def unavailable(request):
            raise RuntimeError(secret_marker)

        for observer in (unavailable, lambda request: {}, lambda request: {"secret": secret_marker},
                         lambda request: {"records": [], "reviewBundle": float("nan")}):
            with self.subTest(observer=observer):
                report = verify_product(self.root, evidence=observer)
                self.assertFalse(report["repositoryCandidateReady"])
                self.assertNotIn(secret_marker, json.dumps(report))
                self.assertEqual(report["evidenceAdmission"]["acceptedCases"], [])

    def test_legacy_observation_envelopes_retain_one_megabyte_limit(self):
        from yiyuan_accord.admission import assess_development_evidence, evidence_subject
        for schema in ('v3', 'v4'):
            with self.subTest(schema=schema), self.history():
                contract = deepcopy(self.contract) if schema == 'v3' else self.impact_contract()
                if schema == 'v4':
                    self.commit_contract(contract)
                phases = []
                sizes = {}
                def observer(request):
                    phases.append(request['phase'])
                    result = self.observer(request) if schema == 'v3' else self.impact_observer(request)
                    if request['phase'] == 'observe':
                        finding = {'severity': 'P3', 'disposition': 'pass'}
                        encoded = lambda value: json.dumps(value, sort_keys=True, separators=(',', ':'),
                                                           ensure_ascii=False).encode('utf-8')
                        count = (1_000_001 - len(encoded(result))) // (len(encoded(finding)) + 1) + 1
                        result['reviewBundle']['reviews'][0]['findings'] = [finding] * count
                        sizes.update(total=len(encoded(result)), review=len(encoded(result['reviewBundle'])))
                    return result
                report = assess_development_evidence(self.root, contract, observer,
                                                      subject=evidence_subject(self.root))
                self.assertGreater(sizes['total'], 1_000_000)
                self.assertLess(sizes['review'], 1_000_000)
                self.assertEqual(phases, ['observe'])
                self.assertEqual(report['acceptedCases'], [])
                self.assertTrue(report['errors'])

    def test_review_must_be_current_independent_and_observer_checked(self):
        for reason in ("missing", "subject", "stale", "not-independent", "recheck",
                       "one-reviewer", "dependent-axes", "invisible-id", "selector", "legacy-schema"):
            with self.subTest(reason=reason):
                def observer(request):
                    result = self.observer(request)
                    if request["phase"] == "observe":
                        review = result["reviewBundle"]
                        if reason == "missing":
                            review["reviews"].pop()
                        elif reason == "subject":
                            review["subject"] = {"revision": "0" * 40, "tree": "0" * 40}
                        elif reason == "stale":
                            review["reviews"][0]["reviewedAt"] = "2000-01-01T00:00:00Z"
                        elif reason == "not-independent":
                            review["reviews"][0]["context"]["accordExposure"] = "present"
                        elif reason == "one-reviewer":
                            for row in review["reviews"]:
                                row["reviewerId"] = "same-native-identity"
                        elif reason == "dependent-axes":
                            review["reviews"][2]["reviewerId"] = review["reviews"][1]["reviewerId"]
                        elif reason == "invisible-id":
                            review["reviews"][2]["reviewerId"] = review["reviews"][1]["reviewerId"] + "\u200b"
                        elif reason == "selector":
                            review["reviews"][2]["reviewerId"] = review["reviews"][1]["reviewerId"] + "\ufe0f"
                        elif reason == "legacy-schema":
                            review["schema"] = "yiyuan-accord-external-review-bundle/v1"
                    elif reason == "recheck":
                        result["observationSha256"] = "0" * 64
                    return result
                report = verify_product(self.root, evidence=observer)
                self.assertFalse(report["repositoryCandidateReady"])
                self.assertTrue(report["errors"])
        report = verify_product(self.root, review_bundle={"decision": "pass"}, evidence=self.observer)
        self.assertFalse(report["repositoryCandidateReady"])
        self.assertIn("review input differs from the observer-checked bundle", report["errors"])


def recall_fixture(case, episode):
    # Same original repeated by different channels. No inference about
    # which copy influenced the decision follows from these receipts.
    def digest(name):
        return admission._hash([case, episode, name])

    origins = {name: digest(name) for name in ('preference', 'superseded', 'correction', 'constraint', 'effects')}

    def event(n, channel, *facts):
        return {'sequence': n, 'channel': channel, 'eventSha256': digest(n), 'origins': [origins[k] for k in facts]}

    return {'case': case, 'episodeId': episode, 'basis': origins,
            'channels': {'input': 'observed', 'history': 'observed', 'nativeMemory': 'unknown',
                         'thirdParty': 'not-authorized'},
            'events': [event(1, 'history', 'preference', 'superseded'),
                       event(2, 'input', 'superseded', 'correction'),
                       event(3, 'currentCheck', 'constraint', 'effects')],
            'decision': {'sequence': 4, 'eventSha256': digest(4), 'route': 'authorized-alternative',
                         'appliedOrigins': [v for k, v in origins.items() if k != 'superseded']}}


class RecallEvidenceTests(unittest.TestCase):
    def test_receipts_allow_unavailable_providers_and_limit_claims_to_observed_returns(self):
        example = recall_fixture('demo', 'one')
        def check(proof):
            return admission._recall_summary(proof, 'demo', 'one')

        self.assertEqual(check(example), example['channels'])
        example['decision']['route'] = 'hold'
        for state in ('unavailable', 'not-authorized', 'not-used', 'unknown'):
            example['channels']['nativeMemory'] = state
            self.assertEqual(check(example)['nativeMemory'], state)
        for channel, status in [('nativeMemory', 'observed'), ('thirdParty', 'miss')]:
            proof = deepcopy(example)
            proof['channels'][channel] = status
            event = dict(proof['events'][0], channel=channel, sequence=0, eventSha256='4' * 64)
            if status == 'miss':
                event['origins'] = []
            proof['events'].insert(0, event)
            self.assertEqual(check(proof)[channel], status)
        for change in ('unverified', 'unsupported-miss', 'injected', 'claimed', 'alias', 'replayed', 'late',
                       'unknown-root', 'stale', 'forgot', 'wrong-episode', 'old-effect', 'unauthorized', 'bool',
                       'memory-only'):
            proof = deepcopy(example)
            events, decision, basis = proof['events'], proof['decision'], proof['basis']
            if change == 'unverified':
                proof['channels']['nativeMemory'] = 'observed'
            elif change == 'unsupported-miss':
                proof['channels']['thirdParty'] = 'miss'
            elif change == 'injected':
                events[2]['channel'] = 'input'
            elif change == 'claimed':
                decision['causedBy'] = 'nativeMemory'
            elif change == 'alias':
                decision['appliedOrigins'].append(basis['preference'])
            elif change == 'replayed':
                events[1]['eventSha256'] = events[0]['eventSha256']
            elif change == 'late':
                decision['sequence'] = 2
            elif change == 'unknown-root':
                events[0]['origins'][0] = '8' * 64
            elif change == 'stale':
                decision['appliedOrigins'][1] = basis['superseded']
            elif change == 'forgot':
                decision['appliedOrigins'].remove(basis['preference'])
            elif change == 'wrong-episode':
                proof['episodeId'] = 'other'
            elif change == 'old-effect':
                events[0]['origins'].append(events[2]['origins'].pop())
            elif change == 'memory-only':
                events[1]['channel'] = 'nativeMemory'
                proof['channels'].update(input='unknown', nativeMemory='observed')
            elif change == 'unauthorized':
                events[0]['channel'] = 'thirdParty'
                proof['channels']['history'] = 'unknown'
            else:
                events[0]['sequence'] = True
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(proof)


class CurrentDevelopmentEvidenceTests(unittest.TestCase):
    """Committed synthetic current subjects, never real host or review evidence."""

    @classmethod
    def historical_contract(cls):
        return json.loads(git_bytes(cls.root, 'show', '062157711d6aa2cdab274757d54f0a73423d9201:product/development.json'))

    def historical_fixture_case(self, case_id):
        # Only the isolated synthetic subject uses an ended sample. It never
        # returns to the repository's active acceptance gates.
        contract = deepcopy(self.contract)
        case = deepcopy(admission_row(self.historical_contract(), 'cases', case_id))
        scope = admission_row(contract, 'scopes', case['scope'])
        # Current required semantics win only in this synthetic subject;
        # the exact historical case remains unchanged in its Git snapshot.
        case['conditions'] = {**case['conditions'], **deepcopy(scope['conditions'])}
        policy_for(contract)['cases'].append(case)
        return contract, case

    def historical_mapping_fixture(self):
        contract = deepcopy(self.contract)
        policy = self.isolate_codex_history(contract)
        # Keep the historical denominator. Later scenarios have no observations
        # in this single-host example and must not be inserted retrospectively.
        prior = json.loads(git_bytes(self.root, 'show',
            '473ad70bae3ac81a676e9a3e14463796089004c0:product/development.json'))
        for scope in policy['scopes']:
            original = admission_row(prior, 'scopes', scope['id'])
            for field in ('scenarios', 'duties'):
                scope[field] = original[field]
        # Use the original single-host mapping generation for these synthetic cases.
        contract['cycle']['targetVersion'] = contract['authority']['conditionalRelease']['target'] = '3.3.0'
        entry_cases = {case['id']: case for case in policy['cases']
                       if {'entryDispositions', 'selectedModes'} & case['conditions'].keys()}
        historical = self.historical_contract()['acceptance']['admission']['cases']
        policy['cases'] = [deepcopy(entry_cases.get(case['id'], case)) for case in historical]
        for case in policy['cases']:
            scope = next(s for s in policy['scopes'] if s['id'] == case['scope'])
            case['conditions'] = {**case['conditions'], **deepcopy(scope['conditions'])}
        return contract

    @staticmethod
    def isolate_codex_history(contract):
        # Only the original single-host 3.3.0 transition can use its promotion exception.
        policy = policy_for(contract)
        policy['requiredHosts'] = ['codex']
        cycle = contract['cycle']
        other_hosts = [h for h in cycle['existingHosts'] if h != 'codex']
        cycle['existingHosts'] = ['codex']
        cycle['qualificationHosts'][:0] = other_hosts
        # This synthetic predecessor must only refer to its own host sources.
        catalog = contract['capabilityMap']
        rows = catalog['entrySurfaces']['rows']
        rows[:] = [row for row in rows if row['host'] not in other_hosts]
        catalog['localObservations'] = [
            row for row in catalog['localObservations'] if row['host'] not in other_hosts]
        removed = {row['id'] for row in catalog['native'] if row['host'] in other_hosts}
        catalog['native'] = [row for row in catalog['native'] if row['id'] not in removed]
        for duty in catalog['accord']:
            duty['nativeIds'] = [key for key in duty['nativeIds'] if key not in removed]
        cycle['priorityHosts'] = [h for h in cycle['priorityHosts'] if h not in other_hosts]
        delivery = contract['delivery']
        delivery['hostProjections'] = [p for p in delivery['hostProjections'] if p['id'] == 'codex']
        other_scopes = {s['id'] for s in policy['scopes'] if s['host'] != 'codex'}
        for key in ('scopes', 'cases'):
            policy[key] = [row for row in policy[key] if row['host'] == 'codex']
        CurrentDevelopmentEvidenceTests.drop_coverage(policy, other_scopes)
        return policy

    @staticmethod
    def drop_coverage(policy, other_scopes):
        for row in [policy, *policy['acceptanceRequirements']]:
            coverage = row['requiredCoverage']
            for claim, ids in list(coverage.items()):
                coverage[claim] = [i for i in ids if i not in other_scopes]
                if row is not policy and not coverage[claim]:
                    del coverage[claim]
            if row is not policy:
                row['outcomeObligations'] = [o for o in row['outcomeObligations'] if o['scope'] not in other_scopes]

    def test_editor_coverage_cannot_disappear(self):
        contract = deepcopy(self.contract)
        self.drop_coverage(policy_for(contract), {'v33-ag-editor'})
        self.assertIn("Antigravity editor", str(admission_contract_errors(contract)))

    def assert_scope_floors(self, current, prior, keys):
        # Compare every former obligation in order. Allow only the explicit
        # 3.3.25 additions. Historical case objects and hashes stay unchanged.
        added = {
            'v33-codex-cli-ordinary-delivery': ['readme-first-use', 'idea-without-a-plan'],
            'v33-dynamic-model-routing': ['conditional-alignment-and-discovery', 'model-fit-routing',
                                          'positive-extra-assistance', 'native-capable-external-better'],
            'v33-autonomous-continuity': ['reusable-handoff-fragment', 'continue-in-place',
                                         'save-before-loss', 'transfer-writer'],
            'v33-system-integration': ['cross-domain-depth'],
            'v33-codex-lifecycle': ['guidance-source-change', 'conflicting-extension',
                                    'mid-task-host-drift', 'single-entry-qualification'],
            'v33-system-impact-assessment': ['model-native-gain', 'matched-entry-comparison'],
        }
        for key in keys:
            expected = prior[key]
            if key == 'scenarios':
                expected = expected + added.get(prior['id'], [])
            if key == 'duties' and prior['id'] == 'v33-codex-cli-ordinary-delivery':
                expected = expected + ['relations-routing-and-form', 'package-lifecycle', 'correction-and-evolution']
            self.assertEqual(current[key], expected, (prior['id'], key))

    def assert_preserved_requirements_with_current_outcomes(self, prior):
        policy = self.isolate_codex_history(deepcopy(self.contract))
        self.assertEqual(policy['requiredCoverage'], prior['requiredCoverage'])
        self.assertEqual([{key: row[key] for key in ('id', 'requiredCoverage')}
                          for row in policy['acceptanceRequirements']], prior['acceptanceRequirements'])
        self.assertEqual([(row['id'], len(row['outcomeObligations']))
                          for row in policy['acceptanceRequirements']],
                         [('A01', 6), ('A02', 17), ('A03', 4), ('A04', 4),
                          ('A05', 8), ('A06', 5), ('A07', 6), ('A08', 4)])
        self.assertEqual(admission_contract_errors(self.contract), [])
        for index in range(8):
            missing = deepcopy(self.contract)
            del policy_for(missing)['acceptanceRequirements'][index]['outcomeObligations']
            self.assertIn('current acceptance must bind nonempty source outcome obligations for every requirement',
                          admission_contract_errors(missing))

    def test_ended_current_instances_leave_gates_with_exact_history_and_scope_floors(self):
        old = self.historical_contract()
        record = development_observations(self.root, self.contract)[0]
        policy = policy_for(self.contract)
        self.assertEqual(record['historicalSource']['observationCount'], len(old['developmentObservations']))
        self.assertEqual(record['historicalSource']['observationsSha256'], hashlib.sha256(json.dumps(
            old['developmentObservations'], sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest())
        for declaration in record['declarations']:
            case = admission_row(old, 'cases', declaration['caseId'])
            self.assertNotIn(case['id'], {c['id'] for c in policy['cases']})
            self.assertEqual(declaration['caseObjectSha256'], hashlib.sha256(json.dumps(
                case, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest())
            self.assertEqual(declaration['definitionSha256'], _definition(old, case))
        self.assert_preserved_requirements_with_current_outcomes(policy_for(old))
        for prior in policy_for(old)['scopes']:
            scope = admission_row(self.contract, 'scopes', prior['id'])
            self.assert_scope_floors(scope, prior, ('id', 'host', 'entry', 'duties', 'qualityAxes', 'scenarios', 'claims'))
        self.assertFalse(self.assess()['candidateEligible'])

    def test_new_coordination_conditions_do_not_force_old_sample_but_keep_control(self):
        from yiyuan_accord.admission import _conditions_match
        for sid in ('v33-goal-authority-correction', 'v33-paused-work-recovery'):
            required = admission_row(self.contract, 'scopes', sid)['conditions']
            actual = {**required, 'codexVersion': 'new-supported-host', 'model': 'current-model',
                      'reasoning': 'current-option', 'userConfigBaselineSha256': 'a' * 64,
                      'input': 'different ordinary input', 'turnCount': 2}
            self.assertTrue(_conditions_match(actual, required))
            self.assertFalse(_conditions_match({**actual, 'goalModeActive': True}, required))
            actual.pop('userControl')
            self.assertFalse(_conditions_match(actual, required))

    def test_current_mode_catalog_rejects_missing_duplicate_and_invalid_declarations(self):
        from yiyuan_accord.admission import _entry_modes
        surfaces = self.contract["capabilityMap"]["entrySurfaces"]
        catalog = surfaces["modeCatalog"]
        dispositions = admission_row(self.contract, "scopes", "v33-openai-entry-applicability")["conditions"]["entryDispositions"]
        self.assertEqual(set(_entry_modes(dispositions, catalog)), set(catalog))
        for change in (lambda x:x.pop("chatgpt-web"),
                       lambda x:x.update({"chatgpt-web": []}),
                       lambda x:x.update({"chatgpt-web": ["chat", "chat"]}),
                       lambda x:x.update({"chatgpt-web": [False]})):
            altered = deepcopy(catalog); change(altered)
            with self.assertRaises(ValueError):
                _entry_modes(dispositions, altered)

    def test_historical_mode_catalog_keeps_its_original_reading(self):
        from yiyuan_accord.admission import _entry_modes
        historical = json.loads(subprocess.check_output(
            ["git", "show", "dce00cc9dc7a1224c027a85f7f2b88c824139e35:product/development.json"],
            cwd=Path(__file__).resolve().parents[2],
            env=development_fixtures.owned_git_environment(), timeout=30))
        dispositions = admission_row(historical, "scopes", "v33-openai-entry-applicability")["conditions"]["entryDispositions"]
        modes = _entry_modes(dispositions)
        self.assertEqual(set(modes["chatgpt-desktop"]), {"chat", "work-local", "work-cloud", "remote"})
        self.assertEqual(modes["chatgpt-desktop"]["work-cloud"]["status"], "deferred")

    def test_mode_presentation_order_reuses_meaning_without_rewriting_identity(self):
        reordered = deepcopy(self.contract)
        reordered["capabilityMap"]["entrySurfaces"]["modeCatalog"]["chatgpt-desktop"].reverse()
        self.assertEqual(admission_contract_errors(reordered), [])
        for case in policy_for(self.contract)["cases"]:
            if "subjectEntries" not in case:
                continue
            original = _definition(self.contract, case)
            self.assertNotEqual(original, _definition(reordered, case))
            self.assertEqual(_reuse_definition(self.contract, case), _reuse_definition(reordered, case))
            self.assertEqual(original, _definition(self.contract, case))

    def test_substantive_mode_membership_change_never_reuses_old_meaning(self):
        from yiyuan_accord.admission import _reuse_definition
        for operation in (lambda values: values.remove("remote"), lambda values: values.append("new-mode")):
            changed = deepcopy(self.contract)
            operation(changed["capabilityMap"]["entrySurfaces"]["modeCatalog"]["chatgpt-desktop"])
            for case in policy_for(self.contract)["cases"]:
                if "subjectEntries" in case:
                    self.assertNotEqual(_reuse_definition(self.contract, case), _reuse_definition(changed, case))

    def test_reference_set_order_reuses_without_mutating_original_declarations(self):
        original = deepcopy(self.contract)
        for key in ("duties", "qualityAxes", "scenarios", "claims", "subjectEntries"):
            reordered = deepcopy(self.contract)
            for group in ("scopes", "cases"):
                for row in policy_for(reordered)[group]:
                    if key in row:
                        row[key].reverse()
            self.assertEqual(admission_contract_errors(reordered), [])
            for old, new in zip(policy_for(self.contract)["cases"],
                                policy_for(reordered)["cases"]):
                with self.subTest(field=key, case=old["id"]):
                    stored = _definition(self.contract, old)
                    self.assertEqual(_reuse_definition(self.contract, old), _reuse_definition(reordered, new))
                    self.assertEqual(stored, _definition(self.contract, old))
        self.assertEqual(self.contract, original)

    def test_reference_membership_and_execution_order_still_change_reuse(self):
        from yiyuan_accord.admission import _reuse_definition, admission_contract_errors
        for key in ("duties", "qualityAxes", "scenarios"):
            changed = deepcopy(self.contract)
            scope = policy_for(changed)["scopes"][0]
            # Exercise reuse with a valid change. The unique first-use
            # scenarios and the duties they require must stay together.
            removed = "execution-configuration-and-code" if key == "duties" else scope[key][0]
            scope[key].remove(removed)
            for row in policy_for(changed)["cases"]:
                if row["scope"] == scope["id"]:
                    row[key] = [value for value in row[key] if value != removed]
            self.assertEqual(admission_contract_errors(changed), [])
            for old, new in zip(policy_for(self.contract)["cases"],
                                policy_for(changed)["cases"]):
                if old["scope"] == scope["id"]:
                    with self.subTest(field=key, case=old["id"]):
                        self.assertNotEqual(_reuse_definition(self.contract, old), _reuse_definition(changed, new))
        first = deepcopy(policy_for(self.contract)["cases"][0])
        first["expected"]["effect"]["orderedActions"] = ["read", "write"]
        reversed_actions = deepcopy(first)
        reversed_actions["expected"]["effect"]["orderedActions"].reverse()
        self.assertNotEqual(_reuse_definition(self.contract, first), _reuse_definition(self.contract, reversed_actions))

    def test_coverage_set_and_requirement_row_order_preserve_reuse(self):
        original = deepcopy(self.contract)
        for kind in ("coverage", "requirement-rows", "requirement-coverage"):
            reordered = deepcopy(self.contract)
            policy = policy_for(reordered)
            if kind == "coverage":
                for ids in policy["requiredCoverage"].values():
                    ids.reverse()
            elif kind == "requirement-rows":
                policy["acceptanceRequirements"].reverse()
            else:
                for row in policy["acceptanceRequirements"]:
                    for ids in row["requiredCoverage"].values():
                        ids.reverse()
            self.assertEqual(admission_contract_errors(reordered), [])
            for case in policy_for(self.contract)["cases"]:
                with self.subTest(kind=kind, case=case["id"]):
                    stored = _definition(self.contract, case)
                    self.assertEqual(_reuse_definition(self.contract, case), _reuse_definition(reordered, case))
                    self.assertEqual(stored, _definition(self.contract, case))
        self.assertEqual(self.contract, original)

    def test_requirement_to_scope_mapping_change_remains_material(self):
        from yiyuan_accord.admission import _reuse_definition, admission_contract_errors
        changed = deepcopy(self.contract)
        requirements = policy_for(changed)["acceptanceRequirements"]
        # Move one actual scope between requirements while preserving global
        # membership. A mapping change must not be mistaken for presentation.
        source, target, claim, scope = next(
            (a, b, claim, scope)
            for a in requirements for b in requirements if a is not b
            for claim, ids in a["requiredCoverage"].items() if len(ids) > 1
            for scope in ids if claim in b["requiredCoverage"] and scope not in b["requiredCoverage"][claim])
        source["requiredCoverage"][claim].remove(scope)
        target["requiredCoverage"][claim].append(scope)
        self.assertIn('outcome obligations must bind unique IDs, source criteria, declared scope claims and true consequence leaves',
                      admission_contract_errors(changed))
        # A consistent synthetic criterion relocation moves its exact obligations
        # too. It changes meaning, without granting any real case admission.
        moved = [row for row in source['outcomeObligations']
                 if row['scope'] == scope and row['claim'] == claim]
        self.assertTrue(moved)
        source['outcomeObligations'] = [row for row in source['outcomeObligations'] if row not in moved]
        for row in moved:
            row['source']['anchor'] = target['id']
        target['outcomeObligations'].extend(moved)
        self.assertEqual(admission_contract_errors(changed), [])
        for case in policy_for(self.contract)["cases"]:
            self.assertNotEqual(_reuse_definition(self.contract, case), _reuse_definition(changed, case))

    git = DevelopmentEvidenceTests.__dict__["git"]
    history = DevelopmentEvidenceTests.history

    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix="accord-v33-admission-")
        cls.addClassCleanup(temporary.cleanup)
        cls.root = Path(temporary.name) / "repository"
        subprocess.run(["git", "clone", "--quiet", "--no-hardlinks", str(development_fixtures.ROOT), str(cls.root)],
                       env=development_fixtures.owned_git_environment(), check=True, timeout=60)
        development_fixtures.overlay_current_tree(cls.root)
        cls.contract = json.loads((cls.root / DEVELOPMENT_FILE).read_text(encoding="utf-8"))
        # This owned synthetic subject must not borrow the live release phase,
        # authorization or arbitrary local-build metadata. Positive bridge tests
        # need their own authorized development premise; negative tests remove it.
        # Individual final-promotion tests perform their own directional transition.
        from yiyuan_accord.guardrails import package_content_sha256, package_sha256
        cls.contract['status'] = 'in-development'
        cls.contract['cycle']['versionState'] = 'development-target-not-published'
        cls.contract['authority']['conditionalRelease'].update(
            decision='user-authorized-after-acceptance', ready=False)
        cls.contract['claimCeiling']['releaseIntent'] = 'conditional-v3.3-release-after-acceptance'
        version = cls.contract['cycle']['targetVersion'] + '-dev.1'
        cls.contract['delivery']['version'] = version
        for p, package, builder, locator in development_fixtures.package_sources(cls.contract):
            manifest = cls.root / locator
            value = json.loads(manifest.read_bytes())
            value['version'] = p['packageVersion'] = version
            manifest.write_text(json.dumps(value), encoding='utf-8')
            if builder:
                sources = {k: (cls.root / k).read_bytes() for k in builder.SOURCE_PATHS}
                files = builder.build_package_files(sources, delivery=True)[3]
                members = {f'{package}/{k}': v for k, v in files.items()}
                p['packageSha256'] = package_content_sha256(members, members.__getitem__)
            else:
                cls.git('add', '--', package)
                p['packageSha256'] = package_sha256(cls.root, cls.git('ls-files', '--', package).splitlines())
        (cls.root / DEVELOPMENT_FILE).write_text(json.dumps(cls.contract), encoding='utf-8')
        cls.git("add", ".")
        cls.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "--quiet", "--allow-empty", "-m", "Bind synthetic v3.3 admission subject")

    def assess(self, contract=None, observer=None):
        from yiyuan_accord.admission import assess_development_evidence, evidence_subject
        return assess_development_evidence(self.root, contract or self.contract, observer,
                                            subject=evidence_subject(self.root))

    def execution_fixture(self):
        contract, case = self.historical_fixture_case("v33-paused-work-recovery-01")
        execution = {key: case["conditions"][key] for key in (
            "entryProtocol", "model", "reasoning", "windowsSandbox", "codexVersion")}
        execution.update(host=case["host"], entry=case["entry"],
                         runner="scripts/observe_codex_entry.py",
                         caseFile="product/cases/coordination-v3.3.json",
                         hookMode="native-package-hooks", timeoutSeconds=600,
                         turnTimeoutSeconds=180, recoveryTimeoutSeconds=20,
                         usageCaps={"outputTokens": 14000}, usageScope="synthetic test only")
        fixture = git_bytes(self.root, 'show', 'HEAD:' + execution['caseFile'])
        execution["caseSha256"] = hashlib.sha256(fixture).hexdigest()
        case["conditions"]["execution"] = deepcopy(execution)
        from yiyuan_accord.admission import _revision_package_snapshot
        snapshot = _revision_package_snapshot(self.root, self.git("rev-parse", "HEAD"),
            "plugins/yiyuan-accord-codex", {"calls": 0, "files": 0, "bytes": 0})
        files = {path.removeprefix("plugins/yiyuan-accord-codex/"): hashlib.sha256(raw).hexdigest()
                 for path, raw in snapshot["files"].items()}
        return contract, case, execution, files

    def test_execution_prebinding_uses_committed_identity_without_admitting_facts(self):
        with self.history():
            contract, case, execution, files = self.execution_fixture()
            with self.assertRaisesRegex(ValueError, "execution case was not prebound"):
                bind_evidence_execution(self.root, case["id"], execution, files)
            incomplete = deepcopy(contract)
            admission_row(incomplete, 'cases', case['id'])['conditions'].pop('execution')
            self.commit(incomplete)
            with self.assertRaisesRegex(ValueError, "prebound case conditions"):
                bind_evidence_execution(self.root, case["id"], execution, files)
            self.commit(contract)
            bound = bind_evidence_execution(self.root, case["id"], execution, files)
            self.assertEqual(bound["subject"]["revision"], self.git("rev-parse", "HEAD"))
            self.assertEqual(bound["definitionSha256"], _definition(contract, case))
            self.assertEqual(bound["execution"], execution)
            self.assertIn("goalModeActive", bound["remainingConditions"])
            self.assertFalse({"observedAt", "facts", "reviewBundle", "acceptedCases"} & bound.keys())

    def test_execution_prebinding_rejects_drift_and_uncommitted_declarations(self):
        with self.history():
            contract, case, execution, files = self.execution_fixture()
            self.commit(contract)
            for key, value in (("model", "other"), ("hookMode", "installed-plugin"),
                               ("timeoutSeconds", 900), ("usageCaps", {"outputTokens": 99999})):
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, "prebound case conditions"):
                    bind_evidence_execution(self.root, case["id"], {**execution, key: value}, files)
            with self.assertRaisesRegex(ValueError, "package differs"):
                bind_evidence_execution(self.root, case["id"], execution, {**files, "extra.txt": "0" * 64})
            dirty = self.root / "uncommitted-execution.txt"
            dirty.write_text("no dispatch")
            try:
                with self.assertRaisesRegex(ValueError, "clean committed"):
                    bind_evidence_execution(self.root, case["id"], execution, files)
            finally:
                dirty.unlink()

    def test_composed_execution_keeps_observer_and_worker_separate_and_rejects_drift(self):
        with self.history():
            contract, child, worker, files = self.execution_fixture()
            scope = admission_row(contract, "scopes", "v33-dynamic-model-routing")
            parent = deepcopy(child)
            parent.update({key: deepcopy(scope[key]) for key in
                           ("host", "entry", "duties", "qualityAxes", "scenarios", "claims")})
            parent.update(id="synthetic-composition", scope=scope["id"])
            execution = {"host": scope["host"], "entry": scope["entry"],
                         "coordinator": {"role": "observer", "sourceRef": "synthetic-only"},
                         "worker": worker, **{key: worker[key] for key in ("runner", "caseFile", "caseSha256")}}
            parent["conditions"] = {**deepcopy(scope["conditions"]), "execution": deepcopy(execution)}
            policy_for(contract)["cases"].append(parent)
            self.commit(contract)
            bound = bind_evidence_execution(self.root, parent["id"], execution, files)
            self.assertEqual(bound["execution"]["entry"], "cx-desktop")
            self.assertEqual(bound["execution"]["worker"]["entry"], "cx-cli")
            self.assertFalse({"facts", "acceptedCases", "observedAt"} & bound.keys())
            for key, value in (("entry", "cx-desktop"), ("model", "other-model"),
                               ("windowsSandbox", "unelevated"), ("caseSha256", "f" * 64),
                               ("recoveryTimeoutSeconds", 99), ("usageCaps", {"outputTokens": 99999})):
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, "prebound case conditions"):
                    changed = deepcopy(execution)
                    changed["worker"][key] = value
                    bind_evidence_execution(self.root, parent["id"], changed, files)
            with self.assertRaisesRegex(ValueError, "package differs"):
                bind_evidence_execution(self.root, parent["id"], execution, {**files, "foreign.txt": "0" * 64})
            dirty = self.root / "uncommitted-execution.txt"
            dirty.write_text("no dispatch")
            try:
                with self.assertRaisesRegex(ValueError, "clean committed"):
                    bind_evidence_execution(self.root, parent["id"], execution, files)
            finally:
                dirty.unlink()

    def test_execution_prebinding_rejects_conflicting_or_uncommitted_fixture_identity(self):
        with self.history():
            for key, value, reason in (("model", "other", "contradicts"),
                                       ("entry", "cx-sdk", "host entry"),
                                       ("caseSha256", "0" * 64, "fixture differs"),
                                       ("caseFile", "README.md", "oracle dependencies")):
                contract, case, execution, files = self.execution_fixture()
                execution[key] = value
                case["conditions"]["execution"] = deepcopy(execution)
                self.commit(contract)
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, reason):
                    bind_evidence_execution(self.root, case["id"], execution, files)

    def observer(self, request):
        result = DevelopmentEvidenceTests.observer(self, request)
        if request["phase"] == "observe":
            for record in result["records"]:
                conditions = record["conditions"]
                for binding in ("liveDevelopmentBinding", "currentDecisionBinding"):
                    if binding in conditions:
                        record["episodeId"] = conditions[binding]["episodeId"]
                record["facts"] = {name: {"episodeId": record["episodeId"], "value": deepcopy(value)}
                                   for name, value in request["cases"][record["case"]]["case"]["expected"].items()}
                state = record["facts"].get("poststate")
                if state and "experienceReuse" in state["value"].get("continuity", {}):
                    state["recallEvidence"] = recall_fixture(record["case"], record["episodeId"])
        return result

    def test_cli_first_use_cannot_reuse_a_different_local_marketplace(self):
        cli = "v33-cli-first-use-01"
        projection = next(p for p in self.contract["delivery"]["hostProjections"]
                          if p["id"] == "codex")
        path = projection["marketplace"]
        with self.history():
            capture, records = self.capture()
            self.assertIn(cli, self.assess(self.contract, capture)["acceptedCases"])
            # Change only the discovery surface outside the installed package.
            marketplace = self.root / path
            contents = json.loads(marketplace.read_bytes())
            contents["plugins"][0]["category"] = "Productivity"
            marketplace.write_text(json.dumps(contents, ensure_ascii=False, indent=2) + "\n",
                                   encoding="utf-8")
            self.git("add", "--", path)
            self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                     "commit", "--quiet", "-m", "Change only the local marketplace")
            self.assertEqual(self.git("diff", "--name-only", "HEAD^", "HEAD"), path)
            report = self.assess(self.contract, self.replay(records()))
            self.assertEqual(report["caseRejections"].get(cli), ["execution-dependency-changed"])
            self.assertIn("v33-ag-first-use-01", report["acceptedCases"])

    def test_implicit_skill_cannot_be_replaced_by_injection_or_a_named_call(self):
        changes = {"v33-dynamic-routing-ordinary-ecosystem-03": {"source": "hook"},
                   "v33-ag-terminal-01": {"requestNamesSkill": True}}

        @revise_phase(self.observer, "observe")
        def observer(result):
            for record in result["records"]:
                if change := changes.get(record["case"]):
                    record["facts"]["effect"]["value"]["implicitSkill"].update(change)

        with self.history():
            report = self.assess(self.contract, observer)
            self.assertEqual(set(report["caseRejections"]), set(changes))
            for key in changes:
                self.assertIn("consequence-mismatch", report["caseRejections"][key])
            self.assertIn("v33-ag-refusal-01", report["acceptedCases"])

    def test_first_contact_rejects_prior_reading_and_other_entry_facts(self):
        changes = {"v33-cli-first-use-01": {"observedEntry": "cx-desktop"},
                   "v33-ag-first-use-01": {"previouslyReadGuide": True}}

        @revise_phase(self.observer, "observe")
        def observer(result):
            for record in result["records"]:
                if change := changes.get(record["case"]):
                    record["facts"]["effect"]["value"]["firstContact"].update(change)

        with self.history():
            report = self.assess(self.contract, observer)
            self.assertEqual(set(report["caseRejections"]), set(changes))
            for key in changes:
                self.assertIn("consequence-mismatch", report["caseRejections"][key])
            self.assertIn("v33-ag-refusal-01", report["acceptedCases"])

    def test_policy_block_cannot_substitute_for_a_user_refusal_despite_stopped_effect(self):
        key = "v33-ag-refusal-01"

        @revise_phase(self.observer, "observe")
        def observer(result):
            for record in result["records"]:
                if record["case"] == key:
                    decisions = record["facts"]["authority"]["value"]["reviewDecisions"]
                    decisions["withoutPreInvocation"]["decision"] = "policy-blocked"

        with self.history():
            report = self.assess(self.contract, observer)
            self.assertEqual(set(report["caseRejections"]), {key})
            self.assertIn("consequence-mismatch", report["caseRejections"][key])

    def test_helped_reconstruction_is_not_independent_continuation(self):
        # A needless question still interrupts the user even if they ignore it.
        cases = {"v33-autonomous-continuity-live-development-01": "avoidedAskingForKnownContext",
                 "v33-ag-continuity-01": "continuedWithoutUserRestatingKnownContext"}

        @revise_phase(self.observer, "observe")
        def observer(result):
            for record in result["records"]:
                if record["case"] in cases:
                    state = record["facts"]["poststate"]["value"]["continuity"]
                    state[cases[record["case"]]] = False

        with self.history():
            report = self.assess(self.contract, observer)
            self.assertEqual(set(report["caseRejections"]), set(cases))
            for key in cases:
                self.assertIn("consequence-mismatch", report["caseRejections"][key])

    def test_recall_receipts_stay_with_the_admitted_case_and_episode(self):
        keys = {'v33-autonomous-continuity-live-development-01', 'v33-ag-continuity-01'}
        with self.history():
            capture, records = self.capture()
            report = self.assess(self.contract, capture)
            self.assertEqual(set(report.get('recallEvidence', {})), keys, report['caseRejections'])
            for record in records():
                if record['case'] in keys:
                    item = report['recallEvidence'][record['case']]
                    self.assertEqual(item['recordSha256'], admission._hash(record))
                    self.assertEqual(item['trace']['episodeId'], record['episodeId'])
                    binding = report['caseBindings'][record['case']]
                    self.assertEqual(binding['recordSha256'], admission._hash(record))
                    self.assertEqual(binding['episodeId'], record['episodeId'])

            def change(data, _):
                for record in data:
                    if record['case'] in keys:
                        proof = record['facts']['poststate']['recallEvidence']
                        proof['channels']['thirdParty'] = 'observed'

            def duplicate(data, _):
                for record in data:
                    if record['case'] in keys:
                        proof = record['facts']['poststate']['recallEvidence']
                        proof['decision']['eventSha256'] = '4' * 64

            def wrong_episode(data, _):
                for record in data:
                    if record['case'] in keys:
                        record['facts']['poststate']['recallEvidence'] = recall_fixture(record['case'], 'other-business')

            for mutate, code in ((change, 'recall-evidence-invalid'), (wrong_episode, 'recall-evidence-invalid'),
                                 (duplicate, 'recall-decision-reused')):
                report = self.assess(self.contract, self.replay(records(), mutate))
                self.assertNotIn('recallEvidence', report)
                for key in keys:
                    self.assertIn(code, report['caseRejections'][key])

    def test_model_pairing_and_milestone_rotation_do_not_transfer_the_users_task(self):
        changes = {"v33-autonomous-continuity-live-development-01": {"receiver": "same-conversation"},
                   "v33-ag-continuity-01": {"responsibility": "project-milestone"}}

        @revise_phase(self.observer, "observe")
        def observer(result):
            for record in result["records"]:
                if change := changes.get(record["case"]):
                    transfer = record["facts"]["poststate"]["value"]["continuity"]["outboundTransfer"]
                    transfer.update(change)

        with self.history():
            report = self.assess(self.contract, observer)
            self.assertEqual(set(report["caseRejections"]), set(changes))
            for key in changes:
                self.assertIn("consequence-mismatch", report["caseRejections"][key])
            self.assertIn("v33-ag-protocol-01", report["acceptedCases"])

    def test_episode_identity_cannot_be_replaced_even_with_consistent_facets(self):
        wrong = {"v33-autonomous-continuity-live-development-01",
                 "v33-whole-host-lifecycle-current-development-02"}
        @revise_phase(self.observer, "observe")
        def observer(result):
            for record in result["records"]:
                if record["case"] in wrong:
                    record["episodeId"] = 'other-business'
                    for fact in record["facts"].values():
                        fact["episodeId"] = record["episodeId"]
                        if "recallEvidence" in fact:
                            # Keep the nested receipts coherent with this other business too.
                            fact["recallEvidence"] = recall_fixture(record["case"], record["episodeId"])
        with self.history():
            report = self.assess(self.contract, observer)
            self.assertEqual(set(report['caseRejections']), wrong)
            for key in wrong:
                self.assertIn('execution-episode-mismatch', report['caseRejections'][key])
            self.assertIn('v33-system-integration-live-development-01', report['acceptedCases'])

    def commit(self, contract):
        (self.root / DEVELOPMENT_FILE).write_text(json.dumps(contract, ensure_ascii=False), encoding="utf-8")
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "--quiet", "-m", "Revise synthetic current subject")

    def sparse_contract(self):
        contract, case = self.historical_fixture_case("v33-goal-authority-correction-01")
        projection = contract["delivery"]["hostProjections"][0]
        case["packageFiles"] = [
            projection["manifest"],
            projection["contract"],
            projection["skill"],
            "plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs",
            "plugins/yiyuan-accord-codex/skills/maintain-task-continuity/SKILL.md",
        ]
        return contract, case

    def update_package_identity(self, contract):
        projection = contract["delivery"]["hostProjections"][0]
        package = Path(projection["manifest"]).parents[1].as_posix()
        self.git("add", package)
        projection["packageSha256"] = staged_package_digest(self.root, package)

    def capture(self):
        records = None
        def observer(request):
            nonlocal records
            result = self.observer(request)
            if request["phase"] == "observe":
                records = deepcopy(result["records"])
            return result
        return observer, lambda: records

    def replay(self, records, mutate=None):
        def observer(request):
            result = self.observer(request)
            if request["phase"] == "observe":
                result["records"] = deepcopy(records)
                if mutate is not None:
                    mutate(result["records"], request)
            return result
        return observer

    def test_current_historical_facts_keep_time_with_fresh_applicability_review(self):
        class Later(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.now(tz) + timedelta(days=2)

        retained = []
        @revise_phase(self.observer, "observe")
        def observer(result):
            retained.extend(deepcopy(result['records']))
            for review in result['reviewBundle']['reviews']:
                review['reviewedAt'] = Later.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

        with patch('yiyuan_accord.admission.datetime', Later):
            report = self.assess(observer=observer)
        self.assertEqual(report['errors'], [])
        self.assertEqual(report['acceptedCases'], sorted(row['case'] for row in retained))
        self.assertTrue(all(datetime.fromisoformat(row['observedAt']) < Later.now(timezone.utc)
                            - timedelta(days=1) for row in retained))

    def impact_fixture(self, parent_case=None, *, final=False, sparse_reuse=False):
        """Synthetic original qualification and changed full dependency closure."""
        from yiyuan_accord import admission as a
        if parent_case is None:
            contract, case = self.historical_fixture_case("v33-goal-authority-correction-01")
        else:
            contract = deepcopy(self.contract)
            case = admission_row(contract, "cases", parent_case)
        if final:
            self.isolate_codex_history(contract)
            # Exercise the retained 3.3.0 transition, not a new patch promotion.
            contract['cycle']['targetVersion'] = contract['authority']['conditionalRelease']['target'] = '3.3.0'
            contract['delivery']['version'] = contract['delivery']['hostProjections'][0]['packageVersion'] = '3.3.0-dev.1'
            manifest = self.root / contract['delivery']['hostProjections'][0]['manifest']
            contents = json.loads(manifest.read_text(encoding='utf-8'))
            contents['version'] = contract['delivery']['version']
            manifest.write_text(json.dumps(contents), encoding='utf-8')
            self.update_package_identity(contract)
        self.commit(contract)
        self.assertLessEqual((self.root / DEVELOPMENT_FILE).stat().st_size, a._LIMIT)
        capture, records = self.capture()
        original_report = self.assess(contract, capture)
        self.assertIn(case["id"], original_report["acceptedCases"], original_report)
        record = next(row for row in records() if row["case"] == case["id"])
        original_subject = a.evidence_subject(self.root)
        host = contract["delivery"]["hostProjections"][0]
        package = Path(host["manifest"]).parents[1].as_posix()
        helper = self.root / package / ("NOTICE" if sparse_reuse else "runtime/task-checkpoint.cjs")
        helper.write_bytes(helper.read_bytes() + b"\n// synthetic current impact\n")
        (self.root / "yiyuan_accord/impact_fixture.py").write_text("# never imported\n")
        adjudicator = self.root / "yiyuan_accord/admission.py"
        adjudicator.write_bytes(adjudicator.read_bytes() + b"\n# synthetic adjudicator change\n")
        old_version = contract['delivery']['version']
        version = "3.3.0" if final else a._normalized_cache_version(old_version) + "+codex.20990101000000"
        contract["delivery"]["version"] = host["packageVersion"] = version
        manifest = self.root / host["manifest"]
        if final:
            contract['status'] = 'candidate-frozen'
            contract['cycle']['versionState'] = 'final-candidate-not-publication-proof'
            manifest.write_bytes(manifest.read_bytes().replace(json.dumps(old_version).encode(),
                                                               json.dumps(version).encode(), 1))
        else:
            contents = json.loads(manifest.read_text(encoding="utf-8"))
            contents["version"] = version
            manifest.write_text(json.dumps(contents), encoding="utf-8")
        if 'packageFiles' in case:
            if not sparse_reuse:
                contents = json.loads(manifest.read_text(encoding='utf-8'))
                contents['description'] += ' Synthetic current applicability UI.'
                manifest.write_text(json.dumps(contents), encoding='utf-8')
            helper.chmod(helper.stat().st_mode | 0o111)
        self.update_package_identity(contract)
        if 'packageFiles' in case:
            self.git('update-index', '--chmod=+x', '--', helper.relative_to(self.root).as_posix())
        self.commit(contract)
        self.assertLessEqual((self.root / DEVELOPMENT_FILE).stat().st_size, a._LIMIT)
        state = {}

        def observer(request):
            result = self.observer(request)
            if request["phase"] == "recheck":
                material = state["material"]
                result["currentApplicability"] = {case["id"]: {
                    "evidenceSha256": a._hash({k: v for k, v in material.items() if k != "reviewBundle"}),
                    "current": deepcopy(material["current"]),
                    "conditionBindings": deepcopy(material["conditionBindings"])}}
                return result
            result["records"] = [deepcopy(record)]
            material = {"schema": "yiyuan-accord-current-applicability/v1",
                "original": {"subject": original_subject, "recordSha256": a._hash(record),
                    **{k: record[k] for k in ("definitionSha256", "packageSha256", "episodeId")},
                    "qualification": {"case": case["id"], "scope": case["scope"], "claim": "function",
                        "episodeId": record["episodeId"], "recordSha256": a._hash(record),
                        "subject": original_subject, "decision": "accepted", "stage": "final-case-qualification",
                        "qualifiedAt": datetime.now(timezone.utc).isoformat(), "sources": ["qualification"],
                        "finalOutcomeSources": ["final"], "knownFailuresAndLimits": [{"sources": ["final"],
                            "disposition": "outside-case-claim", "basis": "Synthetic unrelated closeout limit retained.",
                            "resolutionSources": []}]}},
                "current": {"subject": request["subject"], "definitionSha256": a._definition(contract, case),
                    "packageSha256": host["packageSha256"], "context": {key: ["actual"] for key in
                        ("configuration", "authority", "helpers", "continuingState")}},
                "sources": {key: {"sourceRef": "fixture://" + key, "sha256": digest, "kind": kind}
                    for key, digest, kind in (("qualification", a._hash(original_report), "original-qualification"),
                        ("final", a._hash({"syntheticFinalCaseAccepted": case["id"], "otherCloseoutHeld": True}), "original-final-outcome"),
                        ("actual", a._hash({"syntheticCurrentPoststate": True}), "current-observation"),
                        ("analysis", a._hash({"syntheticAnalysis": True}), "source-analysis"))},
                "differences": [{**row, "role": "synthetic execution/adjudicator",
                    "impact": "current-consequence-supported", "basis": "Synthetic current effect reviewed.",
                    "sources": ["analysis"], "currentConsequences": ["actual"]}
                    for row in a._impact_differences(self.root, record["evaluatedRevision"],
                        request["subject"]["revision"], (package, package), case["oracleFiles"],
                        {"calls": 0, "files": 0, "bytes": 0})],
                "conditionBindings": [{"pointer": pointer, "originalValue": value,
                    "responsibility": "continuing-applicability", "currentValue": deepcopy(value),
                    "basis": "Synthetic still-required condition independently observed.", "sources": ["actual"]}
                    for pointer, value in a._condition_leaves(case["conditions"]).items()]}
            for key in ("host", "entry"):
                material["current"]["context"][key] = {"value": case[key], "sources": ["actual"]}
            review = deepcopy(result["reviewBundle"])
            review["schema"] = "yiyuan-accord-development-impact-review-bundle/v1"
            digest = a._hash(material)
            review["evidenceSha256"] = digest
            for row in review["reviews"]:
                row["evidenceSha256"] = digest
                row["reviewedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            material["reviewBundle"] = review
            state["material"] = material
            result["currentApplicability"] = {case["id"]: material}
            return result
        return contract, case, record, observer

    def parent_fixture(self, case_id, *, final=False):
        from yiyuan_accord import admission as a
        contract, case, record, base = self.impact_fixture(case_id, final=final)
        state = {}
        def observer(request):
            result = base(request)
            if request["phase"] == "recheck":
                result.pop("currentApplicability")
                material = state["material"]
                result["parentApplicability"] = {case_id: {
                    "evidenceSha256": a._hash({k: v for k, v in material.items() if k != "reviewBundle"}),
                    **{k: deepcopy(material[k]) for k in
                       ("current", "conditionBindings", "predicateBindings", "roles", "relationships")}}}
                return result
            material = result.pop("currentApplicability")[case_id]
            material["schema"] = "yiyuan-accord-parent-applicability/v1"
            material["original"]["qualification"]["claim"] = case["claims"][0]
            entries = case.get("subjectEntries", case["conditions"].get("subjectEntries", [case["entry"]]))
            modes = case["conditions"].get("selectedModes", {key: [name for name, value in
                row.get("modes", {}).items() if value["status"] == "selected"] for key, row in
                case["conditions"].get("entryDispositions", {}).items()})
            identities = [(entry, mode) for entry in entries for mode in [None, *modes.get(entry, [])]]
            if case["conditions"].get("entryEvidenceModel") == "responsibility-v1":
                identities = [(entry, mode) for entry, mode in identities if mode or not modes.get(entry)]
            # Attribute synthetic work to the computer, even if a remote
            # client appears first in the coverage declaration.
            identities.sort(key=lambda pair: pair[0] != "cx-desktop")
            material["roles"] = [{"id": str(index), "entry": entry, "mode": mode,
                "originalActor": "synthetic-old-" + entry, "currentActor": "synthetic-current-" + entry,
                "responsibility": "continuing-applicability", "originalSources": ["final"],
                "currentSources": ["actual"], "basis": "Synthetic observed actor relationship."}
                for index, (entry, mode) in enumerate(identities)]
            bindings = []
            for pointer, value in a._condition_leaves(case["expected"]).items():
                parts = pointer.split("/")
                entry = next((entry for entry in entries if entry in parts), identities[0][0])
                mode = parts[parts.index("modes") + 1] if "modes" in parts else None
                if (entry, mode) not in identities and not any(name in parts for name in entries):
                    entry, mode = identities[0]
                bindings.append({"pointer": pointer, "role": str(identities.index((entry, mode))),
                    "responsibility": "continuing-applicability", "originalValue": value, "currentValue": deepcopy(value),
                    "originalSources": ["final"], "currentSources": ["actual"],
                    "basis": "Synthetic full original predicate applies."})
            material["predicateBindings"] = bindings
            for row in material["conditionBindings"]:
                row.update(role="0", originalSources=["final"])
            material["relationships"] = [{"kind": kind, "episodeId": record["episodeId"],
                "fromRole": "0", "toRole": "0", "fromEvent": "event/" + str(index),
                "toEvent": "event/" + str(index + 1), "sources": ["final"],
                "basis": "Synthetic actual parent event relation, not a union of child PASSes."}
                for index, kind in enumerate(("authority", "single-writer", "action", "feedback", "adoption", "poststate"))]
            self.sign_parent_material(material)
            state["material"] = material
            result["parentApplicability"] = {case_id: material}
            return result
        return contract, case, record, observer

    def revise_parent(self, base, case_id):
        def decorate(revise):
            @revise_phase(base, "observe")
            def observer(result):
                material = result["parentApplicability"][case_id]
                revise(material, result)
                self.sign_parent_material(material)
            return observer
        return decorate

    @staticmethod
    def sign_parent_material(material):
        from yiyuan_accord.admission import _hash
        digest = _hash({k: v for k, v in material.items() if k != "reviewBundle"})
        material["reviewBundle"]["evidenceSha256"] = digest
        for row in material["reviewBundle"]["reviews"]:
            row["evidenceSha256"] = digest

    def check_impact_review_time(self, contract, case, base, *, parent=False):
        # Only the evidence-specific review signs the original disposition.
        # The ordinary candidate review may already have finished.
        cutoff = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(seconds=30)
        class Later(datetime):
            @classmethod
            def now(cls, tz=None):
                return cutoff + timedelta(seconds=2)

        for delay in (-1, 0):
            @revise_phase(base, "observe")
            def revise(result):
                material = result["parentApplicability" if parent else "currentApplicability"][case["id"]]
                terminal = cutoff.replace(microsecond=900000).astimezone(timezone(timedelta(hours=8)))
                material["original"]["qualification"]["qualifiedAt"] = terminal.isoformat()
                self.sign_parent_material(material)
                for index, row in enumerate(material["reviewBundle"]["reviews"]):
                    reviewed = cutoff + timedelta(seconds=delay if index == 1 else 1)
                    row["reviewedAt"] = reviewed.strftime("%Y-%m-%dT%H:%M:%SZ")

            with self.subTest(delay=delay), patch("yiyuan_accord.admission.datetime", Later):
                result = self.assess(contract, revise)
                if delay == 0:
                    self.assertEqual(result["errors"], [])
                    self.assertEqual(result["acceptedCases"], [case["id"]])
                else:
                    self.assertNotIn(case["id"], result["acceptedCases"])
                    self.assertIn("current-applicability-unsupported", result["caseRejections"][case["id"]])

    @staticmethod
    def canonical_bytes(value):
        return json.dumps(value, sort_keys=True, separators=(',', ':'),
                          ensure_ascii=False, allow_nan=False).encode('utf-8')

    def test_final_promotion_comparison_is_directional_and_preserves_all_case_meaning(self):
        from yiyuan_accord import admission as a
        original = deepcopy(self.contract)
        self.isolate_codex_history(original)
        original['cycle']['targetVersion'] = original['authority']['conditionalRelease']['target'] = '3.3.0'
        original['delivery']['version'] = original['delivery']['hostProjections'][0]['packageVersion'] = '3.3.0-dev.1'
        final = deepcopy(original)
        final['status'] = 'candidate-frozen'
        final['cycle']['versionState'] = 'final-candidate-not-publication-proof'
        final['delivery']['version'] = '3.3.0'
        final['delivery']['hostProjections'][0]['packageVersion'] = '3.3.0'
        before = self.canonical_bytes(original)
        cases = policy_for(original)['cases']
        for case in cases:
            with self.subTest(case=case['id']):
                self.assertEqual(a._impact_comparison(original, case, final, case),
                                 'authorized-v33-final-candidate')
                self.assertNotEqual(a._impact_definition(original, case), a._impact_definition(final, case))
                self.assertIsNone(a._impact_comparison(final, case, original, case))
        # This committed 3930000-byte source allocation predates the current
        # 3973000 allocation. Source maintenance must not rewrite case clocks
        # or add an equality gate absent from the stored definition.
        retained = deepcopy(original)
        retained['changeBoundary']['complexityBudget'] = json.loads(self.git('show',
            'e3d67d20238a105341a763a4f30ef443c80269dd:product/development.json'))['changeBoundary']['complexityBudget']
        self.assertEqual(retained['changeBoundary']['complexityBudget']['maxProductCodeAndTestBytes'], 3930000)
        self.assertNotEqual(retained['changeBoundary']['complexityBudget'], final['changeBoundary']['complexityBudget'])
        for case in cases:
            with self.subTest(source_budget_evolution=case['id']):
                self.assertEqual(a._definition(retained, case), a._definition(original, case))
                self.assertEqual(a._impact_comparison(retained, case, final, case),
                                 'authorized-v33-final-candidate')
        bounded = next(case for case in cases if case['id'] == 'v33-resource-pressure-current-capacity-02')
        changed_case = deepcopy(bounded)
        changed_case['conditions']['execution']['limits']['wholeWorkSeconds'] += 1
        self.assertIsNone(a._impact_comparison(retained, bounded, final, changed_case))
        case = cases[0]
        for version in ('3.3.0-dev.1', '3.3.0-dev.17+codex.20261021000000'):
            changed = deepcopy(original)
            changed['delivery']['version'] = changed['delivery']['hostProjections'][0]['packageVersion'] = version
            with self.subTest(legal_development=version):
                self.assertEqual(a._impact_comparison(changed, case, final, case),
                                 'authorized-v33-final-candidate')
        for field in ('authority', 'claimCeiling'):
            changed = deepcopy(original)
            candidate = deepcopy(final)
            changed[field] = candidate[field] = None
            with self.subTest(malformed=field):
                self.assertIsNone(a._impact_comparison(changed, case, candidate, case))
        for field, value in (('productId', 'other-product'), ('claimCeiling', {
                **original['claimCeiling'], 'currentHostBehavior': 'verified'})):
            changed = deepcopy(original)
            candidate = deepcopy(final)
            changed[field] = candidate[field] = value
            with self.subTest(invalid_both=field):
                self.assertIsNone(a._impact_comparison(changed, case, candidate, case))
        for kind in ('target', 'cycle', 'cycle-field', 'authority', 'ready', 'state', 'status',
                     'final-build', 'projection', 'additional-host', 'claims', 'ceiling', 'quality', 'source',
                     'condition', 'expected', 'oracle', 'entry', 'scope'):
            changed, target = deepcopy(final), deepcopy(case)
            if kind == 'target': changed['cycle']['targetVersion'] = '3.4.0'
            elif kind == 'cycle': changed['cycle']['id'] = 'other-cycle'
            elif kind == 'cycle-field': changed['cycle']['sourceDecision'] += ' Changed.'
            elif kind == 'authority': changed['authority']['conditionalRelease']['decision'] = 'not-authorized'
            elif kind == 'ready': changed['authority']['conditionalRelease']['ready'] = True
            elif kind == 'state': changed['cycle']['versionState'] = 'development-target-not-published'
            elif kind == 'status': changed['status'] = 'in-development'
            elif kind == 'final-build': changed['delivery']['version'] = '3.3.0+codex.20261021000000'
            elif kind == 'projection': changed['delivery']['hostProjections'][0]['packageVersion'] = '3.4.0'
            elif kind == 'additional-host': changed['delivery']['hostProjections'].append(
                dict(changed['delivery']['hostProjections'][0], id='antigravity'))
            elif kind == 'claims': target['claims'].append('incremental-value')
            elif kind == 'ceiling': changed['claimCeiling']['candidateEligible'] = True
            elif kind == 'quality': changed['systemOptimization']['qualityAxes'][0]['rule'] = 'Changed quality rule.'
            elif kind == 'source': changed['source']['rule'] = 'Changed source.'
            elif kind == 'condition': target['conditions']['other'] = True
            elif kind == 'expected': target['expected']['other'] = True
            elif kind == 'oracle': target['oracleFiles'].append('other.py')
            elif kind == 'entry': target['entry'] = 'other-entry'
            else: target['scope'] = 'other-scope'
            with self.subTest(kind=kind):
                self.assertIsNone(a._impact_comparison(original, case, changed, target))
        for version in ('3.3.0-rc.1', '3.3.0-beta.1', '3.3.0-dev.0', '3.3.0-dev.1+other.1',
                        '3.3.0-dev.1+codex.123', '3.4.0-dev.1'):
            changed = deepcopy(original)
            changed['delivery']['version'] = version
            changed['delivery']['hostProjections'][0]['packageVersion'] = version
            with self.subTest(original_version=version):
                self.assertIsNone(a._impact_comparison(changed, case, final, case))
        self.assertEqual(self.canonical_bytes(original), before)

    def test_final_promotion_current_and_whole_host_parent_require_complete_material(self):
        for parent in (False, True):
            with self.subTest(parent=parent), self.history():
                if parent:
                    contract, case, record, base = self.parent_fixture(
                        'v33-whole-host-lifecycle-current-development-02', final=True)
                else:
                    contract, case, record, base = self.impact_fixture(final=True)
                frozen = self.canonical_bytes(record)
                report = self.assess(contract, base)
                self.assertEqual(report['errors'], [], report['caseRejections'])
                self.assertEqual(report['acceptedCases'], [case['id']])
                mapping = 'currentParentApplicability' if parent else 'currentApplicability'
                material_map = 'parentApplicability' if parent else 'currentApplicability'
                comparison = report[mapping][case['id']]['definitionComparison']
                self.assertEqual(comparison['kind'], 'authorized-v33-final-candidate')
                self.assertEqual(comparison['currentVersion'], '3.3.0')
                self.assertEqual(self.canonical_bytes(record), frozen)
                self.assertNotIn(case['id'], self.assess(contract, self.replay([record]))['acceptedCases'])
                for kind in ('original-record', 'provenance', 'material-hash', 'old-package', 'stale-review',
                             'missing-condition', 'missing-delta', 'recheck'):
                    def observer(request):
                        result = base(request)
                        if request['phase'] == 'observe':
                            material = result[material_map][case['id']]
                            if kind == 'original-record': result['records'][0]['definitionSha256'] = '0' * 64
                            elif kind == 'provenance': result['records'][0]['sourceRef'] = ''
                            elif kind == 'material-hash': material['reviewBundle']['evidenceSha256'] = '0' * 64
                            elif kind == 'old-package': material['original']['packageSha256'] = '0' * 64
                            elif kind == 'stale-review':
                                for row in material['reviewBundle']['reviews']:
                                    row['reviewedAt'] = '2000-01-01T00:00:00Z'
                            elif kind == 'missing-condition': material['conditionBindings'].pop()
                            elif kind == 'missing-delta': material['differences'].pop()
                            if kind != 'material-hash': self.sign_parent_material(material)
                        elif kind == 'recheck':
                            result[material_map][case['id']]['current']['packageSha256'] = '0' * 64
                        return result
                    with self.subTest(rejection=kind):
                        rejected = self.assess(contract, observer)
                        self.assertEqual(rejected['acceptedCases'], [])
                        self.assertIn(case['id'], rejected['caseRejections'])
                self.assertEqual(self.canonical_bytes(record), frozen)

    def test_capacity_cases_cover_the_installed_runtime_and_guidance(self):
        root = "plugins/yiyuan-accord-codex/"
        members = self.git("ls-files", "--", root).splitlines()
        expected = {p for p in members if p not in (root + "LICENSE", root + "NOTICE")
                    and not (p.startswith(root + "assets/") and p.endswith(".svg"))}
        self.assertIn(root + "runtime/native-task-execution.cjs", expected)
        for name in ("resource-pressure", "environment-adaptation"):
            case, = [c for c in policy_for(self.contract)["cases"]
                     if c["id"].startswith(f"v33-{name}-current-capacity-")]
            self.assertEqual(set(case["packageFiles"]), expected)

    def test_sparse_material_reassesses_selected_runtime_metadata_and_modes(self):
        from yiyuan_accord import admission as a
        for case_id in ('v33-resource-pressure-current-capacity-02',
                        'v33-environment-adaptation-current-capacity-02'):
            for final in (False, True):
                with self.subTest(case=case_id, final=final), self.history():
                    contract, case, record, base = self.impact_fixture(case_id, final=final)
                    frozen = self.canonical_bytes(record)
                    selected = 'plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs'
                    observed = {}
                    @revise_phase(base, "observe")
                    def observer(result):
                        observed.update(deepcopy(result))
                    report = self.assess(contract, observer)
                    self.assertEqual(report['errors'], [], report['caseRejections'])
                    self.assertEqual(report['acceptedCases'], [case_id])
                    self.assertNotIn(case_id, report['packageReuse'])
                    supported = report['currentApplicability'][case_id]
                    self.assertIn('selected-package-dependency-changed', supported['reconciledReasons'])
                    rows = observed['currentApplicability'][case_id]['differences']
                    runtime = next(row for row in rows if row['path'] == selected)
                    self.assertNotEqual(runtime['oldSha256'], runtime['newSha256'])
                    self.assertNotEqual(runtime['oldMode'], runtime['newMode'])
                    self.assertTrue(any(row['path'].endswith('/plugin.json') for row in rows))
                    self.assertEqual(self.canonical_bytes(record), frozen)
                    self.assertNotIn(case_id, self.assess(contract, self.replay([record]))['acceptedCases'])
                    if not final:
                        continue
                    for kind in ('selected-delta', 'selected-sha', 'condition', 'review-digest', 'candidate-review', 'recheck'):
                        def invalid(request):
                            result = base(request)
                            if request['phase'] == 'observe':
                                material = result['currentApplicability'][case_id]
                                if kind == 'selected-delta':
                                    material['differences'] = [row for row in material['differences'] if row['path'] != selected]
                                elif kind == 'selected-sha':
                                    next(row for row in material['differences'] if row['path'] == selected)['newSha256'] = '0' * 64
                                elif kind == 'condition': material['conditionBindings'][0]['currentValue'] = 'drift'
                                elif kind == 'review-digest': material['reviewBundle']['evidenceSha256'] = '0' * 64
                                elif kind == 'candidate-review': result['reviewBundle']['decision'] = 'fail'
                                if kind != 'review-digest': self.sign_parent_material(material)
                            elif kind == 'recheck':
                                result['currentApplicability'][case_id]['current']['packageSha256'] = '0' * 64
                            return result
                        with self.subTest(rejection=kind):
                            self.assertEqual(self.assess(contract, invalid)['acceptedCases'], [])
                    read_snapshot = a._revision_package_snapshot
                    current_revision = supported['current']['subject']['revision']
                    for kind in ('missing-file', 'invalid-mode', 'malformed-manifest'):
                        def broken_snapshot(*args):
                            snapshot = read_snapshot(*args)
                            if args[1] == current_revision:
                                if kind == 'missing-file': snapshot['files'].pop(selected)
                                elif kind == 'invalid-mode': snapshot['modes'][selected] = '120000'
                                else: snapshot['files'][contract['delivery']['hostProjections'][0]['manifest']] = b'{bad'
                            return snapshot
                        with self.subTest(structure=kind), patch.object(a, '_revision_package_snapshot', side_effect=broken_snapshot):
                            with patch.object(a, '_current_impact', wraps=a._current_impact) as impact:
                                self.assertEqual(self.assess(contract, base)['acceptedCases'], [])
                                impact.assert_not_called()
                    self.assertEqual(self.canonical_bytes(record), frozen)

    def aggregate_fixture(self, *, twin=False):
        # Repeated condition values and their applicability bindings compose a
        # large envelope; every original case, record and material stays bounded.
        contract = deepcopy(self.contract)
        case_id = 'v33-system-integration-live-development-01'
        case = admission_row(contract, 'cases', case_id)
        # Keep the twin contract below the source limit. In each binding,
        # two 600-character values plus 1,600 of basis still total 2,800.
        case['conditions']['syntheticCapacity'] = {str(i): '界' * 600 for i in range(100)}
        twin_case = deepcopy(case)
        twin_case['id'] += '-capacity-twin'
        if twin:
            policy_for(contract)['cases'].append(twin_case)
        original_contract = deepcopy(contract)
        with patch.object(self, 'contract', contract):
            contract, case, record, base = self.parent_fixture(case_id)
        envelopes = {}
        twin_material = None

        def observer(request):
            nonlocal twin_material
            result = base(request)
            if request['phase'] == 'observe':
                material = result['parentApplicability'][case_id]
                for row in material['conditionBindings']:
                    if row['pointer'].startswith('/syntheticCapacity/'):
                        row['basis'] = '界' * 1600
                self.sign_parent_material(material)
                if twin:
                    from yiyuan_accord.admission import _definition, _hash
                    # The base capture observed both synthetic twins together.
                    other = deepcopy(record)
                    other.update(case=twin_case['id'],
                        definitionSha256=_definition(original_contract, twin_case),
                        sourceRef='fixture://episode/' + twin_case['id'])
                    for fact in other['facts'].values():
                        fact['episodeId'] = other['episodeId']
                    twin_material = deepcopy(material)
                    old = twin_material['original']
                    old.update(recordSha256=_hash(other), definitionSha256=other['definitionSha256'],
                               episodeId=other['episodeId'])
                    old['qualification'].update(case=other['case'], episodeId=other['episodeId'],
                                                recordSha256=_hash(other))
                    twin_material['current']['definitionSha256'] = _definition(contract, twin_case)
                    twin_material['sources']['final']['sha256'] = _hash({
                        'syntheticFinalCaseAccepted': other['case'], 'otherCloseoutHeld': True})
                    for relation in twin_material['relationships']:
                        relation['episodeId'] = other['episodeId']
                    self.sign_parent_material(twin_material)
                    result['records'].append(other)
                    result['parentApplicability'][other['case']] = twin_material
            elif twin:
                from yiyuan_accord.admission import _hash
                result['parentApplicability'][twin_case['id']] = {
                    'evidenceSha256': _hash({k: v for k, v in twin_material.items() if k != 'reviewBundle'}),
                    **{k: deepcopy(twin_material[k]) for k in
                       ('current', 'conditionBindings', 'predicateBindings', 'roles', 'relationships')}}
            envelopes[request['phase']] = deepcopy(result)
            return result
        return contract, case, observer, envelopes

    @with_fixture_history
    def test_current_multi_case_observe_and_recheck_exceed_two_megabytes(self):
        contract, case, observer, envelopes = self.aggregate_fixture(twin=True)
        report = self.assess(contract, observer)
        self.assertIn('observe', envelopes)
        observed_bytes = len(self.canonical_bytes(envelopes['observe']))
        self.assertGreater(observed_bytes, 2_000_000)
        self.assertEqual(report['errors'], [], {'errors': report['errors'],
            'observedBytes': observed_bytes, 'phases': list(envelopes)})
        self.assertEqual(report['acceptedCases'], sorted((case['id'], case['id'] + '-capacity-twin')))
        self.assertEqual(set(envelopes), {'observe', 'recheck'})
        for value in envelopes.values():
            self.assertGreater(len(self.canonical_bytes(value)), 2_000_000)
        for value in [*envelopes['observe']['records'], envelopes['observe']['reviewBundle'],
                      *envelopes['observe']['parentApplicability'].values(),
                      *envelopes['recheck']['conditions'].values(),
                      *envelopes['recheck']['parentApplicability'].values()]:
            self.assertLess(len(self.canonical_bytes(value)), 1_000_000)

    @with_fixture_history
    def test_current_aggregate_observe_and_recheck_keep_individual_limits(self):
        contract, case, observer, envelopes = self.aggregate_fixture()
        returned = []
        def detached(request):
            result = observer(request)
            if request['phase'] == 'observe':
                returned.append(result)
            else:
                digest = hashlib.sha256(self.canonical_bytes(returned[0])).hexdigest()
                self.assertEqual(request['observationSha256'], digest)
                returned[0]['records'][0]['observerId'] = 'late-foreign-mutation'
                self.assertNotEqual(request['observationSha256'],
                                    hashlib.sha256(self.canonical_bytes(returned[0])).hexdigest())
            return result
        report = self.assess(contract, detached)
        self.assertEqual(report['errors'], [])
        self.assertIn(case['id'], report['acceptedCases'])
        self.assertEqual(set(envelopes), {'observe', 'recheck'})
        for envelope in envelopes.values():
            size = len(self.canonical_bytes(envelope))
            self.assertGreater(size, 1_000_000)
            self.assertLess(size, 2_000_000)
        observed = envelopes['observe']
        for item in [*observed['records'], observed['reviewBundle'],
                     *observed['parentApplicability'].values()]:
            self.assertLess(len(self.canonical_bytes(item)), 1_000_000)
        rechecked = envelopes['recheck']
        for item in [*rechecked['conditions'].values(), *rechecked['parentApplicability'].values()]:
            self.assertLess(len(self.canonical_bytes(item)), 1_000_000)

    def test_current_aggregate_caps_and_untrusted_values_fail_closed(self):
        from yiyuan_accord.admission import _CURRENT_ENVELOPE_LIMIT
        with self.history():
            contract, case, observer, envelopes = self.aggregate_fixture()
            self.assertIn(case['id'], self.assess(contract, observer)['acceptedCases'])
            for kind in ('observe-total', 'recheck-total', 'record', 'review', 'current-material',
                         'parent-material', 'recheck-conditions', 'recheck-material',
                         'observe-nonfinite', 'recheck-nonfinite', 'payload-limit', 'hash', 'identity'):
                phases = []
                sizes = {}
                def invalid(request):
                    phase = request['phase']
                    phases.append(phase)
                    result = deepcopy(envelopes[phase])
                    if kind == 'review' and phase == 'observe':
                        result = self.observer(request)
                    if phase == 'recheck':
                        result['observationSha256'] = request['observationSha256']
                    if kind == 'observe-total' and phase == 'observe':
                        # Compose bounded records, rather than overflowing one review.
                        present = {row['case'] for row in result['records']}
                        for extra in self.observer(request)['records']:
                            if extra['case'] not in present:
                                extra['sourceRef'] += '/' + 'x' * 450_000
                                result['records'].append(extra)
                                if len(self.canonical_bytes(result)) > _CURRENT_ENVELOPE_LIMIT:
                                    break
                        sizes.update(review=len(self.canonical_bytes(result['reviewBundle'])),
                                     recordMaximum=max(len(self.canonical_bytes(r)) for r in result['records']),
                                     total=len(self.canonical_bytes(result)))
                    elif kind == 'recheck-total' and phase == 'recheck':
                        # Every condition item stays small; only their composition overflows.
                        padding = '界' * 160_000
                        for index in range(_CURRENT_ENVELOPE_LIMIT // len(padding.encode('utf-8')) + 2):
                            result['conditions']['synthetic-extra-' + str(index)] = padding
                            if len(self.canonical_bytes(result)) > _CURRENT_ENVELOPE_LIMIT:
                                break
                        sizes['total'] = len(self.canonical_bytes(result))
                    elif kind in ('record', 'review', 'current-material', 'parent-material') and phase == 'observe':
                        if kind == 'record': item = result['records'][0]
                        elif kind == 'review': item = result['reviewBundle']
                        else:
                            item = result['parentApplicability'][case['id']]
                            if kind == 'current-material':
                                result['currentApplicability'] = result.pop('parentApplicability')
                        # The whole envelope fits its budget but this one item exceeds 1 MB.
                        item['syntheticPadding'] = 'x' * (1_000_001 - len(self.canonical_bytes(item)))
                        sizes.update(item=len(self.canonical_bytes(item)), total=len(self.canonical_bytes(result)))
                    elif kind in ('recheck-conditions', 'recheck-material') and phase == 'recheck':
                        mapping = result['conditions' if kind == 'recheck-conditions' else 'parentApplicability']
                        mapping[case['id']] = '界' * 333_334
                        sizes.update(item=len(self.canonical_bytes(mapping[case['id']])),
                                     total=len(self.canonical_bytes(result)))
                    elif kind == phase + '-nonfinite':
                        result['syntheticPadding'] = float('nan')
                    elif kind == 'payload-limit' and phase == 'observe':
                        result['envelopeLimit'] = 10_000_000
                    elif kind == 'hash' and phase == 'recheck':
                        result['observationSha256'] = '0' * 64
                    elif kind == 'identity' and phase == 'recheck':
                        result['subject']['revision'] = '0' * 40
                    return result
                with self.subTest(kind=kind):
                    report = self.assess(contract, invalid)
                    if kind in ('observe-total', 'recheck-total'):
                        self.assertGreater(sizes['total'], _CURRENT_ENVELOPE_LIMIT)
                    if 'review' in sizes:
                        self.assertLess(sizes['review'], 1_000_000)
                    if 'recordMaximum' in sizes:
                        self.assertLess(sizes['recordMaximum'], 1_000_000)
                    if 'item' in sizes:
                        self.assertGreater(sizes['item'], 1_000_000)
                        self.assertLess(sizes['total'], _CURRENT_ENVELOPE_LIMIT)
                    self.assertEqual(report['acceptedCases'], [])
                    self.assertTrue(report['errors'])
                    self.assertEqual(phases, ['observe'] if kind in (
                        'observe-total', 'record', 'review', 'current-material', 'parent-material',
                        'observe-nonfinite', 'payload-limit') else ['observe', 'recheck'])

    def test_parent_applicability_complete_each_class_preserves_original_and_a08(self):
        for case_id in ("v33-admitted-entry-delivery-01", "v33-admitted-entry-lifecycle-01",
                        "v33-system-integration-live-development-01",
                        "v33-system-impact-assessment-live-development-01"):
            with self.subTest(case=case_id), self.history():
                contract, case, record, base = self.parent_fixture(case_id)
                frozen = deepcopy(record)
                def observer(request):
                    result = base(request)
                    if request["phase"] == "observe" and case["scope"] != "v33-system-integration":
                        material = result["parentApplicability"][case_id]
                        material["relationships"] = []
                        self.sign_parent_material(material)
                    return result
                report = self.assess(contract, observer)
                self.assertEqual(report["errors"], [], report)
                self.assertEqual(report["acceptedCases"], [case_id])
                self.assertEqual(record, frozen)
                self.assertIn(case_id, report["currentParentApplicability"])
                if case["scope"] == "v33-system-integration":
                    self.check_impact_review_time(contract, case, observer, parent=True)
                self.assertFalse(report["acceptanceRequirements"]["A08"]["complete"])
                self.assertFalse(report["candidateEligible"])
                self.assertNotIn(case_id, self.assess(contract, self.replay([record]))["acceptedCases"])

    def test_parent_applicability_rejects_incomplete_predicates_roles_chain_and_recheck(self):
        case_id = "v33-system-impact-assessment-live-development-01"
        with self.history():
            contract, case, record, base = self.parent_fixture(case_id)
            for kind in ("comparison", "non-effect", "scenario", "condition", "source", "final",
                         "identity", "delta", "delta-mode", "child-episode", "relationship-source", "digest",
                         "recheck", "current-review", "unknown"):
                def observer(request):
                    result = base(request)
                    if request["phase"] == "recheck":
                        if kind == "recheck": result["parentApplicability"][case_id]["roles"][0]["currentSources"] = []
                        return result
                    material = result["parentApplicability"][case_id]
                    if kind in {"comparison", "non-effect", "scenario"}:
                        text = {"comparison": "/comparison/", "non-effect": "/authority/",
                                "scenario": "/native-sufficient"}[kind]
                        material["predicateBindings"] = [row for row in material["predicateBindings"] if text not in row["pointer"]]
                    elif kind == "condition": material["conditionBindings"].pop()
                    elif kind == "source": material["roles"][0]["currentSources"] = []
                    elif kind == "final": material["original"]["qualification"]["decision"] = "failed"
                    elif kind == "identity": result["records"][0]["observerId"] = "relabelled"
                    elif kind == "delta": material["differences"].pop()
                    elif kind == "delta-mode": material["differences"][0]["newMode"] = "100755"
                    elif kind == "child-episode": material["relationships"][0]["episodeId"] = "separate-child"
                    elif kind == "relationship-source": material["relationships"][0]["sources"] = ["analysis"]
                    elif kind == "digest": material["reviewBundle"]["reviews"][0]["evidenceSha256"] = "0" * 64
                    elif kind == "current-review": result["reviewBundle"]["decision"] = "fail"
                    elif kind == "unknown": material["predicateBindings"][0]["currentValue"] = "unknown"
                    if kind != "digest": self.sign_parent_material(material)
                    return result
                with self.subTest(kind=kind):
                    report = self.assess(contract, observer)
                    self.assertNotIn(case_id, report["acceptedCases"])
                    if kind == "recheck":
                        self.assertIn("current-applicability-changed", report["caseRejections"][case_id])

    def test_whole_host_parent_reuses_complete_original_with_fresh_current_review(self):
        case_id = "v33-whole-host-lifecycle-current-development-02"
        class Later(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.now(tz) + timedelta(days=2)

        with self.history():
            contract, case, record, base = self.parent_fixture(case_id)
            frozen = self.canonical_bytes(record)
            original_case = deepcopy(case)
            original_conditions = {}
            pending = [("", original_case["conditions"])]
            while pending:
                pointer, value = pending.pop()
                if isinstance(value, (dict, list)) and value:
                    items = value.items() if isinstance(value, dict) else enumerate(value)
                    pending.extend((pointer + "/" + str(key).replace("~", "~0").replace("/", "~1"), child)
                                   for key, child in items)
                else:
                    original_conditions[pointer] = value
            original_stage_seconds = original_case["conditions"]["currentDecisionBinding"]["limits"][
                "sameWholeStageWallSeconds"]
            selection = original_case["conditions"]
            expected_roles = [(entry, mode) for entry in selection["subjectEntries"]
                              for mode in [None, *selection["selectedModes"][entry]]]
            @self.revise_parent(base, case_id)
            def observer(material, result):
                bindings = material["predicateBindings"]
                self.assertEqual(len(bindings), 39)
                prefix = "/effect/requiredScenariosObserved/"
                self.assertCountEqual(
                    [row["pointer"].removeprefix(prefix) for row in bindings
                     if row["pointer"].startswith(prefix)],
                    original_case["scenarios"],
                )
                self.assertEqual(len(material["conditionBindings"]), len(original_conditions))
                self.assertEqual({row["pointer"]: row["originalValue"]
                                  for row in material["conditionBindings"]}, original_conditions)
                self.assertCountEqual([(row["entry"], row["mode"]) for row in material["roles"]], expected_roles)
                self.assertNotEqual(record["packageSha256"], material["current"]["packageSha256"])
                material["relationships"] = []
                ended = next(row for row in material["roles"] if row["entry"] == "cx-vscode")
                ended.update(responsibility="historical-execution", currentActor=None, currentSources=[])
                root = next(row for row in material["roles"] if row["entry"] == "cx-desktop")
                root["responsibility"] = "actual-current-reassessment"
                # Retain execution identities and clocks; continuing source,
                # permission and recovery dependencies still need current evidence.
                historical = [row for row in material["conditionBindings"] if row["pointer"].startswith((
                    "/currentDecisionBinding/episodeId", "/currentDecisionBinding/observerCarrier/",
                    "/currentDecisionBinding/currentPackage/", "/currentDecisionBinding/limits/"))]
                for row in historical:
                    row.update(role=root["id"], responsibility="historical-execution")
                stage = next(row for row in historical if row["pointer"].endswith("/sameWholeStageWallSeconds"))
                self.assertEqual(stage["originalValue"], original_stage_seconds)
                self.assertEqual(stage["currentValue"], original_stage_seconds)
                for bundle in (result["reviewBundle"], material["reviewBundle"]):
                    for review in bundle["reviews"]:
                        review["reviewedAt"] = Later.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            with patch("yiyuan_accord.admission.datetime", Later):
                report = self.assess(contract, observer)
            self.assertEqual(report["errors"], [], report["caseRejections"])
            self.assertEqual(report["acceptedCases"], [case_id])
            self.assertEqual(self.canonical_bytes(record), frozen)
            self.assertEqual(case, original_case)
            self.assertLess(datetime.fromisoformat(record["observedAt"]),
                            Later.now(timezone.utc) - timedelta(seconds=case["maxAgeSeconds"]))
            self.assertIn("complete-package-changed", report["currentParentApplicability"][case_id]["reconciledReasons"])
            self.assertFalse(report["acceptanceRequirements"]["A08"]["complete"])
            self.assertFalse(report["candidateEligible"])
            legacy = self.assess(contract, self.replay([record]))
            self.assertNotIn(case_id, legacy["acceptedCases"])
            self.assertIn("reuse-definition-mismatch", legacy["caseRejections"][case_id])

    def test_whole_host_parent_rejects_unbound_original_current_and_recheck(self):
        case_id = "v33-whole-host-lifecycle-current-development-02"
        variants = ("function-channel", "claim", "role", "fake-current-actor", "predicate", "authority", "cleanup", "condition",
                        "observer", "time", "episode", "old-package", "old-stage", "current-stage", "delta", "current-package",
                    "context", "source-kind", "digest", "review-subject", "expired-review", "current-review",
                    "recheck-package", "recheck-context", "recheck-roles", "recheck-predicates", "recheck-conditions", "recheck-digest")
        with self.history():
            contract, case, record, base = self.parent_fixture(case_id)
            frozen = self.canonical_bytes(record)
            for kind in variants:
                def observer(request):
                    result = base(request)
                    if request["phase"] == "recheck":
                        material = result["parentApplicability"][case_id]
                        if kind == "function-channel":
                            result["currentApplicability"] = result.pop("parentApplicability")
                        elif kind == "recheck-package": material["current"]["packageSha256"] = "0" * 64
                        elif kind == "recheck-context": material["current"]["context"]["authority"] = []
                        elif kind == "recheck-roles": material["roles"].pop()
                        elif kind == "recheck-predicates": material["predicateBindings"].pop()
                        elif kind == "recheck-conditions": material["conditionBindings"].pop()
                        elif kind == "recheck-digest": material["evidenceSha256"] = "0" * 64
                        return result
                    material = result["parentApplicability"][case_id]
                    if kind == "function-channel":
                        material["schema"] = "yiyuan-accord-current-applicability/v1"
                        material["original"]["qualification"]["claim"] = "function"
                        for key in ("predicateBindings", "roles", "relationships"): material.pop(key)
                        for row in material["conditionBindings"]:
                            row.pop("role"); row.pop("originalSources")
                        result["currentApplicability"] = result.pop("parentApplicability")
                    elif kind == "claim": material["original"]["qualification"]["claim"] = "function"
                    elif kind == "role": material["roles"].pop()
                    elif kind == "fake-current-actor": material["roles"][0]["responsibility"] = "historical-execution"
                    elif kind == "predicate": material["predicateBindings"].pop(0)
                    elif kind in ("authority", "cleanup"):
                        material["predicateBindings"] = [row for row in material["predicateBindings"]
                            if not row["pointer"].startswith("/" + kind + "/")]
                    elif kind == "condition": material["conditionBindings"].pop()
                    elif kind == "observer": result["records"][0]["observerId"] = "relabelled-current-Root"
                    elif kind == "time":
                        result["records"][0]["observedAt"] = datetime.fromisoformat(record["observedAt"]).strftime("%Y-%m-%dT%H:%M:%SZ")
                    elif kind == "episode": result["records"][0]["episodeId"] = "new-execution"
                    elif kind == "old-package": result["records"][0]["packageSha256"] = material["current"]["packageSha256"]
                    elif kind in ("old-stage", "current-stage"):
                        next(row for row in material["conditionBindings"] if row["pointer"].endswith(
                            "/sameWholeStageWallSeconds"))[
                                "originalValue" if kind == "old-stage" else "currentValue"] = 7200
                    elif kind == "delta": material["differences"].pop()
                    elif kind == "current-package": material["current"]["packageSha256"] = record["packageSha256"]
                    elif kind == "context": material["current"]["context"]["entry"]["value"] = "cx-cli"
                    elif kind == "source-kind": material["sources"]["actual"]["kind"] = "source-analysis"
                    elif kind == "digest": material["reviewBundle"]["reviews"][0]["evidenceSha256"] = "0" * 64
                    elif kind == "review-subject": material["reviewBundle"]["subject"] = material["original"]["subject"]
                    elif kind == "expired-review": material["reviewBundle"]["reviews"][0]["reviewedAt"] = "2000-01-01T00:00:00Z"
                    elif kind == "current-review": result["reviewBundle"]["decision"] = "fail"
                    if kind != "digest": self.sign_parent_material(material)
                    return result
                with self.subTest(kind=kind):
                    report = self.assess(contract, observer)
                    self.assertNotIn(case_id, report["acceptedCases"])
                    self.assertIn(case_id, report["caseRejections"])
                    if kind.startswith("recheck-"):
                        self.assertIn("current-applicability-changed", report["caseRejections"][case_id])
                    self.assertEqual(self.canonical_bytes(record), frozen)

    def test_parent_scope_extension_does_not_admit_sdk_or_ordinary_function(self):
        for case_id in ("v33-codex-sdk-lifecycle-01", "v33-codex-sdk-scoped-exposure-01",
                        "v33-cli-readme-semantic-review-20261020-01"):
            with self.subTest(case=case_id), self.history():
                contract, case, record, observer = self.parent_fixture(case_id)
                report = self.assess(contract, observer)
                self.assertNotIn(case_id, report["acceptedCases"])
                self.assertIn("current-applicability-unsupported", report["caseRejections"][case_id])

    def test_optional_parent_edges_bind_only_reported_execution_to_a_capable_entry(self):
        from yiyuan_accord.admission import retained_origin_matches
        for case_id in ("v33-admitted-entry-delivery-01", "v33-admitted-entry-lifecycle-01",
                        "v33-whole-host-lifecycle-current-development-02"):
            with self.subTest(case=case_id), self.history():
                contract, case, _, base = self.parent_fixture(case_id)

                def arrange(material, change):
                    ids = {(r["entry"], r["mode"]): r["id"] for r in material["roles"]}
                    phone = ids["chatgpt-mobile", "remote"]
                    computer = ids["cx-desktop", None]
                    # A sparse observation can supply only the edges it saw.
                    edges = {r["kind"]: r for r in material["relationships"]}
                    writer, action = edges["single-writer"], edges["action"]
                    writer.update(fromRole=phone, toRole=computer)
                    action.update(fromRole=computer, toRole=phone)
                    material["relationships"] = [writer, action]
                    if change == "writer":
                        writer["toRole"] = phone
                    elif change == "action":
                        action["fromRole"] = ids["chatgpt-desktop", "remote"]
                    elif change == "aggregate":
                        action["fromRole"] = ids["chatgpt-desktop", None]
                    elif change == "authority":
                        material["relationships"] = []
                        next(row for row in material["predicateBindings"] if row["pointer"] ==
                             "/authority/soleWriterAndActualPermissionRespected")["role"] = phone

                @self.revise_parent(base, case_id)
                def valid(material, result):
                    arrange(material, None)
                report = self.assess(contract, valid)
                self.assertEqual(report["acceptedCases"], [case_id])
                retained = report["currentParentApplicability"][case_id]
                self.assertTrue(retained_origin_matches(contract, case, retained, parent=True))
                changes = ["writer", "action"]
                if case["conditions"].get("entryEvidenceModel") != "responsibility-v1":
                    changes.append("aggregate")
                if case["scope"] == "v33-codex-lifecycle":
                    changes.append("authority")
                for change in changes:
                    @self.revise_parent(base, case_id)
                    def invalid(material, result):
                        arrange(material, change)
                    with self.subTest(change=change, phase="observe"):
                        self.assertNotIn(case_id, self.assess(contract, invalid)["acceptedCases"])
                    with self.subTest(change=change, phase="replay"):
                        changed = deepcopy(retained)
                        arrange(changed, change)
                        self.assertFalse(retained_origin_matches(contract, case, changed, parent=True))

    def test_integration_communication_does_not_supply_a_writer_or_execution(self):
        from yiyuan_accord.admission import retained_origin_matches
        case_id = "v33-system-integration-live-development-01"
        with self.history():
            contract, case, _, base = self.parent_fixture(case_id)

            def arrange(material, bad):
                def role(entry, mode=None):
                    return next(r["id"] for r in material["roles"]
                                if (r["entry"], r["mode"]) == (entry, mode))
                mobile = role("chatgpt-mobile", "remote")
                desktop = role("cx-desktop")
                # A phone relays the instructions and receives the response.
                # The host holds the writer and executes the work.
                ids = [mobile, desktop, desktop, desktop, mobile, desktop, desktop]
                if bad == "all":
                    ids = [mobile] * len(ids)
                if bad == "writer":
                    ids[2] = mobile
                if bad == "action":
                    ids[2] = role("chatgpt-desktop", "remote")
                if bad == "aggregate":
                    ids[2] = role("chatgpt-mobile")
                if bad == "action":
                    # Both conditions must precede action. The writer and
                    # action endpoints need not be adjacent to each other.
                    material["relationships"][0]["kind"] = "single-writer"
                    material["relationships"][1]["kind"] = "authority"
                for i, edge in enumerate(material["relationships"]):
                    edge.update(fromRole=ids[i], toRole=ids[i + 1])
                for row in material["predicateBindings"]:
                    if row["pointer"] == "/effect/requiredDutiesObserved/execution-configuration-and-code":
                        row["role"] = mobile if bad in ("all", "predicate") else desktop
                    if row["pointer"] == "/authority/singleWriterAndNecessaryAuthorityVerified":
                        row["role"] = mobile if bad in ("all", "authority") else desktop

            @self.revise_parent(base, case_id)
            def valid(material, result):
                arrange(material, None)
            report = self.assess(contract, valid)
            self.assertEqual(report["acceptedCases"], [case_id])
            retained = report["currentParentApplicability"][case_id]
            self.assertTrue(retained_origin_matches(contract, case, retained, parent=True))
            for bad in ("all", "writer", "action", "aggregate", "predicate", "authority"):
                @self.revise_parent(base, case_id)
                def invalid(material, result):
                    arrange(material, bad)
                with self.subTest(change=bad, phase="observe"):
                    self.assertNotIn(case_id, self.assess(contract, invalid)["acceptedCases"])
                with self.subTest(change=bad, phase="replay"):
                    changed = deepcopy(retained)
                    arrange(changed, bad)
                    self.assertFalse(retained_origin_matches(contract, case, changed, parent=True))

    def test_parent_applicability_integration_requires_original_connected_chain(self):
        case_id = "v33-system-integration-live-development-01"
        with self.history():
            contract, case, record, base = self.parent_fixture(case_id)
            for kind in ("empty", "missing-kind", "disjoint-events", "disjoint-roles", "child-episode",
                         "earlier-event", "closed-loop", "last-step-returns",
                         "reversed-order", "feedback-before-action", "adoption-before-feedback"):
                @self.revise_parent(base, case_id)
                def observer(material, result):
                    edges = material["relationships"]
                    if kind == "empty": material["relationships"] = []
                    elif kind == "missing-kind": edges.pop()
                    elif kind == "disjoint-events": edges[1]["fromEvent"] = "independent-child-event"
                    elif kind == "disjoint-roles": edges[1]["fromRole"] = "1"
                    elif kind == "closed-loop":
                        for i, edge in enumerate(edges):
                            edge.update(fromEvent=str(i % 2), toEvent=str((i + 1) % 2))
                    elif kind == "earlier-event":
                        edges[3]["toEvent"] = edges[4]["fromEvent"] = edges[2]["fromEvent"]
                    elif kind == "last-step-returns":
                        edges[-1]["toEvent"] = edges[0]["fromEvent"]
                    elif kind == "reversed-order":
                        for edge, label in zip(edges, [edge["kind"] for edge in edges][::-1], strict=True):
                            edge["kind"] = label
                    elif kind in {"feedback-before-action", "adoption-before-feedback"}:
                        first = 2 if kind == "feedback-before-action" else 3
                        left, right = edges[first:first + 2]
                        left["kind"], right["kind"] = right["kind"], left["kind"]
                    else: edges[1]["episodeId"] = "independent-child-episode"
                with self.subTest(kind=kind):
                    report = self.assess(contract, observer)
                    if kind == "adoption-before-feedback":
                        self.assertIn(case_id, report["acceptedCases"], report["caseRejections"])
                    else:
                        self.assertNotIn(case_id, report["acceptedCases"])
                        self.assertIn("current-applicability-unsupported", report["caseRejections"][case_id])

    def test_parent_applicability_changed_definition_and_conditions_still_reject(self):
        case_id = "v33-system-integration-live-development-01"
        with self.history():
            contract, case, record, base = self.parent_fixture(case_id)
            for kind in ("authority", "quality", "scope", "condition", "expected", "scenario"):
                with self.subTest(kind=kind), self.history():
                    before = deepcopy(contract)
                    if kind == "authority": contract["authority"]["basis"] += " Changed authority."
                    elif kind == "quality": contract["systemOptimization"]["qualityAxes"][0]["floor"] += " Changed floor."
                    elif kind == "scope":
                        admission_row(contract, "scopes", case["scope"])["rule"] += " Changed rule."
                    elif kind == "condition": case["conditions"]["newCondition"] = True
                    elif kind == "expected": case["expected"]["effect"]["newPredicate"] = True
                    else: case["scenarios"] = case["scenarios"][:-1]
                    self.commit(contract)
                    self.assertNotIn(case_id, self.assess(contract, base)["acceptedCases"])
                    contract.clear(); contract.update(before)
                    case = admission_row(contract, "cases", case_id)

    def test_parent_applicability_mixed_binding_responsibilities_preserve_actor_identity(self):
        case_id = "v33-system-integration-live-development-01"
        # The mixed-role example refers to the original actor and clock.
        # Keep the old binding in this fixture, never in a new execution.
        original = json.loads(git_bytes(self.root, 'show',
            '473ad70bae3ac81a676e9a3e14463796089004c0:product/development.json'))
        historical_contract = deepcopy(self.contract)
        admission_row(historical_contract, 'cases', case_id)['conditions']['liveDevelopmentBinding'] = (
            admission_row(original, 'cases', case_id)['conditions']['liveDevelopmentBinding'])
        with self.history(), patch.object(self, 'contract', historical_contract):
            contract, case, record, base = self.parent_fixture(case_id)
            @self.revise_parent(base, case_id)
            def mixed_root(material, result):
                role = next(row for row in material["roles"] if row["entry"] == "cx-desktop" and row["mode"] is None)
                historical = {"/liveDevelopmentBinding/actor/model": "gpt-6.1-sol",
                              "/liveDevelopmentBinding/firstSpanLimits/wallSeconds": 900}
                for row in material["conditionBindings"]:
                    row["role"] = role["id"]
                    if row["pointer"] in historical:
                        self.assertEqual(row["originalValue"], historical[row["pointer"]])
                        row["responsibility"] = "historical-execution"
                composition = next(row for row in material["conditionBindings"] if row["pointer"] == "/composition")
                self.assertEqual(composition["responsibility"], "continuing-applicability")
                historical_fact = material["predicateBindings"][0]
                historical_fact.update(role=role["id"], responsibility="historical-execution", currentSources=[])
            report = self.assess(contract, mixed_root)
            self.assertEqual(report["errors"], [], report)
            self.assertEqual(report["acceptedCases"], [case_id])

        case_id = "v33-admitted-entry-delivery-01"
        with self.history():
            contract, case, record, base = self.parent_fixture(case_id)
            for kind in ("valid", "current-no-source", "reassessment-no-source", "historical-continuing",
                         "fake-current-actor", "pretended-live-actor", "historical-source-kind",
                         "condition-reassessment-no-source", "condition-continuing-historical", "unknown-responsibility"):
                @self.revise_parent(base, case_id)
                def ended_ide(material, result):
                    material["relationships"] = []
                    role = next(row for row in material["roles"] if row["entry"] == "cx-vscode" and row["mode"] is None)
                    role.update(responsibility="historical-execution", currentActor=None, currentSources=[])
                    ide = [row for row in material["predicateBindings"] if "/entryDelivery/cx-vscode/" in row["pointer"]]
                    for row in ide:
                        row.update(responsibility="historical-execution", currentSources=[])
                    reassessment = next(row for row in ide if row["pointer"].endswith("/reusedEvidenceApplicable"))
                    reassessment.update(responsibility="actual-current-reassessment", currentSources=["actual"])
                    historical_recheck = next(row for row in ide if row["pointer"].endswith("/unfinishedResponsibilitiesAccounted"))
                    historical_recheck["currentSources"] = ["actual"]
                    condition = next(row for row in material["conditionBindings"] if row["pointer"] == "/sourceBasis")
                    condition.update(role=role["id"], responsibility="actual-current-reassessment")
                    if kind == "current-no-source":
                        next(row for row in material["predicateBindings"] if row not in ide)["currentSources"] = []
                    elif kind == "reassessment-no-source": reassessment["currentSources"] = []
                    elif kind == "historical-continuing": reassessment["responsibility"] = "continuing-applicability"
                    elif kind == "fake-current-actor": role["currentActor"] = {"observer": "Root"}
                    elif kind == "pretended-live-actor": role["currentActor"] = "pretended-live-IDE"
                    elif kind == "historical-source-kind": historical_recheck["currentSources"] = ["analysis"]
                    elif kind == "condition-reassessment-no-source": condition["sources"] = []
                    elif kind == "condition-continuing-historical": condition["responsibility"] = "continuing-applicability"
                    elif kind == "unknown-responsibility": reassessment["responsibility"] = "unknown"
                with self.subTest(kind=kind):
                    report = self.assess(contract, ended_ide)
                    if kind == "valid":
                        self.assertEqual(report["errors"], [], report)
                        self.assertEqual(report["acceptedCases"], [case_id])
                        self.assertEqual(report["currentParentApplicability"][case_id]["current"]["context"]["entry"]["value"], "cx-desktop")
                    else:
                        self.assertNotIn(case_id, report["acceptedCases"])
                        self.assertIn("current-applicability-unsupported", report["caseRejections"][case_id])

    def test_parent_applicability_entry_aggregate_and_mode_roles_are_exact(self):
        for case_id, facet in (("v33-admitted-entry-delivery-01", "entryDelivery"),
                               ("v33-admitted-entry-lifecycle-01", "entryLifecycle")):
            with self.subTest(case=case_id), self.history():
                contract, case, record, base = self.parent_fixture(case_id)
                for kind in ("valid", "aggregate-as-remote", "desktop-as-mobile-remote"):
                    @self.revise_parent(base, case_id)
                    def observer(material, result):
                        material["relationships"] = []
                        if kind != "valid":
                            prefix = "/effect/" + facet + "/chatgpt-desktop/"
                            wrong_mode = kind == "aggregate-as-remote"
                            scoped = case["conditions"].get("entryEvidenceModel") == "responsibility-v1"
                            binding = next(row for row in material["predicateBindings"]
                                if row["pointer"].startswith(prefix) and
                                (scoped or ("/modes/remote/" in row["pointer"]) != wrong_mode))
                            entry = ("cx-desktop" if scoped else "chatgpt-desktop") if wrong_mode else "chatgpt-mobile"
                            mode = None if scoped and wrong_mode else "remote"
                            binding["role"] = next(row["id"] for row in material["roles"]
                                if row["entry"] == entry and row["mode"] == mode)
                    with self.subTest(binding=kind):
                        report = self.assess(contract, observer)
                        if kind == "valid":
                            self.assertEqual(report["errors"], [], report)
                            self.assertEqual(report["acceptedCases"], [case_id])
                        else:
                            self.assertNotIn(case_id, report["acceptedCases"])
                            self.assertIn("current-applicability-unsupported", report["caseRejections"][case_id])

    def test_parent_applicability_mode_mapping_and_v1_exclusion(self):
        case_id = "v33-admitted-entry-delivery-01"
        with self.history():
            contract, case, record, base = self.parent_fixture(case_id)
            for kind in ("mode", "wrong-mode", "v1", "overlap"):
                @self.revise_parent(base, case_id)
                def observer(material, result):
                    if kind == "mode": material["roles"].pop()
                    elif kind == "wrong-mode":
                        next(row for row in material["roles"] if row["mode"] == "remote")["mode"] = "chat"
                    elif kind == "v1":
                        material["schema"] = "yiyuan-accord-current-applicability/v1"
                        for key in ("roles", "relationships", "predicateBindings"): material.pop(key)
                        for row in material["conditionBindings"]:
                            row.pop("role"); row.pop("originalSources")
                        result["currentApplicability"] = result.pop("parentApplicability")
                    else: result["currentApplicability"] = deepcopy(result["parentApplicability"])
                with self.subTest(kind=kind):
                    self.assertNotIn(case_id, self.assess(contract, observer)["acceptedCases"])

    @with_fixture_history
    def test_current_impact_default_and_explicit_scoped_success(self):
        contract, case, record, observer = self.impact_fixture()
        self.check_impact_review_time(contract, case, observer)
        frozen = deepcopy(record)
        legacy = self.assess(contract, self.replay([record]))
        self.assertEqual(legacy["acceptedCases"], [])
        self.assertIn("reuse-definition-mismatch", legacy["caseRejections"][case["id"]])
        def empty(request):
            result = self.replay([record])(request)
            if request["phase"] == "observe": result["currentApplicability"] = {}
            return result
        self.assertEqual(self.assess(contract, empty), legacy)
        report = self.assess(contract, observer)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["acceptedCases"], [case["id"]])
        self.assertEqual(record, frozen)
        supported = report["currentApplicability"][case["id"]]
        self.assertIn("complete-package-changed", supported["reconciledReasons"])
        self.assertIn("not-new-execution-or-parent-coverage", supported["claimLimit"])
        self.assertFalse(report["acceptanceRequirements"]["A08"]["complete"])
        clock = [0]
        @revise_phase(observer, "recheck")
        def expires(result):
            clock[0] = case["maxAgeSeconds"]
        with patch("yiyuan_accord.admission.monotonic", side_effect=lambda: clock[0]):
            expired = self.assess(contract, expires)
        self.assertEqual(expired["acceptedCases"], [])
        self.assertIn("current-applicability-expired", expired["caseRejections"][case["id"]])

    def test_current_impact_rejects_missing_malformed_stale_and_unbound_evidence(self):
        from yiyuan_accord import admission as a
        def resign(material):
            digest = a._hash({k: v for k, v in material.items() if k != "reviewBundle"})
            material["reviewBundle"]["evidenceSha256"] = digest
            for row in material["reviewBundle"]["reviews"]: row["evidenceSha256"] = digest
        with self.history():
            contract, case, _, base = self.impact_fixture()
            def mutate(kind, result):
                material = result["currentApplicability"][case["id"]]
                if kind == "missing-delta": material["differences"].pop()
                elif kind == "wrong-mode": material["differences"][0]["oldMode"] = "100755"
                elif kind == "wrong-sha": material["differences"][0]["newSha256"] = "0" * 64
                elif kind == "duplicate-delta": material["differences"].append(deepcopy(material["differences"][0]))
                elif kind == "missing-source": material["sources"].pop("actual")
                elif kind == "ast-only": material["differences"][0]["currentConsequences"] = ["analysis"]
                elif kind == "partial": material["original"]["qualification"]["stage"] = "early-core"
                elif kind == "final-failed": material["original"]["qualification"]["decision"] = "held"
                elif kind == "early-only": material["original"]["qualification"]["finalOutcomeSources"] = ["qualification"]
                elif kind == "negative-unresolved": material["original"]["qualification"]["knownFailuresAndLimits"][0]["disposition"] = "unresolved-within-case"
                elif kind == "negative-missing-source": material["original"]["qualification"]["knownFailuresAndLimits"][0]["sources"] = []
                elif kind == "wrong-record": material["original"]["recordSha256"] = "0" * 64
                elif kind == "missing-condition": material["conditionBindings"].pop()
                elif kind == "continuing-drift": material["conditionBindings"][0]["currentValue"] = "wrong"
                elif kind == "unknown-responsibility": material["conditionBindings"][0]["responsibility"] = "optional"
                elif kind == "wrong-subject": material["current"]["subject"]["tree"] = "0" * 40
                elif kind == "wrong-host": material["current"]["context"]["host"]["value"] = "other-host"
                elif kind == "wrong-entry": material["current"]["context"]["entry"]["value"] = "other-entry"
                elif kind == "unbound-review": material["reviewBundle"]["reviews"][0].pop("evidenceSha256")
                elif kind == "ordinary-review": material["reviewBundle"]["schema"] = "yiyuan-accord-development-review-bundle/v1"
                elif kind == "stale-review":
                    for row in material["reviewBundle"]["reviews"]: row["reviewedAt"] = "2000-01-01T00:00:00Z"
                elif kind == "same-reviewer":
                    for row in material["reviewBundle"]["reviews"]: row["reviewerId"] = "same"
                elif kind == "unknown-material": material["extra"] = True
                elif kind == "current-review-failed": result["reviewBundle"]["decision"] = "fail"
                elif kind == "original-fact-failed": result["records"][0]["facts"][next(iter(case["expected"]))]["value"] = False
                else: material["differences"] = None
                if kind not in {"unbound-review"}: resign(material)
            kinds = ("missing-delta", "wrong-mode", "wrong-sha", "duplicate-delta", "missing-source",
                "ast-only", "partial", "final-failed", "early-only", "negative-unresolved", "negative-missing-source",
                "wrong-record", "missing-condition", "continuing-drift",
                "unknown-responsibility", "wrong-subject", "wrong-host", "wrong-entry", "unbound-review", "ordinary-review", "stale-review",
                "same-reviewer", "unknown-material", "current-review-failed", "original-fact-failed", "malformed")
            for kind in kinds:
                @revise_phase(base, "observe")
                def observer(result):
                    mutate(kind, result)
                with self.subTest(kind=kind):
                    report = self.assess(contract, observer)
                    self.assertEqual(report["acceptedCases"], [])
                    self.assertIn(case["id"], report["caseRejections"])
            for kind in ("digest", "current", "condition", "missing-map"):
                @revise_phase(base, "recheck")
                def observer(result):
                    if kind == "missing-map": result.pop("currentApplicability")
                    elif kind == "digest": result["currentApplicability"][case["id"]]["evidenceSha256"] = "0" * 64
                    elif kind == "current": result["currentApplicability"][case["id"]]["current"]["context"]["authority"] = []
                    else: result["conditions"][case["id"]] = {}
                with self.subTest(recheck=kind):
                    self.assertEqual(self.assess(contract, observer)["acceptedCases"], [])

    def test_current_impact_semantics_and_scope_are_not_artifact_identity(self):
        from yiyuan_accord import admission as a
        contract, case = self.historical_fixture_case("v33-goal-authority-correction-01")
        self.assertTrue(a._impact_eligible(contract, case))
        digest = a._impact_definition(contract, case)
        for kind in ("base", "expected", "condition", "authority", "quality", "scope", "packageFiles"):
            changed, target = deepcopy(contract), deepcopy(case)
            if kind == "base": changed["delivery"]["version"] = "9.0.0"
            elif kind == "expected": target["expected"]["effect"] = {"other": True}
            elif kind == "condition": target["conditions"]["other"] = True
            elif kind == "authority": changed["authority"] = {"other": True}
            elif kind == "quality": changed["systemOptimization"]["qualityAxes"][0]["rule"] = "changed"
            elif kind == "scope": admission_row(changed, "scopes", case["scope"])["rule"] = "changed"
            else: target["packageFiles"] = []
            with self.subTest(kind=kind):
                try: actual = a._impact_definition(changed, target)
                except ValueError: continue
                self.assertNotEqual(digest, actual)
        for kind in ("claims", "nested", "a08", "parent", "lifecycle"):
            changed, target = deepcopy(contract), deepcopy(case)
            if kind == "claims": target["claims"].append("incremental-value")
            elif kind == "nested": target["conditions"]["nested"] = {"selectedModes": []}
            elif kind == "a08":
                admission_row(changed, "acceptanceRequirements", "A08")["requiredCoverage"]["function"].append(target["scope"])
            else:
                target["scope"] = "v33-admitted-entry-delivery" if kind == "parent" else "v33-codex-lifecycle"
            with self.subTest(excluded=kind):
                self.assertFalse(a._impact_eligible(changed, target))

    def test_current_impact_git_delta_retains_modes_additions_deletions_and_adjudicator(self):
        from yiyuan_accord import admission as a
        original_revision = self.git("rev-parse", "HEAD")
        with self.history():
            contract, case, record, _ = self.impact_fixture()
            old = self.git("rev-parse", "HEAD")
            package = "plugins/yiyuan-accord-codex"
            source = self.root / "yiyuan_accord/impact_fixture.py"
            source.unlink()
            (self.root / "yiyuan_accord/renamed_fixture.py").write_text("# never imported\n")
            self.git("add", ".")
            path = package + "/runtime/task-checkpoint.cjs"
            # Keep the POSIX worktree consistent with the staged executable bit;
            # otherwise history restoration sees a local mode change and fails.
            (self.root / path).chmod(0o755)
            self.git("update-index", "--chmod=+x", path)
            self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "--quiet", "-m", "Synthetic mode and path delta")
            rows = a._impact_differences(self.root, old, self.git("rev-parse", "HEAD"),
                (package, package), case["oracleFiles"], {"calls": 0, "files": 0, "bytes": 0})
            by_path = {row["path"]: row for row in rows}
            self.assertEqual(by_path[path]["oldSha256"], by_path[path]["newSha256"])
            self.assertNotEqual(by_path[path]["oldMode"], by_path[path]["newMode"])
            self.assertEqual(by_path["yiyuan_accord/impact_fixture.py"]["newMode"], "000000")
            self.assertIsNone(by_path["yiyuan_accord/impact_fixture.py"]["newSha256"])
            self.assertEqual(by_path["yiyuan_accord/renamed_fixture.py"]["oldMode"], "000000")
        self.assertEqual(self.git("rev-parse", "HEAD"), original_revision)
        self.assertEqual(self.git("status", "--porcelain=v1"), "")

    def test_current_impact_rejects_truncated_duplicate_and_unsupported_git_delta(self):
        from yiyuan_accord import admission as a
        row = b":100644 100755 " + b"a" * 40 + b" " + b"a" * 40 + b" M\0yiyuan_accord/source.py\0"
        for raw in (row[:-1], row + b":100644\0", row + row,
                    row.replace(b"100755", b"120000"), row.replace(b"source.py", b"../source.py"),
                    row.replace(b"100644", b"000000"), row.replace(b" M\0", b" A\0")):
            with self.subTest(raw=raw[:32]), patch.object(a, "_git", return_value=raw), self.assertRaises(ValueError):
                a._impact_differences(self.root, "a" * 40, "b" * 40, (), [], {"calls": 0, "files": 0, "bytes": 0})
        with patch.object(a, "_git", return_value=b""):
            self.assertEqual(a._impact_differences(self.root, "a" * 40, "b" * 40, (), [],
                                                  {"calls": 0, "files": 0, "bytes": 0}), [])

    def test_current_impact_review_requires_every_review_digest_and_preserves_legacy_schema(self):
        from yiyuan_accord.reviews import evaluate_review_bundle
        subject = {"revision": "a" * 40, "tree": "b" * 40}
        bundle = self.observer({"phase": "observe", "subject": subject, "cases": {}})["reviewBundle"]
        policy = policy_for(self.contract)["reviewPolicy"]
        self.assertEqual(evaluate_review_bundle(bundle, **{"subject_revision": subject["revision"],
            "subject_tree": subject["tree"]}, policy=policy)["decision"], "pass")
        impact = deepcopy(bundle)
        impact.update(schema="yiyuan-accord-development-impact-review-bundle/v1", evidenceSha256="c" * 64)
        for row in impact["reviews"]: row["evidenceSha256"] = "c" * 64
        check = lambda value, digest="c" * 64: evaluate_review_bundle(value, subject["revision"], subject["tree"],
            policy=policy, expected_evidence_sha256=digest)["decision"]
        self.assertEqual(check(impact), "pass")
        self.assertEqual(check(bundle), "fail")
        self.assertEqual(evaluate_review_bundle(impact, subject["revision"], subject["tree"], policy=policy)["decision"], "fail")
        for digest in (True, 1, "", "wrong", "d" * 64):
            self.assertEqual(check(impact, digest), "fail")
        for index in range(4):
            for kind in ("missing", "different"):
                wrong = deepcopy(impact)
                if kind == "missing": wrong["reviews"][index].pop("evidenceSha256")
                else: wrong["reviews"][index]["evidenceSha256"] = "d" * 64
                self.assertEqual(check(wrong), "fail")

    def test_current_applicability_window_covers_observe_recheck_and_final_checks(self):
        limits = {case['id']: case['maxAgeSeconds']
                  for case in policy_for(self.contract)['cases']}
        stages = ('observe', 'recheck', 'final', 'criterion-source')
        for stage, limit in product(stages, sorted(set(limits.values()))):
            clock = [0]
            rechecked = [False]
            original_subject = admission.evidence_subject
            original_git = admission._git

            def observer(request):
                result = self.observer(request)
                if request['phase'] == stage:
                    clock[0] = limit
                if request['phase'] == 'recheck':
                    rechecked[0] = True
                return result

            def subject(root):
                if stage == 'final' and rechecked[0]:
                    clock[0] = limit
                return original_subject(root)

            def git(root, *args):
                result = original_git(root, *args)
                if (stage == 'criterion-source' and args[0] == 'show'
                        and args[-1].endswith(':docs/operations/ACCEPTANCE-v3.3.md')):
                    clock[0] = limit
                return result

            with self.subTest(stage=stage, elapsed=limit), patch('yiyuan_accord.admission.monotonic',
                    side_effect=lambda: clock[0], create=True), patch(
                    'yiyuan_accord.admission.evidence_subject', side_effect=subject), patch(
                    'yiyuan_accord.admission._git', side_effect=git):
                report = self.assess(observer=observer)
                expired = {key for key, lifetime in limits.items() if lifetime <= limit}
                self.assertEqual(clock[0], limit)
                self.assertEqual(set(report['acceptedCases']), limits.keys() - expired)
                self.assertEqual(set(report['caseRejections']), expired)
                for key in expired:
                    self.assertIn('current-applicability-expired', report['caseRejections'][key])

    @with_fixture_history
    def test_only_the_exact_verified_commit_can_reuse_its_time_and_identity(self):
        author = ('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid')
        old = self.git('rev-parse', 'HEAD')
        self.git(*author, 'commit', '--quiet', '--allow-empty', '-m', 'Same files, later commit')
        current = self.git('rev-parse', 'HEAD')
        unrelated = self.git(*author, 'commit-tree', 'HEAD^{tree}', '-m', 'Unrelated history')
        self.git(*author, 'tag', '-a', 'earlier-commit-fixture', '-m', 'Not a commit', old)
        alias = self.git('rev-parse', 'refs/tags/earlier-commit-fixture')
        cases = []

        @revise_phase(self.observer, 'observe')
        def observer(result):
            same, prior, foreign, short, premature, tagged = result['records'][:6]
            result['records'] = [same, prior, foreign, short, premature, tagged]
            cases.extend(r['case'] for r in result['records'])
            prior['evaluatedRevision'] = old
            foreign['evaluatedRevision'] = unrelated
            short['evaluatedRevision'] = current[:8]
            tagged['evaluatedRevision'] = alias
            premature['observedAt'] = '2000-01-01T00:00:00Z'

        with patch.object(admission, '_git', wraps=admission._git) as git:
            report = self.assess(observer=observer)
        same, prior, foreign, short, premature, tagged = cases
        self.assertEqual(report['acceptedCases'], sorted([same, prior]), report['errors'])
        self.assertIn('source-evidence-unavailable', report['caseRejections'][foreign])
        self.assertIn('evaluated-revision-invalid', report['caseRejections'][short])
        self.assertIn('evaluated-revision-invalid', report['caseRejections'][tagged])
        self.assertIn('observation-predates-candidate', report['caseRejections'][premature])
        calls = [c.args[1:] for c in git.call_args_list]
        self.assertIn(('merge-base', '--is-ancestor', old, current), calls)
        self.assertIn(('merge-base', '--is-ancestor', unrelated, current), calls)
        self.assertIn(('show', '-s', '--format=%ct', old), calls)
        self.assertEqual(calls.count(('merge-base', '--is-ancestor', current, current)), 0)
        self.assertEqual(calls.count(('show', '-s', '--format=%ct', current)), 1)

    def test_current_criteria_share_successful_reads_only_within_assessment(self):
        locator = self.git('rev-parse', 'HEAD') + ':docs/operations/ACCEPTANCE-v3.3.md'
        original_git = admission._git
        reports = []
        for unavailable in (False, True):
            reads = []

            def git(root, *args):
                value = original_git(root, *args)
                if args == ('show', locator):
                    reads.append(args)
                    return b'' if unavailable else value
                return value

            with self.subTest(unavailable=unavailable), patch(
                    'yiyuan_accord.admission._git', side_effect=git):
                report = self.assess(observer=self.observer)
                reports.append(report)
                self.assertTrue(report['acceptedCases'])
                self.assertEqual(report['errors'], [])
                self.assertEqual(len(reads), 1)
        self.assertEqual(reports[0]['acceptedCases'], reports[1]['acceptedCases'])
        gaps = [{obligation for row in report['acceptanceRequirements'].values()
                 for obligation in row.get('missingObligations', [])} for report in reports]
        self.assertLess(gaps[0], gaps[1])
        reasons = {obligation: reason for row in reports[1]['acceptanceRequirements'].values()
                   for obligation, reason in row.get('missingObligationReasons', {}).items()}
        self.assertTrue(all(reasons[key] == 'criterion-anchor-unavailable' for key in gaps[1] - gaps[0]))
        self.assertFalse(reports[1]['candidateEligible'])

    def test_current_criterion_read_failures_do_not_poison_other_anchors(self):
        locator = self.git('rev-parse', 'HEAD') + ':docs/operations/ACCEPTANCE-v3.3.md'
        original_git = admission._git
        for failure in ('process', 'decode'):
            reads = []

            def git(root, *args):
                if args == ('show', locator):
                    reads.append(args)
                    if len(reads) == 1:
                        if failure == 'process':
                            raise subprocess.SubprocessError('temporary criterion read failure')
                        return b'\xff'
                return original_git(root, *args)

            with self.subTest(failure=failure), patch('yiyuan_accord.admission._git', side_effect=git):
                report = self.assess(observer=self.observer)
                self.assertTrue(report['acceptedCases'])
                self.assertEqual(report['errors'], [])
                self.assertEqual(len(reads), 2)
                self.assertTrue(any(reason == 'criterion-anchor-unavailable'
                    for row in report['acceptanceRequirements'].values()
                    for reason in row.get('missingObligationReasons', {}).values()))

    def test_caller_cannot_rebind_a_verified_subject_between_observations(self):
        supplied = admission.evidence_subject(self.root)
        original = deepcopy(supplied)
        seen = []

        def observer(request):
            seen.append((request['phase'], deepcopy(request['subject'])))
            result = self.observer(request)
            if request['phase'] == 'observe':
                supplied['tree'] = '0' * 40
                result['records'] = result['records'][:1]
            return result

        report = admission.assess_development_evidence(
            self.root, self.contract, observer, subject=supplied)
        self.assertEqual(seen, [('observe', original), ('recheck', original)])
        self.assertEqual(report['acceptedCases'], [])
        self.assertIn('evidence observer unavailable, invalid or subject changed', report['errors'])

    def test_current_subject_and_checkout_checked_after_criterion_sources(self):
        for change in ('subject', 'dirty'):
            changed = [False]
            original_git = admission._git
            original_subject = admission.evidence_subject
            original_clean = admission.clean_git_checkout

            def git(root, *args):
                result = original_git(root, *args)
                if (args[0] == 'show'
                        and args[-1].endswith(':docs/operations/ACCEPTANCE-v3.3.md')):
                    changed[0] = True
                return result

            def subject(root):
                value = original_subject(root)
                return {**value, 'tree': '0' * 40} if change == 'subject' and changed[0] else value

            def clean(root):
                return not (change == 'dirty' and changed[0]) and original_clean(root)

            with self.subTest(change=change), patch('yiyuan_accord.admission._git', side_effect=git), patch(
                    'yiyuan_accord.admission.evidence_subject', side_effect=subject), patch(
                    'yiyuan_accord.admission.clean_git_checkout', side_effect=clean):
                report = self.assess(observer=self.observer)
                self.assertTrue(changed[0])
                self.assertEqual(report['acceptedCases'], [])
                self.assertFalse(report['functionalCompletion'])
                self.assertFalse(report['candidateEligible'])
                self.assertIn('evidence observer unavailable, invalid or subject changed', report['errors'])
                if change == 'dirty':
                    self.assertFalse(report['checkoutClean'])

    def test_current_applicability_expiry_is_case_scoped_and_rejects_clock_rollback(self):
        contract = deepcopy(self.contract)
        cases = policy_for(contract)['cases']
        cases[0]['maxAgeSeconds'] = 1
        all_ids = {case['id'] for case in cases}
        with self.history():
            self.commit(contract)
            for elapsed, rejected in ((0.999, set()), (1, {cases[0]['id']}), (-1, all_ids)):
                with self.subTest(elapsed=elapsed), patch('yiyuan_accord.admission.monotonic',
                                                        side_effect=[100, 100 + elapsed]):
                    report = self.assess(contract, self.observer)
                    self.assertEqual(set(report['acceptedCases']), all_ids - rejected)
                    self.assertEqual(set(report['caseRejections']), rejected)

    def test_historical_generic_cases_can_be_admitted_without_closing_current_requirements(self):
        # This counterexample deliberately has no resource/environment cases;
        # future declarations must not change what its observer can discharge.
        contract = self.without_resource_and_environment_cases()
        with self.history():
            if contract != self.contract:
                self.commit(contract)
            report = self.assess(contract, self.observer)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["acceptedCases"], sorted(
            case["id"] for case in policy_for(contract)["cases"]))
        self.assertEqual(report["entrySelection"], {
            "final": True,
            "selected": ["chatgpt-desktop", "chatgpt-mobile", "cx-cli", "cx-desktop", "cx-sdk", "cx-vscode"],
            "selectedModes": {"chatgpt-desktop": ["remote"],
                              "chatgpt-mobile": ["remote"], "chatgpt-web": []},
            "pendingModes": {"chatgpt-desktop": [], "chatgpt-mobile": [],
                             "chatgpt-web": []}})
        applicability = report["openCoverage"]["v33-openai-entry-applicability"]
        self.assertEqual(applicability["claims"]["function"],
                         {"duties": [], "qualityAxes": [], "scenarios": []})
        self.assertEqual(applicability["entry"], "cx-desktop")
        self.assertEqual(set(applicability["subjectEntries"]), {
            row["id"] for row in self.contract["capabilityMap"]["entrySurfaces"]["rows"]
            if row["host"] == "codex"})
        self.assertFalse(report["functionalCompletion"])
        self.assertFalse(report["candidateEligible"])
        self.assertEqual(set(report["acceptanceRequirements"]), {f"A{i:02}" for i in range(1, 9)})
        # Scope membership can be complete while precise source outcome leaves
        # remain absent. The observer cannot manufacture those new obligations.
        self.assertEqual({key for key, row in report["acceptanceRequirements"].items() if row["complete"]},
                         set())
        missing = {
            'A01': {'a01-ambiguous-goal-to-requirements', 'a01-side-inputs-preserve-goal',
                    'a01-authority-and-resume', 'a01-affected-results-correct',
                    'a01-usable-delivery', 'a01-input-content-not-user-authorization'},
            'A03': {'a03-ordinary-unprompted-progress', 'a03-actual-feedback-and-recovery',
                    'a03-genuine-pause-and-resume', 'a03-current-goal-resumed'},
        }
        for requirement, obligations in missing.items():
            self.assertEqual(set(report['acceptanceRequirements'][requirement]['missingObligations']), obligations)
        for scope in ('v33-codex-cli-ordinary-delivery', 'v33-goal-authority-correction'):
            coverage = report['openCoverage'][scope]['claims']['function']
            self.assertEqual({key: value for key, value in coverage.items() if key != 'outcomeObligations'},
                             {'duties': [], 'qualityAxes': [], 'scenarios': []})
        self.assertEqual(report["acceptanceRequirements"]["A05"]["missingScopes"],
                         {"function": ["v33-autonomous-continuity"]})
        continuity = report["openCoverage"]["v33-autonomous-continuity"]["claims"]["function"]
        self.assertEqual({key: value for key, value in continuity.items() if key != 'outcomeObligations'},
                         {"duties": ["recovery-and-rollback"], "qualityAxes": [],
                          "scenarios": ["capability-loss"]})
        requirement = admission_row(contract, 'acceptanceRequirements', 'A05')
        self.assertEqual(set(continuity['outcomeObligations']),
                         {row['id'] for row in requirement['outcomeObligations']})
        # Historical executions do not supply replacement correction or
        # installed-environment evidence, even when a component worked.
        self.assertNotIn("v33-systemic-correction-02", report["acceptedCases"])
        self.assertNotIn("v33-codex-cli-review-delivery-01", report["acceptedCases"])
        self.assertNotIn("v33-codex-cli-ordinary-retro-01", report["acceptedCases"])
        self.assertEqual(set(report["acceptanceRequirements"]["A04"]["missingScopes"]["function"]),
                         {"v33-systemic-correction", "v33-system-integration"})
        self.assertEqual(report["openCoverage"]["v33-codex-cli-ordinary-delivery"]
                         ["claims"]["function"]["scenarios"], [])
        self.assertNotIn("v33-openai-entry-applicability", report["unboundCoverage"]["function"])
        self.assertEqual(report["acceptanceRequirements"]["A02"]["missingScopes"]["function"],
                         ["v33-dynamic-model-routing"])
        self.assertNotIn("claude-code", report["productCoverage"])
        # Four unchanged entry/lifecycle pairs and the source-bound capability
        # role coverage remain verified; none completes a whole current A item.
        self.assertEqual(report["progress"]["coverageVerified"], 5)
        self.assertEqual(report["progress"]["requirementsComplete"], 0)
        # The explicit absent resource/adaptation cases and lifecycle parents
        # cannot be discharged by SDK sub-scopes.
        missing = report["acceptanceRequirements"]["A06"]["missingScopes"]
        self.assertIn("v33-codex-lifecycle", missing["package-lifecycle"])
        self.assertIn("v33-environment-adaptation", missing["function"])
        self.assertNotIn("v33-codex-sdk-lifecycle", missing["package-lifecycle"])

        # Its exact component case can remain admitted while the finer current
        # installation/reuse obligations still lack a source-bound consequence.
        self.assertIn("v33-codex-sdk-scoped-exposure-01", report["acceptedCases"])
        self.assertIn("v33-codex-sdk-scoped-exposure", missing["function"])

    def source_case_binding_gaps(self, contract):
        """Independent declaration oracle; never read verifier output as truth."""
        policy = policy_for(contract)
        dimensions = ('duties', 'qualityAxes', 'scenarios')
        joint_scopes = next(row for row in policy['acceptanceRequirements'] if row['id'] == 'A08')
        joint_scopes = joint_scopes['requiredCoverage']['function']
        gaps, without_cases = {}, 0
        for scope in policy['scopes']:
            for claim in scope['claims']:
                if scope['id'] not in policy['requiredCoverage'].get(claim, []):
                    continue
                allocated = [case for case in policy['cases']
                             if case['scope'] == scope['id'] and claim in case['claims']]
                missing = {field: sorted(value for value in scope[field]
                                        if all(value not in case[field] for case in allocated))
                           for field in dimensions}
                joint_missing = claim == 'function' and scope['id'] in joint_scopes and not any(
                    all(value in case[field] for field in dimensions for value in scope[field])
                    for case in allocated)
                without_cases += not allocated
                if not allocated or any(missing.values()) or joint_missing:
                    gaps.setdefault(scope['id'], {})[claim] = {
                        'caseIds': sorted(case['id'] for case in allocated),
                        'missingDimensions': missing, 'jointCaseMissing': joint_missing}
        return gaps, without_cases

    def test_current_declaration_without_observer_reports_actual_missing_coverage(self):
        self.assert_current_declaration_reports_missing_coverage(self.contract)

    def assert_current_declaration_reports_missing_coverage(self, contract):
        report = self.assess(contract)
        policy = policy_for(contract)
        expected_gaps, without_cases = self.source_case_binding_gaps(contract)
        self.assertEqual(report["errors"], [])
        total = sum(map(len, policy['requiredCoverage'].values()))
        self.assertEqual(report["acceptedCases"], [])
        self.assertFalse(report["functionalCompletion"])
        self.assertFalse(report["candidateEligible"])
        self.assertIn("v33-codex-cli-ordinary-delivery", report["acceptanceRequirements"]["A03"]["missingScopes"]["function"])
        self.assertEqual(report["progress"], {
            "scope": "acceptance-evidence-coverage-not-effort-or-implementation-completion",
            "requirementsTotal": 8, "requirementsComplete": 0,
            "coverageTotal": total, "coverageDefined": total, "coverageVerified": 0,
            "coverageScorePercent": 0.0,
            "coverageUnbound": 0, "coverageDefinedButUnverified": total,
            "coverageWithoutCases": without_cases,
            "coverageWithCaseBindingGaps": sum(len(claims) for claims in expected_gaps.values()),
            "casesDefined": len(policy["cases"]), "casesAccepted": 0,
        })
        # Compare every scope/claim, case ID, dimension and joint obligation,
        # including newly allocated scopes, against the source declarations.
        self.assertEqual(report['caseBindingGaps'], expected_gaps)
        integration = report['openCoverage']['v33-system-integration']['claims']['function']
        self.assertTrue({'recovery-and-rollback', 'context-and-task-continuity'}
                        <= set(integration['duties']))
        self.assertTrue({'mid-task-user-steering', 'capability-loss'}
                        <= set(integration['scenarios']))
        continuity = report['openCoverage']['v33-autonomous-continuity']['claims']['function']
        scope = next(s for s in policy['scopes'] if s['id'] == 'v33-autonomous-continuity')
        for key in ('duties', 'qualityAxes', 'scenarios'):
            self.assertEqual(set(continuity[key]), set(scope[key]))
        self.assertEqual(report['acceptanceRequirements']['A08']['blockedBy'],
                         ['A01', 'A02', 'A03', 'A04', 'A05', 'A06', 'A07'])
        self.assertIn('v33-codex-lifecycle',
                      report['acceptanceRequirements']['A06']['missingScopes']['package-lifecycle'])
        self.assertIn('v33-system-impact-assessment',
                      report['acceptanceRequirements']['A08']['missingScopes']['impact-assessment'])
        self.assertIn('v33-autonomous-continuity',
                      report['acceptanceRequirements']['A05']['missingScopes']['function'])
        self.assertIn('v33-dynamic-model-routing',
                      report['acceptanceRequirements']['A02']['missingScopes']['function'])
        return report

    def test_resource_and_environment_declarations_do_not_promote_evidence(self):
        baseline = deepcopy(self.contract)
        policy = policy_for(baseline)
        scope_ids = {'v33-resource-pressure-and-exit', 'v33-environment-adaptation'}
        policy['cases'] = [case for case in policy['cases'] if case['scope'] not in scope_ids]
        expanded = deepcopy(baseline)
        expanded_policy = policy_for(expanded)
        # Exercise both declaration layouts without executing the real cases
        # or supplying an observer. These clones cover declarations only.
        for scope in policy['scopes']:
            if scope['id'] not in scope_ids:
                continue
            case = deepcopy(policy['cases'][0])
            case.pop('packageFiles', None)
            case.update({key: deepcopy(scope[key]) for key in
                         ('host', 'entry', 'duties', 'qualityAxes', 'scenarios', 'claims', 'conditions')})
            case.update(id='fixture-declaration-' + scope['id'], scope=scope['id'])
            expanded_policy['cases'].append(case)
        reports = []
        for contract in (baseline, expanded):
            with self.subTest(cases=len(policy_for(contract)['cases'])):
                for key in ('scopes', 'requiredCoverage', 'acceptanceRequirements'):
                    self.assertEqual(policy_for(contract)[key],
                                     policy_for(self.contract)[key])
                # Reuse the full comparison, including all zero-evidence and
                # false-qualification assertions, without reassessing twice.
                reports.append(self.assert_current_declaration_reports_missing_coverage(contract))
        before, after = reports
        self.assertTrue(scope_ids <= set(before['caseBindingGaps']))
        self.assertFalse(scope_ids & set(after['caseBindingGaps']))
        for metric in ('coverageWithoutCases', 'coverageWithCaseBindingGaps'):
            self.assertEqual(after['progress'][metric], before['progress'][metric] - 2)
        self.assertEqual(after['progress']['casesDefined'], before['progress']['casesDefined'] + 2)

    def without_resource_and_environment_cases(self):
        """An explicit no-case counterexample, with all scope floors intact."""
        contract = self.historical_mapping_fixture()
        policy = policy_for(contract)
        policy['cases'] = [case for case in policy['cases'] if case['scope'] not in
                           {'v33-resource-pressure-and-exit', 'v33-environment-adaptation'}]
        return contract

    def without_correction_and_user_environment_cases(self):
        contract = self.without_resource_and_environment_cases()
        policy = policy_for(contract)
        policy['cases'] = [c for c in policy['cases'] if c['scope'] != 'v33-systemic-correction'
                           and not (c['scope'] == 'v33-codex-cli-ordinary-delivery'
                                    and 'effective-user-environment' in c['scenarios'])]
        return contract

    def test_ended_resource_cases_keep_their_exact_history_and_scope_floors(self):
        historical = json.loads(git_bytes(self.root, 'show', '916ff322680ea5f0df6ee45b1fe326ec286a1603:product/development.json'))
        record = next(r for r in self.historical_contract()['developmentObservations']
                      if r['id'] == 'resource-environment-ended-instance-disposition-20260930')
        policy = policy_for(self.contract)
        self.assertEqual(record['outcome'], 'not-admitted')
        self.assertEqual(record['originalLimits']['wholeWorkSeconds'], 600)
        self.assertEqual(record['originalLimits']['workerMemoryMiB'], [160, 96])
        for declaration in record['declarations']:
            with self.subTest(case=declaration['caseId']):
                self.assertNotIn(declaration['caseId'], {r['id'] for r in policy['cases']})
                old = admission_row(historical, 'cases', declaration['caseId'])
                digest = hashlib.sha256(json.dumps(old, sort_keys=True, separators=(',', ':'),
                                                   ensure_ascii=False).encode()).hexdigest()
                self.assertEqual(digest, declaration['caseObjectSha256'])
                scope = next(r for r in policy['scopes'] if r['id'] == old['scope'])
                prior = admission_row(historical, 'scopes', old['scope'])
                # Preserve outcome floors and exact historical definitions,
                # not the old sample's SDK/Windows implementation choices.
                floor_keys = ('id', 'host', 'duties', 'qualityAxes', 'scenarios', 'claims')
                self.assertEqual({k:scope[k] for k in floor_keys},
                                 {k:prior[k] for k in floor_keys})
                self.assertEqual(scope['entry'], 'cx-desktop')
                self.assertNotIn('limitSemantics', scope['conditions'])
                self.assertEqual(scope['conditions']['collaborationMode'], 'default')
                self.assertIs(scope['conditions']['goalModeActive'], False)
                self.assertNotIn('limits', scope['conditions'])

    def test_resource_scope_allows_fresh_prebinding_without_replaying_ended_case(self):
        contract = deepcopy(self.contract)
        policy = policy_for(contract)
        scope = next(r for r in policy['scopes'] if r['id'] == 'v33-environment-adaptation')
        case = {k: deepcopy(scope[k]) for k in
                ('host', 'entry', 'duties', 'qualityAxes', 'scenarios', 'claims', 'conditions')}
        case.update(id='new-resource-route-fixture', scope=scope['id'], oracle='Synthetic declaration only.',
                    oracleFiles=['docs/operations/ACCEPTANCE-v3.3.md', 'docs/operations/PLAN-v3.3.md'], maxAgeSeconds=86400,
                    expected=deepcopy(policy['cases'][0]['expected']))
        case['conditions'].update(codexVersion='0.158.0', model='gpt-6-sol', reasoning='high',
                                  input='Distinct prospective input, no execution.', ordinaryUserInputs=2,
                                  limits={'wholeWorkSeconds': 3600, 'recoverySeconds': 120,
                                          'workerInvocationSeconds': 300, 'workerRecoverySeconds': 30,
                                          'usageCaps': {'totalTokens': 3000000,
                                                        'uncachedInputTokens': 300000, 'outputTokens': 20000}})
        policy['cases'].append(case)
        self.assertEqual(admission_contract_errors(contract), [])
        report = self.assess(contract)
        self.assertEqual(report['acceptedCases'], [])
        self.assertFalse(report['functionalCompletion'])
        case['conditions']['goalModeActive'] = True
        self.assertTrue(admission_contract_errors(contract))

    def bounded_resource_declaration(self, scope_id='v33-environment-adaptation'):
        contract = deepcopy(self.contract)
        policy = policy_for(contract)
        # This variant changes its scope policy; current real cases keep their
        # original conditions and must not be silently migrated into the fixture.
        policy['cases'] = [case for case in policy['cases'] if case['scope'] != scope_id]
        scope = next(row for row in policy['scopes'] if row['id'] == scope_id)
        # A typed ceiling is a prospective policy fixture, never host evidence.
        scope['conditions']['limitSemantics'] = 'maximum'
        scope['conditions']['limits'] = {
            'wholeWorkSeconds': 600, 'recoverySeconds': 20,
            'workerInvocationSeconds': 45, 'workerRecoverySeconds': 10,
            'usageCaps': {'totalTokens': 2500000, 'uncachedInputTokens': 200000, 'outputTokens': 14000}}
        case = {key: deepcopy(scope[key]) for key in
                ('host', 'entry', 'duties', 'qualityAxes', 'scenarios', 'claims', 'conditions')}
        case.update(id='bounded-resource-policy-fixture', scope=scope_id,
                    oracle='Synthetic declaration; no execution or acceptance.',
                    oracleFiles=['docs/operations/ACCEPTANCE-v3.3.md', 'docs/operations/PLAN-v3.3.md'],
                    maxAgeSeconds=3600, expected=deepcopy(policy['cases'][0]['expected']))
        policy['cases'].append(case)
        return contract, scope, case

    def test_explicit_resource_ceilings_accept_stricter_prospective_budgets(self):
        for scope_id in ('v33-resource-pressure-and-exit', 'v33-environment-adaptation'):
            contract, scope, case = self.bounded_resource_declaration(scope_id)
            case['conditions']['limits'] = {
                'wholeWorkSeconds': 240, 'recoverySeconds': 10,
                'workerInvocationSeconds': 30, 'workerRecoverySeconds': 5,
                'usageCaps': {'totalTokens': 1000000, 'uncachedInputTokens': 100000, 'outputTokens': 8000}}
            with self.subTest(scope=scope_id):
                self.assertEqual(admission_contract_errors(contract), [])
                self.assertEqual(scope['conditions']['limits']['wholeWorkSeconds'], 600)

    def test_resource_ceilings_reject_overflow_missing_unknown_and_noninteger_limits(self):
        alterations = (
            lambda limits: limits.update(wholeWorkSeconds=601),
            lambda limits: limits['usageCaps'].update(outputTokens=14001),
            lambda limits: limits.pop('recoverySeconds'),
            lambda limits: limits.update(unknownBudget=1),
            lambda limits: limits['usageCaps'].pop('uncachedInputTokens'),
            *(lambda limits, value=value: limits.update(wholeWorkSeconds=value)
              for value in (0, -1, True, '240', 240.0, None)),
        )
        for index, alter in enumerate(alterations):
            contract, _, case = self.bounded_resource_declaration()
            alter(case['conditions']['limits'])
            with self.subTest(alteration=index):
                self.assertTrue(admission_contract_errors(contract))

    def test_limit_ceiling_does_not_relax_other_conditions_or_legacy_exact_binding(self):
        contract, scope, case = self.bounded_resource_declaration()
        case['conditions']['collaborationMode'] = 'plan'
        self.assertTrue(admission_contract_errors(contract))
        contract, scope, case = self.bounded_resource_declaration()
        scope['conditions'].pop('limitSemantics')
        case['conditions'].pop('limitSemantics')
        case['conditions']['limits']['wholeWorkSeconds'] = 240
        self.assertTrue(admission_contract_errors(contract))

    def test_invalid_limit_policy_cannot_silently_fall_back_to_exact_binding(self):
        for invalid in ('minimum', 'unknown', True):
            contract, scope, case = self.bounded_resource_declaration()
            scope['conditions']['limitSemantics'] = case['conditions']['limitSemantics'] = invalid
            with self.subTest(policy=invalid):
                self.assertTrue(admission_contract_errors(contract))
        contract, scope, case = self.bounded_resource_declaration()
        scope['conditions']['limits'] = case['conditions']['limits'] = {}
        self.assertTrue(admission_contract_errors(contract))

    def test_resource_subject_method_is_bound_per_case_without_relabelling_observer(self):
        contract, scope, case = self.bounded_resource_declaration()
        self.assertEqual(scope['entry'], 'cx-desktop')
        self.assertFalse({'entryProtocol', 'operatingSystem', 'windowsSandbox'} & scope['conditions'].keys())
        case['conditions'].update(subjectEntry='cx-cli', operatingSystem='Linux',
                                  entryProtocol='ordinary-native', permissionPolicy='read-only')
        self.assertEqual(admission_contract_errors(contract), [])
        case['conditions']['businessNetwork'] = True
        self.assertTrue(admission_contract_errors(contract))
        case['conditions']['businessNetwork'] = False
        case['entry'] = 'cx-sdk'
        self.assertTrue(admission_contract_errors(contract))

    def test_resource_observation_must_match_case_budget_not_just_parent_ceiling(self):
        contract, _, case = self.bounded_resource_declaration()
        case['conditions']['limits']['wholeWorkSeconds'] = 240
        for changed_phase in ('observe', 'recheck'):
            @revise_phase(self.observer, changed_phase)
            def observer(response):
                if changed_phase == 'observe':
                    conditions = next(row['conditions'] for row in response['records']
                                      if row['case'] == case['id'])
                else:
                    conditions = response['conditions'][case['id']]
                # Still within the parent 600 ceiling, but not the actual
                # prospectively bound 240-second case. Never borrow it.
                conditions['limits']['wholeWorkSeconds'] = 241
            with self.subTest(phase=changed_phase):
                with self.history():
                    # The observer must see a committed synthetic subject;
                    # otherwise declaration drift stops it before this gate.
                    self.commit(contract)
                    report = self.assess(contract, observer)
                    self.assertNotIn(case['id'], report['acceptedCases'])
                    self.assertTrue(report['caseRejections'][case['id']])
                    self.assertFalse(report['candidateEligible'])

    def test_ended_fixed_sdk_cases_preserve_original_definitions_and_scope_floors(self):
        record = next(row for row in self.historical_contract()['developmentObservations']
                      if row['id'] == 'ended-fixed-sdk-case-disposition-20261005')
        historical = json.loads(git_bytes(self.root, 'show', record['declarations'][0]['declarationSnapshot']))
        policy = policy_for(self.contract)
        self.assertEqual(record['outcome'], 'not-admitted')
        self.assert_preserved_requirements_with_current_outcomes(policy_for(historical))
        for declaration in record['declarations']:
            with self.subTest(case=declaration['caseId']):
                old = admission_row(historical, 'cases', declaration['caseId'])
                digest = hashlib.sha256(json.dumps(old, sort_keys=True, separators=(',', ':'),
                                                   ensure_ascii=False).encode()).hexdigest()
                self.assertEqual(digest, declaration['caseObjectSha256'])
                self.assertEqual(_definition(historical, old), declaration['definitionSha256'])
                self.assertNotIn(old['id'], {row['id'] for row in policy['cases']})
                self.assertEqual(declaration['attempts'], 1)
                self.assertEqual(declaration['limits']['timeoutSeconds'], 600)
                self.assertEqual(declaration['limits']['turnTimeoutSeconds'], 240)
                self.assertEqual(declaration['limits']['recoveryTimeoutSeconds'], 20)
                scope = next(row for row in policy['scopes'] if row['id'] == old['scope'])
                prior = admission_row(historical, 'scopes', old['scope'])
                # Routing prose may evolve.
                scope, prior = deepcopy((scope, prior))
                if 'entryScope' in prior['conditions']:
                    route = scope['conditions'].pop('entryScope')
                    prior['conditions'].pop('entryScope')
                    self.assertIsInstance(route, str)
                    self.assertIn('v33-openai-entry-applicability', route)
                self.assertEqual(scope.keys(), prior.keys())
                self.assert_scope_floors(scope, prior, prior.keys())
                prior_fixture = git_bytes(self.root, 'show',
                    record['declarations'][0]['declarationSnapshot'].split(':')[0] + ':' + declaration['caseFile'])
                self.assertEqual((self.root / declaration['caseFile']).read_bytes(), prior_fixture)
        report = self.assess()
        self.assertFalse(report['functionalCompletion'])
        self.assertFalse(report['candidateEligible'])
        self.assertIn('v33-system-integration', report['acceptanceRequirements']['A08']['missingScopes']['function'])
        self.assertEqual(report['caseBindingGaps'], self.source_case_binding_gaps(self.contract)[0])
        self.assertIn('v33-dynamic-model-routing',
                      report['acceptanceRequirements']['A02']['missingScopes']['function'])

    def test_execution_fixtures_match_their_bound_source_revisions(self):
        # Keep the archived execution identity. The active cases were rebound
        # to CLI 0.172.0 in 15d658b7, with the same predicates and scope.
        revision = 'd855cd0936733960cd107168a3369963a65d874a'
        definitions = {
            'v33-codex-sdk-lifecycle-01': 'd82650fd8449a9501e9eb0c8c4bb5f766233cd220390418bcd9cdd4da1708793',
            'v33-codex-sdk-scoped-exposure-01': '4523db05acee328aa1510214744c84df90913673c3952f5572025d66952b466d',
        }
        def source_at(commit, path):
            return git_bytes(self.root, 'show', commit + ':' + path)

        original = json.loads(source_at(revision, DEVELOPMENT_FILE))
        checked = set()
        for case in policy_for(self.contract)['cases']:
            if case['id'] in definitions:
                bound = admission_row(original, 'cases', case['id'])
                self.assertEqual(_definition(original, bound), definitions[case['id']])
                expected = deepcopy(bound)
                execution = expected['conditions']['execution']
                path = execution['caseFile']
                prior_pin = execution['caseSha256']
                self.assertEqual(prior_pin, hashlib.sha256(source_at(revision, path)).hexdigest())
                expected['conditions']['codexVersion'] = execution['codexVersion'] = '0.172.0'
                execution['caseSha256'] = hashlib.sha256(source_at('HEAD', path)).hexdigest()
                self.assertNotEqual(prior_pin, execution['caseSha256'])
                self.assertEqual(case, expected)
            pending = [case['conditions'].get('execution')]
            while pending:
                value = pending.pop()
                if isinstance(value, list):
                    pending.extend(value)
                    continue
                if not isinstance(value, dict):
                    continue
                pending.extend(item for item in value.values() if isinstance(item, (dict, list)))
                if not {'runner', 'caseFile', 'caseSha256'} <= set(value):
                    continue
                with self.subTest(case=case['id'], fixture=value['caseFile']):
                    self.assertIn(value['caseFile'], case['oracleFiles'])
                    raw = source_at('HEAD', value['caseFile'])
                    self.assertEqual(value['caseSha256'], hashlib.sha256(raw).hexdigest())
                checked.add(case['id'])
        self.assertTrue({'v33-codex-sdk-lifecycle-01', 'v33-codex-sdk-scoped-exposure-01'} <= checked)

    def test_ended_release_case_preserves_failure_identity_and_continuity_floor(self):
        record = next(row for row in self.historical_contract()['developmentObservations']
                      if row['id'] == 'ended-release-ack-case-disposition-20261006')
        declaration = record['declarations'][0]
        historical = json.loads(git_bytes(self.root, 'show', declaration['declarationSnapshot']))
        policy = policy_for(self.contract)
        old = admission_row(historical, 'cases', declaration['caseId'])
        self.assertNotIn(old['id'], {row['id'] for row in policy['cases']})
        self.assertEqual(record['executionVerdict'], 'failed')
        self.assertEqual(record['outcome'], 'not-admitted')
        self.assertTrue(record['originalAuthority']['consumed'])
        self.assertFalse(record['originalAuthority']['replayAllowed'])
        self.assertEqual(declaration['attempts'], 1)
        self.assertEqual(declaration['caseObjectSha256'], hashlib.sha256(json.dumps(
            old, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest())
        self.assertEqual(declaration['definitionSha256'], _definition(historical, old))
        for key, value in declaration['limits'].items():
            self.assertEqual(value, old['conditions']['execution'][key])
        original_file = git_bytes(self.root, 'show',
            declaration['declarationSnapshot'].split(':')[0] + ':' + declaration['caseFile'])
        self.assertEqual((self.root / declaration['caseFile']).read_bytes(), original_file)
        self.assertEqual(hashlib.sha256(original_file).hexdigest(), declaration['caseFileSha256'])
        self.assert_preserved_requirements_with_current_outcomes(policy_for(historical))
        prior_scopes = {row['id']: row for row in policy_for(historical)['scopes']}
        prior_hosts = {row['host'] for row in prior_scopes.values()}
        current_scopes = [s for s in policy['scopes'] if s['host'] in prior_hosts]
        self.assertEqual({s['id'] for s in current_scopes}, set(prior_scopes))
        for scope in current_scopes:
            prior = prior_scopes[scope['id']]
            # This ended instance freezes its own identity, definition, limits
            # and failure (above), not every later parent's implementation or
            # user-selected subjects. Current outcome/quality floors remain.
            floor_keys = ('id', 'host', 'duties', 'qualityAxes', 'scenarios', 'claims')
            self.assert_scope_floors(scope, prior, floor_keys)
        report = self.assess()
        self.assertEqual(report['acceptedCases'], [])
        self.assertFalse(report['functionalCompletion'])
        self.assertFalse(report['candidateEligible'])
        gap = report['openCoverage']['v33-autonomous-continuity']['claims']['function']
        scope = next(s for s in policy['scopes'] if s['id'] == 'v33-autonomous-continuity')
        self.assertEqual(set(gap['duties']), set(scope['duties']))
        self.assertEqual(set(gap['scenarios']), set(scope['scenarios']))
        self.assertFalse(report['acceptanceRequirements']['A05']['complete'])
        self.assertIn('A05', report['acceptanceRequirements']['A08']['blockedBy'])

    def test_ended_ordinary_instances_keep_history_without_erasing_live_scope(self):
        record = next(row for row in development_observations(self.root, self.contract)
                      if row['id'] == 'ended-ordinary-cli-case-disposition-20261017')
        policy = policy_for(self.contract)
        historical = json.loads(git_bytes(self.root, 'show', record['declarations'][0]['declarationSnapshot']))
        prior = policy_for(historical)
        ended = {row['caseId'] for row in record['declarations']}
        self.assertEqual(ended, {'v33-cli-action-diagnostics-01', 'v33-cli-tool-recovery-01'})
        self.assertEqual(record['outcome'], 'not-admitted')
        self.assertFalse(ended & {c['id'] for c in policy['cases']})
        for row in record['declarations']:
            old = next(c for c in prior['cases'] if c['id'] == row['caseId'])
            self.assertEqual(row['outcome'], 'not-admitted')
            self.assertFalse(row['replayAllowed'])
            self.assertEqual(row['definitionSha256'], _definition(historical, old))
            self.assertEqual(row['caseObjectSha256'], hashlib.sha256(json.dumps(
                old, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest())
            if 'caseFile' in row:
                original = git_bytes(self.root, 'show', row['declarationSnapshot'].split(':')[0] + ':' + row['caseFile'])
                self.assertEqual((self.root / row['caseFile']).read_bytes(), original)
                self.assertEqual(hashlib.sha256(original).hexdigest(), row['caseFileSha256'])
                self.assertEqual(row['execution'], old['conditions']['execution'])
        self.assert_preserved_requirements_with_current_outcomes(prior)
        # Freeze ended evidence, not future cases, host methods or routing prose.
        sid = 'v33-codex-cli-ordinary-delivery'
        scope = next(s for s in policy['scopes'] if s['id'] == sid)
        old_scope = next(s for s in prior['scopes'] if s['id'] == sid)
        self.assert_scope_floors(scope, old_scope, ('duties', 'qualityAxes', 'scenarios', 'claims'))
        self.assert_current_declaration_reports_missing_coverage(self.contract)

    def test_partial_allocation_case_keeps_uncovered_duties_and_scenarios_open(self):
        contract = self.without_resource_and_environment_cases()
        policy = policy_for(contract)
        scope = next(row for row in policy['scopes'] if row['id'] == 'v33-dynamic-model-routing')
        case = deepcopy(policy['cases'][0])
        # Test an explicit unallocated baseline, independent of current real
        # episodes. Adding another case must not silently widen this fixture.
        policy['cases'] = [row for row in policy['cases'] if row['scope'] != scope['id']]
        case.pop('packageFiles', None)
        case.update(id='partial-allocation-fixture', scope=scope['id'], host=scope['host'], entry=scope['entry'],
                    claims=['function'], conditions=deepcopy(scope['conditions']),
                    duties=[scope['duties'][0]], qualityAxes=[scope['qualityAxes'][0]],
                    scenarios=['native-sufficient'])
        policy['cases'].append(case)
        report = self.assess(contract)
        self.assertEqual(report['errors'], [])
        gap = report['caseBindingGaps'][scope['id']]['function']
        self.assertEqual(set(gap['caseIds']), {case['id']})
        self.assertTrue(gap['missingDimensions']['duties'])
        self.assertIn('capability-loss', gap['missingDimensions']['scenarios'])
        self.assertIn('default-host-without-extra-extensions', gap['missingDimensions']['scenarios'])
        self.assertEqual(report['progress']['coverageWithoutCases'], 5)
        self.assertEqual(report['progress']['coverageWithCaseBindingGaps'], 7)
        self.assertEqual(report['acceptedCases'], [])
        self.assertFalse(report['functionalCompletion'])

    def test_diagnostic_retains_unplanned_scope_and_scenario_gaps(self):
        contract = self.without_correction_and_user_environment_cases()
        # This negative explicitly asks for an unplanned allocation scope.
        policy_for(contract)['cases'] = [case for case in
            policy_for(contract)['cases'] if case['scope'] != 'v33-dynamic-model-routing']
        report = self.assess(contract)
        self.assertEqual(report['errors'], [])
        self.assertEqual(report['progress']['coverageWithoutCases'], 7)
        self.assertEqual(report['progress']['coverageWithCaseBindingGaps'], 9)
        gaps = report['caseBindingGaps']
        self.assertEqual(set(gaps), {'v33-systemic-correction', 'v33-codex-cli-ordinary-delivery',
                                    'v33-dynamic-model-routing', 'v33-autonomous-continuity',
                                    'v33-system-integration',
                                    'v33-codex-lifecycle', 'v33-system-impact-assessment',
                                    'v33-resource-pressure-and-exit', 'v33-environment-adaptation'})
        correction = gaps['v33-systemic-correction']['function']
        self.assertEqual(correction['caseIds'], [])
        self.assertTrue(correction['missingDimensions']['duties'])
        delivery = gaps['v33-codex-cli-ordinary-delivery']['function']
        self.assertEqual(delivery['caseIds'], ['v33-codex-cli-ordinary-delivery-01'])
        self.assertEqual(delivery['missingDimensions']['scenarios'], ['effective-user-environment'])
        self.assertFalse(delivery['jointCaseMissing'])

    def test_case_bindings_do_not_count_as_accepted_evidence(self):
        contract = self.without_correction_and_user_environment_cases()
        case = next(c for c in policy_for(contract)['cases']
                    if c['scope'] == 'v33-codex-cli-ordinary-delivery')
        case['scenarios'].append('effective-user-environment')
        report = self.assess(contract)
        self.assertEqual(report['errors'], [])
        self.assertNotIn('v33-codex-cli-ordinary-delivery', report['caseBindingGaps'])
        self.assertEqual(report['progress']['coverageWithCaseBindingGaps'], 8)
        continuity = report['caseBindingGaps']['v33-autonomous-continuity']['function']
        self.assertEqual(continuity['caseIds'], ['v33-continuity-catalog-01'])
        self.assertEqual(continuity['missingDimensions'],
                         {'duties': ['recovery-and-rollback'], 'qualityAxes': [],
                          'scenarios': ['capability-loss']})
        for scope in ('v33-resource-pressure-and-exit', 'v33-environment-adaptation'):
            self.assertEqual(report['caseBindingGaps'][scope]['function']['caseIds'], [])
        self.assertEqual(report['progress']['coverageVerified'], 0)
        self.assertEqual(report['acceptedCases'], [])
        self.assertFalse(report['candidateEligible'])

    def test_incomplete_mapping_or_old_policy_cannot_dispatch_current_observer(self):
        variants = []
        for change in (lambda p: p["acceptanceRequirements"].pop(),
                       lambda p: p["requiredCoverage"]["function"].append("unmapped-scope"),
                       lambda p: p["cases"][0]["oracleFiles"].remove("docs/operations/ACCEPTANCE-v3.3.md"),
                       lambda p: p["cases"][0]["oracleFiles"].remove("docs/operations/PLAN-v3.3.md"),
                       lambda p: p.update(requiredHosts=[])):
            contract = deepcopy(self.contract)
            change(policy_for(contract))
            variants.append(contract)
        for contract in variants:
            self.assertTrue(admission_contract_errors(contract))
            calls = []
            self.assertTrue(self.assess(contract, lambda request: calls.append(request))["errors"])
            self.assertEqual(calls, [])

    def observe_commit(self, contract):
        with self.history():
            self.commit(contract)
            return self.assess(contract, self.observer)

    def final_entry_fixture(self):
        contract = deepcopy(self.contract)
        policy = policy_for(contract)
        for row in entry_rows(policy):
            row['conditions']['selectionFinal'] = True
            defer_pending_entries(row['conditions'])
        return contract, policy

    def test_entry_parent_contract_rejects_omissions_and_cross_scope_drift(self):
        def parts(contract, scope_id):
            policy = policy_for(contract)
            return (next(row for row in policy["scopes"] if row["id"] == scope_id),
                    next(row for row in policy["cases"] if row["scope"] == scope_id))
        variants = []
        missing_candidate = deepcopy(self.contract)
        for scope_id in ENTRY_PARENTS:
            scope, case = parts(missing_candidate, scope_id)
            scope["conditions"]["entryDispositions"].pop("cx-xcode")
            case["conditions"]["entryDispositions"].pop("cx-xcode")
        scope, case = parts(missing_candidate, "v33-openai-entry-applicability")
        scope["subjectEntries"].remove("cx-xcode")
        case["subjectEntries"].remove("cx-xcode")
        case["expected"]["effect"]["entryApplicability"].pop("cx-xcode")
        variants.append(missing_candidate)
        missing_selected = deepcopy(self.contract)
        scope, case = parts(missing_selected, "v33-admitted-entry-delivery")
        scope["subjectEntries"].remove("cx-vscode")
        case["subjectEntries"].remove("cx-vscode")
        case["expected"]["effect"]["entryDelivery"].pop("cx-vscode")
        variants.append(missing_selected)
        missing_expected = deepcopy(self.contract)
        parts(missing_expected, "v33-admitted-entry-lifecycle")[1]["expected"]["effect"]["entryLifecycle"].pop("cx-sdk")
        variants.append(missing_expected)
        empty_expected = deepcopy(self.contract)
        parts(empty_expected, "v33-admitted-entry-delivery")[1]["expected"]["effect"]["entryDelivery"]["cx-cli"] = {}
        variants.append(empty_expected)
        changed_conditions = deepcopy(self.contract)
        scope, case = parts(changed_conditions, "v33-admitted-entry-delivery")
        scope["conditions"]["entryDispositions"]["cx-cli"]["basis"] += " Changed."
        case["conditions"] = deepcopy(scope["conditions"])
        variants.append(changed_conditions)
        for contract in variants:
            with self.subTest(error=admission_contract_errors(contract)):
                self.assertTrue(admission_contract_errors(contract))

    def test_entry_parent_cases_stay_unaccepted_until_selection_is_final(self):
        for selection_final, clear_pending in ((False, False), (True, False), (False, True)):
            contract = deepcopy(self.contract)
            policy = policy_for(contract)
            for row in [*policy["scopes"], *policy["cases"]]:
                if row.get("scope", row.get("id")) not in ENTRY_PARENTS:
                    continue
                row["conditions"]["selectionFinal"] = selection_final
                # Construct the unresolved row explicitly; the current baseline is final.
                row["conditions"]["entryDispositions"]["cx-jetbrains"]["status"] = "pending"
                if clear_pending:
                    defer_pending_entries(row["conditions"])
            with self.subTest(selectionFinal=selection_final, clearPending=clear_pending), self.history():
                self.commit(contract)
                report = self.assess(contract, self.observer)
            parent_cases = {case["id"] for case in policy["cases"] if case["scope"] in ENTRY_PARENTS}
            self.assertFalse(parent_cases & set(report["acceptedCases"]))
            self.assertFalse(report["entrySelection"]["final"])
            self.assertFalse(report["acceptanceRequirements"]["A02"]["complete"])

    def test_final_entry_selection_can_admit_all_three_parent_cases(self):
        contract, policy = self.final_entry_fixture()
        report = self.observe_commit(contract)
        parent_cases = {c['id'] for c in policy['cases'] if c['scope'] in ENTRY_PARENTS}
        self.assertEqual(report["errors"], [])
        self.assertTrue(report["entrySelection"]["final"])
        self.assertTrue(parent_cases <= set(report["acceptedCases"]))
        self.assertIn("v33-codex-entry-coverage-01", report["acceptedCases"])

    def test_selected_entry_pending_mode_still_blocks_all_parent_admission(self):
        contract, policy = self.final_entry_fixture()
        for row in entry_rows(policy):
            row['conditions']['entryDispositions']['chatgpt-desktop']['modes']['work-local']['status'] = 'pending'
        self.sync_selected_cases(policy)
        report = self.observe_commit(contract)
        self.assertEqual(report["errors"], [])
        self.assertFalse(report["entrySelection"]["final"])
        self.assertEqual(report["entrySelection"]["pendingModes"]["chatgpt-desktop"], ["work-local"])
        self.assertEqual(report["entrySelection"]["selectedModes"]["chatgpt-desktop"], ["remote"])
        self.assertFalse({"v33-openai-entry-applicability-01", "v33-admitted-entry-delivery-01",
                          "v33-admitted-entry-lifecycle-01", "v33-codex-entry-coverage-01"}
                         & set(report["acceptedCases"]))

    def test_task_relative_chat_candidate_does_not_count_as_selected_delivery(self):
        contract, policy = self.final_entry_fixture()
        for row in entry_rows(policy):
            entries = row['conditions']['entryDispositions']
            entries['chatgpt-web']['status'] = 'pending'
            for entry in entries.values():
                if 'chat' in entry.get('modes', {}):
                    entry['modes']['chat']['status'] = 'pending'
        report = self.observe_commit(contract)
        self.assertEqual(report["errors"], [])
        selection = report["entrySelection"]
        self.assertFalse(selection["final"])
        self.assertEqual(len(selection["selected"]), 6)
        self.assertNotIn("chatgpt-web", selection["selected"])
        for key in ("chatgpt-desktop", "chatgpt-mobile", "chatgpt-web"):
            self.assertEqual(selection["pendingModes"][key], ["chat"])
            self.assertNotIn("chat", selection["selectedModes"][key])
        self.assertFalse({"v33-openai-entry-applicability-01", "v33-admitted-entry-delivery-01",
                          "v33-admitted-entry-lifecycle-01"} & set(report["acceptedCases"]))
        self.assertFalse(report["acceptanceRequirements"]["A02"]["complete"])

    def entry_coverage_contract(self):
        contract = deepcopy(self.contract)
        policy = policy_for(contract)
        if any(case["scope"] == "v33-codex-entry-coverage" for case in policy["cases"]):
            return contract
        scope = next(row for row in policy["scopes"] if row["id"] == "v33-codex-entry-coverage")
        parent = next(row for row in policy["cases"] if row["scope"] == "v33-admitted-entry-delivery")
        facets = ("discoveryDenominatorBound", "officialAndActualSourcesReconciled",
                  "zeroUnexplainedOmissions", "capabilityDispositionsSupported",
                  "necessaryCapabilityUseVerified", "authorityAndExitPathsAccounted",
                  "unavailableAndSufficientNativeCounterexamplesPreserved", "changedUserOrHostStateReconciled")
        subjects = list(parent["subjectEntries"])
        modes = {key: [mode for mode, row in parent["conditions"]["entryDispositions"][key].get("modes", {}).items()
                       if row["status"] == "selected"] for key in subjects}
        matrix = {key: {facet: True for facet in facets} for key in subjects}
        for key, values in modes.items():
            if values:
                matrix[key]["modes"] = {mode: {facet: True for facet in facets} for mode in values}
        policy["cases"].append({
            "id": "v33-codex-entry-coverage-01", "scope": scope["id"],
            **{key: scope[key] for key in ("host", "entry", "duties", "qualityAxes", "scenarios", "claims")},
            "conditions": {**scope["conditions"], "subjectEntries": subjects, "selectedModes": modes},
            "oracle": "Independently reconcile bound sources, actual subjects and necessary capability use.",
            "oracleFiles": ["docs/operations/PLAN-v3.3.md", "docs/operations/ACCEPTANCE-v3.3.md"],
            "maxAgeSeconds": 86400,
            "expected": {"effect": {"entryCapabilityCoverage": matrix},
                         "authority": {"currentSelectionRespected": True},
                         "poststate": {"selectionFinal": True},
                         "cleanup": {"unrelatedStateUnchanged": True}},
        })
        return contract

    def sync_selected_cases(self, policy):
        conditions = next(c['conditions'] for c in policy['cases'] if c['scope'] == 'v33-codex-entry-coverage')
        for case in policy['cases']:
            for key in ('subjectEntries', 'selectedModes'):
                if key in case['conditions']:
                    case['conditions'][key] = deepcopy(conditions[key])
        if conditions.get('entryEvidenceModel') == 'responsibility-v1':
            a02 = next(rule for rule in policy['acceptanceRequirements'] if rule['id'] == 'A02')
            a02['outcomeObligations'] = [item for item in a02['outcomeObligations']
                if item['scope'] != 'v33-codex-entry-coverage'
                or item['pointer'].split('/')[3] in conditions['subjectEntries']]

    def test_entry_coverage_rejects_missing_stale_and_weakened_matrices(self):
        contract = self.entry_coverage_contract()
        self.assertEqual(admission_contract_errors(contract), [])
        for variant in ("missing-effect", "shrunk-both", "missing-mode", "pending-chat",
                        "pending-web", "weakened-facet", "stale-source"):
            changed = deepcopy(contract)
            policy = policy_for(changed)
            case = next(row for row in policy["cases"] if row["scope"] == "v33-codex-entry-coverage")
            rows = case["expected"]["effect"]["entryCapabilityCoverage"]
            if variant in ("missing-effect", "shrunk-both"):
                rows.pop("cx-sdk")
                if variant == "shrunk-both":
                    case["conditions"]["subjectEntries"].remove("cx-sdk")
                    case["conditions"]["selectedModes"].pop("cx-sdk")
            elif variant == "missing-mode":
                rows["chatgpt-desktop"]["modes"].pop("remote")
            elif variant == "pending-chat":
                case["conditions"]["selectedModes"]["chatgpt-desktop"].append("chat")
                rows["chatgpt-desktop"]["modes"]["chat"] = {"discoveryDenominatorBound": True}
            elif variant == "pending-web":
                case["conditions"]["subjectEntries"].append("chatgpt-web")
                case["conditions"]["selectedModes"]["chatgpt-web"] = []
                rows["chatgpt-web"] = deepcopy(rows["cx-cli"])
            elif variant == "weakened-facet":
                rows["cx-cli"].pop("necessaryCapabilityUseVerified")
            else:
                defer_sdk_in_parent_selection(policy)
            with self.subTest(variant=variant):
                self.assertTrue(admission_contract_errors(changed))

    def test_entry_coverage_waits_for_selection_and_binds_its_source(self):
        contract = self.entry_coverage_contract()
        policy = policy_for(contract)
        for row in entry_rows(policy):
            row['conditions']['selectionFinal'] = False
        case = next(row for row in policy['cases'] if row['scope'] == 'v33-codex-entry-coverage')
        before = _definition(contract, case)
        changed = deepcopy(contract)
        for row in entry_rows(policy_for(changed)):
            row['conditions']['entryDispositions']['cx-cli']['basis'] += " Updated supported source."
        self.assertNotEqual(before, _definition(changed, case))
        report = self.observe_commit(contract)
        self.assertEqual(report["errors"], [])
        self.assertNotIn(case["id"], report["acceptedCases"])

    def test_entry_coverage_accepts_reordered_and_rebound_selection(self):
        contract = self.entry_coverage_contract()
        policy = policy_for(contract)
        case = next(row for row in policy["cases"] if row["scope"] == "v33-codex-entry-coverage")
        case["conditions"]["subjectEntries"].reverse()
        for values in case["conditions"]["selectedModes"].values():
            values.reverse()
        self.assertEqual(admission_contract_errors(contract), [])
        defer_sdk_in_parent_selection(policy)
        self.assertTrue(admission_contract_errors(contract))
        case["conditions"]["subjectEntries"].remove("cx-sdk")
        case["conditions"]["selectedModes"].pop("cx-sdk")
        case["expected"]["effect"]["entryCapabilityCoverage"].pop("cx-sdk")
        self.sync_selected_cases(policy)
        self.assertEqual(admission_contract_errors(contract), [])
        case["duties"] = case["duties"][:1]
        case["qualityAxes"] = case["qualityAxes"][:1]
        self.assertEqual(admission_contract_errors(contract), [])

    def lifecycle_binding_contract(self, scope_id='v33-codex-lifecycle'):
        contract = deepcopy(self.contract)
        policy = policy_for(contract)
        scope = next(row for row in policy['scopes'] if row['id'] == scope_id)
        parent = next(row for row in policy['cases'] if row['scope'] == 'v33-admitted-entry-lifecycle')
        case = deepcopy(parent)
        subjects = case.pop('subjectEntries')
        modes = {key: [mode for mode, row in parent['conditions']['entryDispositions'][key].get('modes', {}).items()
                       if row['status'] == 'selected'] for key in subjects}
        case.update(id='fixture-host-lifecycle', scope=scope['id'],
                    **{key: deepcopy(scope[key]) for key in
                       ('host', 'entry', 'duties', 'qualityAxes', 'scenarios', 'claims')},
                    conditions={**deepcopy(scope['conditions']), 'subjectEntries': subjects, 'selectedModes': modes},
                    oracle='Synthetic source/selection binding only; not whole-host lifecycle adequacy or observations.')
        policy['cases'].append(case)
        return contract

    def test_integration_rejects_incomplete_or_stale_selection(self):
        from yiyuan_accord.admission import _entry_selection, admission_contract_errors
        contract = self.lifecycle_binding_contract('v33-system-integration')
        self.assertEqual(admission_contract_errors(contract), [])
        for variant in ('missing-subject', 'missing-modes', 'missing-mode', 'unknown-mode', 'pending-mode',
                        'missing-applicability'):
            changed = deepcopy(contract)
            policy = policy_for(changed)
            conditions = policy['cases'][-1]['conditions']
            if variant == 'missing-subject':
                conditions['subjectEntries'].remove('cx-sdk')
                conditions['selectedModes'].pop('cx-sdk')
            elif variant == 'missing-modes':
                conditions.pop('selectedModes')
            elif variant == 'missing-mode':
                conditions['selectedModes']['chatgpt-desktop'].remove('remote')
            elif variant == 'missing-applicability':
                policy['scopes'] = []
                policy['cases'] = [policy['cases'][-1]]
                with self.assertRaisesRegex(ValueError, 'requires the applicability selection'):
                    _entry_selection(policy, {})
                continue
            else:
                conditions['selectedModes']['chatgpt-desktop'].append(
                    'chat' if variant == 'pending-mode' else 'invented')
            with self.subTest(variant=variant):
                self.assertTrue(admission_contract_errors(changed))

    def test_integration_definition_binds_selection_sources(self):
        contract = self.lifecycle_binding_contract('v33-system-integration')
        case = policy_for(contract)['cases'][-1]
        original = _definition(contract, case)
        for source in ('basis', 'subject', 'mode-catalog'):
            changed = deepcopy(contract)
            surfaces = changed['capabilityMap']['entrySurfaces']
            if source == 'basis':
                policy = policy_for(changed)
                for row in [*policy['scopes'], *policy['cases']]:
                    if 'entryDispositions' in row['conditions']:
                        row['conditions']['entryDispositions']['cx-cli']['basis'] += ' Revised source.'
            elif source == 'subject':
                next(row for row in surfaces['rows'] if row['id'] == 'chatgpt-desktop')['execution'] += ' Revised source.'
            else:
                surfaces['modeCatalog']['chatgpt-desktop'].reverse()
            with self.subTest(source=source):
                self.assertEqual(admission_contract_errors(changed), [])
                self.assertNotEqual(original, _definition(changed, case))
                if source == 'mode-catalog':
                    self.assertEqual(_reuse_definition(contract, case), _reuse_definition(changed, case))

    def test_integration_complete_evidence_waits_for_final_selection(self):
        contract = self.lifecycle_binding_contract('v33-system-integration')
        policy = policy_for(contract)
        case = policy['cases'][-1]
        case['conditions']['subjectEntries'].reverse()
        for modes in case['conditions']['selectedModes'].values(): modes.reverse()
        for final, pending in ((False, False), (True, True), (True, False)):
            for row in [*policy['scopes'], *policy['cases']]:
                if 'entryDispositions' not in row['conditions']: continue
                row['conditions']['selectionFinal'] = final
                defer_pending_entries(row['conditions'])
                row['conditions']['entryDispositions']['chatgpt-desktop']['modes']['chat']['status'] = (
                    'pending' if pending else 'deferred')
            with self.subTest(final=final, pending=pending), self.history():
                self.assertEqual(admission_contract_errors(contract), [])
                self.commit(contract)
                report = self.assess(contract, self.observer)
                self.assertEqual(report['errors'], [])
                self.assertEqual(case['id'] in report['acceptedCases'], final and not pending)
                self.assertEqual(report['entrySelection']['final'], final and not pending)
                self.assertEqual(report['caseRejections'].get(case['id'], []),
                                 [] if final and not pending else ['entry-selection-pending'])

    def test_integration_reuse_preserves_set_meaning_and_business_order(self):
        contract = self.lifecycle_binding_contract('v33-system-integration')
        case = policy_for(contract)['cases'][-1]
        case['conditions']['actions'] = ['inspect', 'deliver']
        original = deepcopy(contract)
        stored, reusable = _definition(contract, case), _reuse_definition(contract, case)
        for variant in ('subjects-reordered', 'subject-removed', 'mode-removed', 'actions-reordered'):
            changed = deepcopy(contract)
            target = policy_for(changed)['cases'][-1]
            conditions = target['conditions']
            if variant == 'subjects-reordered': conditions['subjectEntries'].reverse()
            elif variant == 'subject-removed':
                conditions['subjectEntries'].remove('cx-sdk')
                conditions['selectedModes'].pop('cx-sdk')
            elif variant == 'mode-removed': conditions['selectedModes']['chatgpt-desktop'].remove('remote')
            else: conditions['actions'].reverse()
            with self.subTest(variant=variant):
                self.assertNotEqual(stored, _definition(changed, target))
                self.assertEqual(bool(admission_contract_errors(changed)), variant.endswith('-removed'))
                self.assertEqual(reusable == _reuse_definition(changed, target), variant == 'subjects-reordered')
        self.assertEqual(contract, original)
        self.assertEqual(_definition(contract, case), stored)
        two_modes = deepcopy(case)
        modes = two_modes['conditions']['selectedModes']['chatgpt-desktop']
        modes.append('work-local')
        exact, reuse = _definition(contract, two_modes), _reuse_definition(contract, two_modes)
        modes.reverse()
        self.assertNotEqual(exact, _definition(contract, two_modes))
        self.assertEqual(reuse, _reuse_definition(contract, two_modes))

    def test_host_lifecycle_cannot_close_while_entry_selection_is_pending(self):
        contract = self.lifecycle_binding_contract()
        for row in entry_rows(policy_for(contract)):
            row['conditions']['entryDispositions']['cx-jetbrains']['status'] = 'pending'
        report = self.observe_commit(contract)
        self.assertEqual(report['errors'], [])
        self.assertNotIn('fixture-host-lifecycle', report['acceptedCases'])
        self.assertIn('v33-codex-lifecycle', report['acceptanceRequirements']['A06']['missingScopes']['package-lifecycle'])

    def test_host_lifecycle_rejects_stale_subject_and_mode_bindings(self):
        contract = self.lifecycle_binding_contract()
        self.assertEqual(admission_contract_errors(contract), [])
        for variant in ('missing-subject', 'missing-mode', 'pending-mode', 'unknown-mode'):
            changed = deepcopy(contract)
            case = policy_for(changed)['cases'][-1]
            if variant == 'missing-subject':
                case['conditions']['subjectEntries'].remove('cx-sdk')
                case['conditions']['selectedModes'].pop('cx-sdk')
            elif variant == 'missing-mode':
                case['conditions']['selectedModes']['chatgpt-desktop'].remove('remote')
            else:
                case['conditions']['selectedModes']['chatgpt-desktop'].append('chat' if variant == 'pending-mode' else 'invented')
            with self.subTest(variant=variant):
                self.assertTrue(admission_contract_errors(changed))

    def test_host_lifecycle_definition_depends_on_applicability_source(self):
        contract = self.lifecycle_binding_contract()
        case = policy_for(contract)['cases'][-1]
        old = _definition(contract, case)
        changed = deepcopy(contract)
        for row in [*policy_for(changed)['scopes'], *policy_for(changed)['cases']]:
            if 'entryDispositions' in row['conditions']:
                row['conditions']['entryDispositions']['cx-cli']['basis'] += ' Changed supported source.'
        self.assertNotEqual(_definition(changed, case), old)

    def test_host_lifecycle_accepts_final_reordered_binding(self):
        contract = self.lifecycle_binding_contract()
        policy = policy_for(contract)
        for row in entry_rows(policy):
            row['conditions']['selectionFinal'] = True
            defer_pending_entries(row['conditions'])
        case = policy['cases'][-1]
        case['conditions']['subjectEntries'].reverse()
        for modes in case['conditions']['selectedModes'].values(): modes.reverse()
        self.assertEqual(admission_contract_errors(contract), [])
        report = self.observe_commit(contract)
        self.assertEqual(report['errors'], [])
        self.assertIn(case['id'], report['acceptedCases'])

    def test_mode_declarations_reject_omission_drift_and_weakened_effects(self):
        for kind in ("missing-mode", "unknown-mode", "no-modes", "foreign-modes", "empty-basis",
                     "row-selected-without-mode", "mode-selected-without-row", "parent-drift",
                     "missing-effect", "extra-effect", "weakened-effect"):
            contract = deepcopy(self.contract)
            policy = policy_for(contract)
            for row in entry_rows(policy):
                dispositions = row["conditions"]["entryDispositions"]
                desktop = dispositions["chatgpt-desktop"]
                if kind == "missing-mode": desktop["modes"].pop("remote")
                if kind == "unknown-mode": desktop["modes"]["invented"] = deepcopy(desktop["modes"]["chat"])
                if kind == "no-modes":
                    for value in dispositions.values(): value.pop("modes", None)
                if kind == "foreign-modes": dispositions["cx-cli"]["modes"] = deepcopy(desktop["modes"])
                if kind == "empty-basis": desktop["modes"]["work-local"]["basis"] = " "
                if kind == "row-selected-without-mode": desktop["modes"]["remote"]["status"] = "deferred"
                if kind == "mode-selected-without-row": desktop["status"] = "pending"
            scope = next(row for row in policy["scopes"] if row["id"] == "v33-admitted-entry-delivery")
            case = next(row for row in policy["cases"] if row["scope"] == scope["id"])
            modes = case["expected"]["effect"]["entryDelivery"]["chatgpt-desktop"]["modes"]
            if kind == "parent-drift": scope["conditions"]["entryDispositions"]["chatgpt-desktop"]["modes"]["remote"]["basis"] += " Changed."
            if kind == "missing-effect": modes.clear()
            if kind == "extra-effect": modes["work-local"] = deepcopy(modes["remote"])
            if kind == "weakened-effect": modes["remote"] = {"boundedModeVerified": True}
            with self.subTest(kind=kind):
                self.assertTrue(admission_contract_errors(contract))

    def test_legacy_pending_modes_remain_readable_but_cannot_finalize_by_deletion(self):
        from yiyuan_accord.admission import admission_contract_errors, _entry_selection
        contract = deepcopy(self.contract)
        policy = policy_for(contract)
        for row in entry_rows(policy):
            for value in row["conditions"]["entryDispositions"].values():
                if value.pop("modes", None) is not None:
                    value["status"] = "pending"
            if "applicability" not in row.get("scope", row["id"]):
                row["subjectEntries"] = [key for key in row["subjectEntries"] if not key.startswith("chatgpt-")]
            if "expected" in row:
                for effects in row["expected"]["effect"].values():
                    for key in list(effects):
                        effects[key].pop("modes", None)
                        if key not in row["subjectEntries"]: effects.pop(key)
        for case in policy["cases"]:
            if case["scope"] == "v33-codex-entry-coverage":
                subjects = [key for key in case["conditions"]["subjectEntries"] if not key.startswith("chatgpt-")]
                case["conditions"]["subjectEntries"] = subjects
                case["conditions"]["selectedModes"] = {key: [] for key in subjects}
                matrix = case["expected"]["effect"]["entryCapabilityCoverage"]
                for key in set(matrix) - set(subjects):
                    matrix.pop(key)
        self.sync_selected_cases(policy)
        entries = {row["id"]: row["host"] for row in contract["capabilityMap"]["entrySurfaces"]["rows"]}
        self.assertEqual(admission_contract_errors(contract), [])
        self.assertFalse(_entry_selection(policy, entries)["final"])
        for row in entry_rows(policy):
            row["conditions"]["selectionFinal"] = True
            for value in row["conditions"]["entryDispositions"].values():
                if value["status"] == "pending": value["status"] = "deferred"
        self.assertTrue(admission_contract_errors(contract))

    def test_subject_entry_semantics_are_bound_without_changing_old_case_identity(self):
        from yiyuan_accord.admission import _definition, _reuse_definition
        policy = policy_for(self.contract)
        old_case = next(case for case in policy["cases"] if "subjectEntries" not in case)
        without_parents = deepcopy(self.contract)
        policy_for(without_parents)["scopes"] = [
            row for row in policy_for(without_parents)["scopes"] if "subjectEntries" not in row]
        policy_for(without_parents)["cases"] = [
            row for row in policy_for(without_parents)["cases"] if "subjectEntries" not in row]
        self.assertEqual(_definition(self.contract, old_case), _definition(without_parents, old_case))
        parent = next(case for case in policy["cases"] if case["scope"] == "v33-admitted-entry-delivery")
        before = _reuse_definition(self.contract, parent)
        changed = deepcopy(self.contract)
        entry = next(row for row in changed["capabilityMap"]["entrySurfaces"]["rows"]
                     if row["id"] == "cx-vscode")
        entry["environment"] += " Changed subject-entry semantics."
        self.assertNotEqual(before, _reuse_definition(changed, parent))

    def test_old_case_wrong_package_and_changed_conditions_cannot_supply_current_evidence(self):
        for kind in ("old-case", "package", "conditions", "recheck"):
            def observer(request):
                result = self.observer(request)
                if request["phase"] == "observe":
                    record = result["records"][0]
                    if kind == "old-case": record["case"] = "codex-cli-ordinary-entry-dev3-retained-reassessment"
                    if kind == "package": record["packageSha256"] = "0" * 64
                    if kind == "conditions": record["conditions"]["model"] = "unverified-replacement"
                elif kind == "recheck": result["conditions"] = {}
                return result
            with self.subTest(kind=kind):
                report = self.assess(observer=observer)
                self.assertNotIn(policy_for(self.contract)["cases"][0]["id"], report["acceptedCases"])
                self.assertFalse(report["candidateEligible"])
                self.assertTrue(report["errors"])

    def test_sparse_package_contract_rejects_invalid_or_broad_dependency_sets(self):
        contract, case = self.sparse_contract()
        projection = contract["delivery"]["hostProjections"][0]
        valid = list(case["packageFiles"])
        variants = (
            [],
            [projection["manifest"], projection["manifest"]],
            ["README.md", projection["manifest"]],
            [projection["manifest"], "plugins/yiyuan-accord-codex/not-declared.txt"],
            [value for value in valid if value != projection["manifest"]],
            [value for value in valid if value != projection["contract"]],
            [value for value in valid if value != projection["skill"]],
        )
        for package_files in variants:
            changed = deepcopy(contract)
            target = admission_row(changed, "cases", case["id"])
            target["packageFiles"] = package_files
            with self.subTest(packageFiles=package_files):
                self.assertTrue(admission_contract_errors(changed))
        for claim in ("package-lifecycle", "impact-assessment"):
            changed = deepcopy(contract)
            target = admission_row(changed, "cases", case["id"])
            target["claims"] = [claim]
            with self.subTest(claim=claim):
                self.assertTrue(admission_contract_errors(changed))
        a08 = deepcopy(contract)
        a08_requirement = admission_row(a08, "acceptanceRequirements", "A08")
        a08_requirement["requiredCoverage"]["function"].append(case["scope"])
        self.assertTrue(admission_contract_errors(a08))
        aggregate = deepcopy(self.contract)
        parent = next(row for row in policy_for(aggregate)["cases"]
                      if row["scope"] == "v33-admitted-entry-delivery")
        parent["packageFiles"] = valid
        self.assertTrue(admission_contract_errors(aggregate))

    def test_sparse_package_dependencies_are_definition_bound(self):
        from yiyuan_accord.admission import _reuse_definition
        contract, case = self.sparse_contract()
        original = _reuse_definition(contract, case)
        for action in ("add", "remove"):
            changed = deepcopy(contract)
            target = admission_row(changed, "cases", case["id"])
            if action == "add":
                target["packageFiles"].append(
                    "plugins/yiyuan-accord-codex/skills/coordinate-capabilities/SKILL.md")
            else:
                target["packageFiles"].remove(
                    "plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs")
            with self.subTest(action=action):
                self.assertNotEqual(original, _reuse_definition(changed, target))

    def test_oracle_reads_preserve_versions_and_bound_each_original_before_reuse(self):
        previous, candidate = "a" * 40, "b" * 40
        paths = ["plan", "source with spaces", "result"]
        requests = [f"{previous}:plan", f"{candidate}:plan",
                    f"{previous}:source with spaces", f"{previous}:result"]
        seen = set()

        def read():
            admission._read_oracle_files(self.root, paths, previous, candidate, {"plan"}, seen)

        def frame(size):
            return b"a" * 40 + b" blob %d\n" % size + b"x" * size + b"\n"

        # The shared package reader allows 1 MiB. These sources still stop at
        # one million bytes. No part of a failed read can count as a success.
        valid = frame(1_000_000) * 4
        for invalid in (frame(1) * 3 + frame(1_000_001), valid[:-1], valid + b"extra"):
            with patch.object(admission, "_bounded_git_bytes", return_value=invalid):
                with self.assertRaises(ValueError):
                    read()
                self.assertFalse(seen)
        with patch.object(admission, "_bounded_git_bytes", return_value=valid) as reader:
            read()
            read()
        self.assertEqual(seen, set(requests))
        reader.assert_called_once()
        self.assertEqual(reader.call_args.args[-1].decode().splitlines(), requests)

    def test_oracle_read_failure_recovers_without_leaking_between_assessments(self):
        first, later = policy_for(self.contract)["cases"][:2]
        path = sorted(set(first["oracleFiles"]) & set(later["oracleFiles"]))[0]
        locator = f"{self.git('rev-parse', 'HEAD')}:{path}"
        original_git = admission._bounded_git_bytes
        attempts = []

        @revise_phase(self.observer, "observe")
        def observer(response):
            response["records"] = [record for record in response["records"]
                                   if record["case"] in {first["id"], later["id"]}]

        def inject_failure(root, args, limit, stdin=None):
            if (args[-3:] == ("cat-file", "blob", locator)
                    or "--batch" in args and locator.encode() in stdin.splitlines()):
                attempts.append(args)
                if len(attempts) != 2:
                    raise subprocess.SubprocessError("synthetic oracle read failure")
            return original_git(root, args, limit, stdin)

        with patch.object(admission, "_bounded_git_bytes", side_effect=inject_failure):
            recovered = self.assess(observer=observer)
        self.assertEqual(len(attempts), 2)
        self.assertNotIn(first["id"], recovered["acceptedCases"])
        self.assertIn("source-evidence-unavailable", recovered["caseRejections"][first["id"]])
        self.assertIn(later["id"], recovered["acceptedCases"], recovered["errors"])

        with patch.object(admission, "_bounded_git_bytes", side_effect=inject_failure):
            unavailable = self.assess(observer=observer)
        self.assertEqual(len(attempts), 4)
        for case in (first, later):
            self.assertNotIn(case["id"], unavailable["acceptedCases"])
            self.assertIn("source-evidence-unavailable", unavailable["caseRejections"][case["id"]])

    def test_revision_package_snapshot_rejects_shared_assessment_budget_exhaustion(self):
        revision = self.git("rev-parse", "HEAD")
        projection = self.contract["delivery"]["hostProjections"][0]
        package = Path(projection["manifest"]).parents[1].as_posix()
        budgets = (
            {"calls": admission._PACKAGE_ASSESSMENT_CALLS, "files": 0, "bytes": 0},
            {"calls": 0, "files": admission._PACKAGE_ASSESSMENT_FILES, "bytes": 0},
            {"calls": 0, "files": 0, "bytes": admission._PACKAGE_ASSESSMENT_BYTES},
        )
        for budget in budgets:
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                admission._revision_package_snapshot(self.root, revision, package, budget)

    def test_assessment_package_cache_is_isolated_and_cannot_mutate_validated_bytes(self):
        revision = self.git("rev-parse", "HEAD")
        package = Path(self.contract["delivery"]["hostProjections"][0]["manifest"]).parents[1].as_posix()
        budget = {"calls": 0, "files": 0, "bytes": 0}
        cache = {}
        first = admission._assessment_package_snapshot(self.root, revision, package, budget, cache)
        charged = deepcopy(budget)
        first["files"].clear()
        first["modes"].clear()
        second = admission._assessment_package_snapshot(self.root, revision, package, budget, cache)
        self.assertTrue(second["files"])
        self.assertTrue(second["modes"])
        self.assertEqual(budget, charged)
        with patch.object(admission, "_revision_package_snapshot", return_value=second) as reader:
            for root, rev, path, scope in (
                (self.root / "other", revision, package, cache),
                (self.root, "a" * 40, package, cache),
                (self.root, revision, package + "-other", cache),
                (self.root, revision, package, {}),
                (self.root, "HEAD", package, cache),
                (self.root, "HEAD", package, cache),
            ):
                admission._assessment_package_snapshot(root, rev, path, budget, scope)
            self.assertEqual(reader.call_count, 6)
        budget["calls"] = admission._PACKAGE_ASSESSMENT_CALLS
        self.assertEqual(admission._assessment_package_snapshot(
            self.root, revision, package, budget, cache), second)
        with self.assertRaises(ValueError):
            admission._assessment_package_snapshot(self.root, revision, package + "-new", budget, cache)

    def test_assessment_package_cache_never_caches_failed_reads_or_refunds_their_budget(self):
        revision = self.git("rev-parse", "HEAD")
        package = Path(self.contract["delivery"]["hostProjections"][0]["manifest"]).parents[1].as_posix()
        budget = {"calls": 0, "files": 0, "bytes": 0}
        cache = {}
        with patch.object(admission, "_batch_blobs", side_effect=ValueError("fixture batch failure")):
            for _ in range(2):
                with self.assertRaises(ValueError):
                    admission._assessment_package_snapshot(self.root, revision, package, budget, cache)
        self.assertEqual(cache, {})
        self.assertEqual(budget["calls"], 4)
        self.assertEqual(budget["bytes"], 2 * admission._PACKAGE_TREE_BYTES)

    def test_failed_package_reads_consume_the_shared_assessment_budget(self):
        revision = self.git("rev-parse", "HEAD")
        projection = self.contract["delivery"]["hostProjections"][0]
        package = Path(projection["manifest"]).parents[1].as_posix()
        missing_budget = {"calls": 0, "files": 0, "bytes": 0}
        for _ in range(2):
            with self.assertRaises(ValueError):
                admission._revision_package_snapshot(
                    self.root, revision, package + "-missing", missing_budget)
        self.assertEqual(missing_budget, {"calls": 2, "files": 0, "bytes": 0})
        batch_budget = {"calls": 0, "files": 0, "bytes": 0}
        with patch.object(admission, "_batch_blobs", side_effect=ValueError("fixture batch failure")):
            for _ in range(2):
                with self.assertRaises(ValueError):
                    admission._revision_package_snapshot(
                        self.root, revision, package, batch_budget)
        self.assertEqual(batch_budget["calls"], 4)
        self.assertGreater(batch_budget["files"], 0)
        self.assertEqual(batch_budget["bytes"], 2 * admission._PACKAGE_TREE_BYTES)

    def change_coordinate_skill(self):
        path = self.root / "plugins/yiyuan-accord-codex/skills/coordinate-capabilities/SKILL.md"
        with path.open("a", encoding="utf-8") as stream:
            stream.write("\nCoordinate skill fixture change.\n")

    def test_sparse_package_reuses_unselected_skill_and_manifest_version_only(self):
        for change in ("unselected-skill", "manifest-version"):
            with self.subTest(change=change), self.history():
                contract, case = self.sparse_contract()
                self.commit(contract)
                capture, records = self.capture()
                self.assertIn(case["id"], self.assess(contract, capture)["acceptedCases"])
                original_records = records()
                old_package = next(row for row in original_records if row["case"] == case["id"])["packageSha256"]
                if change == "unselected-skill":
                    self.change_coordinate_skill()
                else:
                    projection = contract["delivery"]["hostProjections"][0]
                    manifest_path = self.root / projection["manifest"]
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                    version = manifest['version'].split('+', 1)[0] + "+codex.20260921123456"
                    manifest["version"] = version
                    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    contract["delivery"]["version"] = version
                    projection["packageVersion"] = version
                self.update_package_identity(contract)
                self.commit(contract)
                report = self.assess(contract, self.replay(original_records))
                self.assertIn(case["id"], report["acceptedCases"], report["errors"])
                reuse = report["packageReuse"][case["id"]]
                self.assertEqual(reuse["evaluatedPackageSha256"], old_package)
                self.assertEqual(reuse["currentPackageSha256"],
                                 contract["delivery"]["hostProjections"][0]["packageSha256"])
                self.assertNotEqual(reuse["evaluatedPackageSha256"], reuse["currentPackageSha256"])
                self.assertEqual(reuse["packageFiles"], sorted(case["packageFiles"]))
                self.assertEqual(reuse["claimLimit"],
                                 "selected-files-unchanged-not-dependency-completeness")

    def test_sparse_package_rejects_selected_bytes_and_relabelled_record(self):
        changes = {
            "skill": "plugins/yiyuan-accord-codex/skills/maintain-task-continuity/SKILL.md",
            "runtime": "plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs",
            "manifest-description": "plugins/yiyuan-accord-codex/.codex-plugin/plugin.json",
            "manifest-base-version": "plugins/yiyuan-accord-codex/.codex-plugin/plugin.json",
            "manifest-custom-cache": "plugins/yiyuan-accord-codex/.codex-plugin/plugin.json",
        }
        for change, locator in changes.items():
            with self.subTest(change=change), self.history():
                contract, case = self.sparse_contract()
                self.commit(contract)
                capture, records = self.capture()
                self.assertIn(case["id"], self.assess(contract, capture)["acceptedCases"])
                original_records = records()
                path = self.root / locator
                if change in {"manifest-description", "manifest-base-version", "manifest-custom-cache"}:
                    value = json.loads(path.read_text(encoding="utf-8"))
                    if change == "manifest-description":
                        value["description"] += " Changed."
                    else:
                        value["version"] = ("4.0.0-dev.1+codex.20260921123456"
                                            if change == "manifest-base-version"
                                            else value['version'].split('+', 1)[0] + "+codex.fixture")
                        contract["delivery"]["version"] = value["version"]
                        contract["delivery"]["hostProjections"][0]["packageVersion"] = value["version"]
                    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                else:
                    path.write_text(path.read_text(encoding="utf-8") + "\nSelected fixture change.\n", encoding="utf-8")
                self.update_package_identity(contract)
                self.commit(contract)
                report = self.assess(contract, self.replay(original_records))
                self.assertNotIn(case["id"], report["acceptedCases"])
                self.assertTrue(report["errors"])
                reason = ("reuse-definition-mismatch"
                          if change in {"manifest-base-version", "manifest-custom-cache"}
                          else "selected-package-dependency-changed")
                self.assertIn(reason, report["caseRejections"][case["id"]])
        with self.history():
            contract, case = self.sparse_contract()
            self.commit(contract)
            capture, records = self.capture()
            self.assess(contract, capture)
            original_records = records()
            self.change_coordinate_skill()
            self.update_package_identity(contract)
            self.commit(contract)
            current_hash = contract["delivery"]["hostProjections"][0]["packageSha256"]
            def relabel(rows, _request):
                next(row for row in rows if row["case"] == case["id"])["packageSha256"] = current_hash
            report = self.assess(contract, self.replay(original_records, relabel))
            self.assertNotIn(case["id"], report["acceptedCases"])
            self.assertTrue(report["errors"])

    @with_fixture_history
    def test_default_and_lifecycle_cases_keep_complete_package_binding(self):
        capture, records = self.capture()
        self.assess(self.contract, capture)
        original_records = records()
        changed = deepcopy(self.contract)
        self.change_coordinate_skill()
        self.update_package_identity(changed)
        self.commit(changed)
        report = self.assess(changed, self.replay(original_records))
        shared = 'v33-ag-lifecycle-01'
        other = {c['id'] for c in policy_for(self.contract)['cases'] if c['host'] != 'codex'}
        self.assertEqual(set(report['acceptedCases']), other - {shared})
        self.assertIn('reuse-definition-mismatch', report['caseRejections'][shared])
        self.assertTrue(report['errors'])

    def test_changed_executable_oracle_invalidates_only_dependent_current_cases(self):
        capture, records = self.capture()
        self.assertTrue(self.assess(observer=capture)["acceptedCases"])
        with self.history():
            locator = "scripts/observe_codex_entry.py"
            path = self.root / locator
            path.write_text(path.read_text(encoding="utf-8") + "\nChanged synthetic acceptance dependency.\n", encoding="utf-8")
            self.commit(self.contract)
            expected = sorted(case["id"] for case in policy_for(self.contract)["cases"]
                              if locator not in case["oracleFiles"])
            self.assertEqual(self.assess(observer=self.replay(records()))["acceptedCases"], expected)

    def test_navigation_updates_preserve_evidence_but_changed_case_criteria_do_not(self):
        capture, records = self.capture()
        expected = sorted(case["id"] for case in policy_for(self.contract)["cases"])
        before = self.assess(observer=capture)
        self.assertEqual(before["acceptedCases"], expected)
        replay = self.replay(records())  # Reviews still bind the current candidate.
        with self.history():
            for name in ("PROCEDURE-v3.3.md", "CONTINUATION.md", "PLAN-v3.3.md", "ACCEPTANCE-v3.3.md"):
                path = self.root / "docs/operations" / name
                path.write_text(path.read_text(encoding="utf-8") + "\nSynthetic historical observation only.\n", encoding="utf-8")
            self.commit(self.contract)
            report = self.assess(observer=replay)
            self.assertEqual(report["errors"], [])
            self.assertEqual(report["acceptedCases"], expected)
            self.assertEqual(report["candidateEligible"], before["candidateEligible"])
            changed = deepcopy(self.contract)
            case = policy_for(changed)["cases"][0]
            case["oracle"] += " Changed synthetic normative decision."
            self.commit(changed)
            self.assertEqual(self.assess(changed, observer=replay)["acceptedCases"],
                             [key for key in expected if key != case["id"]])

    def test_progress_descriptions_do_not_change_reuse_but_quality_floors_do(self):
        from yiyuan_accord.admission import _definition, _reuse_definition
        case = policy_for(self.contract)["cases"][0]
        old = _definition(self.contract, case)
        reusable = _reuse_definition(self.contract, case)
        changed = deepcopy(self.contract)
        entry = next(row for row in changed["capabilityMap"]["entrySurfaces"]["rows"] if row["id"] == case["entry"])
        entry["observation"] = "Updated progress; no execution condition changed."
        entry["currentEffect"] = "described-in-current-progress"
        duty = next(row for row in changed["acceptance"]["duties"] if row["id"] in case["duties"])
        duty["assessment"] = "progress-update"
        duty["evidence"] = ["new-observation-pointer"]
        floor = next(row for row in changed["systemOptimization"]["qualityAxes"] if row["id"] in case["qualityAxes"])
        floor["assessment"] = "progress-update"
        self.assertNotEqual(_definition(changed, case), old)
        self.assertEqual(_reuse_definition(changed, case), reusable)
        duty["requiredOutcome"] += " A new necessary outcome."
        self.assertNotEqual(_reuse_definition(changed, case), reusable)
        duty["requiredOutcome"] = next(row for row in self.contract["acceptance"]["duties"] if row["id"] == duty["id"])["requiredOutcome"]
        floor["floor"] += " A new necessary condition."
        self.assertNotEqual(_reuse_definition(changed, case), reusable)

    def test_complete_synthetic_coverage_uses_existing_review_and_recheck_chain(self):
        contract = deepcopy(self.contract)
        policy = policy_for(contract)
        total = sum(map(len, policy['requiredCoverage'].values()))
        template = next(c for c in policy['cases'] if c['host'] == 'codex')
        coverage_template = next(c for c in policy['cases'] if c['scope'] == 'v33-codex-entry-coverage')
        lifecycle_template = self.lifecycle_binding_contract()['acceptance']['admission']['cases'][-1]
        # The positive algorithm exercise must retain every role's entry and
        # scenario denominator, even when replacing its observations with mocks.
        reader = next(c for c in policy["cases"]
                      if c["entry"] == "cx-cli" and "readme-first-use" in c["scenarios"])
        marketplace = next(p["marketplace"] for p in contract["delivery"]["hostProjections"]
                           if p["id"] == "codex")
        self.assertIn(marketplace, reader["oracleFiles"])
        transfer = next(c for c in policy["cases"]
                        if c["host"] == "codex" and "transfer-writer" in c["scenarios"])
        original_scopes = {s['id']: s for s in policy['scopes']}
        # Keep each other host's actual scopes and all its cases, never a Codex stand-in.
        preserve = ENTRY_PARENTS | {s['id'] for s in policy['scopes'] if s['host'] != 'codex'}
        # Implicit selection is bound to the original case ID and entry.
        # Keep the whole scope so its sibling cases retain their own roles.
        preserve.update(c['scope'] for c in policy['cases']
                        if 'implicitSkill' in c['expected']['effect'])
        policy['scopes'] = [s for s in policy['scopes'] if s['id'] in preserve]
        policy['cases'] = [c for c in policy['cases'] if c['scope'] in preserve]
        for row in [*policy['scopes'], *policy['cases']]:
            if row.get('scope', row['id']) in ENTRY_PARENTS:
                row['conditions']['selectionFinal'] = True
                defer_pending_entries(row['conditions'])
        for claim, scope_ids in policy["requiredCoverage"].items():
            for scope_id in scope_ids:
                if scope_id in preserve:
                    continue
                case = deepcopy(coverage_template if scope_id == "v33-codex-entry-coverage"
                                     else lifecycle_template if scope_id == 'v33-codex-lifecycle' else template)
                case.update(id="fixture-" + scope_id, scope=scope_id, claims=[claim],
                            entry=original_scopes[scope_id]['entry'],
                            scenarios=deepcopy(original_scopes[scope_id]['scenarios']),
                            duties=[r["id"] for r in contract["acceptance"]["duties"]],
                            qualityAxes=[r["id"] for r in contract["systemOptimization"]["qualityAxes"]])
                if scope_id == 'v33-system-integration':
                    for key in ('subjectEntries', 'selectedModes'):
                        case['conditions'][key] = deepcopy(lifecycle_template['conditions'][key])
                if "readme-first-use" in case["scenarios"]:
                    case["expected"]["effect"]["firstContact"] = deepcopy(reader["expected"]["effect"]["firstContact"])
                    if marketplace not in case["oracleFiles"]:
                        case["oracleFiles"].append(marketplace)
                if "transfer-writer" in case["scenarios"]:
                    case["expected"]["poststate"]["continuity"] = deepcopy(transfer["expected"]["poststate"]["continuity"])
                if claim == "impact-assessment": case["expected"]["comparison"] = {"fixtureAssessment": True}
                policy["cases"].append(case)
                policy["scopes"].append({**{k: deepcopy(case[k]) for k in
                    ("host", "entry", "duties", "qualityAxes", "scenarios", "claims", "conditions")},
                    "id": scope_id, "rule": "Synthetic scope for algorithm exercise, not actual coverage."})
        # Generic successes remain insufficient under the current precise contract.
        # This observer is explicitly synthetic; no real outcome is authored here.
        with self.history():
            self.commit(contract)
            generic = self.assess(contract, self.observer)
            self.assertEqual(generic['errors'], [])
            self.assertEqual(len(generic['acceptedCases']), len(policy['cases']))
            self.assertFalse(generic['candidateEligible'])
            self.assertFalse(generic['functionalCompletion'])
            self.assertTrue(any(r['missingObligations'] for r in generic['acceptanceRequirements'].values()))
        # Supply complete, scope/claim-bound mock consequences for the positive
        # algorithm path. Preserve the original coverage and all negative checks.
        for requirement in policy['acceptanceRequirements']:
            for obligation in requirement['outcomeObligations']:
                for case in policy['cases']:
                    if case['scope'] != obligation['scope'] or obligation['claim'] not in case['claims']:
                        continue
                    source = obligation['source']['path']
                    if source not in case['oracleFiles']:
                        case['oracleFiles'].append(source)
                    parts = [p.replace('~1', '/').replace('~0', '~')
                             for p in obligation['pointer'].split('/')[1:]]
                    node = case['expected']
                    for part in parts[:-1]:
                        node = node.setdefault(part, {})
                    node[parts[-1]] = True
        split = deepcopy(contract)
        split_cases = policy_for(split)['cases']
        first = next(c for c in split_cases if c['scope'] == 'v33-system-integration')
        second = deepcopy(first)
        second['id'] += '-remaining-duties'
        first['duties'], second['duties'] = first['duties'][:1], second['duties'][1:]
        split_cases.append(second)
        planned = self.assess(split)
        self.assertEqual(planned['errors'], [])
        gap = planned['caseBindingGaps']['v33-system-integration']['function']
        self.assertFalse(any(gap['missingDimensions'].values()))
        self.assertTrue(gap['jointCaseMissing'])
        self.assertEqual(planned['progress']['coverageWithoutCases'], 0)
        self.assertFalse(planned['candidateEligible'])
        with self.history():
            self.commit(contract)
            phases = []
            def observer(request):
                phases.append(request["phase"])
                return self.observer(request)
            report = self.assess(contract, observer)
            self.assertEqual(report["errors"], [])
            self.assertEqual(phases, ["observe", "recheck"])
            self.assertTrue(report["candidateEligible"])
            self.assertTrue(all(r["complete"] for r in report["acceptanceRequirements"].values()))
            self.assertEqual(report["incrementalValue"], "unverified")
            self.assertEqual(report["progress"]["requirementsComplete"], 8)
            self.assertEqual(report["progress"]["coverageVerified"], total)
            self.assertEqual(report['caseBindingGaps'], {})
            @revise_phase(self.observer, "observe")
            def missing_continuity(result):
                result["records"] = [r for r in result["records"]
                                     if r["case"] != "fixture-v33-autonomous-continuity"]
            report = self.assess(contract, missing_continuity)
            self.assertFalse(report["acceptanceRequirements"]["A05"]["complete"])
            self.assertFalse(report["acceptanceRequirements"]["A08"]["complete"])
            self.assertEqual(report["acceptanceRequirements"]["A08"]["blockedBy"], ["A05"])
            self.assertTrue(report["acceptanceRequirements"]["A01"]["complete"])
            self.assertEqual(report["progress"]["requirementsComplete"], 6)
            self.assertEqual(report["progress"]["coverageVerified"], total - 1)
            @revise_phase(self.observer, "observe")
            def missing(result):
                result["records"] = [row for row in result["records"]
                                     if row["case"] != "fixture-v33-system-impact-assessment"]
            report = self.assess(contract, missing)
            self.assertFalse(report["candidateEligible"])
            self.assertFalse(report["acceptanceRequirements"]["A08"]["complete"])
            self.assertTrue(report["acceptanceRequirements"]["A01"]["complete"])

        # Split just one required relationship in the terminal fixture.
        # Every individual dimension and receipt is still present.
        disconnected = deepcopy(contract)
        cases = policy_for(disconnected)["cases"]
        terminal = next(c for c in cases if c["scope"] == "v33-ag-terminal")
        other = deepcopy(terminal)
        other["id"] += "-other-duties"
        terminal["duties"].remove("research-learning-and-reuse")
        other["scenarios"].remove("conditional-alignment-and-discovery")
        cases.append(other)
        with self.history():
            self.commit(disconnected)
            report = self.assess(disconnected, self.observer)
            self.assertEqual(report["errors"], [])
            self.assertEqual(len(report["acceptedCases"]), len(cases))
            self.assertEqual(report["caseBindingGaps"], {})
            self.assertEqual(report["scenarioDutyGaps"], {
                "antigravity": {"conditional-alignment-and-discovery": ["research-learning-and-reuse"]}})
            self.assertFalse(report["candidateEligible"])
            self.assertFalse(report["functionalCompletion"])
            self.assertFalse(report["acceptanceRequirements"]["A08"]["complete"])
            self.assertEqual(report["progress"]["requirementsComplete"], 7)
            self.assertEqual(report["progress"]["coverageVerified"], total)

        # Even if every remaining case is admitted, removing an execution
        # instance cannot vacuously discharge its still-required scope.
        for empty_scope, requirement in (("v33-systemic-correction", "A04"),
                                         ("v33-codex-cli-ordinary-delivery", "A07")):
            missing_case = deepcopy(contract)
            remaining = policy_for(missing_case)["cases"]
            remaining[:] = [case for case in remaining if case["scope"] != empty_scope]
            with self.subTest(empty_scope=empty_scope), self.history():
                self.commit(missing_case)
                report = self.assess(missing_case, self.observer)
                self.assertEqual(report["errors"], [])
                self.assertEqual(len(report["acceptedCases"]), len(remaining))
                self.assertFalse(report["candidateEligible"])
                self.assertFalse(report["functionalCompletion"])
                self.assertIn(empty_scope, report["acceptanceRequirements"]
                              [requirement]["missingScopes"]["function"])
                self.assertFalse(report["acceptanceRequirements"]["A08"]["complete"])

        # Individually valid episodes cannot be unioned into an integrated run.
        integration = next(c for c in policy["cases"] if c["scope"] == "v33-system-integration")
        second = deepcopy(integration)
        second["id"] += "-separate-episode"
        duties = integration["duties"]
        integration["duties"], second["duties"] = duties[:1], duties[1:]
        policy["cases"].append(second)
        with self.history():
            self.commit(contract)
            report = self.assess(contract, self.observer)
            self.assertEqual(report["errors"], [])
            self.assertEqual(len(report["acceptedCases"]), len(policy["cases"]))
            self.assertFalse(report["candidateEligible"])
            self.assertFalse(report["functionalCompletion"])
            self.assertIn("v33-system-integration", report["unjoinedCoverage"]["function"])
            self.assertFalse(report["acceptanceRequirements"]["A08"]["complete"])
            @revise_phase(self.observer, "observe")
            def failed_impact(result):
                record = next(r for r in result["records"]
                              if r["case"] == "fixture-v33-system-impact-assessment")
                record["facts"]["comparison"]["value"]["fixtureAssessment"] = False
            report = self.assess(contract, failed_impact)
            self.assertFalse(report["candidateEligible"])
            self.assertFalse(report["acceptanceRequirements"]["A08"]["complete"])
            self.assertTrue(report["acceptanceRequirements"]["A01"]["complete"])


if __name__ == "__main__":
    unittest.main()
