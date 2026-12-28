'use strict';

// Bounded state and explicit task-execution tools on one existing stdio MCP.
// State reads do not dispatch work; the shared observer protects owned execution.
// Codex supplies call metadata separately from model-chosen tool arguments.
const path = require('node:path');
const fs = require('node:fs');
const crypto = require('node:crypto');
const {TextDecoder} = require('node:util');
const {operate, recoverLongInput, loadedFunctionSha256, nativeInputDiagnostic, needsRecoveryScan, toolRecoveryNotice} = require('./task-checkpoint.cjs');
const {TOOL: EXECUTION_TOOL, CATALOG_TOOL, createNativeTaskExecution, inspectExecutionOwnership, collectWorkspaceCwdHints} = require('./native-task-execution.cjs');

const PROTOCOL = '2025-06-18';
const MAX_FRAME = 128 * 1024;
const MAX_RESULT = 128 * 1024;
const MAX_BIND_RECOVERY_SCOPES = 64;
const MAX_GRAPH_RESULT = 32 * 1024;
const MAX_GRAPH_TEXT_PREVIEW = 256; // JSON-encoded bytes, including quoting.
const TOKEN_BOUND = {type: 'integer', minimum: 0, maximum: Number.MAX_SAFE_INTEGER};
const SHA256_SCHEMA = Object.freeze({type: 'string', pattern: '^[a-f0-9]{64}$'});
const CURSOR_SCHEMA = {type: 'object', properties: {
  sourceId: {type: 'string'}, headSha256: SHA256_SCHEMA,
  anchorOffset: TOKEN_BOUND, endOffset: TOKEN_BOUND,
  prefixSha256: SHA256_SCHEMA,
  signalsSha256: SHA256_SCHEMA,
}, required: ['sourceId', 'headSha256', 'anchorOffset', 'endOffset', 'prefixSha256', 'signalsSha256'], additionalProperties: false};
function validCursor(cursor) {
  return record(cursor) && Object.keys(cursor).sort().join(',') === CURSOR_SCHEMA.required.slice().sort().join(',') &&
    text(cursor.sourceId, 200) && Number.isSafeInteger(cursor.anchorOffset) && cursor.anchorOffset >= 0 &&
    Number.isSafeInteger(cursor.endOffset) && cursor.endOffset >= cursor.anchorOffset &&
    ['headSha256', 'prefixSha256', 'signalsSha256'].every(key => /^[a-f0-9]{64}$/.test(cursor[key]));
}
const CONTEXT_ASSESSMENT = Object.freeze({
  type: 'object',
  description: 'Assess one bounded next work span against a previously observed receipt epoch and context generation. Identity comes only from current native call metadata. Times and sourced estimates are caller evidence and are not refreshed by the adapter.',
  properties: {
    epoch: {type: 'string', minLength: 1, maxLength: 256,
      description: 'Exact receipt epoch returned by the prior inspection; a later input requires reassessment.'},
    expectedRevision: {...TOKEN_BOUND,
      description: 'Exact checkpoint revision returned by the same prior inspection; a later revision requires reassessment.'},
    contextGeneration: {...SHA256_SCHEMA,
      description: 'Exact context generation returned by the prior native context observation. Input, turn, model, host and compaction changes invalidate it.'},
    observedAtMs: {...TOKEN_BOUND, description: 'Original observation time for the caller evidence; never restamped.'},
    validUntilMs: {...TOKEN_BOUND, description: 'Original exclusive expiry for the caller evidence; never extended.'},
    sourceRef: {type: 'string', minLength: 1, maxLength: 2048,
      description: 'Inspectible source for the integrity and time claims.'},
    integrity: {type: 'string', enum: ['verified', 'degraded', 'unknown'],
      description: 'Inheritance completeness under the bound receipt and context conditions.'},
    estimates: {type: 'object', properties: {
      sourceRef: {type: 'string', minLength: 1, maxLength: 2048,
        description: 'Inspectible source or derivation for every token estimate below.'},
      contextTailUpperBoundTokens: {...TOKEN_BOUND,
        description: 'Upper bound for unaccounted context after the latest native response boundary.'},
      nextWorkTokens: {...TOKEN_BOUND, description: 'Upper bound for work until the next safe stop, excluding separately forecast input.'},
      anticipatedInputTokens: {...TOKEN_BOUND, description: 'Additional likely input before that stop. Count once and replace the forecast on arrival.'},
      handoffTokens: {type: 'integer', minimum: 1, maximum: Number.MAX_SAFE_INTEGER,
        description: 'Reserve for handoff preparation and takeover verification.'},
      recoveryTokens: {type: 'integer', minimum: 1, maximum: Number.MAX_SAFE_INTEGER,
        description: 'Reserve for failure recovery.'},
      safetyMarginTokens: {type: 'integer', minimum: 1, maximum: Number.MAX_SAFE_INTEGER,
        description: 'Additional uncertainty margin.'},
    }, required: ['sourceRef', 'contextTailUpperBoundTokens', 'nextWorkTokens', 'handoffTokens',
      'recoveryTokens', 'safetyMarginTokens'], additionalProperties: false},
  }, required: ['epoch', 'expectedRevision', 'contextGeneration', 'observedAtMs', 'validUntilMs', 'sourceRef',
    'integrity', 'estimates'], additionalProperties: false,
});
const OBSERVATION_EFFECT = 'The shared MCP handler may stop an existing owned execution and retain operation evidence when its source becomes invalid.';
const TOOL = Object.freeze({
  name: 'inspect_task_state',
  description: 'Read saved Accord task state. Use includeContext for native capacity observations or contextAssessment to check a planned work span. For omitted details, use the returned checkpoint source or detailRead helper and verify the digest. Current host identity comes from call metadata. Capacity advice leaves permission, completion and handoff decisions with their owners. ' + OBSERVATION_EFFECT,
  inputSchema: {type: 'object', properties: {cwd: {type: 'string', minLength: 1, maxLength: 4096,
    description: 'Absolute existing workspace directory. Reconcile the cwd in the native Hook receipt or recovery locators: it keys task state and is the base for checkpoint file references, which may differ from the directory containing business files. Caller-selected scope, not host-attested current cwd; do not silently substitute another scope.'},
    includeContext: {type: 'boolean', description: 'Also read current Hook-bound context counters. Defaults to false. At the input read limit, capacityObservation may contain a response-boundary sample for recovery planning while the outer observation remains unknown.'},
    includeNativeInputs: {type: 'boolean', description: 'Read bounded source evidence for captured-input coverage and pending native inputs; no receipt mutation.'},
    applicationGraph: {type: 'boolean', description: 'Show the reconciled task, files, open items and applicable next step. Previews can repeat. Check fileDetails for omissions and use ordinary inspection for full text.'},
    applicationGraphFocus: {type: 'string', minLength: 1, maxLength: 4096, description: 'With applicationGraph, use an exact saved workspace-relative path. This view shows task-level file links and omits open items.'},
    contextMaxAgeMs: {type: 'integer', minimum: 1, maximum: Number.MAX_SAFE_INTEGER,
      description: 'Requires includeContext or contextAssessment. Caller-selected age limit for the native response boundary; defaults to 30000 ms and does not extend caller evidence.'},
    contextAssessment: CONTEXT_ASSESSMENT},
    required: ['cwd'], additionalProperties: false},
  annotations: {readOnlyHint: false, destructiveHint: true, idempotentHint: false, openWorldHint: false},
});
const INPUT_TOOL = Object.freeze({
  name: 'read_task_input',
  description: 'Read saved input text pages, or a sourcePart selected from inspect_task_state(includeNativeInputs) or the long-bind media review by cursor/record offset/hash/part index. Source selection is mutually exclusive with index and requires expectedReceiptEpoch. It can read an original anchor or pending text/one inline PNG before reconciliation; wrapper paths and remote URLs are never fetched. Image content is transient, bounded to the existing 8 MiB native-input byte budget. Reading, byte coverage and Agent understanding are separate; no replay, receipt write, read-count gate or permission. ' + OBSERVATION_EFFECT,
  inputSchema: {type: 'object', properties: {
    cwd: TOOL.inputSchema.properties.cwd,
    index: {type: 'integer', minimum: 0, maximum: Number.MAX_SAFE_INTEGER, description: 'Captured input index; defaults to zero. Nonzero pagination requires expectedReceiptEpoch.'},
    offset: {type: 'integer', minimum: 0, maximum: Number.MAX_SAFE_INTEGER, description: 'Unicode code-point offset within that input; defaults to zero. Nonzero pagination requires expectedReceiptEpoch.'},
    maxChars: {type: 'integer', minimum: 1, maximum: 16000, description: 'Page character budget; defaults to 4000.'},
    sourcePart: {type: 'object', properties: {evidenceCursor: CURSOR_SCHEMA,
      recordOffset: TOKEN_BOUND, recordSha256: SHA256_SCHEMA, partIndex: TOKEN_BOUND},
      required: ['evidenceCursor', 'recordOffset', 'recordSha256', 'partIndex'], additionalProperties: false},
    reviewPage: {type: 'object', properties: {evidenceCursor: CURSOR_SCHEMA, recordIndex: TOKEN_BOUND},
      required: ['evidenceCursor', 'recordIndex'], additionalProperties: false,
      description: 'Next page of long-bind attachment locators. Use nativeInputEvidence.next unchanged with expectedReceiptEpoch. For compact locators select partIndex from zero through partCount minus one.'},
    expectedReceiptEpoch: {type: 'string', minLength: 1, maxLength: 256,
      description: 'Use the returned next cursor or prior inspection epoch to reject a changed input basis. This is a read condition, not a recovery token or authorization.'},
  }, required: ['cwd'], additionalProperties: false},
  annotations: {readOnlyHint: false, destructiveHint: true, idempotentHint: false, openWorldHint: false},
});
const OUTPUT_CHECK = Object.freeze({type: 'object', properties: {
  path: {type: 'string', minLength: 1, maxLength: 4096,
    description: 'Workspace-relative file to check. This tool never writes it.'},
  sha256: SHA256_SCHEMA,
  json: {type: 'object', description: 'JSON Pointer keys mapped to exact expected values.'},
}, required: ['path'], additionalProperties: false});
const OBSERVED_FILE = Object.freeze({type: 'object', properties: {
  present: {type: 'boolean'}, sha256: SHA256_SCHEMA,
}, required: ['present'], additionalProperties: false});
const FILE_OUTPUT_HINT = 'Bind needs at least one intended output path. The file need not exist yet. Never invent a path. For chat-only tasks without a checkpoint, keep pauses and next steps in chat.';
const MANAGE_TOOL = Object.freeze({
  name: 'manage_task_state',
  description: `Manage the root checkpoint for this native caller. Bind requires result, inputs, outputs, nextAction and canContinue. ${FILE_OUTPUT_HINT} Pause needs a checkpoint. Preserve pauses, recovery flags and pending effects. Verified completion requires output checks. On native-input-reconciliation-required, inspect with includeNativeInputs, review pending parts via read_task_input, reconcile-input with evidenceCursor and rebind at the new epoch. Same-turn bind supports a larger cancellable read. Use renew-input-origin to relocate a sealed origin or verify an adopted chain. For adopted chains, continue only while steps advance. Stop on failure or no progress. When observation.complete is true, inspect with includeNativeInputs, verify sources and effects, then bind with current epoch, revision and adoptedReview.sha256 as reviewedAdoptedHistorySha256. Check reviewAffectedWork.`,
  inputSchema: {type: 'object', properties: {
    cwd: TOOL.inputSchema.properties.cwd,
    action: {type: 'string', enum: ['bind', 'pause', 'retire', 'reconcile-input', 'renew-input-origin']},
    evidenceCursor: {...CURSOR_SCHEMA, description: 'Exact prior inspect nativeInputEvidence.cursor; benign later tool/assistant append is permitted, changed input/control or old bytes is rejected.'},
    reviewedDiscardedInputSha256: {...SHA256_SCHEMA,
      description: 'For rotationReview, read both originals by inputIndex at the current epoch. Reconcile them within user authority. Preserve the contract, pauses and pending effects. Pass rotationReview.discardedInput.recordSha256 for bind. The digest grants no permission.'},
    epoch: {type: 'string', minLength: 1, maxLength: 256,
      description: 'Current epoch from inspect_task_state. No automatic refresh.'},
    reviewedAdoptedHistorySha256: {...SHA256_SCHEMA,
      description: 'Check retained sources, displaced input and prior effects before using adoptedReview.sha256. Preserve the contract, pauses and pending effects.'},
    expectedRevision: {...TOKEN_BOUND,
      description: 'Current revision from inspect_task_state. No automatic refresh.'},
    result: {type: 'string', minLength: 1, maxLength: 16384,
      description: 'Required for bind. Authorized goal and scope. Keep progress in nextAction and pending effects in unresolved.'},
    inputs: {type: 'array', maxItems: 100, items: {type: 'string', minLength: 1, maxLength: 4096},
      description: 'Required for bind. List all protected inputs. Use [] for no protected inputs. Reconcile removals.'},
    outputs: {type: 'array', minItems: 1, maxItems: 100, items: OUTPUT_CHECK,
      description: 'Required for bind. Review and supply all output checks. They are not inherited.'},
    nextAction: {type: 'string', minLength: 1, maxLength: 16384,
      description: 'Required for bind. Next authorized action.'},
    canContinue: {type: 'boolean',
      description: 'Required for bind. True only for a safe, feasible, authorized step. This flag never requests a turn or drives automatic execution. Pause, cancellation and completion have separate controls.'},
    revisionReason: {type: 'string', minLength: 1, maxLength: 2048,
      description: 'Required for changed output checks and for removing or rewording saved unresolved items.'},
    inputRevisions: {type: 'array', maxItems: 100, items: {type: 'object', properties: {
      path: {type: 'string', minLength: 1, maxLength: 4096}, observed: OBSERVED_FILE,
      reason: {type: 'string', minLength: 1, maxLength: 2048},
    }, required: ['path', 'observed', 'reason'], additionalProperties: false}},
    unresolved: {type: 'array',
      items: {type: 'string', minLength: 1, maxLength: 2048},
      description: 'Omit to inherit. Limit 32 or the saved interruption count within the size limit. For long inputs, verify and bind the same receipt before reducing items. Older builds allow 32. Check recovery separately.'},
    resumeReason: {type: 'string', minLength: 1, maxLength: 2048,
      description: 'Only to lift a pause. Cite the authorization. Include revisionReason separately when required.'},
    reason: {type: 'string', minLength: 1, maxLength: 2048,
      description: 'Required for pause, unbound receipt retirement and user-cancelled retirement.'},
    disposition: {type: 'string', enum: ['user-cancelled'],
      description: 'Explicit cancellation disposition for retire only; it is a caller claim, not proof of a user decision.'},
  }, required: ['cwd', 'action', 'epoch', 'expectedRevision'], additionalProperties: false},
  // Retire can remove this task's own checkpoint and receipt. Other actions
  // still write checkpoint state, so this is intentionally not read-only.
  annotations: {readOnlyHint: false, destructiveHint: true, idempotentHint: false, openWorldHint: false},
});
const CLAIM_LIMIT = 'Native-call metadata is received context, not authentication or permission. The workspace is caller-selected. Saved state and canContinue do not prove current intent, freshness, completion, takeover or control of this thread. The state read writes no checkpoint, recorder main database or protocol state and dispatches no new task; SQLite read-only opens may still create or read WAL/SHM sidecar files. ' + OBSERVATION_EFFECT;
const INPUT_CLAIM_LIMIT = 'Saved text pages and bound native source parts are recorded data, not human origin, permission, complete history or work progress. PNG byte identity, image-content return and Agent understanding are separate. A read does not clear quarantine, resume a pause or authorize effects; reconcile current input and actual authority separately. ' + CLAIM_LIMIT;
const MANAGE_CLAIM_LIMIT = 'Only root checkpoint state can change under revision and input guards. Verify actual authority and effects independently of metadata, reasons and inspection. Bind reads declared files. Business writes, dispatch, input replay, lock recovery and host modes stay outside this operation. ' + OBSERVATION_EFFECT;
const record = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const text = (value, max = 200) => typeof value === 'string' && value.trim().length > 0
  && value.length <= max && !/[\u0000-\u001f\u007f]/u.test(value);
const own = (value, key) => Object.prototype.hasOwnProperty.call(value, key);

function validContextAssessment(value) {
  const keys = ['contextGeneration', 'epoch', 'estimates', 'expectedRevision', 'integrity', 'observedAtMs', 'sourceRef', 'validUntilMs'];
  const estimateKeys = ['contextTailUpperBoundTokens', 'handoffTokens', 'nextWorkTokens',
    'recoveryTokens', 'safetyMarginTokens', 'sourceRef'];
  const count = n => Number.isSafeInteger(n) && n >= 0;
  const estimates = value?.estimates;
  if (record(estimates) && own(estimates, 'anticipatedInputTokens')) {
    if (!count(estimates.anticipatedInputTokens)) return false;
    estimateKeys.unshift('anticipatedInputTokens');
  }
  return record(value) && Object.keys(value).sort().join(',') === keys.join(',')
    && text(value.epoch, 256) && /^[a-f0-9]{64}$/.test(value.contextGeneration)
    && count(value.expectedRevision) && count(value.observedAtMs) && count(value.validUntilMs)
    && text(value.sourceRef, 2048) && ['verified', 'degraded', 'unknown'].includes(value.integrity)
    && record(estimates) && Object.keys(estimates).sort().join(',') === estimateKeys.join(',')
    && text(estimates.sourceRef, 2048)
    && ['contextTailUpperBoundTokens', 'nextWorkTokens'].every(key => count(estimates[key]))
    && ['handoffTokens', 'recoveryTokens', 'safetyMarginTokens'].every(key => count(estimates[key]) && estimates[key] > 0);
}

function unavailableAssessment(reason, decision = 'unknown') {
  return {decision, capacityFit: 'unknown', sourceReleaseAllowed: false,
    scope: 'conditional-context-budget-only', reasons: [reason], windowTokens: null,
    remainingAfterReserves: null, efficiencyCeilingTokens: null};
}

function unavailable(reason) {
  return {schema: 'yiyuan-accord-native-state/v1', state: 'unavailable', reason, claimLimit: CLAIM_LIMIT};
}

function adoptedRecoveryHint(reason) {
  if (reason === 'native-adopted-parent-row-limit-exceeded') return {recoveryHint:
    'The checkpoint page exceeds the 250000-row limit. Preserve the checkpoint, pauses and pending effects. Do not retry unchanged inputs.'};
  if (reason === 'native-adopted-parent-step-required') return {recoveryHint:
    'Use renew-input-origin to verify the checkpoint page in steps. After receiptLocatedOnly, continue to parentProgress. Stop on failure or no progress. Preserve pauses and pending effects.'};
  if (reason === 'native-adopted-permission-delta-unverified') return {recoveryHint:
    'Mixed permission update. Verify permissions separately. Keep pauses and pending effects. Do not retry unchanged inputs.'};
  return reason === 'native-adopted-parent-range-exceeded' ? {recoveryHint:
    'No complete turn boundary fits the remaining 96 MiB read budget. Do not repeat renew-input-origin. Preserve the checkpoint, pauses and pending effects.'} : {};
}

function inspectionReason(error) {
  const code = error?.code || error?.message;
  return typeof code === 'string' && /^[A-Za-z][A-Za-z0-9_-]{0,95}$/.test(code)
    ? code : 'state-inspection-unavailable';
}

function nativeCallSource(params) {
  const meta = params._meta;
  const native = record(meta) && meta['x-codex-turn-metadata'];
  if (!record(native) || !text(meta.callId, 1024) || !text(native.thread_id)
      || !text(native.session_id) || !text(native.turn_id)) return null;
  return {kind: 'codex-mcp-request-metadata', callId: meta.callId,
    threadId: native.thread_id, sessionTreeId: native.session_id, turnId: native.turn_id,
    model: text(native.model, 200) ? native.model : null,
    hostVersion: text(native.codex_version, 100) ? native.codex_version : null};
}

function taskRelationGraph(value, refreshError, focus) {
  const graph = {schema: 'yiyuan-accord-relation-graph/v1', domain: 'application',
    state: 'unavailable', subject: null, sources: {}, nodes: [], edges: []};
  if (refreshError) return {...graph, reason: refreshError};
  const {source, workspace, checkpoint} = value;
  if (checkpoint.state !== 'observed') return {...graph, reason: checkpoint.reason};
  const snapshot = checkpoint.snapshot, saved = snapshot.checkpoint;
  const locator = snapshot.checkpointSource, evidence = snapshot.nativeInputEvidence;
  if (!saved || !locator || !path.isAbsolute(locator.path) || !/^[a-f0-9]{64}$/.test(locator.sha256)
      || !['active', 'paused'].includes(snapshot.mode) || typeof saved.result !== 'string'
      || typeof saved.nextAction !== 'string' || typeof saved.canContinue !== 'boolean'
      || !Array.isArray(saved.inputs) || !Array.isArray(saved.outputs)
      || !Array.isArray(saved.unresolved) || !saved.unresolved.every(item => typeof item === 'string')) {
    return {...graph, reason: 'checkpoint-unavailable'};
  }
  if (snapshot.inputReceipt?.present !== true || !snapshot.hostObservationCurrent
      || !snapshot.storedInputEpochReconciled || saved.epoch !== snapshot.epoch
      || !Number.isSafeInteger(snapshot.revision) || snapshot.revision < 1
      || snapshot.needsNativeReplay || snapshot.needsResumeReconciliation
      || evidence?.state !== 'observed' || !evidence.latestInputReconciled
      || !evidence.latestNativeInputsComplete || evidence.currentTurnId !== source.turnId
      || evidence.currentModel !== source.model) {
    return {...graph, reason: evidence?.state === 'unknown' ? evidence.reason : 'native-input-not-current'};
  }
  const inspected = snapshot.inspection?.status;
  const ownership = value.executionOwnership || null;
  const writerOwnership = !ownership ? null
    : ownership.state === 'unavailable' ? 'unknown'
    : ownership.writerOwnership;
  const blocksNext = writerOwnership === 'delegated' || writerOwnership === 'unknown';
  const nextApplicable = snapshot.mode === 'active' && saved.canContinue === true
    && inspected !== 'stale-inputs' && inspected !== 'inspection-unavailable'
    && !blocksNext;
  const state = snapshot.mode === 'paused' ? 'paused' : nextApplicable ? 'active' : 'held';
  const task = 'task:' + source.threadId;
  const checkpointRef = pointer => ({source: 'checkpoint', pointer});
  const nativeRef = pointer => ({source: 'native', pointer: '/checkpoint/snapshot/inspection' + pointer});
  const nodes = [{id: task, kind: 'task', labels: {kind: ['task'], state: [state]},
    properties: {state, mode: snapshot.mode, inspection: inspected,
      ...(writerOwnership ? {writerOwnership} : {})}, sourceRefs: [
      checkpointRef('/mode'), checkpointRef('/canContinue'), nativeRef('/status'),
      ...(writerOwnership ? [{source: 'native', pointer: '/executionOwnership/writerOwnership'}] : []),
    ]}];
  const edges = [];
  const connect = (kind, key, type, text, pointer, label) => {
    const id = kind + ':' + source.threadId + key;
    const sourceRefs = [checkpointRef(pointer)];
    nodes.push({id, kind, labels: {kind: [kind], state: [label]}, properties: {text}, sourceRefs});
    edges.push({from: task, type, to: id, properties: {}, sourceRefs});
  };
  connect('goal', '', 'has-goal', saved.result, '/result', 'bound');
  if (focus === undefined) {
    for (const [index, item] of saved.unresolved.entries()) {
      const key = ':' + crypto.createHash('sha256').update(item.trim()).digest('hex');
      connect('open-item', key, 'has-open-item', item, '/unresolved/' + index, 'open');
    }
  }
  if (nextApplicable) connect('next-action', '', 'has-next-action', saved.nextAction, '/nextAction', 'saved');
  const subject = {threadId: source.threadId, turnId: source.turnId,
    workspace: workspace.cwd, epoch: snapshot.epoch, revision: snapshot.revision};
  const sources = {checkpoint: {locator: locator.path, sha256: locator.sha256},
    native: {locator: 'codex-mcp-call:' + source.callId}};
  const focusSide = focus === undefined ? null : ['inputs', 'outputs'].find(side =>
    saved[side].some(file => file.path === focus));
  if (focus !== undefined && !focusSide) {
    return {...graph, reason: 'application-graph-path-not-bound', subject, sources};
  }
  const inputBasis = inspected === 'stale-inputs' ? 'review-required'
    : inspected === 'inspection-unavailable' || !inspected ? 'unknown' : 'current';
  const files = [];
  for (const [side, kind, relation] of [
    ['inputs', 'protected-input', 'uses-protected-input'],
    ['outputs', 'required-output', 'requires-output'],
  ]) {
    for (const [index, file] of saved[side].entries()) {
      if (side === focusSide && file.path !== focus) continue;
      const id = kind + ':' + source.threadId + ':' + crypto.createHash('sha256').update(file.path).digest('hex');
      const pointer = '/' + side + '/' + index;
      const observation = snapshot.inspection?.[side]?.[index];
      const fileState = taskFileState(side, observation);
      const declared = checkpointRef(pointer);
      const properties = {path: file.path, state: fileState,
        ...(observation?.stable ? {current: observation.current} : {}),
        ...(side === 'inputs' ? {baseline: file.observed} : {inputBasis})};
      const sourceRefs = [declared];
      if (observation) {
        sourceRefs.push({source: 'native', pointer: '/applicationGraph/sources/native/fileChecks' + pointer});
      }
      if (side === 'outputs' || !observation) sourceRefs.push(nativeRef('/status'));
      files.push({side, index, observation,
        node: {id, kind, labels: {kind: [kind], state: [fileState]}, properties, sourceRefs},
        edge: {from: task, type: relation, to: id, properties: {}, sourceRefs: [declared]}});
    }
  }
  const withFiles = (visible, {taskNodes = nodes, shortened = 0} = {}) => {
    const omitted = files.length - visible.length;
    const fileChecks = {inputs: {}, outputs: {}};
    for (const {side, index, observation} of visible) {
      if (observation) fileChecks[side][index] = observation;
    }
    return {...graph, state: 'observed', subject,
      sources: {...sources, native: {...sources.native, fileChecks}},
      nodes: [...taskNodes, ...visible.map(file => file.node)],
      edges: [...edges, ...visible.map(file => file.edge)],
      ...(shortened ? {textDetails: {state: 'preview-bounded-result', shortened}} : {}),
      ...(omitted ? {fileDetails: {state: 'omitted-bounded-result', omitted}} : {})};
  };
  const bytesOf = value => Buffer.byteLength(JSON.stringify(value));
  const fits = result => bytesOf(result) <= MAX_GRAPH_RESULT;
  const observed = withFiles(files);
  if (fits(observed)) return observed;
  const selected = focus === undefined ? [] : files.filter(file => file.node.properties.path === focus);
  const selections = [files];
  if (files.length > selected.length) {
    const compact = withFiles(selected);
    if (fits(compact)) return compact;
    selections.push(selected);
  }
  function preview(limit) {
    let shortened = 0;
    const taskNodes = nodes.map(node => {
      const {text, ...properties} = node.properties;
      if (text === undefined || bytesOf(text) <= limit) return node;
      let end = 0, bytes = 2;
      for (const character of text) {
        bytes += bytesOf(character) - 2;
        if (bytes > limit) break;
        end += character.length;
      }
      shortened += 1;
      return {...node, properties: {...properties, textPreview: text.slice(0, end)}};
    });
    return {taskNodes, shortened};
  }
  const normal = preview(MAX_GRAPH_TEXT_PREVIEW);
  for (const visible of selections) {
    const result = withFiles(visible, normal);
    if (fits(result)) return result;
  }
  // A retained interruption can add more open items than one bind allows.
  // Measure the exact outline with empty JSON strings. Keep every edge and
  // source, and leave room for at least one escaped code point per preview.
  const outline = preview(2);
  for (const visible of selections) {
    if (!outline.shortened) break;
    const available = MAX_GRAPH_RESULT - bytesOf(withFiles(visible, outline));
    const room = Math.floor(available / outline.shortened);
    if (room < 6) continue;
    const dense = withFiles(visible, preview(Math.min(MAX_GRAPH_TEXT_PREVIEW, 2 + room)));
    if (fits(dense)) return dense;
  }
  return {...graph, reason: 'application-graph-result-exceeded', subject, sources};
}

function taskFileState(side, observation) {
  if (!observation) return 'unknown';
  if (!observation.stable) return 'unstable';
  if (!observation.current.present) return 'missing';
  if (side === 'inputs') return observation.unchanged ? 'current' : 'changed';
  return observation.matched ? 'matched' : 'mismatch';
}

function inspectNativeState(params, serverVersion = null, recover = null, storageRoot = null) {
  if (!record(params) || params.name !== TOOL.name || !record(params.arguments)
      || Object.keys(params.arguments).some(key => !own(TOOL.inputSchema.properties, key))
      || !own(params.arguments, 'cwd')
      || own(params.arguments, 'includeContext') && typeof params.arguments.includeContext !== 'boolean'
      || own(params.arguments, 'includeNativeInputs') && typeof params.arguments.includeNativeInputs !== 'boolean'
      || own(params.arguments, 'applicationGraph') && typeof params.arguments.applicationGraph !== 'boolean'
      || own(params.arguments, 'applicationGraphFocus')
        && (params.arguments.applicationGraph !== true || !text(params.arguments.applicationGraphFocus, 4096))
      || own(params.arguments, 'contextAssessment') && !validContextAssessment(params.arguments.contextAssessment)
      || own(params.arguments, 'contextMaxAgeMs') && (params.arguments.includeContext !== true
        && !own(params.arguments, 'contextAssessment')
        || !Number.isSafeInteger(params.arguments.contextMaxAgeMs) || params.arguments.contextMaxAgeMs <= 0)
      || !text(params.arguments.cwd, 4096) || !path.isAbsolute(params.arguments.cwd)) {
    return {isError: true, value: unavailable('explicit-workspace-required')};
  }
  // The argument schema exposes no selectable identity, operation or storage path;
  // an epoch can only bind advisory evidence to an already observed receipt.
  const source = nativeCallSource(params);
  if (!source) {
    return {isError: true, value: unavailable('native-call-metadata-unavailable')};
  }
  const workspace = {cwd: params.arguments.cwd, binding: 'caller-selected'};
  const wantsGraph = params.arguments.applicationGraph === true;
  const wantsInput = params.arguments.includeNativeInputs === true;
  const graphOnly = wantsGraph && !wantsInput && params.arguments.includeContext !== true
    && !own(params.arguments, 'contextAssessment');
  const currentHost = source.model && source.hostVersion ? {threadId: source.threadId, turnId: source.turnId,
    model: source.model, hostVersion: source.hostVersion, sourceRef: `codex-mcp-call:${source.callId}`} : null;
  const statusRequest = {op: 'status', session_id: source.sessionTreeId, cwd: workspace.cwd,
    ...(currentHost ? {currentHost} : {})};
  let checkpoint;
  if (source.threadId !== source.sessionTreeId) {
    // In the inspected host, Hook session_id is shared by a session tree.
    // A descendant must not silently adopt that shared checkpoint as its own.
    checkpoint = {state: 'unavailable', reason: 'shared-session-scope-requires-reconciliation'};
  } else {
    try {
      checkpoint = {state: 'observed', snapshot: operate({...statusRequest,
        nativeInputEvidence: wantsInput || wantsGraph})};
    } catch (error) {
      checkpoint = {state: 'unavailable', reason: inspectionReason(error)};
    }
  }
  const value = {schema: 'yiyuan-accord-native-state/v1', state: 'observed-call-context',
    source, workspace, checkpoint, claimLimit: CLAIM_LIMIT};
  value.runtime = {schema: 'yiyuan-accord-loaded-runtime/v1', serverVersion,
    processId: process.pid, modulePathAtLoad: __filename,
    fingerprintFormat: 'sha256-of-function-prototype-toString',
    functionSha256: {...(loadedFunctionSha256 || {}), inspectNativeState:
      crypto.createHash('sha256').update(Function.prototype.toString.call(inspectNativeState)).digest('hex'),
      manageTaskState: crypto.createHash('sha256').update(Function.prototype.toString.call(manageTaskState)).digest('hex')},
    claimLimit: 'This responder and listed loaded function bodies only; excludes closures, constants, full package, other Hook processes, behavior, authority and process-control permission.'};
  if (params.arguments.includeContext === true) {
    const unknown = reason => ({state: 'unknown', reason, sourceReleaseAllowed: false});
    if (checkpoint.state !== 'observed') value.context = unknown(checkpoint.reason);
    else if (!currentHost) value.context = unknown('current-host-binding-missing');
    else {
      try {
        const observed = operate({op: 'observe-context', session_id: source.sessionTreeId,
          cwd: params.arguments.cwd, currentHost,
          maxAgeMs: params.arguments.contextMaxAgeMs ?? 30000});
        value.context = observed.epoch === checkpoint.snapshot.epoch
          ? observed : unknown('input-changed-between-state-and-context');
      } catch (error) { value.context = unknown(inspectionReason(error)); }
    }
  }
  if (own(params.arguments, 'contextAssessment')) {
    const supplied = params.arguments.contextAssessment;
    if (checkpoint.state !== 'observed') {
      value.contextAssessment = unavailableAssessment(checkpoint.reason);
    } else {
      const conditions = currentHost ? {threadId: currentHost.threadId, turnId: currentHost.turnId,
        hostVersion: currentHost.hostVersion, model: currentHost.model,
        contextGeneration: supplied.contextGeneration} : null;
      try {
        value.contextAssessment = operate({op: 'assess-context', session_id: source.sessionTreeId,
          cwd: params.arguments.cwd, epoch: supplied.epoch,
          expectedRevision: supplied.expectedRevision, conditions, nativeContext: true,
          ...(currentHost ? {currentHost} : {}), maxAgeMs: params.arguments.contextMaxAgeMs ?? 30000,
          assessment: {conditions, epoch: supplied.epoch, observedAtMs: supplied.observedAtMs,
            validUntilMs: supplied.validUntilMs, sourceRef: supplied.sourceRef,
            integrity: supplied.integrity, estimates: supplied.estimates}});
      } catch (error) {
        value.contextAssessment = unavailableAssessment(inspectionReason(error));
      }
    }
  }
  const snapshot = checkpoint.snapshot;
  const project = (recovered = false, refreshError = null) => {
    if (source.threadId === source.sessionTreeId) {
      const finalSnapshot = value.checkpoint.state === 'observed' ? value.checkpoint.snapshot : null;
      const checkpointOutputs = finalSnapshot?.checkpoint?.outputs || [];
      const cwdHints = collectWorkspaceCwdHints(finalSnapshot?.checkpointSource, source, workspace.cwd, storageRoot);
      const ownership = inspectExecutionOwnership(source, workspace.cwd, storageRoot, checkpointOutputs, cwdHints);
      if (ownership !== null) value.executionOwnership = ownership;
      else delete value.executionOwnership;
    }
    if (wantsGraph) {
      value.applicationGraph = taskRelationGraph(value, refreshError, params.arguments.applicationGraphFocus);
      const state = value.checkpoint.snapshot;
      if (!wantsInput && state) delete state.nativeInputEvidence;
      if (graphOnly && state?.checkpoint) {
        const {epoch, canContinue} = state.checkpoint;
        state.checkpoint = {epoch, canContinue, details: 'omitted-graph-query'};
        if (state.inspection) state.inspection = {status: state.inspection.status};
        value.detailRead = 'Call inspect_task_state without applicationGraph for the saved contract and its inspection.';
      }
    }
    return projectNativeInspection(value, currentHost, recovered);
  };
  if (recover && currentHost && (wantsInput || wantsGraph) && snapshot?.nativeContextSourceAvailable &&
      (snapshot.checkpointSource || wantsInput && snapshot.mode === 'unbound' && snapshot.revision === 0) &&
      (needsRecoveryScan(snapshot.nativeInputEvidence?.reason) ||
        snapshot.nativeInputEvidence?.adoptedAncestorCheckRequired === true)) {
    // Explicit root-only readback can reuse the existing bounded recovery scan.
    return recover({...statusRequest, nativeInputEvidence: wantsInput || wantsGraph,
      nativeTurnId: source.turnId, epoch: snapshot.epoch, expectedRevision: snapshot.revision,
      checkpointSha256: snapshot.checkpointSource?.sha256 ?? null}).then(evidence => {
      Object.assign(evidence, adoptedRecoveryHint(evidence.adoptedReviewUnavailableReason));
      snapshot.nativeInputEvidence = evidence;
      if (wantsGraph) {
        try {
          // The longer native-input scan does not observe business files.
          const latest = operate(statusRequest);
          if (latest.epoch !== snapshot.epoch || latest.revision !== snapshot.revision
              || latest.checkpointSource?.path !== snapshot.checkpointSource?.path
              || latest.checkpointSource?.sha256 !== snapshot.checkpointSource?.sha256
              || latest.storage.kind !== snapshot.storage.kind) {
            return project(true, 'application-graph-source-changed');
          }
          checkpoint.snapshot = {...latest, nativeInputEvidence: evidence};
        } catch (error) {
          return project(true, inspectionReason(error));
        }
      }
      return project(true);
    }, error => {
      const reason = nativeInputDiagnostic(error)?.readerReason ?? inspectionReason(error);
      if (snapshot.nativeInputEvidence.adoptedAncestorCheckRequired === true) {
        snapshot.nativeInputEvidence = {...snapshot.nativeInputEvidence, adoptedAncestorUnavailableReason: reason};
      } else if (reason !== snapshot.nativeInputEvidence.reason) {
        const recent = snapshot.nativeInputEvidence.recentCapturedInput;
        snapshot.nativeInputEvidence = {state: 'unknown', reason, sourceReleaseAllowed: false,
          ...(recent && !snapshot.checkpointSource && reason === 'native-input-recovery-range-exceeded'
            ? {recentCapturedInput: recent} : {})};
      }
      Object.assign(snapshot.nativeInputEvidence, adoptedRecoveryHint(reason));
      return project();
    });
  }
  return project();
}
function projectNativeInspection(value, currentHost, recovered = false) {
  if (Buffer.byteLength(JSON.stringify(value)) > MAX_RESULT) {
    const snapshot = value.checkpoint.snapshot;
    const saved = snapshot?.checkpoint;
    const locator = snapshot?.checkpointSource;
    if (saved && locator && typeof locator.path === 'string' && path.isAbsolute(locator.path)
        && /^[a-f0-9]{64}$/.test(locator.sha256)) {
      // Preserve all input/recovery gates. This is a partial observation, never
      // an empty contract or permission to drop omitted outcomes and conditions.
      value.checkpoint = {...value.checkpoint, snapshot: {...snapshot,
        checkpoint: {epoch: saved.epoch, canContinue: saved.canContinue,
          details: 'omitted-bounded-result'},
        inspection: snapshot.inspection ? {
          status: snapshot.inspection.status,
          ...(own(snapshot.inspection, 'error') ? {error: snapshot.inspection.error} : {}),
          details: 'omitted-bounded-result',
        } : null,
      }};
      value.detailRead = 'Read checkpointSource.path and verify SHA-256 over the same bytes you parse for the full saved contract. '
        + 'The file contains saved input baselines and output predicates, not current per-file inspection results or new authority. '
        + 'Independently inspect business files when those current results are needed. Before dependent effects, '
        + 'reconcile the current input and re-inspect epoch, revision, checkpointSource.sha256, pause and recovery flags; '
        + 'a changed or unavailable source remains unresolved. Do not replace omitted details with empty values.';
      if (Buffer.byteLength(JSON.stringify(value)) <= MAX_RESULT) return {isError: false, value};
    }
    const evidence = snapshot?.nativeInputEvidence;
    const adopted = recovered && evidence?.adoptedReview;
    if (Array.isArray(evidence?.records) || adopted) {
      const {source, workspace} = value;
      // Keep the observation and all recovery gates; missing detail is not an
      // empty input set. The existing helper can read the complete evidence.
      const {records, pendingInputs, enrichments, controls, cursor, ...summary} = evidence;
      if (adopted) {
        const {discardedTailEffects, terminatedTurns, ...review} = adopted;
        const withoutCalls = effects => effects.map(({calls, ...effect}) => effect);
        summary.adoptedReview = {...review, callDetails: 'omitted-bounded-result',
          ...(discardedTailEffects ? {discardedTailEffects: withoutCalls(discardedTailEffects)} : {}),
          ...(terminatedTurns ? {terminatedTurns: withoutCalls(terminatedTurns)} : {})};
      }
      value.checkpoint.snapshot.nativeInputEvidence = {...summary,
        details: 'omitted-bounded-result',
        ...(records ? {counts: {records: records.length, pendingInputs: pendingInputs?.length ?? 0,
          enrichments: enrichments?.length ?? 0, ...(controls?.length ? {controls: controls.length} : {})}} : {}),
        detailRead: {helperPath: path.join(__dirname, 'task-checkpoint.cjs'),
          request: {op: 'status', session_id: source.sessionTreeId, cwd: workspace.cwd,
            nativeInputEvidence: true, ...(currentHost ? {currentHost} : {}),
            ...(recovered ? {epoch: snapshot.epoch, expectedRevision: snapshot.revision,
              nativeTurnId: source.turnId, checkpointSha256: locator.sha256,
              evidenceCursor: adopted ? evidence.adoptedAncestor.cursor : cursor, runtimeVersion: value.runtime.serverVersion,
              ...(adopted ? {adoptedReviewSha256: adopted.sha256} : {})} : {})},
          expected: {epoch: snapshot.epoch, revision: snapshot.revision, storage: snapshot.storage},
          rule: 'Use an available compatible helper with the same storage selection and host environment. '
            + 'This status request is read-only; inspect its complete evidence and source parts before reconciliation. '
            + 'Compare storage, epoch, revision and native source/host; changed or unavailable evidence remains unresolved. '
            + 'Omitted lists are not empty; this reply supplies no reconciliation cursor or new authority.'}};
      if (Buffer.byteLength(JSON.stringify(value)) <= MAX_RESULT) return {isError: false, value};
    }
    if (value.executionOwnership?.relevantScopes?.length) {
      value.executionOwnership = {
        ...value.executionOwnership,
        relevantScopes: [],
        omittedScopes: value.executionOwnership.counts?.scopes ?? 0,
        details: 'omitted-bounded-result',
      };
      if (Buffer.byteLength(JSON.stringify(value)) <= MAX_RESULT) return {isError: false, value};
    }
    if (value.applicationGraph?.state === 'observed') {
      const {checkpoint, native} = value.applicationGraph.sources;
      value.applicationGraph = {...value.applicationGraph, state: 'unavailable',
        sources: {checkpoint, native: {locator: native.locator}},
        reason: 'bounded-state-result-exceeded', nodes: [], edges: []};
      if (Buffer.byteLength(JSON.stringify(value)) <= MAX_RESULT) return {isError: false, value};
    }
    return {isError: true, value: unavailable('bounded-state-result-exceeded')};
  }
  return {isError: false, value};
}

function readTaskInput(params, recover = null) {
  const rejected = reason => ({isError: true, value: {
    schema: 'yiyuan-accord-native-input/v1', state: 'unavailable', reason, ...adoptedRecoveryHint(reason), claimLimit: INPUT_CLAIM_LIMIT}});
  if (!record(params) || params.name !== INPUT_TOOL.name || !record(params.arguments)
      || Object.keys(params.arguments).some(key => !own(INPUT_TOOL.inputSchema.properties, key))
      || !own(params.arguments, 'cwd') || !text(params.arguments.cwd, 4096)
      || !path.isAbsolute(params.arguments.cwd)) return rejected('explicit-workspace-required');
  const args = params.arguments;
  if (['index', 'offset'].some(key => own(args, key) && (!Number.isSafeInteger(args[key]) || args[key] < 0))
      || own(args, 'maxChars') && (!Number.isSafeInteger(args.maxChars) || args.maxChars < 1 || args.maxChars > 16000)
      || own(args, 'expectedReceiptEpoch') && !text(args.expectedReceiptEpoch, 256)) return rejected('invalid-input-page');
  if (own(args, 'reviewPage')) {
    const page = args.reviewPage;
    if (!record(page) || Object.keys(page).sort().join(',') !== 'evidenceCursor,recordIndex' ||
        !validCursor(page.evidenceCursor) || !Number.isSafeInteger(page.recordIndex) || page.recordIndex < 0 ||
        !own(args, 'expectedReceiptEpoch') || ['index', 'offset', 'maxChars', 'sourcePart'].some(key => own(args, key))) {
      return rejected('invalid-native-media-page');
    }
  }
  if (own(args, 'sourcePart')) {
    const selected = args.sourcePart;
    if (own(args, 'index') || !own(args, 'expectedReceiptEpoch') || !record(selected) ||
        Object.keys(selected).sort().join(',') !== 'evidenceCursor,partIndex,recordOffset,recordSha256' ||
        !validCursor(selected.evidenceCursor) || !Number.isSafeInteger(selected.partIndex) || selected.partIndex < 0 ||
        !Number.isSafeInteger(selected.recordOffset) || selected.recordOffset < 0 ||
        !/^[a-f0-9]{64}$/.test(selected.recordSha256)) return rejected('invalid-native-source-selection');
  }
  if (['index', 'offset'].some(key => own(args, key) && args[key] !== 0)
      && !own(args, 'expectedReceiptEpoch')) return rejected('captured-input-basis-required');
  const source = nativeCallSource(params);
  if (!source) return rejected('native-call-metadata-unavailable');
  if (source.threadId !== source.sessionTreeId) return rejected('shared-session-scope-requires-reconciliation');
  const request = {op: args.reviewPage ? 'review-long-media-page' : 'read-native-input', session_id: source.sessionTreeId, cwd: args.cwd,
    ...(!args.sourcePart && !args.reviewPage ? {index: args.index} :
      {...(args.sourcePart ? {sourcePart: args.sourcePart} : {reviewPage: args.reviewPage}), expectedReceiptEpoch: args.expectedReceiptEpoch,
        ...(source.model && source.hostVersion ? {currentHost: {threadId: source.threadId, turnId: source.turnId,
          model: source.model, hostVersion: source.hostVersion, sourceRef: `codex-mcp-call:${source.callId}`}} : {})}),
    offset: args.offset, maxChars: args.maxChars};
  const success = input => {
    if (own(args, 'expectedReceiptEpoch') && args.expectedReceiptEpoch !== input.receiptEpoch) {
      return rejected('captured-input-basis-changed');
    }
    // Pin subsequent pages to this observed basis; never rewrite or replay it.
    if (input.next) input = {...input, next: {...input.next, expectedReceiptEpoch: input.receiptEpoch}};
    const {imageContent, ...description} = input;
    const value = {schema: 'yiyuan-accord-native-input/v1', state: 'observed-input-page',
      source, workspace: {cwd: args.cwd, binding: 'caller-selected'}, input: description, claimLimit: INPUT_CLAIM_LIMIT};
    if (Buffer.byteLength(JSON.stringify(value)) > MAX_RESULT) return rejected('bounded-input-result-exceeded');
    return {isError: false, value, ...(imageContent ? {imageContent} : {})};
  };
  if (args.reviewPage) {
    if (!recover) return rejected('native-input-recovery-basis-required');
    return recover({...request, nativeTurnId: source.turnId}).then(success, error => rejected(inspectionReason(error)));
  }
  try { return success(operate(request)); }
  catch (error) {
    if (recover && request.sourcePart && (needsRecoveryScan(error.message) ||
        ['native-adopted-source-part-check-required', 'native-input-evidence-changed'].includes(error.message))) {
      return recover({...request, nativeTurnId: source.turnId}).then(success, error => rejected(inspectionReason(error)));
    }
    return rejected(inspectionReason(error));
  }
}

function manageTaskState(params, recover = null) {
  const rejected = (reason, effect = 'not-requested') => ({isError: true, value: {
    schema: 'yiyuan-accord-native-state-mutation/v1', state: 'unavailable', reason,
    ...(reason === 'native-input-reconciliation-required' ? {recoveryHint:
      'Inspect with includeNativeInputs; review actual source-derived pending input and limits, reconcile-input using its cursor, then explicitly bind the reviewed contract under the new epoch. Pause/recovery flags remain.'} : {}),
    effect, claimLimit: MANAGE_CLAIM_LIMIT}});
  const args = params?.arguments;
  const common = ['action', 'cwd', 'epoch', 'expectedRevision'];
  const byAction = {
    bind: ['canContinue', 'inputRevisions', 'inputs', 'nextAction', 'outputs', 'result',
      'resumeReason', 'revisionReason', 'reviewedDiscardedInputSha256', 'reviewedAdoptedHistorySha256', 'unresolved'],
    pause: ['reason'],
    retire: ['disposition', 'reason'],
    'reconcile-input': ['evidenceCursor'],
    'renew-input-origin': [],
  };
  const boundedText = (value, max) => typeof value === 'string' && value.trim().length > 0
    && value.length <= max;
  if (!record(params) || params.name !== MANAGE_TOOL.name || !record(args)
      || !['bind', 'pause', 'retire', 'reconcile-input', 'renew-input-origin'].includes(args.action)) {
    return rejected('invalid-task-state-operation');
  }
  const unsupportedFields = Object.keys(args)
    .filter(key => !common.includes(key) && !byAction[args.action].includes(key)).sort();
  if (unsupportedFields.length) {
    const error = rejected('invalid-task-state-operation');
    // Only schema-owned names are public. Locate other keys by their key-order
    // positions, never by reflecting caller-chosen names or values.
    error.value.unsupportedFields = unsupportedFields.filter(key => own(MANAGE_TOOL.inputSchema.properties, key));
    const ranges = [];
    Object.keys(args).forEach((key, index) => {
      if (own(MANAGE_TOOL.inputSchema.properties, key)) return;
      const last = ranges[ranges.length - 1];
      if (last && last[1] === index - 1) last[1] = index;
      else ranges.push([index, index]);
    });
    // Inclusive zero-based Object.keys positions keep even many private names
    // locatable with bounded diagnostics (at most one range per public key gap).
    error.value.unknownFieldRanges = ranges;
    return error;
  }
  if (!common.every(key => own(args, key)) || !boundedText(args.cwd, 4096)
      || !path.isAbsolute(args.cwd) || !text(args.epoch, 256)
      || !Number.isSafeInteger(args.expectedRevision) || args.expectedRevision < 0
      || Buffer.byteLength(JSON.stringify(args)) > MAX_FRAME) return rejected('invalid-task-state-operation');
  if (args.action === 'bind') {
    const required = ['result', 'inputs', 'outputs', 'nextAction', 'canContinue'];
    const missingFields = required.filter(key => !own(args, key));
    if (missingFields.length) {
      const error = rejected('invalid-task-state-binding');
      error.value.requiredFields = required;
      error.value.missingFields = missingFields;
      return error;
    }
    const observed = value => record(value) && typeof value.present === 'boolean'
      && Object.keys(value).sort().join(',') === (value.present ? 'present,sha256' : 'present')
      && (!value.present || typeof value.sha256 === 'string' && /^[a-f0-9]{64}$/.test(value.sha256));
    const output = value => record(value) && Object.keys(value).every(key => ['path', 'sha256', 'json'].includes(key))
      && boundedText(value.path, 4096)
      && (!own(value, 'sha256') || typeof value.sha256 === 'string' && /^[a-f0-9]{64}$/.test(value.sha256))
      && (!own(value, 'json') || record(value.json));
    const revision = value => record(value)
      && Object.keys(value).sort().join(',') === 'observed,path,reason'
      && boundedText(value.path, 4096) && observed(value.observed) && boundedText(value.reason, 2048);
    if (!boundedText(args.result, 16384)
        || !boundedText(args.nextAction, 16384) || typeof args.canContinue !== 'boolean'
        || !Array.isArray(args.inputs) || !Array.isArray(args.outputs) || args.outputs.length === 0
        || args.inputs.length + args.outputs.length > 100
        || args.inputs.some(value => !boundedText(value, 4096)) || args.outputs.some(value => !output(value))
        || own(args, 'revisionReason') && !boundedText(args.revisionReason, 2048)
        || own(args, 'resumeReason') && !boundedText(args.resumeReason, 2048)
        || own(args, 'reviewedDiscardedInputSha256') && (typeof args.reviewedDiscardedInputSha256 !== 'string'
          || !/^[a-f0-9]{64}$/.test(args.reviewedDiscardedInputSha256))
        || own(args, 'reviewedAdoptedHistorySha256') && (own(args, 'reviewedDiscardedInputSha256') ||
          typeof args.reviewedAdoptedHistorySha256 !== 'string' || !/^[a-f0-9]{64}$/.test(args.reviewedAdoptedHistorySha256))
        || own(args, 'inputRevisions') && (!Array.isArray(args.inputRevisions)
          || args.inputRevisions.length > 100 || args.inputRevisions.some(value => !revision(value)))
        || own(args, 'unresolved') && (!Array.isArray(args.unresolved)
          || args.unresolved.some(value => !boundedText(value, 2048))
          || args.unresolved.reduce((size, value) => size + value.length + 3, 0) > 32 * (2048 + 3))) {
      const error = rejected('invalid-task-state-binding');
      if (Array.isArray(args.outputs) && !args.outputs.length) error.value.recoveryHint = FILE_OUTPUT_HINT;
      return error;
    }
  } else if (args.action === 'pause') {
    if (!own(args, 'reason') || !boundedText(args.reason, 2048)) return rejected('invalid-task-state-pause');
  } else if (args.action === 'reconcile-input') {
    if (!validCursor(args.evidenceCursor)) {
      return rejected('invalid-native-input-evidence-cursor');
    }
  } else if (own(args, 'reason') && !boundedText(args.reason, 2048)
      || own(args, 'disposition') && (args.disposition !== 'user-cancelled' || !boundedText(args.reason, 2048))) {
    return rejected('invalid-task-state-retirement');
  }
  const source = nativeCallSource(params);
  if (!source) return rejected('native-call-metadata-unavailable');
  if (source.threadId !== source.sessionTreeId) return rejected('shared-session-scope-requires-reconciliation');
  const request = {op: args.action === 'reconcile-input' ? 'reconcile-native-input' : args.action, session_id: source.sessionTreeId, cwd: args.cwd,
    epoch: args.epoch, expectedRevision: args.expectedRevision, nativeTurnId: source.turnId,
    ...(source.model && source.hostVersion ? {currentHost: {threadId: source.threadId, turnId: source.turnId,
      model: source.model, hostVersion: source.hostVersion, sourceRef: `codex-mcp-call:${source.callId}`}} : {})};
  for (const key of byAction[args.action]) if (own(args, key)) request[key] = args[key];
  const pendingPause = 'Hold work. Check state. After input review and reconciliation, if active, retry pause with the current epoch and revision. Verify paused before binding.';
  const failure = (error, effect = 'unknown-check-post-state') => {
    const response = rejected(inspectionReason(error), effect);
    const diagnostic = nativeInputDiagnostic(error);
    if (diagnostic) response.value.nativeInputDiagnostic = diagnostic;
    Object.assign(response.value, adoptedRecoveryHint(diagnostic?.readerReason ?? response.value.reason));
    if (args.action === 'pause' && response.value.reason === 'native-input-content-coverage-unknown')
      response.value.recoveryHint = pendingPause;
    if (diagnostic?.readerReason === 'native-rollout-discarded-input-review-required') {
      response.value.recoveryHint = 'Inspect with includeNativeInputs. Read both originals by rotationReview inputIndex. Keep prior authority and obligations. Bind with the reviewed discarded record digest only after resolving any difference that matters.';
    } else if (diagnostic?.readerReason === 'native-adopted-history-review-required') {
      response.value.recoveryHint = 'Inspect with includeNativeInputs. Use adoptedReview to locate the displaced and successor input originals. Keep the contract, pauses and unknown effects. Bind with the fresh review digest after checking the originals and any relevant targets.';
    }
    return response;
  };
  const success = observation => {
    if (observation.mediaReview) {
      const response = rejected('native-input-content-coverage-unknown');
      if (args.action === 'pause') response.value.recoveryHint = 'Pause was not saved. ' + pendingPause;
      const value = {...response.value, nativeInputEvidence: observation.mediaReview, recoveryHint:
        'Review parts 0 to partCount - 1 with read_task_input at the current epoch. Follow next with read_task_input(reviewPage). Use reconcile-input with the cursor. ' +
        (response.value.recoveryHint || 'Bind the original contract under the returned epoch.')};
      if (Buffer.byteLength(JSON.stringify(value)) <= MAX_RESULT) response.value = value;
      return response;
    }
    let value = {schema: 'yiyuan-accord-native-state-mutation/v1', state: 'observed-operation',
      action: args.action, source, workspace: {cwd: args.cwd, binding: 'caller-selected'},
      observation, claimLimit: MANAGE_CLAIM_LIMIT};
    if (Buffer.byteLength(JSON.stringify(value)) > MAX_RESULT) {
      const summary = Object.fromEntries(['revision', 'mode', 'retired', 'scope', 'reviewAffectedWork', 'adoptedProofCleanup']
        .filter(key => own(observation, key)).map(key => [key, observation[key]]));
      const status = observation.inspection?.status ?? observation.pending?.status;
      if (typeof status === 'string') summary.inspection = {status};
      summary.details = 'omitted-bounded-result';
      value = {...value, observation: summary};
    }
    return {isError: false, value};
  };
  const recoverState = () => {
    let publishing = false;
    return recover(request, () => { publishing = true; }).then(success,
      error => failure(error, publishing ? 'unknown-check-post-state' : 'not-requested'));
  };
  if (request.op === 'renew-input-origin') return recover ? recoverState() : rejected('native-input-recovery-basis-required');
  try { return success(operate(request)); }
  catch (error) {
    const diagnostic = nativeInputDiagnostic(error);
    if (recover && ['bind', 'pause', 'reconcile-native-input'].includes(request.op) && diagnostic?.stage === 'initial-validation' &&
        (needsRecoveryScan(diagnostic.readerReason) || diagnostic.readerReason === 'native-adopted-history-review-required')) {
      return recoverState();
    }
    // Both operations check native input before publishing the checkpoint.
    const beforePublish = ['bind', 'pause'].includes(request.op) &&
      ['initial-validation', 'commit-recheck'].includes(diagnostic?.stage);
    return failure(error, beforePublish ? 'not-requested' : 'unknown-check-post-state');
  }
}

function runtimeVersion(root = path.resolve(__dirname, '..')) {
  const manifest = path.join(root, '.codex-plugin', 'plugin.json');
  const packaged = fs.existsSync(manifest);
  const data = JSON.parse(fs.readFileSync(packaged ? manifest : path.join(root, 'product', 'development.json'), 'utf8'));
  const version = packaged ? data.version : data.delivery?.version;
  if (!text(version, 200)) throw new Error('package-version-unavailable');
  return version;
}

function createHandler(version = runtimeVersion(), executionOptions = {}) {
  let initialized = false, ready = false, recovery = null;
  const catalogWorkspaces = new Map();
  const notifiedToolFailures = new Map();
  const windowChecks = new Map();
  const checkpointBindRecovery = new Map();
  const workspaceKey = (...identity) => JSON.stringify(identity);
  const activeIds = new Set();
  const ownRecovery = async (id, request, publishing) => {
    if (recovery) throw new Error('native-input-recovery-busy');
    const slot = {id, session: request.session_id, turn: request.nativeTurnId, cancelled: false};
    recovery = slot;
    const deadline = performance.now() + 15000;
    const check = () => {
      if (slot.cancelled) throw new Error('native-input-recovery-cancelled');
      if (performance.now() >= deadline) throw new Error('native-input-recovery-expired');
    };
    try { return await recoverLongInput(request, check, publishing); }
    finally { recovery = null; }
  };
  const track = (id, promise) => {
    activeIds.add(id);
    return promise.finally(() => activeIds.delete(id));
  };
  const execution = createNativeTaskExecution({...executionOptions, sourceOf: nativeCallSource});
  const error = (id, code, message) => ({jsonrpc: '2.0', id, error: {code, message}});
  const result = (id, value) => ({jsonrpc: '2.0', id, result: value});
  function noteCheckpointOutcome(params, {isError, value}) {
    const source = nativeCallSource(params), args = params.arguments;
    if (!source || source.threadId !== source.sessionTreeId || !text(args?.cwd, 4096)
        || !path.isAbsolute(args.cwd)) return null;
    const absolute = path.resolve(args.cwd);
    const cwd = process.platform === 'win32' ? absolute.toLowerCase() : absolute;
    const key = JSON.stringify([source.threadId, cwd]);
    const previous = checkpointBindRecovery.get(key);
    if (args.action !== 'bind' || !isError || value.reason !== 'native-input-evidence-unavailable'
        || value.nativeInputDiagnostic?.readerReason !== 'transcript-path-changed-after-read'
        || !['not-requested', 'unknown-check-post-state'].includes(value.effect)) {
      checkpointBindRecovery.delete(key);
      return null;
    }
    // Compare the full validated request, including protected inputs, output
    // predicates and the proposed next action. Object key order is immaterial.
    const binding = JSON.stringify({...args, cwd}, (_, item) => record(item)
      ? Object.fromEntries(Object.keys(item).sort().map(name => [name, item[name]])) : item);
    const signature = crypto.createHash('sha256')
      .update(JSON.stringify([source.turnId, source.model, source.hostVersion, binding])).digest('hex');
    const same = previous?.signature === signature;
    if (same && previous.callId === source.callId) return null;
    const needsPostState = value.effect === 'unknown-check-post-state' || (same && previous.needsPostState);
    if (!previous && checkpointBindRecovery.size >= MAX_BIND_RECOVERY_SCOPES) {
      checkpointBindRecovery.delete(checkpointBindRecovery.keys().next().value);
    }
    checkpointBindRecovery.delete(key);
    checkpointBindRecovery.set(key, {signature, callId: source.callId, needsPostState, advised: same});
    if (!same || previous.advised) return null;
    const effect = needsPostState ? 'The effect of at least one bind is unconfirmed.'
      : 'Both binds stopped before publication.';
    return 'Repeated checkpoint bind met a changing native input source. ' + effect +
      ' Verify the saved revision, current input receipt and prior effects in the same workspace.' +
      ' Use inspect_task_state through a host-authorized connection. For saved-file checks alone,' +
      ' use the permitted checkpoint status helper with the current Hook scope.' +
      ' Rebind only after the current source and prior effects are reconciled. While the affected binding is unresolved, continue independent authorized work.';
  }
  const handle = request => {
    if (!record(request) || request.jsonrpc !== '2.0' || !text(request.method, 100)) {
      return error(null, -32600, 'Invalid request');
    }
    if (!own(request, 'id')) {
      if (request.method === 'notifications/initialized' && initialized) ready = true;
      if (request.method === 'notifications/cancelled' && ready) {
        if (recovery && recovery.id === request.params?.requestId) recovery.cancelled = true;
        execution.cancelRequest(request.params?.requestId).catch(() => {});
      }
      return null;
    }
    const id = request.id;
    if (!(text(id, 1024) || Number.isSafeInteger(id))) return error(null, -32600, 'Invalid request id');
    if (activeIds.has(id)) return error(null, -32600, 'Duplicate pending request id');
    if (request.method === 'ping') return result(id, {});
    if (request.method === 'initialize') {
      if (initialized) return error(id, -32600, 'Already initialized');
      if (!record(request.params) || !text(request.params.protocolVersion, 40)
          || !record(request.params.capabilities) || !record(request.params.clientInfo)
          || !text(request.params.clientInfo.name, 200) || !text(request.params.clientInfo.version, 100)) {
        return error(id, -32602, 'Invalid initialization');
      }
      initialized = true;
      return result(id, {protocolVersion: PROTOCOL, capabilities: {tools: {listChanged: false}},
        serverInfo: {name: 'yiyuan-accord-native-state', version}});
    }
    if (!ready) return error(id, -32002, 'Initialization required');
    if (request.method === 'tools/list') {
      if (request.params != null && (!record(request.params) || request.params.cursor != null)) {
        return error(id, -32602, 'Invalid tool-list parameters');
      }
      return result(id, {tools: [TOOL, INPUT_TOOL, MANAGE_TOOL, EXECUTION_TOOL, CATALOG_TOOL]});
    }
    if (request.method === 'tools/call') {
      // Registered by the plugin's native Hook. Ordinary model callers have
      // separate call metadata and may not select a transcript or thread.
      if (request.params?.name === 'inspect_tool_failure') {
        const {arguments: event, _meta: meta} = request.params;
        const bound = record(event) && record(meta) && text(meta.threadId, 200) &&
          meta.threadId === event.session_id && !own(meta, 'callId') && !own(meta, 'x-codex-turn-metadata');
        const hookEventName = event?.hook_event_name ?? 'PreToolUse';
        const post = hookEventName === 'PostToolUse';
        if (bound && hookEventName === 'PreToolUse' && text(event.turn_id, 200) &&
            text(event.cwd, 4096) && path.isAbsolute(event.cwd) &&
            (event.tool_use_id == null || text(event.tool_use_id, 1024))) {
          const identity = [event.session_id, event.turn_id];
          if (event.tool_use_id != null) identity.push(event.tool_use_id);
          const key = workspaceKey(...identity);
          const cwd = path.resolve(event.cwd);
          const normalized = process.platform === 'win32' ? cwd.toLowerCase() : cwd;
          const prior = catalogWorkspaces.get(key);
          if (catalogWorkspaces.size >= 64 && !catalogWorkspaces.has(key)) {
            catalogWorkspaces.delete(catalogWorkspaces.keys().next().value);
          }
          catalogWorkspaces.set(key, prior === undefined || prior === normalized ? normalized : null);
        }
        const notice = bound && (post ? text(event.tool_use_id, 200) : hookEventName === 'PreToolUse') &&
          toolRecoveryNotice?.(event, post ? event.tool_use_id : null, notifiedToolFailures, windowChecks);
        const output = notice ? {hookSpecificOutput: {hookEventName, additionalContext: notice}} : {};
        return result(id, {content: [{type: 'text', text: JSON.stringify(output)}], structuredContent: output});
      }
      if (request.params?.name === CATALOG_TOOL.name) {
        // Execution observation can cancel and persist an owned operation.
        const source = nativeCallSource(request.params);
        let workspace = source && catalogWorkspaces.get(workspaceKey(source.sessionTreeId, source.turnId, source.callId));
        if (source && workspace === undefined) {
          workspace = catalogWorkspaces.get(workspaceKey(source.sessionTreeId, source.turnId));
        }
        return track(id, execution.searchCatalog(request.params, workspace).then(({isError, value}) => {
          if (value.reason === 'native-workspace-unavailable') {
            value.workspaceObservation = workspace === null ? 'conflicting' : 'not-observed';
          }
          return result(id, {isError, structuredContent: value, content: [{type: 'text', text: JSON.stringify(value)}]});
        }));
      }
      if (!record(request.params) || ![TOOL.name, INPUT_TOOL.name, MANAGE_TOOL.name, EXECUTION_TOOL.name].includes(request.params.name)) {
        return error(id, -32602, 'Unknown tool');
      }
      execution.observe(request.params);
      if (recovery) {
        const source = nativeCallSource(request.params);
        if (source?.threadId === recovery.session && source.turnId !== recovery.turn) recovery.cancelled = true;
      }
      if (request.params.name === EXECUTION_TOOL.name) return track(id, execution.call(request.params, id).then(inspected =>
        result(id, {isError: inspected.isError, structuredContent: inspected.value,
          content: [{type: 'text', text: JSON.stringify(inspected.value)}]})));
      const recover = (request, publishing) => ownRecovery(id, request, publishing);
      const inspected = request.params.name === TOOL.name ? inspectNativeState(request.params, version, recover, executionOptions.storageRoot ?? null)
        : request.params.name === INPUT_TOOL.name ? readTaskInput(request.params, recover) : manageTaskState(request.params, recover);
      const respond = inspected => {
        execution.observe(request.params);
        const recoveryHint = request.params.name === MANAGE_TOOL.name
          ? noteCheckpointOutcome(request.params, inspected) : null;
        const value = recoveryHint ? {...inspected.value, recoveryHint} : inspected.value;
        return result(id, {isError: inspected.isError, structuredContent: value,
          content: [{type: 'text', text: JSON.stringify(value)},
            ...(inspected.imageContent ? [inspected.imageContent] : [])]});
      };
      return typeof inspected.then === 'function' ? track(id, inspected.then(respond)) : respond(inspected);
    }
    return error(id, -32601, 'Method not found');
  };
  handle.close = () => {
    notifiedToolFailures.clear();
    windowChecks.clear();
    checkpointBindRecovery.clear();
    if (recovery) recovery.cancelled = true;
    return execution.close();
  };
  return handle;
}

async function serve(input = process.stdin, output = process.stdout, version = runtimeVersion(), executionOptions = {}) {
  const handle = createHandler(version, executionOptions);
  const decoder = new TextDecoder('utf-8', {fatal: true});
  let pending = Buffer.alloc(0), writes = Promise.resolve();
  const inFlight = new Set();
  let outputClosed = false;
  const stopOutput = () => { outputClosed = true; input.destroy(); };
  for (const event of ['close', 'finish', 'error']) output.on(event, stopOutput);
  const waitForDrain = () => new Promise((resolve, reject) => {
    const finish = error => {
      output.removeListener('drain', drained);
      output.removeListener('error', failed);
      output.removeListener('close', closed);
      output.removeListener('finish', closed);
      input.removeListener('close', inputClosed);
      error ? reject(error) : resolve();
    };
    const drained = () => finish();
    const failed = () => finish(new Error('mcp-output-failed'));
    const closed = () => finish(new Error('mcp-output-closed'));
    const inputClosed = () => { if (!input.readableEnded) closed(); };
    output.once('drain', drained); output.once('error', failed);
    output.once('close', closed); output.once('finish', closed);
    input.once('close', inputClosed);
    if (outputClosed || output.destroyed || output.writableEnded
        || input.destroyed && !input.readableEnded) closed();
  });
  const emit = response => {
    if (response === null) return;
    writes = writes.then(async () => {
      if (outputClosed || output.destroyed || output.writableEnded) throw new Error('mcp-output-closed');
      if (!output.write(JSON.stringify(response) + '\n')) await waitForDrain();
    });
    writes.catch(() => {});
    return writes;
  };
  const dispatch = frame => {
    let request, response;
    try { request = JSON.parse(decoder.decode(frame)); }
    catch (_) { return emit({jsonrpc: '2.0', id: null, error: {code: -32700, message: 'Invalid JSON'}}); }
    if (inFlight.size >= 64 && record(request) && own(request, 'id')
        && request.method === 'tools/call' && [EXECUTION_TOOL.name, MANAGE_TOOL.name, CATALOG_TOOL.name].includes(request.params?.name)) {
      return emit({jsonrpc: '2.0', id: request.id ?? null, error: {code: -32001, message: 'Too many pending requests'}});
    }
    try { response = handle(request); }
    catch (_) { return emit({jsonrpc: '2.0', id: request?.id ?? null, error: {code: -32603, message: 'Request failed'}}); }
    if (!response || typeof response.then !== 'function') return emit(response);
    const task = Promise.resolve(response).then(emit, () => emit({jsonrpc: '2.0', id: request.id ?? null,
      error: {code: -32603, message: 'Request failed; inspect prior effects'}})).finally(() => inFlight.delete(task));
    task.catch(() => {});
    inFlight.add(task);
  };
  try {
    for await (const chunk of input) {
      let offset = 0;
      while (offset < chunk.length) {
        if (outputClosed) throw new Error('mcp-output-closed');
        const newline = chunk.indexOf(10, offset), end = newline < 0 ? chunk.length : newline;
        if (pending.length + end - offset > MAX_FRAME) throw new Error('oversize-mcp-input');
        const frame = pending.length ? Buffer.concat([pending, chunk.subarray(offset, end)]) : chunk.subarray(offset, end);
        pending = newline < 0 ? Buffer.from(frame) : Buffer.alloc(0);
        if (newline < 0) break;
        await dispatch(frame); offset = newline + 1;
      }
    }
    if (pending.length) throw new Error('incomplete-mcp-input');
  } finally {
    try {
      await handle.close();
      await Promise.allSettled([...inFlight]);
      await writes;
      if (outputClosed) throw new Error('mcp-output-closed');
    } finally {
      for (const event of ['close', 'finish', 'error']) output.removeListener(event, stopOutput);
    }
  }
}

function main(versionReader = runtimeVersion) {
  return Promise.resolve().then(() => {
    const version = versionReader();
    // Windows cannot replace a cache directory held as a live process cwd.
    // Modules are loaded; every task workspace is supplied as an absolute path.
    // Preserve the original base of configured state, session, home and temp paths.
    for (const key of ['YIYUAN_ACCORD_TASK_STATE_DIR', 'CODEX_HOME', 'CODEX_CLI_PATH', 'HOME', 'USERPROFILE', 'TMPDIR', 'TMP', 'TEMP']) {
      if (process.env[key]) process.env[key] = path.resolve(process.env[key]);
    }
    process.chdir(require('node:os').homedir());
    return serve(process.stdin, process.stdout, version);
  }).catch(() => {
    process.stderr.write('Accord native-state transport stopped; inspect task state for prior operation effects before retrying.\n');
    process.exitCode = 1;
  });
}
if (require.main === module) main();
module.exports = {inspectNativeState, readTaskInput, manageTaskState, createHandler, serve, main, runtimeVersion};
