"""App-originated assignments and execution across native turns."""
import json
from pathlib import Path
import unittest

from tests.product.test_native_state_mcp import (
    NativeStateMcpFixture, assert_fields, rollout_event, rollout_item, rollout_record,
    rollout_text_message, source_part, utc_stamp,
)


class AppDelegationTests(NativeStateMcpFixture, unittest.TestCase):
    def test_app_message_continuation_binds_and_observes_without_human_input_replacement(self):
        session, status, contract = self.app_message_contract()
        receipt, original = self.raw_receipt()
        self.append_app_message_edge('message-turn')
        self.params['arguments'].update(includeContext=True, includeNativeInputs=True)
        inspected = self.inspect()['value']
        evidence = inspected['checkpoint']['snapshot']['nativeInputEvidence']
        self.assertTrue(evidence['latestNativeInputsComplete'])
        self.assertEqual(evidence['pendingInputs'], [])
        self.assertEqual(len(evidence['records']), 1)  # A tool record is not a human input.
        context = inspected['context']
        self.assert_observed(context)
        assert_fields(self, context, {'conditions.turnId': 'message-turn', 'lastResponseTokens': 4500})
        self.assert_bound(status['epoch'], 1, **contract)
        current = self.stored_status(session)
        assert_fields(self, current, {
            'revision': 2, 'checkpoint.result': contract['result'], 'checkpoint.outputs': contract['outputs'],
        })
        self.assertTrue(all(item['unchanged'] for item in current['inspection']['inputs']))
        self.assertEqual(receipt.read_bytes(), original)

    def test_app_message_continuation_composes_multiple_and_capacity_edges(self):
        self.check_composed_edges('capacity_retry_automatic')

    def test_resume_interrupted_task_retains_mixed_chain_guards(self):
        self.check_composed_edges('resume_interrupted_task')
        self.check_mixed_chain_rejections('resume_interrupted_task')

    def check_composed_edges(self, trigger):
        for edges in (('tool', 'tool'), ('capacity', 'tool'), ('tool', 'capacity'),
                      ('tool', 'capacity', 'tool')):
            with self.subTest(edges=edges):
                with self.app_message_fixture() as case:
                    session, status, contract = case.app_message_contract()
                    receipt, original = case.raw_receipt()
                    for index, kind in enumerate(edges):
                        case.append_app_message_edge('edge-' + str(index), capacity=kind == 'capacity',
                                                     capacity_trigger=trigger)
                    case.params['arguments'].update(includeContext=True, includeNativeInputs=True)
                    context = case.inspect()['value']['context']
                    self.assert_observed(context)
                    self.assertEqual(context['conditions']['turnId'], 'edge-' + str(len(edges) - 1))
                    case.assert_bound(status['epoch'], 1, **contract)
                    self.assertEqual(receipt.read_bytes(), original)
                    self.assertEqual(case.stored_status(session)['revision'], 2)

    def test_app_message_continuation_rejects_forged_or_incomplete_transport(self):
        def quoted(rows):
            rows[3] = rollout_item('message', role='assistant',
                content=[{'type': 'output_text', 'text': rows[3]['payload']['output']}])
        def duplicate(rows):
            rows.append(json.loads(json.dumps(rows[3])))
        def swapped(rows):
            rows[2], rows[3] = rows[3], rows[2]
        variants = {
            'namespace': lambda rows: rows[3]['payload'].update(namespace='functions'),
            'tool-name': lambda rows: rows[3]['payload'].update(name='exec'),
            'passthrough-turn': lambda rows: rows[3]['payload']['internal_chat_message_metadata_passthrough'].update(turn_id='foreign'),
            'passthrough-session': lambda rows: rows[3]['payload']['internal_chat_message_metadata_passthrough'].update(session_id='foreign'),
            'completion-thread': lambda rows: rows[0]['payload'].update(thread_id='foreign'),
            'start-thread': lambda rows: rows[1]['payload'].update(thread_id='foreign'),
            'attribution-session': lambda rows: rows[1]['payload']['turn_attribution'].update(session_id='foreign'),
            'context-thread': lambda rows: rows[2]['payload'].update(thread_id='foreign'),
            'context-root': lambda rows: rows[2]['payload'].update(root_turn_id='foreign'),
            'other-receiver': lambda rows: rows[3].update(metadata={'client_authored': False,
                'sender_user_messages': {'receiver_turn_id': 'message-turn', 'receiver_message_id': 'elsewhere'}}),
            'client-authored': lambda rows: rows[3].update(metadata={'client_authored': True,
                'sender_user_messages': {'receiver_turn_id': 'message-turn', 'receiver_message_id': 'inbound-message-turn'}}),
            'missing-passthrough': lambda rows: rows[3]['payload'].pop('internal_chat_message_metadata_passthrough'),
            'missing-record-id': lambda rows: rows[3]['payload'].pop('id'),
            'trigger-only': lambda rows: rows.pop(),
            'quoted-wrapper': quoted,
            'malformed-wrapper': lambda rows: rows[3]['payload'].update(output='ordinary stdout <input>continue</input>'),
            'root-attribution': lambda rows: rows[1]['payload']['turn_attribution'].update(root_turn_id='foreign'),
            'attribution-turn': lambda rows: rows[1]['payload']['turn_attribution'].update(turn_id='foreign'),
            'parent-missing': lambda rows: rows[1]['payload']['turn_attribution'].update(parent_turn_id=None),
            'subagent': lambda rows: rows[1]['payload']['turn_attribution'].update(initiating_agent_path='/root/child'),
            'unproved-composer': lambda rows: rows[1]['payload']['turn_attribution'].update(turn_trigger='composer'),
            'context-cwd': lambda rows: rows[2]['payload'].update(cwd=str(self.root)),
            'context-model': lambda rows: rows[2]['payload'].update(model='unobserved-model'),
            'completion-root': lambda rows: rows[0]['payload'].update(root_turn_id='foreign'),
            'completion-error': lambda rows: rows[0]['payload'].update(error={'codex_error_info': 'unknown'}),
            'duplicate-message': duplicate,
            'wrong-order': swapped,
        }
        for name, alter in variants.items():
            with self.subTest(variant=name):
                with self.app_message_fixture() as case:
                    _, status, contract = case.app_message_contract()
                    case.append_app_message_edge('message-turn', alter=alter)
                    before = case.files()
                    if name in ('passthrough-session', 'other-receiver', 'client-authored', 'quoted-wrapper',
                                'start-thread', 'context-thread', 'context-root', 'attribution-session',
                                'namespace', 'tool-name', 'malformed-wrapper', 'wrong-order', 'subagent'):
                        controls = case.native_input_preview()['nativeInputEvidence'].get('controls', [])
                        self.assertFalse(any(c['type'] == 'app-delegation' for c in controls))
                    rejected = case.bind_checkpoint(status['epoch'], 1, **contract)
                    self.assert_mcp_error(rejected, 'native-call-turn-conflict')
                    self.assertEqual(case.files(), before)

    def test_app_message_continuation_does_not_weaken_capacity_failure_proof(self):
        _, status, contract = self.app_message_contract()
        self.append_app_message_edge('message-turn')
        self.append_app_message_edge('retry-turn', capacity=True,
            alter=lambda rows: rows[0]['payload'].update(error=None))
        with self.unchanged_files():
            rejected = self.bind_checkpoint(status['epoch'], 1, **contract)
            self.assert_mcp_error(rejected, 'native-call-turn-conflict')

    def test_app_message_continuation_preserves_pause_and_recovery_rejection(self):
        session, status, contract = self.app_message_contract()
        paused = self.pause_checkpoint(status['epoch'], 1, reason='Actual user pause retained by the fixture.')
        self.assert_mcp_success(paused)
        receipt, original = self.raw_receipt()
        self.append_app_message_edge('message-turn')
        self.assert_bound(status['epoch'], 2, **contract)
        current = self.stored_status(session)
        self.assertEqual(current['mode'], 'paused')
        self.assertEqual(current['checkpoint']['reason'], 'Actual user pause retained by the fixture.')
        self.assertEqual(receipt.read_bytes(), original)
        self.event('Interrupt', session=session)
        interrupted = self.stored_status(session)
        with self.unchanged_files():
            rejected = self.bind_checkpoint(interrupted['epoch'], 3, **contract)
            self.assert_mcp_failure(rejected)

    def test_app_message_mixed_chain_rejects_invalid_capacity_edges_and_unread_input(self):
        self.check_mixed_chain_rejections('capacity_retry_automatic')

    def check_mixed_chain_rejections(self, trigger):
        variants = {
            'error-code': lambda rows: rows[0]['payload']['error'].update(codex_error_info='unknown'),
            'error-message': lambda rows: rows[0]['payload']['error'].update(message='Model busy'),
            'root': lambda rows: (rows[1]['payload'].update(root_turn_id='foreign'),
                rows[1]['payload']['turn_attribution'].update(root_turn_id='foreign')),
            'parent': lambda rows: rows[1]['payload']['turn_attribution'].update(parent_turn_id='unexpected-parent'),
            'initiating-agent': lambda rows: rows[1]['payload']['turn_attribution'].update(initiating_agent_path='/root/child'),
            'attribution-turn': lambda rows: rows[1]['payload']['turn_attribution'].update(turn_id='foreign'),
            'trigger': lambda rows: rows[1]['payload']['turn_attribution'].update(turn_trigger='unknown_retry'),
            'time-order': lambda rows: rows[1].update(timestamp='2020-01-01T00:00:00+00:00'),
            'current-context': lambda rows: rows[2]['payload'].update(model='unobserved-model'),
            'human-input': lambda rows: rows.append(rollout_text_message('Actual unreviewed input')),
            'interruption': lambda rows: rows.append(rollout_event('task_interrupted')),
            'duplicate-turn': lambda rows: None,
        }
        for name, alter in variants.items():
            with self.subTest(variant=name):
                with self.app_message_fixture() as case:
                    _, status, contract = case.app_message_contract()
                    case.append_app_message_edge('message-turn')
                    case.append_app_message_edge('message-turn' if name == 'duplicate-turn' else 'retry-turn',
                        capacity=True, alter=alter, capacity_trigger=trigger)
                    if name == 'human-input':
                        case.params['arguments']['includeNativeInputs'] = True
                        pending = case.inspect()['value']['checkpoint']['snapshot']['nativeInputEvidence']
                        self.assertEqual(len(pending['pendingInputs']), 1)
                    before = case.files()
                    rejected = case.bind_checkpoint(status['epoch'], 1, **contract)
                    self.assert_mcp_error(rejected, 'native-call-turn-conflict')
                    if name not in ('current-context', 'human-input', 'interruption'):
                        self.assertEqual(rejected['value']['nativeInputDiagnostic']['readerReason'],
                            'native-tool-continuation-unproven')
                    self.assertEqual(case.files(), before)

    def test_app_message_continuation_keeps_the_existing_finite_chain_limit(self):
        for count in (64, 65):
            with self.subTest(count=count):
                with self.app_message_fixture() as case:
                    _, status, contract = case.app_message_contract()
                    for index in range(count):
                        case.append_app_message_edge('message-' + str(index))
                    before = case.files()
                    response = case.bind_checkpoint(status['epoch'], 1, **contract)
                    self.assertEqual(response['isError'], count == 65, response)
                    if count == 65:
                        self.assertEqual(response['value']['nativeInputDiagnostic']['readerReason'],
                            'native-tool-continuation-unproven')
                        self.assertEqual(case.files(), before)

    def test_app_message_ack_is_ordinary_output_and_cannot_supply_the_inbound_edge(self):
        def ack(payload, keep_envelope=False):
            payload['call_id'] = 'local-call-id'
            if not keep_envelope:
                payload['output'] = json.dumps({'threadId': 'other-thread'})
        for ack_only, keep_envelope in ((False, False), (True, False), (True, True)):
            with self.subTest(ack_only=ack_only, keep_envelope=keep_envelope):
                with self.app_message_fixture() as case:
                    _, status, contract = case.app_message_contract()
                    def alter(rows):
                        if ack_only:
                            ack(rows[3]['payload'], keep_envelope)
                        else:
                            ordinary = json.loads(json.dumps(rows[3])); ordinary['payload']['id'] = 'ordinary-ack'
                            ack(ordinary['payload']); rows.append(ordinary)
                    case.append_app_message_edge('message-turn', alter=alter)
                    before = case.files()
                    controls = case.native_input_preview()['nativeInputEvidence'].get('controls', [])
                    self.assertEqual([c['itemId'] for c in controls if c['type'] == 'app-delegation'],
                                     [] if ack_only else ['inbound-message-turn'])
                    result = case.bind_checkpoint(status['epoch'], 1, **contract)
                    self.assertEqual(result['isError'], ack_only, result)
                    if ack_only:
                        self.assertEqual(result['value']['reason'], 'native-call-turn-conflict')
                        self.assertEqual(case.files(), before)

    def test_end_of_input_pages_can_lead_to_a_later_control_without_claiming_one(self):
        self.native_context()
        receipt, original = self.raw_receipt()
        same_turn = self.read_input()['value']
        self.assertNotIn('controlCheck', same_turn)
        self.assertIsNone(same_turn['input']['next'])
        self.append_app_message_edge('retry', capacity=True)
        after_retry = self.read_input()['value']
        self.assertEqual(after_retry['input'], same_turn['input'])
        self.assertEqual(after_retry.get('controlCheck'), {
            'name': 'inspect_task_state',
            'arguments': {'cwd': str(self.work), 'includeNativeInputs': True},
        })
        def inspect_from(page):
            inspected = self.inspect({**self.params, **page['controlCheck']})
            self.assert_mcp_success(inspected)
            snapshot = inspected['value']['checkpoint']['snapshot']
            evidence = snapshot['nativeInputEvidence']
            return snapshot, evidence, [c for c in evidence.get('controls', []) if c['type'] == 'app-delegation']
        self.assertEqual(inspect_from(after_retry)[2], [])

        pause = '只核数字，暂停发送。'
        def add_pause(rows):
            item = rows[-1]['payload']
            item['output'] = item['output'].replace('Continue the existing authorized goal.', pause)
        self.append_app_message_edge('pause', alter=add_pause)
        partial = self.read_input(maxChars=1)['value']
        self.assertNotIn('controlCheck', partial)
        last = self.read_input(**partial['input']['next'])['value']
        self.assertIsNone(last['input']['next'])
        self.assertNotIn(pause, json.dumps(last, ensure_ascii=False))
        self.assertEqual(last['controlCheck'], after_retry['controlCheck'])
        snapshot, evidence, messages = inspect_from(last)
        self.assertEqual([m['turnId'] for m in messages], ['pause'])
        page = self.read_source_part(snapshot, evidence, messages[0], 0)['value']
        self.assertEqual(page['input']['text'], pause)
        self.assertFalse(page['input']['sourceReleaseAllowed'])
        self.assertNotIn('controlCheck', page)
        self.assertEqual(receipt.read_bytes(), original)

    def test_app_message_originals_stay_readable_without_a_file_checkpoint(self):
        self.native_context()
        receipt, original = self.raw_receipt()
        senders = ['aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee', 'bbbbbbbb-cccc-4ddd-8eee-ffffffffffff']
        bodies = ['只校对时间，向甲回报。先前通知送达未知，暂停发送，不要重发。', '🕕只改结束时间为 18:15，其他照旧。']
        for n, (sender, body) in enumerate(zip(senders, bodies)):
            def change(rows):
                rows[-1]['payload']['output'] = (
                    f'<codex_delegation><source_thread_id>{sender}</source_thread_id>'
                    f'<input>{body}</input></codex_delegation>')
            self.append_app_message_edge(f'change-{n}', alter=change)
            state = self.native_input_preview()
            evidence = state['nativeInputEvidence']
            self.assertEqual(len(evidence['records']), 1)
            self.assertEqual(evidence['pendingInputs'], [])
            messages = [c for c in evidence['controls'] if c['type'] == 'app-delegation']
            self.assertEqual([c['declaredSourceThreadId'] for c in messages], senders[:n+1])
            if not n:
                first = (state, evidence, messages[0])
        self.assert_mcp_error(self.read_source_part(*first, 0), 'native-input-evidence-changed')
        for n, message in enumerate(messages):
            self.assertEqual(message['turnId'], f'change-{n}')
            self.assertEqual(message['itemId'], f'inbound-change-{n}')
            self.assertNotIn(bodies[n], json.dumps(evidence, ensure_ascii=False))
            reply = self.read_source_part(state, evidence, message, 0)
            self.assertFalse(reply.get('isError'), reply)
            page = reply['value']['input']
            self.assertEqual(page['text'], bodies[n])
            self.assertEqual(page['part']['textChars'], len(bodies[n]))
            if n:
                first_page = self.read_input(expectedReceiptEpoch=state['epoch'], maxChars=12,
                    sourcePart=source_part(evidence, message, 0))['value']['input']
                last_page = self.read_input(**first_page['next'])['value']['input']
                self.assertEqual(first_page['text'], bodies[n][:12])
                self.assertEqual(last_page['text'], bodies[n][12:])
                self.assertIsNone(last_page['next'])
            self.assertEqual(page['record'], message)
            self.assertFalse(page['sourceReleaseAllowed'])
            self.assert_mcp_error(self.read_source_part(state, evidence, message, 1),
                                  'native-source-part-unsupported')
        self.assertEqual(receipt.read_bytes(), original)

    def test_app_message_records_fence_late_control_without_becoming_user_inputs(self):
        _, status, _ = self.app_message_contract()
        self.append_app_message_edge('message-turn')
        self.params['arguments']['includeNativeInputs'] = True
        snapshot = self.inspect()['value']['checkpoint']['snapshot']
        evidence = snapshot['nativeInputEvidence']
        self.assertTrue(evidence['latestNativeInputsComplete'])
        self.assertEqual(len(evidence['records']), 1)
        transcript = self.rollout_path()
        late = rollout_item('function_call_output',
            id='late-inbound', namespace='codex_app', name='send_message_to_thread',
            output='<codex_delegation><source_thread_id>aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee</source_thread_id>'
                      '<input>Changed scope must be reviewed.</input></codex_delegation>',
            internal_chat_message_metadata_passthrough={'turn_id': 'message-turn'})
        self.append_rollout(transcript, {'timestamp': utc_stamp(), **late})
        with self.unchanged_files():
            rejected = self.reconcile_input(status['epoch'], 1, evidence['cursor'])
            self.assert_mcp_error(rejected, 'native-input-evidence-changed')

    def test_app_tool_cold_start_does_not_manufacture_a_human_receipt(self):
        meta = self.turn_metadata
        session = '11111111-2222-4333-8444-555555555555'
        meta.update(thread_id=session, session_id=session, turn_id='cold-tool-turn')
        self.env['CODEX_HOME'] = str(self.root / 'codex-home')
        transcript = Path(self.env['CODEX_HOME']) / 'sessions/2026/09/20' / (
            'rollout-2026-09-20T00-00-00-' + session + '.jsonl')
        transcript.parent.mkdir(parents=True)
        rows = [
            rollout_record('session_meta', {'id': session, 'cwd': str(self.work),
                'source': 'vscode', 'cli_version': 'observed-version'}),
            rollout_event('task_started', turn_id='cold-tool-turn',
                root_turn_id='source-turn', turn_attribution={'turn_id': 'cold-tool-turn',
                    'root_turn_id': 'source-turn', 'parent_turn_id': 'source-turn',
                    'initiating_agent_path': None, 'turn_trigger': 'app_tool_create_thread'}),
            self.turn_context_record('cold-tool-turn', meta['model']),
            rollout_item('function_call_output', id='cold-tool-input',
                namespace='codex_app', name='create_thread',
                output='<codex_delegation><source_thread_id>aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee</source_thread_id>'
                          '<input>Authorized task data, without a human receipt.</input></codex_delegation>',
                internal_chat_message_metadata_passthrough={'turn_id': 'cold-tool-turn'}),
        ]
        stamp = utc_stamp()
        transcript.write_text(''.join(json.dumps({'timestamp': stamp, **row}) + '\n' for row in rows),
            encoding='utf-8')
        with self.unchanged_files():
            result = self.bind_output('unbound-tool-event', result='No invented human input',
                next_action='Keep cold-start receipt gap explicit')
            self.assert_mcp_error(result, 'native-user-input-receipt-missing')
