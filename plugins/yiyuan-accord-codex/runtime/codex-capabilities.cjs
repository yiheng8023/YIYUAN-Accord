'use strict';

// One metadata query, then an optional prepared input. Never starts a model turn,
// changes configuration, copies credentials, or controls an existing thread.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {spawn, spawnSync} = require('node:child_process');
const {performance} = require('node:perf_hooks');
const {createOwnedAppServerConnection} = require('./codex-connection.cjs');

const MAX_INPUT = 65536;
const MAX_SOURCE = 262144;
const MAX_POLICY = 65536;
const MAX_REVIEWED_SKILLS = 8;
const HASH = /^[a-f0-9]{64}$/i;
const QUALIFIED_SKILL = /^[a-z0-9_-]+:[a-z0-9_-]+$/i;
const CATALOG_RECHECK_DELAYS = [150, 700, 2000];
const recentNamespaces = new Map();
const selectionOrigins = ['coordinator', 'user-named', 'user-reminder', 'controller-preselected', 'host', 'unknown'];
function fail(code, message) { const error = new Error(message); error.code = code; throw error; }
function boundResult(value) {
  if (Buffer.byteLength(JSON.stringify(value)) > 100 * 1024) throw Object.assign(new Error('capability result exceeds 100 KiB'),
    {code: 'bounded-capability-result-exceeded', processState: value?.process});
  return value;
}
function object(value) { return value && typeof value === 'object' && !Array.isArray(value); }
function text(value, limit = 16384) { return typeof value === 'string' && value.trim().length > 0 && value.length <= limit && !value.includes('\0'); }
function queryPhrases(value) {
  const phrases = Array.isArray(value) ? value : [value];
  if (!phrases.length || phrases.length > 3 || !phrases.every(phrase => text(phrase, 160))) {
    fail('INVALID_INPUT', 'supply one to three skill queries of 1 to 160 characters');
  }
  return phrases;
}
function digest(value) { return crypto.createHash('sha256').update(value).digest('hex'); }
function existingCwd(value) {
  if (!text(value, 32768) || !path.isAbsolute(value)) fail('INVALID_INPUT', 'cwd must be an absolute existing directory');
  const resolved = fs.realpathSync(value);
  if (!fs.statSync(resolved).isDirectory()) fail('INVALID_INPUT', 'cwd must be a directory');
  return resolved;
}
function samePath(a, b) {
  if (!text(a, 32768) || !text(b, 32768) || !path.isAbsolute(a) || !path.isAbsolute(b)) return false;
  const normal = value => process.platform === 'win32' ? path.resolve(value).toLowerCase() : path.resolve(value);
  return normal(a) === normal(b);
}
function sameSourcePath(a, b) {
  if (samePath(a, b)) return true;
  try { return samePath(fs.realpathSync(a), fs.realpathSync(b)); } catch (_) { return false; }
}
function launcher(explicit) {
  const anchored = value => path.isAbsolute(value) && (process.platform !== 'win32' || path.parse(value).root.length > 1);
  const command = value => {
    if (!anchored(value)) return null;
    try {
      if (!fs.statSync(value).isFile()) return null;
      const script = /\.c?js$/i.test(value);
      if (!script && process.platform === 'win32' && !/\.exe$/i.test(value)) return null;
      fs.accessSync(value, script ? fs.constants.R_OK : fs.constants.X_OK);
      return script ? {executable: process.execPath, prefix: [value]} : {executable: value, prefix: []};
    } catch { return null; }
  };
  if (explicit != null) {
    if (!text(explicit, 32768)) fail('INVALID_INPUT', 'codex path must be an absolute executable or JS launcher');
    const selected = command(explicit);
    if (!selected) fail('LAUNCHER_UNAVAILABLE', 'use an absolute native executable or installed JS launcher');
    return selected;
  }
  for (const entry of (process.env.PATH || '').split(path.delimiter)) {
    if (!entry || !anchored(entry)) continue;
    const direct = command(path.join(entry, process.platform === 'win32' ? 'codex.exe' : 'codex'));
    if (direct) return direct;
    if (process.platform === 'win32' && fs.existsSync(path.join(entry, 'codex.cmd'))) {
      const npm = command(path.join(entry, 'node_modules', '@openai', 'codex', 'bin', 'codex.js'));
      if (npm) return npm;
    }
  }
  // Desktop can supply its bundled executable even without a CLI on PATH.
  const desktop = process.env.CODEX_APP_RUNTIME_CLI_PATH;
  if (desktop && (process.platform === 'win32'
    ? path.basename(desktop).toLowerCase() === 'codex.exe' : path.basename(desktop) === 'codex')) {
    const bundled = command(desktop);
    if (bundled) return bundled;
  }
  fail('LAUNCHER_UNAVAILABLE', 'no shell-free Codex launcher found; supply --codex');
}
function milliseconds(value, fallback, maximum) {
  const n = value === undefined ? fallback : Number(value);
  if (!Number.isSafeInteger(n) || n < 50 || n > maximum) fail('INVALID_INPUT', 'deadline is outside the supported bounds');
  return n;
}
const LINUX_GROUP_OWNER = '--owned-linux-catalog';

function linuxStat(pid) {
  const line = fs.readFileSync(`/proc/${pid}/stat`, 'utf8');
  const end = line.lastIndexOf(') ');
  const [state, , group, session] = line.slice(end + 2).split(' ', 5);
  if (end < 0 || !state || !/^\d+$/.test(group) || !/^\d+$/.test(session)) throw new Error('invalid-stat');
  return {state, group: Number(group), session: Number(session)};
}

function linuxGroupAnchored() {
  try {
    const owner = linuxStat('self');
    return owner.group === process.pid && owner.session === process.pid;
  } catch (_) { return false; }
}

function linuxGroupMembers(deadline) {
  if (!linuxGroupAnchored()) return null;
  try {
    let live = 0, zombies = 0;
    const pids = fs.readdirSync('/proc');
    for (const pid of pids) {
      if (performance.now() >= deadline) return null;
      if (!/^\d+$/.test(pid) || Number(pid) === process.pid) continue;
      try {
        const row = linuxStat(pid);
        if (row.group !== process.pid || row.session !== process.pid) continue;
        if (row.state === 'Z' || row.state === 'X') zombies++;
        else live++;
      } catch (error) {
        if (!['ENOENT', 'ESRCH'].includes(error.code)) return null;
      }
    }
    return {live, zombies};
  } catch (_) { return null; }
}

function delay(ms) { return new Promise(resolve => setTimeout(resolve, ms)); }

async function waitLinuxGroup(pid, deadline) {
  for (;;) {
    try { process.kill(-pid, 0); }
    catch (error) { return error.code === 'ESRCH' ? 'absent' : 'unobservable'; }
    if (performance.now() >= deadline) return 'present';
    await delay(Math.min(25, Math.max(1, deadline - performance.now())));
  }
}

function linuxCatalogOwner(cleanupMs, executable, args) {
  // Keep this setsid leader alive through the recovery signals. The observer
  // never sends a signal using a numeric PGID after the owner has exited.
  const report = message => new Promise(resolve => {
    if (!process.connected) return resolve();
    try { process.send(message, () => resolve()); } catch (_) { resolve(); }
  });
  if (!linuxGroupAnchored()) {
    process.disconnect();
    return;
  }
  let closing = false;
  const native = spawn(executable, args, {stdio: 'inherit', shell: false});
  report({kind: 'native-start', pid: native.pid || null});
  let nativeExit = null;
  native.once('error', () => report({kind: 'native-error'}));
  native.once('exit', (code, signal) => {
    nativeExit = {code, signal};
    report({kind: 'native-exit', code, signal});
  });
  async function settle(until) {
    let last = null;
    while (performance.now() < until) {
      const group = linuxGroupMembers(until);
      if (!group) break;
      last = group;
      if (!group.live && !group.zombies && (nativeExit || !native.pid)) return group;
      await delay(Math.min(20, Math.max(1, until - performance.now())));
    }
    return last;
  }
  async function stopOwned(signal) {
    const started = performance.now();
    const group = linuxGroupMembers(started + Math.max(cleanupMs / 4, 25));
    if (!group?.live) return;
    await report({kind: 'group-stop', signal, nativeExitedCleanly: nativeExit?.code === 0 && nativeExit.signal === null});
    try { process.kill(-process.pid, signal); }
    catch (error) { await report({kind: 'group-stop-error', code: error.code}); }
  }
  async function release() {
    if (closing) return;
    closing = true;
    const started = performance.now();
    let group = await settle(started + cleanupMs);
    if (group?.live) {
      await stopOwned('SIGTERM');
      group = await settle(started + 1.5 * cleanupMs);
    }
    if (group?.live) await stopOwned('SIGKILL');
    await report({kind: 'group-last-sample', live: group?.live ?? null, zombies: group?.zombies ?? null});
    if (!nativeExit) native.unref();
    if (process.connected) process.disconnect();
  }
  // The recovery SIGTERM targets this group, including its retained owner.
  process.on('SIGTERM', () => { void release(); });
  process.once('disconnect', () => { void release(); });
  process.on('message', message => { if (message === 'release') void release(); });
}
function skillDescription(row) {
  return [row.description, row.shortDescription, row.interface?.shortDescription]
    .find(value => text(value, 4096)) ?? null;
}
function semanticPage(skills, offset) {
  // Descriptions are catalog data for the caller's model, never Skill instructions.
  const described = [];
  for (const row of skills) {
    if (!row.enabled) continue;
    const description = skillDescription(row);
    if (description) described.push({row, description});
  }
  // Native scope can be "user" for a whole plugin catalog. Keep its many
  // qualified entries from filling the first page before standalone workflows.
  const priority = row => row.scope === 'user' ? Number(QUALIFIED_SKILL.test(row.name)) : 2;
  described.sort((a, b) => priority(a.row) - priority(b.row) ||
    a.row.name.localeCompare(b.row.name) || a.row.path.localeCompare(b.row.path));
  const items = described.slice(offset, offset + 24).map(({row, description}) => ({
    name: row.name, scope: row.scope, description: Array.from(description).slice(0, 192).join(''),
  }));
  const end = offset + items.length;
  return {items, totalCandidates: described.length, nextOffset: end < described.length ? end : null};
}
function semanticOffset(value) {
  if (!Number.isInteger(value) || value < 0 || value >= 4096) fail('INVALID_INPUT', 'semanticOffset must be an integer from 0 through 4095');
  return value;
}
function safeProjection(raw, cwd, phrases, offset) {
  if (!Array.isArray(raw?.data)) fail('NATIVE_QUERY_FAILED', 'native skills result has no data array');
  const rows = raw.data.filter(row => samePath(row?.cwd, cwd));
  if (rows.length !== 1 || !Array.isArray(rows[0].skills) || !Array.isArray(rows[0].errors)) fail('NATIVE_QUERY_FAILED', 'native skills result does not identify one complete cwd inventory');
  if (rows[0].skills.length > 4096 || rows[0].errors.length > 4096) fail('NATIVE_QUERY_FAILED', 'native inventory exceeds the supported limit');
  const exact = phrases?.map(phrase => phrase.trim().toLowerCase());
  const terms = exact?.map(phrase => phrase.split(/\s+/u));
  const skills = [];
  const nativeNames = new Set();
  const namespaces = new Set();
  const groups = terms?.map(() => []);
  let enabledSkillCount = 0;
  for (const row of rows[0].skills) {
    if (!text(row?.name, 256) || !text(row.path, 32768) || !path.isAbsolute(row.path) || typeof row.enabled !== 'boolean' || !text(row.scope, 64)) fail('NATIVE_QUERY_FAILED', 'native skill identity is incomplete');
    const name = row.name.toLowerCase();
    nativeNames.add(name);
    if (QUALIFIED_SKILL.test(name)) namespaces.add(name.split(':')[0]);
    const identity = {name: row.name, path: row.path, enabled: row.enabled, scope: row.scope};
    if (row.enabled) enabledSkillCount++;
    if (!terms) {
      skills.push(identity);
      continue;
    }
    const description = skillDescription(row);
    const searchable = [row.name, description, row.shortDescription, row.interface?.displayName,
      row.interface?.shortDescription].filter(value => text(value, 4096)).join(' ').toLowerCase();
    if (!row.enabled) continue;
    const candidate = {...identity, description};
    const matches = terms.map(phrase => phrase.every(term => searchable.includes(term)));
    if (matches.some(Boolean)) {
      skills.push(candidate);
      matches.forEach((matched, index) => { if (matched) groups[index].push(candidate); });
    }
  }
  if (terms) {
    // Preserve exact-name precedence. Share the remaining preview across
    // alternatives so an early broad match cannot crowd out a narrower query.
    const preview = new Set(skills.filter(skill => exact.includes(skill.name.toLowerCase())).slice(0, 8));
    const longest = Math.max(...groups.map(group => group.length));
    for (let index = 0; index < longest && preview.size < 8; index++) {
      for (const group of groups) {
        if (index < group.length && preview.size < 8) preview.add(group[index]);
      }
    }
    return {projection: {skills: [...preview], totalMatches: skills.length, enabledSkillCount,
      ...((!skills.length || offset !== undefined) && enabledSkillCount ?
        {semanticCandidates: semanticPage(rows[0].skills, offset ?? 0)} : {}),
      loadErrorCount: rows[0].errors.length}, nativeNames, namespaces, loadErrorCount: rows[0].errors.length};
  }
  // Error text and descriptions may contain unrelated configuration or data.
  const errors = rows[0].errors.map(row => ({kind: 'native-skill-load-error',
    path: text(row?.path, 32768) && path.isAbsolute(row.path) ? row.path : null, detailsOmitted: true}));
  return {projection: {skills, errors}, nativeNames, namespaces, loadErrorCount: errors.length};
}
async function inventory(options, requested = null) {
  if (!object(options)) fail('INVALID_INPUT', 'inventory options are required');
  const selections = Array.isArray(requested) ? requested : requested ? [requested] : [];
  const phrases = Object.hasOwn(options, 'skillQuery') ? queryPhrases(options.skillQuery) : null;
  if (Object.hasOwn(options, 'semanticOffset') && !phrases) fail('INVALID_INPUT', 'semanticOffset requires a skill query');
  const offset = Object.hasOwn(options, 'semanticOffset') ? semanticOffset(options.semanticOffset) : undefined;
  const terms = (selections.length ? selections.map(selection => selection.name) : phrases || [])
    .map(value => value.trim().toLowerCase());
  const exactNames = [...new Set(terms.filter(value => QUALIFIED_SKILL.test(value)))];
  const cwd = existingCwd(options.cwd);
  const deadlineMs = milliseconds(options.deadlineMs, 10000, 60000);
  const cleanupMs = milliseconds(options.cleanupMs, 5000, 10000);
  const launch = launcher(options.codexPath);
  const windows = process.platform === 'win32';
  const catalogKey = JSON.stringify([launch.executable, launch.prefix, process.env.CODEX_HOME,
    windows ? cwd.toLowerCase() : cwd]);
  const prior = recentNamespaces.get(catalogKey);
  const knownNamespaces = new Set(prior?.namespaces);
  const linux = process.platform === 'linux';
  const nativeArgs = [...launch.prefix, 'app-server', '--stdio'];
  const child = spawn(linux ? process.execPath : launch.executable, linux
    ? [__filename, LINUX_GROUP_OWNER, String(cleanupMs), launch.executable, ...nativeArgs] : nativeArgs, {
    cwd, stdio: linux ? ['pipe', 'pipe', 'pipe', 'ipc'] : ['pipe', 'pipe', 'pipe'],
    // Marketplace Git transfers can outlive the Windows inventory and hold its pipes.
    env: windows ? {...process.env, GIT_ALLOW_PROTOCOL: ''} : process.env,
    windowsHide: true, detached: !windows, shell: false,
  });
  const ownerPid = child.pid || null;
  let ownedPid = linux ? null : ownerPid, ownerExited = false, ownerVerified = false;
  // Own stream errors even after the borrowed connection detaches during close.
  child.stdin.on('error', () => {});
  child.stdout.on('error', () => {});
  child.stderr.on('error', () => {});
  let exited = false, closeObserved = false, exitCode = null, signal = null, spawnError = false, stderrBytes = 0;
  let forced = false, terminationAttempt = null, terminationExitCode = null, terminationSignal = null,
    terminationError = null, terminationElapsedMs = null, processGroupState = null, groupSample = null,
    groupStopObservedAt = null, groupStopFollowedNativeExit = false;
  if (linux) child.on('message', message => {
    if (message.kind === 'native-start') { ownedPid = message.pid; ownerVerified = true; }
    if (message.kind === 'native-error') spawnError = true;
    if (message.kind === 'native-exit') { exited = true; exitCode = message.code; signal = message.signal; }
    if (message.kind === 'group-last-sample') groupSample = {live: message.live, zombies: message.zombies};
    if (message.kind === 'group-stop') {
      if (groupStopObservedAt === null) {
        groupStopObservedAt = performance.now();
        groupStopFollowedNativeExit = message.nativeExitedCleanly === true;
      }
      forced = true;
      terminationAttempt = 'owned-process-group';
      terminationSignal = message.signal;
    }
    if (message.kind === 'group-stop-error') terminationError = message.code || null;
  });
  // Last attempted stage, not evidence that the peer received the request.
  let connection, pendingFailure, queryPhase = 'initialize';
  const closed = new Promise(resolve => {
    child.once('error', () => { spawnError = true; });
    child.once('exit', (code, reason) => {
      ownerExited = true;
      if (!linux) { exited = true; exitCode = code; signal = reason; }
    });
    child.once('close', () => { closeObserved = true; resolve(); });
  });
  child.stderr.on('data', data => { stderrBytes += data.length; if (stderrBytes > MAX_SOURCE) connection?.close(); });
  const waitExit = ms => new Promise(resolve => {
    const timer = setTimeout(() => resolve(false), ms);
    closed.then(() => { clearTimeout(timer); resolve(true); });
  });
  let snapshot, catalogCoverage, snapshotObservedAt;
  const started = performance.now();
  try {
    connection = createOwnedAppServerConnection({stdin: child.stdin, stdout: child.stdout,
      connectionId: crypto.randomUUID(), hostVersion: 'metadata-query-version-unobserved',
      maxMessageBytes: 1048576, maxJournalBytes: 2097152});
    const deadline = started + deadlineMs;
    await connection.transport.request('initialize', {clientInfo: {name: 'accord_capability_inventory', version: '1.0.0'}}, deadline);
    queryPhase = 'initialized';
    await connection.transport.notify('initialized', {}, deadline);
    queryPhase = 'skills-list';
    const read = async forceReload => safeProjection(await connection.transport.request('skills/list',
      {cwds: [cwd], forceReload}, deadline), cwd, phrases, offset);
    const firstReadStarted = performance.now();
    snapshot = await read(true);
    snapshotObservedAt = performance.now();
    const reloadBudget = snapshotObservedAt - firstReadStarted + 100;
    // A fresh process can report its local catalog before discovering plugins.
    // Another process's startup checks do not cover this connection.
    const firstGeneralLookup = !!phrases && terms.some(term =>
      !QUALIFIED_SKILL.test(term) && !snapshot.nativeNames.has(term));
    const initialNamespaces = snapshot.namespaces.size;
    let initialStartupCheck = firstGeneralLookup;
    const selectionMissing = selection => QUALIFIED_SKILL.test(selection.name) &&
      !snapshot.projection.skills.some(row => row.name === selection.name && sameSourcePath(row.path, selection.path));
    const gap = () => ({requestedExactUnconfirmed: exactNames.filter(name => !snapshot.nativeNames.has(name)),
      priorNamespacesMissing: [...knownNamespaces].filter(name => !snapshot.namespaces.has(name)).length,
      ...(selections.length ? {requestedSourceUnconfirmed: selections.some(selectionMissing)} : {})});
    const needsRecheck = () => {
      const missing = gap();
      return !snapshot.loadErrorCount && (initialStartupCheck || missing.requestedSourceUnconfirmed ||
        missing.requestedExactUnconfirmed.length > 0 || missing.priorNamespacesMissing > 0);
    };
    let reads = 1, latePreparationReads = 0, recheckFailed = false;
    async function recheck(forceReload) {
      queryPhase = 'skills-list-recheck';
      // A later list can lose a family seen earlier on this connection.
      // Keep the gap local to this lookup. Never restore stale Skill rows.
      for (const name of snapshot.namespaces) knownNamespaces.add(name);
      try { snapshot = await read(forceReload); }
      catch (_) { recheckFailed = true; return; }
      snapshotObservedAt = performance.now();
      reads++;
    }
    for (const [attempt, waitMs] of CATALOG_RECHECK_DELAYS.entries()) {
      if (!needsRecheck() || performance.now() + waitMs + 100 >= deadline) break;
      await delay(waitMs);
      const previous = snapshot;
      // The host invalidates discovery caches when installed plugins change.
      // Let these reads reuse its caches; if the gap persists, allow one final
      // fresh scan when the preserved query budget can accommodate it.
      const reload = attempt === CATALOG_RECHECK_DELAYS.length - 1 && performance.now() + reloadBudget < deadline;
      await recheck(reload);
      if (recheckFailed) break;
      if (initialStartupCheck && snapshot.namespaces.size > initialNamespaces &&
          snapshot.nativeNames.size === previous.nativeNames.size &&
          [...snapshot.nativeNames].every(name => previous.nativeNames.has(name))) {
        initialStartupCheck = false;
      }
    }
    // A reviewed exact path can be missing even after the normal lookup window.
    // Keep at most two late reads in its existing deadline, without admitting
    // the path until the native list and the subsequent source hash agree.
    const reviewed = selections.filter(selection => selection.expectedSha256);
    if (reviewed.length) {
      for (const finalRead of [false, true]) {
        if (recheckFailed || snapshot.loadErrorCount || !reviewed.some(selectionMissing)) break;
        const available = deadline - performance.now() - Math.max(300, reloadBudget);
        if (available < 300) break;
        await delay(finalRead ? available : Math.min(1000, available / 2));
        if (performance.now() >= deadline - Math.max(100, reloadBudget - 100)) break;
        latePreparationReads++;
        await recheck(finalRead);
      }
    }
    catalogCoverage = {state: 'native-snapshot', reads, ...gap(), firstGeneralLookup,
      ...(recheckFailed ? {recheckFailed} : {}), ...(latePreparationReads ? {latePreparationReads} : {})};
    if (!recheckFailed) queryPhase = 'complete';
  } catch (_) {
    pendingFailure = {code: 'NATIVE_QUERY_FAILED', message: 'native metadata query failed; no model turn was requested'};
  } finally {
    connection?.close();
    // The connection removes its data listener. Continue draining the owned
    // pipe so buffered shutdown output cannot prevent end/close observation.
    child.stdout.resume();
    child.stdin.end();
  }
  if (linux && ownerPid !== null) {
    const recoveryDeadline = performance.now() + 2 * cleanupMs;
    if (child.connected) child.send('release', () => {});
    await waitExit(Math.max(1, recoveryDeadline - performance.now()));
    processGroupState = !ownerVerified ? 'unobservable' :
      ownerExited ? await waitLinuxGroup(ownerPid, recoveryDeadline) : 'owner-not-exited';
    if (groupStopObservedAt !== null) terminationElapsedMs = Math.max(0, Math.round(performance.now() - groupStopObservedAt));
    if (child.connected) child.disconnect();
  } else if (!await waitExit(cleanupMs)) {
    if (!exited && ownedPid !== null && child.pid === ownedPid && child.exitCode === null && child.signalCode === null) {
      forced = true;
      const terminationStarted = performance.now();
      if (windows) {
        terminationAttempt = 'owned-pid-tree';
        // On the supported Windows Node runtime, keep the original process
        // handle alive across the bounded helper. An asynchronous launch could
        // process onexit/handle.close before taskkill resolves the numeric PID.
        const stopped = spawnSync(path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'taskkill.exe'),
          ['/PID', String(ownedPid), '/T', '/F'], {stdio: 'ignore', windowsHide: true, shell: false, timeout: cleanupMs});
        terminationExitCode = Number.isInteger(stopped.status) ? stopped.status : null;
        terminationSignal = /^SIG[A-Z0-9]{1,20}$/.test(stopped.signal || '') ? stopped.signal : null;
        terminationError = /^E[A-Z0-9_]{1,40}$/.test(stopped.error?.code || '') ? stopped.error.code : null;
      } else {
        terminationAttempt = 'owned-process-group';
        try { process.kill(-ownedPid, 'SIGKILL'); } catch (error) {
          terminationError = /^E[A-Z0-9_]{1,40}$/.test(error.code || '') ? error.code : null;
        }
      }
      // Helper/signal diagnostics only: none proves native exit or tree closure.
      terminationElapsedMs = Math.max(0, Math.round(performance.now() - terminationStarted));
    }
    await waitExit(cleanupMs);
  }
  const processState = {pid: ownedPid, started: ownedPid !== null, stdinClosed: child.stdin.writableEnded,
    exitObserved: exited, closeObserved, exitCode, signal, forced, terminationAttempt, stderrBytes,
    queryPhase, terminationExitCode, terminationSignal, terminationError, terminationElapsedMs,
    descendantVerification: exited && !closeObserved ? 'unknown-launcher-exited-with-open-pipes' :
      linux && processGroupState === 'absent' ? 'owned-process-group-absent' : 'not-independently-observed',
    ...(linux ? {processGroupId: ownerPid, processGroupState, groupSample,
      ...(groupStopFollowedNativeExit ? {terminationScope: 'after-native-exit'} : {})} : {})};
  // Keep a completed local response when only the verified post-query tail
  // required a signal. Any unfinished query or unresolved group still fails.
  const closedPostQueryTail = groupStopFollowedNativeExit && !terminationError && queryPhase === 'complete' &&
    exited && exitCode === 0 && signal === null && closeObserved && processGroupState === 'absent';
  if (ownedPid !== null && !exited || !closeObserved || linux && ownerPid !== null && processGroupState !== 'absent') {
    // Do not keep this CLI alive for an unobserved child. Preserve its exact PID
    // for the caller's recovery; do not claim that a kill request proved exit.
    child.stdout.destroy(); child.stderr.destroy(); child.stdin.destroy(); child.unref();
    pendingFailure = {code: 'CLEANUP_UNVERIFIED', message: 'owned metadata process or group closure was not observed; reconcile the returned process information'};
  } else if (!pendingFailure && (spawnError || (forced && !closedPostQueryTail) || exitCode !== 0)) {
    pendingFailure = {code: 'NATIVE_QUERY_FAILED', message: 'metadata process did not close normally; inventory is not admitted'};
  }
  if (pendingFailure) { const error = new Error(pendingFailure.message); error.code = pendingFailure.code; error.processState = processState; throw error; }
  if (closedPostQueryTail) catalogCoverage.backgroundCompletion = 'unconfirmed-after-owned-group-stop';
  // An unresolved namespace gap is not a new baseline for the next process.
  if (!snapshot.loadErrorCount && !catalogCoverage.recheckFailed && !closedPostQueryTail && !catalogCoverage.priorNamespacesMissing) {
    const latest = recentNamespaces.get(catalogKey);
    const observation = latest && latest.observedAt > snapshotObservedAt ? latest :
      {namespaces: snapshot.namespaces, observedAt: snapshotObservedAt};
    recentNamespaces.delete(catalogKey);
    if (recentNamespaces.size >= 16) recentNamespaces.delete(recentNamespaces.keys().next().value);
    recentNamespaces.set(catalogKey, observation);
  }
  const projection = snapshot.projection;
  const result = {schema: 'yiyuan-accord-capability-inventory/v1', cwd, observedAt: new Date().toISOString(),
    ...projection, catalogCoverage, process: processState,
    claimLimit: 'Native catalog snapshot for this cwd. Verify actual availability and authority before use.'};
  if (!phrases) return result;
  if (projection.skills.length) {
    result.skillUse = {
      currentTask: 'Review source, policy and effects with your permitted tools. Pin both hashes in skillRequest. Set useInCurrentTask to load it. Leave personal actions to the user.',
      authorizedDelegation: 'Attach the reviewed Skill item via spawn_agent.items or send_input.items at a new turn. Verify delivery, especially if the recipient was busy.',
      unavailable: 'Use an authorized alternative or deliver independently verifiable work. Report gaps.',
    };
  }
  if (projection.semanticCandidates?.items.length) {
    result.semanticGuidance = 'Match descriptions across languages. Check the exact name, source and policy.';
    if (projection.semanticCandidates.nextOffset !== null) result.semanticGuidance += ' For more, pass nextOffset as semanticOffset.';
  } else if (!projection.semanticCandidates && projection.totalMatches > projection.skills.length) {
    result.semanticGuidance = 'Only some matches are shown. Narrow the query or pass semanticOffset: 0 to compare enabled Skill descriptions beyond literal matches.';
  }
  let coverage;
  if (projection.loadErrorCount) coverage = 'Coverage is incomplete. Check relevant load errors.';
  else if (catalogCoverage.recheckFailed) coverage = 'Coverage is incomplete. Recheck failed. Using prior snapshot.';
  else if (catalogCoverage.requestedExactUnconfirmed.length || catalogCoverage.priorNamespacesMissing) coverage = 'Coverage is incomplete. Requested or prior plugins unconfirmed.';
  else if (catalogCoverage.firstGeneralLookup && catalogCoverage.reads === 1) coverage = 'Coverage is incomplete. Late discovery unchecked.';
  else if (!projection.skills.length) coverage = projection.enabledSkillCount ?
    'If useful, try one lookup with synonyms or another language.' : 'No enabled Skills in this snapshot.';
  if (closedPostQueryTail) {
    const background = 'Background discovery completion is unconfirmed. Snapshot predates cleanup.';
    coverage = coverage ? coverage + ' ' + background : background;
  }
  const nextStep = 'This search covers Skills only. Compare relevant host tools and MCP services when useful. Verify effects. For a remaining gap or likely gain, try host marketplace search or permitted web search with public terms only. Check fit and authority before installation or trust.';
  result.nextStep = coverage ? coverage + ' ' + nextStep : nextStep;
  return boundResult(result);
}
function requestInput(raw) {
  if (!object(raw) || Buffer.byteLength(JSON.stringify(raw), 'utf8') > MAX_INPUT ||
      !text(raw.originalRequest) || !object(raw.delegation) || !text(raw.delegation.sourceRef, 4096) ||
      !text(raw.delegation.scope, 8192) || !object(raw.selection) ||
      !text(raw.selection.name, 256) || !/^[a-zA-Z0-9][a-zA-Z0-9_-]*(?::[a-zA-Z0-9][a-zA-Z0-9_-]*)?$/.test(raw.selection.name) ||
      !text(raw.selection.path, 32768) || !path.isAbsolute(raw.selection.path)) fail('INVALID_INPUT', 'bounded original request, delegation source/scope and exact skill selection are required');
  if (Object.hasOwn(raw.selection, 'expectedSha256') &&
      (typeof raw.selection.expectedSha256 !== 'string' || !HASH.test(raw.selection.expectedSha256))) fail('INVALID_INPUT', 'expected source hash must be SHA-256');
  if (Object.hasOwn(raw.selection, 'expectedPolicySha256') &&
      (!Object.hasOwn(raw.selection, 'expectedSha256') || raw.selection.expectedPolicySha256 !== null &&
       (typeof raw.selection.expectedPolicySha256 !== 'string' || !HASH.test(raw.selection.expectedPolicySha256)))) fail('INVALID_INPUT', 'reviewed policy requires the reviewed skill hash and a SHA-256 or absent-policy null');
  if (Object.hasOwn(raw.selection, 'firstSelection')) {
    const first = raw.selection.firstSelection;
    if (!object(first) || Object.keys(first).length !== 2 || !selectionOrigins.includes(first.origin) ||
        !text(first.sourceRef, 4096)) fail('INVALID_INPUT', 'identify the observed first selection and its source');
  }
  if (Object.hasOwn(raw.selection, 'invocationReview')) {
    const review = raw.selection.invocationReview;
    if (!object(review) || !['delegated-explicit', 'personal-action-required'].includes(review.disposition) ||
        !text(review.sourceRef, 4096) || !text(review.basis, 2048) ||
        !Object.hasOwn(raw.selection, 'expectedPolicySha256')) fail('INVALID_INPUT', 'bind the invocation review to both reviewed source hashes, its source and the delegated effect');
  }
  return raw;
}
function readSource(file, maximum, optional = false) {
  if (optional) {
    try { fs.lstatSync(file); } catch (error) { if (error.code === 'ENOENT') return null; throw error; }
  }
  const realPath = fs.realpathSync(file), descriptor = fs.openSync(realPath, 'r');
  let bytes;
  try {
    const before = fs.fstatSync(descriptor);
    if (!before.isFile() || before.size > maximum) fail('INVALID_SOURCE', 'selected source is not a bounded regular file');
    const buffer = Buffer.alloc(maximum + 1);
    let length = 0, amount;
    while (length < buffer.length && (amount = fs.readSync(descriptor, buffer, length, buffer.length - length, null)) > 0) length += amount;
    const after = fs.fstatSync(descriptor), current = fs.statSync(file);
    if (length > maximum || before.size !== after.size || before.mtimeMs !== after.mtimeMs ||
        before.ino !== current.ino || before.dev !== current.dev || fs.realpathSync(file) !== realPath) fail('SOURCE_CHANGED', 'selected source changed during observation');
    bytes = buffer.subarray(0, length);
  } finally { fs.closeSync(descriptor); }
  let body;
  try { body = new TextDecoder('utf-8', {fatal: true}).decode(bytes); } catch (_) { fail('INVALID_SOURCE', 'selected source is not UTF-8'); }
  return {realPath, sha256: digest(bytes), body};
}
function sourceInvocationRestriction(skill) {
  // Codex trims Unicode whitespace on the opening and closing lines.
  const rows = skill.split('\n');
  const delimiter = /^\p{White_Space}*---\p{White_Space}*$/u;
  if (!delimiter.test(rows[0])) return 'unknown';
  const end = rows.findIndex((line, index) => index > 0 && delimiter.test(line));
  if (end < 0) return 'unknown';
  const lines = rows.slice(1, end).map(line => line.replace(/\r$/, '')).filter(line => !/^\s*(?:#.*)?$/.test(line));
  if (!lines.length) return 'unknown';
  const indent = /^ */.exec(lines[0])[0];
  // Codex can end the header on a line the author meant as scalar text.
  // Hold a competing policy before an aligned close, without treating
  // indentation alone or an example later in the body as a restriction.
  if (rows[end].indexOf('---') > indent.length) {
    const close = rows.findIndex((line, i) => i > end && delimiter.test(line) && line.indexOf('---') <= indent.length);
    for (let i = end + 1; i < close; i++) {
      const line = rows[i];
      if (line.startsWith(indent) && /^['"]?disable-model-invocation['"]?[ \t]*:/.test(line.slice(indent.length))) return 'unknown';
    }
  }
  let restriction = 'unspecified';
  let sequenceValue = false;
  for (const line of lines) {
    if (!line.startsWith(indent)) return 'unknown';
    const field = line.slice(indent.length);
    if (field.startsWith(' ')) continue; // Nested value or literal block text.
    if (sequenceValue && /^-(?:[ \t]|$)/.test(field)) continue;
    // Only ordinary block-mapping keys have an unambiguous identity here.
    // Complex keys, aliases and merges require the author's native entry.
    const entry = /^(?:([A-Za-z0-9_-]+)|"([A-Za-z0-9_-]+)"|'([A-Za-z0-9_-]+)')[ \t]*:(?:[ \t]+(.*)|$)/.exec(field);
    if (!entry) return 'unknown';
    sequenceValue = /^(?:#.*)?$/.test((entry[4] || '').trim());
    if ((entry[1] || entry[2] || entry[3]) !== 'disable-model-invocation') continue;
    const value = /^(true|false)(?:[ \t]+#.*)?$/i.exec((entry[4] || '').trim());
    if (restriction !== 'unspecified' || !value) return 'unknown';
    restriction = value[1].toLowerCase() === 'true';
  }
  return restriction;
}
function nativePolicyBoolean(token) {
  if (['true', 'True', 'TRUE'].includes(token)) return true;
  if (['false', 'False', 'FALSE'].includes(token)) return false;
  return 'unknown';
}
function implicitMatching(yaml) {
  if (yaml == null) return 'unspecified';
  const lines = yaml.split(/\r?\n/).filter(line => !/^\s*(?:#.*)?$/.test(line));
  if (/^---(?:\s+#.*)?\s*$/.test(lines[0])) lines.shift();
  if (/^\.\.\.(?:\s+#.*)?\s*$/.test(lines.at(-1))) lines.pop();
  if (!lines.length) return 'unspecified';
  const indent = /^ */.exec(lines[0])[0].length;
  const mappingField = /^(?:([\w-]+)|"([\w-]+)"|'([\w-]+)')[ \t]*:(?:[ \t]+(.*)|$)/;
  let inPolicy = false, seenPolicy = false, childIndent = null, value = 'unspecified';
  for (const line of lines) {
    const depth = /^ */.exec(line)[0].length, field = line.slice(depth);
    if (depth < indent || field.startsWith('\t')) return 'unknown';
    if (depth === indent) {
      const root = mappingField.exec(field);
      if (!root) return 'unknown';
      inPolicy = (root[1] || root[2] || root[3]) === 'policy';
      if (inPolicy) {
        const raw = (root[4] || '').trim();
        const inline = /^\{\s*(?:allow_implicit_invocation:[ \t]+([A-Za-z]+)\s*)?\}(?:\s+#.*)?$/.exec(raw);
        if (seenPolicy || !inline && !/^(?:#.*)?$/.test(raw)) return 'unknown';
        seenPolicy = true;
        if (inline) {
          childIndent = -1;
          if (inline[1]) value = nativePolicyBoolean(inline[1]);
        }
      }
    } else if (inPolicy) {
      childIndent ??= depth;
      if (childIndent < 0 || depth < childIndent) return 'unknown';
      if (depth !== childIndent) continue;
      const child = mappingField.exec(field);
      if (!child) return 'unknown';
      if ((child[1] || child[2] || child[3]) !== 'allow_implicit_invocation') continue;
      const flag = /^([A-Za-z]+)(?:[ \t]+#.*)?$/.exec((child[4] || '').trim());
      if (value !== 'unspecified' || !flag) return 'unknown';
      value = nativePolicyBoolean(flag[1]);
    }
  }
  return value;
}
function invocationPolicy(skill, yaml) {
  return {allowImplicitInvocation: implicitMatching(yaml),
    disableModelInvocation: sourceInvocationRestriction(skill),
    interpretation: 'Review source restrictions before using this metadata for delegated work.'};
}
function requiresExplicitInvocation({allowImplicitInvocation, disableModelInvocation}) {
  return allowImplicitInvocation === 'unknown' || disableModelInvocation === 'unknown' ? 'unknown' :
    allowImplicitInvocation === false || disableModelInvocation === true;
}
function requestMentionsSkill(request, name) {
  // A native $skill reference is observable. Plain-language choices and reminders require review of the original.
  return Array.from(request.matchAll(/\$([a-zA-Z0-9][a-zA-Z0-9_-]*(?::[a-zA-Z0-9][a-zA-Z0-9_-]*)?)/g),
    match => match[1]).includes(name);
}
function prepareSelected(request, current, useInCurrentTask) {
  const exact = current.skills.filter(row => row.name === request.selection.name && samePath(row.path, request.selection.path));
  const matches = exact.length ? exact : current.skills.filter(row => row.name === request.selection.name && sameSourcePath(row.path, request.selection.path));
  if (!matches.length && QUALIFIED_SKILL.test(request.selection.name) && current.catalogCoverage.requestedSourceUnconfirmed) {
    fail('SKILL_CATALOG_UNCONFIRMED', 'exact selected plugin Skill was not observed in this native snapshot');
  }
  if (!matches.length || matches.some(row => row.enabled !== matches[0].enabled || !sameSourcePath(row.path, matches[0].path))) fail('SKILL_NOT_FOUND', 'exact selected skill is not unique in this native cwd inventory');
  const chosen = matches[0];
  if (!chosen.enabled) fail('SKILL_DISABLED', 'selected skill is disabled; no input was prepared');
  const skill = readSource(chosen.path, MAX_SOURCE);
  const policyPath = path.join(path.dirname(skill.realPath), 'agents', 'openai.yaml');
  const yaml = readSource(policyPath, MAX_POLICY, true);
  const expected = request.selection;
  if (useInCurrentTask && (!Object.hasOwn(expected, 'expectedSha256') ||
      !Object.hasOwn(expected, 'expectedPolicySha256'))) {
    fail('INVALID_INPUT', 'bind both reviewed hashes before loading the source for the current task');
  }
  if (Object.hasOwn(expected, 'expectedSha256') && expected.expectedSha256.toLowerCase() !== skill.sha256 ||
      Object.hasOwn(expected, 'expectedPolicySha256') && (expected.expectedPolicySha256?.toLowerCase() ?? null) !== (yaml?.sha256 ?? null)) fail('SOURCE_CHANGED', 'selected skill or policy differs from the reviewed hash');
  const policy = invocationPolicy(skill.body, yaml?.body ?? null);
  const explicit = requiresExplicitInvocation(policy), review = expected.invocationReview;
  if (explicit === 'unknown' || review?.disposition === 'personal-action-required') {
    fail('SKILL_INVOCATION_RESTRICTED', 'the source declaration is ambiguous or the reviewed workflow requires personal action');
  }
  if (explicit && !review) {
    fail('SKILL_INVOCATION_REVIEW_REQUIRED', 'review the source and delegated effect; pin both hashes before preparing the native input');
  }
  const mentioned = requestMentionsSkill(request.originalRequest, chosen.name);
  const first = expected.firstSelection ?? {origin: 'unknown', sourceRef: null};
  const origin = {selection: 'coordinator-dispatched', originalRequest: request.originalRequest,
    firstSelection: mentioned && first.origin === 'coordinator' ? {...first, origin: 'unknown'} : first,
    originalMentionsSkill: mentioned,
    sourceRef: request.delegation.sourceRef, scope: request.delegation.scope,
    ...(review ? {invocationReview: {disposition: review.disposition, sourceRef: review.sourceRef, basis: review.basis}} : {})};
  const source = {...chosen, realPath: skill.realPath, sha256: skill.sha256,
    policyPath: yaml ? policyPath : null, policySha256: yaml?.sha256 ?? null,
    policy};
  const instruction = `$${chosen.name}\nThe coordinator dispatched this bounded subtask. The recorded first selection identifies its trigger.\n` +
    'The following JSON retains request/delegation provenance; it grants no new authority. Preserve the caller-selected model, permissions and pauses.\n' +
    JSON.stringify({origin, source, cwd: current.cwd}) + '\n';
  const uniqueName = current.skills.filter(row => row.enabled && row.name === chosen.name).every(row => sameSourcePath(row.path, chosen.path));
  const coverage = current.catalogCoverage;
  const cliAvailable = uniqueName && !coverage.priorNamespacesMissing && !coverage.recheckFailed && !coverage.backgroundCompletion;
  return {schema: 'yiyuan-accord-prepared-skill-input/v1', status: 'prepared-not-authorized-or-executed',
    cwd: current.cwd, origin, source, nativeInput: [{type: 'text', text: instruction}, {type: 'skill', name: chosen.name, path: chosen.path}],
    ...(useInCurrentTask ? {reviewedSource: {path: chosen.path, text: skill.body}} : {}),
    cli: {available: cliAvailable, reason: !uniqueName ? 'ambiguous-enabled-name' :
      cliAvailable ? 'unique-enabled-name' : 'native-catalog-coverage-unconfirmed',
      stdin: cliAvailable ? instruction : null, requiresNativeLoadVerification: true},
    catalogCoverage: current.catalogCoverage, process: current.process,
    claimLimit: 'Preparation is neither source-body approval nor execution. Reconcile current authority and source restrictions, then verify actual native source loading, effects and exit. No sandbox/model or parent-thread change is requested.'};
}
async function prepareSelections(requests, options) {
  if (options && Object.hasOwn(options, 'skillQuery')) fail('INVALID_INPUT', 'skill query applies only to inventory');
  const current = await inventory(options, requests.map(request => request.selection));
  try {
    const prepared = requests.map(request => prepareSelected(request, current, options?.useInCurrentTask === true));
    for (const [index, item] of prepared.entries()) {
      if (prepared.slice(0, index).some(other => item.source.name === other.source.name ||
          sameSourcePath(item.source.realPath, other.source.realPath))) {
        fail('INVALID_INPUT', 'select distinct Skill names and source files');
      }
    }
    return prepared;
  } catch (error) { error.processState = current.process; throw error; }
}
async function prepare(raw, options) {
  const [prepared] = await prepareSelections([requestInput(raw)], options);
  return prepared;
}
function reviewedSkillItem(prepared, useInCurrentTask) {
  const {origin, source: reviewed, nativeInput, status, process: processState} = prepared;
  if (useInCurrentTask && typeof prepared.reviewedSource?.text !== 'string') fail('reviewed-skill-source-unavailable', 'reviewed Skill text is unavailable');
  return boundResult({
    schema: 'yiyuan-accord-reviewed-skill-item/v1', status, skillItem: nativeInput[1],
    firstSelection: origin.firstSelection, originalMentionsSkill: origin.originalMentionsSkill,
    sha256: reviewed.sha256, policySha256: reviewed.policySha256, process: processState,
    ...(useInCurrentTask ? {reviewedSource: prepared.reviewedSource} : {}),
    nextStep: useInCurrentTask ?
      'Apply within scope and verify the outcome.' :
      'Check destination enablement. Attach this Skill and the original request at turn start. Verify delivery and use.',
  });
}
async function prepareBatch(raw, options) {
  if (!Array.isArray(raw) || !raw.length || raw.length > MAX_REVIEWED_SKILLS) {
    fail('INVALID_INPUT', 'provide an ordered, bounded set of reviewed Skill requests');
  }
  const requests = raw.map(requestInput);
  if (requests.some(({selection}) => !Object.hasOwn(selection, 'expectedSha256') ||
      !Object.hasOwn(selection, 'expectedPolicySha256'))) {
    fail('INVALID_INPUT', 'bind both reviewed hashes for each Skill in the batch');
  }
  return prepareSelections(requests, options);
}
async function readStdin(deadlineMs) {
  if (process.stdin.isTTY) fail('INVALID_INPUT', 'prepare requires piped JSON, not an interactive prompt');
  let bytes = 0, parts = [];
  const timer = setTimeout(() => process.stdin.destroy(new Error('stdin deadline exceeded')), deadlineMs);
  try {
    for await (const chunk of process.stdin) {
      bytes += chunk.length;
      if (bytes > MAX_INPUT) fail('INVALID_INPUT', 'stdin exceeds the request byte limit');
      parts.push(chunk);
    }
  } catch (_) { fail('INVALID_INPUT', 'stdin exceeded its byte/time bound or became unavailable'); }
  finally { clearTimeout(timer); }
  try { return JSON.parse(Buffer.concat(parts).toString('utf8')); } catch (_) { fail('INVALID_INPUT', 'stdin must contain one JSON request'); }
}
async function main(args) {
  if (args.length === 1 && args[0] === '--help') return {commands: ['inventory --cwd ABSOLUTE|. [--skill-query "task words" (up to 3)] [--semantic-offset N] [--codex EXE_OR_JS] [--deadline-ms 10000] [--cleanup-ms 5000]', 'prepare --cwd ABSOLUTE [--codex EXE_OR_JS] [--deadline-ms 10000] [--cleanup-ms 5000] < request.json'],
    prepareRequest: {originalRequest: 'bounded original user requirement', delegation: {sourceRef: 'actual input or delegation locator', scope: 'bounded subtask'},
      useInCurrentTask: 'true loads the reviewed source with both hashes and permits --cwd .',
      selection: {name: 'enabled-skill', path: 'native inventory absolute SKILL.md', expectedSha256: 'optional reviewed SHA-256', expectedPolicySha256: 'optional reviewed SHA-256 or null',
        firstSelection: {origin: selectionOrigins.join(' | '), sourceRef: 'observed first decision or reminder'},
        invocationReview: {disposition: 'delegated-explicit or personal-action-required', sourceRef: 'reviewed source and delegation', basis: 'effect covered by delegation or reserved for the person'}}},
    effects: 'One metadata process. No model turn, configuration change, credential copy or thread control.',
    timing: 'Keep the helper alive through the prepare input deadline, query and up to three cleanup windows.'};
  const op = args.shift(), options = {}, keys = {'--cwd': 'cwd', '--codex': 'codexPath', '--deadline-ms': 'deadlineMs', '--cleanup-ms': 'cleanupMs'};
  if (!['inventory', 'prepare'].includes(op)) fail('INVALID_INPUT', 'expected inventory or prepare');
  if (op === 'inventory') Object.assign(keys, {'--skill-query': 'skillQuery', '--semantic-offset': 'semanticOffset'});
  while (args.length) {
    const key = keys[args.shift()], value = args.shift();
    if (!key || value === undefined || key !== 'skillQuery' && Object.hasOwn(options, key)) fail('INVALID_INPUT', 'unsupported, duplicate or incomplete option');
    if (key === 'skillQuery') (options.skillQuery ??= []).push(value);
    else if (key === 'semanticOffset') options[key] = semanticOffset(/^\d+$/u.test(value) ? Number(value) : NaN);
    else options[key] = value;
  }
  if (op === 'inventory') {
    if (options.cwd === '.') options.cwd = process.cwd();
    return inventory(options);
  }
  const request = await readStdin(milliseconds(options.deadlineMs, 10000, 60000));
  if (request?.useInCurrentTask === undefined || request.useInCurrentTask === false) return prepare(request, options);
  if (request.useInCurrentTask !== true) fail('INVALID_INPUT', 'useInCurrentTask must be a boolean');
  if (options.cwd === '.') options.cwd = process.cwd();
  const prepared = await prepare(request, {...options, useInCurrentTask: true});
  return reviewedSkillItem(prepared, true);
}
if (require.main === module && process.platform === 'linux' && process.send && process.argv[2] === LINUX_GROUP_OWNER) {
  linuxCatalogOwner(milliseconds(process.argv[3], 5000, 10000), process.argv[4], process.argv.slice(5));
} else if (require.main === module) main(process.argv.slice(2)).then(result => process.stdout.write(JSON.stringify(result) + '\n')).catch(error => {
  process.stdout.write(JSON.stringify({status: 'failed', error: {code: typeof error.code === 'string' ? error.code : 'CAPABILITY_ERROR',
    message: ['INVALID_INPUT', 'LAUNCHER_UNAVAILABLE', 'NATIVE_QUERY_FAILED', 'bounded-capability-result-exceeded', 'CLEANUP_UNVERIFIED', 'SKILL_NOT_FOUND', 'SKILL_CATALOG_UNCONFIRMED', 'SKILL_DISABLED', 'SKILL_INVOCATION_RESTRICTED', 'SKILL_INVOCATION_REVIEW_REQUIRED', 'INVALID_SOURCE', 'SOURCE_CHANGED'].includes(error.code) ? error.message : 'capability preparation failed; inspect the selected source and host availability'},
    ...(error.processState ? {process: error.processState} : {})}) + '\n'); process.exitCode = 1;
});
module.exports = {helperPath: __filename, inventory, prepare, prepareBatch, reviewedSkillItem, boundResult, launcher, invocationPolicy, requiresExplicitInvocation,
  selectionOrigins, requestMentionsSkill, queryPhrases, semanticOffset, MAX_REVIEWED_SKILLS};
