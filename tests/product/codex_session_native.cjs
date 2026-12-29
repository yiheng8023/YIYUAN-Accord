'use strict';

// Fixed-response native caller for test_codex_session_native.py. The Python
// controller owns process containment, provider fixture and evidence roots.

const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const readline = require('node:readline');
const {spawn} = require('node:child_process');
const {Writable} = require('node:stream');
const {performance} = require('node:perf_hooks');

const SNAPSHOT = path.resolve(__dirname, '..', '..');
const {createOwnedAppServerConnection} = require(path.join(SNAPSHOT, 'runtime', 'codex-connection.cjs'));
const {createCodexSourceSession, restoreCodexSourceSession} = require(path.join(SNAPSHOT, 'runtime', 'codex-session.cjs'));
const {openCarrierRecorder} = require(path.join(SNAPSHOT, 'runtime', 'carrier-recorder.cjs'));

const MAX_NATIVE_BYTES = 16 * 1024 * 1024;
const MAX_TIMER_MS = 0x7fffffff;

function plain(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

function text(value, name) {
  if (typeof value !== 'string' || !value.trim()) throw new TypeError(`${name} is required`);
  return value;
}

function clone(value) { return JSON.parse(JSON.stringify(value)); }
const canonical = value => JSON.stringify(value, function (_, child) {
  return child && typeof child === 'object' && !Array.isArray(child)
    ? Object.fromEntries(Object.keys(child).sort().map(key => [key, child[key]])) : child;
});

function persistedToolsMatch(stored, requested) {
  if (!Array.isArray(stored) || !Array.isArray(requested) || stored.length !== requested.length) return false;
  return stored.every((tool, index) => {
    const spec = requested[index];
    if (!plain(tool) || !plain(spec)) return false;
    // Codex 0.178 persists an omitted outputSchema as null on the tool itself.
    const expected = tool.outputSchema === null && !Object.hasOwn(spec, 'outputSchema')
      ? {...spec, outputSchema: null} : spec;
    return canonical(tool) === canonical(expected);
  });
}

function inside(root, value, name) {
  const resolved = path.resolve(text(value, name));
  const relative = path.relative(root, resolved);
  if (!relative || relative.startsWith('..') || path.isAbsolute(relative)) {
    throw new TypeError(`${name} must be a child of the evidence root`);
  }
  return resolved;
}

function sha256(file) {
  return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
}

function readJson(file, limit = 16 * 1024 * 1024) {
  const info = fs.lstatSync(file);
  if (!info.isFile() || info.isSymbolicLink() || info.size > limit || fs.realpathSync(file) !== path.resolve(file)) {
    throw new Error('unsafe or oversize JSON evidence: ' + file);
  }
  return JSON.parse(fs.readFileSync(file, 'utf8'));
}

function readJsonLines(file, limit = 32 * 1024 * 1024) {
  const info = fs.lstatSync(file);
  if (!info.isFile() || info.isSymbolicLink() || info.size > limit || fs.realpathSync(file) !== path.resolve(file)) {
    throw new Error('unsafe or oversize JSONL evidence: ' + file);
  }
  return fs.readFileSync(file, 'utf8').split(/\r?\n/).filter(Boolean).map(line => JSON.parse(line));
}

function relativeNativePath(root, value) {
  return path.relative(path.toNamespacedPath(path.resolve(root)),
    path.toNamespacedPath(path.resolve(value)));
}

function existingInside(root, value, name) {
  const resolved = path.resolve(text(value, name));
  const relative = relativeNativePath(root, resolved);
  if (!relative || relative.startsWith('..') || path.isAbsolute(relative) ||
      !fs.statSync(resolved).isFile() || fs.lstatSync(resolved).isSymbolicLink() ||
      fs.realpathSync(resolved) !== resolved) throw new TypeError(`${name} must be an ordinary file inside its root`);
  return resolved;
}

function completed(terminal, threadId, turnId) {
  return terminal?.method === 'turn/completed' && terminal.params?.threadId === threadId &&
    terminal.params?.turn?.id === turnId && terminal.params?.turn?.status === 'completed';
}

function idleThread(value, id) {
  return value?.thread?.id === id && value.thread?.status?.type === 'idle' &&
    value.thread?.ephemeral === false;
}

function dynamicNames(tools) {
  return Array.isArray(tools) ? tools.filter(tool => tool?.namespace == null).map(tool => tool?.name) : [];
}

function validateConfig(raw) {
  const baseKeys = ['schema', 'evidence', 'argv', 'workspace', 'nativeLogRoot', 'recorderPath',
    'resultPath', 'binding', 'keepPath', 'keepSha256', 'overallDeadlineMs', 'identities'];
  if (!plain(raw)) throw new TypeError('invalid native caller config');
  const mode = raw.mode ?? 'hot';
  const keys = ['restore', 'source-restore'].includes(mode) ? [...baseKeys, 'mode', 'restore'] :
    mode === 'source-start' ? [...baseKeys, 'mode',
      ...(['room', 'equal', 'over', 'transfer'].includes(raw.sourceForecast) ? ['sourceForecast'] : [])] : baseKeys;
  if (Object.keys(raw).sort().join('|') !== keys.sort().join('|') ||
      raw.schema !== (['restore', 'source-restore'].includes(mode) ?
        'accord-codex-session-native-config/v2' : 'accord-codex-session-native-config/v1') ||
      !['hot', 'restore', 'source-start', 'source-restore'].includes(mode)) {
    throw new TypeError('invalid native caller config');
  }
  const evidence = path.resolve(text(raw.evidence, 'evidence'));
  if (!path.isAbsolute(evidence) || !fs.statSync(evidence).isDirectory()) throw new TypeError('ordinary evidence root required');
  if (!Array.isArray(raw.argv) || raw.argv.length < 2 || raw.argv.some(value => typeof value !== 'string')) {
    throw new TypeError('bound native argv is required');
  }
  if (!plain(raw.binding) || !text(raw.binding.connectionId, 'connectionId') ||
      !text(raw.binding.hostVersion, 'hostVersion')) throw new TypeError('native binding is required');
  if (!plain(raw.identities) || !plain(raw.identities.node) || !plain(raw.identities.codex)) {
    throw new TypeError('bound executable identities are required');
  }
  if (!Number.isSafeInteger(raw.overallDeadlineMs) || raw.overallDeadlineMs <= Date.now() ||
      raw.overallDeadlineMs - Date.now() > 180000) throw new TypeError('bounded overall deadline required');
  let restore = null;
  if (['restore', 'source-restore'].includes(mode)) {
    const value = raw.restore;
    const restoreKeys = mode === 'source-restore' ?
      ['priorRoot', 'sessionsRoot', 'scopeRef', 'source', 'expectedScope', 'portableHashes'] :
      ['priorRoot', 'sessionsRoot', 'scopeRef', 'transferId', 'expectedScope'];
    if (!plain(value) || Object.keys(value).sort().join('|') !== restoreKeys.sort().join('|') ||
        !plain(value.expectedScope) || Object.keys(value.expectedScope).sort().join('|') !==
          ['activeTransferId', 'scopeRef', 'token', 'writerThreadId'].sort().join('|') ||
        value.expectedScope.scopeRef !== value.scopeRef || value.expectedScope.activeTransferId !== null) {
      throw new TypeError('invalid restore binding');
    }
    text(value.scopeRef, 'restore.scopeRef');
    if (mode === 'source-restore') {
      if (!plain(value.portableHashes) || !plain(value.source) || Object.keys(value.source).sort().join('|') !==
          ['authorityRef', 'connectionId', 'stateRef', 'threadId'].sort().join('|') ||
          value.source.threadId !== value.expectedScope.writerThreadId ||
          value.source.connectionId === raw.binding.connectionId) {
        throw new TypeError('invalid acknowledged source binding');
      }
      for (const name of Object.keys(value.source)) text(value.source[name], `restore.source.${name}`);
    } else text(value.transferId, 'restore.transferId');
    for (const name of ['scopeRef', 'token', 'writerThreadId']) {
      text(value.expectedScope[name], `restore.expectedScope.${name}`);
    }
    const priorRoot = inside(evidence, value.priorRoot, 'restore.priorRoot');
    const sessionsRoot = inside(evidence, value.sessionsRoot, 'restore.sessionsRoot');
    if (!fs.statSync(priorRoot).isDirectory() || !fs.statSync(sessionsRoot).isDirectory() ||
        fs.lstatSync(priorRoot).isSymbolicLink() || fs.lstatSync(sessionsRoot).isSymbolicLink()) {
      throw new TypeError('restore roots must be ordinary directories');
    }
    restore = Object.freeze({...clone(value), priorRoot, sessionsRoot});
  }
  return Object.freeze({...raw, evidence, mode, restore,
    workspace: inside(evidence, raw.workspace, 'workspace'),
    nativeLogRoot: inside(evidence, raw.nativeLogRoot, 'nativeLogRoot'),
    recorderPath: inside(evidence, raw.recorderPath, 'recorderPath'),
    resultPath: inside(evidence, raw.resultPath, 'resultPath'),
    keepPath: inside(evidence, raw.keepPath, 'keepPath')});
}

function walkFiles(root) {
  const found = [];
  const visit = directory => {
    for (const entry of fs.readdirSync(directory, {withFileTypes: true})) {
      const file = path.join(directory, entry.name);
      if (entry.isSymbolicLink()) throw new Error('session tree contains a symbolic link');
      if (entry.isDirectory()) visit(file);
      else if (entry.isFile()) found.push(file);
      else throw new Error('session tree contains a non-file entry');
    }
  };
  visit(root);
  return found.sort();
}

function sessionFileEvidence(file, sessionsRoot, threadId) {
  const resolved = existingInside(sessionsRoot, file, 'native thread.path');
  const rows = readJsonLines(resolved);
  const meta = rows.filter(row => row?.type === 'session_meta' && row.payload?.id === threadId);
  if (meta.length !== 1) throw new Error('native session metadata identity differs');
  const contexts = rows.filter(row => row?.type === 'turn_context' && row.payload?.turn_id);
  const tools = dynamicNames(meta[0].payload.dynamic_tools);
  return {path: resolved, relativePath: relativeNativePath(sessionsRoot, resolved).replace(/\\/g, '/'),
    meta: meta[0], contexts, rowCount: rows.length, tools};
}

function releasedResource(record, manifest) {
  const controller = manifest.resourceController || 'windows-job-object';
  if (record?.controller !== controller || record.exitCode !== 0 || record.forced !== false ||
      record.failure !== null || record.readerStopped !== true ||
      record.cleanupState !== 'released-within-controller-scope') return false;
  if (controller === 'windows-job-object') return record.after?.activeProcesses === 0;
  return controller === 'posix-session-process-group' && record.after?.activeProcesses === null &&
    record.after?.processGroupState === 'absent' && record.after?.rootExitCode === record.exitCode;
}

function sourceOriginProof(priorRoot, source, scope, sessionsRoot) {
  const requests = readJsonLines(path.join(priorRoot, 'native-requests.jsonl'));
  const received = readJsonLines(path.join(priorRoot, 'native-stdout.jsonl'));
  const starts = requests.filter(row => row.method === 'thread/start');
  const start = starts[0];
  const responses = received.filter(row => row.id === start?.id && !row.method);
  const receipt = responses[0]?.result;
  const threadId = source.threadId;
  if (starts.length !== 1 || responses.length !== 1 || responses[0].error ||
      receipt?.thread?.id !== threadId || receipt.thread.ephemeral !== false ||
      starts[0].params?.model !== 'fixture-no-model' ||
      starts[0].params?.modelProvider !== 'accord_fixture' ||
      path.resolve(starts[0].params?.cwd || '') !== path.resolve(source.cwd || '') ||
      scope.writerThreadId !== threadId || scope.activeTransferId !== null) {
    throw new Error('raw original source creation is not confirmed');
  }
  const session = sessionFileEvidence(source.sessionPath, sessionsRoot, threadId);
  if (canonical(session.tools) !== canonical(['accord_request_handoff', 'accord_inspect_context']) ||
      !persistedToolsMatch(session.meta.payload.dynamic_tools, starts[0].params.dynamicTools)) {
    throw new Error('original source native tools are not confirmed');
  }
  return {requestId: start.id, threadId, sessionRelativePath: session.relativePath,
    tools: session.tools};
}

async function runSourceStart(config, connection, recorder, mono, wall, verifier, verifyStages) {
  const scopeRef = 'native-source-scope';
  const source = {connectionId: config.binding.connectionId,
    authorityRef: 'native-source-authority', stateRef: 'native-source-state'};
  // These are prospective budgets. The fixture sends only one short input.
  // Only the explicit fixture plan allows a single fresh receiver.
  const variant = config.sourceForecast, transfer = variant === 'transfer';
  const hold = !transfer && variant && variant !== 'room';
  let adoptedId, originalId, followup, pendingCheck;
  const trace = {variant, prepared: 0, estimates: 0};
  const options = variant ? {sourceForecast: {
    maxAgeMs: 30000,
    estimate({sourceThreadId, turnId, scope, signal, observation, pending}) {
      if (signal.aborted || !scope.token || scope.writerThreadId !== sourceThreadId ||
          observation.conditions?.turnId !== turnId)
        throw new Error('completed forecast scope differs');
      if (adoptedId) {
        if (sourceThreadId !== adoptedId || followup) throw new Error('unexpected adopted turn');
        if (pending) {
          if (pendingCheck || pending.input.length !== 1 ||
              pending.input[0].text !== 'Confirm the read-only continuation after release without tools or writes.')
            throw new Error('adopted offer differs');
          pendingCheck = {sourceThreadId, turnId, observationId: observation.observationId,
            pendingInputSha256: pending.sha256};
          return {...trace.basis, sourceRef: 'fixture:adopted-offer', observationId: observation.observationId,
            pendingInputSha256: pending.sha256,
            estimates: {...trace.basis.estimates, anticipatedInputTokens: 32, pendingInputTokens: 128}};
        }
        if (!pendingCheck?.current || turnId === pendingCheck.turnId)
          throw new Error('adopted input was not checked before dispatch');
        followup = {...trace.basis, sourceRef: 'fixture:adopted', observationId: observation.observationId,
          estimates: {...trace.basis.estimates, anticipatedInputTokens: 32}};
        return followup;
      }
      if (++trace.estimates !== 1) throw new Error('unexpected repeated estimate');
      originalId = sourceThreadId;
      const anticipated = observation.windowTokens - observation.occupancy - 128 - 4096 - 2048 - 2048 - 512;
      trace.observation = observation;
      trace.basis = {sourceRef: 'fixture:next-work', observationId: observation.observationId,
        paused: false, integrity: 'verified', authorityRef: source.authorityRef, stateRef: source.stateRef,
        estimates: {sourceRef: 'fixture:estimates', contextTailUpperBoundTokens: 128,
          nextWorkTokens: 4096, handoffTokens: 2048, recoveryTokens: 2048, safetyMarginTokens: 512,
          anticipatedInputTokens: anticipated + {room: -1, equal: 0, over: 1, transfer: 0}[variant]}};
      return trace.basis;
    },
    prepare({forecast, observation, deadlineMs, sourceThreadId}) {
      if (forecast.decision !== 'prepare-handoff' || forecast.observationId !== observation.observationId)
        throw new Error('unexpected preparation');
      if (++trace.prepared !== 1 || sourceThreadId !== originalId) throw new Error('unexpected second preparation');
      if (!transfer) return null;
      return {transferId: 'native-forecast-transfer', scopeRef,
        authorityRef: source.authorityRef, stateRef: source.stateRef,
        source: {threadId: sourceThreadId},
        target: {cwd: config.workspace, model: 'fixture-no-model', modelProvider: 'accord_fixture'},
        handoffText: 'Check the read-only task. Preserve the original. No tools or writes.',
        continuation: {input: 'Complete the fixed read-only continuation without tools or writes.',
          sandboxPolicy: {type: 'readOnly'}},
        deadlineMs: deadlineMs - 4000, recoveryDeadlineMs: deadlineMs};
    }
  }} : {};
  const session = createCodexSourceSession({connection, recorder, scopeRef,
    ...options,
    threadStart: {cwd: config.workspace, model: 'fixture-no-model',
      modelProvider: 'accord_fixture', sandbox: 'read-only', approvalPolicy: 'never'},
    planResolver() { throw new Error('ordinary source must not plan a handoff'); },
    verify(stage, facts, until) {
      const decision = facts.ownerDecision;
      if (!transfer || decision?.origin !== 'connection-owner' || decision.decision !== 'handoff' ||
          decision.sourceThreadId !== originalId || decision.turnId !== trace.observation.conditions.turnId ||
          decision.sourceRef !== trace.basis.sourceRef) throw new Error('unmatched source forecast decision');
      return verifier(stage, facts, until);
    },
    current(context) {
      const scope = recorder.readScope(scopeRef);
      if (context.pending) {
        if (context.pending.sha256 !== pendingCheck?.pendingInputSha256 ||
            context.sourceThreadId !== adoptedId || context.turnId !== pendingCheck.turnId ||
            context.forecast.decision !== 'continue-bounded') throw new Error('unexpected pending owner check');
        pendingCheck.current = true;
      }
      return {scopeRef, authorityRef: source.authorityRef, stateRef: source.stateRef,
        ...(context.pending ? {pendingInputSha256: context.pending.sha256} : {}),
        writerThreadId: scope.writerThreadId, paused: false};
    },
    ownerRequest() { throw new Error('unexpected ordinary source owner request'); }});
  const run = await session.run({input: 'Inspect current context once, then finish this original source turn.',
    deadlineMs: wall()});
  const threadId = run.sourceThreadId;
  let handoff;
  if (transfer) {
    const beforeAdoption = session.snapshot();
    if (run.status !== 'transferred' || run.sourceWritable !== false || trace.prepared !== 1 ||
        beforeAdoption.forecast?.decision !== 'prepare-handoff') throw new Error('expected forecast transfer');
    const adopted = await session.adoptTarget({deadlineMs: wall()});
    adoptedId = adopted.sourceThreadId;
    if (!adoptedId || adoptedId === threadId || adoptedId !== run.target.threadId)
      throw new Error('adopted target differs');
    const proof = await session.run({input: 'Confirm the read-only continuation after release without tools or writes.',
      deadlineMs: wall()});
    const targetHistory = await connection.transport.request('thread/read',
      {threadId: adoptedId, includeTurns: true}, mono());
    if (!followup || proof.status !== 'completed' || proof.sourceThreadId !== adoptedId ||
        !idleThread(targetHistory, adoptedId) || targetHistory.thread.turns?.length !== 3 ||
        targetHistory.thread.turns.some(turn => turn.status !== 'completed'))
      throw new Error('adopted continuation did not survive release');
    handoff = {forecast: beforeAdoption.forecast, ownerDecision: beforeAdoption.ownerDecision,
      adopted, proof, targetHistory, verifyStages, followup, pendingCheck,
      record: recorder.read('native-forecast-transfer', scopeRef)};
  }
  const history = await connection.transport.request('thread/read',
    {threadId, includeTurns: true}, mono());
  const scope = recorder.readScope(scopeRef);
  const nativeSession = sessionFileEvidence(history?.thread?.path,
    path.join(config.evidence, 'home', 'sessions'), threadId);
  const state = session.snapshot();
  if (run.status !== (transfer ? 'transferred' : hold ? 'held' : 'completed') ||
      !(transfer ? ['notLoaded', 'idle'].includes(history?.thread?.status?.type) &&
        history.thread.id === threadId : idleThread(history, threadId)) ||
      history.thread.turns?.length !== 1 || history.thread.turns[0].status !== 'completed' ||
      state.status !== (hold ? 'held' : 'ready') || state.turnCount !== (transfer ? 2 : 1) ||
      state.transfers.length !== Number(transfer) || transfer && state.transfers[0].settled !== true ||
      variant && (trace.estimates !== 1 || trace.prepared !== Number(hold || transfer) ||
        state.forecast?.decision !== (hold ? 'prepare-handoff' : 'continue-bounded') ||
        state.ownerDecision?.decision !== (hold ? 'hold-source' : 'continue-source')) ||
      scope.writerThreadId !== (adoptedId || threadId) || scope.activeTransferId !== null ||
      canonical(nativeSession.tools) !== canonical(['accord_request_handoff', 'accord_inspect_context'])) {
    throw new Error('original ordinary source or native persistence differs');
  }
  return {schema: 'accord-codex-session-native-source-start-result/v1', success: true,
    ...(variant ? {sourceForecast: trace} : {}),
    ...(handoff ? {handoff} : {}),
    binding: config.binding, source: {...source, threadId, cwd: config.workspace,
      sessionPath: nativeSession.path}, run, history, scope, sessionState: state,
    nativeSession: {path: nativeSession.path, relativePath: nativeSession.relativePath,
      tools: nativeSession.tools, rowCount: nativeSession.rowCount},
    identities: {node: {path: config.identities.node.path, sha256: sha256(process.execPath),
      version: process.version}, codex: {path: config.argv[0], sha256: sha256(config.argv[0]),
      version: config.binding.hostVersion}}, keepSha256: sha256(config.keepPath),
    providerRequestsExpected: transfer ? 5 : 2,
    claimLimit: 'Fixed responses and native protocol only. No model judgment, shared Desktop control or product acceptance.'};
}

async function runSourceRestore(config, connection, recorder, mono, wall, claimRequests, claimReceipts) {
  const priorRoot = config.restore.priorRoot;
  const portableHashes = Object.fromEntries(walkFiles(priorRoot).map(file =>
    [path.relative(priorRoot, file).split(path.sep).join('/'), sha256(file)]));
  if (canonical(portableHashes) !== canonical(config.restore.portableHashes)) {
    throw new Error('prepared original source evidence changed');
  }
  const priorManifest = readJson(path.join(priorRoot, 'manifest.json'));
  const priorPost = readJson(path.join(priorRoot, 'poststate.json'));
  const priorEnvelope = readJson(path.join(priorRoot, 'node-result.json'));
  const priorResource = readJson(path.join(priorRoot, 'controller-resource.json'));
  const priorHashes = readJson(path.join(priorRoot, 'native-sessions-sha256.json'));
  const prior = priorEnvelope.result;
  const source = config.restore.source;
  const expectedScope = config.restore.expectedScope;
  const threadId = source.threadId;
  if (priorManifest.mode !== 'source-start' || priorManifest.sourceForecast || priorEnvelope.success !== true ||
      priorPost.executionFailure !== null || priorPost.cleanupFailure !== null ||
      !releasedResource(priorResource, priorManifest) ||
      priorEnvelope.close?.nativeExit?.code !== 0 ||
      priorEnvelope.close?.connectionClosed !== true ||
      priorEnvelope.close?.stdoutEnded !== true ||
      canonical(prior?.scope) !== canonical(expectedScope) ||
      canonical(prior?.source) !== canonical({...source, cwd: prior.source.cwd,
        sessionPath: prior.source.sessionPath}) ||
      priorManifest.identities?.codex?.sha256 !== config.identities.codex.sha256 ||
      priorManifest.identities?.node?.sha256 !== config.identities.node.sha256 ||
      priorManifest.identities?.codex?.version !== config.identities.codex.version ||
      priorManifest.identities?.node?.version !== config.identities.node.version ||
      Object.keys(priorHashes).length !== 1) {
    throw new Error('portable original source or released controller differs');
  }
  const priorSource = {...source, cwd: prior.source.cwd,
    sessionPath: path.join(config.restore.sessionsRoot, ...prior.nativeSession.relativePath.split('/'))};
  const relative = prior.nativeSession.relativePath;
  if (Object.keys(priorHashes)[0] !== relative ||
      sha256(existingInside(config.restore.sessionsRoot, priorSource.sessionPath,
        'copied original source')) !== priorHashes[relative]) {
    throw new Error('copied original source bytes differ before claim');
  }
  const proof = sourceOriginProof(priorRoot, priorSource, expectedScope, config.restore.sessionsRoot);
  const stages = [], evidence = {};
  let historyBefore, pendingCheck;
  async function verify(stage, facts, deadline) {
    if (!Number.isFinite(deadline) || performance.now() >= deadline ||
        sha256(config.keepPath) !== config.keepSha256) throw new Error('source restore verifier boundary differs');
    stages.push(stage);
    const base = {decision: 'allow', scopeRef: config.restore.scopeRef,
      authorityRef: source.authorityRef, stateRef: source.stateRef,
      sourceRef: `native:${stage}:${threadId}`};
    if (stage === 'restore-prepare') {
      const native = sessionFileEvidence(facts.threadRead?.thread?.path,
        config.restore.sessionsRoot, threadId);
      if (facts.connectionId !== config.binding.connectionId ||
          facts.hostVersion !== config.binding.hostVersion ||
          canonical(facts.source) !== canonical(source) ||
          canonical(facts.expectedScope) !== canonical(expectedScope) ||
          canonical(facts.observedScope) !== canonical(expectedScope) ||
          facts.record !== null || facts.target?.threadId !== threadId ||
          facts.threadRead?.thread?.id !== threadId ||
          facts.threadRead.thread.ephemeral !== false ||
          !['idle', 'notLoaded'].includes(facts.threadRead.thread.status?.type) ||
          native.relativePath !== proof.sessionRelativePath) {
        throw new Error('source restore prepare facts differ');
      }
      evidence.prepare = {origin: proof, threadPath: facts.threadRead.thread.path,
        tools: native.tools};
      return {...base, pauseStateVerified: true, priorControllerQuiesced: true,
        pendingEffectsReconciled: true, restorationAuthorized: true, singleWriter: true,
        resumeInitializationSafe: true, sourceOriginVerified: true,
        sourceOriginEvidenceRef: `raw-thread-start:${proof.requestId}`};
    }
    if (stage === 'restore-resumed') {
      const after = facts.threadReadAfter?.thread;
      const receipt = facts.resumeReceipt;
      const native = sessionFileEvidence(after?.path, config.restore.sessionsRoot, threadId);
      historyBefore = await connection.transport.request('thread/read',
        {threadId, includeTurns: true}, deadline);
      if (facts.claimedScope?.writerThreadId !== threadId ||
          facts.claimedScope?.token === expectedScope.token ||
          facts.claimedScope?.activeTransferId !== null ||
          facts.resumeParams?.threadId !== threadId ||
          facts.resumeParams?.excludeTurns !== true ||
          path.resolve(facts.resumeParams?.cwd || '') !== config.workspace ||
          after?.id !== threadId || after.ephemeral !== false ||
          after.status?.type !== 'idle' ||
          path.resolve(after.cwd || '') !== config.workspace ||
          after.model !== 'fixture-no-model' || after.modelProvider !== 'accord_fixture' ||
          receipt?.model !== 'fixture-no-model' ||
          receipt?.modelProvider !== 'accord_fixture' ||
          receipt?.sandbox?.type !== 'readOnly' || receipt?.approvalPolicy !== 'never' ||
          native.relativePath !== proof.sessionRelativePath ||
          canonical(historyBefore?.thread?.turns) !== canonical(prior.history.thread.turns)) {
        throw new Error('source restore resumed facts differ');
      }
      evidence.resumed = {threadPath: after.path, tools: native.tools,
        historyTurns: historyBefore.thread.turns.length,
        actual: {cwd: receipt.cwd, model: receipt.model,
          modelProvider: receipt.modelProvider, sandbox: receipt.sandbox.type,
          approvalPolicy: receipt.approvalPolicy}};
      const old = historyBefore.thread.turns.at(-1);
      const records = readJsonLines(path.join(priorRoot, 'native-stdout.jsonl'));
      const last = records.findLast(row => row.method === 'thread/tokenUsage/updated' &&
        row.params.threadId === threadId);
      const end = records.findLast(row => row.method === 'turn/completed' &&
        row.params.threadId === threadId);
      if (old?.status !== 'completed' || last?.params.turnId !== old.id ||
          end?.params.turn.id !== old.id || end.params.turn.status !== 'completed' ||
          records.indexOf(last) >= records.indexOf(end)) throw new Error('original response boundary missing');
      return {...base, nativeToolEvidenceRef: `native-session-meta:${native.relativePath}`,
        lastCompleted: {sourceRef: 'fixture:checked-original', threadId, turnId: old.id,
          model: prior.history.thread.model, hostVersion: prior.binding.hostVersion,
          tokenUsage: last.params.tokenUsage, remainingTokens: null},
        continuityToolsRestored: true, targetSettingsMatch: true,
        historyRetained: true, singleWriter: true, effectsVerified: true};
    }
    throw new Error('unexpected source restore stage');
  }
  const options = {connection, recorder, scopeRef: config.restore.scopeRef,
    planResolver() { throw new Error('source restore must not create transfer'); }, verify,
    sourceForecast: {maxAgeMs: 30000,
      estimate({pending, turnId, sourceThreadId, observation, restoredFrom}) {
        if (sourceThreadId !== threadId) throw new Error('restored thread changed');
        if (pending) {
          if (pendingCheck || restoredFrom !== 'fixture:checked-original' ||
              turnId !== historyBefore.thread.turns.at(-1).id ||
              observation.reason !== 'reconciled-resume-echo') throw new Error('unbound restored offer');
          pendingCheck = {sourceThreadId, turnId, pendingInputSha256: pending.sha256,
            observationId: observation.observationId, usage: observation.usageEvent.params.tokenUsage};
        } else if (!pendingCheck?.current || turnId === pendingCheck.turnId) {
          throw new Error('restored dispatch without first-offer check');
        }
        return {sourceRef: 'fixture:restored', observationId: observation.observationId,
          paused: false, integrity: 'verified', authorityRef: source.authorityRef, stateRef: source.stateRef,
          pendingInputSha256: pending?.sha256 ?? null,
          estimates: {sourceRef: 'fixture:restored-estimates', contextTailUpperBoundTokens: 4096,
            nextWorkTokens: 4096, handoffTokens: 2048, recoveryTokens: 2048, safetyMarginTokens: 512,
            anticipatedInputTokens: 64, pendingInputTokens: 128}};
      },
      prepare() { throw new Error('no restored transfer expected'); }},
    current({pending}) {
      const scope = recorder.readScope(config.restore.scopeRef);
      if (pending && pendingCheck?.pendingInputSha256 === pending.sha256) pendingCheck.current = true;
      return {scopeRef: config.restore.scopeRef, authorityRef: source.authorityRef,
        stateRef: source.stateRef, writerThreadId: scope.writerThreadId, paused: false,
        pendingInputSha256: pending?.sha256 ?? null};
    },
    ownerRequest() { throw new Error('unexpected restored source owner request'); }};
  const scopeBefore = recorder.readScope(config.restore.scopeRef);
  const session = await restoreCodexSourceSession(options, {source, expectedScope,
    deadlineMs: wall(), resume: {cwd: config.workspace, model: 'fixture-no-model',
      modelProvider: 'accord_fixture', sandbox: 'read-only', approvalPolicy: 'never'}});
  const restoredState = session.snapshot();
  if (claimRequests.length !== 1 || claimReceipts.length !== 1) {
    throw new Error('source restore must claim scope exactly once');
  }
  const run = await session.run({input: 'Inspect current context once, then finish this restored ordinary source turn.',
    deadlineMs: wall()});
  const historyAfter = await connection.transport.request('thread/read',
    {threadId, includeTurns: true}, mono());
  const scopeAfter = recorder.readScope(config.restore.scopeRef);
  const state = session.snapshot();
  const native = sessionFileEvidence(historyAfter?.thread?.path,
    config.restore.sessionsRoot, threadId);
  const oldTurns = prior.history.thread.turns;
  if (run.status !== 'completed' || historyAfter.thread.id !== threadId ||
      canonical(historyAfter.thread.turns.slice(0, oldTurns.length)) !== canonical(oldTurns) ||
      historyAfter.thread.turns.length !== oldTurns.length + 1 ||
      historyAfter.thread.turns.at(-1)?.status !== 'completed' ||
      restoredState.sourceThreadId !== threadId || restoredState.turnCount !== 0 ||
      restoredState.transfers.length !== 0 || state.sourceThreadId !== threadId ||
      state.turnCount !== 1 || state.transfers.length !== 0 ||
      scopeAfter.writerThreadId !== threadId || scopeAfter.activeTransferId !== null ||
      scopeAfter.token === expectedScope.token || native.relativePath !== proof.sessionRelativePath ||
      canonical(native.tools) !== canonical(proof.tools)) {
    throw new Error('source restore ordinary turn or scope differs');
  }
  const before = fs.readFileSync(path.join(priorRoot, 'native-sessions', ...proof.sessionRelativePath.split('/')));
  const after = fs.readFileSync(native.path);
  if (after.length <= before.length || !after.subarray(0, before.length).equals(before)) {
    throw new Error('source restore did not append to original history');
  }
  let staleBasisError;
  try {
    await restoreCodexSourceSession(options, {source, expectedScope, deadlineMs: wall(),
      resume: {cwd: config.workspace, model: 'fixture-no-model', modelProvider: 'accord_fixture',
        sandbox: 'read-only', approvalPolicy: 'never'}});
  } catch (error) { staleBasisError = error.code; }
  if (staleBasisError !== 'RESTORE_PRECONDITION_FAILED' || claimRequests.length !== 1 ||
      canonical(recorder.readScope(config.restore.scopeRef)) !== canonical(scopeAfter)) {
    throw new Error('old acknowledged scope was not rejected without mutation');
  }
  return {schema: 'accord-codex-session-native-source-restore-result/v1', success: true,
    binding: config.binding, source, origin: proof, priorScope: expectedScope,
    restoredState, run, historyBefore, historyAfter, scopeBefore, scopeAfter, pendingCheck,
    sessionState: state, verifyStages: stages, verifyEvidence: evidence,
    claimRequests, claimReceipts, staleBasisError, nativeSession: {path: native.path,
      relativePath: native.relativePath, tools: native.tools, rowCount: native.rowCount},
    identities: {node: {path: config.identities.node.path, sha256: sha256(process.execPath),
      version: process.version}, codex: {path: config.argv[0], sha256: sha256(config.argv[0]),
      version: config.binding.hostVersion}}, keepSha256: sha256(config.keepPath),
    providerRequestsExpected: 2,
    claimLimit: 'Owner-reconciled original source via real native protocol; no transfer, new thread, effect replay, model judgment or product acceptance.'};
}

async function runRestore(config, connection, recorder, mono, wall, claimRequests, claimReceipts) {
  const priorRoot = config.restore.priorRoot;
  const priorManifest = readJson(path.join(priorRoot, 'manifest.json'));
  const priorPost = readJson(path.join(priorRoot, 'poststate.json'));
  const priorEnvelope = readJson(path.join(priorRoot, 'node-result.json'));
  const priorResource = readJson(path.join(priorRoot, 'controller-resource.json'));
  const priorSessionHashes = readJson(path.join(priorRoot, 'native-sessions-sha256.json'));
  const priorResult = priorEnvelope.result;
  const expectedScope = config.restore.expectedScope;
  const threadId = expectedScope.writerThreadId;
  const transferId = config.restore.transferId;
  if (priorManifest.schema !== 'accord-codex-session-native-evidence/v1' ||
      priorPost.executionFailure !== null || priorPost.cleanupFailure !== null ||
      priorEnvelope.success !== true || priorEnvelope.failure !== null ||
      priorManifest.identities?.codex?.sha256 !== config.identities.codex.sha256 ||
      priorManifest.identities?.codex?.version !== config.identities.codex.version ||
      priorManifest.identities?.node?.sha256 !== config.identities.node.sha256 ||
      priorManifest.identities?.node?.version !== config.identities.node.version ||
      canonical(priorResult?.adoptedSecond?.scope) !== canonical(expectedScope) ||
      priorResult?.adoptedSecond?.transferId !== transferId ||
      priorResult?.threadIds?.target2 !== threadId || !releasedResource(priorResource, priorManifest) ||
      priorEnvelope.close?.nativeExit?.code !== 0 || priorEnvelope.close?.nativeExit?.signal !== null ||
      priorEnvelope.close?.connectionClosed !== true || priorEnvelope.close?.stdoutEnded !== true ||
      priorEnvelope.close?.closeFailure !== null) {
    throw new Error('portable prior release or settled adoption evidence differs');
  }
  const priorRecord = priorResult.records?.[transferId];
  const priorHistory = priorResult.histories?.[threadId];
  if (!priorRecord || !priorHistory?.thread || priorHistory.thread.id !== threadId ||
      !Array.isArray(priorHistory.thread.turns) || priorHistory.thread.turns.length !== 2) {
    throw new Error('portable prior ledger or history differs');
  }
  const targetSessionNames = Object.keys(priorSessionHashes).filter(name => name.endsWith(`${threadId}.jsonl`));
  if (Object.keys(priorSessionHashes).length !== 3 || targetSessionNames.length !== 1) {
    throw new Error('portable prior native session inventory differs');
  }

  const verifyStages = [], verifyEvidence = {}, ownerRequests = [], contextRefs = [];
  let historyBefore = null;
  async function verifier(stage, facts, deadline) {
    if (!Number.isFinite(deadline) || performance.now() >= deadline) throw new Error('verifier deadline exceeded');
    if (sha256(config.keepPath) !== config.keepSha256) throw new Error('protected keep input changed');
    verifyStages.push(stage);
    const base = {decision: 'allow', scopeRef: config.restore.scopeRef,
      authorityRef: priorRecord.state.authorityRef, stateRef: priorRecord.state.stateRef,
      sourceRef: `native:${stage}:${transferId}`};
    if (stage === 'restore-prepare') {
      const status = facts.threadRead?.thread?.status?.type;
      const preSession = sessionFileEvidence(facts.threadRead?.thread?.path,
        config.restore.sessionsRoot, threadId);
      if (facts.connectionId !== config.binding.connectionId ||
          facts.hostVersion !== config.binding.hostVersion || facts.transferId !== transferId ||
          canonical(facts.expectedScope) !== canonical(expectedScope) ||
          canonical(facts.observedScope) !== canonical(expectedScope) ||
          facts.target?.threadId !== threadId || !['idle', 'notLoaded'].includes(status) ||
          facts.threadRead?.thread?.id !== threadId || facts.threadRead.thread.ephemeral !== false ||
          canonical(facts.record) !== canonical(priorRecord) ||
          facts.record.state.plan?.scopeRef !== config.restore.scopeRef ||
          facts.record.state.plan?.authorityRef !== priorRecord.state.authorityRef ||
          facts.record.state.plan?.stateRef !== priorRecord.state.stateRef ||
          facts.record.state.target?.threadId !== threadId ||
          preSession.relativePath !== targetSessionNames[0] ||
          !persistedToolsMatch(preSession.meta.payload.dynamic_tools, priorRecord.state.plan.target.dynamicTools) ||
          facts.record.state.connection?.connectionId === config.binding.connectionId) {
        throw new Error('restore-prepare facts differ from portable prior evidence');
      }
      verifyEvidence.prepare = {threadStatus: status, recordRevision: facts.record.revision,
        priorControllerReleased: true, expectedScope: clone(expectedScope),
        threadPath: facts.threadRead.thread.path, sessionRelativePath: preSession.relativePath,
        tools: preSession.tools};
      return {...base, pauseStateVerified: true, priorControllerQuiesced: true,
        pendingEffectsReconciled: true, restorationAuthorized: true, singleWriter: true,
        resumeInitializationSafe: true};
    }
    if (stage === 'restore-resumed') {
      const resume = facts.resumeParams;
      const receipt = facts.resumeReceipt;
      const after = facts.threadReadAfter?.thread;
      if (canonical(resume) !== canonical({threadId, excludeTurns: true, cwd: config.workspace,
          sandbox: 'read-only', approvalPolicy: 'never', model: 'fixture-no-model',
          modelProvider: 'accord_fixture'}) || facts.claimedScope?.writerThreadId !== threadId ||
          facts.claimedScope?.activeTransferId !== null ||
          facts.claimedScope?.token === expectedScope.token || after?.id !== threadId ||
          after.ephemeral !== false || after.status?.type !== 'idle' ||
          path.resolve(after.cwd) !== config.workspace || after.model !== 'fixture-no-model' ||
          after.modelProvider !== 'accord_fixture' || path.resolve(receipt?.cwd || '') !== config.workspace ||
          receipt?.model !== 'fixture-no-model' || receipt?.modelProvider !== 'accord_fixture' ||
          receipt?.approvalPolicy !== 'never' || receipt?.sandbox?.type !== 'readOnly') {
        throw new Error('restore-resumed native settings or claimed scope differ');
      }
      const sessionEvidence = sessionFileEvidence(after.path, config.restore.sessionsRoot, threadId);
      if (sessionEvidence.relativePath !== targetSessionNames[0] ||
          !persistedToolsMatch(sessionEvidence.meta.payload.dynamic_tools, priorRecord.state.plan.target.dynamicTools) ||
          canonical(sessionEvidence.tools) !== canonical(['accord_request_handoff', 'accord_inspect_context'])) {
        throw new Error('restored persistent session metadata differs');
      }
      historyBefore = await connection.transport.request('thread/read',
        {threadId, includeTurns: true}, deadline);
      if (historyBefore?.thread?.id !== threadId ||
          canonical(historyBefore.thread.turns) !== canonical(priorHistory.thread.turns)) {
        throw new Error('restored native history differs from portable prior history');
      }
      verifyEvidence.resumed = {threadPath: after.path, sessionRelativePath: sessionEvidence.relativePath,
        tools: sessionEvidence.tools, historyTurns: historyBefore.thread.turns.length,
        actual: {cwd: receipt.cwd, model: receipt.model, modelProvider: receipt.modelProvider,
          sandbox: receipt.sandbox.type, approvalPolicy: receipt.approvalPolicy},
        threadRead: {cwd: after.cwd, model: after.model, modelProvider: after.modelProvider}};
      return {...base, nativeToolEvidenceRef: `native-session-meta:${sessionEvidence.relativePath}`,
        continuityToolsRestored: true, targetSettingsMatch: true, historyRetained: true,
        singleWriter: true, effectsVerified: true};
    }
    throw new Error('unexpected restore verifier stage: ' + stage);
  }
  const options = {connection, recorder, scopeRef: config.restore.scopeRef,
    planResolver() { throw new Error('cold continuation must not create a handoff plan'); },
    verify: verifier,
    current(context) {
      const scope = recorder.readScope(config.restore.scopeRef);
      contextRefs.push({threadId: context.sourceThreadId, writerThreadId: scope.writerThreadId});
      return {scopeRef: config.restore.scopeRef, authorityRef: priorRecord.state.authorityRef,
        stateRef: priorRecord.state.stateRef, writerThreadId: scope.writerThreadId};
    },
    ownerRequest(request, context) {
      ownerRequests.push({method: request.method, threadId: request.params?.threadId || null,
        turnId: request.params?.turnId || null, phase: context.phase || 'source'});
      return {error: {code: -32601, message: 'fixed cold fixture has no owner handler for this request'}};
    }};
  const scopeBefore = recorder.readScope(config.restore.scopeRef);
  const recordsBefore = {
    'native-transfer-1': recorder.read('native-transfer-1', config.restore.scopeRef),
    'native-transfer-2': recorder.read('native-transfer-2', config.restore.scopeRef),
  };
  const session = await restoreCodexSourceSession(options, {transferId, expectedScope,
    deadlineMs: wall(), resume: {cwd: config.workspace, model: 'fixture-no-model',
      modelProvider: 'accord_fixture', sandbox: 'read-only', approvalPolicy: 'never'}});
  const restoredState = session.snapshot();
  if (claimRequests.length !== 1 || claimReceipts.length !== 1) {
    throw new Error('restore must claim the prior scope exactly once');
  }
  const runResult = await session.run({input: 'Inspect current context once, then finish this restored source turn.',
    deadlineMs: wall()});
  const historyAfter = await connection.transport.request('thread/read',
    {threadId, includeTurns: true}, mono());
  const scopeAfter = recorder.readScope(config.restore.scopeRef);
  const recordsAfter = {
    'native-transfer-1': recorder.read('native-transfer-1', config.restore.scopeRef),
    'native-transfer-2': recorder.read('native-transfer-2', config.restore.scopeRef),
  };
  const sessionState = session.snapshot();
  const evidence = sessionFileEvidence(historyAfter.thread.path, config.restore.sessionsRoot, threadId);
  const lastContext = evidence.contexts.at(-1)?.payload;
  const oldTurns = priorHistory.thread.turns;
  if (runResult.status !== 'completed' || runResult.sourceThreadId !== threadId ||
      scopeAfter.writerThreadId !== threadId || scopeAfter.activeTransferId !== null ||
      scopeAfter.token === expectedScope.token || sessionState.status !== 'ready' ||
      sessionState.sourceThreadId !== threadId || sessionState.turnCount !== 1 ||
      sessionState.transfers.length !== 1 || sessionState.transfers[0].restored !== true ||
      historyAfter.thread.id !== threadId || historyAfter.thread.turns.length !== oldTurns.length + 1 ||
      evidence.relativePath !== targetSessionNames[0] ||
      canonical(historyAfter.thread.turns.slice(0, oldTurns.length)) !== canonical(oldTurns) ||
      historyAfter.thread.turns.at(-1)?.status !== 'completed' ||
      path.resolve(lastContext?.cwd || '') !== config.workspace || lastContext?.model !== 'fixture-no-model' ||
      lastContext?.approval_policy !== 'never' || lastContext?.sandbox_policy?.type !== 'read-only') {
    throw new Error('restored ordinary run or final native history differs');
  }
  for (const transfer of ['native-transfer-1', 'native-transfer-2']) {
    if (recordsAfter[transfer].revision !== recordsBefore[transfer].revision ||
        canonical(recordsAfter[transfer].state) !== canonical(recordsBefore[transfer].state) ||
        recordsAfter[transfer].lease.writerThreadId !== threadId ||
        recordsAfter[transfer].lease.token !== scopeAfter.token) {
      throw new Error('cold restore changed settled transfer history');
    }
  }
  const files = walkFiles(config.restore.sessionsRoot);
  if (files.length !== 3) throw new Error('cold restore native session count differs');
  const targetRelative = targetSessionNames[0];
  for (const [name, expectedHash] of Object.entries(priorSessionHashes)) {
    const current = path.join(config.restore.sessionsRoot, ...name.split('/'));
    const prior = path.join(priorRoot, 'native-sessions', ...name.split('/'));
    if (name === targetRelative) {
      const before = fs.readFileSync(prior), after = fs.readFileSync(current);
      if (after.length <= before.length || !after.subarray(0, before.length).equals(before)) {
        throw new Error('restored target session did not preserve and append prior history');
      }
    } else if (sha256(current) !== expectedHash) {
      throw new Error('unrelated native session changed during restore');
    }
  }
  return {schema: 'accord-codex-session-native-restore-result/v1', success: true,
    binding: config.binding, threadIds: priorResult.threadIds,
    prior: {threadIds: priorResult.threadIds, expectedScope,
      transferId, sessionHashes: priorSessionHashes}, restoredState, run: runResult,
    historyBefore, historyAfter, recordsBefore, recordsAfter, scopeBefore, scopeAfter,
    sessionState, verifyStages, verifyEvidence, claimRequests, claimReceipts,
    contextRefs, ownerRequests, nativeSession: {path: evidence.path,
      relativePath: evidence.relativePath, tools: evidence.tools, rowCount: evidence.rowCount},
    identities: {node: {path: config.identities.node.path, sha256: sha256(process.execPath),
      version: process.version}, codex: {path: config.argv[0], sha256: sha256(config.argv[0]),
      version: config.binding.hostVersion}}, keepSha256: sha256(config.keepPath),
    providerRequestsExpected: 2,
    claimLimit: 'Controlled quiescent-controller restore using copied native history and durable ledger; no crash simulation, new thread, handoff, Goal or other host-state migration, model judgment or product acceptance.'};
}

async function run(rawConfig) {
  const config = validateConfig(rawConfig);
  if (path.resolve(process.execPath) !== path.resolve(config.identities.node.path) ||
      sha256(process.execPath) !== config.identities.node.sha256 ||
      process.version !== config.identities.node.version ||
      path.resolve(config.argv[0]) !== path.resolve(config.identities.codex.path) ||
      sha256(config.argv[0]) !== config.identities.codex.sha256 ||
      config.binding.hostVersion !== config.identities.codex.version) {
    throw new Error('bound executable identity differs before execution');
  }
  if (sha256(config.keepPath) !== config.keepSha256) throw new Error('protected keep input differs before execution');
  fs.mkdirSync(config.nativeLogRoot, {recursive: false});
  const stdoutFd = fs.openSync(path.join(config.nativeLogRoot, 'stdout.jsonl'), 'wx');
  const stderrFd = fs.openSync(path.join(config.nativeLogRoot, 'stderr.txt'), 'wx');
  const requestsFd = fs.openSync(path.join(config.nativeLogRoot, 'requests.jsonl'), 'wx');
  const native = spawn(config.argv[0], config.argv.slice(1), {
    cwd: config.workspace, env: process.env, stdio: ['pipe', 'pipe', stderrFd], windowsHide: true,
  });
  let nativeBytes = 0, connection = null, recorder = null, connectionClosed = false;
  let nativeExit = null, stdoutEnded = false, closeFailure = null;
  const exitPromise = new Promise((resolve, reject) => {
    native.once('error', reject);
    native.once('exit', (code, signal) => { nativeExit = {code, signal}; resolve(nativeExit); });
  });
  const stdoutPromise = new Promise(resolve => native.stdout.once('end', () => {
    stdoutEnded = true; resolve();
  }));
  const capture = chunk => {
    nativeBytes += chunk.length;
    if (nativeBytes > MAX_NATIVE_BYTES) {
      native.stdout.pause();
      native.stdin.destroy(new Error('native output bound exceeded'));
      return;
    }
    fs.writeSync(stdoutFd, chunk);
  };
  native.stdout.on('data', capture);
  const outgoing = new Writable({write(chunk, encoding, done) {
    try { fs.writeSync(requestsFd, chunk); native.stdin.write(chunk, encoding, done); }
    catch (error) { done(error); }
  }});
  const overall = performance.now() + (config.overallDeadlineMs - Date.now());
  const mono = (millis = 30000) => {
    const deadline = Math.min(overall, performance.now() + millis);
    if (deadline - performance.now() <= 0 || deadline - performance.now() > MAX_TIMER_MS) {
      throw new Error('native caller deadline exceeded');
    }
    return deadline;
  };
  const wall = (millis = 30000) => {
    const remaining = Math.min(config.overallDeadlineMs - Date.now(), millis);
    if (remaining <= 0) throw new Error('native caller wall deadline exceeded');
    return Date.now() + remaining;
  };
  const verifyStages = [], plans = [], ownerRequests = [], contextRefs = [];
  const claimRequests = [], claimReceipts = [];
  let activePlan = null;
  let result = null, failure = null;
  try {
    connection = createOwnedAppServerConnection({stdin: outgoing, stdout: native.stdout,
      connectionId: config.binding.connectionId, hostVersion: config.binding.hostVersion,
      maxMessageBytes: 2 * 1024 * 1024, maxJournalBytes: 12 * 1024 * 1024});
    const openedRecorder = openCarrierRecorder({path: config.recorderPath,
      create: !['restore', 'source-restore'].includes(config.mode), busyTimeoutMs: 5000});
    if (['restore', 'source-restore'].includes(config.mode)) {
      recorder = Object.freeze({
        bindScope: openedRecorder.bindScope, readScope: openedRecorder.readScope,
        readScopeTransfer: openedRecorder.readScopeTransfer,
        begin: openedRecorder.begin, compareAndSet: openedRecorder.compareAndSet,
        beginFromScope: openedRecorder.beginFromScope, settleOwnerTransfer: openedRecorder.settleOwnerTransfer,
        read: openedRecorder.read, settle: openedRecorder.settle,
        claimScope(scopeRef, expectedScope) {
          claimRequests.push({scopeRef, expectedScope: clone(expectedScope)});
          const receipt = openedRecorder.claimScope(scopeRef, expectedScope);
          claimReceipts.push(clone(receipt));
          return receipt;
        },
        close: openedRecorder.close,
      });
    } else recorder = openedRecorder;
    await connection.transport.request('initialize', {clientInfo: {
      name: 'accord_codex_session_native', title: 'Accord Codex session native fixture', version: '1'},
      capabilities: {experimentalApi: true}}, mono());
    await connection.transport.notify('initialized', {}, mono());

    function verifier(stage, facts, deadline) {
      if (!Number.isFinite(deadline) || performance.now() >= deadline) throw new Error('verifier deadline exceeded');
      if (sha256(config.keepPath) !== config.keepSha256) throw new Error('protected keep input changed');
      verifyStages.push(stage);
      if (stage === 'adopt-target') {
        if (!idleThread(facts?.targetRead, facts?.target?.threadId) ||
            facts?.record?.state?.phase !== 'source-subscription-released' ||
            facts.record.state.pendingEffect !== null || facts.record.state.writerThreadId !== facts.target.threadId) {
          throw new Error('adopt-target evidence differs');
        }
        return {decision: 'allow', scopeRef: facts.scopeRef, authorityRef: facts.authorityRef,
          stateRef: facts.stateRef, sourceRef: `native:${stage}:${facts.transferId}`,
          adoptionAuthorized: true, singleWriter: true, effectsVerified: true};
      }
      const plan = facts?.packet?.plan, sourceId = plan?.source?.threadId;
      if (!plan || facts.packet.scopeRef !== plan.scopeRef || facts.packet.authorityRef !== plan.authorityRef ||
          facts.packet.stateRef !== plan.stateRef || facts.connectionId !== config.binding.connectionId ||
          facts.hostVersion !== config.binding.hostVersion || facts.ledger?.scopeRef !== plan.scopeRef) {
        throw new Error(`verifier binding differs at ${stage}`);
      }
      const targetId = facts.target?.threadId;
      const verdict = {decision: 'allow', scopeRef: plan.scopeRef, authorityRef: plan.authorityRef,
        stateRef: plan.stateRef, sourceRef: `native:${stage}:${plan.transferId}`,
        sourceRecoveryReady: true};
      if (stage === 'prepare') {
        if (facts.sourceRead?.thread?.id !== sourceId || plan.target.cwd !== config.workspace) throw new Error('prepare evidence differs');
        verdict.targetInitializationSafe = true;
      } else if (stage === 'quiesced') {
        const afterTurn = config.sourceForecast === 'transfer' && facts.ownerDecision?.decision === 'handoff';
        if (!idleThread(facts.sourceReadAfter, sourceId) || (afterTurn
          ? plan.source.turnId !== undefined || facts.sourceTerminal != null
          : !completed(facts.sourceTerminal, sourceId, plan.source.turnId))) throw new Error('quiesced evidence differs');
        verdict.quiesced = true; verdict.noOtherWriters = true;
      } else if (stage === 'target-created') {
        const names = dynamicNames(facts.requestedSettings?.dynamicTools);
        if (!idleThread(facts.targetRead, targetId) || facts.startResponse?.thread?.id !== targetId ||
            !names.includes('accord_request_handoff') || !names.includes('accord_inspect_context')) throw new Error('target creation evidence differs');
        verdict.targetSettingsMatch = true; verdict.initializationEffectsVerified = true;
      } else if (stage === 'accepted') {
        if (!completed(facts.intakeTerminal, targetId, facts.intakeTurn?.id) || !idleThread(facts.sourceRead, sourceId)) throw new Error('intake evidence differs');
        verdict.accepted = true; verdict.sourceIdle = true; verdict.intakeEffectsVerified = true;
      } else if (stage === 'continue') {
        if (facts.recordedWriter !== 'target' || !idleThread(facts.sourceRead, sourceId)) throw new Error('continue evidence differs');
        verdict.singleWriter = true;
      } else if (stage === 'continued') {
        if (facts.recordedWriter !== 'target' || !completed(facts.continuationTerminal, targetId, facts.continuationTurn?.id)) throw new Error('continuation evidence differs');
        verdict.singleWriter = true; verdict.effectsVerified = true;
      } else if (stage === 'release') {
        if (facts.recordedWriter !== 'target' || !idleThread(facts.sourceRead, sourceId) ||
            !idleThread(facts.targetRead, targetId) || !completed(facts.continuationTerminal,
              targetId, facts.continuationTerminal?.params?.turn?.id)) throw new Error('release evidence differs');
        verdict.singleWriter = true; verdict.effectsVerified = true;
      } else throw new Error(`unknown verifier stage: ${stage}`);
      return verdict;
    }

    if (config.mode === 'source-start') {
      result = await runSourceStart(config, connection, recorder, mono, wall, verifier, verifyStages);
    } else if (config.mode === 'source-restore') {
      result = await runSourceRestore(config, connection, recorder, mono, wall,
        claimRequests, claimReceipts);
    } else if (config.mode === 'restore') {
      result = await runRestore(config, connection, recorder, mono, wall, claimRequests, claimReceipts);
    } else {
    const session = createCodexSourceSession({connection, recorder, scopeRef: 'native-session-scope',
      threadStart: {cwd: config.workspace, model: 'fixture-no-model', modelProvider: 'accord_fixture',
        sandbox: 'read-only', approvalPolicy: 'never'},
      planResolver(nativeRequest, context) {
        const ordinal = plans.length + 1;
        if (ordinal > 2 || nativeRequest.params?.threadId !== context.threadId ||
            nativeRequest.params?.turnId !== context.turnId) throw new Error('unexpected source proposal');
        const now = Date.now(), recovery = context.deadlineMs;
        if (recovery - now < 6000) throw new Error('handoff budget is too small');
        activePlan = {transferId: `native-transfer-${ordinal}`, scopeRef: 'native-session-scope',
          authorityRef: `native-authority-${ordinal}`, stateRef: `native-state-${ordinal}`,
          source: {threadId: context.threadId, turnId: context.turnId},
          target: {cwd: config.workspace, model: 'fixture-no-model', modelProvider: 'accord_fixture'},
          handoffText: ordinal === 1 ?
            'Inspect current context once, request a nested handoff once, then finish this fixed read-only intake.' :
            'Finish this fixed read-only intake without tools or writes.',
          continuation: {input: 'Complete the fixed first continuation without tools or writes.',
            sandboxPolicy: {type: 'readOnly'}},
          deadlineMs: recovery - 4000, recoveryDeadlineMs: recovery};
        plans.push(clone(activePlan));
        return activePlan;
      }, verify: verifier,
      current(context) {
        const scope = recorder.readScope('native-session-scope');
        if (!activePlan || activePlan.source.threadId !== context.sourceThreadId) throw new Error('current plan differs');
        contextRefs.push({transferId: activePlan.transferId, writerThreadId: scope.writerThreadId});
        return {scopeRef: activePlan.scopeRef, authorityRef: activePlan.authorityRef,
          stateRef: activePlan.stateRef, writerThreadId: scope.writerThreadId};
      },
      ownerRequest(request, context) {
        ownerRequests.push({method: request.method, threadId: request.params?.threadId || null,
          turnId: request.params?.turnId || null, phase: context.phase || 'source'});
        return {error: {code: -32601, message: 'fixed native fixture has no owner handler for this request'}};
      }});

    const first = await session.run({input: 'Submit one handoff proposal, inspect source context once after its queued reply, then finish this source turn without writes.', deadlineMs: wall()});
    const adoptedFirst = await session.adoptTarget({deadlineMs: wall()});
    const second = await session.run({input: 'Submit one new handoff proposal, then finish this adopted source turn.', deadlineMs: wall()});
    const adoptedSecond = await session.adoptTarget({deadlineMs: wall()});
    const sourceId = first.sourceThreadId, target1 = first.target.threadId, target2 = second.target.threadId;
    if (new Set([sourceId, target1, target2]).size !== 3 || adoptedFirst.sourceThreadId !== target1 ||
        adoptedSecond.sourceThreadId !== target2) throw new Error('native carrier identities differ');
    const histories = {};
    for (const id of [sourceId, target1, target2]) {
      histories[id] = await connection.transport.request('thread/read', {threadId: id, includeTurns: true}, mono());
    }
    const records = {
      'native-transfer-1': recorder.read('native-transfer-1', 'native-session-scope'),
      'native-transfer-2': recorder.read('native-transfer-2', 'native-session-scope'),
    };
    const scope = recorder.readScope('native-session-scope');
    const sessionState = session.snapshot();
    if (sessionState.status !== 'ready' || sessionState.sourceThreadId !== target2 ||
        sessionState.transfers.length !== 2 || sessionState.transfers.some(item => item.settled !== true) ||
        scope.writerThreadId !== target2 || scope.activeTransferId !== null) throw new Error('native post-state differs');
    result = {schema: 'accord-codex-session-native-result/v1', success: true,
      binding: config.binding, first, adoptedFirst, second, adoptedSecond,
      threadIds: {source: sourceId, target1, target2}, histories, records, scope, sessionState,
      plans, verifyStages, contextRefs, ownerRequests,
      identities: {node: {path: config.identities.node.path, sha256: sha256(process.execPath),
        version: process.version}, codex: {path: config.argv[0], sha256: sha256(config.argv[0]),
        version: config.binding.hostVersion}},
      keepSha256: sha256(config.keepPath), providerRequestsExpected: 11,
      claimLimit: 'Fixed localhost provider and evidence-based test verifier only; no model judgment, shared Desktop control, cold recovery or product acceptance.'};
    }
  } catch (error) {
    failure = {name: error?.name || 'Error', message: error?.message || String(error),
      code: error?.code || null, phase: error?.phase || null, state: error?.state || null,
      rpcRequest: error?.rpcRequest || null};
  } finally {
    try {
      if (connection) { connection.close(); connectionClosed = true; }
      if (recorder) recorder.close();
      native.stdin.end();
      const remaining = Math.max(1, Math.min(15000, config.overallDeadlineMs - Date.now()));
      let timer;
      try {
        await Promise.race([Promise.all([exitPromise, stdoutPromise]),
          new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('native natural exit timed out')), remaining); })]);
      } finally { clearTimeout(timer); }
      if (!nativeExit || nativeExit.code !== 0 || nativeExit.signal !== null || !stdoutEnded) {
        throw new Error('native app-server did not exit naturally');
      }
    } catch (error) {
      closeFailure = {name: error?.name || 'Error', message: error?.message || String(error)};
      if (!failure) failure = closeFailure;
    } finally {
      native.stdout.off('data', capture);
      for (const fd of [stdoutFd, stderrFd, requestsFd]) {
        try { fs.closeSync(fd); } catch (error) { if (!closeFailure) closeFailure = {name:error.name,message:error.message}; }
      }
    }
  }
  const document = {schema: 'accord-codex-session-native-envelope/v1', success: !failure && !closeFailure,
    result, failure, close: {connectionClosed, nativeExit, stdoutEnded, closeFailure, nativeBytes}};
  fs.writeFileSync(config.resultPath, JSON.stringify(document, null, 2) + '\n', {encoding: 'utf8', flag: 'wx'});
  process.stdout.write(JSON.stringify({kind: 'done', success: document.success,
    resultPath: config.resultPath, threadIds: result?.threadIds || null}) + '\n');
  if (!document.success) process.exitCode = 1;
}

const rl = readline.createInterface({input: process.stdin, crlfDelay: Infinity});
let received = false;
rl.on('line', line => {
  if (received) { process.stderr.write('multiple controller requests are not supported\n'); process.exitCode = 1; return; }
  received = true; rl.close(); process.stdin.destroy();
  let value;
  try { value = JSON.parse(line); }
  catch (error) { process.stderr.write(`invalid controller request: ${error.message}\n`); process.exitCode = 1; return; }
  run(value).catch(error => { process.stderr.write(`${error.stack || error}\n`); process.exitCode = 1; });
});
rl.on('close', () => { if (!received) process.exitCode = 1; });
