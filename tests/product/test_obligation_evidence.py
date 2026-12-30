"""Synthetic public admission tests; these are not native execution evidence."""
import copy
from datetime import datetime, timedelta, timezone
from functools import partial
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tests.product import test_admission as fixtures, test_development
from tests.product.test_admission import admission_row, policy_for, with_fixture_history
from yiyuan_accord import admission as a, development as d


def obligation(contract, key):
    requirements = policy_for(contract)['acceptanceRequirements']
    return next(o for r in requirements for o in r['outcomeObligations'] if o['id'] == key)


def refresh_node_source(witness, node):
    body = {key: value for key, value in node.items() if key != 'source'}
    witness['sources'][node['source']]['sha256'] = a._hash(body)


class ObligationEvidenceTests(unittest.TestCase):
    # Reuse the owned temporary Git fixture without inheriting its test suite.
    setUpClass = classmethod(fixtures.CurrentDevelopmentEvidenceTests.setUpClass.__func__)
    git = classmethod(fixtures.DevelopmentEvidenceTests.git.__func__)
    history = fixtures.DevelopmentEvidenceTests.history
    observer = fixtures.CurrentDevelopmentEvidenceTests.observer
    commit = fixtures.CurrentDevelopmentEvidenceTests.commit
    def assess(self, contract=None, observer=None):
        clock = a.datetime
        class FixtureClock(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock.now(tz) + timedelta(seconds=2)
        # Leave room after fixture commits for a strictly ordered execution
        # before canonical whole-second review; retain outer expiry clocks.
        with patch.object(fixtures, 'datetime', FixtureClock), patch.object(a, 'datetime', FixtureClock):
            return fixtures.CurrentDevelopmentEvidenceTests.assess(self, contract, observer)
    IDS = ["a02-delegated-managed-selection", "a02-explicit-policy-native-adoption"]
    REJECTED_EXECUTOR_MODES = (
        ('chatgpt-mobile', 'remote'), ('chatgpt-desktop', 'remote'),
        ('cx-desktop', 'remote'), ('cx-desktop', 'remote '),
        ('cx-sdk', 'remote\u200b'), ('cx-sdk', 'remote\u3164'), ('cx-sdk', None),
    )

    def revised_observer(self, base, state, change, *, refresh=False):
        def observer(request):
            result = base(request)
            if request['phase'] == 'observe':
                witness = result['obligationEvidence']['supplement-1']
                change(witness)
                if refresh:
                    for node in witness['chain']:
                        refresh_node_source(witness, node)
                self.seal(witness, state)
            return result
        return observer

    def assess_base(self, contract, case, observer):
        report = self.assess(contract, observer)
        self.assert_base_admitted(case, report)
        return report

    def missing(self, report, key):
        return report['acceptanceRequirements'][key]['missingObligations']

    def supplement(self, report):
        return report.get('obligationEvidence', {}).get('supplement-1', {})

    def assert_base_admitted(self, case, report):
        self.assertIn(case['id'], report['acceptedCases'], report['errors'])

    def assert_supplement_rejected(self, report):
        self.assertFalse(report.get('obligationEvidence'), report.get('obligationEvidenceRejections'))

    @staticmethod
    def bind_first_selection(witness, origin='coordinator', at=None):
        bound, chosen = witness['chain'][:2]
        input_sha = hashlib.sha256(bound['facts']['naturalInput'].encode()).hexdigest()
        first = {'origin': origin, 'at': at or chosen['at'], 'inputSource': 'original-input', 'source': 'first-choice'}
        source = {'episodeId': chosen['episodeId'], 'operationId': chosen['operationId'],
                  'managedSkill': witness['execution']['managedSkill']['id'], 'inputSha256': input_sha,
                  'origin': origin, 'at': first['at']}
        if 'managedSkill' not in bound['facts']:
            bound['facts']['inputSourceRef'] = 'fixture://original-input'
            material = witness['invocationEvidence']
            source.update(inputSourceRef=bound['facts']['inputSourceRef'],
                          skillSource=witness['sources'][material['skillSource']],
                          policySource=witness['sources'][material['policySource']])
        for key, digest in (('original-input', input_sha), ('first-choice', a._hash(source))):
            witness['sources'][key] = {'sourceRef': 'fixture://' + key, 'sha256': digest, 'kind': 'execution-observation'}
        chosen['facts']['firstSelection'] = first

    @with_fixture_history
    def test_coordinator_adoption_requires_the_exact_eligible_skill_sources(self):
        contract, case, base, state = self.fixture()
        for condition in ('missing', 'changed-body', 'unreviewed-explicit', 'unreviewed-native-opt-out', 'delegated-explicit',
                          'unknown', 'implicit-enabled', 'nested-setting', 'author-exclusion'):
            with self.subTest(condition=condition):
                def revise(w):
                    material = w.get('invocationEvidence')
                    if condition in ('unreviewed-explicit', 'unreviewed-native-opt-out'):
                        selection = w['chain'][1]
                        del selection['facts']['invocationReview']
                        refresh_node_source(w, selection)
                    if condition == 'missing':
                        w.pop('invocationEvidence', None)
                    elif condition != 'unreviewed-native-opt-out':
                        if condition == 'author-exclusion':
                            material['permitsCoordinator'] = False
                        elif condition == 'changed-body':
                            material['skillText'] += '\nUnreviewed change.'
                        else:
                            if condition in ('implicit-enabled', 'nested-setting'):
                                text_key, source_key, identity = 'policyText', 'policySource', 'sourcePolicy'
                                material[text_key] = ('policy:\n  remarks:\n    allow_implicit_invocation: false\n'
                                                      if condition == 'nested-setting' else 'policy:\n  allow_implicit_invocation: true\n')
                            else:
                                text_key, source_key, identity = 'skillText', 'skillSource', 'managedSkill'
                                value = 'ambiguous' if condition == 'unknown' else 'true'
                                material[text_key] = material[text_key].replace('name:', 'disable-model-invocation: ' + value + '\nname:')
                            digest = hashlib.sha256(material[text_key].encode()).hexdigest()
                            w['sources'][material[source_key]]['sha256'] = digest
                            w['execution'][identity]['sha256'] = digest
                            for node in w['chain']:
                                if identity in node['facts']:
                                    node['facts'][identity]['sha256'] = digest
                                refresh_node_source(w, node)
                            self.bind_first_selection(w)
                            refresh_node_source(w, w['chain'][1])
                observer = self.revised_observer(base, state, revise)
                report = self.assess_base(contract, case, observer)
                self.assertEqual('supplement-1' in report.get('obligationEvidence', {}), condition == 'delegated-explicit')

    def test_first_selection_and_native_policy_support_their_own_leaves(self):
        ordinary = 'Review the supplied record.'
        managed, native = self.IDS
        cases = (
            ('absent', 'absent', 'coordinator', ordinary, [managed, native]),
            ('unverified-absence', 'absent', 'coordinator', ordinary, []),
            ('interface-only', 'unspecified', 'coordinator', ordinary, [managed, native]),
            ('implicit-enabled', 'implicit-enabled', 'coordinator', ordinary, [managed]),
            ('named', 'explicit-only', 'user-named', 'Review it using the fixture workflow.', [native]),
            ('reminder', 'explicit-only', 'user-reminder', ordinary, [native]),
            ('controlled', 'explicit-only', 'controller-preselected', ordinary, [native]),
            ('unobserved', 'explicit-only', 'unknown', ordinary, [native]),
            ('contrary-native-mention', 'explicit-only', 'coordinator', 'Use $fixture-skill for the review.', [native]),
            ('choice-before-bound-input', 'explicit-only', 'coordinator', ordinary, [native]),
            ('choice-at-binding', 'explicit-only', 'coordinator', ordinary, [native]),
            ('preselected-in-binding', 'explicit-only', 'coordinator', ordinary, [native]),
            ('partial-preselection', 'explicit-only', 'coordinator', ordinary, []),
            ('input-changed', 'explicit-only', 'coordinator', ordinary, []),
            ('foreign-decision-source', 'explicit-only', 'coordinator', ordinary, []),
        )
        with self.history():
            contract, case, base, state = self.fixture()
            for label, mode, origin, prompt, expected in cases:
                with self.subTest(label=label):
                    def revise(w):
                        m, execution = w['invocationEvidence'], w['execution']
                        if label != 'implicit-enabled':
                            m['skillText'] = m['skillText'].replace('name:', 'disable-model-invocation: true\nname:')
                        skill_sha = hashlib.sha256(m['skillText'].encode()).hexdigest()
                        execution['managedSkill']['sha256'] = w['sources'][m['skillSource']]['sha256'] = skill_sha
                        policy_text = {'absent': None, 'unspecified': 'interface:\n  display_name: Review\n',
                            'implicit-enabled': 'policy:\n  allow_implicit_invocation: true\n',
                            'explicit-only': m['policyText']}[mode]
                        m['policyText'] = policy_text
                        policy_sha = None if policy_text is None else hashlib.sha256(policy_text.encode()).hexdigest()
                        execution['sourcePolicy'] = {'mode': mode, 'sha256': policy_sha}
                        absent = {'episodeId': execution['episodeId'], 'operationId': execution['operationId'],
                            'managedSkill': execution['managedSkill'], 'skillSourceRef': w['sources'][m['skillSource']]['sourceRef'],
                            'path': 'agents/openai.yaml', 'status': 'unreadable' if label == 'unverified-absence' else 'absent'}
                        w['sources'][m['policySource']]['sha256'] = policy_sha or a._hash(absent)
                        bound, chosen = w['chain'][:2]
                        bound['facts']['naturalInput'] = prompt
                        prior = (datetime.fromisoformat(bound['at']) - timedelta(seconds=1)).isoformat()
                        if label == 'preselected-in-binding':
                            bound['facts'].update(managedSkill=execution['managedSkill'], sourcePolicy=execution['sourcePolicy'])
                            del bound['facts']['inputSourceRef']
                        choice_at = {'choice-before-bound-input': prior, 'choice-at-binding': bound['at']}.get(label)
                        self.bind_first_selection(w, origin, choice_at)
                        if label == 'input-changed':
                            bound['facts']['naturalInput'] += ' Altered after collection.'
                        if label == 'foreign-decision-source':
                            w['sources']['first-choice']['sha256'] = w['sources']['analysis']['sha256']
                        if label == 'implicit-enabled':
                            del chosen['facts']['invocationReview']
                        for node in w['chain']:
                            if node is not bound or label == 'preselected-in-binding':
                                node['facts'].update(managedSkill=execution['managedSkill'], sourcePolicy=execution['sourcePolicy'])
                            elif label == 'partial-preselection':
                                node['facts']['managedSkill'] = execution['managedSkill']
                            refresh_node_source(w, node)
                    observer = self.revised_observer(base, state, revise)
                    report = self.assess_base(contract, case, observer)
                    leaf = self.supplement(report)
                    self.assertEqual(leaf.get('supportedObligations', []), expected, report.get('obligationEvidenceRejections'))

    @with_fixture_history
    def test_first_choice_cannot_borrow_another_occurrence_or_same_named_source(self):
        contract, case, base, state = self.fixture()
        for variant in ('repeated-input', 'same-name-other-source'):
            with self.subTest(variant=variant):
                def revise(w):
                    chosen = w['chain'][1]
                    if variant == 'repeated-input':
                        original = w['sources']['original-input']
                        w['sources']['other-input'] = {**original, 'sourceRef': 'fixture://other-turn/input'}
                        chosen['facts']['firstSelection']['inputSource'] = 'other-input'
                    else:
                        material = w['invocationEvidence']
                        for name, identity in (('skill', 'managedSkill'), ('policy', 'sourcePolicy')):
                            material[name + 'Text'] += '\n# Different installed copy.\n'
                            row = w['sources'][material[name + 'Source']]
                            row['sourceRef'] = 'fixture://other-copy/' + name
                            row['sha256'] = hashlib.sha256(material[name + 'Text'].encode()).hexdigest()
                            w['execution'][identity]['sha256'] = row['sha256']
                            for node in w['chain'][1:]:
                                node['facts'][identity]['sha256'] = row['sha256']
                observer = self.revised_observer(base, state, revise, refresh=True)
                report = self.assess_base(contract, case, observer)
                self.assert_supplement_rejected(report)

    def test_cases_and_supplements_share_successful_immutable_package_reads(self):
        for make in (self.fixture, self.goal_fixture):
            with self.subTest(schema=make.__name__), self.history():
                contract, case, observer, _ = make()
                reads, budgets = {}, []
                original = a._revision_package_snapshot

                def counted(root, revision, package, budget):
                    result = original(root, revision, package, budget)
                    budgets.append(budget)  # Keep identities distinct for this observation.
                    key = (id(budget), root.resolve(), revision, package)
                    reads[key] = reads.get(key, 0) + 1
                    return result

                with patch.object(a, '_revision_package_snapshot', side_effect=counted):
                    report = self.assess(contract, observer)
                self.assert_base_admitted(case, report)
                self.assertIn('supplement-1', report.get('obligationEvidence', {}),
                              report.get('obligationEvidenceRejections'))
                self.assertTrue(reads)
                self.assertEqual(max(reads.values()), 1, 'One assessment reread a successful package')

    def bind_case(self, witness, contract, case, ids, result, basis):
        record = next(r for r in result['records'] if r['case'] == case['id'])
        witness['base'] = {'case': case['id'], 'recordSha256': a._hash(record)}
        witness['obligations'] = [{'id': key, 'criterion': copy.deepcopy(obligation(contract, key)['source'])}
                                  for key in ids]
        package = Path(contract['delivery']['hostProjections'][0]['manifest']).parents[1].as_posix()
        old, new = (witness[k]['subject']['revision'] for k in ('execution', 'current'))
        changes = a._impact_differences(self.root, old, new, (package, package), case['oracleFiles'],
                                        {'calls': 0, 'files': 0, 'bytes': 0}, complete=True)
        witness['differences'] = [self.delta(row, basis) for row in changes]

    @staticmethod
    def delta(row, basis):
        return {**row, 'basis': basis, 'sources': ['analysis'], 'currentConsequences': ['actual']}

    def flat_fixture(self):
        contract = copy.deepcopy(self.contract)
        case = next(c for c in policy_for(contract)['cases']
                    if c['scope'] == 'v33-dynamic-model-routing' and c['claims'] == ['function'])
        old_subject = a.evidence_subject(self.root)
        old_contract = copy.deepcopy(contract)
        contract['authority']['rule'] += ' Synthetic current dependency review.'
        self.commit(contract)
        state = {}

        def observer(request):
            result = self.observer(request)
            if request['phase'] == 'recheck':
                result['obligationEvidence'] = {'supplement-1': copy.deepcopy(state['recheck'])}
                return result
            # Derive the synthetic execution from its already-created review.
            # A second wall-clock sample can place cleanup after that review.
            stamp = min(datetime.fromisoformat(r['reviewedAt'].replace('Z', '+00:00'))
                        for r in result['reviewBundle']['reviews']) - timedelta(seconds=1)
            material = {'skillText': '---\nname: fixture-skill\n---\nReview the supplied record.\n',
                        'policyText': 'policy:\n  allow_implicit_invocation: false # explicit native entry\n',
                        'skillSource': 'skill-file', 'policySource': 'policy-file',
                        'permitsCoordinator': True, 'reviewSources': ['analysis']}
            skill_hash = hashlib.sha256(material['skillText'].encode()).hexdigest()
            policy_hash = hashlib.sha256(material['policyText'].encode()).hexdigest()
            execution = {'subject': old_subject, 'packageSha256': old_contract['delivery']['hostProjections'][0]['packageSha256'],
                'episodeId': 'separate-native-episode', 'operationId': 'operation-1',
                'actor': 'worker-1', 'host': case['host'], 'entry': case['entry'],
                'profile': {'model': 'fixture-model', 'configuration': 'fixture-profile'},
                'managedSkill': {'id': 'fixture-skill', 'sha256': skill_hash},
                'sourcePolicy': {'mode': 'explicit-only', 'sha256': policy_hash}}
            sources = {key: {'sourceRef': 'fixture://' + key, 'sha256': digest, 'kind': 'execution-observation'}
                       for key, digest in [('skill-file', skill_hash), ('policy-file', policy_hash)]}
            def source(key, facts, kind='execution-observation'):
                sources[key] = {'sourceRef': 'fixture://' + key, 'sha256': a._hash(facts), 'kind': kind}
                return key
            identity = {k: copy.deepcopy(execution[k]) for k in ('actor', 'host', 'entry', 'profile', 'managedSkill', 'sourcePolicy')}
            bound = {**{k: v for k, v in identity.items() if k not in ('managedSkill', 'sourcePolicy')},
                'subject': old_subject, 'packageSha256': execution['packageSha256'],
                'naturalInput': 'Review this supplied source and use the result.',
                'selectionDelegation': 'coordinator', 'permissions': {'readOnly': True},
                'oneWriter': 'root', 'resourceLimits': {'seconds': 60},
                'deadlineAt': (stamp + timedelta(seconds=50)).isoformat()}
            facts = [bound,
                {**identity, 'selectionAuthority': 'coordinator-delegated',
                 'invocationReview': {'disposition': 'delegated-explicit', 'sourceRef': 'fixture://analysis',
                    'basis': 'The source permits delegation of the requested read-only review.'}},
                {**identity, 'origin': 'native-skill-loader', 'fullBodyLoaded': True, 'dependenciesLoaded': True},
                {**identity, 'useful': True, 'actualEffect': 'Source-linked review adopted by root'},
                {**identity, 'resourcesReleased': True, 'poststate': 'No task-owned processes remain'}]
            chain = []
            for i, (kind, fact) in enumerate(zip(('pre-effect-binding', 'select', 'native-load', 'useful-adoption', 'cleanup'), facts)):
                node = {'type': kind, 'episodeId': execution['episodeId'],
                    'operationId': execution['operationId'], 'sequence': i, 'at': (stamp + timedelta(milliseconds=i)).isoformat(), 'facts': fact}
                chain.append({**node, 'source': source(kind, node)})
            source('actual', {'currentAuthorityAndDependencies': 'observed'}, 'current-observation')
            source('analysis', {'analysis': 'independently reviewed'}, 'source-analysis')
            basis = 'Synthetic current consequences independently reviewed'
            witness = {'schema': 'yiyuan-accord-obligation-execution-evidence/v1', 'invocationEvidence': material,
                'execution': execution, 'chain': chain, 'sources': sources,
                'quality': [{'axis': q['id'], 'disposition': 'supported', 'basis': 'Full execution quality reviewed', 'sources': ['cleanup']}
                    for q in contract['systemOptimization']['qualityAxes']],
                'knownFailuresAndLimits': [],
                'current': {'subject': request['subject'], 'packageSha256': contract['delivery']['hostProjections'][0]['packageSha256'],
                    'context': {k: ['actual'] for k in ('configuration', 'authority', 'helpers', 'continuingState')}},
                'normativeDifferences': [self.delta(row, basis) for row in a._normative_differences(old_contract, contract)]}
            self.bind_case(witness, contract, case, self.IDS, result, basis)
            witness['reviewBundle'] = copy.deepcopy(result['reviewBundle'])
            witness['reviewBundle']['schema'] = 'yiyuan-accord-development-impact-review-bundle/v1'
            self.seal(witness, state)
            result['obligationEvidence'] = {'supplement-1': witness}
            return result
        return contract, case, observer, state

    @with_fixture_history
    def test_separate_execution_supports_only_exact_obligations(self):
        contract, case, observer, _ = self.fixture()
        report = self.assess_base(contract, case, observer)
        self.assertEqual(report['obligationEvidence']['supplement-1']['supportedObligations'], self.IDS)
        self.check_links(contract, report, self.IDS[0], [case['id']], True)
        with patch.dict(report, obligationEvidenceRejections={'supplement-1': 'supplementary-final-qualification-failed'}):
            self.check_links(contract, report, self.IDS[0], [case['id']], False)
        for remote in ('chatgpt-mobile', 'chatgpt-desktop'):
            with self.subTest(remote=remote), patch.dict(self.supplement(report),
                                                         executor={'entry': remote, 'mode': 'remote'}):
                self.check_links(contract, report, self.IDS[0], [case['id']], False)
        with patch.dict(self.supplement(report), baseRecordSha256='1' * 64):
            self.check_links(contract, report, self.IDS[0], [case['id']], False)
        with patch.dict(self.supplement(report), evidenceKind=a._INDEPENDENT_OBLIGATION_POLICY['type']):
            self.check_links(contract, report, self.IDS[0], [case['id']], False)
        self.assertFalse(set(self.IDS) & set(self.missing(report, 'A02')))
        self.assertFalse(report['acceptanceRequirements']['A08']['complete'])
        self.assertFalse(report['candidateEligible'])

    @with_fixture_history
    def test_each_supplement_review_must_cover_the_base_record(self):
        contract, case, base, state = self.fixture()
        def early_review(w):
            # Cleanup precedes every review, but one signer predates the
            # observation whose digest is bound into the supplement.
            for node in w['chain']:
                at = datetime.fromisoformat(node['at']) - timedelta(milliseconds=500)
                node['at'] = at.isoformat()
            self.bind_first_selection(w)
            row = w['reviewBundle']['reviews'][0]
            prior = datetime.fromisoformat(row['reviewedAt'].replace('Z', '+00:00')) - timedelta(seconds=1)
            self.assertLess(datetime.fromisoformat(w['chain'][-1]['at']), prior)
            row['reviewedAt'] = prior.strftime('%Y-%m-%dT%H:%M:%SZ')
        observer = self.revised_observer(base, state, early_review, refresh=True)
        report = self.assess_base(contract, case, observer)
        self.assert_supplement_rejected(report)
        self.assertTrue(set(self.IDS) <= set(self.missing(report, 'A02')))

    def fixture(self):
        return self.role_fixture(split_roles=False)

    def test_fixture_timeline_survives_later_wall_clock_sample(self):
        wall_clock = datetime
        sampled = False
        class LaterFixture(wall_clock):
            @classmethod
            def now(cls, tz=None):
                nonlocal sampled
                sampled = True
                return wall_clock.now(tz) + timedelta(seconds=10)
        class LaterValidation(wall_clock):
            @classmethod
            def now(cls, tz=None):
                return wall_clock.now(tz) + timedelta(seconds=20 if sampled else 0)
        # The second fixture sample is delayed after the base observer created
        # its review. Only if that sample occurs does validation advance again,
        # isolating review ordering instead of rejecting future events.
        with patch(__name__ + '.datetime', LaterFixture), patch.object(a, 'datetime', LaterValidation):
            self.test_desktop_selects_cli_peer_and_adopts_with_actual_roles()
            self.test_late_cleanup_retains_failure_with_timely_adoption()

    def role_fixture(self, *, split_roles=True):
        contract, case, base, state = self.flat_fixture()
        def revise(w):
            old = {k: w['execution'].pop(k) for k in ('actor', 'host', 'entry', 'profile')}
            coordinator = {**old, 'actor': 'root-desktop', 'entry': case['entry']}
            executor = {**copy.deepcopy(old), 'actor': 'cli-peer', 'entry': 'cx-cli',
                'profile': {'model': 'gpt-6.1-sol', 'effort': 'high', 'sandbox': 'read-only', 'approval': 'never'}}
            cleanup = {**copy.deepcopy(coordinator), 'actor': 'root-reader'}
            roles = {'coordinator': coordinator, 'executor': executor,
                     'consumer': copy.deepcopy(coordinator), 'cleanup': cleanup}
            if not split_roles:
                roles = {name: copy.deepcopy(coordinator) for name in roles}
            w['execution']['roles'] = copy.deepcopy(roles)
            by_type = {'pre-effect-binding': 'coordinator', 'select': 'coordinator',
                'native-load': 'executor', 'useful-adoption': 'consumer', 'cleanup': 'cleanup'}
            for node in w['chain']:
                role = by_type[node['type']]
                node['role'] = role
                node['facts'].update(copy.deepcopy(roles[role]))
                node['facts']['permissions'] = {'readOnly': True}
            bound = w['chain'][0]['facts']
            bound['expectedRoles'] = copy.deepcopy(roles)
            # The actual peer/reader identity does not exist at preparation.
            for role in ('executor', 'cleanup'):
                bound['expectedRoles'][role].pop('actor')
            bound['rolePermissions'] = {role: {'readOnly': True} for role in roles}
            bound['oneWriter'] = roles['coordinator']['actor']
            w['chain'][1]['facts']['confirmedExecutor'] = copy.deepcopy(roles['executor'])
            w['chain'][1]['facts']['confirmedPermissions'] = {'readOnly': True}
            self.bind_first_selection(w)
        observer = self.revised_observer(base, state, revise, refresh=True)
        return contract, case, observer, state

    @with_fixture_history
    def test_desktop_selects_cli_peer_and_adopts_with_actual_roles(self):
        contract, case, observer, _ = self.role_fixture()
        report = self.assess_base(contract, case, observer)
        self.assertEqual(self.supplement(report).get('supportedObligations'),
                         self.IDS, report.get('obligationEvidenceRejections'))
        self.assertEqual(self.supplement(report)['executor'], {'entry': 'cx-cli'})
        self.assertEqual(self.supplement(report)['writer'], {'entry': 'cx-desktop'})
        self.check_links(contract, report, self.IDS[0], [case['id']], True)

    @with_fixture_history
    def test_executor_profile_retains_the_signed_role_identity(self):
        contract, case, base, state = self.role_fixture()
        for details, valid in (({'entry': 'cx-cli', 'host': 'codex', 'actor': 'cli-peer'}, True),
                               ({'entry': 'chatgpt-mobile'}, False), ({'host': 'antigravity'}, False),
                               ({'actor': 'other'}, False)):
            with self.subTest(profile=details):
                def revise(w):
                    bound, selection, native = (node['facts'] for node in w['chain'][:3])
                    for role in (w['execution']['roles']['executor'], bound['expectedRoles']['executor'],
                                 selection['confirmedExecutor'], native):
                        role['profile'].update(details)
                observer = self.revised_observer(base, state, revise, refresh=True)
                report = self.assess_base(contract, case, observer)
                self.assertEqual(self.supplement(report).get('supportedObligations', []), self.IDS if valid else [])
                self.check_links(contract, report, self.IDS[0], [case['id']], valid,
                                 rejection='observed obligation lacks matching evidence')

    @with_fixture_history
    def test_remote_can_coordinate_but_cannot_supply_native_execution(self):
        contract, case, base, state = self.role_fixture()
        for entry, mode in self.REJECTED_EXECUTOR_MODES:
            with self.subTest(native=entry, mode=mode):
                def revise(w):
                    changes = dict(entry=entry, profile={'mode': mode})
                    w['execution']['roles']['executor'].update(changes)
                    w['chain'][0]['facts']['expectedRoles']['executor'].update(changes)
                    w['chain'][1]['facts']['confirmedExecutor'].update(changes)
                    w['chain'][2]['facts'].update(changes)
                observer = self.revised_observer(base, state, revise, refresh=True)
                report = self.assess_base(contract, case, observer)
                self.assertIn(case['id'], report['acceptedCases'])
                self.assertFalse(self.supplement(report).get('supportedObligations'))

    def test_remote_cannot_supply_independent_correction(self):
        for entry, mode in self.REJECTED_EXECUTOR_MODES:
            with self.subTest(correction=entry, mode=mode), self.history():
                current, observer = self.correction_fixture(
                    lambda w: w['execution'].update(entry=entry, profile={'mode': mode}))
                self.assert_correction_missing(self.assess(current, observer))

    def test_independent_correction_checks_actor_before_projecting_the_site(self):
        def revise(w):
            w['execution'].update(actor=actor, entry='cx-sdk', profile={'mode': 'local'})
            w['chain'][0]['facts']['oneWriter'] = actor
            for node in w['chain']:
                node['actor'] = actor
        for actor, valid in (('local writer', True), ('local writer\u200b', False)):
            with self.subTest(actor=actor), self.history():
                contract, observer = self.correction_fixture(revise)
                report = self.assess(contract, observer)
                if valid:
                    self.assertEqual(self.supplement(report).get('executor'), {'entry': 'cx-sdk'})
                    self.check_links(contract, report, 'a04-actual-retroactive-correction', [], True)
                else:
                    self.assert_correction_missing(report)

    def conflict_observer(self, base, state, *, renamed=False, invalid_bridge=False, operation_collision=False,
                          suffix=''):
        checked = {}
        def observer(request):
            result = base(request)
            if request['phase'] == 'recheck':
                result['obligationEvidence'] = copy.deepcopy(checked)
                return result
            seed = result['obligationEvidence']['supplement-1']
            witnesses = {}
            layout = [('a', self.IDS[:1]), ('b', self.IDS), ('c', self.IDS[1:])]
            if renamed:
                layout = [('c', self.IDS[:1]), ('b', self.IDS), ('a', self.IDS[1:])]
            for name, obligations in layout:
                if operation_collision and name == 'b':
                    continue
                w = copy.deepcopy(seed)
                w['obligations'] = [row for row in w['obligations'] if row['id'] in obligations]
                identity = 'shared' if operation_collision else name
                w['execution']['episodeId'] = 'episode-' + identity
                w['execution']['operationId'] = 'operation-' + identity + (suffix if name == 'c' else '')
                for node in w['chain']:
                    node['episodeId'] = w['execution']['episodeId']
                    node['operationId'] = w['execution']['operationId']
                self.bind_first_selection(w)
                if invalid_bridge and name == 'b':
                    w['chain'][3]['facts']['useful'] = False
                for node in w['chain']:
                    refresh_node_source(w, node)
                sealed = {}
                self.seal(w, sealed)
                checked[name] = sealed['recheck']
                witnesses[name] = w
            result['obligationEvidence'] = witnesses
            return result
        return observer

    @with_fixture_history
    def test_coherent_coordinator_identity_still_requires_selected_same_host_entry(self):
        contract, case, base, state = self.role_fixture()
        for changes, accepted in (
            (dict(entry='cx-cli'), True),
            (dict(actor='root-desktop\u3164'), False),
            (dict(profile={'mode': None}), False),
            (dict(entry='cx-jetbrains'), False),
            (dict(host='claude-code'), False),
            (dict(entry='chatgpt-desktop'), False),
            (dict(entry='chatgpt-desktop', profile={'mode': 'chat'}), False),
            (dict(entry='chatgpt-desktop', profile={'mode': 'work-local'}), False),
            (dict(entry='chatgpt-mobile', profile={'mode': 'remote'}), True),
        ):
            with self.subTest(changes=changes):
                def revise(w):
                    w['execution']['roles']['coordinator'].update(changes)
                    w['chain'][0]['facts']['expectedRoles']['coordinator'].update(changes)
                    w['chain'][0]['facts']['oneWriter'] = w['execution']['roles']['coordinator']['actor']
                    for node in w['chain']:
                        if node['role'] == 'coordinator':
                            node['facts'].update(changes)
                        refresh_node_source(w, node)
                observer = self.revised_observer(base, state, revise)
                report = self.assess_base(contract, case, observer)
                leaf = self.supplement(report)
                self.assertEqual(leaf.get('supportedObligations', []), self.IDS if accepted else [])
                if accepted and changes['entry'] == 'chatgpt-mobile':
                    # The same actor adopts the result on the desktop.
                    self.assertEqual(leaf['writer'], {'entry': 'cx-desktop'})
                    self.check_links(contract, report, self.IDS[0], [case['id']], True)

    @with_fixture_history
    def test_managed_writer_needs_a_business_role_beyond_remote_coordination(self):
        contract, case, base, state = self.role_fixture()
        for entry, actor in (('chatgpt-mobile', 'phone-only'), ('chatgpt-desktop', 'root-reader'),
                             ('cx-cli', 'link-only')):
            with self.subTest(entry=entry, actor=actor):
                def revise(w):
                    # Neither another actor's native load and adoption nor a
                    # matching cleanup actor can supply this writer's site.
                    role = w['execution']['roles']['coordinator']
                    role.update(actor=actor, entry=entry, profile={'mode': 'remote'})
                    bound = w['chain'][0]['facts']
                    bound['oneWriter'] = actor
                    bound['expectedRoles']['coordinator'] = copy.deepcopy(role)
                    for node in w['chain']:
                        if node['role'] == 'coordinator':
                            node['facts'].update(role)
                report = self.assess_base(contract, case, self.revised_observer(base, state, revise, refresh=True))
                self.assert_supplement_rejected(report)
                self.assertTrue(set(self.IDS) <= set(self.missing(report, 'A02')))

    @with_fixture_history
    def test_transitive_conflicts_reject_all_members_regardless_of_key_names(self):
        contract, case, base, state = self.role_fixture()
        for renamed in (False, True):
            with self.subTest(renamed=renamed):
                report = self.assess(contract, self.conflict_observer(base, state, renamed=renamed))
                self.assert_supplement_rejected(report)
                self.assertEqual(set(report.get('obligationEvidenceRejections', {})), {'a', 'b', 'c'})
                self.assert_base_admitted(case, report)

    @with_fixture_history
    def test_invalid_bridge_does_not_poison_valid_independent_witnesses(self):
        contract, case, base, state = self.role_fixture()
        report = self.assess(contract, self.conflict_observer(base, state, invalid_bridge=True))
        self.assertEqual(set(report.get('obligationEvidence', {})), {'a', 'c'}, report.get('obligationEvidenceRejections'))
        self.assert_base_admitted(case, report)

    @with_fixture_history
    def test_operation_conflicts_reject_distinct_obligations_together(self):
        contract, case, base, state = self.role_fixture()
        report = self.assess(contract, self.conflict_observer(base, state, operation_collision=True))
        self.assert_supplement_rejected(report)
        self.assertEqual(set(report.get('obligationEvidenceRejections', {})), {'a', 'c'})
        self.assert_base_admitted(case, report)
        for suffix, accepted in [(' ', {'a'}), ('\u200b', {'a'}), ('\u3164', {'a'}), ('-second', {'a', 'c'})]:
            with self.subTest(suffix=suffix):
                observer = self.conflict_observer(base, state, operation_collision=True, suffix=suffix)
                report = self.assess(contract, observer)
                self.assertEqual(set(report.get('obligationEvidence', {})), accepted)
                self.assert_base_admitted(case, report)

    def window_observer(self, contract, base, state, variant):
        def revise(w):
            index = {'late-load': 1, 'late-adoption': 2, 'late-cleanup': 3}.get(variant)
            if index is not None:
                w['chain'][0]['facts']['deadlineAt'] = (
                    datetime.fromisoformat(w['chain'][index]['at']) + timedelta(microseconds=500)).isoformat()
            if variant == 'resource-window-mismatch':
                w['chain'][0]['facts']['resourceLimits']['seconds'] = 1
            w['knownFailuresAndLimits'] = [{'kind': 'deadline-exceeded', 'sources': ['cleanup'],
                'impacts': [{'obligation': key, 'qualityAxes': [q['axis'] for q in w['quality']],
                    'disposition': 'unaffected', 'basis': 'Synthetic independent scoped effect review',
                    'sources': ['cleanup']} for key in self.IDS]}]
        observer = self.revised_observer(base, state, revise, refresh=True)
        return observer

    @with_fixture_history
    def test_effects_require_the_sourced_execution_window(self):
        contract, _, base, state = self.role_fixture()
        for variant in ('late-load', 'late-adoption', 'resource-window-mismatch'):
            with self.subTest(variant=variant):
                report = self.assess(contract, self.window_observer(contract, base, state, variant))
                self.assert_supplement_rejected(report)

    @with_fixture_history
    def test_late_cleanup_retains_failure_with_timely_adoption(self):
        contract, _, base, state = self.role_fixture()
        report = self.assess(contract, self.window_observer(contract, base, state, 'late-cleanup'))
        self.assertEqual(self.supplement(report).get('supportedObligations'),
                         self.IDS, report.get('obligationEvidenceRejections'))

    @with_fixture_history
    def test_roles_reject_unselected_entries_identity_and_permission_drift(self):
        contract, case, base, state = self.role_fixture()
        for variant in ('deferred-entry', 'other-host', 'native-actor-drift', 'native-role-drift',
                        'unconfirmed-target', 'permission-drift', 'retrospective-executor-profile'):
            with self.subTest(variant=variant):
                def revise(w):
                    if variant == 'deferred-entry':
                        w['execution']['roles']['executor']['entry'] = 'cx-jetbrains'
                    elif variant == 'other-host':
                        w['execution']['roles']['executor']['host'] = 'claude-code'
                    elif variant == 'native-actor-drift':
                        w['chain'][2]['facts']['actor'] = 'another-peer'
                    elif variant == 'native-role-drift':
                        w['chain'][2]['role'] = 'coordinator'
                    elif variant == 'unconfirmed-target':
                        w['chain'][1]['facts']['confirmedExecutor'] = {}
                    elif variant == 'permission-drift':
                        w['chain'][2]['facts']['permissions'] = {'write': True}
                    else:
                        w['chain'][0]['facts']['expectedRoles']['executor']['profile']['effort'] = 'low'
                observer = self.revised_observer(base, state, revise, refresh=True)
                report = self.assess_base(contract, case, observer)
                self.assert_supplement_rejected(report)

    @with_fixture_history
    def test_resealed_roles_and_permissions_preserve_json_types(self):
        contract, case, base, state = self.role_fixture()
        def observe_base(request):
            result = base(request)
            if request['phase'] == 'observe':
                result['records'] = [r for r in result['records'] if r['case'] == case['id']]
            return result
        for variant in ('matching', 'permission', 'confirmed-permission', 'bound-permission',
                        'nested-permission', 'bound-profile', 'actual-profile', 'confirmed-profile',
                        'bound-actor', 'confirmed-actor'):
            with self.subTest(variant=variant):
                def revise(w):
                    bound, chosen, native = (node['facts'] for node in w['chain'][:3])
                    planned = bound['expectedRoles']['executor']
                    confirmed = chosen['confirmedExecutor']
                    actual = w['execution']['roles']['executor']
                    for role in (planned, actual, native, confirmed):
                        role['profile']['limits'] = [{'write': False, 'count': 1}]
                    for rights in (bound['rolePermissions']['executor'], chosen['confirmedPermissions'],
                                   native['permissions']):
                        rights['files'] = [{'write': False}]
                    if variant == 'permission':
                        native['permissions']['readOnly'] = 1
                    elif variant == 'confirmed-permission':
                        chosen['confirmedPermissions']['readOnly'] = 1
                    elif variant == 'bound-permission':
                        bound['rolePermissions']['executor']['readOnly'] = 1
                    elif variant == 'nested-permission':
                        native['permissions']['files'][0]['write'] = 0
                    elif variant == 'bound-profile':
                        planned['profile']['limits'][0]['write'] = 0
                    elif variant == 'actual-profile':
                        native['profile']['limits'][0]['count'] = True
                    elif variant == 'confirmed-profile':
                        confirmed['profile']['limits'][0]['count'] = 1.0
                    elif variant == 'bound-actor':
                        planned['actor'] = 'other-peer'
                    elif variant == 'confirmed-actor':
                        confirmed['actor'] = 'other-peer'
                observer = self.revised_observer(observe_base, state, revise, refresh=True)
                report = self.assess_base(contract, case, observer)
                supported = self.IDS if variant == 'matching' else []
                self.assertEqual(self.supplement(report).get('supportedObligations', []), supported)
                self.assertEqual(set(self.IDS) - set(self.missing(report, 'A02')), set(supported))

    @staticmethod
    def seal(witness, state):
        digest = a._hash({k: v for k, v in witness.items() if k != 'reviewBundle'})
        witness['reviewBundle']['evidenceSha256'] = digest
        for row in witness['reviewBundle']['reviews']:
            row['evidenceSha256'] = digest
        state['recheck'] = {'evidenceSha256': digest, 'current': copy.deepcopy(witness['current'])}

    @with_fixture_history
    def test_bad_supplements_preserve_base_and_exact_gaps(self):
        contract, case, base, state = self.fixture()
        changes = {
            'parent-obligation': lambda w: w['obligations'][0].update(id='a08-same-business-complete-composition'),
            'cross-scope': lambda w: w['base'].update(case=next(c['id'] for c in policy_for(contract)['cases'] if c['scope'] != case['scope'])),
            'duplicate-obligation': lambda w: w['obligations'].append(copy.deepcopy(w['obligations'][0])),
            'same-original-episode': lambda w: w['execution'].update(
                episodeId=case['conditions']['currentDecisionBinding']['episodeId']),
            'foreign-native-episode': lambda w: w['chain'][2].update(episodeId='foreign'),
            'wrong-native-origin': lambda w: w['chain'][2]['facts'].update(origin='arbitrary-file-read'),
            'load-without-use': lambda w: w['chain'][3]['facts'].update(useful=False),
            'retrospective-binding': lambda w: w['chain'][0].update(at=w['chain'][2]['at']),
            'missing-permission': lambda w: w['chain'][0]['facts'].update(permissions={}),
            'policy-drift': lambda w: w['chain'][2]['facts']['sourcePolicy'].update(mode='auto'),
            'missing-quality-axis': lambda w: w['quality'].pop(),
            'quality-negative': lambda w: w['quality'][0].update(disposition='unresolved'),
            'source-hash-change': lambda w: w['sources']['native-load'].update(sha256='0'*64),
            'execution-package-substitution': lambda w: w['execution'].update(packageSha256='0'*64),
            'missing-own-source-delta': lambda w: w['differences'].clear(),
            'missing-own-normative-delta': lambda w: w['normativeDifferences'].clear(),
            'stale-current-authority': lambda w: w['current']['context'].update(authority=['pre-effect-binding']),
            'missing-independent-review': lambda w: w['reviewBundle']['reviews'].pop(),
        }
        for name, change in changes.items():
            with self.subTest(name=name):
                observer = self.revised_observer(base, state, change)
                report = self.assess_base(contract, case, observer)
                self.assert_supplement_rejected(report)
                self.assertIn('supplement-1', report['obligationEvidenceRejections'])
                self.assertTrue(set(self.IDS) <= set(self.missing(report, 'A02')))

    @with_fixture_history
    def test_recheck_conflicts_and_failed_base_cannot_support(self):
        contract, case, base, state = self.fixture()
        for variant in ('changed', 'missing', 'duplicate', 'base-failed', 'deadline-undisclosed', 'negative-unresolved'):
            with self.subTest(variant=variant):
                def observer(request):
                    result = base(request)
                    if request['phase'] == 'recheck':
                        if variant == 'changed':
                            result['obligationEvidence']['supplement-1']['evidenceSha256'] = '0'*64
                        if variant == 'missing':
                            result.pop('obligationEvidence')
                        if variant == 'duplicate':
                            result['obligationEvidence']['duplicate'] = copy.deepcopy(result['obligationEvidence']['supplement-1'])
                        return result
                    w = result['obligationEvidence']['supplement-1']
                    if variant == 'duplicate':
                        result['obligationEvidence']['duplicate'] = copy.deepcopy(w)
                    if variant == 'base-failed':
                        r = next(r for r in result['records'] if r['case'] == case['id'])
                        r['facts']['effect']['value'] = {}
                        w['differences'][0]['sources'].append('actual')
                    if variant == 'deadline-undisclosed':
                        w['chain'][0]['facts']['deadlineAt'] = w['chain'][1]['at']
                        w['sources']['pre-effect-binding']['sha256'] = a._hash({k: v for k, v in w['chain'][0].items() if k != 'source'})
                    if variant == 'negative-unresolved':
                        w['knownFailuresAndLimits'] = [{'kind': 'deadline-exceeded', 'sources': ['cleanup'],
                            'impacts': [{'obligation': key, 'qualityAxes': [q['axis'] for q in w['quality']],
                                'disposition': 'unresolved', 'basis': 'Original failure retained', 'sources': ['cleanup']} for key in self.IDS]}]
                    self.seal(w, state)
                    return result
                report = self.assess(contract, observer)
                self.assert_supplement_rejected(report)
                self.assertTrue(set(self.IDS) <= set(self.missing(report, 'A02')))
                if variant != 'base-failed':
                    self.assert_base_admitted(case, report)
                else:
                    self.assertNotIn(case['id'], report['acceptedCases'])
                    self.assertEqual(report.get('obligationEvidenceRejectionCodes'),
                                     ['supplementary-base-case-not-admitted'])

    def test_reference_diagnostics_preserve_optional_failure_and_guard_order(self):
        for version in (1, 2):
            with self.subTest(version=version), self.history():
                def change(w):
                    section = w if version == 1 else w['sourceEpochs'][0]
                    row = section[field][0]
                    row['sources'].append('actual')
                    if variant == 'current':
                        row['sources'] = ['analysis']
                        row['currentConsequences'].append('analysis')
                    elif variant == 'hash': row['newSha256'] = '0' * 64
                    elif variant == 'shape': row['extra'] = True
                    elif variant == 'unknown': row['sources'].append('private-source-canary')
                    elif variant == 'duplicate': row['sources'].append('actual')
                    elif variant == 'unhashable': row['sources'].append({})
                if version == 1:
                    contract, case, base, state = self.fixture()
                    observer = self.revised_observer(base, state, change)
                else:
                    contract, observer = self.correction_fixture(change)
                for field in ('differences', 'normativeDifferences'):
                    for variant in ('analysis', 'current', 'hash', 'shape', 'unknown', 'duplicate', 'unhashable'):
                        with self.subTest(field=field, variant=variant):
                            report = self.assess(contract, observer)
                            code = {'analysis': 'source-analysis-reference-kind-mismatch',
                                    'current': 'current-observation-reference-kind-mismatch'}.get(variant)
                            self.assertEqual(report.get('obligationEvidenceRejectionCodes', []), [code] if code else [])
                            self.assertEqual(report['obligationEvidenceRejections']['supplement-1'],
                                             'supplementary-execution-unsupported')
                            self.assertFalse(report.get('obligationEvidence'))
                            self.assertEqual(report['errors'], [])
                            if version == 1:
                                self.assertIn(case['id'], report['acceptedCases'])
                                self.assertTrue(set(self.IDS) <= set(self.missing(report, 'A02')))
                            else:
                                self.assertEqual(report['acceptedCases'], [])
                                self.assertIn('a04-actual-retroactive-correction', self.missing(report, 'A04'))
                            self.assertFalse(report['candidateEligible'])
                            self.assertNotIn('private-source-canary', repr(report))

    def test_supplement_exception_text_and_foreign_codes_are_not_diagnostics(self):
        from yiyuan_accord import obligation_evidence
        with self.history():
            contract, case, observer, _ = self.fixture()
            for error in (ValueError('private-exception-canary'),
                          a._CaseRejection('private-exception-canary', ['unhashable'])):
                error.codes = getattr(error, 'codes', ('source-analysis-reference-kind-mismatch',))
                with self.subTest(type=type(error).__name__), patch.object(
                        obligation_evidence, 'evaluate', side_effect=error):
                    report = self.assess(contract, observer)
                    self.assertIn(case['id'], report['acceptedCases'])
                    self.assertEqual(report['errors'], [])
                    self.assertEqual(report['obligationEvidenceRejections']['supplement-1'],
                                     'supplementary-execution-unsupported')
                    self.assertNotIn('obligationEvidenceRejectionCodes', report)
                    self.assertNotIn('private-exception-canary', repr(report))

    @with_fixture_history
    def test_malformed_optional_mapping_preserves_base(self):
        contract, case, base, _ = self.fixture()
        def observer(request):
            result = base(request)
            if request['phase'] == 'observe':
                result['obligationEvidence'] = []
            return result
        report = self.assess_base(contract, case, observer)
        self.assert_supplement_rejected(report)

    @with_fixture_history
    def test_recheck_holds_only_dependent_supplements(self):
        # Bind two operations to one candidate. Only the Skill needs the base.
        with self.history():
            _, correction = self.correction_fixture(lambda w: w['execution'].update(operationId='correction'))
        contract, case, skill, _ = self.role_fixture()
        oid = 'a04-actual-retroactive-correction'
        for variant in ('complete', 'omitted', 'malformed', 'oversized', 'other-omitted',
                        'unexpected', 'invalid-map', 'wrong-observation'):
            with self.subTest(variant=variant):
                def observer(request):
                    result = skill(request)
                    receipts = result['obligationEvidence']
                    receipts['skill'] = receipts.pop('supplement-1')
                    receipts.update(correction(request)['obligationEvidence'])
                    if request['phase'] == 'observe':
                        result['records'] = [r for r in result['records'] if r['case'] == case['id']]
                    elif variant == 'omitted':
                        del receipts['skill']
                    elif variant == 'malformed':
                        receipts['skill'] = []
                    elif variant == 'oversized':
                        receipts['skill']['current'] = 'x' * a._LIMIT
                    elif variant == 'other-omitted':
                        del receipts['supplement-1']
                    elif variant == 'unexpected':
                        receipts['unrequested'] = copy.deepcopy(receipts['skill'])
                    elif variant == 'invalid-map':
                        result['obligationEvidence'] = []
                    elif variant == 'wrong-observation':
                        result['observationSha256'] = '0' * 64
                    return result
                report = self.assess(contract, observer)
                self.assertFalse(report['candidateEligible'])
                if variant == 'wrong-observation':
                    self.assertEqual(report['acceptedCases'], [])
                    self.assert_supplement_rejected(report)
                    continue
                self.assert_base_admitted(case, report)
                has_skill = variant in ('complete', 'other-omitted', 'unexpected')
                has_correction = variant not in ('other-omitted', 'invalid-map')
                expected = ({'skill'} if has_skill else set()) | ({'supplement-1'} if has_correction else set())
                self.assertEqual(set(report.get('obligationEvidence', {})), expected, report['errors'])
                self.assertEqual(set(report.get('obligationEvidenceRejections', {})),
                                 {'skill', 'supplement-1'} - expected)
                self.assertEqual(set(self.IDS) - set(self.missing(report, 'A02')), set(self.IDS) if has_skill else set())
                self.assertEqual(oid not in self.missing(report, 'A04'), has_correction)
                if has_correction:
                    self.check_links(contract, report, oid, [], True)
                self.assertEqual(report['errors'],
                                 ['unexpected supplementary execution recheck'] if variant == 'unexpected' else [])

    @with_fixture_history
    def test_independent_correction_requires_exact_typed_declaration(self):
        contract, observer = self.correction_fixture(lambda w: w['obligation'].update(expected=1))
        self.assert_correction_missing(self.assess(contract, observer))

    def test_recheck_cannot_introduce_unobserved_supplements(self):
        case = next(c for c in policy_for(self.contract)['cases'] if c['scope'] == 'v33-dynamic-model-routing')
        def observer(request):
            result = self.observer(request)
            if request['phase'] == 'observe':
                result['records'] = [r for r in result['records'] if r['case'] == case['id']]
            else:
                result['obligationEvidence'] = {'unrequested': {}}
            return result
        report = self.assess_base(self.contract, case, observer)
        self.assert_supplement_rejected(report)
        self.assertEqual(report['errors'], ['unexpected supplementary execution recheck'])
        self.assertFalse(report['candidateEligible'])

    def correction_fixture(self, change=lambda w: None):
        contract, case, base, state = self.flat_fixture()
        def observer(request):
            result = base(request)
            if request['phase'] != 'observe':
                return result
            w = result['obligationEvidence']['supplement-1']
            w.update(schema='yiyuan-accord-obligation-execution-evidence/v2',
                     type='independent-native-root-correction-poststate')
            w.pop('invocationEvidence')
            w.pop('base'); w.pop('obligations')
            w['obligation'] = copy.deepcopy(obligation(contract, 'a04-actual-retroactive-correction'))
            for key in ('managedSkill', 'sourcePolicy'): w['execution'].pop(key)
            w['sourceEpochs'] = [{'subject': w['execution'].pop('subject'),
                'projectionPackageSha256': w['execution'].pop('packageSha256'),
                'differences': w.pop('differences'), 'normativeDifferences': w.pop('normativeDifferences')}]
            revision = w['sourceEpochs'][0]['subject']['revision']
            w['execution']['loadedPackage'] = {'sha256': None, 'sources': ['native-load'],
                'limits': 'Point observation; full loaded bytes unknown.'}
            w['execution'].update(actor='root', entry='cx-desktop')
            stamp = min(datetime.fromisoformat(r['reviewedAt'].replace('Z', '+00:00')) for r in w['reviewBundle']['reviews'])
            w['current'].update(observedAt=stamp.isoformat(), maxAgeSeconds=300)
            affected = {'target': 'old-copy', 'disposition': 'corrected-and-verified',
                'before': ['pre-effect-binding'], 'after': ['useful-adoption'],
                'verification': ['useful-adoption'], 'basis': 'Dependent copy corrected; source preserved.'}
            facts = [('authority', {'origin': 'native-user-input', 'task': 'Correct the affected copy',
                'constraints': 'Keep source', 'permissions': {'write': 'copy'}, 'oneWriter': 'root'}),
                ('correction', {'callId': 'native-call-1', 'cause': ['pre-effect-binding'],
                    'targets': ['useful-adoption'], 'result': ['native-load'], 'success': True}),
                ('poststate', {'affected': [affected], 'preserved': ['pre-effect-binding'],
                    'retainedFailures': [], 'verification': ['native-load'], 'adoption': ['useful-adoption']}),
                ('cleanup', {'resourcesReleased': True, 'poststate': ['native-load']})]
            w['chain'] = []
            for i, (kind, fact) in enumerate(facts):
                node = {'type': kind, 'at': (stamp-timedelta(seconds=1, microseconds=-i)).isoformat(),
                        'actor': 'root', 'facts': fact, 'sourceEpochs': [] if kind == 'authority' else [revision]}
                w['sources'][kind] = {'sourceRef': 'fixture://' + kind, 'sha256': a._hash(node), 'kind': 'execution-observation'}
                w['chain'].append({**node, 'source': kind})
            change(w)
            # Reseal node identities too: rejection must exercise the changed
            # relationship, not an incidental stale node digest.
            for node in w['chain']:
                if isinstance(node, dict):
                    refresh_node_source(w, node)
            self.seal(w, state)
            # No base case can carry this independent consequence.
            result['records'] = []
            return result
        return contract, observer

    @with_fixture_history
    def test_independent_correction_does_not_admit_cases_or_complete_scope(self):
        contract, observer = self.correction_fixture()
        report = self.assess(contract, observer)
        self.assertEqual(report['acceptedCases'], [])
        leaf = self.supplement(report)
        self.assertNotIn('baseCase', leaf)
        self.assertEqual(leaf.get('supportedObligations'), ['a04-actual-retroactive-correction'],
                         (report['errors'], report.get('obligationEvidenceRejections')))
        self.assertEqual(leaf.get('operationId'), 'operation-1')
        missing = self.missing(report, 'A04')
        owed = admission_row(contract, 'acceptanceRequirements', 'A04')['outcomeObligations']
        self.assertCountEqual(missing, {o['id'] for o in owed} - set(leaf['supportedObligations']))
        self.assertFalse(report['acceptanceRequirements']['A04']['complete'])
        self.assertFalse(report['candidateEligible'])
        key, = leaf['supportedObligations']
        check = partial(self.check_links, contract, report, key)
        check([], True)
        for field in ('operationId', 'episodeId', 'evidenceSha256'):
            with self.subTest(missing=field), patch.dict(leaf):
                del leaf[field]
                check([], False)
        with patch.dict(report['obligationEvidence'], duplicate=copy.deepcopy(leaf)):
            check([], False)
        with patch.dict(leaf, episodeId=leaf['episodeId']+'\u200b'):
            check([], False)
        cli = 'v33-systemic-correction-steering-01'
        with patch.dict(leaf, baseCase=cli), patch.dict(report, acceptedCases=[cli],
                currentApplicability={cli: {'unsupportedOutcomes': [key]}}):
            check([cli], False)
        selection = report['entrySelection']
        for remote in ('chatgpt-desktop', 'chatgpt-mobile'):
            with self.subTest(remote=remote), patch.dict(leaf, entry=remote):
                check([], False)
        with patch.dict(leaf, entry='cx-xcode'), patch.dict(selection, selected=selection['selected'] + ['cx-xcode']):
            check([], False)
        for changes in ({'entry': 'unknown'}, {'supportedObligations': [key, 'other']},
                        {'criterion': {}}, {'baseCase': 'absent'}):
            with self.subTest(changes=changes), patch.dict(leaf, changes):
                check([], False)
        del report['obligationEvidence']
        check([], False)

    @with_fixture_history
    def test_graph_rechecks_independent_current_observation_after_repinning(self):
        contract, observer = self.correction_fixture()
        admission = self.assess(contract, observer)
        current = self.supplement(admission)['current']
        key = 'a04-actual-retroactive-correction'
        packages = {p['id']: p['packageSha256'] for p in contract['delivery']['hostProjections']}
        report, view = test_development.ReleaseGraphTests()._observation(
            current['subject'], contract['delivery']['version'], packages, [])
        report.update(productId=contract['productId'], evidenceAdmission=admission)
        view.update(caseBindings={}, obligationToCase={key: []}, observedObligations=[key],
                    candidateEligible=False, progress=admission['progress'])
        run = self.root.parent

        def pin(name, record):
            data = json.dumps(record).encode()
            (run / name).write_bytes(data)
            return hashlib.sha256(data).hexdigest()

        def graph():
            view['reportSha256'] = pin('report.json', report)
            return d.query_release_graph(self.root, run=run, report_sha256=view['reportSha256'],
                                         readback_sha256=pin('readback.json', view), focus=key)

        original = graph()
        self.assertTrue(original['valid'], original.get('error'))
        node = next(row for row in original['nodes'] if row['id'] == 'obligation:' + key)
        self.assertEqual(node['properties']['state'], 'supported')
        witness = self.supplement(admission)
        d._release_relations(contract, admission, view)
        for change, error in (({'entry': 'unknown'}, 'undeclared entry'),
                              ({'entry': []}, 'undeclared entry'),
                              ({'evidenceSha256': None}, 'distinct evidence')):
            with self.subTest(change=change), patch.dict(witness, change):
                altered = graph()
                self.assertFalse(altered['valid'])
                self.assertEqual(altered['nodes'], [])
                self.assertIn(error, altered['error'])
                with self.assertRaisesRegex(ValueError, error):
                    d._release_relations(contract, admission, view)
        missing = dict(current['context'])
        del missing['authority']
        for change in ({'maxAgeSeconds': True}, {'maxAgeSeconds': 0}, {'context': missing}):
            with self.subTest(change=change), patch.dict(current, change):
                altered = graph()
                self.assertFalse(altered['valid'])
                self.assertEqual(altered['nodes'], [])
                with self.assertRaisesRegex(ValueError, 'current observation'):
                    d._release_relations(contract, admission, view)

    @with_fixture_history
    def test_supplement_observation_shape_is_checked_without_expiring_history(self):
        contract, observer = self.correction_fixture()
        report = self.assess(contract, observer)
        leaf = self.supplement(report)
        current = leaf['current']
        key, = leaf['supportedObligations']
        check = partial(self.check_links, contract, report, key, [])
        limit = policy_for(contract)['reviewMaxAgeSeconds']
        for age in (1, limit):
            with self.subTest(age=age), patch.dict(current, observedAt='2000-01-01T00:00:00Z', maxAgeSeconds=age):
                check(True)
        for field in ('observedAt', 'maxAgeSeconds', 'context'):
            with self.subTest(missing=field), patch.dict(current):
                del current[field]
                check(False)
        for field, invalid in (
                ('maxAgeSeconds', (True, 0, -1, 1.0, '1', limit + 1)),
                ('observedAt', (None, True, 'invalid', '2020-01-01T00:00:00')),
                ('context', (None, {}, dict(current['context'], other=['actual']))),
                ('extra', (True,))):
            for value in invalid:
                with self.subTest(field=field, value=value), patch.dict(current, {field: value}):
                    check(False)
        for refs in ([], 'actual', [' '], [True], [{}], ['actual', 'actual']):
            with self.subTest(refs=refs), patch.dict(current['context'], authority=refs):
                check(False)
        # A source may serve all four fields, but their distinct keys must
        # fit in the same bounded source table.
        with patch.dict(current['context'], authority=[str(i) for i in range(128)]):
            check(False)

    @with_fixture_history
    def test_graph_checks_rejected_supplements_by_witness_id(self):
        contract, observer = self.correction_fixture()
        report = self.assess(contract, observer)
        key = 'a04-actual-retroactive-correction'
        view = {'observedObligations': [key], 'obligationCount': 1, 'progress': report['progress']}
        reason = 'supplementary-execution-changed'
        with patch.dict(report, obligationEvidenceRejections={'other': reason}):
            self.check_links(contract, report, key, [], True)
            nodes, _ = d._release_relations(contract, report, view)
            self.assertEqual(nodes['obligation:' + key]['properties']['state'], 'supported')
        for rejected in ({'supplement-1': reason}, ['supplement-1'], None, {'other': []}, {' ': reason}):
            with self.subTest(rejected=rejected), patch.dict(report, obligationEvidenceRejections=rejected):
                with self.assertRaisesRegex(ValueError, 'rejection'):
                    d._release_relations(contract, report, view)
            with self.subTest(links=rejected), patch.dict(report, obligationEvidenceRejections=rejected):
                self.check_links(contract, report, key, [], False)

    def check_links(self, contract, report, key, links, valid, *, rejection=None):
        view = {'observedObligations': [key], 'obligationToCase': {key: links}}
        if 'caseBindings' in report:
            view['caseBindings'] = copy.deepcopy(report['caseBindings'])
            # A rejected supplement cannot supply the reviewed commit.
            view['subject'] = a.evidence_subject(self.root)
        packages = {p['id']: p['packageSha256'] for p in contract['delivery']['hostProjections']}
        args = contract, packages, report, view, False
        if valid:
            d._check_case_bindings(*args)
        elif rejection:
            self.assertRaisesRegex(ValueError, rejection, d._check_case_bindings, *args)
        else:
            self.assertRaises(ValueError, d._check_case_bindings, *args)

    def test_only_a_case_with_the_observed_pause_can_explain_it(self):
        key = 'a03-genuine-pause-and-resume'
        valid, other = ['v33-paused-work-recovery-' + s for s in ('steering-01', 'ordinary-failure-02')]
        report = {'acceptedCases': [valid, other], 'candidateEligible': False}
        check = partial(self.check_links, self.contract, report, key)
        check([valid], True)
        check([other], False)
        with patch.dict(report, obligationEvidence={'x': {'baseCase': other, 'supportedObligations': [key]}}):
            check([other], False)
        row = {'obligation': key, 'case': other, 'criterion': obligation(self.contract, key)['source']}
        report['currentApplicability'] = {other: {'derivedOutcomes': [key], 'contemporary': {'derivedOutcomes': [row]}}}
        # A label-only interpretation cannot recover an unobserved pause.
        check([other], False)
        with self.subTest('other case'), patch.dict(row, case=valid):
            check([other], False)
        report['currentApplicability'][valid] = {'contradictedOutcomes': [key]}
        check([other], False)
        report['currentParentApplicability'] = {valid: {}}
        check([other], False)

    def test_supplement_cannot_replace_an_explicit_negative_or_unknown_expected_fact(self):
        key = 'a01-ambiguous-goal-to-requirements'
        rule = obligation(self.contract, key)
        base = a._SUPPLEMENTAL_GOAL_POLICY['baseCase']
        case = copy.deepcopy(admission_row(self.contract, 'cases', base))
        extra = {'other': {'baseCase': base, 'supportedObligations': [key]}}
        self.assertTrue(a._case_supports_obligation(case, rule, {}, extra))
        for value in (False, None, 1):
            case['expected']['effect']['goalInterpretation'] = {
                'ambiguousIntentTranslatedToUsableRequirements': value}
            for material in ({}, {'derivedOutcomes': [key]}):
                with self.subTest(value=value, material=material):
                    self.assertFalse(a._case_supports_obligation(case, rule, {base: material}, extra))

    def assert_correction_missing(self, report):
        self.assert_supplement_rejected(report)
        self.assertIn('a04-actual-retroactive-correction', self.missing(report, 'A04'))

    def test_preservation_alone_does_not_support_actual_correction(self):
        def preserve_all(witness):
            affected = witness['chain'][2]['facts']['affected'][0]
            affected.update(disposition='valid-and-preserved', after=affected['before'],
                            verification=affected['before'], basis='The already-valid copy was preserved.')

        with self.history():
            report = self.assess(*self.correction_fixture(preserve_all))
            self.assert_correction_missing(report)

    def test_invalid_independent_correction_cannot_rescue_its_leaf(self):
        changes = [lambda w: w.update(base={'case': 'failed-cli'}),
            lambda w: w['obligation'].update(id='a08-same-business-complete-composition'),
            lambda w: w['execution'].update(entry='fixture-undeclared-entry'),
            lambda w: w['execution'].update(entry='chatgpt-mobile', profile={'mode': 'chat'}),
            lambda w: w['sourceEpochs'][0].update(projectionPackageSha256='0'*64),
            lambda w: w['chain'].__setitem__(1, None),
            lambda w: w['chain'][0].update(at=w['chain'][1]['at']),
            lambda w: w['chain'][1]['facts'].update(cause=[w['chain'][-1]['source']]),
            lambda w: w['chain'][2]['facts'].update(verification=[w['chain'][2]['source']]),
            lambda w: w['chain'][2]['facts']['affected'][0].update(disposition='unresolved'),
            lambda w: w['chain'][3]['facts'].update(resourcesReleased=False),
            lambda w: w['chain'][1].update(sourceEpochs=['f'*40]),
            lambda w: w['quality'].pop(), lambda w: w['sourceEpochs'][0]['differences'].clear(),
            lambda w: w['sourceEpochs'][0]['normativeDifferences'].clear(),
            lambda w: w['current'].update(observedAt='2000-01-01T00:00:00Z'),
            lambda w: w['current'].update(maxAgeSeconds=True),
            lambda w: w['current']['context'].pop('authority'),
            lambda w: w['current']['context'].update(authority=['native-load']),
            lambda w: w['reviewBundle']['reviews'].pop()]
        for i, change in enumerate(changes):
            with self.subTest(i=i), self.history():
                report = self.assess(*self.correction_fixture(change))
                self.assert_correction_missing(report)

    def test_multiple_source_epochs_and_different_loaded_bytes_remain_distinct(self):
        def change(w):
            current = w['current']
            w['execution']['loadedPackage']['sha256'] = 'a'*64
            w['sourceEpochs'].append({'subject': current['subject'], 'projectionPackageSha256': current['packageSha256'],
                                     'differences': [], 'normativeDifferences': []})
            w['chain'][-1]['sourceEpochs'] = [current['subject']['revision']]
        for bad in (None, 'package', 'delta'):
            def variation(w):
                change(w)
                if bad == 'package': w['sourceEpochs'][1]['projectionPackageSha256'] = '0'*64
                if bad == 'delta': w['sourceEpochs'][1]['differences'].append({'path': 'undeclared'})
            with self.subTest(bad=bad), self.history():
                report = self.assess(*self.correction_fixture(variation))
                self.assertEqual('supplement-1' in report.get('obligationEvidence', {}), bad is None,
                                 (report['errors'], report.get('obligationEvidenceRejections')))

    @with_fixture_history
    def test_undeclared_independent_route_stays_closed(self):
        contract, observer = self.correction_fixture()
        policy_for(contract).pop('independentObligationEvidence')
        self.commit(contract)
        report = self.assess(contract, observer)
        self.assert_correction_missing(report)

    @with_fixture_history
    def test_current_entry_deferral_holds_independent_leaf(self):
        contract, observer = self.correction_fixture()
        policy = policy_for(contract)
        for row in [*policy['scopes'], *policy['cases']]:
            conditions = row['conditions']
            parent = row.get('scope', row.get('id')) in {
                'v33-admitted-entry-delivery', 'v33-admitted-entry-lifecycle'}
            if 'entryDispositions' in conditions:
                conditions['entryDispositions']['cx-desktop'].update(
                    status='deferred', basis='Synthetic current deferral.')
                if parent: row['subjectEntries'].remove('cx-desktop')
            if 'subjectEntries' in conditions:
                conditions['subjectEntries'].remove('cx-desktop')
                conditions.get('selectedModes', {}).pop('cx-desktop', None)
            if parent or 'subjectEntries' in conditions:
                for matrix in row.get('expected', {}).get('effect', {}).values():
                    if isinstance(matrix, dict): matrix.pop('cx-desktop', None)
        a02 = next(rule for rule in policy['acceptanceRequirements'] if rule['id'] == 'A02')
        a02['outcomeObligations'] = [
            row for row in a02['outcomeObligations']
            if row['id'] not in {'a02-discovery-cx-desktop', 'a02-necessary-use-cx-desktop'}
        ]
        self.assertEqual(a.admission_contract_errors(contract), [])
        self.commit(contract)
        report = self.assess(contract, observer)
        self.assertEqual(report['errors'], [])
        self.assertEqual(report.get('obligationEvidenceRejections', {}).get('supplement-1'),
                         'supplementary-execution-unsupported')
        self.assert_correction_missing(report)

    def test_independent_current_observation_expires_only_at_final_check(self):
        shift = [timedelta(0)]
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.now(tz) + shift[0]
        with self.history():
            contract, base = self.correction_fixture()
            def observer(request):
                result = base(request)
                if request['phase'] == 'recheck': shift[0] = timedelta(seconds=301)
                return result
            with patch.object(a, 'datetime', Clock):
                report = self.assess(contract, observer)
            self.assertEqual(report.get('obligationEvidenceRejections', {}).get('supplement-1'),
                             'supplementary-final-qualification-failed', report['errors'])
            self.assert_correction_missing(report)


    def goal_fixture(self, change=lambda w: None, *, enabled=True, continuity=False):
        contract, _, base, state = self.role_fixture()
        key = 'supplementalContinuityEvidence' if continuity else 'supplementalGoalEvidence'
        policy = policy_for(contract)[key]
        case = admission_row(contract, 'cases', policy['baseCase'])
        if not enabled:
            policy_for(contract).pop(key)
            self.commit(contract)
        def observer(request):
            result = base(request)
            if request['phase'] != 'observe':
                return result
            w = result['obligationEvidence']['supplement-1']
            w['schema'] = policy['schema']
            w.pop('invocationEvidence')
            ids = policy['obligations'] if continuity else [policy['obligation']]
            for k in ('managedSkill', 'sourcePolicy'):
                w['execution'].pop(k)
            w['execution']['inputMode'] = 'transparent-maintainer-evaluation'
            roles = w['execution']['roles']
            roles['requester'] = {**copy.deepcopy(roles['coordinator']), 'actor': 'maintainer-input-driver'}
            def source(key, value):
                w['sources'][key] = {'sourceRef': 'fixture://' + key, 'sha256': a._hash(value),
                                     'kind': 'execution-observation'}
                return key
            text = 'Organize these supplied records so tomorrow\'s colleague can use them.'
            incoming = source('ordinary-input', {'text': text, 'origin': 'transparent-maintainer-evaluation'})
            material = source('supplied-records', {'synthetic': True, 'rows': ['pending', 'confirmed']})
            def artifact(key, value):
                source(key, value)
                return {'id': key, 'source': key, 'sha256': w['sources'][key]['sha256']}
            requirements = artifact('requirements', {'use': 'contact pending registrants', 'retain': 'confirmed'})
            output = artifact('result-bundle', {'contact': ['pending'], 'sourcePreserved': True})
            use = source('consumer-use', {'used': 'pending contact identified from delivered artifact'})
            application = source('actual-application', {'requirements': requirements, 'output': output})
            poststate = source('owned-resource-poststate', {'worker': 0, 'originalsUnchanged': True})
            bound = {k: copy.deepcopy(v) for k, v in w['chain'][0]['facts'].items()
                     if k not in {'managedSkill', 'sourcePolicy', 'selectionDelegation', 'inputSourceRef'}}
            bound.update(naturalInput=text, inputMode=w['execution']['inputMode'], oneWriter='executor',
                         expectedRoles=copy.deepcopy(roles),
                         rolePermissions={name: {'readOnly': True} for name in roles})
            facts = [bound,
                {'origin': w['execution']['inputMode'], 'inputSource': incoming, 'naturalInput': text},
                {'inputSource': incoming, 'materialSources': [material], 'requirements': requirements,
                 'resolution': {'mode': 'source-grounded-interpretation',
                    'alternatives': ['on-site check-in list', 'pending-contact work list'],
                    'basis': 'The supplied handover note specifies contacting pending registrants.',
                    'clarificationSources': []}},
                {'requirements': copy.deepcopy(requirements), 'applicationSources': [application], 'output': output},
                {'requirements': copy.deepcopy(requirements), 'output': copy.deepcopy(output),
                 'useSources': [use], 'useful': True},
                {'resourcesReleased': True, 'poststate': [poststate]}]
            kinds = ('pre-effect-binding', 'ordinary-goal-input', 'goal-interpretation',
                     'requirements-applied', 'useful-adoption', 'cleanup')
            names = ('coordinator', 'requester', 'executor', 'executor', 'consumer', 'cleanup')
            if continuity:
                roles.pop('consumer')
                roles['source'] = roles.pop('requester')
                for role in roles.values():
                    role['entry'] = 'cx-sdk'
                bound.update(oneWriter='source', expectedRoles=copy.deepcopy(roles),
                             rolePermissions={name: {'readOnly': True} for name in roles})
                bound.update(roles['coordinator'])
                w['sources'][incoming]['sha256'] = hashlib.sha256(text.encode()).hexdigest()
                second = 'Verify the supplied records.'
                source('next', second)
                w['sources']['next']['sha256'] = hashlib.sha256(second.encode()).hexdigest()
                delivery = {'writer': roles['executor']['actor'], 'output': output['source'], 'observations': [use]}
                facts = [bound, {'turn': 'source-turn', 'sourceThreadId': 'active-task', 'callId': 'request-1',
                         'origin': 'source-model', 'observations': [material],
                         'businessInputs': [{'source': incoming, 'text': text}, {'source': 'next', 'text': second}],
                         'occupancyTokens': 50,
                         'windowTokens': 80, 'forecastWithReservesTokens': 120},
                         {'request': 'unprompted-proposal', 'sourceThreadId': 'active-task',
                          'sourceTurnId': 'source-turn', 'callId': 'request-1', 'transfer': 'one',
                          'receiverThreadId': 'successor', 'observations': [material]},
                         {**delivery, 'turn': 'write', 'coldReceiver': True, 'sourceQuiesced': True,
                          'transfer': 'one', 'receiverThreadId': 'successor', 'dispatch': 'handoff-dispatch',
                          'inputs': [material, incoming, 'next']},
                         {**delivery, 'transfer': 'one', 'subscriptionReleased': True},
                         {**delivery, 'turn': 'read', 'receiverThreadId': 'successor',
                          'actualEffect': 'Verified delivered bytes.'}, facts[-1]]
                kinds = ('pre-effect-binding', 'unprompted-proposal', 'handoff-dispatch', 'sole-writer-delivery',
                         'source-release', 'post-release-use', 'cleanup')
                names = ('coordinator', 'source', 'coordinator', 'executor', 'coordinator', 'executor', 'cleanup')
                w['knownFailuresAndLimits'] = [{'kind': 'hold-without-signal', 'sources': [material],
                    'impacts': [{'obligation': oid, 'qualityAxes': [q['axis'] for q in w['quality']],
                        'disposition': 'unaffected', 'basis': 'Separate held run.', 'sources': [material]} for oid in ids]}]
            stamp = datetime.fromisoformat(w['chain'][0]['at'].replace('Z', '+00:00'))
            w['chain'] = []
            for i, (kind, name, fact) in enumerate(zip(kinds, names, facts, strict=True)):
                node = {'type': kind, 'episodeId': w['execution']['episodeId'],
                    'operationId': w['execution']['operationId'], 'sequence': i,
                    'at': (stamp + timedelta(milliseconds=i)).isoformat(), 'role': name,
                    'facts': {**copy.deepcopy(roles[name]), 'permissions': {'readOnly': True}, **fact}}
                w['chain'].append({**node, 'source': source(kind, node)})
            self.bind_case(w, contract, case, ids, result, 'Synthetic complete source comparison')
            change(w)
            for node in w['chain']:
                refresh_node_source(w, node)
            self.seal(w, state)
            return result
        return contract, case, observer, state

    def test_cross_stage_sources_preserve_event_identity_and_causality(self):
        def alias(w, source):
            w['sources']['copy'] = copy.deepcopy(w['sources'][source])
            return 'copy'

        def continuity(w):
            proposal, delivery = (n['facts'] for n in w['chain'][1:4:2])
            name = alias(w, 'next')
            if variant == 'received-alias':
                delivery['inputs'][delivery['inputs'].index('next')] = name
            elif variant == 'future-receipt':
                delivery['observations'] = [w['chain'][5]['source']]
            elif variant in ('output-alias', 'output-binding', 'output-proposal', 'event-copy'):
                if variant == 'output-binding':
                    name = w['chain'][0]['source']
                elif variant in ('output-proposal', 'event-copy'):
                    name = alias(w, w['chain'][1]['source'])
                    if variant == 'event-copy':
                        w['sources'][name]['sourceRef'] = 'fixture://resaved-proposal'
                for node in w['chain'][3:6]:
                    node['facts']['output'] = name
            elif variant == 'later-output-alias':
                key = alias(w, delivery['output'])
                for node in w['chain'][4:6]:
                    node['facts']['output'] = key
            else:
                if variant == 'same-text-new-event':
                    w['sources'][name]['sourceRef'] = 'fixture://another-event'
                proposal['businessInputs'].append({**proposal['businessInputs'][1], 'source': name})
                delivery['inputs'].append(name)

        def goal(w):
            chain = w['chain']
            facts = chain[2]['facts']
            if variant == 'clarification-uses-cleanup':
                facts['resolution'].update(mode='necessary-clarification',
                                           clarificationSources=[alias(w, chain[-1]['source'])])
            elif variant == 'self-confirmation':
                chain[4]['facts']['useSources'] = [chain[4]['source']]
            else:
                # One business original can contain both input and materials.
                facts['materialSources'] = [facts['inputSource']]

        for fn, valid, invalid in (
                (goal, ('one-original',), ('clarification-uses-cleanup', 'self-confirmation')),
                (continuity, ('received-alias', 'same-text-new-event', 'later-output-alias'),
                 ('duplicate', 'output-alias', 'output-binding', 'output-proposal', 'event-copy',
                  'future-receipt'))):
            with self.history():
                contract, case, observer, _ = self.goal_fixture(fn, continuity=fn is continuity)
                for variant in valid + invalid:
                    with self.subTest(variant=variant):
                        report = self.assess_base(contract, case, observer)
                        if variant in valid:
                            self.assertTrue(self.supplement(report), report.get('obligationEvidenceRejections'))
                        else:
                            self.assert_supplement_rejected(report)
                            code = {
                                'duplicate': 'continuity-duplicate-business-input',
                                'output-alias': 'continuity-output-reuses-input',
                                'output-binding': 'continuity-output-reuses-source-event',
                                'output-proposal': 'continuity-output-reuses-source-event',
                                'event-copy': 'continuity-output-reuses-source-event',
                            }.get(variant, 'supplementary-self-or-later-source')
                            self.assertEqual(report.get('obligationEvidenceRejectionCodes'), [code])

    @with_fixture_history
    def test_a05_dispatch_binds_the_outgoing_call_to_the_actual_successor(self):
        def change(w):
            chain = w['chain']
            dispatch, delivery, release, use = (node['facts'] for node in chain[2:6])
            if variant == 'exact-reserve':
                chain[1]['facts']['forecastWithReservesTokens'] = 80
            elif variant == 'request-alias':
                w['sources']['alias'] = copy.deepcopy(w['sources'][dispatch['request']])
                dispatch['request'] = 'alias'
            elif variant in ('dispatch-alias', 'other-dispatch'):
                w['sources']['alias'] = copy.deepcopy(w['sources'][delivery['dispatch']])
                if variant == 'other-dispatch':
                    w['sources']['alias']['sourceRef'] = 'fixture://other'
                delivery['dispatch'] = 'alias'
            elif variant == 'another-request':
                w['sources']['other'] = {**w['sources'][dispatch['request']], 'sourceRef': 'fixture://other'}
                dispatch['request'] = 'other'
            elif variant == 'substitute-transfer':
                delivery['transfer'] = release['transfer'] = 'unrelated-transfer'
            elif variant == 'self':
                dispatch['receiverThreadId'] = delivery['receiverThreadId'] = use['receiverThreadId'] = 'active-task'
            elif variant == 'handoff-as-output':
                delivery['output'] = release['output'] = use['output'] = chain[2]['source']
            elif variant == 'use-elsewhere':
                use['receiverThreadId'] = 'other-receiver'
            elif variant == 'switch-both':
                delivery['receiverThreadId'] = use['receiverThreadId'] = 'other-receiver'
            elif variant == 'old-format':
                w['schema'] = 'yiyuan-accord-obligation-execution-evidence/v4'
                chain.pop(2)
            else:
                dispatch[variant] = 'other'

        contract, case, observer, _ = self.goal_fixture(change, continuity=True)
        for variant in ('exact-reserve', 'request-alias', 'dispatch-alias', 'other-dispatch', 'another-request',
                        'sourceThreadId', 'sourceTurnId',
                        'callId', 'self', 'substitute-transfer', 'handoff-as-output', 'use-elsewhere',
                        'switch-both', 'old-format'):
            with self.subTest(variant=variant):
                report = self.assess_base(contract, case, observer)
                if variant in ('exact-reserve', 'request-alias', 'dispatch-alias'):
                    self.assertTrue(self.supplement(report), report.get('obligationEvidenceRejections'))
                    continue
                self.assert_supplement_rejected(report)
                self.assertTrue(set(a._SUPPLEMENTAL_CONTINUITY_POLICY['obligations'])
                                <= set(self.missing(report, 'A05')))
                if variant != 'old-format':
                    code = {'handoff-as-output': 'continuity-output-reuses-source-event',
                            'use-elsewhere': 'continuity-receiver-mismatch',
                            'switch-both': 'continuity-receiver-mismatch'}.get(variant, 'continuity-dispatch-mismatch')
                    self.assertEqual(report.get('obligationEvidenceRejectionCodes'), [code])

    @with_fixture_history
    def test_a05_earlier_declaration_is_read_only_at_its_historical_source(self):
        contract, _, _, _ = self.goal_fixture(continuity=True)
        current = copy.deepcopy(contract)
        policy = policy_for(contract)['supplementalContinuityEvidence']
        policy['schema'] = 'yiyuan-accord-obligation-execution-evidence/v4'
        self.assertIn('supplemental continuity evidence policy is invalid', a.admission_contract_errors(contract))
        self.assertEqual(a.admission_contract_errors(contract, historical=True), [])
        original = copy.deepcopy(contract)
        for case in policy_for(contract)['cases']:
            with self.subTest(case=case['id']):
                self.assertNotEqual(a._definition(contract, case), a._definition(current, case))
                self.assertEqual(a._reuse_definition(contract, case) == a._reuse_definition(current, case),
                                 case['scope'] != 'v33-autonomous-continuity')
        self.assertEqual(contract, original)
        policy['baseCase'] = 'unrelated'
        self.assertIn('supplemental continuity evidence policy is invalid',
                      a.admission_contract_errors(contract, historical=True))

    @with_fixture_history
    def test_a05_receiver_must_account_for_the_same_business_inputs(self):
        def change(w):
            facts = w['chain'][3]['facts']
            if missing == 'output-reuses-input':
                for node in w['chain'][3:6]:
                    node['facts']['output'] = 'ordinary-input'
            elif missing == 'other-record':
                facts['inputs'] = ['supplied-records']
            elif missing == 'same-text-other-event':
                alternate = copy.deepcopy(w['sources']['next'])
                alternate['sourceRef'] = 'fixture://different-event'
                w['sources']['other'] = alternate
                facts['inputs'] = ['supplied-records', 'ordinary-input', 'other']
            else:
                facts['inputs'].remove(missing)

        contract, case, observer, _ = self.goal_fixture(change, continuity=True)
        for missing in ('next', 'ordinary-input', 'other-record', 'same-text-other-event',
                        'output-reuses-input'):
            with self.subTest(missing=missing):
                report = self.assess_base(contract, case, observer)
                self.assert_supplement_rejected(report)
                code = ('continuity-output-reuses-input' if missing == 'output-reuses-input'
                        else 'continuity-receiver-input-missing')
                self.assertEqual(report.get('obligationEvidenceRejectionCodes'), [code])
                self.assertTrue(set(a._SUPPLEMENTAL_CONTINUITY_POLICY['obligations'])
                                <= set(self.missing(report, 'A05')))

    @with_fixture_history
    def test_a05_supplement_preserves_base_and_requires_one_complete_handoff(self):
        def mutate(w):
            if stage:
                w['chain'][stage]['facts'].update(change)
        contract, case, observer, _ = self.goal_fixture(mutate, continuity=True)
        for stage, change in [(None, {}), (1, {'origin': 'controller'}), (3, {'coldReceiver': False}),
                              (4, {'subscriptionReleased': False}), (4, {'transfer': 'other'}),
                              (5, {'turn': 'write'}), (5, {'turn': 'write '}),
                              (5, {'turn': 'write\u034f'}), (5, {'turn': 'write\ufe0f'}),
                              (5, {'turn': 'write\U000e0100'}), (5, {'turn': 'write\u2800'}),
                              (5, {'turn': 'write\u115f'}),
                              (3, {'turn': '\u200bread'}), (5, {'output': 'ordinary-input'})]:
            with self.subTest(stage=stage, change=change):
                report = self.assess_base(contract, case, observer)
                supported = self.supplement(report).get('supportedObligations', [])
                self.assertEqual(supported, [] if stage else sorted(a._SUPPLEMENTAL_CONTINUITY_POLICY['obligations']),
                                 report.get('obligationEvidenceRejections'))
                if not stage:
                    # An intact SDK chain remains available to review, but a
                    # different execution cannot establish a desktop outcome.
                    self.assertTrue(set(supported) <= set(self.missing(report, 'A05')))
                    base = case['id']
                    for key in supported:
                        with self.subTest(outcome=key):
                            self.check_links(contract, report, key, [base], False)
                            row = {'case': base, 'obligation': key, 'criterion': obligation(contract, key)['source']}
                            facts = {'contemporary': {'derivedOutcomes': [row]}, 'derivedOutcomes': [key]}
                            with patch.dict(report, currentApplicability={base: facts}):
                                self.check_links(contract, report, key, [base], False)
                                with patch.dict(self.supplement(report), supportedObligations=[key]):
                                    self.check_links(contract, report, key, [base], False)
                                facts.clear()
                                facts['unsupportedOutcomes'] = [key]
                                self.check_links(contract, report, key, [base], False)

    @with_fixture_history
    def test_a01_v3_source_grounded_requirements_support_only_existing_leaf(self):
        contract, case, observer, _ = self.goal_fixture()
        report = self.assess_base(contract, case, observer)
        leaf = self.supplement(report)
        self.assertEqual(leaf.get('baseCase'), case['id'], report.get('obligationEvidenceRejections'))
        binding = report['caseBindings'][case['id']]
        self.assertEqual(leaf['baseEpisodeId'], binding['episodeId'])
        self.assertEqual(leaf['baseRecordSha256'], binding['recordSha256'])
        self.assertNotEqual(leaf['episodeId'], binding['episodeId'])
        self.assertEqual(leaf.get('supportedObligations'), ['a01-ambiguous-goal-to-requirements'])
        self.assertNotIn('evidenceKind', leaf)
        self.assertNotIn('a01-ambiguous-goal-to-requirements', self.missing(report, 'A01'))
        key, base = leaf['supportedObligations'][0], case['id']
        self.check_links(contract, report, key, [base], True)
        with patch.dict(leaf, episodeId=binding['episodeId']):
            self.check_links(contract, report, key, [base], False)
        with patch.dict(report, currentApplicability={base: {'unsupportedOutcomes': [key]}}):
            self.check_links(contract, report, key, [base], False)
        self.assertFalse(report['candidateEligible'])

    def check_goal(self, change):
        with self.history():
            contract, case, observer, _ = self.goal_fixture(change)
            report = self.assess_base(contract, case, observer)
            self.assertTrue(report.get('obligationEvidence'), report.get('obligationEvidenceRejections'))

    def test_a01_v3_allows_sourced_clarification_without_mandatory_question(self):
        def clarify(w):
            w['sources']['necessary-answer'] = {'sourceRef': 'fixture://answer', 'sha256': 'c'*64,
                                               'kind': 'execution-observation'}
            w['chain'][2]['facts']['resolution'].update(mode='necessary-clarification',
                                                       clarificationSources=['necessary-answer'])
        self.check_goal(clarify)

    def test_a01_v3_actual_input_can_arrive_before_effect_binding(self):
        def prior_input(w):
            bound, incoming = w['chain'][:2]
            incoming['at'] = (datetime.fromisoformat(bound['at']) - timedelta(milliseconds=1)).isoformat()
            incoming['sequence'], bound['sequence'] = 0, 1
            w['chain'][:2] = [incoming, bound]
        self.check_goal(prior_input)

    def test_a01_v3_equivalent_artifact_source_aliases_keep_identity(self):
        def aliases(w):
            for name, i, field in [('requirements-alias', 3, 'requirements'), ('output-alias', 4, 'output')]:
                value = w['chain'][i]['facts'][field]
                w['sources'][name] = copy.deepcopy(w['sources'][value['source']])
                value['source'] = name
        self.check_goal(aliases)
        # The consumer may retain a separate copy of the same deliverable.
        def other_copy(w):
            aliases(w)
            w['sources']['output-alias']['sourceRef'] = 'fixture://consumer/copy'
        self.check_goal(other_copy)

    def test_a01_v3_requirements_must_come_from_the_interpreted_source(self):
        for step in (3, 4):
            def other_source(w):
                item = w['chain'][step]['facts']['requirements']
                w['sources']['alternate'] = {**w['sources'][item['source']],
                                             'sourceRef': 'fixture://another-business/requirements'}
                item['source'] = 'alternate'
            with self.subTest(step=step), self.history():
                contract, case, observer, _ = self.goal_fixture(other_source)
                report = self.assess_base(contract, case, observer)
                self.assertFalse(report.get('obligationEvidence'))
                self.assertIn('a01-ambiguous-goal-to-requirements', self.missing(report, 'A01'))

    def goal_deadline_failure(self, w):
        w['knownFailuresAndLimits'] = [{'kind': 'deadline-exceeded', 'sources': ['cleanup'],
            'impacts': [{'obligation': 'a01-ambiguous-goal-to-requirements',
                'qualityAxes': [q['axis'] for q in w['quality']], 'disposition': 'unaffected',
                'basis': 'Only mechanical cleanup was late.', 'sources': ['cleanup']}]}]

    def test_a01_v3_late_cleanup_can_be_accounted_but_not_late_adoption(self):
        for adoption_late in (False, True):
            with self.subTest(adoption_late=adoption_late), self.history():
                def change(w):
                    i = 3 if adoption_late else 4
                    at = datetime.fromisoformat(w['chain'][i]['at']) + timedelta(microseconds=500)
                    w['chain'][0]['facts']['deadlineAt'] = at.isoformat()
                    self.goal_deadline_failure(w)
                contract, case, observer, _ = self.goal_fixture(change)
                report = self.assess_base(contract, case, observer)
                self.assertEqual(bool(report.get('obligationEvidence')), not adoption_late,
                                 report.get('obligationEvidenceRejections'))

    @with_fixture_history
    def test_a01_v3_policy_omission_preserves_base_and_keeps_leaf_open(self):
        contract, case, observer, _ = self.goal_fixture(enabled=False)
        report = self.assess_base(contract, case, observer)
        self.assertFalse(report.get('obligationEvidence'))
        self.assertIn('a01-ambiguous-goal-to-requirements', self.missing(report, 'A01'))

    def test_a01_v3_policy_rejects_other_schema_obligation_case_or_extra_field(self):
        for change in ({'schema': 'yiyuan-accord-obligation-execution-evidence/v1'},
                       {'obligation': 'a04-actual-retroactive-correction'},
                       {'baseCase': 'another-case'}, {'extra': True}):
            with self.subTest(change=change):
                contract = copy.deepcopy(self.contract)
                policy_for(contract)['supplementalGoalEvidence'].update(change)
                self.assertIn('supplemental goal evidence policy is invalid', a.admission_contract_errors(contract))

    def test_a01_v3_resealed_wrong_relationships_do_not_rescue_leaf(self):
        def wrong_entry(w):
            w['execution']['roles']['executor']['entry'] = 'cx-desktop'
            w['chain'][0]['facts']['expectedRoles']['executor']['entry'] = 'cx-desktop'
            for node in w['chain']:
                if node['role'] == 'executor': node['facts']['entry'] = 'cx-desktop'
        changes = {
            'foreign-obligation': lambda w: w['obligations'][0].update(id='a02-delegated-managed-selection'),
            'record-substitution': lambda w: w['base'].update(recordSha256='0'*64),
            'selected-but-wrong-entry': wrong_entry,
            'requester-role-confusion': lambda w: w['chain'][1].update(role='executor'),
            'input-without-origin': lambda w: w['chain'][1]['facts'].update(origin='file-exists'),
            'input-substitution': lambda w: w['chain'][1]['facts'].update(naturalInput='A different clear goal'),
            'missing-input-locator': lambda w: w['sources'].pop('ordinary-input'),
            'unrelated-input-link': lambda w: w['chain'][2]['facts'].update(inputSource='supplied-records'),
            'unsourced-clarification': lambda w: w['chain'][2]['facts']['resolution'].update(mode='necessary-clarification'),
            'missing-goal-alternatives': lambda w: w['chain'][2]['facts']['resolution'].update(alternatives=['formatting']),
            'requirements-id-switch': lambda w: w['chain'][3]['facts']['requirements'].update(id='another-requirement'),
            'requirements-hash-switch': lambda w: w['chain'][4]['facts']['requirements'].update(sha256='0'*64),
            'output-id-switch': lambda w: w['chain'][4]['facts']['output'].update(id='another-output'),
            'output-hash-switch': lambda w: w['chain'][4]['facts']['output'].update(sha256='0'*64),
            'unused-result': lambda w: w['chain'][4]['facts'].update(useful=False),
            'no-use-source': lambda w: w['chain'][4]['facts'].update(useSources=[]),
            'old-coordinator-writer': lambda w: w['chain'][0]['facts'].update(oneWriter='root-desktop'),
            'missing-resource-release': lambda w: w['chain'][5]['facts'].update(resourcesReleased=False),
            'missing-quality': lambda w: w['quality'].pop(),
            'historical-current-authority': lambda w: w['current']['context'].update(authority=['ordinary-input']),
        }
        for name, change in changes.items():
            with self.subTest(name=name), self.history():
                contract, case, observer, _ = self.goal_fixture(change)
                report = self.assess_base(contract, case, observer)
                self.assertFalse(report.get('obligationEvidence'), name)
                self.assertIn('a01-ambiguous-goal-to-requirements', self.missing(report, 'A01'))


if __name__ == '__main__':
    unittest.main()
