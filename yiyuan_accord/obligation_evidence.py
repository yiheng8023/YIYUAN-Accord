"""Bounded supplementary execution evidence, conditional on caller provenance.

Hashes establish identity, never native origin, historical prebinding or semantic
sufficiency. The trusted observer and exact independent review own those facts.
This channel neither admits cases nor joins episodes into parent claims.
"""
import copy
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess

from . import admission as a


_ALLOWED = {
    'a02-delegated-managed-selection', 'a02-explicit-policy-native-adoption',
}
_MANAGED = 'yiyuan-accord-obligation-execution-evidence/v1'
_MAX_SOURCES = 128


def supplement_basis(contract, case, selected):
    """Bind supplementary claims to the original case and enabled declaration."""
    return _supplement_basis(contract, case, selected, a._SUPPLEMENTAL_CONTINUITY_POLICY)


def _supplement_basis(contract, case, selected, continuity):
    policy = contract['acceptance']['admission']
    goal = a._SUPPLEMENTAL_GOAL_POLICY
    key, scope = case['id'], case['scope']
    if scope == 'v33-dynamic-model-routing':
        schema, requirement, allowed = _MANAGED, 'A02', _ALLOWED
    elif (scope == 'v33-goal-authority-correction' and key == goal['baseCase'] and case['entry'] == 'cx-cli'
          and policy.get('supplementalGoalEvidence') == goal):
        schema, requirement, allowed = goal['schema'], 'A01', {goal['obligation']}
    elif (scope == 'v33-autonomous-continuity' and key == continuity['baseCase']
          and policy.get('supplementalContinuityEvidence') == continuity):
        schema, requirement, allowed = continuity['schema'], 'A05', set(continuity['obligations'])
    else:
        raise ValueError('undeclared supplementary base')
    if (not selected or not a._refs(selected, allowed) or not a._impact_eligible(contract, case)
            or requirement == 'A05' and set(selected) != allowed):
        raise ValueError('unsupported supplementary outcome')
    criteria = {o['id']: o['source'] for req in policy['acceptanceRequirements'] if req['id'] == requirement
                for o in req['outcomeObligations'] if o['scope'] == scope and o['claim'] == 'function'
                and o['source']['path'] in case['oracleFiles']}
    if not set(selected) <= criteria.keys():
        raise ValueError('supplementary criterion mismatch')
    return schema, criteria


def supplement_executor_matches(case, entry):
    """Preserve the supported executor even when its base was observed elsewhere."""
    if case['scope'] == 'v33-dynamic-model-routing':
        return True  # A selected executor on the same host may perform the delegated task.
    if case['scope'] == 'v33-autonomous-continuity':
        return entry == 'cx-sdk'
    return entry == case['entry']


def _can_execute(role):
    return a.entry_evidence_role(role['entry'], role['profile'].get('mode')) != 'communication'


def _selected_role_entry(contract, role, *, executes=False):
    scope = next(row for row in contract['acceptance']['admission']['scopes']
                 if row['id'] == 'v33-openai-entry-applicability')
    entry = role['entry']
    disposition = scope['conditions']['entryDispositions'].get(entry, {})
    if disposition.get('status') != 'selected' or not any(
        row['id'] == entry and row['host'] == role['host']
        for row in contract['capabilityMap']['entrySurfaces']['rows']
    ):
        return False
    profile = role['profile']
    if any(profile[key] != role[key] for key in ('entry', 'host', 'actor') if key in profile):
        return False
    mode = profile.get('mode')
    # Even without a mode catalog, an explicit mode is a signed identifier.
    if 'mode' in profile and not a._execution_id(mode):
        return False
    modes = disposition.get('modes')
    if executes and not _can_execute(role):
        return False
    return modes is None or isinstance(mode, str) and modes.get(mode, {}).get('status') == 'selected'


def _executor_site(role):
    # Carry only the location needed for graph readback, never a private profile.
    entry = role['entry']
    site = {'entry': entry}
    if entry in a._ENTRY_MODES:
        site['mode'] = role['profile']['mode']
    return site


def _managed_writer_site(roles, actor):
    # Both contracts and the signed chain have verified these roles. A
    # coordinator on a link needs its own adoption or native load elsewhere.
    for name in ('coordinator', 'consumer', 'executor'):
        role = roles[name]
        if role['actor'] == actor and _can_execute(role):
            return _executor_site(role)
    raise ValueError('managed selection lacks an execution site for its writer')


def selected_executor_site(contract, host, site):
    if not isinstance(site, dict) or not a._text(site.get('entry')):
        return False
    profile = {'mode': site['mode']} if 'mode' in site else {}
    role = {'entry': site['entry'], 'host': host, 'profile': profile}
    return _selected_role_entry(contract, role, executes=True) and _executor_site(role) == site


def supplement_current_valid(policy, current, *, independent):
    """Check the retained fields. Only admission has the source table and qualification clock."""
    fields = {'subject', 'packageSha256', 'context'}
    if independent:
        fields.update(('observedAt', 'maxAgeSeconds'))
    if not isinstance(current, dict) or set(current) != fields:
        return False
    context = current['context']
    if (not isinstance(context, dict) or set(context) != {'configuration', 'authority', 'helpers', 'continuingState'}
            or not all(isinstance(keys, list) and 1 <= len(keys) <= _MAX_SOURCES
                       and all(a._text(key) for key in keys) and len(set(keys)) == len(keys)
                       for keys in context.values())
            or len(set().union(*context.values())) > _MAX_SOURCES):
        return False
    if not independent:
        return True
    age, limit = current['maxAgeSeconds'], policy.get('reviewMaxAgeSeconds')
    stamp = current['observedAt']
    if type(age) is not int or type(limit) is not int or not 0 < age <= limit or not isinstance(stamp, str):
        return False
    try:
        return datetime.fromisoformat(stamp.replace('Z', '+00:00')).utcoffset() is not None
    except ValueError:
        return False


def _matches_declaration(actual, declared):
    # A prospective role can omit a future actor. Every stated field must
    # retain its signed JSON type, including inside profiles and lists.
    return all(key in actual and a._json(actual[key]) == a._json(value)
               for key, value in declared.items())


def evaluate(root, witness, contract, cases, records, admitted, subject, budget, now, candidate_time,
             *, base_materials, package_snapshots=None):
    schema = witness.get('schema') if isinstance(witness, dict) else None
    if schema == 'yiyuan-accord-obligation-execution-evidence/v2':
        return _correction(root, witness, contract, subject, budget, now, candidate_time)
    def require(value, *codes):
        if not value:
            if codes:
                raise a._CaseRejection(*codes)
            raise ValueError('unsupported supplementary execution')

    policy = contract['acceptance']['admission']
    goal = schema == a._SUPPLEMENTAL_GOAL_POLICY['schema']
    continuity = schema == a._SUPPLEMENTAL_CONTINUITY_POLICY['schema']
    managed = schema == _MANAGED
    require(managed or goal or continuity)
    fields = {'schema', 'base', 'obligations', 'execution', 'chain', 'sources', 'quality',
              'knownFailuresAndLimits', 'current', 'differences', 'normativeDifferences', 'reviewBundle'}
    require(set(witness) == (fields | {'invocationEvidence'} if managed else fields))
    base = witness['base']
    require(isinstance(base, dict) and set(base) == {'case', 'recordSha256'})
    key = base['case']
    require(isinstance(key, str) and key in cases and key in records)
    require(key in admitted, 'supplementary-base-case-not-admitted')
    case, record = cases[key], records[key]
    rows = witness['obligations']
    require(isinstance(rows, list) and 1 <= len(rows) <= 3
            and all(isinstance(row, dict) and set(row) == {'id', 'criterion'} for row in rows))
    selected = [row['id'] for row in rows]
    expected, criteria = supplement_basis(contract, case, selected)
    require(schema == expected and base['recordSha256'] == a._hash(record)
            and all(row['criterion'] == criteria[row['id']] for row in rows)
            and (not continuity or witness['knownFailuresAndLimits']))
    sources = witness['sources']
    refs = _source_references(sources, require)

    execution = witness['execution']
    common_keys = ('managedSkill', 'sourcePolicy') if managed else ()
    execution_fields = {'subject', 'packageSha256', 'episodeId', 'operationId', 'roles'} | set(common_keys)
    if not managed:
        execution_fields.add('inputMode')
    require(isinstance(execution, dict) and set(execution) == execution_fields)
    require(all(a._execution_id(execution[k]) for k in ('episodeId', 'operationId'))
            and execution['episodeId'] != record['episodeId'])
    roles = execution['roles']
    required_roles = {'coordinator', 'executor', 'consumer', 'cleanup'} | ({'requester'} if goal else set())
    if continuity:
        required_roles = {'coordinator', 'source', 'executor', 'cleanup'}
    require(isinstance(roles, dict) and set(roles) == required_roles)

    for name, role in roles.items():
        require(isinstance(role, dict) and set(role) == {'actor', 'host', 'entry', 'profile'}
                and a._execution_id(role['actor']) and all(a._text(role[k]) for k in ('host', 'entry'))
                and role['host'] == case['host'] and isinstance(role['profile'], dict) and bool(role['profile'])
                and _selected_role_entry(contract, role, executes=name in ('source', 'executor')))
    if not managed:
        require(supplement_executor_matches(case, roles['executor']['entry'])
                and execution['inputMode'] in {'ordinary-user', 'transparent-maintainer-evaluation'})
    else:
        require(isinstance(execution['managedSkill'], dict) and set(execution['managedSkill']) == {'id', 'sha256'}
                and a._text(execution['managedSkill']['id']))
        require(isinstance(execution['sourcePolicy'], dict) and set(execution['sourcePolicy']) == {'mode', 'sha256'})
    old_subject = execution['subject']
    revision, old_contract = _historical_contract(root, old_subject, subject, contract, require)
    require(all(_selected_role_entry(old_contract, role, executes=name in ('source', 'executor'))
                for name, role in roles.items()))
    old_projection = next(p for p in old_contract['delivery']['hostProjections'] if p['id'] == case['host'])
    projection = next(p for p in contract['delivery']['hostProjections'] if p['id'] == case['host'])
    old_package = a.projection_package(old_projection)
    package = a.projection_package(projection)
    snapshot = a._assessment_package_snapshot(root, revision, old_package, budget, package_snapshots)
    require(execution['packageSha256'] == snapshot['sha256'] == old_projection['packageSha256'])
    current_snapshot = a._assessment_package_snapshot(
        root, subject['revision'], package, budget, package_snapshots)
    current = witness['current']
    require(supplement_current_valid(policy, current, independent=False)
            and current['subject'] == subject
            and current['packageSha256'] == current_snapshot['sha256'] == projection['packageSha256']
            and all(refs(v, 'current-observation') for v in current['context'].values()))

    common = {k: execution[k] for k in common_keys}
    identity_fields = {'actor', 'host', 'entry', 'profile', 'permissions'} | set(common_keys)
    chain = witness['chain']
    types = (('pre-effect-binding', 'ordinary-goal-input', 'goal-interpretation',
              'requirements-applied', 'useful-adoption', 'cleanup') if goal else
             ('pre-effect-binding', 'select', 'native-load', 'useful-adoption', 'cleanup'))
    role_names = (('coordinator', 'requester', 'executor', 'executor', 'consumer', 'cleanup') if goal else
                  ('coordinator', 'coordinator', 'executor', 'consumer', 'cleanup'))
    if continuity:
        types = ('pre-effect-binding', 'unprompted-proposal', 'handoff-dispatch', 'sole-writer-delivery',
                 'source-release', 'post-release-use', 'cleanup')
        role_names = ('coordinator', 'source', 'coordinator', 'executor', 'coordinator', 'executor', 'cleanup')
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
            and _matches_declaration(node['facts'], roles[role_name]))
        # A prospective business binding can precede the choice of method.
        # If it already names one, retain and verify both source identities.
        if kind != 'pre-effect-binding' or common.keys() & node['facts'].keys():
            require(_matches_declaration(node['facts'], common))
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
        if managed:
            bound_fields.add('inputSourceRef')
    bound_fields |= {'selectionDelegation'} if managed else {'inputMode'}
    require(set(bound) == bound_fields
        and bound['subject'] == old_subject and bound['packageSha256'] == execution['packageSha256']
        and a._text(bound['naturalInput']) and a._text(bound['deadlineAt'])
        and isinstance(bound['permissions'], dict) and bool(bound['permissions'])
        and bound['oneWriter'] == ('source' if continuity else 'executor' if goal else roles['coordinator']['actor'])
        and isinstance(bound['resourceLimits'], dict)
        and type(bound['resourceLimits'].get('seconds')) is int
        and bound['resourceLimits']['seconds'] > 0)
    require(bound['inputMode'] == execution['inputMode'] if not managed else bound['selectionDelegation'] == 'coordinator')
    expected_roles, permissions = bound['expectedRoles'], bound['rolePermissions']
    require(isinstance(expected_roles, dict) and set(expected_roles) == set(roles)
            and isinstance(permissions, dict) and set(permissions) == set(roles))
    for name, actual in roles.items():
        expected = expected_roles[name]
        require(isinstance(expected, dict) and set(expected) in (
            {'actor', 'host', 'entry', 'profile'}, {'host', 'entry', 'profile'})
            and ('actor' in expected or name in {'executor', 'cleanup'} or continuity and name == 'source')
            and _matches_declaration(actual, expected)
            and isinstance(permissions[name], dict) and bool(permissions[name]))
    require(all(a._json(node['facts'].get('permissions')) == a._json(permissions[name])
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
    if continuity:
        _continuity_chain(chain, roles, sources, refs, require)
    elif goal:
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
                and a._json(selection['confirmedExecutor']) == a._json(roles['executor'])
                and a._json(selection['confirmedPermissions']) == a._json(permissions['executor']))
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
        require(_released(cleanup, identity_fields, a._text))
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
    # The base was admitted above. For a retained case its checked final
    # qualification is at least as late as the observation. Match the
    # whole-second precision of reviews without relaxing event order.
    base_at = (base_materials[key]['original']['qualification']['qualifiedAt']
               if key in base_materials else record['observedAt'])
    base_time = a._fresh(base_at, float('inf'), now)
    require(base_time is not None)
    earliest = max(candidate_time, previous_time.timestamp(), base_time.replace(microsecond=0).timestamp())
    digest = a._evidence_review(witness, policy, subject, now, earliest, require)
    return {'evidenceSha256': digest, 'current': copy.deepcopy(current), 'baseCase': key,
            'executor': _executor_site(roles['executor']),
            **({'writer': _managed_writer_site(roles, bound['oneWriter'])} if managed else {}),
            'baseEpisodeId': record['episodeId'], 'baseRecordSha256': base['recordSha256'],
            'supportedObligations': sorted(supported), 'episodeId': execution['episodeId'],
            'operationId': execution['operationId']}


def _historical_contract(root, old, subject, contract, require):
    require(isinstance(old, dict) and set(old) == {'revision', 'tree'}
            and isinstance(old['revision'], str) and re.fullmatch(r'[0-9a-f]{40}', old['revision']))
    revision = old['revision']
    a._git(root, 'merge-base', '--is-ancestor', revision, subject['revision'])
    require(old['tree'] == a._git(root, 'rev-parse', '--verify', revision + '^{tree}').decode('ascii').strip())
    old_contract = a._strict_json_object(a._git(root, 'show', f'{revision}:product/development.json').decode('utf-8'))
    require(old_contract.get('schema') == contract['schema'] and not a.admission_contract_errors(old_contract, historical=True))
    return revision, old_contract


def _source_identity(sources, key):
    # Names are local to a witness. Equal content alone need not be the same event.
    row = sources[key]
    return row['sourceRef'], row['sha256']


def _support_at(chain, sources, refs, require):
    """An observation cannot cite itself or a later chain event as its basis."""
    require(all(refs([n.get('source')]) for n in chain))
    # Each digest here binds a whole ordered event, including its time and
    # actor. Other business sources may legitimately describe multiple stages.
    positions = {sources[n['source']]['sha256']: i for i, n in enumerate(chain)}

    def at(node):
        i = positions[sources[node['source']]['sha256']]

        def supported(names):
            if not refs(names):
                return False
            require(all(positions.get(sources[k]['sha256'], -1) < i for k in names),
                    'supplementary-self-or-later-source')
            return True
        return supported
    return at


def _continuity_chain(chain, roles, sources, refs, require):
    bound, proposal, dispatch, delivery, release, use, cleanup = [node['facts'] for node in chain]
    identity = {'actor', 'host', 'entry', 'profile', 'permissions'}
    writer = roles['executor']['actor']
    require(len({roles[name]['actor'] for name in ('coordinator', 'source', 'executor')}) == 3
            and all(role['entry'] == roles['executor']['entry'] for role in roles.values()))
    require(set(proposal) == identity | {'sourceThreadId', 'turn', 'callId', 'origin', 'businessInputs',
            'windowTokens', 'occupancyTokens', 'forecastWithReservesTokens', 'observations'}
            and proposal['origin'] == 'source-model'
            and all(a._execution_id(proposal[k]) for k in ('sourceThreadId', 'turn', 'callId'))
            and all(type(proposal[k]) is int for k in ('occupancyTokens', 'windowTokens', 'forecastWithReservesTokens'))
            and 0 < proposal['occupancyTokens'] <= proposal['windowTokens'] <= proposal['forecastWithReservesTokens']
            and proposal['occupancyTokens'] < proposal['forecastWithReservesTokens'])
    at = _support_at(chain, sources, refs, require)
    business_sources, dispatched_sources, delivered_sources = at(chain[1]), at(chain[2]), at(chain[3])
    inputs = proposal['businessInputs']
    require(isinstance(inputs, list) and 2 <= len(inputs) <= 128)
    for row in inputs:
        require(isinstance(row, dict) and set(row) == {'text', 'source'} and a._text(row['text'])
                and len(row['text']) <= 16384 and refs([row['source']])
                and sources[row['source']]['sha256'] == hashlib.sha256(row['text'].encode()).hexdigest())
    business_refs = [row['source'] for row in inputs]
    require(inputs[0]['text'] == bound['naturalInput'] and business_sources(business_refs))
    business = {_source_identity(sources, k) for k in business_refs}
    require(len(business) == len(inputs), 'continuity-duplicate-business-input')
    # The source knows its own call. The coordinator mints the transfer
    # later, so link those events before checking the receiver's account.
    require(set(dispatch) == identity | {'request', 'sourceThreadId', 'sourceTurnId', 'callId',
            'transfer', 'receiverThreadId', 'observations'}
            and dispatched_sources([dispatch['request']])
            and _source_identity(sources, dispatch['request']) == _source_identity(sources, chain[1]['source'])
            and dispatch['sourceThreadId'] == proposal['sourceThreadId']
            and dispatch['sourceTurnId'] == proposal['turn'] and dispatch['callId'] == proposal['callId']
            and a._execution_id(dispatch['receiverThreadId'])
            and dispatch['receiverThreadId'] != proposal['sourceThreadId']
            and dispatch['transfer'] == delivery.get('transfer')
            and delivered_sources([delivery.get('dispatch')])
            and _source_identity(sources, delivery['dispatch']) == _source_identity(sources, chain[2]['source']),
            'continuity-dispatch-mismatch')
    require(set(delivery) == identity | {'turn', 'coldReceiver', 'sourceQuiesced', 'writer', 'transfer',
            'receiverThreadId', 'dispatch',
            'inputs', 'output', 'observations'} and a._execution_id(delivery['turn']) and a._execution_id(delivery['transfer'])
            and delivery['coldReceiver'] is True and delivery['sourceQuiesced'] is True
            and delivered_sources(delivery['inputs']) and delivered_sources([delivery['output']]))
    # Link the receiver to the actual input events, including later corrections.
    # A digest alone cannot distinguish equal text from a different episode.
    # Additional materials are allowed. Observers still check meaning and timing.
    received = {_source_identity(sources, k) for k in delivery['inputs']}
    output = _source_identity(sources, delivery['output'])
    require(received.issuperset(business), 'continuity-receiver-input-missing')
    require(output not in received, 'continuity-output-reuses-input')
    # No earlier source or controller event can substitute for receiver work.
    output_digest = sources[delivery['output']]['sha256']
    require(all(output_digest != sources[n['source']]['sha256'] for n in chain[:3]),
            'continuity-output-reuses-source-event')
    require(set(release) == identity | {'transfer', 'writer', 'output', 'subscriptionReleased', 'observations'}
            and release['transfer'] == delivery['transfer'] and release['subscriptionReleased'] is True)
    require(set(use) == identity | {'turn', 'writer', 'output', 'receiverThreadId', 'actualEffect', 'observations'}
            and a._text(use['actualEffect']) and a._execution_id(use['turn']) and use['turn'] != delivery['turn'])
    require(delivery['receiverThreadId'] == dispatch['receiverThreadId'] == use['receiverThreadId'],
            'continuity-receiver-mismatch')
    for node in chain[1:6]:
        row = node['facts']
        observed = at(node)
        require(observed(row['observations']))
        if node['type'] not in {'unprompted-proposal', 'handoff-dispatch'}:
            require(row['writer'] == writer and refs([row['output']])
                    and _source_identity(sources, row['output']) == output)
    require(_released(cleanup, identity, at(chain[-1])))


def _coordinator_invocation(material, execution, original, origin, sources, refs, require):
    """Check retained bytes with the same parser that prepares native Skill input."""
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
    at = _support_at(chain, sources, refs, require)
    support = {n['type']: at(n) for n in chain}
    interpretation_sources = support['goal-interpretation']
    facts = {n['type']: n['facts'] for n in chain}
    bound, incoming = facts['pre-effect-binding'], facts['ordinary-goal-input']
    interpretation, applied = facts['goal-interpretation'], facts['requirements-applied']
    adopted, cleanup = facts['useful-adoption'], facts['cleanup']
    require(set(incoming) == identity_fields | {'origin', 'inputSource', 'naturalInput'}
            and incoming['origin'] == execution['inputMode']
            and incoming['naturalInput'] == bound['naturalInput']
            and support['ordinary-goal-input']([incoming['inputSource']]))
    require(set(interpretation) == identity_fields | {'inputSource', 'materialSources', 'resolution', 'requirements'}
            and interpretation_sources([interpretation['inputSource']])
            and _source_identity(sources, interpretation['inputSource'])
                == _source_identity(sources, incoming['inputSource'])
            and interpretation_sources(interpretation['materialSources']))
    resolution = interpretation['resolution']
    require(isinstance(resolution, dict) and set(resolution) == {'mode', 'alternatives', 'basis', 'clarificationSources'}
            and resolution['mode'] in {'source-grounded-interpretation', 'necessary-clarification'}
            and a._text(resolution['basis']) and isinstance(resolution['alternatives'], list)
            and 2 <= len(resolution['alternatives']) <= 8
            and all(a._text(v) for v in resolution['alternatives'])
            and len(set(resolution['alternatives'])) == len(resolution['alternatives'])
            and ((resolution['mode'] != 'necessary-clarification' and resolution['clarificationSources'] == [])
                 or interpretation_sources(resolution['clarificationSources'])))

    def artifact(value, supported):
        return (isinstance(value, dict) and set(value) == {'id', 'source', 'sha256'}
            and a._text(value['id']) and supported([value['source']])
            and value['sha256'] == sources[value['source']]['sha256'])
    def same_artifact(value, expected, supported):
        return artifact(value, supported) and all(value[k] == expected[k] for k in ('id', 'sha256'))

    requirements = interpretation['requirements']
    require(artifact(requirements, interpretation_sources))

    def same_requirements(value, supported):
        # The consumer may use a copy of the output. A different business's
        # identical wording cannot supply the interpreted requirements.
        return (same_artifact(value, requirements, supported)
                and _source_identity(sources, value['source']) == _source_identity(sources, requirements['source']))

    application_sources = support['requirements-applied']
    adoption_sources = support['useful-adoption']
    require(set(applied) == identity_fields | {'requirements', 'applicationSources', 'output'}
            and same_requirements(applied['requirements'], application_sources)
            and application_sources(applied['applicationSources']) and artifact(applied['output'], application_sources))
    require(set(adopted) == identity_fields | {'requirements', 'output', 'useSources', 'useful'}
            and same_requirements(adopted['requirements'], adoption_sources)
            and same_artifact(adopted['output'], applied['output'], adoption_sources)
            and adoption_sources(adopted['useSources']) and adopted['useful'] is True)
    require(_released(cleanup, identity_fields, support['cleanup']))


def _correction(root, witness, contract, subject, budget, now, candidate_time):
    """Independent consequence only: never a substitute case or CLI admission."""

    def require(value, *codes):
        if not value:
            if codes:
                raise a._CaseRejection(*codes)
            raise ValueError('unsupported independent correction')

    policy = contract['acceptance']['admission']
    rule = a._INDEPENDENT_OBLIGATION_POLICY
    require(policy.get('independentObligationEvidence') == rule)
    require(set(witness) == {'schema', 'type', 'obligation', 'execution', 'chain', 'sources',
        'quality', 'knownFailuresAndLimits', 'current', 'sourceEpochs', 'reviewBundle'}
        and witness['type'] == rule['type'])
    oid = rule['obligation']
    obligation = next(o for r in policy['acceptanceRequirements']
                      if r['id'] == 'A04' for o in r['outcomeObligations'] if o['id'] == oid)
    require(a._json(witness['obligation']) == a._json(obligation) and obligation['scope'] == 'v33-systemic-correction'
            and obligation['claim'] == 'function' and obligation['expected'] is True)
    sources = witness['sources']
    refs = _source_references(sources, require)

    execution = witness['execution']
    require(isinstance(execution, dict) and set(execution) == {'loadedPackage', 'episodeId',
        'operationId', 'actor', 'host', 'entry', 'profile'}
        and all(a._execution_id(execution[k]) for k in ('episodeId', 'operationId', 'actor'))
        and all(a._text(execution[k]) for k in ('host', 'entry'))
        and isinstance(execution['profile'], dict) and bool(execution['profile']))
    loaded = execution['loadedPackage']
    require(isinstance(loaded, dict) and set(loaded) == {'sha256', 'sources', 'limits'}
            and (loaded['sha256'] is None or isinstance(loaded['sha256'], str)
                 and re.fullmatch(r'[0-9a-f]{64}', loaded['sha256']))
            and refs(loaded['sources']) and a._text(loaded['limits']))

    def projection(source, rev, expected):
        require(_selected_role_entry(source, execution, executes=True))
        projection = next(p for p in source['delivery']['hostProjections'] if p['id'] == execution['host'])
        package = a.projection_package(projection)
        require(a._revision_package_snapshot(root, rev, package, budget)['sha256'] == expected == projection['packageSha256'])
        return package
    current = witness['current']
    require(supplement_current_valid(policy, current, independent=True)
            and current['subject'] == subject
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
        revision, old_contract = _historical_contract(root, old, subject, contract, require)
        require(revision not in revisions)
        revisions.add(revision)
        old_package = projection(old_contract, revision, epoch['projectionPackageSha256'])
        _differences(epoch['differences'], a._impact_differences(root, revision, subject['revision'],
            (old_package, package), [obligation['source']['path']], budget, complete=True), 'path', refs, require)
        _differences(epoch['normativeDifferences'], a._normative_differences(old_contract, contract), 'pointer', refs, require)
    chain = witness['chain']
    require(isinstance(chain, list) and 4 <= len(chain) <= 128 and all(isinstance(n, dict) for n in chain)
            and [n.get('type') for n in chain[:-2]] == ['authority'] + ['correction'] * (len(chain)-3)
            and {n.get('type') for n in chain[-2:]} == {'poststate', 'cleanup'})
    at_stage = _support_at(chain, sources, refs, require)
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
        supporting = at_stage(node)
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
                    and all(supporting(facts[k]) for k in ('cause', 'targets', 'result')) and facts['success'] is True)
            effects.add(facts['callId'])
        elif node['type'] == 'poststate':
            require(set(facts) == {'affected', 'preserved', 'retainedFailures', 'verification', 'adoption'}
                    and all(supporting(facts[k]) for k in ('preserved', 'verification', 'adoption'))
                    and isinstance(facts['retainedFailures'], list)
                    and (not facts['retainedFailures'] or supporting(facts['retainedFailures'])))
            affected = facts['affected']
            require(isinstance(affected, list) and 1 <= len(affected) <= 128)
            names = set()
            for row in affected:
                require(isinstance(row, dict) and set(row) == {'target', 'disposition', 'before', 'after', 'verification', 'basis'}
                        and a._text(row['target']) and row['target'] not in names
                        and row['disposition'] in {'corrected-and-verified', 'valid-and-preserved'}
                        and all(supporting(row[k]) for k in ('before', 'after', 'verification')) and a._text(row['basis']))
                names.add(row['target'])
            require(any(row['disposition'] == 'corrected-and-verified' for row in affected))
        else:
            require(_released(facts, set(), supporting))
    require(previous <= observed and used == revisions)
    _quality(contract, witness['quality'], witness['knownFailuresAndLimits'], [oid], refs, require)
    digest = a._evidence_review(witness, policy, subject, now, observed.timestamp(), require)
    return {'evidenceKind': witness['type'], 'evidenceSha256': digest, 'current': copy.deepcopy(current),
            'scope': obligation['scope'], 'claim': obligation['claim'], 'criterion': copy.deepcopy(obligation['source']),
            'supportedObligations': [oid], 'episodeId': execution['episodeId'], 'operationId': execution['operationId'],
            'entry': execution['entry'], 'executor': _executor_site(execution)}


def _quality(contract, quality, negatives, selected, refs, require):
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


def _released(facts, identity_fields, valid_poststate):
    return (set(facts) == identity_fields | {'resourcesReleased', 'poststate'}
            and facts['resourcesReleased'] is True and valid_poststate(facts['poststate']))


def _source_references(sources, require):
    require(isinstance(sources, dict) and 1 <= len(sources) <= _MAX_SOURCES)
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
