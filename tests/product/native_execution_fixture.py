"""Shared fixtures for native execution, interrupted writes and receiver changes."""

import base64
import hashlib
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time


ROOT = Path(__file__).resolve().parents[2]
BRIDGE = ROOT / 'plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs'
CHECKPOINT = BRIDGE.with_name('task-checkpoint.cjs')


def assert_fields(case, record, expected):
    """Check named JSON fields in order. Compare the entire value at each path."""
    for path, value in expected.items():
        actual = record
        for field in path.split('.'):
            actual = actual[field]
        case.assertEqual(actual, value, path)


def write_fixture_json(path, value):
    path.write_text(json.dumps(value), encoding='utf-8')


def read_fixture_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


class NativeExecutionFixture:
    """Drive the local wire and reconcile effects with the task-state fixture."""

    def run_wire(self, data):
        return subprocess.run([self.node, str(self.wire_entry)], input=data, capture_output=True,
            env=self.env, cwd=self.work, timeout=10)

    def start_execution_wire(self, capability_cli=None, direct=False, peer_mode=None, state_delay_ms=None, contain=False):
        host = ROOT / 'tests/product/native_execution_mcp_host.cjs'
        command = [self.node, str(BRIDGE)] if direct else [self.node, str(host), str(self.root / 'native-wire.jsonl')]
        if capability_cli is not None and not direct:
            command.append(str(capability_cli))
        elif peer_mode is not None:
            command.extend(['', peer_mode])
        if state_delay_ms is not None:
            # Real checkpoint reader, with a one-shot delayed storage response.
            # No fake current-state fields and no model/native target factory.
            delayed = self.work/'delayed-state-host.cjs'
            delayed.write_text("const fs=require('node:fs');const bridge=require("+json.dumps(str(BRIDGE))+
                ");const {operate}=require("+json.dumps(str(CHECKPOINT))+
                ");let delayed=true;bridge.serve(process.stdin,process.stdout,'fixed-delayed-state',{readState(request){const result=operate(request);if(delayed){delayed=false;Atomics.wait(new Int32Array(new SharedArrayBuffer(4)),0,0,"+
                str(state_delay_ms)+");}return result;}}).catch(()=>{process.exitCode=1;});", encoding='utf-8')
            command = [self.node, str(delayed)]
        options = dict(stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, encoding='utf-8', env=self.env, cwd=self.work)
        if contain:
            from tests.product.test_codex_capabilities import owned_process
            owner = owned_process(command, **options)
            process = owner.__enter__()
            self.addCleanup(owner.__exit__, None, None, None)
        else:
            process = subprocess.Popen(command, **options)
        responses = queue.Queue()
        def receive():
            for line in process.stdout:
                responses.put(json.loads(line))
        reader = threading.Thread(target=receive, daemon=True)
        reader.start()
        def cleanup():
            if process.stdin and not process.stdin.closed:
                process.stdin.close()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill(); process.wait(timeout=5)
            reader.join(timeout=2)
            process.stdout.close(); process.stderr.close()
        self.addCleanup(cleanup)
        sequence = 0
        def send(method, params=None, notification=False):
            nonlocal sequence
            sequence += 1
            message = {'jsonrpc': '2.0', 'method': method}
            if not notification:
                message['id'] = sequence
            if params is not None:
                message['params'] = params
            process.stdin.write(json.dumps(message) + '\n'); process.stdin.flush()
            return sequence
        send('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {},
                           'clientInfo': {'name': 'fixture', 'version': '1'}})
        self.assertEqual(responses.get(timeout=5)['id'], 1)
        send('notifications/initialized', notification=True)
        def call(action, **arguments):
            params = {**self.params, 'name': 'coordinate_task_execution',
                      'arguments': {'cwd': str(self.work), 'action': action, **arguments}}
            ident = send('tools/call', params)
            if action in ('prepare', 'prepare-if-needed'):
                call.prepare_request_id = ident
            response = responses.get(timeout=8)
            self.assertEqual(response['id'], ident, response)
            return response['result']
        return process, responses, send, call

    def catalog_workspace(self, send, responses, cwd=None, turn_id=None, call_id=None):
        native = self.turn_metadata
        session = native['session_id']
        request_id = send('tools/call', {'name': 'inspect_tool_failure',
            '_meta': {'threadId': session}, 'arguments': {'session_id': session,
                'turn_id': turn_id or native['turn_id'], 'tool_use_id': call_id, 'cwd': str(cwd or self.work)}})
        self.assertEqual(responses.get(timeout=5)['id'], request_id)

    def direct_state_caller(self, *, timeout=15, max_bytes=None):
        _, responses, send, _ = self.start_execution_wire(direct=True)

        def call(name, *, params=None, cancel=False, **arguments):
            ident = send('tools/call', {**(params or self.params), 'name': name,
                                        'arguments': dict(cwd=str(self.work), **arguments)})
            if cancel:
                send('notifications/cancelled', {'requestId': ident}, notification=True)
            frame = responses.get(timeout=timeout)
            self.assertEqual(frame['id'], ident)
            if max_bytes is not None:
                self.assertLess(len(frame['result']['content'][0]['text'].encode()), max_bytes)
            return frame['result']
        return call

    def bind_candidate_review(self, snapshot, revision, inputs, next_action):
        self.assert_bound(snapshot['epoch'], revision, result='Review the authorized fixed candidate',
            inputs=inputs, outputs=[{'path': 'review.json'}], nextAction=next_action, canContinue=True)

    def execution_contract(self):
        self.native_context()
        write_fixture_json(self.work / 'drain.json', {'fixture': True,
            'meaning': 'independently checked fixture has no concurrent business writer'})
        preview = self.native_input_preview()
        self.bind_candidate_review(preview, 0, ['drain.json'], 'Perform the bounded review')
        status = self.native_input_preview()
        return dict(epoch=status['epoch'], expectedRevision=status['revision'], scopeRef='fixed-review',
            model='fixture', intake='Inspect this fixed candidate.', continuation='Review one portion.',
            postRelease='Complete the remaining review.', deadlineMs=int(time.time()*1000)+20000,
            authoritySourceRef='native-user-input:fixture', quiescenceSourceRef='drain.json')

    def execution_failure_context(self, value):
        closed = value.get('nativeClosed')
        closed = closed if isinstance(closed, dict) else {}
        pending = value.get('pendingEffect')
        pending = pending if isinstance(pending, dict) else {}
        return json.dumps({'phase': value.get('phase'), 'failure': value.get('failure'),
            'busy': value.get('busy'), 'pendingKind': pending.get('kind'),
            'nativeClosed': {key: closed.get(key) for key in
                ('closed', 'forced', 'exitCode', 'exitObserved', 'closeObserved')}}, sort_keys=True)

    def execution_state(self, status):
        return read_fixture_json(next(self.state.rglob(status['stateEvidence']['sha256'] + '.json')))

    def execution_until(self, call, operation_id, predicate, *, timeout=8):
        deadline = time.monotonic()+timeout
        while time.monotonic() < deadline:
            reply = call('inspect', operationId=operation_id)
            self.assert_mcp_success(reply)
            value = reply['structuredContent']
            if predicate(value):
                return value
            time.sleep(0.02)
        self.fail('fixed execution did not reach expected bounded phase: '+self.execution_failure_context(value))

    def delayed_capability_fixture(self):
        fixture = self.work / 'selected-cli.cjs'
        fixture.write_text("""
const fs=require('node:fs'),path=require('node:path');
if(process.argv.includes('--version')){console.log('codex-cli fixed-fixture');process.exit(0);}
const log=path.join(__dirname,'capability-close.jsonl');
const rl=require('node:readline').createInterface({input:process.stdin});
rl.on('line',line=>{const r=JSON.parse(line);
 if(r.method==='initialize')console.log(JSON.stringify({id:r.id,result:{userAgent:'fixed-fixture'}}));
 if(r.method==='skills/list')console.log(JSON.stringify({id:r.id,result:{data:[{cwd:r.params.cwds[0],skills:[],errors:[]}]}}));
});
rl.on('close',()=>{fs.appendFileSync(log,JSON.stringify({event:'eof',pid:process.pid})+'\\n');
 setTimeout(()=>{fs.appendFileSync(log,JSON.stringify({event:'natural-exit',pid:process.pid})+'\\n');},1300);});
""", encoding='utf-8')
        return fixture

    def wait_for_execution_review(self, call, operation_id, *, stage=None, timeout=8):
        def pending(state):
            review = state['reviewRequest']
            return review is not None and (stage is None or review['stage'] == stage)
        return self.execution_until(call, operation_id, pending, timeout=timeout)

    def execution_review(self, call, operation_id, review, decision, source_ref):
        return call('review', operationId=operation_id, reviewId=review['reviewId'],
            observationSha256=review['observationSha256'], decision=decision, sourceRef=source_ref)

    def execution_accept(self, call, operation_id, stage, *, timeout=8):
        waiting = self.wait_for_execution_review(call, operation_id, timeout=timeout)
        review = waiting['reviewRequest']
        self.assertEqual(review['stage'], stage)
        result = self.execution_review(call, operation_id, review, 'allow', 'fixed-independent-review')
        self.assert_mcp_success(result)
        return waiting

    def start_minute_execution(self):
        contract = self.execution_contract()
        contract['deadlineMs'] = int(time.time() * 1000) + 60000
        _, _, _, call = self.start_execution_wire()
        return contract, call

    def execution_write_contract(self):
        contract = self.execution_contract()
        contract.update(sandbox='workspace-write', writeScope={'authoritySourceRef': 'drain.json',
            'outputs': [{'path': 'review.json', 'expectedSha256': None, 'expectedEffect': 'Two fixed fixture writes'}]})
        return contract

    def assert_no_native_wire(self):
        self.assertFalse((self.root / 'native-wire.jsonl').exists())

    def execution_wire(self):
        return [json.loads(line) for line in (self.root/'native-wire.jsonl').read_text(encoding='utf-8').splitlines()]

    def execution_prepare(self, call, **arguments):
        reply = call('prepare', **arguments)
        self.assert_mcp_success(reply)
        return reply['structuredContent']['operationId']

    def execution_evidence(self, call, operation_id, evidence_id, **options):
        reply = call('read-evidence', operationId=operation_id, evidenceId=evidence_id, **options)
        return json.loads(reply['structuredContent']['text'])

    def execution_at_phase(self, call, operation_id, *phases, timeout=8):
        return self.execution_until(call, operation_id, lambda value: value['phase'] in phases, timeout=timeout)

    def execution_intake(self, call, contract, *, timeout=8):
        operation_id = self.execution_prepare(call, **contract)
        for stage in ('prepare', 'target-created'):
            self.execution_accept(call, operation_id, stage, timeout=timeout)
        self.execution_at_phase(call, operation_id, 'awaiting-intake-review', timeout=timeout)
        return operation_id

    def start_write_intake(self, peer_mode='workspace-write'):
        contract = self.execution_write_contract()
        _, _, _, call = self.start_execution_wire(peer_mode=peer_mode)
        return call, self.execution_intake(call, contract), contract

    def prepare_skill_execution(self, *, enabled=True):
        contract = self.execution_contract()
        fixture, request = self.execution_skill(enabled=enabled)
        _, _, _, call = self.start_execution_wire(capability_cli=fixture)
        return call, self.execution_prepare(call, **contract, skillRequest=request), request

    def write_execution_skill(self, name, metadata=''):
        skill = self.work/'managed'/name/'SKILL.md'
        policy = skill.parent/'agents'/'openai.yaml'
        policy.parent.mkdir(parents=True)
        skill.write_text(f'---\nname: {name}\n{metadata}---\nReview evidence for the candidate.\n', encoding='utf-8')
        policy.write_text('policy:\n  allow_implicit_invocation: false\n', encoding='utf-8')
        return {'name': name, 'path': str(skill), 'expectedSha256': hashlib.sha256(skill.read_bytes()).hexdigest(),
                'expectedPolicySha256': hashlib.sha256(policy.read_bytes()).hexdigest()}, policy

    def execution_skill(self, enabled=True, *, catalog_mode='normal', extra_skills=()):
        from types import SimpleNamespace
        from tests.product.test_codex_capabilities import CodexCapabilitiesTests
        selection, _ = self.write_execution_skill('sample')
        selection['invocationReview'] = {'disposition': 'delegated-explicit',
            'sourceRef': 'current-bound-goal-and-source', 'basis': 'Read-only evidence work under the current goal.'}
        skill = Path(selection['path'])
        fixture = CodexCapabilitiesTests.fixture(SimpleNamespace(root=self.work, skill=skill,
            log=self.work/'skill-query.jsonl'), enabled=enabled, duplicate=True, mode=catalog_mode,
            extra_skills=extra_skills)
        return fixture, {'originalRequest': 'Review the candidate',
            'delegation': {'sourceRef': 'current-bound-goal', 'scope': 'Review only'},
            'selection': selection}

    def execution_skill_batch(self, *, companion_reviewed=True):
        selection, policy = self.write_execution_skill('companion')
        fixture, primary = self.execution_skill(extra_skills=(
            {'name': 'companion', 'path': selection['path'], 'enabled': True, 'scope': 'user'},))
        if companion_reviewed:
            selection['invocationReview'] = {**primary['selection']['invocationReview'], 'sourceRef': 'companion-source-review'}
        return fixture, [primary, {**primary, 'selection': selection}], policy

    def check_prestart_slot_reclamation(self, disposition):
        contract, call = self.start_minute_execution()
        first = None
        for number in range(18):
            reply = call('prepare', **contract)
            self.assertFalse(reply['isError'], (number, reply))
            operation_id = reply['structuredContent']['operationId']
            first = first or operation_id
            waiting = self.wait_for_execution_review(call, operation_id)
            review = waiting['reviewRequest']
            self.assertEqual(review['stage'], 'prepare')
            if disposition == 'deny':
                self.execution_review(call, operation_id, review, 'deny', 'fixture-denial')
            else:
                call('cancel', operationId=operation_id, reason='Fixture cancelled before any dispatch')
            phase = 'held' if disposition == 'deny' else 'cancelled-held'
            self.execution_until(call, operation_id, lambda x: x['phase']==phase and not x['busy'])
        retained = call('inspect', operationId=first)
        self.assert_mcp_success(retained)
        self.assertEqual(retained['structuredContent']['phase'], phase)
        self.assertEqual(retained['structuredContent']['controllerState'], 'not-owned-current-process')
        locator = retained['structuredContent']['stateEvidence']
        evidence = call('read-evidence', operationId=first, evidenceId=locator['sha256'])
        self.assert_mcp_success(evidence)
        self.assert_no_native_wire()

    def check_unsettleable_execution(self, mode):
        contract = self.execution_contract()
        _, _, _, call = self.start_execution_wire(peer_mode=mode)
        operation_id = self.execution_prepare(call, **contract)
        for stage in (['prepare'] if mode == 'hang-on-eof' else ['prepare', 'target-created']):
            self.execution_accept(call, operation_id, stage)
        if mode == 'hang-on-eof':
            self.wait_for_execution_review(call, operation_id, stage='target-created')
        elif mode == 'normal':
            self.execution_at_phase(call, operation_id, 'awaiting-intake-review')
            self.assertFalse(call('commit', operationId=operation_id)['isError'])
            waiting = self.wait_for_execution_review(call, operation_id)
            review = waiting['reviewRequest']
            self.assertFalse(self.execution_review(call, operation_id, review, 'allow', 'fixed-writer-review')['isError'])
            self.execution_at_phase(call, operation_id, 'awaiting-release-review')
        else:
            self.execution_until(call, operation_id, lambda x: x['pendingEffect'] is not None
                and x['pendingEffect']['method']=='turn/start' and x['pendingEffect']['requestRef'] is not None)
        stopped = call('cancel', operationId=operation_id, reason='Stop fixed peer and inspect uncertain effects')['structuredContent']
        self.assertIsNone(stopped['reconciliationBasis'])
        wire = (self.root/'native-wire.jsonl').read_bytes()
        result = call('reconcile', operationId=operation_id, epoch=contract['epoch'],
            expectedRevision=contract['expectedRevision'], recordRevision=0,
            recordSha256='a'*64, leaseSha256='b'*64, deadlineMs=int(time.time()*1000)+10000)
        self.assertTrue(result['isError'])
        self.assertEqual(result['structuredContent']['reason'], 'EXTERNAL_STOPPED_NOT_APPLICABLE')
        self.assertEqual((self.root/'native-wire.jsonl').read_bytes(), wire)

    def recovery_turn(self, turn_id, prompt):
        meta = self.turn_metadata
        meta['turn_id'] = turn_id
        self.append_rollout(self.rollout_path(), self.turn_context_record(turn_id, meta['model']))
        self.submit_native_text(prompt)
        return self.native_input_preview()

    def make_interrupted_creation(self, operation_id):
        """Recreate the durable v3.3.24 gap after thread/start and before source recheck."""
        folder = next(self.state.rglob(operation_id))
        status = json.loads((folder/'status.json').read_bytes())
        state = json.loads((folder/(status['stateEvidence']['evidenceId'] + '.json')).read_bytes())
        script = r"""
const r = require(process.argv[1]).openCarrierRecorder({path:process.argv[2]});
try {
  const row = r.read(process.argv[3], process.argv[4]), state = structuredClone(row.state);
  state.pendingEffect = state.lastNativeReceipt.request;
  state.failure.priorPhase = 'prepared';
  state.failure.code = 'CANCELLED';
  state.phase = 'cancelled-held';
  state.target = null;
  r.compareAndSet(state.transferId, row.revision, state, row.lease);
  console.log(JSON.stringify(state));
} finally { r.close(); }
"""
        written = subprocess.run([self.node, '-e', script, str(BRIDGE.with_name('carrier-recorder.cjs')),
            str(folder.parent/'carrier.sqlite'), operation_id, state['scopeRef']],
            check=True, capture_output=True, timeout=5)
        old = json.loads(written.stdout)
        evidence = written.stdout.strip()
        digest = hashlib.sha256(evidence).hexdigest()
        (folder/(digest + '.json')).write_bytes(evidence)
        status.update(phase=old['phase'], target=None, failure='CANCELLED', reconciliationBasis=None,
            stateEvidence=dict(evidenceId=digest, sha256=digest, bytes=len(evidence)),
            pendingEffect={k: old['pendingEffect'][k] for k in ('kind', 'method', 'requestRef')})
        write_fixture_json(folder/'status.json', status)
        return old

    def check_stopped_reconciliation(self, mode):
        contract = self.execution_contract()
        process, _, _, call = self.start_execution_wire(
            peer_mode='reader-queue-close' if mode == 'creation-queue' else None)
        if mode == 'expired':
            # Expire during target review. Keep fixture startup outside the plan's deadline.
            contract['deadlineMs'] = int(time.time()*1000)+5000
        operation_id = self.execution_prepare(call, **contract)
        self.execution_accept(call, operation_id, 'prepare')
        self.wait_for_execution_review(call, operation_id, stage='target-created')
        if mode == 'expired':
            self.execution_at_phase(call, operation_id, 'held')
        process.stdin.close(); process.wait(timeout=5)
        wire_before = (self.root/'native-wire.jsonl').read_bytes()
        if mode == 'interrupted-creation':
            original = self.make_interrupted_creation(operation_id)
        # A genuinely new native input/turn is appended; the old source is not
        # resurrected and its plan/deadline are not rewritten for recovery.
        current = self.recovery_turn('current-recovery-turn',
            'Reconcile the stopped review and continue the same authorized scope.')
        self.bind_candidate_review(
            current, current['revision'], ['drain.json'], 'Reconcile the stopped preparation')
        current = self.native_input_preview()
        original_deadline = contract['deadlineMs']
        contract.update(epoch=current['epoch'], expectedRevision=current['revision'])
        _, _, _, fresh = self.start_execution_wire()
        old = fresh('inspect', operationId=operation_id)['structuredContent']
        basis = old.get('reconciliationBasis')
        self.assertIsNotNone(basis, 'known-stopped external lease has no public reconciliation basis')
        if mode == 'interrupted-creation':
            self.assertIsNone(old['target'])
            self.assertEqual(old['pendingEffect']['method'], 'thread/start')
            self.assertIsNone(old.get('targetReconciliationBasis'))
        self.assertFalse(fresh('reconcile', operationId=operation_id, epoch=contract['epoch'],
            expectedRevision=contract['expectedRevision'], deadlineMs=int(time.time()*1000)+10000, **basis)['isError'])
        waiting = self.wait_for_execution_review(fresh, operation_id)
        review = waiting['reviewRequest']
        self.assertEqual(review['stage'], 'external-known-stopped')
        self.assertEqual(review.get('receiverChangeSourceRequired', False), mode == 'creation-queue')
        if mode == 'interrupted-creation':
            body = fresh('read-evidence', operationId=operation_id,
                evidenceId=review['observationSha256'], maxChars=16000)['structuredContent']
            self.assertEqual(json.loads(body['text'])['original']['state'], original)
            self.assertEqual(waiting['writer'], 'source')
            self.assertIsNotNone(waiting['pendingEffect'])
        if mode == 'record-change':
            body = fresh('read-evidence', operationId=operation_id,
                evidenceId=review['observationSha256'], maxChars=16000)['structuredContent']
            scope = json.loads(body['text'])['original']['state']['scopeRef']
            script = "const r=require(process.argv[1]).openCarrierRecorder({path:process.argv[2]});const s=r.read(process.argv[3],process.argv[4]);r.compareAndSet(process.argv[3],s.revision,s.state,s.lease);r.close();"
            changed = subprocess.run([self.node, '-e', script, str(BRIDGE.with_name('carrier-recorder.cjs')),
                str(next(self.state.rglob('carrier.sqlite'))), operation_id, scope], capture_output=True, timeout=5)
            self.assertEqual(changed.returncode, 0, changed.stderr)
        if mode == 'source-paused':
            self.assertFalse(self.pause_checkpoint(
                contract['epoch'], contract['expectedRevision'], reason='User paused before settlement.')['isError'])
        decision = self.execution_review(fresh, operation_id, review, 'allow', 'independent-old-actor-and-resource-effect-review')
        if mode == 'creation-queue':
            self.assert_mcp_failure(decision)
            self.assertEqual(decision['structuredContent']['reason'], 'receiver-change-unresolved')
            self.assertEqual(self.wait_for_execution_review(fresh, operation_id)['reviewRequest'], review)
            decision = fresh('review', operationId=operation_id, reviewId=review['reviewId'],
                observationSha256=review['observationSha256'], decision='allow',
                sourceRef='independent-creation-review', receiverChangeSourceRef='fixture: queued pause verified')
        if mode in ('record-change', 'source-paused'):
            self.assert_mcp_failure(decision)
            self.assertEqual(decision['structuredContent']['reason'],
                'stopped-record-basis-changed' if mode == 'record-change' else 'current-source-not-executable')
            self.assertEqual((self.root/'native-wire.jsonl').read_bytes(), wire_before)
            self.assertIsNotNone(fresh('inspect', operationId=operation_id)['structuredContent']['reconciliationBasis'])
            return
        self.assert_mcp_success(decision)
        stopped = fresh('inspect', operationId=operation_id)['structuredContent']
        self.assertEqual(stopped['phase'], 'external-source-retained')
        evidence = fresh('read-evidence', operationId=operation_id,
            evidenceId=stopped['stateEvidence']['evidenceId'], maxChars=16000)['structuredContent']
        record = json.loads(evidence['text'])
        assert_fields(self, record, {
            'plan.deadlineMs': original_deadline, 'failure': record['reconciliation']['originalFailure'],
            'reconciliation.originalDeadlineMs': original_deadline,
            'reconciliation.currentSource.turnId': 'current-recovery-turn',
        })
        if mode == 'creation-queue':
            self.assertEqual(record['nativeClosed']['receiverCheck'], 'changed')
            self.assertEqual(record['reconciliation']['receiverChangeSourceRef'], 'fixture: queued pause verified')
            self.assertEqual(record['turnStarts'], 0)
            return
        if mode == 'expired':
            self.assertLess(original_deadline, int(time.time()*1000))
            self.assertEqual(record['failure']['code'], 'DEADLINE_EXCEEDED')
            contract['deadlineMs'] = int(time.time()*1000)+20000
        self.assertEqual((self.root/'native-wire.jsonl').read_bytes(), wire_before)
        if mode == 'interrupted-creation':
            self.assertEqual(record['lastNativeReceipt'], original['lastNativeReceipt'])
            self.assertEqual(record['reconciliation']['originalPendingEffect'], original['pendingEffect'])
            self.assertEqual(record['failure'], original['failure'])
            self.assertEqual(record['target']['threadId'], original['lastNativeReceipt']['response']['thread']['id'])
            self.assertIsNone(stopped['pendingEffect'])
            self.assertEqual(stopped['writer'], 'source')
            self.assertEqual(record['turnStarts'], 0)
            return
        retried = fresh('prepare', **contract)
        self.assert_mcp_success(retried)
        retry_id = retried['structuredContent']['operationId']
        self.wait_for_execution_review(fresh, retry_id)
        self.assertEqual((self.root/'native-wire.jsonl').read_bytes(), wire_before)
        self.assertFalse(fresh('cancel', operationId=retry_id, reason='fixture completed without replay')['isError'])

    def check_target_effect_reconciliation(self, mode):
        mode, _, final_notice = mode.partition(':')
        contract = self.execution_write_contract()
        same_controller = mode == 'source-intake-same-controller'
        late_effect = mode.startswith('late-effect')
        capacity = mode.startswith('source-intake-capacity')
        # Full-capacity filesystem verification has a separate prospective fixture budget.
        phase_timeout = 30 if capacity else 8
        protected_inputs = ['drain.json']
        if capacity:
            for index in range(98):
                name = 'protected-%02d.txt' % index
                (self.work/name).write_text('Immutable fixture input %d' % index, encoding='utf-8')
                protected_inputs.append(name)
            current = self.native_input_preview()
            self.bind_candidate_review(
                current, current['revision'], protected_inputs, 'Read-only intake at full capacity')
            current = self.native_input_preview()
            self.assertEqual(len(current['checkpoint']['inputs']), 99)
            self.assertEqual(len(current['checkpoint']['outputs']), 1)
            contract.update(epoch=current['epoch'], expectedRevision=current['revision'],
                            deadlineMs=int(time.time()*1000)+60000)
        policy_mode = {'source-policy': 'policy-readonly', 'source-policy-missing': 'policy-missing', 'source-requirements': 'requirements-deny',
                       'source-policy-commit-denied': 'workspace-write',
                       'source-policy-reader-prior-connection': 'policy-readonly'}.get(mode)
        source_intake = mode.startswith('source-intake') or policy_mode is not None
        peer_mode = policy_mode or ('normal' if source_intake else 'late-write-on-close' if late_effect else
                                    'write-ack-loss' if mode=='ack-loss' else 'write-interrupted')
        if final_notice:
            peer_mode += ':' + final_notice
        process, _, send, call = self.start_execution_wire(
            peer_mode=peer_mode, contain=late_effect or mode=='source-intake-reader-start-cancel')
        operation_id = self.execution_intake(call, contract, timeout=phase_timeout)
        if policy_mode:
            call('commit', operationId=operation_id)
            self.execution_accept(call, operation_id, 'write-prepare', timeout=phase_timeout)
            if mode == 'source-policy-commit-denied':
                waiting = self.wait_for_execution_review(call, operation_id, timeout=phase_timeout)
                review = waiting['reviewRequest']
                self.assertEqual(review['stage'], 'commit')
                self.execution_review(call, operation_id, review, 'deny', 'fixed-commit-denial')
            old = self.execution_at_phase(call, operation_id, 'held', timeout=phase_timeout)
        elif not source_intake:
            call('commit', operationId=operation_id)
            for stage in ('write-prepare', 'commit'):
                self.execution_accept(call, operation_id, stage, timeout=phase_timeout)
        if source_intake and not policy_mode:
            old = call('cancel', operationId=operation_id, reason='Actual user pause after read-only intake')['structuredContent']
        elif late_effect:
            self.execution_until(call, operation_id, lambda x: x['writer']=='target' and x['pendingEffect']
                and x['pendingEffect']['kind']=='native-turn', timeout=phase_timeout)
            self.assertFalse((self.work/'review.json').exists(), 'fixture effect occurred before cancellation')
            old = call('cancel', operationId=operation_id, reason='Cancel before the gated real file effect')['structuredContent']
            self.assertEqual(json.loads((self.work/'review.json').read_text())['timing'], 'after-stdin-close')
            assert_fields(self, old, {'phase': 'cancelled-held', 'pendingEffect.kind': 'native-turn'})
            self.assertIsNone(old['reconciliationBasis'])
            self.assertTrue(old['nativeClosed']['closed'])
        elif mode == 'ack-loss':
            self.execution_until(call, operation_id, lambda x: x['writer']=='target' and x['pendingEffect']
                and x['pendingEffect']['method']=='turn/start' and x['pendingEffect']['requestRef'], timeout=phase_timeout)
            old = call('cancel', operationId=operation_id, reason='Inspect uncertain ACK and actual partial effects')['structuredContent']
        else:
            old = self.execution_at_phase(call, operation_id, 'held', timeout=phase_timeout)
        if not same_controller:
            process.stdin.close(); process.wait(timeout=5)
        original_writer = 'source' if source_intake else 'target'
        self.assertEqual(old['writer'], original_writer)
        if source_intake:
            self.assertFalse((self.work/'review.json').exists())
        old_bytes = None if source_intake else (self.work/'review.json').read_bytes()
        reader_mode = mode.split('reader-', 1)[1] if 'reader-' in mode else None
        old_state = None
        if reader_mode:
            old_state = self.execution_state(old)
            if reader_mode == 'start-cancel':
                # The original controller checks the empty receiver before intake.
                # Both peers append to the same log and reuse request IDs.
                self.assertEqual(process.returncode, 0)
                self.assertTrue(old['nativeClosed']['closed'])
                intake_wire = self.execution_wire()
                self.assertEqual(intake_wire[-1]['method'], 'turn/start')
                self.assertEqual(sum(row['method']=='turn/start' for row in intake_wire), 1)
            if reader_mode in ('old-connection', 'prior-connection'):
                connection = old_state['connection'] if reader_mode=='old-connection' else old_state['priorNative']['connection']
                self.env['ACCORD_TEST_READER_CONNECTION_ID'] = connection['connectionId']
            if reader_mode in ('new', 'replaced'):
                # Change only the reader in the positive case. Substituting
                # items after shutdown is a separate contradiction.
                history = self.root/'native-wire.jsonl.turns.json'
                original_turns = read_fixture_json(history)
                self.assertEqual([item['type'] for item in original_turns[0]['items']],
                                 ['userMessage', 'agentMessage'])
                if reader_mode == 'replaced':
                    replacement = {'id': 'original-item', 'type': 'agentMessage', 'text': 'Persistent original item'}
                    write_fixture_json(history, [dict(original_turns[0], items=[replacement]), *original_turns[1:]])
            if reader_mode in ('missing', 'wrong', 'duplicate', 'extra', 'nonterminal'):
                history = self.root/'native-wire.jsonl.turns.json'
                turns = read_fixture_json(history)
                if reader_mode=='missing': turns = []
                elif reader_mode=='wrong': turns[0]['id'] = 'wrong-turn'
                elif reader_mode=='duplicate': turns += [dict(turns[0])]
                elif reader_mode=='extra': turns += [{'id': 'extra-turn', 'status': 'completed'}]
                else: turns[0]['status'] = 'inProgress'
                write_fixture_json(history, turns)
        if same_controller:
            fresh = call
        else:
            reader_process, _, _, fresh = self.start_execution_wire(
                peer_mode='reader-'+reader_mode if reader_mode else 'target-still-active' if mode=='active-target' else None,
                contain=late_effect or reader_mode=='start-cancel')
        self.env.pop('ACCORD_TEST_READER_CONNECTION_ID', None)
        old = fresh('inspect', operationId=operation_id)['structuredContent']
        basis = old.get('targetReconciliationBasis')
        self.assertIsNotNone(basis, 'known-stopped target has no typed effect reconciliation basis: '+self.execution_failure_context(old))
        effect = self.work/'effects.json'
        effect_ref = 'effects.json'
        write_fixture_json(effect, {'kind': 'external-target-effects/v1', 'operationId': operation_id,
            'recordSha256': basis['recordSha256'], 'actorSourceRef': 'fixed-old-peer-natural-close-and-exclusive-owner',
            'authoritySourceRef': 'new-current-fixture-input',
            'effects': [{'disposition': 'applied-verified' if late_effect else 'partial-effects-reviewed',
                'sourceRef': 'review.json:sha256:'+hashlib.sha256(old_bytes).hexdigest() if late_effect else 'independent-fixed-review.json-bytes'}],
            'unresolved': ['effect-not-yet-reviewed'] if mode in ('unknown', 'late-effect-unknown') else []})
        if mode == 'source-intake-capacity-effect-escape':
            (self.root/'effects.json').write_bytes(effect.read_bytes())
            effect_ref = '../effects.json'
        if mode in ('source-intake-capacity-effect-symlink', 'source-intake-capacity-effect-hardlink'):
            link = self.work/'effects-link.json'
            try:
                if mode.endswith('symlink'):
                    link.symlink_to(effect)
                else:
                    os.link(effect, link)
            except (OSError, NotImplementedError) as error:
                self.skipTest('Fixture link creation unavailable: '+str(error))
            effect_ref = link.name
        current = self.recovery_turn('target-recovery-turn',
            'Review the stopped partial effects and take back the remaining current task.')
        revised_inputs = {}
        if mode in ('input-change', 'source-intake-capacity-input-change'):
            (self.work/'drain.json').write_text('A different current source does not erase the original invariant.', encoding='utf-8')
            revised_inputs = {'revisionReason': 'Explicit fixture input change', 'inputRevisions': [{
                'path': 'drain.json', 'observed': {'present': True, 'sha256': hashlib.sha256((self.work/'drain.json').read_bytes()).hexdigest()},
                'reason': 'Explicit fixture source revision; original recovery still must reject this unsupported change.'}]}
        if mode == 'source-intake-capacity-output-change':
            revised_inputs['revisionReason'] = 'Explicit fixture output revision; recovery must still preserve the original output contract.'
        self.assert_bound(current['epoch'], current['revision'],
            result='Review the authorized fixed candidate', inputs=protected_inputs if capacity else ['drain.json', 'effects.json'],
            outputs=[{'path': 'changed-review.json' if mode=='source-intake-capacity-output-change' else 'review.json'}],
            nextAction='Reconcile actual effects without replay', canContinue=True, **revised_inputs)
        current = self.native_input_preview()
        args = dict(operationId=operation_id, epoch=current['epoch'], expectedRevision=current['revision'],
            deadlineMs=int(time.time()*1000)+(60000 if capacity else 20000), writerDisposition='target-retained' if mode in ('target-retained', 'source-intake-grant-target') else 'source-current', effectSourceRef=effect_ref, **basis)
        if mode == 'stale':
            args['recordRevision'] += 1
        if mode == 'paused':
            self.assertFalse(self.pause_checkpoint(
                current['epoch'], current['revision'],
                reason='Fixture user has not authorized resumption.')['isError'])
        before_turns = sum(row['method']=='turn/start' for row in self.execution_wire())
        reply = fresh('reconcile-target', **args)
        if final_notice:
            closed = self.execution_state(old)['nativeClosed']
            expected = {'target': 'changed', 'steer': 'changed', 'other': 'unchanged', 'partial': 'unverified'}
            self.assertEqual(closed['receiverCheck'], expected[final_notice])
            if final_notice != 'other':
                self.assert_mcp_failure(reply)
                self.assertEqual(reply['structuredContent']['reason'], 'receiver-change-unresolved')
                stopped = fresh('inspect', operationId=operation_id)['structuredContent']
                self.assertEqual(stopped['writer'], 'target')
                self.assertEqual(stopped['targetReconciliationBasis'], basis)
                self.assertEqual((self.work/'review.json').read_bytes(), old_bytes)
                self.assertEqual(sum(row['method']=='turn/start' for row in self.execution_wire()), before_turns)
                return
        if mode in ('stale', 'unknown', 'late-effect-unknown', 'paused', 'input-change', 'source-intake-grant-target',
                    'source-intake-capacity-input-change', 'source-intake-capacity-output-change',
                    'source-intake-capacity-effect-escape', 'source-intake-capacity-effect-symlink',
                    'source-intake-capacity-effect-hardlink'):
            self.assert_mcp_failure(reply)
            self.assertEqual(reply['structuredContent']['reason'], {'stale': 'stopped-record-basis-changed',
                'unknown': 'target-effects-unresolved', 'late-effect-unknown': 'target-effects-unresolved', 'paused': 'current-source-not-executable',
                'input-change': 'original-input-invariants-changed',
                'source-intake-grant-target': 'source-writer-must-remain-current',
                'source-intake-capacity-input-change': 'original-input-invariants-changed',
                'source-intake-capacity-output-change': 'original-output-contract-changed',
                'source-intake-capacity-effect-escape': 'unsafe-effect-source',
                'source-intake-capacity-effect-symlink': 'unsafe-execution-evidence',
                'source-intake-capacity-effect-hardlink': 'unsafe-execution-evidence'}[mode])
            self.assertEqual(fresh('inspect', operationId=operation_id)['structuredContent']['writer'], original_writer)
            return
        self.assert_mcp_success(reply)
        if reader_mode == 'start-cancel':
            marker = self.root/'native-wire.jsonl.reader-initializing'
            deadline = time.monotonic()+5
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(marker.exists())
            cancelled = fresh('cancel', operationId=operation_id, reason='Cancel recovery reader initialization')
            self.assert_mcp_success(cancelled)
            stopped = cancelled['structuredContent']
            self.assertEqual(stopped['phase'], 'cancelled-held')
            self.assertEqual(stopped['writer'], original_writer)
            self.assertFalse(stopped['busy'])
            self.assertEqual(stopped['failure'], 'reconciliation-cancelled')
            self.assertIsNone(stopped['reviewRequest'])
            self.assertIsNone(stopped['pendingEffect'])
            assert_fields(self, stopped['targetRecoveryResource']['process'], {
                'closed': True, 'exitObserved': True, 'closeObserved': True, 'recoveryRequired': False})
            self.assertEqual(stopped['targetRecoveryResource']['state'], 'unverified')
            prior = stopped['targetRecoveryResource']['startupFailure']
            self.assertIn('code', prior)
            self.assertTrue(prior['message'])
            self.assertEqual(prior['request']['method'], 'initialize')
            self.assertEqual(prior['request']['hostVersion'], 'fixed-native-fixture-next')
            self.assertNotEqual(prior['request']['connectionId'], old_state['connection']['connectionId'])
            persisted = next(p for p in self.state.rglob('status.json')
                             if read_fixture_json(p)['operationId'] == operation_id)
            assert_fields(self, read_fixture_json(persisted), {key: stopped[key] for key in (
                'phase', 'writer', 'busy', 'failure', 'reviewRequest', 'pendingEffect', 'targetRecoveryResource')})
            wire = self.execution_wire()
            self.assertEqual(wire[:len(intake_wire)], intake_wire)
            reader_wire = wire[len(intake_wire):]
            self.assertEqual([row['method'] for row in reader_wire], ['initialize'])
            self.assertEqual(reader_wire[0]['id'], prior['request']['requestId'])
            self.assertEqual(sum(row['method']=='turn/start' for row in wire), before_turns)
            self.assertFalse((self.work/'review.json').exists())
            return
        waiting = self.execution_until(fresh, operation_id, lambda x: x['reviewRequest'] is not None or
            x['phase'] in ('held', 'cancelled-held') and not x['busy'], timeout=phase_timeout)
        if reader_mode == 'queue-open':
            assert_fields(self, waiting, {'failure': 'target-reader-basis-changed', 'writer': original_writer,
                                          'targetRecoveryResource.state': 'closed'})
            self.assertIsNone(waiting['reviewRequest'])
            self.assertEqual(sum(row['method']=='turn/start' for row in self.execution_wire()), before_turns)
            return
        if reader_mode == 'drift-initial':
            assert_fields(self, waiting, {
                'failure': 'target-reader-identity-changed', 'writer': original_writer,
                'targetRecoveryResource.state': 'closed',
            })
            self.assertIsNone(waiting['reviewRequest'])
            self.assertEqual(sum(row['method']=='turn/start' for row in self.execution_wire()), before_turns)
            return
        if reader_mode == 'replaced':
            assert_fields(self, waiting, {'failure': 'target-terminal-evidence-mismatch', 'writer': original_writer,
                                          'reviewRequest': None, 'targetRecoveryResource.state': 'closed'})
            self.assertEqual(sum(row['method']=='turn/start' for row in self.execution_wire()), before_turns)
            self.assertFalse((self.work/'review.json').exists())
            return
        if reader_mode in ('empty', 'old-connection', 'prior-connection', 'bad-ref', 'missing', 'wrong', 'duplicate', 'extra', 'nonterminal'):
            self.assertIn(waiting['failure'], ('target-reader-identity-changed', 'target-activity-unresolved', 'target-terminal-evidence-mismatch'))
            assert_fields(self, waiting, {'writer': original_writer, 'targetRecoveryResource.state': 'closed'})
            return
        if mode == 'active-target':
            assert_fields(self, waiting, {
                'failure': 'target-activity-unresolved', 'writer': 'target',
                'targetRecoveryResource.state': 'closed',
            })
            return
        self.assertIsNotNone(waiting['reviewRequest'], waiting)
        self.assertEqual(waiting['reviewRequest']['stage'], 'external-known-stopped-target')
        if reader_mode:
            packet = self.execution_evidence(fresh, operation_id, waiting['reviewRequest']['observationSha256'], maxChars=16000)
            self.assertEqual(packet['nativeReader']['hostVersion'], 'fixed-native-fixture-next')
            self.assertEqual(packet['nativeReader']['originalHostVersion'], old_state['connection']['hostVersion'])
            self.assertTrue(packet['nativeReader']['versionChanged'])
            if reader_mode == 'new':
                facts = self.execution_evidence(fresh, operation_id, packet['nativeFactsEvidence']['evidenceId'], maxChars=16000)
                self.assertEqual(facts['turns'], original_turns)
        if reader_mode in ('queue-review', 'queue-close'):
            (self.root/'native-wire.jsonl.reader-reviewed').touch()
            refused = self.execution_review(fresh, operation_id, waiting['reviewRequest'], 'allow', 'fixed-reader-review')
            self.assert_mcp_failure(refused)
            stopped = fresh('inspect', operationId=operation_id)['structuredContent']
            graph = fresh('inspect', operationId=operation_id, applicationGraph=True)['structuredContent']
            stopped = dict(stopped, applicationGraph=graph['applicationGraph'])
            assert_fields(self, stopped, {'writer': original_writer, 'failure': 'target-reader-basis-changed',
                'targetRecoveryResource.state': 'closed',
                'applicationGraph.sources.recorder.observation.settled': False,
                'applicationGraph.sources.recorder.observation.scopeActiveTransferId': operation_id})
            self.assertIsNone(stopped['reviewRequest'])
            self.assertEqual(sum(row['method']=='turn/start' for row in self.execution_wire()), before_turns)
            # An idle reader in a new controller cannot invalidate a queue
            # notice that never entered the persisted turn history.
            reader_process.stdin.close()
            reader_process.wait(timeout=5)
            clean = self.start_execution_wire()[3]
            after = clean('inspect', operationId=operation_id)['structuredContent']
            prior_wire = self.execution_wire()
            replay = clean('reconcile-target', **args)
            self.assert_mcp_failure(replay)
            self.assertEqual(replay['structuredContent']['reason'], 'stopped-record-basis-changed')
            current_basis = after['targetReconciliationBasis']
            self.assertGreater(current_basis['recordRevision'], basis['recordRevision'])
            self.assertNotEqual(current_basis['recordSha256'], basis['recordSha256'])
            self.assertNotEqual(current_basis['leaseSha256'], basis['leaseSha256'])
            notice = self.execution_state(after)['receiverInterruption']
            self.assertEqual(notice['priorRecordSha256'], basis['recordSha256'])
            self.assertEqual(notice['closure']['receiverCheck'], 'changed')
            self.assertEqual(notice['connectionId'], waiting['targetRecoveryResource']['connectionId'])
            self.assertEqual(self.execution_state(after)['failure'], old_state['failure'])
            updated = dict(args, **current_basis)
            stale = clean('reconcile-target', **updated)
            self.assert_mcp_failure(stale)
            self.assertEqual(stale['structuredContent']['reason'], 'target-effects-unresolved')
            self.assertEqual(prior_wire, self.execution_wire())
            if reader_mode == 'queue-review':
                return
            # The facilitator now supplies a reviewed source for that event.
            # Keeping the original file protects the first review as evidence.
            new_effect = self.work/'new-effects.json'
            effects = dict(read_fixture_json(effect), recordSha256=current_basis['recordSha256'])
            write_fixture_json(new_effect, effects)
            updated.update(effectSourceRef=new_effect.name, deadlineMs=int(time.time()*1000)+30000)
            missing = clean('reconcile-target', **updated)
            self.assert_mcp_failure(missing)
            self.assertEqual(missing['structuredContent']['reason'], 'receiver-change-unresolved')
            self.assertEqual(prior_wire, self.execution_wire())
            effects['receiverChangeSourceRef'] = 'fixture: native owner confirms the pending edit was withdrawn'
            write_fixture_json(new_effect, effects)
            self.assert_mcp_success(clean('reconcile-target', **updated))
            review = self.wait_for_execution_review(clean, operation_id, stage='external-known-stopped-target')
            packet = self.execution_evidence(clean, operation_id, review['reviewRequest']['observationSha256'], maxChars=16000)
            self.assertEqual(packet['original']['record']['state']['receiverInterruption'], notice)
            self.assertEqual(packet['material']['effects'], effects)
            self.execution_accept(clean, operation_id, 'external-known-stopped-target')
            resolved = self.execution_at_phase(clean, operation_id, 'external-target-reconciled')
            state = self.execution_state(resolved)
            self.assertEqual(state['receiverInterruption'], notice)
            self.assertEqual(state['reconciliation']['receiverChangeSourceRef'], effects['receiverChangeSourceRef'])
            self.assertEqual(state['writer'], original_writer)
            self.assertFalse((self.work/'review.json').exists())
            self.assertEqual(sum(row['method']=='turn/start' for row in self.execution_wire()), before_turns)
            return
        if reader_mode == 'drift':
            review = waiting['reviewRequest']
            (self.root/'native-wire.jsonl.reader-reviewed').touch()
            rejected = self.execution_review(fresh, operation_id, review, 'allow', 'fixed-reader-review')
            self.assert_mcp_failure(rejected)
            stopped = fresh('inspect', operationId=operation_id)['structuredContent']
            assert_fields(self, stopped, {'writer': original_writer, 'targetRecoveryResource.state': 'closed'})
            self.assertIsNone(stopped['reviewRequest'])
            self.assertEqual(sum(row['method']=='turn/start' for row in self.execution_wire()), before_turns)
            return
        if mode == 'cancel':
            stopped = fresh('cancel', operationId=operation_id, reason='Stop administrative recovery')['structuredContent']
            assert_fields(self, stopped, {'writer': 'target', 'targetRecoveryResource.state': 'closed'})
            return
        if mode == 'settlement-unknown':
            import sqlite3
            from contextlib import closing
            database = next(self.state.rglob('carrier.sqlite'))
            with closing(sqlite3.connect(database)) as connection:
                connection.execute("CREATE TRIGGER fail_recovery_scope BEFORE UPDATE ON scopes BEGIN SELECT RAISE(ABORT,'fixture settlement uncertainty'); END")
            try:
                review = waiting['reviewRequest']
                failed = self.execution_review(fresh, operation_id, review, 'allow', 'fixed-independent-effect-review')
                self.assert_mcp_failure(failed)
            finally:
                with closing(sqlite3.connect(database)) as connection:
                    connection.execute('DROP TRIGGER fail_recovery_scope')
            held = fresh('inspect', operationId=operation_id)['structuredContent']
            assert_fields(self, held, {
                'writer': 'target', 'targetSettlementAttempt.state': 'outcome-unknown',
                'targetRecoveryResource.state': 'closed',
            })
            wire = (self.root/'native-wire.jsonl').read_bytes()
            retried = fresh('reconcile-target', **args)
            self.assertEqual(retried['structuredContent']['reason'], 'target-settlement-unknown')
            self.assertEqual((self.root/'native-wire.jsonl').read_bytes(), wire)
            return
        if capacity:
            packet = self.execution_evidence(fresh, operation_id, waiting['reviewRequest']['observationSha256'], maxChars=16000)
            evidence = packet['material']['effectSource']['evidence']
            source = self.execution_evidence(fresh, operation_id, evidence['evidenceId'], maxChars=16000)
            self.assertEqual(base64.b64decode(source['contentsBase64']), effect.read_bytes())
            self.assertEqual(source['sha256'], hashlib.sha256(effect.read_bytes()).hexdigest())
        if mode == 'source-intake-capacity-effect-source-drift':
            effect.write_bytes(effect.read_bytes()+b'\n')  # Same parsed value, different exact source bytes.
        if mode == 'effect-drift':
            (self.work/'review.json').write_text('another effect after review snapshot', encoding='utf-8')
        if mode in ('native-drift', 'source-intake-native-drift'):
            history = self.root/'native-wire.jsonl.turns.json'
            write_fixture_json(history, read_fixture_json(history)+[{'id': 'unowned-extra-turn', 'status': 'completed'}])
        if mode == 'lease-drift':
            state_page = fresh('read-evidence', operationId=operation_id,
                evidenceId=waiting['stateEvidence']['sha256'], maxChars=16000)['structuredContent']
            scope = json.loads(state_page['text'])['scopeRef']
            script = "const r=require(process.argv[1]).openCarrierRecorder({path:process.argv[2]});const x=r.read(process.argv[3],process.argv[4]);r.compareAndSet(process.argv[3],x.revision,x.state,x.lease);r.close();"
            mutation = subprocess.run([self.node, '-e', script, str(BRIDGE.with_name('carrier-recorder.cjs')),
                str(next(self.state.rglob('carrier.sqlite'))), operation_id, scope], capture_output=True, timeout=5)
            self.assertEqual(mutation.returncode, 0, mutation.stderr)
        if mode in ('effect-drift', 'lease-drift', 'native-drift', 'source-intake-native-drift',
                    'source-intake-capacity-effect-source-drift'):
            review = waiting['reviewRequest']
            rejected = self.execution_review(fresh, operation_id, review, 'allow', 'stale-independent-judgment')
            self.assert_mcp_failure(rejected)
            held = self.execution_at_phase(fresh, operation_id, 'held', 'cancelled-held', timeout=phase_timeout)
            assert_fields(self, held, {'writer': original_writer, 'targetRecoveryResource.state': 'closed'})
            return
        self.execution_accept(fresh, operation_id, 'external-known-stopped-target', timeout=phase_timeout)
        done = self.execution_at_phase(fresh, operation_id, 'external-target-reconciled', timeout=phase_timeout)
        self.assertEqual(done['writer'], 'target' if mode=='target-retained' else 'source')
        self.assertEqual(done['scopeBinding']['requestedScope'], contract['scopeRef'])
        if source_intake:
            self.assertFalse((self.work/'review.json').exists())
        else:
            self.assertEqual((self.work/'review.json').read_bytes(), old_bytes)
        if capacity:
            after = self.native_input_preview()
            self.assertEqual([row['path'] for row in after['checkpoint']['inputs']], protected_inputs)
            self.assertEqual(after['checkpoint']['outputs'], [{'path': 'review.json'}])
        self.assertEqual(sum(row['method']=='turn/start' for row in self.execution_wire()), before_turns)
        if same_controller:
            status = next(self.state.rglob(operation_id + '/status.json'))
            reconciled = status.read_bytes()
            send('notifications/cancelled', {'requestId': call.prepare_request_id}, notification=True)
        state = self.execution_evidence(fresh, operation_id, done['stateEvidence']['sha256'], maxChars=16000)
        if same_controller:
            self.assertEqual(status.read_bytes(), reconciled)
        if reader_mode:
            assert_fields(self, state, {
                'reconciliation.nativeReader': packet['nativeReader'],
                'reconciliation.nativeReadRequest.connectionId': packet['nativeReader']['connectionId'],
                'reconciliation.nativeReadRequest.hostVersion': packet['nativeReader']['hostVersion'],
            })
            self.assertNotEqual(state['reconciliation']['nativeReadRequest']['requestId'], packet['readRequest']['requestId'])
        assert_fields(self, state, {
            'failure': state['reconciliation']['originalFailure'], 'plan.deadlineMs': contract['deadlineMs'],
            'reconciliation.originalDeadlineMs': contract['deadlineMs'],
        })
        self.assertNotIn('release', state)
        self.assertEqual(state['reconciliation']['currentSource']['turnId'], 'target-recovery-turn')
        if mode == 'ack-loss':
            self.assertEqual(state['reconciliation']['originalPendingEffect']['requestRef']['method'], 'turn/start')
        contract.update(epoch=current['epoch'], expectedRevision=current['revision'], deadlineMs=int(time.time()*1000)+(60000 if capacity else 20000))
        contract['writeScope']['outputs'][0]['expectedSha256'] = hashlib.sha256(old_bytes).hexdigest() if old_bytes is not None else None
        again = fresh('prepare', **contract)
        if mode == 'target-retained':
            self.assertEqual(again['structuredContent']['reason'], 'WRITER_CONFLICT')
            return
        self.assert_mcp_success(again)
        fresh('cancel', operationId=again['structuredContent']['operationId'], reason='No business replay in fixture')
        if mode == 'reclaim':
            contract['deadlineMs'] = int(time.time()*1000)+60000
            for number in range(14):
                transient = fresh('prepare', **{**contract, 'scopeRef': 'denied-after-recovery-'+str(number)})['structuredContent']['operationId']
                request = self.wait_for_execution_review(fresh, transient, timeout=phase_timeout)['reviewRequest']
                self.execution_review(fresh, transient, request, 'deny', 'fixed-denial')
                self.execution_until(fresh, transient, lambda x: x['phase']=='held' and not x['busy'], timeout=phase_timeout)
            following = fresh('prepare', **contract)
            self.assert_mcp_success(following)
            self.assertEqual(fresh('inspect', operationId=operation_id)['structuredContent']['controllerState'], 'not-owned-current-process')
            fresh('cancel', operationId=following['structuredContent']['operationId'], reason='capacity check complete')

    def execution_snapshot_race(self, mode):
        contract = self.execution_contract()
        transcript = self.rollout_path()
        script = r"""
// execution-snapshot-race: real checkpoint reader, synthetic sources, no model.
const fs=require('node:fs'),path=require('node:path');
const x=JSON.parse(fs.readFileSync(0,'utf8'));
const modulePath=path.join(x.runtime,'native-task-execution.cjs');
const {createNativeTaskExecution}=require(modulePath),{operate,hook}=require(path.join(x.runtime,'task-checkpoint.cjs'));
const original={open:fs.openSync,close:fs.closeSync,read:fs.readSync,write:fs.writeFileSync,now:Date.now};
const fds=new Set(),observations=[];let reads=0,injections=0,armed=false,injected=false,nativeStarts=0,expired=false;
const secret='PRIVATE-SYNTHETIC-INPUT-MUST-NOT-LEAK';
const source={kind:'codex-mcp-request-metadata',threadId:x.meta.thread_id,sessionTreeId:x.meta.session_id,
 turnId:x.meta.turn_id,model:x.meta.model,hostVersion:x.meta.codex_version,callId:'fixture-race'};
const message=role=>({type:'response_item',payload:{type:'message',role,
 content:[{type:role==='assistant'?'output_text':'input_text',text:secret}]}});
function append(){if(!armed||injected)return;injected=true;injections++;
 const row=x.mode==='control'?{type:'event_msg',payload:{type:'turn_aborted',turn_id:source.turnId}}:
 message(['user','diagnostic-write-failure'].includes(x.mode)?'user':'assistant');
 fs.appendFileSync(x.transcript,JSON.stringify(row)+'\n');}
fs.openSync=(file,...args)=>{const transcript=path.resolve(String(file))===x.transcript;
 if(transcript&&x.mode==='assistant-before')append();
 const fd=original.open(file,...args);if(transcript)fds.add(fd);return fd;};
fs.closeSync=fd=>{if(fds.has(fd)&&x.mode==='assistant-after')append();fds.delete(fd);return original.close(fd);};
fs.readSync=(fd,...args)=>{const n=original.read(fd,...args);if(fds.has(fd)&&x.mode!=='assistant-after')append();return n;};
fs.writeFileSync=(file,data,...args)=>{
 if(x.mode==='diagnostic-write-failure'&&String(data).startsWith('{')){
  let value;try{value=JSON.parse(String(data));}catch(_){}
  if(value?.kind==='source-gate-failure')throw Object.assign(new Error('fixture diagnostic write denied'),{code:'EACCES'});
 }return original.write(file,data,...args);};
Date.now=()=>expired?x.contract.deadlineMs:original.now();
const readState=request=>{
 reads++;
 if(reads===2){
  if(x.mode==='pause')operate({op:'pause',session_id:source.sessionTreeId,cwd:x.cwd,
   epoch:x.contract.epoch,expectedRevision:x.contract.expectedRevision,reason:'Fixture pause'});
  if(x.mode==='epoch'){
   fs.appendFileSync(x.transcript,JSON.stringify({type:'response_item',payload:{type:'message',role:'user',
    content:[{type:'input_text',text:'Continue this work.'}]}})+'\n');
   hook({hook_event_name:'UserPromptSubmit',prompt:'Continue this work.',session_id:source.sessionTreeId,
    cwd:x.cwd,turn_id:source.turnId,model:source.model,transcript_path:x.transcript});
   const latest=operate(request);
   operate({op:'bind',session_id:source.sessionTreeId,cwd:x.cwd,epoch:latest.epoch,expectedRevision:latest.revision,
    result:'Review the authorized fixed candidate',inputs:['drain.json'],outputs:[{path:'review.json'}],
    nextAction:'Perform the bounded review',canContinue:true});
  }
  if(x.mode==='protected')fs.appendFileSync(path.join(x.cwd,'drain.json'),' ');
 }
 armed=reads===2&&!['pause','observe'].includes(x.mode)||x.mode==='continuous'&&reads===3;
 injected=false;const snapshot=operate(request);armed=false;
 if(x.mode==='deadline'&&reads===2)expired=true;
 observations.push({read:reads,reason:snapshot.nativeInputEvidence?.reason,mode:snapshot.mode,
  epochMatches:snapshot.epoch===x.contract.epoch,revision:snapshot.revision,
  inputReconciled:snapshot.nativeInputEvidence?.latestInputReconciled,
  inputsComplete:snapshot.nativeInputEvidence?.latestNativeInputsComplete,
  pending:snapshot.nativeInputEvidence?.pendingInputs?.length,
  protectedUnchanged:snapshot.inspection?.inputs?.every(row=>row.unchanged&&row.stable)});
 return snapshot;
};
const execution=createNativeTaskExecution({sourceOf:()=>source,readState,storageRoot:x.storage,
 nativeFactory:async()=>{nativeStarts++;throw Error('fixture must not create native target');}});
const params=(action,args={})=>({arguments:{action,cwd:x.cwd,...args}});
const call=(action,args={})=>execution.call(params(action,args));
const tick=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
 let output;
 try{
  const initial=await call('prepare',x.contract);
  if(initial.isError)throw Error(JSON.stringify(initial));
  const id=initial.value.operationId;
  // A bounded microtask/event-loop drain, not a race against a fixed sleep.
  let observed;
  for(let i=0;i<40;i++){await tick();observed=(await call('inspect',{operationId:id})).value;
   if(observed.failure||observed.reviewRequest)break;}
  if(x.mode==='observe'){
   if(!observed.reviewRequest)throw Error('fixture did not reach review');
   fs.appendFileSync(x.transcript,JSON.stringify(message('user'))+'\n');
   execution.observe(params('inspect',{operationId:id}));
   for(let i=0;i<40;i++){await tick();observed=(await call('inspect',{operationId:id})).value;
    if(observed.failure&&!observed.busy)break;}
  }
  const readEvidence=async locator=>locator?JSON.parse((await call('read-evidence',{
   operationId:id,evidenceId:locator.evidenceId})).value.text):null;
  const state=await readEvidence(observed.stateEvidence),diagnostic=await readEvidence(observed.sourceFailureEvidence);
  output={observed,state,diagnostic,observations,nativeStarts,injections};
 }finally{await execution.close();Date.now=original.now;}
 process.stdout.write(JSON.stringify(output));
})().catch(error=>{process.stderr.write(error.stack);process.exitCode=1;});
"""
        result = self.run_node_json(['-e', script], {
            'runtime': str(BRIDGE.parent), 'storage': str(self.state), 'cwd': str(self.work),
            'transcript': str(transcript), 'meta': self.turn_metadata,
            'contract': contract, 'mode': mode})
        value = self.json_output(result)
        assert_fields(self, value, {'nativeStarts': 0, 'state.turnStarts': 0})
        self.assertIsNone(value['state'].get('target'))
        self.assertIsNone(value['state']['pendingEffect'])
        self.assertIsNone(value['state']['revision'])
        return value
