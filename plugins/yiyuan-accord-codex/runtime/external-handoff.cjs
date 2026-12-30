'use strict';

// Cooperative transfer from a host-owned MCP source to one caller-owned native
// target. The source is never impersonated on the target's App Server connection.
// Metadata/current/verification callbacks are trusted integration boundaries, not
// model-selected authority. No daemon, retry, GUI control or shutdown-survival claim.
const crypto = require('node:crypto');
const path = require('node:path');
const {performance} = require('node:perf_hooks');
const {spawn, spawnSync} = require('node:child_process');
const {EventEmitter} = require('node:events');
const {StringDecoder} = require('node:string_decoder');
const {createOwnedAppServerConnection} = require('./codex-connection.cjs');
const {readRecoveryThread, receiverHistoryDigest, receiverItemDigest, consistentTurn, matchesTurnStart} = require('./carrier-handoff.cjs');
const {workspaceWriteResumeParams} = require('./carrier-recorder.cjs');
const copy = value => JSON.parse(JSON.stringify(value));
const digest = value => crypto.createHash('sha256').update(JSON.stringify(value)).digest('hex');
const text = value => typeof value === 'string' && value.trim() && value.length <= 1024 * 1024;
function inputDigest(input) {
  if (!Array.isArray(input) || !input.length) return null;
  const normalized = [];
  for (const item of input) {
    if (item?.type === 'text' && typeof item.text === 'string' &&
        Object.keys(item).every(key => ['type', 'text', 'text_elements', 'textElements'].includes(key)) &&
        ['text_elements', 'textElements'].every(key => !Object.hasOwn(item, key) ||
          (Array.isArray(item[key]) && item[key].length === 0))) {
      normalized.push({type: 'text', text: item.text});
    } else if (item?.type === 'skill' && text(item.name) && text(item.path) &&
        Object.keys(item).every(key => ['type', 'name', 'path'].includes(key))) {
      normalized.push({type: 'skill', name: item.name, path: item.path});
    } else return null;
  }
  return digest(normalized);
}
const samePath = (a, b) => typeof a === 'string' && typeof b === 'string' &&
  (process.platform === 'win32' ? path.resolve(a).toLowerCase() === path.resolve(b).toLowerCase() : path.resolve(a) === path.resolve(b));
function reject(code) { throw Object.assign(new Error(code), {code}); }
function checkStartSignal(signal) {
  if (signal?.aborted) reject(typeof signal.reason?.code === 'string' ? signal.reason.code : 'CANCELLED');
}
function remaining(deadline) { const value = deadline - performance.now(); if (value <= 0) reject('DEADLINE_EXCEEDED'); return value; }
async function bounded(callback, deadline) {
  const wait = remaining(deadline);
  let timer;
  try { return await Promise.race([Promise.resolve().then(() => { remaining(deadline); return callback(); }), new Promise((_, no) => {
    timer = setTimeout(() => no(Object.assign(new Error('DEADLINE_EXCEEDED'), {code: 'DEADLINE_EXCEEDED'})), wait);
  })]); } finally { clearTimeout(timer); }
}
function sourceIdentity(value) {
  if (!value || value.kind !== 'codex-mcp-request-metadata' ||
      !['threadId', 'sessionTreeId', 'turnId', 'callId'].every(key => text(value[key]))) reject('SOURCE_IDENTITY_REQUIRED');
  if (value.threadId !== value.sessionTreeId) reject('SOURCE_SHARED_PARENT_IDENTITY');
  return Object.freeze(copy(value));
}

function createExternalHandoff(options) {
  const source = sourceIdentity(options.source);
  const {recorder, current, verify, nativeFactory, authoritySourceRef, requestedScope} = options;
  if (!recorder || ['bindScope', 'begin', 'read', 'readScope', 'compareAndSet', 'settleExternal'].some(key => typeof recorder[key] !== 'function') ||
      [current, verify, nativeFactory].some(fn => typeof fn !== 'function')) reject('INTERNAL_DEPENDENCIES_REQUIRED');
  if (!text(authoritySourceRef)) reject('SOURCE_AUTHORITY_REFERENCE_REQUIRED');
  if (requestedScope !== undefined && !text(requestedScope)) reject('SOURCE_SCOPE_INVALID');
  let state = {kind: 'external-source-handoff/v1', phase: 'new', source,
    writer: 'source', writerThreadId: source.threadId, pendingEffect: null,
    sourceRecovery: 'retained', nativeClosed: null, turnStarts: 0};
  let plan, basis, deadline, revision = null, lease = null, native = null;
  let busy = false, running = null, cancelled = false, cancelReason = null, closePromise = null;
  let activeTurn = null, recordCertain = true, sequence = 0, stopping = false;
  let deadlineTimer = null, nativeStartPending = false, lateNativeClosed = null;
  let skillPreparationPending = false;
  let reviewedWork = null;
  const startCancellation = new AbortController();
  const seenTurns = new Set();
  const receivedTurns = [];
  let receiver = null;
  function armReceiver(terminal, opening) {
    if (!native?.receiverGuard) return;
    try { receiver = native.receiverGuard(state.target.threadId, terminal, opening); }
    catch { reject('TARGET_BASIS_CHANGED'); }
    if (typeof receiver !== 'function') reject('TARGET_CLOSE_UNVERIFIED');
  }
  function checkReceiver(turn) {
    if (!receiver) return;
    try { receiver(turn); }
    catch { reject('TARGET_BASIS_CHANGED'); }
  }
  async function confirmReceiver() {
    if (!receiver) return;
    const id = state.target.threadId;
    // The enclosing review or dispatch reads the source in full on both
    // sides. Between pages it may reuse an unchanged long-input proof.
    const {thread} = await readRecoveryThread(id, (method, params) =>
      request(method, params, false, {readingHistory: true}), {fresh: !receivedTurns.length});
    if (thread.ephemeral !== false || thread.status?.type !== 'idle') reject('TARGET_NOT_IDLE');
    if (!Array.isArray(thread.turns) || thread.turns.length !== receivedTurns.length ||
        !thread.turns.every((turn, index) => {
          const expected = receivedTurns[index];
          if (!consistentTurn(turn, thread.id) || turn.id !== expected.turnId || turn.status !== 'completed' ||
              (turn.itemsView !== undefined && turn.itemsView !== 'full') || !Array.isArray(turn.items)) return false;
        const inputs = turn.items.filter(item => item?.type === 'userMessage');
        if (inputs.length !== 1 || inputs[0].id !== expected.itemId ||
            inputDigest(inputs[0].content) !== expected.inputSha256) return false;
        // Compare completed native items with the actual reply and effects
        // reviewed by the source, including the first read after the turn.
        const reply = turn.items.filter(item => item?.type === 'agentMessage')
          .map(item => item.text).join('\n');
        if (digest(reply) !== expected.output || turn.items.length !== expected.items.length) return false;
        if (!turn.items.every((item, i) => {
          const event = expected.items[i];
          return item?.type === event.itemType && (event.itemId == null || item.id === event.itemId) &&
            (event.itemSha256 == null || receiverItemDigest(item) === event.itemSha256);
        })) return false;
        const observed = receiverHistoryDigest([turn]);
        if (expected.history && expected.history !== observed) return false;
        expected.history = observed;
        return true;
        })) reject('TARGET_BASIS_CHANGED');
    // The live guard also binds the terminal's own items to this turn.
    // Checking just the item stream would miss a conflicting completion.
    checkReceiver(thread.turns.at(-1));
  }
  const inspect = () => copy({...state, revision, busy, cancelRequested: cancelled,
    nativeStartPending, lateNativeClosed, skillPreparationPending,
    recovery: state.phase === 'held' || state.phase === 'cancelled-held'
      ? 'Inspect original request, target effects and scoped lease; do not replay this operation.' : null});
  function live() { remaining(deadline); if (cancelled) reject('CANCELLED'); }
  function record(delta) {
    if (!recordCertain || revision === null) reject('RECORDER_STATE_UNKNOWN');
    const next = {...state, ...copy(delta)};
    try {
      const receipt = recorder.compareAndSet(plan.transferId, revision, next, lease);
      const seen = recorder.read(plan.transferId, plan.scopeRef);
      if (seen.revision !== receipt.revision || digest(seen.lease) !== digest(receipt.lease) || digest(seen.state) !== digest(next)) reject('RECORDER_READBACK_CHANGED');
      revision = receipt.revision; lease = receipt.lease; state = next;
    } catch (error) { recordCertain = false; throw error; }
  }
  async function guard(stage, {monitor = false, readingHistory = false} = {}) {
    live();
    const observed = copy(await bounded(() => current(stage, {monitor, readingHistory, signal: startCancellation.signal}), deadline));
    live();
    if (!observed || observed.sourceThreadId !== source.threadId || observed.sourceTurnId !== source.turnId) reject('SOURCE_IDENTITY_CHANGED');
    if (observed.inputComplete !== true || observed.recoveryRequired !== false) reject('SOURCE_INPUT_UNAVAILABLE');
    if (observed.paused !== false) reject('SOURCE_PAUSED');
    const q = observed.quiescence;
    if (!q || q.noInFlightEffects !== true || q.noOtherWriters !== true || !text(q.evidenceRef)) reject('SOURCE_NOT_QUIESCENT');
    const selected = Object.fromEntries(['epoch', 'revision', 'authorityRef', 'snapshotRef', 'protectedInputsDigest'].map(key => [key, observed[key]]));
    if (!text(selected.epoch) || !Number.isSafeInteger(selected.revision) || selected.revision < 0 ||
        !text(selected.authorityRef) || !text(selected.snapshotRef) || !/^[a-f0-9]{64}$/.test(selected.protectedInputsDigest)) reject('SOURCE_BASIS_UNAVAILABLE');
    if (basis && digest(selected) !== digest(basis)) reject('SOURCE_BASIS_CHANGED');
    if (!basis) basis = selected;
    if (revision !== null) {
      const scope = recorder.readScope(plan.scopeRef);
      if (scope.activeTransferId !== plan.transferId || scope.writerThreadId !== lease.writerThreadId || scope.token !== lease.token) reject('SCOPE_CHANGED');
    }
    checkReceiver();
    return observed;
  }
  async function review(stage, supplied) {
    await guard('before-' + stage);
    const verdict = copy(await bounded(() => verify(stage, copy(supplied ?? null), inspect()), deadline));
    // The last source and selected-output comparison has to follow all
    // receiver reads. A denial must not trigger another target query.
    const allowed = verdict?.decision === 'allow' && text(verdict.evidenceRef);
    if (allowed && ['write-prepare', 'commit', 'release', 'result'].includes(stage)) await confirmReceiver();
    await guard('after-' + stage);
    if (!allowed) reject('VERIFICATION_DENIED');
    return verdict.evidenceRef;
  }
  async function request(method, params, mutating = false, checks) {
    await guard('before-' + method, checks);
    const intent = mutating ? {kind: 'native-request', sequence: ++sequence, method, params: copy(params), requestRef: null} : null;
    if (intent) record({pendingEffect: intent});
    // A review, a skill lookup, or the intent commit itself can outlive
    // the receiver's previous history. Include the very first intake.
    if (method === 'turn/start' && receiver) {
      try {
        await confirmReceiver();
        await guard('before-turn/start');
      } catch (error) {
        record({pendingEffect: null}); // Never reached the native sender.
        throw error;
      }
    }
    let sentRef = null;
    const response = copy(await bounded(() => native.request(method, copy(params), deadline, intent ? ref => {
      live();
      if (ref?.connectionId !== native.connectionId || ref.hostVersion !== native.hostVersion || ref.method !== method || !text(ref.requestId)) reject('REQUEST_REFERENCE_INVALID');
      checkReceiver();
      options.checkReviewedOutputs?.();
      sentRef = copy(ref); record({pendingEffect: {...intent, requestRef: sentRef},
        ...(method === 'turn/start' ? {turnStarts: state.turnStarts + 1} : {})});
        // The resumed-thread guard takes over from this exact native dispatch.
        if (method === 'turn/start' || method === 'thread/resume') receiver = null;
    } : undefined), deadline));
    if (intent) {
      if (!sentRef) reject('NATIVE_REQUEST_REFERENCE_MISSING');
      // A confirmed native operation is already an effect. Keep the
      // request, reply and any known identity in the same revision even
      // when a subsequent source check vetoes all remaining work.
      const request = {...intent, requestRef: sentRef};
      record({lastNativeReceipt: {method, response, request},
        ...checks?.receiptDetails?.(response, sentRef, request)});
      // A source revision can stop us during the very next await.
      // Bind the target before that check so close still drains its notices.
      if (state.target && (method === 'thread/start' || method === 'thread/resume'))
        armReceiver(null, method);
    }
    // A returned start identifies the pending effect even if the next
    // source check stops the receiver. Bind it before that check.
    if (method === 'turn/start') return response;
    await guard('after-' + method, checks);
    if (intent && state.pendingEffect && !state.pendingEffect.identityUnknown) record({pendingEffect: null});
    return response;
  }
  async function turn(input, purpose, coldBinding = null, supplementBinding = null) {
    const readOnlyIntake = purpose === 'intake' || purpose === 'supplement';
    if (!readOnlyIntake) await prepareSkill();
    const skillInput = purpose === 'first-continuation'
      ? state.preparedSkills?.flatMap(item => item.nativeInput) ?? state.preparedSkill?.nativeInput ?? [] : [];
    const scopeInput = plan.writeScope ? [{type: 'text', text:
      'Bound task write scope. This metadata grants no additional authority. ' +
      (readOnlyIntake ? 'The current intake is read-only. ' : '') +
      'Workspace sandbox capability does not authorize other effects. Preserve immutable inputs and follow the current reviewed delegation.\n' +
      JSON.stringify(plan.writeScope)}] : [];
    const intakeBinding = purpose === 'first-continuation' || (purpose === 'post-release' && reviewedWork)
      ? state.intake.coldBinding : null;
    let writerAssignment = null;
    if (intakeBinding && plan.writeScope && purpose === 'first-continuation') {
      const target = state.target.threadId;
      const {commit, writePrepare} = state.verification ?? {};
      if (state.writer !== 'target' || state.writerThreadId !== target ||
          lease?.writerThreadId !== target || lease.transferId !== plan.transferId ||
          lease.scopeRef !== plan.scopeRef || intakeBinding.scopeRef !== plan.scopeRef ||
          intakeBinding.target?.threadId !== target || state.writePolicy?.sandbox?.type !== 'workspaceWrite' ||
          !Number.isSafeInteger(revision) || revision < 1 || !text(commit) || !text(writePrepare)) {
        reject('TARGET_WRITER_ASSIGNMENT_UNVERIFIED');
      }
      writerAssignment = {kind: 'external-target-writer-assignment/v1', operationId: plan.transferId,
        scopeRef: plan.scopeRef, threadId: target, recorderRevision: revision,
        commitEvidenceRef: commit, writePrepareEvidenceRef: writePrepare};
    }
    const continuation = intakeBinding ? {intakeBindingSha256: digest(intakeBinding),
      intakeReceipt: intakeBinding.receipt, scopeRef: intakeBinding.scopeRef,
      ...(writerAssignment ? {writerAssignment} : {}),
      ...(state.intakeSupplements?.length ? {latestSupplementReceipt: state.intakeSupplements.at(-1).supplementBinding.receipt} : {})} : null;
    const bindingInput = coldBinding ? [{type: 'text', text:
      'Read-only continuity intake. The binding gives the provenance of this delegated task. ' +
      'Use the task context and original sources within the supplied scope. Preserve pauses and unresolved effects. ' +
      'Return the first useful verified result and its source for independent review.\n' + JSON.stringify(coldBinding)}]
      : supplementBinding ? [{type: 'text', text: 'Read-only intake supplement for the same scope. Resolve the identified gap and retain outstanding duties.\n' +
        JSON.stringify(supplementBinding)}]
      : continuation ? [{type: 'text', text: (writerAssignment
        ? 'The recorder confirms the approved assignment of the sole writer to this target. Carry out the authorized work for the outputs in the bound task write scope. '
        : purpose === 'post-release' ? 'Continue the verified assignment after source duty release. '
        : 'Continuation of the reviewed read-only intake. ') +
        'Follow only the authorized scope and preserve outstanding limits.\n' + JSON.stringify(continuation)}] : [];
    const nativeInput = [...copy(skillInput), ...scopeInput, ...bindingInput, {type: 'text', text: input}];
    const expectedInputSha256 = inputDigest(nativeInput);
    if (!expectedInputSha256) reject('TARGET_INPUT_UNSUPPORTED');
    const started = await request('turn/start', {threadId: state.target.threadId,
      input: nativeInput,
      sandboxPolicy: readOnlyIntake ? {type: 'readOnly'} : state.writePolicy?.sandbox || {type: 'readOnly'},
      ...(plan.effort ? {effort: plan.effort} : {})}, true);
    if (!text(started?.turn?.id) || seenTurns.has(started.turn.id)) {
      record({pendingEffect: {...state.lastNativeReceipt.request, identityUnknown: true, purpose}}); reject('TURN_IDENTITY_UNKNOWN');
    }
    seenTurns.add(started.turn.id);
    activeTurn = {threadId: state.target.threadId, turnId: started.turn.id};
    record({phase: purpose + '-running', pendingEffect: {kind: 'native-turn', ...activeTurn, purpose}});
    let result, sourceStop;
    async function checkSource(stage, checks) {
      try { await guard(stage, checks); }
      catch (error) { sourceStop = error; throw error; }
    }
    try {
      await checkSource('after-turn/start');
      result = copy(await bounded(() => native.waitTurn(activeTurn.threadId, activeTurn.turnId, deadline,
        () => checkSource(purpose, {monitor: true})), deadline));
    } catch (error) {
      // A stop can race a terminal buffered even before the start ACK.
      // Inspect only this dispatch on the same connection. Never wait,
      // request history, or renew the authority that just went stale.
      if (!sourceStop || sourceStop !== error) throw error;
      const receipt = native.bufferedTurn?.(activeTurn.threadId, activeTurn.turnId);
      if (!receipt?.terminal) throw error;
      result = copy(receipt);
    }
    const terminal = result?.terminal;
    if (terminal?.method !== 'turn/completed' || terminal.params?.threadId !== activeTurn.threadId ||
        terminal.params?.turn?.id !== activeTurn.turnId) reject('TARGET_TURN_NOT_COMPLETED');
    const {status, items, itemsView} = terminal.params.turn;
    function retainStopped(details = {}) {
      record({stoppedTurn: {...activeTurn, purpose, terminal: status, observation: result},
        pendingEffect: {...state.pendingEffect, terminal: status, effectsUnreviewed: true, ...details}});
      activeTurn = null;
      if (status === 'completed') {
        // Closing must still flag a conflicting terminal. Keep that finding
        // separate from the input, output or source check that stopped us.
        try { armReceiver(terminal); }
        catch (error) { receiver = () => { throw error; }; }
      }
    }
    // A writer may already have changed the target. Preserve the terminal
    // separately without attesting those effects or starting another read.
    if (!readOnlyIntake && !sourceStop) {
      try { await guard('after-' + purpose); } catch (error) { sourceStop = error; }
    }
    if (!matchesTurnStart(started, activeTurn.threadId, activeTurn.turnId, status) ||
        !consistentTurn(terminal.params.turn, activeTurn.threadId)) {
      retainStopped();
      if (sourceStop) throw sourceStop;
      reject('TARGET_BASIS_CHANGED');
    }
    if ((!readOnlyIntake && sourceStop) || status !== 'completed') {
      if (['completed', 'interrupted', 'failed'].includes(status)) retainStopped();
      if (sourceStop) throw sourceStop;
      reject('TARGET_TURN_NOT_COMPLETED');
    }
    if (typeof result.output !== 'string' || Buffer.byteLength(result.output) > 1024 * 1024 ||
        !Array.isArray(result.events) || !result.events.length || result.events.some(event =>
          event.method !== 'item/completed' || event.threadId !== activeTurn.threadId || event.turnId !== activeTurn.turnId)) reject('TARGET_EVIDENCE_UNAVAILABLE');
    const observation = {...activeTurn, output: result.output, events: result.events,
      ...(Array.isArray(items) ? {terminalItems: items.map(receiverItemDigest)} : {}),
      ...(itemsView !== undefined ? {itemsView} : {}),
      terminal: terminal.params.turn.status, observedAfterRelease: state.release?.kind === 'cooperative-duty-release'};
    const received = result.events.filter(event => event.itemType === 'userMessage');
    const inputVerified = received.length === 1 && text(received[0].itemId) && received[0].inputSha256 === expectedInputSha256;
    // Post-release work may deliver a file without a reply. The result reviewer checks the requested effect.
    if (!inputVerified || (purpose !== 'post-release' && !text(result.output))) {
      retainStopped({expectedInputSha256, observedInputs: received});
      reject(inputVerified ? 'TARGET_OUTPUT_UNAVAILABLE' : 'TARGET_INPUT_UNVERIFIED');
    }
    const receipt = {...activeTurn, itemId: received[0].itemId,
      inputSha256: received[0].inputSha256, requestRef: state.lastNativeReceipt.request.requestRef};
    if (coldBinding) observation.coldBinding = {...coldBinding, receipt};
    else if (supplementBinding) observation.supplementBinding = {...supplementBinding, receipt};
    else if (continuation) observation.intakeContinuation = {...continuation, receipt};
    if (purpose === 'post-release') observation.receipt = receipt;
    receivedTurns.push({...receipt, output: digest(result.output), items: result.events});
    activeTurn = null;
    // Retain the verified terminal before checking a concurrent pause.
    // A stopped turn can then be reviewed without another dispatch.
    if (supplementBinding) {
      record({phase: 'awaiting-intake-review', pendingEffect: null, intakeSupplements: [...(state.intakeSupplements || []), observation]});
    } else {
      record({phase: purpose + '-complete', pendingEffect: null, [purpose === 'post-release' ? 'postReleaseTurn' : purpose === 'first-continuation' ? 'firstContinuation' : 'intake']: observation});
    }
    armReceiver(terminal);
    if (sourceStop) throw sourceStop;
    if (readOnlyIntake) await guard('after-' + purpose);
    else checkReceiver();
  }
  async function prepareSkill() {
    const requests = plan.skillRequests ?? plan.skillRequest;
    if (!requests) return;
    if (typeof options.prepareSkill !== 'function') reject('SKILL_PREPARATION_UNAVAILABLE');
    await guard('before-skill-preparation');
    skillPreparationPending = true;
    const prepared = copy(await bounded(async () => {
      try { return await options.prepareSkill(requests); }
      catch (error) {
        state = {...state, skillPreparationFailure: {code: error.code || 'SKILL_PREPARATION_FAILED',
          process: copy(error.processState || null)}};
        throw error;
      } finally { skillPreparationPending = false; }
    }, deadline));
    const batch = Array.isArray(requests);
    const items = batch ? prepared : [prepared];
    if (!Array.isArray(items) || items.length !== (batch ? requests.length : 1)) reject('SKILL_EXECUTION_NOT_ADMITTED');
    for (const item of items) {
      const rows = item?.nativeInput, selected = item?.source;
      if (item?.schema !== 'yiyuan-accord-prepared-skill-input/v1' ||
          selected?.enabled !== true ||
          !Array.isArray(rows) || rows.length !== 2 || rows[0]?.type !== 'text' || !text(rows[0].text) ||
          rows[1]?.type !== 'skill' || rows[1].name !== selected.name || rows[1].path !== selected.path ||
          Object.keys(rows[0]).some(k => !['type', 'text'].includes(k)) ||
          Object.keys(rows[1]).some(k => !['type', 'name', 'path'].includes(k))) reject('SKILL_EXECUTION_NOT_ADMITTED');
    }
    const previous = batch ? state.preparedSkills : state.preparedSkill && [state.preparedSkill];
    const basis = entries => entries.map(({source, nativeInput}) => ({source, nativeInput}));
    if (previous && digest(basis(items)) !== digest(basis(previous))) reject('SKILL_SOURCE_CHANGED');
    await guard('after-skill-preparation');
    if (!previous) state = {...state, [batch ? 'preparedSkills' : 'preparedSkill']: prepared};
  }
  async function closeNative() {
    if (!native) return null;
    if (!closePromise) closePromise = Promise.resolve().then(() => native.close(receiver));
    const closure = copy(await closePromise);
    // Cancellation can begin closing the reader before the creation
    // receipt arrives. Do not infer a quiet target from that exit.
    if (state.target && native.receiverGuard && closure && !Object.hasOwn(closure, 'receiverCheck'))
      closure.receiverCheck = 'unverified';
    return closure;
  }
  function finishReceiver(closed) {
    if (!receiver) return;
    if (closed?.receiverCheck === 'changed') reject('TARGET_BASIS_CHANGED');
    if (closed?.receiverCheck !== 'unchanged') reject('TARGET_CLOSE_UNVERIFIED');
    receiver = null;
  }
  async function startNative() {
    live();
    const replacing = state.replacementStage === 'intake-closed';
    record({pendingEffect: {kind: 'owned-native-start'}, nativeClosed: null,
      ...(replacing ? {replacementStage: 'starting'} : {})});
    native = await bounded(async () => {
      try {
        live();
        nativeStartPending = true;
        const owned = await nativeFactory({cwd: plan.cwd, deadlineMs: plan.deadlineMs, signal: startCancellation.signal});
        if (stopping || cancelled || performance.now() >= deadline) {
          if (owned && typeof owned.close === 'function') lateNativeClosed = copy(await owned.close());
          reject('NATIVE_START_EXPIRED');
        }
        return owned;
      } catch (error) {
        state = {...state, nativeStartFailure: {code: error.code || 'NATIVE_START_FAILED',
          priorFailure: copy(error.startupFailure || null), process: copy(error.processState || null)}};
        throw error;
      } finally { nativeStartPending = false; }
    }, deadline);
    if (!native || !text(native.connectionId) || !text(native.hostVersion) || ['request', 'waitTurn', 'close'].some(key => typeof native[key] !== 'function')) reject('NATIVE_OWNER_INVALID');
    // Persist the actual peer before checking for a correction that arrived
    // during startup. No request to this peer is authorized by this record.
    record({connection: {connectionId: native.connectionId, hostVersion: native.hostVersion},
      ...(replacing ? {replacementStage: 'connected'} : {}), pendingEffect: null});
    if (replacing) armReceiver(null, 'replacement-prepare');
    await guard('native-started');
  }
  async function prepareWritePolicy(revisionInput) {
    if (plan.sandbox !== 'workspace-write') return;
    const evidenceRef = await review('write-prepare', {writeScope: plan.writeScope,
      ...(revisionInput ? {revisedWork: revisionInput} : {}),
      claimLimit: 'Review current task authorization, output baselines, immutable inputs and single writer before any permission transition. Native policy is checked separately after cold resume.'});
    record({phase: 'write-policy-transition', pendingEffect: {kind: 'owned-native-close'}});
    const closed = await closeNative(), priorConnection = state.connection;
    record({nativeClosed: closed});
    if (closed?.closed !== true || closed.primaryProcessClosed !== true || closed.exitObserved !== true || closed.closeObserved !== true ||
        closed.exitCode !== 0 || closed.forced !== false || closed.signal !== null) reject('NATIVE_CLOSE_UNVERIFIED');
    record({priorNative: {connection: priorConnection, closure: closed, intakeReceipt: state.lastNativeReceipt}, pendingEffect: null,
      replacementStage: 'intake-closed', verification: {...state.verification, writePrepare: evidenceRef}});
    live(); // Preserve the old closure; do not spawn its replacement after cancellation.
    finishReceiver(closed);
    // Closing the old peer can outlive a source revision or pause. Keep
    // its closure available until the replacement is still warranted.
    await guard('before-replacement');
    native = null; closePromise = null;
    await startNative();
    if (native.hostVersion !== priorConnection.hostVersion || native.connectionId === priorConnection.connectionId) reject('NATIVE_REPLACEMENT_MISMATCH');
    const requirements = await request('configRequirements/read', {});
    if (!requirements || !Object.hasOwn(requirements, 'requirements') ||
        requirements.requirements !== null && (typeof requirements.requirements !== 'object' || Array.isArray(requirements.requirements))) reject('NATIVE_REQUIREMENTS_UNAVAILABLE');
    const limits = requirements.requirements;
    if (limits?.allowedSandboxModes != null && (!Array.isArray(limits.allowedSandboxModes) || !limits.allowedSandboxModes.includes('workspace-write')) ||
        limits?.allowedApprovalPolicies != null && (!Array.isArray(limits.allowedApprovalPolicies) || !limits.allowedApprovalPolicies.includes('never'))) reject('NATIVE_REQUIREMENTS_DENIED');
    const resumed = await request('thread/resume', workspaceWriteResumeParams(state.target.threadId), true, {
      receiptDetails: (reply, resumeRequest) => ({pendingEffect: null, writePolicy: {
        sandbox: reply?.sandbox || null, cwd: reply?.cwd || null, approvalPolicy: reply?.approvalPolicy || null,
        requirements: limits === null ? null : Object.fromEntries(['allowedSandboxModes', 'allowedApprovalPolicies',
          'allowedPermissionProfiles', 'defaultPermissions', 'network'].filter(k => Object.hasOwn(limits, k)).map(k => [k, limits[k]])),
        requirementsSha256: digest(requirements), resumeRequest}}),
    });
    const sandbox = resumed?.sandbox;
    if (resumed?.thread?.id !== state.target.threadId || resumed.thread.ephemeral !== false ||
        !path.isAbsolute(resumed.cwd || '') || !samePath(resumed.cwd, plan.cwd) || resumed.model !== plan.model || resumed.approvalPolicy !== 'never' ||
        sandbox?.type !== 'workspaceWrite' || sandbox.networkAccess !== false ||
        sandbox.excludeSlashTmp !== true || sandbox.excludeTmpdirEnvVar !== true ||
        !Array.isArray(sandbox.writableRoots) || sandbox.writableRoots.some(root => typeof root !== 'string' || !path.isAbsolute(root) || !samePath(root, plan.cwd)) ||
        Object.keys(sandbox).some(k => !['type', 'writableRoots', 'networkAccess', 'excludeSlashTmp', 'excludeTmpdirEnvVar'].includes(k))) reject('NATIVE_WRITE_POLICY_UNVERIFIED');
  }
  async function hold(error) {
    stopping = true;
    startCancellation.abort(error);
    clearTimeout(deadlineTimer);
    let closure = null, closureError = null;
    try { closure = await closeNative(); } catch (e) { closureError = e.code || 'NATIVE_CLOSE_UNVERIFIED'; }
    // Concurrent stops can resume from the same close.
    if (state.phase === 'cancelled-held') return;
    const failed = {phase: cancelled ? 'cancelled-held' : 'held',
      failure: state.failure || {code: error.code || 'EXTERNAL_HANDOFF_FAILED', cancelReason, closureError,
        priorPhase: state.phase}, nativeClosed: closure};
    if (revision !== null && recordCertain) { try { record(failed); } catch (_) { state = {...state, ...failed}; } }
    else state = {...state, ...failed};
  }
  function execute(action) {
    if (busy) return Promise.reject(Object.assign(new Error('OPERATION_BUSY'), {code: 'OPERATION_BUSY'}));
    if (['held', 'cancelled-held', 'completed'].includes(state.phase)) return Promise.reject(Object.assign(new Error('OPERATION_NOT_REPLAYABLE'), {code: 'OPERATION_NOT_REPLAYABLE'}));
    busy = true;
    running = (async () => { try { await action(); }
      catch (error) { await hold(error); throw error; } finally { busy = false; }
      return inspect(); })();
    return running;
  }
  function prepare(raw) {
    if (busy) return Promise.reject(Object.assign(new Error('OPERATION_BUSY'), {code: 'OPERATION_BUSY'}));
    if (state.phase !== 'new') return Promise.reject(Object.assign(new Error('ALREADY_PREPARED'), {code: 'ALREADY_PREPARED'}));
    const allowed = new Set(['transferId', 'scopeRef', 'cwd', 'model', 'effort', 'intake', 'continuation', 'postRelease', 'deadlineMs', 'skillRequest', 'skillRequests', 'sandbox', 'writeScope']);
    if (!raw || Object.keys(raw).some(key => !allowed.has(key)) ||
        !['transferId', 'scopeRef', 'cwd', 'model', 'intake', 'continuation', 'postRelease'].every(key => text(raw[key])) ||
        !path.isAbsolute(raw.cwd) || !Number.isSafeInteger(raw.deadlineMs) || raw.deadlineMs <= Date.now() || raw.deadlineMs - Date.now() > 0x7fffffff ||
        (raw.effort !== undefined && !text(raw.effort)) ||
        (Object.hasOwn(raw, 'skillRequests') && (Object.hasOwn(raw, 'skillRequest') ||
          !Array.isArray(raw.skillRequests) || !raw.skillRequests.length)) ||
        ![undefined, 'read-only', 'workspace-write'].includes(raw.sandbox) ||
        (raw.sandbox === 'workspace-write' ? !raw.writeScope : raw.writeScope !== undefined)) return Promise.reject(Object.assign(new Error('INVALID_PLAN'), {code: 'INVALID_PLAN'}));
    plan = Object.freeze(copy(raw)); deadline = performance.now() + plan.deadlineMs - Date.now();
    deadlineTimer = setTimeout(async () => {
      stopping = true;
      const expired = Object.assign(new Error('DEADLINE_EXCEEDED'), {code: 'DEADLINE_EXCEEDED'});
      startCancellation.abort(expired);
      try { await closeNative(); } catch (_) {}
      if (busy && running) { try { await running; } catch (_) {} }
      else if (state.phase !== 'completed') await hold(expired);
    }, remaining(deadline));
    return execute(async () => {
      state = {...state, phase: 'preparing'};
      const observed = await guard('prepare');
      await prepareSkill();
      const prepareEvidence = await review('prepare', {plan, basis});
      state = {...state, transferId: plan.transferId, scopeRef: plan.scopeRef,
        planDigest: digest({plan, source, basis}), basis, phase: 'prepared',
        plan: copy(plan), target: null, verification: {prepare: prepareEvidence}};
      let begun;
      if (typeof recorder.beginWithScope === 'function') {
        begun = recorder.beginWithScope(plan.transferId, state.planDigest, state);
      } else {
        const binding = recorder.bindScope(plan.scopeRef, source.threadId);
        if (binding.scope.writerThreadId !== source.threadId || binding.scope.activeTransferId !== null) reject('SCOPE_CHANGED');
        begun = recorder.begin(plan.transferId, state.planDigest, state);
      }
      if (begun.created !== true) reject('TRANSFER_ALREADY_EXISTS');
      revision = begun.revision; lease = begun.lease;
      await startNative();
      const started = await request('thread/start', {cwd: plan.cwd, model: plan.model,
        ephemeral: false, sandbox: 'read-only', approvalPolicy: 'never'}, true, {
        receiptDetails(reply, ref, request) {
          const id = reply?.thread?.id;
          if (!text(id) || id === source.threadId || reply.thread.ephemeral !== false)
            return {pendingEffect: {...request, identityUnknown: true, receipt: reply}};
          return {target: {threadId: id}, pendingEffect: null, phase: 'target-created'};
        },
      });
      if (!state.target) reject('TARGET_IDENTITY_UNKNOWN');
      if (!path.isAbsolute(started.cwd || '') || !samePath(started.cwd, plan.cwd) ||
          started.sandbox?.type !== 'readOnly' || started.approvalPolicy !== 'never') reject('NATIVE_INITIAL_POLICY_UNVERIFIED');
      const targetEvidence = await review('target-created', started);
      record({verification: {...state.verification, targetCreated: targetEvidence}});
      const coldBinding = {kind: 'external-target-cold-intake/v1', inputOrigin: 'controller-delegated',
        transferId: state.transferId, scopeRef: state.scopeRef, ...(requestedScope ? {requestedScope} : {}),
        source: {threadId: source.threadId, turnId: source.turnId, callId: source.callId, checkpoint: basis},
        target: {threadId: started.thread.id, cwd: started.cwd, sandbox: started.sandbox.type, approvalPolicy: started.approvalPolicy},
        authorization: {sourceRef: authoritySourceRef, prepareEvidenceRef: prepareEvidence,
          targetCreatedEvidenceRef: targetEvidence, quiescenceEvidenceRef: observed.quiescence.evidenceRef}};
      await turn(plan.intake, 'intake', coldBinding);
      record({phase: 'awaiting-intake-review'});
    });
  }
  function supplement(args) {
    if (busy) reject('OPERATION_BUSY');
    if (state.phase !== 'awaiting-intake-review' || !state.intake?.coldBinding || state.writer !== 'source' ||
        lease?.writerThreadId !== source.threadId || state.writePolicy) reject('INTAKE_SUPPLEMENT_NOT_READY');
    if (!args || Object.keys(args).some(key => !['input', 'sourceRef'].includes(key)) ||
        !text(args.input) || args.input.length > 32768 || !text(args.sourceRef) || args.sourceRef.length > 4096) reject('INVALID_INTAKE_SUPPLEMENT');
    const {input, sourceRef} = args, prior = state.intakeSupplements || [], inputSha256 = digest(input);
    if (prior.some(row => row.supplementBinding.sourceRef === sourceRef &&
        row.supplementBinding.inputSha256 === inputSha256)) reject('INTAKE_SUPPLEMENT_ALREADY_RECEIVED');
    // Keep bounded room for initial intake, continuation and release in the shared recorder.
    if (prior.length >= 4) reject('INTAKE_SUPPLEMENT_LIMIT');
    const intake = state.intake.coldBinding;
    const binding = {sequence: prior.length + 1, sourceRef, inputSha256, scopeRef: intake.scopeRef,
      intakeBindingSha256: digest(intake), previousReceipt: prior.at(-1)?.supplementBinding.receipt || intake.receipt};
    return execute(() => turn(input, 'supplement', null, binding));
  }
  function commit(supplied) {
    if (state.phase !== 'awaiting-intake-review') return Promise.reject(Object.assign(new Error('INTAKE_REVIEW_NOT_READY'), {code: 'INTAKE_REVIEW_NOT_READY'}));
    // Resolve omissions on the same target. An earlier commit may be delayed
    // until after a later supplement was received. Reject it before any change
    // of policy or writer, leaving the source free to review the latest facts.
    const latest = state.intakeSupplements?.at(-1)?.supplementBinding.receipt;
    const request = copy(supplied ?? null);
    const work = latest ? {supplementSha256: request?.supplementSha256,
      continuation: request?.continuation, postRelease: request?.postRelease} : null;
    if (work ? work.supplementSha256 !== latest.inputSha256 ||
        ![work.continuation, work.postRelease].every(item => text(item) && item.length <= 32768)
        : ['supplementSha256', 'continuation', 'postRelease'].some(key => Object.hasOwn(request ?? {}, key))) {
      reject('SUPPLEMENT_REVIEW_REQUIRED');
    }
    return execute(async () => {
      if (!state.intake?.coldBinding) reject('COLD_TARGET_BINDING_REQUIRED');
      await prepareSkill();
      await prepareWritePolicy(work);
      const evidenceRef = await review('commit', request);
      reviewedWork = work;
      record({phase: 'writer-transferred', writer: 'target', writerThreadId: state.target.threadId,
        ...(work ? {workReview: {supplementSha256: work.supplementSha256,
          continuationSha256: digest(work.continuation), postReleaseSha256: digest(work.postRelease)}} : {}),
        verification: {...state.verification, commit: evidenceRef}});
      await turn((reviewedWork ?? plan).continuation, 'first-continuation');
      record({phase: 'awaiting-release-review'});
    });
  }
  function release(supplied) {
    if (state.phase !== 'awaiting-release-review') return Promise.reject(Object.assign(new Error('RELEASE_REVIEW_NOT_READY'), {code: 'RELEASE_REVIEW_NOT_READY'}));
    return execute(async () => {
      await prepareSkill();
      const evidenceRef = await review('release', reviewedWork ? {request: supplied, revisedWork: reviewedWork} : supplied);
      record({phase: 'external-source-duty-released', sourceRecovery: 'controller-owned',
        release: {kind: 'cooperative-duty-release', sourceThreadId: source.threadId, callId: source.callId,
          epoch: basis.epoch, evidenceRef, sequence: ++sequence},
        verification: {...state.verification, release: evidenceRef}});
      await turn((reviewedWork ?? plan).postRelease, 'post-release');
      const idle = await request('thread/read', {threadId: state.target.threadId});
      if (idle?.thread?.id !== state.target.threadId || idle.thread.ephemeral !== false || idle.thread.status?.type !== 'idle') reject('TARGET_NOT_IDLE');
      const resultEvidence = await review('result', {postReleaseTurn: state.postReleaseTurn, idle});
      record({phase: 'closing-native', verification: {...state.verification, result: resultEvidence}});
      const closure = await closeNative();
      if (closure?.closed !== true || !Number.isInteger(closure.exitCode) || closure.forced !== false || closure.exitCode !== 0) reject('NATIVE_CLOSE_UNVERIFIED');
      finishReceiver(closure);
      await guard('closed');
      const closedEvidence = await review('closed', closure);
      record({phase: 'external-completed', pendingEffect: null, nativeClosed: closure,
        verification: {...state.verification, closed: closedEvidence}});
      try {
        const settled = recorder.settleExternal(plan.transferId, revision, lease);
        const seen = recorder.read(plan.transferId, plan.scopeRef);
        const finalLease = {scopeRef: plan.scopeRef, transferId: null,
          writerThreadId: state.target.threadId, token: settled.scope.token};
        if (settled.revision !== revision + 1 || seen.revision !== settled.revision || seen.settled !== true ||
            settled.scope.scopeRef !== finalLease.scopeRef || settled.scope.activeTransferId !== null ||
            settled.scope.writerThreadId !== finalLease.writerThreadId || !text(finalLease.token) ||
            Object.entries(finalLease).some(([key, value]) => seen.lease[key] !== value) ||
            digest(seen.state) !== digest(state)) reject('SETTLE_READBACK_CHANGED');
        revision = seen.revision; lease = seen.lease;
      } catch (error) {
        // Publication might have succeeded before the acknowledgement or read
        // failed. Retain the last checked receipt and let the caller inspect it.
        recordCertain = false;
        state = {...state, pendingEffect: {kind: 'scope-settlement', scopeRef: plan.scopeRef, expectedRevision: revision}};
        throw error;
      }
      state = {...state, phase: 'completed', settled: true};
      clearTimeout(deadlineTimer);
    });
  }
  async function cancel(reason) {
    if (!text(reason)) reject('CANCEL_REASON_REQUIRED');
    if (state.phase === 'completed') return inspect();
    cancelled = true; cancelReason ??= reason;
    startCancellation.abort(Object.assign(new Error('CANCELLED'), {code: 'CANCELLED'}));
    clearTimeout(deadlineTimer);
    // Only this executor's process is closed; no source, daemon or foreign PID.
    try { await closeNative(); } catch (_) {}
    if (busy && running) { try { await running; } catch (_) {} }
    else await hold(Object.assign(new Error('CANCELLED'), {code: 'CANCELLED'}));
    return inspect();
  }
  return Object.freeze({prepare, supplement, commit, release, cancel, inspect});
}

// This process owner is deliberately separate from transfer policy. The passive
// notification collector only keeps bounded target message facts; the borrowed
// connection remains the sole RPC requester, responder and request-queue consumer.
async function createOwnedNativeRunner(options) {
  if (!path.isAbsolute(options.executable || '') || !path.isAbsolute(options.cwd || '') || !text(options.hostVersion)) reject('NATIVE_START_CONFIGURATION_REQUIRED');
  const signal = options.signal;
  if (signal !== undefined && !(signal instanceof AbortSignal)) reject('INVALID_START_SIGNAL');
  checkStartSignal(signal);
  const timeoutMs = options.cleanupTimeoutMs ?? 5000;
  if (!Number.isInteger(timeoutMs) || timeoutMs < 100 || timeoutMs > 30000) reject('INVALID_CLEANUP_TIMEOUT');
  const nativeArgs = options.args ?? ['app-server', '--listen', 'stdio://'];
  if (!Array.isArray(nativeArgs) || nativeArgs.some(value => typeof value !== 'string' || value.includes('\0'))) reject('INVALID_NATIVE_ARGUMENTS');
  const proc = spawn(options.executable, nativeArgs,
    {cwd: options.cwd, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'], detached: process.platform !== 'win32'});
  const ownedPid = proc.pid ?? null;
  let exited = false, closeObserved = false, exitCode = null, exitSignal = null, processError = null;
  const exitedPromise = new Promise(resolve => {
    proc.once('error', error => { processError = error; });
    proc.once('exit', (code, signal) => { exited = true; exitCode = code; exitSignal = signal; });
    proc.once('close', (code, signal) => { closeObserved = true; exitCode = code; exitSignal = signal; resolve(); });
  });
  proc.stderr.on('data', () => {});
  proc.stdin.on('error', () => {});
  let armed = null, closedPromise = null, parseBuffer = '', collectorFailure = null, outputBytes = 0;
  let interrupted = null;
  const decoder = new StringDecoder('utf8');
  const messages = [], events = [];
  const input = new EventEmitter();
  input.write = (bytes, done) => {
    try {
      const frame = JSON.parse(bytes.toString('utf8'));
      if (armed && frame.method) {
        const expected = armed; armed = null;
        if (frame.method !== expected.method || digest(frame.params) !== expected.paramsDigest) reject('OUTBOUND_REQUEST_MISMATCH');
        const watch = frame.method === 'turn/start'
          ? connection.receiverGuard(frame.params.threadId, null, 'turn/dispatch',
            {requestId: frame.id, input: frame.params.input}) : null;
        expected.callback({connectionId, hostVersion: options.hostVersion, requestId: String(frame.id), method: frame.method});
        interrupted = watch;
      }
      proc.stdin.write(bytes, done);
    } catch (error) { done(error); }
  };
  const connectionId = 'accord-external:' + crypto.randomUUID();
  const connection = createOwnedAppServerConnection({stdin: input, stdout: proc.stdout, connectionId, hostVersion: options.hostVersion});
  function collect(bytes) {
    if (collectorFailure) return;
    parseBuffer += decoder.write(bytes);
    if (Buffer.byteLength(parseBuffer) > 2 * 1024 * 1024) { collectorFailure = 'NATIVE_EVIDENCE_LIMIT'; return; }
    let end;
    while ((end = parseBuffer.indexOf('\n')) >= 0) {
      const line = parseBuffer.slice(0, end); parseBuffer = parseBuffer.slice(end + 1);
      let frame; try { frame = JSON.parse(line); } catch (_) { collectorFailure = 'NATIVE_EVIDENCE_INVALID'; return; }
      if (frame.method !== 'item/completed') continue;
      const p = frame.params, item = p?.item;
      if (!text(p?.threadId) || !text(p?.turnId) || !item) continue;
      events.push({method: frame.method, threadId: p.threadId, turnId: p.turnId,
        itemType: item.type, itemId: text(item.id) ? item.id : null, itemSha256: receiverItemDigest(item),
        ...(item.type === 'userMessage' ? {inputSha256: inputDigest(item.content)} : {})});
      if (events.length > 4096) { collectorFailure = 'NATIVE_EVIDENCE_LIMIT'; return; }
      if (item.type === 'agentMessage' && typeof item.text === 'string') {
        outputBytes += Buffer.byteLength(item.text);
        if (outputBytes > 1024 * 1024) { collectorFailure = 'NATIVE_EVIDENCE_LIMIT'; return; }
        messages.push({threadId: p.threadId, turnId: p.turnId, text: item.text});
      }
    }
  }
  proc.stdout.on('data', collect);
  async function close(checkReceiver) {
    if (closedPromise) return closedPromise;
    // While a turn is in flight its final receipt does not yet exist.
    // Fall back to this connection's dispatch, never to a previous turn.
    checkReceiver ??= interrupted;
    closedPromise = (async () => {
      let forced = false, terminationAttempt = null, terminationExitCode = null, terminationError = null;
      // stdin EOF asks the peer to finish. It can still deliver a queued
      // correction before stdout EOF. Observe the same ordered journal
      // until its final complete frame, without starting a second reader.
      let watch = null, receiverCheck = 'unverified';
      if (checkReceiver) {
        try {
          watch = connection.watchActivity(() => {
            try { checkReceiver(); }
            catch (error) { receiverCheck = 'changed'; throw error; }
          });
        } catch { /* A lost connection cannot confirm the final interval. */ }
      }
      if (!exited) proc.stdin.end();
      let timer;
      try { await Promise.race([exitedPromise, new Promise(resolve => { timer = setTimeout(resolve, timeoutMs); })]); }
      finally { clearTimeout(timer); }
      if (!closeObserved && !exited && ownedPid !== null && proc.pid === ownedPid && proc.exitCode === null && proc.signalCode === null) {
        forced = true;
        if (process.platform === 'win32') {
          terminationAttempt = 'owned-pid-tree';
          // Do not queue a later PID-only kill. Start the bounded helper while
          // this exact ChildProcess still owns the un-reaped process handle;
          // the event loop cannot process its exit/close and release that handle
          // during spawnSync. An already observed exit never enters this path.
          const killed = spawnSync(path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'taskkill.exe'),
            ['/PID', String(ownedPid), '/T', '/F'], {stdio: 'ignore', windowsHide: true, shell: false, timeout: timeoutMs});
          terminationExitCode = killed.status;
          terminationError = killed.error?.code || null;
        } else {
          terminationAttempt = 'owned-process-group';
          try { process.kill(-ownedPid, 'SIGKILL'); } catch (error) { terminationError = error.code || 'GROUP_STOP_FAILED'; }
        }
        try { await bounded(() => exitedPromise, performance.now() + timeoutMs); } catch (_) { /* Retain the unknown post-state below. */ }
      }
      if (watch?.endedCleanly() && !collectorFailure) receiverCheck = 'unchanged';
      watch?.close();
      connection.close(); proc.stdout.off('data', collect);
      if (!closeObserved) {
        // A launcher may have exited while descendants keep inherited pipes.
        // Closing our pipe ends is not evidence those descendants exited. Never
        // signal the old PID, guess zero descendants, or keep this caller hung.
        proc.stdin.destroy(); proc.stdout.destroy(); proc.stderr.destroy(); proc.unref();
      }
      const primaryProcessClosed = exited && closeObserved;
      return {closed: primaryProcessClosed && !forced, primaryProcessClosed,
        ...(checkReceiver ? {receiverCheck} : {}),
        pid: ownedPid, exitObserved: exited, closeObserved, exitCode, signal: exitSignal,
        forced, terminationAttempt, terminationExitCode, terminationError,
        closureScope: 'owned-launcher-and-stdio; descendant effects require independent verification',
        descendantVerification: !closeObserved && exited ? 'unknown-launcher-exited-with-open-pipes' : 'not-independently-observed',
        recoveryRequired: forced || !primaryProcessClosed,
        ...(processError ? {processError: processError.code || 'SPAWN_FAILED'} : {})};
    })();
    return closedPromise;
  }
  // While initialization owns the process but has not returned its handle, use
  // the same bounded owner closure. Abort requests no rollback or foreign stop.
  const abortStart = () => { connection.close(); close().catch(() => {}); };
  signal?.addEventListener('abort', abortStart, {once: true});
  try {
    if (signal?.aborted) abortStart();
    checkStartSignal(signal);
    const deadline = performance.now() + Math.max(1, options.deadlineMs - Date.now());
    await connection.transport.request('initialize', {clientInfo: {name: 'yiyuan_accord_external_handoff', version: '1'}}, deadline);
    checkStartSignal(signal);
    await connection.transport.notify('initialized', {}, deadline);
    checkStartSignal(signal);
  } catch (error) {
    try { checkStartSignal(signal); } catch (cancelled) {
      cancelled.startupFailure = {code: error.code || null, message: String(error.message || '').slice(0, 256),
        request: copy(error.rpcRequest || null)};
      error = cancelled;
    }
    try { error.processState = await close(); }
    catch (closureError) { error.processState = {closed: false, recoveryRequired: true, closureError: closureError.code || 'NATIVE_CLOSE_UNVERIFIED'}; }
    throw error;
  } finally { signal?.removeEventListener('abort', abortStart); }
  function receipt(threadId, turnId, terminal) {
    if (collectorFailure) reject(collectorFailure);
    return {terminal,
      output: messages.filter(x => x.threadId === threadId && x.turnId === turnId).map(x => x.text).join('\n'),
      events: events.filter(x => x.threadId === threadId && x.turnId === turnId)};
  }
  return Object.freeze({connectionId, hostVersion: options.hostVersion,
    receiverGuard: connection.receiverGuard,
    async request(method, params, deadline, beforeSend) {
      if (armed) reject('NATIVE_REQUEST_BUSY');
      if (beforeSend) armed = {method, paramsDigest: digest(params), callback: beforeSend};
      try { return await connection.transport.request(method, params, deadline); }
      finally { armed = null; }
    },
    bufferedTurn(threadId, turnId) {
      let terminal;
      try { terminal = connection.targetTurnState(threadId, turnId, true)?.terminal; }
      catch { return null; }
      return terminal && !collectorFailure ? receipt(threadId, turnId, terminal) : null;
    },
    async waitTurn(threadId, turnId, deadline, check) {
      for (;;) {
        await check();
        if (collectorFailure) reject(collectorFailure);
        let activity;
        try { activity = await connection.receiveTurnActivity(threadId, turnId, Math.min(deadline, performance.now() + 250)); }
        catch (error) {
          if (error.message !== 'turn activity deadline exceeded' || performance.now() >= deadline || exited) throw error;
          // Check the dispatched input even if a terminal never arrives.
          try { interrupted?.(); } catch { reject('TARGET_BASIS_CHANGED'); }
          continue;
        }
        if (activity.type === 'request') {
          await check();
          // This bounded route never grants extra permissions or impersonates
          // a human answer. Preserve the failed request and close its owned host.
          reject('TARGET_OWNER_REQUEST_UNSUPPORTED');
        }
        // Deliver the receipt before another source check can discard it.
        if (activity.type === 'terminal') return receipt(threadId, turnId, activity.terminal);
      }
    }, close});
}

module.exports = {createExternalHandoff, createOwnedNativeRunner};
