'use strict';
// Fixed host records each dispatched turn independently of our SQLite ledger.
// No actual host, account, user conversation or quota is used.
const assert = require('node:assert/strict');
const {join} = require('node:path');
const {createHash} = require('node:crypto');
const {openCarrierRecorder} = require('../../runtime/carrier-recorder.cjs');
const {restoreCodexSourceSession} = require('../../runtime/codex-session.cjs');
const {PassThrough, Writable} = require('node:stream');
const {CONTEXT_OBSERVATION_TOOL, createOwnedAppServerConnection,
  createOwnedAppServerWebSocketConnection} = require('../../runtime/codex-connection.cjs');
const core = require('../../runtime/carrier-handoff.cjs');

async function scenario(mode, recorder) {
  const binding = {connectionId:'original', hostVersion:'fixture-host'};
  const refs = {scopeRef:'scope', authorityRef:'authority', stateRef:'state'};
  const transferId = 'transfer', deadlineMs = Date.now()+15000;
  const plan = {...refs, transferId, source:{threadId:'source'},
    target:{cwd:'/fixture', model:'fixture-model',
      dynamicTools:[core.HANDOFF_PROPOSAL_TOOL, CONTEXT_OBSERVATION_TOOL]},
    handoffText:'The corrected deadline is Thursday. Draft only.',
    continuation:{input:'Inspect the Thursday draft.', sandboxPolicy:{type:'readOnly'}},
    deadlineMs, recoveryDeadlineMs:deadlineMs+1000};
  const pendingInputSha256 = createHash('sha256')
    .update(JSON.stringify({input:'Thursday, draft only.',turn:{}})).digest('hex');
  const ownerDecision = {origin:'connection-owner', decision:'handoff', turnId:'source-turn',
    sourceThreadId:'source', sourceRef:'retained-owner-receipt', pendingInputSha256};
  if (mode==='no-pending') delete ownerDecision.pendingInputSha256;
  let valid = true, invalidateSoon = false;
  const completedSource = {ownerDecision, assertCurrent() {
    if (!valid) throw Error('stale basis');
    if (invalidateSoon) queueMicrotask(()=>{valid=false;});
  }};
  const scope = recorder.bindScope(refs.scopeRef, 'source').scope;
  const read = () => recorder.read(transferId, refs.scopeRef);
  const initial = {...recorder, begin:(...args) => recorder.beginFromScope(...args, scope)};
  const pause = /^pause-(read|ack)-(.+)$/.exec(mode);
  const edit = /^(?:paged-)?(receiver|origin|rewrite)-(read|ack)-release-authorized$/.exec(mode);
  const turns = [], sent = [];
  if (pause || edit) {
    const durable = recorder;
    function changeHistory(at, phase) {
    if (edit?.[2]!==at || phase!=='release-authorized') return;
      if (edit[1]==='rewrite') {
        sourceTurns[0].items=[{type:'userMessage',content:[{type:'text',text:'Pause work.'}]}];
      } else if (edit[1]==='origin') {
        if (sourceTurns.length===1) sourceTurns.push({id:'later',status:'completed'});
    } else turns.at(-1).items[0].content[0].text='Pause work.';
    }
    recorder = {...durable,
      read(...args) {
        const receipt = durable.read(...args);
        changeHistory('read',receipt.state.phase);
        if (pause && receipt.state.phase === pause[2]) valid = pause[1] === 'ack';
        return receipt;
      },
      compareAndSet(...args) {
        const receipt = durable.compareAndSet(...args);
        changeHistory('ack',args[2].phase);
        if (pause && args[2].phase === pause[2] && pause[1] === 'ack') valid = false;
        return receipt;
      }};
  }
  async function expectHeld(action, count, messages) {
    await assert.rejects(action, error => error.code === 'OWNER_BASIS_CHANGED' &&
      error.reconciliationRequired && error.details.recordedPhase === pause[2] &&
      error.details.recorderRevision === read().revision);
    assert.equal(read().state.phase,pause[2]);
    assert.equal(releases,count);
    assert.deepEqual(sent,messages);
  }
  let receipt, releases = 0, resumes = 0, guardCalls = 0;
  const sourceTurns = [{id:ownerDecision.turnId,status:'completed',items:[]}];
  const earlier = /^(?:paged-)?earlier-(reconcile|release)$/.exec(mode)?.[1];
  if (earlier) sourceTurns.unshift({id:'initial',status:'completed',items:[
    {type:'userMessage',content:[{type:'text',text:'Hold this draft. I choose who receives it.'}]}]});
  const paged = mode.startsWith('paged-');
  const tipCase = /^(?:paged-)?tip-(read|summary|revision|cursor|incomplete)-(prepare|quiesced|target-created)$/.exec(mode);
  const tipFault = tipCase?.[2];
  const startFault = mode==='tip-start-unknown' ? 'NATIVE_EFFECT_UNKNOWN' :
    mode==='tip-start-malformed' ? 'INVALID_NATIVE_RECEIPT' : null;
  let sourcePages = 0, targetPages = 0, tipReads = 0, starts = 0, requests = 0;
  const native = (id, includeTurns) => ({id, ephemeral:false, status:{type:'idle'},
    ...(paged ? {historyMode:'paginated',turns:[]} : {}),
    ...(includeTurns ? {turns:structuredClone(id==='target'?turns:sourceTurns)} : {})});
  const transport = {...binding, paginatedHistory:paged,
    ...(tipFault || startFault || earlier || mode==='tip-pinned' ? {receiverGuard(){return ()=>{}}} : {}),
    async request(method, params) {
    requests++;
    if (tipFault && params.threadId==='source' &&
        (paged ? method==='thread/turns/list' : method==='thread/read' && params.includeTurns) &&
        ['prepare','quiesced','target-created'][tipReads++]===tipFault) {
      if (tipCase[1]==='read') throw Error('source tip unavailable');
      if (tipCase[1]==='incomplete') return {thread:native('source')};
      return {data:[{...sourceTurns[0],itemsView:tipCase[1]==='summary'?'summary':'full'}],
        nextCursor:tipCase[1]==='cursor'?'':null,itemsRevision:tipCase[1]==='revision'?'changed':null};
    }
    if (paged && method==='thread/turns/list') {
      const target = params.threadId==='target';
      const index = Number(params.cursor||0);
      if (target) targetPages++; else sourcePages++;
      const rows=target?turns:sourceTurns;
        const ordered=params.sortDirection==='desc'?[...rows].reverse():rows;
      const data=ordered.slice(index,index+1).map(t=>({items:[],itemsView:'full',...structuredClone(t)}));
      if (mode==='paged-changed' && targetPages===3) data[0].items[0].content[0].text='late edit';
      return {data,nextCursor:index+1<rows.length?String(index+1):null};
    }
    if (paged && method==='thread/read') assert(!params.includeTurns);
    if (method==='thread/start') {
      starts++;
      if (mode==='tip-start-unknown') throw Error('start ack lost');
      if (mode==='tip-start-malformed') return {};
      return {thread:native('target')};
    }
    if (method==='thread/read') return {thread:native(params.threadId,params.includeTurns)};
    if (method==='thread/resume') { resumes++; return {thread:native(params.threadId)}; }
    const requestId = 'request-' + method + '-' + sent.length;
    const requestRef = {...binding, method, requestId};
    if (method==='turn/start') {
      sent.push(params.input[0].text);
      const turn = {id:'t-'+sent.length, status:'completed',
        items:[{type:'userMessage', content:structuredClone(params.input)}]};
      turns.push(turn);
      if (sent.length!==2 || mode==='release-only') return {turn};
      receipt = {requestRef, request:{id:requestId, method, params},
        response:{id:requestId, result:{turn}}};
    } else {
      assert.equal(method,'thread/unsubscribe');
      releases++;
      if (mode==='reconciled-release-observed' || mode==='observed-again') return {status:'unsubscribed'};
    }
    throw Object.assign(Error('ack lost'), {rpcRequest:requestRef});
  }, async waitTerminal(threadId, turnId) {
    return {method:'turn/completed', params:{threadId, turn:turns.find(t=>t.id===turnId)}};
  }};
  const verify = (stage, facts) => {
    if (stage === 'reconciled-release' && mode === 'late-change') valid = false;
    if (stage === 'reconciled-release' && mode === 'changed-at-commit') invalidateSoon = true;
    return {...refs, decision:'allow', sourceRef:'fixture:'+stage, sourceRecoveryReady:true,
      quiesced:true, noOtherWriters:true, targetInitializationSafe:true, targetSettingsMatch:true,
      initializationEffectsVerified:true, accepted:true, sourceIdle:true, intakeEffectsVerified:true,
      singleWriter:true, effectsVerified:true, priorAttemptQuiesced:true, receiptVerified:true,
      reconciliationAuthorized:true, releaseAuthorized:true, pauseStateVerified:true,
      priorControllerClosed:true, priorControllerQuiesced:true, sourceConnectionReleased:true,
      subscriptionReleaseVerified:true, sameConnectionSubscriptionReleased:true,
      subscriptionReleaseEvidenceRef:'observed-source-release',
      nativeStatus:mode==='not-loaded'?'notLoaded':mode==='confirmed'?'unsubscribed':'notSubscribed',
      ...(mode==='no-pending' ? {pendingInputSha256:null} : mode===stage || mode.startsWith('empty-page-unowned-') ? {} : {pendingInputSha256})};
  };
  if (mode.startsWith('empty-')) {
    const effects = [];
    const direct = mode.startsWith('empty-direct-');
    const lost = mode.startsWith('empty-direct-loss-');
    const intake = direct || mode.startsWith('empty-intake-');
    const failedIntake = mode.startsWith('empty-intake-failed-');
    const conflict = ['status','summary','event','full','failure'].find(kind=>mode.includes('-'+kind+'-different'));
    const partial = mode.includes('-echo-') || Boolean(conflict) || mode.includes('-summary-stable');
    const mismatch = partial && mode.endsWith('-different');
    const separate = mode.includes('-release-') && partial;
    const materialized = intake || mode.includes('-page-') || mode==='empty-new-history';
    const web = mode.includes('-socket-');
    let reviews = 0, pages = 0, headers = 0, recovering = false;
    let localPaused = false, localChecks = 0;
    const local = mode.includes('-local-'), combined = mode.includes('-combined-');
    function recoveryTransport(t) {
      if (!local && !combined) return t;
      return {connectionId:t.connectionId, hostVersion:t.hostVersion, request:t.request,
        paginatedHistory:t.paginatedHistory, waitTerminal:t.waitTerminal,
        receiverGuard(threadId, terminal, opening, boundary) {
          assert.equal(threadId,'target');
          assert.equal(terminal,null);
          assert.equal(opening,'recovery');
          assert.equal(boundary.reader,t.request);
          assert.equal(boundary.original,t.connectionId===binding.connectionId);
          assert.equal(boundary.turnId, lost ? 'turn-1' : intake ? 'turn-0' : null);
          return () => {
            ++localChecks;
            if (localPaused) throw Error('local recovery pause');
          };
        }};
    }
    const pauseTarget = () => {
      if (local) localPaused = true;
      else reader.send({method:'thread/queue/changed',params:{threadId:'target'}});
    };
    function open(connectionId) {
      const stdout = new PassThrough();
      const socket = Object.assign(new EventTarget(),{readyState:1,bufferedAmount:0,send:respond});
      const send = message => web
        ? socket.dispatchEvent(new MessageEvent('message',{data:JSON.stringify(message)}))
        : stdout.write(JSON.stringify(message)+'\n');
      function respond(chunk) {
        const {id,method,params:p} = JSON.parse(chunk);
        const reply = result => send({id,result});
        const head = {id:p.threadId,ephemeral:false,status:{type:'idle'},historyMode:'paginated',turns:[]};
        if (method==='thread/start') {
          effects.push(method);
          reply({thread:{...head,id:'target'}, model:plan.target.model});
        } else if (method==='thread/unsubscribe' && direct) {
          effects.push(method);
          recovering = true;
          reply({status:'unsubscribed'});
          if (mode.endsWith('-in-flight')) pauseTarget();
        } else if (method==='thread/read') {
          if (p.threadId==='target') {
            ++headers;
            const fixed = materialized || ['empty-changed','empty-reverse'].includes(mode);
            const at = fixed ? (mode==='empty-page-clock' && headers>3 ? 101 : 100)
              : mode==='empty-backwards' && headers===4 ? 2 : 100+headers;
            Object.assign(head,{preview:'',createdAt:at,updatedAt:at,recencyAt:at});
            if (mode==='empty-drift' && headers>3) head.title='changed';
            if (mode==='empty-fork') head.forkedFromId='peer';
          }
          reply({thread:head});
          if (recovering && p.threadId==='target' && pages===4) {
            if (mode.endsWith('-last-header')) pauseTarget();
            if (mode.endsWith('-socket-closing')) socket.readyState=2;
          }
        } else if (method==='turn/start' && intake) {
          effects.push(method);
          const turn = {id:'turn-'+turns.length,status:failedIntake ? 'failed' : 'completed',itemsView:'full',
            items:[{type:'userMessage',id:'input',content:p.input}]};
          turns.push(turn);
          const result = {turn:{...turn,status:'inProgress',items:[]}};
          if (lost && turns.length===2) receipt = {requestRef:{...binding,method,requestId:id},
            request:{id,method,params:p},response:{id,result}};
          reply(result);
          // Only the started view is in the original connection journal.
          // The terminal omits user items. The full page retains their IDs.
          if (partial && turns.length === (lost ? 2 : 1)) {
            const sent = {...turn.items[0],id:mismatch && !conflict ? 'later-input' : 'input'};
            send({method:'item/started',params:{threadId:'target',turnId:turn.id,item:sent}});
            const answer = {type:'agentMessage',id:'answer',text:'Continue.'};
            const stop = {...answer,text:'Pause.'};
            const shown = {id:turn.id,status:turn.status,items:[]};
            if (conflict==='status') {
              if (failedIntake) turn.status='completed';
              else shown.status='failed';
            }
            if (conflict==='failure') {
              shown.error={message:'Change rejected.'};
              turn.error={message:'No change attempted.'};
            }
            if (['summary','event','full'].includes(conflict) || mode.includes('-summary-stable')) {
              turn.items.push(answer);
              shown.itemsView=conflict==='full'?'full':'summary';
              shown.items=[conflict==='summary' ? stop : answer];
              if (conflict==='event') send({method:'item/completed',params:{threadId:'target',turnId:turn.id,item:stop}});
            }
            send({method:'turn/completed',params:{threadId:'target',turn:shown}});
          } else send({method:'turn/completed',params:{threadId:'target',turn}});
        } else if (method==='thread/turns/list' && p.threadId==='source') {
          reply({data:[{...sourceTurns[0],itemsView:'full'}],nextCursor:null});
        } else if (method==='thread/turns/list' && p.threadId==='target') {
          if (recovering) pages++;
          if (materialized || mode==='empty-mixed' && pages===2 ||
              mode==='empty-changed' && pages>2 || mode==='empty-reverse' && pages<=2) {
            const i = Number(p.cursor || 0);
            reply({data:turns.slice(i,i+1),nextCursor:i+1<turns.length ? String(i+1) : null});
          } else {
            send({id,error:{code:-32600,message:'thread target is not materialized yet; thread/turns/list is unavailable before first user message'}});
          }
          if (mode.endsWith('-queued') && pages===4) pauseTarget();
          if (mode.endsWith('-first-pass') && pages===1) pauseTarget();
        } else {
          effects.push(method);
          reply({});
        }
      }
      const opts = {connectionId,hostVersion:binding.hostVersion};
      const stdin = new Writable({write(chunk, encoding, done) { respond(chunk); done(); }});
      return {send,connection:web ? createOwnedAppServerWebSocketConnection({...opts,socket})
        : createOwnedAppServerConnection({...opts,stdin,stdout})};
    }
    const original = open(binding.connectionId), {connection} = original;
    const reader = mode.startsWith('empty-new-') || mode.endsWith('-foreign-override') ? open('independent') : original;
    try {
      if (direct) {
        const t = connection.transport;
        const transport = lost ? {...t,async request(...args) {
          const reply = await t.request(...args);
          if (receipt && args[0]==='turn/start') throw Object.assign(Error('ack lost'),{rpcRequest:receipt.requestRef});
          return reply;
        }} : mode.includes('-explicit-') ? {...t,receiverGuard:connection.receiverGuard}
          : mode.includes('-unset-') ? {...t,receiverGuard:undefined}
          : mode.endsWith('-foreign-override') ? {...t,request:reader.connection.transport.request}
          : mode.endsWith('-native-override') ? {...t,ownedReceiverGuard:undefined}
          : mode.includes('-rebuilt-extra-') ? {...binding,request:t.request,waitTerminal:t.waitTerminal,
              receiverGuard:()=>()=>{ if (mode.endsWith('-local-hold') && effects.length) throw Error('local hold'); }}
          : mode.includes('-rebuilt-') ? {...binding,request:t.request,waitTerminal:t.waitTerminal}
          : mode.includes('-override') ? {...t,receiverGuard:()=>()=>{}}
          : mode.includes('-wrapped-') ? {...t,async request(...args) { return t.request(...args); }} : t;
        const run = () => core.handoff(plan,{transport,recorder:initial,verify:stage=>{
          if (mode.endsWith('-'+stage)) pauseTarget();
          return verify(stage);
        }},completedSource);
        if (lost) {
          await assert.rejects(run(),{code:'NATIVE_EFFECT_UNKNOWN'});
          const dependencies = {transport:recoveryTransport(t),recorder:{...recorder,read(...args) {
            const value = recorder.read(...args);
            if (mode.endsWith('-read-'+value.state.phase)) pauseTarget();
            return value;
          }},completedSource,verify(stage) {
            if (mode.endsWith('-'+stage)) pauseTarget();
            if (separate && stage==='reconciled-release') return {...verify(stage),
              reconciliationControllerClosed:true,reconciliationControllerQuiesced:true,
              reconciliationControllerEvidenceRef:'fixture-closed'};
            return verify(stage);
          }};
          const reconcile = async () => {
            // Reconciliation through a fresh reader does not see the
            // original notices. The release still uses the original.
            const other = separate && open('independent').connection;
            try { return await core.reconcileContinuation({...refs,transferId,deadlineMs,receipt},
              other ? {...dependencies,transport:other.transport} : dependencies); }
            finally { if (other) other.close(); }
          };
          if (mismatch && !separate) {
            const before = read();
            await assert.rejects(reconcile(),{code:'TARGET_BASIS_CHANGED'});
            assert.deepEqual(read(),before);
            assert.deepEqual(effects,['thread/start','turn/start','turn/start']);
            return;
          }
          const early = mode.endsWith('-continuation-reconcile') || mode.endsWith('-read-continuation-reconciled');
          if (early) await assert.rejects(reconcile(),{code:'TARGET_BASIS_CHANGED'});
          else {
            assert.equal((await reconcile()).status,'continuation-reconciled');
            const {state,revision,lease} = read();
            const finish = () => core.finalizeReconciledHandoff({...refs,transferId,deadlineMs,
              expectedRevision:revision,expectedLease:lease,receiptDigest:state.reconciliation.receiptDigest,
              releaseKind:'native-unsubscribe'},dependencies);
            if (mode.endsWith('-stable')) assert.equal((await finish()).status,'finalized');
            else await assert.rejects(finish(),{code:'TARGET_BASIS_CHANGED'});
          }
          const before = early || mismatch || mode.endsWith('-reconciled-release') || mode.endsWith('-read-release-authorized');
          assert.deepEqual(effects,['thread/start','turn/start','turn/start',...(before ? [] : ['thread/unsubscribe'])]);
          if (local || combined) assert.ok(localChecks > 0);
          assert.equal(read().state.writer,'target');
          assert.equal(read().state.phase,mode.endsWith('-continuation-reconcile') ? 'reconciliation-required'
            : mode.endsWith('-read-release-authorized') ? 'release-authorized'
            : before ? 'continuation-reconciled' : mode.endsWith('-stable') || mode.endsWith('-read-source-subscription-released')
              ? 'source-subscription-released' : 'release-observed');
          return;
        }
        if (mode.endsWith('-override')) {
          await assert.rejects(run(),{code:'INVALID_INPUT'});
          assert.deepEqual(effects,[]);
          return;
        }
        const stable = mode.endsWith('-stable');
        if (stable) assert.equal((await run()).status,'handed-off');
        else await assert.rejects(run(),{code:'TARGET_BASIS_CHANGED'});
        const early = mode.endsWith('-target-created') || mode.endsWith('-accepted') || mode.endsWith('-local-hold');
        if (early) {
          assert.deepEqual(effects,mode.endsWith('-accepted') ? ['thread/start','turn/start'] : ['thread/start']);
          assert.equal(read().state.writer,'source');
        } else {
          assert.deepEqual(effects,['thread/start','turn/start','turn/start','thread/unsubscribe']);
          assert.equal(read().state.writer,'target');
          assert.equal(read().state.subscriptionRelease.observed,true);
          assert.equal(read().state.phase,stable ? 'source-subscription-released' : 'reconciliation-required');
          assert.equal(pages,4);
        }
        return;
      }
      const unknown = mode==='empty-unknown-intake';
      const denied = intake ? 'accepted' : 'target-created';
      const owner = mode.startsWith('empty-page-unowned-') ? undefined : completedSource;
      await assert.rejects(core.handoff(plan, {transport:{...connection.transport,receiverGuard:connection.receiverGuard},
        recorder:initial,verify:stage=>({...verify(stage),decision:!unknown && stage===denied?'hold':'allow'})},owner),
        unknown ? {code:'INVALID_NATIVE_RECEIPT'} : failedIntake ? {code:'TARGET_TURN_UNSUCCESSFUL'}
          : {code:'VERIFICATION_DENIED',stage:denied});
      recovering = true;
      if (mode.endsWith('-before-read')) pauseTarget();
      const before=read();
      const readTransport = mode==='empty-new-page-foreign' ? {...reader.connection.transport,
        ownedReceiverGuard:connection.transport.ownedReceiverGuard} : reader.connection.transport;
      const recoveryRecorder = {...recorder, readScope(...args) {
        const receipt = recorder.readScope(...args);
        if (mode.endsWith('-readback')) pauseTarget();
        return receipt;
      }, settleFailedTransfer(...args) {
        if (mode.endsWith('-at-commit')) pauseTarget();
        const committed = recorder.settleFailedTransfer(...args);
        if (mode.endsWith('-after-commit')) pauseTarget();
        return committed;
      }};
      const resolve = () => core.reconcileFailedTransfer({...refs,transferId,deadlineMs,
        expectedRevision:before.revision,expectedLease:before.lease},{transport:recoveryTransport(readTransport),recorder:recoveryRecorder,completedSource:owner,
        verify(stage,facts) {
          reviews++;
          assert.deepEqual(facts.targetRead.thread.turns,turns);
          if (mode.endsWith('-pause')) pauseTarget();
          if (mode.endsWith('-peer')) reader.send({method:'thread/queue/changed',params:{threadId:'other'}});
          if (mode==='empty-source') valid=false;
          return {...verify(stage),pendingEffectsReconciled:true,priorAttemptEvidenceRef:'quiesced',
            effectsEvidenceRef:'no-write',sourceRecoveryEvidenceRef:'retained',targetEvidenceRef:intake?'intake-only':'no-intake'};
        }});
      if (unknown) {
        assert.equal(before.state.pendingEffect.method,'turn/start');
        await assert.rejects(resolve(),{code:'FAILED_TRANSFER_UNRESOLVED'});
        assert.deepEqual(read(),before);
        assert.equal(reviews,0);
        assert.deepEqual(effects,['thread/start','turn/start']);
        return;
      }
      if (mismatch) {
        await assert.rejects(resolve(),{code:'TARGET_BASIS_CHANGED'});
        assert.deepEqual(read(),before);
        assert.equal(reviews,0);
        assert.deepEqual(effects,['thread/start','turn/start']);
        return;
      }
      const duringCommit = mode.endsWith('-after-commit') || mode.endsWith('-readback');
      if (mode.endsWith('-stable') || mode.endsWith('-peer') || mode==='empty-new-history' || duringCommit) {
        if (duringCommit) {
          await assert.rejects(resolve(),error=>error.code==='TARGET_BASIS_CHANGED' &&
            error.details.recordedPhase==='failed-source-reconciled' && error.details.recorderRevision===read().revision);
        } else {
          const result = await resolve();
          assert.equal(result.status,'failed-transfer-reconciled');
          assert.equal(result.continuationAllowed,false);
        }
        assert.equal(recorder.readScope(refs.scopeRef).activeTransferId,null);
        assert.equal(recorder.readScope(refs.scopeRef).writerThreadId,'source');
        assert.equal(pages,4);
        assert.equal(reviews,1);
        const after=read();
        assert.equal(after.settled,true);
        await assert.rejects(resolve(),{code:'RECOVERY_SNAPSHOT_CHANGED'});
        assert.deepEqual(read(),after);
        assert.equal(reviews,1);
      } else {
        await assert.rejects(resolve(),error=>mode.endsWith('-at-commit')
          ? error.code==='RECORDER_COMMIT_UNKNOWN' : mode==='empty-new-page-foreign'
            ? error.code==='INVALID_INPUT' : ['RECOVERY_NATIVE_MISMATCH','RECONCILIATION_HELD',
            'OWNER_BASIS_CHANGED','TARGET_BASIS_CHANGED'].includes(error.code));
        assert.deepEqual(read(),before);
        assert.equal(recorder.readScope(refs.scopeRef).activeTransferId,transferId);
        const early = mode.endsWith('-before-read') || mode.endsWith('-first-pass') || mode.endsWith('-foreign');
        assert.equal(reviews,early || ['empty-fork','empty-new-reader','empty-mixed'].includes(mode)?0:1);
      }
      assert.deepEqual(effects,intake ? ['thread/start','turn/start'] : ['thread/start']);
      if (local || combined) assert.ok(localChecks > 0);
      return;
    } finally {
      if (reader!==original) reader.connection.close();
      connection.close();
    }
  }
  if (tipFault || startFault || mode==='paged-failed' || mode==='failed-before-transfer' ||
      mode==='failed-source-missing' || pause?.[2]==='failed-source-reconciled') {
    await assert.rejects(core.handoff(plan, {transport,recorder:initial,
      verify:(stage,facts)=>({...verify(stage,facts),decision:stage==='accepted'?'hold':'allow'})},completedSource),
      {code:tipFault?(tipCase[1]==='read'?'NATIVE_READ_FAILED':'OWNER_BASIS_CHANGED'):startFault || 'VERIFICATION_DENIED'});
    const before = read();
    const resolve = sha => core.reconcileFailedTransfer({...refs,transferId,deadlineMs,
      expectedRevision:before.revision,expectedLease:before.lease}, {transport,recorder,completedSource,
      verify:(stage,facts)=>({...verify(stage,facts),pendingInputSha256:sha,pendingEffectsReconciled:true,
        priorAttemptEvidenceRef:'quiesced',effectsEvidenceRef:'no-write',sourceRecoveryEvidenceRef:'retained',
        targetEvidenceRef:tipFault?'no-target-start':'intake-only'})});
    if (startFault || tipFault) {
      assert.equal(before.state.target,null);
      assert.equal(before.state.writer,'source');
      assert.equal(recorder.readScope(refs.scopeRef).activeTransferId,transferId);
      assert.equal(starts,startFault?1:0);
      assert.deepEqual(sent,[]);
      if (startFault) {
        if (mode==='tip-start-malformed') assert.equal(before.state.pendingEffect,null);
        else assert.equal(before.state.pendingEffect.method,'thread/start');
        await assert.rejects(resolve(pendingInputSha256),{code:'FAILED_TRANSFER_UNRESOLVED'});
        assert.deepEqual(read(),before);
        assert.equal(recorder.readScope(refs.scopeRef).activeTransferId,transferId);
        assert.equal(starts,1);
        return;
      }
      assert.equal(before.state.failure.stage,tipFault+':source-tip');
      assert.equal(before.state.pendingEffect,null);
    }
    if (mode==='failed-source-missing') {
      sourceTurns.length=0;
      await assert.rejects(resolve(pendingInputSha256),{code:'RECOVERY_NATIVE_MISMATCH'});
      assert.deepEqual(read(),before);
      return;
    }
    await assert.rejects(resolve('stale'), {code:'VERIFICATION_DENIED'});
    assert.deepEqual(read(),before);
    if (pause) return expectHeld(()=>resolve(pendingInputSha256),0,[plan.handoffText]);
    const resolved = await resolve(pendingInputSha256);
    if (paged) assert(sourcePages>=4 && (tipFault ? targetPages===0 : targetPages>=4));
    assert.equal(read().settled,true);
    assert.equal(read().state.writer,'source');
    assert.equal(releases,0);
    if (tipFault) {
      assert.equal(resolved.status,'failed-transfer-reconciled');
      assert.equal(recorder.readScope(refs.scopeRef).activeTransferId,null);
      assert.equal(recorder.readScope(refs.scopeRef).writerThreadId,'source');
      assert.equal(starts,0);
      assert.deepEqual(sent,[]);
      return;
    }
    assert.deepEqual(sent,[plan.handoffText]);
    const restoreSource = sha => restoreCodexSourceSession({scopeRef:refs.scopeRef,recorder,
      connection:{transport:{...transport,connectionId:'new-source-owner'},
        receiverGuard(){return ()=>{}},
        receiveTurnActivity(){throw Error('unused')},respondRequest(){throw Error('unused')},
        replyContext(){throw Error('unused')},proposalChannel(){throw Error('unused')}},
      planResolver(){throw Error('unused')},ownerRequest(){throw Error('unused')},current(){throw Error('unused')},
      verify(stage, facts) {
        assert.equal(facts.record,null);
        assert.deepEqual(facts.ownerDecision,ownerDecision);
        return {...verify(stage,facts),pendingInputSha256:sha,sourceOriginVerified:true,sourceOriginEvidenceRef:'creation',
          pendingEffectsReconciled:true,restorationAuthorized:true,resumeInitializationSafe:true,
          nativeToolEvidenceRef:'source-tools',continuityToolsRestored:true,historyRetained:true};
      }}, {...resolved.restore,deadlineMs,
        resume:{cwd:'/fixture',sandbox:'read-only',approvalPolicy:'never',model:'fixture-model',modelProvider:'fixture',effort:'high'}});
    await assert.rejects(()=>restoreSource('stale'),{code:'RESTORE_PREPARE_DENIED'});
    assert.equal(resumes,0);
    await restoreSource(pendingInputSha256);
    assert.equal(resumes,1);
    assert.deepEqual(sent,[plan.handoffText]);
    return;
  }
  await assert.rejects(core.handoff(plan, {transport,recorder:initial,verify}, completedSource),
    {code:'NATIVE_EFFECT_UNKNOWN'});
  const first = read();
  const expected = [plan.handoffText,plan.continuation.input];
  assert.deepEqual(sent,expected);
  if (['erase-owner','replace-owner','retarget','undo-writer'].includes(mode)) {
    const state = structuredClone(first.state);
    if (mode==='erase-owner') delete state.ownerDecision;
    else if (mode==='retarget') state.target.threadId='replacement';
    else if (mode==='undo-writer') { state.writer='source'; state.writerThreadId='source'; }
    else state.ownerDecision.turnId = 'other';
    assert.throws(()=>recorder.compareAndSet(transferId,first.revision,state,first.lease),
      {code:'CAS_CONFLICT'});
    assert.deepEqual(read(),first);
    return;
  }
  const recovery = {transport,recorder,verify,
    ...(mode==='no-guard' ? {} : {completedSource:mode==='foreign-owner'
      ? {...completedSource,ownerDecision:{...ownerDecision,turnId:'other'}} : completedSource})};
  const reconcile = snapshot => core.reconcileContinuation({...refs,transferId,deadlineMs,receipt},
    snapshot ? {...recovery,recorder:{read:()=>snapshot,compareAndSet(){assert.fail('unexpected write')}}} : recovery);
  if (['no-guard','foreign-owner','continuation-reconcile'].includes(mode)) {
    await assert.rejects(reconcile, err => ['OWNER_BASIS_CHANGED','VERIFICATION_DENIED'].includes(err.code));
    assert.deepEqual(read(),first);
    return;
  }
  function changeFirstInstruction() {
    sourceTurns[0].items[0].content[0].text='Only correct the time. Do not send yet.';
  }
  if (earlier==='reconcile') {
    changeFirstInstruction();
    await assert.rejects(reconcile,{code:'RECOVERY_NATIVE_MISMATCH'});
    assert.deepEqual(read(),first);
    assert.equal(releases,0);
    return;
  }
  if (mode==='paged-changed') {
    await assert.rejects(reconcile, {code:'RECOVERY_NATIVE_MISMATCH'});
    assert.deepEqual(read(),first);
    assert.equal(releases,0);
    return;
  }
  if (mode==='continuation-source-moved') {
    sourceTurns.push({id:'later',status:'completed'});
    await assert.rejects(reconcile, {code:'RECOVERY_NATIVE_MISMATCH'});
    assert.deepEqual(read(),first);
    return;
  }
  if (pause?.[2]==='continuation-reconciled') return expectHeld(reconcile,0,expected);
  if (receipt) {
    if (mode==='tip-pinned') {
      for (const key of ['sourceTipDigest','sourceHistoryDigest','receiverHistory']) {
        assert(Object.hasOwn(first.state,key));
        for (const remove of [false,true]) {
          const damaged = structuredClone(first.state);
          if (remove) delete damaged[key];
          else if (key==='receiverHistory') damaged[key].digest='0'.repeat(64);
          else damaged[key]='0'.repeat(64);
          assert.throws(()=>recorder.compareAndSet(transferId,first.revision,damaged,first.lease),
            {code:'CAS_CONFLICT'});
          assert.deepEqual(read(),first);
        }
      }
      const damaged = structuredClone(first), before = requests;
      damaged.state.sourceTipDigest = null;
      await assert.rejects(reconcile(damaged),{code:'RECOVERY_EVIDENCE_CONFLICT'});
      assert.equal(requests,before);
      assert.deepEqual(read(),first);
    }
    const result = await reconcile();
    const saved = read(), before = requests;
    assert.equal(result.status,'continuation-reconciled');
    assert.match(saved.state.reconciliation.sourceTipDigest,/^[a-f0-9]{64}$/);
    assert.deepEqual(await reconcile(),{...result,status:'already-reconciled',currentNativeStateChecked:false});
    if (mode==='double-loss' || mode==='tip-pinned') {
      const pinned = mode==='tip-pinned';
      assert.equal(Object.hasOwn(saved.state,'sourceTipDigest'),pinned);
      const replay = digest => {
        const copy = structuredClone(saved);
        if (digest===undefined) delete copy.state.reconciliation.sourceTipDigest;
        else copy.state.reconciliation.sourceTipDigest=digest;
        return reconcile(copy);
      };
      for (const digest of [null,'invalid',['0'.repeat(64)]])
        await assert.rejects(replay(digest),{code:'RECOVERY_EVIDENCE_CONFLICT'});
      if (pinned) {
        for (const alt of [undefined, null, '0'.repeat(64)]) {
          const copy = structuredClone(saved);
          if (alt===undefined) delete copy.state.reconciliation.sourceHistoryDigest;
          else copy.state.reconciliation.sourceHistoryDigest=alt;
          await assert.rejects(reconcile(copy),{code:'RECOVERY_EVIDENCE_CONFLICT'});
        }
        await assert.rejects(replay('0'.repeat(64)),{code:'RECOVERY_EVIDENCE_CONFLICT'});
        await assert.rejects(replay(),{code:'RECOVERY_EVIDENCE_CONFLICT'});
      } else assert.equal((await replay()).status,'already-reconciled');
    }
    assert.equal(requests,before);
    assert.deepEqual(read(),saved);
  }
  const finish = () => {
    const {revision,lease,state} = read();
    return core.finalizeReconciledHandoff({...refs,transferId,deadlineMs,
      expectedRevision:revision,expectedLease:lease,receiptDigest:state.reconciliation?.receiptDigest??null,
      releaseKind:recovery.transport===transport?'native-unsubscribe':'prior-controller-closed'},recovery);
  };
  if (earlier==='release') {
    changeFirstInstruction();
    await assert.rejects(finish,{code:'FINALIZATION_NATIVE_MISMATCH'});
    assert.equal(releases,0);
    return;
  }
  if (mode==='source-interrupted' || mode==='source-duplicated') {
    if (mode==='source-interrupted') sourceTurns[0].status='interrupted';
    else sourceTurns.push({...sourceTurns[0]});
    await assert.rejects(finish, {code:'FINALIZATION_NATIVE_MISMATCH'});
    assert.equal(releases,0);
    return;
  }
  if (['reconciled-release','late-change','changed-at-commit'].includes(mode)) {
    await assert.rejects(finish, err=>['VERIFICATION_DENIED','OWNER_BASIS_CHANGED'].includes(err.code));
    assert.equal(releases,0);
    assert.equal(read().state.phase,'continuation-reconciled');
    return;
  }
  if (mode==='reconciled-release-observed') {
    await assert.rejects(finish,{code:'VERIFICATION_DENIED'});
    assert.equal(read().state.phase,'release-observed');
    assert.equal(releases,1);
    return;
  }
  if (pause?.[2]==='release-authorized') return expectHeld(finish,0,expected);
  if (edit) {
    await assert.rejects(finish,{code:'FINALIZATION_NATIVE_MISMATCH'});
    const held = read();
    assert.equal(held.lease.writerThreadId,'target');
    assert.equal(held.state.sourceRecovery,'retained');
    assert.equal(held.state.phase,'release-authorized');
    await assert.rejects(finish,{code:'FINALIZATION_NATIVE_MISMATCH'});
    assert.deepEqual(read(),held);
    assert.equal(releases,0);
    assert.deepEqual(sent,expected);
    return;
  }
  if (receipt && mode!=='observed-again') await assert.rejects(finish, {code:'NATIVE_EFFECT_UNKNOWN'});
  const pending = read();
  if (mode!=='observed-again') assert.equal(pending.state.phase,'release-authorized');
  if (mode==='reconciled-release-recover') {
    await assert.rejects(finish, {code:'VERIFICATION_DENIED'});
    assert.deepEqual(read(),pending);
    return;
  }
  if (['new-controller','same-recovery-controller'].includes(mode))
    recovery.transport = {...transport,connectionId:'second'};
  if (pause) return expectHeld(finish,1,expected);
  const result = await finish();
  assert.equal(result.status,'finalized');
  if (paged) assert(sourcePages>=4 && targetPages>=8);
  const {state,revision,lease} = read();
  assert.equal(state.subscriptionRelease.nativeStatus,recovery.transport!==transport ? null :
    mode==='not-loaded' ? 'notLoaded' : ['confirmed','observed-again'].includes(mode)?'unsubscribed':'notSubscribed');
  assert.equal(releases,1);
  assert.deepEqual(sent,expected);
  assert.throws(()=>recorder.settle(transferId,revision,lease),{code:'OWNER_REVIEW_REQUIRED'});
  const review = {ownerDecision,...refs,connectionId:recovery.transport.connectionId,writerThreadId:'target',
    sourceRef:'fixture:adopt-target',releaseEvidenceRef:'observed-source-release',
    writerFenceEvidenceRef:'verified-previous-writer-effects-and-fence',pendingInputSha256};
  if (mode==='no-pending') review.pendingInputSha256 = null;
  const settle = current => recorder.settleOwnerTransfer(transferId,revision,lease,current,
    () => { guardCalls++; completedSource.assertCurrent(); });
  for (const change of [{pendingInputSha256:'wrong'}, {releaseEvidenceRef:'other'},
                         {writerFenceEvidenceRef:''}, {connectionId:'unrelated'}]) {
    assert.throws(()=>settle({...review,...change}),{code:'OWNER_REVIEW_REQUIRED'});
  }
  valid=false;
  assert.throws(()=>settle(review),/stale basis/);
  valid=true;
  assert.equal(read().revision,revision);
  const settled = settle(review);
  assert.deepEqual(read().state.ownerSettlement,{sourceRef:review.sourceRef,releaseEvidenceRef:review.releaseEvidenceRef,
    writerFenceEvidenceRef:review.writerFenceEvidenceRef});
  assert.equal(guardCalls,2);
  assert.equal(read().settled,true);
  assert.equal(settled.scope.writerThreadId,'target');
  assert.notEqual(settled.scope.token,lease.token);
  const connection = {transport:{...transport,connectionId:mode==='same-recovery-controller'?'second':'restored'},
    receiverGuard(){return ()=>{}},
    async receiveTurnActivity(threadId,turnId) {
      return {type:'terminal', terminal:await transport.waitTerminal(threadId,turnId)};
    }, respondRequest(){throw Error('unused')},replyContext(){throw Error('unused')},proposalChannel(){throw Error('unused')}};
  const relabeled = ['relabel-source','unavailable-history'].includes(mode);
  const restoreRecorder={...recorder};
  if (mode==='unavailable-history') delete restoreRecorder.readScopeTransfer;
  const restore = () => restoreCodexSourceSession({connection,recorder:restoreRecorder,scopeRef:refs.scopeRef,
    planResolver(){throw Error('unused')},ownerRequest(){throw Error('unused')},current(){throw Error('unused')},
    verify(stage, facts) {
      if (relabeled) return {...verify(stage,facts),sourceOriginVerified:true,
        sourceOriginEvidenceRef:'unrelated',pendingInputSha256:'stale',pendingEffectsReconciled:true,
        restorationAuthorized:true,resumeInitializationSafe:true,nativeToolEvidenceRef:'observed-tools',
        continuityToolsRestored:true,historyRetained:true};
      assert.deepEqual(facts.record.state.ownerDecision, ownerDecision);
      return {...verify(stage, facts),pendingEffectsReconciled:true,restorationAuthorized:true,
        resumeInitializationSafe:true,nativeToolEvidenceRef:'observed-tools',continuityToolsRestored:true,historyRetained:true};
    }}, {...(relabeled?{source:{threadId:'target',connectionId:'original',
      authorityRef:refs.authorityRef,stateRef:refs.stateRef}}:{transferId}),expectedScope:settled.scope,deadlineMs,
      resume:{cwd:'/fixture',sandbox:'read-only',approvalPolicy:'never',model:'fixture-model',modelProvider:'fixture',effort:'high'}});
  if (mode==='same-recovery-controller' || relabeled) {
    await assert.rejects(restore,{code:'RESTORE_PRECONDITION_FAILED'});
    assert.equal(resumes,0);
    assert.deepEqual(recorder.readScope(refs.scopeRef),settled.scope);
  } else if (mode.startsWith('restore-')) {
    await assert.rejects(restore,{code:mode==='restore-prepare'?'RESTORE_PREPARE_DENIED':'RESTORE_POSTCHECK_DENIED'});
    assert.equal(resumes,mode==='restore-prepare'?0:1);
  } else {
    const session = await restore();
    await session.run({input:'Verify the draft. Do not send.',deadlineMs});
    assert.equal(resumes,1);
    expected.push('Verify the draft. Do not send.');
  }
  assert.equal(releases,1);
  assert.deepEqual(sent,expected);
}

(async()=>{
  for (const mode of process.argv.slice(3)) {
    const path = join(process.argv[2], mode+'.sqlite');
    let recorder = openCarrierRecorder({path, create:true});
    try {
      await scenario(mode, recorder);
      if (mode.startsWith('empty-') && !mode.endsWith('-override')) {
        const record = recorder.read('transfer','scope'), scope = recorder.readScope('scope');
        recorder.close();
        recorder = openCarrierRecorder({path});
        assert.deepEqual(recorder.read('transfer','scope'), record);
        assert.deepEqual(recorder.readScope('scope'), scope);
      }
      console.log(mode);
    }
    catch (e) { console.error(mode,e); process.exitCode=1; }
    finally { recorder.close(); }
  }
})();
