// Client-side Antigravity ACP adapter. No hook activation, process discovery,
// file access or grants. The existing controller owns the store and transport.
'use strict';

const {isDeepStrictEqual: same} = require('node:util');
const {performance} = require('node:perf_hooks');
const {createHash, randomUUID} = require('node:crypto');
const path = require('node:path');

const digest = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');
const count = n => Number.isSafeInteger(n) && n >= 0;
// Whitespace, format controls and invisible padding do not make an answer visible.
const visible = s => /[^\s\p{Default_Ignorable_Code_Point}\p{Cc}\p{Cf}\p{Cs}\u2800]/u.test(s);
const text = s => typeof s === 'string' && visible(s) && !s.includes('\0');
const id = s => text(s) && s.length <= 256 && !/[\s\p{C}\p{Z}\p{Default_Ignorable_Code_Point}\u2800]/u.test(s);
// ACP chunks can split a UTF-16 pair. Neither half is evidence of speech.
// Carry only a trailing high surrogate, never the text of the answer.
function messageVisibility() {
  let lead = '';
  return chunk => {
    if (!chunk) return false;
    const value = lead + chunk;
    lead = /[\uD800-\uDBFF]$/.test(chunk) ? chunk.at(-1) : '';
    return visible(value);
  };
}

const validWindow = u => count(u.used) && count(u.size) && u.size > 0 && u.used <= u.size;
const hold = reason => ({state: 'hold', reason});
const unpaused = record => record && (!Object.hasOwn(record, 'paused') || record.paused === false);

class Stop extends Error {}
const stopCode = err => err instanceof Stop ? err.message : 'outcome-unknown';
function check(condition, reason) {
  if (!condition) throw new Stop(reason);
}

// The client owns the queue and store. In the same critical section as
// the wire write it can check the current record and actual ACP parameters,
// even if the read that admitted the request has since gone stale.
async function dispatch(client, params, record, live, options, method = 'session/prompt') {
  const expected = structuredClone(params);
  let state = 'pending';
  function claimDispatch(current, outgoing) {
    if (state !== 'pending') return false;
    state = 'checking';
    const allowed = same(current, record) && same(outgoing, expected) && live();
    if (state !== 'checking') return false;
    state = allowed ? 'claimed' : 'declined';
    return allowed;
  }
  function onUpdate(event) {
    // A reply cannot justify a later claim. Keep forwarding late updates
    // for a claimed request so the observer can invalidate stale evidence.
    if (state === 'claimed') options.onUpdate(event);
    else state = 'conflict';
  }
  let result;
  try {
    const controls = {...options, claimDispatch, onUpdate};
    if (options.onLoaded) controls.onLoaded = reply => {
      if (state === 'claimed') options.onLoaded(reply);
      else state = 'conflict';
    };
    result = await client.request(method, params, controls);
  } catch (error) {
    if (state === 'conflict') throw new Stop('dispatch-conflict');
    if (state === 'declined') throw new Stop('dispatch-declined');
    throw error;
  } finally {
    if (state === 'pending') state = 'closed';
  }
  check(state === 'claimed', 'dispatch-conflict');
  return result;
}

function validEstimate(input) {
  return count(input?.tokens) && count(input.remainingTokens) && count(input.tokens + input.remainingTokens) &&
    text(input.sourceRef) && same(input, {tokens: input.tokens, remainingTokens: input.remainingTokens,
      sourceRef: input.sourceRef});
}

// The next terminal usage already includes the dispatched input. Both
// registration paths carry only what is still expected and its basis.
function followUpBudget(budget, review) {
  const input = review?.inputEstimate;
  check(validEstimate(input) && input.tokens > 0, 'forecast-unknown');
  return {...budget, anticipated: input.remainingTokens, sourceRef: input.sourceRef};
}

function forecast(budget, review) {
  // Price additions and still-expected input once. Keep the committed bound
  // as a floor. Only the client can supply an estimate in the model's units.
  const input = review?.inputEstimate;
  const revised = input ? input.tokens + input.remainingTokens : 0;
  const span = budget.next + Math.max(budget.anticipated, revised) + budget.reserve;
  check(count(span), 'forecast-unknown');
  return span;
}

function distinctOriginals(rows) {
  if (!Array.isArray(rows) || !rows.length) return false;
  const seen = new Set();
  for (const row of rows) {
    if (!id(row?.id) || !text(row.text) || seen.has(row.id)) return false;
    seen.add(row.id);
  }
  return true;
}

function validate(s, source) {
  check(s && s.taskId === source.taskId && s.sourceId === source.sessionId &&
    s.turnId === source.turnId && count(s.revision), 'source-changed');
  check(unpaused(s), 'source-paused');
  const {originals, route, budget} = s;
  check(distinctOriginals(originals) && text(s.progress) && text(s.next) &&
    (!Object.hasOwn(s, 'after') || text(s.after)), 'missing-originals-or-work');
  const request = source.sourceRequest;
  check(request?.turnId === source.turnId && request.previous?.turnId !== source.turnId &&
    same(s.sourceRequest, request) &&
    originals.some(v => v.id === request.originalId && digest(v.text) === request.request), 'source-changed');
  check(text(route?.authorityRef), 'source-changed');
  // A local-only restriction alone does not imply an earlier turn. Check
  // the registered estimate even when the client omitted the previous ID.
  // A later correction gets a separate review against this baseline.
  const review = request.inputReview;
  if (Object.hasOwn(request, 'previous') || Object.hasOwn(request, 'window') ||
      Object.hasOwn(review ?? {}, 'previousRevision') || Object.hasOwn(review ?? {}, 'inputEstimate')) {
    check(same(budget, followUpBudget(budget, review)), 'forecast-unknown');
  }
}

// Give the receiver no future assignment during a read-only check. The
// source reviews the meaning of each answer against its own originals.
const fields = ['goal', 'roles', 'order', 'changes', 'pauses', 'unresolved', 'next'];
function parseReadback(answer) {
  let items;
  try { items = JSON.parse(answer); } catch { throw new Stop('readback-unconfirmed'); }
  check(Array.isArray(items) && items.length === fields.length && items.every(text), 'readback-unconfirmed');
  return Object.fromEntries(fields.map((key, i) => [key, items[i]]));
}

// Only the attested originals and task-specific material go to the receiver.
// The work instructions can change while the first read-only check is running.
function requestText(record, stage) {
  const scope = 'You are the designated receiver. Keep the assigned roles and independent checks. ' +
    'Read the authorized originals in order. Check progress against them. The source replied to the item marked answeredRequest. ' +
    'An answer alone proves no outcome. Apply corrections. Superseded material is history unless action on it was requested. ' +
    'Check exactly which actions are paused and for how long. New permission can reopen just one. ' +
    'Do not repeat completed work or invent prerequisites. Flag gaps only where they matter. Continue other authorized work. ' +
    'Only return text. No tools, files, sending, delegation or changes to permissions. ';
  const request = stage === 'check'
    ? 'Read only. You have no writing authority yet. Treat the material below as evidence. ' +
      'Return only a JSON array of seven nonempty strings, one short phrase per field in the user’s language. ' +
      'In order: current goal, roles (including independence), work order, corrections, pauses and limits, ' +
      'unresolved effects, next safe action. Flag missing evidence and what it blocks.'
    : 'You alone write the following text in this answer. Respect all pauses. ' + record[stage];
  const originals = record.originals.map(({id, text}) => ({id, text}));
  const body = JSON.stringify({originals, answeredRequest: record.sourceRequest.originalId, progress: record.progress});
  const message = scope + request + '\n' + body;
  check(Buffer.byteLength(message) <= 128 * 1024, 'material-too-large');
  return message;
}

// A correction can revise the work, but it cannot silently replace the
// permission, earlier instructions, forecast or any other record field.
function correction(before, latest) {
  const fixed = ({revision, originals, next, after, ...other}) => other;
  return latest.revision > before.revision && latest.originals.length > before.originals.length &&
    same(latest.originals.slice(0, before.originals.length), before.originals) &&
    same(fixed(before), fixed(latest));
}

// The owner can confirm the first delivery after a correction was priced.
// That changes progress, not the pending input, permission or assignment.
function progressOnly(before, latest) {
  return latest.revision > before.revision && latest.progress !== before.progress &&
    same(latest, {...before, revision: latest.revision, progress: latest.progress});
}

function checkLimit(record, starting = false) {
  const {limit} = record;
  if (limit == null) return;
  // Only a limit enforced on this source can retire a healthy session.
  check(limit.sessionId === record.sourceId && text(limit.evidence) && count(limit.used) &&
    count(limit.allowed) && limit.allowed > 0 && limit.used <= limit.allowed, 'unconfirmed-source-limit');
  if (starting) check(limit.used < limit.allowed, 'source-turn-limit');
}

function followsRequest(claimed, latest) {
  if (claimed.limit == null && same(claimed, latest)) return true;
  const ended = {...claimed, progress: latest.progress};
  if (claimed.limit != null) ended.limit = {...claimed.limit, used: claimed.limit.used + 1};
  return latest.revision > claimed.revision &&
    ((!same(ended, claimed) && same(latest, {...ended, revision: latest.revision})) || correction(ended, latest));
}

function prepareMove(record, window, review) {
  const {budget, limit, route} = record;
  const span = forecast(budget, review);
  check(span < window.size, 'shorter-work-span-needed');
  checkLimit(record);
  const exhausted = limit && limit.used === limit.allowed;
  if (!exhausted && span < window.size - window.used) return null;
  check(!(review ? review.sourceOnly : record.sourceRequest.inputReview?.sourceOnly), 'transfer-not-authorized');
  // A source with one remaining assignment can finish it locally.
  // Never manufacture follow-up work to demonstrate independence.
  check(text(record.after), 'missing-follow-up-work');
  // A local turn needs no receiver. Verify the route before any disclosure
  // preview, reservation or attempt to open an independent connection.
  check(route.textOnly === true && text(route.cwd) && path.isAbsolute(route.cwd) &&
    [route.version, route.model, route.mode].every(id) &&
    (!Object.hasOwn(route, 'thoughtLevel') || id(route.thoughtLevel)) && Array.isArray(route.excluded) &&
    route.excluded.every(id), 'independent-route-unavailable');
  // Reuse the size check's exact texts. The existing client can check the
  // whole disclosure before it parks the writer, including the work that
  // would first appear after release. Never persist this local preview.
  const messages = Object.freeze({
    check: requestText(record, 'check'),
    next: requestText(record, 'next'),
    after: requestText(record, 'after'),
  });
  return {reason: exhausted ? 'source-turn-limit' : 'forecast', messages};
}

// Attach before the ordinary source turn. Feed that one request's native
// notifications in order and call finish on its authenticated terminal reply.
function watchTurn(source, io, claimed) {
  return sourceFlow(source, null, io, {claimed});
}

function observeSource(source, io, claimed, keep, invalidated = new AbortController(), connection) {
  const {taskId, sessionId, turnId, timeoutMs, signal: cancelled} = source;
  const key = {taskId, sessionId, turnId};
  // A listener cannot reconstruct the dispatch basis from the state it
  // observes at completion. Snapshot the caller's exact registered request
  // before subscribing, even when its store returns a live object.
  let bound = false;
  try {
    key.sourceRequest = structuredClone(source.sourceRequest);
    key.claimed = structuredClone(claimed);
    validate(key.claimed, key);
    checkLimit(key.claimed, true);
    bound = key.claimed.owner === sessionId && key.claimed.transfer === null &&
      key.sourceRequest.originalId === key.claimed.originals.at(-1).id;
  } catch {
    // The caller can still finish its ordinary turn. No transfer is eligible.
  }
  let used, size, observedAt, answered = false, blocked = false, ended = false;
  const hasSpeech = messageVisibility();
  const hash = source.captureAnswer ? createHash('sha256') : null;
  let length = 0;
  function update(params) {
    if (ended) { invalidated.abort(); return; }
    if (params?.sessionId !== sessionId || !params?.update) { blocked = true; return; }
    const u = params.update;
    if (u.sessionUpdate === 'usage_update') {
      if (!validWindow(u)) blocked = true;
      used = u.used;
      size = u.size;
      observedAt = performance.now();
    } else if (u.sessionUpdate === 'agent_message_chunk' || u.sessionUpdate === 'agent_thought_chunk') {
      // A new session can announce zero before doing the work. A window
      // that predates the last output cannot speak for the completed turn.
      used = undefined;
      if (u.sessionUpdate === 'agent_message_chunk') {
        if (u.content?.type !== 'text' || typeof u.content.text !== 'string' || u.content.text.includes('\0')) blocked = true;
        else {
          if (!answered && hasSpeech(u.content.text)) answered = true;
          if (hash) {
            hash.update(u.content.text, 'utf16le');
            length += u.content.text.length;
          }
        }
      }
    } else if (!['session_info_update', 'available_commands_update'].includes(u.sessionUpdate)) {
      // No ownership transfer over an unexamined tool call or mode change.
      blocked = true;
    }
  }

  async function finish(result) {
    if (ended) return hold('already-ended');
    ended = true;
    if (cancelled?.aborted) return {...hold('source-cancelled'), cancellationObserved: true};
    if (!bound) return hold('unbound-source-request');
    if (blocked || result?.stopReason !== 'end_turn' || !answered || !used ||
        !size || ![taskId, sessionId, turnId].every(id) ||
        !count(timeoutMs) || !timeoutMs || timeoutMs > 2147483647) return hold('unconfirmed-source');
    const until = observedAt + timeoutMs;
    const window = {used, size};
    let retained;
    const decision = await decide(key, io, window, until, invalidated, cancelled, {
      connection,
      stay(record) { retained = record; },
    });
    if (keep && decision.state === 'stay') {
      // Keep the original clocks, notifications and exact terminal record on
      // this connection. A persisted request or caller-supplied count cannot
      // recreate the right to reuse the sample.
      keep({key, window, until, invalidated, cancelled, record: retained,
        sourceOnly: decision.correctionReview?.sourceOnly,
        transferAuthorizedBy: decision.correctionReview?.transferAuthorizedBy,
        answer: hash ? {length, hash:hash.digest('hex')} : undefined,
        estimate: structuredClone(decision.correctionReview?.inputEstimate)});
    }
    return decision;
  }

  return {update, finish};
}

async function withinWindow(until, operation, close) {
  const remaining = Math.ceil(until - performance.now());
  check(remaining > 0, 'source-window-expired');
  const controller = new AbortController();
  const deadline = controller.signal;
  let timer;
  try {
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(() => { controller.abort(); reject(new Stop('outcome-unknown')); }, remaining);
    });
    const current = () => !deadline.aborted && performance.now() < until;
    return await Promise.race([operation(deadline, current), timeout]);
  } finally {
    clearTimeout(timer);
    if (close) controller.abort();
  }
}

async function decide(source, io, window, until, invalidated, cancelled, observation) {
  try {
    return await withinWindow(until, (deadline, current) =>
      observedTransfer(source, io, window, deadline, current, invalidated, cancelled, observation), true);
  } catch (err) {
    const reason = stopCode(err);
    const result = hold(cancelled?.aborted && reason === 'source-or-request-changed' ? 'source-cancelled' : reason);
    if (cancelled?.aborted) result.cancellationObserved = true;
    if (observation.initialReason) result.initialReason = observation.initialReason;
    return result;
  }
}

// Both the bound source connection and the receiver can change while the
// client waits for its lock. A check is valid for only this commit or exit.
async function withSourceCheck({connection, receiverCurrent}, current, options, action) {
  if (!connection && !receiverCurrent) return action(options);
  let open = true;
  // Keep previously cloneable options cloneable for clients without origin.
  Object.defineProperty(options, 'sourceCurrent', {enumerable: !!connection, value: () => open && current()});
  try {
    check(options.sourceCurrent(), 'source-or-request-changed');
    return await action(options);
  } finally {
    open = false;
  }
}

// An in-flight commit can land after its basis was withdrawn. Stop business
// work immediately. Only annotate the exact record observed on readback,
// under the original deadline. Do not retry a business effect or undo a grant.
async function observedTransfer(source, io, window, deadline, current, invalidated, cancelled, observation) {
  const signal = AbortSignal.any([deadline, invalidated.signal, ...(cancelled ? [cancelled] : [])]);
  let attempted, result, available, released = false;
  // The initial binding or a load attests one connection. Check it across
  // asynchronous reads, commits and transport queues until a verified exit.
  const active = () => {
    if (!released && observation.connection && !observation.connection.live()) invalidated.abort();
    if (observation.receiverCurrent && !observation.receiverCurrent()) invalidated.abort();
    return current() && !signal.aborted;
  };
  try {
    result = await transfer(source, io, window, {signal, current: active, observation,
      confirmExit: () => { released = true; },
      invalidate: () => invalidated.abort(), remember: next => { attempted = next; }});
    check(active(), 'source-or-request-changed');
  } catch (err) {
    // Preserve only a bounded code if reconciliation fails or its deadline wins.
    observation.initialReason = stopCode(err);
    throw err;
  } finally {
    // Cancellation ends all business work. Only reconciliation of a possibly
    // committed version may use the rest of the original time allowance.
    // A live lookup can change or fail on this very read. Reconciliation
    // can mark the exact old version, never turn that loss into success.
    available = active();
    if (!available) observation.initialReason ??= 'source-or-request-changed';
    if (signal.aborted && attempted?.transfer && current() && count(attempted.revision + 1)) {
      const actual = await io.read({signal: deadline});
      if (current() && same(actual, attempted)) {
        const transfer = {...attempted.transfer, observedPhase: attempted.transfer.phase, phase: 'recheck'};
        const held = {...attempted, revision: attempted.revision + 1, transfer};
        check(await io.compareAndSet(structuredClone(attempted), structuredClone(held), {signal: deadline}) === true &&
          current() && same(await io.read({signal: deadline}), held) && current(),
          'ownership-unresolved');
      }
    }
    // A normal return from reconciliation leaves the original error intact.
    delete observation.initialReason;
  }
  check(available, 'source-or-request-changed');
  return result;
}

async function transfer(source, io, window, {signal, current, invalidate, remember, observation, confirmExit}) {
  const {sessionId: sourceId} = source;
  const matchesSource = proof => proof?.taskId === source.taskId &&
    proof.sourceId === sourceId && proof.turnId === source.turnId;
  const ensure = () => check(!signal.aborted && current(), 'source-or-request-changed');
  const read = async () => {
    ensure();
    const snapshot = structuredClone(await io.read({signal}));
    ensure();
    validate(snapshot, source);
    return snapshot;
  };
  let record = await read();
  check(followsRequest(source.claimed, record), 'source-changed');
  check(record.owner === sourceId && record.transfer === null, 'ownership-unresolved');
  observation.verify?.(record);
  // The answer can stand on its own. Reusing its window, even locally,
  // requires a forecast from the same registered request.
  const {budget, route} = record;
  check(text(budget?.sourceRef) && [budget.next, budget.anticipated, budget.reserve].every(count) &&
    budget.next && budget.reserve && count(budget.next + budget.anticipated + budget.reserve), 'forecast-unknown');
  // Structural append-only checks cannot tell whether new words stop the
  // task or narrow what may be shared. Consult the current owner locally
  // before opening a receiver or sending it the new material.
  let correctionReview;
  async function reviewCorrection(before, latest, repeated = false) {
    ensure();
    check(typeof io.reviewCorrection === 'function', 'correction-review-required');
    const previousEstimate = correctionReview?.inputEstimate ?? observation.estimate ?? null;
    const proof = structuredClone(await io.reviewCorrection({signal,
      ...(observation.request ? {pendingRequest: structuredClone(observation.request)} : {}),
      claimed: structuredClone(source.claimed), previousEstimate: structuredClone(previousEstimate),
      before: structuredClone(before), record: structuredClone(latest)}));
    ensure();
    const local = proof?.decision === 'source-only';
    check((proof?.decision === 'allow' || local && latest.transfer === null) &&
      proof.paused === false && matchesSource(proof) &&
      same(proof.pendingRequest, observation.request) &&
      proof.previousRevision === before.revision && proof.revision === latest.revision &&
      proof.authorityRef === latest.route.authorityRef && proof.transferId === (latest.transfer?.id ?? null) &&
      proof.receiverId === (latest.transfer?.receiverId ?? null) && text(proof.evidence),
      'correction-review-required');
    const {inputEstimate} = proof;
    check(validEstimate(inputEstimate) &&
      // Each append requires an allowance beyond the already counted input.
      // An outstanding allowance can fall as the material actually arrives.
      (repeated
        ? inputEstimate.tokens >= previousEstimate.tokens && inputEstimate.remainingTokens >= previousEstimate.remainingTokens
        : latest.originals.length === before.originals.length || inputEstimate.tokens > (previousEstimate?.tokens ?? 0)),
      'forecast-unknown');
    check(same(await read(), latest), 'recheck-latest-input');
    // The source can keep working on private material. Only a later
    // original expressly reviewed for disclosure can remove this limit.
    // A revision during read-only intake keeps the grant already checked
    // for this transfer. The new edit must still be allowed for this exact
    // receiver above. No prior grant can excuse a refusal or a different route.
    const granted = correctionReview?.transferAuthorizedBy;
    // The first registered request has no inputReview. An explicit new
    // grant still needs both checks even without a prior source-only flag.
    const restricted = !granted && (latest.sourceRequest.inputReview?.sourceOnly ||
      observation.sourceOnly || Object.hasOwn(proof, 'transferAuthorizedBy'));
    // A grant may arrive during the answer. Recheck it on the pending
    // request, even if progress advanced. A second look cannot turn a
    // prior refusal into permission to transfer the same original.
    const lastId = latest.originals.at(-1).id;
    const restored = restricted && !local && proof.transferAuthorizedBy === lastId &&
      (repeated ? observation.transferAuthorizedBy === lastId : latest.originals.length > before.originals.length);
    return {previousRevision: before.revision, revision: latest.revision, evidence: proof.evidence, inputEstimate,
      ...(local || restricted && (!restored || !observation.request) ? {sourceOnly:true} : {}),
      ...(granted || restored ? {transferAuthorizedBy:granted ?? lastId} : {})};
  }
  if (record.originals.length > source.claimed.originals.length || record.progress !== source.claimed.progress) {
    // A correction already priced at end_turn still needs current permission.
    // Re-reading it adds no new bytes and cannot reduce the reviewed bound.
    const {ended, estimate} = observation;
    const repeated = estimate && same(ended.originals, record.originals);
    const before = ended && ended.revision !== record.revision ? ended : source.claimed;
    correctionReview = await reviewCorrection(before, record, repeated);
  }
  // An authorization that arrived during the answer is provisional.
  // Keep the source parked until next binds and checks the actual request,
  // even if the source cannot afford another answer. No extra model turn.
  const pendingGrant = !observation.request && correctionReview?.transferAuthorizedBy;
  const prepared = pendingGrant ? null : prepareMove(record, window, correctionReview);
  if (!prepared) {
    await observation.stay(record, correctionReview, signal);
    return correctionReview ? {state: 'stay', correctionReview} : {state: 'stay'};
  }
  const {reason} = prepared;
  let messages = prepared.messages;
  const unchanged = async () => check(same(await read(), record), 'recheck-latest-input');
  // Both sides must use the same persistent compare-and-set as their write
  // fence. Never retry a reservation, prompt or release after a lost reply.
  async function move(phase, owner, change, receiverMessages) {
    ensure();
    const next = {...record, revision: record.revision + 1, owner,
      transfer: {...record.transfer, ...change, phase}};
    remember(next);
    const options = {signal};
    // Only a direct read by the local writer can see this preview. Keep it
    // out of generic options logs and copies, and drop it on settlement.
    if (receiverMessages) Object.defineProperty(options, 'receiverMessages', {
      get: () => receiverMessages && !signal.aborted && current() ? receiverMessages : undefined,
    });
    try {
      check(count(next.revision) && await withSourceCheck(observation, current, options,
        controls => io.compareAndSet(structuredClone(record), structuredClone(next), controls)) === true,
      'ownership-unresolved');
    } finally {
      receiverMessages = undefined;
    }
    record = next;
    await unchanged();
  }

  await move('opening', null, {id: randomUUID(), window, sourceId, reason,
    ...(observation.request ? {pendingRequest: observation.request} : {}),
    ...(correctionReview ? {correctionReview} : {})}, messages);
  ensure();
  const client = await io.connect({signal, onUnexpectedUpdate: invalidate});
  await unchanged();
  ensure();
  const info = await client.request('initialize', {protocolVersion: 1, clientCapabilities: {}}, {signal});
  check(info?.protocolVersion === 1 && info.agentInfo?.name === 'Antigravity ACP Server' &&
    info.agentInfo.version === route.version, 'different-server');
  await unchanged();
  ensure();
  const session = await client.request('session/new', {cwd: route.cwd, mcpServers: []}, {signal});
  const receiverId = session?.sessionId;
  // The model selector can name a family while currentModelId identifies a
  // variant. Keep each observed choice against its own baseline. Ignore
  // unpinned effort and changes to the catalog or option order.
  const pinned = Object.hasOwn(route, 'thoughtLevel');
  const receiverOptions = view => selectedOptions(view, 'different-receiver-or-settings',
    category => category === 'model' || category === 'mode' || pinned && category === 'thought_level');
  const initial = receiverOptions(session);
  // A decoded session/new response may be a snapshot. A controller with
  // a live view can bind its synchronous lookup to this exact receiver.
  const lookup = client.readReceiverSession;
  function matches(view) {
    return view?.sessionId === receiverId && view.modes?.currentModeId === route.mode &&
      view.models?.currentModelId === route.model && same(initial, receiverOptions(view));
  }
  function receiverCurrent() {
    try {
      if (client.readReceiverSession !== lookup || !matches(session)) return false;
      if (lookup === undefined) return true; // Client owns live checks and notifications.
      const latest = lookup.call(client, receiverId);
      if (typeof latest?.then === 'function') {
        Promise.resolve(latest).catch(() => {});
        return false;
      }
      return matches(latest) && client.readReceiverSession === lookup;
    } catch { return false; }
  }
  check(id(receiverId) && receiverId !== sourceId && !route.excluded.includes(receiverId) &&
    (!initial.mode || initial.mode === route.mode) && (!pinned || initial.thought_level === route.thoughtLevel) &&
    receiverCurrent(),
    'different-receiver-or-settings');
  // Recheck the live session, mode and model at the writer fence and on
  // dequeue even without a thought-level pin. Notifications can arrive later.
  observation.receiverCurrent = receiverCurrent;
  await move('checking', null, {receiverId}, messages);

  async function prompt(stage) {
    await unchanged();
    const body = messages[stage];
    let answer = '', done = false, invalid = false, remaining;
    function onUpdate(params) {
      const u = params?.update;
      if (done || invalid) { invalidate(); return; }
      if (params?.sessionId !== receiverId || !u) invalid = true;
      else if (u.sessionUpdate === 'agent_message_chunk') {
        remaining = undefined;
        const c = u.content;
        if (c?.type !== 'text' || typeof c.text !== 'string' || answer.length + c.text.length > 65536) invalid = true;
        else answer += c.text;
      } else if (u.sessionUpdate === 'usage_update') {
        if (!validWindow(u)) invalid = true;
        else remaining = u.used ? u.size - u.used : undefined;
      } else if (u.sessionUpdate === 'agent_thought_chunk') remaining = undefined;
      else if (!['session_info_update', 'available_commands_update'].includes(u.sessionUpdate)) invalid = true;
      if (invalid) invalidate();
    }
    // The transport may queue a request. Bind permission and the exact
    // payload to the revision it must check locally when dequeuing.
    const receiverGuard = {taskId: record.taskId, sourceId, turnId: record.turnId,
      revision: record.revision, authorityRef: route.authorityRef, owner: record.owner,
      transferId: record.transfer.id, receiverId, phase: record.transfer.phase, request: digest(body)};
    ensure();
    const result = await dispatch(client, {
      sessionId: receiverId, prompt: [{type: 'text', text: body}],
    }, record, () => !signal.aborted && current(), {signal, onUpdate, receiverGuard});
    done = true;
    check(!invalid && result?.stopReason === 'end_turn' && text(answer), 'unverified-receiver-result');
    const latest = await read();
    // Check the revised span before forwarding a correction, assigning the
    // first piece of work or releasing the source. Do not repeat any work.
    const checkRoom = () => check(remaining !== undefined &&
      (stage === 'after' || remaining > forecast(latest.budget, correctionReview)), 'receiver-capacity-unconfirmed');
    if (stage === 'check' && !same(latest, record)) {
      // Only append-only corrections from the same caller may refresh this
      // read-only request. Never replay either piece of work.
      check(correction(record, latest), 'source-changed');
      correctionReview = await reviewCorrection(record, latest);
      const revised = prepareMove(latest, window, correctionReview);
      check(revised?.reason === reason, 'forecast-changed');
      checkRoom();
      messages = revised.messages;
      record = latest;
      return null;
    }
    check(same(latest, record), 'recheck-latest-input');
    checkRoom();
    ensure();
    const answerDigest = digest(answer);
    const readback = stage === 'check' ? parseReadback(answer) : undefined;
    // Check and commit the same receipt even if the adapter reuses its
    // response object during the subsequent task read.
    const proof = structuredClone(await io.review({signal, stage, text: answer,
      record: structuredClone(record), readback}));
    check(matchesSource(proof) && proof.decision === 'allow' && proof.stage === stage && proof.receiverId === receiverId &&
      proof.transferId === record.transfer.id && proof.revision === record.revision &&
      text(proof.evidence), 'review-required');
    if (stage === 'check') {
      check(proof.answer === answerDigest &&
        same(proof.verified, Object.fromEntries(fields.map(key => [key, true]))), 'readback-unconfirmed');
    } else {
      // The first result releases the source. The next one confirms independent work.
      check(proof.answer === answerDigest, 'review-required');
    }
    await unchanged();
    return {request: digest(body), answer: answerDigest, evidence: proof.evidence, remaining,
      ...(stage === 'check' ? {verified: structuredClone(proof.verified)} : {})};
  }

  let checked = await prompt('check');
  if (!checked) {
    await move('checking-update', null, {correctedAt: record.revision, correctionReview}, messages);
    checked = await prompt('check');
    check(checked, 'recheck-latest-input');
  }
  await move('working', receiverId, {checked});
  const first = await prompt('next');
  await move('releasing', receiverId, {first});
  ensure();
  const release = await withSourceCheck(observation, current,
    {sourceId, receiverId, signal, record: structuredClone(record),
      ...(observation.connection ? {connectionId: observation.connection.id} : {})},
    controls => io.release(controls));
  check(matchesSource(release) && release.stopped === true && release.receiverId === receiverId &&
    (!observation.connection || release.connectionId === observation.connection.id) &&
    release.revision === record.revision && release.transferId === record.transfer.id &&
    text(release.evidence), 'source-still-needed');
  confirmExit();
  await move('continuing', receiverId, {released: release.evidence});
  const after = await prompt('after');
  await move('continued', receiverId, {after});
  ensure();
  return {state: 'continued', receiverId, transferId: record.transfer.id};
}

function selectedOptions(session, reason, include = () => true) {
  const config = session?.configOptions ?? [];
  check(Array.isArray(config), reason);
  const options = {};
  for (const option of config) {
    const category = option?.category;
    if (!include(category)) continue;
    const value = option?.currentValue;
    check(id(category) && id(value) && !Object.hasOwn(options, category) && category !== '__proto__', reason);
    options[category] = value;
  }
  return options;
}

// Compare the effective session, not the catalog of other models. Never
// recover a new controller from a stored count, a resume ID or a transcript.
function selected(session) {
  const options = selectedOptions(session, 'source-settings-unconfirmed');
  const model = session?.models?.currentModelId;
  const mode = session?.modes?.currentModeId;
  check([session?.sessionId, model, mode, options.model, options.mode, options.thought_level].every(id),
    'source-settings-unconfirmed');
  return {sessionId: session.sessionId, model, mode, options};
}

// The client delivers onLoaded at the exact reply boundary and keeps
// listening through the following usage update. Never store replay text.
// UTF-16 code units also match across chunks that split a surrogate pair.
function watchLoad(prior, settings) {
  const {invalidated, key, window, answer} = prior;
  const original = key.claimed.originals[0].text;
  const hash = createHash('sha256');
  let offset = 0, length = 0, replying = false, loaded = false, counted = false, done = false;
  const invalid = () => invalidated.abort();
  function onUpdate(params) {
    if (done || params?.sessionId !== key.sessionId || !params.update) return invalid();
    const {sessionUpdate: kind, content, used, size} = params.update;
    // Catalog and title metadata can arrive on either side of the reply.
    // Neither can stand in for a message, a setting or a usage receipt.
    if (['session_info_update', 'available_commands_update'].includes(kind) && content === undefined) return;
    if (loaded) {
      if (counted || kind !== 'usage_update' || used !== window.used || size !== window.size) return invalid();
      counted = true;
      return;
    }
    if (kind === 'agent_thought_chunk' && offset === original.length) {
      replying = true;
      return;
    }
    if (content?.type !== 'text' || typeof content.text !== 'string') return invalid();
    // Replayed text can be split around thoughts. Require the complete
    // original before any answer, including empty agent chunks. Never
    // accept another user message, even an empty one.
    if (kind === 'user_message_chunk' && !content.text.length) return invalid();
    if (kind === 'user_message_chunk' && !replying && original.startsWith(content.text, offset)) {
      offset += content.text.length;
    } else if (kind === 'agent_message_chunk' && offset === original.length) {
      replying = true;
      length += content.text.length;
      if (length > answer.length) return invalid();
      hash.update(content.text, 'utf16le');
    } else invalid();
  }
  function onLoaded(result) {
    if (done || loaded || !length || length !== answer.length || hash.digest('hex') !== answer.hash ||
      !same(settings, selected(result))) return invalid();
    loaded = true;
  }
  function finish(result) {
    done = true;
    check(loaded && counted && !invalidated.signal.aborted && same(settings, selected(result)),
      'replay-unconfirmed');
  }
  return {onUpdate, onLoaded, finish};
}

function bindConnection(client, identity, invalidated) {
  const {connectionId, cwd, version} = identity;
  function live() {
    if (invalidated.signal.aborted) return false;
    try {
      if (id(connectionId) && id(version) && text(cwd) && path.isAbsolute(cwd) &&
          client.connectionId === connectionId && client.cwd === cwd &&
          client.version === version) return !invalidated.signal.aborted;
    } catch { /* An unreadable connection cannot prove continuing ownership. */ }
    invalidated.abort();
    return false;
  }
  return {id: connectionId, live};
}

async function recoverSource(origin, old, fresh, prior, io, cancelled) {
  const {key, window, until, invalidated, record: ended} = prior;
  check(prior.answer && origin && !prior.reconnect && key.claimed.originals.length === 1 &&
    id(origin.connectionId) && old.connectionId === origin.connectionId && id(origin.version) &&
    id(fresh?.connectionId) && fresh.connectionId !== origin.connectionId && fresh.loadSession === true &&
    fresh.version === origin.version && text(origin.cwd) && path.isAbsolute(origin.cwd) &&
    fresh.cwd === origin.cwd && typeof io.reviewReconnect === 'function', 'source-reconnect-unavailable');
  const settings = selected(origin.session);
  check(settings.sessionId === key.sessionId, 'source-changed');
  const connectionId = fresh.connectionId;
  const connection = bindConnection(fresh, {...origin, connectionId}, invalidated);
  return withinWindow(until, async (deadline, current) => {
    const signal = AbortSignal.any([deadline, invalidated.signal, cancelled]);
    const active = () => current() && !signal.aborted && connection.live();
    check(active(), 'source-or-request-changed');
    const record = structuredClone(await io.read({signal}));
    validate(record, key);
    check(active() && record.owner === key.sessionId && record.transfer === null &&
      (same(ended, record) || progressOnly(ended, record) ||
      correction({...ended, progress: record.progress}, record)), 'source-changed');
    // A replay cannot distinguish a clean disconnect from rollback after
    // an uncertain dispatch. The owner must retain the original outbound
    // history independently and attest the same revision on both sides.
    check(record.originals.length <= 2, 'recheck-latest-input');
    const pending = record.originals[1];
    const unanswered = pending ? {originalId: pending.id, request: digest(pending.text)} : null;
    const binding = {taskId:key.taskId, sourceId:key.sessionId, turnId:key.turnId,
      authorityRef:record.route.authorityRef, revision:record.revision, request:key.sourceRequest.request,
      previousConnectionId:origin.connectionId, connectionId, version:origin.version, cwd:origin.cwd,
      settings, window, unanswered};
    async function review(stage) {
      check(active(), 'source-or-request-changed');
      const result = structuredClone(await io.reviewReconnect({stage, signal,
        binding:structuredClone(binding), record:structuredClone(record)}));
      check(active() && result?.stage === stage && same(result.binding, binding) &&
        result.priorClosed === true && result.exclusive === true && result.paused === false &&
        text(result.lineageRef) && result.unanswered === (pending ? 'never-dispatched' : 'none') &&
        result.pendingEffects === false && text(result.evidence), 'reconnect-review-required');
      check(same(record, await io.read({signal})) && active(), 'source-changed');
      return result;
    }
    const before = await review('before-load');
    const observer = watchLoad(prior, settings);
    const params = {sessionId:key.sessionId, cwd:origin.cwd, mcpServers:[]};
    const reply = await dispatch(fresh, params, record, active, {signal,
      sourceGuard:structuredClone(binding), onLoaded:observer.onLoaded, onUpdate:observer.onUpdate}, 'session/load');
    observer.finish(reply);
    const after = await review('after-load');
    check(active() && before.lineageRef === after.lineageRef, 'source-changed');
    check(text(after.capacityRef), 'current-capacity-required');
    // The confirmed revision guards against rollback. The answer's record
    // still identifies the originals already covered by the last estimate.
    return {connection, confirmed:record, reconnect:{connectionId, previousConnectionId:origin.connectionId,
      revision:record.revision, lineageRef:after.lineageRef, unanswered,
      before:before.evidence, after:after.evidence, capacityRef:after.capacityRef}};
  }, true);
}

// For an existing text client, handle the ordinary request itself. Reserve
// that dispatch exactly once, even across caller restarts. The client still
// enforces the task's writer fence and its own request deadline on the wire.
function sourceTurn(source, client, io) {
  return sourceFlow(source, client, io);
}

// Both dispatch styles consume the same live observation exactly once.
// A watcher can arrange transfer. It never dispatches on the original wire.
function sourceFlow(source, client, io, watching) {
  const {taskId, sessionId, timeoutMs} = source;
  const origin = !watching && source.origin ? structuredClone(source.origin) : null;
  const invalidated = new AbortController();
  const initial = origin && bindConnection(client, origin, invalidated);
  const first = {turnId: source.turnId, originalId: source.originalId};
  let started = false, previous;
  const turns = new Set();
  function stop(err, signal) {
    const continuity = hold(stopCode(err));
    if (signal?.aborted) continuity.cancellationObserved = true;
    return {continuity};
  }

  function message({turnId, originalId}, params) {
    const msg = structuredClone(params);
    const input = msg?.prompt?.[0];
    check([taskId, sessionId, turnId, originalId].every(id) && !turns.has(turnId) && count(timeoutMs) &&
      timeoutMs && timeoutMs <= 2147483647 && msg?.sessionId === sessionId &&
      input?.type === 'text' && text(input.text) &&
      same(msg, {sessionId, prompt: [{type: 'text', text: input.text}]}), 'unconfirmed-source');
    return {msg, request: {turnId, originalId, request: digest(input.text)}};
  }

  async function register({request}, before, signal, prior, inputReview) {
    const {turnId} = request;
    const connection = prior?.connection ?? initial;
    const live = () => !signal?.aborted && (!prior || performance.now() < prior.until) &&
      (!connection || connection.live());
    check(live() && count(before.revision) && count(before.revision + 1), 'unconfirmed-source');
    checkLimit(before, true);
    const sourceRequest = {...request};
    const claimed = {...before, revision: before.revision + 1, turnId, sourceRequest};
    if (prior) {
      const old = before.sourceRequest;
      sourceRequest.previous = {turnId: old.turnId, originalId: old.originalId, request: old.request};
      sourceRequest.inputReview = inputReview;
      sourceRequest.window = prior.window;
      if (prior.reconnect) sourceRequest.reconnect = structuredClone(prior.reconnect);
      claimed.budget = followUpBudget(before.budget, inputReview);
    }
    turns.add(turnId);
    check(await withSourceCheck({connection}, live, {signal}, controls =>
      io.compareAndSet(structuredClone(before), structuredClone(claimed), controls)) === true &&
      live(), 'ownership-unresolved');
    return claimed;
  }

  async function send({msg}, claimed, cancelled, onUpdate, prior) {
    // Late events invalidate the whole connection. The original sample
    // limits registration and dispatch, not the new request's wire lifetime.
    const connection = prior?.connection ?? initial;
    const signal = AbortSignal.any([invalidated.signal, cancelled].filter(Boolean));
    const {turnId, sourceRequest} = claimed;
    const observer = observeSource({taskId, sessionId, turnId, timeoutMs, sourceRequest, signal: cancelled,
      captureAnswer: !!origin && !prior},
      io, claimed, snapshot => { previous = {...snapshot, connection}; }, invalidated, connection);
    // Check after reservation cleanup and observer setup. The client must
    // use this revision in its local writer fence at the actual wire send.
    const sourceGuard = {taskId, sourceId: sessionId, turnId, revision: claimed.revision,
      authorityRef: claimed.route?.authorityRef, request: sourceRequest.request};
    check(!signal?.aborted, 'ownership-unresolved');
    const live = prior ? await withinWindow(prior.until, deadline =>
      io.read({signal: AbortSignal.any([signal, deadline])}), false) : await io.read({signal});
    check(same(claimed, live) && !signal?.aborted &&
      (!prior || performance.now() < prior.until), 'ownership-unresolved');
    const ready = () => !signal?.aborted && (!prior || performance.now() < prior.until) &&
      (!connection || connection.live());
    const result = await dispatch(client, msg, claimed, ready, {signal, sourceGuard, onUpdate(event) {
      observer.update(event);
      onUpdate?.(event);
    }});
    return {result, continuity: await observer.finish(result)};
  }

  async function prompt(params, {signal, onUpdate} = {}) {
    if (started) return {continuity: hold('already-started')};
    started = true;
    try {
      const data = message(first, params);
      const before = structuredClone(await io.read({signal}));
      check(unpaused(before), 'source-paused');
      // Only source prerequisites belong here. The receiver model and
      // forecast are checked after the source has had its ordinary turn.
      check(before.taskId === taskId && before.sourceId === sessionId && before.turnId === first.turnId &&
        before.owner === sessionId && before.transfer === null && before.sourceRequest == null &&
        text(before.route?.authorityRef) && distinctOriginals(before.originals), 'unconfirmed-source');
      const last = before.originals.at(-1);
      check(last.id === first.originalId && last.text === data.msg.prompt[0].text, 'unconfirmed-source');
      return await send(data, await register(data, before, signal), signal, onUpdate);
    } catch (err) { return stop(err, signal); }
  }

  // A lost wire consumes the same observation as next. A failed or
  // uncertain load grants no retry and never resends the previous work.
  prompt.reconnect = async (fresh, {signal} = {}) => {
    const prior = previous;
    if (!prior) return hold('no-live-source-window');
    previous = undefined;
    let active = signal;
    try {
      active = AbortSignal.any([signal, prior.cancelled].filter(Boolean));
      const receipt = await recoverSource(origin, client, fresh, prior, io, active);
      check(!active.aborted && !prior.invalidated.signal.aborted && performance.now() < prior.until &&
        receipt.connection.live(), 'source-or-request-changed');
      client = fresh;
      previous = {...prior, ...receipt, cancelled:active};
      return {state:'restored'};
    } catch (err) { return stop(err, active).continuity; }
  };

  // The owner appends an original before calling next. Consume one live
  // observation once. If it is tight, the receiver sees the new input as
  // pending and the original request remains the last answered one.
  prompt.next = async (identity, params, {signal, onUpdate} = {}) => {
    const prior = previous;
    if (!prior) return {continuity: hold('no-live-source-window')};
    let active = signal;
    try {
      const data = message(identity, params);
      const {key, window, until, invalidated, cancelled, record: ended} = prior;
      const confirmed = prior.confirmed ?? ended;
      // An old delivery can arrive after a later stay. It has no claim
      // on the window that belongs to the next distinct original.
      // A newly attached watcher also knows the previous registered turn.
      check(data.request.turnId !== key.sourceRequest.previous?.turnId &&
        !key.claimed.originals.some(item => item.id === data.request.originalId) &&
        previous === prior, 'unconfirmed-source');
      previous = undefined;
      active = AbortSignal.any([cancelled, signal].filter(Boolean));
      check(!prior.connection || prior.connection.live(), 'source-changed');
      let ready, nextBudget;
      const pending = {
        connection: prior.connection,
        sourceOnly: prior.sourceOnly,
        transferAuthorizedBy: prior.transferAuthorizedBy,
        request: data.request,
        ended, estimate: prior.estimate,
        verify(record) {
          const last = record.originals.at(-1);
          check(record.originals.length === key.claimed.originals.length + 1 &&
            last.id === data.request.originalId && last.text === data.msg.prompt[0].text &&
            (same(confirmed, record) || progressOnly(confirmed, record) ||
             correction({...confirmed, progress: record.progress}, record)),
            'recheck-latest-input');
        // The 128 KiB bound is for receiver messages. A local follow-up
        // still needs an approved estimate and a live transport.
        },
        async stay(record, review, bounded) {
          check(review, 'correction-review-required');
          if (watching) nextBudget = followUpBudget(record.budget, review);
          else ready = await register(data, record, bounded, prior, review);
        },
      };
      const continuity = await decide(key, io, window, until, invalidated, active, pending);
      if (continuity.state !== 'stay') return {continuity};
      if (watching) return {continuity: {...continuity, nextBudget}};
      return await send(data, ready, active, onUpdate, prior);
    } catch (err) { return stop(err, active); }
  };
  if (watching) {
    turns.add(source.turnId);
    const observer = observeSource(source, io, watching.claimed, snapshot => { previous = snapshot; }, invalidated);
    return {...observer, next: prompt.next};
  }
  return prompt;
}

// Observe one authenticated ACP request, with or without handoff support.
// Keep only call IDs and outcomes. The client knows what its UI already
// reported, which permissions it answered and what reached the target.
function watchToolFailures({sessionId, requestId, signal}) {
  let active = text(sessionId) && (text(requestId) || Number.isSafeInteger(requestId));
  const calls = new Map();
  const silent = new Map();
  const hasSpeech = messageVisibility();
  let failures = 0, atLastText = 0;
  const reasons = new Set(active ? [] : ['unbound-request']);
  let finished = false;

  function update(params) {
    if (!active) return;
    const u = params?.update;
    if (!u || params.sessionId !== sessionId) {
      reasons.add('unbound-update');
      active = false;
      return;
    }
    if (u.sessionUpdate === 'agent_message_chunk') {
      // Non-text output may be visible. Do not guess its meaning.
      if (u.content?.type !== 'text' || typeof u.content.text !== 'string') {
        if (silent.size) reasons.add('visibility-unknown');
        silent.clear();
      } else if (silent.size && u.content.text) {
        const chunk = u.content.text;
        if (hasSpeech(chunk)) {
          // A visible pair can straddle a new failure. Only calls that
          // preceded both halves received that character after failing.
          if (visible(chunk)) silent.clear();
          else for (const [id, order] of silent) {
            if (order > atLastText) break;
            silent.delete(id);
          }
        }
        atLastText = failures;
      }
      return;
    }
    if (u.sessionUpdate !== 'tool_call' && u.sessionUpdate !== 'tool_call_update') return;
    const call = u.toolCallId;
    if (!text(call)) { reasons.add('missing-call-id'); return; }
    const start = u.sessionUpdate === 'tool_call';
    const previous = calls.get(call);
    // Sparse updates can add metadata after a terminal status.
    if (!start && previous && (u.status == null ||
        (previous === 'failed' || previous === 'completed') && previous === u.status)) return;
    if (start ? previous !== undefined : previous !== 'open') {
      calls.set(call, 'unknown');
      silent.delete(call);
    } else if (u.status === 'failed' || u.status === 'completed') {
      calls.set(call, u.status);
      if (u.status === 'failed') silent.set(call, ++failures);
    } else {
      const open = u.status == null || u.status === 'pending' || u.status === 'in_progress';
      calls.set(call, open ? 'open' : 'unknown');
    }
  }

  // This is an account of the observed stream, never a statement about
  // the target. Speech or a client notification can end silence without
  // resolving a failed edit. A withdrawn request is not a user rejection.
  function finishReport(result, handled = () => false) {
    if (finished) return {failed: [], completed: [], silent: [], uncertain: [], reasons: ['already-finished']};
    finished = true;
    const report = active && !signal?.aborted && result?.stopReason === 'end_turn';
    active = false;
    if (signal?.aborted) reasons.add('aborted');
    else if (result?.stopReason === 'cancelled') reasons.add('cancelled');
    else if (result?.stopReason !== 'end_turn') reasons.add('turn-unconfirmed');
    const ref = toolCallId => ({sessionId, requestId, toolCallId});
    const failed = [], completed = [], uncertain = [];
    for (const [id, status] of calls) {
      if (status === 'failed') failed.push(ref(id));
      if (status === 'completed') completed.push(ref(id));
      if (status === 'unknown' || status === 'open') {
        uncertain.push(ref(id));
        reasons.add(status + '-call');
      }
    }
    const pending = report ? [...silent.keys()] : [];
    silent.clear();
    calls.clear();
    // Only explicit, synchronous confirmation can suppress a notice.
    // Keep the actual call separate from any mutable callback argument.
    const needsNotice = call => {
      try {
        const shown = handled({...call});
        if (typeof shown === 'boolean') return !shown;
        if (typeof shown?.then === 'function') Promise.resolve(shown).catch(() => {});
      } catch { /* the UI did not confirm its notification */ }
      reasons.add('notification-unconfirmed');
      return true;
    };
    return {failed, completed, silent: pending.map(ref).filter(needsNotice),
      uncertain, reasons: [...reasons]};
  }
  function finish(result, handled) {
    return finishReport(result, handled).silent;
  }
  return {update, finish, finishReport};
}

module.exports = {watchTurn, sourceTurn, watchToolFailures};
