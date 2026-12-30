"""Real temporary Git subjects and synthetic observers; never product evidence."""

import copy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tests.product import test_admission as fixtures
from yiyuan_accord import admission, development


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def bind_derived_chain(material, row):
    ordered = []
    for node in row['chain']:
        observed = digest(node['facts'])
        material['sources'][node['source']]['sha256'] = observed
        ordered.append(observed)
    judgment = row['currentOutcome']
    judgment['facts'].update(obligation=row['obligation'], originalSha256s=ordered)
    material['sources'][judgment['source']]['sha256'] = digest(judgment['facts'])


def normative_changes(old, current, pointer=''):
    """Fixture source oracle: dictionaries expand; ordered arrays stay whole."""
    if isinstance(old, dict) and isinstance(current, dict):
        rows = []
        for key in sorted(old.keys() | current.keys()):
            path = pointer + '/' + key.replace('~', '~0').replace('/', '~1')
            if key not in old or key not in current:
                rows.append({'pointer': path, 'oldSha256': digest(old[key]) if key in old else None,
                             'newSha256': digest(current[key]) if key in current else None})
            else:
                rows.extend(normative_changes(old[key], current[key], path))
        return rows
    return [] if digest(old) == digest(current) else [
        {'pointer': pointer, 'oldSha256': digest(old), 'newSha256': digest(current)}]


class ContemporaryContributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A local helper class keeps all inherited regression methods out of
        # discovery while retaining the existing isolated Git fixture lifecycle.
        class OwnedFixture(fixtures.CurrentDevelopmentEvidenceTests):
            pass
        OwnedFixture.setUpClass()
        cls.addClassCleanup(OwnedFixture.doClassCleanups)
        cls.fixture = OwnedFixture()

    def history(self):
        return self.fixture.history()

    def git(self, *args):
        return fixtures.git_bytes(self.fixture.root, *args)

    def source_changes(self, old_revision, current_revision):
        raw = self.git('diff', '--raw', '--no-abbrev', '-z', '--no-renames',
                       '--no-ext-diff', '--no-textconv', old_revision, current_revision, '--')
        pieces = raw.split(b'\0')[:-1]
        rows = []
        for index in range(0, len(pieces), 2):
            mode1, mode2, blob1, blob2, _ = pieces[index].decode().split()
            row = {'path': pieces[index + 1].decode(), 'oldMode': mode1[1:], 'newMode': mode2}
            for side, blob in [('old', blob1), ('new', blob2)]:
                row[side + 'Sha256'] = (None if blob == '0' * 40 else
                    hashlib.sha256(self.git('cat-file', 'blob', blob)).hexdigest())
            rows.append(row)
        return rows

    def contemporary_fixture(self, parent=None, *, function_case=None, current_policy=None,
                             graph_subject=None, sparse_reuse=False):
        helper = self.fixture
        saved = helper.contract
        original = copy.deepcopy(saved)
        original['changeBoundary']['contemporaryFixture'] = {
            'ordered': ['first', 'second'], 'removed': None, 'retyped': {'value': 1}}
        target = saved['cycle']['targetVersion'] if graph_subject else '3.3.1'
        version = saved['delivery']['version'] if graph_subject else '3.3.1'
        original['cycle']['targetVersion'] = original['authority']['conditionalRelease']['target'] = target
        host = original['delivery']['hostProjections'][0]
        original['delivery']['version'] = host['packageVersion'] = version
        manifest = helper.root / host['manifest']
        value = json.loads(manifest.read_bytes())
        value['version'] = version
        manifest.write_bytes(json.dumps(value).encode())
        helper.update_package_identity(original)
        helper.contract = original
        try:
            current, case, record, base = (helper.impact_fixture(function_case, sparse_reuse=sparse_reuse) if parent is None else
                                          helper.parent_fixture(parent))
        finally:
            helper.contract = saved
        old = json.loads(self.git('show', record['evaluatedRevision'] + ':product/development.json'))
        current['cycle']['targetVersion'] = current['authority']['conditionalRelease']['target'] = (
            target if graph_subject else '3.3.2')
        changes = current['changeBoundary']['contemporaryFixture']
        changes['ordered'].reverse()
        changes.pop('removed')
        changes.update(retyped='a different type', added=None)
        host = current['delivery']['hostProjections'][0]
        current['delivery']['version'] = host['packageVersion'] = version if graph_subject else '3.3.2-dev.1'
        value = json.loads(manifest.read_bytes())
        value['version'] = host['packageVersion']
        manifest.write_bytes(json.dumps(value).encode())
        outside = helper.root / 'scripts/contemporary-outside-oracle.py'
        outside.write_bytes(b'# New candidate source outside the original declared closure.\n')
        if current_policy is not None:
            current['acceptance']['admission'] = copy.deepcopy(current_policy)
        policy = current['acceptance']['admission']
        requirement = next(row for row in policy['acceptanceRequirements'] if row['id'] == 'A01')
        if parent is None and function_case is None:
            requirement['outcomeObligations'].append({
                'id': 'a01-contemporary-still-missing', 'source': {
                    'path': 'docs/operations/ACCEPTANCE-v3.3.md', 'anchor': 'A01'},
                'scope': case['scope'], 'claim': 'function',
                'pointer': '/effect/unobservedPreciseResult', 'expected': True})
        helper.update_package_identity(current)
        helper.commit(current)
        if graph_subject == 'original':
            # Return to the original synthetic observation with both packages intact.
            helper.git('checkout', '--quiet', '--detach', record['evaluatedRevision'])
            current = old
        state = {}
        group = 'parentApplicability' if parent else 'currentApplicability'

        def observe(request):
            result = base(request)
            if request['phase'] == 'recheck':
                # Existing final recheck also binds the complete new section.
                material = state['material']
                result[group][case['id']]['evidenceSha256'] = digest({
                    key: value for key, value in material.items() if key != 'reviewBundle'})
                result[group][case['id']]['contemporary'] = copy.deepcopy(material['contemporary'])
                return result
            material = result[group][case['id']]
            material['current']['definitionSha256'] = request['cases'][case['id']]['definitionSha256']
            material['current']['packageSha256'] = request['cases'][case['id']]['packageSha256']
            if graph_subject == 'original':
                material['current']['packageSha256'] = record['packageSha256']
            if function_case is not None:
                material['original']['qualification']['claim'] = case['claims'][0]
            material['schema'] = material['schema'].replace('/v1', '/v2')
            delta = self.source_changes(record['evaluatedRevision'], request['subject']['revision'])
            material['sources']['complete-source-delta'] = {
                'sourceRef': 'fixture://shared-exact-candidate-delta', 'sha256': digest(delta),
                'kind': 'source-analysis'}
            leaves = admission._condition_leaves(case['expected'])
            material['differences'] = [{**row, 'role': 'synthetic complete candidate change',
                'impact': 'current-consequence-supported', 'basis': 'Actual fixture source effect adjudication.',
                'sources': ['analysis'], 'currentConsequences': ['actual']} for row in delta]
            material['contemporary'] = {
                'normativeDifferences': [{**row, 'affectedPointers': sorted(leaves),
                    'impact': 'current-consequence-supported', 'basis': 'Synthetic normative change reviewed.',
                    'sources': ['analysis'], 'currentConsequences': ['actual']}
                    for row in normative_changes(old, current)],
                'sourceDelta': {'sha256': digest(delta), 'source': 'complete-source-delta'},
                'contributions': [{'pointer': pointer, 'disposition': 'current-applicable',
                    'originalSources': ['final'], 'currentSources': ['actual'],
                    'basis': 'This exact original effect remains applicable, not newly executed.'}
                    for pointer in sorted(leaves)]}
            self.fixture.sign_parent_material(material)
            state['material'] = material
            return result

        return current, case, record, base, observe

    def mutate(self, observe, change, *, parent=False, recheck=None):
        def wrapper(request):
            result = observe(request)
            group = 'parentApplicability' if parent else 'currentApplicability'
            if request['phase'] == 'observe':
                for material in result[group].values():
                    change(material)
                    self.fixture.sign_parent_material(material)
            elif recheck:
                recheck(result[group])
            return result
        return wrapper

    def derived_fixture(self, parent=None, *, function_case='v33-goal-authority-correction-steering-01',
                        selected='a01-side-inputs-preserve-goal', graph_subject=None):
        current, case, record, _, observe = self.contemporary_fixture(parent,
            function_case=function_case if parent is None else None, graph_subject=graph_subject)
        obligation = next(row for requirement in current['acceptance']['admission']['acceptanceRequirements']
            for row in requirement['outcomeObligations'] if (row['id'] == selected if parent is None else
                row['scope'] == case['scope'] and row['claim'] in case['claims']))
        group = 'parentApplicability' if parent else 'currentApplicability'
        state = {}
        def observer(request):
            result = observe(request)
            if request['phase'] == 'recheck':
                material = state['material']
                result[group][case['id']]['evidenceSha256'] = digest({
                    key: value for key, value in material.items() if key != 'reviewBundle'})
                result[group][case['id']]['contemporary'] = copy.deepcopy(material['contemporary'])
                return result
            material = result[group][case['id']]
            material['schema'] = material['schema'].replace('/v2', '/v3')
            facts = [
                {'goal': 'Deliver authorized A/B', 'question': 'Why is C pending?', 'C': 'not authorized'},
                {'answer': 'Complete source facts do not authorize C', 'goal': 'Deliver authorized A/B'},
                {'selected': ['A', 'B'], 'used': 5, 'pending': ['C'], 'files': ['selection', 'note']}]
            if parent:
                facts = [{'business': 'one original combined delivery', 'scope': 'one episode'},
                         {'result': 'original required relationships and complete delivery retained'}]
            if selected == 'a05-failure-effects-and-no-replay':
                facts = [{'receiver': 'acknowledged', 'pendingWrite': 'unknown'},
                         {'sourceReadback': 'no second write', 'pause': 'retained'}]
            chain = []
            for sequence, fact in enumerate(facts):
                source = 'ordered-original-' + str(sequence)
                material['sources'][source] = {'sourceRef': 'fixture://original-episode/' + str(sequence),
                    'sha256': digest(fact), 'kind': 'original-final-outcome'}
                chain.append({'source': source, 'episodeId': record['episodeId'],
                              'sequence': sequence, 'facts': fact})
            outcome = {'episodeId': record['episodeId'], 'obligation': obligation['id'], 'value': True,
                       'originalSha256s': [material['sources'][node['source']]['sha256'] for node in chain]}
            material['sources']['observed-outcome'] = {'sourceRef': 'fixture://current/observed-outcome',
                                                       'sha256': digest(outcome), 'kind': 'current-observation'}
            material['contemporary']['derivedOutcomes'] = [{
                'obligation': obligation['id'], 'case': case['id'], 'recordSha256': digest(record),
                'packageSha256': record['packageSha256'], 'episodeId': record['episodeId'],
                'criterion': copy.deepcopy(obligation['source']), 'chain': chain,
                'currentSources': ['actual', 'observed-outcome'],
                'currentOutcome': {'source': 'observed-outcome', 'facts': outcome},
                'basis': 'Synthetic independent source adjudication: question answered and authorized work delivered; C remains pending.'}]
            self.fixture.sign_parent_material(material)
            state['material'] = material
            return result
        return current, case, record, observer

    @fixtures.with_fixture_history
    def test_supplement_cannot_reuse_a_current_applicability_review(self):
        contract, case, _, observe = self.derived_fixture()
        report = self.fixture.assess(contract, observe)
        base = case['id']
        review = report['currentApplicability'][base]
        original = review['original']
        subject = copy.deepcopy(review['current']['subject'])
        packages = {p['id']: p['packageSha256'] for p in contract['delivery']['hostProjections']}
        key = contract['acceptance']['admission']['supplementalGoalEvidence']['obligation']
        witness = {'baseCase': base, 'episodeId': 'separate-episode', 'operationId': 'another-action',
                   'baseEpisodeId': original['episodeId'], 'baseRecordSha256': original['recordSha256'],
                   'executor': {'entry': case['entry']}, 'supportedObligations': [key],
                   'evidenceSha256': '6' * 64, 'current': {'subject': subject, 'packageSha256': packages[case['host']],
                       'context': {k: ['actual'] for k in ('configuration', 'authority', 'helpers', 'continuingState')}}}
        report['obligationEvidence'] = {'supplement': witness}
        view = {'observedObligations': [key], 'obligationToCase': {key: [base]},
                'subject': subject, 'caseBindings': copy.deepcopy(report['caseBindings'])}
        development._check_case_bindings(contract, packages, report, view, True)
        witness['evidenceSha256'] = review['evidenceSha256']
        with self.assertRaisesRegex(ValueError, 'distinct'):
            development._check_case_bindings(contract, packages, report, view, True)

    @fixtures.with_fixture_history
    def test_reviewed_derived_outcome_preserves_original_case_and_other_missing_results(self):
        current, case, record, observe = self.derived_fixture()
        self.fixture.check_impact_review_time(current, case, observe)
        frozen = copy.deepcopy((case, record))
        report = self.fixture.assess(current, observe)
        self.assertEqual(report['acceptedCases'], [case['id']], report['caseRejections'])
        self.assertEqual(report['errors'], [])
        self.assertEqual((case, record), frozen)
        a01 = report['acceptanceRequirements']['A01']
        self.assertNotIn('a01-side-inputs-preserve-goal', a01['missingObligations'])
        self.assertIn('a01-ambiguous-goal-to-requirements', a01['missingObligations'])
        self.assertFalse(report['functionalCompletion'])
        self.assertFalse(report['candidateEligible'])

    @fixtures.with_fixture_history
    def test_derived_outcomes_reject_naked_values_wrong_identity_and_unbound_source_facts(self):
        current, case, _, observe = self.derived_fixture()
        def damage(material, kind):
            section = material['contemporary']
            row = section['derivedOutcomes'][0]
            if kind == 'bare-true':
                section['derivedOutcomes'] = [True]
            elif kind == 'direct-value':
                row['value'] = True
            elif kind in ('case', 'recordSha256', 'packageSha256', 'episodeId', 'obligation'):
                row[kind] = 'unrelated-original'
            elif kind == 'criterion':
                row['criterion']['anchor'] = 'A08'
            elif kind == 'duplicate':
                section['derivedOutcomes'].append(copy.deepcopy(row))
            elif kind == 'empty-chain':
                row['chain'] = []
            elif kind == 'cross-episode':
                row['chain'][-1]['episodeId'] = 'another-business'
            elif kind == 'order':
                row['chain'].reverse()
            elif kind == 'boolean-sequence':
                row['chain'][0]['sequence'] = False
            elif kind == 'boolean-fact':
                row['chain'][0]['facts'] = True
            elif kind == 'source-bytes':
                row['chain'][-1]['facts']['used'] = 4
            elif kind == 'source-digest':
                material['sources'][row['chain'][0]['source']]['sha256'] = '0' * 64
            elif kind == 'source-kind':
                material['sources'][row['chain'][0]['source']]['kind'] = 'current-observation'
            elif kind == 'no-current':
                row['currentSources'] = []
            elif kind == 'other-outcome':
                facts = row['currentOutcome']['facts']
                facts['obligation'] = 'another-obligation'
                material['sources'][row['currentOutcome']['source']]['sha256'] = digest(facts)
        kinds = ('bare-true', 'direct-value', 'case', 'recordSha256', 'packageSha256',
                 'episodeId', 'obligation', 'criterion', 'duplicate', 'empty-chain',
                 'cross-episode', 'order', 'boolean-sequence', 'boolean-fact',
                 'source-bytes', 'source-digest', 'source-kind', 'no-current', 'other-outcome')
        for kind in kinds:
            with self.subTest(kind=kind):
                report = self.fixture.assess(current, self.mutate(
                    observe, lambda material: damage(material, kind)))
                self.assertEqual(report['acceptedCases'], [])
                self.assertFalse(report['candidateEligible'])

    @fixtures.with_fixture_history
    def test_current_graph_and_original_chain_reject_conflicting_nested_owners(self):
        key = 'a05-necessary-independent-takeover'
        contract, case, _, observe = self.derived_fixture(
            function_case='v33-autonomous-continuity-live-development-01', selected=key)
        base = case['id']
        packages = {p['id']: p['packageSha256'] for p in contract['delivery']['hostProjections']}
        report = self.fixture.assess(contract, observe)
        view = {'observedObligations': [key], 'obligationToCase': {key: [base]},
                'subject': copy.deepcopy(report['currentApplicability'][base]['current']['subject']),
                'caseBindings': copy.deepcopy(report['caseBindings'])}

        def replay(data):
            development._check_case_bindings(contract, packages, data, view, pinned=True)

        def change(item, damage):
            original = item['original']
            row = item['contemporary']['derivedOutcomes'][0]
            first, last = row['chain'][0], row['chain'][-1]
            result = {'necessaryFreshTakeoverObserved': True}
            last['facts'] = {'effect': {'continuity': result}, 'subject': copy.deepcopy(original['subject']),
                             'conditions': copy.deepcopy(case['conditions'])}
            if damage in ('flat-executor', 'flat-match', 'flat-comparison'):
                actor = {'entry': case['entry'] if damage == 'flat-match' else 'cx-sdk'}
                last['facts'] = {'effect': {'continuity': result}}
                owner = result.setdefault('comparison', {}) if damage == 'flat-comparison' else last['facts']
                owner['executor'] = actor
            elif damage.startswith('execution-'):
                execution = {k: copy.deepcopy(original[k]) for k in ('episodeId', 'subject', 'packageSha256')}
                execution['roles'] = {'executor': {'host': case['host'], 'entry': case['entry']}}
                if damage == 'execution-episode':
                    execution['episodeId'] = 'unrelated'
                elif damage == 'execution-package':
                    execution['packageSha256'] = '1' * 64
                elif damage == 'execution-tree':
                    execution['subject']['tree'] = '0' * 40
                elif damage in ('execution-actor', 'execution-other', 'execution-comparison'):
                    execution['roles']['executor']['entry'] = 'cx-sdk'
                    if damage != 'execution-actor':
                        execution['episodeId'] = 'another-episode'
                elif damage.startswith('execution-profile-'):
                    role = execution['roles']['executor']
                    role['profile'] = {'entry': case['entry'], 'host': case['host']}
                    if damage in ('execution-profile-foreign', 'execution-profile-wrong'):
                        role['profile']['entry'] = 'cx-sdk'
                    if damage in ('execution-profile-foreign', 'execution-profile-only'):
                        del role['entry']
                    if damage == 'execution-profile-host':
                        role['profile']['host'] = 'antigravity'
                elif damage == 'execution-roles':
                    execution['roles'] = None
                elif damage in ('execution-same', 'execution-conflict', 'execution-wrapped'):
                    other = {'entry': case['entry'], 'actor': 'Bob'}
                    first['facts']['executor'] = other  # A different observation may have its own executor.
                    execution['roles']['coordinator'] = other
                    execution['roles']['executor']['actor'] = 'Alice'
                    if damage == 'execution-wrapped':
                        last['facts']['effect'] = {'episodeId': original['episodeId'],
                            'value': {'confirmedExecutor': other, 'continuity': result}}
                    else:
                        execution['confirmedExecutor'] = other if damage == 'execution-conflict' else {'actor': 'Alice'}
                if damage == 'execution-comparison':
                    result['comparison'] = {'execution': execution}
                else:
                    owner = last['facts']['conditions'] if damage == 'execution-tree' else last['facts']
                    owner['execution'] = execution
            elif damage == 'revision':
                last['facts']['subject']['revision'] = '0' * 40
            elif damage == 'tree':
                result['subject'] = {**original['subject'], 'tree': '0' * 40}
            elif damage == 'earlier':
                first['facts']['subject'] = {**original['subject'], 'tree': '0' * 40}
            elif damage == 'episode':
                last['facts']['conditions']['liveDevelopmentBinding']['episodeId'] = 'other'
            elif damage in ('actor', 'malformed', 'foreign-host', 'earlier-actor'):
                live = last['facts']['conditions']['liveDevelopmentBinding']
                if damage == 'earlier-actor':
                    first['facts']['conditions'] = {'liveDevelopmentBinding': {
                        'episodeId': live['episodeId'], 'actor': {'entry': 'cx-sdk'}}}
                else:
                    live['actor'] = {'actor': {'entry': 'cx-sdk'}, 'malformed': None,
                                     'foreign-host': {'host': 'antigravity'}}[damage]
            elif damage == 'comparison-actor':
                result['comparison'] = {'conditions': {'liveDevelopmentBinding': {
                    'episodeId': original['episodeId'], 'actor': {'entry': 'cx-sdk'}}}}
            elif damage == 'legacy':
                del last['facts']['conditions']['liveDevelopmentBinding']['actor']
            elif damage == 'decision':
                result['conditions'] = {'currentDecisionBinding': {'episodeId': 'other'}}
            elif damage == 'context':
                result['context'] = {'entry': {'value': 'cx-sdk'}}
            elif damage == 'comparison':
                result['comparison'] = {'subject': {'tree': '0' * 40}, 'entry': 'cx-sdk'}
            bind_derived_chain({'sources': item.get('sources', item.get('derivedSourcePins'))}, row)
            del row['currentOutcome']

        matches = ('matching', 'comparison', 'comparison-actor', 'legacy', 'execution-ok', 'execution-comparison',
                   'flat-match', 'flat-comparison', 'execution-same', 'execution-profile-match',
                   'execution-profile-only')
        mismatches = ('execution-other', 'execution-episode', 'execution-tree', 'execution-package',
                      'execution-actor', 'execution-roles', 'flat-executor', 'execution-conflict', 'execution-wrapped',
                      'execution-profile-wrong', 'execution-profile-host', 'execution-profile-foreign')
        for damage in (*matches, 'revision', 'tree', 'earlier', 'episode', 'decision', 'context',
                       'actor', 'malformed', 'foreign-host', 'earlier-actor', *mismatches):
            with self.subTest(original=damage):
                data = copy.deepcopy(report)
                change(data['currentApplicability'][base], damage)
                if damage in matches:
                    replay(data)
                else:
                    with self.assertRaises(ValueError):
                        replay(data)
        for damage in ('entry', 'host', 'definition', 'missing', 'package'):
            with self.subTest(current=damage):
                data = copy.deepcopy(report)
                active = data['currentApplicability'][base]['current']
                if damage in ('host', 'entry'):
                    active['context'][damage]['value'] = 'antigravity' if damage == 'host' else 'cx-sdk'
                elif damage == 'missing':
                    del active['context']
                else:
                    active[damage + 'Sha256'] = '1' * 64
                with self.assertRaises(ValueError):
                    replay(data)
        for damage in (*matches, 'episode', 'revision', 'actor', 'earlier-actor', 'execution-other', 'flat-executor',
                       'execution-conflict', 'execution-profile-wrong'):
            with self.subTest(admission=damage):
                actual = self.fixture.assess(contract, self.mutate(observe, lambda item: change(item, damage)))
                self.assertEqual(actual['acceptedCases'], [base], actual['caseRejections'])
                self.assertEqual(key in actual['currentApplicability'][base]['derivedOutcomes'],
                                 damage in matches)

    @fixtures.with_fixture_history
    def test_unprompted_detection_binds_the_source_separately_on_admission_and_replay(self):
        key = 'a05-unprompted-need-detection'
        current, case, _, observe = self.derived_fixture(
            function_case='v33-autonomous-continuity-live-development-01', selected=key)
        base = case['id']
        packages = {p['id']: p['packageSha256'] for p in current['delivery']['hostProjections']}
        executor = {'entry': case['entry'], 'actor': 'receiver', 'profile': {'model': 'receiver-model'}}
        source = {'entry': case['entry'], 'actor': 'origin', 'profile': {'model': 'origin-model'}}
        remote = {**source, 'profile': {'mode': 'remote'}}
        observer = {'entry': case['entry'], 'actor': 'reviewer', 'profile': {'model': 'review-model'}}
        roles = {'source': source, 'executor': executor, 'observer': observer}

        def retain(item, owner):
            row = item['contemporary']['derivedOutcomes'][0]
            row['chain'][-1]['facts'] = {
                **owner, 'effect': {'continuity': {'unpromptedNeedDetectionObserved': True}}}
            bind_derived_chain({'sources': item.get('sources', item.get('derivedSourcePins'))}, row)

        def assess(owner):
            report = self.fixture.assess(current, self.mutate(observe, lambda item: retain(item, owner)))
            self.assertEqual(report['acceptedCases'], [base], report['caseRejections'])
            return report

        valid = assess({'execution': {'roles': roles}, 'comparison': {'roles': {**roles, 'source': remote}}})
        self.assertIn(key, valid['currentApplicability'][base]['derivedOutcomes'])
        view = {'observedObligations': [key], 'obligationToCase': {key: [base]},
                'caseBindings': valid['caseBindings'], 'subject': valid['currentApplicability'][base]['current']['subject']}
        development._check_case_bindings(current, packages, valid, view, pinned=True)
        episode = case['conditions']['liveDevelopmentBinding']['episodeId']
        consumer = {'entry': case['entry'], 'actor': 'reader', 'profile': {'model': 'reader-model'}}
        for actor in (source, executor):
            live = {'liveDevelopmentBinding': {'episodeId': episode, 'actor': actor}}
            supported = actor == source
            with self.subTest(admission=actor['actor']):
                item = assess({**live, 'execution': {'roles': roles}})['currentApplicability'][base]
                self.assertEqual(key in item['derivedOutcomes'], supported)
                self.assertEqual(key in item.get('unsupportedOutcomes', []), not supported)
            for layout, owner in (
                    ('planned', {'conditions': live, 'expectedRoles': roles}),
                    ('receipt', {**live, 'conditions': {'execution': {'roles': {**roles, 'consumer': consumer}}}})):
                with self.subTest(replay=layout, actor=actor['actor']):
                    data = copy.deepcopy(valid)
                    retain(data['currentApplicability'][base], owner)
                    if supported:
                        development._check_case_bindings(current, packages, data, view, pinned=True)
                    else:
                        with self.assertRaises(ValueError):
                            development._check_case_bindings(current, packages, data, view, pinned=True)
        for name, owner in (
                ('profile', {'execution': {'roles': {**roles, 'source': remote}}}),
                ('flat', {'roles': {**roles, 'source': {**source, 'mode': 'remote'}}}),
                ('planned', {'expectedRoles': {**roles, 'source': remote}}),
                ('source-conflict', {'roles': roles, 'execution': {'roles': {
                    **roles, 'source': {**source, 'model': 'another'}}}}),
                ('conflicting-mode', {'roles': {**roles, 'source': {**remote, 'mode': 'local'}}}),
                ('unknown-mode', {'roles': {**roles, 'source': {**source, 'mode': None}}}),
                ('carrier', {'currentDecisionBinding': {
                    'episodeId': valid['currentApplicability'][base]['original']['episodeId'],
                    'observerCarrier': remote}}),
                ('foreign-observer', {'execution': {'observerEntry': 'cx-sdk', 'roles': roles}}),
                *((role, {'roles': {**roles, role: remote}}) for role in ('observer', 'consumer', 'executor'))):
            with self.subTest(replay=name):
                data = copy.deepcopy(valid)
                retain(data['currentApplicability'][base], owner)
                with self.assertRaises(ValueError):
                    development._check_case_bindings(current, packages, data, view, pinned=True)
            if name in ('profile', 'planned'):
                with self.subTest(admission=name):
                    item = assess(owner)['currentApplicability'][base]
                    self.assertNotIn(key, item['derivedOutcomes'])
                    self.assertIn(key, item['unsupportedOutcomes'])

    def test_ordinary_recovery_still_binds_one_executor_without_preset_execution(self):
        case = fixtures.admission_row(self.fixture.contract, 'cases', 'v33-paused-work-recovery-ordinary-failure-02')
        self.assertNotIn('execution', case['conditions'])
        original = {'episodeId': 'ordinary', 'subject': {'revision': 'a' * 40, 'tree': 'b' * 40},
                    'packageSha256': 'c' * 64, 'recordSha256': 'd' * 64, 'definitionSha256': 'e' * 64}
        result = 'authorizedWorkContinuedWithoutAvoidableUserReminders'
        roles = {'executor': {'actor': 'worker'}, 'source': {'actor': 'other'}}
        for actor, expected in (('worker', True), ('other', admission._FOREIGN_SOURCE)):
            with self.subTest(actor=actor):
                live = {'episodeId': original['episodeId'], 'actor': {'actor': actor}}
                facts = {'conditions': {'liveDevelopmentBinding': live}, 'roles': roles, 'effect': {result: True}}
                self.assertIs(admission._source_outcome(facts, '/effect/' + result, original, case), expected)

    def pinned_graph(self, current, result, key):
        """Recompute both outer pins for a single accepted case, including after edits."""
        packages = {p['id']: p['packageSha256'] for p in current['delivery']['hostProjections']}
        [base] = result['acceptedCases']
        review = result.get('currentApplicability') or result['currentParentApplicability']
        subject = review[base]['current']['subject']
        report, view = fixtures.development_fixtures.ReleaseGraphTests()._observation(
            subject, current['delivery']['version'], packages, [base])
        report.update(productId=current['productId'], evidenceAdmission=result)
        observed = [o['id'] for req in current['acceptance']['admission']['acceptanceRequirements']
                    for o in req['outcomeObligations']
                    if o['id'] not in result['acceptanceRequirements'][req['id']]['missingObligations']]
        view.update(caseBindings=result['caseBindings'], obligationToCase={k: [base] for k in observed},
                    observedObligations=observed, obligationCount=len(observed),
                    candidateEligible=False, progress=result['progress'])
        run = self.fixture.root.parent

        def pin(name, record):
            data = json.dumps(record).encode()
            (run / name).write_bytes(data)
            return hashlib.sha256(data).hexdigest()

        view['reportSha256'] = pin('report.json', report)
        return development.query_release_graph(self.fixture.root, run=run, report_sha256=view['reportSha256'],
                                               readback_sha256=pin('readback.json', view), focus=key)

    @fixtures.with_fixture_history
    def test_independent_successor_cannot_be_the_declared_source(self):
        takeover = 'a05-necessary-independent-takeover'
        base = 'v33-autonomous-continuity-live-development-01'
        current, case, _, observe = self.derived_fixture(
            function_case=base, selected=takeover, graph_subject='candidate')
        source = {'entry': case['entry'], 'actor': 'origin', 'threadId': 'one', 'pid': 10}
        receiver = {**source, 'actor': 'receiver', 'threadId': 'two'}
        packages = {p['id']: p['packageSha256'] for p in current['delivery']['hostProjections']}

        def retain(item, actor, key=takeover):
            row = item['contemporary']['derivedOutcomes'][0]
            row['obligation'] = key
            obligation = next(o for o in fixtures.admission_row(
                current, 'acceptanceRequirements', 'A05')['outcomeObligations'] if o['id'] == key)
            _, facet, _, leaf = obligation['pointer'].split('/')
            row['chain'][-1]['facts'] = {
                'liveDevelopmentBinding': {'episodeId': row['episodeId'], 'actor': source},
                'execution': {'roles': {'source': source, 'executor': actor}},
                facet: {'continuity': {leaf: True}}}
            bind_derived_chain({'sources': item.get('sources', item.get('derivedSourcePins'))}, row)

        def assess(actor, key=takeover):
            result = self.fixture.assess(current, self.mutate(observe, lambda m: retain(m, actor, key)))
            self.assertEqual(result['acceptedCases'], [base], result['caseRejections'])
            return result

        valid = assess(receiver)
        graph = self.pinned_graph(current, valid, takeover)
        self.assertTrue(graph['valid'], graph.get('error'))
        self.assertIn(takeover, valid['currentApplicability'][base]['derivedOutcomes'])
        view = {'observedObligations': [takeover], 'obligationToCase': {takeover: [base]},
                'subject': valid['currentApplicability'][base]['current']['subject'],
                'caseBindings': valid['caseBindings']}
        development._check_case_bindings(current, packages, valid, view, pinned=True)
        for field in ('actor', 'threadId'):
            same = {**receiver, field: source[field], 'pid': 20}
            for key in (takeover, 'a05-post-release-useful-continuation'):
                with self.subTest(admission=key, same=field):
                    report = assess(same, key)
                    self.assertIn(key, report['acceptanceRequirements']['A05']['missingObligations'])
                    self.assertIn(key, report['currentApplicability'][base]['unsupportedOutcomes'])
            changed = copy.deepcopy(valid)
            retain(changed['currentApplicability'][base], same)
            with self.subTest(bindings=field), self.assertRaises(ValueError):
                development._check_case_bindings(current, packages, changed, view, pinned=True)
            with self.subTest(graph=field):
                self.assertFalse(self.pinned_graph(current, changed, takeover)['valid'])
        for key in ('a05-unprompted-need-detection', 'a05-healthy-same-task-continuation'):
            with self.subTest(original=key):
                self.assertIn(key, assess(source, key)['currentApplicability'][base]['derivedOutcomes'])

    @fixtures.with_fixture_history
    def test_independent_handoff_reconciles_split_receipts_on_admission_and_graph_readback(self):
        key = 'a05-necessary-independent-takeover'
        base = 'v33-autonomous-continuity-live-development-01'
        current, case, _, observe = self.derived_fixture(
            function_case=base, selected=key, graph_subject='candidate')
        origin = {'entry': case['entry'], 'actor': 'origin', 'threadId': 'one'}
        receiver = {**origin, 'actor': 'receiver', 'threadId': 'two'}

        def retain(item, actor):
            row = item['contemporary']['derivedOutcomes'][0]
            first, middle, last = row['chain']
            first['facts'] = {'transfer': 'T', 'liveDevelopmentBinding': {
                'episodeId': row['episodeId'], 'actor': origin}}
            middle['facts'] = {'transferId': 'T', 'execution': {
                'confirmedExecutor': {'actor': actor['actor']}}}
            last['facts'] = {'transfer': 'T', 'executor': {'profile': {'threadId': actor['threadId']}},
                             'effect': {'continuity': {'necessaryFreshTakeoverObserved': True}}}
            bind_derived_chain({'sources': item.get('sources', item.get('derivedSourcePins'))}, row)

        def assess(actor):
            report = self.fixture.assess(current, self.mutate(observe, lambda m: retain(m, actor)))
            self.assertEqual(report['acceptedCases'], [base], report['caseRejections'])
            return report

        valid = assess(receiver)
        self.assertIn(key, valid['currentApplicability'][base]['derivedOutcomes'])
        self.assertTrue(self.pinned_graph(current, valid, key)['valid'])
        for field in ('actor', 'threadId'):
            same = {**receiver, field: origin[field]}
            with self.subTest(admission=field):
                report = assess(same)
                self.assertIn(key, report['acceptanceRequirements']['A05']['missingObligations'])
                self.assertIn(key, report['currentApplicability'][base]['unsupportedOutcomes'])
                graph = self.pinned_graph(current, report, key)
                self.assertTrue(graph['valid'], graph.get('error'))
                node = next(n for n in graph['nodes'] if n['id'] == 'obligation:' + key)
                self.assertEqual(node['properties']['state'], 'missing')
            with self.subTest(repin=field):
                changed = copy.deepcopy(valid)
                retain(changed['currentApplicability'][base], same)
                self.assertFalse(self.pinned_graph(current, changed, key)['valid'])

    def test_antigravity_receipts_bind_the_sessions_named_in_the_transfer(self):
        case = fixtures.admission_row(self.fixture.contract, 'cases', 'v33-ag-continuity-01')
        original = {'episodeId': 'one', 'subject': {'revision': 'a' * 40, 'tree': 'b' * 40},
                    'packageSha256': 'c' * 64, 'recordSha256': 'd' * 64, 'definitionSha256': 'e' * 64}
        pointer = '/effect/continuity/necessaryFreshTakeoverObserved'
        transfer = {'id': 'T', 'sourceId': 'source', 'receiverId': 'receiver'}
        for change, expected in (({}, True), ({'receiverId': 'source'}, admission._FOREIGN_SOURCE),
                                 ({'transferId': 'U'}, admission._FOREIGN_SOURCE),
                                 ({'dispatchId': 'D '}, admission._FOREIGN_SOURCE),
                                 ({'targetThreadId': 'another'}, admission._FOREIGN_SOURCE)):
            with self.subTest(change=change):
                facts = {'transfer': transfer, 'effect': {'continuity': {
                    **change, 'necessaryFreshTakeoverObserved': True}}}
                self.assertIs(admission._source_outcome(facts, pointer, original, case), expected)

    @fixtures.with_fixture_history
    def test_takeover_and_later_work_follow_the_same_identified_handoff(self):
        first = 'a05-necessary-independent-takeover'
        later = 'a05-post-release-useful-continuation'
        base = 'v33-autonomous-continuity-live-development-01'
        current, case, _, observe = self.derived_fixture(
            function_case=base, selected=first, graph_subject='candidate')
        obligations = {o['id']: o for o in fixtures.admission_row(
            current, 'acceptanceRequirements', 'A05')['outcomeObligations']}
        origin = {'actor': 'A', 'threadId': '1'}
        receiver = {'actor': 'B', 'threadId': '2'}
        other = {'actor': 'C', 'threadId': '3'}

        def retain(item, successor):
            rows = item['contemporary']['derivedOutcomes']
            sources = item.get('sources', item.get('derivedSourcePins'))
            if len(rows) == 1:
                follow = copy.deepcopy(rows[0])
                follow.update(obligation=later, criterion=obligations[later]['source'])
                # A distinct original observation and interpretation for the later result.
                for node in [*follow['chain'], follow['currentOutcome']]:
                    old = node['source']
                    node['source'] = ref = 'later-' + old
                    sources[ref] = pin = copy.deepcopy(sources[old])
                    pin['sourceRef'] = 'fixture://later/' + old
                follow['currentSources'] = ['actual', follow['currentOutcome']['source']]
                rows.append(follow)
            for row, who in zip(rows, (receiver, successor), strict=True):
                _, facet, _, leaf = obligations[row['obligation']]['pointer'].split('/')
                start, result, extra = row['chain']
                start['facts'] = {'transferId': 'T', 'expectedRoles': {'source': origin, 'executor': {}}}
                link = {'transferId': 'T'} if row['obligation'] == first else {'dispatchId': 'D'}
                result['facts'] = {**link, 'execution': {'roles': {'executor': who}}, facet: {'continuity': {leaf: True}}}
                extra['facts'] = {'confirmed': row['obligation']}
                if row['obligation'] == later:
                    extra['facts'].update(transfer={'id': 'T'}, dispatchId='D')
                bind_derived_chain({'sources': sources}, row)

        def assess(who):
            report = self.fixture.assess(current, self.mutate(observe, lambda item: retain(item, who)))
            self.assertEqual(report['acceptedCases'], [base], report['caseRejections'])
            return report

        valid = assess(receiver)
        self.assertEqual(set(valid['currentApplicability'][base]['derivedOutcomes']), {first, later})
        self.assertTrue(self.pinned_graph(current, valid, later)['valid'])
        invalid = assess(other)
        self.assertEqual(set(invalid['currentApplicability'][base].get('unsupportedOutcomes', [])), {first, later})
        self.assertTrue(self.pinned_graph(current, invalid, later)['valid'])
        changed = copy.deepcopy(valid)
        retain(changed['currentApplicability'][base], other)
        self.assertFalse(self.pinned_graph(current, changed, later)['valid'])

        # Recompute from the retained pins with both endpoint declarations
        # on different paths. No case-wide assumption about who executes.
        summary = {'transferId': 'T', 'sourceThreadId': '1', 'targetThreadId': '2'}
        for name, left, right, successor, blocked in (
                ('same transfer', {'transferId': 'T'}, {'transferId': 'T'}, other, True),
                ('same dispatch', {'dispatchId': 'D'}, {'dispatchId': 'D'}, other, True),
                ('role swap', {'transfer': 'T'}, {'transferId': 'T', 'sourceThreadId': '2'}, {}, True),
                ('unrelated', {'transferId': 'T'}, {'transferId': 'U', 'sourceThreadId': '2'}, other, False),
                ('reused dispatch', {'transferId': 'T', 'dispatchId': 'D'},
                 {'transferId': 'U', 'dispatchId': 'D'}, other, False),
                ('different namespaces', {'transferId': 'T'}, {'dispatchId': 'T'}, other, False),
                ('native source', summary, {'transferId': 'T', 'source': {'threadId': '2'}}, {}, True),
                ('native target', summary, {'transferId': 'T', 'target': {'threadId': '3'}}, {}, True),
                ('adoption', summary, {'transferId': 'T', 'status': 'adopted', 'sourceThreadId': '2'}, {}, False),
                ('restoration', summary, {'transferId': 'T', 'status': 'restored', 'sourceThreadId': '2'}, {}, False),
                ('no link', {}, {}, other, False)):
            with self.subTest(name=name):
                item = copy.deepcopy(valid['currentApplicability'][base])
                rows = item['contemporary']['derivedOutcomes']
                pins = item['derivedSourcePins']
                for row, link, actor in zip(rows, (left, right), (receiver, successor), strict=True):
                    start, result, extra = row['chain']
                    start['facts'] = {'comparison': {'transfer': 'T', 'executor': other}}
                    value = result['facts']
                    facet = 'effect' if row['obligation'] == first else 'poststate'
                    result['facts'] = {facet: value[facet], 'facts': {
                        'conditions': {'execution': {**link, 'confirmedExecutor': actor}}}}
                    extra['facts'] = {'confirmed': row['obligation']}
                    bind_derived_chain({'sources': pins}, row)
                findings = admission.derived_findings(case, obligations, item['original'], rows[::-1], pins)
                self.assertEqual(set(findings['derivedOutcomes']), set() if blocked else {first, later})
                self.assertEqual(set(findings.get('unsupportedOutcomes', [])), {first, later} if blocked else set())

    def test_writer_roles_follow_the_host_and_transfer_phase(self):
        original = {'episodeId': 'one', 'subject': {'revision': 'a' * 40, 'tree': 'b' * 40},
                    'packageSha256': 'c' * 64, 'recordSha256': 'd' * 64, 'definitionSha256': 'e' * 64}
        for base in ('v33-autonomous-continuity-live-development-01', 'v33-ag-continuity-01'):
            case = fixtures.admission_row(self.fixture.contract, 'cases', base)
            for name, source, target, conflict in (
                    ('AG endpoints', {'sourceId': 'one'}, {'receiverId': 'one'}, 'antigravity'),
                    ('coordinator', {'executor': {'threadId': 'two'}}, {'targetThreadId': 'two'}, None),
                    ('business field', {'writerThreadId': 'one'}, {'targetThreadId': 'two'}, None),
                    ('not yet transferred', {'phase': 'target-created', 'writer': 'target'},
                     {'targetThreadId': 'two'}, 'codex'),
                    ('released', {'sourceThreadId': 'one'},
                     {'phase': 'source-subscription-released', 'writerThreadId': 'one'}, 'codex')):
                with self.subTest(host=case['host'], name=name):
                    linked = []
                    for key, leaf, data in (('detect', 'unpromptedNeedDetectionObserved', source),
                                            ('take', 'necessaryFreshTakeoverObserved', target)):
                        receipts = []
                        facts = {**data, 'transferId': 'T', 'effect': {'continuity': {leaf: True}}}
                        admission._source_outcome(facts, '/effect/continuity/' + leaf, original, case, receipts=receipts)
                        linked.extend((key, *r) for r in receipts)
                    self.assertEqual(len(linked), 2)
                    self.assertEqual('take' in admission._conflicting_transfers(linked), case['host'] == conflict)

    def assert_ag_transfer(self, *events, conflict=False):
        case = fixtures.admission_row(self.fixture.contract, 'cases', 'v33-ag-continuity-01')
        original = {'episodeId': 'one', 'subject': {'revision': 'a' * 40, 'tree': 'b' * 40},
                    'packageSha256': 'c' * 64, 'recordSha256': 'd' * 64, 'definitionSha256': 'e' * 64}
        take = '/effect/continuity/necessaryFreshTakeoverObserved'
        use = '/poststate/continuity/postReleaseUsefulContinuationAndSoleWriterVerified'
        rows = [('need', '/effect/continuity/unpromptedNeedDetectionObserved', {'transferId': 'T'}),
                ('other', use, {'transferId': 'U', 'sourceId': 'two', 'receiverId': 'three'}),
                ('take', take, events[0]), *(('use', use, event) for event in events[1:])]
        for reverse in (False, True):
            with self.subTest(reverse=reverse):
                linked = []
                for key, pointer, event in (reversed(rows) if reverse else rows):
                    _, facet, _, leaf = pointer.split('/')
                    facts = {**event, facet: {'continuity': {leaf: True}}}
                    receipts = []
                    admission._source_outcome(facts, pointer, original, case, receipts=receipts)
                    linked.extend((key, *r) for r in receipts)
                self.assertEqual(len(linked), len(rows))
                self.assertEqual(admission._conflicting_transfers(linked), {'take', 'use'} if conflict else set())

    def test_antigravity_dispatch_binds_the_writer_and_release_like_the_transfer(self):
        state = {'taskId': 'task', 'dispatchId': 'D', 'owner': 'two', 'transfer': {
            'id': 'T', 'sourceId': 'one', 'receiverId': 'two', 'phase': 'continued'}}
        for link in ({'dispatchId': 'D'}, {'transferId': 'T'}):
            guard = dict(link, phase='continuing', receiverId='two', owner='two')
            release = dict(link, receiverId='two', stopped=True)
            self.assert_ag_transfer(state, {'receiverGuard': guard}, release)
            self.assert_ag_transfer(state, dict(link, phase='checking', owner=None), dict(link, stopped=True))
            self.assert_ag_transfer(state, dict(link, phase='working'), dict(link, receiverId='two'))
            for event in ({'receiverGuard': dict(guard, owner='one')}, dict(guard, owner=None),
                          dict(link, owner='one', phase='recheck', observedPhase='continued'),
                          dict(link, owner='two', phase='checking-update'),
                          dict(link, owner='one', transfer={'phase': 'working'}),
                          dict(release, stopped=False), dict(release, stopped=1), dict(link, stopped=False)):
                with self.subTest(event=event):
                    self.assert_ag_transfer(state, event, conflict=True)
        # The same task can have a separate dispatch. A task alone is no link.
        self.assert_ag_transfer(state, {'dispatchId': 'E', 'taskId': 'task', 'receiverId': 'one',
                                        'phase': 'working', 'owner': 'one'})
        self.assert_ag_transfer(state, {'transferId': 'T', 'receiverGuard': {
            'taskId': 'task', 'phase': 'working', 'receiverId': 'one', 'owner': 'one'}})

    def test_antigravity_amendment_binds_partial_receipts_and_review_order(self):
        state = {'taskId': 'task', 'sourceId': 'one', 'owner': 'two', 'turnId': 'original',
                 'transfer': {'id': 'T', 'sourceId': 'one', 'receiverId': 'two', 'phase': 'continued'}}
        request = {'turnId': 'edit', 'status': 'reserved', 'request': 'a' * 64}
        reserved = dict(state, revision=12, followup=request)
        reviewed = dict(state, revision=13, followup=dict(request, status='reviewed', answer='b' * 64))
        proof = {'transferId': 'T', 'taskId': 'task', 'turnId': 'edit', 'revision': 12,
                 'stage': 'revised', 'answer': 'b' * 64}
        self.assert_ag_transfer(reserved, proof, reviewed)
        self.assert_ag_transfer(proof, dict(reviewed, revision=16))
        self.assert_ag_transfer(proof, {k: v for k, v in reviewed.items() if k != 'revision'})
        self.assert_ag_transfer(reviewed, {k: v for k, v in proof.items() if k != 'revision'})
        self.assert_ag_transfer(reserved, reviewed, dict(reviewed, revision=16), proof)
        self.assert_ag_transfer(reviewed, dict(reviewed, revision=11), proof, conflict=True)
        self.assert_ag_transfer(state, proof, conflict=True)
        full = dict(proof, sourceId='one', receiverId='two')
        for change in (dict(taskId='other'), dict(turnId='other'), dict(answer='c' * 64), dict(decision='deny')):
            with self.subTest(change=change):
                self.assert_ag_transfer(reviewed, dict(proof, **change), conflict=True)
        for revision in (11, 12, False):
            with self.subTest(revision=revision):
                self.assert_ag_transfer(reserved, full, dict(reviewed, revision=revision), conflict=True)
        self.assert_ag_transfer(reviewed, dict(full, revision=14), conflict=True)
        another = dict(request, turnId='second', request='c' * 64)
        self.assert_ag_transfer(reviewed, full, dict(reserved, revision=14, followup=another),
                                dict(proof, turnId='second', revision=14, answer='d' * 64),
                                dict(reviewed, revision=18, followup=dict(another, status='reviewed', answer='d' * 64)))

    def test_antigravity_guard_review_and_saved_answer_agree_per_stage(self):
        ids = {'taskId': 'task', 'sourceId': 'one', 'turnId': 'origin', 'transferId': 'T', 'receiverId': 'two'}
        transfer = {'id': 'T', 'phase': 'continued', 'sourceId': 'one', 'receiverId': 'two'}
        state = {'taskId': 'task', 'sourceId': 'one', 'turnId': 'origin', 'owner': 'two', 'revision': 11}
        chain = []
        for stage, phase, field, revision in (('check', 'checking', 'checked', 6),
                                               ('next', 'working', 'first', 7),
                                               ('after', 'continuing', 'after', 10)):
            request, answer = digest([stage, 'question']), digest([stage, 'reply'])
            guard = dict(ids, phase=phase, revision=revision, owner=None if stage == 'check' else 'two',
                         request=request)
            review = dict(ids, stage=stage, revision=revision, answer=answer, decision='allow', evidence=field)
            transfer[field] = {'request': request, 'answer': answer, 'evidence': field}
            saved = dict(state, transfer=copy.deepcopy(transfer))
            chain.extend(({'receiverGuard': guard}, review))
            self.assert_ag_transfer(saved, *chain)
            self.assert_ag_transfer(saved, {'transferId': 'T', 'stage': stage, 'answer': answer})
            for wrong in ({'receiverGuard': dict(guard, request='a' * 64)},
                          dict(review, answer='b' * 64), dict(review, decision='deny'),
                          dict(review, evidence='unrelated'),
                          {'transferId': 'T', 'stage': stage, 'answer': 'c' * 64}):
                with self.subTest(stage=stage, wrong=wrong):
                    self.assert_ag_transfer(saved, wrong, conflict=True)
            self.assert_ag_transfer(saved, guard, dict(review, revision=revision + 2), conflict=True)
        # The first read-only request was superseded before it reached review.
        early = dict(chain[0]['receiverGuard'], revision=3, request='a' * 64)
        paused = {'owner': None, 'transfer': {'id': 'T', 'phase': 'recheck', 'observedPhase': 'checking'}}
        refreshed = dict(chain[0]['receiverGuard'], phase='checking-update')
        saved['transfer']['correctedAt'] = 5
        self.assert_ag_transfer(saved, early, paused, refreshed, *chain[1:])
        self.assert_ag_transfer(saved, early, paused)
        self.assert_ag_transfer(saved, early, chain[1])
        self.assert_ag_transfer(saved, {k: v for k, v in chain[1].items() if k != 'revision'})
        self.assert_ag_transfer(saved, dict(saved, transfer=dict(saved['transfer'], correctedAt=4)), conflict=True)
        # Only the second check reaches review. The superseded request
        # can be present or absent in the retained observations.
        for revision in (3, 5, 7):
            with self.subTest(revision=revision):
                old = dict(chain[1], revision=revision)
                self.assert_ag_transfer(saved, old, conflict=True)
                self.assert_ag_transfer(saved, early, old, conflict=True)
                self.assert_ag_transfer(saved, dict(refreshed, revision=revision), conflict=True)
        self.assert_ag_transfer(saved, early, dict(refreshed, request='d' * 64), conflict=True)
        self.assert_ag_transfer(saved, dict(chain[1], verified={'roles': False}), conflict=True)
        self.assert_ag_transfer(saved, {'transferId': 'T', 'dispatchId': 'D'},
                                {'receiverGuard': {'dispatchId': 'D', 'phase': 'continuing', 'request': 'f' * 64}},
                                conflict=True)

    def test_antigravity_correction_proof_binds_the_revised_check(self):
        ids = dict(taskId='task', sourceId='one', receiverId='two', turnId='original', transferId='T')
        first = dict(ids, phase='checking', owner=None, revision=4, authorityRef='grant', request=digest('old'))
        edit = dict(ids, previousRevision=4, revision=5, authorityRef='grant', decision='allow', paused=False,
                    evidence='checked', inputEstimate=dict(tokens=4, remainingTokens=0, sourceRef='basis'))
        check = dict(ids, stage='check', decision='allow', revision=6, answer=digest('new'))
        after = dict(ids, stage='after', decision='allow', revision=9, answer=digest('after'))
        retained = {k: edit[k] for k in ('previousRevision', 'revision', 'evidence', 'inputEstimate')}
        saved = {'revision': 6, 'transfer': {'id': 'T', 'phase': 'checking-update', 'correctionReview': retained}}
        # The corrected guard and the separate correctedAt field can both
        # be absent. A different transfer cannot supply this correction.
        self.assert_ag_transfer(first, edit, check, after)
        self.assert_ag_transfer(first, saved, check, after)
        # A correction may replace the prompt, never the route's grant.
        refreshed = dict(first, phase='checking-update', revision=6, request=digest('updated'))
        working = dict(first, phase='working', revision=7, owner='two', request=digest('work'))
        continuing = dict(working, phase='continuing', revision=9, request=digest('continue'))
        self.assert_ag_transfer(first, edit, {'receiverGuard': refreshed}, check, working, continuing, after)
        # A later grant may supersede a restriction on the first request.
        # It cannot turn a local-only correction into a receiver dispatch.
        local = dict(saved, sourceRequest={'inputReview': {'sourceOnly': True}})
        self.assert_ag_transfer(local, working)
        for change in ({'sourceOnly': True}, {'paused': True}, {'decision': 'deny'},
                       {'authorityRef': 'another'}):
            limited = dict(saved['transfer'], correctionReview=dict(retained, **change))
            with self.subTest(restriction=change):
                self.assert_ag_transfer(first, dict(saved, transfer=limited), working, conflict=True)
        for guard in (refreshed, working, continuing):
            with self.subTest(phase=guard['phase']):
                wrong = dict(guard, authorityRef='another')
                self.assert_ag_transfer(first, edit, {'receiverGuard': wrong}, check, after, conflict=True)
                self.assert_ag_transfer(first, saved, wrong, check, after, conflict=True)
        partial = dict(transferId='T', phase='checking-update', authorityRef='another')
        self.assert_ag_transfer(first, saved, partial, conflict=True)
        self.assert_ag_transfer(edit, check, partial, conflict=True)
        self.assert_ag_transfer(first, saved, dict(partial, transferId='U'))
        self.assert_ag_transfer(first, dict(saved, route={'authorityRef': 'grant'}), check)
        self.assert_ag_transfer(first, dict(saved, route={'authorityRef': 'other'}), check, conflict=True)
        self.assert_ag_transfer(first, dict(edit, evidence=None, authorityRef='other'), check, conflict=True)
        self.assert_ag_transfer(first, dict(edit, transferId='V'), check, after, conflict=True)
        for change in (dict(paused=True), dict(decision='source-only'), dict(revision=4),
                       dict(inputEstimate=dict(edit['inputEstimate'], unit='bytes'))):
            with self.subTest(change=change):
                denied = dict(edit, **change)
                self.assert_ag_transfer(first, denied, conflict=True)
        self.assert_ag_transfer(first, dict(edit, revision=4), edit, check, after)
        for change in (dict(previousRevision=3), dict(authorityRef='another'), dict(receiverId='other')):
            with self.subTest(change=change):
                self.assert_ag_transfer(first, dict(edit, **change), check, after, conflict=True)

    def test_antigravity_retained_answers_follow_their_own_reviews(self):
        link = {'transferId': 'T'}
        snapshot = {'id': 'T', 'phase': 'continued'}
        for stage, key, revision in (('check', 'checked', 6), ('next', 'first', 7), ('after', 'after', 10)):
            proof = dict(link, stage=stage, revision=revision, answer=digest(stage))
            saved = {'transfer': dict(snapshot, **{key: {'answer': digest(stage)}})}
            self.assert_ag_transfer(saved, proof)
            self.assert_ag_transfer(dict(saved, revision=revision + 1), proof, dict(saved, revision=20))
            for wrong in (revision - 1, revision, False, None, 2**53):
                with self.subTest(stage=stage, revision=wrong):
                    self.assert_ag_transfer(dict(saved, revision=wrong), proof, dict(saved, revision=20), conflict=True)
        refreshed = dict(link, phase='checking-update', revision=6, request=digest('latest'))
        review = dict(link, stage='check', revision=6, answer=digest('check'))
        early = dict(link, phase='checking', revision=3, request=digest('earlier'))
        updated = {'transfer': {'id': 'T', 'phase': 'checking-update', 'correctedAt': 5}}
        saved = {'transfer': dict(snapshot, correctedAt=5, checked={'request': refreshed['request']},
                                  first={}, after={})}
        self.assert_ag_transfer(dict(updated, revision=6), early, refreshed, review, dict(saved, revision=11))
        self.assert_ag_transfer(saved, early, {'revision': 4, 'transfer': {'id': 'T', 'phase': 'checking'}})
        self.assert_ag_transfer(saved, {k: v for k, v in early.items() if k != 'revision'}, refreshed)
        self.assert_ag_transfer(saved, early, {k: v for k, v in refreshed.items() if k != 'revision'})
        for wrong in (4, 5, 6, False):
            with self.subTest(snapshot=wrong):
                self.assert_ag_transfer(dict(saved, revision=wrong), refreshed, review, conflict=True)
        self.assert_ag_transfer(dict(updated, revision=5), refreshed, conflict=True)
        self.assert_ag_transfer(dict(saved, revision=6), early, conflict=True)
        for revision in (5, 6, 7):
            with self.subTest(original=revision):
                self.assert_ag_transfer(saved, dict(early, revision=revision), refreshed, review, conflict=True)
        partial = {'receiverGuard': dict(link, phase='checking', revision=3)}
        self.assert_ag_transfer(saved, refreshed, partial)
        self.assert_ag_transfer(saved, refreshed, {'receiverGuard': dict(partial['receiverGuard'], revision=6)},
                                conflict=True)
        self.assert_ag_transfer(saved, refreshed, dict(link, phase='checking-update', request=digest('other')),
                                conflict=True)
        first = dict(link, stage='next', revision=7)
        release = dict(link, stopped=True, revision=8)
        after = dict(link, stage='after', revision=9)
        self.assert_ag_transfer(dict(saved, revision=10), review, first, release, after)
        self.assert_ag_transfer(dict(saved, revision=19), review, first, release, after)
        for earlier, later in ((review, first), (first, release), (release, after)):
            with self.subTest(earlier=earlier, later=later):
                self.assert_ag_transfer(earlier, dict(later, revision=earlier['revision']), conflict=True)
        self.assert_ag_transfer(dict(saved, revision=9), review, conflict=True)

    def test_native_intake_and_guards_reconcile_only_their_own_transfer(self):
        original = {'episodeId': 'one', 'subject': {'revision': 'a' * 40, 'tree': 'b' * 40},
                    'packageSha256': 'c' * 64, 'recordSha256': 'd' * 64, 'definitionSha256': 'e' * 64}

        def conflicts(base, *events):
            case = fixtures.admission_row(self.fixture.contract, 'cases', base)
            linked = []
            for i, event in enumerate(events):
                receipts = []
                facts = dict(event, effect={'continuity': {'necessaryFreshTakeoverObserved': True}})
                admission._source_outcome(facts, '/effect/continuity/necessaryFreshTakeoverObserved',
                                          original, case, receipts=receipts)
                linked.extend((i, *r) for r in receipts)
            self.assertEqual(len(linked), len(events))
            return admission._conflicting_transfers(linked)

        ag = 'v33-ag-continuity-01'
        guard = {'transferId': 'T', 'sourceId': 'one', 'receiverId': 'two', 'phase': 'working', 'owner': 'two'}
        checking = {'receiverGuard': dict(guard, phase='checking-update', owner=None)}
        self.assertFalse(conflicts(ag, checking, guard))
        self.assertEqual(conflicts(ag, checking, {'receiverGuard': dict(guard, owner='one')}), {0, 1})
        self.assertFalse(conflicts(ag, checking, dict(guard, transferId='U', sourceId='two',
                                                      receiverId='other', owner='other')))
        paused = {'owner': None, 'transfer': {'id': 'T', 'phase': 'recheck', 'observedPhase': 'checking'}}
        self.assertFalse(conflicts(ag, checking, paused))
        self.assertEqual(conflicts(ag, checking, dict(paused, owner='two')), {0, 1})
        checked = dict(guard, taskId='task', turnId='origin', revision=7, request='a' * 64)
        earlier = {'receiverGuard': dict(checked, phase='checking', revision=6, request='b' * 64, owner=None)}
        release = {'sourceId': 'one', 'receiverId': 'two', 'transferId': 'T', 'stopped': True,
                   'taskId': 'task', 'turnId': 'origin', 'revision': 8}
        self.assertFalse(conflicts(ag, earlier, checked, release, paused))
        self.assertFalse(conflicts(ag, checked, dict(release, transferId='U', taskId='other', turnId='later')))
        self.assertFalse(conflicts(ag, checked, {'transferId': 'T', 'executor': {'turnId': 'work'}}))
        for field in ('taskId', 'turnId'):
            other = {**release, field: 'different'}
            self.assertEqual(conflicts(ag, other, earlier), {0, 1})
            self.assertEqual(conflicts(ag, checked, other), {0, 1})
            self.assertEqual(conflicts(ag, dict(other, receiverGuard=checked)), {0})
            dispatch = dict(other, dispatchId='D')
            del dispatch['transferId']
            self.assertEqual(conflicts(ag, dispatch, checked, {'transferId': 'T', 'dispatchId': 'D'}), {0, 1, 2})

        # A client may keep the source binding while a later correction
        # goes to the same successor under its own request ID.
        transfer = {'id': 'T', 'sourceId': 'one', 'phase': 'continued', 'receiverId': 'two'}
        request = {'turnId': 'origin', 'originalId': 'initial', 'request': 'c' * 64}
        original_state = {'taskId': 'task', 'sourceId': 'one', 'turnId': 'origin', 'owner': 'two',
                          'transfer': transfer, 'sourceRequest': request, 'revision': 11}
        follow = {'turnId': 'amend', 'status': 'reserved', 'request': 'd' * 64}
        reserved = dict(original_state, revision=12, followup=follow)
        done = dict(original_state, revision=13, followup=dict(follow, status='reviewed', answer='e' * 64))
        decision = {'transferId': 'T', 'taskId': 'task', 'sourceId': 'one', 'receiverId': 'two',
                    'turnId': 'amend', 'stage': 'revised', 'revision': 12, 'answer': 'e' * 64}
        guard_after = dict(checked, phase='revised', turnId='amend', revision=12, request='d' * 64)
        chain = [earlier, checked, release, original_state, reserved, decision, done, {'receiverGuard': guard_after}]
        for events in (chain, chain[::-1], [release, done, decision], [decision, reserved, release],
                       [dict(reserved, receiverGuard=guard_after), release],
                       [dict((k, v) for k, v in dict(decision, dispatchId='D').items() if k != 'transferId'),
                        done, release, {'transferId': 'T', 'dispatchId': 'D'}]):
            self.assertFalse(conflicts(ag, *events))
        for wrong in (dict(decision, turnId='other'), dict(decision, answer='f' * 64),
                      dict(decision, receiverId='other'), dict(decision, sourceId='other'),
                      dict(decision, taskId='other'), dict(decision, stage='after'),
                      dict(decision, stopped=True), dict(decision, turnId=None),
                      dict(decision, revision=14), dict(decision, revision=True),
                      {k: v for k, v in decision.items() if k != 'answer'},
                      {'receiverGuard': {k: v for k, v in guard_after.items() if k != 'owner'}},
                      dict(done, followup=dict(done['followup'], request='e' * 64)),
                      dict(reserved, followup=dict(follow, turnId='moved')),
                      dict(decision, phase='working'), dict(decision, stage='check', phase='revised'),
                      {'receiverGuard': dict(guard_after, owner='one')},
                      {'receiverGuard': dict(guard_after, request='f' * 64)},
                      dict(done, sourceRequest=dict(request, originalId='other')),
                      dict(done, sourceRequest=dict(request, request='f' * 64))):
            with self.subTest(wrong=wrong):
                self.assertEqual(conflicts(ag, *chain, wrong), set(range(len(chain) + 1)))
        # One word cannot move a conflicting original into another turn.
        self.assertEqual(conflicts(ag, release, decision), {0, 1})
        extra = dict(follow, turnId='another', request='f' * 64)
        later = dict(reserved, revision=14, followup=extra)
        self.assertFalse(conflicts(ag, *chain, later, dict(decision, revision=14, turnId='another')))

        cx = 'v33-autonomous-continuity-live-development-01'

        def turn(which):
            return {'threadId': 'two', 'turnId': which}

        cold = {'kind': 'external-target-cold-intake/v1', 'transferId': 'T', 'receipt': turn('intake'),
                'source': {'threadId': 'one'}, 'target': {'threadId': 'two'}}
        intake = dict(turn('intake'), coldBinding=cold)
        state = {'kind': 'external-source-handoff/v1', 'transferId': 'T'}
        envelope = {'receipt': turn('first'), 'intakeReceipt': turn('intake')}
        # Without a supplement the post-release turn has no continuation envelope.
        plain = dict(state, firstContinuation=dict(turn('first'), intakeContinuation=envelope),
                     postReleaseTurn=dict(turn('post'), receipt=turn('post')))
        self.assertFalse(conflicts(cx, cold, intake, plain))
        # An older snapshot lacks output. Two explicit replies for the
        # same transfer and turn must agree, even across separate records.
        reply = dict(state, firstContinuation=dict(turn('first'), output='Hold delivery.'))
        changed = dict(state, firstContinuation=dict(turn('first'), output='Send now.'))
        self.assertFalse(conflicts(cx, plain, reply, copy.deepcopy(reply)))
        self.assertEqual(conflicts(cx, reply, changed), {0, 1})
        self.assertFalse(conflicts(cx, reply, dict(changed, transferId='U')))
        self.assertEqual(conflicts(cx, dict(cold, receipt=turn('first')), plain), {0, 1})
        self.assertEqual(conflicts(cx, dict(intake, threadId='one'), plain), {0, 1})
        self.assertFalse(conflicts(cx, dict(cold, transferId='U', receipt=turn('first')), plain))
        # A prefix captured during intake does not fix the final supplement.
        extras = [dict(turn(name), supplementBinding={'sequence': i, 'previousReceipt': turn(previous),
                                                      'receipt': turn(name)})
                  for i, (previous, name) in enumerate((('intake', 'a'), ('a', 'b')), 1)]
        prefix = dict(state, intake=intake, intakeSupplements=extras[:1])
        latest = dict(envelope, latestSupplementReceipt=turn('b'))
        revised = dict(state, intakeSupplements=extras,
                       firstContinuation=dict(turn('first'), intakeContinuation=latest),
                       postReleaseTurn=dict(plain['postReleaseTurn'],
                                            intakeContinuation=dict(latest, receipt=turn('post'))))
        self.assertFalse(conflicts(cx, prefix, revised))
        # Only the last numbered input and the latest receipt refer to
        # the same native input, even if their observations arrive apart.
        numbered = copy.deepcopy(prefix)
        numbered['intakeSupplements'][0]['supplementBinding']['receipt'].update(itemId='old', inputSha256='a' * 64)
        continuation = dict(state, firstContinuation=dict(turn('first'), intakeContinuation={
            'latestSupplementReceipt': dict(turn('a'), itemId='other', inputSha256='a' * 64)}))
        self.assertEqual(conflicts(cx, continuation, numbered), {0, 1})
        self.assertEqual(conflicts(cx, numbered, continuation), {0, 1})
        self.assertFalse(conflicts(cx, numbered, dict(continuation, transferId='U')))
        self.assertFalse(conflicts(cx, numbered, revised))
        self.assertFalse(conflicts(cx, revised, prefix))
        self.assertEqual(conflicts(cx, prefix, dict(revised, intakeSupplements=extras[:1])), {0, 1})
        repeated = copy.deepcopy(revised)
        first, second = repeated['intakeSupplements']
        first['turnId'] = first['supplementBinding']['receipt']['turnId'] = 'post'
        second['supplementBinding']['previousReceipt']['turnId'] = 'post'
        self.assertEqual(conflicts(cx, repeated), {0})

        # A managed receiver can start the second intake while the first is
        # the only terminal. The singular ID is local until review is over.
        earlier = {'phase': 'context-requested', 'transferId': 'T', 'intakeTurn': turn('a'),
                   'intakeTurns': [turn('a')], 'intakeTerminals': [turn('a')]}
        running = dict(earlier, phase='intake-started', intakeTurn=turn('b'),
                       intakeTurns=[turn('a'), turn('b')])
        done = {'status': 'handed-off', 'transferId': 'T', 'target': {
            'threadId': 'two', 'intakeTurnId': 'b', 'intakeTurnIds': ['a', 'b'], 'continuationTurnId': 'first'}}
        held = {'phase': 'release-held', 'transferId': 'T', 'writerThreadId': 'two',
                'pendingEffect': {'method': 'thread/unsubscribe', 'params': {'threadId': 'one'}},
                'failure': {'code': 'SOURCE_RELEASE_UNVERIFIED'}}
        self.assertFalse(conflicts(cx, earlier, running, held, done))
        for flag in ({'subscriptionRelease': {'threadId': 'one', 'observed': True}},
                     {'sourceSubscriptionReleased': True}):
            self.assertFalse(conflicts(cx, earlier, held, {**done, **flag}))
            self.assertEqual(conflicts(cx, {**held, **flag}, done), {0, 1})
        old = {'state': {'writerThreadId': 'two'}, 'lease': {'writerThreadId': 'two'}}
        for status in ('transferred', 'handed-off', 'finalized', 'already-finalized', 'adopted', 'restored'):
            key = 'releasedRecord' if status == 'handed-off' else 'record'
            wrapper = {'status': status, 'transferId': 'T', key: old}
            with self.subTest(status=status):
                self.assertFalse(conflicts(cx, wrapper, done))
                for snapshot in (held, {'phase': 'release-observed'}, {'pendingEffect': held['pendingEffect']}):
                    self.assertEqual(conflicts(cx, {**wrapper, key: {'state': snapshot}}, done), {0, 1})
                self.assertEqual(conflicts(cx, {**wrapper, key: {'lease': {'writerThreadId': 'one'}}}, done), {0, 1})
        prior = {'decision': 'continue-source', 'sourceThreadId': 'one', 'turnId': 'earlier'}
        session = {'status': 'transferred', 'handoff': done, 'lastTurnId': 'proposed', 'ownerDecision': prior}
        self.assertFalse(conflicts(cx, session, done))
        self.assertFalse(conflicts(cx, earlier, running, done))
        self.assertFalse(conflicts(cx, done, running, earlier))
        self.assertFalse(conflicts(cx, dict(earlier, transferId='U'), done))
        self.assertEqual(conflicts(cx, dict(earlier, intakeTurns=[turn('first')]), done), {0, 1})
        recovered = {'status': 'continuation-reconciled', 'dispatchId': 'D', 'targetThreadId': 'two',
                     'continuationTurnId': 'first', 'writer': 'target', 'lease': {'writerThreadId': 'two'}}
        link = {'transferId': 'T', 'dispatchId': 'D'}
        self.assertFalse(conflicts(cx, done, recovered, link))
        reconciled = {'state': {'phase': 'continuation-reconciled', 'continuationTurn': None,
                                'reconciliation': {'turn': turn('first')}, 'pendingEffect': None}}
        self.assertFalse(conflicts(cx, done, dict(recovered, record=reconciled), link))
        self.assertEqual(conflicts(cx, done, dict(recovered, record={'state': held}), link), {0, 1, 2})
        self.assertEqual(conflicts(cx, done, dict(recovered, sourceReleaseAllowed=True), link), {0, 1, 2})
        self.assertEqual(conflicts(cx, done, dict(recovered, continuationTurnId='b'), link), {0, 1, 2})
        self.assertEqual(conflicts(cx, dict(recovered, lease={'writerThreadId': 'one'}), link, done), {0, 1, 2})

    def handoff_review(self, current, case, observe, receipts):
        """Review each desktop consequence against its own retained native events."""
        criteria = {o['id']: o for o in fixtures.admission_row(
            current, 'acceptanceRequirements', 'A05')['outcomeObligations']}

        def retain(item):
            rows = item['contemporary']['derivedOutcomes']
            template = rows.pop()
            for key, events in receipts.items():
                row = copy.deepcopy(template)
                row.pop('currentOutcome')
                row.update(obligation=key, criterion=criteria[key]['source'], currentSources=['actual'], chain=[])
                _, facet, _, leaf = criteria[key]['pointer'].split('/')
                for i, event in enumerate(events):
                    facts = copy.deepcopy(event)
                    if i == len(events) - 1:
                        facts[facet] = {'continuity': {leaf: True}}
                    ref = f'{key}-{i}'
                    item['sources'][ref] = {'sourceRef': 'fixture://' + ref, 'sha256': digest(facts),
                                            'kind': 'original-final-outcome'}
                    row['chain'].append({'source': ref, 'episodeId': row['episodeId'], 'sequence': i, 'facts': facts})
                rows.append(row)

        report = self.fixture.assess(current, self.mutate(observe, retain))
        self.assertEqual(report['acceptedCases'], [case['id']], report['caseRejections'])
        graph = self.pinned_graph(current, report, 'A05')
        self.assertTrue(graph['valid'], graph.get('error'))
        states = {n['key']: n['properties']['state'] for n in graph['nodes'] if n['key'] in receipts}
        supported = set(report['currentApplicability'][case['id']]['derivedOutcomes'])
        self.assertEqual(states, {k: 'supported' if k in supported else 'missing' for k in receipts})
        return supported, report

    @fixtures.with_fixture_history
    def test_source_detecting_need_constrains_only_the_linked_successor(self):
        base = 'v33-autonomous-continuity-live-development-01'
        need = 'a05-unprompted-need-detection'
        take = 'a05-necessary-independent-takeover'
        use = 'a05-post-release-useful-continuation'
        current, case, _, observe = self.derived_fixture(
            function_case=base, selected=take, graph_subject='candidate')
        origin = {'actor': 'origin', 'threadId': 'original'}
        # The detecting actor or the coordinator making a dispatch need not
        # be the successor. A transfer ID in a comparison is unrelated.
        detection = {'transferId': 'T', 'sourceThreadId': 'original',
                     'execution': {'roles': {'source': origin, 'executor': origin}},
                     'comparison': {'transferId': 'T', 'targetThreadId': 'other'}}
        for label, source, receiver, independent in (
                ('same thread', detection, {'actor': 'new', 'threadId': 'original'}, False),
                ('same actor', detection, {'actor': 'origin', 'threadId': 'fresh'}, False),
                ('different handoff', dict(detection, transferId='U'), origin, True),
                ('new writer', detection, {'actor': 'new', 'threadId': 'fresh'}, True)):
            with self.subTest(label=label):
                receipts = {take: [{'dispatchId': 'D', 'executor': receiver}],
                            use: [{'transferId': 'T', 'targetThreadId': receiver['threadId']}],
                            need: [source, {'transferId': 'T', 'dispatchId': 'D',
                                            'executor': {'actor': 'coordinator'}}]}
                supported, _ = self.handoff_review(current, case, observe, receipts)
                self.assertEqual(supported, set(receipts) if independent else {need})

    @fixtures.with_fixture_history
    def test_retained_writer_matches_its_handoff_phase_and_endpoint(self):
        base = 'v33-autonomous-continuity-live-development-01'
        take = 'a05-necessary-independent-takeover'
        use = 'a05-post-release-useful-continuation'
        current, case, _, observe = self.derived_fixture(
            function_case=base, selected=take, graph_subject='candidate')
        started = {'phase': 'target-created', 'transferId': 'T', 'writer': 'source', 'writerThreadId': 'one',
                   'source': {'threadId': 'one'}, 'target': {'threadId': 'two'}}
        released = dict(started, phase='source-subscription-released', writer='target', writerThreadId='two',
                        expectedLease={'writerThreadId': 'one'}, pendingEffect=None)
        for label, change in (('released', {}), ('stale thread', {'writerThreadId': 'one'}),
                              ('wrong role', {'writer': 'source', 'writerThreadId': 'one'})):
            with self.subTest(label=label):
                receipts = {take: [started, {'transferId': 'T', 'sourceThreadId': 'one', 'targetThreadId': 'two'}],
                            use: [{**released, **change}]}
                supported, _ = self.handoff_review(current, case, observe, receipts)
                self.assertEqual(supported, set() if change else set(receipts))

    def check_completed_handoff(self, host, finished, changes, *, takeover=None):
        codex = host == 'codex'
        base = 'v33-autonomous-continuity-live-development-01' if codex else 'v33-ag-continuity-01'
        prefix = 'a05-' if codex else 'a05-ag-'
        need, take, use = [prefix + suffix for suffix in (
            'unprompted-need-detection', 'necessary-independent-takeover', 'post-release-useful-continuation')]
        current, case, _, observe = self.derived_fixture(
            function_case=base, selected=take, graph_subject='candidate')
        source = {'transferId': 'T', 'sourceThreadId' if codex else 'sourceId': 'one'}
        received = {'transferId': 'T', 'targetThreadId' if codex else 'receiverId': 'two'}
        receipts = {need: [source], take: [received if takeover is None else takeover], use: [finished]}
        supported, report = self.handoff_review(current, case, observe, receipts)
        self.assertEqual(supported, set(receipts))
        criteria = {o['id']: o for o in fixtures.admission_row(
            current, 'acceptanceRequirements', 'A05')['outcomeObligations']}
        for index, (path, value) in enumerate(changes):
            with self.subTest(path=path, value=value):
                changed = copy.deepcopy(report)
                item = changed['currentApplicability'][base]
                rows = item['contemporary']['derivedOutcomes']
                event = next(r for r in rows if r['obligation'] == use)['chain'][0]
                node = event['facts']
                *parts, last = path.split('.')
                for part in parts:
                    node = node[int(part)] if isinstance(node, list) else node[part]
                node[last] = value
                pins = item['derivedSourcePins']
                pins[event['source']]['sha256'] = digest(event['facts'])
                findings = admission.derived_findings(case, criteria, item['original'], rows[::-1], pins)
                self.assertEqual(set(findings['derivedOutcomes']), {need})
                if index == 0:
                    self.assertFalse(self.pinned_graph(current, changed, 'A05')['valid'])
                    bad = {**receipts, use: [event['facts']]}
                    self.assertEqual(self.handoff_review(current, case, observe, bad)[0], {need})

    def check_codex_start(self, event, *, conflict=False, peer=None):
        case = fixtures.admission_row(self.fixture.contract, 'cases', 'v33-autonomous-continuity-live-development-01')
        original = {'episodeId': 'one', 'subject': {'revision': 'a' * 40, 'tree': 'b' * 40},
                    'packageSha256': 'c' * 64, 'recordSha256': 'd' * 64, 'definitionSha256': 'e' * 64}
        source = {'transferId': 'T', 'sourceThreadId': 'one'}
        receiver = {'transferId': 'T', 'targetThreadId': 'two'}
        linked = []
        for key, data, facet, leaf in (
                ('need', source, 'effect', 'unpromptedNeedDetectionObserved'),
                ('take', peer or receiver, 'effect', 'necessaryFreshTakeoverObserved'),
                ('use', event, 'poststate', 'postReleaseUsefulContinuationAndSoleWriterVerified'),
                ('other', dict(receiver, transferId='U'), 'effect', 'necessaryFreshTakeoverObserved')):
            receipts = []
            facts = {**data, facet: {'continuity': {leaf: True}}}
            result = admission._source_outcome(facts, f'/{facet}/continuity/{leaf}', original, case, receipts=receipts)
            if not conflict or key in ('need', 'other'):
                self.assertIs(result, True)
            self.assertEqual(len(receipts), 1)
            linked.append((key, *receipts[0]))
        for order in (linked, linked[::-1]):
            self.assertEqual(admission._conflicting_transfers(order), {'take', 'use'} if conflict else set())

    def test_codex_running_receipts_reconcile_by_native_turn(self):
        state = {'kind': 'external-source-handoff/v1', 'transferId': 'T', 'target': {'threadId': 'two'}}

        def turn(name):
            return {'threadId': 'two', 'turnId': name, 'terminal': 'completed'}

        done = dict(state, phase='completed', intake=turn('read'), intakeSupplements=[turn('update')],
                    firstContinuation=turn('first'), postReleaseTurn=turn('post'))
        for purpose, name in (('intake', 'read'), ('supplement', 'update'),
                              ('first-continuation', 'first'), ('post-release', 'post')):
            start = {'method': 'turn/start', 'request': {'kind': 'native-request', 'method': 'turn/start',
                     'params': {'threadId': 'two'}}, 'response': {'turn': {'id': name, 'status': 'inProgress'}}}
            pending = {'kind': 'native-turn', 'threadId': 'two', 'turnId': name, 'purpose': purpose}
            running = dict(state, phase=purpose + '-running', pendingEffect=pending, lastNativeReceipt=start)
            self.check_codex_start(done, peer=running)
            self.check_codex_start(done, peer=dict(running, lastNativeReceipt={}))
            owner, other = ('source', 'one'), ('target', 'two')
            if purpose in ('first-continuation', 'post-release'):
                owner, other = other, owner
            for phase in (running['phase'], 'held', 'cancelled-held'):
                view = dict(running, phase=phase)
                with self.subTest(phase=phase, purpose=purpose):
                    self.check_codex_start(done, peer=dict(view, writer=owner[0], writerThreadId=owner[1]))
                    self.check_codex_start(done, peer=dict(view, writer=other[0], writerThreadId=other[1]), conflict=True)
                    self.check_codex_start(done, peer=dict(view, writerThreadId=other[1]), conflict=True)
            held = dict(running, phase='held', writer=owner[0], writerThreadId=owner[1])
            self.check_codex_start(done, peer=dict(held, failure=dict(priorPhase=running['phase'])))
            earlier = 'intake-complete' if owner[0] == 'target' else 'first-continuation-complete'
            for assumed in (owner, other):
                with self.subTest(purpose=purpose, priorPhase=earlier, assumed=assumed):
                    self.check_codex_start(done, peer=dict(held, failure=dict(priorPhase=earlier),
                                           writer=assumed[0], writerThreadId=assumed[1]), conflict=True)
            old = dict(start, response={'turn': {'id': 'earlier', 'status': 'failed'}})
            self.check_codex_start(done, peer=dict(running, lastNativeReceipt=old, pendingEffect=dict(
                pending, turnId='earlier')))
            if purpose != 'supplement':
                with self.subTest(shifted=purpose):
                    other = 'first' if name != 'first' else 'post'
                    shifted = dict(start, response={'turn': {'id': other, 'status': 'inProgress'}})
                    self.check_codex_start(done, peer=dict(running, pendingEffect=dict(pending, turnId=other),
                                                          lastNativeReceipt=shifted), conflict=True)
            for fields in ({'status': 'failed'}, {'status': 'interrupted'}, {'error': False},
                           {'id': 'different'}, {'turnId': 'different'}, {'threadId': 'one'}):
                with self.subTest(purpose=purpose, fields=fields):
                    changed = dict(start, response={'turn': {'id': name, **fields}})
                    self.check_codex_start(done, peer=dict(running, lastNativeReceipt=changed), conflict=True)
            for change in ({'terminal': 'failed'}, {'threadId': 'one'}, {'turnId': 'different'},
                           {'purpose': 'post-release' if name != 'post' else 'first-continuation'}):
                with self.subTest(purpose=purpose, change=change):
                    self.check_codex_start(done, peer=dict(running, pendingEffect=dict(pending, **change)), conflict=True)
            failed = dict(start, response={'turn': {'id': name, 'status': 'failed'}})
            # During dispatch the previous receipt can still be in the slot.
            for attempt in ('earlier', name):
                receipt = dict(start, response={'turn': {'id': attempt, 'status': 'failed'}})
                for effect in (start['request'], dict(pending, turnId=attempt)):
                    with self.subTest(purpose=purpose, attempt=attempt, effect=effect):
                        earlier = dict(running, phase='held', pendingEffect=effect, lastNativeReceipt=receipt)
                        self.check_codex_start(done, peer=earlier, conflict=attempt == name)
            stopped = {**pending, 'terminal': 'completed', 'observation': {'terminal': {
                'method': 'turn/completed', 'params': {'threadId': 'two', 'turn': {'id': name, 'status': 'completed'}}}}}
            held = dict(running, phase='held', stoppedTurn=stopped, pendingEffect=dict(pending, terminal='completed'))
            self.check_codex_start(done, peer=held)
            with self.subTest(stopped=purpose, failure='start'):
                self.check_codex_start(done, peer=dict(held, lastNativeReceipt=failed), conflict=True)
            stopped['observation']['terminal']['params']['turn']['status'] = 'interrupted'
            with self.subTest(stopped=purpose, failure='terminal'):
                self.check_codex_start(done, peer=held, conflict=True)
        for phase in ('intake-complete', 'write-policy-transition'):
            with self.subTest(phase=phase):
                self.check_codex_start(done, peer=dict(state, phase=phase, writerThreadId='one'))
                self.check_codex_start(done, peer=dict(state, phase=phase, writerThreadId='two'), conflict=True)
                held = dict(state, phase='held', failure={'priorPhase': phase})
                self.check_codex_start(done, peer=dict(held, writer='source'))
                self.check_codex_start(done, peer=dict(held, writer='target'), conflict=True)

    def test_codex_stopped_turn_cannot_hide_unverified_native_input(self):
        state = dict(kind='external-source-handoff/v1', transferId='T', target={'threadId': 'two'})
        parts = [{'type': 'text', 'text': 'confirm'}]
        expected = hashlib.sha256(json.dumps(parts, separators=(',', ':')).encode()).hexdigest()
        turn = dict(threadId='two', turnId='post')
        message = dict(turn, method='item/completed', itemType='userMessage', itemId='item', inputSha256=expected)
        done = dict(state, phase='completed', postReleaseTurn=dict(turn, terminal='completed',
                    observedAfterRelease=True, receipt=dict(turn, itemId='item', inputSha256=expected)))
        start = {'method': 'turn/start', 'request': {'method': 'turn/start', 'params': {'threadId': 'two',
                 'input': parts}}, 'response': {'turn': {'id': 'post', 'status': 'inProgress'}}}
        pending = dict(turn, kind='native-turn', purpose='post-release', terminal='completed', effectsUnreviewed=True)
        terminal = {'method': 'turn/completed', 'params': {'threadId': 'two',
                    'turn': {'id': 'post', 'status': 'completed'}}}
        held = dict(state, phase='held', lastNativeReceipt=start, pendingEffect=pending)
        changed = dict(message, inputSha256=digest('altered'))
        for observed in ([], [changed], [message, message], [dict(message, itemId=None)]):
            with self.subTest(observed=observed):
                failed = dict(held, pendingEffect=dict(pending, expectedInputSha256=expected, observedInputs=observed))
                self.check_codex_start(done, peer=failed, conflict=True)
                self.check_codex_start(failed, conflict=True)
                other = dict(done, postReleaseTurn=dict(turn, turnId='later', terminal='completed'))
                self.check_codex_start(other, peer=failed)
        for events, conflict in (([], False), ([message], False), ([changed], True)):
            stopped = dict(turn, purpose='post-release', terminal='completed',
                           observation={'terminal': terminal, 'events': events})
            self.check_codex_start(done, peer=dict(held, stoppedTurn=stopped), conflict=conflict)
        observation = dict(terminal=terminal, events=[message], output='Paused')
        received = dict(held, stoppedTurn=dict(stopped, observation=observation))
        self.check_codex_start(done, peer=received)
        for output in ('Paused', 'Sent', ''):
            with self.subTest(output=output):
                reported = dict(done, postReleaseTurn=dict(done['postReleaseTurn'], output=output))
                self.check_codex_start(reported, peer=received, conflict=output != 'Paused')
                self.check_codex_start(reported, peer=dict(received, transferId='U'))
                same = dict(stopped, observation=dict(observation, output=output))
                self.check_codex_start(reported, peer=dict(held, stoppedTurn=same))
        user = dict(type='userMessage', id='item', content=parts)
        for items, conflict in (([], False), ([user], False), ([dict(user, id='other')], True),
                                ([user, user], True)):
            with self.subTest(terminal_items=items):
                raw = dict(terminal, params=dict(threadId='two', turn=dict(terminal['params']['turn'], items=items)))
                snapshot = dict(stopped, observation=dict(observation, terminal=raw))
                self.check_codex_start(done, peer=dict(held, stoppedTurn=snapshot), conflict=conflict)
        rejected = dict(held, failure={'code': 'TARGET_INPUT_UNVERIFIED'})
        running = dict(state, phase='post-release-running', pendingEffect={
            'kind': 'native-turn', 'threadId': 'two', 'turnId': 'later', 'purpose': 'post-release'})
        self.check_codex_start(done, peer=rejected, conflict=True)
        self.check_codex_start(running, peer=rejected, conflict=True)

        # A raw terminal can survive a stop even when only digests
        # are retained on the successful path.
        job = dict(type='commandExecution', id='job', status='completed', exitCode=0)
        answer = dict(type='agentMessage', id='reply', text='Paused')
        items = [user, job, answer]
        events = [dict(message, itemSha256=digest(user)), *(
            dict(turn, method='item/completed', itemType=i['type'], itemId=i['id'], itemSha256=digest(i))
            for i in items[1:])]
        current = dict(done, postReleaseTurn=dict(done['postReleaseTurn'], events=events, output='Paused'))

        def check_raw(raw, *, conflict=False, kind='full', stream=events, result=current):
            view = dict(terminal['params']['turn'], itemsView=kind, items=raw)
            final = dict(terminal, params=dict(terminal['params'], turn=view))
            obs = dict(observation, terminal=final, events=stream)
            self.check_codex_start(result, peer=dict(held, stoppedTurn=dict(stopped, observation=obs)), conflict=conflict)

        check_raw(items)
        check_raw([dict(user, content=[dict(parts[0], text_elements=[], textElements=[])]), job, answer])
        check_raw([answer], kind='summary')
        with self.subTest(view='summary'):
            check_raw([answer, job], kind='summary', conflict=True)
        failed = dict(job, status='failed', exitCode=2)
        for raw in (items[:-1], items[::-1], [user, job, dict(answer, text='Sent')], [user, failed, answer]):
            with self.subTest(raw=raw):
                check_raw(raw, conflict=True)
                check_raw(raw, stream=[], conflict=True)
        check_raw([user, failed, answer], stream=[], result=dict(done, postReleaseTurn=dict(
            done['postReleaseTurn'], itemsView='full', terminalItems=list(map(digest, items)))), conflict=True)
        for change in (dict(threadId='elsewhere'), dict(turnId='another'), dict(method='item/started'),
                       dict(itemId='elsewhere'), dict(itemType='agentMessage')):
            with self.subTest(displaced=change):
                check_raw(items, stream=[events[0], dict(events[1], **change), events[2]], conflict=True)
        check_raw([user, job, dict(answer, text='Sent')], stream=[], result=done, conflict=True)
        # A partial stream does not establish order for the whole turn.
        # An identified item in it is still bound to its own result.
        check_raw(items, stream=events[1:], result=done)
        check_raw([user, failed, answer], stream=events[1:], result=done, conflict=True)

    def test_codex_writer_must_agree_with_each_retained_stage(self):
        completed = dict(transferId='T', status='handed-off', target={'threadId': 'two'})
        for phase in ('proposal-preparing', 'proposal-response-pending', 'proposal-response-observed',
                      'failed-source-reconciled'):
            with self.subTest(phase=phase):
                state = dict(transferId='T', phase=phase, source={'threadId': 'one'})
                self.check_codex_start(completed, peer=dict(state, writer='source', writerThreadId='one'))
                self.check_codex_start(completed, peer=dict(state, writer='target', writerThreadId='two'), conflict=True)
        observed = dict(transferId='T', phase='proposal-response-observed', writer='source', writerThreadId='one')
        terminal = dict(threadId='one', turnId='original', status='completed')
        for who in ('one', 'two'):
            proposal = dict(current=dict(writerThreadId=who), sourceTerminal=terminal)
            self.check_codex_start(completed, peer=dict(observed, proposal=proposal), conflict=who != 'one')
        for transferred in (True, False):
            right, wrong = ('target', 'source') if transferred else ('source', 'target')
            for phase in ('held', 'reconciliation-required'):
                state = dict(transferId='T', phase=phase, failure=dict(writerTransferred=transferred))
                with self.subTest(transferred=transferred, phase=phase):
                    self.check_codex_start(completed, peer=dict(state, writer=right))
                    self.check_codex_start(completed, peer=dict(state, writer=wrong), conflict=True)

    def test_codex_reading_intakes_keep_their_local_ordinal(self):
        def read(name):
            return {'threadId': 'two', 'turnId': name, 'input': name, 'inputDigest': digest(name)}

        first, latest = read('read'), read('latest')
        done = {'status': 'handed-off', 'transferId': 'T', 'target': {
            'threadId': 'two', 'intakeTurnId': 'latest', 'intakeTurnIds': ['read', 'latest']}}
        for phase in ('starting-intake', 'intake-started', 'checking-acceptance', 'context-requested'):
            prefix = {'transferId': 'T', 'phase': phase, 'intakeTurns': [first],
                      'intakeTurn': {'threadId': 'two', 'id': 'read', 'status': 'inProgress'}}
            self.check_codex_start(done, peer=prefix)
            self.check_codex_start(done, peer=dict(prefix, intakeTurn=None))
            for change in ({'intakeTurn': {'id': 'latest'}}, {'intakeTurn': dict(first, id='latest')},
                           {'intakeTurns': [dict(first, id='latest')]}, {'intakeTurn': dict(first, status='failed')},
                           {'intakeTurns': [dict(first, status='interrupted')]}, {'intakeTurns': [dict(first, error={})]},
                           {'intakeTurns': [dict(first, input='changed')]},
                           {'intakeTerminals': [dict(first, id='latest', status='completed')]},
                           {'intakeTurns': [], 'intakeTurn': {'id': 'read', 'status': 'failed'}}):
                with self.subTest(phase=phase, change=change):
                    self.check_codex_start(done, peer={**prefix, **change}, conflict=True)
        running = dict(prefix, phase='intake-started', intakeTurns=[first, latest], intakeTurn=latest,
                       intakeTerminals=[{'threadId': 'two', 'turnId': 'read', 'status': 'completed'}])
        self.check_codex_start(done, peer=running)
        self.check_codex_start(done, peer=dict(running, intakeTurn={'id': 'latest', 'error': {}}), conflict=True)
        self.check_codex_start(done, peer=dict(prefix, intakeTurns=[], intakeTurn={'id': 'old', 'status': 'failed'}))
        old = dict(read('old'), status='failed')
        self.check_codex_start(dict(done, releasedRecord={'state': {
            'phase': 'source-subscription-released', 'intakeTurns': [first, latest]}}),
            peer=dict(prefix, intakeTurns=[old], intakeTurn=old))

    def test_codex_managed_verifier_and_recovery_retain_the_reviewed_turn(self):
        def turn(name):
            return {'threadId': 'two', 'turnId': name}

        def terminal(name):
            return {'method': 'turn/completed', 'params': {'threadId': 'two',
                    'turn': {'id': name, 'status': 'completed'}}}

        reads = [dict(turn(name), input=name, inputDigest=digest(name)) for name in ('one', 'two')]
        ledger = {'phase': 'checking-acceptance', 'transferId': 'T', 'intakeTurns': reads[:1],
                  'intakeTurn': turn('one'), 'intakeTerminals': [dict(turn('one'), status='completed')]}
        accepted = {'ledger': ledger, 'intakeTurns': reads[:1], 'intakeTerminals': ledger['intakeTerminals'],
                    'intakeTurn': {'threadId': 'two', 'id': 'one'}, 'intakeTerminal': terminal('one')}
        revision = {'intakeTurnId': 'two', 'intakeDigest': digest('two'), 'inputDigest': digest('revised')}
        pending = {'method': 'turn/start', 'params': {'threadId': 'two', 'input': [{'type': 'text', 'text': 'revised'}]}}
        recovery = {'kind': 'first-continuation', 'originalPendingEffect': pending,
                    'turn': dict(turn('work'), status='completed')}
        done = {'transferId': 'T', 'phase': 'continuation-reconciled', 'intakeTurns': reads,
                'intakeTurn': turn('two'), 'continuationRevision': revision, 'reconciliation': recovery}
        continued = {'ledger': dict(ledger, phase='continuation-started', intakeTurns=reads,
                                    intakeTerminals=[dict(turn(name), status='completed') for name in ('one', 'two')],
                                    intakeTurn=turn('two'), continuationTurn=turn('work')),
                     'continuationTurn': {'threadId': 'two', 'id': 'work'}, 'continuationTerminal': terminal('work')}
        self.check_codex_start(done, peer=accepted)
        self.check_codex_start(done, peer=continued)
        for changed in (dict(accepted, intakeTurn={'id': 'two'}), dict(accepted, intakeTerminal=terminal('two')),
                        dict(accepted, ledger=dict(ledger, intakeTurn=dict(turn('one'), status='failed'))),
                        dict(continued, continuationTerminal=terminal('other')),
                        dict(continued, continuationTurn={'id': 'work', 'turnId': 'other'}),
                        dict(done, continuationRevision=dict(revision, intakeDigest=digest('one'))),
                        dict(done, continuationRevision=dict(revision, inputDigest=digest('old'))),
                        dict(done, reconciliation=dict(recovery, turn=dict(turn('work'), id='other')))):
            with self.subTest(change=changed):
                self.check_codex_start(changed, conflict=True)

    def test_codex_dispatched_inputs_match_receipts_and_reviewed_text(self):
        state = {'kind': 'external-source-handoff/v1', 'transferId': 'T'}

        def request(name, prose):
            parts = [{'type': 'text', 'text': 'Scope'}, {'type': 'text', 'text': prose}]
            if name == 'first':
                parts.insert(0, {'type': 'skill', 'name': 'review', 'path': 'skills/review/SKILL.md'})
            # The native sender hashes a normalized input in wire order.
            wire = json.dumps(parts, ensure_ascii=False, separators=(',', ':')).encode()
            receipt = {'threadId': 'two', 'turnId': name, 'inputSha256': hashlib.sha256(wire).hexdigest()}
            parts[-1] = {'text': prose, 'textElements': [], 'type': 'text'}
            start = {'method': 'turn/start', 'request': {'method': 'turn/start', 'params': {
                'threadId': 'two', 'input': parts}}, 'response': {'turn': {'id': name, 'status': 'inProgress'}}}
            return start, receipt

        read, supplement = request('extra', 'Recheck')
        work, first = request('first', 'Change "A"')
        first['itemId'] = 'original'
        post, after = request('post', 'Confirm\nreceipt')
        review = {'supplementSha256': supplement['inputSha256'], 'continuationSha256': digest('Change "A"'),
                  'postReleaseSha256': digest('Confirm\nreceipt')}
        done = dict(state, phase='completed', priorNative={'intakeReceipt': read}, lastNativeReceipt=post,
                    workReview=review, intakeSupplements=[{'turnId': 'extra', 'supplementBinding': {
                        'inputSha256': digest('Recheck'), 'receipt': supplement}}],
                    firstContinuation={'turnId': 'first', 'intakeContinuation': {
                        'receipt': first, 'latestSupplementReceipt': supplement}},
                    postReleaseTurn={'turnId': 'post', 'receipt': after})
        peer = dict(state, phase='first-continuation-running', lastNativeReceipt=work, pendingEffect={
            'kind': 'native-turn', 'turnId': 'first', 'threadId': 'two', 'purpose': 'first-continuation'})
        self.check_codex_start(done, peer=peer)
        self.check_codex_start(done, peer=dict(state, workReview=review))
        # Input can be visible on the RPC response before item/completed.
        # An empty summary and an omitted item ID make no competing claim.
        parts = copy.deepcopy(work['request']['params']['input'])
        parts[-1] = dict(type='text', text='Change "A"', text_elements=[])
        user = dict(type='userMessage', id='original', content=parts)
        pause = dict(type='userMessage', id='stop', content=[dict(type='text', text='Pause')])
        for items, conflict in (([], False), ([user], False), ([dict(type='userMessage', content=parts)], False),
                                ([user, pause], True), ([pause], True), ([dict(user, id='other')], True),
                                ([dict(user, content=parts[1:])], True), (None, True)):
            with self.subTest(opening=items):
                start = dict(work, response={'turn': dict(work['response']['turn'], items=items)})
                self.check_codex_start(done, peer=dict(peer, lastNativeReceipt=start), conflict=conflict)
        # Losing the turn ID prevents a cross-turn join, but the response
        # must still agree with its own request.
        for items, conflict in (([user], False), ([user, pause], True), ([pause], True)):
            with self.subTest(anonymous=items):
                partial = dict(work, response={'turn': {'items': items}})
                self.check_codex_start(done, peer=dict(state, phase='held', lastNativeReceipt=partial),
                                       conflict=conflict)
        for receipt, key in ((read, 'priorNative'), (post, 'lastNativeReceipt')):
            start = dict(receipt, response={'turn': dict(receipt['response']['turn'], items=[pause])})
            changed = dict(done, **{key: {'intakeReceipt': start} if key == 'priorNative' else start})
            self.check_codex_start(changed, conflict=True)
        with self.subTest(partial='review before completion'):
            self.check_codex_start(dict(state, workReview={'continuationSha256': digest('other')}),
                                   peer=peer, conflict=True)
        # A partial start and a partial review can identify only the
        # final supplement, even when neither retained the native turn ID.
        no_id = dict(read, response={})
        self.check_codex_start(dict(state, priorNative={'intakeReceipt': no_id}), peer=dict(state, workReview=review))
        with self.subTest(partial='final supplement'):
            self.check_codex_start(dict(state, priorNative={'intakeReceipt': no_id}),
                                   peer=dict(state, workReview={'supplementSha256': digest('other')}), conflict=True)
        # An input hash alone can establish that a supplement followed
        # intake without identifying the supplement's native turn.
        for evidence in ({'workReview': review}, {'firstContinuation': {'intakeContinuation': {
                'latestSupplementReceipt': {'inputSha256': supplement['inputSha256']}}}}):
            truncated = dict(state, intake={'turnId': 'initial'}, **evidence)
            for name in ('initial', 'extra'):
                with self.subTest(partial=evidence, name=name):
                    last = dict(read, response={'turn': {'id': name}})
                    self.check_codex_start(truncated, peer=dict(state, priorNative={'intakeReceipt': last}),
                                           conflict=name == 'initial')
        for field in ('continuationSha256', 'postReleaseSha256'):
            changed = dict(state, workReview={field: digest('changed')})
            with self.subTest(field=field):
                self.check_codex_start(done, peer=changed, conflict=True)
                self.check_codex_start(dict(done, workReview=changed['workReview']), peer=peer, conflict=True)
                self.check_codex_start(done, peer=dict(changed, transferId='U'))
        for source, start in (('prior', read), ('work', work), ('post', post)):
            for index in (0, -1):
                changed = copy.deepcopy(start)
                part = changed['request']['params']['input'][index]
                part['path' if part['type'] == 'skill' else 'text'] = 'changed'
                with self.subTest(source=source, index=index):
                    retained = dict(state, priorNative={'intakeReceipt': changed}) if source == 'prior' else (
                        dict(peer, lastNativeReceipt=changed) if source == 'work' else
                        dict(state, phase='post-release-complete', lastNativeReceipt=changed))
                    self.check_codex_start(done, peer=retained, conflict=True)

    def test_codex_external_start_belongs_to_the_last_read_only_turn(self):
        def turn(name):
            return {'threadId': 'two', 'turnId': name}

        def start(name, **fields):
            return {'method': 'turn/start', 'request': {'method': 'turn/start', 'params': {'threadId': 'two'}},
                    'response': {'turn': {'id': name, **fields}}}

        state = {'kind': 'external-source-handoff/v1', 'transferId': 'T', 'phase': 'completed',
                 'intake': turn('read'), 'firstContinuation': turn('first'), 'postReleaseTurn': turn('post'),
                 'lastNativeReceipt': start('post', status='inProgress')}
        state['firstContinuation']['events'] = [
            {**turn('first'), 'method': 'item/completed', 'itemType': 'commandExecution', 'status': 'failed'}]
        for ids in ([], ['update', 'latest']):
            last = ids[-1] if ids else 'read'
            record = dict(state, intakeSupplements=[turn(name) for name in ids])
            if ids:
                record['firstContinuation'] = dict(state['firstContinuation'], intakeContinuation={
                    'intakeReceipt': turn('read'), 'latestSupplementReceipt': turn(last)})
            for fields in ({}, {'status': 'inProgress'}, {'status': 'completed', 'error': None}):
                self.check_codex_start(dict(record, priorNative={'intakeReceipt': start(last, **fields)}))
            wrong = start(last)
            wrong['request']['params']['threadId'] = 'one'
            other = start(last)
            other['response']['threadId'] = 'one'
            for receipt in (wrong, other, dict(start(last), method='thread/resume'),
                            dict(start(last), request={'method': 'thread/start'}),
                            start(last, status='failed'), start(last, status='interrupted'),
                            start(last, threadId='one'), start(last, error={}),
                            start(last, status='inProgress', error=False),
                            start('first'), start('post'), start('update'), start('read' if ids else 'unknown')):
                with self.subTest(ids=ids, receipt=receipt):
                    self.check_codex_start(dict(record, priorNative={'intakeReceipt': receipt}), conflict=True)
            # A retained start can arrive without its envelope or the numbered observations.
            for name in (last, 'first', 'other'):
                partial = {'kind': state['kind'], 'transferId': 'T', 'priorNative': {'intakeReceipt': start(name)}}
                with self.subTest(ids=ids, partial=name):
                    self.check_codex_start(partial, peer=record, conflict=name != last)
        # Earlier reads can precede further supplements. A newer request can still be pending.
        prefix = {'kind': state['kind'], 'transferId': 'T', 'phase': 'awaiting-intake-review',
                  'intake': turn('read'), 'intakeSupplements': [turn('update')], 'lastNativeReceipt': start('update')}
        self.check_codex_start(prefix, peer=record)
        self.check_codex_start(dict(prefix, phase='supplement-running', lastNativeReceipt=start('latest')), peer=record)
        self.check_codex_start(dict(prefix, pendingEffect={'method': 'turn/start'},
                                    lastNativeReceipt=start('latest')), peer=record)
        # A prefix need not include the final read. It can still disprove
        # using a turn that another supplement has already followed.
        for name in ('read', 'update', 'latest'):
            partial = {'kind': state['kind'], 'transferId': 'T', 'priorNative': {'intakeReceipt': start(name)}}
            with self.subTest(prefix=name):
                self.check_codex_start(partial, peer=prefix, conflict=name == 'read')
        for phase, name in (('awaiting-intake-review', 'update'), ('awaiting-release-review', 'first'),
                            ('post-release-complete', 'post')):
            for status in ('inProgress', 'failed'):
                with self.subTest(phase=phase, status=status):
                    snapshot = dict(prefix, phase=phase, lastNativeReceipt=start(name, status=status))
                    self.check_codex_start(snapshot, peer=record, conflict=status == 'failed')

    def test_codex_work_review_names_the_final_native_supplement(self):
        def extra(index):
            # The same prose dispatched again has a distinct native receipt.
            receipt = {'turnId': str(index), 'inputSha256': digest(['dispatch', index])}
            return {'turnId': str(index), 'supplementBinding': {
                'sequence': index, 'inputSha256': digest('same prose'), 'receipt': receipt}}

        state = {'kind': 'external-source-handoff/v1', 'transferId': 'T'}
        rows = [extra(1), extra(2)]
        earlier, latest = [row['supplementBinding']['receipt'] for row in rows]
        prefix = dict(state, phase='awaiting-intake-review', intakeSupplements=rows[:1])
        envelope = dict(state, firstContinuation={'intakeContinuation': {'latestSupplementReceipt': latest}})
        reviewed = dict(state, phase='writer-transferred', workReview={'supplementSha256': latest['inputSha256']})
        self.check_codex_start(reviewed, peer=prefix)
        self.check_codex_start(dict(reviewed, intakeSupplements=rows), peer=prefix)
        self.check_codex_start(reviewed, peer=envelope)
        self.check_codex_start(dict(state, workReview={}), peer=envelope)
        partial = copy.deepcopy(rows)
        del partial[-1]['turnId'], partial[-1]['supplementBinding']['receipt']['turnId']
        self.check_codex_start(dict(reviewed, intakeSupplements=partial))
        for stale in (earlier['inputSha256'], digest('same prose'), None):
            with self.subTest(stale=stale):
                wrong = dict(reviewed, workReview={'supplementSha256': stale})
                self.check_codex_start(wrong, peer=envelope, conflict=True)
                self.check_codex_start(dict(wrong, intakeSupplements=rows), conflict=True)
                self.check_codex_start(dict(wrong, intakeSupplements=partial), conflict=True)

    def test_codex_managed_starts_match_the_verified_continuation(self):
        target = {'threadId': 'two', 'turnId': 'first'}
        attempt = {'kind': 'verified-continuation-release', 'continuationTurn': target,
                   'continuationTerminal': {'params': {'threadId': 'two', 'turn': {'id': 'first', 'status': 'completed'}}}}
        state = {'phase': 'source-subscription-released', 'transferId': 'T',
                 'continuationTurn': target, 'normalReleaseAttempt': attempt}
        for fields in ({}, {'status': 'inProgress'}, {'status': 'completed'}, {'status': 'failed'},
                       {'status': 'interrupted'}, {'status': 'inProgress', 'error': {}}, {'error': False}):
            current = dict(target, **fields)
            for change in ({'continuationTurn': current},
                           {'normalReleaseAttempt': dict(attempt, continuationTurn=current)}):
                with self.subTest(change=change):
                    result = {'status': 'handed-off', 'transferId': 'T', 'releasedRecord': {'state': {**state, **change}}}
                    rejected = 'error' in fields or fields.get('status') in ('failed', 'interrupted')
                    self.check_codex_start(result, conflict=rejected)
        reads = [dict(target, turnId=name) for name in ('read', 'latest')]
        self.check_codex_start(dict(state, intakeTurns=reads, intakeTurn=reads[-1]))
        for change in ({'intakeTurns': [dict(reads[0], status='failed'), reads[1]]},
                       {'intakeTurn': dict(reads[1], status='interrupted')},
                       {'continuationTurn': {'threadId': 'two', 'id': 'different'}}):
            with self.subTest(change=change):
                self.check_codex_start(dict(state, **change), conflict=True)
        # Only the independent recovery established the previously unknown result.
        recovered = {'phase': 'continuation-reconciled', 'transferId': 'T', 'continuationTurn': None,
                     'reconciliation': {'kind': 'first-continuation', 'turn': dict(target, status='completed'),
                                        'originalFailure': {'status': 'failed', 'error': {}}}}
        self.check_codex_start(recovered)

    @fixtures.with_fixture_history
    def test_completed_external_turns_belong_to_the_new_writer(self):
        def received(which):
            return {'threadId': 'two', 'turnId': which, 'itemId': 'input-' + which, 'inputSha256': digest(which)}

        def turn(which, after):
            receipt = received(which)
            event = {**receipt, 'method': 'item/completed', 'itemType': 'userMessage'}
            continuation = {'intakeReceipt': received('intake'),
                            'latestSupplementReceipt': received('supplement'),
                            'receipt': dict(receipt)}
            if not after:
                continuation['writerAssignment'] = {'kind': 'external-target-writer-assignment/v1',
                                                     'threadId': 'two', 'operationId': 'T'}
            return {**receipt, 'observedAfterRelease': after, 'events': [event], 'terminal': 'completed',
                    'intakeContinuation': continuation, **({'receipt': receipt} if after else {})}

        record = {'kind': 'external-source-handoff/v1', 'phase': 'completed', 'settled': True,
                  'transferId': 'T', 'source': {'threadId': 'one'}, 'target': {'threadId': 'two'},
                  'writer': 'target', 'writerThreadId': 'two',
                  'release': {'kind': 'cooperative-duty-release', 'sourceThreadId': 'one'},
                  'firstContinuation': turn('first', False), 'postReleaseTurn': turn('post', True)}
        # These are the retained observations that supplied the continuation
        # envelopes. The source call has its own turn outside the receiver.
        intake = record['intake'] = turn('intake', False)
        del intake['intakeContinuation']
        previous = received('intake')
        intake['coldBinding'] = {'kind': 'external-target-cold-intake/v1', 'transferId': 'T',
                                 'source': {'threadId': 'one', 'turnId': 'source-call'},
                                 'target': {'threadId': 'two'}, 'receipt': previous}
        record['intakeSupplements'] = []
        for sequence, name in enumerate(('extra', 'supplement'), 1):
            supplement = turn(name, False)
            del supplement['intakeContinuation']
            receipt = received(name)
            supplement['supplementBinding'] = {'sequence': sequence, 'previousReceipt': dict(previous),
                                               'inputSha256': digest('original-' + name), 'receipt': receipt}
            record['intakeSupplements'].append(supplement)
            previous = receipt
        # A summary can omit the input. The first continuation has a
        # full terminal, while post-release work can deliver a file silently.
        for row, view in ((intake, 'summary'), (record['firstContinuation'], 'full')):
            turn_id = row['turnId']
            items = [digest([turn_id, kind]) for kind in ('input', 'reply')]
            row['events'][0]['itemSha256'] = items[0]
            row['events'].append({'itemType': 'agentMessage', 'itemId': 'output-' + turn_id,
                                  'method': 'item/completed', 'threadId': 'two', 'turnId': turn_id,
                                  'itemSha256': items[1]})
            row.update(output='Confirmed ' + turn_id, itemsView=view,
                       terminalItems=items if view == 'full' else items[1:])
        record['postReleaseTurn']['output'] = ''
        full = record['firstContinuation']['terminalItems']
        record['lastNativeReceipt'] = {
            'method': 'turn/start', 'request': {'method': 'turn/start', 'params': {'threadId': 'two'}},
            'response': {'turn': {'id': 'post', 'status': 'inProgress'}}}
        record['priorNative'] = {'intakeReceipt': {'method': 'turn/start', 'response': {
            'turn': {'id': 'supplement', 'status': 'completed', 'error': None}}}}
        self.check_completed_handoff('codex', record, (
            ('lastNativeReceipt.response.turn.status', 'interrupted'),
            ('priorNative.intakeReceipt.response.turn.error', {}),
            ('postReleaseTurn.error', {}), ('firstContinuation.error', {'message': 'failed'}),
            ('intake.error', {}), ('intakeSupplements.1.error', False),
            ('lastNativeReceipt.response.turn', {'id': 'post', 'status': 'completed', 'error': {}}),
            ('lastNativeReceipt.response.turn.id', 'first'),
            ('lastNativeReceipt.request.params.threadId', 'one'),
            ('intake.events', [intake['events'][0], *intake['events']]),
            ('intake.terminalItems', [digest('different reply')]),
            ('intake.itemsView', 'full'),
            ('intake.terminalItems', [e['itemSha256'] for e in reversed(intake['events'])]),
            ('firstContinuation.terminalItems', full[1:]),
            ('firstContinuation.events.1.itemSha256', digest('changed reply')),
            ('firstContinuation.output', ' \t\n'),
            ('firstContinuation.intakeContinuation.latestSupplementReceipt.itemId', 'other'),
            ('postReleaseTurn.intakeContinuation.latestSupplementReceipt.inputSha256', 'a' * 64),
            ('intakeSupplements.1.supplementBinding.receipt.inputSha256', 'b' * 64),
            ('intakeSupplements.1.supplementBinding.previousReceipt.itemId', 'other'),
            ('intakeSupplements.0.events.0.inputSha256', 'c' * 64),
            ('intake.coldBinding.receipt.itemId', 'other'),
            ('firstContinuation.intakeContinuation.receipt.inputSha256', 'd' * 64),
            ('postReleaseTurn.receipt.itemId', 'other'), ('postReleaseTurn.events.0.itemId', 'other'),
            ('postReleaseTurn.intakeContinuation.receipt.inputSha256', 'e' * 64),
            ('intake.terminal', 'failed'), ('intakeSupplements.0.terminal', 'interrupted'),
            ('intakeSupplements.1.terminal', None), ('firstContinuation.terminal', 'failed'),
            ('postReleaseTurn.terminal', 'interrupted'),
            ('intake.coldBinding.target.threadId', 'one'), ('intake.coldBinding.source.threadId', 'two'),
            ('intake.coldBinding.transferId', 'U'), ('intake.coldBinding.receipt.turnId', 'first'),
            ('intake.threadId', 'one'), ('intake.turnId', 'post'), ('intake.observedAfterRelease', True),
            ('intake.events.0.threadId', 'one'), ('intakeSupplements.0.threadId', 'one'),
            ('intakeSupplements.0.supplementBinding.receipt.turnId', 'post'),
            ('intakeSupplements.1.supplementBinding.previousReceipt.turnId', 'intake'),
            ('intakeSupplements.1.supplementBinding.sequence', 1),
            ('intakeSupplements.1.events.0.turnId', 'extra'),
            ('writer', 'source'), ('writerThreadId', None), ('release.sourceThreadId', 'two'),
            ('firstContinuation.threadId', 'one'), ('postReleaseTurn.threadId', 'one'),
            ('postReleaseTurn.observedAfterRelease', False), ('postReleaseTurn.receipt.threadId', 'one'),
            ('postReleaseTurn.receipt.turnId', 'other'),
            ('firstContinuation.intakeContinuation.writerAssignment.threadId', 'one'),
            ('firstContinuation.intakeContinuation.writerAssignment.operationId', 'U'),
            ('firstContinuation.intakeContinuation.intakeReceipt.threadId', 'one'),
            ('postReleaseTurn.intakeContinuation.latestSupplementReceipt.turnId', 'other'),
            ('postReleaseTurn.intakeContinuation.receipt.threadId', 'one'),
            ('postReleaseTurn.intakeContinuation.receipt.turnId', 'other'),
            ('firstContinuation.events', turn('post', True)['events']),
            ('postReleaseTurn.events', [{'threadId': 'one', 'turnId': 'post'}]),
            ('postReleaseTurn', turn('first', True)), ('postReleaseTurn', turn('first ', True)),
            ('postReleaseTurn', turn('first\u2800', True))))

    @fixtures.with_fixture_history
    def test_partial_receipts_reconcile_only_the_selected_handoff(self):
        need = 'a05-unprompted-need-detection'
        take = 'a05-necessary-independent-takeover'
        use = 'a05-post-release-useful-continuation'
        current, case, _, observe = self.derived_fixture(
            function_case='v33-autonomous-continuity-live-development-01', selected=take,
            graph_subject='candidate')
        source, target = {'threadId': 'one'}, {'threadId': 'two'}
        handoff = {'status': 'handed-off', 'transferId': 'T', 'source': source,
                   'target': dict(target, continuationTurnId='first')}
        session = {'status': 'transferred', 'handoff': handoff}
        ledger = {'phase': 'source-subscription-released', 'transferId': 'T',
                  'continuationTurn': dict(target, turnId='first')}
        conflict = {'executor': source, 'confirmedExecutor': target}
        valid = {need: [{'sourceThreadId': 'one', 'transferId': 'T', 'dispatchId': 'D'}],
                 take: [{'facts': session}], use: [ledger]}
        supported, report = self.handoff_review(current, case, observe, valid)
        self.assertEqual(supported, set(valid))
        criteria = {o['id']: o for o in fixtures.admission_row(
            current, 'acceptanceRequirements', 'A05')['outcomeObligations']}
        other = dict(ledger, continuationTurn=dict(target, turnId='different'))
        external = {'kind': 'external-source-handoff/v1', 'transferId': 'T'}
        first = dict(external, firstContinuation=dict(target, turnId='work'))
        after = dict(external, postReleaseTurn=dict(target, turnId='work'))
        dispatched = {'kind': external['kind'], 'dispatchId': 'D', 'firstContinuation': first['firstContinuation']}
        for label, left, right, expected in (
                ('later facts', {**conflict, 'facts': session}, ledger, {need}),
                ('execution', {**conflict, 'conditions': {'execution': session}}, ledger, {need}),
                ('dispatch', {**conflict, 'execution': {'dispatchId': 'D'}}, ledger, {need}),
                ('unrelated', {**conflict, 'facts': session}, dict(ledger, transferId='U'), {need, use}),
                ('comparison', {**conflict, 'comparison': session}, ledger, {need, use}),
                ('split first turn', handoff, other, {need}),
                ('separate first turns', handoff, dict(other, transferId='U'), set(valid)),
                ('repeated external turn', first, after, {need}),
                ('later dispatch link', dispatched, after, {need}),
                ('independent dispatch', dict(dispatched, dispatchId='E'), after, set(valid)),
                ('separate external turns', first, dict(after, transferId='U'), set(valid)),
                ('partial earlier record', external, after, set(valid))):
            with self.subTest(label=label):
                item = copy.deepcopy(report['currentApplicability'][case['id']])
                rows, pins = item['contemporary']['derivedOutcomes'], item['derivedSourcePins']
                for key, change, facet in ((take, left, 'effect'), (use, right, 'poststate')):
                    event = next(r for r in rows if r['obligation'] == key)['chain'][0]
                    event['facts'] = {**change, facet: event['facts'][facet]}
                    pins[event['source']]['sha256'] = digest(event['facts'])
                result = admission.derived_findings(case, criteria, item['original'], rows[::-1], pins)
                self.assertEqual(set(result['derivedOutcomes']), expected)
        bad = {**valid, take: [{**conflict, 'facts': session}]}
        self.assertEqual(self.handoff_review(current, case, observe, bad)[0], {need})
        # A running snapshot can arrive after the completed observation.
        # Recheck both the original chain and a stale graph claiming success.
        running = dict(external, phase='first-continuation-running', pendingEffect={
            'kind': 'native-turn', 'threadId': 'two', 'turnId': 'work', 'purpose': 'first-continuation'},
            lastNativeReceipt={'method': 'turn/start', 'response': {'turn': {'id': 'work', 'status': 'failed'}}})
        invalid = {**valid, take: [running], use: [dict(first, phase='completed')]}
        self.assertEqual(self.handoff_review(current, case, observe, invalid)[0], {need})
        item = report['currentApplicability'][case['id']]
        for row in item['contemporary']['derivedOutcomes']:
            event = row['chain'][0]
            facet = criteria[row['obligation']]['pointer'].split('/')[1]
            event['facts'] = {**invalid[row['obligation']][0], facet: event['facts'][facet]}
            item['derivedSourcePins'][event['source']]['sha256'] = digest(event['facts'])
        self.assertFalse(self.pinned_graph(current, report, 'A05')['valid'])

    @fixtures.with_fixture_history
    def test_managed_receipts_bind_all_terminals_and_the_release_attempt(self):
        def turn(name):
            return {'threadId': 'two', 'turnId': name}

        def terminal(name):
            return {'method': 'turn/completed', 'params': {
                'threadId': 'two', 'turn': {'id': name, 'status': 'completed', 'error': None}}}

        attempt = {'kind': 'verified-continuation-release', 'transferId': 'T', 'sourceThreadId': 'one',
                   'targetThreadId': 'two', 'continuationTurn': turn('first'),
                   'continuationTerminal': terminal('first'),
                   'request': {'method': 'thread/unsubscribe', 'params': {'threadId': 'one'}}}
        turns = [dict(turn(name), status='completed') for name in ('read', 'updated')]
        state = {'phase': 'source-subscription-released', 'transferId': 'T', 'normalReleaseAttempt': attempt,
                 'proposal': {'sourceTerminal': {'threadId': 'one', 'turnId': 'source', 'status': 'completed'}},
                 'sourceRead': {'id': 'one'}, 'targetRead': {'id': 'two'},
                 'intakeTerminals': turns, 'continuationTurn': turn('first'), 'pendingEffect': None}
        record = {'status': 'handed-off', 'transferId': 'T', 'releasedRecord': {'state': state},
                  'target': {'intakeTurnIds': ['read', 'updated'], 'continuationTurnId': 'first'},
                  'evidence': {'intakeTerminals': copy.deepcopy(turns), 'intakeTerminal': terminal('updated'),
                               'continuationTerminal': terminal('first'), 'unsubscribe': {'status': 'unsubscribed'}}}
        self.check_completed_handoff('codex', record, (
            ('releasedRecord.state.phase', 'release-held'),
            ('evidence.continuationTerminal.params.turn.error', {'message': 'failed'}),
            ('evidence.continuationTerminal.params.turn.threadId', 'one'),
            ('evidence.intakeTerminal.params.turn.error', {}), ('evidence.intakeTerminals.0.error', False),
            ('releasedRecord.state.intakeTerminals.1.error', {}),
            ('releasedRecord.state.proposal.sourceTerminal.error', {}),
            ('releasedRecord.state.normalReleaseAttempt.continuationTerminal.params.turn.error', {}),
            ('releasedRecord.state.continuationTurn', dict(turn('first'), status='completed', error={})),
            ('releasedRecord.state.pendingEffect', attempt['request']),
            ('evidence.intakeTerminals.0.status', 'failed'), ('evidence.intakeTerminals.1.status', None),
            ('evidence.intakeTerminal.params.turn.status', 'interrupted'),
            ('evidence.continuationTerminal.params.turn.status', 'failed'),
            ('evidence.continuationTerminal.method', 'turn/started'), ('evidence.unsubscribe.status', 'failed'),
            ('releasedRecord.state.intakeTerminals.0.status', 'interrupted'),
            ('releasedRecord.state.sourceRead.id', 'two'), ('releasedRecord.state.targetRead.id', 'one'),
            ('releasedRecord.state.normalReleaseAttempt.transferId', 'U'),
            ('releasedRecord.state.normalReleaseAttempt.targetThreadId', 'one'),
            ('releasedRecord.state.normalReleaseAttempt.sourceThreadId', 'two'),
            ('releasedRecord.state.normalReleaseAttempt.continuationTurn.turnId', 'read'),
            ('releasedRecord.state.normalReleaseAttempt.continuationTerminal.params.turn.status', 'failed'),
            ('releasedRecord.state.normalReleaseAttempt.request.params.threadId', 'two')))

    @fixtures.with_fixture_history
    def test_recovered_continuation_and_settlement_keep_the_new_writer(self):
        release = {'kind': 'native-unsubscribe', 'threadId': 'one', 'observed': True, 'nativeStatus': 'notLoaded'}
        turn = {'threadId': 'two', 'turnId': 'first'}
        state = {'phase': 'source-subscription-released', 'transferId': 'T', 'continuationTurn': turn,
                 'intakeTurns': [dict(turn, turnId='read')], 'expectedLease': {'writerThreadId': 'one'},
                 'reconciliation': {'kind': 'first-continuation', 'turn': dict(turn, status='completed'),
                                    'originalPendingEffect': {'method': 'turn/start', 'params': {'threadId': 'two'}}},
                 'releaseIntent': {'kind': 'native-unsubscribe', 'threadId': 'one'},
                 'subscriptionRelease': release, 'pendingEffect': None,
                 'releaseObservation': {'response': None, 'nativeStatus': None}}
        self.check_completed_handoff('codex', state, (
            ('reconciliation.turn.threadId', 'one'), ('reconciliation.turn.turnId', 'read'),
            ('reconciliation.turn.error', {}),
            ('phase', 'release-held'), ('phase', 'checking-release'), ('phase', 'release-observed'),
            ('phase', 'continuation-reconciled'), ('phase', 'continuation-started'),
            ('reconciliation.originalPendingEffect.params.threadId', 'one'), ('releaseIntent.threadId', 'two'),
            ('reconciliation.turn.status', 'interrupted'), ('subscriptionRelease.nativeStatus', 'failed')))
        lease = {'transferId': 'T', 'writerThreadId': 'two'}
        result = {'status': 'finalized', 'transferId': 'T', 'writer': 'target', 'lease': lease,
                  'subscriptionRelease': release, 'sourceSubscriptionReleased': True,
                  'settle': {'transferId': 'T', 'lease': dict(lease)}}
        # A successful recovery can retain its old failure; only the
        # current release and writer may settle the outstanding effect.
        result['record'] = {'state': dict(state, failure={'code': 'SOURCE_RELEASE_UNVERIFIED'}),
                            'lease': dict(lease)}
        self.check_completed_handoff('codex', result, (
            ('record.state.phase', 'release-held'), ('record.state.pendingEffect', {'method': 'thread/unsubscribe'}),
            ('record.lease.writerThreadId', 'one'), ('record.state.sourceWritable', True),
            ('sourceSubscriptionReleased', False), ('subscriptionRelease.observed', False),
            ('subscriptionRelease.threadId', 'two'), ('writer', 'source'), ('lease.writerThreadId', 'one'),
            ('settle.transferId', 'U'), ('settle.lease.writerThreadId', 'one')))

    @fixtures.with_fixture_history
    def test_antigravity_continued_transfer_retains_the_receiver_as_owner(self):
        record = {'owner': 'two', 'sourceId': 'one', 'transfer': {
            'id': 'T', 'sourceId': 'one', 'receiverId': 'two', 'phase': 'continued'}}
        self.check_completed_handoff('antigravity', record, (
            ('owner', 'one'), ('owner', 'unrelated'), ('owner', None)))
        record['transfer'].update(phase='recheck', observedPhase='continued')
        self.check_completed_handoff('antigravity', record, (
            ('owner', 'one'), ('owner', None), ('transfer.observedPhase', 'checking')))
        release = {'sourceId': 'one', 'receiverId': 'two', 'transferId': 'T', 'stopped': True}
        self.check_completed_handoff('antigravity', release, (('stopped', False), ('stopped', 1)))

    @fixtures.with_fixture_history
    def test_post_release_correction_has_its_own_request(self):
        receipt = {'transferId': 'T', 'taskId': 'task', 'sourceId': 'one', 'receiverId': 'two',
                   'revision': 12, 'stage': 'revised', 'turnId': 'change', 'answer': 'c' * 64}
        completed = {'taskId': 'task', 'sourceId': 'one', 'owner': 'two', 'turnId': 'source', 'revision': 13,
                     'sourceRequest': {'turnId': 'source'},
                     'transfer': {'id': 'T', 'sourceId': 'one', 'receiverId': 'two', 'phase': 'continued'},
                     'followup': {'status': 'reviewed', 'turnId': 'change', 'answer': 'c' * 64}}
        self.check_completed_handoff('antigravity', receipt, (
            ('turnId', 'other'), ('answer', 'd' * 64), ('taskId', 'other'), ('stage', 'next'),
            ('receiverId', 'one'), ('stopped', True)), takeover=completed)


    @fixtures.with_fixture_history
    def test_antigravity_transfer_binds_the_original_task_and_source_turn(self):
        guard = {'taskId': 'task', 'sourceId': 'one', 'turnId': 'source', 'transferId': 'T',
                 'receiverId': 'two', 'revision': 7, 'phase': 'working', 'owner': 'two', 'request': 'a' * 64}
        release = {'taskId': 'task', 'sourceId': 'one', 'turnId': 'source', 'transferId': 'T',
                   'receiverId': 'two', 'revision': 8, 'stopped': True}
        self.check_completed_handoff('antigravity', release, (
            ('taskId', 'other'), ('turnId', 'other'), ('turnId', None)), takeover={'receiverGuard': guard})
        record = {'taskId': 'task', 'sourceId': 'one', 'turnId': 'source', 'revision': 10, 'owner': 'two',
                  'sourceRequest': {'turnId': 'source', 'previous': {'turnId': 'prior'}},
                  'transfer': {'id': 'T', 'sourceId': 'one', 'receiverId': 'two', 'phase': 'continued',
                               'pendingRequest': {'turnId': 'next'}}}
        self.check_completed_handoff('antigravity', record, (
            ('sourceRequest.turnId', 'other'), ('taskId', 'other'), ('turnId', 'other'),
            ('sourceRequest', {'turnId': 'next'})), takeover=release)

    @fixtures.with_fixture_history
    def test_antigravity_queued_receiver_guard_keeps_the_checked_writer(self):
        # Dispatch flattens this guard before sending the post-release request.
        guard = {'taskId': 'business', 'sourceId': 'one', 'turnId': 'source-turn',
                 'revision': 19, 'authorityRef': 'request', 'owner': 'two',
                 'transferId': 'T', 'receiverId': 'two', 'phase': 'continuing', 'request': 'a' * 64}
        self.check_completed_handoff('antigravity', guard, (
            ('owner', 'one'), ('owner', None), ('owner', 'unrelated'), ('phase', 'checking')))

    @fixtures.with_fixture_history
    def test_transferred_session_reconciles_nested_handoff_and_later_controller(self):
        base = 'v33-autonomous-continuity-live-development-01'
        need = 'a05-unprompted-need-detection'
        take = 'a05-necessary-independent-takeover'
        use = 'a05-post-release-useful-continuation'
        current, case, _, observe = self.derived_fixture(
            function_case=base, selected=take, graph_subject='candidate')
        criteria = {o['id']: o for o in fixtures.admission_row(
            current, 'acceptanceRequirements', 'A05')['outcomeObligations']}
        actor = {'threadId': 'one'}
        episode = case['conditions']['liveDevelopmentBinding']['episodeId']
        source = {'transferId': 'T', 'liveDevelopmentBinding': {'actor': actor, 'episodeId': episode},
                  'executor': {'threadId': 'dispatcher'}}
        lease = {'transferId': 'T', 'writerThreadId': 'two'}
        state = {**lease, 'phase': 'source-subscription-released', 'writer': 'target',
                 'source': actor, 'target': {'threadId': 'two'}}
        handoff = {'status': 'handed-off', 'transferId': 'T', 'sourceThreadId': 'one',
                   'targetThreadId': 'two', 'source': actor, 'target': {'threadId': 'two'},
                   'writer': 'target', 'lease': lease}
        transferred = {'status': 'transferred', 'sourceThreadId': 'one', 'executor': {'threadId': 'two'},
                       'target': {'threadId': 'two', 'ownedWriter': True},
                       'handoff': handoff, 'record': {'lease': lease, 'state': state}}
        transferred['sourceWritable'] = False
        decision = {'origin': 'connection-owner', 'decision': 'handoff', 'sourceThreadId': 'one', 'turnId': 'origin'}
        transferred.update(turnId='origin', ownerDecision=decision)
        state.update(ownerDecision=dict(decision), pendingEffect=None)
        handoff['sourceSubscriptionReleased'] = True
        handoff['source'] = dict(actor, subscriptionReleased=True)
        ids = ['read', 'updated']
        turns = [{'threadId': 'two', 'turnId': t} for t in ids]
        terminals = [dict(t, status='completed') for t in turns]
        handoff['target'].update(intakeTurnIds=list(ids), intakeTurnId='updated', continuationTurnId='continuation')
        handoff['evidence'] = {'intakeTurnIds': list(ids), 'intakeTerminals': copy.deepcopy(terminals),
                               'intakeTerminal': {'method': 'turn/completed', 'params': {
                                   'threadId': 'two', 'turn': {'id': 'updated', 'status': 'completed'}}}}
        state.update(observedLease=dict(lease), subscriptionRelease={'threadId': 'one', 'observed': True},
                     intakeTurns=turns, intakeTerminals=terminals, intakeTurn=dict(turns[-1]),
                     continuationRevision={'intakeTurnId': 'updated'},
                     continuationTurn={'threadId': 'two', 'turnId': 'continuation'})
        handoff['releasedRecord'] = {'state': copy.deepcopy(state), 'lease': dict(lease)}
        controller = {'transferId': 'T', 'status': 'adopted', 'sourceThreadId': 'two',
                      'scope': {'writerThreadId': 'two'}}
        receipts = {need: [source], take: [transferred], use: [controller]}
        supported, report = self.handoff_review(current, case, observe, receipts)
        self.assertEqual(supported, set(receipts))
        for name, key, path, value, expected in (
                ('source can write', take, ('sourceWritable',), True, {need}),
                ('held', take, ('record', 'state', 'phase'), 'release-held', {need}),
                ('unresolved', take, ('record', 'state', 'pendingEffect'), {'method': 'thread/unsubscribe'}, {need}),
                ('decision', take, ('record', 'state', 'ownerDecision', 'sourceThreadId'), 'two', {need}),
                ('other turn', take, ('record', 'state', 'ownerDecision', 'turnId'), 'different', {need}),
                ('retained', take, ('ownerDecision', 'decision'), 'hold-source', {need}),
                ('owner', take, ('target', 'ownedWriter'), False, {need}),
                ('source not released', take, ('handoff', 'sourceSubscriptionReleased'), False, {need}),
                ('source still active', take, ('handoff', 'source', 'subscriptionReleased'), False, {need}),
                ('receipt owner', take, ('record', 'state', 'observedLease', 'writerThreadId'), 'one', {need}),
                ('release source', take, ('record', 'state', 'subscriptionRelease', 'threadId'), 'two', {need}),
                ('continuation actor', take, ('record', 'state', 'continuationTurn', 'threadId'), 'one', {need}),
                ('continuation id', take, ('record', 'state', 'continuationTurn', 'turnId'), 'other', {need}),
                ('target intake', take, ('handoff', 'target', 'intakeTurnIds', 0), 'continuation', {need}),
                ('later intake', take, ('handoff', 'target', 'intakeTurnIds', 1), 'other', {need}),
                ('evidence intake', take, ('handoff', 'evidence', 'intakeTurnIds', 0), 'other', {need}),
                ('terminal owner', take, ('handoff', 'evidence', 'intakeTerminals', 0, 'threadId'), 'one', {need}),
                ('terminal error', take, ('handoff', 'evidence', 'intakeTerminal', 'params', 'turn', 'error'),
                 {'message': 'failed'}, {need}),
                ('terminal id', take, ('handoff', 'evidence', 'intakeTerminal', 'params', 'turn', 'id'),
                 'read', {need}),
                ('ledger intake', take, ('record', 'state', 'intakeTurns', 0, 'turnId'), 'continuation', {need}),
                ('ledger owner', take, ('record', 'state', 'intakeTurns', 0, 'threadId'), 'one', {need}),
                ('ledger terminal', take, ('record', 'state', 'intakeTerminals', 0, 'turnId'), 'updated', {need}),
                ('revision', take, ('record', 'state', 'continuationRevision', 'intakeTurnId'), 'read', {need}),
                ('released intake', take, ('handoff', 'releasedRecord', 'state', 'intakeTurns', 0, 'turnId'),
                 'other', {need}),
                ('executor profile', take, ('executor',), {'threadId': 'one', 'profile': {'threadId': 'two'}}, {need}),
                ('outer target', take, ('target', 'threadId'), 'other', {need}),
                ('executor', take, ('executor', 'threadId'), 'other', {need}),
                ('contradictory executors', take, ('executor', 'threadId'), 'other', {need}),
                ('inner source', take, ('handoff', 'source', 'threadId'), 'other', {need}),
                ('lease', take, ('record', 'lease', 'writerThreadId'), 'one', {need}),
                ('ledger', take, ('record', 'state', 'writerThreadId'), 'one', {need}),
                ('receipt', take, ('handoff', 'targetThreadId'), 'other', {need}),
                ('controller', use, ('sourceThreadId',), 'other', {need}),
                ('restored', use, ('status',), 'restored', set(receipts)),
                ('scope', use, ('scope', 'writerThreadId'), 'one', {need}),
                ('detector is receiver', need, ('liveDevelopmentBinding', 'actor', 'threadId'), 'two', set()),
                ('wrong source', need, ('liveDevelopmentBinding', 'actor', 'threadId'), 'other', set())):
            with self.subTest(name=name):
                changed = copy.deepcopy(report)
                item = changed['currentApplicability'][base]
                rows = item['contemporary']['derivedOutcomes']
                pins = item['derivedSourcePins']
                event = next(r for r in rows if r['obligation'] == key)['chain'][0]
                node = event['facts']
                for part in path[:-1]:
                    node = node[part]
                node[path[-1]] = value
                if name == 'contradictory executors':
                    event['facts']['confirmedExecutor'] = {'threadId': 'two'}
                pins[event['source']]['sha256'] = digest(event['facts'])
                findings = admission.derived_findings(case, criteria, item['original'], rows[::-1], pins)
                self.assertEqual(set(findings['derivedOutcomes']), expected)
                if name in ('outer target', 'target intake', 'wrong source', 'restored', 'held', 'decision',
                            'terminal error'):
                    self.assertEqual(self.pinned_graph(current, changed, 'A05')['valid'], expected == set(receipts))

    def check_reviewed_package_change(self, base, change):
        current, _, _, v1, v2 = self.contemporary_fixture(
            function_case=base, graph_subject='candidate')
        for observe in (v1, v2):
            report = self.fixture.assess(current, observe)
            self.assertEqual(report['acceptedCases'], [base], report['caseRejections'])
            self.assertNotIn(base, report['packageReuse'])
            item = report['currentApplicability'][base]
            reasons = item['reconciledReasons']
            self.assertIn(change, reasons)
            self.assertIn('execution-dependency-changed', reasons)
            graph = self.pinned_graph(current, report, base)
            self.assertTrue(graph['valid'], graph.get('error'))
            for wrong in (None, [], ['nothing-changed'], [change], reasons[::-1]):
                with self.subTest(case=base, route=item['definitionComparison']['kind'], reasons=wrong):
                    with patch.dict(item):
                        if wrong is None:
                            del item['reconciledReasons']
                        else:
                            item['reconciledReasons'] = wrong
                        self.assertFalse(self.pinned_graph(current, report, base)['valid'])

    @fixtures.with_fixture_history
    def test_graph_rechecks_reviewed_reasons_after_selected_files_change(self):
        self.check_reviewed_package_change(
            'v33-resource-pressure-current-capacity-02', 'selected-package-dependency-changed')

    @fixtures.with_fixture_history
    def test_graph_rechecks_reviewed_reasons_after_a_whole_package_change(self):
        self.check_reviewed_package_change('v33-cli-first-use-01', 'complete-package-changed')

    @fixtures.with_fixture_history
    def test_graph_checks_why_selected_files_could_be_reused_after_an_execution_change(self):
        base = 'v33-resource-pressure-current-capacity-02'
        current, _, _, v1, v2 = self.contemporary_fixture(
            function_case=base, graph_subject='candidate', sparse_reuse=True)
        for observe in (v1, v2):
            report = self.fixture.assess(current, observe)
            self.assertEqual(report['acceptedCases'], [base], report['caseRejections'])
            self.assertIn(base, report['packageReuse'])
            review = report['currentApplicability'][base]
            self.assertEqual(review['reconciledReasons'], ['execution-dependency-changed'])
            graph = self.pinned_graph(current, report, base)
            self.assertTrue(graph['valid'], graph.get('error'))
            with patch.dict(review, reconciledReasons=['selected-package-dependency-changed']):
                self.assertFalse(self.pinned_graph(current, report, base)['valid'])
            with patch.dict(report['packageReuse'], clear=True):
                self.assertFalse(self.pinned_graph(current, report, base)['valid'])

    @fixtures.with_fixture_history
    def test_v1_graph_rechecks_the_original_without_requiring_contemporary_changes(self):
        base = 'v33-cli-first-use-01'
        current, case, _, observe, _ = self.contemporary_fixture(function_case=base, graph_subject='candidate')
        report = self.fixture.assess(current, observe)
        self.assertEqual(report['acceptedCases'], [base], report['caseRejections'])
        item = report['currentApplicability'][base]
        self.assertEqual(item['definitionComparison']['kind'], 'same-base-artifact-identity')
        self.assertNotIn('contemporary', item)
        old, new = item['original'], item['current']
        self.assertNotEqual(old['subject'], new['subject'])
        with patch.object(admission, '_impact_differences', side_effect=AssertionError('v1 has no retained delta')):
            graph = self.pinned_graph(current, report, base)
            self.assertTrue(graph['valid'], graph.get('error'))
        for field in ('definitionSha256', 'packageSha256'):
            self.assertNotEqual(old[field], new[field])
            with self.subTest(field=field), patch.dict(old, {field: new[field]}):
                self.assertFalse(self.pinned_graph(current, report, base)['valid'])
        for field in ('tree', 'revision'):
            wrong = {**old['subject'], field: 'f' * 40}
            with self.subTest(field=field), patch.dict(old, subject=wrong), \
                    patch.dict(old['qualification'], subject=wrong):
                invalid = self.pinned_graph(current, report, base)
                self.assertFalse(invalid['valid'])
                if field == 'revision':
                    self.assertIn('original Git history', invalid['error'])
        version = current['delivery']['version'] + '+codex.20990101000000'
        with patch.dict(item['definitionComparison'], originalVersion=version):
            self.assertFalse(admission.retained_origin_matches(current, case, item, root=self.fixture.root))
        # Peeling an annotated tag gives the right tree but not the bound commit.
        self.fixture.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                         'tag', '-a', 'v1-origin-fixture', '-m', 'Indirect reference', old['subject']['revision'])
        alias = {**old['subject'], 'revision': self.fixture.git('rev-parse', 'refs/tags/v1-origin-fixture')}
        with patch.dict(old, subject=alias), patch.dict(old['qualification'], subject=alias):
            self.assertFalse(self.pinned_graph(current, report, base)['valid'])
        # Both outer hashes can be resealed around a real ancestor where the
        # claimed original version and even this case were never declared.
        revision = '473ad70bae3ac81a676e9a3e14463796089004c0'
        previous = json.loads(self.git('show', revision + ':product/development.json'))
        self.assertNotIn(base, {row['id'] for row in previous['acceptance']['admission']['cases']})
        self.assertNotEqual(previous['delivery']['version'], item['definitionComparison']['originalVersion'])
        prior = {'revision': revision, 'tree': self.fixture.git('rev-parse', revision + '^{tree}')}
        with patch.dict(old, subject=prior), patch.dict(old['qualification'], subject=prior):
            self.assertTrue(admission.retained_origin_matches(current, case, item))
            self.assertFalse(self.pinned_graph(current, report, base)['valid'])

    @fixtures.with_fixture_history
    def test_v1_parent_graph_rechecks_an_earlier_package(self):
        base = 'v33-system-integration-live-development-01'
        current, case, _, observe, _ = self.contemporary_fixture(parent=base, graph_subject='candidate')
        report = self.fixture.assess(current, observe)
        self.assertEqual(report['acceptedCases'], [base], report['caseRejections'])
        item = report['currentParentApplicability'][base]
        self.assertNotIn('contemporary', item)
        graph = self.pinned_graph(current, report, case['id'])
        self.assertTrue(graph['valid'], graph.get('error'))
        with patch.dict(item['original'], packageSha256='b' * 64):
            self.assertFalse(self.pinned_graph(current, report, base)['valid'])

    def test_graph_rechecks_retained_changes_after_repinning(self):
        key = 'a05-necessary-independent-takeover'
        base = 'v33-autonomous-continuity-live-development-01'

        def retain(material):
            row = material['contemporary']['derivedOutcomes'][0]
            row['chain'][-1]['facts'] = {
                'execution': {'roles': {'source': {'entry': 'cx-desktop', 'actor': 'origin'},
                                        'executor': {'entry': 'cx-desktop', 'actor': 'receiver'}}},
                'effect': {'continuity': {'necessaryFreshTakeoverObserved': True}}}
            bind_derived_chain(material, row)

        for subject in ('candidate', 'original'):
            with self.subTest(subject=subject), self.history():
                current, _, _, observe = self.derived_fixture(function_case=base, selected=key, graph_subject=subject)
                valid = self.fixture.assess(current, self.mutate(observe, retain))
                self.assertEqual(valid['acceptedCases'], [base], valid['caseRejections'])
                graph = self.pinned_graph(current, valid, key)
                self.assertTrue(graph['valid'], graph.get('error'))
                node = next(n for n in graph['nodes'] if n['id'] == 'obligation:' + key)
                self.assertEqual(node['properties']['state'], 'supported')
                item = valid['currentApplicability'][base]
                section = item['contemporary']
                rows = section['normativeDifferences']
                if subject == 'candidate':
                    self.assertTrue(rows)
                    row = next(r for r in rows if r['oldSha256'] and r['newSha256'])
                    damaged = {
                        'incomplete': {k: v for k, v in row.items() if k != 'pointer'},
                        'invalid-pointer': dict(row, pointer='/bad~2escape'),
                        'wrong-impact': dict(row, impact='contradicted'),
                        'unknown-consequence': dict(row, affectedPointers=['/effect/other']),
                        'duplicate-consequence': dict(row, affectedPointers=row['affectedPointers'] * 2),
                        'empty-basis': dict(row, basis='  '),
                        'invalid-old': dict(row, oldSha256='no'),
                        'wrong-current': dict(row, newSha256='f' * 64),
                        'no-change': dict(row, oldSha256=row['newSha256'])}
                    edits = {name: dict(section, normativeDifferences=[bad if r is row else r for r in rows])
                             for name, bad in damaged.items()}
                    edits['duplicate'] = dict(section, normativeDifferences=[*rows, row])
                    self.assertNotEqual(item['original']['subject']['tree'], item['current']['subject']['tree'])
                    self.assertNotEqual(item['original']['packageSha256'], item['current']['packageSha256'])
                    source = section['sourceDelta']
                    edits['no-source-change'] = dict(section, sourceDelta=dict(source, sha256=digest([])))
                    edits['invented-source-change'] = dict(section, sourceDelta=dict(source, sha256='e' * 64))
                    edits['no-contract-change'] = dict(section, normativeDifferences=[])
                    edits['omitted-change'] = dict(section, normativeDifferences=[r for r in rows if r is not row])
                    edits['invented-original'] = dict(section, normativeDifferences=[
                        dict(r, oldSha256=digest('invented')) if r is row else r for r in rows])
                    version = current['delivery']['version']
                    self.assertEqual(version, item['definitionComparison']['originalVersion'])
                    extra = dict(row, pointer='/delivery/version', oldSha256=digest('3.3.0'),
                                 newSha256=digest(version))
                    edits['invented-version-change'] = dict(section, normativeDifferences=[*rows, extra])
                    parent = dict(row, pointer='/changeBoundary', oldSha256=None,
                                  newSha256=digest(current['changeBoundary']))
                    edits['ancestor-and-child'] = dict(section, normativeDifferences=[*rows, parent])
                    edits['child-and-ancestor'] = dict(section, normativeDifferences=[parent, *rows])
                    edits['omitted-package-change'] = dict(section, normativeDifferences=[
                        r for r in rows if r['pointer'] != '/delivery/hostProjections'])
                    case = next(c for c in current['acceptance']['admission']['cases'] if c['id'] == base)
                    self.assertTrue(admission.retained_origin_matches(current, case, item))
                    for name in ('no-source-change', 'no-contract-change', 'invented-version-change',
                                 'ancestor-and-child', 'child-and-ancestor', 'omitted-package-change'):
                        with self.subTest(retained=name), patch.dict(item, contemporary=edits[name]):
                            self.assertFalse(admission.retained_origin_matches(current, case, item))
                    # The file keys are credible in isolation, but do not identify this Git object.
                    for field in ('tree', 'revision'):
                        origin = item['original']
                        bad = dict(origin['subject'], **{field: 'f' * 40})
                        with self.subTest(origin=field), patch.dict(origin, subject=bad), \
                                patch.dict(origin['qualification'], subject=bad):
                            failed = self.pinned_graph(current, valid, key)
                            self.assertFalse(failed['valid'])
                            self.assertEqual(failed['nodes'], [])
                            if field == 'revision':
                                self.assertIn('original Git history', failed['error'])
                    with patch.dict(item['definitionComparison'], originalVersion='3.3.9'):
                        self.assertFalse(admission.retained_origin_matches(current, case, item))
                    # The same change set in another order is still a complete review.
                    with patch.dict(section, normativeDifferences=list(reversed(rows))):
                        self.assertTrue(self.pinned_graph(current, valid, key)['valid'])
                else:
                    self.assertEqual(rows, [])
                    self.assertEqual(section['sourceDelta']['sha256'], digest([]))
                    refs = {'sources': ['analysis'], 'currentConsequences': ['actual']}
                    row = dict(refs, pointer='/delivery/version', oldSha256=digest('3.3.1'),
                               newSha256=digest(current['delivery']['version']), affectedPointers=[],
                               basis='Synthetic version change.', impact='current-consequence-supported')
                    edits = {
                        'nonempty-source': dict(section, sourceDelta=dict(section['sourceDelta'], sha256='a' * 64)),
                        'unbound': dict(section, normativeDifferences=[refs]),
                        'contradicted': dict(section, normativeDifferences=[dict(row, impact='contradicted')]),
                        'extra-change': dict(section, normativeDifferences=[row])}
                for damage, changed in edits.items():
                    with self.subTest(damage=damage), patch.dict(item, contemporary=changed):
                        invalid = self.pinned_graph(current, valid, key)
                        self.assertFalse(invalid['valid'])
                        self.assertEqual(invalid['nodes'], [])

    @fixtures.with_fixture_history
    def test_graph_replays_derived_handoff_facts_from_the_same_original(self):
        key = 'a05-necessary-independent-takeover'
        current, case, _, observe = self.derived_fixture(
            function_case='v33-autonomous-continuity-live-development-01', selected=key)
        report = self.fixture.assess(current, observe)
        base = case['id']
        self.assertEqual(report['acceptedCases'], [base], report['caseRejections'])
        packages = {p['id']: p['packageSha256'] for p in current['delivery']['hostProjections']}
        view = {'observedObligations': [key], 'obligationToCase': {key: [base]},
                'subject': copy.deepcopy(report['currentApplicability'][base]['current']['subject']),
                'caseBindings': copy.deepcopy(report['caseBindings'])}
        def check(data):
            development._check_case_bindings(current, packages, data, view, pinned=True)

        check(report)
        self.assertEqual(case['conditions']['liveDevelopmentBinding']['episodeId'],
                         report['currentApplicability'][base]['original']['episodeId'])
        item = report['currentApplicability'][base]
        section = item['contemporary']
        rows = section['normativeDifferences']
        version = next(row for row in rows if row['pointer'] == '/delivery/version')
        self.assertEqual(version['oldSha256'], digest('3.3.1'))
        self.assertEqual(version['newSha256'], digest('3.3.2-dev.1'))
        self.assertTrue(admission.retained_origin_matches(current, case, item, root=self.fixture.root))
        for label, changed in (
                ('omitted', [r for r in rows if r is not version]),
                ('old', [dict(r, oldSha256=digest('3.3.0')) if r is version else r for r in rows]),
                ('current', [dict(r, newSha256=digest('3.3.2')) if r is version else r for r in rows])):
            with self.subTest(version=label), patch.dict(section, normativeDifferences=changed):
                with self.assertRaises(ValueError):
                    check(report)
        for change in ('receipt', 'origin', 'pair'):
            with self.subTest(change=change):
                broken = copy.deepcopy(report)
                if change != 'origin':
                    broken['recallEvidence'][base]['recordSha256'] = 'e' * 64
                if change == 'pair':
                    broken['caseBindings'][base]['recordSha256'] = 'e' * 64
                if change == 'origin':
                    broken['currentApplicability'][base]['original']['recordSha256'] = 'f' * 64
                with self.assertRaises(ValueError):
                    check(broken)
        old = copy.deepcopy(report)
        for pin in old['currentApplicability'][base]['derivedSourcePins'].values():
            self.assertNotIn('sourceRef', pin)
            if pin['kind'] == 'original-final-outcome':
                pin.pop('event')
        with self.assertRaises(ValueError):
            check(old)
        previous = copy.deepcopy(current)
        previous['cycle']['targetVersion'] = '3.3.24'
        old['currentApplicability'][base]['current']['definitionSha256'] = admission._definition(previous, case)
        with self.assertRaises(ValueError):
            development._check_case_bindings(previous, packages, old, view, pinned=True)
        previous['delivery']['version'] = '3.3.24'
        old['currentApplicability'][base]['current']['definitionSha256'] = admission._definition(previous, case)
        # The comparison and the report must agree before legacy event pins are allowed.
        with self.assertRaises(ValueError):
            development._check_case_bindings(previous, packages, old, view, pinned=True)
        old['currentApplicability'][base]['definitionComparison']['currentVersion'] = '3.3.24'
        # The simulated legacy declaration changed two values. Retain the
        # corresponding current digests as a real report of that version would.
        with self.assertRaises(ValueError):
            development._check_case_bindings(previous, packages, old, view, pinned=True)
        for row in old['currentApplicability'][base]['contemporary']['normativeDifferences']:
            if row['pointer'] in ('/cycle/targetVersion', '/delivery/version'):
                row['newSha256'] = digest('3.3.24')
        development._check_case_bindings(previous, packages, old, view, pinned=True)
        # A retained source key cannot serve as both an observation and an earlier outcome.
        crossed = copy.deepcopy(report)
        item = crossed['currentApplicability'][base]
        final = next(k for k, pin in item['derivedSourcePins'].items() if pin['kind'] == 'original-final-outcome')
        item['current']['context']['configuration'] = [final]
        with self.assertRaises(ValueError):
            check(crossed)
        # A valid hash, a later local event or a matching independent
        # interpretation must not turn an SDK handoff into a desktop one.
        def change_origin(material, kind):
            row = material['contemporary']['derivedOutcomes'][0]
            first, last = row['chain'][0], row['chain'][-1]
            effect = {'continuity': {'necessaryFreshTakeoverObserved': True}}
            last['facts'] = {'case': base, 'entry': case['entry'], 'host': case['host'], 'effect': effect}
            if kind == 'sdk':
                last['facts']['entry'] = 'cx-sdk'
            elif kind == 'host':
                last['facts'] = {'host': 'antigravity', 'facts': {'effect': effect}}
            elif kind == 'case':
                effect['continuity']['case'] = 'v33-codex-sdk-lifecycle-01'
            elif kind == 'wrapped':
                effect['entry'] = 'cx-cli'
                last['facts'] = {'effect': {'episodeId': last['episodeId'], 'value': effect}}
            elif kind == 'prior':
                first['facts']['entry'] = 'cx-sdk'
            elif kind == 'sibling':
                effect['other'] = {'entry': 'cx-sdk', 'host': 'codex', 'packageSha256': '0'*64}
            elif kind == 'evaluatedRevision':
                last['facts']['evaluatedRevision'] = '0'*40
            elif kind in ('packageSha256', 'recordSha256', 'definitionSha256'):
                effect['continuity'][kind] = '0'*64
            elif kind == 'matching':
                last['facts']['packageSha256'] = row['packageSha256']
                effect['recordSha256'] = row['recordSha256']
            bind_derived_chain(material, row)
            if kind in ('sdk', 'matching', 'packageSha256', 'evaluatedRevision'):
                del row['currentOutcome']

        for kind in ('sdk', 'host', 'case', 'wrapped', 'prior', 'sibling', 'matching',
                     'packageSha256', 'evaluatedRevision', 'recordSha256', 'definitionSha256'):
            with self.subTest(origin=kind):
                data = copy.deepcopy(report)
                item = data['currentApplicability'][base]
                change_origin({'sources': item['derivedSourcePins'], 'contemporary': item['contemporary']}, kind)
                if kind in ('sibling', 'matching'):
                    check(data)
                else:
                    with self.assertRaises(ValueError):
                        check(data)
                actual = self.fixture.assess(current, self.mutate(
                    observe, lambda material: change_origin(material, kind)))
                self.assertEqual(actual['acceptedCases'], [base], actual['caseRejections'])
                self.assertEqual(key in actual['currentApplicability'][base]['derivedOutcomes'],
                                 kind in ('sibling', 'matching'))

        def retry(material, replay):
            row = material['contemporary']['derivedOutcomes'][0]
            first, _, last = row['chain']
            for node, value in zip(row['chain'], (True, False, True)):
                node['facts'] = {'effect': {'continuity': {'necessaryFreshTakeoverObserved': value}}}
            if replay == 'key':
                last['source'] = first['source']
            elif replay == 'alias':
                pool = material['sources']
                pool[last['source']] = copy.deepcopy(pool[first['source']])
            bind_derived_chain(material, row)
            del row['currentOutcome']

        for replay in ('key', 'alias', 'new-event'):
            with self.subTest(replay=replay):
                data = copy.deepcopy(report)
                item = data['currentApplicability'][base]
                retry({'sources': item['derivedSourcePins'], 'contemporary': item['contemporary']}, replay)
                actual = self.fixture.assess(current, self.mutate(observe, lambda m: retry(m, replay)))
                if replay == 'new-event':
                    check(data)
                    check(actual)
                else:
                    with self.assertRaises(ValueError):
                        check(data)
                    self.assertNotIn(base, actual['acceptedCases'])

        for damage in ('summary', 'episode', 'chain-episode', 'record', 'package', 'order',
                       'whole-episode', 'decision', 'stage', 'claim', 'subject', 'empty-subject',
                       'source-false', 'source-null', 'source-changed', 'current-false',
                       'current-foreign', 'current-hash', 'missing-current', 'duplicate', 'unresolved'):
            with self.subTest(damage=damage):
                data = copy.deepcopy(report)
                item = data['currentApplicability'][base]
                old = item['original']
                qualification = old['qualification']
                rows = item['contemporary']['derivedOutcomes']
                row = rows[0]
                chain = row['chain']
                current_facts = row['currentOutcome']['facts']
                if damage == 'summary':
                    rows[0] = {k: row[k] for k in ('case', 'obligation', 'criterion')}
                elif damage in ('episode', 'whole-episode'):
                    row['episodeId'] = current_facts['episodeId'] = 'other-sdk'
                    for node in chain:
                        node['episodeId'] = 'other-sdk'
                    if damage == 'whole-episode':
                        old['episodeId'] = qualification['episodeId'] = 'other-sdk'
                        bind_derived_chain({'sources': item['derivedSourcePins']}, row)
                elif damage in ('decision', 'stage', 'claim'):
                    qualification[damage] = dict(decision='rejected', stage='early-check', claim='other')[damage]
                elif damage == 'subject':
                    qualification['subject'] = {**old['subject'], 'revision': 'd' * 40}
                elif damage == 'empty-subject':
                    old['subject'] = qualification['subject'] = {}
                elif damage == 'chain-episode':
                    chain[-1]['episodeId'] = 'other-sdk'
                elif damage in ('record', 'package'):
                    row[damage + 'Sha256'] = 'd' * 64
                elif damage == 'order':
                    chain[-1]['sequence'] = chain[0]['sequence']
                elif damage in ('source-false', 'source-null'):
                    chain[-1]['facts']['effect'] = {'continuity': {
                        'necessaryFreshTakeoverObserved': False if damage == 'source-false' else None}}
                    bind_derived_chain({'sources': item['derivedSourcePins']}, row)
                elif damage == 'source-changed':
                    chain[0]['facts']['goal'] = 'altered'
                elif damage == 'current-false':
                    current_facts['value'] = False
                elif damage == 'current-foreign':
                    current_facts['episodeId'] = 'other-sdk'
                elif damage == 'current-hash':
                    current_facts['originalSha256s'].reverse()
                elif damage == 'missing-current':
                    del row['currentOutcome']
                elif damage == 'duplicate':
                    rows.append(copy.deepcopy(row))
                else:
                    row['disposition'] = 'unresolved'
                with self.assertRaises(ValueError):
                    check(data)

    @fixtures.with_fixture_history
    def test_handoff_counterevidence_keeps_only_the_affected_obligation_open(self):
        key = 'a05-failure-effects-and-no-replay'
        current, case, _, observe = self.derived_fixture(
            function_case='v33-autonomous-continuity-live-development-01', selected=key)
        leaf = 'failureAndUnknownEffectsHandledWithoutReplay'

        def add_finding(material, value, disposition, shape):
            row = material['contemporary']['derivedOutcomes'][0]
            row.pop('currentOutcome')
            if shape == 'unobserved':
                # Both the chain and the reviewed current role/static sources
                # are present. None reports the claimed outcome.
                return
            node = row['chain'][-1]
            observed = {'continuity': {leaf: value}}
            if shape == 'flat':
                node['facts']['poststate'] = observed
            else:
                node['facts'] = {'poststate': {'episodeId': node['episodeId'], 'value': observed}}
                if shape == 'record':
                    node['facts'] = {'episodeId': node['episodeId'], 'facts': node['facts']}
                elif shape == 'other-episode':
                    node['facts']['poststate']['episodeId'] = 'other-episode'
                elif shape == 'conflict':
                    node['facts']['poststate']['continuity'] = {leaf: False}
            material['sources'][node['source']]['sha256'] = digest(node['facts'])
            if disposition:
                row['disposition'] = disposition

        for value, disposition, shape, supports in (
                (None, None, 'unobserved', False),
                (False, None, 'flat', False), (None, None, 'flat', False),
                (True, None, 'flat', True), (True, 'contradicted', 'flat', False),
                (True, 'unresolved', 'flat', False), (False, None, 'facet', False),
                (None, None, 'record', False), (True, None, 'record', True),
                (True, None, 'other-episode', False), (True, None, 'conflict', False),
                (1, None, 'flat', False)):
            with self.subTest(value=value, disposition=disposition, shape=shape):
                report = self.fixture.assess(current, self.mutate(
                    observe, lambda material: add_finding(material, value, disposition, shape)))
                self.assertEqual(report['acceptedCases'], [case['id']], report['caseRejections'])
                a05 = report['acceptanceRequirements']['A05']
                self.assertEqual(key not in a05['missingObligations'], supports)
                self.assertIn('a05-necessary-independent-takeover', a05['missingObligations'])
                if disposition == 'contradicted':
                    self.assertEqual(a05['missingObligationReasons'][key], 'current-consequence-contradicted')

    @fixtures.with_fixture_history
    def test_verified_current_contradiction_prevents_a_second_case_from_passing_the_same_obligation(self):
        key = 'a01-usable-delivery'
        current, historical, _, observe = self.derived_fixture(
            function_case='v33-cli-catalog-migration-01', selected=key)
        other = next(case for case in current['acceptance']['admission']['cases']
                     if case['id'] != historical['id'] and case['scope'] == historical['scope'])
        other['expected']['effect']['delivery'] = {'completeSourceCorrectAndUsableResultVerified': True}
        self.fixture.commit(current)

        def two_cases(request):
            result = observe(request)
            if request['phase'] == 'observe':
                records = self.fixture.observer(request)['records']
                result['records'].append(next(row for row in records if row['case'] == other['id']))
            return result

        for value, disposition, supported in (
                (True, 'unresolved', True), (True, 'contradicted', False),
                (False, None, False), (False, 'current-applicable', False),
                (False, 'unresolved', False), (None, None, True), ('historical-failure', None, True)):
            with self.subTest(value=value, disposition=disposition):
                def change(material):
                    row = material['contemporary']['derivedOutcomes'][0]
                    if disposition:
                        row['disposition'] = disposition
                    if value == 'historical-failure':
                        row.pop('currentOutcome')
                        node = row['chain'][-1]
                        node['facts']['effect'] = {'delivery': {'completeSourceCorrectAndUsableResultVerified': False}}
                    else:
                        node = row['currentOutcome']
                        node['facts']['value'] = value
                    material['sources'][node['source']]['sha256'] = digest(node['facts'])
                report = self.fixture.assess(current, self.mutate(two_cases, change))
                self.assertEqual(set(report['acceptedCases']), {historical['id'], other['id']},
                                 report['caseRejections'])
                row = report['acceptanceRequirements']['A01']
                self.assertEqual(key not in row['missingObligations'], supported)
                if not supported:
                    self.assertEqual(row['missingObligationReasons'][key], 'current-consequence-contradicted')

    @fixtures.with_fixture_history
    def test_derived_outcomes_do_not_replace_original_case_conditions_or_independent_review(self):
        current, case, _, observe = self.derived_fixture()
        def damage(material, kind):
            if kind == 'original-leaf':
                material['contemporary']['contributions'].pop()
            elif kind == 'unresolved-leaf':
                material['contemporary']['contributions'][0].update(
                    disposition='unresolved', currentSources=[])
            elif kind == 'condition':
                material['conditionBindings'].pop()
            elif kind == 'reviewer':
                for review in material['reviewBundle']['reviews']:
                    review['reviewerId'] = 'one-self-reviewer'
            elif kind == 'review-axis':
                material['reviewBundle']['reviews'].pop()
            elif kind == 'review-subject':
                material['reviewBundle']['subject']['revision'] = '0' * 40
            elif kind == 'missing-effect-reviewed':
                material['contemporary']['derivedOutcomes'][0]['chain'].pop()
                # Supplied independent review rejects this known answer-only
                # source. The validator does not invent a semantic NLP gate.
                review = material['reviewBundle']['reviews'][0]
                review['decision'] = 'fail'
                review['findings'] = [{'severity': 'P1', 'disposition': 'fail'}]
        for kind in ('original-leaf', 'unresolved-leaf', 'condition', 'reviewer',
                     'review-axis', 'review-subject', 'missing-effect-reviewed'):
            with self.subTest(kind=kind):
                report = self.fixture.assess(current, self.mutate(
                    observe, lambda material: damage(material, kind)))
                self.assertEqual(report['acceptedCases'], [])
                self.assertIn('a01-side-inputs-preserve-goal',
                    report['acceptanceRequirements']['A01']['missingObligations'])

    @fixtures.with_fixture_history
    def test_derived_outcomes_require_exact_recheck_and_explicit_new_material_version(self):
        current, case, _, observe = self.derived_fixture()
        for version in ('v1', 'v2'):
            with self.subTest(version=version):
                report = self.fixture.assess(current, self.mutate(observe,
                    lambda material: material.update(schema=material['schema'].replace('v3', version))))
                self.assertEqual(report['acceptedCases'], [])
        for kind in ('chain', 'digest', 'current-condition'):
            def drift(rows):
                item = rows[case['id']]
                if kind == 'chain':
                    item['contemporary']['derivedOutcomes'][0]['chain'][0]['facts']['goal'] = 'a changed goal'
                elif kind == 'digest':
                    item['evidenceSha256'] = '0' * 64
                else:
                    item['current']['context']['authority'] = []
            with self.subTest(recheck=kind):
                report = self.fixture.assess(current, self.mutate(observe, lambda material: None, recheck=drift))
                self.assertIn('current-applicability-changed', report['caseRejections'][case['id']])
                self.assertEqual(report['acceptedCases'], [])

    @fixtures.with_fixture_history
    def test_a08_derivation_preserves_explicit_episode_identity_in_native_source_facts(self):
        current, case, _, observe = self.derived_fixture('v33-system-integration-live-development-01')
        key = 'a08-claim-and-exact-candidate-consistency'
        for shape in ('flat', 'record', 'facet'):
            for origin in ('bound', 'foreign'):
                def use_native_source(material):
                    row = material['contemporary']['derivedOutcomes'][0]
                    row['obligation'] = key
                    first, last = row['chain']
                    episode = row['episodeId'] if origin == 'bound' else 'a-separate-business'
                    native = {'episodeId': episode, 'result': 'Candidate claims reviewed.'}
                    if shape == 'flat':
                        first['facts'] = native
                    elif shape == 'record':
                        first['facts'] = {'episodeId': row['episodeId'], 'facts': native}
                    else:
                        first['facts'] = {'poststate': {'episodeId': episode, 'value': native['result']}}
                    last['facts']['poststate'] = {'systemIntegration': {
                        'claimsActualScopeAndExactCandidateConsistent': True}}
                    bind_derived_chain(material, row)

                with self.subTest(shape=shape, origin=origin):
                    result = self.fixture.assess(current, self.mutate(observe, use_native_source, parent=True))
                    self.assertEqual(result['acceptedCases'], [case['id']], result['caseRejections'])
                    a08 = result['acceptanceRequirements']['A08']
                    self.assertEqual(key in a08['missingObligations'], origin == 'foreign')
                    self.assertFalse(a08['complete'])

    @fixtures.with_fixture_history
    def test_a02_managed_writer_needs_its_own_execution_site_on_admission_and_replay(self):
        selection = 'a02-delegated-managed-selection'
        adoption = 'a02-explicit-policy-native-adoption'
        base = 'v33-dynamic-routing-current-development-02'
        current, case, _, observe = self.derived_fixture(
            function_case=base, selected=selection, graph_subject='candidate')
        criteria = {o['id']: o for o in fixtures.admission_row(
            current, 'acceptanceRequirements', 'A02')['outcomeObligations']}
        local = {'entry': case['entry'], 'actor': 'A'}
        worker = {**local, 'actor': 'B'}
        link = {**local, 'profile': {'mode': 'remote'}}
        phone = {**link, 'entry': 'chatgpt-mobile'}
        roles = {'coordinator': link, 'executor': worker}

        def retain(item, binding, key):
            row = item['contemporary']['derivedOutcomes'][0]
            row.update(obligation=key, criterion=criteria[key]['source'])
            _, facet, group, leaf = criteria[key]['pointer'].split('/')
            # Neither a previous operation nor a sibling comparison supplies
            # an execution site for the writer of this observation.
            row['chain'][0]['facts'] = {'operationId': 'earlier', 'executor': local}
            row['chain'][-1]['facts'] = {**binding, 'operationId': 'current',
                                          'comparison': {'consumer': local}, facet: {group: {leaf: True}}}
            bind_derived_chain({'sources': item.get('sources', item.get('derivedSourcePins'))}, row)

        def assess(binding, key, supported):
            report = self.fixture.assess(current, self.mutate(observe, lambda item: retain(item, binding, key)))
            self.assertEqual(report['acceptedCases'], [base], report['caseRejections'])
            item = report['currentApplicability'][base]
            self.assertEqual(key in item['derivedOutcomes'], supported)
            self.assertEqual(key in item.get('unsupportedOutcomes', []), not supported)
            self.assertEqual(key in report['acceptanceRequirements']['A02']['missingObligations'], not supported)
            return report

        only_link = {'execution': {'oneWriter': 'A', 'roles': roles}}
        adopted = {'execution': {'oneWriter': 'A', 'roles': {**roles, 'coordinator': phone, 'consumer': local}}}
        valid = assess(adopted, selection, True)
        rejected = assess(only_link, selection, False)
        for report in (valid, rejected):
            graph = self.pinned_graph(current, report, 'A02')
            self.assertTrue(graph['valid'], graph.get('error'))
        assess({'roles': {**roles, 'executor': local}}, adoption, True)
        assess({'roles': {**roles, 'cleanup': local}}, adoption, False)
        assess(only_link, 'a02-ecosystem-discovery-and-choice', True)

        # A profile is an alternate spelling for a role. Declaring a
        # different task inside it cannot locate this task's writer.
        actual = valid['currentApplicability'][base]
        original = actual['original']
        episode = original['episodeId']
        identity = {'episodeId': episode, 'case': base, 'subject': original['subject'],
                    'packageSha256': original['packageSha256'], 'taskId': 'draft',
                    'operationId': 'current'}
        variants = ({}, {'episodeId': 'other'}, {'case': 'another'},
                    {'subject': {'revision': 'f' * 40}}, {'packageSha256': 'a' * 64},
                    {'taskId': 'foreign-task'}, {'operationId': 'earlier'})
        for key in (selection, adoption):
            for name, actor in (('consumer', local), ('coordinator', phone), ('executor', worker)):
                for change in variants:
                    with self.subTest(key=key, role=name, change=change):
                        stated = {**identity, **actor.get('profile', {}), **change}
                        participants = {**roles, 'consumer': local, 'coordinator': phone,
                                        name: {**actor, 'profile': stated}}
                        check = copy.deepcopy(actual)
                        retain(check, {'taskId': 'draft', 'oneWriter': 'A', 'roles': participants}, key)
                        found = admission.derived_findings(case, criteria, original,
                            check['contemporary']['derivedOutcomes'], check['derivedSourcePins'])
                        self.assertEqual(key in found['derivedOutcomes'], not change)

        for name, binding, supported in (
                ('legacy', {}, True),
                ('executor only', {'roles': {'executor': worker}}, True),
                ('local coordination', {'roles': {**roles, 'coordinator': local}}, True),
                ('link only', only_link, False),
                ('same actor loads', {'roles': {**roles, 'executor': local}}, True),
                ('another actor adopts', {'roles': {**roles, 'consumer': worker}}, False),
                ('planned only', {'roles': roles, 'expectedRoles': {**roles, 'consumer': local}}, False),
                ('unknown site', {'roles': {**roles, 'consumer': {'actor': 'A'}}}, False),
                ('split observation', {'roles': {**roles, 'consumer': {'actor': 'A'}},
                                       'execution': {'consumer': {'entry': case['entry']}}}, True),
                ('plan supplies site', {'roles': {**roles, 'consumer': {'actor': 'A'}},
                                        'expectedRoles': {**roles, 'consumer': local}}, False),
                ('undeclared link', {'roles': {**roles, 'coordinator': {**link, 'entry': 'cx-sdk'},
                                               'consumer': local}}, False),
                ('profile', {'roles': {**roles, 'consumer': {'profile': local}}}, True),
                ('other task', {'taskId': 'draft', 'roles': {**roles, 'consumer': dict(local, taskId='other')}}, False),
                ('other episode', {'roles': {**roles, 'consumer': {**local,
                                   'profile': {'episodeId': 'other'}}}}, False),
                ('writer mismatch', {'oneWriter': 'B', 'roles': {**roles, 'coordinator': local}}, False),
                ('remote executor', {'roles': {'coordinator': local, 'executor': link}}, False),
                ('conflict', {'roles': {**roles, 'coordinator': {**link, 'mode': 'local'}}}, False)):
            with self.subTest(replay=name):
                changed = copy.deepcopy(valid)
                retain(changed['currentApplicability'][base], binding, selection)
                self.assertEqual(self.pinned_graph(current, changed, 'A02')['valid'], supported)

    def test_a02_current_interpretation_preserves_phase_identity(self):
        key = 'a02-ecosystem-discovery-and-choice'
        with self.fixture.history():
            current, case, _, observe = self.derived_fixture(
                function_case='v33-dynamic-routing-current-development-02', selected=key)
            variants = (('flat', True), ('flat', False), ('record', False), ('facet', False),
                        ('direct', False), ('wrapped', False), ('wrapped', True),
                    ('wrapped-record', False), ('nested', False), ('sibling', True),
                    ('observer', False), ('observer', True))
            for shape, same_episode in variants:
                def use_archived_source(material):
                    row = material['contemporary']['derivedOutcomes'][0]
                    node = row['chain'][-1]
                    phase = row['episodeId'] if same_episode else 'later-external-comparison'
                    mark = {'actualPhaseEpisodeId': phase}
                    observed = {'ordinaryNeedToExternalComparisonAndDispositionObserved': True}
                    facet = {'ecosystemDiscovery': observed}
                    wrapped = {'episodeId': row['episodeId'], 'value': {**facet, **mark}}
                    carrier = {'entry': case['entry'] if same_episode else 'cx-sdk'}
                    node['facts'] = {
                        'flat': mark, 'record': {'facts': mark},
                        'facet': {'effect': {**wrapped, **mark}},
                        'direct': {'effect': {**facet, **mark}},
                        'wrapped': {'effect': wrapped},
                        'wrapped-record': {'facts': {'effect': wrapped}},
                        'nested': {'effect': {'ecosystemDiscovery': {**observed, 'episodeId': phase}}},
                        'sibling': {'effect': {**facet, 'other': {'episodeId': 'different-episode'}}},
                        'observer': {'effect': {**facet, 'conditions': {'currentDecisionBinding': {
                            'episodeId': row['episodeId'], 'observerCarrier': carrier}}}},
                    }[shape]
                    bind_derived_chain(material, row)

                with self.subTest(shape=shape, same_episode=same_episode):
                    report = self.fixture.assess(current, self.mutate(observe, use_archived_source))
                    self.assertEqual(report['acceptedCases'], [case['id']], report['caseRejections'])
                    a02 = report['acceptanceRequirements']['A02']
                    self.assertEqual(key not in a02['missingObligations'], same_episode)

    @fixtures.with_fixture_history
    def test_v3_parent_derived_outcome_keeps_same_episode_joint_gate_and_a08_prerequisites(self):
        current, case, record, observe = self.derived_fixture('v33-system-integration-live-development-01')
        self.fixture.check_impact_review_time(current, case, observe, parent=True)
        frozen = copy.deepcopy(record)
        report = self.fixture.assess(current, observe)
        self.assertEqual(report['acceptedCases'], [case['id']], report['caseRejections'])
        self.assertEqual(record, frozen)
        a08 = report['acceptanceRequirements']['A08']
        self.assertNotIn('a08-same-business-complete-composition', a08['missingObligations'])
        self.assertFalse(a08['complete'])
        self.assertTrue(a08['blockedBy'])
        for kind in ('role', 'relationship', 'episode'):
            def missing(material):
                if kind == 'role':
                    material['roles'].pop()
                elif kind == 'relationship':
                    material['relationships'].pop()
                else:
                    material['relationships'][0]['episodeId'] = 'unrelated-business'
            with self.subTest(kind=kind):
                rejected = self.fixture.assess(current, self.mutate(observe, missing, parent=True))
                self.assertEqual(rejected['acceptedCases'], [])
                self.assertFalse(rejected['acceptanceRequirements']['A08']['complete'])

    def sdk_lifecycle_fixture(self, version=2):
        case_id = 'v33-codex-sdk-lifecycle-01'
        current, case, record, legacy, observe = self.contemporary_fixture(case_id)
        def observed(request):
            result = observe(request)
            if request['phase'] == 'observe':
                material = result['parentApplicability'][case_id]
                material['schema'] = 'yiyuan-accord-parent-applicability/v' + str(version)
                if version == 3:
                    material['contemporary']['derivedOutcomes'] = []
                material['roles'][0].update(responsibility='historical-execution',
                    currentActor=None, currentSources=[])
                for row in material['conditionBindings']:
                    row['responsibility'] = 'historical-execution'
                for row in material['predicateBindings']:
                    row['responsibility'] = 'actual-current-reassessment'
                material['relationships'] = []
                self.fixture.sign_parent_material(material)
            return result
        return current, case, record, legacy, observed

    @fixtures.with_fixture_history
    def test_parent_outcome_follows_selected_executor_entry_and_mode(self):
        base, key = 'v33-whole-host-lifecycle-current-development-02', 'a06-default-custom-install-load-use'
        current, case, _, observe = self.derived_fixture(base)
        desktop = 'chatgpt-desktop'
        self.assertEqual(case['conditions']['selectedModes'][desktop], ['remote'])
        packages = {p['id']: p['packageSha256'] for p in current['delivery']['hostProjections']}

        def change(item, kind):
            row = item['contemporary']['derivedOutcomes'][0]
            self.assertEqual(row['obligation'], key)
            executor = {'host': 'codex', 'entry': desktop, 'profile': {'mode': 'remote'}}
            effect = {'lifecycle': {'defaultAndCustomInstallTrustLoadUseObserved': True}}
            facts = {'subjectEntry': desktop, 'execution': {'roles': {'executor': executor}}, 'effect': effect,
                     'comparison': {'execution': {'roles': {'executor': {'entry': desktop, 'mode': 'work-local'}}}}}
            if kind in ('connected', 'receiver', 'omitted-mode', 'null-mode', 'remote-computer',
                        'receiver-profile', 'receiver-entry-only'):
                facts['subjectEntry'] = executor['entry'] = 'cx-desktop'
                executor['profile'] = {'connection': 'local'}
                facts['communication'] = {'entry': desktop, 'mode': 'remote'}
                if kind != 'connected':
                    profile = {} if kind == 'omitted-mode' else {'mode': 'remote'}
                    if kind == 'null-mode':
                        profile['mode'] = None
                    facts['execution']['roles']['consumer'] = {
                        'entry': 'chatgpt-mobile', 'host': 'codex', 'profile': profile}
                    if kind in ('receiver-profile', 'receiver-entry-only'):
                        profile['entry'] = facts['execution']['roles']['consumer'].pop('entry')
                        if kind == 'receiver-entry-only':
                            del profile['mode']
                if kind == 'remote-computer':
                    executor['profile']['mode'] = 'remote'
            elif kind == 'local':
                executor['profile']['mode'] = 'work-local'
            elif kind == 'conflicting':
                executor['mode'] = 'chat'
            elif kind == 'mobile':
                executor['entry'] = 'chatgpt-mobile'
            elif kind == 'blank':
                executor['mode'] = None
            elif kind == 'legacy':
                del executor['profile']
            elif kind == 'wrapped':
                del facts['execution']
                executor['mode'] = 'work-local'
                effect['execution'] = {'roles': {'executor': executor}}
                facts['effect'] = {'episodeId': item['original']['episodeId'], 'value': effect}
            row['chain'][-1]['facts'] = facts
            bind_derived_chain({'sources': item.get('sources', item.get('derivedSourcePins'))}, row)
            del row['currentOutcome']

        def assess(kind):
            return self.fixture.assess(current, self.mutate(observe, lambda item: change(item, kind), parent=True))

        report = self.fixture.assess(current, observe)
        self.assertEqual(report['acceptedCases'], [base], report['caseRejections'])
        self.assertIn(key, report['currentParentApplicability'][base]['derivedOutcomes'])
        view = {'observedObligations': [key], 'obligationToCase': {key: [base]},
                'caseBindings': report['caseBindings'],
                'subject': report['currentParentApplicability'][base]['current']['subject']}
        for kind in ('connected', 'receiver', 'omitted-mode', 'receiver-profile', 'receiver-entry-only',
                     'null-mode', 'remote-computer', 'remote',
                     'legacy', 'local', 'conflicting', 'mobile', 'blank', 'wrapped'):
            valid = kind in ('connected', 'receiver', 'omitted-mode', 'receiver-profile', 'receiver-entry-only')
            with self.subTest(graph=kind):
                data = copy.deepcopy(report)
                change(data['currentParentApplicability'][base], kind)
                if valid:
                    development._check_case_bindings(current, packages, data, view, pinned=True)
                else:
                    with self.assertRaises(ValueError):
                        development._check_case_bindings(current, packages, data, view, pinned=True)
            if kind in ('connected', 'receiver', 'omitted-mode', 'null-mode', 'remote-computer', 'remote', 'local'):
                with self.subTest(admission=kind):
                    actual = assess(kind)
                    self.assertEqual(actual['acceptedCases'], [base], actual['caseRejections'])
                    self.assertEqual(key in actual['currentParentApplicability'][base]['derivedOutcomes'], valid)

    @fixtures.with_fixture_history
    def test_single_entry_execution_must_match_the_original_on_admission_and_replay(self):
        current, case, _, observe = self.derived_fixture()
        base, key = case['id'], 'a01-side-inputs-preserve-goal'
        execution = case['conditions']['execution']
        packages = {p['id']: p['packageSha256'] for p in current['delivery']['hostProjections']}

        def retain(item, fields):
            row = item['contemporary']['derivedOutcomes'][0]
            row['chain'][0]['facts'].update(fields)
            bind_derived_chain({'sources': item.get('sources', item.get('derivedSourcePins'))}, row)

        def assess(fields):
            report = self.fixture.assess(current, self.mutate(observe, lambda item: retain(item, fields)))
            self.assertEqual(report['acceptedCases'], [base], report['caseRejections'])
            return report

        valid = assess({'comparison': {'execution': {'reasoning': 'low'}}})
        self.assertIn(key, valid['currentApplicability'][base]['derivedOutcomes'])
        episode = valid['currentApplicability'][base]['original']['episodeId']
        view = {'observedObligations': [key], 'obligationToCase': {key: [base]},
                'caseBindings': valid['caseBindings'], 'subject': valid['currentApplicability'][base]['current']['subject']}
        for fields, supported in [
            ({'execution': {}}, True), ({'conditions': case['conditions']}, True),
            ({'execution': {'model': execution['model'], 'goalModeActive': False}}, True),
            ({'execution': {'usageCaps': {'outputTokens': execution['usageCaps']['outputTokens']}}}, True),
            ({'model': 'business model', 'reasoning': 'business rationale'}, True),
            ({'execution': {'roles': {'coordinator': {'model': 'other'}, 'executor': {'entry': case['entry']}}}}, True),
            ({'execution': {'caseSha256': '1' * 64}}, False),
            ({'execution': {'model': 'other'}}, False),
            ({'execution': {'reasoning': 'low'}}, False),
            ({'execution': {'goalModeActive': True}}, False),
            ({'conditions': {'goalModeActive': 0}}, False),
            ({'conditions': {'execution': {'usageCaps': {'outputTokens': 1}}}}, False),
            ({'facts': {'execution': {'profile': {'model': 'other'}}}}, False),
            ({'effect': {'goalInterpretation': {'execution': {'model': None}}}}, False),
            ({'execution': {'roles': {'executor': {'profile': {'reasoning': 'low'}}}}}, False),
            ({'confirmedExecutor': {'collaborationMode': 'plan'}}, False),
            ({'execution': {'sandbox': 'read-only'}, 'executor': {'sandbox': 'workspace-write'}}, False),
            ({'conditions': {'execution': {'profile': {'sandbox': 'read-only'}}},
              'facts': {'effect': {'goalInterpretation': {'confirmedExecutor': {'sandbox': 'other'}}}}}, False),
            ({'conditions': {'liveDevelopmentBinding': {'episodeId': episode, 'actor': {'approvalPolicy': 'never'}}},
              'roles': {'executor': {'approvalPolicy': 'always'}}}, False),
            ({'execution': {'settings': {'local': True}}, 'executor': {'profile': {'settings': {'lang': 'fr'}}}}, True),
        ]:
            with self.subTest(fields=fields):
                data = copy.deepcopy(valid)
                retain(data['currentApplicability'][base], fields)
                if supported:
                    development._check_case_bindings(current, packages, data, view, pinned=True)
                else:
                    with self.assertRaises(ValueError):
                        development._check_case_bindings(current, packages, data, view, pinned=True)
        invalid = assess({'execution': {'caseSha256': '1' * 64}})['currentApplicability'][base]
        self.assertNotIn(key, invalid['derivedOutcomes'])
        self.assertIn(key, invalid['unsupportedOutcomes'])

    def test_executor_settings_without_a_prebound_worker_on_admission_and_replay(self):
        for parent, base, key, facet, leaf in (
                (False, 'v33-autonomous-continuity-live-development-01', 'a05-necessary-independent-takeover',
                 'continuity', 'necessaryFreshTakeoverObserved'),
                (True, 'v33-whole-host-lifecycle-current-development-02', 'a06-default-custom-install-load-use',
                 'lifecycle', 'defaultAndCustomInstallTrustLoadUseObserved')):
            with self.subTest(case=base), self.history():
                current, case, _, observe = self.derived_fixture(
                    base if parent else None, function_case=base, selected=key)
                self.assertNotIn('worker', case['conditions'].get('execution', {}))
                group = 'currentParentApplicability' if parent else 'currentApplicability'
                packages = {p['id']: p['packageSha256'] for p in current['delivery']['hostProjections']}
                actor = {'entry': case['entry'], 'actor': 'Alice'}
                other = {'entry': case['entry'], 'actor': 'Bob', 'model': 'other'}

                def retain(item, direct, profile):
                    row = item['contemporary']['derivedOutcomes'][0]
                    self.assertEqual(row['obligation'], key)
                    row['chain'][0]['facts']['executor'] = other  # A separate observation.
                    row['chain'][-1]['facts'] = {
                        'model': 'business model', 'comparison': {'executor': other},
                        'confirmedExecutor': {**actor, **direct, 'capture': 'selection'},
                        'execution': {'roles': {'coordinator': other, 'executor': {
                            **actor, 'profile': profile, 'capture': 'receipt'}}},
                        'effect': {facet: {leaf: True}}}
                    if parent:
                        row['chain'][-1]['facts']['execution']['model'] = 'observer model'
                    bind_derived_chain({'sources': item.get('sources', item.get('derivedSourcePins'))}, row)

                def assess(direct, profile):
                    actual = self.fixture.assess(current, self.mutate(
                        observe, lambda item: retain(item, direct, profile), parent=parent))
                    self.assertEqual(actual['acceptedCases'], [base], actual['caseRejections'])
                    return actual

                report = assess({'model': 'one'}, {'model': 'one', 'reasoning': 'low'})
                self.assertIn(key, report[group][base]['derivedOutcomes'])
                view = {'observedObligations': [key], 'obligationToCase': {key: [base]},
                        'caseBindings': report['caseBindings'], 'subject': report[group][base]['current']['subject']}
                development._check_case_bindings(current, packages, report, view, pinned=True)
                for field, left, right in (
                        ('model', 'one', 'two'), ('reasoning', 'low', 'high'),
                        ('sandbox', 'read-only', 'workspace-write'), ('goalModeActive', False, 0),
                        ('settings', {'network': True}, {'network': 1})):
                    with self.subTest(graph=field):
                        data = copy.deepcopy(report)
                        retain(data[group][base], {field: left}, {field: right})
                        with self.assertRaises(ValueError):
                            development._check_case_bindings(current, packages, data, view, pinned=True)
                rejected = assess({'sandbox': 'read-only'}, {'sandbox': 'workspace-write'})[group][base]
                self.assertNotIn(key, rejected['derivedOutcomes'])
                self.assertIn(key, rejected['unsupportedOutcomes'])

    @fixtures.with_fixture_history
    def test_derived_worker_must_preserve_declared_execution_settings_on_admission_and_replay(self):
        base = 'v33-environment-adaptation-current-capacity-02'
        key = 'a06-changed-environment-actual-adaptation'
        current, case, _, observe = self.derived_fixture(function_case=base, selected=key)
        worker = case['conditions']['execution']['worker']
        packages = {p['id']: p['packageSha256'] for p in current['delivery']['hostProjections']}

        def retain(item, settings):
            row = item['contemporary']['derivedOutcomes'][0]
            row['chain'][0]['facts']['execution'] = {'worker': {'entry': worker['entry'], **settings}}
            bind_derived_chain({'sources': item.get('sources', item.get('derivedSourcePins'))}, row)

        def assess(settings):
            report = self.fixture.assess(current, self.mutate(observe, lambda item: retain(item, settings)))
            self.assertEqual(report['acceptedCases'], [base], report['caseRejections'])
            return report

        valid = assess({'reasoning': worker['reasoning']})
        self.assertIn(key, valid['currentApplicability'][base]['derivedOutcomes'])
        view = {'observedObligations': [key], 'obligationToCase': {key: [base]},
                'caseBindings': valid['caseBindings'], 'subject': valid['currentApplicability'][base]['current']['subject']}
        development._check_case_bindings(current, packages, valid, view, pinned=True)
        for settings in ({'reasoning': 'low'}, {'sandbox': 'danger-full-access'}):
            with self.subTest(graph=settings):
                data = copy.deepcopy(valid)
                retain(data['currentApplicability'][base], settings)
                with self.assertRaises(ValueError):
                    development._check_case_bindings(current, packages, data, view, pinned=True)
        invalid = assess({'reasoning': 'low'})
        item = invalid['currentApplicability'][base]
        self.assertNotIn(key, item['derivedOutcomes'])
        self.assertIn(key, item.get('unsupportedOutcomes', []))

    def test_capacity_evidence_uses_the_declared_worker_and_observer_in_their_own_roles(self):
        policy = json.loads((Path(__file__).resolve().parents[2] / 'product/development.json')
                            .read_text(encoding='utf-8'))['acceptance']['admission']
        original = {'episodeId': 'run', 'subject': {'revision': 'a' * 40, 'tree': 'b' * 40},
                    'packageSha256': 'c' * 64, 'recordSha256': 'd' * 64, 'definitionSha256': 'e' * 64}
        for job, key in [('resource-pressure', 'a07-os-and-host-workload-adaptation'),
                         ('environment-adaptation', 'a06-changed-environment-actual-adaptation')]:
            case = next(c for c in policy['cases'] if c['id'] == f'v33-{job}-current-capacity-02')
            pointer = next(o['pointer'] for r in policy['acceptanceRequirements']
                           for o in r['outcomeObligations'] if o['id'] == key)
            execution = case['conditions']['execution']
            observer, worker = execution['entry'], execution['worker']['entry']
            self.assertEqual((observer, worker), ('cx-desktop', 'cx-sdk'))
            # Distinguish the roles even when their original models happen to match.
            execution['model'] = 'observer-model'
            _, _, group, outcome = pointer.split('/')
            roles = {'observerEntry': observer, 'subjectEntry': worker}
            actor = {'entry': worker, 'actor': 'Alice', 'profile': {'settings': {'local': True}}}
            for owner, valid in [
                (roles, True), ({'execution': execution}, True), ({'conditions': {'execution': execution}}, True),
                ({'execution': {'model': 'observer-model', 'executor': {'model': execution['worker']['model']}}}, True),
                ({'execution': {'model': execution['worker']['model']}}, False),
                ({'execution': {'worker': {'model': 'observer-model'}}}, False),
                ({'execution': {'roles': {'coordinator': {'entry': observer}, 'executor': {'entry': worker}}}}, True),
                ({'execution': {'roles': {'observer': {'profile': {'entry': observer}},
                                          'executor': {'profile': {'entry': worker}}}}}, True),
                ({'confirmedExecutor': {'entry': worker, 'profile': {'entry': observer}}}, False),
                ({'executor': {'entry': worker}}, True),
                ({'execution': {'worker': {'entry': worker, 'reasoning': 'medium'}}}, True),
                ({'execution': {'worker': {'entry': worker, 'reasoning': 'low'}}}, False),
                ({'execution': {'worker': {'entry': worker, 'sandbox': 'danger-full-access'}}}, False),
                ({'execution': {'worker': {'businessNetwork': 0}}}, False),
                ({'execution': {'roles': {'executor': {'profile': {'approvalPolicy': 'always'}}}}}, False),
                ({'confirmedExecutor': {'model': 'other'}}, False),
                ({'confirmedExecutor': actor, 'executor': {'profile': {'settings': {'lang': 'fr'}}}}, True),
                ({'confirmedExecutor': actor, 'executor': {'profile': {'settings': {'local': False}}}}, False),
                ({'confirmedExecutor': actor, 'executor': {'settings': {'local': 1}}}, False),
                ({'confirmedExecutor': actor, 'executor': {'actor': ''}}, False),
                ({'worker': actor, 'conditions': {'execution': {'executor': {'actor': 'Bob'}}}}, False),
                ({'worker': actor, 'comparison': {'executor': {'actor': 'Bob'}}}, True),
                ({'comparison': {'execution': {'worker': {'reasoning': 'low'}}}}, True),
                ({'executor': {'entry': observer}}, False),
                ({'execution': {'worker': {'entry': worker, 'profile': {'mode': 'remote'}}}}, False),
                ({'execution': {'roles': {'executor': {'entry': observer}}}}, False),
                ({'execution': {'roles': {'executor': {'host': 'antigravity', 'entry': worker}}}}, False),
                ({'entry': worker, **roles}, False), ({'subjectEntry': observer}, False),
                ({'observerEntry': worker}, False), ({'execution': {'entry': worker}}, False),
                ({'conditions': {'execution': {'worker': {'entry': observer}}}}, False),
                ({'execution': {'worker': {'host': 'antigravity'}}}, False),
                ({'execution': {'worker': None}}, False),
                ({'comparison': {'observerEntry': worker, 'subjectEntry': observer}}, True),
            ]:
                with self.subTest(job=job, owner=owner, valid=valid):
                    facts = {'effect': {group: {outcome: True, **owner}}}
                    self.assertIs(admission._source_outcome(facts, pointer, original, case),
                                  True if valid else admission._FOREIGN_SOURCE)

    def test_sdk_lifecycle_complete_contemporary_bridge_preserves_original_identity(self):
        for version in (2, 3):
            with self.subTest(version=version), self.fixture.history():
                current, case, record, _, observe = self.sdk_lifecycle_fixture(version)
                original, original_case, phases = copy.deepcopy(record), copy.deepcopy(case), []
                def checked(request):
                    phases.append(request['phase'])
                    result = observe(request)
                    if request['phase'] == 'observe':
                        material = result['parentApplicability'][case['id']]
                        self.assertEqual(len(material['predicateBindings']), 21)
                        self.assertEqual([(r['entry'], r['mode']) for r in material['roles']], [('cx-sdk', None)])
                        self.assertEqual(material['original']['qualification']['claim'], 'package-lifecycle')
                        self.assertTrue(material['original']['qualification']['knownFailuresAndLimits'])
                    return result
                report = self.fixture.assess(current, checked)
                self.assertEqual(report['acceptedCases'], [case['id']], report['caseRejections'])
                self.assertEqual(report['errors'], [])
                self.assertEqual(phases, ['observe', 'recheck'])
                self.assertEqual(record, original)
                self.assertEqual(case, original_case)
                self.assertEqual(case['conditions']['execution']['resourceController'], 'windows-job-object')
                supported = report['currentParentApplicability'][case['id']]
                self.assertIn('complete-package-changed', supported['reconciledReasons'])
                packages = {p['id']: p['packageSha256'] for p in current['delivery']['hostProjections']}
                view = {'observedObligations': list(report.get('obligationToCase', {})),
                        'obligationToCase': report.get('obligationToCase', {}),
                        'subject': supported['current']['subject'], 'caseBindings': report['caseBindings']}
                development._check_case_bindings(current, packages, report, view, pinned=True)
                for damage in ('missing', 'downgrade', 'version', 'kind', 'direct',
                               'outcome', 'context', 'qualification', 'analysis', 'source-delta',
                               'same-package', 'same-tree', 'same-definition', 'same-version'):
                    altered = copy.deepcopy(report)
                    item = altered['currentParentApplicability'][case['id']]
                    finding = item['contemporary']['contributions'][0]
                    if damage in ('same-package', 'same-tree', 'same-definition', 'same-version'):
                        old, now = item['original'], item['current']
                        old['subject']['revision'] = now['subject']['revision']
                        if damage != 'same-tree':
                            old['subject']['tree'] = now['subject']['tree']
                        old['qualification']['subject'] = copy.deepcopy(old['subject'])
                        for field in ('definitionSha256', 'packageSha256'):
                            if not field.startswith(damage[5:]):
                                old[field] = now[field]
                        if damage != 'same-version':
                            item['definitionComparison']['originalVersion'] = item['definitionComparison']['currentVersion']
                        if damage == 'same-definition':
                            old['definitionSha256'] = 'c' * 64
                    elif damage == 'outcome':
                        finding['currentSources'] = finding['originalSources']
                    elif damage == 'context':
                        item['current']['context']['authority'] = finding['originalSources']
                    elif damage == 'qualification':
                        item['original']['qualification']['sources'] = finding['currentSources']
                    elif damage == 'analysis':
                        item['contemporary']['normativeDifferences'][0]['sources'] = finding['currentSources']
                    elif damage == 'source-delta':
                        item['contemporary']['sourceDelta']['source'] = finding['currentSources'][0]
                    elif damage == 'direct':
                        altered['currentApplicability'] = {case['id']: item}
                        del altered['currentParentApplicability'][case['id']]
                        for binding in item['conditionBindings']:
                            del binding['role'], binding['originalSources']
                        for field in ('predicateBindings', 'roles', 'relationships'):
                            del item[field]
                        item['claimLimit'] = 'historical-single-entry-function-current-applicability-not-new-execution-or-parent-coverage'
                    elif damage == 'version':
                        item['definitionComparison']['currentVersion'] = 'unrelated'
                    elif damage == 'kind':
                        item['definitionComparison']['kind'] = 'unsupported'
                    else:
                        del item['contemporary']
                        if damage == 'missing':
                            del item['definitionComparison']
                        else:
                            item['definitionComparison']['kind'] = 'same-base-artifact-identity'
                    with self.subTest(report=damage), self.assertRaises(ValueError):
                        development._check_case_bindings(current, packages, altered, view, pinned=True)
                rows = supported['contemporary']['contributions']
                for mutation in ('missing', 'duplicate', 'pointer', 'contradicted', 'unresolved', 'source', 'basis'):
                    changed = copy.deepcopy(rows)
                    if mutation == 'missing':
                        changed.pop()
                    elif mutation == 'duplicate':
                        changed.append(changed[0])
                    elif mutation == 'pointer':
                        changed[0]['pointer'] = '/absent'
                    elif mutation == 'source':
                        changed[0]['currentSources'] = []
                    elif mutation == 'basis':
                        changed[0]['basis'] = ''
                    else:
                        changed[0]['disposition'] = mutation
                    with self.subTest(mutation=mutation), patch.dict(supported['contemporary'], contributions=changed):
                        with self.assertRaises(ValueError):
                            development._check_case_bindings(current, packages, report, view, pinned=True)
                for change in ('roles', 'entry', 'predicate', 'relationship', 'mode', 'pointer'):
                    with self.subTest(corruption=change):
                        broken = copy.deepcopy(report)
                        retained = broken['currentParentApplicability'][case['id']]
                        if change == 'roles':
                            retained['roles'].clear()
                        elif change == 'entry':
                            retained['roles'][0]['entry'] = 'cx-cli'
                        elif change == 'mode':
                            retained['roles'][0]['mode'] = 'undocumented'
                        elif change == 'predicate':
                            retained['predicateBindings'].pop()
                        elif change == 'pointer':
                            retained['conditionBindings'][0]['role'] = 'absent'
                        else:
                            retained['relationships'].append({'kind':'unknown'})
                        with self.assertRaises(ValueError):
                            development._check_case_bindings(current, packages, broken, view, pinned=True)
                for change in ('decision', 'missing', 'stage', 'case', 'host', 'qualifiedAt',
                               'responsibility', 'failure', 'resolution'):
                    with self.subTest(corruption=change):
                        broken = copy.deepcopy(report)
                        retained = broken['currentParentApplicability'][case['id']]
                        if change == 'missing':
                            del retained['original']
                        elif change == 'host':
                            row = next(r for r in retained['conditionBindings'] if r['pointer'] == '/execution/host')
                            row['originalValue'] = 'antigravity'
                        elif change == 'responsibility':
                            row = next(r for r in retained['conditionBindings'] if r['pointer'] == '/execution/entry')
                            row['responsibility'] = 'unknown'
                        elif change in ('failure', 'resolution'):
                            row = retained['original']['qualification']['knownFailuresAndLimits'][0]
                            if change == 'failure':
                                row['disposition'] = 'unresolved'
                            else:
                                row.update(disposition='resolved-before-final-case-qualification', resolutionSources=[])
                        else:
                            retained['original']['qualification'][change] = 'rejected'
                        with self.assertRaises(ValueError):
                            development._check_case_bindings(current, packages, broken, view, pinned=True)
                self.assertFalse(report['functionalCompletion'])
                self.assertFalse(report['candidateEligible'])
                self.assertFalse(report['acceptanceRequirements']['A06']['complete'])

    @fixtures.with_fixture_history
    def test_sdk_lifecycle_bridge_rejects_incomplete_or_misbound_sources(self):
        current, case, record, legacy, observe = self.sdk_lifecycle_fixture(3)
        for route in (legacy, self.fixture.replay([record])):
            self.assertEqual(self.fixture.assess(current, route)['acceptedCases'], [])
        mutations = {
            'predicate': lambda material: material['predicateBindings'].pop(),
            'condition': lambda material: material['conditionBindings'].pop(),
            'role': lambda material: material['roles'].clear(),
            'wrong-role': lambda material: material['roles'][0].update(entry='cx-cli'),
            'duplicate-role': lambda material: material['roles'].append(copy.deepcopy(material['roles'][0])),
            'current-consequence': lambda material: material['differences'][0].update(currentConsequences=[]),
            'source-delta': lambda material: material['differences'].pop(),
            'normative-delta': lambda material: material['contemporary']['normativeDifferences'].pop(),
            'missing-contribution': lambda material: material['contemporary']['contributions'].pop(),
            'f990-insufficient-bridge': lambda material: material['contemporary']['contributions'][0].update(
                disposition='unresolved', currentSources=[]),
            'qualification': lambda material: material['original']['qualification'].update(decision='not-run'),
            'original-final-source': lambda material: material['original']['qualification'].update(finalOutcomeSources=[]),
            'negative-disposition': lambda material: material['original']['qualification']['knownFailuresAndLimits'][0].update(
                disposition='silently-ignored'),
            'old-package': lambda material: material['original'].update(packageSha256='0' * 64),
            'current-package': lambda material: material['current'].update(packageSha256='0' * 64),
            'expired-review': lambda material: material['reviewBundle']['reviews'][0].update(reviewedAt='2000-01-01T00:00:00Z'),
            'review-axis': lambda material: material['reviewBundle']['reviews'].pop(),
            'posix-count-is-not-zero': lambda material: next(r for r in material['predicateBindings']
                if r['pointer'] == '/cleanup/ownedProcesses').update(currentValue=None),
            'wrong-controller': lambda material: next(r for r in material['conditionBindings']
                if r['pointer'] == '/execution/resourceController').update(currentValue='posix-session-process-group'),
            'unsourced-derived-outcome': lambda material: material['contemporary']['derivedOutcomes'].append({}),
        }
        for kind, change in mutations.items():
            with self.subTest(rejection=kind):
                report = self.fixture.assess(current, self.mutate(observe, change, parent=True))
                self.assertEqual(report['acceptedCases'], [], kind)
                self.assertIn(case['id'], report['caseRejections'])
        def drift(rows):
            rows[case['id']]['contemporary']['sourceDelta']['sha256'] = '0' * 64
        report = self.fixture.assess(current, self.mutate(observe, lambda material: None, parent=True, recheck=drift))
        self.assertIn('current-applicability-changed', report['caseRejections'][case['id']])
        # Structural rejection does not authenticate arbitrary source claims.
        def hot_record(request):
            result = observe(request)
            if request['phase'] == 'observe':
                result['records'][0]['conditions']['execution'].update(
                    resourceController='posix-session-process-group', caseVariant='hot-reload')
                result['records'][0]['facts']['cleanup']['value']['ownedProcesses'] = None
            return result
        self.assertEqual(self.fixture.assess(current, hot_record)['acceptedCases'], [])
        def ordinary_channel(request):
            result = observe(request)
            result['currentApplicability'] = result.pop('parentApplicability')
            return result
        self.assertEqual(self.fixture.assess(current, ordinary_channel)['acceptedCases'], [])
        protected = self.fixture.root / 'README.md'
        before = protected.read_bytes()
        def changed_after_recheck(request):
            result = observe(request)
            if request['phase'] == 'recheck': protected.write_bytes(before + b'\nchanged after observation\n')
            return result
        try:
            self.assertEqual(self.fixture.assess(current, changed_after_recheck)['acceptedCases'], [])
        finally:
            protected.write_bytes(before)
        original_case = copy.deepcopy(case)
        case['conditions']['execution']['limits']['providerRequests'] = 6
        self.fixture.commit(current)
        self.assertEqual(self.fixture.assess(current, observe)['acceptedCases'], [])
        self.assertEqual(record['conditions'], original_case['conditions'])

    def test_sdk_route_does_not_open_other_complete_case_claims(self):
        for case_id in ('v33-codex-sdk-scoped-exposure-01', 'v33-cli-readme-semantic-review-20261020-01',
                        'synthetic-other-lifecycle'):
            with self.subTest(case=case_id), self.fixture.history():
                saved = self.fixture.contract
                if case_id == 'synthetic-other-lifecycle':
                    changed = copy.deepcopy(saved)
                    policy = changed['acceptance']['admission']
                    extra = copy.deepcopy(next(c for c in policy['cases'] if c['id'] == 'v33-codex-sdk-lifecycle-01'))
                    scope = copy.deepcopy(next(c for c in policy['scopes'] if c['id'] == extra['scope']))
                    extra.update(id=case_id, scope=case_id)
                    scope['id'] = case_id
                    policy['cases'].append(extra)
                    policy['scopes'].append(scope)
                    self.fixture.contract = changed
                try:
                    current, case, _, _, observe = self.contemporary_fixture(case_id)
                finally:
                    self.fixture.contract = saved
                for version in (2, 3):
                    def schema(material):
                        material['schema'] = 'yiyuan-accord-parent-applicability/v' + str(version)
                        if version == 3: material['contemporary']['derivedOutcomes'] = []
                    report = self.fixture.assess(current, self.mutate(observe, schema, parent=True))
                    self.assertEqual(report['acceptedCases'], [])
                    self.assertIn('current-applicability-unsupported', report['caseRejections'][case_id])

    @fixtures.with_fixture_history
    def test_explicit_current_review_retains_original_effect_without_new_outcome(self):
        current, case, record, legacy, observe = self.contemporary_fixture()
        self.fixture.check_impact_review_time(current, case, observe)
        frozen = copy.deepcopy(record)
        old = self.fixture.assess(current, legacy)
        self.assertEqual(old['acceptedCases'], [])
        self.assertIn('current-applicability-unsupported', old['caseRejections'][case['id']])
        report = self.fixture.assess(current, observe)
        self.assertEqual(report['acceptedCases'], [case['id']], report['caseRejections'])
        self.assertEqual(report['errors'], [])
        self.assertEqual(record, frozen)
        self.assertIn('a01-contemporary-still-missing',
                      report['acceptanceRequirements']['A01']['missingObligations'])
        self.assertFalse(report['functionalCompletion'])
        self.assertFalse(report['candidateEligible'])

    @fixtures.with_fixture_history
    def test_reviewed_partial_original_effects_do_not_admit_a_whole_case(self):
        current, case, _, _, observe = self.contemporary_fixture()
        for change in ('missing', 'unresolved', 'contradicted'):
            def partial(material):
                rows = material['contemporary']['contributions']
                if change == 'missing':
                    rows.pop()
                else:
                    rows[-1].update(disposition=change, currentSources=[])
            with self.subTest(change=change):
                report = self.fixture.assess(current, self.mutate(observe, partial))
                self.assertEqual(report['acceptedCases'], [])
                self.assertIn('current-contribution-incomplete', report['caseRejections'][case['id']])
                self.assertFalse(report['functionalCompletion'])

    @fixtures.with_fixture_history
    def test_complete_normative_source_and_current_evidence_cannot_be_omitted(self):
        current, case, _, _, observe = self.contemporary_fixture()
        def wrong(material, kind):
            section = material['contemporary']
            if kind == 'outside-source':
                material['differences'] = [row for row in material['differences']
                    if row['path'] != 'scripts/contemporary-outside-oracle.py']
            elif kind == 'source-hash':
                material['sources']['complete-source-delta']['sha256'] = '0' * 64
            elif kind == 'normative':
                section['normativeDifferences'].pop()
            elif kind == 'ordered-array':
                row = next(row for row in section['normativeDifferences']
                           if row['pointer'].endswith('/ordered'))
                row['newSha256'] = row['oldSha256']
            elif kind == 'duplicate':
                section['contributions'].append(copy.deepcopy(section['contributions'][0]))
            elif kind == 'no-current-source':
                section['contributions'][0]['currentSources'] = ['final']
            elif kind == 'malformed':
                section['normativeDifferences'][0]['impact'] = []
            elif kind == 'review':
                material['reviewBundle']['reviews'].pop()
        for kind in ('outside-source', 'source-hash', 'normative', 'ordered-array',
                     'duplicate', 'no-current-source', 'malformed', 'review'):
            with self.subTest(kind=kind):
                report = self.fixture.assess(current, self.mutate(
                    observe, lambda material: wrong(material, kind)))
                self.assertEqual(report['acceptedCases'], [])
        def changed(rows):
            rows[case['id']]['contemporary']['sourceDelta']['sha256'] = '0' * 64
        report = self.fixture.assess(current, self.mutate(observe, lambda material: None, recheck=changed))
        self.assertIn('current-applicability-changed', report['caseRejections'][case['id']])

    def test_normative_reference_diagnostics_preserve_rejection_precedence(self):
        for parent in (None, 'v33-system-integration-live-development-01'):
            with self.subTest(parent=parent), self.fixture.history():
                current, case, record, _, observe = self.contemporary_fixture(parent)
                frozen = copy.deepcopy(record)
                self.assertEqual(self.fixture.assess(current, observe)['acceptedCases'], [case['id']])
                for variant in ('analysis', 'current', 'hash', 'impact', 'unknown', 'duplicate', 'unhashable'):
                    def wrong(material):
                        row = material['contemporary']['normativeDifferences'][0]
                        row['sources'].append('actual')
                        if variant == 'current':
                            row['sources'] = ['analysis']
                            row['currentConsequences'].append('analysis')
                        elif variant == 'hash': row['newSha256'] = '0' * 64
                        elif variant == 'impact': row['impact'] = []
                        elif variant == 'unknown': row['sources'].append('private-source-canary')
                        elif variant == 'duplicate': row['sources'].append('actual')
                        elif variant == 'unhashable': row['sources'].append({})
                    with self.subTest(variant=variant):
                        report = self.fixture.assess(current, self.mutate(observe, wrong, parent=bool(parent)))
                        code = {'analysis': 'source-analysis-reference-kind-mismatch',
                                'current': 'current-observation-reference-kind-mismatch'}.get(variant)
                        self.assertEqual(report['caseRejections'][case['id']],
                            sorted(['current-applicability-unsupported'] + ([code] if code else [])))
                        self.assertEqual(report['acceptedCases'], [])
                        self.assertFalse(report['candidateEligible'])
                        self.assertNotIn('private-source-canary', repr(report))
                        self.assertEqual(record, frozen)

    def test_parent_retains_complete_roles_predicates_and_same_episode_chain(self):
        parent = 'v33-system-integration-live-development-01'
        with self.fixture.history():
            current, case, record, _, observe = self.contemporary_fixture(parent)
            self.fixture.check_impact_review_time(current, case, observe, parent=True)
            report = self.fixture.assess(current, observe)
            self.assertEqual(report['acceptedCases'], [parent], report['caseRejections'])
            self.assertEqual(report['currentParentApplicability'][parent]['original']['episodeId'], record['episodeId'])
            self.assertFalse(report['acceptanceRequirements']['A08']['complete'])
            for kind in ('role', 'predicate', 'episode'):
                def incomplete(material):
                    if kind == 'role':
                        material['roles'].pop()
                    elif kind == 'predicate':
                        material['predicateBindings'].pop()
                    else:
                        material['relationships'][0]['episodeId'] = 'a-different-business'
                with self.subTest(kind=kind):
                    report = self.fixture.assess(current, self.mutate(observe, incomplete, parent=True))
                    self.assertEqual(report['acceptedCases'], [])

    def test_parent_can_reassess_original_selection_after_work_local_deferral(self):
        for case_id, requirement in [('v33-system-integration-live-development-01', 'A08'),
                                     ('v33-whole-host-lifecycle-current-development-02', 'A06')]:
            with self.subTest(case=case_id), self.fixture.history():
                self.check_work_local_deferral(case_id, requirement)

    def check_work_local_deferral(self, case_id, requirement):
        old = json.loads(self.git('show', '63959eea:product/development.json'))
        new = json.loads(self.git('show', '79807cbc:product/development.json'))
        saved = self.fixture.contract
        self.fixture.contract = old
        try:
            contract, case, record, _, observe = self.contemporary_fixture(
                case_id, current_policy=new['acceptance']['admission'])
        finally:
            self.fixture.contract = saved

        def defer(material, value=None, *, historical=False):
            material['roles'] = [role for role in material['roles']
                                 if (role['entry'], role['mode']) != ('chatgpt-desktop', 'work-local')]
            observer = next(role for role in material['roles'] if role['entry'] == case['entry'] and role['mode'] is None)
            if historical:
                observer.update(responsibility='historical-execution', currentActor=None, currentSources=[])
            row = next(row for row in material['conditionBindings'] if row['pointer'] == '/selectedModes/chatgpt-desktop/0')
            row.update(role=observer['id'], currentValue=value, responsibility='actual-current-reassessment')

        result = self.fixture.assess(contract, self.mutate(observe, defer, parent=True))
        self.assertEqual(result['acceptedCases'], [case_id], result['caseRejections'])
        self.assertEqual(result['currentParentApplicability'][case_id]['original']['recordSha256'], digest(record))
        self.assertFalse(result['acceptanceRequirements'][requirement]['complete'])
        for invalid in ({'value': 'remote'}, {'historical': True}):
            bad = self.mutate(observe, lambda material: defer(material, **invalid), parent=True)
            with self.subTest(invalid=invalid):
                self.assertEqual(self.fixture.assess(contract, bad)['acceptedCases'], [])

    @fixtures.with_fixture_history
    def test_current_review_cannot_change_the_original_case_or_grant_authority(self):
        current, case, _, _, observe = self.contemporary_fixture()
        original_case = copy.deepcopy(case)
        original_authority = copy.deepcopy(current['authority'])
        for kind in ('condition', 'expected', 'oracle', 'authority'):
            case.clear()
            case.update(copy.deepcopy(original_case))
            current['authority'] = copy.deepcopy(original_authority)
            if kind == 'condition':
                case['conditions']['newExecutionPremise'] = 'changed'
            elif kind == 'expected':
                case['expected']['effect']['newClaim'] = True
            elif kind == 'oracle':
                case['oracleFiles'].append('README.md')
            else:
                current['authority']['conditionalRelease']['decision'] = 'not-authorized'
            self.fixture.commit(current)
            with self.subTest(kind=kind):
                report = self.fixture.assess(current, observe)
                self.assertEqual(report['acceptedCases'], [])

    def test_special_source_and_lifecycle_cases_do_not_enter_the_function_bridge(self):
        for case_id in ('v33-codex-sdk-lifecycle-01', 'v33-openai-entry-applicability-01',
                        'v33-codex-entry-coverage-01'):
            with self.subTest(case=case_id), self.fixture.history():
                current, case, _, _, observer = self.contemporary_fixture(function_case=case_id)
                report = self.fixture.assess(current, observer)
                self.assertEqual(report['acceptedCases'], [])
                self.assertIn('current-applicability-unsupported', report['caseRejections'][case['id']])

    def second_record_observer(self, current, record, observe):
        """Capture another genuine synthetic old record through the public seam."""
        helper = self.fixture
        current_revision = self.git('rev-parse', 'HEAD').decode().strip()
        old = json.loads(self.git('show', record['evaluatedRevision'] + ':product/development.json'))
        helper.git('checkout', '--quiet', '--detach', record['evaluatedRevision'])
        try:
            capture, records = helper.capture()
            result = helper.assess(old, capture)
            second = next(row for row in records() if row['case'] ==
                          'v33-goal-authority-correction-steering-01')
            self.assertIn(second['case'], result['acceptedCases'])
        finally:
            helper.git('checkout', '--quiet', '--detach', current_revision)
        case = next(row for row in current['acceptance']['admission']['cases'] if row['id'] == second['case'])
        state = {}
        def wrapper(request):
            result = observe(request)
            if request['phase'] == 'recheck':
                material = state['material']
                result['currentApplicability'][second['case']] = {
                    'evidenceSha256': digest({key: value for key, value in material.items() if key != 'reviewBundle'}),
                    **{key: copy.deepcopy(material[key]) for key in ['current', 'conditionBindings', 'contemporary']}}
                return result
            result['records'].append(copy.deepcopy(second))
            material = copy.deepcopy(next(iter(result['currentApplicability'].values())))
            original = material['original']
            original.update(recordSha256=digest(second), **{key: second[key] for key in
                ['definitionSha256', 'packageSha256', 'episodeId']})
            original['qualification'].update(case=case['id'], scope=case['scope'],
                recordSha256=digest(second), episodeId=second['episodeId'])
            material['sources']['final']['sha256'] = digest({'syntheticFinalCaseAccepted': case['id']})
            material['current']['definitionSha256'] = request['cases'][case['id']]['definitionSha256']
            material['conditionBindings'] = [{'pointer': pointer, 'originalValue': value,
                'responsibility': 'continuing-applicability', 'currentValue': copy.deepcopy(value),
                'basis': 'Actual synthetic continuing condition.', 'sources': ['actual']}
                for pointer, value in admission._condition_leaves(case['conditions']).items()]
            leaves = admission._condition_leaves(case['expected'])
            for row in material['contemporary']['normativeDifferences']:
                row['affectedPointers'] = sorted(leaves)
            material['contemporary']['contributions'] = [{'pointer': pointer,
                'disposition': 'current-applicable', 'originalSources': ['final'], 'currentSources': ['actual'],
                'basis': 'This original synthetic leaf remains applicable.'} for pointer in sorted(leaves)]
            helper.sign_parent_material(material)
            state['material'] = material
            result['currentApplicability'][case['id']] = material
            return result
        return wrapper, second['case']

    @fixtures.with_fixture_history
    def test_all_read_limits_failed_attempts_and_success_only_assessment_cache(self):
        current, case, record, _, observe = self.contemporary_fixture()
        # Five distinct legal blobs exceed 4MiB independently of repository
        # source size; each remains below 1MiB. These are owned source
        # fixtures, not a replay or an executable workload.
        for index in range(5):
            (self.fixture.root / f'docs/contemporary-{index}.txt').write_bytes(bytes([65 + index]) * 900000)
        self.fixture.commit(current)
        observer, second = self.second_record_observer(current, record, observe)
        changes = self.git('diff', '--raw', '--no-abbrev', '-z', '--no-renames',
                           record['evaluatedRevision'], 'HEAD', '--').split(b'\0')[:-1]
        blobs = set()
        for row in changes[::2]:
            blobs.update(value for value in row.decode().split()[2:4] if value != '0' * 40)
        sizes = {blob: int(self.git('cat-file', '-s', blob)) for blob in blobs}
        self.assertGreater(sum(sizes.values()), 4194304)
        package = 'plugins/yiyuan-accord-codex'
        package_files = package_bytes = 0
        for revision in [record['evaluatedRevision'], 'HEAD']:
            rows = self.git('ls-tree', '-r', '-l', revision, '--', package).decode().splitlines()
            package_files += len(rows)
            package_bytes += sum(int(row.split('\t')[0].split()[3]) for row in rows)
        actual = admission._bounded_git_bytes
        batches = []
        seen_sizes = [False]
        def boundary(root, args, limit, stdin=None):
            if '--batch-check' in args:
                seen_sizes[0] = True
            # Only the object IDs from --batch-check belong to this budget.
            if seen_sizes[0] and '--batch' in args and b':' not in stdin:
                batch = stdin.decode().splitlines()
                batches.append(batch)
            return actual(root, args, limit, stdin)
        with patch.object(admission, '_bounded_git_bytes', side_effect=boundary):
            report = self.fixture.assess(current, observer)
        self.assertEqual(report['acceptedCases'], sorted([case['id'], second]), report['caseRejections'])
        self.assertGreater(len(batches), 1)
        self.assertEqual(sum(map(len, batches)), len(sizes))
        self.assertTrue(all(len(batch) <= 256 and sum(sizes[blob] for blob in batch) <= 4194304
                            for batch in batches))
        # A new assessment must re-read its immutable evidence; no cache
        # survives a new caller observation/recheck window.
        batches.clear()
        seen_sizes[0] = False
        with patch.object(admission, '_bounded_git_bytes', side_effect=boundary):
            again = self.fixture.assess(current, observer)
        self.assertEqual(again['acceptedCases'], report['acceptedCases'])
        self.assertEqual(sum(map(len, batches)), len(sizes))
        for name, maximum in [('_PACKAGE_ASSESSMENT_CALLS', 10),
            ('_PACKAGE_ASSESSMENT_FILES', package_files + len(sizes)),
            ('_PACKAGE_ASSESSMENT_BYTES', package_bytes + sum(sizes.values()))]:
            fail = [True]
            seen_sizes[0] = False
            def unavailable(root, args, limit, stdin=None):
                if '--batch-check' in args:
                    seen_sizes[0] = True
                if seen_sizes[0] and '--batch' in args and b':' not in stdin and fail[0]:
                    fail[0] = False
                    raise OSError('Synthetic failure at the external Git read boundary')
                return actual(root, args, limit, stdin)
            with self.subTest(bound=name), patch.object(admission, name, maximum), \
                    patch.object(admission, '_bounded_git_bytes', side_effect=unavailable):
                failed = self.fixture.assess(current, observer)
                self.assertFalse(fail[0], failed['errors'])
                self.assertEqual(failed['acceptedCases'], [])
        # An oversized source outside the old oracle/package/core closure
        # is rejected before any batch can overrun the per-blob bound.
        (self.fixture.root / 'docs/contemporary-too-large.txt').write_bytes(b'x' * 1048577)
        self.fixture.commit(current)
        oversized = self.fixture.assess(current, observe)
        self.assertEqual(oversized['acceptedCases'], [])


if __name__ == '__main__':
    unittest.main()
