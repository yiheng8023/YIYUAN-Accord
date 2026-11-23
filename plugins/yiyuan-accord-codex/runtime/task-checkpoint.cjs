'use strict';

// Local task evidence and native input recovery. This neither grants
// authority nor supplies the host's executor, semantic judgment or sandbox.
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const crypto = require('node:crypto');
const {TextDecoder} = require('node:util');

// Keep optional reader code with this process's loaded runtime generation.
// A long-lived MCP may outlive its old package directory during native update.
// Loading code here performs no transcript read; missing optional code is still
// reported only when a context operation actually needs it.
let nativeContextReader, nativeTurnAssociation, nativeInputReader, nativeContextLoadError, toolRecoveryNotice;
try { ({observeNativeTranscript: nativeContextReader, associateNativeTurn: nativeTurnAssociation,
  inspectNativeInputs: nativeInputReader, toolRecoveryNotice} = require('./codex-context.cjs')); }
catch (error) { nativeContextLoadError = error; }
const sha = (value) => crypto.createHash('sha256').update(value).digest('hex');
const canonical = (value) => JSON.stringify(value, function (_, child) {
  return child && typeof child === 'object' && !Array.isArray(child)
    ? Object.fromEntries(Object.keys(child).sort().map((key) => [key, child[key]])) : child;
});
const samePath = (left, right) => process.platform === 'win32'
  ? left.toLowerCase() === right.toLowerCase() : left === right;
const fail = (message) => { throw new Error(message); };
// Only failures made here carry diagnostics; caller-owned Error properties are
// never evidence. Values are finite built-in reader codes, not exception text.
const nativeInputFailures = new WeakMap();
const nativeInputReaderReasons = new Set((
  'accepted-execution-fields-invalid binding-missing bounded-tail-unavailable ' +
  'capacity-retry-accepted-execution-unavailable capacity-retry-context-mismatch ' +
  'capacity-retry-current-turn-unproven capacity-retry-failure-unproven capacity-retry-input-hash-missing ' +
  'capacity-retry-input-or-interruption-conflict capacity-retry-order-conflict capacity-retry-original-input-unavailable ' +
  'capacity-retry-root-source-unproven capacity-retry-start-unproven capacity-retry-subagent-rollout capacity-retry-turn-conflict ' +
  'native-tool-continuation-unproven ' +
  'current-host-fields-invalid current-host-model-mismatch current-host-thread-mismatch current-host-turn-mismatch ' +
  'current-turn-context-not-in-bounded-tail current-turn-not-latest invalid-complete-tail-record invalid-turn-context ' +
  'native-captured-input-prefix-incomplete native-captured-input-prefix-mismatch native-input-basis-unavailable ' +
  'native-input-context-conflict native-input-control-needs-reconciliation native-input-control-unrecognized ' +
  'native-input-current-host-conflict native-input-current-turn-conflict native-input-evidence-changed ' +
  'native-input-origin-unavailable native-input-reader-unavailable native-source-part-unsupported native-source-record-unavailable ' +
  'native-input-recovery-range-exceeded native-input-recovery-record-too-large ' +
  'noncanonical-rollout-path observation-time-invalid rollout-thread-identity-mismatch session-cwd-mismatch ' +
  'session-meta-mismatch session-meta-unavailable token-count-expired token-count-from-future transcript-changed-before-read ' +
  'transcript-changed-during-read transcript-empty-or-too-large transcript-not-regular-file transcript-outside-sessions-root ' +
  'transcript-path-changed-after-read transcript-read-failed transcript-unavailable turn-cwd-mismatch turn-model-mismatch ' +
  'unterminated-tail-record').split(' '));
function nativeInputDiagnostic(error) {
  const value = nativeInputFailures.get(error);
  return value ? {...value} : null;
}
function failNativeInput(stage, reason, turnConflict = false) {
  const error = new Error(turnConflict ? 'native-call-turn-conflict' : 'native-input-evidence-unavailable');
  nativeInputFailures.set(error, Object.freeze({
    stage: stage === 'commit-recheck' ? 'commit-recheck' : 'initial-validation',
    readerReason: nativeInputReaderReasons.has(reason) ? reason : 'reader-reason-unavailable'}));
  throw error;
}
const text = (value) => typeof value === 'string' && value.trim().length > 0;
const needsInput = (input) => input?.needsNativeReplay || input?.needsResumeReconciliation;
const INPUT_RECEIPT_LIMIT = 8 * 1024 * 1024;

function present(file) {
  try { fs.lstatSync(file); return true; }
  catch (error) { if (error.code === 'ENOENT') return false; throw error; }
}

function regular(file, limit = 8 * 1024 * 1024, observeStat = null) {
  const stat = fs.lstatSync(file);
  if (!stat.isFile() || stat.isSymbolicLink() || stat.size > limit ||
      !samePath(fs.realpathSync(file), path.resolve(file))) fail('unsafe-or-oversize-file');
  const bytes = fs.readFileSync(file);
  if (observeStat) observeStat(stat);
  return bytes;
}

function parseJsonBytes(bytes) {
  return JSON.parse(new TextDecoder('utf-8', {fatal: true, ignoreBOM: true}).decode(bytes));
}

function jsonObject(bytes) {
  const value = parseJsonBytes(bytes);
  if (!value || typeof value !== 'object' || Array.isArray(value)) fail('invalid-state-object');
  return value;
}
const readJson = (file, limit = 128 * 1024) => jsonObject(regular(file, limit));

function atomic(file, value, limit = 128 * 1024, beforeRename = null) {
  const encoded = Buffer.isBuffer(value) ? value : JSON.stringify(value);
  if (Buffer.byteLength(encoded) > limit) fail('oversize-state-object');
  const temporary = `${file}.${crypto.randomUUID()}.tmp`;
  let descriptor = null;
  try {
    descriptor = fs.openSync(temporary, 'wx', 0o600);
    fs.writeFileSync(descriptor, encoded);
    fs.fsyncSync(descriptor);
    fs.closeSync(descriptor);
    descriptor = null;
    if (fs.existsSync(file)) regular(file, limit);
    if (beforeRename) beforeRename();
    fs.renameSync(temporary, file);
  } finally {
    if (descriptor !== null) fs.closeSync(descriptor);
    if (fs.existsSync(temporary)) fs.unlinkSync(temporary);
  }
}

function location(session, cwd, create = false) {
  if (!text(session) || session.length > 200 || !path.isAbsolute(cwd || '')) fail('unbound-session');
  const root = fs.realpathSync(cwd);
  if (!fs.statSync(root).isDirectory()) fail('unbound-workspace');
  const id = sha(canonical({session, cwd: process.platform === 'win32' ? root.toLowerCase() : root}));
  const workspaceId = sha(process.platform === 'win32' ? root.toLowerCase() : root);
  const relevant = (base) => {
    if (!present(base)) return false;
    if (!samePath(fs.realpathSync(base), base) || fs.lstatSync(base).isSymbolicLink()) fail('unsafe-state-directory');
    return [`${id}.input.json`, `${id}.input.json.lock`, `${id}.state.json`, `${id}.lock`, `${id}.lock.recovery`,
            `${id}.input-failure.json`, `${id}.retired-input-ack.json`, `${workspaceId}.workspace-input-failure.json`]
      .some((name) => present(path.join(base, name)));
  };
  const override = process.env.YIYUAN_ACCORD_TASK_STATE_DIR;
  let base = path.resolve(override || path.join(os.homedir(), '.yiyuan-accord', 'task-state'));
  let kind = override ? 'explicit-directory' : 'durable-user-data';
  if (!override) {
    const legacy = path.resolve(os.tmpdir(), 'yiyuan-accord-tasks');
    if (!samePath(base, legacy) && relevant(legacy)) {
      if (relevant(base)) fail('conflicting-state-locations');
      // Preserve exact-session legacy state; discovery does not migrate, merge
      // or adopt another task. Its temporary lifetime remains explicit.
      base = legacy;
      kind = 'legacy-temporary';
    }
  }
  if (create) {
    // Validate the existing ancestor before recursive creation; checking only
    // afterwards could already have written through a redirected parent.
    let ancestor = base;
    while (!fs.existsSync(ancestor) && path.dirname(ancestor) !== ancestor) ancestor = path.dirname(ancestor);
    if (!fs.statSync(ancestor).isDirectory() || fs.lstatSync(ancestor).isSymbolicLink() ||
        !samePath(fs.realpathSync(ancestor), ancestor)) fail('unsafe-state-directory');
    fs.mkdirSync(base, {recursive: true, mode: 0o700});
  }
  if (!present(base)) return null;
  if (!samePath(fs.realpathSync(base), base) || fs.lstatSync(base).isSymbolicLink()) fail('unsafe-state-directory');
  return {root, input: path.join(base, `${id}.input.json`),
          state: path.join(base, `${id}.state.json`), lock: path.join(base, `${id}.lock`),
          failure: path.join(base, `${id}.input-failure.json`),
           retiredAck: path.join(base, `${id}.retired-input-ack.json`),
          workspaceFailure: path.join(base, `${workspaceId}.workspace-input-failure.json`),
          storage: {path: base, kind}};
}

// Failure publication must not take the input lock that just failed. These
// small watermarks remain until the owning state directory is safely retired;
// deleting a shared workspace watermark could revive another session's input.
function markInputFailure(where, workspace = false) {
  atomic(workspace ? where.workspaceFailure : where.failure,
         {schema: 1, generation: crypto.randomUUID()});
}

function inputFailures(where, read = readJson, exists = fs.existsSync) {
  const failures = {};
  for (const [key, file] of [['session', where.failure], ['workspace', where.workspaceFailure]]) {
    if (exists(file)) {
      const marker = read(file);
      if (marker.schema !== 1 || !text(marker.generation)) fail('invalid-input-failure-watermark');
      failures[key] = marker.generation;
    }
  }
  return failures;
}
function retiredFailures(where, read = readJson, exists = fs.existsSync) {
  if (!exists(where.retiredAck)) return {};
  const ack = read(where.retiredAck);
  if (ack.schema !== 1 || !ack.failures || typeof ack.failures !== 'object' || Array.isArray(ack.failures) ||
      Object.keys(ack.failures).some(k => !['session', 'workspace'].includes(k) || !text(ack.failures[k])))
    fail('invalid-retired-input-ack');
  return ack.failures;
}
function readInput(where, read = readJson, exists = fs.existsSync) {
  const input = exists(where.input) ? read(where.input, INPUT_RECEIPT_LIMIT) : null;
  const failures = inputFailures(where, read, exists);
  if (!input) {
    if (Object.keys(failures).length === 0) return null;
    if (canonical(retiredFailures(where, read, exists)) === canonical(failures)) return null;
  }
  if (canonical(input?.failures || {}) === canonical(failures)) return input;
  // The recovery token changes even if no receipt could be written. A stale
  // replay cannot acknowledge a later loss merely because the old epoch stayed.
  return {...input, epoch: sha(canonical({receiptEpoch: input?.epoch || null, failures})),
          needsNativeReplay: true, failures};
}

function retainedInputs(input) {
  if (!Object.hasOwn(input || {}, 'nativeInputs')) return null;
  const entries = input.nativeInputs;
  if (!Array.isArray(entries) || entries.some((entry) => !entry || !text(entry.epoch) ||
      typeof entry.prompt !== 'string' || entry.promptSha256 !== sha(entry.prompt) ||
      Object.hasOwn(entry, 'recoveryEpoch') && (entry.source !== 'retained-native-replay' ||
        entry.recoveryEpoch !== null && !text(entry.recoveryEpoch)) ||
      !['native-input-event', 'retained-native-replay', 'reconciled-native-input'].includes(entry.source) ||
      entry.source === 'reconciled-native-input' && (!text(entry.nativeEvidence?.sourceRef) ||
        !/^[a-f0-9]{64}$/.test(entry.nativeEvidence?.recordSha256 || '')))) fail('invalid-retained-input');
  return entries;
}

// Recovery evidence only. Paging does not reconcile current input or grant access
// to another session, attachments, work progress or unrecorded earlier history.
function readNativeInput(request, input) {
  if (Object.hasOwn(request, 'expectedReceiptEpoch') && request.expectedReceiptEpoch !== input.epoch) {
    fail('captured-input-basis-changed');
  }
  const entries = retainedInputs(input);
  const result = {available: entries !== null, coverage: entries?.some(item => item.source === 'reconciled-native-input')
    ? 'captured-native-input-records' : 'captured-hook-inputs-only',
    receiptEpoch: input.epoch, count: entries?.length || 0, entries: [], next: null,
    inputStatus: {needsNativeReplay: input.needsNativeReplay === true,
      needsResumeReconciliation: input.needsResumeReconciliation === true, interrupted: input.interrupted === true}};
  if (entries === null) return result;
  let index = request.index ?? 0;
  let offset = request.offset ?? 0;
  let remaining = request.maxChars ?? 4000;
  if (![index, offset, remaining].every(Number.isSafeInteger) || index < 0 || index > entries.length ||
      offset < 0 || remaining < 1 || remaining > 16000 || index === entries.length && offset !== 0) fail('invalid-input-page');
  while (index < entries.length && remaining > 0 && result.entries.length < 20) {
    const entry = entries[index];
    const characters = Array.from(entry.prompt);
    if (offset > characters.length) fail('invalid-input-page');
    const content = characters.slice(offset, offset + remaining);
    result.entries.push({index, epoch: entry.epoch, turnId: entry.turnId, source: entry.source,
      ...(Object.hasOwn(entry, 'recoveryEpoch') ? {recoveryEpoch: entry.recoveryEpoch} : {}),
      ...(entry.nativeEvidence?.sourceCategory ? {sourceCategory: entry.nativeEvidence.sourceCategory,
        controlDisposition: entry.nativeEvidence.controlDisposition,
        ...(entry.nativeEvidence.sourceContextId ? {sourceContextId: entry.nativeEvidence.sourceContextId} : {}),
        ...(Number.isSafeInteger(entry.nativeEvidence.userInputOrder) ? {userInputOrder: entry.nativeEvidence.userInputOrder} : {})} : {}),
      promptSha256: entry.promptSha256, totalChars: characters.length, offset, text: content.join('')});
    remaining -= content.length;
    offset += content.length;
    if (offset === characters.length) { index++; offset = 0; }
  }
  if (index < entries.length) result.next = {index, offset, expectedReceiptEpoch: input.epoch};
  return result;
}

// Recovery text is observational: do not require write permission just to read
// it. Reject overlapping publication or changed input/failure evidence instead
// of acquiring write locks. This snapshot never reconciles or authorizes work.
function readNativeInputSnapshot(request, where) {
  const idle = () => {
    if (fs.existsSync(where.lock) || fs.existsSync(where.input + '.lock')) fail('input-read-busy');
  };
  const read = () => {
    idle();
    const input = readInput(where);
    const state = request.sourcePart && !input?.nativeInputReconciliation?.cursor && fs.existsSync(where.state)
      ? readJson(where.state) : null;
    idle();
    if (!input) fail('native-user-input-receipt-missing');
    return {input, state};
  };
  const snapshot = read(), {input, state} = snapshot;
  let result;
  if (Object.hasOwn(request, 'sourcePart')) {
    const selected = request.sourcePart, cursor = selected?.evidenceCursor;
    if (!selected || typeof selected !== 'object' || Array.isArray(selected) ||
        Object.keys(selected).sort().join(',') !== 'evidenceCursor,partIndex,recordOffset,recordSha256' ||
        !Number.isSafeInteger(selected.partIndex) || selected.partIndex < 0 ||
        !Number.isSafeInteger(selected.recordOffset) || selected.recordOffset < 0 ||
        !/^[a-f0-9]{64}$/.test(selected.recordSha256) || !cursor || typeof cursor !== 'object' || Array.isArray(cursor) ||
        Object.keys(cursor).sort().join(',') !== 'anchorOffset,endOffset,headSha256,prefixSha256,signalsSha256,sourceId' ||
        !text(cursor.sourceId) || cursor.sourceId.length > 200 ||
        !Number.isSafeInteger(cursor.anchorOffset) || cursor.anchorOffset < 0 ||
        !Number.isSafeInteger(cursor.endOffset) || cursor.endOffset < cursor.anchorOffset ||
        !['headSha256', 'prefixSha256', 'signalsSha256'].every(key => /^[a-f0-9]{64}$/.test(cursor[key]))) {
      fail('invalid-native-source-selection');
    }
    if (Object.hasOwn(request, 'index') || request.expectedReceiptEpoch !== input.epoch) fail('native-source-read-basis-required');
    const evidence = inputEvidence(input, request, request.sourcePart.evidenceCursor, request.sourcePart, state);
    if (evidence.state !== 'observed') fail(evidence.reason || 'native-source-read-unavailable');
    result = projectSourcePart(request, input, evidence);
  } else result = readNativeInput(request, input);
  if (canonical(snapshot) !== canonical(read())) fail('input-changed-during-read');
  return result;
}

function projectSourcePart(request, input, evidence) {
  const {text: content, image, record, ...part} = evidence.selectedPart;
  const result = {available: true, coverage: 'bound-native-source-part', receiptEpoch: input.epoch,
    record, part, next: null, sourceReleaseAllowed: false};
  if (record.parts.some(item => item.type === 'image') && Buffer.byteLength(JSON.stringify(record)) > 32 * 1024) {
    const {turnId, sourceRef, recordOffset, recordSha256} = record;
    result.record = {turnId, sourceRef, recordOffset, recordSha256, partCount: record.parts.length};
  }
  if (image) result.imageContent = image;
  else {
    const characters = [...content], offset = request.offset ?? 0, limit = request.maxChars ?? 4000;
    if (!Number.isSafeInteger(offset) || offset < 0 || offset > characters.length ||
        !Number.isSafeInteger(limit) || limit < 1 || limit > 16000) fail('invalid-input-page');
    result.text = characters.slice(offset, offset + limit).join('');
    result.textComplete = offset + limit >= characters.length;
    if (!result.textComplete) result.next = {sourcePart: request.sourcePart, offset: offset + limit,
      maxChars: limit, expectedReceiptEpoch: input.epoch};
  }
  return result;
}

function nativeContextSource(event) {
  if (!text(event.transcript_path) || !path.isAbsolute(event.transcript_path) ||
      !text(event.session_id) || !text(event.turn_id) || !text(event.model) || !text(event.cwd)) return null;
  return {transcriptPath: event.transcript_path, sessionId: event.session_id,
    turnId: event.turn_id, cwd: event.cwd, model: event.model};
}

function observeStoredContext(input, request, now = Date.now(), state = null) {
  if (!input || needsInput(input) || input.interrupted || !input.nativeContextSource) {
    return {state: 'unknown', reason: 'current-native-context-source-unavailable',
      scope: 'native-last-response-context-basis', sourceReleaseAllowed: false};
  }
  if (nativeContextLoadError) throw nativeContextLoadError;
  if (typeof nativeContextReader !== 'function') fail('native-context-reader-unavailable');
  if (request.currentHost && (input.inputSource === 'retained-native-replay' || input.nativeInputReconciliation ||
      request.currentHost.turnId !== input.nativeContextSource.turnId || checkpointOriginProof(input, request, state))) {
    const evidence = inputEvidence(input, request, null, null, state), proof = turnProofBasis(input, request, evidence, state);
    if (!proof || evidence.state !== 'observed' || !evidence.latestInputReconciled || !evidence.latestNativeInputsComplete) {
      const execution = retryBinding(input, request);
      const reason = evidence.reason === 'native-input-recovery-range-exceeded'
        ? evidence.reason : 'current-native-input-or-execution-basis-unavailable';
      return {state: 'unknown', reason: execution && request.currentHost.turnId !== execution.turnId
          ? 'current-host-turn-mismatch' : reason,
        scope: 'native-last-response-context-basis', sourceReleaseAllowed: false};
    }
    return nativeContextReader(proof.binding, {now, maxAgeMs: request.maxAgeMs ?? 30000,
      retryInputSha256: proof.promptHash, capturedInputHashes: proof.captured,
      acceptedExecution: proof.acceptedExecution, retryInputScan: proof.sourceScan, currentHost: request.currentHost});
  }
  return nativeContextReader(input.nativeContextSource, {now, maxAgeMs: request.maxAgeMs ?? 30000,
    ...(Object.hasOwn(request, 'currentHost') ? {currentHost: request.currentHost} : {})});
}

function inputWindowPressure(observation) {
  const remaining = observation?.inputVerificationRemainingBytes;
  if (observation?.compaction?.sourceBytes >= remaining) return 'last-rebuild-would-exhaust-input-verification-window';
  if (observation?.responseSpanSourceBytes >= remaining) return 'response-span-would-exhaust-input-verification-window';
  return null;
}

function readNativeContextSnapshot(request, where) {
  const read = () => {
    if (fs.existsSync(where.lock) || fs.existsSync(where.input + '.lock')) fail('input-read-busy');
    const input = readInput(where);
    if (!input) fail('native-user-input-receipt-missing');
    const state = request.currentHost && !input.nativeInputReconciliation?.cursor && fs.existsSync(where.state)
      ? readJson(where.state) : null;
    if (fs.existsSync(where.lock) || fs.existsSync(where.input + '.lock')) fail('input-read-busy');
    return {input, state};
  };
  const snapshot = read(), {input, state} = snapshot;
  const observation = observeStoredContext(input, request, Date.now(), state);
  let capacityObservation;
  if (observation.reason === 'native-input-recovery-range-exceeded') {
    // The input basis is still unverified. A current-turn sample may inform
    // recovery planning, but cannot stand in for this observation or assessment.
    const execution = retryBinding(input, request);
    const cursor = retainedOriginCursor(input, request, state);
    const origin = inputBasis(input)?.source;
    if (cursor && execution && origin && samePath(execution.transcriptPath, origin.transcriptPath)) {
      const sample = nativeContextReader(execution, {now: Date.now(), maxAgeMs: request.maxAgeMs ?? 30000,
        currentHost: request.currentHost, capacitySourceCursor: cursor});
      capacityObservation = {...sample, scope: 'native-last-response-capacity-only', sourceReleaseAllowed: false};
    }
  }
  if (canonical(snapshot) !== canonical(read())) fail('input-changed-during-read');
  const remaining = observation.inputVerificationRemainingBytes;
  const atLimit = remaining === 0 || observation.reason === 'native-input-recovery-range-exceeded';
  const recoveryAdvice = atLimit ? 'Keep source recovery. Inspect with includeNativeInputs for a possible recentCapturedInput, then read its original receipt entry by epoch and index. Check other inputs, pauses, prior authority and pending effects through the owner host before dependent work.'
    : inputWindowPressure(observation) ? 'Another response or rebuild of the observed size would exhaust input verification. Preserve pauses and pending effects. Prepare a fresh carrier for authorized unfinished work and verify takeover before releasing the source.' : null;
  return {...observation, epoch: input.epoch, sourceReleaseAllowed: false,
    ...(capacityObservation ? {capacityObservation} : {}), ...(recoveryAdvice ? {recoveryAdvice} : {})};
}

function relativeName(name) {
  if (!text(name) || path.isAbsolute(name) || process.platform === 'win32' && path.win32.parse(name).root ||
      name.split(/[\\/]/).some((part) => part === '.' || part === '..' || !part)) {
    fail('reference-must-be-workspace-relative');
  }
}

function relative(root, name) {
  relativeName(name);
  const file = path.resolve(root, name);
  if (file === root || !file.startsWith(root + path.sep)) fail('reference-outside-workspace');
  // Also reject a symlink in a parent of a not-yet-created output.
  let existing = file;
  while (!fs.existsSync(existing)) {
    existing = path.dirname(existing);
  }
  if (!samePath(fs.realpathSync(existing), existing)) fail('unsafe-reference-parent');
  return file;
}

function snapshot(root, name) {
  const file = relative(root, name);
  if (!fs.existsSync(file)) return {current: {present: false}};
  const stat = fs.lstatSync(file);
  if (stat.isSymbolicLink()) fail('unsafe-reference');
  if (!stat.isFile()) fail('reference-is-not-a-file');
  const bytes = regular(file);
  return {current: {present: true, sha256: sha(bytes)}, bytes};
}

const fingerprint = (root, name) => snapshot(root, name).current;

function pointer(value, key) {
  if (key === '') return {present: true, value};
  if (!key.startsWith('/') || /~(?![01])/.test(key)) fail('invalid-json-pointer');
  for (const part of key.slice(1).split('/').map((item) => item.replace(/~1/g, '/').replace(/~0/g, '~'))) {
    if (!value || typeof value !== 'object' || !Object.hasOwn(value, part)) return {present: false};
    value = value[part];
  }
  return {present: true, value};
}

function unresolvedConditions(value) {
  if (!Array.isArray(value) || value.length > 32 ||
      value.some((item) => !text(item) || item.length > 2048) ||
      new Set(value.map((item) => item.trim())).size !== value.length) fail('invalid-unresolved-conditions');
  return value;
}

function savedUnresolved(state) {
  return unresolvedConditions(state && Object.hasOwn(state, 'unresolved') ? state.unresolved : []);
}

function validateOutputCheck(output) {
  if (!output || !text(output.path) ||
      Object.keys(output).some((key) => !['path', 'sha256', 'json'].includes(key))) fail('invalid-output-check');
  relativeName(output.path);
  if (Object.hasOwn(output, 'sha256') && !/^[a-f0-9]{64}$/.test(output.sha256)) fail('invalid-output-hash');
  if (Object.hasOwn(output, 'json') && (!output.json || typeof output.json !== 'object' || Array.isArray(output.json))) {
    fail('invalid-output-json-check');
  }
  for (const key of Object.keys(output.json || {})) pointer({}, key);
}

function inspect(where, state) {
  const unresolved = savedUnresolved(state);
  const inputs = state.inputs.map((input) => {
    const current = fingerprint(where.root, input.path);
    return {path: input.path, current, unchanged: canonical(current) === canonical(input.observed)};
  });
  const outputs = state.outputs.map((output) => {
    const {current, bytes} = snapshot(where.root, output.path);
    let matched = current.present;
    if (matched && output.sha256) matched = current.sha256 === output.sha256;
    if (matched && output.json) {
      try {
        let finite = true;
        const parsed = parseJsonBytes(bytes);
        const pending = [parsed];
        while (pending.length && finite) {
          const value = pending.pop();
          if (typeof value === 'number') finite = Number.isFinite(value);
          else if (value && typeof value === 'object') {
            for (const key of Object.keys(value)) pending.push(value[key]);
          }
        }
        matched = finite && Object.entries(output.json).every(([key, expected]) => {
          const found = pointer(parsed, key);
          return found.present && canonical(found.value) === canonical(expected);
        });
      } catch (error) {
        if (error instanceof SyntaxError || error.code === 'ERR_ENCODING_INVALID_ENCODED_DATA') matched = false;
        else throw error;
      }
    }
    return {path: output.path, current, matched};
  });
  // Hashes and predicates describe one read per file. Recheck after collection
  // so a producer changing an earlier file cannot pass using mixed observations.
  // This detects observed drift; it does not lock external writers or provide a
  // transactional workspace snapshot. Check inputs last, after output reads.
  for (const [items, flag] of [[outputs, 'matched'], [inputs, 'unchanged']]) {
    for (const item of items) {
      item.stable = canonical(fingerprint(where.root, item.path)) === canonical(item.current);
      item[flag] = item[flag] && item.stable;
    }
  }
  return {status: inputs.some((item) => !item.unchanged) ? 'stale-inputs'
    : outputs.some((item) => !item.matched) ? 'incomplete'
      : unresolved.length ? 'unresolved' : 'verified-local', inputs, outputs, unresolved};
}

// Inspection failures are diagnostics for status, pause and explicit cancellation.
// Binding and successful completion still require strict inspection; this never
// upgrades an unreadable result or relaxes state/input concurrency checks.
function inspectDiagnostic(where, state) {
  try { return inspect(where, state); }
  catch (error) {
    return {status: 'inspection-unavailable', error: String(error.code || error.message).slice(0, 512)};
  }
}

function locked(where, callback, wait = false, retainOnFailure = false) {
  let fd;
  let keepLock = false;
  const deadline = Date.now() + 500;
  while (fd === undefined) {
    try { fd = fs.openSync(where.lock, 'wx', 0o600); }
    catch (error) {
      if (!wait || error.code !== 'EEXIST' || Date.now() >= deadline) throw error;
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10);
    }
  }
  try {
    fs.writeSync(fd, JSON.stringify({pid: process.pid}));
    return callback();
  } catch (error) {
    keepLock = retainOnFailure && error.inputPublicationFailed === true;
    throw error;
  } finally {
    fs.closeSync(fd);
    if (!keepLock) fs.unlinkSync(where.lock);
  }
}

// Only short receipt/state publication sections hold this lock. Expensive file
// inspection never delays input invalidation. Lock order is state then input;
// native input handling never takes the state lock.
const inputLocked = (where, callback, retainOnFailure = false, wait = true) =>
  locked({...where, lock: where.input + '.lock'}, callback, wait, retainOnFailure);
function publishInput(where, input, beforeRename = null) {
  let preconditionFailed = false;
  try {
    atomic(where.input, input, INPUT_RECEIPT_LIMIT, beforeRename && (() => {
      try { beforeRename(); }
      catch (error) { preconditionFailed = true; throw error; }
    }));
    if (fs.existsSync(where.retiredAck)) fs.unlinkSync(where.retiredAck);
  }
  catch (error) { error.inputPublicationFailed = !preconditionFailed; throw error; }
}
function inputBasis(input) {
  if (input?.nativeInputBasis) return input.nativeInputBasis;
  if (!input?.nativeContextSource) return null;
  const entries = retainedInputs(input);
  const original = input.inputSource === 'retained-native-replay'
    ? entries?.findLast(item => item.source === 'native-input-event')
    : entries?.findLast(item => item.promptSha256 === input.promptSha256 && item.source !== 'retained-native-replay');
  if (!original || !text(original.turnId)) return null;
  return {source: {...input.nativeContextSource, turnId: original.turnId,
    model: original.turnId === input.nativeContextSource.turnId ? input.nativeContextSource.model : null},
    anchorEpoch: original.epoch, promptSha256: original.promptSha256};
}
// Private checkpoint evidence is only a locator for the existing bounded
// verifier. It never adopts input, renews authority, or moves the origin anchor.
function checkpointOriginProof(input, request, state) {
  const proof = state?.nativeInputOriginProof;
  if (proof === undefined) return null;
  const cursor = proof?.cursor, basis = proof?.inputBasis, source = basis?.source;
  const keys = value => value && typeof value === 'object' && !Array.isArray(value) ? Object.keys(value).sort().join(',') : '';
  if (state.schema !== 1 || !Number.isSafeInteger(state.revision) || state.revision < 1 ||
      keys(proof) !== 'cursor,cwd,epoch,inputBasis,inputSha256,schema,sessionId' ||
      proof.schema !== 'yiyuan-accord-native-input-origin-proof/v1' ||
      proof.epoch !== state.epoch || proof.sessionId !== state.session || state.session !== request.session_id ||
      !text(proof.cwd) || !text(state.cwd) || !samePath(proof.cwd, state.cwd) || !samePath(state.cwd, fs.realpathSync(request.cwd)) ||
      !/^[a-f0-9]{64}$/.test(proof.inputSha256) || keys(basis) !== 'anchorEpoch,promptSha256,source' ||
      !text(basis.anchorEpoch) || !/^[a-f0-9]{64}$/.test(basis.promptSha256) ||
      keys(source) !== 'cwd,model,sessionId,transcriptPath,turnId' || source.sessionId !== state.session ||
      !text(source.cwd) || !path.isAbsolute(source.cwd) || !samePath(fs.realpathSync(source.cwd), state.cwd) || !text(source.turnId) ||
      !text(source.transcriptPath) || !path.isAbsolute(source.transcriptPath) || !(source.model === null || text(source.model)) ||
      keys(cursor) !== 'anchorOffset,endOffset,headSha256,prefixSha256,signalsSha256,sourceId' ||
      !text(cursor.sourceId) || cursor.sourceId.length > 200 ||
      !Number.isSafeInteger(cursor.anchorOffset) || cursor.anchorOffset < 0 ||
      !Number.isSafeInteger(cursor.endOffset) || cursor.endOffset <= cursor.anchorOffset ||
      !['headSha256', 'prefixSha256', 'signalsSha256'].every(key => /^[a-f0-9]{64}$/.test(cursor[key]))) {
    fail('invalid-native-input-origin-proof');
  }
  if (needsInput(input) || input?.interrupted || proof.epoch !== input?.epoch ||
      proof.inputSha256 !== sha(canonical(input)) || canonical(basis) !== canonical(inputBasis(input))) return null;
  return proof;
}
function retainedOriginCursor(input, request, state) {
  return input.nativeInputReconciliation?.cursor ?? input.nativeControlRecovery?.cursor ?? checkpointOriginProof(input, request, state)?.cursor;
}
// The previous checkpoint is only a byte locator when a new same-turn Hook
// appended to this receipt. Verify the old and new Hook sequences on opposite
// sides of its cursor; the old epoch never becomes current write authority.
function checkpointExtension(input, request, state, basis, entries) {
  const proof = state?.nativeInputOriginProof, turn = basis.source.turnId;
  if (!proof || proof.epoch === input.epoch || needsInput(input) || input.interrupted ||
      !['bind', 'read-native-input', 'reconcile-native-input', 'review-long-media-page'].includes(request.op) ||
      (request.epoch ?? request.expectedReceiptEpoch) !== input.epoch ||
      request.currentHost?.threadId !== request.session_id || request.currentHost.turnId !== turn ||
      request.currentHost.model !== basis.source.model || input.turnId !== turn ||
      input.inputSource !== 'native-input-event' || input.nativeControlRecovery ||
      canonical(proof.inputBasis) !== canonical(basis) || canonical(input.nativeContextSource) !== canonical(basis.source)) return null;
  const last = entries.at(-1), boundary = entries.findIndex(item => item.epoch === proof.epoch);
  if (boundary < 0 || boundary >= entries.length - 1 || last.epoch !== input.epoch || last.promptSha256 !== input.promptSha256 ||
      entries.some(item => item.source !== 'native-input-event' || item.turnId !== turn) ||
      new Set(entries.map(item => item.epoch)).size !== entries.length) return null;
  return {cursor: proof.cursor, prefixInputs: boundary + 1};
}
function originProofForCommit(input, request, cursor, prior, cwd) {
  if (!cursor) {
    const proof = checkpointOriginProof(input, request, prior);
    return proof ? {nativeInputOriginProof: proof} : {};
  }
  const proof = {schema: 'yiyuan-accord-native-input-origin-proof/v1',
    epoch: input.epoch, sessionId: request.session_id, cwd,
    inputBasis: inputBasis(input), inputSha256: sha(canonical(input)), cursor};
  checkpointOriginProof(input, request, {schema: 1, revision: (prior?.revision || 0) + 1,
    epoch: input.epoch, session: request.session_id, cwd, nativeInputOriginProof: proof});
  return {nativeInputOriginProof: proof};
}
function inputEvidence(input, request, expectedCursor = null, readPart = null, state = null, resumeControl = null, recover = null) {
  const basis = inputBasis(input);
  if (!basis) return {state: 'unknown', reason: input?.nativeContextSource || input?.nativeInputBasis
    ? 'native-input-basis-unavailable' : 'native-input-source-unbound', pendingInputs: []};
  if (!nativeInputReader) return {state: 'unknown', reason: 'native-input-reader-unavailable', pendingInputs: []};
  const entries = retainedInputs(input), start = entries?.findIndex(item => item.epoch === basis.anchorEpoch);
  if (start === undefined || start < 0 || basis.source.sessionId !== request.session_id ||
      !samePath(path.resolve(basis.source.cwd), path.resolve(request.cwd))) {
    return {state: 'unknown', reason: 'native-input-basis-unavailable', pendingInputs: []};
  }
  const last = entries.at(-1);
  const recentReceipt = request.op === 'status' && request.nativeInputEvidence === true && request.currentHost &&
    !needsInput(input) && !input.interrupted && input.inputSource === 'native-input-event' &&
    last?.source === 'native-input-event' && last.epoch === input.epoch && last.epoch !== basis.anchorEpoch &&
    state?.epoch !== input.epoch && last.turnId === input.turnId &&
    last.promptSha256 === input.promptSha256 && canonical(input.nativeContextSource) === canonical(basis.source)
    ? {epoch: last.epoch, promptSha256: last.promptSha256, inputIndex: entries.length - 1,
      mtimeMs: request.receiptMtimeMs} : null;
  const retained = retainedOriginCursor(input, request, state);
  const extension = retained ? null : checkpointExtension(input, request, state, basis, entries.slice(start));
  return nativeInputReader(basis.source, {anchorHash: basis.promptSha256,
    captured: entries.slice(start).filter(item => item.source !== 'retained-native-replay')
      .map(item => ({promptSha256: item.promptSha256, turnId: item.turnId,
        recordSha256: item.nativeEvidence?.recordSha256, sourceRef: item.nativeEvidence?.sourceRef,
        ...(item.nativeEvidence?.sourceCategory ? {sourceCategory: item.nativeEvidence.sourceCategory} : {})})),
    host: request.currentHost, expectedTurnId: request.nativeTurnId, expectedCursor,
    retainedCursor: retained ?? extension?.cursor, checkpointExtension: extension,
    ...(recover ? {checkpointCursor: checkpointOriginProof(input, request, state)?.cursor} : {}),
    recoveredControl: input.nativeControlRecovery, resumeControl, recentReceipt, recover,
    coverage: input.nativeInputReconciliation?.recordCoverage, readPart});
}
function projectInputEvidence(evidence) {
  let remaining = 4000;
  return {...evidence, pendingInputs: (evidence.pendingInputs || []).map(({prompt, promptSha256, ...item}) => {
    if (prompt === undefined) return item;
    const characters = [...prompt], preview = characters.slice(0, remaining).join('');
    remaining -= [...preview].length;
    return {...item, textChars: characters.length, promptSha256,
      textPreview: preview, textComplete: [...preview].length === characters.length};
  })};
}
function retryBinding(input, request) {
  const source = input?.nativeContextSource;
  const observed = input?.hostObservation?.turnId ?? input?.turnId;
  if (needsInput(input) || input?.interrupted || !source || source.turnId !== observed ||
      (!input.nativeInputReconciliation && source.turnId !== input.turnId) ||
      source.sessionId !== request.session_id ||
      !samePath(path.resolve(source.cwd), path.resolve(request.cwd)) ||
      typeof nativeTurnAssociation !== 'function' || !request.currentHost) return null;
  const turnId = input.nativeInputReconciliation?.turnId ?? source.turnId;
  const model = input.nativeInputReconciliation?.model ?? (turnId === source.turnId ? source.model : null);
  if (!text(turnId) || turnId.length > 200 || !text(model) || model.length > 200) return null;
  return {...source, turnId, model};
}
function turnProofBasis(input, request, evidence, state = null) {
  const execution = retryBinding(input, request), basis = inputBasis(input);
  if (!execution || !basis || evidence.state !== 'observed') return null;
  const entries = retainedInputs(input), start = entries.findIndex(item => item.epoch === basis.anchorEpoch);
  if (start < 0) return null;
  return {binding: {...basis.source, model: basis.source.model || evidence.originModel},
    promptHash: basis.promptSha256,
    captured: evidence.records.filter(item => !['user-goal-control', 'goal-state-observation'].includes(item.sourceCategory))
      .map(item => item.promptSha256),
    sourceScan: {anchorHash: basis.promptSha256, expectedCursor: evidence.cursor,
      retainedCursor: retainedOriginCursor(input, request, state),
      recoveredControl: input.nativeControlRecovery,
      coverage: input.nativeInputReconciliation?.recordCoverage,
       captured: evidence.records.map(({promptSha256, turnId, recordSha256, sourceRef, sourceCategory, hookMatched}) =>
         ({promptSha256, turnId, recordSha256, sourceRef, ...(sourceCategory ? {sourceCategory} : {}),
           ...(hookMatched ? {hookMatched: true} : {})}))},
    acceptedExecution: {turnId: execution.turnId, model: execution.model}};
}
function associateCurrentTurn(input, request, state = null, stage = 'initial-validation') {
  const evidence = inputEvidence(input, request, null, null, state);
  if (evidence.state !== 'observed') failNativeInput(stage, evidence.reason, true);
  const proof = turnProofBasis(input, request, evidence, state);
  if (!proof || !evidence.latestInputReconciled) return null;
  const association = nativeTurnAssociation(proof.binding, request.currentHost, proof.promptHash,
    proof.captured, proof.acceptedExecution, proof.sourceScan);
  if (association.state !== 'observed') failNativeInput(stage, association.reason, true);
  return association;
}
function requireNativeTurn(request, input, expectedCursor = null, stage = 'initial-validation', state = null) {
  if (!request || !Object.hasOwn(request, 'nativeTurnId')) return;
  const expected = request.nativeTurnId;
  const observed = input?.nativeInputReconciliation?.turnId ?? input?.hostObservation?.turnId ??
    (input?.inputSource === 'host-continuation' ? null : input?.turnId);
  if (!text(expected) || expected.length > 200) fail('native-call-turn-conflict');
  if (expected !== observed && (request.currentHost?.turnId !== expected || !associateCurrentTurn(input, request, state, stage))) {
    fail('native-call-turn-conflict');
  }
  const evidence = inputEvidence(input, request, expectedCursor, null, state);
  if (evidence.state === 'observed' && !evidence.latestInputReconciled) fail('native-input-reconciliation-required');
  if (evidence.state === 'observed' && !evidence.latestNativeInputsComplete) fail('native-input-content-coverage-unknown');
  if (evidence.state !== 'observed' && evidence.reason !== 'native-input-source-unbound') failNativeInput(stage, evidence.reason);
  return evidence.cursor;
}

function currentEpoch(where, epoch, request = null, expectedInput = null, expectedCursor = null, state = null) {
  const input = readInput(where);
  if (input?.epoch !== epoch) fail('latest-user-input-not-reconciled');
  requireNativeTurn(request, input, expectedCursor, 'commit-recheck', state);
  // Failure watermarks deliberately publish outside the input lock. Re-read
  // after bounded transcript proof, immediately before state publication.
  if (expectedInput && canonical(input) !== canonical(expectedInput) ||
      canonical(readInput(where)) !== canonical(input)) {
    fail('latest-user-input-not-reconciled');
  }
  return input;
}

function retireFiles(where, epoch, prior = null, request = null, expectedInput = null, expectedCursor = null, sourceGuard = null) {
  return inputLocked(where, () => {
    const input = currentEpoch(where, epoch, request, expectedInput, expectedCursor, prior);
    if (sourceGuard && !sourceGuard(input)) return;
    const receipt = fs.existsSync(where.input) ? readJson(where.input, INPUT_RECEIPT_LIMIT) : null;
    const files = [[where.state, prior], [where.input, receipt]].filter(([, value]) => value !== null);
    const priorAck = fs.existsSync(where.retiredAck) ? regular(where.retiredAck, 128 * 1024) : null;
    let ackAttempted = false;
    try {
      for (const [file] of files) fs.unlinkSync(file);
      // Publish only the confirmed generations, without retained input text.
      // A crash before this point remains quarantined; a later failure differs.
      if (!input.needsNativeReplay && Object.keys(input.failures || {}).length) {
        ackAttempted = true;
        atomic(where.retiredAck, {schema: 1, failures: input.failures});
      }
      // Failure markers publish outside this lock and must still match.
      if (canonical(inputFailures(where)) !== canonical(input.failures || {})) {
        fail('latest-user-input-not-reconciled');
      }
    } catch (error) {
      // Restore the exact prior acknowledgment and missing files while locked.
      // Any failed compensation invalidates this session; shared markers remain.
      let compensationFailed = false;
      if (ackAttempted) {
        try {
          if (priorAck === null) { if (fs.existsSync(where.retiredAck)) fs.unlinkSync(where.retiredAck); }
          else atomic(where.retiredAck, priorAck);
        } catch (_) { compensationFailed = true; }
      }
      for (const [file, value] of files) {
        try {
          if (!fs.existsSync(file)) atomic(file, value, file === where.input ? INPUT_RECEIPT_LIMIT : 128 * 1024);
        } catch (_) { compensationFailed = true; }
      }
      if (compensationFailed) {
        try { markInputFailure(where); }
        catch (_) {
          // A durable failure marker could not be published. Keep the input
          // lock for explicit dead-owner recovery instead of claiming freshness.
          error.inputPublicationFailed = true;
          error.message += ':compensation-failed-input-lock-retained';
        }
      }
      throw error;
    }
  }, true);
}

// Consume only a caller-owned connection's structured notification envelopes.
// No transcript text, host database access, filesystem state or model request.
function observeContext(request, now = Date.now()) {
  const b = request.binding;
  const integer = (v) => Number.isSafeInteger(v) && v >= 0;
  const result = {state: 'unknown', conditions: null, observationId: null, usageEvent: null,
    observedAtMs: null, validUntilMs: null, windowTokens: null, remainingTokens: null,
    remainingScope: null, occupancy: null, occupancyScope: null,
    efficiency: null, integrity: 'unknown', sourceReleaseAllowed: false};
  const unknown = (reason) => ({...result, reason});
  if (!b || !['connectionId', 'threadId', 'hostVersion', 'model'].every((k) => text(b[k])) ||
      !text(request.turnId) || !integer(request.maxAgeMs) || request.maxAgeMs === 0) return unknown('unbound-connection');
  if (request.connected !== true) return unknown('connection-not-live');
  if (!Array.isArray(request.events)) return unknown('notification-stream-unavailable');
  let turn = null, nextModel = b.model, model = b.model, generation = sha(canonical(b)), usage = null, observed = null;
  let remaining = null, remainingObserved = null;
  let remainingCalls = new Set();
  let active = false, compacting = false, lastTime = -1;
  const invalidate = (kind, identity) => {
    generation = sha(canonical({generation, kind, identity})); usage = null; observed = null;
    remaining = null; remainingObserved = null; remainingCalls = new Set();
  };
  const parseRemaining = (output) => {
    if (typeof output !== 'string') return undefined;
    const match = /^You have ([0-9]+) tokens left in this context window\.$/.exec(output);
    if (match) {
      const tokens = Number(match[1]);
      return integer(tokens) ? tokens : undefined;
    }
    return output === 'You have unknown tokens left in this context window.' ? null : undefined;
  };
  for (const [sequence, envelope] of request.events.entries()) {
    const event = envelope?.event, at = envelope?.receivedAtMs;
    if (!integer(at) || at < lastTime || at > now || !event || typeof event !== 'object') return unknown('invalid-notification-order');
    lastTime = at;
    const p = event.params;
    if (!p || p.threadId !== b.threadId) continue;
    if (event.method === 'thread/settings/updated') {
      // This snapshot describes next-turn settings, not an active-turn reroute.
      // Keep the current turn's observed model and usage until its own boundary.
      const settings = p.threadSettings;
      if (!settings || typeof settings !== 'object' || Array.isArray(settings) || !text(settings.model)) {
        return unknown('next-turn-model-unavailable');
      }
      nextModel = settings.model;
    } else if (event.method === 'turn/started') {
      if (!text(p.turn?.id)) return unknown('invalid-turn-start');
      turn = p.turn.id; model = nextModel; active = true; compacting = false;
      invalidate('turn-start', {turn, sequence});
    } else if (event.method === 'turn/completed' && p.turn?.id === turn) {
      active = false; invalidate('turn-completed', {turn, sequence});
    } else if (active && p.turnId === turn) {
      if (event.method === 'model/rerouted') {
        if (!text(p.toModel)) return unknown('unknown-rerouted-model');
        model = p.toModel; invalidate('model-rerouted', {model, sequence});
      } else if (['item/started', 'item/completed'].includes(event.method) && p.item?.type === 'contextCompaction') {
        compacting = event.method === 'item/started';
        invalidate(event.method, {item: p.item.id, sequence});
      } else if (event.method === 'item/completed' && p.item?.type === 'functionCallOutput' &&
          p.item.name === 'get_context_remaining' && p.item.namespace == null) {
        const tokens = parseRemaining(p.item.output);
        if (tokens === undefined) return unknown('invalid-native-remaining-output');
        remaining = tokens;
        remainingObserved = tokens == null ? null : {at, sequence, item: p.item.id};
      } else if (event.method === 'item/completed') {
        // Any later model-visible input or output makes an earlier remaining
        // budget stale. The response-boundary usage remains explicitly scoped.
        remaining = null; remainingObserved = null;
      } else if (event.method === 'rawResponseItem/completed') {
        const item = p.item;
        remaining = null; remainingObserved = null;
        if (item?.type === 'function_call' && item.name === 'get_context_remaining' &&
            item.namespace == null && text(item.call_id)) remainingCalls.add(item.call_id);
        else if (item?.type === 'function_call_output' && text(item.call_id) && remainingCalls.has(item.call_id)) {
          const tokens = parseRemaining(item.output);
          if (tokens === undefined) return unknown('invalid-native-remaining-output');
          remaining = tokens;
          remainingObserved = tokens == null ? null : {at, sequence, item: item.id ?? item.call_id};
          remainingCalls.delete(item.call_id);
        }
      } else if (event.method === 'thread/compacted') {
        invalidate('legacy-compaction-notification', sequence);
      } else if (event.method === 'thread/tokenUsage/updated' && !compacting) {
        const window = p.tokenUsage?.modelContextWindow;
        // A newer response boundary invalidates earlier remaining-budget evidence.
        remaining = null; remainingObserved = null; remainingCalls = new Set();
        // Do not retain an earlier known capacity after a newer unknown value.
        if (!integer(window) || window === 0) { invalidate('unknown-capacity', sequence); continue; }
        const boundary = p.tokenUsage?.last?.totalTokens;
        if (boundary != null && !integer(boundary)) return unknown('invalid-native-boundary-usage');
        usage = {method: event.method, params: {threadId: p.threadId, turnId: p.turnId,
          tokenUsage: {modelContextWindow: window, ...(boundary == null ? {} : {last: {totalTokens: boundary}})}}};
        observed = {at, sequence};
      }
    }
  }
  if (!active || turn !== request.turnId) return unknown('current-turn-not-observed-active');
  result.conditions = {threadId: b.threadId, turnId: turn, hostVersion: b.hostVersion,
    model, contextGeneration: generation};
  if (compacting || !usage) return unknown('fresh-post-change-usage-unavailable');
  const validUntil = Math.min(observed.at + request.maxAgeMs,
    remainingObserved ? remainingObserved.at + request.maxAgeMs : Number.MAX_SAFE_INTEGER);
  if (!integer(validUntil) || now >= validUntil) return unknown('usage-observation-expired');
  const occupancy = usage.params.tokenUsage.last?.totalTokens ?? null;
  const reason = remaining != null ? 'native-remaining-budget-and-response-boundary-occupancy' :
    occupancy != null ? 'native-response-boundary-occupancy-not-unobserved-tail-or-quality' :
      'native-capacity-only-not-occupancy-or-quality';
  return {...result, state: 'window-observed', reason,
    observationId: sha(canonical({generation, observed, usage, remaining, remainingObserved})), usageEvent: usage,
    observedAtMs: Math.max(observed.at, remainingObserved?.at ?? observed.at), validUntilMs: validUntil,
    windowTokens: usage.params.tokenUsage.modelContextWindow, remainingTokens: remaining,
    remainingScope: remaining == null ? null : 'native-auto-compact-or-full-window-minimum',
    occupancy, occupancyScope: occupancy == null ? null : 'last-response-boundary'};
}

// Read-only, caller-bound planning evidence. Native last usage is a response-boundary
// context basis, not timeless occupancy; a forecast cannot authorize host actions.
function assessContext(request, prior, input, now = Date.now(), transcriptObservation = null) {
  const result = {decision: 'unknown', capacityFit: 'unknown', sourceReleaseAllowed: false,
    scope: 'conditional-context-budget-only', reasons: [], windowTokens: null,
    remainingAfterReserves: null, efficiencyCeilingTokens: null};
  const stop = (decision, reason) => ({...result, decision, reasons: [reason]});
  if (request.epoch !== input.epoch || request.expectedRevision !== (prior?.revision || 0)) {
    return stop('reassess', 'task-revision-or-input-conflict');
  }
  if (prior?.mode === 'paused' || input.interrupted) return stop('paused', 'preserve-pause-or-interruption');
  if (needsInput(input) || prior && prior.epoch !== input.epoch) return stop('reassess', 'reconcile-current-input-first');
  const scope = request.conditions;
  const fields = ['threadId', 'turnId', 'hostVersion', 'model', 'contextGeneration'];
  if (!scope || !fields.every((key) => text(scope[key])) || Object.keys(scope).length !== fields.length) {
    return stop('unknown', 'current-host-conditions-missing');
  }
  const assessment = request.assessment;
  if (!assessment || canonical(assessment.conditions) !== canonical(scope) || assessment.epoch !== input.epoch) {
    return stop('reassess', 'assessment-binding-missing-or-changed');
  }
  let nativeRemaining = null;
  let transcript = null;
  if (request.nativeContext === true) {
    transcript = transcriptObservation;
    if (!Object.hasOwn(request, 'signals') && transcript?.reason === 'native-input-recovery-range-exceeded') {
      return stop('preserve-recovery', transcript.reason);
    }
    if (!Object.hasOwn(request, 'signals') &&
        (transcript?.pendingUsage || transcript?.reason === 'native-window-report-pending')) {
      return stop('reassess', 'native-window-report-pending');
    }
    if (Object.hasOwn(request, 'signals') || transcript?.state !== 'observed' ||
        canonical(transcript.conditions) !== canonical(scope) || transcript.validUntilMs <= now) {
      return stop('reassess', 'native-transcript-observation-changed-or-unavailable');
    }
    result.observationId = transcript.observationId;
    result.nativeSourceRef = transcript.sourceRef;
  }
  if (Object.hasOwn(request, 'signals')) {
    const current = observeContext(request.signals, now);
    if (current.state !== 'window-observed' || current.observationId !== assessment.observationId ||
        canonical(current.conditions) !== canonical(scope) ||
        canonical(current.usageEvent) !== canonical(assessment.usageEvent)) {
      return stop('reassess', 'native-observation-changed-or-unavailable');
    }
    nativeRemaining = current.remainingTokens;
  }
  if (!Number.isSafeInteger(assessment.observedAtMs) || !Number.isSafeInteger(assessment.validUntilMs) ||
      assessment.observedAtMs > now || assessment.validUntilMs <= now ||
      assessment.validUntilMs <= assessment.observedAtMs) return stop('reassess', 'assessment-expired-or-invalid-time');
  if (!text(assessment.sourceRef)) return stop('unknown', 'assessment-source-missing');
  if (assessment.integrity === 'degraded') return stop('reassess', 'resolve-observed-context-loss-or-drift');
  if (assessment.integrity !== 'verified') return stop('unknown', 'inheritance-integrity-unknown');
  const native = assessment.usageEvent;
  if (!transcript && (native?.method !== 'thread/tokenUsage/updated' || native.params?.threadId !== scope.threadId ||
      native.params?.turnId !== scope.turnId)) return stop('unknown', 'matching-native-usage-unavailable');
  const count = (n) => Number.isSafeInteger(n) && n >= 0;
  const window = transcript ? transcript.windowTokens : native.params.tokenUsage?.modelContextWindow;
  if (!count(window) || window === 0) return stop('unknown', 'native-window-unknown');
  result.windowTokens = window;
  // total is cumulative. last is the native response-boundary context basis,
  // while get_context_remaining includes the tighter native compaction/window budget.
  let estimate = assessment.estimates;
  if (transcript) {
    if (!count(estimate?.contextTailUpperBoundTokens) || !count(transcript.lastResponseTokens) ||
        !Number.isSafeInteger(transcript.lastResponseTokens + estimate.contextTailUpperBoundTokens)) {
      return stop('unknown', 'sourced-unaccounted-context-tail-required');
    }
    // Read and assess together. An intervening model response may legitimately
    // grow last usage; consume fresh counters rather than repeatedly reject it.
    estimate = {...estimate, contextUpperBoundTokens: transcript.lastResponseTokens + estimate.contextTailUpperBoundTokens};
  }
  const common = ['nextWorkTokens', 'handoffTokens', 'recoveryTokens', 'safetyMarginTokens'];
  if (!estimate || !text(estimate.sourceRef) || !common.every((key) => count(estimate[key])) ||
      estimate.handoffTokens === 0 || estimate.recoveryTokens === 0 || estimate.safetyMarginTokens === 0) {
    return stop('unknown', 'sourced-work-transfer-recovery-estimates-required');
  }
  const transferReserve = estimate.handoffTokens + estimate.recoveryTokens + estimate.safetyMarginTokens;
  if (!Number.isSafeInteger(transferReserve + estimate.nextWorkTokens)) return stop('unknown', 'forecast-overflow');
  const efficiency = estimate.efficiencyCeilingTokens;
  if (efficiency != null && (!count(efficiency) || efficiency === 0 || !text(estimate.efficiencySourceRef))) {
    return stop('unknown', 'efficiency-range-not-evidenced');
  }
  result.efficiencyCeilingTokens = efficiency ?? null;
  const responseBasis = transcript ? transcript.lastResponseTokens : native.params.tokenUsage?.last?.totalTokens;
  // Only a supplied efficiency constraint needs its own context basis.
  if (nativeRemaining == null || efficiency != null) {
    if (!count(estimate.contextUpperBoundTokens)) {
      return stop('unknown', nativeRemaining == null
        ? 'sourced-context-upper-bound-required-without-native-remaining-budget'
        : 'sourced-context-upper-bound-required-for-efficiency-range');
    }
    if (count(responseBasis) && estimate.contextUpperBoundTokens < responseBasis) {
      return stop('reassess', 'context-forecast-below-observed-response-basis');
    }
    if (!Number.isSafeInteger(estimate.contextUpperBoundTokens + transferReserve + estimate.nextWorkTokens)) {
      return stop('unknown', 'forecast-overflow');
    }
  }
  if (nativeRemaining != null) {
    result.capacityFit = transferReserve + estimate.nextWorkTokens < nativeRemaining ? 'fits' : 'does-not-fit';
    result.remainingAfterReserves = nativeRemaining - transferReserve;
    if (efficiency != null) {
      const efficiencyRemaining = Math.min(window, efficiency) - estimate.contextUpperBoundTokens - transferReserve;
      result.remainingAfterReserves = Math.min(result.remainingAfterReserves, efficiencyRemaining);
    }
    if (result.remainingAfterReserves <= 0) return stop('preserve-recovery', 'transfer-reserve-already-at-risk');
    if (estimate.nextWorkTokens >= result.remainingAfterReserves) {
      return stop('prepare-handoff', 'next-span-would-consume-transfer-reserve');
    }
    return stop('continue-bounded', efficiency == null
      ? 'forecast-fits-native-remaining-budget-recheck-before-next-span'
      : 'forecast-fits-native-budget-and-sourced-range-recheck-before-next-span');
  }
  const limit = efficiency == null ? window : Math.min(window, efficiency);
  const reserve = estimate.contextUpperBoundTokens + transferReserve;
  // Capacity fits do not override the stricter sourced efficiency range.
  result.capacityFit = reserve + estimate.nextWorkTokens < window ? 'fits' : 'does-not-fit';
  result.remainingAfterReserves = limit - reserve;
  if (result.remainingAfterReserves <= 0) return stop('preserve-recovery', 'transfer-reserve-already-at-risk');
  if (transcript?.inputVerificationRemainingBytes === 0) return stop('preserve-recovery', 'input-verification-window-full');
  if (estimate.nextWorkTokens >= result.remainingAfterReserves) return stop('prepare-handoff', 'next-span-would-consume-transfer-reserve');
  const pressure = inputWindowPressure(transcript);
  if (pressure) return stop('prepare-handoff', pressure);
  // Efficiency and the native compaction threshold can remain unknown without
  // making a sourced, bounded capacity forecast unknowable. Preserve state
  // first: the host may compact sooner than this hard-window estimate.
  if (efficiency == null) return stop('continue-bounded',
    'forecast-fits-hard-window-preserve-state-and-recheck-unknown-efficiency-and-compaction-threshold');
  return stop('continue-bounded', 'forecast-fits-sourced-range-recheck-before-next-span');
}

// A generic output revision cannot silently replace or discard an input basis.
// These explicit dispositions bind observations, not proof of human authority.
function reviseInputs(request, where, prior, inputs, epoch) {
  const key = (name) => process.platform === 'win32' ? name.replace(/\\/g, '/').toLowerCase() : name;
  const requested = Object.hasOwn(request, 'inputRevisions') ? request.inputRevisions : [];
  if (!Array.isArray(requested) || requested.length > 100) fail('invalid-input-revision');
  const pending = new Map();
  for (const item of requested) {
    if (!item || Object.keys(item).sort().join(',') !== 'observed,path,reason' ||
        !text(item.reason) || item.reason.length > 2048) fail('invalid-input-revision');
    relative(where.root, item.path);
    const observed = item.observed;
    if (!observed || typeof observed.present !== 'boolean' ||
        Object.keys(observed).sort().join(',') !== (observed.present ? 'present,sha256' : 'present') ||
        observed.present && (typeof observed.sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(observed.sha256))) fail('invalid-input-revision');
    if (pending.has(key(item.path))) fail('invalid-input-revision');
    pending.set(key(item.path), item);
  }
  const next = new Map(inputs.map((item) => [key(item.path), item]));
  const revisions = [];
  for (const previous of prior?.inputs || []) {
    const current = next.get(key(previous.path));
    if (current && canonical(previous.observed) === canonical(current.observed)) continue;
    const item = pending.get(key(previous.path));
    if (!item) fail('input-revision-required');
    const observed = current?.observed || fingerprint(where.root, previous.path);
    if (canonical(item.observed) !== canonical(observed)) fail('input-revision-observation-changed');
    revisions.push({path: previous.path, previous: previous.observed, observed,
      disposition: current ? 'refresh' : 'remove', reason: item.reason, epoch});
    pending.delete(key(previous.path));
  }
  if (pending.size) fail('input-revision-not-needed');
  return revisions;
}

function binding(request, where, prior, currentInput) {
  if (!currentInput || request.epoch !== currentInput.epoch) fail('latest-user-input-not-reconciled');
  if (currentInput.interrupted) fail('interrupted-task-needs-new-user-input');
  if (currentInput.needsNativeReplay) fail('input-receipt-needs-native-replay');
  if (currentInput.needsResumeReconciliation) fail('resumed-task-needs-native-input-reconciliation');
  if (request.expectedRevision !== (prior?.revision || 0)) fail('task-revision-conflict');
  if (!text(request.result) || !text(request.nextAction) || typeof request.canContinue !== 'boolean' ||
      !Array.isArray(request.inputs) || !Array.isArray(request.outputs) || request.outputs.length === 0 ||
      request.inputs.length + request.outputs.length > 100) fail('incomplete-task-binding');
  const resuming = Object.hasOwn(request, 'resumeReason');
  if (resuming && (prior?.mode !== 'paused' || !text(request.resumeReason) || request.resumeReason.length > 2048)) {
    fail('resume-needs-paused-task-and-explicit-reason');
  }
  // Reconciliation and revised predicates do not lift a user pause. The caller
  // must establish actual authority before explicitly disposing of that pause.
  const paused = prior?.mode === 'paused' && !resuming;
  const inherited = savedUnresolved(prior);
  const unresolved = Object.hasOwn(request, 'unresolved') ? unresolvedConditions(request.unresolved) : inherited;
  if (inherited.some((item) => !unresolved.includes(item)) && !text(request.revisionReason)) {
    fail('changed-unresolved-conditions-need-reason');
  }
  const names = new Set();
  const outputs = request.outputs.map((output) => {
    validateOutputCheck(output);
    const key = typeof output?.path === 'string' && process.platform === 'win32'
      ? output.path.replace(/\\/g, '/').toLowerCase() : output?.path;
    if (names.has(key)) fail('invalid-output-check');
    names.add(key);
    relative(where.root, output.path);
    return output;
  });
  if (prior && canonical(prior.outputs) !== canonical(outputs) && !text(request.revisionReason)) {
    fail('changed-output-contract-needs-reason');
  }
  const inputs = request.inputs.map((name) => {
    const key = typeof name === 'string' && process.platform === 'win32' ? name.replace(/\\/g, '/').toLowerCase() : name;
    if (names.has(key)) fail('duplicate-or-overlapping-reference');
    names.add(key);
    const observed = fingerprint(where.root, name);
    if (!observed.present) fail('input-unavailable');
    return {path: name, observed};
  });
  const inputRevisions = reviseInputs(request, where, prior, inputs, currentInput.epoch);
  return {schema: 1, session: request.session_id, cwd: where.root, epoch: currentInput.epoch,
    revision: (prior?.revision || 0) + 1, mode: paused ? 'paused' : 'active', result: request.result,
    reason: paused ? prior.reason : null, resumeReason: resuming ? request.resumeReason : null,
    inputs, outputs, unresolved, inputRevisions: inputRevisions.length ? inputRevisions : prior?.inputRevisions || [],
    nextAction: request.nextAction, canContinue: request.canContinue,
    revisionReason: request.revisionReason || null,
    // Retain a previously issued callback only for recognition, never execution.
    ...(text(prior?.continuation) ? {continuation: prior.continuation} : {})};
}

function prepareBinding(request, where, prior, currentInput) {
  const state = binding(request, where, prior, currentInput);
  const inspection = inspect(where, state);
  // Removed inputs are absent from inspect(state); recheck every current
  // disposition after output reads, without holding the native-input lock.
  for (const item of request.inputRevisions || []) {
    if (canonical(fingerprint(where.root, item.path)) !== canonical(item.observed)) fail('input-revision-unstable');
  }
  const observation = {revision: state.revision, mode: state.mode, inspection};
  if (prior?.mode === 'active' && prior.result === state.result && prior.nextAction !== state.nextAction &&
      canonical([...savedUnresolved(prior)].sort()) !== canonical([...state.unresolved].sort())) {
    observation.reviewAffectedWork = 'Before continuing or reporting, check affected active plans and results against verified changes. Correct within authority and retain unknown effects.';
  }
  return {state, observation};
}

function reconciledReceipt(raw, input, checked) {
  // Receipt append order is not source chronology: a gap before a later
  // Hook must not replace the latest real input summary.
  const epoch = crypto.randomUUID(), latestNonGoal = checked.records.findLast(item =>
    !['goal-runtime-context', 'user-goal-control', 'goal-state-observation'].includes(item.sourceCategory));
  const last = checked.pendingInputs.find(item => item.recordOffset === latestNonGoal?.recordOffset);
  const receipt = {...raw, epoch,
    ...(last ? {inputSource: 'reconciled-native-input', promptSha256: last.promptSha256, turnId: last.turnId} : {}),
    nativeInputBasis: inputBasis(raw),
    nativeInputReconciliation: {turnId: checked.currentTurnId, model: checked.currentModel, sourceRef: checked.sourceRef,
      cursor: checked.cursor, previousEpoch: raw.epoch,
      recordCoverage: checked.records.map(({recordOffset, recordSha256, sourceRef, parts}) =>
        ({recordOffset, recordSha256, sourceRef, parts}))},
    nativeInputs: [...retainedInputs(raw), ...checked.pendingInputs.map(item => ({epoch, turnId: item.turnId,
      source: 'reconciled-native-input', prompt: item.prompt, promptSha256: item.promptSha256,
      nativeEvidence: {sourceRef: item.sourceRef, recordSha256: item.recordSha256, itemId: item.itemId, parts: item.parts,
        ...(item.sourceCategory ? {sourceCategory: item.sourceCategory,
          controlDisposition: item.controlDisposition,
          ...(item.sourceContextId ? {sourceContextId: item.sourceContextId} : {}),
          ...(Number.isSafeInteger(item.userInputOrder) ? {userInputOrder: item.userInputOrder} : {}),
          ...(item.sourceMetadata ? {sourceMetadata: item.sourceMetadata} : {}),
          ...(Number.isSafeInteger(item.sourceOrdinal) ? {sourceOrdinal: item.sourceOrdinal} : {}),
          ...(item.goalControl ? {goalControl: item.goalControl} : {}),
          ...(item.goalState ? {goalState: item.goalState} : {})} : {})}}))]};
  for (const flag of ['needsNativeReplay', 'needsResumeReconciliation', 'interrupted']) {
    if (input[flag] === true) receipt[flag] = true;
  }
  return receipt;
}

function reconciliationObservation(epoch, prior, checked) {
  return {epoch, revision: prior?.revision || 0,
    capturedInputs: checked.pendingInputs.length, mode: prior?.mode || 'unbound',
    enrichedRecords: checked.enrichments.length, coverageScope: 'source-record-and-media-byte-descriptions; not-understanding-or-permission',
    requiresExplicitBinding: true};
}

// Locators use contiguous zero-based part indices. Small records keep their
// descriptors; large records stay individually readable without echoing them.
function mediaReviewPage(records, cursor, start = 0) {
  if (!Number.isSafeInteger(start) || start < 0 || start >= records.length) fail('invalid-native-media-page');
  const enrichments = [];
  let bytes = 0;
  for (const {recordOffset, recordSha256, parts} of records.slice(start)) {
    const item = {recordOffset, recordSha256, partCount: parts.length};
    if (parts.length <= 12) item.parts = parts;
    const size = Buffer.byteLength(JSON.stringify(item));
    if (bytes + size > 32 * 1024) break;
    bytes += size;
    enrichments.push(item);
  }
  const next = start + enrichments.length;
  return {cursor, sourceReleaseAllowed: false, enrichments, totalRecords: records.length,
    next: next < records.length ? {evidenceCursor: cursor, recordIndex: next} : null};
}

async function recoverLongInput(request, check, publishing) {
  const where = location(request.session_id, request.cwd);
  const paging = request.op === 'review-long-media-page';
  const reading = paging || request.op === 'read-native-input', reconciling = request.op === 'reconcile-native-input';
  if (!where || !reading && !reconciling && request.op !== 'bind') fail('native-input-recovery-basis-required');
  const {input, state: prior, inputHash, stateHash} = recoveryBasis(where);
  validateRecoveryIdentity(request, where, input, prior);
  if (!prior || !input || needsInput(input) || input.interrupted ||
      (reading ? request.expectedReceiptEpoch !== input.epoch :
        request.epoch !== input.epoch || request.expectedRevision !== prior.revision) || !request.currentHost ||
      request.nativeTurnId !== (input.nativeInputReconciliation?.turnId ?? input.hostObservation?.turnId ?? input.turnId)) {
    fail('native-input-recovery-basis-required');
  }
  // Reverify an existing contract. Only a separately reviewed disposition may
  // replace a result, remove an unknown effect, or lift a pause.
  if (request.op === 'bind' && (request.result !== prior.result || request.canContinue !== prior.canContinue || request.resumeReason ||
      canonical(request.outputs) !== canonical(prior.outputs) ||
      canonical(request.inputs) !== canonical(prior.inputs.map(item => item.path)) ||
      request.unresolved && savedUnresolved(prior).some(item => !request.unresolved.includes(item)))) {
    fail('long-recovery-disposition-required');
  }
  const selected = request.sourcePart;
  const proof = inputEvidence(input, request, selected?.evidenceCursor ?? request.reviewPage?.evidenceCursor ?? request.evidenceCursor, selected, prior, null, check);
  if (!proof.verify) failNativeInput('initial-validation', proof.reason);
  return proof.verify(async (evidence, verifyPrefix) => {
    check();
    const recheck = () => {
      if (sha(regular(where.state, 128 * 1024)) !== stateHash) fail('task-revision-conflict');
      if (sha(regular(where.input, INPUT_RECEIPT_LIMIT)) !== inputHash) fail('latest-user-input-not-reconciled');
      verifyPrefix();
      if (canonical(inputFailures(where)) !== canonical(input.failures || {})) fail('latest-user-input-not-reconciled');
    };
    if (reading || request.op === 'bind' && evidence.enrichments.length) {
      if (reading && !paging) {
        const record = evidence.selectedPart?.record;
        if (!record?.supported || !record.captured || !record.parts.some(part => part.type === 'image') ||
            !evidence.enrichments.includes(record) && !input.nativeInputReconciliation?.recordCoverage?.some(item =>
              item.recordOffset === record.recordOffset && item.recordSha256 === record.recordSha256 &&
              item.sourceRef === record.sourceRef && canonical(item.parts) === canonical(record.parts))) {
          fail('native-source-record-unavailable');
        }
      }
      // Both outcomes are observations. Never acquire a write lock just to read.
      const result = recoveryBasis(where, basis => {
        if (basis.stateHash !== stateHash || basis.inputHash !== inputHash ||
            canonical(basis.input) !== canonical(input)) fail('recovery-source-changed');
        verifyPrefix();
        if (paging) {
          const mediaReview = mediaReviewPage(evidence.enrichments, evidence.cursor, request.reviewPage.recordIndex);
          return {receiptEpoch: input.epoch, coverage: 'bound-native-media-locators', mediaReview};
        }
        return reading ? projectSourcePart(request, input, evidence) : null;
      });
      if (reading) return result;
      return {mediaReview: mediaReviewPage(evidence.enrichments, evidence.cursor)};
    }
    let state, observation, receipt;
    if (reconciling) {
      if (!evidence.enrichments.length) fail('native-input-no-pending-input');
      receipt = reconciledReceipt(input, input, evidence);
    } else {
      ({state, observation} = prepareBinding(request, where, prior, input));
      Object.assign(state, originProofForCommit(input, request, evidence.cursor, prior, where.root));
    }
    // Deliver cancellation/EOF queued during synchronous reference inspection.
    await new Promise(resolve => setImmediate(resolve));
    check();
    return locked(where, () => inputLocked(where, () => {
      // Recheck immediately before the atomic rename, after syncing the temp file.
      const beforeRename = () => { recheck(); publishing(); };
      if (reconciling) {
        publishInput(where, receipt, beforeRename);
        return reconciliationObservation(receipt.epoch, prior, evidence);
      }
      atomic(where.state, state, undefined, beforeRename);
      return observation;
    }, reconciling, false));
  });
}

function operate(request) {
  if (Object.hasOwn(request, 'nativeInputOriginProof')) fail('caller-native-origin-proof-not-accepted');
  const where = location(request.session_id, request.cwd);
  if (where && request.op === 'recover-lock') {
    if (!['state', 'input'].includes(request.lock || 'state')) fail('unknown-lock-kind');
    const inputRecovery = request.lock === 'input';
    const file = inputRecovery ? where.input + '.lock' : where.lock;
    const recover = () => {
    const original = regular(file, 1024);
    const owner = parseJsonBytes(original);
    if (!Number.isSafeInteger(owner.pid) || owner.pid <= 0) fail('unknown-lock-owner');
    try { process.kill(owner.pid, 0); fail('lock-owner-still-running'); }
    catch (error) { if (error.code !== 'ESRCH') throw error; }
    if (!regular(file, 1024).equals(original)) fail('lock-owner-changed');
    // A failed native input Hook can be nonblocking: an old receipt is no
    // longer evidence that the latest input was captured. Invalidate it before
    // releasing the dead input lock; a surviving caller must replay the actual
    // current native event. Do not invent a receipt when none ever existed.
    if (inputRecovery && fs.existsSync(where.input)) {
      publishInput(where, {...readJson(where.input, INPUT_RECEIPT_LIMIT), epoch: crypto.randomUUID(), needsNativeReplay: true});
    } else if (inputRecovery) {
      // A retired acknowledgment might match old markers even though input was lost.
      // Publish a new session generation before releasing the dead input lock.
      markInputFailure(where);
    }
    fs.unlinkSync(file);
    return {recovered: true, scope: inputRecovery ? 'dead-input-lock-and-receipt-invalidation'
      : 'dead-owner-checkpoint-lock-only', needsNativeReplay: inputRecovery};
    };
    // Serialize recovery callers from owner inspection through deletion. Without
    // this gate, a second recovery can replace the checked lock with a live one.
    // Do not use the input lock here: both original locks may be left by a crash.
    return locked({...where, lock: where.lock + '.recovery'},
      () => inputRecovery ? locked(where, recover) : recover());
  }
  if (!where) fail('native-user-input-receipt-missing');
  if (request.op === 'status') return recoveryBasis(where, ({input: currentInput, state: prior, inputHash, stateHash}, receiptMtimeMs) => {
    validateRecoveryIdentity(request, where, currentInput, prior);
    if (!currentInput) fail('native-user-input-receipt-missing');
    const captured = retainedInputs(currentInput);
    return {epoch: currentInput.epoch, revision: prior?.revision || 0,
      storage: where.storage,
      recoveryInputs: {available: captured !== null, count: captured?.length || 0},
      // A watermark can synthesize quarantine without a stored receipt. File
      // presence and retained marker scopes do not establish current input or
      // which event failed; acknowledged watermarks also remain on disk.
      inputReceipt: {present: inputHash !== null,
        failureWatermarkScopes: ['session', 'workspace'].filter((scope) => Object.hasOwn(currentInput.failures || {}, scope))},
      inputSource: inputHash === null ? 'missing-stored-input-receipt'
        : currentInput.inputSource || 'unspecified-legacy-receipt',
      hostObservation: currentInput.hostObservation ? projectHostObservation(currentInput.hostObservation) : null,
      nativeContextSourceAvailable: Boolean(currentInput.nativeContextSource) && !needsInput(currentInput) && !currentInput.interrupted,
      hostObservationCurrent: Boolean(currentInput.hostObservation) && !needsInput(currentInput) && !currentInput.interrupted,
      needsNativeReplay: currentInput.needsNativeReplay === true,
      needsResumeReconciliation: currentInput.needsResumeReconciliation === true,
      mode: prior?.mode || 'unbound', currentInputReconciled: !needsInput(currentInput) && prior?.epoch === currentInput.epoch,
      currentInputReconciledScope: 'stored-input-epoch-only; latest native completeness is nativeInputEvidence',
      storedInputEpochReconciled: !needsInput(currentInput) && prior?.epoch === currentInput.epoch,
      ...(request.nativeInputEvidence === true ? {nativeInputEvidence: projectInputEvidence(inputEvidence(currentInput,
        {...request, receiptMtimeMs}, null, null, prior))} : {}),
      // The locator and digest come from the same checked read as the projection.
      // Consumers may read the full contract without treating a later file as it.
      checkpointSource: prior ? {path: where.state, sha256: stateHash} : null,
      checkpoint: prior ? {epoch: prior.epoch, result: prior.result, inputs: prior.inputs, outputs: prior.outputs,
        nextAction: prior.nextAction, canContinue: prior.canContinue, unresolved: savedUnresolved(prior),
        inputRevisions: (prior.inputRevisions || []).map((item) => Object.fromEntries(
          ['path', 'previous', 'observed', 'disposition', 'reason', 'epoch'].map((key) => [key, item[key]]))),
        revisionReason: prior.revisionReason, reason: prior.reason || null, resumeReason: prior.resumeReason || null} : null,
      inspection: prior ? inspectDiagnostic(where, prior) : null};
  });
  if (request.op === 'read-native-input') return readNativeInputSnapshot(request, where);
  if (request.op === 'observe-context') return readNativeContextSnapshot(request, where);
  return locked(where, () => {
    const currentInput = inputLocked(where, () => readInput(where));
    if (!currentInput) fail('native-user-input-receipt-missing');
    const prior = fs.existsSync(where.state) ? readJson(where.state) : null;
    validateRecoveryIdentity(request, where, currentInput, prior);
    const nativeCursor = ['bind', 'pause', 'retire'].includes(request.op) ? requireNativeTurn(request, currentInput, null, 'initial-validation', prior) : null;
    if (request.op === 'reconcile-native-input') {
      if (needsInput(currentInput) || currentInput.interrupted) fail('native-input-recovery-required');
      if (request.epoch !== currentInput.epoch || request.expectedRevision !== (prior?.revision || 0) ||
          !request.currentHost || request.nativeTurnId !== request.currentHost.turnId || !request.evidenceCursor) {
        fail('native-input-reconciliation-basis-required');
      }
      const evidence = inputEvidence(currentInput, request, request.evidenceCursor, null, prior);
      if (evidence.reason === 'native-input-recovery-range-exceeded') failNativeInput('initial-validation', evidence.reason);
      if (evidence.state !== 'observed') fail('native-input-evidence-changed');
      if (!evidence.pendingInputs.length && !evidence.enrichments?.length) fail('native-input-no-pending-input');
      if (evidence.records.some(item => !item.supported)) fail('native-input-content-unsupported');
      const observedTurn = currentInput.nativeInputReconciliation?.turnId ??
        currentInput.hostObservation?.turnId ?? currentInput.turnId;
      if (request.nativeTurnId !== observedTurn) {
        const proof = turnProofBasis(currentInput, request, evidence, prior);
        if (!proof) fail('native-call-turn-conflict');
        const association = nativeTurnAssociation(proof.binding, request.currentHost, proof.promptHash,
          proof.captured, proof.acceptedExecution, proof.sourceScan);
        if (association.state !== 'observed') fail('native-call-turn-conflict');
      }
      return inputLocked(where, () => {
        const after = readInput(where), raw = readJson(where.input, INPUT_RECEIPT_LIMIT);
        if (canonical(after) !== canonical(currentInput)) fail('latest-user-input-not-reconciled');
        const checked = inputEvidence(after, request, request.evidenceCursor, null, prior);
        if (checked.state !== 'observed') fail('native-input-evidence-changed');
        if (canonical(readInput(where)) !== canonical(after)) fail('latest-user-input-not-reconciled');
        const receipt = reconciledReceipt(raw, after, checked);
        publishInput(where, receipt);
        return reconciliationObservation(readInput(where).epoch, prior, checked);
      }, true);
    }
    if (request.op === 'assess-context') {
      const observation = request.nativeContext === true ? observeStoredContext(currentInput, request, Date.now(), prior) : null;
      const result = assessContext(request, prior, currentInput, Date.now(), observation);
      const after = inputLocked(where, () => readInput(where));
      if (canonical(after) !== canonical(currentInput)) {
        return {...result, decision: 'reassess', sourceReleaseAllowed: false, reasons: ['input-changed-during-assessment']};
      }
      if (result.reasons[0] === 'native-window-report-pending') {
        result.recoveryAdvice = 'Keep the verified progress, pauses, effects and writer. Take one short step with an independent basis or prepare recovery. Reassess on a new paired report or material change.';
      }
      return result;
    }
    if (request.op === 'bind') {
      const {state, observation} = prepareBinding(request, where, prior, currentInput);
      return inputLocked(where, () => {
        currentEpoch(where, currentInput.epoch, request, currentInput, nativeCursor, prior);
        atomic(where.state, {...state, ...originProofForCommit(currentInput, request, nativeCursor, prior, where.root)});
        return observation;
      });
    }
    if (request.op === 'retire' && !prior) {
      if (currentInput.needsNativeReplay) fail('input-receipt-needs-native-replay');
      if (currentInput.needsResumeReconciliation) fail('resumed-task-needs-native-input-reconciliation');
      if (request.expectedRevision !== 0 || request.epoch !== currentInput.epoch || !text(request.reason)) {
        fail('unbound-retirement-needs-current-receipt-and-reason');
      }
      retireFiles(where, currentInput.epoch, null, request, currentInput, nativeCursor);
      return {retired: true, scope: 'unbound-input-receipt-only', inspection: null};
    }
    if (!prior || request.expectedRevision !== prior.revision || request.epoch !== currentInput.epoch) {
      fail('task-revision-or-input-conflict');
    }
    if (request.op === 'pause') {
      if (!text(request.reason)) fail('pause-reason-required');
      const pending = inspectDiagnostic(where, prior);
      return inputLocked(where, () => {
        currentEpoch(where, currentInput.epoch, request, currentInput, nativeCursor, prior);
        // A pause may still refer to an old output contract. Do not attach a
        // current-epoch proof to that older checkpoint or silently reconcile it.
        const {nativeInputOriginProof: oldProof, ...paused} = prior;
        const proof = prior.epoch === currentInput.epoch ? originProofForCommit(currentInput, request, nativeCursor, prior, where.root)
          : oldProof ? {nativeInputOriginProof: oldProof} : {};
        atomic(where.state, {...paused, ...proof, revision: prior.revision + 1, mode: 'paused', reason: request.reason});
        return {mode: 'paused', revision: prior.revision + 1, pending};
      });
    }
    if (request.op === 'retire') {
      if (currentInput.needsNativeReplay && request.disposition !== 'user-cancelled') fail('input-receipt-needs-native-replay');
      if (prior.epoch !== currentInput.epoch && request.disposition !== 'user-cancelled') fail('latest-user-input-not-reconciled');
      if (prior.mode === 'paused' && request.disposition !== 'user-cancelled') fail('paused-task-cannot-retire');
      const result = request.disposition === 'user-cancelled'
        ? inspectDiagnostic(where, prior) : inspect(where, prior);
      if (result.status !== 'verified-local' && request.disposition !== 'user-cancelled') fail('unmet-output-cannot-retire');
      if (request.disposition === 'user-cancelled' && !text(request.reason)) fail('cancellation-reason-required');
      retireFiles(where, currentInput.epoch, prior, request, currentInput, nativeCursor);
      return {retired: true, scope: 'task-checkpoint-files-only', inspection: result};
    }
    fail('unknown-operation');
  });
}

function observeNativeHost(event, previous) {
  // These are documented common Codex Hook fields, not a scan of user config.
  // Unknown/custom identifiers are data; no model or permission enum is routed here.
  const value = (raw) => typeof raw === 'string' && raw.length <= 256 &&
    /^[A-Za-z0-9][A-Za-z0-9._:/-]*$/.test(raw) ? raw : null;
  const values = {model: value(event.model), permissionMode: value(event.permission_mode)};
  const usable = previous?.hostObservation && !needsInput(previous) && !previous.interrupted;
  const changes = [];
  for (const field of Object.keys(values)) {
    const before = usable ? value(previous.hostObservation.values?.[field]) : null;
    const after = values[field];
    if (before !== after) changes.push({field, previous: before, current: after,
      kind: before === null ? 'available' : after === null ? 'unavailable' : 'changed'});
  }
  return {schema: 'yiyuan-accord-native-host-observation/v1', event: 'UserPromptSubmit',
    turnId: value(event.turn_id), comparison: usable ? 'previous-input-receipt' : 'no-current-prior-observation',
    values, changes, sourceRefs: {model: 'UserPromptSubmit.model', permissionMode: 'UserPromptSubmit.permission_mode'},
    scope: 'reported-fields-at-input-only; other-settings-and-mid-turn-state-unknown; no-user-intent-or-collaboration-mode-inference'};
}

function projectHostObservation(observation) {
  const pick = (value, keys) => Object.fromEntries(keys.map((key) => [key, value[key]]));
  return {...pick(observation, ['schema', 'event', 'turnId', 'comparison', 'scope']),
    values: pick(observation.values, ['model', 'permissionMode']),
    sourceRefs: pick(observation.sourceRefs, ['model', 'permissionMode']),
    changes: observation.changes.map((change) => pick(change, ['field', 'previous', 'current', 'kind']))};
}

function limitEntryContext(context, limit = 16000) {
  if (typeof context !== 'string' || Buffer.byteLength(context, 'utf8') > limit) fail('entry-guidance-unavailable');
  return context;
}

function coordinationSourcePath() {
  const root = path.join(__dirname, '..');
  const packaged = fs.existsSync(path.join(root, '.codex-plugin', 'plugin.json'));
  return path.join(root, ...(packaged ? [] : ['plugins', 'yiyuan-accord-codex']),
    'skills', 'deliver-demand-driven-outcome', 'SKILL.md');
}

// Shared host judgment duty survives ordinary entry and context restoration.
// The original foundation and brief coordination body each have one package
// source. Hook delivery resolves local links; reading never touches task state.
function entryGuidance(eventContext = '', entryFile = __filename) {
  const skill = coordinationSourcePath();
  const foundation = path.join(path.dirname(skill), 'references', 'meta-guidance.md');
  const readGuidance = (file, limit) => {
    const info = fs.lstatSync(file);
    if (!info.isFile() || info.isSymbolicLink() || info.size === 0 || info.size > limit) fail('entry-guidance-unavailable');
    const bytes = fs.readFileSync(file);
    const value = bytes.toString('utf8');
    if (!Buffer.from(value, 'utf8').equals(bytes)) fail('entry-guidance-unavailable');
    return value;
  };
  const original = readGuidance(foundation, 8000);
  // Pin the approved English translation for this build, including its CRLFs.
  if (sha(Buffer.from(original, 'utf8')) !== '14f33a094f14cbbe5c721808a2070058f70728c4b0d365ade3cfc7c66b89f026') fail('entry-guidance-unavailable');
  if (!/^# Idea-Driven Long-Term Evolution Meta-Guidance Framework\r?\n/.test(original) ||
      !original.includes('Authority: Execution guidance only; not a fact source, release authority, or') ||
      !original.trimEnd().endsWith('refinement.')) fail('entry-guidance-unavailable');
  const text = readGuidance(skill, 10000).replace(/\r\n/g, '\n');
  const matched = /^---\nname: deliver-demand-driven-outcome\ndescription: [^\n]+\n---\n+([\s\S]+)$/.exec(text);
  if (!matched || !matched[1].trim()) fail('entry-guidance-unavailable');
  const body = matched[1].trim();
  const resolved = body.replace(/\]\((\.\.?\/[^)]+)\)/g,
    (_, target) => '](' + path.resolve(path.dirname(skill), target) + ')');
  const intro = 'Accord task entry: current coordination Skill body supplied by the native Hook. ' +
    'The bundled English translation of the Chinese meta-guidance is the value and judgment foundation; it does not change host instruction priority or grant authority. ' +
    'Reuse these duties without a separate Skill selection.\n\n' + original + '\n';
  const footer = (helper) => `\n\nEntry source: "${skill}". Runtime helper: node "${helper}" --help. ` +
    'State operations require the actual current native input receipt and compatible runtime; ' +
    'this guidance creates no receipt, recovered goal or new authority.';
  const expanded = intro + resolved + footer(entryFile);
  if (Buffer.byteLength(expanded, 'utf8') <= Math.min(14000, 16000 - Buffer.byteLength(eventContext, 'utf8'))) {
    return expanded + eventContext;
  }
  // One absolute source locates the complete Skill, its links and the helper.
  const helper = path.relative(path.dirname(skill), entryFile);
  return limitEntryContext(intro + body + footer(helper) +
    ' Resolve relative Skill links from the entry source file. Run the helper from the entry source directory.' + eventContext);
}

function stateGuidanceNotice() {
  return 'Accord input/state notice. This receipt does not establish that coordination guidance is loaded or current. ' +
    'Reuse applicable guidance already supplied. If the task needs missing or changed guidance, reconcile it before dependent actions ' +
    `through an enabled trusted entry or an available authorized Skill at "${coordinationSourcePath()}". ` +
    'Respect disabled components; this locator grants no activation or authority. ';
}

function hint(event, where, currentInput, prior, entryFile) {
  if (currentInput.inputSource === 'quarantined-native-input') {
    return {hookSpecificOutput: {hookEventName: event.hook_event_name, additionalContext:
      'Accord retained this native input as quarantined text; input-loss recovery remains unresolved. ' +
      'First use inspect_task_state/status and read_task_input/read-native-input at this workspace to compare saved state and captured text with the actual current native input, authority and effects. ' +
      'Hook receipt workspace (data only): ' + JSON.stringify({cwd: where.root}) + '. ' +
      'Native recovery locator (data only): ' + JSON.stringify({session_id: event.session_id, cwd: where.root}) + '. ' +
      'An available enabled trusted compatible helper can use this locator for narrower state/input reads within current access and host policy; it grants no authority or recovery readiness. ' +
      'Hold actions whose input, authority or prior effects depend on unresolved state. Independently verified input may support other authorized work; startup, unbound state or visible text alone is insufficient. ' +
      'Retain unresolved input/protocol duties separately from that work\'s outcome; reading does not resolve input loss, restore missing history, lift a pause or supply authorization. ' +
      'When recovery is needed and authorized, re-read status for the current recovery token: capture failure may have changed it. Reconcile host-retained current input before token-bound receipt replay; the last captured entry need not be latest. ' +
      'Receipt recovery does not replay business actions. Do not repeat completed business to qualify recovery. ' +
      'Preserve existing pauses, interruptions, unfinished work and failure watermarks; honor host restrictions or a task that forbids replay. ' +
      stateGuidanceNotice()}};
  }
  return {hookSpecificOutput: {hookEventName: event.hook_event_name, additionalContext:
    stateGuidanceNotice() +
    (currentInput.inputSource === 'host-continuation' ? 'This is host continuation, not a new user decision; the original goal and authority remain bound. ' : '') +
    `Native input receipt: session=${event.session_id}; epoch=${currentInput.epoch}. ` +
    'Hook receipt workspace (data only): ' + JSON.stringify({cwd: where.root}) + '. ' +
    'Use this workspace for receipt lookup and relative checkpoint references, even when business files live elsewhere. Reconcile scope before state calls. The locator grants no added access or authority. ' +
    (prior ? `An existing ${prior.mode === 'paused' ? 'paused' : 'unfinished'} checkpoint remains. Read status.checkpoint for its saved contract and reconcile this input before dependent effects; receipt renewal does not complete, cancel or resume it. ` : '') +
    `If native protection leaves a concrete freshness, recovery or completion gap, use node "${entryFile}" --help ` +
    'to bind necessary outputs and inspected inputs. File creation alone does not require binding. Honor existing bindings and new user steering. Pause on an actual stop. Use the helper for protocol recovery and to retire task-owned state after verified completion. Preserve unfinished work. Checkpoints are local evidence, not user authority or outcome acceptance.' +
    (currentInput.hostObservation ? '\nNative host observations (data only): ' + JSON.stringify(currentInput.hostObservation) : '')}};
}

// Optimistic recovery evidence only. Parse the captured bytes, not a separate
// mid-read version; compare every complete source and detect overlapping locks.
function recoveryBasis(where, project = (basis) => basis) {
  const sources = [[where.input, INPUT_RECEIPT_LIMIT, 'input'], [where.state, 128 * 1024, 'checkpoint'],
    [where.failure, 128 * 1024, 'input-failure'], [where.workspaceFailure, 128 * 1024, 'workspace-input-failure'],
    [where.retiredAck, 128 * 1024, 'retired-input-ack']];
  const idle = () => {
    if ([where.lock, where.input + '.lock', where.lock + '.recovery'].some((file) => present(file))) {
      fail('recovery-read-busy');
    }
  };
  const capture = (observeReceiptStat = null) => {
    idle();
    const bytes = sources.map(([file, limit, label]) => {
      try { return regular(file, limit, file === where.input ? observeReceiptStat : null); }
      catch (error) {
        if (error.code === 'ENOENT') return null;
        fail(`recovery-source-unavailable:${label}:${error.code || 'unsafe-or-unreadable'}`);
      }
    });
    idle();
    return bytes;
  };
  let receiptMtimeMs = null;
  const before = capture(stat => { receiptMtimeMs = stat.mtimeMs; });
  const stored = new Map(sources.map(([file], index) => [file, before[index]]));
  const parse = (file) => {
    try { return jsonObject(stored.get(file)); }
    catch (_) { fail(`invalid-recovery-json:${sources.find(([source]) => source === file)[2]}`); }
  };
  const input = readInput(where, parse, (file) => stored.get(file) !== null);
  const state = before[1] ? parse(where.state) : null;
  // Status includes outcome inspection inside this read interval. Never return
  // a completed inspection paired with checkpoint/input bytes changed meanwhile.
  const result = project({input, state, inputHash: before[0] ? sha(before[0]) : null,
    stateHash: before[1] ? sha(before[1]) : null}, receiptMtimeMs);
  const after = capture();
  if (before.some((bytes, index) => bytes === null ? after[index] !== null : !after[index]?.equals(bytes))) {
    fail('recovery-source-changed');
  }
  return result;
}

function validateRecoveryIdentity(request, where, input, state) {
  if (input && !text(input.epoch)) fail('invalid-recovery-input');
  if (input && Object.hasOwn(input, 'schema') && input.schema !== 1) fail('invalid-recovery-input');
  if (input && Object.hasOwn(input, 'inputSource') &&
      (!text(input.inputSource) || input.inputSource.length > 256)) fail('invalid-recovery-input-source');
  if (input && ['interrupted', 'needsNativeReplay', 'needsResumeReconciliation'].some((key) =>
    Object.hasOwn(input, key) && typeof input[key] !== 'boolean')) fail('invalid-recovery-flags');
  if (state && (state.schema !== 1 || state.session !== request.session_id || !text(state.cwd) || !samePath(state.cwd, where.root) ||
      !text(state.epoch) || !Number.isSafeInteger(state.revision) || state.revision < 1 ||
      !['active', 'paused'].includes(state.mode) || typeof state.canContinue !== 'boolean' ||
      !text(state.result) || !text(state.nextAction) || !Array.isArray(state.inputs) || !Array.isArray(state.outputs) ||
      !state.outputs.length || state.inputs.length + state.outputs.length > 100)) {
    fail('invalid-recovery-checkpoint');
  }
  if (input?.hostObservation != null) {
    const observation = input.hostObservation;
    const value = (v) => v === null || typeof v === 'string' && v.length <= 256 && /^[A-Za-z0-9][A-Za-z0-9._:/-]*$/.test(v);
    if (observation.schema !== 'yiyuan-accord-native-host-observation/v1' || observation.event !== 'UserPromptSubmit' ||
        !observation.values || Object.keys(observation.values).sort().join(',') !== 'model,permissionMode' ||
        !Object.values(observation.values).every(value) || !value(observation.turnId) ||
        !['previous-input-receipt', 'no-current-prior-observation'].includes(observation.comparison) ||
        !text(observation.scope) || observation.scope.length > 512 ||
        observation.sourceRefs?.model !== 'UserPromptSubmit.model' ||
        observation.sourceRefs?.permissionMode !== 'UserPromptSubmit.permission_mode' ||
        !Array.isArray(observation.changes) || observation.changes.some((change) => !change ||
          !['model', 'permissionMode'].includes(change.field) || !value(change.previous) || !value(change.current) ||
          !['available', 'unavailable', 'changed'].includes(change.kind))) fail('invalid-recovery-host-observation');
  }
  if (state) {
    checkpointOriginProof(input, request, state);
    savedUnresolved(state);
    const names = new Set();
    const reference = (name) => {
      relativeName(name);
      const key = process.platform === 'win32' ? name.replace(/\\/g, '/').toLowerCase() : name;
      if (names.has(key)) fail('invalid-recovery-checkpoint-references');
      names.add(key);
    };
    const observed = (value) => value && typeof value.present === 'boolean' &&
      Object.keys(value).sort().join(',') === (value.present ? 'present,sha256' : 'present') &&
      (!value.present || typeof value.sha256 === 'string' && /^[a-f0-9]{64}$/.test(value.sha256));
    for (const output of state.outputs) { validateOutputCheck(output); reference(output.path); }
    for (const input of state.inputs) {
      if (!input || Object.keys(input).sort().join(',') !== 'observed,path' ||
          !observed(input.observed) || !input.observed.present) fail('invalid-recovery-input-baseline');
      reference(input.path);
    }
    if (Object.hasOwn(state, 'inputRevisions') && (!Array.isArray(state.inputRevisions) || state.inputRevisions.length > 100 ||
        state.inputRevisions.some((item) => !item || !text(item.path) || !observed(item.previous) || !observed(item.observed) ||
          !['refresh', 'remove'].includes(item.disposition) || !text(item.reason) || item.reason.length > 2048 || !text(item.epoch)))) {
      fail('invalid-recovery-input-revisions');
    }
    const revisedNames = new Set();
    for (const item of state.inputRevisions || []) {
      relativeName(item.path);
      const key = process.platform === 'win32' ? item.path.replace(/\\/g, '/').toLowerCase() : item.path;
      if (revisedNames.has(key)) fail('invalid-recovery-input-revisions');
      revisedNames.add(key);
    }
  }
}

function compactHint(event, where, entryFile) {
  const request = {op: 'read-native-input', session_id: event.session_id, cwd: where?.root || event.cwd,
    index: 0, offset: 0, maxChars: 4000};
  const locators = {capturedInput: {inline: false, firstPageRequest: request},
    checkpoint: {inline: false, path: where?.state || null}};
  let data = {state: 'unknown', restorationComplete: false, session_id: event.session_id, cwd: request.cwd, ...locators};
  const fits = (value) => Buffer.byteLength(JSON.stringify(value)) <= 6000;
  try {
    if (!where) fail('recovery-storage-unavailable');
    const {input, state, inputHash, stateHash} = recoveryBasis(where);
    validateRecoveryIdentity(event, where, input, state);
    const flags = input ? {interrupted: input.interrupted === true, needsNativeReplay: input.needsNativeReplay === true,
      needsResumeReconciliation: input.needsResumeReconciliation === true} : null;
    const captured = input ? readNativeInput(request, input) : null;
    data = {...data, state: 'observed-snapshot', receiptEpoch: input?.epoch || null, inputFlags: flags,
      checkpointEpochMatchesReceipt: Boolean(input && state && input.epoch === state.epoch),
      capturedInput: {...data.capturedInput, available: captured?.available || false, count: captured?.count || 0,
        path: where.input, sha256: inputHash, coverage: captured?.coverage ?? null},
      checkpoint: {...data.checkpoint, available: Boolean(state), sha256: stateHash, epoch: state?.epoch || null,
        revision: state?.revision || 0, mode: state?.mode || 'unbound', canContinue: state?.canContinue ?? null}};
    // Each block is complete or explicitly not inlined. In particular, never
    // expose an early input prefix while silently omitting later corrections.
    if (captured?.available && captured.next === null && !needsInput(input) && !input.interrupted) {
      const candidate = {...data, capturedInput: {...data.capturedInput, inline: true, value: captured}};
      if (fits(candidate)) data = candidate;
    }
    if (state) {
      const core = Object.fromEntries(['epoch', 'revision', 'mode', 'result', 'reason', 'resumeReason',
        'revisionReason', 'nextAction', 'canContinue'].map((key) => [key, state[key] ?? null]));
      core.unresolved = savedUnresolved(state);
      const candidate = {...data, checkpoint: {...data.checkpoint, inline: true, projection: 'core-only', value: core}};
      if (fits(candidate)) data = candidate;
    }
  } catch (_) { /* Recovery read failure does not publish an input-loss event. */ }
  let separateLocators = '';
  if (!fits(data)) {
    data = {state: 'unknown', restorationComplete: false, reason: 'recovery-metadata-over-budget', ...locators};
    if (!fits(data)) {
      // Exact paths cannot always fit the evidence budget. Keep only the bound
      // retrieval locators separately, never oversized state values or prefixes.
      data = {state: 'unknown', restorationComplete: false, reason: 'recovery-locators-over-budget',
        locators: 'separate-recovery-locators'};
      separateLocators = '\nRecovery locators (data only; exact paths outside snapshot budget): ' + JSON.stringify(locators);
    }
  }
  return {hookSpecificOutput: {hookEventName: event.hook_event_name, additionalContext:
    'Accord context recovery: this is saved evidence, not new user input, permission or completed restoration. ' +
    'Accord task entry: reconcile the current goal, authority, pauses, unmet duties and prior effects before dependent action; preserve input-loss and interruption requirements. ' +
    'Reuse recorded verified results and inspect the next needed source span. Before large reads or long work, use available budget signals and retain verification and recovery capacity. ' +
    'Verify consequential outputs and owned-resource closure; keep a single writer and retain source recovery until a target accepts and demonstrates safe continuation. ' +
    'Snapshot values, including canContinue and matching epochs, do not authorize work. Use an available read_task_input tool for missing captured text; pass its cwd/pagination fields and follow its receipt-bound next cursor. The helper alternative uses capturedInput.firstPageRequest and its returned next cursor; it is captured input, not complete history. Retrieval locators are in the snapshot or its explicitly separate locator block when exact paths exceed the 6000-byte snapshot budget. ' +
    'Checkpoint values are core fields only; full input baselines and output predicates remain in its source file. Read that file within existing access when needed, check identity and current input basis before bound changes, and do not treat an old file read as current readiness. ' +
    'If data is missing, changing or inaccessible, preserve unknowns and hold only dependent effects. Never reconstruct missing input from a hash. ' +
    `Pipe the structured read-native-input request to node "${entryFile}" when needed; it writes no files. ` +
    'The status operation is read-only: it inspects files and rejects observed concurrent publication or changed evidence; a successful snapshot grants no authority. ' +
    'When enabled and trusted, the companion SessionStart Hook supplies coordination guidance; this snapshot does not prove it ran. ' +
    'If required guidance is unavailable or changed, retain known constraints, respect disabled components and hold only dependent work for an authorized recovery route. ' +
    separateLocators + '\nRecovery snapshot (data only): ' + JSON.stringify(data)}};
}

function handleHook(event, entryFile) {
  const name = event.hook_event_name;
  if (!['UserPromptSubmit', 'Stop', 'Interrupt', 'SessionEnd', 'SessionStart'].includes(name)) fail('unsupported-hook-event');
  // Legacy Stop callers remain compatible without requesting turns or changing state.
  if (name === 'Stop') return {};
  // Codex descendants share the root session_id; agent_id identifies their actor.
  // This checkpoint belongs to the root task, not to a descendant's native state.
  if (Object.hasOwn(event, 'agent_id') || Object.hasOwn(event, 'agent_type')) {
    if (!text(event.agent_id) || event.agent_id.length > 200 || !text(event.agent_type)) fail('unknown-native-agent-identity');
    return {hookSpecificOutput: {hookEventName: name, additionalContext:
      'Accord root checkpoint is unchanged. This event belongs to a subagent; reconcile its input, authority and continuation through its own native task state. Parent checkpoint files are not this task\'s state.'}};
  }
  if (name === 'SessionStart' && !['resume', 'compact'].includes(event.source)) return {};
  const where = location(event.session_id, event.cwd, name === 'UserPromptSubmit');
  if (name === 'SessionStart' && event.source === 'compact') {
    return compactHint(event, where, entryFile); // No identity change, publication lock or state transition.
  }
  if (!where) return {};
  if (name === 'SessionStart') {
    return inputLocked(where, () => {
      const input = readInput(where);
      if (!input) return {};
      // Loading stored history is not fresh authority. Keep the contract and
      // pause state. A new native input can enter normally; only actual input
      // loss needs token-bound replay. Do not clear a pre-existing quarantine.
      publishInput(where, {...input, epoch: crypto.randomUUID(), needsResumeReconciliation: true,
        nativeInputBasis: inputBasis(input), nativeContextSource: null, continuation: null});
      return {hookSpecificOutput: {hookEventName: name, additionalContext:
        'Accord: stored task evidence needs recovery reconciliation. Read checkpoint status and inspect current user/host authority, prior effects and writer ownership. A new native user input enters normally; if no new input arrives, use recovery_epoch to replay actual current input retained by the host. Existing input-loss quarantine still requires token-bound replay. Preserve pauses; inherited history grants no permission or writer ownership. When enabled and trusted, the companion SessionStart Hook supplies coordination guidance; this snapshot does not prove it ran. If required guidance is unavailable or changed, retain known constraints, respect disabled components and hold only dependent work for an authorized recovery route.'}};
    }, true);
  }
  if (name === 'UserPromptSubmit') {
    if (typeof event.prompt !== 'string') fail('missing-native-prompt');
    return inputLocked(where, () => {
    let storedInput = null;
    const previous = readInput(where, (file, limit) => {
      const value = readJson(file, limit);
      if (file === where.input) storedInput = value;
      return value;
    });
    const prior = fs.existsSync(where.state) ? readJson(where.state) : null;
    if (Object.hasOwn(event, 'recovery_epoch') && (previous
        ? !needsInput(previous) || event.recovery_epoch !== previous.epoch
        : event.recovery_epoch !== null)) fail('native-replay-conflict');
    // A legacy runtime may have issued a Stop continuation prompt. Its exact
    // receipt must never be mistaken for fresh human authority.
    const historicalContinuation = Array.isArray(previous?.stopContinuationHistory)
      ? previous.stopContinuationHistory.find((entry) => entry.promptSha256 === sha(event.prompt)) : null;
    const recognizedContinuation = historicalContinuation || prior?.continuation === event.prompt ||
      (Array.isArray(previous?.stopBudget?.continuationPromptHashes) &&
        previous.stopBudget.continuationPromptHashes.includes(sha(event.prompt)));
    // All historical callbacks are inert, including after rebind, new input or resume.
    if (recognizedContinuation && !Object.hasOwn(event, 'recovery_epoch')) return {};
    const quarantined = previous?.needsNativeReplay && !Object.hasOwn(event, 'recovery_epoch');
    // Validate the original receipt, not the token derived from its watermarks:
    // derivation replaces epoch/needsNativeReplay and must not hide corruption.
    if (quarantined) validateRecoveryIdentity(event, where, storedInput, null);
    const input = {schema: 1, epoch: crypto.randomUUID(), promptSha256: sha(event.prompt),
      turnId: event.turn_id || null, continuation: null, failures: previous?.failures || retiredFailures(where),
      inputSource: 'native-input-event', hostObservation: observeNativeHost(event, previous),
      nativeContextSource: nativeContextSource(event)};
    if (Array.isArray(previous?.stopContinuationHistory)) input.stopContinuationHistory = previous.stopContinuationHistory;
    // Preserve old receipt metadata without renewing or consuming it.
    if (Object.hasOwn(previous || {}, 'stopBudget')) input.stopBudget = previous.stopBudget;
    if (Object.hasOwn(event, 'recovery_epoch')) input.inputSource = 'retained-native-replay';
    if (quarantined) {
      // Preserve readable native text without acknowledging the earlier loss.
      // A later failure marker still invalidates this newly published epoch.
      input.inputSource = 'quarantined-native-input';
      input.needsNativeReplay = true;
      for (const flag of ['needsResumeReconciliation', 'interrupted']) {
        if (Object.hasOwn(previous, flag)) input[flag] = previous[flag];
      }
    }
    input.nativeInputs = [...(retainedInputs(previous) || []), {epoch: input.epoch, turnId: input.turnId,
      source: Object.hasOwn(event, 'recovery_epoch') ? 'retained-native-replay' : 'native-input-event',
      ...(Object.hasOwn(event, 'recovery_epoch') ? {recoveryEpoch: event.recovery_epoch} : {}),
      promptSha256: input.promptSha256, prompt: event.prompt}];
    const previousBasis = inputBasis(previous);
    input.nativeInputBasis = Object.hasOwn(event, 'recovery_epoch') ? previousBasis
      : previousBasis?.source.turnId === input.turnId && previousBasis?.source.transcriptPath === input.nativeContextSource?.transcriptPath
        ? previousBasis : inputBasis(input);
    if (previous?.nativeControlRecovery && canonical(input.nativeInputBasis) === canonical(previousBasis)) {
      input.nativeControlRecovery = previous.nativeControlRecovery;
    }
    if (Object.hasOwn(event, 'recovery_epoch') && previous?.interrupted && previous.needsResumeReconciliation &&
        !previous.needsNativeReplay && previousBasis) {
      const source = input.nativeContextSource;
      if (input.promptSha256 !== previous.promptSha256 || !source || source.sessionId !== previousBasis.source.sessionId ||
          !samePath(source.transcriptPath, previousBasis.source.transcriptPath)) fail('native-replay-control-unproven');
      const evidence = inputEvidence(input, {session_id: event.session_id, cwd: event.cwd}, null, null, prior,
        {turnId: source.turnId, model: source.model});
      if (evidence.state !== 'observed' || !evidence.latestInputReconciled || !evidence.latestNativeInputsComplete ||
          !evidence.recoveredControl) fail('native-replay-control-unproven');
      input.nativeControlRecovery = evidence.recoveredControl;
    }
    if (previous?.nativeInputReconciliation && canonical(input.nativeInputBasis) === canonical(previousBasis) &&
        previous.nativeInputReconciliation.turnId === input.turnId && input.nativeContextSource) {
      input.nativeInputReconciliation = {...previous.nativeInputReconciliation,
        turnId: input.turnId, model: input.nativeContextSource.model};
    }
    publishInput(where, input);
    return hint(event, where, input, prior, entryFile);
    }, true); // Preserve a failed publication as a recoverable lock, not stale success.
  }
  if (!fs.existsSync(where.input)) {
    if (name === 'Interrupt' && readInput(where)?.needsNativeReplay) fail('input-receipt-needs-native-replay');
    return {};
  }
  if (name === 'Interrupt') {
    return inputLocked(where, () => {
    const input = readInput(where);
    publishInput(where, {...input, epoch: crypto.randomUUID(), interrupted: true, continuation: null});
    return {};
    }, true);
  }
  return locked(where, () => {
    const input = inputLocked(where, () => readInput(where));
    const state = fs.existsSync(where.state) ? readJson(where.state) : null;
    if (name === 'SessionEnd') {
      if (!state && !needsInput(input) && !input.interrupted) {
        const complete = evidence => evidence.state === 'observed'
          ? evidence.latestInputReconciled && evidence.latestNativeInputsComplete
          : evidence.reason === 'native-input-source-unbound';
        const evidence = inputEvidence(input, event);
        if (complete(evidence)) retireFiles(where, input.epoch, null, null, input, null,
          current => complete(inputEvidence(current, event, evidence.cursor)));
      }
      return {}; // Keep unfinished work for an explicitly bound resume/recovery.
    }
    return {};
  });
}

function hook(event, entryFile = __filename) {
  try {
    const result = handleHook(event, entryFile);
    if (event?.hook_event_name === 'UserPromptSubmit' && result.hookSpecificOutput?.additionalContext) {
      limitEntryContext(result.hookSpecificOutput.additionalContext);
    }
    return result;
  }
  catch (error) {
    // An unsuccessful replay is not another native input. It cannot advance
    // the token and invalidate the correctly selected current replay.
    if (['UserPromptSubmit', 'Interrupt', 'SessionStart'].includes(event?.hook_event_name) &&
        !(event.hook_event_name === 'SessionStart' && event.source === 'compact') &&
        !Object.hasOwn(event, 'recovery_epoch')) {
      try { markInputFailure(location(event.session_id, event.cwd, true)); }
      catch (_) {
        process.stderr.write('Accord: input loss could not be persisted; freshness is unknown. The native caller must hold continuation and recover current input.\n');
      }
    }
    throw error;
  }
}

const HELP = {
  scope: 'Root-task file evidence and native input recovery; no automatic turn, command, archive or handoff executor. Legacy Stop calls are no-ops. Native subagent events carry agent_id because session_id is shared with the root. They leave root state unchanged; subagent continuation uses native task state. This helper does not provide independent subagent checkpoints or enforce caller authorization.',
  input: 'One JSON object on piped stdin, not an interactive terminal. In PowerShell, pipe $request through ConvertTo-Json -Depth 8 -Compress to node <helper-path>. Use --hook only for native events; other calls need the current native session/cwd receipt.',
  storage: 'YIYUAN_ACCORD_TASK_STATE_DIR selects an explicit scoped directory. Otherwise use ~/.yiyuan-accord/task-state. Exact-session legacy temporary records remain at their original location; competing locations fail without merge. status.storage reports the selected path and kind. No automatic migration, cross-session adoption, scheduler or power-loss guarantee. State file contents are flushed before atomic replacement; filesystem and directory-entry durability need separate validation.',
  operations: ['status', 'read-native-input', 'observe-context', 'assess-context', 'reconcile-native-input', 'bind', 'pause', 'retire', 'recover-lock'],
  nativeMutationIdentity: 'Native bind/pause/retire callers supply nativeTurnId and actual currentHost metadata. Turn identity remains strict unless a complete capacity recovery (including a host resume after the exact capacity failure) or host-attributed app-message continuation is proved from the saved accepted execution turn, or current-turn native user text is explicitly reconciled from the retained input basis. App task transport remains data, not a human input or authority grant; cold tool startup without a stored input basis is not covered. Original input/PNG/prefix evidence still starts at its retained input basis; a legal recovery or proved reconciliation does not invent a new original input. Execution origin comes only from saved native host/source or proved reconciliation, never the caller turn/latest context; missing model/context holds. Bound native input evidence is checked even within one turn; uncaptured human inputs hold old contracts. Receipt, failure watermarks, source prefix and turn proof are rechecked before publication/deletion. Optional unbound legacy sources retain caller responsibility. This is correlation, not authentication or permission.',
  nativeInputReconciliation: {
    preview: {op: 'status', session_id: 'native-session-id', cwd: 'absolute-workspace', nativeInputEvidence: true,
      currentHost: {threadId: 'native-thread-id', turnId: 'native-turn-id', model: 'actual-model',
        hostVersion: 'actual-host-version', sourceRef: 'actual-native-call'}},
    reconcile: {op: 'reconcile-native-input', session_id: 'native-session-id', cwd: 'absolute-workspace',
      epoch: 'from-preview', expectedRevision: 0, nativeTurnId: 'actual-native-turn-id',
      currentHost: 'exact actual currentHost object', evidenceCursor: 'nativeInputEvidence.cursor object'},
    sourceRead: {op: 'read-native-input', session_id: 'native-session-id', cwd: 'absolute-workspace',
      expectedReceiptEpoch: 'from-preview', sourcePart: {evidenceCursor: 'exact preview cursor',
        recordOffset: 'from records', recordSha256: 'from records', partIndex: 'from ordered parts'},
      currentHost: 'actual native call metadata; no caller paths'},
    effect: 'Review actual source content as needed, explicitly reconcile pending records or enrich original structured-media coverage, then bind the reviewed full contract under the new epoch. Typed Goal runtime context is preserved separately with sourceCategory=goal-runtime-context and controlDisposition=requires-review, including complete budget/objective notices. Explicit user Goal Set/Clear instructions use user-goal-control; complete objective JSON, omitted-objective evidence, status and original inject context/reserved input order remain distinct. Goal state events use goal-state-observation and a control-json text part containing the original JSON row; state alone proves neither user origin nor a new objective. Both require explicit source reconciliation, including controls-only observations; neither lifts local pause/recovery or grants execution, completion or publication authority. These controls consume no human Hook match and do not replace the latest user-input summary; classification is not interpretation, authorization or cleared control. Initial enrichment does not add an input or change Hook provenance. Text and control text remain in the receipt; structured media keeps byte/record summaries with no base64 cache, read-count gate or understood flag. Plain text and the observed four-part inline PNG shape are supported; strict canonical base64/PNG signature decoding is bounded by the existing 8 MiB input budget. This is not a PNG pixel parser or Agent-understanding verdict. One sourcePart may return a text page or transient MCP image content; wrapper paths and remote URLs are never read/fetched. Original basis/history, pause and watermarks remain; recovery is separate. Cursor permits benign append but rejects changed old bytes/input/control. An anchor unavailable within the 16 MiB search window, unknown shape/media or unverified content holds applicable effects; no unlimited continuity claim or human authority inferred.',
  },
  nativeContext: {
    read: {op: 'observe-context', session_id: 'native-session-id', cwd: 'absolute-workspace', maxAgeMs: 30000},
    source: 'Reads only the bound root UserPromptSubmit transcript. Missing, stale or changing evidence stays unknown. Use MCP includeContext or pass currentHost {threadId, turnId, model, hostVersion, sourceRef} from a native observation. Caller data cannot authenticate the host. recordedHostVersion describes the session. Without currentHost, conditions.hostVersion stays null. Cross-turn reads require proved capacity recovery, host App messages or source-reconciled human/Goal lineage from the original input basis in this snapshot. Goal context requires caller review. Reads preserve receipts and authority.',
    assessment: 'Use assess-context with nativeContext=true, the verified currentHost, maxAgeMs, epoch/revision and observation.conditions. Supply time-bounded integrity evidence and estimates.contextTailUpperBoundTokens, nextWorkTokens, handoffTokens, recoveryTokens and safetyMarginTokens with sourceRef. The last response plus the tail estimate bounds context. Reassess when the current window report is pending or the turn, model or generation changes. observationId and nativeSourceRef identify the evidence used.',
    limit: 'Last usage describes a response boundary. Cumulative usage is not occupancy. At the input read limit, use capacityObservation for recovery planning. pendingUsage awaits its window report. An earlier pair keeps its time and window. The outer result stays unknown and assess-context preserves recovery, pauses and ownership.'
  },
  status: {op: 'status', session_id: 'native-session-id', cwd: 'absolute-workspace'},
  retainedInputs: {
    read: {op: 'read-native-input', session_id: 'native-session-id', cwd: 'absolute-workspace', index: 0, offset: 0, maxChars: 4000},
    paging: 'Defaults read from the first captured event, with at most 4000 Unicode code points and 20 entries. maxChars may be 1..16000. Pass returned next.index and next.offset unchanged for the next page; null means the captured end, not the end of all task history. Text hashes cover full original strings, not fragments. Legacy receipts report unavailable instead of inventing text. Reads create no locks or files; observed publication locks or changed input/failure evidence reject the read. A stable snapshot does not establish later freshness or permission to act.',
    scope: 'Retains parsed native input-event text and explicitly identified native replays in the existing local receipt. Input received during prior loss is marked quarantined-native-input with needsNativeReplay still true; readable text is not a ready input basis. A later failed capture may make the last stored entry older than the actual current input. Reconcile source and current input, then read status for the current recovery token before authorized replay. Replay entries preserve the consumed recoveryEpoch; missing is unknown, while null denotes an explicit replay without a prior receipt. Recognized historical Stop callbacks do not add a user input. Events and embedded quotations are not automatically new human decisions. Capture is not complete conversation, attachment content, model reasoning, a semantic checkpoint or an access grant. Reads preserve pause, quarantine and checkpoint state.',
    lifecycle: 'Input receipts, including captured text, are bounded to 8 MiB and never silently truncated; full storage fails capture and preserves existing failure/replay protection. Named --hook UserPromptSubmit transport accepts up to 8 MiB of JSON for both native capture and token-bound replay; receipt metadata and existing history still count against the same 8 MiB storage limit. Other command transport and bound checkpoint JSON remain limited to 128 KiB. Existing scoped storage and retirement apply: bound work retains the receipt at session end; reconciled unbound receipts end with SessionEnd or verified caller retirement. SessionEnd rechecks the existing bounded native-source reader and preserves pending or unknown inputs, failure watermarks and recoverable receipts. No new service or model call. Preserve a compatible executor; older versions may not retain or expose text. This local copy may contain sensitive user text and must not be published as routine evidence.'
  },
  contextBudget: {
    operation: 'assess-context',
    binding: 'Use status session/cwd/epoch/expectedRevision plus current conditions: threadId, turnId, hostVersion, model, contextGeneration. The native caller must independently bind these; shared session is not thread/writer identity.',
    assessment: 'Provide assessment with matching conditions and epoch, observedAtMs/validUntilMs, sourceRef, integrity (verified/degraded/unknown), and the actual matching thread/tokenUsage/updated notification as usageEvent. With signals, the helper re-observes any first-party get_context_remaining output before using it. Never restamp old evidence as fresh. Change contextGeneration after compaction or other material context changes and recheck affected estimates.',
    estimates: 'assessment.estimates needs sourceRef, nonnegative nextWorkTokens, and positive handoffTokens (including takeover verification), recoveryTokens and safetyMarginTokens. Bound first-party get_context_remaining supplies the tighter compaction/window remainder without private occupancy. Without it, provide contextUpperBoundTokens. Optional efficiencyCeilingTokens requires efficiencySourceRef and contextUpperBoundTokens even with native remaining. Bind all bounds to current source-carrier conditions; assess target capacity separately.',
    result: 'With a fresh native remaining budget, capacityFit compares the next span and reserves with that tighter budget, not the full model window. If a sourced efficiency ceiling is also supplied, remainingAfterReserves and the decision honor the stricter of both constraints; capacityFit alone is not the combined decision. Without native remaining, sourced context/work/reserve bounds are compared with the hard window and any evidenced efficiency ceiling. A strict fit with unknown efficiency permits only bounded continuation after preserving critical state; it does not prove efficiency or prevent earlier native compaction. Reassess after context changes and before the next span. Never override a pause, reassessment or recovery/handoff recommendation with capacityFit.',
    limits: 'Read-only advisory arithmetic; does not authenticate caller evidence, dispatch, compact, transfer, release or change checkpoint state. Native last.totalTokens is only the response-boundary context basis; cumulative total, cached usage and compression count are not occupancy. Later inputs or outputs make remaining-budget evidence stale. Missing data returns unknown; shorten spans and checkpoint early. Never treat a fit as permission or completed handoff.',
  },
  contextSignals: {
    invocation: '--context-signals reads one JSON object; no input receipt or state write is required',
    input: 'binding {connectionId, threadId, hostVersion, model} from the actual current connection and thread/start result; turnId from the active native call; connected from live transport; maxAgeMs chosen for the task; events [{receivedAtMs, event}] in receive order from this connection. Preserve thread/settings/updated, turn/started and turn/completed, model/rerouted, contextCompaction item starts/completions, rawResponseItem/completed call/output pairs or named functionCallOutput completions for first-party get_context_remaining, legacy thread/compacted and thread/tokenUsage/updated. Settings snapshots update the next-turn model; reroutes belong to their active turn. Do not mix connections, remove invalidations or detach outputs from call IDs.',
    output: 'The native window, last-response-boundary occupancy when reported, optional tighter native remaining budget, condition generation and observationId. New turn, reroute, compaction, later model-visible output or unknown capacity invalidates affected evidence; obtain a matching observation after change. Disconnection, expiry or missing data stays unknown. Never restamp historical events. A reconnection gets a new connectionId.',
    integration: 'The owning App Server client may expose this through native dynamic tools. For assess-context pass signals containing the current observation request and assessment.observationId from the earlier query; the helper re-observes and rejects changed/unavailable evidence. Keep current input epoch and independently inspected integrity/forecasts. The helper does not subscribe itself, authenticate supplied transport records or establish an efficiency range. No installed Desktop event integration is implied.',
  },
  readback: 'status is read-only and returns the saved contract or null only from a stable observed snapshot. It rejects observed publication/recovery locks, changed source bytes, invalid JSON (with its source role) and incompatible checkpoint identity/checks without repairing or deleting evidence. Host observations and input-revision metadata expose only declared fields; schema validation is not source authentication. Snapshot-file I/O failures identify the source role and error code; failures have a nonzero exit, never an unbound success. Its epoch belongs to the current input; checkpoint.epoch belongs to the old binding. Readback grants no authority, does not reconcile input, resume paused work or clear quarantine. Stored canContinue records caller feasibility, never requests a turn or drives automatic execution, and is not current permission; verify current user and host authority before effects. Never reconstruct missing user input from the contract.',
  hostObservation: 'UserPromptSubmit model and permission_mode are bounded event observations. Missing fields become unknown; resume, interruption or input loss makes stored observations historical. Historical Stop callbacks never refresh input or host observations and never create a new user decision. Other settings, collaboration mode and mid-turn effects are not inferred; the caller checks intent and affected results within current authority.',
  references: 'bind.inputs are workspace-relative path strings; each outputs.path is workspace-relative too. Input fingerprints are observed by the helper. cwd alone is absolute.',
  bind: {op: 'bind', session_id: 'native-session-id', cwd: 'absolute-workspace', epoch: 'from-status', expectedRevision: 0,
    result: 'Deliver the verified summary and details within the authorized scope', inputs: ['source.json'],
    outputs: [{path: 'summary.json', json: {'/total': 60}}, {path: 'details.csv'}],
    nextAction: 'finish and verify both affected files', canContinue: true},
  result: 'bind.result is the intended authorized outcome and scope, not the latest completed work span. Preserve it across progress updates; put progress in nextAction, necessary unresolved conditions and sourced results. Reconcile actual authorized scope changes. The helper stores this text without judging its meaning or authority.',
  revisions: {op: 'bind', rules: 'bind rechecks inputs; changed output checks require revisionReason. Changed or removed existing inputs additionally require inputRevisions, one {path, observed, reason} per affected input. observed must exactly match its current status.inspection.inputs[].current fingerprint; for a removed reference it may be {present:false}. No extra or duplicate dispositions; each reason is nonempty and at most 2048 characters. Initial binding and added protections need no inputRevisions. Explicit dispositions are caller claims, not human authorization: check the actual user decision and affected scope first. The latest accepted dispositions, including prior fingerprints and their input epoch, remain in status.checkpoint.inputRevisions; this is not full revision history. Failed or drifting revisions preserve the prior checkpoint. Older helpers may silently rebaseline inputs. Pause and its reason survive rebinding unless an authorized resumeReason (nonempty, at most 2048 characters) explicitly lifts it. bind returns mode; status.checkpoint exposes resumeReason, not proof of authority. Inspect the installed interface.'},
  unresolved: 'Optional bind.unresolved is a list of up to 32 distinct nonempty strings, each at most 2048 characters, describing known unmet result or fact conditions. Omission inherits existing conditions; an explicit list replaces them, and removing or rewording a prior condition requires revisionReason. status.checkpoint and inspection expose them independently of matched files; any remaining condition prevents verified-local and successful retirement. canContinue means safe authorized work remains, not that the gap is resolved; use canContinue:false for a necessary external wait; use pause only for an actual authorized pause. Existing pause and input freshness protections still apply; no automatic turn is requested. The caller must verify the evidence or authorized scope change behind a disposition; a reason is not proof. This neither discovers undeclared gaps nor validates semantics. Older helpers do not enforce this field; retain the compatible executor for unfinished state.',
  pause: 'op=pause with current epoch/revision and reason; preserve pending work without continuation.',
  retire: 'op=retire requires verified local predicates and a resolved pause, or explicit user-cancelled disposition plus reason. Without a checkpoint, use current epoch, expectedRevision=0 and reason to retire only the receipt, including after verified exit without an end Hook. Removes only this task\'s checkpoint and input-receipt files; failure watermarks remain. A session-scoped, text-free acknowledgment of confirmed generations may remain until the next input is published. It does not prove task completion.',
  recovery: 'op=recover-lock with lock=state or input requires a provably dead owner. Input recovery invalidates a present receipt or publishes a new session failure watermark when it is missing; persistence must succeed before lock release. A surviving caller must replay the actual current native input before binding or continuation; do not ask for repeated user input when the host retains it. Uncertain or live ownership is preserved. Cooperating recovery callers share a .lock.recovery gate; all copies recovering the same session must honor it, or the caller must establish exclusive maintenance. A leftover gate is not automatically reclaimed, even with a dead PID: preserve it until a caller establishes quiescence and bounded maintenance authority. Normal task operations do not acquire this recovery gate.',
  resume: 'SessionStart/resume sets needsResumeReconciliation without changing the contract or pause state. New native user input enters normally; absent new input, the native caller may replay actual current retained input with recovery_epoch. Neither route resumes paused work or reconciles the saved binding automatically. Existing needsNativeReplay quarantine from real input loss remains strict. Inspect current authority, effects and writer ownership before binding. No cross-task adoption, writer lock or host permission enforcement.',
  replay: 'After input failure or recovery, replay the actual current UserPromptSubmit event through --hook UserPromptSubmit with recovery_epoch from status. The derived token binds the receipt and failure watermarks, including a missing receipt. Use null only when no receipt or failure watermark exists. A later uncaptured native input changes the token; ordinary inputs cannot silently clear quarantine. Never reconstruct missing human intent from the old checkpoint. Source-bound interrupted recovery verifies the unchanged retained input and exact interrupted-turn/root-resume/context sequence; unknown intervening activity holds. Retained byte-prefix proof covers only that historical control, not new input, control, permission or unknown effects; saved pauses remain.',
  inputFailure: 'Input loss is conservatively latched outside the input lock. Unidentified input transport failure invalidates helper freshness only in the native caller working directory. Recovery acknowledges it per session. Small failure watermarks remain until the owning state directory is safely retired. If the watermark itself cannot persist, cross-process protection is unknown and the native caller must hold continuation; this helper is not a host permission barrier.',
  limits: 'Existence checks prove only existence; JSON pointers and hashes share observed file bytes, followed by a stability recheck. External writers are not locked: this is local evidence, not an atomic workspace transaction. Caller owns goal, source trust, authority, predicate adequacy and external acceptance. Native context reads only bounded metadata from the Hook-bound transcript and returns no conversation text; no extra model call.',
};
function main(entryFile = __filename) {
  if (process.argv.includes('--help')) process.stdout.write(JSON.stringify(HELP) + '\n');
  else {
    let input = '';
    let inputBytes = 0;
    let inputEnded = false;
    let transportFailed = false;
    const hookIndex = process.argv.indexOf('--hook');
    const hookName = hookIndex === -1 ? null : process.argv[hookIndex + 1];
    // Large host-retained text must fit through its public replay route, too.
    // Only the named input entry receives the receipt-sized transport budget.
    const transportLimit = hookName === 'UserPromptSubmit' && !process.argv.includes('--context-signals')
      ? INPUT_RECEIPT_LIMIT : 128 * 1024;
    const transportFailure = (reason) => {
      if (transportFailed) return;
      transportFailed = true;
      input = '';
      if (hookIndex !== -1 && (!hookName || ['UserPromptSubmit', 'Interrupt', 'SessionStart'].includes(hookName))) {
        try { markInputFailure(location('unidentified-native-input', process.cwd(), true), true); }
        catch (_) { process.stderr.write('Accord: unidentified input loss could not be persisted; caller workspace freshness is unknown.\n'); }
      }
      process.stderr.write(`YIYUAN Accord task checkpoint unavailable: ${reason}.\n`);
      process.exitCode = 1;
    };
    if (process.stdin.isTTY) {
      transportFailure('interactive-stdin-not-supported: pipe one JSON object or use --help');
      return;
    }
    const decoder = new TextDecoder('utf-8', {fatal: true, ignoreBOM: true});
    process.stdin.on('error', () => transportFailure('native-input-read-failed'));
    process.stdin.on('close', () => {
      if (!inputEnded) transportFailure('incomplete-native-input');
    });
    process.stdin.on('data', (chunk) => {
      if (transportFailed) return;
      inputBytes += chunk.length;
      if (inputBytes > transportLimit) {
        transportFailure('oversize-native-input');
        process.exit(1);
      }
      try { input += decoder.decode(chunk, {stream: true}); }
      catch (_) { transportFailure('invalid-utf8-input'); process.stdin.destroy(); }
    });
    process.stdin.on('end', () => {
      inputEnded = true;
      if (transportFailed) return;
      try { input += decoder.decode(); }
      catch (_) { transportFailure('invalid-utf8-input'); return; }
      let request;
      try { request = JSON.parse(input); }
      catch (_) { transportFailure('invalid-json-input'); return; }
      if (hookName && request?.hook_event_name !== hookName) { transportFailure('native-hook-kind-mismatch'); return; }
      if (hookIndex !== -1 && ['UserPromptSubmit', 'Interrupt'].includes(request?.hook_event_name) &&
          !Object.hasOwn(request, 'recovery_epoch')) {
        try { location(request.session_id, request.cwd); }
        catch (_) { transportFailure('unbound-native-input'); return; }
      }
      try {
        process.stdout.write(JSON.stringify(process.argv.includes('--context-signals') ? observeContext(request)
          : process.argv.includes('--hook') ? hook(request, entryFile) : operate(request)) + '\n');
      } catch (error) {
        process.stderr.write(`YIYUAN Accord task checkpoint unavailable: ${error.code || error.message}.\n`);
        const diagnostic = nativeInputDiagnostic(error);
        if (diagnostic) process.stderr.write(JSON.stringify({nativeInputDiagnostic: diagnostic}) + '\n');
        process.exitCode = 1;
      }
    });
  }
}
// Identify loaded functions without reopening a cache path that may be retired.
const loadedFunctionSha256 = Object.freeze(Object.fromEntries(
  Object.entries({handleHook, retireFiles, nativeContextReader, nativeInputDiagnostic}).map(([name, fn]) => [name,
    typeof fn === 'function' ? crypto.createHash('sha256')
      .update(Function.prototype.toString.call(fn)).digest('hex') : null])));
if (require.main === module) main();
module.exports = {main, operate, recoverLongInput, hook, assessContext, observeContext, entryGuidance, limitEntryContext, loadedFunctionSha256, nativeInputDiagnostic, toolRecoveryNotice};
