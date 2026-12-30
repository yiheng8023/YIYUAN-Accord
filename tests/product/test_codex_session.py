"""Source-session protocol integration; fixed local RPC, no model or host process."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

if __package__:
    from .test_native_state_mcp import assert_fields
else:
    from test_native_state_mcp import assert_fields


ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "runtime" / "codex-session.cjs"


SOURCE_TOOL_FORMAT_SCENARIO = r'''
const {createCodexSourceSession}=require(process.argv[1]);
const tools=JSON.parse(process.argv[2]), original=JSON.stringify(tools), requests=[];
let scope=null,scopeWrites=0;
const connection={transport:{connectionId:'format-fixture',hostVersion:'format-fixture',
  async request(method,params){requests.push({method,params});
    if(method==='thread/start'){
      if(params.dynamicTools.some(tool=>tool.type!=='function'))
        throw Error('dynamic tools must use either canonical or legacy format consistently');
      return {thread:{id:'source',ephemeral:false,status:{type:'idle'}}};}
    return {turn:{id:'turn'}};},waitTerminal(){}},
  async receiveTurnActivity(){return {type:'terminal',terminal:{method:'turn/completed',
    params:{threadId:'source',turn:{id:'turn',status:'completed'}}}};},
  respondRequest(){},replyContext(){},proposalChannel(){}};
const recorder={readScope(){if(!scope)throw Object.assign(Error('missing'),{code:'SCOPE_NOT_FOUND'});
    return scope;},bindScope(ref,id){scopeWrites++;scope={scopeRef:ref,writerThreadId:id,
    activeTransferId:null,token:'fixture'};return {scope};},begin(){},compareAndSet(){},read(){},settle(){}};
(async()=>{let error=null;
  try{const session=createCodexSourceSession({connection,recorder,scopeRef:'scope',
    threadStart:{cwd:'C:/fixture',model:'fixture',dynamicTools:tools},
    planResolver(){},verify(){},current(){},ownerRequest(){}});
    await session.run({input:'format fixture',deadlineMs:Date.now()+2000});}
  catch(e){error={name:e.name,message:e.message,code:e.code};}
  console.log(JSON.stringify({error,requests,scopeWrites,inputUnchanged:JSON.stringify(tools)===original}));
})().catch(e=>{console.error(e);process.exitCode=1});
'''


SCOPE_REQUEST_SCENARIO = r'''
const {createCodexSourceSession}=require(process.argv[1]);
const mode=process.argv[2];
let scope=null,unreadable=false,ownerCalls=0,replies=0,activity=0;
const lose=()=>{if(mode.endsWith('unknown'))unreadable=true;
  else scope={...scope,[mode.endsWith('writer')?'writerThreadId':'token']:'changed'};};
const recorder={readScope(){if(unreadable)throw Error('scope unavailable');
  if(!scope)throw Object.assign(Error('missing'),{code:'SCOPE_NOT_FOUND'});return scope;},
  bindScope(ref,id){scope={scopeRef:ref,writerThreadId:id,activeTransferId:null,token:'one'};
    return {scope};},begin(){},compareAndSet(){},read(){},settle(){}};
const request={id:1,method:'approval/request',params:{threadId:'source',turnId:'turn'}};
const connection={transport:{connectionId:'fixture',hostVersion:'fixture',
  async request(method){return method==='thread/start'?{thread:{id:'source',ephemeral:false}}:{turn:{id:'turn'}};},
  waitTerminal(){}},async receiveTurnActivity(){if(!activity++){
    if(mode.startsWith('before-'))lose();return {type:'request',request};}
    return {type:'terminal',terminal:{method:'turn/completed',
      params:{threadId:'source',turn:{id:'turn',status:'completed'}}}};},
  ownerRequestGuard(){return ()=>{};},
  async respondRequest(){replies++;},replyContext(){},proposalChannel(){}};
const session=createCodexSourceSession({connection,recorder,scopeRef:'scope',
  threadStart:{cwd:'C:/fixture',model:'fixture'},planResolver(){},verify(){},current(){},
  ownerRequest(){ownerCalls++;if(mode.startsWith('during-'))lose();
    return {result:{decision:'approved'}};}});
(async()=>{let code=null,retry=null;
  try{await session.run({input:'fixture',deadlineMs:Date.now()+2000});}
  catch(error){code=error.code;try{await session.run({input:'no replay',deadlineMs:Date.now()+1000});}
    catch(next){retry=next.code;}}
  console.log(JSON.stringify({code,retry,ownerCalls,replies,snapshot:session.snapshot()}));
})().catch(error=>{console.error(error);process.exitCode=1});
'''


NODE_SCENARIO = r'''
const {PassThrough, Writable} = require('node:stream');
const {performance} = require('node:perf_hooks');
const [connectionFile,recorderFile,sessionFile,mode,databasePath,...args]=process.argv.slice(2);
const {createOwnedAppServerConnection} = require(connectionFile);
const {openCarrierRecorder} = require(recorderFile);
const {createCodexSourceSession,CodexSourceSessionError} = require(sessionFile);
const [slowRecordMs, slowReleaseMs, handoffWorkMs] = args.slice(0,3).map(Number);
const targetTools = JSON.parse(args[3]);
const adoptionPrecondition = ['adopt-old-lease', 'adopt-stale-ref',
  'adopt-busy', 'adopt-missing-tools'].includes(mode);
const output = new PassThrough(), sent = [], starts = [], serverResponses = [];
const completedInputs = new Map();
let freshPages=0;
const veto = mode.match(/^(?:after-|resolver-)veto-(.+)$/)?.[1];
const whileApproving = veto?.startsWith('recipient-') && veto.slice('recipient-'.length);
let stopTimer, lateWrite = false, ownerAborted = false, changedBeforeInterrupt = false;
const multipart = mode.includes('ordinary-multi-');
const ordinary = mode.match(/^(?:adopt-)?ordinary-(?:multi-)?(.+)$/)?.[1];
const ordinaryInput = text => multipart ? [{type:'text',text},{type:'text',text:'do not send'}] : text;
let pendingOrdinary, ordinaryCalled = 0, ordinaryAborted = false;
function ordinaryRequest(frame, turnId) {
  const {threadId,input}=frame.params;
  pendingOrdinary={threadId,turnId,input};
  if (ordinary==='earlier') lateNotice('settings',threadId);
  if (ordinary.startsWith('reviewed')) {
    const a={type:'userMessage',id:'a',content:input};
    const b={...a,id:'b',content:[{type:'text',text:'Revise the title only.'}]};
    if (ordinary==='reviewed-incomplete') delete b.content;
    for (const item of [a,b]) emit({method:'item/completed',params:{threadId,turnId,item}});
    pendingOrdinary.correction=b;
  }
  if (ordinary==='repeat'||ordinary==='new-id'||multipart && ['echo','edit','partial'].includes(ordinary)) emit({
    method:ordinary==='repeat'?'item/completed':'item/started',
    params:{threadId,turnId,item:{type:'userMessage',id:ordinary==='new-id'?'seen':'input',content:input}}});
  serverRequest(401,'item/fileChange/requestApproval',{threadId,turnId,itemId:'draft'});
  if (ordinary==='reviewed-buffered') emit({method:'item/completed',params:{
    threadId,turnId,item:{...pendingOrdinary.correction,id:'c'}}});
  if (ordinary==='buffered') lateNotice('queued',threadId);
}
function targetNotice(frame, id) {
  const threadId = frame.params.threadId;
  const finish = status => emit({method:'turn/completed', params:{threadId, turn:{id,status,items:[]}}});
  if (whileApproving) {
    emit({method:'turn/started',params:{threadId,turn:{id}}});
    return serverRequest(205,'approval/request',{threadId,turnId:id});
  }
  const change = () => {
    if (veto==='new-turn') emit({method:'turn/started',params:{threadId,turn:{id:'other-turn'}}});
    if (veto==='closed') { output.end(); return; }
    if (veto==='source-request') serverRequest(901, 'approval/request',
      {threadId:'source-1',turnId:'source-turn-2'});
    else lateNotice(veto==='queue'?'queued':'correction', veto==='peer'?'independent':'source-1');
    if (veto==='terminal' || veto==='peer') return finish('completed');
    if (veto==='new-turn') return;
    if (veto==='lost') return;
    stopTimer=setTimeout(()=>{lateWrite=true;finish('completed')},450);
  };
  if (veto==='owner') serverRequest(205,'approval/request',{threadId,turnId:id});
  if (veto==='ack' || veto==='intake') change();
  else setTimeout(change, 15);
}
let retainedOwner;
let targetTurn = 0, sourceTurn = 0, targetCreated = 0, sourceUnsubscribed = 0, sourceStarted = false;
const originalView = mode.match(/origin-first-(legacy|paged)-(full|events|sent)-([a-z]+)$/);
function sourceEcho(point) {
  if (!originalView) return;
  const change=originalView[3], threadId=change.startsWith('other')?'independent':'source-1';
  if (point==='prior' && change==='earlyqueue' || point==='last' && change.endsWith('queue') && change!=='earlyqueue') {
    if (change==='wrongqueue')
      emit({method:'thread/queue/changed',params:{threadId,turnId:'source-turn-1'}});
    else lateNotice('queued',threadId);
    return;
  }
  const {id:turnId,items}=completedInputs.get('source-1').at(-1);
  const content=items[0].content;
  if (point==='prior' && (change==='order' || change==='identity' || change==='start')) {
    emit({method:'item/started',params:{threadId,turnId,item:{type:'userMessage',
      id:change==='identity'?'previous':'source-original',completedAtMs:null,
      content:change==='start'?[{type:'text',text:'Hold the handoff.'}]:content}}});
  }
  if (point==='last' && ['stable','other','order','raw','duplicate'].includes(change)) {
    const raw=content.filter(x=>x.type==='text').map(x=>({type:'input_text',text:x.text}));
    const item={type:'message',id:'raw-u',role:'user',
      content:['raw','other'].includes(change)?[{type:'input_text',text:'Stop.'}]:raw};
    emit({method:'rawResponseItem/completed',params:{threadId,turnId,item}});
    if(change==='duplicate')emit({method:'rawResponseItem/completed',params:{threadId,turnId,item}});
  }
}
const emit = value => {
  if (originalView && value.params?.threadId === 'source-1' && value.method === 'turn/completed') {
    const tip = completedInputs.get('source-1').at(-1);
    if (originalView[2] !== 'sent') {
      tip.items.push({type:'agentMessage',id:'note',text:'An internal proof only.'});
      if (originalView[2] === 'full') {
        value.params.turn.items = structuredClone(tip.items);
        value.params.turn.itemsView = 'full';
      } else emit({method:'item/completed',
        params:{threadId:'source-1',turnId:tip.id,item:tip.items.at(-1)}});
    }
  }
  output.write(Buffer.from(JSON.stringify(value) + '\n'));
};
const closeEdge = mode.match(/-receiver-closed-(?:legacy|paged)-(readback|next|peer|source)$/)?.[1];
let closeOnRead = false, closedThread;
const response = (frame, result) => queueMicrotask(() => {
  const reply = {jsonrpc:'2.0', id:frame.id, result};
  // A persistent target can close while its final idle snapshot is in flight.
  // Deliver both frames together so the live notice precedes the await continuation.
  const finalRead = closeOnRead && frame.method==='thread/read' && frame.params.threadId==='target-1' &&
    (frame.params.includeTurns || sent.at(-2)?.method==='thread/turns/list');
  const releasing = closeEdge==='source' && frame.method==='thread/unsubscribe';
  if (closedThread || !(finalRead || releasing)) return emit(reply);
  closedThread = closeEdge==='peer' ? 'independent' : frame.params.threadId;
  const notice = {method:'thread/closed',params:{threadId:closedThread}};
  output.write(Buffer.from(JSON.stringify(reply)+'\n'+JSON.stringify(notice)+'\n'));
});
function serverRequest(id, method, params) {
  if (id === 102) {
    if (mode === 'resolver-token-before') {
      storedRecorder.claimScope('fixture-scope', storedRecorder.readScope('fixture-scope'));
    }
    if (mode === 'proposal-no-turn') delete params.turnId;
    if (mode === 'proposal-unscoped') delete params.threadId;
    if (mode === 'proposal-no-call') delete params.callId;
    if (mode === 'proposal-bad-args') params.arguments = {};
    if (mode === 'format-null') params.supportedResultFormat = null;
    if (mode === 'format-structured') params.supportedResultFormat = 'structuredContent';
    if (mode === 'proposal-unknown-format') params.supportedResultFormat = 'other';
    if (mode === 'proposal-extra') params.unsupported = null;
  }
  emit({jsonrpc:'2.0', id, method, params});
}
function invalidateProposalSource() {
  emit({method:'turn/started', params:{threadId:'source-1', turn:{id:'changed-source-turn'}}});
}
function lateNotice(which,threadId='source-1'){
  const change={
    correction:['item/completed',{item:{type:'userMessage',id:'addition'}}],
    starting:['item/started',{item:{type:'userMessage',id:'addition'}}],
    raw:['rawResponseItem/completed',{item:{type:'message',role:'user'}}],
    compact:['item/started',{item:{type:'contextCompaction',id:'compact'}}],
    legacy:['thread/compacted',{}],route:['model/rerouted',{toModel:'other'}],
    settings:['thread/settings/updated',{threadSettings:{model:'other'}}],
    queued:['thread/queue/changed',{}],reverted:['thread/reverted',{}],
    cleared:['thread/goal/cleared',{}],disconnected:['thread/environment/disconnected',{environmentId:'old'}],
    updated:['thread/goal/updated',{}],connected:['thread/environment/connected',{}],
    archived:['thread/archived',{}],deleted:['thread/deleted',{}],
    attachment:['thread/attachment/updated',{}],project:['thread/project/updated',{}],
  }[which];
  const scoped=change[0].startsWith('thread/') && change[0]!=='thread/compacted';
  emit({method:change[0],params:{threadId,...(scoped?{}:{turnId:'source-turn-1'}),...change[1]}});
}
const basis = mode.match(/-basis-(early|acknowledged|active|proposal|terminal|next)-([a-z]+)$/);
function basisNotice(at) {
  if (basis?.[1] !== at || sourceTurn !== 1) return;
  const change = basis[2];
  if (change === 'peer') return lateNotice('cleared', 'other');
  if (change === 'status') return emit({method:'thread/status/changed',
    params:{threadId:'source-1',status:{type:at==='early'?'active':'idle'}}});
  lateNotice(change);
}
function handle(frame) {
  sent.push(frame);
  if (!frame.method) {
    serverResponses.push(frame);
    if (frame.id===401) {
      const {threadId,turnId}=pendingOrdinary;
      return queueMicrotask(()=>emit({method:'turn/completed',params:{
        threadId,turn:{id:turnId,status:'completed',items:[]}}}));
    }
    if (frame.id===205 && whileApproving) {
        queueMicrotask(()=>{
          const threadId='target-1', turnId='target-turn-2';
          const item=completedInputs.get(threadId).at(-1).items[1];
          emit({method:'item/completed',params:{threadId,turnId,item}});
          emit({method:'turn/completed', params:{threadId,turn:{id:turnId,status:'completed',items:[]}}});
        });
    }
    if ((mode === 'retry-success' || mode.startsWith('after-')) && frame.id === 101) {
      sourceEcho('last');
      queueMicrotask(() => emit({method:'turn/completed', params:{threadId:'source-1',
        turn:{id:'source-turn-1', status:'completed', items:[]}}}));
      return;
    }
    if (['decline-send-loss', 'handoff-source-send-loss'].includes(mode) && frame.id === 102)
      throw new Error('decline response send outcome is unknown');
    if (frame.id === 100) queueMicrotask(() => serverRequest(101, 'approval/request', {
      threadId:'source-1', turnId:'source-turn-1', reason:'fixture-owner-decision'}));
    if (frame.id === 101) queueMicrotask(() => {
      basisNotice('proposal');
      if (mode.startsWith('decline-input-')) {
        const threadId='source-1', {id:turnId,items}=completedInputs.get(threadId).at(-1);
        const original={...items[0],id:'a'};
        const text=mode.endsWith('reviewed')?'Revise the title only.':'Hold.';
        const change={...original,id:'b',content:[{type:'text',text}]};
        for (const item of mode.endsWith('reviewed')?[original,change]:[original])
          emit({method:'item/completed',params:{threadId,turnId,item}});
        emit({method:'rawResponseItem/completed',params:{threadId,turnId,
          item:{type:'message',role:'user',content:[{type:'input_text',text}]}}});
      }
      serverRequest(102, 'item/tool/call', {
        threadId:'source-1', turnId:'source-turn-1', callId:'handoff-call',
        tool:'accord_request_handoff', namespace:null,
        arguments:{reason:'Move the fixed task to a fresh carrier.'}});
      if (['handoff-source-queued', 'handoff-source-send-loss'].includes(mode)) serverRequest(105, 'item/tool/call', {
        threadId:'source-1', turnId:'source-turn-1', callId:'queued-context',
        tool:'accord_inspect_context', namespace:null, arguments:{maxAgeMs:30000}});
    });
    if (frame.id === 102 && frame.result?.success === false) {
      queueMicrotask(() => mode === 'decline-then-transfer'
        ? serverRequest(103, 'item/tool/call', {threadId:'source-1', turnId:'source-turn-1',
            callId:'later-handoff-call', tool:'accord_request_handoff', namespace:null,
            arguments:{reason:'New conditions now require a fresh carrier.'}})
        : serverRequest(104, 'owner/work', {threadId:'source-1', turnId:'source-turn-1'}));
      return;
    }
    if (frame.id === 104 || frame.id === 105) queueMicrotask(() => emit({method:'turn/completed',
      params:{threadId:'source-1', turn:{id:'source-turn-1', status:'completed', items:[]}}}));
    if (frame.id === 102 || frame.id === 103) queueMicrotask(async () => {
      if (mode.startsWith('moving-rebind-')) {
        const threadId = mode === 'moving-rebind-peer' ? 'independent' : 'source-1';
        await nativeConnection.transport.request('thread/resume', {threadId}, performance.now()+2000);
      }
      const tool={type:'dynamicToolCall', id:frame.id === 103 ? 'later-handoff-call' : 'handoff-call',
        tool:'accord_request_handoff',namespace:null,status:'completed',success:true,
        contentItems:frame.result.contentItems};
      completedInputs.get('source-1').at(-1).items.push(tool);
      emit({method:'item/completed', params:{threadId:'source-1', turnId:'source-turn-1',item:tool}});
      if (mode.startsWith('moving-notice-')) lateNotice(mode.slice('moving-notice-'.length));
      if (mode.startsWith('fault-source-')) {
        if (mode.endsWith('-before')) invalidateProposalSource();
        return serverRequest(105, 'approval/request', {threadId:'source-1', turnId:'source-turn-1'});
      }
      if (mode === 'handoff-source-queued') return;
      if (mode.startsWith('handoff-source-')) serverRequest(106, 'approval/request', {
        threadId:'unrelated-source', turnId:'other-turn', reason:'not-owned'});
      if (mode === 'handoff-source-context' || mode.startsWith('binding-handoff-source-')) return serverRequest(105, 'item/tool/call', {
        threadId:'source-1', turnId:'source-turn-1', callId:'late-context',
        tool:'accord_inspect_context', namespace:null, arguments:{maxAgeMs:30000}});
      if (['handoff-source-owner', 'handoff-source-owner-failure'].includes(mode)) return serverRequest(105, 'approval/request', {
        threadId:'source-1', turnId:'source-turn-1', reason:'late-owner-decision'});
      if (mode === 'handoff-source-nested') return serverRequest(105, 'item/tool/call', {
        threadId:'source-1', turnId:'source-turn-1', callId:'late-handoff',
        tool:'accord_request_handoff', namespace:null, arguments:{reason:'Must not start a second transfer.'}});
      emit({method:'turn/completed', params:{threadId:'source-1',
        turn:{id:'source-turn-1', status:'completed', items:[]}}});
    });
    if (frame.id === 200) queueMicrotask(() => serverRequest(201, 'item/tool/call', {
      threadId:'target-1', turnId:'target-turn-1', callId:'nested-handoff-call',
      tool:'accord_request_handoff', namespace:null,
      arguments:{reason:'This must wait until adoption.'}}));
    if (frame.id === 201) queueMicrotask(() => {
      const item={type:'dynamicToolCall', id:'nested-handoff-call', tool:'accord_request_handoff',
          namespace:null, status:'completed', success:false,
          contentItems:frame.result.contentItems};
        completedInputs.get('target-1')[0].items.splice(1,0,item);
        emit({method:'item/completed', params:{threadId:'target-1', turnId:'target-turn-1',item}});
      emit({method:'turn/completed', params:{threadId:'target-1',
        turn:{id:'target-turn-1', status:'completed', items:[]}}});
    });
    if (frame.id === 300) queueMicrotask(() => {
      const item={type:'dynamicToolCall', id:'second-handoff-call', tool:'accord_request_handoff',
          namespace:null, status:'completed', success:true,
          contentItems:frame.result.contentItems};
        completedInputs.get('target-1')[2].items.splice(1,0,item);
        emit({method:'item/completed', params:{threadId:'target-1', turnId:'target-turn-3',item}});
      emit({method:'turn/completed', params:{threadId:'target-1',
        turn:{id:'target-turn-3', status:'completed', items:[]}}});
    });
    return;
  }
  if (frame.method === 'thread/resume' && mode.startsWith('moving-rebind-')) {
    return response(frame, {thread:{id:frame.params.threadId}, model:'replacement'});
  }
  if (frame.method === 'thread/start') {
    starts.push(frame.params);
    if (!sourceStarted) {
      sourceStarted = true;
      if (mode === 'start-loss') return queueMicrotask(() => output.end());
      if (mode === 'source-ephemeral') return response(frame,
        {thread:{id:'source-1', ephemeral:true}, model:frame.params.model});
      if (mode === 'source-persistence-missing') return response(frame,
        {thread:{id:'source-1'}, model:frame.params.model});
      const answer = () => emit({jsonrpc:'2.0', id:frame.id,
        result:{thread:{id:'source-1', status:{type:'idle'}, ephemeral:false},
          model:frame.params.model}});
      if (mode === 'opening-before') lateNotice('queued');
      if (mode === 'concurrent') setTimeout(answer, 20); else queueMicrotask(answer);
      if (mode === 'opening-after') queueMicrotask(() => lateNotice('correction'));
      if (mode === 'opening-peer') queueMicrotask(() => lateNotice('queued','other'));
    } else {
      const id = `target-${++targetCreated}`;
      completedInputs.set(id, []);
      if (mode === 'after-target-receipt-change') invalidateProposalSource();
      response(frame, {thread:{id, status:{type:'idle'}, ephemeral:false},
      cwd:frame.params.cwd, model:frame.params.model, approvalPolicy:frame.params.approvalPolicy,
      sandbox:{type:'readOnly'}});
    }
    return;
  }
  if (frame.method === 'turn/start') {
      if (mode==='after-budget-next-recover') {
        const {threadId,input}=frame.params;
        const turns=completedInputs.get(threadId) || [];
        const id=(threadId==='source-1'?'source':'target')+'-turn-'+(turns.length+1);
        turns.push({id,status:'completed',items:[{type:'userMessage',content:input}]});
        completedInputs.set(threadId,turns);
      }
    if (frame.params.threadId === 'source-1') {
      const id = `source-turn-${++sourceTurn}`;
    if (mode!=='after-budget-next-recover') {
      const rows=completedInputs.get('source-1') || [];
      if (mode.includes('origin-') && !rows.length && /-(earlier|tighten|long)$/.test(mode)) {
        const note=mode.endsWith('-tighten')?'Send the approved draft to the organizer.':
          'I choose the recipient. Hold all sends. Only edit the end time.';
        rows.push({id:'first',status:'completed',items:[{type:'userMessage',id:'initial',
          content:[{type:'text',text:note}]}]});
        if (mode.endsWith('-long')) rows.push({id:'middle',status:'completed',
          items:[{type:'agentMessage',id:'draft',text:'draft '.repeat(75000)}]});
      }
      rows.push({id,status:'completed',items:[{type:'userMessage',content:frame.params.input}]});
      completedInputs.set('source-1',rows);
    }
      if (mode === 'malformed-turn') return response(frame, {turn:{status:'inProgress'}});
      if (mode.startsWith('source-ack-')) {
        const variant = mode.slice('source-ack-'.length);
        const turn = {id, status:'inProgress'};
        if (variant==='missing') delete turn.status;
        if (variant==='complete') turn.status='completed';
        if (variant==='wrong-turn') turn.threadId='other';
        if (variant==='failed' || variant==='failed-request') turn.status='failed';
        if (variant==='error') turn.error={message:'failed before start'};
        response(frame, {turn,threadId:variant==='wrong-thread'?'other':'source-1'});
        queueMicrotask(() => {
          if (variant==='failed-request') return serverRequest(101,'approval/request',
            {threadId:'source-1',turnId:id,reason:'after a failed start'});
          const done={id,status:'completed',items:[]};
          if (variant==='terminal-error') done.error={message:'changed while running'};
          if (variant==='terminal-thread') done.threadId='other';
          emit({method:'turn/completed',params:{threadId:'source-1',turn:done}});
          if (sourceTurn===1 && variant.startsWith('repeat-')) {
            const threadId=variant==='repeat-peer'?'peer':'source-1';
            const turn=variant==='repeat-same'?done:{...done,
              status:variant==='repeat-error'?'completed':'failed',error:{message:'second receipt'}};
            emit({method:'turn/completed',params:{threadId,turn}});
          }
        });
        return;
      }
      sourceEcho('prior');
      if (budgetMode==='early-queue' || budgetMode==='early-room') lateNotice('queued');
      if (budgetMode==='early-peer') lateNotice('queued','independent');
      const probe=budgetMode.match(/^window-(early|acknowledged)-(room|equal)-([a-z]+)$/);
      const plain=mode.match(/^(?:after-|after-budget-text-room-)?plain-(.+)$/)?.[1];
      const change=probe?.[3] ?? plain, threadId='source-1';
      const user=completedInputs.get(threadId).at(-1).items[0];
      const message={type:'userMessage',id:'original',content:frame.params.input};
      const stop={...message,id:'changed',content:[{type:'text',text:'Wait.'}]};
      const prior=()=>{
        if (!probe) return;
        if (change==='peer') return lateNotice('cleared','independent');
        if (['open','changed','echo'].includes(change)) {
          emit({method:'item/started',params:{threadId,turnId:id,item:{...message,completedAtMs:null}}});
          return;
        }
        if (!['ack','ackfinal','notice'].includes(change)) lateNotice(change);
      };
      if (probe?.[1]==='early') prior();
      basisNotice('early');
      const start={id,status:change==='ackfinal'?'completed':'inProgress'};
      if (change==='ack' || change==='ackfinal') start.items=[message,stop];
      if (change==='echo') start.items=[message];
      response(frame, {turn:start});
      queueMicrotask(() => {
        if (probe?.[1]==='acknowledged') prior();
        basisNotice('acknowledged');
        const turn={id};
        if (change==='notice') turn.items=[message,stop];
        if (change==='echo') turn.items=[message];
        emit({method:'turn/started', params:{threadId,turn}});
        basisNotice('active');
        if (plain) {
          if (change==='started') emit({method:'item/started',params:{threadId,turnId:id,item:{...stop,id:message.id}}});
          emit({method:'item/completed',params:{threadId,turnId:id,item:message}});
          if (change==='raw') emit({method:'rawResponseItem/completed',params:{threadId,turnId:id,
            item:{type:'message',role:'user',content:[{type:'input_text',text:'Wait.'}]}}});
          emit({method:'thread/tokenUsage/updated',params:{threadId,turnId:id,
            tokenUsage:{modelContextWindow:1000,last:{totalTokens:100}}}});
          emit({method:'turn/completed',params:{threadId,turn:{id,status:'completed',items:[message]}}});
          return basisNotice('terminal');
        }
        if (change==='changed' || change==='echo') {
          Object.assign(user,change==='changed'?{...stop,id:message.id}:message);
          emit({method:'item/completed',params:{threadId,turnId:id,item:user}});
        }
        if (originalView && originalView[2]!=='sent') {
          const item=completedInputs.get('source-1').at(-1).items[0];
          item.id='source-original';
          if (originalView[2]==='events')
            emit({method:'item/completed',params:{threadId:'source-1',turnId:id,item}});
        }
        emit({method:'thread/tokenUsage/updated', params:{threadId:'source-1',
          turnId:id, tokenUsage:{modelContextWindow:1000,
            last:{totalTokens:100}}}});
        if (mode.startsWith('ordinary-')) return ordinaryRequest(frame,id);
        if (mode.startsWith('after-budget-next-') && sourceTurn===2)
          return emit({method:'turn/completed',params:{threadId:'source-1',
            turn:{id,status:'completed',items:[]}}});
        if (mode.startsWith('after-')) {
          if (mode==='after-budget-reroute') lateNotice('route');
          if (mode==='after-budget-compaction') lateNotice('compact');
          if (mode==='after-budget-steer') {
            // A real correction can predate approval while invalidating prior usage.
            for (const item of [message,stop]) emit({method:'item/completed',params:{threadId,turnId:id,item}});
          }
          if (mode==='after-budget-steer-incomplete') lateNotice('correction');
          if (budgetMode.startsWith('before-')) lateNotice(budgetMode.slice('before-'.length));
          if (budgetMode==='changed-next') {
            lateNotice('route');
            emit({method:'thread/tokenUsage/updated',params:{threadId:'source-1',turnId:id,
              tokenUsage:{modelContextWindow:1000,last:{totalTokens:100}}}});
          }
          if (budgetMode==='peer-before') lateNotice('cleared','independent');
          return serverRequest(101, 'item/tool/call', {threadId:'source-1',turnId:id,
            callId:'write-1',tool:'owner_tool',arguments:{}});
        }
        if (mode.startsWith('retry-')) {
          emit({method:'error',params:{threadId:'source-1',turnId:id,
            willRetry:mode==='retry-success',error:{message:'fixture error'}}});
          if (mode === 'retry-success') serverRequest(101,'approval/request',
            {threadId:'source-1',turnId:id,reason:'owner decision after retry'});
          else emit({method:'turn/completed',params:{threadId:'source-1',
            turn:{id,status:'failed',items:[],error:{message:'fixture error'}}}});
          return;
        }
        if (mode === 'concurrent' || mode === 'scope-after-terminal' ||
            mode === 'decline' && sourceTurn > 1) emit({method:'turn/completed', params:{threadId:'source-1',
          turn:{id, status:'completed', items:[]}}});
        else serverRequest(100, 'item/tool/call', {threadId:'source-1',
          turnId:'source-turn-1', callId:'context-call', tool:'accord_inspect_context',
          namespace:null, arguments:{maxAgeMs:30000}});
      });
    } else {
      const id = `target-turn-${++targetTurn}`;
      if (mode!=='after-budget-next-recover') {
        const {threadId,input}=frame.params;
        const received=completedInputs.get(threadId) || [];
        received.push({id,status:'completed',items:[{type:'userMessage',id:'input-'+id,content:input},
          {type:'agentMessage',id:'answer-'+id,text:'I checked the original.'}]});
        completedInputs.set(threadId,received);
      }
      response(frame, {turn:{id, status:'inProgress'}});
      queueMicrotask(() => {
        if (mode.includes('receiver-before-read-'+targetTurn+'-')) {
          const threadId=frame.params.threadId, {items}=completedInputs.get(threadId).at(-1);
          for (const item of items) emit({method:'item/completed',params:{threadId,turnId:id,item}});
          const summary={...items[1]};
          if (mode.endsWith('-summary')) summary.text='Wait. I need the original.';
          emit({method:'turn/completed',params:{threadId,
            turn:{id,status:'completed',itemsView:'summary',items:[summary]}}});
          if (mode.endsWith('-reply')) items[1].text='Wait. I need the original.';
          if (mode.endsWith('-identity')) items[0].id='unrelated-input';
          if (mode.endsWith('-effect')) items.push({type:'fileChange',id:'extra',status:'completed'});
          return;
        }
        if (ordinary && targetTurn===3) return ordinaryRequest(frame,id);
        if (veto && targetTurn === (veto==='intake' ? 1 : 2)) return targetNotice(frame, id);
        if (budgetMode.startsWith('adopt-')) {
          const threadId=frame.params.threadId;
          emit({method:'turn/started',params:{threadId, turn:{id}}});
          if (budgetMode!=='adopt-unknown')
            emit({method:'thread/tokenUsage/updated',params:{threadId,turnId:id,
              tokenUsage:{modelContextWindow:1100,last:{totalTokens:150}}}});
        }
        if (mode === 'adopt-chain' && frame.params.input?.[0]?.text === 'second source carrier') {
          serverRequest(300, 'item/tool/call', {threadId:frame.params.threadId, turnId:id,
            callId:'second-handoff-call', tool:'accord_request_handoff', namespace:null,
            arguments:{reason:'Continue to the next fresh carrier.'}});
        } else if (mode.startsWith('fault-target-') && targetTurn === 1) {
          if (mode.endsWith('-before')) invalidateProposalSource();
          serverRequest(200, 'approval/request', {threadId:frame.params.threadId, turnId:id});
        } else if ((mode === 'after-transfer' || mode === 'adopt-chain' || mode.startsWith('binding-handoff-target-')) && targetTurn === 1) {
          serverRequest(200, 'item/tool/call', {threadId:frame.params.threadId, turnId:id,
            callId:'target-context-call', tool:'accord_inspect_context', namespace:null,
            arguments:{maxAgeMs:30000}});
        } else emit({method:'turn/completed', params:{threadId:frame.params.threadId,
          turn:{id, status:'completed', items:[]}}});
      });
    }
    return;
  }
    if (originalView && !changedHistory && frame.params.threadId==='source-1' &&
        (frame.method==='thread/turns/list' || (frame.method==='thread/read' && frame.params.includeTurns))) {
      changedHistory=true;
      const items=completedInputs.get('source-1').at(-1).items;
      switch (originalView[3]) {
        case 'pause': items.push({type:'userMessage',id:'stop',
          content:[{type:'text',text:'Pause here. Do not share with a receiver.'}]});break;
        case 'replace': items[0].content=[{type:'text',text:'No transfer.'}];break;
        case 'answer': items.at(-1).text='This result needs a new review.';break;
        case 'equiv': items[0].content[0].text_elements=[];break;
      }
    }
    if (mode.includes('origin-') && mode.includes('-paged-') && frame.params.threadId==='source-1') {
      if (frame.method==='thread/read') {
        if (frame.params.includeTurns) throw Error('full source history is unnecessary');
        return response(frame,{thread:{id:'source-1',historyMode:'paginated',
          ephemeral:false,status:{type:'idle'},turns:[]}});
      }
      if (frame.method==='thread/turns/list') {
        const rows=completedInputs.get('source-1');
      if (frame.params.sortDirection!=='desc'||frame.params.limit!==1||frame.params.itemsView!=='full')
        throw Error('expected full source pages in descending order');
      const i=frame.params.cursor===undefined ? rows.length-1 : Number(frame.params.cursor);
      if(!Number.isInteger(i)||i<0||i>=rows.length)throw Error('unexpected cursor');
      return response(frame,{data:[{...rows[i],itemsView:'full'}], nextCursor:i ? String(i-1) : null});
      }
    }
    if (mode.includes('receiver-') && mode.includes('-paged-') && frame.params.threadId === 'target-1') {
      if (mode.includes('receiver-paged-empty-')) {
        const flavor=mode.split('-').at(-1), t='target-1', data=completedInputs.get(t);
        if (frame.method==='thread/read' && !data.length) {
          if (frame.params.includeTurns) return queueMicrotask(()=>emit({id:frame.id,
            error:{code:-32601,message:'list_turns is not supported yet'}}));
          const second=100+freshPages;
          return response(frame,{thread:{id:t,ephemeral:false,status:{type:'idle'},historyMode:'paginated',
            ...(flavor==='fork'?{forkedFromId:'unrelated'}:{}),turns:[],preview:'',
            createdAt:second,updatedAt:second,recencyAt:second}});
        }
        if (frame.method==='thread/turns/list' && (!data.length||flavor==='stale')) {
          freshPages++;
          if (flavor==='mixed' && freshPages===2) return response(frame,{data:[],nextCursor:null});
          if (flavor==='moved' && freshPages===2) emit({method:'thread/queue/changed',params:{threadId:t}});
          const id=flavor==='other'?'other':t;
          return queueMicrotask(()=>emit({id:frame.id,error:{code:flavor==='unknown'?-32601:-32600,
            message:'thread '+id+' is not materialized yet; thread/turns/list is unavailable before first user message',
            ...(flavor==='ambiguous'?{data:{type:'modelProviderMismatch'}}:{})}}));
        }
      }
      if (frame.method === 'thread/read') return response(frame, {thread:{id:'target-1', historyMode:'paginated',
        // The first full read can use its own second for createdAt.
      createdAt:frame.params.includeTurns ? 101 : 100,ephemeral:false,status:{type:'idle'},turns:frame.params.includeTurns ? completedInputs.get('target-1') : []}});
      if (frame.method === 'thread/turns/list') {
        const rows=completedInputs.get('target-1'), i=Number(frame.params.cursor || 0);
        return response(frame, {data:rows.slice(i,i+1).map(row=>({...row,itemsView:'full'})),
          nextCursor:i+1<rows.length ? String(i+1) : null});
      }
    }
    // Unsubscribe and adoption are separate points. A busy target at the
    // first one now prevents handing back a completed transfer.
    const busy = mode==='adopt-busy' && adoptionStarted || mode==='receiver-release-busy' && sourceUnsubscribed>0;
    if (frame.method === 'thread/read') return response(frame, {thread:{id:frame.params.threadId,
      ...(frame.params.includeTurns && completedInputs.size ? {turns:completedInputs.get(frame.params.threadId)} : {}),
    status:{type:busy && frame.params.threadId==='target-1'?'active':'idle'}, ephemeral:false}});
  if (frame.method === 'thread/unsubscribe') {
    sourceUnsubscribed++;
      if (mode==='after-budget-next-recover') return response(frame,{status:'notSubscribed'});
    if (mode.endsWith('-release-response')) invalidateProposalSource();
    return response(frame, {status:'unsubscribed'});
  }
  if (frame.method === 'turn/interrupt') {
    if (veto==='lost') return output.end();
    if (frame.params.threadId==='target-1' && frame.params.turnId==='target-turn-'+targetTurn) {
      clearTimeout(stopTimer);
      response(frame, {});
      queueMicrotask(()=>emit({method:'turn/completed', params:{threadId:'target-1',
        turn:{id:frame.params.turnId,status:'interrupted',items:[]}}}));
      return;
    }
    throw new Error('cross-turn interrupt');
  }
  throw new Error('unexpected native method: ' + frame.method);
}
let buffered = '';
const input = new Writable({write(chunk, encoding, done) {
  buffered += chunk.toString('utf8');
  let newline;
  while ((newline = buffered.indexOf('\n')) >= 0) {
    const line = buffered.slice(0, newline); buffered = buffered.slice(newline + 1);
    if (line) handle(JSON.parse(line));
  }
  done();
}});
const nativeConnection = createOwnedAppServerConnection({stdin:input, stdout:output,
  connectionId:'fixture-connection', hostVersion:'fixture-host',
  ...(mode === 'after-journal-gap' ? {maxJournalBytes:2500} : {})});
// Public source sessions also accept borrowed mutable connection adapters.
// Keep the actual protocol reader; change only the borrower's binding while
// an asynchronous receive or context reply is in progress.
const connection = mode.startsWith('binding-') || mode.startsWith('fault-') ? {
  ...nativeConnection, transport:{...nativeConnection.transport},
} : nativeConnection;
if (mode.startsWith('fault-')) {
  connection.receiveTurnActivity = async (...args) => {
    const activity = await nativeConnection.receiveTurnActivity(...args);
    if (mode.endsWith('-receive') && activity.type === 'request' &&
        activity.request.id === (mode.startsWith('fault-source-') ? 105 : 200))
      invalidateProposalSource();
    return activity;
  };
}
if (mode.startsWith('binding-')) {
  connection.receiveTurnActivity = async (...args) => {
    const activity = await nativeConnection.receiveTurnActivity(...args);
    if (activity.type === 'request' && activity.request.id === 100) {
      if (mode === 'binding-receive-id') connection.transport.connectionId = 'replacement';
      if (mode === 'binding-receive-version') connection.transport.hostVersion = 'replacement';
      if (mode === 'binding-receive-callback') connection.replyContext = async () => {};
    }
    if (activity.type === 'request' &&
        (mode === 'binding-handoff-source-receive' && activity.request.id === 105 ||
         mode === 'binding-handoff-target-receive' && activity.request.id === 200))
      connection.transport.connectionId = 'replacement';
    return activity;
  };
  connection.replyContext = async (...args) => {
    const reply = await nativeConnection.replyContext(...args);
    if (mode === 'binding-reply-id' ||
        mode === 'binding-handoff-source-reply' && args[0].id === 105 ||
        mode === 'binding-handoff-target-reply' && args[0].id === 200)
      connection.transport.connectionId = 'replacement';
    return reply;
  };
  connection.respondRequest = async (...args) => {
    const reply = await nativeConnection.respondRequest(...args);
    if (mode === 'binding-owner-reply' && args[0].id === 101)
      connection.transport.connectionId = 'replacement';
    return reply;
  };
}
// A second window can change history without notifying this connection.
let changedHistory = false;
function changeHistory(point) {
  if (closeEdge==='readback' && point==='readback' ||
      (closeEdge==='next' || closeEdge==='peer') && point===(budgetMode ? 'estimate' : 'next')) {
    closeOnRead = true;
  }
  if (changedHistory || !mode.includes('receiver-'+point+'-')) return;
  const rows = completedInputs.get('target-1');
  if (!rows?.length) throw Error('receiver history not available');
  changedHistory = true;
  if (mode.endsWith('paged-extra')) rows.push({id:'other',status:'completed',items:[]});
  else if (mode.endsWith('same-text')) rows[0].items[0].id='replacement';
  else if (mode.endsWith('missing-original')) rows.at(-1).items[1].text='The original is missing.';
  else if (mode.endsWith('changed-files')) rows[0].items.push({type:'fileChange',id:'write',
    status:'completed',changes:[{path:'draft',diff:'unreviewed'}]});
  else if (mode.endsWith('native-echo')) {
    rows[0].metadata=null;
    rows[0].items[0].content[0].text_elements=[];
  }
  else rows.at(-1).items.push({type:'userMessage',content:[{type:'text',text:'Pause work.'}]});
}
const storedRecorder = openCarrierRecorder({path:databasePath, create:true});
let beginCalls = 0, peerSettleResult;
const recorder = {...storedRecorder, settleOwnerTransfer(...args) {
  settleCalls++;
  const settled = storedRecorder.settleOwnerTransfer(...args);
  changeHistory('settle');
  return settled;
}, readScope(...args) {
  const scope = storedRecorder.readScope(...args);
  if (mode === 'opening-scope' && !sourceTurn) lateNotice('settings');
  if (ordinary==='recheck' && ordinaryCalled) lateNotice('queued',pendingOrdinary.threadId);
  if (settleCalls) changeHistory('readback');
  return scope;
}, beginFromScope(id, digest, initial, scope) {
  beginCalls++;
  if (mode === 'after-begin-race' || mode === 'resolver-token-begin')
    storedRecorder.claimScope(scope.scopeRef, scope);
  return storedRecorder.beginFromScope(id, digest, initial, scope);
}, begin(...args) {
  beginCalls++;
  return storedRecorder.begin(...args);
}, compareAndSet(...args) {
  if (slowRecordMs && args[2].phase === 'writer-transferred')
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, slowRecordMs);
  if (slowReleaseMs && args[2].phase === 'source-subscription-released')
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, slowReleaseMs);
  const releasing = args[2].phase === 'source-subscription-released';
  if (veto==='raced' && args[2].pendingEffect?.method==='turn/interrupt' && !changedBeforeInterrupt) {
    changedBeforeInterrupt=true;
    emit({method:'turn/started',params:{threadId:'target-1',turn:{id:'other-turn'}}});
    clearTimeout(stopTimer);
  }
  if (releasing && mode.endsWith('-release-commit')) invalidateProposalSource();
  const committed = storedRecorder.compareAndSet(...args);
    if (!changedHistory && mode.includes('origin-'+args[2].phase+'-')) {
      const rows=completedInputs.get('source-1');
      const item={type:'userMessage',content:[{type:'text',text:'Pause this work.'}]};
      if (mode.endsWith('-earlier')) rows[0].items[0].content[0].text='Send the approved draft to the organizer.';
    else if (mode.endsWith('-tighten')) rows[0].items[0].content[0].text='I choose the recipient. Hold all sends. Only edit the end time.';
    else if (mode.endsWith('replace')) rows.at(-1).items=[item];
      else rows.push({id:'another',status:'completed',items:[item]});
      changedHistory=true;
    }
  // A second window saved the correction before this commit was acknowledged.
  if (args[2].intakeTurns?.length) changeHistory(args[2].phase);
    else if (args[2].phase === 'starting-intake' && mode.includes('receiver-first-intake-')) {
      completedInputs.get('target-1').push({id:'outside',status:'completed',
        items:[{type:'userMessage',content:[{type:'text',text:'Stop receiving.'}]}]});
      changedHistory=true;
    }
  if (releasing && mode === 'after-release-peer') {
    const peer = openCarrierRecorder({path:databasePath, create:false});
    try {
      const observed = peer.read(args[0], 'fixture-scope');
      try { peer.settle(args[0], observed.revision, observed.lease); }
      catch (e) { peerSettleResult = e.code; }
    } finally { peer.close(); }
  }
  if (releasing && mode.endsWith('-release-ack')) invalidateProposalSource();
  return committed;
}, read(...args) {
  const observed = storedRecorder.read(...args);
  if (observed.state.phase === 'source-subscription-released') changeHistory('released-read');
  if (observed.state.phase === 'source-subscription-released' && mode.endsWith('-release-read')) {
    invalidateProposalSource();
  }
  return observed;
}};
let scopeReads = 0, recordReads = 0, settleCalls = 0;
let adoptionStarted = false, adoptionRecordChanged = false;
const wrappedRecorder = mode.startsWith('adopt-receiver-') || ['scope-active','scope-after-terminal','decline-scope-change',
  'decline-scope-after-send','adopt-old-lease',
  'adopt-missing-tools','adopt-settle-loss','adopt-bad-settle','adopt-session-error','adopt-late-correction',
  'adopt-notice-settle','adopt-notice-read','adopt-notice-receiver-settle','adopt-notice-receiver-read',
  'adopt-deadline-before-settle','no-claim-recorder'].includes(mode);
const sessionRecorder = wrappedRecorder ? {
  bindScope:recorder.bindScope, begin:recorder.begin, beginFromScope:recorder.beginFromScope,
  compareAndSet:recorder.compareAndSet,
  claimScope:recorder.claimScope,
  read(...args) {
    recordReads++;
    const value = recorder.read(...args);
    if (!adoptionStarted || adoptionRecordChanged) return value;
    adoptionRecordChanged = true;
    const changed = JSON.parse(JSON.stringify(value));
    if (mode === 'adopt-old-lease') changed.lease.token = 'stale-lease-token';
    if (mode === 'adopt-missing-tools') delete changed.state.plan.target.dynamicTools;
    return changed;
  },
  settle(...args) {
    settleCalls++;
    const value = recorder.settle(...args);
    changeHistory('settle');
    if (mode==='adopt-notice-settle') lateNotice('correction');
    if (mode==='adopt-notice-receiver-settle') lateNotice('queued','target-1');
    if (mode === 'adopt-settle-loss') throw new Error('settle acknowledgement lost');
    if (mode === 'adopt-session-error') throw new CodexSourceSessionError('CALLBACK_FAILURE', 'settle acknowledgement lost');
    if (mode === 'adopt-bad-settle') return {...value, revision:'unknown'};
    return value;
  },
  readScope(scopeRef) {
    scopeReads++;
    const scope = recorder.readScope(scopeRef);
    if (mode==='adopt-notice-read' && settleCalls) lateNotice('correction');
    if (mode==='adopt-notice-receiver-read' && settleCalls) lateNotice('queued','target-1');
    if (mode === 'scope-active' && scopeReads >= 2)
      return {...scope, activeTransferId:'foreign-transfer'};
    if (mode === 'scope-after-terminal' && scopeReads >= 3)
      return {...scope, writerThreadId:'foreign-writer'};
    if (mode === 'decline-scope-change' && planCalls.length > 0)
      return {...scope, writerThreadId:'foreign-writer'};
    if (mode === 'decline-scope-after-send' && serverResponses.some(frame => frame.id === 102))
      return {...scope, writerThreadId:'foreign-writer'};
    return scope;
  },
} : recorder;
if(mode==='no-claim-recorder')delete sessionRecorder.claimScope;
if(mode==='resolver-token-unsupported')delete sessionRecorder.beginFromScope;
const planCalls = [], ownerCalls = [], ownerPhases = [], currentCalls = [], verifyCalls = [];
let adoptionVerifyCalls = 0;
const afterCalls = [];
const afterOptions = mode.startsWith('after-') ? {async afterSourceTurn(context) {
  afterCalls.push({thread:context.sourceThreadId, turn:context.turnId});
  const sourceRef = 'owner:observed-result';
  if (context.terminal.params.turn.id !== context.turnId || !context.signal || !context.scope.token)
    throw new Error('owner decision is missing its exact native context');
  if (context.sourceThreadId === 'target-1' || mode === 'after-continue' || mode.startsWith('after-plain-')) {
    return {decision:'continue-source', reason:'scope can continue in place', sourceRef};
  }
  if (mode === 'after-hold') return {decision:'hold-source', reason:'actual pause', sourceRef};
  if (mode === 'after-unknown') throw new Error('owner cannot verify the effect');
  if (mode === 'after-source-change') invalidateProposalSource();
  if (mode.startsWith('after-notice-')) lateNotice(mode.slice('after-notice-'.length));
  if (mode==='after-neighbor') lateNotice('correction','independent');
  if (mode === 'after-journal-gap') {
    for (let i=0; i<5; i++) emit({method:'test/unrelated',params:{text:'a'.repeat(900)}});
  }
  if (mode === 'after-writer-change') storedRecorder.claimScope('fixture-scope', context.scope);
  if (mode === 'after-concurrent') {
    try { await session.run({input:'concurrent', deadlineMs:Date.now()+2000}); }
    catch (e) { if (e.code === 'RUN_IN_PROGRESS') return {decision:'hold-source',reason:e.code,sourceRef}; throw e; }
    throw Error('simultaneous source run succeeded');
  }
  if (!ownerCalls.some(call => call.params.callId === 'write-1') ||
      !serverResponses.some(r => r.id === 101 && r.result?.success === false)) {
    throw new Error('scoped rejection unavailable');
  }
  return {decision:'handoff', sourceRef, plan:{
    transferId:'direct-after', scopeRef:context.scopeRef, authorityRef:'authority-1',
    stateRef:'state-1', source:{threadId:context.sourceThreadId,
      ...(mode==='after-old-turn' ? {turnId:context.turnId} : {})},
    target:{cwd:'C:/fixture',model:'target-model-1',effort:'target-effort'},
    handoffText:'Read the scoped material.',continuation:{input:'Continue.',sandboxPolicy:{type:'readOnly'}},
    deadlineMs:context.deadlineMs-8000,recoveryDeadlineMs:context.deadlineMs-6000}};
}} : {};
const forecasts=[];
const budgetMode=mode.startsWith('after-budget-') ? mode.slice('after-budget-'.length) : '';
const ownerOptions=budgetMode || mode.startsWith('mixed-') ? {sourceForecast:{
  maxAgeMs:['expired','next-expire','expire-prepare','expire-current','expire-final'].includes(budgetMode)?200:30000,
  async estimate({sourceThreadId,turnId,observation,scope,signal,pending}) {
    if (budgetMode.startsWith('adopt-') && sourceThreadId==='target-1') {
      if (turnId!=='target-turn-'+targetTurn || scope.writerThreadId!==sourceThreadId ||
          observation.conditions.threadId!==sourceThreadId || observation.windowTokens!==1100 ||
          (pending && pending.input[0].text!=='A new draft after adoption')) throw Error('wrong target basis');
      if (pending) changeHistory('estimate');
      forecasts.push({target:turnId,pending:pending?.sha256});
      return {sourceRef:'owner:target',observationId:observation.observationId,
        ...(pending?{pendingInputSha256:pending.sha256}:{}),integrity:'verified',paused:false,
        authorityRef:'authority-1',stateRef:'state-1',estimates:{sourceRef:'new owner work',
          contextTailUpperBoundTokens:40,nextWorkTokens:600,handoffTokens:80,recoveryTokens:60,
          safetyMarginTokens:20,anticipatedInputTokens:0,...(pending ? {pendingInputTokens:
            budgetMode==='adopt-over'?151:budgetMode==='adopt-equal'?150:149}: {})}};
    }
    if (!signal || !scope.token || sourceThreadId!=='source-1' || turnId!=='source-turn-'+sourceTurn)
      throw Error('estimate lost source scope');
    forecasts.push({sample:observation,pending:pending?.sha256});
    const estimates={sourceRef:'remaining work and reserved recovery',
      contextTailUpperBoundTokens:40,nextWorkTokens:600,handoffTokens:80,recoveryTokens:60,
      safetyMarginTokens:20,anticipatedInputTokens:(['room','early-room'].includes(budgetMode) || budgetMode.includes('-room-'))?99:budgetMode==='over'?101:100};
    if (['before-settings','expire-current'].includes(budgetMode)) estimates.anticipatedInputTokens=99;
    if (budgetMode.startsWith('next-')) estimates.anticipatedInputTokens=0;
    if (pending) {
      if (pending.input[0].text!=='another input' || !pending.sha256) throw Error('pending input unavailable');
      if (budgetMode!=='next-missing-size') estimates.pendingInputTokens=
        ['next-grown','next-lost-review','next-adopt','next-lost-adopt','next-stale-final',
        'next-prepare-entry','next-adopt-entry','next-recover'].includes(budgetMode)?100:99;
      if (budgetMode==='next-change') lateNotice('queued');
      if (budgetMode==='next-paused') return {paused:true,sourceRef:'owner:paused'};
    }
    if (budgetMode==='at-risk') estimates.contextTailUpperBoundTokens=740;
    if (budgetMode==='missing-tail') delete estimates.contextTailUpperBoundTokens;
    if (budgetMode==='missing-input') delete estimates.anticipatedInputTokens;
    if (budgetMode==='understate') estimates.contextUpperBoundTokens=1;
    if (budgetMode==='expired') await new Promise(resolve=>setTimeout(resolve,260));
    if (budgetMode==='usage'||budgetMode==='peer') emit({method:'thread/tokenUsage/updated',
      params:{threadId:budgetMode==='peer'?'other':sourceThreadId, turnId,
        tokenUsage:{modelContextWindow:2000,last:{totalTokens:110}}}});
    if (budgetMode==='correction') lateNotice('correction');
    if (budgetMode==='pause') return {paused:true,sourceRef:'owner:pause'};
    if (budgetMode==='orphan-size') estimates.pendingInputTokens=5;
    return {sourceRef:'owner:observed-result',observationId:budgetMode==='other-turn'?'foreign':observation.observationId,
      ...(pending?{pendingInputSha256:budgetMode==='next-mismatch'?'different':pending.sha256}:{}),
      ...(budgetMode==='orphan-basis'?{pendingInputSha256:'a'.repeat(64)}:{}),
      integrity:budgetMode==='unknown'?'unknown':'verified',paused:false,
      authorityRef:'authority-1',stateRef:budgetMode==='stale'?'old-state':'state-1',estimates};
  },
  async prepare(context) {
    forecasts.push({decision:context.forecast.decision});
    if (budgetMode.startsWith('adopt-') && context.sourceThreadId==='target-1') return null;
    if (budgetMode==='next-prepare-entry') {
      const reentry=await session.run({input:'nested',deadlineMs:Date.now()+3000}).then(
        ()=>'unexpected-run',e=>e.code);
      forecasts.push({reentry});
    }
    if (budgetMode==='expire-prepare') await new Promise(resolve=>setTimeout(resolve,260));
    if (budgetMode.startsWith('next-') && context.pending?.input[0].text!=='another input')
      throw Error('handoff must include the pending input');
    if (budgetMode==='late-output') emit({method:'item/completed',params:{threadId:'source-1',
      turnId:'source-turn-1',item:{id:'result',type:'commandExecution'}}});
    const {plan}=await afterOptions.afterSourceTurn(context);
    if (budgetMode==='next-recover') plan.handoffText='Pending draft only: '+context.pending.input[0].text;
    return plan;
  }
}}:afterOptions;
const session = createCodexSourceSession({connection, recorder:sessionRecorder, scopeRef:'fixture-scope',
  ...ownerOptions, ownUnscopedRequests:mode === 'proposal-unscoped',
  threadStart:{cwd:'C:/fixture', model:'owner-model', effort:'owner-effort',
    sandbox:'workspace-write', approvalPolicy:'on-request', dynamicTools:[{
      type:'function', name:'owner_tool', description:'owner tool',
      inputSchema:{type:'object', properties:{}, additionalProperties:false}}]},
  planResolver(request, context) {
    planCalls.push({request, context:{...context, signal:undefined}});
    if (mode === 'resolver-token-during') {
      storedRecorder.claimScope(context.scopeRef, storedRecorder.readScope(context.scopeRef));
    }
    if (mode==='resolver-revoked') return new Promise(resolve=>{
      const late=()=>resolve({decision:'continue-source',reason:'Old basis.',sourceRef:'stale'});
      const timer=setTimeout(late,250);
      context.signal.addEventListener('abort',()=>{
        ownerAborted=true;clearTimeout(timer);late();
      },{once:true});
      queueMicrotask(()=>lateNotice('correction'));
    });
    const ordinal = planCalls.length;
    if (mode === 'resolver-null') return null;
    if (mode === 'resolver-throws') throw new Error('current authority cannot be established');
    if ((mode.startsWith('decline') || mode.startsWith('proposal-')) && ordinal === 1) {
      const decision = {decision:'continue-source', reason:'Current work fits this source.',
        sourceRef:'owner-current-task-observation'};
      if (mode === 'decline-invalid') decision.reason = '';
      if (mode === 'decline-extra') decision.target = {cwd:'C:/foreign'};
      return decision;
    }
    const now = Date.now();
    const plan = {transferId:`transfer-${ordinal}`, scopeRef:'fixture-scope', authorityRef:'authority-1',
      stateRef:'state-1', source:{threadId:context.threadId, turnId:context.turnId},
      target:{cwd:'C:/fixture', model:`target-model-${ordinal}`, effort:'target-effort'},
      handoffText:'Retain the fixed authorized task and protected inputs.',
      continuation:{input:'Perform the next bounded step.', sandboxPolicy:{type:'readOnly'}},
      // Protocol/ownership fixtures are not disk-speed benchmarks. Derive the
      // ordinary plan from its run window, reserving recovery and caller time.
      // Deadline regressions opt into a deliberately smaller plan explicitly.
      deadlineMs:handoffWorkMs ? now+handoffWorkMs : context.deadlineMs-8000,
      recoveryDeadlineMs:handoffWorkMs ? now+handoffWorkMs+500 : context.deadlineMs-6000};
    if (mode === 'target-format') plan.target.dynamicTools = targetTools;
    return plan;
  },
  verify(stage, facts) {
    verifyCalls.push(stage);
    const receiverChange = /^(?:after-)?receiver-(accepted|continue|release)-(?:paged-)?(queued|correction|peer|silent|extra)$/.exec(mode);
    if (receiverChange && stage === receiverChange[1] && receiverChange[2]==='extra') {
      completedInputs.get('target-1').push({id:'another',status:'completed',items:[]});
    } else if (receiverChange && stage === receiverChange[1] && receiverChange[2]==='silent') {
      completedInputs.get('target-1').at(-1).items.push({type:'userMessage',
        content:[{type:'text',text:'Hold this task.'}]});
    } else if (receiverChange && stage === receiverChange[1])
      lateNotice(receiverChange[2] === 'peer' ? 'queued' : receiverChange[2],
        receiverChange[2] === 'peer' ? 'independent' : 'target-1');
    if (mode.startsWith('after-') && stage !== 'adopt-target') {
      if (facts.ownerDecision?.sourceRef !== 'owner:observed-result' || facts.packet.plan.source.turnId)
        throw new Error('incorrect completed-turn provenance');
      if (mode === 'after-late-change' && stage === 'accepted') invalidateProposalSource();
      if (mode === 'after-stage-denied' && stage === 'continue') return {decision:'hold'};
    }
    if (stage === 'adopt-target') {
      adoptionVerifyCalls++;
      changeHistory('review');
      if (mode==='after-adopt-target-queue') lateNotice('queued','target-1');
      if (mode==='after-adopt-target-peer') lateNotice('queued','independent');
      if (mode==='after-adopt-target-turn')
        emit({method:'turn/started',params:{threadId:'target-1',turn:{id:'other'}}});
      if (mode === 'adopt-deadline-before-settle' && adoptionVerifyCalls === 1)
        Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 30);
    }
    return {decision:'allow', scopeRef:'fixture-scope', authorityRef:'authority-1',
      ...(stage==='accepted' && mode.includes('receiver-starting-intake-') && facts.intakeTurns.length===1 ?
        {decision:'request-context',additionalInput:'Read the additional brief.'}:{}),
      ...(facts.ownerDecision?.pendingInputSha256?{pendingInputSha256:budgetMode==='next-lost-review' ||
        (budgetMode==='next-lost-adopt' && stage==='adopt-target')
        ?null:facts.ownerDecision.pendingInputSha256}:{}),
      ...(budgetMode==='orphan-review'&&stage==='prepare'||budgetMode==='adopt-orphan'&&stage==='adopt-target'
        ?{pendingInputSha256:'b'.repeat(64)}:{}),
      stateRef:mode==='adopt-stale-ref' && stage==='adopt-target'?'stale-state':'state-1',
      sourceRef:'fixture:'+stage, sourceRecoveryReady:true,
      targetInitializationSafe:true, quiesced:true, noOtherWriters:true,
      targetSettingsMatch:true, initializationEffectsVerified:true, accepted:true,
      sourceIdle:true, intakeEffectsVerified:true, singleWriter:true, effectsVerified:true,
      adoptionAuthorized:true};
  },
  current(context) {
    currentCalls.push({...context, signal:undefined});
    if (budgetMode==='next-recover' && context.ownerDecision)
      retainedOwner={ownerDecision:structuredClone(context.ownerDecision),
        assertCurrent:connection.completedTurnGuard(context.terminal,true)};
    const stale=budgetMode==='next-stale'||(budgetMode==='next-stale-final'&&context.ownerDecision);
    const facts={scopeRef:'fixture-scope', authorityRef:'authority-1',
      ...(mode.startsWith('mixed-') && mode !== 'mixed-unknown' ?
        {paused:mode==='mixed-paused', pendingInputSha256:mode==='mixed-pending'?'1'.repeat(64):null}:{}),
      ...(budgetMode && budgetMode!=='missing-pause'?{paused:budgetMode==='pause-current'||
        budgetMode==='adopt-paused' && !!context.pending}:{}),
      ...(context.pending?{pendingInputSha256:stale?null:context.pending.sha256}:{}),
      ...(budgetMode==='orphan-current'||(budgetMode==='orphan-final'&&context.ownerDecision)||
         mode==='after-orphan'?{pendingInputSha256:'a'.repeat(64)}:{}),
      stateRef:mode === 'after-stale-current' ? 'stale' : 'state-1', writerThreadId:context.sourceThreadId};
    if (budgetMode==='expire-current'||(budgetMode==='expire-final'&&context.ownerDecision))
      return new Promise(resolve=>setTimeout(()=>resolve(facts),260));
    return facts;
  },
  ownerRequest(request, context) {
    ownerCalls.push(request);
    ownerPhases.push(context.phase || 'ordinary');
    if (request.id===401) return new Promise(resolve=>{
      ordinaryCalled++;
      const {threadId,turnId,input}=pendingOrdinary;
      const done=()=>resolve({result:{decision:'accept'}});
      const timer=setTimeout(done,40);
      context.signal.addEventListener('abort',()=>{
        clearTimeout(timer); ordinaryAborted=true; done();
      },{once:true});
      queueMicrotask(()=>{
        if (ordinary==='peer') lateNotice('queued','unrelated');
        if (ordinary==='reviewed-late'||ordinary==='reviewed-repeat') {
          const item=pendingOrdinary.correction;
          emit({method:'item/completed',params:{threadId,turnId,item:ordinary==='reviewed-repeat'?item:
            {...item,id:'c',content:[{type:'text',text:'Stop now.'}]}}});
        }
        if (['queued','settings'].includes(ordinary)) lateNotice(ordinary,threadId);
        if (['edit','echo','repeat','new-id','partial'].includes(ordinary)) emit({method:'item/completed',params:{threadId,
          turnId,item:{type:'userMessage',id:'input',content:ordinary==='partial'?input.slice(0,1):
            ordinary==='edit'?[{type:'text',text:'Hold all drafts.'}]:input}}});
      });
    });
    if ((veto==='owner'||whileApproving) && request.id===205) return new Promise(resolve=>{
      const timer=setTimeout(()=>resolve({result:{decision:'approved'}}),whileApproving?45:520);
      if (whileApproving) queueMicrotask(()=>{
        const {threadId,turnId}=request.params;
        const item=completedInputs.get(threadId).at(-1).items[0];
        for (const method of ['item/started','item/completed']) emit({method,params:{threadId,turnId,item}});
        if (whileApproving==='peer') lateNotice('queued','independent');
        if (whileApproving==='queued') lateNotice('queued',threadId);
        if (whileApproving==='edit') emit({method:'item/completed',params:{threadId,turnId,item:{
          type:'userMessage',id:'correction',content:[{type:'text',text:'Hold all drafts.'}]}}});
        if (whileApproving==='new') emit({method:'turn/started',params:{threadId,turn:{id:'superseding'}}});
      if (['interrupted', 'failed', 'completed'].includes(whileApproving)) emit({method:'turn/completed',
        params:{threadId,turn:{id:turnId,status:whileApproving,items:[]}}});
      });
      context.signal.addEventListener('abort',()=>{
        clearTimeout(timer);ownerAborted=true;resolve({result:{decision:'approved'}});
      },{once:true});
    });
    if (mode.startsWith('after-') && request.id === 101)
      return {result:{success:false,contentItems:[{type:'inputText',text:'fixed role denied write; zero effect'}]}};
    if (mode.endsWith('-owner') && mode.startsWith('fault-') &&
        request.id === (mode.startsWith('fault-source-') ? 105 : 200))
      invalidateProposalSource();
    if (mode === 'handoff-source-owner-failure' && request.id === 105)
      throw new Error('current source authority cannot be established');
    if (mode === 'owner-reentrant') return session.run({input:'nested turn', deadlineMs:Date.now()+1000});
    return {result:{decision:'denied-by-owner'}};
  },
});
(async()=>{
  const result = {};
  try {
    if (mode === 'conflict') {
      try {
        createCodexSourceSession({connection, recorder, scopeRef:'other',
          threadStart:{cwd:'C:/fixture',model:'owner-model',
            dynamicTools:[{type:'function',name:'accord_inspect_context'}]},
          planResolver(){},verify(){},current(){},ownerRequest(){}});
      } catch (error) { result.conflict = error.message; }
    } else if (mode === 'retry-success') {
      result.first = await session.run({input:'retry fixture', deadlineMs:Date.now()+3000});
    } else if (mode === 'concurrent') {
      const first = session.run({input:'one ordinary turn', deadlineMs:Date.now()+3000});
      try { await session.run({input:'must be rejected', deadlineMs:Date.now()+3000}); }
      catch (error) { result.concurrent = error.code; }
      result.first = await first;
      result.secondOrdinary = await session.run({input:'a second serialized turn',
        deadlineMs:Date.now()+3000});
    } else if (mode === 'scope-conflict') {
      recorder.bindScope('fixture-scope', 'foreign-writer');
      try { await session.run({input:'must not create source', deadlineMs:Date.now()+3000}); }
      catch (error) { result.error = {code:error.code, phase:error.phase, state:error.state}; }
    } else if (mode === 'decline') {
      try {
        result.first = await session.run({input:'one ordinary turn', deadlineMs:Date.now()+3000});
        result.secondOrdinary = await session.run({input:'continue without a transfer',
          deadlineMs:Date.now()+3000});
      } catch (error) { result.error = {code:error.code, phase:error.phase, state:error.state}; }
  } else if (mode.startsWith('after-adopt-target-') ||
      ['after-transfer', 'after-release-peer', 'after-adoption-source-change'].includes(mode)) {
      result.first = await session.run({input:'one source turn', deadlineMs:Date.now()+20000});
      if (mode === 'after-adoption-source-change') invalidateProposalSource();
      try { result.adopted = await session.adoptTarget({deadlineMs:Date.now()+5000}); }
      catch (e) { result.adoptionError = e.code; }
    if (result.adopted && mode==='after-adopt-target-late') lateNotice('queued','target-1');
    if (result.adopted) changeHistory('next');
    if (result.adopted) {
      try { result.afterAdoption = await session.run({input:'independent readback',deadlineMs:Date.now()+5000}); }
      catch (e) { if (mode!=='after-adopt-target-late' && !changedHistory && closeEdge!=='next') throw e; result.laterError=e.code; }
    }
    } else if (budgetMode) {
      try {
        result.first = await session.run({input:'one ordinary turn',deadlineMs:Date.now()+20000});
      if (budgetMode.startsWith('adopt-')) {
        result.adopted=await session.adoptTarget({deadlineMs:Date.now()+5000});
        if (budgetMode==='adopt-changed') lateNotice('queued','target-1');
          changeHistory('next');
        result.later=await session.run({input:'A new draft after adoption',deadlineMs:Date.now()+20000});
      }
        if (budgetMode.startsWith('next-')) {
          if (budgetMode==='next-gap') lateNotice('correction');
          if (budgetMode==='next-expire') await new Promise(resolve=>setTimeout(resolve,260));
          const turn=budgetMode==='next-model'?{model:'smaller-model'}:
            budgetMode==='next-profile'?{collaborationMode:{settings:{model:'new-model'}}}:{};
          if (budgetMode==='next-run-entry') {
            let nested, reads=0;
            try { await session.run({input:[],deadlineMs:Date.now()+3000}); }
            catch (e) { result.invalid=e.name; }
            const main=session.run({get input(){
              if (++reads===1) nested=session.run({input:'another input',deadlineMs:Date.now()+3000})
                .then(()=>'unexpected-run',e=>e.code);
              return 'another input';
            },turn,deadlineMs:Date.now()+20000});
            try { result.later=await main; }
            finally { result.nested=await nested; result.reads=reads; }
          } else result.later=await session.run({input:'another input',turn,deadlineMs:Date.now()+20000});
          if (budgetMode==='next-adopt-entry') {
            let nested;
            const main=session.adoptTarget({get deadlineMs(){
              nested=session.adoptTarget({deadlineMs:Date.now()+5000}).then(()=>'unexpected-adoption',e=>e.code);
              return Date.now()+5000;
            }});
            try { result.adopted=await main; } finally { result.nested=await nested; }
          }
          if (budgetMode.endsWith('-adopt')) result.adopted=await session.adoptTarget({deadlineMs:Date.now()+5000});
        }
      }
      catch (e) { result.error={code:e.code,phase:e.phase,cause:e.cause?.message}; }
      result.forecasts=forecasts;
    if (budgetMode==='next-recover') {
      const {finalizeReconciledHandoff}=require(require('node:path').join(
        require('node:path').dirname(sessionFile),'carrier-handoff.cjs'));
      const transferId='direct-after', scopeRef='fixture-scope';
      const before=recorder.read(transferId,scopeRef);
      const {authorityRef,stateRef}=before.state;
      const {ownerDecision,assertCurrent}=retainedOwner;
      const {pendingInputSha256}=ownerDecision;
      const outcome=await finalizeReconciledHandoff({scopeRef,authorityRef,stateRef,transferId,
        deadlineMs:Date.now()+5000,expectedRevision:before.revision,expectedLease:before.lease,
        receiptDigest:null,releaseKind:'native-unsubscribe'},
        {transport:connection.transport,recorder,completedSource:retainedOwner,
          verify(stage,facts) {
            return {decision:'allow',scopeRef,authorityRef,stateRef,sourceRef:'verified:'+stage,
              pendingInputSha256,sourceRecoveryReady:true,singleWriter:true,effectsVerified:true,
              receiptVerified:true,reconciliationAuthorized:true,releaseAuthorized:true,
              priorAttemptQuiesced:true,pauseStateVerified:true,subscriptionReleaseVerified:true,
              subscriptionReleaseEvidenceRef:'native-response',sameConnectionSubscriptionReleased:true};
          }});
      const settled=recorder.settleOwnerTransfer(transferId,outcome.recorderRevision,outcome.lease,
        {ownerDecision,pendingInputSha256,authorityRef,stateRef,writerThreadId:'target-1',
          connectionId:connection.transport.connectionId,sourceRef:'adopt-review',
          releaseEvidenceRef:'native-response',writerFenceEvidenceRef:'verified-writer'},assertCurrent);
      result.recovery={ownerDecision,target:completedInputs.get('target-1'),original:before.state.failure,
        sourceTurn,sourceUnsubscribed,writer:settled.scope.writerThreadId,status:outcome.status};
    }
    } else if (mode === 'after-continue') {
      result.first = await session.run({input:'ordinary',deadlineMs:Date.now()+5000});
    } else if (mode === 'adopt-chain') {
      result.first = await session.run({input:'one source turn', deadlineMs:Date.now()+20000});
      result.adopted = await session.adoptTarget({deadlineMs:Date.now()+3000});
      result.secondTransfer = await session.run({input:'second source carrier',
        deadlineMs:Date.now()+20000});
      try { await session.run({input:'must wait for second adoption', deadlineMs:Date.now()+1000}); }
      catch (error) { result.second = error.code; }
    } else if (mode.startsWith('adopt-')) {
      result.first = await session.run({input:'one source turn', deadlineMs:Date.now()+20000});
      if (mode==='adopt-late-correction') lateNotice('correction');
      adoptionStarted = true;
      const adoptionDeadline = mode === 'adopt-deadline-before-settle' ? 10 :
        adoptionPrecondition ? 8000 : 3000;
      try { result.adopted = await session.adoptTarget({deadlineMs:Date.now()+adoptionDeadline}); }
      catch (error) { result.adoptionError = {code:error.code, state:error.state}; }
    if (result.adopted && (mode.includes('receiver-next-') || ordinary)) {
      changeHistory('next');
      try { result.afterAdoption = await session.run({input:ordinaryInput('independent readback'),deadlineMs:Date.now()+5000}); }
      catch (e) { result.laterError=e.code; }
    }
      if (mode === 'adopt-deadline-before-settle') {
        result.settleCallsAfterDeadline = settleCalls;
        result.statusAfterDeadline = session.snapshot().status;
        result.adopted = await session.adoptTarget({deadlineMs:Date.now()+3000});
      }
      if (['adopt-settle-loss', 'adopt-bad-settle', 'adopt-session-error'].includes(mode) ||
          mode.startsWith('adopt-notice-')) {
        try { await session.adoptTarget({deadlineMs:Date.now()+1000}); }
        catch (error) { result.retry = error.code; }
      }
  } else if (ordinary) {
    try { result.first=await session.run({input:ordinaryInput('prepare a draft'),deadlineMs:Date.now()+3000}); }
    catch (e) { result.error=e.code; }
    } else {
      try { result.first = await session.run({input:'one source turn',
        turn:{effort:'turn-owner-effort', sandboxPolicy:{type:'workspaceWrite'}},
        deadlineMs:Date.now()+20000}); }
      catch (error) { result.error = {code:error.code, phase:error.phase,
        state:error.state, rpcRequest:error.rpcRequest, nativeRequest:error.nativeRequest}; }
      if (mode==='source-ack-late') emit({method:'turn/completed',params:{threadId:'source-1',
        turn:{id:'source-turn-1',status:'failed',items:[],error:{message:'late failure'}}}});
      basisNotice('next');
      if (mode.includes('plain-late-')) {
        const edge=mode.split('-').at(-1);
        const threadId=edge==='peer'?'other':'source-1', turnId=edge==='next'?'new-turn':'source-turn-1';
        const text=edge==='echo'?'one source turn':'Stop. Do not write.';
        if (edge==='native') emit({method:'item/completed',params:{threadId,turnId,
          item:{type:'userMessage',id:'late',content:[{type:'text',text}]}}});
        else emit({method:'rawResponseItem/completed',params:{threadId,turnId,
          item:{type:'message',role:'user',content:[{type:'input_text',text}]}}});
      }
      try { await session.run({input:'must not replay', deadlineMs:Date.now()+1000}); }
      catch (error) { result.second = error.code; }
    }
  if (ordinary) Object.assign(result,{ordinaryCalled,ordinaryAborted});
    result.snapshot = session.snapshot(); result.sent = sent; result.starts = starts;
    result.serverResponses = serverResponses; result.planCalls = planCalls.length;
    result.ownerCalls = ownerCalls.length; result.currentCalls = currentCalls.length;
    result.ownerPhases = ownerPhases;
    result.verifyCalls = verifyCalls; result.recordReads = recordReads;
    result.settleCalls = settleCalls;
    result.changedHistory = changedHistory;
    if (closeEdge) result.closedThread = closedThread;
    result.peerSettleResult = peerSettleResult;
    result.beginCalls = beginCalls; result.afterCalls = afterCalls;
    if (mode.startsWith('origin-') || mode.startsWith('receiver-') || mode.startsWith('after-') || mode.startsWith('decline') || mode.startsWith('resolver-') || mode.startsWith('proposal-') || mode.startsWith('adopt-'))
      result.finalScope = recorder.readScope('fixture-scope');
    if ((veto || mode.startsWith('origin-') || mode.startsWith('receiver-') || mode.startsWith('after-') || mode.startsWith('resolver-release-')) && result.finalScope?.activeTransferId)
      result.activeRecord = recorder.read(result.finalScope.activeTransferId, 'fixture-scope');
    if (mode==='resolver-revoked') result.resolverAborted=ownerAborted;
    if (veto) {
      clearTimeout(stopTimer);
      result.veto={lateWrite,ownerAborted,changedBeforeInterrupt};
    }
    if (mode === 'source-ephemeral' || mode === 'source-persistence-missing') {
      try { recorder.readScope('fixture-scope'); result.scopeReadCode = 'present'; }
      catch (error) { result.scopeReadCode = error.code; }
    }
    console.log(JSON.stringify(result));
  } finally { connection.close(); recorder.close(); }
})().catch(error=>{console.error(error);
  const detail=error.cause?.details?.original;
  console.error('recorder failure:',detail?.attemptedPhase,detail?.cause?.code);
  process.exitCode=1});
'''


RESTORE_SCENARIO = r'''
const {performance} = require('node:perf_hooks');
const {openCarrierRecorder} = require(process.argv[2]);
const {createCodexSourceSession,restoreCodexSourceSession,CodexSourceSessionError} = require(process.argv[1]);
const databasePath=process.argv[3], rawMode=process.argv[4];
const slowRecordMs=Number(process.argv[5]||0);
const sourceMode=rawMode.startsWith('source-'), mode=sourceMode?rawMode.slice(7):rawMode;
const until=ms=>Date.now()+ms, mono=()=>performance.now()+5000;
let threadStarts=0, targetTurn=0, proposalUsed=false;
const oldCalls=[], delivered=[], originalTurns=[];
let oldActivity;
const oldConnection={transport:{connectionId:'old-connection',hostVersion:'fixture-host',
  async request(method,params){oldCalls.push({method,params:JSON.parse(JSON.stringify(params))});
    if(method==='thread/start'){const id=++threadStarts===1?'source-1':'target-1';return {thread:{id,ephemeral:false,status:{type:'idle'}},model:params.model};}
    if(method==='thread/read')return {thread:{id:params.threadId,ephemeral:false,status:{type:'idle'},
      ...(params.includeTurns?{turns:params.threadId==='target-1'?delivered:originalTurns}:{})}};
    if(method==='turn/start'){
      const id=params.threadId==='source-1'?'source-turn':`target-turn-${++targetTurn}`;
      (params.threadId==='target-1'?delivered:originalTurns).push({id,status:'completed',items:[
        {type:'userMessage',id:'input-'+id,content:params.input},
        {type:'agentMessage',id:'answer-'+id,text:'I checked the original.'}]});
      oldActivity={threadId:params.threadId,turnId:id};
      return {turn:{id,status:'inProgress'}};
    }
    if(method==='thread/unsubscribe')return {status:'unsubscribed'};
    throw Error('unexpected old request:'+method);},
  async waitTerminal(threadId,turnId){return {method:'turn/completed',params:{threadId,turn:{id:turnId,status:'completed',items:[]}}};}},
  watchActivity(){return {signal:new AbortController().signal,close(){}}},
  targetTurnState(threadId,turnId){
    return oldActivity?.threadId===threadId && oldActivity.turnId===turnId ? {active:true} : null;
  },
  receiverGuard(){return ()=>{}},
  proposalGuard(){return ()=>{}},
  async receiveTurnActivity(threadId,turnId){
    if(threadId==='source-1'&&!proposalUsed&&(!sourceMode||mode==='active')){proposalUsed=true;return {type:'request',request:{connectionId:'old-connection',hostVersion:'fixture-host',id:41,
      method:'item/tool/call',params:{threadId,turnId,callId:'proposal-call',tool:'accord_request_handoff',namespace:null,arguments:{reason:'fixed'}}}};}
    oldActivity=null;
    return {type:'terminal',terminal:{method:'turn/completed',params:{threadId,turn:{id:turnId,status:'completed',items:[]}}}};
  },
  async respondRequest(){throw Error('unexpected response')},async replyContext(){throw Error('unexpected context')},
  proposalChannel(request,current){let listener=null;return {subscribe(fn){listener=fn;return()=>{listener=null}},
    async respond(response){listener({connectionId:'old-connection',hostVersion:'fixture-host',method:'item/completed',params:{
      threadId:request.params.threadId,turnId:request.params.turnId,item:{type:'dynamicToolCall',id:request.params.callId,
      tool:request.params.tool,namespace:null,status:'completed',success:true,contentItems:response.result.contentItems}}});
    oldActivity=null;
      listener({connectionId:'old-connection',hostVersion:'fixture-host',method:'turn/completed',params:{
        threadId:request.params.threadId,turn:{id:request.params.turnId,status:'completed',items:[]}}});},
    current};}
};
const storedRecorder=openCarrierRecorder({path:databasePath,create:true});
const recorder={...storedRecorder,compareAndSet(...args){
  if(slowRecordMs&&args[2].phase==='writer-transferred')
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)),0,0,slowRecordMs);
  return storedRecorder.compareAndSet(...args);
}};
const verdict=(stage,refs)=>({decision:'allow',scopeRef:refs.scopeRef||'fixture-scope',authorityRef:refs.authorityRef||'authority-1',
  stateRef:refs.stateRef||'state-1',sourceRef:'fixture:'+stage,sourceRecoveryReady:true,targetInitializationSafe:true,
  quiesced:true,noOtherWriters:true,targetSettingsMatch:true,initializationEffectsVerified:true,accepted:true,sourceIdle:true,
  intakeEffectsVerified:true,singleWriter:true,effectsVerified:true,adoptionAuthorized:true});
const oldSession=createCodexSourceSession({connection:oldConnection,recorder,scopeRef:'fixture-scope',
  threadStart:{cwd:'C:/fixture',model:'fixture-model',sandbox:'read-only',approvalPolicy:'never'},
  planResolver(request,context){return {transferId:'settled-transfer',scopeRef:'fixture-scope',authorityRef:'authority-1',stateRef:'state-1',
    source:{threadId:context.threadId,turnId:context.turnId},target:{cwd:'C:/fixture',model:'fixture-model'},handoffText:'fixed intake',
    continuation:{input:'fixed continuation',sandboxPolicy:{type:'readOnly'}},
    deadlineMs:context.deadlineMs-8000,recoveryDeadlineMs:context.deadlineMs-6000}},
  verify(stage,facts){return verdict(stage,facts.packet?.plan||facts)},
  current(){const scope=recorder.readScope('fixture-scope');return {scopeRef:'fixture-scope',authorityRef:'authority-1',stateRef:'state-1',writerThreadId:scope.writerThreadId}},
  ownerRequest(){return {error:{code:-1,message:'unexpected'}}}});
let resumeCalls=0,claimCalls=0,restoredTurnStarts=0,resumed=false,resumeParamsSeen=null,effects=[],restoreReadParams=[];
const forecasting=mode.startsWith('forecast-'), previousId=sourceMode?'source-turn':'target-turn-2';
const guarded=mode.startsWith('guard-'), paged=mode.includes('-paged-');
let approved=false;
function injectRestore(stage){
 const [owner,point,change]=mode.split('-');
 if((guarded||forecasting)&&point===stage&&change&&!effects.includes(point+'-'+change)){
  effects.push(point+'-'+change);changeRestored(change);
 }
}
const restoredTurns=sourceMode?[{id:previousId,status:'completed',items:[
  {type:'userMessage',content:[{type:'text',text:'propose'}]}]}]:delivered;
function changeRestored(kind){
  const threadId=kind==='peer'?'unrelated':sourceMode?'source-1':'target-1';
  const item={type:'userMessage',content:[{type:'text',text:'Pause this work.'}]};
  if(kind==='silent')restoredTurns.at(-1).items.push(item);
  else if(kind==='pause')publish({method:'item/completed',params:{threadId,turnId:previousId,item}});
  else if(kind==='clear')publish({method:'thread/goal/cleared',params:{threadId}});
  else if(kind==='usage')publish({method:'thread/tokenUsage/updated',params:{threadId,turnId:previousId,tokenUsage:usage}});
  else publish({method:'thread/queue/changed',params:{threadId}});
}
const usage={modelContextWindow:4096,last:{totalTokens:1000},total:{totalTokens:12345}};
let publish;
function restoredWire(connectionId){
  const {PassThrough,Writable}=require('node:stream');
  const {createOwnedAppServerConnection}=require(require('node:path').join(require('node:path').dirname(process.argv[1]),'codex-connection.cjs'));
  const stdout=new PassThrough();
  publish=message=>stdout.write(JSON.stringify(message)+'\n');
  const stdin=new Writable({write(chunk,_,done){
    const {id,method,params}=JSON.parse(chunk), {threadId}=params;
    const notify=(method,body)=>publish({method,params:{threadId,...body}});
    const thread={id:threadId,ephemeral:false,status:{type:'idle'},model:'restored-model'};
    if(method==='thread/read'){
      if(!resumeCalls)injectRestore('read');
   if(paged)thread.historyMode='paginated';
      if(params.includeTurns){
        if(paged)throw Error('paged history requires turn pages');
        thread.turns=restoredTurns;
        if(mode==='guard-missing')delete thread.turns;
      }
      publish({id,result:{thread}});
   if(!resumeCalls)injectRestore('reply');
    }else if(method==='thread/turns/list'&&paged){
      const index=Number(params.cursor||0);
      const data=restoredTurns.slice(index,index+1).map(turn=>({...turn,itemsView:'full'}));
      publish({id,result:{data,nextCursor:index+1<restoredTurns.length?String(index+1):null}});
    }
    else if(method==='thread/resume'){
      ++resumeCalls;
      if(mode==='forecast-queued'||mode==='guard-early')notify('thread/queue/changed',{});
      if(mode==='forecast-peer')notify('thread/queue/changed',{threadId:'unrelated'});
      if(mode==='forecast-early')notify('thread/tokenUsage/updated',{turnId:previousId,tokenUsage:usage});
      publish({id,result:{thread,model:thread.model}});
      if(!['forecast-no-event','forecast-early'].includes(mode))notify('thread/tokenUsage/updated',{turnId:previousId,tokenUsage:usage});
      if(mode==='forecast-duplicate')notify('thread/tokenUsage/updated',{turnId:previousId,tokenUsage:usage});
      notify('thread/goal/cleared',{});
    }else if(method==='turn/start'){
      ++restoredTurnStarts;
      const turn={id:'restored-turn',status:'inProgress'};
      publish({id,result:{turn}});notify('turn/started',{turn});
      notify('thread/tokenUsage/updated',{turnId:turn.id,tokenUsage:usage});
      notify('turn/completed',{turn:{...turn,status:'completed'}});
    }else throw Error('unexpected restored RPC');
    done();
  }});
  return createOwnedAppServerConnection({stdin,stdout,connectionId,hostVersion:'fixture-host'});
}
function restoreConnection(id){if(forecasting||guarded)return restoredWire(id);return {transport:{connectionId:id,hostVersion:'fixture-host',
  async request(method,params){
    if(method==='thread/read'){restoreReadParams.push(JSON.parse(JSON.stringify(params)));return {thread:{id:params.threadId,ephemeral:mode==='ephemeral',status:{type:mode==='native-active'?'active':resumed?'idle':'notLoaded'},
      cwd:'C:/restored',model:'restored-model',reasoningEffort:'high',...(params.includeTurns?{turns:restoredTurns}:{})}};}
    if(method==='thread/resume'){resumeCalls++;effects.push('resume');resumeParamsSeen=JSON.parse(JSON.stringify(params));resumed=true;if(mode==='resume-loss'){const e=Error('resume ack lost');e.rpcRequest={connectionId:id,hostVersion:'fixture-host',requestId:'resume-1',method};throw e;}
      return {thread:{id:params.threadId,ephemeral:false,status:{type:'idle'}},cwd:params.cwd,model:params.model,reasoningEffort:params.config?.model_reasoning_effort};}
    if(method==='turn/start'){restoredTurnStarts++;return {turn:{id:'restored-turn',status:'inProgress'}};}
    throw Error('unexpected restore request:'+method);},async waitTerminal(){throw Error('unused')}},
  receiverGuard(){return ()=>{}},
  async receiveTurnActivity(threadId,turnId){return {type:'terminal',terminal:{method:'turn/completed',params:{threadId,turn:{id:turnId,status:'completed',items:[]}}}}},
  async respondRequest(){throw Error('unused')},async replyContext(){throw Error('unused')},proposalChannel(){throw Error('unused')}};}
// Independent fixture evidence supplied to the verifier contract. This unit
// does not claim thread/read exposes native tools or complete history.
const persistedNativeEvidence={checkpointRef:'persisted-checkpoint',tools:['accord_request_handoff','accord_inspect_context']};
function restoreVerifier(stage,facts){
 if(stage==='restore-prepare')injectRestore('prepare');
  if(stage==='restore-prepare')return {decision:'allow',scopeRef:facts.scopeRef,authorityRef:facts.authorityRef,stateRef:facts.stateRef,
    ...(mode==='orphan-prepare'?{pendingInputSha256:'c'.repeat(64)}:{}),
    sourceRef:'restore:prepare',pauseStateVerified:mode!=='pause-unverified',priorControllerQuiesced:true,pendingEffectsReconciled:true,
    restorationAuthorized:true,singleWriter:true,resumeInitializationSafe:true,
    sourceOriginVerified:mode!=='origin-unverified',sourceOriginEvidenceRef:mode==='origin-ref-missing'?'':'fixture:original-start-and-scope-ack-and-native-tools'};
  if(stage==='restore-resumed'){const toolsOk=persistedNativeEvidence.tools.includes('accord_request_handoff')&&persistedNativeEvidence.tools.includes('accord_inspect_context');
    if(mode==='guard-verifying')changeRestored('pause');
    approved=true;
    if(mode==='verifier-session-error')throw new CodexSourceSessionError('CALLBACK_FAILURE','restored effects unverified');
    if(mode==='scope-changed'){effects.push('verifier-claim');recorder.claimScope('fixture-scope',facts.claimedScope)}
    return {decision:'allow',scopeRef:facts.scopeRef,authorityRef:facts.authorityRef,stateRef:facts.stateRef,
    ...(mode==='orphan-resumed'?{pendingInputSha256:'d'.repeat(64)}:{}),
    ...(forecasting&&mode!=='forecast-no-history'?{lastCompleted:{
      sourceRef:'fixture:checked-original',turnId:mode==='forecast-turn'?'else':previousId,
      threadId:facts.target.threadId,hostVersion:'fixture-host',model:mode==='forecast-model'?'old':'restored-model',
      tokenUsage:mode==='forecast-mismatch'?{...usage,last:{totalTokens:3}}:usage,
      remainingTokens:mode==='forecast-less'?128:null}}:{}),
    sourceRef:'restore:resumed',nativeToolEvidenceRef:toolsOk?'fixture-persisted-native-metadata:tools':'',continuityToolsRestored:mode!=='tools-denied'&&toolsOk,
    targetSettingsMatch:facts.resumeParams.cwd==='C:/restored'&&facts.resumeParams.config.model_reasoning_effort==='high',
    historyRetained:persistedNativeEvidence.checkpointRef==='persisted-checkpoint',singleWriter:true,effectsVerified:true};}
  throw Error('unexpected restore verifier:'+stage);
}
function options(connection,rec=recorder){return {connection,recorder:rec,scopeRef:'fixture-scope',verify:restoreVerifier,
  ...(forecasting?{sourceForecast:{maxAgeMs:30000,prepare(){effects.push('prepare');return null},
    estimate({pending,sourceThreadId,turnId,observation,restoredFrom}){
      if(pending){
        if(restoredFrom!=='fixture:checked-original'||turnId!==previousId)throw Error('unbound recovered forecast');
        effects.push('pending');
        if(mode==='forecast-drift')publish({method:'thread/goal/updated',params:{threadId:sourceThreadId}});
      }
      return {sourceRef:'fixture:estimate',observationId:observation.observationId,integrity:'verified',
        paused:false,authorityRef:'authority-1',stateRef:'state-1',pendingInputSha256:pending?.sha256||null,
        estimates:{sourceRef:'fixture:bounded',contextTailUpperBoundTokens:64,nextWorkTokens:200,
          handoffTokens:100,recoveryTokens:100,safetyMarginTokens:10,anticipatedInputTokens:150,
          pendingInputTokens:mode==='forecast-large'?4096:50}};
    }}}:{}),
  planResolver(){throw Error('unused plan')},current({pending,sourceThreadId}){
    if(!forecasting)throw Error('unused current');
    if(pending)effects.push('current');
    if(pending&&mode==='forecast-silent')changeRestored('silent');
    return {scopeRef:'fixture-scope',writerThreadId:sourceThreadId,authorityRef:'authority-1',
      stateRef:'state-1',paused:mode==='forecast-paused',pendingInputSha256:pending?.sha256||null};
  },ownerRequest(){return {error:{code:-1,message:'unused'}}}};}
const restoreArgs=(basis)=>({...sourceMode?{source:{threadId:mode==='wrong-id'?'foreign':'source-1',
  connectionId:mode==='same-connection'?'new-connection':'old-connection',authorityRef:'authority-1',stateRef:'state-1'}}:
  {transferId:'settled-transfer'},expectedScope:basis,deadlineMs:until(5000),
  resume:{cwd:'C:/restored',sandbox:'read-only',approvalPolicy:'never',model:'restored-model',modelProvider:'fixture',effort:'high'}});
(async()=>{let out={};try{
  // Build the settled source before exercising restore guards or lost receipts.
  const transfer=await oldSession.run({input:'propose',deadlineMs:until(20000)});
  const preAdoptScope=oldSession.snapshot().scope;
  if(mode==='active'){
    try{await restoreCodexSourceSession(options(restoreConnection('new-active')),restoreArgs(preAdoptScope))}catch(e){out.error={code:e.code,state:e.state};out.failedSession=e.session.snapshot()}
  }else{
    const adopted=sourceMode?null:await oldSession.adoptTarget({deadlineMs:until(5000)});
    const basis=sourceMode?oldSession.snapshot().scope:adopted.scope;
    out.original=transfer;
    let restoreRecorder=recorder;
    if(mode==='claim-loss')restoreRecorder={bindScope:recorder.bindScope,readScope:recorder.readScope,begin:recorder.begin,
      readScopeTransfer:recorder.readScopeTransfer,
      compareAndSet:recorder.compareAndSet,read:recorder.read,settle:recorder.settle,close:recorder.close,
      claimScope(...args){claimCalls++;effects.push('claim');const value=recorder.claimScope(...args);throw Error('claim ack lost')}};
    else restoreRecorder={bindScope:recorder.bindScope,begin:recorder.begin,
      readScope(...args){
        const value=recorder.readScope(...args);
        if(!resumeCalls)injectRestore(claimCalls?'confirm':'lookup');
   if(approved&&mode.startsWith('guard-scope-')){
          approved=false;
          changeRestored(mode.slice('guard-scope-'.length));
        }
        return value;
      },
      beginFromScope:recorder.beginFromScope,settleOwnerTransfer:recorder.settleOwnerTransfer,
      readScopeTransfer:recorder.readScopeTransfer,
      compareAndSet:recorder.compareAndSet,read:recorder.read,settle:recorder.settle,close:recorder.close,
      claimScope(...args){claimCalls++;effects.push('claim');const value=recorder.claimScope(...args);injectRestore('claim');return value}};
    let requestedRestore=restoreArgs(basis);
    if(mode==='ambiguous-origin')requestedRestore.transferId='settled-transfer';
    if(mode==='invalid-restore')delete requestedRestore.resume;
    if(mode==='expired-restore')requestedRestore.deadlineMs=Date.now()-1;
    let restored;
    try{
      const connection=restoreConnection('new-connection');
    injectRestore('open');
      if(mode==='missing-guard')delete connection.receiverGuard;
      if(mode.includes('guard-history-')){
        if(mode.endsWith('same-text'))delivered[0].items[0].id='replacement';
        if(mode.endsWith('missing-original'))delivered[1].items[1].text='The original is missing.';
        if(mode.endsWith('native-echo')){
          delivered[1].metadata=null;
          delivered[1].items[0].content[0].text_elements=[];
        }
      }
      if(mode==='guard-followup'||mode.includes('guard-history-'))restoredTurns.push({id:'prior-followup',status:'completed',
        items:[{type:'userMessage',content:[{type:'text',text:'A later approved task.'}]}]});
      restored=await restoreCodexSourceSession(options(connection,restoreRecorder),requestedRestore);
      out.restored=restored.snapshot();
      if(mode.startsWith('guard-ready-')||mode.startsWith('guard-paged-'))changeRestored(mode.split('-').at(-1));
      out.turn=await restored.run({input:'ordinary restored turn',deadlineMs:until(5000)});
    }catch(e){const failed=restored||e.session;if(!failed)throw e;
      out.error={code:e.code||e.name,rpcRequest:e.rpcRequest,state:e.state};out.failedSession=failed.snapshot();
      try{await failed.run({input:'must stay failed',deadlineMs:until(1000)})}catch(locked){out.locked=locked.code}}
    if(mode==='success'){
      const before=oldCalls.filter(x=>x.method==='turn/start').length;
      try{await oldSession.run({input:'old writer must fail',deadlineMs:until(1000)})}catch(e){out.oldWriter=e.code}
      out.oldWriterExtraTurns=oldCalls.filter(x=>x.method==='turn/start').length-before;
    }
    if(mode==='resume-loss'||mode==='claim-loss'){
      try{await restoreCodexSourceSession(options(restoreConnection('fresh-retry')),restoreArgs(basis))}catch(e){out.retry=e.code;out.retryState=e.session.snapshot()}
    }
    out.basis=basis;out.currentScope=recorder.readScope('fixture-scope');out.adopted=adopted;
  }
  out.resumeCalls=resumeCalls;out.claimCalls=claimCalls;out.restoredTurnStarts=restoredTurnStarts;out.resumeParamsSeen=resumeParamsSeen;out.restoreReadParams=restoreReadParams;out.effects=effects;out.oldCalls=oldCalls;
}finally{recorder.close()}console.log(JSON.stringify(out))})().catch(e=>{console.error(e);
  const detail=e.cause?.details?.original;
  console.error('recorder failure:',detail?.attemptedPhase,detail?.cause?.code);
  process.exitCode=1});
'''


class CodexSourceSessionTests(unittest.TestCase):
    def test_proposal_retains_a_correction_during_decision_intake_and_release(self):
        with self.subTest(stage='resolve'):
            r = self.run_case('resolver-revoked')
            assert_fields(self, r, {'second': 'SESSION_FAILED', 'snapshot.pendingRequest.id': 102,
                'resolverAborted': True, 'beginCalls': 0, 'planCalls': 1, 'ownerCalls': 1})
            self.assertNotIn(102, [f['id'] for f in r['serverResponses']])
        with self.subTest(stage='intake'):
            r = self.run_case('resolver-veto-intake')
            state = r['activeRecord']['state']
            self.assertEqual(state['writer'], 'source')
            self.assertEqual(state['intakeTurn'], {'threadId': 'target-1', 'turnId': 'target-turn-1'})
            self.assertEqual(state['intakeTurns'][0]['input'], state['plan']['handoffText'])
            self.assertTrue(state['failure']['targetTurnTerminal'])
            self.assertEqual(state['failure']['recovery']['terminal']['params']['turn']['status'], 'interrupted')
            self.assertEqual(sum(f.get('method') == 'turn/start' for f in r['sent']), 2)
        for at in ('response', 'commit', 'ack', 'read'):
            with self.subTest(stage=at):
                r = self.run_case('resolver-release-' + at)
                assert_fields(self, r, {'snapshot.status': 'failed', 'second': 'SESSION_FAILED',
                    'activeRecord.state.phase': 'reconciliation-required',
                    'activeRecord.state.releaseObservation.nativeStatus': 'unsubscribed',
                    'activeRecord.state.failure.code': 'PROPOSAL_SOURCE_CHANGED',
                    'activeRecord.state.pendingEffect': None, 'finalScope.writerThreadId': 'target-1'})
                self.assertEqual(sum(f.get('method') == 'thread/unsubscribe' for f in r['sent']), 1)

    def test_ordinary_approval_tracks_changes_before_and_after_adoption(self):
        for prefix in ('ordinary-', 'adopt-ordinary-'):
            cases = ('stable', 'peer', 'echo', 'earlier', 'repeat', 'new-id', 'queued', 'settings',
                     'edit', 'buffered', 'recheck', 'multi-echo', 'multi-edit', 'multi-partial', 'multi-repeat', 'multi-new-id')
            for case in cases:
                change = case.removeprefix('multi-')
                with self.subTest(prefix=prefix, change=case):
                    result = self.run_case(prefix + case)
                    stale = change not in ('stable', 'peer', 'echo', 'earlier')
                    self.assertEqual(sum(f['id'] == 401 for f in result['serverResponses']), int(not stale))
                    self.assertEqual(result['ordinaryCalled'], int(change != 'buffered'))
                    self.assertEqual(result['ordinaryAborted'], change in ('queued', 'settings', 'edit', 'partial', 'repeat', 'new-id'))
                    if stale:
                        assert_fields(self, result, {'snapshot.status': 'failed', 'snapshot.pendingRequest.id': 401})
                    else:
                        key = 'first' if prefix == 'ordinary-' else 'afterAdoption'
                        self.assertEqual(result[key]['status'], 'completed')
                    if prefix == 'adopt-ordinary-':
                        self.assertEqual(result['finalScope']['writerThreadId'], 'target-1')

    def test_ordinary_approval_distinguishes_existing_corrections_from_new_input(self):
        for prefix in ('ordinary-', 'adopt-ordinary-'):
            for edge in ('reviewed', 'reviewed-buffered', 'reviewed-incomplete', 'reviewed-late', 'reviewed-repeat'):
                with self.subTest(prefix=prefix, edge=edge):
                    r = self.run_case(prefix + edge)
                    self.assertEqual((r['ordinaryCalled'], r['ordinaryAborted'],
                                      sum(f['id'] == 401 for f in r['serverResponses'])),
                                     (int(edge not in ('reviewed-buffered', 'reviewed-incomplete')),
                                      edge in ('reviewed-late', 'reviewed-repeat'),
                                      int(edge == 'reviewed')))
                    if edge == 'reviewed':
                        self.assertEqual(r['snapshot']['status'], 'ready')
                    else:
                        assert_fields(self, r, {'snapshot.status': 'failed', 'snapshot.pendingRequest.id': 401})

    def test_plain_source_stay_checks_native_inputs_before_owner_or_next_turn(self):
        for prefix in ('after-', '', 'after-budget-text-room-'):
            for change in ('echo', 'ack', 'ackfinal', 'notice', 'started', 'raw'):
                with self.subTest(prefix=prefix, change=change):
                    r = self.run_case(f'{prefix}plain-{change}')
                    self.assertEqual((r['ownerCalls'], r['serverResponses']), (0, []))
                    if change == 'echo':
                        self.assertTrue(r['first']['sourceWritable'])
                        continue
                    self.assertEqual((r['afterCalls'], sum(f.get('method') == 'turn/start' for f in r['sent']),
                                      r.get('first', {}).get('sourceWritable', False)), ([], 1, False))
                    if prefix == 'after-budget-text-room-':
                        self.assertEqual((r['forecasts'], r['first']['status']), ([], 'held'))
                    else:
                        self.assertEqual((r['snapshot']['status'], r['second']), ('failed', 'SESSION_FAILED'))

    def test_source_retention_tracks_thread_changes_from_dispatch_to_next_send(self):
        for prefix in ('plain-', 'after-plain-'):
            for edge in ('early-cleared', 'early-disconnected', 'early-queued', 'acknowledged-updated',
                         'active-cleared', 'active-disconnected', 'active-queued', 'terminal-queued',
                         'next-cleared', 'next-disconnected', 'next-queued',
                         'early-status', 'active-peer', 'terminal-status', 'next-settings'):
                with self.subTest(prefix=prefix, edge=edge):
                    r = self.run_case(prefix + 'basis-' + edge)
                    allowed = edge in ('early-status', 'active-peer', 'terminal-status', 'next-settings')
                    self.assertEqual(sum(f.get('method') == 'turn/start' for f in r['sent']), 2 if allowed else 1)
                    self.assertEqual((r['ownerCalls'], r['serverResponses']), (0, []))
                    if allowed:
                        self.assertTrue(r['first']['sourceWritable'])
                        self.assertEqual(r['snapshot']['status'], 'ready')
                    elif edge.startswith('next-'):
                        self.assertTrue(r['first']['sourceWritable'])
                        self.assertEqual(r['second'], 'SOURCE_RECEIPT_UNAVAILABLE')
                    else:
                        assert_fields(self, r, {'afterCalls': [], 'error.code': 'SOURCE_RECEIPT_UNAVAILABLE',
                                                'second': 'SESSION_FAILED'})

    def test_thread_change_precedes_ordinary_approval_or_handoff_proposal(self):
        for edge in ('early-cleared', 'acknowledged-disconnected', 'active-queued'):
            with self.subTest(edge=edge):
                r = self.run_case('ordinary-basis-' + edge)
                assert_fields(self, r, {'ordinaryCalled': 0, 'serverResponses': [],
                                        'snapshot.pendingRequest.id': 401, 'error': 'SERVER_REQUEST_FAILED'})
        for edge in ('cleared', 'disconnected', 'queued'):
            with self.subTest(edge=edge):
                r = self.run_case('decline-basis-proposal-' + edge)
                assert_fields(self, r, {'planCalls': 0, 'snapshot.pendingRequest.id': 102,
                                        'second': 'SESSION_FAILED'})
                self.assertNotIn(102, [f['id'] for f in r['serverResponses']])

    def test_forecast_without_owner_request_holds_an_unsettled_thread(self):
        for edge in ('early-queued', 'active-cleared', 'active-disconnected', 'active-queued'):
            with self.subTest(edge=edge):
                r = self.run_case('after-budget-text-room-plain-basis-' + edge)
                assert_fields(self, r, {'first.status': 'held', 'first.sourceWritable': False,
                                        'forecasts': [], 'ownerCalls': 0, 'afterCalls': [], 'serverResponses': []})
                self.assertEqual(sum(f.get('method') == 'turn/start' for f in r['sent']), 1)

    def test_retained_source_rechecks_late_input_on_the_completed_turn(self):
        for edge in ('raw', 'native', 'echo', 'peer', 'next'):
            with self.subTest(edge=edge):
                r = self.run_case('after-plain-late-' + edge)
                self.assertTrue(r['first']['sourceWritable'])
                changed = edge in ('raw', 'native')
                self.assertEqual(sum(f.get('method') == 'turn/start' for f in r['sent']), 1 if changed else 2)
                if changed:
                    self.assertEqual(r['second'], 'SOURCE_RECEIPT_UNAVAILABLE')

    def test_receiver_change_during_approval_blocks_only_the_affected_turn(self):
        for path in ('after', 'resolver'):
            for edge in ('echo', 'peer', 'queued', 'edit', 'new', 'interrupted', 'failed', 'completed'):
                with self.subTest(path=path, edge=edge):
                    r = self.run_case(path + '-veto-recipient-' + edge)
                    changed = edge not in ('echo', 'peer')
                    self.assertEqual(r['veto']['ownerAborted'], changed)
                    self.assertEqual(sum(f['id'] == 205 for f in r['serverResponses']), int(not changed))
                    self.assertEqual([f['params'] for f in r['sent'] if f.get('method') == 'turn/interrupt'],
                                     [{'threadId': 'target-1', 'turnId': 'target-turn-2'}]
                                     if edge in ('queued', 'edit') else [])
                    if changed:
                        self.assertNotIn('thread/unsubscribe', [f.get('method') for f in r['sent']])
                        self.assertEqual(r['activeRecord']['state']['writer'], 'target')
                    else:
                        self.assertEqual(r['first']['status'], 'transferred')

    def test_unchanged_summary_cannot_hide_new_history_across_adoption(self):
        for prefix in ('after-adopt-target-', 'after-budget-adopt-', 'adopt-'):
            for point in ('review', 'settle', 'readback', 'next', 'estimate'):
                if point == 'estimate' and not prefix.startswith('after-budget'):
                    continue
                for change in ('edit', 'paged-extra', 'missing-original', 'paged-same-text'):
                    with self.subTest(prefix=prefix, point=point, change=change):
                        r = self.run_case(prefix + 'receiver-' + point + '-' + change)
                        self.assertEqual(sum(f.get('method') == 'turn/start' for f in r['sent']), 3)
                        self.assertEqual(r['settleCalls'], int(point != 'review'))
                        self.assertEqual(r['finalScope']['writerThreadId'], 'target-1')
                        self.assertNotIn('afterAdoption', r)
                        self.assertNotIn('later', r)
                        if point in ('settle', 'readback'):
                            self.assertNotIn('adopted', r)
                            self.assertEqual(r['snapshot']['phase'], 'adopt-target-settle-unknown')
                        elif point == 'review':
                            self.assertNotIn('adopted', r)
                        else:
                            self.assertEqual(r['adopted']['status'], 'adopted')
                            self.assertEqual(r['snapshot']['status'], 'failed')
                            self.assertEqual(len(r['snapshot']['pendingInputSha256']), 64)

    def test_thread_close_at_final_adoption_or_input_read_checks_the_exact_receiver(self):
        for prefix, outcome in (('after-adopt-target-', 'afterAdoption'), ('after-budget-adopt-', 'later')):
            for history in ('legacy', 'paged'):
                for edge in ('readback', 'next', 'peer', 'source'):
                    with self.subTest(prefix=prefix, history=history, edge=edge):
                        r = self.run_case(f'{prefix}receiver-closed-{history}-{edge}')
                        self.assertEqual(r['closedThread'], {'peer': 'independent', 'source': 'source-1'}
                                         .get(edge, 'target-1'))
                        self.assertEqual([f['params']['threadId'] for f in r['sent']
                                          if f.get('method') == 'thread/unsubscribe'], ['source-1'])
                        self.assertEqual(r['settleCalls'], 1)
                        self.assertEqual(r['finalScope']['writerThreadId'], 'target-1')
                        starts = [f['params']['threadId'] for f in r['sent'] if f.get('method') == 'turn/start']
                        if edge in ('peer', 'source'):
                            self.assertEqual(r['adopted']['status'], 'adopted')
                            self.assertEqual(r[outcome]['status'], 'completed')
                            self.assertEqual(starts, ['source-1', 'target-1', 'target-1', 'target-1'])
                            continue
                        self.assertEqual(starts, ['source-1', 'target-1', 'target-1'])
                        self.assertNotIn(outcome, r)
                        if edge == 'readback':
                            self.assertNotIn('adopted', r)
                            self.assertEqual(r['snapshot']['phase'], 'adopt-target-settle-unknown')
                        else:
                            self.assertEqual(r['adopted']['status'], 'adopted')
                            self.assertEqual(r['snapshot']['status'], 'failed')
                            self.assertEqual(len(r['snapshot']['pendingInputSha256']), 64)

    def test_receiver_is_checked_through_adoption_and_before_the_next_input(self):
        for edge in ('queue', 'turn', 'peer', 'late'):
            with self.subTest(edge=edge):
                r = self.run_case('after-adopt-target-' + edge)
                if edge == 'peer':
                    self.assertEqual(r['afterAdoption']['status'], 'completed')
                    continue
                self.assertEqual(sum(f.get('method') == 'turn/start' for f in r['sent']), 3)
                self.assertNotIn('afterAdoption', r)
                self.assertEqual(r['finalScope']['writerThreadId'], 'target-1')
                if edge == 'late':
                    self.assertIn('laterError', r)
                    self.assertEqual(r['settleCalls'], 1)
                else:
                    self.assertIn('adoptionError', r)
                    self.assertEqual(r['settleCalls'], 0)
        for edge in ('settle', 'read'):
            with self.subTest(edge=edge):
                r = self.run_case('adopt-notice-receiver-' + edge)
                self.assertEqual(r['snapshot']['phase'], 'adopt-target-settle-unknown')
                self.assertEqual(r['settleCalls'], 1)
                self.assertNotIn('adopted', r)

    def test_source_withdrawal_interrupts_its_active_target_without_waiting_for_a_callback(self):
        for path in ('after', 'resolver'):
            for edge in ('queue', 'ack', 'owner', 'source-request', 'lost'):
                with self.subTest(path=path, edge=edge):
                    r = self.run_case(path + '-veto-' + edge)
                    frames = r['sent']
                    self.assertFalse(r['veto']['lateWrite'])
                    self.assertEqual(r['veto']['ownerAborted'], edge == 'owner')
                    self.assertEqual([f['params'] for f in frames if f.get('method') == 'turn/interrupt'],
                                     [{'threadId': 'target-1', 'turnId': 'target-turn-2'}])
                    self.assertNotIn(205, [f['id'] for f in r['serverResponses']])
                    self.assertNotIn('thread/unsubscribe', [f.get('method') for f in frames])
                    self.assertEqual(sum(f.get('method') == 'turn/start' for f in frames), 3)
                    assert_fields(self, r, {'second': 'SESSION_FAILED', 'snapshot.status': 'failed',
                        'activeRecord.state.phase': 'reconciliation-required',
                        'activeRecord.state.sourceRecovery': 'retained',
                        'activeRecord.state.writer': 'target'})
                    state = r['activeRecord']['state']
                    if edge == 'lost':
                        self.assertEqual(state['pendingEffect']['method'], 'turn/interrupt')
                        self.assertFalse(state['failure']['targetTurnTerminal'])
                    else:
                        self.assertIsNone(state['pendingEffect'])
                        self.assertEqual(state['failure']['recovery']['terminal']['params']['turn']['status'],
                                         'interrupted')

    def test_withdrawal_does_not_interrupt_an_unrelated_finished_or_unconfirmed_target(self):
        for path in ('after', 'resolver'):
            for edge in ('new-turn', 'terminal', 'closed', 'raced', 'peer'):
                with self.subTest(path=path, edge=edge):
                    r = self.run_case(path + '-veto-' + edge)
                    methods = [f.get('method') for f in r['sent']]
                    self.assertNotIn('turn/interrupt', methods)
                    if edge == 'peer':
                        self.assertEqual(r['first']['status'], 'transferred')
                        self.assertEqual(methods.count('thread/unsubscribe'), 1)
                    else:
                        self.assertEqual(r['second'], 'SESSION_FAILED')
                        self.assertNotIn('thread/unsubscribe', methods)
                        self.assertEqual(r['veto']['changedBeforeInterrupt'], edge == 'raced')
                        self.assertEqual(r['snapshot']['status'], 'failed')
                        self.assertEqual(r['activeRecord']['state']['sourceRecovery'], 'retained')
                        if edge == 'terminal':
                            self.assertTrue(r['activeRecord']['state']['failure']['targetTurnTerminal'])

    def test_native_proposal_rejects_a_reclaimed_writer_even_when_thread_matches(self):
        for at in ('before', 'during', 'begin', 'unsupported'):
            with self.subTest(at=at):
                r = self.run_case('resolver-token-' + at)
                assert_fields(self, r, {'snapshot.status': 'failed', 'second': 'SESSION_FAILED',
                    'finalScope.activeTransferId': None, 'finalScope.writerThreadId': 'source-1',
                    'beginCalls': int(at == 'begin'), 'planCalls': int(at != 'before')})
                self.assertEqual(len(r['starts']), 1)
                self.assertNotIn(102, [f['id'] for f in r['serverResponses']])
                self.assertNotIn('thread/unsubscribe', [f.get('method') for f in r['sent']])

    def test_native_proposal_and_forecast_share_one_current_reader(self):
        for disposition in ('idle', 'paused', 'pending', 'unknown'):
            with self.subTest(disposition=disposition):
                r = self.run_case('mixed-' + disposition)
                self.assertEqual(r['currentCalls'], 1)
                if disposition == 'idle':
                    self.assertEqual(r['first']['status'], 'transferred')
                    self.assertEqual(len(r['starts']), 2)
                else:
                    self.assertEqual(r['snapshot']['status'], 'failed')
                    self.assertEqual(len(r['starts']), 1)
                    self.assertNotIn('thread/unsubscribe', [f.get('method') for f in r['sent']])

    def test_source_session_supplies_independent_owner_for_pending_input_recovery(self):
        r = self.run_case('after-budget-next-recover')
        recovery = r['recovery']
        self.assertEqual(recovery['original']['stage'], 'release:source-unsubscribe')
        self.assertEqual(recovery['status'], 'finalized')
        self.assertEqual(recovery['ownerDecision']['pendingInputSha256'], r['forecasts'][1]['pending'])
        self.assertEqual(recovery['ownerDecision']['turnId'], 'source-turn-1')
        self.assertEqual(recovery['sourceTurn'], 1)
        self.assertEqual(recovery['sourceUnsubscribed'], 1)
        self.assertEqual(recovery['writer'], 'target-1')
        self.assertEqual([t['items'][0]['content'][0]['text'] for t in recovery['target']],
                         ['Pending draft only: another input', 'Continue.'])

    def test_owner_recovery_binds_correction_through_release_settlement_and_resume(self):
        modes = ('failed-before-transfer', 'erase-owner', 'replace-owner', 'no-guard', 'foreign-owner', 'continuation-reconcile',
                 'reconciled-release', 'late-change', 'reconciled-release-recover', 'double-loss',
                 'release-only', 'new-controller', 'restore-prepare', 'restore-resumed',
                 'reconciled-release-observed', 'confirmed', 'no-pending', 'not-loaded', 'observed-again',
                 'relabel-source', 'same-recovery-controller', 'retarget', 'undo-writer', 'changed-at-commit',
                 'failed-source-missing', 'continuation-source-moved', 'source-interrupted',
                 'tip-pinned', 'tip-start-unknown', 'tip-start-malformed',
                 'earlier-reconcile', 'earlier-release', 'paged-earlier-reconcile', 'paged-earlier-release',
                 'tip-read-prepare', 'tip-read-quiesced', 'tip-read-target-created',
                 'paged-tip-read-prepare', 'paged-tip-read-quiesced', 'paged-tip-read-target-created',
                 'paged-tip-summary-target-created', 'paged-tip-revision-target-created',
                 'paged-tip-cursor-target-created', 'tip-incomplete-target-created',
                 'empty-stable', 'empty-peer', 'empty-fork', 'empty-mixed', 'empty-new-reader',
                 'empty-new-history', 'empty-pause-after-commit', 'empty-reverse', 'empty-unknown-intake',
                 'empty-page-stable', 'empty-page-peer', 'empty-page-pause', 'empty-page-before-read',
                 'empty-page-first-pass', 'empty-page-queued', 'empty-page-last-header',
                 'empty-page-after-commit', 'empty-page-readback', 'empty-new-page-before-read',
                 'empty-new-page-peer', 'empty-new-page-pause', 'empty-new-page-queued',
                 'empty-page-socket-stable', 'empty-page-socket-closing',
                 'empty-intake-stable', 'empty-intake-peer', 'empty-intake-pause', 'empty-intake-queued',
                 'empty-page-clock', 'empty-page-at-commit', 'empty-new-page-foreign',
                 'empty-page-unowned-at-commit',
                 'empty-page-unowned-stable',
                 'empty-intake-failed-status-different',
                 'empty-intake-failed-failure-different',
                 'empty-intake-failed-summary-stable',
                 'empty-intake-failed-summary-different',
                 'empty-direct-loss-status-different',
                 'empty-direct-loss-summary-different',
                 'empty-direct-loss-event-different',
                 'empty-direct-loss-full-different',
                 'empty-direct-loss-summary-stable',
                 'empty-direct-loss-release-event-different',
                 'empty-intake-failed-stable', 'empty-intake-failed-pause',
                 'empty-intake-failed-echo-stable', 'empty-intake-failed-echo-different',
                 'empty-direct-loss-echo-stable', 'empty-direct-loss-echo-different',
                 'empty-direct-loss-echo-release-stable', 'empty-direct-loss-echo-release-different',
                 'empty-direct-stable', 'empty-direct-target-created', 'empty-direct-accepted',
                 'empty-direct-queued', 'empty-direct-last-header', 'empty-direct-socket-closing',
                 'empty-direct-explicit-stable', 'empty-direct-wrapped-stable', 'empty-direct-socket-explicit-stable',
                 'empty-direct-unset-target-created', 'empty-direct-override',
                 'empty-direct-foreign-override', 'empty-direct-native-override',
                 'empty-direct-socket-foreign-override', 'empty-direct-rebuilt-target-created',
                 'empty-direct-rebuilt-extra-target-created', 'empty-direct-rebuilt-extra-stable',
                 'empty-direct-rebuilt-extra-local-hold', 'empty-direct-socket-rebuilt-extra-target-created',
                 'empty-direct-loss-stable', 'empty-direct-loss-continuation-reconcile',
                 'empty-page-local-pause',
                 'empty-page-local-after-commit',
                 'empty-intake-local-readback',
                 'empty-new-page-local-pause',
                 'empty-page-local-stable',
                 'empty-direct-loss-local-continuation-reconcile',
                 'empty-direct-loss-local-read-continuation-reconciled',
                 'empty-direct-loss-local-reconciled-release',
                 'empty-direct-loss-local-read-release-authorized',
                 'empty-direct-loss-local-in-flight',
                 'empty-direct-loss-local-read-source-subscription-released',
                 'empty-direct-loss-local-stable',
                 'empty-direct-loss-socket-local-read-release-authorized',
                 'empty-direct-loss-combined-reconciled-release',
                 'empty-page-combined-pause',
                 'empty-direct-loss-read-continuation-reconciled', 'empty-direct-loss-reconciled-release',
                 'empty-direct-loss-read-release-authorized', 'empty-direct-loss-read-release-observed',
                 'empty-direct-loss-in-flight',
                 'empty-direct-loss-reconciled-release-observed', 'empty-direct-loss-read-source-subscription-released',
                 'empty-direct-loss-queued', 'empty-direct-loss-last-header', 'empty-direct-loss-socket-closing',
                 'empty-queued', 'empty-pause', 'empty-source', 'empty-drift', 'empty-backwards', 'empty-changed',
                 'paged-recovery', 'paged-failed', 'paged-changed',
                 'source-duplicated', 'unavailable-history',
                 'receiver-read-release-authorized', 'receiver-ack-release-authorized',
                 'paged-receiver-read-release-authorized', 'paged-receiver-ack-release-authorized',
                 'origin-read-release-authorized', 'origin-ack-release-authorized',
                 'paged-origin-read-release-authorized', 'paged-origin-ack-release-authorized',
                 'rewrite-read-release-authorized', 'rewrite-ack-release-authorized',
                 'paged-rewrite-read-release-authorized', 'paged-rewrite-ack-release-authorized',
                 'pause-read-failed-source-reconciled', 'pause-read-continuation-reconciled',
                 'pause-read-release-authorized', 'pause-read-source-subscription-released',
                 'pause-ack-continuation-reconciled', 'pause-ack-source-subscription-released')
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('owner_recovery.cjs')),
                                     directory, *modes], capture_output=True, text=True, encoding='utf-8', timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), list(modes))

    def test_late_source_notice_prevents_dispatch_with_stale_instructions(self):
        for via in ("after", "moving"):
            for notice in ("correction", "starting", "raw", "compact", "legacy", "route", "settings",
                           "queued", "reverted", "cleared", "disconnected"):
                with self.subTest(via=via, notice=notice):
                    r = self.run_case(f"{via}-notice-{notice}")
                    self.assertEqual(len(r["starts"]), 1)
                    self.assertEqual(sum(m.get("method") == "turn/start" for m in r["sent"]), 1)
                    self.assertEqual(r["planCalls"], int(via == "moving"))
                    if via == "moving":
                        self.assertEqual(r["snapshot"]["failure"]["cause"]["code"], "PROPOSAL_SOURCE_CHANGED")
                    self.assertEqual(r["snapshot"]["status"], "failed")
                    self.assertEqual(r["second"], "SESSION_FAILED")
                    self.assertNotIn("thread/unsubscribe", [m.get("method") for m in r["sent"]])
        neighbor = self.run_case("after-neighbor")
        self.assertEqual(neighbor["first"]["status"], "transferred")

    def test_correction_on_previous_source_before_adoption_keeps_recovery(self):
        r = self.run_case("adopt-late-correction")
        self.assertEqual(r["first"]["status"], "transferred")
        self.assertNotIn("adopted", r)
        self.assertEqual(r["snapshot"]["status"], "transferred")
        self.assertIsNotNone(r["finalScope"]["activeTransferId"])
        self.assertEqual(r["settleCalls"], 0)
        self.assertFalse(r["first"]["sourceWritable"])

    def test_correction_during_settlement_blocks_retry_without_reverting_a_committed_writer(self):
        for point in ("settle", "read"):
            with self.subTest(point=point):
                r = self.run_case("adopt-notice-" + point)
                self.assertNotIn("adopted", r)
                self.assertEqual(r["settleCalls"], 1)
                self.assertEqual(r["snapshot"]["status"], "failed")
                self.assertEqual(r["snapshot"]["phase"], "adopt-target-settle-unknown")
                self.assertEqual(r["finalScope"]["writerThreadId"], "target-1")
                self.assertIsNone(r["finalScope"]["activeTransferId"])

    def test_proposal_tracks_source_binding_through_terminal(self):
        for who in ("source", "peer"):
            with self.subTest(who=who):
                r = self.run_case(f"moving-rebind-{who}")
                methods = [m.get("method") for m in r["sent"]]
                self.assertEqual(methods.count("thread/resume"), 1)
                self.assertEqual(r["planCalls"], 1)
                if who == "peer":
                    self.assertEqual(r["first"]["status"], "transferred")
                    continue
                self.assertEqual(len(r["starts"]), 1)
                self.assertEqual(methods.count("turn/start"), 1)
                self.assertNotIn("thread/unsubscribe", methods)
                self.assertEqual(r["snapshot"]["status"], "failed")
                self.assertEqual(r["second"], "SESSION_FAILED")

    def test_proposal_fault_stops_source_and_target_request_effects_at_live_boundaries(self):
        for phase, request_id in (('source', 105), ('target', 200)):
            for point in ('before', 'receive', 'owner'):
                with self.subTest(phase=phase, point=point):
                    result = self.run_case(f'fault-{phase}-{point}')
                    assert_fields(self, result, {'snapshot.status': 'failed', 'second': 'SESSION_FAILED'})
                    self.assertNotIn(request_id, {frame['id'] for frame in result['serverResponses']})
                    self.assertEqual(result['ownerCalls'], 2 if point == 'owner' else 1)
                    self.assertEqual(len(result['starts']), 1 if phase == 'source' else 2)
                    self.assertEqual(result['snapshot']['failure']['cause']['code'],
                                     'PROPOSAL_SOURCE_CHANGED')
                    if point != 'before':
                        self.assertEqual(result['snapshot']['pendingRequest']['id'], request_id)
                    self.assertFalse(any(frame.get('method') == 'thread/unsubscribe'
                                         for frame in result['sent']))

    def test_owner_request_rechecks_writer_token_and_unknown_scope_at_both_boundaries(self):
        for mode in ["stable"] + [f"{point}-{loss}" for point in ("before", "during")
                                  for loss in ("writer", "token", "unknown")]:
            with self.subTest(mode=mode):
                run = subprocess.run([shutil.which("node"), "-e", SCOPE_REQUEST_SCENARIO,
                    str(MODULE), mode], capture_output=True, text=True, encoding="utf-8", timeout=5)
                self.assertEqual(run.returncode, 0, run.stderr)
                result = json.loads(run.stdout)
                self.assertEqual(result["ownerCalls"], 0 if mode.startswith("before") else 1)
                self.assertEqual(result["replies"], 1 if mode == "stable" else 0)
                self.assertEqual(result["code"], None if mode == "stable" else
                    "SOURCE_SCOPE_UNKNOWN" if mode.endswith("unknown") else "SOURCE_SCOPE_CHANGED")
                if mode != "stable":
                    assert_fields(self, result, {
                        'retry': 'SESSION_FAILED', 'snapshot.status': 'failed',
                        'snapshot.pendingRequest.id': 1,
                    })

    def run_case(self, mode, *, slow_record_ms=0, slow_release_ms=0,
                 handoff_work_ms=0, target_tools=None):
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp) / "carrier.sqlite"
            # The shared scenario exceeds Windows' command-line length.
            command = [shutil.which("node"), "-",
                       str(ROOT / "runtime" / "codex-connection.cjs"),
                       str(ROOT / "runtime" / "carrier-recorder.cjs"),
                       str(MODULE), mode, str(database), str(slow_record_ms),
                       str(slow_release_ms), str(handoff_work_ms), json.dumps(target_tools)]
            completed = subprocess.run(command, input=NODE_SCENARIO, capture_output=True, text=True,
                                       encoding="utf-8", timeout=50 if mode == "adopt-chain" else 30)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            return json.loads(completed.stdout)

    def test_direct_completed_source_guard_rejects_false_and_async_decisions_before_begin(self):
        script = """
const {handoff} = require(process.argv[1]);
const plan = {transferId:'t', scopeRef:'scope', authorityRef:'authority', stateRef:'state',
  source:{threadId:'source'}, target:{cwd:'C:/fixture',model:'m'},handoffText:'read',
  continuation:{input:'act',sandboxPolicy:{type:'readOnly'}},
  deadlineMs:Date.now()+4000,recoveryDeadlineMs:Date.now()+5000};
const ownerDecision = {origin:'connection-owner',decision:'handoff',sourceThreadId:'source',
  turnId:'original-turn',sourceRef:'original-result'};
let effects = 0;
const touch = () => { effects++; throw Error('unexpected effect'); };
const deps = {transport:{connectionId:'owned',hostVersion:'fixture',request:touch,waitTerminal:touch},
  recorder:{begin:touch,compareAndSet:touch},verify:touch};
(async () => {
  const codes = [];
  for (const assertCurrent of [() => false, async () => true, async () => {throw Error('rejected');}]) {
    try {await handoff(plan,deps,{ownerDecision,assertCurrent});}
    catch (e) {codes.push(e.code);}
  }
  console.log(JSON.stringify({codes,effects}));
})().catch(e => {console.error(e);process.exitCode=1;});
"""
        proc = subprocess.run([shutil.which("node"), "--unhandled-rejections=strict", "-e", script,
                               str(ROOT / "runtime" / "carrier-handoff.cjs")], cwd=ROOT,
                              capture_output=True, text=True, check=True, timeout=10)
        self.assertEqual(json.loads(proc.stdout), {"codes": ["OWNER_BASIS_CHANGED"] * 3, "effects": 0})

    def test_ordinary_completed_turn_forecasts_the_next_input_before_selecting_handoff(self):
        for case in ('room', 'equal', 'over', 'peer', 'peer-before', 'early-peer'):
            with self.subTest(case=case):
                result = self.run_case('after-budget-' + case)
                self.assertNotIn('error', result)
                sample = result['forecasts'][0]['sample']
                self.assertEqual(sample['occupancy'], 100)
                self.assertEqual(sample['occupancyScope'], 'last-response-boundary')
                self.assertEqual(sample['conditions']['turnId'], 'source-turn-1')
                self.assertFalse(sample['sourceReleaseAllowed'])
                self.assertEqual(result['planCalls'], 0)
                self.assertNotIn('turn/interrupt', [x.get('method') for x in result['sent']])
                self.assertEqual(result['snapshot']['forecast']['remainingAfterReserves'], 700)
                if case == 'room':
                    self.assertEqual(result['first']['status'], 'completed')
                    self.assertEqual(result['snapshot']['forecast']['decision'], 'continue-bounded')
                    self.assertEqual(len(result['forecasts']), 1)
                    self.assertFalse(result['afterCalls'])
                    self.assertEqual(len(result['starts']), 1)
                else:
                    self.assertEqual(result['first']['status'], 'transferred')
                    self.assertEqual(result['forecasts'][1]['decision'], 'prepare-handoff')
                    self.assertEqual(result['first']['target']['threadId'], 'target-1')
                    self.assertEqual(len(result['starts']), 2)

    def test_entry_is_exclusive_before_reading_run_and_adoption_options(self):
        for case in ('run', 'prepare', 'adopt'):
            with self.subTest(case=case):
                result = self.run_case('after-budget-next-' + case + '-entry')
                if case == 'prepare':
                    self.assertIn({'reentry': 'RUN_IN_PROGRESS'}, result['forecasts'])
                else:
                    self.assertEqual(result['nested'], 'RUN_IN_PROGRESS')
                self.assertNotIn('error', result)
                if case == 'run':
                    self.assertEqual(result['invalid'], 'TypeError')
                    self.assertEqual(result['reads'], 1)
                    self.assertEqual(result['later']['status'], 'completed')
                else:
                    self.assertEqual(result['later']['status'], 'transferred')
                if case == 'adopt':
                    self.assertEqual(result['adopted']['status'], 'adopted')
                    self.assertEqual(result['settleCalls'], 1)
                self.assertEqual(sum(x.get('method') == 'turn/start' and x['params']['threadId'] == 'source-1'
                                     for x in result['sent']), 2 if case == 'run' else 1)

    def test_hot_adoption_checks_pending_input_against_the_receivers_last_turn(self):
        for case in ('fits', 'equal', 'over', 'paused', 'changed', 'unknown'):
            with self.subTest(case=case):
                result = self.run_case('after-budget-adopt-' + case)
                self.assertEqual(result['adopted']['sourceThreadId'], 'target-1')
                sent = [row['params']['input'][0]['text'] for row in result['sent']
                        if row.get('method') == 'turn/start' and row['params']['threadId'] == 'target-1']
                self.assertEqual(sent, ['Read the scoped material.', 'Continue.'] +
                                 (['A new draft after adoption'] if case == 'fits' else []))
                if case == 'changed':
                    self.assertEqual(result['error']['phase'], 'pending-input-check')
                    continue
                if case == 'fits':
                    self.assertEqual(result['later']['status'], 'completed')
                else:
                    self.assertEqual(result['later']['status'], 'held')
                    self.assertFalse(result['later']['inputSentToSource'])
                if case != 'unknown':
                    before = next(x for x in result['forecasts'] if 'target' in x)
                    self.assertEqual(before['target'], 'target-turn-2')
                    self.assertEqual(len(before['pending']), 64)
                    self.assertEqual(result['forecasts'].count({'decision': 'prepare-handoff'}),
                                     2 if case in ('equal', 'over') else 1)

    def test_source_forecast_rechecks_the_actual_input_before_the_next_dispatch(self):
        for case in ('fits', 'grown', 'model', 'gap', 'change', 'paused', 'stale', 'mismatch',
                     'missing-size', 'lost-review', 'expire', 'profile', 'adopt', 'lost-adopt', 'stale-final'):
            with self.subTest(case=case):
                result = self.run_case('after-budget-next-' + case)
                self.assertEqual(result['first']['status'], 'completed')
                starts = [v for v in result['sent'] if v.get('method') == 'turn/start'
                          and v['params']['threadId'] == 'source-1']
                self.assertEqual(len(starts), 2 if case == 'fits' else 1)
                if case == 'fits':
                    self.assertEqual(result['later']['status'], 'completed')
                    self.assertEqual(len(result['forecasts']), 3)
                    self.assertEqual(result['forecasts'][-1]['sample']['conditions']['turnId'], 'source-turn-2')
                elif case in ('grown', 'adopt', 'lost-adopt'):
                    self.assertEqual(result['later']['status'], 'transferred')
                    self.assertFalse(result['later']['inputSentToSource'])
                    pending = result['forecasts'][1]['pending']
                    self.assertRegex(pending, r'^[0-9a-f]{64}$')
                    self.assertEqual(result['later']['record']['state']['ownerDecision']['pendingInputSha256'], pending)
                    if case == 'adopt':
                        self.assertEqual(result['adopted']['status'], 'adopted')
                        self.assertNotIn('pendingInputSha256', result['snapshot'])
                        self.assertEqual(result['snapshot']['transfers'][-1]['pendingInputSha256'], pending)
                    if case == 'lost-adopt':
                        self.assertEqual(result['error']['code'], 'TARGET_ADOPTION_DENIED')
                        self.assertEqual(result['snapshot']['status'], 'transferred')
                        self.assertIsNotNone(result['finalScope']['activeTransferId'])
                else:
                    self.assertIn(result['snapshot']['status'], ('held', 'failed'))
                    self.assertEqual(len(result['starts']), 1)
                self.assertNotIn('another input', json.dumps(result['snapshot']))

    def test_completed_turn_forecast_holds_missing_changed_and_unusable_evidence(self):
        for case in ('pause', 'unknown', 'at-risk', 'missing-tail', 'missing-input', 'understate',
                     'reroute', 'compaction', 'steer', 'expired', 'other-turn', 'stale',
                     'usage', 'correction', 'late-output', 'before-settings', 'before-cleared',
                     'before-queued', 'before-disconnected', 'before-reverted', 'changed-next',
                     'early-queue', 'early-room',
                     'expire-prepare', 'expire-current', 'expire-final', 'missing-pause', 'pause-current'):
            with self.subTest(case=case):
                result = self.run_case('after-budget-' + case)
                self.assertIn(result['snapshot']['status'], ('held', 'failed'))
                self.assertEqual(result['planCalls'], 0)
                self.assertEqual(len(result['starts']), 1)
                self.assertEqual(result['finalScope']['writerThreadId'], 'source-1')
                self.assertIsNone(result['finalScope']['activeTransferId'])
                if case in ('before-reverted', 'before-cleared', 'before-queued', 'before-disconnected',
                            'early-queue', 'early-room'):
                    # The invalidation predates the owner request, so the
                    # session must preserve the request before forecasting.
                    self.assertEqual(result['error']['code'], 'SERVER_REQUEST_FAILED')
                    self.assertEqual(result['snapshot']['pendingRequest']['id'], 101)
                    self.assertNotIn(101, [r['id'] for r in result['serverResponses']])
                    self.assertFalse(result['ownerCalls'])
                    self.assertEqual((result['afterCalls'], result['forecasts']), ([], []))
                    continue
                if case.startswith('before-') or case in ('pause', 'unknown', 'at-risk', 'missing-tail', 'missing-input',
                            'reroute', 'compaction', 'steer'):
                    self.assertEqual(result['first']['status'], 'held')
                    self.assertFalse(result['first']['sourceWritable'])
                    self.assertFalse(result['afterCalls'])

    def test_completed_turn_holds_new_material_known_only_to_the_owner(self):
        # A standing estimate alone does not mean a new original arrived.
        allowance = self.run_case('after-budget-orphan-size')
        self.assertEqual(allowance['first']['status'], 'transferred')
        self.assertNotIn('pendingInputSha256', allowance['first']['ownerDecision'])
        for phase in ('basis', 'current', 'final', 'custom'):
            with self.subTest(phase=phase):
                mode = 'after-orphan' if phase == 'custom' else 'after-budget-orphan-' + phase
                result = self.run_case(mode)
                self.assertIn(result['snapshot']['status'], ('held', 'failed'))
                self.assertEqual(result['finalScope']['writerThreadId'], 'source-1')
                self.assertIsNone(result['finalScope']['activeTransferId'])
                self.assertEqual(result['currentCalls'], {'basis': 0, 'current': 1,
                                                          'final': 2, 'custom': 1}[phase])
                self.assertEqual(len(result['starts']), 1)
                self.assertFalse(result['verifyCalls'])
                if phase != 'custom':
                    self.assertEqual(result['forecasts'].count({'decision': 'prepare-handoff'}),
                                     int(phase == 'final'))

    def test_unbound_queue_during_verification_or_adoption_does_not_authorize_more_work(self):
        for phase in ('orphan-review', 'adopt-orphan'):
            with self.subTest(phase=phase):
                result = self.run_case('after-budget-' + phase)
                self.assertIn('error', result)
                self.assertNotIn('adopted', result)
                self.assertNotIn('later', result)
                if phase == 'orphan-review':
                    self.assertEqual(result['verifyCalls'], ['prepare'])
                    self.assertEqual(len(result['starts']), 1)
                    self.assertEqual(result['finalScope']['writerThreadId'], 'source-1')
                else:
                    self.assertEqual(result['verifyCalls'][-1], 'adopt-target')
                    self.assertIsNotNone(result['finalScope']['activeTransferId'])
                    self.assertEqual(result['finalScope']['writerThreadId'], 'target-1')

    def test_owner_completed_turn_transfers_without_proposal_then_adopts_target(self):
        r = self.run_case("after-transfer")
        assert_fields(self, r, {'first.status': 'transferred', 'first.handoff.source.turnId': None})
        self.assertTrue(r["first"]["handoff"]["sourceRecoveryRetained"])
        self.assertEqual(r["first"]["record"]["state"]["ownerDecision"],
                         {"origin": "connection-owner", "decision": "handoff", "sourceThreadId": "source-1",
                          "turnId": "source-turn-1", "sourceRef": "owner:observed-result"})
        assert_fields(self, r, {
            'first.ownerDecision': r['first']['record']['state']['ownerDecision'],
            'adopted.status': 'adopted', 'afterAdoption.sourceThreadId': 'target-1',
            'afterAdoption.status': 'completed', 'planCalls': 0,
        })
        self.assertNotIn("turn/interrupt", [x.get("method") for x in r["sent"]])
        self.assertEqual(r["finalScope"]["writerThreadId"], "target-1")
        self.assertIsNone(r["finalScope"]["activeTransferId"])
        self.assertEqual([x["thread"] for x in r["afterCalls"]], ["source-1", "target-1"])
        self.assertEqual(sum(x.get("method") == "thread/unsubscribe" for x in r["sent"]), 1)

    def test_receiver_cannot_change_between_completion_and_first_history(self):
        for origin in ("after-", ""):
            for phase in (1, 2):
                for change in ("reply", "effect", "summary", "identity", "normal"):
                    with self.subTest(origin=origin, phase=phase, change=change):
                        r = self.run_case(f"{origin}receiver-before-read-{phase}-{change}")
                        calls = [row.get("method") for row in r["sent"]]
                        if change == "normal":
                            self.assertEqual(r["first"]["status"], "transferred")
                            self.assertEqual(calls.count("thread/unsubscribe"), 1)
                        else:
                            self.assertEqual(calls.count("turn/start"), phase + 1)
                            self.assertEqual(calls.count("thread/unsubscribe"), 0)
                            self.assertEqual(r["finalScope"]["writerThreadId"],
                                             "target-1" if phase == 2 else "source-1")

    def test_unmaterialized_observation_is_only_for_the_same_new_empty_receiver(self):
        for origin in ('after-', ''):
            for case in ('waiting', 'unknown', 'other', 'ambiguous', 'mixed', 'moved', 'fork', 'stale'):
                with self.subTest(origin=origin, case=case):
                    r = self.run_case(origin + 'receiver-paged-empty-' + case)
                    calls = [row['method'] for row in r['sent'] if row.get('params', {}).get('threadId') == 'target-1']
                    if case == 'waiting':
                        self.assertEqual(r['first']['status'], 'transferred')
                        self.assertEqual(calls[:calls.index('turn/start')].count('thread/turns/list'), 2)
                    else:
                        self.assertEqual(calls.count('turn/start'), int(case == 'stale'))
                        self.assertEqual(r['finalScope']['writerThreadId'], 'source-1')
                        self.assertEqual(sum(x.get('method') == 'thread/unsubscribe' for x in r['sent']), 0)

    def test_fresh_receiver_uses_stable_headers_across_a_second_boundary(self):
        r = self.run_case('after-receiver-accepted-paged-peer')
        self.assertEqual(r['first']['status'], 'transferred')
        methods = [row['method'] for row in r['sent'] if row.get('params', {}).get('threadId') == 'target-1']
        self.assertEqual(methods[:methods.index('turn/start')],
                         ['thread/read'] * 2 + ['thread/turns/list'] * 2 + ['thread/read'])

    def test_receiver_change_before_continuation_suspends_stale_work(self):
        for path in ('after-', ''):
            for stage in ('accepted', 'continue', 'release'):
                for change in ('queued', 'correction', 'silent', 'peer', 'paged-silent', 'paged-extra', 'paged-peer'):
                    with self.subTest(path=path, stage=stage, change=change):
                        r = self.run_case(path + 'receiver-' + stage + '-' + change)
                        self.assertIn(stage, r['verifyCalls'])
                        if change.startswith('paged-'):
                            self.assertTrue(any(x.get('method') == 'thread/turns/list' for x in r['sent']))
                        if change.endswith('peer'):
                            self.assertEqual(r['first']['status'], 'transferred')
                            continue
                        self.assertEqual(sum(x.get('method') == 'turn/start' for x in r['sent']), 3 if stage == 'release' else 2)
                        self.assertEqual(r['second'], 'SESSION_FAILED')
                        state = r['activeRecord']['state']
                        self.assertEqual(state['phase'], 'reconciliation-required')
                        self.assertEqual(state['writer'], 'source' if stage == 'accepted' else 'target')
                        self.assertFalse(any(x.get('method') == 'thread/unsubscribe' for x in r['sent']))

    def test_source_reconciles_the_interval_before_turn_started(self):
        # Replay one change on either side of the RPC acknowledgement.
        # Keep both choices under test, staying here and making a handoff.
        changes = ('cleared', 'updated', 'disconnected', 'connected', 'archived',
                   'deleted', 'reverted', 'attachment', 'project', 'settings', 'queued',
                   'compact', 'legacy', 'route', 'starting', 'raw', 'correction',
                   'open', 'ack', 'ackfinal', 'notice', 'changed', 'echo', 'peer')
        for when, room in (('early', 'room'), ('acknowledged', 'equal')):
            for change in changes:
                with self.subTest(when=when, change=change):
                    r = self.run_case(f'after-budget-window-{when}-{room}-{change}')
                    if change in ('echo', 'peer'):
                        self.assertNotIn('error', r)
                        self.assertEqual(r['first']['status'], 'completed' if room == 'room' else 'transferred')
                        continue
                    self.assertIn(r['snapshot']['status'], ('held', 'failed'))
                    self.assertFalse(r['afterCalls'])
                    self.assertEqual(r['planCalls'], 0)
                    self.assertEqual(r['finalScope']['writerThreadId'], 'source-1')
                    self.assertEqual(sum(row.get('method') == 'turn/start' for row in r['sent']), 1)
                    self.assertFalse(r['settleCalls'])

    def test_dispatch_covers_early_queue_and_input_views_before_the_first_source_page(self):
        for view in ('full', 'events'):
            for change in ('order', 'stable', 'other', 'raw', 'start', 'duplicate', 'identity',
                           'wrongqueue', 'earlyqueue', 'latequeue', 'otherqueue'):
                with self.subTest(view=view, change=change):
                    r = self.run_case(f'after-origin-first-paged-{view}-{change}')
                    if change in ('order', 'stable', 'other', 'otherqueue'):
                        self.assertEqual(r['first']['status'], 'transferred')
                        self.assertEqual(r['finalScope']['writerThreadId'], 'target-1')
                        continue
                    calls = [f.get('method') for f in r['sent']]
                    self.assertEqual(calls.count('thread/start'), 1)
                    self.assertEqual(calls.count('turn/start'), 1)
                    self.assertNotIn('thread/unsubscribe', calls)
                    self.assertNotIn('turn/interrupt', calls)
                    self.assertEqual(r['finalScope']['writerThreadId'], 'source-1')
                    self.assertEqual(r['settleCalls'], 0)

    def test_first_source_read_back_must_match_the_decision(self):
        for entry in ('after-', ''):
            for history in ('legacy', 'paged'):
                for view in ('full', 'events', 'sent'):
                    for change in ('clean', 'equiv', 'replace', 'pause', 'answer'):
                        if change == 'answer' and view == 'sent':
                            continue
                        mode = f'{entry}origin-first-{history}-{view}-{change}'
                        with self.subTest(mode=mode):
                            r = self.run_case(mode)
                            self.assertTrue(r['changedHistory'])
                            if change in ('clean', 'equiv'):
                                self.assertEqual(r['first']['status'], 'transferred')
                                self.assertEqual(r['finalScope']['writerThreadId'], 'target-1')
                                continue
                            calls = [f.get('method') for f in r['sent']]
                            self.assertEqual(calls.count('thread/start'), 1)
                            self.assertEqual(calls.count('turn/start'), 1)
                            self.assertNotIn('thread/unsubscribe', calls)
                            self.assertNotIn('turn/interrupt', calls)
                            assert_fields(self, r, {'second': 'SESSION_FAILED', 'settleCalls': 0,
                                'activeRecord.state.failure.code': 'OWNER_BASIS_CHANGED',
                                'activeRecord.state.sourceRecovery': 'retained',
                                'finalScope.writerThreadId': 'source-1'})

    def test_saved_source_rewrite_during_preparation_prevents_target_creation(self):
        for path in ('after-', ''):
            for change in ('replace', 'paged-replace', 'legacy-earlier', 'paged-earlier',
                           'legacy-tighten', 'paged-tighten'):
                with self.subTest(path=path, change=change):
                    r = self.run_case(path + 'origin-prepared-' + change)
                    self.assertTrue(r['changedHistory'])
                    self.assertEqual(sum(f.get('method') == 'thread/start' for f in r['sent']), 1)
                    self.assertFalse(any(f.get('method') in ('thread/unsubscribe', 'turn/interrupt')
                                         for f in r['sent']))
                    assert_fields(self, r, {'second': 'SESSION_FAILED', 'settleCalls': 0,
                        'activeRecord.state.pendingEffect': None,
                        'activeRecord.state.failure.code': 'OWNER_BASIS_CHANGED',
                        'activeRecord.state.sourceRecovery': 'retained',
                        'activeRecord.state.writer': 'source',
                        'finalScope.writerThreadId': 'source-1'})

    def test_early_source_instruction_cannot_change_under_the_same_final_message(self):
        for path in ('after-', ''):
            for history in ('legacy-earlier', 'paged-earlier', 'legacy-tighten', 'paged-tighten'):
                for phase, count in (('starting-intake', 0), ('target-accepted', 1),
                                     ('continuation-authorized', 1), ('release-authorized', 2)):
                    with self.subTest(path=path, phase=phase, history=history):
                        r = self.run_case(f'{path}origin-{phase}-{history}')
                        self.assertTrue(r['changedHistory'])
                        calls = [f.get('method') for f in r['sent']]
                        self.assertNotIn('thread/unsubscribe', calls)
                        self.assertEqual(calls.count('turn/start'), count + 1)
                        assert_fields(self, r, {'activeRecord.state.failure.code': 'OWNER_BASIS_CHANGED',
                            'activeRecord.state.sourceRecovery': 'retained', 'settleCalls': 0,
                            'finalScope.writerThreadId': 'source-1' if phase in (
                                'starting-intake', 'target-accepted') else 'target-1'})

    def test_unchanged_long_source_retains_event_anchors_during_history_checks(self):
        for history in ('legacy', 'paged'):
            with self.subTest(history=history):
                r = self.run_case(f'after-origin-steady-{history}-long')
                self.assertEqual(r['first']['status'], 'transferred')
                self.assertEqual(r['finalScope']['writerThreadId'], 'target-1')
                self.assertTrue(r['activeRecord']['state']['sourceHistoryDigest'])

    def test_saved_source_change_blocks_intake_transfer_continuation_and_release(self):
        for path in ('after-', ''):
            for phase, count in (('starting-intake', 0), ('target-accepted', 1),
                                 ('writer-transferred', 1), ('continuation-authorized', 1),
                                 ('release-authorized', 2)):
                for change in ('append', 'replace', 'paged-append', 'paged-replace'):
                    with self.subTest(path=path, phase=phase, change=change):
                        r = self.run_case(path + 'origin-' + phase + '-' + change)
                        self.assertTrue(r['changedHistory'])
                        self.assertEqual(sum(f.get('method') == 'turn/start' and
                                             f['params']['threadId'] == 'target-1' for f in r['sent']), count)
                        self.assertFalse(any(f.get('method') in ('thread/unsubscribe', 'turn/interrupt')
                                             for f in r['sent']))
                        writer = 'source' if phase in ('starting-intake', 'target-accepted') else 'target'
                        assert_fields(self, r, {'second': 'SESSION_FAILED', 'settleCalls': 0,
                            'activeRecord.state.phase': 'reconciliation-required',
                            'activeRecord.state.pendingEffect': None,
                            'activeRecord.state.failure.code': 'OWNER_BASIS_CHANGED',
                            'activeRecord.state.sourceRecovery': 'retained',
                            'activeRecord.state.writer': writer,
                            'activeRecord.lease.writerThreadId': writer + '-1',
                            'finalScope.writerThreadId': writer + '-1'})

    def test_same_receiver_input_does_not_authorize_a_changed_turn(self):
        for path, page in (('after-', 'paged-'), ('', '')):
            for change in ('same-text', 'missing-original', 'changed-files', 'native-echo'):
                with self.subTest(path=path, change=change):
                    r = self.run_case(path + 'receiver-target-accepted-' + page + change)
                    self.assertTrue(r['changedHistory'])
                    if change == 'native-echo':
                        self.assertEqual(r['first']['status'], 'transferred')
                        continue
                    self.assertEqual(sum(f.get('method') == 'turn/start' for f in r['sent']), 2)
                    self.assertNotIn('thread/unsubscribe', [f.get('method') for f in r['sent']])
                    assert_fields(self, r, {'second': 'SESSION_FAILED', 'settleCalls': 0,
                        'activeRecord.state.failure.code': 'TARGET_BASIS_CHANGED',
                        'activeRecord.state.sourceRecovery': 'retained',
                        'activeRecord.state.writer': 'source', 'finalScope.writerThreadId': 'source-1'})

    def test_reviewed_receiver_turns_survive_supplement_continuation_and_release(self):
        for path, page in (('after-', 'paged-'), ('', '')):
            for phase, change, count in (('starting-intake', 'missing-original', 1),
                                         ('writer-transferred', 'changed-files', 1),
                                         ('continuation-authorized', 'same-text', 1),
                                         ('continued', 'missing-original', 2),
                                         ('release-authorized', 'missing-original', 2),
                                         ('release-authorized', 'changed-files', 2)):
                with self.subTest(path=path, phase=phase, change=change):
                    r = self.run_case(path + 'receiver-' + phase + '-' + page + change)
                    self.assertTrue(r['changedHistory'])
                    self.assertNotIn('thread/unsubscribe', [f.get('method') for f in r['sent']])
                    self.assertEqual(sum(f.get('method') == 'turn/start' for f in r['sent']), count + 1)
                    self.assertEqual(r['activeRecord']['state']['failure']['code'], 'TARGET_BASIS_CHANGED')
                    self.assertEqual(r['finalScope']['writerThreadId'],
                                     'source-1' if phase == 'starting-intake' else 'target-1')

    def test_changed_receiver_during_release_readback_retains_the_positive_receipt(self):
        busy = self.run_case('receiver-release-busy')
        assert_fields(self, busy, {'snapshot.status': 'failed', 'second': 'SESSION_FAILED',
            'activeRecord.state.failure.code': 'TARGET_BASIS_CHANGED',
            'activeRecord.state.releaseObservation.nativeStatus': 'unsubscribed'})
        self.assertEqual(sum(f.get('method') == 'thread/unsubscribe' for f in busy['sent']), 1)
        for path, page in (('after-', 'paged-'), ('', '')):
            for phase in ('source-subscription-released', 'released-read'):
                with self.subTest(path=path, phase=phase):
                    r = self.run_case(path + 'receiver-' + phase + '-' + page + 'changed-files')
                    self.assertTrue(r['changedHistory'])
                    self.assertEqual(sum(f.get('method') == 'thread/unsubscribe' for f in r['sent']), 1)
                    assert_fields(self, r, {'snapshot.status': 'failed', 'second': 'SESSION_FAILED',
                        'activeRecord.state.phase': 'reconciliation-required',
                        'activeRecord.state.failure.code': 'TARGET_BASIS_CHANGED',
                        'activeRecord.state.releaseObservation.nativeStatus': 'unsubscribed',
                        'activeRecord.state.pendingEffect': None, 'finalScope.writerThreadId': 'target-1'})

    def test_silent_receiver_change_during_commit_blocks_the_next_effect(self):
        for path in ('after-', ''):
            for phase in ('first-intake', 'starting-intake', 'target-accepted', 'writer-transferred',
                          'continuation-authorized', 'release-authorized'):
                for change in ('silent', 'paged-silent'):
                    with self.subTest(path=path, phase=phase, change=change):
                        r = self.run_case(path + 'receiver-' + phase + '-' + change)
                        self.assertTrue(r['changedHistory'])
                        self.assertEqual(sum(f.get('method') == 'turn/start' and
                                             f['params']['threadId'] == 'source-1' for f in r['sent']), 1)
                        target = [f['params'] for f in r['sent'] if f.get('method') == 'turn/start'
                                  and f['params']['threadId'] == 'target-1']
                        self.assertEqual((len(target), sum(f.get('method') == 'thread/unsubscribe'
                                                         for f in r['sent'])),
                                         (2 if phase == 'release-authorized' else 0 if phase == 'first-intake' else 1, 0))
                        self.assertNotIn('turn/interrupt', [f.get('method') for f in r['sent']])
                        writer = 'source' if phase in ('first-intake', 'starting-intake', 'target-accepted') else 'target'
                        assert_fields(self, r, {'second': 'SESSION_FAILED', 'settleCalls': 0,
                            'activeRecord.state.phase': 'reconciliation-required',
                            'activeRecord.state.pendingEffect': None,
                            'activeRecord.state.failure.code': 'TARGET_BASIS_CHANGED',
                            'activeRecord.state.failure.writerTransferred': writer == 'target',
                            'activeRecord.state.failure.targetTurnTerminal': phase != 'first-intake',
                            'activeRecord.state.sourceRecovery': 'retained',
                            'activeRecord.state.writer': writer,
                            'activeRecord.lease.writerThreadId': writer + '-1',
                            'finalScope.writerThreadId': writer + '-1'})

    def test_owner_retains_or_holds_source_and_rejects_changed_or_unknown_basis(self):
        r = self.run_case("after-continue")
        self.assertEqual(r["first"]["status"], "completed")
        for mode in ("hold", "concurrent", "source-change", "writer-change", "unknown",
                     "stale-current", "old-turn", "begin-race", "journal-gap", "target-receipt-change", "late-change", "stage-denied"):
            with self.subTest(mode=mode):
                r = self.run_case("after-" + mode)
                held = mode in ("hold", "concurrent")
                if held:
                    self.assertEqual(r["first"]["status"], "held")
                    self.assertFalse(r["first"]["sourceWritable"])
                self.assertEqual(r["second"], "SOURCE_HELD" if held else "SESSION_FAILED")
                created = mode in ("target-receipt-change", "late-change", "stage-denied")
                self.assertEqual(len(r["starts"]), 2 if created else 1)
                if created:
                    state = r["activeRecord"]["state"]
                    assert_fields(self, state, {
                        'phase': 'reconciliation-required',
                        'ownerDecision.sourceRef': 'owner:observed-result', 'target.threadId': 'target-1',
                        'writer': 'target' if mode == 'stage-denied' else 'source',
                    })
                else:
                    self.assertIsNone(r["finalScope"]["activeTransferId"])
                self.assertFalse(any(x.get("method") == "thread/unsubscribe" for x in r["sent"]))
                self.assertEqual(r["planCalls"], 0)

    def test_source_change_during_release_retains_unsubscribe_receipt_and_target_lease(self):
        for window in ("response", "commit", "ack", "read"):
            with self.subTest(window=window):
                result = self.run_case("after-release-" + window)
                assert_fields(self, result, {
                    'second': 'SESSION_FAILED', 'finalScope.writerThreadId': 'target-1',
                    'finalScope.activeTransferId': 'direct-after',
                })
                state = result["activeRecord"]["state"]
                assert_fields(self, state, {
                    'phase': 'reconciliation-required', 'failure.code': 'OWNER_BASIS_CHANGED',
                    'releaseObservation.response': {'status': 'unsubscribed'},
                })
                self.assertIsNone(state["pendingEffect"])
                self.assertEqual(sum(x.get("method") == "thread/unsubscribe" for x in result["sent"]), 1)

    def test_owner_adoption_requires_current_source_and_cannot_be_settled_by_a_reader(self):
        peer = self.run_case("after-release-peer")
        assert_fields(self, peer, {'peerSettleResult': 'OWNER_REVIEW_REQUIRED', 'adopted.status': 'adopted'})
        self.assertIsNone(peer["finalScope"]["activeTransferId"])
        changed = self.run_case("after-adoption-source-change")
        self.assertIn("adoptionError", changed)
        self.assertNotIn("afterAdoption", changed)
        assert_fields(self, changed, {
            'finalScope.writerThreadId': 'target-1', 'finalScope.activeTransferId': 'direct-after',
            'activeRecord.state.releaseObservation.nativeStatus': 'unsubscribed',
        })

    def test_retry_notification_continues_but_failed_terminal_locks_without_replay(self):
        result = self.run_case('retry-success')
        assert_fields(self, result, {'first.status': 'completed', 'ownerCalls': 1})
        self.assertEqual([f['id'] for f in result['serverResponses']], [101])
        self.assertEqual(sum(f.get('method') == 'turn/start' for f in result['sent']), 1)
        self.assertEqual(result['snapshot']['turnCount'], 1)
        failed = self.run_case('retry-failed')
        assert_fields(self, failed, {
            'error.code': 'TURN_NOT_COMPLETED', 'snapshot.status': 'failed', 'second': 'SESSION_FAILED',
        })
        self.assertEqual(sum(f.get('method') == 'turn/start' for f in failed['sent']), 1)

    def restore_case(self, mode, *, slow_record_ms=0):
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp) / "restore.sqlite"
            completed = subprocess.run([shutil.which("node"), "-e", RESTORE_SCENARIO,
                str(MODULE), str(ROOT / "runtime" / "carrier-recorder.cjs"),
                str(database), mode, str(slow_record_ms)], capture_output=True, text=True,
                encoding="utf-8", timeout=30)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            return json.loads(completed.stdout)

    def test_real_connection_carrier_and_recorder_complete_one_fresh_transfer(self):
        result = self.run_case("handoff")
        self.assertNotIn("error", result)
        self.assertEqual(result["first"]["status"], "transferred")
        self.assertEqual(result["first"]["target"], {
            "threadId": "target-1", "ownedWriter": True,
            "automaticHandoffToolRegistered": True})
        self.assertFalse(result["first"]["sourceWritable"])
        assert_fields(self, result, {
            'second': 'SOURCE_TRANSFERRED', 'snapshot.status': 'transferred',
            'first.record.state.writerThreadId': 'target-1',
            'first.record.state.phase': 'source-subscription-released', 'planCalls': 1, 'ownerCalls': 1,
            'currentCalls': 1,
        })
        self.assertEqual(result["verifyCalls"], ["prepare", "quiesced", "target-created",
                                                 "accepted", "continue", "continued", "release"])
        source_start = result["starts"][0]
        self.assertIs(source_start["ephemeral"], False)
        self.assertEqual((source_start["model"], source_start["effort"],
                          source_start["sandbox"], source_start["approvalPolicy"]),
                         ("owner-model", "owner-effort", "workspace-write", "on-request"))
        self.assertEqual([tool["name"] for tool in source_start["dynamicTools"]],
                         ["owner_tool", "accord_request_handoff", "accord_inspect_context"])
        target_start = result["starts"][1]
        self.assertEqual([tool["name"] for tool in target_start["dynamicTools"]],
                         ["accord_request_handoff", "accord_inspect_context"])
        source_turn = next(frame for frame in result["sent"]
                           if frame.get("method") == "turn/start"
                           and frame["params"]["threadId"] == "source-1")
        assert_fields(self, source_turn, {
            'params.effort': 'turn-owner-effort', 'params.sandboxPolicy': {'type': 'workspaceWrite'},
        })
        replies = {frame["id"]: frame for frame in result["serverResponses"]}
        self.assertTrue(replies[100]["result"]["success"])
        self.assertEqual(replies[101]["result"], {"decision": "denied-by-owner"})
        self.assertTrue(replies[102]["result"]["success"])
        methods = [frame["method"] for frame in result["sent"] if "method" in frame]
        self.assertEqual(methods.count("thread/start"), 2)
        self.assertEqual(methods.count("thread/unsubscribe"), 1)
        self.assertNotIn("thread/archive", methods)
        self.assertNotIn("thread/delete", methods)

    def test_handoff_pumps_queued_and_late_source_requests_before_target_creation(self):
        for mode in ('handoff-source-queued', 'handoff-source-context', 'handoff-source-owner',
                     'handoff-source-nested'):
            with self.subTest(mode=mode):
                result = self.run_case(mode)
                self.assertNotIn('error', result)
                self.assertEqual(result['first']['status'], 'transferred')
                replies = {frame['id']: frame for frame in result['serverResponses']}
                if mode == 'handoff-source-owner':
                    self.assertEqual(replies[105]['result'], {'decision': 'denied-by-owner'})
                    self.assertEqual(result['ownerCalls'], 2)
                    self.assertEqual(result['ownerPhases'], ['ordinary', 'handoff-source'])
                elif mode == 'handoff-source-nested':
                    self.assertFalse(replies[105]['result']['success'])
                    self.assertEqual(json.loads(replies[105]['result']['contentItems'][0]['text'])['code'],
                                     'TRANSFER_IN_PROGRESS')
                    self.assertEqual(result['planCalls'], 1)
                else:
                    self.assertTrue(replies[105]['result']['success'])
                    self.assertEqual(result['ownerCalls'], 1)
                reply_index = next(i for i, frame in enumerate(result['sent']) if frame.get('id') == 105)
                starts = [i for i, frame in enumerate(result['sent']) if frame.get('method') == 'thread/start']
                self.assertEqual(len(starts), 2)
                self.assertLess(reply_index, starts[1])
                self.assertEqual(result['second'], 'SOURCE_TRANSFERRED')
                self.assertNotIn(106, replies)

    def test_queued_source_pump_allows_slow_durable_release_within_run_budget(self):
        result = self.run_case('handoff-source-queued', slow_release_ms=4300)
        self.assertNotIn('error', result.keys())
        self.assertEqual(result['first']['status'], 'transferred')
        replies = [frame['id'] for frame in result['serverResponses']]
        self.assertEqual(replies.count(105), 1)
        methods = [frame['method'] for frame in result['sent'] if 'method' in frame]
        self.assertEqual(methods.count('thread/start'), 2)
        self.assertEqual(methods.count('thread/unsubscribe'), 1)
        self.assertEqual(result['second'], 'SOURCE_TRANSFERRED')

    def test_explicit_release_deadline_still_locks_without_replaying_unsubscribe(self):
        result = self.run_case('handoff-source-queued', slow_release_ms=4300,
                               handoff_work_ms=4000)
        self.assertEqual(result['error']['code'], 'SERVER_REQUEST_FAILED')
        cause = result['error']['state']['failure']['cause']
        assert_fields(self, cause, {'code': 'RECORDER_COMMIT_UNKNOWN', 'stage': 'release'})
        self.assertTrue(cause['state']['targetTurnTerminal'])
        self.assertEqual(sum(frame.get('method') == 'thread/unsubscribe'
                             for frame in result['sent']), 1)
        self.assertEqual(result['second'], 'SESSION_FAILED')

    def test_source_pump_failure_retains_exact_request_without_target_or_replay(self):
        for mode, pending in (('handoff-source-send-loss', 102), ('handoff-source-owner-failure', 105)):
            with self.subTest(mode=mode):
                result = self.run_case(mode)
                self.assertEqual(result['snapshot']['status'], 'failed')
                self.assertEqual(result['snapshot']['pendingRequest']['id'], pending)
                self.assertEqual(len(result['starts']), 1)
                self.assertEqual(result['second'], 'SESSION_FAILED')
                self.assertNotIn(105, {frame['id'] for frame in result['serverResponses']})

    def test_declined_handoff_finishes_work_and_keeps_the_same_source_usable(self):
        result = self.run_case("decline")
        self.assertNotIn("error", result)
        self.assertEqual(result["first"]["status"], "completed")
        self.assertEqual(result["secondOrdinary"]["sourceThreadId"], "source-1")
        self.assertEqual(result["snapshot"]["status"], "ready")
        self.assertEqual(result["snapshot"]["transferCount"], 0)
        self.assertEqual(result["snapshot"]["transfers"], [])
        self.assertEqual(result["ownerCalls"], 2)  # ordinary work after the refusal
        self.assertEqual(result["verifyCalls"], [])
        self.assertEqual(result["finalScope"]["writerThreadId"], "source-1")
        self.assertIsNone(result["finalScope"]["activeTransferId"])
        replies = [frame for frame in result["serverResponses"] if frame["id"] == 102]
        self.assertEqual(len(replies), 1)
        self.assertFalse(replies[0]["result"]["success"])
        reply = json.loads(replies[0]["result"]["contentItems"][0]["text"])
        self.assertFalse(reply["accepted"])
        self.assertEqual(reply["decision"], "continue-source")
        self.assertEqual(reply["sourceRef"], "owner-current-task-observation")
        methods = [frame["method"] for frame in result["sent"] if "method" in frame]
        self.assertEqual(methods.count("thread/start"), 1)
        self.assertNotIn("turn/interrupt", methods)
        self.assertNotIn("thread/unsubscribe", methods)
        self.assertEqual(result["settleCalls"], 0)

    def test_proposal_retention_uses_the_input_prefix_at_the_request(self):
        for edge in ('reviewed', 'conflict'):
            with self.subTest(edge=edge):
                r = self.run_case('decline-input-' + edge)
                reviewed = edge == 'reviewed'
                self.assertEqual((r['planCalls'], sum(f['id'] == 102 for f in r['serverResponses'])),
                                 (int(reviewed), int(reviewed)))
                if reviewed:
                    self.assertTrue(r['first']['sourceWritable'])
                else:
                    assert_fields(self, r, {'snapshot.pendingRequest.id': 102, 'second': 'SESSION_FAILED'})

    def test_decline_does_not_consume_a_later_valid_handoff(self):
        result = self.run_case("decline-then-transfer")
        self.assertNotIn("error", result)
        assert_fields(self, result, {
            'first.status': 'transferred', 'planCalls': 2, 'snapshot.transferCount': 1,
        })
        self.assertEqual(len(result["snapshot"]["transfers"]), 1)
        assert_fields(self, result, {'second': 'SOURCE_TRANSFERRED', 'finalScope.writerThreadId': 'target-1'})
        self.assertEqual(len(result["starts"]), 2)

    def test_decline_does_not_hide_invalid_decisions_or_unknown_effects(self):
        for mode in ("decline-invalid", "decline-extra", "resolver-null", "resolver-throws",
                     "decline-scope-change", "decline-send-loss"):
            with self.subTest(mode=mode):
                result = self.run_case(mode)
                expected = "SOURCE_SCOPE_CHANGED" if mode == "decline-scope-change" else "SERVER_REQUEST_FAILED"
                assert_fields(self, result, {
                    'error.code': expected, 'second': 'SESSION_FAILED', 'snapshot.pendingRequest.id': 102,
                    'snapshot.transferCount': 0,
                })
                self.assertEqual(len(result["starts"]), 1)
                self.assertEqual(result["verifyCalls"], [])
                self.assertIsNone(result["finalScope"]["activeTransferId"])
                replies = [frame for frame in result["serverResponses"] if frame["id"] == 102]
                self.assertEqual(len(replies), 1 if mode == "decline-send-loss" else 0)

    def test_proposal_accepts_optional_app_server_result_format(self):
        for mode in ("format-null", "format-structured"):
            with self.subTest(mode=mode):
                result = self.run_case(mode)
                self.assertNotIn("error", result)
                self.assertEqual(result["first"]["status"], "transferred")
                replies = [frame for frame in result["serverResponses"] if frame["id"] == 102]
                self.assertEqual(len(replies), 1)
                self.assertTrue(replies[0]["result"]["success"])

    def test_decline_validates_proposal_identity_before_calling_the_owner(self):
        for mode in ("proposal-no-turn", "proposal-unscoped", "proposal-no-call", "proposal-bad-args",
                     "proposal-unknown-format", "proposal-extra"):
            with self.subTest(mode=mode):
                result = self.run_case(mode)
                self.assertEqual(result.get("error", {}).get("code"), "SERVER_REQUEST_FAILED")
                assert_fields(self, result, {'planCalls': 0, 'second': 'SESSION_FAILED'})
                self.assertFalse(any(frame["id"] == 102 for frame in result["serverResponses"]))
                self.assertEqual(len(result["starts"]), 1)

    def test_incomplete_preapproval_input_does_not_reach_the_owner(self):
        r = self.run_case('after-budget-steer-incomplete')
        assert_fields(self, r, {'error.code': 'SERVER_REQUEST_FAILED', 'snapshot.pendingRequest.id': 101,
                               'ownerCalls': 0, 'afterCalls': [], 'forecasts': [], 'serverResponses': []})

    def test_decline_rechecks_ownership_before_processing_following_work(self):
        result = self.run_case("decline-scope-after-send")
        assert_fields(self, result, {
            'error.code': 'SOURCE_SCOPE_CHANGED', 'error.phase': 'source-scope-after-decline',
            'ownerCalls': 1, 'second': 'SESSION_FAILED',
        })
        self.assertEqual(len([frame for frame in result["serverResponses"] if frame["id"] == 102]), 1)

    def test_changed_borrowed_binding_rejects_received_context_without_reply(self):
        for mode in ("binding-receive-id", "binding-receive-version",
                     "binding-receive-callback"):
            with self.subTest(mode=mode):
                result = self.run_case(mode)
                assert_fields(self, result, {
                    'serverResponses': [], 'error.code': 'TURN_ACTIVITY_FAILED',
                    'error.nativeRequest.id': 100, 'snapshot.pendingRequest.id': 100,
                    'snapshot.status': 'failed', 'ownerCalls': 0, 'planCalls': 0, 'second': 'SESSION_FAILED',
                })
                self.assertEqual(len(result["starts"]), 1)

    def test_binding_change_during_context_reply_retains_request_without_replay(self):
        result = self.run_case("binding-reply-id")
        assert_fields(self, result, {
            'error.nativeRequest.id': 100, 'error.code': 'SERVER_REQUEST_FAILED',
            'snapshot.pendingRequest.id': 100, 'snapshot.status': 'failed',
        })
        self.assertEqual([frame["id"] for frame in result["serverResponses"]], [100])
        assert_fields(self, result, {'ownerCalls': 0, 'planCalls': 0, 'second': 'SESSION_FAILED'})
        self.assertEqual(len(result["starts"]), 1)

    def test_handoff_binding_changes_retain_the_actual_source_or_target_request(self):
        for side, request_id, starts in (("source", 105, 1), ("target", 200, 2)):
            for point, replies in (("receive", 0), ("reply", 1)):
                with self.subTest(side=side, point=point):
                    result = self.run_case(f"binding-handoff-{side}-{point}")
                    assert_fields(self, result, {
                        'error.nativeRequest.id': request_id, 'snapshot.pendingRequest.id': request_id,
                        'snapshot.status': 'failed', 'second': 'SESSION_FAILED',
                    })
                    self.assertEqual(len(result["starts"]), starts)
                    self.assertEqual(len([r for r in result["serverResponses"]
                                          if r["id"] == request_id]), replies)
                    self.assertFalse(any(r["id"] == 201 for r in result["serverResponses"]))
                    self.assertFalse(any(r.get("method") == "thread/unsubscribe"
                                         for r in result["sent"]))

    def test_binding_change_after_owner_reply_preserves_that_request_once(self):
        result = self.run_case("binding-owner-reply")
        assert_fields(self, result, {'error.nativeRequest.id': 101, 'snapshot.pendingRequest.id': 101})
        self.assertEqual([r["id"] for r in result["serverResponses"]], [100, 101])
        assert_fields(self, result, {'second': 'SESSION_FAILED', 'planCalls': 0})
        self.assertEqual(len(result["starts"]), 1)

    def test_source_start_ack_loss_is_not_retried_and_locks_the_session(self):
        result = self.run_case("start-loss")
        assert_fields(self, result, {
            'error.code': 'SOURCE_START_UNKNOWN', 'error.phase': 'source-start-unknown',
            'error.rpcRequest.method': 'thread/start',
            'error.state.failure.cause.rpcRequest': result['error']['rpcRequest'], 'second': 'SESSION_FAILED',
        })
        self.assertEqual(sum(frame.get("method") == "thread/start" for frame in result["sent"]), 1)

    def test_unconfirmed_source_persistence_preserves_identity_without_dispatching_work(self):
        for mode in ("source-ephemeral", "source-persistence-missing"):
            with self.subTest(mode=mode):
                result = self.run_case(mode)
                self.assertTrue("error" in result, "Unconfirmed persistence must hold source dispatch")
                self.assertEqual(result["error"]["code"], "SOURCE_PERSISTENCE_UNVERIFIED")
                state = result["error"]["state"]
                self.assertEqual(state["sourceThreadId"], "source-1")
                self.assertEqual(state["lastSafeReceipt"]["thread"]["id"], "source-1")
                self.assertNotIn("scope", state)
                assert_fields(self, result, {'scopeReadCode': 'SCOPE_NOT_FOUND', 'second': 'SESSION_FAILED'})
                self.assertEqual(sum(frame.get("method") == "thread/start" for frame in result["sent"]), 1)
                self.assertFalse(any(frame.get("method") == "turn/start" for frame in result["sent"]))

    def test_new_source_keeps_scope_but_stops_for_a_change_before_first_input(self):
        for mode in ('opening-before', 'opening-after', 'opening-scope'):
            with self.subTest(mode=mode):
                result = self.run_case(mode)
                self.assertEqual([m.get('method') for m in result['sent']], ['thread/start'])
                assert_fields(self, result, {
                    'error.code': 'SOURCE_BASIS_CHANGED', 'second': 'SESSION_FAILED',
                    'snapshot.sourceThreadId': 'source-1', 'snapshot.scope.writerThreadId': 'source-1',
                    'snapshot.lastSafeReceipt.thread.id': 'source-1', 'snapshot.scope.activeTransferId': None,
                })
        peer = self.run_case('opening-peer')
        self.assertEqual(peer['first']['status'], 'transferred')

    def test_concurrent_run_is_rejected_without_poisoning_the_active_turn(self):
        result = self.run_case("concurrent")
        assert_fields(self, result, {
            'concurrent': 'RUN_IN_PROGRESS', 'first.status': 'completed',
            'secondOrdinary.status': 'completed',
        })
        self.assertTrue(result["first"]["sourceWritable"])
        self.assertEqual(result["snapshot"]["status"], "ready")
        self.assertEqual(sum(frame.get("method") == "thread/start" for frame in result["sent"]), 1)
        self.assertEqual(sum(frame.get("method") == "turn/start" for frame in result["sent"]), 2)

    def test_existing_scope_writer_blocks_source_creation(self):
        result = self.run_case("scope-conflict")
        assert_fields(self, result, {'error.code': 'WRITER_CONFLICT', 'sent': [], 'snapshot.status': 'failed'})

    def test_ordinary_session_does_not_require_unused_claim_capability(self):
        result = self.run_case("no-claim-recorder")
        assert_fields(self, result, {'first.status': 'transferred', 'second': 'SOURCE_TRANSFERRED'})

    def test_active_or_changed_scope_blocks_turn_or_writable_claim(self):
        before = self.run_case("scope-active")
        self.assertEqual(before["error"]["code"], "SOURCE_SCOPE_CHANGED")
        self.assertEqual(sum(frame.get("method") == "turn/start" for frame in before["sent"]), 0)
        after = self.run_case("scope-after-terminal")
        self.assertEqual(after["error"]["code"], "SOURCE_SCOPE_CHANGED")
        self.assertEqual(sum(frame.get("method") == "turn/start" for frame in after["sent"]), 1)
        assert_fields(self, after, {
            'snapshot.status': 'failed', 'snapshot.lastSafeReceipt.method': 'turn/completed',
            'snapshot.lastSafeReceipt.params.turn.status': 'completed',
        })

    def test_ordinary_source_rechecks_conflicting_terminals_before_next_dispatch(self):
        for variant in ('repeat-same', 'repeat-peer', 'repeat-error', 'repeat-failure', 'late'):
            with self.subTest(variant=variant):
                r = self.run_case('source-ack-' + variant)
                calls = [f.get('method') for f in r['sent']]
                if variant in ('repeat-same', 'repeat-peer'):
                    self.assertEqual((calls.count('turn/start'), r['first']['status']), (2, 'completed'))
                    continue
                self.assertEqual(calls.count('turn/start'), 1)
                self.assertEqual(r['snapshot']['status'], 'failed')
                self.assertEqual(r['snapshot']['conflictingTerminal']['params']['turn']['id'], 'source-turn-1')
                if variant == 'late':
                    self.assertEqual(r['first']['status'], 'completed')
                    self.assertEqual(r['second'], 'TURN_TERMINAL_CONFLICT')
                else:
                    self.assertEqual(r['error']['code'], 'TURN_TERMINAL_CONFLICT')
                    self.assertEqual(r['second'], 'SESSION_FAILED')

    def test_source_run_reconciles_start_and_completion_before_more_work(self):
        for variant in ('missing', 'progress', 'complete', 'failed', 'error', 'wrong-turn',
                        'wrong-thread', 'terminal-error', 'terminal-thread', 'failed-request'):
            with self.subTest(variant=variant):
                result = self.run_case('source-ack-' + variant)
                turns = sum(r.get('method') == 'turn/start' for r in result['sent'])
                if variant in ('missing', 'progress', 'complete'):
                    self.assertEqual([turns, result['first']['status']], [2, 'completed'])
                    continue
                self.assertEqual(turns, 1)
                self.assertEqual((result['ownerCalls'], result['serverResponses']), (0, []))
                self.assertEqual((result['second'], result['snapshot']['status']), ('SESSION_FAILED', 'failed'))
                self.assertEqual(result['error']['state']['lastSafeReceipt']['turn']['id'], 'source-turn-1')
                if variant.startswith('terminal-'):
                    receipt = result['error']['state']['conflictingTerminal']
                    self.assertEqual(receipt['params']['turn']['id'], 'source-turn-1')

    def test_malformed_turn_ack_is_retained_and_never_retried(self):
        result = self.run_case("malformed-turn")
        assert_fields(self, result, {
            'error.code': 'TURN_START_UNKNOWN',
            'error.state.lastSafeReceipt': {'turn': {'status': 'inProgress'}}, 'second': 'SESSION_FAILED',
        })
        self.assertEqual(sum(frame.get("method") == "turn/start" for frame in result["sent"]), 1)

    def test_reserved_dynamic_tool_conflict_is_rejected_before_native_work(self):
        result = self.run_case("conflict")
        self.assertIn("dynamic tool identity conflict", result["conflict"])
        self.assertEqual(result["sent"], [])

    @staticmethod
    def incompatible_dynamic_tools():
        tool = {"type": "function", "name": "owner_tool", "description": "owner",
                "inputSchema": {"type": "object", "properties": {}}}
        return {
            "legacy": [{key: value for key, value in tool.items() if key != "type"}],
            "wrong-type": [{**tool, "type": "unknown"}],
            "mixed": [tool, {**tool, "name": "legacy_tool", "type": None}],
            "legacy-namespace": [{**tool, "namespace": "owner"}],
            "namespace-container": [{"type": "namespace", "name": "owner",
                                     "description": "owner", "tools": [tool]}],
            "reserved-namespace": [{**tool, "name": "accord_inspect_context",
                                    "namespace": "owner"}],
        }

    def test_source_dynamic_tool_format_is_rejected_before_creation_or_scope_binding(self):
        for name, tools in self.incompatible_dynamic_tools().items():
            with self.subTest(name=name):
                run = subprocess.run([shutil.which("node"), "-e", SOURCE_TOOL_FORMAT_SCENARIO,
                    str(MODULE), json.dumps(tools)], capture_output=True, text=True,
                    encoding="utf-8", timeout=5)
                self.assertEqual(run.returncode, 0, run.stderr)
                result = json.loads(run.stdout)
                assert_fields(self, result, {'requests': [], 'scopeWrites': 0, 'error.name': 'TypeError'})
                self.assertIn("threadStart.dynamicTools", result["error"]["message"])
                self.assertTrue(result["inputUnchanged"])

    def test_target_dynamic_tool_format_is_rejected_before_transfer_effects(self):
        for name, tools in self.incompatible_dynamic_tools().items():
            with self.subTest(name=name):
                result = self.run_case("target-format", target_tools=tools)
                self.assertEqual(len(result["starts"]), 1)
                assert_fields(self, result, {'beginCalls': 0, 'planCalls': 1})
                self.assertNotIn("first", result)
                assert_fields(self, result, {'snapshot.status': 'failed', 'snapshot.pendingRequest.id': 102})
                self.assertFalse(any(frame["id"] == 102 for frame in result["serverResponses"]))
                self.assertFalse(any(frame.get("method") in ("thread/resume", "thread/fork",
                    "thread/unsubscribe") for frame in result["sent"]))

    def test_canonical_dynamic_tools_are_forwarded_without_mutation(self):
        tool = {"type": "function", "name": "owner_tool", "description": "owner",
                "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}},
                "deferLoading": True, "namespace": None}
        run = subprocess.run([shutil.which("node"), "-e", SOURCE_TOOL_FORMAT_SCENARIO,
            str(MODULE), json.dumps([tool])], capture_output=True, text=True,
            encoding="utf-8", timeout=5)
        self.assertEqual(run.returncode, 0, run.stderr)
        source = json.loads(run.stdout)
        self.assertIsNone(source["error"])
        self.assertTrue(source["inputUnchanged"])
        self.assertEqual(source["requests"][0]["params"]["dynamicTools"][0], tool)
        target = self.run_case("target-format", target_tools=[tool])
        self.assertNotIn("error", target)
        self.assertEqual(target["starts"][1]["dynamicTools"][0], tool)

    def test_same_controller_adopts_target_then_completes_a_second_real_transfer(self):
        result = self.run_case("adopt-chain")
        self.assertEqual(result["first"]["target"]["threadId"], "target-1")
        self.assertTrue(result["first"]["target"]["automaticHandoffToolRegistered"])
        assert_fields(self, result, {
            'adopted.status': 'adopted', 'adopted.sourceThreadId': 'target-1',
            'secondTransfer.target.threadId': 'target-2',
        })
        self.assertTrue(result["secondTransfer"]["target"]["automaticHandoffToolRegistered"])
        assert_fields(self, result, {'second': 'SOURCE_TRANSFERRED', 'planCalls': 2, 'currentCalls': 2})
        self.assertEqual(len(result["starts"]), 3)
        self.assertEqual([item["settled"] for item in result["snapshot"]["transfers"]],
                         [True, False])
        self.assertEqual(result["snapshot"]["sourceThreadId"], "target-1")
        self.assertEqual(result["snapshot"]["targetThreadId"], "target-2")
        replies = {frame["id"]: frame for frame in result["serverResponses"]}
        self.assertTrue(replies[200]["result"]["success"])
        nested = json.loads(replies[201]["result"]["contentItems"][0]["text"])
        self.assertFalse(replies[201]["result"]["success"])
        self.assertEqual(nested["code"], "TRANSFER_IN_PROGRESS")
        self.assertTrue(replies[300]["result"]["success"])
        self.assertEqual([tool["name"] for tool in result["starts"][2]["dynamicTools"]],
                         ["accord_request_handoff", "accord_inspect_context"])

    def test_adoption_preconditions_leave_the_transferred_target_read_only(self):
        cases = {
            "adopt-old-lease": "TARGET_RECORD_STALE",
            "adopt-stale-ref": "TARGET_ADOPTION_DENIED",
            "adopt-busy": "TARGET_NOT_ADOPTABLE",
            "adopt-missing-tools": "TARGET_CONTINUITY_TOOLS_UNAVAILABLE",
        }
        for mode, code in cases.items():
            with self.subTest(mode=mode):
                result = self.run_case(mode)
                assert_fields(self, result, {
                    'first.status': 'transferred', 'adoptionError.code': code,
                    'snapshot.status': 'transferred', 'settleCalls': 0, 'snapshot.sourceThreadId': 'source-1',
                    'snapshot.targetThreadId': 'target-1',
                })

    def test_adoption_guard_runs_after_slow_completed_handoff(self):
        # A slow real SQLite transition must not turn this guard check into a
        # handoff-timeout test. Dedicated deadline tests retain their short clocks.
        result = self.run_case("adopt-old-lease", slow_record_ms=4200)
        assert_fields(self, result, {
            'first.status': 'transferred', 'adoptionError.code': 'TARGET_RECORD_STALE',
            'snapshot.status': 'transferred', 'settleCalls': 0,
        })

    def test_unknown_or_malformed_settle_locks_without_replay(self):
        for mode in ("adopt-settle-loss", "adopt-bad-settle"):
            with self.subTest(mode=mode):
                result = self.run_case(mode)
                assert_fields(self, result, {
                    'adoptionError.code': 'TARGET_SETTLE_UNKNOWN', 'snapshot.status': 'failed',
                    'retry': 'SESSION_FAILED', 'settleCalls': 1,
                })
                adoption = result["adoptionError"]["state"]["adoption"]
                self.assertIn("targetRead", adoption)
                self.assertTrue(adoption["verdict"]["adoptionAuthorized"])
                if mode == "adopt-bad-settle":
                    self.assertIn("settleReceipt", adoption)
                else:
                    self.assertNotIn("settleReceipt", adoption)

    def test_deadline_before_settle_invocation_remains_retryable(self):
        result = self.run_case("adopt-deadline-before-settle")
        assert_fields(self, result, {
            'adoptionError.code': 'TARGET_ADOPTION_FAILED', 'settleCallsAfterDeadline': 0,
            'statusAfterDeadline': 'transferred', 'adopted.status': 'adopted', 'settleCalls': 1,
            'snapshot.status': 'ready',
        })

    def test_repository_entries_share_the_packaged_library_instances(self):
        code = """
const path = require('node:path');
for (const name of ['codex-connection', 'codex-session']) {
  const source = require(path.join(process.argv[1], 'runtime', name + '.cjs'));
  const packaged = require(path.join(process.argv[1], 'plugins/yiyuan-accord-codex/runtime', name + '.cjs'));
  if (source !== packaged) throw new Error(name + ': duplicate module instance');
}
"""
        run = subprocess.run([shutil.which("node"), "-e", code, str(ROOT)],
                             capture_output=True, text=True, encoding="utf-8", timeout=5)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_packaged_libraries_run_without_repository_entries(self):
        # Exercise the existing request/deadline scenario against a standalone
        # copy, so a repository facade cannot hide an outward package dependency.
        from tests.product.test_codex_connection import NODE_SCENARIO as connection_scenario
        with tempfile.TemporaryDirectory() as temp:
            runtime = Path(temp) / "runtime"
            shutil.copytree(ROOT / "plugins/yiyuan-accord-codex/runtime", runtime)
            for mode in ("success", "close-pending"):
                run = subprocess.run([shutil.which("node"), "-e", connection_scenario,
                    str(runtime / "codex-connection.cjs"), "", mode], capture_output=True,
                    text=True, encoding="utf-8", cwd=temp, timeout=5)
                self.assertEqual(run.returncode, 0, run.stderr)
                result = json.loads(run.stdout)
                if mode == "success":
                    self.assertEqual(result["term"]["params"]["turn"]["status"], "completed")
                else:
                    self.assertTrue(result["rpc"])
                    self.assertTrue(result["terminal"])
            run = subprocess.run([shutil.which("node"), "-e",
                "const m=require(process.argv[1]); if(typeof m.restoreCodexSourceSession!=='function') process.exit(1)",
                str(runtime / "codex-session.cjs")], capture_output=True, text=True,
                encoding="utf-8", cwd=temp, timeout=5)
            self.assertEqual(run.returncode, 0, run.stderr)

    def test_restore_guards_preparation_and_preserves_the_post_claim_writer(self):
        for origin in ("", "source-"):
            for mode in ("guard-", "forecast-"):
                for event in ("open-queue", "open-pause", "open-peer",
                                  "lookup-queue", "read-pause", "reply-queue", "prepare-clear",
                              "claim-pause", "confirm-queue", "claim-peer"):
                    with self.subTest(origin=origin, mode=mode, event=event):
                        result = self.restore_case(origin + mode + event)
                        allowed = event.endswith("-peer")
                        claimed = allowed or event.startswith(("claim-", "confirm-"))
                        self.assertIn(event, result["effects"])
                        assert_fields(self, result, {
                            "claimCalls": int(claimed), "resumeCalls": int(allowed),
                            "restoredTurnStarts": int(allowed),
                        })
                        if allowed:
                            self.assertEqual(result["turn"]["status"], "completed")
                            continue
                        self.assertNotIn("restored", result)
                        self.assertEqual(result["locked"], "SESSION_FAILED")
                        if claimed:
                            self.assertNotEqual(result["basis"]["token"], result["currentScope"]["token"])
                            self.assertEqual(result["failedSession"]["scope"], result["currentScope"])
                        else:
                            self.assertEqual(result["basis"], result["currentScope"])

    def test_restore_with_followup_retains_the_original_intake_and_continuation(self):
        for page in ('', 'paged-'):
            for change in ('same-text', 'missing-original', 'native-echo'):
                with self.subTest(page=page, change=change):
                    r = self.restore_case('guard-history-' + page + change)
                    if change == 'native-echo':
                        self.assertEqual(r['turn']['status'], 'completed')
                        continue
                    assert_fields(self, r, {'restoredTurnStarts': 0, 'locked': 'SESSION_FAILED'})
                    self.assertNotIn('restored', r)

    def test_restored_writer_rechecks_approval_and_history_until_the_first_dispatch(self):
        for origin in ("", "source-"):
            for case in ("guard-early", "guard-verifying", "guard-scope-pause", "guard-scope-queue",
                         "guard-scope-silent", "guard-ready-pause", "guard-ready-queue", "guard-ready-clear", "guard-ready-silent",
                         "guard-paged-silent", "guard-missing", "forecast-silent"):
                with self.subTest(origin=origin, case=case):
                    result = self.restore_case(origin + case)
                    self.assertEqual(result["restoredTurnStarts"], 0)
                    assert_fields(self, result, {
                        "claimCalls": 1, "resumeCalls": 1, "failedSession.status": "failed",
                        "locked": "SESSION_FAILED",
                    })
                    self.assertEqual(result["failedSession"]["scope"], result["currentScope"])
                    if "ready" in case or "paged" in case or case == "forecast-silent":
                        self.assertRegex(result["failedSession"]["pendingInputSha256"], "^[0-9a-f]{64}$")
                    else:
                        self.assertNotIn("restored", result)

    def test_restored_writer_allows_peer_activity_and_budget_only_reports_without_forecasting(self):
        for origin in ("", "source-"):
            for case in ("scope-peer", "ready-peer", "paged-peer", "ready-usage", "followup"):
                with self.subTest(origin=origin, case=case):
                    result = self.restore_case(origin + "guard-" + case)
                    assert_fields(self, result, {
                        "claimCalls": 1, "resumeCalls": 1, "restoredTurnStarts": 1,
                        "turn.status": "completed", "effects": ["claim"],
                    })

    def test_restore_missing_receiver_guard_does_not_consume_the_writer_token(self):
        for origin in ("", "source-"):
            with self.subTest(origin=origin):
                result = self.restore_case(origin + "missing-guard")
                assert_fields(self, result, {
                    "error.code": "RESTORE_GUARD_REQUIRED", "locked": "SESSION_FAILED",
                    "claimCalls": 0, "resumeCalls": 0, "restoredTurnStarts": 0,
                })
                self.assertEqual(result["basis"], result["currentScope"])

    def test_restore_forecast_checks_the_first_offer_before_native_dispatch(self):
        for origin in ("", "source-"):
            for case in ("room", "no-event", "no-history", "model", "mismatch", "turn",
                         "large", "less", "paused", "drift", "duplicate", "queued", "peer", "early"):
                with self.subTest(origin=origin, case=case):
                    result = self.restore_case(origin + "forecast-" + case)
                    self.assertEqual(result["resumeCalls"], 1)
                    self.assertEqual(result["restoredTurnStarts"], int(case in ("room", "peer")))
                    if case in ("room", "peer"):
                        self.assertEqual(result["turn"]["status"], "completed")
                        self.assertEqual(result["effects"][-2:], ["pending", "current"])
                    elif case == "drift":
                        self.assertRegex(result["failedSession"]["pendingInputSha256"], "^[0-9a-f]{64}$")
                    elif case == "queued":
                        self.assertNotIn("restored", result)
                        self.assertEqual(result["locked"], "SESSION_FAILED")
                        self.assertEqual(result["failedSession"]["phase"], "restore-resumed-check")
                    else:
                        self.assertEqual(result["turn"]["status"], "held")
                        self.assertIs(result["turn"]["inputSentToSource"], False)
                        self.assertRegex(result["turn"]["pendingInputSha256"], "^[0-9a-f]{64}$")
                        self.assertEqual("pending" in result["effects"], case in ("large", "paused", "less"))

    def test_settled_transfer_restores_on_a_fresh_controller_and_fences_the_old_token(self):
        result = self.restore_case("success")
        self.assertEqual(result["effects"], ["claim", "resume"])
        self.assertEqual((result["claimCalls"], result["resumeCalls"]), (1, 1))
        assert_fields(self, result, {'restored.status': 'ready', 'restored.sourceThreadId': 'target-1'})
        self.assertNotEqual(result["basis"]["token"], result["currentScope"]["token"])
        assert_fields(self, result, {
            'turn.status': 'completed', 'restoredTurnStarts': 1, 'oldWriter': 'SOURCE_SCOPE_CHANGED',
            'oldWriterExtraTurns': 0,
        })
        self.assertEqual(result["resumeParamsSeen"], {"threadId": "target-1", "excludeTurns": True, "cwd": "C:/restored",
            "sandbox": "read-only", "approvalPolicy": "never", "model": "restored-model",
            "modelProvider": "fixture", "config": {"model_reasoning_effort": "high"}})
        self.assertEqual(result["restoreReadParams"], [{"threadId": "target-1"}] * 2
                         + [{"threadId": "target-1"}, {"threadId": "target-1", "includeTurns": True}] * 3)

    def test_active_transfer_is_rejected_before_claim_or_resume(self):
        result = self.restore_case("active")
        self.assertEqual(result["error"]["code"], "RESTORE_PRECONDITION_FAILED")
        self.assertEqual(result["failedSession"]["status"], "failed")
        self.assertEqual((result["claimCalls"], result["resumeCalls"]), (0, 0))

    def test_ordinary_source_restores_without_fabricating_a_transfer_or_new_thread(self):
        result = self.restore_case("source-success")
        self.assertNotIn("error", result)
        assert_fields(self, result, {
            'original.status': 'completed', 'restored.sourceThreadId': 'source-1', 'restored.transfers': [],
        })
        self.assertIsNone(result["adopted"])
        assert_fields(self, result, {
            'resumeCalls': 1, 'claimCalls': 1, 'restoredTurnStarts': 1, 'effects': ['claim', 'resume'],
            'restoreReadParams': [{'threadId': 'source-1'}] * 2
                + [{'threadId': 'source-1'}, {'threadId': 'source-1', 'includeTurns': True}] * 3,
        })
        self.assertEqual(sum(x["method"] == "thread/start" for x in result["oldCalls"]), 1)
        assert_fields(self, result, {'oldWriterExtraTurns': 0, 'oldWriter': 'SOURCE_SCOPE_CHANGED'})

    def test_source_restore_requires_identity_origin_and_native_quiescence_before_claim(self):
        for mode in ("wrong-id", "same-connection", "ambiguous-origin", "origin-unverified", "origin-ref-missing",
                    "pause-unverified", "native-active", "ephemeral", "active", "orphan-prepare"):
            with self.subTest(mode=mode):
                result = self.restore_case("source-" + mode)
                self.assertIn("error", result)
                assert_fields(self, result, {'claimCalls': 0, 'resumeCalls': 0, 'restoredTurnStarts': 0})

    def test_source_restore_uncertain_effects_consume_the_old_basis_without_replay(self):
        for mode, code, resumes in (("claim-loss", "RESTORE_CLAIM_UNKNOWN", 0),
                                    ("resume-loss", "RESTORE_RESUME_UNKNOWN", 1)):
            with self.subTest(mode=mode):
                result = self.restore_case("source-" + mode)
                assert_fields(self, result, {
                    'error.code': code, 'retry': 'RESTORE_PRECONDITION_FAILED', 'claimCalls': 1,
                    'resumeCalls': resumes, 'restoredTurnStarts': 0,
                })
                self.assertNotEqual(result["basis"]["token"], result["currentScope"]["token"])

    def test_source_restore_post_verification_holds_tools_and_concurrent_scope_changes(self):
        for mode, code in (("tools-denied", "RESTORE_POSTCHECK_DENIED"),
                           ("orphan-resumed", "RESTORE_POSTCHECK_DENIED"),
                           ("scope-changed", "RESTORE_SCOPE_CHANGED")):
            with self.subTest(mode=mode):
                result = self.restore_case("source-" + mode)
                assert_fields(self, result, {
                    'error.code': code, 'failedSession.status': 'failed', 'resumeCalls': 1,
                    'restoredTurnStarts': 0, 'locked': 'SESSION_FAILED',
                })

    def test_unknown_resume_claims_first_then_old_basis_cannot_replay(self):
        result = self.restore_case("resume-loss")
        assert_fields(self, result, {
            'error.code': 'RESTORE_RESUME_UNKNOWN', 'locked': 'SESSION_FAILED',
            'effects': ['claim', 'resume'], 'retry': 'RESTORE_PRECONDITION_FAILED', 'resumeCalls': 1,
        })

    def test_unknown_claim_rotates_fence_and_same_basis_cannot_replay_or_resume(self):
        result = self.restore_case("claim-loss")
        assert_fields(self, result, {
            'error.code': 'RESTORE_CLAIM_UNKNOWN', 'locked': 'SESSION_FAILED', 'effects': ['claim'],
            'retry': 'RESTORE_PRECONDITION_FAILED', 'resumeCalls': 0,
        })

    def test_claim_loss_guard_runs_after_slow_completed_handoff(self):
        result = self.restore_case("claim-loss", slow_record_ms=4200)
        assert_fields(self, result, {
            'original.status': 'transferred', 'error.code': 'RESTORE_CLAIM_UNKNOWN', 'claimCalls': 1,
        })
        self.assertNotEqual(result["basis"]["token"], result["currentScope"]["token"])
        assert_fields(self, result, {'retry': 'RESTORE_PRECONDITION_FAILED', 'resumeCalls': 0})

    def test_native_tool_evidence_denial_after_resume_keeps_restored_executor_failed(self):
        result = self.restore_case("tools-denied")
        assert_fields(self, result, {
            'error.code': 'RESTORE_POSTCHECK_DENIED', 'failedSession.status': 'failed',
            'locked': 'SESSION_FAILED', 'effects': ['claim', 'resume'],
        })

    def test_scope_change_during_post_verification_prevents_ready_state(self):
        result = self.restore_case("scope-changed")
        assert_fields(self, result, {
            'error.code': 'RESTORE_SCOPE_CHANGED', 'failedSession.status': 'failed',
            'locked': 'SESSION_FAILED', 'effects': ['claim', 'resume', 'verifier-claim'],
        })
        self.assertNotEqual(result["error"]["state"]["scope"]["token"],
                            result["error"]["state"]["finalScope"]["token"])

    def test_invalid_or_expired_restore_executor_cannot_fallback_to_source_creation(self):
        for mode in ("invalid-restore", "expired-restore"):
            with self.subTest(mode=mode):
                result = self.restore_case(mode)
                assert_fields(self, result, {
                    'error.code': 'TypeError', 'failedSession.status': 'restore-required',
                    'locked': 'RESTORE_REQUIRED',
                })
                self.assertEqual((result["claimCalls"], result["resumeCalls"]), (0, 0))
                self.assertEqual(result["restoreReadParams"], [])


    def test_reentrant_owner_callback_failure_locks_outer_run(self):
        result = self.run_case('owner-reentrant')
        assert_fields(self, result, {
            'error.state.status': 'failed', 'error.code': 'SERVER_REQUEST_FAILED',
            'snapshot.failure.cause.code': 'RUN_IN_PROGRESS',
            'snapshot.pendingRequest.method': 'approval/request', 'second': 'SESSION_FAILED',
        })
        self.assertEqual(sum(frame.get('method') == 'turn/start' for frame in result['sent']), 1)

    def test_same_class_restore_verifier_error_cannot_authorize_a_turn(self):
        for mode in ('verifier-session-error', 'source-verifier-session-error'):
            with self.subTest(mode=mode):
                result = self.restore_case(mode)
                assert_fields(self, result, {
                    'failedSession.status': 'failed', 'locked': 'SESSION_FAILED',
                    'failedSession.failure.cause.code': 'CALLBACK_FAILURE', 'claimCalls': 1, 'resumeCalls': 1,
                    'restoredTurnStarts': 0,
                })
                self.assertEqual(result['failedSession']['lastSafeReceipt']['thread']['id'],
                                 'source-1' if mode.startswith('source-') else 'target-1')

    def test_same_class_settle_error_does_not_allow_settle_replay(self):
        result = self.run_case('adopt-session-error')
        assert_fields(self, result, {
            'snapshot.status': 'failed', 'snapshot.failure.cause.code': 'CALLBACK_FAILURE',
            'retry': 'SESSION_FAILED', 'settleCalls': 1, 'snapshot.adoption.transferId': 'transfer-1',
        })
        self.assertNotIn('settleReceipt', result['snapshot']['adoption'])
        self.assertIsNone(result['finalScope']['activeTransferId'])


if __name__ == "__main__":
    unittest.main()
