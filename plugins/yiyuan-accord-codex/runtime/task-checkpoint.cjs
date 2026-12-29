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
let nativeContextReader, nativeTurnAssociation, nativeInputReader, nativeRolloutRotation, nativeRolloutAncestor,
  advanceAdoptedChainProof, validAdoptedProofShape, nativeContextLoadError, toolRecoveryNotice, beyondRetainedRange;
try { ({observeNativeTranscript: nativeContextReader, associateNativeTurn: nativeTurnAssociation,
  inspectNativeInputs: nativeInputReader, inspectNativeRolloutRotation: nativeRolloutRotation,
  readNativeRolloutAncestor: nativeRolloutAncestor, advanceAdoptedChainProof, validAdoptedProofShape,
  toolRecoveryNotice, beyondRetainedRange} = require('./codex-context.cjs')); }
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
  'native-input-recovery-range-exceeded native-input-recovery-record-too-large native-input-interrupted-root-review-required ' +
  'native-rollout-discarded-input-review-required ' +
  'native-adopted-history-review-required native-adopted-parent-inputs-incomplete ' +
  'native-adopted-successor-inputs-incomplete native-adopted-review-unavailable ' +
  'native-adopted-page-missing native-adopted-page-ambiguous native-adopted-chain-invalid ' +
  'native-adopted-chain-limit-exceeded native-adopted-parent-range-exceeded native-adopted-parent-step-required ' +
  'native-adopted-parent-row-limit-exceeded native-adopted-permission-delta-unverified ' +
  'noncanonical-rollout-path observation-time-invalid rollout-thread-identity-mismatch session-cwd-mismatch ' +
  'session-meta-mismatch session-meta-unavailable token-count-expired token-count-from-future transcript-changed-before-read ' +
  'transcript-changed-during-read transcript-empty-or-too-large transcript-not-regular-file transcript-outside-sessions-root ' +
  'transcript-path-changed-after-read transcript-read-failed transcript-unavailable turn-cwd-mismatch turn-model-mismatch ' +
  'unterminated-tail-record').split(' '));
function needsRecoveryScan(reason) {
  return reason === 'native-input-recovery-range-exceeded' || reason === 'native-input-interrupted-root-review-required';
}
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
const sameTranscript = (left, right) => text(left) && text(right) &&
  samePath(path.toNamespacedPath(left), path.toNamespacedPath(right));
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

function afterBinding(where, observation) {
  try { fs.unlinkSync(where.adoptedProof); }
  catch (error) {
    if (error.code !== 'ENOENT') return {...observation, adoptedProofCleanup: 'pending'};
  }
  return observation;
}

const STATE_LIMIT = 128 * 1024, ADOPTED_PROOF_LIMIT = 1024 * 1024;
function prepareTemporary(file, value, limit = STATE_LIMIT) {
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
    return temporary;
  } catch (error) {
    if (descriptor !== null) fs.closeSync(descriptor);
    if (fs.existsSync(temporary)) fs.unlinkSync(temporary);
    throw error;
  }
}
function atomic(file, value, limit = STATE_LIMIT, beforeRename = null) {
  const temporary = prepareTemporary(file, value, limit);
  try {
    if (beforeRename) beforeRename();
    fs.renameSync(temporary, file);
  } finally {
    if (fs.existsSync(temporary)) fs.unlinkSync(temporary);
  }
}
async function atomicAsync(file, value, limit = STATE_LIMIT, beforeRename = null) {
  const temporary = prepareTemporary(file, value, limit);
  try {
    if (beforeRename) await beforeRename();
    fs.renameSync(temporary, file);
  } finally {
    if (fs.existsSync(temporary)) fs.unlinkSync(temporary);
  }
}

function publishCheckpoint(file, state, beforeRename) {
  const encoded = Buffer.from(JSON.stringify(state));
  if (encoded.length > STATE_LIMIT && Object.hasOwn(state, 'nextNativeInputOrigin')) {
    const {nextNativeInputOrigin, ...contract} = state;
    return atomic(file, contract, STATE_LIMIT, beforeRename);
  }
  return atomic(file, encoded, STATE_LIMIT, beforeRename);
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
            `${id}.input-failure.json`, `${id}.retired-input-ack.json`, `${id}.adopted-proof.json`, `${workspaceId}.workspace-input-failure.json`]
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
  return {root, session, cwd, id, input: path.join(base, `${id}.input.json`),
          state: path.join(base, `${id}.state.json`), lock: path.join(base, `${id}.lock`),
          failure: path.join(base, `${id}.input-failure.json`),
           retiredAck: path.join(base, `${id}.retired-input-ack.json`),
          adoptedProof: path.join(base, `${id}.adopted-proof.json`),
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
// Recovery can read text before a checkpoint exists. Bind new receipts even
// when no transcript was supplied. On older receipts check every available
// locator, including the basis retained across a resume. Do not probe paths
// supplied by the stored record.
function readReceipt(where, read = readJson) {
  const input = read(where.input, INPUT_RECEIPT_LIMIT);
  if (input && Object.hasOwn(input, 'taskId') && input.taskId !== where.id) fail('invalid-recovery-input-identity');
  for (const source of [input?.nativeContextSource, input?.nativeInputBasis?.source]) {
    if (source == null) continue;
    if (source.sessionId !== where.session || !text(source.cwd) || !path.isAbsolute(source.cwd) ||
        !(samePath(source.cwd, where.cwd) || samePath(source.cwd, where.root))) fail('invalid-recovery-input-identity');
  }
  return input;
}

function readInput(where, read = readJson, exists = fs.existsSync) {
  const input = exists(where.input) ? readReceipt(where, read) : null;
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

// Offsets are Unicode code points, while String.slice expects UTF-16 units.
// Count each pair once without allocating an array of the entire message.
function inputPage(content, offset, limit) {
  if (!Number.isSafeInteger(offset) || offset < 0 ||
      !Number.isSafeInteger(limit) || limit < 1 || limit > 16000) fail('invalid-input-page');
  let start = offset, end = offset + limit, totalChars = content.length;
  for (let i = 0; i < content.length; i++) {
    if (content.codePointAt(i) <= 0xffff) continue;
    if (i < start) start++;
    if (i < end) end++;
    totalChars--;
    i++;
  }
  if (offset > totalChars) fail('invalid-input-page');
  return {text: content.slice(start, end), totalChars};
}

const INPUT_PAGE_ENTRIES = 20;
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
  while (index < entries.length && remaining > 0 && result.entries.length < INPUT_PAGE_ENTRIES) {
    const entry = entries[index];
    const {text, totalChars} = inputPage(entry.prompt, offset, remaining);
    result.entries.push({index, epoch: entry.epoch, turnId: entry.turnId, source: entry.source,
      ...(Object.hasOwn(entry, 'recoveryEpoch') ? {recoveryEpoch: entry.recoveryEpoch} : {}),
      ...(entry.nativeEvidence?.sourceCategory ? {sourceCategory: entry.nativeEvidence.sourceCategory,
        controlDisposition: entry.nativeEvidence.controlDisposition,
        ...(entry.nativeEvidence.sourceContextId ? {sourceContextId: entry.nativeEvidence.sourceContextId} : {}),
        ...(Number.isSafeInteger(entry.nativeEvidence.userInputOrder) ? {userInputOrder: entry.nativeEvidence.userInputOrder} : {})} : {}),
      promptSha256: entry.promptSha256, totalChars, offset, text});
    const count = Math.min(remaining, totalChars - offset);
    remaining -= count;
    offset += count;
    if (offset === totalChars) { index++; offset = 0; }
  }
  if (index < entries.length) result.next = {index, offset, expectedReceiptEpoch: input.epoch};
  return result;
}

// Recovery text is observational: do not require write permission just to read
// it. Reject overlapping publication or changed input/failure evidence instead
// of acquiring write locks. This snapshot never reconciles or authorizes work.
// Reuse the parsed receipt only across the two reads of this synchronous
// operation. Check the file, locks and failure markers again on every read.
function nativeSnapshotReader(where, request) {
  const observing = request.op === 'observe-context';
  const includeState = observing ? request.currentHost : request.sourcePart;
  let bytes, value;
  const load = (file, limit) => {
    if (file !== where.input) return readJson(file, limit);
    const current = regular(file, limit);
    if (!bytes || !current.equals(bytes)) {
      bytes = current;
      value = jsonObject(current);
    }
    return value;
  };
  const idle = () => {
    if (fs.existsSync(where.lock) || fs.existsSync(where.input + '.lock')) fail('input-read-busy');
  };
  return () => {
    idle();
    const input = readInput(where, load);
    // Context observation requires a receipt before consulting any checkpoint.
    if (observing && !input) fail('native-user-input-receipt-missing');
    // A bind can change the origin for both media and context reads.
    const state = includeState && fs.existsSync(where.state) ? readJson(where.state) : null;
    idle();
    if (!input) fail('native-user-input-receipt-missing');
    return {input, state};
  };
}

function checkNativeSnapshot(before, after) {
  if ((before.input !== after.input && canonical(before.input) !== canonical(after.input)) ||
      canonical(before.state) !== canonical(after.state)) fail('input-changed-during-read');
}

function readNativeInputSnapshot(request, where) {
  const read = nativeSnapshotReader(where, request);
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
  checkNativeSnapshot(snapshot, read());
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
    const offset = request.offset ?? 0, limit = request.maxChars ?? 4000;
    const page = inputPage(content, offset, limit);
    result.text = page.text;
    result.textComplete = offset + limit >= page.totalChars;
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
  const read = nativeSnapshotReader(where, request);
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
  checkNativeSnapshot(snapshot, read());
  const remaining = observation.inputVerificationRemainingBytes;
  const atLimit = remaining === 0 || observation.reason === 'native-input-recovery-range-exceeded';
  const recoveryAdvice = atLimit ? 'Keep source recovery. Reuse complete input evidence for the current receipt and turn. If missing, inspect with includeNativeInputs. A recentCapturedInput alone covers one receipt entry. Read it by epoch and index. Check other inputs, pauses, prior authority and pending effects through the owner host before dependent work.'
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

const UNRESOLVED_LIMIT = 32;
const UNRESOLVED_ENTRY_LIMIT = 2048;
// Include list framing in the prior maximum size when native effects add entries.
const RETAINED_UNRESOLVED_LIMIT = UNRESOLVED_LIMIT * (UNRESOLVED_ENTRY_LIMIT + 3);

function unresolvedConditions(value, {retained = false, maxItems = UNRESOLVED_LIMIT, reason = 'invalid-unresolved-conditions'} = {}) {
  const limit = Math.max(UNRESOLVED_LIMIT, maxItems);
  if (!Array.isArray(value) || (!retained && value.length > limit) ||
      value.some((item) => !text(item) || item.length > UNRESOLVED_ENTRY_LIMIT) ||
      value.reduce((size, item) => size + item.length + 3, 0) > RETAINED_UNRESOLVED_LIMIT ||
      new Set(value.map((item) => item.trim())).size !== value.length) fail(reason);
  return value;
}

function savedUnresolved(state) {
  return unresolvedConditions(state && Object.hasOwn(state, 'unresolved') ? state.unresolved : [], {retained: true});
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

function inspect(where, state, {activeWriteOutputs = []} = {}) {
  const unresolved = savedUnresolved(state);
  const readOutput = name => {
    try { return snapshot(where.root, name); }
    catch (error) {
      // An authorized native writer can hold an exclusive handle during a
      // monitored turn. Its output stays unverified until a strict read.
      if (error.code === 'EBUSY' && activeWriteOutputs.some(output =>
        samePath(path.resolve(where.root, output), path.resolve(where.root, name)))) return null;
      throw error;
    }
  };
  const inputs = state.inputs.map((input) => {
    const current = fingerprint(where.root, input.path);
    return {path: input.path, current, unchanged: canonical(current) === canonical(input.observed)};
  });
  const outputs = state.outputs.map((output) => {
    const observed = readOutput(output.path);
    if (!observed) return {path: output.path, current: null, matched: false};
    const {current, bytes} = observed;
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
      const rechecked = flag === 'matched' ? readOutput(item.path)?.current : fingerprint(where.root, item.path);
      item.stable = Boolean(rechecked && canonical(rechecked) === canonical(item.current));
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
function inspectDiagnostic(where, state, inspectionOptions) {
  try { return inspect(where, state, inspectionOptions); }
  catch (error) {
    return {status: 'inspection-unavailable', error: String(error.code || error.message).slice(0, 512)};
  }
}

const yieldIo = () => new Promise(resolve => setImmediate(() => setImmediate(resolve)));

function publicationFence(where, inputs, stable, verify, check, publishing) {
  const files = [...inputs, where.state, where.input, where.adoptedProof, where.failure, where.workspaceFailure];
  const stamp = () => files.map(file => {
    const stat = fs.lstatSync(file, {bigint: true, throwIfNoEntry: false});
    return stat && [stat.dev, stat.ino, stat.mode, stat.size, stat.mtimeNs, stat.ctimeNs].join('/');
  }).join(':');
  return async () => {
    stable();
    await yieldIo();
    const checked = stamp();
    stable();
    await yieldIo();
    check();
    verify();
    if (stamp() !== checked) fail('recovery-source-changed');
    check();
    publishing();
  };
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

async function lockedAsync(where, callback, wait = false, retainOnFailure = false) {
  let fd;
  let keepLock = false;
  const deadline = Date.now() + 500;
  while (fd === undefined) {
    try { fd = fs.openSync(where.lock, 'wx', 0o600); }
    catch (error) {
      if (!wait || error.code !== 'EEXIST' || Date.now() >= deadline) throw error;
      await new Promise(resolve => setTimeout(resolve, 10));
    }
  }
  try {
    fs.writeSync(fd, JSON.stringify({pid: process.pid}));
    return await callback();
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
const inputLockedAsync = (where, callback, retainOnFailure = false, wait = true) =>
  lockedAsync({...where, lock: where.input + '.lock'}, callback, wait, retainOnFailure);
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
async function publishInputAsync(where, input, beforeRename = null) {
  let preconditionFailed = false;
  try {
    await atomicAsync(where.input, input, INPUT_RECEIPT_LIMIT, beforeRename && (async () => {
      try { await beforeRename(); }
      catch (error) { preconditionFailed = true; throw error; }
    }));
    if (fs.existsSync(where.retiredAck)) fs.unlinkSync(where.retiredAck);
  }
  catch (error) { error.inputPublicationFailed = !preconditionFailed; throw error; }
}
function capturedInputBasis(input) {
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
const inputBasis = input => input?.nativeInputBasis || capturedInputBasis(input);
function currentRootInputBasis(input) {
  const source = input?.nativeContextSource;
  const first = source && retainedInputs(input)?.find(entry => entry.source === 'native-input-event' && entry.turnId === source.turnId);
  return first ? {source, anchorEpoch: first.epoch, promptSha256: first.promptSha256} : null;
}
// Private checkpoint evidence is only a locator for the existing bounded
// verifier. It never adopts input, renews authority, or moves the origin anchor.
function checkpointOriginProof(input, request, state, {historical = false, proof = state?.nativeInputOriginProof} = {}) {
  if (proof === undefined) {
    if (state?.originOpening !== undefined) fail('invalid-native-input-origin-proof');
    return null;
  }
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
  const window = state.originWindow;
  if (window !== undefined && (keys(window) !== 'hookEpoch,proofSha256,seal' || !text(window.hookEpoch) ||
      window.proofSha256 !== sha(canonical([state.nativeInputOriginProof, window.hookEpoch, window.seal])))) {
    fail('invalid-native-input-origin-proof');
  }
  const seal = window?.seal, saved = state.nativeInputOriginProof.cursor;
  if (seal != null && (keys(seal) !== 'cursor,epoch' || !text(seal.epoch) || keys(seal.cursor) !== keys(cursor) ||
      !['anchorOffset', 'sourceId', 'headSha256'].every(k => seal.cursor[k] === saved[k]) ||
      !Number.isSafeInteger(seal.cursor.endOffset) || seal.cursor.endOffset <= saved.anchorOffset ||
      seal.cursor.endOffset >= saved.endOffset ||
      !['prefixSha256', 'signalsSha256'].every(k => /^[a-f0-9]{64}$/.test(seal.cursor[k])))) {
    fail('invalid-native-input-origin-proof');
  }
  const opening = state.originOpening;
  if (opening !== undefined && !validOpening(opening, state.nativeInputOriginProof)) fail('invalid-native-input-origin-proof');
  const baseline = state.originPermissions;
  const restart = baseline?.restartSha256;
  if (baseline !== undefined && (keys(baseline) !== (restart === undefined ? 'digest,proofSha256' : 'digest,proofSha256,restartSha256') ||
      restart !== undefined && (typeof restart !== 'string' || !/^[a-f0-9]{64}$/.test(restart)) ||
      typeof baseline.digest !== 'string' || !/^[a-f0-9]{64}$/.test(baseline.digest) ||
      baseline.proofSha256 !== baselineDigest(state.nativeInputOriginProof, baseline.digest, restart))) {
    fail('invalid-native-input-origin-proof');
  }
  if (state.adoptedRootMedia !== undefined) {
    const media = state.adoptedRootMedia, root = state.nativeInputOriginProof.cursor;
    let previous = root.anchorOffset - 1;
    if (!Array.isArray(media) || !media.length) fail('invalid-native-input-origin-proof');
    for (const item of media) {
      if (keys(item) !== 'parts,recordOffset,recordSha256,sourceRef' ||
          !Number.isSafeInteger(item.recordOffset) || item.recordOffset <= previous || item.recordOffset >= root.endOffset ||
          !/^[a-f0-9]{64}$/.test(item.recordSha256) || !text(item.sourceRef) ||
          !item.sourceRef.endsWith(path.basename(state.nativeInputOriginProof.inputBasis.source.transcriptPath) + '#byte=' + item.recordOffset) ||
          !Array.isArray(item.parts) || item.parts.length < 2 || !item.parts.some(part => part?.type === 'image')) {
        fail('invalid-native-input-origin-proof');
      }
      previous = item.recordOffset;
    }
  }
  const renewal = state.originRenewal;
  if (renewal && canonical(renewal.inputBasis) === canonical(basis)) {
    const old = renewal.previousProof?.cursor;
    const original = retainedInputs(input)?.find(entry => entry.turnId === source.turnId);
    if (!old || old.sourceId !== cursor.sourceId || old.headSha256 !== cursor.headSha256 ||
        !(old.anchorOffset < cursor.anchorOffset && cursor.anchorOffset < old.endOffset && old.endOffset <= cursor.endOffset) ||
        !Number.isSafeInteger(renewal.observedSize) || renewal.observedSize < old.endOffset ||
        !/^[a-f0-9]{64}$/.test(renewal.previousCheckpointSha256) || original?.source !== 'native-input-event' ||
        original.epoch !== basis.anchorEpoch || original.promptSha256 !== basis.promptSha256) fail('invalid-native-input-origin-proof');
  }
  if (needsInput(input) || input?.interrupted || (!historical && (proof.epoch !== input?.epoch ||
      proof.inputSha256 !== sha(canonical(input)) ||
      ![inputBasis(input), capturedInputBasis(input), currentRootInputBasis(input), state.originRenewal?.inputBasis]
        .some(candidate => canonical(basis) === canonical(candidate))))) return null;
  return proof;
}
function historicalOriginProof(input, request, state, nextSource = null) {
  let proof = state?.nativeInputOriginProof;
  const next = state?.nextNativeInputOrigin;
  const sameSnapshot = proof?.cursor && next?.cursor &&
    ['sourceId', 'headSha256', 'endOffset'].every(key => next.cursor[key] === proof.cursor[key]);
  if (sameSnapshot && (canonical(inputBasis(input)) === canonical(next.inputBasis) ||
      nextSource && nextSource.turnId !== input?.turnId && proof.epoch === input?.epoch &&
      proof.inputSha256 === sha(canonical(input)) && canonical(capturedInputBasis(input)) === canonical(next.inputBasis) &&
      sameTranscript(nextSource.transcriptPath, next.inputBasis?.source?.transcriptPath))) {
    proof = {...proof, inputBasis: next.inputBasis, cursor: next.cursor};
  }
  return checkpointOriginProof(input, request, state, {historical: true, proof});
}

// Review on an adopted page belongs to the checkpoint, not the receipt.
// Never carry it into another page or past a renewed origin. The reader
// compares every locator, digest and part with the original source bytes.
function adoptedMedia(state, cursor) {
  const root = state?.nativeInputOriginProof?.cursor;
  if (!state?.adoptedRootMedia || !root || root.sourceId !== cursor?.sourceId || root.headSha256 !== cursor.headSha256) return [];
  return state.adoptedRootMedia.filter(row => row.recordOffset >= cursor.anchorOffset && row.recordOffset < cursor.endOffset);
}
function reviewedRecords(input, state, cursor) {
  const known = input?.nativeInputReconciliation?.recordCoverage ?? input?.reviewedMultipartRecords;
  const media = adoptedMedia(state, cursor);
  return media.length ? [...media, ...(known ?? [])] : known;
}

function retainedOriginCursor(input, request, state) {
  const bound = checkpointOriginProof(input, request, state)?.cursor;
  const review = input.nativeInputReconciliation?.cursor;
  if (review && bound && bound.anchorOffset > review.anchorOffset && bound.anchorOffset < review.endOffset &&
      bound.endOffset >= review.endOffset && bound.sourceId === review.sourceId && bound.headSha256 === review.headSha256) return bound;
  return review ?? input.nativeControlRecovery?.cursor ?? bound;
}
// The checkpoint locates the previous bytes. Verify the old and new Hook
// sequences on opposite sides of its cursor before extending the proof.
function checkpointExtension(input, request, state, basis, entries) {
  const proof = state?.nativeInputOriginProof, source = input.nativeContextSource;
  const crossTurn = basis.source.turnId !== input.turnId;
  if (!proof || proof.epoch === input.epoch || needsInput(input) || input.interrupted ||
      !['status', 'bind', 'pause', 'read-native-input', 'reconcile-native-input', 'review-long-media-page'].includes(request.op) ||
      (request.epoch ?? request.expectedReceiptEpoch) !== input.epoch ||
      !source || request.currentHost?.threadId !== request.session_id || source.sessionId !== request.session_id ||
      request.currentHost.turnId !== input.turnId || source.turnId !== input.turnId ||
      request.currentHost.model !== source.model || !sameTranscript(source.transcriptPath, basis.source.transcriptPath) ||
      input.inputSource !== 'native-input-event' || input.nativeControlRecovery ||
      !crossTurn && canonical(source) !== canonical(basis.source) || canonical(proof.inputBasis) !== canonical(basis)) return null;
  const last = entries.at(-1), review = input.nativeInputReconciliation;
  // A short checkpoint from an older reader may predate originWindow. Only
  // reuse a reviewed Hook if its image and cursor are inside the saved proof.
  let hookEpoch = state.originWindow?.hookEpoch ?? proof.epoch;
  if (!state.originWindow && review && !entries.some(item => item.epoch === hookEpoch) &&
      ['anchorOffset', 'sourceId', 'headSha256'].every(k => review.cursor?.[k] === proof.cursor[k]) &&
      review.cursor.endOffset <= proof.cursor.endOffset && review.recordCoverage?.some(record =>
        record.recordOffset >= proof.cursor.anchorOffset && record.recordOffset < review.cursor.endOffset &&
        record.parts?.some(part => part.type === 'image'))) hookEpoch = review.previousEpoch;
  // A resumed turn can still depend on the interrupted root. Split at its
  // own sealed Hook, retaining the original root for the full replay.
  const continued = crossTurn && entries.some(item => item.epoch === hookEpoch &&
    item.turnId === input.turnId && item.source === 'native-input-event' && !item.nativeEvidence?.recordSha256);
  if (crossTurn && !continued && !state.originWindow?.seal) hookEpoch = proof.epoch;
  const exactBoundary = entries.findIndex(item => item.epoch === hookEpoch);
  const firstCurrent = entries.findIndex(item => item.turnId === input.turnId);
  // A reviewed image can advance the receipt without appending a Hook entry.
  // Across the next ordinary turn, the adjacent Hook locates the split. The
  // reader still verifies its position against the saved prefix and root edge.
  const reviewedBoundary = exactBoundary < 0 && crossTurn && firstCurrent > 0 &&
    reviewedRecords(input, state, proof.cursor)?.some(record => record.recordOffset >= proof.cursor.anchorOffset &&
      record.recordOffset < proof.cursor.endOffset && record.parts?.some(part => part.type === 'image'));
  const priorTurns = reviewedBoundary ? new Set(entries.slice(0, firstCurrent).filter(item =>
    item.source === 'native-input-event' && !item.nativeEvidence?.recordSha256 && text(item.turnId)).map(item => item.turnId)) : null;
  const multiReviewed = Boolean(priorTurns && priorTurns.size > 1);
  const boundary = reviewedBoundary && !multiReviewed ? firstCurrent - 1 : exactBoundary;
  // A media-only reconciliation creates a receipt epoch, not a human input.
  // Its retained cursor and the checkpoint prefix are both verified by the reader.
  const from = multiReviewed ? entries.findIndex(item =>
      item.source === 'native-input-event' && !item.nativeEvidence?.recordSha256 && text(item.turnId))
    : boundary < 0 && crossTurn && review ? entries.findIndex(item => item.epoch === review.previousEpoch) : boundary;
  // An exact checkpoint Hook can locate several later ordinary roots. The
  // reader must match each transition and Hook in physical order.
  const previousTurn = !multiReviewed && crossTurn && boundary >= 0 && entries[boundary].turnId !== input.turnId &&
    entries[boundary].source === 'native-input-event' && !entries[boundary].nativeEvidence?.recordSha256
    ? entries[boundary].turnId : null;
  const suffix = entries.slice(multiReviewed ? firstCurrent : previousTurn ? boundary + 1 : crossTurn ? from : 0);
  const exactPrevious = previousTurn && exactBoundary >= 0;
  if (from < 0 || (reviewedBoundary && !multiReviewed && !previousTurn) || !multiReviewed && boundary === entries.length - 1 ||
      multiReviewed && entries.slice(from, firstCurrent).some(item => item.source === 'native-input-event'
        ? !text(item.turnId) || item.nativeEvidence?.recordSha256
        : item.source !== 'reconciled-native-input' || !text(item.nativeEvidence?.recordSha256)) ||
      last.epoch !== input.epoch && last.epoch !== review?.previousEpoch || last.promptSha256 !== input.promptSha256 ||
      suffix.some(item => item.source !== 'native-input-event' || !text(item.turnId) ||
        !multiReviewed && !exactPrevious && item.turnId !== input.turnId || item.nativeEvidence?.recordSha256) ||
      new Set(entries.map(item => item.epoch)).size !== entries.length) return null;
  const prefixInputs = boundary < 0 ? null : entries.slice(0, boundary + 1).filter(item =>
    item.source !== 'retained-native-replay' && !item.nativeEvidence?.recordSha256).length;
  // An exact checkpoint Hook can follow several roots while the replay
  // origin stays put. The reader must still match each supplement to that
  // Hook's turn after the cursor and before its verified closure.
  const supplements = exactPrevious && (hookEpoch === proof.epoch || previousTurn === basis.source.turnId ||
    state.originWindow?.seal && state.originWindow.hookEpoch === hookEpoch)
    ? suffix.findIndex(item => item.turnId !== previousTurn) : 0;
  const roots = suffix.slice(supplements);
  if (supplements < 0 || roots.some(item => item.turnId === previousTurn)) return null;
  return {cursor: proof.cursor, hookEpoch, prefixInputs, previousTurn, ...(multiReviewed ? {reviewedPrefixBoundary: true} : {}),
    continued, supplements, multipleRoots: multiReviewed || roots.some(item => item.turnId !== input.turnId)};
}
function selectedInputOrigin(input, request, state) {
  const proof = checkpointOriginProof(input, request, state), renewal = state?.originRenewal;
  const pending = renewal && state.epoch === renewal.previousProof?.epoch && state.epoch !== input.epoch &&
    (!input.nativeInputReconciliation || canonical(input.nativeInputBasis) === canonical(renewal.inputBasis)) && !input.nativeControlRecovery &&
    canonical(renewal.inputBasis) === canonical(state.nativeInputOriginProof?.inputBasis) &&
    sameTranscript(renewal.inputBasis.source.transcriptPath, input.nativeContextSource?.transcriptPath);
  const basis = proof?.inputBasis ?? (pending ? historicalOriginProof(input, request, state)?.inputBasis : null) ?? inputBasis(input);
  return {proof, basis, pending: pending ? renewal : null};
}
// Historical selection may use a later locator in the same file. It does
// not inherit the checkpoint's evidence about the earlier turn.
function openingFor(state, proof) {
  return proof && proof === state?.nativeInputOriginProof ? state.originOpening : undefined;
}
function openingDigest(proof, {offset, sha256, delegationPermissionsSha256}) {
  if (delegationPermissionsSha256) return sha(canonical(['delegation-opening/v1', proof, offset, sha256, delegationPermissionsSha256]));
  return sha(canonical(['paired-opening/v1', proof, offset, sha256]));
}
function validOpening(opening, proof) {
  const keys = opening && typeof opening === 'object' && !Array.isArray(opening) && Object.keys(opening).sort().join(',');
  const anchor = proof.cursor?.anchorOffset;
  return (keys === 'offset,proofSha256,sha256' ||
    keys === 'delegationPermissionsSha256,offset,proofSha256,sha256' &&
    typeof opening.delegationPermissionsSha256 === 'string' && /^[a-f0-9]{64}$/.test(opening.delegationPermissionsSha256)) &&
    Number.isSafeInteger(anchor) && Number.isSafeInteger(opening.offset) && opening.offset > 0 &&
    opening.offset < anchor && anchor - opening.offset < 65536 &&
    typeof opening.sha256 === 'string' && /^[a-f0-9]{64}$/.test(opening.sha256) &&
    opening.proofSha256 === openingDigest(proof, opening);
}
function reviewProof(inputBasis, {previousEpoch, cursor}) {
  return {schema: 'reconciled-opening/v1', inputBasis, previousEpoch, cursor};
}
function baselineDigest(proof, permissions, restart) {
  return sha(canonical(restart ? [proof, permissions, restart] : [proof, permissions]));
}

function originProofForCommit(input, request, cursor, prior, cwd, basis = null, origin = null, growthSeal = null) {
  const renewal = prior?.originRenewal;
  const proof = cursor ? {schema: 'yiyuan-accord-native-input-origin-proof/v1',
    epoch: input.epoch, sessionId: request.session_id, cwd,
    inputBasis: basis ?? selectedInputOrigin(input, request, prior).basis,
    inputSha256: sha(canonical(input)), cursor} : checkpointOriginProof(input, request, prior);
  if (!proof) return {};
  const fields = {nativeInputOriginProof: proof};
  // A reviewed image changes the receipt epoch without appending a Hook.
  // Bind the physical boundary to the proof without changing its v1 shape.
  const last = input.nativeInputReconciliation && retainedInputs(input)?.at(-1);
  const hookEpoch = last?.source === 'native-input-event' && input.inputSource === 'native-input-event' &&
    last.epoch === input.nativeInputReconciliation.previousEpoch && last.promptSha256 === input.promptSha256 &&
    last.turnId === input.turnId ? last.epoch : input.epoch;
  if (!cursor && prior.originWindow) fields.originWindow = prior.originWindow;
  else if (growthSeal || hookEpoch !== input.epoch) {
    fields.originWindow = {hookEpoch, seal: growthSeal, proofSha256: sha(canonical([proof, hookEpoch, growthSeal]))};
  }
  // Preserve only the comparison digest for this exact origin, never a permission grant.
  const old = prior?.nativeInputOriginProof;
  const sameOrigin = old && canonical(old.inputBasis) === canonical(proof.inputBasis) &&
    ['sourceId','headSha256','anchorOffset'].every(k => old.cursor[k] === proof.cursor[k]);
  // Only a new capture can attest its adjacent opening. Rebinding an old
  // checkpoint must not turn previously unsealed bytes into historical proof.
  const opening = sameOrigin ? prior.originOpening : origin?.pairedOpening;
  if (opening) fields.originOpening = {...opening, proofSha256: openingDigest(proof, opening)};
  const retained = sameOrigin && prior.originPermissions;
  const digest = origin?.permissionBaseline ?? retained?.digest;
  const restart = origin?.permissionBaseline ? origin.restartSha256 : retained?.restartSha256;
  if (digest) fields.originPermissions = {digest, ...(restart && {restartSha256: restart}),
    proofSha256: baselineDigest(proof, digest, restart)};
  const media = adoptedMedia(prior, proof.cursor);
  if (media.length) fields.adoptedRootMedia = media;
  if (renewal && canonical(renewal.inputBasis) === canonical(proof.inputBasis)) fields.originRenewal = renewal;
  if (cursor) checkpointOriginProof(input, request, {schema: 1, revision: (prior?.revision || 0) + 1,
    epoch: input.epoch, session: request.session_id, cwd, ...fields});
  return fields;
}
function capturedForScan(entries) {
  return entries.filter(item => item.source !== 'retained-native-replay')
    .map(item => ({epoch: item.epoch, promptSha256: item.promptSha256, turnId: item.turnId,
      recordSha256: item.nativeEvidence?.recordSha256, sourceRef: item.nativeEvidence?.sourceRef,
      ...(item.nativeEvidence?.sourceCategory ? {sourceCategory: item.nativeEvidence.sourceCategory} : {})}));
}

function inputEvidence(input, request, expectedCursor = null, readPart = null, state = null, resumeControl = null,
    recover = null, {advance = false, bindAppendRetry = false, restartObservation = false, revision = false} = {}) {
  const {proof: currentProof, basis, pending} = selectedInputOrigin(input, request, state);
  if (!basis) return {state: 'unknown', reason: input?.nativeContextSource || input?.nativeInputBasis
    ? 'native-input-basis-unavailable' : 'native-input-source-unbound', pendingInputs: []};
  const source = input.nativeContextSource;
  const sourceChanged = source && !sameTranscript(source.transcriptPath, basis.source.transcriptPath);
  const entries = retainedInputs(input), last = entries?.at(-1);
  const readRecent = request.op === 'status' && request.nativeInputEvidence === true;
  const recentReceipt = (readRecent || request.op === 'bind') && request.currentHost &&
    !needsInput(input) && !input.interrupted && input.inputSource === 'native-input-event' &&
    last?.source === 'native-input-event' && last.epoch === input.epoch && last.epoch !== basis.anchorEpoch &&
    state?.epoch !== input.epoch && last.turnId === input.turnId && last.promptSha256 === input.promptSha256
    ? {epoch: last.epoch, promptSha256: last.promptSha256, inputIndex: entries.length - 1,
      mtimeMs: request.receiptMtimeMs} : null;
  if (sourceChanged) {
    const sameExecution = recentReceipt && source.turnId === input.turnId && source.sessionId === request.session_id &&
      samePath(source.cwd, request.cwd);
    const boundIndex = sameExecution && state && !input.nativeInputReconciliation && !input.nativeControlRecovery
      ? entries.findLastIndex(item => item.epoch === state.epoch) : -1;
    const abandoned = boundIndex >= 0 && boundIndex === entries.length - 3 ? entries.at(-2) : null;
    const previousReceipt = boundIndex >= 0 && (boundIndex === entries.length - 2 ||
      abandoned?.source === 'native-input-event' && !abandoned.nativeEvidence &&
      abandoned.turnId !== input.turnId);
    const prior = previousReceipt && historicalOriginProof(input, request, state);
    const start = prior ? entries.findIndex(item => item.epoch === basis.anchorEpoch) : -1;
    if (start >= 0 && start <= boundIndex && canonical(prior.inputBasis) === canonical(basis) && nativeRolloutRotation) {
      const rotatedBasis = capturedInputBasis(input);
      const joined = nativeRolloutRotation(basis.source, source,
        {anchorHash: basis.promptSha256, captured: capturedForScan(entries.slice(start, boundIndex + 1)),
          retainedCursor: prior.cursor, originOpening: openingFor(state, prior), coverage: reviewedRecords(input, state, prior.cursor),
          discardedReceipt: abandoned ? {epoch: abandoned.epoch, turnId: abandoned.turnId,
            promptSha256: abandoned.promptSha256, inputIndex: boundIndex + 1} : null,
          reviewedDiscardedInputSha256: request.reviewedDiscardedInputSha256},
        {anchorHash: rotatedBasis.promptSha256, captured: capturedForScan([last]),
          expectedCursor, host: request.currentHost, recentReceipt});
      if (joined) return {...joined, rotatedBasis};
    }
    // A read-only witness from the new file cannot extend the old cursor.
    const recent = readRecent && sameExecution &&
      nativeInputReader?.(source, {host: request.currentHost, recentReceipt, recentOnly: true, media: true}).recentCapturedInput;
    const savedSourceId = state?.nativeInputOriginProof?.cursor?.sourceId;
    const readAncestor = request.op === 'read-native-input' && readPart &&
      readPart.evidenceCursor?.sourceId === savedSourceId && savedSourceId;
    return {state: 'unknown', reason: readAncestor ? 'native-adopted-source-part-check-required' : 'native-input-evidence-changed',
      pendingInputs: [], ...(recent ? {recentCapturedInput: recent, ...(savedSourceId ? {adoptedAncestorCheckRequired: true} : {})} : {})};
  }
  if (!nativeInputReader) return {state: 'unknown', reason: 'native-input-reader-unavailable', pendingInputs: []};
  if (pending && !recover) return {state: 'unknown', reason: 'native-input-recovery-range-exceeded', pendingInputs: []};
  const start = entries?.findIndex(item => item.epoch === basis.anchorEpoch);
  if (start === undefined || start < 0 || basis.source.sessionId !== request.session_id ||
      !samePath(path.resolve(basis.source.cwd), path.resolve(request.cwd))) {
    return {state: 'unknown', reason: 'native-input-basis-unavailable', pendingInputs: []};
  }
  const historical = state?.epoch !== input.epoch ? historicalOriginProof(input, request, state) : null;
  if (historical && (canonical(historical.inputBasis) !== canonical(basis) ||
      last?.epoch !== input.epoch && !input.nativeInputReconciliation)) {
    return {state: 'unknown', reason: 'native-input-basis-unavailable', pendingInputs: []};
  }
  const retained = retainedOriginCursor(input, request, state);
  const checkpointCursor = recover ? currentProof?.cursor : null;
  const crossTurn = basis.source.turnId !== input.turnId, review = input.nativeInputReconciliation;
  const reviewedHere = recover && review && review.cursor?.anchorOffset === historical?.cursor.anchorOffset &&
    review.turnId === input.turnId && review.model === source?.model;
  const extension = (crossTurn ? recover : !retained || reviewedHere)
    ? checkpointExtension(input, request, state, basis, entries.slice(start)) : null;
  const execution = recover && crossTurn && (checkpointCursor || extension) &&
    input.inputSource === 'native-input-event' && !input.nativeControlRecovery &&
    (!review || review.turnId === input.turnId && review.model === input.nativeContextSource?.model) &&
    last?.source === 'native-input-event' && (last.epoch === input.epoch || last.epoch === review?.previousEpoch) &&
    last.turnId === input.turnId && last.promptSha256 === input.promptSha256 ? retryBinding(input, request) : null;
  // Reviewing captured media advances the receipt but retains the original Hook.
  const epoch = review?.previousEpoch ?? input.epoch;
  const next = advance && input.inputSource === 'native-input-event' && !input.nativeControlRecovery &&
    (!review || recover && extension && review.cursor?.anchorOffset === extension.cursor.anchorOffset)
    ? capturedInputBasis(input) : null;
  // The last receipt identifies the current input. Start at the first one
  // in that root so two replies arriving before a bind are both verified.
  const selectedProof = currentProof ?? historical;
  const originState = selectedProof === state?.nativeInputOriginProof ? state : null;
  const window = originState?.originWindow;
  const adjacent = execution && extension?.previousTurn &&
    (!extension.multipleRoots && extension.previousTurn === basis.source.turnId ||
      window?.seal && window.hookEpoch === extension.hookEpoch);
  // A long opening can keep the replay origin behind the last sealed Hook.
  // Locate the next ordinary root for promotion without extending the read budget.
  const retainedRoot = !adjacent && execution && originState && !window && !review && !pending &&
    extension?.previousTurn && extension.hookEpoch === selectedProof.epoch &&
    extension.prefixInputs > 0 && !extension.multipleRoots && !extension.supplements;
  const adjacentRoot = adjacent || retainedRoot;
  const nextBasis = next && next.source.turnId !== basis.source.turnId && next.anchorEpoch === epoch &&
    sameTranscript(next.source.transcriptPath, basis.source.transcriptPath) &&
    (adjacentRoot || entries.find(item => item.turnId === next.source.turnId)?.epoch === epoch)
    ? adjacentRoot ? currentRootInputBasis(input) : next : null;
  // The first short seal stays fixed across in-turn replies. The most recent
  // proof still locates the Hook split and must pass a separate byte check.
  const sameTurn = advance && extension && extension.prefixInputs !== null &&
    (!crossTurn || execution && originState && extension.continued);
  const span = recover && !pending && !input.nativeControlRecovery && input.inputSource === 'native-input-event' &&
    ((['status', 'pause', 'read-native-input'].includes(request.op) || revision && window?.seal) && checkpointCursor ||
      (sameTurn || adjacent && nextBasis) && extension.cursor);
  // A review before the first checkpoint can be the only full read of the
  // original settings. Never create a witness from later, unsealed bytes.
  const reviewed = !selectedProof && review?.cursor && retained === review.cursor ? review.originOpening : undefined;
  if (reviewed !== undefined && !validOpening(reviewed, reviewProof(basis, review))) {
    return {state: 'unknown', reason: 'native-input-evidence-changed', pendingInputs: []};
  }
  // Before a first checkpoint, a long Desktop turn can already have left
  // the anonymous tail. Only its own original Hook receipts can locate it.
  const firstReceipt = !state && !review && !pending && !retained && !extension && !crossTurn &&
    !input.nativeControlRecovery && !needsInput(input) && !input.interrupted &&
    request.currentHost && input.inputSource === 'native-input-event' &&
    canonical(source) === canonical(basis.source) && last?.epoch === input.epoch &&
    last.promptSha256 === input.promptSha256 && entries[start].promptSha256 === basis.promptSha256 &&
    entries.slice(start).every(item => item.source === 'native-input-event' &&
      item.turnId === source.turnId && text(item.epoch))
    ? basis.anchorEpoch : null;
  const evidence = nativeInputReader(basis.source, {anchorHash: basis.promptSha256,
    captured: capturedForScan(entries.slice(start)), firstReceipt,
    host: request.currentHost, expectedTurnId: request.nativeTurnId, expectedCursor,
    retainedCursor: extension?.cursor ?? retained ?? historical?.cursor, checkpointExtension: extension,
    checkpointCursor: checkpointCursor ?? (extension && retained),
    ...(restartObservation ? {restartObservation, recoveryExecution: {...basis.source, turnId: request.nativeTurnId}} :
      execution ? {recoveryExecution: execution} : {}),
    recoveredControl: input.nativeControlRecovery, resumeControl, recover,
    recentReceipt: readRecent && canonical(source) === canonical(basis.source) ?
      recentReceipt ?? (firstReceipt ? {epoch: last.epoch, promptSha256: last.promptSha256,
        inputIndex: entries.length - 1, mtimeMs: request.receiptMtimeMs} : null) : null,
    coverage: reviewedRecords(input, state, selectedProof?.cursor),
    readPart, nextBasis, bindAppendRetry,
    originOpening: originState?.originOpening ?? reviewed,
    permissionBaseline: originState?.originPermissions?.digest ?? null,
    restartSha256: originState?.originPermissions?.restartSha256 ?? null,
    rotationCursor: retainedRoot && nextBasis ? extension.cursor : null,
    verifiedSpan: span && (window?.seal?.cursor ?? span),
    growthSeal: span ? window?.seal ?? (sameTurn ? {epoch: extension.hookEpoch, cursor: span} : null) : null,
    ...(pending ? {renewedSourceSize: pending.observedSize} : {})});
  if (reviewed && evidence.state === 'observed' && !evidence.rotatedBasis &&
      ['sourceId', 'headSha256', 'anchorOffset'].every(k => evidence.cursor?.[k] === retained[k])) {
    const {proofSha256, ...pairedOpening} = reviewed;
    return {...evidence, pairedOpening};
  }
  return evidence;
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
  const execution = retryBinding(input, request),
    basis = evidence.rotatedBasis ?? selectedInputOrigin(input, request, state).basis;
  if (!execution || !basis || evidence.state !== 'observed') return null;
  const entries = retainedInputs(input), start = entries.findIndex(item => item.epoch === basis.anchorEpoch);
  if (start < 0) return null;
  return {binding: {...basis.source, model: basis.source.model || evidence.originModel},
    promptHash: basis.promptSha256,
    captured: evidence.records.filter(item => !['user-goal-control', 'goal-state-observation'].includes(item.sourceCategory))
      .map(item => item.promptSha256),
    sourceScan: {anchorHash: basis.promptSha256, expectedCursor: evidence.cursor,
      retainedCursor: retainedOriginCursor(input, request, state),
      originOpening: basis === state?.nativeInputOriginProof?.inputBasis ? state.originOpening :
        input.nativeInputReconciliation?.cursor && !evidence.rotatedBasis ? evidence.pairedOpening : undefined,
      permissionBaseline: basis === state?.nativeInputOriginProof?.inputBasis && state.originPermissions?.digest || null,
      recoveredControl: input.nativeControlRecovery,
      coverage: reviewedRecords(input, state, evidence.cursor),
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
  const bind = request.op === 'bind', host = request.currentHost;
  const bindAppendRetry = bind && state?.revision > 0 && state.revision === request.expectedRevision &&
    input?.epoch === request.epoch && host?.turnId === expected && host.threadId === request.session_id;
  const evidence = inputEvidence(input, request, expectedCursor, null, state, null, null,
    {advance: bind && stage === 'initial-validation', bindAppendRetry});
  if (evidence.state === 'observed' && !evidence.latestInputReconciled) fail('native-input-reconciliation-required');
  if (evidence.state === 'observed' && !evidence.latestNativeInputsComplete) fail('native-input-content-coverage-unknown');
  if (evidence.state !== 'observed' && evidence.reason !== 'native-input-source-unbound') failNativeInput(stage, evidence.reason);
  return evidence;
}

function currentEpoch(where, epoch, request = null, expectedInput = null, expectedCursor = null, state = null, rotationParent = null, opening = null) {
  const input = readInput(where);
  if (input?.epoch !== epoch) fail('latest-user-input-not-reconciled');
  const evidence = requireNativeTurn(request, input, expectedCursor, 'commit-recheck', state);
  if (opening && canonical(evidence?.pairedOpening) !== canonical(opening) ||
      rotationParent && canonical(evidence?.rotationParent) !== canonical(rotationParent)) {
    failNativeInput('commit-recheck', 'native-input-evidence-changed');
  }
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
    const receipt = fs.existsSync(where.input) ? readReceipt(where) : null;
    const adoptedProof = fs.existsSync(where.adoptedProof) ? regular(where.adoptedProof, ADOPTED_PROOF_LIMIT) : null;
    const files = [[where.state, prior], [where.input, receipt], [where.adoptedProof, adoptedProof]].filter(([, value]) => value !== null);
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
          if (!fs.existsSync(file)) atomic(file, value, file === where.input ? INPUT_RECEIPT_LIMIT :
            file === where.adoptedProof ? ADOPTED_PROOF_LIMIT : STATE_LIMIT);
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
  let lastCounter = null, needsTotal = false;
  const resetOrder = () => { lastCounter = null; needsTotal = false; };
  const startedTurns = new Set(), openCompactions = new Set(), openInputs = new Set();
  let active = false, lastTime = -1;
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
      // A replayed start must not reopen a finished turn or undo a reroute.
      if (startedTurns.has(p.turn.id)) continue;
      startedTurns.add(p.turn.id);
      turn = p.turn.id; model = nextModel; active = true; openCompactions.clear(); openInputs.clear();
      resetOrder();
      invalidate('turn-start', {turn, sequence});
    } else if (event.method === 'turn/completed' && p.turn?.id === turn) {
      active = false; invalidate('turn-completed', {turn, sequence});
    } else if (active && p.turnId === turn) {
      // A steer need not start a turn. Retire both reports and pending calls
      // even if the Hook receipt has not advanced. Keep no message content.
      if (['item/started', 'item/completed'].includes(event.method) && p.item?.type === 'userMessage') {
        const item = text(p.item.id) ? p.item.id : null;
        if (event.method === 'item/started') openInputs.add(item);
        else if (item !== null) openInputs.delete(item);
        if (usage || lastCounter) needsTotal = true;
        invalidate('user-input', sequence);
      } else if (event.method === 'rawResponseItem/completed' &&
          p.item?.type === 'message' && p.item.role === 'user') {
        if (usage || lastCounter) needsTotal = true;
        invalidate('user-input', sequence);
      } else if (event.method === 'model/rerouted') {
        if (!text(p.toModel)) return unknown('unknown-rerouted-model');
        if (model !== p.toModel) resetOrder();
        model = p.toModel; invalidate('model-rerouted', {model, sequence});
      } else if (['item/started', 'item/completed'].includes(event.method) && p.item?.type === 'contextCompaction') {
        // Completion alone can invalidate an old sample, but only a matching
        // item can close a rebuild already observed on this connection.
        // An unidentified item cannot be paired. Only a new turn clears it.
        const item = text(p.item.id) ? p.item.id : null;
        if (item === null || event.method === 'item/started') openCompactions.add(item);
        else openCompactions.delete(item);
        if (!openCompactions.size) resetOrder();
        invalidate(event.method, {item, sequence});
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
        resetOrder();
        invalidate('legacy-compaction-notification', sequence);
      } else if (event.method === 'thread/tokenUsage/updated' && !openCompactions.size) {
        const window = p.tokenUsage?.modelContextWindow;
        const boundary = p.tokenUsage?.last?.totalTokens;
        const total = p.tokenUsage?.total?.totalTokens;
        // Only compare cumulative counts within this turn, model and rebuild.
        // They order notifications. They never measure the remaining window.
        if (p.tokenUsage?.total != null && !integer(total)) {
          invalidate('invalid-cumulative-usage', sequence); continue;
        }
        if (integer(total)) {
          if (lastCounter && total < lastCounter.total) continue;
          if (lastCounter && total === lastCounter.total) {
            if (lastCounter.window !== window || lastCounter.boundary !== boundary)
              invalidate('conflicting-usage', sequence);
            continue;
          }
          lastCounter = {total, window, boundary};
        } else if (lastCounter || needsTotal) {
          invalidate('unordered-usage', sequence); continue;
        }
        // Even a reading received while a correction is open sets a lower
        // bound. A delayed copy after completion cannot refresh its timestamp.
        if (openInputs.size) { needsTotal = true; continue; }
        // A newer response boundary invalidates earlier remaining-budget evidence.
        remaining = null; remainingObserved = null; remainingCalls = new Set();
        if (!integer(window) || window === 0) { invalidate('unknown-capacity', sequence); continue; }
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
  if (openCompactions.has(null)) return unknown('invalid-compaction-item');
  if (openInputs.size) return unknown('user-input-in-progress');
  if (openCompactions.size || !usage) return unknown('fresh-post-change-usage-unavailable');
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
function emptyAssessment() {
  return {decision: 'unknown', capacityFit: 'unknown', sourceReleaseAllowed: false,
    scope: 'conditional-context-budget-only', reasons: [], windowTokens: null,
    remainingAfterReserves: null, efficiencyCeilingTokens: null};
}

// The owner checks the task and effects against its durable record. This
// forecast only measures the next span against a specific completed response.
function forecastCompletedTurn(sample, basis, pendingInputSha256 = null, now = Date.now()) {
  const result = emptyAssessment();
  const hold = reason => ({...result, reasons: [reason]});
  if (sample?.state !== 'window-observed' || !text(sample.observationId) || !sample.conditions ||
      !Number.isSafeInteger(sample.observedAtMs) || !Number.isSafeInteger(sample.validUntilMs) ||
      now < sample.observedAtMs || now >= sample.validUntilMs) return hold('completed-sample-unavailable');
  result.observationId = sample.observationId;
  if (basis?.paused === true) return {...result, decision: 'paused', reasons: ['preserve-pause-or-interruption']};
  if (basis?.paused !== false || basis.integrity !== 'verified' || basis.observationId !== sample.observationId ||
      !text(basis.sourceRef) || !text(basis.authorityRef) || !text(basis.stateRef))
    return hold('completed-source-not-reconciled');
  let estimates = basis.estimates;
  if (pendingInputSha256 === null) {
    // A standing token estimate can outlive the last offer. Only a
    // reported original conflicts with the absence of a pending request.
    if (Object.hasOwn(basis, 'pendingInputSha256') && basis.pendingInputSha256 !== null)
      return hold('pending-input-not-reconciled');
  } else {
    // The offered input has not reached the native thread. Count it in this
    // span, in addition to any further input expected before the next stop.
    const tokens = estimates?.pendingInputTokens;
    if (basis.pendingInputSha256 !== pendingInputSha256 || !Number.isSafeInteger(tokens) || tokens <= 0 ||
        !Number.isSafeInteger(estimates.nextWorkTokens) || estimates.nextWorkTokens < 0 ||
        !Number.isSafeInteger(tokens + estimates.nextWorkTokens))
      return hold('pending-input-not-reconciled');
    estimates = {...estimates, nextWorkTokens: estimates.nextWorkTokens + tokens};
  }
  const tail = estimates?.contextTailUpperBoundTokens, used = sample.usageEvent?.params?.tokenUsage?.last?.totalTokens;
  if (!Number.isSafeInteger(tail) || tail < 0 || !Number.isSafeInteger(used) || used < 0 ||
      !Number.isSafeInteger(used + tail) || Object.hasOwn(estimates, 'contextUpperBoundTokens'))
    return hold('sourced-unaccounted-context-tail-required');
  if (!Object.hasOwn(estimates, 'anticipatedInputTokens')) return hold('anticipated-input-estimate-required');
  const remaining = sample.remainingTokens;
  if (remaining != null && (!Number.isSafeInteger(remaining) || remaining < 0))
    return hold('invalid-native-remaining-budget');
  const assessment = {usageEvent: sample.usageEvent,
    estimates: {...estimates, contextUpperBoundTokens: used + tail}};
  // Apply the same unobserved tail to both alternative bounds. The smaller
  // room governs, so neither the tail nor the transfer reserve is counted twice.
  return assessWorkSpan(result, sample.conditions, assessment,
    remaining == null ? null : Math.max(0, remaining - tail), null);
}

function assessContext(request, prior, input, now = Date.now(), transcriptObservation = null) {
  const result = emptyAssessment();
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
  const hasSignals = Object.hasOwn(request, 'signals');
  if (request.nativeContext === true) {
    transcript = transcriptObservation;
    if (!hasSignals && transcript?.reason === 'native-input-recovery-range-exceeded') {
      return stop('preserve-recovery', transcript.reason);
    }
    const unpaired = transcript?.reason === 'native-window-report-pending' && transcript.pendingUsage;
    if (!hasSignals && unpaired && !transcript.conditions) {
      return stop('reassess', 'native-window-report-pending');
    }
    if (hasSignals || (transcript?.state !== 'observed' && !unpaired) ||
        canonical(transcript.conditions) !== canonical(scope) || transcript.validUntilMs <= now) {
      return stop('reassess', 'native-transcript-observation-changed-or-unavailable');
    }
    result.observationId = transcript.observationId;
    result.nativeSourceRef = transcript.sourceRef;
  }
  if (hasSignals) {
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
  if (transcript?.pendingUsage) {
    // The next token window is unknown. The verified transcript byte budget is current.
    if (transcript.inputVerificationRemainingBytes === 0) return stop('preserve-recovery', 'input-verification-window-full');
    // Only a prior pair in this generation lets a caller identify the delayed
    // report without changing the assessment's host and window assumptions.
    if (transcript.state === 'observed' && transcript.pairedUsageBinding) {
      result.pendingUsageBinding = transcript.pendingUsage.binding;
    }
    const pressure = inputWindowPressure(transcript);
    if (pressure) return stop('prepare-handoff', pressure);
    // Price this span without granting it the old window. Even a first
    // response after compaction can carry a scoped use but no prior pair.
    const cost = workSpanCost(assessment.estimates);
    const tail = assessment.estimates?.contextTailUpperBoundTokens;
    const use = transcript.pendingUsage;
    if (!cost.error && tokenCount(tail) && tokenCount(use.totalTokens) && text(use.sourceRef)) {
      // A fit requires strictly more room than the span and reserves.
      const minimumWindowTokens = use.totalTokens + tail + cost.nextSpan + cost.transferReserve + 1;
      if (Number.isSafeInteger(minimumWindowTokens)) {
        result.pendingSpan = {minimumWindowTokens, usageSourceRef: use.sourceRef};
        if (result.pendingUsageBinding) result.pendingSpan.previousWindowTokens = transcript.windowTokens;
      }
    }
    return stop('reassess', 'native-window-report-pending');
  }
  if (transcript?.counterBasis === 'unconfirmed') return stop('reassess', 'native-window-counters-unconfirmed');
  if (transcript?.pairedUsageBinding) {
    result.pairedUsageBinding = transcript.pairedUsageBinding;
    result.counterBasis = transcript.counterBasis;
  }
  return assessWorkSpan(result, scope, assessment, nativeRemaining, transcript);
}

function tokenCount(n) { return Number.isSafeInteger(n) && n >= 0; }

function workSpanCost(estimate) {
  const common = ['nextWorkTokens', 'handoffTokens', 'recoveryTokens', 'safetyMarginTokens'];
  if (!estimate || !text(estimate.sourceRef) || !common.every(key => tokenCount(estimate[key])) ||
      estimate.handoffTokens === 0 || estimate.recoveryTokens === 0 || estimate.safetyMarginTokens === 0) {
    return {error: 'sourced-work-transfer-recovery-estimates-required'};
  }
  // Expected input belongs to the next span. Count arrived input in the
  // response or its unobserved tail instead.
  const anticipated = Object.hasOwn(estimate, 'anticipatedInputTokens') ? estimate.anticipatedInputTokens : 0;
  if (!tokenCount(anticipated)) return {error: 'invalid-anticipated-input-estimate'};
  const nextSpan = estimate.nextWorkTokens + anticipated;
  const transferReserve = estimate.handoffTokens + estimate.recoveryTokens + estimate.safetyMarginTokens;
  if (!Number.isSafeInteger(transferReserve + nextSpan)) return {error: 'forecast-overflow'};
  return {nextSpan, transferReserve};
}

function assessWorkSpan(result, scope, assessment, nativeRemaining, transcript) {
  const stop = (decision, reason) => ({...result, decision, reasons: [reason]});
  const native = assessment.usageEvent;
  if (!transcript && (native?.method !== 'thread/tokenUsage/updated' || native.params?.threadId !== scope.threadId ||
      native.params?.turnId !== scope.turnId)) return stop('unknown', 'matching-native-usage-unavailable');
  const window = transcript ? transcript.windowTokens : native.params.tokenUsage?.modelContextWindow;
  if (!tokenCount(window) || window === 0) return stop('unknown', 'native-window-unknown');
  result.windowTokens = window;
  // total is cumulative. last is the native response-boundary context basis,
  // while get_context_remaining includes the tighter native compaction/window budget.
  let estimate = assessment.estimates;
  if (transcript) {
    if (!tokenCount(estimate?.contextTailUpperBoundTokens) || !tokenCount(transcript.lastResponseTokens) ||
        !Number.isSafeInteger(transcript.lastResponseTokens + estimate.contextTailUpperBoundTokens)) {
      return stop('unknown', 'sourced-unaccounted-context-tail-required');
    }
    // Read and assess together. An intervening model response may legitimately
    // grow last usage; consume fresh counters rather than repeatedly reject it.
    estimate = {...estimate, contextUpperBoundTokens: transcript.lastResponseTokens + estimate.contextTailUpperBoundTokens};
  }
  const {nextSpan, transferReserve, error} = workSpanCost(estimate);
  if (error) return stop('unknown', error);
  const efficiency = estimate.efficiencyCeilingTokens;
  if (efficiency != null && (!tokenCount(efficiency) || efficiency === 0 || !text(estimate.efficiencySourceRef))) {
    return stop('unknown', 'efficiency-range-not-evidenced');
  }
  result.efficiencyCeilingTokens = efficiency ?? null;
  const responseBasis = transcript ? transcript.lastResponseTokens : native.params.tokenUsage?.last?.totalTokens;
  // Native remaining and a supplied occupancy bound cover the same window.
  // Use the tighter room once. A stricter efficiency range can shorten the
  // work span without changing whether the span fits physical capacity.
  const hasUpper = Object.hasOwn(estimate, 'contextUpperBoundTokens');
  const upper = hasUpper ? estimate.contextUpperBoundTokens : null;
  if (nativeRemaining == null || efficiency != null || hasUpper) {
    if (!tokenCount(upper)) {
      if (nativeRemaining == null) return stop('unknown', 'sourced-context-upper-bound-required-without-native-remaining-budget');
      if (efficiency != null) return stop('unknown', 'sourced-context-upper-bound-required-for-efficiency-range');
      return stop('unknown', 'invalid-supplied-context-upper-bound');
    }
    if (tokenCount(responseBasis) && upper < responseBasis) {
      return stop('reassess', 'context-forecast-below-observed-response-basis');
    }
    if (!Number.isSafeInteger(upper + transferReserve + nextSpan)) return stop('unknown', 'forecast-overflow');
  }
  const capacity = Math.min(nativeRemaining ?? window, window - (upper ?? 0));
  result.capacityFit = transferReserve + nextSpan < capacity ? 'fits' : 'does-not-fit';
  const usable = efficiency == null ? capacity : Math.min(capacity, efficiency - upper);
  result.remainingAfterReserves = usable - transferReserve;
  if (result.remainingAfterReserves <= 0) return stop('preserve-recovery', 'transfer-reserve-already-at-risk');
  if (transcript?.inputVerificationRemainingBytes === 0) return stop('preserve-recovery', 'input-verification-window-full');
  if (nextSpan >= result.remainingAfterReserves) return stop('prepare-handoff', 'next-span-would-consume-transfer-reserve');
  if (nativeRemaining != null) return stop('continue-bounded', efficiency == null
    ? 'forecast-fits-native-remaining-budget-recheck-before-next-span'
    : 'forecast-fits-native-budget-and-sourced-range-recheck-before-next-span');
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

function binding(request, where, prior, currentInput, recoveredUnresolved) {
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
  const unresolved = recoveredUnresolved ??
    (Object.hasOwn(request, 'unresolved') ? unresolvedConditions(request.unresolved, {maxItems: inherited.length}) : inherited);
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

function preparePause({reason}, where, prior) {
  if (!text(reason)) fail('pause-reason-required');
  const revision = prior.revision + 1, mode = 'paused';
  return {state: {...prior, revision, mode, reason},
    observation: {revision, mode, pending: inspectDiagnostic(where, prior)}};
}

function prepareBinding(request, where, prior, currentInput, recoveredUnresolved) {
  const state = binding(request, where, prior, currentInput, recoveredUnresolved);
  const inspection = inspect(where, state);
  // Removed inputs are absent from inspect(state); recheck every current
  // disposition after output reads, without holding the native-input lock.
  for (const item of request.inputRevisions || []) {
    if (canonical(fingerprint(where.root, item.path)) !== canonical(item.observed)) fail('input-revision-unstable');
  }
  const observation = {revision: state.revision, mode: state.mode, inspection};
  if (request.inputRevisions?.length) {
    observation.reviewAffectedWork = 'A protected input revision was recorded. Review the outputs that used the prior input against the new source. Use the application graph or the ordinary task inspection to find the relevant outputs. Preserve any pause and unresolved effects.';
  } else if (prior?.mode === 'active' && prior.result === state.result && prior.nextAction !== state.nextAction &&
      canonical([...savedUnresolved(prior)].sort()) !== canonical([...state.unresolved].sort())) {
    observation.reviewAffectedWork = 'Before continuing or reporting, check affected active plans and results against verified changes. Correct within authority and retain unknown effects.';
  }
  return {state, observation};
}

function noteNewControls(observation, prior, evidence) {
  const old = prior?.nativeInputOriginProof?.cursor, cursor = evidence?.cursor;
  // Byte offsets are comparable only across a continuous span of the same file.
  if (!old || !cursor || evidence.rotationParent || evidence.rotatedBasis ||
      cursor.sourceId !== old.sourceId || cursor.headSha256 !== old.headSha256 ||
      cursor.anchorOffset > old.endOffset || cursor.endOffset <= old.endOffset) return;
  const notices = [];
  for (const [section, label] of [['agents_md', 'workspace instruction'], ['environments', 'environment date'],
    ['permissions', 'command prefix directory']]) {
    const updates = evidence.controls.filter(item => item.recordOffset >= old.endOffset &&
      item.recordOffset < cursor.endOffset && (section === 'permissions'
        ? (item.permissionDirectoryDisposition ?? item.controlDisposition) === 'host-approved-prefix-directory-requires-review'
        : item.section === section && item.messageSourceRef));
    if (!updates.length) continue;
    const first = updates[0];
    const message = first.messageSourceRef ? `message at ${first.messageSourceRef} (SHA-256 ${first.messageSha256}) and ` : '';
    notices.push(`Review ${updates.length} host ${label} update${updates.length === 1 ? '' : 's'} before dependent work. ` +
      `See the first ${message}world state at ${first.sourceRef} (SHA-256 ${first.recordSha256}).`);
  }
  if (notices.length) observation.reviewAffectedWork = [observation.reviewAffectedWork, ...notices,
    'Check the source records. These updates grant no task or command authority.'].filter(Boolean).join(' ');
}

function requireRetainedContract(request, prior, reason, {allowReduction, refresh} = {}) {
  const inherited = savedUnresolved(prior), unresolved = request.unresolved;
  const reduced = allowReduction && Array.isArray(unresolved) && unresolved.length < inherited.length &&
    unresolved.every(item => inherited.includes(item));
  if (request.result !== prior.result || request.canContinue !== prior.canContinue || request.resumeReason ||
      !refresh && canonical(request.outputs) !== canonical(prior.outputs) ||
      canonical(request.inputs) !== canonical(prior.inputs.map(item => item.path)) ||
      unresolved && !reduced && inherited.some(item => !unresolved.includes(item))) fail(reason);
  return reduced;
}

function reconciledReceipt(raw, input, checked, basis) {
  // Receipt append order is not source chronology: a gap before a later
  // Hook must not replace the latest real input summary.
  const epoch = crypto.randomUUID(), latestNonGoal = checked.records.findLast(item =>
    !['goal-runtime-context', 'user-goal-control', 'goal-state-observation'].includes(item.sourceCategory));
  const last = checked.pendingInputs.find(item => item.recordOffset === latestNonGoal?.recordOffset);
  const receipt = {...raw, epoch,
    ...(last ? {inputSource: 'reconciled-native-input', promptSha256: last.promptSha256, turnId: last.turnId} : {}),
    nativeInputBasis: checked.rotatedBasis ?? basis,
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
  if (checked.pairedOpening && !checked.rotatedBasis) {
    const review = receipt.nativeInputReconciliation;
    review.originOpening = {...checked.pairedOpening,
      proofSha256: openingDigest(reviewProof(receipt.nativeInputBasis, review), checked.pairedOpening)};
  }
  delete receipt.reviewedMultipartRecords;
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

function recoverAdoptedInput(request, where, {input, state, inputHash, stateHash, adoptedProof}, check, publishing) {
  const proof = historicalOriginProof(input, request, state), source = input.nativeContextSource;
  const entries = retainedInputs(input), last = entries?.at(-1);
  const from = proof ? entries?.findIndex(item => item.epoch === proof.inputBasis.anchorEpoch) : -1;
  if (!nativeRolloutAncestor || !(from >= 0) || !source || source.sessionId !== request.session_id ||
      source.turnId !== input.turnId || !samePath(source.cwd, request.cwd) ||
      sameTranscript(source.transcriptPath, proof.inputBasis.source.transcriptPath) ||
      input.inputSource !== 'native-input-event' || last?.source !== 'native-input-event' ||
      last.epoch !== input.epoch || last.turnId !== input.turnId || last.promptSha256 !== input.promptSha256) {
    fail('native-input-evidence-changed');
  }
  const selected = request.sourcePart, page = request.reviewPage;
  const selectedCursor = selected?.evidenceCursor ?? page?.evidenceCursor;
  // Detail reads must classify the retained page with the same receipts as the preview.
  const receipts = entries.slice(from).map((item, index) => ({
    ...capturedForScan([item])[0], epoch: item.epoch, source: item.source, inputIndex: from + index,
  }));
  const reviewable = receipts.every(item => item.source === 'native-input-event' || item.recordSha256);
  return nativeRolloutAncestor(proof.inputBasis.source, source,
    {anchorHash: proof.inputBasis.promptSha256, captured: capturedForScan(entries.slice(from)),
      retainedCursor: proof.cursor, originOpening: openingFor(state, proof), expectedCursor: selectedCursor,
      readPart: selected, coverage: reviewedRecords(input, state, proof.cursor), recover: check,
      ...(reviewable ? {adoptedReceipts: receipts} : {}),
      ...(adoptedProof ? {adoptedProof, stateHash} : {})},
    {host: request.currentHost, recentReceipt: {epoch: last.epoch, promptSha256: last.promptSha256,
      inputIndex: entries.length - 1}}, async (evidence, verify, recentCapturedInput, successorSource, review, reviewUnavailable) => {
    const projectTermination = effect => ({
      turnId: effect.turnId, sourceRef: effect.sourceRef, startOffset: effect.startOffset, endOffset: effect.endOffset,
      endRef: effect.endRef, endSha256: effect.endSha256, endReason: effect.endReason,
      ...(effect.terminalError ? {terminalError: effect.terminalError} : {}),
      callCount: effect.callCount, unansweredCount: effect.unansweredCalls.length,
      calls: effect.calls, businessEffects: effect.businessEffects,
    });
    const discardedTailEffects = review?.discardedEffects?.length ? review.discardedEffects.map(projectTermination) : null;
    const terminatedTurns = review?.terminatedTurns?.length ? review.terminatedTurns.map(projectTermination) : null;
    const adoptedReview = review && {
      sha256: sha(canonical({stateHash, inputHash, parent: evidence.cursor, successor: review.prefix,
        discardedSha256: review.discardedSha256, ...(review.pages ? {pages: review.pages} : {}),
        ...(review.discardedPreInputAbort ? {discardedPreInputAbort: review.discardedPreInputAbort} : {}),
        ...(review.discardedEffects?.length ? {discardedEffects: review.discardedEffects} : {}),
        ...(review.terminatedTurns?.length ? {terminatedTurns: review.terminatedTurns} : {}),
        ...(review.mediaSources?.length ? {mediaSources: review.mediaSources} : {})})),
      successorInputCount: review.successorInputCount, firstInput: review.firstInput, latestInput: review.latestInput,
      ...(review.discardedInput ? {discardedInput: review.discardedInput} : {}),
      ...(review.discardedPreInputAbort ? {discardedPreInputAbort: review.discardedPreInputAbort} : {}),
      ...(discardedTailEffects ? {discardedTailEffects} : {}),
      ...(terminatedTurns ? {terminatedTurns} : {}),
      ...(review.mediaSources ? {mediaSources: review.mediaSources} : {}),
      // 公开只读核验摘要：逐页边界与摘要，不含路径，不授予任何权限。
      ...(review.pages ? {pageCount: review.pages.length, pages: review.pages.map(page => ({role: page.role,
        sourceId: page.sourceId, headSha256: page.headSha256, inputCount: page.inputCount,
        ...(page.role === 'intermediate' ? {endOffset: page.endOffset, endOrdinal: page.endOrdinal,
          prefixSha256: page.prefixSha256} : {}),
        precedingDiscardedSha256: page.precedingDiscardedSha256,
        ...(page.precedingDiscardedInput ? {precedingDiscardedInput: page.precedingDiscardedInput} : {}),
        ...(page.precedingDiscardedPreInputAbort ? {precedingDiscardedPreInputAbort: page.precedingDiscardedPreInputAbort} : {}),
        ...(page.precedingDiscardedEffects ? {precedingDiscardedEffects: page.precedingDiscardedEffects} : {})}))} : {}),
    };
    if (request.op === 'bind') {
      if (!review || adoptedReview.sha256 !== request.reviewedAdoptedHistorySha256 ||
          review.latestInput.recordSha256 !== recentCapturedInput.recordSha256 || typeof publishing !== 'function') {
        failNativeInput('initial-validation', reviewUnavailable || 'native-adopted-history-review-required');
      }
      requireRetainedContract(request, state, 'rollout-recovery-disposition-required');
      const tailEffects = (review.discardedEffects || []).map(item => ({...item, scopeKind: 'tail'}));
      const retainedTerminations = (review.terminatedTurns || []).map(item => ({...item, scopeKind: 'retained'}));
      const effects = [...tailEffects, ...retainedTerminations];
      let mergedUnresolved;
      if (effects.length) {
        const inherited = savedUnresolved(state);
        mergedUnresolved = [...(Object.hasOwn(request, 'unresolved')
          ? unresolvedConditions(request.unresolved, {maxItems: inherited.length}) : inherited)];
        const offsets = items => items.slice(0, 8).map(item => item.requestOffset).join(', ') +
          (items.length > 8 ? ` (+${items.length - 8} more)` : '');
        const replyOffsets = items => items.slice(0, 8).map(item => item.replyOffset).join(', ') +
          (items.length > 8 ? ` (+${items.length - 8} more)` : '');
        for (const effect of effects) {
          const paired = effect.calls.filter(item => item.replyOffset !== null);
          const unanswered = effect.unansweredCalls;
          const prefixLabel = effect.scopeKind === 'tail' ? 'Replaced rollout tail turn' : 'Prior rollout turn';
          const statusClause = effect.terminalError
            ? ` ended with host terminal status (${effect.terminalError.code}). Retain the prior rejection outcome. `
            : ` (${effect.endReason}) had unverified tool effects. `;
          const callsClause = effect.callCount
            ? `Observed ${effect.callCount} tool call${effect.callCount === 1 ? '' : 's'}` +
              (unanswered.length ? `, ${unanswered.length} without paired reply at bytes ${offsets(unanswered)}` : '') +
              (paired.length ? `, ${paired.length} with transport reply at bytes ${replyOffsets(paired)}` : '') +
              '. Tool output presence does not establish external effects. Check each affected target before retry or transfer; do not replay already verified writes. '
            : effect.businessEffects === 'unverified'
              ? 'Check affected targets before retry or transfer; do not replay already verified writes. '
              : 'No tool calls observed in this turn. ';
          const note = `${prefixLabel} ${effect.turnId}${statusClause}` +
            `Review ${effect.sourceRef}#byte=${effect.startOffset} up to ${effect.endRef} (SHA-256 ${effect.endSha256}). ` +
            callsClause +
            'Independent verifiable work based on the latest verified input may continue.';
          if (!mergedUnresolved.includes(note)) mergedUnresolved.push(note);
        }
        unresolvedConditions(mergedUnresolved, {retained: true, reason: 'interrupted-effect-review-capacity-exceeded'});
      }
      const {state: bound, observation} = prepareBinding(request, where, state, input, mergedUnresolved);
      if (effects.length) {
        if (discardedTailEffects) observation.discardedTailEffects = discardedTailEffects;
        if (terminatedTurns) observation.terminatedTurns = terminatedTurns;
        observation.reviewAffectedWork = (observation.reviewAffectedWork ? observation.reviewAffectedWork + ' ' : '') +
          'Review the prior rejected or replaced rollout turn and verify any affected targets before retrying; do not replay already verified writes. Independent verifiable work based on the latest verified input may continue while the saved unresolved condition stays open.';
      }
      noteNewControls(observation, state, evidence);
      Object.assign(bound, originProofForCommit(input, request, review.cursor, state, where.root, currentRootInputBasis(input)));
      // Publish only reviewed descriptors alongside the matching origin.
      // Neither raw attachments nor an extra receipt are written here.
      if (review.rootMedia?.length) bound.adoptedRootMedia = review.rootMedia;
      await yieldIo();
      check();
      return lockedAsync(where, () => inputLockedAsync(where, async () => {
        const checkStable = () => {
          check();
          if (sha(regular(where.state, STATE_LIMIT)) !== stateHash) fail('task-revision-conflict');
          if (sha(regular(where.input, INPUT_RECEIPT_LIMIT)) !== inputHash) fail('latest-user-input-not-reconciled');
          if (bound.inputs.some(item => canonical(fingerprint(where.root, item.path)) !== canonical(item.observed))) {
            fail('input-revision-unstable');
          }
          if (canonical(inputFailures(where)) !== canonical(input.failures || {})) fail('latest-user-input-not-reconciled');
          check();
        };
        const inputs = bound.inputs.map(item => relative(where.root, item.path));
        await atomicAsync(where.state, bound, undefined,
          publicationFence(where, inputs, checkStable, verify, check, publishing));
        return afterBinding(where, {...observation, reviewedAdoptedHistorySha256: adoptedReview.sha256});
      }, false, false));
    }
    return recoveryBasis(where, basis => {
      check();
      if (basis.stateHash !== stateHash || basis.inputHash !== inputHash || canonical(basis.input) !== canonical(input)) {
        fail('recovery-source-changed');
      }
      // Independently check this root against its earliest retained prompt.
      // Require the same physical successor that supplied the cut and witness.
      const rootEntries = selected || page ? [] : entries.slice(entries.findIndex(item => item.turnId === source.turnId));
      const rootInput = rootEntries.length && rootEntries.every(item => item.turnId === source.turnId &&
        item.source === 'native-input-event' && !item.nativeEvidence) &&
        nativeInputReader?.(source, {anchorHash: rootEntries[0].promptSha256,
          captured: capturedForScan(rootEntries), host: request.currentHost});
      const currentRoot = rootInput?.state === 'observed' && rootInput.cursor.sourceId === successorSource.sourceId &&
        rootInput.cursor.headSha256 === successorSource.headSha256 && rootInput.records.some(item =>
          item.sourceRef === recentCapturedInput.sourceRef && item.recordSha256 === recentCapturedInput.recordSha256);
      verify();
      check();
      const media = evidence.enrichments.filter(item => item.captured && item.supported && item.parts.some(part => part.type === 'image'));
      if (selected && evidence.adoptedMedia) {
        return {...projectSourcePart(request, input, evidence), coverage: 'adopted-successor-source-part'};
      }
      if (page && evidence.adoptedMedia) return {receiptEpoch: input.epoch, coverage: 'adopted-successor-media-locators',
        mediaReview: mediaReviewPage(evidence.adoptedMedia, selectedCursor, page.recordIndex)};
      if (selected) {
        if (!media.includes(evidence.selectedPart?.record)) fail('native-source-record-unavailable');
        return {...projectSourcePart(request, input, evidence), coverage: 'adopted-parent-source-part'};
      }
      if (page) return {receiptEpoch: input.epoch, coverage: 'adopted-parent-media-locators',
        mediaReview: mediaReviewPage(media, evidence.cursor, page.recordIndex)};
      if (adoptedReview) noteNewControls(adoptedReview, state, evidence);
      const controls = evidence.controls.filter(item => item.permissionDirectoryDisposition ||
        item.controlDisposition === 'host-approved-prefix-directory-requires-review');
      return {state: 'unknown', reason: 'native-input-evidence-changed', pendingInputs: [], recentCapturedInput,
        ...(currentRoot ? {currentRoot: {sourceRef: rootInput.sourceRef, cursor: rootInput.cursor,
          recordCount: rootInput.records.length, pendingCount: rootInput.pendingInputs.length,
          capturedInputsComplete: rootInput.latestNativeInputsComplete}} : {}),
        ...(adoptedReview ? {adoptedReview} : reviewUnavailable ? {adoptedReviewUnavailableReason: reviewUnavailable} : {}),
        adoptedAncestor: {sourceRef: evidence.sourceRef, cursor: evidence.cursor, recordCount: evidence.records.length,
          pendingCount: evidence.pendingInputs.length, permissionControlCount: controls.length,
          permissionControls: controls.slice(0, 4), mediaReview: media.length ? mediaReviewPage(media, evidence.cursor) : null},
        sourceReleaseAllowed: false};
    });
  });
}

async function renewAdoptedChain(request, where, {input, state, inputHash, stateHash, adoptedProof, adoptedProofHash}, proof, check, publishing) {
  const source = input.nativeContextSource;
  const entries = retainedInputs(input), last = entries?.at(-1);
  const from = entries ? entries.findIndex(item => item.epoch === proof.inputBasis.anchorEpoch) : -1;
  const receipts = from >= 0 ? entries.slice(from).map((item, index) => ({
    ...capturedForScan([item])[0], epoch: item.epoch, source: item.source, inputIndex: from + index,
  })) : null;
  const reviewable = receipts?.every(item => item.source === 'native-input-event' || item.recordSha256);
  if (!advanceAdoptedChainProof || !reviewable || !source || source.sessionId !== request.session_id ||
      source.turnId !== input.turnId || !samePath(source.cwd, request.cwd) ||
      !Number.isSafeInteger(state.revision + 1) || request.currentHost.threadId !== request.session_id ||
      request.currentHost.turnId !== input.turnId ||
      input.nativeControlRecovery || input.nativeInputReconciliation ||
      input.inputSource !== 'native-input-event' || last?.source !== 'native-input-event' ||
      last.epoch !== input.epoch || last.turnId !== input.turnId || last.promptSha256 !== input.promptSha256) {
    fail('native-input-recovery-basis-required');
  }
  const cacheDigest = () => fs.existsSync(where.adoptedProof) ? sha(regular(where.adoptedProof, ADOPTED_PROOF_LIMIT)) : null;
  return advanceAdoptedChainProof(proof.inputBasis.source, source,
    {anchorHash: proof.inputBasis.promptSha256, captured: capturedForScan(entries.slice(from)),
      retainedCursor: proof.cursor, originOpening: openingFor(state, proof), coverage: reviewedRecords(input, state, proof.cursor), recover: check,
      adoptedReceipts: receipts, stateHash},
    {host: request.currentHost, recentReceipt: {epoch: last.epoch, promptSha256: last.promptSha256,
      inputIndex: entries.length - 1}},
    adoptedProof,
    async (nextProof, verifyAllSnapshots, unchanged) => {
      const done = nextProof.hops.filter(h => h.status === 'done').length;
      const parent = nextProof.parent, anchor = nextProof.retainedCursor?.anchorOffset;
      const summary = {revision: state.revision, mode: state.mode,
        state: nextProof.complete ? 'adopted-chain-verified' : 'adopted-chain-step-verified',
        ...(nextProof.receiptLocatedOnly ? {receiptLocatedOnly: true} : {}),
        ...(parent?.segments ? {parentProgress: {verifiedSegments: parent.segments.length,
          verifiedBytes: parent.ancestorSummary.cursor.endOffset - anchor, totalBytes: parent.cutEnd - anchor,
          verifiedInputs: parent.restFrom, complete: Boolean(parent.tailOut)}} : {}),
        ...(nextProof.window || nextProof.hops.at(-1)?.status === 'partial' ? {
          successorProgress: {verifiedBytes: nextProof.hops[done]?.nextOffset ?? 0,
            stagedBytes: nextProof.window ? nextProof.window.endOffset - nextProof.window.offset : 0}} : {}),
        complete: nextProof.complete, pageCount: nextProof.totalPages,
        verifiedPages: done, remainingPages: nextProof.totalPages - done, currentInputBound: false};
      if (unchanged) {
        return recoveryBasis(where, basis => {
          check();
          if (basis.stateHash !== stateHash || basis.inputHash !== inputHash ||
              basis.adoptedProofHash !== adoptedProofHash || canonical(basis.input) !== canonical(input)) {
            fail('recovery-source-changed');
          }
          verifyAllSnapshots();
          check();
          return summary;
        });
      }
      await yieldIo();
      check();
      return lockedAsync(where, () => inputLockedAsync(where, async () => {
        const checkStable = () => {
          check();
          if (sha(regular(where.state, STATE_LIMIT)) !== stateHash ||
              sha(regular(where.input, INPUT_RECEIPT_LIMIT)) !== inputHash ||
              cacheDigest() !== adoptedProofHash ||
              canonical(inputFailures(where)) !== canonical(input.failures || {})) {
            fail('recovery-source-changed');
          }
          check();
        };
        await atomicAsync(where.adoptedProof, nextProof, ADOPTED_PROOF_LIMIT,
          publicationFence(where, [], checkStable, verifyAllSnapshots, check, publishing));
        return summary;
      }, false, false));
    });
}

async function recoverLongInput(request, check, publishing, watchExecutionSource = false) {
  if (Object.hasOwn(request, 'reviewedDiscardedInputSha256')) fail('native-rollout-discarded-input-review-unverified');
  const where = location(request.session_id, request.cwd);
  const adopting = Object.hasOwn(request, 'reviewedAdoptedHistorySha256');
  const paging = request.op === 'review-long-media-page';
  const reading = paging || request.op === 'read-native-input', reconciling = request.op === 'reconcile-native-input';
  const inspecting = request.op === 'status';
  const renewing = request.op === 'renew-input-origin', pausing = request.op === 'pause';
  if (adopting && request.op !== 'bind') fail('invalid-native-adopted-history-review');
  if (pausing && !text(request.reason)) fail('pause-reason-required');
  if (!where || !renewing && !reading && !reconciling && !inspecting && !pausing && request.op !== 'bind') fail('native-input-recovery-basis-required');
  const {input, state: prior, inputHash, stateHash, adoptedProof, adoptedProofHash} = recoveryBasis(where);
  validateRecoveryIdentity(request, where, input, prior);
  // A Desktop update can start a new host turn without a user Hook. Only a
  // read-only inspection of the same bound epoch may look for that boundary.
  const receiptTurn = input?.nativeInputReconciliation?.turnId ?? input?.hostObservation?.turnId ?? input?.turnId;
  const restartObservation = inspecting && !watchExecutionSource && !request.evidenceCursor &&
    text(receiptTurn) && request.nativeTurnId !== receiptTurn && request.currentHost?.turnId === request.nativeTurnId &&
    input.inputSource === 'native-input-event' && !input.nativeControlRecovery && prior?.epoch === input.epoch;
  const initial = !prior && !watchExecutionSource && !adopting && !pausing && !renewing &&
    (reading || reconciling || request.op === 'bind' || inspecting && request.nativeInputEvidence === true) &&
    input?.inputSource === 'native-input-event' && !input.nativeControlRecovery && !adoptedProof;
  if ((!prior && !initial) || !input || needsInput(input) || input.interrupted ||
      (reading ? request.expectedReceiptEpoch !== input.epoch :
        request.epoch !== input.epoch || request.expectedRevision !== (prior?.revision ?? 0)) || !request.currentHost ||
      request.nativeTurnId !== receiptTurn && !restartObservation) {
    fail('native-input-recovery-basis-required');
  }
  const {basis, proof: boundOrigin} = selectedInputOrigin(input, request, prior);
  const currentSource = input.nativeContextSource;
  if (initial && (!basis || !currentSource || basis.source.turnId !== receiptTurn ||
      canonical(currentSource) !== canonical(basis.source) ||
      request.currentHost.turnId !== receiptTurn || request.currentHost.threadId !== request.session_id ||
      request.currentHost.model !== currentSource.model ||
      reconciling && !request.evidenceCursor || reading && !paging && !request.sourcePart)) {
    fail('native-input-recovery-basis-required');
  }
  if (restartObservation && (!boundOrigin || basis.source.turnId !== receiptTurn ||
      !currentSource || currentSource.turnId !== receiptTurn || !sameTranscript(basis.source.transcriptPath, currentSource.transcriptPath))) {
    fail('native-input-recovery-basis-required');
  }
  if (renewing) {
    const hist = historicalOriginProof(input, request, prior);
    if (hist && currentSource && !sameTranscript(currentSource.transcriptPath, hist.inputBasis.source.transcriptPath)) {
      return renewAdoptedChain(request, where, {input, state: prior, inputHash, stateHash, adoptedProof, adoptedProofHash}, hist, check, publishing);
    }
    const proof = checkpointOriginProof(input, request, prior, {historical: true});
    const entries = retainedInputs(input), root = retryBinding(input, request);
    if (!proof || !root || root.turnId !== input.turnId || !Number.isSafeInteger(prior.revision + 1) || request.currentHost.threadId !== request.session_id ||
        request.currentHost.turnId !== root.turnId || request.currentHost.model !== root.model ||
        !currentSource || !sameTranscript(currentSource.transcriptPath, proof.inputBasis.source.transcriptPath) ||
        input.nativeControlRecovery || input.nativeInputReconciliation || input.inputSource !== 'native-input-event' ||
        prior.epoch === input.epoch || !entries) fail('native-input-recovery-basis-required');
    const first = entries.findIndex(item => item.epoch === proof.inputBasis.anchorEpoch);
    const last = entries.findIndex(item => item.epoch === prior.epoch);
    const firstCurrent = entries.findIndex(item => item.turnId === input.turnId);
    // 已复核图文检查点的 epoch 不在原生输入列表时，按已封存偏移区间确定接续前序。
    const coverage = reviewedRecords(input, prior, proof.cursor);
    const reviewed = last < 0 && first >= 0 && firstCurrent > first && coverage?.some(row =>
      row.recordOffset >= proof.cursor.anchorOffset && row.recordOffset < proof.cursor.endOffset &&
      row.parts?.some(part => part.type === 'image'));
    const sealed = reviewed ? entries.slice(first, firstCurrent).filter(item => {
      if (item.source !== 'reconciled-native-input') return true;
      const m = /#byte=(\d+)$/.exec(item.nativeEvidence?.sourceRef || '');
      return m && Number(m[1]) < proof.cursor.endOffset;
    }) : (first >= 0 && last > first && entries[last].source === 'native-input-event' ? entries.slice(first, last + 1) : null);
    if (!sealed) fail('native-input-recovery-basis-required');
    const evidence = nativeInputReader(proof.inputBasis.source, {renewOrigin: root, retainedCursor: proof.cursor,
      originOpening: prior.originOpening,
      rolloutEnd: proof.cursor.endOffset, anchorHash: proof.inputBasis.promptSha256, recover: check,
      ...(reviewed ? {sealedByOffset: true} : {}),
      captured: capturedForScan(sealed), coverage: coverage?.filter(row => row.recordOffset < proof.cursor.endOffset)});
    if (!evidence.verify) failNativeInput('initial-validation', evidence.reason);
    return evidence.verify((result, verify, sourceUnchanged) => lockedAsync(where, () => inputLockedAsync(where, async () => {
      const origin = result.independentOrigin;
      const sealedHooks = reviewed ? sealed.filter(item =>
        item.source !== 'retained-native-replay' && !item.nativeEvidence?.recordSha256).slice(0, result.sealedInputs) : sealed;
      const entry = sealedHooks.find(item => item.turnId === origin?.source.turnId);
      if (!entry || entry.source !== 'native-input-event' || entry.nativeEvidence ||
          entry.promptSha256 !== origin.promptSha256) fail('native-input-origin-unavailable');
      verify();
      const nextBasis = {source: origin.source, anchorEpoch: entry.epoch, promptSha256: entry.promptSha256};
      const {nextNativeInputOrigin: retiredLocator, adoptedRootMedia, originPermissions, originWindow, originOpening, ...checkpoint} = prior;
      const media = adoptedMedia(prior, origin.cursor);
      const next = {...checkpoint, revision: prior.revision + 1,
        nativeInputOriginProof: {...proof, inputBasis: nextBasis, cursor: origin.cursor},
        ...(media.length ? {adoptedRootMedia: media} : {}),
        originRenewal: {previousCheckpointSha256: stateHash, previousProof: proof, inputBasis: nextBasis, observedSize: origin.observedSize}};
      if (origin.pairedOpening) next.originOpening = {...origin.pairedOpening,
        proofSha256: openingDigest(next.nativeInputOriginProof, origin.pairedOpening)};
      const checkStable = () => {
        check();
        if (sha(regular(where.state, STATE_LIMIT)) !== stateHash || sha(regular(where.input, INPUT_RECEIPT_LIMIT)) !== inputHash ||
            canonical(inputFailures(where)) !== canonical(input.failures || {})) fail('recovery-source-changed');
        check();
      };
      await atomicAsync(where.state, next, undefined, async () => {
        checkStable();
        await yieldIo();
        checkStable();
        if (!sourceUnchanged()) fail('recovery-source-changed');
        check();
        publishing();
      });
      return {revision: next.revision, mode: next.mode, state: 'verified-origin-renewed',
        anchorOffset: origin.cursor.anchorOffset, sealedEnd: origin.cursor.endOffset, currentInputBound: false};
    }, false, false)));
  }
  // A freshly bound turn can already exceed the ordinary inspection range.
  // Re-read from its matching origin under the same long-read limits as bind.
  if (inspecting && (request.checkpointSha256 !== stateHash || !basis ||
      !initial && !boundOrigin && basis.source.turnId === input.turnId && (watchExecutionSource ||
        !prior.nativeInputOriginProof))) fail('native-input-recovery-range-exceeded');
  if (adopting && request.op !== 'bind') fail('invalid-native-adopted-history-review');
  if (!watchExecutionSource && (inspecting || reading && (request.sourcePart || request.reviewPage)) && basis && currentSource &&
      !sameTranscript(basis.source.transcriptPath, currentSource.transcriptPath)) {
    return recoverAdoptedInput(request, where, {input, state: prior, inputHash, stateHash, adoptedProof}, check);
  }
  if (adopting) return recoverAdoptedInput(request, where, {input, state: prior, inputHash, stateHash, adoptedProof}, check, publishing);
  // Preserve the first long bind. A subsequent digest revision is separate
  // from input changes and from disposing of retained interruption effects.
  let refresh = false, reduced = false;
  if (request.op === 'bind' && !initial) {
    const reviewed = boundOrigin && !request.inputRevisions?.length;
    const outputs = request.outputs;
    if (reviewed && prior.mode === 'active' && prior.canContinue &&
        beyondRetainedRange?.(boundOrigin.cursor, boundOrigin.cursor.endOffset, prior.originPermissions?.digest || prior.originOpening) &&
        text(request.revisionReason) && request.revisionReason.length <= 2048 &&
        Array.isArray(outputs) && outputs.length === prior.outputs.length) {
      refresh = outputs.some((o, i) => o?.sha256 !== prior.outputs[i].sha256) && outputs.every((o, i) => {
        const old = prior.outputs[i];
        return canonical(o) === canonical(old) || text(old.sha256) && text(o?.sha256) &&
          canonical({...o, sha256: old.sha256}) === canonical(old);
      });
    }
    reduced = requireRetainedContract(request, prior, 'long-recovery-disposition-required', {
      refresh, allowReduction: reviewed && !refresh && savedUnresolved(prior).length > UNRESOLVED_LIMIT});
  }
  const selected = request.sourcePart;
  const proof = inputEvidence(input, request, selected?.evidenceCursor ?? request.reviewPage?.evidenceCursor ?? request.evidenceCursor, selected, prior, null, check,
    {advance: !watchExecutionSource, restartObservation,
      revision: refresh || reduced || request.op === 'bind' && request.inputRevisions?.length});
  if (!proof.verify) failNativeInput('initial-validation', proof.reason);
  return proof.verify(async (evidence, verifyPrefix, sourceUnchanged, nextOrigin, growthSeal) => {
    check();
    const checkMeta = () => {
      check();
      if (initial ? present(where.state) : sha(regular(where.state, STATE_LIMIT)) !== stateHash) fail('task-revision-conflict');
      if (sha(regular(where.input, INPUT_RECEIPT_LIMIT)) !== inputHash) fail('latest-user-input-not-reconciled');
      if (canonical(inputFailures(where)) !== canonical(input.failures || {})) fail('latest-user-input-not-reconciled');
      check();
    };
    const recheck = () => {
      checkMeta();
      verifyPrefix();
      // Failed input publication can write a watermark without the input
      // lock, even during the last descriptor check.
      if (canonical(inputFailures(where)) !== canonical(input.failures || {})) fail('latest-user-input-not-reconciled');
      check();
    };
    const suffixMedia = record => prior?.nativeInputOriginProof && record.captured && record.supported &&
      record.recordOffset >= prior.nativeInputOriginProof.cursor.endOffset && record.parts?.some(part => part.type === 'image');
    if (evidence.enrichments.some(record => record.turnId !== input.turnId && !suffixMedia(record))) fail('native-input-content-coverage-unknown');
    if (inspecting) {
      const sameBasis = basis => basis.stateHash === stateHash && basis.inputHash === inputHash &&
        canonical(basis.input) === canonical(input);
      const projected = recoveryBasis(where, basis => {
        if (!sameBasis(basis)) fail('recovery-source-changed');
        recheck();
        if (restartObservation) {
          const interruption = evidence.controls.find(item => item.section === 'app_update_resume' &&
            item.previousTurnId === receiptTurn && item.turnId === request.nativeTurnId && item.receiptAbsent);
          if (!interruption || !evidence.latestNativeInputsComplete) fail('native-input-recovery-basis-required');
          return {state: 'unknown', reason: 'native-input-update-review-required', interruption,
            sourceReleaseAllowed: false, latestNativeInputsComplete: false};
        }
        if (!watchExecutionSource) return projectInputEvidence(evidence);
        const {state, reason, latestInputReconciled, latestNativeInputsComplete, pendingInputs} = evidence;
        return {state, reason, latestInputReconciled, latestNativeInputsComplete, pendingInputs: pendingInputs.map(() => null)};
      });
      if (!watchExecutionSource) return projected;
      // A waiting executor can check whether this verified observation became
      // stale. Any dispatch still requires a new full proof.
      return {evidence: projected, unchanged: () => {
        try { return recoveryBasis(where, sameBasis) && sourceUnchanged(); }
        catch (_) { return false; }
      }};
    }
    if (reading || (pausing || request.op === 'bind') && evidence.enrichments.length) {
      if (reading && !paging) {
        const record = evidence.selectedPart?.record;
        const covered = record && reviewedRecords(input, prior, evidence.cursor)?.some(item => item.recordOffset === record.recordOffset &&
          item.recordSha256 === record.recordSha256 && item.sourceRef === record.sourceRef &&
          canonical(item.parts) === canonical(record.parts));
        if (!record?.supported || !record.captured || !record.parts.some(part => part.type === 'image') ||
            !covered && (!evidence.enrichments.includes(record) || record.turnId !== input.turnId && !suffixMedia(record))) {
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
      receipt = reconciledReceipt(input, input, evidence, basis);
    } else if (initial) {
      if (evidence.controls.some(item => item.type === 'host-interruption')) fail('native-input-control-needs-reconciliation');
      ({state, observation} = prepareBinding(request, where, null, input));
      Object.assign(state, originProofForCommit(input, request, evidence.cursor, null, where.root, null,
        {pairedOpening: evidence.pairedOpening ?? input.nativeInputReconciliation?.originOpening}));
    } else if (pausing) {
      // Verify through the current end but leave the bound cursor in place.
      // The next bind still needs to account for intervening controls.
      ({state, observation} = preparePause(request, where, prior));
    } else {
      const inherited = savedUnresolved(prior);
      const unresolved = [...(Object.hasOwn(request, 'unresolved')
        ? unresolvedConditions(request.unresolved, {maxItems: inherited.length}) : inherited)];
      for (const event of evidence.controls.filter(item => item.type === 'host-interruption' &&
          item.businessEffects !== 'no-tool-execution-observed' && item.recordOffset >= prior.nativeInputOriginProof.cursor.endOffset)) {
        if (refresh) fail('long-recovery-disposition-required');
        const call = event.lastCall;
        const cause = event.section === 'app_update_resume' ? 'Desktop update interrupted' :
          event.endReason === 'server_overloaded' ? 'Codex capacity failure stopped' : 'Codex interrupted';
        const note = `${cause} turn ${event.previousTurnId} before ${event.turnId}. ` +
          `Review the old root from ${evidence.sourceRef}#byte=${event.previousStartOffset} up to ${event.startRef}. ` +
          (event.messageSourceRef ? `Native interruption notice ${event.messageSourceRef} (SHA-256 ${event.messageSha256}). ` :
            `Native restart SHA-256 ${event.startSha256}. No separate interruption notice observed. `) +
          (call ? `Last request at byte ${call.requestOffset}, ${call.replyOffset == null ? 'no paired reply' : 'transport reply at byte ' + call.replyOffset}. ` : '') +
          (event.unansweredCalls.length ? 'Requests without a paired reply at bytes ' + event.unansweredCalls.map(item => item.requestOffset).join(', ') + '. ' : '') +
          'Check each affected target before retry or transfer. Tool returns do not establish business effects.';
        if (!unresolved.includes(note)) unresolved.push(note);
      }
      unresolvedConditions(unresolved, {retained: true, reason: 'interrupted-effect-review-capacity-exceeded'});
      ({state, observation} = prepareBinding(request, where, prior, input, unresolved));
      if (refresh && (observation.inspection.inputs.some(item => !item.unchanged) ||
          observation.inspection.outputs.some((item, i) => !item.matched && state.outputs[i].sha256 !== prior.outputs[i].sha256))) {
        fail('long-recovery-disposition-required');
      }
      Object.assign(state, originProofForCommit(input, request, nextOrigin?.cursor ?? evidence.cursor, prior, where.root,
        nextOrigin?.inputBasis, nextOrigin, growthSeal));
      const interruption = evidence.controls.findLast(item => item.type === 'host-interruption');
      if (interruption) {
        observation.interruptedTurn = interruption;
        if (state.unresolved.some(item => item.includes(interruption.messageSourceRef ?? interruption.startRef))) {
          observation.reviewAffectedWork = (observation.reviewAffectedWork ? observation.reviewAffectedWork + ' ' : '') +
            'Review the interrupted turn and verify each affected target before retrying. The saved unresolved condition identifies the native sources.';
        }
      }
      noteNewControls(observation, prior, evidence);
    }
    // Deliver cancellation/EOF queued during synchronous reference inspection.
    await yieldIo();
    check();
    return lockedAsync(where, () => inputLockedAsync(where, async () => {
      // Recheck immediately before the atomic rename, after yielding and syncing the temp file.
      const beforeRename = async () => {
        checkMeta();
        await yieldIo();
        recheck();
        publishing();
      };
      if (reconciling) {
        await publishInputAsync(where, receipt, beforeRename);
        return reconciliationObservation(receipt.epoch, prior, evidence);
      }
      await atomicAsync(where.state, state, undefined, beforeRename);
      return pausing ? observation : afterBinding(where, observation);
    }, reconciling, false));
  });
}

function recoverLongExecutionSource(request, check) {
  if (request.op !== 'status') fail('native-input-recovery-basis-required');
  return recoverLongInput(request, check, undefined, true);
}

function operate(request, inspectionOptions) {
  if (['nativeInputOriginProof', 'nextNativeInputOrigin', 'originRenewal', 'adoptedRootMedia', 'originPermissions', 'originWindow', 'originOpening'].some(key => Object.hasOwn(request, key))) {
    fail('caller-native-origin-proof-not-accepted');
  }
  const reviewsDiscardedInput = Object.hasOwn(request, 'reviewedDiscardedInputSha256');
  if (Object.hasOwn(request, 'reviewedAdoptedHistorySha256')) {
    if (request.op !== 'bind' || !request.nativeTurnId || reviewsDiscardedInput ||
        typeof request.reviewedAdoptedHistorySha256 !== 'string' ||
        !/^[a-f0-9]{64}$/.test(request.reviewedAdoptedHistorySha256)) fail('invalid-native-adopted-history-review');
    failNativeInput('initial-validation', 'native-adopted-history-review-required');
  }
  if (reviewsDiscardedInput && (request.op !== 'bind' || !request.nativeTurnId ||
      typeof request.reviewedDiscardedInputSha256 !== 'string' ||
      !/^[a-f0-9]{64}$/.test(request.reviewedDiscardedInputSha256))) fail('invalid-native-rollout-discarded-input-review');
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
      publishInput(where, {...readReceipt(where), epoch: crypto.randomUUID(), needsNativeReplay: true});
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
    const interrupted = currentInput.interrupted === true;
    const inputReady = !needsInput(currentInput) && !interrupted;
    const reconciled = inputReady && prior?.epoch === currentInput.epoch;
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
      nativeContextSourceAvailable: Boolean(currentInput.nativeContextSource) && inputReady,
      hostObservationCurrent: Boolean(currentInput.hostObservation) && inputReady,
      interrupted,
      needsNativeReplay: currentInput.needsNativeReplay === true,
      needsResumeReconciliation: currentInput.needsResumeReconciliation === true,
      mode: prior?.mode || 'unbound', currentInputReconciled: reconciled,
      currentInputReconciledScope: 'stored-input-epoch-only; latest native completeness is nativeInputEvidence',
      storedInputEpochReconciled: reconciled,
      ...(request.nativeInputEvidence === true ? {nativeInputEvidence: interrupted
        ? {state: 'unknown', reason: 'interrupted-task-needs-new-user-input', pendingInputs: [], sourceReleaseAllowed: false}
        : projectInputEvidence(inputEvidence(currentInput, {...request, receiptMtimeMs}, null, null, prior))} : {}),
      // The locator and digest come from the same checked read as the projection.
      // Consumers may read the full contract without treating a later file as it.
      checkpointSource: prior ? {path: where.state, sha256: stateHash} : null,
      checkpoint: prior ? {epoch: prior.epoch, result: prior.result, inputs: prior.inputs, outputs: prior.outputs,
        nextAction: prior.nextAction, canContinue: prior.canContinue, unresolved: savedUnresolved(prior),
        inputRevisions: (prior.inputRevisions || []).map((item) => Object.fromEntries(
          ['path', 'previous', 'observed', 'disposition', 'reason', 'epoch'].map((key) => [key, item[key]]))),
        revisionReason: prior.revisionReason, reason: prior.reason || null, resumeReason: prior.resumeReason || null} : null,
      inspection: prior ? inspectDiagnostic(where, prior, inspectionOptions) : null};
  });
  if (request.op === 'read-native-input') return readNativeInputSnapshot(request, where);
  if (request.op === 'observe-context') return readNativeContextSnapshot(request, where);
  return locked(where, () => {
    const currentInput = inputLocked(where, () => readInput(where));
    if (!currentInput) fail('native-user-input-receipt-missing');
    const prior = fs.existsSync(where.state) ? readJson(where.state) : null;
    validateRecoveryIdentity(request, where, currentInput, prior);
    const nativeEvidence = ['bind', 'pause', 'retire'].includes(request.op)
      ? requireNativeTurn(request, currentInput, null, 'initial-validation', prior) : null;
    const nativeCursor = nativeEvidence?.cursor;
    if (request.op === 'reconcile-native-input') {
      if (needsInput(currentInput) || currentInput.interrupted) fail('native-input-recovery-required');
      if (request.epoch !== currentInput.epoch || request.expectedRevision !== (prior?.revision || 0) ||
          !request.currentHost || request.nativeTurnId !== request.currentHost.turnId || !request.evidenceCursor) {
        fail('native-input-reconciliation-basis-required');
      }
      const evidence = inputEvidence(currentInput, request, request.evidenceCursor, null, prior);
      if (needsRecoveryScan(evidence.reason)) failNativeInput('initial-validation', evidence.reason);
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
        const after = readInput(where), raw = readReceipt(where);
        if (canonical(after) !== canonical(currentInput)) fail('latest-user-input-not-reconciled');
        const checked = inputEvidence(after, request, request.evidenceCursor, null, prior);
        // The cursor starts at turn_context, after the opening it qualifies.
        if (checked.state !== 'observed' || canonical(checked.pairedOpening) !== canonical(evidence.pairedOpening)) {
          fail('native-input-evidence-changed');
        }
        if (canonical(readInput(where)) !== canonical(after)) fail('latest-user-input-not-reconciled');
        const receipt = reconciledReceipt(raw, after, checked, selectedInputOrigin(after, request, prior).basis);
        publishInput(where, receipt);
        return reconciliationObservation(readInput(where).epoch, prior, checked);
      }, true);
    }
    if (request.op === 'assess-context') {
      const observation = request.nativeContext === true ? observeStoredContext(currentInput, request, Date.now(), prior) : null;
      const result = assessContext(request, prior, currentInput, Date.now(), observation);
      const after = inputLocked(where, () => readInput(where));
      if (canonical(after) !== canonical(currentInput)) {
        // The prior forecast belongs to a different input, even if the
        // report was complete. Do not expose a capacity or ticket for it.
        return {...emptyAssessment(), decision: 'reassess', reasons: ['input-changed-during-assessment']};
      }
      // Describe the next safe move only after checking for a concurrent
      // input change. A forecast cannot confer permission or a writer lease.
      if (result.decision === 'prepare-handoff') {
        result.recoveryAdvice = 'Preserve the current goal, pauses and pending effects. If authorized work cannot recover here, initiate an eligible transfer. ' +
          'A root MCP transfer requires a current checkpoint with real outputs and independent review. ' +
          'Use supported native state for fileless work. Verify sole ownership and keep source recovery until takeover.';
      } else if (result.reasons[0] === 'native-window-report-pending') {
        const span = result.pendingSpan;
        const warning = span?.minimumWindowTokens > span?.previousWindowTokens
          ? 'Shorten the planned span. It would exceed the previous window. ' : '';
        result.recoveryAdvice = warning + 'Preserve the goal, roles, progress, pauses, pending effects and writer in existing state. ' +
          'Take only a short step with an independent basis. Reassess on a new paired report or material change.';
      }
      return result;
    }
    if (request.op === 'bind') {
      if (reviewsDiscardedInput && nativeEvidence?.rotationParent?.reviewedDiscardedInputSha256 !==
          request.reviewedDiscardedInputSha256) fail('native-rollout-discarded-input-review-unverified');
      if (nativeEvidence?.rotationParent) requireRetainedContract(request, prior, 'rollout-recovery-disposition-required');
      const {state, observation} = prepareBinding(request, where, prior, currentInput);
      noteNewControls(observation, prior, nativeEvidence);
      return inputLocked(where, () => {
        const next = nativeEvidence?.nextOrigin;
        const fields = next?.permissionBaseline
          ? originProofForCommit(currentInput, request, next.cursor, prior, where.root, next.inputBasis, next)
          : originProofForCommit(currentInput, request, nativeCursor, prior, where.root, nativeEvidence?.rotatedBasis,
            {pairedOpening: nativeEvidence?.pairedOpening});
        const bound = {...state, ...fields};
        if (next && !next.permissionBaseline) bound.nextNativeInputOrigin = next;
        publishCheckpoint(where.state, bound,
          () => currentEpoch(where, currentInput.epoch, request, currentInput, nativeCursor, prior, nativeEvidence?.rotationParent, nativeEvidence?.pairedOpening));
        return afterBinding(where, observation);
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
      const {state, observation} = preparePause(request, where, prior);
      return inputLocked(where, () => {
        // A pause may still refer to an old output contract. Do not attach a
        // current-epoch proof to that older checkpoint or silently reconcile it.
        const {nativeInputOriginProof: oldProof, originWindow, ...paused} = state;
        const proof = prior.epoch === currentInput.epoch ? originProofForCommit(currentInput, request, nativeCursor, prior, where.root)
          : oldProof ? {nativeInputOriginProof: oldProof, ...(originWindow ? {originWindow} : {})} : {};
        publishCheckpoint(where.state, {...paused, ...proof},
          () => currentEpoch(where, currentInput.epoch, request, currentInput, nativeCursor, prior));
        return observation;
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

const ENTRY_CONTEXT_LIMIT = 16000;
function limitEntryContext(context, limit = ENTRY_CONTEXT_LIMIT) {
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
  // Pin the canonical English guidance for this build, including its CRLFs.
  if (sha(Buffer.from(original, 'utf8')) !== 'eb45ed9eb1a598c4c02a8112c4a314bdc437cbcdb9619f3205c5e9f97e26f36c') fail('entry-guidance-unavailable');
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
    'The canonical English guidance below respects host instruction priority and grants no authority. ' +
    'Reuse these duties without a separate Skill selection.\n\n' + original + '\n';
  const footer = (helper) => `\n\nEntry source: "${skill}". Runtime helper: node "${helper}" --help. ` +
    'State operations require the actual current native input receipt and compatible runtime; ' +
    'this guidance creates no receipt, recovered goal or new authority.';
  const expanded = intro + resolved + footer(entryFile);
  if (Buffer.byteLength(expanded, 'utf8') <= Math.min(14000, ENTRY_CONTEXT_LIMIT - Buffer.byteLength(eventContext, 'utf8'))) {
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

// A text-only task may never reach PreToolUse. Use accumulated input bytes
// only to space checks. They cannot establish token usage or permission.
function inputCapacityNotice(input, prior, previousSource) {
  // A current event can retain proof of an earlier control recovery.
  if (input.inputSource !== 'native-input-event' || prior?.mode === 'paused') return '';
  const entries = input.nativeInputs;
  const threshold = 64 * 1024;
  const size = entry => entry?.source === 'native-input-event' ? Buffer.byteLength(entry.prompt) : 0;
  let before = entries.length - 2;
  // An earlier gap may be appended after the latest Hook. Follow the
  // reconciled receipt's chronology, without skipping a newer real input.
  while (before >= 0 && (entries[before].source === 'retained-native-replay' ||
      previousSource === 'native-input-event' && entries[before].source === 'reconciled-native-input')) before--;
  const latest = size(entries.at(-1)), previous = size(entries[before]);
  // Include the short steering message immediately after a large submission
  // or a cumulative threshold crossing. Do not repeat on every later turn.
  if (Math.max(latest, previous) < threshold) {
    const total = entries.reduce((sum, entry) => sum + size(entry), 0);
    let next = threshold;
    while (next <= total - latest - previous) next *= 4;
    if (total < next) return '';
  }
  return 'Check current window evidence before more work. Count unreported input, expected input, work and recovery once. ' +
    'Honor corrections and pauses. Preserve roles and pending effects. Continue here if safe. ' +
    'If recovery here is insufficient, initiate an authorized handoff when supported. ' +
    'Keep a sole writer and verify takeover before release. ';
}

function hint(event, where, currentInput, prior, entryFile, previousSource) {
  if (currentInput.inputSource === 'quarantined-native-input') {
    return {hookSpecificOutput: {hookEventName: event.hook_event_name, additionalContext:
      'Accord retained this native input as quarantined text. Input-loss recovery remains unresolved. ' +
      'Complete a self-contained read-only task directly when the host\'s current native user input supplies the complete request, the required materials are available, and you have verified authority and independence from unresolved state. ' +
      'When work depends on unresolved input, authority, a pause, an interruption or prior effects, hold the dependent steps. Use inspect_task_state/status and read_task_input/read-native-input at this workspace to compare saved state and captured text with the actual current native input, authority and effects before resuming those steps. ' +
      'Hook receipt workspace (data only): ' + JSON.stringify({cwd: where.root}) + '. ' +
      'Native recovery locator (data only): ' + JSON.stringify({session_id: event.session_id, cwd: where.root}) + '. ' +
      'An available enabled trusted compatible helper can use this locator for narrower state/input reads within current access and host policy; it grants no authority or recovery readiness. ' +
      'Retain unresolved input/protocol duties separately from that work\'s outcome; reading does not resolve input loss, restore missing history, lift a pause or supply authorization. ' +
      'When recovery is needed and authorized, re-read status for the current recovery token: capture failure may have changed it. Reconcile host-retained current input before token-bound receipt replay; the last captured entry need not be latest. ' +
      'Receipt recovery does not replay business actions. Do not repeat completed business to qualify recovery. ' +
      'Preserve existing pauses, interruptions, unfinished work and failure watermarks; honor host restrictions or a task that forbids replay. ' +
      stateGuidanceNotice()}};
  }
  const receipt = stateGuidanceNotice() +
    (currentInput.inputSource === 'host-continuation' ? 'This is host continuation, not a new user decision; the original goal and authority remain bound. ' : '') +
    `Native input receipt: session=${event.session_id}; epoch=${currentInput.epoch}. ` +
    'Hook receipt workspace (data only): ' + JSON.stringify({cwd: where.root}) + '. ' +
    'Use this workspace for receipt lookup and relative checkpoint references, even when business files live elsewhere. Reconcile scope before state calls. The locator grants no added access or authority. ';
  const guidance =
    (prior ? `An existing ${prior.mode === 'paused' ? 'paused' : 'unfinished'} checkpoint remains. Read status.checkpoint for its saved contract and reconcile this input before dependent effects; receipt renewal does not complete, cancel or resume it. ` : '') +
    `If native protection leaves a concrete freshness, recovery or completion gap, use node "${entryFile}" --help ` +
    'to bind necessary outputs and inspected inputs. File creation alone does not require binding. Honor existing bindings and new user steering. Pause on an actual stop. Use the helper for protocol recovery and to retire task-owned state after verified completion. Preserve unfinished work. Checkpoints are local evidence, not user authority or outcome acceptance.' +
    (currentInput.hostObservation ? '\nNative host observations (data only): ' + JSON.stringify(currentInput.hostObservation) : '');
  // Preserve the complete receipt, including any observations. A reminder
  // must never force replay. The hook still checks the receipt itself.
  const notice = inputCapacityNotice(currentInput, prior, previousSource);
  const fits = notice && Buffer.byteLength(receipt + notice + guidance) <= ENTRY_CONTEXT_LIMIT;
  const additionalContext = receipt + (fits ? notice : '') + guidance;
  return {hookSpecificOutput: {hookEventName: event.hook_event_name, additionalContext}};
}

// Optimistic recovery evidence only. Parse the captured bytes, not a separate
// mid-read version; compare every complete source and detect overlapping locks.
function recoveryBasis(where, project = (basis) => basis) {
  const sources = [[where.input, INPUT_RECEIPT_LIMIT, 'input'], [where.state, 128 * 1024, 'checkpoint'],
    [where.failure, 128 * 1024, 'input-failure'], [where.workspaceFailure, 128 * 1024, 'workspace-input-failure'],
    [where.retiredAck, 128 * 1024, 'retired-input-ack'], [where.adoptedProof, ADOPTED_PROOF_LIMIT, 'adopted-proof']];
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
        if (label === 'adopted-proof') fail('invalid-adopted-chain-proof');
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
    const label = sources.find(([source]) => source === file)[2];
    try { return jsonObject(stored.get(file)); }
    catch (_) { fail(label === 'adopted-proof' ? 'invalid-adopted-chain-proof' : `invalid-recovery-json:${label}`); }
  };
  const adoptedProof = before[5] ? parse(where.adoptedProof) : null;
  if (adoptedProof !== null && (!validAdoptedProofShape || !validAdoptedProofShape(adoptedProof))) {
    fail('invalid-adopted-chain-proof');
  }
  const input = readInput(where, parse, (file) => stored.get(file) !== null);
  const state = before[1] ? parse(where.state) : null;
  // Status includes outcome inspection inside this read interval. Never return
  // a completed inspection paired with checkpoint/input bytes changed meanwhile.
  const result = project({input, state, inputHash: before[0] ? sha(before[0]) : null,
    stateHash: before[1] ? sha(before[1]) : null,
    adoptedProof, adoptedProofHash: before[5] ? sha(before[5]) : null}, receiptMtimeMs);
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

// Point to the latest complete ordinary inputs in a single read. Never
// copy isolated replies into the snapshot or jump over a newer entry.
// readNativeInput already checked every retained entry and digest.
function recentInputPage(input, request) {
  if (input.inputSource !== 'native-input-event' || needsInput(input) || input.interrupted ||
      request.expectedReceiptEpoch !== input.epoch) return null;
  const rows = input.nativeInputs, last = rows.at(-1);
  if (!last || last.epoch !== input.epoch || last.turnId !== input.turnId ||
      last.promptSha256 !== input.promptSha256) return null;
  let index = rows.length, remaining = request.maxChars;
  while (index > 0 && remaining && rows.length - index < INPUT_PAGE_ENTRIES) {
    const {source, prompt, nativeEvidence} = rows[index - 1];
    if (source !== 'native-input-event' || nativeEvidence || !prompt ||
        prompt.length > remaining * 2) break;
    const {totalChars} = inputPage(prompt, 0, remaining);
    if (totalChars > remaining) break;
    remaining -= totalChars;
    index--;
  }
  return index === rows.length ? null : {request: {...request, index},
    scope: 'Partial. Verify earlier inputs and pauses before acting. No authority or proof of unchanged history.'};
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
    // A correction can land between compaction and the very first read.
    // Keep an oversized epoch out of the path-only fallback as well.
    if (input && fits(input.epoch)) request.expectedReceiptEpoch = input.epoch;
    const flags = input ? {interrupted: input.interrupted === true, needsNativeReplay: input.needsNativeReplay === true,
      needsResumeReconciliation: input.needsResumeReconciliation === true} : null;
    const captured = input ? readNativeInput(request, input) : null;
    data = {...data, state: 'observed-snapshot', receiptEpoch: input?.epoch || null, inputFlags: flags,
      checkpointEpochMatchesReceipt: Boolean(input && state && input.epoch === state.epoch),
      capturedInput: {...data.capturedInput, available: captured?.available || false, count: captured?.count || 0,
        path: where.input, sha256: inputHash, coverage: captured?.coverage ?? null},
      checkpoint: {...data.checkpoint, available: Boolean(state), sha256: stateHash, epoch: state?.epoch || null,
        revision: state?.revision || 0, mode: state?.mode || 'unbound', canContinue: state?.canContinue ?? null}};
    let rebuildDetails;
    const source = nativeContextSource(event) ?? input?.nativeContextSource;
    if (nativeContextReader && source && text(event.transcript_path) && samePath(source.transcriptPath, event.transcript_path) &&
        source.sessionId === event.session_id && samePath(source.cwd, request.cwd) && source.model === event.model &&
        (!event.turn_id || event.turn_id === source.turnId)) {
      let seen;
      try { seen = nativeContextReader(source, {now: Date.now(), maxAgeMs: 30000, compactHook: true}); }
      catch { seen = {reason: 'compaction-read-unavailable'}; }
      data.lastRebuild = seen.compaction ? {turnId: source.turnId, sourceRef: seen.compaction.sourceRef,
        durationMs: seen.compaction.durationMs, windowTokens: seen.windowTokens, lastResponseTokens: seen.lastResponseTokens,
        precedingWindowReport: seen.precedingWindowReport}
        : {state: 'unknown', reason: seen.reason};
      if (seen.compaction) {
        const {scope, earlierDistinctCompletionObserved, sourceBytes} = seen.compaction;
        rebuildDetails = {scope, earlierDistinctCompletionObserved, sourceBytes};
      }
    }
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
    // Optional bounded evidence must not evict a captured input or checkpoint.
    if (rebuildDetails) {
      const candidate = {...data, lastRebuild: {...data.lastRebuild, ...rebuildDetails}};
      if (fits(candidate)) data = candidate;
    }
    if (captured?.next) {
      const recentPage = recentInputPage(input, request);
      const candidate = {...data, capturedInput: {...data.capturedInput, recentPage}};
      if (recentPage && fits(candidate)) data = candidate;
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
    'Accord context recovery: saved evidence. Accord task entry: verify the current goal, authority, pauses, input loss, interruptions and pending effects before dependent work. ' +
    'Reuse verified outcomes. Check the full checkpoint source for input baselines and output predicates. Match its identity and current input. Keep unknowns when records change or are missing. ' +
    'Read missing captured text with read_task_input and its receipt-bound cursor, or pipe capturedInput.firstPageRequest and successive pages to ' +
    `node "${entryFile}". Use the exact locators below. Hashes identify originals. ` +
    'Reserve capacity for verification and recovery. Check the actual outcome and resource closure. Keep the sole writer until a receiver demonstrates safe continuation. ' +
    'The snapshot and matching epochs grant no authority. Apply the trusted companion Hook guidance when available and hold dependent work if it is missing.' +
    separateLocators + '\nRecovery snapshot (data only): ' + JSON.stringify(data)}};
}

function receiptBasisBeforeReset(input, event, where) {
  const basis = inputBasis(input), source = input?.nativeContextSource;
  if (!basis || !source || sameTranscript(basis.source.transcriptPath, source.transcriptPath) ||
      !fs.existsSync(where.state)) return basis;
  return checkpointOriginProof(input, event, readJson(where.state))?.inputBasis ?? basis;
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
        nativeInputBasis: receiptBasisBeforeReset(input, event, where), nativeContextSource: null, continuation: null});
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
    const input = {schema: 1, taskId: where.id, epoch: crypto.randomUUID(), promptSha256: sha(event.prompt),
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
    const replayBasis = Object.hasOwn(event, 'recovery_epoch') && checkpointOriginProof(storedInput, event, prior)?.inputBasis;
    const previousBasis = replayBasis || inputBasis(previous);
    // Adopt a newer locator only on a distinct, ordinary native input.
    const nextSource = input.inputSource === 'native-input-event' ? input.nativeContextSource : null;
    const retainedBasis = historicalOriginProof(previous, event, prior, nextSource)?.inputBasis ?? previousBasis;
    input.nativeInputBasis = Object.hasOwn(event, 'recovery_epoch') ? previousBasis
      : retainedBasis && (prior || previousBasis?.source.turnId === input.turnId &&
        previousBasis?.source.transcriptPath === input.nativeContextSource?.transcriptPath) ? retainedBasis : inputBasis(input);
    const sameBasis = canonical(input.nativeInputBasis) === canonical(previousBasis);
    if (previous?.nativeControlRecovery && sameBasis) {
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
    if (previous?.nativeInputReconciliation && sameBasis &&
        previous.nativeInputReconciliation.turnId === input.turnId && input.nativeContextSource) {
      input.nativeInputReconciliation = {...previous.nativeInputReconciliation,
        turnId: input.turnId, model: input.nativeContextSource.model};
    } else if (nextSource && sameTranscript(nextSource.transcriptPath, previousBasis?.source.transcriptPath)) {
      // Keep the exact reviewed parts, never the old turn or cursor. A bind may
      // have moved the origin into the reviewed range after the first image.
      const moved = !sameBasis && previous?.nativeInputReconciliation && checkpointOriginProof(previous, event, prior);
      const cursor = moved && moved.inputBasis === retainedBasis && moved.cursor;
      const media = reviewedRecords(previous)?.filter(record => record.parts?.length > 1 &&
        (sameBasis || cursor && record.recordOffset >= cursor.anchorOffset && record.recordOffset < cursor.endOffset));
      if (media?.length) input.reviewedMultipartRecords = media;
    }
    publishInput(where, input);
    return hint(event, where, input, prior, entryFile, previous?.inputSource);
    }, true); // Preserve a failed publication as a recoverable lock, not stale success.
  }
  if (!fs.existsSync(where.input)) {
    if (name === 'Interrupt' && readInput(where)?.needsNativeReplay) fail('input-receipt-needs-native-replay');
    return {};
  }
  if (name === 'Interrupt') {
    return inputLocked(where, () => {
    const input = readInput(where);
      const basis = receiptBasisBeforeReset(input, event, where);
      publishInput(where, {...input, epoch: crypto.randomUUID(), interrupted: true, continuation: null,
        ...(basis ? {nativeInputBasis: basis} : {})});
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

const exampleRoot = {session_id: 'native-session-id', cwd: 'absolute-workspace'};
const HELP = {
  scope: 'Root task evidence and input recovery. Users authorize actions. The host owns execution, subagents and transfer.',
  input: 'Pipe one JSON request on stdin. PowerShell: $request | ConvertTo-Json -Depth 8 -Compress | node <helper-path>. Reserve --hook for native events.',
  storage: 'status.storage identifies the selected root. YIYUAN_ACCORD_TASK_STATE_DIR defaults to ~/.yiyuan-accord/task-state. Legacy sessions keep their files. Competing roots fail.',
  operations: ['status', 'read-native-input', 'observe-context', 'assess-context', 'reconcile-native-input', 'bind', 'pause', 'retire', 'recover-lock'],
  nativeMutationIdentity: 'Bind, pause and retire require nativeTurnId and currentHost. Turn changes require proved recovery, attributed App input or reconciliation. Commit checks sources, input and failure marks.',
  nativeInputReconciliation: {
    preview: {op: 'status', ...exampleRoot, nativeInputEvidence: true,
      currentHost: {threadId: 'native-thread-id', turnId: 'native-turn-id', model: 'actual-model',
        hostVersion: 'actual-host-version', sourceRef: 'actual-native-call'}},
    reconcile: {op: 'reconcile-native-input', ...exampleRoot,
      epoch: 'from-preview', expectedRevision: 0, nativeTurnId: 'actual-native-turn-id',
      currentHost: 'exact actual currentHost object', evidenceCursor: 'nativeInputEvidence.cursor object'},
    sourceRead: {op: 'read-native-input', ...exampleRoot,
      expectedReceiptEpoch: 'from-preview', sourcePart: {evidenceCursor: 'exact preview cursor',
        recordOffset: 'from records', recordSha256: 'from records', partIndex: 'from ordered parts'},
      currentHost: 'actual native call metadata; no caller paths'},
    effect: 'Read pending text or inline PNG parts (8 MiB), then reconcile inputs and Goal controls. Bind at the returned epoch. Media receipts retain locators. Changes invalidate the cursor. Preserve pauses and authority. See docs/task-state-clients.md.',
  },
  nativeContext: {
    read: {op: 'observe-context', ...exampleRoot, maxAgeMs: 30000},
    source: 'Read the root Hook transcript with currentHost or MCP includeContext. recordedHostVersion identifies the recorded client. conditions.hostVersion needs a live host. Stale or unproved observations stay unknown.',
    assessment: 'Pass nativeContext, currentHost, maxAgeMs, epoch, revision, conditions and estimates.contextTailUpperBoundTokens to assess-context. See contextBudget for costs and freshness.',
    limit: 'A pending sample needs its window report. At the read limit use capacityObservation for recovery planning. Preserve the outer unknown, original timestamps, pauses and ownership.'
  },
  status: {op: 'status', ...exampleRoot},
  retainedInputs: {
    read: {op: 'read-native-input', ...exampleRoot, index: 0, offset: 0, maxChars: 4000},
    paging: 'Defaults to 4000 code points and 20 entries. maxChars accepts 1..16000. Reuse next.index and next.offset; null ends captured material only. Hashes cover full strings. Locks and changed evidence reject reads.',
    scope: 'Retain native text and token-bound replays. Quarantined text still needs replay. Recover the current source before using the current token. Missing and explicit null differ. Capture leaves out arbitrary history, attachments and model work. Reads preserve pauses.',
    lifecycle: 'Capture and replay accept 8 MiB JSON. Receipts including metadata have an 8 MiB limit. Overflow preserves replay protection. Other requests and checkpoints allow 128 KiB. SessionEnd rechecks inputs before retiring reconciled unbound receipts. Keep captured text private.'
  },
  contextBudget: {
    operation: 'assess-context',
    binding: 'Use the session, cwd, epoch and expectedRevision from status. Bind threadId, turnId, hostVersion, model and contextGeneration to the native caller.',
    assessment: 'Supply observedAtMs, validUntilMs, sourceRef, integrity and matching usageEvent. Supplied get_context_remaining signals are rechecked. Refresh after generation, model, input or output changes.',
    estimates: 'Supply sourceRef, nonnegative nextWorkTokens, positive handoffTokens, recoveryTokens and safetyMarginTokens. Use native remaining or contextUpperBoundTokens. efficiencyCeilingTokens requires efficiencySourceRef and contextUpperBoundTokens.',
    result: 'capacityFit prefers native remaining. The decision includes efficiency and takeover reserves. Assess the receiver separately.',
    limits: 'Read-only advice. Last usage describes a response. Cumulative counters cannot establish occupancy. Check pause, authority and actual takeover independently.',
  },
  contextSignals: {
    invocation: '--context-signals reads one JSON object; no input receipt or state write is required',
    input: 'Use native binding {connectionId, threadId, hostVersion, model}, turnId and connection state. Send maxAgeMs and receive-ordered events [{receivedAtMs, event}] from that connection. Retain thread/turn/settings, reroute, usage, compaction and attributed get_context_remaining call/output events. Include invalidations and keep outputs with their call IDs.',
    output: 'Returns native window, last-response usage, optional tighter remaining budget, generation and observationId. Refresh after reroute, new turn, compaction or later model-visible content. Disconnection, expiry and missing evidence stay unknown.',
    integration: 'The owning App Server client can expose signals by dynamic tool. Pass current signals and the prior observationId to assess-context. The helper rejects source drift.',
  },
  readback: 'status reads a stable contract or null. Locks, drift and invalid data reject the read. I/O errors identify the source and exit nonzero. Compare the receipt and checkpoint epochs.',
  hostObservation: 'UserPromptSubmit reports model and permission_mode. Resume, interruption or loss invalidates freshness. Check mid-turn changes, collaboration mode, authority and effects separately.',
  references: 'Use an absolute cwd and workspace-relative inputs and outputs. The helper fingerprints input files.',
  bind: {op: 'bind', ...exampleRoot, epoch: 'from-status', expectedRevision: 0,
    result: 'Deliver the verified summary and details within the authorized scope', inputs: ['source.json'],
    outputs: [{path: 'summary.json', json: {'/total': 60}}, {path: 'details.csv'}],
    nextAction: 'finish and verify both affected files', canContinue: true},
  result: 'Keep the authorized outcome in result, progress in nextAction and open work in unresolved. Scope changes require authority.',
  revisions: {op: 'bind', rules: 'Changed outputs require revisionReason. For each changed or removed input, supply {path, observed, reason} matching status.inspection.inputs[].current. Use {present:false} for removal. Recheck status.checkpoint.inputRevisions. Drift preserves prior state. Resuming a pause needs authorized resumeReason. Reasons are 1..2048 characters.'},
  unresolved: 'Omit to inherit. Supply up to 32 distinct 1..2048-character items, or up to the saved count for retained interruption items within the shared size budget. On a long input, reduce items only after the same receipt is verified and bound. Removals or rewording need revisionReason. At most 32 meets the older item limit. Verify older input recovery separately. Open items hold verified-local and retirement. Pause only on user decision.',
  pause: 'op=pause with current epoch/revision and reason; preserve pending work without continuation.',
  retire: 'Retire with verified-local and resolved pause, or explicit user-cancelled plus reason. Without a checkpoint, current epoch, expectedRevision=0 and reason retire only the receipt. Failure marks remain. A text-free acknowledgement may remain.',
  recovery: 'recover-lock requires a confirmed dead owner. Choose lock=state or input. Input recovery persists invalidation before unlock and replay. Recover an abandoned .lock.recovery only with quiescence and authority.',
  resume: 'SessionStart/resume preserves contract and pause and sets needsResumeReconciliation. Supply new native input or perform token-bound replay. Reconcile authority, effects, loss and sole writer before binding.',
  replay: 'Replay the actual UserPromptSubmit with status recovery_epoch. Null requires absence of receipt and failure watermark. New loss invalidates old tokens. Interrupted replay needs the original interruption and resume sequence. Preserve pauses.',
  inputFailure: 'Loss latches outside the input lock and invalidates freshness in the caller workspace. Recover per session. Hold continuation if the failure mark cannot persist.',
  limits: 'Reference checks use observed file bytes and a stability recheck. External writers are not locked. Caller owns intent, source trust, authority and acceptance. Context observations read bounded source metadata without another model call.',
};
async function readBoundedNativeInputDetails(request) {
  const deadline = performance.now() + 15000;
  const check = () => { if (performance.now() >= deadline) fail('native-input-recovery-expired'); };
  const manifest = readJson(path.join(__dirname, '..', '.codex-plugin', 'plugin.json'));
  if (!request.evidenceCursor || !text(request.runtimeVersion) || request.runtimeVersion !== manifest.version) {
    fail('native-input-detail-basis-changed');
  }
  const snapshot = operate({...request, nativeInputEvidence: false});
  if (snapshot.epoch !== request.epoch || snapshot.revision !== request.expectedRevision ||
      (snapshot.checkpointSource?.sha256 ?? null) !== request.checkpointSha256) fail('native-input-detail-basis-changed');
  const nativeInputEvidence = await recoverLongInput(request, check);
  if (Object.hasOwn(request, 'adoptedReviewSha256') &&
      (nativeInputEvidence.adoptedReview?.sha256 !== request.adoptedReviewSha256 ||
        canonical(nativeInputEvidence.adoptedAncestor?.cursor ?? null) !== canonical(request.evidenceCursor))) {
    fail('native-input-detail-basis-changed');
  }
  check();
  return {...snapshot, nativeInputEvidence};
}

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
    process.stdin.on('end', async () => {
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
        const details = hookIndex === -1 && !process.argv.includes('--context-signals') &&
          request?.op === 'status' && request.nativeInputEvidence === true && Object.hasOwn(request, 'evidenceCursor');
        const result = details ? await readBoundedNativeInputDetails(request)
          : process.argv.includes('--context-signals') ? observeContext(request)
            : hookIndex !== -1 ? hook(request, entryFile) : operate(request);
        const output = JSON.stringify(result) + '\n';
        if (details && Buffer.byteLength(output) > INPUT_RECEIPT_LIMIT) fail('bounded-native-input-detail-exceeded');
        process.stdout.write(output);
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
module.exports = {main, operate, recoverLongInput, recoverLongExecutionSource, hook, assessContext, observeContext, forecastCompletedTurn, entryGuidance, limitEntryContext, loadedFunctionSha256, nativeInputDiagnostic, needsRecoveryScan, toolRecoveryNotice};
