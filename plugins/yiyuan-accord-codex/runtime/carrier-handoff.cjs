'use strict';

// Callable Codex carrier handoff adapter.
//
// The caller is a trusted, serialized host controller that already owns an
// initialized App Server connection, authentication, model/token budgets and
// ordered event delivery, and that survives both carriers. This module never
// starts or closes a process, discovers a Desktop connection, sets Goal/Plan,
// supplies storage, retries an ambiguous native effect, or archives/deletes a
// thread. Plan deadlines are absolute Unix milliseconds; callbacks receive the
// corresponding performance.now() deadline. Callbacks must be receiver-free or
// pre-bound. Hidden callback routing remains the trusted controller's duty and
// is not authenticated here. The recorder is the cooperating writer authority;
// it must arbitrate the pre-owned scope across controllers and restarts, but is
// not an OS lock and cannot assign scope authority the caller does not own.

const crypto = require('node:crypto');
const {performance} = require('node:perf_hooks');

const MAX_TEXT = 1024 * 1024;
const MAX_REF = 4096;
const MAX_TIMER_MS = 0x7fffffff;

// No pending original is also a binding. An owner may learn of a queued
// correction before the native connection receives a corresponding event.
function matchesPendingInput(report, expected = null) {
  return report != null && (Object.hasOwn(report, 'pendingInputSha256')
    ? report.pendingInputSha256 : null) === expected;
}

// A user can steer the same turn without starting another one. A model,
// settings or context change also invalidates a decision made on the old
// source. The caller first matches the thread on its bound connection.
function sourceBasisChanged({method, params}) {
  if (method === 'item/started' || method === 'item/completed') {
    return ['userMessage', 'contextCompaction'].includes(params?.item?.type);
  }
  if (method === 'rawResponseItem/completed') {
    return params?.item?.type === 'message' && params.item.role === 'user';
  }
  return ['model/rerouted', 'thread/compacted', 'thread/settings/updated',
    'thread/archived', 'thread/deleted', 'thread/reverted', 'thread/queue/changed',
    'thread/goal/updated', 'thread/goal/cleared', 'thread/attachment/updated',
    'thread/project/updated', 'thread/environment/connected', 'thread/environment/disconnected',
  ].includes(method);
}

const ALLOWED_METHODS = new Set([
  'thread/read',
  'thread/turns/list',
  'turn/interrupt',
  'thread/start',
  'turn/start',
  'thread/resume',
  'thread/unsubscribe',
]);

class CarrierHandoffError extends Error {
  constructor(code, message, options = {}) {
    super(message);
    this.name = 'CarrierHandoffError';
    this.code = code;
    this.reason = message;
    this.stage = options.stage || 'unknown';
    this.transferId = options.transferId || null;
    this.reconciliationRequired = options.reconciliationRequired === true;
    this.details = immutable(options.details || {});
    this.state = immutable(options.state || {});
  }
}

class CallbackDeadline extends Error {
  constructor(label) {
    super(`${label} callback deadline exceeded`);
    this.name = 'CallbackDeadline';
  }
}

function fail(code, message, options) {
  throw new CarrierHandoffError(code, message, options);
}

function plainObject(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

function cloneData(value, seen = new Set()) {
  if (value === null || typeof value === 'string' || typeof value === 'boolean') return value;
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) throw new TypeError('non-finite data');
    return value;
  }
  if (typeof value !== 'object') throw new TypeError('non-data value');
  if (seen.has(value)) throw new TypeError('cyclic data');
  seen.add(value);
  let copy;
  if (Array.isArray(value)) {
    copy = value.map((item) => cloneData(item, seen));
  } else {
    if (!plainObject(value)) throw new TypeError('non-plain data object');
    copy = {};
    for (const [key, item] of Object.entries(value)) {
      if (item === undefined) throw new TypeError(`undefined data field: ${key}`);
      Object.defineProperty(copy, key, {
        value: cloneData(item, seen), enumerable: true, writable: true, configurable: true,
      });
    }
  }
  seen.delete(value);
  return copy;
}

function freezeDeep(value) {
  if (value && typeof value === 'object' && !Object.isFrozen(value)) {
    for (const item of Object.values(value)) freezeDeep(item);
    Object.freeze(value);
  }
  return value;
}

function immutable(value) {
  return freezeDeep(cloneData(value));
}

function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value && typeof value === 'object') {
    return `{${Object.keys(value).sort().map((key) =>
      `${JSON.stringify(key)}:${canonical(value[key])}`).join(',')}}`;
  }
  return JSON.stringify(value);
}

function digest(value) {
  return crypto.createHash('sha256').update(canonical(value)).digest('hex');
}

// Native user text can omit empty annotations or use either wire spelling.
// Keep nonempty annotations and every other field in the comparison.
function normalizedUserPart(part) {
  if (part?.type !== 'text') return part;
  const text = {...part};
  for (const key of ['text_elements', 'textElements']) {
    if (Array.isArray(text[key]) && text[key].length === 0) delete text[key];
  }
  return text;
}

// Only the exact single text message is recoverable by this plain-text protocol.
function nativeInput(turn) {
  if (!Array.isArray(turn?.items) || ![undefined, 'full'].includes(turn.itemsView)) return null;
  const messages = turn.items.filter(item => item?.type === 'userMessage');
  if (messages.length !== 1) return null;
  const content = messages[0].content, input = content?.[0]?.text;
  if (typeof input !== 'string' || !input.trim() || input.length > MAX_TEXT) return null;
  return Array.isArray(content) && content.length === 1 &&
    canonical(normalizedUserPart(content[0])) === canonical({type: 'text', text: input}) ? input : null;
}

// Bind every item, including identities, answers and tool effects.
function receiverItemDigest(item) {
  if (item?.type !== 'userMessage' || !Array.isArray(item.content)) return digest(item);
  return digest({...item, content: item.content.map(normalizedUserPart)});
}

// A native summary can omit earlier items. A complete view must
// contain the same items in order, including their identities.
function matchesReceiverItems(actual, expected, full) {
  if (full) return expected.length === actual.length && expected.every((v, i) => actual[i] === v);
  let next = 0;
  for (const value of actual) if (expected[next] === value) next++;
  return next === expected.length;
}

function receiverHistoryDigest(turns) {
  return digest(turns.map(turn => {
    const view = {...turn};
    if (view.metadata === null) delete view.metadata;
    if (view.itemsView === 'full') delete view.itemsView;
    view.items = turn.items.map(receiverItemDigest);
    return digest(view);
  }));
}

function receiverHistoryOf(turns) {
  return {length: turns.length, digest: receiverHistoryDigest(turns)};
}

function matchesReceiverHistory(saved, turns, allowNext = false) {
  // Earlier transfers and custom transports may lack a full native read.
  if (saved === undefined) return true;
  return plainObject(saved) && (saved.length === turns.length || allowNext && saved.length === turns.length - 1) &&
    saved.digest === receiverHistoryDigest(turns.slice(0, saved.length));
}

function matchesIntakes(saved, turns, targetId, plan) {
  return saved.every((item, i) => item?.threadId === targetId && item.turnId === turns[i]?.id &&
    typeof item.input === 'string' && item.inputDigest === digest(item.input) &&
    (i !== 0 || item.input === plan.handoffText) && nativeInput(turns[i]) === item.input);
}

function matchesReviewedInput(state, plan, input) {
  const saved = state.intakeTurns;
  if (!Array.isArray(saved) || !saved.length || typeof input !== 'string' ||
      !input.trim() || input.length > MAX_TEXT) return false;
  const last = saved.at(-1);
  if (last?.threadId !== state.target.threadId || last.turnId !== state.intakeTurn?.turnId ||
      typeof last.input !== 'string' || last.inputDigest !== digest(last.input)) return false;
  if (saved.length === 1) {
    return !Object.hasOwn(state, 'continuationRevision') && input === plan.continuation.input;
  }
  const revision = state.continuationRevision, reviewed = state.verification?.accepted;
  return plainObject(revision) && revision.intakeTurnId === last.turnId &&
    revision.intakeDigest === last.inputDigest && revision.inputDigest === digest(input) &&
    Array.isArray(reviewed) && reviewed.length === saved.length &&
    typeof revision.sourceRef === 'string' && Boolean(revision.sourceRef.trim()) &&
    revision.sourceRef === reviewed.at(-1);
}

function matchesCompletedHistory(state, plan, turns, continuationId, {reconciling = false} = {}) {
  const saved = state.intakeTurns;
  if (!Array.isArray(saved) || !Array.isArray(turns) || turns.length !== saved.length + 1 ||
      turns.some(t => !consistentTurn(t, state.target.threadId) || t.status !== 'completed' || typeof t.id !== 'string' || !t.id.trim()) ||
      new Set(turns.map(t => t.id)).size !== turns.length || turns.at(-1).id !== continuationId) return false;
  return matchesIntakes(saved, turns, state.target.threadId, plan) &&
    matchesReviewedInput(state, plan, nativeInput(turns.at(-1))) &&
    matchesReceiverHistory(state.receiverHistory, turns, reconciling);
}

// The paginated host can explicitly report that storage does not exist
// before the first user message. Keep that distinct from an empty page,
// missing history and every other RPC failure.
class BeforeFirstMessage extends Error {
  constructor(threadId, check) {
    super('new receiver awaiting its first user message');
    this.threadId = threadId;
    Object.defineProperty(this, 'check', {value: check});
  }
}

function sameNewHeader(left, right) {
  // Before materialization all three timestamps are synthesized together
  // from the read clock. Nothing else, including identity, may drift.
  function withoutClock(thread) {
    const {createdAt, updatedAt, recencyAt, ...rest} = thread;
    return Number.isSafeInteger(createdAt) && createdAt > 0 &&
      createdAt === updatedAt && createdAt === recencyAt ? rest : null;
  }
  const a = withoutClock(left), b = withoutClock(right);
  return a && b && right.createdAt >= left.createdAt && canonical(a) === canonical(b);
}

// Recovery needs the ordered inputs, not a thread preview. Use one full
// turn per frame and the caller's original deadline / connection guard.
// Compare a second pass when the host has no usable snapshot guarantee.
async function readRecoveryThread(threadId, request, {fresh = false, onBeforeFirst} = {}) {
  const mismatch = () => fail('RECOVERY_NATIVE_MISMATCH', 'incomplete or changing native thread history');
  async function header(full = false) {
    const reply = immutable(await request('thread/read', {threadId, ...(full ? {includeTurns: true} : {})}));
    if (reply?.thread?.id !== threadId) mismatch();
    return reply;
  }
  // Probe the mode without asking a paginated host to materialize turns.
  // Only a newly started, guarded receiver may use the before-first signal.
  function empty(thread) {
    if (!Array.isArray(thread.turns) || thread.turns.length || thread.forkedFromId != null ||
        (thread.preview ?? '') !== '' || thread.ephemeral !== false ||
        !['idle', 'notLoaded'].includes(thread.status?.type)) {
      fail('TARGET_BASIS_CHANGED', 'new receiver is no longer empty');
    }
  }
  const first = await header(), mode = first.thread.historyMode;
  if (fresh && (mode === 'paginated' || first.thread.turns !== undefined)) empty(first.thread);
  if (mode === undefined || mode === 'legacy') {
    const reply = await header(true);
    if (reply.thread.historyMode !== mode) mismatch();
    if (fresh) empty(reply.thread);
    return reply;
  }
  if (mode !== 'paginated' || first.thread.ephemeral !== false ||
      !['idle', 'notLoaded'].includes(first.thread.status?.type)) mismatch();
  const turns = [];
  let revision, waiting = false;
  async function pass(compare) {
    const seen = new Set(), cursors = new Set();
    let cursor, index = 0;
    for (;;) {
      let page;
      try {
        page = immutable(await request('thread/turns/list', {
          threadId, sortDirection: 'asc', itemsView: 'full', limit: 1, ...(cursor ? {cursor} : {}),
        }));
      } catch (error) {
        if (!(error instanceof BeforeFirstMessage) || error.threadId !== threadId ||
            !fresh || cursor || index || turns.length) throw error;
        if (compare && !waiting) mismatch();
        onBeforeFirst?.(error, first.thread);
        waiting = true;
        return;
      }
      if (waiting) mismatch();
      if (!plainObject(page) || !Array.isArray(page.data) || page.data.length > 1) mismatch();
      const rev = page.itemsRevision ?? null;
      if (rev !== null && (typeof rev !== 'string' || !rev.trim())) mismatch();
      if (revision === undefined) revision = rev;
      if (revision !== rev) mismatch();
      for (const item of page.data) {
        if (!plainObject(item) || typeof item.id !== 'string' || !item.id.trim() || seen.has(item.id) ||
            item.itemsView !== 'full' || !Array.isArray(item.items) ||
            !['completed', 'interrupted', 'failed'].includes(item.status)) mismatch();
        seen.add(item.id);
        // The list method can additionally expose per-turn client metadata.
        const turn = {...item};
        if (turn.metadata === null) delete turn.metadata;
        if (compare) {
          if (index >= turns.length || canonical(turns[index]) !== canonical(turn)) mismatch();
        } else turns.push(turn);
        index++;
      }
      cursor = page.nextCursor;
      if (cursor === null) break;
      if (!page.data.length || typeof cursor !== 'string' || !cursor.trim() || cursors.has(cursor)) mismatch();
      cursors.add(cursor);
    }
    if (index !== turns.length) mismatch();
  }
  await pass(false);
  await pass(true);
  const last = await header();
  if (fresh) empty(last.thread);
  if (canonical(first.thread) !== canonical(last.thread) &&
      !(waiting && sameNewHeader(first.thread, last.thread))) mismatch();
  return freezeDeep({...last, thread: {...last.thread, turns}});
}

// A custom transport may only allow the original thread/read exchange.
function recoveryHistory(call, transport, deadline) {
  const paginated = transport.paginatedHistory === true;
  const request = (method, params) => call('request', [method, params, deadline]);
  return (threadId, options) => paginated ? readRecoveryThread(threadId, request, options)
    : request('thread/read', {threadId, includeTurns: true});
}

// thread/turns/list can add null client metadata to an otherwise
// identical thread/read turn. Keep the content and item identities.
function sourceTipDigest(turn) {
  const tip = {...turn};
  if (tip.metadata === null) delete tip.metadata;
  return digest(tip);
}

function matchesSourceTerminal(owner, source, state) {
  const pinned = state.sourceTipDigest ?? state.reconciliation?.sourceTipDigest;
  const history = state.sourceHistoryDigest;
  if (Object.hasOwn(state, 'sourceHistoryDigest') && (!pinned || typeof history !== 'string')) return false;
  if (!owner && pinned === undefined) return true;
  const turns = source.turns;
  const expected = owner?.decision.turnId ?? state.plan.source.turnId;
  const last = Array.isArray(turns) && turns.at(-1);
  return source.id === state.plan.source.threadId &&
    ['idle', 'notLoaded'].includes(source.status?.type) &&
    last?.id === expected && consistentTurn(last, source.id) && (!owner || last.status === 'completed') &&
    turns.filter(t => t?.id === expected).length === 1 &&
    (history === undefined || (turns.every(t => t && Array.isArray(t.items)) &&
      history === digest(turns.map(sourceTipDigest).reverse()))) &&
    (pinned === undefined || sourceTipDigest(last) === pinned);
}

function nativeRequestReference(error, method, binding) {
  try {
    const value = error?.rpcRequest;
    exactKeys(value, ['connectionId', 'hostVersion', 'requestId', 'method'], [], 'rpcRequest');
    const ref = {connectionId: value.connectionId, hostVersion: value.hostVersion,
      requestId: value.requestId, method: value.method};
    if (ref.connectionId !== binding.connectionId || ref.hostVersion !== binding.hostVersion ||
        ref.method !== method ||
        !((typeof ref.requestId === 'string' && ref.requestId.trim() && ref.requestId.length <= MAX_REF) ||
          Number.isSafeInteger(ref.requestId))) return null;
    return immutable({connectionId: ref.connectionId, hostVersion: ref.hostVersion,
      requestId: ref.requestId, method: ref.method});
  } catch (_) { return null; }
}

const HANDOFF_PROPOSAL_TOOL = immutable({
  type: 'function',
  name: 'accord_request_handoff',
  description: 'Request an authorized transfer of the sole-writer scope when this source cannot finish and an eligible successor can. A parallel helper has no writer lease. On queued acknowledgement, finish this source turn without further actions on the transferred work; responsibility remains with the source until verified takeover.',
  inputSchema: {
    type: 'object',
    properties: {
      reason: {type: 'string', minLength: 1, maxLength: MAX_REF},
      checkpointRef: {type: 'string', minLength: 1, maxLength: MAX_REF},
    },
    required: ['reason'],
    additionalProperties: false,
  },
});

function text(value, name, limit = MAX_REF) {
  if (typeof value !== 'string' || !value.trim() || value.length > limit) {
    throw new TypeError(`${name} must be a nonempty bounded string`);
  }
  return value;
}

function exactKeys(value, required, optional, name) {
  if (!plainObject(value)) throw new TypeError(`${name} must be an object`);
  const allowed = new Set([...required, ...optional]);
  for (const key of required) {
    if (!Object.hasOwn(value, key)) throw new TypeError(`${name}.${key} is required`);
  }
  for (const key of Object.keys(value)) {
    if (!allowed.has(key)) throw new TypeError(`${name}.${key} is not supported`);
  }
}

function validatePlan(raw, wallNowMs, historical = false) {
  exactKeys(raw,
    ['transferId', 'scopeRef', 'authorityRef', 'stateRef', 'source', 'target', 'handoffText',
      'continuation', 'deadlineMs', 'recoveryDeadlineMs'], [], 'plan');
  exactKeys(raw.source, ['threadId'], ['turnId'], 'plan.source');
  exactKeys(raw.target, ['cwd', 'model'], ['modelProvider', 'effort', 'dynamicTools'], 'plan.target');
  exactKeys(raw.continuation, ['input', 'sandboxPolicy'], [], 'plan.continuation');
  text(raw.transferId, 'plan.transferId');
  text(raw.scopeRef, 'plan.scopeRef');
  text(raw.authorityRef, 'plan.authorityRef');
  text(raw.stateRef, 'plan.stateRef');
  text(raw.source.threadId, 'plan.source.threadId');
  if (Object.hasOwn(raw.source, 'turnId')) text(raw.source.turnId, 'plan.source.turnId');
  text(raw.target.cwd, 'plan.target.cwd', 32768);
  text(raw.target.model, 'plan.target.model');
  if (Object.hasOwn(raw.target, 'modelProvider')) text(raw.target.modelProvider, 'plan.target.modelProvider');
  if (Object.hasOwn(raw.target, 'effort')) text(raw.target.effort, 'plan.target.effort');
  if (Object.hasOwn(raw.target, 'dynamicTools')) {
    const tools = raw.target.dynamicTools;
    if (!Array.isArray(tools) || tools.length > 64) throw new TypeError('plan.target.dynamicTools must be a bounded array');
    const names = new Set();
    for (const tool of tools) {
      if (!plainObject(tool) || !plainObject(tool.inputSchema)) throw new TypeError('target dynamic tool and inputSchema must be objects');
      text(tool.name, 'target dynamic tool name');
      text(tool.description, 'target dynamic tool description', MAX_TEXT);
      if (tool.namespace != null) text(tool.namespace, 'target dynamic tool namespace');
      const name = JSON.stringify([tool.namespace ?? null, tool.name]);
      if (names.has(name)) throw new TypeError('target dynamic tool identity is duplicated');
      names.add(name);
    }
    if (Buffer.byteLength(JSON.stringify(cloneData(tools)), 'utf8') > MAX_TEXT) throw new TypeError('target dynamic tools exceed the plan size bound');
  }
  text(raw.handoffText, 'plan.handoffText', MAX_TEXT);
  text(raw.continuation.input, 'plan.continuation.input', MAX_TEXT);
  if (!plainObject(raw.continuation.sandboxPolicy)) {
    throw new TypeError('plan.continuation.sandboxPolicy must be an object');
  }
  cloneData(raw.continuation.sandboxPolicy);
  for (const name of ['deadlineMs', 'recoveryDeadlineMs']) {
    if (!Number.isSafeInteger(raw[name]) || raw[name] <= 0 || (!historical && raw[name] <= wallNowMs)) {
      throw new TypeError(`plan.${name} must be a future absolute millisecond deadline`);
    }
    if (!historical && raw[name] - wallNowMs > MAX_TIMER_MS) {
      throw new TypeError(`plan.${name} exceeds the supported callback timer range`);
    }
  }
  if (raw.recoveryDeadlineMs < raw.deadlineMs) {
    throw new TypeError('plan.recoveryDeadlineMs must not precede plan.deadlineMs');
  }
  return immutable(raw);
}

// A directly supplied owned transport already carries its live journal.
// Accept the same guard once. A conflicting override cannot replace it.
// A custom adapter's internal routing remains the caller's responsibility.
function validateReceiverBinding(transport) {
  const {ownedReceiverGuard, receiverGuard, request} = transport;
  if ((request.ownedSourceGuard !== undefined && typeof request.ownedSourceGuard !== 'function') ||
      (transport.ownedSourceGuard !== undefined && (typeof transport.ownedSourceGuard !== 'function' ||
        request.ownedSourceGuard && transport.ownedSourceGuard !== request.ownedSourceGuard)))
    throw new TypeError('source guard differs from the owned connection');
  if ((receiverGuard !== undefined && typeof receiverGuard !== 'function') ||
      (request.ownedReceiverGuard !== undefined && typeof request.ownedReceiverGuard !== 'function') ||
      (request.ownedReceiverGuard && 'ownedReceiverGuard' in transport &&
      request.ownedReceiverGuard !== ownedReceiverGuard) ||
      (ownedReceiverGuard !== undefined && (typeof ownedReceiverGuard !== 'function' ||
        receiverGuard !== undefined && receiverGuard !== ownedReceiverGuard))) {
    throw new TypeError('receiver guard differs from the owned connection');
  }
}

// Keep the request's journal and any extra adapter check on every path.
// The local check runs first so its own synchronous effects are visible
// to the native check. A shallow copy often supplies the same guard twice.
function receiverBinding(transport) {
  const ownedReceiverGuard = transport.ownedReceiverGuard;
  const requestReceiverGuard = transport.request.ownedReceiverGuard;
  const explicitReceiverGuard = transport.receiverGuard;
  return {ownedReceiverGuard, requestReceiverGuard, explicitReceiverGuard,
    sourceGuard: requestSourceGuard(transport),
    receiverGuard: ownedReceiverGuard ?? requestReceiverGuard ?? explicitReceiverGuard};
}

function requestSourceGuard(transport) {
  return transport.request.ownedSourceGuard ?? transport.ownedSourceGuard;
}

function receiverBindingChanged(transport, bound) {
  return transport.ownedReceiverGuard !== bound.ownedReceiverGuard ||
    requestSourceGuard(transport) !== bound.sourceGuard ||
    transport.receiverGuard !== bound.explicitReceiverGuard ||
    bound.request.ownedReceiverGuard !== bound.requestReceiverGuard;
}

function startReceiverCheck(bound, ...args) {
  const primary = bound.receiverGuard(...args);
  const extra = bound.explicitReceiverGuard;
  if (extra === undefined || extra === bound.receiverGuard) return primary;
  const local = extra(...args);
  return (...evidence) => {
    assertOwnerCurrent(local, ...evidence);
    assertOwnerCurrent(primary, ...evidence);
  };
}

function validateInterfaces(dependencies) {
  exactKeys(dependencies, ['transport', 'recorder', 'verify'], [], 'dependencies');
  const {transport, recorder, verify} = dependencies;
  if (!plainObject(transport)) throw new TypeError('transport must be an object');
  text(transport.connectionId, 'transport.connectionId');
  text(transport.hostVersion, 'transport.hostVersion');
  if (typeof transport.request !== 'function' || typeof transport.waitTerminal !== 'function') {
    throw new TypeError('transport request and waitTerminal callbacks are required');
  }
  validateReceiverBinding(transport);
  if (('targetTurnState' in transport || 'waitStopped' in transport) &&
      (typeof transport.targetTurnState !== 'function' || typeof transport.waitStopped !== 'function')) {
    throw new TypeError('target observation requires independent terminal readback');
  }
  if (!plainObject(recorder) || typeof recorder.begin !== 'function' ||
      typeof recorder.compareAndSet !== 'function') {
    throw new TypeError('recorder begin and compareAndSet callbacks are required');
  }
  if (typeof verify !== 'function') throw new TypeError('verify callback is required');
  return {transport, recorder, verify};
}

function validateProposalRequest(value, plan, connectionBinding) {
  exactKeys(value, ['connectionId', 'hostVersion', 'id', 'method', 'params'], ['jsonrpc'],
    'nativeRequest');
  if (Object.hasOwn(value, 'jsonrpc') && value.jsonrpc !== '2.0') {
    throw new TypeError('nativeRequest.jsonrpc must be 2.0 when supplied');
  }
  if (!((typeof value.id === 'string' && value.id.trim() && value.id.length <= MAX_REF) ||
      Number.isSafeInteger(value.id))) {
    throw new TypeError('nativeRequest.id must be a bounded string or safe integer');
  }
  if (value.connectionId !== connectionBinding.connectionId ||
      value.hostVersion !== connectionBinding.hostVersion) {
    throw new TypeError('nativeRequest host/controller binding differs');
  }
  if (value.method !== 'item/tool/call') throw new TypeError('nativeRequest.method must be item/tool/call');
  exactKeys(value.params, ['threadId', 'turnId', 'callId', 'tool', 'arguments'], ['namespace', 'supportedResultFormat'],
    'nativeRequest.params');
  // App Server can advertise structured results. Keep the existing contentItems
  // acknowledgement and verify its exact completion before transferring.
  if (Object.hasOwn(value.params, 'supportedResultFormat') &&
      ![null, 'structuredContent'].includes(value.params.supportedResultFormat)) {
    throw new TypeError('unsupported dynamic tool result format');
  }
  if (value.params.threadId !== plan.source.threadId || value.params.turnId !== plan.source.turnId) {
    throw new TypeError('nativeRequest source identity differs from the plan');
  }
  text(value.params.callId, 'nativeRequest.params.callId');
  if (value.params.tool !== HANDOFF_PROPOSAL_TOOL.name) {
    throw new TypeError('nativeRequest.params.tool is not the handoff proposal tool');
  }
  if (Object.hasOwn(value.params, 'namespace') && value.params.namespace !== null) {
    throw new TypeError('nativeRequest.params.namespace differs from the unnamespaced proposal tool');
  }
  exactKeys(value.params.arguments, ['reason'], ['checkpointRef'], 'nativeRequest.params.arguments');
  text(value.params.arguments.reason, 'nativeRequest.params.arguments.reason');
  if (Object.hasOwn(value.params.arguments, 'checkpointRef')) {
    text(value.params.arguments.checkpointRef, 'nativeRequest.params.arguments.checkpointRef');
  }
  return immutable(value);
}

function before(deadlineMs, stage, transferId) {
  if (performance.now() >= deadlineMs) {
    fail('DEADLINE_EXCEEDED', `${stage} deadline exceeded`, {stage, transferId});
  }
}

async function bounded(callback, deadlineMs, label) {
  const remaining = deadlineMs - performance.now();
  if (remaining <= 0) throw new CallbackDeadline(label);
  let timer;
  try {
    return await Promise.race([
      Promise.resolve().then(callback),
      new Promise((_, reject) => {
        timer = setTimeout(() => reject(new CallbackDeadline(label)), remaining);
      }),
    ]);
  } finally {
    if (timer) clearTimeout(timer);
  }
}

function threadFrom(value, expected, stage, transferId) {
  const thread = value && plainObject(value.thread) ? value.thread : null;
  if (!thread || typeof thread.id !== 'string' || !thread.id.trim() ||
      (expected && thread.id !== expected)) {
    fail('INVALID_NATIVE_RECEIPT', `${stage} returned an invalid thread identity`, {
      stage, transferId, reconciliationRequired: stage === 'target-created',
    });
  }
  return thread;
}

// Live, recovered and historical turns must agree on any explicit
// thread binding. An interruption or failure may carry its cause, a
// successful completion may not. Missing optional fields remain valid.
function consistentTurn(turn, threadId) {
  return plainObject(turn) && (turn.threadId == null || turn.threadId === threadId) &&
    (turn.status !== 'completed' || turn.error == null);
}

// A start may still be in progress, or omit status altogether. An
// explicit final result cannot be superseded by a different final result.
function matchesTurnStart(start, threadId, turnId, status) {
  const turn = start?.turn;
  return consistentTurn(turn, threadId) && turn.id === turnId &&
    (start.threadId == null || start.threadId === threadId) &&
    (turn.status === undefined || turn.status === 'inProgress' || turn.status === status) &&
    (status !== 'completed' || turn.error == null);
}

function turnFrom(value, expectedThread, stage, transferId) {
  const turn = value && plainObject(value.turn) ? value.turn : null;
  if (!turn || typeof turn.id !== 'string' || !turn.id.trim() ||
      (value.threadId != null && value.threadId !== expectedThread) ||
      (turn.threadId != null && turn.threadId !== expectedThread)) {
    fail('INVALID_NATIVE_RECEIPT', `${stage} returned an invalid turn identity`, {
      stage, transferId, reconciliationRequired: true,
      details: {expectedThread},
    });
  }
  return turn;
}

function terminalView(value) {
  if (!plainObject(value) || value.method !== 'turn/completed') return null;
  const params = plainObject(value.params) ? value.params : null;
  const turn = params && plainObject(params.turn) ? params.turn : null;
  if (params && typeof params.threadId === 'string' && turn && typeof turn.id === 'string') {
    return {threadId: params.threadId, turnId: turn.id, status: turn.status};
  }
  return null;
}

// Keep the exact observed outcome addressable without copying turn text.
// A reported stop alone does not establish quiescence or settle effects.
function sourceStopReceipt(value) {
  return {sourceTerminal: terminalView(value), sourceTerminalDigest: digest(value)};
}

function idleThread(value, stage, transferId) {
  const thread = threadFrom(value, null, stage, transferId);
  const kind = plainObject(thread.status) ? thread.status.type : null;
  if (!['idle', 'notLoaded'].includes(kind)) {
    fail('SOURCE_NOT_QUIESCENT', `${stage} source is not observably idle`, {
      stage, transferId, reconciliationRequired: true,
      details: {statusType: typeof kind === 'string' ? kind : null},
    });
  }
}

function exactTerminal(value, threadId, turnId, stage, transferId) {
  const view = terminalView(value);
  const allowedTerminal = new Set(['completed', 'interrupted', 'failed']);
  if (!view || !consistentTurn(value.params.turn, threadId) || view.threadId !== threadId || view.turnId !== turnId ||
      typeof view.status !== 'string' || !view.status.trim() ||
      !allowedTerminal.has(view.status)) {
    fail('INVALID_TERMINAL_RECEIPT', `${stage} did not observe the exact required terminal`, {
      stage, transferId, reconciliationRequired: true,
      details: {threadId, turnId},
    });
  }
  return view;
}

function requireCompleted(value, threadId, turnId, stage, transferId, start) {
  const view = terminalView(value);
  if (!view || view.threadId !== threadId || view.turnId !== turnId || view.status !== 'completed' ||
      !consistentTurn(value.params.turn, threadId) || start && !matchesTurnStart(start, threadId, turnId, view.status)) {
    fail('TARGET_TURN_UNSUCCESSFUL', `${stage} target turn did not complete successfully`, {
      stage, transferId, reconciliationRequired: true,
      details: {threadId, turnId, status: view?.status || null},
    });
  }
}

function validateProposalDispatch(value, plan, proposalRequest, response, transferId) {
  exactKeys(value, ['toolCompleted', 'sourceTerminal', 'current'], [], 'dispatch');
  exactKeys(value.current, ['scopeRef', 'authorityRef', 'stateRef', 'writerThreadId'], [],
    'dispatch.current');
  if (value.current.scopeRef !== plan.scopeRef || value.current.authorityRef !== plan.authorityRef ||
      value.current.stateRef !== plan.stateRef ||
      value.current.writerThreadId !== plan.source.threadId) {
    fail('PROPOSAL_CURRENT_STATE_CHANGED', 'proposal dispatch current state differs', {
      stage: 'proposal-dispatch', transferId, reconciliationRequired: true,
    });
  }

  const completed = value.toolCompleted;
  exactKeys(completed, ['method', 'params'], ['emittedAtMs'], 'dispatch.toolCompleted');
  if (completed.method !== 'item/completed') {
    fail('INVALID_PROPOSAL_COMPLETION', 'proposal tool completion method differs', {
      stage: 'proposal-dispatch', transferId, reconciliationRequired: true,
    });
  }
  exactKeys(completed.params, ['item', 'threadId', 'turnId'], ['completedAtMs', 'contentTokenCount'],
    'dispatch.toolCompleted.params');
  const count = completed.params.contentTokenCount;
  // JSON numbers round u64::MAX to 2**64. The count carries no dispatch authority.
  if (count != null && (!Number.isInteger(count) || count < 0 || count > 2 ** 64)) {
    throw new TypeError('dispatch.toolCompleted.params.contentTokenCount must be an optional uint64');
  }
  const item = completed.params.item;
  exactKeys(item, ['type', 'id', 'tool', 'status', 'contentItems', 'success'],
    ['namespace', 'arguments', 'durationMs', 'startedAtMs', 'completedAtMs'],
    'dispatch.toolCompleted.params.item');
  // ThreadItem flattens optional i64 lifecycle times into the payload. JSON
  // numbers can round i64::MAX to 2**63; these fields remain metadata, never
  // identity, authority or event-order evidence.
  for (const field of ['startedAtMs', 'completedAtMs']) {
    if (Object.hasOwn(item, field) && item[field] !== null &&
        (!Number.isInteger(item[field]) || item[field] < -(2 ** 63) || item[field] > 2 ** 63)) {
      throw new TypeError(`dispatch.toolCompleted.params.item.${field} must be an integer timestamp or null`);
    }
  }
  const requestParams = proposalRequest.params;
  const namespace = Object.hasOwn(requestParams, 'namespace') ? requestParams.namespace : null;
  const completedNamespace = Object.hasOwn(item, 'namespace') ? item.namespace : null;
  if (completed.params.threadId !== requestParams.threadId ||
      completed.params.turnId !== requestParams.turnId || item.type !== 'dynamicToolCall' ||
      item.id !== requestParams.callId || item.tool !== requestParams.tool ||
      completedNamespace !== namespace ||
      (Object.hasOwn(item, 'arguments') && canonical(item.arguments) !== canonical(requestParams.arguments)) ||
      item.status !== 'completed' || item.success !== true ||
      canonical(item.contentItems) !== canonical(response.result.contentItems)) {
    fail('INVALID_PROPOSAL_COMPLETION', 'proposal tool completion identity or result differs', {
      stage: 'proposal-dispatch', transferId, reconciliationRequired: true,
    });
  }

  exactTerminal(value.sourceTerminal, plan.source.threadId, plan.source.turnId,
    'proposal-dispatch:source-terminal', transferId);
  requireCompleted(value.sourceTerminal, plan.source.threadId, plan.source.turnId,
    'proposal-dispatch:source-terminal', transferId);
  return immutable(value);
}

function summarizeThread(value) {
  const thread = value.thread;
  return immutable({id: thread.id});
}

function summarizeTurn(value, threadId) {
  return immutable({threadId, id: value.turn.id});
}

function verificationRequirements(stage) {
  const requirements = {};
  if (stage === 'prepare') Object.assign(requirements, {targetInitializationSafe: true});
  if (stage === 'quiesced') Object.assign(requirements, {quiesced: true, noOtherWriters: true});
  if (stage === 'target-created') Object.assign(requirements,
    {targetSettingsMatch: true, initializationEffectsVerified: true});
  if (stage === 'accepted') Object.assign(requirements,
    {accepted: true, sourceIdle: true, intakeEffectsVerified: true});
  if (stage === 'continue') Object.assign(requirements, {singleWriter: true});
  if (stage === 'continued' || stage === 'release') {
    Object.assign(requirements, {effectsVerified: true, singleWriter: true});
  }
  return requirements;
}

function retainCompletedSource(source) {
  if (source === undefined) return null;
  exactKeys(source, ['ownerDecision', 'assertCurrent'], ['terminal'], 'completedSource');
  const decision = immutable(source.ownerDecision), guard = source.assertCurrent;
  exactKeys(decision, ['origin', 'decision', 'sourceThreadId', 'turnId', 'sourceRef'],
    ['pendingInputSha256'], 'ownerDecision');
  if (Object.hasOwn(decision, 'pendingInputSha256') &&
      (typeof decision.pendingInputSha256 !== 'string' || !/^[a-f0-9]{64}$/.test(decision.pendingInputSha256)))
    throw new TypeError('owner decision needs an exact pending input digest');
  if (decision.origin !== 'connection-owner' || decision.decision !== 'handoff' ||
      typeof guard !== 'function') throw new TypeError('invalid completed source');
  text(decision.sourceThreadId, 'ownerDecision.sourceThreadId');
  text(decision.turnId, 'ownerDecision.turnId');
  text(decision.sourceRef, 'ownerDecision.sourceRef');
  const terminal = source.terminal === undefined ? null : immutable(source.terminal);
  if (terminal) requireCompleted(terminal, decision.sourceThreadId, decision.turnId, 'completed-source');
  return {decision, guard, terminal};
}

function assertOwnerCurrent(guard, ...args) {
  const result = guard(...args);
  if (result !== undefined) {
    if (typeof result?.then === 'function') Promise.resolve(result).catch(() => {});
    throw new TypeError('assertCurrent must synchronously throw or return undefined');
  }
}

// The caller retains the decision independently of the recovery ledger.
// A renewed controller must guard the original generation, not its own.
function bindRecoveryOwner(owner, state, plan, reject) {
  if (!owner && !Object.hasOwn(state, 'ownerDecision')) return null;
  if (!owner || canonical(owner.decision) !== canonical(state.ownerDecision) ||
      owner.decision.sourceThreadId !== plan.source.threadId || Object.hasOwn(plan.source, 'turnId')) {
    reject('OWNER_BASIS_CHANGED', 'the original completed-source decision is not bound');
  }
  function check() {
    try { assertOwnerCurrent(owner.guard); }
    catch { reject('OWNER_BASIS_CHANGED', 'the original source basis is no longer current'); }
  }
  // Once a write has been acknowledged, finish reading it back even if
  // the owner pauses. Report the observed commit, never replay the effect.
  function afterCommit() {
    let changed = false;
    const sample = () => {
      try { assertOwnerCurrent(owner.guard); }
      catch { changed = true; }
    };
    sample();
    return observed => {
      sample();
      if (changed) reject('OWNER_BASIS_CHANGED', 'source changed during recovery commit', {
        recorderRevision: observed.revision, recordedPhase: observed.state.phase});
    };
  }
  check();
  return {check, afterCommit, pendingInputSha256: owner.decision.pendingInputSha256};
}

// Reuse the owned reader's journal across the complete recovery check.
// A successful write still gets its exact readback before a late hold.
function bindRecoveryReceiver(callbacks, binding, state, turnId, reject) {
  if (callbacks.receiverGuard === undefined) return;
  const original = state.connection.connectionId === binding.connectionId &&
    state.connection.hostVersion === binding.hostVersion;
  let guard;
  try {
    guard = startReceiverCheck(callbacks, state.target.threadId, null, 'recovery', {
      reader: callbacks.request, original, turnId});
  } catch {
    reject('TARGET_BASIS_CHANGED', 'receiver recovery evidence unavailable');
  }
  return (observed, history) => {
    // Pages are not activity journal entries. On the original connection,
    // match the last input to the dispatch even if the terminal omitted it.
    try { assertOwnerCurrent(guard, ...(original && history ? [history] : [])); }
    catch { reject('TARGET_BASIS_CHANGED', 'receiver changed during recovery', observed && {
      recorderRevision: observed.revision, recordedPhase: observed.state.phase}); }
  };
}

function verifyRecoveryInput(basis, verdict, reject) {
  // A proposal or an ordinary transfer has no owner guard, but its
  // verifier still cannot introduce a previously unbound correction.
  basis?.check();
  if (!matchesPendingInput(verdict, basis?.pendingInputSha256))
    reject('VERIFICATION_DENIED', 'recovery did not account for the pending input');
}

function createExecution(rawPlan, rawDependencies, completedSource) {
  const entryClock = {wallMs: Date.now(), monotonicMs: performance.now()};
  let plan;
  let dependencies, ownerDecision = null, ownerGuard = null, ownerTerminal = null;
  try {
    plan = validatePlan(rawPlan, entryClock.wallMs);
    dependencies = validateInterfaces(rawDependencies);
    const owner = retainCompletedSource(completedSource);
    if (owner) {
      ownerDecision = owner.decision;
      if (ownerDecision.sourceThreadId !== plan.source.threadId || Object.hasOwn(plan.source, 'turnId'))
        throw new TypeError('invalid completed source');
      ownerGuard = owner.guard;
      ownerTerminal = owner.terminal;
    }
  } catch (error) {
    if (error instanceof CarrierHandoffError) throw error;
    throw new CarrierHandoffError('INVALID_INPUT', error.message, {
      transferId: rawPlan && typeof rawPlan.transferId === 'string' ? rawPlan.transferId : null,
    });
  }

  const {transport, recorder, verify} = dependencies;
  const connectionBinding = immutable({
    connectionId: transport.connectionId,
    hostVersion: transport.hostVersion,
  });
  const callbackBinding = {
    request: transport.request,
    waitTerminal: transport.waitTerminal,
    targetTurnState: transport.targetTurnState,
    sourceTurnState: transport.request.ownedSourceTurnState ?? transport.targetTurnState,
    ...receiverBinding(transport),
    waitStopped: transport.waitStopped,
    begin: recorder.begin,
    compareAndSet: recorder.compareAndSet,
    releaseRead: ownerDecision || transport.targetTurnState ? recorder.read : undefined,
    verify,
  };
  const transferId = plan.transferId;
  const workDeadlineMs = entryClock.monotonicMs + (plan.deadlineMs - entryClock.wallMs);
  const recoveryDeadlineMs = entryClock.monotonicMs +
    (plan.recoveryDeadlineMs - entryClock.wallMs);
  const planDigest = digest(plan);
  const packet = immutable({
    transferId,
    scopeRef: plan.scopeRef,
    planDigest,
    authorityRef: plan.authorityRef,
    stateRef: plan.stateRef,
    connection: connectionBinding,
    plan,
    source: plan.source,
    target: plan.target,
  });
  let revision = null;
  let lease = null;
  let recordState = null;
  let recorderCertain = true;
  let bindingCertain = true;
  let nativeMutation = false;
  let nativeRequestUnresolved = false;
  let unresolvedEffect = null;
  let releaseAttemptObservation = null;
  let writerTransferred = false;
  let targetThreadId = null;
  let targetTurnId = null;
  let targetTurnTerminal = false;
  let sourceEphemeral = null, knownSourceEphemeral = null;
  let stage = 'begin';
  let proposalRequest = null;
  let proposalResponse = null;
  let dispatchStarted = false;
  let proposalChannelCheck = null;
  let ownerFault = null, receiptGuard = null;
  let receiverGuard = null, receiverHistory;
  function guardReceiver(terminal) {
    if (!callbackBinding.receiverGuard) return;
    try {
      receiverGuard = startReceiverCheck(callbackBinding, targetThreadId, terminal);
      assertOwnerCurrent(receiverGuard);
    } catch (cause) {
      fail('TARGET_BASIS_CHANGED', 'receiver evidence is unavailable', {
        stage, transferId, reconciliationRequired: true, details: {cause: errorData(cause)}});
    }
  }
  function checkOwnerBasis(stage) {
    if (ownerFault) throw ownerFault;
    if (receiverGuard) {
      try { assertOwnerCurrent(receiverGuard); }
      catch (cause) {
        ownerFault = new CarrierHandoffError('TARGET_BASIS_CHANGED', 'receiver changed after verification', {
          stage, transferId, reconciliationRequired: true, details: {cause: errorData(cause)}});
        throw ownerFault;
      }
    }
    if (!ownerGuard && !receiptGuard) return;
    try {
      if (ownerGuard) assertOwnerCurrent(ownerGuard);
      if (receiptGuard) assertOwnerCurrent(receiptGuard);
    } catch (cause) {
      // Preserve a more specific veto already recorded by the proposal
      // channel, including a correction during the final unsubscribe.
      if (proposalChannelCheck) proposalChannelCheck();
      ownerFault = new CarrierHandoffError('OWNER_BASIS_CHANGED', 'completed source basis is unavailable', {
        stage, transferId, reconciliationRequired: nativeMutation, details: {cause: errorData(cause)},
      });
      throw ownerFault;
    }
  }
  const verificationSourceRefs = {};
  let directStop = null;

  const ensureWork = (name) => before(workDeadlineMs, name, transferId);
  const ensureRecovery = (name) => before(recoveryDeadlineMs, name, transferId);

  function observeSourceThread(value, readStage) {
    const source = threadFrom(value, plan.source.threadId, readStage, transferId);
    const observed = typeof source.ephemeral === 'boolean' ? source.ephemeral : null;
    if (observed !== null && knownSourceEphemeral !== null && observed !== knownSourceEphemeral) {
      fail('SOURCE_PERSISTENCE_CHANGED', 'native source persistence changed during handoff', {
        stage: readStage, transferId, reconciliationRequired: true,
        details: {previousEphemeral: knownSourceEphemeral, observedEphemeral: observed},
      });
    }
    if (observed !== null) knownSourceEphemeral = observed;
    // Missing current metadata cannot borrow an earlier positive observation.
    sourceEphemeral = observed;
    return source;
  }

  function ensureBinding(name, observeOrStop = false) {
    if (proposalChannelCheck) proposalChannelCheck(observeOrStop);
    if (transport.connectionId !== connectionBinding.connectionId ||
        transport.hostVersion !== connectionBinding.hostVersion ||
        transport.request !== callbackBinding.request ||
        transport.waitTerminal !== callbackBinding.waitTerminal ||
        transport.targetTurnState !== callbackBinding.targetTurnState ||
        receiverBindingChanged(transport, callbackBinding) ||
        transport.waitStopped !== callbackBinding.waitStopped ||
        recorder.begin !== callbackBinding.begin ||
        recorder.compareAndSet !== callbackBinding.compareAndSet ||
        ((ownerDecision || callbackBinding.targetTurnState) && recorder.read !== callbackBinding.releaseRead) ||
        rawDependencies.verify !== callbackBinding.verify) {
      bindingCertain = false;
      fail('HOST_BINDING_CHANGED', `${name} host/controller binding changed`, {
        stage: name, transferId, reconciliationRequired: true,
        state: {connection: connectionBinding, pendingEffect: unresolvedEffect},
      });
    }
  }

  async function begin(initialEffect = {method: 'thread/read', threadId: plan.source.threadId},
      initialPhase = 'prepared') {
    ensureWork('begin');
    const initial = immutable({
      phase: initialPhase,
      ...(ownerDecision ? {ownerDecision} : {}),
      transferId,
      planDigest,
      scopeRef: plan.scopeRef,
      authorityRef: plan.authorityRef,
      stateRef: plan.stateRef,
      connection: connectionBinding,
      plan,
      writer: 'source',
      writerThreadId: plan.source.threadId,
      sourceRecovery: 'retained',
      source: plan.source,
      target: null,
      intakeTurn: null,
      continuationTurn: null,
      expectedLease: null,
      observedLease: null,
      pendingEffect: initialEffect,
    });
    let result;
    try {
      ensureBinding('begin');
      result = await bounded(() => {
        checkOwnerBasis('begin');
        return Reflect.apply(callbackBinding.begin, undefined, [transferId, planDigest, initial]);
      }, workDeadlineMs, 'recorder.begin');
      ensureBinding('begin', true);
      ensureWork('begin');
    } catch (cause) {
      if (ownerFault && cause === ownerFault) throw cause;
      recorderCertain = false;
      throw new CarrierHandoffError('RECORDER_BEGIN_UNKNOWN',
        'recorder begin outcome is unknown', {
          stage: 'begin', transferId, reconciliationRequired: true,
          details: {cause: errorData(cause)},
        });
    }
    let snap;
    try { snap = immutable(result); }
    catch (cause) {
      recorderCertain = false;
      throw new CarrierHandoffError('RECORDER_BEGIN_UNRECONCILED',
        'recorder begin returned malformed state without reconciliation', {
          stage: 'begin', transferId, reconciliationRequired: true,
          details: {cause: errorData(cause)},
        });
    }
    if (!plainObject(snap) || snap.created !== true ||
        !Number.isSafeInteger(snap.revision) || snap.revision < 0 ||
        !plainObject(snap.lease) || snap.lease.scopeRef !== plan.scopeRef ||
        snap.lease.transferId !== transferId || typeof snap.lease.token !== 'string' ||
        !snap.lease.token.trim() || snap.lease.token.length > MAX_REF ||
        snap.lease.writerThreadId !== plan.source.threadId) {
      recorderCertain = false;
      fail('RECORDER_BEGIN_UNRECONCILED',
        'recorder did not create a unique transfer or reconcile existing state', {
        stage: 'begin', transferId, reconciliationRequired: true,
      });
    }
    revision = snap.revision;
    lease = immutable(snap.lease);
    recordState = immutable({...initial, observedLease: lease});
  }

  async function record(next, useRecovery = false) {
    const deadline = useRecovery ? recoveryDeadlineMs : workDeadlineMs;
    before(deadline, `record:${next.phase}`, transferId);
    if (!recorderCertain || revision === null || !lease) {
      fail('RECORDER_STATE_UNKNOWN', 'recorder revision is not safe for another transition', {
        stage, transferId, reconciliationRequired: true,
      });
    }
    const permittedWriters = new Set([plan.source.threadId, targetThreadId].filter(Boolean));
    if (!permittedWriters.has(next.writerThreadId)) {
      fail('INVALID_WRITER_TRANSITION', 'next recorder state lacks the bound scope writer', {
        stage, transferId, reconciliationRequired: true,
      });
    }
    const expectedLease = immutable(lease);
    const snap = immutable({...next, ...(receiverHistory ? {receiverHistory} : {}), scopeRef: plan.scopeRef,
      writerThreadId: next.writerThreadId, expectedLease, observedLease: lease});
    let result;
    // The native start has already happened. Its identity must survive a
    // veto in the same batch, without admitting a new turn or writer.
    const startReceipt = ['target-started', 'intake-started', 'continuation-started'].includes(next.phase);
    ensureBinding(`record:${next.phase}`, useRecovery || startReceipt);
    try {
      result = await bounded(() => {
        if (next.phase === 'writer-transferred' || next.phase === 'source-subscription-released') {
          checkOwnerBasis(next.phase);
        }
        return Reflect.apply(callbackBinding.compareAndSet, undefined, [transferId, revision, snap, expectedLease]);
      }, deadline, 'recorder.compareAndSet');
      ensureBinding(`record:${next.phase}`, true);
      before(deadline, `record:${next.phase}`, transferId);
    } catch (cause) {
      if (ownerFault && cause === ownerFault) throw cause;
      recorderCertain = false;
      throw new CarrierHandoffError('RECORDER_COMMIT_UNKNOWN', 'recorder transition outcome is unknown', {
        stage, transferId, reconciliationRequired: true,
        details: {attemptedPhase: snap.phase, cause: errorData(cause)},
      });
    }
    let normalizedResult;
    let nextLease;
    let nextRecordState;
    try {
      normalizedResult = immutable(result);
      if (!plainObject(normalizedResult) ||
          !Number.isSafeInteger(normalizedResult.revision) ||
          normalizedResult.revision <= revision || !plainObject(normalizedResult.lease) ||
          normalizedResult.lease.scopeRef !== plan.scopeRef ||
          normalizedResult.lease.transferId !== transferId ||
          typeof normalizedResult.lease.token !== 'string' ||
          !normalizedResult.lease.token.trim() ||
          normalizedResult.lease.token.length > MAX_REF ||
          normalizedResult.lease.writerThreadId !== snap.writerThreadId) {
        throw new TypeError('invalid scoped lease acknowledgement');
      }
      nextLease = immutable(normalizedResult.lease);
      nextRecordState = immutable({...snap, observedLease: nextLease});
    } catch (cause) {
      recorderCertain = false;
      throw new CarrierHandoffError('INVALID_RECORDER_LEASE',
        'recorder did not return the requested scoped lease state', {
          stage, transferId, reconciliationRequired: true,
          details: {attemptedPhase: snap.phase, cause: errorData(cause)},
      });
    }
    revision = normalizedResult.revision;
    lease = nextLease;
    recordState = nextRecordState;
  }

  async function request(method, params, effectStage, mutating = false, recovery = false) {
    if (!ALLOWED_METHODS.has(method)) {
      fail('UNSUPPORTED_NATIVE_METHOD', `native method is not allowed: ${method}`, {
        stage: effectStage, transferId,
      });
    }
    const deadline = recovery ? recoveryDeadlineMs : workDeadlineMs;
    before(deadline, effectStage, transferId);
    const plannedEffect = mutating ? immutable({method, params}) : null;
    let issued = false;
    try {
      ensureBinding(effectStage, recovery);
      const value = await bounded(
        () => {
          ensureBinding(effectStage, recovery);
          if (recovery && callbackBinding.targetTurnState) {
            // Only a targeted stop may outlive the invalidated business
            // decision. Recheck after the intent CAS, at native dispatch.
            if (method !== 'turn/interrupt' || params.threadId !== targetThreadId ||
                params.turnId !== targetTurnId || !activeTarget()) {
              fail('TARGET_CONTROL_UNCONFIRMED', 'no confirmed target for interruption', {
                stage: effectStage, transferId, reconciliationRequired: true});
            }
          } else checkOwnerBasis(effectStage);
          // Consume the idle guard only at dispatch of our own next turn.
          if (method === 'turn/start') receiverGuard = null;
          if (plannedEffect) {
            nativeMutation = true;
            unresolvedEffect = plannedEffect;
          }
          issued = true;
          return Reflect.apply(callbackBinding.request, undefined, [method, immutable(params), deadline]);
        },
        deadline, `transport.request:${method}`);
      before(deadline, effectStage, transferId);
      // Keep the actual receipt even when the source changed in flight.
      ensureBinding(effectStage, true);
      const result = immutable(value);
      if (plannedEffect) unresolvedEffect = null;
      return result;
    } catch (cause) {
      if (ownerFault && cause === ownerFault) throw cause;
      if (cause instanceof BeforeFirstMessage && method === 'thread/turns/list' &&
          cause.threadId === params.threadId && !mutating) throw cause;
      const requestRef = nativeRequestReference(cause, method, connectionBinding);
      if (mutating && issued) {
        nativeRequestUnresolved = true;
        if (requestRef) unresolvedEffect = immutable({...plannedEffect, requestRef});
      }
      if (cause instanceof CarrierHandoffError) throw cause;
      throw new CarrierHandoffError(mutating ? 'NATIVE_EFFECT_UNKNOWN' : 'NATIVE_READ_FAILED',
        `${effectStage} failed`, {
          stage: effectStage,
          transferId,
          reconciliationRequired: mutating || nativeMutation,
          details: {method, cause: errorData(cause), ...(requestRef ? {requestRef} : {})},
        });
    }
  }

  async function waitTerminal(threadId, turnId, waitStage, recovery = false) {
    const deadline = recovery ? recoveryDeadlineMs : workDeadlineMs;
    before(deadline, waitStage, transferId);
    let value;
    try {
      ensureBinding(waitStage, recovery);
      const wait = recovery && callbackBinding.waitStopped || callbackBinding.waitTerminal;
      value = immutable(await bounded(
        () => Reflect.apply(wait, undefined,
          [threadId, turnId, deadline]),
        deadline, 'transport.waitTerminal'));
      before(deadline, waitStage, transferId);
      ensureBinding(waitStage, recovery);
    } catch (cause) {
      if (cause instanceof CarrierHandoffError) throw cause;
      throw new CarrierHandoffError('TERMINAL_OUTCOME_UNKNOWN', `${waitStage} failed`, {
        stage: waitStage, transferId, reconciliationRequired: true,
        details: {threadId, turnId, cause: errorData(cause)},
      });
    }
    exactTerminal(value, threadId, turnId, waitStage, transferId);
    return value;
  }

  async function verifyStage(name, facts) {
    ensureWork(`verify:${name}`);
    checkOwnerBasis(name);
    let result;
    try {
      ensureBinding(`verify:${name}`);
      result = immutable(await bounded(
        () => Reflect.apply(callbackBinding.verify, undefined,
          [name, immutable({packet, ledger: recordState, ...facts}), workDeadlineMs]),
        workDeadlineMs, `verify:${name}`));
      ensureWork(`verify:${name}`);
      checkOwnerBasis(name);
      ensureBinding(`verify:${name}`);
    } catch (cause) {
      if (cause instanceof CarrierHandoffError) throw cause;
      throw new CarrierHandoffError('VERIFIER_FAILED', `${name} verifier failed`, {
        stage: name, transferId, reconciliationRequired: nativeMutation,
        details: {cause: errorData(cause)},
      });
    }
    const requirements = verificationRequirements(name);
    const requestsContext = name === 'accepted' && result.decision === 'request-context';
    const allowed = result.decision === 'allow' || requestsContext;
    let requestContextValid = true;
    if (requestsContext) {
      try { text(result.additionalInput, 'accepted.additionalInput', MAX_TEXT); }
      catch (_) { requestContextValid = false; }
      requestContextValid = requestContextValid && result.sourceIdle === true &&
        result.intakeEffectsVerified === true;
    }
    if (!allowed || !requestContextValid || result.scopeRef !== plan.scopeRef ||
        !matchesPendingInput(result, ownerDecision?.pendingInputSha256) ||
        result.authorityRef !== plan.authorityRef ||
        result.stateRef !== plan.stateRef || typeof result.sourceRef !== 'string' ||
        !result.sourceRef.trim() || result.sourceRecoveryReady !== true ||
        (!requestsContext && Object.entries(requirements)
          .some(([key, expected]) => result[key] !== expected))) {
      fail('VERIFICATION_DENIED', `${name} verifier did not allow the transition`, {
        stage: name, transferId, reconciliationRequired: nativeMutation,
        details: {required: requirements, decision: result.decision || null},
      });
    }
    verificationSourceRefs[name] = result.sourceRef;
    return result;
  }

  // A terminal notification can precede a lost interrupt reply or a failed
  // wait. Read only the bound journal. Never wait again or settle the RPC.
  function observedSourceStop(threadId, turnId) {
    if (!nativeMutation || !bindingCertain || !callbackBinding.sourceTurnState) return null;
    try {
      ensureBinding('quiesce-source:observation', true);
      const observed = Reflect.apply(callbackBinding.sourceTurnState, undefined, [threadId, turnId]);
      if (!observed?.terminal || observed.active) return null;
      const terminal = immutable(observed.terminal);
      if (Object.hasOwn(terminal, 'id') ||
          (terminal.params?.turnId != null && terminal.params.turnId !== turnId)) return null;
      exactTerminal(terminal, threadId, turnId, 'quiesce-source:observation', transferId);
      return sourceStopReceipt(terminal);
    } catch {
      // Missing or contradictory evidence must not replace the first failure.
      return null;
    }
  }

  function activeTarget() {
    const observed = Reflect.apply(callbackBinding.targetTurnState, undefined,
      [targetThreadId, targetTurnId]);
    if (observed?.terminal) {
      exactTerminal(observed.terminal, targetThreadId, targetTurnId, 'recovery:target-observation', transferId);
      targetTurnTerminal = true;
    }
    return !targetTurnTerminal && observed?.active === true;
  }

  async function bestEffortTargetStop() {
    if (!recorderCertain || !bindingCertain) {
      return {attempted: false, recorderCertain, bindingCertain};
    }
    if (!callbackBinding.targetTurnState) {
      try { checkOwnerBasis('recovery:binding'); }
      catch (_) { return {attempted: false, ownerBasisChanged: true}; }
    }
    try { ensureBinding('recovery:binding', true); }
    catch (_) { return {attempted: false, recorderCertain, bindingCertain: false}; }
    if (nativeRequestUnresolved || !targetThreadId || !targetTurnId || targetTurnTerminal ||
        performance.now() >= recoveryDeadlineMs) {
      return {attempted: false, unresolvedNativeRequest: nativeRequestUnresolved};
    }
    const recovery = {attempted: false, threadId: targetThreadId, turnId: targetTurnId};
    try {
      if (callbackBinding.targetTurnState && !activeTarget()) {
        return {...recovery, terminalObserved: targetTurnTerminal, targetControlUnconfirmed: !targetTurnTerminal};
      }
      if (recorderCertain && revision !== null) {
        await record({...recordState, phase: 'reconciliation-required', sourceRecovery: 'retained',
          pendingEffect: {method: 'turn/interrupt', threadId: targetThreadId, turnId: targetTurnId}}, true);
      }
      ensureRecovery('recovery:target-interrupt');
      recovery.attempted = true;
      recovery.interrupt = await request('turn/interrupt',
        {threadId: targetThreadId, turnId: targetTurnId}, 'recovery:target-interrupt', true, true);
      recovery.terminal = await waitTerminal(targetThreadId, targetTurnId,
        'recovery:target-terminal', true);
      targetTurnTerminal = true;
      if (recorderCertain && revision !== null) {
        await record({...recordState, phase: 'reconciliation-required', sourceRecovery: 'retained',
          pendingEffect: null, recoveryStop: {threadId: targetThreadId,
            turnId: targetTurnId, terminalObserved: true}}, true);
      }
    } catch (error) {
      if (error.code === 'TARGET_CONTROL_UNCONFIRMED') recovery.attempted = false;
      recovery.error = errorData(error);
    }
    return immutable(recovery);
  }

  async function handleFailure(cause) {
    const original = cause instanceof CarrierHandoffError ? cause :
      new CarrierHandoffError('HANDOFF_FAILED', 'carrier handoff failed', {
        stage, transferId, reconciliationRequired: nativeMutation || unresolvedEffect !== null,
        details: {cause: errorData(cause)},
      });
    const recovery = await bestEffortTargetStop();
    const reconciliationRequired = original.reconciliationRequired || nativeMutation ||
      unresolvedEffect !== null || writerTransferred || targetThreadId !== null ||
      !recorderCertain || !bindingCertain;
    const retainedPendingEffect = unresolvedEffect;
    // A release-stage failure after the verified continuation keeps the
    // release-authorized phase and preserves the original attempt's identity,
    // request and response materials, so the finalization release-recovery
    // entry can later confirm the effect without resending anything. Every
    // other failure stage keeps the reconciliation-required record unchanged.
    const releaseStageFailure = original.stage === 'release:source-unsubscribe' &&
      original !== ownerFault && writerTransferred;
    if (recorderCertain && bindingCertain && revision !== null) {
      try {
        await record({...recordState,
          phase: releaseStageFailure ? 'release-authorized' :
            reconciliationRequired ? 'reconciliation-required' : 'held',
          sourceRecovery: 'retained',
          pendingEffect: retainedPendingEffect,
          failure: {
            ...directStop,
            code: original.code,
            stage: original.stage,
            targetThreadId,
            targetTurnId,
            targetTurnTerminal,
            writerTransferred,
            recovery,
            ...(releaseStageFailure ? {originalError: recordState.failure?.originalError || {
              code: original.code, message: original.message, stage: original.stage,
              details: plainObject(original.details) ? cloneData(original.details) : null,
            }} : {}),
          },
          ...(releaseStageFailure || releaseAttemptObservation?.nativeStatus === 'unsubscribed' ? {
            releaseIntent: {
              kind: 'native-unsubscribe',
              threadId: plan.source.threadId,
              sourceConnectionId: connectionBinding.connectionId,
              currentConnectionId: transport.connectionId,
            },
            releaseObservation: {
              response: releaseAttemptObservation?.response ?? null,
              nativeStatus: releaseAttemptObservation?.nativeStatus ?? null,
              // The throw path carries the reference in the pending effect,
              // which survives across repeated failure handling; the
              // unrecognized-response path never had one.
              requestRef: releaseAttemptObservation === null ?
                (retainedPendingEffect?.requestRef ?? null) : null,
            },
          } : {}),
        }, true);
      } catch (_) {
        recorderCertain = false;
      }
    }
    throw new CarrierHandoffError(original.code, original.message, {
      stage: original.stage,
      transferId,
      reconciliationRequired,
      state: {
        ...directStop,
        targetThreadId,
        targetTurnId,
        targetTurnTerminal,
        writer: writerTransferred ? 'target-or-unknown' : 'source-or-unknown',
        sourceRecovery: 'retained',
        recorderRevision: recorderCertain ? revision : null,
        scopeRef: plan.scopeRef,
        lease,
        bindingCertain,
        nativeRequestUnresolved,
        pendingEffect: retainedPendingEffect,
        ...(releaseAttemptObservation ? {releaseObservation: releaseAttemptObservation} : {}),
      },
      details: {
        planDigest,
        scopeRef: plan.scopeRef,
        lease,
        connectionId: connectionBinding.connectionId,
        hostVersion: connectionBinding.hostVersion,
        recorderRevision: recorderCertain ? revision : null,
        recorderCertain,
        bindingCertain,
        writer: writerTransferred ? 'target-or-unknown' : 'source-or-unknown',
        sourceRecovery: 'retained',
        targetThreadId,
        targetTurnId,
        targetTurnTerminal,
        nativeRequestUnresolved,
        pendingEffect: retainedPendingEffect,
        recovery,
        original: original.details,
      },
    });
  }

  async function runCore(observedSourceTerminal = null, beginRequired = true) {
    try {
      if (beginRequired) await begin();

      stage = 'prepare';
      const sourceReadBefore = await request('thread/read', {threadId: plan.source.threadId},
        'prepare:source-read');
    observeSourceThread(sourceReadBefore, stage);
    let sourceTerminal = observedSourceTerminal;
    // A pause saved by a second client may never enter this connection's
    // journal. Pin the completed source turn while it is still current.
    // A different tip invalidates the decision even if a later note covers
    // the pause. No history replay or search for a newer permission.
    const sourceId = plan.source.threadId;
    const expectedTurn = ownerDecision?.turnId ?? plan.source.turnId;
    let sourceTip, sourceRevision, sourceHistory;
    // Keep the tip check across reviews. Before creating, sending,
    // transferring or releasing, also match the earlier instructions.
    // Retain one digest per turn while streaming, never the whole chat.
    async function checkSourceTip(header = sourceReadBefore.thread, all = false) {
      if (!callbackBinding.receiverGuard || !expectedTurn) return;
      const tipStage = stage + ':source-tip';
      const changed = () => fail('OWNER_BASIS_CHANGED', 'source history changed before dispatch', {
        stage: tipStage, transferId, reconciliationRequired: nativeMutation});
      const complete = all || sourceHistory === undefined;
      const turns = [], seen = new Set();
      let tip, version;
      function visit(turn) {
        if (typeof turn?.id !== 'string' || !turn.id.trim() || seen.has(turn.id) ||
            !consistentTurn(turn, sourceId) || !['completed', 'failed', 'interrupted'].includes(turn.status) ||
            ![undefined, 'full'].includes(turn.itemsView) || !Array.isArray(turn.items)) changed();
        seen.add(turn.id);
        if (!tip) tip = turn;
        turns.push(sourceTipDigest(turn));
      }
      if (header.historyMode !== sourceReadBefore.thread.historyMode) changed();
      if (header.historyMode === 'paginated') {
        const cursors = new Set();
        let cursor;
        for (;;) {
          const page = await request('thread/turns/list', {threadId: sourceId,
            sortDirection: 'desc', itemsView: 'full', limit: 1, ...(cursor ? {cursor} : {})}, tipStage);
          if (!plainObject(page) || !Array.isArray(page.data) || page.data.length !== 1 ||
              page.data[0]?.itemsView !== 'full') changed();
          const current = page.itemsRevision ?? null;
          if (version === undefined) version = current;
          if (version !== current || (current !== null && (typeof current !== 'string' || !current.trim()))) changed();
          visit(page.data[0]);
          cursor = page.nextCursor;
          if (cursor === null) break;
          if (typeof cursor !== 'string' || !cursor.trim() || cursors.has(cursor)) changed();
          if (!complete) break;
          cursors.add(cursor);
        }
      } else {
        const read = await request('thread/read', {threadId: sourceId, includeTurns: true},
          tipStage);
        const full = observeSourceThread(read, tipStage);
        if (full.historyMode !== sourceReadBefore.thread.historyMode ||
            ![undefined, 'legacy'].includes(full.historyMode) ||
            !['idle', 'notLoaded'].includes(full.status?.type) || !Array.isArray(full.turns)) changed();
        for (let i = full.turns.length - 1; i >= 0; --i) visit(full.turns[i]);
      }
      if (tip?.id !== expectedTurn || tip.status !== (sourceTerminal?.params?.turn?.status ?? 'completed')) changed();
      const decision = sourceTerminal ?? ownerTerminal;
      if (!sourceTip && decision) {
        const summary = decision.params.turn;
        const shown = summary.items ?? [];
        if (!Array.isArray(shown) || !matchesReceiverItems(tip.items.map(receiverItemDigest),
          shown.map(receiverItemDigest), summary.itemsView === 'full')) changed();
        if (callbackBinding.sourceGuard) {
          try {
            // A prepared proposal can be dispatched without the live channel.
            // Check from the original request, not just its eventual terminal.
            receiptGuard = proposalRequest
              ? callbackBinding.sourceGuard(decision, true, proposalRequest)
              : callbackBinding.sourceGuard(decision, true);
            assertOwnerCurrent(receiptGuard, tip);
          } catch { changed(); }
        }
      }
      if (sourceTip && (sourceTip !== turns[0] || sourceRevision !== version)) changed();
      if (complete || header.historyMode !== 'paginated') {
        const observed = digest(turns);
        if (sourceHistory && sourceHistory !== observed) changed();
        sourceHistory = observed;
      }
      sourceRevision = version;
      sourceTip = turns[0];
      checkOwnerBasis(tipStage);
    }
    if (ownerDecision || sourceTerminal) await checkSourceTip();
    const prepared = await verifyStage('prepare', {
      connectionId: transport.connectionId,
      hostVersion: transport.hostVersion,
      source: plan.source,
      sourceRead: sourceReadBefore,
    });
    await record({...recordState, phase: 'prepared', pendingEffect: null,
      sourceRead: summarizeThread(sourceReadBefore), verification: {prepare: prepared.sourceRef}});

    if (plan.source.turnId && !sourceTerminal) {
      stage = 'quiesce-source';
      const {threadId, turnId} = plan.source;
      await record({...recordState, phase: 'quiescing-source',
        pendingEffect: {method: 'turn/interrupt', threadId, turnId}});
      try {
        await request('turn/interrupt', {threadId, turnId}, stage, true);
        sourceTerminal = await waitTerminal(threadId, turnId, 'quiesce-source:terminal');
      } catch (cause) {
        directStop = observedSourceStop(threadId, turnId);
        throw cause;
      }
      directStop = sourceStopReceipt(sourceTerminal);
    }

    stage = 'quiesced';
    const sourceReadAfter = await request('thread/read', {threadId: plan.source.threadId},
      'quiesced:source-read');
    observeSourceThread(sourceReadAfter, stage);
    await checkSourceTip(sourceReadAfter.thread);
    const quiesced = await verifyStage('quiesced', {
      connectionId: transport.connectionId,
      hostVersion: transport.hostVersion,
      source: plan.source,
      sourceReadBefore,
      sourceReadAfter,
      sourceTerminal,
    });
    idleThread(sourceReadAfter, stage, transferId);
    await record({...recordState, phase: 'source-quiesced', pendingEffect: null,
      sourceRead: summarizeThread(sourceReadAfter),
      ...(sourceTip ? {sourceTipDigest: sourceTip, sourceHistoryDigest: sourceHistory} : {}),
      verification: {...recordState.verification, quiesced: quiesced.sourceRef}});

    stage = 'target-created';
    await record({...recordState, phase: 'starting-target', pendingEffect: {
      method: 'thread/start', fresh: true, persistent: true, readOnly: true,
    }});
    const startParams = {
      cwd: plan.target.cwd,
      model: plan.target.model,
      ...(plan.target.modelProvider ? {modelProvider: plan.target.modelProvider} : {}),
      ...(Object.hasOwn(plan.target, 'dynamicTools') ? {dynamicTools: plan.target.dynamicTools} : {}),
      ephemeral: false,
      sandbox: 'read-only',
      approvalPolicy: 'never',
    };
    await checkSourceTip(undefined, true);
    const targetStart = await request('thread/start', startParams, 'target-created:thread-start', true);
    targetThreadId = threadFrom(targetStart, null, stage, transferId).id;
    if (targetThreadId === plan.source.threadId) {
      fail('TARGET_NOT_FRESH', 'native target reused the source thread', {
        stage, transferId, reconciliationRequired: true,
      });
    }
    await record({...recordState, phase: 'target-started', target: {threadId: targetThreadId},
      pendingEffect: {method: 'thread/read', threadId: targetThreadId}});
    guardReceiver(null);
    let targetRead = await request('thread/read', {threadId: targetThreadId},
      'target-created:thread-read');
    threadFrom(targetRead, targetThreadId, stage, transferId);
    const targetCreated = await verifyStage('target-created', {
      connectionId: transport.connectionId,
      hostVersion: transport.hostVersion,
      source: plan.source,
      target: {threadId: targetThreadId},
      requestedSettings: startParams,
      startResponse: targetStart,
      targetRead,
    });
    await record({...recordState, phase: 'target-created', pendingEffect: null,
      targetRead: summarizeThread(targetRead),
      verification: {...recordState.verification, targetCreated: targetCreated.sourceRef}});

    const intakeTurns = [];
    const intakeTerminals = [];
    const intakeVerificationSourceRefs = [];
    const seenIntakeTurnIds = new Set();
    let intake = null;
    let intakeTerminal = null;
    let intakeTurnId = null;
    let sourceReadAccepted = null;
    let accepted = null;
    let continuationInput = plan.continuation.input;
    // A second window can save a correction during review or while a
    // recorder write is pending. Recheck the completed prefix after the
    // last write before dispatch, including the empty first intake.
    // Reading and sending are separate calls.
    // Keep live guards through dispatch for changes the host announces.
    async function refreshReceiver(includeContinuation = false, dispatch = false) {
      if (!receiverGuard) return;
      const read = await readRecoveryThread(targetThreadId,
        (method, params) => request(method, params, stage + ':receiver-history'),
        {fresh: !intakeTurns.length});
      const {turns, ...header} = threadFrom(read, targetThreadId, stage, transferId);
      const last = Array.isArray(turns) && turns.at(-1);
      if (header.ephemeral !== false || !['idle', 'notLoaded'].includes(header.status?.type) ||
          !Array.isArray(turns) || turns.length !== intakeTurns.length + Number(includeContinuation) ||
          !turns.every(t => consistentTurn(t, targetThreadId) && t.status === 'completed') ||
          !matchesIntakes(intakeTurns, turns, targetThreadId, plan) ||
          (includeContinuation && (last.id !== targetTurnId || nativeInput(last) !== continuationInput)) ||
          !matchesReceiverHistory(receiverHistory, turns, true)) {
        fail('TARGET_BASIS_CHANGED', 'receiver history differs from the reviewed turns', {
          stage, transferId, reconciliationRequired: true});
      }
      if (last) {
        try { assertOwnerCurrent(receiverGuard, last); }
        catch (cause) {
          fail('TARGET_BASIS_CHANGED', 'receiver completion differs from history', {
            stage, transferId, reconciliationRequired: true, details: {cause: errorData(cause)}});
        }
      }
      if (turns.length && turns.length !== receiverHistory?.length) receiverHistory = receiverHistoryOf(turns);
      if (!releaseAttemptObservation) await checkSourceTip(undefined, dispatch);
      checkOwnerBasis(stage);
      targetRead = immutable({...read, thread: header});
    }
    let continuationRevision;
    let nextIntakeInput = plan.handoffText;
    while (true) {
      stage = 'intake';
      const inputDigest = digest(nextIntakeInput);
      const intakeParams = immutable({
        threadId: targetThreadId,
        input: [{type: 'text', text: nextIntakeInput}],
        ...(Object.hasOwn(plan.target, 'effort') ? {effort: plan.target.effort} : {}),
        sandboxPolicy: {type: 'readOnly'},
      });
      await record({...recordState, phase: 'starting-intake', intakeTurns,
        intakeTerminals, pendingEffect: {method: 'turn/start',
          params: intakeParams, input: nextIntakeInput, inputDigest}});
      await refreshReceiver(false, true);
      targetTurnId = null;
      targetTurnTerminal = false;
      intake = await request('turn/start', intakeParams, 'intake:turn-start', true);
      try {
        targetTurnId = turnFrom(intake, targetThreadId, stage, transferId).id;
        if (seenIntakeTurnIds.has(targetTurnId)) {
          fail('INTAKE_TURN_REUSED', 'read-only intake reused an observed turn identity', {
            stage, transferId, reconciliationRequired: true,
          });
        }
      } catch (error) {
        nativeRequestUnresolved = true;
        unresolvedEffect = immutable({method: 'turn/start', params: intakeParams});
        targetTurnId = null;
        throw error;
      }
      seenIntakeTurnIds.add(targetTurnId);
      intakeTurnId = targetTurnId;
      intakeTurns.push(immutable({threadId: targetThreadId, turnId: intakeTurnId,
        input: nextIntakeInput, inputDigest}));
      await record({...recordState, phase: 'intake-started', intakeTurns,
        intakeTerminals, intakeTurn: {threadId: targetThreadId, turnId: intakeTurnId},
        pendingEffect: null});
      intakeTerminal = await waitTerminal(targetThreadId, intakeTurnId, 'intake:terminal');
      targetTurnTerminal = true;
      requireCompleted(intakeTerminal, targetThreadId, intakeTurnId,
        'intake:terminal', transferId, intake);
      guardReceiver(intakeTerminal);
      intakeTerminals.push(immutable({threadId: targetThreadId, turnId: intakeTurnId,
        status: terminalView(intakeTerminal).status}));

      stage = 'accepted';
      await record({...recordState, phase: 'checking-acceptance', intakeTurns,
        intakeTerminals, pendingEffect: {method: 'thread/read',
          threadId: plan.source.threadId}});
      sourceReadAccepted = await request('thread/read', {threadId: plan.source.threadId},
        'accepted:source-read');
      observeSourceThread(sourceReadAccepted, stage);
      await refreshReceiver();
      accepted = await verifyStage('accepted', {
        connectionId: transport.connectionId,
        hostVersion: transport.hostVersion,
        source: plan.source,
        target: {threadId: targetThreadId},
        intakeTurns,
        intakeTerminals,
        intakeTurn: summarizeTurn(intake, targetThreadId),
        intakeTerminal,
        sourceRead: sourceReadAccepted,
        targetRead,
      });
      idleThread(sourceReadAccepted, stage, transferId);
      await refreshReceiver();
      intakeVerificationSourceRefs.push(accepted.sourceRef);
      verificationSourceRefs[`accepted:${intakeTurns.length}`] = accepted.sourceRef;
      if (accepted.decision === 'allow') {
        if (intakeTurns.length > 1) {
          // A read-only correction can invalidate an initially safe action.
          // Require the reviewer to select it again before moving the lease.
          const current = intakeTurns.at(-1), revision = accepted.revisedContinuation;
          if (!plainObject(revision) || Object.keys(revision).sort().join(',') !== 'input,intakeDigest,intakeTurnId' ||
              revision.intakeTurnId !== current.turnId || revision.intakeDigest !== current.inputDigest ||
              typeof revision.input !== 'string' || !revision.input.trim() || revision.input.length > MAX_TEXT) {
            fail('SUPPLEMENT_REVIEW_REQUIRED', 'review the continuation against the latest intake', {
              stage, transferId, reconciliationRequired: true,
            });
          }
          continuationInput = revision.input;
          continuationRevision = immutable({intakeTurnId: current.turnId, intakeDigest: current.inputDigest,
            inputDigest: digest(continuationInput), sourceRef: accepted.sourceRef});
        } else if (Object.hasOwn(accepted, 'revisedContinuation')) {
          fail('UNEXPECTED_CONTINUATION_REVISION', 'no additional intake was requested', {stage, transferId});
        }
        break;
      }
      nextIntakeInput = accepted.additionalInput;
      await record({...recordState, phase: 'context-requested', intakeTurns,
        intakeTerminals, sourceRead: summarizeThread(sourceReadAccepted),
        contextRequest: {input: nextIntakeInput, inputDigest: digest(nextIntakeInput),
          sourceRef: accepted.sourceRef}, pendingEffect: null,
        verification: {...recordState.verification,
          accepted: [...intakeVerificationSourceRefs]}});
    }
    await record({...recordState, phase: 'target-accepted', intakeTurns,
      ...(continuationRevision ? {continuationRevision} : {}),
      intakeTerminals, pendingEffect: null, sourceRead: summarizeThread(sourceReadAccepted),
      verification: {...recordState.verification,
        accepted: [...intakeVerificationSourceRefs]}});

    stage = 'writer-transfer';
    await refreshReceiver(false, true);
    await record({...recordState, phase: 'writer-transferred', writer: 'target',
      writerThreadId: targetThreadId, sourceRecovery: 'retained', pendingEffect: null});
    writerTransferred = true;

    stage = 'continue';
    const continueVerdict = await verifyStage('continue', {
      continuationInput,
      connectionId: transport.connectionId,
      hostVersion: transport.hostVersion,
      source: plan.source,
      target: {threadId: targetThreadId},
      sourceRead: sourceReadAccepted,
      targetRead,
      recordedWriter: recordState.writer,
    });
    await refreshReceiver();
    await record({...recordState, phase: 'continuation-authorized',
      verification: {...recordState.verification, continue: continueVerdict.sourceRef},
      pendingEffect: {method: 'turn/start', threadId: targetThreadId,
        purpose: 'first-bounded-continuation'}});
    await refreshReceiver(false, true);

    stage = 'continuation';
    const continuationParams = immutable({
      threadId: targetThreadId,
      input: [{type: 'text', text: continuationInput}],
      ...(Object.hasOwn(plan.target, 'effort') ? {effort: plan.target.effort} : {}),
      sandboxPolicy: plan.continuation.sandboxPolicy,
    });
    targetTurnId = null;
    targetTurnTerminal = false;
    const continuation = await request('turn/start', continuationParams,
      'continuation:turn-start', true);
    try {
      targetTurnId = turnFrom(continuation, targetThreadId, stage, transferId).id;
      if (seenIntakeTurnIds.has(targetTurnId)) {
        fail('CONTINUATION_TURN_REUSED', 'continuation reused an observed intake turn identity', {
          stage, transferId, reconciliationRequired: true,
        });
      }
    } catch (error) {
      nativeRequestUnresolved = true;
      unresolvedEffect = immutable({method: 'turn/start', params: continuationParams});
      targetTurnId = null;
      throw error;
    }
    await record({...recordState, phase: 'continuation-started', continuationTurn: {
      threadId: targetThreadId, turnId: targetTurnId}, pendingEffect: null});
    const continuationTerminal = await waitTerminal(targetThreadId, targetTurnId,
      'continuation:terminal');
    targetTurnTerminal = true;
    requireCompleted(continuationTerminal, targetThreadId, targetTurnId,
      'continuation:terminal', transferId, continuation);

    guardReceiver(continuationTerminal);
    stage = 'continued';
    // Bind the full first result before a verifier or recorder can yield.
    await refreshReceiver(true);
    const continued = await verifyStage('continued', {
      connectionId: transport.connectionId,
      hostVersion: transport.hostVersion,
      source: plan.source,
      target: {threadId: targetThreadId},
      continuationTurn: summarizeTurn(continuation, targetThreadId),
      continuationTerminal,
      recordedWriter: recordState.writer,
    });
    await record({...recordState, phase: 'continued', pendingEffect: null,
      verification: {...recordState.verification, continued: continued.sourceRef}});

    stage = 'release';
    await record({...recordState, phase: 'checking-release', pendingEffect: {
      method: 'thread/read', threadId: plan.source.threadId,
    }});
    const releaseSourceRead = await request('thread/read', {threadId: plan.source.threadId},
      'release:source-read');
    observeSourceThread(releaseSourceRead, stage);
    const releaseTargetRead = await request('thread/read', {threadId: targetThreadId},
      'release:target-read');
    threadFrom(releaseTargetRead, targetThreadId, stage, transferId);
    const release = await verifyStage('release', {
      connectionId: transport.connectionId,
      hostVersion: transport.hostVersion,
      source: plan.source,
      target: {threadId: targetThreadId},
      sourceRead: releaseSourceRead,
      targetRead: releaseTargetRead,
      continuationTerminal,
      recordedWriter: recordState.writer,
    });
    idleThread(releaseSourceRead, stage, transferId);
    await refreshReceiver(true);
    const normalReleaseAttempt = immutable({kind: 'verified-continuation-release',
      transferId, scopeRef: plan.scopeRef, sourceThreadId: plan.source.threadId,
      targetThreadId, connection: connectionBinding,
      continuationTurn: recordState.continuationTurn, continuationTerminal,
      continuedSourceRef: continued.sourceRef, releaseSourceRef: release.sourceRef,
      request: {method: 'thread/unsubscribe', params: {threadId: plan.source.threadId}}});
    await record({...recordState, phase: 'release-authorized', normalReleaseAttempt, pendingEffect: {
      method: 'thread/unsubscribe', threadId: plan.source.threadId,
    }, verification: {...recordState.verification, release: release.sourceRef,
      normalReleaseAuthorized: release.sourceRef}});
    await refreshReceiver(true, true);
    const unsubscribe = await request('thread/unsubscribe', {threadId: plan.source.threadId},
      'release:source-unsubscribe', true);
    // Preserve the native response even if source activity invalidates the
    // owner's completion decision during the final commit or readback.
    releaseAttemptObservation = immutable({response: cloneData(unsubscribe),
      nativeStatus: plainObject(unsubscribe) && typeof unsubscribe.status === 'string' ? unsubscribe.status : null});
    if (!plainObject(unsubscribe) || unsubscribe.status !== 'unsubscribed') {
      nativeRequestUnresolved = true;
      unresolvedEffect = immutable({method: 'thread/unsubscribe',
        params: {threadId: plan.source.threadId}});
      fail('UNSUBSCRIBE_OUTCOME_UNKNOWN', 'source unsubscribe lacked a positive native receipt', {
        stage: 'release:source-unsubscribe', transferId, reconciliationRequired: true,
      });
    }
    const nativeHistoryRetained = sourceEphemeral === null ? null : !sourceEphemeral;
    checkOwnerBasis('release:source-unsubscribe');
    await record({...recordState, phase: 'source-subscription-released',
      sourceRecovery: 'retained', sourceEphemeral, nativeHistoryRetained, pendingEffect: null,
      ...(ownerDecision ? {releaseObservation: {...releaseAttemptObservation, requestRef: null}} : {}),
      subscriptionRelease: {threadId: plan.source.threadId, observed: true}});

    // Consume the acknowledged revision before checking for drift. A change
    // during the commit or its readback must retain the native release receipt
    // and can only correct the revision and lease actually acknowledged.
    checkOwnerBasis('release:committed');
    ensureBinding('release:committed');
    let releasedRecord;
    if (callbackBinding.releaseRead) {
      releasedRecord = immutable(await bounded(() => Reflect.apply(callbackBinding.releaseRead,
        undefined, [transferId, plan.scopeRef]), workDeadlineMs, 'recorder.read released transfer'));
      ensureBinding('release:readback');
      checkOwnerBasis('release:readback');
      if (releasedRecord?.revision !== revision || canonical(releasedRecord.lease) !== canonical(lease) ||
          releasedRecord.state?.transferId !== transferId || releasedRecord.state?.planDigest !== planDigest ||
          releasedRecord.state?.writerThreadId !== targetThreadId || releasedRecord.state?.pendingEffect !== null ||
          releasedRecord.state?.phase !== 'source-subscription-released' ||
          canonical(releasedRecord.state.receiverHistory) !== canonical(receiverHistory) ||
          canonical(releasedRecord.state?.ownerDecision ?? null) !== canonical(ownerDecision)) {
        fail('RELEASE_RECORD_CHANGED', 'released transfer readback differs from the acknowledged record',
          {stage: 'release:readback', transferId, reconciliationRequired: true});
      }
    }
    // A write can reach the receiver while the successful unsubscribe is
    // recorded or read back. Keep that receipt and hold the changed transfer.
    await refreshReceiver(true);
    return immutable({
      status: 'handed-off',
      ...(releasedRecord ? {releasedRecord} : {}),
      transferId,
      scopeRef: plan.scopeRef,
      sourceThreadId: plan.source.threadId,
      targetThreadId,
      planDigest,
      connectionId: transport.connectionId,
      hostVersion: transport.hostVersion,
      source: {
        threadId: plan.source.threadId,
        turnId: plan.source.turnId || null,
        subscriptionReleased: true,
        ephemeral: sourceEphemeral,
        nativeHistoryRetained,
        archived: false,
        deleted: false,
      },
      target: {
        threadId: targetThreadId,
        intakeTurnId,
        intakeTurnIds: intakeTurns.map((item) => item.turnId),
        continuationTurnId: continuation.turn.id,
      },
      writer: 'target',
      sourceSubscriptionReleased: true,
      sourceRecoveryRetained: true,
      sourceUnloaded: null,
      revision,
      lease,
      sourceRecovery: {
        ready: release.sourceRecoveryReady,
        nativeHistoryRetained,
        subscriptionReleased: true,
      },
      evidence: {
        recorderRevision: revision,
        verificationSourceRefs,
        intakeTurnIds: intakeTurns.map((item) => item.turnId),
        intakeTerminals,
        intakeVerificationSourceRefs,
        intakeTerminal,
        continuationTerminal,
        unsubscribe,
      },
      claimLimit: 'host-controller-bound handoff only; no autonomous or default-Desktop claim',
    });
    } catch (cause) {
      return handleFailure(cause);
    }
  }

  async function prepareProposal(rawNativeRequest) {
    if (!plan.source.turnId) {
      fail('PROPOSAL_SOURCE_TURN_REQUIRED', 'handoff proposal requires an exact active source turn', {
        stage: 'proposal-prepare', transferId,
      });
    }
    if (proposalRequest || revision !== null) {
      fail('PROPOSAL_ALREADY_PREPARED', 'handoff proposal has already been prepared', {
        stage: 'proposal-prepare', transferId, reconciliationRequired: true,
      });
    }
    try {
      stage = 'proposal-prepare';
      proposalRequest = validateProposalRequest(rawNativeRequest, plan, connectionBinding);
      const queued = immutable({
        status: 'queued',
        transferId,
        scopeRef: plan.scopeRef,
        takeoverStarted: false,
        sourceWriterRetained: true,
        message: 'Proposal recorded. Finish this source turn without further actions on the transferred work; takeover has not started and source responsibility is retained.',
      });
      proposalResponse = immutable({
        ...(proposalRequest.jsonrpc === '2.0' ? {jsonrpc: '2.0'} : {}),
        id: proposalRequest.id,
        result: {success: true, contentItems: [{type: 'inputText', text: JSON.stringify(queued)}]},
      });
      const pendingEffect = immutable({
        type: 'tool-response',
        requestId: proposalRequest.id,
        method: proposalRequest.method,
        threadId: proposalRequest.params.threadId,
        turnId: proposalRequest.params.turnId,
        callId: proposalRequest.params.callId,
        tool: proposalRequest.params.tool,
        responseDigest: digest(proposalResponse.result),
      });
      unresolvedEffect = pendingEffect;
      await begin(pendingEffect, 'proposal-preparing');
      await record({...recordState,
        phase: 'proposal-response-pending',
        pendingEffect,
        proposal: {
          connection: connectionBinding,
          nativeRequest: proposalRequest,
          argumentsDigest: digest(proposalRequest.params.arguments),
          reason: proposalRequest.params.arguments.reason,
          checkpointRef: proposalRequest.params.arguments.checkpointRef || null,
          packet,
          responseDigest: pendingEffect.responseDigest,
        },
      });
      stage = 'proposal-response-pending';

      const dispatch = async (rawDispatch) => {
        if (dispatchStarted) {
          throw new CarrierHandoffError('PROPOSAL_DISPATCH_ALREADY_USED',
            'handoff proposal dispatcher is one-shot', {
              stage: 'proposal-dispatch', transferId, reconciliationRequired: true,
              state: {pendingEffect: unresolvedEffect, lease, recorderRevision: revision},
            });
        }
        dispatchStarted = true;
        try {
          ensureWork('proposal-dispatch');
          ensureBinding('proposal-dispatch');
          let observed;
          try {
            observed = validateProposalDispatch(rawDispatch, plan, proposalRequest,
              proposalResponse, transferId);
          } catch (cause) {
            if (cause instanceof CarrierHandoffError) throw cause;
            throw new CarrierHandoffError('INVALID_PROPOSAL_DISPATCH',
              'handoff proposal dispatch evidence is invalid', {
                stage: 'proposal-dispatch', transferId, reconciliationRequired: true,
                details: {cause: errorData(cause)},
              });
          }
          await record({...recordState,
            phase: 'proposal-response-observed',
            pendingEffect: null,
            proposal: {...recordState.proposal,
              completionDigest: digest(observed.toolCompleted),
              completion: {
                method: observed.toolCompleted.method,
                threadId: observed.toolCompleted.params.threadId,
                turnId: observed.toolCompleted.params.turnId,
                callId: observed.toolCompleted.params.item.id,
                status: observed.toolCompleted.params.item.status,
                success: observed.toolCompleted.params.item.success,
              },
              ...sourceStopReceipt(observed.sourceTerminal),
              current: observed.current,
            },
          });
          unresolvedEffect = null;
          return runCore(observed.sourceTerminal, false);
        } catch (cause) {
          return handleFailure(cause);
        }
      };
      return Object.freeze({response: proposalResponse, dispatch});
    } catch (cause) {
      return handleFailure(cause);
    }
  }

  async function runProposal(nativeRequest, channel) {
    exactKeys(channel, ['subscribe', 'respond', 'current'], [], 'proposal channel');
    const callbacks = {};
    for (const key of ['subscribe', 'respond', 'current']) {
      if (typeof channel[key] !== 'function') throw new TypeError(`channel.${key} must be a function`);
      callbacks[key] = channel[key];
    }
    // Only two correlated receipts are retained. The owning receiver continues
    // pumping RPC replies and keeps the original ordered journal independently.
    let toolCompleted = null, sourceTerminal = null, fault = null, boundRequest, sourceVeto;
    let responseStarted = false, accepting = true, unsubscribe = null;
    let wake;
    const ready = new Promise(resolve => { wake = resolve; });
    const channelError = (code, message) => new CarrierHandoffError(code, message, {
      stage: 'proposal-channel', transferId, reconciliationRequired: true,
    });
    function checkChannelCallbacks(observeOrStop = false) {
      if (Object.keys(callbacks).some(key => callbacks[key] !== channel[key])) {
        bindingCertain = false;
        throw channelError('PROPOSAL_CHANNEL_CHANGED', 'proposal channel callbacks changed');
      }
      if (fault) {
        if (fault !== sourceVeto || !callbackBinding.targetTurnState) bindingCertain = false;
        else if (observeOrStop) return;
        throw fault;
      }
    }
    function checkChannel() {
      if (!accepting) throw fault || channelError('PROPOSAL_CHANNEL_CLOSED',
        'proposal processing has ended; a late callback cannot continue its effects');
      ensureBinding('proposal-channel');
      checkChannelCallbacks();
    }
    function invalidateSource() {
      if (!accepting || fault) return;
      sourceVeto = fault = channelError('PROPOSAL_SOURCE_CHANGED', 'source events do not belong to the queued response');
      wake();
    }
    function observe(envelope) {
      if (!accepting || fault || !plainObject(envelope)) return;
      const params = envelope.params;
      if (!plainObject(params) || params.threadId !== plan.source.threadId) return;
      const tool = envelope.method === 'item/completed' &&
        params.turnId === plan.source.turnId && params.item?.id === boundRequest.params.callId;
      const terminal = envelope.method === 'turn/completed' && params.turn?.id === plan.source.turnId;
      const newTurn = envelope.method === 'turn/started' &&
        params.turn?.id !== plan.source.turnId;
      const changed = newTurn || sourceBasisChanged(envelope);
      if (!tool && !terminal && !changed) return;
      try {
        checkChannel();
        if (envelope.connectionId !== connectionBinding.connectionId ||
            envelope.hostVersion !== connectionBinding.hostVersion) {
          throw channelError('PROPOSAL_EVENT_BINDING_CHANGED', 'proposal event connection differs');
        }
        if (!responseStarted || changed) return invalidateSource();
        const event = immutable({method: envelope.method, params});
        if (canonical(event).length > MAX_TEXT) {
          throw channelError('PROPOSAL_EVENT_TOO_LARGE', 'proposal receipt exceeds the bounded event size');
        }
        const prior = tool ? toolCompleted : sourceTerminal;
        if (prior && digest(prior) !== digest(event)) {
          throw channelError('PROPOSAL_EVENT_CONFLICT', 'conflicting completion for the same native operation');
        }
        if (tool) toolCompleted = event;
        else {
          if (!toolCompleted) {
            throw channelError('PROPOSAL_EVENT_ORDER', 'source terminal arrived before the tool receipt');
          }
          sourceTerminal = event;
        }
        if (toolCompleted && sourceTerminal) wake();
      } catch (error) {
        fault = error;
        wake();
      }
    }
    let prepared, result, failure;
    try {
      // Validate before exposing the receiver or recording a response intent.
      boundRequest = validateProposalRequest(nativeRequest, plan, connectionBinding);
      proposalChannelCheck = checkChannelCallbacks;
      // subscribe must replay the caller's ordered journal from this exact
      // request and attach live delivery without a gap (including reconnects).
      unsubscribe = Reflect.apply(callbacks.subscribe, undefined, [observe, boundRequest, invalidateSource]);
      if (typeof unsubscribe !== 'function') {
        throw channelError('INVALID_PROPOSAL_SUBSCRIPTION', 'subscribe must return its exact synchronous release function');
      }
      checkChannel();
      prepared = await prepareProposal(boundRequest);
      checkChannel();
      responseStarted = true;
      await bounded(() => Reflect.apply(callbacks.respond, undefined,
        [prepared.response, workDeadlineMs, checkChannel]), workDeadlineMs, 'proposal.respond');
      checkChannel();
      await bounded(() => ready, workDeadlineMs, 'proposal.events');
      checkChannel();
      const current = await bounded(() => Reflect.apply(callbacks.current, undefined,
        [workDeadlineMs]), workDeadlineMs, 'proposal.current');
      checkChannel();
      // dispatch owns all existing receipt, CAS, semantic and recovery gates.
      result = await prepared.dispatch({toolCompleted, sourceTerminal, current});
      checkChannel();
    } catch (error) {
      // Preparation/dispatch already preserve their own failures. Channel
      // failures retain the unanswered/uncertain tool response in the same log.
      if (!prepared || dispatchStarted && !result) failure = error;
      else {
        try { await handleFailure(error); } catch (retained) { failure = retained; }
      }
    } finally {
      accepting = false;
      proposalChannelCheck = null;
      if (unsubscribe) {
        try {
          const released = Reflect.apply(unsubscribe, undefined, []);
          if (released && typeof released.then === 'function') {
            throw new TypeError('subscription release must be synchronous');
          }
        } catch (cause) {
          failure = new CarrierHandoffError('PROPOSAL_CHANNEL_RELEASE_FAILED',
            'proposal listener release is unconfirmed; reconcile without replay', {
              stage: 'proposal-channel-release', transferId, reconciliationRequired: true,
              details: {cause: errorData(cause), priorFailure: failure ? errorData(failure) : null,
                completedResult: result || null},
              state: failure?.state || recordState || {},
            });
        }
      }
    }
    if (failure) throw failure;
    return result;
  }

  return Object.freeze({
    runImmediate: () => runCore(null, true),
    prepareProposal,
    runProposal,
  });
}

async function handoff(rawPlan, rawDependencies, completedSource) {
  return createExecution(rawPlan, rawDependencies, completedSource).runImmediate();
}

async function prepareHandoff(rawPlan, rawDependencies, nativeRequest) {
  return createExecution(rawPlan, rawDependencies).prepareProposal(nativeRequest);
}

async function runHandoffProposal(rawPlan, rawDependencies, nativeRequest, channel) {
  return createExecution(rawPlan, rawDependencies).runProposal(nativeRequest, channel);
}

// Resolve only an acknowledged-by-native first continuation whose callback lost
// the receipt. No native mutation method, new writer, release or storage engine;
// the host's read API may refresh its own persisted history projection.
// Close only a failed transfer whose writer never left the source. Unknown
// requests and unlocated targets remain held; this entry issues reads only.
async function reconcileFailedTransfer(rawInput, dependencies) {
  const clock = {wall: Date.now(), monotonic: performance.now()};
  let input, transport, recorder, verify, owner;
  try {
    input = immutable(rawInput);
    exactKeys(input, ['transferId', 'scopeRef', 'authorityRef', 'stateRef',
      'expectedRevision', 'expectedLease', 'deadlineMs'], [], 'failed recovery');
    for (const key of ['transferId', 'scopeRef', 'authorityRef', 'stateRef']) text(input[key], key);
    if (!Number.isSafeInteger(input.deadlineMs) || input.deadlineMs <= clock.wall ||
        input.deadlineMs - clock.wall > MAX_TIMER_MS ||
        !Number.isSafeInteger(input.expectedRevision) || input.expectedRevision < 0) {
      throw new TypeError('fresh bounded deadline and nonnegative revision required');
    }
    exactKeys(input.expectedLease, ['scopeRef', 'transferId', 'writerThreadId', 'token'], [], 'expectedLease');
    for (const key of Object.keys(input.expectedLease)) text(input.expectedLease[key], `expectedLease.${key}`);
    if (input.expectedLease.scopeRef !== input.scopeRef || input.expectedLease.transferId !== input.transferId) {
      throw new TypeError('expected lease differs from recovery scope/transfer');
    }
    exactKeys(dependencies, ['transport', 'recorder', 'verify'], ['completedSource'], 'dependencies');
    owner = retainCompletedSource(dependencies.completedSource);
    ({transport, recorder, verify} = dependencies);
    if (!plainObject(transport) || typeof transport.request !== 'function' ||
        !plainObject(recorder) || typeof recorder.read !== 'function' ||
        typeof recorder.readScope !== 'function' || typeof recorder.settleFailedTransfer !== 'function' ||
        typeof verify !== 'function') throw new TypeError('bound readers, failed settlement and verifier required');
    validateReceiverBinding(transport);
    text(transport.connectionId, 'connectionId'); text(transport.hostVersion, 'hostVersion');
  } catch (error) {
    throw new CarrierHandoffError('INVALID_INPUT', error.message);
  }
  const {transferId} = input;
  const deadline = clock.monotonic + input.deadlineMs - clock.wall;
  const binding = immutable({connectionId: transport.connectionId, hostVersion: transport.hostVersion});
  const callbacks = {request: transport.request, read: recorder.read, scope: recorder.readScope,
    ...receiverBinding(transport), settle: recorder.settleFailedTransfer, verify};
  const readHistory = recoveryHistory(call, transport, deadline);
  let commitInvoked = false, checkReceiver;
  const reject = (code, message, details) => fail(code, message, {
    stage: 'failed-transfer-reconcile', transferId, reconciliationRequired: true, details});
  const checkBinding = () => {
    if (transport.connectionId !== binding.connectionId || transport.hostVersion !== binding.hostVersion ||
        receiverBindingChanged(transport, callbacks) ||
        transport.request !== callbacks.request || recorder.read !== callbacks.read ||
        recorder.readScope !== callbacks.scope || recorder.settleFailedTransfer !== callbacks.settle ||
        dependencies.verify !== callbacks.verify) reject('RECOVERY_BINDING_CHANGED', 'failed recovery binding changed');
  };
  async function call(name, args) {
    checkBinding(); before(deadline, name, transferId);
    // Once settlement is invoked, read back the actual writer and revision
    // before reporting a late notification.
    if (!commitInvoked) checkReceiver?.();
    const result = immutable(await bounded(() => Reflect.apply(callbacks[name], undefined, args), deadline, name));
    checkBinding(); before(deadline, name, transferId);
    if (!commitInvoked) checkReceiver?.();
    return result;
  }
  try {
    const current = await call('read', [transferId, input.scopeRef, deadline]);
    const {state, lease, revision} = current;
    if (revision !== input.expectedRevision || canonical(lease) !== canonical(input.expectedLease)) {
      reject('RECOVERY_SNAPSHOT_CHANGED', 'failed transfer differs from the acknowledged revision/lease');
    }
    if (!plainObject(state)) reject('INVALID_RECOVERY_STATE', 'failed state is unavailable');
    const plan = validatePlan(state.plan, clock.wall, true);
    const basis = bindRecoveryOwner(owner, state, plan, reject);
    if (['transferId', 'scopeRef', 'authorityRef', 'stateRef'].some(k => state[k] !== input[k] || plan[k] !== input[k]) ||
        state.planDigest !== digest(plan) || canonical(state.source) !== canonical(plan.source) ||
        !plainObject(state.connection)) reject('RECOVERY_BINDING_MISMATCH', 'original failed plan or references differ');
    text(state.connection.connectionId, 'original connection'); text(state.connection.hostVersion, 'original host');
    const sourceId = state.source.threadId, targetId = state.target?.threadId ?? null;
    if (!['held', 'reconciliation-required'].includes(state.phase) || state.pendingEffect !== null ||
        state.writer !== 'source' || state.writerThreadId !== sourceId || lease.writerThreadId !== sourceId ||
        state.continuationTurn !== null || state.sourceRecovery !== 'retained' ||
        !plainObject(state.failure) || state.failure.writerTransferred !== false ||
        state.failure.targetThreadId !== targetId || targetId === sourceId ||
        // The last source-tip read still precedes thread/start. A missing
        // target after dispatch (even with a malformed reply) stays unresolved.
        (targetId === null && (state.target !== null || !['prepare', 'prepare:source-read', 'prepare:source-tip',
          'quiesced', 'quiesced:source-read', 'quiesced:source-tip', 'quiesce-source', 'quiesce-source:terminal',
          'target-created:source-tip'].includes(state.failure.stage)))) {
      reject('FAILED_TRANSFER_UNRESOLVED', 'source writer, failure or native effects are unresolved');
    }
    text(state.failure.code, 'original failure code'); text(state.failure.stage, 'original failure stage');
    const sourceRead = await readHistory(sourceId);
    const source = threadFrom(sourceRead, sourceId, 'failed-transfer-reconcile', transferId);
    const terminal = new Set(['completed', 'interrupted', 'failed']);
    if (source.ephemeral !== false || !matchesSourceTerminal(owner, source, state) ||
        !['idle', 'notLoaded'].includes(source.status?.type) ||
        !Array.isArray(source.turns) || source.turns.some(t => !terminal.has(t.status)) ||
        (plan.source.turnId && !source.turns.some(t => t.id === plan.source.turnId))) {
      reject('RECOVERY_NATIVE_MISMATCH', 'source is not a persistent idle source with terminal history');
    }
    const intakes = state.intakeTurns ?? [];
    if (!Array.isArray(intakes) || new Set(intakes.map(t => t.turnId)).size !== intakes.length ||
        (targetId === null && (intakes.length || state.intakeTurn !== null || state.failure.targetTurnId !== null))) {
      reject('RECOVERY_EVIDENCE_CONFLICT', 'intake identities are unavailable or contradictory');
    }
    let targetRead = null;
    // A denied, newly created target may have no storage yet. Require the
    // original live connection's exact signal on both passes of both reads.
    // A different reader can still present ordinary complete native history.
    const original = state.connection.connectionId === binding.connectionId &&
      state.connection.hostVersion === binding.hostVersion;
    const fresh = original && !intakes.length && state.intakeTurn === null &&
      state.failure.targetTurnId === null && state.failure.targetTurnTerminal === false;
    let checkOpening;
    async function readTarget() {
      let waiting = false;
      const result = await readHistory(targetId, {fresh, onBeforeFirst(error, header) {
        if (header.status.type !== 'idle' || targetRead && (!checkOpening ||
            canonical(targetRead.thread) !== canonical(header) && !sameNewHeader(targetRead.thread, header))) {
          reject('RECOVERY_NATIVE_MISMATCH', 'new receiver header changed');
        }
        waiting = true;
        assertOwnerCurrent(error.check, callbacks.request);
        checkOpening ??= () => assertOwnerCurrent(error.check, callbacks.request);
      }});
      if (!waiting && checkOpening) reject('RECOVERY_NATIVE_MISMATCH', 'new receiver storage changed');
      checkOpening?.();
      return result;
    }
    if (targetId !== null) {
      text(targetId, 'target thread');
      // Keep live activity separate from the before-first storage proof.
      // An ordinary page, even an empty one, grants no clock exception.
      checkReceiver = bindRecoveryReceiver(callbacks, binding, state, state.failure.targetTurnId, reject);
      targetRead = await readTarget();
      const target = threadFrom(targetRead, targetId, 'failed-transfer-reconcile', transferId);
      if (target.ephemeral !== false || !['idle', 'notLoaded'].includes(target.status?.type) ||
          !Array.isArray(target.turns) || target.turns.length !== intakes.length ||
          (intakes.length ? state.failure.targetTurnId !== intakes[intakes.length - 1].turnId ||
            state.intakeTurn?.turnId !== state.failure.targetTurnId || state.failure.targetTurnTerminal !== true :
            state.failure.targetTurnId !== null || state.intakeTurn !== null)) {
        reject('RECOVERY_NATIVE_MISMATCH', 'target history is active, incomplete or changed');
      }
      if (!matchesIntakes(intakes, target.turns, targetId, plan) ||
          !matchesReceiverHistory(state.receiverHistory, target.turns, true) ||
          target.turns.some(turn => !consistentTurn(turn, targetId) || !terminal.has(turn.status))) {
        reject('RECOVERY_NATIVE_MISMATCH', 'native intake identity, input or terminal differs');
      }
      if (intakes.length) checkReceiver?.(null, target.turns.at(-1));
    }
    const verdict = await call('verify', ['failed-transfer-reconcile', immutable({input, ledger: current,
      currentConnection: binding, originalConnection: state.connection, sourceRead, targetRead}), deadline]);
    verifyRecoveryInput(basis, verdict, reject);
    if (verdict.decision !== 'allow' || ['scopeRef', 'authorityRef', 'stateRef'].some(k => verdict[k] !== input[k]) ||
        ['pauseStateVerified', 'priorAttemptQuiesced', 'pendingEffectsReconciled', 'sourceRecoveryReady',
          'singleWriter', 'effectsVerified', 'reconciliationAuthorized'].some(k => verdict[k] !== true)) {
      reject('VERIFICATION_DENIED', 'failed-transfer authority, quiescence, effects or recovery denied');
    }
    for (const key of ['sourceRef', 'priorAttemptEvidenceRef', 'effectsEvidenceRef', 'sourceRecoveryEvidenceRef', 'targetEvidenceRef']) {
      text(verdict[key], `verdict.${key}`);
    }
    const sourceAfter = await readHistory(sourceId);
    const targetAfter = targetId === null ? null : await readTarget();
    const sameTarget = canonical(targetAfter) === canonical(targetRead) ||
      checkOpening && sameNewHeader(targetRead.thread, targetAfter.thread) &&
      canonical({...targetAfter, thread: targetRead.thread}) === canonical(targetRead);
    if (canonical(sourceAfter) !== canonical(sourceRead) || !sameTarget) {
      reject('RECOVERY_NATIVE_MISMATCH', 'native state changed during failed-transfer verification');
    }
    const reconciliation = immutable({kind: 'failed-transfer', originalPhase: state.phase,
      ...(owner ? {ownerDecision: owner.decision} : {}),
      originalFailure: state.failure, originalPendingEffect: state.pendingEffect, connection: binding,
      sourceReadDigest: digest(sourceRead), targetReadDigest: targetRead === null ? null : digest(targetRead),
      verificationSourceRef: verdict.sourceRef, evidenceRefs: {priorAttempt: verdict.priorAttemptEvidenceRef,
        effects: verdict.effectsEvidenceRef, sourceRecovery: verdict.sourceRecoveryEvidenceRef, target: verdict.targetEvidenceRef}});
    // The closure runs only after bounded()'s own deadline check. A late result
    // after invocation is unknown, even if SQLite already committed atomically.
    checkBinding(); before(deadline, 'failed settlement', transferId);
    const checkTarget = () => { checkReceiver?.(); checkOpening?.(); };
    const checkSettlement = () => { basis?.check(); checkTarget(); };
    const committed = immutable(await bounded(() => {
      checkBinding(); before(deadline, 'failed settlement invoke', transferId);
      checkSettlement();
      commitInvoked = true;
      return Reflect.apply(callbacks.settle, undefined, [transferId, revision, lease, reconciliation,
        ...(basis || checkReceiver || checkOpening ? [checkSettlement] : [])]);
    }, deadline, 'recorder.settleFailedTransfer'));
    const confirmOwner = basis?.afterCommit();
    checkBinding(); before(deadline, 'failed settlement acknowledgement', transferId);
    if (committed.revision !== revision + 1 || committed.scope?.scopeRef !== input.scopeRef ||
        committed.scope.writerThreadId !== sourceId || committed.scope.activeTransferId !== null ||
        typeof committed.scope.token !== 'string' || !committed.scope.token.trim() || committed.scope.token === lease.token) {
      reject('INVALID_RECORDER_LEASE', 'failed settlement acknowledgement differs');
    }
    const confirmed = await call('read', [transferId, input.scopeRef, deadline]);
    const scope = await call('scope', [input.scopeRef, deadline]);
    const expectedState = {...state, phase: 'failed-source-reconciled', expectedLease: lease,
      observedLease: lease, failedReconciliation: reconciliation};
    if (confirmed.revision !== committed.revision || canonical(scope) !== canonical(committed.scope) ||
        canonical(confirmed.lease) !== canonical({scopeRef: scope.scopeRef, transferId: null,
          writerThreadId: sourceId, token: scope.token}) || canonical(confirmed.state) !== canonical(expectedState)) {
      reject('RECORDER_READBACK_CHANGED', 'failed settlement post-state changed');
    }
    commitInvoked = false;
    confirmOwner?.(confirmed);
    checkReceiver?.(confirmed);
    try { checkOpening?.(); }
    catch { reject('TARGET_BASIS_CHANGED', 'receiver changed during failed settlement', {
      recorderRevision: confirmed.revision, recordedPhase: confirmed.state.phase}); }
    return immutable({status: 'failed-transfer-reconciled', transferId, scopeRef: input.scopeRef,
      revision: confirmed.revision, scope, restore: {source: {threadId: sourceId,
        connectionId: state.connection.connectionId, authorityRef: input.authorityRef, stateRef: input.stateRef},
        expectedScope: scope}, sourceReleaseAllowed: false, continuationAllowed: false,
      claimLimit: 'Failed transfer closed with source writer retained; source restoration remains a separate verified operation.'});
  } catch (cause) {
    if (commitInvoked) throw new CarrierHandoffError('RECORDER_COMMIT_UNKNOWN',
      'failed settlement requires a fresh read; do not replay', {stage: 'failed-transfer-reconcile',
        transferId, reconciliationRequired: true, details: {cause: errorData(cause)}});
    if (cause instanceof CarrierHandoffError) throw cause;
    throw new CarrierHandoffError('RECONCILIATION_HELD', 'failed transfer could not be reconciled', {
      stage: 'failed-transfer-reconcile', transferId, reconciliationRequired: true, details: {cause: errorData(cause)}});
  }
}

async function reconcileContinuation(rawInput, dependencies) {
  const clock = {wall: Date.now(), monotonic: performance.now()};
  let input, transport, recorder, verify, owner;
  try {
    input = immutable(rawInput);
    exactKeys(input, ['transferId', 'scopeRef', 'authorityRef', 'stateRef', 'deadlineMs', 'receipt'], [], 'recovery');
    for (const key of ['transferId', 'scopeRef', 'authorityRef', 'stateRef']) text(input[key], key);
    if (!Number.isSafeInteger(input.deadlineMs) || input.deadlineMs <= clock.wall ||
        input.deadlineMs - clock.wall > MAX_TIMER_MS) throw new TypeError('fresh bounded recovery deadline required');
    exactKeys(input.receipt, ['requestRef', 'request', 'response'], [], 'receipt');
    exactKeys(input.receipt.request, ['id', 'method', 'params'], ['jsonrpc'], 'receipt.request');
    exactKeys(input.receipt.response, ['id', 'result'], ['jsonrpc'], 'receipt.response');
    for (const frame of [input.receipt.request, input.receipt.response]) {
      if (Object.hasOwn(frame, 'jsonrpc') && frame.jsonrpc !== '2.0') throw new TypeError('invalid JSON-RPC version');
    }
    exactKeys(dependencies, ['transport', 'recorder', 'verify'], ['completedSource'], 'dependencies');
    owner = retainCompletedSource(dependencies.completedSource);
    ({transport, recorder, verify} = dependencies);
    if (!plainObject(transport) || !plainObject(recorder) || typeof transport.request !== 'function' ||
        typeof recorder.read !== 'function' || typeof recorder.compareAndSet !== 'function' ||
        typeof verify !== 'function') throw new TypeError('bound reader, CAS, transport and verifier required');
    validateReceiverBinding(transport);
    text(transport.connectionId, 'connectionId'); text(transport.hostVersion, 'hostVersion');
  } catch (error) {
    throw new CarrierHandoffError('INVALID_INPUT', error.message);
  }
  const {transferId} = input;
  const deadline = clock.monotonic + input.deadlineMs - clock.wall;
  const binding = immutable({connectionId: transport.connectionId, hostVersion: transport.hostVersion});
  const callbacks = {request: transport.request, ...receiverBinding(transport),
    read: recorder.read, cas: recorder.compareAndSet, verify};
  const readHistory = recoveryHistory(call, transport, deadline);
  let commitAttempted = false, checkReceiver;
  const reject = (code, message, details) => fail(code, message, {
    stage: 'continuation-reconcile', transferId, reconciliationRequired: true, details});
  const checkBinding = () => {
    if (transport.connectionId !== binding.connectionId || transport.hostVersion !== binding.hostVersion ||
        receiverBindingChanged(transport, callbacks) ||
        transport.request !== callbacks.request || recorder.read !== callbacks.read ||
        recorder.compareAndSet !== callbacks.cas || dependencies.verify !== callbacks.verify) {
      reject('RECOVERY_BINDING_CHANGED', 'recovery callbacks or connection changed');
    }
  };
  async function call(name, args) {
    checkBinding(); before(deadline, name, transferId);
    if (!commitAttempted) checkReceiver?.();
    const value = immutable(await bounded(() => Reflect.apply(callbacks[name], undefined, args), deadline, name));
    checkBinding(); before(deadline, name, transferId);
    if (!commitAttempted) checkReceiver?.();
    return value;
  }
  function snapshot(value) {
    exactKeys(value, ['revision', 'state', 'lease'], ['settled'], 'recorder snapshot');
    const {state, lease, revision} = value;
    if (!Number.isSafeInteger(revision) || revision < 0 || !plainObject(state) || !plainObject(lease) ||
        (Object.hasOwn(value, 'settled') && value.settled !== false)) {
      reject('INVALID_RECOVERY_STATE', 'invalid recorder revision, state or active lease');
    }
    const plan = validatePlan(state.plan, clock.wall, true);
    if (!plainObject(state.connection)) reject('INVALID_RECOVERY_STATE', 'original connection is unavailable');
    text(state.connection.connectionId, 'original connection'); text(state.connection.hostVersion, 'original host version');
    for (const key of ['transferId', 'scopeRef', 'authorityRef', 'stateRef']) {
      if (state[key] !== input[key] || plan[key] !== input[key]) reject('RECOVERY_BINDING_MISMATCH', 'record and current references differ');
    }
    if (state.planDigest !== digest(plan) || canonical(state.source) !== canonical(plan.source) || state.writer !== 'target' ||
        !plainObject(state.target) || state.target.threadId === plan.source.threadId ||
        state.writerThreadId !== state.target.threadId || lease.writerThreadId !== state.target.threadId ||
        lease.scopeRef !== input.scopeRef || lease.transferId !== transferId || state.sourceRecovery !== 'retained') {
      reject('INVALID_RECOVERY_STATE', 'target writer or original plan is not bound');
    }
    text(state.target.threadId, 'target thread'); text(lease.token, 'lease token');
    return plan;
  }
  const receiptDigest = digest(input.receipt);
  try {
    const current = await call('read', [transferId, input.scopeRef, deadline]);
    const plan = snapshot(current);
    const {state, lease, revision} = current;
    const basis = bindRecoveryOwner(owner, state, plan, reject);
    const validDigest = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value);
    if ((Object.hasOwn(state, 'sourceTipDigest') && !validDigest(state.sourceTipDigest)) ||
        (Object.hasOwn(state, 'sourceHistoryDigest') && (!validDigest(state.sourceHistoryDigest) ||
          !validDigest(state.sourceTipDigest)))) {
      reject('RECOVERY_EVIDENCE_CONFLICT', 'original source turn digest is malformed');
    }
    const targetId = state.target.threadId;
    const result = (status, observed) => immutable({status, transferId, scopeRef: input.scopeRef,
      recorderRevision: observed.revision, lease: observed.lease, writer: 'target',
      targetThreadId: targetId, continuationTurnId: observed.state.reconciliation.turn.turnId,
      sourceReleaseAllowed: false, continuationAllowed: false,
      currentNativeStateChecked: status === 'continuation-reconciled',
      claimLimit: 'Observed recorder transition only; no new execution, source release or task completion permission.'});
    const already = state.phase === 'continuation-reconciled';
    const pending = already ? state.reconciliation?.originalPendingEffect : state.pendingEffect;
    const reference = nativeRequestReference({rpcRequest: input.receipt.requestRef}, 'turn/start', state.connection || {});
    // Reconciliation compares the actual dispatched text with the recorded
    // acceptance. Older, unrevised transfers still bind the initial plan.
    const continuationInput = pending?.params?.input?.[0]?.text;
    if (!matchesReviewedInput(state, plan, continuationInput)) {
      reject('INVALID_RECOVERY_STATE', 'reviewed continuation does not match the final intake');
    }
    const expectedParams = {threadId: targetId, input: [{type: 'text', text: continuationInput}],
      ...(Object.hasOwn(plan.target, 'effort') ? {effort: plan.target.effort} : {}), sandboxPolicy: plan.continuation.sandboxPolicy};
    if ((!already && state.phase !== 'reconciliation-required') || state.continuationTurn !== null ||
        state.failure?.code !== 'NATIVE_EFFECT_UNKNOWN' || state.failure?.stage !== 'continuation:turn-start' ||
        state.failure.targetThreadId !== targetId || state.failure.targetTurnId !== null || state.failure.targetTurnTerminal !== false ||
        !plainObject(pending) || pending.method !== 'turn/start' || !reference ||
        canonical(reference) !== canonical(pending.requestRef) || canonical(pending.params) !== canonical(expectedParams) ||
        input.receipt.request.id !== reference.requestId || input.receipt.request.method !== reference.method ||
        canonical(input.receipt.request.params) !== canonical(expectedParams) || input.receipt.response.id !== reference.requestId ||
        (!already && Object.hasOwn(state, 'reconciliation'))) {
      reject('RECOVERY_NOT_APPLICABLE', 'only the bound unknown first continuation can be reconciled');
    }
    const response = input.receipt.response.result;
    const turnId = turnFrom(response, targetId, 'continuation-reconcile', transferId).id;
    if (!matchesTurnStart(response, targetId, turnId, 'completed'))
      reject('RECOVERY_EVIDENCE_CONFLICT', 'the original start contradicts completion of this continuation');
    text(turnId, 'continuation turn');
    if (!Array.isArray(state.intakeTurns) || state.intakeTurns.length === 0 ||
        state.intakeTurns.some(t => !plainObject(t) || t.threadId !== targetId || typeof t.turnId !== 'string')) {
      reject('INVALID_RECOVERY_STATE', 'intake turn identities unavailable');
    }
    const ids = [...state.intakeTurns.map(t => t.turnId), turnId];
    if (new Set(ids).size !== ids.length) reject('RECOVERY_EVIDENCE_CONFLICT', 'continuation reused an intake identity');
    if (already) {
      const saved = state.reconciliation;
      exactKeys(saved, ['kind', 'receiptDigest', 'requestRef', 'originalPendingEffect', 'originalFailure',
        'turn', 'targetReadDigest', 'verificationSourceRef', 'connection'], ['sourceTipDigest', 'sourceHistoryDigest'], 'stored reconciliation');
      exactKeys(saved.connection, ['connectionId', 'hostVersion'], [], 'stored recovery connection');
      exactKeys(saved.turn, ['threadId', 'turnId', 'status'], [], 'stored recovery turn');
      text(saved.connection.connectionId, 'stored recovery connection');
      text(saved.connection.hostVersion, 'stored recovery version');
      if (!validDigest(saved.targetReadDigest)) {
        reject('RECOVERY_EVIDENCE_CONFLICT', 'stored native read digest is unavailable or malformed');
      }
      if ((Object.hasOwn(saved, 'sourceHistoryDigest') && !validDigest(saved.sourceHistoryDigest)) ||
          saved.sourceHistoryDigest !== state.sourceHistoryDigest ||
          (Object.hasOwn(saved, 'sourceTipDigest') && !validDigest(saved.sourceTipDigest)) ||
          (Object.hasOwn(state, 'sourceTipDigest') && saved.sourceTipDigest !== state.sourceTipDigest)) {
        reject('RECOVERY_EVIDENCE_CONFLICT', 'stored source turn digest is malformed or differs from the original');
      }
      if (state.pendingEffect !== null || saved.kind !== 'first-continuation' || saved.receiptDigest !== receiptDigest ||
          canonical(saved.requestRef) !== canonical(reference) || canonical(saved.originalFailure) !== canonical(state.failure) ||
          saved.turn?.threadId !== targetId || saved.turn?.turnId !== turnId || saved.turn?.status !== 'completed') {
        reject('RECOVERY_EVIDENCE_CONFLICT', 'stored reconciliation does not match this receipt');
      }
      text(saved.verificationSourceRef, 'stored verification source');
      basis?.check();
      return result('already-reconciled', current);
    }
    checkReceiver = bindRecoveryReceiver(callbacks, binding, state, turnId, reject);
    const sourceRead = owner || state.sourceTipDigest ? await readHistory(plan.source.threadId) : null;
    const source = sourceRead && threadFrom(sourceRead, plan.source.threadId,
      'continuation-reconcile:source', transferId);
    if (source && !matchesSourceTerminal(owner, source, state)) {
      reject('RECOVERY_NATIVE_MISMATCH', 'original source turn is missing or superseded');
    }
    const targetRead = await readHistory(targetId);
    const thread = threadFrom(targetRead, targetId, 'continuation-reconcile', transferId);
    if (!['idle', 'notLoaded'].includes(thread.status?.type) ||
        !matchesCompletedHistory(state, plan, thread.turns, turnId, {reconciling: true})) {
      reject('RECOVERY_NATIVE_MISMATCH', 'native target lacks the exact completed intakes and continuation');
    }
    const observedTurn = thread.turns[thread.turns.length - 1];
    checkReceiver?.(null, observedTurn);
    const verdict = await call('verify', ['continuation-reconcile', immutable({input, ledger: current,
      currentConnection: binding, originalConnection: state.connection, targetRead, observedTurn,
      ...(owner ? {sourceRead} : {})}), deadline]);
    verifyRecoveryInput(basis, verdict, reject);
    if (verdict.decision !== 'allow' || ['scopeRef', 'authorityRef', 'stateRef'].some(k => verdict[k] !== input[k]) ||
        ['sourceRecoveryReady', 'singleWriter', 'effectsVerified', 'priorAttemptQuiesced',
          'receiptVerified', 'reconciliationAuthorized'].some(k => verdict[k] !== true)) {
      reject('VERIFICATION_DENIED', 'current recovery authority, effects or writer verification denied');
    }
    text(verdict.sourceRef, 'verification source');
    const next = immutable({...state, phase: 'continuation-reconciled', pendingEffect: null,
      receiverHistory: receiverHistoryOf(thread.turns),
      expectedLease: lease, observedLease: lease,
      reconciliation: {kind: 'first-continuation', receiptDigest, requestRef: reference,
        originalPendingEffect: pending, originalFailure: state.failure,
        ...(source ? {sourceTipDigest: sourceTipDigest(source.turns.at(-1))} : {}),
        ...(state.sourceHistoryDigest ? {sourceHistoryDigest: state.sourceHistoryDigest} : {}),
        turn: {threadId: targetId, turnId, status: 'completed'},
        targetReadDigest: digest(targetRead), verificationSourceRef: verdict.sourceRef, connection: binding}});
    checkBinding(); before(deadline, 'reconciliation commit', transferId);
    const committed = immutable(await bounded(() => {
      basis?.check();
      checkReceiver?.();
      checkBinding(); before(deadline, 'reconciliation commit', transferId);
      commitAttempted = true;
      return Reflect.apply(callbacks.cas, undefined, [transferId, revision, next, lease, deadline]);
    }, deadline, 'cas'));
    const confirmOwner = basis?.afterCommit();
    checkBinding(); before(deadline, 'reconciliation acknowledgement', transferId);
    if (!Number.isSafeInteger(committed.revision) || committed.revision <= revision || !plainObject(committed.lease) ||
        committed.lease.scopeRef !== input.scopeRef || committed.lease.transferId !== transferId ||
        committed.lease.writerThreadId !== targetId) reject('INVALID_RECORDER_LEASE', 'reconciliation changed scope/writer or returned an invalid revision');
    text(committed.lease.token, 'committed lease token');
    const confirmed = await call('read', [transferId, input.scopeRef, deadline]);
    snapshot(confirmed);
    if (confirmed.revision !== committed.revision || canonical(confirmed.lease) !== canonical(committed.lease) ||
        canonical(confirmed.state) !== canonical(next)) reject('RECORDER_READBACK_CHANGED', 'committed reconciliation was not read back exactly');
    commitAttempted = false;
    confirmOwner?.(confirmed);
    checkReceiver?.(confirmed);
    return result('continuation-reconciled', confirmed);
  } catch (cause) {
    if (commitAttempted) throw new CarrierHandoffError('RECORDER_COMMIT_UNKNOWN', 'reconciliation commit requires a fresh read; do not replay', {
      stage: 'continuation-reconcile', transferId, reconciliationRequired: true,
      details: {receiptDigest, cause: errorData(cause)},
    });
    if (cause instanceof CarrierHandoffError) throw cause;
    throw new CarrierHandoffError('RECONCILIATION_HELD', 'recovery conditions could not be verified', {
      stage: 'continuation-reconcile', transferId, reconciliationRequired: true, details: {cause: errorData(cause)},
    });
  }
}

// Finish only the release tail of an exactly reconciled first continuation, or
// recover the release tail of a fully verified handoff whose unsubscribe
// outcome stayed unknown. No turn is started or resumed, and no recovery path
// resends thread/unsubscribe: a same-connection recovery confirms the release
// only from the original attempt's preserved native result or from a fresh,
// independent verifier observation bound to that connection and thread, and
// returns held without side effects when neither exists. A different controller
// must instead prove that the prior source connection is closed and can no
// longer dispatch.
async function finalizeReconciledHandoff(rawInput, rawDependencies) {
  const clock = {wall: Date.now(), monotonic: performance.now()};
  let input, transport, recorder, verify, owner;
  try {
    input = immutable(rawInput);
    exactKeys(input, ['transferId', 'scopeRef', 'authorityRef', 'stateRef',
      'deadlineMs', 'expectedRevision', 'expectedLease', 'receiptDigest',
      'releaseKind'], [], 'finalization');
    for (const key of ['transferId', 'scopeRef', 'authorityRef', 'stateRef']) {
      text(input[key], `finalization.${key}`);
    }
    if (!Number.isSafeInteger(input.deadlineMs) || input.deadlineMs <= clock.wall ||
        input.deadlineMs - clock.wall > MAX_TIMER_MS) {
      throw new TypeError('fresh bounded finalization deadline required');
    }
    if (!Number.isSafeInteger(input.expectedRevision) || input.expectedRevision < 0) {
      throw new TypeError('finalization.expectedRevision must be nonnegative');
    }
    exactKeys(input.expectedLease,
      ['scopeRef', 'transferId', 'token', 'writerThreadId'], [],
      'finalization.expectedLease');
    if (input.expectedLease.scopeRef !== input.scopeRef ||
        input.expectedLease.transferId !== input.transferId) {
      throw new TypeError('finalization expected lease differs');
    }
    text(input.expectedLease.token, 'finalization.expectedLease.token');
    text(input.expectedLease.writerThreadId,
      'finalization.expectedLease.writerThreadId');
    // A release-failure recovery has no native receipt digest to echo: null is
    // the honest basis, and a fabricated hash is refused. Every caller on the
    // reconciled first-continuation path still requires the 64-hex digest.
    if (input.receiptDigest !== null &&
        (typeof input.receiptDigest !== 'string' ||
          !/^[a-f0-9]{64}$/.test(input.receiptDigest))) {
      throw new TypeError('finalization.receiptDigest is invalid');
    }
    if (!['native-unsubscribe', 'prior-controller-closed'].includes(input.releaseKind)) {
      throw new TypeError('finalization.releaseKind is unsupported');
    }
    exactKeys(rawDependencies, ['transport', 'recorder', 'verify'], ['completedSource'], 'dependencies');
    owner = retainCompletedSource(rawDependencies.completedSource);
    ({transport, recorder, verify} = rawDependencies);
    if (!plainObject(transport) || typeof transport.request !== 'function' ||
        !plainObject(recorder) || typeof recorder.read !== 'function' ||
        typeof recorder.compareAndSet !== 'function' || typeof verify !== 'function') {
      throw new TypeError('bound transport, recorder and verifier are required');
    }
    validateReceiverBinding(transport);
    text(transport.connectionId, 'transport.connectionId');
    text(transport.hostVersion, 'transport.hostVersion');
  } catch (error) {
    throw new CarrierHandoffError('INVALID_INPUT', error.message, {
      transferId: rawInput && typeof rawInput.transferId === 'string' ? rawInput.transferId : null,
    });
  }
  const deadline = clock.monotonic + input.deadlineMs - clock.wall;
  const binding = immutable({connectionId: transport.connectionId,
    hostVersion: transport.hostVersion});
  const callbacks = {request: transport.request, ...receiverBinding(transport), read: recorder.read,
    cas: recorder.compareAndSet, verify};
  const readHistory = recoveryHistory(call, transport, deadline);
  let commitInFlight = false, checkActivity;
  const reject = (code, message, details = {}) => fail(code, message, {
    stage: 'reconciled-finalization', transferId: input.transferId,
    reconciliationRequired: true, details,
  });
  const checkBinding = () => {
    if (transport.connectionId !== binding.connectionId ||
        transport.hostVersion !== binding.hostVersion ||
        receiverBindingChanged(transport, callbacks) ||
        transport.request !== callbacks.request || recorder.read !== callbacks.read ||
        recorder.compareAndSet !== callbacks.cas || rawDependencies.verify !== callbacks.verify) {
      reject('FINALIZATION_BINDING_CHANGED', 'finalization callbacks or connection changed');
    }
  };
  async function call(name, args) {
    checkBinding(); before(deadline, name, input.transferId);
    if (!commitInFlight) checkActivity?.();
    const value = immutable(await bounded(
      () => Reflect.apply(callbacks[name], undefined, args), deadline, name));
    checkBinding(); before(deadline, name, input.transferId);
    if (!commitInFlight) checkActivity?.();
    return value;
  }
  function snapshot(value) {
    exactKeys(value, ['revision', 'state', 'lease'], ['settled'], 'finalization snapshot');
    if (!Number.isSafeInteger(value.revision) || value.revision < 0 ||
        !plainObject(value.state) || !plainObject(value.lease) ||
        (Object.hasOwn(value, 'settled') && value.settled !== false)) {
      reject('INVALID_FINALIZATION_STATE', 'invalid recorder revision, state or active lease');
    }
    const plan = validatePlan(value.state.plan, clock.wall, true);
    if (value.state.transferId !== input.transferId ||
        value.state.scopeRef !== input.scopeRef ||
        value.state.authorityRef !== input.authorityRef ||
        value.state.stateRef !== input.stateRef ||
        plan.transferId !== input.transferId || plan.scopeRef !== input.scopeRef ||
        plan.authorityRef !== input.authorityRef || plan.stateRef !== input.stateRef ||
        value.state.planDigest !== digest(plan) || value.state.writer !== 'target' ||
        value.state.writerThreadId !== value.state.target?.threadId ||
        value.lease.scopeRef !== input.scopeRef ||
        value.lease.transferId !== input.transferId ||
        value.lease.writerThreadId !== value.state.target?.threadId ||
        value.state.sourceRecovery !== 'retained') {
      reject('INVALID_FINALIZATION_STATE', 'reconciled target writer or plan differs');
    }
    text(value.lease.token, 'finalization lease token');
    return plan;
  }
  async function commit(current, next, label, {basis, receipt = false}) {
    checkBinding(); before(deadline, label, input.transferId);
    const nextSnapshot = immutable({...next, expectedLease: current.lease,
      observedLease: current.lease});
    let invoked = false;
    let committed;
    try {
      committed = immutable(await bounded(() => {
        basis?.check();
        // Preserve actual unsubscribe receipts even when the receiver
        // changed during dispatch. Fence permission and release writes.
        if (!receipt) checkActivity?.();
        checkBinding(); before(deadline, label, input.transferId);
        invoked = true;
        commitInFlight = true;
        return Reflect.apply(callbacks.cas, undefined, [input.transferId,
          current.revision, nextSnapshot, current.lease, deadline]);
      }, deadline, label));
      checkBinding(); before(deadline, label, input.transferId);
    } catch (error) {
      if (!invoked) commitInFlight = false;
      throw error;
    }
    const confirmOwner = basis?.afterCommit();
    if (!Number.isSafeInteger(committed?.revision) ||
        committed.revision <= current.revision || !plainObject(committed.lease) ||
        committed.lease.scopeRef !== input.scopeRef ||
        committed.lease.transferId !== input.transferId ||
        committed.lease.writerThreadId !== current.state.target.threadId ||
        typeof committed.lease.token !== 'string' || !committed.lease.token.trim()) {
      throw new TypeError(`${label} returned an invalid recorder lease`);
    }
    const confirmed = await call('read', [input.transferId, input.scopeRef, deadline]);
    snapshot(confirmed);
    if (confirmed.revision !== committed.revision ||
        canonical(confirmed.lease) !== canonical(committed.lease) ||
        canonical(confirmed.state) !== canonical(nextSnapshot)) {
      throw new TypeError(`${label} readback differs`);
    }
    commitInFlight = false;
    confirmOwner?.(confirmed);
    checkActivity?.(confirmed);
    return confirmed;
  }
  try {
    let current = await call('read', [input.transferId, input.scopeRef, deadline]);
    const plan = snapshot(current);
    if (current.revision !== input.expectedRevision ||
        canonical(current.lease) !== canonical(input.expectedLease)) {
      reject('FINALIZATION_BASIS_CHANGED', 'expected revision or lease changed');
    }
    const {state} = current;
    const basis = bindRecoveryOwner(owner, state, plan, reject);
    const sourceId = state.source?.threadId, targetId = state.target?.threadId;
    text(sourceId, 'finalization source thread');
    text(targetId, 'finalization target thread');
    const originalConnection = state.connection;
    if (!plainObject(originalConnection)) {
      reject('INVALID_FINALIZATION_STATE', 'original source connection is unavailable');
    }
    const sameConnection = binding.connectionId === originalConnection.connectionId;
    if ((input.releaseKind === 'native-unsubscribe') !== sameConnection) {
      reject('FINALIZATION_RELEASE_KIND_MISMATCH',
        'release kind does not match the current/source connection relationship');
    }
    const validateNormalRelease = () => {
      const attempt = state.normalReleaseAttempt;
      const originalError = state.failure?.originalError;
      if (input.receiptDigest !== null ||
          state.releaseIntent?.kind !== 'native-unsubscribe' ||
          Object.hasOwn(state.releaseIntent, 'receiptDigest') ||
          !plainObject(originalError) ||
          typeof originalError.code !== 'string' || !originalError.code.trim() ||
          originalError.code !== state.failure.code ||
          originalError.stage !== 'release:source-unsubscribe' ||
          typeof originalError.message !== 'string' || !originalError.message.trim() ||
          !Object.hasOwn(originalError, 'details') ||
          originalError.details !== null && !plainObject(originalError.details) ||
          !plainObject(attempt) || attempt.kind !== 'verified-continuation-release' ||
          attempt.transferId !== input.transferId || attempt.scopeRef !== input.scopeRef ||
          attempt.sourceThreadId !== sourceId || attempt.targetThreadId !== targetId ||
          canonical(attempt.connection) !== canonical(originalConnection) ||
          canonical(attempt.continuationTurn) !== canonical(state.continuationTurn) ||
          attempt.continuedSourceRef !== state.verification.continued ||
          attempt.releaseSourceRef !== state.verification.normalReleaseAuthorized ||
          canonical(attempt.request) !== canonical({method: 'thread/unsubscribe',
            params: {threadId: sourceId}}) ||
          !plainObject(state.releaseObservation) || !plainObject(state.failure?.originalError) ||
          state.failure.stage !== 'release:source-unsubscribe') {
        reject('FINALIZATION_EVIDENCE_CONFLICT', 'original release attempt materials are incomplete');
      }
      try {
        requireCompleted(attempt.continuationTerminal, targetId,
          state.continuationTurn.turnId, 'finalization:original-continuation', input.transferId);
      } catch (_) {
        reject('FINALIZATION_EVIDENCE_CONFLICT', 'original continuation terminal differs');
      }
      const requestRef = state.releaseObservation.requestRef;
      const originalRefs = [state.pendingEffect?.requestRef,
        state.failure.originalError.details?.requestRef].filter(value => value != null);
      if (originalRefs.some(value => canonical(value) !== canonical(requestRef))) {
        reject('FINALIZATION_EVIDENCE_CONFLICT', 'original release request identity changed');
      }
      if (requestRef !== null && !nativeRequestReference({rpcRequest: requestRef},
          'thread/unsubscribe', originalConnection)) {
        reject('FINALIZATION_EVIDENCE_CONFLICT', 'original release request reference differs');
      }
    };
    const result = (status, observed) => immutable({status,
      transferId: input.transferId, scopeRef: input.scopeRef,
      recorderRevision: observed.revision, lease: observed.lease,
      writer: 'target', sourceThreadId: sourceId, targetThreadId: targetId,
      sourceSubscriptionReleased: true,
      subscriptionRelease: observed.state.subscriptionRelease,
      settle: {transferId: input.transferId, revision: observed.revision,
        lease: observed.lease},
      claimLimit: 'Reconciled continuation release only; no new turn, source resume, task completion or general crash-recovery claim.',
    });
    if (state.phase === 'source-subscription-released') {
      if (Object.hasOwn(state, 'reconciliation')) {
        if (state.reconciliation?.kind !== 'first-continuation' ||
            state.reconciliation?.receiptDigest !== input.receiptDigest ||
            state.reconciliation?.turn?.threadId !== targetId ||
            state.reconciliation?.turn?.status !== 'completed' ||
            state.continuationTurn?.threadId !== targetId ||
            state.reconciliation.turn.turnId !== state.continuationTurn?.turnId) {
          reject('FINALIZATION_EVIDENCE_CONFLICT', 'completed reconciliation basis differs');
        }
      } else validateNormalRelease();
      if (state.pendingEffect !== null ||
          (state.reconciliation?.receiptDigest ?? state.releaseIntent?.receiptDigest ?? null) !==
            (input.receiptDigest ?? null) ||
          state.subscriptionRelease?.kind !== input.releaseKind ||
          state.subscriptionRelease?.threadId !== sourceId ||
          state.subscriptionRelease?.observed !== true ||
          state.subscriptionRelease?.sourceConnectionId !== originalConnection.connectionId ||
          state.subscriptionRelease?.currentConnectionId !== binding.connectionId ||
          typeof state.verification?.release !== 'string' ||
          !state.verification.release.trim()) {
        reject('FINALIZATION_EVIDENCE_CONFLICT',
          'stored released state differs from this finalization basis');
      }
      basis?.check();
      return result('already-finalized', current);
    }
    const initial = state.phase === 'continuation-reconciled';
    const recovering = ['release-authorized', 'release-observed',
      'release-held'].includes(state.phase);
    // A release-failure recovery ledger never carries a reconciliation record:
    // its continuation facts were proven by the original handoff's own verify
    // chain (continuationTurn + verification.continued/release), not by a
    // later reconciliation. The two sources stay structurally distinct.
    const releaseRecovery = recovering && !Object.hasOwn(state, 'reconciliation');
    if ((!initial && !recovering) ||
        initial && (state.pendingEffect !== null || state.continuationTurn !== null) ||
        !releaseRecovery && (
          state.reconciliation?.kind !== 'first-continuation' ||
          state.reconciliation?.receiptDigest !== input.receiptDigest ||
          state.reconciliation?.turn?.threadId !== targetId ||
          state.reconciliation?.turn?.status !== 'completed') ||
        releaseRecovery && (!plainObject(state.releaseIntent) ||
          state.releaseIntent?.kind !== 'native-unsubscribe' ||
          state.releaseIntent?.receiptDigest !== undefined ||
          state.releaseIntent?.threadId !== sourceId ||
          state.continuationTurn?.threadId !== targetId ||
          typeof state.verification?.continued !== 'string' ||
          !state.verification.continued.trim() ||
          typeof state.verification?.release !== 'string' ||
          !state.verification.release.trim())) {
      reject('FINALIZATION_NOT_APPLICABLE',
        'only an exact reconciled first continuation or a preserved verified-release failure can be finalized');
    }
    if (releaseRecovery) validateNormalRelease();
    const nativeIntentClosedByNewController = recovering &&
      state.releaseIntent?.kind === 'native-unsubscribe' &&
      input.releaseKind === 'prior-controller-closed' && !sameConnection;
    const priorIntentMovedToNewController = recovering &&
      state.releaseIntent?.kind === 'prior-controller-closed' &&
      input.releaseKind === 'prior-controller-closed' &&
      state.releaseIntent?.currentConnectionId !== binding.connectionId;
    const releaseIntentMatches = !recovering ||
      (state.releaseIntent?.kind === input.releaseKind &&
        (input.releaseKind === 'prior-controller-closed' ||
          state.releaseIntent?.currentConnectionId === binding.connectionId)) ||
      (nativeIntentClosedByNewController &&
        state.releaseIntent?.currentConnectionId === originalConnection.connectionId);
    if (recovering && (!releaseIntentMatches ||
        state.releaseIntent?.threadId !== sourceId ||
        state.releaseIntent?.sourceConnectionId !== originalConnection.connectionId ||
        (state.releaseIntent?.receiptDigest ?? null) !== (input.receiptDigest ?? null) ||
        (state.releaseIntent?.kind === 'native-unsubscribe' &&
          (state.pendingEffect?.method !== 'thread/unsubscribe' ||
            state.pendingEffect?.params?.threadId !== sourceId)))) {
      reject('FINALIZATION_EVIDENCE_CONFLICT',
        'stored release intent differs from this finalization basis');
    }
    checkActivity = bindRecoveryReceiver(callbacks, binding, state,
      (state.reconciliation?.turn ?? state.continuationTurn).turnId, reject);
    const sourceRead = owner || state.sourceTipDigest ? await readHistory(sourceId)
      : await call('request', ['thread/read', {threadId: sourceId}, deadline]);
    const targetRead = await readHistory(targetId);
    const sourceThread = threadFrom(sourceRead, sourceId,
      'reconciled-finalization:source-read', input.transferId);
    if (!matchesSourceTerminal(owner, sourceThread, state)) {
      reject('FINALIZATION_NATIVE_MISMATCH', 'original source turn is missing or superseded');
    }
    if (typeof sourceThread.ephemeral === 'boolean' && typeof state.sourceEphemeral === 'boolean' &&
        sourceThread.ephemeral !== state.sourceEphemeral) {
      reject('SOURCE_PERSISTENCE_CHANGED', 'current source persistence conflicts with the retained observation');
    }
    const sourceStatus = plainObject(sourceThread.status) ? sourceThread.status.type : null;
    if (!['idle', 'notLoaded'].includes(sourceStatus)) {
      reject('FINALIZATION_THREAD_ACTIVE', 'source is not quiescent');
    }
    function checkReceiver(read) {
      const target = threadFrom(read, targetId,
        'reconciled-finalization:target-read', input.transferId);
      if (!plainObject(target.status) || !['idle', 'notLoaded'].includes(target.status.type)) {
        reject('FINALIZATION_THREAD_ACTIVE', 'target is not quiescent');
      }
      if (target.ephemeral !== targetRead.thread.ephemeral ||
          !matchesCompletedHistory(state, plan, target.turns,
            (state.reconciliation?.turn ?? state.continuationTurn)?.turnId)) {
        reject('FINALIZATION_NATIVE_MISMATCH',
          'target history changed after continuation reconciliation');
      }
      checkActivity?.(null, target.turns.at(-1));
    }
    checkReceiver(targetRead);
    const facts = immutable({input, ledger: current, plan,
      currentConnection: binding, originalConnection,
      reconciliationConnection: state.reconciliation?.connection ?? null,
      releaseKind: input.releaseKind, sourceRead, targetRead,
      continuationTurn: state.reconciliation?.turn ?? state.continuationTurn ?? null});
    const verdict = await call('verify',
      ['reconciled-release', facts, deadline]);
    verifyRecoveryInput(basis, verdict, reject);
    const common = verdict?.decision === 'allow' &&
      verdict.scopeRef === input.scopeRef &&
      verdict.authorityRef === input.authorityRef &&
      verdict.stateRef === input.stateRef &&
      typeof verdict.sourceRef === 'string' && verdict.sourceRef.trim() &&
      verdict.pauseStateVerified === true &&
      verdict.sourceRecoveryReady === true && verdict.singleWriter === true &&
      verdict.effectsVerified === true && verdict.receiptVerified === true &&
      verdict.reconciliationAuthorized === true &&
      verdict.releaseAuthorized === true;
    const branch = input.releaseKind === 'native-unsubscribe' ?
      verdict.priorAttemptQuiesced === true :
      verdict.priorControllerClosed === true &&
        verdict.priorControllerQuiesced === true &&
        verdict.sourceConnectionReleased === true &&
        verdict.subscriptionReleaseVerified === true &&
        typeof verdict.subscriptionReleaseEvidenceRef === 'string' &&
        verdict.subscriptionReleaseEvidenceRef.trim();
    // Without a reconciliation record the controller that ran and verified the
    // continuation is the original source connection itself; the same-connection
    // branch then matches directly, and the cross-controller branch is covered
    // by the prior-controller-closed evidence above.
    const reconciliationConnectionId = state.reconciliation?.connection?.connectionId ??
      originalConnection.connectionId;
    const reconciliationBranch = reconciliationConnectionId === binding.connectionId ||
      reconciliationConnectionId === originalConnection.connectionId ||
      verdict.reconciliationControllerClosed === true &&
        verdict.reconciliationControllerQuiesced === true &&
        typeof verdict.reconciliationControllerEvidenceRef === 'string' &&
        verdict.reconciliationControllerEvidenceRef.trim();
    const priorIntentControllerId = state.releaseIntent?.currentConnectionId;
    const releaseIntentControllerBranch = !priorIntentMovedToNewController ||
      priorIntentControllerId === originalConnection.connectionId ||
      priorIntentControllerId === reconciliationConnectionId ||
      verdict.releaseIntentControllerClosed === true &&
        verdict.releaseIntentControllerQuiesced === true &&
        typeof verdict.releaseIntentControllerEvidenceRef === 'string' &&
        verdict.releaseIntentControllerEvidenceRef.trim();
    if (!common || !branch || !reconciliationBranch ||
        !releaseIntentControllerBranch) {
      reject('VERIFICATION_DENIED',
        'current authority, effects or subscription release verification denied');
    }
    const intent = nativeIntentClosedByNewController || priorIntentMovedToNewController ? immutable({
      kind: 'prior-controller-closed', threadId: sourceId,
      sourceConnectionId: originalConnection.connectionId,
      currentConnectionId: binding.connectionId,
      receiptDigest: input.receiptDigest,
      evidenceRef: verdict.subscriptionReleaseEvidenceRef,
      originalIntentKind: state.releaseIntent.kind}) : recovering ? state.releaseIntent : immutable({
      kind: input.releaseKind, threadId: sourceId,
      sourceConnectionId: originalConnection.connectionId,
      currentConnectionId: binding.connectionId,
      receiptDigest: input.receiptDigest,
      evidenceRef: input.releaseKind === 'prior-controller-closed' ?
        verdict.subscriptionReleaseEvidenceRef : null});
    const plannedEffect = input.releaseKind === 'native-unsubscribe' ?
      {method: 'thread/unsubscribe', params: {threadId: sourceId}} : null;
    if (initial) {
      current = await commit(current, {...state,
        phase: 'release-authorized',
        continuationTurn: {threadId: targetId,
          turnId: state.reconciliation.turn.turnId},
        pendingEffect: plannedEffect,
        releaseIntent: intent,
        verification: {...state.verification,
          reconciledRelease: verdict.sourceRef}}, 'release authorization', {basis});
    }
    let nativeStatus = null;
    let releaseEvidenceRef = intent.evidenceRef;
    let releaseSourceRef = verdict.sourceRef;
    if (input.releaseKind === 'native-unsubscribe') {
      let response = current.state.releaseObservation?.response || null;
      nativeStatus = current.state.releaseObservation?.nativeStatus || null;
      if (initial) {
        // The authorization commit includes an asynchronous readback. Only
        // this first attempt may send, and only on the reviewed history.
        checkReceiver(await readHistory(targetId));
        if (owner || state.sourceTipDigest) {
          const source = threadFrom(await readHistory(sourceId), sourceId,
            'reconciled-finalization:source-check', input.transferId);
          if (!matchesSourceTerminal(owner, source, state) ||
              source.ephemeral !== sourceThread.ephemeral ||
              canonical(source.turns) !== canonical(sourceThread.turns)) {
            reject('FINALIZATION_NATIVE_MISMATCH', 'source changed during release authorization');
          }
        }
        let dispatched = false;
        try {
          response = immutable(await bounded(() => {
            basis?.check();
            checkActivity?.();
            checkBinding(); before(deadline, 'unsubscribe', input.transferId);
            dispatched = true;
            return Reflect.apply(callbacks.request, undefined, ['thread/unsubscribe',
              {threadId: sourceId}, deadline]);
          }, deadline, 'request'));
          checkBinding(); before(deadline, 'unsubscribe acknowledgement', input.transferId);
      } catch (cause) {
          if (!dispatched) throw cause;
        const details = {cause: errorData(cause)};
        const reference = nativeRequestReference(cause,
          'thread/unsubscribe', binding);
        if (reference) {
          details.requestRef = reference;
          const failure = {code: 'NATIVE_EFFECT_UNKNOWN',
            stage: 'reconciled-finalization:unsubscribe', nativeStatus: null,
            cause: errorData(cause), requestRef: reference};
          current = await commit(current, {...current.state,
            phase: 'release-authorized', pendingEffect: {
              ...current.state.pendingEffect, requestRef: reference}, failure},
          'unsubscribe failure evidence', {receipt: true});
        }
          throw new CarrierHandoffError('NATIVE_EFFECT_UNKNOWN',
            'source unsubscribe outcome is unknown; do not replay', {
              stage: 'reconciled-finalization:unsubscribe',
              transferId: input.transferId, reconciliationRequired: true,
              state: {pendingEffect: current.state.pendingEffect,
                recorderRevision: current.revision, lease: current.lease},
              details,
            });
        }
        nativeStatus = response?.status;
        const recognized = ['unsubscribed', 'notSubscribed', 'notLoaded']
          .includes(nativeStatus);
        current = await commit(current, {...current.state,
          phase: recognized ? 'release-observed' : 'release-held',
          pendingEffect: current.state.pendingEffect,
          releaseObservation: {response: response || null,
            nativeStatus: nativeStatus || null},
          ...(!recognized ? {failure: {code: 'SOURCE_RELEASE_UNVERIFIED',
            stage: 'reconciled-finalization:unsubscribe',
            nativeStatus: nativeStatus || null}} : {})},
        recognized ? 'release observation' : 'release hold', {receipt: true});
        if (!recognized) {
          reject('SOURCE_RELEASE_UNVERIFIED',
            'native unsubscribe returned no recognized current-connection status',
            {nativeStatus: nativeStatus || null,
              recorderRevision: current.revision});
        }
      }
      let observedVerdict;
      const originalResponseMatches = plainObject(response) &&
        response.status === nativeStatus;
      if (['unsubscribed', 'notSubscribed', 'notLoaded'].includes(nativeStatus) &&
          originalResponseMatches) {
        observedVerdict = await call('verify',
          ['reconciled-release-observed', immutable({...facts,
            ledger: current, nativeResponse: response, nativeStatus}), deadline]);
      } else {
        observedVerdict = await call('verify',
          ['reconciled-release-recover', immutable({...facts,
            ledger: current, releaseObservation: current.state.releaseObservation || null}),
          deadline]);
        nativeStatus = observedVerdict?.nativeStatus || null;
      }
      verifyRecoveryInput(basis, observedVerdict, reject);
      if (observedVerdict?.decision !== 'allow' ||
          observedVerdict.scopeRef !== input.scopeRef ||
          observedVerdict.authorityRef !== input.authorityRef ||
          observedVerdict.stateRef !== input.stateRef ||
          typeof observedVerdict.sourceRef !== 'string' ||
          !observedVerdict.sourceRef.trim() ||
          typeof observedVerdict.subscriptionReleaseEvidenceRef !== 'string' ||
          !observedVerdict.subscriptionReleaseEvidenceRef.trim() ||
          !['unsubscribed', 'notSubscribed', 'notLoaded'].includes(nativeStatus) ||
          observedVerdict.subscriptionReleaseVerified !== true ||
          observedVerdict.sameConnectionSubscriptionReleased !== true ||
          observedVerdict.singleWriter !== true) {
        // A release-failure recovery without a supported observation is held,
        // not failed: the ledger keeps the retained materials untouched and the
        // caller may retry with better evidence. No request was sent.
        if (releaseRecovery) {
          return immutable({status: 'held',
            transferId: input.transferId, scopeRef: input.scopeRef,
            recorderRevision: current.revision, lease: current.lease,
            writer: 'target', sourceThreadId: sourceId, targetThreadId: targetId,
            reason: 'SOURCE_RELEASE_OBSERVATION_UNSUPPORTED',
            pendingEffect: state.pendingEffect,
            releaseIntent: state.releaseIntent,
            releaseObservation: current.state.releaseObservation || null,
            settle: {transferId: input.transferId, revision: current.revision,
              lease: current.lease},
            claimLimit: 'Release-failure recovery held without a supported release observation; retained materials are not a release claim.'});
        }
        reject('SOURCE_RELEASE_RECONCILIATION_REQUIRED',
          'native unsubscribe is pending independent release reconciliation',
          {nativeStatus: nativeStatus || null,
            recorderRevision: current.revision});
      }
      releaseEvidenceRef = observedVerdict.subscriptionReleaseEvidenceRef;
      releaseSourceRef = observedVerdict.sourceRef;
    }
    // The release verifier can yield after the first native receipt. A
    // changed receiver leaves that receipt available without another send.
    if (state.receiverHistory) checkReceiver(await readHistory(targetId));
    const observedSourceEphemeral = typeof sourceThread.ephemeral === 'boolean' ?
      sourceThread.ephemeral : null;
    const subscriptionRelease = immutable({...intent, observed: true,
      nativeStatus, evidenceRef: releaseEvidenceRef,
      ...(nativeIntentClosedByNewController || priorIntentMovedToNewController ?
        {originalReleaseIntent: state.releaseIntent} : {})});
    const released = immutable({...current.state,
      phase: 'source-subscription-released', pendingEffect: null,
      sourceRecovery: 'retained', sourceEphemeral: observedSourceEphemeral,
      priorSourcePersistence: {
        sourceEphemeral: typeof state.sourceEphemeral === 'boolean' ? state.sourceEphemeral : null,
        nativeHistoryRetained: typeof state.nativeHistoryRetained === 'boolean' ? state.nativeHistoryRetained : null},
      nativeHistoryRetained: typeof observedSourceEphemeral === 'boolean' ?
        !observedSourceEphemeral : null,
      subscriptionRelease,
      sourceRead: summarizeThread(sourceRead),
      verification: {...current.state.verification,
        release: releaseSourceRef}});
    current = await commit(current, released, 'source subscription release', {basis});
    basis?.check();
    checkActivity?.(current);
    return result('finalized', current);
  } catch (cause) {
    if (commitInFlight) {
      throw new CarrierHandoffError('RECORDER_COMMIT_UNKNOWN',
        'finalization commit requires a fresh read; do not replay', {
          stage: 'reconciled-finalization', transferId: input.transferId,
          reconciliationRequired: true, details: {cause: errorData(cause)},
        });
    }
    if (cause instanceof CarrierHandoffError) throw cause;
    throw new CarrierHandoffError('FINALIZATION_HELD',
      'reconciled finalization conditions could not be verified', {
        stage: 'reconciled-finalization', transferId: input.transferId,
        reconciliationRequired: true, details: {cause: errorData(cause)},
      });
  }
}

function errorData(error) {
  if (!error || typeof error !== 'object') return {name: typeof error, message: String(error)};
  const data = {
    name: typeof error.name === 'string' ? error.name : 'Error',
    message: typeof error.message === 'string' ? error.message : String(error),
  };
  if (typeof error.code === 'string' || typeof error.code === 'number') data.code = error.code;
  return data;
}

module.exports = {HANDOFF_PROPOSAL_TOOL, sourceBasisChanged, nativeInput, receiverItemDigest, receiverHistoryDigest, matchesReceiverItems, consistentTurn, matchesTurnStart, matchesCompletedHistory, matchesPendingInput, validateProposalRequest, prepareHandoff, runHandoffProposal, handoff,
  reconcileFailedTransfer, reconcileContinuation, finalizeReconciledHandoff, readRecoveryThread, BeforeFirstMessage, CarrierHandoffError};
