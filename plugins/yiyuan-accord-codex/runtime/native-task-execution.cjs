'use strict';

// Task-local execution inside the existing MCP process. Host metadata identifies
// callers; review decisions are accountable Agent judgments, never inferred human
// authorization or proof that a string names genuine evidence. No source GUI RPC.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const {spawn, spawnSync} = require('node:child_process');
const {performance} = require('node:perf_hooks');
const {setTimeout: delay} = require('node:timers/promises');
const {operate, recoverLongExecutionSource, nativeInputDiagnostic} = require('./task-checkpoint.cjs');
const capabilities = require('./codex-capabilities.cjs');
const {createExternalHandoff, createOwnedNativeRunner} = require('./external-handoff.cjs');
const {openCarrierRecorder, verifiedIntakeTurns, receiverReviewRequired} = require('./carrier-recorder.cjs');
const {readRecoveryThread, receiverItemDigest, matchesReceiverItems, consistentTurn, matchesTurnStart} = require('./carrier-handoff.cjs');
const {isDeepStrictEqual} = require('node:util');
const MAX_EVIDENCE = 4 * 1024 * 1024, MAX_TOTAL = 16 * 1024 * 1024;
const OWNERSHIP_CLAIM_LIMIT = 'Observed from this task scope recorder main database and protocol state only (SQLite read-only opens may still create or read WAL/SHM sidecar files); reflects recorded cooperative transfer state and does not by itself grant authority or prove target process liveness.';
const ACTIONS = ['inventory', 'prepare-skill', 'prepare', 'prepare-if-needed', 'inspect', 'read-evidence', 'supplement-intake', 'commit', 'release', 'review', 'cancel', 'reconcile', 'reconcile-target'];
const TARGET_WRITE_PHASES = new Set(['writer-transferred', 'first-continuation-running',
  'external-source-duty-released', 'post-release-running']);
const text = (v, n = 4096) => typeof v === 'string' && v.trim() && v.length <= n && !v.includes('\0');
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const clone = value => JSON.parse(JSON.stringify(value));
function fail(code) { throw Object.assign(new Error(code), {code}); }
function samePath(a, b) { const normalize = x => process.platform === 'win32' ? path.resolve(x).toLowerCase() : path.resolve(x); return normalize(a) === normalize(b); }
function safeDirectory(directory, create = false) {
  if (!path.isAbsolute(directory)) fail('unsafe-execution-directory');
  if (!fs.existsSync(directory)) {
    if (!create) fail('execution-directory-missing');
    safeDirectory(path.dirname(directory), true); fs.mkdirSync(directory, {mode: 0o700});
  }
  if (!fs.lstatSync(directory).isDirectory() || fs.lstatSync(directory).isSymbolicLink() || !samePath(fs.realpathSync(directory), directory)) fail('unsafe-execution-directory');
  return directory;
}
function lstatKind(targetPath) {
  try { return fs.lstatSync(targetPath); }
  catch (error) {
    if (error?.code === 'ENOENT') return null;
    throw error;
  }
}
function isRegularFileStat(stat) {
  return Boolean(stat && typeof stat.isFile === 'function' && stat.isFile());
}
function hasUnsafeOrRegularFileStat(stat, targetPath) {
  if (!stat) return false;
  if (isRegularFileStat(stat)) return true;
  if (typeof stat.isSymbolicLink === 'function' && stat.isSymbolicLink()) return true;
  if (typeof stat.isDirectory === 'function' && !stat.isDirectory()) return true;
  return typeof stat.isFile === 'function' && typeof fs.existsSync === 'function' && fs.existsSync(targetPath);
}
function safeRealpath(target) {
  return fs.realpathSync(target);
}
function safeNativeRealpath(target) {
  return typeof fs.realpathSync.native === 'function' ? fs.realpathSync.native(target) : fs.realpathSync(target);
}
function canonicalWorkspaceKey(cwd) {
  const real = safeRealpath(cwd);
  return process.platform === 'win32' ? real.toLowerCase() : real;
}
function flipWindowsDriveCase(target) {
  if (typeof target !== 'string' || !/^[A-Za-z]:[\\/]/.test(target)) return null;
  const ch = target[0];
  const flipped = ch === ch.toLowerCase() ? ch.toUpperCase() : ch.toLowerCase();
  return flipped + target.slice(1);
}
function hashMatchesWorkspaceDir(threadId, candidateCwd, dirName, realCwd = null) {
  if (!text(candidateCwd) || !path.isAbsolute(candidateCwd)) return null;
  const keys = [candidateCwd];
  if (process.platform === 'win32') keys.push(candidateCwd.toLowerCase());
  if (realCwd && samePath(candidateCwd, realCwd)) keys.push(realCwd);
  return keys.find(key => hash(JSON.stringify({threadId, cwd: key})) === dirName) ?? null;
}
function dirHasPersistedExecution(dirPath) {
  const dbPath = path.join(dirPath, 'carrier.sqlite');
  if (hasUnsafeOrRegularFileStat(lstatKind(dbPath), dbPath)) return true;
  if (typeof fs.readdirSync !== 'function') return false;
  let entries;
  try { entries = fs.readdirSync(dirPath); } catch (_) { return false; }
  for (const name of entries) {
    if (/^[a-f0-9-]{36}$/.test(name) && isRegularFileStat(lstatKind(path.join(dirPath, name, 'status.json')))) return true;
  }
  return false;
}
function safeReadExecutionJson(filePath, expectedSha256 = null) {
  if (typeof filePath !== 'string' || !filePath.trim() || !path.isAbsolute(filePath)) return null;
  if (typeof fs.lstatSync !== 'function' || typeof fs.realpathSync !== 'function' || typeof fs.readFileSync !== 'function') {
    return null;
  }
  const stat = lstatKind(filePath);
  if (!isRegularFileStat(stat) || (typeof stat.isSymbolicLink === 'function' && stat.isSymbolicLink()) ||
      (typeof stat.nlink === 'number' && stat.nlink !== 1) || stat.size > MAX_TOTAL) {
    return null;
  }
  if (!samePath(safeRealpath(filePath), filePath)) return null;
  const bytes = fs.readFileSync(filePath);
  if (bytes.length > MAX_TOTAL) return null;
  if (typeof expectedSha256 === 'string' && /^[a-f0-9]{64}$/.test(expectedSha256) && hash(bytes) !== expectedSha256) {
    return null;
  }
  const doc = JSON.parse(bytes);
  return doc && typeof doc === 'object' ? doc : null;
}
/**
 * 只读收集经核验的检查点状态文件与输入回执文件中记录的工作区路径拼写提示，绝不创建或修改任何文件。
 */
function collectWorkspaceCwdHints(checkpointSource, source, cwd, storageRoot = null) {
  const hints = [];
  const seen = new Set();
  const addHint = (candidate) => {
    if (typeof candidate !== 'string' || !candidate.trim() || !path.isAbsolute(candidate)) return;
    if (!samePath(candidate, cwd) || seen.has(candidate)) return;
    seen.add(candidate);
    hints.push(candidate);
  };
  try {
    if (typeof cwd !== 'string' || !cwd.trim() || !path.isAbsolute(cwd)) return hints;
    let statePath = null;
    if (typeof checkpointSource?.path === 'string' && path.isAbsolute(checkpointSource.path) &&
        /^[a-f0-9]{64}$/.test(checkpointSource.sha256 || '')) {
      statePath = checkpointSource.path;
      const saved = safeReadExecutionJson(statePath, checkpointSource.sha256);
      if (saved) {
        addHint(saved.cwd);
        addHint(saved.nativeInputOriginProof?.cwd);
        addHint(saved.nativeInputOriginProof?.inputBasis?.source?.cwd);
      }
    }
    let inputPath = null;
    if (statePath && statePath.endsWith('.state.json')) {
      inputPath = `${statePath.slice(0, -'.state.json'.length)}.input.json`;
    } else if (typeof source?.sessionTreeId === 'string' && source.sessionTreeId.trim() &&
        typeof fs.realpathSync === 'function') {
      const base = path.resolve(
        storageRoot || process.env.YIYUAN_ACCORD_TASK_STATE_DIR || path.join(os.homedir(), '.yiyuan-accord', 'task-state'),
      );
      const realCwd = safeRealpath(cwd);
      const canonicalCwd = process.platform === 'win32' ? realCwd.toLowerCase() : realCwd;
      const receiptId = hash(JSON.stringify({cwd: canonicalCwd, session: source.sessionTreeId}));
      inputPath = path.join(base, `${receiptId}.input.json`);
    }
    if (inputPath) {
      const nativeSource = safeReadExecutionJson(inputPath)?.nativeContextSource;
      if (nativeSource?.sessionId === source?.sessionTreeId) addHint(nativeSource?.cwd);
    }
  } catch (_) {}
  return hints;
}
function readExecutionBinding(nativeExecRoot, canonicalHash, threadId, canonicalKey, realCwd) {
  const bindingPath = path.join(nativeExecRoot, `${canonicalHash}.binding.json`);
  let stat;
  try { stat = lstatKind(bindingPath); } catch (_) { return {status: 'ambiguous'}; }
  if (stat === null) return {status: 'missing'};
  if (!isRegularFileStat(stat)) {
    return hasUnsafeOrRegularFileStat(stat, bindingPath) ? {status: 'ambiguous'} : {status: 'missing'};
  }
  try {
    if (stat.isSymbolicLink() || stat.nlink !== 1 || !samePath(safeRealpath(bindingPath), bindingPath)) {
      return {status: 'ambiguous'};
    }
    const binding = JSON.parse(readFile(bindingPath));
    const dirName = binding?.dirName;
    const workspaceKey = binding?.workspaceKey;
    if (binding?.schema !== 'yiyuan-accord-execution-binding/v1' ||
        binding.threadId !== threadId ||
        binding.canonicalKey !== canonicalKey ||
        typeof dirName !== 'string' || !/^[a-f0-9]{64}$/.test(dirName) ||
        typeof workspaceKey !== 'string' || !workspaceKey.trim() || !samePath(workspaceKey, realCwd) ||
        hash(JSON.stringify({threadId, cwd: workspaceKey})) !== dirName) {
      return {status: 'ambiguous'};
    }
    const targetDir = path.join(nativeExecRoot, dirName);
    if (lstatKind(targetDir) === null) return {status: 'ambiguous'};
    safeDirectory(targetDir, false);
    if (!dirHasPersistedExecution(targetDir)) return {status: 'ambiguous'};
    return {status: 'hit', dir: targetDir, dirName, workspaceKey};
  } catch (_) {
    return {status: 'ambiguous'};
  }
}
function bindingProvesOtherOwner(nativeExecRoot, dirName, threadId, realCwd) {
  const bindingPath = path.join(nativeExecRoot, `${dirName}.binding.json`);
  let stat;
  try { stat = lstatKind(bindingPath); } catch (_) { return false; }
  if (!isRegularFileStat(stat)) return false;
  try {
    if (stat.isSymbolicLink() || stat.nlink !== 1 || !samePath(safeRealpath(bindingPath), bindingPath)) {
      return false;
    }
    const binding = JSON.parse(readFile(bindingPath));
    if (binding?.schema !== 'yiyuan-accord-execution-binding/v1' ||
        typeof binding.threadId !== 'string' || !binding.threadId.trim() ||
        typeof binding.canonicalKey !== 'string' || !binding.canonicalKey.trim() ||
        typeof binding.workspaceKey !== 'string' || !binding.workspaceKey.trim() ||
        binding.dirName !== dirName ||
        hash(JSON.stringify({threadId: binding.threadId, cwd: binding.workspaceKey})) !== dirName ||
        hash(JSON.stringify({threadId: binding.threadId, cwd: binding.canonicalKey})) !== dirName) {
      return false;
    }
    return binding.threadId !== threadId || !samePath(binding.workspaceKey, realCwd);
  } catch (_) {
    return false;
  }
}
function writeExecutionBinding(nativeExecRoot, canonicalHash, threadId, canonicalKey, dirName, workspaceKey) {
  if (typeof fs.writeFileSync !== 'function') return;
  const bindingName = `${canonicalHash}.binding.json`;
  const bindingPath = path.join(nativeExecRoot, bindingName);
  if (typeof fs.lstatSync === 'function') {
    try {
      const existingStat = fs.lstatSync(bindingPath);
      const isRegular = typeof existingStat.isFile === 'function'
        ? existingStat.isFile()
        : !(typeof existingStat.isDirectory === 'function' && existingStat.isDirectory());
      if ((typeof existingStat.isSymbolicLink === 'function' && existingStat.isSymbolicLink()) || !isRegular) {
        return;
      }
      if (typeof existingStat.nlink === 'number' && existingStat.nlink !== 1) {
        return;
      }
      if (typeof fs.realpathSync === 'function') {
        const realRoot = fs.realpathSync(nativeExecRoot);
        const realBinding = fs.realpathSync(bindingPath);
        if (realBinding !== path.join(realRoot, bindingName)) {
          return;
        }
      }
    } catch (error) {
      if (!error || error.code !== 'ENOENT') return;
    }
  }
  const payload = JSON.stringify({
    schema: 'yiyuan-accord-execution-binding/v1',
    threadId,
    canonicalKey,
    dirName,
    workspaceKey,
  });
  if (typeof fs.renameSync === 'function') {
    const tmpPath = path.join(nativeExecRoot, `${canonicalHash}.${process.pid}.${crypto.randomUUID()}.binding.tmp`);
    let renamed = false;
    try {
      fs.writeFileSync(tmpPath, payload, {flag: 'wx', mode: 0o600});
      fs.renameSync(tmpPath, bindingPath);
      renamed = true;
    } finally {
      if (!renamed && typeof fs.unlinkSync === 'function') {
        try {
          fs.unlinkSync(tmpPath);
        } catch (_) {}
      }
    }
  } else {
    fs.writeFileSync(bindingPath, payload, {mode: 0o600});
  }
}
function dirMatchesWorkspace(dirPath, dirName, threadId, realCwd, budget = null) {
  let unresolvedStatus = false;
  if (typeof fs.readdirSync === 'function') {
    let entries;
    try { entries = fs.readdirSync(dirPath); }
    catch (error) { return {status: error?.code === 'ENOENT' ? 'none' : 'ambiguous'}; }
    for (const name of entries) {
      if (!/^[a-f0-9-]{36}$/.test(name)) continue;
      const statusPath = path.join(dirPath, name, 'status.json');
      try {
        const summary = JSON.parse(readFile(statusPath));
        const ownerThread = summary?.source?.threadId;
        const recordedCwd = summary?.workspace?.cwd;
        if (!text(ownerThread)) {
          unresolvedStatus = true;
          continue;
        }
        let workspaceKey = hashMatchesWorkspaceDir(ownerThread, recordedCwd, dirName,
          ownerThread === threadId ? realCwd : null);
        if (!workspaceKey && ownerThread === threadId) {
          unresolvedStatus = true;
          const evidenceId = summary?.stateEvidence?.evidenceId;
          if (typeof evidenceId === 'string' && /^[a-f0-9]{64}$/.test(evidenceId)) {
            const evidence = readFile(path.join(dirPath, name, evidenceId + '.json'));
            if (hash(evidence) === evidenceId) {
              workspaceKey = hashMatchesWorkspaceDir(ownerThread, JSON.parse(evidence)?.plan?.cwd, dirName, realCwd);
            }
          }
        }
        if (workspaceKey) {
          return ownerThread === threadId && samePath(workspaceKey, realCwd)
            ? {status: 'match', workspaceKey}
            : {status: 'none'};
        }
      } catch (error) {
        if (error?.code !== 'ENOENT') unresolvedStatus = true;
      }
    }
  }
  let sawSameWorkspace = false;
  const dbPath = path.join(dirPath, 'carrier.sqlite');
  let dbStat = null;
  let dbPathSafe = false;
  try {
    dbStat = lstatKind(dbPath);
    if (isRegularFileStat(dbStat)) {
      dbPathSafe = !dbStat.isSymbolicLink() && dbStat.nlink === 1 && samePath(safeRealpath(dbPath), dbPath);
    }
  } catch (_) { return {status: 'ambiguous'}; }
  if (dbStat) {
    if (!dbPathSafe) return {status: 'ambiguous'};
    if (budget && budget.sqliteProbes >= budget.maxSqliteProbes) return {status: 'ambiguous'};
    if (budget) budget.sqliteProbes += 1;
    let recorder;
    try {
      recorder = openCarrierRecorder({path: dbPath, readOnly: true});
      let otherOwner = false;
      for (const {threadId: recThread, cwd: recCwd} of recorder.inspectSourceBindings()) {
        const sameThread = recThread === threadId;
        const workspaceKey = hashMatchesWorkspaceDir(recThread, recCwd, dirName, sameThread ? realCwd : null);
        if (sameThread && typeof recCwd === 'string' && samePath(recCwd, realCwd)) {
          if (workspaceKey) return {status: 'match', workspaceKey};
          sawSameWorkspace = true;
        } else if (workspaceKey) {
          otherOwner = true;
        }
      }
      if (otherOwner && !sawSameWorkspace) return {status: 'none'};
    } catch (_) {
      return {status: 'ambiguous'};
    } finally {
      if (recorder) {
        try { recorder.close(); } catch (_) {}
      }
    }
  }
  return {status: sawSameWorkspace || unresolvedStatus ? 'ambiguous' : 'none'};
}
/**
 * 统一解析当前线程与等效大小写工作区对应的执行存储目录，并拦截同归属分叉或未决预算耗尽。
 */
function resolveExecutionDirectories(base, threadId, cwd, cwdHints = []) {
  const realCwd = safeRealpath(cwd);
  const nativeRealCwd = safeNativeRealpath(cwd);
  const canonicalKey = process.platform === 'win32' ? realCwd.toLowerCase() : realCwd;
  const canonicalHash = hash(JSON.stringify({threadId, cwd: canonicalKey}));
  const nativeExecRoot = path.join(base, 'native-executions');
  const rawCandidates = [
    canonicalKey,
    ...(process.platform === 'win32'
      ? [
        realCwd,
        nativeRealCwd,
        flipWindowsDriveCase(nativeRealCwd),
        flipWindowsDriveCase(realCwd),
        realCwd.toUpperCase(),
        samePath(cwd, realCwd) ? cwd : null,
      ]
      : []),
  ];
  if (Array.isArray(cwdHints)) {
    for (const hint of cwdHints) {
      if (typeof hint === 'string' && hint.trim() && path.isAbsolute(hint) && samePath(hint, realCwd)) {
        rawCandidates.push(hint);
        if (process.platform === 'win32') rawCandidates.push(hint.toLowerCase());
      }
    }
  }
  const directEntries = [];
  const directSeen = new Set();
  for (const key of rawCandidates) {
    if (typeof key !== 'string' || !key.trim()) continue;
    const dirName = hash(JSON.stringify({threadId, cwd: key}));
    if (directSeen.has(dirName)) continue;
    directSeen.add(dirName);
    directEntries.push({key, dirName});
  }
  const directHashes = directEntries.map(entry => entry.dirName);
  const canonicalDir = path.join(nativeExecRoot, canonicalHash);
  const rootStat = lstatKind(nativeExecRoot);
  if (rootStat === null) {
    return {
      canonicalDir, canonicalHash, directHashes, nativeExecRoot,
      matched: [], matchedDirs: [], ambiguous: false, realCwd, canonicalKey,
    };
  }
  safeDirectory(nativeExecRoot, false);
  const binding = readExecutionBinding(nativeExecRoot, canonicalHash, threadId, canonicalKey, realCwd);
  if (binding.status === 'ambiguous') {
    return {
      canonicalDir, canonicalHash, directHashes, nativeExecRoot,
      matched: [], matchedDirs: [], ambiguous: true, realCwd, canonicalKey,
    };
  }
  const matched = [];
  const seen = new Set();
  let ambiguous = false;
  for (const entry of directEntries) {
    const dir = path.join(nativeExecRoot, entry.dirName);
    const stat = lstatKind(dir);
    if (stat === null) continue;
    safeDirectory(dir, false);
    if (dirHasPersistedExecution(dir)) {
      seen.add(entry.dirName);
      const workspaceKey = (binding.status === 'hit' && binding.dirName === entry.dirName)
        ? binding.workspaceKey
        : entry.key;
      matched.push({dir, dirName: entry.dirName, workspaceKey});
    }
  }
  if (binding.status === 'hit' && !seen.has(binding.dirName)) {
    seen.add(binding.dirName);
    matched.push({dir: binding.dir, dirName: binding.dirName, workspaceKey: binding.workspaceKey});
  }
  if (matched.length > 1) {
    const matchedDirs = matched.map(item => item.dir);
    return {canonicalDir, canonicalHash, directHashes, nativeExecRoot, matched, matchedDirs, ambiguous: true, realCwd, canonicalKey};
  }
  if (process.platform === 'win32' && typeof fs.readdirSync === 'function') {
    // A known store can coexist with a legacy alias on Windows. Check the live
    // contents even when the root directory names have remained the same.
    let entries;
    try { entries = fs.readdirSync(nativeExecRoot); }
    catch (_) { fail('AMBIGUOUS_EXECUTION_OWNERSHIP'); }
    const hexDirs = entries.filter(name => /^[a-f0-9]{64}$/.test(name)).sort();
    const budget = {sqliteProbes: 0, maxSqliteProbes: 64};
    for (const name of hexDirs) {
      if (seen.has(name)) continue;
      const dir = path.join(nativeExecRoot, name);
      try {
        const stat = lstatKind(dir);
        if (!stat || !stat.isDirectory() || stat.isSymbolicLink() || !samePath(safeRealpath(dir), dir)) continue;
      } catch (error) {
        if (error?.code === 'ENOENT') continue;
        fail('AMBIGUOUS_EXECUTION_OWNERSHIP');
      }
      if (bindingProvesOtherOwner(nativeExecRoot, name, threadId, realCwd)) continue;
      const verdict = dirMatchesWorkspace(dir, name, threadId, realCwd, budget);
      if (verdict.status === 'match') {
        seen.add(name);
        matched.push({dir, dirName: name, workspaceKey: verdict.workspaceKey});
        if (matched.length > 1) {
          ambiguous = true;
          break;
        }
      } else if (verdict.status === 'ambiguous') {
        ambiguous = true;
        break;
      }
    }
  }
  if (matched.length > 1) ambiguous = true;
  const matchedDirs = matched.map(item => item.dir);
  return {canonicalDir, canonicalHash, directHashes, nativeExecRoot, matched, matchedDirs, ambiguous, realCwd, canonicalKey};
}
/** 只读检查当前任务在独立执行作用域中的有界写权属记录，不创建目录或主库/协议状态文件。 */
function inspectExecutionOwnership(source, cwd, storageRoot = null, checkpointOutputs = [], cwdHints = []) {
  const base = path.resolve(
    storageRoot || process.env.YIYUAN_ACCORD_TASK_STATE_DIR || path.join(os.homedir(), '.yiyuan-accord', 'task-state'),
  );
  try {
    if (!source || typeof source.threadId !== 'string' || !source.threadId.trim() || !path.isAbsolute(cwd || '')) {
      return null;
    }
    const resolved = resolveExecutionDirectories(base, source.threadId, cwd, cwdHints);
    if (resolved.ambiguous) fail('AMBIGUOUS_EXECUTION_OWNERSHIP');
    if (resolved.matchedDirs.length === 0) return null;
    const dir = resolved.matchedDirs[0];
    safeDirectory(dir, false);
    const dbPath = path.join(dir, 'carrier.sqlite');
    const dbStat = lstatKind(dbPath);
    if (dbStat === null) return null;
    if (!isRegularFileStat(dbStat) || dbStat.isSymbolicLink() || dbStat.nlink !== 1 || !samePath(fs.realpathSync(dbPath), dbPath)) {
      fail('DATABASE_PATH_UNSAFE');
    }
    const recorder = openCarrierRecorder({path: dbPath, readOnly: true});
    let summary;
    try {
      summary = recorder.summarizeOwnership({
        sourceThreadId: source.threadId,
        cwd: resolved.realCwd,
        checkpointOutputs,
      });
    } finally {
      recorder.close();
    }
    return {
      schema: 'yiyuan-accord-execution-ownership/v1',
      state: 'observed',
      ...summary,
      claimLimit: OWNERSHIP_CLAIM_LIMIT,
    };
  } catch (error) {
    return {
      schema: 'yiyuan-accord-execution-ownership/v1',
      state: 'unavailable',
      reason: safeCode(error),
      sourceThreadId: source?.threadId || null,
      writerOwnership: 'unknown',
      sourceWriterRelinquished: null,
      counts: null,
      delegatedCheckpointOutputs: [],
      reservedCheckpointOutputs: [],
      checkpointOutputsTruncated: false,
      relevantScopes: [],
      omittedScopes: 0,
      claimLimit: OWNERSHIP_CLAIM_LIMIT,
    };
  }
}
function closePreparation(owner) {
  const result = {directory: owner.dir, recorder: 'not-returned', directoryState: 'retained-unverified'};
  try {
    if (owner.recorder) {
      result.recorder = 'close-unverified'; owner.recorder.close(); result.recorder = 'closed';
    }
    safeDirectory(owner.dir);
    const current = fs.lstatSync(owner.dir, {bigint: true}), original = owner.identity;
    if (!original || typeof original.ino !== 'bigint' || original.ino <= 0n ||
        current.dev !== original.dev || current.ino !== original.ino) fail('preparation-directory-changed');
    fs.rmdirSync(owner.dir); // Empty only; never remove evidence or shared storage.
    result.directoryState = 'removed-empty';
  } catch (error) { result.reason = safeCode(error); }
  return result;
}
function readFile(file, limit = MAX_EVIDENCE) {
  const stat = fs.lstatSync(file);
  if (!stat.isFile() || stat.isSymbolicLink() || stat.nlink !== 1 || stat.size > limit || !samePath(fs.realpathSync(file), file)) fail('unsafe-execution-evidence');
  return fs.readFileSync(file);
}
function atomic(file, value) {
  const bytes = Buffer.from(JSON.stringify(value));
  if (bytes.length > MAX_EVIDENCE) fail('execution-evidence-limit');
  if (fs.existsSync(file)) readFile(file);
  const temporary = file + '.' + crypto.randomUUID() + '.tmp';
  try {
    const fd = fs.openSync(temporary, 'wx', 0o600);
    try { fs.writeFileSync(fd, bytes); fs.fsyncSync(fd); } finally { fs.closeSync(fd); }
    fs.renameSync(temporary, file);
  } finally { if (fs.existsSync(temporary)) fs.unlinkSync(temporary); }
}
async function launcherVersion(launch, cwd, signal) {
  if (signal !== undefined && !(signal instanceof AbortSignal)) fail('INVALID_START_SIGNAL');
  const stopReason = () => typeof signal?.reason?.code === 'string' ? signal.reason.code : 'CANCELLED';
  if (signal?.aborted) fail(stopReason());
  const child = spawn(launch.executable, [...launch.prefix, '--version'], {cwd,
    windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'], detached: process.platform !== 'win32'});
  const ownedPid = child.pid ?? null;
  let output = '', stopped = false, tooLarge = false, spawnFailed = false, exited = false, exitCode = null;
  let terminationAttempt = null, closeObserved = false;
  let terminationExitCode = null, terminationSignal = null, terminationError = null, terminationElapsedMs = null, primaryFallback = null;
  function stopOwnedVersion() {
    if (exited || ownedPid === null || child.pid !== ownedPid || child.exitCode !== null || child.signalCode !== null || terminationAttempt) return 0;
    if (process.platform === 'win32') {
      terminationAttempt = 'owned-pid-tree';
      const started = performance.now();
      try {
        const result = spawnSync(path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'taskkill.exe'),
          ['/PID', String(ownedPid), '/T', '/F'], {stdio: 'ignore', windowsHide: true, shell: false, timeout: 1000});
        terminationExitCode = result.status ?? null; terminationSignal = result.signal ?? null;
        terminationError = result.error == null ? null : result.error.code || 'TREE_STOP_FAILED';
      } catch (error) { terminationError = error.code || 'TREE_STOP_FAILED'; }
      terminationElapsedMs = performance.now() - started;
      // The retained ChildProcess handle targets only this primary, never a later PID occupant.
      if ((terminationExitCode !== 0 || terminationError || terminationSignal) && !exited &&
          child.pid === ownedPid && child.exitCode === null && child.signalCode === null) {
        const fallbackStarted = performance.now();
        primaryFallback = {attempted: true, signalSent: false, error: null};
        const onError = error => { primaryFallback.error = error.code || 'PRIMARY_STOP_FAILED'; };
        child.once('error', onError);
        try { primaryFallback.signalSent = child.kill('SIGKILL'); }
        catch (error) { primaryFallback.error = error.code || 'PRIMARY_STOP_FAILED'; }
        finally { child.removeListener('error', onError); }
        return performance.now() - fallbackStarted;
      }
    } else {
      terminationAttempt = 'owned-process-group';
      try { process.kill(-ownedPid, 'SIGKILL'); } catch (_) { /* No exit claim follows the signal alone. */ }
    }
    return 0;
  }
  child.stdout.on('data', bytes => {
    if (tooLarge) return;
    if (output.length + bytes.length > 16384) { tooLarge = true; stopOwnedVersion(); return; }
    output += bytes.toString('utf8');
  });
  child.stderr.on('data', () => {});
  const closed = new Promise(resolve => {
    child.once('error', () => { spawnFailed = true; });
    child.once('exit', code => { exited = true; exitCode = code; });
    child.once('close', code => { closeObserved = true; resolve(code); });
  });
  let timer, recoveryTimer, code, resolveStop;
  const stopping = new Promise(resolve => { resolveStop = resolve; });
  const stop = () => {
    if (stopped) return;
    stopped = true; const fallbackElapsed = stopOwnedVersion();
    recoveryTimer = setTimeout(() => resolveStop(null), Math.max(0, 1000 - fallbackElapsed));
  };
  timer = setTimeout(stop, 3000);
  signal?.addEventListener('abort', stop, {once: true});
  if (signal?.aborted) stop();
  try { code = await Promise.race([closed, stopping]); }
  finally { clearTimeout(timer); clearTimeout(recoveryTimer); signal?.removeEventListener('abort', stop); }
  if (stopped || tooLarge || spawnFailed || code !== 0 || !/^codex-cli [\w.\-]+\s*$/.test(output)) {
    if (code === null) { child.stdout.destroy(); child.stderr.destroy(); child.unref(); }
    const reason = signal?.aborted ? stopReason() : 'native-cli-version-unavailable';
    throw Object.assign(new Error(reason), {code: reason,
      processState: {pid: ownedPid, exitObserved: exited, closeObserved, exitCode, forced: stopped || tooLarge,
        terminationAttempt, terminationExitCode, terminationSignal, terminationError, terminationElapsedMs, primaryFallback, descendantVerification: 'not-independently-observed', recoveryRequired: true}});
  }
  return output.trim();
}
// Use the same native observation, conditions and estimates for advice and
// for a conditional handoff. A caller cannot choose a different task or clock.
const TOKEN_BOUND = {type: 'integer', minimum: 0, maximum: Number.MAX_SAFE_INTEGER};
const SHA256_SCHEMA = Object.freeze({type: 'string', pattern: '^[a-f0-9]{64}$'});
const CONTEXT_MAX_AGE = Object.freeze({type: 'integer', minimum: 1, maximum: Number.MAX_SAFE_INTEGER,
  description: 'Requires includeContext or contextAssessment. Caller-selected age limit for the native response boundary; defaults to 30000 ms and does not extend caller evidence.'});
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
function validContextAssessment(value) {
  const record = value => value !== null && typeof value === 'object' && !Array.isArray(value);
  const field = (value, limit) => text(value, limit) && !/[\u0000-\u001f\u007f]/u.test(value);
  const keys = ['contextGeneration', 'epoch', 'estimates', 'expectedRevision', 'integrity', 'observedAtMs', 'sourceRef', 'validUntilMs'];
  const estimateKeys = ['contextTailUpperBoundTokens', 'handoffTokens', 'nextWorkTokens',
    'recoveryTokens', 'safetyMarginTokens', 'sourceRef'];
  const count = n => Number.isSafeInteger(n) && n >= 0;
  const estimates = value?.estimates;
  if (record(estimates) && Object.hasOwn(estimates, 'anticipatedInputTokens')) {
    if (!count(estimates.anticipatedInputTokens)) return false;
    estimateKeys.unshift('anticipatedInputTokens');
  }
  return record(value) && Object.keys(value).sort().join(',') === keys.join(',')
    && field(value.epoch, 256) && typeof value.contextGeneration === 'string' && /^[a-f0-9]{64}$/.test(value.contextGeneration)
    && count(value.expectedRevision) && count(value.observedAtMs) && count(value.validUntilMs)
    && field(value.sourceRef, 2048) && ['verified', 'degraded', 'unknown'].includes(value.integrity)
    && record(estimates) && Object.keys(estimates).sort().join(',') === estimateKeys.join(',')
    && field(estimates.sourceRef, 2048)
    && ['contextTailUpperBoundTokens', 'nextWorkTokens'].every(key => count(estimates[key]))
    && ['handoffTokens', 'recoveryTokens', 'safetyMarginTokens'].every(key => count(estimates[key]) && estimates[key] > 0);
}
function assessNativeSpan(source, cwd, supplied, maxAgeMs = 30000) {
  const currentHost = source.model && source.hostVersion ? {
    threadId: source.threadId, turnId: source.turnId, model: source.model,
    hostVersion: source.hostVersion, sourceRef: 'codex-mcp-call:' + source.callId,
  } : null;
  const conditions = currentHost ? {threadId: currentHost.threadId, turnId: currentHost.turnId,
    hostVersion: currentHost.hostVersion, model: currentHost.model,
    contextGeneration: supplied.contextGeneration} : null;
  return operate({op: 'assess-context', session_id: source.sessionTreeId, cwd,
    epoch: supplied.epoch, expectedRevision: supplied.expectedRevision, conditions, nativeContext: true,
    ...(currentHost ? {currentHost} : {}), maxAgeMs,
    assessment: {conditions, epoch: supplied.epoch, observedAtMs: supplied.observedAtMs,
      validUntilMs: supplied.validUntilMs, sourceRef: supplied.sourceRef,
      integrity: supplied.integrity, estimates: supplied.estimates}});
}

function preparationHold(result, inPlaceRecovery) {
  if (result.decision !== 'prepare-handoff') return result.decision;
  // Byte pressure may justify a warning before the usage and window are
  // paired. Do not start a target on that warning alone.
  if (!Number.isSafeInteger(result.remainingAfterReserves) || result.remainingAfterReserves <= 0) {
    return 'transfer-reserve-unverified';
  }
  return inPlaceRecovery === 'insufficient' ? null : 'in-place-recovery-' + inPlaceRecovery;
}

const string = {type: 'string', minLength: 1, maxLength: 4096};
const semanticOffset = {type: 'integer', minimum: 0, maximum: 4095};
const skillQuery = {anyOf: [{...string, maxLength: 160},
  {type: 'array', minItems: 1, maxItems: 3, items: {...string, maxLength: 160}}],
  description: 'Search names and display text with 1–3 task phrases across languages. For zero matches check enabledSkillCount and loadErrorCount.'};
function skillRequestSchema(...requiredHashes) {
  const pattern = '^[a-fA-F0-9]{64}$';
  return {type: 'object', additionalProperties: false, properties: {
    originalRequest: {...string, maxLength: 16384},
    delegation: {type: 'object', additionalProperties: false, properties: {sourceRef: string, scope: {...string, maxLength: 8192}}, required: ['sourceRef', 'scope']},
    selection: {type: 'object', additionalProperties: false, properties: {name: string, path: string,
      firstSelection: {type: 'object', additionalProperties: false, properties: {
        origin: {enum: capabilities.selectionOrigins}, sourceRef: string},
        required: ['origin', 'sourceRef']},
      expectedSha256: {type: 'string', pattern},
      expectedPolicySha256: {type: ['string', 'null'], pattern,
        description: 'Use null only after verifying that the selected Skill has no agents/openai.yaml.'},
      invocationReview: {type: 'object', additionalProperties: false,
        description: 'Review the delegated effect against the source. Pin both hashes and reserve personal actions for the user.',
        properties: {disposition: {enum: ['delegated-explicit', 'personal-action-required']},
          sourceRef: string, basis: {...string, maxLength: 2048}},
        required: ['disposition', 'sourceRef', 'basis']}}, required: ['name', 'path', ...requiredHashes]},
  }, required: ['originalRequest', 'delegation', 'selection']};
}
const HANDOFF_GUIDANCE = Object.freeze({
  action: 'prepare',
  conditionalAction: 'prepare-if-needed',
  delayedWindow: 'For prepare-if-needed, inspect or cancel the same operationId on awaiting-window. The root retains responsibility. Use waitForWindow: false to skip the brief wait.',
  when: 'An independent task needs to retain responsibility after this root releases its scope.',
  beforePrepare: 'Inspect the native input and checkpoint. Bind the authorized scope and actual quiescence evidence before preparing a successor.',
  authority: 'An output-file grant covers that output. System scheduling and persistent services require separate authorization.',
  resume: 'Verify takeover before releasing the source scope. Verify host resumption separately if the source will close.',
  procedure: 'skills/deliver-demand-driven-outcome/references/native-handoff.md#ordinary-root-task-through-the-mcp-execution-interface',
});

const TOOL = Object.freeze({name: 'coordinate_task_execution',
  description: 'For an independent task handoff, use prepare or prepare-if-needed. The latter needs the same plan plus contextAssessment and inPlaceRecovery. ' +
    'Keep the entire JSON-RPC line within 128 KiB (131072 UTF-8 bytes before LF), including escapes, envelope, host metadata and any CR. ' +
    'Only verified pressure with insufficient local recovery enters review. Inventory discovers Skills and returns the handoff entry. For standalone workflow discovery use search_skill_catalog. Prepare requires a current active checkpoint, reconciled input, delegation and protected quiescence evidence. Targets start read-only. Use supplement-intake with intake and sourceRef for an observed gap before commit. Writes need protected outputs, exact hashes, independent review and a verified restricted cold resume. File snapshots cannot enforce access. The root reviews exact observations by ID and digest. Prepare, intake supplement, commit and release are asynchronous. Reconcile stopped attempts using the exact lease, record, authority and verified effects. If only intake completed, retain the source writer. See skills/deliver-demand-driven-outcome/references/native-handoff.md in the installed plugin.',
  annotations: {readOnlyHint: false, destructiveHint: true, idempotentHint: false, openWorldHint: true},
  inputSchema: {type: 'object', additionalProperties: false, properties: {
    action: {type: 'string', enum: ACTIONS}, cwd: string,
    contextAssessment: CONTEXT_ASSESSMENT, contextMaxAgeMs: CONTEXT_MAX_AGE,
    waitForWindow: {type: 'boolean',
      description: 'Only prepare-if-needed waits briefly by default for an exact delayed window, including on review. Set false for an immediate decision. Inspect or cancel by operationId. The wait grants no target authority.'},
    inPlaceRecovery: {enum: ['sufficient', 'insufficient', 'unknown'],
      description: 'For prepare-if-needed only. Explain the adequacy of local recovery at contextAssessment.sourceRef.'},
    skillQuery, semanticOffset,
    epoch: string, expectedRevision: {type: 'integer', minimum: 0}, scopeRef: string,
    model: string, effort: string, intake: {...string, maxLength: 32768},
    continuation: {...string, maxLength: 32768}, postRelease: {...string, maxLength: 32768},
    supplementSha256: {type: 'string', pattern: '^[a-f0-9]{64}$',
      description: 'After a supplement, commit requires latestSupplementSha256 here and freshly reviewed continuation and postRelease instructions.'},
    deadlineMs: {type: 'integer', minimum: 1,
      description: 'Future Unix time in milliseconds, at most 1 hour ahead for prepare and prepare-if-needed or 5 minutes for reconcile and reconcile-target.'},
    authoritySourceRef: string, quiescenceSourceRef: string,
    sandbox: {type: 'string', enum: ['read-only', 'workspace-write']},
    writeScope: {type: 'object', additionalProperties: false, properties: {authoritySourceRef: string,
      outputs: {type: 'array', minItems: 1, maxItems: 64, items: {type: 'object', additionalProperties: false,
        properties: {path: string, expectedSha256: {type: ['string', 'null'], pattern: '^[a-f0-9]{64}$'}, expectedEffect: string},
        required: ['path', 'expectedSha256', 'expectedEffect']}}}, required: ['authoritySourceRef', 'outputs']},
    applicationGraph: {type: 'boolean', description: 'On inspect, return the scoped recorder relation graph.'},
    operationId: string, reviewId: string, observationSha256: {type: 'string', pattern: '^[a-f0-9]{64}$'},
    recordRevision: {type: 'integer', minimum: 0}, recordSha256: string, leaseSha256: string,
    effectSourceRef: string, writerDisposition: {type: 'string', enum: ['source-current', 'target-retained']},
    receiverChangeSourceRef: {...string, description: 'Evidence resolving a receiver notice before first intake. Only for allow when external-known-stopped asks for it.'},
    decision: {type: 'string', enum: ['allow', 'deny']}, sourceRef: string, reason: string,
    evidenceId: {type: 'string', pattern: '^[a-f0-9]{64}$'}, offset: {type: 'integer', minimum: 0},
    maxChars: {type: 'integer', minimum: 1, maximum: 16000},
    skillRequest: skillRequestSchema(),
    skillRequests: {type: 'array', minItems: 1, maxItems: capabilities.MAX_REVIEWED_SKILLS,
      description: 'For prepare and prepare-if-needed. Ordered reviewed Skills for the first continuation. Supply this or skillRequest. Bind both hashes for every source.',
      items: skillRequestSchema('expectedSha256', 'expectedPolicySha256')},
  }, required: ['action', 'cwd']},
});

const catalogSkillRequest = skillRequestSchema('expectedSha256', 'expectedPolicySha256');
catalogSkillRequest.properties.useInCurrentTask = {type: 'boolean',
  description: 'Return the verified source in this response for application in the current task. Requires the same enabled source, pinned policy and invocation review as the native Skill item.'};
const CATALOG_TOOL = Object.freeze({name: 'search_skill_catalog',
  description: 'Supply cwd and either skillQuery to browse by task and meaning (page with semanticOffset) or skillRequest to load a reviewed Skill here or prepare it for delegation.',
  annotations: {readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false},
  inputSchema: {type: 'object', additionalProperties: false, required: ['cwd'], minProperties: 2, maxProperties: 3,
    properties: {cwd: string, skillQuery, semanticOffset, skillRequest: catalogSkillRequest}},
});

function createNativeTaskExecution(options) {
  const sourceOf = options.sourceOf, readState = options.readState || operate;
  const capability = options.capabilities || capabilities;
  const factory = options.nativeFactory || (async ({cwd, deadlineMs, signal}) => {
    const launch = capabilities.launcher(process.env.CODEX_CLI_PATH || undefined);
    const hostVersion = await launcherVersion(launch, cwd, signal);
    return createOwnedNativeRunner({executable: launch.executable,
      args: [...launch.prefix, 'app-server', '--listen', 'stdio://'], cwd, deadlineMs,
      hostVersion, signal});
  });
  const slots = new Map(), capabilitiesPending = new Set(), requestOperations = new Map();
  const pendingRecorderClosures = new Map(), sourceReads = new Map(), pendingSourceRequests = new Map();
  const pendingReconciliations = new Map();
  const windowChecks = new Map();
  let closing = false;
  function rootSource(source) {
    if (!source) fail('native-call-metadata-unavailable');
    if (source.threadId !== source.sessionTreeId) fail('shared-session-scope-requires-reconciliation');
    if (!text(source.model) || !text(source.hostVersion)) fail('native-host-metadata-unavailable');
    return source;
  }
  const cancellationCode = signal => signal?.reason?.code === 'source-host-or-turn-changed'
    ? 'source-host-or-turn-changed' : 'native-input-recovery-cancelled';
  function checkSourceRead(deadlineMs, signal) {
    if (closing || signal?.aborted) fail(cancellationCode(signal));
    if (Date.now() >= deadlineMs) fail('native-input-recovery-expired');
  }
  async function recoverSource(request, deadlineMs, signal) {
    const deadline = Math.min(deadlineMs, Date.now() + 15000);
    checkSourceRead(deadline, signal);
    const host = request.currentHost;
    const key = JSON.stringify([request.session_id, request.cwd, request.epoch, request.expectedRevision,
      request.checkpointSha256, host.threadId, host.turnId, host.model, host.hostVersion]);
    let scan = sourceReads.get(key);
    if (!scan) {
      if (sourceReads.size >= 2) fail('native-input-recovery-busy');
      scan = {waiters: 0};
      sourceReads.set(key, scan);
      const scanDeadline = Date.now() + 15000;
      scan.promise = Promise.resolve().then(() => recoverLongExecutionSource(request, () => {
        if (!scan.waiters) fail('native-input-recovery-cancelled');
        checkSourceRead(scanDeadline);
      })).finally(() => sourceReads.delete(key));
    }
    scan.waiters++;
    let timer, cancel;
    try {
      const proof = await new Promise((resolve, reject) => {
        cancel = () => {
          const code = cancellationCode(signal);
          reject(Object.assign(new Error(code), {code}));
        };
        timer = setTimeout(() => reject(Object.assign(new Error('native-input-recovery-expired'),
          {code: 'native-input-recovery-expired'})), Math.max(0, deadline - Date.now()));
        signal?.addEventListener('abort', cancel, {once: true});
        if (signal?.aborted) cancel();
        scan.promise.then(resolve, reject);
      });
      checkSourceRead(deadline, signal);
      return proof;
    } finally {
      scan.waiters--;
      clearTimeout(timer);
      signal?.removeEventListener('abort', cancel);
    }
  }
  function currentState(source, cwd, expected, stage = 'source-check', {memo, monitor = false, signal, activeWriteOutputs} = {}) {
    const request = {op: 'status', session_id: source.sessionTreeId, cwd,
      currentHost: {threadId: source.threadId, turnId: source.turnId,
        model: source.model, hostVersion: source.hostVersion, sourceRef: 'codex-mcp-call:' + source.callId}};
    const inspectionOptions = activeWriteOutputs ? {activeWriteOutputs} : undefined;
    const checks = snapshot => ({
      active: snapshot.mode === 'active', checkpoint: Boolean(snapshot.checkpoint),
      canContinue: snapshot.checkpoint?.canContinue === true,
      noReplay: !snapshot.needsNativeReplay, noResumeReconciliation: !snapshot.needsResumeReconciliation,
      hostCurrent: snapshot.hostObservationCurrent === true,
      inputReconciled: snapshot.currentInputReconciled === true, receiptPresent: Boolean(snapshot.inputReceipt?.present),
      evidenceObserved: snapshot.nativeInputEvidence?.state === 'observed',
      latestInputReconciled: snapshot.nativeInputEvidence?.latestInputReconciled === true,
      latestInputsComplete: snapshot.nativeInputEvidence?.latestNativeInputsComplete === true,
      noPendingInputs: Array.isArray(snapshot.nativeInputEvidence?.pendingInputs) && snapshot.nativeInputEvidence.pendingInputs.length === 0,
    });
    const nativeChecks = ['evidenceObserved', 'latestInputReconciled', 'latestInputsComplete', 'noPendingInputs'];
    const independent = gates => Object.entries(gates).every(([key, value]) => value || nativeChecks.includes(key));
    const sameBasis = snapshot => !expected || snapshot.epoch === expected.epoch && snapshot.revision === expected.expectedRevision;
    const protectedSource = snapshot => Boolean(snapshot.checkpointSource && /^[a-f0-9]{64}$/.test(snapshot.checkpointSource.sha256) &&
      Array.isArray(snapshot.inspection?.inputs) && snapshot.inspection.inputs.every(row => row.unchanged === true && row.stable === true));
    const savedBasis = snapshot => JSON.stringify([snapshot.epoch, snapshot.revision, snapshot.checkpointSource,
      snapshot.hostObservation, snapshot.storage]);
    const observations = [];
    const record = (snapshot, method = null) => {
      const gates = checks(snapshot), evidence = snapshot.nativeInputEvidence;
      observations.push({attempt: observations.length + 1, gates, sameBasis: sameBasis(snapshot), protectedSource: protectedSource(snapshot),
        ...(method ? {method} : {}),
        nativeInputs: {state: ['observed', 'unknown', 'unavailable'].includes(evidence?.state) ? evidence.state : 'unavailable',
          reason: safeCode({code: evidence?.reason}), pendingCount: Array.isArray(evidence?.pendingInputs) ? evidence.pendingInputs.length : null}});
      return {gates, evidence};
    };
    const reject = code => { throw Object.assign(new Error(code), {code,
      sourceObservation: {stage, observations}}); };
    const verify = snapshot => {
      if (Object.values(checks(snapshot)).some(value => !value)) reject('current-source-not-executable');
      if (!sameBasis(snapshot)) reject('source-basis-changed');
      if (!protectedSource(snapshot)) reject('protected-source-unavailable');
      const protectedInputsDigest = hash(JSON.stringify(snapshot.inspection.inputs.map(row => ({path: row.path, current: row.current}))));
      return {snapshot, facts: {sourceThreadId: source.threadId, sourceTurnId: source.turnId,
        epoch: snapshot.epoch, revision: snapshot.revision,
        authorityRef: 'native-input:' + snapshot.epoch + ':checkpoint:' + snapshot.checkpointSource.sha256,
        snapshotRef: snapshot.checkpointSource.sha256, protectedInputsDigest,
        inputComplete: true, paused: false, recoveryRequired: false}};
    };
    if (memo) {
      if (closing || signal?.aborted) fail(cancellationCode(signal));
      if (monitor && memo.proof) {
        const latest = readState(request, inspectionOptions);
        if (savedBasis(latest) !== memo.basis) reject('source-basis-changed');
        if (memo.proof.unchanged()) {
          const observed = {...latest, nativeInputEvidence: memo.proof.evidence};
          record(observed, 'unchanged-long-input-monitor');
          checkSourceRead(expected.deadlineMs, signal);
          return verify(observed);
        }
      }
    }
    let snapshot;
    for (let attempt = 1; attempt <= 2; attempt++) {
      snapshot = readState({...request, nativeInputEvidence: true}, inspectionOptions);
      const {gates, evidence} = record(snapshot);
      const eligible = independent(gates) && sameBasis(snapshot) && protectedSource(snapshot);
      if (memo && eligible && snapshot.nativeContextSourceAvailable &&
          evidence?.state === 'unknown' && evidence.reason === 'native-input-recovery-range-exceeded') {
        const basis = savedBasis(snapshot);
        return (async () => {
          let proof;
          try {
            proof = await recoverSource({...request, nativeTurnId: source.turnId, epoch: snapshot.epoch,
              expectedRevision: snapshot.revision, checkpointSha256: snapshot.checkpointSource.sha256}, expected.deadlineMs, signal);
          } catch (error) {
            const reason = nativeInputDiagnostic(error)?.readerReason ?? safeCode(error);
            record({...snapshot, nativeInputEvidence: {state: 'unknown', reason}}, 'long-input-recheck');
            reject(['source-host-or-turn-changed', 'native-input-recovery-cancelled',
              'native-input-recovery-expired', 'native-input-recovery-busy']
              .includes(reason) ? reason : 'current-source-not-executable');
          }
          const latest = readState(request, inspectionOptions);
          if (savedBasis(latest) !== basis || !proof.unchanged()) reject('source-basis-changed');
          const observed = {...latest, nativeInputEvidence: proof.evidence};
          record(observed, 'long-input-recheck');
          checkSourceRead(expected.deadlineMs, signal);
          const result = verify(observed);
          Object.assign(memo, {proof, basis});
          return result;
        })();
      }
      const transient = evidence?.state === 'unknown' && ['transcript-changed-before-read',
        'transcript-changed-during-read', 'transcript-path-changed-after-read'].includes(evidence.reason);
      if (attempt === 2 || !transient || !eligible || !Number.isSafeInteger(expected?.deadlineMs) ||
          Date.now() >= expected.deadlineMs) break;
    }
    if (memo) memo.proof = null;
    return verify(snapshot);
  }
  function resolveStore(source, cwd, create = false, cwdHints = []) {
    const base = path.resolve(options.storageRoot || process.env.YIYUAN_ACCORD_TASK_STATE_DIR || path.join(os.homedir(), '.yiyuan-accord', 'task-state'));
    const resolved = resolveExecutionDirectories(base, source.threadId, cwd, cwdHints);
    if (resolved.ambiguous) fail('AMBIGUOUS_EXECUTION_OWNERSHIP');
    const match = resolved.matched[0];
    return {
      dir: safeDirectory(match?.dir ?? resolved.canonicalDir, !match && create),
      dirName: match?.dirName ?? resolved.canonicalHash,
      workspaceKey: match?.workspaceKey ?? resolved.canonicalKey,
      canonicalHash: resolved.canonicalHash,
      canonicalKey: resolved.canonicalKey,
      nativeExecRoot: resolved.nativeExecRoot,
    };
  }
  function directory(source, cwd, create = false) {
    return resolveStore(source, cwd, create).dir;
  }
  function putEvidence(slot, value) {
    const bytes = Buffer.from(JSON.stringify(value)), evidenceId = hash(bytes);
    if (bytes.length > MAX_EVIDENCE) fail('execution-evidence-limit');
    const file = path.join(slot.dir, evidenceId + '.json');
    if (!fs.existsSync(file)) {
      if (slot.bytes + bytes.length > MAX_TOTAL) fail('execution-evidence-limit');
      fs.writeFileSync(file, bytes, {flag: 'wx', mode: 0o600}); slot.bytes += bytes.length;
    }
    else if (hash(readFile(file)) !== evidenceId) fail('execution-evidence-changed');
    return {evidenceId, sha256: evidenceId, bytes: bytes.length, complete: true};
  }
  function retainSourceFailure(slot, error) {
    if (!error.sourceObservation) return;
    try { slot.sourceFailureEvidence = putEvidence(slot, {kind: 'source-gate-failure', ...error.sourceObservation}); }
    catch (diagnosticError) { slot.sourceFailureDiagnosticError = safeCode(diagnosticError); }
  }
  function outputFiles(cwd, outputs) {
    let total = 0;
    return outputs.map(output => {
      const file = path.resolve(cwd, output.path);
      safeDirectory(path.dirname(file));
      try { fs.lstatSync(file); } catch (error) {
        if (error.code === 'ENOENT') return {path: output.path, sha256: null, bytes: 0, contentsBase64: null};
        throw error;
      }
      const bytes = readFile(file, 1024 * 1024);
      total += bytes.length;
      if (total > 1024 * 1024) fail('write-snapshot-limit');
      const sha256 = hash(bytes);
      if (hash(readFile(file, 1024 * 1024)) !== sha256) fail('write-output-unstable');
      return {path: output.path, sha256, bytes: bytes.length, contentsBase64: bytes.toString('base64')};
    });
  }
  const outputHashes = files => files.map(({path, sha256, bytes}) => ({path, sha256, bytes}));
  function writeBaseline(args, observed) {
    if (![undefined, 'read-only', 'workspace-write'].includes(args.sandbox)) fail('invalid-execution-sandbox');
    if (args.sandbox !== 'workspace-write') {
      if (args.writeScope !== undefined) fail('unexpected-write-scope');
      return null;
    }
    const scope = args.writeScope;
    if (!scope || Object.keys(scope).some(k => !['authoritySourceRef', 'outputs'].includes(k)) ||
        !text(scope.authoritySourceRef) || !Array.isArray(scope.outputs) || !scope.outputs.length || scope.outputs.length > 64 ||
        !observed.snapshot.inspection.inputs.some(row => row.path === scope.authoritySourceRef && row.current.present === true)) fail('protected-write-authority-required');
    const seen = new Set();
    for (const row of scope.outputs) {
      if (!row || Object.keys(row).some(k => !['path', 'expectedSha256', 'expectedEffect'].includes(k)) ||
          !text(row.path) || path.isAbsolute(row.path) || row.path.split(/[\\/]/).some(part => !part || part === '.' || part === '..' || /[:<>"|?*\0]|[. ]$/.test(part)) ||
          !text(row.expectedEffect) || row.expectedSha256 !== null && !/^[a-f0-9]{64}$/.test(row.expectedSha256 || '')) fail('invalid-write-output');
      const file = path.resolve(args.cwd, row.path), key = process.platform === 'win32' ? file.toLowerCase() : file;
      if (seen.has(key) || !observed.snapshot.checkpoint.outputs.some(out => samePath(path.resolve(args.cwd, out.path), file)) ||
          observed.snapshot.inspection.inputs.some(input => samePath(path.resolve(args.cwd, input.path), file))) fail('write-output-outside-bound-contract');
      seen.add(key);
    }
    const files = outputFiles(args.cwd, scope.outputs);
    if (files.some((file, i) => file.sha256 !== scope.outputs[i].expectedSha256)) fail('write-baseline-mismatch');
    return files;
  }
  function save(slot) {
    const view = slot.engine?.inspect() || slot.recovery?.view;
    if (view) slot.stateEvidence = putEvidence(slot, view);
    const summary = {operationId: slot.id, phase: view?.phase || 'preparing', busy: Boolean(view?.busy || slot.recovery?.reading || slot.recovery?.committing),
      source: {threadId: slot.source.threadId, turnId: slot.source.turnId},
      workspace: {cwd: slot.cwd, binding: 'caller-selected'},
      target: view?.target || null, writer: view?.writer || 'source',
      sourceRecovery: view?.sourceRecovery || 'retained',
      intakeSupplementCount: view?.intakeSupplements?.length ?? 0,
      ...(view?.intakeSupplements?.length ? {latestSupplementSha256:
        view.intakeSupplements.at(-1)?.supplementBinding?.receipt?.inputSha256} : {}),
      pendingEffect: view?.pendingEffect ? {kind: view.pendingEffect.kind, method: view.pendingEffect.method || null,
        requestRef: view.pendingEffect.requestRef || null} : null,
      nativeClosed: view?.nativeClosed || null, failure: slot.failure || view?.failure?.code || null,
      reviewRequest: slot.review ? {reviewId: slot.review.id, stage: slot.review.stage,
        ...(slot.review.receiverChangeSourceRequired ? {receiverChangeSourceRequired: true} : {}),
        observationSha256: slot.review.evidence.sha256, evidence: slot.review.evidence} : null,
      lastDeniedReview: slot.lastDeniedReview || null,
      stateEvidence: slot.stateEvidence || null, controllerState: slot.recovery ? 'reconciliation-only-current-process' : 'owned-current-process',
      reconciliationBasis: stoppedBasis(slot),
      targetReconciliationBasis: stoppedBasis(slot, true),
      targetRecoveryResource: slot.targetRecoveryResource || null,
      targetSettlementAttempt: slot.targetSettlementAttempt || null,
      scopeBinding: view?.reconciliation?.scopeBinding || null,
      startupFailureEvidence: slot.startupFailureEvidence || null,
      sourceFailureEvidence: slot.sourceFailureEvidence || null,
      sourceFailureDiagnosticError: slot.sourceFailureDiagnosticError || null,
      prestartRejection: slot.prestartRejection || null,
      claimLimit: 'Root must verify scope, authorization, quiescence, semantic intake/results and resource effects from the bound sources. Cooperative duty release is not host shutdown survival.'};
    atomic(path.join(slot.dir, 'status.json'), summary);
    return summary;
  }
  function stoppedRecord(slot, target = false) {
    const locator = slot.stateEvidence || slot.saved?.stateEvidence;
    if (!/^[a-f0-9]{64}$/.test(locator?.evidenceId || '') || locator.evidenceId !== locator.sha256)
      fail('stopped-record-unavailable');
    const bytes = readFile(path.join(slot.dir, locator.evidenceId + '.json'));
    if (hash(bytes) !== locator.sha256) fail('execution-evidence-changed');
    const view = JSON.parse(bytes), borrowed = slot.recorder && !slot.recorderClosed;
    const recorder = borrowed ? slot.recorder : openCarrierRecorder({path: path.join(path.dirname(slot.dir), 'carrier.sqlite')});
    try {
      const record = recorder[target ? 'inspectExternalStoppedTarget' : 'inspectExternalStopped'](slot.id, view.scopeRef);
      if (record.state.source.threadId !== slot.source.threadId) fail('operation-owner-mismatch');
      if (record.state.transferId !== slot.id || record.state.scopeRef !== view.scopeRef ||
          !text(record.state.plan?.cwd) || !samePath(record.state.plan.cwd, slot.cwd)) fail('operation-owner-mismatch');
      return {record, basis: {recordRevision: record.revision, recordSha256: hash(JSON.stringify(record.state)),
        leaseSha256: hash(JSON.stringify(record.lease))}};
    } finally { if (!borrowed) recorder.close(); }
  }
  function stoppedBasis(slot, target = false) {
    const phase = slot.engine?.inspect().phase || slot.recovery?.view.phase || slot.saved?.phase;
    if (!['held', 'cancelled-held', 'awaiting-stopped-review'].includes(phase)) return null;
    try { return stoppedRecord(slot, target).basis; } catch (_) { return null; }
  }
  async function beginReconciliation(slot, args, source, target, signal) {
    if (slot.transitionCheck || slot.review || slot.engine?.inspect().busy || slot.recovery?.committing || slot.recovery?.reading) fail('operation-busy');
    if (pendingRecorderClosures.has(slot.dir)) fail('recovery-resource-unverified');
    const resource = slot.targetRecoveryResource || slot.saved?.targetRecoveryResource;
    if (resource && resource.state !== 'closed') fail('recovery-resource-unverified');
    if ((slot.targetSettlementAttempt || slot.saved?.targetSettlementAttempt)?.state === 'outcome-unknown') fail('target-settlement-unknown');
    const original = stoppedRecord(slot, target);
    for (const key of Object.keys(original.basis)) if (args[key] !== original.basis[key]) fail('stopped-record-basis-changed');
    if (!Number.isSafeInteger(args.deadlineMs) || args.deadlineMs <= Date.now() || args.deadlineMs > Date.now() + 300000) fail('bounded-reconciliation-deadline-required');
    if (target && (!text(args.effectSourceRef) || !['source-current', 'target-retained'].includes(args.writerDisposition))) fail('invalid-target-reconciliation');
    if (target && original.record.state.writer === 'source' && args.writerDisposition !== 'source-current') fail('source-writer-must-remain-current');
    const memo = {};
    const currentObserved = await currentState(source, slot.cwd, args, 'recovery-entry', {memo, signal});
    checkSourceRead(args.deadlineMs, signal);
    if (!slots.has(slot.id) && slots.size >= 16) reclaimFinishedSlots();
    if (!slots.has(slot.id) && slots.size >= 16) fail('execution-operation-limit');
    const current = currentObserved.facts;
    const recovery = {original, current, target, args: clone(args), deadlineMs: args.deadlineMs, startCancellation: new AbortController(),
      view: {...original.record.state, phase: target ? 'reading-stopped-target' : 'awaiting-stopped-review'}};
    const fresh = {id: slot.id, dir: slot.dir, cwd: slot.cwd, source: original.record.state.source,
      caller: source, recovery, recorderClosed: false, failure: null, guardCancellation: recovery.startCancellation,
      lastDeniedReview: slot.lastDeniedReview, targetRecoveryResource: resource,
      sourceFailureEvidence: slot.sourceFailureEvidence || slot.saved?.sourceFailureEvidence,
      sourceFailureDiagnosticError: slot.sourceFailureDiagnosticError || slot.saved?.sourceFailureDiagnosticError,
      bytes: fs.readdirSync(slot.dir).filter(name => /^[a-f0-9]{64}\.json$/.test(name))
        .reduce((sum, name) => sum + readFile(path.join(slot.dir, name)).length, 0),
      recorder: openCarrierRecorder({path: path.join(path.dirname(slot.dir), 'carrier.sqlite')})};
    const checkCaller = () => {
      if (recovery.cancelled) fail(fresh.failure || 'reconciliation-cancelled');
      if (!sameHost(fresh.caller, source)) fail('source-host-or-turn-changed');
    };
    fresh.current = (stage, {monitor = false, signal: requestSignal} = {}) => {
      checkCaller();
      const owned = recovery.startCancellation.signal;
      const gateSignal = requestSignal ? AbortSignal.any([owned, requestSignal]) : owned;
      const validateSource = observation => {
        checkCaller();
        checkSourceRead(args.deadlineMs, gateSignal);
        if (hash(JSON.stringify(observation.facts)) !== hash(JSON.stringify(current))) fail('reconciliation-source-changed');
        if (target && hash(JSON.stringify(targetMaterial(fresh, observation))) !== recovery.materialSha256) fail('target-effects-or-invariants-changed');
        return observation.facts;
      };
      const observation = currentState(fresh.caller, slot.cwd, args, stage, {memo, monitor, signal: gateSignal});
      return observation?.then ? observation.then(validateSource) : validateSource(observation);
    };
    // Until registration succeeds, this frame owns the new recorder. The
    // stopped slot remains inspectable until its replacement is published.
    let registered = false;
    try {
      const rechecked = stoppedRecord({...slot, recorder: fresh.recorder, recorderClosed: false}, target);
      if (JSON.stringify(rechecked.basis) !== JSON.stringify(original.basis)) fail('stopped-record-basis-changed');
      if (target) {
        recovery.material = targetMaterial(fresh, currentObserved);
        recovery.materialSha256 = hash(JSON.stringify(recovery.material));
        recovery.reading = true;
      } else {
        const receiverChangeSourceRequired = receiverReviewRequired(original.record.state);
        const evidence = putEvidence(fresh, {stage: 'external-known-stopped', original: {state: original.record.state, ...original.basis},
          currentSource: source, currentBasis: current, currentContract: currentObserved.snapshot.checkpoint,
          currentContractSource: currentObserved.snapshot.checkpointSource, reconciliationDeadlineMs: args.deadlineMs,
          ...(receiverChangeSourceRequired ? {receiverChange: 'Check the pending notice against delivered input and effects. Cite the result with receiverChangeSourceRef before approving.'} : {}),
          requiredJudgment: 'Independently verify current authority and original pause disposition, old actor quiescence, target initialization effects (including any interrupted creation and its exact receipt), resource closure and source-retained ownership. No target turn is replayed.'});
        fresh.review = {id: crypto.randomUUID(), stage: 'external-known-stopped', evidence, receiverChangeSourceRequired, reject() {}};
      }
      if (slot.recorder) {
        slot.guardCancellation?.abort();
        closeRecorder(slot);
      }
      const summary = save(fresh);
      slots.set(slot.id, fresh); registered = true;
      recovery.timer = setTimeout(() => stop(fresh, target ? 'Target reconciliation expired' : 'Reconciliation review expired').catch(() => {}), args.deadlineMs - Date.now());
      if (target) fresh.running = prepareTargetReview(fresh).catch(async error => {
        retainSourceFailure(fresh, error);
        fresh.failure ||= recovery.cancelled && safeCode(error) === 'CANCELLED' ? 'reconciliation-cancelled' : safeCode(error);
        recovery.view = recovery.interruptedState || original.record.state;
        if (!recovery.reader) fresh.targetRecoveryResource = {state: 'unverified',
          startupFailure: clone(error.startupFailure || null), process: error.processState || null};
        try { await closeTargetReader(fresh); } finally { closeRecorder(fresh); }
      }).finally(() => { recovery.reading = false; save(fresh); });
      return summary;
    } catch (error) {
      if (!registered) {
        try { fresh.recorder.close(); }
        catch (closeError) {
          pendingRecorderClosures.set(slot.dir, fresh.recorder);
          try { Object.defineProperty(error, 'recorderCleanup', {value:
            {state: 'close-unverified', code: safeCode(closeError)}, configurable: true}); } catch (_) {}
        }
      }
      throw error;
    }
  }

  function evidenceObject(slot, id) {
    if (!/^[a-f0-9]{64}$/.test(id || '')) fail('invalid-recovery-evidence');
    const bytes = readFile(path.join(slot.dir, id + '.json'));
    if (hash(bytes) !== id) fail('execution-evidence-changed');
    return JSON.parse(bytes);
  }
  function targetMaterial(slot, observed) {
    const recovery = slot.recovery, state = recovery.original.record.state, args = recovery.args;
    const decision = evidenceObject(slot, state.verification.prepare);
    const packet = evidenceObject(slot, decision.observationSha256);
    if (decision.stage !== 'prepare' || decision.decision !== 'allow' || packet.stage !== 'prepare' ||
        hash(JSON.stringify({plan: packet.supplied.plan, source: state.source, basis: packet.supplied.basis})) !== state.planDigest) fail('original-plan-evidence-mismatch');
    const storeRoot = path.resolve(options.storageRoot || process.env.YIYUAN_ACCORD_TASK_STATE_DIR || path.join(os.homedir(), '.yiyuan-accord', 'task-state'));
    const checkpointCwdHints = collectWorkspaceCwdHints(observed?.snapshot?.checkpointSource, state.source, slot.cwd, storeRoot);
    const resolvedStore = resolveExecutionDirectories(storeRoot, state.source.threadId, slot.cwd, checkpointCwdHints);
    if (resolvedStore.ambiguous) fail('AMBIGUOUS_EXECUTION_OWNERSHIP');
    const cwdCandidates = [
      resolvedStore.matched[0]?.workspaceKey,
      ...checkpointCwdHints,
      canonicalWorkspaceKey(slot.cwd),
      safeRealpath(slot.cwd),
      safeNativeRealpath(slot.cwd),
    ].filter(c => typeof c === 'string' && c.trim());
    if (typeof state.plan?.cwd === 'string' && samePath(state.plan.cwd, slot.cwd) && !cwdCandidates.includes(state.plan.cwd)) {
      cwdCandidates.push(state.plan.cwd);
    }
    const matchingCwd = cwdCandidates
      .find(candidate => hash(JSON.stringify({threadId: state.source.threadId, cwd: candidate, scope: packet.requestedScope})) === state.scopeRef);
    if (!text(packet.requestedScope) || !matchingCwd) fail('original-scope-binding-mismatch');
    const scopeBinding = {requestedScope: packet.requestedScope, cwd: matchingCwd, sourceThreadId: state.source.threadId, scopeRef: state.scopeRef};
    for (const input of packet.checkpoint.inputs) {
      const now = observed.snapshot.inspection.inputs.find(row => row.path === input.path);
      if (!now || hash(JSON.stringify(now.current)) !== hash(JSON.stringify(input.observed))) fail('original-input-invariants-changed');
    }
    if (hash(JSON.stringify(observed.snapshot.checkpoint.outputs)) !== hash(JSON.stringify(packet.checkpoint.outputs))) fail('original-output-contract-changed');
    const effectRow = observed.snapshot.inspection.inputs.find(row => row.path === args.effectSourceRef && row.current.present);
    const effectPath = args.effectSourceRef;
    if (path.isAbsolute(effectPath) || path.win32.parse(effectPath).root ||
        effectPath.split(/[\\/]/).some(part => !part || part === '.' || part === '..' ||
          process.platform === 'win32' && part.includes(':'))) fail('unsafe-effect-source');
    const file = path.resolve(slot.cwd, effectPath);
    safeDirectory(path.dirname(file));
    const bytes = readFile(file), effectSha256 = hash(bytes);
    if (effectRow && effectSha256 !== effectRow.current.sha256 || hash(readFile(file)) !== effectSha256) fail('effect-source-changed');
    const effects = JSON.parse(bytes);
    if (effects.kind !== 'external-target-effects/v1' || effects.operationId !== slot.id || effects.recordSha256 !== recovery.original.basis.recordSha256 ||
        !text(effects.actorSourceRef) || !text(effects.authoritySourceRef) || !Array.isArray(effects.unresolved) || effects.unresolved.length ||
        !Array.isArray(effects.effects) || !effects.effects.length || effects.effects.length > 64 || effects.effects.some(row =>
          !text(row.sourceRef) || !['no-effect-verified', 'applied-verified', 'partial-effects-reviewed'].includes(row.disposition))) fail('target-effects-unresolved');
    if (receiverReviewRequired(state) && !text(effects.receiverChangeSourceRef)) fail('receiver-change-unresolved');
    const outputs = state.plan.writeScope?.outputs || packet.checkpoint.outputs;
    if (state.plan.writeScope) evidenceObject(slot, packet.writes.baseline.evidence.sha256);
    const files = outputFiles(slot.cwd, outputs);
    const effectEvidence = putEvidence(slot, {kind: 'external-target-effect-source/v1',
      path: effectPath, sha256: effectSha256, contentsBase64: bytes.toString('base64')});
    return {scopeBinding, effects, effectSource: {path: effectPath, sha256: effectSha256, evidence: effectEvidence},
      originalPrepareEvidence: decision.observationSha256, originalBaseline: packet.writes?.baseline || null,
      currentOutputs: outputHashes(files), currentOutputEvidence: putEvidence(slot, {kind: 'selected-write-files', files})};
  }
  async function closeTargetReader(slot) {
    const recovery = slot.recovery;
    if (!recovery.reader) return;
    // Cancellation and review share both the close and its durable outcome.
    recovery.closing ||= drainTargetReader(slot);
    return recovery.closing;
  }
  async function drainTargetReader(slot) {
    const recovery = slot.recovery;
    const closure = await recovery.reader.close(recovery.checkReceiver);
    const closed = closure.closed === true && closure.primaryProcessClosed === true && closure.exitObserved === true &&
      closure.closeObserved === true && closure.forced === false && closure.exitCode === 0 && closure.signal === null &&
      closure.recoveryRequired === false && closure.terminationAttempt === null;
    const resource = {...slot.targetRecoveryResource, state: closed ? 'closed' : 'unverified', closure};
    if (recovery.checkReceiver && closure.receiverCheck !== 'unchanged') {
      // No business turn ran here. Invalidate stale effect reviews, never
      // change the writer or replace the original failure and pending work.
      const {record, basis} = recovery.original;
      const next = {...record.state, receiverInterruption: {
        connectionId: resource.connectionId, hostVersion: resource.hostVersion,
        priorRecordSha256: basis.recordSha256, closure}};
      try {
        if (putEvidence(slot, record.state).sha256 !== basis.recordSha256) fail('stopped-record-basis-changed');
        slot.recorder.compareAndSet(slot.id, record.revision, next, record.lease);
        recovery.view = recovery.interruptedState = next;
      } catch (error) {
        slot.targetRecoveryResource = {...resource, state: 'unverified', interruptionError: safeCode(error)};
        save(slot);
        throw error;
      }
    }
    slot.targetRecoveryResource = resource;
    save(slot); return closure;
  }
  // Two identical reads can both disagree with what the original
  // writer actually received. Check known facts before asking for review.
  function matchesPriorTurn(saved, row) {
    if (row?.id !== saved.turnId || row.status !== saved.terminal) return false;
    const {events, terminal} = saved.observation ?? saved;
    const turn = terminal?.params?.turn;
    if (turn && (!consistentTurn(turn, saved.threadId) ||
        !isDeepStrictEqual(turn.error ?? null, row.error ?? null))) return false;
    const shown = turn?.items?.map(receiverItemDigest) ?? saved.terminalItems;
    const items = (events ?? []).map(event => event.itemSha256).filter(Boolean);
    if (!shown && !items.length) return true;
    if (!Array.isArray(row.items) || row.itemsView !== undefined && row.itemsView !== 'full') return false;
    const actual = row.items.map(receiverItemDigest);
    const complete = items.length === events?.length && events.some(e => e.itemType === 'userMessage');
    return (!shown || matchesReceiverItems(actual, shown, (turn?.itemsView ?? saved.itemsView) === 'full')) &&
      matchesReceiverItems(actual, items, complete);
  }
  async function targetFacts(slot, signal) {
    await slot.current('before-target-recovery-read', {signal});
    const recovery = slot.recovery, state = recovery.original.record.state;
    recovery.checkReceiver();
    const sameReader = () => ['connectionId', 'hostVersion'].every(key => recovery.reader?.[key] === recovery.nativeReader[key]);
    if (!sameReader()) fail('target-reader-identity-changed');
    const end = performance.now() + Math.max(1, recovery.deadlineMs - Date.now());
    const reads = [], ids = new Set();
    const reply = await readRecoveryThread(state.target.threadId, async (method, params) => {
      if (closing || signal?.aborted) fail(cancellationCode(signal));
      if (!sameReader()) fail('target-reader-identity-changed');
      recovery.checkReceiver();
      let armed = false;
      const result = await recovery.reader.request(method, params, end, ref => {
        if (armed || !sameReader() || ref?.connectionId !== recovery.nativeReader.connectionId ||
            ref.hostVersion !== recovery.nativeReader.hostVersion || ref.method !== method ||
            !text(ref.requestId) || ids.has(ref.requestId)) fail('target-reader-identity-changed');
        armed = true;
        ids.add(ref.requestId);
        reads.push({...clone(ref), paramsSha256: hash(JSON.stringify(params))});
        slot.targetRecoveryResource.lastReadRequest = clone(ref); save(slot);
      });
      if (!armed || !sameReader()) fail('target-reader-identity-changed');
      recovery.checkReceiver();
      return result;
    });
    await slot.current('after-target-recovery-read', {signal});
    recovery.checkReceiver();
    if (!reads.length || !sameReader()) fail('target-reader-identity-changed');
    recovery.readRequest = {...reads.at(-1), sequence: putEvidence(slot, reads)};
    const thread = reply?.thread;
    if (thread?.id !== state.target.threadId || thread.ephemeral !== false ||
        !['idle', 'notLoaded'].includes(thread.status?.type) || !Array.isArray(thread.turns) ||
        thread.turns.length > state.turnStarts || new Set(thread.turns.map(turn => turn.id)).size !== thread.turns.length ||
        thread.turns.some(turn => !text(turn.id) || !['completed', 'interrupted', 'failed'].includes(turn.status))) fail('target-activity-unresolved');
    const intakes = verifiedIntakeTurns(state);
    if (!intakes) fail('target-terminal-evidence-mismatch');
    // The sender issues at most one turn at a time. The observed
    // prefix must keep its positions, including a stopped writer.
    // A final unacknowledged request may or may not have taken effect.
    const observed = [...intakes, state.firstContinuation, state.postReleaseTurn, state.stoppedTurn].filter(Boolean);
    const pending = state.pendingEffect;
    const tail = thread.turns.at(-1);
    if (thread.turns.some(turn => !consistentTurn(turn, thread.id)) ||
        observed.some((turn, index) => turn.threadId !== thread.id || !matchesPriorTurn(turn, thread.turns[index])) ||
        state.writer === 'source' && thread.turns.length !== intakes.length ||
        pending?.kind === 'native-turn' && (tail?.id !== pending.turnId ||
          Object.hasOwn(pending, 'terminal') && tail.status !== pending.terminal)) {
      fail('target-terminal-evidence-mismatch');
    }
    const latest = state.lastNativeReceipt;
    if (latest?.method === 'turn/start') {
      const start = latest.response;
      const known = thread.turns.find(row => row.id === start?.turn?.id);
      if (known && !matchesTurnStart(start, thread.id, known.id, known.status))
        fail('target-terminal-evidence-mismatch');
    }
    return {id: thread.id, ephemeral: thread.ephemeral, status: thread.status, turns: thread.turns};
  }
  async function prepareTargetReview(slot) {
    const recovery = slot.recovery;
    await slot.current('before-target-recovery-start');
    slot.targetRecoveryResource = {state: 'starting'}; save(slot);
    recovery.reader = await factory({cwd: slot.cwd, source: slot.caller,
      deadlineMs: Math.min(recovery.deadlineMs, Date.now() + 10000), signal: recovery.startCancellation.signal});
    slot.targetRecoveryResource = {state: 'open', connectionId: recovery.reader.connectionId, hostVersion: recovery.reader.hostVersion}; save(slot);
    // A queued pause need not be present in either history snapshot.
    // Cover initialization, review, every page and the final stdout drain.
    const check = recovery.reader.receiverGuard?.(recovery.original.record.state.target.threadId, null, 'restore-prepare');
    if (typeof check !== 'function') fail('target-reader-unverified');
    recovery.checkReceiver = () => {
      try { check(); } catch { fail('target-reader-basis-changed'); }
    };
    await slot.current('after-target-recovery-start');
    if (!text(recovery.reader.connectionId) || recovery.reader.connectionId === recovery.original.record.state.connection.connectionId ||
        recovery.reader.connectionId === recovery.original.record.state.priorNative?.connection?.connectionId ||
        !text(recovery.reader.hostVersion)) fail('target-reader-identity-changed');
    recovery.nativeReader = {connectionId: recovery.reader.connectionId, hostVersion: recovery.reader.hostVersion,
      originalHostVersion: recovery.original.record.state.connection.hostVersion,
      versionChanged: recovery.reader.hostVersion !== recovery.original.record.state.connection.hostVersion};
    recovery.nativeFacts = await targetFacts(slot);
    const evidence = putEvidence(slot, {stage: 'external-known-stopped-target', original: recovery.original,
      originalStateEvidence: putEvidence(slot, recovery.original.record.state), currentSource: slot.caller,
      currentBasis: recovery.current, material: recovery.material, nativeFactsEvidence: putEvidence(slot, recovery.nativeFacts),
      nativeReader: recovery.nativeReader, readRequest: recovery.readRequest, writerDisposition: recovery.args.writerDisposition,
      requiredJudgment: 'Independently verify this current reader can completely read the original target facts, including any reported version change; a version label alone proves no protocol equivalence. Check any receiver interruption against its source, including earlier notices. Empty history does not resolve a queue change. Verify original actors cannot dispatch, all material local/external effects and pauses, unchanged original inputs, current authority and explicit writer disposition. notLoaded is connection-local, not proof of no other controller. Statements/selected bytes are not authorization or whole-workspace proof. No resume, replay, business completion or source release is inferred.'});
    recovery.view = {...recovery.view, phase: 'awaiting-target-effect-review'};
    slot.review = {id: crypto.randomUUID(), stage: 'external-known-stopped-target', evidence, reject() {}};
  }
  async function finishTargetReconciliation(slot, args, source, decision, review, signal) {
    const recovery = slot.recovery;
    if (recovery.committing) fail('operation-busy');
    recovery.committing = true;
    try {
      if (args.decision !== 'allow') { recovery.view = recovery.original.record.state; return save(slot); }
      const facts = await targetFacts(slot, signal);
      if (hash(JSON.stringify(facts)) !== hash(JSON.stringify(recovery.nativeFacts))) fail('target-facts-changed');
      const readerClosed = await closeTargetReader(slot);
      if (slot.targetRecoveryResource.state !== 'closed') fail('recovery-resource-unverified');
      if (readerClosed.receiverCheck === 'changed') fail('target-reader-basis-changed');
      if (readerClosed.receiverCheck !== 'unchanged') fail('target-reader-unverified');
      if (['connectionId', 'hostVersion'].some(key => recovery.reader[key] !== recovery.nativeReader[key])) fail('target-reader-identity-changed');
      const current = await slot.current('target-recovery-settlement', {signal}), exact = stoppedRecord(slot, true);
      if (JSON.stringify(exact.basis) !== JSON.stringify(recovery.original.basis)) fail('stopped-record-basis-changed');
      const state = exact.record.state, receipt = {kind: 'external-known-stopped-target', ...exact.basis,
        ...(receiverReviewRequired(state) ? {receiverChangeSourceRef: recovery.material.effects.receiverChangeSourceRef} : {}),
        originalFailure: state.failure, originalDeadlineMs: state.plan.deadlineMs,
        originalStateEvidence: putEvidence(slot, state).sha256, currentSource: source, currentBasis: current,
        recoveryDeadlineMs: recovery.deadlineMs,
        scopeBinding: recovery.material.scopeBinding, writerDisposition: recovery.args.writerDisposition,
        decision: args.decision, sourceRef: args.sourceRef, observationSha256: review.evidence.sha256,
        decisionEvidence: decision.sha256, materialSha256: recovery.materialSha256,
        nativeFactsSha256: hash(JSON.stringify(facts)), nativeReader: recovery.nativeReader, nativeReadRequest: recovery.readRequest, readerClosed};
      slot.targetSettlementAttempt = {id: crypto.randomUUID(), state: 'outcome-unknown',
        recordRevision: exact.record.revision, leaseSha256: exact.basis.leaseSha256, decisionEvidence: decision.sha256};
      save(slot);
      const settled = slot.recorder.settleExternalStoppedTarget(slot.id, exact.record.revision, exact.record.lease, receipt);
      const seen = slot.recorder.read(slot.id, state.scopeRef), scope = slot.recorder.readScope(state.scopeRef);
      recovery.view = seen.state;
      if (seen.revision !== settled.revision || JSON.stringify(scope) !== JSON.stringify(settled.scope) ||
          seen.state.phase !== 'external-target-reconciled' || seen.state.reconciliation.decisionEvidence !== decision.sha256) fail('target-settlement-unknown');
      slot.targetSettlementAttempt.state = 'observed-settled';
      await slot.current('after-target-recovery-settlement', {signal}); return save(slot);
    } catch (error) {
      slot.failure = safeCode(error);
      try { recovery.view = slot.recorder.read(slot.id, recovery.original.record.state.scopeRef).state; } catch (_) { /* Keep the unknown outcome. */ }
      if (slot.targetSettlementAttempt?.state === 'outcome-unknown' &&
          ['CAS_CONFLICT', 'EXTERNAL_TARGET_NOT_SETTLEABLE'].includes(error.code)) slot.targetSettlementAttempt.state = 'not-applied';
      throw error;
    }
    finally {
      clearTimeout(recovery.timer);
      try { await closeTargetReader(slot); } finally {
        recovery.committing = false; closeRecorder(slot); save(slot);
      }
    }
  }
  async function finishReconciliation(slot, args, source, decision, review, signal) {
    const recovery = slot.recovery;
    recovery.committing = true;
    clearTimeout(recovery.timer);
    try {
      if (args.decision !== 'allow') { recovery.view = recovery.original.record.state; return save(slot); }
      const current = await slot.current('source-recovery-settlement', {signal}), exact = stoppedRecord(slot);
      if (JSON.stringify(exact.basis) !== JSON.stringify(recovery.original.basis)) fail('stopped-record-basis-changed');
      const record = exact.record, receipt = {kind: 'external-known-stopped', ...exact.basis,
        ...(record.state.pendingEffect ? {originalPendingEffect: record.state.pendingEffect} : {}),
        ...(review.receiverChangeSourceRequired ? {receiverChangeSourceRef: args.receiverChangeSourceRef} : {}),
        originalPhase: record.state.phase, originalFailure: record.state.failure,
        originalDeadlineMs: record.state.plan.deadlineMs, currentSource: source, currentBasis: current,
        decision: args.decision, sourceRef: args.sourceRef, observationSha256: review.evidence.sha256,
        decisionEvidence: decision.sha256};
      const settled = slot.recorder.settleExternalStopped(slot.id, record.revision, record.lease, receipt);
      const observed = slot.recorder.read(slot.id, record.state.scopeRef), scope = slot.recorder.readScope(record.state.scopeRef);
      recovery.view = observed.state;
      if (observed.revision !== settled.revision || JSON.stringify(scope) !== JSON.stringify(settled.scope) ||
          observed.state.phase !== 'external-source-retained' || JSON.stringify(observed.state.reconciliation) !== JSON.stringify(receipt)) fail('reconciliation-settlement-unknown');
      await slot.current('after-source-recovery-settlement', {signal});
      return save(slot);
    } catch (error) {
      slot.failure = safeCode(error); save(slot); throw error;
    } finally {
      recovery.committing = false; closeRecorder(slot); save(slot);
    }
  }
  function load(source, cwd, id) {
    if (!/^[a-f0-9-]{36}$/.test(id || '')) fail('invalid-operation-id');
    const slot = slots.get(id);
    if (slot) {
      if (source.threadId !== slot.source.threadId || !samePath(cwd, slot.cwd)) fail('operation-owner-mismatch');
      slot.caller = source;
      return slot;
    }
    const base = path.resolve(options.storageRoot || process.env.YIYUAN_ACCORD_TASK_STATE_DIR || path.join(os.homedir(), '.yiyuan-accord', 'task-state'));
    const cwdHints = process.platform === 'win32' ? collectWorkspaceCwdHints(null, source, cwd, base) : [];
    const resolved = resolveExecutionDirectories(base, source.threadId, cwd, cwdHints);
    let execDir = null;
    if (resolved.ambiguous) fail('AMBIGUOUS_EXECUTION_OWNERSHIP');
    if (resolved.matchedDirs.length === 1) {
      execDir = safeDirectory(resolved.matchedDirs[0], false);
    } else {
      const idMatch = resolved.directHashes.find(hex => isRegularFileStat(lstatKind(path.join(resolved.nativeExecRoot, hex, id, 'status.json'))));
      execDir = safeDirectory(idMatch ? path.join(resolved.nativeExecRoot, idMatch)
        : path.join(resolved.nativeExecRoot, resolved.directHashes[1] || resolved.directHashes[0]), false);
    }
    const dir = safeDirectory(path.join(execDir, id));
    const summary = JSON.parse(readFile(path.join(dir, 'status.json')));
    if (summary.operationId !== id || summary.source.threadId !== source.threadId) fail('operation-owner-mismatch');
    return {id, dir, cwd, source, lastDeniedReview: summary.lastDeniedReview, saved: {...summary, busy: null, controllerState: 'not-owned-current-process',
      recovery: 'Read retained evidence; no execution, cancellation of an unknown process, or replay is authorized by this record.'}};
  }
  function handoffGraph(slot, caller) {
    const subject = {operationId: slot.id, threadId: caller.threadId, workspace: slot.cwd};
    const graph = {schema: 'yiyuan-accord-relation-graph/v1', domain: 'application',
      state: 'unavailable', subject, sources: {}, nodes: [], edges: [],
      observations: {scopeWriter: 'unknown', firstContinuation: 'unknown', coldBinding: 'unknown'}};
    let opened;
    try {
      let view = slot.engine?.inspect() || slot.recovery?.view;
      if (!view) {
        const locator = slot.saved?.stateEvidence;
        if (!/^[a-f0-9]{64}$/.test(locator?.evidenceId || '') || locator.evidenceId !== locator.sha256) fail('scope-evidence-unavailable');
        const bytes = readFile(path.join(slot.dir, locator.evidenceId + '.json'));
        if (hash(bytes) !== locator.sha256) fail('scope-evidence-changed');
        view = JSON.parse(bytes);
      }
      const scopeRef = view.scopeRef;
      if (!/^[a-f0-9]{64}$/.test(scopeRef || '') || view.transferId !== slot.id ||
          view.source?.threadId !== caller.threadId) fail('scope-binding-unavailable');
      const recorder = slot.recorder && !slot.recorderClosed ? slot.recorder
        : (opened = openCarrierRecorder({path: path.join(path.dirname(slot.dir), 'carrier.sqlite'), readOnly: true}));
      const {revision, settled, state, lease} = recorder.read(slot.id, scopeRef);
      if (state.kind !== 'external-source-handoff/v1' || state.transferId !== slot.id ||
          state.scopeRef !== scopeRef || lease.scopeRef !== scopeRef || state.source?.threadId !== caller.threadId ||
          state.source.sessionTreeId !== caller.threadId || !text(state.plan?.cwd) || !samePath(state.plan.cwd, slot.cwd)) fail('scope-binding-unavailable');

      const {threadId, turnId, terminal} = state.firstContinuation || {};
      const firstContinuation = text(threadId, 256) && threadId === state.target?.threadId && text(turnId, 256) && terminal === 'completed'
        ? {threadId, turnId, terminal} : null;
      const writer = text(lease.writerThreadId, 256) ? lease.writerThreadId : null;
      const observation = {revision, settled: typeof settled === 'boolean' ? settled : null,
        transferId: slot.id, phase: state.phase, scopeRef, scopeActiveTransferId: lease.transferId,
        scopeWriterThreadId: writer, firstContinuation, coldBinding: null};
      const cold = state.intake?.coldBinding, receipt = cold?.receipt, checkpoint = cold?.source?.checkpoint;
      if (cold?.kind === 'external-target-cold-intake/v1' && cold.inputOrigin === 'controller-delegated' &&
          cold.transferId === slot.id && cold.scopeRef === scopeRef && cold.source?.threadId === state.source.threadId &&
          cold.source.turnId === state.source.turnId && cold.source.callId === state.source.callId &&
          checkpoint && ['epoch', 'revision', 'snapshotRef', 'authorityRef', 'protectedInputsDigest'].every(
            key => checkpoint[key] !== undefined && checkpoint[key] === state.basis?.[key]) &&
          /^[a-f0-9]{64}$/.test(checkpoint.protectedInputsDigest) &&
          text(cold.target?.threadId, 256) && cold.target.threadId === state.target?.threadId &&
          text(cold.target.cwd) && samePath(cold.target.cwd, slot.cwd) &&
          cold.target.sandbox === 'readOnly' && cold.target.approvalPolicy === 'never' &&
          text(cold.authorization?.sourceRef) && text(cold.authorization.quiescenceEvidenceRef) &&
          text(cold.authorization.prepareEvidenceRef) && cold.authorization.prepareEvidenceRef === state.verification?.prepare &&
          text(cold.authorization.targetCreatedEvidenceRef) && cold.authorization.targetCreatedEvidenceRef === state.verification?.targetCreated &&
          state.intake.terminal === 'completed' && receipt?.threadId === cold.target.threadId &&
          receipt.threadId === state.intake.threadId && text(receipt.turnId, 256) && receipt.turnId === state.intake.turnId &&
          text(receipt.itemId, 256) && /^[a-f0-9]{64}$/.test(receipt.inputSha256) && receipt.requestRef?.method === 'turn/start' &&
          Array.isArray(state.intake.events) && state.intake.events.some(event => event?.method === 'item/completed' &&
            event.itemType === 'userMessage' && event.threadId === receipt.threadId && event.turnId === receipt.turnId &&
            event.itemId === receipt.itemId && event.inputSha256 === receipt.inputSha256)) {
        observation.coldBinding = {inputOrigin: cold.inputOrigin, threadId: receipt.threadId, turnId: receipt.turnId,
          itemId: receipt.itemId, inputSha256: receipt.inputSha256, protectedInputsDigest: checkpoint.protectedInputsDigest};
      }
      graph.sources.recorder = {locator: 'codex-mcp-call:' + caller.callId, observation};
      const refs = field => [{source: 'recorder', pointer: '/applicationGraph/sources/recorder/observation/' + field}];
      function node(kind, identity, field) {
        const id = kind + ':' + identity;
        graph.nodes.push({id, kind, labels: {kind: [kind]}, properties: {}, sourceRefs: refs(field)});
        return id;
      }
      function edge(from, type, to, field) {
        graph.edges.push({from, type, to, properties: {}, sourceRefs: refs(field)});
      }
      const transfer = node('transfer', slot.id, 'transferId');
      const scope = node('scope', scopeRef, 'scopeRef');
      if (writer) {
        graph.observations.scopeWriter = 'observed';
        edge(scope, 'has-cooperative-writer', node('thread', writer, 'scopeWriterThreadId'), 'scopeWriterThreadId');
      }
      if (firstContinuation) {
        graph.observations.firstContinuation = 'observed';
        edge(transfer, 'observed-first-continuation', node('turn', threadId + ':' + turnId, 'firstContinuation'), 'firstContinuation');
      }
      if (observation.coldBinding) {
        graph.observations.coldBinding = 'observed';
        edge(transfer, 'has-cold-receiver-binding', node('user-message', receipt.threadId + ':' + receipt.turnId + ':' + receipt.itemId,
          'coldBinding'), 'coldBinding');
      }
      if (state.intakeSupplements?.length) {
        const intakes = observation.coldBinding && verifiedIntakeTurns(state);
        graph.observations.intakeSupplements = intakes ? 'observed' : 'unknown';
        if (intakes) {
          observation.intakeSupplements = intakes.slice(1).map(({supplementBinding}) => {
            const {threadId, turnId, itemId, inputSha256} = supplementBinding.receipt;
            return {sequence: supplementBinding.sequence, threadId, turnId, itemId, inputSha256};
          });
          observation.intakeSupplements.forEach(({threadId, turnId, itemId}, index) => {
            const field = 'intakeSupplements/' + index;
            edge(transfer, 'has-verified-intake-supplement', node('user-message', threadId + ':' + turnId + ':' + itemId, field), field);
          });
        }
      }
      graph.state = 'observed';
      return graph;
    } catch (error) {
      return {...graph, reason: safeCode(error)};
    } finally { if (opened) opened.close(); }
  }
  function validate(args) {
    const common = ['action', 'cwd'], fields = {
      inventory: ['skillQuery', 'semanticOffset'], 'prepare-skill': ['skillRequest'],
      prepare: ['epoch', 'expectedRevision', 'scopeRef', 'model', 'effort', 'intake', 'continuation', 'postRelease', 'deadlineMs', 'authoritySourceRef', 'quiescenceSourceRef', 'skillRequest', 'skillRequests', 'sandbox', 'writeScope'],
      inspect: ['operationId', 'applicationGraph'], 'read-evidence': ['operationId', 'evidenceId', 'offset', 'maxChars'],
      'supplement-intake': ['operationId', 'intake', 'sourceRef'],
      commit: ['operationId', 'supplementSha256', 'continuation', 'postRelease'], release: ['operationId'],
      review: ['operationId', 'reviewId', 'observationSha256', 'decision', 'sourceRef', 'receiverChangeSourceRef'], cancel: ['operationId', 'reason'],
      reconcile: ['operationId', 'epoch', 'expectedRevision', 'recordRevision', 'recordSha256', 'leaseSha256', 'deadlineMs'],
      'reconcile-target': ['operationId', 'epoch', 'expectedRevision', 'recordRevision', 'recordSha256', 'leaseSha256', 'deadlineMs', 'writerDisposition', 'effectSourceRef'],
    };
    fields['prepare-if-needed'] = [...fields.prepare, 'contextAssessment', 'contextMaxAgeMs', 'inPlaceRecovery', 'waitForWindow'];
    if (!args || !ACTIONS.includes(args.action) || !text(args.cwd) || !path.isAbsolute(args.cwd) ||
        (Object.hasOwn(args, 'applicationGraph') && typeof args.applicationGraph !== 'boolean') ||
        Object.keys(args).some(key => !common.includes(key) && !fields[args.action].includes(key)) ||
        Buffer.byteLength(JSON.stringify(args)) > 128 * 1024) fail('invalid-task-execution-request');
    if (args.action === 'prepare-if-needed' &&
        (!validContextAssessment(args.contextAssessment) ||
         Object.hasOwn(args, 'waitForWindow') && typeof args.waitForWindow !== 'boolean' ||
         Object.hasOwn(args, 'contextMaxAgeMs') && (!Number.isSafeInteger(args.contextMaxAgeMs) || args.contextMaxAgeMs <= 0) ||
         args.contextAssessment.epoch !== args.epoch || args.contextAssessment.expectedRevision !== args.expectedRevision ||
         !['sufficient', 'insufficient', 'unknown'].includes(args.inPlaceRecovery))) fail('invalid-task-execution-request');
    if (Object.hasOwn(args, 'skillRequests') && (Object.hasOwn(args, 'skillRequest') ||
        !Array.isArray(args.skillRequests) || !args.skillRequests.length ||
        args.skillRequests.length > capabilities.MAX_REVIEWED_SKILLS)) fail('invalid-task-execution-request');
  }
  function launch(slot, action) {
    if (slot.saved) fail('controller-not-owned');
    if (slot.engine.inspect().busy) fail('operation-busy');
    slot.running = action().catch(async error => {
      slot.failure ||= safeCode(error);
      retainSourceFailure(slot, error);
      const view = slot.engine.inspect();
      if (['INVALID_PLAN', 'DEADLINE_EXCEEDED'].includes(error.code) && view.phase === 'new' &&
          view.busy === false && view.revision === null && view.turnStarts === 0 &&
          view.writer === 'source' && view.sourceRecovery === 'retained' &&
          !view.transferId && !view.connection && !view.pendingEffect && !view.nativeClosed &&
          view.nativeStartPending === false && view.skillPreparationPending === false && !view.lateNativeClosed) {
        slot.prestartRejection = {code: error.code,
          evidence: putEvidence(slot, {kind: 'known-prestart-rejection', code: error.code,
            deadlineMs: slot.requestedDeadlineMs, observation: view})};
        await slot.engine.cancel('Plan rejected before any start: ' + error.code);
      }
    })
      .finally(() => {
        if (slot.review) { slot.review.reject(Object.assign(new Error('operation-ended'), {code: 'operation-ended'})); slot.review = null; }
        try { save(slot); } finally {
          if (['completed', 'held', 'cancelled-held'].includes(slot.engine.inspect().phase)) {
            slot.guardCancellation.abort();
            closeRecorder(slot);
          }
        }
        // Only this proven pre-execute rejection is dropped after persistence
        // and recorder closure. Arbitrary new/unknown operations are retained.
        if (slot.prestartRejection && slot.recorderClosed) slots.delete(slot.id);
      }).catch(error => { slot.failure ||= safeCode(error); });
    return save(slot);
  }
  async function stop(slot, reason) {
    if (slots.get(slot.id) !== slot) fail('execution-superseded');
    slot.guardCancellation?.abort();
    if (slot.review) { slot.review.reject(Object.assign(new Error(reason), {code: 'execution-stopped'})); slot.review = null; }
    if (slot.recovery) {
      const recovery = slot.recovery;
      clearTimeout(recovery.timer);
      recovery.cancelled = true;
      if (recovery.target) await closeTargetReader(slot);
      try { await slot.running; } catch (_) { /* Retain the observed or unresolved settlement. */ }
      if (['awaiting-stopped-review', 'reading-stopped-target', 'awaiting-target-effect-review'].includes(recovery.view.phase)) {
        recovery.view = recovery.interruptedState || recovery.original.record.state;
      }
    } else {
      if (!slot.recorderClosed) await slot.engine.cancel(reason);
      await slot.running;
    }
    if (slots.get(slot.id) !== slot) fail('execution-superseded');
    closeRecorder(slot);
    return save(slot);
  }
  function closeRecorder(slot) {
    if (slot.recorderClosed) return;
    slot.recorder.close();
    slot.recorderClosed = true;
    releaseRequests(slot);
  }
  function releaseRequests(slot) { for (const [id, owner] of requestOperations) if (owner === slot) requestOperations.delete(id); }
  function registerRequest(requestId, slot) {
    if (requestId !== null && slot && !slot.recorderClosed) requestOperations.set(requestId, slot);
  }
  function reclaimFinishedSlots() {
    for (const [id, slot] of slots) {
      const view = slot.engine?.inspect() || slot.recovery?.view;
      if (!view || !slot.recorderClosed || slot.review || view.busy || view.pendingEffect ||
          view.nativeStartPending || view.lateNativeClosed || view.skillPreparationPending) continue;
      if (slot.targetSettlementAttempt?.state === 'outcome-unknown' ||
          slot.targetRecoveryResource && slot.targetRecoveryResource.state !== 'closed') continue;
      const skillFailure = view.skillPreparationFailure;
      if (skillFailure && (skillFailure.code === 'CLEANUP_UNVERIFIED' || skillFailure.process &&
          (!skillFailure.process.exitObserved || !skillFailure.process.closeObserved || skillFailure.process.forced))) continue;
      const noStart = ['held', 'cancelled-held'].includes(view.phase) && view.failure?.priorPhase === 'preparing' &&
        view.revision === null && view.turnStarts === 0 && !view.transferId && !view.connection && !view.nativeClosed;
      const closed = ['completed', 'external-source-retained', 'external-target-reconciled'].includes(view.phase) &&
        view.nativeClosed?.closed === true && view.nativeClosed.forced === false;
      if (!noStart && !closed) continue;
      try {
        const summary = JSON.parse(readFile(path.join(slot.dir, 'status.json')));
        const bytes = readFile(path.join(slot.dir, summary.stateEvidence.evidenceId + '.json'));
        if (summary.operationId !== id || hash(bytes) !== summary.stateEvidence.sha256 ||
            hash(JSON.stringify(view)) !== summary.stateEvidence.sha256) continue;
        if (closed) {
          const recorder = openCarrierRecorder({path: path.join(path.dirname(slot.dir), 'carrier.sqlite')});
          try {
            const record = recorder.read(id, view.scopeRef);
            if (record.lease.transferId === id || record.state.pendingEffect !== null ||
                record.state.phase !== (view.phase === 'completed' ? 'external-completed' : view.phase) ||
                hash(JSON.stringify(record.state.nativeClosed)) !== hash(JSON.stringify(view.nativeClosed)) ||
                view.revision !== undefined && record.revision !== view.revision) continue;
          }
          finally { recorder.close(); }
        }
        releaseRequests(slot); slots.delete(id);
      } catch (_) { /* Uncertain records retain their controller slot. */ }
    }
  }
  const sameHost = (left, right) => ['turnId', 'model', 'hostVersion'].every(key => left[key] === right[key]);
  const sameOwner = (owner, source, cwd) => owner.source.threadId === source.threadId && samePath(owner.cwd, cwd);
  function holdChangedSource(slot, error) {
    if (slot.recorderClosed || slot.guardCancellation?.signal.aborted) return;
    slot.failure ||= safeCode(error);
    retainSourceFailure(slot, error);
    slot.cancellation ||= stop(slot, 'Source authority or input changed').catch(() => { slot.failure ||= 'source-cancellation-unverified'; });
  }
  function observe(params) {
    let source; try { source = rootSource(sourceOf(params)); } catch (_) { return; }
    const cwd = params.arguments?.cwd;
    if (!text(cwd) || !path.isAbsolute(cwd)) return;
    for (const pending of [...pendingSourceRequests.values(), ...windowChecks.values()]) {
      if (sameOwner(pending, source, cwd) && !sameHost(pending.source, source)) {
        pending.controller.abort(Object.assign(new Error('source-host-or-turn-changed'), {code: 'source-host-or-turn-changed'}));
      }
    }
    for (const slot of slots.values()) {
      if (!sameOwner(slot, source, cwd) || slot.recorderClosed || slot.guardCancellation?.signal.aborted) continue;
      const previous = slot.caller;
      slot.caller = source;
      if (slot.observing && sameHost(previous, source)) continue;
      try {
        const observed = slot.current('source-check', {monitor: true});
        if (observed?.then) {
          const task = observed.catch(error => holdChangedSource(slot, error)).finally(() => {
            if (slot.observing === task) slot.observing = null;
          });
          slot.observing = task;
        }
      } catch (error) { holdChangedSource(slot, error); }
    }
  }
  async function cancelRequest(requestId) {
    pendingSourceRequests.get(requestId)?.controller.abort();
    for (const pending of windowChecks.values()) {
      if (pending.requestId === requestId && requestId !== null) pending.controller.abort();
    }
    const slot = requestOperations.get(requestId);
    if (slot && slots.get(slot.id) === slot) await stop(slot, 'Native MCP request cancelled');
  }
  const {helperPath} = capabilities;
  const codexPath = process.env.CODEX_CLI_PATH || undefined;
  const rootLauncher = codexPath ? ['--codex', codexPath] : [];
  const reviewedSkillRead = {helperPath, args: ['prepare', '--cwd', '.', ...rootLauncher]};
  function inventoryFallback(args, source, phrases, missingWorkspace = false) {
    if (!source) return null;
    const root = source.threadId === source.sessionTreeId;
    if (root && !missingWorkspace) return null;
    return {isError: true, value: {schema: root ? 'yiyuan-accord-capability-inventory/v1' : 'yiyuan-accord-task-execution/v1', state: 'unavailable',
      reason: root ? 'native-workspace-unavailable' : 'shared-session-scope-requires-reconciliation',
      inventoryRead: {helperPath,
        args: ['inventory', '--cwd', root ? '.' : args.cwd, ...phrases.flatMap(phrase => ['--skill-query', phrase]),
          ...(Object.hasOwn(args, 'semanticOffset') ? ['--semantic-offset', String(args.semanticOffset)] : []),
          ...(root ? rootLauncher : [])]},
      ...(root ? {reviewedSkillRead} : {}),
      claimLimit: 'Use Node in the authorized task workspace. Review the source and policy before use.'}};
  }
  async function queryCapabilities(args, method = 'inventory', useInCurrentTask = false) {
    if (capabilitiesPending.size >= 2) fail('capability-query-busy');
    const query = {cwd: args.cwd, codexPath};
    if (Object.hasOwn(args, 'skillQuery')) query.skillQuery = args.skillQuery;
    if (Object.hasOwn(args, 'semanticOffset')) query.semanticOffset = args.semanticOffset;
    if (useInCurrentTask) query.useInCurrentTask = true;
    const pending = method === 'inventory' ? capability.inventory(query) : capability[method](args.skillRequest, query);
    capabilitiesPending.add(pending);
    try { return await pending; } finally { capabilitiesPending.delete(pending); }
  }
  async function searchCatalog(params, nativeWorkspace) {
    try {
      if (closing) fail('execution-transport-closing');
      const args = params.arguments;
      if (!args || typeof args !== 'object' || Array.isArray(args) || !text(args.cwd) || !path.isAbsolute(args.cwd) ||
          Object.hasOwn(args, 'skillQuery') === Object.hasOwn(args, 'skillRequest') ||
          Object.keys(args).some(k => !['cwd', 'skillQuery', 'skillRequest', 'semanticOffset'].includes(k)) ||
          (Object.hasOwn(args, 'semanticOffset') && !Object.hasOwn(args, 'skillQuery'))) {
        fail('explicit-workspace-and-skill-query-required');
      }
      if (process.platform === 'win32' && !/^[A-Za-z]:[\\/]/.test(args.cwd)) fail('local-workspace-required');
      const source = sourceOf(params);
      const preparing = Object.hasOwn(args, 'skillRequest');
      if (!preparing) {
        if (Object.hasOwn(args, 'semanticOffset')) capabilities.semanticOffset(args.semanticOffset);
        const fallback = inventoryFallback(args, source, capabilities.queryPhrases(args.skillQuery), !nativeWorkspace);
        if (fallback) return fallback;
      }
      rootSource(source);
      if (!nativeWorkspace) fail('native-workspace-unavailable');
      if (!samePath(args.cwd, nativeWorkspace)) fail('native-workspace-mismatch');
      safeDirectory(args.cwd);
      if (!preparing) return {isError: false, value: await queryCapabilities(args)};
      const selection = args.skillRequest?.selection;
      if (!selection || !Object.hasOwn(selection, 'expectedSha256') || !Object.hasOwn(selection, 'expectedPolicySha256')) {
        fail('reviewed-skill-hashes-required');
      }
      const useInCurrentTask = Object.hasOwn(args.skillRequest, 'useInCurrentTask') ? args.skillRequest.useInCurrentTask : false;
      if (typeof useInCurrentTask !== 'boolean') fail('invalid-task-execution-request');
      const prepared = await queryCapabilities(args, 'prepare', useInCurrentTask);
      return {isError: false, value: capabilities.reviewedSkillItem(prepared, useInCurrentTask)};
    } catch (error) {
      const reason = safeCode(error);
      const canRead = reason === 'native-workspace-unavailable' && params?.arguments?.skillRequest?.useInCurrentTask === true;
      return {isError: true, value: {schema: 'yiyuan-accord-capability-inventory/v1', state: 'unavailable',
        reason, ...(error.processState ? {process: error.processState} : {}), ...(canRead ? {reviewedSkillRead} : {}),
        claimLimit: canRead ? 'Pipe the reviewed skillRequest as JSON to Node in the authorized task directory.' : 'Lookup or preparation unverified.'}};
    }
  }
  // The host can withhold the window until the MCP response is sent. Wait
  // outside that response, without reserving a scope, writer, recorder or
  // target. This ticket is local to this transport. It cannot survive restart.
  async function awaitPair(source, args, binding, signal) {
    const expires = Math.min(args.deadlineMs, args.contextAssessment.validUntilMs);
    const started = performance.now();
    for (const ms of [25, 50, 100, 200, 400, 800]) {
      checkSourceRead(expires, signal);
      await delay(Math.min(ms, Math.max(1, expires - Date.now())), undefined, {signal});
      checkSourceRead(expires, signal);
      if (performance.now() - started >= 2500) break;
      const next = assessNativeSpan(source, args.cwd, args.contextAssessment, args.contextMaxAgeMs);
      checkSourceRead(expires, signal);
      if (performance.now() - started >= 2500) break;
      if (next.pairedUsageBinding === binding) return;
      if (next.pendingUsageBinding !== binding) fail('handoff-forecast-changed');
    }
    fail('window-report-timeout');
  }
  function deferWindow(source, args, requestId, initial, observed) {
    for (const [key, prior] of windowChecks) {
      if (windowChecks.size < 16) break;
      const failure = prior.status.failureEvidence;
      const cleanup = failure?.preparationCleanup;
      if (!prior.status.busy && !failure?.recorderCleanup && !failure?.process &&
          (!cleanup || cleanup.recorder !== 'close-unverified' && cleanup.directoryState === 'removed-empty')) {
        windowChecks.delete(key);
      }
    }
    if (windowChecks.size >= 16) fail('execution-operation-limit');
    const id = crypto.randomUUID(), controller = new AbortController();
    const status = {operationId: id, phase: 'awaiting-window', busy: true, writer: 'source',
      sourceRecovery: 'retained', target: null, reviewRequest: null, pendingEffect: null,
      reason: 'native-window-report-pending', contextAssessment: initial};
    const ticket = {id, requestId, source, cwd: args.cwd, scopeRef: args.scopeRef, controller, status,
      usage: initial.pendingUsageBinding, basis: hash(JSON.stringify(observed.facts))};
    windowChecks.set(id, ticket);
    ticket.running = (async () => {
      try {
        await awaitPair(source, args, ticket.usage, controller.signal);
        checkSourceRead(args.deadlineMs, controller.signal);
        // Re-read the whole source, including pause, quiescence and permissions.
        const result = await execute({arguments: args}, requestId, ticket);
        if (slots.has(id)) return;
        status.reason = result.value?.reason || 'handoff-forecast-changed';
        if (['WRITER_CONFLICT', 'AMBIGUOUS_EXECUTION_OWNERSHIP', 'SCOPE_BUSY'].includes(status.reason)) {
          status.writer = 'unknown';
        }
        if (result.isError) status.failureEvidence = result.value;
        if (result.value?.contextAssessment) status.contextAssessment = result.value.contextAssessment;
      } catch (error) {
        status.reason = controller.signal.aborted ? cancellationCode(controller.signal) : safeCode(error);
      } finally {
        if (slots.has(id)) windowChecks.delete(id);
        status.busy = false;
        status.phase = 'not-started';
        ticket.running = null;
      }
    })();
    return {isError: false, value: clone(status)};
  }
  async function pendingWindow(ticket, source, args) {
    if (!sameOwner(ticket, source, args.cwd)) fail('operation-owner-mismatch');
    if (args.action === 'cancel') {
      if (!text(args.reason)) fail('cancel-reason-required');
      ticket.controller.abort();
      await ticket.running;
    } else if (args.action !== 'inspect' || args.applicationGraph) fail('operation-not-executable');
    return {isError: false, value: clone(ticket.status)};
  }
  function call(params, requestId = null) {
    return execute(params, requestId, null);
  }
  async function execute(params, requestId, ticket) {
    let preparation = null, transitionSlot, pendingSource;
    const sourceSignal = (source, cwd) => {
      if (ticket) return ticket.controller.signal;
      if (requestId !== null && pendingSourceRequests.has(requestId)) fail('operation-busy');
      pendingSource = {source, cwd, controller: new AbortController()};
      if (requestId !== null) pendingSourceRequests.set(requestId, pendingSource);
      return pendingSource.controller.signal;
    };
    try {
      if (closing) fail('execution-transport-closing');
      validate(params.arguments);
      // Pin the validated plan across asynchronous reads of the source.
      const args = params.arguments.action === 'prepare-if-needed' ? clone(params.arguments) : params.arguments;
      const source = ticket ? ticket.source : sourceOf(params);
      let phrases = [];
      if (Object.hasOwn(args, 'skillQuery')) {
        try { phrases = capabilities.queryPhrases(args.skillQuery); }
        catch (_) { fail('invalid-task-execution-request'); }
      }
      if (args.action === 'inventory') {
        if (Object.hasOwn(args, 'semanticOffset')) {
          if (!phrases.length) fail('invalid-task-execution-request');
          capabilities.semanticOffset(args.semanticOffset);
        }
        const fallback = inventoryFallback(args, source, phrases);
        if (fallback) return fallback;
      }
      rootSource(source);
      safeDirectory(args.cwd);
      if (!ticket) observe(params);
      if (windowChecks.has(args.operationId) && !slots.has(args.operationId)) {
        return await pendingWindow(windowChecks.get(args.operationId), source, args);
      }
      if (args.action === 'inventory' || args.action === 'prepare-skill') {
        const value = await queryCapabilities(args, args.action === 'prepare-skill' ? 'prepare' : 'inventory');
        if (args.action === 'inventory' && value?.skillUse) value.skillUse.nativePreparation = {
          action: 'prepare-skill', requestField: 'skillRequest',
          when: 'For dispatch, supply the request, delegation and reviewed selection. Root prepare accepts it with an active reconciled checkpoint.',
        };
        const result = args.action === 'inventory' ? {handoff: HANDOFF_GUIDANCE, ...value} : value;
        return {isError: false, value: capabilities.boundResult(result)};
      }
      if (args.action === 'prepare' || args.action === 'prepare-if-needed') {
        const competing = () => [...windowChecks.values()].some(other =>
          other !== ticket && other.status.busy && other.scopeRef === args.scopeRef && sameOwner(other, source, args.cwd));
        if (competing()) fail('operation-busy');
        if (slots.size >= 16) reclaimFinishedSlots();
        if (slots.size >= 16) fail('execution-operation-limit');
        if (!['epoch', 'scopeRef', 'model', 'intake', 'continuation', 'postRelease', 'authoritySourceRef', 'quiescenceSourceRef'].every(k => text(args[k], k === 'intake' || k === 'continuation' || k === 'postRelease' ? 32768 : 4096)) ||
            args.effort !== undefined && !text(args.effort) ||
            !Number.isSafeInteger(args.expectedRevision) || !Number.isSafeInteger(args.deadlineMs) || args.deadlineMs <= Date.now() || args.deadlineMs > Date.now() + 3600000) fail('invalid-execution-plan');
        const memo = {};
        const signal = sourceSignal(source, args.cwd);
        const checked = currentState(source, args.cwd, args, 'prepare-entry', {memo, signal});
        const observed = checked?.then ? await checked : checked;
        if (checked?.then) checkSourceRead(args.deadlineMs, signal);
        if (competing()) fail('operation-busy');
        if (ticket && ticket.basis !== hash(JSON.stringify(observed.facts))) fail('source-basis-changed');
        // A conditional request cannot fall through to unconditional preparation.
        // A fit, an unresolved forecast, or usable local recovery leaves no slot,
        // scope, writer lease or target. The source still owns the next decision.
        const waitForWindow = args.action === 'prepare-if-needed' &&
          (!Object.hasOwn(args, 'waitForWindow') || args.waitForWindow === true);
        const quiescence = observed.snapshot.inspection.inputs.find(row => row.path === args.quiescenceSourceRef && row.current.present === true);
        let forecast;
        if (args.action === 'prepare-if-needed') {
          const input = args.contextAssessment;
          const maxAgeMs = args.contextMaxAgeMs ?? 30000;
          const result = assessNativeSpan(source, args.cwd, input, maxAgeMs);
          const inPlaceRecovery = args.inPlaceRecovery;
          if (ticket && result.pairedUsageBinding !== ticket.usage) fail('handoff-forecast-changed');
          if (!ticket && waitForWindow && result.pendingUsageBinding && inPlaceRecovery === 'insufficient' &&
              (result.reasons[0] === 'native-window-report-pending' || result.decision === 'prepare-handoff')) {
            if (!quiescence) fail('quiescence-protected-source-required');
            checkSourceRead(args.deadlineMs, signal);
            return deferWindow(source, args, requestId, result, observed);
          }
          const reason = preparationHold(result, inPlaceRecovery);
          if (reason) {
            return {isError: false, value: {phase: 'not-started', reason, inPlaceRecovery, contextAssessment: result}};
          }
          forecast = {input, result, inPlaceRecovery, maxAgeMs};
          checkSourceRead(args.deadlineMs, signal);
        }
        if (slots.size >= 16) reclaimFinishedSlots();
        if (slots.size >= 16) fail('execution-operation-limit');
        const baseline = writeBaseline(args, observed);
        if (!quiescence) fail('quiescence-protected-source-required');
        const storeRoot = path.resolve(options.storageRoot || process.env.YIYUAN_ACCORD_TASK_STATE_DIR || path.join(os.homedir(), '.yiyuan-accord', 'task-state'));
        const checkpointCwdHints = collectWorkspaceCwdHints(observed?.snapshot?.checkpointSource, source, args.cwd, storeRoot);
        const store = resolveStore(source, args.cwd, true, checkpointCwdHints);
        const base = store.dir, id = ticket?.id ?? crypto.randomUUID(), dir = path.join(base, id);
        fs.mkdirSync(dir, {mode: 0o700});
        preparation = {dir, recorder: null};
        preparation.identity = fs.lstatSync(dir, {bigint: true});
        safeDirectory(dir);
        const dbPath = path.join(base, 'carrier.sqlite');
        const recorder = preparation.recorder = openCarrierRecorder({path: dbPath, create: !fs.existsSync(dbPath)});
        const storeScopeRef = hash(JSON.stringify({threadId: source.threadId, cwd: store.workspaceKey, scope: args.scopeRef}));
        const canonicalScopeRef = hash(JSON.stringify({threadId: source.threadId, cwd: store.canonicalKey, scope: args.scopeRef}));
        const scopeRefsToCheck = new Set([storeScopeRef, canonicalScopeRef]);
        if (process.platform === 'win32') {
          for (const candidate of [...checkpointCwdHints, safeRealpath(args.cwd), safeNativeRealpath(args.cwd), args.cwd]) {
            if (typeof candidate === 'string' && candidate.trim()) {
              scopeRefsToCheck.add(hash(JSON.stringify({threadId: source.threadId, cwd: candidate, scope: args.scopeRef})));
            }
          }
        }
        const found = [];
        for (const checkRef of scopeRefsToCheck) {
          try {
            const prior = recorder.readScope(checkRef);
            found.push({checkRef, prior});
          } catch (error) {
            if (error.code !== 'SCOPE_NOT_FOUND') throw error;
          }
        }
        if (found.length > 1) fail('AMBIGUOUS_EXECUTION_OWNERSHIP');
        if (found.length === 1) {
          const {prior} = found[0];
          if (prior.writerThreadId !== source.threadId) fail('WRITER_CONFLICT');
          if (prior.activeTransferId !== null) fail('SCOPE_BUSY');
        }
        const scopeRef = found.length === 1 ? found[0].checkRef : storeScopeRef;
        if (baseline) {
          const summary = recorder.summarizeOwnership({
            sourceThreadId: source.threadId,
            cwd: safeRealpath(args.cwd),
            checkpointOutputs: baseline.map(file => file.path),
          });
          if (summary.writerOwnership === 'unknown') fail('WRITER_CONFLICT');
          if (summary.delegatedCheckpointOutputs.length > 0) fail('WRITER_CONFLICT');
          if (summary.reservedCheckpointOutputs.length > 0) fail('SCOPE_BUSY');
        }
        const slot = {id, dir, cwd: args.cwd, source, caller: source, bytes: 0, recorder,
          expected: {epoch: args.epoch, expectedRevision: args.expectedRevision, deadlineMs: args.deadlineMs},
          requestedDeadlineMs: args.deadlineMs, failure: null, review: null, guardCancellation: new AbortController()};
        const checkReviewedOutputs = () => {
          if (slot.outputReview && hash(JSON.stringify(outputHashes(outputFiles(args.cwd, args.writeScope.outputs)))) !==
              slot.outputReview.hash) fail('reviewed-write-outputs-changed');
        };
        const useSource = (now, stage, gateSignal, expectedUsage) => {
          if (!sameHost(slot.caller, source)) fail('source-host-or-turn-changed');
          // Creating an empty target and sending it the intake have separate
          // reviews. Stop using the original forecast after the intake starts.
          if (forecast && (['review-prepare', 'after-prepare', 'before-thread/start'].includes(stage) ||
              stage === 'before-turn/start' && slot.engine.inspect().turnStarts === 0)) {
            const latest = assessNativeSpan(slot.caller, slot.cwd, forecast.input, forecast.maxAgeMs);
            if (!expectedUsage && waitForWindow && latest.pendingUsageBinding) {
              const binding = latest.pendingUsageBinding;
              return awaitPair(slot.caller, args, binding, gateSignal).then(() =>
                current(stage, {signal: gateSignal, expectedUsage: binding}));
            }
            if (expectedUsage && latest.pairedUsageBinding !== expectedUsage ||
                forecast.result.pairedUsageBinding && !latest.pairedUsageBinding) fail('handoff-forecast-changed');
            if (preparationHold(latest, forecast.inPlaceRecovery) || latest.reasons[0] !== forecast.result.reasons[0]) {
              fail('handoff-forecast-changed');
            }
          }
          const row = now.snapshot.inspection.inputs.find(x => x.path === args.quiescenceSourceRef && x.current.present === true);
          if (!row || row.current.sha256 !== quiescence.current.sha256) fail('quiescence-source-changed');
          for (const skill of slot.skillSources || []) {
            const policy = path.join(path.dirname(skill.realPath), 'agents', 'openai.yaml');
            if (!samePath(fs.realpathSync(skill.path), skill.realPath) ||
                hash(readFile(skill.realPath)) !== skill.sha256 ||
                (fs.existsSync(policy) ? hash(readFile(policy)) : null) !== skill.policySha256) fail('skill-source-changed');
          }
          if (slot.outputReview && (slot.review || stage === 'after-' + slot.outputReview.stage ||
              stage === 'before-thread/resume' || stage === 'before-turn/start')) checkReviewedOutputs();
          return {...now.facts, quiescence: {noInFlightEffects: true, noOtherWriters: true,
            evidenceRef: 'root-reviewed-protected-source:' + row.path + ':' + row.current.sha256}};
        };
        const current = (stage, {monitor = false, readingHistory = false, signal, expectedUsage} = {}) => {
          if (!sameHost(slot.caller, source)) fail('source-host-or-turn-changed');
          const owned = slot.guardCancellation.signal;
          const gateSignal = signal ? AbortSignal.any([signal, owned]) : owned;
          // Acknowledgment can arrive after the target has already opened an output.
          const inFlightCheck = monitor || stage === 'after-turn/start';
          const activeWriteOutputs = inFlightCheck && baseline && TARGET_WRITE_PHASES.has(slot.engine?.inspect().phase)
            ? baseline.map(output => output.path) : undefined;
          // Rechecking history can reuse an unchanged input proof. It
          // never allows a selected output to be open for writing.
          const now = currentState(slot.caller, args.cwd, slot.expected, stage,
            {memo, monitor: monitor || readingHistory, signal: gateSignal, activeWriteOutputs});
          const check = observed => useSource(observed, stage, gateSignal, expectedUsage);
          return now?.then ? now.then(check) : check(now);
        };
        slot.current = current;
        if (baseline) slot.baseline = {fingerprints: outputHashes(baseline),
          evidence: putEvidence(slot, {kind: 'selected-write-files', files: baseline})};
        slot.engine = createExternalHandoff({source, recorder, current, checkReviewedOutputs,
          authoritySourceRef: args.authoritySourceRef, requestedScope: args.scopeRef,
          async prepareSkill(request) {
            await current('skill-source-prepare');
            const batch = Array.isArray(request);
            const result = await queryCapabilities({cwd: args.cwd, skillRequest: request}, batch ? 'prepareBatch' : 'prepare');
            const sources = (batch ? result : [result]).map(item => item.source);
            if (slot.skillSources && hash(JSON.stringify(sources)) !== hash(JSON.stringify(slot.skillSources))) fail('skill-source-changed');
            slot.skillSources = clone(sources);
            await current('skill-source-confirm');
            return result;
          },
          nativeFactory: async opts => {
            try { return await factory({...opts, source}); }
            catch (error) {
              if (error.processState) slot.startupFailureEvidence = putEvidence(slot, {reason: safeCode(error),
                process: Object.fromEntries(['pid', 'exitObserved', 'closeObserved', 'exitCode', 'forced', 'terminationAttempt', 'terminationExitCode', 'terminationSignal', 'terminationError', 'terminationElapsedMs', 'primaryFallback', 'descendantVerification', 'recoveryRequired', 'closureScope'].filter(key => Object.hasOwn(error.processState, key)).map(key => [key, error.processState[key]]))});
              throw error;
            }
          },
          async verify(stage, supplied, state) {
            if (closing || slot.review) fail('review-state-unavailable');
            await current('review-' + stage);
            let writes = null;
            if (baseline) {
              const files = outputFiles(args.cwd, args.writeScope.outputs), fingerprints = outputHashes(files);
              if (['prepare', 'target-created', 'write-prepare', 'commit'].includes(stage) &&
                  hash(JSON.stringify(fingerprints)) !== hash(JSON.stringify(slot.baseline.fingerprints))) fail('write-before-transfer-or-baseline-changed');
              slot.outputReview = {stage, hash: hash(JSON.stringify(fingerprints))};
              writes = {scope: args.writeScope, baseline: slot.baseline, fingerprints,
                currentEvidence: putEvidence(slot, {kind: 'selected-write-files', files}),
                claimLimit: 'These are selected-file bytes and hashes, not a workspace-wide effect or OS allowlist proof. Root independently verifies authorized diffs, outside-scope effects, native policy and result quality.'};
            }
            const evidence = putEvidence(slot, {stage, supplied, state,
              ...(stage === 'prepare' && forecast ? {forecast} : {}),
              writes,
              requestedScope: args.scopeRef,
              sourceBasis: observed.facts, checkpoint: observed.snapshot.checkpoint,
              authoritySourceRef: args.authoritySourceRef,
              quiescence: {sourceRef: args.quiescenceSourceRef, sha256: quiescence.current.sha256,
                claimLimit: 'Protected bytes are verified; Root must independently assess their current drain/writer meaning.'}});
            return new Promise((resolve, reject) => {
              slot.review = {id: crypto.randomUUID(), stage, evidence, resolve, reject}; save(slot);
            });
          }});
        slots.set(id, slot);
        preparation = null; // The registered slot now owns its recorder and evidence.
        registerRequest(requestId, slot);
        const plan = Object.fromEntries(['model', 'effort', 'intake', 'continuation', 'postRelease', 'deadlineMs', 'skillRequest', 'skillRequests', 'sandbox', 'writeScope'].filter(k => args[k] !== undefined).map(k => [k, args[k]]));
        const launched = launch(slot, () => slot.engine.prepare({...plan, cwd: args.cwd, transferId: id, scopeRef}));
        try {
          writeExecutionBinding(store.nativeExecRoot, store.canonicalHash, source.threadId, store.canonicalKey, store.dirName, store.workspaceKey);
        } catch (_) {}
        return {isError: false, value: launched};
      }
      const slot = load(source, args.cwd, args.operationId);
      if (args.action === 'reconcile' || args.action === 'reconcile-target') {
        if (pendingReconciliations.has(slot.id)) fail('operation-busy');
        const signal = sourceSignal(source, args.cwd);
        pendingReconciliations.set(slot.id, pendingSource.controller);
        try {
          const value = await beginReconciliation(slot, args, source, args.action === 'reconcile-target', signal);
          registerRequest(requestId, slots.get(slot.id));
          return {isError: false, value};
        } finally { pendingReconciliations.delete(slot.id); }
      }
      if (args.action === 'read-evidence') {
        if (!/^[a-f0-9]{64}$/.test(args.evidenceId || '') || !Number.isSafeInteger(args.offset ?? 0) || (args.offset ?? 0) < 0 ||
            !Number.isSafeInteger(args.maxChars ?? 8000) || (args.maxChars ?? 8000) < 1 || (args.maxChars ?? 8000) > 16000) fail('invalid-evidence-page');
        const bytes = readFile(path.join(slot.dir, args.evidenceId + '.json'));
        if (hash(bytes) !== args.evidenceId) fail('execution-evidence-changed');
        const body = new TextDecoder('utf-8', {fatal: true}).decode(bytes), offset = args.offset ?? 0;
        if (offset > body.length) fail('invalid-evidence-page');
        const end = Math.min(body.length, offset + (args.maxChars ?? 8000));
        return {isError: false, value: {operationId: slot.id, evidenceId: args.evidenceId, sha256: args.evidenceId,
          offset, text: body.slice(offset, end), totalChars: body.length, complete: end === body.length,
          next: end === body.length ? null : {operationId: slot.id, evidenceId: args.evidenceId, offset: end}}};
      }
      if (args.action === 'inspect' && args.applicationGraph) return {isError: false,
        value: {operationId: slot.id, applicationGraph: handoffGraph(slot, source)}};
      if (args.action === 'cancel' && pendingReconciliations.has(slot.id)) {
        if (!text(args.reason)) fail('cancel-reason-required');
        pendingReconciliations.get(slot.id).abort();
        return {isError: false, value: slot.saved || save(slot)};
      }
      if (slot.saved) return {isError: args.action !== 'inspect', value: {...slot.saved,
        reconciliationBasis: stoppedBasis(slot), targetReconciliationBasis: stoppedBasis(slot, true)}};
      if (args.action === 'inspect') return {isError: false, value: save(slot)};
      if (args.action === 'cancel') {
        if (!text(args.reason)) fail('cancel-reason-required');
        return {isError: false, value: await stop(slot, args.reason)};
      }
      if (slot.transitionCheck) fail('operation-busy');
      const signal = sourceSignal(source, args.cwd);
      slot.transitionCheck = pendingSource;
      transitionSlot = slot;
      await slot.current('request-' + args.action, {signal});
      checkSourceRead(slot.expected?.deadlineMs ?? slot.recovery?.deadlineMs, signal);
      if (slot.guardCancellation?.signal.aborted || slot.recorderClosed) fail('operation-not-executable');
      if (args.action === 'review') {
        const review = slot.review;
        if (!review || args.reviewId !== review.id || args.observationSha256 !== review.evidence.sha256 ||
            !['allow', 'deny'].includes(args.decision) || !text(args.sourceRef)) fail('review-basis-mismatch');
        const resolving = review.receiverChangeSourceRequired && args.decision === 'allow';
        if (resolving && !text(args.receiverChangeSourceRef)) fail('receiver-change-unresolved');
        if (!resolving && Object.hasOwn(args, 'receiverChangeSourceRef')) fail('review-basis-mismatch');
        const bytes = readFile(path.join(slot.dir, review.evidence.evidenceId + '.json'));
        if (hash(bytes) !== args.observationSha256) fail('execution-evidence-changed');
        const decision = putEvidence(slot, {reviewId: review.id, observationSha256: args.observationSha256,
          stage: review.stage, decision: args.decision, sourceRef: args.sourceRef,
          ...(resolving ? {receiverChangeSourceRef: args.receiverChangeSourceRef} : {}),
          ...(args.decision === 'deny' && slot.lastDeniedReview ? {previousDenialSha256: slot.lastDeniedReview.sha256} : {}),
          nativeSource: {threadId: source.threadId, turnId: source.turnId, callId: source.callId}});
        if (args.decision === 'deny') slot.lastDeniedReview = decision;
        slot.review = null;
        if (slot.recovery) {
          registerRequest(requestId, slot);
          slot.running = slot.recovery.target
            ? finishTargetReconciliation(slot, args, source, decision, review, signal)
            : finishReconciliation(slot, args, source, decision, review, signal);
          return {isError: false, value: await slot.running};
        }
        review.resolve({decision: args.decision, evidenceRef: decision.sha256});
        return {isError: false, value: save(slot)};
      }
      if (args.action === 'supplement-intake' || args.action === 'commit' || args.action === 'release') {
        if (slot.recovery) fail('operation-not-executable');
        const run = args.action === 'supplement-intake' ? () => slot.engine.supplement({input: args.intake, sourceRef: args.sourceRef})
          : () => slot.engine[args.action]({requestedByCall: source.callId,
              ...Object.fromEntries(['supplementSha256', 'continuation', 'postRelease']
                .filter(key => Object.hasOwn(args, key)).map(key => [key, args[key]]))});
        const value = launch(slot, run);
        registerRequest(requestId, slot);
        return {isError: false, value};
      }
      fail('invalid-task-execution-request');
    } catch (error) { return {isError: true, value: {schema: 'yiyuan-accord-task-execution/v1', state: 'unavailable', reason: safeCode(error),
      ...(preparation ? {preparationCleanup: closePreparation(preparation)} : {}),
      ...(error.sourceObservation ? {sourceObservation: error.sourceObservation} : {}),
      ...(error.recorderCleanup?.state === 'close-unverified' ? {recorderCleanup:
        {state: 'close-unverified', code: safeCode({code: error.recorderCleanup.code})}} : {}),
      ...(error.processState ? {process: Object.fromEntries(['pid', 'started', 'exitObserved', 'closeObserved', 'exitCode', 'signal', 'forced', 'terminationAttempt', 'queryPhase', 'terminationExitCode', 'terminationSignal', 'terminationError', 'terminationElapsedMs', 'terminationScope', 'primaryFallback', 'descendantVerification', 'processGroupId', 'processGroupState', 'groupSample'].filter(key => Object.hasOwn(error.processState, key)).map(key => [key, error.processState[key]]))} : {}),
      claimLimit: 'No new authority or success is implied. Inspect the exact existing operation before retrying an uncertain effect.'}}; }
    finally {
      if (pendingSource && pendingSourceRequests.get(requestId) === pendingSource) pendingSourceRequests.delete(requestId);
      if (transitionSlot && transitionSlot.transitionCheck === pendingSource) transitionSlot.transitionCheck = null;
    }
  }
  async function close() {
    closing = true;
    for (const pending of windowChecks.values()) pending.controller.abort();
    for (const pending of pendingSourceRequests.values()) pending.controller.abort();
    for (const controller of pendingReconciliations.values()) controller.abort();
    const results = await Promise.allSettled([...slots.values()].map(slot => stop(slot, 'MCP transport closed')));
    const recorderResults = await Promise.allSettled([...pendingRecorderClosures].map(async ([dir, recorder]) => {
      recorder.close(); pendingRecorderClosures.delete(dir); return {state: 'preparation-recorder-closed'};
    }));
    await Promise.allSettled([...capabilitiesPending, ...Array.from(sourceReads.values(), scan => scan.promise)]);
    await Promise.allSettled(Array.from(windowChecks.values(), ticket => ticket.running));
    windowChecks.clear();
    return [...results, ...recorderResults].map(row => row.status === 'fulfilled' ? row.value : {state: 'cleanup-unverified'});
  }
  return Object.freeze({call, close, observe, cancelRequest, searchCatalog});
}
function safeCode(error) { return /^[A-Za-z][A-Za-z0-9_-]{0,95}$/.test(error?.code || error?.message || '') ? error.code || error.message : 'task-execution-unavailable'; }
module.exports = {TOOL, CATALOG_TOOL, createNativeTaskExecution, inspectExecutionOwnership, collectWorkspaceCwdHints,
  TOKEN_BOUND, SHA256_SCHEMA, CONTEXT_MAX_AGE, CONTEXT_ASSESSMENT, validContextAssessment, assessNativeSpan};
