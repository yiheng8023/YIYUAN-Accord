'use strict';
// Test caller, not a shipped controller. Native mode delegates to the existing
// Python App Server controller; mock mode exercises failure paths without a model.
const readline = require('node:readline');
const {performance} = require('node:perf_hooks');
const {handoff, prepareHandoff, runHandoffProposal, reconcileContinuation,
  finalizeReconciledHandoff, HANDOFF_PROPOSAL_TOOL} = require('../../runtime/carrier-handoff.cjs');
const rl = readline.createInterface({input: process.stdin});
const pending = new Map();
let sequence = 0, started = false;
const clone = value => JSON.parse(JSON.stringify(value));
// Reconstruct the mock host's view from dispatched parameters independently
// of any subsequent change to the recorder.
function targetHistory(calls, mode) {
  const turns = calls.filter(c => c.method === 'turn/start').map(({params}, i) => ({
    id:'turn-'+(i+1), status:'completed', itemsView:'full',
    items:[{type:'userMessage',content:clone(params.input)}],
  }));
  if (mode === 'missing-intake') turns[0].items = [];
  if (mode === 'first-altered') turns[0].items[0].content[0].text += ' changed';
  if (mode === 'duplicate-intake') turns[0].items.push(clone(turns[0].items[0]));
  if (mode === 'correction-summary') turns.at(-2).itemsView = 'summary';
  if (mode === 'correction-altered') turns.at(-2).items[0].content[0].text = 'Superseded wording';
  if (mode === 'hidden-content') turns.at(-2).items[0].content[0].text_elements = [{text:'extra'}];
  if (mode === 'continuation-altered') turns.at(-1).items[0].content[0].text += ' changed';
  if (mode === 'continuation-hidden') turns.at(-1).items[0].content[0].text_elements = [{text:'extra'}];
  if (mode === 'empty-intake-elements') turns[0].items[0].content[0].text_elements = [];
  return turns;
}
function remote(kind, args) {
  const id = ++sequence;
  process.stdout.write(JSON.stringify({kind, id, args}) + '\n');
  return new Promise((resolve, reject) => pending.set(id, {resolve, reject}));
}

async function runOwnedConnection(config) {
  // The test owns and launches the process. The shipped connection only receives
  // its streams; Python provides the existing fixture/recorder/verifier, not RPC.
  const fs = require('node:fs');
  const releaseRecoveryMode=config.mode==='native-release-recovery';
  const releaseCase=releaseRecoveryMode||config.releaseAckLoss===true;
  const startedAt=performance.now();
  if(releaseCase){
    if(!Number.isSafeInteger(config.remainingMs)||config.remainingMs<=0||config.remainingMs>2147483647)
      throw Error('Python remaining total budget is required');
    if(config.websocketEndpoint||config.recoverReceipt||config.finalizeReceipt)
      throw Error('release fixture requires its own stdio case, without legacy recovery');
  }
  const prior=releaseRecoveryMode?clone(config.prior):null;
  const priorLoss=prior?.sourceDone?.releaseLoss;
  if(releaseRecoveryMode && (!priorLoss?.fault||!priorLoss.record||!priorLoss.plan||
      !prior.resourceReceipt||typeof prior.sourceRoot!=='string'||!prior.sourceRoot||
      typeof prior.sourceHash!=='string'||!prior.sourceHash||
      config.binding?.connectionId===priorLoss.record.state?.connection?.connectionId||
      JSON.stringify(config.argv)!==JSON.stringify(prior.sourceDone.nativeArgv)))
    throw Error('exact source loss, distinct connection, source references and outer receipt required');
  const ownedPlan=releaseRecoveryMode?priorLoss.plan:config.plan;
  if(config.releaseAckLoss){
    const totalDeadline=Date.now()+config.remainingMs;
    if(!Number.isSafeInteger(ownedPlan?.deadlineMs)||!Number.isSafeInteger(ownedPlan?.recoveryDeadlineMs)||
        ownedPlan.deadlineMs>totalDeadline||ownedPlan.recoveryDeadlineMs>totalDeadline)
      throw Error('source plan deadlines must fit the Python remaining total budget');
  }
  const {spawn} = require('node:child_process');
  const {Writable} = require('node:stream');
  const {createOwnedAppServerConnection,createOwnedAppServerWebSocketConnection,CONTEXT_OBSERVATION_TOOL} = require('../../runtime/codex-connection.cjs');
  const log = config.nativeLogRoot;
  const stderr = fs.openSync(log + '/stderr.txt', 'wx');
  const stdout = fs.openSync(log + '/stdout.jsonl', 'wx');
  const requests = fs.openSync(log + '/requests.jsonl', 'wx');
  let native=null,socket=null,connection=null,ended=null,socketCloseCode=null;
  let rawBytes=0;
  const capture = chunk => {
    rawBytes+=chunk.length;
    if (rawBytes>8*1024*1024) throw new Error('native fixture output exceeded bound');
    fs.writeSync(stdout,chunk);
  };
  let result=null,error=null,context=null,exitCode=null,closeState=null,recorderCloseError=null;
  let lastRpcRequest=null,fault=null,recovery=null,reconciliation=null,finalization=null,durableRecorder=null,plan=null;
  let releaseLoss=null,releaseRecovery=null,sourceSnapshot=null,transportCloseError=null;
  let nativeStreamsClosed=null,nativeCloseCode=null;
  const deadline=releaseCase?startedAt+config.remainingMs:performance.now()+45000;
  const contextReplies=[];
  const captureMessage=event=>capture(Buffer.from(String(event.data)+'\n','utf8'));
  try {
    if(config.websocketEndpoint){
      const token=process.env.ACCORD_TEST_CONTROL_TOKEN;
      if(!token)throw new Error('fixture WebSocket token missing');
      socket=new WebSocket(config.websocketEndpoint,{headers:{Authorization:'Bearer '+token}});
      await new Promise((resolve,reject)=>{
        const timer=setTimeout(()=>finish(new Error('native WebSocket open timed out')),10000);
        const ready=()=>finish(),failed=()=>finish(new Error('native WebSocket open rejected'));
        function finish(error){clearTimeout(timer);socket.removeEventListener('open',ready);socket.removeEventListener('error',failed);error?reject(error):resolve();}
        socket.addEventListener('open',ready);socket.addEventListener('error',failed);
      });
      socket.addEventListener('message',captureMessage);
      const send=socket.send.bind(socket);
      socket.send=data=>{fs.writeSync(requests,String(data).trimEnd()+'\n');return send(data)};
      connection=createOwnedAppServerWebSocketConnection({socket,...config.binding});
    }else{
      native=spawn(config.argv[0],config.argv.slice(1),{cwd:ownedPlan.target.cwd,
        stdio:['pipe','pipe',stderr],windowsHide:true});
      native.stdout.on('data',capture);
      const outgoing=new Writable({write(chunk,encoding,done){
        fs.writeSync(requests,chunk);
        if(releaseRecoveryMode){
          const {method,params}=JSON.parse(chunk.toString('utf8'));
          const {source,target}=priorLoss.record.state;
          if(!['initialize','initialized'].includes(method)&&
              (!['thread/read','thread/turns/list'].includes(method)||
               ![source.threadId,target.threadId].includes(params?.threadId)))
            return done(Error('release successor only permits source/target history reads'));
        }
        if(config.recoverReceipt||releaseCase){const frame=JSON.parse(chunk.toString('utf8'));if(frame.method && Object.hasOwn(frame,'id'))lastRpcRequest=frame;}
        native.stdin.write(chunk,encoding,done);
      }});
      connection=createOwnedAppServerConnection({stdin:outgoing,stdout:native.stdout,...config.binding});
      ended=new Promise((resolve,reject)=>{
        native.once('exit',code=>{exitCode=code;if(!releaseCase)resolve(code)});
        if(releaseCase){
          nativeStreamsClosed=false;
          native.once('close',code=>{nativeStreamsClosed=true;nativeCloseCode=code;resolve(code)});
        }
        native.once('error',reject);
      });
    }
    const t=connection.transport;
    await t.request('initialize',{clientInfo:{name:'accord_connection_fixture',version:'1'},
      capabilities:{experimentalApi:true}},deadline);
    await t.notify('initialized',{},deadline);
    if(releaseRecoveryMode){
      plan=clone(ownedPlan);
      const {openCarrierRecorder}=require('../../runtime/carrier-recorder.cjs');
      durableRecorder=openCarrierRecorder({path:config.recorderPath,create:false,busyTimeoutMs:Math.min(5000,config.remainingMs)});
      const basis=durableRecorder.read(plan.transferId,plan.scopeRef);
      sourceSnapshot={record:clone(basis),scope:clone(durableRecorder.readScope(plan.scopeRef))};
      releaseRecovery={prior,sourceSnapshot,finalSnapshot:null,sourceRead:null,targetRead:null,finalized:null};
      const {isDeepStrictEqual}=require('node:util');
      if(!isDeepStrictEqual(basis,priorLoss.record)||!isDeepStrictEqual(basis.state.plan,plan))
        throw Error('durable source snapshot differs from prior done');
      const remaining=Math.floor(deadline-performance.now());
      if(remaining<=0)throw Error('native release recovery deadline expired');
      // Keep the reader and live journal on the same native connection.
      // The inspector rebuilds both histories and the final target recheck
      // from the raw, scope-restricted requests above.
      releaseRecovery.finalized=await finalizeReconciledHandoff({transferId:plan.transferId,
        scopeRef:plan.scopeRef,authorityRef:plan.authorityRef,stateRef:plan.stateRef,
        deadlineMs:Date.now()+remaining,expectedRevision:basis.revision,expectedLease:basis.lease,
        receiptDigest:null,releaseKind:'prior-controller-closed'},
        {transport:t,recorder:durableRecorder,
          verify:(stage,facts,limit)=>{
            for(const key of ['sourceRead','targetRead']){
              if(facts[key]?.thread?.ephemeral!==false)throw Error('release recovery requires observed persistent threads');
              releaseRecovery[key]=clone(facts[key]);
            }
            return remote('verify',[stage,facts,Math.max(0,limit-performance.now()),prior]);
          }});
      releaseRecovery.finalSnapshot={record:clone(durableRecorder.read(plan.transferId,plan.scopeRef)),
        scope:clone(durableRecorder.readScope(plan.scopeRef))};
      result=releaseRecovery.finalized;
    }else{
    const source=await t.request('thread/start',{model:'fixture-no-model',modelProvider:'accord_fixture',
      cwd:config.plan.target.cwd,sandbox:'read-only',approvalPolicy:'never',
      ...(config.releaseAckLoss?{ephemeral:false}:{}),
      dynamicTools:[HANDOFF_PROPOSAL_TOOL,...(config.contextRead?[CONTEXT_OBSERVATION_TOOL]:[])]},deadline);
    if(config.releaseAckLoss&&source.thread?.ephemeral!==false)
      throw Error('release source requires observed ephemeral:false');
    const turn=await t.request('turn/start',{threadId:source.thread.id,
      input:[{type:'text',text:'Submit one handoff proposal for the bound fixed task, then finish without other actions.'}]},deadline);
    plan={...config.plan,source:{threadId:source.thread.id,turnId:turn.turn.id}};
    await remote('sourceReady',[source,turn]);
    if(config.finalizeReceipt||config.releaseAckLoss){
      const {openCarrierRecorder}=require('../../runtime/carrier-recorder.cjs');
      durableRecorder=openCarrierRecorder({path:config.recorderPath,create:true,busyTimeoutMs:5000});
      const bound=durableRecorder.bindScope(plan.scopeRef,source.thread.id);
      if(bound?.scope?.writerThreadId!==source.thread.id||bound.scope.activeTransferId!==null){
        throw new Error('durable source scope binding differs');
      }
    }
    let proposal;
    for (;;) {
      const received=await connection.receiveRequest(value=>value.method==='item/tool/call' &&
        value.params?.threadId===source.thread.id && value.params?.turnId===turn.turn.id &&
        [HANDOFF_PROPOSAL_TOOL.name,CONTEXT_OBSERVATION_TOOL.name].includes(value.params?.tool),deadline);
      if(received.params.tool===HANDOFF_PROPOSAL_TOOL.name){proposal=received;break;}
      if(!config.contextRead || contextReplies.length>=2) throw new Error('unexpected fixture context request');
      contextReplies.push(await connection.replyContext(received,deadline));
    }
    context=connection.context(source.thread.id,turn.turn.id,30000);
    await remote('sourceContext',[context]);
    const channel=connection.proposalChannel(proposal,async()=>({scopeRef:plan.scopeRef,
      authorityRef:plan.authorityRef,stateRef:plan.stateRef,writerThreadId:source.thread.id}));
    let targetTurns=0;
    const transport=config.releaseAckLoss?{...t,async request(method,params,limit){
      const value=await t.request(method,params,Math.min(limit,deadline));
      if((method==='thread/start'||method==='thread/read')&&value?.thread?.ephemeral!==false)
        throw Error('release source/target requires observed persistent threads');
      if(method==='thread/unsubscribe'&&params?.threadId===source.thread.id&&value?.status==='unsubscribed'){
        if(fault)throw Error('release acknowledgement loss already injected');
        if(lastRpcRequest?.method!==method||JSON.stringify(lastRpcRequest.params)!==JSON.stringify(params))
          throw Error('release fault request binding differs');
        const requestRef={...config.binding,requestId:lastRpcRequest.id,method};
        fault={request:clone(lastRpcRequest),response:clone(value),requestRef};
        const lost=Error('controlled normal release acknowledgement loss');
        lost.rpcRequest=Object.freeze(requestRef);throw lost;
      }
      return value;
    },waitTerminal:(threadId,turnId,limit)=>t.waitTerminal(threadId,turnId,Math.min(limit,deadline))}:config.recoverReceipt?{...t,async request(method,params,limit){
      const value=await t.request(method,params,limit);
      if(method==='turn/start' && ++targetTurns===2){
        if(lastRpcRequest?.method!==method || JSON.stringify(lastRpcRequest.params)!==JSON.stringify(params))throw Error('fault request binding differs');
        const requestRef={...config.binding,requestId:lastRpcRequest.id,method};
        fault={request:clone(lastRpcRequest),response:clone(value),requestRef};
        // Only this adapter callback loses the acknowledgement. The original
        // native response remains in the caller's raw journal for reconciliation.
        const lost=Error('controlled continuation acknowledgement loss');
        lost.rpcRequest=Object.freeze(requestRef);throw lost;
      }
      return value;
    }}:t;
    const handoffRecorder=durableRecorder||{
      begin:(...args)=>remote('begin',args),compareAndSet:(...args)=>remote('compareAndSet',args)};
    result=await runHandoffProposal(plan,{transport,
      recorder:handoffRecorder,
      verify:(stage,facts,limit)=>remote('verify',[stage,facts,Math.max(0,limit-performance.now())])},proposal,channel);
    }
  } catch (e) {
    error={name:e.name,message:e.message,code:e.code,state:e.state,details:e.details};
    if(config.releaseAckLoss&&fault){
      releaseLoss={fault:clone(fault),record:clone(durableRecorder.read(plan.transferId,plan.scopeRef)),plan:clone(plan)};
      sourceSnapshot={record:releaseLoss.record,scope:clone(durableRecorder.readScope(plan.scopeRef))};
    }
    if(releaseRecoveryMode&&durableRecorder&&plan&&releaseRecovery){
      releaseRecovery.finalSnapshot={record:clone(durableRecorder.read(plan.transferId,plan.scopeRef)),
        scope:clone(durableRecorder.readScope(plan.scopeRef))};
    }
    if(config.recoverReceipt && fault){
      try{
        const t=connection.transport,threadId=fault.request.params.threadId,turnId=fault.response.turn.id;
        const terminal=await t.waitTerminal(threadId,turnId,deadline);
        const targetRead=await t.request('thread/read',{threadId,includeTurns:true},deadline);
        recovery={requestRef:fault.requestRef,originalRequest:fault.request,originalResponse:fault.response,
          terminal,targetRead,scope:'surviving caller readback; no replay, lease change or source unsubscribe'};
        const remaining=Math.floor(deadline-performance.now());
        if(remaining<=0)throw Error('native recovery observation deadline expired');
        const input={...Object.fromEntries(['transferId','scopeRef','authorityRef','stateRef'].map(k=>[k,config.plan[k]])),
          deadlineMs:Date.now()+remaining,
          receipt:{requestRef:fault.requestRef,request:fault.request,
            response:{id:fault.request.id,result:fault.response}}};
        const dependencies={transport:t,recorder:durableRecorder||{read:(...args)=>remote('readRecord',args.slice(0,2)),
          compareAndSet:(...args)=>remote('compareAndSet',args.slice(0,4))},
          verify:(stage,facts,limit)=>remote('verify',[stage,facts,Math.max(0,limit-performance.now())])};
        reconciliation={first:await reconcileContinuation(input,dependencies)};
        reconciliation.repeated=await reconcileContinuation(input,dependencies);
        if(config.finalizeReceipt){
          const basis=durableRecorder.read(plan.transferId,plan.scopeRef);
          const finalized=await finalizeReconciledHandoff({transferId:plan.transferId,
            scopeRef:plan.scopeRef,authorityRef:plan.authorityRef,stateRef:plan.stateRef,
            deadlineMs:Date.now()+Math.floor(deadline-performance.now()),
            expectedRevision:basis.revision,expectedLease:basis.lease,
            receiptDigest:basis.state.reconciliation.receiptDigest,releaseKind:'native-unsubscribe'},
            {transport:t,recorder:durableRecorder,
              verify:(stage,facts,limit)=>remote('verify',[stage,facts,Math.max(0,limit-performance.now())])});
          const settled=durableRecorder.settle(finalized.settle.transferId,
            finalized.settle.revision,finalized.settle.lease);
          finalization={finalized,settled,
            record:durableRecorder.read(plan.transferId,plan.scopeRef),
            scope:durableRecorder.readScope(plan.scopeRef)};
        }
      }catch(e){recovery={...(recovery||{}),error:e.message,errorCode:e.code};}
    }
  } finally {
    closeState=connection?.close();
    if(config.releaseAckLoss&&durableRecorder&&plan&&!sourceSnapshot){
      try{sourceSnapshot={record:clone(durableRecorder.read(plan.transferId,plan.scopeRef)),
        scope:clone(durableRecorder.readScope(plan.scopeRef))};}
      catch(e){sourceSnapshot={error:{name:e.name,message:e.message,code:e.code}};}
    }
    try{durableRecorder?.close();}catch(e){recorderCloseError={name:e.name,message:e.message};}
    let timer;
    try {
      if(socket){
        socket.removeEventListener('message',captureMessage);
        if(socket.readyState!==WebSocket.CLOSED){
          ended=new Promise(resolve=>socket.addEventListener('close',event=>{socketCloseCode=event.code;resolve()},{once:true}));
          socket.close(1000);
        }else ended=Promise.resolve();
      }else native?.stdin.end();
      if(ended)await Promise.race([ended,new Promise((_,reject)=>{timer=setTimeout(()=>reject(new Error('owned transport exit timed out')),
        releaseCase?Math.max(0,Math.min(10000,Math.floor(deadline-performance.now()))):10000)})]);
    } catch(e){
      if(!releaseCase)throw e;
      transportCloseError={name:e.name,message:e.message};
    } finally {clearTimeout(timer);native?.stdout.off('data',capture);fs.closeSync(stderr);fs.closeSync(stdout);fs.closeSync(requests);}
  }
  process.stdout.write(JSON.stringify({kind:'done',result,error,recovery,reconciliation,finalization,context,contextReplies,exitCode,socketCloseCode,recorderCloseError,
    ...(releaseCase?{plan,releaseLoss,releaseRecovery,sourceSnapshot,nativeArgv:config.argv,transportCloseError,
      nativePid:native?.pid??null,nativeStreamsClosed,nativeCloseCode}:{}),
    transportKind:socket?'websocket':'stdio',closeState,rawBytes})+'\n');
  rl.close();process.stdin.destroy();
}

async function runFinalizationSqlite(config) {
  const crypto=require('node:crypto');
  const {openCarrierRecorder}=require('../../runtime/carrier-recorder.cjs');
  const {restoreCodexSourceSession}=require('../../runtime/codex-session.cjs');
  const {CONTEXT_OBSERVATION_TOOL}=require('../../runtime/codex-connection.cjs');
  const canonical=value=>Array.isArray(value)?`[${value.map(canonical).join(',')}]`:
    value&&typeof value==='object'?`{${Object.keys(value).sort().map(k=>`${JSON.stringify(k)}:${canonical(value[k])}`).join(',')}}`:JSON.stringify(value);
  const digest=value=>crypto.createHash('sha256').update(canonical(value)).digest('hex');
  const recorder=openCarrierRecorder({path:config.database,create:true});
  const calls=[];let resumed=false;
  const plan={transferId:'sqlite-transfer',scopeRef:'sqlite-scope',authorityRef:'sqlite-authority',stateRef:'sqlite-state',
    source:{threadId:'source-1',turnId:'source-turn'},target:{cwd:'/fixture',model:'fixture-model',dynamicTools:[HANDOFF_PROPOSAL_TOOL,CONTEXT_OBSERVATION_TOOL]},
    handoffText:'fixed',continuation:{input:'fixed continuation',sandboxPolicy:{type:'readOnly'}},
    deadlineMs:Date.now()+5000,recoveryDeadlineMs:Date.now()+6000};
  const started=recorder.bindScope(plan.scopeRef,plan.source.threadId);
  const initial={phase:'reconciliation-required',transferId:plan.transferId,planDigest:digest(plan),scopeRef:plan.scopeRef,
    authorityRef:plan.authorityRef,stateRef:plan.stateRef,connection:{connectionId:'old-connection',hostVersion:'fixture-host'},plan,
    writer:'source',writerThreadId:plan.source.threadId,sourceRecovery:'retained',source:plan.source,target:null,
    intakeTurn:null,continuationTurn:null,expectedLease:null,observedLease:null,pendingEffect:null};
  const begun=recorder.begin(plan.transferId,initial.planDigest,initial);
  const reconciled={...initial,phase:'continuation-reconciled',writer:'target',writerThreadId:'target-1',
    target:{threadId:'target-1'},intakeTurn:{threadId:'target-1',turnId:'intake-turn'},
    intakeTurns:[{threadId:'target-1',turnId:'intake-turn',input:'fixed',inputDigest:digest('fixed')}],
    intakeTerminals:[{threadId:'target-1',turnId:'intake-turn',status:'completed'}],
    expectedLease:begun.lease,observedLease:begun.lease,pendingEffect:null,
    verification:{accepted:['fixture:accepted'],continue:'fixture:continue'},
    reconciliation:{kind:'first-continuation',receiptDigest:'a'.repeat(64),requestRef:{connectionId:'old-connection',hostVersion:'fixture-host',requestId:'turn-request',method:'turn/start'},
      originalPendingEffect:{method:'turn/start'},originalFailure:{code:'NATIVE_EFFECT_UNKNOWN'},
      turn:{threadId:'target-1',turnId:'continuation-turn',status:'completed'},targetReadDigest:'b'.repeat(64),
      verificationSourceRef:'fixture:reconciled',connection:{connectionId:'recovery-connection',hostVersion:'fixture-host'}}};
  const committed=recorder.compareAndSet(plan.transferId,begun.revision,reconciled,begun.lease);
  const connection={transport:{connectionId:'recovery-connection',hostVersion:'fixture-host',async request(method,params){
    calls.push({method,params:clone(params)});
    if(method==='thread/read'){
      const target=params.threadId==='target-1';
      return {thread:{id:params.threadId,ephemeral:false,status:{type:resumed?'idle':'notLoaded'},
        ...(target&&params.includeTurns?{turns:[['intake-turn','fixed'],['continuation-turn','fixed continuation']]
          .map(([id,text])=>({id,status:'completed',items:[{type:'userMessage',content:[{type:'text',text}]}]}))}:{})}};
    }
    if(method==='thread/resume'){resumed=true;return {thread:{id:params.threadId,ephemeral:false,status:{type:'idle'}}};}
    throw Error('unexpected sqlite native method:'+method);},async waitTerminal(){throw Error('unused')}},
    receiverGuard(){return ()=>{}},
    async receiveTurnActivity(){throw Error('unused')},async respondRequest(){throw Error('unused')},
    async replyContext(){throw Error('unused')},proposalChannel(){throw Error('unused')}};
  const verify=async(stage,facts)=>{
    if(stage==='reconciled-release')return {decision:'allow',scopeRef:plan.scopeRef,authorityRef:plan.authorityRef,stateRef:plan.stateRef,
      sourceRef:'sqlite:release',pauseStateVerified:true,sourceRecoveryReady:true,singleWriter:true,effectsVerified:true,
      receiptVerified:true,reconciliationAuthorized:true,releaseAuthorized:true,priorControllerClosed:true,
      priorControllerQuiesced:true,sourceConnectionReleased:true,subscriptionReleaseVerified:true,
      subscriptionReleaseEvidenceRef:'sqlite:old-controller-close'};
    if(stage==='restore-prepare')return {decision:'allow',scopeRef:plan.scopeRef,authorityRef:plan.authorityRef,stateRef:plan.stateRef,
      sourceRef:'sqlite:restore-prepare',pauseStateVerified:true,priorControllerQuiesced:true,pendingEffectsReconciled:true,
      restorationAuthorized:true,singleWriter:true,resumeInitializationSafe:true};
    if(stage==='restore-resumed')return {decision:'allow',scopeRef:plan.scopeRef,authorityRef:plan.authorityRef,stateRef:plan.stateRef,
      sourceRef:'sqlite:restore-resumed',nativeToolEvidenceRef:'sqlite:persisted-tools',continuityToolsRestored:true,
      targetSettingsMatch:facts.resumeParams.cwd==='/fixture',historyRetained:true,singleWriter:true,effectsVerified:true};
    throw Error('unexpected sqlite verifier:'+stage);
  };
  try{
    const finalized=await finalizeReconciledHandoff({transferId:plan.transferId,scopeRef:plan.scopeRef,
      authorityRef:plan.authorityRef,stateRef:plan.stateRef,deadlineMs:Date.now()+4000,
      expectedRevision:committed.revision,expectedLease:committed.lease,
      receiptDigest:'a'.repeat(64),releaseKind:'prior-controller-closed'},
      {transport:connection.transport,recorder,verify});
    const settled=recorder.settle(finalized.settle.transferId,finalized.settle.revision,finalized.settle.lease);
    const session=await restoreCodexSourceSession({connection,recorder,scopeRef:plan.scopeRef,verify,
      planResolver(){throw Error('unused')},current(){throw Error('unused')},ownerRequest(){throw Error('unused')}},
      {transferId:plan.transferId,expectedScope:settled.scope,deadlineMs:Date.now()+4000,
        resume:{cwd:'/fixture',sandbox:'read-only',approvalPolicy:'never'}});
    const record=recorder.read(plan.transferId,plan.scopeRef),scope=recorder.readScope(plan.scopeRef);
    process.stdout.write(JSON.stringify({kind:'done',started,finalized,settled,
      restored:session.snapshot(),record,scope,calls})+'\n');
  }finally{recorder.close();}
  rl.close();process.stdin.destroy();
}
async function run(config) {
  const calls = [], snapshots = [], verdicts = [];
  let eventListener = null;
  let revision = -1, state = null, target = null, turn = 0, sourceActive = config.scenario === 'active-source';
  let lease = null, scopeBusy = false, sourceReads = 0;
  const scenario = config.scenario || 'success';
  // Inject only the two late-ack fixture clocks. Advance at the exact callback,
  // so host scheduling cannot expire an earlier, unrelated operation instead.
  let fixtureNow = performance.now(), requestDeadline = null;
  if (config.mode !== 'native' && ['late-cas-active', 'late-verifier'].includes(scenario)) {
    Object.defineProperty(performance, 'now', {value: () => fixtureNow, configurable: true});
  }
  const proposalCase = scenario.startsWith('proposal-');
  const plan = config.plan || {transferId: 'transfer-1', scopeRef: 'fixture-scope', authorityRef: 'authority-1', stateRef: 'state-1',
    source: {threadId: 'source-1', ...(sourceActive || proposalCase ? {turnId: 'source-turn'} : {})},
    target: {cwd: '/bound-workspace', model: 'fixture-model'},
    handoffText: 'Retain the authorized task and protected original; current pause is absent.',
    continuation: {input: 'Perform the next authorized bounded step.', sandboxPolicy: {type: 'readOnly'}},
    deadlineMs: Date.now() + 5000, recoveryDeadlineMs: Date.now() + 6000};
  if (Object.hasOwn(config, 'targetEffort')) plan.target.effort = config.targetEffort;
  if (Object.hasOwn(config, 'targetTools')) plan.target.dynamicTools = config.targetTools;
  const reply = (stage) => ({decision: 'allow', scopeRef: plan.scopeRef, authorityRef: plan.authorityRef, stateRef: plan.stateRef,
    sourceRef: 'mock-evidence:' + stage, sourceRecoveryReady: true, quiesced: true, noOtherWriters: true,
    targetInitializationSafe: true, initializationEffectsVerified:true, intakeEffectsVerified:true,
    targetSettingsMatch: true, accepted: true, sourceIdle: true, singleWriter: true, effectsVerified: true});
  const transport = {connectionId: config.binding?.connectionId || 'test-connection', hostVersion: config.binding?.hostVersion || 'fixture-host',
    async request(method, params, deadline) {
      requestDeadline = deadline;
      calls.push({method, params: clone(params)});
      if (config.mode === 'native') return remote('request', [method, params, Math.max(0, deadline - performance.now())]);
      if (scenario === 'ambiguous-start' && method === 'thread/start') throw new Error('start response lost');
      if (method === 'thread/read') {
        const source = params.threadId === 'source-1';
        if (source) sourceReads++;
        const omitPersistence = source && (scenario === 'unknown-persistence' ||
          scenario === 'persistence-not-reobserved' && sourceReads === 4);
        return {thread: {id: scenario === 'wrong-source' ? 'foreign' : params.threadId,
          ...(!omitPersistence ? {ephemeral: source && (scenario === 'ephemeral-source' ||
            scenario === 'source-persistence-changed' && sourceReads > 1)} : {}),
          status: {type: source && sourceActive ? 'active' : 'idle'}}};
      }
      if (method === 'turn/interrupt') {sourceActive = false; return {};}
      if (method === 'thread/start') {
        target = scenario === 'same-target' ? 'source-1' : 'target-1';
        if (scenario === 'connection-drift') transport.connectionId = 'replaced-connection';
        return {thread: {id: target, status: {type: 'idle'}}, cwd: params.cwd, model: params.model,
          approvalPolicy: 'never', sandbox: {type: 'readOnly'}};
      }
      if (method === 'turn/start') {
        if (scenario === 'unsupported-effort') throw new Error('native effort unsupported');
        turn++;
        if (turn === 2 && config.beforeContinuationDelayMs) {
          Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, config.beforeContinuationDelayMs);
        }
        if (scenario === 'lost-continuation-ack' && turn === (config.extraReview ? 3 : 2)) {
          const error = new Error('continuation response lost');
          if (Object.hasOwn(config,'rpcFailureRef')) error.rpcRequest=clone(config.rpcFailureRef);
          if (config.inheritedRpcRef) {
            for (const [name,value] of Object.entries({connectionId:transport.connectionId,
              hostVersion:transport.hostVersion,method:'turn/start'})) {
              Object.defineProperty(Object.prototype,name,{value,configurable:true});
            }
            error.rpcRequest={requestId:'native-request-17',one:1,two:2,three:3};
          }
          throw error;
        }
        return {turn: {id: 'turn-' + (scenario === 'reused-turn' || scenario === 'reuse-first-intake' && turn===3 ? 1 : turn), status: 'inProgress'}};
      }
      if (method === 'thread/unsubscribe') {
        if (scenario === 'release-unknown-status') return {status: 'notSubscribed', nativeRequestId: 'unsub-1'};
        if (scenario === 'release-unknown-weird') return {status: 'dispatched-no-recognized-receipt'};
        if (scenario === 'release-unsubscribe-throw') {
          const failure = new Error('controlled unsubscribe acknowledgement loss');
          failure.rpcRequest = {connectionId: transport.connectionId,
            hostVersion: transport.hostVersion, requestId: 'unsubscribe-original-1', method};
          throw failure;
        }
        return scenario === 'invalid-unsubscribe' ? {} : {status:'unsubscribed'};
      }
      throw new Error('unexpected native method:' + method);
    },
    async waitTerminal(threadId, turnId, deadline) {
      calls.push({method: 'waitTerminal', params: {threadId, turnId}});
      if (config.mode === 'native') return remote('waitTerminal', [threadId, turnId, Math.max(0, deadline - performance.now())]);
      if (scenario === 'wait-timeout' && threadId === 'target-1') throw new Error('terminal unavailable');
      const status = scenario === 'unknown-terminal' ? 'queued' : threadId === 'source-1' ? 'interrupted' : scenario === 'continuation-failed' && turn === 2 ? 'failed' : 'completed';
      return {method: 'turn/completed', params: {threadId: scenario === 'wrong-terminal' ? 'foreign' : threadId,
        turn: {id: turnId, status, items: []}}};
    }};
  const recorder = {
    async begin(id, digest, initial) {
      if (config.mode === 'native') return remote('begin', [id, digest, initial]);
      if (scenario === 'duplicate') return {created: false, revision: 5};
      if (scenario === 'bad-begin') return {created:true, revision:'unknown'};
      if (scenario === 'begin-null') return null;
      if (scopeBusy || lease && lease.writerThreadId!==initial.source.threadId) return {created:false,revision};
      scopeBusy=true;
      lease={scopeRef:initial.scopeRef,transferId:id,token:'test-scope-lease',writerThreadId:initial.source.threadId};
      revision = 0; state = clone(initial); snapshots.push(state); return {created: true, revision, lease:clone(lease)};
    },
    async compareAndSet(id, expected, next, expectedLease) {
      if (config.mode === 'native') return remote('compareAndSet', [id, expected, next, expectedLease]);
      if (expected !== revision) throw new Error('CAS conflict');
      if (JSON.stringify(expectedLease)!==JSON.stringify(lease)) throw new Error('scope lease conflict');
      state = clone(next); snapshots.push(state); revision++;
      lease={...lease,writerThreadId:next.writerThreadId};
      if (state.phase==='source-subscription-released') scopeBusy=false;
      if (scenario === 'ambiguous-commit' && state.writer === 'target') throw new Error('commit acknowledgement lost');
      if (scenario === 'late-cas-active' && state.phase === 'continuation-started') {
        fixtureNow = requestDeadline + 1;
      }
      if (scenario === 'malformed-cas-active' && state.phase === 'continuation-started') {
        const broken={...lease};broken.self=broken;return {revision,lease:broken};
      }
      return {revision,lease:clone(lease)};
    }};
  const verify = async (stage, facts, deadline) => {
    verdicts.push(stage);
    if (config.mode === 'native') return remote('verify', [stage, facts, Math.max(0, deadline - performance.now())]);
    const verdict = reply(stage);
    if (scenario === 'proposal-event-new-turn-during-intake' && stage === 'accepted') {
      eventListener({connectionId:transport.connectionId,hostVersion:transport.hostVersion,
        method:'turn/started',params:{threadId:plan.source.threadId,turn:{id:'new-source-turn'}}});
    }
    if (scenario === 'reject-intake' && stage === 'accepted' || scenario === 'changed-authority' && stage === 'continue') verdict.decision = 'hold';
    if (scenario === 'wrong-authority') verdict.authorityRef = 'stale';
    if (scenario === 'invalid-settings' && stage === 'target-created') verdict.targetSettingsMatch = false;
    if (scenario === 'missing-effects' && stage === 'continued') delete verdict.effectsVerified;
    if ((['extra-context','bad-extra-context','reuse-first-intake'].includes(scenario) || config.extraReview)
        && stage === 'accepted' && verdicts.filter(s=>s==='accepted').length===1) {
      verdict.decision='request-context';
      verdict.additionalInput='Additional already-authorized context: keep the original unchanged.';
      if (scenario==='bad-extra-context') verdict.authorityRef='unrelated-authority';
      delete verdict.accepted;
    } else if (stage === 'accepted' && facts.intakeTurns.length > 1 && config.extraReview !== 'missing') {
      const latest = facts.intakeTurns.at(-1);
      verdict.revisedContinuation = {intakeTurnId: latest.turnId, intakeDigest: latest.inputDigest,
        input: 'Inspect the earlier submission only. Leave the original unchanged.'};
      if (config.extraReview === 'stale') verdict.revisedContinuation.intakeTurnId = facts.intakeTurns[0].turnId;
      if (config.extraReview === 'wrong-input') verdict.revisedContinuation.intakeDigest = facts.intakeTurns[0].inputDigest;
      if (config.extraReview === 'policy') verdict.revisedContinuation.sandboxPolicy = {type:'workspaceWrite'};
      if (config.extraReview === 'blank') verdict.revisedContinuation.input = ' ';
    }
    if (scenario === 'clock-jump' && stage === 'prepare') { const old=Date.now; Date.now=()=>old()+1000000; }
    if (scenario === 'late-verifier' && stage === 'prepare') fixtureNow = deadline + 1;
    if (scenario === 'stalled-verifier' && stage === 'prepare') await new Promise(() => {});
    if (scenario === 'unsafe-startup' && stage === 'prepare') delete verdict.targetInitializationSafe;
    if (scenario === 'unknown-intake-effect' && stage === 'accepted') delete verdict.intakeEffectsVerified;
    if (scenario === 'mutate-plan' && stage === 'prepare') {plan.target.cwd = '/foreign'; plan.handoffText = 'changed';}
    return verdict;
  };
  let result = null, error = null, concurrent = null, proposal = null, responseGuard = null;
  try {
    if (config.nativeProposal || proposalCase) {
      const nativeRequest = config.nativeProposal || {
        connectionId: transport.connectionId, hostVersion: transport.hostVersion,
        id: 42, method: 'item/tool/call', params: {threadId: 'source-1', turnId: 'source-turn',
          callId: 'source-proposal-call', tool: HANDOFF_PROPOSAL_TOOL.name, namespace: null,
          arguments: {reason: 'Preserve the bound responsibility in a fresh carrier.'}},
      };
      if (scenario === 'proposal-foreign-request') nativeRequest.params.threadId = 'foreign';
      if (scenario === 'proposal-foreign-namespace') nativeRequest.params.namespace = 'unrelated-component';
      if (scenario === 'proposal-injected-authority') nativeRequest.params.arguments.scopeRef = 'foreign';
      if (scenario.startsWith('proposal-event-') || config.nativeEventProposal) {
        proposal = {respondCount:0, currentCount:0, releaseCount:0};
        const envelope = event => ({connectionId:transport.connectionId,hostVersion:transport.hostVersion,...event});
        const newTurn = () => envelope({method:'turn/started',params:{threadId:plan.source.threadId,turn:{id:'new-source-turn'}}});
        const channel = {
          subscribe(listener, anchor) {
            proposal.subscriptionAnchor=clone(anchor);
            eventListener=listener;
            if (scenario === 'proposal-event-new-turn-before-response') listener(newTurn());
            return () => {
              proposal.releaseCount++; eventListener=null;
              if (scenario === 'proposal-event-release-error') throw new Error('listener removal uncertain');
            };
          },
          async respond(response, deadline, checkCurrent) {
            responseGuard = checkCurrent;
            proposal.respondCount++;
            proposal.callsBeforeDispatch=clone(calls);
            if (config.mode === 'native') {
              const observed = await remote('proposalEvents', [response]);
              for (const event of observed) eventListener(envelope(event));
              return;
            }
            const tool = envelope({method:'item/completed',params:{threadId:plan.source.threadId,turnId:plan.source.turnId,
              item:{type:'dynamicToolCall',id:nativeRequest.params.callId,tool:HANDOFF_PROPOSAL_TOOL.name,
                namespace:null,status:'completed',success:true,contentItems:response.result.contentItems}}});
            Object.assign(tool.params.item, config.proposalItemMetadata || {});
            Object.assign(tool.params, config.proposalCompletionMetadata);
            const terminal = envelope({method:'turn/completed',params:{threadId:plan.source.threadId,
              turn:{id:plan.source.turnId,status:'completed'}}});
            const foreign=clone(tool); foreign.params.threadId='foreign';
            eventListener(foreign);
            if (scenario === 'proposal-event-source-failed') terminal.params.turn.status='failed';
            if (scenario === 'proposal-event-tool-failed') tool.params.item.success=false;
            if (scenario === 'proposal-event-wrong-response') tool.params.item.contentItems=[];
            if (scenario === 'proposal-event-connection-drift') tool.connectionId='other-connection';
            if (scenario === 'proposal-event-early-terminal') eventListener(terminal);
            eventListener(tool);
            eventListener(tool); // duplicate replay is harmless, never another dispatch
            if (scenario === 'proposal-event-conflicting-replay') {
              const conflict=clone(tool); conflict.params.item.success=false; eventListener(conflict);
            }
            if (scenario === 'proposal-event-missing-terminal') {
              // Simulate the work deadline at the exact wait, not host timing.
              const end = performance.now()+7000;
              Object.defineProperty(performance,'now',{value:()=>end,configurable:true});
              return;
            }
            eventListener(terminal);
            if (scenario === 'proposal-event-new-turn-after-response') eventListener(newTurn());
            if (scenario === 'proposal-event-response-unknown') throw new Error('response write acknowledgement lost');
          },
          async current() {
            proposal.currentCount++;
            if (scenario === 'proposal-event-new-turn-during-current') eventListener(newTurn());
            return {scopeRef:plan.scopeRef,authorityRef:plan.authorityRef,
              stateRef:scenario==='proposal-event-changed-state'?'changed-state':plan.stateRef,
              writerThreadId:plan.source.threadId};
          },
        };
        result=await runHandoffProposal(plan,{transport,recorder,verify},nativeRequest,channel);
      } else {
      const prepared = await prepareHandoff(plan, {transport, recorder, verify}, nativeRequest);
      proposal = {response: prepared.response, callsBeforeDispatch: clone(calls), snapshotsBeforeDispatch: clone(snapshots)};
      const readiness = config.mode === 'native' ? await remote('proposalEvidence', [prepared.response]) : {
        toolCompleted: {method: 'item/completed', params: {threadId: 'source-1', turnId: 'source-turn',
          item: {type: 'dynamicToolCall', id: 'source-proposal-call', tool: HANDOFF_PROPOSAL_TOOL.name,
            namespace: null, status: 'completed', success: true, contentItems: prepared.response.result.contentItems}}},
        sourceTerminal: {method: 'turn/completed', params: {threadId: 'source-1', turn: {id: 'source-turn', status: 'completed'}}},
        current: {scopeRef: plan.scopeRef, authorityRef: plan.authorityRef, stateRef: plan.stateRef,
          writerThreadId: plan.source.threadId},
      };
      Object.assign(readiness.toolCompleted.params.item, config.proposalItemMetadata || {});
      Object.assign(readiness.toolCompleted.params, config.proposalCompletionMetadata);
      if (scenario === 'proposal-wrong-tool') readiness.toolCompleted.params.item.id = 'unrelated-call';
      if (scenario === 'proposal-wrong-turn') readiness.sourceTerminal.params.turn.id = 'unrelated-turn';
      if (scenario === 'proposal-failed-tool') readiness.toolCompleted.params.item.success = false;
      if (scenario === 'proposal-wrong-response') readiness.toolCompleted.params.item.contentItems = [{type:'inputText',text:'another response'}];
      if (scenario === 'proposal-failed-source') readiness.sourceTerminal.params.turn.status = 'failed';
      if (scenario === 'proposal-changed-state') readiness.current.stateRef = 'new-state';
      if (scenario === 'proposal-connection-drift') transport.connectionId = 'reconnected';
      if (scenario === 'proposal-expired') {
        const expiredNow = performance.now() + 7000;
        Object.defineProperty(performance, 'now', {value: () => expiredNow, configurable: true});
      }
      result = await prepared.dispatch(readiness);
      if (scenario === 'proposal-double-dispatch') {
        const before = calls.length;
        try { await prepared.dispatch(readiness); } catch (e) { proposal.duplicateError = e.code; }
        proposal.callsAfterDuplicate = calls.length - before;
      }
      }
    } else if (scenario==='same-scope-concurrent') {
      concurrent=await Promise.allSettled([handoff(plan,{transport,recorder,verify}),
        handoff({...plan,transferId:'transfer-2'},{transport,recorder,verify})]);
      result=concurrent.find(r=>r.status==='fulfilled')?.value || null;
      concurrent=concurrent.map(r=>({status:r.status,code:r.reason?.code}));
    } else result = await handoff(plan, {transport, recorder, verify});
  }
    catch (e) {error = {name:e.name, message:e.message, code:e.code, reconciliationRequired:e.reconciliationRequired, state:e.state, details:e.details};}
  if (scenario === 'proposal-event-guard-closed') {
    const before = calls.length;
    proposal.guardAvailable = typeof responseGuard === 'function';
    try { responseGuard(); } catch (failure) { proposal.closedGuardError = failure.code; }
    proposal.callsAfterClosedGuard = calls.length - before;
  }
  let reconciled=null;
  if(config.reconcile){
    const mode=config.reconcile, originalState=clone(state), originalNow=Date.now;
    const continuedTurnId = config.extraReview ? 'turn-3' : 'turn-2';
    const continuedText = config.extraReview && mode !== 'original-after-review'
      ? 'Inspect the earlier submission only. Leave the original unchanged.' : plan.continuation.input;
    Date.now=()=>originalNow()+10000; // Original transfer deadlines are now expired.
    const requestRef=state.pendingEffect?.requestRef;
    const input={transferId:plan.transferId,scopeRef:plan.scopeRef,authorityRef:plan.authorityRef,stateRef:plan.stateRef,
      deadlineMs:Date.now()+2000,receipt:{requestRef,request:{id:requestRef?.requestId,method:'turn/start',params:clone(state.pendingEffect.params)},
        response:{id:requestRef?.requestId,result:{turn:{id:continuedTurnId,status:'inProgress'}}}}};
    const recoveryCalls=[];let reads=0,commits=0,checks=0,finalFaultUsed=false;
    const finalMode=config.finalize || null;
    const nativeFinal=finalMode?.startsWith('same')||
      ['observed-denied','observation-cas-loss'].includes(finalMode);
    const recoveryTransport={connectionId:'recovered-connection',hostVersion:'fixture-host',async request(method,params){
      recoveryCalls.push({method,params});
      if(method==='thread/unsubscribe'){
        if(finalMode?.startsWith('same-unknown')){
          const failure=Error('unsubscribe acknowledgement lost');
          failure.rpcRequest={connectionId:recoveryTransport.connectionId,
            hostVersion:recoveryTransport.hostVersion,requestId:'unsubscribe-1',method};
          throw failure;
        }
        if(finalMode==='same-not-subscribed')return {status:'notSubscribed'};
        if(finalMode==='same-not-loaded')return {status:'notLoaded'};
        if(finalMode==='same-invalid')return {status:'unknown'};
        return {status:'unsubscribed'};
      }
      const turns=targetHistory(calls,state.reconciliation ? config.releaseDamage : mode);
      if(mode==='original-after-review')turns.at(-1).items[0].content[0].text=continuedText;
      if(['summary','notLoaded','invalid-view'].includes(mode))turns[turns.length-1].itemsView=mode;
      if(mode==='extra-turn')turns.push({id:'other-turn',status:'completed',items:[]});
      if(mode==='wrong-input')turns[turns.length-1].items[0].content[0].text='Another action';
      if(mode==='empty-elements')turns[turns.length-1].items[0].content[0].text_elements=[];
      if(mode==='failed-turn')turns[turns.length-1].status='failed';
      if (mode==='error-on-intake') turns[0].error={message:'first read failed'};
      if (mode==='error-on-continuation') turns.at(-1).error={message:'writer failed'};
      if (mode==='error-null') turns.at(-1).error=null;
      if (mode==='other-writer') turns.at(-1).threadId='another-receiver';
      const target=params.threadId===state.target?.threadId;
      return {thread:{id:params.threadId,
        ...(config.omitFinalSourceEphemeral&&!target?{}:
          {ephemeral:finalMode==='cross-ephemeral'&&!target?true:false}),
        status:{type:mode==='active-target'&&target?'active':mode==='idle-target'?'idle':'notLoaded'},
        ...(target?{turns}:{})}};
    }};
    if(nativeFinal){
      recoveryTransport.connectionId='test-connection';
    }
    const recoveryRecorder={async read(){
      reads++;const value={revision,state:clone(state),lease:clone(lease)};
      if(mode==='readback-changed' && commits)value.state.reconciliation.verificationSourceRef='changed';
      return value;
    },async compareAndSet(...args){
      commits++;
      if(mode==='race')revision++;
      if(mode==='false-ack')return {revision:revision+1,lease:clone(lease)};
      const committed=await recorder.compareAndSet(...args);
      if(mode==='lost-cas-ack')throw Error('CAS acknowledgement lost after durable write');
      if(!finalFaultUsed&&((['authorization-cas-loss','authorization-cas-loss-third',
          'third-finalizer-cas-loss','third-finalizer-cas-loss-denied'].includes(finalMode)&&commits===2)||
          (finalMode==='final-cas-loss'&&commits===3)||
          (finalMode==='observation-cas-loss'&&commits===3))){
        finalFaultUsed=true;throw Error('finalization CAS acknowledgement lost after durable write');
      }
      if(mode==='rotate-lease'){lease={...lease,token:'rotated-token'};committed.lease=clone(lease);}
      if(mode==='foreign-lease')committed.lease.writerThreadId='foreign';
      return committed;
    }};
    const recoveryVerify=async(stage)=>{
      checks++;const value={decision:'allow',scopeRef:plan.scopeRef,authorityRef:plan.authorityRef,stateRef:plan.stateRef,
        sourceRef:'independent-recovery-evidence',sourceRecoveryReady:true,singleWriter:true,effectsVerified:true,
        priorAttemptQuiesced:true,receiptVerified:true,reconciliationAuthorized:true};
      if(stage==='reconciled-release')Object.assign(value,{pauseStateVerified:true,
        releaseAuthorized:true,subscriptionReleaseVerified:true,
        subscriptionReleaseEvidenceRef:'independent-subscription-release-evidence',
        priorControllerClosed:true,priorControllerQuiesced:true,sourceConnectionReleased:true});
      if(stage==='reconciled-release-observed')Object.assign(value,{
        sourceRef:'independent-native-release-receipt',subscriptionReleaseVerified:true,
        subscriptionReleaseEvidenceRef:'native-unsubscribe-receipt',
        sameConnectionSubscriptionReleased:true});
      if(stage==='reconciled-release-recover')Object.assign(value,{
        sourceRef:'independent-recovered-release-receipt',subscriptionReleaseVerified:true,
        subscriptionReleaseEvidenceRef:'recovered-native-unsubscribe-receipt',
        sameConnectionSubscriptionReleased:true,nativeStatus:'unsubscribed'});
      if (config.pendingAt===stage||mode==='pending-input') value.pendingInputSha256='b'.repeat(64);
      if(['effectsVerified','priorAttemptQuiesced','receiptVerified','reconciliationAuthorized'].includes(mode))value[mode]=false;
      if(finalMode==='cross-denied'&&stage==='reconciled-release')value.priorControllerClosed=false;
      if(finalMode==='same-unknown-cross-denied'&&stage==='reconciled-release')value.priorControllerClosed=false;
      if(finalMode==='observed-denied'&&stage==='reconciled-release-observed')value.subscriptionReleaseVerified=false;
      if(['third-proven','authorization-cas-loss-third','third-finalizer-cas-loss',
          'third-finalizer-cas-loss-denied'].includes(finalMode)&&stage==='reconciled-release')Object.assign(value,{
        reconciliationControllerClosed:true,reconciliationControllerQuiesced:true,
        reconciliationControllerEvidenceRef:'reconciliation-controller-close-receipt'});
      if(finalMode==='third-finalizer-cas-loss'&&stage==='reconciled-release')Object.assign(value,{
        releaseIntentControllerClosed:true,releaseIntentControllerQuiesced:true,
        releaseIntentControllerEvidenceRef:'release-intent-controller-close-receipt'});
      if(finalMode==='deadline-before-cas'&&stage==='reconciled-release'){
        const expired=performance.now()+5000;
        Object.defineProperty(performance,'now',{value:()=>expired,configurable:true});
      }
      if(mode==='binding-drift')recoveryTransport.connectionId='foreign';
      return value;
    };
    if(mode==='foreign-request')input.receipt.request.id='other-request';
    if(mode==='foreign-response')input.receipt.response.id='other-response';
    if(mode==='foreign-scope')input.scopeRef='other-scope';
    if(mode==='wrong-writer')lease.writerThreadId='source-1';
    if(mode==='wrong-phase')state.phase='prepared';
    if(mode==='altered-plan')state.plan.continuation.input='Changed old plan';
    if(mode==='intake-digest')state.intakeTurns[0].inputDigest='f'.repeat(64);
    if(mode==='lost-revision')delete state.continuationRevision;
    if(mode==='intake-reused')input.receipt.response.result.turn.id=state.intakeTurns[0].turnId;
    const invoke=async()=>{try{return {result:await reconcileContinuation(input,{transport:recoveryTransport,
      recorder:recoveryRecorder,verify:recoveryVerify})};}catch(e){return {error:{code:e.code,message:e.message,reconciliationRequired:e.reconciliationRequired}};}};
    const first=await invoke();let second=null;
    if(mode.startsWith('corrupt-')){
      if(mode==='corrupt-missing-digest')delete state.reconciliation.targetReadDigest;
      if(mode==='corrupt-digest')state.reconciliation.targetReadDigest='not-a-digest';
      if(mode==='corrupt-connection')state.reconciliation.connection.hostVersion='';
      if(mode==='corrupt-extra')state.reconciliation.extra=true;
      if(mode==='corrupt-turn')state.reconciliation.turn.turnId='foreign-turn';
      second=await invoke();
    }
    if(mode==='success'||mode==='lost-cas-ack')second=await invoke();
    if(mode==='different-receipt'){input.receipt.response.result.turn.id='other-turn';second=await invoke();}
    let finalized=null;
    if(finalMode&&first.result?.status==='continuation-reconciled'){
      if(Object.hasOwn(config,'priorSourceEphemeral'))Object.assign(state,{
        sourceEphemeral:config.priorSourceEphemeral,
        nativeHistoryRetained:typeof config.priorSourceEphemeral==='boolean'?!config.priorSourceEphemeral:null});
      if(finalMode==='third-missing'||finalMode==='third-proven'){
        recoveryTransport.connectionId='third-connection';
      }
      if(finalMode==='third-finalizer-cas-loss'||finalMode==='third-finalizer-cas-loss-denied'){
        recoveryTransport.connectionId='third-finalizer-connection';
      }
      const finalInput=()=>({transferId:plan.transferId,scopeRef:plan.scopeRef,
        authorityRef:plan.authorityRef,stateRef:plan.stateRef,deadlineMs:Date.now()+2000,
        expectedRevision:revision,expectedLease:clone(lease),
        receiptDigest:state.reconciliation.receiptDigest,
        releaseKind:finalMode?.startsWith('same-unknown-cross')&&
          recoveryTransport.connectionId!=='test-connection'?
          'prior-controller-closed':nativeFinal?
          'native-unsubscribe':'prior-controller-closed'});
      if(finalInput().releaseKind==='native-unsubscribe'){
        recoveryTransport.connectionId=state.connection.connectionId;
      }
      if(finalMode?.startsWith('same-corrupt-')){
        state.phase='release-authorized';
        state.pendingEffect={method:'thread/unsubscribe',params:{threadId:plan.source.threadId}};
        state.releaseIntent={kind:'native-unsubscribe',threadId:plan.source.threadId,
          sourceConnectionId:state.connection.connectionId,currentConnectionId:state.connection.connectionId,
          receiptDigest:state.reconciliation.receiptDigest};
        if(finalMode==='same-corrupt-kind')state.reconciliation.kind='foreign-kind';
        if(finalMode==='same-corrupt-target')state.reconciliation.turn.threadId='foreign-target';
        if(finalMode==='same-corrupt-terminal')state.reconciliation.turn.status='failed';
      }
      const finish=async input=>{try{return {result:await finalizeReconciledHandoff(input,{
        transport:recoveryTransport,recorder:recoveryRecorder,verify:recoveryVerify})};}
        catch(e){return {error:{code:e.code,message:e.message,state:e.state,details:e.details}};}};
      if(finalMode==='concurrent'){
        const basis=finalInput();
        finalized=(await Promise.all([finish(clone(basis)),finish(clone(basis))]));
      }else{
        finalized={first:await finish(finalInput())};
        if((['repeated','repeat-foreign-turn'].includes(finalMode)&&finalized.first.result)||
            ['authorization-cas-loss','authorization-cas-loss-third','third-finalizer-cas-loss',
              'third-finalizer-cas-loss-denied','final-cas-loss','observation-cas-loss','same-unknown','same-invalid',
              'same-unknown-cross','same-unknown-cross-denied'].includes(finalMode)){
          finalized.afterFirst={revision,state:clone(state),lease:clone(lease)};
          if(finalMode?.startsWith('same-unknown-cross')){
            recoveryTransport.connectionId='recovered-after-source-close';
          }
          if(finalMode==='authorization-cas-loss-third'){
            recoveryTransport.connectionId='third-after-finalizer-close';
          }
          if(finalMode==='third-finalizer-cas-loss'||finalMode==='third-finalizer-cas-loss-denied'){
            recoveryTransport.connectionId='fourth-after-finalizer-close';
          }
          if(finalMode==='repeat-foreign-turn')state.reconciliation.turn.turnId='FOREIGN';
          finalized.second=await finish(finalInput());
        }
      }
    }
    reconciled={first,second,finalized,reads,commits,checks,calls:recoveryCalls,
      originalState,state:clone(state),revision,lease:clone(lease)};
  }
  let releaseRecovery=null;
  if(config.releaseRecovery && error){
    const mode=config.releaseRecovery;
    const releaseCalls=[];
    const releaseTransport={
      connectionId:mode==='cross-controller'?'new-controller-connection':
        mode==='foreign-connection'?'foreign-connection':'test-connection',
      hostVersion:'fixture-host',
      async request(method,params){
        releaseCalls.push({method,params:clone(params)});
        if(method!=='thread/read')throw new Error('unexpected release-recovery method:'+method);
        const target=params.threadId===state.target?.threadId;
      const turns=targetHistory(calls,config.releaseDamage);
        if(mode==='history-changed'&&target)turns.splice(0,1);
        if(mode==='failed-history'&&target)turns[turns.length-1].status='failed';
        return {thread:{id:params.threadId,ephemeral:false,
          status:{type:(mode==='active-source'&&!target)||(mode==='active-target'&&target)?'active':'idle'},
          ...(target?{turns}:{})}};
      },
      async waitTerminal(){throw new Error('unused')}};
    const releaseRecorder={
      async read(){return {revision,state:clone(state),lease:clone(lease)};},
      async compareAndSet(...args){
        const committed=await recorder.compareAndSet(...args);
        if(mode==='commit-unknown')throw new Error('release recovery CAS acknowledgement lost after durable write');
        return committed;
      }};
    const releaseVerify=async stage=>{
      const value={decision:'allow',scopeRef:plan.scopeRef,authorityRef:plan.authorityRef,
        stateRef:plan.stateRef,sourceRef:'release-recovery:'+stage,
        pauseStateVerified:true,sourceRecoveryReady:true,singleWriter:true,
        effectsVerified:true,receiptVerified:true,reconciliationAuthorized:true,
        releaseAuthorized:true,priorAttemptQuiesced:true};
      if(stage==='reconciled-release'&&mode==='cross-controller')Object.assign(value,{
        priorControllerClosed:true,priorControllerQuiesced:true,sourceConnectionReleased:true,
        subscriptionReleaseVerified:true,
        subscriptionReleaseEvidenceRef:'release-recovery-prior-close-evidence'});
      if(stage==='reconciled-release'&&mode==='paused-denied')value.pauseStateVerified=false;
      if(stage==='reconciled-release'&&mode==='authority-denied')value.decision='hold';
      if(stage==='reconciled-release-observed')Object.assign(value,{
        sourceRef:'release-recovery-observed-receipt',subscriptionReleaseVerified:true,
        subscriptionReleaseEvidenceRef:'release-recovery-observed-evidence',
        sameConnectionSubscriptionReleased:true});
      if(stage==='reconciled-release-recover')Object.assign(value,{
        sourceRef:'release-recovery-fresh-receipt',subscriptionReleaseVerified:true,
        subscriptionReleaseEvidenceRef:'release-recovery-fresh-evidence',
        sameConnectionSubscriptionReleased:true,
        ...(mode==='fresh-observation'||mode==='commit-unknown'?{nativeStatus:'unsubscribed'}:{})});
      return value;
    };
    const basis=()=>({transferId:plan.transferId,scopeRef:plan.scopeRef,
        authorityRef:plan.authorityRef,
        stateRef:mode==='foreign-state'?'foreign-state':plan.stateRef,
      deadlineMs:Date.now()+2000,
      expectedRevision:mode==='stale-cas'?revision+5:revision,expectedLease:clone(lease),
      receiptDigest:mode==='fabricated-digest'||mode==='repeat-injected-digest'&&state.phase==='source-subscription-released'?'a'.repeat(64):null,
      releaseKind:mode==='cross-controller'?'prior-controller-closed':'native-unsubscribe'});
    const finish=async()=>{try{return {result:await finalizeReconciledHandoff(basis(),
      {transport:releaseTransport,recorder:releaseRecorder,verify:releaseVerify})};}
      catch(e){return {error:{code:e.code,message:e.message}};}};
    if(mode==='legacy-shape'){
      delete state.releaseIntent;delete state.releaseObservation;
      state.phase='reconciliation-required';
    }
    if(mode==='missing-attempt')delete state.normalReleaseAttempt;
    if(mode==='missing-terminal')delete state.normalReleaseAttempt.continuationTerminal;
    if(mode==='wrong-request')state.normalReleaseAttempt.request.params.threadId='foreign-source';
    if(mode==='missing-original-error')delete state.failure.originalError;
    if(mode==='empty-original-error'){state.failure.originalError={};delete state.pendingEffect.requestRef;state.releaseObservation.requestRef=null;}
    if(mode==='wrong-request-ref')state.releaseObservation.requestRef={
      connectionId:'foreign-connection',hostVersion:'fixture-host',
      requestId:'original-release',method:'thread/unsubscribe'};
    if(mode==='changed-request-id')state.releaseObservation.requestRef.requestId='foreign-request-id';
    if(mode==='missing-request-ref')state.releaseObservation.requestRef=null;
    if(mode==='missing-response')state.releaseObservation.response=null;
    if(mode==='mismatched-response')state.releaseObservation.response={status:'still-subscribed'};
    const first=await finish();
    releaseRecovery={mode,first,calls:releaseCalls,
      ledgerAfterFirst:{revision,state:clone(state)}};
    if(first.result||(first.error?.code==='RECORDER_COMMIT_UNKNOWN'&&mode==='commit-unknown')){
      if(mode==='repeat-missing-attempt')delete state.normalReleaseAttempt;
      if(mode==='repeat-missing-error')delete state.failure.originalError;
      if(mode==='repeat-failed-terminal')state.normalReleaseAttempt.continuationTerminal.params.turn.status='failed';
      if(mode==='repeat-injected-digest')state.releaseIntent.receiptDigest='a'.repeat(64);
      if(mode==='repeat-foreign')releaseTransport.connectionId='foreign-controller';
      releaseRecovery.second=await finish();
    }
  }
  process.stdout.write(JSON.stringify({kind:'done', result, error, calls, snapshots, verdicts, concurrent, proposal,reconciled,releaseRecovery}) + '\n');
  rl.close(); process.stdin.destroy();
}
rl.on('line', line => {
  const value = JSON.parse(line);
  if (!started) {started = true; (['native-connection','native-release-recovery'].includes(value.mode)?runOwnedConnection(value):
    value.mode==='finalize-sqlite'?runFinalizationSqlite(value):run(value)).catch(e => {process.stderr.write(String(e.stack)); process.exitCode=1; rl.close(); process.stdin.destroy();}); return;}
  const waiting = pending.get(value.id);
  if (!waiting) throw new Error('unmatched host reply');
  pending.delete(value.id);
  if (value.error) waiting.reject(new Error(value.error)); else waiting.resolve(value.result);
});
