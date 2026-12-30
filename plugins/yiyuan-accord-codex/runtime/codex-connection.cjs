'use strict';
const {performance} = require('node:perf_hooks');
const {createHash} = require('node:crypto');
const {EventEmitter} = require('node:events');
const {observeContext} = require('./task-checkpoint.cjs');
const {BeforeFirstMessage, sourceBasisChanged, receiverItemDigest, matchesReceiverItems, consistentTurn, matchesTurnStart, nativeInput} = require('./carrier-handoff.cjs');
const DEFAULT_MESSAGE_BYTES = 1024 * 1024, DEFAULT_JOURNAL_BYTES = 4 * 1024 * 1024, MAX_PENDING = 64;
const text = (v) => typeof v === 'string' && v.trim().length > 0;
const positive = (v, fallback) => {
  if (v === undefined) return fallback;
  if (!Number.isSafeInteger(v) || v <= 0) throw new TypeError('positive bounded transport limits are required');
  return v;
};
const copy = (v) => JSON.parse(JSON.stringify(v));
function frozen(v) { if (v && typeof v === 'object' && !Object.isFrozen(v)) { for (const x of Object.values(v)) frozen(x); Object.freeze(v); } return v; }
function canonical(v) { if (Array.isArray(v)) return `[${v.map(canonical).join(',')}]`; if (v && typeof v === 'object') return `{${Object.keys(v).sort().map(k => `${JSON.stringify(k)}:${canonical(v[k])}`).join(',')}}`; return JSON.stringify(v); }

const CONTEXT_OBSERVATION_TOOL = frozen({
  type: 'function',
  name: 'accord_inspect_context',
  description: 'Read native context signals for this calling thread and turn before a substantial work span or continuity decision. Unknown signals are not capacity or transfer permission; avoid unchanged polling.',
  inputSchema: {type: 'object', properties: {
    maxAgeMs: {type: 'integer', minimum: 1, maximum: Number.MAX_SAFE_INTEGER,
      description: 'Maximum observation age appropriate to this work; default 30000 ms. A larger age does not make evidence newer.'},
  }, additionalProperties: false},
});

// The streams are supplied by an already-authorized owner. This object never
// spawns, initializes, discovers, authenticates, closes, or persists a host.
function createOwnedAppServerConnection(options) {
  return ownedConnection(options);
}
function ownedConnection(options, liveGuard) {
  if (!options || typeof options !== 'object' || !options.stdin || !options.stdout || typeof options.stdin.write !== 'function' || typeof options.stdout.on !== 'function' || !text(options.connectionId) || !text(options.hostVersion)) throw new TypeError('owned stdin/stdout streams and fixed connection binding are required');
  const {stdin, stdout} = options;
  const connectionId = options.connectionId, hostVersion = options.hostVersion;
  const maxMessageBytes = positive(options.maxMessageBytes, DEFAULT_MESSAGE_BYTES), maxJournalBytes = positive(options.maxJournalBytes, DEFAULT_JOURNAL_BYTES);
  const maxEntries = Math.min(MAX_PENDING, Math.max(1, Math.floor(maxJournalBytes / 32)));
  let closed = false, broken = null, input = Buffer.alloc(0), sequence = 0, nextId = 0, journalBytes = 0;
  const journal = [], pending = new Map(), inbound = [], waiters = [], listeners = new Set(), threadModels = new Map(), answeredAnchors = new WeakSet(), timers = new Set(), aborters = new Set();
  const stopTimer = (timer) => { clearTimeout(timer); timers.delete(timer); };
  const guards = new Set(), startedTurns = new WeakMap();
  // Rebinding is reported on an RPC reply, not necessarily a settings
  // notification. Preserve that transition for the lifetime of its record.
  const reboundThreads = new WeakMap();
  function fail(reason) {
    if (broken) return;
    broken = reason instanceof Error ? reason : new Error(reason);
    for (const abort of [...aborters]) abort(broken);
    input = Buffer.alloc(0);
    listeners.clear();
    guards.clear();
    detach();
  }
  function assertLive() { if (closed) throw new Error('owned connection is closed'); if (broken) throw broken; }
  function bounded(deadline, label, install) {
    const remaining = deadline - performance.now();
    if (!Number.isFinite(deadline) || remaining > 0x7fffffff) return Promise.reject(new Error(`${label} deadline is invalid`));
    if (remaining <= 0) return Promise.reject(Object.assign(new Error(`${label} deadline exceeded`), {code: 'DEADLINE_EXCEEDED'}));
    if (aborters.size >= MAX_PENDING * 2) return Promise.reject(new Error('connection waiter limit exceeded'));
    return new Promise((resolve, reject) => {
      let done = false, cleanup = () => {};
      const finish = (error, value) => { if (done) return; done = true; stopTimer(timer); aborters.delete(abort); try { cleanup(); } catch (_) {} if (error) reject(error); else resolve(value); };
      const abort = (error) => finish(error || new Error('owned connection is unavailable'));
      const timer = setTimeout(() => finish(Object.assign(new Error(`${label} deadline exceeded`), {code: 'DEADLINE_EXCEEDED'})), remaining);
      timers.add(timer); aborters.add(abort);
      try {
        cleanup = install(finish) || (() => {});
        if (done) cleanup();
      } catch (error) { finish(error); }
    });
  }
  function append(message, bytes) {
    if (bytes > maxJournalBytes) { fail('native JSONL frame exceeds the journal limit'); return null; }
    while (journal.length && journalBytes + bytes > maxJournalBytes) { const old = journal.shift(); journalBytes -= old.bytes; for (const [id, item] of threadModels) if (item.record === old) threadModels.delete(id); }
    const record = frozen({sequence: ++sequence, receivedAtMs: Date.now(), bytes, message: frozen(copy(message))}); journal.push(record); journalBytes += bytes; return record;
  }
  function modelFrom(message) { const r = message?.result; for (const value of [r?.model, r?.thread?.model, r?.threadSettings?.model, r?.thread?.settings?.model]) if (text(value)) return value; return null; }
  function deliverRequest(record) {
    const request = frozen({...record.message, connectionId, hostVersion});
    const index = waiters.findIndex((w) => { try { return w.predicate(request); } catch (_) { return false; } });
    if (index >= 0) waiters.splice(index, 1)[0].finish(null, request); else if (inbound.length < maxEntries) inbound.push(request); else fail('unmatched native server request limit exceeded');
  }
  function deliver(record) {
    const message = record.message, response = Object.hasOwn(message, 'id') && !Object.hasOwn(message, 'method') && (Object.hasOwn(message, 'result') !== Object.hasOwn(message, 'error'));
    if (response) {
      const entry = pending.get(String(message.id)); if (!entry) return fail('unmatched native JSON-RPC response'); pending.delete(String(message.id));
      if (entry.start) startedTurns.set(record, entry.start);
      if (entry.method === 'thread/start' || entry.method === 'thread/resume') {
        const threadId = message.result?.thread?.id, model = modelFrom(message);
        if (text(threadId)) {
          reboundThreads.set(record, threadId);
          threadModels.delete(threadId);
      if (model) threadModels.set(threadId, {model, record, method: entry.method, since: entry.since});
          while (threadModels.size > maxEntries) threadModels.delete(threadModels.keys().next().value);
        }
      }
      if (entry.opened && entry.opened === threadModels.get(entry.freshId) &&
          !entry.opened.userTurnRequested && message.id === entry.id && message.error &&
          canonical(message) === canonical({id: entry.id, error: {code: -32600,
            message: `thread ${entry.freshId} is not materialized yet; thread/turns/list is unavailable before first user message`}})) {
        // Only this live opening can prove the absence of a first dispatch.
        // Keep the guard with the signal, never in the durable receipt.
        const {freshId, opened} = entry;
        const guard = sourceGuardSince({sequence: opened.since}, freshId, {expectedOpen: opened.record, receiving: true});
        entry.finish(new BeforeFirstMessage(freshId, reader => {
          if (reader !== request || opened !== threadModels.get(freshId) || opened.userTurnRequested) {
            throw new Error('new receiver opening changed');
          }
          guard();
        }));
        return;
      }
      entry.finish(Object.hasOwn(message, 'error') ? new Error('native RPC returned an error') : null, message.result); return;
    }
    if (text(message.method) && Object.hasOwn(message, 'id')) return deliverRequest(record);
    if (text(message.method) && !Object.hasOwn(message, 'id')) { const event = frozen({connectionId, hostVersion, method: message.method, params: message.params}); for (const listener of [...listeners]) { try { listener(event); } catch (error) { fail(error); break; } } return; }
    fail('invalid native JSONL message');
  }
  function frame(line) {
    if (line.length > maxMessageBytes) return fail('native JSONL frame exceeds the message limit');
    let message;
    try { message = JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(line)); }
    catch (_) { return fail('invalid native JSONL frame'); }
    if (!message || typeof message !== 'object' || Array.isArray(message)) return fail('invalid native JSONL message');
    // History reads are snapshots, not activity. Keep the exact reply for
    // the requester without displacing start, input or correction events.
    // Errors, unsolicited frames, server calls and live idle receipts still
    // take the ordinary journal path. Frame and per-record limits still apply.
    const caller = pending.get(message.id);
    if (caller?.history && Object.hasOwn(message, 'result') &&
        Object.keys(message).every(key => ['jsonrpc', 'id', 'result'].includes(key))) {
      if (line.length > maxJournalBytes) return fail('native JSONL frame exceeds the journal limit');
      pending.delete(message.id);
      caller.finish(null, frozen(message.result));
      for (const check of [...guards]) check({message});
      return;
    }
    const record = append(message, line.length);
    if (record) {
      deliver(record);
      // Proposal listeners must see the event before its guard is sampled.
      // Also sample server requests and replies, not only notifications.
      for (const check of [...guards]) check(record);
    }
  }
  function onData(chunk) {
    if (closed || broken) return;
    const bytes = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
    let offset = 0;
    while (offset < bytes.length) {
      const end = bytes.indexOf(10, offset);
      const piece = bytes.subarray(offset, end < 0 ? bytes.length : end);
      // Never concatenate an unbounded input chunk, even if it contains many
      // valid frames. Retain at most one bounded partial frame between chunks.
      if (input.length + piece.length > maxMessageBytes) return fail('native JSONL frame exceeds the message limit');
      let line = input.length ? Buffer.concat([input, piece]) : piece;
      if (end < 0) { input = Buffer.from(line); return; }
      input = Buffer.alloc(0);
      if (line.length && line[line.length - 1] === 13) line = line.subarray(0, line.length - 1);
      frame(line);
      if (broken) return;
      offset = end + 1;
    }
  }
  function detach() { stdout.off?.('data', onData); stdout.off?.('end', onEnd); stdout.off?.('error', onEnd); stdin.off?.('error', onInputError); }
  // Only a complete output stream can close an otherwise valid activity
  // watch. An error, a partial frame or an explicit disconnect is distinct.
  const cleanEnd = new Error('native JSONL EOF');
  function onEnd(error) {
    if (!closed) fail(error || (input.length ? 'native JSONL EOF with partial frame' : cleanEnd));
    input = Buffer.alloc(0); listeners.clear(); detach();
  }
  function onInputError(error) { fail(error instanceof Error ? error : 'native stdin failed'); input = Buffer.alloc(0); listeners.clear(); detach(); }
  stdout.on('data', onData); stdout.once('end', onEnd); stdout.once('error', onEnd); stdin.on?.('error', onInputError);
  function write(value, deadline, label) { assertLive(); const body = Buffer.from(JSON.stringify(value) + '\n', 'utf8'); if (body.length > maxMessageBytes) return Promise.reject(new Error('outbound JSONL frame exceeds the message limit')); return bounded(deadline, label, (finish) => { try { stdin.write(body, (error) => finish(error || null)); } catch (error) { finish(error); } }); }
  function inputIdentity({id, content}) {
    return receiverItemDigest({type: 'userMessage', id, content});
  }
  function rawInputDigest(content) {
    const raw = Array.isArray(content) && content.every(p => p?.type === 'skill' ||
      p?.type === 'text' && typeof p.text === 'string')
      ? content.filter(p => p.type === 'text').map(p => ({type: 'input_text', text: p.text})) : [];
    return raw.length ? receiverItemDigest({type: 'message', content: raw}) : null;
  }
  // A later representation can cover an earlier input once, in order.
  // Raw messages share the text sequence, not the native item IDs.
  function orderedEchoes(values) {
    let next = 0;
    return value => {
      while (next < values.length) if (values[next++] === value) return true;
      return false;
    };
  }
  async function request(method, params, deadline) {
    assertLive(); if (!text(method) || pending.size >= MAX_PENDING) throw new Error('native request is unavailable');
    const id = `accord-owned:${++nextId}`; let entry;
    const reply = bounded(deadline, 'native request', finish => {
      entry = {method, finish, since: sequence,
        history: method === 'thread/turns/list' || (method === 'thread/read' && params?.includeTurns === true)};
      const threadId = params?.threadId, opened = threadModels.get(threadId);
      if (method === 'thread/turns/list' && opened?.method === 'thread/start' &&
          !opened.userTurnRequested && canonical(params) === canonical({
            threadId, sortDirection: 'asc', itemsView: 'full', limit: 1})) {
        Object.assign(entry, {id, freshId: threadId, opened});
      }
      if (method === 'turn/interrupt') {
        // Remember the send boundary, including notifications that arrive
        // before the interrupt acknowledgement.
        for (const row of dispatchRecords(threadId, params.turnId))
          startedTurns.get(row).interruptedAt ??= sequence;
      }
      if (method === 'turn/start') {
        if (opened) opened.userTurnRequested = true;
        const content = params?.input;
        const item = {type: 'userMessage', content};
        // Bind complete item content and the ordered text view separately.
        // A raw message has its own ID, not the userMessage item's ID.

        entry.start = {threadId: params?.threadId, since: sequence,
          plain: Boolean(nativeInput({items: [item]})),
          sent: Array.isArray(content) && content.length ? receiverItemDigest(item) : null,
          raw: rawInputDigest(content)};
      }
      pending.set(id, entry);
      return () => pending.delete(id);
    });
    reply.catch(() => {});
    try {
      if (!entry) return await reply;
      try { await write({id, method, params}, deadline, 'native request write'); }
      catch (error) { entry.finish(error); throw error; }
      return await reply;
    } catch (error) {
      if (error instanceof BeforeFirstMessage && entry?.freshId === error.threadId) throw error;
      // fail() can reject several calls with the same Error. Do not mutate it.
      // This is a log locator, not proof that a write or remote effect occurred.
      const failure = new Error(error instanceof Error ? error.message : String(error), {cause: error});
      if (typeof error?.code === 'string' || typeof error?.code === 'number') failure.code = error.code;
      Object.defineProperty(failure, 'rpcRequest', {enumerable: true,
        value: frozen({connectionId, hostVersion, requestId: id, method})});
      throw failure;
    }
  }
  function notify(method, params, deadline) { assertLive(); if (!text(method)) return Promise.reject(new Error('native notification is unavailable')); return write({method, params}, deadline, 'native notification write'); }
  function terminalMatches(message, threadId, turnId) { return message?.method === 'turn/completed' && message.params?.threadId === threadId && message.params?.turn?.id === turnId; }
  function waitTerminal(threadId, turnId, deadline) { assertLive(); for (const record of journal) if (terminalMatches(record.message, threadId, turnId)) return Promise.resolve(frozen(copy(record.message))); return bounded(deadline, 'native terminal', (finish) => { const listener = (event) => { if (terminalMatches(event, threadId, turnId)) finish(null, frozen({method: event.method, params: event.params})); }; listeners.add(listener); return () => listeners.delete(listener); }); }
  function receiveRequest(predicate, deadline) { assertLive(); if (typeof predicate !== 'function') return Promise.reject(new Error('request predicate is required')); const index = inbound.findIndex((value) => { try { return predicate(value); } catch (_) { return false; } }); if (index >= 0) return Promise.resolve(inbound.splice(index, 1)[0]); if (waiters.length >= maxEntries) return Promise.reject(new Error('server request waiter limit exceeded')); return bounded(deadline, 'server request', (finish) => { const waiter = {predicate, finish}; waiters.push(waiter); return () => { const i = waiters.indexOf(waiter); if (i >= 0) waiters.splice(i, 1); }; }); }
  // One waiter owns both alternatives. Racing receiveRequest with waitTerminal
  // would leave the losing waiter alive and able to consume a later request.
  function receiveTurnActivity(threadId, turnId, deadline, {includeUnscoped = false, signal} = {}) {
    assertLive();
    signal?.throwIfAborted();
    if (!text(threadId) || !text(turnId) || typeof includeUnscoped !== 'boolean') throw new TypeError('bound thread/turn and explicit unscoped request ownership are required');
    const remaining = deadline - performance.now();
    if (!Number.isFinite(deadline) || remaining <= 0 || remaining > 0x7fffffff) return Promise.reject(new Error('turn activity deadline is invalid or exceeded'));
    const predicate = request => request.params?.threadId === threadId &&
      (request.params?.turnId == null || request.params.turnId === turnId) ||
      includeUnscoped && request.params?.threadId == null;
    const terminal = journal.find(record => terminalMatches(record.message, threadId, turnId));
    const index = inbound.findIndex(predicate);
    if (index >= 0) {
      const anchor = serverRequestAnchor(inbound[index]);
      if (!anchor) return Promise.reject(new Error('turn activity request anchor is unavailable'));
      if (!terminal || anchor.sequence < terminal.sequence) return Promise.resolve(frozen({type: 'request', request: inbound.splice(index, 1)[0]}));
    }
    if (terminal) return Promise.resolve(frozen({type: 'terminal', terminal: copy(terminal.message)}));
    if (waiters.length >= maxEntries) return Promise.reject(new Error('server request waiter limit exceeded'));
    return bounded(deadline, 'turn activity', finish => {
      const waiter = {predicate, finish: (error, request) => finish(error, frozen({type: 'request', request}))};
      const listener = event => { if (terminalMatches(event, threadId, turnId)) finish(null, frozen({type: 'terminal', terminal: {method: event.method, params: event.params}})); };
      const abort = () => finish(signal.reason);
      signal?.addEventListener('abort', abort, {once: true});
      waiters.push(waiter); listeners.add(listener);
      return () => {
        const i = waiters.indexOf(waiter);
        if (i >= 0) waiters.splice(i, 1);
        listeners.delete(listener);
        signal?.removeEventListener('abort', abort);
      };
    });
  }
  // One subscription spans both the native wait and any owner callback.
  // A changed source stops only this consumer, never the shared connection.
  function watchActivity(guard) {
    assertLive();
    if (typeof guard !== 'function' || aborters.size >= MAX_PENDING * 2)
      throw new Error('activity guard unavailable');
    const controller = new AbortController();
    function close() { guards.delete(check); aborters.delete(abort); }
    function abort(error) { close(); controller.abort(error); }
    function check() {
      if (!guards.has(check)) return;
      try { guard(); } catch (error) { abort(error); }
    }
    guards.add(check);
    aborters.add(abort);
    check();
    return Object.freeze({signal: controller.signal, close, endedCleanly: () => controller.signal.reason === cleanEnd});
  }
  // Correlate the actual turn/start request and reply on this connection.
  // An evicted anchor or a superseding turn is not permission to interrupt.
  // The interrupted external dispatcher never answers an owner request.
  function ownerCallInScope(record, threadId) {
    const {message} = record;
    return message.method && Object.hasOwn(message, 'id') &&
      (message.params?.threadId == null || message.params.threadId === threadId);
  }
  // The RPC reply and turn/started can each carry their own input view.
  // An empty one says nothing. Bind every visible user to the dispatch,
  // ignoring completion times but keeping the native item identity.
  function openingInput(turn, start, known) {
    if (turn.items === undefined) return known;
    if (!Array.isArray(turn.items)) throw new Error('receiver opening items unavailable');
    const users = turn.items.filter(i => i?.type === 'userMessage');
    if (!users.length) return known;
    const user = users[0];
    if (users.length !== 1 || (user.id !== undefined && !text(user.id)) ||
        (known !== undefined && user.id !== undefined && user.id !== known) ||
        receiverItemDigest({type: 'userMessage', content: user.content}) !== start.sent)
      throw new Error('receiver opening input changed');
    return user.id ?? known;
  }
  function dispatchRecords(threadId, turnId) {
    return journal.filter(row => startedTurns.get(row)?.threadId === threadId &&
      row.message.result?.turn?.id === turnId);
  }
  function targetTurnState(threadId, turnId, receiptOnly = false) {
    assertLive();
    return journalTurnState(threadId, turnId, receiptOnly);
  }
  // A failed stream may retain a terminal observed before the failure.
  // This is evidence only. It cannot confirm the effect of an interrupt.
  function ownedSourceTurnState(threadId, turnId) {
    if (closed) return null;
    const state = journalTurnState(threadId, turnId, false);
    return state?.terminal ? state : null;
  }
  function journalTurnState(threadId, turnId, receiptOnly) {
    if (!text(threadId) || !text(turnId)) return null;
    const starts = dispatchRecords(threadId, turnId);
    if (starts.length !== 1) return null;
    const start = startedTurns.get(starts[0]), result = starts[0].message.result;
    if (journal[0].sequence > start.since + 1 ||
        (result.threadId != null && result.threadId !== threadId) ||
        (result.turn.threadId != null && result.turn.threadId !== threadId)) return null;
    let terminal = null;
    const openings = [result];
    for (const record of journal) {
      if (record.sequence <= start.since) continue;
      const {message} = record;
      // A stop must not consume a server request or treat one as a quiet
      // terminal, including a request already taken by a waiting reader.
      if (receiptOnly && ownerCallInScope(record, threadId)) return null;
      if (record !== starts[0] && startedTurns.get(record)?.threadId === threadId) return null;
      if (message.params?.threadId !== threadId) continue;
      if (message.method === 'turn/started') openings.push(message.params);
      if (terminalMatches(message, threadId, turnId)) {
        if (Object.hasOwn(message, 'id') ||
            openings.some(view => !matchesTurnStart(view, threadId, turnId, message.params.turn.status)) ||
            terminal && canonical(terminal) !== canonical(message)) return null;
        terminal = message;
      } else if (message.method === 'turn/started' && (terminal || message.params.turn?.id !== turnId) ||
          ['thread/archived', 'thread/deleted', 'thread/reverted', 'thread/closed'].includes(message.method)) {
        return null;
      }
    }
    if (terminal) return frozen({terminal: copy(terminal)});
    return result.turn.status === 'inProgress' &&
      openings.every(view => matchesTurnStart(view, threadId, turnId, 'inProgress')) ? frozen({active: true}) : null;
  }
  // Bind an interrupted external dispatch before the request leaves this
  // connection. A lost reply leaves the effect unresolved, but does not
  // by itself prove a second input. Only trust a full, quiet interval.
  function interruptedTurnGuard(threadId, requestId, input) {
    const start = pending.get(requestId)?.start;
    if (!start || start.threadId !== threadId || start.since !== sequence || !Array.isArray(input))
      throw new Error('turn dispatch unavailable');
    if (receiverItemDigest({type: 'userMessage', content: input}) !== start.sent)
      throw new Error('turn dispatch input differs');
    const waiting = sourceGuardSince({sequence: start.since}, threadId, {receiving: true});
    let active;
    return () => {
      if (!active) {
        const reply = journal.find(row => startedTurns.get(row) === start);
        if (!reply) return waiting();
        const {threadId: id, turn} = reply.message.result || {};
        if (!text(turn?.id) || (id != null && id !== threadId) ||
            (turn.threadId != null && turn.threadId !== threadId))
          throw new Error('interrupted turn changed');
        active = followTurn(threadId, turn.id, reply, start, null, true);
      }
      active();
    };
  }
  // Follow just the turn issued by this client. Check buffered events as
  // well as live ones: a queue notice may precede the turn/start reply.
  function activeTurnGuard(threadId, turnId, pending) {
    const reply = journal.find(r => startedTurns.get(r)?.threadId === threadId &&
      r.message.result?.turn?.id === turnId);
    const start = startedTurns.get(reply);
    if (!start || (!pending && !start.plain) || !targetTurnState(threadId, turnId))
      throw new Error('active receiver turn unavailable');
    return followTurn(threadId, turnId, reply, start, pending);
  }
  function followTurn(threadId, turnId, reply, start, pending, interrupted = false) {
    // A pending approval owns a smaller interval than a receiver turn.
    // Start at the actual RPC, including events buffered before the callback.
    const anchor = pending && serverRequestAnchor(pending);
    if (pending && (!anchor || anchor.sequence <= start.since || answeredAnchors.has(anchor) ||
        (pending.params?.threadId != null && pending.params.threadId !== threadId) ||
        (pending.params?.turnId != null && pending.params.turnId !== turnId)))
      throw new Error('server request is not bound to the active turn');
    let cursor = anchor?.sequence ?? start.since, terminal = null;
    // Only the ordinary owner can have reviewed earlier steers. Freeze that
    // prefix at the request, even if more input is buffered before delivery.
    const prior = anchor && sourceInterval(reply, anchor.sequence, {ordinary: true});
    let inputId = prior ? prior.id : openingInput(reply.message.result.turn, start);
    const echoes = new Set();
    // A terminal summary may omit the input. Reconcile any input it
    // does show, and the later full history, with the same dispatch.
    function checkInput(turn) {
      const users = turn.items.filter(i => i?.type === 'userMessage');
      if (!users.length) return;
      const user = users[0];
      if (users.length !== 1 || (inputId !== undefined && user.id !== inputId) ||
          receiverItemDigest({type: 'userMessage', content: user.content}) !== start.sent)
        throw new Error('receiver input changed');
      return user;
    }
    return history => {
      assertLive();
      if (!journal.length || journal[0].sequence > start.since + 1)
        throw new Error('receiver turn history expired');
      for (let i = cursor + 1 - journal[0].sequence; i < journal.length; i++) {
        const row = journal[i], {message} = row;
        const {method, params: p} = message;
        if ((interrupted && ownerCallInScope(row, threadId)) || invalidatesSourceRpc(row, threadId, turnId) ||
            (row !== reply && startedTurns.get(row)?.threadId === threadId)) {
          throw new Error('receiver binding changed');
        }
        if (p?.threadId === threadId) {
          if (method === 'thread/closed') throw new Error('active turn closed');
          if (method === 'turn/started') {
            if (terminal || p.turn?.id !== turnId || !consistentTurn(p.turn, threadId))
              throw new Error('receiver has another active turn');
            inputId = openingInput(p.turn, start, inputId);
          }
          if (method === 'turn/completed') {
            if (p.turn?.id !== turnId || !targetTurnState(threadId, turnId)?.terminal ||
                (terminal && canonical(terminal) !== canonical(p)))
              throw new Error('receiver completed another turn');
            if (!pending && Array.isArray(p.turn.items)) {
              const user = checkInput(p.turn);
              if (user) inputId = user.id;
            }
            terminal = p;
          }
          if (sourceBasisChanged(message)) {
            // One native input may have started, completed and raw
            // representations. A steer can share its turn id, not its input.
            const raw = method === 'rawResponseItem/completed', item = p.item;
            const echo = method === 'item/started' || method === 'item/completed';
            const matches = prior ? prior.echo(method, item, inputId) : raw
              ? receiverItemDigest({type: 'message', content: item.content}) === start.raw
              : echo && item?.type === 'userMessage' && text(item.id) &&
                (inputId === undefined || item.id === inputId) &&
                receiverItemDigest({type: 'userMessage', content: item.content}) === start.sent;
            if (terminal || p.turnId !== turnId || !matches || !prior && echoes.has(method))
              throw new Error('receiver changed during its active turn');
            echoes.add(method);
            if (!raw) inputId ??= item.id;
          }
        }
        cursor = row.sequence;
      }
      if (history !== undefined && (history?.id !== turnId || !Array.isArray(history.items) || !checkInput(history)))
        throw new Error('receiver history input unavailable');
    };
  }
  // Opening and completed guards cover the intervals between turns.
  function receiverGuard(threadId, terminal, opening = 'thread/start', boundary) {
    assertLive();
    if (opening === 'turn/start') return activeTurnGuard(threadId, boundary);
    if (opening === 'turn/dispatch') return interruptedTurnGuard(threadId, boundary.requestId, boundary.input);
    if (!text(threadId)) throw new Error('receiver identity unavailable');
    if (opening === 'recovery') {
      // A page cannot account for queued input. A new controller can
      // attest only to events since its own connection opened.
      const {reader, original, turnId} = boundary;
      if (reader !== request) throw new Error('recovery reader changed');
      if (!original) return receiverGuard(threadId, null, 'restore-prepare');
      if (turnId !== null) {
        const observed = targetTurnState(threadId, turnId);
        if (!observed?.terminal) throw new Error('receiver terminal unavailable');
        return guardTerminal(threadId, observed.terminal, true);
      }
      const opened = threadModels.get(threadId);
      const check = receiverGuard(threadId, null);
      return () => {
        if (opened !== threadModels.get(threadId) || opened.userTurnRequested)
          throw new Error('new receiver opening changed');
        check();
      };
    }
    // Guard only the interval before our own resume request. The resume
    // guard takes over at dispatch and accounts for its native echoes.
    if (!terminal && (opening === 'restore-prepare' || opening === 'replacement-prepare')) {
      // Both new controllers can receive a pause during initialization,
      // before their owner attaches the guard. Check the selected thread
      // from connection open and hold if that interval is no longer here.
      return sourceGuardSince({sequence: 0}, threadId, {receiving: true});
    }
    if (!terminal) {
      const opened = threadModels.get(threadId);
      if (!opened || opened.method !== opening) throw new Error('receiver binding unavailable');
      if (opening === 'thread/start' && boundary &&
          (opened.record.message.result !== boundary || opened.userTurnRequested)) {
        throw new Error('source opening changed');
      }
      let goalReset;
      if (opening === 'thread/resume' && boundary) {
        const idle = journal.find(row => row.message.result === boundary.idle);
        if (opened.record.message.result !== boundary.resume || !idle ||
            idle.sequence <= opened.record.sequence || boundary.idle?.thread?.id !== threadId ||
            boundary.idle.thread.status?.type !== 'idle') throw new Error('restore receipts changed');
        // Resume can echo one goal reset before the idle readback.
        // A later clear or any queued correction still invalidates approval.
        goalReset = journal.find(row => row.sequence > opened.record.sequence && row.sequence < idle.sequence &&
          row.message.method === 'thread/goal/cleared' && row.message.params?.threadId === threadId &&
          !Object.hasOwn(row.message, 'id'));
      }
      // A queue change may precede the reply to start or resume.
      return sourceGuardSince({sequence: opened.since}, threadId, {expectedOpen: opened.record, goalReset, receiving: true});
    }
    return guardTerminal(threadId, terminal, false);
  }
  // Reconciliation on this connection has the same completion evidence
  // as a live transfer. A failed intake can be accounted for, not resumed.
  function guardTerminal(threadId, terminal, recovering) {
    const turnId = terminal.params?.turn?.id;
    const observed = targetTurnState(threadId, turnId);
    // A live waiter forwards method and params. A buffered receipt can
    // additionally carry host envelope metadata such as emittedAtMs.
    if (terminal.method !== 'turn/completed' || terminal.params?.threadId !== threadId ||
        !observed?.terminal || canonical(observed.terminal.params) !== canonical(terminal.params)) {
      throw new Error('receiver turn changed');
    }
    const reply = journal.find(r => startedTurns.get(r)?.threadId === threadId &&
      r.message.result?.turn?.id === turnId);
    const start = startedTurns.get(reply);
    // Recheck the entire dispatch even for callers that waited only for
    // a terminal. A later full page may omit an in-flight user change.
    if (!start || (recovering && !start.plain)) throw new Error('receiver dispatch unavailable');
    const checkInput = followTurn(threadId, turnId, reply, start);
    checkInput();
    const items = [];
    let sawInput = false;
    for (const record of journal) {
      if (record.sequence <= start.since) continue;
      const {message} = record, p = message.params;
      if (p?.threadId !== threadId || p.turnId !== turnId) continue;
      if (message.method === 'item/completed') {
        items.push(receiverItemDigest(p.item));
        if (p.item?.type === 'userMessage') sawInput = true;
      }
    }
    const guard = recovering ? checkInput : sourceGuardSince(completedAnchor(terminal), threadId, {terminal, receiving: true});
    const summary = terminal.params.turn;
    const shown = (summary.items ?? []).map(receiverItemDigest);
    // A terminal summary can omit earlier items. The completion stream
    // covers the whole turn when it starts with the observed user input.
    // Compare items, never transport chunks or the entire terminal envelope.
    // A source pause can prevent the first full read. Compare the two
    // views already on this connection even when closing without history.
    const coherent = (!sawInput || matchesReceiverItems(items, shown, summary.itemsView === 'full')) &&
      consistentTurn(summary, threadId);
    function matchesHistory(turn) {
      if (!consistentTurn(turn, threadId) || turn.id !== turnId || turn.status !== summary.status ||
          canonical(turn.error ?? null) !== canonical(summary.error ?? null) || !Array.isArray(turn.items)) return false;
      checkInput(turn);
      const actual = turn.items.map(receiverItemDigest);
      return matchesReceiverItems(actual, shown, summary.itemsView === 'full') && matchesReceiverItems(actual, items, sawInput);
    }
    return turn => {
      guard();
      if (!coherent || (turn !== undefined && !matchesHistory(turn))) throw new Error('receiver items changed');
    };
  }
  // A completed owner decision needs a successful turn. A directly
  // interrupted source can also have stopped with an explicit failure.
  function completedAnchor(terminal, stopping = false) {
    assertLive();
    const {threadId, turn} = terminal?.params || {};
    const final = turn?.status === 'completed' || stopping && ['interrupted', 'failed'].includes(turn?.status);
    if (!text(threadId) || !consistentTurn(turn, threadId) || !text(turn.id) || !final ||
        terminal.method !== 'turn/completed') throw new Error('source turn terminal required');
    const anchor = journal.find(r => terminalMatches(r.message, threadId, turn.id));
    if (!anchor || canonical(anchor.message.params) !== canonical(terminal.params)) {
      throw new Error('completed source receipt is missing or differs');
    }
    return anchor;
  }
  // Apply the shared source predicate first. Only a turn-local change can
  // be reconciled by input echoes or a new usage report. A thread-wide
  // change keeps its scope even if the notification also names a turn.
  function sourceChange(message) {
    if (!sourceBasisChanged(message)) return null;
    switch (message.method) {
      case 'item/started':
      case 'item/completed': return message.params.item.type === 'userMessage' ? 'input' : 'turn';
      case 'rawResponseItem/completed': return 'input';
      case 'model/rerouted':
      case 'thread/compacted': return 'turn';
      case 'thread/settings/updated': return 'settings';
      default: return 'thread';
    }
  }

  // The ordinary caller may accept new settings or another task between
  // turns. Unresolved thread changes still invalidate the retained basis.
  function sourceReceiptGuard(terminal, transferring = false, proposal) {
    const anchor = completedAnchor(terminal, transferring);
    const {threadId, turn} = terminal.params;
    const starts = dispatchRecords(threadId, turn.id);
    if (starts.length !== 1) throw new Error('source dispatch unavailable');
    if (transferring) {
      const start = startedTurns.get(starts[0]);
      let since = start.interruptedAt;
      if (proposal) {
        const request = requestAnchor(proposal);
        if (!request || request.message.params?.threadId !== threadId ||
            request.message.params.turnId !== turn.id || request.sequence <= start.since ||
            request.sequence >= anchor.sequence) throw new Error('source proposal unavailable');
        since = request.sequence;
      }
      if (since != null && since < anchor.sequence)
        sourceGuardSince({sequence: since}, threadId, {activeTurn: turn.id, terminal})();
      const check = sourceGuardSince(anchor, threadId, {terminal});
      return tip => {
        check();
        if (tip !== undefined) checkSourceDispatch(threadId, tip, anchor);
      };
    }
    // Ordinary completion has no full history page. Check the dispatch and
    // native inputs now, before the owner can retain a writable source.
    const prior = sourceInterval(starts[0], anchor.sequence, {end: turn, ordinary: true});
    let cursor = anchor.sequence;
    return tip => {
      assertLive();
      if (!journal.length || journal[0].sequence > cursor + 1)
        throw new Error('source completion interval unavailable');
      for (let i = cursor + 1 - journal[0].sequence; i < journal.length; ++i) {
        const {message, sequence} = journal[i];
        if (terminalMatches(message, threadId, turn.id) &&
            canonical(message.params) !== canonical(terminal.params))
          throw Object.assign(new Error('source completion changed'), {conflictingTerminal: message});
        const {method, params: p} = message;
        if (p?.threadId === threadId) {
          const change = sourceChange(message);
          if (change === 'thread' || method === 'thread/closed' ||
              change === 'input' && p.turnId === turn.id && !prior.echo(method, p.item))
            throw new Error('source changed after completion');
        }
        cursor = sequence;
      }
      if (tip !== undefined) checkSourceDispatch(threadId, tip, anchor);
    };
  }

  // Check from the send, including notices preceding the RPC response.
  // The end of the interval is the request or terminal being relied on.
  function sourceInterval(reply, through, {end, tip, ordinary = false}) {
    const start = startedTurns.get(reply);
    const {threadId, since} = start, {turn} = reply.message.result;
    if (!journal.length || journal[0].sequence > since + 1 ||
        end && !matchesTurnStart(reply.message.result, threadId, turn.id, end.status))
      throw new Error('source dispatch interval unavailable');
    let id = openingInput(turn, start), began = false, pending = false;
    const early = new Set(), ids = new Set();
    const inputs = [], started = [], rawInputs = [];
    for (let i = since + 1 - journal[0].sequence; i < journal.length; ++i) {
      const row = journal[i];
      if (row.sequence >= through) break;
      const {message} = row, {method, params: p} = message;
      if (reboundThreads.get(row) === threadId || row !== reply && startedTurns.get(row)?.threadId === threadId)
        throw new Error('source binding changed');
      if (p?.threadId !== threadId) continue;
      if (method === 'turn/started') {
        if (!matchesTurnStart(p, threadId, turn.id, end?.status ?? 'inProgress'))
          throw new Error('source turn changed');
        id = openingInput(p.turn, start, id);
        began = true;
        continue;
      }
      if (method === 'thread/closed' || method === 'turn/completed')
        throw new Error('source ended before decision');
      const change = sourceChange(message);
      if (!change) continue;
      // An ordinary owner can review earlier next-turn settings. They do
      // not refresh a forecast or a handoff, or a pending approval.
      const active = began || ordinary && row.sequence > reply.sequence;
      if (change === 'settings' && ordinary && active) continue;
      if (change === 'thread' || change === 'settings' || p.turnId !== turn.id)
        throw new Error('source changed during dispatch');
      if (change === 'turn') {
        if (!active) throw new Error('unexpected source event before turn start');
        continue;
      }
      const item = p.item, raw = method === 'rawResponseItem/completed';
      if (raw) rawInputs.push(receiverItemDigest({type: 'message', content: item.content}));
      else {
        if (!text(item.id) || !Array.isArray(item.content) || !item.content.length)
          throw new Error('source input identity or content unavailable');
        if (method === 'item/started') started.push(item);
        else {
          if (ids.has(item.id)) throw new Error('repeated source input identity');
          ids.add(item.id);
          inputs.push(item);
        }
      }
      if (active && !(pending && method === 'item/completed')) continue;
      if (early.has(method)) throw new Error('unexpected source event before turn start');
      early.add(method);
      if (raw) {
        if (rawInputs.at(-1) !== start.raw)
          throw new Error('early raw input changed');
      } else {
        id = openingInput({items: [item]}, start, id);
        pending = !early.has('item/completed');
      }
    }
    // Completed inputs establish order. Started items and raw text can
    // omit entries, but never replace or repeat them. Without a stream
    // only the original dispatch can account for a visible input.
    if (inputs.length) id = openingInput({items: [inputs[0]]}, start, id);
    else if (started.length) id = openingInput({items: started}, start, id);
    const identities = inputs.map(inputIdentity);
    const nextStart = orderedEchoes(identities);
    const nextRaw = orderedEchoes(inputs.length ? inputs.map(user => rawInputDigest(user.content)) : [start.raw]);
    if (inputs.length && !started.every(item => nextStart(inputIdentity(item))) || !rawInputs.every(nextRaw))
      throw new Error('source input notifications differ from dispatch or completions');
    // A terminal summary may list the correction and omit the original.
    for (const view of [end, tip]) {
      if (!view || view.items === undefined) continue;
      const users = view.items.filter(i => i?.type === 'userMessage');
      const full = view === tip || view.itemsView === 'full';
      if (inputs.length) {
        if (!matchesReceiverItems(identities, users.map(inputIdentity), full))
          throw new Error('source inputs changed at completion');
      } else if (users.length) {
        if (id !== undefined && users[0].id !== id) throw new Error('source opening identity changed');
        id = openingInput(view, start, id);
      }
      if (full && users.length) pending = false;
    }
    // A matching opening echo can still complete while the ordinary
    // request is active. Completion and usage checks need its outcome.
    if (pending && (!ordinary || end)) throw new Error('source input still pending');
    // Freeze the decision's prefix. No new completion can extend it.
    // If only the dispatch was visible, its own echoes can still arrive.
    let sawStart = started.length > 0, sawEnd = inputs.length > 0;
    function echo(method, item, known = id) {
      if (method === 'rawResponseItem/completed' && item?.type === 'message' && item.role === 'user')
        return nextRaw(receiverItemDigest({type: 'message', content: item.content}));
      if (item?.type !== 'userMessage' || !text(item.id)) return false;
      if (method === 'item/started' && identities.length) return nextStart(inputIdentity(item));
      if (method === 'item/started' ? sawStart : method !== 'item/completed' || sawEnd) return false;
      id = openingInput({items: [item]}, start, known);
      if (method === 'item/started') sawStart = true;
      else sawEnd = true;
      return true;
    }
    return {id, echo};
  }

  // Only a handoff reads full history. Match it against the actual dispatch
  // and live items before letting this first read become the baseline.
  function checkSourceDispatch(threadId, tip, anchor) {
    const starts = dispatchRecords(threadId, tip.id);
    const start = startedTurns.get(starts[0]);
    if (starts.length !== 1) throw new Error('source dispatch unavailable');
    sourceInterval(starts[0], anchor.sequence, {end: anchor.message.params.turn, tip});
    const users = tip.items.filter(item => item?.type === 'userMessage');
    if (!users.length || receiverItemDigest({type: 'userMessage', content: users[0].content}) !== start.sent)
      throw new Error('source input differs from dispatch');
    // The full page must also preserve the non-user completions.
    const items = [];
    let sawUser = false;
    for (const {message, sequence} of journal) {
      if (sequence <= start.since || sequence > anchor.sequence) continue;
      const {method, params: p} = message;
      if (p?.threadId !== threadId || p.turnId !== tip.id) continue;
      const {item} = p;
      if (method === 'item/completed') {
        items.push(receiverItemDigest(item));
        if (item?.type === 'userMessage') sawUser = true;
      }
    }
    if (!matchesReceiverItems(tip.items.map(receiverItemDigest), items, sawUser))
      throw new Error('source history differs from input or completed items');
  }

  function completedTurnGuard(terminal, watchBudget = false) {
    const anchor = completedAnchor(terminal);
    return sourceGuardSince(anchor, terminal.params.threadId, {watchBudget, terminal});
  }
  function proposalGuard(request) {
    const anchor = requestAnchor(request);
    const {threadId, turnId} = request?.params || {};
    if (!anchor || !text(threadId) || !text(turnId)) throw new Error('proposal anchor unavailable');
    const starts = dispatchRecords(threadId, turnId);
    if (starts.length > 1) throw new Error('ambiguous proposal dispatch');
    if (starts.length) sourceInterval(starts[0], anchor.sequence, {ordinary: true});
    return sourceGuardSince(anchor, threadId, {activeTurn: turnId});
  }
  function invalidatesSourceRpc(record, threadId, activeTurn) {
    const {message} = record;
    return reboundThreads.get(record) === threadId ||
      message.params?.threadId === threadId && Object.hasOwn(message, 'id') &&
      (!activeTurn || message.params.turnId != null && message.params.turnId !== activeTurn);
  }
  function sourceGuardSince(anchor, threadId, {watchBudget, terminal, activeTurn, expectedOpen, goalReset, receiving}) {
    const model = threadModels.get(threadId);
    let cursor = anchor.sequence;
    return () => {
      assertLive();
      if (watchBudget && threadModels.get(threadId) !== model) {
        throw new Error('source model binding changed during forecast');
      }
      if (!journal.length && cursor === sequence) return;
      if (!journal.length || journal[0].sequence > cursor + 1) {
        throw new Error('source event history expired during owner decision');
      }
      for (let i = cursor + 1 - journal[0].sequence; i < journal.length; i++) {
        const record = journal[i];
        const {sequence: n, message} = record;
        if (record !== expectedOpen && invalidatesSourceRpc(record, threadId, activeTurn) ||
            message.params?.threadId === threadId &&
            (message.method === 'turn/started' || record !== goalReset && sourceBasisChanged(message) ||
             // The retiring source can close on unsubscribe. Its receiver must remain open.
             receiving && message.method === 'thread/closed' ||
             watchBudget && (message.method === 'thread/tokenUsage/updated' ||
               /^(item|rawResponseItem)\//.test(message.method)) ||
             message.method === 'turn/completed' && (!terminal || canonical(message.params) !== canonical(terminal.params)))) {
          throw new Error('source changed after its completed turn');
        }
        cursor = n;
      }
    };
  }
  function serverRequestAnchor(request) {
    if (!request || request.connectionId !== connectionId || request.hostVersion !== hostVersion ||
        !text(request.method) || !Object.hasOwn(request, 'id')) return null;
    const {connectionId: ignoredConnection, hostVersion: ignoredVersion, ...payload} = request;
    return journal.find(record => record.message.method === request.method &&
      canonical(record.message) === canonical(payload)) || null;
  }
  function requestAnchor(request) { return request?.method === 'item/tool/call' ? serverRequestAnchor(request) : null; }
  function respondRequest(nativeRequest, body, deadline) {
    assertLive();
    const remaining = deadline - performance.now();
    if (!Number.isFinite(deadline) || remaining <= 0 || remaining > 0x7fffffff) return Promise.reject(new Error('server response deadline is invalid or exceeded'));
    const anchor = serverRequestAnchor(nativeRequest);
    if (!anchor || answeredAnchors.has(anchor) || !body || typeof body !== 'object' || Array.isArray(body) ||
        Object.keys(body).length !== 1 || !(Object.hasOwn(body, 'result') !== Object.hasOwn(body, 'error')) ||
        Object.values(body)[0] === undefined) return Promise.reject(new Error('owned server response is not available'));
    // Validate before consuming the anchor. JSON.stringify otherwise silently
    // drops undefined/functions/symbols, producing an invalid unanswered RPC.
    const encoded = JSON.stringify(body, (_key, value) => {
      if (value === undefined || typeof value === 'function' || typeof value === 'symbol' ||
          typeof value === 'bigint' || typeof value === 'number' && !Number.isFinite(value)) {
        throw new TypeError('server response must contain JSON data');
      }
      return value;
    });
    const data = JSON.parse(encoded);
    if (!data || typeof data !== 'object' || Array.isArray(data) || Object.keys(data).length !== 1 ||
        !(Object.hasOwn(data, 'result') !== Object.hasOwn(data, 'error'))) throw new TypeError('server response must retain its result or error');
    const response = {id: nativeRequest.id, ...data};
    if (nativeRequest.jsonrpc === '2.0') response.jsonrpc = '2.0';
    if (Buffer.byteLength(JSON.stringify(response) + '\n', 'utf8') > maxMessageBytes) throw new Error('outbound JSONL frame exceeds the message limit');
    // Mark before I/O: an uncertain write is not permission to answer twice.
    answeredAnchors.add(anchor);
    return write(response, deadline, 'server response write');
  }
  function respondOwned(nativeRequest, response, deadline) {
    assertLive();
    const remaining = deadline - performance.now();
    if (!Number.isFinite(deadline) || remaining <= 0 || remaining > 0x7fffffff) return Promise.reject(new Error('proposal response deadline is invalid or exceeded'));
    const anchor = requestAnchor(nativeRequest);
    if (!anchor || !response || response.id !== nativeRequest.id || answeredAnchors.has(anchor)) return Promise.reject(new Error('proposal response is not available'));
    answeredAnchors.add(anchor);
    return write(response, deadline, 'proposal response write');
  }
  function proposalChannel(nativeRequest, current) { if (typeof current !== 'function') throw new TypeError('proposal current reader is required'); return frozen({
    subscribe(listener, suppliedAnchor, invalidate) {
      assertLive();
      const anchor = requestAnchor(nativeRequest);
      if (!anchor) throw new Error('proposal anchor is unavailable');
      if (typeof listener !== 'function' || requestAnchor(suppliedAnchor) !== anchor ||
          invalidate !== undefined && typeof invalidate !== 'function') {
        throw new Error('proposal anchor differs from request');
      }
      const start = journal.indexOf(anchor) + 1;
      const live = event => listener(event);
      const {threadId, turnId} = anchor.message.params;
      // A successful start/resume reply is not a settings notification.
      // Check these and conflicting RPC requests in the same ordered stream
      // without manufacturing a native event or consuming the owner's RPC.
      const check = record => {
        if (invalidate && invalidatesSourceRpc(record, threadId, turnId)) {
          try { invalidate(); } catch (error) { fail(error); }
        }
      };
      const stop = () => { listeners.delete(live); guards.delete(check); };
      listeners.add(live);
      guards.add(check);
      try {
        for (let i = start; i < journal.length; i++) {
          const record = journal[i], message = record.message;
          check(record);
          if (text(message.method) && !Object.hasOwn(message, 'id')) {
            live(frozen({connectionId, hostVersion, method: message.method, params: message.params}));
          }
        }
      } catch (error) { stop(); throw error; }
      return stop;
    },
    respond: (response, deadline) => respondOwned(nativeRequest, response, deadline),
    current(deadline) { assertLive(); if (!Number.isFinite(deadline) || performance.now() >= deadline) return Promise.reject(new Error('proposal current deadline exceeded')); return Promise.resolve(current(deadline)); },
  }); }
  function readWindow(threadId, turnId, maxAgeMs, terminalSequence) {
    const unknown = reason => frozen({state: 'unknown', reason, sourceReleaseAllowed: false});
    if (closed || broken) return unknown('native-connection-unavailable');
    const binding = threadModels.get(threadId);
    if (!binding || !journal.includes(binding.record) ||
        terminalSequence != null && binding.record.sequence >= terminalSequence)
      return unknown('thread-model-response-unavailable');
    // Both live and terminal samples start at the latest native binding.
    // The journal may retain the previous model or an unfinished old turn.
    const events = journal.filter(r => r.sequence > binding.record.sequence &&
      (terminalSequence == null || r.sequence < terminalSequence) &&
      text(r.message.method) && !Object.hasOwn(r.message, 'id'))
      .map(r => frozen({receivedAtMs: r.receivedAtMs, event: r.message}));
    const sample = observeContext({binding: {connectionId, threadId, hostVersion, model: binding.model},
      turnId, connected: true, maxAgeMs, events});
    if (sample.state === 'window-observed') {
      const starts = dispatchRecords(threadId, turnId);
      const terminal = terminalSequence == null ? null : journal[terminalSequence - journal[0].sequence];
      try {
        if (starts.length > 1) return unknown('ambiguous-source-dispatch');
        if (starts.length) sourceInterval(starts[0], terminalSequence ?? sequence + 1,
          {end: terminal?.message.params.turn});
      } catch { return unknown('source-changed-before-terminal'); }
    }
    if (terminalSequence != null && sample.state === 'window-observed') {
      // The live turn can still have an accurate usage report when a queued
      // correction, new goal or next-turn setting makes it unsafe to act on.
      let started = false, nextModel = binding.model;
      for (const {event} of events) {
        const {method, params} = event;
        if (params?.threadId !== threadId) continue;
        if (method === 'turn/started' && params.turn?.id === turnId) started = true;
        if (method === 'thread/settings/updated') nextModel = params.threadSettings?.model;
        const change = started && sourceChange(event);
        if (!change) continue;
        // observeContext already requires fresh usage after a steer, rebuild
        // or reroute belonging to this turn. A thread-wide change has no such
        // matching response boundary and needs separate reconciliation.
        if (params.turnId === turnId && (change === 'input' || change === 'turn')) continue;
        return unknown('source-changed-before-terminal');
      }
      if (!started || nextModel !== sample.conditions.model) return unknown('next-model-differs-from-sample');
    }
    return frozen(sample);
  }
  function context(threadId, turnId, maxAgeMs) {
    return readWindow(threadId, turnId, maxAgeMs);
  }
  // This is a historical response boundary. The live observation must
  // remain invalid after turn/completed, even for the same turn ID.
  function completedTurnContext(terminal, maxAgeMs) {
    const anchor = completedAnchor(terminal);
    completedTurnGuard(terminal, true)();
    const {threadId, turn} = anchor.message.params;
    return readWindow(threadId, turn.id, maxAgeMs, anchor.sequence);
  }
  // A resume may echo the last response usage without replaying a live turn.
  // Require the exact RPC receipts, a unique echo and an independently checked
  // previous boundary. Never manufacture turn/started or reset usage to zero.
  function restoredTurnBoundary(resume, after, prior, maxAgeMs) {
    assertLive();
    const threadId = resume?.thread?.id, binding = threadModels.get(threadId);
    const idle = journal.find(row => row.message.result === after);
    const count = value => Number.isSafeInteger(value) && value >= 0;
    if (!text(threadId) || !after || after.thread?.id !== threadId || after.thread.status?.type !== 'idle' ||
        binding?.method !== 'thread/resume' || binding.record.message.result !== resume ||
        !idle || idle.sequence <= binding.record.sequence || !count(maxAgeMs) || !maxAgeMs ||
        !text(prior?.sourceRef) || !text(prior.turnId) || prior.threadId !== threadId ||
        prior.hostVersion !== hostVersion || prior.model !== binding.model ||
        (after.thread.model != null && after.thread.model !== binding.model) ||
        !(prior.remainingTokens === null || count(prior.remainingTokens))) return null;
    // Watch the full request interval. A correction can precede the
    // resume reply. Only an echo *after* that reply can attest to usage.
    if (!count(binding.since) || !journal.length || journal[0].sequence > binding.since + 1) return null;
    let echo, goalCleared = false;
    for (const row of journal) {
      if (row.sequence <= binding.since || row === binding.record || row.sequence >= idle.sequence) continue;
      if (invalidatesSourceRpc(row, threadId)) return null;
      const {message} = row;
      if (message.params?.threadId !== threadId) continue;
      if (row.sequence < binding.record.sequence) {
        if (message.method === 'thread/status/changed' && message.params.status?.type === 'idle') continue;
        return null;
      }
      if (message.method === 'thread/tokenUsage/updated' && !echo) echo = row;
      else if (message.method === 'thread/goal/cleared' && !goalCleared) goalCleared = true;
      else if (message.method !== 'thread/status/changed' || message.params.status?.type !== 'idle') return null;
    }
    const params = echo?.message.params, usage = params?.tokenUsage;
    if (!usage || params.turnId !== prior.turnId || canonical(usage) !== canonical(prior.tokenUsage) ||
        !count(usage.modelContextWindow) || !usage.modelContextWindow || !count(usage.last?.totalTokens)) return null;
    const observedAtMs = echo.receivedAtMs, validUntilMs = observedAtMs + maxAgeMs, now = Date.now();
    if (!count(validUntilMs) || now < observedAtMs || now >= validUntilMs) return null;
    const guard = sourceGuardSince(idle, threadId, {watchBudget: true, receiving: true});
    guard();
    const conditions = {hostVersion, threadId, turnId: prior.turnId, model: binding.model};
    const observationId = createHash('sha256').update(canonical({connectionId, conditions,
      resume: binding.record.sequence, echo: echo.sequence, idle: idle.sequence,
      observedAtMs, goalCleared, prior})).digest('hex');
    return frozen({guard, sample: {state: 'window-observed', conditions, observationId,
      observedAtMs, validUntilMs, usageEvent: {method: echo.message.method, params},
      windowTokens: usage.modelContextWindow, remainingTokens: prior.remainingTokens,
      occupancy: usage.last.totalTokens, occupancyScope: 'last-response-boundary',
      reason: 'reconciled-resume-echo', goalCleared, integrity: 'unknown', sourceReleaseAllowed: false}});
  }
  async function replyContext(nativeRequest, deadline) {
    assertLive();
    const anchor = requestAnchor(nativeRequest), params = anchor?.message.params;
    if (!anchor || params?.tool !== CONTEXT_OBSERVATION_TOOL.name || params.namespace != null ||
        !text(params.threadId) || !text(params.turnId)) throw new Error('exact owned context request is required');
    const args = params.arguments;
    const valid = args && typeof args === 'object' && !Array.isArray(args) &&
      Object.keys(args).every(key => key === 'maxAgeMs') &&
      (!Object.hasOwn(args, 'maxAgeMs') || Number.isSafeInteger(args.maxAgeMs) && args.maxAgeMs > 0);
    const observation = valid ? context(params.threadId, params.turnId, args.maxAgeMs ?? 30000) :
      frozen({state: 'unknown', reason: 'invalid-context-arguments', sourceReleaseAllowed: false});
    const payload = frozen({schema: 'yiyuan-accord-native-context-reply/v1', observation,
      claimLimit: 'Current native-call signals only. No task text, authorization, semantic integrity, forecast, checkpoint change or transfer is supplied.'});
    const response = {id: nativeRequest.id, result: {success: Boolean(valid),
      contentItems: [{type: 'inputText', text: JSON.stringify(payload)}]}};
    if (nativeRequest.jsonrpc === '2.0') response.jsonrpc = '2.0';
    await respondOwned(nativeRequest, response, deadline);
    return payload;
  }
  function close() { if (closed) return; closed = true; input = Buffer.alloc(0); detach(); fail('owned connection is closed'); listeners.clear(); inbound.length = 0; journal.length = 0; journalBytes = 0; threadModels.clear(); for (const timer of [...timers]) stopTimer(timer); }
  const ownedReceiverGuard = liveGuard ? (...args) => liveGuard(receiverGuard(...args)) : receiverGuard;
  const ownedSourceGuard = liveGuard ? (...args) => liveGuard(sourceReceiptGuard(...args)) : sourceReceiptGuard;
  // Keep the native reader's identity when the transport is shallow-copied.
  Object.defineProperty(request, 'ownedReceiverGuard', {value: ownedReceiverGuard});
  Object.defineProperty(request, 'ownedSourceGuard', {value: ownedSourceGuard});
  Object.defineProperty(request, 'ownedSourceTurnState', {value: ownedSourceTurnState});
  return frozen({transport: frozen({connectionId, hostVersion, paginatedHistory: true, request, notify, waitTerminal,
      ownedReceiverGuard, ownedSourceGuard}),
    receiveRequest, receiveTurnActivity, watchActivity, targetTurnState, ownerRequestGuard: activeTurnGuard,
    receiverGuard: ownedReceiverGuard, proposalGuard,
    completedTurnGuard, completedTurnContext, restoredTurnBoundary, respondRequest,
    proposalChannel, context, replyContext, close});
}
// The owner supplies an already-connected standard WebSocket. Its implementation
// owns handshakes, fragmentation and network I/O; this bridge owns only JSON RPC
// message adaptation and its listeners. It never opens or closes the socket.
function createOwnedAppServerWebSocketConnection(options) {
  const socket = options?.socket;
  if (!socket || socket.readyState !== 1 || typeof socket.send !== 'function' ||
      typeof socket.addEventListener !== 'function' || typeof socket.removeEventListener !== 'function') {
    throw new TypeError('an already-open owned WebSocket is required');
  }
  const maxMessageBytes = positive(options.maxMessageBytes, DEFAULT_MESSAGE_BYTES);
  const maxBufferedBytes = positive(options.maxBufferedBytes, DEFAULT_JOURNAL_BYTES);
  const stdin = new EventEmitter(), stdout = new EventEmitter();
  let released = false;
  function detach() {
    socket.removeEventListener('message', onMessage);
    socket.removeEventListener('close', onClose);
    socket.removeEventListener('error', onError);
  }
  function stop(reason) {
    if (released) return;
    released = true; detach();
    stdin.emit('error', new Error(reason));
  }
  stdin.write = (bytes, done) => {
    if (released || socket.readyState !== 1) {
      stop('owned WebSocket is not open'); return done(new Error('owned WebSocket is not open'));
    }
    if (!Number.isSafeInteger(socket.bufferedAmount) || socket.bufferedAmount < 0 ||
        socket.bufferedAmount > maxBufferedBytes - bytes.length) {
      return done(new Error('owned WebSocket send buffer limit exceeded or unavailable'));
    }
    try { socket.send(bytes.toString('utf8')); done(); }
    catch (error) { stop('native WebSocket send failed'); done(error); }
  };
  const connection = ownedConnection({...options, stdin, stdout}, liveGuard);
  function onMessage(event) {
    if (released) return;
    if (typeof event.data !== 'string' || Buffer.byteLength(event.data, 'utf8') > maxMessageBytes) {
      stop('native WebSocket message is non-text or exceeds the message limit'); return;
    }
    let value;
    try { value = JSON.parse(event.data); } catch (_) { stop('invalid native WebSocket JSON message'); return; }
    stdout.emit('data', Buffer.from(JSON.stringify(value) + '\n', 'utf8'));
    if (stdout.listenerCount('data') === 0) { released = true; detach(); }
  }
  function onClose() { stop('native WebSocket closed'); }
  function onError() { stop('native WebSocket failed'); }
  socket.addEventListener('message', onMessage);
  socket.addEventListener('close', onClose);
  socket.addEventListener('error', onError);
  function liveGuard(check) {
    return (...args) => {
      if (!released && socket.readyState !== 1) stop('native WebSocket is not open');
      check(...args);
    };
  }
  return frozen({...connection,
    restoredTurnBoundary(...args) {
      if (!released && socket.readyState !== 1) stop('native WebSocket is not open');
      const boundary = connection.restoredTurnBoundary(...args);
      if (!boundary) return null;
      return frozen({...boundary, guard: liveGuard(boundary.guard)});
    },
    ownerRequestGuard(...args) { return liveGuard(connection.ownerRequestGuard(...args)); },
    completedTurnGuard(...args) { return liveGuard(connection.completedTurnGuard(...args)); },
    completedTurnContext(...args) {
      if (!released && socket.readyState !== 1) stop('native WebSocket is not open');
      return connection.completedTurnContext(...args);
    },
    context(...args) {
      if (!released && socket.readyState !== 1) stop('native WebSocket is not open');
      return connection.context(...args);
    },
    close() { if (!released) { released = true; detach(); } connection.close(); },
  });
}
module.exports = {createOwnedAppServerConnection, createOwnedAppServerWebSocketConnection, CONTEXT_OBSERVATION_TOOL};
