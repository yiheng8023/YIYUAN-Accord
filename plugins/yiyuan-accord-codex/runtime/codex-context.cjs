'use strict';

const {AsyncLocalStorage} = require('node:async_hooks');
const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const HEAD_BYTES = 64 * 1024;
const RECEIPT_PAGES = 32;
const TAIL_BYTES = 1024 * 1024;
const MAX_TAIL_BYTES = 16 * TAIL_BYTES;
// A receipt-located origin permits a separate cumulative source-verification
// budget. It is neither an anonymous history search nor model capacity.
const MAX_LONG_BYTES = 96 * TAIL_BYTES;
const MAX_RETAINED_BYTES = 32 * TAIL_BYTES;
function retainedRemainingBytes(cursor, end, opening) {
  // When the opening precedes a promoted anchor outside the header, reserve
  // both bounded reads. The model-facing forecast must use this same limit.
  const overhead = opening && cursor.anchorOffset > HEAD_BYTES ? 2 * HEAD_BYTES : 0;
  return MAX_RETAINED_BYTES - overhead - (end - cursor.anchorOffset);
}
function beyondRetainedRange(cursor, end = cursor.endOffset, permissionBaseline = null) {
  return retainedRemainingBytes(cursor, end, permissionBaseline) < 0;
}
const MAX_NATIVE_MEDIA_BYTES = 8 * 1024 * 1024; // Existing native-input/receipt byte budget.
// 多页续绑上限：保留页之后最多 16 个物理页，累计校验字节不超过 256 MiB；
// 单页仍受 MAX_LONG_BYTES 约束，页边界逐页校验，不做一次性全跨度读取。
const MAX_ROLLOUT_PAGES = 16;
const MAX_ROLLOUT_CHAIN_BYTES = 256 * TAIL_BYTES;
// A previously sealed live page can exceed the cold chain budget. Only
// rehashing contiguous, already checked bytes can use this allowance.
const MAX_LIVE_PREFIX_BYTES = 1024 * TAIL_BYTES;
const MAX_STEP_BYTES = 64 * TAIL_BYTES;
const MAX_ADOPTED_PAGE_ROWS = 250000;
const MAX_OPENING_ROWS = 20;
const MAX_INPUT_SIGNALS = 16384, MAX_INPUT_CONTROLS = 2048;
const MAX_UNANSWERED_EFFECT_CALLS = 64;
const MAX_RETAINED_EFFECT_CALL_BYTES = 128 * 1024;
const EFFECT_REVIEW_OVER_LIMIT = 'native-adopted-effect-review-over-limit';
const ADOPTABLE_PROOF_SCHEMA = 'yiyuan-accord-adopted-chain-proof/v1';
const MAX_ROLLOUT_DATE_SPAN = 14;
// 整条链遍历日期目录时共享的目录条目预算。
const MAX_ROLLOUT_DIRECTORY_ENTRIES = 50000;
// 多页累计实际读取量，含提交重验。单跳不设累计上限。
const ioMeter = new AsyncLocalStorage();
const nextFrame = () => new Promise(resolve => setImmediate(resolve));
const UUID = '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}';
const AGENT_THREAD = new RegExp(`^${UUID}$`);
const AGENT_COMPLETION = new RegExp(`^subagent-completed-${UUID}$`);
const ROLLOUT_NAME = new RegExp(
  `^rollout-(\\d{4})-(\\d{2})-(\\d{2})T\\d{2}-\\d{2}-\\d{2}-(${UUID})(?:_(${UUID}))?\\.jsonl$`,
  'i',
);
const CURRENT_HOST_FIELDS = ['threadId', 'turnId', 'model', 'hostVersion', 'sourceRef'];
const NATIVE_INTERRUPTION_EVENTS = new Set(['task_interrupted', 'turn_aborted', 'task_cancelled', 'shutdown_complete']);

function text(value) {
  return typeof value === 'string' && value.length > 0;
}

function boundedText(value, limit) {
  return text(value) && value.trim().length > 0 && value.length <= limit &&
    !/[\u0000-\u001f\u007f]/u.test(value);
}

function effectCallBytes(call) {
  // Reserve the complete paired descriptor, including room for its reply.
  return Buffer.byteLength(JSON.stringify({...call, replyOffset: Number.MAX_SAFE_INTEGER,
    replySha256: '0'.repeat(64)})) + 1;
}

function currentHost(binding, options) {
  if (!Object.prototype.hasOwnProperty.call(options, 'currentHost')) {
    return {host: null, reason: null};
  }
  const host = options.currentHost;
  if (!host || typeof host !== 'object' || Array.isArray(host) ||
      Object.keys(host).length !== CURRENT_HOST_FIELDS.length ||
      !CURRENT_HOST_FIELDS.every((key) => Object.prototype.hasOwnProperty.call(host, key)) ||
      !boundedText(host.threadId, 200) || !boundedText(host.turnId, 200) ||
      !boundedText(host.model, 200) || !boundedText(host.hostVersion, 100) ||
      !boundedText(host.sourceRef, 2048)) {
    return {host: null, reason: 'current-host-fields-invalid'};
  }
  if (host.threadId !== binding.sessionId) return {host: null, reason: 'current-host-thread-mismatch'};
  if (host.turnId !== binding.turnId) return {host: null, reason: 'current-host-turn-mismatch'};
  if (host.model !== binding.model) return {host: null, reason: 'current-host-model-mismatch'};
  return {host, reason: null};
}

function integer(value) {
  return Number.isSafeInteger(value) && value >= 0;
}

function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value && typeof value === 'object') {
    return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${canonical(value[key])}`).join(',')}}`;
  }
  return JSON.stringify(value);
}

function sha256(content) {
  return crypto.createHash('sha256').update(content).digest('hex');
}

function sha(value) {
  return sha256(canonical(value));
}

// 分块按换行拆行，长页拆分期间定期检查取消与期限并让出事件循环。
async function completeLinesYielding(buffer, baseOffset, dropLeadingPartial, recover) {
  let start = 0;
  if (dropLeadingPartial) {
    const newline = buffer.indexOf(0x0a);
    if (newline === -1) return [];
    start = newline + 1;
  }
  const rows = [];
  let count = 0;
  while (start < buffer.length) {
    if (recover && (count & 1023) === 0) {
      recover();
      if (count > 0) {
        await nextFrame();
        recover();
      }
    }
    const newline = buffer.indexOf(0x0a, start);
    if (newline === -1) break;
    let end = newline;
    if (end > start && buffer[end - 1] === 0x0d) end--;
    if (end > start) rows.push({offset: baseOffset + start, bytes: buffer.subarray(start, end)});
    start = newline + 1;
    count++;
  }
  recover?.();
  return rows;
}

// 分片计算缓冲区的 SHA-256，防止大页连续哈希阻塞取消信号与期限检查。
async function sha256Yielding(buffer, recover) {
  const hash = crypto.createHash('sha256');
  for (let offset = 0; offset < buffer.length; offset += TAIL_BYTES) {
    recover?.();
    hash.update(buffer.subarray(offset, Math.min(buffer.length, offset + TAIL_BYTES)));
    if (offset + TAIL_BYTES < buffer.length) {
      await nextFrame();
      recover?.();
    }
  }
  recover?.();
  return hash.digest('hex');
}

function empty(reason) {
  return {
    state: 'unknown', reason, conditions: null,
    lastResponseTokens: null, lastResponseScope: null,
    cumulativeTokens: null, cumulativeScope: null,
    windowTokens: null, observedAtMs: null, validUntilMs: null,
    observationId: null, sourceRef: null, recordedHostVersion: null, hostSourceRef: null,
  };
}

function samePath(left, right) {
  const a = path.resolve(left);
  const b = path.resolve(right);
  return process.platform === 'win32' ? a.toLowerCase() === b.toLowerCase() : a === b;
}

function realPath(file) {
  // Native Windows Hooks may supply the extended-length path namespace.
  return process.platform === 'win32' ? fs.realpathSync.native(file) : fs.realpathSync(file);
}

function statIdentity(stat) {
  return {
    dev: stat.dev.toString(), ino: stat.ino.toString(), size: stat.size.toString(),
    mtimeNs: stat.mtimeNs.toString(), ctimeNs: stat.ctimeNs.toString(), mode: stat.mode.toString(),
  };
}

function chargeRead(length) {
  const meter = ioMeter.getStore();
  if (!meter) return;
  if (meter.used + length > meter.limit) throw new Error('native-adopted-chain-limit-exceeded');
  meter.used += length;
}

function readSlice(fd, position, length, chunkBytes = length) {
  chargeRead(length);
  const buffer = Buffer.alloc(length);
  for (let offset = 0; offset < length; offset += chunkBytes) {
    const bytes = Math.min(chunkBytes, length - offset);
    if (fs.readSync(fd, buffer, offset, bytes, position + offset) !== bytes) throw new Error('transcript-short-read');
  }
  return buffer;
}

// 分块读取并在块间让出事件循环、检查取消与期限；每块读前按真实读取量计费，并按换行数流式限制行数，超限即停读。
async function readSliceYielding(fd, position, length, recover, rowLimit = null, destination = null,
    rowError = 'native-adopted-successor-inputs-incomplete') {
  if (!integer(position) || position < 0 || !integer(length) || length < 0 || length > MAX_LONG_BYTES) {
    throw new Error('native-adopted-successor-inputs-incomplete');
  }
  const buffer = destination ?? Buffer.alloc(length);
  let rows = 0;
  for (let offset = 0; offset < length; offset += TAIL_BYTES) {
    const bytes = Math.min(TAIL_BYTES, length - offset);
    chargeRead(bytes);
    if (fs.readSync(fd, buffer, offset, bytes, position + offset) !== bytes) throw new Error('transcript-short-read');
    if (rowLimit !== null) {
      const chunk = buffer.subarray(offset, offset + bytes);
      for (let at = chunk.indexOf(0x0a); at !== -1; at = chunk.indexOf(0x0a, at + 1)) {
        if (++rows > rowLimit) throw new Error(rowError);
      }
    }
    recover?.();
    await nextFrame();
    recover?.();
  }
  return buffer;
}

function completeLines(buffer, baseOffset, dropLeadingPartial) {
  let start = 0;
  if (dropLeadingPartial) {
    const newline = buffer.indexOf(0x0a);
    if (newline === -1) return [];
    start = newline + 1;
  }
  const rows = [];
  while (start < buffer.length) {
    const newline = buffer.indexOf(0x0a, start);
    if (newline === -1) break;
    let end = newline;
    if (end > start && buffer[end - 1] === 0x0d) end--;
    if (end > start) rows.push({offset: baseOffset + start, bytes: buffer.subarray(start, end)});
    start = newline + 1;
  }
  return rows;
}

function hasUnterminatedRecord(buffer) {
  const lastNewline = buffer.lastIndexOf(0x0a);
  return buffer.subarray(lastNewline + 1).toString('utf8').trim().length > 0;
}

function parseRow(row) {
  try {
    return JSON.parse(row.bytes.toString('utf8'));
  } catch (_) {
    return null;
  }
}

function defaultSessionsRoot() {
  const codexHome = text(process.env.CODEX_HOME) ? process.env.CODEX_HOME : path.join(os.homedir(), '.codex');
  return path.join(codexHome, 'sessions');
}

function wrappedImage(content) {
  if (!Array.isArray(content) || content.length < 4 || (content.length - 1) % 3 ||
      content[0]?.type !== 'input_text' || typeof content[0].text !== 'string') return false;
  for (let index = 1; index < content.length; index += 3) {
    if (content[index]?.type !== 'input_text' || typeof content[index].text !== 'string' ||
        !/^<image name=\[Image #[1-9]\d*\] path="[^"\u0000-\u001f]+">$/u.test(content[index].text) ||
        content[index + 1]?.type !== 'input_image' || content[index + 2]?.type !== 'input_text' ||
        content[index + 2].text !== '</image>') return false;
  }
  return true;
}

// Source shape only: host ambient metadata grants no human authority. A user
// typing the same wrapper text does not qualify for this narrow capture gap.
const PAGE_SELECTION_PART = 'additional_content.codex_apps_selected_page_part_';

function claimedPageSelection(payload) {
  const kinds = payload?.internal_chat_message_metadata_passthrough?.content_item_kinds;
  return (Array.isArray(kinds) ? kinds : [kinds])
    .some(kind => typeof kind === 'string' && kind.startsWith(PAGE_SELECTION_PART));
}

function isNonHookHostAttribution(attribution) {
  if (!Array.isArray(attribution) || attribution.length !== 1 ||
      !producerKeys(attribution[0], ['provenance']) ||
      canonical(attribution[0]?.provenance) !== canonical({type: 'harness', hook: false})) return false;
  return true;
}

function isHookHostAttribution(attribution) {
  if (!Array.isArray(attribution) || attribution.length !== 1 || !producerKeys(attribution[0], ['provenance']) ||
      canonical(attribution[0]?.provenance) !== canonical({type: 'harness', hook: true})) return false;
  return true;
}

function typedAmbient(line, turnId, activeContextAt) {
  const payload = line?.type === 'response_item' ? line.payload : null;
  const metadata = payload?.internal_chat_message_metadata_passthrough;
  if (metadata?.turn_id !== turnId || !Array.isArray(metadata.content_item_kinds) ||
      metadata.content_item_kinds.length !== 1) return false;
  const kind = metadata.content_item_kinds[0];
  if (kind === 'additional_content.codex_apps_open_page') return true;
  const content = payload?.content, attribution = metadata.content_item_metadata;
  const singlePartSelection = kind === PAGE_SELECTION_PART + '1_of_1';
  if (kind === 'environments.environment_context' || singlePartSelection) {
    if (Object.keys(payload).sort().join(',') !== 'content,id,internal_chat_message_metadata_passthrough,role,type' ||
        payload.type !== 'message' || payload.role !== 'user' || !boundedText(payload.id, 200) ||
        Object.keys(metadata).sort().join(',') !== 'content_item_kinds,content_item_metadata,create_time,turn_id' ||
        !Number.isFinite(metadata.create_time) || !isNonHookHostAttribution(attribution) ||
        !Array.isArray(content) || content.length !== 1 || content[0]?.type !== 'input_text' ||
        Object.keys(content[0]).sort().join(',') !== 'text,type' || !goalUtf8Text(content[0].text)) return false;
    const value = content[0].text;
    // Recognize only the observed empty snapshot and retain it for review.
    if (singlePartSelection) {
      const at = rolloutUtcTime(line.timestamp);
      return producerKeys(line, ['ordinal', 'payload', 'timestamp', 'type']) &&
        integer(line.ordinal) && line.ordinal >= 0 && activeContextAt !== null && at !== null && at >= activeContextAt &&
        metadata.create_time >= 0 && value ===
        '<external_codex_apps_selected_page_part_1_of_1>Companion Page snapshot part 1 of 1:\n' +
        '{"page_id":null,"document_view":null}</external_codex_apps_selected_page_part_1_of_1>';
    }
    const opening = '<environment_context>', closing = '</environment_context>';
    if (!value.startsWith(opening) || !value.endsWith(closing)) return false;
    const body = value.slice(opening.length, -closing.length);
    return Boolean(body.trim()) && !/<\/?environment_context\b/u.test(body);
  }
  if (kind !== 'additional_content.browser_tabs' ||
      payload.type !== 'message' || payload.role !== 'user' || !Array.isArray(content) || content.length !== 1 ||
      content[0]?.type !== 'input_text' || typeof content[0].text !== 'string' ||
      Object.keys(content[0]).sort().join(',') !== 'text,type' ||
      !Array.isArray(attribution) || attribution.length !== 1 ||
      canonical(attribution[0]?.provenance) !== canonical({type: 'harness', hook: false})) return false;
  const opening = '<external_browser_tabs>\n', closing = '\n</external_browser_tabs>';
  const value = content[0].text;
  return value.startsWith(opening) && value.endsWith(closing) &&
    browserContextText(value.slice(opening.length, -closing.length));
}

function browserContextText(value) {
  const opening = '<in-app-browser-context source="ambient-ui-state">\n', closing = '\n</in-app-browser-context>';
  if (!value.startsWith(opening) || !value.endsWith(closing)) return false;
  const body = value.slice(opening.length, -closing.length);
  return Boolean(body.trim()) && !/<\/?(?:external_browser_tabs|in-app-browser-context)\b/u.test(body);
}

function claimsBrowserContext(line) {
  const p = line.payload;
  if (!p) return false;
  const marked = line.metadata?.additional_context_tool_output === true;
  if (!marked && (line.type !== 'response_item' || p.type !== 'function_call_output' || Object.hasOwn(p, 'call_id'))) return false;
  return p.namespace === 'agent' && p.name === 'browser_tabs' ||
    typeof p.output === 'string' && p.output.startsWith('\n<in-app-browser-context');
}

function nativeBrowserContext(line, turnId) {
  const p = line.payload, meta = p.internal_chat_message_metadata_passthrough, source = line.metadata;
  return line.type === 'response_item' && p.type === 'function_call_output' &&
    p.namespace === 'agent' && p.name === 'browser_tabs' &&
    producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload', 'metadata']) &&
    producerKeys(p, ['type', 'id', 'namespace', 'name', 'output', 'internal_chat_message_metadata_passthrough']) &&
    validHostMetadata(source, ['additional_context_tool_output', 'fallback_token_limit_override'], false) &&
    source.additional_context_tool_output === true &&
    (!Object.hasOwn(source, 'fallback_token_limit_override') ||
      integer(source.fallback_token_limit_override) && source.fallback_token_limit_override > 0) &&
    producerKeys(meta, ['turn_id', 'create_time']) && meta.turn_id === turnId &&
    Number.isFinite(meta.create_time) && meta.create_time > 0 &&
    boundedText(p.id, 200) && new RegExp('^fco_' + UUID + '$', 'u').test(p.id) &&
    typeof p.output === 'string' && Buffer.byteLength(p.output, 'utf8') <= MAX_NATIVE_MEDIA_BYTES &&
    goalUtf8Text(p.output) && p.output.startsWith('\n') && p.output.endsWith('\n') &&
    browserContextText(p.output.slice(1, -1));
}

// The directory pointer confirms the ambient record's identity. Its digest is a
// host reference; the caller still verifies the underlying transcript bytes.
function advanceBrowserContext(pending, line, turnId, contextAt) {
  const at = rolloutUtcTime(line.timestamp);
  if (contextAt === null || !at || at < contextAt || !integer(line.ordinal)) return false;
  if (!pending) return nativeBrowserContext(line, turnId) && {at, ordinal: line.ordinal, id: line.payload.id};
  if (at < pending.at || line.ordinal !== pending.ordinal + 1) return false;
  if (producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) && directoryDelta(line) &&
      line.payload.state.additional_context?.browser_tabs?.[1] === pending.id) return true;
  return !pending.clock && hostInstructionMessage(line, turnId, ['additional_content.codex_apps_client_time_context'], true) &&
    {...pending, at, ordinal: line.ordinal, clock: true};
}

// Runtime context is a source classification, never human authorization or a
// disposition of its continuation/budget/update meaning. Keep every raw record.
// requires-review names caller interpretation duty, not a new stop/clear state.
function goalRuntimeContext(payload, turnId) {
  const metadata = payload?.internal_chat_message_metadata_passthrough;
  const content = payload?.content, kinds = metadata?.content_item_kinds;
  const attribution = metadata?.content_item_metadata;
  if (payload?.type !== 'message' || payload.role !== 'user' || metadata?.turn_id !== turnId ||
      !Array.isArray(content) || content.length !== 1 || content[0]?.type !== 'input_text' ||
      typeof content[0].text !== 'string' || !Array.isArray(kinds) || kinds.length !== 1 ||
      kinds[0] !== 'goal.internal_context' || !Array.isArray(attribution) || attribution.length !== 1 ||
      canonical(attribution[0]?.provenance) !== canonical({type: 'harness', hook: false})) return false;
  const opening = '<codex_internal_context source="goal">', closing = '</codex_internal_context>';
  const value = content[0].text;
  if (!value.startsWith(opening) || !value.endsWith(closing)) return false;
  const body = value.slice(opening.length, -closing.length);
  return Boolean(body.trim()) && !/<\/?codex_internal_context\b/u.test(body);
}

const GOAL_STATUSES = ['active', 'paused', 'blocked', 'usageLimited', 'budgetLimited', 'complete'];

// Match the observed producer shape. Extra keys can carry control semantics.
function producerKeys(value, required, optional = []) {
  return value !== null && typeof value === 'object' && !Array.isArray(value) &&
    required.every(key => Object.hasOwn(value, key)) &&
    Object.keys(value).every(key => required.includes(key) || optional.includes(key));
}

// Rust producer Strings are valid UTF-8. JSON.parse can additionally create
// lone UTF-16 surrogates; do not silently replace those with U+FFFD in hashes
// or complete-objective evidence. This check changes no source text.
function goalUtf8Text(value) {
  return typeof value === 'string' && Buffer.from(value, 'utf8').toString('utf8') === value;
}

// Pinned UserGoalUpdate producer grammar, distinct from runtime steering and
// Hook input. The trusted rollout/thread, annotation, provenance, order, time
// and exact expression are checked together; an inject-ID prefix proves none
// of these alone. Keep its context ID distinct from the execution turn.
function userGoalControl(line, binding, turnId, contextAt) {
  const p = line?.payload, m = p?.internal_chat_message_metadata_passthrough;
  const kinds = m?.content_item_kinds, content = p?.content, attribution = m?.content_item_metadata;
  // record_user_goal_update builds fresh default host metadata and a fresh
  // contextual Message. The formatter sets these optional message fields to
  // None; only a neutral null is accepted if an older envelope includes them.
  // Goal stamping may supply creation time and rollout may supply ordinal.
  if (!producerKeys(line, ['type', 'payload', 'timestamp', 'metadata'], ['ordinal']) ||
      typeof line.timestamp !== 'string' ||
      Object.hasOwn(line, 'ordinal') && !integer(line.ordinal) ||
      !producerKeys(line.metadata, ['client_authored', 'user_input_order']) ||
      !producerKeys(p, ['type', 'role', 'id', 'content', 'internal_chat_message_metadata_passthrough'],
        ['status', 'encrypted_content', 'phase']) ||
      ['status', 'encrypted_content', 'phase'].some(key => Object.hasOwn(p, key) && p[key] !== null) ||
      !producerKeys(m, ['turn_id', 'content_item_kinds', 'content_item_metadata'], ['create_time']) ||
      Object.hasOwn(m, 'create_time') && (typeof m.create_time !== 'number' || !Number.isFinite(m.create_time) || m.create_time < 0)) return null;
  if (line?.type !== 'response_item' || p?.type !== 'message' || p.role !== 'user' ||
      !boundedText(p.id, 200) || !goalUtf8Text(p.id) || line.metadata?.client_authored !== false ||
      !Array.isArray(kinds) || kinds.length !== 1 || !['user.goal', 'user.goal.omitted'].includes(kinds[0]) ||
      !Array.isArray(content) || content.length !== 1 || content[0]?.type !== 'input_text' ||
      !producerKeys(content[0], ['type', 'text']) ||
      typeof content[0].text !== 'string' || !Array.isArray(attribution) ||
      attribution.length !== 1 ||
      !producerKeys(attribution[0], ['provenance']) ||
      canonical(attribution[0]?.provenance) !== canonical({type: 'harness', hook: false}) ||
      !integer(line.metadata.user_input_order) || !boundedText(m.turn_id, 200) || !goalUtf8Text(m.turn_id) ||
      m.turn_id !== turnId && !/^auto-compact-(?:0|[1-9]\d*)$/u.test(m.turn_id) ||
      !integer(contextAt) || !integer(Date.parse(line.timestamp)) || Date.parse(line.timestamp) < contextAt) return null;
  for (const object of [line, p, m, line.metadata]) {
    for (const key of ['thread_id', 'threadId', 'session_id'])
      if (Object.hasOwn(object, key) && object[key] !== binding.sessionId) return null;
  }
  for (const object of [line, p, line.metadata])
    for (const key of ['turn_id', 'turnId'])
      if (Object.hasOwn(object, key) && object[key] !== turnId) return null;
  const value = content[0].text;
  const opening = '<codex_internal_context source="user_goal">\n', closing = '</codex_internal_context>';
  if (!value.startsWith(opening) || !value.endsWith(closing)) return null;
  let body = value.slice(opening.length, -closing.length), objective = null, status = null;
  const omitted = kinds[0] === 'user.goal.omitted';
  if (body === 'User cleared the goal.\n') return omitted ? null :
    {operation: 'clear', objectiveEvidence: 'not-supplied', sourceContextId: m.turn_id, userInputOrder: line.metadata.user_input_order};
  if (body.startsWith('User set the goal: ')) {
    const end = body.indexOf('\n');
    if (end < 0) return null;
    const encoded = body.slice('User set the goal: '.length, end);
    if (omitted) {
      if (encoded !== '[objective omitted; exceeds the evidence limit].') return null;
    } else {
      try { objective = JSON.parse(encoded); } catch (_) { return null; }
      if (!goalUtf8Text(objective) || JSON.stringify(objective) !== encoded || Buffer.byteLength(encoded) > 700) return null;
    }
    body = body.slice(end + 1);
  } else if (omitted) return null;
  if (body) {
    const match = /^User set goal status: "(active|paused|blocked|usageLimited|budgetLimited|complete)"\.\n$/u.exec(body);
    if (!match) return null;
    status = match[1];
  }
  if (objective === null && !omitted && status === null) return null;
  return {operation: 'set', objectiveEvidence: omitted ? 'omitted' : objective === null ? 'not-supplied' : 'complete',
    ...(status === null ? {} : {status}), sourceContextId: m.turn_id, userInputOrder: line.metadata.user_input_order};
}

// Protocol ThreadGoalUpdatedEvent is a snapshot, including automatic/budget
// changes. No user origin or instruction/event mutation association is inferred.
// No rollout cleared event is defined by the pinned protocol: keep it unknown.
function goalStateObservation(line, binding, turnId, contextAt) {
  const p = line?.payload, g = p?.goal;
  if (!producerKeys(line, ['type', 'payload', 'timestamp'], ['ordinal']) ||
      typeof line.timestamp !== 'string' ||
      Object.hasOwn(line, 'ordinal') && !integer(line.ordinal) ||
      line?.type !== 'event_msg' || p?.type !== 'thread_goal_updated' ||
      !['goal,threadId,type', 'goal,threadId,turnId,type'].includes(Object.keys(p).sort().join(',')) ||
      p.threadId !== binding.sessionId || Object.hasOwn(p, 'turnId') && p.turnId !== turnId ||
      !g || typeof g !== 'object' || Array.isArray(g) ||
      !['createdAt,objective,status,threadId,timeUsedSeconds,tokensUsed,updatedAt',
        'createdAt,objective,status,threadId,timeUsedSeconds,tokenBudget,tokensUsed,updatedAt'].includes(Object.keys(g).sort().join(',')) ||
      g.threadId !== binding.sessionId || !goalUtf8Text(g.objective) || !g.objective.length ||
      [...g.objective].length > 4000 || !GOAL_STATUSES.includes(g.status) ||
      !['createdAt', 'updatedAt', 'tokensUsed', 'timeUsedSeconds'].every(key => integer(g[key])) ||
      Object.hasOwn(g, 'tokenBudget') && g.tokenBudget !== null && !integer(g.tokenBudget) ||
      !integer(contextAt) || !integer(Date.parse(line.timestamp)) || Date.parse(line.timestamp) < contextAt) return null;
  return {status: g.status, userOrigin: 'unproven', instructionAssociation: 'unproven', objectiveEvidence: 'state-snapshot-only'};
}

function goalSourceControl(line, binding, turnId, contextAt) {
  return userGoalControl(line, binding, turnId, contextAt) || goalStateObservation(line, binding, turnId, contextAt);
}

// Resolve only an already captured input, not a global host flattening rule.
// A candidate text projection must match the bound Hook/source hash exactly.
function multipartText(payload, binding, expectedHash) {
  const content = payload?.content, metadata = payload?.internal_chat_message_metadata_passthrough;
  if (payload?.type !== 'message' || payload.role !== 'user' ||
      !Array.isArray(content) || content.length < 2 ||
      !content.every(item => item?.type === 'input_text' && typeof item.text === 'string') ||
      metadata?.turn_id !== binding?.turnId || !Array.isArray(metadata?.content_item_kinds) ||
      metadata.content_item_kinds.length !== content.length ||
      !metadata.content_item_kinds.every(kind => kind === 'user.text') ||
      !/^[a-f0-9]{64}$/.test(expectedHash || '')) return null;
  const parts = content.map(item => item.text);
  for (const separator of ['', '\n']) {
    const prompt = parts.join(separator);
    if (sha256(prompt) === expectedHash) return {prompt};
  }
  return null;
}

function inputHash(line, binding, expectedHash) {
  const payload = line?.type === 'response_item' ? line.payload : null;
  const content = payload?.content;
  if (multipartText(payload, binding, expectedHash)) return expectedHash;
  if (payload?.type === 'message' && payload.role === 'user' && wrappedImage(content)) {
    return sha256(content[0].text);
  }
  return payload?.type === 'message' && payload.role === 'user' &&
    Array.isArray(content) && content.some(item => item?.type === 'input_text') &&
    content.filter(item => item?.type === 'input_text').every(item => typeof item.text === 'string')
    ? sha256(content.filter(item => item?.type === 'input_text')
      .map(item => item.text).join('\n')) : null;
}

function pngData(value) {
  const prefix = 'data:image/png;base64,';
  if (typeof value !== 'string' || !value.startsWith(prefix)) return null;
  const encoded = value.slice(prefix.length);
  if (!encoded || encoded.length % 4 || encoded.length > Math.ceil(MAX_NATIVE_MEDIA_BYTES / 3) * 4 ||
      !/^[A-Za-z0-9+/]+={0,2}$/u.test(encoded)) return null;
  const bytes = Buffer.from(encoded, 'base64');
  if (bytes.length > MAX_NATIVE_MEDIA_BYTES || bytes.length < 8 || bytes.toString('base64') !== encoded ||
      !bytes.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]))) return null;
  // Verify the encoding, MIME signature and byte identity, not pixels/meaning.
  // The native image consumer owns PNG decoding; no custom PNG parser here.
  return {data: encoded, mimeType: 'image/png', bytes: bytes.length,
    sha256: sha256(bytes)};
}

function textDescriptor(value, partIndex) {
  // Pages count code points. Avoid materializing a character array for
  // every large original on a read that only needs its locator.
  let textChars = 0;
  for (const _ of value) textChars++;
  return {partIndex, type: 'text', textChars, sha256: sha256(value)};
}

function contentEvidence(payload, binding, expectedHash) {
  const content = payload?.content;
  const singleText = Array.isArray(content) && content.length === 1 &&
    content[0]?.type === 'input_text' && typeof content[0].text === 'string';
  const multiText = multipartText(payload, binding, expectedHash);
  if (payload?.type !== 'message' || !singleText && !multiText && !wrappedImage(content)) return {supported: false, parts: []};
  const parts = [];
  let mediaBytes = 0;
  for (let partIndex = 0; partIndex < content.length; partIndex++) {
    const item = content[partIndex];
    if (item.type === 'input_text') parts.push(textDescriptor(item.text, partIndex));
    else {
      const image = pngData(item.image_url);
      if (!image || (mediaBytes += image.bytes) > MAX_NATIVE_MEDIA_BYTES) return {supported: false, parts};
      const {data, ...description} = image;
      parts.push({partIndex, type: 'image', ...description, encodingScope: 'strict-base64-png-signature'});
    }
  }
  return {supported: true, parts, prompt: multiText ? multiText.prompt : content[0].text};
}

function sourcePart(payload, record, descriptor, controlText = null) {
  const item = controlText === null ? payload.content[descriptor.partIndex] : {text: controlText};
  return descriptor.type === 'text' ? {...descriptor, text: item.text, record}
    : {...descriptor, image: {type: 'image', mimeType: 'image/png', data: pngData(item.image_url).data}, record};
}

function completedCompaction(line, sessionId, turnId) {
  const payload = line?.type === 'event_msg' ? line.payload : null;
  return payload?.type === 'item_completed' && payload.thread_id === sessionId &&
    payload.turn_id === turnId && payload.item?.type === 'ContextCompaction' &&
    boundedText(payload.item.id, 200);
}

function rebuildReceiptMatches(data, session, turn) {
  const receipt = data?.latest_token_usage_record;
  return receipt?.thread_id === session && receipt.turn_id === turn &&
    data.resume_metadata?.last_started_turn_id === turn &&
    boundedText(data.compaction_response_id, 256) && receipt.response_id === data.compaction_response_id;
}

// Desktop can publish the rebuilt token sample before closing its compaction
// item. Only this ordered, same-turn native sequence can retain that sample.
function rebuiltSampleOffset(rows, endIndex, binding, completion, origin = 0) {
  let i = endIndex;
  const previous = () => i > 0 ? parseRow(rows[--i]) : null;
  const usage = previous();
  if (usage?.type !== 'event_msg' || usage.payload?.type !== 'token_count') return null;
  let context = previous();
  if (context?.type === 'event_msg' && context.payload?.type === 'thread_settings_applied') context = previous();
  if (context?.type !== 'turn_context' || context.payload?.turn_id !== binding.turnId ||
      context.payload.model !== binding.model || !text(context.payload.cwd) ||
      !samePath(context.payload.cwd, binding.cwd)) return null;
  if (i === 0) return 'prefix-missing';
  let marker = previous();
  if (marker?.type === 'world_state') {
    if (i === 0) return 'prefix-missing';
    marker = previous();
  }
  if (marker?.type !== 'compacted') {
    return rows[i].offset < origin && !text(marker?.type) ? 'prefix-missing' : null;
  }
  if (!rebuildReceiptMatches(marker.payload, binding.sessionId, binding.turnId)) {
    return rows[i].offset < origin ? 'prefix-missing' : null;
  }
  if (!completion) return rows[i].offset;
  const times = [completion.payload.started_at_ms, Date.parse(marker.timestamp), Date.parse(context.timestamp),
    Date.parse(usage.timestamp), completion.payload.completed_at_ms, Date.parse(completion.timestamp)];
  return times.every((time, index) => integer(time) && (!index || time >= times[index - 1])) ? rows[i].offset : null;
}

function contextTailReady(rows, binding) {
  // A repeated context (or start) for this turn cannot close an earlier
  // UserMessage. Include the whole turn, up to the anonymous read limit.
  let found = false;
  for (let i = rows.length - 1; i >= 0; i--) {
    const line = parseRow(rows[i]);
    if (line?.type !== 'turn_context') continue;
    if (line.payload?.turn_id === binding.turnId) found = true;
    else if (found && text(line.payload?.turn_id)) return true;
  }
  return false;
}

// A delayed call can still match its old Hook receipt. Require the latest
// complete native root context with no later start, termination or reroute.
function latestRootContext(bytes, offset, binding) {
  if (!binding || bytes.at(-1) !== 10) return false;
  for (const row of completeLines(bytes, offset, offset > 0).reverse()) {
    const line = parseRow(row), p = line?.payload;
    if (!line || !p) return false;
    if (line.type === 'turn_context') return p.turn_id === binding.turnId && p.model === binding.model &&
      text(p.cwd) && samePath(p.cwd, binding.cwd) && executionIdsMatch(p, binding.sessionId, binding.turnId, binding.turnId);
    if (line.type === 'event_msg' && (NATIVE_INTERRUPTION_EVENTS.has(p.type) ||
        ['task_started', 'task_complete', 'model_rerouted'].includes(p.type))) return false;
  }
  return null;
}

function boundedTail(fd, size, inspect) {
  let bytes = Buffer.alloc(0);
  for (let span = TAIL_BYTES; ; span = Math.min(2 * span, MAX_TAIL_BYTES)) {
    const offset = Math.max(0, size - span);
    const prefix = readSlice(fd, offset, size - offset - bytes.length, TAIL_BYTES);
    bytes = bytes.length ? Buffer.concat([prefix, bytes]) : prefix;
    const result = inspect(bytes, offset);
    if (result !== null || offset === 0 || span === MAX_TAIL_BYTES) return {bytes, offset, result};
  }
}

// Typed directory merge patches are source evidence, never permission or invocation.
const instructionDigest = value => typeof value === 'string' && /^[a-f0-9]{40}$/u.test(value);

function directoryDelta(line, retry = false, namespaces = false) {
  const p = line?.payload, state = p?.state;
  const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
  if (line?.type !== 'world_state' || !object(p) || p.full !== false ||
      Object.keys(p).sort().join(',') !== 'full,state' || !object(state) || !Object.keys(state).length) return false;
  const natural = value => Number.isSafeInteger(value) && value >= 0;
  const fields = (value, validators) => object(value) && Object.keys(value).length > 0 &&
    Object.entries(value).every(([key, item]) => Object.hasOwn(validators, key) && validators[key](item));
  const budget = value => fields(value, {tokens: item => item === null || natural(item),
    characters: item => item === null || natural(item)}) &&
    Object.values(value).filter(natural).length === 1;
  const identity = key => {
    try { const id = JSON.parse(key); return Array.isArray(id) && id.length === 3 &&
      id.every(part => typeof part === 'string'); } catch { return false; }
  };
  const entry = value => value === null || fields(value, {
    fingerprint: item => typeof item === 'string' && /^[0-9a-f]{64}$/u.test(item),
    shown: item => typeof item === 'boolean'});
  const catalog = value => fields(value, {
    version: item => item === 1,
    entries: item => object(item) && Object.entries(item).every(([key, entryValue]) => identity(key) && entry(entryValue)),
    roots: item => object(item) && Object.values(item).every(root => root === null || typeof root === 'string'),
    usage: item => fields(item, {tokens: natural, characters: natural}),
    instructionsSent: item => typeof item === 'boolean', omitDescriptions: item => typeof item === 'boolean',
    allocation: item => item === null || fields(item, {
      totalBudget: budget, cloudLimit: natural,
      cloudCatalogFingerprint: fingerprint => Array.isArray(fingerprint) && fingerprint.length === 32 &&
        fingerprint.every(byte => natural(byte) && byte <= 255)})
  });
  return Object.entries(state).every(([section, value]) => {
    // Desktop references and process status convey neither approval nor an effect.
    if (section === 'additional_context') {
      if (value === null) return true;
      const link = (item, prefix) => item === null || Array.isArray(item) && item.length === 2 &&
        typeof item[0] === 'string' && /^[0-9a-f]{40}$/.test(item[0]) &&
        boundedText(item[1], 200) && item[1].startsWith(prefix);
      return fields(value, {
        codex_apps_client_time_context: item => link(item, 'msg_'),
        browser_tabs: item => link(item, 'fco_'),
      });
    }
    if (section === 'model') return retry && Object.keys(state).length > 1 && fields(value, {instructions: instructionDigest});
    if (section === 'command_sessions') return fields(value, {
      omitted: natural, polling_unavailable: item => typeof item === 'boolean',
      sessions: items => object(items) && Object.entries(items).every(([key, patch]) =>
        natural(Number(key)) && String(Number(key)) === key && (patch === null || fields(patch, {
          session_id: id => id === Number(key),
          status: status => status === 'Running' || status === 'Exited',
          in_use: flag => typeof flag === 'boolean',
        }))),
    });
    if (section === 'tools') return value === null || object(value) &&
      Object.values(value).every(item => item === null || typeof item === 'string');
    // Removal or a native tool-definition fingerprint. Neither conveys permission.
    if (section === 'top_level_tools') return object(value) &&
      Object.entries(value).every(([name, item]) => text(name) &&
        (item === null || instructionDigest(item) || namespaces && object(item) && Object.keys(item).length > 0 &&
          Object.entries(item).every(([tool, digest]) => text(tool) && instructionDigest(digest))));
    if (section === 'environments') return Object.keys(state).length > 1 && object(value);
    if (section === 'host_skills' && fields(value, {body: item => typeof item === 'string'})) return true;
    return ['skills', 'cloud_skills', 'host_skills'].includes(section) && catalog(value);
  });
}

function environmentDelta(line) {
  const p = line?.payload, state = p?.state, env = state?.environments;
  return line?.type === 'world_state' && p?.full === false &&
    Object.keys(p).sort().join(',') === 'full,state' && state &&
    Object.keys(state).join(',') === 'environments' && env && typeof env === 'object' && !Array.isArray(env);
}

// Only the observed prefix catalogue shape. It proves no effective permission.
const APPROVED_PREFIX_REVIEW = 'host-approved-prefix-directory-requires-review';

// Only classify rejected updates. Never infer permission.
function mixedPermissionReason(payload) {
  const state = payload?.state;
  return payload?.full === false && Object.hasOwn(state?.permissions ?? {}, 'approved_command_prefixes') &&
    Object.keys(state).length > 1 ? 'native-adopted-permission-delta-unverified' : null;
}

function approvedPrefixDirectoryDelta(line) {
  const p = line?.payload, state = p?.state, permissions = state?.permissions;
  if (line?.type !== 'world_state' || !Number.isSafeInteger(line.ordinal) || line.ordinal < 0 ||
      Object.keys(line).sort().join(',') !== 'ordinal,payload,timestamp,type' || p?.full !== false ||
      Object.keys(p).sort().join(',') !== 'full,state' || !permissions ||
      Object.keys(state).join(',') !== 'permissions' ||
      Object.keys(permissions).join(',') !== 'approved_command_prefixes') return false;
  const prefixes = permissions.approved_command_prefixes;
  return Array.isArray(prefixes) && prefixes.length > 0 && prefixes.every(prefix =>
    Array.isArray(prefix) && prefix.length > 0 && prefix.every(text));
}

// A composer can declare its next model in a partial world record before the
// new turn context. Keep this distinct from directories and global metadata.
const COMPOSER_PERMISSION_NOTES = ['host_skills.instructions', 'permissions.approved_command_prefix_saved',
  'collaboration_mode.instructions'];

function cloudBudget(skills) {
  const a = skills?.allocation;
  return producerKeys(skills, ['allocation']) && producerKeys(a, ['totalBudget', 'cloudLimit']) &&
    producerKeys(a.totalBudget, ['tokens']) && integer(a.totalBudget.tokens) && integer(a.cloudLimit);
}

function composerModelDelta(line, edge = {}) {
  const {includesPermissionDirectory, currentDate, toolCatalog} = edge;
  const p = line?.payload, state = p?.state, model = state?.model;
  const sections = ['cloud_skills', 'collaboration_mode', 'model'];
  const catalog = includesPermissionDirectory || toolCatalog;
  if (catalog) sections.push('environments', 'host_skills', toolCatalog ? 'tools' : 'permissions');
  else if (currentDate) sections.push('environments');
  if (!(line?.type === 'world_state' && producerKeys(line, ['ordinal', 'payload', 'timestamp', 'type']) &&
    producerKeys(p, ['full', 'state']) && p.full === false &&
    producerKeys(state, sections) && cloudBudget(state.cloud_skills) &&
    producerKeys(model, toolCatalog ? ['model'] : ['model', 'instructions']) && boundedText(model.model, 200) &&
    (toolCatalog || instructionDigest(model.instructions)) &&
    producerKeys(state.collaboration_mode, ['model']) && state.collaboration_mode.model === model.model)) return null;
  const keys = [...(currentDate ? ['current_date'] : []), ...(catalog ? ['subagents'] : [])];
  if (keys.length && !producerKeys(state.environments, keys) ||
      currentDate && state.environments.current_date !== currentDate) return null;
  if (catalog) {
    const {environments: {subagents}, host_skills, permissions, tools} = state;
    const projection = state => ({...line, payload: {full: false, state}});
    const directory = {environments: {subagents}, host_skills};
    if (toolCatalog) directory.tools = tools;
    if (typeof subagents !== 'string' || !directoryDelta(projection(directory)) ||
        includesPermissionDirectory && !approvedPrefixDirectoryDelta(projection({permissions}))) return null;
  }
  return model.model;
}

function composerToolModelDelta(line, edge) {
  const declared = composerModelDelta(line, edge);
  if (declared || !edge.toolCatalog) return declared;
  // A catalogue notice can carry just the tool directory alongside the model.
  const {tools, ...state} = line?.payload?.state ?? {};
  const project = state => ({...line, payload: {...line?.payload, state}});
  return directoryDelta(project({tools})) ? composerModelDelta(project(state), {currentDate: edge.currentDate}) : null;
}

const CAPACITY_RETRY_TRIGGERS = new Set(['capacity_retry_manual', 'capacity_retry_automatic']);
const CAPACITY_MESSAGE = 'Selected model is at capacity. Please try a different model.';
const RETRY_DEVELOPER_KINDS = new Set(['exec.command_sessions', 'model.instructions', 'collaboration_mode.instructions',
  'host_skills.instructions', 'agents_md.instructions', 'environments.environment_context',
  'tools.incremental_update', 'tools.removed_definition']);
const RETRY_HOST_CATALOG = ['host_skills.instructions', 'collaboration_mode.instructions', 'tools.deferred_namespaces'];

function provedCapacityFailure(payload, binding, turn) {
  const error = payload?.error;
  return payload?.turn_id === turn && payload.root_turn_id === turn &&
    executionIdsMatch(payload, binding.sessionId, turn, turn) && error?.codex_error_info === 'server_overloaded' &&
    (error.message === CAPACITY_MESSAGE || error.message === 'Error running remote compact task: ' + CAPACITY_MESSAGE);
}

function validHostMetadata(m, extra = [], allowSearch = true, attributed = m?.mcp_attribution) {
  return producerKeys(m, ['client_authored'], ['history_sequence', 'sampled_through_sequence',
        ...(allowSearch ? ['model_search_state'] : []), ...extra]) && m.client_authored === false &&
    (!Object.hasOwn(m, 'history_sequence') || integer(m.history_sequence)) &&
    (!Object.hasOwn(m, 'sampled_through_sequence') || integer(m.sampled_through_sequence)) &&
    (!Object.hasOwn(m, 'model_search_state') || m.model_search_state === 'unused') &&
    (!Object.hasOwn(m, 'mcp_attribution') || producerKeys(attributed, ['status', 'sources']) &&
      attributed.status === 'complete' && Array.isArray(attributed.sources) && attributed.sources.every(item =>
        producerKeys(item, ['server_name', 'tool_name', 'first_turn_id'], ['plugin_id']) &&
        [item.server_name, item.tool_name, item.first_turn_id].every(v => boundedText(v, 200)) &&
        (item.plugin_id == null || boundedText(item.plugin_id, 200))));
}

function retryModelDelta(line, expectedModel, boundaryMode, ctx) {
  const p = line?.payload, state = p?.state, model = state?.model, collab = state?.collaboration_mode;
  if (line?.type !== 'world_state' || !producerKeys(line, ['ordinal', 'payload', 'timestamp', 'type']) ||
      !producerKeys(p, ['full', 'state']) || p.full !== false || !state || typeof state !== 'object' || Array.isArray(state) ||
      !text(expectedModel) || !producerKeys(model, ['model'], ['instructions']) || model.model !== expectedModel ||
      (Object.hasOwn(model, 'instructions') && !instructionDigest(model.instructions)) ||
      !producerKeys(collab, ['model'], ['mode']) || collab.model !== expectedModel ||
      (Object.hasOwn(collab, 'mode') && collab.mode !== boundaryMode)) return null;
  if (Object.hasOwn(state, 'permissions') &&
      !approvedPrefixDirectoryDelta({...line, payload: {full: false, state: {permissions: state.permissions}}})) return null;
  if (Object.hasOwn(state, 'cloud_skills')) {
    const skills = state.cloud_skills;
    if (!cloudBudget(skills) && !(producerKeys(skills, ['allocation']) && skills.allocation === null)) return null;
  }
  const rest = Object.fromEntries(Object.entries(state).filter(([k]) => !['model', 'collaboration_mode', 'cloud_skills', 'permissions'].includes(k)));
  if (Object.keys(rest).length) {
    const sub = {...line, payload: {full: false, state: rest}}, localCwd = rest.environments?.environments?.local?.cwd;
    if (!directoryDelta(sub) && !environmentDelta(sub) ||
        localCwd !== undefined && (!text(localCwd) || !path.isAbsolute(localCwd) || !samePath(localCwd, ctx.cwd))) return null;
  }
  return expectedModel;
}

function hostInstructionMessage(line, turnId, kinds, updated = false, toolRecovery = false, initial = false) {
  const value = line?.payload, metadata = value?.internal_chat_message_metadata_passthrough, source = line?.metadata;
  const origins = metadata?.content_item_metadata;
  return line.type === 'response_item' &&
    producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload', 'metadata']) &&
    producerKeys(source, ['client_authored', 'history_sequence', 'sampled_through_sequence', ...(updated ? [] : ['model_search_state'])],
      kinds[0] === 'model.instructions' ? ['mcp_attribution'] : []) &&
    validHostMetadata(source, kinds[0] === 'model.instructions' ? ['mcp_attribution'] : [], !updated) &&
    (updated || source.model_search_state === 'unused') &&
    producerKeys(value, ['type', 'id', 'role', 'content', 'internal_chat_message_metadata_passthrough']) &&
    value.type === 'message' && value.role === (['agents_md.instructions', 'environments.environment_context'].includes(kinds[0]) ? 'user' : 'developer') &&
    boundedText(value.id, 200) &&
    producerKeys(metadata, ['turn_id', 'create_time', 'content_item_kinds', 'content_item_metadata']) &&
    metadata.turn_id === turnId && Number.isFinite(metadata.create_time) && metadata.create_time > 0 &&
    canonical(metadata.content_item_kinds) === canonical(kinds) &&
    Array.isArray(origins) && origins.length === kinds.length && origins.every((origin, index) => {
      const kind = kinds[index], type = {'host_skills.instructions': 'skills', 'agents_md.instructions': 'agents_md'}[kind];
      if (initial && kind === 'generic.developer_instructions') {
        return canonical(origin) === canonical({provenance: {type: 'developer_instructions', from_additional_requirements: false}});
      }
      if (updated && kind === 'current_time.reminder') {
        return canonical(origin) === canonical({provenance: {type: 'tool', namespace: 'clock'}});
      }
      if (updated && kind === 'multi_agent.model_catalog_change') {
        return canonical(origin) === canonical({provenance: {type: 'tool', namespace: 'functions'}});
      }
      if (updated && ['tools.deferred_namespaces', 'tools.incremental_update', 'tools.removed_definition'].includes(kind)) {
        return canonical(origin) === canonical({provenance: {type: 'tool', namespace: 'tool_search'}}) ||
          kind !== 'tools.deferred_namespaces' && isNonHookHostAttribution([origin]);
      }
      if (updated && kind === 'hooks.additional_context') return isHookHostAttribution([origin]) ||
        toolRecovery && canonical(origin) === canonical({provenance: {type: 'tool'}}) && toolNotice(value.content?.[index]?.text);
      return type ? canonical(origin) === canonical({provenance: {type}}) : isNonHookHostAttribution([origin]);
    }) &&
    Array.isArray(value.content) && value.content.length === kinds.length && value.content.every(item =>
      producerKeys(item, ['type', 'text']) && item.type === 'input_text' && typeof item.text === 'string');
}

function optionalClientId(value) {
  return value == null || boundedText(value, 200);
}

function rootAttribution(attribution, turn, trigger) {
  return producerKeys(attribution, ['turn_id', 'root_turn_id', 'turn_trigger', 'parent_turn_id', 'initiating_agent_path'],
    ['client_turn_id']) && optionalClientId(attribution.client_turn_id) &&
    attribution.turn_id === turn && attribution.root_turn_id === turn &&
    attribution.turn_trigger === trigger && attribution.parent_turn_id === null &&
    attribution.initiating_agent_path === null;
}

function ordinaryRootStart(payload, binding, prior, trigger) {
  return producerKeys(payload, ['type', 'turn_id', 'root_turn_id', 'turn_attribution', 'started_at',
    'collaboration_mode_kind'], ['model_context_window', 'thread_id', 'session_id', 'client_turn_id', 'trace_id']) &&
    optionalClientId(payload.client_turn_id) && optionalClientId(payload.trace_id) &&
    executionIdsMatch(payload, binding.sessionId, payload.turn_id, payload.turn_id) &&
    boundedText(payload.turn_id, 200) && payload.turn_id !== prior.closedTurn &&
    payload.root_turn_id === payload.turn_id && integer(payload.started_at) &&
    payload.collaboration_mode_kind === prior.mode &&
    rootAttribution(payload.turn_attribution, payload.turn_id, trigger);
}

function goalOpening(p, turn, root) {
  const a = p.turn_attribution, next = p.turn_id;
  const child = p.root_turn_id === root && a?.root_turn_id === root && a?.parent_turn_id === turn;
  const newRoot = p.root_turn_id === next && a?.root_turn_id === next && a?.parent_turn_id === null;
  if (!(child || newRoot) || a.turn_id !== next || a.turn_trigger !== 'goal' ||
      a.initiating_agent_path !== null) return null;
  return {turn: next, root: newRoot ? next : root, attribution: a, newRoot};
}

// The recorded Codex policy fragment omits approved prefixes.
// Match its world-state fragment format only when that list is empty.
function basePolicyMatches(policy, body) {
  if (!producerKeys(policy, ['instructions', 'approved_command_prefixes']) ||
      !Array.isArray(policy.approved_command_prefixes) || policy.approved_command_prefixes.length ||
      !body.startsWith('<permissions instructions>') || !body.endsWith('</permissions instructions>')) return false;
  const digest = crypto.createHash('sha1').update('codex-world-state-fragment-v1\0');
  for (const value of ['developer', body]) {
    const bytes = Buffer.from(value.replaceAll('\r\n', '\n'));
    const length = Buffer.alloc(8);
    length.writeBigUInt64BE(BigInt(bytes.length));
    digest.update(length).update(bytes);
  }
  return digest.digest('hex') === policy.instructions;
}

function initialEnvironmentMatches(snapshot, ctx, message) {
  const local = snapshot?.environments?.local;
  if (local?.status !== 'available' || !text(local.cwd) || !samePath(local.cwd, ctx.cwd) ||
      ctx.current_date !== undefined && snapshot.current_date !== ctx.current_date ||
      ctx.timezone !== undefined && snapshot.timezone !== ctx.timezone ||
      ![local.shell, snapshot.current_date, snapshot.timezone, snapshot.filesystem].every(text)) return false;
  return message === [
    '<environment_context>', '  <cwd>' + local.cwd + '</cwd>', '  <shell>' + local.shell + '</shell>',
    '  <current_date>' + snapshot.current_date + '</current_date>', '  <timezone>' + snapshot.timezone + '</timezone>',
    '  ' + snapshot.filesystem, '</environment_context>'
  ].join('\n');
}

// An unexpected user message can terminate the backwards scan before it
// reaches the Skill notice. Recognize the opening from the source side too.
function startsWithBodyDirectory(rows, end, partial = false) {
  if (!partial && (end < 2 || rows[0].offset !== 0)) return false;
  // The start can itself name the wrong turn. Check it as evidence, never
  // as the selector. A prior context puts its opening outside this turn.
  let found = partial && parseRow(rows[end])?.ordinal === BODY_CONTEXT_INDEX;
  for (let i = partial ? 0 : 1; i < end; i++) {
    const line = parseRow(rows[i]), p = line?.payload;
    if (line?.type === 'turn_context') return false;
    if (line?.type === 'world_state' && Object.hasOwn(p?.state?.host_skills ?? {}, 'includeInstructions')) found = true;
    const kinds = p?.internal_chat_message_metadata_passthrough?.content_item_kinds;
    if (line?.type === 'response_item' && !Object.hasOwn(line, 'metadata') && Array.isArray(kinds) &&
        kinds.includes('host_skills.instructions')) found = true;
  }
  return found;
}

const BODY_CONTEXT_INDEX = 5;

// At the edge of the first tail chunk, even the whole notification
// may be missing. Seek the session start within the original read cap.
// A prior context separates later turns from this initial opening.
// Look behind an attributed app delivery for the permissions in force
// before its adjacent settings and start. Never derive them from the rebuild.
function delegationPermissions(rows, end, binding, context) {
  let ordinal = context.ordinal, until = rolloutUtcTime(context.timestamp);
  for (let i = end - 1; i >= 0; --i) {
    const line = parseRow(rows[i]);
    const at = rolloutUtcTime(line?.timestamp);
    if (!at || !until || at > until || !integer(line.ordinal) || line.ordinal !== --ordinal) return null;
    until = at;
    if (line.type !== 'world_state') continue;
    const p = line.payload;
    if (p?.full !== true && !Object.hasOwn(p?.state ?? {}, 'permissions')) continue;
    const fingerprint = worldPermissionHash(p);
    const mode = parseRow(rows[end - 1]).payload.collaboration_mode_kind;
    // The initial directory can omit environments. The bound session,
    // settings and context still have to agree on cwd. A rebuild needs it.
    return fingerprint && producerKeys(p, ['full', 'state']) && p.state.model?.model === context.payload.model &&
      p.state.collaboration_mode?.model === context.payload.model && worldMatches(p.state, context.payload.model, mode, binding.cwd)
      ? fingerprint : null;
  }
  return undefined;
}

function needsFirstOpening(rows, start, binding, firstReceipt = false) {
  // A repeated context after a compaction may hide a pause before the
  // visible window. A new receipt has no previously verified prefix.
  if (firstReceipt && start >= 0 && rows[0].offset &&
      !visibleHookOpening(rows, start, binding, parseRow(rows[start])).start) return true;
  if (start > 0 && rows[0].offset && parseRow(rows[start - 1])?.payload?.turn_attribution?.turn_trigger === 'app_tool_send_message') {
    return delegationPermissions(rows, start, binding, parseRow(rows[start])) === undefined;
  }
  return start >= 0 && start < MAX_OPENING_ROWS && rows[0].offset !== 0 &&
    startsWithBodyDirectory(rows, start, true);
}

// A body directory can accompany either generation of attribution.
// Check the entire opening at the start of the file before accepting it.
function initialBodyDirectory(rows, end, sessionId, turnId, context) {
  if (end !== BODY_CONTEXT_INDEX || rows[0].offset !== 0 || context.ordinal !== end) return false;
  const [header, start, notice, env, world] = rows.slice(0, end).map(parseRow);
  const meta = header?.payload, task = start?.payload, ctx = context.payload;
  if (header?.type !== 'session_meta' || header.ordinal !== 0 || !text(meta?.cli_version) ||
      meta.id !== sessionId || meta.session_id !== sessionId || !executionIdsMatch(meta, sessionId, turnId, turnId) ||
      !text(meta.cwd) || !text(ctx.cwd) || !samePath(meta.cwd, ctx.cwd) ||
      start?.type !== 'event_msg' || task?.type !== 'task_started' || start.ordinal !== 1 ||
      task.turn_id !== turnId || task.root_turn_id !== turnId || !boundedText(task.collaboration_mode_kind, 100) ||
      ctx.turn_id !== turnId || ctx.root_turn_id !== turnId || !integer(task.started_at) ||
      !rolloutUtcTime(header.timestamp) || rolloutUtcTime(header.timestamp) > rolloutUtcTime(start.timestamp) ||
      world?.type !== 'world_state' || !producerKeys(world.payload, ['full', 'state']) || world.payload.full !== true) return false;
  const legacy = meta.cli_version === '0.156.0';
  if (legacy ? task.turn_attribution !== undefined || !text(ctx.current_date) || !text(ctx.timezone)
      : !rootAttribution(task.turn_attribution, turnId, null)) return false;
  if ((legacy || ctx.collaboration_mode !== undefined) &&
      !composerCollaborationMatches(ctx.collaboration_mode, task.collaboration_mode_kind, ctx.model)) return false;
  const parts = (row, role, kinds) => {
    if (!row) return false;
    if (!legacy) return hostInstructionMessage(row, turnId, kinds, true, false, true);
    const p = row?.payload, a = p?.internal_chat_message_metadata_passthrough;
    return producerKeys(row, ['timestamp', 'ordinal', 'type', 'payload']) && row.type === 'response_item' &&
      producerKeys(p, ['type', 'id', 'role', 'content', 'internal_chat_message_metadata_passthrough']) &&
      p.type === 'message' && p.role === role && boundedText(p.id, 200) &&
      producerKeys(a, ['turn_id', 'create_time', 'content_item_kinds']) && a.turn_id === turnId &&
      Number.isFinite(a.create_time) && a.create_time > 0 && canonical(a.content_item_kinds) === canonical(kinds) &&
      Array.isArray(p.content) && p.content.length === kinds.length && p.content.every(item =>
        producerKeys(item, ['type', 'text']) && item.type === 'input_text' && text(item.text));
  };
  if (!parts(notice, 'developer', ['host_skills.instructions', 'permissions.instructions']) ||
      !parts(env, 'user', ['environments.environment_context'])) return false;
  const state = world.payload.state, skills = state?.host_skills;
  const [catalog, policy] = notice.payload.content;
  return producerKeys(skills, ['body', 'includeInstructions']) && skills.includeInstructions === true &&
    text(ctx.model) &&
    state.model === ctx.model && state.collaboration_mode?.model === ctx.model &&
    state.collaboration_mode.mode === task.collaboration_mode_kind &&
    text(skills.body) && catalog.text === '<skills_instructions>' + skills.body + '</skills_instructions>' &&
    basePolicyMatches(state.permissions, policy.text) &&
    initialEnvironmentMatches(state.environments, ctx, env.payload.content[0].text);
}

// The receipt cursor starts at the first context. Check the opening
// visible in this window without requiring a missing historical start.
function visibleHookOpening(rows, end, {sessionId, turnId}, context) {
  let root = null, declaredRoot = null, directory = null, skills = false, start = null;
  let next = context, settings = null, permissions;
  const conflict = {conflict: true};
  const bodyPair = startsWithBodyDirectory(rows, end);
  if (bodyPair && !initialBodyDirectory(rows, end, sessionId, turnId, context)) return conflict;
  for (let i = end - 1; i >= 0; i--) {
    const line = parseRow(rows[i]), p = line?.payload;
    const meta = p?.internal_chat_message_metadata_passthrough, kinds = meta?.content_item_kinds;
    const event = line?.type === 'event_msg' && p?.type;
    // Only the last settings in effect belong to this opening. Do not
    // attach the previous turn's trailing usage or controls to this one.
    if (start && event !== 'task_started' && event !== 'thread_settings_applied') {
      // A Goal may descend from an earlier child. Check the visible close,
      // without assuming that an unobserved parent was the root.
      if (event === 'task_complete' && start.turn_attribution?.turn_trigger === 'goal') {
        const stamp = rolloutUtcTime(line.timestamp);
        if (p.error != null || !boundedText(p.turn_id, 200) || !boundedText(p.root_turn_id, 200) ||
            p.turn_id === turnId || p.root_turn_id === turnId || !executionIdsMatch(p, sessionId, p.turn_id, p.root_turn_id) ||
            !goalOpening(start, p.turn_id, p.root_turn_id) ||
            (line.ordinal !== undefined || next.ordinal !== undefined) &&
              (!integer(line.ordinal) || line.ordinal + 1 !== next.ordinal) ||
            !stamp || stamp > rolloutUtcTime(next.timestamp)) return conflict;
      }
      break;
    }
    const message = line?.type === 'response_item' && (p?.role === 'developer' ||
      p?.type === 'additional_tools' || p?.type === 'configuration_update' ||
      Array.isArray(kinds) && ['agents_md.instructions', 'environments.environment_context'].includes(kinds[0]));
    if (event === 'task_started') {
      if (root !== null) return conflict;
      start = p;
      root = p.root_turn_id ?? turnId;
      const attr = p.turn_attribution;
      const legacy = line.ordinal === undefined && Object.keys(p).length === 1;
      if (!boundedText(root, 200) || !legacy && p.turn_id !== turnId || declaredRoot !== null && declaredRoot !== root ||
          p.collaboration_mode_kind !== undefined && context.payload.collaboration_mode &&
            p.collaboration_mode_kind !== context.payload.collaboration_mode.mode ||
          root === turnId && attr?.turn_trigger === 'goal' && !goalOpening(p, null, null) ||
          root !== turnId && (!['goal', 'app_tool_create_thread', 'app_tool_send_message'].includes(attr?.turn_trigger) ||
            attr.turn_id !== turnId || attr.root_turn_id !== root || attr.initiating_agent_path != null ||
            !boundedText(attr.parent_turn_id, 200) || attr.parent_turn_id === turnId ||
            attr.turn_trigger !== 'goal' && attr.parent_turn_id !== root) ||
          attr != null && (!executionIdsMatch(attr, sessionId, turnId, root) ||
            attr.turn_trigger === 'composer' && (root !== turnId || attr.initiating_agent_path != null ||
              attr.parent_turn_id != null))) return conflict;
    } else if (event === 'thread_settings_applied') {
      const s = p.thread_settings, c = context.payload;
      if (!start || !s || p.thread_id !== sessionId || !settings && (s.model !== c.model ||
          !text(s.cwd) || !samePath(s.cwd, c.cwd) || !checkpointPermissionsMatch(c, s) ||
          !consistentComposerEffort(s) || s.reasoning_effort !== undefined && s.reasoning_effort !== c.effort ||
          s.collaboration_mode && !composerCollaborationMatches(s.collaboration_mode, start.collaboration_mode_kind, c.model) ||
          c.collaboration_mode && start.collaboration_mode_kind !== c.collaboration_mode.mode ||
          !sameDisabledPlugins(c, s))) {
        return conflict;
      }
      settings ??= s;
    } else if (!message && line?.type !== 'world_state' && line?.type !== 'token_usage_record' &&
        event !== 'token_count') break;
    const at = rolloutUtcTime(line.timestamp), until = rolloutUtcTime(next.timestamp);
    if (line.ordinal !== undefined || next.ordinal !== undefined) {
      if (!integer(line.ordinal) || line.ordinal + 1 !== next.ordinal || !at || !until || until < at) return conflict;
    } else if (at && until && until < at) return conflict;
    next = line;
    for (const owner of [p, meta]) {
      if (owner == null) continue;
      if (Object.hasOwn(owner, 'root_turn_id')) {
        if (!boundedText(owner.root_turn_id, 200)) return conflict;
        declaredRoot ??= owner.root_turn_id;
      }
      if (!executionIdsMatch(owner, sessionId, turnId, root ?? declaredRoot)) return conflict;
    }
    if (line.type === 'world_state') {
      directory = p;
      if (p?.full || Object.hasOwn(p?.state ?? {}, 'permissions')) {
        permissions = retainBaseline(permissions, worldPermissionHash(p));
      }
      skills = false;
    }
    if (!message) continue;
    // Walk backwards: a notice must find its own section in the following
    // directory. Several tool patches may share one, two Skill notices cannot.
    if (invalidDirectoryParts(p, meta)) return conflict;
    const skill = kinds?.includes('host_skills.instructions');
    const tools = p.type === 'additional_tools' || kinds?.some(k => TOOL_DIRECTORY_KINDS.has(k));
    if (!skill && !tools) continue;
    if (bodyPair && i === 2) {
      skills = true;
      continue;
    }
    if (start || !directory || skill && (skills || kinds.indexOf('host_skills.instructions') !==
          kinds.lastIndexOf('host_skills.instructions') || !openingSection(directory, 'host_skills')) ||
        tools && !openingSection(directory, 'tools') ||
        !(toolDirectoryFrame(line, turnId) || kinds && hostInstructionMessage(line, turnId, kinds, true, false, directory.full))) {
      return conflict;
    }
    skills ||= skill;
  }
  return {root: root ?? declaredRoot, start, settings, permissions, conflict: false};
}

function openingSection({full, state}, key) {
  if (typeof full !== 'boolean' || !Object.hasOwn(state ?? {}, key)) return false;
  let value = state[key];
  if (full && key === 'host_skills' && typeof value?.tracksGrants === 'boolean') {
    const {tracksGrants, ...catalog} = value;
    value = catalog;
  }
  return directoryDelta({type: 'world_state', payload: {full: false, state: {[key]: value}}});
}

function invalidDirectoryParts(payload, attrs) {
  const kinds = attrs?.content_item_kinds, origins = attrs?.content_item_metadata;
  return kinds != null && (!Array.isArray(kinds) || kinds.length !== payload.content?.length ||
    kinds.some(k => !text(k) || !k.trim())) ||
    Array.isArray(origins) && origins.some((o, i) => o?.provenance?.type === 'skills' &&
      kinds?.[i] !== 'host_skills.instructions');
}

// A late Hook can arrive during a Goal or a retry. Check the same owners
// as their execution readers before considering a context-only transcript.
function hookOpeningMatches(edge, context, binding, prior) {
  const turn = context.turn_id, {start, end, root} = edge;
  const trigger = start?.turn_attribution?.turn_trigger;
  const nextRoot = start?.root_turn_id ?? turn;
  if (edge.invalid || !executionIdsMatch(context, binding.sessionId, turn, nextRoot) ||
      end && !executionIdsMatch(end, binding.sessionId, prior.turn_id, root) ||
      start && (!executionIdsMatch(start, binding.sessionId, turn, nextRoot) || start.turn_id !== turn)) return false;
  if (trigger === 'goal') return end?.turn_id === prior.turn_id && end.root_turn_id === root &&
    end.error == null && Boolean(goalOpening(start, prior.turn_id, root));
  if (trigger === RESUME_TRIGGER || CAPACITY_RETRY_TRIGGERS.has(trigger)) {
    return provedCapacityFailure(end, binding, prior.turn_id) && start.root_turn_id === turn &&
      rootAttribution(start.turn_attribution, turn, trigger);
  }
  // Legacy records can omit an opening. Never fall back to that format
  // for a partially recorded modern transition.
  if (edge.settings || end && (Object.hasOwn(end, 'completed_at') || end.error != null)) return false;
  return !start || !Object.hasOwn(start, 'started_at') && !Object.hasOwn(start, 'collaboration_mode_kind') &&
    start.root_turn_id === turn && ['composer', 'send_user_message_async_question'].includes(trigger) &&
    rootAttribution(start.turn_attribution, turn, trigger);
}

function composerSettingsIdentity({reasoning_effort, collaboration_mode, ...settings}) {
  if (!collaboration_mode?.settings) return {...settings, collaboration_mode};
  const {reasoning_effort: nested, ...modeSettings} = collaboration_mode.settings;
  return {...settings, collaboration_mode: {...collaboration_mode, settings: modeSettings}};
}

function composerCollaborationMatches(collaboration, mode, model) {
  return text(model) && producerKeys(collaboration, ['mode', 'settings']) && collaboration.mode === mode &&
    collaboration.settings?.model === model;
}

function consistentComposerEffort(settings) {
  const effort = settings.reasoning_effort, nested = settings.collaboration_mode?.settings?.reasoning_effort;
  return effort === undefined && nested === undefined || boundedText(effort, 100) && effort === nested;
}

function composerEnvironmentDate(line, turnId) {
  const kinds = line.payload?.internal_chat_message_metadata_passthrough?.content_item_kinds;
  if (canonical(kinds) !== canonical(['environments.environment_context']) ||
      line.metadata?.client_authored !== false || !typedAmbient(line, turnId, null)) return null;
  const dates = [...line.payload.content[0].text.matchAll(/<current_date>(\d{4}-\d{2}-\d{2})<\/current_date>/gu)];
  return dates.length === 1 ? dates[0][1] : null;
}

// Carry a comparison across a turn cut without copying the workspace listing.
function environmentSnapshot({timezone, filesystem, subagents}, sourceRef, digest) {
  const suffix = [timezone, filesystem, subagents].every(text) ? sha256(
    `  <timezone>${timezone}</timezone>\n  ${filesystem}\n  <subagents>\n` +
    `    ${subagents.replaceAll('\n', '\n    ')}\n  </subagents>\n</environment_context>`) : null;
  return {sourceRef, digest, suffix};
}

// An AGENTS.md refresh has a user-role carrier. Require the native producer,
// the workspace wrapper and the adjacent world-state copy of its exact text.
function workspaceGuidanceText(line, binding, turnId) {
  if (!hostInstructionMessage(line, turnId, ['agents_md.instructions'], line.metadata?.model_search_state === undefined)) return null;
  const prefix = `# AGENTS.md instructions for ${binding.cwd}\n\n<INSTRUCTIONS>\n` +
    'These AGENTS.md instructions replace all previously provided AGENTS.md instructions.\n\n';
  const full = line.payload.content[0].text, suffix = '\n</INSTRUCTIONS>';
  return goalUtf8Text(full) && full.startsWith(prefix) && full.endsWith(suffix) ? full.slice(prefix.length, -suffix.length) : null;
}

function composerModelBoundary(prior, line, event, binding, turn, model, mode, sameModel = false) {
  if (!prior && event !== 'task_complete') return null;
  const p = line?.payload, at = rolloutUtcTime(line.timestamp);
  if (event === 'task_complete') {
    return at && integer(line.ordinal) && producerKeys(p, ['type', 'turn_id', 'root_turn_id', 'completed_at'],
      ['error', 'last_agent_message', 'started_at', 'duration_ms', 'time_to_first_token_ms', 'thread_id', 'session_id']) &&
      executionIdsMatch(p, binding.sessionId, turn, turn) && p.error == null && integer(p.completed_at) &&
      boundedText(model, 200) && text(mode)
      ? {ordinal: line.ordinal, at, closedTurn: turn, completedAt: p.completed_at, fromModel: model, mode} : null;
  }
  if (!prior || !at || at < prior.at || !integer(line.ordinal) || line.ordinal !== prior.ordinal + 1) return null;
  const next = {...prior, ordinal: line.ordinal, at};
  if (!prior.turnId && event === 'thread_settings_applied') {
    const settings = p.thread_settings;
    return producerKeys(p, ['type', 'thread_id', 'thread_settings']) && p.thread_id === binding.sessionId &&
      boundedText(settings?.model, 200) && text(settings.cwd) && samePath(settings.cwd, binding.cwd) &&
      (!Object.hasOwn(settings, 'collaboration_mode') ||
        composerCollaborationMatches(settings.collaboration_mode, prior.mode, settings.model)) &&
      consistentComposerEffort(settings) && (!prior.settings ||
        canonical(composerSettingsIdentity(settings)) === canonical(composerSettingsIdentity(prior.settings)))
      ? {...next, candidateModel: settings.model, settings, repeatedSettings: Boolean(prior.settings)} : null;
  }
  if (!prior.turnId && event === 'task_started') {
    const trigger = p.turn_attribution?.turn_trigger;
    const overloadedRetry = Boolean(prior.overloaded) && CAPACITY_RETRY_TRIGGERS.has(trigger);
    return prior.candidateModel &&
      (overloadedRetry || (sameModel ? prior.candidateModel === prior.fromModel : prior.candidateModel !== prior.fromModel)) &&
      (trigger === 'composer' || overloadedRetry) &&
      ordinaryRootStart(p, binding, prior, trigger)
      ? {...next, turnId: p.turn_id, instructions: 0, overloaded: overloadedRetry} : null;
  }
  if (!prior.turnId) return null;
  if (prior.overloaded) {
    const changed = composerModelDelta(line, prior) ||
      retryModelDelta(line, prior.candidateModel, prior.mode, binding);
    if (changed === prior.candidateModel) return {...next, changed, changedOrdinal: line.ordinal};
    const localCwd = p?.state?.environments?.environments?.local?.cwd;
    if (line.type === 'world_state' && (directoryDelta(line, true) || environmentDelta(line)) &&
        (localCwd === undefined || text(localCwd) && path.isAbsolute(localCwd) && samePath(localCwd, binding.cwd))) return next;
    const date = !prior.currentDate && composerEnvironmentDate(line, prior.turnId);
    if (date) return {...next, currentDate: date, dateOrdinal: line.ordinal};
    if (line.type === 'token_usage_record' && nativeExecutionRecord(line, binding, prior.turnId, prior.turnId, prior.candidateModel)) return next;
    const kind = p?.internal_chat_message_metadata_passthrough?.content_item_kinds?.[0];
    if (toolDirectoryFrame(line, prior.turnId, true) || preContextDeveloperMessage(line, prior.turnId, true) ||
        kind && ['agents_md.instructions', 'environments.environment_context'].includes(kind) &&
        (hostInstructionMessage(line, prior.turnId, [kind], true) || hostInstructionMessage(line, prior.turnId, [kind], false))) {
      return next;
    }
    return null;
  }
  if (!prior.instructions && !prior.updated && hostInstructionMessage(line, prior.turnId, ['exec.command_sessions'], true)) {
    return {...next, updated: true};
  }
  if (prior.instructions < 2) {
    const kind = ['model.instructions', 'collaboration_mode.instructions'][prior.instructions];
    const includesPermissionDirectory = !prior.updated && prior.instructions === 1 &&
      hostInstructionMessage(line, prior.turnId, COMPOSER_PERMISSION_NOTES);
    return includesPermissionDirectory || hostInstructionMessage(line, prior.turnId, [kind], prior.updated)
      ? {...next, instructions: prior.instructions + 1, includesPermissionDirectory} : null;
  }
  // At a date change the composer can emit the native environment message
  // between its instructions and the matching world-state delta.
  const date = !prior.currentDate && !prior.toolCatalog && composerEnvironmentDate(line, prior.turnId);
  if (date) return {...next, currentDate: date, dateOrdinal: line.ordinal};
  if (prior.updated && !prior.toolCatalog) {
    return hostInstructionMessage(line, prior.turnId, ['tools.deferred_namespaces'], true)
      ? {...next, toolCatalog: true} : null;
  }
  const changed = composerModelDelta(line, prior);
  return changed === prior.candidateModel ? {...next, changed} : null;
}

function sameDisabledPlugins(context, settings) {
  return !Object.hasOwn(settings, 'disabled_plugin_ids') ||
    canonical(context.disabled_plugin_ids) === canonical(settings.disabled_plugin_ids);
}

function composerModelContext(boundary, line, binding) {
  const p = line?.payload, at = rolloutUtcTime(line.timestamp), settings = boundary.settings;
  return line.type === 'turn_context' && producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) &&
    line.ordinal === boundary.ordinal + 1 && at && at >= boundary.at &&
    producerKeys(p, ['turn_id', 'root_turn_id', 'cwd', 'model', 'collaboration_mode'],
      ['disabled_plugin_ids', 'approval_policy', 'approvals_reviewer', 'permission_profile', 'comp_hash',
        'multi_agent_version', 'realtime_active', 'effort', 'summary', 'sandbox_policy', 'thread_id', 'session_id']) &&
    executionIdsMatch(p, binding.sessionId, boundary.turnId, boundary.turnId) &&
    text(p.cwd) && samePath(p.cwd, binding.cwd) && p.model === boundary.changed &&
    composerCollaborationMatches(p.collaboration_mode, boundary.mode, boundary.changed) &&
    p.effort === p.collaboration_mode.settings.reasoning_effort &&
    (p.effort === undefined || boundedText(p.effort, 100)) &&
    (!settings || consistentComposerEffort(settings) && p.effort === settings.reasoning_effort &&
      sameDisabledPlugins(p, settings)) &&
    (!boundary.repeatedSettings && !boundary.includesPermissionDirectory ||
      ['approval_policy', 'approvals_reviewer', 'permission_profile'].every(key =>
        Object.hasOwn(settings, key) && canonical(p[key]) === canonical(settings[key])));
}

function checkpointPermissionsMatch(context, settings, required) {
  return ['approval_policy', 'approvals_reviewer', 'permission_profile', 'sandbox_policy'].every(key =>
    Object.hasOwn(settings ?? {}, key) ? context?.[key] != null && canonical(context[key]) === canonical(settings[key]) :
      required !== 'context' && (required !== 'settings' || key === 'sandbox_policy'));
}

// A restatement can omit an owner ID. The caller checks each declared
// ID against the opening, independently of the settings comparison.
function sameTurnSettings(previous, current) {
  const body = ({thread_id, session_id, root_turn_id, ...rest}) => rest;
  return canonical(body(previous)) === canonical(body(current));
}

function sameCheckpointSettings(previous, current) {
  if (!checkpointPermissionsMatch(previous, current, 'context')) return false;
  const settings = ({turn_id, root_turn_id, ...rest}) => rest;
  return canonical(settings(previous)) === canonical(settings(current));
}

// Persistent Desktop can report the mode only on settings and task_started.
// Compare a view, retaining the original context for byte and rebuild checks.
function pairedContext(p, settings, mode) {
  if (!p || Object.hasOwn(p, 'collaboration_mode') || p.effort !== 'persistent' ||
      settings?.reasoning_effort !== p.effort || settings.model !== p.model ||
      !consistentComposerEffort(settings) || !composerCollaborationMatches(settings.collaboration_mode, mode, p.model) ||
      !checkpointPermissionsMatch(p, settings, 'settings')) return p;
  return {...p, collaboration_mode: settings.collaboration_mode};
}

function checkpointRootContext(edge, line, binding, previous) {
  const original = line.payload;
  const paired = (edge.receiptedUpdate || edge.trigger === RESUME_TRIGGER || edge.attribution?.turn_trigger === 'composer') && previous?.effort === 'persistent' &&
    !Object.hasOwn(previous, 'collaboration_mode') && previous.model === edge.candidateModel;
  if (paired) line = {...line, payload: pairedContext(line.payload, edge.settings, edge.mode)};
  const strictPermissions = paired || edge.multipleRoots || edge.catalogOrdinal != null || edge.updated;
  return composerModelContext({...edge, changed: edge.candidateModel}, line, binding) &&
    (!edge.settings || checkpointPermissionsMatch(line.payload, edge.settings, strictPermissions ? 'settings' : null)) &&
    (!edge.direct || sameCheckpointSettings(previous, original)) &&
    (!strictPermissions || checkpointPermissionsMatch(previous, line.payload, 'context') &&
      (!edge.settings || composerCollaborationMatches(edge.settings.collaboration_mode, edge.mode, edge.candidateModel)));
}

// On an unchanged model, a single host message can announce both the saved
// prefix directory and deferred tools. Only its adjacent catalogue is evidence.
function prefixToolDelta(line) {
  const p = line?.payload, state = p?.state;
  if (!producerKeys(p, ['full', 'state']) || p.full !== false ||
      !producerKeys(state, ['environments', 'host_skills', 'model_catalog_change', 'permissions', 'tools', 'top_level_tools']) ||
      !producerKeys(state.environments, ['subagents']) || typeof state.environments.subagents !== 'string' ||
      !instructionDigest(state.model_catalog_change)) return false;
  const {permissions, model_catalog_change, ...directory} = state;
  return approvedPrefixDirectoryDelta({...line, payload: {full: false, state: {permissions}}}) &&
    directoryDelta({...line, payload: {full: false, state: directory}});
}

// Each new ordinary root must start between the last covered Hook and the
// next expected Hook. Neither a context nor a receipt alone proves the edge.
// An ordinary root may refresh its deadline and Skills in one directory
// or two adjacent pairs. A mode change needs its own matching announcement.
function pendingRootNotice(edge) {
  // A catalogue can open any turn. Keep its owner until the context matches,
  // even if the host sent only a directory delta and no deadline.
  return edge?.catalogOrdinal != null || edge?.directory || edge?.refresh ||
    edge?.currentDate || edge?.commandSessions;
}

function nextPersistentNotice(edge, line, previous, at) {
  if (!edge?.turnId || edge.direct || edge.usageHash || edge.currentDate || edge.commandSessions ||
      edge.fromModel !== edge.candidateModel || edge.settings?.reasoning_effort !== 'persistent') return null;
  const turn = edge.turnId, next = {...edge, ordinal: line.ordinal, at, catalogOrdinal: edge.catalogOrdinal ?? line.ordinal};
  const notice = kind => hostInstructionMessage(line, turn, [kind], true);
  if (edge.catalogOrdinal == null && hostInstructionMessage(line, turn, SESSION_SKILLS, true)) {
    return {...next, bundled: true, skillNotice: line};
  }
  if (edge.bundled && !edge.budget) return notice('persistent_mode.turn_budget') && {...next, budget: line};
  if (edge.afterBudget) return directoryDelta(line) && producerKeys(line.payload.state, ['host_skills']) &&
    {...next, afterBudget: false, directory: true, skillNotice: true};
  if (edge.budget && !edge.directory) {
    const first = edge.modeNotice || edge.skillNotice;
    return persistentFrames(line, turn, edge.settings, lastPersistentModel({context: pairedContext(previous, edge.settings, edge.mode)}),
      first, edge.budget, edge.modelNotice) &&
      (!edge.modelNotice || Object.hasOwn(line.payload.state, 'model')) &&
      (!edge.skillNotice || Object.hasOwn(line.payload.state, 'host_skills')) &&
      {...next, directory: true, budgetOnly: !first && !edge.priorSkill};
  }
  if (edge.directory) {
    if (edge.budgetOnly && !edge.skillNotice && notice('host_skills.instructions')) {
      return {...next, directory: false, afterBudget: true};
    }
    if (edge.skillNotice && !edge.budget && notice('persistent_mode.turn_budget')) {
      return {...next, directory: false, priorSkill: true, skillNotice: null, budget: line};
    }
    return null;
  }
  if (edge.refresh && notice('host_skills.instructions')) {
    return {...next, refresh: false, modelNotice: edge.refresh, skillNotice: line};
  }
  if (edge.catalogOrdinal == null && notice('persistent_mode.instructions')) return {...next, modeNotice: line};
  if ((edge.catalogOrdinal == null || edge.skillNotice || edge.modeNotice) && notice('persistent_mode.turn_budget')) {
    return {...next, budget: line};
  }
  return edge.modeNotice || edge.modelNotice ? false : null;
}

function nextCheckpointRoot(edge, line, event, binding, turn, model, mode, previousTurn, suffix,
    prefixMatched, lastClosure, seenTurns, previousContext, multipleRoots, startedAt) {
  if (!edge && event !== 'task_complete') {
    // Ordinary output may follow the checkpoint before the old root closes.
    return line.type === 'turn_context' || line.type === 'response_item' && line.payload?.role === 'user' ||
      ['task_started', 'thread_settings_applied', 'model_rerouted'].includes(event) ? false : null;
  }
  const at = rolloutUtcTime(line.timestamp);
  if (edge?.queued && !edge.directory) {
    if (!at || at < edge.at || line.ordinal !== edge.ordinal + 1) return false;
    const next = {...edge, ordinal: line.ordinal, at};
    if (!edge.refresh) return hostInstructionMessage(line, edge.turnId, ['model.instructions'], true) &&
      /^<model_instructions>[\s\S]+<\/model_instructions>$/u.test(line.payload.content[0].text) &&
      {...next, refresh: true};
    if (!edge.skills) return hostInstructionMessage(line, edge.turnId, ['host_skills.instructions'], true) &&
      {...next, skills: true};
    const state = line.payload?.state;
    return producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) &&
      producerKeys(state, ['model', 'cloud_skills', 'host_skills']) && cloudBudget(state.cloud_skills) &&
      directoryDelta(line, true) && {...next, directory: true};
  }
  const directoryOpen = edge?.turnId && !edge.direct && !edge.directory && !edge.usageHash;
  const date = multipleRoots && directoryOpen && !edge.currentDate && composerEnvironmentDate(line, edge.turnId);
  const refresh = directoryOpen && edge.catalogOrdinal == null && !edge.currentDate && !edge.commandSessions &&
    edge.candidateModel === edge.fromModel && hostInstructionMessage(line, edge.turnId, ['model.instructions'], true) &&
    /^<model_instructions>[\s\S]+<\/model_instructions>$/u.test(line.payload.content[0].text);
  const prefixNotice = directoryOpen && multipleRoots && !edge.currentDate && edge.candidateModel === edge.fromModel &&
    hostInstructionMessage(line, edge.turnId, ['permissions.approved_command_prefix_saved', 'tools.deferred_namespaces'], true);
  const catalog = directoryOpen && (refresh ? ['model'] : prefixNotice || toolDirectoryFrame(line, edge.turnId) ? ['tools'] :
    hostInstructionMessage(line, edge.turnId, ['host_skills.instructions'], true) ? ['host_skills'] :
    hostInstructionMessage(line, edge.turnId, ['host_skills.instructions','tools.deferred_namespaces'], true)
      && ['host_skills','tools']);
  const kinds = line.payload?.internal_chat_message_metadata_passthrough?.content_item_kinds;
  const persistent = nextPersistentNotice(edge, line, previousContext, at);
  const commandSessions = multipleRoots && directoryOpen && !edge.commandSessions &&
    Array.isArray(kinds) && kinds.length === 1 && kinds[0] === 'exec.command_sessions' &&
    preContextDeveloperMessage(line, edge.turnId, true);
  const notice = date || catalog || persistent && line.type === 'response_item' || commandSessions;
  if (!producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload'], notice ? ['metadata'] : []) || !at ||
      edge && (line.ordinal !== edge.ordinal + 1 || at < edge.at)) return false;
  if (!edge?.turnId) {
    // A late terminal report can bridge ordinary roots. Adopted pages
    // account for their own late effects, including incomplete reports.
    if (edge && !edge.settings && event === 'item_completed') {
      const p = line.payload, closed = Date.parse(edge.at + 'Z');
      return !edge.report && edge.closedTurn === turn && integer(startedAt) &&
        completedCommand(line, binding.sessionId, turn) && (path.isAbsolute(p.item.cwd) || p.item.cwd.startsWith('file:///')) &&
        startedAt * 1000 <= p.started_at_ms && p.started_at_ms <= closed &&
        Math.floor(p.started_at_ms / 1000) <= edge.completedAt && edge.completedAt * 1000 <= closed &&
        p.completed_at_ms <= Date.parse(line.timestamp)
        ? {...edge, ordinal: line.ordinal, at, report: true} : false;
    }
    // A native App Server turn/start may follow completion directly. Its
    // adjacent context must match the previous settings and permission fields.
    if (edge && !edge.settings && event === 'task_started') {
      const p = line.payload;
      return p?.turn_id === suffix.turnId && ordinaryRootStart(p, binding, edge, null)
        ? {...edge, ordinal: line.ordinal, at, turnId: p.turn_id, candidateModel: model,
          direct: true, attribution: p.turn_attribution}
        : false;
    }
    const settings = event === 'thread_settings_applied';
    const expected = !edge ? event === 'task_complete' : settings ? !edge.settings || multipleRoots : event === 'task_started';
    const applied = line.payload.thread_settings;
    if (!expected || turn !== previousTurn || !multipleRoots && model !== suffix.model || !prefixMatched ||
        !edge && lastClosure === turn || !text(suffix.turnId) || seenTurns.has(suffix.turnId) ||
        settings && (!checkpointPermissionsMatch(previousContext, applied, multipleRoots ? 'settings' : null) ||
          multipleRoots && !composerCollaborationMatches(applied?.collaboration_mode, mode, applied?.model))) return false;
    const next = composerModelBoundary(edge, line, event, binding, turn, model, mode,
      !multipleRoots || edge?.candidateModel === model);
    if (!next || next.turnId && next.turnId !== suffix.turnId) return false;
    if (event === 'task_started') next.attribution = line.payload.turn_attribution;
    return {...next, multipleRoots};
  }
  if (persistent !== null) return persistent;
  // The same model can refresh its instructions and cloud allocation together.
  // Accept only the adjacent pair, followed by the unchanged permission context.
  if (edge.refresh) {
    const state = line.payload?.state;
    if (!edge.directory) return producerKeys(state, ['model', 'cloud_skills']) &&
      cloudBudget(state.cloud_skills) && directoryDelta(line, true) &&
      {...edge, directory: true, ordinal: line.ordinal, at};
    return checkpointRootContext(edge, line, binding, previousContext) &&
      {...edge, complete: true, context: line.payload};
  }
  if (edge.prefixNotice && !edge.directory) {
    return prefixToolDelta(line) && {...edge, directory: true, ordinal: line.ordinal, at};
  }
  if (date) return {...edge, ordinal: line.ordinal, at, currentDate: date, dateOrdinal: line.ordinal};
  if (commandSessions) return {...edge, commandSessions: true, ordinal: line.ordinal, at};
  if (catalog) {
    // Several tool patches can share a directory. One Skills entry covers one notice.
    if (catalog.includes('host_skills') && edge.catalogs?.includes('host_skills')) return false;
    const first = edge.catalogOrdinal ?? line.ordinal, settings = edge.settings;
    return line.ordinal - first < 16 && composerCollaborationMatches(settings?.collaboration_mode, edge.mode, settings?.model) &&
      checkpointPermissionsMatch(previousContext, settings, 'settings') &&
      {...edge, refresh: refresh && line, prefixNotice, skillNotice: first === line.ordinal && catalog[0] === 'host_skills' && line,
        catalogOrdinal: first, catalogs: [...(edge.catalogs || []), ...catalog], ordinal: line.ordinal, at};
  }
  const env = line.payload?.state?.environments;
  const environmentPatch = multipleRoots && environmentDelta(line) &&
    (edge.currentDate ? producerKeys(env, ['current_date']) :
      edge.commandSessions && producerKeys(env, ['subagents']) && typeof env.subagents === 'string');
  if (!edge.direct && !edge.directory && (environmentPatch || directoryDelta(line)) &&
      (edge.catalogs || []).every(key => Object.hasOwn(line.payload.state, key)) &&
      (!edge.currentDate || line.payload.state.environments?.current_date === edge.currentDate)) {
    return {...edge, directory: true, ordinal: line.ordinal, at};
  }
  const directoryReady = edge.directory || !edge.currentDate && edge.catalogOrdinal == null;
  if (multipleRoots && !edge.direct && !edge.usageHash && directoryReady && line.type === 'token_usage_record' &&
      nativeRootUsage(line, binding, edge.turnId, edge.candidateModel)) {
    return {...edge, ordinal: line.ordinal, at, usageHash: sha(line.payload)};
  }
  return edge.candidateModel === edge.fromModel && directoryReady &&
    checkpointRootContext(edge, line, binding, previousContext)
    ? {...edge, complete: true, context: line.payload} : false;
}

const UPDATE_TRIGGER = 'app_update_resume';
const RESUME_TRIGGER = 'resume_interrupted_task';
const UPDATE_NOTICE = 'additional_content.' + UPDATE_TRIGGER;
const UPDATE_TEXT = "<app_update_resume>Codex Desktop restarted for an update and interrupted the previous turn. Continue the user's unfinished task from where it stopped.</app_update_resume>";
const UPDATE_REVIEW_TEXT = "<app_update_resume>The app restarted for an update and interrupted the previous turn. Continue the user's unfinished task from where it stopped. Check what interrupted actions already did before retrying them.</app_update_resume>";

// Validate the exact producer order for each Desktop transition. A prefix
// directory cannot grant permission. A Hook here cannot replace a receipt.
const RESTART_FRAMES = ['tools.removed_definition', 'combined', 'persistent_mode.turn_budget',
  'directory', 'context', UPDATE_NOTICE, 'link'];
const ABRUPT_FRAMES = ['combined', 'persistent_mode.turn_budget', 'directory', 'context'];
const UPDATE_WITH_INPUT = ['exec.command_sessions', 'tools.removed_definition', 'tools.deferred_namespaces',
  'persistent_mode.turn_budget', 'directory', 'context', 'hooks.additional_context',
  'hooks.additional_context', UPDATE_NOTICE, 'link'];

function desktopRestartFrame(update, line, binding, previous) {
  const p = line.payload, state = p?.state;
  const notice = (...kinds) => hostInstructionMessage(line, update.turnId, kinds, true);
  const delta = line.type === 'world_state' && producerKeys(line, ['ordinal','timestamp','type','payload']) &&
    producerKeys(p, ['full', 'state']) && p.full === false;
  const sequence = update.receiptedUpdate ? UPDATE_WITH_INPUT : update.abrupt ? ABRUPT_FRAMES : RESTART_FRAMES;
  const frame = sequence[line.ordinal - update.startOrdinal - 1];
  switch (frame) {
    case 'hooks.additional_context': return notice(frame) && isValidNonReceiptHostHook(line, update.turnId, binding.sessionId);
    case 'combined': return notice(update.abrupt ? 'exec.command_sessions' : 'host_skills.instructions',
      'permissions.approved_command_prefix_saved', 'tools.deferred_namespaces');
    case 'directory': {
      const extra = update.receiptedUpdate ? ['top_level_tools'] :
        update.abrupt ? ['permissions'] : ['permissions', 'host_skills', 'top_level_tools'];
      if (!delta || !producerKeys(state, ['environments', 'persistent_turn_budget', 'tools', ...extra])) return false;
      const {permissions, persistent_turn_budget: budget, ...catalog} = state;
      const split = state => ({...line, payload: {full: false, state}});
      if (!producerKeys(budget, ['instructions','deadline']) || !instructionDigest(budget.instructions) ||
          !instructionDigest(budget.deadline) || !producerKeys(catalog.environments, ['subagents']) ||
          typeof catalog.environments.subagents !== 'string') return false;
      if (update.receiptedUpdate) {
        const entries = (map, valid) => map && typeof map === 'object' && !Array.isArray(map) &&
          Object.keys(map).length > 0 && Object.entries(map).every(([key, value]) => text(key) && valid(value));
        const removals = map => entries(map, value => value === null);
        return removals(catalog.tools) && entries(catalog.top_level_tools, removals);
      }
      return approvedPrefixDirectoryDelta(split({permissions})) && directoryDelta(split(catalog), false, true);
    }
    case 'context':
      return line.type === 'turn_context' && checkpointRootContext({...update, ...previous}, line, binding, update.previousContext);
    case UPDATE_NOTICE:
      return notice(UPDATE_NOTICE) && p.id.startsWith('msg_') && p.content[0].text === UPDATE_REVIEW_TEXT;
    case 'link': {
      const link = state?.additional_context?.[UPDATE_TRIGGER];
      return delta && producerKeys(state, ['additional_context']) && producerKeys(state.additional_context, [UPDATE_TRIGGER]) &&
        Array.isArray(link) && link.length === 2 && instructionDigest(link[0]) && link[1] === update.noticeId;
    }
    default: return frame !== undefined && notice(frame);
  }
}

function interruptionRecord(update, sourceRef, recordOffset, recordSha256) {
  return {section: update.trigger, type: 'host-interruption', controlDisposition: 'review-interrupted-effects',
    turnId: update.turnId, previousTurnId: update.previousTurn, previousStartOffset: update.previousStartOffset,
    startRef: update.startRef, startSha256: update.startHash, sourceRef, recordOffset, recordSha256,
    ...(update.noticeRef ? {messageSourceRef: update.noticeRef, messageSha256: update.noticeHash} : {}),
    ...(update.receiptAbsent ? {receiptAbsent: true, permissionDirectory: update.permissionDirectory} : {}),
    ...(update.abortRef ? {abortSourceRef: update.abortRef, abortSha256: update.abortHash} : {}),
    lastCall: update.lastCall, unansweredCalls: update.unanswered, businessEffects: update.businessEffects ?? 'unverified'};
}

function updateFrame(update, line, binding) {
  const p = line.payload, at = rolloutUtcTime(line.timestamp), kind = p?.internal_chat_message_metadata_passthrough?.content_item_kinds?.[0];
  if (!at || at < update.at || line.ordinal !== update.ordinal + 1 || line.ordinal - update.startOrdinal > 16) return false;
  const previous = {ordinal: update.ordinal, at: update.at};
  update.at = at; update.ordinal = line.ordinal;
  if (update.receiptAbsent || update.abrupt || update.receiptedUpdate) return desktopRestartFrame(update, line, binding, previous);
  if (update.context) {
    if (kind === UPDATE_NOTICE && hostInstructionMessage(line, update.turnId, [kind], true) &&
        p.content[0].text === UPDATE_TEXT) { update.notice = true; return true; }
    return kind === 'hooks.additional_context' && hostInstructionMessage(line, update.turnId, [kind], true);
  }
  if (line.type === 'turn_context') {
    if (!update.directory || !checkpointRootContext({...update, ...previous}, line, binding, update.previousContext)) return false;
    update.context = p;
    if (update.trigger === RESUME_TRIGGER) update.notice = true;
    return true;
  }
  if (update.directory) return false;
  if (line.type === 'world_state') {
    update.directory = producerKeys(line, ['ordinal','timestamp','type','payload']) && directoryDelta(line) &&
      (update.trigger === RESUME_TRIGGER ? Object.hasOwn(p.state, 'tools') :
        producerKeys(p.state, ['environments', 'host_skills', 'tools', 'top_level_tools']) &&
        producerKeys(p.state.environments, ['subagents']) && typeof p.state.environments.subagents === 'string');
    return update.directory;
  }
  return toolDirectoryFrame(line, update.turnId);
}

const TOOL_DIRECTORY_KINDS = new Set(['tools.incremental_update', 'tools.removed_definition', 'tools.deferred_namespaces']);

function toolDirectoryFrame(line, turnId, retry = false) {
  const p = line.payload, kind = p?.internal_chat_message_metadata_passthrough?.content_item_kinds?.[0];
  if (p?.type === 'additional_tools') {
    const m = line.metadata;
    return line.type === 'response_item' && producerKeys(line, ['timestamp','ordinal','type','payload','metadata']) &&
      producerKeys(m, ['client_authored','history_sequence','sampled_through_sequence']) && m.client_authored === false &&
      integer(m.history_sequence) && integer(m.sampled_through_sequence) && producerKeys(p, ['type','id','role','tools']) &&
      p.role === 'developer' && boundedText(p.id, 200) && Array.isArray(p.tools) && p.tools.length > 0 && p.tools.every(item =>
        producerKeys(item, ['type','name','description','tools']) && item.type === 'namespace' && boundedText(item.name, 200) &&
        Array.isArray(item.tools) && item.tools.every(tool => tool?.type === 'function' ||
          tool?.type === 'custom' && producerKeys(tool, ['type','name','description','format']) &&
          producerKeys(tool.format, ['type','syntax','definition']) && tool.format.type === 'grammar' &&
          boundedText(tool.name, 200) && text(tool.description) && text(tool.format.syntax) && text(tool.format.definition)));
  }
  return TOOL_DIRECTORY_KINDS.has(kind) &&
    (hostInstructionMessage(line, turnId, [kind], true) ||
      kind !== 'tools.deferred_namespaces' && (hostInstructionMessage(line, turnId, [kind], false) ||
       preContextDeveloperMessage(line, turnId, retry)));
}

function tokenCountEvent(line) {
  return line.type === 'event_msg' && line.payload?.type === 'token_count' &&
    producerKeys(line, ['timestamp','ordinal','type','payload']) && producerKeys(line.payload, ['type','info','rate_limits']);
}

function worldMatches(state, model, mode, cwd) {
  if (!state || typeof state !== 'object' || Array.isArray(state) ||
      Object.hasOwn(state, 'model') && state.model?.model !== model) return false;
  const collaboration = state.collaboration_mode;
  if (Object.hasOwn(state, 'collaboration_mode') && (collaboration?.mode !== mode ||
      Object.hasOwn(collaboration, 'model') && collaboration.model !== model)) return false;
  const local = state.environments?.environments?.local?.cwd;
  return local === undefined || text(local) && path.isAbsolute(local) && samePath(local, cwd);
}

// A full snapshot can precede the turn context. Use the same frame for the
// composer transition and its interruption proof. Permissions are checked in
// the common world-state path before the transition can be accepted.
function composerSnapshotAt(edge, line, binding) {
  const p = line.payload;
  if (line.type !== 'world_state' || p?.full !== true || !edge?.turnId || edge.queued ||
      edge.refresh || edge.prefixNotice || line.ordinal !== edge.ordinal + 1 ||
      !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) ||
      !executionIdsMatch(p, binding.sessionId, edge.turnId, edge.turnId)) return null;
  const at = rolloutUtcTime(line.timestamp);
  return at && at >= edge.at && worldMatches(p.state, edge.candidateModel, edge.mode, binding.cwd)
    ? at : null;
}

// Track the entire source root in order. Only the human / completion / Hook
// triplet needs retained rows. Any unrecognized record invalidates this proof.
function trackInterruptedRoot(activity, row, line, expected, sourceRef, pairedControl = false, snapshot = false) {
  const at = rolloutUtcTime(line.timestamp), p = line.payload, binding = activity.binding;
  if (!at || at < activity.at || line.ordinal !== activity.ordinal + 1) return false;
  activity.at = at; activity.ordinal = line.ordinal;
  if (pairedControl) return Boolean(activity.context && !activity.triplet);
  if (!activity.context) {
    if (line.type !== 'turn_context') return snapshot || toolDirectoryFrame(line, binding.turnId) || directoryDelta(line);
    activity.context = p.turn_id === binding.turnId && p.root_turn_id === binding.turnId && boundedText(p.model, 200);
    binding.model = p.model;
    return activity.context;
  }
  if (activity.triplet) {
    const {rows, receipt} = activity.triplet;
    rows.push(row);
    if (rows.length < 3) return true;
    activity.triplet = null;
    if (!recentCapturedInput(rows, binding, {recentReceipt: receipt, media: true}, recentReceiptMarker(binding, receipt), sourceRef)) return false;
    activity.epoch = receipt.epoch;
    return true;
  }
  if (line.type === 'response_item' && (typedHumanInput(p, binding.turnId) || capturedMediaInput(p, binding.turnId))) {
    if (expected?.turnId !== binding.turnId || !boundedText(expected.epoch, 200)) return false;
    activity.triplet = {rows: [row], receipt: expected};
    return true;
  }
  if (line.type === 'event_msg' && p.type === 'token_count') return tokenCountEvent(line);
  const kind = p?.internal_chat_message_metadata_passthrough?.content_item_kinds?.[0];
  if (['hooks.additional_context','additional_content.codex_apps_client_time_context','generic.turn_aborted'].includes(kind) &&
      hostInstructionMessage(line, binding.turnId, [kind], true)) return true;
  activity.work = true;
  return resumedOutput(row, line, binding);
}

function resumedOutput(row, line, execution) {
  const turn = execution.turnId, source = line.payload?.internal_chat_message_metadata_passthrough?.turn_id;
  return (source == null || source === turn) && (lateOriginOutput(row, execution, line) ||
    nativeExecutionRecord(line, execution, turn, turn, execution.model) || toolDirectoryFrame(line, turn) ||
    hostInstructionMessage(line, turn, ['hooks.additional_context'], true, true));
}

// No observation yet (undefined) differs from a contradiction (null).
// A later snapshot cannot reinstate a broken comparison.
function retainBaseline(previous, current) {
  if (current === undefined) return previous;
  return previous === undefined || current === previous ? current : null;
}

function worldPermissionHash(payload) {
  const permission = payload?.state?.permissions;
  return payload?.full === true && typeof permission?.instructions === 'string' &&
    Array.isArray(permission.approved_command_prefixes) &&
    permission.approved_command_prefixes.every(item => Array.isArray(item) && item.length > 0 && item.every(text))
    ? sha(permission) : null;
}

function compactionWorldMatches(line, binding, turn, model, mode, permissionsHash, root = turn) {
  const state = line.payload?.state;
  return line.type === 'world_state' && nativeExecutionRecord(line, binding, turn, root, model) &&
    state?.collaboration_mode?.mode === mode && state?.collaboration_mode?.model === model &&
    state?.permissions && sha(state.permissions) === permissionsHash;
}

function compactionEndMatches(line, binding, turn, markerMs, priorMs, root = turn) {
  const p = line.payload;
  return completedCompaction(line, binding.sessionId, turn) && executionIdsMatch(p, binding.sessionId, turn, root) &&
    integer(p.started_at_ms) && integer(p.completed_at_ms) &&
    p.started_at_ms <= markerMs && p.completed_at_ms >= priorMs && p.completed_at_ms <= Date.parse(line.timestamp);
}

// A repeated context may reconstruct the same root only inside this complete
// producer sequence. Keep replacement history opaque and compare the settings
// and context with the originals, including permission and collaboration fields.
function nextCheckpointRebuild(prior, line, binding, edge, permissionsHash, previousContext) {
  const p = line.payload, at = rolloutUtcTime(line.timestamp), n = prior?.step ?? 0;
  const turn = edge.turnId, model = edge.candidateModel, original = edge.context ?? previousContext;
  const root = edge.delegationRoot ?? turn;
  if (!p || typeof p !== 'object' || !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) ||
      !integer(line.ordinal) || !at || prior && (line.ordinal !== prior.ordinal + 1 || at < prior.at)) return false;
  if (n === 0) {
    const usage = p.latest_token_usage_record;
    if (line.type !== 'compacted' || !nativeExecutionRecord(line, binding, turn, root, original.model, edge.attribution) ||
        !nativeRootUsage({type: 'token_usage_record', payload: usage}, binding, turn, model, root) ||
        !edge.complete && (line.ordinal !== edge.ordinal + 1 || at < edge.at || sha(usage) !== edge.usageHash) ||
        (edge.delegationRoot ? !boundedText(p.compaction_response_id, 200) ||
          usage.response_id === p.compaction_response_id || sha(usage) !== edge.delegatedUsageHash :
          usage.response_id !== p.compaction_response_id &&
            !(edge.composerUsage && boundedText(p.compaction_response_id, 200) &&
              edge.composerUsage === sha(usage))) || !permissionsHash && !edge.firstPermissions ||
        !Object.entries(p.resume_metadata.previous_turn_settings).every(([key, value]) =>
          Object.hasOwn(original, key) && canonical(original[key]) === canonical(value))) return false;
  } else if (n === 1) {
    if (!compactionWorldMatches(line, binding, turn, model, edge.mode, permissionsHash, root)) return false;
  } else if (n === 2) {
    if (edge.complete ? line.type !== 'turn_context' || canonical(p) !== canonical(edge.context) :
        !checkpointRootContext({...edge, ordinal: prior.ordinal, at: prior.at}, line, binding, original)) return false;
  } else if (n === 3) {
    if (line.type !== 'event_msg' || p.type !== 'thread_settings_applied' ||
        !producerKeys(p, ['type', 'thread_id', 'thread_settings']) || p.thread_id !== binding.sessionId ||
        !p.thread_settings || !edge.settings || canonical(p.thread_settings) !== canonical(edge.settings)) return false;
  } else if (n === 4) {
    if (!tokenCountEvent(line)) return false;
  } else {
    if (!compactionEndMatches(line, binding, turn, prior.markerMs, prior.rowMs, root)) return false;
    return null;
  }
  return {step: n + 1, ordinal: line.ordinal, at, markerMs: prior?.markerMs ?? Date.parse(line.timestamp),
    rowMs: Date.parse(line.timestamp)};
}

// The new root can compact before its context using the preceding root's last usage sample.
function adoptedPreContextCompaction(rows, index, binding, {turn, previousContext, settings, usage, permissionsHash}) {
  if (!settings || !usage || !permissionsHash || index < 1 || index + 5 >= rows.length) return null;
  const frames = rows.slice(index - 1, index + 6).map(parseRow);
  const [start, compacted, world, context, applied, count, done] = frames;
  if (frames.some((line, i) => !line || line.ordinal !== start.ordinal + i)) return null;
  if (start.type !== 'event_msg' || start.payload?.type !== 'task_started' || start.payload.turn_id !== turn) return null;
  const previousModel = previousContext.model;
  const priorSettings = compacted.payload?.resume_metadata?.previous_turn_settings;
  if (compacted.type !== 'compacted' || !producerKeys(compacted, ['timestamp', 'ordinal', 'type', 'payload']) ||
      !nativeExecutionRecord(compacted, binding, turn, turn, previousModel, start.payload.turn_attribution) ||
      canonical(compacted.payload.latest_token_usage_record) !== canonical(usage) ||
      !boundedText(compacted.payload.compaction_response_id, 200) ||
      compacted.payload.compaction_response_id === usage.response_id || !Object.entries(priorSettings).every(([key, value]) =>
        Object.hasOwn(previousContext, key) && canonical(previousContext[key]) === canonical(value))) return null;
  const nextModel = context.payload?.model;
  const mode = start.payload.collaboration_mode_kind;
  if (world.payload?.full !== true || !compactionWorldMatches(world, binding, turn, nextModel, mode, permissionsHash) ||
      context.type !== 'turn_context' || context.payload?.turn_id !== turn ||
      !settingsInEffect(context.payload, {settings, mode, context: previousContext}) ||
      applied.type !== 'event_msg' || applied.payload?.type !== 'thread_settings_applied' ||
      applied.payload.thread_id !== binding.sessionId || canonical(applied.payload.thread_settings) !== canonical(settings) ||
      !tokenCountEvent(count) || !compactionEndMatches(done, binding, turn, Date.parse(compacted.timestamp), Date.parse(count.timestamp))) return null;
  return nextModel;
}

function nativeRootUsage(line, binding, turn, model, root = turn) {
  return line?.type === 'token_usage_record' && nativeExecutionRecord(line, binding, turn, root, model) &&
    (!Object.hasOwn(line.payload, 'model') || line.payload.model === model);
}

// The window and thread counters may start at different values. A full
// pair with different origins needs a second independent sample. A numeric
// offset learned on one machine is never an execution or capacity signal.
const USAGE_FIELDS = ['input_tokens', 'cached_input_tokens', 'cache_write_input_tokens',
  'output_tokens', 'reasoning_output_tokens', 'total_tokens'];
function completeCounts(row) {
  return row && typeof row === 'object' && !Array.isArray(row) &&
    Object.keys(row).length === USAGE_FIELDS.length && USAGE_FIELDS.every(key => integer(row[key]));
}
function sameIncrement(previous, current, usage) {
  return completeCounts(previous) && completeCounts(current) &&
    USAGE_FIELDS.every(key => current[key] - previous[key] === usage[key]);
}
// One independently identified foreign response can explain a stationary
// window when this model returns. It is never a source of remaining tokens.
function markCounterConflict(prior, usage) {
  if (!prior?.confirmed || prior.gap || prior.rollback) return prior;
  return {...prior, intervening: prior.intervening === undefined ? usage : null};
}

// Keep only the adjacent observation, the last confirmed counts and, after
// a regression, the reference to recover. A provisional spike or a change
// in window size cannot replace an established pair.
function advanceCounters(prior, measured, reported, window) {
  const {responseId, threadCounts} = measured;
  const counts = {threadCounts, reported};
  let rollback = prior?.rollback;
  if (!rollback && prior?.reported && (
      USAGE_FIELDS.some(key => threadCounts[key] < prior.threadCounts[key] || reported[key] < prior.reported[key]) ||
      measured.usage.total_tokens > 0 && (threadCounts.total_tokens === prior.threadCounts.total_tokens ||
        reported.total_tokens === prior.reported.total_tokens))) {
    rollback = prior.confirmed ?? (prior.window === window
      ? {threadCounts: prior.threadCounts, reported: prior.reported} : null);
  }
  // Do not infer a new origin across a gap in the paired samples.
  // Consecutive reports after a reconnect can establish a changed
  // offset, but only when the thread accounted for each response.
  const gap = prior?.gap ?? (prior?.confirmed && prior.reported &&
    !sameIncrement(prior.threadCounts, threadCounts, measured.usage) ? prior.confirmed : null);
  const basis = counterBasis(prior, measured, reported, window, rollback, gap);
  // A stationary report during a model conflict does not establish a new
  // origin. If the thread caught up exactly, allow the next complete pair
  // to corroborate it. A drop, missed pair or ambiguous increment cannot.
  const realigned = prior?.intervening && prior.window === window && !gap &&
    canonical(reported) === canonical(prior.reported) && canonical(reported) === canonical(threadCounts) &&
    canonical(measured.usage) !== canonical(prior.intervening);
  return {responseId, ...counts, window, counterBasis: basis, realigned,
    confirmed: basis === 'unconfirmed' ? prior?.confirmed : counts,
    gap: basis === 'unconfirmed' ? gap : null,
    rollback: basis === 'unconfirmed' ? rollback : null};
}

function counterBasis(prior, measured, reported, window, rollback, gap) {
  if (!completeCounts(reported)) return null;
  const equal = canonical(measured.threadCounts) === canonical(reported);
  if (!prior?.reported) return equal ? 'same-counters' : 'unconfirmed';
  // A different window is not a new execution. Retain the report as a
  // baseline until two adjacent readings agree on the current window.
  if (prior.window !== window) return 'unconfirmed';
  // A stale report from a counter that started ahead can exactly equal
  // today's thread total. Check both progressions before absolute equality.
  if (!prior.responseId || prior.responseId === measured.responseId || measured.usage.total_tokens === 0 ||
      !sameIncrement(prior.threadCounts, measured.threadCounts, measured.usage) ||
      !sameIncrement(prior.reported, reported, measured.usage)) return 'unconfirmed';
  // Two equally delayed reports can agree with each other after a gap,
  // even at absolute equality when the window originally started ahead.
  const origin = gap ?? rollback;
  // Enforce the confirmed offset across a rollback even at absolute equality.
  const preserveOffset = gap || !equal || (prior.confirmed && !prior.realigned);
  if (origin) {
    if (measured.threadCounts.total_tokens <= origin.threadCounts.total_tokens ||
        reported.total_tokens <= origin.reported.total_tokens ||
        USAGE_FIELDS.some(key => {
          const thread = measured.threadCounts[key] - origin.threadCounts[key];
          const report = reported[key] - origin.reported[key];
          return thread < 0 || report < 0 || (preserveOffset && thread !== report);
        })) return 'unconfirmed';
  }
  return equal ? 'same-counters' : 'matching-increments';
}

// A count may omit identity fields. Every field it does declare, including
// nested claims on info, must agree with the execution and its response.
function windowOwnerMatches(payload, session, turn, root, model, responseId) {
  return [payload, payload.info].every(part => part && typeof part === 'object' && !Array.isArray(part) &&
    executionIdsMatch(part, session, turn, root) &&
    (!Object.hasOwn(part, 'model') || part.model === model) &&
    (!Object.hasOwn(part, 'response_id') || part.response_id === responseId));
}

// A composer can compact just after a tool returns. Carry the exact sample
// across consecutive outputs only. Neither response ID may be recycled later
// in the retained turn, including across the checkpoint cursor.
function composerRebuildUsage(prior, seen, completions, row, line, binding, turn, model, hookAt) {
  const {type, payload, ordinal} = line;
  const usage = type === 'token_usage_record', marker = type === 'compacted';
  if (!prior && !usage) return null;
  const at = rolloutUtcTime(line.timestamp);
  if (!at || !integer(ordinal) || prior && (at < prior.at || ordinal !== prior.ordinal + 1)) return null;
  if (usage || marker) {
    const id = usage ? payload?.response_id : payload?.compaction_response_id;
    if (!boundedText(id, 200) || seen.has(id) ||
        usage && (!hookAt || at < hookAt || !nativeRootUsage(line, binding, turn, model))) return null;
    seen.add(id);
    if (usage) return {at, ordinal, hash: sha(payload)};
  }
  const output = type === 'response_item' &&
    ['function_call_output', 'custom_tool_call_output'].includes(payload?.type) &&
    boundedText(payload.call_id, 200) && retryRecordIsBenign(row, line) &&
    payload.internal_chat_message_metadata_passthrough?.turn_id === turn &&
    inputOwnerMatches(line, binding.sessionId, turn);
  // Independent completions can arrive before a tool reply. Carry only
  // sample continuity. Neither an edit nor a child exit settles its effects.
  const completed = completedFileChange(line, binding.sessionId, turn) ||
    completedSubagent(line, binding.sessionId, turn, hookAt);
  if (completed) {
    // A new sample or a compaction cannot revive a consumed notification.
    const key = completed.type + '/' + completed.id;
    if (completions.has(key)) return null;
    completions.add(key);
  }
  if (marker || tokenCountEvent(line) || output || completed || commandResult(line, binding.sessionId, turn)) {
    return {...prior, at, ordinal};
  }
  return null;
}

function rolloutUtcTime(value) {
  const match = typeof value === 'string' &&
    /^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,9}))?(?:Z|\+00:00)$/u.exec(value);
  if (!match) return null;
  const second = Date.parse(match[1] + 'Z');
  if (!integer(second) || new Date(second).toISOString().slice(0, 19) !== match[1]) return null;
  // UTC seconds and equally padded fractions sort without losing precision.
  return `${match[1]}.${(match[2] || '').padEnd(9, '0')}`;
}

// A running persistent turn can receive a new deadline without a new
// instruction set. Only the adjacent deadline digest belongs to this notice.
function deadlineDelta(state) {
  return producerKeys(state, ['persistent_turn_budget']) &&
    producerKeys(state.persistent_turn_budget, ['deadline']) && instructionDigest(state.persistent_turn_budget.deadline);
}

// Historical output before a late first input stays inside the verified prefix.
// This is not the benign-append policy: metadata here grants no new authority.
function lateOriginOutput(row, binding, line = parseRow(row)) {
  const value = line?.payload;
  if (directoryDelta(line)) return true;
  if (Object.hasOwn(value || {}, 'turn_id') && value.turn_id !== binding.turnId ||
      Object.hasOwn(value || {}, 'thread_id') && value.thread_id !== binding.sessionId) return false;
  if (retryRecordIsBenign(row, line)) return true;
  if (line?.type === 'event_msg') return value?.type === 'item_completed' &&
    value.thread_id === binding.sessionId && value.turn_id === binding.turnId &&
    ['Reasoning', 'AgentMessage', 'SubAgentActivity', 'CommandExecution', 'McpToolCall', 'FileChange'].includes(value.item?.type) &&
    boundedText(value.item.id, 200) && integer(value.started_at_ms) && integer(value.completed_at_ms) &&
    value.completed_at_ms >= value.started_at_ms;
  if (line?.type === 'response_item') return value?.type === 'agent_message' &&
    !Object.hasOwn(value, 'role') && boundedText(value.id, 200) &&
    boundedText(value.author, 200) && boundedText(value.recipient, 200) &&
    value.internal_chat_message_metadata_passthrough?.turn_id === binding.turnId &&
    Array.isArray(value.content) && value.content.length > 0 &&
    value.content.every(item => ['input_text', 'encrypted_content'].includes(item?.type));
  if (line?.type === 'inter_agent_communication_metadata') return value?.trigger_turn === false &&
    Object.keys(value).join(',') === 'trigger_turn';
  return environmentDelta(line);
}

// Only the verified host-authored reasoning control is supported. It is
// ordered source evidence, never a human instruction or authority to act.
// The 200-character bound is local; callers must review custom value semantics.
function configurationUpdate(line) {
  const p = line?.payload;
  const {client_authored: clientAuthored, harness_authored_configuration: hostAuthored, ...metadata} = line?.metadata ?? {};
  return line?.type === 'response_item' && p?.type === 'configuration_update' &&
    producerKeys(p, ['reasoning', 'type']) && producerKeys(p.reasoning, ['effort']) &&
    boundedText(p.reasoning.effort, 200) && clientAuthored === false && hostAuthored === true &&
    Object.entries(metadata).every(([key, value]) => {
      // Keep unfamiliar search states unresolved until their producer is verified.
      if (key === 'model_search_state') return value === 'unused';
      return (key === 'history_sequence' || key === 'sampled_through_sequence') && integer(value);
    });
}

function originMatcher(line, prior, binding, promptHash, retainedEnd = 0, restart = false) {
  const root = prior?.payload.root_turn_id || line.payload.root_turn_id;
  const contextAt = Date.parse(line.timestamp);
  const activeContextAt = rolloutUtcTime(line.timestamp);
  const start = prior?.payload, attribution = start?.turn_attribution;
  const startAt = prior && rolloutUtcTime(prior.timestamp);
  const toolTurn = attribution?.turn_trigger === 'app_tool_send_message' &&
    attribution.turn_id === binding.turnId && attribution.root_turn_id === root &&
    attribution.parent_turn_id === root && attribution.initiating_agent_path === null &&
    executionIdsMatch(attribution, binding.sessionId, binding.turnId, root) &&
    executionIdsMatch(start, binding.sessionId, binding.turnId, root) && integer(prior.ordinal) &&
    prior.ordinal + 1 === line.ordinal && startAt && activeContextAt && startAt <= activeContextAt;
  const messageIds = new Set();
  let awaitingCompletion = null;
  return (row, candidate) => {
    // A retained cursor starts at the context. Reuse only the originally verified bytes.
    const inPrefix = !prior && row.offset + row.bytes.length + 1 <= retainedEnd;
    const value = candidate?.payload;
    if (awaitingCompletion) {
      const sent = awaitingCompletion;
      awaitingCompletion = null;
      const item = value?.item, at = rolloutUtcTime(candidate?.timestamp);
      return (toolTurn || inPrefix) && candidate?.type === 'event_msg' && value?.type === 'item_completed' &&
        candidate.ordinal === sent.ordinal + 1 && at && at >= sent.at &&
        value.thread_id === binding.sessionId && value.turn_id === binding.turnId &&
        executionIdsMatch(value, binding.sessionId, binding.turnId, root) &&
        integer(value.started_at_ms) && integer(value.completed_at_ms) && value.started_at_ms <= value.completed_at_ms &&
        item?.type === 'FunctionCallOutput' && producerKeys(item, ['type', 'id', 'namespace', 'name', 'output'], ['kind']) &&
        (!Object.hasOwn(item, 'kind') || item.kind === 'delegation') &&
        ['id', 'namespace', 'name', 'output'].every(key => item[key] === sent.payload[key]) ? null : false;
    }
    if (candidate?.type === 'response_item' && nativeTaskOutput(value)) {
      const at = rolloutUtcTime(candidate.timestamp);
      if (!(toolTurn || inPrefix) || !boundedText(root, 200) || root === binding.turnId ||
          !executionIdsMatch(line.payload, binding.sessionId, binding.turnId, root) ||
          !producerKeys(value, ['type', 'id', 'name', 'namespace', 'output', 'internal_chat_message_metadata_passthrough']) ||
          root !== line.payload.root_turn_id || !activeContextAt || !at || at < activeContextAt ||
          !integer(candidate.ordinal) || candidate.ordinal <= line.ordinal || !candidate.metadata ||
          value.name !== 'send_message_to_thread' || !taskMessage(candidate, binding.sessionId, binding.turnId, root) ||
          messageIds.has(value.id)) return false;
      messageIds.add(value.id);
      awaitingCompletion = {payload: value, ordinal: candidate.ordinal, at};
      return null;
    }
    if (goalSourceControl(candidate, binding, binding.turnId, contextAt)) return null;
    if (candidate?.type === 'response_item') {
      const payload = candidate.payload;
      if (payload?.type === 'message' && payload.role === 'user' &&
          (typedAmbient(candidate, binding.turnId, activeContextAt) || goalRuntimeContext(payload, binding.turnId))) return null;
      if (claimedPageSelection(payload)) return false;
      if (payload?.type === 'message' && payload.role === 'developer') return null;
    }
    if (candidate?.type === 'event_msg' && candidate.payload?.type === 'token_count' &&
        (!Object.hasOwn(candidate.payload, 'turn_id') || candidate.payload.turn_id === binding.turnId) ||
        candidate?.type === 'token_usage_record' && candidate.payload?.turn_id === binding.turnId) return null;
    if (completedCompaction(candidate, binding.sessionId, binding.turnId)) return null;
    // Locate only. The full scan checks the adjacent producer and digest.
    if ((restart || inPrefix) && candidate?.type === 'world_state' && value?.full === false &&
        (deadlineDelta(value.state) || producerKeys(value.state, ['tools','top_level_tools']) &&
          directoryDelta(candidate, false, true))) return null;
    if (configurationUpdate(candidate) && integer(contextAt) &&
        integer(Date.parse(candidate.timestamp)) && Date.parse(candidate.timestamp) >= contextAt) return null;
    // Initial settings may precede the first input. Locate only within this
    // bound thread/context; the input scan still retains the full control digest.
    const settings = candidate?.payload?.thread_settings;
    if (candidate?.type === 'event_msg' && candidate.payload?.type === 'thread_settings_applied' &&
        candidate.payload.thread_id === binding.sessionId &&
        (!Object.hasOwn(candidate.payload, 'turn_id') || candidate.payload.turn_id === binding.turnId) &&
        text(settings?.model) && settings.model === line.payload.model &&
        text(settings.cwd) && path.isAbsolute(settings.cwd) && samePath(settings.cwd, binding.cwd)) return null;
    if (inputHash(candidate, binding, promptHash) === promptHash) {
      return attribution?.turn_trigger !== 'app_tool_send_message' || toolTurn && messageIds.size > 0;
    }
    // Same-turn history before the first Hook input is still source-bound.
    // No human match is supplied: this cannot skip an uncovered UI input.
    const at = Date.parse(candidate?.timestamp);
    if (boundedText(root, 200) && (!Object.hasOwn(line.payload, 'root_turn_id') || line.payload.root_turn_id === root) &&
        integer(contextAt) && integer(at) && at >= contextAt &&
        nativeExecutionRecord(candidate, binding, binding.turnId, root, line.payload.model,
          prior?.payload.turn_attribution, null, !prior && line.payload.root_turn_id === root)) return null;
    if ((!directoryDelta(candidate) || integer(contextAt) && integer(at) && at >= contextAt) &&
        lateOriginOutput(row, binding)) return null;
    if (candidate?.type === 'turn_context' && candidate.payload?.turn_id === binding.turnId &&
        candidate.payload.model === line.payload.model && text(candidate.payload.cwd) && text(line.payload.cwd) &&
        samePath(candidate.payload.cwd, line.payload.cwd)) return null;
    // Do not jump over a rejected input/control to a later repeated context.
    return false;
  };
}

function retryOrigin(rows, binding, promptHash, retained) {
  let prior = null;
  for (let index = 0; index + 1 < rows.length; index++) {
    const line = parseRow(rows[index]);
    if (line?.type === 'event_msg' && line.payload?.type === 'task_started' && line.payload.turn_id === binding.turnId) prior = line;
    if (line?.type !== 'turn_context' || line.payload?.turn_id !== binding.turnId) continue;
    const match = originMatcher(line, prior, binding, promptHash,
      retained?.anchorOffset === rows[index].offset ? retained.endOffset : 0);
    for (let next = index + 1; next < rows.length; next++) {
      const result = match(rows[next], parseRow(rows[next]));
      if (result !== null) return result ? index : -1;
    }
  }
  return -1;
}

// Keep the original input prefix separate from a receipt-accepted execution
// turn (for example retained-input recovery). Only the saved receipt supplies
// that starting turn; a trigger claim or latest context alone cannot.
function capacityRetry(rows, origin, binding, host, promptHash, sourceRef, captured = [promptHash], accepted = null, recovered = [], unchanged = false) {
  if (origin < 0) return empty('capacity-retry-original-input-unavailable');
  const execution = accepted || binding;
  const start = accepted ? rows.findIndex((row, index) => {
    const line = index >= origin ? parseRow(row) : null;
    return line?.type === 'turn_context' && line.payload?.turn_id === execution.turnId && line.payload.model === execution.model;
  }) : origin;
  if (start < 0) return empty('capacity-retry-accepted-execution-unavailable');
  let turn = execution.turnId;
  let inputTurn = binding.turnId;
  let model = execution.model;
  let completedAt = null;
  let pending = null;
  let boundaryAt = Date.parse(parseRow(rows[start]).timestamp);
  let retryCount = 0;
  let retryOffset = null;
  const visited = new Set([turn]);
  let inputIndex = 0;
  let inputContextAt = Date.parse(parseRow(rows[origin]).timestamp);
  for (let index = origin; index < rows.length; index++) {
    const line = parseRow(rows[index]);
    if (!line) return empty('invalid-complete-tail-record');
    const payload = line.payload;
    if (goalSourceControl(line, binding, inputTurn, inputContextAt)) continue;
    if (line.type === 'response_item' && payload?.role === 'user') {
      if (inputHash(line, {...binding, turnId: inputTurn}, captured[inputIndex]) !== captured[inputIndex++]) return empty('capacity-retry-input-or-interruption-conflict');
      continue;
    }
    if (line.type === 'event_msg' && (payload?.type === 'user_message' || NATIVE_INTERRUPTION_EVENTS.has(payload?.type))) {
      if (index < start && recovered.includes(rows[index].offset)) continue;
      return empty('capacity-retry-input-or-interruption-conflict');
    }
    if (line.type === 'turn_context') {
      if (!text(payload?.turn_id) || !text(payload.model) || !text(payload.cwd) ||
          !samePath(payload.cwd, binding.cwd) || !integer(Date.parse(line.timestamp))) {
        return empty('capacity-retry-context-mismatch');
      }
      if (index === origin && payload.model !== binding.model) return empty('capacity-retry-context-mismatch');
      inputTurn = payload.turn_id;
      inputContextAt = Date.parse(line.timestamp);
      if (index < start) continue;
      if (index === start && payload.model !== execution.model ||
          payload.turn_id !== (pending || turn) || completedAt !== null) {
        return empty('capacity-retry-turn-conflict');
      }
      if (pending && Date.parse(line.timestamp) < boundaryAt) return empty('capacity-retry-order-conflict');
      turn = payload.turn_id;
      model = payload.model;
      pending = null;
      continue;
    }
    if (index < start) continue;
    if (line.type !== 'event_msg') continue;
    if (payload?.type === 'model_rerouted' && text(payload.to_model)) model = payload.to_model;
    if (payload?.type === 'task_complete') {
      const at = Date.parse(line.timestamp);
      if (pending || completedAt !== null || !provedCapacityFailure(payload, binding, turn) ||
          !integer(at) || at < boundaryAt) return empty('capacity-retry-failure-unproven');
      completedAt = at;
    }
    if (payload?.type === 'task_started') {
      const attribution = payload.turn_attribution;
      const next = payload.turn_id;
      const at = Date.parse(line.timestamp);
      if (completedAt === null || pending || !boundedText(next, 200) || visited.has(next) ||
          payload.root_turn_id !== next || attribution?.turn_id !== next ||
          attribution.root_turn_id !== next || !['capacity_retry_automatic', 'capacity_retry_manual', 'resume_interrupted_task'].includes(attribution.turn_trigger) ||
          attribution.parent_turn_id !== null || attribution.initiating_agent_path !== null ||
          !integer(at) || at < completedAt || ++retryCount > 64) return empty('capacity-retry-start-unproven');
      pending = next;
      visited.add(next);
      completedAt = null;
      boundaryAt = at;
      retryOffset = rows[index].offset;
    }
  }
  if (inputIndex !== captured.length || !retryCount && !unchanged || pending || completedAt !== null || turn !== host.turnId || model !== host.model) {
    return empty('capacity-retry-current-turn-unproven');
  }
  return {state: 'observed', reason: 'native-automatic-capacity-retry',
    originalTurnId: binding.turnId, acceptedExecutionTurnId: execution.turnId, retryCount,
    conditions: {threadId: binding.sessionId, turnId: turn, model, hostVersion: host.hostVersion},
    sourceRef: `${sourceRef}#byte=${retryOffset}`, hostSourceRef: host.sourceRef};
}


// Native task transport is data, not human input or an authority grant.
function nativeTaskOutput(payload) {
  return payload?.type === 'function_call_output' && payload.namespace === 'codex_app' &&
    !Object.hasOwn(payload, 'call_id') && ['create_thread', 'send_message_to_thread'].includes(payload.name);
}

function taskMessage(line, session, turnId, root) {
  const {payload, metadata} = line;
  if (!nativeTaskOutput(payload) || Object.hasOwn(payload, 'role') ||
      !boundedText(payload.id, 200) ||
      payload.internal_chat_message_metadata_passthrough?.turn_id !== turnId ||
      !executionIdsMatch(payload, session, turnId, root) ||
      !executionIdsMatch(payload.internal_chat_message_metadata_passthrough, session, turnId, root) ||
      typeof payload.output !== 'string' || Buffer.byteLength(payload.output, 'utf8') > MAX_NATIVE_MEDIA_BYTES) return null;
  // Older continuations omit the outer envelope. When present it must
  // identify the same delivery on both the read and checkpoint paths.
  const sender = metadata?.sender_user_messages;
  if (Object.hasOwn(line, 'metadata') && (metadata?.client_authored !== false ||
      sender?.receiver_turn_id !== turnId || sender.receiver_message_id !== payload.id)) return null;
  const wrapper = new RegExp(`^<codex_delegation>\\s*<source_thread_id>(${UUID})</source_thread_id>` +
    '\\s*<input>([\\s\\S]*)</input>\\s*</codex_delegation>$', 'u').exec(payload.output.trim());
  return wrapper && wrapper[1] !== session && wrapper[2].trim()
    ? {declaredSourceThreadId: wrapper[1], text: wrapper[2]} : null;
}

// Surface only the task text delivered here. The sender's history, app
// tool responses and other conversations are outside this input snapshot.
function inboundTaskData(line, session, turn, context, start, beforeInput) {
  if (line.payload.name !== 'send_message_to_thread' || context?.turn_id !== turn) return null;
  const root = start?.root_turn_id ?? context.root_turn_id;
  if (!boundedText(root, 200) || !executionIdsMatch(context, session, turn, root)) return null;
  // At the receipt origin the scan starts at turn_context. originMatcher
  // already checked this delivery and its adjacent completion together.
  if (beforeInput) return line.metadata && root !== turn ? taskMessage(line, session, turn, root) : null;
  const attr = start?.turn_attribution;
  if (attr?.turn_trigger !== 'app_tool_send_message' || start.turn_id !== turn ||
      !executionIdsMatch(start, session, turn, root) || attr.turn_id !== turn ||
      !executionIdsMatch(attr, session, turn, root) ||
      attr.root_turn_id !== root || attr.initiating_agent_path !== null ||
      !boundedText(attr.parent_turn_id, 200) || attr.parent_turn_id === turn) return null;
  return taskMessage(line, session, turn, root);
}

// This proof starts at the saved execution, retaining the same human origin.
// It composes only native app-message and unchanged narrow capacity edges.
function appToolContinuation(rows, origin, binding, host, promptHash, sourceRef, captured, accepted, recovered, scan) {
  const reject = () => empty('native-tool-continuation-unproven');
  if (origin < 0) return reject();
  const execution = accepted || binding;
  const start = rows.findIndex((row, index) => {
    const line = index >= origin ? parseRow(row) : null;
    return line?.type === 'turn_context' && line.payload?.turn_id === execution.turnId &&
      line.payload.model === execution.model;
  });
  if (start < 0) return reject();
  let turn = execution.turnId, model = execution.model, root = turn;
  // The cursor starts at turn_context. Its task_started can be outside
  // this range. Only the checked incoming pair can bind a different root.
  if (start === origin && turn === binding.turnId && scan?.cursor?.anchorOffset === rows[start].offset &&
      scan.controls.some(item => item.type === 'app-delegation' && item.turnId === turn)) {
    root = parseRow(rows[start]).payload.root_turn_id;
    if (!boundedText(root, 200)) return reject();
  }
  for (let index = origin; index < start; index++) {
    const line = parseRow(rows[index]), value = line?.payload;
    if (line?.type === 'event_msg' && value?.type === 'task_started' && value.turn_id === turn) {
      const attribution = value.turn_attribution;
      if (!boundedText(value.root_turn_id, 200) || attribution?.turn_id !== turn ||
          !executionIdsMatch(value, binding.sessionId, turn, value.root_turn_id) ||
          !executionIdsMatch(attribution, binding.sessionId, turn, value.root_turn_id) ||
          attribution.root_turn_id !== value.root_turn_id || attribution.initiating_agent_path !== null) return reject();
      root = value.root_turn_id;
    }
  }
  let inputTurn = binding.turnId, inputIndex = 0, completed = null, pending = null;
  let needsMessage = false, messageSeen = false, edges = 0, tools = 0, retries = 0, firstToolOffset = null;
  let boundaryAt = Date.parse(parseRow(rows[start]).timestamp);
  const visited = new Set([turn]), messageIds = new Set();
  let inputContextAt = Date.parse(parseRow(rows[origin]).timestamp);
  for (let index = origin; index < rows.length; index++) {
    const row = rows[index], line = parseRow(row), value = line?.payload;
    if (!line) return reject();
    if (goalSourceControl(line, binding, inputTurn, inputContextAt)) continue;
    if (line.type === 'response_item' && value?.role === 'user') {
      if (inputHash(line, {...binding, turnId: inputTurn}, captured[inputIndex]) !== captured[inputIndex++]) return reject();
      continue;
    }
    if (line.type === 'event_msg' && (value?.type === 'user_message' || NATIVE_INTERRUPTION_EVENTS.has(value?.type))) {
      if (index < start && recovered.includes(row.offset)) continue;
      return reject();
    }
    if (line.type === 'turn_context') {
      if (!text(value?.turn_id) || !text(value.model) || !text(value.cwd) ||
          !samePath(value.cwd, binding.cwd) || !integer(Date.parse(line.timestamp))) return reject();
      inputTurn = value.turn_id;
      inputContextAt = Date.parse(line.timestamp);
      if (index < start) continue;
      if (index === start && value.model !== execution.model ||
          value.turn_id !== (pending?.turnId || turn) || completed !== null ||
          !executionIdsMatch(value, binding.sessionId, pending?.turnId || turn, pending?.root || root) ||
          pending && Date.parse(line.timestamp) < boundaryAt) return reject();
      if (pending) {
        turn = pending.turnId; root = pending.root; needsMessage = pending.tool; messageSeen = false;
      }
      model = value.model; pending = null;
      continue;
    }
    if (index < start) continue;
    if (line.type === 'response_item' && nativeTaskOutput(value)) {
      if (!taskMessage(line, binding.sessionId, turn, root) || messageIds.has(value.id) ||
          pending || completed !== null) return reject();
      messageIds.add(value.id);
      if (needsMessage) {
        if (value.name !== 'send_message_to_thread') return reject();
        messageSeen = true;
      }
    }
    if (line.type !== 'event_msg') continue;
    if (value?.type === 'model_rerouted' && text(value.to_model)) model = value.to_model;
    if (value?.type === 'task_complete') {
      const at = Date.parse(line.timestamp);
      if (pending || completed || needsMessage && !messageSeen || value.turn_id !== turn ||
          !executionIdsMatch(value, binding.sessionId, turn, root) ||
          value.root_turn_id !== root || !integer(at) || at < boundaryAt) return reject();
      completed = {at, error: value.error};
    }
    if (value?.type === 'task_started') {
      const attribution = value.turn_attribution, next = value.turn_id, at = Date.parse(line.timestamp);
      if (!completed || pending || !boundedText(next, 200) || visited.has(next) ||
          attribution?.turn_id !== next || !boundedText(value.root_turn_id, 200) ||
          !executionIdsMatch(value, binding.sessionId, next, value.root_turn_id) ||
          !executionIdsMatch(attribution, binding.sessionId, next, value.root_turn_id) ||
          attribution.root_turn_id !== value.root_turn_id || attribution.initiating_agent_path !== null ||
          !integer(at) || at < completed.at || ++edges > 64) return reject();
      const tool = attribution.turn_trigger === 'app_tool_send_message';
      if (tool) {
        if (completed.error != null || !boundedText(attribution.parent_turn_id, 200) ||
            attribution.parent_turn_id === next) return reject();
        tools++; firstToolOffset ??= row.offset;
      } else {
        if (!['capacity_retry_automatic', 'capacity_retry_manual', 'resume_interrupted_task'].includes(attribution.turn_trigger) ||
            value.root_turn_id !== next || attribution.parent_turn_id !== null ||
            completed.error?.codex_error_info !== 'server_overloaded' ||
            completed.error.message !== CAPACITY_MESSAGE) return reject();
        retries++;
      }
      pending = {turnId: next, root: value.root_turn_id, tool};
      visited.add(next); completed = null; boundaryAt = at;
    }
  }
  if (inputIndex !== captured.length || !tools || pending || completed ||
      needsMessage && !messageSeen || turn !== host.turnId || model !== host.model) return reject();
  return {state: 'observed', reason: 'native-app-tool-continuation',
    originalTurnId: binding.turnId, acceptedExecutionTurnId: execution.turnId,
    toolContinuationCount: tools, retryCount: retries,
    conditions: {threadId: binding.sessionId, turnId: turn, model, hostVersion: host.hostVersion},
    sourceRef: `${sourceRef}#byte=${firstToolOffset}`, hostSourceRef: host.sourceRef};
}

function continuationAssociation(rows, origin, binding, host, promptHash, sourceRef, captured = [promptHash], accepted, recovered = [], scan = null) {
  const retry = capacityRetry(rows, origin, binding, host, promptHash, sourceRef, captured, accepted, recovered);
  if (retry.state === 'observed' || !rows.some(row => {
    const line = parseRow(row);
    return line?.type === 'event_msg' && line.payload?.type === 'task_started' &&
      line.payload.turn_attribution?.turn_trigger === 'app_tool_send_message';
  })) return retry;
  return appToolContinuation(rows, origin, binding, host, promptHash, sourceRef, captured, accepted, recovered, scan);
}

// Prove only the native execution edge. The source context remains pending
// until explicit reconciliation; its meaning/authority is still caller review.
// This edge is neither a human composer turn nor a capacity failure retry.
// Recognize recorded host data inside a same-execution origin or Goal proof.
// These snapshots/output records do not grant permission, restore a turn, or
// enter the global benign-append policy. Source bytes remain cursor-bound.
function turnIdsMatch(payload, session, turn) {
  return (!Object.hasOwn(payload, 'thread_id') || payload.thread_id === session) &&
    (!Object.hasOwn(payload, 'session_id') || payload.session_id === session) &&
    (!Object.hasOwn(payload, 'turn_id') || payload.turn_id === turn);
}

function executionIdsMatch(payload, session, turn, root) {
  return turnIdsMatch(payload, session, turn) &&
    (!Object.hasOwn(payload, 'root_turn_id') || payload.root_turn_id === root);
}

// A matching prompt cannot erase conflicting ownership on the message,
// its parts or a retained copy. Apply this to every page and receipt lookup.
function inputOwnerMatches(line, session, turn, root = turn) {
  const p = line.payload, meta = p.internal_chat_message_metadata_passthrough;
  const retained = line.metadata?.retained_source;
  const owned = item => item && executionIdsMatch(item, session, turn, root);
  return owned(p) && (!meta || owned(meta)) &&
    (p.role !== 'user' || declaredUserPartsMatch(p, owned)) &&
    (retained == null || retained.id?.turn_id === turn && retained.id.role === p.role &&
      boundedText(p.id, 200) && retained.id.message_id === p.id && owned(retained) && owned(retained.id));
}

// A Hook can match plain text without part metadata. Any supplied attribution
// must still describe this input, including inputs split into multiple parts.
function declaredUserPartsMatch(payload, owned = () => true) {
  const {content, internal_chat_message_metadata_passthrough: meta} = payload;
  const {content_item_kinds: kinds, content_item_metadata: origins} = meta ?? {};
  if (!Array.isArray(content) || !content.every(part =>
    part && typeof part === 'object' && !Array.isArray(part) && owned(part))) return false;
  // Some Desktop builds attribute only the paired display tags to the host.
  // Keep the full record for review. No tag or displayed path grants access.
  if (Array.isArray(kinds) && kinds.includes('images.wrapper')) {
    return wrappedImage(content) && kinds.length === content.length &&
      Array.isArray(origins) && origins.length === content.length &&
      content.every((part, i) => {
        if (i === 0 || i % 3 === 2) {
          const body = i === 0 ? producerKeys(part, ['type', 'text']) :
            producerKeys(part, ['type', 'image_url'], ['detail']) &&
            (!Object.hasOwn(part, 'detail') || part.detail === 'original');
          return body && kinds[i] === (i === 0 ? 'user.text' : 'user.image') &&
            producerKeys(origins[i], ['provenance']) && producerKeys(origins[i].provenance, ['type']) &&
            origins[i].provenance.type === 'user';
        }
        return kinds[i] === 'images.wrapper' && producerKeys(part, ['type', 'text']) &&
          (i % 3 === 0 || part.text.startsWith(`<image name=[Image #${(i + 2) / 3}]`)) &&
          isNonHookHostAttribution([origins[i]]);
      });
  }
  return (kinds === undefined || Array.isArray(kinds) && kinds.length === content.length &&
      kinds.every((kind, i) => kind === 'user.text' && content[i]?.type === 'input_text' ||
        kind === 'user.image' && content[i]?.type === 'input_image')) &&
    (origins === undefined || Array.isArray(origins) && origins.length === content.length &&
      origins.every(item => item?.provenance?.type === 'user' && owned(item) && owned(item.provenance)));
}

function nativeExecutionRecord(line, binding, turn, root, model, attribution, human, anchor) {
  const p = line.payload;
  if (configurationUpdate(line)) return true;
  if (directoryDelta(line)) return true;
  if (!p || typeof p !== 'object' || Array.isArray(p)) return false;
  if (!executionIdsMatch(p, binding.sessionId, turn, root)) return false;
  const object = value => value && typeof value === 'object' && !Array.isArray(value);
  const sameExecution = p.thread_id === binding.sessionId && p.turn_id === turn;
  if (line.type === 'token_usage_record') {
    return sameExecution && p.session_id === binding.sessionId && p.root_turn_id === root &&
      boundedText(p.response_id, 200) && completeCounts(p.usage) &&
      completeCounts(p.turn_token_usage) && completeCounts(p.thread_token_usage);
  }
  if (line.type === 'event_msg' && p.type === 'thread_settings_applied') {
    const settings = p.thread_settings;
    // Other settings are recorded environment changes, never Accord authority.
    return p.thread_id === binding.sessionId && (!Object.hasOwn(p, 'turn_id') || p.turn_id === turn) &&
      object(settings) && settings.model === model && text(settings.cwd) && samePath(settings.cwd, binding.cwd);
  }
  if (line.type === 'compacted') {
    const resume = p.resume_metadata, a = resume?.turn_attribution;
    // A retained anchor can omit the earlier start. Reuse only its already
    // accepted execution and explicit context root; do not invent an edge.
    const anchorMatch = anchor && a?.turn_id === turn && a.root_turn_id === root &&
      a.initiating_agent_path === null && (root === turn
        ? a.parent_turn_id === null && ['composer', 'send_user_message_async_question'].includes(a.turn_trigger)
        : a.turn_trigger === 'goal' && boundedText(a.parent_turn_id, 200) && a.parent_turn_id !== turn);
    // Explicit null/missing resume identity is not evidence of this execution.
    // Replacement history is preserved data, not a new input or recovery source.
    return object(resume) && resume.multi_agent_version === 'v2' && resume.last_started_turn_id === turn &&
      (attribution ? canonical(a) === canonical(attribution) : anchorMatch) &&
      resume.previous_turn_settings?.model === model && Array.isArray(p.replacement_history) &&
      Array.isArray(p.replacement_history_metadata) &&
      p.replacement_history.length === p.replacement_history_metadata.length && object(p.retained_context);
  }
  if (line.type === 'world_state') {
    // Full snapshots may also be initial context, not just compaction output.
    const state = p.state, local = state?.environments?.environments?.local;
    return p.full === true && object(state) && state.model?.model === model && object(local) &&
      text(local.cwd) && samePath(local.cwd, binding.cwd);
  }
  if (line.type !== 'event_msg' || p.type !== 'item_completed' || !sameExecution ||
      !boundedText(p.item?.id, 200) || !integer(p.started_at_ms) || !integer(p.completed_at_ms) ||
      p.completed_at_ms < p.started_at_ms) return false;
  const item = p.item;
  if (item.type === 'UserMessage') {
    // UI item IDs differ from source IDs. Require the nearest covered typed
    // input in this turn, exact text parts, and one consumption before reset.
    if (human && Array.isArray(item.content) && capturedMediaInput(human, turn)) return mediaCompletion(item.content, human.content);
    return human && Array.isArray(item.content) && item.content.length === human.content.length &&
      item.content.every((part, index) => part?.type === 'text' && typeof part.text === 'string' &&
        part.text === human.content[index].text && Array.isArray(part.text_elements) && part.text_elements.length === 0);
  }
  if (item.type === 'CollabAgentToolCall') return item.tool === 'wait' && item.status === 'completed' &&
    item.sender_thread_id === binding.sessionId && Array.isArray(item.receiver_thread_ids) && Array.isArray(item.receiver_agents);
  if (item.type !== 'Extension') return false;
  return item.kind === 'clock.sleep' ? integer(item.durationMs) && item.durationMs >= 0
    : item.kind === 'web.search' && ['search', 'openPage', 'findInPage'].includes(item.action?.type);
}

function goalChain(rows, binding, host, sourceRef, scan, accepted = null) {
  const reject = () => empty('native-goal-continuation-unproven');
  if (!scan || scan.state !== 'observed' || !scan.latestInputReconciled) return reject();
  const execution = accepted || binding;
  const start = rows.findIndex(row => {
    const line = parseRow(row), p = line?.payload;
    return line?.type === 'turn_context' && p.turn_id === execution.turnId && p.model === execution.model;
  });
  if (start < 0) return reject();
  const priorStart = rows.slice(0, start).map(parseRow).findLast(line =>
    line?.type === 'event_msg' && line.payload?.type === 'task_started' && line.payload.turn_id === execution.turnId);
  const contextRoot = parseRow(rows[start]).payload.root_turn_id;
  const anchorRoot = !priorStart && execution.turnId === binding.turnId &&
    scan.cursor?.anchorOffset === rows[start].offset && boundedText(contextRoot, 200) ? contextRoot : null;
  let root = priorStart?.payload.root_turn_id || anchorRoot || execution.turnId;
  if (!boundedText(root, 200)) return reject();
  let turn = execution.turnId, model = execution.model, boundary = Date.parse(parseRow(rows[start]).timestamp);
  let completed = null, pending = null, needsGoal = false, needsRootGoal = false, edges = 0, edgeOffset = null, rootEdge = false;
  let attribution = priorStart?.payload.turn_attribution, human = null;
  const visited = new Set([turn, root]);
  if (!integer(boundary)) return reject();
  for (let index = start; index < rows.length; index++) {
    const row = rows[index], line = parseRow(row), p = line?.payload;
    if (!line) return reject();
    const at = Date.parse(line.timestamp);
    if (line.type === 'turn_context') {
      if (p?.turn_id !== (pending?.turn || turn) || p.model !== model || !text(p.cwd) ||
          !samePath(p.cwd, binding.cwd) || !integer(at) || at < boundary || completed !== null ||
          Object.hasOwn(p, 'source') || pending?.newRoot && p.root_turn_id !== pending.root ||
          Object.hasOwn(p, 'root_turn_id') && p.root_turn_id !== (pending?.root || root)) return reject();
      if (pending) { turn = pending.turn; root = pending.root; attribution = pending.attribution;
        needsRootGoal = pending.newRoot; pending = null; needsGoal = true; human = null; }
      boundary = at;
      continue;
    }
    if (line.type === 'event_msg' && p?.type === 'task_complete') {
      if (pending || needsGoal || completed !== null || p.turn_id !== turn || p.root_turn_id !== root ||
          p.error != null || !integer(at) || at < boundary) return reject();
      completed = at;
      continue;
    }
    if (line.type === 'event_msg' && p?.type === 'task_started') {
      const next = p.turn_id;
      if (completed === null || pending || !boundedText(next, 200) || visited.has(next) ||
          !integer(at) || at < completed || ++edges > 64) return reject();
      pending = goalOpening(p, turn, root);
      if (!pending) return reject();
      rootEdge ||= pending.newRoot; visited.add(next); completed = null; boundary = at; edgeOffset = row.offset;
      continue;
    }
    // A scoped control neither satisfies Goal steering nor creates/reuses a
    // UserMessage proof. Its independent inject context may occur between
    // execution boundaries; do not clear or manufacture either boundary.
    if (goalSourceControl(line, binding, turn, boundary)) {
      if (!scan.records.some(item => item.recordOffset === row.offset && item.supported &&
          ['user-goal-control', 'goal-state-observation'].includes(item.sourceCategory))) return reject();
      continue;
    }
    // Execution effects still cannot intervene between completion/start/context.
    if (completed !== null || pending) return reject();
    if (line.type === 'response_item' && p?.role === 'user') {
      const record = scan.records.find(item => item.recordOffset === row.offset && item.turnId === turn && item.supported);
      if (!record) return reject();
      // A verified companion selection carries neither a user message nor Goal steering.
      if (claimedPageSelection(p)) continue;
      if (edges && !goalRuntimeContext(p, turn) || needsRootGoal && (!integer(at) || at < boundary)) return reject();
      human = typedHumanInput(p, turn) ? p : null;
      if (edges) { needsGoal = false; needsRootGoal = false; }
      continue;
    }
    if (needsGoal && !(line.type === 'response_item' && p?.type === 'message' && p.role === 'developer') &&
        !((configurationUpdate(line) || directoryDelta(line)) && integer(at) && at >= boundary)) return reject();
    // Reuse the same-snapshot input proof. The directory proves no Goal edge.
    if (line.type === 'world_state' && integer(at) && at >= boundary && scan.controls.some(item =>
        item.controlDisposition === APPROVED_PREFIX_REVIEW && item.turnId === turn &&
        item.recordOffset === row.offset && item.recordSha256 === sha256(row.bytes))) continue;
    if (integer(at) && at >= boundary && nativeExecutionRecord(line, binding, turn, root, model, attribution, human,
        anchorRoot !== null && turn === execution.turnId)) {
      if (line.type === 'compacted' || p?.item?.type === 'UserMessage') human = null;
      continue;
    }
    if (line.type === 'response_item' && p?.type === 'message' && p.role === 'developer' ||
        completedCompaction(line, binding.sessionId, turn) ||
        (!directoryDelta(line) || integer(at) && at >= boundary) && lateOriginOutput(row, {...binding, turnId: turn})) continue;
    return reject();
  }
  if (!edges || pending || completed !== null || needsGoal || turn !== host.turnId || model !== host.model) return reject();
  return {state: 'observed', reason: rootEdge ? 'native-root-goal-execution-continuation' : 'native-goal-continuation',
    conditions: {threadId: binding.sessionId, turnId: turn, model, hostVersion: host.hostVersion},
    sourceRef: `${sourceRef}#byte=${edgeOffset}`, hostSourceRef: host.sourceRef,
    claimLimit: rootEdge ? 'native-root-goal-execution-association-only; no same goal_id or parent-child claim; Goal context meaning and authority require review'
      : 'native-execution-attribution-only; Goal context meaning and authority require review'};
}

// 识别原生 UserMessage 完成事件与本会话的用户输入 Hook 注入消息，防止孤立完成项或孤立 Hook 漏检。
function isUserMessageCompletion(line) {
  return line?.type === 'event_msg' && line.payload?.type === 'item_completed' && line.payload.item?.type === 'UserMessage';
}

const SESSION_START_RESUME_PREFIX =
  'Accord: stored task evidence needs recovery reconciliation. ' +
  'Read checkpoint status and inspect current user/host authority, prior effects and writer ownership. ' +
  'A new native user input enters normally;';
const SESSION_START_COMPACT_PREFIX =
  'Accord context recovery: saved evidence. Accord task entry: verify the current goal, authority, pauses, ' +
  'input loss, interruptions and pending effects before dependent work. ';
const SUBAGENT_HOOK_NOTICE =
  'Accord root checkpoint is unchanged. This event belongs to a subagent; reconcile its input, authority and ' +
  'continuation through its own native task state. Parent checkpoint files are not this task\'s state.';
const ENTRY_GUIDANCE_PREFIX = 'Accord task entry: current coordination Skill body supplied by the native Hook.';

function hasHooksAdditionalContext(line) {
  const k = line?.type === 'response_item' ? line.payload?.internal_chat_message_metadata_passthrough?.content_item_kinds : null;
  return k === 'hooks.additional_context' || Array.isArray(k) && k.includes('hooks.additional_context');
}

function isValidNonReceiptHostHook(line, turnId, sessionId) {
  const p = line?.payload, meta = p?.internal_chat_message_metadata_passthrough;
  return Boolean(turnId) && line?.type === 'response_item' && producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload'], ['metadata']) &&
    (!Object.hasOwn(line, 'metadata') || validHostMetadata(line.metadata)) &&
    producerKeys(p, ['type', 'id', 'role', 'content', 'internal_chat_message_metadata_passthrough']) &&
    p.type === 'message' && p.role === 'developer' && boundedText(p.id, 200) &&
    producerKeys(meta, ['turn_id', 'content_item_kinds', 'content_item_metadata'], ['create_time']) &&
    (!Object.hasOwn(meta, 'create_time') || Number.isFinite(meta.create_time) && meta.create_time >= 0) &&
    meta.turn_id === turnId && Array.isArray(meta.content_item_kinds) && meta.content_item_kinds.length === 1 &&
    meta.content_item_kinds[0] === 'hooks.additional_context' &&
    Array.isArray(p.content) && p.content.length === 1 && producerKeys(p.content[0], ['type', 'text']) &&
    p.content[0].type === 'input_text' && goalUtf8Text(p.content[0].text) && !isSessionInputHook(line, sessionId);
}

function isSessionInputHook(line, sessionId) {
  const p = line?.payload, meta = p?.internal_chat_message_metadata_passthrough;
  if (line?.type !== 'response_item' || p?.type !== 'message' || p.role !== 'developer' || !Array.isArray(p.content)) return false;
  const allText = p.content.length > 0 && p.content.every(item => item?.type === 'input_text' && typeof item.text === 'string');
  const texts = p.content.filter(item => item?.type === 'input_text' && typeof item.text === 'string').map(item => item.text);
  if (texts.some(value => value.includes(`Native input receipt: session=${sessionId};`) ||
      value.includes('Native input receipt: session=') ||
      value.startsWith('Accord input/state notice.') ||
      value.startsWith('Accord retained this native input as quarantined text.'))) return true;
  if (!Array.isArray(meta?.content_item_kinds) || !meta.content_item_kinds.includes('hooks.additional_context')) return false;
  // hooks.additional_context 消息只能包含单一纯文本与单一 kind 标记，其余混合/伪造形态一律视作未核销。
  if (!allText || p.content.length !== 1 || meta.content_item_kinds.length !== 1) return true;
  const body = texts[0];
  if (toolNotice(body) && (isHookHostAttribution(meta.content_item_metadata) ||
      canonical(meta.content_item_metadata) === canonical([{provenance: {type: 'tool'}}]))) return false;
  if (!isHookHostAttribution(meta.content_item_metadata)) return true;
  return !(body === SUBAGENT_HOOK_NOTICE ||
    body.startsWith(ENTRY_GUIDANCE_PREFIX) ||
    body.startsWith(SESSION_START_COMPACT_PREFIX) ||
    body.startsWith(SESSION_START_RESUME_PREFIX));
}

// 依据 Codex 协议核对终止错误、宿主拒绝分类与中止提示；不猜未知错误码，不在公开摘要回显原始错误文本。
const CODEX_ERROR_INFO_CODES = new Set([
  'context_window_exceeded', 'session_budget_exceeded', 'usage_limit_exceeded',
  'api_key_spend_limit_exceeded', 'project_spend_limit_exceeded', 'organization_spend_limit_exceeded',
  'rate_limit_exceeded', 'flex_unavailable', 'server_overloaded', 'model_not_found',
  'policy_capacity_unavailable', 'inference_hook_denied', 'cyber_policy', 'bio_policy',
  'misalignment_policy_violation', 'too_many_denials', 'internal_server_error',
  'unauthorized', 'bad_request', 'invalid_prompt', 'sandbox_error',
  'thread_rollback_failed', 'other',
]);
const CODEX_ERROR_INFO_OBJECTS = new Set([
  'http_connection_failed', 'response_stream_connection_failed',
  'response_stream_disconnected', 'response_too_many_failed_attempts',
  'active_turn_not_steerable',
]);
const HOST_REJECTION_ERROR_CODES = new Set([
  'inference_hook_denied', 'too_many_denials', 'cyber_policy', 'bio_policy',
  'misalignment_policy_violation', 'policy_capacity_unavailable', 'sandbox_error', 'unauthorized',
]);
const VALID_TURN_ABORT_REASONS = new Set(['interrupted', 'replaced', 'review_ended', 'budget_limited']);

function parseTerminalError(error) {
  if (error == null) return {ok: true, value: null};
  if (!producerKeys(error, [], ['message', 'codex_error_info']) || !Object.keys(error).length) return {ok: false};
  if (Object.hasOwn(error, 'message') && error.message !== null &&
      (typeof error.message !== 'string' || !error.message.trim().length ||
        error.message.length > 16384 || !goalUtf8Text(error.message))) {
    return {ok: false};
  }
  let code = 'unspecified';
  if (Object.hasOwn(error, 'codex_error_info') && error.codex_error_info !== null) {
    const info = error.codex_error_info;
    if (typeof info === 'string') {
      if (!CODEX_ERROR_INFO_CODES.has(info)) return {ok: false};
      code = info;
    } else if (info && typeof info === 'object' && !Array.isArray(info)) {
      const keys = Object.keys(info);
      if (keys.length !== 1 || !CODEX_ERROR_INFO_OBJECTS.has(keys[0])) return {ok: false};
      code = keys[0];
      const inner = info[code];
      if (code === 'active_turn_not_steerable') {
        if (!producerKeys(inner, ['turn_kind']) || !['review', 'compact'].includes(inner.turn_kind)) return {ok: false};
      } else if (!producerKeys(inner, [], ['http_status_code']) ||
          (inner.http_status_code != null && (!integer(inner.http_status_code) || inner.http_status_code > 65535))) {
        return {ok: false};
      }
    } else {
      return {ok: false};
    }
  }
  return {ok: true, value: {
    code,
    hostRejected: HOST_REJECTION_ERROR_CODES.has(code),
    ...(typeof error.message === 'string' ? {messageSha256: sha256(error.message)} : {}),
  }};
}

// A yielded exec call can send named progress after the initial, unnamed reply.
// Keep that first receipt. A notice neither answers another call nor proves a write.
function execProgress(streams, line, turn, firstReply = false) {
  const p = line.payload, meta = line.metadata, id = p.call_id;
  const call = p.type === 'custom_tool_call', prior = streams.get(id);
  if (call || firstReply) streams.delete(id);
  if (!boundedText(id, 200) || !boundedText(p.id, 200) ||
      !producerKeys(line, ['ordinal','timestamp','type','payload','metadata']) ||
      !producerKeys(p, ['type','id','call_id','internal_chat_message_metadata_passthrough',
        ...(call ? ['name','status','input'] : firstReply ? ['output'] : ['name','output'])]) ||
      !producerKeys(p.internal_chat_message_metadata_passthrough, ['turn_id','create_time']) ||
      p.internal_chat_message_metadata_passthrough.turn_id !== turn ||
      !Number.isFinite(p.internal_chat_message_metadata_passthrough.create_time) ||
      !validHostMetadata(meta, ['fallback_token_limit_override'], false) ||
      !integer(meta.history_sequence) || !integer(meta.sampled_through_sequence) ||
      meta.sampled_through_sequence >= meta.history_sequence) return false;
  if (call) {
    if (p.name === 'exec' && p.status === 'completed' && typeof p.input === 'string') {
      streams.set(id, {turn, seq: meta.history_sequence, ids: new Set([p.id]), pending: true});
    }
    return false;
  }
  if (!prior || prior.turn !== turn || prior.pending !== firstReply || prior.ids.has(p.id) ||
      meta.history_sequence <= prior.seq || typeof p.output !== 'string' ||
      (firstReply ? !/^Script running with cell ID (?:g\d+:)?\d+\r?\nWall time \d+(?:\.\d+)? seconds\r?\nOutput:\r?\n/.test(p.output)
        : p.name !== 'exec')) return false;
  prior.ids.add(p.id);
  prior.seq = meta.history_sequence;
  prior.pending = false;
  if (firstReply) streams.set(id, prior);
  return !firstReply;
}

function parseAdoptedTermination(line, binding, turn, expectedStartedAt = null) {
  if (line?.type !== 'event_msg' || !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload'])) return null;
  const p = line.payload, at = rolloutUtcTime(line.timestamp);
  if (!at || !integer(line.ordinal) || !boundedText(turn, 200)) return null;
  if (p?.type === 'task_complete') {
    if (!producerKeys(p, ['type', 'turn_id'],
        ['root_turn_id', 'client_turn_id', 'last_agent_message', 'error', 'started_at', 'completed_at',
          'duration_ms', 'time_to_first_token_ms', 'thread_id', 'session_id']) ||
        p.turn_id !== turn || !executionIdsMatch(p, binding.sessionId, turn, turn) ||
        Object.hasOwn(p, 'root_turn_id') && p.root_turn_id !== null && p.root_turn_id !== turn ||
        !optionalClientId(p.client_turn_id) ||
        Object.hasOwn(p, 'last_agent_message') && p.last_agent_message !== null && typeof p.last_agent_message !== 'string' ||
        ['started_at', 'completed_at', 'duration_ms', 'time_to_first_token_ms'].some(key =>
          Object.hasOwn(p, key) && p[key] !== null && !integer(p[key])) ||
        p.started_at != null && p.completed_at != null && p.completed_at < p.started_at ||
        expectedStartedAt !== null && p.started_at != null && p.started_at !== expectedStartedAt) return null;
    const err = parseTerminalError(p.error);
    if (!err.ok) return null;
    return {type: 'task_complete', at, reason: null, terminalError: err.value};
  }
  if (p?.type === 'turn_aborted') {
    if (!producerKeys(p, ['type', 'reason'],
        ['turn_id', 'root_turn_id', 'client_turn_id', 'error', 'started_at', 'completed_at', 'duration_ms', 'thread_id', 'session_id']) ||
        !VALID_TURN_ABORT_REASONS.has(p.reason) || p.turn_id !== turn || !executionIdsMatch(p, binding.sessionId, turn, turn) ||
        Object.hasOwn(p, 'root_turn_id') && p.root_turn_id !== null && p.root_turn_id !== turn ||
        !optionalClientId(p.client_turn_id) ||
        ['started_at', 'completed_at', 'duration_ms'].some(key =>
          Object.hasOwn(p, key) && p[key] !== null && !integer(p[key])) ||
        p.started_at != null && p.completed_at != null && p.completed_at < p.started_at ||
        expectedStartedAt !== null && p.started_at != null && p.started_at !== expectedStartedAt) return null;
    const err = parseTerminalError(p.error);
    if (!err.ok) return null;
    return {type: 'turn_aborted', at, reason: p.reason, terminalError: err.value};
  }
  return null;
}

function terminationEndReason(term, replaced = false) {
  if (term.terminalError) {
    if (term.terminalError.hostRejected) return 'host-rejected';
    return term.type === 'task_complete' ? (replaced ? 'failed-then-replaced' : 'failed-turn') : 'aborted-with-error';
  }
  if (term.type === 'task_complete') return replaced ? 'completed-then-replaced' : 'completed';
  return term.reason === 'interrupted' ? 'interrupted' : `aborted-${term.reason}`;
}

function resumableInterruption(term) {
  return term?.type === 'turn_aborted' && term.reason === 'interrupted' && !term.terminalError;
}

function isTurnAbortedNotice(line, turn) {
  if (line?.type !== 'response_item' || !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload'], ['metadata'])) return false;
  if (Object.hasOwn(line, 'metadata') && !validHostMetadata(line.metadata)) return false;
  const p = line.payload, meta = p?.internal_chat_message_metadata_passthrough;
  if (!producerKeys(p, ['type', 'id', 'role', 'content', 'internal_chat_message_metadata_passthrough']) ||
      p.type !== 'message' || !['developer', 'user'].includes(p.role) || !boundedText(p.id, 200) ||
      !producerKeys(meta, ['turn_id', 'content_item_kinds', 'content_item_metadata'], ['create_time']) ||
      Object.hasOwn(meta, 'create_time') && (!Number.isFinite(meta.create_time) || meta.create_time < 0) ||
      meta.turn_id !== turn || canonical(meta.content_item_kinds) !== canonical(['generic.turn_aborted']) ||
      !isNonHookHostAttribution(meta.content_item_metadata) ||
      !Array.isArray(p.content) || p.content.length !== 1 || p.content[0]?.type !== 'input_text' ||
      !producerKeys(p.content[0], ['type', 'text']) || !goalUtf8Text(p.content[0].text) || !p.content[0].text.trim()) {
    return false;
  }
  if (p.role === 'user') {
    const open = '<turn_aborted>', close = '</turn_aborted>', raw = p.content[0].text;
    if (!raw.startsWith(open) || !raw.endsWith(close)) return false;
    const inner = raw.slice(open.length, -close.length);
    return Boolean(inner.trim()) && !/<\/?turn_aborted\b/u.test(inner);
  }
  return true;
}

// 尚未收到用户输入即中止的尾部：只包含同一根回合的 task_started、可选 generic.turn_aborted 与 turn_aborted(interrupted)，
// 不含用户项、完成项、Hook 或工具调用，且不消费后续输入的冻结回执。
function preInputAbortedTail(bytes, offset, ordinal, previous, edge, sourceRef, seenTurns, rest) {
  if (!bytes.length || bytes.at(-1) !== 10) return null;
  const rows = completeLines(bytes, offset, false), lines = rows.map(parseRow);
  if (![2, 3].includes(lines.length) || !lines.every((line, i) => line?.ordinal === ordinal + i)) return null;
  const times = lines.map(line => rolloutUtcTime(line?.timestamp));
  if (times.some((at, i) => !at || at < (i ? times[i - 1] : edge.at))) return null;
  const start = lines[0], trigger = start.payload?.turn_attribution?.turn_trigger;
  const turn = start.payload?.turn_id;
  if (start.type !== 'event_msg' || !producerKeys(start, ['timestamp', 'ordinal', 'type', 'payload']) ||
      start.payload?.type !== 'task_started' || !['edit_user_message', 'composer', null].includes(trigger) ||
      !boundedText(turn, 200) || seenTurns.has(turn) || rest.some(entry => entry.turnId === turn) ||
      !ordinaryRootStart(start.payload, previous, edge, trigger)) return null;
  if (lines.length === 3 && !isTurnAbortedNotice(lines[1], turn)) return null;
  const term = parseAdoptedTermination(lines.at(-1), previous, turn, start.payload.started_at);
  if (!term || term.type !== 'turn_aborted' || term.reason !== 'interrupted') return null;
  return {
    turnId: turn,
    trigger,
    sourceRef,
    startOffset: offset,
    endOffset: offset + bytes.length,
    startOrdinal: ordinal,
    endOrdinal: ordinal + lines.length,
    endRef: `${sourceRef}#byte=${rows.at(-1).offset}`,
    endSha256: sha256(rows.at(-1).bytes),
    tailSha256: sha256(bytes),
    endReason: term.terminalError
      ? (term.terminalError.hostRejected ? 'host-rejected-before-input' : 'aborted-with-error-before-input')
      : 'interrupted-before-input',
    ...(term.terminalError ? {terminalError: term.terminalError} : {}),
    inputObserved: false,
    toolCallsObserved: false,
  };
}

function typedHumanInput(payload, turnId) {
  const meta = payload?.internal_chat_message_metadata_passthrough;
  return boundedText(turnId, 200) && payload?.type === 'message' && payload.role === 'user' && boundedText(payload.id, 200) &&
    meta?.turn_id === turnId && Array.isArray(payload.content) && payload.content.length > 0 &&
    payload.content.every(item => item?.type === 'input_text') && Array.isArray(meta.content_item_kinds) &&
    meta.content_item_kinds.length === payload.content.length && meta.content_item_kinds.every(kind => kind === 'user.text') &&
    Array.isArray(meta.content_item_metadata) && meta.content_item_metadata.length === payload.content.length &&
    meta.content_item_metadata.every(item => item?.provenance?.type === 'user');
}

// Receipt matching requires complete attribution, including both tags around every image.
function capturedMediaInput(payload, turnId) {
  const meta = payload?.internal_chat_message_metadata_passthrough, content = payload?.content;
  return boundedText(turnId, 200) && payload?.type === 'message' && payload.role === 'user' && boundedText(payload.id, 200) &&
    meta?.turn_id === turnId && Array.isArray(content) && content.some(item => item?.type === 'input_image') &&
    Array.isArray(meta.content_item_kinds) && Array.isArray(meta.content_item_metadata) &&
    declaredUserPartsMatch(payload);
}

// The UI completion omits the image wrappers. The path is display metadata,
// never a source to open. Compare the actual text and every image slot.
function mediaCompletion(parts, content) {
  if (!wrappedImage(content)) return false;
  const text = content[0].text, first = parts[0];
  const hasText = first?.type === 'text';
  if (hasText) {
    if (first.text !== text || !Array.isArray(first.text_elements) || first.text_elements.length) return false;
  } else if (text.length) return false;
  const pictures = parts.slice(Number(hasText));
  return pictures.length === (content.length - 1) / 3 && pictures.every(part =>
    part?.type === 'local_image' && producerKeys(part, ['type', 'path']) && boundedText(part.path, 4096));
}

// Compose only an independently proved earlier human execution with the same
// strict Goal-chain verifier. Prefixes shrink and share the human proof limit;
// the temporary accepted execution is never persisted as a separate decision.
function goalContinuation(rows, binding, host, hash, sourceRef, scan, accepted = null, recovered = [], depth = 0) {
  const reject = () => empty('native-goal-continuation-unproven');
  if (depth >= 64 || !scan || scan.state !== 'observed' || !scan.latestInputReconciled) return reject();
  const direct = goalChain(rows, binding, host, sourceRef, scan, accepted);
  if (direct.state === 'observed') return direct;
  const target = rows.findIndex(row => {
    const line = parseRow(row);
    return line?.type === 'turn_context' && line.payload?.turn_id === host.turnId;
  });
  if (target < 0) return reject();
  const humanIndex = rows.findLastIndex((row, index) => {
    const line = index < target ? parseRow(row) : null, p = line?.payload;
    return line?.type === 'response_item' && typedHumanInput(p, p?.internal_chat_message_metadata_passthrough?.turn_id);
  });
  if (humanIndex < 0) return reject();
  const human = parseRow(rows[humanIndex]).payload.internal_chat_message_metadata_passthrough.turn_id;
  if (human === (accepted || binding).turnId || human === host.turnId) return reject();
  const previous = rows.slice(0, humanIndex).map(parseRow).findLast(line =>
    line?.type === 'turn_context' && line.payload?.turn_id === human)?.payload;
  if (!previous) return reject();
  const completed = rows.findIndex((row, index) => {
    const line = index > humanIndex && index < target ? parseRow(row) : null;
    return line?.type === 'event_msg' && line.payload?.type === 'task_complete' &&
      line.payload.turn_id === human && line.payload.error == null;
  });
  if (completed < 0) return reject();
  const proof = nativeHumanContinuation(rows.slice(0, completed), binding,
    {...host, turnId: human, model: previous.model}, hash, sourceRef, scan, accepted, recovered, depth + 1);
  return proof.state === 'observed'
    ? goalChain(rows, binding, host, sourceRef, scan, {turnId: human, model: previous.model}) : reject();
}

// Only explicit source reconciliation supplies this checked scan. A later human
// cannot erase an unproved execution between the saved accepted turn and itself.
function nativeHumanContinuation(rows, binding, host, hash, sourceRef, scan, accepted, recovered, depth = 0, closedBefore = null) {
  const reject = () => empty('native-human-continuation-unproven'), execution = accepted || binding;
  if (depth >= 64) return reject();
  const context = row => { const line = parseRow(row); return line?.type === 'turn_context' ? line.payload : null; };
  const start = rows.findIndex(row => context(row)?.turn_id === execution.turnId && context(row).model === execution.model);
  const at = rows.findIndex((row, index) => index > start && context(row)?.turn_id === host.turnId);
  if (start < 0 || at < 0 || host.turnId === execution.turnId) return reject();
  const prefix = rows.slice(0, at), previous = prefix.findLast(row => context(row));
  const prior = context(previous), startRoot = prefix.map(parseRow).findLast(line =>
    line?.payload?.type === 'task_started' && line.payload.turn_id === prior.turn_id)?.payload.root_turn_id;
  if (startRoot && Object.hasOwn(prior, 'root_turn_id') && prior.root_turn_id !== startRoot) return reject();
  // At a verified origin the start may precede the cursor. Its context still binds the root.
  const anchored = previous.offset === scan.cursor?.anchorOffset && prior.turn_id === execution.turnId &&
    prior.model === execution.model && boundedText(prior.root_turn_id, 200);
  const root = startRoot || (anchored ? prior.root_turn_id : prior.turn_id);
  if (!executionIdsMatch(prior, binding.sessionId, prior.turn_id, root)) return reject();
  let human = null;
  for (const row of rows.slice(at)) {
    const line = parseRow(row), p = line?.payload;
    if (line?.type === 'turn_context' && (p.turn_id !== host.turnId || p.model !== host.model ||
        !samePath(p.cwd, binding.cwd) || Object.hasOwn(p, 'source') ||
        !executionIdsMatch(p, binding.sessionId, host.turnId, host.turnId))) return reject();
    if (line?.type === 'event_msg' && ['task_started', 'task_complete'].includes(p?.type)) return reject();
    if (line?.type === 'response_item' && typedHumanInput(p, host.turnId)) {
      human = scan.records.find(item => item.recordOffset === row.offset && item.turnId === host.turnId && item.supported);
    }
  }
  if (!human || closedBefore !== null && scan.records.some(item =>
      item.turnId === host.turnId && item.recordOffset >= closedBefore &&
      !['user-goal-control', 'goal-state-observation'].includes(item.sourceCategory))) return reject();
  let completions = 0, starts = 0, invalidBoundary = false, completionOffset = null;
  let completionAt = null, humanStartAt = null;
  const before = prefix.filter(row => {
    const line = parseRow(row), p = line?.payload;
    if (line?.type !== 'event_msg') return true;
    if (p?.type === 'task_started' && p.turn_id === host.turnId) {
      if (!executionIdsMatch(p, binding.sessionId, host.turnId, host.turnId)) invalidBoundary = true;
      const a = p.turn_attribution;
      if (row.offset > previous.offset && ['composer', 'send_user_message_async_question'].includes(a?.turn_trigger) && a.turn_id === host.turnId && a.root_turn_id === host.turnId &&
          p.root_turn_id === host.turnId && a.parent_turn_id === null && a.initiating_agent_path === null) {
        starts++; humanStartAt = Date.parse(line.timestamp); return false;
      }
    }
    if (row.offset > previous.offset && p?.type === 'task_complete' && p.turn_id === prior.turn_id &&
        p.root_turn_id === root && p.error == null) {
      if (starts || !executionIdsMatch(p, binding.sessionId, prior.turn_id, root)) invalidBoundary = true;
      completions++; completionOffset = row.offset; completionAt = Date.parse(line.timestamp); return false;
    }
    return true;
  });
  if (invalidBoundary || completions > 1 || starts > 1 ||
      completionOffset !== null && scan.records.some(item =>
        item.turnId === prior.turn_id && item.recordOffset >= completionOffset &&
        !['user-goal-control', 'goal-state-observation'].includes(item.sourceCategory))) return reject();
  const origin = retryOrigin(before, binding, hash, scan.cursor);
  const priorHost = {...host, turnId: prior.turn_id, model: prior.model};
  const captured = scan.records.filter(item => item.recordOffset < rows[at].offset &&
    !['user-goal-control', 'goal-state-observation'].includes(item.sourceCategory)).map(item => item.promptSha256);
  let proof = continuationAssociation(before, origin, binding, priorHost, hash, sourceRef, captured, accepted, recovered, scan);
  // The previous execution may have stayed on its already accepted turn.
  if (proof.state !== 'observed') proof = capacityRetry(before, origin, binding, priorHost, hash,
    sourceRef, captured, accepted, recovered, true);
  // A Goal predecessor needs its full normal-close/human-start boundary.
  // This does not relax the existing human or capacity continuation policies.
  const previousAt = Date.parse(parseRow(previous).timestamp), humanContextAt = Date.parse(parseRow(rows[at]).timestamp);
  if (proof.state !== 'observed' && completions === 1 && starts === 1 &&
      [previousAt, completionAt, humanStartAt, humanContextAt].every(integer) &&
      previousAt <= completionAt && completionAt <= humanStartAt && humanStartAt <= humanContextAt) {
    proof = goalContinuation(before, binding, {...host, turnId: prior.turn_id, model: prior.model},
      hash, sourceRef, scan, accepted, recovered, depth + 1);
  }
  // Prove each earlier native human turn; retain the original accepted basis.
  // Carry its terminal offset so filtering cannot revive input after completion.
  if (proof.state !== 'observed') proof = nativeHumanContinuation(before, binding,
    {...host, turnId: prior.turn_id, model: prior.model}, hash, sourceRef, scan,
    accepted, recovered, depth + 1, completionOffset);
  return proof.state === 'observed' ? {state: 'observed', reason: 'native-human-input-continuation',
    conditions: {threadId: binding.sessionId, turnId: host.turnId, model: host.model, hostVersion: host.hostVersion},
    sourceRef: human.sourceRef, hostSourceRef: host.sourceRef} : reject();
}

function associateNativeTurn(binding, host, promptHash, captured, acceptedExecution, retryInputScan) {
  return observeNativeTranscript(binding, {now: Date.now(), maxAgeMs: 1,
    retryHost: host, retryInputSha256: promptHash, capturedInputHashes: captured,
    ...(retryInputScan ? {retryInputScan} : {}),
    ...(acceptedExecution ? {acceptedExecution} : {})});
}

// One file snapshot supplies both the human/control sequence and the old byte
// prefix. A later assistant/tool append may extend it without renewing evidence.
function scanNativeInputs(...args) {
  return scanInputRows(...args).next().value;
}

function* scanInputRows(rows, tail, tailOffset, binding, scan, identity, headHash, sourceRef, stream, header, firstRead) {
  const start = stream ? 0 : Number.isSafeInteger(scan.adoptedStartIndex) ? scan.adoptedStartIndex :
    retryOrigin(rows, binding, scan.anchorHash, scan.retainedCursor);
  if (start < 0 || !stream && !scan.adoptedReceipts && !scan.retainedCursor &&
      needsFirstOpening(rows, start, binding, scan.firstReceipt)) {
    return empty('native-input-origin-unavailable');
  }
  // The two copies of the initial Skill directory can span the header.
  // Cover their original bytes with the same prefix as the input. A later
  // context or a pre-existing context cursor keeps its own starting point.
  const withDirectory = !stream && !scan.adoptedReceipts && start === BODY_CONTEXT_INDEX &&
    startsWithBodyDirectory(rows, start);
  const anchorOffset = stream || withDirectory ? tailOffset : rows[start].offset;
  const reviewed = new Map((scan.coverage ?? []).filter(item => item.recordOffset >= anchorOffset && item.parts?.length > 1)
    .map(item => [item.recordOffset, item]));
  let turn = binding.turnId, model = null, originModel = null, inputIndex = 0;
  const signals = [], fullOffsets = new Set(), pendingInputs = [], records = [], enrichments = [], controls = [];
  let contextAt = null, activeContextAt = null, hookAt = null, controlAt = null;
  let refreshed = false, turnOrdinal = -1, contextIndex = -2;
  const hooks = scan.captured.filter(item => !item.recordSha256);
  const sourced = scan.captured.filter(item => item.recordSha256);
  const matchedSources = new Set();
  // Only token-bound replay proposes one additional interruption reconciliation.
  // Retained entries must still match the immutable byte prefix on every read.
  const recovered = scan.recoveredControl;
  if (recovered && (!recovered.cursor || !Array.isArray(recovered.resumes))) return empty('native-input-evidence-changed');
  const resumes = [...(recovered?.resumes || []), ...(scan.resumeControl ? [scan.resumeControl] : [])];
  if (resumes.length > 64 || resumes.some(item => !item || Object.keys(item).sort().join(',') !== 'model,turnId' ||
      !boundedText(item.turnId, 200) || !boundedText(item.model, 200)) ||
      new Set(resumes.map(item => item.turnId)).size !== resumes.length) return empty('native-input-evidence-changed');
  let resumeIndex = 0, pendingResume = null;
  const recoveredInterruptOffsets = [];
  const extension = scan.checkpointExtension, suffix = scan.recoveryExecution ?? binding, ancestor = scan.adoptedAncestor;
  const crossExtension = Boolean(extension?.previousTurn || extension?.reviewedPrefixBoundary);
  let previousOrdinal = null, lastOrdinalGap = -1, sealedPreviousTurn = extension?.previousTurn ?? null;
  const supplements = new Set();
  let priorStamp, supplementAt;
  const seal = scan.growthSeal;
  const sealedThrough = seal && hooks.findIndex(item => item.epoch === seal.epoch);
  if (seal && sealedThrough < 0) return empty('native-captured-input-prefix-mismatch');
  let prefixTurnMatched = false, rootEdge = null, rebuild = null, permissionsHash = scan.permissionBaseline ?? null;
  let retainedRestart = scan.restartSha256, sealedRebuild = false;
  let previousContext = null, pairedView = null, permissionsChanged = false, guidance = null, environment = null;
  let permissionBody = null, pendingDirectory = null;
  let restarted = null, restartPrefixes = null, restartConflict = false;
  const sameTurnFrom = ancestor ? null : extension ? extension.cursor.endOffset : stream ? Math.max(scan.retainedCursor.endOffset, scan.checkpointCursor?.endOffset ?? 0,
    recovered?.cursor.endOffset ?? 0) : null;
  let selectedPart = null, matchOrigin = null, taskStart = null;
  // Adopted pages validate every opening before scanning their inputs.
  const checkHookEdges = !scan.adoptedReceipts;
  let receiptThrough = -1, pairedReceipts = 0;
  const matchedTurns = new Set();
  const composerResponses = new Set();
  const composerCompletions = new Set();
  let openingWitness = null, compactedAt = null, restoredAt = null;
  let hookRebuild = null, hookPermissions, hookSettings;
  let delegationPin = null, delegatedUsageHash = null, composerUsage = null;
  let openingStart = null, canReopen = true;
  const fromHeader = stream && tailOffset === 0;
  if (fromHeader) header = [];
  else if (stream?.openingRows) header = stream.openingRows();
  let hookEdge = {}, hookConflict = false, hookRoot = null, matchedConflict = false;
  let startOffset = null, activeRootOffset = null, lastCall = null, update = null, applied = null, latestSettings = null;
  let interrupted = null, activity = null;
  const unanswered = new Map();
  let ambiguousCalls = false;
  let renewalCandidate = null, independentOrigin = null, previousOrigin = null, closedForRenewal = null, unresolvedBoundary = false;
  let turnMode = null, composerBoundary = null, lastComposerClosure = null, authorizedNewTurn = null;
  let adoptedBoundary = null;
  // 中断后无人工输入的宿主恢复链：恢复、容量重试与模型切换回合。
  let chain = null;
  const hostStep = (prev, p, ref, hash, offset) => ({section: p.turn_attribution.turn_trigger, type: 'host-interruption',
    controlDisposition: 'review-interrupted-effects', turnId: p.turn_id, previousTurnId: prev.turnId,
    previousStartOffset: prev.startOffset, startRef: ref, startSha256: hash, messageSourceRef: prev.endRef,
    messageSha256: prev.endHash, sourceRef: ref, recordOffset: offset, recordSha256: hash, endReason: prev.reason,
    ...(prev.abortRef ? {abortSourceRef: prev.abortRef, abortSha256: prev.abortHash} : {}),
    lastCall: prev.lastCall, unansweredCalls: prev.unanswered, businessEffects: prev.effects});
  const checkUnsealed = Boolean(ancestor && scan.adoptedReceipts);
  let unsealedTriplet = null, optionalTriplet = null, unsealedUnpaired = false;
  if (!ancestor && scan.adoptedReceipts && scan.expectedPermissionsHash) permissionsHash = scan.expectedPermissionsHash;
  const adoptedCalls = [], adoptedSeenCalls = new Set(), adoptedUnanswered = new Map();
  const execStreams = new Map();
  let adoptedCallBytes = 1;
  const rememberAdoptedCall = (entry) => {
    adoptedSeenCalls.add(entry.id);
    if (adoptedCallBytes > MAX_RETAINED_EFFECT_CALL_BYTES) return;
    adoptedCallBytes += effectCallBytes(entry);
    // Preserve overflow through interruption snapshots without publishing partial evidence.
    adoptedCalls.push(adoptedCallBytes <= MAX_RETAINED_EFFECT_CALL_BYTES ? entry : null);
  };
  let adoptedHadWork = false, adoptedAmbiguousCalls = false, adoptedTurnStartOffset = null;
  let pendingAdoptedAbortNotice = null, pendingBrowserContext = null;
  const adoptedTerminations = [];
  const expectedStartedAt = () => (taskStart?.payload?.turn_id === turn ? (taskStart.payload.started_at ?? null) : null);
  const pushAdoptedInterruption = (entry) => {
    const hasWork = Boolean(entry.hadWork || entry.calls.length > 0);
    if (!(hasWork || entry.terminalError || entry.reason === 'budget_limited' || entry.reason === 'server_overloaded')) return;
    if (entry.calls.at(-1) === null) throw new Error(EFFECT_REVIEW_OVER_LIMIT);
    adoptedTerminations.push({
      turnId: entry.turnId, sourceRef, startOffset: entry.startOffset, endOffset: entry.endOffset,
      endRef: entry.endRef, endSha256: entry.endSha256, endReason: entry.endReason,
      ...(entry.terminalError ? {terminalError: entry.terminalError} : {}),
      callCount: entry.calls.length, calls: entry.calls, unansweredCalls: entry.unansweredCalls,
      businessEffects: hasWork ? 'unverified' : 'no-tool-execution-observed',
    });
  };
  const resetAdoptedTurnTracking = (startOff = null) => {
    adoptedTurnStartOffset = startOff;
    adoptedCalls.length = 0; adoptedSeenCalls.clear(); adoptedUnanswered.clear();
    execStreams.clear();
    adoptedCallBytes = 1;
    adoptedHadWork = false; adoptedAmbiguousCalls = false;
  };
  const recordAdoptedTermination = (term, endLine, endRow, notice) => {
    const resumeOffset = scan.adoptedResumeStarts?.get(turn);
    const startOff = resumeOffset ?? adoptedTurnStartOffset ?? activeRootOffset ?? endRow.offset;
    let endReason = terminationEndReason(term, false);
    if (endReason === 'completed') {
      endReason = adoptedUnanswered.size ? 'completed-with-unanswered-calls' : 'completed-after-resume';
    }
    pushAdoptedInterruption({
      turnId: turn, startOffset: startOff, endOffset: endRow.offset + endRow.bytes.length + 1,
      endRef: `${sourceRef}#byte=${notice ? notice.offset : endRow.offset}`,
      endSha256: sha256((notice ? notice : endRow).bytes),
      endReason,
      terminalError: term.terminalError, reason: term.reason,
      calls: [...adoptedCalls], unansweredCalls: [...adoptedUnanswered.values()], hadWork: adoptedHadWork,
    });
    composerBoundary = {ordinal: endLine.ordinal, at: term.at, closedTurn: turn, fromModel: model, mode: turnMode,
      overloaded: term.type === 'task_complete' && provedCapacityFailure(endLine.payload, binding, turn)};
    adoptedBoundary = {...composerBoundary, context: previousContext, permissionsHash};
    lastComposerClosure = turn;
  };
  const interruptedEdge = () => ({ordinal: interrupted.ordinal, at: interrupted.abortAt ?? interrupted.at,
    closedTurn: turn, fromModel: model, mode: turnMode});
  const flushInterruptedAdopted = () => {
    composerBoundary = interruptedEdge();
    adoptedBoundary = {...composerBoundary, context: previousContext, permissionsHash};
    lastComposerClosure = turn;
    if (interrupted.termination) {
      pushAdoptedInterruption({
        turnId: turn, startOffset: interrupted.adoptedStartOffset ?? activeRootOffset ?? interrupted.abortEndOffset,
        endOffset: interrupted.abortEndOffset, endRef: interrupted.noticeRef, endSha256: interrupted.noticeHash,
        endReason: terminationEndReason(interrupted.termination, false),
        terminalError: interrupted.termination.terminalError, reason: interrupted.termination.reason,
        calls: interrupted.adoptedCallsSnapshot, unansweredCalls: interrupted.adoptedUnansweredSnapshot,
        hadWork: interrupted.adoptedHadWork,
      });
    }
    interrupted = null;
  };
  // A retained-page continuation starts immediately after a checked closure.
  // Keep the original seal for classifying inputs, but never reseal new bytes.
  const prior = stream?.parent;
  if (prior) {
    adoptedBoundary = prior.boundary;
    const {context, permissionsHash: fingerprint, permissionBodyHash, environmentSnapshot, afterAbort, ...edge} = adoptedBoundary;
    // The interruption's calls are already recorded. Its following settings
    // must still pass the same checks as on an unsplit page.
    if (afterAbort) interrupted = {phase: 'settings', unsealed: true, at: edge.at, ordinal: edge.ordinal};
    environment = environmentSnapshot ?? null;
    permissionBody = permissionBodyHash ?? null;
    composerBoundary = edge;
    previousContext = context;
    permissionsHash = fingerprint;
    previousOrdinal = edge.ordinal;
    turn = lastComposerClosure = edge.closedTurn;
    model = edge.fromModel;
    turnMode = edge.mode;
    contextAt = Date.parse(edge.at + 'Z');
    controlAt = edge.at;
  }
  const seenTurnContexts = new Set(prior?.seenTurns ?? [turn]);
  // A first read has no verified prefix. Keep the ordinary opening rules
  // above even when the remaining rows must be read incrementally.
  const reader = stream ?? firstRead;
  let index = reader && !withDirectory ? start - 1 : -1;
  let processed = 0, lastDeveloper = null;
  for (const row of reader ? reader.rows() : rows) {
    if (scan.yieldEvery && ++processed % scan.yieldEvery === 0) yield;
    if (row === null) { yield; continue; } // Yield to native cancellation between bounded reads.
    // These records have already entered the streaming digest. Keep them
    // for the same opening check without interpreting them as user input.
    if (fromHeader && header.length < BODY_CONTEXT_INDEX) {
      header.push(row);
      continue;
    }
    if (++index < start) continue;
    if (reader && (index + (prior?.rowsCount ?? 0) >= MAX_ADOPTED_PAGE_ROWS ||
        signals.length + (prior?.signalCount ?? 0) > MAX_INPUT_SIGNALS ||
        controls.length + (prior?.controlCount ?? 0) > MAX_INPUT_CONTROLS)) {
      return empty('native-input-recovery-range-exceeded');
    }
    const line = parseRow(row), payload = line?.payload;
    if (!line) return empty('invalid-complete-tail-record');
    const precedingDeveloper = lastDeveloper;
    lastDeveloper = line.type === 'response_item' && payload?.role === 'developer' ? line : null;
    if (renewalCandidate) {
      const matched = renewalCandidate.match(row, line);
      if (matched === true) {
        previousOrigin = independentOrigin;
        independentOrigin = renewalCandidate.origin;
      }
      if (matched !== null) renewalCandidate = null;
    }
    const afterSeal = crossExtension && row.offset >= sameTurnFrom;
    const supplement = afterSeal && inputIndex < extension.prefixInputs + extension.supplements;
    const freshRoot = afterSeal && !supplement;
    const precedingStamp = previousOrdinal !== null && priorStamp;
    priorStamp = line.timestamp;
    const trigger = line.type === 'event_msg' && payload?.type === 'task_started' && payload.turn_attribution?.turn_trigger;
    const abrupt = trigger === RESUME_TRIGGER && !interrupted && !pendingResume && !scan.adoptedReceipts &&
      !chain && applied?.settings?.reasoning_effort === 'persistent' &&
      hooks[inputIndex]?.turnId === payload.turn_id;
    if (!stream && scan.host && scan.host.turnId !== turn && turn === binding.turnId &&
        scan.retainedCursor &&
        (hostInstructionMessage(line, turn, ['generic.turn_aborted'], true) ||
         trigger === UPDATE_TRIGGER || abrupt)) {
      return empty('native-input-interrupted-root-review-required');
    }
    // A second close or another control cannot discard a partially matched pair.
    const pending = freshRoot ? rootEdge : composerBoundary;
    if ((pending?.queued || pending?.refresh || pending?.prefixNotice) && !pending.complete) {
      const refreshSkills = pending.refresh && !pending.directory &&
        pending.settings?.reasoning_effort === 'persistent' && hostInstructionMessage(line, pending.turnId, ['host_skills.instructions'], true);
      const expected = pending.queued && !pending.skills || refreshSkills ? 'response_item' :
        pending.directory ? 'turn_context' : 'world_state';
      if (line.type !== expected) return empty('native-input-control-unrecognized');
    }
    const orderedSuffix = freshRoot && extension.multipleRoots;
    const gap = !integer(line.ordinal) || previousOrdinal !== null && line.ordinal !== previousOrdinal + 1;
    if (gap) lastOrdinalGap = row.offset;
    if ((ancestor || orderedSuffix || supplementAt || scan.requireReceiptPairs) &&
        (gap || orderedSuffix && previousOrdinal === null)) {
      return empty('native-input-evidence-changed');
    }
    if (scan.requireReceiptPairs && index > receiptThrough &&
        (isUserMessageCompletion(line) || isSessionInputHook(line, binding.sessionId))) {
      return empty('native-captured-input-prefix-mismatch');
    }
    previousOrdinal = line.ordinal ?? null;
    const user = line.type === 'response_item' && payload?.role === 'user';
    const kind = user && payload.internal_chat_message_metadata_passthrough?.content_item_kinds?.[0];
    const workspaceRefresh = kind === 'agents_md.instructions';
    const attrs = payload?.internal_chat_message_metadata_passthrough;
    if (attrs && Object.hasOwn(attrs, 'content_item_kinds') && !Array.isArray(attrs.content_item_kinds)) {
      return empty('native-input-control-unrecognized');
    }
    const sealed = row.offset < scan.retainedCursor?.endOffset;
    // Moving the checkpoint past task_started retains the restart identity.
    // The seal covers only the old prefix. Later records still need witnesses.
    const sameSuffix = !sealed && turn === binding.turnId && lastComposerClosure !== turn;
    const inRestart = restarted && turn === restarted && lastComposerClosure !== turn || sameSuffix && retainedRestart;
    // Older anchors may start inside a rebuild. Its completion requires
    // paired input checks, but never proves attribution or grants controls.
    if (sealed && scan.permissionBaseline && hookAt === null && turn === binding.turnId &&
        completedCompaction(line, binding.sessionId, turn)) sealedRebuild = true;
    const checkRestart = inRestart || sealedRebuild && sameSuffix;
    const restartControls = inRestart || sealed && turn === binding.turnId && scan.permissionBaseline;
    const deadlineNotice = line.type === 'response_item' && payload?.role === 'developer' &&
      attrs?.content_item_kinds?.[0] === 'persistent_mode.turn_budget' && attrs.turn_id === turn && (hookAt !== null || restartControls);
    if ((refreshed || workspaceRefresh || deadlineNotice) && line.ordinal !== undefined &&
        (!integer(line.ordinal) || line.ordinal <= turnOrdinal)) return empty('native-input-control-unrecognized');
    if (integer(line.ordinal)) turnOrdinal = Math.max(turnOrdinal, line.ordinal);
    let browserDirectory = false;
    if (pendingBrowserContext || scan.adoptedReceipts && !sealed && claimsBrowserContext(line)) {
      const opening = !pendingBrowserContext;
      const next = !gap && !chain && !interrupted && !update && lastComposerClosure !== turn &&
        (!taskStart || taskStart.payload?.turn_id === turn) &&
        advanceBrowserContext(pendingBrowserContext, line, turn, activeContextAt);
      if (!next) return empty('native-input-control-needs-reconciliation');
      browserDirectory = next === true;
      pendingBrowserContext = browserDirectory ? null : next;
      if (opening) {
        if (activity && !trackInterruptedRoot(activity, row, line, hooks[inputIndex], sourceRef, true)) activity = null;
        signals.push([row.offset, sha256(row.bytes)]);
        continue;
      }
    }
    const restartWitness = unsealedTriplet?.restart;
    if (restartWitness || checkUnsealed && !sealed) {
      let consumedByTriplet = false;
      if (unsealedTriplet) {
        unsealedTriplet.rows.push(row);
        consumedByTriplet = true;
        if (restartWitness && unsealedTriplet.rows.length === 2 && !isUserMessageCompletion(line)) {
          return empty('native-input-update-unproven');
        }
        if (unsealedTriplet.rows.length === 3) {
          if (restartWitness && !hostInstructionMessage(line, turn, ['hooks.additional_context'], true)) {
            return empty('native-input-update-unproven');
          }
          if (!recentCapturedInput(unsealedTriplet.rows, unsealedTriplet.binding,
              {recentReceipt: unsealedTriplet.receipt, media: true},
              recentReceiptMarker(unsealedTriplet.binding, unsealedTriplet.receipt), sourceRef)) {
            if (restartWitness) return empty('native-input-update-unproven');
            unsealedUnpaired = true;
          } else if (restartWitness && supplementAt) {
            // Closure must follow the whole receipt, including the Hook.
            supplementAt = rolloutUtcTime(line.timestamp);
          }
          unsealedTriplet = null;
        }
      } else if (optionalTriplet) {
        if (optionalTriplet.rows.length === 1) {
          if (isUserMessageCompletion(line)) {
            optionalTriplet.rows.push(row);
            consumedByTriplet = true;
          } else {
            optionalTriplet = null;
          }
        } else if (optionalTriplet.rows.length === 2) {
          optionalTriplet.rows.push(row);
          consumedByTriplet = true;
          if (!recentCapturedInput(optionalTriplet.rows, optionalTriplet.binding,
              {recentReceipt: optionalTriplet.receipt, media: true},
              recentReceiptMarker(optionalTriplet.binding, optionalTriplet.receipt), sourceRef)) {
            unsealedUnpaired = true;
          }
          optionalTriplet = null;
        }
      }
      if (!consumedByTriplet && (isUserMessageCompletion(line) || isSessionInputHook(line, binding.sessionId) ||
          checkUnsealed && !sealed && hasHooksAdditionalContext(line) &&
          (lastComposerClosure === turn || !isValidNonReceiptHostHook(line, turn, binding.sessionId)))) {
        unsealedUnpaired = true;
      }
    }
    const origin = matchOrigin?.(row, line);
    if (checkHookEdges && index === start && line.type === 'turn_context') {
      const opening = visibleHookOpening(start ? rows : header, start || header?.length || 0, binding, line);
      if (opening.conflict) return empty('native-input-control-unrecognized');
      hookRoot = opening.root;
      openingWitness = opening;
      hookPermissions = retainBaseline(scan.permissionBaseline ?? undefined, opening.permissions);
      const pin = scan.originOpening;
      if (opening.start?.turn_attribution?.turn_trigger === 'app_tool_send_message' && opening.settings) {
        const records = start ? rows : header, end = start || header.length;
        const preceding = end >= 2 && parseRow(records[end - 2]);
        const mode = opening.start.collaboration_mode_kind;
        if (preceding?.payload?.type === 'thread_settings_applied' &&
            parseRow(records[end - 1])?.payload?.type === 'task_started' &&
            opening.root !== binding.turnId && opening.root === payload.root_turn_id &&
            producerKeys(preceding.payload, ['type','thread_id','thread_settings']) &&
            checkpointPermissionsMatch(payload, opening.settings, 'settings') &&
            composerCollaborationMatches(opening.settings.collaboration_mode, mode, payload.model)) {
          const offset = records[end - 2].offset;
          const permissions = start && !scan.retainedCursor ? delegationPermissions(records, end, binding, line)
            : pin?.offset === offset && pin.delegationPermissionsSha256;
          const digest = start ? openingBytesDigest(tail.subarray(0, anchorOffset - tailOffset), anchorOffset, offset) : pin?.sha256;
          if (permissions && digest) {
            delegationPin = {offset, sha256: digest, delegationPermissionsSha256: permissions};
            hookPermissions = retainBaseline(hookPermissions, permissions);
            hookSettings = sha(composerSettingsIdentity(opening.settings));
          }
        }
      }
      if (pin?.delegationPermissionsSha256 && !delegationPin) return empty('native-input-evidence-changed');
    }
    // A later turn can include a previously reconciled human record.
    if (origin === false && (!user || turn === binding.turnId)) return empty('native-input-origin-unavailable');
    const pairedStart = !stream && header?.length && !start &&
      payload?.effort === 'persistent' && !Object.hasOwn(payload, 'collaboration_mode');
    if ((stream || pairedStart) && index === start && !prior && !delegationPin) {
      if (line.type !== 'turn_context' || payload?.turn_id !== binding.turnId) return empty('native-input-origin-unavailable');
      if (stream) matchOrigin = originMatcher(line, null, binding, scan.anchorHash, scan.retainedCursor.endOffset);
      if (checkUnsealed && splitModeContext(line) && !scan.originOpening) {
        return empty('native-input-control-needs-reconciliation');
      }
      if (stream?.openingRows || pairedStart) {
        const root = sealedRootStart(header, line, binding);
        if (scan.originOpening && (!splitModeContext(line) || root?.settingsOffset !== scan.originOpening.offset)) {
          return empty('native-input-evidence-changed');
        }
        if (root?.conflict || root && retainedRestart) return empty('native-input-current-turn-conflict');
        if (root) {
          taskStart = root.start;
          activeRootOffset = startOffset = root.offset;
          latestSettings = root.settings;
          if (integer(line.ordinal)) activity = {
            binding: {...binding, turnId: turn}, at: rolloutUtcTime(taskStart.timestamp), ordinal: line.ordinal - 1
          };
        }
      }
    }
    const event = line.type === 'event_msg' ? payload?.type : null;
    // A producer-side witness without its human record cannot be explained
    // away by a restart. Let ordinary receipt matching handle other turns.
    if (!update && !restartWitness && (checkRestart || stream && !sealed && turn === binding.turnId)) {
      const kinds = attrs?.content_item_kinds;
      if (isUserMessageCompletion(line) || event === 'item_started' && payload.item?.type === 'UserMessage' ||
          isSessionInputHook(line, binding.sessionId) ||
          hasHooksAdditionalContext(line) && !isValidNonReceiptHostHook(line, turn, binding.sessionId) ||
          Array.isArray(kinds) && (kinds.includes(UPDATE_NOTICE) ||
            checkRestart && kinds.includes('permissions.approved_command_prefix_saved')) ||
          line.type === 'turn_context' && previousContext && !sameCheckpointSettings(previousContext, payload) ||
          event === 'thread_settings_applied' && latestSettings &&
            canonical(payload.thread_settings) !== canonical(latestSettings)) restartConflict = true;
    }
    if (checkRestart && (restartConflict || gap || event === 'task_started' || event === 'turn_aborted' ||
        scan.restartObservation && event === 'task_complete' || event === 'model_rerouted' ||
        line.type === 'turn_context' && rebuild?.step !== 2 ||
        event === 'thread_settings_applied' && rebuild?.step !== 3)) return empty('native-input-update-unproven');
    if (supplementAt && event === 'task_complete' && turn === sealedPreviousTurn) {
      const closedAt = rolloutUtcTime(line.timestamp);
      if (!closedAt || closedAt < supplementAt) return empty('native-input-current-turn-conflict');
      supplementAt = null;
    }
    const snapshotAt = checkUnsealed && !sealed && composerBoundary?.candidateModel === model &&
      composerSnapshotAt(composerBoundary, line, binding);
    if (checkHookEdges && !freshRoot && previousContext) {
      const boundary = event === 'task_started' || event === 'task_complete' || event === 'thread_settings_applied';
      if (boundary && (!executionIdsMatch(payload, binding.sessionId, payload.turn_id, payload.root_turn_id) ||
          event === 'task_complete' && (hookEdge.start || hookEdge.end) ||
          event === 'task_started' && hookEdge.start)) {
        matchedConflict ||= matchedTurns.has(turn);
        hookConflict = true;
      }
      if (event === 'task_complete') {
        const root = hookRoot ?? previousContext.root_turn_id ?? turn;
        if (!executionIdsMatch(payload, binding.sessionId, turn, root)) {
          matchedConflict ||= matchedTurns.has(turn);
          hookConflict = true;
        }
        hookEdge = {end: payload, root, invalid: Boolean(hookEdge.end || hookEdge.start)};
      } else if (event === 'thread_settings_applied') {
        hookEdge.settings = true;
      } else if (event === 'task_started') {
        if (matchedTurns.has(payload.turn_id)) {
          matchedConflict = true;
          hookConflict = true;
        }
        hookEdge.invalid ||= Boolean(hookEdge.start);
        hookEdge.start = payload;
      }
    }
    if (event === 'task_started') {
      if (scan.adoptedResumeStarts?.has(payload.turn_id)) {
        composerBoundary = null;
        resetAdoptedTurnTracking(row.offset);
      }
      if (scan.adoptedReceipts && !sealed && !interrupted && !chain &&
          ![UPDATE_TRIGGER, RESUME_TRIGGER, 'capacity_retry_manual', 'capacity_retry_automatic'].includes(payload?.turn_attribution?.turn_trigger)) {
        resetAdoptedTurnTracking(row.offset);
      }
      taskStart = line; startOffset = row.offset;
      openingStart = {index, offset: applied?.offset ?? row.offset};
      const at = rolloutUtcTime(line.timestamp);
      activity = stream && at && [null, 'composer'].some(trigger => ordinaryRootStart(payload, binding, {mode: turnMode}, trigger))
        ? {binding: {...binding, turnId: payload.turn_id}, at, ordinal: line.ordinal} : null;
    } else if (activity && !interrupted &&
        !trackInterruptedRoot(activity, row, line, hooks[inputIndex], sourceRef,
          browserDirectory || workspaceRefresh || deadlineNotice || guidance?.section === 'agents_md' ||
          guidance?.section === 'persistent_turn_budget',
          snapshotAt && activity.binding.turnId === composerBoundary.turnId)) activity = null;
    const digest = row.originalSha256 ?? sha256(row.bytes);
    const location = `${sourceRef}#byte=${row.offset}`;
    const adoptedHostFrameTurn = scan.adoptedHostFrames?.get(row.offset);
    if (checkUnsealed && !sealed && (event === 'task_complete' || event === 'turn_aborted') && payload.turn_id === turn) {
      for (const call of unanswered.values()) {
        if (call.requestOffset >= scan.retainedCursor.endOffset) continue;
        const open = {...call, name: null, replyOffset: null, replySha256: null};
        rememberAdoptedCall(open);
        adoptedUnanswered.set(open.id, open);
      }
    }
    if (scan.adoptedReceipts && !sealed && pendingAdoptedAbortNotice) {
      const pendingNotice = pendingAdoptedAbortNotice;
      pendingAdoptedAbortNotice = null;
      const term = line.ordinal === pendingNotice.ordinal + 1 && payload?.turn_id === pendingNotice.turn &&
        parseAdoptedTermination(line, binding, pendingNotice.turn, expectedStartedAt());
      if (!term || term.type !== 'turn_aborted' || term.at < pendingNotice.at ||
          activeContextAt !== null && term.at < activeContextAt ||
          adoptedAmbiguousCalls || !previousContext ||
          !turnMode || !boundedText(model, 200) || lastComposerClosure === turn) {
        return empty('native-input-control-unrecognized');
      }
      recordAdoptedTermination(term, line, row, pendingNotice.noticeRow);
      signals.push([row.offset, digest]);
      activeContextAt = null; hookAt = null;
      continue;
    }
    const afterClosure = scan.adoptedReceipts && !sealed && lastComposerClosure === turn &&
      (!taskStart || taskStart.payload.turn_id === turn);
    const noActiveTurn = scan.adoptedReceipts && !sealed && !chain && !update &&
      (afterClosure || Boolean(interrupted) || taskStart && taskStart.payload.turn_id !== turn);
    if (scan.adoptedReceipts && !sealed && line.type === 'response_item' && payload) {
      const id = payload.call_id, callTurn = payload.internal_chat_message_metadata_passthrough?.turn_id;
      const wrongTurn = callTurn != null && callTurn !== turn;
      if (['function_call', 'custom_tool_call', 'function_call_output', 'custom_tool_call_output', 'local_shell_call'].includes(payload.type) &&
          noActiveTurn) {
        return empty('native-input-control-needs-reconciliation');
      }
      if (['function_call', 'custom_tool_call'].includes(payload.type)) {
        const carried = checkUnsealed
          ? [...unanswered.values()].filter(call => call.requestOffset < scan.retainedCursor.endOffset).length : 0;
        if (!boundedText(id, 200) || adoptedSeenCalls.has(id) || unanswered.has(id) ||
            carried + adoptedUnanswered.size >= MAX_UNANSWERED_EFFECT_CALLS || wrongTurn) {
          adoptedAmbiguousCalls = true;
        } else {
          const entry = {id, kind: payload.type, name: boundedText(payload.name, 200) ? payload.name : null,
            requestOffset: row.offset, requestSha256: digest, replyOffset: null, replySha256: null};
          rememberAdoptedCall(entry);
          if (payload.type === 'custom_tool_call') execProgress(execStreams, line, turn);
          adoptedUnanswered.set(id, entry);
          adoptedHadWork = true;
        }
      } else if (['function_call_output', 'custom_tool_call_output'].includes(payload.type)) {
        // A reply may cross the seal only with the exact open request and turn.
        const prefix = stream && !ambiguousCalls && callTurn === turn && !adoptedSeenCalls.has(id) ? unanswered.get(id) : null;
        const sealedCall = prefix && prefix.requestOffset < scan.retainedCursor.endOffset ? prefix : null;
        const request = boundedText(id, 200) ? adoptedUnanswered.get(id) ?? sealedCall : null;
        if (payload.type === 'custom_tool_call_output' && execProgress(execStreams, line, turn, Boolean(request))) {
          // A stream can start before the checkpoint and report progress
          // after it. Carry the pair once for interruption review.
          const pair = execStreams.get(id).sealedPair;
          if (pair && !adoptedSeenCalls.has(id)) rememberAdoptedCall(pair);
          adoptedHadWork = true;
        } else if (!request || payload.type !== request.kind + '_output' || wrongTurn) {
          adoptedAmbiguousCalls = true;
        } else {
          if (request === sealedCall) {
            rememberAdoptedCall({...request, name: null, replyOffset: row.offset, replySha256: digest});
          } else {
            request.replyOffset = row.offset; request.replySha256 = digest;
            adoptedUnanswered.delete(id);
          }
          adoptedHadWork = true;
        }
      } else if (payload.type === 'local_shell_call') {
        adoptedHadWork = true;
      }
    }
    if (scan.adoptedReceipts && !sealed && event === 'item_completed' &&
        ['CommandExecution', 'McpToolCall', 'FileChange', 'SubAgentActivity', 'CollabAgentToolCall', 'Extension'].includes(payload?.item?.type)) {
      if (noActiveTurn) {
        const at = rolloutUtcTime(line.timestamp);
        const closure = adoptedBoundary?.at;
        if (!afterClosure || !closure || !at || at < closure || payload.thread_id !== binding.sessionId ||
            payload.turn_id !== turn || !executionIdsMatch(payload, binding.sessionId, turn, turn) ||
            !boundedText(payload.item.id, 200) ||
            !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload'], ['metadata'])) {
          return empty('native-input-control-needs-reconciliation');
        }
        // A late completion proves activity; the target effect remains open.
        pushAdoptedInterruption({turnId: turn, startOffset: row.offset, endOffset: row.offset + row.bytes.length + 1,
          endRef: location, endSha256: digest, endReason: 'late-native-tool-completion', calls: [], unansweredCalls: [], hadWork: true});
        adoptedBoundary = {...adoptedBoundary, ordinal: line.ordinal, at};
        if (composerBoundary?.closedTurn === turn) composerBoundary = {...composerBoundary, ordinal: line.ordinal, at};
        signals.push([row.offset, digest]);
        continue;
      }
      adoptedHadWork = true;
    }
    if (scan.adoptedReceipts && !sealed && (!stream || !activity || !taskStart || activeRootOffset === null) &&
        isTurnAbortedNotice(line, turn)) {
      const at = rolloutUtcTime(line.timestamp);
      if (!at || activeContextAt !== null && at < activeContextAt) return empty('native-input-control-unrecognized');
      signals.push([row.offset, digest]);
      pendingAdoptedAbortNotice = {turn, ordinal: line.ordinal, at, offset: row.offset, noticeRow: row};
      continue;
    }
    // A paired transport reply does not settle a business effect. Expose only
    // unanswered requests, the last exchange and the complete interrupted range.
    if (stream && line.type === 'response_item' && payload) {
      const id = payload.call_id;
      if (['function_call','custom_tool_call','function_call_output','custom_tool_call_output'].includes(payload.type) &&
          !inputOwnerMatches(line, binding.sessionId, turn)) ambiguousCalls = true;
      if (['function_call', 'custom_tool_call'].includes(payload.type)) {
        if (!boundedText(id, 200) || unanswered.has(id) || unanswered.size >= MAX_UNANSWERED_EFFECT_CALLS ||
            payload.internal_chat_message_metadata_passthrough?.turn_id !== turn) {
          ambiguousCalls = true;
          if (checkUnsealed && sealed && unanswered.size >= MAX_UNANSWERED_EFFECT_CALLS) {
            return empty(EFFECT_REVIEW_OVER_LIMIT);
          }
        } else {
          lastCall = {id, kind: payload.type, requestOffset: row.offset, requestSha256: digest};
          unanswered.set(id, lastCall);
          if (checkUnsealed && sealed && payload.type === 'custom_tool_call') execProgress(execStreams, line, turn);
        }
      } else if (id) {
        const request = unanswered.get(id);
        if (request && payload.type === request.kind + '_output' && payload.internal_chat_message_metadata_passthrough?.turn_id === turn) {
          request.replyOffset = row.offset; request.replySha256 = digest;
          unanswered.delete(id);
          if (checkUnsealed && sealed && payload.type === 'custom_tool_call_output') {
            execProgress(execStreams, line, turn, true);
            const progress = execStreams.get(id);
            if (progress) progress.sealedPair = {...request, name: 'exec'};
          }
        } else if (checkUnsealed && sealed && execStreams.has(id) &&
                   !(payload.type === 'custom_tool_call_output' && execProgress(execStreams, line, turn))) {
          execStreams.delete(id);
        }
      }
    }
    if (chain) {
      const at = rolloutUtcTime(line.timestamp), p = payload ?? {}, fail = () => empty('native-input-update-unproven');
      if (!at || at < chain.at || gap || !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload'], ['metadata'])) return fail();
      chain.at = at;
      if (line.type !== 'response_item' && event !== 'token_count' && event !== 'item_completed') signals.push([row.offset, digest]);
      if (chain.phase === 'start') {
        const s = chain.settings;
        if (line.type === 'turn_context') {
          if (p.turn_id !== chain.turnId || !executionIdsMatch(p, binding.sessionId, chain.turnId, chain.turnId) || p.model !== s.model ||
              !text(p.cwd) || !samePath(p.cwd, binding.cwd) || p.collaboration_mode?.mode !== turnMode ||
              p.collaboration_mode.settings?.model !== p.model || !checkpointPermissionsMatch(previousContext, p, 'context') ||
              !checkpointPermissionsMatch(p, s, 'settings')) return fail();
          turn = chain.turnId; model = p.model; previousContext = p; seenTurnContexts.add(turn);
          hookRoot = turn;
          // The dedicated recovery reader has consumed this opening.
          hookEdge = {};
          openingWitness = null;
          activeRootOffset = chain.startOffset; lastCall = null; unanswered.clear(); ambiguousCalls = false;
          contextAt = Date.parse(line.timestamp); activeContextAt = at; chain.phase = 'work';
        } else if (!toolDirectoryFrame(line, chain.turnId) && !directoryDelta(line) && composerModelDelta(line) !== s.model &&
            !['model.instructions', 'collaboration_mode.instructions'].some(kind => hostInstructionMessage(line, chain.turnId, [kind], true))) return fail();
        continue;
      }
      if (chain.phase === 'work') {
        const kind = p.internal_chat_message_metadata_passthrough?.content_item_kinds?.[0];
        if (user || ['turn_context', 'compacted'].includes(line.type) ||
            line.type === 'world_state' && !directoryDelta(line) && !environmentDelta(line) ||
            /^(?:task_started|turn_(?!aborted$)|thread_|model_rerouted|interrupt|shutdown|user_message|context_compacted|task_(?!complete$))/u.test(event ?? '')) return fail();
        if (event === 'task_complete' || event === 'turn_aborted') {
          const overloaded = p.error?.codex_error_info === 'server_overloaded';
          if (p.turn_id !== chain.turnId || !executionIdsMatch(p, binding.sessionId, chain.turnId, chain.turnId) || ambiguousCalls ||
              (event === 'turn_aborted' ? p.reason !== 'interrupted' || chain.notice?.ordinal !== line.ordinal - 1 : p.error != null && !overloaded)) return fail();
          if (event === 'task_complete' && !overloaded) {
            // 恢复回合正常结束前不得残留未配对调用；通过后交还普通根核对。
            if (unanswered.size) return fail();
            if (scan.adoptedReceipts && !sealed) {
              const term = parseAdoptedTermination(line, binding, chain.turnId, expectedStartedAt());
              if (!term || term.type !== 'task_complete' || term.terminalError || adoptedAmbiguousCalls ||
                  activeContextAt !== null && term.at < activeContextAt ||
                  !previousContext || !turnMode || !boundedText(model, 200)) return fail();
              composerBoundary = {ordinal: line.ordinal, at: term.at, closedTurn: turn, fromModel: model, mode: turnMode};
              adoptedBoundary = {...composerBoundary, context: previousContext, permissionsHash};
              lastComposerClosure = turn;
              if (freshRoot) rootEdge = {turnId: turn, candidateModel: model, complete: true, context: previousContext, mode: turnMode};
              chain = null; activeContextAt = null; hookAt = null;
              continue;
            }
            if (freshRoot) rootEdge = {turnId: turn, candidateModel: model, complete: true, context: previousContext, mode: turnMode};
            chain = null;
          } else {
            if (scan.adoptedReceipts && !sealed && adoptedAmbiguousCalls) return fail();
            const end = event === 'turn_aborted' ? chain.notice : {ref: location, hash: digest};
            const chainTerm = scan.adoptedReceipts ? parseAdoptedTermination(line, binding, chain.turnId, expectedStartedAt()) : null;
            if (scan.adoptedReceipts && !sealed && !chainTerm) return fail();
            Object.assign(chain, {phase: 'closed', applied: 0, endRef: end.ref, endHash: end.hash, reason: overloaded ? 'server_overloaded' : 'interrupted',
              ...(event === 'turn_aborted' ? {abortRef: location, abortHash: digest} : {}), lastCall,
              unanswered: [...unanswered.values()], effects: chain.work ? 'unverified' : 'no-tool-execution-observed',
              adoptedUnsealed: !sealed,
              adoptedStartOffset: adoptedTurnStartOffset ?? chain.startOffset ?? row.offset,
              adoptedEndOffset: row.offset + row.bytes.length + 1,
              adoptedCallsSnapshot: [...adoptedCalls],
              adoptedUnansweredSnapshot: [...adoptedUnanswered.values()],
              adoptedHadWork: adoptedHadWork || Boolean(chain.work) || Boolean(adoptedCalls.length),
              adoptedTermination: chainTerm});
            continue;
          }
        } else {
          if (kind === 'generic.turn_aborted' && hostInstructionMessage(line, chain.turnId, [kind], true)) {
            chain.notice = {ordinal: line.ordinal, ref: location, hash: digest};
          } else if (event !== 'token_count') chain.work = true;
          continue;
        }
      } else if (event === 'thread_settings_applied') {
        const s = p.thread_settings;
        if (chain.applied >= 2 || !nativeExecutionRecord(line, binding, turn, turn, s?.model) || !consistentComposerEffort(s) ||
            !text(s.cwd) || !samePath(s.cwd, binding.cwd) ||
            s.collaboration_mode?.mode !== turnMode || s.collaboration_mode.settings?.model !== s.model ||
            !checkpointPermissionsMatch(previousContext, s, 'settings')) return fail();
        Object.assign(chain, {settings: s, applied: chain.applied + 1});
        continue;
      } else {
        const trigger = p.turn_attribution?.turn_trigger;
        if (event !== 'task_started' || !chain.applied || seenTurnContexts.has(p.turn_id) || hooks.some(hook => hook.turnId === p.turn_id) ||
            !(chain.reason === 'server_overloaded' ? ['capacity_retry_manual', 'capacity_retry_automatic', RESUME_TRIGGER] : [RESUME_TRIGGER]).includes(trigger) ||
            !ordinaryRootStart(p, binding, {mode: turnMode, closedTurn: chain.turnId}, trigger)) return fail();
        controls.push(hostStep(chain, p, location, digest, row.offset));
        if (scan.adoptedReceipts && chain.adoptedUnsealed) {
          pushAdoptedInterruption({
            turnId: chain.turnId, startOffset: chain.adoptedStartOffset, endOffset: chain.adoptedEndOffset,
            endRef: chain.endRef, endSha256: chain.endHash,
            endReason: chain.adoptedTermination ? terminationEndReason(chain.adoptedTermination, false) :
              (chain.reason === 'server_overloaded' ? 'server-overloaded' : 'interrupted'),
            terminalError: chain.adoptedTermination?.terminalError ?? null, reason: chain.reason,
            calls: chain.adoptedCallsSnapshot, unansweredCalls: chain.adoptedUnansweredSnapshot,
            hadWork: chain.adoptedHadWork,
          });
          resetAdoptedTurnTracking(row.offset);
        }
        chain = {turnId: p.turn_id, phase: 'start', startOffset: row.offset, at, settings: chain.settings, work: false};
        activeContextAt = null; hookAt = null;
        continue;
      }
    }
    // A new root can replace AGENTS.md and refresh its Skill directory before
    // turn_context. Check both producers and the exact workspace copy. The
    // following context still has to reproduce the applied settings.
    if (workspaceRefresh && checkUnsealed && !sealed && !guidance && composerBoundary?.turnId &&
        composerBoundary.turnId !== turn && composerBoundary.settings && !composerBoundary.directory &&
        !composerBoundary.direct && composerBoundary.catalogOrdinal == null && !composerBoundary.currentDate &&
        !composerBoundary.commandSessions && !chain && !update && !interrupted && !pendingResume && !rebuild) {
      const id = composerBoundary.turnId, at = rolloutUtcTime(line.timestamp);
      const body = workspaceGuidanceText(line, binding, id);
      if (!body || !at || at < composerBoundary.at || line.ordinal !== composerBoundary.ordinal + 1 ||
          hooks[inputIndex]?.turnId !== id || sourced.some(record => record.sourceRef === location)) {
        return empty('native-input-control-unrecognized');
      }
      guidance = {root: id, section: 'agents_md', state: {agents_md: {text: body}}, at, index, ordinal: line.ordinal,
        digest, sourceRef: location, disposition: 'host-workspace-instructions-require-review'};
      signals.push([row.offset, digest]);
      continue;
    }
    if (guidance?.root) {
      const at = rolloutUtcTime(line.timestamp);
      if (!at || at < guidance.at || index !== guidance.index + 1 || line.ordinal !== guidance.ordinal + 1 ||
          composerBoundary?.turnId !== guidance.root) return empty('native-input-control-unrecognized');
      if (!guidance.skills) {
        if (!hostInstructionMessage(line, guidance.root, ['host_skills.instructions'], true)) {
          return empty('native-input-control-unrecognized');
        }
        Object.assign(guidance, {at, index, ordinal: line.ordinal, skills: true});
        signals.push([row.offset, digest]);
        continue;
      }
      const state = payload?.state;
      if (!producerKeys(state, ['agents_md','environments','host_skills']) ||
          !producerKeys(state.environments, ['subagents']) || typeof state.environments.subagents !== 'string' ||
          !directoryDelta({...line, payload: {...payload, state: {
            environments: state.environments, host_skills: state.host_skills}}})) {
        return empty('native-input-control-unrecognized');
      }
      guidance.state = {...state, ...guidance.state};
      composerBoundary = {...composerBoundary, at, ordinal: line.ordinal, directory: true, catalogOrdinal: guidance.ordinal};
    }
    if (guidance) {
      const deadline = guidance.section === 'persistent_turn_budget';
      if (line.type !== 'world_state' || !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) ||
          !producerKeys(payload, ['full', 'state']) || payload.full !== false ||
          index !== guidance.index + 1 || !integer(line.ordinal) || line.ordinal !== guidance.ordinal + 1 ||
          !(deadline ? deadlineDelta(payload.state) : canonical(payload.state) === canonical(guidance.state)) ||
          !rolloutUtcTime(line.timestamp) || rolloutUtcTime(line.timestamp) < guidance.at) return empty('native-input-control-unrecognized');
      if (deadline) controlAt = rolloutUtcTime(line.timestamp);
      if (guidance.section === 'agents_md') {
        controlAt = rolloutUtcTime(line.timestamp);
        refreshed = true;
      }
      signals.push([row.offset, digest]);
      controls.push({turnId: guidance.root ?? turn, sourceRef: location, recordOffset: row.offset,
        recordSha256: digest, type: 'world_state', section: guidance.section, messageSourceRef: guidance.sourceRef,
        messageSha256: guidance.digest, ...guidance.snapshot, controlDisposition: guidance.disposition});
      guidance = null;
      continue;
    }
    if (deadlineNotice) {
      const stamp = /^<developer_instructions>The task deadline is (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) UTC\. This replaces the previous task deadline\.<\/developer_instructions>$/u
        .exec(payload.content?.[0]?.text)?.[1];
      if (!stamp || !rolloutUtcTime(stamp.replace(' ', 'T') + 'Z') || previousContext?.turn_id !== turn ||
          !executionIdsMatch(previousContext, binding.sessionId, turn, turn) ||
          lastPersistentModel({context: pairedView?.turn_id === turn ? pairedView : previousContext}) !== model ||
          !hostInstructionMessage(line, turn, ['persistent_mode.turn_budget'], true) ||
          noActiveTurn || lastComposerClosure === turn || taskStart && taskStart.payload.turn_id !== turn ||
          interrupted || update || chain || pendingResume || rebuild || rolloutUtcTime(line.timestamp) < (hookAt ?? activeContextAt)) {
        return empty('native-input-control-unrecognized');
      }
      guidance = {section: 'persistent_turn_budget', disposition: 'host-control-not-human-or-permission'};
    } else if (workspaceRefresh) {
      const activeRoot = freshRoot
        ? rootEdge ? rootEdge.complete && turn === rootEdge.turnId : prefixTurnMatched && turn === sealedPreviousTurn
        : turn === suffix.turnId || turn === binding.turnId || activity?.epoch;
      // A retained page can start at the bound turn context, after task_started.
      const active = ancestor ? checkUnsealed && seenTurnContexts.has(turn) &&
        (taskStart ? activeRootOffset === startOffset && taskStart.payload.turn_id === turn : turn === binding.turnId) : activeRoot;
      if (!sealed && (!active || rebuild || pendingResume || chain || update || interrupted ||
          noActiveTurn || lastComposerClosure === turn || taskStart && taskStart.payload.turn_id !== turn ||
          hookAt === null || rolloutUtcTime(line.timestamp) < hookAt ||
          sourced.some(record => record.sourceRef === location))) return empty('native-input-control-unrecognized');
      const body = workspaceGuidanceText(line, binding, turn);
      if (!body) return empty('native-input-control-unrecognized');
      guidance = {section: 'agents_md', state: {agents_md: {text: body}}, disposition: 'host-workspace-instructions-require-review'};
    } else if (stream && environment && hookAt !== null && !pendingResume && !rebuild && (!freshRoot || rootEdge?.complete) &&
        kind === 'environments.environment_context' &&
        !sourced.some(record => record.sourceRef === location) &&
        hostInstructionMessage(line, turn, [kind], line.metadata?.model_search_state === undefined)) {
      const date = composerEnvironmentDate(line, turn);
      const prefix = `<environment_context>\n  <current_date>${date}</current_date>\n`;
      const body = payload.content[0].text;
      if (!rolloutUtcTime(date + 'T00:00:00Z') || rolloutUtcTime(line.timestamp) < hookAt ||
          !body.startsWith(prefix) || sha256(body.slice(prefix.length)) !== environment.suffix) {
        return empty('native-input-control-unrecognized');
      }
      guidance = {section: 'environments', state: {environments: {current_date: date}}, disposition: 'host-environment-date-requires-review',
        snapshot: {snapshotSourceRef: environment.sourceRef, snapshotSha256: environment.digest}};
    }
    if (guidance) {
      const at = rolloutUtcTime(line.timestamp);
      if (!activeContextAt || !at || at < activeContextAt || controlAt !== null && at < controlAt ||
          !integer(line.ordinal)) return empty('native-input-control-unrecognized');
      signals.push([row.offset, digest]);
      Object.assign(guidance, {at, index, ordinal: line.ordinal, digest, sourceRef: location});
      continue;
    }
    if (stream && line.type === 'world_state' && (payload?.full || payload?.state?.environments)) {
      environment = payload.full === true && payload.state?.environments ?
        environmentSnapshot(payload.state.environments, location, digest) : null;
    }
    const checkedGrowth = stream?.extendRange && row.offset >= scan.verifiedSpan.endOffset;
    // The context itself still goes through the ordinary identity checks.
    // Old updates can also remove tools. Only the paired catalogue selects
    // the persistent restart format when a later receipt shares this root.
    if (update?.canRestart && !update.receiptAbsent && !update.abrupt) {
      if (line.ordinal === update.startOrdinal + 1 && desktopRestartFrame(update, line, binding)) {
        update.first = [row.offset, digest];
      } else if (line.ordinal === update.startOrdinal + 2 && update.first &&
          attrs?.content_item_kinds?.includes('permissions.approved_command_prefix_saved')) {
        signals.push(update.first);
        update.receiptAbsent = true;
      }
    }
    if (update?.canLinkReceipt && line.ordinal === update.startOrdinal + 1 &&
        attrs?.content_item_kinds?.[0] === 'exec.command_sessions') update.receiptedUpdate = true;
    if ((update?.receiptAbsent || update?.abrupt || update?.receiptedUpdate && !update.notice) && line.type !== 'turn_context') {
      if (gap || !updateFrame(update, line, binding)) return empty('native-input-update-unproven');
      signals.push([row.offset, digest]);
      if (payload.state?.permissions) {
        restartPrefixes = {hash: sha(payload.state.permissions.approved_command_prefixes), abrupt: update.abrupt};
        update.permissionDirectory = {turnId: update.turnId, type: 'world_state', section: 'permissions',
          sourceRef: location, recordOffset: row.offset, recordSha256: digest, controlDisposition: APPROVED_PREFIX_REVIEW};
        controls.push(update.permissionDirectory);
      } else if (update.receiptedUpdate && update.noticeId) {
        update.notice = true;
      } else if (update.complete && attrs?.content_item_kinds?.[0] === UPDATE_NOTICE) {
        update.noticeId = payload.id;
        update.noticeRef = location; update.noticeHash = digest;
      } else if (update.complete && !update.receiptedUpdate) {
        controls.push(interruptionRecord(update, location, row.offset, digest));
        restarted = turn;
        update = null;
      }
      continue;
    }
    const verifyRestartPermissions = scan.restartObservation || checkRestart;
    if ((verifyRestartPermissions || checkedGrowth || crossExtension || sealed || ancestor || scan.adoptedReceipts) && line.type === 'world_state' && (payload?.full || Object.hasOwn(payload?.state ?? {}, 'permissions'))) {
      // A checked old prefix supplies the permission baseline. A later delta or
      // changed full snapshot invalidates it until a new checkpoint is bound.
      const permission = payload?.state?.permissions;
      const fingerprint = worldPermissionHash(payload);
      // An approved-prefix announcement never grants access. Verify the exact
      // catalogue against a later full snapshot with the original instructions.
      const body = fingerprint && producerKeys(permission, ['instructions', 'approved_command_prefixes'])
        ? sha(permission.instructions) : null;
      if (restartPrefixes) {
        if (!body || body !== permissionBody || sha(permission.approved_command_prefixes) !== restartPrefixes.hash ||
            rebuild?.step !== 1) return empty('native-input-update-unproven');
        restartPrefixes = null;
        permissionsHash = fingerprint;
      } else if ((!verifyRestartPermissions || sealed) && !checkedGrowth && !freshRoot && !rebuild &&
          (!ancestor || sealed) && (ancestor || !scan.adoptedReceipts)) {
        permissionsHash = fingerprint;
        permissionBody = body;
      }
      else if (ancestor && scan.adoptedReceipts && !sealed) {
        if (pendingDirectory) {
          if (!body || body !== permissionBody || sha(permission.approved_command_prefixes) !== pendingDirectory) {
            return empty('native-adopted-permission-delta-unverified');
          }
          pendingDirectory = null;
          permissionsHash = fingerprint;
        } else if (composerBoundary?.prefixNotice && !composerBoundary.directory && permissionBody &&
            permissionsHash && !permissionsChanged && prefixToolDelta(line)) {
          pendingDirectory = sha(permission.approved_command_prefixes);
        } else if (payload.full !== true) {
          permissionsChanged = true; permissionsHash = null;
        } else if (Object.hasOwn(payload?.state ?? {}, 'permissions')) {
          if (fingerprint === null || permissionsHash !== null && fingerprint !== permissionsHash) {
            permissionsChanged = true; permissionsHash = null;
          } else if (permissionsHash === null && !permissionsChanged) {
            permissionsHash = fingerprint;
            permissionBody = body;
          }
        } else if (permissionsHash !== null) {
          permissionsChanged = true; permissionsHash = null;
        }
      } else if (!ancestor && scan.adoptedReceipts) {
        if (payload.full !== true) return empty(mixedPermissionReason(payload) ?? 'native-input-evidence-changed');
        if (Object.hasOwn(payload?.state ?? {}, 'permissions') && fingerprint === null) return empty('native-input-evidence-changed');
        if (permissionsHash !== null) {
          if (fingerprint === null || fingerprint !== permissionsHash) return empty('native-input-evidence-changed');
        } else if (fingerprint !== null) {
          permissionsHash = fingerprint;
        }
      } else if (permissionsHash !== null && (fingerprint === null || fingerprint !== permissionsHash)) {
        permissionsChanged = true;
        permissionsHash = null;
      }
    }
    const startingUpdate = trigger === UPDATE_TRIGGER || abrupt || trigger === RESUME_TRIGGER && interrupted?.phase === 'start';
    const preparingUpdate = event === 'thread_settings_applied' && (interrupted?.phase === 'settings' ||
      freshRoot && !rootEdge && activeContextAt !== null);
    // A second settings record or a queued root also rules out an adjacent
    // resume. Rejoin the ordinary path before checking the new frame.
    const repeated = interrupted?.phase === 'start' && event === 'thread_settings_applied';
    if (scan.adoptedReceipts && interrupted?.unsealed &&
        (interrupted.phase === 'settings' || interrupted.phase === 'start') &&
        (repeated || event === 'task_started' && trigger !== RESUME_TRIGGER && trigger !== UPDATE_TRIGGER)) {
      const at = rolloutUtcTime(line.timestamp);
      if (!at || at < interrupted.at || line.ordinal !== interrupted.ordinal + 1) {
        return empty('native-input-control-needs-reconciliation');
      }
      // A direct queue is checked below with its Hook and paired refresh.
      const queued = trigger === 'queue' && interrupted.phase === 'settings';
      if (!repeated && !queued && (!['composer', null].includes(trigger) || seenTurnContexts.has(payload.turn_id) ||
          !ordinaryRootStart(payload, binding, {mode: turnMode, closedTurn: turn}, trigger))) {
        return empty('native-input-control-needs-reconciliation');
      }
      const next = interrupted.independent;
      if (interrupted.phase === 'start' && (!applied || next?.candidateModel !== model ||
          !checkpointPermissionsMatch(previousContext, next.settings, 'settings'))) {
        return empty('native-input-control-needs-reconciliation');
      }
      flushInterruptedAdopted();
      if (next) {
        composerBoundary = next;
        applied = null;
      }
      activeContextAt = null; hookAt = null;
      if (!repeated) resetAdoptedTurnTracking(row.offset);
    }
    if (interrupted) {
      const at = rolloutUtcTime(line.timestamp);
      if (!at || at < interrupted.at || line.ordinal !== interrupted.ordinal + 1 ||
          (interrupted.phase === 'abort' ? event !== 'turn_aborted' :
            interrupted.phase === 'settings' ? !preparingUpdate : trigger !== RESUME_TRIGGER)) {
        return empty('native-input-control-needs-reconciliation');
      }
      if (interrupted.phase === 'settings' && scan.adoptedReceipts && interrupted.unsealed) {
        // An actual resume can name its predecessor. An independent start
        // must instead reproduce the ordinary thread settings transition.
        interrupted.independent = composerModelBoundary(interruptedEdge(), line, event, binding, turn, model, turnMode);
      }
      Object.assign(interrupted, {at, ordinal: line.ordinal});
    } else if (stream && !resumes[resumeIndex] &&
        payload?.internal_chat_message_metadata_passthrough?.content_item_kinds?.includes('generic.turn_aborted')) {
      if (update || !hookAt || !activeContextAt || !taskStart || activeRootOffset === null ||
          !['composer', null].some(value => ordinaryRootStart(taskStart.payload, binding, {mode: turnMode}, value)) ||
          taskStart.payload.turn_id !== turn || lastOrdinalGap >= activeRootOffset ||
          !(hostInstructionMessage(line, turn, ['generic.turn_aborted'], true) ||
            scan.adoptedReceipts && !sealed && isTurnAbortedNotice(line, turn)) ||
          !rolloutUtcTime(line.timestamp) || rolloutUtcTime(line.timestamp) < hookAt) return empty('native-input-control-unrecognized');
      interrupted = {phase: 'abort', at: rolloutUtcTime(line.timestamp), ordinal: line.ordinal, noticeRef: location, noticeHash: digest};
      signals.push([row.offset, digest]);
    }
    if (applied?.required && !startingUpdate) return empty('native-input-current-turn-conflict');
    if (startingUpdate) {
      // An interrupted source needs its actual task_started, which precedes its context.
      if (independentOrigin?.source.turnId === turn) independentOrigin = previousOrigin;
      const settings = applied?.settings, next = hooks[inputIndex], at = rolloutUtcTime(line.timestamp);
      // Recheck host-only recovery in the sealed byte prefix as well as on first extension.
      const hostless = trigger === RESUME_TRIGGER && interrupted && (sealed || freshRoot && extension.multipleRoots) &&
        !hooks.some(hook => hook.turnId === payload.turn_id);
      const nextAfterRestart = freshRoot && !extension.multipleRoots && next?.turnId === suffix.turnId &&
        turn === sealedPreviousTurn;
      const canRestart = (trigger === UPDATE_TRIGGER || abrupt) && !restarted && !restartConflict && !interrupted && !scan.adoptedReceipts &&
        applied?.at >= hookAt && applied.at >= activeContextAt &&
        (nextAfterRestart || sealed && next || scan.restartObservation && !next && payload.turn_id === scan.expectedTurnId) &&
        (next?.turnId === payload.turn_id || !hooks.some(hook => hook.turnId === payload.turn_id)) &&
        turn === binding.turnId && (sealed || row.offset >= sameTurnFrom) && permissionsHash && permissionBody && !permissionsChanged &&
        settings?.reasoning_effort === 'persistent' && previousContext &&
        lastPersistentModel({context: abrupt && pairedView?.turn_id === turn ? pairedView : previousContext}) === model;
      const receiptAbsent = canRestart && next?.turnId !== payload.turn_id;
      // An abrupt Desktop restart has no abort pair. Its exact producer frames,
      // a real new receipt and a corroborating full permissions snapshot are mandatory.
      if (abrupt && (!canRestart || receiptAbsent)) return empty('native-input-update-unproven');
      if (!stream || update || !applied?.unchanged || !at || at < applied.at || applied.ordinal + 1 !== line.ordinal ||
          !activeContextAt || !hookAt || activeRootOffset === null || lastOrdinalGap >= activeRootOffset ||
          ambiguousCalls || lastComposerClosure === turn ||
          !producerKeys(line, ['ordinal','timestamp','type','payload']) || seenTurnContexts.has(payload.turn_id) ||
          next?.turnId !== payload.turn_id && !hostless && !receiptAbsent || (freshRoot && (!prefixTurnMatched || rootEdge && !rootEdge.complete)) ||
          !ordinaryRootStart(payload, binding, {mode: turnMode}, trigger) ||
          !checkpointPermissionsMatch(previousContext, settings, 'settings') || !consistentComposerEffort(settings) ||
          settings.model !== model || !samePath(settings.cwd, binding.cwd)) return empty('native-input-update-unproven');
      if (hostless) {
        const prev = {turnId: turn, startOffset: activeRootOffset, endRef: interrupted.noticeRef, endHash: interrupted.noticeHash,
          abortRef: interrupted.abortRef, abortHash: interrupted.abortHash, reason: 'interrupted', lastCall,
          unanswered: [...unanswered.values()], effects: interrupted.businessEffects};
        controls.push(hostStep(prev, payload, location, digest, row.offset));
        if (scan.adoptedReceipts && interrupted.unsealed) {
          if (adoptedAmbiguousCalls) return empty('native-input-control-needs-reconciliation');
          pushAdoptedInterruption({
            turnId: turn, startOffset: interrupted.adoptedStartOffset ?? activeRootOffset ?? row.offset,
            endOffset: interrupted.abortEndOffset ?? (row.offset + row.bytes.length + 1),
            endRef: interrupted.noticeRef, endSha256: interrupted.noticeHash,
            endReason: interrupted.termination ? terminationEndReason(interrupted.termination, false) : 'interrupted',
            terminalError: interrupted.termination?.terminalError ?? null,
            reason: interrupted.termination?.reason ?? 'interrupted',
            calls: interrupted.adoptedCallsSnapshot ?? [...adoptedCalls],
            unansweredCalls: interrupted.adoptedUnansweredSnapshot ?? [...adoptedUnanswered.values()],
            hadWork: Boolean(interrupted.adoptedHadWork || interrupted.businessEffects === 'unverified' || adoptedCalls.length),
          });
          resetAdoptedTurnTracking(row.offset);
        }
        chain = {turnId: payload.turn_id, phase: 'start', startOffset: row.offset, at, settings, work: false};
        interrupted = null; applied = null; activity = null; activeContextAt = null; hookAt = null;
        signals.push([row.offset, digest]);
        continue;
      }
      update = {trigger, canRestart, receiptAbsent, abrupt, turnId: payload.turn_id, candidateModel: model, mode: turnMode, settings, multipleRoots: true, direct: true,
        attribution: payload.turn_attribution, previousContext, previousTurn: turn,
        previousStartOffset: activeRootOffset, lastCall, unanswered: [...unanswered.values()],
        startRef: location, startHash: digest, startOrdinal: line.ordinal, at, ordinal: line.ordinal,
        adoptedUnsealed: Boolean(interrupted ? interrupted.unsealed : !sealed),
        adoptedStartOffset: interrupted?.adoptedStartOffset ?? adoptedTurnStartOffset ?? activeRootOffset ?? row.offset,
        adoptedEndOffset: interrupted?.abortEndOffset ?? (row.offset + row.bytes.length + 1),
        adoptedCallsSnapshot: interrupted?.adoptedCallsSnapshot ?? [...adoptedCalls],
        adoptedUnansweredSnapshot: interrupted?.adoptedUnansweredSnapshot ?? [...adoptedUnanswered.values()],
        adoptedHadWork: Boolean(interrupted?.adoptedHadWork || adoptedHadWork || interrupted?.businessEffects === 'unverified' || lastCall || unanswered.size),
        adoptedTermination: interrupted?.termination ?? null,
        adoptedAmbiguous: adoptedAmbiguousCalls};
      // Across adjacent roots, a persistent desktop update may leave permissions
      // unchanged. Require the actual next receipt and its full rebuild. On
      // reread the retained cursor authenticates the same sequence of bytes.
      update.canLinkReceipt = trigger === UPDATE_TRIGGER && !restarted && !restartConflict && !interrupted &&
        !scan.adoptedReceipts && (sealed || freshRoot && extension.multipleRoots) && turn !== binding.turnId &&
        applied.at >= hookAt && applied.at >= activeContextAt && next?.turnId === payload.turn_id &&
        permissionsHash && !permissionsChanged && settings.reasoning_effort === 'persistent' &&
        pairedView?.turn_id === turn && lastPersistentModel({context: pairedView}) === model;
      if (interrupted) {
        Object.assign(update, {noticeRef: interrupted.noticeRef, noticeHash: interrupted.noticeHash,
          businessEffects: interrupted.businessEffects, abortRef: interrupted.abortRef, abortHash: interrupted.abortHash});
        interrupted = null;
      }
      if (scan.adoptedReceipts && update.adoptedUnsealed) resetAdoptedTurnTracking(row.offset);
      if (freshRoot) rootEdge = update;
    }
    if (update && gap) return empty('native-input-evidence-changed');
    if (update?.notice && (event === 'task_started' || event === 'task_complete' ||
        line.type === 'turn_context' && payload.turn_id !== update.turnId)) return empty('native-input-update-unproven');
    const verifyingUpdate = update && !update.notice;
    if (verifyingUpdate && !startingUpdate) {
      if (!updateFrame(update, line, binding)) return empty('native-input-update-unproven');
      if (line.type === 'turn_context') { update.complete = true; update.context = payload; }
      if (update.notice && update.trigger === UPDATE_TRIGGER) {
        update.noticeRef = location; update.noticeHash = digest;
      }
      if (update.abrupt) {
        controls.push(interruptionRecord(update, location, row.offset, digest));
        restarted = update.turnId;
        update = null;
      }
    }
    if (update?.trigger === RESUME_TRIGGER && update.notice && !verifyingUpdate && !user) {
      const resumed = {...binding, turnId: update.turnId, model: update.candidateModel};
      if (!resumedOutput(row, line, resumed)) return empty('native-input-update-unproven');
    }
    if (event === 'thread_settings_applied') {
      const settings = payload.thread_settings;
      applied = {settings, offset: row.offset, unchanged: latestSettings && canonical(settings) === canonical(latestSettings),
        at: rolloutUtcTime(line.timestamp), ordinal: line.ordinal, required: preparingUpdate};
      if (!applied.at || !nativeExecutionRecord(line, binding, turn, turn, model) || !text(settings?.cwd)) applied = null;
      if (preparingUpdate && !applied) return empty('native-input-update-unproven');
      if (interrupted) interrupted.phase = 'start';
      latestSettings = applied?.settings;
    } else applied = null;
    // The origin of a Desktop restart may begin after task_started. Older
    // checkpoints can establish its digest only inside a fully sealed rebuild.
    const rebuilding = rebuild || line.type === 'compacted';
    let rebuildingContext = rebuild?.step === 2;
    const delegation = delegationPin && turn === binding.turnId &&
      openingWitness?.start?.turn_attribution?.turn_trigger === 'app_tool_send_message';
    if (delegation && line.type === 'token_usage_record') {
      delegatedUsageHash = nativeRootUsage(line, binding, turn, model, hookRoot) ? sha(payload) : null;
    }
    if (checkHookEdges && !freshRoot && turn === binding.turnId && hookRoot === turn &&
        matchedTurns.has(turn)) {
      composerUsage = composerRebuildUsage(composerUsage, composerResponses, composerCompletions,
        row, line, binding, turn, model, hookAt);
    } else composerUsage = null;
    // A Hook can be the last input before a rebuild on either side of
    // the retained cursor. Check the *prior* permissions and settings and
    // the complete ordered sequence even in the short reader.
    if (hookRebuild) {
      const {prior, edge} = hookRebuild;
      // An initial split-mode opening can precede the first full world.
      // That world supplies the first permissions, never a replacement.
      if (prior.step === 1 && edge.firstPermissions) {
        hookRebuild.permissions = hookPermissions = worldPermissionHash(payload);
      }
      const permissions = hookRebuild.permissions;
      const next = nextCheckpointRebuild(prior, line, binding, edge, permissions, previousContext);
      if (next === false && (edge.delegationRoot || edge.composerUsage || prior.step >= 3)) matchedConflict = true;
      if (prior.step === 2 && next) rebuildingContext = true;
      hookRebuild = next ? {...hookRebuild, prior: next} : null;
    } else if (checkHookEdges && !freshRoot && line.type === 'world_state' &&
        (payload?.full || Object.hasOwn(payload?.state ?? {}, 'permissions'))) {
      hookPermissions = retainBaseline(hookPermissions, worldPermissionHash(payload));
    }
    if (checkHookEdges && !freshRoot && matchedTurns.has(turn)) {
      const root = hookRoot ?? turn;
      const at = rolloutUtcTime(line.timestamp);
      if (event === 'thread_settings_applied') {
        hookSettings = retainBaseline(hookSettings, latestSettings ? sha(composerSettingsIdentity(latestSettings)) : null);
      }
      if (line.type === 'compacted') {
        const attr = taskStart?.payload.turn_attribution ?? openingWitness?.start?.turn_attribution;
        const unnumbered = line.ordinal === undefined && !previousContext?.root_turn_id &&
          payload && executionIdsMatch(payload, binding.sessionId, turn, root);
        const legacy = unnumbered && producerKeys(payload, [], ['kind', 'message', 'replacement_history']) &&
          (text(payload.kind) || text(payload.message) || Array.isArray(payload.replacement_history));
        const desktop = unnumbered && rebuildReceiptMatches(payload, binding.sessionId, turn) &&
          producerKeys(payload.resume_metadata, ['last_started_turn_id']) &&
          executionIdsMatch(payload.latest_token_usage_record, binding.sessionId, turn, root);
        compactedAt = legacy || at && at >= hookAt && desktop ? {index, turn, at, legacy} : null;
        const settings = latestSettings ?? openingWitness?.settings;
        if (integer(line.ordinal) && at && at >= hookAt && (turn === root || delegation) && attr && !rebuild &&
            hookSettings && settings?.model === model && consistentComposerEffort(settings) &&
            checkpointPermissionsMatch(previousContext, settings, 'settings')) {
          const mode = taskStart?.payload.collaboration_mode_kind ?? openingWitness?.start?.collaboration_mode_kind;
          const view = pairedContext(previousContext, settings, mode);
          const edge = {turnId: turn, candidateModel: model, context: previousContext, settings,
            mode: turnMode ?? view.collaboration_mode?.mode, attribution: attr, complete: true};
          if (delegation) Object.assign(edge, {delegationRoot: root, delegatedUsageHash, mode});
          else if (attr.turn_trigger === 'composer') edge.composerUsage = composerUsage?.hash;
          const permissions = hookPermissions === undefined ? permissionsHash : hookPermissions;
          edge.firstPermissions = hookPermissions === undefined && !permissions && !permissionsChanged &&
            turn === binding.turnId && view !== previousContext && !scan.permissionBaseline;
          const prior = nextCheckpointRebuild(null, line, binding, edge, permissions, previousContext);
          if (prior) hookRebuild = {edge, permissions, prior};
        }
        composerUsage = null;
        if (delegation) {
          if (!hookRebuild) matchedConflict = true;
          delegatedUsageHash = null;
        }
      } else if (compactedAt?.turn === turn && index === compactedAt.index + 1 &&
          !compactedAt.legacy && at && at >= compactedAt.at && line.type === 'world_state' &&
          payload?.full === true && line.ordinal === undefined &&
          producerKeys(payload, ['full', 'state']) && producerKeys(payload.state, [])) {
        restoredAt = {index, at, turn};
      }
    }
    const attribution = rebuild ? rootEdge?.attribution : payload?.resume_metadata?.turn_attribution;
    const restartAnchor = !taskStart && turn === binding.turnId && scan.permissionBaseline &&
      (retainedRestart || attribution?.turn_trigger === UPDATE_TRIGGER);
    if (restartAnchor && rebuilding && (!sealed && !retainedRestart ||
        !rootAttribution(attribution, turn, UPDATE_TRIGGER) || previousContext?.root_turn_id !== turn ||
        retainedRestart && sha(attribution) !== retainedRestart)) return empty('native-input-current-turn-conflict');
    const segment = (checkedGrowth && turn === binding.turnId || inRestart || restartAnchor) &&
      !chain && !update && !pendingResume && !interrupted && rebuilding;
    if (!rootEdge && line.type === 'compacted' &&
        (segment || freshRoot && turn === sealedPreviousTurn && prefixTurnMatched) &&
        previousContext?.turn_id === turn && lastComposerClosure !== turn && latestSettings?.model === model &&
        consistentComposerEffort(latestSettings) && checkpointPermissionsMatch(previousContext, latestSettings, 'settings') &&
        (restartAnchor || taskStart?.payload.turn_id === turn && activeRootOffset !== null)) {
      rootEdge = {turnId: turn, candidateModel: model, complete: true, context: previousContext, mode: turnMode,
        attribution: restartAnchor ? attribution : taskStart.payload.turn_attribution, settings: latestSettings};
    }
    if (freshRoot && extension.multipleRoots && (line.type === 'world_state' && payload?.full && rebuild?.step !== 1 ||
        line.type === 'compacted' && !rootEdge?.turnId)) return empty('native-input-current-turn-conflict');
    const ordinaryRoot = freshRoot && !verifyingUpdate && !preparingUpdate;
    if (segment && !rootEdge?.complete) return empty('native-input-current-turn-conflict');
    const updateRebuild = update?.receiptedUpdate && update.notice && rebuilding;
    if (updateRebuild || segment || ordinaryRoot && (rebuild || rootEdge?.complete && line.type === 'compacted' ||
        !rootEdge?.complete && rootEdge?.usageHash)) {
      const context = rebuild?.step === 2;
      rebuild = nextCheckpointRebuild(rebuild, line, binding, updateRebuild ? update : rootEdge, permissionsHash, previousContext);
      if (rebuild === false) return empty('native-input-current-turn-conflict');
      if (!rebuild && updateRebuild) update.rebuilt = true;
      if (context && inRestart && !rootEdge.abrupt && hookAt === null && stream?.restartRoot && hooks[inputIndex]?.turnId === turn &&
          !unanswered.size && !ambiguousCalls && !unresolvedBoundary) {
        const next = {...binding, turnId: turn, model}, promptSha256 = hooks[inputIndex].promptSha256;
        stream.restartRoot();
        renewalCandidate = {origin: {source: next, promptSha256, offset: row.offset,
          restartSha256: rootAttribution(rootEdge.attribution, turn, UPDATE_TRIGGER) ? sha(rootEdge.attribution) : null},
          match: originMatcher(line, null, next, promptSha256, scan.retainedCursor.endOffset, true)};
      }
      if (segment && !rebuild) {
        if (restartAnchor && !retainedRestart) retainedRestart = sha(rootEdge.attribution);
        // A same-turn rebind can cover growth beyond the original short seal.
        if (checkedGrowth) stream.extendRange(row.endOffset);
        if (!freshRoot) rootEdge = null;
      }
      if (context && !updateRebuild && !rootEdge.complete) rootEdge = {...rootEdge, complete: true, context: payload};
    } else if (ordinaryRoot && (!rootEdge?.complete ||
        (extension.multipleRoots || rootEdge.turnId === sealedPreviousTurn || rootEdge.turnId === restarted) && event === 'task_complete')) {
      const previous = rootEdge?.closedTurn ?? sealedPreviousTurn;
      const next = extension.multipleRoots ? {turnId: hooks[inputIndex]?.turnId} : suffix;
      const closed = rootEdge?.complete ? rootEdge.turnId : previous;
      rootEdge = nextCheckpointRoot(rootEdge?.complete ? null : rootEdge, line, event, binding, turn, model, turnMode,
        closed, next, prefixTurnMatched, lastComposerClosure, seenTurnContexts, previousContext, extension.multipleRoots, expectedStartedAt());
      if (rootEdge === false) return empty('native-input-current-turn-conflict');
    } else if (ordinaryRoot && line.type === 'turn_context') {
      // Only adjacent repeats are restatements. A rebuild after an input
      // follows the separate, fully checked transition above.
      const at = rolloutUtcTime(line.timestamp);
      if (!checkHookEdges || contextIndex + 1 !== index || gap || !activeContextAt || !at || at < activeContextAt ||
          !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) ||
          rootEdge.turnId !== turn || !rootEdge.context || payload?.turn_id !== turn ||
          !executionIdsMatch(payload, binding.sessionId, turn, turn) ||
          !sameTurnSettings(rootEdge.context, payload)) {
        return empty('native-input-current-turn-conflict');
      }
    } else if (ordinaryRoot && extension.multipleRoots && event === 'thread_settings_applied' &&
        (!rootEdge.settings || !nativeExecutionRecord(line, binding, turn, turn, model) ||
          !consistentComposerEffort(payload.thread_settings) ||
          canonical(composerSettingsIdentity(payload.thread_settings)) !== canonical(composerSettingsIdentity(rootEdge.settings)))) {
      return empty('native-input-current-turn-conflict');
    }
    if ((verifyRestartPermissions || restarted || checkedGrowth || rootEdge?.direct || rootEdge?.catalogOrdinal != null || extension?.multipleRoots) && permissionsChanged) return empty('native-input-current-turn-conflict');
    const afterCompletion = composerBoundary && !composerBoundary.turnId && !composerBoundary.settings &&
      (event === 'task_started' && trigger === null || checkHookEdges && event === 'item_completed');
    if (composerBoundary?.usageHash) {
      const context = rebuild?.step === 2;
      rebuild = nextCheckpointRebuild(rebuild, line, binding, composerBoundary, permissionsHash, previousContext);
      if (rebuild === false) return empty('native-input-control-unrecognized');
      if (context) authorizedNewTurn = composerBoundary.turnId;
      if (!rebuild) composerBoundary = null;
    } else if (ancestor && checkUnsealed && !sealed && composerBoundary?.turnId && composerBoundary.settings &&
        composerBoundary.candidateModel !== model && composerBoundary.instructions === 0 && !composerBoundary.overloaded &&
        nativeRootUsage(line, binding, composerBoundary.turnId, composerBoundary.candidateModel)) {
      const prior = composerBoundary, at = rolloutUtcTime(line.timestamp);
      if (!at || at < prior.at || !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) ||
          line.ordinal !== prior.ordinal + 1 || hooks[inputIndex]?.turnId !== prior.turnId ||
          taskStart?.payload.turn_id !== prior.turnId || !checkpointPermissionsMatch(previousContext, prior.settings, 'settings')) {
        return empty('native-input-control-unrecognized');
      }
      composerBoundary = {...prior, at, ordinal: line.ordinal, multipleRoots: true,
        attribution: taskStart.payload.turn_attribution, usageHash: sha(payload)};
    } else if (composerBoundary?.overloaded && composerBoundary.turnId) {
      if (line.type === 'turn_context') {
        const retry = composerBoundary;
        if (!composerModelContext({...retry, changed: retry.candidateModel}, line, binding) ||
            !checkpointPermissionsMatch(previousContext, retry.settings, 'settings') ||
            !settingsInEffect(payload, {...retry, context: previousContext}) ||
            retry.candidateModel !== retry.fromModel && retry.changed !== retry.candidateModel) {
          return empty('native-input-control-unrecognized');
        }
        authorizedNewTurn = payload.turn_id;
        composerBoundary = null;
      } else {
        composerBoundary = composerModelBoundary(composerBoundary, line, event, binding, turn, model, turnMode);
        if (!composerBoundary) return empty('native-input-control-unrecognized');
      }
    } else if (composerBoundary?.changed) {
      const matches = composerBoundary.updated ? checkpointRootContext(composerBoundary, line, binding, previousContext) :
        composerModelContext(composerBoundary, line, binding);
      if (!matches) return empty('native-input-control-unrecognized');
      authorizedNewTurn = payload.turn_id;
      composerBoundary = null;
    } else if (composerBoundary?.updated) {
      composerBoundary = composerModelBoundary(composerBoundary, line, event, binding, turn, model, turnMode);
      if (!composerBoundary) return empty('native-input-control-unrecognized');
    } else if (checkUnsealed && !sealed && trigger === 'queue' && composerBoundary?.closedTurn === turn &&
        !composerBoundary.turnId && !composerBoundary.settings) {
      const prior = composerBoundary, at = rolloutUtcTime(line.timestamp);
      if (!at || at < prior.at || !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) ||
          line.ordinal !== prior.ordinal + 1 || hooks[inputIndex]?.turnId !== payload.turn_id ||
          seenTurnContexts.has(payload.turn_id) || !ordinaryRootStart(payload, binding, prior, trigger)) {
        return empty('native-input-control-unrecognized');
      }
      composerBoundary = {...prior, at, ordinal: line.ordinal, turnId: payload.turn_id,
        direct: true, queued: true, multipleRoots: true, candidateModel: model};
    } else if (!freshRoot && composerBoundary && (afterCompletion || composerBoundary.candidateModel === model &&
        (event !== 'task_complete' || pendingRootNotice(composerBoundary)) &&
        (composerBoundary.turnId || event === 'task_started' && !CAPACITY_RETRY_TRIGGERS.has(trigger)))) {
      // Retained roots also need to reproduce their original date and directory signals.
      const prior = composerBoundary;
      if (snapshotAt) {
        composerBoundary = {...prior, ordinal: line.ordinal, at: snapshotAt};
      } else {
        composerBoundary = nextCheckpointRoot(prior, line, event, binding, turn, model, turnMode, prior.closedTurn,
          {turnId: hooks[inputIndex]?.turnId}, true, lastComposerClosure, seenTurnContexts, previousContext, true, expectedStartedAt());
        if (!composerBoundary && (pendingRootNotice(prior) || prior.currentDate || checkUnsealed && !sealed && (prior.turnId || event === 'task_started'))) {
          return empty('native-input-control-unrecognized');
        }
        if (prior.turnId && line.type === 'turn_context' && prior.settings &&
            !checkpointPermissionsMatch(payload, prior.settings)) return empty('native-input-context-conflict');
        if (composerBoundary?.complete) { authorizedNewTurn = composerBoundary.turnId; composerBoundary = null; }
      }
    } else if (event === 'task_complete' && payload.turn_id === turn) {
      composerBoundary = lastComposerClosure === turn ? null :
        composerModelBoundary(null, line, event, binding, turn, model, turnMode);
      if (scan.renewOrigin) closedForRenewal = composerBoundary ? turn : null;
      if (scan.adoptedReceipts) {
        if (!sealed) {
          if (lastComposerClosure === turn) return empty('native-input-control-needs-reconciliation');
          const term = parseAdoptedTermination(line, binding, turn, expectedStartedAt());
          if (!term || term.type !== 'task_complete' || activeContextAt !== null && term.at < activeContextAt ||
              adoptedAmbiguousCalls || !previousContext || !turnMode || !boundedText(model, 200)) {
            return empty('native-input-control-needs-reconciliation');
          }
          if (payload.error != null || adoptedUnanswered.size || scan.adoptedResumeStarts?.has(turn)) {
            recordAdoptedTermination(term, line, row, null);
          } else {
            composerBoundary ??= {ordinal: line.ordinal, at: term.at, closedTurn: turn, fromModel: model, mode: turnMode};
            adoptedBoundary = {...composerBoundary, context: previousContext, permissionsHash};
          }
        } else {
          adoptedBoundary = composerBoundary && {...composerBoundary, context: previousContext, permissionsHash};
        }
      }
      lastComposerClosure = turn;
    } else if (event === 'task_complete' && scan.adoptedReceipts && !sealed) {
      return empty('native-input-control-needs-reconciliation');
    } else if (event === 'task_started' && seenTurnContexts.has(payload.turn_id)) {
      composerBoundary = null;
    } else {
      const prevBoundary = composerBoundary;
      composerBoundary = composerModelBoundary(composerBoundary, line, event, binding, turn, model, turnMode);
      if (!composerBoundary && checkUnsealed && !sealed && prevBoundary &&
          (event === 'task_started' || event === 'thread_settings_applied' && prevBoundary.settings ||
            line.type === 'turn_context' || prevBoundary.turnId)) {
        return empty('native-input-control-unrecognized');
      }
    }
    // The prior context cannot own a new start's controls, even if its closing record is missing.
    const betweenTurns = turn && (lastComposerClosure === turn || taskStart && taskStart.payload.turn_id !== turn);
    // A sealed restart replays updateFrame without a fresh root. Use its checked
    // owner for both the notices and the directory, just as on the first read.
    const opening = verifyingUpdate ? update : freshRoot ? rootEdge : composerBoundary;
    const declared = attrs?.content_item_kinds;
    // Standalone tool items have no turn_id. Only the verified opening can own them.
    if (betweenTurns && line.type === 'response_item' && payload?.type === 'additional_tools' &&
        !adoptedHostFrameTurn && (!opening?.turnId || opening.ordinal !== line.ordinal ||
          !toolDirectoryFrame(line, opening.turnId))) return empty('native-input-control-unrecognized');
    if (betweenTurns && line.type === 'response_item' && payload?.role === 'developer' && payload.content?.length) {
      // Invalid opening parts cannot erase a pending notice. An empty message
      // or an untyped ordinary message by itself does not claim a directory.
      if (invalidDirectoryParts(payload, attrs)) return empty('native-input-control-unrecognized');
    }
    if (line.type === 'response_item' && Array.isArray(declared)) {
      if (declared.includes('persistent_mode.turn_budget') && opening?.budget !== line ||
          betweenTurns && declared.some(k => k === 'host_skills.instructions' || TOOL_DIRECTORY_KINDS.has(k)) &&
          !adoptedHostFrameTurn && (!opening?.turnId || opening.ordinal !== line.ordinal ||
            attrs.turn_id !== opening.turnId)) return empty('native-input-control-unrecognized');
    }
    // A previously verified same-root date message must reproduce its signal
    // on the next read, before the new context becomes the active turn.
    const sealedDate = sealed && user && activeContextAt === null && taskStart?.ordinal + 1 === line.ordinal &&
      taskStart.payload.turn_attribution?.turn_trigger === 'composer' &&
      composerEnvironmentDate(line, taskStart.payload.turn_id);
    if (sealedDate || composerBoundary?.dateOrdinal === line.ordinal && composerBoundary?.currentDate ||
        rootEdge?.dateOrdinal === line.ordinal && rootEdge?.currentDate) {
      signals.push([row.offset, digest]);
      continue;
    }
    const expectedSource = supplement || scan.restartObservation && !update && !restarted ? binding : suffix;
    const expectedRoot = supplement ? sealedPreviousTurn : freshRoot ? rootEdge?.turnId : expectedSource.turnId;
    const expectedModel = freshRoot ? rootEdge?.candidateModel : expectedSource.model;
    if (sameTurnFrom !== null && row.offset >= sameTurnFrom &&
        (line.type === 'turn_context' && (payload?.turn_id !== expectedRoot || payload?.model !== expectedModel) ||
         event === 'model_rerouted' || event === 'task_started' && payload.turn_id !== expectedRoot ||
         extension && (!freshRoot || rootEdge?.complete) && (event === 'task_started' || event === 'task_complete'))) {
      return empty('native-input-current-turn-conflict');
    }
    if (pendingResume && line.type !== 'turn_context' &&
        !(line.type === 'event_msg' && payload?.type === 'task_started')) {
      return empty('native-input-control-needs-reconciliation');
    }
    if (controlAt !== null && (line.type === 'turn_context' || event === 'task_started' || event === 'task_complete')) {
      const at = rolloutUtcTime(line.timestamp);
      if (at === null || at < controlAt) return empty('native-input-control-unrecognized');
    }
    if (line.type === 'turn_context') {
      if (!text(payload?.turn_id) || !text(payload.model) || !text(payload.cwd) ||
          !samePath(payload.cwd, binding.cwd) || index === start && binding.model && payload.model !== binding.model) {
        return empty('native-input-context-conflict');
      }
      // A child can retain its parent's root. Omitting it on a repeat cannot
      // reset the owner. Pending inputs stay visible for reconciliation.
      if (checkHookEdges && !freshRoot) {
        const repeated = previousContext && payload.turn_id === turn;
        if (!repeated) {
          const opening = taskStart?.payload;
          hookRoot = (index === start ? hookRoot : null) ??
            (opening?.turn_id === payload.turn_id ? opening.root_turn_id : null) ??
            payload.root_turn_id ?? payload.turn_id;
        }
        const at = repeated && rolloutUtcTime(line.timestamp);
        // A later copy cannot overrule either the owner or a prior conflict.
        const conflict = !boundedText(hookRoot, 200) || !executionIdsMatch(payload, binding.sessionId, payload.turn_id, hookRoot) ||
          repeated && (!sameTurnSettings(previousContext, payload) ||
            activeContextAt && (!at || at < activeContextAt) || hookAt && (!at || at < hookAt) ||
            contextIndex + 1 === index && gap && (precedingStamp || line.ordinal !== undefined));
        const restored = rebuildingContext || restoredAt?.turn === turn && index === restoredAt.index + 1 &&
          line.ordinal === undefined && at && at >= restoredAt.at ||
          compactedAt?.legacy && compactedAt.turn === turn &&
          index === compactedAt.index + 1 && line.ordinal === undefined;
        matchedConflict ||= matchedTurns.has(payload.turn_id) && (!repeated || conflict ||
          index !== contextIndex + 1 && !restored);
        hookConflict ||= conflict || matchedConflict;
      }
      if (pendingResume) {
        const expected = resumes[resumeIndex];
        if (!pendingResume.started || payload.turn_id !== expected.turnId || payload.model !== expected.model ||
            !integer(Date.parse(line.timestamp)) || Date.parse(line.timestamp) < pendingResume.at) {
          return empty('native-input-control-needs-reconciliation');
        }
        // The interrupt, resume receipt, start and matching context already
        // establish this transition. A later reply needs no capacity failure.
        if (checkHookEdges) authorizedNewTurn = expected.turnId;
        resumeIndex++; pendingResume = null;
      }
      if (!ancestor && scan.adoptedReceipts && !sealed && previousContext &&
          !checkpointPermissionsMatch(previousContext, payload, 'context')) {
        return empty('native-input-context-conflict');
      }
      if (ancestor && scan.adoptedReceipts && !sealed && previousContext &&
          !checkpointPermissionsMatch(previousContext, payload, 'context')) {
        permissionsChanged = true;
      }
      if (scan.adoptedReceipts && (index === start || !sealed && adoptedTurnStartOffset === null)) {
        adoptedTurnStartOffset = taskStart?.payload?.turn_id === payload.turn_id ? startOffset : row.offset;
      }
      if (payload.turn_id !== turn) {
        // Pending inputs still go through their own reconciliation. Apply this
        // decision only to the turn of an actual Hook match below.
        // Another context alone cannot discharge a conflicting opening.
        hookConflict ||= checkHookEdges && !freshRoot && previousContext && update?.turnId !== payload.turn_id &&
          chain?.turnId !== payload.turn_id && restarted !== payload.turn_id &&
          authorizedNewTurn !== payload.turn_id &&
          !hookOpeningMatches(hookEdge, payload, binding, previousContext);
        hookEdge = {};
        if (checkUnsealed && !sealed && !pendingResume && update?.turnId !== payload.turn_id &&
            chain?.turnId !== payload.turn_id && authorizedNewTurn !== payload.turn_id) {
          return empty('native-input-control-unrecognized');
        }
        authorizedNewTurn = null;
        if (scan.adoptedReceipts && !sealed) {
          resetAdoptedTurnTracking(taskStart?.payload?.turn_id === payload.turn_id ? startOffset : row.offset);
        }
        const nextHook = hooks[inputIndex];
        // Both readers drop the first partial line of a bounded lookbehind.
        // Keep the earlier origin if a later scan could lose this opening.
        canReopen = !openingStart || taskStart?.payload.turn_id !== payload.turn_id ||
          index - openingStart.index <= MAX_OPENING_ROWS && row.offset - openingStart.offset < HEAD_BYTES;
        const adjacent = stream?.startRoot && ordinaryRoot && rootEdge?.complete && rootEdge.turnId === payload.turn_id;
        if ((scan.renewOrigin || adjacent) && (unanswered.size || ambiguousCalls)) unresolvedBoundary = true;
        if (canReopen && (scan.renewOrigin && closedForRenewal === turn || adjacent) && !unresolvedBoundary &&
            !pendingResume && !update && !rebuild && !guidance && !seenTurnContexts.has(payload.turn_id) &&
            taskStart?.payload.turn_id === payload.turn_id && nextHook?.turnId === payload.turn_id &&
            [null, 'composer'].some(trigger => ordinaryRootStart(taskStart.payload, binding, {mode: turnMode}, trigger)) &&
            boundedText(payload.model, 200)) {
          const next = {...binding, turnId: payload.turn_id, model: payload.model};
          // Prove the input at the context and preserve any split mode separately.
          if (adjacent) stream.startRoot();
          renewalCandidate = {origin: {source: next, promptSha256: nextHook.promptSha256, offset: row.offset,
              ...(splitModeContext(line) ? {openingContext: line} : {})},
            match: originMatcher(line, null, next, nextHook.promptSha256, scan.retainedCursor.endOffset)};
        }
        turn = payload.turn_id;
        refreshed = false;
        openingWitness = null;
        turnOrdinal = integer(line.ordinal) ? line.ordinal : -1;
        activeRootOffset = taskStart?.payload.turn_id === turn ? startOffset : null;
        lastCall = null; unanswered.clear(); ambiguousCalls = false;
        seenTurnContexts.add(turn);
        hookAt = null;
        const hook = hooks[inputIndex];
        if (!verifyingUpdate && hook && (!hook.turnId || hook.turnId === turn)) {
          const prior = taskStart?.payload.turn_id === turn ? taskStart : null;
          matchOrigin = originMatcher(line, prior, {...binding, turnId: turn}, hook.promptSha256);
        }
      }
      previousContext = payload;
      contextIndex = index;
      model = payload.model; contextAt = Date.parse(line.timestamp);
      const root = taskStart?.payload;
      const pairedTrigger = (update?.receiptedUpdate && update.turnId === turn || restarted === turn) &&
        [RESUME_TRIGGER, UPDATE_TRIGGER].includes(root?.turn_attribution?.turn_trigger)
        ? root.turn_attribution.turn_trigger : 'composer';
      pairedView = (stream?.openingRows || header?.length) && root?.turn_id === turn &&
        ordinaryRootStart(root, binding, {mode: latestSettings?.collaboration_mode?.mode}, pairedTrigger)
        ? pairedContext(payload, latestSettings, root.collaboration_mode_kind) : null;
      turnMode = executionIdsMatch(payload, binding.sessionId, turn, turn) ? (pairedView ?? payload).collaboration_mode?.mode : null;
      activeContextAt = rolloutUtcTime(line.timestamp);
      if (index === start) originModel = model;
      signals.push([row.offset, digest]);
    }
    if (line.type === 'response_item' && payload?.type === 'configuration_update') {
      if (!configurationUpdate(line) || !integer(contextAt) || !integer(Date.parse(line.timestamp)) ||
          Date.parse(line.timestamp) < contextAt) return empty('native-input-control-unrecognized');
      signals.push([row.offset, digest]);
      controls.push({turnId: turn, sourceRef: location, recordOffset: row.offset,
        recordSha256: digest, type: 'configuration_update', reasoningEffort: payload.reasoning.effort,
        controlDisposition: 'host-control-not-human-or-permission'});
    }
    if (line.type === 'world_state') {
      // Full snapshots change the reviewed bytes without proving permission.
      if (payload?.full === true) {
        signals.push([row.offset, digest]); fullOffsets.add(row.offset);
        continue;
      }
      if (composerBoundary?.changed && (!composerBoundary.overloaded || composerBoundary.changedOrdinal === line.ordinal)) {
        signals.push([row.offset, digest]);
        controls.push({turnId: composerBoundary.turnId, sourceRef: location,
          recordOffset: row.offset, recordSha256: digest, type: 'world_state', section: 'composer-model-transition',
          fromModel: composerBoundary.fromModel, toModel: composerBoundary.changed,
          ...(composerBoundary.includesPermissionDirectory ? {permissionDirectoryDisposition: APPROVED_PREFIX_REVIEW} : {}),
          controlDisposition: 'host-control-not-human-or-permission'});
        continue;
      }
      const approvedPrefixes = approvedPrefixDirectoryDelta(line);
      const edge = opening;
      const refresh = edge?.refresh && edge.directory && !edge.complete;
      const paired = edge?.directory && !edge.complete && edge.ordinal === line.ordinal;
      const prefixUpdate = paired && edge.prefixNotice;
      const modelCatalog = index > 0 && !noActiveTurn && lastComposerClosure !== turn && hookAt !== null &&
        producerKeys(line, ['timestamp','ordinal','type','payload']) && producerKeys(payload, ['full','state']) &&
        payload.full === false && producerKeys(payload.state, ['model_catalog_change']) &&
        instructionDigest(payload.state.model_catalog_change) &&
        precedingDeveloper && hostInstructionMessage(precedingDeveloper, turn, ['multi_agent.model_catalog_change'], true);
      const toolRefresh = restartControls && !gap && producerKeys(payload?.state, ['tools','top_level_tools']) &&
        producerKeys(line, ['timestamp','ordinal','type','payload']) && precedingDeveloper &&
        hostInstructionMessage(precedingDeveloper, turn, ['tools.deferred_namespaces'], true) &&
        rolloutUtcTime(precedingDeveloper.timestamp) >= activeContextAt &&
        rolloutUtcTime(line.timestamp) >= rolloutUtcTime(precedingDeveloper.timestamp);
      if (!approvedPrefixes && !adoptedHostFrameTurn && !refresh && !prefixUpdate && !(paired && edge.budget) && !modelCatalog && !directoryDelta(line, composerBoundary?.overloaded === true, toolRefresh)) {
        const localCwd = payload?.state?.environments?.environments?.local?.cwd;
        if (!environmentDelta(line) || checkUnsealed && !sealed && localCwd !== undefined &&
            (!text(localCwd) || !path.isAbsolute(localCwd) || !samePath(localCwd, binding.cwd))) {
          const reason = ancestor && scan.adoptedReceipts && mixedPermissionReason(payload);
          return empty(reason || 'native-input-control-unrecognized');
        }
        continue;
      }
      if (approvedPrefixes) {
        // A prefix directory cannot locate the origin or cross a turn boundary.
        const prefixAt = rolloutUtcTime(line.timestamp);
        if (activeContextAt === null || hookAt === null || prefixAt === null ||
            prefixAt < activeContextAt || prefixAt < hookAt ||
            controlAt !== null && prefixAt < controlAt) return empty('native-input-control-unrecognized');
        controlAt = prefixAt;
      } else if (!adoptedHostFrameTurn) {
        const at = Date.parse(line.timestamp);
        if (!integer(contextAt) || !integer(at) || at < contextAt) return empty('native-input-control-unrecognized');
      }
      signals.push([row.offset, digest]);
      const sections = Object.keys(payload.state);
      const section = sections.length === 1 ? sections[0] : 'directories';
      // A proved capacity retry consumes its own pre-context directory.
      const retryTurn = edge?.overloaded && edge.ordinal === line.ordinal && edge.turnId;
      const owner = adoptedHostFrameTurn || (paired && edge.turnId) || retryTurn;
      if (!owner && betweenTurns) return empty('native-input-control-unrecognized');
      controls.push({turnId: owner || turn,
        ...(prefixUpdate ? {permissionDirectoryDisposition: APPROVED_PREFIX_REVIEW} : {}),
        sourceRef: location, recordOffset: row.offset, recordSha256: digest, type: 'world_state', section, controlDisposition: {
          permissions: APPROVED_PREFIX_REVIEW,
          tools: 'host-tool-directory-not-permission-or-invocation',
        }[section] ?? 'host-directory-not-permission-or-invocation'});
      continue;
    }
    if (line.type === 'response_item' && nativeTaskOutput(payload)) {
      signals.push([row.offset, digest]);
      const message = !betweenTurns && !noActiveTurn && inboundTaskData(line, binding.sessionId, turn,
        previousContext, taskStart?.payload, !inputIndex && turn === binding.turnId);
      if (message) {
        const {declaredSourceThreadId, text} = message;
        const part = textDescriptor(text, 0);
        const record = {type: 'app-delegation', controlDisposition: 'task-data-not-user-input-or-permission',
          turnId: turn, declaredSourceThreadId, itemId: payload.id, sourceRef: location,
          recordOffset: row.offset, recordSha256: digest, parts: [part]};
        controls.push(record);
        if (scan.readPart?.recordOffset === row.offset && scan.readPart.recordSha256 === digest) {
          if (scan.readPart.partIndex !== 0) return empty('native-source-part-unsupported');
          selectedPart = sourcePart(payload, record, part, text);
        }
      }
    }
    if (adoptedHostFrameTurn && user) {
      signals.push([row.offset, digest]);
      continue;
    }
    const claimedSelection = line.type === 'response_item' && claimedPageSelection(payload);
    const ambient = user && typedAmbient(line, turn, activeContextAt);
    if (claimedSelection && !ambient) return empty('native-input-control-unrecognized');
    if (scan.adoptedReceipts && ambient && hostInstructionMessage(line, turn, ['environments.environment_context'], true)) {
      signals.push([row.offset, digest]);
      continue;
    }
    const stateGoal = event === 'thread_goal_updated' ? goalStateObservation(line, binding, turn, contextAt) : null;
    if (event?.startsWith('thread_goal_') && !stateGoal) return empty('native-input-control-unrecognized');
    if (user || stateGoal) {
      signals.push([row.offset, digest]);
      const sourceIndex = sourced.findIndex(item => item.recordSha256 === digest && item.sourceRef === location &&
        (!item.turnId || item.turnId === turn));
      if (sourceIndex >= 0 && matchedSources.has(sourceIndex)) return empty('native-captured-input-prefix-mismatch');
      const sourceMatch = sourceIndex >= 0;
      if (origin === false && !sourceMatch) return empty('native-input-origin-unavailable');
      const goal = goalRuntimeContext(payload, turn);
      const userGoal = userGoalControl(line, binding, turn, contextAt);
      const hostContext = ambient || goal || userGoal || stateGoal;
      if (noActiveTurn && !hostContext) return empty('native-input-control-needs-reconciliation');
      if (!hostContext && controlAt !== null) {
        const at = rolloutUtcTime(line.timestamp);
        if (at === null || at < controlAt) return empty('native-input-control-unrecognized');
        if (refreshed) {
          if (!activeContextAt || at < activeContextAt || lastComposerClosure === turn ||
              taskStart && taskStart.payload.turn_id !== turn) {
            return empty('native-input-control-unrecognized');
          }
          controlAt = at;
        }
      }
      const sourceCategory = userGoal ? 'user-goal-control' : stateGoal ? 'goal-state-observation' : goal ? 'goal-runtime-context' : null;
      const kinds = payload?.internal_chat_message_metadata_passthrough?.content_item_kinds;
      const claimedGoal = Array.isArray(kinds) && kinds.includes('goal.internal_context');
      const claimedUserGoal = Array.isArray(kinds) && kinds.some(kind => /^user\.goal(?:\.|$)/u.test(kind));
      if (claimedUserGoal && !userGoal) return empty('native-input-control-unrecognized');
      if (sourceMatch && sourced[sourceIndex].sourceCategory &&
          sourced[sourceIndex].sourceCategory !== sourceCategory) {
        return empty('native-captured-input-prefix-mismatch');
      }
      const expected = hooks[inputIndex];
      const capturedHash = sourceMatch ? sourced[sourceIndex].promptSha256 : expected?.promptSha256;
      const promptHash = stateGoal ? digest : inputHash(line, {...binding, turnId: turn}, capturedHash);
      const metadata = payload?.internal_chat_message_metadata_passthrough;
      const hookTurnMatches = metadata == null || metadata.turn_id === turn;
      const hookMatch = !sourceMatch && !hostContext && expected && expected.promptSha256 === promptHash &&
        (!expected.turnId || expected.turnId === turn);
      // Identical text in a younger context must not substitute for a
      // different receipt, even when it is visible in the first small read.
      if (scan.firstReceipt && hookMatch && (scan.requireReceiptPairs ||
          tailOffset && (typedHumanInput(payload, turn) || capturedMediaInput(payload, turn)) ||
          rows[index + 2] && isSessionInputHook(parseRow(rows[index + 2]), binding.sessionId))) {
        const root = hookRoot ?? previousContext?.root_turn_id ?? taskStart?.payload.root_turn_id ?? turn;
        if (!recentCapturedInput(firstRead ? firstRead.triplet : rows.slice(index, index + 3), binding,
            {recentReceipt: expected, media: true}, recentReceiptMarker(binding, expected), sourceRef, root)) {
          return empty('native-captured-input-prefix-mismatch');
        }
        receiptThrough = index + 2;
        pairedReceipts++;
      }
      if ((checkRestart || update?.receiptedUpdate) && !hostContext) {
        if (update?.receiptedUpdate && !update.rebuilt) return empty('native-input-update-unproven');
        if (!hookMatch || !boundedText(expected.epoch, 200) || restartPrefixes && !restartPrefixes.abrupt || rebuild || gap ||
            rolloutUtcTime(line.timestamp) < activeContextAt) return empty('native-input-update-unproven');
        unsealedTriplet = {rows: [row], receipt: expected, binding: {...binding, turnId: turn, model}, restart: true};
      }
      if (supplement && hookMatch) {
        const at = rolloutUtcTime(line.timestamp), preceding = rolloutUtcTime(precedingStamp);
        if (!at || !preceding || at < preceding || supplementAt && at < supplementAt || gap || lastComposerClosure === turn ||
            turn !== sealedPreviousTurn || metadata?.turn_id !== turn ||
            !metadata.content_item_kinds || !metadata.content_item_metadata ||
            !inputOwnerMatches(line, binding.sessionId, turn)) return empty('native-input-current-turn-conflict');
        supplementAt = at;
        supplements.add(row.offset);
      }
      // The same text can recur in adjacent turns, including an ordinary short scan.
      if (hookMatch || sourceMatch && sourced[sourceIndex].hookMatched) {
        if (hookConflict) return empty('native-input-control-unrecognized');
        const root = freshRoot ? turn : hookRoot ?? previousContext?.root_turn_id ?? taskStart?.payload.root_turn_id ?? turn;
        if (!hookTurnMatches || !inputOwnerMatches(line, binding.sessionId, turn, root)) {
          return empty(scan.adoptedReceipts && !ancestor ?
            'native-adopted-successor-inputs-incomplete' : 'native-captured-input-prefix-mismatch');
        }
      }
      if (hookMatch && seal && (inputIndex <= sealedThrough) !== (row.offset < seal.cursor.endOffset)) {
        return empty('native-captured-input-prefix-mismatch');
      }
      if (extension && (hookMatch || extension.reviewedPrefixBoundary && sourceMatch)) {
        const inPrefix = row.offset < extension.cursor.endOffset;
        const current = turn === expectedRoot && model === expectedModel;
        if (inPrefix) {
          if (extension.reviewedPrefixBoundary) {
            sealedPreviousTurn = turn !== suffix.turnId ? turn : null;
            prefixTurnMatched = Boolean(sealedPreviousTurn);
          } else {
            prefixTurnMatched = extension.previousTurn ? turn === extension.previousTurn &&
              (extension.multipleRoots || model === suffix.model) : current;
          }
        }
        if (!inPrefix && (!prefixTurnMatched || extension.reviewedPrefixBoundary && sourceMatch ||
            !current || (freshRoot && !rootEdge?.complete)) ||
            extension.prefixInputs !== null && (inputIndex < extension.prefixInputs) !== inPrefix) {
          return empty('native-captured-input-prefix-mismatch');
        }
      }
      if (sourceMatch) matchedSources.add(sourceIndex);
      else if (hookMatch) {
        inputIndex++;
        matchOrigin = null;
      } else if (expected && !hostContext && (!expected.turnId || expected.turnId === turn)) {
        return empty('native-captured-input-prefix-mismatch');
      }
      if (checkUnsealed && !sealed && !hostContext) {
        if (unsealedTriplet) unsealedUnpaired = true;
        if (hookMatch) {
          if (!boundedText(expected.epoch, 200)) unsealedUnpaired = true;
          else unsealedTriplet = {rows: [row], receipt: expected, binding: {...binding, turnId: turn, model}};
          optionalTriplet = null;
        } else if (sourceMatch && boundedText(sourced[sourceIndex]?.epoch, 200)) {
          optionalTriplet = {rows: [row], receipt: sourced[sourceIndex], binding: {...binding, turnId: turn, model}};
        }
      }
      const rawJson = stateGoal ? row.bytes.toString('utf8') : null;
      const content = stateGoal ? {supported: true, prompt: rawJson, parts: [{partIndex: 0, type: 'text',
        format: 'control-json', textChars: [...rawJson].length, sha256: digest}]} :
        contentEvidence(payload, {...binding, turnId: turn}, capturedHash);
      // Only the association re-scan can carry forward a verified Hook match,
      // using the same record bytes, source, turn and prompt hash.
      const hook = hookMatch ? expected : sourced[sourceIndex]?.hookMatched === true ? sourced[sourceIndex] : null;
      const hookMatched = !hostContext && hook?.turnId === turn && hook.promptSha256 === promptHash && hookTurnMatches;
      if (update && !stateGoal) {
        if (!update.notice || !hookMatched || turn !== update.turnId ||
            canonical(metadata?.content_item_kinds) !== canonical(['user.text']) ||
            canonical(metadata?.content_item_metadata) !== canonical([{provenance: {type: 'user'}}])) return empty('native-input-update-unproven');
        controls.push(interruptionRecord(update, location, row.offset, digest));
        if (scan.adoptedReceipts && update.adoptedUnsealed) {
          if (update.adoptedAmbiguous) return empty('native-input-update-unproven');
          pushAdoptedInterruption({
            turnId: update.previousTurn, startOffset: update.adoptedStartOffset, endOffset: update.adoptedEndOffset,
            endRef: update.noticeRef, endSha256: update.noticeHash,
            endReason: update.adoptedTermination ? terminationEndReason(update.adoptedTermination, false) :
              (update.trigger === UPDATE_TRIGGER ? 'app-update-interrupted' : 'interrupted'),
            terminalError: update.adoptedTermination?.terminalError ?? null,
            reason: update.adoptedTermination?.reason ?? 'interrupted',
            calls: update.adoptedCallsSnapshot, unansweredCalls: update.adoptedUnansweredSnapshot,
            hadWork: update.adoptedHadWork,
          });
        }
        // Keep validating this root after its first input, including reads
        // past the new seal. The completion and Hook still have to match.
        if (update.receiptedUpdate) restarted = turn;
        update = null;
      }
      if (hookMatched) {
        if (checkHookEdges && !matchedTurns.has(turn)) {
          const settings = latestSettings ?? openingWitness?.settings;
          hookSettings = settings ? sha(composerSettingsIdentity(settings)) : undefined;
        }
        matchedTurns.add(turn);
        const at = rolloutUtcTime(line.timestamp);
        hookAt = activeContextAt !== null && at !== null && at >= activeContextAt ? at : null;
      }
      const record = {turnId: turn, sourceRef: location, recordOffset: row.offset,
        recordSha256: digest, promptSha256: promptHash, itemId: payload.id ?? null, captured: Boolean(sourceMatch || hookMatch),
        supported: content.supported && (!claimedGoal || goal), parts: content.parts,
        timestamp: line.timestamp, physicalOrderWithinAnchor: index - start,
        ...(hookMatched ? {hookMatched: true} : {}),
        ...(integer(line.ordinal) ? {sourceOrdinal: line.ordinal} : {}),
        ...(boundedText(metadata?.turn_id, 200) ? {sourceContextId: metadata.turn_id} : {}),
        ...(integer(line.metadata?.user_input_order) ? {userInputOrder: line.metadata.user_input_order} : {}),
        ...(sourceCategory ? {sourceCategory, controlDisposition: 'requires-review'} : {}),
        ...(userGoal ? {goalControl: userGoal,
          sourceMetadata: {record: line.metadata, passthrough: metadata}} : stateGoal ? {goalState: stateGoal} : {})};
      records.push(record);
      if (userGoal || stateGoal) controls.push({...record, type: stateGoal ? event : 'user_goal_update'});
      if (record.captured) {
        const prior = reviewed.get(row.offset);
        if (prior && (prior.recordSha256 !== digest || prior.sourceRef !== record.sourceRef ||
            canonical(prior.parts) !== canonical(content.parts))) return empty('native-input-evidence-changed');
        // The saved proof is checked again below before any adopted result is
        // returned. Covered prefix bytes therefore need no second media review.
        if (!record.supported || content.parts.length > 1 && !prior &&
            !(ancestor && row.offset < scan.retainedCursor.endOffset)) enrichments.push(record);
        reviewed.delete(row.offset);
      } else {
        pendingInputs.push({...record,
          ...(record.supported ? {prompt: content.prompt, promptSha256: promptHash} : {})});
      }
      // Long recovery can enrich already captured, supported media. Other gaps stay closed.
      if (stream && !ancestor && (pendingInputs.length || !record.supported ||
          enrichments.at(-1) === record && !record.parts.some(part => part.type === 'image'))) {
        return {state: 'observed', latestInputReconciled: !pendingInputs.length, latestNativeInputsComplete: false};
      }
      if (scan.readPart?.recordOffset === row.offset && scan.readPart.recordSha256 === digest) {
        const descriptor = content.parts.find(part => part.partIndex === scan.readPart.partIndex);
        if (!content.supported || !descriptor) return empty('native-source-part-unsupported');
        selectedPart = sourcePart(payload, record, descriptor, rawJson);
      }
    }
    if (line.type === 'compacted' || event === 'context_compacted' ||
        completedCompaction(line, binding.sessionId, turn)) signals.push([row.offset, digest]);
    if (event && /^(?:task_|turn_|thread_settings_|model_rerouted|interrupt|shutdown|user_message)/u.test(event)) {
      if (!NATIVE_INTERRUPTION_EVENTS.has(event) &&
          !['task_started', 'task_complete', 'thread_settings_applied', 'model_rerouted', 'user_message'].includes(event)) {
        return empty('native-input-control-unrecognized');
      }
      signals.push([row.offset, digest]);
      if (event === 'model_rerouted' && text(payload.to_model)) model = payload.to_model;
      if (event === 'task_started' || event === 'task_complete') {
        activeContextAt = null; hookAt = null;
      }
      if (event === 'turn_aborted' && resumes[resumeIndex] && payload.reason === 'interrupted' &&
          payload.turn_id === turn && turn !== resumes[resumeIndex].turnId && integer(Date.parse(line.timestamp))) {
        if (resumeIndex < (recovered?.resumes.length || 0) && row.offset >= recovered.cursor.endOffset) {
          return empty('native-input-evidence-changed');
        }
        pendingResume = {at: Date.parse(line.timestamp), started: false};
        recoveredInterruptOffsets.push(row.offset);
        continue;
      }
      if (event === 'turn_aborted' && interrupted?.phase === 'abort') {
        const adoptedTerm = scan.adoptedReceipts && !sealed ? parseAdoptedTermination(line, binding, turn, taskStart.payload.started_at) : null;
        if (!adoptedTerm && (payload.reason !== 'interrupted' || payload.turn_id !== turn || payload.root_turn_id !== turn ||
            !producerKeys(line, ['timestamp','ordinal','type','payload']) ||
            !producerKeys(payload, ['type','turn_id','root_turn_id','reason','started_at','completed_at','duration_ms']) ||
            payload.started_at !== taskStart.payload.started_at || !integer(payload.completed_at) ||
            payload.completed_at < payload.started_at || !integer(payload.duration_ms) || payload.duration_ms < 0)) {
          return empty('native-input-control-needs-reconciliation');
        }
        if (scan.adoptedReceipts && !sealed && adoptedAmbiguousCalls) {
          return empty('native-input-control-needs-reconciliation');
        }
        if (!activity?.epoch || activity.triplet || activity.epoch !== hooks[inputIndex - 1]?.epoch ||
            (!activity.work && (lastCall || ambiguousCalls || unanswered.size))) return empty('native-input-update-unproven');
        Object.assign(interrupted, {phase: 'settings', unsealed: !sealed, abortRef: location, abortHash: digest,
          businessEffects: activity.work ? 'unverified' : 'no-tool-execution-observed',
          abortAt: adoptedTerm?.at ?? rolloutUtcTime(line.timestamp),
          abortEndOffset: row.offset + row.bytes.length + 1,
          termination: adoptedTerm,
          adoptedStartOffset: adoptedTurnStartOffset ?? activeRootOffset ?? row.offset,
          adoptedCallsSnapshot: [...adoptedCalls],
          adoptedUnansweredSnapshot: [...adoptedUnanswered.values()],
          adoptedHadWork: adoptedHadWork || adoptedCalls.length > 0 || Boolean(activity.work)});
        continue;
      }
      if (event === 'turn_aborted' && scan.adoptedReceipts && !sealed && !resumes[resumeIndex] && !interrupted &&
          payload?.turn_id === turn) {
        const term = parseAdoptedTermination(line, binding, turn, expectedStartedAt());
        if (!term || activeContextAt !== null && term.at < activeContextAt ||
            adoptedAmbiguousCalls || !previousContext || !turnMode ||
            !boundedText(model, 200) || lastComposerClosure === turn) {
          return empty('native-input-control-needs-reconciliation');
        }
        recordAdoptedTermination(term, line, row, null);
        activeContextAt = null; hookAt = null;
        continue;
      }
      if (event === 'task_started' && pendingResume) {
        const expected = resumes[resumeIndex], at = Date.parse(line.timestamp), attribution = payload.turn_attribution;
        if (pendingResume.started || payload.turn_id !== expected.turnId || payload.root_turn_id !== expected.turnId ||
            attribution?.turn_id !== expected.turnId || attribution.root_turn_id !== expected.turnId ||
            attribution.turn_trigger !== 'resume_interrupted_task' || attribution.parent_turn_id !== null ||
            attribution.initiating_agent_path !== null || !integer(at) || at < pendingResume.at) {
          return empty('native-input-control-needs-reconciliation');
        }
        pendingResume = {at, started: true};
      }
      if (event === 'user_message' || NATIVE_INTERRUPTION_EVENTS.has(event)) {
        return empty('native-input-control-needs-reconciliation');
      }
    }
  }
  if (interrupted?.phase === 'settings' && scan.adoptedReceipts && interrupted.unsealed) {
    flushInterruptedAdopted();
    if (ancestor?.partial) adoptedBoundary.afterAbort = true;
  }
  if (pendingBrowserContext) return empty('native-input-control-needs-reconciliation');
  if (pendingAdoptedAbortNotice) return empty('native-input-control-unrecognized');
  if (interrupted || update || chain || applied?.required || restartPrefixes || unsealedTriplet?.restart || scan.restartObservation && !restarted) {
    return empty('native-input-update-unproven');
  }
  if (guidance) return empty('native-input-control-unrecognized');
  if (rebuild || crossExtension && !rootEdge?.complete) return empty('native-input-current-turn-conflict');
  if (composerBoundary?.changed || composerBoundary?.currentDate || composerBoundary?.updated || pendingRootNotice(composerBoundary)) {
    return empty('native-input-control-unrecognized');
  }
  if (matchOrigin) return empty('native-input-origin-unavailable');
  if (pendingResume || resumeIndex !== resumes.length || scan.resumeControl &&
      (turn !== scan.resumeControl.turnId || model !== scan.resumeControl.model)) {
    return empty('native-input-control-needs-reconciliation');
  }
  if (ancestor && previousOrdinal !== ancestor.endOrdinalExclusive - 1) return empty('native-input-evidence-changed');
  // A genuine pending input still needs to be shown. It prevents saving and
  // its own reconciliation rechecks the conflicting edge before acceptance.
  if ((matchedConflict || hookRebuild?.edge.delegationRoot || hookRebuild?.edge.composerUsage ||
      hookRebuild?.prior.step >= 3) && !pendingInputs.length) {
    return empty('native-input-control-unrecognized');
  }
  if (extension && !prefixTurnMatched || !ancestor && ((scan.sealedByOffset ? !inputIndex || !seenTurnContexts.has(hooks[inputIndex - 1].turnId) ||
      seenTurnContexts.has(hooks[inputIndex]?.turnId) : inputIndex !== hooks.length) || matchedSources.size !== sourced.length)) {
    return empty('native-captured-input-prefix-incomplete');
  }
  if (scan.host && (scan.host.threadId !== binding.sessionId || scan.host.turnId !== turn || scan.host.model !== model)) {
    return empty('native-input-current-host-conflict');
  }
  if (scan.expectedTurnId && scan.expectedTurnId !== turn) return empty('native-input-current-turn-conflict');
  const endOffset = firstRead?.endOffset ?? (tailOffset + tail.length);
  const cursorAt = (offset, scoped) => ({sourceId: `${identity.dev}:${identity.ino}`, headSha256: headHash, anchorOffset: offset,
    endOffset,
    prefixSha256: reader ? reader.hashAt(endOffset) : sha256(tail.subarray(offset - tailOffset)),
    signalsSha256: sha(scoped)});
  // A segmented media locator commits to the original byte ranges, never
  // to a projected history. Media reads verify the actual record separately.
  const cursor = scan.closedParts ? {sourceId: `${identity.dev}:${identity.ino}`, headSha256: headHash,
    anchorOffset: scan.closedParts[0].offset, endOffset: scan.closedParts.at(-1).endOffset,
    prefixSha256: sha(scan.closedParts), signalsSha256: sha(signals)} : cursorAt(anchorOffset, signals);
  for (const expected of [prior ? null : scan.retainedCursor, seal?.cursor, scan.checkpointCursor, scan.expectedCursor, recovered?.cursor].filter(Boolean)) {
    const prefix = reader ? null : tail.subarray(anchorOffset - tailOffset, expected.endOffset - tailOffset);
    const retained = expected !== scan.expectedCursor;
    const scoped = retained ? signals.filter(([offset]) => offset < expected.endOffset) : signals;
    // Old retained receipts predate full-snapshot signals. Accept only the exact
    // old digest for the already byte-verified prefix, never for a caller cursor.
    const legacy = retained && scoped.some(([offset]) => fullOffsets.has(offset)) &&
      expected.signalsSha256 === sha(scoped.filter(([offset]) => !fullOffsets.has(offset)));
    if (expected.sourceId !== cursor.sourceId || expected.headSha256 !== cursor.headSha256 ||
        expected.anchorOffset !== anchorOffset || expected.endOffset > cursor.endOffset ||
        expected.endOffset < anchorOffset || expected.signalsSha256 !== sha(scoped) && !legacy ||
        expected.prefixSha256 !== (reader ? reader.hashAt(expected.endOffset) : sha256(prefix))) {
      return empty('native-input-evidence-changed');
    }
  }
  if (scan.readPart && !selectedPart) return empty('native-source-record-unavailable');
  if (reviewed.size) return empty('native-input-evidence-changed');
  const supported = records.every(record => record.supported);
  const complete = pendingInputs.length === 0 && enrichments.length === 0 && supported;
  const next = scan.nextBasis;
  // The open root can be interrupted after this seal. Keep its settings and
  // task_started in the next scan when the previous origin still fits.
  if (!next && independentOrigin?.source.turnId === turn && previousOrigin &&
      Number(identity.size) - previousOrigin.offset <= MAX_LONG_BYTES) independentOrigin = previousOrigin;
  // A verified adjacent root can restore ordinary reads before the long limit.
  const sourceKey = s => canonical(process.platform === 'win32'
    ? {...s, transcriptPath: path.toNamespacedPath(s.transcriptPath).toLowerCase()} : s);
  const aligned = stream?.startRoot && independentOrigin && independentOrigin.offset >= stream.rotationCursor.endOffset &&
    independentOrigin.promptSha256 === next.promptSha256 && sourceKey(independentOrigin.source) === sourceKey(next.source);
  const rotate = scan.renewOrigin || stream?.mustAdvance ||
    aligned && complete && !resumes.length && permissionsHash && !permissionsChanged;
  // The next root may begin with a captured image. Expose its original
  // parts for review. Only the post-reconciliation bind commits an origin.
  const reviewable = stream?.startRoot && !pendingInputs.length && supported && enrichments.length &&
    enrichments.every(record => record.captured && record.parts.some(part => part.type === 'image') &&
      (supplements.has(record.recordOffset) ||
        record.turnId === next.source.turnId && record.recordOffset >= independentOrigin?.offset));
  if (rotate && (!complete && !reviewable || resumes.length || !independentOrigin ||
      stream?.startRoot && !aligned)) return empty('native-input-origin-unavailable');
  const nextIndex = !stream && canReopen && complete && !resumes.length && next?.source.turnId === turn && next.source.model === model
    ? retryOrigin(rows, next.source, next.promptSha256) : -1;
  // The future reader starts at this context and cannot use older attribution.
  const nextOffset = nextIndex > start && retryOrigin(rows.slice(nextIndex), next.source, next.promptSha256) === 0
    ? rows[nextIndex].offset : null;
  // Promote an adjacent composer root only with its own checked opening.
  // A settings snapshot from the previous turn cannot stand in for it.
  const opening = nextOffset !== null && hookRoot === turn && !permissionsChanged &&
    hookPermissions && (permissionsHash === null || hookPermissions === permissionsHash) && hookSettings &&
    sealedRootStart(rows.slice(Math.max(start, nextIndex - MAX_OPENING_ROWS - 1), nextIndex),
      parseRow(rows[nextIndex]), next.source);
  const advancePermissions = opening?.settings && opening.start.payload.turn_attribution?.turn_trigger === 'composer' &&
    hookSettings === sha(composerSettingsIdentity(opening.settings));
  const pairAt = (i, source) => capturePairedOpening(
    rows.slice(Math.max(0, i - MAX_OPENING_ROWS - 1), i), parseRow(rows[i]), source,
    tail.subarray(0, rows[i].offset - tailOffset), rows[i].offset);
  const firstPair = !stream && !scan.retainedCursor && !scan.adoptedReceipts && !withDirectory &&
    start >= 2 && (delegationPin || pairAt(start, binding));
  const nextPair = advancePermissions && pairAt(nextIndex, next.source);
  if (pendingDirectory) return empty('native-adopted-permission-delta-unverified');
  if (ancestor?.segmented && adoptedBoundary) {
    if (permissionBody) adoptedBoundary.permissionBodyHash = permissionBody;
    if (environment) adoptedBoundary.environmentSnapshot = environment;
  }
  if (checkUnsealed && (unsealedTriplet !== null || optionalTriplet?.rows.length === 2)) unsealedUnpaired = true;
  return {state: 'observed', reason: 'bound-native-input-prefix', cursor, pendingInputs, records, enrichments, controls,
    ...(checkUnsealed ? {unsealedInputsVerified: !unsealedUnpaired, adoptedTurns: [...seenTurnContexts]} : {}),
    ...(ancestor?.segmented ? {signalCount: signals.length} : {}),
    ...(scan.adoptedReceipts ? {adoptedBoundary: (!(ancestor && permissionsChanged) && adoptedBoundary?.closedTurn === turn) ? adoptedBoundary : null} : {}),
    ...(scan.adoptedReceipts && adoptedTerminations.length ? {adoptedTerminations} : {}),
    ...(rotate ? {independentOrigin: {...independentOrigin,
      ...(stream?.startRoot && !permissionsChanged && permissionsHash ? {permissionBaseline: permissionsHash} : {}),
      signalsSha256: sha(signals.filter(([offset]) => offset >= independentOrigin.offset))}, sealedInputs: inputIndex} : {}),
    ...(firstPair ? {pairedOpening: firstPair} : {}),
    // A bound on bytes since the checked opening, separate from model tokens.
    // Do not forecast from an unmatched receipt, a partial read or a saved proof.
    ...(complete && !ancestor && !scan.retainedCursor && currentFirstReceipt(binding, scan) &&
        pairedReceipts === scan.captured.length
      ? {firstReceiptRemainingBytes: MAX_LONG_BYTES - (cursor.endOffset - cursor.anchorOffset)} : {}),
    ...(scan.collectSignals ? {signals} : {}),
    ...(nextOffset !== null ? {nextOrigin: {inputBasis: next,
      ...(advancePermissions ? {permissionBaseline: hookPermissions} : {}),
      ...(nextPair ? {pairedOpening: nextPair} : {}),
      cursor: cursorAt(nextOffset, signals.filter(([offset]) => offset >= nextOffset))}} : {}),
    ...(resumes.length ? {recoveredControl: {resumes, cursor}, recoveredInterruptOffsets} : {}),
    ...(selectedPart ? {selectedPart} : {}),
    capturedPrefixMatched: !ancestor, latestInputReconciled: !ancestor && pendingInputs.length === 0,
    latestNativeInputsComplete: !ancestor && complete,
    currentTurnId: turn, currentModel: model, originModel, sourceRef, sourceReleaseAllowed: false,
    contentCoverage: !supported ? 'unsupported-native-content' : records.some(record => record.parts.some(part => part.type === 'image'))
      ? 'structured-text-png-records' : 'text-records'};
}

// Recover the current bound execution. Keep one checked descriptor through readback or publication.
// A retained cursor starts at turn_context. For a later compaction or
// interruption, recheck the actual start and its adjacent host records.
function sealedRootStart(rows, context, binding) {
  const i = rows.findLastIndex(row => parseRow(row)?.payload?.type === 'task_started');
  if (i < 0 || rows.length - i > MAX_OPENING_ROWS) return null;
  const start = parseRow(rows[i]), turn = binding.turnId;
  const prior = i && parseRow(rows[i - 1]);
  const settings = prior?.type === 'event_msg' && prior.payload?.type === 'thread_settings_applied' &&
    prior.payload.thread_id === binding.sessionId && prior.payload.thread_settings;
  const p = pairedContext(context.payload, settings, start.payload.collaboration_mode_kind);
  const mode = p.collaboration_mode?.mode;
  if (p !== context.payload && (!producerKeys(prior, ['timestamp','ordinal','type','payload']) ||
      !producerKeys(prior.payload, ['type','thread_id','thread_settings']) ||
      start.payload.turn_attribution?.turn_trigger !== 'composer' ||
      !integer(prior.ordinal) || prior.ordinal + 1 !== start.ordinal || !rolloutUtcTime(prior.timestamp) ||
      rolloutUtcTime(prior.timestamp) > rolloutUtcTime(start.timestamp))) return {conflict: true};
  if (start.type !== 'event_msg' || start.payload.turn_id !== turn ||
      ![null, 'composer'].some(trigger => ordinaryRootStart(start.payload, binding, {mode}, trigger))) return null;
  const prev = settings && settings.model === p.model && text(settings.cwd) && samePath(settings.cwd, binding.cwd) &&
    sameDisabledPlugins(p, settings) &&
    consistentComposerEffort(settings) && checkpointPermissionsMatch(p, settings, 'settings') &&
    composerCollaborationMatches(settings.collaboration_mode, mode, p.model) ? settings : null;
  if (settings && (p.effort === 'persistent' || settings.reasoning_effort === 'persistent') &&
      (!prev || settings.reasoning_effort !== p.effort || p.effort !== p.collaboration_mode?.settings?.reasoning_effort)) {
    return {conflict: true};
  }
  const at = rolloutUtcTime(start.timestamp), ordinal = start.ordinal;
  if (!at || !producerKeys(start, ['timestamp','type','payload'], ['ordinal'])) return null;
  if (i + 1 === rows.length) {
    const when = rolloutUtcTime(context.timestamp);
    if (!when || when < at || (integer(ordinal) ? context.ordinal !== ordinal + 1 :
        ordinal !== undefined || context.ordinal !== undefined)) return null;
  } else {
    if (!prev || !integer(ordinal) || start.payload.turn_attribution.turn_trigger !== 'composer') return null;
    // Reuse the same bounded notice sequence as the original turn change.
    let edge = {turnId: turn, mode, ordinal, at, settings: prev, fromModel: p.model, candidateModel: p.model,
      attribution: start.payload.turn_attribution};
    for (let j = i + 1; j <= rows.length; j++) {
      const line = j === rows.length ? context : parseRow(rows[j]);
      if (!line || edge.complete) return null;
      edge = nextCheckpointRoot(edge, line, null, binding, turn, p.model, mode, null, null, true, null, null, context.payload, true);
      if (!edge) return null;
    }
    if (!edge.complete) return null;
  }
  return {start, offset: rows[i].offset, settings: prev, settingsOffset: prev ? rows[i - 1].offset : null};
}

// A persistent Desktop turn may put its mode only in the settings/start
// pair before turn_context. Keep the v1 input cursor at the context and
// bind only that opening (including intervening notices and line endings).
function splitModeContext(line) {
  return line?.type === 'turn_context' && line.payload?.effort === 'persistent' &&
    !Object.hasOwn(line.payload, 'collaboration_mode');
}

function capturePairedOpening(records, context, binding, bytes, anchor) {
  if (!splitModeContext(context)) return null;
  const root = sealedRootStart(records, context, binding);
  const offset = root?.settingsOffset;
  const digest = openingBytesDigest(bytes, anchor, offset);
  return digest ? {offset, sha256: digest} : null;
}

function openingBytesDigest(bytes, anchor, offset) {
  const size = anchor - offset;
  // Include the preceding LF in the read budget, not in the opening.
  if (!integer(offset) || !offset || !integer(size) || !size || size >= HEAD_BYTES ||
      size >= bytes.length || bytes.at(-size - 1) !== 10 || bytes.at(-1) !== 10) return null;
  return sha256(bytes.subarray(-size));
}

function matchesOpening(bytes, anchor, pin) {
  return typeof pin.sha256 === 'string' && openingBytesDigest(bytes, anchor, pin.offset) === pin.sha256;
}

// Find a candidate from the original Hook, never from a caller-supplied
// offset. Keep only one block and a marker overlap during this search.
// The ordinary opening and all subsequent triplets still need verification.
async function firstReceiptOpening(fd, {size, binding, scan}) {
  const marker = Buffer.from(` Native input receipt: session=${binding.sessionId}; epoch=${scan.firstReceipt}.`);
  const floor = Math.max(0, size - MAX_LONG_BYTES);
  let overlap = Buffer.alloc(0);
  for (let pos = floor; pos < size;) {
    const length = Math.min(TAIL_BYTES, size - pos);
    const block = await readSliceYielding(fd, pos, length, scan.recover);
    const edge = Buffer.concat([overlap, block.subarray(0, marker.length - 1)]);
    const split = edge.indexOf(marker);
    const hit = split < 0 ? block.indexOf(marker) : split - overlap.length;
    if (split >= 0 || hit >= 0) {
      const end = pos + hit + marker.length;
      // The span starts at the verified context, including exactly at the
      // lower bound. Keep its opening in a separate bounded lookbehind.
      const from = Math.max(0, end - MAX_TAIL_BYTES);
      const bytes = await readSliceYielding(fd, from, end - from, scan.recover, MAX_ADOPTED_PAGE_ROWS,
        null, 'native-input-recovery-range-exceeded');
      const rows = await completeLinesYielding(bytes, from, from > 0, scan.recover);
      const start = retryOrigin(rows, binding, scan.anchorHash);
      if (start < 0 || needsFirstOpening(rows, start, binding, true)) break;
      const directory = start === BODY_CONTEXT_INDEX && startsWithBodyDirectory(rows, start);
      const anchor = directory ? from : rows[start].offset;
      if (anchor < floor) throw new Error('native-input-recovery-range-exceeded');
      if (anchor && !start) break;
      return {rows, from, anchor, prefix: bytes.subarray(0, anchor - from)};
    }
    overlap = block.subarray(1 - marker.length);
    pos += length;
  }
  throw new Error('native-input-origin-unavailable');
}

function firstReceiptRows(stream, endOffset) {
  const triplet = [];
  return {triplet, endOffset, hashAt: stream.hashAt, *rows() {
    for (const row of stream.rows()) {
      if (!row) { yield null; continue; }
      triplet.push(row);
      if (triplet.length === 3) {
        yield triplet[0];
        triplet.shift();
      }
    }
    while (triplet.length) {
      yield triplet[0];
      triplet.shift();
    }
  }};
}

async function verifyLongInput(source, publish) {
  const fd = fs.openSync(source.transcriptPath, 'r');
  try {
    let opening;
    if (source.scan.firstReceipt && !source.scan.retainedCursor) {
      source.scan.recover();
      if (canonical(statIdentity(fs.fstatSync(fd, {bigint: true}))) !== canonical(source.identity) ||
          !source.sourceUnchanged(source.identity)) throw new Error('native-input-evidence-changed');
      opening = await firstReceiptOpening(fd, source);
      source = {...source, tailOffset: opening.anchor, scan: {...source.scan, requireReceiptPairs: true}};
    }
    return await verifyLongSpan(fd, source, publish, opening);
  } finally { fs.closeSync(fd); }
}

async function verifyLongSpan(fd, source, publish, opening) {
  const {size, tailOffset, binding, scan, identity, headHash, sourceRef, sourceUnchanged} = source;
  let checkedIdentity = identity, reviewedEnd = size, prefixDigest, nextDigest;
  const split = size - tailOffset > MAX_LONG_BYTES;
  let limit = MAX_LONG_BYTES + (split ? scan.verifiedSpan.endOffset - tailOffset : 0);
  // Continue the same parser and hash across a verified compaction. No
  // incomplete group, replacement history or raw byte offset buys a new span.
  const extendRange = size - tailOffset > limit && (end => {
    limit = Math.min(MAX_ROLLOUT_CHAIN_BYTES, end - tailOffset + MAX_LONG_BYTES);
  });
  const rotationCursor = scan.verifiedSpan || scan.rotationCursor;
  const eligible = rotationCursor && scan.checkpointExtension && scan.nextBasis;
  const descriptorIdentity = () => statIdentity(fs.fstatSync(fd, {bigint: true}));
  const stable = () => canonical(descriptorIdentity()) === canonical(checkedIdentity) && sourceUnchanged(checkedIdentity);
  const hashes = new Map(), checkpoints = [scan.retainedCursor?.endOffset, scan.growthSeal?.cursor.endOffset,
    scan.checkpointCursor?.endOffset, scan.expectedCursor?.endOffset, scan.recoveredControl?.cursor?.endOffset, size]
    .filter(Number.isSafeInteger).sort((a, b) => a - b);
  function* readRows() {
    const digest = crypto.createHash('sha256');
    let pieces = [], rowSize = 0, rowOffset = tailOffset;
    for (let offset = tailOffset; offset < size;) {
      const end = Math.min(offset + HEAD_BYTES, tailOffset + limit, checkpoints.find(n => n > offset));
      if (end <= offset) throw new Error('native-input-recovery-range-exceeded');
      const bytes = readSlice(fd, offset, end - offset);
      digest.update(bytes);
      if (checkpoints.includes(end)) hashes.set(end, digest.copy().digest('hex'));
      for (let begin = 0; begin < bytes.length;) {
        const lf = bytes.indexOf(10, begin), stop = lf < 0 ? bytes.length : lf;
        rowSize += stop - begin;
        if (rowSize > MAX_TAIL_BYTES) throw new Error('native-input-recovery-record-too-large');
        pieces.push(bytes.subarray(begin, stop));
        if (lf >= 0) {
          let row = pieces.length === 1 ? pieces[0] : Buffer.concat(pieces, rowSize);
          if (row.at(-1) === 13) row = row.subarray(0, -1);
          if (row.length) yield {offset: rowOffset, endOffset: offset + lf + 1, bytes: row};
          // The parser selects the new context before resuming this generator.
          // Hash the original bytes, including CRLF and split records.
          if (nextDigest) {
            for (const piece of pieces) nextDigest.update(piece);
            nextDigest.update('\n');
          }
          rowSize = 0; pieces = []; rowOffset = offset + lf + 1;
        }
        begin = stop + 1;
      }
      offset = end;
      yield null;
    }
    if (rowOffset !== size) throw new Error('unterminated-tail-record');
    prefixDigest = digest;
  }
  const nextFrame = () => new Promise(resolve => setImmediate(resolve));
  {
    scan.recover();
    if (!stable()) throw new Error('native-input-evidence-changed');
    let header;
    const from = Math.max(0, tailOffset - HEAD_BYTES);
    const readHeader = () => readSlice(fd, from, tailOffset - from);
    const startRoot = () => { nextDigest = crypto.createHash('sha256'); };
    const stream = {rows: readRows, hashAt: end => hashes.get(end), extendRange,
      openingRows: () => {
        header = readHeader();
        if (scan.originOpening && !matchesOpening(header, tailOffset, scan.originOpening)) {
          throw new Error('native-input-evidence-changed');
        }
        return header.at(-1) === 10 ? completeLines(header, from, from > 0) : [];
      },
      rotationCursor, startRoot: eligible && startRoot, mustAdvance: split && eligible,
      restartRoot: eligible && scan.verifiedSpan && (() => { stream.mustAdvance = true; startRoot(); })};
    const scanRows = opening
      ? scanInputRows(opening.rows, opening.prefix, opening.from, binding, scan, identity, headHash, sourceRef,
          null, null, firstReceiptRows(stream, size))
      : scanInputRows(null, {length: size - tailOffset}, tailOffset, binding, scan, identity, headHash, sourceRef, stream);
    let step;
    while (!(step = scanRows.next()).done) {
      await nextFrame();
      scan.recover();
    }
    const evidence = step.value;
    if (evidence.state !== 'observed') throw new Error(evidence.reason);
    if (!scan.adoptedAncestor && !evidence.latestInputReconciled) throw new Error('native-input-reconciliation-required');
    if (!scan.adoptedAncestor && !evidence.latestNativeInputsComplete && !evidence.enrichments?.length) {
      throw new Error('native-input-content-coverage-unknown');
    }
    // The host can finish recording its own token usage while the first pass
    // is in flight. Admit one bounded extension on the same descriptor only.
    // All byte/control evidence predating it remains bound to the first pass.
    const refreshUsage = () => {
      const current = descriptorIdentity();
      if (canonical(current) === canonical(checkedIdentity)) return false;
      if (scan.adoptedAncestor || scan.renewOrigin) throw new Error('native-input-evidence-changed');
      const end = Number(current.size), growth = end - size;
      if (checkedIdentity !== identity || !['dev', 'ino', 'mode'].every(key => current[key] === identity[key]) ||
          !Number.isSafeInteger(end) || growth <= 0 || growth > TAIL_BYTES || end - tailOffset > limit ||
          !sourceUnchanged(current)) throw new Error('native-input-evidence-changed');
      const extra = readSlice(fd, size, growth);
      for (let start = 0; start < growth;) {
        const newline = extra.indexOf(10, start);
        if (newline < 0 || !retryNonControlAppend({bytes: extra.subarray(start, newline)}, scan.recoveryExecution ?? binding, 'token_usage_record')) {
          throw new Error('native-input-evidence-changed');
        }
        start = newline + 1;
      }
      checkedIdentity = current;
      reviewedEnd = end;
      evidence.cursor.endOffset = end;
      if (opening && evidence.firstReceiptRemainingBytes !== undefined) evidence.firstReceiptRemainingBytes -= growth;
      evidence.cursor.prefixSha256 = prefixDigest.copy().update(extra).digest('hex');
      nextDigest?.update(extra);
      return true;
    };
    // Rehash the entire reviewed prefix including the extension. Restart this
    // read at most once, outside the lock, within the same range budget.
    const singlePass = Boolean(scan.adoptedAncestor && scan.stepwiseAncestor && !evidence.independentOrigin);
    let digest = crypto.createHash('sha256'), offset = tailOffset, rereadBytes = 0;
    const origin = evidence.independentOrigin;
    const advance = eligible && origin;
    if (origin && Number(identity.size) - origin.offset > MAX_LONG_BYTES) throw new Error('native-input-recovery-range-exceeded');
    // Only the selected new root can need this bounded lookbehind. Its
    // entire opening is already inside the prefix rehashed below.
    if (origin?.openingContext) {
      const begin = Math.max(tailOffset, origin.offset - HEAD_BYTES);
      const bytes = readSlice(fd, begin, origin.offset - begin);
      const opening = capturePairedOpening(completeLines(bytes, begin, true),
        origin.openingContext, origin.source, bytes, origin.offset);
      delete origin.openingContext;
      if (opening) origin.pairedOpening = opening;
    }
    let suffixHash = origin && crypto.createHash('sha256');
    function rehash(position, count) {
      const bytes = readSlice(fd, position, count);
      digest.update(bytes);
      if (suffixHash && position + count > origin.offset) suffixHash.update(bytes.subarray(Math.max(0, origin.offset - position)));
    }
    refreshUsage();
    while (!singlePass && reviewedEnd - offset > HEAD_BYTES) {
      const count = Math.min(TAIL_BYTES, reviewedEnd - offset - HEAD_BYTES);
      rehash(offset, count);
      offset += count;
      rereadBytes += count;
      await nextFrame();
      scan.recover();
      if (checkedIdentity === identity && refreshUsage()) {
        if (stream.mustAdvance || rereadBytes + reviewedEnd - tailOffset > limit) throw new Error('native-input-evidence-changed');
        digest = crypto.createHash('sha256');
        if (origin) suffixHash = crypto.createHash('sha256');
        offset = tailOffset;
      }
    }
    let nextOrigin;
    if (advance) {
      nextOrigin = {inputBasis: scan.nextBasis, permissionBaseline: origin.permissionBaseline, restartSha256: origin.restartSha256,
        ...(origin.pairedOpening ? {pairedOpening: origin.pairedOpening} : {}),
        cursor: {...evidence.cursor, anchorOffset: origin.offset,
        signalsSha256: origin.signalsSha256, prefixSha256: nextDigest.digest('hex')}};
      delete evidence.independentOrigin;
      delete evidence.sealedInputs;
    }
    // Check the opening outside the publication lock, bounded by the same
    // descriptor and path identity as the rest of the verified prefix.
    if (opening?.prefix.length) {
      for (let pos = 0; pos < opening.prefix.length; pos += TAIL_BYTES) {
        const part = opening.prefix.subarray(pos, pos + TAIL_BYTES);
        if (!readSlice(fd, opening.from + pos, part.length).equals(part)) {
          throw new Error('native-input-evidence-changed');
        }
        await nextFrame();
        scan.recover();
      }
    }
    // Never retry publication. The last block, head, descriptor, named path
    // and private receipt/checkpoint remain subject to the commit-time fence.
    return await publish(evidence, () => {
      scan.recover();
      if (!stable()) throw new Error('native-input-evidence-changed');
      const first = completeLines(readSlice(fd, 0, Math.min(size, HEAD_BYTES)), 0, false)[0];
      if (!singlePass) rehash(offset, reviewedEnd - offset);
      if (!first || sha256(first.bytes) !== headHash || header && !readHeader().equals(header) ||
          (!singlePass && digest.digest('hex') !== evidence.cursor.prefixSha256) || !stable()) {
        throw new Error('native-input-evidence-changed');
      }
      scan.recover();
      if (origin) Object.assign(origin, {observedSize: Number(checkedIdentity.size),
        cursor: {...evidence.cursor, anchorOffset: origin.offset, signalsSha256: origin.signalsSha256, prefixSha256: suffixHash.digest('hex')}});
      if (advance && nextOrigin.cursor.prefixSha256 !== origin.cursor.prefixSha256) throw new Error('native-input-evidence-changed');
    }, () => sourceUnchanged(checkedIdentity), nextOrigin, split && !advance ? scan.growthSeal : null);
  }
}

function inspectNativeInputs(binding, scan) {
  return observeNativeTranscript(binding, {now: Date.now(), maxAgeMs: 1, inputScan: scan});
}

function validateAdoptedParentReceipts(ancestor, discarded, receipts, partial = false) {
  const {records, adoptedBoundary: boundary} = ancestor;
  if (ancestor.unsealedInputsVerified === false || !boundary?.at || !boundary.mode || !boundary.context ||
      ancestor.pendingInputs.length || records.some(row => !row.captured || !row.supported) || !partial && !discarded ||
      receipts.length <= records.length) {
    throw new Error('native-adopted-parent-inputs-incomplete');
  }
  const prior = receipts.slice(0, records.length);
  const matched = (entry, row) => entry.turnId === row.turnId &&
    entry.promptSha256 === row.promptSha256 && (!entry.recordSha256 ||
      entry.recordSha256 === row.recordSha256 && entry.sourceRef === row.sourceRef);
  const sourced = prior.filter(entry => entry.recordSha256);
  const sourcedRows = new Set(sourced.map(entry => entry.recordSha256));
  const ordinary = prior.filter(entry => !entry.recordSha256);
  if (sourcedRows.size !== sourced.length || sourced.some(entry => !records.some(row => matched(entry, row))) ||
      records.filter(row => !sourcedRows.has(row.recordSha256)).some((row, i) => !ordinary[i] || !matched(ordinary[i], row))) {
    throw new Error('native-adopted-parent-inputs-incomplete');
  }
  return {records, boundary};
}

function resolveTailHop(tail, base, previous, edge, tailRef, seenTurns, rest) {
  let cleanDiscarded = null, preInputAbort = null, precedingEffect = null;
  const extraTurns = [], effects = [];
  if (tail.length) {
    preInputAbort = preInputAbortedTail(tail, base.end_byte_offset, base.end_ordinal_exclusive,
      previous, edge, tailRef, seenTurns, rest);
    if (preInputAbort) {
      extraTurns.push(preInputAbort.turnId);
      if (preInputAbort.terminalError) {
        const effect = {
          turnId: preInputAbort.turnId, sourceRef: preInputAbort.sourceRef,
          startOffset: preInputAbort.startOffset, endOffset: preInputAbort.endOffset,
          endRef: preInputAbort.endRef, endSha256: preInputAbort.endSha256,
          endReason: preInputAbort.endReason, terminalError: preInputAbort.terminalError,
          callCount: 0, calls: [], unansweredCalls: [], businessEffects: 'no-tool-execution-observed',
        };
        effects.push(effect);
        precedingEffect = {
          turnId: effect.turnId, endRef: effect.endRef, endSha256: effect.endSha256,
          endReason: effect.endReason, terminalError: effect.terminalError,
          callCount: 0, unansweredCount: 0, businessEffects: effect.businessEffects,
        };
      }
    } else {
      const abandoned = rest[0];
      const discardedInput = discardedRolloutTail(tail, base.end_byte_offset, base.end_ordinal_exclusive,
        previous, abandoned, edge, edge.context, tailRef, true);
      if (abandoned) {
        if (seenTurns.has(abandoned.turnId)) throw new Error('native-adopted-successor-inputs-incomplete');
        extraTurns.push(abandoned.turnId);
      }
      rest = rest.slice(Number(Boolean(abandoned)));
      if (discardedInput === false) throw new Error('native-adopted-successor-inputs-incomplete');
      cleanDiscarded = discardedInput;
      if (discardedInput?.tailEffects) {
        const effect = discardedInput.tailEffects;
        const {tailEffects: _effect, ...inputOnly} = discardedInput;
        cleanDiscarded = inputOnly;
        effects.push(effect);
        precedingEffect = {turnId: effect.turnId, endRef: effect.endRef, endSha256: effect.endSha256,
          endReason: effect.endReason,
          ...(effect.terminalError ? {terminalError: effect.terminalError} : {}),
          callCount: effect.callCount,
          unansweredCount: effect.unansweredCalls.length, businessEffects: effect.businessEffects};
      }
    }
  }
  if (!rest.length) throw new Error('native-adopted-successor-inputs-incomplete');
  const publicPreInputAbort = preInputAbort ? (() => {
    const {sourceRef: _omitPath, ...restSummary} = preInputAbort;
    return restSummary;
  })() : null;
  return {
    cleanDiscarded, preInputAbort, precedingEffect, extraTurns, effects, rest,
    preceding: {precedingDiscardedSha256: sha256(tail),
      ...(cleanDiscarded ? {precedingDiscardedInput: cleanDiscarded} : {}),
      ...(publicPreInputAbort ? {precedingDiscardedPreInputAbort: publicPreInputAbort} : {}),
      ...(precedingEffect ? {precedingDiscardedEffects: precedingEffect} : {})},
    hasDiscardedTail: Boolean(cleanDiscarded || preInputAbort),
  };
}

// Partition the retained receipts at the verified cut. A discarded root
// with effects or an unrecognized control stays outside this binding path.
async function reviewAdoptedRollout(previous, current, snapshot, ancestor, discarded, receipts, host, pages = [], recover = null) {
  const {records, boundary} = validateAdoptedParentReceipts(ancestor, discarded, receipts);
  // Resolve the discarded tail before assigning receipts to the next page.
  const hops = [...pages, {snapshot, final: true}];
  const seenTurns = new Set([...records.map(row => row.turnId), ...(ancestor.adoptedTurns || [])]);
  let edge = boundary, tail = discarded, tailRef = ancestor.sourceRef, rest = receipts.slice(records.length);
  let firstDiscarded = null, firstPreInputAbort = null, result = null, inputCount = 0, firstInput = null;
  const reviewed = [], verifiers = [], discardedEffects = [];
  const terminatedTurns = [...(ancestor.adoptedTerminations || [])];
  for (const [hop, page] of hops.entries()) {
    recover?.();
    const base = parseRow(completeLines(page.snapshot.head, 0, false)[0]).payload.history_base;
    const step = resolveTailHop(tail, base, previous, edge, tailRef, seenTurns, rest);
    for (const turn of step.extraTurns) seenTurns.add(turn);
    discardedEffects.push(...step.effects);
    rest = step.rest;
    if (!hop) {
      firstDiscarded = step.cleanDiscarded;
      firstPreInputAbort = step.preInputAbort;
    }
    const {cleanDiscarded, preceding, hasDiscardedTail} = step;
    if (page.final) {
      result = await readAdoptedSuccessor(current, page.snapshot, base, edge, rest, host, cleanDiscarded, null, recover, hasDiscardedTail);
      if (result.turns.some(turn => seenTurns.has(turn))) throw new Error('native-adopted-successor-inputs-incomplete');
      inputCount += result.successorInputCount;
      firstInput ??= result.firstInput;
      if (result.terminatedTurns?.length) terminatedTurns.push(...result.terminatedTurns);
      reviewed.push({role: 'current', sourceId: result.prefix.sourceId, headSha256: result.prefix.headSha256,
        inputCount: result.successorInputCount, ...preceding});
      verifiers.push(result.verify);
      break;
    }
    recover?.();
    const read = await readAdoptedSuccessor(current, page.snapshot, base, edge, rest, host, cleanDiscarded, page.cut, recover, hasDiscardedTail);
    if (!read.discarded || read.turns.some(turn => seenTurns.has(turn))) {
      throw new Error(read.discarded ? 'native-adopted-successor-inputs-incomplete' : 'native-adopted-parent-inputs-incomplete');
    }
    for (const turn of read.turns) seenTurns.add(turn);
    inputCount += read.page.inputCount;
    firstInput ??= read.page.firstInput;
    if (read.terminatedTurns?.length) terminatedTurns.push(...read.terminatedTurns);
    reviewed.push({role: 'intermediate', ...read.page, ...preceding});
    verifiers.push(read.verify);
    edge = read.boundary;
    tail = read.discarded;
    tailRef = page.snapshot.sourceRef;
    rest = read.rest;
  }
  const publicFirstPreInputAbort = firstPreInputAbort ? (() => {
    const {sourceRef: _omitPath, ...restSummary} = firstPreInputAbort;
    return restSummary;
  })() : null;
  if (!pages.length) {
    return {
      ...result,
      ...(publicFirstPreInputAbort ? {discardedPreInputAbort: publicFirstPreInputAbort} : {}),
      ...(discardedEffects.length ? {discardedEffects} : {}),
      ...(terminatedTurns.length ? {terminatedTurns} : {}),
    };
  }
  return {...result, discardedInput: firstDiscarded, firstInput, successorInputCount: inputCount, pages: reviewed,
    ...(publicFirstPreInputAbort ? {discardedPreInputAbort: publicFirstPreInputAbort} : {}),
    ...(discardedEffects.length ? {discardedEffects} : {}),
    ...(terminatedTurns.length ? {terminatedTurns} : {}),
    verify: () => { for (const verify of verifiers) verify(); }};
}

// Omitted settings inherit the established permissions.
function settingsInEffect(context, boundary) {
  const settings = boundary.settings;
  return context?.model === settings.model && text(context.cwd) && path.isAbsolute(context.cwd) &&
    samePath(context.cwd, settings.cwd) && composerCollaborationMatches(context.collaboration_mode, boundary.mode, settings.model) &&
    consistentComposerEffort(settings) && context.effort === settings.reasoning_effort &&
    context.effort === context.collaboration_mode.settings.reasoning_effort &&
    checkpointPermissionsMatch(boundary.context, context, 'context');
}

// Thread settings can announce a mode for the next turn while the active
// context (including a rebuild) still uses its original effort. Compare the
// whole settings object, changing only the two mirrored effort fields.
function pendingPersistentSettings(previous, applied) {
  const mode = previous?.collaboration_mode;
  return mode?.settings && applied.reasoning_effort === 'persistent' &&
    canonical(applied) === canonical({...previous, reasoning_effort: 'persistent',
      collaboration_mode: {...mode, settings: {...mode.settings, reasoning_effort: 'persistent'}}});
}

function persistentDirectory(rows, index, turn, settings, previousPersistentModel) {
  if (index < 2 || index >= rows.length || settings?.reasoning_effort !== 'persistent') return false;
  const first = parseRow(rows[index - 2]), second = parseRow(rows[index - 1]);
  return persistentFrames(parseRow(rows[index]), turn, settings, previousPersistentModel, first, second,
    index >= 3 && parseRow(rows[index - 3]));
}

const SESSION_SKILLS = ['exec.command_sessions', 'host_skills.instructions'];
function persistentFrames(frame, turn, settings, previousPersistentModel, first, second, model) {
  const payload = frame?.payload, state = payload?.state;
  const budget = state?.persistent_turn_budget;
  if (frame?.type !== 'world_state' || !producerKeys(payload, ['full', 'state']) || payload.full !== false ||
      !second || !hostInstructionMessage(second, turn, ['persistent_mode.turn_budget'], true) ||
      !producerKeys(budget, ['instructions','deadline']) || !instructionDigest(budget.instructions) ||
      !instructionDigest(budget.deadline)) return false;
  if (producerKeys(state, ['persistent_mode', 'persistent_turn_budget'])) {
    return Boolean(first && hostInstructionMessage(first, turn, ['persistent_mode.instructions'], true) &&
      producerKeys(state.persistent_mode, ['instructions']) && instructionDigest(state.persistent_mode.instructions));
  }
  // The host can refresh a deadline without re-enabling persistent mode.
  // Require the previous context as well as the settings for this turn.
  if (!previousPersistentModel || previousPersistentModel !== settings.model) return false;
  if (producerKeys(state, ['persistent_turn_budget'])) {
    const kinds = first?.payload?.internal_chat_message_metadata_passthrough?.content_item_kinds;
    return !Array.isArray(kinds) || !kinds.includes('persistent_mode.instructions');
  }
  // The host may refresh its Skill directory without changing model instructions.
  if (!first || !Object.hasOwn(state, 'host_skills') ||
      !directoryDelta({...frame, payload: {full: false, state: {host_skills: state.host_skills}}})) return false;
  if (hostInstructionMessage(first, turn, SESSION_SKILLS, true)) {
    return producerKeys(state, ['host_skills','persistent_turn_budget','environments'], ['command_sessions']) &&
      (!Object.hasOwn(state, 'command_sessions') ||
        directoryDelta({...frame, payload: {full: false, state: {command_sessions: state.command_sessions}}})) &&
      producerKeys(state.environments, ['subagents']) && typeof state.environments.subagents === 'string';
  }
  if (!producerKeys(state, ['host_skills','persistent_turn_budget'], ['model']) ||
      !hostInstructionMessage(first, turn, ['host_skills.instructions'], true)) return false;
  if (!Object.hasOwn(state, 'model')) return true;
  return Boolean(model && hostInstructionMessage(model, turn, ['model.instructions'], true) &&
    producerKeys(state.model, ['instructions']) && instructionDigest(state.model.instructions));
}

function appliedContext(context, applied) {
  const next = {...context, model: applied.model, cwd: applied.cwd}, effort = applied.reasoning_effort;
  for (const key of ['approval_policy', 'approvals_reviewer', 'permission_profile', 'sandbox_policy']) {
    if (Object.hasOwn(applied, key)) next[key] = applied[key];
  }
  if (Object.hasOwn(applied, 'collaboration_mode')) {
    next.collaboration_mode = applied.collaboration_mode;
  } else {
    // An omitted collaboration mode keeps its name and clears stale effort.
    const old = next.collaboration_mode, settings = old?.settings;
    const {reasoning_effort: _previous, ...rest} = settings !== null && typeof settings === 'object' && !Array.isArray(settings) ? settings : {};
    if (old !== null && typeof old === 'object') next.collaboration_mode = {...old, settings: {...rest, model: applied.model}};
  }
  if (effort !== undefined) next.effort = effort; else delete next.effort;
  return next;
}

// A settings-only page can project a future context, but cannot establish
// that the previous turn actually ran in persistent mode.
function lastPersistentModel(boundary) {
  if (Object.hasOwn(boundary, 'previousPersistentModel')) return boundary.previousPersistentModel;
  const {model, effort, collaboration_mode: mode} = boundary.context;
  return effort === 'persistent' && composerCollaborationMatches(mode, mode?.mode, model) &&
    mode.settings.reasoning_effort === effort ? model : null;
}

// Settings-only pages and final segments leave the receipts for the next turn.
function zeroTurnPage(current, snapshot, base, boundary, entries, rows, bytes, head, span, discarded, identity, fail, segment) {
  if (boundary.pendingEffort) fail();
  const start = segment ? 0 : 1;
  if (rows.length <= start || rows.length - start > 64) fail();
  const firstOrdinal = segment?.ordinal ?? base.end_ordinal_exclusive;
  const initialAt = segment ? boundary.at : rolloutUtcTime(parseRow(rows[0])?.timestamp);
  if (!initialAt || initialAt < boundary.at) fail();
  let context = boundary.context, settings = boundary.settings ?? null, at = initialAt;
  for (let index = start; index < rows.length; index++) {
    const line = parseRow(rows[index]), payload = line?.payload, applied = payload?.thread_settings;
    const when = rolloutUtcTime(line?.timestamp);
    if (!producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload'], ['metadata']) ||
        line.ordinal !== firstOrdinal + index || line.type !== 'event_msg' ||
        payload?.type !== 'thread_settings_applied' || !producerKeys(payload, ['type', 'thread_id', 'thread_settings'], ['turn_id']) ||
        payload.turn_id != null ||
        payload.thread_id !== current.sessionId || !when || when < at || !boundedText(applied?.model, 200) ||
        !text(applied.cwd) || !path.isAbsolute(applied.cwd) || !samePath(applied.cwd, current.cwd) ||
        !consistentComposerEffort(applied) || Object.hasOwn(applied, 'collaboration_mode') &&
          !composerCollaborationMatches(applied.collaboration_mode, boundary.mode, applied.model) ||
        !checkpointPermissionsMatch(context, applied, 'settings')) fail();
    at = when; settings = applied; context = appliedContext(context, applied);
  }
  const verifyPage = () => {
    if (!snapshot.sourceUnchanged(identity)) throw new Error('native-input-evidence-changed');
  };
  verifyPage();
  const digest = sha256(bytes);
  const prefixSha256 = segment ? sha([...segment.segments, {offset: segment.offset, endOffset: span.end, sha256: digest}]) : digest;
  return {page: {sourceId: `${snapshot.identity.dev}:${snapshot.identity.ino}`, headSha256: sha256(head.bytes),
      endOffset: span.end, endOrdinal: span.endOrdinal, prefixSha256, inputCount: 0,
      firstInput: null, latestInput: null},
    boundary: {...boundary, previousPersistentModel: lastPersistentModel(boundary),
      overloaded: Boolean(segment && boundary.overloaded), context, at, settings},
    discarded, rest: entries, turns: [], verify: verifyPage};
}

function preContextDeveloperMessage(line, turnId, retry = false) {
  const p = line?.payload, meta = p?.internal_chat_message_metadata_passthrough;
  const kinds = meta?.content_item_kinds, origins = meta?.content_item_metadata;
  const bundledCatalog = retry && Array.isArray(kinds) && kinds.length === RETRY_HOST_CATALOG.length &&
    kinds.every((kind, index) => kind === RETRY_HOST_CATALOG[index]);
  if (!producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload'], ['metadata']) ||
      !producerKeys(p, ['type', 'id', 'role', 'content', 'internal_chat_message_metadata_passthrough']) ||
      p.type !== 'message' || p.role !== 'developer' || !boundedText(p.id, 200) ||
      !producerKeys(meta, ['turn_id', 'content_item_kinds', 'content_item_metadata'], ['create_time']) ||
      Object.hasOwn(meta, 'create_time') && (!Number.isFinite(meta.create_time) || meta.create_time < 0) ||
      meta.turn_id !== turnId || !Array.isArray(kinds) || !kinds.length || kinds.length > 8 ||
      kinds.some(kind => typeof kind !== 'string' || !kind.length || kind === 'hooks.additional_context' ||
        kind === 'generic.turn_aborted' || kind.startsWith('user.') || kind.startsWith('goal.') ||
         retry && !bundledCatalog && !RETRY_DEVELOPER_KINDS.has(kind)) ||
      !Array.isArray(p.content) || p.content.length !== kinds.length ||
      !p.content.every(item => producerKeys(item, ['type', 'text']) && item.type === 'input_text' &&
        typeof item.text === 'string' && goalUtf8Text(item.text))) return false;
  if (bundledCatalog) return hostInstructionMessage(line, turnId, RETRY_HOST_CATALOG, true);
  if (hostInstructionMessage(line, turnId, kinds, true, false) ||
      hostInstructionMessage(line, turnId, kinds, false, false)) return true;
  if (Object.hasOwn(line, 'metadata') &&
      !validHostMetadata(line.metadata, kinds[0] === 'model.instructions' ? ['mcp_attribution'] : [])) return false;
  return Array.isArray(origins) && origins.length === kinds.length &&
    origins.every((origin, i) => isNonHookHostAttribution([origin]) ||
      ['tools.incremental_update', 'tools.removed_definition'].includes(kinds[i]) &&
      canonical(origin) === canonical({provenance: {type: 'tool', namespace: 'tool_search'}}));
}

async function scanNativeInputsYielding(recover, ...args) {
  const gen = scanInputRows(...args);
  let step;
  while (!(step = gen.next()).done) {
    recover?.();
    await nextFrame();
    recover?.();
  }
  recover?.();
  return step.value;
}

function tailDescriptor(transcriptPath, identity, cutEnd, discarded) {
  return {transcriptPath, identity, cutEnd, length: discarded.length, sha256: sha256(discarded)};
}

async function readTailSlice(desc, recover = null) {
  if (!desc?.length) return Buffer.alloc(0);
  const fd = fs.openSync(desc.transcriptPath, 'r');
  try {
    const before = statIdentity(fs.fstatSync(fd, {bigint: true}));
    if (canonical(before) !== canonical(desc.identity)) throw new Error('native-input-evidence-changed');
    const buf = await readSliceYielding(fd, desc.cutEnd, desc.length, recover);
    const after = statIdentity(fs.fstatSync(fd, {bigint: true}));
    if (canonical(after) !== canonical(desc.identity) || sha256(buf) !== desc.sha256) {
      throw new Error('native-input-evidence-changed');
    }
    return buf;
  } finally { fs.closeSync(fd); }
}

function pageSnapshotMatches(spec, cached) {
  return Boolean(cached && cached.role === (spec.cut ? 'intermediate' : 'current') &&
    samePath(cached.transcriptPath, spec.snapshot.transcriptPath) &&
    cached.headSha256 === spec.headSha256 &&
    canonical(cached.identity) === canonical(spec.snapshot.identity) &&
    canonical(cached.cut ?? null) === canonical(spec.cut ?? null) &&
    spec.snapshot.sourceUnchanged(spec.snapshot.identity));
}

function livePageGrew(spec, cached) {
  return cached?.role === 'current' && !spec.cut &&
    samePath(cached.transcriptPath, spec.snapshot.transcriptPath) &&
    cached.headSha256 === spec.headSha256 &&
    ['dev', 'ino', 'mode'].every(key => spec.snapshot.identity[key] === cached.identity[key]) &&
    spec.snapshot.size > Number(cached.identity.size);
}

async function verifyLiveSegments(fd, segments, end, recover) {
  const buffer = Buffer.alloc(Math.min(end, TAIL_BYTES));
  let offset = 0;
  for (const segment of segments) {
    if (segment.offset !== offset || !integer(segment.endOffset) || segment.endOffset <= offset ||
        segment.endOffset > end || segment.endOffset - offset > MAX_LONG_BYTES) return false;
    const hash = crypto.createHash('sha256');
    let last;
    while (offset < segment.endOffset) {
      const slice = buffer.subarray(0, segment.endOffset - offset);
      await readSliceYielding(fd, offset, slice.length, recover, null, slice);
      hash.update(slice);
      last = slice.at(-1);
      offset += slice.length;
    }
    if (last !== 10 || hash.digest('hex') !== segment.sha256) return false;
  }
  return offset === end;
}

// A cold rescan must not silently accept a status rejected on cache reuse.
// Other records go through the normal input and control checks.
function livePageStatus(row, line, binding) {
  const p = line.payload;
  if (line.type === 'token_usage_record') return retryNonControlAppend(row, binding, line.type);
  if (line.type === 'world_state' && p?.full === false && Object.hasOwn(p.state ?? {}, 'command_sessions')) {
    return producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) &&
      directoryDelta(line) && producerKeys(p.state, ['command_sessions']);
  }
  const kinds = p?.internal_chat_message_metadata_passthrough?.content_item_kinds;
  const kind = (Array.isArray(kinds) ? kinds : [kinds]).find(k => k === 'current_time.reminder' || k === 'exec.command_sessions');
  if (!kind) return null;
  if (!hostInstructionMessage(line, binding.turnId, [kind], true)) return false;
  const content = p.content[0].text;
  return kind === 'current_time.reminder'
    ? content === `<current_time_reminder>It is ${line.timestamp.slice(0, 19).replace('T', ' ')} UTC.</current_time_reminder>`
    : /^<command_sessions>(?:none|running(?: \d+ \(in use\))+)<\/command_sessions>$/u.test(content);
}

// Recheck reviewed bytes before reusing work from a growing live page. A
// partial step will scan the remainder normally. For a completed review,
// accept only contiguous ordinary output from the same active turn.
async function verifyLivePageGrowth(spec, cached, binding, recover) {
  if (!livePageGrew(spec, cached)) return false;
  const {snapshot} = spec, priorSize = Number(cached.identity.size);
  const partial = cached.status === 'partial', end = partial ? cached.nextOffset : priorSize;
  // A completed proof becomes the next checkpoint's retained input range.
  if (!partial && snapshot.size - cached.cursor.anchorOffset > MAX_LONG_BYTES) {
    throw new Error('native-input-recovery-range-exceeded');
  }
  const segments = partial ? cached.segments : cached.seal?.segments;
  const growth = snapshot.size - priorSize, meter = ioMeter.getStore();
  if (!integer(priorSize) || !integer(end) || end > priorSize || growth > MAX_TAIL_BYTES ||
      !segments?.length || meter.used + (partial ? 0 : growth) > Math.min(meter.limit, MAX_ROLLOUT_CHAIN_BYTES)) return false;
  if (end > MAX_LIVE_PREFIX_BYTES) throw new Error('native-adopted-chain-limit-exceeded');
  const fd = fs.openSync(snapshot.transcriptPath, 'r');
  const stable = () => snapshot.sourceUnchanged(statIdentity(fs.fstatSync(fd, {bigint: true})));
  try {
    if (!stable() || !await ioMeter.run({used: 0, limit: MAX_LIVE_PREFIX_BYTES},
        () => verifyLiveSegments(fd, segments, end, recover))) return false;
    if (!partial) {
      const seal = cached.seal;
      const tail = await readSliceYielding(fd, end, growth, recover, MAX_ADOPTED_PAGE_ROWS - seal.rowCount);
      const rows = await completeLinesYielding(tail, end, false, recover);
      let lastAt = seal.lastAt;
      if (tail.at(-1) !== 10 || !rows.length || !rows.every((row, index) => {
        const line = parseRow(row), p = line?.payload;
        const turn = p?.internal_chat_message_metadata_passthrough?.turn_id;
        const at = rolloutUtcTime(line?.timestamp);
        if (!at || at < lastAt || line.ordinal !== seal.nextOrdinal + index || turn != null && turn !== binding.turnId) return false;
        lastAt = at;
        const status = livePageStatus(row, line, binding);
        return status ?? (['response_item', 'event_msg'].includes(line.type) && !claimsBrowserContext(line) &&
          !nativeTaskOutput(p) && lateOriginOutput(row, binding, line));
      })) return false;
    }
    return stable();
  } finally { fs.closeSync(fd); }
}

// The aggregate is a commitment to ordered byte and signal ranges, never a
// replacement for the original checkpoint cursor or a new input origin.
function parentCursor(cursor, segments) {
  return {...cursor, endOffset: segments.at(-1).endOffset,
    prefixSha256: sha(segments.map(({offset, endOffset, sha256}) => ({offset, endOffset, sha256}))),
    signalsSha256: sha(segments.map(segment => segment.signalsSha256))};
}

// Generate and verify the published review from the same ordered sources.
function adoptedChainReview(parentInfo, verifiedHops) {
  const hop0 = verifiedHops[0], finalHop = verifiedHops.at(-1);
  const firstPreAbort = hop0.preInputAbort ? (() => {
    const {sourceRef: _omitPath, ...restSummary} = hop0.preInputAbort;
    return restSummary;
  })() : null;
  const allEffects = verifiedHops.flatMap(h => h.effects);
  const allTerminations = [...parentInfo.adoptedTerminations, ...verifiedHops.flatMap(h => h.terminatedTurns)];
  const totalInputs = verifiedHops.reduce((sum, h) => sum + h.page.inputCount, 0);
  const mediaSources = verifiedHops.flatMap(hop => (hop.media || []).map(frame =>
    ({cursor: frame.cursor, recordCount: frame.records.length, sha256: sha(frame.records)})));
  const rootMedia = (finalHop.media || []).flatMap(frame => frame.records)
    .filter(record => record.turnId === finalHop.latestInput.turnId)
    .map(({recordOffset, recordSha256, sourceRef, parts}) => ({recordOffset, recordSha256, sourceRef, parts}));
  const firstInput = verifiedHops.map(h => h.role === 'intermediate' ? h.page.firstInput : h.firstInput).find(Boolean) ?? null;
  const reviewPages = verifiedHops.length > 1 ? verifiedHops.map(h => h.role === 'intermediate'
    ? {role: 'intermediate', ...h.page, ...h.preceding}
    : {role: 'current', sourceId: h.prefix.sourceId, headSha256: h.prefix.headSha256, inputCount: h.page.inputCount, ...h.preceding}) : null;
  return {
    prefix: finalHop.prefix, discardedSha256: parentInfo.discardedSha256,
    discardedInput: hop0.cleanDiscarded ?? null, firstInput, latestInput: finalHop.latestInput,
    successorInputCount: totalInputs, cursor: finalHop.cursor,
    ...(reviewPages ? {pages: reviewPages} : {}),
    ...(mediaSources.length ? {mediaSources} : {}),
    ...(rootMedia.length ? {rootMedia} : {}),
    ...(firstPreAbort ? {discardedPreInputAbort: firstPreAbort} : {}),
    ...(allEffects.length ? {discardedEffects: allEffects} : {}),
    ...(allTerminations.length ? {terminatedTurns: allTerminations} : {}),
  };
}

function validAdoptedProofShape(proof) {
  const obj = (v) => Boolean(v && typeof v === 'object' && !Array.isArray(v));
  const hex64 = (v) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v);
  const validCursor = (c) => Boolean(obj(c) && text(c.sourceId) &&
    integer(c.anchorOffset) && c.anchorOffset >= 0 && integer(c.endOffset) && c.endOffset > c.anchorOffset &&
    hex64(c.headSha256) && hex64(c.prefixSha256) && hex64(c.signalsSha256));
  const validBoundary = (b) => Boolean(obj(b) && text(b.at) && text(b.mode) && obj(b.context) &&
    (b.afterAbort === undefined || b.afterAbort === true) &&
    (b.pendingEffort === undefined || hex64(b.pendingEffort)) &&
    (b.previousPersistentModel == null || boundedText(b.previousPersistentModel, 200)) &&
    (b.environmentSnapshot === undefined || obj(b.environmentSnapshot) && text(b.environmentSnapshot.sourceRef) &&
      hex64(b.environmentSnapshot.digest) && (b.environmentSnapshot.suffix === null || hex64(b.environmentSnapshot.suffix))) &&
    (b.permissionBodyHash === undefined || hex64(b.permissionBodyHash)) &&
    (b.interruption === undefined || obj(b.interruption) && integer(b.interruption.offset) &&
      b.interruption.offset >= 0 && hex64(b.interruption.sha256)) &&
    (b.previousUsage === undefined || obj(b.previousUsage) && integer(b.previousUsage.offset) &&
      b.previousUsage.offset >= 0 && integer(b.previousUsage.endOffset) &&
      b.previousUsage.endOffset > b.previousUsage.offset && hex64(b.previousUsage.sha256)));
  const validTail = (t) => Boolean(obj(t) && text(t.transcriptPath) && obj(t.identity) &&
    integer(t.cutEnd) && t.cutEnd > 0 && integer(t.length) && t.length >= 0 && t.length <= MAX_TAIL_BYTES && hex64(t.sha256));
  const validEff = (e) => Boolean(obj(e) && text(e.turnId) && text(e.sourceRef) &&
    integer(e.startOffset) && integer(e.endOffset) && text(e.endRef) && hex64(e.endSha256) &&
    text(e.endReason) && integer(e.callCount) && Array.isArray(e.calls) && Array.isArray(e.unansweredCalls));
  const validSegments = segments => Array.isArray(segments) && segments.length > 0 && segments.every(s =>
    obj(s) && integer(s.offset) && integer(s.endOffset) && s.offset >= 0 && s.endOffset > s.offset && hex64(s.sha256));
  const validSeal = s => obj(s) && integer(s.nextOrdinal) && validSegments(s.segments) &&
    (s.rowCount === undefined && s.lastAt === undefined || integer(s.rowCount) &&
      s.rowCount > 0 && s.rowCount <= MAX_ADOPTED_PAGE_ROWS && text(s.lastAt) &&
      rolloutUtcTime(s.lastAt + 'Z') === s.lastAt);
  const validMedia = (frame, hop) => obj(frame) && validCursor(frame.cursor) &&
    frame.cursor.sourceId === `${hop.identity.dev}:${hop.identity.ino}` && frame.cursor.headSha256 === hop.headSha256 &&
    Array.isArray(frame.records) && frame.records.length > 0 && frame.records.every(record =>
      obj(record) && integer(record.recordOffset) && integer(record.byteLength) && record.byteLength > 0 &&
      record.byteLength <= MAX_LONG_BYTES && record.recordOffset >= frame.cursor.anchorOffset &&
      record.recordOffset + record.byteLength <= frame.cursor.endOffset && hex64(record.recordSha256) &&
      Array.isArray(record.parts));
  const validHop = (h, idx) => {
    if (!obj(h) || !(h.status === 'done' || h.status === 'partial' && !proof.complete && idx === proof.hops.length - 1) ||
        h.role !== (idx === proof.totalPages - 1 ? 'current' : 'intermediate') || !text(h.transcriptPath) ||
        !hex64(h.headSha256) || !obj(h.identity) || !Array.isArray(h.turns) ||
        !Array.isArray(h.terminatedTurns) || !h.terminatedTurns.every(validEff) ||
        !obj(h.preceding) || h.media !== undefined && (!Array.isArray(h.media) || !h.media.every(frame => validMedia(frame, h)))) return false;
    const effects = h.status === 'partial' ? h.hopEffects : h.effects;
    if (!Array.isArray(effects) || !effects.every(validEff)) return false;
    if (h.status === 'partial') {
      return (h.cut === null || obj(h.cut)) && integer(h.nextOffset) && h.nextOffset > 0 &&
        integer(h.nextOrdinal) && h.nextOrdinal > 0 && text(h.headerAt) &&
        validBoundary(h.boundary) && validSegments(h.segments) && integer(h.restOut) && h.restOut >= 0 &&
        integer(h.rowsCount) && h.rowsCount > 0 && integer(h.inputCount) && h.inputCount >= 0 && Array.isArray(h.extraTurns);
    }
    if (h.role === 'intermediate') {
      return obj(h.cut) && text(h.sourceRef) && obj(h.page) && text(h.page.sourceId) &&
        hex64(h.page.headSha256) && integer(h.page.inputCount) && validBoundary(h.boundaryOut) &&
        validTail(h.tailOut) && integer(h.restOut) && h.restOut >= 0;
    }
    return h.cut === null && obj(h.prefix) && text(h.prefix.sourceId) && hex64(h.prefix.headSha256) &&
      hex64(h.prefix.prefixSha256) && integer(h.prefix.endOffset) && validCursor(h.cursor) &&
      obj(h.page) && integer(h.page.inputCount) && obj(h.latestInput) && hex64(h.latestInput.recordSha256) &&
      (h.seal === undefined || validSeal(h.seal));
  };
  const p = proof?.parent, a = p?.ancestorSummary, r = proof?.review;
  if (proof?.window !== undefined) {
    const {windowSha256, ...body} = proof;
    if (proof.complete || !validWindow(proof.window, hex64) || windowSha256 !== sha(body)) return false;
  }
  // A cold locator is only a hint. It cannot supply a parent, review or cursor.
  if (proof?.receiptLocatedOnly) {
    const w = proof.recentCapturedInput;
    return producerKeys(proof, ['schema','receiptLocatedOnly','totalPages','recentCapturedInput','complete','hops']) &&
      proof.schema === ADOPTABLE_PROOF_SCHEMA && proof.receiptLocatedOnly === true && proof.complete === false &&
      Array.isArray(proof.hops) && !proof.hops.length && integer(proof.totalPages) && proof.totalPages > 0 &&
      proof.totalPages <= MAX_ROLLOUT_PAGES + 1 && obj(w) && text(w.sourceRef) && hex64(w.recordSha256) &&
      text(w.receiptEpoch) && text(w.turnId) && w.sourceReleaseAllowed === false;
  }
  const validParent = () => {
    const sealed = proof.retainedCursor, cursor = a.cursor, {segments, parentSha256, ...body} = p;
    const complete = cursor.endOffset === p.cutEnd;
    if (complete) {
      if (!validTail(p.tailOut) || p.tailOut.cutEnd !== p.cutEnd || p.tailOut.sha256 !== p.discardedSha256 ||
          p.tailOut.transcriptPath !== p.transcriptPath || canonical(p.tailOut.identity) !== canonical(p.identity) ||
          p.cutEnd + p.tailOut.length !== Number(p.identity.size)) return false;
    } else if (proof.complete || proof.hops.length || p.tailOut || p.discardedSha256) return false;
    if (!Array.isArray(p.adoptedTerminations) || !p.adoptedTerminations.every(validEff)) return false;
    if (segments === undefined) return complete && !parentSha256 && p.cutEnd - sealed.anchorOffset <= MAX_LONG_BYTES;
    if (!validSegments(segments) || parentSha256 !== sha({...body, segments}) ||
        !integer(p.signalCount) || p.signalCount > MAX_INPUT_SIGNALS ||
        !integer(p.controlCount) || p.controlCount > MAX_INPUT_CONTROLS ||
        cursor.endOffset > p.cutEnd || cursor.endOffset < sealed.endOffset ||
        canonical(cursor) !== canonical(parentCursor(sealed, segments)) ||
        p.restFrom !== a.recordCount || a.pendingCount || !p.seenTurns.includes(p.boundary.closedTurn) ||
        a.media.length && !validMedia({cursor, records: a.media}, p)) return false;
    let offset = sealed.anchorOffset, ordinal = null, rows = 0, inputs = 0;
    for (const s of segments) {
      if (s.offset !== offset || s.endOffset - offset > MAX_LONG_BYTES || !hex64(s.signalsSha256) ||
          !integer(s.endOrdinal) || !integer(s.rows) || !s.rows || !integer(s.inputs) ||
          (ordinal !== null && ordinal + s.rows !== s.endOrdinal)) return false;
      offset = s.endOffset; ordinal = s.endOrdinal; rows += s.rows; inputs += s.inputs;
    }
    return rows === p.rowsCount && rows <= MAX_ADOPTED_PAGE_ROWS && inputs === p.restFrom &&
      (complete ? ordinal === p.cutOrdinal : ordinal === p.boundary.ordinal + 1 && ordinal < p.cutOrdinal);
  };
  return Boolean(obj(proof) && proof.schema === ADOPTABLE_PROOF_SCHEMA &&
    hex64(proof.stateHash) && hex64(proof.receiptsHash) && hex64(proof.hostHash) && hex64(proof.anchorHash) &&
    typeof proof.complete === 'boolean' && Array.isArray(proof.hops) &&
    integer(proof.totalPages) && proof.totalPages >= 1 && proof.totalPages <= MAX_ROLLOUT_PAGES + 1 &&
    proof.hops.length <= proof.totalPages && proof.hops.every(validHop) &&
    obj(p) && text(p.transcriptPath) && hex64(p.headSha256) && text(p.sourceRef) &&
    obj(p.identity) && validBoundary(p.boundary) &&
    integer(p.cutEnd) && p.cutEnd > 0 && integer(p.cutOrdinal) && p.cutOrdinal > 0 &&
    integer(p.restFrom) && p.restFrom >= 0 && Array.isArray(p.seenTurns) &&
    obj(a) && text(a.sourceRef) && validCursor(a.cursor) &&
    integer(a.recordCount) && a.recordCount >= 0 && integer(a.pendingCount) && a.pendingCount >= 0 &&
    Array.isArray(a.controls) && Array.isArray(a.media) &&
    validCursor(proof.retainedCursor) && validParent() && obj(proof.successorSource) && obj(proof.recentCapturedInput) &&
    (!proof.complete || proof.hops.length === proof.totalPages && obj(r) && obj(r.prefix) &&
      hex64(r.discardedSha256) && integer(r.successorInputCount) && r.successorInputCount >= 0 &&
      obj(r.latestInput) && hex64(r.latestInput.recordSha256) && validCursor(r.cursor) &&
      (r.discardedPreInputAbort === undefined || obj(r.discardedPreInputAbort)) &&
      (r.pages === undefined || Array.isArray(r.pages) && r.pages.every(pg => obj(pg) &&
        (pg.role === 'intermediate' || pg.role === 'current') && text(pg.sourceId) &&
        hex64(pg.headSha256) && integer(pg.inputCount) && hex64(pg.precedingDiscardedSha256))) &&
      canonical(r) === canonical(adoptedChainReview(p, proof.hops))));
}

// A large, already-started historical turn may have no safe cut in a step.
// Cache byte coordinates only. In a compaction record the host's copied
// histories are opaque: the scanner checks array shape and length parity,
// never treats them as live messages. Keep every other field on disk and
// verify the small projection against the parsed original before using it.
const EMPTY_HISTORY = Buffer.from('"replacement_history":[],"replacement_history_metadata":[],');
function historyGap(row) {
  if (row.bytes.length < TAIL_BYTES) return null;
  const line = parseRow(row), p = line?.payload;
  if (line?.type !== 'compacted' || !producerKeys(line, ['timestamp','ordinal','type','payload']) ||
      !Array.isArray(p?.replacement_history) || !Array.isArray(p.replacement_history_metadata) ||
      p.replacement_history.length !== p.replacement_history_metadata.length) return null;
  const keys = Object.keys(p), index = keys.indexOf('replacement_history');
  if (keys[index + 1] !== 'replacement_history_metadata') return null;
  const guardian = keys[index + 2] === 'guardian_history';
  const next = keys[index + (guardian ? 3 : 2)];
  if (!next) return null;
  const start = row.bytes.indexOf('"replacement_history":[');
  const end = row.bytes.lastIndexOf(JSON.stringify(next) + ':');
  if (start < 0 || end - start < TAIL_BYTES) return null;
  const bytes = Buffer.concat([row.bytes.subarray(0, start), EMPTY_HISTORY, row.bytes.subarray(end)]);
  p.replacement_history = [];
  p.replacement_history_metadata = [];
  if (guardian) delete p.guardian_history;
  if (canonical(parseRow({bytes})) !== canonical(line)) return null;
  return {offset: row.offset, start: row.offset + start, end: row.offset + end,
    sha256: sha256(row.bytes), projection: sha256(bytes)};
}

function validWindow(w, hex64) {
  if (!w || !integer(w.offset) || !integer(w.endOffset) || w.endOffset - w.offset > MAX_STEP_BYTES ||
      !Array.isArray(w.gaps) || !w.gaps.length || w.gaps.length > MAX_STEP_BYTES / TAIL_BYTES ||
      !hex64(w.sha256) || !hex64(w.projectedSha256)) return false;
  let prior = w.offset;
  for (const g of w.gaps) {
    if (!g || !integer(g.offset) || !integer(g.start) || !integer(g.end) || g.offset < prior ||
        g.start <= g.offset || g.end - g.start < TAIL_BYTES || g.end >= w.endOffset ||
        !hex64(g.sha256) || !hex64(g.projection)) return false;
    prior = g.end;
  }
  return true;
}

function windowPieces(w) {
  let offset = w.offset;
  return [...w.gaps, {start: w.endOffset}].map(g => {
    const range = [offset, g.start - offset];
    offset = g.end;
    return range;
  });
}

function countNewlines(buf) {
  let n = 0;
  for (let at = buf.indexOf(10); at !== -1; at = buf.indexOf(10, at + 1)) n++;
  return n;
}

async function stageTurnWindow(rows, bytes, offset, spec, avoidTurnId, recover) {
  const raw = bytes.subarray(0, bytes.lastIndexOf(10, MAX_STEP_BYTES - 1) + 1);
  const endOffset = offset + raw.length, gaps = [];
  let turn = null, context = false;
  for (const row of rows) {
    if (row.offset >= endOffset) break;
    if (!context) {
      const line = parseRow(row);
      if (line?.type === 'event_msg' && line.payload?.type === 'task_started') turn = line.payload.turn_id;
      if (turn && turn === avoidTurnId) return null;
      if (turn && line?.type === 'turn_context' && line.payload?.turn_id === turn) context = true;
    } else if (row.bytes.length >= TAIL_BYTES) {
      recover?.();
      const gap = historyGap(row);
      if (gap) gaps.push(gap);
      await nextFrame();
    }
  }
  if (!gaps.length) return null;
  const w = {...spec, offset, endOffset, gaps, sha256: await sha256Yielding(raw, recover)};
  const digest = crypto.createHash('sha256');
  for (const [start, length] of windowPieces(w)) {
    if (start !== offset) digest.update(EMPTY_HISTORY);
    digest.update(raw.subarray(start - offset, start - offset + length));
  }
  return {...w, projectedSha256: digest.digest('hex')};
}

async function readTurnWindow(fd, w, recover, recheck) {
  // Growth invalidates the immutable-file shortcut. Recheck all bytes,
  // including the copied histories, under the existing live prefix budget.
  let original;
  if (recheck) {
    original = await ioMeter.run({used: w.offset, limit: MAX_LIVE_PREFIX_BYTES}, () =>
      readSliceYielding(fd, w.offset, w.endOffset - w.offset, recover));
    if (await sha256Yielding(original, recover) !== w.sha256) throw new Error('native-input-evidence-changed');
  }
  const chunks = [];
  for (const [at, length] of windowPieces(w)) {
    if (chunks.length) chunks.push(EMPTY_HISTORY);
    chunks.push(original ? original.subarray(at - w.offset, at - w.offset + length) :
      await readSliceYielding(fd, at, length, recover));
  }
  const buf = Buffer.concat(chunks);
  const fail = () => { throw new Error('native-input-evidence-changed'); };
  if (await sha256Yielding(buf, recover) !== w.projectedSha256 || buf.at(-1) !== 10) fail();
  const rows = await completeLinesYielding(buf, w.offset, false, recover);
  let shift = 0, next = 0;
  for (const row of rows) {
    row.newlineLength = buf[row.offset - w.offset + row.bytes.length] === 13 ? 2 : 1;
    row.offset += shift;
    const g = w.gaps[next];
    if (row.offset !== g?.offset) continue;
    if (sha256(row.bytes) !== g.projection || parseRow(row)?.type !== 'compacted') fail();
    row.originalSha256 = g.sha256;
    shift += g.end - g.start - EMPTY_HISTORY.length;
    next++;
  }
  if (next !== w.gaps.length || buf.length + shift !== w.endOffset - w.offset) fail();
  return {rows, lines: countNewlines(buf)};
}

// Split only right after a completed/aborted turn so pre-turn prologues remain
// intact in the next segment and the active current turn stays indivisible.
function findTurnSplit(rows, startIndex, avoidTurnId = null) {
  let openTurn = null, lastSafeCut = -1;
  for (let i = startIndex; i < rows.length; i++) {
    const line = parseRow(rows[i]), p = line?.payload;
    if (line?.type === 'event_msg' && p?.type === 'task_started') {
      if (avoidTurnId && p.turn_id === avoidTurnId) break;
      openTurn = p.turn_id;
    } else if (line?.type === 'event_msg' && (p?.type === 'task_complete' || p?.type === 'turn_aborted') &&
        openTurn && p?.turn_id === openTurn) {
      openTurn = null;
      lastSafeCut = i + 1;
    }
  }
  return lastSafeCut;
}

async function readAdoptedSuccessor(current, snapshot, base, boundary, entries, host, discardedInput, span = null, recover = null, hasDiscardedTail = Boolean(discardedInput), segment = null) {
  const fail = () => { throw new Error('native-adopted-successor-inputs-incomplete'); };
  const allowPartial = Boolean(segment?.allowPartial);
  const from = segment?.offset ?? 0;
  const startOrdinal = from === 0 ? base.end_ordinal_exclusive : segment.ordinal;
  const priorRows = segment?.priorRows ?? 0;
  const priorTurns = segment?.priorTurns ?? 0;
  const priorSegments = segment?.segments ?? [];
  const window = segment?.window;
  const readFrom = window?.endOffset ?? from;
  const head = completeLines(snapshot.head, 0, false)[0];
  const fd = fs.openSync(snapshot.transcriptPath, 'r');
  let bytes, identity, discarded = null, rows = null, partial = false, nextOffset = null;
  let lastClosedInterrupted = false;
  let previousUsage = null, usageLocator = boundary.previousUsage;
  try {
    identity = statIdentity(fs.fstatSync(fd, {bigint: true}));
    const size = Number(identity.size), limit = span ? span.end : size;
    if (!integer(size) || size < snapshot.size || !integer(limit) || limit > size ||
        !allowPartial && limit > MAX_LONG_BYTES || limit <= (from === 0 ? head?.bytes.length ?? 0 : from) ||
        ['dev', 'ino', 'mode'].some(key => identity[key] !== snapshot.identity[key]) ||
        !snapshot.sourceUnchanged(identity)) fail();
    if (from > 0 && boundary.interruption) {
      const {offset, sha256: expectedHash} = boundary.interruption;
      if (offset >= from || from - offset > HEAD_BYTES) fail();
      const ending = await readSliceYielding(fd, offset, from - offset, recover, 1);
      const [row] = completeLines(ending, offset, false), line = row && parseRow(row);
      const term = parseAdoptedTermination(line, current, boundary.closedTurn);
      if (line?.ordinal !== startOrdinal - 1 || term?.at !== boundary.at ||
          !resumableInterruption(term) || sha256(row.bytes) !== expectedHash) fail();
      lastClosedInterrupted = true;
    }
    if (from > 0 && usageLocator) {
      const {offset, endOffset, sha256: expectedHash} = usageLocator;
      if (endOffset > from || endOffset - offset > HEAD_BYTES) fail();
      const data = await readSliceYielding(fd, offset, endOffset - offset, recover, 1);
      const [row] = completeLines(data, offset, false), line = row && parseRow(row);
      const newlineLength = data.at(-2) === 13 ? 2 : 1;
      if (!nativeRootUsage(line, current, boundary.closedTurn, boundary.context.model) || line.ordinal >= startOrdinal ||
          data.at(-1) !== 10 || data.length !== row.bytes.length + newlineLength || sha256(row.bytes) !== expectedHash) fail();
      previousUsage = line.payload;
    }
    const {rows: saved, lines} = window ? await readTurnWindow(fd, window, recover, segment.recheck) : {rows: [], lines: 0};
    const meter = ioMeter.getStore();
    const stepCap = window ? Math.min(MAX_STEP_BYTES, meter.limit - meter.used) : segment?.maxBytes ?? MAX_STEP_BYTES;
    let target = allowPartial ? Math.min(limit, readFrom + stepCap) : limit;
    if (target <= readFrom || priorRows + lines >= MAX_ADOPTED_PAGE_ROWS) fail();
    bytes = await readSliceYielding(fd, readFrom, target - readFrom, recover, MAX_ADOPTED_PAGE_ROWS - priorRows - lines);
    if (allowPartial && (target < limit || window)) {
      const chunks = [bytes];
      let chunkRows = countNewlines(bytes);
      for (;;) {
        const joined = chunks.length === 1 ? chunks[0] : Buffer.concat(chunks);
        const lastNl = joined.lastIndexOf(10);
        if ((target < limit || window) && lastNl >= 0) {
          rows = saved.concat(await completeLinesYielding(joined.subarray(0, lastNl + 1), readFrom, false, recover));
          const rowStart = from === 0 ? 1 : 0;
          const cutIndex = findTurnSplit(rows, rowStart, segment.avoidTurnId ?? null);
          if (cutIndex > rowStart) {
            const splitAt = rows[cutIndex]?.offset ?? (readFrom + lastNl + 1);
            if (splitAt < limit) {
              partial = true;
              nextOffset = splitAt;
              rows = rows.slice(0, cutIndex);
              bytes = joined.subarray(0, nextOffset - readFrom);
              break;
            }
          }
          if (window && span && target === limit && lastNl + 1 === joined.length && cutIndex > rowStart) {
            bytes = joined;
            break;
          }
        }
        const remaining = limit - target;
        if (!remaining && window) throw new Error('native-adopted-chain-limit-exceeded');
        if (!remaining) { bytes = joined; rows = null; break; }
        const avail = meter ? meter.limit - meter.used : MAX_LONG_BYTES;
        if (avail <= 0 || target >= Math.min(limit, readFrom + MAX_LONG_BYTES)) {
          // Keep the ordinary contiguous path whenever it can close the turn.
          if (!window && rows && limit - from > MAX_LONG_BYTES) {
            const staged = await stageTurnWindow(rows, joined, from, {identity, transcriptPath: snapshot.transcriptPath,
              headSha256: sha256(head.bytes), cut: span, role: span ? 'intermediate' : 'current'}, segment.avoidTurnId, recover);
            if (!snapshot.sourceUnchanged(statIdentity(fs.fstatSync(fd, {bigint: true})))) fail();
            if (staged) return {window: staged};
          }
          throw new Error('native-adopted-chain-limit-exceeded');
        }
        const nextEnd = Math.min(limit, readFrom + MAX_LONG_BYTES, target + Math.min(4 * TAIL_BYTES, remaining, avail));
        if (nextEnd <= target) throw new Error('native-adopted-chain-limit-exceeded');
        const extra = await readSliceYielding(fd, target, nextEnd - target, recover, MAX_ADOPTED_PAGE_ROWS - priorRows - lines - chunkRows);
        chunkRows += countNewlines(extra);
        chunks.push(extra);
        target = nextEnd;
      }
    }
    if (!partial && span && size - limit <= MAX_TAIL_BYTES) discarded = await readSliceYielding(fd, limit, size - limit, recover);
    if (canonical(statIdentity(fs.fstatSync(fd, {bigint: true}))) !== canonical(identity) || bytes.at(-1) !== 10) fail();
  } finally { fs.closeSync(fd); }
  if (!rows) rows = await completeLinesYielding(bytes, from, false, recover);
  if (priorRows + rows.length > MAX_ADOPTED_PAGE_ROWS) fail();
  let headerAt;
  if (from === 0) {
    headerAt = rolloutUtcTime(parseRow(rows[0])?.timestamp);
    if (!rows[0]?.bytes.equals(head.bytes) || !headerAt || headerAt < boundary.at) fail();
  } else {
    headerAt = segment.headerAt;
    if (!rows.length || !headerAt || boundary.at < headerAt) fail();
  }
  let remaining = [];
  if (span && !partial && priorRows + rows.length !== span.endOrdinal - base.end_ordinal_exclusive) fail();
  const rowStart = from === 0 ? 1 : 0;
  const turnStarts = [];
  for (let index = rowStart; index < rows.length; index++) {
    if (recover && (index & 511) === 0) {
      recover();
      await nextFrame();
      recover();
    }
    if (!rows[index].bytes.includes('"task_started"')) continue;
    const line = parseRow(rows[index]);
    if (line?.type === 'event_msg' && line.payload?.type === 'task_started') {
      turnStarts.push({turnId: line.payload.turn_id, trigger: line.payload.turn_attribution?.turn_trigger});
    }
  }
  const turns = turnStarts.map(item => item.turnId);
  if (span && !partial && !turns.length) {
    return zeroTurnPage(current, snapshot, base, boundary, entries, rows, bytes, head, span, discarded, identity, fail,
      from ? segment : null);
  }
  if (!turns.length || new Set(turns).size !== turns.length) fail();
  let at = 0;
  for (const {turnId: turn, trigger} of turnStarts) {
    const fromIdx = at;
    while (at < entries.length && entries[at].turnId === turn) at++;
    if (at === fromIdx && !CAPACITY_RETRY_TRIGGERS.has(trigger)) fail();
  }
  const openPage = Boolean(span || partial);
  if (openPage) {
    remaining = entries.slice(at);
    entries = entries.slice(0, at);
  } else if (at !== entries.length || turns.at(-1) !== current.turnId) {
    fail();
  }
  if (entries.some(entry => entry.source !== 'native-input-event')) fail();
  let started = 0, completed = 0, firstContext = null, firstContextIndex = -1, turnContext = null, currentTurnId = null, turnStartedAt = null;
  let lastClosedTurnId = boundary.closedTurn ?? null;
  let lastClosedOverloaded = Boolean((!hasDiscardedTail || from > 0) && boundary.overloaded);
  let currentTurnTrigger = null;
  let preAt = from === 0 ? headerAt : boundary.at, prevTurnContext = boundary.context, activeSettings = from === 0 ? boundary.settings ?? null : null;
  let turnPreSettings = null, turnPreContext = boundary.context;
  let previousPersistentModel = lastPersistentModel(boundary);
  let currentSettings = null, pendingEffort = boundary.pendingEffort ?? null;
  let preSettingsCount = 0, preDeveloperCount = 0, trailingSettingsCount = 0;
  let effectivePermissionsHash = boundary.permissionsHash ?? null;
  const newEdge = () => ({currentDate: null, toolCatalog: false, modelNotices: 0, skillNotices: 0});
  let turnPreWorldStates = [], turnEdge = newEdge();
  let turnModelDelta = null;
  let latestUsage = null;
  const userCompletions = [], sessionHooks = [];
  const adoptedResumeStarts = new Map();
  const adoptedHostFrames = new Map();
  const validateWorldState = (state, ctx) => {
    if (!worldMatches(state, ctx.model, boundary.mode, ctx.cwd)) fail();
  };
  const validateFullWorldState = (line, payload) => {
    const state = payload?.state;
    if (!producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) ||
        !producerKeys(payload, ['full', 'state']) || !state || typeof state !== 'object' || Array.isArray(state)) fail();
    if (Object.hasOwn(state, 'permissions')) {
      const perm = state.permissions;
      if (typeof perm?.instructions !== 'string' || !Array.isArray(perm.approved_command_prefixes) ||
          perm.approved_command_prefixes.some(item => !Array.isArray(item) || !item.length || !item.every(text))) fail();
      const fp = sha(perm);
      if (effectivePermissionsHash !== null && fp !== effectivePermissionsHash) fail();
      effectivePermissionsHash = fp;
    } else if (effectivePermissionsHash !== null) {
      fail();
    }
    return state;
  };
  const validateSettingsApplied = (line, payload, expectedTurnId) => {
    const applied = payload?.thread_settings;
    if (++preSettingsCount > 256 ||
        !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload'], ['metadata']) ||
        !producerKeys(payload, ['type', 'thread_id', 'thread_settings'], ['turn_id']) ||
        payload.thread_id !== current.sessionId ||
        Object.hasOwn(payload, 'turn_id') && payload.turn_id !== null && payload.turn_id !== expectedTurnId ||
        !boundedText(applied?.model, 200) || !text(applied.cwd) || !path.isAbsolute(applied.cwd) ||
        !samePath(applied.cwd, current.cwd) || !consistentComposerEffort(applied) ||
        Object.hasOwn(applied, 'collaboration_mode') &&
          !composerCollaborationMatches(applied.collaboration_mode, boundary.mode, applied.model) ||
        !checkpointPermissionsMatch(turnPreContext, applied, 'settings')) fail();
    return applied;
  };
  for (let index = rowStart; index < rows.length; index++) {
    if (recover && (index & 511) === 0) {
      recover();
      await nextFrame();
      recover();
    }
    const line = parseRow(rows[index]), payload = line?.payload;
    if (isUserMessageCompletion(line)) userCompletions.push(index);
    if (isSessionInputHook(line, current.sessionId)) sessionHooks.push(index);
    if (!line || line.ordinal !== startOrdinal + index) fail();
    const when = rolloutUtcTime(line.timestamp);
    if (!when || when < preAt) fail();
    preAt = when;
    if (!openPage && sessionHooks.length === entries.length && livePageStatus(rows[index], line, current) === false) fail();
    if (line.type === 'event_msg' && payload?.type === 'task_started') {
      const trigger = payload.turn_attribution?.turn_trigger, retry = CAPACITY_RETRY_TRIGGERS.has(trigger);
      const closedResume = trigger === RESUME_TRIGGER && lastClosedInterrupted && turnPreSettings &&
        (openPage || started + 1 < turns.length);
      if (started !== completed || turnContext !== null || payload.turn_id !== turns[started] ||
          !(trigger === 'composer' || trigger === null || !started && !priorTurns && hasDiscardedTail && trigger === 'edit_user_message' ||
            retry && lastClosedOverloaded && (turnPreSettings || activeSettings) || closedResume) ||
          !ordinaryRootStart(payload, current, {...boundary, closedTurn: lastClosedTurnId ?? boundary.closedTurn}, trigger)) fail();
      if (closedResume) adoptedResumeStarts.set(payload.turn_id, rows[index].offset);
      currentTurnId = payload.turn_id;
      currentTurnTrigger = trigger ?? null;
      turnStartedAt = payload.started_at;
      latestUsage = null;
      lastClosedOverloaded = false;
      lastClosedInterrupted = false;
      started++;
    } else if (line.type === 'event_msg' && (payload?.type === 'task_complete' || payload?.type === 'turn_aborted')) {
      const term = parseAdoptedTermination(line, current, turns[completed], turnStartedAt);
      if (started !== completed + 1 || turnContext === null || !term) fail();
      lastClosedTurnId = turns[completed];
      if (pendingEffort && (term.type !== 'task_complete' || term.terminalError)) fail();
      lastClosedOverloaded = term.type === 'task_complete' && provedCapacityFailure(payload, current, lastClosedTurnId);
      lastClosedInterrupted = resumableInterruption(term);
      previousUsage = term.type === 'task_complete' && !term.terminalError ? latestUsage?.payload ?? null : null;
      usageLocator = previousUsage ? latestUsage.locator : null;
      completed++;
      turnContext = null;
      currentTurnId = null;
      currentTurnTrigger = null;
      turnStartedAt = null;
      turnPreSettings = null;
      turnPreContext = prevTurnContext;
      turnPreWorldStates = [];
      turnEdge = newEdge();
      turnModelDelta = null;
      activeSettings = null;
      preDeveloperCount = 0;
    } else if (line.type === 'turn_context') {
      if (started !== completed + 1 || !currentTurnId ||
          !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) ||
          payload?.turn_id !== currentTurnId ||
          !executionIdsMatch(payload, current.sessionId, currentTurnId, currentTurnId) ||
          Object.hasOwn(payload, 'root_turn_id') && payload.root_turn_id !== currentTurnId ||
          !text(payload.cwd) || !path.isAbsolute(payload.cwd) || !samePath(payload.cwd, current.cwd) ||
          !boundedText(payload.model, 200) ||
          !composerCollaborationMatches(payload.collaboration_mode, boundary.mode, payload.model) ||
          !checkpointPermissionsMatch(prevTurnContext, payload, 'context')) fail();
      if (!turnContext) {
        if (payload.effort !== payload.collaboration_mode.settings.reasoning_effort ||
            payload.effort !== undefined && !boundedText(payload.effort, 100)) fail();
        const expectedSettings = turnPreSettings ?? activeSettings;
        if (pendingEffort && (!turnEdge.persistent || !expectedSettings || pendingEffort !== sha(expectedSettings))) fail();
        if (turnEdge.persistent && (turnEdge.modelNotices || turnEdge.skillNotices)) fail();
        currentSettings = expectedSettings;
        pendingEffort = null;
        if (expectedSettings) {
          if (!settingsInEffect(payload, {...boundary, settings: expectedSettings})) fail();
          // Model changes still require a host change record.
          if ((started + priorTurns > 1 || CAPACITY_RETRY_TRIGGERS.has(currentTurnTrigger)) &&
              payload.model !== prevTurnContext.model && turnModelDelta !== payload.model) fail();
        } else if (payload.model !== prevTurnContext.model || !samePath(payload.cwd, prevTurnContext.cwd) ||
            payload.effort !== prevTurnContext.effort) {
          fail();
        }
        for (const state of turnPreWorldStates) validateWorldState(state, payload);
        turnContext = payload;
        previousPersistentModel = lastPersistentModel({context: payload});
        prevTurnContext = payload;
        turnPreContext = payload;
        turnPreSettings = null;
        activeSettings = null;
        turnPreWorldStates = [];
        turnEdge = newEdge();
        turnModelDelta = null;
        if (!firstContext) { firstContext = payload; firstContextIndex = index; }
      } else {
        if (payload.model !== turnContext.model ||
            payload.collaboration_mode.settings.reasoning_effort !== turnContext.collaboration_mode.settings.reasoning_effort ||
            payload.effort !== undefined && payload.effort !== turnContext.effort) fail();
      }
    } else if (!turnContext) {
      if (line.type === 'event_msg' && payload?.type === 'thread_settings_applied') {
        // A physical cut can preserve settings emitted after the last closed turn.
        const afterLastTurn = span && !partial && started === turns.length && payload.turn_id == null;
        if (started !== completed || started >= turns.length && !afterLastTurn) fail();
        if (afterLastTurn && ++trailingSettingsCount > 64) fail();
        const expectedTurnId = turns[started];
        const applied = validateSettingsApplied(line, payload, expectedTurnId);
        if (pendingEffort && pendingEffort !== sha(applied)) fail();
        if (started === 0 && !priorTurns && activeSettings) {
          if (applied.model !== activeSettings.model || !samePath(applied.cwd, activeSettings.cwd) ||
              applied.reasoning_effort !== activeSettings.reasoning_effort) fail();
        }
        turnPreSettings = applied;
        turnPreContext = appliedContext(turnPreContext, applied);
      } else if (line.type === 'world_state') {
        if (completed >= turns.length || !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload'])) fail();
        if (payload?.full === true) {
          turnPreWorldStates.push(validateFullWorldState(line, payload));
        } else if (payload?.full === false) {
          const reason = mixedPermissionReason(payload);
          if (reason) throw new Error(reason);
          if (Object.hasOwn(payload?.state ?? {}, 'permissions')) fail();
          const expectedModel = turnPreSettings?.model ?? activeSettings?.model ?? prevTurnContext.model;
          const retry = started === completed + 1 && CAPACITY_RETRY_TRIGGERS.has(currentTurnTrigger);
          const declaredModel = started === completed + 1 ? composerToolModelDelta(line, turnEdge) : null;
          const deltaModel = declaredModel ?? (retry ? retryModelDelta(line, expectedModel, boundary.mode, turnPreContext) : null);
          if (deltaModel !== null && deltaModel === expectedModel) {
            turnModelDelta = deltaModel;
            if (declaredModel) adoptedHostFrames.set(rows[index].offset, currentTurnId);
          } else if (started === completed + 1 && !turnEdge.persistent &&
              persistentDirectory(rows, index, currentTurnId, turnPreSettings ?? activeSettings, previousPersistentModel)) {
            if (turnEdge.modelNotices !== Number('model' in payload.state) ||
                turnEdge.skillNotices !== Number('host_skills' in payload.state)) fail();
            turnEdge.persistent = true;
            adoptedHostFrames.set(rows[index].offset, currentTurnId);
          } else if (environmentDelta(line) || directoryDelta(line, retry)) {
            const {model: _instructions, ...directory} = payload.state;
            validateWorldState(directory, turnPreContext);
          } else {
            fail();
          }
          // Independent directory updates can precede or follow the budget.
          // Consume one matching notice per validated delta in this turn.
          if (payload.state.model?.instructions && turnEdge.modelNotices) turnEdge.modelNotices--;
          if (payload.state.host_skills && turnEdge.skillNotices) turnEdge.skillNotices--;
        } else {
          fail();
        }
      } else if (line.type === 'response_item') {
        if (++preDeveloperCount > 64 || started !== completed + 1 || isSessionInputHook(line, current.sessionId)) fail();
        const retry = CAPACITY_RETRY_TRIGGERS.has(currentTurnTrigger);
        const date = composerEnvironmentDate(line, currentTurnId);
        const kinds = payload?.internal_chat_message_metadata_passthrough?.content_item_kinds;
        if (Array.isArray(kinds)) for (const kind of kinds) {
          if (kind === 'model.instructions') turnEdge.modelNotices++;
          if (kind === 'host_skills.instructions') turnEdge.skillNotices++;
        }
        if (Array.isArray(kinds) && kinds.some(k => k === 'persistent_mode.instructions' || k === 'persistent_mode.turn_budget')) {
          const next = index + (kinds[0] === 'persistent_mode.instructions' ? 2 : 1);
          if (turnEdge.persistent || !persistentDirectory(rows, next, currentTurnId, turnPreSettings ?? activeSettings, previousPersistentModel)) fail();
        } else if (date) {
          turnEdge.currentDate = date;
          adoptedHostFrames.set(rows[index].offset, currentTurnId);
        } else if (hostInstructionMessage(line, currentTurnId, ['tools.deferred_namespaces'], true)) {
          turnEdge.toolCatalog = true;
        } else if (!(toolDirectoryFrame(line, currentTurnId, retry) ||
            preContextDeveloperMessage(line, currentTurnId, retry) ||
            hostInstructionMessage(line, currentTurnId, ['environments.environment_context'], true, false) ||
            hostInstructionMessage(line, currentTurnId, ['agents_md.instructions'], true, false) ||
            hostInstructionMessage(line, currentTurnId, ['host_skills.instructions'], true, false))) {
          fail();
        }
      } else if (line.type === 'compacted') {
        turnModelDelta = adoptedPreContextCompaction(rows, index, current, {
          turn: currentTurnId, previousContext: prevTurnContext, settings: turnPreSettings, usage: previousUsage,
          permissionsHash: effectivePermissionsHash});
        if (!turnModelDelta) fail();
      } else if (line.type === 'token_usage_record') {
        const expectedModel = turnPreSettings?.model ?? activeSettings?.model ?? prevTurnContext.model;
        if (started !== completed + 1 || !nativeExecutionRecord(line, current, currentTurnId, currentTurnId, expectedModel)) fail();
      } else {
        fail();
      }
    } else if (line.type === 'token_usage_record') {
      const row = rows[index];
      const contentEnd = row.offset + row.bytes.length;
      const newlineLength = row.newlineLength ?? (bytes[contentEnd - readFrom] === 13 ? 2 : 1);
      latestUsage = nativeRootUsage(line, current, currentTurnId, turnContext.model)
        ? {payload, locator: {offset: row.offset, endOffset: contentEnd + newlineLength, sha256: sha256(row.bytes)}} : null;
    } else if (line.type === 'event_msg' && payload?.type === 'thread_settings_applied') {
      const applied = validateSettingsApplied(line, payload, currentTurnId);
      if (applied.model !== turnContext.model) fail();
      if (applied.reasoning_effort !== turnContext.effort) {
        if (payload.turn_id != null || !pendingPersistentSettings(currentSettings, applied)) fail();
        pendingEffort = sha(applied);
      } else if (pendingEffort) fail();
    } else if (line.type === 'world_state' && payload?.full === true) {
      validateWorldState(validateFullWorldState(line, payload), turnContext);
    } else if (line.type === 'response_item' && hasHooksAdditionalContext(line) &&
        !isSessionInputHook(line, current.sessionId) &&
        !isValidNonReceiptHostHook(line, currentTurnId, current.sessionId)) {
      fail();
    }
  }
  recover?.();
  if (pendingEffort && !openPage) fail();
  if (!firstContext || firstContextIndex < rowStart || started !== turns.length || completed !== (openPage ? turns.length : turns.length - 1) ||
      (openPage ? turnContext !== null : turnContext === null)) fail();
  const first = {...current, turnId: turns[0], model: firstContext.model};
  const headSha256 = sha256(head.bytes);
  const sourceRef = snapshot.sourceRef;
  const parts = openPage ? [...(window ? [{offset: from, endOffset: readFrom, sha256: window.sha256}] : []),
    {offset: readFrom, endOffset: partial ? nextOffset : span.end, sha256: await sha256Yielding(bytes, recover)}] : null;
  // Host call identity belongs to the current page.
  const evidence = await scanNativeInputsYielding(recover, rows, bytes, from, first,
    {anchorHash: entries[0]?.promptSha256 ?? null, captured: entries, collectSignals: true,
      adoptedReceipts: entries, adoptedStartIndex: entries[0]?.turnId === turns[0] ? null : firstContextIndex, yieldEvery: 512,
      adoptedResumeStarts, adoptedHostFrames, closedParts: window ? parts : null,
      ...(effectivePermissionsHash ? {expectedPermissionsHash: effectivePermissionsHash} : {}),
      ...(openPage ? {} : {host})}, identity, headSha256, sourceRef);
  // Only the stepwise reader can expose the original parts for review.
  // A paired image in the active root needs that same explicit review.
  const images = segment && evidence.state === 'observed' && !evidence.pendingInputs.length &&
    evidence.enrichments.length && evidence.enrichments.every(record =>
      record.captured && record.supported &&
      record.parts.some(part => part.type === 'image')) ? evidence.enrichments : [];
  if ((!evidence.latestNativeInputsComplete && !images.length) || evidence.records.length !== entries.length) {
    throw new Error(evidence.reason || 'native-adopted-successor-inputs-incomplete');
  }
  const indices = new Map(rows.map((row, index) => [row.offset, index]));
  const media = images.length ? {cursor: evidence.cursor, records: images.map(record =>
    ({...record, byteLength: rows[indices.get(record.recordOffset)].bytes.length}))} : null;
  const pairedCompletions = new Set(), pairedHooks = new Set();
  const witnesses = [];
  for (let index = 0; index < evidence.records.length; index++) {
    if (recover && (index & 63) === 0) {
      recover();
      if (index > 0) {
        await nextFrame();
        recover();
      }
    }
    const row = evidence.records[index], receipt = entries[index], rowAt = indices.get(row.recordOffset);
    const binding = {...current, turnId: receipt.turnId};
    const witness = recentCapturedInput(rows.slice(rowAt, rowAt + 3), binding,
      {recentReceipt: receipt, media: images.includes(row)}, recentReceiptMarker(binding, receipt), sourceRef);
    if (!witness) fail();
    pairedCompletions.add(rowAt + 1);
    pairedHooks.add(rowAt + 2);
    witnesses.push(witness);
  }
  if (userCompletions.length !== pairedCompletions.size ||
      userCompletions.some(index => !pairedCompletions.has(index)) ||
      sessionHooks.length !== pairedHooks.size ||
      sessionHooks.some(index => !pairedHooks.has(index))) fail();
  const latest = witnesses.at(-1), hookIndex = entries.length ? indices.get(evidence.records.at(-1).recordOffset) + 2 : rows.length - 1;
  if (partial) {
    const closing = evidence.adoptedBoundary;
    if (!closing?.at || !closing.mode || !closing.context) fail();
    if (!snapshot.sourceUnchanged(identity)) throw new Error('native-input-evidence-changed');
    recover?.();
    return {partial: true, nextOffset, nextOrdinal: startOrdinal + rows.length, headerAt,
      boundary: {...closing, closedTurn: closing.closedTurn ?? lastClosedTurnId,
        ...(pendingEffort ? {pendingEffort} : {}),
        overloaded: closing.overloaded ?? lastClosedOverloaded,
        ...(lastClosedInterrupted ? {interruption: {offset: rows.at(-1).offset, sha256: sha256(rows.at(-1).bytes)}} : {}),
        ...(usageLocator ? {previousUsage: usageLocator} : {}),
        permissionsHash: closing.permissionsHash ?? effectivePermissionsHash},
      segments: [...priorSegments, ...parts],
      inputCount: witnesses.length, firstInput: witnesses[0] ?? null, latestInput: latest ?? null,
      consumedReceipts: entries.length, rest: remaining, turns, rowsCount: rows.length,
      terminatedTurns: evidence.adoptedTerminations || [], media};
  }
  if (span) {
    // Hash the full retained portion of each intermediate page.
    const closing = evidence.adoptedBoundary;
    if (!closing?.at || !closing.mode || !closing.context || entries.length && hookIndex >= rows.length) fail();
    const prefixSha256 = priorSegments.length || window ? sha([...priorSegments, ...parts]) : parts[0].sha256;
    const verifyPage = () => {
      if (!snapshot.sourceUnchanged(identity)) throw new Error('native-input-evidence-changed');
    };
    verifyPage();
    recover?.();
    return {page: {sourceId: evidence.cursor.sourceId, headSha256, endOffset: span.end, endOrdinal: span.endOrdinal,
        prefixSha256, inputCount: witnesses.length, firstInput: witnesses[0] ?? null, latestInput: latest ?? null},
      boundary: {...closing, closedTurn: closing.closedTurn ?? lastClosedTurnId,
        ...(pendingEffort ? {pendingEffort} : {}),
        overloaded: closing.overloaded ?? lastClosedOverloaded,
        ...(turnPreSettings ? {at: preAt, context: turnPreContext, settings: turnPreSettings, previousPersistentModel} : {}),
        permissionsHash: closing.permissionsHash ?? effectivePermissionsHash},
      terminatedTurns: evidence.adoptedTerminations || [],
      discarded, rest: remaining, turns, verify: verifyPage, media};
  }
  const endOffset = rows[hookIndex + 1]?.offset ?? (from + bytes.length);
  // Ordinary tool output after the Hook does not change the review digest.
  const partHash = await sha256Yielding(bytes.subarray(0, endOffset - from), recover);
  const seal = segment ? {nextOrdinal: startOrdinal + rows.length, rowCount: priorRows + rows.length,
    lastAt: preAt, segments: [...priorSegments,
    {offset: from, endOffset: from + bytes.length,
      sha256: endOffset === from + bytes.length ? partHash : await sha256Yielding(bytes, recover)}]} : null;
  const prefix = {sourceId: evidence.cursor.sourceId, headSha256, endOffset,
    prefixSha256: priorSegments.length ? sha([...priorSegments, {offset: from, endOffset, sha256: partHash}]) : partHash,
    laterSignalsSha256: sha(evidence.signals.filter(([offset]) => offset >= endOffset))};
  const currentEntries = entries.filter(entry => entry.turnId === current.turnId);
  if (!currentEntries.length) fail();
  const root = await scanNativeInputsYielding(recover, rows, bytes, from, current,
    {anchorHash: currentEntries[0].promptSha256, captured: currentEntries, host, yieldEvery: 512,
      coverage: images.filter(record => record.turnId === current.turnId)},
    identity, headSha256, sourceRef);
  if (!root.latestNativeInputsComplete || root.records.length !== currentEntries.length ||
      root.records.at(-1).recordSha256 !== latest.recordSha256) fail();
  const verify = () => {
    if (!snapshot.sourceUnchanged(identity)) throw new Error('native-input-evidence-changed');
  };
  verify();
  recover?.();
  return {prefix, discardedInput, firstInput: witnesses[0], latestInput: latest,
    terminatedTurns: evidence.adoptedTerminations || [],
    successorInputCount: witnesses.length, cursor: root.cursor, turns, verify, media, seal};
}

// Follow exact predecessor cuts across physical rollout pages.
function rolloutPageDay(file) {
  const name = ROLLOUT_NAME.exec(path.basename(file));
  if (!name) return null;
  const [year, month, day] = [name[1], name[2], name[3]].map(Number), value = Date.UTC(year, month - 1, day);
  const date = new Date(value);
  // Reject calendar dates normalized by Date.UTC.
  return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day ? value : null;
}

// Build one bounded date-directory index for the chain.
async function rolloutPageIndex(previous, current, recover = null) {
  recover?.();
  const root = ROLLOUT_NAME.exec(path.basename(current.transcriptPath))?.[4]?.toLowerCase();
  const from = rolloutPageDay(previous.transcriptPath), to = rolloutPageDay(current.transcriptPath);
  if (!root || from === null || to === null || to < from) throw new Error('native-adopted-chain-invalid');
  if ((to - from) / 86400000 >= MAX_ROLLOUT_DATE_SPAN) throw new Error('native-adopted-chain-limit-exceeded');
  const sessionsRoot = realPath(defaultSessionsRoot());
  const index = new Map();
  let scanned = 0;
  for (let day = from; day <= to; day += 86400000) {
    recover?.();
    const date = new Date(day);
    const parts = [String(date.getUTCFullYear()).padStart(4, '0'), String(date.getUTCMonth() + 1).padStart(2, '0'),
      String(date.getUTCDate()).padStart(2, '0')];
    const directory = path.join(sessionsRoot, ...parts);
    let handle;
    try { handle = fs.opendirSync(directory); } catch (_) { continue; }
    try {
      for (let entry = handle.readSync(); entry; entry = handle.readSync()) {
        if (++scanned > MAX_ROLLOUT_DIRECTORY_ENTRIES) throw new Error('native-adopted-chain-limit-exceeded');
        const match = ROLLOUT_NAME.exec(entry.name);
        if (match && match[1] === parts[0] && match[2] === parts[1] && match[3] === parts[2] &&
            match[4].toLowerCase() === root) {
          const key = (match[5] || match[4]).toLowerCase();
          // Null marks an ambiguous thread.
          index.set(key, index.has(key) ? null : path.join(directory, entry.name));
        }
        if (recover && (scanned & 255) === 0) {
          recover();
          await nextFrame();
          recover();
        }
      }
    } finally { handle.closeSync(); }
  }
  recover?.();
  return index;
}

function locateRolloutPage(index, threadId) {
  const found = index.get(threadId);
  if (found === undefined) throw new Error('native-adopted-page-missing');
  if (found === null) throw new Error('native-adopted-page-ambiguous');
  return found;
}

async function rolloutPageChain(previous, current, next, head, parent, scan, stepwise = false) {
  const linked = (header, base) => header?.type === 'session_meta' && header.payload?.history_mode === 'paginated' &&
    base && typeof base === 'object' && text(base.thread_id) && integer(base.end_ordinal_exclusive) &&
    header.ordinal === base.end_ordinal_exclusive && integer(base.end_byte_offset);
  const previousThread = parent[5] || parent[4];
  const seen = new Set([`${next.identity.dev}:${next.identity.ino}`]);
  const pages = [];
  let index = null;
  let child = {header: head, base: head.payload?.history_base};
  for (;;) {
    if (pages.length) scan.recover?.();
    if (!linked(child.header, child.base)) throw new Error('native-input-evidence-changed');
    if (child.base.thread_id.toLowerCase() === previousThread.toLowerCase()) {
      const cursor = scan.retainedCursor;
      if (child.base.end_byte_offset < cursor.endOffset) throw new Error('native-input-evidence-changed');
      if (!stepwise && child.base.end_byte_offset - cursor.anchorOffset > MAX_LONG_BYTES) {
        const {oldSnap} = readOldSnapshotHead(previous, next, pages, child.base, cursor, scan.originOpening);
        verifySnapshotsUnchanged(oldSnap, next, pages);
        throw new Error('native-adopted-parent-step-required');
      }
      break;
    }
    if (pages.length + 1 >= MAX_ROLLOUT_PAGES) throw new Error('native-adopted-chain-limit-exceeded');
    index ??= await rolloutPageIndex(previous, current, scan.recover);
    const file = locateRolloutPage(index, child.base.thread_id.toLowerCase());
    const snapshot = {};
    const read = readNativeTranscript({...current, transcriptPath: file},
      {now: Date.now(), maxAgeMs: 1, pageSnapshot: true}, snapshot);
    if (!read?.pageSnapshot) throw new Error(typeof read?.reason === 'string' ? read.reason : 'native-input-evidence-changed');
    const key = `${snapshot.identity.dev}:${snapshot.identity.ino}`;
    if (seen.has(key)) throw new Error('native-adopted-chain-invalid');
    seen.add(key);
    const first = completeLines(snapshot.head, 0, false)[0];
    const header = first && parseRow(first), base = header?.payload?.history_base;
    if (!first || !linked(header, base) || child.base.end_ordinal_exclusive <= header.ordinal ||
        child.base.end_byte_offset <= first.bytes.length || child.base.end_byte_offset > snapshot.size) {
      throw new Error('native-adopted-chain-invalid');
    }
    pages.unshift({snapshot, header, base, headSha256: sha256(first.bytes),
      cut: {end: child.base.end_byte_offset, endOrdinal: child.base.end_ordinal_exclusive}});
    child = {header, base};
    if (scan.recover) {
      scan.recover();
      await nextFrame();
      scan.recover();
    }
  }
  if (!stepwise && pages.length) {
    checkUncachedChainBounds(pages, next, scan);
  }
  return pages;
}

function checkUncachedChainBounds(pages, next, scan) {
  if (!pages.length) return;
  if (pages.some(p => p.cut.end > MAX_LONG_BYTES)) throw new Error('native-adopted-chain-limit-exceeded');
  const retained = pages[0].base.end_byte_offset - scan.retainedCursor.anchorOffset;
  const total = retained + next.size + pages.reduce((sum, page) =>
    sum + page.cut.end + Math.min(page.snapshot.size - page.cut.end, TAIL_BYTES), 0);
  if (total > MAX_ROLLOUT_CHAIN_BYTES) throw new Error('native-adopted-chain-limit-exceeded');
}

// Look for the recent receipt from the current page's tail.
async function locateRecentReceiptYielding(current, scan, snapshot, hint) {
  if (!scan.recentReceipt || !currentHost(current, {currentHost: scan.host}).host) return null;
  const page = readNativeTranscript(current, {now: Date.now(), maxAgeMs: 1, pageSnapshot: true}, snapshot);
  if (!page?.pageSnapshot) return null;
  const marker = recentReceiptMarker(current, scan.recentReceipt);
  const fd = fs.openSync(snapshot.transcriptPath, 'r');
  let found = null;
  try {
    const fdIdentity = statIdentity(fs.fstatSync(fd, {bigint: true}));
    if (canonical(fdIdentity) !== canonical(snapshot.identity)) return null;
    const size = snapshot.size;
    const floor = Math.max(0, size - MAX_LONG_BYTES);
    // A previous step can point at one occurrence. Read its three original
    // records again, including the leading line break. No surrounding input,
    // permission or completion can be inferred from the locator.
    const ref = hint?.sourceRef, prefix = snapshot.sourceRef + '#byte=';
    const offset = typeof ref === 'string' && ref.startsWith(prefix) ? Number(ref.slice(prefix.length)) : NaN;
    if (Number.isSafeInteger(offset) && offset > 0 && offset < size - TAIL_BYTES &&
        hint.receiptEpoch === scan.recentReceipt.epoch && hint.turnId === current.turnId) {
      const bytes = await readSliceYielding(fd, offset - 1, HEAD_BYTES, scan.recover);
      if (bytes[0] === 10) {
        const rows = completeLines(bytes, offset - 1, true).slice(0, 3);
        const actual = recentCapturedInput(rows, current, scan, marker, snapshot.sourceRef);
        if (actual && canonical(actual) === canonical(hint)) found = actual;
      }
    }
    let next;
    for (let end = size; !found && end > floor;) {
      if (end < size) scan.recover?.();
      const start = Math.max(floor, end - TAIL_BYTES);
      const count = end - start;
      chargeRead(count);
      const block = Buffer.alloc(count);
      if (fs.readSync(fd, block, 0, count, start) !== count) throw new Error('transcript-short-read');
      const bytes = next ? Buffer.concat([block, next]) : block;
      if (bytes.includes(scan.recentReceipt.epoch)) {
        found = recentCapturedInput(completeLines(bytes, start, start > 0), current, scan, marker, snapshot.sourceRef);
        if (found) break;
      }
      let newline = -1;
      for (let i = 0; i < 3; i++) {
        newline = bytes.indexOf(10, newline + 1);
        if (newline < 0) break;
      }
      next = newline < 0 ? bytes : bytes.subarray(0, newline + 1);
      end = start;
      if (end > floor) {
        scan.recover?.();
        await nextFrame();
        scan.recover?.();
      }
    }
    if (canonical(statIdentity(fs.fstatSync(fd, {bigint: true}))) !== canonical(snapshot.identity)) return null;
  } finally { fs.closeSync(fd); }
  if (!snapshot.sourceUnchanged()) return null;
  return found;
}

// Locate old input components and optional review material. Reading either
// segment establishes neither an effect disposition nor release authority.
function readNativeRolloutAncestor(...args) {
  return ioMeter.run({used: 0, limit: Infinity}, () => readNativeRolloutAncestorMetered(...args));
}

function verifySnapshotsUnchanged(oldSnap, next, pages) {
  if (!oldSnap.sourceUnchanged(oldSnap.identity) || !next.sourceUnchanged(next.identity) ||
      pages.some(p => !p.snapshot.sourceUnchanged(p.snapshot.identity))) {
    throw new Error('native-input-evidence-changed');
  }
}

function readOldSnapshotHead(previous, next, pages, base, cursor, opening) {
  const oldSnap = {};
  const oldHeadRead = readNativeTranscript(previous, {now: Date.now(), maxAgeMs: 1, pageSnapshot: true,
    pageOpening: opening, anchor: cursor.anchorOffset}, oldSnap);
  const oldFirst = oldHeadRead?.pageSnapshot ? completeLines(oldSnap.head, 0, false)[0] : null;
  const oldHead = oldFirst ? parseRow(oldFirst) : null;
  const ok = Boolean(oldHeadRead?.pageSnapshot && oldHead?.payload?.history_mode === 'paginated' &&
    base.end_ordinal_exclusive > oldHead.ordinal && base.end_byte_offset <= oldSnap.size &&
    ![next, ...pages.map(p => p.snapshot)].some(s => oldSnap.identity.dev === s.identity.dev && oldSnap.identity.ino === s.identity.ino));
  if (!ok || cursor.headSha256 !== sha256(oldFirst.bytes) ||
      cursor.sourceId !== `${oldSnap.identity.dev}:${oldSnap.identity.ino}`) throw new Error('native-input-evidence-changed');
  return {oldSnap, oldHeadSha: cursor.headSha256};
}

function adoptedHostHash({threadId, turnId, model, hostVersion}) {
  // Reuse completed evidence only under the same input-classification rules.
  return sha({threadId, turnId, model, hostVersion, policyVersion: 15});
}

function cachedBaseMatches(cached, oldSnap, oldHeadSha, base, scan, receiptsHash, hostHash) {
  return Boolean(cached && !cached.receiptLocatedOnly && validAdoptedProofShape(cached) &&
    (!cached.complete || cached.hops.at(-1)?.seal?.rowCount > 0) &&
    cached.stateHash === scan.stateHash && cached.receiptsHash === receiptsHash &&
    cached.hostHash === hostHash && cached.anchorHash === scan.anchorHash &&
    canonical(cached.retainedCursor) === canonical(scan.retainedCursor) &&
    samePath(cached.parent.transcriptPath, oldSnap.transcriptPath) &&
    cached.parent.headSha256 === oldHeadSha &&
    canonical(cached.parent.identity) === canonical(oldSnap.identity) &&
    cached.parent.cutEnd === base.end_byte_offset && cached.parent.cutOrdinal === base.end_ordinal_exclusive);
}

async function initAdoptedChain(previous, current, scan, nextScan, stepwise, hint) {
  const next = {}, nextWitness = await locateRecentReceiptYielding(current, {...nextScan, media: stepwise, recover: scan.recover}, next, hint);
  if (!nextWitness) throw new Error('native-input-evidence-changed');
  const first = completeLines(next.head, 0, false)[0], head = parseRow(first);
  const parentMatch = ROLLOUT_NAME.exec(path.basename(previous.transcriptPath));
  if (!parentMatch) throw new Error('native-input-evidence-changed');
  const pages = await rolloutPageChain(previous, current, next, head, parentMatch, scan, stepwise);
  const base = pages.length ? pages[0].base : head.payload.history_base, nextHeadSha = sha256(first.bytes);
  next.sourceRef = nextWitness.sourceRef.split('#byte=')[0];
  return {next, nextWitness, head, pages, base, nextHeadSha,
    successorSource: {sourceId: `${next.identity.dev}:${next.identity.ino}`, headSha256: nextHeadSha}};
}

async function readAdoptedMediaPart(snapshot, binding, frame, selected, recover) {
  const record = frame.records.find(item => item.recordOffset === selected.recordOffset &&
    item.recordSha256 === selected.recordSha256);
  const descriptor = record?.parts.find(part => part.partIndex === selected.partIndex);
  if (!descriptor) throw new Error('native-source-record-unavailable');
  const fd = fs.openSync(snapshot.transcriptPath, 'r');
  try {
    const identity = statIdentity(fs.fstatSync(fd, {bigint: true}));
    if (!snapshot.sourceUnchanged(identity)) throw new Error('native-input-evidence-changed');
    const bytes = await readSliceYielding(fd, record.recordOffset, record.byteLength, recover);
    const row = parseRow({offset: record.recordOffset, bytes});
    if (sha256(bytes) !== record.recordSha256 || row?.payload?.role !== 'user' ||
        !snapshot.sourceUnchanged(statIdentity(fs.fstatSync(fd, {bigint: true})))) {
      throw new Error('native-input-evidence-changed');
    }
    const parts = contentEvidence(row.payload, {...binding, turnId: record.turnId}, record.promptSha256);
    if (!parts.supported || canonical(parts.parts) !== canonical(record.parts)) {
      throw new Error('native-input-evidence-changed');
    }
    return sourcePart(row.payload, record, descriptor);
  } finally { fs.closeSync(fd); }
}

async function readNativeRolloutAncestorMetered(previous, current, scan, nextScan, publish) {
  const read = (binding, inputScan, snapshot) =>
    readNativeTranscript(binding, {now: Date.now(), maxAgeMs: 1, inputScan}, snapshot);
  const cached = scan.adoptedProof;
  const validCache = cached?.complete && validAdoptedProofShape(cached) && scan.adoptedReceipts && scan.stateHash;
  const historicalMedia = validCache && scan.expectedCursor ? cached.hops.flatMap((hop, index) =>
    (hop.media || []).map(frame => ({index, frame}))).find(({frame}) =>
      canonical(frame.cursor) === canonical(scan.expectedCursor)) : null;
  const parentMedia = validCache && scan.expectedCursor && cached.parent.segments &&
    canonical(cached.parent.ancestorSummary.cursor) === canonical(scan.expectedCursor);
  if (validCache && cached.parent.segments && scan.expectedCursor && !historicalMedia && !parentMedia) {
    throw new Error('native-input-evidence-changed');
  }
  const allowCache = Boolean(validCache && (historicalMedia || parentMedia || !scan.readPart && !scan.expectedCursor));
  const {next, nextWitness, pages, base, nextHeadSha, successorSource} =
    await initAdoptedChain(previous, current, scan, nextScan, allowCache, allowCache && cached.recentCapturedInput);
  if (allowCache) {
    const {oldSnap, oldHeadSha} = readOldSnapshotHead(previous, next, pages, base, scan.retainedCursor, scan.originOpening);
    const specs = [...pages.map(p => ({snapshot: p.snapshot, headSha256: p.headSha256, cut: p.cut})),
      {snapshot: next, headSha256: nextHeadSha, cut: null}];
    if (cachedBaseMatches(cached, oldSnap, oldHeadSha, base, scan, sha(scan.adoptedReceipts), adoptedHostHash(nextScan.host)) &&
        canonical(cached.recentCapturedInput) === canonical(nextWitness) && cached.hops.length === specs.length &&
        specs.slice(0, -1).every((spec, i) => pageSnapshotMatches(spec, cached.hops[i])) &&
        (pageSnapshotMatches(specs.at(-1), cached.hops.at(-1)) ||
          (historicalMedia || parentMedia ? livePageGrew(specs.at(-1), cached.hops.at(-1))
            : await verifyLivePageGrowth(specs.at(-1), cached.hops.at(-1), current, scan.recover)))) {
      const a = cached.parent.ancestorSummary;
      const evidence = {sourceRef: a.sourceRef, cursor: a.cursor, records: {length: a.recordCount},
        pendingInputs: {length: a.pendingCount}, controls: a.controls, enrichments: a.media};
      if (historicalMedia) {
        const {index, frame} = historicalMedia;
        evidence.adoptedMedia = frame.records;
        if (scan.readPart) {
          evidence.selectedPart = await readAdoptedMediaPart(specs[index].snapshot, current, frame, scan.readPart, scan.recover);
        }
      } else if (parentMedia && scan.readPart) {
        evidence.selectedPart = await readAdoptedMediaPart(oldSnap, previous, {records: a.media}, scan.readPart, scan.recover);
      }
      const verifyCached = () => verifySnapshotsUnchanged(oldSnap, next, pages);
      verifyCached();
      return ioMeter.exit(() => publish(evidence, verifyCached, nextWitness, successorSource, cached.review, undefined));
    }
    if (base.end_byte_offset - scan.retainedCursor.anchorOffset > MAX_LONG_BYTES) {
      verifySnapshotsUnchanged(oldSnap, next, pages);
      throw new Error('native-adopted-parent-step-required');
    }
    checkUncachedChainBounds(pages, next, scan);
  }
  // Account for receipt lookup and page header I/O before bounded full verification.
  if (pages.length) {
    const meter = ioMeter.getStore();
    meter.limit = MAX_ROLLOUT_CHAIN_BYTES;
    if (meter.used > meter.limit) throw new Error('native-adopted-chain-limit-exceeded');
  }
  const old = {};
  const proof = read(previous, {...scan, rolloutEnd: base.end_byte_offset,
    adoptedAncestor: {endOrdinalExclusive: base.end_ordinal_exclusive}}, old);
  if (!proof.verify) throw new Error(proof.reason);
  const oldHead = parseRow(completeLines(old.head, 0, false)[0]);
  if (oldHead?.payload?.history_mode !== 'paginated' ||
      [next, ...pages.map(page => page.snapshot)].some(snap =>
        old.identity.dev === snap.identity.dev && old.identity.ino === snap.identity.ino)) throw new Error('native-input-evidence-changed');
  return proof.verify(async (evidence, verifyPrefix) => {
    let review, reviewUnavailable;
    if (scan.adoptedReceipts && !scan.expectedCursor && !scan.readPart) {
      try {
        review = {...await reviewAdoptedRollout(previous, current, next, evidence, old.discarded, scan.adoptedReceipts, nextScan.host, pages, scan.recover),
          discardedSha256: sha256(old.discarded)};
      } catch (error) {
        // Cancelled and over-budget reads stop this review.
        if (/^(?:native-input-recovery-(?:cancelled|expired)|native-adopted-chain-limit-exceeded)$/.test(error.message)) throw error;
        reviewUnavailable = /^native-(?:adopted|input)-[a-z-]+$/.test(error.message)
          ? error.message : 'native-adopted-review-unavailable';
      }
    }
    const meter = ioMeter.getStore();
    // Share the meter through commit verification.
    return ioMeter.exit(() => publish(evidence, () => ioMeter.run(meter, () => {
      verifyPrefix();
      if (review) review.verify();
      else if (!next.sourceUnchanged()) {
        const after = {}, witness = read(current, {...nextScan, recentOnly: true}, after).recentCapturedInput;
        if (!witness || canonical(witness) !== canonical(nextWitness) || !after.head.equals(next.head) ||
            ['dev', 'ino', 'mode'].some(key => next.identity[key] !== after.identity[key])) throw new Error('native-input-evidence-changed');
      }
    }), nextWitness, successorSource, review, reviewUnavailable));
  });
}

function advanceAdoptedChainProof(...args) {
  return ioMeter.run({used: 0, limit: MAX_LONG_BYTES}, () => advanceAdoptedChainProofMetered(...args));
}

// The first window must cover the entire saved prefix, even if it contains
// earlier closures. Look ahead only until a complete turn fits the step.
async function parentWindow(snapshot, base, scan, prior) {
  const {recover, retainedCursor: sealed} = scan, meter = ioMeter.getStore();
  const from = prior?.ancestorSummary.cursor.endOffset ?? sealed.anchorOffset;
  const limit = base.end_byte_offset, tail = snapshot.size - limit;
  if (tail > TAIL_BYTES) throw new Error('native-adopted-parent-inputs-incomplete');
  const remaining = meter.limit - meter.used;
  const capacity = Math.min(limit - from, remaining - (limit - from <= remaining ? tail : 0));
  if (capacity <= 0 || from + capacity < sealed.endOffset) throw new Error('native-adopted-parent-range-exceeded');
  const bytes = Buffer.alloc(capacity), rows = [];
  let loaded = 0, parsed = 0, cut = 0, count = 0, discarded = null, abortCut = null;
  const fd = fs.openSync(snapshot.transcriptPath, 'r');
  const check = () => {
    if (canonical(statIdentity(fs.fstatSync(fd, {bigint: true}))) !== canonical(snapshot.identity) ||
        !snapshot.sourceUnchanged()) throw new Error('native-input-evidence-changed');
  };
  try {
    check();
    while (loaded < capacity) {
      const length = Math.min(TAIL_BYTES, capacity - loaded);
      const chunk = await readSliceYielding(fd, from + loaded, length, recover,
        MAX_ADOPTED_PAGE_ROWS - (prior?.rowsCount ?? 0) - rows.length, bytes.subarray(loaded, loaded + length),
        'native-adopted-parent-row-limit-exceeded');
      const newline = chunk.lastIndexOf(10);
      if (newline >= 0) {
        const end = loaded + newline + 1;
        for (const row of await completeLinesYielding(bytes.subarray(parsed, end), from + parsed, false, recover)) {
          if (row.bytes.length > MAX_TAIL_BYTES) throw new Error('native-input-recovery-record-too-large');
          rows.push(row);
          // Keep a resume with its interruption. Look ahead only to locate a
          // possible cut. The next segment must verify the full new root.
          if (abortCut) {
            const next = parseRow(row), event = next?.type === 'event_msg' && next.payload?.type;
            if (event !== 'thread_settings_applied') {
              const trigger = rows.length === abortCut.count + 1 ? 'queue' : 'composer';
              if (event === 'task_started' && next.payload.turn_attribution?.turn_trigger === trigger) {
                cut = abortCut.cut; count = abortCut.count;
              }
              abortCut = null;
            }
          }
          if (!row.bytes.includes('task_complete') && !row.bytes.includes('turn_aborted')) continue;
          const line = parseRow(row);
          if (line?.type !== 'event_msg' || !['task_complete', 'turn_aborted'].includes(line.payload?.type)) continue;
          const stop = row.offset - from + row.bytes.length;
          const after = stop + (bytes[stop] === 13 ? 2 : 1);
          if (from + after < sealed.endOffset) continue;
          const kinds = line.payload.type === 'turn_aborted' && rows.length > 1 &&
            parseRow(rows.at(-2))?.payload?.internal_chat_message_metadata_passthrough?.content_item_kinds;
          if (Array.isArray(kinds) && kinds.includes('generic.turn_aborted')) {
            abortCut = {cut: after, count: rows.length};
          } else { cut = after; count = rows.length; }
        }
        parsed = end;
      }
      loaded += chunk.length;
      if (loaded - parsed > MAX_TAIL_BYTES) throw new Error('native-input-recovery-record-too-large');
      if (cut && !abortCut && loaded >= MAX_STEP_BYTES) break;
    }
    if (from + loaded === limit) {
      if (parsed !== loaded) throw new Error('native-input-evidence-changed');
      cut = loaded; count = rows.length;
      discarded = await readSliceYielding(fd, limit, tail, recover);
    }
    check();
  } finally { fs.closeSync(fd); }
  if (!cut || !count) throw new Error('native-adopted-parent-range-exceeded');
  rows.length = count;
  const endOffset = from + cut, last = parseRow(rows.at(-1));
  if (!integer(last?.ordinal) || (discarded ? last.ordinal + 1 !== base.end_ordinal_exclusive
      : last.ordinal + 1 >= base.end_ordinal_exclusive)) throw new Error('native-input-evidence-changed');
  const hashes = new Map();
  if (!prior) hashes.set(sealed.endOffset, await sha256Yielding(bytes.subarray(0, sealed.endOffset - from), recover));
  if (!hashes.has(endOffset)) hashes.set(endOffset, await sha256Yielding(bytes.subarray(0, cut), recover));
  return {rows, from, endOffset, endOrdinal: last.ordinal + 1, discarded, hashAt: end => hashes.get(end)};
}

function parentControls(evidence) {
  return evidence.controls.filter(i => i.type === 'host-interruption' || i.messageSourceRef || i.permissionDirectoryDisposition ||
    i.controlDisposition === 'host-approved-prefix-directory-requires-review');
}

function parentMediaRecords(evidence) {
  return evidence.enrichments.filter(i => i.captured && i.supported && i.parts.some(p => p.type === 'image'));
}

async function advanceParent(previous, snapshot, headSha256, base, scan, prior) {
  const {rows, from, endOffset, endOrdinal, discarded, hashAt} = await parentWindow(snapshot, base, scan, prior);
  const {transcriptPath, identity, sourceRef} = snapshot, sealed = scan.retainedCursor;
  const receipts = scan.adoptedReceipts.slice(prior?.restFrom ?? 0);
  const evidence = await scanNativeInputsYielding(scan.recover, null, {length: endOffset - from}, from, previous,
    {...scan, captured: receipts, yieldEvery: 256,
      coverage: discarded ? scan.coverage : scan.coverage?.filter(row => row.recordOffset < endOffset),
      adoptedAncestor: {endOrdinalExclusive: endOrdinal, segmented: true, partial: !discarded}},
    identity, headSha256, sourceRef, {rows: () => rows, hashAt, parent: prior,
      ...(!prior && snapshot.openingRows ? {openingRows: () => snapshot.openingRows} : {})});
  if (evidence.state !== 'observed') throw new Error(evidence.reason);
  const {records, boundary} = validateAdoptedParentReceipts(evidence, discarded, receipts, !discarded);
  if (!discarded && boundary.ordinal !== endOrdinal - 1) throw new Error('native-adopted-parent-inputs-incomplete');
  const segments = [...(prior?.segments ?? []), {offset: from, endOffset, endOrdinal, rows: rows.length,
    inputs: records.length, sha256: hashAt(endOffset), signalsSha256: evidence.cursor.signalsSha256}];
  const summary = prior?.ancestorSummary, restFrom = (prior?.restFrom ?? 0) + records.length;
  const signalCount = (prior?.signalCount ?? 0) + evidence.signalCount;
  const controlCount = (prior?.controlCount ?? 0) + evidence.controls.length;
  if (signalCount > MAX_INPUT_SIGNALS || controlCount > MAX_INPUT_CONTROLS) throw new Error('native-input-recovery-range-exceeded');
  const media = parentMediaRecords(evidence)
    .map(i => ({...i, byteLength: rows[i.physicalOrderWithinAnchor].bytes.length,
      physicalOrderWithinAnchor: (prior?.rowsCount ?? 0) + i.physicalOrderWithinAnchor}));
  const parent = {transcriptPath, identity, headSha256, sourceRef, cutEnd: base.end_byte_offset,
    cutOrdinal: base.end_ordinal_exclusive, segments, rowsCount: (prior?.rowsCount ?? 0) + rows.length,
    ...(discarded ? {discardedSha256: sha256(discarded),
      tailOut: tailDescriptor(transcriptPath, identity, endOffset, discarded)} : {}),
    seenTurns: evidence.adoptedTurns, boundary, restFrom, signalCount, controlCount,
    adoptedTerminations: [...(prior?.adoptedTerminations ?? []), ...(evidence.adoptedTerminations ?? [])],
    ancestorSummary: {sourceRef, cursor: parentCursor(sealed, segments), recordCount: restFrom, pendingCount: 0,
      controls: [...(summary?.controls ?? []), ...parentControls(evidence)], media: [...(summary?.media ?? []), ...media]}};
  return {...parent, parentSha256: sha(parent)};
}

async function advanceAdoptedChainProofMetered(previous, current, scan, nextScan, cachedProof, publish) {
  const meter = ioMeter.getStore();
  const read = (binding, inputScan, snapshot) => readNativeTranscript(binding, {now: Date.now(), maxAgeMs: 1, inputScan}, snapshot);
  const {next, nextWitness, head, pages, base: base0, nextHeadSha, successorSource} =
    await initAdoptedChain(previous, current, scan, nextScan, true, cachedProof?.recentCapturedInput);
  const {oldSnap, oldHeadSha} = readOldSnapshotHead(previous, next, pages, base0, scan.retainedCursor, scan.originOpening);
  const chainSpecs = [...pages.map(p => ({snapshot: p.snapshot, headSha256: p.headSha256, base: p.base, cut: p.cut, final: false})),
    {snapshot: next, headSha256: nextHeadSha, base: head.payload.history_base, cut: null, final: true}];
  const receiptsHash = sha(scan.adoptedReceipts), hostHash = adoptedHostHash(nextScan.host);
  let parentInfo, verifiedHops = [], partialState = null, madeProgress = false, cachedWindow, nextWindow;
  if (cachedBaseMatches(cachedProof, oldSnap, oldHeadSha, base0, scan, receiptsHash, hostHash)) {
    parentInfo = cachedProof.parent;
    cachedWindow = cachedProof.window;
    for (let i = 0; i < chainSpecs.length; i++) {
      const entry = cachedProof.hops[i];
      if (!pageSnapshotMatches(chainSpecs[i], entry) &&
          !((entry?.status === 'partial' || cachedProof.complete) && canonical(cachedProof.recentCapturedInput) === canonical(nextWitness) &&
            await verifyLivePageGrowth(chainSpecs[i], entry, current, scan.recover))) break;
      if (entry.status === 'done') verifiedHops.push(entry);
      else { if (entry.status === 'partial') partialState = entry; break; }
    }
  }
  const parentRead = oldSnap.size - scan.retainedCursor.anchorOffset + 2 * HEAD_BYTES;
  const verifyAllSnapshots = () => verifySnapshotsUnchanged(oldSnap, next, pages);
  if (!parentInfo?.tailOut && (parentInfo || cachedProof?.receiptLocatedOnly || parentRead > meter.limit - meter.used)) {
    const cold = !parentInfo && meter.used > 2 * TAIL_BYTES &&
      (!cachedProof?.recentCapturedInput || canonical(cachedProof.recentCapturedInput) !== canonical(nextWitness));
    try {
      parentInfo = await advanceParent(previous, oldSnap, oldHeadSha, base0, scan, parentInfo);
    } catch (error) {
      if (!cold || error.message !== 'native-adopted-parent-range-exceeded') throw error;
      verifyAllSnapshots();
      return ioMeter.exit(() => publish({schema: ADOPTABLE_PROOF_SCHEMA, receiptLocatedOnly: true,
        totalPages: chainSpecs.length, recentCapturedInput: nextWitness, complete: false, hops: []}, verifyAllSnapshots, false));
    }
    madeProgress = true;
  } else if (!parentInfo) {
    const old = {}, oldProof = read(previous, {...scan, rolloutEnd: base0.end_byte_offset, adoptedAncestor: {endOrdinalExclusive: base0.end_ordinal_exclusive}, stepwiseAncestor: true}, old);
    if (!oldProof.verify) throw new Error(oldProof.reason);
    parentInfo = await oldProof.verify((evidence, verifyPrefix) => {
      const {records, boundary} = validateAdoptedParentReceipts(evidence, old.discarded, scan.adoptedReceipts);
      verifyPrefix();
      return {transcriptPath: old.transcriptPath, identity: old.identity, headSha256: oldHeadSha,
        cutEnd: base0.end_byte_offset, cutOrdinal: base0.end_ordinal_exclusive, sourceRef: evidence.sourceRef,
        discardedSha256: sha256(old.discarded), tailOut: tailDescriptor(old.transcriptPath, old.identity, base0.end_byte_offset, old.discarded),
        seenTurns: [...records.map(r => r.turnId), ...(evidence.adoptedTurns || [])],
        adoptedTerminations: evidence.adoptedTerminations || [], boundary, restFrom: records.length,
        ancestorSummary: {sourceRef: evidence.sourceRef, cursor: evidence.cursor, recordCount: records.length,
          pendingCount: evidence.pendingInputs.length,
          controls: parentControls(evidence), media: parentMediaRecords(evidence)}};
    });
    madeProgress = true;
  }
  if (cachedProof?.complete && !partialState && verifiedHops.length === chainSpecs.length &&
      canonical(cachedProof.recentCapturedInput) === canonical(nextWitness)) {
    verifyAllSnapshots();
    return ioMeter.exit(() => publish(cachedProof, verifyAllSnapshots, true));
  }
  const receipts = scan.adoptedReceipts;
  let edge = partialState ? partialState.boundary : verifiedHops.length ? verifiedHops.at(-1).boundaryOut : parentInfo.boundary;
  let seenTurns = new Set([...parentInfo.seenTurns, ...verifiedHops.flatMap(h => [...(h.extraTurns || []), ...(h.turns || [])]),
    ...(partialState ? [...(partialState.extraTurns || []), ...(partialState.turns || [])] : [])]);
  let restFrom = partialState ? partialState.restOut : verifiedHops.length ? verifiedHops.at(-1).restOut : parentInfo.restFrom;
  let tailDesc = verifiedHops.length ? verifiedHops.at(-1).tailOut : parentInfo.tailOut;
  let tailRef = verifiedHops.length ? verifiedHops.at(-1).sourceRef : parentInfo.sourceRef;
  while (parentInfo.tailOut && verifiedHops.length < chainSpecs.length) {
    scan.recover?.();
    const hopIndex = verifiedHops.length, spec = chainSpecs[hopIndex];
    const spare = meter.limit - meter.used - 8 * TAIL_BYTES;
    const hopRemaining = Math.max(0, (spec.cut ? spec.cut.end : spec.snapshot.size) - (partialState ? partialState.nextOffset : 0));
    // Save a newly verified page before checking its separately displaced tail.
    if (madeProgress && (!partialState && tailDesc.length || meter.used >= MAX_STEP_BYTES || spare < 8 * TAIL_BYTES ||
        hopRemaining > spare && meter.used > 8 * TAIL_BYTES)) break;
    const isPartial = Boolean(partialState);
    let step, segmentArg, priorCount, priorFirstInput, priorTurns, priorTerminations;
    if (!isPartial) {
      const tailBuf = await readTailSlice(tailDesc, scan.recover);
      step = resolveTailHop(tailBuf, spec.base, previous, edge, tailRef, seenTurns, receipts.slice(restFrom));
      for (const turn of step.extraTurns) seenTurns.add(turn);
      restFrom += (receipts.length - restFrom) - step.rest.length;
      segmentArg = {allowPartial: true, offset: 0, maxBytes: Math.min(MAX_STEP_BYTES, Math.max(4 * TAIL_BYTES, meter.limit - meter.used - 4 * TAIL_BYTES)),
        avoidTurnId: spec.final ? current.turnId : null};
      priorCount = 0; priorFirstInput = null; priorTurns = []; priorTerminations = [];
    } else {
      step = {cleanDiscarded: partialState.cleanDiscarded, preInputAbort: partialState.preInputAbort,
        preceding: partialState.preceding, effects: partialState.hopEffects, extraTurns: partialState.extraTurns, hasDiscardedTail: false};
      edge = partialState.boundary;
      segmentArg = {allowPartial: true, offset: partialState.nextOffset, ordinal: partialState.nextOrdinal,
        headerAt: partialState.headerAt, priorRows: partialState.rowsCount, priorTurns: partialState.turns.length,
        segments: partialState.segments,
        maxBytes: Math.min(MAX_STEP_BYTES, Math.max(4 * TAIL_BYTES, meter.limit - meter.used - 4 * TAIL_BYTES)),
        avoidTurnId: spec.final ? current.turnId : null};
      priorCount = partialState.inputCount;
      priorFirstInput = partialState.firstInput;
      priorTurns = partialState.turns;
      priorTerminations = partialState.terminatedTurns;
    }
    if (cachedWindow && cachedWindow.offset === segmentArg.offset && cachedWindow.endOffset < (spec.cut?.end ?? spec.snapshot.size) &&
        canonical(cachedProof.recentCapturedInput) === canonical(nextWitness)) {
      if (pageSnapshotMatches(spec, cachedWindow)) segmentArg.window = cachedWindow;
      else if (livePageGrew(spec, cachedWindow) && spec.snapshot.size - Number(cachedWindow.identity.size) <= MAX_TAIL_BYTES) {
        segmentArg.window = cachedWindow;
        segmentArg.recheck = true;
      }
    }
    const res = await readAdoptedSuccessor(current, spec.snapshot, spec.base, edge, receipts.slice(restFrom),
      nextScan.host, step.cleanDiscarded, spec.cut, scan.recover, step.hasDiscardedTail, segmentArg);
    if (res.window) {
      nextWindow = res.window;
      break;
    }
    if (res.turns.some(turn => seenTurns.has(turn))) {
      throw new Error(res.discarded || spec.final ? 'native-adopted-successor-inputs-incomplete' : 'native-adopted-parent-inputs-incomplete');
    }
    for (const turn of res.turns) seenTurns.add(turn);
    const media = [...(partialState?.media || []), ...(res.media ? [res.media] : [])];
    const mergedTurns = [...priorTurns, ...res.turns];
    const mergedTerminations = [...priorTerminations, ...(res.terminatedTurns || [])];
    const mergedFirst = priorFirstInput ?? (res.partial ? res.firstInput : res.page?.firstInput ?? res.firstInput);
    if (res.partial) {
      restFrom += res.consumedReceipts;
      partialState = {
        role: spec.final ? 'current' : 'intermediate', status: 'partial',
        transcriptPath: spec.snapshot.transcriptPath, identity: spec.snapshot.identity,
        headSha256: spec.headSha256, cut: spec.cut,
        nextOffset: res.nextOffset, nextOrdinal: res.nextOrdinal, headerAt: res.headerAt,
        boundary: res.boundary, segments: res.segments, restOut: restFrom,
        rowsCount: (isPartial ? partialState.rowsCount : 0) + res.rowsCount,
        inputCount: priorCount + res.inputCount, firstInput: mergedFirst,
        latestInput: res.latestInput ?? (isPartial ? partialState.latestInput : null),
        turns: mergedTurns, terminatedTurns: mergedTerminations, extraTurns: step.extraTurns,
        cleanDiscarded: step.cleanDiscarded, preInputAbort: step.preInputAbort,
        preceding: step.preceding, hopEffects: step.effects, media,
      };
      madeProgress = true;
      break;
    }
    if (!spec.final) {
      if (!res.discarded) throw new Error('native-adopted-parent-inputs-incomplete');
      restFrom = receipts.length - res.rest.length;
      const doneHop = {
        role: 'intermediate', status: 'done',
        transcriptPath: spec.snapshot.transcriptPath, identity: spec.snapshot.identity,
        headSha256: spec.headSha256, cut: spec.cut, sourceRef: spec.snapshot.sourceRef,
        page: {...res.page, inputCount: priorCount + res.page.inputCount, firstInput: mergedFirst,
          latestInput: res.page.latestInput ?? partialState?.latestInput ?? null},
        preceding: step.preceding, cleanDiscarded: step.cleanDiscarded, preInputAbort: step.preInputAbort,
        effects: step.effects, terminatedTurns: mergedTerminations, turns: mergedTurns, extraTurns: step.extraTurns,
        boundaryOut: res.boundary, tailOut: tailDescriptor(spec.snapshot.transcriptPath, spec.snapshot.identity, spec.cut.end, res.discarded),
        restOut: restFrom, media,
      };
      verifiedHops.push(doneHop);
      edge = res.boundary;
      tailDesc = doneHop.tailOut;
      tailRef = spec.snapshot.sourceRef;
      partialState = null;
      madeProgress = true;
    } else {
      verifiedHops.push({
        role: 'current', status: 'done',
        transcriptPath: spec.snapshot.transcriptPath, identity: spec.snapshot.identity,
        headSha256: spec.headSha256, cut: null,
        prefix: res.prefix,
        page: {role: 'current', sourceId: res.prefix.sourceId, headSha256: res.prefix.headSha256,
          inputCount: priorCount + res.successorInputCount},
        firstInput: mergedFirst, latestInput: res.latestInput ?? partialState?.latestInput ?? null,
        preceding: step.preceding, cleanDiscarded: step.cleanDiscarded, preInputAbort: step.preInputAbort,
        effects: step.effects, terminatedTurns: mergedTerminations, turns: mergedTurns, extraTurns: step.extraTurns,
        cursor: res.cursor, restOut: receipts.length, media, seal: res.seal,
      });
      partialState = null;
      madeProgress = true;
    }
  }
  const complete = !partialState && verifiedHops.length === chainSpecs.length;
  const review = complete ? adoptedChainReview(parentInfo, verifiedHops) : null;
  const nextProof = {
    schema: ADOPTABLE_PROOF_SCHEMA, stateHash: scan.stateHash, receiptsHash, hostHash,
    anchorHash: scan.anchorHash, retainedCursor: scan.retainedCursor, successorSource,
    recentCapturedInput: nextWitness, totalPages: chainSpecs.length, complete,
    parent: parentInfo,
    hops: partialState ? [...verifiedHops, partialState] : verifiedHops,
    ...(review ? {review} : {}),
  };
  if (nextWindow) {
    nextProof.window = nextWindow;
    nextProof.windowSha256 = sha(nextProof);
  }
  verifyAllSnapshots();
  return ioMeter.exit(() => publish(nextProof, verifyAllSnapshots, false));
}

// Link the checked predecessor to a new physical source without carrying its cursor.
function inspectNativeRolloutRotation(previous, current, scan, nextScan) {
  const read = (binding, inputScan, snapshot) =>
    readNativeTranscript(binding, {now: Date.now(), maxAgeMs: 1, inputScan}, snapshot);
  const next = {}, previousFile = {};
  const currentEvidence = read(current, nextScan, next);
  if (!currentEvidence.latestNativeInputsComplete || next.tailOffset !== 0) return null;
  if (scan.discardedReceipt && (currentEvidence.records.length !== 1 ||
      currentEvidence.records[0].parts.length !== 1 || currentEvidence.records[0].parts[0].type !== 'text')) return null;
  const currentRows = completeLines(next.tail, 0, false);
  const [header, ...newLines] = currentRows.map(parseRow);
  const base = header?.payload?.history_base;
  const headerAt = rolloutUtcTime(header?.timestamp);
  if (header?.type !== 'session_meta' || header.payload.history_mode !== 'paginated' ||
      !headerAt || !integer(base?.end_byte_offset) || !integer(base?.end_ordinal_exclusive) ||
      base.end_ordinal_exclusive !== header.ordinal) return null;
  const previousEvidence = read(previous, {...scan, rolloutEnd: base.end_byte_offset}, previousFile);
  if (!previousEvidence.latestNativeInputsComplete ||
      previousEvidence.cursor.sourceId === currentEvidence.cursor.sourceId) return null;
  const parentName = ROLLOUT_NAME.exec(path.basename(previousFile.transcriptPath));
  const parentHeader = parseRow(completeLines(previousFile.head, 0, false)[0]);
  if (!parentName || base.thread_id !== (parentName[5] || parentName[4]) ||
      parentHeader?.payload?.history_mode !== 'paginated') return null;
  const previousRows = completeLines(previousFile.tail, previousFile.tailOffset, false);
  const oldLines = previousRows.map(parseRow), oldEnd = oldLines.at(-1);
  const consecutive = (lines, first) => lines.every((line, index) => line?.ordinal === first + index);
  if (!integer(oldLines[0]?.ordinal) || !consecutive(oldLines, oldLines[0].ordinal) ||
      oldEnd.ordinal !== header.ordinal - 1 || !consecutive(newLines, header.ordinal + 1)) return null;
  const event = (line, name) => line.type === 'event_msg' && line.payload?.type === name;
  const beforeCursor = previousRows.findIndex(row => row.offset >= scan.retainedCursor.endOffset);
  const boundary = beforeCursor < 0 ? oldLines.length : beforeCursor;
  const checked = oldLines.slice(0, boundary);
  const completion = oldLines.findLastIndex(line => event(line, 'task_complete'));
  const priorTurn = previousEvidence.currentTurnId, priorModel = previousEvidence.currentModel;
  const priorContextIndex = checked.findLastIndex(line => line.type === 'turn_context');
  const priorContext = checked[priorContextIndex]?.payload;
  const priorSettings = checked.findLast(line => event(line, 'thread_settings_applied'))?.payload.thread_settings;
  const settingsWithDefaultTier = settings => ({service_tier: 'default', ...settings});
  const sameSettings = (line, binding) => priorSettings &&
    canonical(settingsWithDefaultTier(line.payload.thread_settings)) === canonical(settingsWithDefaultTier(priorSettings)) &&
    nativeExecutionRecord(line, binding, binding.turnId, binding.turnId, binding.model);
  const contexts = newLines.filter(line => line.type === 'turn_context');
  const starts = newLines.filter(line => event(line, 'task_started'));
  const edge = completion >= 0 && composerModelBoundary(null, oldLines[completion], 'task_complete',
    previous, priorTurn, priorModel, priorContext?.collaboration_mode?.mode);
  const [start] = starts, [context] = contexts;
  const trigger = start?.payload.turn_attribution?.turn_trigger;
  if (!edge || priorContext.turn_id !== priorTurn || starts.length !== 1 || contexts.length !== 1 || current.model !== priorModel ||
      start.payload.turn_id !== current.turnId || newLines.indexOf(start) >= newLines.indexOf(context) ||
      !(trigger === 'composer' || trigger === null || trigger === 'edit_user_message' && scan.discardedReceipt) ||
      !ordinaryRootStart(start.payload, current, edge, trigger) ||
      !sameCheckpointSettings(priorContext, context.payload) ||
      !rolloutUtcTime(start.timestamp) || !rolloutUtcTime(context.timestamp) ||
      headerAt < edge.at || rolloutUtcTime(start.timestamp) < headerAt ||
      rolloutUtcTime(context.timestamp) < rolloutUtcTime(start.timestamp)) return null;
  const priorBinding = {...previous, turnId: priorTurn, model: priorModel};
  const checkedCalls = checked.slice(priorContextIndex + 1).filter(line => line.type === 'response_item' &&
    ['function_call', 'custom_tool_call'].includes(line.payload?.type) && text(line.payload.call_id));
  const calls = new Map(checkedCalls.map(line => [line.payload.call_id, line.payload]));
  if (calls.size !== checkedCalls.length) return null;
  const benignTail = oldLines.slice(boundary).every((line, index) => {
    if (boundary + index === completion) return true;
    if (event(line, 'thread_settings_applied')) return sameSettings(line, priorBinding);
    const item = line.payload?.type;
    const row = previousRows[boundary + index];
    if (event(line, 'item_completed')) {
      const completed = line.payload.item, call = calls.get(completed?.id);
      return (['AgentMessage', 'Reasoning'].includes(completed?.type) ||
          completed?.type === 'McpToolCall' && completed.status === 'completed' && completed.server === 'accord-state' &&
          completed.tool === 'manage_task_state' && call?.type === 'function_call' &&
          call.namespace === 'mcp__accord_state' && call.name === 'manage_task_state' &&
          call.internal_chat_message_metadata_passthrough?.turn_id === priorTurn) && lateOriginOutput(row, priorBinding);
    }
    if (['function_call', 'custom_tool_call'].includes(item) ||
        ['function_call_output', 'custom_tool_call_output'].includes(item) && !calls.has(line.payload.call_id)) return false;
    return retryNonControlAppend(row, priorBinding);
  });
  const startup = newLines.slice(0, newLines.indexOf(context));
  if (!benignTail || startup.some(line => line !== start &&
      !(line.type === 'world_state' && line.payload?.full === true) &&
      !(event(line, 'thread_settings_applied') && sameSettings(line, current)))) return null;
  const withPermissions = lines => lines.filter(line =>
    line.type === 'world_state' && Object.hasOwn(line.payload?.state ?? {}, 'permissions'));
  const permissions = line => {
    const value = line?.payload.state.permissions;
    return line?.payload.full === true && typeof value?.instructions === 'string' &&
      Array.isArray(value.approved_command_prefixes) ? sha(value) : null;
  };
  const oldPermissions = withPermissions(oldLines);
  const knownPermissions = withPermissions(checked);
  const baseline = permissions(knownPermissions.at(-1));
  const newPermissions = withPermissions(newLines);
  const readOnly = priorContext.approval_policy === 'never' && priorContext.sandbox_policy?.type === 'read-only';
  const latest = recentCapturedInput(currentRows, current, {...nextScan, requireNonemptyText: Boolean(scan.discardedReceipt)},
    recentReceiptMarker(current, nextScan.recentReceipt),
    currentEvidence.sourceRef);
  const discarded = discardedRolloutTail(previousFile.discarded, base.end_byte_offset, header.ordinal, previous,
    scan.discardedReceipt, edge, priorContext, previousEvidence.sourceRef);
  if (!readOnly && (!baseline || !newPermissions.length) ||
      [...oldPermissions.slice(knownPermissions.length), ...newPermissions]
        .some(line => !baseline || permissions(line) !== baseline) ||
      !latest || discarded === false ||
      !next.sourceUnchanged() || !previousFile.sourceUnchanged()) return null;
  const parent = {...previousEvidence.cursor, discardedSha256: sha256(previousFile.discarded)};
  // A caller can name its turn trigger. A different prompt requires review of
  // two independent originals, even when that name says the caller edited it.
  if (discarded && discarded.promptSha256 !== latest.promptSha256) {
    if (scan.reviewedDiscardedInputSha256 !== discarded.recordSha256) return {state: 'unknown',
      reason: 'native-rollout-discarded-input-review-required', pendingInputs: [],
      rotationReview: {discardedInput: discarded, currentInput: latest}, sourceReleaseAllowed: false};
    parent.reviewedDiscardedInputSha256 = discarded.recordSha256;
  }
  return {...currentEvidence, reason: 'bound-native-rollout-rotation', rotationParent: parent};
}

function discardedComposerPrologue(rows, {turnId, model}) {
  if (rows.length < 3 || !hostInstructionMessage(rows[0], turnId, ['model.instructions'], true)) return false;
  let toolCatalog = hostInstructionMessage(rows[1], turnId, ['collaboration_mode.instructions', 'tools.deferred_namespaces'], true);
  if (!toolCatalog && !hostInstructionMessage(rows[1], turnId, ['collaboration_mode.instructions'], true)) return false;
  let next = 2;
  const currentDate = next < rows.length - 1 ? composerEnvironmentDate(rows[next], turnId) : null;
  if (currentDate) next++;
  if (!toolCatalog && next < rows.length - 1 && hostInstructionMessage(rows[next], turnId, ['tools.deferred_namespaces'], true)) {
    toolCatalog = true;
    next++;
  }
  if (next !== rows.length - 1) return false;
  return composerToolModelDelta(rows[next], {toolCatalog, currentDate}) === model;
}

function discardedRolloutTail(bytes, offset, ordinal, previous, receipt, edge, priorContext, sourceRef, allowEffects = false) {
  if (!bytes.length) return receipt ? false : null;
  if (!receipt || bytes.at(-1) !== 10) return false;
  const rows = completeLines(bytes, offset, false), lines = rows.map(parseRow);
  if (lines.length < 6 || !lines.every((line, i) => line?.ordinal === ordinal + i)) return false;
  const times = lines.map(line => rolloutUtcTime(line.timestamp));
  if (times.some((at, i) => !at || at < (i ? times[i - 1] : edge.at))) return false;
  const start = lines[0], end = lines.at(-1), turn = receipt.turnId;
  const aborted = end.payload;
  if (!allowEffects) {
    const context = lines[1];
    const binding = {...previous, turnId: turn, model: context.payload?.model};
    if (start.type !== 'event_msg' || start.payload?.type !== 'task_started' || start.payload.turn_id !== turn ||
        !ordinaryRootStart(start.payload, binding, edge, start.payload.turn_attribution?.turn_trigger === 'composer' ? 'composer' : null) ||
        context.type !== 'turn_context' || context.payload?.turn_id !== turn ||
        !executionIdsMatch(context.payload, binding.sessionId, turn, turn) ||
        !sameCheckpointSettings(priorContext, context.payload) ||
        end.type !== 'event_msg' || aborted?.type !== 'turn_aborted' || aborted.reason !== 'interrupted' ||
        aborted.turn_id !== turn || !executionIdsMatch(aborted, binding.sessionId, turn, turn)) return false;
    const witness = recentCapturedInput(rows, binding, {recentReceipt: receipt}, recentReceiptMarker(binding, receipt), sourceRef);
    const human = rows.findIndex(row => `${sourceRef}#byte=${row.offset}` === witness?.sourceRef);
    if (human < 2 || human + 2 >= lines.length - 1 || lines[human].payload.content.length !== 1) return false;
    const content = lines[human].payload.content[0];
    if (content.type !== 'input_text' || !content.text.trim()) return false;
    const known = lines.slice(2, -1).every((line, i) => {
      const index = i + 2;
      if (index >= human && index <= human + 2) return true;
      if (index > human + 2 && tokenCountEvent(line)) return true;
      const p = line.payload, meta = p?.internal_chat_message_metadata_passthrough;
      const kind = index < human ? 'additional_content.codex_apps_client_time_context' : 'generic.turn_aborted';
      return line.type === 'response_item' && p?.type === 'message' && p.role === 'developer' &&
        meta?.turn_id === turn && canonical(meta.content_item_kinds) === canonical([kind]) &&
        isNonHookHostAttribution(meta.content_item_metadata) &&
        Array.isArray(p.content) && p.content.length === 1 && p.content[0]?.type === 'input_text';
    });
    return known && witness;
  }
  const contextIndex = lines.findIndex(line => line.type === 'turn_context');
  if (contextIndex < 1 || lines.length < contextIndex + 5) return false;
  const context = lines[contextIndex], binding = {...previous, turnId: turn, model: context.payload?.model};
  const prologue = lines.slice(1, contextIndex);
  if (!discardedComposerPrologue(prologue, binding) && !prologue.every((line, index) =>
      directoryDelta(line) || environmentDelta(line) || toolDirectoryFrame(line, turn) ||
      index === 0 && hostInstructionMessage(line, turn, ['exec.command_sessions'], true))) return false;
  const trigger = ['composer', 'edit_user_message'].includes(start.payload.turn_attribution?.turn_trigger)
    ? start.payload.turn_attribution.turn_trigger : null;
  const term = parseAdoptedTermination(end, binding, turn, start.payload.started_at);
  if (start.type !== 'event_msg' || start.payload?.type !== 'task_started' || start.payload.turn_id !== turn ||
      !ordinaryRootStart(start.payload, binding, edge, trigger) ||
      context.payload?.turn_id !== turn || !executionIdsMatch(context.payload, binding.sessionId, turn, turn) ||
      !sameCheckpointSettings(priorContext, context.payload) || !term) return false;
  const witness = recentCapturedInput(rows, binding, {recentReceipt: receipt, media: true}, recentReceiptMarker(binding, receipt), sourceRef);
  const human = rows.findIndex(row => `${sourceRef}#byte=${row.offset}` === witness?.sourceRef);
  if (human <= contextIndex || human + 2 >= lines.length - 1) return false;
  const calls = [], seenCalls = new Set(), unanswered = new Map();
  const execStreams = new Map();
  let callBytes = 1;
  let hadWork = false, abortNoticeIndex = null, pendingBrowserContext = null;
  const contextAt = rolloutUtcTime(context.timestamp);
  for (let index = contextIndex + 1; index < lines.length - 1; index++) {
    if (index >= human && index <= human + 2) {
      if (pendingBrowserContext) return false;
      continue;
    }
    const line = lines[index], p = line.payload, meta = p?.internal_chat_message_metadata_passthrough;
    const event = line.type === 'event_msg' ? p?.type : null;
    if (pendingBrowserContext || claimsBrowserContext(line)) {
      const next = advanceBrowserContext(pendingBrowserContext, line, turn, contextAt);
      if (!next) return false;
      pendingBrowserContext = next === true ? null : next;
      continue;
    }
    if (index < human) {
      const timeNote = line.type === 'response_item' && p?.type === 'message' && p.role === 'developer' &&
        meta?.turn_id === turn && canonical(meta.content_item_kinds) === canonical(['additional_content.codex_apps_client_time_context']) &&
        isNonHookHostAttribution(meta.content_item_metadata) &&
        Array.isArray(p.content) && p.content.length === 1 && p.content[0]?.type === 'input_text';
      if (!timeNote && !directoryDelta(line) && !toolDirectoryFrame(line, turn) &&
          !isValidNonReceiptHostHook(line, turn, binding.sessionId)) return false;
      continue;
    }
    if (isTurnAbortedNotice(line, turn)) {
      if (abortNoticeIndex !== null) return false;
      abortNoticeIndex = index;
      continue;
    }
    if (meta?.content_item_kinds?.[0] === 'environments.environment_context' && typedAmbient(line, turn, contextAt)) continue;
    if (line.type === 'response_item' && p?.role === 'user' ||
        isUserMessageCompletion(line) || isSessionInputHook(line, binding.sessionId) ||
        line.type === 'turn_context' || line.type === 'compacted' ||
        line.type === 'world_state' && !directoryDelta(line) && !environmentDelta(line) ||
        event && /^(?:task_|turn_|thread_|model_rerouted|interrupt|shutdown|user_message)/u.test(event)) return false;
    if (tokenCountEvent(line)) continue;
    if (line.type === 'response_item' && ['function_call', 'custom_tool_call'].includes(p?.type)) {
      if (!boundedText(p.call_id, 200) || seenCalls.has(p.call_id) || unanswered.size >= MAX_UNANSWERED_EFFECT_CALLS ||
          meta?.turn_id != null && meta.turn_id !== turn) return false;
      const entry = {id: p.call_id, kind: p.type, name: boundedText(p.name, 200) ? p.name : null,
        requestOffset: rows[index].offset, requestSha256: sha256(rows[index].bytes),
        replyOffset: null, replySha256: null};
      callBytes += effectCallBytes(entry);
      if (callBytes > MAX_RETAINED_EFFECT_CALL_BYTES) throw new Error(EFFECT_REVIEW_OVER_LIMIT);
      calls.push(entry);
      seenCalls.add(p.call_id);
      if (p.type === 'custom_tool_call') execProgress(execStreams, line, turn);
      unanswered.set(p.call_id, entry);
      hadWork = true;
      continue;
    }
    if (line.type === 'response_item' && ['function_call_output', 'custom_tool_call_output'].includes(p?.type)) {
      const entry = boundedText(p.call_id, 200) ? unanswered.get(p.call_id) : null;
      if (p.type === 'custom_tool_call_output' && execProgress(execStreams, line, turn, Boolean(entry))) continue;
      if (!entry || p.type !== entry.kind + '_output' || meta?.turn_id != null && meta.turn_id !== turn) return false;
      entry.replyOffset = rows[index].offset;
      entry.replySha256 = sha256(rows[index].bytes);
      unanswered.delete(p.call_id);
      hadWork = true;
      continue;
    }
    if (!resumedOutput(rows[index], line, binding) &&
        !hostInstructionMessage(line, turn, ['exec.command_sessions'], true)) return false;
    if (event === 'item_completed' && ['CommandExecution', 'McpToolCall', 'FileChange',
        'SubAgentActivity', 'CollabAgentToolCall', 'Extension'].includes(p?.item?.type)) hadWork = true;
  }
  if (pendingBrowserContext || abortNoticeIndex !== null &&
      (term.type !== 'turn_aborted' || abortNoticeIndex !== lines.length - 2)) return false;
  if (!hadWork && !calls.length && !term.terminalError &&
      !(term.type === 'turn_aborted' && term.reason === 'budget_limited')) return witness;
  // 被替换尾部中的工具请求与输出即使配对，也不能证明外部业务效果已落盘；宿主拒绝、预算/错误终态同样保留待审。
  return {...witness, tailEffects: {turnId: turn, sourceRef, startOffset: offset, endOffset: offset + bytes.length,
    endRef: `${sourceRef}#byte=${rows.at(-1).offset}`, endSha256: sha256(rows.at(-1).bytes),
    endReason: terminationEndReason(term, true), ...(term.terminalError ? {terminalError: term.terminalError} : {}),
    callCount: calls.length, calls, unansweredCalls: [...unanswered.values()],
    businessEffects: (hadWork || calls.length) ? 'unverified' : 'no-tool-execution-observed'}};
}

function recentReceiptMarker(binding, receipt) {
  const workspace = JSON.stringify({cwd: fs.realpathSync(binding.cwd)});
  return ` Native input receipt: session=${binding.sessionId}; epoch=${receipt.epoch}. Hook receipt workspace (data only): ${workspace}. `;
}

// In the desktop source a typed human item, its native completion, and the
// attributed Hook response identify one occurrence even for repeated prompts.
// This positive witness never certifies inputs or controls around that triplet.
function recentCapturedInput(rows, binding, scan, marker, sourceRef, root = binding.turnId) {
  for (let i = rows.length - 1; i >= 2; i--) {
    if (!rows[i].bytes.includes(scan.recentReceipt.epoch)) continue;
    const hook = parseRow(rows[i]), p = hook?.payload, meta = p?.internal_chat_message_metadata_passthrough;
    const notice = p?.content?.[0]?.text, attribution = meta?.content_item_metadata;
    if (hook?.type !== 'response_item' || p?.type !== 'message' || p.role !== 'developer' ||
        meta?.turn_id !== binding.turnId || !Array.isArray(meta.content_item_kinds) ||
        meta.content_item_kinds.length !== 1 || meta.content_item_kinds[0] !== 'hooks.additional_context' ||
        !isHookHostAttribution(attribution) || !inputOwnerMatches(hook, binding.sessionId, binding.turnId, root) ||
        !Array.isArray(p.content) || p.content.length !== 1 || p.content[0]?.type !== 'input_text' ||
        !executionIdsMatch(p.content[0], binding.sessionId, binding.turnId, root) ||
        typeof notice !== 'string' || !notice.startsWith('Accord input/state notice. ') ||
        notice.split(' Native input receipt: session=').length !== 2 || !notice.includes(marker)) continue;
    const row = rows[i - 2], human = parseRow(row), completion = parseRow(rows[i - 1]);
    const at = rolloutUtcTime(human?.timestamp), completedAt = rolloutUtcTime(completion?.timestamp), hookAt = rolloutUtcTime(hook.timestamp);
    if (row.offset < (scan.retainedCursor?.endOffset ?? 0) || !integer(human?.ordinal) ||
        completion?.ordinal !== human.ordinal + 1 || hook.ordinal !== completion.ordinal + 1 ||
        !at || !completedAt || !hookAt || completedAt < at || hookAt < completedAt ||
        human.type !== 'response_item' || !typedHumanInput(human.payload, binding.turnId) &&
          !(scan.media && capturedMediaInput(human.payload, binding.turnId)) ||
        !inputOwnerMatches(human, binding.sessionId, binding.turnId, root) ||
        inputHash(human, binding, scan.recentReceipt.promptSha256) !== scan.recentReceipt.promptSha256 ||
        scan.requireNonemptyText && !human.payload.content.some(part => part.type === 'input_text' && part.text.trim()) ||
        completion.type !== 'event_msg' || completion.payload?.item?.type !== 'UserMessage' ||
        !nativeExecutionRecord(completion, binding, binding.turnId, root, binding.model, null, human.payload)) continue;
    return {scope: 'one-hook-captured-human-input', receiptEpoch: scan.recentReceipt.epoch,
      inputIndex: scan.recentReceipt.inputIndex, promptSha256: scan.recentReceipt.promptSha256,
      turnId: binding.turnId, itemId: human.payload.id, sourceRef: sourceRef + '#byte=' + row.offset,
      recordSha256: sha256(row.bytes),
      hookSourceRef: sourceRef + '#byte=' + rows[i].offset,
      hookRecordSha256: sha256(rows[i].bytes),
      surroundingInputCoverage: 'unknown', sourceReleaseAllowed: false};
  }
  return null;
}

// File time only chooses where to look. Every positive result still needs
// the complete typed human/completion/receipt triplet on this descriptor.
// Empty, long or unordered rows can prevent a match but cannot certify one.
function locateRecentReceipt(fd, size, binding, scan, marker, sourceRef, meter = null) {
  if (scan.recentOnly) {
    // Keep a split row and its two successors, even across several blocks.
    const floor = Math.max(0, size - MAX_LONG_BYTES);
    let next;
    for (let end = size; end > floor;) {
      const start = Math.max(floor, end - MAX_TAIL_BYTES);
      const block = readSlice(fd, start, end - start, TAIL_BYTES);
      const bytes = next ? Buffer.concat([block, next]) : block;
      if (bytes.includes(scan.recentReceipt.epoch)) {
        const found = recentCapturedInput(completeLines(bytes, start, start > 0), binding, scan, marker, sourceRef);
        if (found) return found;
      }
      let newline = -1;
      for (let i = 0; i < 3; i++) {
        newline = bytes.indexOf(10, newline + 1);
        if (newline < 0) break;
      }
      next = newline < 0 ? bytes : bytes.subarray(0, newline + 1);
      end = start;
    }
    return null;
  }
  const start = scan.retainedCursor?.endOffset ?? 0;
  let pages = RECEIPT_PAGES;
  const probe = (at, length = HEAD_BYTES) => {
    const bytes = Math.min(length, size - at, pages * HEAD_BYTES);
    pages -= Math.ceil(bytes / HEAD_BYTES);
    if (meter) meter.used += bytes;
    const rows = completeLines(readSlice(fd, at, bytes, HEAD_BYTES), at, at > 0);
    return {rows, found: recentCapturedInput(rows, binding, scan, marker, sourceRef)};
  };
  const newest = probe(Math.max(start, size - HEAD_BYTES)).found;
  const time = new Date(scan.recentReceipt.mtimeMs);
  if (newest || !Number.isFinite(scan.recentReceipt.mtimeMs) || !Number.isFinite(time.getTime())) return newest;
  const hint = rolloutUtcTime(time.toISOString());
  const utc = row => rolloutUtcTime(parseRow(row)?.timestamp);
  let low = start, high = size;
  while (low < high && pages > 0) {
    const width = Math.min(HEAD_BYTES, high - low), span = high - low - width;
    // Alternate positions avoid repeatedly reading the middle of one large line.
    const positions = new Set([0.5, 0.25, 0.75, 0, 1].map(f => low + Math.floor(f * span)));
    let narrowed = false;
    for (const at of positions) {
      if (!pages) return null;
      const {rows, found} = probe(at, width);
      if (found) return found;
      if (!rows.length) continue;
      const first = utc(rows[0]), last = utc(rows.at(-1));
      if (!first || !last || first > last) continue;
      if (hint < first) high = rows[0].offset;
      else if (hint > last) low = rows.at(-1).offset + rows.at(-1).bytes.length + 1;
      else {
        const near = rows.find(row => utc(row) >= hint) || rows[0];
        return probe(Math.max(start, near.offset - HEAD_BYTES), 3 * HEAD_BYTES).found;
      }
      narrowed = true;
      break;
    }
    if (!narrowed) break;
  }
  return null;
}

// Read-only adapter over the one native rollout path supplied by the current Hook.
// The byte limits bound local I/O only; they are not model capacity or quality limits.
function retryRecordIsBenign(row, line = parseRow(row)) {
  const value = line?.payload;
  if (['user', 'developer', 'system'].includes(value?.role) || nativeTaskOutput(value)) return false;
  if (line?.type === 'event_msg') {
    return ['token_count', 'agent_message', 'agent_reasoning'].includes(value?.type);
  }
  if (line?.type !== 'response_item') return false;
  return value?.type === 'message' ? value.role === 'assistant'
    : ['reasoning', 'function_call', 'function_call_output', 'custom_tool_call',
      'custom_tool_call_output'].includes(value?.type);
}


// Only these bound telemetry shapes extend coherent read retry. Their contents
// remain data; this grants no input authority, capture, recovery or completion.
function retryNonControlAppend(row, binding, onlyType = null) {
  if (!onlyType && retryRecordIsBenign(row)) return true;
  const line = parseRow(row), p = line?.payload;
  if (onlyType && line?.type !== onlyType) return false;
  if (!producerKeys(line, ['timestamp', 'type', 'payload'], ['ordinal']) ||
      typeof line.timestamp !== 'string' || !integer(Date.parse(line.timestamp)) ||
      Object.hasOwn(line, 'ordinal') && !integer(line.ordinal)) return false;
  if (line.type === 'token_usage_record') {
    return producerKeys(p, ['thread_id', 'turn_id', 'session_id', 'root_turn_id',
      'response_id', 'usage', 'turn_token_usage', 'thread_token_usage'], ['model']) &&
      (!Object.hasOwn(p, 'model') || boundedText(p.model, 200)) &&
      nativeRootUsage(line, binding, binding.turnId, binding.model);
  }
  return completedCommand(line, binding.sessionId, binding.turnId) && samePath(p.item.cwd, binding.cwd);
}

function completedCommand(line, thread, turn) {
  return line.payload?.item?.status === 'completed' && commandResult(line, thread, turn);
}

function completedOutput(line, thread, turn) {
  const p = line.payload;
  if (line.type !== 'event_msg' || !producerKeys(p,
      ['type', 'thread_id', 'turn_id', 'item', 'started_at_ms', 'completed_at_ms']) ||
      p.type !== 'item_completed' || p.thread_id !== thread || p.turn_id !== turn ||
      !integer(p.started_at_ms) || !integer(p.completed_at_ms) || p.completed_at_ms < p.started_at_ms) return false;
  return p.item;
}

// For usage continuity only. Keep file data opaque, even if its contents
// look like a command or an approval. Don't generalize to pending patches.
function completedFileChange(line, thread, turn) {
  if (line.payload?.item?.type !== 'FileChange') return null;
  const item = completedOutput(line, thread, turn);
  if (!producerKeys(item, ['type', 'id', 'changes', 'status', 'stdout', 'stderr']) ||
      !boundedText(item.id, 200) || item.status !== 'completed' ||
      typeof item.stdout !== 'string' || typeof item.stderr !== 'string' ||
      !item.changes || typeof item.changes !== 'object' || Array.isArray(item.changes)) return null;
  const files = Object.entries(item.changes);
  return files.length && files.every(([key, change]) => boundedText(key, 32768) && (
    producerKeys(change, ['type', 'content']) && change.type === 'add' && typeof change.content === 'string' ||
    producerKeys(change, ['type', 'move_path', 'unified_diff']) && change.type === 'update' &&
      change.move_path === null && typeof change.unified_diff === 'string')) ? item : null;
}

function completedSubagent(line, thread, turn, hookAt) {
  if (line.payload?.item?.type !== 'SubAgentActivity' ||
      !producerKeys(line, ['timestamp', 'ordinal', 'type', 'payload']) || !hookAt) return null;
  const item = completedOutput(line, thread, turn);
  return producerKeys(item, ['type', 'id', 'model', 'reasoning_effort', 'kind', 'agent_thread_id', 'agent_path']) &&
    item.kind === 'completed' && item.model === null && item.reasoning_effort === null &&
    text(item.id) && AGENT_COMPLETION.test(item.id) && text(item.agent_thread_id) &&
    AGENT_THREAD.test(item.agent_thread_id) && item.agent_thread_id !== thread &&
    boundedText(item.agent_path, 512) && /^\/root(?:\/[a-z0-9_]+)+$/.test(item.agent_path) &&
    line.payload.completed_at_ms >= Date.parse(hookAt + 'Z') &&
    line.payload.completed_at_ms <= Date.parse(line.timestamp) ? item : null;
}

// For usage continuity a failed command is still output. Never treat it as a
// successful execution, or take the command's cwd as a new task workspace.
function commandResult(line, thread, turn) {
  const item = completedOutput(line, thread, turn);
  return producerKeys(item, ['type', 'id', 'process_id', 'command', 'cwd', 'parsed_cmd',
    'source', 'status', 'aggregated_output', 'exit_code', 'duration']) &&
    item.type === 'CommandExecution' && boundedText(item.id, 200) && boundedText(item.process_id, 200) &&
    Array.isArray(item.command) && item.command.length > 0 && item.command.every(text) &&
    text(item.cwd) && Array.isArray(item.parsed_cmd) &&
    item.source === 'unified_exec_startup' && ['completed', 'failed'].includes(item.status) &&
    typeof item.aggregated_output === 'string' && Number.isSafeInteger(item.exit_code) &&
    producerKeys(item.duration, ['secs', 'nanos']) && integer(item.duration.secs) &&
    integer(item.duration.nanos) && item.duration.nanos < 1000000000;
}

function observeNativeTranscript(binding, options = {}) {
  const prior = {};
  if (options.inputScan?.recover) return readNativeTranscript(binding, options);
  const first = readNativeTranscript(binding, options, prior);
  // Optional coherent retry only; the unchanged fail-closed reader remains authoritative.
  // Authenticate every byte this read consumed; unobserved history is not claimed.
  if (first.reason !== 'transcript-path-changed-after-read' || !prior.identity ||
      prior.tail.at(-1) !== 0x0a) return first;
  const retained = options.inputScan?.bindAppendRetry === true && options.inputScan.retainedCursor;
  // A guarded bind can reread its exact retained window once. Other callers
  // share the original cumulative budget for the first scan and retry.
  const maximumBytes = retained && prior.tailOffset === retained.anchorOffset
    ? MAX_RETAINED_BYTES + HEAD_BYTES :
      MAX_RETAINED_BYTES - prior.head.length - prior.tail.length - (prior.probes ?? 0);
  if (maximumBytes <= 0) return first;
  const next = {maximumBytes};
  const second = readNativeTranscript(binding, options, next);
  if (!next.identity || next.identity.dev !== prior.identity.dev ||
      next.identity.ino !== prior.identity.ino || next.identity.mode !== prior.identity.mode ||
      !samePath(next.transcriptPath, prior.transcriptPath) || next.size <= prior.size ||
      next.tailOffset > prior.tailOffset || next.tailOffset + next.tail.length < prior.size ||
      !next.head.subarray(0, prior.head.length).equals(prior.head) ||
      !next.tail.subarray(prior.tailOffset - next.tailOffset,
        prior.tailOffset - next.tailOffset + prior.tail.length).equals(prior.tail)) return first;
  const appended = completeLines(next.tail.subarray(prior.size - next.tailOffset), prior.size, false);
  if (!appended.length || hasUnterminatedRecord(next.tail) ||
      !appended.every(row => retryNonControlAppend(row, binding)) || !next.sourceUnchanged()) return first;
  return second;
}

// This optional advisory uses only the current Hook's native transcript. The
// existing reader verifies its path, file identity, session metadata and cwd.
const TOOL_TAIL_BYTES = 16 * 1024;
const TOOL_RECOVERY_NOTICE = 'Accord tool recovery: a recent tool failed. Check its result and any possible effect. Retry a safe transient failure when another attempt can help. Honor denials and reconcile unknown effects before repeating a write. If this route adds no evidence, use an authorized alternative or produce the requested work from verified material now. Identify only the missing input that limits the rest.';

const WINDOW_NOTICE = 'Accord continuity check: a recent response used much of the reported window. Before more input or a large read, check remaining room for the next step and recovery. Preserve the goal, corrections, roles, pauses, pending effects and next action. Continue here if safe. If progress requires a fresh receiver, initiate an authorized handoff and keep one writer until verified.';

function toolNotice(value) {
  return value === TOOL_RECOVERY_NOTICE || value === WINDOW_NOTICE;
}

// A usage sample cannot override the model selected by the host. Only
// consult declarations already in this read, within the same generation.
function sameToolContext(line, binding, model) {
  const p = line?.payload;
  return p?.turn_id === binding.turnId && inputOwnerMatches(line, binding.sessionId, binding.turnId) &&
    (!Object.hasOwn(p, 'cwd') || text(p.cwd) && samePath(p.cwd, binding.cwd)) &&
    (!Object.hasOwn(p, 'model') || p.model === model);
}

// Find the boundary once for both the response IDs and the cumulative
// counters. A repeated declaration is not a reset. If an older declaration
// differs, the first declaration in the new context starts the new range.
function toolUsageBoundary(rows, before, binding, model, responseId, pendingId) {
  let selectedAt = null, reusedAt = -1;
  const boundary = index => index === null || reusedAt > index ? null : index;
  for (let i = before - 1; i >= 0; i--) {
    const line = parseRow(rows[i]), p = line?.payload;
    if (reusedAt < 0 && line?.type === 'token_usage_record' &&
        (p?.response_id === responseId || pendingId && p?.response_id === pendingId) &&
        nativeExecutionRecord(line, binding, binding.turnId, binding.turnId)) reusedAt = i;
    if (line?.type === 'turn_context') {
      if (!sameToolContext(line, binding, model)) return boundary(selectedAt);
      if (p.model === model) selectedAt = i;
      continue;
    }
    if (line?.type === 'event_msg' && p?.type === 'model_rerouted') {
      return boundary(p.to_model === model && inputOwnerMatches(line, binding.sessionId, binding.turnId)
        ? i : selectedAt);
    }
    if (line?.type === 'compacted' || line?.type === 'session_meta' ||
        line?.type === 'event_msg' && (p?.type === 'context_compacted' ||
          p?.type === 'task_started' && !inputOwnerMatches(line, binding.sessionId, binding.turnId))) return boundary(i);
  }
  return boundary(-1);
}

// The reverse read already checked the two newest pairs and their boundary.
// Earlier full pairs in that same buffer can disprove apparent recovery. They
// never supply a missing measurement or enlarge the Hook's read allowance.
function earlierToolCounters(rows, first, end, binding, model) {
  let prior, measured;
  const responses = new Set();
  for (let i = first; i < end; i++) {
    const line = parseRow(rows[i]), p = line?.payload;
    if (line?.type === 'token_usage_record') {
      measured = null;
      if (!boundedText(p?.model, 200) || !nativeRootUsage(line, binding, binding.turnId, p.model) ||
          responses.has(p.response_id)) continue;
      responses.add(p.response_id);
      if (p.model !== model) {
        prior = markCounterConflict(prior, p.usage);
        continue;
      }
      measured = {responseId: p.response_id, usage: p.usage, threadCounts: p.thread_token_usage};
    } else if (line && tokenCountEvent(line)) {
      const info = p.info;
      if (measured && integer(info?.model_context_window) && info.model_context_window > 0 &&
          completeCounts(info.total_token_usage) && completeCounts(info.last_token_usage) &&
          info.last_token_usage.total_tokens <= Math.min(info.model_context_window, info.total_token_usage.total_tokens) &&
          windowOwnerMatches(p, binding.sessionId, binding.turnId, binding.turnId, model, measured.responseId) &&
          canonical(info.last_token_usage) === canonical(measured.usage)) {
        prior = advanceCounters(prior, measured, info.total_token_usage, info.model_context_window);
      }
      measured = null;
    }
  }
  return prior;
}

// On the existing short tool read, assess the last complete pair. A new
// tool request can already have its own sample, without a window yet.
// A reminder is advisory. It grants no basis for a capacity or handoff claim.
function toolWindowTransition(rows, binding, previous, now) {
  let next, report, pending, candidate;
  // Warn at two thirds, rearm at half. A pending sample must agree.
  const high = !previous?.high;
  const matches = (n, window) => high ? n >= window * (2 / 3) : n <= window / 2;
  for (let i = rows.length - 1; i >= 0; i--) {
    const line = parseRow(rows[i]), p = line?.payload;
    const at = Date.parse(line?.timestamp), ordinal = line?.ordinal;
    // A complete absolute match can stand on its own at the start of
    // a span. Do not cross a turn or rebuild to borrow a predecessor.
    const start = line?.type === 'event_msg' && p?.type === 'task_started';
    const repeatedStart = start && inputOwnerMatches(line, binding.sessionId, binding.turnId);
    const sameContext = candidate && !report && line?.type === 'turn_context' &&
      sameToolContext(line, binding, candidate.model);
    const sameInput = candidate && !report && line?.type === 'response_item' &&
      p?.type === 'message' && p.role === 'user' && inputOwnerMatches(line, binding.sessionId, binding.turnId);
    if (candidate && i === candidate.boundary) return candidate.exact && !report ? candidate.transition : null;
    if (candidate?.exact && !report && (now - at > 60000 || p?.role === 'user' && !sameInput ||
        line?.type === 'turn_context' && !sameContext || ['compacted', 'session_meta'].includes(line?.type) ||
        start && !repeatedStart || line?.type === 'event_msg' && ['context_compacted', 'model_rerouted'].includes(p?.type))) {
      return candidate.transition;
    }
    if (!p || !integer(ordinal) || !integer(at) || at > now || now - at > 60000 ||
        !rolloutUtcTime(line.timestamp) || next && (ordinal + 1 !== next.ordinal || at > next.at) ||
        !inputOwnerMatches(line, binding.sessionId, binding.turnId)) return null;
    next = {ordinal, at};
    // Compare complete pairs only. Never join a measurement to a window
    // across a steering input or repeated context declaration.
    if (repeatedStart || sameContext || sameInput) continue;
    if (tokenCountEvent(line)) {
      const info = p.info;
      if (report || !integer(info?.model_context_window) || !info.model_context_window ||
          !candidate && ordinal <= (previous?.ordinal ?? -1)) return null;
      report = {payload: p, ordinal};
      continue;
    }
    if (line.type === 'token_usage_record') {
      if (!boundedText(p.model, 200) || !nativeRootUsage(line, binding, binding.turnId, p.model)) return null;
      if (!report) {
        if (pending || candidate) return null;
        pending = p;
        continue;
      }
      if (!windowOwnerMatches(report.payload, binding.sessionId, binding.turnId, binding.turnId, p.model, p.response_id)) return null;
      const {model_context_window: window, last_token_usage: last, total_token_usage: total} = report.payload.info;
      if (!last || !completeCounts(total) || canonical(last) !== canonical(p.usage) ||
          last.total_tokens > window ||
          last.total_tokens > total.total_tokens || pending && (pending.model !== p.model ||
            pending.response_id === p.response_id || pending.usage.total_tokens > window ||
            !pending.usage.total_tokens ||
            !sameIncrement(p.thread_token_usage, pending.thread_token_usage, pending.usage))) return null;
      const measured = {responseId: p.response_id, usage: p.usage, threadCounts: p.thread_token_usage};
      if (candidate) {
        if (p.model !== candidate.model) return null;
        const earlier = earlierToolCounters(rows, candidate.boundary + 1, i, binding, p.model);
        const prior = advanceCounters(earlier, measured, total, window);
        const basis = advanceCounters(prior, candidate.measured, candidate.total, candidate.window).counterBasis;
        return basis === 'matching-increments' || basis === 'same-counters' ? candidate.transition : null;
      }
      if (!matches(last.total_tokens, window) || pending && !matches(pending.usage.total_tokens, window)) return null;
      const boundary = toolUsageBoundary(rows, i, binding, p.model, p.response_id, pending?.response_id);
      if (boundary === null) return null;
      const transition = {ordinal: report.ordinal, high};
      // Even when both totals coincide, a visible preceding pair can
      // contradict this transition. Check before consuming or rearming it.
      const exact = counterBasis(null, measured, total, window) === 'same-counters';
      candidate = {model: p.model, measured, total, window, transition, exact, boundary};
      report = pending = null;
      continue;
    }
    if (line.type === 'event_msg' && p.type === 'item_completed' &&
        p.turn_id === binding.turnId && p.thread_id === binding.sessionId &&
        ['CommandExecution', 'McpToolCall', 'Reasoning', 'AgentMessage'].includes(p.item?.type)) continue;
    if (livePageStatus(rows[i], line, binding) === true) continue;
    if (line.type !== 'response_item' || !retryRecordIsBenign(rows[i], line)) return null;
  }
  if (candidate?.exact && !report) return candidate.transition;
  // A long tool result can separate the window from its measurement.
  // Only the existing bounded lookback may retrieve it. Both sides of
  // the gap must already justify checking the same transition.
  if (!candidate && report && pending) {
    const {payload} = report;
    const {model_context_window: window, last_token_usage: last, total_token_usage: total} = payload.info;
    const id = payload.response_id ?? payload.info.response_id;
    if (completeCounts(last) && completeCounts(total) &&
        last.total_tokens <= total.total_tokens && last.total_tokens <= window &&
        pending.usage.total_tokens > 0 && pending.usage.total_tokens <= window &&
        matches(last.total_tokens, window) && matches(pending.usage.total_tokens, window) &&
        id !== pending.response_id &&
        windowOwnerMatches(payload, binding.sessionId, binding.turnId, binding.turnId, pending.model, id)) {
      return {needPrior: true};
    }
  }
  return candidate ? {needPrior: true} : null;
}

function rememberTurn(cache, key, value) {
  if (!cache.has(key) && cache.size >= 32) cache.delete(cache.keys().next().value);
  cache.set(key, value);
}

// null requests one bounded lookback when only this turn's model progress is visible.
function recentToolFailureState(rows, binding) {
  let progress = false, latestProgressOffset = null;
  const failures = [], notices = [];
  const done = () => {
    failures.reverse(); notices.reverse();
    return {failed: failures.length > 0, failures, notices};
  };
  for (let i = rows.length - 1; i >= 0; i--) {
    const line = parseRow(rows[i]), p = line?.payload;
    if (!p) return {failed: false, failures: [], notices: []};
    if (p.role === 'user' || line.type === 'compacted' || line.type === 'session_meta' ||
        line.type === 'turn_context' || line.type === 'event_msg' &&
        ['context_compacted', 'model_rerouted', 'task_started', 'task_complete', 'turn_aborted', 'task_interrupted', 'task_cancelled'].includes(p.type)) {
      return done();
    }
    if (line.type === 'event_msg' && p.type === 'item_completed') {
      const item = p.item;
      if (p.thread_id !== binding.sessionId || p.turn_id !== binding.turnId) return done();
      if (item?.type === 'Reasoning' || item?.type === 'AgentMessage' && item.phase === 'commentary') {
        progress = true;
        if (latestProgressOffset === null) latestProgressOffset = rows[i].offset;
        continue;
      }
      if (!['McpToolCall', 'CommandExecution'].includes(item?.type)) return done();
      if (item.status !== 'failed') {
        if (binding.commandId) continue;
        return done();
      }
      failures.push({
        key: item.id ? `${item.type}:${item.id}` : `offset:${rows[i].offset}`,
        type: item.type,
        id: item.id ?? null,
        offset: rows[i].offset,
        progressOffset: latestProgressOffset,
      });
    }
    if (line.type === 'response_item' && p.role === 'developer' &&
        p.internal_chat_message_metadata_passthrough?.turn_id === binding.turnId &&
        Array.isArray(p.internal_chat_message_metadata_passthrough.content_item_kinds) &&
        p.internal_chat_message_metadata_passthrough.content_item_kinds.includes('hooks.additional_context') &&
        Array.isArray(p.content) && p.content.some(part => part?.text === TOOL_RECOVERY_NOTICE)) {
      notices.push({offset: rows[i].offset});
    }
  }
  if (failures.length) return done();
  return progress && notices.length === 0 ? null : {failed: false, failures: [], notices};
}

function selectPendingToolFailure(failures, notices, delivered, commandId) {
  const settledKeys = new Set(), usedDelivered = new Set();
  const presentKeys = new Set(failures.map(f => f.key));
  for (const notice of notices) {
    let matched = false;
    for (let j = 0; j < delivered.length; j++) {
      const d = delivered[j];
      if (!usedDelivered.has(j) && d.offset < notice.offset && d.afterNoticeOffset < notice.offset &&
          presentKeys.has(d.key) && !settledKeys.has(d.key)) {
        usedDelivered.add(j); settledKeys.add(d.key); matched = true; break;
      }
    }
    if (matched) continue;
    for (let j = 0; j < delivered.length; j++) {
      if (!usedDelivered.has(j) && delivered[j].offset < notice.offset && delivered[j].afterNoticeOffset < notice.offset) {
        usedDelivered.add(j); matched = true; break;
      }
    }
    if (matched) continue;
    const fifo = failures.find(f => f.offset < notice.offset && !settledKeys.has(f.key));
    if (fifo) settledKeys.add(fifo.key);
  }
  const candidate = failures.find(f => {
    if (commandId && (f.type !== 'CommandExecution' || f.id !== commandId)) return false;
    if (settledKeys.has(f.key)) return false;
    const targetProgress = f.progressOffset ?? null;
    return !delivered.some(d => d.key === f.key && (d.progressOffset ?? null) === targetProgress);
  });
  return candidate || null;
}

function toolRecoveryNotice(event, commandId, notifiedFailures = null, windowChecks = null) {
  if (!text(event.transcript_path) || !path.isAbsolute(event.transcript_path) ||
      !text(event.cwd) || !path.isAbsolute(event.cwd)) return null;
  const binding = {transcriptPath: event.transcript_path, sessionId: event.session_id,
    turnId: event.turn_id, cwd: event.cwd, commandId};
  const turnKey = JSON.stringify([event.session_id, event.turn_id]);
  const checkWindow = !commandId && windowChecks instanceof Map;
  const result = readNativeTranscript(binding, {toolFailure: true, checkWindow,
    previousWindow: checkWindow ? windowChecks.get(turnKey) : null});
  if (!result.recentToolFailure && !result.windowTransition) return null;
  const notices = result.notices || [];
  const delivered = notifiedFailures instanceof Map ? (notifiedFailures.get(turnKey) ?? []) : [];
  const selected = selectPendingToolFailure(result.failures || [], notices, delivered, commandId);
  // A failure notice takes priority. Record a verified recovery silently,
  // but keep a simultaneous pressure notice pending until it can be shown.
  if (result.windowTransition && (!selected || !result.windowTransition.high)) {
    rememberTurn(windowChecks, turnKey, result.windowTransition);
  }
  if (!selected) return result.windowTransition?.high ? WINDOW_NOTICE : null;
  if (notifiedFailures instanceof Map) {
    const afterNoticeOffset = notices.at(-1)?.offset ?? -1;
    const next = [...delivered, {key: selected.key, offset: selected.offset, afterNoticeOffset,
      progressOffset: selected.progressOffset ?? null}].slice(-64);
    rememberTurn(notifiedFailures, turnKey, next);
  }
  return TOOL_RECOVERY_NOTICE;
}

// Only a receipt from the current origin can extend a first read. Look up
// the last receipt separately when the whole turn may no longer fit. Charge
// those probes to the same budget, including any retry on a growing file.
function currentFirstReceipt(binding, scan) {
  const first = scan.captured?.[0];
  return boundedText(scan.firstReceipt, 200) && first?.epoch === scan.firstReceipt &&
    first.turnId === binding.turnId && first.promptSha256 === scan.anchorHash &&
    currentHost(binding, {currentHost: scan.host}).host;
}

function firstReceiptWindow(fd, binding, scan, sourceRef, size, head, tail, budget) {
  const first = scan.captured?.[0], offset = size - tail.length;
  if (!currentFirstReceipt(binding, scan)) return null;
  const rows = completeLines(tail, offset, true);
  const start = retryOrigin(rows, binding, scan.anchorHash);
  if (start >= 0 && !needsFirstOpening(rows, start, binding, true)) return null;

  const meter = {used: 0};
  const available = budget - head.length - tail.length;
  let marker, recent;
  if (scan.recentReceipt && size > budget && available >= RECEIPT_PAGES * HEAD_BYTES) {
    marker = recentReceiptMarker(binding, scan.recentReceipt);
    const lookup = {...scan, media: true};
    recent = recentCapturedInput(rows, binding, lookup, marker, sourceRef) ??
      locateRecentReceipt(fd, size, binding, lookup, marker, sourceRef, meter);
  }
  // Only the gap between the header and the tail needs another read.
  // Use the header in the parser only when the three slices are contiguous.
  const prefix = head.subarray(0, offset);
  const gap = offset - prefix.length;
  const length = Math.max(0, Math.min(available - meter.used, gap));
  const earlier = length ? readSlice(fd, offset - length, length, TAIL_BYTES) : Buffer.alloc(0);
  const contiguous = length === gap;
  const bytes = Buffer.concat(contiguous ? [prefix, earlier, tail] : [earlier, tail]);
  // This is only a candidate. The full parser must match every triplet,
  // in order, from its original turn context to this same snapshot's EOF.
  if (bytes.includes(first.epoch)) return {tail: bytes, probes: meter.used};
  return {recent, marker, gap: !contiguous, probes: meter.used + length};
}

function readNativeTranscript(binding, options = {}, snapshot = null) {
  const inputScan = options.inputScan;
  const capacitySourceCursor = options.capacitySourceCursor;
  if (!binding || !['transcriptPath', 'sessionId', 'turnId', 'cwd'].every((key) => text(binding[key])) ||
      !inputScan && !options.toolFailure && !text(binding.model)) {
    return empty('binding-missing');
  }
  const now = options.now;
  const maxAgeMs = options.maxAgeMs;
  if (!options.toolFailure && (!integer(now) || !integer(maxAgeMs) || maxAgeMs === 0)) return empty('observation-time-invalid');
  const proofOnly = Object.hasOwn(options, 'retryHost');
  const openingPin = (inputScan ?? options.retryInputScan)?.originOpening;
  const readHeader = !inputScan && !proofOnly || openingPin || (inputScan ?? options.retryInputScan)?.permissionBaseline;
  const accepted = options.acceptedExecution;
  if (Object.hasOwn(options, 'acceptedExecution') && (!accepted || typeof accepted !== 'object' || Array.isArray(accepted) ||
      Object.keys(accepted).sort().join(',') !== 'model,turnId' ||
      !boundedText(accepted.turnId, 200) || !boundedText(accepted.model, 200))) {
    return empty('accepted-execution-fields-invalid');
  }
  const execution = accepted ? {...binding, turnId: accepted.turnId, model: accepted.model} : binding;
  const retry = proofOnly || Object.hasOwn(options, 'retryInputSha256') &&
    Object.hasOwn(options, 'currentHost') && options.currentHost?.turnId !== execution.turnId;
  const retryHost = proofOnly ? options.retryHost : options.currentHost;
  const liveHost = inputScan ? {host: null, reason: null} : retry ? currentHost({...execution, turnId: retryHost?.turnId,
    model: retryHost?.model}, {currentHost: retryHost}) : currentHost(execution, options);
  if (liveHost.reason) return empty(liveHost.reason);
  if (capacitySourceCursor && !liveHost.host) return empty('current-host-binding-missing');
  if (retry && !/^[a-f0-9]{64}$/.test(options.retryInputSha256 || '')) return empty('capacity-retry-input-hash-missing');

  let sessionsRoot;
  let transcriptPath;
  let suppliedIdentity;
  try {
    sessionsRoot = realPath(options.sessionsRoot || defaultSessionsRoot());
    const supplied = path.resolve(binding.transcriptPath);
    const suppliedStat = fs.lstatSync(supplied, {bigint: true});
    if (suppliedStat.isSymbolicLink() || !suppliedStat.isFile()) return empty('transcript-not-regular-file');
    suppliedIdentity = statIdentity(suppliedStat);
    transcriptPath = realPath(supplied);
  } catch (_) {
    return empty('transcript-unavailable');
  }

  const relative = path.relative(sessionsRoot, transcriptPath);
  if (!relative || path.isAbsolute(relative) || relative === '..' || relative.startsWith(`..${path.sep}`)) {
    return empty('transcript-outside-sessions-root');
  }
  const parts = relative.split(path.sep);
  const name = parts.at(-1);
  const match = ROLLOUT_NAME.exec(name || '');
  if (parts.length !== 4 || !match || parts[0] !== match[1] || parts[1] !== match[2] || parts[2] !== match[3]) {
    return empty('noncanonical-rollout-path');
  }
  if (match[4].toLowerCase() !== binding.sessionId.toLowerCase()) return empty('rollout-thread-identity-mismatch');

  let fd;
  let before;
  let after;
  let head;
  let tail;
  let tailOffset;
  let missingTurnPrefix = false;
  let retainedOrigin = false;
  let requireReceiptPairs = false;
  let remainingBytes;
  let lookbehind = 0;
  let receiptMarker = null, recentInput = null, longRecovery = false, toolFailureState = null;
  const rolloutRef = `codex-rollout:${relative.split(path.sep).join('/')}`;
  try {
    fd = fs.openSync(transcriptPath, 'r');
    before = fs.fstatSync(fd, {bigint: true});
    if (!before.isFile()) return empty('transcript-not-regular-file');
    const physicalSize = Number(before.size), size = inputScan?.rolloutEnd ?? physicalSize;
    if (!integer(physicalSize) || !integer(size) || size === 0 || size > physicalSize) return empty('transcript-empty-or-too-large');
    const requiredScan = inputScan || options.retryInputScan;
    const retained = requiredScan?.retainedCursor;
    if (inputScan?.renewOrigin) {
      if (!retained || size !== retained.endOffset || size - retained.anchorOffset > MAX_LONG_BYTES ||
          physicalSize - retained.anchorOffset <= MAX_LONG_BYTES) return empty('native-input-recovery-range-exceeded');
      const latest = boundedTail(fd, physicalSize, (bytes, offset) => latestRootContext(bytes, offset, inputScan.renewOrigin));
      if (!latest.result) {
        return empty('native-input-current-turn-conflict');
      }
    } else if (inputScan?.rolloutEnd !== undefined) {
      const ancestor = inputScan.adoptedAncestor;
      const verifiedLength = (ancestor ? size : physicalSize) - (retained?.anchorOffset ?? 0);
      if (!snapshot || !retained || verifiedLength > (ancestor ? MAX_LONG_BYTES : MAX_RETAINED_BYTES)) {
        return empty('native-input-recovery-range-exceeded');
      }
      if (!ancestor || inputScan.adoptedReceipts && !inputScan.expectedCursor && !inputScan.readPart && physicalSize - size <= TAIL_BYTES) {
        snapshot.discarded = readSlice(fd, size, physicalSize - size, TAIL_BYTES);
      }
    }
    if (snapshot?.maximumBytes !== undefined) {
      const retryBytes = Math.min(size, HEAD_BYTES) + (retained ? size - retained.anchorOffset : Math.min(size, MAX_TAIL_BYTES));
      if (retryBytes > snapshot.maximumBytes) return empty('transcript-path-changed-after-read');
    }
    if (options.toolFailure) {
      if (canonical(statIdentity(before)) !== canonical(suppliedIdentity)) return empty('transcript-changed-before-read');
      tailOffset = Math.max(0, size - TOOL_TAIL_BYTES);
      tail = readSlice(fd, tailOffset, size - tailOffset);
      if (hasUnterminatedRecord(tail)) return {recentToolFailure: false};
      const rows = completeLines(tail, tailOffset, tailOffset > 0);
      const now = Date.now();
      let windowTransition = options.checkWindow && tail.includes('model_context_window') &&
        toolWindowTransition(rows, binding, options.previousWindow, now);
      let failure = recentToolFailureState(rows, binding);
      // Share the single bounded lookback with failure detection. A conflict,
      // a repeated warning or an isolated reading does not widen the read.
      if ((failure === null || windowTransition?.needPrior) && tailOffset > 0) {
        const expandedOffset = Math.max(0, size - 64 * 1024);
        tail = Buffer.concat([readSlice(fd, expandedOffset, tailOffset - expandedOffset), tail]);
        tailOffset = expandedOffset;
        const expanded = completeLines(tail, tailOffset, tailOffset > 0);
        if (failure === null) failure = recentToolFailureState(expanded, binding);
        // A wider read can disprove even an absolute match in the tail.
        if (windowTransition) windowTransition = toolWindowTransition(expanded, binding, options.previousWindow, now);
        if (tailOffset === 0) head = tail;
      }
      if (windowTransition?.needPrior) windowTransition = null;
      if (!failure?.failed && !windowTransition) return {recentToolFailure: false};
      toolFailureState = {...failure, windowTransition};
    }
    head ??= readSlice(fd, 0, Math.min(size, HEAD_BYTES));
    const sourceCursor = retained ?? capacitySourceCursor;
    if (sourceCursor) {
      const first = completeLines(head, 0, false)[0];
      if (typeof sourceCursor !== 'object' || Array.isArray(sourceCursor) ||
          Object.keys(sourceCursor).sort().join(',') !== 'anchorOffset,endOffset,headSha256,prefixSha256,signalsSha256,sourceId' ||
          !integer(sourceCursor.anchorOffset) || !integer(sourceCursor.endOffset) ||
          sourceCursor.endOffset <= sourceCursor.anchorOffset || sourceCursor.endOffset > size ||
          sourceCursor.sourceId !== `${before.dev}:${before.ino}` || !first ||
          !['headSha256', 'prefixSha256', 'signalsSha256'].every(key => /^[a-f0-9]{64}$/.test(sourceCursor[key])) ||
          sourceCursor.headSha256 !== sha256(first.bytes)) {
        return empty('native-input-evidence-changed');
      }
    }
    if (retained) remainingBytes = retainedRemainingBytes(retained, size, requiredScan.permissionBaseline || openingPin);
    const exceedsRetainedRange = retained && remainingBytes < 0;
    if (inputScan?.renewedSourceSize !== undefined && (!integer(inputScan.renewedSourceSize) || physicalSize < inputScan.renewedSourceSize)) {
      return empty('native-input-evidence-changed');
    }
    if (exceedsRetainedRange || inputScan?.renewedSourceSize !== undefined ||
        inputScan?.recover && retained && inputScan.host?.turnId !== binding.turnId) {
      const execution = inputScan?.recoveryExecution ?? binding;
      const seal = inputScan?.verifiedSpan;
      const split = seal && seal.anchorOffset === retained.anchorOffset && seal.endOffset <= size &&
        seal.endOffset - seal.anchorOffset <= MAX_LONG_BYTES;
      longRecovery = inputScan?.adoptedAncestor || inputScan?.recover &&
        size - retained.anchorOffset <= (split ? MAX_ROLLOUT_CHAIN_BYTES : MAX_LONG_BYTES) &&
        inputScan.expectedTurnId === execution.turnId &&
        currentHost(execution, {currentHost: inputScan.host}).host;
    }
    if (inputScan?.recentOnly || exceedsRetainedRange && !longRecovery && !inputScan?.renewOrigin) {
      if (!inputScan?.recentReceipt || !currentHost(binding, {currentHost: inputScan.host}).host) {
        return empty('native-input-recovery-range-exceeded');
      }
      receiptMarker = recentReceiptMarker(binding, inputScan.recentReceipt);
    }
    if (inputScan?.recover && !retained && inputScan.expectedTurnId === binding.turnId &&
        currentFirstReceipt(binding, inputScan)) longRecovery = true;
    if (longRecovery || inputScan?.adoptedAncestor || inputScan?.renewOrigin) {
      // The first receipt can locate a candidate only during explicit
      // recovery. It cannot supply a retained or user-selected cursor.
      tailOffset = retained?.anchorOffset ?? size;
      tail = Buffer.alloc(0);
    } else if (receiptMarker) {
      recentInput = locateRecentReceipt(fd, size, binding, inputScan, receiptMarker, rolloutRef);
      // A noncontiguous witness does not establish an EOF suffix for append retry.
      tail = Buffer.alloc(0);
      tailOffset = size;
    } else if (retained) {
      // Read each byte once on the same descriptor and fixed snapshot size.
      // Keep bounded bytes/row views; rebuild every semantic sequence below.
      tailOffset = retained.anchorOffset;
      if (readHeader && tailOffset > head.length) {
        const spare = (snapshot?.maximumBytes ?? MAX_RETAINED_BYTES) - head.length - (size - tailOffset);
        lookbehind = Math.min(HEAD_BYTES, Math.max(0, spare));
        tailOffset -= lookbehind;
      }
      tail = readSlice(fd, tailOffset, size - tailOffset, TAIL_BYTES);
      retainedOrigin = true;
    } else if (options.pageSnapshot) {
      // Check the old opening even when a cached parent skips parsing.
      const {anchor, pageOpening} = options;
      if (pageOpening) {
        const start = pageOpening.offset - 1;
        if (!snapshot || !integer(anchor) || !integer(start) || anchor > size || anchor <= start ||
            anchor - start > HEAD_BYTES) return empty('native-input-evidence-changed');
        const block = anchor <= head.length ? head.subarray(start, anchor) : readSlice(fd, start, anchor - start);
        if (!matchesOpening(block, anchor, pageOpening)) return empty('native-input-evidence-changed');
        snapshot.openingRows = completeLines(block, start, true);
      }
      // 只读页快照：仅取得头部、文件身份与路径围栏，正文由调用方按页边界分块读取。
      tailOffset = size;
      tail = Buffer.alloc(0);
    } else if (options.compactHook) {
      tailOffset = Math.max(0, size - HEAD_BYTES);
      tail = readSlice(fd, tailOffset, size - tailOffset);
    } else if (!options.toolFailure) {
      // A long native turn can exceed the initial chunk well before capacity
      // pressure. Extend only until its latest turn boundary is visible, within
      // a fixed local I/O budget and the same file snapshot.
      const found = boundedTail(fd, size, (bytes, offset) => {
        if (offset === 0) return true;
        if (bytes.length === MAX_TAIL_BYTES && (requiredScan || retry)) return true;
        const rows = completeLines(bytes, offset, offset > 0);
        // Context after reconciliation also verifies the original input prefix.
        if (requiredScan) {
          const start = retryOrigin(rows, binding, requiredScan.anchorHash);
          return start >= 0 && !needsFirstOpening(rows, start, binding, requiredScan.firstReceipt) || null;
        }
        const boundary = retry ? retryOrigin(rows, binding, options.retryInputSha256) >= 0
          : contextTailReady(rows, execution);
        return boundary || null;
      });
      tail = found.bytes; tailOffset = found.offset;
      missingTurnPrefix = found.result === null;
      if (tailOffset && tail.length === MAX_TAIL_BYTES && !retained && inputScan?.firstReceipt) {
        const extra = firstReceiptWindow(fd, binding, inputScan, rolloutRef, size, head,
          tail, snapshot?.maximumBytes ?? MAX_RETAINED_BYTES);
        if (extra && snapshot) snapshot.probes = extra.probes;
        if (extra?.tail) {
          tail = extra.tail;
          tailOffset = size - tail.length;
          requireReceiptPairs = true;
        } else if (extra && (extra.recent || extra.gap)) {
          receiptMarker = extra.marker ?? true;
          recentInput = extra.recent;
          tail = Buffer.alloc(0);
          tailOffset = size;
        }
      }
    }
    after = fs.fstatSync(fd, {bigint: true});
  } catch (error) {
    // 取消、期限与链读取预算超限必须保持原因，不能降级成一般读取失败。
    if (/^(?:native-input-recovery-(?:cancelled|expired)|native-adopted-chain-limit-exceeded)$/.test(error?.message)) throw error;
    return empty('transcript-read-failed');
  } finally {
    if (fd !== undefined) fs.closeSync(fd);
  }
  const identity = statIdentity(before);
  if (canonical(suppliedIdentity) !== canonical(identity)) return empty('transcript-changed-before-read');
  if (canonical(identity) !== canonical(statIdentity(after))) return empty('transcript-changed-during-read');
  const sourceUnchanged = (expected = identity) => {
    try {
      const supplied = path.resolve(binding.transcriptPath);
      const stat = fs.lstatSync(supplied, {bigint: true});
      return !stat.isSymbolicLink() && stat.isFile() &&
        canonical(statIdentity(stat)) === canonical(expected) && samePath(realPath(supplied), transcriptPath);
    } catch (_) { return false; }
  };
  if (snapshot) Object.assign(snapshot, {identity, size: Number(before.size), head, tail, tailOffset, transcriptPath, sourceUnchanged});
  if (snapshot && options.pageSnapshot) snapshot.sourceRef = rolloutRef;
  if (!sourceUnchanged()) return empty('transcript-path-changed-after-read');
  let beforeOrigin = [];
  if (retainedOrigin && (readHeader || tailOffset <= head.length)) {
    // Reuse a contiguous prefix already read for split mode or compaction.
    // The input proof itself still starts at the anchor.
    tailOffset += lookbehind;
    const prior = tailOffset <= head.length ? head.subarray(0, tailOffset) : tail.subarray(0, lookbehind);
    tail = tail.subarray(lookbehind);
    if (openingPin && !matchesOpening(prior, tailOffset, openingPin)) return empty('native-input-evidence-changed');
    if (prior.at(-1) === 10) {
      const start = tailOffset - prior.length;
      beforeOrigin = completeLines(prior, start, start > 0);
    }
  }
  // Parsing, media decoding and proof derivation can outlast the file read.
  // Recheck the same source after deriving a result; this is a bounded snapshot,
  // not an atomic transaction with the native writer's future appends.
  const finish = result => sourceUnchanged() ? result : empty('transcript-path-changed-after-read');

  const headRows = completeLines(head, 0, false);
  if (headRows.length === 0) return empty('session-meta-unavailable');
  const metaLine = parseRow(headRows[0]);
  const meta = metaLine?.type === 'session_meta' ? metaLine.payload : null;
  if (!meta || meta.id !== binding.sessionId || !text(meta.cwd) || !text(meta.cli_version)) {
    return empty('session-meta-mismatch');
  }
  if (!samePath(meta.cwd, binding.cwd)) return empty('session-cwd-mismatch');
  if (options.toolFailure) return finish({recentToolFailure: Boolean(toolFailureState.failed),
    failures: toolFailureState.failures, notices: toolFailureState.notices, windowTransition: toolFailureState.windowTransition});
  // v2 root rollouts can have a UUID suffix; children can be unsuffixed.
  // The shared session/tree ID must equal the bound thread, independently of
  // the filename suffix. Keep the native caller's thread/tree isolation and
  // all subsequent input/continuation checks. The retained cursor starts at
  // turn_context, so a preceding task_started need not remain in its window.
  if (options.pageSnapshot || retry || inputScan || capacitySourceCursor || options.compactHook) {
    if (!['cli', 'vscode', 'exec', 'appServer'].includes(meta.source)) return empty('capacity-retry-root-source-unproven');
    if (match[5] && meta.multi_agent_version !== 'v2') return empty('capacity-retry-subagent-rollout');
    if (meta.multi_agent_version === 'v2' && (meta.session_id !== binding.sessionId ||
        meta.thread_source === 'subagent' || meta.parent_thread_id != null || meta.agent_path != null)) {
      return empty('capacity-retry-root-source-unproven');
    }
  }

  if (options.pageSnapshot) return finish({pageSnapshot: true});
  if (longRecovery || inputScan?.adoptedAncestor || inputScan?.renewOrigin) {
    return {verify: publish => verifyLongInput({size: inputScan.rolloutEnd ?? Number(before.size), tailOffset, binding, scan: inputScan,
      identity, headHash: sha256(headRows[0].bytes), sourceRef: rolloutRef,
      transcriptPath, sourceUnchanged: expected => sourceUnchanged(expected) && samePath(realPath(defaultSessionsRoot()), sessionsRoot)}, publish)};
  }
  if (receiptMarker) {
    return finish({...empty('native-input-recovery-range-exceeded'), ...(recentInput ? {recentCapturedInput: recentInput} : {})});
  }
  if (hasUnterminatedRecord(tail) || retainedOrigin && tail.at(-1) !== 0x0a) return empty('unterminated-tail-record');
  const tailRows = completeLines(tail, tailOffset, tailOffset > 0 && !retainedOrigin);
  if ((retainedOrigin || requireReceiptPairs) && tailRows.some(row => row.bytes.length > MAX_TAIL_BYTES)) {
    return empty('native-input-recovery-record-too-large');
  }
  if (tailRows.length === 0) return empty('bounded-tail-unavailable');
  if (inputScan) {
    const evidence = scanNativeInputs(tailRows, tail, tailOffset, binding,
      requireReceiptPairs ? {...inputScan, requireReceiptPairs} : inputScan, identity,
      sha256(headRows[0].bytes), rolloutRef, null, beforeOrigin);
    return finish(requireReceiptPairs && tailOffset && evidence.reason === 'native-input-origin-unavailable'
      ? empty('native-input-recovery-range-exceeded') : evidence);
  }
  let recoveredInterruptOffsets = [], inputProof = null, associationRows = tailRows;
  if (options.retryInputScan) {
    const evidence = scanNativeInputs(tailRows, tail, tailOffset, binding, options.retryInputScan, identity,
      sha256(headRows[0].bytes), rolloutRef, null, beforeOrigin);
    if (evidence.state !== 'observed' || !evidence.latestInputReconciled) return finish(empty('native-input-evidence-changed'));
    recoveredInterruptOffsets = evidence.recoveredInterruptOffsets || [];
    inputProof = evidence;
    // Only the exact pairs just proved in this snapshot are host controls.
    // Keep both original rows in input evidence and out of execution attribution.
    const refresh = new Set(evidence.controls.filter(item =>
      (item.section === 'agents_md' || item.section === 'persistent_turn_budget') && item.messageSourceRef)
      .flatMap(item => [item.messageSourceRef, item.sourceRef]));
    if (refresh.size) associationRows = tailRows.filter(row => !refresh.has(`${rolloutRef}#byte=${row.offset}`));
  }
  const origin = retry ? retryOrigin(associationRows, binding, options.retryInputSha256, inputProof?.cursor) : -1;
  let association = retry ? continuationAssociation(associationRows, origin, binding, liveHost.host, options.retryInputSha256,
    rolloutRef, options.capturedInputHashes, accepted, recoveredInterruptOffsets, inputProof) : null;
  if (retry && inputProof && association.state !== 'observed') {
    const goal = goalContinuation(associationRows, binding, liveHost.host, options.retryInputSha256,
      rolloutRef, inputProof, accepted, recoveredInterruptOffsets);
    if (goal.state === 'observed') association = goal;
  }
  if (retry && inputProof && association.state !== 'observed') {
    const human = nativeHumanContinuation(associationRows, binding, liveHost.host, options.retryInputSha256,
      rolloutRef, inputProof, accepted, recoveredInterruptOffsets);
    if (human.state === 'observed') association = human;
  }
  if (proofOnly) return finish(association);
  if (association && association.state !== 'observed') return empty('current-host-turn-mismatch');
  binding = association ? {...binding, turnId: association.conditions.turnId, model: association.conditions.model} : execution;
  let currentTurn = null;
  let currentModel = null;
  let currentCwd = null;
  let currentRoot = null;
  let targetContext = null;
  let latestToken = null;
  let typedUsage = null;
  const responseIds = new Set();
  let requiresUsageModel = false;
  let diagnosticPair = null;
  // A rejected row removes the usable window, never the comparison
  // against earlier totals in this generation. This is not a sample.
  let counterReference = null;
  let requiresPairedUsage = Boolean(capacitySourceCursor || options.compactHook);
  let rebuildPending = false;
  let responseSpanBytes = 0;
  let latestInputAt = 0;
  let pendingGeneration = null;
  let compaction = null;
  let precedingWindowReport = null;
  let lastCompactionId = null;
  let sawEarlierCompaction = false;
  const generationEvents = [];
  const openCompactions = new Set(), openInputs = new Set();
  // A delegated turn can have a different root. Keep only item identifiers
  // until its first context supplies the root, including across lookbehind.
  const earlyInputs = [];
  let inputRoot = null;
  function trackInput(root, id, started) {
    if (root !== undefined && root !== inputRoot) return;
    if (started) openInputs.add(id);
    else if (id !== null) openInputs.delete(id);
  }
  const contextRows = beforeOrigin.length ? beforeOrigin.concat(tailRows) : tailRows;

  for (const [index, row] of contextRows.entries()) {
    const beforeAnchor = index < beforeOrigin.length;
    const line = parseRow(row);
    if (!line) {
      if (beforeAnchor) continue;
      return empty('invalid-complete-tail-record');
    }
    const event = line.type === 'event_msg' ? line.payload : null;
    const payloadType = event?.type;
    const completed = completedCompaction(line, binding.sessionId, binding.turnId);
    if (event?.turn_id === binding.turnId) {
      if (!beforeAnchor && (capacitySourceCursor || options.compactHook) && (payloadType === 'task_complete' || payloadType === 'turn_aborted')) {
        return empty('current-turn-not-observed-active');
      }
      if (event.thread_id === binding.sessionId && payloadType === 'item_started' &&
          event.item?.type === 'ContextCompaction') {
        if (!boundedText(event.item.id, 200)) return empty('invalid-compaction-start');
        openCompactions.add(event.item.id);
      }
      if (completed) openCompactions.delete(event.item.id);
    }
    // A bound start can precede its context, including in the retained
    // lookbehind. Outside that context require the explicit thread and turn.
    const inputItem = (payloadType === 'item_started' || payloadType === 'item_completed') &&
      event.item?.type === 'UserMessage';
    const inTurn = currentTurn === binding.turnId;
    if (inputItem && (inTurn || event.thread_id === binding.sessionId && event.turn_id === binding.turnId) &&
        turnIdsMatch(event, binding.sessionId, binding.turnId) &&
        (!Object.hasOwn(event, 'root_turn_id') || boundedText(event.root_turn_id, 200))) {
      const id = boundedText(event.item.id, 200) ? event.item.id : null;
      const started = payloadType === 'item_started';
      if (inputRoot === null) earlyInputs.push([event.root_turn_id, id, started]);
      else trackInput(event.root_turn_id, id, started);
    }
    if (beforeAnchor) continue;
    if (line.type === 'turn_context') {
      const payload = line.payload;
      if (!payload || !text(payload.turn_id) || !text(payload.cwd) || !text(payload.model)) {
        return empty('invalid-turn-context');
      }
      const root = Object.hasOwn(payload, 'root_turn_id') ? payload.root_turn_id : payload.turn_id;
      if (currentTurn !== payload.turn_id || currentRoot !== root || currentModel !== payload.model ||
          !currentCwd || !samePath(currentCwd, payload.cwd)) {
        lastCompactionId = null;
        sawEarlierCompaction = false;
        responseIds.clear();
        requiresUsageModel = false;
        counterReference = null;
      }
      currentTurn = payload.turn_id;
      currentModel = payload.model;
      currentCwd = payload.cwd;
      currentRoot = root;
      diagnosticPair = null;
      latestToken = null;
      typedUsage = null;
      rebuildPending = false;
      pendingGeneration = null;
      compaction = null;
      // This offset already identifies a new context. Older events may fall
      // outside a later bounded read and cannot describe this generation.
      generationEvents.length = 0;
      if (currentTurn === binding.turnId) {
        if (!boundedText(currentRoot, 200) || inputRoot !== null && currentRoot !== inputRoot) {
          return empty('turn-root-mismatch');
        }
        inputRoot = currentRoot;
        for (const input of earlyInputs) trackInput(...input);
        earlyInputs.length = 0;
        targetContext = {offset: row.offset, model: currentModel, cwd: currentCwd, at: Date.parse(line.timestamp)};
      }
      continue;
    }
    if (currentTurn !== binding.turnId) {
      // Earlier writes in this root rollout can establish that its usage
      // records are typed, even when the current turn has not reported one.
      if (line.type === 'token_usage_record' && boundedText(currentRoot, 200) &&
          nativeExecutionRecord(line, binding, currentTurn, currentRoot)) requiresPairedUsage = true;
      continue;
    }
    const responseType = line.type === 'response_item' ? line.payload?.type : null;
    // Additional input may arrive without a fresh turn_context or receipt.
    // A report from before the input cannot be paired across that boundary.
    if ((inputItem || payloadType === 'user_message' || responseType === 'message' && line.payload.role === 'user') &&
        executionIdsMatch(line.payload, binding.sessionId, currentTurn, currentRoot)) {
      // Keep the same execution's cumulative baseline for comparison only.
      // Neither this input nor repeated context metadata resets the counter.
      diagnosticPair = null;
      latestToken = null;
      typedUsage = null;
      const inputAt = Date.parse(line.timestamp);
      if (integer(inputAt)) latestInputAt = Math.max(latestInputAt, inputAt);
      pendingGeneration = 'user-input-awaiting-usage';
      generationEvents.push({kind: 'user-input', offset: row.offset});
      continue;
    }
    if (payloadType === 'context_compacted' || responseType === 'context_compaction' ||
        line.type === 'compacted' || completed) {
      responseIds.clear();
      counterReference = null;
      diagnosticPair = null;
      const rebuiltAt = completed && rebuildPending && latestToken && Date.parse(line.timestamp) <= now
        ? rebuiltSampleOffset(contextRows, index, binding, line) : null;
      if (!integer(rebuiltAt)) {
        latestToken = null;
        pendingGeneration = 'compaction';
      }
      rebuildPending = false;
      typedUsage = null;
      compaction = null;
      if (completed) {
        const {id} = line.payload.item;
        if (lastCompactionId !== null && lastCompactionId !== id) sawEarlierCompaction = true;
        lastCompactionId = id;
        const {started_at_ms: start, completed_at_ms: end} = line.payload;
        const completedAtMs = integer(end) && end <= Date.parse(line.timestamp) && end <= now ? end : null;
        compaction = {scope: 'current-turn-bounded-transcript', completedAtMs,
          durationMs: completedAtMs !== null && integer(start) && start <= end ? end - start : null,
          ...(integer(rebuiltAt) ? {sourceBytes: (contextRows[index + 1]?.offset ?? tailOffset + tail.length) - rebuiltAt} : {}),
          earlierDistinctCompletionObserved: sawEarlierCompaction,
          sourceRef: `${rolloutRef}#byte=${row.offset}`};
      }
      generationEvents.push({kind: 'compaction', offset: row.offset});
      continue;
    }
    if (payloadType === 'model_rerouted') {
      if (!executionIdsMatch(event, binding.sessionId, currentTurn, currentRoot)) continue;
      responseIds.clear();
      counterReference = null;
      diagnosticPair = null;
      latestToken = null;
      typedUsage = null;
      rebuildPending = false;
      compaction = null;
      lastCompactionId = null;
      sawEarlierCompaction = false;
      pendingGeneration = 'reroute';
      generationEvents.push({kind: 'reroute', offset: row.offset, toModel: line.payload?.to_model ?? null});
      if (text(line.payload?.to_model)) currentModel = line.payload.to_model;
      continue;
    }
    // Arrival order cannot make an older measurement cover newer input.
    if ((line.type === 'token_usage_record' || payloadType === 'token_count') &&
        Date.parse(line.timestamp) < latestInputAt) {
      if (line.type === 'token_usage_record') requiresPairedUsage = true;
      continue;
    }
    if (line.type === 'token_usage_record') {
      const at = Date.parse(line.timestamp);
      const prior = latestToken ?? diagnosticPair;
      const previousAt = typedUsage?.at ?? prior?.observedAtMs;
      const spanStart = at >= previousAt ? typedUsage?.offset ?? prior.offset : row.offset;
      requiresPairedUsage = true;
      // Older streams omit the model throughout. Once the current execution
      // names one, a response without a model can no longer disambiguate it.
      const owned = boundedText(currentRoot, 200) && integer(at) && at >= targetContext.at && at <= now &&
        (!prior || at >= prior.sampleAtMs) && nativeExecutionRecord(line, binding, currentTurn, currentRoot);
      if (owned && Object.hasOwn(line.payload, 'model')) requiresUsageModel = true;
      // Pin the exact usage row across the asynchronous window check. Its
      // offset, response ID and totals alone can survive a turn-count edit.
      typedUsage = owned && (!requiresUsageModel || line.payload.model === currentModel)
        ? {at, spanStart, offset: row.offset, usage: line.payload.usage, responseId: line.payload.response_id,
          threadCounts: line.payload.thread_token_usage, binding: row.offset + ':' + sha256(row.bytes)} : null;
      // A conflicting model cannot establish capacity, but its response
      // identity still belongs to this execution and generation.
      if (owned) {
        if (typedUsage && responseIds.has(typedUsage.responseId)) typedUsage.repeated = true;
        if (!typedUsage && boundedText(line.payload.model, 200) && !responseIds.has(line.payload.response_id)) {
          counterReference = markCounterConflict(counterReference, line.payload.usage);
        }
        responseIds.add(line.payload.response_id);
      }
      if (!typedUsage) {
        // Quarantine a fresh baseline only across a known, same-root model
        // conflict. It may describe the past after the active model returns.
        if (!owned || !boundedText(line.payload.model, 200)) diagnosticPair = null;
        latestToken = null;
      }
      pendingGeneration = 'native-response-usage-unmatched';
      continue;
    }
    if (payloadType !== 'token_count') continue;
    const responseUsage = typedUsage;
    typedUsage = null;
    if (!executionIdsMatch(event, binding.sessionId, currentTurn, currentRoot)) {
      diagnosticPair = null;
      latestToken = null;
      pendingGeneration = 'token-count-execution-mismatch';
      continue;
    }
    const info = line.payload?.info;
    if (!info) {
      diagnosticPair = null;
      latestToken = null;
      pendingGeneration = 'unknown-token-count';
      continue;
    }
    // The detailed format belongs to this execution, even when another
    // model produced its first full report. Preserve the format floor only,
    // never that model's values or a usable measurement.
    if (!counterReference && completeCounts(info.total_token_usage) &&
        executionIdsMatch(info, binding.sessionId, currentTurn, currentRoot)) {
      counterReference = {counterBasis: 'unconfirmed'};
    }
    if (!windowOwnerMatches(event, binding.sessionId, currentTurn, currentRoot, currentModel, responseUsage?.responseId)) {
      diagnosticPair = null;
      latestToken = null;
      pendingGeneration = 'token-count-execution-mismatch';
      continue;
    }
    const last = info.last_token_usage?.total_tokens;
    const cumulative = info.total_token_usage?.total_tokens;
    const window = info.model_context_window;
    const sampleAtMs = Date.parse(line.timestamp);
    if (!integer(last) || !integer(cumulative) || !integer(window) || window === 0 ||
        cumulative < last || last > window || !integer(sampleAtMs)) {
      diagnosticPair = null;
      latestToken = null;
      pendingGeneration = 'invalid-token-count';
      continue;
    }
    // Desktop reports a rebuilt window before proving completion.
    const beforeCompletion = !responseUsage && !capacitySourceCursor &&
      rebuiltSampleOffset(contextRows, index + 1, binding, null, tailOffset) !== null;
    if (options.compactHook && integer(line.ordinal) && index >= 2 && index + 1 < contextRows.length &&
        targetContext?.offset === contextRows[index - 2].offset) {
      const settings = parseRow(contextRows[index - 1]), at = Date.parse(settings?.timestamp);
      const next = parseRow(contextRows[index + 1]);
      if (parseRow(contextRows[index - 2]).ordinal === line.ordinal - 2 && settings?.ordinal === line.ordinal - 1 &&
          settings.type === 'event_msg' && settings.payload?.type === 'thread_settings_applied' && settings.payload.thread_id === binding.sessionId &&
          completedCompaction(next, binding.sessionId, binding.turnId) && next.ordinal === line.ordinal + 1 &&
          targetContext.at <= at && at <= sampleAtMs && sampleAtMs <= Date.parse(next.timestamp)) {
        precedingWindowReport = {completionRef: `${rolloutRef}#byte=${contextRows[index + 1].offset}`, windowTokens: window, lastResponseTokens: last};
      }
    }
    if (!beforeCompletion && requiresPairedUsage && (!responseUsage || responseUsage.at > sampleAtMs ||
        canonical(responseUsage.usage) !== canonical(info.last_token_usage))) {
      if (responseUsage) diagnosticPair = null;
      latestToken = null;
      pendingGeneration = 'native-response-usage-unmatched';
      continue;
    }
    rebuildPending ||= beforeCompletion;
    responseSpanBytes = row.offset - (responseUsage?.spanStart ?? latestToken?.offset ?? row.offset);
    // A model conflict can quarantine the last pair. Keep its counters as
    // a check against repeats and lost detail when this model returns.
    const predecessor = counterReference ?? latestToken ?? diagnosticPair;
    let counters = {};
    if (responseUsage && !responseUsage.repeated && completeCounts(info.total_token_usage)) {
      counterReference = advanceCounters(predecessor, responseUsage, info.total_token_usage, window);
      counters = {counterBasis: counterReference.counterBasis, usageBinding: responseUsage.binding};
    } else if (responseUsage && (responseUsage.repeated || predecessor?.counterBasis)) {
      counters = {counterBasis: 'unconfirmed'};
    }
    latestToken = {last, cumulative, window, observedAtMs: responseUsage?.at ?? sampleAtMs, offset: row.offset,
      sampleAtMs, ...counters, ...(responseUsage ? {typedUsageOffset: responseUsage.offset} : {}),
      ordinal: integer(line.ordinal) ? line.ordinal : null};
    diagnosticPair = responseUsage && requiresUsageModel ? latestToken : null;
    pendingGeneration = null;
  }

  if (!targetContext) return empty('current-turn-context-not-in-bounded-tail');
  if (currentTurn !== binding.turnId) return empty('current-turn-not-latest');
  if (!samePath(targetContext.cwd, binding.cwd) || !samePath(currentCwd, binding.cwd)) {
    return empty('turn-cwd-mismatch');
  }
  if (targetContext.model !== binding.model || currentModel !== binding.model) return empty('turn-model-mismatch');
  if (rebuildPending || openCompactions.size) return empty('compaction-in-progress');
  if (openInputs.size) return empty('user-input-in-progress');
  if (typedUsage?.repeated) return {...empty('native-window-counters-unconfirmed'), counterBasis: 'unconfirmed'};
  // A cursor-backed diagnostic may still show the paired report. Its caller
  // keeps the input range failure and forbids source release.
  if (missingTurnPrefix && !capacitySourceCursor && (latestToken || typedUsage || options.compactHook)) {
    return empty('current-turn-prefix-not-in-bounded-tail');
  }
  if (options.compactHook) {
    if (currentRoot !== binding.turnId || compaction?.completedAtMs == null || now - compaction.completedAtMs >= maxAgeMs)
      return empty('recent-root-compaction-unobserved');
    return finish({compaction, windowTokens: latestToken?.window ?? null, lastResponseTokens: latestToken?.last ?? null,
      precedingWindowReport: precedingWindowReport?.completionRef === compaction.sourceRef ? precedingWindowReport : null});
  }
  const pendingUsage = typedUsage && now - typedUsage.at < maxAgeMs
    ? {totalTokens: typedUsage.usage.total_tokens, observedAtMs: typedUsage.at,
      sourceRef: `${rolloutRef}#byte=${typedUsage.offset}`, binding: typedUsage.binding} : null;
  // Display the old pair for diagnosis only. It cannot bind a delayed
  // check or supply a reference window across a model conflict.
  const diagnosticOnly = pendingUsage && !latestToken && diagnosticPair;
  if (diagnosticOnly) latestToken = diagnosticPair;
  const unpaired = pendingUsage && (latestToken?.typedUsageOffset === undefined || now - latestToken.observedAtMs >= maxAgeMs);
  const sample = unpaired ? typedUsage : latestToken;
  if (!sample) return {...empty(pendingGeneration || 'current-turn-token-count-unavailable'),
    ...(compaction ? {compaction} : {})};
  const observedAtMs = sample.at ?? sample.observedAtMs;
  if (capacitySourceCursor && (!integer(targetContext.at) || targetContext.at > observedAtMs)) {
    return empty('token-count-precedes-turn-context');
  }
  if (observedAtMs > now || latestToken?.sampleAtMs > now) return empty('token-count-from-future');
  const validUntilMs = observedAtMs + maxAgeMs;
  if (!Number.isSafeInteger(validUntilMs) || validUntilMs <= now) {
    return {...empty('token-count-expired'), observedAtMs,
      validUntilMs: Number.isSafeInteger(validUntilMs) ? validUntilMs : null,
      sampleAgeMs: now - observedAtMs};
  }

  const conditions = {
    threadId: meta.id,
    turnId: binding.turnId,
    hostVersion: liveHost.host?.hostVersion ?? null,
    model: binding.model,
    contextGeneration: sha({threadId: meta.id, turnId: binding.turnId,
      recordedHostVersion: meta.cli_version, currentHost: liveHost.host && {
        threadId: liveHost.host.threadId, turnId: liveHost.host.turnId,
        model: liveHost.host.model, hostVersion: liveHost.host.hostVersion,
      },
      model: binding.model, sourceIdentity: {dev: identity.dev, ino: identity.ino},
      windowTokens: unpaired ? null : latestToken.window, turnContextOffset: targetContext.offset, generationEvents}),
  };
  const sourceRef = `${rolloutRef}#byte=${sample.offset}`;
  const observationId = sha({conditions, identity, latestToken: sample, sourceRef,
    recordedHostVersion: meta.cli_version, hostSourceRef: liveHost.host?.sourceRef ?? null});
  const basis = {conditions, observationId, sourceRef, observedAtMs, validUntilMs, ...(compaction ? {compaction} : {}),
    ...(retainedOrigin ? {inputVerificationRemainingBytes: remainingBytes,
      responseSpanSourceBytes: Math.max(pendingUsage ? typedUsage.offset - typedUsage.spanStart : responseSpanBytes,
        tailOffset + tail.length - (pendingUsage ? typedUsage.offset : latestToken.offset))} : {})};
  // Even fileless work can size its next span against the scoped use.
  // A null window has its own generation. Never promote it to a pair.
  if (unpaired) return finish({...empty('native-window-report-pending'), pendingUsage, ...basis});
  return finish({
    ...basis, state: 'observed', reason: pendingUsage ? 'previous-paired-response' : 'native-last-response-boundary',
    lastResponseTokens: latestToken.last,
    lastResponseScope: pendingUsage ? 'paired-response-before-pending-window' : 'last-native-response-boundary',
    ...(pendingUsage ? {pendingUsage} : {}),
    cumulativeTokens: latestToken.cumulative, cumulativeScope: 'session-cumulative-not-occupancy',
    windowTokens: latestToken.window, sampleAgeMs: now - observedAtMs, recordedHostVersion: meta.cli_version,
    ...(latestToken.typedUsageOffset !== undefined ? {typedUsageSourceRef: `${rolloutRef}#byte=${latestToken.typedUsageOffset}`} : {}),
    ...(latestToken.counterBasis ? {counterBasis: latestToken.counterBasis,
      ...(!diagnosticOnly && latestToken.counterBasis !== 'unconfirmed' ? {pairedUsageBinding: latestToken.usageBinding} : {})} : {}),
    hostSourceRef: liveHost.host?.sourceRef ?? null,
    ...(association ? {turnAssociation: association} : {}),
  });
}

module.exports = {observeNativeTranscript, associateNativeTurn, inspectNativeInputs, inspectNativeRolloutRotation, beyondRetainedRange,
  readNativeRolloutAncestor, advanceAdoptedChainProof, validAdoptedProofShape, toolRecoveryNotice};
