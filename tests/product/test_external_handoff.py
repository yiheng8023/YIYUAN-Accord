"""External-source public protocol tests; deterministic native fixture, no model."""
import hashlib
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import time

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "plugins/yiyuan-accord-codex/runtime/external-handoff.cjs"
RECORDER = ROOT / "plugins/yiyuan-accord-codex/runtime/carrier-recorder.cjs"
HOST = ROOT / "tests/product/external_handoff_host.cjs"

try:
    from .test_codex_capabilities import owned_process, owned_run
except ImportError:  # unittest discovery loads this directory as top-level modules
    from test_codex_capabilities import owned_process, owned_run

try:
    from .test_native_state_mcp import (NativeStateMcpFixture, append_assistant_padding,
                                      assert_fields, read_fixture_json, rollout_record, utc_stamp, write_fixture_json)
except ImportError:
    from test_native_state_mcp import (NativeStateMcpFixture, append_assistant_padding,
                                      assert_fields, read_fixture_json, rollout_record, utc_stamp, write_fixture_json)


RECOVERY_READ = r'''
function recovery(path,transfer,scope,beforeTurn=false){
 const reopened=openCarrierRecorder({path});
 try{
  const {state,revision,lease,settled}=reopened[beforeTurn?'inspectExternalStopped':'inspectExternalStoppedTarget'](transfer,scope);
  return {revision,writer:lease.writerThreadId,turns:state.turnStarts,settled};
 }catch(error){if(!error.code)throw error;return {failure:error.code};}
 finally{reopened.close();}
}
'''

SCENARIO = RECOVERY_READ + r'''
const {createExternalHandoff}=require(process.argv[1]);
const {openCarrierRecorder}=require(process.argv[2]);
const {createHash}=require('node:crypto');
const fs=require('node:fs'),path=require('node:path');
const mode=process.argv[4], calls=[], checks=[], source={kind:'codex-mcp-request-metadata',
 threadId:'external-root',sessionTreeId:'external-root',turnId:'external-turn',callId:'source-call'};
const fileTask=mode.startsWith('silent-post-')||mode.endsWith('-post-input');
const cwd=fileTask?path.join(path.dirname(process.argv[3]),'work'):process.cwd();
if(fileTask)fs.mkdirSync(cwd);
const output=path.join(cwd,'review.txt'),replyRequired=mode==='silent-post-reply-required';
function correction(window){
  if(!mode.startsWith('transition-'+window+'-'))return;
  if(mode.endsWith('-pause'))basis.paused=true;
  if(mode.endsWith('-revision'))basis.revision++;
  if(mode.endsWith('-protected'))basis.protectedInputsDigest='b'.repeat(64);
}
const basis={epoch:'input-1',revision:1,authorityRef:'authority-1',snapshotRef:'candidate-1',
 protectedInputsDigest:'a'.repeat(64),inputComplete:true,paused:false,recoveryRequired:false,
 sourceThreadId:source.threadId,sourceTurnId:source.turnId,
 quiescence:{noInFlightEffects:true,noOtherWriters:true,evidenceRef:'independent-drain-1'}};
const recorder=openCarrierRecorder({path:process.argv[3],create:true});
const controlled=['late-factory','factory-clock-expired','before-factory','idle-deadline'].includes(mode);
let clock=0;
if(controlled)Object.defineProperty(require('node:perf_hooks').performance,'now',{value:()=>clock});
const timers=[];
const realSetTimeout=global.setTimeout,realClearTimeout=global.clearTimeout;
if(['late-factory','idle-deadline'].includes(mode)){
 global.setTimeout=(fn,ms)=>{const t={fn,ms,cleared:false,unref(){return this;}};timers.push(t);return t;};
 global.clearTimeout=t=>{if(timers.includes(t)){t.cleared=true;realClearTimeout(t.real);}else realClearTimeout(t);};
}
let factoryEntered,returnFactory;
const entered=new Promise(r=>factoryEntered=r),factoryGate=new Promise(r=>returnFactory=r);
let turn=0,closed=false,operation,factoryStarted=false,factoryCount=0,closeCount=0,beforeFactoryReturn=null,cancellation=null;
let settlements=0;
const native={connectionId:'fixture-connection',hostVersion:'fixture-no-model',
 async request(method,params,deadline,beforeSend){
  const requestRef={connectionId:this.connectionId,hostVersion:this.hostVersion,
   requestId:'native-'+(calls.length+1),method};
  if(beforeSend && mode!=='missing-request-ref')beforeSend(requestRef);
  calls.push({method,params});
  if(method==='thread/start')return {thread:{id:mode==='unknown-after-create'?source.threadId:'fresh-target',ephemeral:false,status:{type:'idle'}},
   cwd:mode==='different-checkout'?path.join(cwd,'other-checkout'):cwd,
   approvalPolicy:'never',sandbox:{type:'readOnly'}};
  if(method==='configRequirements/read')return {requirements:null};
  if(method==='thread/resume'){
   correction('resume');
   if(mode==='transition-resume-lost')throw Object.assign(Error('lost'),{code:'ACK_LOST'});
  }
  if(method==='thread/resume')return {thread:{id:'fresh-target',ephemeral:false},cwd,model:'fixture',
   approvalPolicy:'never',sandbox:{type:'workspaceWrite',writableRoots:[],networkAccess:false,
    excludeSlashTmp:true,excludeTmpdirEnvVar:true}};
  if(method==='thread/read')return {thread:{id:'fresh-target',ephemeral:false,status:{type:mode==='target-busy'?'active':'idle'}}};
  if(method==='turn/start'){
   turn++;if(mode==='ack-loss' && turn===2)throw Object.assign(Error('lost'),{code:'ACK_LOST'});
   if(fileTask&&turn===3&&mode!=='silent-post-missing'){
    const {state,lease}=recorder.read('transfer-1','review-scope');
    if(!state.release||lease.writerThreadId!==params.threadId||params.sandboxPolicy.type!=='workspaceWrite')
     throw Error('write outside released target scope');
    fs.writeFileSync(output,mode==='silent-post-mismatch'?'draft\n':'final\n',{flag:'wx'});
   }
   return {turn:{id:'turn-'+turn,...(mode==='ack-conflict-'+turn ? {status:'failed'} : {})}};}
  if(method==='turn/interrupt')return {};
  throw Error('unexpected method');
 },
 async waitTurn(threadId,turnId,deadline,check){
  if(mode==='cancel-intake' && turn===1){queueMicrotask(()=>operation.cancel('root cancelled'));await new Promise(r=>setTimeout(r,15));}
  if(mode==='late-input' && turn===3)basis.epoch='changed-after-release';
  const input=calls.findLast(call=>call.method==='turn/start').params.input;
  const message={method:'item/completed',threadId,turnId,itemType:'userMessage',itemId:'user-item-'+turn,
    inputSha256:createHash('sha256').update(JSON.stringify(input)).digest('hex')};
  const stage=['cold','first','post'][turn-1];
  const missing=mode==='missing-'+stage+'-input';
  if(mode==='altered-'+stage+'-input')message.inputSha256='0'.repeat(64);
  if(mode==='unidentified-'+stage+'-input')message.itemId='';
  const duplicates=mode==='duplicate-'+stage+'-input'?[{...message,itemId:'other-input'}]:[];
  const silent=fileTask&&turn===3;
  await check();return {
  terminal:{method:'turn/completed',params:{threadId,turn:{id:turnId,status:mode==='interrupted-continuation'&&turn===2?'interrupted':'completed'}}},
  output:turn===1&&mode==='empty-intake-output'||silent?'':'fixed response '+turnId,
  events:[...(missing?[]:[message]),...duplicates,{method:'item/completed',threadId,turnId,itemType:silent?'fileChange':'agentMessage'}]};},
  async close(){closeCount++;
    if(closeCount===1)correction('closing');
   if(mode==='cancel-write-transition'&&closeCount===1){
    queueMicrotask(()=>{cancellation=operation.cancel('cancel during old peer closure');});await new Promise(setImmediate);}
   closed=true;return {closed:true,pid:1200+closeCount,recoveryRequired:false,terminationAttempt:null,
   primaryProcessClosed:true,exitObserved:true,closeObserved:true,exitCode:0,signal:null,forced:false};}
};
(async()=>{let error=null;
 try{
  if(mode==='shared-source')source.threadId='descendant';
  operation=createExternalHandoff({source,authoritySourceRef:'reviewed-user-intent',recorder:{...recorder,compareAndSet(...args){
     const r=recorder.compareAndSet(...args);
     if(mode==='before-factory' && args[2].pendingEffect?.kind==='owned-native-start')clock=6000;
     return r;},settleExternal(...args){
     settlements++;
     const settled=recorder.settleExternal(...args);
     if(mode==='settlement-ack-lost')throw Object.assign(Error('settlement acknowledgement lost'),{code:'SETTLE_ACK_LOST'});
     return settled;
    },read(...args){
     const observed=recorder.read(...args);
     if(mode==='settlement-readback-changed' && observed.settled)return {...observed,revision:observed.revision-1};
     return observed;
    }},current:async stage=>{
     correction(stage);
     if(stage==='after-intake'&&mode==='cancel-after-intake')cancellation=operation.cancel('stop after receipt');
     if(stage==='after-thread/start'&&mode.endsWith('-after-create')){
       if(mode==='cancel-after-create')cancellation=operation.cancel('stop on confirmed creation');
       else basis.revision++;
     }
     return JSON.parse(JSON.stringify(basis));
    },
     nativeFactory:async()=>{factoryStarted=true;factoryCount++;factoryEntered();
       if(factoryCount===2)correction('opening');
     if(mode==='late-factory')return factoryGate;
     if(mode==='factory-clock-expired')clock=6000;
     return factoryCount===1?native:{...native,connectionId:'fixture-resumed'};},
   verify:async(stage,review,facts)=>{
     checks.push(stage);
     if(stage==='result'&&fileTask&&(!fs.existsSync(output)||fs.readFileSync(output,'utf8')!=='final\n'||
       replyRequired&&!review.postReleaseTurn.output))return {decision:'deny'};
     return {decision:mode==='review-denied'&&stage==='commit'?'deny':'allow',evidenceRef:'independent-'+stage};}});
  const preparing=operation.prepare({transferId:'transfer-1',scopeRef:'review-scope',cwd,
  model:'fixture',intake:'Inspect the candidate; do not review yet.',
  continuation:'Review first bounded section.',postRelease:fileTask?
   'Write final plus a newline to review.txt.'+(replyRequired?' Confirm in chat.':''):'Finish remaining review.',
    deadlineMs:Date.now()+(mode==='idle-deadline'?100:5000),
    ...(fileTask||mode.startsWith('transition-')||mode==='cancel-write-transition'?{sandbox:'workspace-write',writeScope:{authoritySourceRef:'fixture',
      outputs:fileTask?[{path:'review.txt',expectedSha256:null,expectedEffect:'Write final review after release'}]:[]}}:{})});
  if(mode==='late-factory'){
   await entered;
   const active=timers.filter(t=>!t.cleared);
   if(active.length!==2)throw Error('fixture deadline timers changed');
   clock=6000;active[1].fn();
   try{await preparing;}finally{
    beforeFactoryReturn={closed,pending:operation.inspect().nativeStartPending};
    returnFactory(native);await new Promise(setImmediate);
   }
  }else await preparing;
  if(mode.startsWith('transition-after-supplement-'))
    await operation.supplement({input:'Check the missing dependency.',sourceRef:'intake-gap'});
   if(mode==='idle-deadline'){
    // Setup is frozen; arm the original real deadline only once intake exists.
    const active=timers.filter(t=>!t.cleared);
    if(active.length!==1 || operation.inspect().phase!=='awaiting-intake-review')throw Error('fixture idle setup changed');
    active[0].real=realSetTimeout(active[0].fn,active[0].ms);
    await new Promise(r=>realSetTimeout(r,150));throw Object.assign(Error('expired'),{code:'DEADLINE_EXCEEDED'});
   }
  if(mode==='changed-input')basis.epoch='new-input';
  if(mode==='inflight')basis.quiescence.noInFlightEffects=false;
  if(mode==='stale-lease'){
   const s=recorder.read('transfer-1','review-scope');recorder.compareAndSet('transfer-1',s.revision,s.state,s.lease);}
  if(mode==='cancel-idle'){
    const next=operation.inspect().revision+1;
    const stops=await Promise.all([operation.cancel('pause'),operation.cancel('EOF')]);
    stops.push(await operation.cancel('late'));
    for(const stop of stops)
      require('node:assert/strict').deepEqual([stop.failure.cancelReason,stop.revision],['pause',next]);
  }else{
    await operation.commit({evidenceRef:'root-reviewed-intake'});
    if(mode==='paused')basis.paused=true;
    await operation.release({evidenceRef:'root-reviewed-first-continuation'});
  }
 }catch(e){error={code:e.code,message:e.message};}
  if(cancellation)await cancellation;
  let retry=null;
 if(mode==='ack-loss'){try{await operation.commit({evidenceRef:'no replay'});}catch(e){retry=e.code;}}
 if(fileTask||mode.startsWith('settlement-')){try{await operation.release({evidenceRef:'no replay'});}catch(e){retry=e.code;}}
 let scope=null;
 if(settlements||operation?.inspect().release){const readback=recorder.read('transfer-1','review-scope');
   scope={settled:readback.settled,revision:readback.revision,writerThreadId:readback.lease.writerThreadId,
     activeTransferId:readback.lease.transferId};}
 recorder.close();
 const stopped=mode.startsWith('transition-')||mode==='cancel-write-transition'||mode.endsWith('-intake')||mode.endsWith('-cold-input')
    ? recovery(process.argv[3],'transfer-1','review-scope')
    : mode.endsWith('-after-create') ? recovery(process.argv[3],'transfer-1','review-scope',true) : null;
 console.log(JSON.stringify({error,retry,calls,checks,closed,factoryStarted,factoryCount,closeCount,beforeFactoryReturn,
      state:operation?.inspect()??null,settlements,scope,stopped}));
})().catch(e=>{console.error(e);process.exitCode=1});
'''

WIRE_SCENARIO = RECOVERY_READ + r'''
const {createExternalHandoff,createOwnedNativeRunner}=require(process.argv[1]);
const {openCarrierRecorder}=require(process.argv[2]);
const source={kind:'codex-mcp-request-metadata',threadId:'source',sessionTreeId:'source',turnId:'source-turn',callId:'source-call'};
const recorder=openCarrierRecorder({path:process.argv[3],create:true});
let rawClosed=null, opened=0;
const simultaneous=/^replacement-revise-(created|connected|resumed)-/.exec(process.argv[6]);
const receipt=/^receipt-(intake|supplement|unfinished)$/.exec(process.argv[6]);
const stopAt=process.argv[7], inspectScope=simultaneous || stopAt==='after-intake';
let monitoring=false, starts=0;
function revised(stage) {
 if (stage==='after-turn/start') starts++;
 if (stopAt && stage===stopAt && (!receipt || starts===(receipt[1]==='supplement'?2:1))) monitoring=true;
 // The host already buffered the terminal. Change the source between the
 // last pre-receive check and the first check after consuming that frame.
 if (!stopAt && receipt && stage===receipt[1] && !monitoring) { monitoring=true; return false; }
 if (monitoring) return true;
 return simultaneous && stage === ({created:'after-thread/start', connected:'native-started',
    resumed:'after-thread/resume'})[simultaneous[1]] && (simultaneous[1] === 'created' || opened===2);
}
const op=createExternalHandoff({source,authoritySourceRef:'wire-reviewed-user-intent',recorder,current:async stage=>({sourceThreadId:'source',sourceTurnId:'source-turn',
 epoch:'input-1',revision:revised(stage)?2:1,authorityRef:'authority',snapshotRef:'candidate',protectedInputsDigest:'a'.repeat(64),
 inputComplete:true,paused:false,recoveryRequired:false,quiescence:{noInFlightEffects:true,noOtherWriters:true,evidenceRef:'drained'}}),
 prepareSkill:async()=>({schema:'yiyuan-accord-prepared-skill-input/v1',
   source:{enabled:true,name:'sample',path:'sample/SKILL.md'},
   nativeInput:[{type:'text',text:'Review'},{type:'skill',name:'sample',path:'sample/SKILL.md'}]}),
 verify:async()=>({decision:'allow',evidenceRef:'fixture-independent-verification'}),
 nativeFactory:async options=>{
  opened++;
  const runner=await createOwnedNativeRunner({...options,executable:process.execPath,
   args:[process.argv[4],process.argv[5],process.argv[6]],hostVersion:'fixed-wire-fixture',cleanupTimeoutMs:5000});
  return {...runner,close:async(...args)=>{rawClosed=await runner.close(...args);return rawClosed;}};
 }});
(async()=>{let error=null;
 try{await op.prepare({transferId:'wire-transfer',scopeRef:'wire-scope',cwd:process.cwd(),model:'fixture',
  ...(process.argv[6]?.includes('skill-') ? {skillRequest:{name:'sample'}} : {}),
  ...(process.argv[6]?.startsWith('replacement-') ? {sandbox:'workspace-write',
    writeScope:{authoritySourceRef:'wire-reviewed-user-intent',
      outputs:[{path:'review.json',expectedSha256:null,expectedEffect:'Save reviewed result'}]}} : {}),
 intake:'read the packet',continuation:'first useful chunk',postRelease:'remaining review',deadlineMs:Date.now()+25000});
 if(receipt?.[1]==='supplement')await op.supplement({input:'Recheck the dependency.',sourceRef:'intake-gap'});
 await op.commit({evidenceRef:'reviewed-intake'});await op.release({evidenceRef:'reviewed-first'});
 }catch(e){error={code:e.code,message:e.message};}
 const ownership=inspectScope ? recorder.summarizeOwnership({sourceThreadId:'source',cwd:process.cwd(),
     checkpointOutputs:['review.json']}) : null;
 function reserve(id, path) {
   const {state}=recorder.read('wire-transfer','wire-scope');
   const plan={...state.plan,transferId:id,scopeRef:id};
   plan.writeScope={...plan.writeScope,outputs:[{...plan.writeScope.outputs[0],path}]};
   const {source,basis}=state;
   const planDigest=require('node:crypto').createHash('sha256').update(JSON.stringify({plan,source,basis})).digest('hex');
   const initial={kind:state.kind,phase:'prepared',transferId:id,scopeRef:id,
     writer:'source',writerThreadId:'source',source,basis,plan,planDigest};
   try { return recorder.beginWithScope(id,planDigest,initial).created; }
   catch(e) { if (e.code!=='SCOPE_BUSY') throw e; return e.code; }
 }
 const reservations=inspectScope ? [reserve('same','review.json'), reserve('distinct','other.json')] : null;
 recorder.close();
 const stopped=(receipt||/^(replacement-|finalclose-)/.test(process.argv[6]))&&error
   ? recovery(process.argv[3],'wire-transfer','wire-scope',simultaneous?.[1]==='created') : null;
 console.log(JSON.stringify({error,state:op.inspect(),rawClosed,stopped,ownership,reservations}));
})().catch(e=>{console.error(e);process.exitCode=1});
'''


@unittest.skipUnless(shutil.which("node"), "Node required")
class ExternalHandoffTests(unittest.TestCase):
    def run_scenario(self, mode="normal"):
        with tempfile.TemporaryDirectory() as directory:
            completed = subprocess.run(
                ["node", "-e", SCENARIO, str(MODULE), str(RECORDER),
                 str(Path(directory) / "recorder.sqlite"), mode],
                cwd=ROOT, text=True, encoding="utf-8", capture_output=True, timeout=15,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            output = Path(directory) / 'work' / 'review.txt'
            result['file'] = output.read_bytes() if output.exists() else None
            return result

    def test_fresh_target_continues_after_cooperative_release_and_closes(self):
        result = self.run_scenario()
        self.assertIsNone(result["error"])
        self.assertEqual(result["state"]["phase"], "completed")
        self.assertTrue(result["closed"])
        assert_fields(self, result, {
            'state.source.threadId': 'external-root', 'state.writerThreadId': 'fresh-target',
        })
        turns = [x for x in result["calls"] if x["method"] == "turn/start"]
        self.assertEqual(len(turns), 3)
        self.assertEqual(turns[2]["params"]["input"][0]["text"], "Finish remaining review.")
        assert_fields(self, result, {
            'state.release.kind': 'cooperative-duty-release', 'state.postReleaseTurn.turnId': 'turn-3',
        })
        self.assertEqual(result["scope"], {"settled": True, "revision": result["state"]["revision"],
                                           "writerThreadId": "fresh-target", "activeTransferId": None})
        self.assertTrue(all(x["params"].get("threadId") != "external-root" for x in result["calls"]))

    def test_cold_intake_binds_authority_checkpoint_and_exact_native_input(self):
        result = self.run_scenario()
        self.assertIsNone(result['error'])
        state = result['state']
        intake, first, _ = [row['params'] for row in result['calls'] if row['method'] == 'turn/start']
        binding = state['intake']['coldBinding']
        self.assertEqual(binding['inputOrigin'], 'controller-delegated')
        self.assertEqual(binding['target']['threadId'], intake['threadId'])
        self.assertEqual(binding['target']['cwd'], str(ROOT))
        assert_fields(self, binding, {'source.checkpoint': state['basis'], 'scopeRef': state['scopeRef']})
        self.assertEqual(binding['authorization'], {
            'sourceRef': 'reviewed-user-intent', 'prepareEvidenceRef': 'independent-prepare',
            'targetCreatedEvidenceRef': 'independent-target-created', 'quiescenceEvidenceRef': 'independent-drain-1',
        })
        projection = json.dumps(intake['input'], ensure_ascii=False, separators=(',', ':')).encode()
        self.assertEqual(binding['receipt']['inputSha256'], hashlib.sha256(projection).hexdigest())
        assert_fields(self, binding, {
            'receipt.itemId': 'user-item-1', 'receipt.requestRef.method': 'turn/start',
        })
        self.assertEqual(intake['sandboxPolicy'], {'type': 'readOnly'})
        self.assertEqual(intake['input'][-1]['text'], 'Inspect the candidate; do not review yet.')
        sent_binding = json.loads(intake['input'][0]['text'].split('\n', 1)[1])
        self.assertEqual(sent_binding, {k: v for k, v in binding.items() if k != 'receipt'})
        continuation = state['firstContinuation']['intakeContinuation']
        self.assertNotIn('writerAssignment', continuation)
        assert_fields(self, continuation, {
            'intakeReceipt': binding['receipt'], 'receipt.itemId': 'user-item-2',
        })
        self.assertEqual(json.loads(first['input'][0]['text'].split('\n', 1)[1]),
                         {k: v for k, v in continuation.items() if k != 'receipt'})

    def test_incomplete_cold_input_holds_before_writer_transfer(self):
        for mode, code in [('missing-cold-input', 'TARGET_INPUT_UNVERIFIED'),
                           ('altered-cold-input', 'TARGET_INPUT_UNVERIFIED'),
                           ('duplicate-cold-input', 'TARGET_INPUT_UNVERIFIED'),
                           ('empty-intake-output', 'TARGET_OUTPUT_UNAVAILABLE')]:
            with self.subTest(mode=mode):
                result = self.run_scenario(mode)
                assert_fields(self, result, {
                    'error.code': code, 'state.writer': 'source', 'state.sourceRecovery': 'retained',
                    'state.pendingEffect.terminal': 'completed',
                })
                self.assertTrue(result['state']['pendingEffect']['effectsUnreviewed'])
                self.assertTrue(result['closed'])
                self.assertNotIn('commit', result['checks'])
                if mode.endswith('-cold-input'):
                    self.assertEqual(result['stopped']['failure'], 'EXTERNAL_TARGET_NOT_SETTLEABLE')

    def test_unverified_first_input_preserves_target_lease_and_source_recovery(self):
        result = self.run_scenario('altered-first-input')
        assert_fields(self, result, {
            'error.code': 'TARGET_INPUT_UNVERIFIED', 'state.writer': 'target',
            'state.sourceRecovery': 'retained',
        })
        self.assertTrue(result['state']['pendingEffect']['effectsUnreviewed'])
        self.assertNotIn('release', result['checks'])

    def assert_single_post_release(self, result, *, settled):
        assert_fields(self, result, {
            'state.phase': 'completed' if settled else 'held',
            'state.release.kind': 'cooperative-duty-release', 'state.sourceRecovery': 'controller-owned',
            'scope.writerThreadId': 'fresh-target',
            'scope.activeTransferId': None if settled else 'transfer-1', 'scope.settled': settled,
        })
        self.assertEqual(result['settlements'], int(settled))
        assert_fields(self, result, {'retry': 'RELEASE_REVIEW_NOT_READY', 'closeCount': 2})
        turns = [row['params'] for row in result['calls'] if row['method'] == 'turn/start']
        self.assertEqual(len(turns), 3)
        sent = json.dumps(turns[-1]['input'], separators=(',', ':')).encode()
        return hashlib.sha256(sent).hexdigest()

    def test_unverified_post_release_input_preserves_the_target_and_unreviewed_effects(self):
        for issue, count in [('missing', 0), ('altered', 1), ('duplicate', 2), ('unidentified', 1)]:
            with self.subTest(issue=issue):
                result = self.run_scenario(f'{issue}-post-input')
                self.assertEqual((result['error'] or {}).get('code'), 'TARGET_INPUT_UNVERIFIED')
                self.assertEqual(result['file'], b'final\n')
                digest = self.assert_single_post_release(result, settled=False)
                pending = result['state']['pendingEffect']
                assert_fields(self, pending, {'purpose': 'post-release', 'terminal': 'completed'})
                self.assertTrue(pending['effectsUnreviewed'])
                self.assertEqual(len(pending['observedInputs']), count)
                self.assertEqual(pending['expectedInputSha256'], digest)
                if issue == 'altered':
                    self.assertNotEqual(pending['observedInputs'][0]['inputSha256'], pending['expectedInputSha256'])
                self.assertNotIn('result', result['checks'])

    def test_silent_post_release_depends_on_the_independent_result_review(self):
        for case, content in [('complete', b'final\n'), ('missing', None), ('mismatch', b'draft\n'),
                              ('reply-required', b'final\n')]:
            with self.subTest(case=case):
                result = self.run_scenario(f'silent-post-{case}')
                accepted = case == 'complete'
                self.assertEqual(result['file'], content)
                self.assertEqual((result['error'] or {}).get('code'), None if accepted else 'VERIFICATION_DENIED')
                digest = self.assert_single_post_release(result, settled=accepted)
                post = result['state']['postReleaseTurn']
                self.assertEqual(post['output'], '')
                self.assertTrue(post['observedAfterRelease'])
                self.assertEqual(post['receipt']['inputSha256'], digest)
                self.assertEqual(result['checks'].count('result'), 1)

    def test_final_scope_settlement_needs_exact_readback_and_is_never_replayed(self):
        for mode, code in (('settlement-ack-lost', 'SETTLE_ACK_LOST'),
                           ('settlement-readback-changed', 'SETTLE_READBACK_CHANGED')):
            with self.subTest(mode=mode):
                result = self.run_scenario(mode)
                assert_fields(self, result, {
                    'error.code': code, 'state.phase': 'held', 'state.pendingEffect.kind': 'scope-settlement',
                    'scope.writerThreadId': 'fresh-target',
                })
                self.assertTrue(result['scope']['settled'])
                self.assertIsNone(result['scope']['activeTransferId'])
                assert_fields(self, result, {'settlements': 1, 'retry': 'RELEASE_REVIEW_NOT_READY'})

    def test_readonly_intake_rejects_a_different_reported_checkout(self):
        result = self.run_scenario('different-checkout')
        assert_fields(self, result, {
            'error.code': 'NATIVE_INITIAL_POLICY_UNVERIFIED', 'state.writer': 'source',
            'state.sourceRecovery': 'retained',
        })
        self.assertTrue(result['closed'])
        self.assertFalse(any(call['method'] == 'turn/start' for call in result['calls']))

    def test_source_changes_and_review_denial_hold_before_writer_transfer(self):
        for mode, code in [("changed-input", "SOURCE_BASIS_CHANGED"),
                           ("inflight", "SOURCE_NOT_QUIESCENT"),
                           ("review-denied", "VERIFICATION_DENIED")]:
            with self.subTest(mode=mode):
                result = self.run_scenario(mode)
                assert_fields(self, result, {'error.code': code, 'state.writer': 'source'})
                self.assertTrue(result["closed"])
                self.assertEqual(len([x for x in result["calls"] if x["method"] == "turn/start"]), 1)

    def test_pause_after_transfer_does_not_return_writer_or_release_source(self):
        result = self.run_scenario("paused")
        assert_fields(self, result, {'error.code': 'SOURCE_PAUSED', 'state.writer': 'target'})
        self.assertNotIn("release", result["state"])
        self.assertTrue(result["closed"])

    def test_ack_loss_retains_exact_request_and_does_not_replay(self):
        result = self.run_scenario("ack-loss")
        assert_fields(self, result, {
            'error.code': 'ACK_LOST', 'state.pendingEffect.requestRef.method': 'turn/start',
        })
        self.assertTrue(result["retry"])
        self.assertEqual(len([x for x in result["calls"] if x["method"] == "turn/start"]), 2)
        self.assertEqual(result["state"]["writer"], "target")
        self.assertTrue(result["closed"])

    def test_pause_after_writer_receipt_preserves_unreviewed_terminal_without_replay(self):
        for purpose, count in [('first-continuation', 2), ('post-release', 3)]:
            with self.subTest(purpose=purpose):
                result = self.run_scenario(f'transition-after-{purpose}-pause')
                turn = f'turn-{count}'
                assert_fields(self, result, {
                    'error.code': 'SOURCE_PAUSED', 'state.phase': 'held', 'state.writer': 'target',
                    'state.pendingEffect.kind': 'native-turn', 'state.pendingEffect.turnId': turn,
                    'state.pendingEffect.terminal': 'completed', 'state.pendingEffect.effectsUnreviewed': True,
                    'stopped.writer': 'fresh-target', 'stopped.settled': False, 'settlements': 0,
                })
                stopped = result['state']['stoppedTurn']
                assert_fields(self, stopped, {
                    'purpose': purpose, 'turnId': turn, 'terminal': 'completed',
                    'observation.terminal.method': 'turn/completed',
                    'observation.terminal.params.threadId': 'fresh-target',
                    'observation.terminal.params.turn': {'id': turn, 'status': 'completed'},
                    'observation.output': 'fixed response ' + turn,
                })
                events = stopped['observation']['events']
                self.assertEqual([row['itemType'] for row in events], ['userMessage', 'agentMessage'])
                self.assertEqual(events[0]['itemId'], f'user-item-{count}')
                self.assertEqual(sum(row['method'] == 'turn/start' for row in result['calls']), count)
                self.assertEqual('release' in result['state'], purpose == 'post-release')
                self.assertNotIn('result', result['checks'])

    def test_start_status_cannot_conflict_with_completed_turn_without_a_live_guard(self):
        for count in (1, 2, 3):
            with self.subTest(turn=count):
                result = self.run_scenario(f'ack-conflict-{count}')
                assert_fields(self, result, {'error.code': 'TARGET_BASIS_CHANGED', 'state.phase': 'held',
                    'state.stoppedTurn.terminal': 'completed', 'state.lastNativeReceipt.response.turn.status': 'failed',
                    'state.pendingEffect.effectsUnreviewed': True})
                self.assertEqual(sum(row['method'] == 'turn/start' for row in result['calls']), count)
                self.assertEqual('release' in result['state'], count == 3)
                self.assertNotIn('result', result['checks'])

    def test_known_interrupted_turn_retains_observed_terminal_and_unreviewed_effects(self):
        result = self.run_scenario('interrupted-continuation')
        assert_fields(self, result, {
            'error.code': 'TARGET_TURN_NOT_COMPLETED', 'state.phase': 'held', 'state.writer': 'target',
        })
        stopped = result['state']['stoppedTurn']
        assert_fields(self, stopped, {'turnId': 'turn-2', 'terminal': 'interrupted'})
        self.assertTrue(result['state']['pendingEffect']['effectsUnreviewed'])
        self.assertNotIn('release', result['state'])
        self.assertTrue(result['closed'])

    def test_cancel_during_intake_and_while_idle_closes_only_owned_target(self):
        for mode, expected in [("cancel-intake", "CANCELLED"), ("cancel-idle", None)]:
            with self.subTest(mode=mode):
                result = self.run_scenario(mode)
                error = result["error"]
                self.assertEqual(error and error["code"], expected, error)
                assert_fields(self, result, {'state.phase': 'cancelled-held', 'state.writer': 'source'})
                self.assertEqual((result["closed"], result["closeCount"]), (True, 1))
                if mode == 'cancel-intake':
                    self.assertEqual(result['state']['pendingEffect']['kind'], 'native-turn')
                    self.assertEqual(result['stopped']['failure'], 'EXTERNAL_TARGET_NOT_SETTLEABLE')

    def assert_intake_receipt(self, result, count, writer):
        state = result['state']
        self.assertEqual(state['writer'], 'source')
        self.assertEqual(state['sourceRecovery'], 'retained')
        self.assertIsNone(state['pendingEffect'])
        self.assertNotIn('commit', state['verification'])
        self.assertEqual(result['stopped'], {'writer': writer, 'turns': count,
                         'revision': state['revision'], 'settled': False})
        turns = [state['intake'], *state.get('intakeSupplements', [])]
        self.assertEqual(len(turns), count)
        last = turns[-1]
        binding = last['coldBinding' if count == 1 else 'supplementBinding']
        receipt = binding['receipt']
        self.assertEqual(receipt['requestRef'], state['lastNativeReceipt']['request']['requestRef'])
        self.assertEqual(receipt['turnId'], state['lastNativeReceipt']['response']['turn']['id'])
        self.assertEqual(receipt['inputSha256'], last['events'][0]['inputSha256'])
        self.assertEqual(last['terminal'], 'completed')
        self.assertTrue(last['output'])

    def test_source_stop_after_intake_receipt_preserves_review_without_replay(self):
        for mode, count, code in [('transition-after-intake-revision', 1, 'SOURCE_BASIS_CHANGED'),
                                  ('transition-after-supplement-pause', 2, 'SOURCE_PAUSED'),
                                  ('cancel-after-intake', 1, 'CANCELLED')]:
            with self.subTest(mode=mode):
                result = self.run_scenario(mode)
                self.assertEqual(result['error']['code'], code)
                self.assertEqual(result['state']['phase'], 'cancelled-held' if code == 'CANCELLED' else 'held')
                self.assertEqual([r['method'] for r in result['calls']], ['thread/start'] + ['turn/start'] * count)
                self.assertEqual((result['closeCount'], result['settlements']), (1, 0))
                self.assert_intake_receipt(result, count, 'external-root')

    def stop_wire(self, work, mode, stop_at):
        log = work / 'wire.jsonl'
        completed = owned_run(
            ['node', '-e', WIRE_SCENARIO, str(MODULE), str(RECORDER),
             str(work / 'recorder.sqlite'), str(HOST), str(log), mode, stop_at],
            cwd=work, text=True, encoding='utf-8', timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result['error']['code'], 'SOURCE_BASIS_CHANGED')
        self.assertTrue(result['rawClosed']['closed'])
        self.assertFalse((work / 'review.json').exists())
        count = 2 if mode == 'receipt-supplement' else 1
        methods = [json.loads(row)['method'] for row in log.read_text(encoding='utf-8').splitlines()]
        self.assertEqual(methods.count('turn/start'), count)
        self.assertNotIn('thread/resume', methods)
        self.assertEqual(result['state']['phase'], 'held')
        self.assertEqual(result['state']['writer'], 'source')
        return result

    def test_source_stops_before_consuming_a_buffered_read_only_receipt(self):
        for count, purpose in enumerate(('intake', 'supplement'), 1):
            for window in ('after-turn/start', purpose):
                with self.subTest(purpose=purpose, window=window), tempfile.TemporaryDirectory() as folder:
                    result = self.stop_wire(Path(folder), 'receipt-' + purpose, window)
                    self.assert_intake_receipt(result, count, 'source')
                    self.assertEqual(result['state']['nativeClosed']['receiverCheck'], 'unchanged')

    def test_source_pause_cannot_dispose_of_a_buffered_owner_request(self):
        with tempfile.TemporaryDirectory() as folder:
            result = self.stop_wire(Path(folder), 'receipt-owner', 'after-turn/start')
            self.assertIsNotNone(result['state']['pendingEffect'])
            self.assertNotIn('intake', result['state'])
            self.assertEqual(result['rawClosed']['receiverCheck'], 'changed')

    def test_early_source_stop_never_infers_a_terminal_from_acknowledgement(self):
        with tempfile.TemporaryDirectory() as folder:
            result = self.stop_wire(Path(folder), 'receipt-unfinished', 'after-turn/start')
            self.assertIsNotNone(result['state']['pendingEffect'])
            self.assertNotIn('intake', result['state'])
            self.assertIn('failure', result['stopped'])

    def test_source_revision_cannot_mask_a_conflicting_receiver_terminal(self):
        for view in ('summary', 'full'):
            for change in ('reply', 'id', 'effect', 'same'):
                mode = f'replacement-terminal-{view}-{change}-1'
                with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                    result = self.stop_wire(Path(folder), mode, 'after-intake')
                    conflict = change != 'same'
                    self.assertEqual(result['state']['nativeClosed']['receiverCheck'],
                                     'changed' if conflict else 'unchanged')
                    self.assertEqual(result['ownership']['reservedCheckpointOutputs'],
                                     ['review.json'] if conflict else [])
                    self.assertEqual(result['reservations'], ['SCOPE_BUSY' if conflict else True, True])
                    self.assert_intake_receipt(result, 1, 'source')
                    if conflict:
                        self.assertNotEqual(result['state']['intake']['terminalItems'][-1],
                                            result['state']['intake']['events'][-1]['itemSha256'])

    def test_owned_runner_returns_received_terminal_before_rechecking_source(self):
        for count, purpose in enumerate(('intake', 'supplement'), 1):
            with self.subTest(purpose=purpose), tempfile.TemporaryDirectory() as folder:
                work, log = Path(folder), Path(folder) / 'wire.jsonl'
                completed = owned_run(
                    ['node', '-e', WIRE_SCENARIO, str(MODULE), str(RECORDER),
                     str(work / 'recorder.sqlite'), str(HOST), str(log), 'receipt-' + purpose],
                    cwd=work, text=True, encoding='utf-8', timeout=30)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                result = json.loads(completed.stdout)
                self.assertEqual(result['error']['code'], 'SOURCE_BASIS_CHANGED')
                self.assertEqual(result['state']['phase'], 'held')
                self.assertEqual(result['rawClosed']['receiverCheck'], 'unchanged')
                methods = [json.loads(row)['method'] for row in log.read_text(encoding='utf-8').splitlines()]
                self.assertEqual(methods.count('turn/start'), count)
                self.assertNotIn('thread/resume', methods)
                self.assert_intake_receipt(result, count, 'source')

    def test_source_correction_while_switching_processes_never_dispatches_work(self):
        for window, starts in (('closing', 1), ('opening', 2), ('resume', 2)):
            for change in ('pause', 'revision', 'protected'):
                with self.subTest(window=window, change=change):
                    result = self.run_scenario(f'transition-{window}-{change}')
                    code = 'SOURCE_PAUSED' if change == 'pause' else 'SOURCE_BASIS_CHANGED'
                    assert_fields(self, result, {'error.code': code, 'state.phase': 'held',
                        'state.writer': 'source', 'state.priorNative.closure.closed': True,
                        'state.sourceRecovery': 'retained', 'closed': True})
                    methods = [row['method'] for row in result['calls']]
                    self.assertEqual(methods.count('turn/start'), 1)
                    self.assertEqual(methods.count('thread/resume'), int(window == 'resume'))
                    self.assertEqual(result['factoryCount'], starts)
                    self.assertEqual(result['closeCount'], starts)
                    self.assertEqual(result['stopped'], {'writer': 'external-root', 'turns': 1,
                        'revision': result['state']['revision'], 'settled': False})
                    if window == 'resume':
                        self.assertEqual(result['state']['writePolicy']['resumeRequest'],
                                         result['state']['lastNativeReceipt']['request']['requestRef'])

    def test_unknown_resume_outcome_stays_pending_without_dispatch_or_retry(self):
        result = self.run_scenario('transition-resume-lost')
        assert_fields(self, result, {'error.code': 'ACK_LOST', 'state.writer': 'source',
                      'state.pendingEffect.method': 'thread/resume',
                      'stopped.failure': 'EXTERNAL_TARGET_NOT_SETTLEABLE'})
        self.assertEqual(sum(row['method'] == 'turn/start' for row in result['calls']), 1)
        self.assertNotIn('writePolicy', result['state'])

    def test_cancel_during_old_peer_close_does_not_start_replacement(self):
        result = self.run_scenario('cancel-write-transition')
        assert_fields(self, result, {'error.code': 'CANCELLED', 'factoryCount': 1})
        self.assertEqual(sum(row['method']=='turn/start' for row in result['calls']), 1)
        state = result['state']
        assert_fields(self, state, {'phase': 'cancelled-held', 'writer': 'source'})
        self.assertTrue(state['nativeClosed']['closed'])
        self.assertEqual(state['priorNative']['closure'], state['nativeClosed'])
        self.assertIsNone(state['lateNativeClosed'])
        self.assertEqual(result['stopped'], {'writer': 'external-root', 'turns': 1,
                                              'revision': state['revision'], 'settled': False})

    def test_owned_start_preabort_and_racing_failure_keep_separate_evidence(self):
        script = r'''
const fs=require('node:fs'),vm=require('node:vm'),{createRequire}=require('node:module');
const file=process.argv[1],base=createRequire(file),cp=require('node:child_process'),spawn=cp.spawn;
let spawns=0,controller,closures=0;
const box={module:{exports:{}},require(name){
 if(name==='node:child_process')return {...cp,spawn(...args){spawns++;return spawn(...args);}};
 if(name==='./codex-connection.cjs')return {createOwnedAppServerConnection:()=>({
  close(){closures++;},transport:{request(){
   const failure=Object.assign(Error('fixed protocol failure before abort'),{code:'FIXTURE_PROTOCOL_FAILURE',
    rpcRequest:{connectionId:'fixture',hostVersion:'fixture',requestId:'r1',method:'initialize'}});
   const rejected=Promise.reject(failure);controller.abort(Object.assign(Error('stop'),{code:'CANCELLED'}));return rejected;
  }}})};
 return base(name);},process,Buffer,TextDecoder,AbortSignal,AbortController,setTimeout,clearTimeout};
vm.runInNewContext(fs.readFileSync(file,'utf8'),box,{filename:file});
const start=box.module.exports.createOwnedNativeRunner;
const options={executable:process.execPath,cwd:process.cwd(),hostVersion:'fixture',deadlineMs:Date.now()+5000,
 args:['-e',"require('node:readline').createInterface({input:process.stdin})"],cleanupTimeoutMs:500};
(async()=>{
 const early=new AbortController();early.abort(Object.assign(Error('expired'),{code:'DEADLINE_EXCEEDED'}));
 let preabort,invalid,failure;
 try{await start({...options,signal:early.signal});}catch(e){preabort=e.code;}
 try{await start({...options,signal:{aborted:false}});}catch(e){invalid=e.code;}
 const before=spawns;controller=new AbortController();
 try{await start({...options,signal:controller.signal});}catch(e){failure={code:e.code,prior:e.startupFailure,process:e.processState};}
 console.log(JSON.stringify({preabort,invalid,before,spawns,closures,failure}));
})().catch(e=>{console.error(e);process.exitCode=1});
'''
        result = owned_run(['node', '-e', script, str(MODULE)], cwd=ROOT,
                           text=True, encoding='utf-8', timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        observed = json.loads(result.stdout)
        assert_fields(self, observed, {
            'preabort': 'DEADLINE_EXCEEDED', 'invalid': 'INVALID_START_SIGNAL', 'before': 0, 'spawns': 1,
        })
        self.assertGreaterEqual(observed['closures'], 1)
        assert_fields(self, observed, {
            'failure.code': 'CANCELLED', 'failure.prior.code': 'FIXTURE_PROTOCOL_FAILURE',
            'failure.prior.request.method': 'initialize',
        })
        self.assertTrue(observed['failure']['process']['closed'])
        self.assertFalse(observed['failure']['process']['forced'])

    def test_late_input_after_release_holds_without_false_completion(self):
        result = self.run_scenario("late-input")
        assert_fields(self, result, {
            'error.code': 'SOURCE_BASIS_CHANGED', 'state.release.kind': 'cooperative-duty-release',
            'state.phase': 'held', 'state.writer': 'target',
        })
        self.assertTrue(result["state"]["pendingEffect"])

    def test_stale_lease_and_missing_native_request_anchor_are_not_accepted(self):
        for mode, code in [("stale-lease", "SCOPE_CHANGED"),
                           ("missing-request-ref", "NATIVE_REQUEST_REFERENCE_MISSING")]:
            with self.subTest(mode=mode):
                result = self.run_scenario(mode)
                self.assertEqual(result["error"]["code"], code)
                self.assertTrue(result["closed"])

    def test_shared_parent_identity_is_rejected_before_native_start(self):
        result = self.run_scenario("shared-source")
        assert_fields(self, result, {'error.code': 'SOURCE_SHARED_PARENT_IDENTITY', 'calls': []})

    def test_busy_target_cannot_settle_as_complete(self):
        result = self.run_scenario("target-busy")
        assert_fields(self, result, {'error.code': 'TARGET_NOT_IDLE', 'state.phase': 'held'})
        self.assertTrue(result["closed"])

    def test_idle_operation_expires_and_late_factory_is_reclaimed(self):
        for mode in ["idle-deadline", "late-factory"]:
            with self.subTest(mode=mode):
                result = self.run_scenario(mode)
                self.assertEqual(result["error"]["code"], "DEADLINE_EXCEEDED")
                self.assertTrue(result["closed"])
                self.assertEqual(result["state"]["phase"], "held")
                self.assertFalse(result["state"]["nativeStartPending"])
                self.assertTrue(result['factoryStarted'])
                self.assertEqual(result['closeCount'], 1)
                if mode == 'late-factory':
                    self.assertEqual(result['beforeFactoryReturn'], {'closed': False, 'pending': True})
                    self.assertTrue(result['state']['lateNativeClosed']['closed'])
        self.assertEqual(self.run_scenario("late-factory")["calls"], [])

    def test_expiry_before_factory_does_not_report_an_inflight_start(self):
        result = self.run_scenario('before-factory')
        self.assertEqual(result['error']['code'], 'DEADLINE_EXCEEDED')
        self.assertFalse(result['factoryStarted'])
        self.assertEqual(result['closeCount'], 0)
        self.assertFalse(result['state']['nativeStartPending'])
        self.assertEqual(result['calls'], [])

    def test_factory_return_after_deadline_is_closed_without_dispatch(self):
        result = self.run_scenario('factory-clock-expired')
        self.assertEqual(result['error']['code'], 'NATIVE_START_EXPIRED')
        self.assertTrue(result['factoryStarted'])
        self.assertEqual(result['closeCount'], 1)
        self.assertTrue(result['state']['lateNativeClosed']['closed'])
        self.assertFalse(result['state']['nativeStartPending'])
        self.assertEqual(result['calls'], [])

    def check_receiver(self, view, change, n, *, replace=False, accepted=False,
                       error="TARGET_BASIS_CHANGED", reopen=False):
        prefix = "received" if view == "history" else f"terminal-{view}"
        mode = ("replacement-" if replace else "") + f"{prefix}-{change}-{n}"
        with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            log = work / "wire.jsonl"
            completed = owned_run(
                ["node", "-e", WIRE_SCENARIO, str(MODULE), str(RECORDER),
                 str(work / "recorder.sqlite"), str(HOST), str(log), mode],
                cwd=work, text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            methods = [json.loads(line)["method"] for line in log.read_text(encoding="utf-8").splitlines()]
            self.assertTrue(result["rawClosed"]["closed"])
            self.assertEqual("thread/turns/list" in methods, view == "summary")
            turns = 3 if accepted else n
            output = work / "review.json"
            self.assertEqual(output.exists(), replace and turns > 1)
            if output.exists():
                self.assertEqual(json.loads(output.read_bytes()), {"fixture": True, "turn": turns})
            self.assertEqual(methods.count("thread/resume"), int(replace and turns > 1))
            self.assertEqual(methods.count("turn/start"), turns)
            self.assertEqual(result["state"]["writer"], "source" if turns == 1 else "target")
            self.assertEqual("release" in result["state"], turns == 3)
            if accepted:
                self.assertIsNone(result["error"])
                self.assertEqual(result["state"]["phase"], "completed")
            else:
                self.assertIsNotNone(result["error"])
                self.assertEqual(result["error"]["code"], error)
                self.assertEqual(result["state"]["phase"], "held")
                if error == "TARGET_INPUT_UNVERIFIED":
                    self.assertEqual(result["rawClosed"]["receiverCheck"], "changed")
                    self.assertTrue(result["state"]["pendingEffect"]["effectsUnreviewed"])
                    self.assertEqual(result["state"]["stoppedTurn"]["terminal"], "completed")
            if reopen:
                self.assertEqual(result["rawClosed"]["receiverCheck"], "changed")
                # A changed input holds every phase. Only a terminal clears
                # the pending turn. Unfinished intake has no verified receiver.
                if change == "unfinished":
                    self.assertEqual(result["state"]["pendingEffect"], {
                        "kind": "native-turn", "threadId": "wire-target", "turnId": f"wire-turn-{n}",
                        "purpose": ("intake", "first-continuation", "post-release")[n - 1]})
                else:
                    self.assertIsNone(result["state"]["pendingEffect"])
                if change == "unfinished" and n == 1:
                    self.assertEqual(result["stopped"], {"failure": "EXTERNAL_TARGET_NOT_SETTLEABLE"})
                else:
                    self.assertEqual(result["stopped"], {
                        "writer": "source" if n == 1 else "wire-target",
                        "turns": n, "revision": result["state"]["revision"], "settled": False})

    def test_explicit_failure_on_start_cannot_be_replaced_by_later_success(self):
        for n in (1, 2):
            for change in ('ackfailed', 'ackactive', 'ackcomplete'):
                self.check_receiver('full', change, n, replace=True, accepted=change != 'ackfailed')

    def test_same_turn_notice_outlives_stale_history_and_terminal(self):
        for change in ("steer", "newid", "raw", "repeat"):
            for n in (1, 2, 3):
                self.check_receiver("summary", change, n, replace=True, reopen=True)
        for change in ("echo", "echoskill", "other"):
            for n in (1, 2, 3):
                self.check_receiver("summary", change, n, replace=True, accepted=True)
        for change in ("partial", "revised"):
            self.check_receiver("summary", change, 2, replace=True, reopen=True)

    def test_steer_while_waiting_for_terminal_keeps_the_pending_turn(self):
        for n in (1, 2, 3):
            self.check_receiver("full", "unfinished", n, replace=True, reopen=True)

    def test_created_target_is_recoverable_when_source_stops_before_review(self):
        for mode, code in (("changed-after-create", "SOURCE_BASIS_CHANGED"),
                           ("cancel-after-create", "CANCELLED")):
            with self.subTest(mode=mode):
                result = self.run_scenario(mode)
                state = result["state"]
                self.assertEqual(result["error"]["code"], code)
                self.assertEqual(state["target"], {"threadId": "fresh-target"})
                self.assertIsNone(state["pendingEffect"])
                self.assertEqual(state["failure"]["priorPhase"], "target-created")
                self.assertEqual(result["stopped"], {"writer": "external-root", "turns": 0,
                    "revision": state["revision"], "settled": False})
                self.assertEqual([row["method"] for row in result["calls"]], ["thread/start"])
        result = self.run_scenario("unknown-after-create")
        self.assertEqual(result["error"]["code"], "SOURCE_BASIS_CHANGED")
        self.assertIsNone(result["state"]["target"])
        self.assertTrue(result["state"]["pendingEffect"]["identityUnknown"])
        self.assertEqual(result["stopped"]["failure"], "EXTERNAL_STOPPED_NOT_APPLICABLE")

    def test_receiver_notices_survive_a_simultaneous_source_revision(self):
        for point in ('created', 'connected', 'resumed'):
            for when in ('early', 'close'):
                for actor in ('target', 'other'):
                    mode = f'replacement-revise-{point}-{when}-{actor}'
                    with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                        work = Path(folder)
                        log = work / 'wire.jsonl'
                        completed = owned_run(
                            ['node', '-e', WIRE_SCENARIO, str(MODULE), str(RECORDER),
                             str(work / 'recorder.sqlite'), str(HOST), str(log), mode],
                            cwd=work, text=True, encoding='utf-8', timeout=30)
                        self.assertEqual(completed.returncode, 0, completed.stderr)
                        result = json.loads(completed.stdout)
                        state, owner = result['state'], result['ownership']
                        self.assertEqual(state['writer'], 'source')
                        self.assertEqual(state['target']['threadId'], 'wire-target')
                        self.assertEqual(state['turnStarts'], int(point != 'created'))
                        self.assertEqual(result['error']['code'], 'SOURCE_BASIS_CHANGED')
                        self.assertEqual(result['stopped']['settled'], False)
                        self.assertEqual(state['nativeClosed'].get('receiverCheck'),
                                         'changed' if actor == 'target' else 'unchanged')
                        self.assertEqual(owner['reservedCheckpointOutputs'], ['review.json'] if actor == 'target' else [])
                        self.assertEqual(result['reservations'], ['SCOPE_BUSY' if actor == 'target' else True, True])
                        self.assertFalse((work / 'review.json').exists())

    def test_close_checks_last_output_before_replacement_or_settlement(self):
        for closing in ("replacement-intakeclose", "replacement-finalclose", "finalclose"):
            for tail in ("target", "other", "partial"):
                with self.subTest(closing=closing, tail=tail), tempfile.TemporaryDirectory() as directory:
                    work = Path(directory)
                    log = work / "wire.jsonl"
                    completed = owned_run(
                        ["node", "-e", WIRE_SCENARIO, str(MODULE), str(RECORDER),
                         str(work / "recorder.sqlite"), str(HOST), str(log), f"{closing}-{tail}"],
                        cwd=work, text=True, encoding="utf-8", timeout=30,
                    )
                    self.assertEqual(completed.returncode, 0, completed.stderr)
                    result = json.loads(completed.stdout)
                    state = result["state"]
                    methods = [json.loads(line)["method"] for line in log.read_text(encoding="utf-8").splitlines()]
                    stopped_early = closing.endswith("intakeclose") and tail != "other"
                    writing = closing.startswith("replacement-") and not stopped_early
                    self.assertEqual(methods.count("turn/start"), 1 if stopped_early else 3)
                    self.assertEqual(methods.count("initialize"), 1 + int(writing))
                    self.assertEqual(methods.count("thread/resume"), int(writing))
                    self.assertEqual((work / "review.json").exists(), writing)
                    self.assertTrue(result["rawClosed"]["closed"])
                    if tail == "other":
                        self.assertIsNone(result["error"])
                        self.assertTrue(state["settled"])
                    else:
                        self.assertEqual(state["phase"], "held")
                        self.assertEqual(result["error"]["code"],
                                         "TARGET_BASIS_CHANGED" if tail == "target" else "TARGET_CLOSE_UNVERIFIED")
                        self.assertEqual(state["nativeClosed"]["receiverCheck"],
                                         "changed" if tail == "target" else "unverified")
                        self.assertNotIn("closed", state["verification"])
                        self.assertEqual(result["stopped"], {"writer": "source" if stopped_early else "wire-target",
                            "turns": 1 if stopped_early else 3, "revision": state["revision"], "settled": False})

    def test_receiver_agreement_cannot_add_fields_to_the_original_request(self):
        for replace in (False, True):
            for n in (1, 2, 3):
                self.check_receiver("full", "alltext", n, replace=replace, error="TARGET_INPUT_UNVERIFIED")
            self.check_receiver("full", "allskill", 2, replace=replace, error="TARGET_INPUT_UNVERIFIED")
            self.check_receiver("full", "skill", 2, replace=replace, accepted=True)

    def test_reviewed_receiver_output_and_effects_must_match_the_completed_items(self):
        for n in range(1, 4):
            for change in ("reply", "id", "effect"):
                self.check_receiver("history", change, n)

    def test_conflicting_terminal_cannot_transfer_write_or_settle(self):
        for view in ("summary", "full"):
            self.check_receiver(view, "same", 1, replace=True, accepted=True)
            self.check_receiver(view, "order", 1)
            for n in range(1, 4):
                for change in ("reply", "id", "effect"):
                    self.check_receiver(view, change, n, replace=True)
        self.check_receiver("summary", "reply", 1)
        for change in ("omission", "extra", "mixed"):
            self.check_receiver("full", change, 1)

    def test_empty_text_elements_in_event_history_or_terminal_are_equivalent(self):
        for change in ("camel", "history", "empty"):
            self.check_receiver("full", change, 1, replace=True, accepted=True)
        self.check_receiver("summary", "camel", 2, accepted=True)

    def test_receiver_only_normalizes_empty_annotations_on_user_text(self):
        script = r"""
const assert = require('node:assert/strict');
const {nativeInput, receiverItemDigest} = require(process.argv[1]);
const message = fields => ({type:'userMessage', id:'input', content:[{type:'text', text:'one', ...fields}]});
const input = item => nativeInput({items:[item]});
const digest = fields => receiverItemDigest(message(fields));
for (const fields of [{text_elements:[]}, {textElements:[]}, {text_elements:[], textElements:[]}]) {
  assert.equal(input(message(fields)), 'one');
  assert.equal(digest(fields), digest({}));
}
for (const fields of [{text_elements:[{}]}, {textElements:[{}]}, {textElements:null}, {textElements:{}},
    {textElements:[], text_elements:[{}]}, {extra:[], textElements:[]}]) {
  assert.equal(input(message(fields)), null);
  assert.notEqual(digest(fields), digest({}));
}
assert.notEqual(digest({type:'skill', textElements:[]}), digest({type:'skill'}));
const reply = fields => receiverItemDigest({...message(fields), type:'agentMessage'});
assert.notEqual(reply({textElements:[]}), reply({}));
assert.equal(input({...message({}), content:[...message({}).content, ...message({}).content]}), null);
"""
        with tempfile.TemporaryDirectory() as directory:
            result = owned_run(["node", "-e", script, str(MODULE.with_name("carrier-handoff.cjs"))],
                               cwd=directory, text=True, encoding="utf-8", timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_replacement_connection_keeps_changes_from_open_through_resume(self):
        for point in ("initialize", "requirements", "resume"):
            for thread in ("target", "other"):
                with self.subTest(point=point, thread=thread), tempfile.TemporaryDirectory() as directory:
                    work = Path(directory)
                    log = work / "wire.jsonl"
                    completed = owned_run(
                        ["node", "-e", WIRE_SCENARIO, str(MODULE), str(RECORDER),
                         str(work / "recorder.sqlite"), str(HOST), str(log), f"replacement-{point}-{thread}"],
                        cwd=work, text=True, encoding="utf-8", timeout=30,
                    )
                    self.assertEqual(completed.returncode, 0, completed.stderr)
                    result = json.loads(completed.stdout)
                    methods = [json.loads(line)["method"] for line in log.read_text(encoding='utf-8').splitlines()]
                    self.assertTrue(result["rawClosed"]["closed"])
                    if thread == "target":
                        self.assertEqual(result["state"]["phase"], "held")
                        self.assertEqual(result["error"]["code"], "TARGET_BASIS_CHANGED")
                        self.assertEqual(methods.count("thread/resume"), int(point == "resume"))
                        self.assertEqual(methods.count("turn/start"), 1)
                        self.assertFalse((work / "review.json").exists())
                        self.assertEqual(result["stopped"], {"writer": "source", "turns": 1,
                            "revision": result["state"]["revision"], "settled": False})
                    else:
                        self.assertIsNone(result["error"], result["error"])
                        self.assertEqual(result["state"]["phase"], "completed")
                        self.assertEqual(methods.count("turn/start"), 3)
                        self.assertTrue((work / "review.json").is_file())

    def test_native_owner_uses_real_stdio_frames_preserves_utf8_and_closes(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "wire.jsonl"
            completed = owned_run(
                ["node", "-e", WIRE_SCENARIO, str(MODULE), str(RECORDER),
                 str(Path(directory) / "recorder.sqlite"), str(HOST), str(log), "normal"],
                cwd=ROOT, text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertIsNone(result["error"], result)
            self.assertEqual(result["state"]["postReleaseTurn"]["output"], "固定协议测试：未调用模型。")
            self.assertTrue(result["rawClosed"]["closed"])
            self.assertFalse(result["rawClosed"]["forced"])
            requests = [json.loads(line) for line in log.read_text(encoding='utf-8').splitlines()]
            turns = [x for x in requests if x["method"] == "turn/start"]
            self.assertEqual(len(turns), 3)
            receipt = result["state"]["postReleaseTurn"]["receipt"]
            assert_fields(self, receipt, {
                'threadId': turns[-1]['threadId'], 'turnId': 'wire-turn-3', 'itemId': 'user-item-3',
            })
            sent = json.dumps(turns[-1]["params"]["input"], separators=(",", ":")).encode()
            self.assertEqual(receipt["inputSha256"], hashlib.sha256(sent).hexdigest())
            self.assertFalse(any(x["threadId"] == "source" for x in requests))

    def test_forced_exit_is_retained_and_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as directory:
            completed = owned_run(
                ["node", "-e", WIRE_SCENARIO, str(MODULE), str(RECORDER),
                 str(Path(directory) / "recorder.sqlite"), str(HOST),
                 str(Path(directory) / "wire.jsonl"), "hang-on-eof"],
                cwd=ROOT, text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            assert_fields(self, result, {'error.code': 'NATIVE_CLOSE_UNVERIFIED', 'state.phase': 'held'})
            self.assertFalse(result["rawClosed"]["closed"])
            self.assertTrue(result["rawClosed"]["primaryProcessClosed"], result)
            self.assertTrue(result["rawClosed"]["forced"], result)
            if os.name == "nt":
                self.assertEqual(completed.fixture_resources["activeProcesses"], 0,
                                 (result, completed.fixture_resources))

    def test_incomplete_forced_stop_stays_held_before_fixture_cleanup(self):
        script = r"""
const cp=require('node:child_process');
cp.spawnSync=()=>({status:null,error:{code:'ETIMEDOUT'}});
const originalKill=process.kill;
process.kill=(pid,signal)=>{if(pid<0)throw Object.assign(Error('fixture'),{code:'ESRCH'});
 return originalKill(pid,signal);};
""" + WIRE_SCENARIO.replace('cleanupTimeoutMs:5000', 'cleanupTimeoutMs:100')
        with tempfile.TemporaryDirectory() as directory:
            completed = owned_run(['node', '-e', script, str(MODULE), str(RECORDER),
                str(Path(directory)/'recorder.sqlite'), str(HOST),
                str(Path(directory)/'wire.jsonl'), 'hang-on-eof'],
                cwd=ROOT, text=True, encoding='utf-8', timeout=30)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result['error']['code'], 'NATIVE_CLOSE_UNVERIFIED', result)
            self.assertEqual(result['state']['phase'], 'held', result)
            self.assertFalse(result['rawClosed']['primaryProcessClosed'], result)
            self.assertFalse(result['rawClosed']['closed'], result)
            self.assertTrue(result['rawClosed']['recoveryRequired'], result)
            self.assertEqual(result['rawClosed']['terminationError'],
                             'ETIMEDOUT' if os.name == 'nt' else 'ESRCH', result)

    def test_forced_cleanup_reclaims_exact_owned_descendant(self):
        self.check_owned_descendant('owned-tree')

    def test_exited_launcher_is_never_signalled_by_stale_pid(self):
        self.check_owned_descendant('exited-parent')

    def check_owned_descendant(self, mode):
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / 'wire.jsonl'
            owner = owned_process(["node", "-e", WIRE_SCENARIO, str(MODULE), str(RECORDER),
                str(Path(directory)/'recorder.sqlite'), str(HOST), str(log), mode],
                cwd=ROOT, text=True, encoding='utf-8', stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            with owner as process:
                handle = None
                try:
                    end = time.monotonic()+5
                    child_file = Path(str(log)+'.child')
                    while not child_file.exists() and time.monotonic() < end:
                        time.sleep(0.01)
                    self.assertTrue(child_file.exists())
                    # Retain the handle while the known child is live. Cleanup never
                    # uses a PID that could have been recycled after the observation.
                    handle = kernel.OpenProcess(0x00100001, False, int(child_file.read_text()))
                    self.assertTrue(handle)
                    output, error = process.communicate(timeout=25)
                    self.assertEqual(process.returncode, 0, error)
                    result = json.loads(output)
                    observed = kernel.WaitForSingleObject(handle, 1000)
                    self.assertEqual(result['error']['code'], 'NATIVE_CLOSE_UNVERIFIED')
                    self.assertFalse(result['rawClosed']['closed'])
                    self.assertTrue(result['rawClosed']['exitObserved'])
                    if mode == 'owned-tree':
                        self.assertEqual(observed, 0, 'owned descendant survived forced cleanup')
                        self.assertEqual(result['rawClosed']['terminationAttempt'], 'owned-pid-tree')
                    else:
                        self.assertEqual(observed, 258, 'fixture descendant should remain held for exact-handle cleanup')
                        self.assertIsNone(result['rawClosed']['terminationAttempt'])
                        self.assertFalse(result['rawClosed']['closeObserved'])
                        self.assertEqual(result['rawClosed']['descendantVerification'], 'unknown-launcher-exited-with-open-pipes')
                finally:
                    if handle:
                        try:
                            if kernel.WaitForSingleObject(handle, 0) != 0:
                                self.assertTrue(kernel.TerminateProcess(handle, 1), 'fixture exact-handle cleanup failed')
                                self.assertEqual(kernel.WaitForSingleObject(handle, 1000), 0,
                                                 'fixture descendant exit remained unverified')
                        finally:
                            kernel.CloseHandle(handle)



@unittest.skipUnless(shutil.which("node"), "Node required")
class ConditionalHandoffTests(NativeStateMcpFixture, unittest.TestCase):
    def conditional_plan(self, extra=5000):
        contract = self.execution_contract()
        check = self.current_assessment()
        check['estimates']['anticipatedInputTokens'] = extra
        return dict(contract, contextAssessment=check, inPlaceRecovery='insufficient')

    def test_conditional_preparation_keeps_the_reviewed_skill_batch_on_the_first_work_turn(self):
        plan = self.conditional_plan()
        fixture, requests, _ = self.execution_skill_batch()
        _, _, _, call = self.start_execution_wire(capability_cli=fixture)
        reply = call('prepare-if-needed', **plan, skillRequests=requests)
        self.assert_mcp_success(reply)
        op = reply['structuredContent']['operationId']
        for stage in ('prepare', 'target-created'):
            self.execution_accept(call, op, stage)
        self.execution_at_phase(call, op, 'awaiting-intake-review')
        self.assert_mcp_success(call('commit', operationId=op))
        self.execution_accept(call, op, 'commit')
        self.execution_at_phase(call, op, 'awaiting-release-review')
        turns = [r['params']['input'] for r in self.execution_wire() if r['method']=='turn/start']
        self.assertEqual([item['type'] for item in turns[0]], ['text', 'text'])
        self.assertEqual([item for item in turns[1] if item['type']=='skill'], [
            {'type':'skill', 'name':r['selection']['name'], 'path':r['selection']['path']} for r in requests])
        self.assert_mcp_success(call('cancel', operationId=op, reason='Skill batch verified.'))

    def test_conditional_execution_leaves_fitting_unknown_or_recoverable_work_here(self):
        plan = self.conditional_plan()
        _, responses, send, call = self.start_execution_wire()
        request = send('tools/list', {})
        reply = responses.get(timeout=5)
        self.assertEqual(reply['id'], request)
        tools = {t['name']: t['inputSchema']['properties'] for t in reply['result']['tools']}
        schema = tools['coordinate_task_execution']
        self.assertIn('prepare-if-needed', schema['action']['enum'])
        self.assertIn('prepare-if-needed', schema['skillRequests']['description'])
        # A schema-wide default would inject a foreign field into other actions.
        self.assertIn('by default', schema['waitForWindow']['description'])
        self.assertNotIn('default', schema['waitForWindow'])
        self.assertEqual(schema['contextAssessment'], tools['inspect_task_state']['contextAssessment'])
        self.assertEqual(schema['contextMaxAgeMs'], tools['inspect_task_state']['contextMaxAgeMs'])
        self.assertIn('insufficient', schema['inPlaceRecovery']['enum'])
        before = self.state_snapshot()
        for recovery, extra, changes, decision in (
            ('insufficient', 4999, {}, 'continue-bounded'),
            ('sufficient', 5000, {}, 'prepare-handoff'),
            ('unknown', 5001, {}, 'prepare-handoff'),
            ('insufficient', 5000, {'validUntilMs': 0}, 'reassess'),
            ('insufficient', 5000, {'contextGeneration': '0'*64}, 'reassess'),
            ('insufficient', 5000, {'integrity': 'unknown'}, 'unknown'),
        ):
            with self.subTest(recovery=recovery, extra=extra, changes=changes):
                candidate = deepcopy(plan)
                candidate['inPlaceRecovery'] = recovery
                candidate['contextAssessment']['estimates']['anticipatedInputTokens'] = extra
                candidate['contextAssessment'].update(changes)
                reply = call('prepare-if-needed', **candidate)
                self.assert_mcp_success(reply)
                result = reply['structuredContent']
                assert_fields(self, result, {'phase':'not-started', 'inPlaceRecovery':recovery,
                    'contextAssessment.decision':decision, 'contextAssessment.sourceReleaseAllowed':False})
                self.assertNotIn('operationId', result)
                self.assert_unchanged(before)
                self.assert_no_native_wire()
        self.assertFalse(list(self.state.rglob('carrier.sqlite')))

    def test_conditional_execution_needs_scoped_forecast_and_original_quiescence(self):
        plan = self.conditional_plan(5001)
        _, _, _, call = self.start_execution_wire()
        check = plan['contextAssessment']
        before = self.state_snapshot()
        for fields in ({'contextAssessment': None}, {'inPlaceRecovery': None}, {'inPlaceRecovery': True},
                       {'contextMaxAgeMs': 0}, {'contextMaxAgeMs': '30000'},
                       {'contextAssessment': dict(check, contextGeneration=[check['contextGeneration']])},
                       {'contextAssessment': dict(check, turnId='forged')},
                       {'contextAssessment': dict(check, epoch='other')},
                       {'contextAssessment': dict(check, expectedRevision=0)},
                       {'contextAssessment': dict(check, estimates=dict(check['estimates'], anticipatedInputTokens=-1))},
                        {'quiescenceSourceRef':'unknown'}, {'authoritySourceRef':''}, {'waitForWindow':1}):
            with self.subTest(fields=list(fields)):
                self.assertTrue(call('prepare-if-needed', **{**plan, **fields})['isError'])
        self.assertTrue(call('prepare', **plan)['isError'])
        self.assertTrue(call('prepare-if-needed', **{k:v for k,v in plan.items() if k!='inPlaceRecovery'})['isError'])
        self.assert_unchanged(before)
        self.assert_no_native_wire()
        self.assertFalse(list(self.state.rglob('carrier.sqlite')))

    def test_conditional_execution_exact_boundary_uses_review_and_one_successor(self):
        plan = self.conditional_plan()
        _, _, _, call = self.start_execution_wire()
        reply = call('prepare-if-needed', **plan)
        self.assert_mcp_success(reply)
        op = reply['structuredContent']['operationId']
        review = self.wait_for_execution_review(call, op, stage='prepare')['reviewRequest']
        evidence = self.execution_evidence(call, op, review['observationSha256'], maxChars=16000)
        assert_fields(self, evidence, {'forecast.inPlaceRecovery':'insufficient',
            'forecast.input':plan['contextAssessment'], 'forecast.result.decision':'prepare-handoff',
            'forecast.result.remainingAfterReserves':6000, 'forecast.result.sourceReleaseAllowed':False})
        self.assert_no_native_wire()
        for stage in ('prepare', 'target-created'):
            self.execution_accept(call, op, stage)
        for action, phase in [('commit','awaiting-intake-review'), ('release','awaiting-release-review')]:
            self.execution_at_phase(call, op, phase)
            self.assert_mcp_success(call(action, operationId=op))
            self.execution_accept(call, op, action)
        for stage in ('result','closed'):
            self.execution_accept(call, op, stage)
        self.assertTrue(self.execution_at_phase(call, op, 'completed')['nativeClosed']['closed'])
        wire = self.execution_wire()
        self.assertEqual(sum(row['method']=='thread/start' for row in wire), 1)
        self.assertEqual(sum(row['method']=='turn/start' for row in wire), 3)
        self.assertNotIn(plan['contextAssessment']['estimates']['sourceRef'], json.dumps(wire))

    def test_conditional_execution_refreshes_capacity_before_starting_the_target(self):
        plan = self.conditional_plan(5001)
        _, _, _, call = self.start_execution_wire()
        reply = call('prepare-if-needed', **plan)
        self.assert_mcp_success(reply)
        op = reply['structuredContent']['operationId']
        review = self.wait_for_execution_review(call, op, stage='prepare')['reviewRequest']
        # The estimate has not expired, and the epoch is unchanged. A later
        # response would already consume the transfer reserve.
        self.append_context_usage(11000)
        self.assertEqual(self.inspect({**self.params, 'arguments': {'cwd':str(self.work),
            'contextAssessment':plan['contextAssessment']}})['value']['contextAssessment']['decision'],
            'preserve-recovery')
        self.execution_review(call, op, review, 'allow', 'independent-review')
        held = self.execution_at_phase(call, op, 'held', 'cancelled-held')
        self.assertEqual(held['writer'], 'source')
        self.assertIsNone(held['target'])
        self.assert_no_native_wire()

    def test_conditional_execution_checks_pressure_before_sending_intake(self):
        plan = self.conditional_plan()
        _, _, _, call = self.start_execution_wire()
        reply = call('prepare-if-needed', **plan)
        self.assert_mcp_success(reply)
        op = reply['structuredContent']['operationId']
        self.execution_accept(call, op, 'prepare')
        waiting = self.wait_for_execution_review(call, op, stage='target-created')
        self.append_context_usage(11000)
        self.execution_review(call, op, waiting['reviewRequest'], 'allow', 'fixture-review')
        held = self.execution_at_phase(call, op, 'held', 'cancelled-held', 'awaiting-intake-review')
        wire = self.execution_wire()
        self.assertEqual(sum(row['method'] == 'thread/start' for row in wire), 1)
        self.assertEqual(sum(row['method'] == 'turn/start' for row in wire), 0)
        self.assertEqual(held['target'], waiting['target'])
        self.assertEqual(held['writer'], 'source')
        self.assertEqual(held['failure'], 'handoff-forecast-changed')
        self.assertTrue(held['nativeClosed']['closed'])
        self.assertIsNotNone(held['reconciliationBasis'])
        self.assert_mcp_success(call('reconcile', operationId=op, epoch=plan['epoch'],
            expectedRevision=plan['expectedRevision'], deadlineMs=int(time.time() * 1000) + 10000,
            **held['reconciliationBasis']))
        self.execution_accept(call, op, 'external-known-stopped')
        settled = self.execution_at_phase(call, op, 'external-source-retained')
        record = self.execution_evidence(call, op, settled['stateEvidence']['evidenceId'], maxChars=16000)
        assert_fields(self, record, {'turnStarts':0, 'writer':'source', 'target':held['target'],
            'reconciliation.originalFailure.code':'handoff-forecast-changed'})
        self.append_context_usage(4000)
        retry = call('prepare-if-needed', **plan)
        self.assert_mcp_success(retry)
        second = retry['structuredContent']['operationId']
        self.assertNotEqual(op, second)
        self.wait_for_execution_review(call, second, stage='prepare')
        self.assert_mcp_success(call('cancel', operationId=second, reason='Scope available, no new work.'))
        self.assertEqual(self.execution_wire(), wire)

    def test_conditional_execution_needs_verified_reserves_despite_byte_pressure(self):
        plan = self.conditional_plan(0)
        transcript = self.rollout_path()
        usage = self.response_usage_record(self.turn_metadata['turn_id'], 4000)
        self.append_rollout(transcript, {'timestamp': utc_stamp(), **usage})
        self.append_context_usage(4000, usage['payload']['usage'])
        remaining = self.inspect()['value']['context']['inputVerificationRemainingBytes']
        width = 512 * 1024
        append_assistant_padding(transcript, remaining // width - 1, width)
        usage = self.response_usage_record(self.turn_metadata['turn_id'], 4100)
        self.append_rollout(transcript, {'timestamp': utc_stamp(), **usage})
        _, _, _, call = self.start_execution_wire()
        reply = call('prepare-if-needed', **plan)
        self.assert_mcp_success(reply)
        assert_fields(self, reply['structuredContent'], {'phase':'not-started',
            'reason':'transfer-reserve-unverified',
            'contextAssessment.decision':'prepare-handoff', 'contextAssessment.capacityFit':'unknown',
            'contextAssessment.reasons':['response-span-would-exhaust-input-verification-window']})
        self.assert_no_native_wire()
        self.assertFalse(list(self.state.rglob('carrier.sqlite')))
        # The missing window arrives. A short next step fits in tokens, but
        # another source span like the last one would defeat input verification.
        self.append_context_usage(4100, usage['payload']['usage'])
        reply = call('prepare-if-needed', **plan)
        self.assert_mcp_success(reply)
        op = reply['structuredContent']['operationId']
        review = self.wait_for_execution_review(call, op, stage='prepare')['reviewRequest']
        evidence = self.execution_evidence(call, op, review['observationSha256'], maxChars=16000)
        assert_fields(self, evidence, {'forecast.result.capacityFit':'fits',
            'forecast.result.reasons':['response-span-would-exhaust-input-verification-window']})
        self.execution_review(call, op, review, 'deny', 'fixture-end')
        self.assert_no_native_wire()

    def append_pending_usage(self, total, *, model=None, response_id=None):
        usage = self.response_usage_record(self.turn_metadata['turn_id'], total)
        body = usage['payload']
        if model is not None:
            body['model'] = model
        previous = getattr(self, 'thread_counts', {'input_tokens':1000, 'total_tokens':1000})
        self.thread_counts = {key:previous.get(key, 0)+value for key, value in body['usage'].items()}
        body.update(thread_token_usage=self.thread_counts, response_id='synthetic-response-'+str(
            self.thread_counts['total_tokens'])+'-'+str(total))
        if response_id is not None:
            body['response_id'] = response_id
        self.append_rollout(self.rollout_path(), {'timestamp':utc_stamp(), **usage})
        return body['usage']

    def append_paired_report(self, usage, *, reported=None, offset=0, window=12000):
        totals = dict(reported or self.thread_counts)
        for key in ('input_tokens', 'total_tokens'):
            totals[key] -= offset
        self.append_rollout(self.rollout_path(), {'timestamp':utc_stamp(), 'type':'event_msg',
            'payload':{'type':'token_count', 'info':{'last_token_usage':usage,
                'total_token_usage':totals, 'model_context_window':window}}})

    def test_window_change_cannot_hide_an_old_cumulative_report(self):
        self.conditional_plan()
        for n, window in enumerate((12000, 13000, 12000)):
            usage = self.append_pending_usage(4100)
            if n == 0:
                first = {k:v+2*usage[k] for k,v in self.thread_counts.items()}
            report = {k:v+usage[k] for k,v in first.items()} if n == 1 else first
            self.append_paired_report(usage, reported=report, window=window)
        self.assertEqual(self.thread_counts, first)
        latest = self.inspect()['value']['context']
        self.assertEqual(latest.get('counterBasis'), 'unconfirmed')
        self.assertNotIn('pairedUsageBinding', latest)
        # A fresh full pair at the current size can establish continuity.
        usage = self.append_pending_usage(4100)
        self.append_paired_report(usage)
        current = self.inspect()['value']['context']
        self.assertEqual(current.get('counterBasis'), 'same-counters')
        self.assertIn('pairedUsageBinding', current)

    def test_missing_pair_cannot_rebase_late_counts(self):
        # Window totals start aligned, one response ahead, or behind.
        # A missed report can let two old increments look current, even
        # when their absolute totals happen to equal the thread's.
        for offset in (0, 1, -1):
            with self.subTest(offset=offset):
                case = type(self)()
                case.setUp()
                self.addCleanup(case.doCleanups)
                case.conditional_plan()
                if offset < 0:
                    case.append_pending_usage(4100)
                for n in range(7):
                    usage = case.append_pending_usage(4100)
                    if n == 2:
                        continue
                    drift = offset - int(n in (3, 4))
                    case.append_paired_report(usage, reported={
                        k: v + drift * usage[k] for k, v in case.thread_counts.items()})
                    if n in (1, 4, 6):
                        context = case.inspect()['value']['context']
                        if n == 4:
                            case.assertEqual(context.get('counterBasis'), 'unconfirmed')
                            case.assertNotIn('pairedUsageBinding', context)
                        else:
                            case.assertIn('pairedUsageBinding', context)

    def test_confirmed_lead_survives_replayed_reports_at_absolute_equality(self):
        # Replaying the previous one or two window reports can make every
        # delayed count equal the current thread total.
        for offset in (1, 2):
            case = type(self)()
            case.setUp()
            self.addCleanup(case.doCleanups)
            case.conditional_plan()
            for n, lead in enumerate((offset, offset, 0, 0, 0, 0, offset, offset)):
                use = case.append_pending_usage(4100)
                case.append_paired_report(use, reported={
                    k: v + lead * use[k] for k, v in case.thread_counts.items()})
                if n not in (1, 4, 5, 7):
                    continue
                current = case.inspect()['value']['context']
                with case.subTest(offset=offset, step=n):
                    if n in (1, 7):
                        case.assertEqual(current.get('counterBasis'), 'matching-increments')
                        case.assertIn('pairedUsageBinding', current)
                    else:
                        case.assertEqual(current.get('counterBasis'), 'unconfirmed')
                        case.assertNotIn('pairedUsageBinding', current)

    def test_unconfirmed_high_does_not_replace_a_confirmed_origin(self):
        self.conditional_plan()
        for offset in (1, 1, 6, 1, 1):
            usage = self.append_pending_usage(4100)
            self.append_paired_report(usage, reported={
                k: v + offset * usage[k] for k, v in self.thread_counts.items()})
        self.assertIn('pairedUsageBinding', self.inspect()['value']['context'])

    def test_rollback_after_window_change_keeps_the_confirmed_reference(self):
        self.conditional_plan()
        totals = []
        for window in (12000, 12000, 12000, 13000):
            use = self.append_pending_usage(4100)
            totals.append(dict(self.thread_counts))
            self.append_paired_report(use, window=window)
        for old in totals[:2]:
            self.append_paired_report(self.append_pending_usage(4100), reported=old)
        current = self.inspect()['value']['context']
        self.assertEqual(current.get('counterBasis'), 'unconfirmed')
        self.assertNotIn('pairedUsageBinding', current)

    def test_rollback_cannot_seed_a_new_counter_origin(self):
        self.conditional_plan()
        old = []
        for _ in range(3):
            usage = self.append_pending_usage(4100)
            old.append(dict(self.thread_counts))
            self.append_paired_report(usage)
        self.assertIn('pairedUsageBinding', self.inspect()['value']['context'])
        # New response IDs and matching increments do not make old totals fresh.
        # Even the fourth delayed report is now higher than the third original.
        for n in range(5):
            usage = self.append_pending_usage(4100)
            totals = old[n] if n < 3 else {k: v + (n - 2) * usage[k] for k, v in old[-1].items()}
            self.append_paired_report(usage, reported=totals)
            current = self.inspect()['value']['context']
            with self.subTest(delayed=n):
                self.assertEqual(current.get('counterBasis'), 'unconfirmed')
                self.assertNotIn('pairedUsageBinding', current)
        for _ in range(2):
            usage = self.append_pending_usage(4100)
            self.append_paired_report(usage)
        self.assertIn('pairedUsageBinding', self.inspect()['value']['context'])

    def test_same_turn_input_invalidates_the_sample_but_keeps_counter_history(self):
        for mode in ('stale', 'partial', 'advanced', 'same-context'):
            with self.subTest(mode=mode):
                case = type(self)()
                case.setUp()
                self.addCleanup(case.doCleanups)
                case.conditional_plan()
                for _ in range(2):
                    use = case.append_pending_usage(4100)
                    ahead = {k: v + use[k] for k, v in case.thread_counts.items()}
                    case.append_paired_report(use, reported=ahead)
                prior = case.inspect()['value']['context']
                case.assertEqual(prior['counterBasis'], 'matching-increments')
                case.submit_native_text('Only change the time.', id='steering-item')
                if mode == 'same-context':
                    meta = case.turn_metadata
                    same = case.turn_context_record(meta['turn_id'], meta['model'])
                    case.append_rollout(case.rollout_path(), {'timestamp': utc_stamp(), **same})
                pending = case.inspect()['value']['context']
                case.assertNotIn('pairedUsageBinding', pending)
                case.assertIsNone(pending.get('lastResponseTokens'))
                use = case.append_pending_usage(4100)
                case.assertEqual(case.thread_counts, ahead)
                if mode == 'partial':
                    case.append_context_usage(4100, usage=use)
                else:
                    totals = {k: v + use[k] for k, v in ahead.items()} if mode == 'advanced' else ahead
                    case.append_paired_report(use, reported=totals)
                latest = case.inspect()['value']['context']
                case.assertIn('conditions', latest, latest.get('reason'))
                case.assertNotEqual(prior['conditions']['contextGeneration'], latest['conditions']['contextGeneration'])
                if mode == 'advanced':
                    case.assertEqual(latest['counterBasis'], 'matching-increments')
                    case.assertIn('pairedUsageBinding', latest)
                else:
                    case.assertEqual(latest.get('counterBasis'), 'unconfirmed')
                    case.assertNotIn('pairedUsageBinding', latest)

    def test_late_equal_use_different_cumulative_cannot_answer_a_window_check(self):
        for stage in ('pending', 'review', 'coincidence', 'partial'):
            with self.subTest(stage=stage):
                case = type(self)()
                case.setUp()
                self.addCleanup(case.doCleanups)
                plan = case.conditional_plan()
                _, _, _, call = case.start_execution_wire()
                advance = stage == 'coincidence'
                if advance:
                    # The window starts one response ahead of the thread.
                    first = case.append_pending_usage(4100)
                    case.append_paired_report(first, reported={
                        k:v+first[k] for k,v in case.thread_counts.items()})
                use = case.append_pending_usage(4100)
                older = {k:v+(use[k] if advance else 0) for k,v in case.thread_counts.items()}
                case.append_paired_report(use, reported=older)
                # Two responses used exactly the same tokens. The second
                # report names no response and repeats the earlier totals.
                preflight = stage in ('pending', 'coincidence')
                if preflight:
                    use = case.append_pending_usage(4100)
                request = call('prepare-if-needed', waitForWindow=True, **plan)
                case.assert_mcp_success(request)
                op = request['structuredContent']['operationId']
                if not preflight:
                    review = case.wait_for_execution_review(call, op, stage='prepare')['reviewRequest']
                    use = case.append_pending_usage(4100)
                    if stage == 'partial':
                        case.append_context_usage(4100, usage=use)
                    case.assert_mcp_success(case.execution_review(call, op, review, 'allow', 'independent-review'))
                if stage != 'partial':
                    case.append_paired_report(use, reported=older)
                held = case.execution_until(call, op, lambda v:
                    v['phase'] in ('held', 'cancelled-held', 'not-started') or
                    v['reviewRequest'] is not None and v['reviewRequest']['stage'] != (None if preflight else 'prepare'))
                case.assertIsNone(held['reviewRequest'])
                case.assertEqual(held['writer'], 'source')
                case.assert_no_native_wire()

    def test_model_conflict_cannot_restore_a_window_or_hide_replayed_counters(self):
        from itertools import product

        modes = product(('pending', 'replay', 'partial', 'next', 'mixed-repeat', 'same-usage'), (False, True))
        for mode, paired in (*modes, ('cold-partial', True), ('cold-full', True)):
            with self.subTest(mode=mode, paired=paired):
                case = type(self)()
                case.setUp()
                self.addCleanup(case.doCleanups)
                plan = case.conditional_plan()
                _, _, _, call = case.start_execution_wire()
                model = case.turn_metadata['model']
                for _ in range(0 if mode.startswith('cold-') else 2):
                    use = case.append_pending_usage(4100, model=model)
                    ahead = {k:v+use[k] for k,v in case.thread_counts.items()}
                    case.append_paired_report(use, reported=ahead)
                other = case.response_usage_record(case.turn_metadata['turn_id'], 4100 if mode == 'same-usage' else 125)
                other['payload']['model'] = 'other-model'
                case.append_rollout(case.rollout_path(), {'timestamp':utc_stamp(), **other})
                if paired:
                    case.append_rollout(case.rollout_path(), {'timestamp':utc_stamp(), 'type':'event_msg',
                        'payload':{'type':'token_count', 'info':{'model':'other-model',
                            'last_token_usage':other['payload']['usage'],
                            'total_token_usage':other['payload']['thread_token_usage'], 'model_context_window':12000}}})
                use = case.append_pending_usage(4100, model=model)
                if not mode.startswith('cold-'):
                    case.assertEqual(ahead, case.thread_counts)
                if mode in ('partial', 'cold-partial'):
                    case.append_context_usage(4100, usage=use)
                elif mode == 'cold-full':
                    case.append_paired_report(use)
                elif mode in ('replay','next','mixed-repeat','same-usage'):
                    # The old cumulative report happens to match today's total.
                    case.append_paired_report(use, reported=ahead)
                    if mode in ('next','mixed-repeat','same-usage'):
                        reused = other['payload']['response_id'] if mode == 'mixed-repeat' else None
                        use = case.append_pending_usage(4100, model=model, response_id=reused)
                        case.append_paired_report(use)
                request = call('prepare-if-needed', **plan)
                case.assert_mcp_success(request)
                status = request['structuredContent']
                if mode in ('next', 'cold-full'):
                    op = status['operationId']
                    review = case.wait_for_execution_review(call, op, stage='prepare')['reviewRequest']
                    case.execution_review(call, op, review, 'deny', 'end-fixture')
                else:
                    case.assertEqual(status['phase'], 'not-started')
                    check = status['contextAssessment']
                    case.assertNotIn('pendingUsageBinding', check)
                    case.assertNotIn('previousWindowTokens', check.get('pendingSpan', {}))
                    if mode != 'pending':
                        case.assertEqual(check['reasons'], ['native-window-counters-unconfirmed'])
                case.assert_no_native_wire()

    def test_non_adjacent_response_reuse_cannot_supply_the_budget(self):
        plan = self.conditional_plan()
        _, _, _, call = self.start_execution_wire()
        for tag in ('first', 'second', 'first'):
            usage = self.append_pending_usage(4000, response_id=tag)
            self.append_paired_report(usage)
        request = call('prepare-if-needed', **plan)
        self.assert_mcp_success(request)
        status = request['structuredContent']
        self.assertEqual(status['phase'], 'not-started')
        self.assertEqual(status['contextAssessment']['reasons'], ['native-window-counters-unconfirmed'])
        self.assertNotIn('pairedUsageBinding', status['contextAssessment'])
        self.assert_no_native_wire()

    def test_distinct_counter_origins_need_consecutive_matching_increments(self):
        plan = self.conditional_plan()
        _, _, _, call = self.start_execution_wire()
        for total in (4000, 4001):
            use = self.append_pending_usage(total)
            self.append_paired_report(use, offset=37)
        use = self.append_pending_usage(4100)
        reply = call('prepare-if-needed', waitForWindow=True, **plan)
        self.assert_mcp_success(reply)
        self.assertEqual(reply['structuredContent']['phase'], 'awaiting-window')
        op = reply['structuredContent']['operationId']
        self.append_paired_report(use, offset=37)
        review = self.wait_for_execution_review(call, op, stage='prepare')['reviewRequest']
        evidence = self.execution_evidence(call, op, review['observationSha256'], maxChars=16000)
        assert_fields(self, evidence, {'forecast.result.remainingAfterReserves':5900,
            'forecast.result.counterBasis':'matching-increments'})
        self.execution_review(call, op, review, 'deny', 'end-fixture')
        self.assert_no_native_wire()

    def test_conditional_window_after_each_tool_return_reaches_one_reviewed_successor(self):
        plan = self.conditional_plan()
        _, _, _, call = self.start_execution_wire()
        self.append_paired_report(self.append_pending_usage(4000))
        # When the host always publishes this response's window after the
        # tool result, synchronous retries can keep finding an unmatched use.
        for total in (4001, 4002, 4003):
            usage = self.append_pending_usage(total)
            reply = call('prepare-if-needed', waitForWindow=False, **plan)
            self.assert_mcp_success(reply)
            assert_fields(self, reply['structuredContent'], {'phase':'not-started',
                'contextAssessment.reasons':['native-window-report-pending']})
            self.append_paired_report(usage)
        self.assert_no_native_wire()
        usage = self.append_pending_usage(4004)
        # Omission must also cover the fresh checks after each review.
        reply = call('prepare-if-needed', **plan)
        self.assert_mcp_success(reply)
        waiting = reply['structuredContent']
        assert_fields(self, waiting, {'phase':'awaiting-window', 'writer':'source',
            'target':None, 'reviewRequest':None})
        op = waiting['operationId']
        self.assert_no_native_wire()
        self.append_paired_report(usage)
        for stage, total in [('prepare', 4005), ('target-created', 4006)]:
            review = self.wait_for_execution_review(call, op, stage=stage)['reviewRequest']
            if stage == 'prepare':
                evidence = self.execution_evidence(call, op, review['observationSha256'], maxChars=16000)
                assert_fields(self, evidence, {'forecast.result.remainingAfterReserves':5996,
                    'forecast.result.sourceReleaseAllowed':False})
                self.assert_no_native_wire()
            usage = self.append_pending_usage(total)
            approved = self.execution_review(call, op, review, 'allow', 'independent-review')
            self.assert_mcp_success(approved)
            if stage == 'prepare':
                self.assert_no_native_wire()
            else:
                self.assertFalse(any(q['method']=='turn/start' for q in self.execution_wire()))
            self.append_paired_report(usage)
        self.execution_at_phase(call, op, 'awaiting-intake-review')
        wire = self.execution_wire()
        for method in ('thread/start', 'turn/start'):
            self.assertEqual(sum(q['method']==method for q in wire), 1)
        self.assert_mcp_success(call('cancel', operationId=op, reason='End after one intake.'))

    def test_pending_window_requires_that_exact_use_and_unchanged_source(self):
        for mode in ('fits', 'cancel', 'transport-cancel', 'replaced', 'turn-count', 'pause',
                     'counter-field',
                     'expired', 'different-window', 'steering', 'drain', 'timeout'):
            with self.subTest(mode=mode):
                case = type(self)()
                case.setUp()
                self.addCleanup(case.doCleanups)
                plan = case.conditional_plan()
                _, responses, send, call = case.start_execution_wire()
                case.append_paired_report(case.append_pending_usage(4000))
                total = 3800 if mode == 'fits' else 4100
                before = case.state_snapshot()
                usage = case.append_pending_usage(total)
                if mode == 'expired':
                    plan['contextAssessment']['validUntilMs'] = int(time.time()*1000)+600
                response = call('prepare-if-needed', waitForWindow=True, **plan)
                case.assert_mcp_success(response)
                waiting = response['structuredContent']
                case.assertEqual(waiting['phase'], 'awaiting-window')
                op = waiting['operationId']
                case.assert_unchanged(before)
                if mode == 'cancel':
                    duplicate = call('prepare-if-needed', waitForWindow=True, **plan)
                    case.assertTrue(duplicate['isError'])
                    case.assertEqual(duplicate['structuredContent']['reason'], 'operation-busy')
                    independent = call('prepare-if-needed', waitForWindow=False, **{**plan, 'scopeRef':'other-scope'})
                    case.assert_mcp_success(independent)
                    case.assertEqual(independent['structuredContent']['phase'], 'not-started')
                    stopped = call('cancel', operationId=op, reason='Keep this work here.')
                    case.assert_mcp_success(stopped)
                    case.assertEqual(stopped['structuredContent']['phase'], 'not-started')
                elif mode == 'transport-cancel':
                    send('notifications/cancelled', {'requestId': call.prepare_request_id}, notification=True)
                    case.execution_at_phase(call, op, 'not-started')
                elif mode == 'replaced':
                    # The offset, counts, model, owner and timestamp still
                    # match. Replacing the response ID must void the wait.
                    p = case.rollout_path()
                    old = p.read_bytes()
                    revised = old.replace(b'synthetic-response-9100-4100', b'synthetic-response-9100-4101')
                    case.assertNotEqual(old, revised)
                    p.write_bytes(revised)
                elif mode == 'turn-count':
                    # Same ID and response usage, altered record of the turn.
                    path = case.rollout_path()
                    head, last = path.read_bytes().rstrip().rsplit(b'\n', 1)
                    body = json.loads(last)
                    body['payload']['turn_token_usage']['input_tokens'] += 1
                    path.write_bytes(head+b'\n'+json.dumps(body).encode()+b'\n')
                elif mode == 'counter-field':
                    changed = dict(case.thread_counts, cached_input_tokens=1)
                    case.append_paired_report(usage, reported=changed)
                elif mode == 'pause':
                    ident = send('tools/call', case.manage_request({'cwd':str(case.work),
                        'action':'pause', 'epoch':plan['epoch'], 'expectedRevision':plan['expectedRevision'],
                        'reason':'Hold work here.'}))
                    paused = responses.get(timeout=5)
                    case.assertEqual(paused['id'], ident)
                    case.assertFalse(paused['result']['isError'])
                elif mode == 'drain':
                    write_fixture_json(case.work/'drain.json', {'ready':False})
                elif mode == 'steering':
                    case.append_native_message(text='Do not hand off. Retain the draft.')
                elif mode == 'different-window':
                    case.append_rollout(case.rollout_path(), {'timestamp':utc_stamp(), 'type':'event_msg',
                        'payload':{'type':'token_count', 'info':{'last_token_usage':usage,
                            'total_token_usage':{'total_tokens':600000},'model_context_window':11999}}})
                elif mode in ('expired', 'timeout'):
                    case.execution_at_phase(call, op, 'not-started')
                if mode not in ('different-window', 'counter-field'):
                    case.append_paired_report(usage)
                held = case.execution_until(call, op, lambda state:
                    state['phase']=='not-started' or state['reviewRequest'] is not None)
                case.assertEqual(held['phase'], 'not-started')
                assert_fields(case, held, {'busy':False, 'target':None, 'writer':'source',
                    'reviewRequest':None, 'pendingEffect':None})
                if mode == 'fits':
                    case.assertEqual(held['reason'], 'continue-bounded')
                elif mode == 'timeout':
                    case.assertEqual(held['reason'], 'window-report-timeout')
                elif mode in ('replaced', 'different-window', 'turn-count', 'counter-field'):
                    case.assertEqual(held['reason'], 'handoff-forecast-changed')
                elif mode == 'drain':
                    case.assertEqual(held['failureEvidence']['sourceObservation']['stage'], 'prepare-entry')
                if mode != 'pause':
                    case.assert_unchanged(before)
                case.assert_no_native_wire()

    def test_delayed_report_preserves_a_conflicting_scope_and_cleanup_evidence(self):
        plan = self.conditional_plan()
        _, _, _, call = self.start_execution_wire()
        first = self.execution_prepare(call, **{k:v for k,v in plan.items()
            if k not in ('contextAssessment', 'inPlaceRecovery')})
        self.execution_accept(call, first, 'prepare')
        self.wait_for_execution_review(call, first, stage='target-created')
        self.append_paired_report(self.append_pending_usage(4000))
        usage = self.append_pending_usage(4100)
        second = call('prepare-if-needed', waitForWindow=True, **plan)
        self.assert_mcp_success(second)
        self.append_paired_report(usage)
        held = self.execution_at_phase(call, second['structuredContent']['operationId'], 'not-started')
        assert_fields(self, held, {'writer':'unknown', 'reason':'SCOPE_BUSY',
            'failureEvidence.preparationCleanup.directoryState':'removed-empty',
            'failureEvidence.preparationCleanup.recorder':'closed'})
        self.assertEqual(sum(row['method']=='thread/start' for row in self.execution_wire()), 1)
        self.assert_mcp_success(call('cancel', operationId=first, reason='Stop before intake.'))

    def test_disconnect_releases_pending_check_without_starting_any_target(self):
        plan = self.conditional_plan()
        process, _, _, call = self.start_execution_wire()
        self.append_paired_report(self.append_pending_usage(4000))
        usage = self.append_pending_usage(4100)
        before = self.state_snapshot()
        waiting = call('prepare-if-needed', waitForWindow=True, **plan)
        self.assert_mcp_success(waiting)
        self.assertEqual(waiting['structuredContent']['phase'], 'awaiting-window')
        process.stdin.close()
        self.assertEqual(process.wait(timeout=8), 0)
        # A later transport may find a different counter origin. One
        # sample is insufficient, and the old request must never resume.
        self.append_paired_report(usage, offset=37)
        self.assert_unchanged(before)
        self.assert_no_native_wire()
        _, _, _, fresh = self.start_execution_wire()
        old = waiting['structuredContent']['operationId']
        self.assertTrue(fresh('inspect', operationId=old)['isError'])
        unconfirmed = fresh('prepare-if-needed', waitForWindow=True, **plan)
        self.assert_mcp_success(unconfirmed)
        assert_fields(self, unconfirmed['structuredContent'], {'phase':'not-started',
            'contextAssessment.reasons':['native-window-counters-unconfirmed']})
        self.assert_unchanged(before)
        self.assert_no_native_wire()
        self.append_paired_report(self.append_pending_usage(4200), offset=37)
        requested = fresh('prepare-if-needed', waitForWindow=True, **plan)
        self.assert_mcp_success(requested)
        new = requested['structuredContent']['operationId']
        self.assertNotEqual(new, old)
        review = self.wait_for_execution_review(fresh, new, stage='prepare')['reviewRequest']
        self.execution_review(fresh, new, review, 'deny', 'end-fixture')
        self.assert_no_native_wire()

    def test_conditional_delay_requires_recovery_need_and_protected_quiescence(self):
        plan = self.conditional_plan()
        _, _, _, call = self.start_execution_wire()
        self.append_paired_report(self.append_pending_usage(4000))
        self.append_pending_usage(4100)
        before = self.state_snapshot()
        for recovery in ('sufficient', 'unknown'):
            reply = call('prepare-if-needed', **{**plan, 'inPlaceRecovery':recovery})
            self.assert_mcp_success(reply)
            self.assertEqual(reply['structuredContent']['phase'], 'not-started')
            self.assertNotIn('operationId', reply['structuredContent'])
        bad = call('prepare-if-needed', **{**plan, 'quiescenceSourceRef':'unknown'})
        self.assertTrue(bad['isError'])
        self.assertEqual(bad['structuredContent']['reason'], 'quiescence-protected-source-required')
        self.assert_unchanged(before)
        self.assert_no_native_wire()

    def test_disabled_wait_cannot_resume_on_a_report_after_review(self):
        plan = self.conditional_plan()
        _, _, _, call = self.start_execution_wire()
        self.append_paired_report(self.append_pending_usage(4000))
        started = call('prepare-if-needed', waitForWindow=False, **plan)
        self.assert_mcp_success(started)
        op = started['structuredContent']['operationId']
        review = self.wait_for_execution_review(call, op, stage='prepare')['reviewRequest']
        usage = self.append_pending_usage(4100)
        self.assert_mcp_success(self.execution_review(call, op, review, 'allow', 'independent-review'))
        held = self.execution_at_phase(call, op, 'held', 'cancelled-held')
        self.assertEqual(held['writer'], 'source')
        self.append_paired_report(usage)
        self.assert_no_native_wire()

    def test_window_during_review_cannot_commit_an_earlier_decision(self):
        for stage, mode in [('prepare','fit'), ('prepare','cancel'), ('target-created','fit')]:
            with self.subTest(stage=stage, mode=mode):
                case = type(self)()
                case.setUp()
                self.addCleanup(case.doCleanups)
                plan = case.conditional_plan()
                _, _, _, call = case.start_execution_wire()
                case.append_paired_report(case.append_pending_usage(4000))
                started = call('prepare-if-needed', waitForWindow=True, **plan)
                case.assert_mcp_success(started)
                op = started['structuredContent']['operationId']
                if stage == 'target-created':
                    case.execution_accept(call, op, 'prepare')
                review = case.wait_for_execution_review(call, op, stage=stage)['reviewRequest']
                total = 4100 if mode=='cancel' else 3800
                usage = case.append_pending_usage(total)
                case.assert_mcp_success(case.execution_review(call, op, review, 'allow', 'independent-review'))
                if mode == 'cancel':
                    case.assert_mcp_success(call('cancel', operationId=op, reason='Keep the draft.'))
                case.append_paired_report(usage)
                held = case.execution_at_phase(call, op, 'held', 'cancelled-held')
                case.assertEqual(held['writer'], 'source')
                if stage == 'prepare':
                    case.assert_no_native_wire()
                else:
                    case.assertFalse(any(q['method']=='turn/start' for q in case.execution_wire()))
                    case.assertTrue(held['nativeClosed']['closed'])

    def test_conditional_execution_uses_caller_age_limit_and_no_older_counter(self):
        plan = self.conditional_plan()
        _, _, _, call = self.start_execution_wire()
        before = self.state_snapshot()
        # The original use record predates the checkpoint and separate inspection.
        reply = call('prepare-if-needed', **plan, contextMaxAgeMs=1)
        self.assert_mcp_success(reply)
        assert_fields(self, reply['structuredContent'], {'phase':'not-started',
            'contextAssessment.decision':'reassess', 'contextAssessment.sourceReleaseAllowed':False})
        usage = self.response_usage_record(self.turn_metadata['turn_id'], 9000)
        self.append_rollout(self.rollout_path(), {'timestamp': utc_stamp(), **usage})
        reply = call('prepare-if-needed', **plan)
        self.assert_mcp_success(reply)
        # The bound checkpoint retains native input provenance. Losing the
        # paired window changes its generation even before the next count.
        assert_fields(self, reply['structuredContent'], {'phase':'not-started',
            'contextAssessment.decision':'reassess',
            'contextAssessment.reasons':['native-transcript-observation-changed-or-unavailable']})
        pending = self.current_assessment()
        self.assertNotEqual(pending['contextGeneration'], plan['contextAssessment']['contextGeneration'])
        pending['estimates'] = plan['contextAssessment']['estimates']
        reply = call('prepare-if-needed', **{**plan, 'contextAssessment':pending})
        self.assert_mcp_success(reply)
        assert_fields(self, reply['structuredContent'], {'phase':'not-started',
            'contextAssessment.reasons':['native-window-report-pending']})
        self.assert_unchanged(before)
        self.assert_no_native_wire()

    def test_conditional_execution_does_not_dispatch_after_steering_or_pause(self):
        for mode in ('steering', 'pause', 'fits'):
            with self.subTest(mode=mode):
                case = type(self)()
                case.setUp()
                self.addCleanup(case.doCleanups)
                plan = case.conditional_plan()
                _, responses, send, call = case.start_execution_wire()
                reply = call('prepare-if-needed', **plan)
                case.assert_mcp_success(reply)
                op = reply['structuredContent']['operationId']
                review = case.wait_for_execution_review(call, op, stage='prepare')['reviewRequest']
                if mode == 'pause':
                    ident = send('tools/call', case.manage_request({'cwd': str(case.work),
                        'action':'pause', 'epoch':plan['epoch'], 'expectedRevision':plan['expectedRevision'],
                        'reason':'Wait for corrected materials.'}))
                    paused = responses.get(timeout=5)
                    self.assertEqual(paused['id'], ident)
                    self.assertFalse(paused['result']['isError'], paused)
                else:
                    if mode == 'steering':
                        case.append_native_message(text='Cancel the proposed handoff. Keep the draft.')
                    else:
                        case.append_context_usage(2000)
                    case.execution_review(call, op, review, 'allow', 'fixture-review')
                held = case.execution_at_phase(call, op, 'held', 'cancelled-held')
                self.assertIsNone(held['reviewRequest'])
                self.assertIsNone(held['target'])
                self.assertEqual(held['writer'], 'source')
                case.assert_no_native_wire()


@unittest.skipUnless(shutil.which("node"), "Node required")
class NativeExecutionHandoffTests(NativeStateMcpFixture, unittest.TestCase):
    def _supplement_intake(self, call, operation):
        args = {'operationId': operation, 'intake': 'Recheck the missing dependency before taking over.',
                'sourceRef': 'intake finding: dependency effect requires review'}
        self.assertFalse(call('supplement-intake', **args)['isError'])
        return self.execution_until(call, operation, lambda row:
            row['phase'] == 'awaiting-intake-review' and row['intakeSupplementCount'] == 1 and not row['busy'])

    def test_saved_pause_during_external_target_review_stops_first_intake(self):
        for mode in ('policy-readonly', 'policy-readonly-paged'):
            with self.subTest(mode=mode):
                case = type(self)()
                case.setUp()
                self.addCleanup(case.doCleanups)
                contract = case.execution_contract()
                _, _, _, call = case.start_execution_wire(peer_mode=mode)
                op = case.execution_prepare(call, **contract)
                case.execution_accept(call, op, 'prepare')
                case.wait_for_execution_review(call, op, stage='target-created')
                late = dict(type='userMessage', id='other', content=[dict(type='text', text='Stop.')])
                write_fixture_json(case.root / 'native-wire.jsonl.turns.json', [
                    dict(id='another', status='completed', items=[late])])
                case.execution_accept(call, op, 'target-created')
                status = case.execution_at_phase(call, op, 'awaiting-intake-review', 'held')
                self.assertFalse(any(row['method'] == 'turn/start' for row in case.execution_wire()))
                self.assertEqual((status['phase'], status['writer']), ('held', 'source'))
                self.assertEqual(case.execution_state(status)['failure']['code'], 'TARGET_BASIS_CHANGED')

    def test_receiver_changes_during_external_handoff_hold_the_current_writer(self):
        for stage, change in (('commit', 'summary'), ('release', 'item-changed'),
                              ('commit', 'queue'), ('release', 'goal'), ('commit', 'extra-input'),
                              ('release', 'extra-turn'), ('commit', 'during-resume'), ('release', 'peer')):
            with self.subTest(stage=stage, change=change):
                case = type(self)()
                case.setUp()
                self.addCleanup(case.doCleanups)
                write = change == 'during-resume'
                mode = 'receive-' + change
                contract = case.execution_write_contract() if write else case.execution_contract()
                _, _, _, call = case.start_execution_wire(peer_mode=mode)
                op = case.execution_prepare(call, **contract)
                for before in ('prepare', 'target-created'):
                    case.execution_accept(call, op, before)
                status = case.execution_at_phase(call, op, 'awaiting-intake-review', 'held')
                count = 1 if stage == 'commit' else 2
                if status['phase'] != 'held' and stage == 'release':
                    case.assert_mcp_success(call('commit', operationId=op))
                    case.execution_accept(call, op, 'commit')
                    status = case.execution_at_phase(call, op, 'awaiting-release-review', 'held')
                if status['phase'] != 'held':
                    if change in ('extra-input', 'extra-turn', 'summary', 'item-changed'):
                        path = case.root / 'native-wire.jsonl.turns.json'
                        rows = read_fixture_json(path)
                        late = dict(type='userMessage', id='later', content=[dict(type='text', text='Pause now.')])
                        if change == 'summary':
                            rows[-1]['itemsView'] = 'summary'
                        elif change == 'item-changed':
                            rows[-1]['items'][0]['id'] = 'replacement'
                        elif change == 'extra-turn':
                            rows.append(dict(id='later', status='completed', items=[late]))
                        else:
                            rows[-1]['items'].append(late)
                        write_fixture_json(path, rows)
                    case.assert_mcp_success(call(stage, operationId=op))
                    if write:
                        case.execution_accept(call, op, 'write-prepare')
                    for review in (('commit',) if stage == 'commit' else ('release', 'result', 'closed')):
                        status = case.execution_until(call, op, lambda row:
                            row['phase'] == 'held' or row.get('reviewRequest'))
                        if status['phase'] == 'held':
                            break
                        case.execution_accept(call, op, review)
                    status = case.execution_at_phase(call, op, 'held', 'awaiting-release-review', 'completed')
                starts = sum(r['method'] == 'turn/start' for r in case.execution_wire())
                if change == 'peer':
                    self.assertEqual((starts, status['phase']), (3, 'completed'))
                else:
                    self.assertEqual((starts, status['phase'], status['writer']),
                                     (count, 'held', 'source' if stage == 'commit' else 'target'))
                    self.assertEqual(case.execution_state(status)['failure']['code'], 'TARGET_BASIS_CHANGED')

    def test_execution_supplements_same_target_before_transfer(self):
        plan = self.execution_contract()
        plan.update(continuation='Retry the first submission.', postRelease='Submit the next item.')
        _, _, _, call = self.start_execution_wire()
        operation = self.execution_intake(call, plan)
        before = call('inspect', operationId=operation, applicationGraph=True)['structuredContent']['applicationGraph']
        supplied = self._supplement_intake(call, operation)
        observed = call('inspect', operationId=operation, applicationGraph=True)['structuredContent']['applicationGraph']
        basis = observed['sources']['recorder']['observation']
        self.assertEqual(basis['coldBinding'], before['sources']['recorder']['observation']['coldBinding'])
        self.assertEqual(basis['intakeSupplements'][0]['threadId'], supplied['target']['threadId'])
        self.assertEqual(supplied['writer'], 'source')
        self.assertEqual(observed['observations']['intakeSupplements'], 'observed')
        self.assertIn('has-verified-intake-supplement', {edge['type'] for edge in observed['edges']})
        duplicate = call('supplement-intake', operationId=operation,
            intake='Recheck the missing dependency before taking over.', sourceRef='intake finding: dependency effect requires review')
        self.assertTrue(duplicate['isError'])
        self.assertEqual(duplicate['structuredContent']['reason'], 'INTAKE_SUPPLEMENT_ALREADY_RECEIVED')
        # A first review can be in flight when another omission is found.
        # A delayed commit must not use either an earlier review or the old plan.
        previous = basis['intakeSupplements'][0]['inputSha256']
        self.assert_mcp_success(call('supplement-intake', operationId=operation,
            intake='A peer only checks spelling. An earlier submission is unresolved. Do not repeat it.',
            sourceRef='observed earlier request and missing receipt'))
        last = self.execution_until(call, operation, lambda row:
            row['phase'] == 'awaiting-intake-review' and row['intakeSupplementCount'] == 2 and not row['busy'])
        updated = dict(continuation='Check the existing request without submitting anything.',
                       postRelease='Report the outstanding decision. Keep both submissions paused.')
        for fields in ({}, {**updated, 'supplementSha256': previous}):
            rejected = call('commit', operationId=operation, **fields)
            self.assert_mcp_failure(rejected)
            self.assertEqual(rejected['structuredContent']['reason'], 'SUPPLEMENT_REVIEW_REQUIRED')
        latest = last['latestSupplementSha256']
        self.assertNotEqual(latest, previous)
        for fields in ({'continuation': 'one only'}, {'postRelease': 'two only'},
                       {**updated, 'postRelease': ' '}, {**updated, 'continuation': 'x' * 32769}):
            rejected = call('commit', operationId=operation, supplementSha256=latest, **fields)
            self.assert_mcp_failure(rejected)
            self.assertEqual(rejected['structuredContent']['reason'], 'SUPPLEMENT_REVIEW_REQUIRED')
        retained = call('inspect', operationId=operation)['structuredContent']
        self.assertEqual((retained['phase'], retained['writer']), ('awaiting-intake-review', 'source'))
        self.assertIsNone(retained['reviewRequest'])
        self.assertEqual(sum(r['method'] == 'turn/start' for r in self.execution_wire()), 3)
        self.assert_mcp_success(call('commit', operationId=operation, supplementSha256=latest, **updated))
        self.execution_accept(call, operation, 'commit')
        continued = self.execution_at_phase(call, operation, 'awaiting-release-review')
        self.assertEqual(continued['writer'], 'target')
        self.assert_mcp_success(call('release', operationId=operation))
        for stage in ('release', 'result', 'closed'):
            self.execution_accept(call, operation, stage)
        final = self.execution_state(self.execution_at_phase(call, operation, 'completed'))
        released = final['postReleaseTurn']
        self.assertEqual(released['receipt'], released['intakeContinuation']['receipt'])
        self.assertEqual(final['workReview']['supplementSha256'], latest)
        turns = [r['params'] for r in self.execution_wire() if r['method'] == 'turn/start']
        self.assertEqual(len(turns), 5)
        self.assertTrue(all(r['sandboxPolicy'] == {'type': 'readOnly'} for r in turns))
        for turn, work in zip(turns[-2:], ('continuation', 'postRelease')):
            self.assertEqual(turn['input'][-1]['text'], updated[work])
            self.assertNotIn(plan[work], json.dumps(turn['input']))
            trace = json.loads(turn['input'][0]['text'].split('\n')[-1])
            self.assertEqual(trace['latestSupplementReceipt']['inputSha256'], latest)

    def test_supplement_retains_writer_and_policy_until_updated_work_is_reviewed(self):
        call, operation, _ = self.start_write_intake()
        supplied = self._supplement_intake(call, operation)
        earlier = supplied['latestSupplementSha256']
        # The same sentence can recur after the subject changes. Review binds
        # to its actual receipt, which also covers the intervening revision.
        supplements = (
            ('The evening edition replaces the day edition. Keep publication paused.', 'editor revision'),
            ('Recheck the missing dependency before taking over.', 'evening edition review'),
        )
        for count, (body, source) in enumerate(supplements, 2):
            self.assert_mcp_success(call('supplement-intake', operationId=operation, intake=body, sourceRef=source))
            current = self.execution_until(call, operation, lambda row:
                row['phase'] == 'awaiting-intake-review' and row['intakeSupplementCount'] == count and not row['busy'])
        latest = current['latestSupplementSha256']
        self.assertNotEqual(latest, earlier)
        rejected = call('commit', operationId=operation, supplementSha256=earlier,
                        continuation='Write the day review.', postRelease='Finish the day review.')
        self.assert_mcp_failure(rejected)
        self.assertEqual(rejected['structuredContent']['reason'], 'SUPPLEMENT_REVIEW_REQUIRED')
        work = dict(continuation='Write the revised local review only.',
                    postRelease='Finish the revised local review. Keep publication paused.')
        self.assert_mcp_failure(call('commit', operationId=operation, **work))
        self.assertNotIn('thread/resume', [r['method'] for r in self.execution_wire()])
        self.assert_mcp_success(call('commit', operationId=operation, supplementSha256=latest, **work))
        waiting = self.execution_accept(call, operation, 'write-prepare')
        self.assertEqual(waiting['writer'], 'source')
        self.assertFalse((self.work / 'review.json').exists())
        self.execution_accept(call, operation, 'commit')
        self.execution_at_phase(call, operation, 'awaiting-release-review')
        self.assertEqual(json.loads((self.work / 'review.json').read_text())['turn'], 5)
        self.assert_mcp_success(call('release', operationId=operation))
        for stage in ('release', 'result', 'closed'):
            self.execution_accept(call, operation, stage)
        final = self.execution_at_phase(call, operation, 'completed')
        self.assertTrue(final['nativeClosed']['closed'])
        self.assertEqual(json.loads((self.work / 'review.json').read_text())['turn'], 6)
        turns = [r['params'] for r in self.execution_wire() if r['method'] == 'turn/start']
        self.assertEqual([r['sandboxPolicy']['type'] for r in turns], ['readOnly']*4 + ['workspaceWrite']*2)
        self.assertEqual(turns[1]['input'][-1], turns[3]['input'][-1])
        for turn, key in zip(turns[-2:], ('continuation', 'postRelease')):
            self.assertEqual(turn['input'][-1]['text'], work[key])
            trace = json.loads(turn['input'][1]['text'].split('\n')[-1])
            self.assertEqual(trace['latestSupplementReceipt']['inputSha256'], latest)
            self.assertEqual('writerAssignment' in trace, key == 'continuation')

    def test_recovery_rejects_history_conflicting_with_pending_writer_terminal_before_review(self):
        self._conflicting_writer_readback('silent-continuation')

    def test_recovery_rechecks_interrupted_writer_items_before_review(self):
        self._conflicting_writer_readback('write-interrupted')

    def test_recovery_rejects_reordered_terminal_history_before_review(self):
        self._conflicting_writer_readback('write-interrupted', 'order')

    def test_recovery_rechecks_the_original_interruption_before_review(self):
        self._conflicting_writer_readback('interrupted-cause', 'error')

    def test_recovery_rejects_a_completed_intake_with_error_before_review(self):
        self._conflicting_writer_readback('write-interrupted', 'intake-error')

    def _conflicting_writer_readback(self, mode, change='text'):
        plan = self.execution_contract()
        _, _, _, call = self.start_execution_wire(peer_mode=mode)
        operation = self.execution_intake(call, plan)
        self.assert_mcp_success(call('commit', operationId=operation))
        self.execution_accept(call, operation, 'commit')
        held = self.execution_at_phase(call, operation, 'held')
        quiet = mode == 'silent-continuation'
        status = 'completed' if quiet else 'interrupted'
        assert_fields(self, self.execution_state(held), {
            'writer': 'target', 'failure.code': 'TARGET_OUTPUT_UNAVAILABLE' if quiet else 'TARGET_TURN_NOT_COMPLETED',
            'pendingEffect.turnId': 'wire-turn-2', 'pendingEffect.terminal': status,
            'pendingEffect.effectsUnreviewed': True,
        })
        # Both reads would agree with one another but contradict a terminal
        # or a completed item already on file before recovery.
        history = self.root / 'native-wire.jsonl.turns.json'
        rows = read_fixture_json(history)
        assert_fields(self, rows[-1], {'id': 'wire-turn-2', 'status': status})
        if change == 'order':
            self.assertEqual([row['id'] for row in rows], ['wire-turn-1', 'wire-turn-2'])
            rows.reverse()
        elif change == 'error':
            self.assertEqual(rows[-1]['error'], {'message': 'original interruption'})
            rows[-1]['error'] = {'message': 'new explanation'}
        elif change == 'intake-error':
            rows[0]['error'] = {'message': 'intake failed'}
        elif quiet:
            rows[-1]['status'] = 'failed'
        else:
            item = rows[-1]['items'][-1]
            assert_fields(self, item, {'id': 'item-2', 'type': 'agentMessage', 'text': '固定协议测试：未调用模型。'})
            item['text'] = 'Stop the work. The brief is no longer current.'
        write_fixture_json(history, rows)
        basis = held['targetReconciliationBasis']
        write_fixture_json(self.work / 'effects.json', {
            'kind': 'external-target-effects/v1', 'operationId': operation,
            'recordSha256': basis['recordSha256'], 'actorSourceRef': 'closed fixed peer',
            'authoritySourceRef': plan['authoritySourceRef'], 'unresolved': [],
            'effects': [{'disposition': 'no-effect-verified', 'sourceRef': 'read-only wire'}],
        })
        self.assert_mcp_success(call('reconcile-target', operationId=operation, **basis,
            epoch=plan['epoch'], expectedRevision=plan['expectedRevision'], effectSourceRef='effects.json',
            writerDisposition='source-current', deadlineMs=int(time.time() * 1000) + 20000))
        stopped = self.execution_until(call, operation, lambda row:
            row['reviewRequest'] is not None or row['phase'] == 'held' and not row['busy'])
        assert_fields(self, stopped, {
            'failure': 'target-terminal-evidence-mismatch', 'writer': 'target', 'reviewRequest': None,
            'targetRecoveryResource.state': 'closed', 'targetReconciliationBasis': basis,
        })
        self.assertEqual(sum(row['method'] == 'turn/start' for row in self.execution_wire()), 2)

    def _reconcile_stopped_with_long_source(self, *, target):
        plan = self.execution_write_contract() if target else self.execution_contract()
        _, _, _, call = self.start_execution_wire(peer_mode='policy-readonly-paged' if target else None)
        if target:
            operation = self.execution_intake(call, plan)
            supplied = self._supplement_intake(call, operation)
            self.assert_mcp_success(call('commit', operationId=operation,
                supplementSha256=supplied['latestSupplementSha256'],
                continuation=plan['continuation'], postRelease=plan['postRelease']))
            self.execution_accept(call, operation, 'write-prepare')
            held = self.execution_at_phase(call, operation, 'held')
        else:
            operation = self.execution_prepare(call, **plan)
            self.execution_accept(call, operation, 'prepare')
            self.wait_for_execution_review(call, operation, stage='target-created')
            held = call('cancel', operationId=operation, reason='stop before intake')['structuredContent']
        self.assertEqual(held['writer'], 'source')
        self.assertTrue(held['nativeClosed']['closed'])
        basis = held['targetReconciliationBasis' if target else 'reconciliationBasis']
        self.assertIsNotNone(basis, held)
        before_wire = self.execution_wire()
        preflight = [row for row in before_wire if row['method'] == 'thread/turns/list']
        if target:
            # Check the empty target, the intake and both turns before closing.
            self.assertEqual(len(preflight), 2 + 2 + 4)
            self.assertEqual([row['params'].get('cursor') for row in preflight],
                             [None, None, None, None, None, '1', None, '1'])
        else:
            self.assertFalse(preflight)
        before = [r for r in before_wire if r['method'] == 'turn/start']
        inputs, extra = ['drain.json'], {}
        if target:
            inputs.append('effects.json')
            (self.work/'effects.json').write_text(json.dumps({'kind': 'external-target-effects/v1',
                'operationId': operation, 'recordSha256': basis['recordSha256'], 'actorSourceRef': 'closed native actor',
                'authoritySourceRef': 'current prompt', 'effects': [{'disposition': 'no-effect-verified', 'sourceRef': 'review.json'}],
                'unresolved': []}), encoding='utf-8')
            extra.update(writerDisposition='source-current', effectSourceRef='effects.json')
        transcript, metadata = self.rollout_path(), self.turn_metadata
        metadata['turn_id'] = 'recovery-turn'
        self.append_rollout(transcript, rollout_record('turn_context', {
            'turn_id': metadata['turn_id'], 'model': metadata['model'], 'cwd': str(self.work)}))
        prompt = 'Reconcile the stopped operation and observed effects without replay.'
        self.append_native_message(text=prompt)
        self.submit_native_prompt(prompt, transcript, metadata)
        current = self.native_input_preview()
        bound = self.manage(action='bind', epoch=current['epoch'], expectedRevision=current['revision'],
            result='Review the fixed candidate', inputs=inputs, outputs=[{'path': 'review.json'}],
            nextAction='Reconcile the stopped operation', canContinue=True)
        self.assertFalse(bound['isError'], bound)
        saved = self.read_checkpoint()
        append_assistant_padding(transcript, 67, 512 * 1024)
        self.assertGreater(transcript.stat().st_size - saved['nativeInputOriginProof']['cursor']['anchorOffset'], 32 * 1024 * 1024)
        reply = call('reconcile-target' if target else 'reconcile', operationId=operation,
            epoch=saved['epoch'], expectedRevision=saved['revision'], deadlineMs=int(time.time() * 1000) + 60000,
            **extra, **basis)
        self.assertFalse(reply['isError'], reply)
        self.execution_accept(call, operation, 'external-known-stopped-target' if target else 'external-known-stopped', timeout=20)
        final = self.execution_at_phase(call, operation, 'external-target-reconciled' if target else 'external-source-retained')
        self.assertEqual(final['writer'], 'source')
        if target:
            self.assertEqual(final['targetRecoveryResource']['state'], 'closed')
            self.assertFalse((self.work/'review.json').exists())
            wire = self.execution_wire()
            pages = [row for row in wire if row['method'] == 'thread/turns/list']
            self.assertEqual(pages[:len(preflight)], preflight)
            self.assertEqual(len(pages) - len(preflight), len(before) * 4)
            self.assertTrue(all(row['params']['itemsView'] == 'full' for row in pages))
            for group in (preflight, pages[len(preflight):]):
                self.assertEqual(len({row['id'] for row in group}), len(group))
            complete = [row for row in wire if row['method'] == 'thread/read' and row['params'].get('includeTurns')]
            # A paginated target never needs a combined full read, even at intake.
            self.assertEqual(complete, [])
            raw = (self.root / 'native-wire.jsonl.turns.json').read_bytes()
            self.assertGreater(len(raw), 1024 * 1024)
            self.assertEqual(len(json.loads(raw)), len(before))
            self.assertTrue(all(len(json.dumps(t)) < 1024 * 1024 for t in json.loads(raw)))
        self.assertEqual([r for r in self.execution_wire() if r['method'] == 'turn/start'], before)
        graph = call('inspect', operationId=operation, applicationGraph=True)['structuredContent']['applicationGraph']
        ledger = graph['sources']['recorder']['observation']
        self.assertTrue(ledger['settled'])
        self.assertIsNone(ledger['scopeActiveTransferId'])
        self.assertEqual(ledger['scopeWriterThreadId'], metadata['thread_id'])

    def test_execution_reconciles_stopped_source_with_long_input(self):
        self._reconcile_stopped_with_long_source(target=False)

    def test_execution_reconciles_stopped_target_after_supplement_with_long_input(self):
        self._reconcile_stopped_with_long_source(target=True)

    def test_execution_inspect_graph_observes_only_recorded_handoff_relations(self):
        contract = self.execution_contract()
        _, _, _, call = self.start_execution_wire()
        operation_id = self.execution_intake(call, contract)
        reply = call('inspect', operationId=operation_id, applicationGraph=True)
        self.assertFalse(reply['isError'], reply)
        body = reply['structuredContent']
        graph = body['applicationGraph']
        self.assertEqual(graph['state'], 'observed')
        self.assertEqual(graph['observations'], {
            'scopeWriter': 'observed', 'firstContinuation': 'unknown', 'coldBinding': 'observed'})
        self.assertEqual({edge['type'] for edge in graph['edges']}, {'has-cooperative-writer', 'has-cold-receiver-binding'})
        facts = graph['sources']['recorder']['observation']
        assert_fields(self, facts, {
            'scopeWriterThreadId': self.turn_metadata['thread_id'], 'scopeActiveTransferId': operation_id,
            'coldBinding.inputOrigin': 'controller-delegated',
        })
        for item in graph['edges'] + graph['nodes']:
            for ref in item['sourceRefs']:
                self.assertEqual(ref['source'], 'recorder')
                observed = body
                for key in ref['pointer'].lstrip('/').split('/'):
                    observed = observed[key]
                self.assertIsNotNone(observed)
        self.assertNotIn(contract['intake'], json.dumps(body))
        self.assertNotIn('token', json.dumps(body))
        self.assertNotIn('applicationGraph', call('inspect', operationId=operation_id,
                                                 applicationGraph=False)['structuredContent'])

    def test_execution_rechecks_bound_long_input_through_release(self):
        for cross_turn in (False, True):
            with self.subTest(cross_turn=cross_turn), self.app_message_fixture() as case:
                plan = case.execution_contract()
                transcript = case.rollout_path()
                if cross_turn:
                    photo = case.wrapped_png(case.png_fixture(), 'See attachment', 'reviewed-image')
                    case.append_rollout(transcript, rollout_record('response_item', photo))
                    case.submit_native_prompt('See attachment', transcript, case.turn_metadata)
                    pending = case.native_input_preview()
                    case.assert_reconciled(pending['epoch'], 1, pending['nativeInputEvidence']['cursor'])
                    append_assistant_padding(transcript, 62, 512 * 1024)
                    case.append_unproved_composer('next-human-turn', finish_previous=True)
                    case.submit_native_text('Continue the fixed review.')
                    saved = case.read_checkpoint()
                    receipt = case.read_receipt()
                    self.assertNotEqual(receipt['turnId'], receipt['nativeInputBasis']['source']['turnId'])
                    rebound = case.manage(action='bind', epoch=receipt['epoch'],
                        expectedRevision=saved['revision'], result=saved['result'],
                        inputs=[row['path'] for row in saved['inputs']], outputs=saved['outputs'],
                        nextAction=saved['nextAction'], canContinue=True)
                    self.assertFalse(rebound['isError'], rebound)
                    append_assistant_padding(transcript, 5, 512 * 1024)
                else:
                    append_assistant_padding(transcript, 67, 512 * 1024)
                saved = case.read_checkpoint()
                self.assertGreater(transcript.stat().st_size -
                    saved['nativeInputOriginProof']['cursor']['anchorOffset'], 32 * 1024 * 1024)
                original = case.state_snapshot()
                plan.update(epoch=saved['epoch'], expectedRevision=saved['revision'],
                            deadlineMs=int(time.time()*1000)+45000)
                _, responses, send, call = case.start_execution_wire()
                operation_id = case.execution_intake(call, plan)
                self.assertFalse(call('commit', operationId=operation_id)['isError'])
                waiting = case.wait_for_execution_review(call, operation_id, stage='commit')
                review = waiting['reviewRequest']
                params = {**case.params, 'name': 'coordinate_task_execution', 'arguments': {
                    'action': 'review', 'cwd': str(case.work), 'operationId': operation_id,
                    'reviewId': review['reviewId'], 'observationSha256': review['observationSha256'],
                    'decision': 'allow', 'sourceRef': 'fixed-independent-review'}}
                ids = {send('tools/call', params), send('tools/call', params)}
                replies = [responses.get(timeout=8) for _ in ids]
                self.assertEqual({reply['id'] for reply in replies}, ids)
                failures = [reply['result']['structuredContent']['reason'] for reply in replies
                            if reply['result']['isError']]
                self.assertEqual(failures, ['operation-busy'])
                case.execution_at_phase(call, operation_id, 'awaiting-release-review')
                self.assertFalse(call('release', operationId=operation_id)['isError'])
                for stage in ('release', 'result', 'closed'):
                    case.execution_accept(call, operation_id, stage)
                final = case.execution_at_phase(call, operation_id, 'completed')
                self.assertEqual(final['writer'], 'target')
                self.assertTrue(final['nativeClosed']['closed'])
                self.assertEqual(sum(row['method']=='turn/start' for row in case.execution_wire()), 3)
                for name, raw in original.items():
                    self.assertEqual((case.state/name).read_bytes(), raw)

    def test_execution_cancels_long_prepare_before_scope_publication(self):
        plan = self.execution_contract()
        append_assistant_padding(self.rollout_path(), 67, 512 * 1024)
        original = self.state_snapshot()
        _, responses, send, _ = self.start_execution_wire()
        request_id = send('tools/call', {**self.params, 'name': 'coordinate_task_execution',
            'arguments': {'cwd': str(self.work), 'action': 'prepare', **plan}})
        send('notifications/cancelled', {'requestId': request_id}, notification=True)
        response = responses.get(timeout=8)
        self.assertEqual(response['id'], request_id)
        result = response['result']
        self.assertTrue(result['isError'], result)
        self.assertEqual(result['structuredContent']['reason'], 'native-input-recovery-cancelled')
        self.assertEqual(self.state_snapshot(), original)
        self.assertFalse((self.state/'native-executions').exists())
        self.assertFalse((self.root/'native-wire.jsonl').exists())

    def test_execution_expires_long_prepare_without_scope_publication(self):
        plan = self.execution_contract()
        append_assistant_padding(self.rollout_path(), 67, 512 * 1024)
        original = self.state_snapshot()
        _, _, _, call = self.start_execution_wire(state_delay_ms=1000)
        plan['deadlineMs'] = int(time.time()*1000)+500
        result = call('prepare', **plan)
        self.assertTrue(result['isError'], result)
        self.assertEqual(result['structuredContent']['reason'], 'native-input-recovery-expired')
        self.assertEqual(self.state_snapshot(), original)
        self.assertFalse((self.state/'native-executions').exists())

    def test_new_source_message_during_receiver_page_holds_dispatch(self):
        plan = self.execution_contract()
        append_assistant_padding(self.rollout_path(), 67, 512 * 1024)
        plan.update(deadlineMs=int(time.time() * 1000) + 45000)
        original = self.state_snapshot()
        _, _, _, call = self.start_execution_wire(peer_mode='policy-readonly-paged')
        operation_id = self.execution_intake(call, plan)
        self.assert_mcp_success(call('commit', operationId=operation_id))
        self.wait_for_execution_review(call, operation_id, stage='commit')
        (self.root / 'native-wire.jsonl.wait-for-source').touch()
        self.execution_accept(call, operation_id, 'commit')
        reading = self.root / 'native-wire.jsonl.reading-page'
        end = time.monotonic() + 6
        while time.monotonic() < end and not reading.exists():
            time.sleep(0.01)
        self.assertTrue(reading.exists())
        self.append_native_message(text='Pause the handoff.', id='new-while-reading')
        (self.root / 'native-wire.jsonl.source-updated').touch()
        status = self.execution_at_phase(call, operation_id, 'held', 'cancelled-held',
                                         'awaiting-release-review')
        self.assertEqual(status['writer'], 'source')
        self.assertIn(status['phase'], ('held', 'cancelled-held'))
        self.assertEqual(sum(row['method'] == 'turn/start' for row in self.execution_wire()), 1)
        for name, raw in original.items():
            self.assertEqual((self.state / name).read_bytes(), raw)

    def test_execution_long_source_observation_holds_new_native_input(self):
        plan = self.execution_contract()
        append_assistant_padding(self.rollout_path(), 67, 512 * 1024)
        original = self.state_snapshot()
        _, _, _, call = self.start_execution_wire()
        operation_id = self.execution_prepare(call, **plan)
        waiting = self.wait_for_execution_review(call, operation_id, stage='prepare')
        self.assertEqual(waiting['writer'], 'source')
        self.append_native_message(text='A new input that is not in the saved receipt.', id='long-source-new-input')
        held = self.execution_at_phase(call, operation_id, 'held', 'cancelled-held')
        self.assertEqual(held['writer'], 'source')
        self.assertFalse((self.root/'native-wire.jsonl').exists())
        for name, raw in original.items():
            self.assertEqual((self.state/name).read_bytes(), raw)

    def test_clean_source_return_restores_writer_ownership_to_source(self):
        contract = self.execution_write_contract()
        _, _, _, call = self.start_execution_wire(peer_mode='workspace-write')
        operation_id = call('prepare', **contract)['structuredContent']['operationId']
        self.execution_accept(call, operation_id, 'prepare')
        self.wait_for_execution_review(call, operation_id, stage='target-created')
        basis = call('cancel', operationId=operation_id, reason='Clean stop before intake')['structuredContent']['reconciliationBasis']
        call('reconcile', operationId=operation_id, epoch=contract['epoch'], expectedRevision=contract['expectedRevision'],
             recordRevision=basis['recordRevision'], recordSha256=basis['recordSha256'],
             leaseSha256=basis['leaseSha256'], deadlineMs=int(time.time() * 1000) + 15000)
        self.execution_accept(call, operation_id, 'external-known-stopped')
        self.execution_at_phase(call, operation_id, 'external-source-retained')
        state = self.direct_state_caller()('inspect_task_state', applicationGraph=True)['structuredContent']
        own = state['executionOwnership']
        self.assertEqual((own['state'], own['writerOwnership'], own['sourceWriterRelinquished'],
                          own['delegatedCheckpointOutputs'], own['reservedCheckpointOutputs'],
                          state['applicationGraph']['nodes'][0]['properties']['state'],
                          state['applicationGraph']['nodes'][0]['properties']['writerOwnership']),
                         ('observed', 'source', False, [], [], 'active', 'source'))
        self.assertTrue(any(e['type'] == 'has-next-action' for e in state['applicationGraph']['edges']))

    def test_concurrent_prepare_race_reserves_overlapping_output_atomically_and_allows_independent(self):
        base = int(time.time() * 1000)
        self.native_context()
        write_fixture_json(self.work / 'drain.json', {'fixture': True, 'meaning': 'no concurrent writer'})
        self.assert_bound(self.native_input_preview()['epoch'], 0, result='Two outputs', inputs=['drain.json'],
                          outputs=[{'path': 'review.json'}, {'path': 'other.json'}], nextAction='Handoff', canContinue=True)
        status = self.native_input_preview()
        contract = dict(epoch=status['epoch'], expectedRevision=status['revision'], scopeRef='fixed-review', model='fixture',
                        intake='Inspect.', continuation='Cont.', postRelease='Post.', deadlineMs=base + 20000,
                        authoritySourceRef='native-user-input:fixture', quiescenceSourceRef='drain.json', sandbox='workspace-write',
                        writeScope={'authoritySourceRef': 'drain.json', 'outputs': [{'path': 'review.json', 'expectedSha256': None, 'expectedEffect': 'Write'}]})
        _, _, _, call = self.start_execution_wire(peer_mode='independent-writers')
        op_a = call('prepare', **{**contract, 'scopeRef': 'race-scope-a', 'deadlineMs': base + 40000})['structuredContent']['operationId']
        op_b = call('prepare', **{**contract, 'scopeRef': 'race-scope-b', 'deadlineMs': base + 30000})['structuredContent']['operationId']
        for op_id, ref in ((op_a, 'race-a'), (op_b, 'race-b')):
            self.execution_review(call, op_id, self.wait_for_execution_review(call, op_id, stage='prepare')['reviewRequest'], 'allow', ref)
        def settle(op_id):
            row = self.execution_until(call, op_id, lambda r: r['phase'] in ('awaiting-intake-review', 'held') or (r.get('reviewRequest') or {}).get('stage') == 'target-created')
            if (row.get('reviewRequest') or {}).get('stage') == 'target-created':
                self.execution_accept(call, op_id, 'target-created')
                row = self.execution_until(call, op_id, lambda r: r['phase'] in ('awaiting-intake-review', 'held'))
            return row
        end_a, end_b = settle(op_a), settle(op_b)
        winner, loser = (end_a, end_b) if end_a['phase'] == 'awaiting-intake-review' else (end_b, end_a)
        self.assertEqual((winner['phase'], loser['phase'], loser['failure'], len([r for r in self.execution_wire() if r['method'] == 'thread/start'])),
                         ('awaiting-intake-review', 'held', 'SCOPE_BUSY', 1))
        op_c = self.execution_intake(call, {**contract, 'scopeRef': 'indep-c', 'deadlineMs': base + 35000,
            'writeScope': {'authoritySourceRef': 'drain.json', 'outputs': [{'path': 'other.json', 'expectedSha256': None, 'expectedEffect': 'Other'}]}})
        self.assertEqual(call('inspect', operationId=op_c)['structuredContent']['phase'], 'awaiting-intake-review')
        intakes = [row['threadId'] for row in self.execution_wire() if row['method'] == 'turn/start']
        self.assertEqual((len(intakes), len(set(intakes))), (2, 2))

    def test_execution_ownership_remains_bounded_under_large_history(self):
        contract = self.execution_write_contract()
        exec_dir = self.state / 'native-executions' / hashlib.sha256(
            json.dumps({'threadId': self.turn_metadata['thread_id'], 'cwd': str(self.work.resolve())}, separators=(',', ':')).encode()
        ).hexdigest()
        exec_dir.mkdir(parents=True, exist_ok=True)
        seed_script = r'''
const {openCarrierRecorder}=require(process.argv[1]),crypto=require('node:crypto'),hash=v=>crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');
const [dbPath,srcId,cwd]=process.argv.slice(2),rw=openCarrierRecorder({path:dbPath,create:true});
const src={kind:'codex-mcp-request-metadata',threadId:srcId,sessionTreeId:srcId,turnId:'t0',callId:'c0'};
const closed={closed:true,primaryProcessClosed:true,exitObserved:true,closeObserved:true,exitCode:0,forced:false,signal:null,pid:2222,recoveryRequired:false,terminationAttempt:null};
const outs=p=>Array.from({length:12},(_,i)=>({path:`${p}-${i}.json`,expectedSha256:null,expectedEffect:'W'}));
const delegate=(sid,tid,target,dl,extra=[])=>{
  const plan={scopeRef:sid,cwd,deadlineMs:dl,sandbox:'workspace-write',intake:sid,writeScope:{authoritySourceRef:'drain.json',outputs:[...extra,...outs(sid)]}};
  const pd=hash({plan,source:src,basis:{epoch:sid}}),init={kind:'external-source-handoff/v1',transferId:tid,scopeRef:sid,plan,source:src,basis:{epoch:sid},planDigest:pd,writer:'source',writerThreadId:srcId,phase:'prepared'};
  const b=rw.beginWithScope(tid,pd,init);
  const c=rw.compareAndSet(tid,b.revision,{...init,phase:'external-completed',writer:'target',writerThreadId:target,target:{threadId:target},connection:{connectionId:'c-'+sid,hostVersion:'f'},turnStarts:3,sourceRecovery:'controller-owned',pendingEffect:null,release:{kind:'cooperative-duty-release',sourceThreadId:srcId,callId:'c0',epoch:sid},firstContinuation:{threadId:target,turnId:'tc',terminal:'completed'},postReleaseTurn:{threadId:target,turnId:'tp',terminal:'completed',observedAfterRelease:true,events:[{method:'item/completed'}]},verification:{prepare:'e1',targetCreated:'e2',commit:'e3',release:'e4',result:'e5',closed:'e6'},nativeClosed:closed},b.lease);
  rw.settleExternal(tid,c.revision,c.lease);
};
delegate('old-delegated-review','t-del-old','target-old',9000000,[{path:'review.json',expectedSha256:null,expectedEffect:'D'}]);
for(let i=0;i<250;i++){
  const sid=`hist-scope-${i}`,tid=`hist-transfer-${i}`;
  if(i>=205){delegate(sid,tid,`target-${i}`,500000-i);continue;}
  const plan={scopeRef:sid,cwd,deadlineMs:500000-i,sandbox:'workspace-write',intake:sid,writeScope:{authoritySourceRef:'drain.json',outputs:outs(sid)}};
  const pd=hash({plan,source:src,basis:{epoch:sid}}),init={kind:'external-source-handoff/v1',transferId:tid,scopeRef:sid,plan,source:src,basis:{epoch:sid},planDigest:pd,writer:'source',writerThreadId:srcId,phase:'prepared'};
  const b=rw.beginWithScope(tid,pd,init),c=rw.compareAndSet(tid,b.revision,{...init,phase:'held',sourceRecovery:'retained',pendingEffect:null,continuationTurn:null,failure:{writerTransferred:false,targetThreadId:null}},b.lease);
  rw.settleFailedTransfer(tid,c.revision,c.lease,{kind:'failed-transfer',originalPhase:'held',originalPendingEffect:null,originalFailure:{writerTransferred:false,targetThreadId:null},connection:{connectionId:'c-'+i,hostVersion:'f'},sourceReadDigest:'a'.repeat(64),targetReadDigest:null,verificationSourceRef:'chk',evidenceRefs:{priorAttempt:'p',effects:'e',sourceRecovery:'s',target:'t'}});
}
rw.close();
'''
        seeded = subprocess.run(['node', '-e', seed_script, str(ROOT / 'plugins/yiyuan-accord-codex/runtime/carrier-recorder.cjs'),
                                 str(exec_dir / 'carrier.sqlite'), self.turn_metadata['thread_id'], str(self.work)],
                                cwd=ROOT, text=True, encoding='utf-8', capture_output=True, timeout=30)
        self.assertEqual(seeded.returncode, 0, seeded.stderr)
        _, _, _, call = self.start_execution_wire(peer_mode='workspace-write')
        blocked = call('prepare', **contract)
        self.assertEqual((blocked['isError'], blocked['structuredContent']['reason']), (True, 'WRITER_CONFLICT'))
        inspector = self.direct_state_caller()
        plain = inspector('inspect_task_state')
        self.assertFalse(plain['isError'], plain)
        self.assertLess(len(json.dumps(plain['structuredContent']).encode('utf-8')), 32 * 1024)
        own = plain['structuredContent']['executionOwnership']
        self.assertEqual((own['state'], own['writerOwnership'], own['delegatedCheckpointOutputs'], own['counts']['scopes'], own['counts']['delegated'], own['counts']['preparing']),
                         ('observed', 'delegated', ['review.json'], 251, 46, 0))
        self.assertLessEqual(len(own['relevantScopes']), 8)
        self.assertEqual(own['omittedScopes'], 251 - len(own['relevantScopes']))
        self.assertIn('old-delegated-review', [r['scopeRef'] for r in own['relevantScopes']])
        self.assertTrue(all(len(r['writeOutputs']) <= 8 for r in own['relevantScopes']))
        graphed = inspector('inspect_task_state', applicationGraph=True)
        self.assertEqual((graphed['isError'], graphed['structuredContent']['applicationGraph']['nodes'][0]['properties']['writerOwnership'],
                          graphed['structuredContent']['applicationGraph']['nodes'][0]['properties']['state']),
                         (False, 'delegated', 'held'))
        link_work = self.root / 'work-link'
        if os.name == 'nt':
            subprocess.run(['cmd', '/c', 'mklink', '/J', str(link_work), str(self.work)],
                           check=True, capture_output=True)
        else:
            os.symlink(self.work, link_work, target_is_directory=True)
        try:
            saved_work = self.work
            self.work = link_work
            try:
                linked = inspector('inspect_task_state', applicationGraph=True)['structuredContent']
            finally:
                self.work = saved_work
            linked_own = linked['executionOwnership']
            self.assertEqual((linked_own['state'], linked_own['writerOwnership'], linked_own['delegatedCheckpointOutputs']),
                             ('observed', 'delegated', ['review.json']))
            self.assertEqual((linked['applicationGraph']['state'], linked['applicationGraph']['reason']),
                             ('unavailable', 'native-input-basis-unavailable'))
        finally:
            if os.name == 'nt':
                if link_work.exists():
                    os.rmdir(link_work)
            elif link_work.is_symlink():
                link_work.unlink()

    def test_windows_equivalent_case_identity_and_ambiguous_split_fail_closed(self):
        contract = self.execution_write_contract()
        tid = self.turn_metadata['thread_id']
        exec_root = self.state / 'native-executions'
        exec_root.mkdir(parents=True, exist_ok=True)
        resolved_work = str(self.work.resolve())
        alt_work = resolved_work.upper() if os.name == 'nt' else resolved_work
        legacy_dir = exec_root / hashlib.sha256(
            json.dumps({'threadId': tid, 'cwd': alt_work}, separators=(',', ':')).encode()
        ).hexdigest()
        legacy_dir.mkdir(parents=True, exist_ok=True)
        seed_js = r'''
const {openCarrierRecorder}=require(process.argv[1]),crypto=require('node:crypto'),hash=v=>crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');
const [dbPath,srcId,cwd]=process.argv.slice(2),rw=openCarrierRecorder({path:dbPath,create:true});
const src={kind:'codex-mcp-request-metadata',threadId:srcId,sessionTreeId:srcId,turnId:'t0',callId:'c0'};
const closed={closed:true,primaryProcessClosed:true,exitObserved:true,closeObserved:true,exitCode:0,forced:false,signal:null,pid:2222,recoveryRequired:false,terminationAttempt:null};
const plan={scopeRef:'legacy-case',cwd,deadlineMs:1000,sandbox:'workspace-write',intake:'s',writeScope:{authoritySourceRef:'drain.json',outputs:[{path:'review.json',expectedSha256:null,expectedEffect:'W'}]}};
const pd=hash({plan,source:src,basis:{epoch:'e'}}),init={kind:'external-source-handoff/v1',transferId:'t-legacy',scopeRef:'legacy-case',plan,source:src,basis:{epoch:'e'},planDigest:pd,writer:'source',writerThreadId:srcId,phase:'prepared'};
const b=rw.beginWithScope('t-legacy',pd,init);
const c=rw.compareAndSet('t-legacy',b.revision,{...init,phase:'external-completed',writer:'target',writerThreadId:'target-legacy',target:{threadId:'target-legacy'},connection:{connectionId:'c',hostVersion:'f'},turnStarts:3,sourceRecovery:'controller-owned',pendingEffect:null,release:{kind:'cooperative-duty-release',sourceThreadId:srcId,callId:'c0',epoch:'e'},firstContinuation:{threadId:'target-legacy',turnId:'tc',terminal:'completed'},postReleaseTurn:{threadId:'target-legacy',turnId:'tp',terminal:'completed',observedAfterRelease:true,events:[{method:'item/completed'}]},verification:{prepare:'e1',targetCreated:'e2',commit:'e3',release:'e4',result:'e5',closed:'e6'},nativeClosed:closed},b.lease);
rw.settleExternal('t-legacy',c.revision,c.lease);
rw.close();
'''
        subprocess.run(['node', '-e', seed_js, str(ROOT / 'plugins/yiyuan-accord-codex/runtime/carrier-recorder.cjs'),
                        str(legacy_dir / 'carrier.sqlite'), tid, alt_work], check=True, cwd=ROOT, timeout=15)
        inspector = self.direct_state_caller()
        res = inspector('inspect_task_state', applicationGraph=True)['structuredContent']
        self.assertEqual((res['executionOwnership']['state'], res['executionOwnership']['writerOwnership'],
                          res['executionOwnership']['delegatedCheckpointOutputs'],
                          res['applicationGraph']['nodes'][0]['properties']['writerOwnership'],
                          res['applicationGraph']['nodes'][0]['properties']['state']),
                         ('observed', 'delegated', ['review.json'], 'delegated', 'held'))
        _, _, _, call = self.start_execution_wire(peer_mode='workspace-write')
        blocked = call('prepare', **contract)
        self.assertEqual((blocked['isError'], blocked['structuredContent']['reason']), (True, 'WRITER_CONFLICT'))
        self.assertEqual(len([p for p in exec_root.iterdir() if p.is_dir()]), 1)

        if os.name == 'nt':
            foreign_cwd = resolved_work.lower()
            for i in range(258):
                other_thread = f'other-thread-{i}'
                other_dir = exec_root / hashlib.sha256(json.dumps(
                    {'threadId': other_thread, 'cwd': foreign_cwd}, separators=(',', ':')
                ).encode()).hexdigest()
                other_op = other_dir / '11111111-1111-4111-8111-111111111111'
                other_op.mkdir(parents=True, exist_ok=True)
                write_fixture_json(other_op / 'status.json', {
                    'source': {'threadId': other_thread}, 'workspace': {'cwd': foreign_cwd},
                })
            for name, contents in (
                ('carrier.sqlite', b'not-a-sqlite-file'),
                ('22222222-2222-4222-8222-222222222222/status.json', b'{broken'),
            ):
                other_thread = f'damaged-{name}'
                other_hash = hashlib.sha256(json.dumps(
                    {'threadId': other_thread, 'cwd': foreign_cwd}, separators=(',', ':')
                ).encode()).hexdigest()
                damaged = exec_root / other_hash / name
                damaged.parent.mkdir(parents=True, exist_ok=True)
                damaged.write_bytes(contents)
                ownership = inspector('inspect_task_state')['structuredContent']['executionOwnership']
                self.assertEqual((ownership['writerOwnership'], ownership['reason']),
                                 ('unknown', 'AMBIGUOUS_EXECUTION_OWNERSHIP'))
                if name != 'carrier.sqlite':
                    subprocess.run(['node', '-e', seed_js, str(RECORDER), str(damaged.parent.parent / 'carrier.sqlite'),
                                    other_thread, foreign_cwd], check=True, cwd=ROOT, timeout=15)
                else:
                    write_fixture_json(exec_root / f'{other_hash}.binding.json', {
                        'schema': 'yiyuan-accord-execution-binding/v1', 'threadId': other_thread,
                        'canonicalKey': foreign_cwd, 'dirName': other_hash, 'workspaceKey': foreign_cwd,
                    })
            res_many = inspector('inspect_task_state', applicationGraph=True)['structuredContent']
            self.assertEqual((res_many['executionOwnership']['state'], res_many['executionOwnership']['writerOwnership'],
                              res_many['executionOwnership']['delegatedCheckpointOutputs']),
                             ('observed', 'delegated', ['review.json']))

            canon_dir = exec_root / hashlib.sha256(
                json.dumps({'threadId': tid, 'cwd': resolved_work.lower()}, separators=(',', ':')).encode()
            ).hexdigest()
            canon_dir.mkdir(parents=True, exist_ok=True)
            subprocess.run(['node', '-e', seed_js, str(ROOT / 'plugins/yiyuan-accord-codex/runtime/carrier-recorder.cjs'),
                            str(canon_dir / 'carrier.sqlite'), tid, resolved_work.lower()], check=True, cwd=ROOT, timeout=15)
            amb = inspector('inspect_task_state', applicationGraph=True)['structuredContent']
            self.assertEqual((amb['executionOwnership']['state'], amb['executionOwnership']['reason'],
                              amb['executionOwnership']['writerOwnership'],
                              amb['applicationGraph']['nodes'][0]['properties']['writerOwnership'],
                              amb['applicationGraph']['nodes'][0]['properties']['state']),
                             ('unavailable', 'AMBIGUOUS_EXECUTION_OWNERSHIP', 'unknown', 'unknown', 'held'))
            self.assertFalse(any(e['type'] == 'has-next-action' for e in amb['applicationGraph']['edges']))
            amb_prep = call('prepare', **contract)
            self.assertEqual((amb_prep['isError'], amb_prep['structuredContent']['reason']), (True, 'AMBIGUOUS_EXECUTION_OWNERSHIP'))

    def test_async_recovery_rereads_writer_ownership_against_final_checkpoint(self):
        self.native_context()
        write_fixture_json(self.work / 'drain.json', {'fixture': True, 'meaning': 'no concurrent writer'})
        self.assert_bound(self.native_input_preview()['epoch'], 0, result='Async test', inputs=['drain.json'],
                          outputs=[{'path': 'review.json'}], nextAction='Handoff', canContinue=True)
        transcript = self.rollout_path()
        append_assistant_padding(transcript, 62, 512 * 1024)
        self.append_unproved_composer('next-human-turn', finish_previous=True)
        self.submit_native_text('Continue async recovery test.')
        self.assert_bound(self.read_receipt()['epoch'], 1, result='Async test', inputs=['drain.json'],
                          outputs=[{'path': 'review.json'}], nextAction='Handoff', canContinue=True)
        append_assistant_padding(transcript, 5, 512 * 1024)
        driver = r'''
const path=require('node:path'),crypto=require('node:crypto'),fs=require('node:fs');
const [mcpPath,chkPath,recPath,cwd,threadId,turnId,sessionId,model,hostVersion]=process.argv.slice(1);
const {inspectNativeState}=require(mcpPath),{recoverLongInput}=require(chkPath),{openCarrierRecorder}=require(recPath);
const hash=v=>crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');
const dbDir=()=>{const dk=process.platform==='win32'?fs.realpathSync(cwd).toLowerCase():fs.realpathSync(cwd);return path.join(process.env.YIYUAN_ACCORD_TASK_STATE_DIR,'native-executions',hash({threadId,cwd:dk}));};
const seedDelegated=()=>{
  const dir=dbDir();
  fs.mkdirSync(dir,{recursive:true});
  const rw=openCarrierRecorder({path:path.join(dir,'carrier.sqlite'),create:true});
  const src={kind:'codex-mcp-request-metadata',threadId,sessionTreeId:sessionId,turnId,callId:'c0'},closed={closed:true,primaryProcessClosed:true,exitObserved:true,closeObserved:true,exitCode:0,forced:false,signal:null,pid:3333,recoveryRequired:false,terminationAttempt:null};
  const plan={scopeRef:'async-scope',cwd,deadlineMs:1000,sandbox:'workspace-write',intake:'s',writeScope:{authoritySourceRef:'drain.json',outputs:[{path:'review.json',expectedSha256:null,expectedEffect:'W'}]}};
  const pd=hash({plan,source:src,basis:{epoch:'e'}}),init={kind:'external-source-handoff/v1',transferId:'t-async',scopeRef:'async-scope',plan,source:src,basis:{epoch:'e'},planDigest:pd,writer:'source',writerThreadId:threadId,phase:'prepared'};
  const b=rw.beginWithScope('t-async',pd,init);
  const c=rw.compareAndSet('t-async',b.revision,{...init,phase:'external-completed',writer:'target',writerThreadId:'target-async',target:{threadId:'target-async'},connection:{connectionId:'c',hostVersion:'f'},turnStarts:3,sourceRecovery:'controller-owned',pendingEffect:null,release:{kind:'cooperative-duty-release',sourceThreadId:threadId,callId:'c0',epoch:'e'},firstContinuation:{threadId:'target-async',turnId:'tc',terminal:'completed'},postReleaseTurn:{threadId:'target-async',turnId:'tp',terminal:'completed',observedAfterRelease:true,events:[{method:'item/completed'}]},verification:{prepare:'e1',targetCreated:'e2',commit:'e3',release:'e4',result:'e5',closed:'e6'},nativeClosed:closed},b.lease);
  rw.settleExternal('t-async',c.revision,c.lease);
  rw.close();
};
let seeded=false,ordinaryRecovered=false,graphRecovered=false,phase='ordinary';
const recover=async req=>{
  if(phase==='ordinary') ordinaryRecovered=true; else graphRecovered=true;
  if(!seeded){seeded=true;seedDelegated();}
  return recoverLongInput(req,()=>{});
};
const mkParams=(args)=>({name:'inspect_task_state',arguments:{cwd,...args},_meta:{callId:'c1','x-codex-turn-metadata':{thread_id:threadId,session_id:sessionId,turn_id:turnId,model,codex_version:hostVersion}}});
(async()=>{
  const ordinary=await inspectNativeState(mkParams({includeNativeInputs:true}),'fixture',recover);
  fs.rmSync(dbDir(),{recursive:true,force:true});
  seeded=false;
  phase='graph';
  const graph=await inspectNativeState(mkParams({applicationGraph:true}),'fixture',recover);
  console.log(JSON.stringify({ordinaryRecovered,graphRecovered,ordinary:ordinary.value,graph:graph.value}));
})();
'''
        run = subprocess.run(['node', '-e', driver,
                              str(ROOT / 'plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs'),
                              str(ROOT / 'plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs'),
                              str(ROOT / 'plugins/yiyuan-accord-codex/runtime/carrier-recorder.cjs'),
                              str(self.work), self.turn_metadata['thread_id'], self.turn_metadata['turn_id'],
                              self.turn_metadata['session_id'], self.turn_metadata['model'],
                              self.turn_metadata['codex_version']],
                             cwd=ROOT, env=self.env, text=True, encoding='utf-8', capture_output=True, timeout=20)
        self.assertEqual(run.returncode, 0, run.stderr)
        data = json.loads(run.stdout)
        self.assertTrue(data['ordinaryRecovered'], data)
        self.assertTrue(data['graphRecovered'], data)
        for view in (data['ordinary'], data['graph']):
            self.assertEqual((view['executionOwnership']['state'], view['executionOwnership']['writerOwnership'],
                              view['executionOwnership']['delegatedCheckpointOutputs']),
                             ('observed', 'delegated', ['review.json']))
        g = data['graph']['applicationGraph']
        self.assertEqual((g['state'], g['nodes'][0]['properties']['writerOwnership'], g['nodes'][0]['properties']['state']),
                         ('observed', 'delegated', 'held'))
        self.assertFalse(any(e['type'] == 'has-next-action' for e in g['edges']))

    def test_unsafe_carrier_sqlite_without_status_json_fails_closed(self):
        self.execution_write_contract()
        tid = self.turn_metadata['thread_id']
        resolved_work = str(self.work.resolve())
        canon_key = resolved_work.lower() if os.name == 'nt' else resolved_work
        canon_dir = self.state / 'native-executions' / hashlib.sha256(
            json.dumps({'threadId': tid, 'cwd': canon_key}, separators=(',', ':')).encode()
        ).hexdigest()
        canon_dir.mkdir(parents=True, exist_ok=True)
        db_path = canon_dir / 'carrier.sqlite'
        db_path.mkdir()
        inspector = self.direct_state_caller()
        bad_dir = inspector('inspect_task_state', applicationGraph=True)['structuredContent']
        self.assertEqual((bad_dir['executionOwnership']['state'], bad_dir['executionOwnership']['reason'],
                          bad_dir['executionOwnership']['writerOwnership'],
                          bad_dir['applicationGraph']['nodes'][0]['properties']['writerOwnership'],
                          bad_dir['applicationGraph']['nodes'][0]['properties']['state']),
                         ('unavailable', 'DATABASE_PATH_UNSAFE', 'unknown', 'unknown', 'held'))
        self.assertFalse(any(e['type'] == 'has-next-action' for e in bad_dir['applicationGraph']['edges']))
        db_path.rmdir()
        try:
            os.symlink(self.root / 'missing-carrier.sqlite', db_path)
        except OSError:
            return
        dangling = inspector('inspect_task_state', applicationGraph=True)['structuredContent']
        self.assertEqual((dangling['executionOwnership']['state'], dangling['executionOwnership']['reason'],
                          dangling['executionOwnership']['writerOwnership'],
                          dangling['applicationGraph']['nodes'][0]['properties']['writerOwnership'],
                          dangling['applicationGraph']['nodes'][0]['properties']['state']),
                         ('unavailable', 'DATABASE_PATH_UNSAFE', 'unknown', 'unknown', 'held'))
        self.assertFalse(any(e['type'] == 'has-next-action' for e in dangling['applicationGraph']['edges']))

    def test_windows_legacy_mixed_case_scope_single_writer_and_budget_exhaustion(self):
        self.native_context()
        write_fixture_json(self.work / 'drain.json', {'fixture': True, 'meaning': 'no concurrent writer'})
        epoch = self.native_input_preview()['epoch']
        self.assert_bound(epoch, 0, result='Read-only handoff', inputs=['drain.json'],
                          outputs=[{'path': 'review.json'}], nextAction='Review', canContinue=True)
        tid = self.turn_metadata['thread_id']
        resolved_work = str(self.work.resolve())
        mixed_work = ''.join(ch.upper() if i % 2 else ch.lower() for i, ch in enumerate(resolved_work)) if os.name == 'nt' else resolved_work
        canon_key = resolved_work.lower() if os.name == 'nt' else resolved_work
        canon_hash = hashlib.sha256(json.dumps({'threadId': tid, 'cwd': canon_key}, separators=(',', ':')).encode()).hexdigest()
        exec_root = self.state / 'native-executions'
        legacy_dir = exec_root / hashlib.sha256(
            json.dumps({'threadId': tid, 'cwd': mixed_work}, separators=(',', ':')).encode()
        ).hexdigest()
        legacy_dir.mkdir(parents=True, exist_ok=True)
        seed_js = r'''
const {openCarrierRecorder}=require(process.argv[1]),crypto=require('node:crypto'),hash=v=>crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');
const [dbPath,srcId,cwd,canonKey]=process.argv.slice(2),rw=openCarrierRecorder({path:dbPath,create:true});
const src={kind:'codex-mcp-request-metadata',threadId:srcId,sessionTreeId:srcId,turnId:'t0',callId:'c0'};
const closed={closed:true,primaryProcessClosed:true,exitObserved:true,closeObserved:true,exitCode:0,forced:false,signal:null,pid:4444,recoveryRequired:false,terminationAttempt:null};
const roRef=hash({threadId:srcId,cwd,scope:'ro-scope'});
const plan={scopeRef:roRef,cwd,deadlineMs:1000,sandbox:'read-only',intake:'ro'},pd=hash({plan,source:src,basis:{epoch:'e'}});
const init={kind:'external-source-handoff/v1',transferId:'t-ro-legacy',scopeRef:roRef,plan,source:src,basis:{epoch:'e'},planDigest:pd,writer:'source',writerThreadId:srcId,phase:'prepared'};
const b=rw.beginWithScope('t-ro-legacy',pd,init);
const c=rw.compareAndSet('t-ro-legacy',b.revision,{...init,phase:'external-completed',writer:'target',writerThreadId:'target-legacy',target:{threadId:'target-legacy'},connection:{connectionId:'c',hostVersion:'f'},turnStarts:3,sourceRecovery:'controller-owned',pendingEffect:null,release:{kind:'cooperative-duty-release',sourceThreadId:srcId,callId:'c0',epoch:'e'},firstContinuation:{threadId:'target-legacy',turnId:'tc',terminal:'completed'},postReleaseTurn:{threadId:'target-legacy',turnId:'tp',terminal:'completed',observedAfterRelease:true,events:[{method:'item/completed'}]},verification:{prepare:'p',targetCreated:'tc',commit:'cm',release:'rl',result:'rs',closed:'cl'},nativeClosed:closed},b.lease);
rw.settleExternal('t-ro-legacy',c.revision,c.lease);
if (canonKey && canonKey !== cwd) {
  for (const [idx, scopeCwd] of [[1, cwd], [2, canonKey]]) {
    const ambRef=hash({threadId:srcId,cwd:scopeCwd,scope:'amb-ro-scope'});
    const aPlan={scopeRef:ambRef,cwd:scopeCwd,deadlineMs:1000,sandbox:'read-only',intake:'ro'},aPd=hash({plan:aPlan,source:src,basis:{epoch:'e'}});
    rw.beginWithScope(`t-amb-${idx}`,aPd,{kind:'external-source-handoff/v1',transferId:`t-amb-${idx}`,scopeRef:ambRef,plan:aPlan,source:src,basis:{epoch:'e'},planDigest:aPd,writer:'source',writerThreadId:srcId,phase:'prepared'});
  }
}
rw.close();
'''
        subprocess.run(['node', '-e', seed_js, str(ROOT / 'plugins/yiyuan-accord-codex/runtime/carrier-recorder.cjs'),
                        str(legacy_dir / 'carrier.sqlite'), tid, mixed_work, canon_key], check=True, cwd=ROOT, timeout=15)
        ro_plan = {'epoch': epoch, 'expectedRevision': 1, 'deadlineMs': int(time.time() * 1000) + 20000,
                   'model': 'fixture-target', 'intake': 'i', 'continuation': 'c', 'postRelease': 'p',
                   'authoritySourceRef': 'drain.json', 'quiescenceSourceRef': 'drain.json', 'sandbox': 'read-only'}
        _, _, _, call = self.start_execution_wire()
        blocked = call('prepare', scopeRef='ro-scope', **ro_plan)
        self.assertEqual((blocked['isError'], blocked['structuredContent']['reason']), (True, 'WRITER_CONFLICT'))
        if os.name == 'nt':
            amb_scope = call('prepare', scopeRef='amb-ro-scope', **ro_plan)
            self.assertEqual((amb_scope['isError'], amb_scope['structuredContent']['reason']),
                             (True, 'AMBIGUOUS_EXECUTION_OWNERSHIP'))

        prep = call('prepare', scopeRef='fresh-ro-scope', **ro_plan)
        self.assertFalse(prep['isError'], prep)
        prep_op = prep['structuredContent']['operationId']
        binding_file = exec_root / f'{canon_hash}.binding.json'
        if os.name == 'nt':
            self.execution_accept(call, prep_op, 'prepare')
            self.execution_accept(call, prep_op, 'target-created')
            self.execution_at_phase(call, prep_op, 'awaiting-intake-review')
            inspected_live = call('inspect', operationId=prep_op, applicationGraph=True)
            self.assertFalse(inspected_live['isError'], inspected_live)
            expected_legacy_fresh_ref = hashlib.sha256(json.dumps(
                {'threadId': tid, 'cwd': mixed_work, 'scope': 'fresh-ro-scope'}, separators=(',', ':')
            ).encode()).hexdigest()
            rec_obs = inspected_live['structuredContent']['applicationGraph']['sources']['recorder']['observation']
            self.assertEqual(rec_obs['scopeRef'], expected_legacy_fresh_ref)
            check_db_js = r'''
const {DatabaseSync} = require('node:sqlite');
const db = new DatabaseSync(process.argv[1], {readOnly: true});
const s = db.prepare('SELECT scope_ref, writer_thread_id, active_transfer_id FROM scopes WHERE scope_ref = ?').get(process.argv[2]);
const t = db.prepare('SELECT transfer_id, scope_ref, settled FROM transfers WHERE scope_ref = ?').get(process.argv[2]);
db.close();
console.log(JSON.stringify({s, t}));
'''
            db_check = subprocess.run(['node', '-e', check_db_js, str(legacy_dir / 'carrier.sqlite'),
                                       expected_legacy_fresh_ref], check=True, cwd=ROOT, text=True, capture_output=True, timeout=10)
            db_rows = json.loads(db_check.stdout)
            self.assertEqual((db_rows['s']['scope_ref'], db_rows['t']['transfer_id']),
                             (expected_legacy_fresh_ref, prep_op))
            busy_fresh = call('prepare', scopeRef='fresh-ro-scope', **ro_plan)
            self.assertEqual((busy_fresh['isError'], busy_fresh['structuredContent']['reason']), (True, 'SCOPE_BUSY'))

            self.assertTrue(binding_file.is_file())
            binding_doc = json.loads(binding_file.read_text(encoding='utf-8'))
            self.assertEqual((binding_doc['dirName'], binding_doc['workspaceKey']), (legacy_dir.name, mixed_work))
            inspector = self.direct_state_caller()
            fast_ok = inspector('inspect_task_state', applicationGraph=True)['structuredContent']
            self.assertEqual((fast_ok['executionOwnership']['state'], fast_ok['executionOwnership']['writerOwnership'],
                              fast_ok['executionOwnership']['sourceWriterRelinquished'],
                              fast_ok['executionOwnership']['counts']['delegated']),
                             ('observed', 'source', True, 1))

            denied_list = r'''
const fs = require('node:fs'), path = require('node:path');
const {inspectExecutionOwnership} = require(process.argv[1]);
const [state, threadId, cwd, blocked] = process.argv.slice(2), list = fs.readdirSync;
fs.readdirSync = function (target, ...args) {
  if (target === blocked) throw Object.assign(new Error('fixture directory read denied'), {code: 'EACCES'});
  return list.call(this, target, ...args);
};
const observation = inspectExecutionOwnership({threadId}, cwd, state);
console.log(observation.reason);
'''
            opaque_dir = exec_root / hashlib.sha256(b'fixture unreadable store').hexdigest()
            opaque_dir.mkdir()
            for blocked_path in (exec_root, opaque_dir):
                denied = subprocess.run(['node', '-e', denied_list,
                                         str(ROOT / 'plugins/yiyuan-accord-codex/runtime/native-task-execution.cjs'),
                                         str(self.state), tid, resolved_work, str(blocked_path)], check=True,
                                        cwd=ROOT, text=True, capture_output=True, timeout=10)
                self.assertEqual(denied.stdout.strip(), 'AMBIGUOUS_EXECUTION_OWNERSHIP')
            opaque_dir.rmdir()

            # Other-thread bindings establish identity without opening their SQLite databases.
            other_seed = r'''
const {openCarrierRecorder}=require(process.argv[1]),path=require('node:path'),fs=require('node:fs'),crypto=require('node:crypto');
const hash=(v)=>crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');
const [root,canonKey]=process.argv.slice(2);
for(let i=0;i<65;i++){
  const ot=`other-thread-${i}`;
  const h=hash({threadId:ot,cwd:canonKey});
  const d=path.join(root,h);fs.mkdirSync(d,{recursive:true});
  openCarrierRecorder({path:path.join(d,'carrier.sqlite'),create:true}).close();
  fs.writeFileSync(path.join(root,`${h}.binding.json`),JSON.stringify({
    schema:'yiyuan-accord-execution-binding/v1',threadId:ot,canonicalKey:canonKey,dirName:h,workspaceKey:canonKey,
  }));
}
'''
            subprocess.run(['node', '-e', other_seed, str(ROOT / 'plugins/yiyuan-accord-codex/runtime/carrier-recorder.cjs'),
                            str(exec_root), canon_key], check=True, cwd=ROOT, timeout=30)
            other_threads_ok = inspector('inspect_task_state', applicationGraph=True)['structuredContent']
            self.assertEqual((other_threads_ok['executionOwnership']['state'],
                              other_threads_ok['executionOwnership']['counts']['delegated']),
                             ('observed', 1))

            # An older client creating a second store with an unlisted case spelling after binding exists fails closed.
            other_mixed = resolved_work[:-1] + (resolved_work[-1].lower() if resolved_work[-1].isupper() else resolved_work[-1].upper())
            if other_mixed == mixed_work or other_mixed == canon_key:
                other_mixed = resolved_work[:-2] + (resolved_work[-2].lower() if resolved_work[-2].isupper() else resolved_work[-2].upper()) + resolved_work[-1]
            second_hash = hashlib.sha256(json.dumps({'threadId': tid, 'cwd': other_mixed}, separators=(',', ':')).encode()).hexdigest()
            second_dir = exec_root / second_hash
            second_dir.mkdir(parents=True, exist_ok=True)
            subprocess.run(['node', '-e', seed_js, str(ROOT / 'plugins/yiyuan-accord-codex/runtime/carrier-recorder.cjs'),
                            str(second_dir / 'carrier.sqlite'), tid, other_mixed, ''], check=True, cwd=ROOT, timeout=15)
            stale_status = second_dir / '33333333-3333-4333-8333-333333333333' / 'status.json'
            stale_status.parent.mkdir()
            write_fixture_json(stale_status, {
                'source': {'threadId': 'unrelated-thread'}, 'workspace': {'cwd': other_mixed},
            })
            amb_after_binding = inspector('inspect_task_state', applicationGraph=True)['structuredContent']
            self.assertEqual((amb_after_binding['executionOwnership']['state'], amb_after_binding['executionOwnership']['reason'],
                              amb_after_binding['executionOwnership']['writerOwnership'],
                              amb_after_binding['applicationGraph']['nodes'][0]['properties']['state']),
                             ('unavailable', 'AMBIGUOUS_EXECUTION_OWNERSHIP', 'unknown', 'held'))
            prep_amb = call('prepare', scopeRef='another-ro', **ro_plan)
            self.assertEqual((prep_amb['isError'], prep_amb['structuredContent']['reason']),
                             (True, 'AMBIGUOUS_EXECUTION_OWNERSHIP'))
            shutil.rmtree(second_dir)

            # Without binding and with 65 opaque raw sqlite dirs, scan hits budget exhaustion -> fail closed.
            raw_seed = r'''
const {openCarrierRecorder}=require(process.argv[1]),path=require('node:path'),fs=require('node:fs');
const root=process.argv[2],hashes=JSON.parse(process.argv[3]);
for(const h of hashes){const d=path.join(root,h);fs.mkdirSync(d,{recursive:true});openCarrierRecorder({path:path.join(d,'carrier.sqlite'),create:true}).close();}
'''
            raw_hashes = []
            idx = 0
            while len(raw_hashes) < 65:
                cand = hashlib.sha256(f'raw-sqlite-{idx}'.encode()).hexdigest()
                idx += 1
                if cand < legacy_dir.name:
                    raw_hashes.append(cand)
            subprocess.run(['node', '-e', raw_seed, str(ROOT / 'plugins/yiyuan-accord-codex/runtime/carrier-recorder.cjs'),
                            str(exec_root), json.dumps(raw_hashes)], check=True, cwd=ROOT, timeout=30)
            binding_file.unlink()
            exhausted = inspector('inspect_task_state', applicationGraph=True)['structuredContent']
            self.assertEqual((exhausted['executionOwnership']['state'], exhausted['executionOwnership']['reason'],
                              exhausted['executionOwnership']['writerOwnership'],
                              exhausted['applicationGraph']['nodes'][0]['properties']['state']),
                             ('unavailable', 'AMBIGUOUS_EXECUTION_OWNERSHIP', 'unknown', 'held'))

            # The saved status has the current workspace spelling. The older
            # directory requires its original spelling or a SQLite probe.
            shutil.rmtree(exec_root / raw_hashes[-1])
            saved = json.loads((legacy_dir / prep_op / 'status.json').read_text(encoding='utf-8'))
            self.assertEqual(saved['workspace']['cwd'], str(self.work))
            _, _, _, cold = self.start_execution_wire(direct=True)
            before_hint = cold('inspect', operationId=prep_op)
            self.assertEqual((before_hint['isError'], before_hint['structuredContent']['reason']),
                             (True, 'AMBIGUOUS_EXECUTION_OWNERSHIP'))
            no_hint_exhausted = inspector('inspect_task_state', applicationGraph=True)['structuredContent']
            self.assertEqual((no_hint_exhausted['executionOwnership']['state'],
                              no_hint_exhausted['executionOwnership']['reason']),
                             ('unavailable', 'AMBIGUOUS_EXECUTION_OWNERSHIP'))
            hint_key = hashlib.sha256(json.dumps({'cwd': canon_key, 'session': tid}, separators=(',', ':')).encode()).hexdigest()
            fp = self.state / f'{hint_key}.input.json'
            receipt = json.loads(fp.read_text(encoding='utf-8'))
            self.assertEqual(receipt['nativeContextSource']['sessionId'], tid)
            receipt['nativeContextSource']['cwd'] = mixed_work
            fp.write_text(json.dumps(receipt), encoding='utf-8')
            hint_ok = inspector('inspect_task_state', applicationGraph=True)['structuredContent']
            self.assertEqual((hint_ok['executionOwnership']['state'], hint_ok['executionOwnership']['writerOwnership'],
                              hint_ok['executionOwnership']['sourceWriterRelinquished'],
                              hint_ok['executionOwnership']['counts']['delegated']),
                             ('observed', 'source', True, 1))
            retained = cold('inspect', operationId=prep_op)
            self.assertFalse(retained['isError'], retained)
            self.assertEqual((retained['structuredContent']['operationId'],
                              retained['structuredContent']['controllerState']),
                             (prep_op, 'not-owned-current-process'))


# These two cases specifically inspect Windows process handles/tree termination.
if os.name != 'nt':
    for name in ('test_forced_cleanup_reclaims_exact_owned_descendant',
                 'test_exited_launcher_is_never_signalled_by_stale_pid'):
        delattr(ExternalHandoffTests, name)

if __name__ == "__main__":
    unittest.main()
