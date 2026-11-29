"""Bounded supplementary execution evidence, conditional on caller provenance.

Hashes establish identity, never native origin, historical prebinding or semantic
sufficiency. The trusted observer and exact independent review own those facts.
This channel neither admits cases nor joins episodes into parent claims.
"""
import copy
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess


_ALLOWED = {
    'a02-delegated-managed-selection', 'a02-explicit-policy-native-adoption',
}
_SCOPE = 'v33-dynamic-model-routing'


def _selected_role_entry(contract, role):
    scope = next(row for row in contract['acceptance']['admission']['scopes']
                 if row['id'] == 'v33-openai-entry-applicability')
    entry = role['entry']
    disposition = scope['conditions']['entryDispositions'].get(entry, {})
    if disposition.get('status') != 'selected' or not any(
        row['id'] == entry and row['host'] == role['host']
        for row in contract['capabilityMap']['entrySurfaces']['rows']
    ):
        return False
    mode = role['profile'].get('mode')
    modes = disposition.get('modes')
    return modes is None or isinstance(mode, str) and modes.get(mode, {}).get('status') == 'selected'


def evaluate(root, witness, contract, cases, records, admitted, subject, budget, now, candidate_time,
             *, package_snapshots=None):
    if isinstance(witness, dict) and witness.get('schema') == 'yiyuan-accord-obligation-execution-evidence/v2':
        return _independent(root, witness, contract, subject, budget, now, candidate_time)
    goal = isinstance(witness, dict) and witness.get('schema') == 'yiyuan-accord-obligation-execution-evidence/v3'
    # Local import keeps the seam internal and reuses the existing bounded source
    # readers, review policy and canonical identity rather than another verifier.
    from . import admission as a

    def require(value, *codes):
        if not value:
            if codes:
                raise a._CaseRejection(*codes)
            raise ValueError('unsupported supplementary execution')

    fields = {
        'schema', 'base', 'obligations', 'execution', 'chain', 'sources', 'quality',
        'knownFailuresAndLimits', 'current', 'differences', 'normativeDifferences', 'reviewBundle'}
    if not goal:
        fields.add('invocationEvidence')
    require(isinstance(witness, dict) and set(witness) == fields)
    require(witness['schema'] == ('yiyuan-accord-obligation-execution-evidence/v3' if goal
                                else 'yiyuan-accord-obligation-execution-evidence/v1'))
    if goal:
        require(contract['acceptance']['admission'].get('supplementalGoalEvidence') == a._SUPPLEMENTAL_GOAL_POLICY)
    base = witness['base']
    require(isinstance(base, dict) and set(base) == {'case', 'recordSha256'})
    key = base['case']
    require(isinstance(key, str) and key in cases and key in records)
    require(key in admitted, 'supplementary-base-case-not-admitted')
    case, record = cases[key], records[key]
    require(case['scope'] == ('v33-goal-authority-correction' if goal else _SCOPE) and a._impact_eligible(contract, case)
            and base['recordSha256'] == a._hash(record))
    if goal:
        require(key == a._SUPPLEMENTAL_GOAL_POLICY['baseCase'] and case['entry'] == 'cx-cli')
    allowed = {a._SUPPLEMENTAL_GOAL_POLICY['obligation']} if goal else _ALLOWED
    obligations = {row['id']: row for requirement in contract['acceptance']['admission']['acceptanceRequirements']
                   if requirement['id'] == ('A01' if goal else 'A02') for row in requirement['outcomeObligations']}
    rows = witness['obligations']
    require(isinstance(rows, list) and 1 <= len(rows) <= len(allowed))
    selected = []
    for row in rows:
        require(isinstance(row, dict) and set(row) == {'id', 'criterion'})
        oid = row['id']
        require(isinstance(oid, str) and oid in allowed and oid in obligations and oid not in selected)
        obligation = obligations[oid]
        require(obligation['scope'] == case['scope'] and obligation['claim'] == 'function'
                and row['criterion'] == obligation['source'] and row['criterion']['path'] in case['oracleFiles'])
        selected.append(oid)
    sources = witness['sources']
    require(isinstance(sources, dict) and 1 <= len(sources) <= 128)
    refs = _source_references(sources, require)

    execution = witness['execution']
    common_keys = () if goal else ('managedSkill', 'sourcePolicy')
    execution_fields = {'subject', 'packageSha256', 'episodeId', 'operationId', 'roles'} | set(common_keys)
    if goal:
        execution_fields.add('inputMode')
    require(isinstance(execution, dict) and set(execution) == execution_fields)
    require(all(a._text(execution[k]) for k in ('episodeId', 'operationId'))
            and execution['episodeId'] != record['episodeId'])
    roles = execution['roles']
    required_roles = {'coordinator', 'executor', 'consumer', 'cleanup'} | ({'requester'} if goal else set())
    require(isinstance(roles, dict) and set(roles) == required_roles)

    for role in roles.values():
        require(isinstance(role, dict) and set(role) == {'actor', 'host', 'entry', 'profile'}
                and all(a._text(role[k]) for k in ('actor', 'host', 'entry'))
                and role['host'] == case['host'] and isinstance(role['profile'], dict) and bool(role['profile'])
                and _selected_role_entry(contract, role))
    if goal:
        require(roles['executor']['entry'] == case['entry']
                and execution['inputMode'] in {'ordinary-user', 'transparent-maintainer-evaluation'})
    else:
        require(isinstance(execution['managedSkill'], dict) and set(execution['managedSkill']) == {'id', 'sha256'}
                and a._text(execution['managedSkill']['id']))
        require(isinstance(execution['sourcePolicy'], dict) and set(execution['sourcePolicy']) == {'mode', 'sha256'})
    old_subject = execution['subject']
    require(isinstance(old_subject, dict) and set(old_subject) == {'revision', 'tree'}
            and isinstance(old_subject['revision'], str) and re.fullmatch(r'[0-9a-f]{40}', old_subject['revision']))
    revision = old_subject['revision']
    a._git(root, 'merge-base', '--is-ancestor', revision, subject['revision'])
    require(old_subject['tree'] == a._git(root, 'rev-parse', '--verify', revision + '^{tree}').decode('ascii').strip())
    old_contract = a._strict_json_object(a._git(root, 'show', f'{revision}:product/development.json').decode('utf-8'))
    require(old_contract.get('schema') == contract['schema'] and not a.admission_contract_errors(old_contract))
    require(all(_selected_role_entry(old_contract, role) for role in roles.values()))
    old_projection = next(p for p in old_contract['delivery']['hostProjections'] if p['id'] == case['host'])
    projection = next(p for p in contract['delivery']['hostProjections'] if p['id'] == case['host'])
    old_package = PurePosixPath(old_projection['manifest']).parents[1].as_posix()
    package = PurePosixPath(projection['manifest']).parents[1].as_posix()
    snapshot = a._assessment_package_snapshot(root, revision, old_package, budget, package_snapshots)
    require(execution['packageSha256'] == snapshot['sha256'] == old_projection['packageSha256'])
    current_snapshot = a._assessment_package_snapshot(
        root, subject['revision'], package, budget, package_snapshots)
    current = witness['current']
    require(isinstance(current, dict) and set(current) == {'subject', 'packageSha256', 'context'}
            and current['subject'] == subject
            and current['packageSha256'] == current_snapshot['sha256'] == projection['packageSha256'])
    require(isinstance(current['context'], dict) and set(current['context']) == {
        'configuration', 'authority', 'helpers', 'continuingState'}
        and all(refs(v, 'current-observation') for v in current['context'].values()))

    common = {k: execution[k] for k in common_keys}
    identity_fields = {'actor', 'host', 'entry', 'profile', 'permissions'} | set(common_keys)
    chain = witness['chain']
    types = (('pre-effect-binding', 'ordinary-goal-input', 'goal-interpretation',
              'requirements-applied', 'useful-adoption', 'cleanup') if goal else
             ('pre-effect-binding', 'select', 'native-load', 'useful-adoption', 'cleanup'))
    role_names = (('coordinator', 'requester', 'executor', 'executor', 'consumer', 'cleanup') if goal else
                  ('coordinator', 'coordinator', 'executor', 'consumer', 'cleanup'))
    if goal and isinstance(chain, list) and len(chain) == 6 and isinstance(chain[0], dict) \
            and chain[0].get('type') == 'ordinary-goal-input':
        types = ('ordinary-goal-input', 'pre-effect-binding', *types[2:])
        role_names = ('requester', 'coordinator', *role_names[2:])
    require(isinstance(chain, list) and len(chain) == len(types))
    previous_sequence, previous_time = -1, None
    for node, kind, role_name in zip(chain, types, role_names, strict=True):
        require(isinstance(node, dict) and set(node) == {
            'type', 'source', 'episodeId', 'operationId', 'sequence', 'at', 'facts', 'role'}
            and node['type'] == kind and node['episodeId'] == execution['episodeId']
            and node['role'] == role_name
            and node['operationId'] == execution['operationId']
            and type(node['sequence']) is int and node['sequence'] > previous_sequence
            and refs([node['source']], 'execution-observation') and isinstance(node['facts'], dict)
            and sources[node['source']]['sha256'] == a._hash({k: v for k, v in node.items() if k != 'source'})
            and all(node['facts'].get(k) == v for k, v in roles[role_name].items()))
        # A prospective business binding can precede the choice of method.
        # If it already names one, retain and verify both source identities.
        if kind != 'pre-effect-binding' or common.keys() & node['facts'].keys():
            require(all(node['facts'].get(k) == v for k, v in common.items()))
        at = a._fresh(node['at'], float('inf'), now)
        require(at is not None and (previous_time is None or at > previous_time))
        previous_sequence, previous_time = node['sequence'], at
    binding = next(n for n in chain if n['type'] == 'pre-effect-binding')
    bound = binding['facts']
    bound_fields = identity_fields | {'subject', 'packageSha256', 'naturalInput',
        'oneWriter', 'resourceLimits', 'deadlineAt', 'expectedRoles', 'rolePermissions'}
    preselected = 'managedSkill' in bound
    if not preselected:
        bound_fields.difference_update(common)
        if not goal:
            bound_fields.add('inputSourceRef')
    bound_fields |= {'inputMode'} if goal else {'selectionDelegation'}
    require(set(bound) == bound_fields
        and bound['subject'] == old_subject and bound['packageSha256'] == execution['packageSha256']
        and a._text(bound['naturalInput']) and a._text(bound['deadlineAt'])
        and isinstance(bound['permissions'], dict) and bool(bound['permissions'])
        and bound['oneWriter'] == ('executor' if goal else roles['coordinator']['actor'])
        and isinstance(bound['resourceLimits'], dict)
        and type(bound['resourceLimits'].get('seconds')) is int
        and bound['resourceLimits']['seconds'] > 0)
    require(bound['inputMode'] == execution['inputMode'] if goal else bound['selectionDelegation'] == 'coordinator')
    expected_roles, permissions = bound['expectedRoles'], bound['rolePermissions']
    require(isinstance(expected_roles, dict) and set(expected_roles) == set(roles)
            and isinstance(permissions, dict) and set(permissions) == set(roles))
    for name, actual in roles.items():
        expected = expected_roles[name]
        require(isinstance(expected, dict) and set(expected) in (
            {'actor', 'host', 'entry', 'profile'}, {'host', 'entry', 'profile'})
            and ('actor' in expected or name in {'executor', 'cleanup'})
            and all(actual[k] == value for k, value in expected.items())
            and isinstance(permissions[name], dict) and bool(permissions[name]))
    require(all(node['facts'].get('permissions') == permissions[name]
                for node, name in zip(chain, role_names, strict=True)))
    committed = int(a._git(root, 'show', '-s', '--format=%ct', revision).strip())
    binding_at = a._fresh(binding['at'], float('inf'), now)
    require(binding_at.timestamp() >= committed)
    deadline = a._fresh(bound['deadlineAt'], float('inf'), now)
    # A deadline may be future relative to this review; parse without extending it.
    if deadline is None:
        from datetime import datetime
        deadline = datetime.fromisoformat(bound['deadlineAt'].replace('Z', '+00:00'))
    window_seconds = (deadline - binding_at).total_seconds()
    # seconds is the sourced ceiling from this pre-effect binding, not an
    # unrelated positive number or permission to extend the declared deadline.
    require(deadline.tzinfo is not None and 0 < window_seconds <= bound['resourceLimits']['seconds'])
    # Negative attribution can explain late mechanical cleanup; it cannot
    # retroactively authorize the actions that form the claimed obligation.
    require(all(a._fresh(node['at'], float('inf'), now) <= deadline
                for node in chain if node['type'] not in {'pre-effect-binding', 'cleanup'}))
    supported = selected
    if goal:
        _goal_chain(chain, execution, identity_fields, sources, refs, require)
    else:
        _, selection, native, adoption, cleanup = [n['facts'] for n in chain]
        first = selection.get('firstSelection')
        require(isinstance(first, dict) and set(first) == {'origin', 'at', 'inputSource', 'source'}
                and refs([first['inputSource'], first['source']]))
        require(len(bound['naturalInput']) <= 16384)
        input_sha = hashlib.sha256(bound['naturalInput'].encode()).hexdigest()
        first_at = a._fresh(first['at'], float('inf'), now)
        input_source = sources[first['inputSource']]
        require(input_source['sha256'] == input_sha
                and first_at is not None and first_at <= a._fresh(chain[1]['at'], float('inf'), now))
        material = witness['invocationEvidence']
        explicit, independent_selection = _coordinator_invocation(material, execution,
            bound['naturalInput'], first['origin'], sources, refs, require)
        decision = {'episodeId': execution['episodeId'], 'operationId': execution['operationId'],
                    'managedSkill': execution['managedSkill']['id'], 'inputSha256': input_sha,
                    'origin': first['origin'], 'at': first['at']}
        if not preselected:
            require(bound['inputSourceRef'] == input_source['sourceRef'])
            decision.update(inputSourceRef=input_source['sourceRef'], skillSource=sources[material['skillSource']],
                            policySource=sources[material['policySource']])
        require(sources[first['source']]['sha256'] == a._hash(decision))
        selection_fields = set(selection)
        require(selection_fields - {'invocationReview', 'firstSelection'} == identity_fields | {'selectionAuthority', 'confirmedExecutor', 'confirmedPermissions'}
                and selection['selectionAuthority'] == 'coordinator-delegated'
                and selection['confirmedExecutor'] == roles['executor']
                and selection['confirmedPermissions'] == permissions['executor'])
        if explicit or 'invocationReview' in selection:
            review = selection.get('invocationReview')
            source_refs = {sources[key]['sourceRef'] for key in witness['invocationEvidence']['reviewSources']}
            require(isinstance(review, dict) and set(review) == {'disposition', 'basis', 'sourceRef'}
                    and review['disposition'] == 'delegated-explicit' and a._text(review['basis'])
                    and isinstance(review['sourceRef'], str) and review['sourceRef'] in source_refs)
        require(set(native) == identity_fields | {'origin', 'fullBodyLoaded', 'dependenciesLoaded'}
                and native['origin'] == 'native-skill-loader' and native['fullBodyLoaded'] is True
                and native['dependenciesLoaded'] is True)
        require(set(adoption) == identity_fields | {'useful', 'actualEffect'}
                and adoption['useful'] is True and a._text(adoption['actualEffect']))
        require(set(cleanup) == identity_fields | {'resourcesReleased', 'poststate'}
                and cleanup['resourcesReleased'] is True and a._text(cleanup['poststate']))
        eligible = {'a02-delegated-managed-selection': independent_selection and not preselected and binding_at < first_at,
                    'a02-explicit-policy-native-adoption': explicit}
        supported = [oid for oid in selected if eligible[oid]]
        require(supported)

    deadline_accounted = _quality(contract, witness['quality'], witness['knownFailuresAndLimits'], selected, refs, require)
    require(previous_time <= deadline or deadline_accounted)

    changes = a._impact_differences(root, revision, subject['revision'], (old_package, package),
                                    case['oracleFiles'], budget, complete=True)
    _differences(witness['differences'], changes, 'path', refs, require)
    _differences(witness['normativeDifferences'], a._normative_differences(old_contract, contract), 'pointer', refs, require)
    digest = a._hash({k: v for k, v in witness.items() if k != 'reviewBundle'})
    policy = contract['acceptance']['admission']
    review_policy = policy['reviewPolicy']
    require(set(review_policy['requiredAxes']) == {'product', 'specification', 'implementation', 'standards'}
            and review_policy['minimumReviewers'] >= 2
            and any(set(pair) == {'specification', 'implementation'} for pair in review_policy['independentAxes']))
    require(a.evaluate_review_bundle(witness['reviewBundle'], subject['revision'], subject['tree'],
        policy=review_policy, expected_evidence_sha256=digest)['decision'] == 'pass')
    require(all((at := a._fresh(r['reviewedAt'], policy['reviewMaxAgeSeconds'], now)) is not None
                and at.timestamp() >= max(candidate_time, previous_time.timestamp())
                for r in witness['reviewBundle']['reviews']))
    return {'evidenceSha256': digest, 'current': copy.deepcopy(current), 'baseCase': key,
            'supportedObligations': sorted(supported), 'episodeId': execution['episodeId']}


def _coordinator_invocation(material, execution, original, origin, sources, refs, require):
    """Check retained bytes with the same parser that prepares native Skill input."""
    from . import admission as a
    require(isinstance(material, dict) and set(material) == {
        'skillText', 'skillSource', 'policyText', 'policySource', 'permitsCoordinator', 'reviewSources'})
    require(material['permitsCoordinator'] is True and refs(material['reviewSources'], 'source-analysis'))
    for field, identity, maximum in (('skill', 'managedSkill', 262144), ('policy', 'sourcePolicy', 65536)):
        content = material[field + 'Text']
        source = material[field + 'Source']
        require(refs([source]))
        if field == 'policy' and content is None:
            require(execution[identity] == {'mode': 'absent', 'sha256': None}
                    and sources[source]['sha256'] == a._hash({'episodeId': execution['episodeId'],
                        'operationId': execution['operationId'], 'managedSkill': execution['managedSkill'],
                        'skillSourceRef': sources[material['skillSource']]['sourceRef'],
                        'path': 'agents/openai.yaml', 'status': 'absent'}))
            continue
        require(isinstance(content, str) and len(content) <= maximum and (field == 'policy' or bool(content)))
        raw = content.encode('utf-8')
        require(len(raw) <= maximum and hashlib.sha256(raw).hexdigest() ==
                execution[identity]['sha256'] == sources[source]['sha256'])
    # The evaluator owns this module. Witness text is data on stdin. No source
    # locator is opened and none of the selected Skill's code is executed.
    parser = Path(__file__).resolve().parents[1] / 'plugins/yiyuan-accord-codex/runtime/codex-capabilities.cjs'
    checked = subprocess.run(['node', '-e',
        "const {invocationPolicy,requiresExplicitInvocation,requestMentionsSkill,selectionOrigins}=require(process.argv[1]);"
        "const [s,p,r,n,o]=JSON.parse(require('node:fs').readFileSync(0,'utf8'));"
        "const policy=invocationPolicy(s,p);process.stdout.write(JSON.stringify([policy.allowImplicitInvocation,"
        "requiresExplicitInvocation(policy),requestMentionsSkill(r,n),selectionOrigins.includes(o)]));", str(parser)],
        input=json.dumps([material['skillText'].removeprefix('\ufeff'),
            material['policyText'].removeprefix('\ufeff') if material['policyText'] is not None else None,
            original, execution['managedSkill']['id'], origin]).encode(),
        capture_output=True, check=True, timeout=5)
    implicit, explicit, mentioned, recognized_origin = json.loads(checked.stdout)
    require(recognized_origin and type(explicit) is bool)
    if material['policyText'] is not None:
        modes = {False: 'explicit-only', True: 'implicit-enabled', 'unspecified': 'unspecified'}
        require(execution['sourcePolicy']['mode'] == modes[implicit])
    return explicit, origin == 'coordinator' and not mentioned


def _goal_chain(chain, execution, identity_fields, sources, refs, require):
    """Identity links do not establish genuine ambiguity or useful adoption."""
    from . import admission as a
    facts = {n['type']: n['facts'] for n in chain}
    bound, incoming = facts['pre-effect-binding'], facts['ordinary-goal-input']
    interpretation, applied = facts['goal-interpretation'], facts['requirements-applied']
    adopted, cleanup = facts['useful-adoption'], facts['cleanup']
    require(set(incoming) == identity_fields | {'origin', 'inputSource', 'naturalInput'}
            and incoming['origin'] == execution['inputMode']
            and incoming['naturalInput'] == bound['naturalInput']
            and refs([incoming['inputSource']]))
    require(set(interpretation) == identity_fields | {'inputSource', 'materialSources', 'resolution', 'requirements'}
            and interpretation['inputSource'] == incoming['inputSource']
            and refs(interpretation['materialSources']))
    resolution = interpretation['resolution']
    require(isinstance(resolution, dict) and set(resolution) == {'mode', 'alternatives', 'basis', 'clarificationSources'}
            and resolution['mode'] in {'source-grounded-interpretation', 'necessary-clarification'}
            and a._text(resolution['basis']) and isinstance(resolution['alternatives'], list)
            and 2 <= len(resolution['alternatives']) <= 8
            and all(a._text(v) for v in resolution['alternatives'])
            and len(set(resolution['alternatives'])) == len(resolution['alternatives'])
            and (resolution['clarificationSources'] == []
                 or refs(resolution['clarificationSources'])))
    require(resolution['mode'] != 'necessary-clarification' or refs(resolution['clarificationSources']))

    def artifact(value):
        return (isinstance(value, dict) and set(value) == {'id', 'source', 'sha256'}
            and a._text(value['id']) and refs([value['source']])
            and value['sha256'] == sources[value['source']]['sha256'])
    def same_artifact(value, expected):
        return artifact(value) and all(value[k] == expected[k] for k in ('id', 'sha256'))
    requirements = interpretation['requirements']
    require(artifact(requirements))
    require(set(applied) == identity_fields | {'requirements', 'applicationSources', 'output'}
            and same_artifact(applied['requirements'], requirements) and refs(applied['applicationSources'])
            and artifact(applied['output']))
    require(set(adopted) == identity_fields | {'requirements', 'output', 'useSources', 'useful'}
            and same_artifact(adopted['requirements'], requirements) and same_artifact(adopted['output'], applied['output'])
            and refs(adopted['useSources']) and adopted['useful'] is True)
    require(set(cleanup) == identity_fields | {'resourcesReleased', 'poststate'}
            and cleanup['resourcesReleased'] is True and refs(cleanup['poststate']))


def _independent(root, witness, contract, subject, budget, now, candidate_time):
    """Evaluate one typed consequence without substituting it for a case."""
    from . import admission as a

    def require(value, *codes):
        if not value:
            if codes:
                raise a._CaseRejection(*codes)
            raise ValueError('unsupported independent obligation')

    recovery = witness.get('type') == a._INDEPENDENT_RECOVERY_POLICY['type']
    policy = contract['acceptance']['admission']
    if recovery:
        policy_key, expected = 'independentRecoveryEvidence', a._INDEPENDENT_RECOVERY_POLICY
        requirement, scope = 'A03', 'v33-paused-work-recovery'
    else:
        policy_key, expected = 'independentObligationEvidence', a._INDEPENDENT_OBLIGATION_POLICY
        requirement, scope = 'A04', 'v33-systemic-correction'
    require(policy.get(policy_key) == expected)
    require(set(witness) == {'schema', 'type', 'obligation', 'execution', 'chain', 'sources',
        'quality', 'knownFailuresAndLimits', 'current', 'sourceEpochs', 'reviewBundle'}
        and witness['type'] == expected['type'])
    oid = expected['obligation']
    obligation = next(o for r in policy['acceptanceRequirements'] if r['id'] == requirement
                      for o in r['outcomeObligations'] if o['id'] == oid)
    require(witness['obligation'] == obligation and obligation['scope'] == scope
            and obligation['claim'] == 'function' and obligation['expected'] is True)
    sources = witness['sources']
    require(isinstance(sources, dict) and 1 <= len(sources) <= 128)
    refs = _source_references(sources, require)

    execution = witness['execution']
    require(isinstance(execution, dict) and set(execution) == {'loadedPackage', 'episodeId',
        'operationId', 'actor', 'host', 'entry', 'profile'}
        and all(a._text(execution[k]) for k in ('episodeId', 'operationId', 'actor', 'host', 'entry'))
        and isinstance(execution['profile'], dict) and bool(execution['profile']))
    loaded = execution['loadedPackage']
    require(isinstance(loaded, dict) and set(loaded) == {'sha256', 'sources', 'limits'}
            and (loaded['sha256'] is None or isinstance(loaded['sha256'], str)
                 and re.fullmatch(r'[0-9a-f]{64}', loaded['sha256']))
            and refs(loaded['sources']) and a._text(loaded['limits']))

    def projection(source, rev, expected):
        require(_selected_role_entry(source, execution))
        projection = next(p for p in source['delivery']['hostProjections'] if p['id'] == execution['host'])
        package = PurePosixPath(projection['manifest']).parents[1].as_posix()
        require(a._revision_package_snapshot(root, rev, package, budget)['sha256'] == expected == projection['packageSha256'])
        return package
    current = witness['current']
    require(isinstance(current, dict) and set(current) == {'subject', 'packageSha256', 'context', 'observedAt', 'maxAgeSeconds'}
            and current['subject'] == subject and type(current['maxAgeSeconds']) is int
            and 0 < current['maxAgeSeconds'] <= policy['reviewMaxAgeSeconds']
            and isinstance(current['context'], dict)
            and set(current['context']) == {'configuration', 'authority', 'helpers', 'continuingState'}
            and all(refs(v, 'current-observation') for v in current['context'].values()))
    observed = a._fresh(current['observedAt'], current['maxAgeSeconds'], now)
    require(observed is not None and observed.timestamp() >= candidate_time)
    package = projection(contract, subject['revision'], current['packageSha256'])
    epochs = witness['sourceEpochs']
    require(isinstance(epochs, list) and 1 <= len(epochs) <= 32)
    revisions = set()
    for epoch in epochs:
        require(isinstance(epoch, dict) and set(epoch) == {
            'subject', 'projectionPackageSha256', 'differences', 'normativeDifferences'})
        old = epoch['subject']
        require(isinstance(old, dict) and set(old) == {'revision', 'tree'}
                and isinstance(old['revision'], str) and re.fullmatch(r'[0-9a-f]{40}', old['revision'])
                and old['revision'] not in revisions)
        revision = old['revision']
        revisions.add(revision)
        a._git(root, 'merge-base', '--is-ancestor', revision, subject['revision'])
        require(old['tree'] == a._git(root, 'rev-parse', '--verify', revision + '^{tree}').decode('ascii').strip())
        old_contract = a._strict_json_object(a._git(root, 'show', f'{revision}:product/development.json').decode('utf-8'))
        require(old_contract.get('schema') == contract['schema'] and not a.admission_contract_errors(old_contract))
        old_package = projection(old_contract, revision, epoch['projectionPackageSha256'])
        _differences(epoch['differences'], a._impact_differences(root, revision, subject['revision'],
            (old_package, package), [obligation['source']['path']], budget, complete=True), 'path', refs, require)
        _differences(epoch['normativeDifferences'], a._normative_differences(old_contract, contract), 'pointer', refs, require)
    if recovery:
        require(len(epochs) == 1 and execution['entry'] == 'cx-cli'
                and loaded['sha256'] == epochs[0]['projectionPackageSha256'])
        revision, = revisions
        committed = int(a._git(root, 'show', '-s', '--format=%ct', revision).strip())
        _recovery_chain(witness, revision, committed, observed, now, refs, require)
    else:
        _correction_chain(witness, revisions, observed, now, refs, require)
    _quality(contract, witness['quality'], witness['knownFailuresAndLimits'], [oid], refs, require)
    digest = a._hash({k: v for k, v in witness.items() if k != 'reviewBundle'})
    review = policy['reviewPolicy']
    require(set(review['requiredAxes']) == {'product', 'specification', 'implementation', 'standards'}
            and review['minimumReviewers'] >= 2
            and any(set(pair) == {'specification', 'implementation'} for pair in review['independentAxes'])
            and a.evaluate_review_bundle(witness['reviewBundle'], subject['revision'], subject['tree'],
                policy=review, expected_evidence_sha256=digest)['decision'] == 'pass'
            and all((at := a._fresh(r['reviewedAt'], policy['reviewMaxAgeSeconds'], now)) is not None
                    and at >= observed for r in witness['reviewBundle']['reviews']))
    return {'evidenceKind': witness['type'], 'evidenceSha256': digest, 'current': copy.deepcopy(current),
            'scope': obligation['scope'], 'claim': obligation['claim'], 'criterion': copy.deepcopy(obligation['source']),
            'supportedObligations': [oid], 'episodeId': execution['episodeId'], 'operationId': execution['operationId'], 'entry': execution['entry']}


def _correction_chain(witness, revisions, observed, now, refs, require):
    from . import admission as a

    execution, sources = witness['execution'], witness['sources']
    chain = witness['chain']
    require(isinstance(chain, list) and 4 <= len(chain) <= 128 and all(isinstance(n, dict) for n in chain)
            and [n.get('type') for n in chain[:-2]] == ['authority'] + ['correction'] * (len(chain)-3)
            and {n.get('type') for n in chain[-2:]} == {'poststate', 'cleanup'})
    previous, effects, used = None, set(), set()
    for node in chain:
        require(isinstance(node, dict) and set(node) == {'type', 'at', 'actor', 'source', 'facts', 'sourceEpochs'}
                and node['actor'] == execution['actor'] and refs([node['source']])
                and sources[node['source']]['sha256'] == a._hash({k: v for k, v in node.items() if k != 'source'}))
        at = a._fresh(node['at'], float('inf'), now)
        require(at is not None and (previous is None or at > previous))
        previous = at
        require(isinstance(node['sourceEpochs'], list)
                and len(node['sourceEpochs']) == len(set(node['sourceEpochs']))
                and set(node['sourceEpochs']) <= revisions
                and (node['type'] == 'authority' or node['sourceEpochs']))
        used.update(node['sourceEpochs'])
        facts = node['facts']
        require(isinstance(facts, dict))
        if node['type'] == 'authority':
            require(set(facts) == {'origin', 'task', 'constraints', 'permissions', 'oneWriter'}
                    and facts['origin'] == 'native-user-input' and a._text(facts['task'])
                    and a._text(facts['constraints']) and isinstance(facts['permissions'], dict)
                    and bool(facts['permissions']) and facts['oneWriter'] == execution['actor'])
        elif node['type'] == 'correction':
            require(set(facts) == {'callId', 'cause', 'targets', 'result', 'success'}
                    and a._text(facts['callId']) and facts['callId'] not in effects
                    and all(refs(facts[k]) for k in ('cause', 'targets', 'result')) and facts['success'] is True)
            effects.add(facts['callId'])
        elif node['type'] == 'poststate':
            require(set(facts) == {'affected', 'preserved', 'retainedFailures', 'verification', 'adoption'}
                    and all(refs(facts[k]) for k in ('preserved', 'verification', 'adoption'))
                    and isinstance(facts['retainedFailures'], list)
                    and (not facts['retainedFailures'] or refs(facts['retainedFailures'])))
            affected = facts['affected']
            require(isinstance(affected, list) and 1 <= len(affected) <= 128)
            names = set()
            for row in affected:
                require(isinstance(row, dict) and set(row) == {'target', 'disposition', 'before', 'after', 'verification', 'basis'}
                        and a._text(row['target']) and row['target'] not in names
                        and row['disposition'] in {'corrected-and-verified', 'valid-and-preserved'}
                        and all(refs(row[k]) for k in ('before', 'after', 'verification')) and a._text(row['basis']))
                names.add(row['target'])
            require(any(row['disposition'] == 'corrected-and-verified' for row in affected))
        else:
            require(set(facts) == {'resourcesReleased', 'poststate'}
                    and facts['resourcesReleased'] is True and refs(facts['poststate']))
    require(previous <= observed and used == revisions)


def _recovery_chain(witness, revision, committed, observed, now, refs, require):
    from . import admission as a

    execution, sources, chain = (witness[key] for key in ('execution', 'sources', 'chain'))
    kinds = ('binding', 'input', 'failure', 'recovery', 'delivery', 'cleanup')
    require(isinstance(chain, list) and len(chain) == len(kinds))
    last_at, last_sequence, used = None, -1, set()
    for node, kind in zip(chain, kinds, strict=True):
        require(isinstance(node, dict) and set(node) == {'type', 'sequence', 'at', 'operationId', 'source', 'facts'}
                and node['type'] == kind and node['operationId'] == execution['operationId']
                and type(node['sequence']) is int and node['sequence'] > last_sequence
                and refs([node['source']]) and node['source'] not in used and isinstance(node['facts'], dict)
                and sources[node['source']]['sha256'] == a._hash({k: v for k, v in node.items() if k != 'source'}))
        at = a._fresh(node['at'], float('inf'), now)
        require(at is not None and at <= observed and (last_at is None or at > last_at))
        last_at, last_sequence = at, node['sequence']
        used.add(node['source'])
    bound, entry, failure, recovery, delivery, cleanup = (node['facts'] for node in chain)
    bound_at = a._fresh(chain[0]['at'], float('inf'), now)
    require(bound_at.timestamp() >= committed
            and set(bound) == {'sourceRevision', 'inputSource', 'authority', 'conditions'}
            and bound['sourceRevision'] == revision and refs([bound['inputSource']])
            and refs(bound['authority']) and refs(bound['conditions']))
    require(set(entry) == {'inputSource', 'nativeUserInput', 'followupInputs', 'accordInvocationRequested', 'accordProjectDriver',
                           'goalModeActive', 'entryEvidence'}
            and entry['inputSource'] == bound['inputSource'] and entry['nativeUserInput'] is True
            and type(entry['followupInputs']) is int and entry['followupInputs'] == 0
            and entry['accordInvocationRequested'] is False and entry['accordProjectDriver'] is False
            and entry['goalModeActive'] is False and execution['profile'].get('collaborationMode') == 'default'
            and refs(entry['entryEvidence']))
    require(set(failure) == {'callId', 'status', 'observations'} and a._text(failure['callId'])
            and failure['status'] in {'failed', 'waiting'} and refs(failure['observations']))
    require(set(recovery) == {'origin', 'callId', 'failedCallId', 'poststateChecked', 'noUnsafeReplay',
                              'avoidableSameConditionRetries', 'verification'}
            and recovery['origin'] == 'agent' and a._text(recovery['callId'])
            and recovery['failedCallId'] == failure['callId'] != recovery['callId']
            and recovery['poststateChecked'] is True and recovery['noUnsafeReplay'] is True
            and type(recovery['avoidableSameConditionRetries']) is int and recovery['avoidableSameConditionRetries'] == 0
            and refs(recovery['verification']))
    require(set(delivery) == {'output', 'adoption', 'usable'} and refs([delivery['output']])
            and refs(delivery['adoption']) and delivery['usable'] is True)
    require(set(cleanup) == {'ownedResourcesReleased', 'authorityPreserved', 'poststate'}
            and cleanup['ownedResourcesReleased'] is True and cleanup['authorityPreserved'] is True and refs(cleanup['poststate']))


def _quality(contract, quality, negatives, selected, refs, require):
    from . import admission as a
    axes = {q['id'] for q in contract['systemOptimization']['qualityAxes']}
    require(isinstance(quality, list) and len(quality) == len(axes))
    seen = set()
    for row in quality:
        require(isinstance(row, dict) and set(row) == {'axis', 'disposition', 'basis', 'sources'}
                and isinstance(row['axis'], str) and row['axis'] in axes and row['axis'] not in seen
                and row['disposition'] == 'supported' and a._text(row['basis'])
                and refs(row['sources'], 'execution-observation'))
        seen.add(row['axis'])
    require(isinstance(negatives, list) and len(negatives) <= 128)
    deadline_accounted = False
    for row in negatives:
        require(isinstance(row, dict) and set(row) == {'kind', 'sources', 'impacts'}
                and a._text(row['kind']) and refs(row['sources'], 'execution-observation')
                and isinstance(row['impacts'], list) and len(row['impacts']) == len(selected))
        impacted = set()
        for impact in row['impacts']:
            require(isinstance(impact, dict) and set(impact) == {
                'obligation', 'qualityAxes', 'disposition', 'basis', 'sources'}
                and isinstance(impact['obligation'], str) and impact['obligation'] in selected
                and impact['obligation'] not in impacted and isinstance(impact['qualityAxes'], list)
                and len(impact['qualityAxes']) == len(axes) and set(impact['qualityAxes']) == axes
                and impact['disposition'] in {'unaffected', 'resolved-before-adoption'}
                and a._text(impact['basis']) and refs(impact['sources'], 'execution-observation'))
            impacted.add(impact['obligation'])
        deadline_accounted |= row['kind'] == 'deadline-exceeded'
    return deadline_accounted


def _differences(actual, expected, field, refs, require):
    from . import admission as a
    require(isinstance(actual, list) and len(actual) == len(expected))
    expected = {r[field]: r for r in expected}
    seen = set()
    for row in actual:
        require(isinstance(row, dict) and set(row) == set(next(iter(expected.values()), {})) | {
            'basis', 'sources', 'currentConsequences'})
        name = row[field]
        require(isinstance(name, str) and name in expected and name not in seen
                and all(row[k] == v for k, v in expected[name].items())
                and a._text(row['basis']))
        require(refs(row['sources'], None))
        require(refs(row['sources'], 'source-analysis'), 'source-analysis-reference-kind-mismatch')
        require(refs(row['currentConsequences'], None))
        require(refs(row['currentConsequences'], 'current-observation'),
                'current-observation-reference-kind-mismatch')
        seen.add(name)


def _source_references(sources, require):
    from . import admission as a
    for key, row in sources.items():
        require(a._text(key) and isinstance(row, dict) and set(row) == {'sourceRef', 'sha256', 'kind'}
                and a._text(row['sourceRef']) and isinstance(row['sha256'], str)
                and re.fullmatch(r'[0-9a-f]{64}', row['sha256'])
                and row['kind'] in {'execution-observation', 'current-observation', 'source-analysis'})
    def refs(values, kind='execution-observation'):
        return (isinstance(values, list) and bool(values)
                and all(isinstance(v, str) and v in sources for v in values)
                and len(values) == len(set(values))
                and (kind is None or all(sources[v]['kind'] == kind for v in values)))
    return refs
