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

    def test_bound_window_pressure_prompts_once_and_rearms_after_recovery(self):
        runtime = ROOT / 'plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs'
        session, turn = '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002'
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / 'sessions/2026/11/22'
            base.mkdir(parents=True)
            path = base / f'rollout-2026-11-22T10-00-00-{session}.jsonl'
            event = dict(session_id=session, turn_id=turn, cwd=folder, transcript_path=str(path))
            script = r"""
const fs = require('node:fs'), {createHandler} = require(process.argv[1]);
const base=JSON.parse(fs.readFileSync(0, 'utf8')), path=base.transcript_path;
const thread_id=base.session_id, turn_id=base.turn_id;
const meta={type:'session_meta',payload:{id:thread_id,cwd:base.cwd,cli_version:'test'}};
const now=Date.now(), time=new Date(now-5000).toISOString();
const record=(type, payload)=>({type,payload,timestamp:time});
const counts=n=>({input_tokens:n-1,cached_input_tokens:0,cache_write_input_tokens:0,
    output_tokens:1,reasoning_output_tokens:0,total_tokens:n});
let id=0;
function pair(last=2000,prior) {
  const usage=counts(last), before=prior?.[0].payload.thread_token_usage;
  const total=before?Object.fromEntries(Object.keys(usage).map(k=>[k,before[k]+usage[k]])):counts(10000);
  return [
    record('token_usage_record',{thread_id,session_id:thread_id,turn_id,root_turn_id:turn_id,
      response_id:'response-'+(++id),model:'test-model',usage,turn_token_usage:total,thread_token_usage:total}),
    record('event_msg',{type:'item_completed',thread_id,turn_id,
      item:{type:'CommandExecution',id:'test',status:'completed'}}),
    record('response_item',{type:'custom_tool_call_output',call_id:'test',output:'private example',
      internal_chat_message_metadata_passthrough:{turn_id}}),
    record('event_msg',{type:'token_count',info:{model_context_window:3000,last_token_usage:{...usage},
      total_token_usage:{...total}},rate_limits:{}})];
}
const hard=()=>record('event_msg',{type:'item_completed',thread_id,turn_id,
    item:{type:'CommandExecution',id:'cmd1',status:'failed'}});
const clock=()=>({...record('response_item',{type:'message',role:'developer',id:'clock',
  content:[{type:'input_text',text:'<current_time_reminder>It is '+time.slice(0,19).replace('T',' ')+' UTC.</current_time_reminder>'}],
  internal_chat_message_metadata_passthrough:{turn_id,create_time:1,
    content_item_kinds:['current_time.reminder'],content_item_metadata:[{provenance:{type:'tool',namespace:'clock'}}]}}),
  metadata:{client_authored:false,history_sequence:2,sampled_through_sequence:1}});
const read=fs.readSync;
let sizes=[];
fs.readSync=(fd,b,o,n,pos)=>{sizes.push(n);return read(fd,b,o,n,pos)};
function begin(){
 const h=createHandler('fixture');
 h({jsonrpc:'2.0', id:1, method:'initialize', params:{
     protocolVersion:'2025-06-18',clientInfo:{name:'fixture',version:'1'},capabilities:{}}});
 h({jsonrpc:'2.0',method:'notifications/initialized'});
 const rows=[meta, record('response_item',{type:'message',role:'assistant',content:'x'.repeat(140000)})];
 return (more,overrides={},source={threadId:thread_id})=>{
  rows.push(...more); sizes=[];
  fs.writeFileSync(path,rows.map((r,i)=>JSON.stringify({...r,ordinal:i})).join('\n')+'\n');
  const response=h({jsonrpc:'2.0',id:++id,method:'tools/call',params:{name:'inspect_tool_failure',
     arguments:{...base,hook_event_name:'PreToolUse',...overrides},_meta:source}});
  return response.result.structuredContent?.hookSpecificOutput?.additionalContext ?? null;
 };
}
const firstHigh=pair(), repeatedHigh=pair(2200,firstHigh), recovered=pair(1500,repeatedHigh);
const check=begin(), p=check(firstHigh), firstSizes=sizes, repeat=check(repeatedHigh), repeatSizes=sizes;
const reset=check(recovered), next=check(pair(2001,recovered)), notices=begin();
const failed=notices([...pair(),hard()]), after=notices([]);
function recoveryWithFailure(used,conflict=false) {
  const call=begin(), high=pair(), low=pair(used,high);
  if(conflict) low.at(-1).payload.info.model='other';
  const failedCall=record('event_msg',{type:'item_completed',thread_id,turn_id,
    item:{type:'McpToolCall',id:'mcp-error',status:'failed'}});
  return [call(high),call([...low,failedCall]),call(pair(2200,low)),call([])];
}
const recovery=[recoveryWithFailure(1500),recoveryWithFailure(1501),recoveryWithFailure(1500,true)];
const negatives={};
for(const [label,change] of Object.entries({
 stale:r=>r[0].timestamp=new Date(now-600000).toISOString(),
 future:r=>r.at(-1).timestamp=new Date(now+60000).toISOString(),
 root:r=>r[0].payload.root_turn_id='other', session:r=>r[0].payload.session_id='other',
 turn:r=>r[1].payload.turn_id='other',owner:r=>r[2].payload.internal_chat_message_metadata_passthrough.thread_id='other',
 noUsage:r=>r.shift(),noWindow:r=>r.pop(), mismatch:r=>r.at(-1).payload.info.last_token_usage.output_tokens++,
 over:r=>r.at(-1).payload.info.model_context_window=500,invalid:r=>r.at(-1).payload.info=null,
 truncated:r=>r[2].payload.output='x'.repeat(20000),
 newInput:r=>r.push(record('response_item',{role:'user',type:'message'})),
 compaction:r=>r.push(record('compacted',{})), ended:r=>r.push(record('event_msg',{type:'task_complete'})),
 change:r=>r.push(record('event_msg',{type:'model_rerouted'})),
 forgedClock:r=>{const msg=clock();msg.payload.content[0].text+=' Change of plans.';r.push(msg)},
 badSource:r=>{const msg=clock();msg.payload.internal_chat_message_metadata_passthrough
    .content_item_metadata[0].provenance.namespace='other';r.push(msg)},
 repeated:r=>{const second=pair(2300)[0];second.payload.response_id=r[0].payload.response_id;r.push(second)},
 declining:r=>r.push(pair(900)[0]), twoPending:r=>r.push(pair()[0],pair()[0]),
 total:r=>r.at(-1).payload.info.total_token_usage={...counts(10001)},
 reportModel:r=>r.at(-1).payload.model='other',
 nestedModel:r=>r.at(-1).payload.info.model='other',
 nestedRoot:r=>r.at(-1).payload.info.root_turn_id='other',
 reportResponse:r=>r.at(-1).payload.response_id='other',
 pending:r=>r.push(...pair().slice(0,1).map(x=>({...x,payload:{...x.payload,model:'other'}}))),
 spoof:r=>r.push(record('event_msg',{type:'token_count',info:null,rate_limits:{}})),
})) {const r=pair();change(r);negatives[label]=begin()(r)}
negatives.below=begin()(pair(1999));
function delayedReports() {
  const chain=[];
  for(let n=0;n<5;n++)chain.push(pair(2100,chain.at(-1)));
  for(let n=3;n<5;n++)chain[n].at(-1).payload.info.total_token_usage=
    {...chain[n-3][0].payload.thread_token_usage};
  return chain.flat();
}
negatives.regressed=begin()(delayedReports());
negatives.unknown=begin()(pair(),{},{threadId:thread_id,callId:'fake'});
negatives.other=begin()(pair(),{cwd:require('node:path').dirname(base.cwd)});
const progress=begin()([...firstHigh,clock(),record('response_item',{type:'custom_tool_call'}),
     ...pair(2300,firstHigh).slice(0,1)]);
// A stale total that started ahead can land exactly on today's thread count.
// It must neither consume a high notice nor rearm it on a stale low.
function collision(used, between=[]) {
  const call=begin(), older=pair(used,used<2000?firstHigh:undefined);
  const current=pair(used,older), real=pair(2300,current);
  const prior=used<2000 ? call(firstHigh) : null;
  older.at(-1).payload.info.total_token_usage={...current[0].payload.thread_token_usage};
  return [prior,call([...older,...between,...current]),call(real),call([])];
}
const collisions=[collision(2001),collision(1400)];
const genuine=pair(2100,firstHigh);
const duplicate=structuredClone(genuine);
duplicate[0].payload.response_id=firstHigh[0].payload.response_id;
negatives.reusedResponse=begin()([...firstHigh,...duplicate]);
const wider=[];
for (const low of [false,true]) for (const reuse of [true,false]) {
 const call=begin(), prior=pair(low?2100:1300);
 const current=pair(low?1400:2100,prior);
 current[1].payload.item.type='Reasoning';
 if(reuse) current[0].payload.response_id=prior[0].payload.response_id;
 const separator=structuredClone(prior[2]);
 separator.payload.output='x'.repeat(20000);
 const initial=call(prior);
 const notice=call([separator,...current]), lookback=sizes;
 const next=call(pair(2200,current));
 wider.push([!!initial,!!notice,!!next,lookback]);
}
negatives.replayedTyped=begin()([...firstHigh,pair(2100)[0]]);
const altered=structuredClone(genuine);
altered[0].payload.model='other';
negatives.foreignModel=begin()([...firstHigh,...altered]);
const exact=begin()([...firstHigh,...genuine]);
const shifted=(a,b,alter=()=>{})=>{
  const first=pair(a), latest=pair(b);
  for (const [rows,total] of [[first,10000],[latest,10000+b]]) {
    const u=rows[0].payload, r=rows.at(-1).payload.info;
    const outputs=rows===first ? 1 : 2;
    u.thread_token_usage={...counts(total),input_tokens:total-outputs,output_tokens:outputs};
    r.total_token_usage={...u.thread_token_usage,input_tokens:total-outputs-37,total_tokens:total-37};
  }
  alter(first,latest);
  return begin()([...first,...latest]);
};
const extended = shifted(1750,2001,(a,b)=>a[2].payload.output='x'.repeat(20000)), extendedSizes=sizes;
const overLimit = shifted(1750,2001,(a,b)=>a[2].payload.output='x'.repeat(72000)), overLimitSizes=sizes;
// An in-flight typed response and the preceding window both cross the
// threshold, but the preceding measurement can sit behind a long result.
function separated(last,pending,bytes,alter=()=>{}) {
  const a=pair(1700),b=pair(last,a),c=pair(pending,b)[0];
  b[2].payload.output='x'.repeat(bytes);
  alter(b,c);
  const value=begin()([...a,...b,c]);
  return [value,sizes];
}
const gaps=[
  separated(2000,2001,20000),
  separated(2000,2001,72000),
  separated(1999,2001,20000),
  separated(2000,1999,20000),
  separated(2000,2001,20000,b=>b.at(-1).payload.info.model='other'),
  separated(2000,2001,20000,b=>b.at(-1).payload.info.last_token_usage.output_tokens++),
  separated(2000,2001,20000,b=>b.at(-1).payload.info.total_token_usage={total_tokens:12000}),
  separated(2000,2001,20000,(b,c)=>b.at(-1).payload.response_id=c.payload.response_id),
];
const increments=[shifted(1750,2001),shifted(1750,2001,(a,b)=>b.at(-1).payload.info.total_token_usage.output_tokens++),
  shifted(2001,2001,(a,b)=>b.at(-1).payload.info.total_token_usage=a.at(-1).payload.info.total_token_usage),
  shifted(1750,2001,(a,b)=>b[0].payload.response_id=a[0].payload.response_id),
  shifted(1750,2001,(a,b)=>a[0].payload.model='other'),
  shifted(1750,2001,(a,b)=>a.at(-1).payload.info.model_context_window=3500),
  shifted(1750,2001,(a,b)=>a.push(record('event_msg',{type:'context_compacted'})))];
const turn=(model='test-model',turn=turn_id)=>record('turn_context',{turn_id:turn,model,cwd:base.cwd});
const newContext=[];
for (const toLow of [false,true]){
  const call=begin(), prior=pair(toLow ? 2100 : 1400);
  const current=pair(toLow ? 1400 : 2100,prior);
  current[0].payload.response_id=prior[0].payload.response_id;
  const a=call([turn(),...prior]), b=call([turn(),...current]), c=call(pair(2100,current));
  newContext.push([!!a,!!b,!!c]);
}
const reread=begin()([turn(),...firstHigh,turn(),...duplicate]);
const valid=begin()([turn(),...firstHigh,turn(),...genuine]);
collisions.push(collision(2001,[turn()]),collision(1400,[turn()]));
const steering=record('response_item',{type:'message',role:'user',turn_id,content:[]});
collisions.push(collision(2001,[steering,turn()]),collision(1400,[steering,turn()]));
const rerouted=to_model=>record('event_msg',{type:'model_rerouted',turn_id,to_model});
function withModel(ctx, series, pre=[]) {
 const probe=begin();
 if (pre.length) probe(pre);
 const verdict=probe([...ctx,...series]), initialBytes=sizes;
 const again=probe([turn(),...firstHigh,...genuine]);
 return [!!verdict,!!again,initialBytes];
}
const started=record('event_msg',{type:'task_started',turn_id,thread_id});
function nonAdjacentRepeat(reset, mixed=false, replay=false) {
  const call=begin(), initial=pair(reset?2100:1700);
  const a=mixed?pair(1700,initial):initial, b=pair(1700,a), c=pair(reset?1400:2100,b);
  if(mixed)a[0].payload.model='other';
  c[0].payload.response_id=a[0].payload.response_id;
  const first=call([...(replay?[started]:[]),...initial]);
  const repeat=call([...(mixed?a:[]),...(replay?[started]:[]),...b,...c]), subsequent=call(pair(2100,c));
  return [!!first, !!repeat, !!subsequent];
}
const repeats=[];
for (const replay of [false,true]) for (const mixed of [false,true]) {
  repeats.push(nonAdjacentRepeat(false,mixed,replay),nonAdjacentRepeat(true,mixed,replay));
}
const bindings=[
 withModel([turn('other')],firstHigh),
 withModel([turn('other')],[...firstHigh,...genuine]),
 withModel([turn()],firstHigh),
 withModel([turn('other'),rerouted('test-model')],firstHigh),
 withModel([turn(),rerouted('other')],firstHigh),
 withModel([turn(),started,rerouted('other'),started],firstHigh),
 withModel([turn('other')],pair(1400),firstHigh),
 withModel([turn('other'),record('compacted',{})],firstHigh),
 withModel([turn('test-model','another')],firstHigh),
 withModel([turn('other')],[...firstHigh,genuine[0]])
];
console.log(JSON.stringify({p,wider,firstSizes,repeat,repeatSizes,reset,next,failed,after,negatives,progress,recovery,increments,bindings,
  extended,extendedSizes,overLimit,overLimitSizes,collisions,reread,valid,newContext,exact,gaps,repeats}));
"""
            result = subprocess.run(
                ['node', '-e', script, str(runtime)], input=json.dumps(event), capture_output=True,
                env=dict(os.environ, CODEX_HOME=folder), text=True, timeout=30, check=True)
            data = json.loads(result.stdout)
            self.assertEqual(data['p'], 'Accord continuity check: a recent response used much of the reported window. Before more input or a large read, check remaining room for the next step and recovery. Preserve the goal, corrections, roles, pauses, pending effects and next action. Continue here if safe. If progress requires a fresh receiver, initiate an authorized handoff and keep one writer until verified.')
            self.assertEqual(data['firstSizes'], [16384, 65536])
            self.assertEqual(data['repeats'], [[False, False, True], [True, False, False]] * 4)
        for index, expected in enumerate([[False, False, True], [False, True, False],
                                          [True, False, False], [True, False, True]]):
            with self.subTest(expanded=index):
                # A valid transition checks the session header too.
                reads = [16384, 49152] + ([65536] if index % 2 else [])
                self.assertEqual(data['wider'][index], expected + [reads])
            for case, expected in (("reread", None), ("valid", data["p"]),
                                   ("newContext", [[False, False, True], [True, False, False]])):
                with self.subTest(repeated_context=case):
                    self.assertEqual(data[case], expected)
            # A contradictory host model cannot consume the next good
            # notice, or rearm an existing one on a spurious low reading.
            rejected = [False, True, [16384]]
            accepted = [True, False, [16384, 65536]]
            held = [False, False, [16384]]
            self.assertEqual(data['bindings'], [rejected, rejected, accepted, accepted, rejected, rejected, held,
                                                accepted, rejected, rejected])
            self.assertIsNone(data['repeat'])
            self.assertEqual(data['repeatSizes'], [16384])
            self.assertIsNone(data['reset'])
            self.assertEqual(data['next'], data['p'])
            self.assertIn('a recent tool failed', data['failed'])
            self.assertEqual(data['after'], data['p'])
            for i, expected in enumerate((data['p'], None, None)):
                with self.subTest(recovery=i):
                    self.assertEqual(data['recovery'][i], [data['p'], data['failed'], expected, None])
            self.assertEqual(data['progress'], data['p'])
            self.assertEqual(data['exact'], data['p'])
            self.assertEqual(data['collisions'], [[None, None, data['p'], None],
                                                   [data['p'], None, None, None]] * 3)
            self.assertEqual(data['increments'], [data['p'], None, None, None, None, None, None])
            self.assertEqual(data['extended'], data['p'])
            self.assertEqual(data['extendedSizes'], [16384, 49152, 65536])
            self.assertIsNone(data['overLimit'])
            self.assertEqual(data['overLimitSizes'], [16384, 49152])
            single = [None, [16384]]
            bounded = [None, [16384, 49152]]
            self.assertEqual(data['gaps'], [[data['p'], [16384, 49152, 65536]], bounded,
                                             single, single, single, bounded, single, single])
            self.assertEqual({k: v for k, v in data['negatives'].items() if v}, {})

    def test_live_handler_suppresses_repeated_failure_notices_until_new_failure(self):
        runtime = ROOT / 'plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs'
        session, turn = '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002'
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
            def mcp(call_id=None, status='failed'):
                item = {'type': 'McpToolCall', 'status': status, 'result': {'content': [{'type': 'text', 'text': 'private failure text'}]}}
                if call_id is not None: item['id'] = call_id
                return completion(item)
            script = r"""
const fs = require('node:fs'), {createHandler} = require(process.argv[1]);
const p = JSON.parse(fs.readFileSync(0, 'utf8'));
const sync = (rows) => fs.writeFileSync(p.base.transcript_path, [p.meta, ...rows].map(x => JSON.stringify(x)).join('\n') + '\n');
async function runSeq(steps) {
  const h = createHandler('fixture');
  h({jsonrpc:'2.0', id:1, method:'initialize', params:{protocolVersion:'2025-06-18', clientInfo:{name:'fixture',version:'1'}, capabilities:{}}});
  h({jsonrpc:'2.0', method:'notifications/initialized'});
  let id = 1; const out = [];
  for (const s of steps) {
    if (s.rows) sync(s.rows);
    out.push(h({jsonrpc:'2.0', id:++id, method:'tools/call', params:{
      name:'inspect_tool_failure', arguments:{...p.base, ...(s.args||{})}, _meta:{threadId:p.base.session_id}}}).result.structuredContent);
  }
  await h.close(); return out;
}
(async () => {
  const pre = {args:{}}, p7 = {args:{hook_event_name:'PostToolUse', tool_use_id:'exec-7'}}, p8 = {args:{hook_event_name:'PostToolUse', tool_use_id:'exec-8'}};
  const main = await runSeq([
    {rows:[p.cmd7], ...p7}, pre, pre, pre, p7,
    {rows:[p.cmd7, p.cmd8]}, p8, pre,
    {rows:[p.cmd7, p.cmd8, p.mcp1]}, pre, pre, pre,
    {rows:[p.cmd7, p.cmd8, p.mcp1, p.mcp2]}, pre,
    {rows:[p.cmd7, p.cmd8, p.mcp1, p.mcp2, p.otherTurn], args:{turn_id:p.nextTurn}}, {args:{turn_id:p.nextTurn}},
  ]);
  const notice = main[0]?.hookSpecificOutput?.additionalContext;
  const advice = {type:'response_item', payload:{role:'developer', content:[{text:notice}],
    internal_chat_message_metadata_passthrough:{turn_id:p.base.turn_id, content_item_kinds:['hooks.additional_context']}}};
  const flags = async (steps) => (await runSeq(steps)).map(r => Boolean(r?.hookSpecificOutput?.additionalContext));
  console.log(JSON.stringify({
    main,
    priorSettled: await flags([{rows:[p.cmd7], ...p7}, {rows:[p.cmd7, advice]}, {rows:[p.cmd7, advice, p.mcp1]}, pre]),
    batchMcp: await flags([{rows:[p.mcpId1, p.mcpId2]}, {rows:[p.mcpId1, p.mcpId2, advice]}, pre, {rows:[p.mcpId1, p.mcpId2, advice, advice]}]),
    batchNoPersist: await flags([{rows:[p.mcpId1, p.mcpId2]}, pre, pre]),
    postThenPreBatch: await flags([{rows:[p.cmd7, p.mcpId1], ...p7}, {rows:[p.cmd7, p.mcpId1, advice]}, pre]),
    lostDelivery: await flags([{rows:[p.cmd7], ...p7}, pre, {rows:[p.cmd7, p.commentary]}, pre,
      {rows:[p.cmd7, p.commentary, p.reasoning]}, pre, {rows:[p.cmd7, p.commentary, p.reasoning, advice, p.commentary2]}]),
    interleavedPersist: await flags([{rows:[p.mcpId1, p.mcpId2]}, pre,
      {rows:[p.mcpId1, p.mcpId2, advice, p.mcpId3, advice]}, pre,
      {rows:[p.mcpId1, p.mcpId2, advice, p.mcpId3, advice, advice]}, pre]),
    targetedPostAfterSiblingPersist: await flags([{rows:[p.cmd7, p.cmd8], ...p7}, {rows:[p.cmd7, p.cmd8, advice], ...p8}, p8, pre]),
    coldTargetedPost: await flags([{rows:[p.cmd7, p.cmd8, advice], ...p8}, pre]),
    reversePostPersist: await flags([{rows:[p.cmd7, p.cmd8], ...p8}, {rows:[p.cmd7, p.cmd8, advice], ...p8}, p7, {rows:[p.cmd7, p.cmd8, advice, advice], ...p7}, pre]),
  }));
})().catch(e => { console.error(e); process.exitCode = 1; });
"""
            payload = {
                'meta': meta,
                'base': {'session_id': session, 'turn_id': turn, 'cwd': folder, 'transcript_path': str(transcript)},
                'cmd7': cmd('exec-7'), 'cmd8': cmd('exec-8'), 'mcp1': mcp(), 'mcp2': mcp(),
                'mcpId1': mcp('mcp-1'), 'mcpId2': mcp('mcp-2'), 'mcpId3': mcp('mcp-3'),
                'otherTurn': cmd('exec-7', bound_turn=next_turn), 'nextTurn': next_turn,
                'commentary': completion({'type': 'AgentMessage', 'phase': 'commentary'}),
                'reasoning': completion({'type': 'Reasoning'}),
                'commentary2': completion({'type': 'AgentMessage', 'phase': 'commentary'}),
            }
            out = json.loads(subprocess.run(['node', '-e', script, str(runtime)], input=json.dumps(payload),
                text=True, capture_output=True, check=True, env={**os.environ, 'CODEX_HOME': folder}).stdout)
            results = out['main']
            contexts = [r.get('hookSpecificOutput', {}).get('additionalContext') for r in results]
            self.assertEqual([c is not None for c in contexts], [
                True, False, False, False, False, True, False, False, True, False, False, False, True, False, True, False])
            self.assertEqual(results[0]['hookSpecificOutput']['hookEventName'], 'PostToolUse')
            for idx in (5, 8, 12, 14):
                self.assertEqual(results[idx]['hookSpecificOutput'], {'hookEventName': 'PreToolUse', 'additionalContext': contexts[0]})
            self.assertEqual(out['priorSettled'], [True, False, True, False])
            self.assertEqual(out['batchMcp'], [True, True, False, False])
            self.assertEqual(out['batchNoPersist'], [True, True, False])
            self.assertEqual(out['postThenPreBatch'], [True, True, False])
            self.assertEqual(out['lostDelivery'], [True, False, True, False, True, False, False])
            self.assertEqual(out['interleavedPersist'], [True, True, True, False, False, False])
            self.assertEqual(out['targetedPostAfterSiblingPersist'], [True, True, False, False])
            self.assertEqual(out['coldTargetedPost'], [True, False])
            self.assertEqual(out['reversePostPersist'], [True, False, True, False, False])

    def test_current_and_retained_packages_keep_separate_hook_registration(self):
        from scripts import build_antigravity_plugin
        from yiyuan_accord.guardrails import hook_repository_entry
        development = json.loads((ROOT / 'product/development.json').read_bytes())
        active = {p['id']: p['mechanismFiles']
                  for p in development['delivery']['hostProjections'] if p['mechanismFiles']}
        self.assertEqual(set(active), {'codex', 'antigravity'})
        self.assertIn('plugins/yiyuan-accord-codex/hooks/hooks.json', active['codex'])
        canonical = (ROOT / 'runtime/accord-hook.cjs').read_bytes()
        package = ROOT / 'plugins/yiyuan-accord-codex'
        self.assertEqual(hook_repository_entry((package / 'runtime/accord-hook.cjs').read_bytes()), canonical)
        hooks = json.loads((package / 'hooks/hooks.json').read_bytes())['hooks']
        self.assertNotIn('PostToolBatch', hooks)
        # The Antigravity package is rendered from sources, not checked in.
        prefix = 'plugins/yiyuan-accord-antigravity/'
        self.assertEqual(active['antigravity'], [prefix + 'hooks.json', prefix + 'scripts/accord-hook.cjs',
                                                 prefix + 'scripts/accord-handoff.cjs'])
        files = build_antigravity_plugin.build_package_files(delivery=True)[3]
        self.assertEqual(json.loads(files['hooks.json']), {'accord-continuity': {'PreInvocation': [{
            'type': 'command', 'command': 'node ./scripts/accord-hook.cjs', 'timeout': 4,
        }]}})
        self.assertEqual(files['scripts/accord-hook.cjs'], (ROOT / 'scripts/antigravity_hook.cjs').read_bytes())
        self.assertEqual(files['scripts/accord-handoff.cjs'], (ROOT / 'scripts/antigravity_handoff.cjs').read_bytes())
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
        self.assertIn('inspect_task_state through a host-authorized connection', repeated.get('recoveryHint', ''))
        self.assertIn('checkpoint status helper with the current Hook scope', repeated['recoveryHint'])
        self.assertIn('independent authorized work', repeated['recoveryHint'])
        if repeated['effect'] == 'unknown-check-post-state':
            self.assertIn('unconfirmed', repeated['recoveryHint'])
        else:
            self.assertIn('before publication', repeated['recoveryHint'])
        self.assertNotEqual(checkpoint.read_bytes(), before)
        self.assertEqual(json.loads(checkpoint.read_bytes())['revision'], 2)
