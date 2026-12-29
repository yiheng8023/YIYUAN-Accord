'use strict';
// Fixed host records each dispatched turn independently of our SQLite ledger.
// No actual host, account, user conversation or quota is used.
const assert = require('node:assert/strict');
const {join} = require('node:path');
const {createHash} = require('node:crypto');
const {openCarrierRecorder} = require('../../runtime/carrier-recorder.cjs');
const {restoreCodexSourceSession} = require('../../runtime/codex-session.cjs');
const {CONTEXT_OBSERVATION_TOOL} = require('../../runtime/codex-connection.cjs');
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
  const paged = mode.startsWith('paged-');
  let sourcePages = 0, targetPages = 0;
  const native = (id, includeTurns) => ({id, ephemeral:false, status:{type:'idle'},
    ...(paged ? {historyMode:'paginated'} : {}),
    ...(includeTurns ? {turns:structuredClone(id==='target'?turns:sourceTurns)} : {})});
  const transport = {...binding, paginatedHistory:paged, async request(method, params) {
    if (paged && method==='thread/turns/list') {
      const target = params.threadId==='target';
      const index = Number(params.cursor||0);
      if (target) targetPages++; else sourcePages++;
      const rows=target?turns:sourceTurns;
      const data=rows.slice(index,index+1).map(t=>({items:[],itemsView:'full',...structuredClone(t)}));
      if (mode==='paged-changed' && targetPages===3) data[0].items[0].content[0].text='late edit';
      return {data,nextCursor:index+1<rows.length?String(index+1):null};
    }
    if (paged && method==='thread/read') assert(!params.includeTurns);
    if (method==='thread/start') return {thread:native('target')};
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
      ...(mode==='no-pending' ? {pendingInputSha256:null} : mode===stage ? {} : {pendingInputSha256})};
  };
  if (mode==='paged-failed' || mode==='failed-before-transfer' || mode==='failed-source-missing' || pause?.[2]==='failed-source-reconciled') {
    await assert.rejects(core.handoff(plan, {transport,recorder:initial,
      verify:(stage,facts)=>({...verify(stage,facts),decision:stage==='accepted'?'hold':'allow'})},completedSource),
      {code:'VERIFICATION_DENIED'});
    const before = read();
    const resolve = sha => core.reconcileFailedTransfer({...refs,transferId,deadlineMs,
      expectedRevision:before.revision,expectedLease:before.lease}, {transport,recorder,completedSource,
      verify:(stage,facts)=>({...verify(stage,facts),pendingInputSha256:sha,pendingEffectsReconciled:true,
        priorAttemptEvidenceRef:'quiesced',effectsEvidenceRef:'no-write',sourceRecoveryEvidenceRef:'retained',
        targetEvidenceRef:'intake-only'})});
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
    if (paged) assert(sourcePages>=4 && targetPages>=4);
    assert.equal(read().settled,true);
    assert.equal(read().state.writer,'source');
    assert.equal(releases,0);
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
  const reconcile = () => core.reconcileContinuation({...refs,transferId,deadlineMs,receipt},recovery);
  if (['no-guard','foreign-owner','continuation-reconcile'].includes(mode)) {
    await assert.rejects(reconcile, err => ['OWNER_BASIS_CHANGED','VERIFICATION_DENIED'].includes(err.code));
    assert.deepEqual(read(),first);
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
  if (receipt) await reconcile();
  const finish = () => {
    const {revision,lease,state} = read();
    return core.finalizeReconciledHandoff({...refs,transferId,deadlineMs,
      expectedRevision:revision,expectedLease:lease,receiptDigest:state.reconciliation?.receiptDigest??null,
      releaseKind:recovery.transport===transport?'native-unsubscribe':'prior-controller-closed'},recovery);
  };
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
    const recorder = openCarrierRecorder({path:join(process.argv[2], mode+'.sqlite'), create:true});
    try { await scenario(mode, recorder); console.log(mode); }
    catch (e) { console.error(mode,e); process.exitCode=1; }
    finally { recorder.close(); }
  }
})();
