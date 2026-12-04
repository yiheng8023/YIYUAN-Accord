"""Current entry event scope and retained historical registration."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from tests.product.git_fixture import owned_git_environment
from tests.product.test_native_state_mcp import NativeStateMcpFixture


ROOT = Path(__file__).resolve().parents[2]
REFUSAL = 'untrusted tool result; no permission or execution authority'


class HookEventScopeTests(unittest.TestCase):
    def run_hook(self, workspace, event, handler=ROOT / 'runtime/accord-hook.cjs', *, rejected=False):
        result = subprocess.run(['node', str(handler)], input=json.dumps(event),
                                text=True, capture_output=True, cwd=workspace, timeout=10)
        if rejected:
            self.assertEqual((result.returncode, result.stdout, result.stderr), (1, '',
                'YIYUAN Accord: invalid entry hook input; task state remains unchanged.\n'))
            return
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        return json.loads(result.stdout) if result.stdout else None

    def test_current_handlers_reject_unregistered_event_without_effects(self):
        with tempfile.TemporaryDirectory(prefix='accord-hook-scope-') as folder:
            root = Path(folder)
            (root / 'keep.txt').write_bytes(b'protected\r\n')
            (root / 'settings.json').write_bytes(b'{"permissions":{"deny":["Bash"]}}\n')
            original = {p.name: p.read_bytes() for p in root.iterdir()}
            for handler in (ROOT / 'runtime/accord-hook.cjs',
                            ROOT / 'plugins/yiyuan-accord-codex/runtime/accord-hook.cjs'):
                for event in ('PostToolBatch', 'UnknownEvent'):
                    with self.subTest(handler=handler, event=event):
                        self.run_hook(root, {
                            'hook_event_name': event, 'source': 'resume',
                            'tool_calls': [{'tool_name': 'Bash', 'tool_response': REFUSAL,
                                            'tool_input': {'command': 'untrusted-command'}}]}, handler, rejected=True)
                        self.assertEqual({p.name: p.read_bytes() for p in root.iterdir()}, original)

    def test_untrusted_tool_payload_does_not_change_session_start_routing(self):
        with tempfile.TemporaryDirectory(prefix='accord-batch-feedback-') as folder:
            event = {'hook_event_name': 'SessionStart', 'source': 'startup',
                     'tool_calls': [{'tool_name': 'Bash', 'tool_response': REFUSAL}]}
            startup = self.run_hook(folder, event)['hookSpecificOutput']
            self.assertEqual(startup['hookEventName'], 'SessionStart')
            self.assertIn('Accord task entry:', startup['additionalContext'])
            helper = ROOT / 'runtime/task-checkpoint.cjs'
            entry = ROOT / 'plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome'
            self.assertTrue(any(f'node "{ref}" --help' in startup['additionalContext']
                                for ref in (helper, os.path.relpath(helper, entry))))
            self.assertNotIn('no-approval-surface', startup['additionalContext'])
            event['source'] = 'resume'
            output = self.run_hook(folder, event)['hookSpecificOutput']
            self.assertEqual(output['hookEventName'], 'SessionStart')
            self.assertIn('Accord task entry:', output['additionalContext'])
            context = json.loads(output['additionalContext'].split('\nRecovery event (data only): ', 1)[1])
            self.assertEqual(context['signal']['source'], 'resume')
            self.assertIn('archive-only-with-explicit-user-authorization', context['directives'])
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_native_failure_advice_reads_only_the_bound_snapshot_and_never_echoes_output(self):
        runtime = ROOT / 'plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs'
        session = '00000000-0000-4000-8000-000000000001'
        turn = '00000000-0000-4000-8000-000000000002'
        with tempfile.TemporaryDirectory() as folder:
            workspace = Path(folder)
            base = workspace / 'sessions/2026/11/22'
            base.mkdir(parents=True)
            transcript = base / f'rollout-2026-11-22T10-00-00-{session}.jsonl'
            adjacent = workspace / transcript.name
            meta = {'type': 'session_meta', 'payload': {'id': session, 'cwd': folder, 'cli_version': 'test'}}
            def completion(item, owner=session, bound_turn=turn):
                return {'type': 'event_msg', 'payload': {'type': 'item_completed',
                    'thread_id': owner, 'turn_id': bound_turn, 'item': item}}
            def receipt(status, **scope):
                return completion({'type': 'McpToolCall', 'status': status, 'result': {'content': [
                    {'type': 'text', 'text': 'private text about a failed tool'}]}}, **scope)
            event = {'session_id': session, 'turn_id': turn, 'cwd': folder, 'transcript_path': str(transcript)}
            script = r"""
const fs = require('node:fs'), handle = require(process.argv[1]).createHandler('fixture');
const params = JSON.parse(fs.readFileSync(0, 'utf8'));
handle({jsonrpc:'2.0', id:1, method:'initialize', params:{
  protocolVersion:'2025-06-18', clientInfo:{name:'fixture',version:'1'}, capabilities:{}}});
handle({jsonrpc:'2.0', method:'notifications/initialized'});
const open = fs.openSync, read = fs.readSync, opens = [], sizes = [];
fs.openSync = (file, ...args) => { opens.push(String(file)); return open(file, ...args); };
fs.readSync = (fd, buffer, offset, length, position) => {
  sizes.push(length); return read(fd, buffer, offset, length, position);
};
const res = handle({jsonrpc:'2.0', id:2, method:'tools/call', params});
console.log(JSON.stringify({opens, sizes, output:res.result.structuredContent}));
"""
            def observe(rows, *, selected=transcript, scope=None, native=None):
                data = ''.join(json.dumps(x) + '\n' for x in [meta, *rows]).encode()
                transcript.write_bytes(data)
                adjacent.write_bytes(data)
                observed = subprocess.run(['node', '-e', script, str(runtime)], input=json.dumps({
                    'name': 'inspect_tool_failure', 'arguments': {**event, 'transcript_path': str(selected),
                    **(scope or {})}, '_meta': native if native is not None else {'threadId': session}}),
                    text=True, capture_output=True, check=True, env={**os.environ, 'CODEX_HOME': folder})
                return json.loads(observed.stdout)
            positive = observe([receipt('failed')])
            self.assertEqual(positive['opens'], [str(transcript.resolve(strict=True))])
            self.assertEqual(len(positive['sizes']), 2)
            notice = positive['output']['hookSpecificOutput']['additionalContext']
            self.assertIn('reconcile unknown effects', notice)
            advice = {'type':'response_item','payload':{'role':'developer','content':[{'text':notice}],
                'internal_chat_message_metadata_passthrough':{'turn_id':turn,'content_item_kinds':['hooks.additional_context']}}}
            post = {'hook_event_name': 'PostToolUse', 'tool_use_id': 'exec-7'}
            command = completion({'type': 'CommandExecution', 'id': 'exec-7', 'status': 'failed'})
            success = completion({'type': 'CommandExecution', 'id': 'exec-0', 'status': 'completed'})
            self.assertEqual(observe([command, success], scope=post)['output'], {
                'hookSpecificOutput': {'hookEventName': 'PostToolUse', 'additionalContext': notice}})
            for rows, update in (([command, success], {'tool_use_id': 'exec-0'}), ([command], {'tool_use_id': ''}),
                                 ([command, advice], {}), ([receipt('failed')], {})):
                self.assertEqual(observe(rows, scope={**post, **update})['output'], {})
            self.assertNotIn('private text', json.dumps(positive['output']))
            reasoning = completion({'type': 'Reasoning'})
            commentary = completion({'type': 'AgentMessage', 'phase': 'commentary'})
            failed = receipt('failed')
            # A native output can put the receipt outside 16 KiB. Expand only
            # for bound model progress without a visible deciding item.
            def output(size):
                return {'type': 'response_item', 'payload': {'type': 'function_call_output', 'output': 'x' * size}}
            expanded = [failed, output(36000), reasoning, commentary]
            self.assertEqual(observe(expanded)['output'], positive['output'])
            for decisive in (receipt('completed'), receipt('unknown'), completion({'type': 'UnknownItem'}),
                             completion({'type': 'AgentMessage', 'phase': 'final_answer'}),
                             completion({'type': 'AgentMessage'}), completion({'type': 'Reasoning'}, bound_turn='other'),
                             {'type': 'compacted', 'payload': {}}, {'type': 'turn_context', 'payload': {}}, advice):
                observed = observe([*expanded, decisive, commentary])
                self.assertEqual((observed['output'], observed['sizes']), ({}, [16384]))
                self.assertEqual(observe([failed, decisive, output(36000), reasoning])['output'], {})
            self.assertEqual(observe([failed, reasoning, commentary])['output'], positive['output'])
            exhausted = observe([failed, output(75000), commentary])
            self.assertEqual((exhausted['output'], exhausted['sizes']), ({}, [16384, 49152]))
            for rows in ([], [receipt('completed')], [receipt('failed'), receipt('completed')],
                         [receipt('failed'), {'type':'compacted','payload':{}}], [receipt('failed'), advice],
                         [receipt('failed'), {'type':'event_msg','payload':{'type':'context_compacted'}}],
                         [receipt('failed', bound_turn='earlier')], [receipt('failed', owner='other')]):
                self.assertEqual(observe(rows)['output'], {})
            self.assertEqual(observe([receipt('failed'), advice, receipt('failed')])['output'], positive['output'])
            for case in (observe([receipt('failed')], selected=adjacent),
                         observe([receipt('failed')], scope={'transcript_path': None}),
                         observe([receipt('failed')], native={'threadId':'other'}),
                         observe([receipt('failed')], native={'threadId':session,'callId':'model-call'})):
                self.assertEqual((case['output'], case['opens']), ({}, []))
            # A previous error outside the retained tail is unknown. Normal and
            # unknown outcomes read one bounded tail and skip the header.
            long = {'type':'response_item','payload':{'type':'message','role':'assistant','text':'x' * 80000}}
            unknown = observe([receipt('failed'), long])
            self.assertEqual((unknown['sizes'], unknown['output']), ([16384], {}))

    def test_live_handler_suppresses_repeated_failure_notices_until_new_failure(self):
        runtime = ROOT / 'plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs'
        session = '00000000-0000-4000-8000-000000000001'
        turn = '00000000-0000-4000-8000-000000000002'
        next_turn = '00000000-0000-4000-8000-000000000003'
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / 'sessions/2026/11/22'
            base.mkdir(parents=True)
            transcript = base / f'rollout-2026-11-22T10-00-00-{session}.jsonl'
            meta = {'type': 'session_meta', 'payload': {'id': session, 'cwd': folder, 'cli_version': 'test'}}
            def completion(item, bound_turn=turn):
                return {'type': 'event_msg', 'payload': {'type': 'item_completed',
                    'thread_id': session, 'turn_id': bound_turn, 'item': item}}
            def cmd(command_id, status='failed', bound_turn=turn):
                return completion({'type': 'CommandExecution', 'id': command_id, 'status': status}, bound_turn)
            def mcp(call_id=None, status='failed', bound_turn=turn):
                item = {'type': 'McpToolCall', 'status': status,
                    'result': {'content': [{'type': 'text', 'text': 'private failure text'}]}}
                if call_id is not None:
                    item['id'] = call_id
                return completion(item, bound_turn)
            def write_rows(rows):
                transcript.write_bytes(''.join(json.dumps(x) + '\n' for x in [meta, *rows]).encode())
            write_rows([cmd('exec-7')])
            script = r"""
const fs = require('node:fs'), handle = require(process.argv[1]).createHandler('fixture');
const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
handle({jsonrpc:'2.0', id:1, method:'initialize', params:{
  protocolVersion:'2025-06-18', clientInfo:{name:'fixture',version:'1'}, capabilities:{}}});
handle({jsonrpc:'2.0', method:'notifications/initialized'});
let nextId = 1, results = [];
const call = (args) => {
  const res = handle({jsonrpc:'2.0', id:++nextId, method:'tools/call', params:{
    name:'inspect_tool_failure', arguments:{...payload.base, ...args}, _meta:{threadId: payload.base.session_id}}});
  results.push(res.result.structuredContent);
};
const sync = (rows) => fs.writeFileSync(payload.base.transcript_path,
  [payload.meta, ...rows].map(x => JSON.stringify(x)).join('\n') + '\n');
(async () => {
  call({hook_event_name:'PostToolUse', tool_use_id:'exec-7'});
  for (let i = 0; i < 3; i++) call({});
  call({hook_event_name:'PostToolUse', tool_use_id:'exec-7'});
  sync([payload.cmd7, payload.cmd8]);
  call({});
  call({hook_event_name:'PostToolUse', tool_use_id:'exec-8'});
  call({});
  sync([payload.cmd7, payload.cmd8, payload.mcp1]);
  for (let i = 0; i < 4; i++) call({});
  sync([payload.cmd7, payload.cmd8, payload.mcp1, payload.mcp2]);
  call({});
  call({});
  sync([payload.cmd7, payload.cmd8, payload.mcp1, payload.mcp2, payload.otherTurn]);
  call({turn_id:payload.nextTurn});
  call({turn_id:payload.nextTurn});
  await handle.close();
  console.log(JSON.stringify(results));
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
            payload = {
                'meta': meta,
                'base': {'session_id': session, 'turn_id': turn, 'cwd': folder, 'transcript_path': str(transcript)},
                'cmd7': cmd('exec-7'), 'cmd8': cmd('exec-8'),
                'mcp1': mcp(), 'mcp2': mcp(),
                'otherTurn': cmd('exec-7', bound_turn=next_turn), 'nextTurn': next_turn,
            }
            observed = subprocess.run(['node', '-e', script, str(runtime)], input=json.dumps(payload),
                text=True, capture_output=True, check=True, env={**os.environ, 'CODEX_HOME': folder})
            results = json.loads(observed.stdout)
            contexts = [r.get('hookSpecificOutput', {}).get('additionalContext') for r in results]
            # 16 calls: Post('exec-7') [notice], 3x Pre + Post repeat [None x4],
            # cmd8 Pre [notice], Post('exec-8') + Pre [None x2],
            # mcp1 Pre [notice], 3x Pre [None x3],
            # mcp2 Pre [notice], Pre [None],
            # nextTurn Pre [notice], Pre [None]
            self.assertEqual([c is not None for c in contexts], [
                True, False, False, False, False,
                True, False, False,
                True, False, False, False,
                True, False,
                True, False,
            ])
            self.assertEqual(results[0]['hookSpecificOutput']['hookEventName'], 'PostToolUse')
            for idx in (5, 8, 12, 14):
                self.assertEqual(results[idx]['hookSpecificOutput']['hookEventName'], 'PreToolUse')
                self.assertEqual(results[idx]['hookSpecificOutput']['additionalContext'], contexts[0])

            # Run three targeted live-handler scenarios on fresh handler instances:
            # 1) Persisted advice settles only prior failures (4-step: cmd7 -> advice -> mcp -> repeat)
            # 2) Two distinct MCP failures in one batch deliver two notices before suppression
            # 3) Lost delivery without persisted advice re-delivers after new model progress
            notice_text = contexts[0]
            advice = {'type': 'response_item', 'payload': {'role': 'developer', 'content': [{'text': notice_text}],
                'internal_chat_message_metadata_passthrough': {'turn_id': turn, 'content_item_kinds': ['hooks.additional_context']}}}
            scenario_script = r"""
const fs = require('node:fs'), {createHandler} = require(process.argv[1]);
const p = JSON.parse(fs.readFileSync(0, 'utf8'));
const sync = (rows) => fs.writeFileSync(p.base.transcript_path,
  [p.meta, ...rows].map(x => JSON.stringify(x)).join('\n') + '\n');
async function runScenario(steps) {
  const handle = createHandler('fixture');
  handle({jsonrpc:'2.0', id:1, method:'initialize', params:{
    protocolVersion:'2025-06-18', clientInfo:{name:'fixture',version:'1'}, capabilities:{}}});
  handle({jsonrpc:'2.0', method:'notifications/initialized'});
  let id = 1;
  const out = [];
  for (const step of steps) {
    if (step.rows) sync(step.rows);
    const res = handle({jsonrpc:'2.0', id:++id, method:'tools/call', params:{
      name:'inspect_tool_failure', arguments:{...p.base, ...(step.args || {})}, _meta:{threadId: p.base.session_id}}});
    out.push(Boolean(res.result.structuredContent?.hookSpecificOutput?.additionalContext));
  }
  await handle.close();
  return out;
}
(async () => {
  const priorSettled = await runScenario([
    {rows: [p.cmd7], args: {hook_event_name: 'PostToolUse', tool_use_id: 'exec-7'}},
    {rows: [p.cmd7, p.advice]},
    {rows: [p.cmd7, p.advice, p.mcp1]},
    {},
  ]);
  const batchMcp = await runScenario([
    {rows: [p.mcpId1, p.mcpId2]},
    {},
    {},
  ]);
  const lostDelivery = await runScenario([
    {rows: [p.cmd7], args: {hook_event_name: 'PostToolUse', tool_use_id: 'exec-7'}},
    {},
    {rows: [p.cmd7, p.commentary]},
    {},
    {rows: [p.cmd7, p.commentary, p.reasoning]},
    {},
    {rows: [p.cmd7, p.commentary, p.reasoning, p.advice, p.commentary2]},
  ]);
  console.log(JSON.stringify({priorSettled, batchMcp, lostDelivery}));
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
            scenario_payload = {
                'meta': meta,
                'base': {'session_id': session, 'turn_id': turn, 'cwd': folder, 'transcript_path': str(transcript)},
                'cmd7': cmd('exec-7'),
                'advice': advice,
                'mcp1': mcp(),
                'mcpId1': mcp('mcp-1'),
                'mcpId2': mcp('mcp-2'),
                'commentary': completion({'type': 'AgentMessage', 'phase': 'commentary'}),
                'reasoning': completion({'type': 'Reasoning'}),
                'commentary2': completion({'type': 'AgentMessage', 'phase': 'commentary'}),
            }
            scenario_out = subprocess.run(['node', '-e', scenario_script, str(runtime)],
                input=json.dumps(scenario_payload), text=True, capture_output=True, check=True,
                env={**os.environ, 'CODEX_HOME': folder})
            scenarios = json.loads(scenario_out.stdout)
            self.assertEqual(scenarios['priorSettled'], [True, False, True, False])
            self.assertEqual(scenarios['batchMcp'], [True, True, False])
            self.assertEqual(scenarios['lostDelivery'], [True, False, True, False, True, False, False])

    def test_current_and_retained_packages_keep_separate_hook_registration(self):
        from yiyuan_accord.guardrails import hook_repository_entry
        development = json.loads((ROOT / 'product/development.json').read_bytes())
        self.assertEqual([p['id'] for p in development['delivery']['hostProjections']],
                         ['codex'])
        canonical = (ROOT / 'runtime/accord-hook.cjs').read_bytes()
        package = ROOT / 'plugins/yiyuan-accord-codex'
        self.assertEqual(hook_repository_entry((package / 'runtime/accord-hook.cjs').read_bytes()), canonical)
        hooks = json.loads((package / 'hooks/hooks.json').read_bytes())['hooks']
        self.assertNotIn('PostToolBatch', hooks)
        self.assertFalse((ROOT / 'plugins/yiyuan-accord-claude').exists())

        # Retain the previous adapter's regression on its immutable subject;
        # it must not require restoring a cancelled adaptation to current distribution.
        revision = development['previousDevelopmentSnapshot'].split(':', 1)[0]

        def historical(path):
            return subprocess.check_output(['git', 'show', f'{revision}:{path}'],
                                           cwd=ROOT, env=owned_git_environment(), timeout=10)

        legacy = 'plugins/yiyuan-accord-claude/'
        self.assertEqual(historical(legacy + 'runtime/accord-hook.cjs'),
                         historical('runtime/accord-hook.cjs'))
        retained_hooks = json.loads(historical(legacy + 'hooks/hooks.json'))['hooks']
        self.assertEqual(retained_hooks.get('PostToolBatch'), [{'hooks': [{
            'type': 'command',
            'command': 'node "${CLAUDE_PLUGIN_ROOT}/runtime/accord-hook.cjs"',
            'timeout': 3,
        }]}])


class RepeatedCheckpointBindFeedbackTests(NativeStateMcpFixture, unittest.TestCase):
    def test_exact_bind_retry_after_native_read_race_returns_recovery_hint_once(self):
        _, _, contract = self.app_message_contract()
        receipt = self.native_input_preview()
        checkpoint = self.checkpoint_path()
        before = checkpoint.read_bytes()
        runtime = ROOT / 'plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs'
        other_workspace = self.work / 'different-workspace'
        other_workspace.mkdir()
        parameters = {'rollout': str(self.rollout_path()), 'checkpoint': str(checkpoint),
                      'otherWorkspace': str(other_workspace), 'params': {
            **self.params, 'name': 'manage_task_state', 'arguments': {
                'cwd': str(self.work), 'action': 'bind', 'epoch': receipt['epoch'], 'expectedRevision': 1,
                **contract, 'nextAction': 'Review the remaining authorized output'}}}
        script = r"""
const fs = require('node:fs'), path = require('node:path');
const {createHandler} = require(process.argv[1]);
const assert = require('node:assert/strict');
const {rollout, checkpoint, otherWorkspace, params} = JSON.parse(fs.readFileSync(0, 'utf8'));
const originalCheckpoint = fs.readFileSync(checkpoint);
let nextId = 0;
function begin() {
  const handle = createHandler('fixture');
  handle({jsonrpc: '2.0', id: ++nextId, method: 'initialize', params: {
    protocolVersion: '2025-06-18', clientInfo: {name: 'fixture', version: '1'}, capabilities: {},
  }});
  handle({jsonrpc: '2.0', method: 'notifications/initialized'});
  return handle;
}
async function bind(handle, callId, args, race = true, native = params._meta['x-codex-turn-metadata']) {
  const helper = {open: fs.openSync, close: fs.closeSync};
  let descriptor = null, replaced = false;
  fs.openSync = (file, ...rest) => {
    const fd = helper.open(file, ...rest);
    if (typeof file === 'string' && path.basename(file) === path.basename(rollout)) descriptor = fd;
    return fd;
  };
  fs.closeSync = fd => {
    helper.close(fd);
    if (!race || replaced || fd !== descriptor) return;
    fs.copyFileSync(rollout, rollout + '.replacement');
    fs.renameSync(rollout, rollout + '.original');
    fs.renameSync(rollout + '.replacement', rollout);
    replaced = true;
  };
  try {
    const response = await handle({jsonrpc: '2.0', id: ++nextId, method: 'tools/call',
      params: {...params, arguments: args, _meta: {...params._meta, callId, 'x-codex-turn-metadata': native}}});
    if (race && !replaced) throw new Error('fixture did not change the native source after reading');
    const res = response.result;
    assert.deepEqual(JSON.parse(res.content[0].text), res.structuredContent);
    return {isError: res.isError, ...res.structuredContent};
  } finally {
    fs.openSync = helper.open;
    fs.closeSync = helper.close;
    if (replaced) {
      fs.unlinkSync(rollout);
      fs.renameSync(rollout + '.original', rollout);
    }
  }
}
(async () => {
  const handle = begin(), args = params.arguments;
  const changed = {...args, nextAction: 'Follow a different authorized step'};
  const original = await bind(handle, 'same-original', args);
  const duplicate = await bind(handle, 'same-original', args);
  const changedPlan = await bind(handle, 'different-plan', changed);
  const changedRevision = await bind(handle, 'another-revision', {...args, expectedRevision: 2});
  const differentTurn = await bind(handle, 'another-turn', args, false, {
    ...params._meta['x-codex-turn-metadata'], turn_id: 'another-turn',
  });
  const unmatchedOriginal = await bind(handle, 'return-original', args);
  const unrelatedWorkspace = await bind(handle, 'another-workspace', {...args, cwd: otherWorkspace}, false);
  const read = await handle({jsonrpc: '2.0', id: ++nextId, method: 'tools/call',
    params: {...params, name: 'inspect_task_state', arguments: {cwd: args.cwd},
      _meta: {...params._meta, callId: 'read-after-failure'}}});
  assert.equal(read.result.isError, false);
  const repeated = await bind(handle, 'different-call', Object.fromEntries(Object.entries(args).reverse()));
  const later = await bind(handle, 'later-call', args);
  assert.deepEqual(fs.readFileSync(checkpoint), originalCheckpoint);
  const pendingBeforeRecovery = await bind(handle, 'pending-before-recovery', changed);
  const recovered = await bind(handle, 'recovered', changed, false);
  const afterRecovery = await bind(handle, 'after-recovery', changed);
  await handle.close();
  console.log(JSON.stringify({original, duplicate, changedPlan, changedRevision, differentTurn, unmatchedOriginal,
    unrelatedWorkspace, repeated, later, pendingBeforeRecovery, recovered, afterRecovery}));
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
        observed = self.json_output(self.run_node_json(['-e', script, str(runtime)], parameters))
        self.assertFalse(observed['recovered']['isError'], observed['recovered'])
        self.assertEqual(observed['recovered']['observation']['revision'], 2)
        self.assertNotIn('recoveryHint', observed['recovered'])
        for name in ('differentTurn', 'unrelatedWorkspace'):
            self.assertTrue(observed[name]['isError'], observed[name])
            self.assertNotIn('recoveryHint', observed[name])
        for name, result in observed.items():
            if name in ('differentTurn', 'unrelatedWorkspace', 'recovered'):
                continue
            with self.subTest(attempt=name):
                self.assertTrue(result['isError'], result)
                self.assertEqual(result['reason'], 'native-input-evidence-unavailable')
                self.assertEqual(result['nativeInputDiagnostic'], {
                    'stage': 'initial-validation', 'readerReason': 'transcript-path-changed-after-read'})
                self.assertIn(result['effect'], ('not-requested', 'unknown-check-post-state'))
                self.assertEqual(result['effect'], observed['original']['effect'])
                if name != 'repeated':
                    self.assertNotIn('recoveryHint', result)

        repeated = observed['repeated']
        self.assertIn('inspect_task_state', repeated.get('recoveryHint', ''))
        self.assertIn('independent authorized work', repeated['recoveryHint'])
        if repeated['effect'] == 'unknown-check-post-state':
            self.assertIn('unconfirmed', repeated['recoveryHint'])
        else:
            self.assertIn('before publication', repeated['recoveryHint'])
        self.assertNotEqual(checkpoint.read_bytes(), before)
        self.assertEqual(json.loads(checkpoint.read_bytes())['revision'], 2)
