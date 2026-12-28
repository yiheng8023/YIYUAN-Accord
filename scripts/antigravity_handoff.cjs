// Client-side Antigravity ACP adapter. No hook activation, process discovery,
// file access or grants. The existing controller owns the store and transport.
'use strict';

const {isDeepStrictEqual: same} = require('node:util');
const {performance} = require('node:perf_hooks');
const {createHash, randomUUID} = require('node:crypto');
const path = require('node:path');

const digest = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');
const count = n => Number.isSafeInteger(n) && n >= 0;
const text = s => typeof s === 'string' && s.trim().length > 0 && !s.includes('\0');
const id = s => text(s) && s.length <= 256 && !/[\s\p{C}\p{Z}]/u.test(s);
const validWindow = u => count(u.used) && count(u.size) && u.size > 0 && u.used <= u.size;
const forecast = b => b.next + b.anticipated + b.reserve;
const hold = reason => ({state: 'hold', reason});

class Stop extends Error {}
function check(condition, reason) {
  if (!condition) throw new Stop(reason);
}

function validate(s, source) {
  check(s && s.taskId === source.taskId && s.sourceId === source.sessionId &&
    s.turnId === source.turnId && count(s.revision), 'source-changed');
  const {originals, route, budget} = s;
  check(Array.isArray(originals) && originals.length && originals.every(v => id(v?.id) && text(v.text)) &&
    new Set(originals.map(v => v.id)).size === originals.length &&
    [s.progress, s.next, s.after].every(text), 'missing-originals-or-work');
  if (source.sourceRequest) {
    const request = source.sourceRequest;
    check(same(s.sourceRequest, request) && originals.some(v => v.id === request.originalId &&
      digest(v.text) === request.request), 'source-changed');
  }
  check(route?.textOnly === true && text(route.authorityRef) && text(route.cwd) && path.isAbsolute(route.cwd) &&
    [route.version, route.model, route.mode].every(id) && Array.isArray(route.excluded) &&
    route.excluded.every(id), 'independent-route-unavailable');
  check(text(budget?.sourceRef) && [budget.next, budget.anticipated, budget.reserve].every(count) &&
    budget.next && budget.reserve && count(budget.next + budget.anticipated + budget.reserve), 'forecast-unknown');
}

// Only the attested originals and task-specific material go to the receiver.
// The work instructions can change while the first read-only check is running.
function requestText(record, stage) {
  const scope = 'Use the authorized originals in order. Check roles, work order, corrections, pauses and unresolved effects. ' +
    'Progress is fallible. Only return text. No tools, files, sending, delegation or changes to permissions. ';
  const request = stage === 'check'
    ? 'Read only. State the corrected goal, roles, restrictions, unresolved effects and next safe action. Flag missing evidence.'
    : 'Do the following authorized work in your answer. Respect all pauses. ' + record[stage];
  const originals = record.originals.map(({id, text}) => ({id, text}));
  const body = JSON.stringify({originals, progress: record.progress});
  const message = scope + request + '\n' + body;
  check(Buffer.byteLength(message) <= 128 * 1024, 'material-too-large');
  return message;
}

// A correction can revise the work, but it cannot silently replace the
// permission, earlier instructions, forecast or any other record field.
function correction(before, latest) {
  return latest.revision > before.revision && latest.originals.length > before.originals.length &&
    same(latest.originals.slice(0, before.originals.length), before.originals) &&
    same(latest, {...before, revision: latest.revision, originals: latest.originals,
      next: latest.next, after: latest.after});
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
    (same(latest, {...ended, revision: latest.revision}) || correction(ended, latest));
}

function reasonToMove(record, window) {
  const {budget, limit} = record;
  const span = forecast(budget);
  check(span < window.size, 'shorter-work-span-needed');
  checkLimit(record);
  const exhausted = limit && limit.used === limit.allowed;
  if (!exhausted && span < window.size - window.used) return null;
  for (const stage of ['check', 'next', 'after']) requestText(record, stage);
  return exhausted ? 'source-turn-limit' : 'forecast';
}

// Attach before the ordinary source turn. Feed that one request's native
// notifications in order and call finish on its authenticated terminal reply.
function watchTurn(source, io, claimed = null) {
  const {taskId, sessionId, turnId, timeoutMs} = source;
  const key = {taskId, sessionId, turnId, sourceRequest: source.sourceRequest, claimed};
  let used, size, answered = false, blocked = false, ended = false;
  const invalidated = new AbortController();
  function update(params) {
    if (ended) { invalidated.abort(); return; }
    if (params?.sessionId !== sessionId || !params?.update) { blocked = true; return; }
    const u = params.update;
    if (u.sessionUpdate === 'usage_update') {
      if (!validWindow(u)) blocked = true;
      used = u.used;
      size = u.size;
    } else if (u.sessionUpdate === 'agent_message_chunk' || u.sessionUpdate === 'agent_thought_chunk') {
      // A new session can announce zero before doing the work. A window
      // that predates the last output cannot speak for the completed turn.
      used = undefined;
      if (u.sessionUpdate === 'agent_message_chunk') {
        if (u.content?.type !== 'text' || typeof u.content.text !== 'string') blocked = true;
        else if (text(u.content.text)) answered = true;
      }
    } else if (!['session_info_update', 'available_commands_update'].includes(u.sessionUpdate)) {
      // No ownership transfer over an unexamined tool call or mode change.
      blocked = true;
    }
  }

  async function finish(result) {
    if (ended) return hold('already-ended');
    ended = true;
    if (blocked || source.signal?.aborted || result?.stopReason !== 'end_turn' || !answered || !used ||
        !size || ![taskId, sessionId, turnId].every(id) ||
        !count(timeoutMs) || !timeoutMs || timeoutMs > 2147483647) return hold('unconfirmed-source');
    const controller = new AbortController();
    const signal = source.signal ? AbortSignal.any([source.signal, controller.signal]) : controller.signal;
    const until = performance.now() + timeoutMs;
    let timer;
    try {
      const timeout = new Promise((_, reject) => {
        timer = setTimeout(() => { controller.abort(); reject(new Stop('outcome-unknown')); }, timeoutMs);
      });
      const current = () => !signal.aborted && performance.now() < until;
      return await Promise.race([observedTransfer(key, io, {used, size}, signal, current, invalidated), timeout]);
    } catch (err) {
      return hold(err instanceof Stop ? err.message : 'outcome-unknown');
    } finally {
      clearTimeout(timer);
      controller.abort();
    }
  }

  return {update, finish};
}

// An in-flight commit can land after its basis was withdrawn. Stop business
// work immediately. Only annotate the exact record observed on readback,
// under the original deadline. Do not retry a business effect or undo a grant.
async function observedTransfer(source, io, window, deadline, current, invalidated) {
  const signal = AbortSignal.any([deadline, invalidated.signal]);
  let attempted;
  try {
    const result = await transfer(source, io, window, {signal, current,
      invalidate: () => invalidated.abort(), remember: next => { attempted = next; }});
    check(!signal.aborted && current(), 'source-or-request-changed');
    return result;
  } finally {
    if (invalidated.signal.aborted && attempted && current() && count(attempted.revision + 1)) {
      const actual = await io.read({signal: deadline});
      if (current() && same(actual, attempted)) {
        const transfer = {...attempted.transfer, observedPhase: attempted.transfer.phase, phase: 'recheck'};
        const held = {...attempted, revision: attempted.revision + 1, transfer};
        check(await io.compareAndSet(structuredClone(attempted), held, {signal: deadline}) === true,
          'ownership-unresolved');
      }
    }
  }
}

async function transfer(source, io, window, {signal, current, invalidate, remember}) {
  const {sessionId: sourceId} = source;
  const ensure = () => check(!signal.aborted && current(), 'source-or-request-changed');
  const read = async () => {
    ensure();
    const snapshot = structuredClone(await io.read({signal}));
    ensure();
    validate(snapshot, source);
    return snapshot;
  };
  let record = await read();
  check(!source.claimed || followsRequest(source.claimed, record), 'source-changed');
  check(record.owner === sourceId && record.transfer === null, 'ownership-unresolved');
  const {route} = record;
  const reason = reasonToMove(record, window);
  if (!reason) return {state: 'stay'};
  const unchanged = async () => check(same(await read(), record), 'recheck-latest-input');
  // Both sides must use the same persistent compare-and-set as their write
  // fence. Never retry a reservation, prompt or release after a lost reply.
  async function move(phase, owner, change) {
    ensure();
    const next = {...record, revision: record.revision + 1, owner,
      transfer: {...record.transfer, ...change, phase}};
    remember(next);
    check(count(next.revision) && await io.compareAndSet(structuredClone(record), structuredClone(next),
      {signal}) === true, 'ownership-unresolved');
    record = next;
    await unchanged();
  }

  await move('opening', null, {id: randomUUID(), window, sourceId, reason});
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
  check(id(receiverId) && receiverId !== sourceId && !route.excluded.includes(receiverId) &&
    session.modes?.currentModeId === route.mode && session.models?.currentModelId === route.model,
    'different-receiver-or-settings');
  await move('checking', null, {receiverId});

  async function prompt(stage) {
    await unchanged();
    const body = requestText(record, stage);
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
    ensure();
    const result = await client.request('session/prompt', {
      sessionId: receiverId, prompt: [{type: 'text', text: body}],
    }, {signal, onUpdate});
    done = true;
    check(!invalid && result?.stopReason === 'end_turn' && text(answer), 'unverified-receiver-result');
    const latest = await read();
    // Reserve a complete span for the next prompt, including a possible
    // correction. Never retire the source on its own capacity estimate.
    check(remaining !== undefined && (stage === 'after' || remaining > forecast(latest.budget)),
      'receiver-capacity-unconfirmed');
    if (stage === 'check' && !same(latest, record)) {
      // Only append-only corrections from the same caller may refresh this
      // read-only request. Never replay either piece of work.
      check(correction(record, latest), 'source-changed');
      check(reasonToMove(latest, window) === reason, 'forecast-changed');
      record = latest;
      return null;
    }
    check(same(latest, record), 'recheck-latest-input');
    ensure();
    const proof = await io.review({signal, stage, text: answer, record: structuredClone(record)});
    check(proof?.decision === 'allow' && proof.stage === stage && proof.receiverId === receiverId &&
      proof.transferId === record.transfer.id && proof.revision === record.revision &&
      text(proof.evidence), 'review-required');
    await unchanged();
    return {request: digest(body), answer: digest(answer), evidence: proof.evidence, remaining};
  }

  let checked = await prompt('check');
  if (!checked) {
    await move('checking-update', null, {correctedAt: record.revision});
    checked = await prompt('check');
    check(checked, 'recheck-latest-input');
  }
  await move('working', receiverId, {checked});
  const first = await prompt('next');
  await move('releasing', receiverId, {first});
  ensure();
  const release = await io.release({sourceId, receiverId, signal, record: structuredClone(record)});
  check(release?.stopped === true && release.sourceId === sourceId && release.receiverId === receiverId &&
    release.revision === record.revision && release.transferId === record.transfer.id &&
    text(release.evidence), 'source-still-needed');
  await move('continuing', receiverId, {released: release.evidence});
  const after = await prompt('after');
  await move('continued', receiverId, {after});
  ensure();
  return {state: 'continued', receiverId, transferId: record.transfer.id};
}

// For an existing text client, handle the ordinary request itself. Reserve
// that dispatch exactly once, even across caller restarts. The client still
// enforces the task's writer fence and its own request deadline on the wire.
function sourceTurn(source, client, io) {
  const {taskId, sessionId, turnId, originalId, timeoutMs} = source;
  let started = false;
  return async (params, {signal, onUpdate} = {}) => {
    if (started) return {continuity: hold('already-started')};
    started = true;
    try {
      const msg = structuredClone(params);
      const input = msg?.prompt?.[0];
      check([taskId, sessionId, turnId, originalId].every(id) && count(timeoutMs) &&
        timeoutMs && timeoutMs <= 2147483647 && msg?.sessionId === sessionId &&
        input?.type === 'text' && text(input.text) &&
        same(msg, {sessionId, prompt: [{type: 'text', text: input.text}]}), 'unconfirmed-source');
      const before = structuredClone(await io.read({signal}));
      const last = before?.originals?.at(-1);
      check(!signal?.aborted && before?.taskId === taskId && before.sourceId === sessionId &&
        before.turnId === turnId && before.owner === sessionId && before.transfer === null &&
        before.sourceRequest == null && last?.id === originalId && last.text === input.text &&
        count(before.revision) && count(before.revision + 1), 'unconfirmed-source');
      checkLimit(before, true);
      const sourceRequest = {turnId, originalId, request: digest(input.text)};
      const claimed = {...before, revision: before.revision + 1, sourceRequest};
      check(await io.compareAndSet(structuredClone(before), structuredClone(claimed), {signal}) === true &&
        same(claimed, await io.read({signal})) && !signal?.aborted, 'ownership-unresolved');
      const observer = watchTurn({taskId, sessionId, turnId, timeoutMs, sourceRequest, signal}, io, claimed);
      const result = await client.request('session/prompt', msg, {signal, onUpdate(event) {
        observer.update(event);
        onUpdate?.(event);
      }});
      return {result, continuity: await observer.finish(result)};
    } catch (err) {
      return {continuity: hold(err instanceof Stop ? err.message : 'outcome-unknown')};
    }
  };
}

module.exports = {watchTurn, sourceTurn};
