'use strict';

// Durable scope recorder for runtime/carrier-handoff.cjs.
//
// Opening this module is always explicit. It owns only a caller-selected new
// database file or an existing database carrying this exact identity/schema.
// Read-only opens perform no writes to the main database file or protocol state;
// SQLite may still create or read WAL/SHM sidecar files when inspecting WAL databases.
// It arbitrates cooperating writers; it is not an OS lock, authentication,
// transfer authorization, native-effect replay, or proof of task completion.

const crypto = require('node:crypto');
const fs = require('node:fs');
const pathModule = require('node:path');
const {isDeepStrictEqual} = require('node:util');

const MODULE_ID = 'yiyuan-accord/carrier-recorder';
const SCHEMA_VERSION = '2';
const DEFAULT_BUSY_TIMEOUT_MS = 5000;
const MAX_BUSY_TIMEOUT_MS = 30000;
const MAX_REF = 4096;
const MAX_STATE_BYTES = 16 * 1024 * 1024;
const SOURCE_OWNED_SETTLED_PHASES = new Set([
  'failed-source-reconciled',
  'external-source-retained',
]);
const VALID_SETTLED_PROVENANCE = new Set([
  'ordered',
  'legacy-v1-single',
  'legacy-v1-same-owner-unordered',
  'legacy-v1-ambiguous',
]);

const EXPECTED_COLUMNS_BY_VERSION = Object.freeze({
  '1': Object.freeze({
    metadata: [
      ['key', 'TEXT', 1, 1],
      ['value', 'TEXT', 1, 0],
    ],
    scopes: [
      ['scope_ref', 'TEXT', 1, 1],
      ['writer_thread_id', 'TEXT', 1, 0],
      ['active_transfer_id', 'TEXT', 0, 0],
      ['fence_token', 'TEXT', 1, 0],
    ],
    transfers: [
      ['transfer_id', 'TEXT', 1, 1],
      ['scope_ref', 'TEXT', 1, 0],
      ['plan_digest', 'TEXT', 1, 0],
      ['revision', 'INTEGER', 1, 0],
      ['state_json', 'TEXT', 1, 0],
      ['settled', 'INTEGER', 1, 0],
    ],
  }),
  '2': Object.freeze({
    metadata: [
      ['key', 'TEXT', 1, 1],
      ['value', 'TEXT', 1, 0],
    ],
    reserved_outputs: [
      ['output_key', 'TEXT', 1, 1],
      ['scope_ref', 'TEXT', 1, 0],
      ['transfer_id', 'TEXT', 1, 0],
      ['output_path', 'TEXT', 1, 0],
    ],
    settled_outputs: [
      ['output_key', 'TEXT', 1, 1],
      ['scope_ref', 'TEXT', 0, 0],
      ['transfer_id', 'TEXT', 0, 0],
      ['writer_thread_id', 'TEXT', 0, 0],
      ['output_path', 'TEXT', 1, 0],
      ['record_seq', 'INTEGER', 1, 0],
      ['provenance', 'TEXT', 1, 0],
    ],
    scopes: [
      ['scope_ref', 'TEXT', 1, 1],
      ['writer_thread_id', 'TEXT', 1, 0],
      ['active_transfer_id', 'TEXT', 0, 0],
      ['fence_token', 'TEXT', 1, 0],
      ['last_transfer_id', 'TEXT', 0, 0],
      ['last_record_seq', 'INTEGER', 1, 0],
    ],
    transfers: [
      ['transfer_id', 'TEXT', 1, 1],
      ['scope_ref', 'TEXT', 1, 0],
      ['plan_digest', 'TEXT', 1, 0],
      ['revision', 'INTEGER', 1, 0],
      ['state_json', 'TEXT', 1, 0],
      ['settled', 'INTEGER', 1, 0],
      ['record_seq', 'INTEGER', 0, 0],
    ],
  }),
});

const EXPECTED_INDEXES_BY_VERSION = Object.freeze({
  '1': Object.freeze([]),
  '2': Object.freeze([
    'idx_reserved_outputs_scope',
    'idx_scopes_active',
    'idx_scopes_seq',
    'idx_scopes_writer',
    'idx_settled_outputs_scope',
    'idx_settled_outputs_writer',
  ]),
});

class CarrierRecorderError extends Error {
  constructor(code, message, options = {}) {
    super(message, options.cause ? {cause: options.cause} : undefined);
    this.name = 'CarrierRecorderError';
    this.code = code;
  }
}

function reject(code, message, options) {
  throw new CarrierRecorderError(code, message, options);
}

function plainObject(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

function text(value, name) {
  if (typeof value !== 'string' || !value.trim() || value.length > MAX_REF) {
    throw new TypeError(`${name} must be a nonempty bounded string`);
  }
  return value;
}

function safeInteger(value, name) {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new TypeError(`${name} must be a nonnegative safe integer`);
  }
  return value;
}

function safePositiveInteger(value, name) {
  if (!Number.isSafeInteger(value) || value <= 0) {
    throw new TypeError(`${name} must be a positive safe integer`);
  }
  return value;
}

/**
 * 规范化输出文件键，确保不同路径分隔符或相对写法映射到同一键。
 */
function normalizeOutputKey(cwd, relPath) {
  if (typeof relPath !== 'string' || !relPath.trim()) return null;
  if (typeof cwd === 'string' && pathModule.isAbsolute(cwd)) {
    const resolved = pathModule.resolve(cwd, relPath);
    return process.platform === 'win32' ? resolved.toLowerCase() : resolved;
  }
  const normalized = pathModule.posix.normalize(relPath.replace(/\\/g, '/'));
  return process.platform === 'win32' ? normalized.toLowerCase() : normalized;
}

/**
 * 从状态对象提取去重且规范化后的计划输出列表。
 */
function extractNormalizedOutputs(state, fallbackCwd = null) {
  const outputs = state?.plan?.writeScope?.outputs;
  if (!Array.isArray(outputs) || !outputs.length) return [];
  const cwd = typeof state?.plan?.cwd === 'string' && pathModule.isAbsolute(state.plan.cwd)
    ? state.plan.cwd : fallbackCwd;
  const seen = new Set();
  const result = [];
  for (const item of outputs) {
    if (typeof item?.path !== 'string' || !item.path.trim()) continue;
    const key = normalizeOutputKey(cwd, item.path);
    if (!key || seen.has(key)) continue;
    seen.add(key);
    result.push({key, path: item.path});
  }
  return result;
}

// An idle history does not resolve a queue notice on a previous
// connection. Preserve the reservation until its own review succeeds.
function receiverReviewRequired(state) {
  return Boolean(state.receiverInterruption) ||
    ['TARGET_BASIS_CHANGED', 'TARGET_CLOSE_UNVERIFIED'].includes(state.failure?.code) ||
    [state.nativeClosed, state.priorNative?.closure].some(closed =>
      closed && Object.hasOwn(closed, 'receiverCheck') && closed.receiverCheck !== 'unchanged');
}

/**
 * 判断交接状态是否处于源端持写且关联子进程已明确干净退出的可安全接替停机态。
 */
function isCleanSourceHold(state, lease) {
  if (!state || !lease || receiverReviewRequired(state)) return false;
  return externalStopped(state, lease) || (
    state.kind === 'external-source-handoff/v1' &&
    ['held', 'cancelled-held'].includes(state.phase) &&
    externalNaturalClose(state.nativeClosed) &&
    externalStoppedIntake(state, lease)
  );
}

/**
 * 判断该条 external-target-reconciled 记录是否属于尚未发生写权移交的源端只读 intake 停止态。
 */
function isReconciledSourceWithoutTransfer(state) {
  if (!state || state.phase !== 'external-target-reconciled' || state.writer !== 'source') return false;
  if (state.reconciliation?.originalWriter === 'source') return true;
  if (state.reconciliation?.originalWriter === 'target') return false;
  return state.reconciliation?.originalSourceRecovery === 'retained' &&
    !state.verification?.commit &&
    !state.stoppedTurn &&
    !state.firstContinuation &&
    !state.postReleaseTurn &&
    !state.release &&
    ['intake-complete', 'awaiting-intake-review', 'write-policy-transition'].includes(state.failure?.priorPhase);
}

/**
 * 判断已结算记录当前是否仍实际占用输出写权。
 */
function retainsSettledOutputReservation(state) {
  if (!state || SOURCE_OWNED_SETTLED_PHASES.has(state.phase) || isReconciledSourceWithoutTransfer(state)) {
    return false;
  }
  return true;
}

function cloneData(value, seen = new Set()) {
  if (value === null || typeof value === 'string' || typeof value === 'boolean') return value;
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) throw new TypeError('state contains a non-finite number');
    return value;
  }
  if (typeof value !== 'object') throw new TypeError('state contains a non-data value');
  if (seen.has(value)) throw new TypeError('state contains a cycle');
  seen.add(value);
  let result;
  if (Array.isArray(value)) {
    result = value.map((item) => cloneData(item, seen));
  } else {
    if (!plainObject(value)) throw new TypeError('state contains a non-plain object');
    result = {};
    for (const [key, item] of Object.entries(value)) {
      if (item === undefined) throw new TypeError(`state.${key} is undefined`);
      Object.defineProperty(result, key, {
        value: cloneData(item, seen), enumerable: true, writable: true, configurable: true,
      });
    }
  }
  seen.delete(value);
  return result;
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

function stateText(value) {
  if (!plainObject(value)) throw new TypeError('state must be a plain object');
  const normalized = cloneData(value);
  const encoded = JSON.stringify(normalized);
  if (Buffer.byteLength(encoded, 'utf8') > MAX_STATE_BYTES) {
    throw new TypeError('state exceeds the recorder size limit');
  }
  return {normalized, encoded};
}

function parseState(encoded) {
  try {
    const value = JSON.parse(encoded);
    if (!plainObject(value)) throw new TypeError('recorded state is not an object');
    return immutable(value);
  } catch (cause) {
    reject('CORRUPT_RECORD', 'recorded state is invalid JSON data', {cause});
  }
}

function exactLease(value, name = 'expectedLease') {
  if (!plainObject(value)) throw new TypeError(`${name} must be an object`);
  const keys = Object.keys(value).sort();
  const expected = ['scopeRef', 'token', 'transferId', 'writerThreadId'].sort();
  if (keys.length !== expected.length || keys.some((key, index) => key !== expected[index])) {
    throw new TypeError(`${name} has unsupported fields`);
  }
  return immutable({
    scopeRef: text(value.scopeRef, `${name}.scopeRef`),
    transferId: text(value.transferId, `${name}.transferId`),
    token: text(value.token, `${name}.token`),
    writerThreadId: text(value.writerThreadId, `${name}.writerThreadId`),
  });
}

function token() {
  return crypto.randomBytes(32).toString('hex');
}

function rotatedToken(previous) {
  let next = token();
  while (next === previous) next = token();
  return next;
}

function inactiveScopeSnapshot(value, scopeRef) {
  if (!plainObject(value)) throw new TypeError('expectedScope must be an object');
  const keys = Object.keys(value).sort();
  const expected = ['activeTransferId', 'scopeRef', 'token', 'writerThreadId'].sort();
  if (keys.length !== expected.length || keys.some((key, index) => key !== expected[index])) {
    throw new TypeError('expectedScope has unsupported fields');
  }
  const snapshot = immutable({
    scopeRef: text(value.scopeRef, 'expectedScope.scopeRef'),
    writerThreadId: text(value.writerThreadId, 'expectedScope.writerThreadId'),
    activeTransferId: value.activeTransferId,
    token: text(value.token, 'expectedScope.token'),
  });
  if (snapshot.scopeRef !== scopeRef) throw new TypeError('expectedScope scope differs');
  if (snapshot.activeTransferId !== null) {
    throw new TypeError('expectedScope must describe an inactive scope');
  }
  return snapshot;
}

function loadDatabaseSync() {
  try {
    const {DatabaseSync} = require('node:sqlite');
    if (typeof DatabaseSync !== 'function') throw new TypeError('DatabaseSync export is absent');
    return DatabaseSync;
  } catch (cause) {
    reject('SQLITE_UNAVAILABLE', 'Node built-in node:sqlite DatabaseSync is unavailable', {cause});
  }
}

function statOrdinary(databasePath, missingAllowed) {
  let stat;
  try {
    stat = fs.lstatSync(databasePath);
  } catch (error) {
    if (error && error.code === 'ENOENT' && missingAllowed) return null;
    if (error && error.code === 'ENOENT') reject('DATABASE_MISSING', 'recorder database does not exist');
    throw error;
  }
  if (!stat.isFile() || stat.isSymbolicLink()) {
    reject('DATABASE_PATH_UNSAFE', 'recorder path must identify an ordinary file');
  }
  if (stat.nlink !== 1) {
    reject('DATABASE_PATH_UNSAFE', 'recorder database must not be hard-linked');
  }
  return stat;
}

function validatePath(databasePath, create) {
  if (typeof databasePath !== 'string' || !pathModule.isAbsolute(databasePath) ||
      databasePath.includes('\0')) {
    throw new TypeError('path must be an absolute ordinary file path');
  }
  const parent = pathModule.dirname(databasePath);
  const parentStat = fs.lstatSync(parent);
  if (!parentStat.isDirectory() || parentStat.isSymbolicLink()) {
    reject('DATABASE_PATH_UNSAFE', 'recorder parent must be an ordinary directory');
  }
  if (create) {
    if (statOrdinary(databasePath, true)) {
      reject('DATABASE_EXISTS', 'create requires a new recorder database path');
    }
  } else {
    statOrdinary(databasePath, false);
  }
  return databasePath;
}

function columnsMatch(database, table, expectedColumns) {
  const rows = database.prepare(`PRAGMA table_info(${table})`).all();
  const expected = expectedColumns[table];
  return rows.length === expected.length && rows.every((row, index) =>
    row.name === expected[index][0] && String(row.type).toUpperCase() === expected[index][1] &&
    row.notnull === expected[index][2] && row.pk === expected[index][3]);
}

function assertIdentityAndSchema(database) {
  let objects;
  try {
    objects = database.prepare(
      "SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name",
    ).all();
  } catch (cause) {
    reject('DATABASE_INVALID', 'recorder database is not a readable SQLite database', {cause});
  }
  if (objects.some((row) => row.type !== 'table' && row.type !== 'index')) {
    reject('SCHEMA_UNKNOWN', 'recorder database has an unknown schema');
  }
  const tableSet = objects.filter((row) => row.type === 'table').map((row) => row.name).sort().join(',');
  const indexSet = objects.filter((row) => row.type === 'index').map((row) => row.name).sort().join(',');
  let matchedVersion = null;
  for (const version of ['1', '2']) {
    if (tableSet === Object.keys(EXPECTED_COLUMNS_BY_VERSION[version]).sort().join(',')) {
      matchedVersion = version;
      break;
    }
  }
  if (!matchedVersion) {
    reject('SCHEMA_UNKNOWN', 'recorder database has an unknown schema');
  }
  const expectedIndexes = EXPECTED_INDEXES_BY_VERSION[matchedVersion].slice().sort().join(',');
  if (indexSet !== expectedIndexes) {
    reject('SCHEMA_UNKNOWN', 'recorder database index shape differs');
  }
  const expectedColumns = EXPECTED_COLUMNS_BY_VERSION[matchedVersion];
  for (const table of Object.keys(expectedColumns)) {
    if (!columnsMatch(database, table, expectedColumns)) reject('SCHEMA_UNKNOWN', 'recorder schema shape differs');
  }
  const metadata = database.prepare('SELECT key, value FROM metadata ORDER BY key').all();
  if (metadata.length !== 2 || metadata[0]?.key !== 'module_id' || metadata[0]?.value !== MODULE_ID ||
      metadata[1]?.key !== 'schema_version' || metadata[1]?.value !== matchedVersion) {
    reject('SCHEMA_UNKNOWN', 'recorder database identity or version differs');
  }
  const schemaVersion = matchedVersion;
  const check = database.prepare('PRAGMA quick_check(1)').get();
  if (!check || check.quick_check !== 'ok') reject('DATABASE_INVALID', 'recorder database failed quick_check');
  return schemaVersion;
}

function assertStoredRows(database, schemaVersion, parseStates = true) {
  const isV2 = schemaVersion === '2';
  if (isV2 && !parseStates) {
    // 只读打开 v2 库时在 SQL 内完成结构、外键与在途记录校验，避免反序列化全量历史 settled JSON。
    const badScope = database.prepare(
      `SELECT 1 FROM scopes WHERE typeof(scope_ref) != 'text' OR trim(scope_ref) = '' OR length(scope_ref) > ${MAX_REF} ` +
      `OR typeof(writer_thread_id) != 'text' OR trim(writer_thread_id) = '' OR length(writer_thread_id) > ${MAX_REF} ` +
      `OR typeof(fence_token) != 'text' OR trim(fence_token) = '' OR length(fence_token) > ${MAX_REF} ` +
      'OR typeof(last_record_seq) != \'integer\' OR last_record_seq < 0 LIMIT 1',
    ).get();
    if (badScope) reject('CORRUPT_RECORD', 'stored scope metadata is invalid');

    const badActiveScope = database.prepare(
      `SELECT 1 FROM scopes s WHERE s.active_transfer_id IS NOT NULL AND (` +
      `typeof(s.active_transfer_id) != 'text' OR trim(s.active_transfer_id) = '' OR length(s.active_transfer_id) > ${MAX_REF} ` +
      'OR s.last_transfer_id IS NOT s.active_transfer_id OR NOT EXISTS (' +
      'SELECT 1 FROM transfers t WHERE t.transfer_id = s.active_transfer_id AND t.scope_ref = s.scope_ref AND t.settled = 0)) LIMIT 1',
    ).get();
    if (badActiveScope) reject('CORRUPT_RECORD', 'scope active transfer is inconsistent');

    const badLastScope = database.prepare(
      `SELECT 1 FROM scopes s WHERE s.last_transfer_id IS NOT NULL AND (` +
      `typeof(s.last_transfer_id) != 'text' OR trim(s.last_transfer_id) = '' OR length(s.last_transfer_id) > ${MAX_REF} ` +
      'OR NOT EXISTS (SELECT 1 FROM transfers t WHERE t.transfer_id = s.last_transfer_id AND t.scope_ref = s.scope_ref)) LIMIT 1',
    ).get();
    if (badLastScope) reject('CORRUPT_RECORD', 'scope last transfer is inconsistent');

    const badTransfer = database.prepare(
      `SELECT 1 FROM transfers t WHERE typeof(t.transfer_id) != 'text' OR trim(t.transfer_id) = '' OR length(t.transfer_id) > ${MAX_REF} ` +
      `OR typeof(t.scope_ref) != 'text' OR trim(t.scope_ref) = '' OR length(t.scope_ref) > ${MAX_REF} ` +
      `OR typeof(t.plan_digest) != 'text' OR trim(t.plan_digest) = '' OR length(t.plan_digest) > ${MAX_REF} ` +
      "OR typeof(t.revision) != 'integer' OR t.revision < 0 OR t.settled NOT IN (0, 1) " +
      "OR (t.record_seq IS NOT NULL AND (typeof(t.record_seq) != 'integer' OR t.record_seq <= 0)) OR typeof(t.state_json) != 'text' " +
      'OR NOT EXISTS (SELECT 1 FROM scopes s WHERE s.scope_ref = t.scope_ref) ' +
      'OR (t.settled = 0 AND NOT EXISTS (SELECT 1 FROM scopes s WHERE s.scope_ref = t.scope_ref AND s.active_transfer_id = t.transfer_id)) LIMIT 1',
    ).get();
    if (badTransfer) reject('CORRUPT_RECORD', 'stored transfer record is inconsistent');

    const dupSeq = database.prepare(
      'SELECT 1 FROM transfers WHERE record_seq IS NOT NULL GROUP BY record_seq HAVING COUNT(*) > 1 LIMIT 1',
    ).get();
    if (dupSeq) reject('CORRUPT_RECORD', 'duplicate transfer record_seq');

    const activeRows = database.prepare(
      'SELECT s.scope_ref, s.writer_thread_id, t.transfer_id, t.plan_digest, t.state_json ' +
      'FROM scopes s JOIN transfers t ON t.transfer_id = s.active_transfer_id WHERE s.active_transfer_id IS NOT NULL',
    ).all();
    for (const row of activeRows) {
      const state = parseState(row.state_json);
      if (state.transferId !== row.transfer_id || state.scopeRef !== row.scope_ref ||
          state.planDigest !== row.plan_digest || state.writerThreadId !== row.writer_thread_id) {
        reject('CORRUPT_RECORD', 'active transfer identity is inconsistent');
      }
    }

    const badReserved = database.prepare(
      `SELECT 1 FROM reserved_outputs r WHERE typeof(r.output_key) != 'text' OR trim(r.output_key) = '' OR length(r.output_key) > ${MAX_REF} ` +
      `OR typeof(r.scope_ref) != 'text' OR trim(r.scope_ref) = '' OR length(r.scope_ref) > ${MAX_REF} ` +
      `OR typeof(r.transfer_id) != 'text' OR trim(r.transfer_id) = '' OR length(r.transfer_id) > ${MAX_REF} ` +
      `OR typeof(r.output_path) != 'text' OR trim(r.output_path) = '' OR length(r.output_path) > ${MAX_REF} ` +
      'OR NOT EXISTS (SELECT 1 FROM scopes s JOIN transfers t ON t.transfer_id = s.active_transfer_id ' +
      'WHERE s.scope_ref = r.scope_ref AND s.active_transfer_id = r.transfer_id AND t.scope_ref = r.scope_ref AND t.settled = 0) LIMIT 1',
    ).get();
    if (badReserved) reject('CORRUPT_RECORD', 'reserved output reference is inconsistent');

    const badSettled = database.prepare(
      `SELECT 1 FROM settled_outputs o WHERE typeof(o.output_key) != 'text' OR trim(o.output_key) = '' OR length(o.output_key) > ${MAX_REF} ` +
      `OR typeof(o.output_path) != 'text' OR trim(o.output_path) = '' OR length(o.output_path) > ${MAX_REF} ` +
      "OR typeof(o.record_seq) != 'integer' OR o.record_seq < 0 " +
      "OR o.provenance NOT IN ('ordered', 'legacy-v1-single', 'legacy-v1-same-owner-unordered', 'legacy-v1-ambiguous') " +
      "OR (o.provenance IN ('ordered', 'legacy-v1-single') AND (" +
      `typeof(o.scope_ref) != 'text' OR trim(o.scope_ref) = '' OR length(o.scope_ref) > ${MAX_REF} ` +
      `OR typeof(o.transfer_id) != 'text' OR trim(o.transfer_id) = '' OR length(o.transfer_id) > ${MAX_REF} ` +
      `OR typeof(o.writer_thread_id) != 'text' OR trim(o.writer_thread_id) = '' OR length(o.writer_thread_id) > ${MAX_REF} ` +
      "OR (o.provenance = 'ordered' AND o.record_seq <= 0) " +
      "OR (o.provenance = 'legacy-v1-single' AND o.record_seq != 0) " +
      'OR NOT EXISTS (SELECT 1 FROM scopes s JOIN transfers t ON t.scope_ref = s.scope_ref WHERE s.scope_ref = o.scope_ref AND t.transfer_id = o.transfer_id AND t.settled = 1))) ' +
      "OR (o.provenance = 'legacy-v1-same-owner-unordered' AND (" +
      'o.transfer_id IS NOT NULL OR o.record_seq != 0 ' +
      `OR typeof(o.writer_thread_id) != 'text' OR trim(o.writer_thread_id) = '' OR length(o.writer_thread_id) > ${MAX_REF} ` +
      `OR (o.scope_ref IS NOT NULL AND (typeof(o.scope_ref) != 'text' OR trim(o.scope_ref) = '' OR length(o.scope_ref) > ${MAX_REF} ` +
      'OR NOT EXISTS (SELECT 1 FROM scopes s WHERE s.scope_ref = o.scope_ref))))) ' +
      "OR (o.provenance = 'legacy-v1-ambiguous' AND (" +
      'o.transfer_id IS NOT NULL OR o.writer_thread_id IS NOT NULL OR o.record_seq != 0 ' +
      `OR (o.scope_ref IS NOT NULL AND (typeof(o.scope_ref) != 'text' OR trim(o.scope_ref) = '' OR length(o.scope_ref) > ${MAX_REF} ` +
      'OR NOT EXISTS (SELECT 1 FROM scopes s WHERE s.scope_ref = o.scope_ref))))) LIMIT 1',
    ).get();
    if (badSettled) reject('CORRUPT_RECORD', 'settled output reference is inconsistent');
    return;
  }

  const scopes = database.prepare(
    isV2
      ? 'SELECT scope_ref, writer_thread_id, active_transfer_id, fence_token, last_transfer_id, last_record_seq FROM scopes'
      : 'SELECT scope_ref, writer_thread_id, active_transfer_id, fence_token FROM scopes',
  ).all();
  const transfers = database.prepare(
    isV2
      ? 'SELECT transfer_id, scope_ref, plan_digest, revision, state_json, settled, record_seq FROM transfers'
      : 'SELECT transfer_id, scope_ref, plan_digest, revision, state_json, settled FROM transfers',
  ).all();
  const byTransfer = new Map(transfers.map((row) => [row.transfer_id, row]));
  const byScope = new Map(scopes.map((row) => [row.scope_ref, row]));
  for (const scope of scopes) {
    text(scope.scope_ref, 'stored scope');
    text(scope.writer_thread_id, 'stored writer');
    text(scope.fence_token, 'stored fence token');
    if (isV2) safeInteger(scope.last_record_seq, 'stored last_record_seq');
    if (scope.active_transfer_id !== null) {
      text(scope.active_transfer_id, 'stored active transfer');
      const active = byTransfer.get(scope.active_transfer_id);
      if (!active || active.scope_ref !== scope.scope_ref || active.settled !== 0) {
        reject('CORRUPT_RECORD', 'scope active transfer is inconsistent');
      }
      const state = parseState(active.state_json);
      if (state.writerThreadId !== scope.writer_thread_id) {
        reject('CORRUPT_RECORD', 'scope writer differs from its active record');
      }
    }
    if (isV2 && scope.active_transfer_id !== null && scope.last_transfer_id !== scope.active_transfer_id) {
      reject('CORRUPT_RECORD', 'scope last transfer differs from active transfer');
    }
    if (isV2 && scope.last_transfer_id !== null) {
      text(scope.last_transfer_id, 'stored last transfer');
      const last = byTransfer.get(scope.last_transfer_id);
      if (!last || last.scope_ref !== scope.scope_ref) {
        reject('CORRUPT_RECORD', 'scope last transfer is inconsistent');
      }
      if (scope.active_transfer_id !== null && scope.last_transfer_id !== scope.active_transfer_id) {
        reject('CORRUPT_RECORD', 'scope last transfer differs from active transfer');
      }
    }
  }
  const seenSeq = new Set();
  for (const transfer of transfers) {
    text(transfer.transfer_id, 'stored transfer');
    text(transfer.scope_ref, 'stored transfer scope');
    text(transfer.plan_digest, 'stored plan digest');
    safeInteger(transfer.revision, 'stored revision');
    if (isV2 && transfer.record_seq !== null) {
      safePositiveInteger(transfer.record_seq, 'stored record_seq');
      if (seenSeq.has(transfer.record_seq)) reject('CORRUPT_RECORD', 'duplicate transfer record_seq');
      seenSeq.add(transfer.record_seq);
    }
    if (transfer.settled !== 0 && transfer.settled !== 1) {
      reject('CORRUPT_RECORD', 'stored settlement flag is invalid');
    }
    const scope = byScope.get(transfer.scope_ref);
    const state = parseState(transfer.state_json);
    if (!scope || state.transferId !== transfer.transfer_id || state.scopeRef !== transfer.scope_ref ||
        state.planDigest !== transfer.plan_digest) {
      reject('CORRUPT_RECORD', 'stored transfer identity is inconsistent');
    }
    if (transfer.settled === 0 && scope.active_transfer_id !== transfer.transfer_id) {
      reject('CORRUPT_RECORD', 'unsettled transfer is not active');
    }
  }
  if (isV2) {
    const reservations = database.prepare(
      'SELECT output_key, scope_ref, transfer_id, output_path FROM reserved_outputs',
    ).all();
    for (const row of reservations) {
      text(row.output_key, 'stored reserved output_key');
      text(row.scope_ref, 'stored reserved scope_ref');
      text(row.transfer_id, 'stored reserved transfer_id');
      text(row.output_path, 'stored reserved output_path');
      const scope = byScope.get(row.scope_ref);
      const transfer = byTransfer.get(row.transfer_id);
      if (!scope || !transfer || transfer.scope_ref !== row.scope_ref ||
          transfer.settled !== 0 || scope.active_transfer_id !== row.transfer_id) {
        reject('CORRUPT_RECORD', 'reserved output reference is inconsistent');
      }
    }
    const settledRows = database.prepare(
      'SELECT output_key, scope_ref, transfer_id, writer_thread_id, output_path, record_seq, provenance FROM settled_outputs',
    ).all();
    for (const row of settledRows) {
      text(row.output_key, 'stored settled output_key');
      text(row.output_path, 'stored settled output_path');
      safeInteger(row.record_seq, 'stored settled record_seq');
      if (typeof row.provenance !== 'string' || !VALID_SETTLED_PROVENANCE.has(row.provenance)) {
        reject('CORRUPT_RECORD', 'settled output provenance is invalid');
      }
      const scope = row.scope_ref === null ? null : byScope.get(text(row.scope_ref, 'stored settled scope_ref'));
      if (row.scope_ref !== null && !scope) {
        reject('CORRUPT_RECORD', 'settled output scope reference is inconsistent');
      }
      if (row.provenance === 'ordered' || row.provenance === 'legacy-v1-single') {
        text(row.scope_ref, 'stored settled scope_ref');
        text(row.transfer_id, 'stored settled transfer_id');
        text(row.writer_thread_id, 'stored settled writer_thread_id');
        if (row.provenance === 'ordered') safePositiveInteger(row.record_seq, 'stored settled record_seq');
        else if (row.record_seq !== 0) reject('CORRUPT_RECORD', 'legacy single settled output must use record_seq 0');
        const transfer = byTransfer.get(row.transfer_id);
        if (!scope || !transfer || transfer.scope_ref !== row.scope_ref || transfer.settled !== 1) {
          reject('CORRUPT_RECORD', 'settled output reference is inconsistent');
        }
      } else if (row.provenance === 'legacy-v1-same-owner-unordered') {
        text(row.writer_thread_id, 'stored settled writer_thread_id');
        if (row.transfer_id !== null || row.record_seq !== 0) {
          reject('CORRUPT_RECORD', 'legacy unordered settled output metadata is inconsistent');
        }
      } else if (row.writer_thread_id !== null || row.transfer_id !== null || row.record_seq !== 0) {
        reject('CORRUPT_RECORD', 'legacy ambiguous settled output metadata is inconsistent');
      }
    }
  }
}

function createSchema(database) {
  database.exec('PRAGMA journal_mode=WAL');
  database.exec('PRAGMA synchronous=FULL');
  database.exec('PRAGMA foreign_keys=ON');
  database.exec('BEGIN EXCLUSIVE');
  try {
    database.exec(`
      CREATE TABLE metadata (
        key TEXT PRIMARY KEY NOT NULL,
        value TEXT NOT NULL
      ) WITHOUT ROWID;
      CREATE TABLE reserved_outputs (
        output_key TEXT PRIMARY KEY NOT NULL,
        scope_ref TEXT NOT NULL,
        transfer_id TEXT NOT NULL,
        output_path TEXT NOT NULL
      ) WITHOUT ROWID;
      CREATE TABLE settled_outputs (
        output_key TEXT PRIMARY KEY NOT NULL,
        scope_ref TEXT,
        transfer_id TEXT,
        writer_thread_id TEXT,
        output_path TEXT NOT NULL,
        record_seq INTEGER NOT NULL CHECK(record_seq >= 0),
        provenance TEXT NOT NULL CHECK(provenance IN ('ordered', 'legacy-v1-single', 'legacy-v1-same-owner-unordered', 'legacy-v1-ambiguous'))
      ) WITHOUT ROWID;
      CREATE TABLE scopes (
        scope_ref TEXT PRIMARY KEY NOT NULL,
        writer_thread_id TEXT NOT NULL,
        active_transfer_id TEXT,
        fence_token TEXT NOT NULL,
        last_transfer_id TEXT,
        last_record_seq INTEGER NOT NULL DEFAULT 0 CHECK(last_record_seq >= 0)
      ) WITHOUT ROWID;
      CREATE TABLE transfers (
        transfer_id TEXT PRIMARY KEY NOT NULL,
        scope_ref TEXT NOT NULL,
        plan_digest TEXT NOT NULL,
        revision INTEGER NOT NULL CHECK(revision >= 0),
        state_json TEXT NOT NULL,
        settled INTEGER NOT NULL CHECK(settled IN (0, 1)),
        record_seq INTEGER CHECK(record_seq IS NULL OR record_seq > 0)
      ) WITHOUT ROWID;
      CREATE INDEX idx_scopes_writer ON scopes(writer_thread_id);
      CREATE INDEX idx_scopes_active ON scopes(active_transfer_id) WHERE active_transfer_id IS NOT NULL;
      CREATE INDEX idx_scopes_seq ON scopes(last_record_seq DESC, scope_ref ASC);
      CREATE INDEX idx_reserved_outputs_scope ON reserved_outputs(scope_ref);
      CREATE INDEX idx_settled_outputs_scope ON settled_outputs(scope_ref);
      CREATE INDEX idx_settled_outputs_writer ON settled_outputs(writer_thread_id);
    `);
    const insert = database.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)');
    insert.run('module_id', MODULE_ID);
    insert.run('schema_version', SCHEMA_VERSION);
    database.exec('COMMIT');
  } catch (cause) {
    try { database.exec('ROLLBACK'); } catch (_) {}
    throw cause;
  }
}

function transaction(database, mode, callback) {
  database.exec(`BEGIN ${mode}`);
  try {
    const result = callback();
    database.exec('COMMIT');
    return result;
  } catch (cause) {
    try { database.exec('ROLLBACK'); } catch (_) {}
    throw cause;
  }
}

function validateDatabase(database, parseStates = true) {
  return transaction(database, 'DEFERRED', () => {
    try {
      const schemaVersion = assertIdentityAndSchema(database);
      assertStoredRows(database, schemaVersion, parseStates);
      return schemaVersion;
    } catch (cause) {
      if (cause instanceof CarrierRecorderError) throw cause;
      reject('CORRUPT_RECORD', 'recorder database contains invalid stored data', {cause});
    }
  });
}

function scopeView(row) {
  return immutable({
    scopeRef: row.scope_ref,
    writerThreadId: row.writer_thread_id,
    activeTransferId: row.active_transfer_id,
    token: row.fence_token,
  });
}

function leaseView(scope) {
  return immutable({
    scopeRef: scope.scope_ref,
    transferId: scope.active_transfer_id,
    token: scope.fence_token,
    writerThreadId: scope.writer_thread_id,
  });
}

// Older controllers saved the successful first reply before rechecking
// the source. The interrupted call is reviewable, never a clean hold.
function interruptedCreation(state, lease) {
  const {pendingEffect: pending, lastNativeReceipt: receipt, plan, connection, failure} = state;
  const ref = pending?.requestRef, reply = receipt?.response, id = reply?.thread?.id;
  if (!pending || state.target !== null || failure?.priorPhase !== 'prepared' ||
      state.scopeRef !== lease.scopeRef || plan?.transferId !== state.transferId ||
      plan?.scopeRef !== state.scopeRef ||
      ![id, ref?.connectionId, ref?.hostVersion, ref?.requestId, plan?.cwd, plan?.model, failure.code]
        .every(value => typeof value === 'string' && value.trim()) ||
      id === state.source?.threadId || reply.thread.ephemeral !== false ||
      reply.thread.turns?.length || reply.thread.status?.type === 'active' ||
      !pathModule.isAbsolute(plan.cwd) || typeof reply.cwd !== 'string' || !pathModule.isAbsolute(reply.cwd) ||
      normalizeOutputKey(plan.cwd, '.') !== normalizeOutputKey(reply.cwd, '.') ||
      reply.sandbox?.type !== 'readOnly' || reply.approvalPolicy !== 'never' ||
      ref.method !== 'thread/start' || ref.connectionId !== connection?.connectionId ||
      ref.hostVersion !== connection?.hostVersion || receipt.method !== 'thread/start' ||
      !isDeepStrictEqual(pending, receipt.request) ||
      !isDeepStrictEqual(pending, {kind: 'native-request', sequence: 1, method: 'thread/start',
        params: {cwd: plan.cwd, model: plan.model, ephemeral: false, sandbox: 'read-only', approvalPolicy: 'never'},
        requestRef: ref})) return null;
  return {threadId: id};
}

function externalStopped(state, lease, reviewedCreation = null) {
  const source = state.source, target = reviewedCreation || state.target;
  return state.kind === 'external-source-handoff/v1' && ['held', 'cancelled-held'].includes(state.phase) &&
    (state.pendingEffect === null || reviewedCreation !== null) && state.turnStarts === 0 && state.writer === 'source' &&
    source?.kind === 'codex-mcp-request-metadata' && source.threadId === source.sessionTreeId &&
    ['threadId', 'sessionTreeId', 'turnId', 'callId'].every(key => typeof source[key] === 'string' && source[key].trim()) &&
    Number.isSafeInteger(state.plan?.deadlineMs) && state.plan.deadlineMs > 0 &&
    state.planDigest === stateDigest({plan: state.plan, source, basis: state.basis}) &&
    state.writerThreadId === source.threadId && lease.writerThreadId === source.threadId &&
    lease.transferId === state.transferId && state.sourceRecovery === 'retained' &&
    !state.intake && !state.firstContinuation && !state.postReleaseTurn && !state.release &&
    ['prepared', 'target-created'].includes(state.failure?.priorPhase) &&
    externalNaturalClose(state.nativeClosed) &&
    (target === null && state.lastNativeReceipt == null || target?.threadId &&
      state.lastNativeReceipt?.method === 'thread/start' &&
      state.lastNativeReceipt.request?.method === 'thread/start' &&
      state.lastNativeReceipt.request.requestRef?.method === 'thread/start' &&
      state.lastNativeReceipt.response?.thread?.id === target.threadId &&
      state.lastNativeReceipt.response.thread.ephemeral === false &&
      state.lastNativeReceipt.request?.requestRef?.connectionId === state.connection?.connectionId);
}
const stateDigest = value => crypto.createHash('sha256').update(JSON.stringify(value)).digest('hex');

function externalNaturalClose(closed) {
  return closed?.closed === true && closed.primaryProcessClosed === true && closed.exitObserved === true &&
    closed.closeObserved === true && closed.exitCode === 0 && closed.forced === false && closed.signal === null &&
    Number.isSafeInteger(closed.pid) && closed.pid > 0 && closed.recoveryRequired === false && closed.terminationAttempt === null;
}

function verifiedIntakeTurns(state) {
  const intake = state.intake, rows = state.intakeSupplements ?? [];
  if (!state.target?.threadId || !intake || intake.threadId !== state.target.threadId || intake.terminal !== 'completed' ||
      typeof intake.turnId !== 'string' || !intake.turnId.trim() || !Array.isArray(rows) || rows.length > 4) return null;
  const cold = intake.coldBinding;
  let previous = cold?.receipt;
  const turns = [intake], seen = new Set([intake.turnId]);
  for (const row of rows) {
    const binding = row?.supplementBinding, receipt = binding?.receipt;
    if (cold?.kind !== 'external-target-cold-intake/v1' || !previous?.requestRef || !binding || !receipt ||
        binding.sequence !== turns.length || binding.scopeRef !== state.scopeRef || binding.intakeBindingSha256 !== stateDigest(cold) ||
        !isDeepStrictEqual(binding.previousReceipt, previous) || typeof binding.sourceRef !== 'string' || !binding.sourceRef.trim() ||
        !/^[a-f0-9]{64}$/.test(binding.inputSha256) || !/^[a-f0-9]{64}$/.test(receipt.inputSha256) ||
        row.threadId !== state.target.threadId || row.terminal !== 'completed' || receipt.threadId !== row.threadId ||
        typeof row.turnId !== 'string' || !row.turnId.trim() || receipt.turnId !== row.turnId || seen.has(row.turnId) ||
        typeof receipt.itemId !== 'string' || !receipt.itemId.trim() || receipt.requestRef?.method !== 'turn/start' ||
        receipt.requestRef.connectionId !== previous.requestRef.connectionId || receipt.requestRef.hostVersion !== previous.requestRef.hostVersion ||
        !Array.isArray(row.events)) return null;
    const inputs = row.events.filter(event => event?.itemType === 'userMessage');
    if (inputs.length !== 1 || inputs[0].method !== 'item/completed' || inputs[0].threadId !== receipt.threadId ||
        inputs[0].turnId !== receipt.turnId || inputs[0].itemId !== receipt.itemId || inputs[0].inputSha256 !== receipt.inputSha256) return null;
    turns.push(row); seen.add(row.turnId); previous = receipt;
  }
  return turns;
}

function externalIntakeReceipt(state, receipt, connection, intake) {
  const request = receipt?.request;
  const observed = intake.supplementBinding?.receipt ?? intake.coldBinding?.receipt;
  return receipt?.method === 'turn/start' && request?.method === 'turn/start' &&
    request.params?.threadId === state.target.threadId &&
    isDeepStrictEqual(request.params.sandboxPolicy, {type: 'readOnly'}) &&
    request.requestRef?.method === 'turn/start' && request.requestRef.connectionId === connection?.connectionId &&
    request.requestRef.hostVersion === connection?.hostVersion &&
    typeof request.requestRef.requestId === 'string' && request.requestRef.requestId.trim() &&
    receipt.response?.turn?.id === intake.turnId &&
    (!observed || isDeepStrictEqual(observed.requestRef, request.requestRef));
}

function workspaceWriteResumeParams(threadId) {
  return {threadId, excludeTurns: true, sandbox: 'workspace-write', approvalPolicy: 'never', config: {
    sandbox_workspace_write: {writable_roots: [], network_access: false,
      exclude_tmpdir_env_var: true, exclude_slash_tmp: true}}};
}

function externalStoppedIntake(state, lease) {
  const intakes = verifiedIntakeTurns(state);
  if (!(state.writer === 'source' && state.writerThreadId === state.source.threadId &&
    lease.writerThreadId === state.source.threadId && state.sourceRecovery === 'retained' &&
    intakes && state.turnStarts === intakes.length && state.pendingEffect === null && !state.stoppedTurn && !state.firstContinuation &&
    !state.postReleaseTurn && !state.release && !state.verification?.commit)) return false;
  const intake = intakes.at(-1);
  if (['intake-complete', 'awaiting-intake-review'].includes(state.failure?.priorPhase)) {
    return externalIntakeReceipt(state, state.lastNativeReceipt, state.connection, intake);
  }
  const prior = state.priorNative, receipt = state.lastNativeReceipt, request = receipt?.request;
  if (state.failure?.priorPhase !== 'write-policy-transition' || state.plan?.sandbox !== 'workspace-write' ||
      typeof state.verification?.writePrepare !== 'string' || !state.verification.writePrepare.trim() ||
      !externalNaturalClose(prior?.closure) || typeof prior?.connection?.connectionId !== 'string' ||
      !prior.connection.connectionId.trim() || state.nativeStartFailure ||
      prior.connection.hostVersion !== state.connection?.hostVersion ||
      !externalIntakeReceipt(state, prior.intakeReceipt, prior.connection, intake)) return false;
  // The intake peer can be the only connection if the source stopped
  // between peers. Never infer that gap from a repeated connection ID.
  if (state.replacementStage === 'intake-closed') {
    return isDeepStrictEqual(state.connection, prior.connection) &&
      isDeepStrictEqual(state.nativeClosed, prior.closure) &&
      isDeepStrictEqual(receipt, prior.intakeReceipt) && !Object.hasOwn(state, 'writePolicy');
  }
  // Records predating the stage marker required two distinct peers.
  if ((Object.hasOwn(state, 'replacementStage') && state.replacementStage !== 'connected') ||
      prior.connection.connectionId === state.connection?.connectionId) return false;
  if (isDeepStrictEqual(receipt, prior.intakeReceipt)) return !Object.hasOwn(state, 'writePolicy');
  const expectedResume = workspaceWriteResumeParams(state.target.threadId);
  // Older operations used CLI-style dotted keys. Preserve recovery for their exact recorded request.
  const legacyResume = {...expectedResume, config: Object.fromEntries(
    Object.entries(expectedResume.config.sandbox_workspace_write).map(([key, value]) => ['sandbox_workspace_write.' + key, value]))};
  return receipt?.method === 'thread/resume' && request?.method === 'thread/resume' &&
    (isDeepStrictEqual(request.params, expectedResume) || isDeepStrictEqual(request.params, legacyResume)) &&
    request.requestRef?.method === 'thread/resume' && request.requestRef.connectionId === state.connection?.connectionId &&
    request.requestRef.hostVersion === state.connection?.hostVersion &&
    typeof request.requestRef.requestId === 'string' && request.requestRef.requestId.trim() &&
    receipt.response?.thread?.id === state.target.threadId && receipt.response.thread.ephemeral === false &&
    isDeepStrictEqual(state.writePolicy?.resumeRequest, request.requestRef) &&
    isDeepStrictEqual(state.writePolicy.sandbox, receipt.response.sandbox || null);
}

function externalStoppedTarget(state, lease) {
  const source = state.source, target = state.target, closed = state.nativeClosed, pending = state.pendingEffect;
  return state.kind === 'external-source-handoff/v1' && ['held', 'cancelled-held'].includes(state.phase) &&
    source?.kind === 'codex-mcp-request-metadata' && source.threadId === source.sessionTreeId &&
    ['threadId', 'turnId', 'callId'].every(k => typeof source[k] === 'string' && source[k].trim()) &&
    typeof target?.threadId === 'string' && target.threadId !== source.threadId &&
    (state.writer === 'target' && state.writerThreadId === target.threadId && lease.writerThreadId === target.threadId ||
      externalStoppedIntake(state, lease)) &&
    ['retained', 'controller-owned'].includes(state.sourceRecovery) &&
    typeof state.failure?.code === 'string' && state.failure.code.trim() &&
    ['connectionId', 'hostVersion'].every(k => typeof state.connection?.[k] === 'string' && state.connection[k].trim()) &&
    lease.transferId === state.transferId && state.scopeRef === lease.scopeRef &&
    Number.isSafeInteger(state.turnStarts) && state.turnStarts > 0 &&
    Number.isSafeInteger(state.plan?.deadlineMs) && state.plan.deadlineMs > 0 &&
    state.planDigest === stateDigest({plan: state.plan, source, basis: state.basis}) &&
    externalNaturalClose(closed) &&
    (pending === null || pending?.kind === 'native-turn' && pending.threadId === target.threadId && typeof pending.turnId === 'string' ||
      pending?.kind === 'native-request' && pending.method === 'turn/start' && pending.params?.threadId === target.threadId &&
      pending.requestRef?.connectionId === state.connection?.connectionId && pending.requestRef?.method === 'turn/start' &&
      typeof pending.requestRef?.requestId === 'string');
}

function noteUnverifiedClose(cause, closeError) {
  const code = /^[A-Z][A-Z0-9_]{0,63}$/.test(closeError?.code || '') ? closeError.code : 'RECORDER_CLOSE_FAILED';
  try { Object.defineProperty(cause, 'recorderCleanup', {value: {state: 'close-unverified', code}, configurable: true}); }
  catch (_) { /* Preserve even a non-extensible original exception. */ }
}

function openCarrierRecorder(options) {
  if (!plainObject(options)) throw new TypeError('options must be an object');
  for (const key of Object.keys(options)) {
    if (!['path', 'create', 'readOnly', 'busyTimeoutMs'].includes(key)) {
      throw new TypeError(`unsupported option: ${key}`);
    }
  }
  const create = options.create === true;
  if (Object.hasOwn(options, 'create') && typeof options.create !== 'boolean') {
    throw new TypeError('create must be a boolean');
  }
  const readOnly = options.readOnly === true;
  if ((Object.hasOwn(options, 'readOnly') && typeof options.readOnly !== 'boolean') || (readOnly && create)) {
    throw new TypeError('readOnly must be a boolean and requires an existing recorder');
  }
  const busyTimeoutMs = Object.hasOwn(options, 'busyTimeoutMs') ? options.busyTimeoutMs : DEFAULT_BUSY_TIMEOUT_MS;
  if (!Number.isInteger(busyTimeoutMs) || busyTimeoutMs < 0 || busyTimeoutMs > MAX_BUSY_TIMEOUT_MS) {
    throw new TypeError(`busyTimeoutMs must be an integer from 0 through ${MAX_BUSY_TIMEOUT_MS}`);
  }
  const databasePath = validatePath(options.path, create);
  const DatabaseSync = loadDatabaseSync();
  let database, getScope, getTransfer, schemaVersion, isV2;
  const prepareStatements = (version) => {
    const v2 = version === '2';
    getScope = database.prepare(
      v2
        ? 'SELECT scope_ref, writer_thread_id, active_transfer_id, fence_token, last_transfer_id, last_record_seq FROM scopes WHERE scope_ref = ?'
        : 'SELECT scope_ref, writer_thread_id, active_transfer_id, fence_token FROM scopes WHERE scope_ref = ?',
    );
    getTransfer = database.prepare(
      v2
        ? 'SELECT transfer_id, scope_ref, plan_digest, revision, state_json, settled, record_seq FROM transfers WHERE transfer_id = ?'
        : 'SELECT transfer_id, scope_ref, plan_digest, revision, state_json, settled FROM transfers WHERE transfer_id = ?',
    );
    schemaVersion = version;
    isV2 = v2;
  };
  try {
    if (create) {
      const descriptor = fs.openSync(databasePath, 'wx', 0o600);
      fs.closeSync(descriptor);
      statOrdinary(databasePath, false);
      database = new DatabaseSync(databasePath, {allowExtension: false, timeout: busyTimeoutMs});
      createSchema(database);
      schemaVersion = validateDatabase(database);
    } else {
      let inspection, inspectionFailure;
      try {
        inspection = new DatabaseSync(databasePath, {
          readOnly: true, allowExtension: false, timeout: busyTimeoutMs,
        });
        if (readOnly) {
          schemaVersion = validateDatabase(inspection, false);
          database = inspection;
          inspection = null;
        } else {
          schemaVersion = assertIdentityAndSchema(inspection);
        }
      } catch (cause) { inspectionFailure = cause; throw cause; }
      finally {
        if (inspection) {
          try { inspection.close(); } catch (closeError) {
            noteUnverifiedClose(inspectionFailure || closeError, closeError);
            if (!inspectionFailure) throw closeError;
          }
        }
      }
      if (!readOnly) {
        statOrdinary(databasePath, false);
        database = new DatabaseSync(databasePath, {allowExtension: false, timeout: busyTimeoutMs});
        schemaVersion = validateDatabase(database, true);
        database.exec('PRAGMA synchronous=FULL');
        database.exec(`PRAGMA busy_timeout=${busyTimeoutMs}`);
      }
    }
    prepareStatements(schemaVersion);
  } catch (cause) {
    if (database) {
      try { database.close(); } catch (closeError) { noteUnverifiedClose(cause, closeError); }
    }
    throw cause;
  }

  let closed = false;
  const ensureOpen = () => {
    if (closed) reject('RECORDER_CLOSED', 'carrier recorder is closed');
  };

  /**
   * 仅对无歧义的遗留 v1 数据库在写事务内原子升级到 Schema v2，并确保任意失败均同步回滚状态。
   */
  function upgradeV1ToV2InTransaction() {
    if (isV2) return;
    const {entries, settledByOutput} = readV1State();

    database.exec(`
      CREATE TABLE reserved_outputs (
        output_key TEXT PRIMARY KEY NOT NULL,
        scope_ref TEXT NOT NULL,
        transfer_id TEXT NOT NULL,
        output_path TEXT NOT NULL
      ) WITHOUT ROWID;
      CREATE TABLE settled_outputs (
        output_key TEXT PRIMARY KEY NOT NULL,
        scope_ref TEXT,
        transfer_id TEXT,
        writer_thread_id TEXT,
        output_path TEXT NOT NULL,
        record_seq INTEGER NOT NULL CHECK(record_seq >= 0),
        provenance TEXT NOT NULL CHECK(provenance IN ('ordered', 'legacy-v1-single', 'legacy-v1-same-owner-unordered', 'legacy-v1-ambiguous'))
      ) WITHOUT ROWID;
      ALTER TABLE scopes ADD COLUMN last_transfer_id TEXT;
      ALTER TABLE scopes ADD COLUMN last_record_seq INTEGER NOT NULL DEFAULT 0 CHECK(last_record_seq >= 0);
      ALTER TABLE transfers ADD COLUMN record_seq INTEGER CHECK(record_seq IS NULL OR record_seq > 0);
    `);

    const updateScope = database.prepare(
      'UPDATE scopes SET last_transfer_id = ?, last_record_seq = ? WHERE scope_ref = ?',
    );
    const activeReservationsFirst = [];
    const activeReservationsPriority = [];
    for (const entry of entries) {
      const {scopeRow, activeEntry, settledTransfers, cleanSourceHold, activeOutputs} = entry;
      if (activeEntry) {
        updateScope.run(activeEntry.row.transfer_id, 0, scopeRow.scope_ref);
        const bucket = cleanSourceHold ? activeReservationsFirst : activeReservationsPriority;
        for (const out of activeOutputs) {
          bucket.push([out.key, scopeRow.scope_ref, activeEntry.row.transfer_id, out.path]);
        }
      } else if (settledTransfers.length === 1) {
        updateScope.run(settledTransfers[0].row.transfer_id, 0, scopeRow.scope_ref);
      } else {
        updateScope.run(null, 0, scopeRow.scope_ref);
      }
    }

    const upsertRes = database.prepare(
      'INSERT INTO reserved_outputs(output_key, scope_ref, transfer_id, output_path) VALUES (?, ?, ?, ?) ' +
      'ON CONFLICT(output_key) DO UPDATE SET scope_ref = excluded.scope_ref, transfer_id = excluded.transfer_id, output_path = excluded.output_path',
    );
    for (const row of activeReservationsFirst) upsertRes.run(...row);
    for (const row of activeReservationsPriority) upsertRes.run(...row);

    const insertSettled = database.prepare(
      'INSERT INTO settled_outputs(output_key, scope_ref, transfer_id, writer_thread_id, output_path, record_seq, provenance) VALUES (?, ?, ?, ?, ?, ?, ?)',
    );
    for (const entry of settledByOutput.values()) {
      if (!entry.records.length) continue;
      const uniqueScopeRef = entry.scopeRefs.size === 1 ? [...entry.scopeRefs][0] : null;
      if (entry.ambiguous) {
        insertSettled.run(entry.key, uniqueScopeRef, null, null, entry.path, 0, 'legacy-v1-ambiguous');
      } else if (entry.records.length === 1) {
        const rec = entry.records[0];
        insertSettled.run(entry.key, rec.scopeRef, rec.transferId, rec.writerThreadId, rec.outputPath, 0, 'legacy-v1-single');
      } else {
        const onlyWriter = [...entry.writers][0];
        insertSettled.run(entry.key, uniqueScopeRef, null, onlyWriter, entry.path, 0, 'legacy-v1-same-owner-unordered');
      }
    }

    database.exec(`
      CREATE INDEX idx_scopes_writer ON scopes(writer_thread_id);
      CREATE INDEX idx_scopes_active ON scopes(active_transfer_id) WHERE active_transfer_id IS NOT NULL;
      CREATE INDEX idx_scopes_seq ON scopes(last_record_seq DESC, scope_ref ASC);
      CREATE INDEX idx_reserved_outputs_scope ON reserved_outputs(scope_ref);
      CREATE INDEX idx_settled_outputs_scope ON settled_outputs(scope_ref);
      CREATE INDEX idx_settled_outputs_writer ON settled_outputs(writer_thread_id);
    `);
    database.prepare("UPDATE metadata SET value = '2' WHERE key = 'schema_version'").run();
    prepareStatements('2');
  }

  function refreshLegacySchema() {
    if (isV2) return;
    const stored = database.prepare("SELECT value FROM metadata WHERE key = 'schema_version'").get();
    if (stored?.value === schemaVersion) return;
    const observedVersion = assertIdentityAndSchema(database);
    assertStoredRows(database, observedVersion, false);
    prepareStatements(observedVersion);
  }

  function runReadTransaction(work) {
    return transaction(database, 'DEFERRED', () => {
      refreshLegacySchema();
      return work();
    });
  }

  function runWriteTransaction(work) {
    let rollbackVersion;
    try {
      return transaction(database, 'IMMEDIATE', () => {
        refreshLegacySchema();
        rollbackVersion = schemaVersion;
        if (!isV2) upgradeV1ToV2InTransaction();
        return work();
      });
    } catch (error) {
      if (rollbackVersion && schemaVersion !== rollbackVersion) prepareStatements(rollbackVersion);
      throw error;
    }
  }

  function bindScope(scopeRef, writerThreadId) {
    ensureOpen();
    text(scopeRef, 'scopeRef');
    text(writerThreadId, 'writerThreadId');
    return runWriteTransaction(() => {
      const prior = getScope.get(scopeRef);
      if (prior) {
        if (prior.active_transfer_id !== null) reject('SCOPE_BUSY', 'scope has an active transfer');
        if (prior.writer_thread_id !== writerThreadId) {
          reject('WRITER_CONFLICT', 'scope is already bound to another writer');
        }
        return immutable({created: false, scope: scopeView(prior)});
      }
      const fenceToken = token();
      database.prepare(
        isV2
          ? 'INSERT INTO scopes(scope_ref, writer_thread_id, active_transfer_id, fence_token, last_transfer_id, last_record_seq) VALUES (?, ?, NULL, ?, NULL, 0)'
          : 'INSERT INTO scopes(scope_ref, writer_thread_id, active_transfer_id, fence_token) VALUES (?, ?, NULL, ?)',
      ).run(scopeRef, writerThreadId, fenceToken);
      return immutable({created: true, scope: {
        scopeRef, writerThreadId, activeTransferId: null, token: fenceToken,
      }});
    });
  }

  function readScope(scopeRef) {
    ensureOpen();
    text(scopeRef, 'scopeRef');
    const row = getScope.get(scopeRef);
    if (!row) reject('SCOPE_NOT_FOUND', 'scope is not bound');
    return scopeView(row);
  }

  // A settled lease no longer carries the last transfer ID. Use the existing
  // ordered scope index, never a caller's guess or a scan across other tasks.
  function readScopeTransfer(scopeRef) {
    ensureOpen();
    text(scopeRef, 'scopeRef');
    return runReadTransaction(() => {
      const scope = getScope.get(scopeRef);
      if (!scope) reject('SCOPE_NOT_FOUND', 'scope is not bound');
      if (scope.last_record_seq > 0) return text(scope.last_transfer_id, 'last ordered transfer');
      if (database.prepare('SELECT 1 FROM transfers WHERE scope_ref = ? LIMIT 1').get(scopeRef))
        reject('UNORDERED_HISTORY', 'scope history exists without a verified latest transfer');
      return null;
    });
  }

  function readV1State(fallbackCwd = null) {
    const scopes = database.prepare(
      'SELECT scope_ref, writer_thread_id, active_transfer_id, fence_token FROM scopes ORDER BY scope_ref',
    ).all();
    const transfers = database.prepare(
      'SELECT transfer_id, scope_ref, revision, state_json, settled FROM transfers ORDER BY scope_ref',
    ).all();
    const settledByScope = new Map();
    const settledByOutput = new Map();
    const activeTransferById = new Map();

    const recordSettledOutput = (out, transferRow, state) => {
      let entry = settledByOutput.get(out.key);
      if (!entry) {
        entry = {
          key: out.key,
          path: out.path,
          writers: new Set(),
          scopeRefs: new Set(),
          records: [],
          ambiguous: false,
        };
        settledByOutput.set(out.key, entry);
      }
      if (retainsSettledOutputReservation(state)) {
        entry.writers.add(state.writerThreadId);
        entry.scopeRefs.add(transferRow.scope_ref);
        entry.records.push({
          scopeRef: transferRow.scope_ref,
          transferId: transferRow.transfer_id,
          writerThreadId: state.writerThreadId,
          outputPath: out.path,
        });
      }
    };

    for (const row of transfers) {
      const state = parseState(row.state_json);
      if (row.settled === 0) {
        activeTransferById.set(row.transfer_id, {row, state});
        continue;
      }
      let bucket = settledByScope.get(row.scope_ref);
      if (!bucket) {
        bucket = [];
        settledByScope.set(row.scope_ref, bucket);
      }
      bucket.push({row, state});
      for (const out of extractNormalizedOutputs(state, fallbackCwd)) {
        recordSettledOutput(out, row, state);
      }
    }

    for (const entry of settledByOutput.values()) {
      entry.ambiguous = entry.writers.size > 1;
    }

    const entries = scopes.map((scopeRow) => {
      const activeEntry = scopeRow.active_transfer_id !== null
        ? (activeTransferById.get(scopeRow.active_transfer_id) || null)
        : null;
      const settledTransfers = settledByScope.get(scopeRow.scope_ref) || [];
      const activeState = activeEntry?.state || null;
      const cleanSourceHold = activeState ? isCleanSourceHold(activeState, leaseView(scopeRow)) : false;
      const activeOutputs = activeEntry ? extractNormalizedOutputs(activeState, fallbackCwd) : [];

      const retainedOutputsMap = new Map();
      const settledNonSourceWriters = new Set();
      for (const settled of settledTransfers) {
        if (!retainsSettledOutputReservation(settled.state)) continue;
        for (const out of extractNormalizedOutputs(settled.state, fallbackCwd)) {
          if (!retainedOutputsMap.has(out.key)) {
            retainedOutputsMap.set(out.key, {
              key: out.key,
              path: out.path,
              writerThreadId: settled.state.writerThreadId,
            });
          }
          if (settled.state.writerThreadId !== scopeRow.writer_thread_id) {
            settledNonSourceWriters.add(settled.state.writerThreadId);
          }
        }
      }

      const combinedMap = new Map();
      for (const out of retainedOutputsMap.values()) combinedMap.set(out.key, out);
      for (const out of activeOutputs) {
        if (!combinedMap.has(out.key)) combinedMap.set(out.key, out);
      }

      const singleSettled = settledTransfers.length === 1 ? settledTransfers[0] : null;
      const chosen = activeEntry || singleSettled;
      return {
        scopeRow,
        activeEntry,
        activeState,
        settledTransfers,
        chosen,
        chosenState: chosen?.state || null,
        cleanSourceHold,
        orderingProven: settledTransfers.length <= 1,
        activeOutputs,
        retainedSettledOutputs: [...retainedOutputsMap.values()],
        combinedOutputs: [...combinedMap.values()],
        settledNonSourceWriters,
      };
    });

    return {entries, settledByOutput};
  }

  const legacyUnorderedScopesSql =
    'SELECT scope_ref FROM transfers WHERE settled = 1 AND record_seq IS NULL GROUP BY scope_ref HAVING COUNT(*) > 1';

  function listScopes() {
    ensureOpen();
    return runReadTransaction(() => {
      if (isV2) {
        const rows = database.prepare(
          'SELECT s.scope_ref, s.writer_thread_id, s.active_transfer_id, s.fence_token, s.last_transfer_id, s.last_record_seq, ' +
          't.transfer_id, t.revision, t.state_json, t.settled, t.record_seq ' +
          'FROM scopes s LEFT JOIN transfers t ON t.transfer_id = COALESCE(s.active_transfer_id, s.last_transfer_id) ' +
          'ORDER BY s.last_record_seq DESC, s.scope_ref ASC',
        ).all();
        const unorderedScopes = new Set(database.prepare(legacyUnorderedScopesSql).all().map((row) => row.scope_ref));
        const outputsByScope = new Map();
        const appendOutput = (scopeRef, key, outputPath) => {
          if (!scopeRef) return;
          let map = outputsByScope.get(scopeRef);
          if (!map) {
            map = new Map();
            outputsByScope.set(scopeRef, map);
          }
          if (!map.has(key)) map.set(key, outputPath);
        };
        for (const settled of database.prepare(
          'SELECT scope_ref, output_key, output_path FROM settled_outputs ORDER BY record_seq DESC, output_key ASC',
        ).all()) {
          appendOutput(settled.scope_ref, settled.output_key, settled.output_path);
        }
        for (const res of database.prepare(
          'SELECT scope_ref, output_key, output_path FROM reserved_outputs ORDER BY output_key ASC',
        ).all()) {
          appendOutput(res.scope_ref, res.output_key, res.output_path);
        }
        return immutable(rows.map((row) => {
          const hasUnorderedHistory = unorderedScopes.has(row.scope_ref);
          const multipleSettledOnly = row.active_transfer_id === null && !row.last_transfer_id && hasUnorderedHistory;
          const chosenState = !multipleSettledOnly && row.state_json ? parseState(row.state_json) : null;
          const cleanSourceHold = chosenState
            ? isCleanSourceHold(chosenState, leaseView(row))
            : false;
          const combined = outputsByScope.get(row.scope_ref);
          return {
            scopeRef: row.scope_ref,
            writerThreadId: row.writer_thread_id,
            activeTransferId: row.active_transfer_id,
            token: row.fence_token,
            transferId: multipleSettledOnly ? null : (row.transfer_id ?? null),
            revision: multipleSettledOnly ? null : (row.revision ?? null),
            settled: multipleSettledOnly ? true : (row.settled === undefined || row.settled === null ? null : row.settled === 1),
            recordSeq: multipleSettledOnly ? null : (row.record_seq ?? null),
            orderingProven: !hasUnorderedHistory || row.record_seq > 0,
            phase: !multipleSettledOnly && typeof chosenState?.phase === 'string' ? chosenState.phase : null,
            sandbox: !multipleSettledOnly && typeof chosenState?.plan?.sandbox === 'string' ? chosenState.plan.sandbox : null,
            cleanSourceHold,
            writeOutputs: combined ? [...combined.values()] : [],
          };
        }));
      }
      const {entries} = readV1State();
      return immutable(entries.map(({scopeRow, chosen, chosenState, cleanSourceHold, orderingProven, combinedOutputs, settledTransfers}) => {
        const multipleSettledOnly = scopeRow.active_transfer_id === null && settledTransfers.length > 1;
        return {
          scopeRef: scopeRow.scope_ref,
          writerThreadId: scopeRow.writer_thread_id,
          activeTransferId: scopeRow.active_transfer_id,
          token: scopeRow.fence_token,
          transferId: multipleSettledOnly ? null : (chosen ? chosen.row.transfer_id : null),
          revision: multipleSettledOnly ? null : (chosen ? chosen.row.revision : null),
          settled: multipleSettledOnly ? true : (chosen ? chosen.row.settled === 1 : null),
          recordSeq: null,
          orderingProven,
          phase: multipleSettledOnly ? null : (typeof chosenState?.phase === 'string' ? chosenState.phase : null),
          sandbox: multipleSettledOnly ? null : (typeof chosenState?.plan?.sandbox === 'string' ? chosenState.plan.sandbox : null),
          cleanSourceHold,
          writeOutputs: combinedOutputs.map((item) => item.path),
        };
      }));
    });
  }

  /**
   * 按显式记录顺序返回有界的写权属摘要，并将已结算输出归属与在途预留分开判定。
   */
  function summarizeOwnership(options = {}) {
    ensureOpen();
    if (!plainObject(options)) throw new TypeError('options must be an object');
    const sourceThreadId = text(options.sourceThreadId, 'sourceThreadId');
    const cwd = options.cwd === undefined || options.cwd === null ? null : text(options.cwd, 'cwd');
    const checkpointOutputs = Array.isArray(options.checkpointOutputs) ? options.checkpointOutputs : [];
    const maxScopes = options.maxScopes === undefined ? 8 : safePositiveInteger(options.maxScopes, 'maxScopes');
    const maxOutputsPerScope = options.maxOutputsPerScope === undefined
      ? 8 : safePositiveInteger(options.maxOutputsPerScope, 'maxOutputsPerScope');
    const maxCheckpointOutputs = options.maxCheckpointOutputs === undefined
      ? 16 : safePositiveInteger(options.maxCheckpointOutputs, 'maxCheckpointOutputs');

    return runReadTransaction(() => {
      const checkpointKeyToRel = new Map();
      for (const item of checkpointOutputs) {
        const rel = typeof item === 'string' ? item : item?.path;
        const key = normalizeOutputKey(cwd, rel);
        if (key && !checkpointKeyToRel.has(key)) checkpointKeyToRel.set(key, rel);
      }

      const projectScope = (row, state, outputs, ownershipKind, cleanSourceHold, overrideWriter = null) => {
        const allPaths = outputs.map((item) => item.path);
        return {
          scopeRef: row.scope_ref,
          ownership: ownershipKind,
          writerThreadId: overrideWriter || row.writer_thread_id,
          activeTransferId: row.active_transfer_id,
          transferId: row.transfer_id ?? null,
          recordSeq: row.record_seq ?? null,
          phase: typeof state?.phase === 'string' ? state.phase : null,
          sandbox: typeof state?.plan?.sandbox === 'string' ? state.plan.sandbox : null,
          cleanSourceHold,
          writeOutputCount: allPaths.length,
          writeOutputs: allPaths.slice(0, maxOutputsPerScope),
          writeOutputsTruncated: allPaths.length > maxOutputsPerScope,
        };
      };

      const delegatedOverlap = [];
      const reservedOverlap = [];
      const seenDelegatedOut = new Set();
      const seenReservedOut = new Set();
      let checkpointOutputsTruncated = false;

      const recordOverlap = (key, relPath, delegated) => {
        const target = delegated ? delegatedOverlap : reservedOverlap;
        const seen = delegated ? seenDelegatedOut : seenReservedOut;
        if (seen.has(key)) return;
        seen.add(key);
        if (target.length < maxCheckpointOutputs) {
          target.push(relPath);
        } else {
          checkpointOutputsTruncated = true;
        }
      };

      if (isV2) {
        const totalScopes = database.prepare('SELECT COUNT(*) AS cnt FROM scopes').get().cnt;
        const delegatedScope =
          's.writer_thread_id != ? OR EXISTS (' +
          'SELECT 1 FROM settled_outputs so INDEXED BY idx_settled_outputs_scope ' +
          'WHERE so.scope_ref = s.scope_ref AND so.writer_thread_id != ?)';
        const delegatedCount = database.prepare('SELECT COUNT(*) AS cnt FROM scopes s WHERE ' + delegatedScope)
          .get(sourceThreadId, sourceThreadId).cnt;
        const hasUnscopedNonSourceSettled = Boolean(database.prepare(
          'SELECT 1 FROM settled_outputs WHERE scope_ref IS NULL AND writer_thread_id IS NOT NULL AND writer_thread_id != ? LIMIT 1',
        ).get(sourceThreadId));
        const activeTransferCount = database.prepare(
          'SELECT COUNT(*) AS cnt FROM scopes WHERE active_transfer_id IS NOT NULL',
        ).get().cnt;

        const activeSourceRows = database.prepare(
          'SELECT s.scope_ref, s.writer_thread_id, s.active_transfer_id, s.fence_token, s.last_transfer_id, s.last_record_seq, ' +
          't.transfer_id, t.revision, t.state_json, t.settled, t.record_seq ' +
          'FROM scopes s JOIN transfers t ON t.transfer_id = s.active_transfer_id ' +
          'WHERE s.active_transfer_id IS NOT NULL AND s.writer_thread_id = ? ' +
          'ORDER BY s.last_record_seq DESC, s.scope_ref ASC',
        ).all(sourceThreadId);

        const hasNonSourceSettledStmt = database.prepare(
          'SELECT 1 FROM settled_outputs WHERE scope_ref = ? AND writer_thread_id IS NOT NULL AND writer_thread_id != ? LIMIT 1',
        );
        let cleanSourceHoldCount = 0;
        let preparingCount = 0;
        const cleanHoldScopes = new Set();
        const preparingRows = [];
        for (const row of activeSourceRows) {
          const state = parseState(row.state_json);
          const cleanHold = isCleanSourceHold(state, leaseView(row));
          const hasNonSourceSettled = Boolean(hasNonSourceSettledStmt.get(row.scope_ref, sourceThreadId));
          if (cleanHold) {
            cleanSourceHoldCount += 1;
            cleanHoldScopes.add(row.scope_ref);
          } else {
            preparingCount += 1;
            preparingRows.push({row, state, hasNonSourceSettled});
          }
        }

        const overlappingDelegatedScopeRefs = new Set();
        const overlappingPreparingScopeRefs = new Set();
        const overlapWriterByScope = new Map();
        let outputConflictAmbiguous = false;
        let outputOrderingUnproven = false;
        if (checkpointKeyToRel.size > 0) {
          const getSettled = database.prepare(
            'SELECT output_key, scope_ref, transfer_id, writer_thread_id, provenance FROM settled_outputs WHERE output_key = ?',
          );
          const getReservation = database.prepare(
            'SELECT r.output_key, r.scope_ref, r.transfer_id, s.writer_thread_id, s.active_transfer_id ' +
            'FROM reserved_outputs r JOIN scopes s ON s.scope_ref = r.scope_ref WHERE r.output_key = ?',
          );
          const candidateMultiSettledScopes = new Set();
          for (const [key, relPath] of checkpointKeyToRel.entries()) {
            const settled = getSettled.get(key);
            if (settled) {
              if (settled.provenance === 'legacy-v1-ambiguous') {
                outputConflictAmbiguous = true;
              } else if (settled.provenance === 'legacy-v1-same-owner-unordered') {
                outputOrderingUnproven = true;
              } else if (settled.provenance === 'legacy-v1-single' && settled.scope_ref) {
                candidateMultiSettledScopes.add(settled.scope_ref);
              }
              if (settled.writer_thread_id !== null && settled.writer_thread_id !== sourceThreadId) {
                recordOverlap(key, relPath, true);
                if (settled.scope_ref) {
                  overlappingDelegatedScopeRefs.add(settled.scope_ref);
                  if (!overlapWriterByScope.has(settled.scope_ref)) {
                    overlapWriterByScope.set(settled.scope_ref, settled.writer_thread_id);
                  }
                }
              }
            }
            const match = getReservation.get(key);
            if (!match) continue;
            if (match.writer_thread_id !== sourceThreadId) {
              recordOverlap(key, relPath, true);
              overlappingDelegatedScopeRefs.add(match.scope_ref);
              if (!overlapWriterByScope.has(match.scope_ref)) {
                overlapWriterByScope.set(match.scope_ref, match.writer_thread_id);
              }
            } else if (match.active_transfer_id !== null && !cleanHoldScopes.has(match.scope_ref)) {
              recordOverlap(key, relPath, false);
              overlappingPreparingScopeRefs.add(match.scope_ref);
            }
          }
          if (!outputOrderingUnproven && candidateMultiSettledScopes.size > 0) {
            for (const {scope_ref} of database.prepare(legacyUnorderedScopesSql).iterate()) {
              if (candidateMultiSettledScopes.has(scope_ref)) {
                outputOrderingUnproven = true;
                break;
              }
            }
          }
        } else {
          outputConflictAmbiguous = Boolean(database.prepare(
            "SELECT 1 FROM settled_outputs WHERE provenance = 'legacy-v1-ambiguous' LIMIT 1",
          ).get());
          outputOrderingUnproven = Boolean(database.prepare(
            "SELECT 1 FROM settled_outputs WHERE provenance = 'legacy-v1-same-owner-unordered' LIMIT 1",
          ).get()) || Boolean(database.prepare(legacyUnorderedScopesSql + ' LIMIT 1').get());
        }

        const relevantScopes = [];
        const pickedRefs = new Set();
        const tryPush = (row, state, outputs, ownershipKind, cleanHold, overrideWriter = null) => {
          if (relevantScopes.length >= maxScopes || pickedRefs.has(row.scope_ref)) return;
          pickedRefs.add(row.scope_ref);
          relevantScopes.push(projectScope(row, state, outputs, ownershipKind, cleanHold, overrideWriter));
        };

        const getScopeSettled = database.prepare(
          'SELECT output_key, output_path, writer_thread_id, provenance FROM settled_outputs WHERE scope_ref = ? ORDER BY record_seq DESC, output_key ASC',
        );
        const getScopeReserved = database.prepare(
          'SELECT output_key, output_path FROM reserved_outputs WHERE scope_ref = ? ORDER BY output_key ASC',
        );
        const scopeSettledCache = new Map();
        const settledForScope = (scopeRef) => {
          let cached = scopeSettledCache.get(scopeRef);
          if (!cached) {
            cached = getScopeSettled.all(scopeRef);
            scopeSettledCache.set(scopeRef, cached);
          }
          return cached;
        };

        const outputsForScope = (row, state, nonSourceOnly = false) => {
          const scopeRef = row.scope_ref;
          const merged = new Map();
          const settled = settledForScope(scopeRef);
          // 优先排入非源 writer 已结算持有的输出，确保截断时优先展示已交权输出。
          for (const item of settled) {
            if (item.writer_thread_id !== null && item.writer_thread_id !== sourceThreadId && !merged.has(item.output_key)) {
              merged.set(item.output_key, {key: item.output_key, path: item.output_path});
            }
          }
          if (!nonSourceOnly) {
            for (const item of settled) {
              if (item.writer_thread_id !== null && !merged.has(item.output_key)) {
                merged.set(item.output_key, {key: item.output_key, path: item.output_path});
              }
            }
            for (const item of getScopeReserved.all(scopeRef)) {
              if (!merged.has(item.output_key)) {
                merged.set(item.output_key, {key: item.output_key, path: item.output_path});
              }
            }
          }
          if (!nonSourceOnly && row.active_transfer_id !== null) {
            for (const item of extractNormalizedOutputs(state, cwd)) {
              if (!merged.has(item.key)) merged.set(item.key, item);
            }
          }
          return [...merged.values()];
        };

        const delegatedWriterForScope = (row) => {
          const overlapWriter = overlapWriterByScope.get(row.scope_ref);
          if (overlapWriter) return overlapWriter;
          if (row.writer_thread_id !== sourceThreadId) return row.writer_thread_id;
          const rowSettled = settledForScope(row.scope_ref).find((s) => s.writer_thread_id !== null && s.writer_thread_id !== sourceThreadId);
          return rowSettled ? rowSettled.writer_thread_id : row.writer_thread_id;
        };

        if (overlappingDelegatedScopeRefs.size > 0) {
          const getDelegatedByRef = database.prepare(
            'SELECT s.scope_ref, s.writer_thread_id, s.active_transfer_id, s.fence_token, s.last_transfer_id, s.last_record_seq, ' +
            't.transfer_id, t.revision, t.state_json, t.settled, t.record_seq ' +
            'FROM scopes s LEFT JOIN transfers t ON t.transfer_id = COALESCE(s.active_transfer_id, s.last_transfer_id) ' +
            'WHERE s.scope_ref = ?',
          );
          const overlapDelegatedRows = [];
          for (const ref of overlappingDelegatedScopeRefs) {
            const row = getDelegatedByRef.get(ref);
            if (row) overlapDelegatedRows.push({row, state: row.state_json ? parseState(row.state_json) : null});
          }
          overlapDelegatedRows.sort((a, b) => (
            (Number(b.row.last_record_seq ?? 0) - Number(a.row.last_record_seq ?? 0)) ||
            a.row.scope_ref.localeCompare(b.row.scope_ref)
          ));
          for (const item of overlapDelegatedRows) {
            tryPush(
              item.row,
              item.state,
              outputsForScope(item.row, item.state, item.row.writer_thread_id === sourceThreadId),
              'delegated',
              false,
              delegatedWriterForScope(item.row),
            );
          }
        }
        for (const item of preparingRows) {
          if (overlappingPreparingScopeRefs.has(item.row.scope_ref)) {
            if (item.hasNonSourceSettled) {
              tryPush(
                item.row,
                item.state,
                outputsForScope(item.row, item.state, true),
                'delegated',
                false,
                delegatedWriterForScope(item.row),
              );
            } else {
              tryPush(item.row, item.state, extractNormalizedOutputs(item.state, cwd), 'source-preparing', false);
            }
          }
        }
        const remainingSlots = maxScopes - relevantScopes.length;
        const delegatedRows = remainingSlots > 0 && delegatedCount > 0
          ? database.prepare(
            'SELECT s.scope_ref, s.writer_thread_id, s.active_transfer_id, s.fence_token, s.last_transfer_id, s.last_record_seq, ' +
            't.transfer_id, t.revision, t.state_json, t.settled, t.record_seq ' +
            'FROM scopes s INDEXED BY idx_scopes_seq ' +
            'LEFT JOIN transfers t ON t.transfer_id = COALESCE(s.active_transfer_id, s.last_transfer_id) ' +
            'WHERE ' + delegatedScope + ' ORDER BY s.last_record_seq DESC, s.scope_ref ASC LIMIT ?',
          ).all(sourceThreadId, sourceThreadId, maxScopes)
          : [];
        for (const row of delegatedRows) {
          if (relevantScopes.length >= maxScopes) break;
          const state = row.state_json ? parseState(row.state_json) : null;
          tryPush(
            row,
            state,
            outputsForScope(row, state, row.writer_thread_id === sourceThreadId),
            'delegated',
            false,
            delegatedWriterForScope(row),
          );
        }
        for (const item of preparingRows) {
          if (item.hasNonSourceSettled) continue;
          tryPush(item.row, item.state, extractNormalizedOutputs(item.state, cwd), 'source-preparing', false);
        }
        if (delegatedCount === 0 && preparingCount === 0 && totalScopes > 0 && relevantScopes.length < maxScopes) {
          const latest = database.prepare(
            'SELECT s.scope_ref, s.writer_thread_id, s.active_transfer_id, s.fence_token, s.last_transfer_id, s.last_record_seq, ' +
            't.transfer_id, t.revision, t.state_json, t.settled, t.record_seq ' +
            'FROM scopes s LEFT JOIN transfers t ON t.transfer_id = COALESCE(s.active_transfer_id, s.last_transfer_id) ' +
            'ORDER BY s.last_record_seq DESC, s.scope_ref ASC LIMIT 1',
          ).get();
          if (latest) {
            const state = latest.state_json ? parseState(latest.state_json) : null;
            const cleanHold = cleanHoldScopes.has(latest.scope_ref);
            tryPush(latest, state, cleanHold ? extractNormalizedOutputs(state, cwd) : [], 'source', cleanHold);
          }
        }

        const anyDelegated = delegatedCount > 0 || hasUnscopedNonSourceSettled;
        if (outputConflictAmbiguous) {
          return immutable({
            sourceThreadId,
            writerOwnership: 'unknown',
            reason: 'LEGACY_V1_ORDERING_AMBIGUOUS',
            sourceWriterRelinquished: anyDelegated ? true : null,
            orderingProven: false,
            counts: {
              scopes: totalScopes,
              delegated: delegatedCount,
              preparing: preparingCount,
              cleanSourceHold: cleanSourceHoldCount,
              activeTransfers: activeTransferCount,
            },
            delegatedCheckpointOutputs: delegatedOverlap,
            reservedCheckpointOutputs: reservedOverlap,
            checkpointOutputsTruncated,
            relevantScopes,
            omittedScopes: Math.max(0, totalScopes - relevantScopes.length),
          });
        }

        const writerOwnership = (delegatedOverlap.length > 0 || (checkpointKeyToRel.size === 0 && anyDelegated))
          ? 'delegated'
          : (reservedOverlap.length > 0 || (checkpointKeyToRel.size === 0 && preparingCount > 0))
            ? 'source-preparing' : 'source';

        return immutable({
          sourceThreadId,
          writerOwnership,
          sourceWriterRelinquished: anyDelegated,
          orderingProven: !outputOrderingUnproven,
          counts: {
            scopes: totalScopes,
            delegated: delegatedCount,
            preparing: preparingCount,
            cleanSourceHold: cleanSourceHoldCount,
            activeTransfers: activeTransferCount,
          },
          delegatedCheckpointOutputs: delegatedOverlap,
          reservedCheckpointOutputs: reservedOverlap,
          checkpointOutputsTruncated,
          relevantScopes,
          omittedScopes: Math.max(0, totalScopes - relevantScopes.length),
        });
      }

      const {entries, settledByOutput} = readV1State(cwd);
      let delegatedCount = 0;
      let preparingCount = 0;
      let cleanSourceHoldCount = 0;
      let activeTransferCount = 0;
      const delegatedItems = [];
      const preparingItems = [];
      const sourceItems = [];
      const entryByScopeRef = new Map(entries.map((entry) => [entry.scopeRow.scope_ref, entry]));

      let outputConflictAmbiguous = false;
      let outputOrderingUnproven = false;

      if (checkpointKeyToRel.size > 0) {
        const touchedScopes = new Set();
        for (const [key] of checkpointKeyToRel.entries()) {
          const outEntry = settledByOutput.get(key);
          if (!outEntry) continue;
          if (outEntry.ambiguous) {
            outputConflictAmbiguous = true;
          } else {
            if (outEntry.records.length > 1) outputOrderingUnproven = true;
            for (const sRef of outEntry.scopeRefs) touchedScopes.add(sRef);
          }
        }
        if (!outputOrderingUnproven) {
          outputOrderingUnproven = [...touchedScopes].some((ref) => entryByScopeRef.get(ref)?.orderingProven === false);
        }
      } else {
        for (const outEntry of settledByOutput.values()) {
          if (outEntry.ambiguous) {
            outputConflictAmbiguous = true;
          } else if (outEntry.records.length > 1) {
            outputOrderingUnproven = true;
          }
        }
        if (!outputOrderingUnproven) {
          outputOrderingUnproven = entries.some((entry) => !entry.orderingProven);
        }
      }

      for (const entry of entries) {
        const {scopeRow, cleanSourceHold, activeOutputs, retainedSettledOutputs} = entry;
        if (scopeRow.active_transfer_id !== null) activeTransferCount += 1;
        const knownRetainedSettled = retainedSettledOutputs.filter((out) => !settledByOutput.get(out.key)?.ambiguous);
        const hasNonSourceSettled = knownRetainedSettled.some((out) => out.writerThreadId !== sourceThreadId);
        const isDelegatedScope = scopeRow.writer_thread_id !== sourceThreadId || hasNonSourceSettled;
        const nonSourceSettledKeys = new Set(
          knownRetainedSettled.filter((out) => out.writerThreadId !== sourceThreadId).map((out) => out.key),
        );

        let overlapsDelegated = false;
        let overlapsPreparing = false;
        if (isDelegatedScope) {
          delegatedCount += 1;
          for (const out of knownRetainedSettled) {
            if (out.writerThreadId !== sourceThreadId && checkpointKeyToRel.has(out.key)) {
              recordOverlap(out.key, checkpointKeyToRel.get(out.key), true);
              overlapsDelegated = true;
            }
          }
          if (scopeRow.writer_thread_id !== sourceThreadId) {
            for (const out of activeOutputs) {
              if (checkpointKeyToRel.has(out.key)) {
                recordOverlap(out.key, checkpointKeyToRel.get(out.key), true);
                overlapsDelegated = true;
              }
            }
          }
          const combinedDelegated = [];
          const seenCombined = new Set();
          for (const out of knownRetainedSettled) {
            if (nonSourceSettledKeys.has(out.key) && !seenCombined.has(out.key)) {
              seenCombined.add(out.key);
              combinedDelegated.push(out);
            }
          }
          if (scopeRow.writer_thread_id !== sourceThreadId) {
            for (const out of [...knownRetainedSettled, ...activeOutputs]) {
              if (!seenCombined.has(out.key)) {
                seenCombined.add(out.key);
                combinedDelegated.push(out);
              }
            }
          }
          const nonSourceWriter = knownRetainedSettled.find((out) => out.writerThreadId !== sourceThreadId)?.writerThreadId || null;
          delegatedItems.push({
            entry,
            outputs: combinedDelegated,
            overlaps: overlapsDelegated,
            overrideWriter: scopeRow.writer_thread_id !== sourceThreadId ? scopeRow.writer_thread_id : nonSourceWriter,
          });
        }
        if (scopeRow.writer_thread_id === sourceThreadId && scopeRow.active_transfer_id !== null && !cleanSourceHold) {
          preparingCount += 1;
          for (const out of activeOutputs) {
            if (checkpointKeyToRel.has(out.key)) {
              recordOverlap(out.key, checkpointKeyToRel.get(out.key), false);
              overlapsPreparing = true;
            }
          }
          if (!isDelegatedScope) {
            preparingItems.push({entry, outputs: activeOutputs, overlaps: overlapsPreparing});
          }
        } else if (!isDelegatedScope) {
          if (cleanSourceHold) cleanSourceHoldCount += 1;
          sourceItems.push({entry, outputs: cleanSourceHold ? activeOutputs : []});
        }
      }

      // 若 checkpoint 输出在 settledByOutput 里非 source 持有（但 scope 统计未命中时兜底覆盖），补充记录重叠
      if (checkpointKeyToRel.size > 0) {
        for (const [key, relPath] of checkpointKeyToRel.entries()) {
          const settled = settledByOutput.get(key);
          if (!settled || settled.ambiguous) continue;
          if ([...settled.writers].some((w) => w !== sourceThreadId)) {
            recordOverlap(key, relPath, true);
            for (const sRef of settled.scopeRefs) {
              const targetItem = delegatedItems.find((item) => item.entry.scopeRow.scope_ref === sRef);
              if (targetItem) targetItem.overlaps = true;
              else if (entryByScopeRef.has(sRef)) {
                const e = entryByScopeRef.get(sRef);
                delegatedItems.push({entry: e, outputs: e.retainedSettledOutputs, overlaps: true, overrideWriter: [...settled.writers][0]});
              }
            }
          }
        }
      }

      const relevantScopes = [];
      const picked = new Set();
      const pushV1 = (item, kind) => {
        const row = item.entry.scopeRow;
        if (relevantScopes.length >= maxScopes || picked.has(row.scope_ref)) return;
        picked.add(row.scope_ref);
        const multipleSettledOnly = row.active_transfer_id === null && item.entry.settledTransfers.length > 1;
        const flat = {
          scope_ref: row.scope_ref,
          writer_thread_id: row.writer_thread_id,
          active_transfer_id: row.active_transfer_id,
          transfer_id: multipleSettledOnly ? null : (item.entry.chosen ? item.entry.chosen.row.transfer_id : null),
          record_seq: null,
        };
        const chosenStateForScope = multipleSettledOnly ? null : item.entry.chosenState;
        relevantScopes.push(projectScope(flat, chosenStateForScope, item.outputs, kind, item.entry.cleanSourceHold, item.overrideWriter));
      };
      for (const item of delegatedItems) if (item.overlaps) pushV1(item, 'delegated');
      for (const item of preparingItems) if (item.overlaps) pushV1(item, 'source-preparing');
      for (const item of delegatedItems) pushV1(item, 'delegated');
      for (const item of preparingItems) pushV1(item, 'source-preparing');
      if (delegatedCount === 0 && preparingCount === 0 && sourceItems.length > 0) {
        pushV1(sourceItems[0], 'source');
      }

      if (outputConflictAmbiguous) {
        return immutable({
          sourceThreadId,
          writerOwnership: 'unknown',
          reason: 'LEGACY_V1_ORDERING_AMBIGUOUS',
          sourceWriterRelinquished: delegatedCount > 0 ? true : null,
          orderingProven: false,
          counts: {
            scopes: entries.length,
            delegated: delegatedCount,
            preparing: preparingCount,
            cleanSourceHold: cleanSourceHoldCount,
            activeTransfers: activeTransferCount,
          },
          delegatedCheckpointOutputs: delegatedOverlap,
          reservedCheckpointOutputs: reservedOverlap,
          checkpointOutputsTruncated,
          relevantScopes,
          omittedScopes: Math.max(0, entries.length - relevantScopes.length),
        });
      }

      const writerOwnership = (delegatedOverlap.length > 0 || (checkpointKeyToRel.size === 0 && delegatedCount > 0))
        ? 'delegated'
        : (reservedOverlap.length > 0 || (checkpointKeyToRel.size === 0 && preparingCount > 0))
          ? 'source-preparing' : 'source';

      return immutable({
        sourceThreadId,
        writerOwnership,
        sourceWriterRelinquished: delegatedCount > 0,
        orderingProven: !outputOrderingUnproven,
        counts: {
          scopes: entries.length,
          delegated: delegatedCount,
          preparing: preparingCount,
          cleanSourceHold: cleanSourceHoldCount,
          activeTransfers: activeTransferCount,
        },
        delegatedCheckpointOutputs: delegatedOverlap,
        reservedCheckpointOutputs: reservedOverlap,
        checkpointOutputsTruncated,
        relevantScopes,
        omittedScopes: Math.max(0, entries.length - relevantScopes.length),
      });
    });
  }

  /**
   * 返回已记录传输中的唯一源线程与工作区绑定对，供等效目录解析使用。
   */
  function inspectSourceBindings() {
    ensureOpen();
    return runReadTransaction(() => {
      let rows = isV2
        ? [
          ...database.prepare(
            'SELECT t.state_json FROM scopes s JOIN transfers t ON t.transfer_id = COALESCE(s.active_transfer_id, s.last_transfer_id) ' +
            'ORDER BY s.last_record_seq DESC, s.scope_ref ASC LIMIT 8',
          ).all(),
          ...database.prepare(
            'SELECT t.state_json FROM scopes s JOIN transfers t ON t.transfer_id = COALESCE(s.active_transfer_id, s.last_transfer_id) ' +
            'ORDER BY s.last_record_seq ASC, s.scope_ref DESC LIMIT 8',
          ).all(),
        ]
        : database.prepare('SELECT state_json FROM transfers').all();
      if (isV2 && rows.length === 0) {
        rows = database.prepare('SELECT state_json FROM transfers ORDER BY transfer_id ASC LIMIT 8').all();
      }
      const seen = new Set();
      const bindings = [];
      for (const row of rows) {
        const state = parseState(row.state_json);
        const recThread = state?.source?.threadId;
        const recCwd = state?.plan?.cwd;
        if (typeof recThread === 'string' && recThread.trim() && typeof recCwd === 'string' && recCwd.trim()) {
          const key = `${recThread}\0${recCwd}`;
          if (!seen.has(key)) {
            seen.add(key);
            bindings.push({threadId: recThread, cwd: recCwd});
          }
        }
      }
      return immutable(bindings);
    });
  }

  /**
   * 在写事务内强一致核对跨作用域重叠输出的当前写权与在途预留，再决定是否允许预留并登记。
   */
  function assertAndPrepareOutputReservations(scopeRef, writerThreadId, initialState) {
    const requested = extractNormalizedOutputs(initialState);
    if (!requested.length) return requested;
    if (isV2) {
      const findSettled = database.prepare(
        'SELECT output_key, scope_ref, transfer_id, writer_thread_id, provenance FROM settled_outputs WHERE output_key = ?',
      );
      const findRes = database.prepare('SELECT output_key, scope_ref, transfer_id FROM reserved_outputs WHERE output_key = ?');
      let busyConflict = false;
      for (const item of requested) {
        const settled = findSettled.get(item.key);
        if (settled?.provenance === 'legacy-v1-ambiguous') {
          reject('WRITER_CONFLICT', 'settled output ownership is ambiguous in legacy v1 recorder');
        }
        if (settled && settled.writer_thread_id !== writerThreadId) {
          reject('WRITER_CONFLICT', 'overlapping output is delegated to another writer');
        }
        const res = findRes.get(item.key);
        if (!res || res.scope_ref === scopeRef) continue;
        const otherScope = getScope.get(res.scope_ref);
        if (!otherScope) continue;
        if (otherScope.writer_thread_id !== writerThreadId) {
          reject('WRITER_CONFLICT', 'overlapping output is delegated to another writer');
        }
        if (otherScope.active_transfer_id !== null) {
          const activeRow = getTransfer.get(otherScope.active_transfer_id);
          const activeState = activeRow ? parseState(activeRow.state_json) : null;
          if (!isCleanSourceHold(activeState, leaseView(otherScope))) {
            busyConflict = true;
          }
        }
      }
      if (busyConflict) {
        reject('SCOPE_BUSY', 'overlapping output is reserved by an active transfer');
      }
      return requested;
    }

    const {entries, settledByOutput} = readV1State();
    const requestedSet = new Set(requested.map((item) => item.key));
    for (const item of requested) {
      const settled = settledByOutput.get(item.key);
      if (!settled) continue;
      if (settled.ambiguous) {
        reject('WRITER_CONFLICT', 'settled output ownership is ambiguous in legacy v1 recorder');
      }
      if ([...settled.writers].some((writer) => writer !== writerThreadId)) {
        reject('WRITER_CONFLICT', 'overlapping output is delegated to another writer');
      }
    }
    let busyConflict = false;
    for (const entry of entries) {
      const {scopeRow, cleanSourceHold, activeOutputs} = entry;
      if (scopeRow.scope_ref === scopeRef || scopeRow.active_transfer_id === null) continue;
      if (scopeRow.writer_thread_id === writerThreadId && cleanSourceHold) continue;
      if (activeOutputs.some((out) => requestedSet.has(out.key))) {
        if (scopeRow.writer_thread_id !== writerThreadId) {
          reject('WRITER_CONFLICT', 'overlapping output is delegated to another writer');
        }
        busyConflict = true;
      }
    }
    if (busyConflict) {
      reject('SCOPE_BUSY', 'overlapping output is reserved by an active transfer');
    }
    return requested;
  }

  function nextRecordSeq() {
    const row = database.prepare('SELECT COALESCE(MAX(record_seq), 0) AS max_seq FROM transfers').get();
    return safePositiveInteger(Number(row.max_seq) + 1, 'record_seq');
  }

  function reserveOutputsForTransfer(scopeRef, transferId, requestedOutputs) {
    if (!isV2 || !requestedOutputs.length) return;
    const upsert = database.prepare(
      'INSERT INTO reserved_outputs(output_key, scope_ref, transfer_id, output_path) VALUES (?, ?, ?, ?) ' +
      'ON CONFLICT(output_key) DO UPDATE SET scope_ref = excluded.scope_ref, transfer_id = excluded.transfer_id, output_path = excluded.output_path',
    );
    for (const item of requestedOutputs) {
      upsert.run(item.key, scopeRef, transferId, item.path);
    }
  }

  function releaseReservedOutputs(scopeRef, transferId) {
    if (!isV2) return;
    database.prepare('DELETE FROM reserved_outputs WHERE scope_ref = ? AND transfer_id = ?')
      .run(scopeRef, transferId);
  }

  /**
   * 交权结算时仅针对本次传输涉及的输出更新 settled_outputs，保留同 scope 或其它输出的既有写者。
   */
  function commitSettledOutputs(scopeRef, transferId, writerThreadId, state) {
    if (!isV2) return;
    const seqRow = database.prepare('SELECT record_seq FROM transfers WHERE transfer_id = ?').get(transferId);
    const recordSeq = safePositiveInteger(seqRow?.record_seq, 'transfer.record_seq');
    let outputs = extractNormalizedOutputs(state);
    if (!outputs.length) {
      outputs = database.prepare(
        'SELECT output_key, output_path FROM reserved_outputs WHERE scope_ref = ? AND transfer_id = ? ORDER BY output_key ASC',
      ).all(scopeRef, transferId).map((row) => ({key: row.output_key, path: row.output_path}));
    }
    if (!outputs.length) return;
    const upsert = database.prepare(
      'INSERT INTO settled_outputs(output_key, scope_ref, transfer_id, writer_thread_id, output_path, record_seq, provenance) ' +
      "VALUES (?, ?, ?, ?, ?, ?, 'ordered') " +
      'ON CONFLICT(output_key) DO UPDATE SET scope_ref = excluded.scope_ref, transfer_id = excluded.transfer_id, ' +
      'writer_thread_id = excluded.writer_thread_id, output_path = excluded.output_path, record_seq = excluded.record_seq, ' +
      "provenance = 'ordered' " +
      "WHERE settled_outputs.provenance != 'legacy-v1-ambiguous' AND excluded.record_seq >= settled_outputs.record_seq",
    );
    for (const item of outputs) {
      upsert.run(item.key, scopeRef, transferId, writerThreadId, item.path, recordSeq);
    }
  }

  function claimScope(scopeRef, expectedScope) {
    // The caller separately verifies that the previous controller is quiescent.
    // This rotates a cooperating-controller fence; it grants no writer authority.
    ensureOpen();
    text(scopeRef, 'scopeRef');
    const expected = inactiveScopeSnapshot(expectedScope, scopeRef);
    return runWriteTransaction(() => {
      const current = getScope.get(scopeRef);
      if (!current) reject('CLAIM_CONFLICT', 'scope changed since the expected snapshot');
      if (current.active_transfer_id !== null) reject('SCOPE_BUSY', 'scope has an active transfer');
      if (current.writer_thread_id !== expected.writerThreadId ||
          current.fence_token !== expected.token) {
        reject('CLAIM_CONFLICT', 'scope changed since the expected snapshot');
      }
      const nextToken = rotatedToken(expected.token);
      const updated = database.prepare(
        'UPDATE scopes SET fence_token = ? WHERE scope_ref = ? AND writer_thread_id = ? AND active_transfer_id IS NULL AND fence_token = ?',
      ).run(nextToken, scopeRef, expected.writerThreadId, expected.token);
      if (updated.changes !== 1) reject('CLAIM_CONFLICT', 'scope changed during claim');
      return immutable({scope: {
        scopeRef, writerThreadId: expected.writerThreadId,
        activeTransferId: null, token: nextToken,
      }});
    });
  }

  function begin(transferId, planDigest, initialState, expectedScope) {
    ensureOpen();
    text(transferId, 'transferId');
    text(planDigest, 'planDigest');
    const {normalized, encoded} = stateText(initialState);
    if (normalized.transferId !== transferId || normalized.planDigest !== planDigest) {
      throw new TypeError('initial state transfer or plan digest differs');
    }
    const scopeRef = text(normalized.scopeRef, 'initialState.scopeRef');
    const writerThreadId = text(normalized.writerThreadId, 'initialState.writerThreadId');
    const expected = expectedScope === undefined ? null : inactiveScopeSnapshot(expectedScope, scopeRef);
    if (!plainObject(normalized.source) || normalized.source.threadId !== writerThreadId) {
      throw new TypeError('initial state source writer differs');
    }
    return runWriteTransaction(() => {
      const prior = getTransfer.get(transferId);
      if (prior) return immutable({created: false, revision: prior.revision});
      const scope = getScope.get(scopeRef);
      if (!scope || scope.active_transfer_id !== null || scope.writer_thread_id !== writerThreadId ||
          expected && (expected.writerThreadId !== writerThreadId || expected.token !== scope.fence_token)) {
        return immutable({created: false, revision: 0});
      }
      const requestedOutputs = assertAndPrepareOutputReservations(scopeRef, writerThreadId, normalized);
      const fenceToken = token();
      if (isV2) {
        const recordSeq = nextRecordSeq();
        database.prepare(
          'INSERT INTO transfers(transfer_id, scope_ref, plan_digest, revision, state_json, settled, record_seq) VALUES (?, ?, ?, 0, ?, 0, ?)',
        ).run(transferId, scopeRef, planDigest, encoded, recordSeq);
        database.prepare(
          'UPDATE scopes SET active_transfer_id = ?, last_transfer_id = ?, last_record_seq = ?, fence_token = ? WHERE scope_ref = ?',
        ).run(transferId, transferId, recordSeq, fenceToken, scopeRef);
        reserveOutputsForTransfer(scopeRef, transferId, requestedOutputs);
      } else {
        database.prepare(
          'INSERT INTO transfers(transfer_id, scope_ref, plan_digest, revision, state_json, settled) VALUES (?, ?, ?, 0, ?, 0)',
        ).run(transferId, scopeRef, planDigest, encoded);
        database.prepare(
          'UPDATE scopes SET active_transfer_id = ?, fence_token = ? WHERE scope_ref = ?',
        ).run(transferId, fenceToken, scopeRef);
      }
      return immutable({created: true, revision: 0, lease: {
        scopeRef, transferId, token: fenceToken, writerThreadId,
      }});
    });
  }

  function beginFromScope(transferId, planDigest, initialState, expectedScope) {
    if (expectedScope === undefined) throw new TypeError('expectedScope is required');
    return begin(transferId, planDigest, initialState, expectedScope);
  }

  /**
   * 单写事务原子绑定作用域、核对跨作用域重叠输出预留并开启交接记录，避免无谓的预留残留与竞态窗口。
   */
  function beginWithScope(transferId, planDigest, initialState) {
    ensureOpen();
    text(transferId, 'transferId');
    text(planDigest, 'planDigest');
    const {normalized, encoded} = stateText(initialState);
    if (normalized.transferId !== transferId || normalized.planDigest !== planDigest) {
      throw new TypeError('initial state transfer or plan digest differs');
    }
    const scopeRef = text(normalized.scopeRef, 'initialState.scopeRef');
    const writerThreadId = text(normalized.writerThreadId, 'initialState.writerThreadId');
    if (!plainObject(normalized.source) || normalized.source.threadId !== writerThreadId) {
      throw new TypeError('initial state source writer differs');
    }
    return runWriteTransaction(() => {
      const prior = getTransfer.get(transferId);
      if (prior) return immutable({created: false, revision: prior.revision});
      const existingScope = getScope.get(scopeRef);
      if (existingScope) {
        if (existingScope.active_transfer_id !== null) reject('SCOPE_BUSY', 'scope has an active transfer');
        if (existingScope.writer_thread_id !== writerThreadId) {
          reject('WRITER_CONFLICT', 'scope is already bound to another writer');
        }
      }
      const requestedOutputs = assertAndPrepareOutputReservations(scopeRef, writerThreadId, normalized);
      const fenceToken = token();
      if (isV2) {
        const recordSeq = nextRecordSeq();
        if (!existingScope) {
          database.prepare(
            'INSERT INTO scopes(scope_ref, writer_thread_id, active_transfer_id, fence_token, last_transfer_id, last_record_seq) VALUES (?, ?, ?, ?, ?, ?)',
          ).run(scopeRef, writerThreadId, transferId, fenceToken, transferId, recordSeq);
        }
        database.prepare(
          'INSERT INTO transfers(transfer_id, scope_ref, plan_digest, revision, state_json, settled, record_seq) VALUES (?, ?, ?, 0, ?, 0, ?)',
        ).run(transferId, scopeRef, planDigest, encoded, recordSeq);
        if (existingScope) {
          database.prepare(
            'UPDATE scopes SET active_transfer_id = ?, last_transfer_id = ?, last_record_seq = ?, fence_token = ? WHERE scope_ref = ?',
          ).run(transferId, transferId, recordSeq, fenceToken, scopeRef);
        }
        reserveOutputsForTransfer(scopeRef, transferId, requestedOutputs);
      } else {
        if (!existingScope) {
          database.prepare(
            'INSERT INTO scopes(scope_ref, writer_thread_id, active_transfer_id, fence_token) VALUES (?, ?, ?, ?)',
          ).run(scopeRef, writerThreadId, transferId, fenceToken);
        }
        database.prepare(
          'INSERT INTO transfers(transfer_id, scope_ref, plan_digest, revision, state_json, settled) VALUES (?, ?, ?, 0, ?, 0)',
        ).run(transferId, scopeRef, planDigest, encoded);
        if (existingScope) {
          database.prepare(
            'UPDATE scopes SET active_transfer_id = ?, fence_token = ? WHERE scope_ref = ?',
          ).run(transferId, fenceToken, scopeRef);
        }
      }
      return immutable({created: true, revision: 0, lease: {
        scopeRef, transferId, token: fenceToken, writerThreadId,
      }});
    });
  }

  function compareAndSet(transferId, revision, nextState, expectedLease) {
    ensureOpen();
    text(transferId, 'transferId');
    safeInteger(revision, 'revision');
    const lease = exactLease(expectedLease);
    if (lease.transferId !== transferId) throw new TypeError('lease transfer differs');
    const {normalized, encoded} = stateText(nextState);
    if (normalized.transferId !== transferId || normalized.scopeRef !== lease.scopeRef) {
      throw new TypeError('next state transfer or scope differs');
    }
    const writerThreadId = text(normalized.writerThreadId, 'nextState.writerThreadId');
    return runWriteTransaction(() => {
      const transfer = getTransfer.get(transferId);
      const scope = getScope.get(lease.scopeRef);
      if (!transfer || transfer.settled !== 0 || transfer.revision !== revision ||
          transfer.scope_ref !== lease.scopeRef || normalized.planDigest !== transfer.plan_digest ||
          !scope || scope.active_transfer_id !== lease.transferId ||
          scope.writer_thread_id !== lease.writerThreadId || scope.fence_token !== lease.token) {
        reject('CAS_CONFLICT', 'scope lease or transfer revision changed');
      }
      // Reconstructing a row without the original owner must never turn a
      // guarded handoff into one that can be settled by an ordinary reader.
      const prior = parseState(transfer.state_json);
      // A stopped creation cannot be completed by rewriting the pending
      // request or substituting a receipt. Only settlement retires it.
      if (prior.kind === 'external-source-handoff/v1' && ['held', 'cancelled-held'].includes(prior.phase) &&
          prior.pendingEffect?.method === 'thread/start' &&
          (!['held', 'cancelled-held'].includes(normalized.phase) ||
            !isDeepStrictEqual({...prior, phase: normalized.phase}, normalized) ||
            prior.phase === 'cancelled-held' && normalized.phase !== prior.phase)) {
        reject('CAS_CONFLICT', 'an interrupted creation requires independent review');
      }
      if (prior.kind === 'external-source-handoff/v1' && receiverReviewRequired(prior) &&
          (!receiverReviewRequired(normalized) || normalized.writerThreadId !== prior.writerThreadId ||
           !isDeepStrictEqual(normalized.target, prior.target) ||
           prior.receiverInterruption && !isDeepStrictEqual(normalized.receiverInterruption, prior.receiverInterruption) &&
             normalized.receiverInterruption?.priorRecordSha256 !== stateDigest(prior))) {
        reject('CAS_CONFLICT', 'a receiver interruption requires independent review');
      }
      // Once the source is fixed, neither a later write nor recovery can
      // silently fall back to the older, unpinned observation format.
      for (const key of ['sourceTipDigest', 'sourceHistoryDigest']) {
        if (Object.hasOwn(prior, key) && prior[key] !== normalized[key]) {
          reject('CAS_CONFLICT', 'the reviewed source history changed');
        }
      }
      const before = prior.receiverHistory, after = normalized.receiverHistory;
      if (before && !isDeepStrictEqual(before, after) &&
          (!Number.isSafeInteger(after?.length) || after.length !== before.length + 1 ||
           typeof after.digest !== 'string' || !/^[a-f0-9]{64}$/.test(after.digest))) {
        reject('CAS_CONFLICT', 'receiver history can only extend by one reviewed turn');
      }
      if (!isDeepStrictEqual(prior.ownerDecision, normalized.ownerDecision) ||
          (prior.ownerDecision && (['kind', 'source', 'connection', 'plan', 'authorityRef', 'stateRef']
            .some(key => !isDeepStrictEqual(prior[key], normalized[key])) ||
            prior.writer === 'target' && (normalized.writer !== 'target' ||
              prior.writerThreadId !== normalized.writerThreadId) ||
            prior.target && !isDeepStrictEqual(prior.target, normalized.target)))) {
        reject('CAS_CONFLICT', 'the original owner or transfer basis changed');
      }
      if (revision === Number.MAX_SAFE_INTEGER) reject('REVISION_EXHAUSTED', 'transfer revision is exhausted');
      const nextRevision = revision + 1;
      const nextToken = token();
      database.prepare(
        'UPDATE transfers SET revision = ?, state_json = ? WHERE transfer_id = ?',
      ).run(nextRevision, encoded, transferId);
      database.prepare(
        'UPDATE scopes SET writer_thread_id = ?, fence_token = ? WHERE scope_ref = ?',
      ).run(writerThreadId, nextToken, lease.scopeRef);
      return immutable({revision: nextRevision, lease: {
        scopeRef: lease.scopeRef, transferId, token: nextToken, writerThreadId,
      }});
    });
  }

  function read(transferId, scopeRef) {
    ensureOpen();
    text(transferId, 'transferId');
    text(scopeRef, 'scopeRef');
    return runReadTransaction(() => {
      const transfer = getTransfer.get(transferId);
      const scope = getScope.get(scopeRef);
      if (!transfer || transfer.scope_ref !== scopeRef || !scope) {
        reject('RECORD_NOT_FOUND', 'transfer or scope record was not found');
      }
      return immutable({
        revision: transfer.revision,
        settled: transfer.settled === 1,
        state: parseState(transfer.state_json),
        lease: leaseView(scope),
      });
    });
  }

  function settle(transferId, revision, expectedLease) {
    return settleTransfer(transferId, revision, expectedLease, null);
  }

  function settleOwnerTransfer(transferId, revision, expectedLease, review, assertCurrent) {
    if (!plainObject(review) || typeof assertCurrent !== 'function') {
      reject('OWNER_REVIEW_REQUIRED', 'owner adoption needs a current source guard and independent review');
    }
    return settleTransfer(transferId, revision, expectedLease, {review: immutable(review), assertCurrent});
  }

  function prepareSettlementState(transferId, revision, lease, conflictMessage) {
    const transfer = getTransfer.get(transferId);
    const scope = getScope.get(lease.scopeRef);
    if (!transfer || transfer.settled !== 0 || transfer.revision !== revision ||
        transfer.scope_ref !== lease.scopeRef || lease.transferId !== transferId ||
        !scope || scope.active_transfer_id !== transferId ||
        scope.writer_thread_id !== lease.writerThreadId || scope.fence_token !== lease.token) {
      reject('CAS_CONFLICT', conflictMessage);
    }
    if (isV2 && transfer.record_seq === null) {
      // The settlement is observed now. Earlier v1 settlements keep their unknown sequence.
      const recordSeq = nextRecordSeq();
      database.prepare('UPDATE transfers SET record_seq = ? WHERE transfer_id = ?').run(recordSeq, transferId);
      database.prepare('UPDATE scopes SET last_record_seq = ? WHERE scope_ref = ? AND last_transfer_id = ?')
        .run(recordSeq, lease.scopeRef, transferId);
    }
    return parseState(transfer.state_json);
  }

  function assertSettlementGuard(guard) {
    if (typeof guard !== 'function') reject('OWNER_REVIEW_REQUIRED', 'a current owner guard is required');
    const result = guard();
    if (result !== undefined) {
      if (typeof result?.then === 'function') Promise.resolve(result).catch(() => {});
      reject('OWNER_REVIEW_REQUIRED', 'owner source guard must complete synchronously');
    }
  }

  function ownerReleaseMatches(state, review) {
    const release = state.subscriptionRelease, source = state.connection?.connectionId;
    if (!Object.hasOwn(release, 'kind')) {
      return !state.reconciliation && !state.releaseIntent && review.connectionId === source &&
        state.releaseObservation?.nativeStatus === 'unsubscribed' &&
        state.releaseObservation.response?.status === 'unsubscribed';
    }
    // A recovered observation is distinct from the verbatim native reply.
    // The release evidence cannot stand in for an old-writer fence.
    const intent = state.releaseIntent, reconciliation = state.reconciliation;
    if (!intent || intent.threadId !== state.source.threadId || intent.sourceConnectionId !== source ||
        (intent.receiptDigest ?? null) !== (release.receiptDigest ?? null) ||
        release.sourceConnectionId !== source || release.currentConnectionId !== review.connectionId ||
        typeof review.connectionId !== 'string' || !review.connectionId.trim() ||
        typeof release.evidenceRef !== 'string' || !release.evidenceRef.trim() ||
        release.evidenceRef !== review.releaseEvidenceRef ||
        typeof review.writerFenceEvidenceRef !== 'string' || !review.writerFenceEvidenceRef.trim()) return false;
    if (reconciliation) {
      if (reconciliation.kind !== 'first-continuation' ||
          !/^[a-f0-9]{64}$/.test(reconciliation.receiptDigest) ||
          reconciliation.receiptDigest !== release.receiptDigest ||
          reconciliation.turn?.threadId !== state.target.threadId ||
          reconciliation.turn?.turnId !== state.continuationTurn.turnId) return false;
    } else if (state.normalReleaseAttempt?.kind !== 'verified-continuation-release' ||
        !isDeepStrictEqual(state.normalReleaseAttempt.continuationTurn, state.continuationTurn) ||
        state.failure?.stage !== 'release:source-unsubscribe' || release.receiptDigest != null) return false;
    if (release.kind === 'prior-controller-closed')
      return review.connectionId !== source && release.nativeStatus === null &&
        (isDeepStrictEqual(release.originalReleaseIntent, intent) ||
         intent.kind === release.kind && intent.currentConnectionId === review.connectionId);
    return release.kind === 'native-unsubscribe' && intent.kind === release.kind &&
      intent.currentConnectionId === source && review.connectionId === source &&
      ['unsubscribed', 'notSubscribed', 'notLoaded'].includes(release.nativeStatus);
  }

  function settleTransfer(transferId, revision, expectedLease, owner) {
    ensureOpen();
    text(transferId, 'transferId');
    safeInteger(revision, 'revision');
    const lease = exactLease(expectedLease);
    if (lease.transferId !== transferId) throw new TypeError('lease transfer differs');
    return runWriteTransaction(() => {
      const state = prepareSettlementState(transferId, revision, lease, 'scope lease or transfer revision changed');
      const complete = state.phase === 'source-subscription-released' && state.pendingEffect === null &&
        state.writer === 'target' && state.writerThreadId === lease.writerThreadId &&
        state.sourceRecovery === 'retained' && plainObject(state.source) &&
        plainObject(state.target) && state.target.threadId === lease.writerThreadId &&
        plainObject(state.continuationTurn) && state.continuationTurn.threadId === lease.writerThreadId &&
        typeof state.continuationTurn.turnId === 'string' && Boolean(state.continuationTurn.turnId.trim()) &&
        plainObject(state.subscriptionRelease) && state.subscriptionRelease.observed === true &&
        state.subscriptionRelease.threadId === state.source.threadId &&
        plainObject(state.verification) && typeof state.verification.release === 'string' &&
        Boolean(state.verification.release.trim());
      if (!complete) reject('TRANSFER_NOT_SETTLEABLE', 'transfer has not reached a verified released shape');
      if (Object.hasOwn(state, 'ownerDecision') || owner) {
        const original = state.ownerDecision, review = owner?.review;
        if (!review || !original || original.origin !== 'connection-owner' ||
            !isDeepStrictEqual(review.ownerDecision, original) ||
            original.sourceThreadId !== state.source.threadId ||
            (original.pendingInputSha256 ?? null) !== (review.pendingInputSha256 ?? null) ||
            review.authorityRef !== state.authorityRef || review.stateRef !== state.stateRef ||
            review.writerThreadId !== lease.writerThreadId ||
            !ownerReleaseMatches(state, review)) {
          reject('OWNER_REVIEW_REQUIRED', 'owner transfer requires its independently verified adoption');
        }
        text(review.sourceRef, 'review.sourceRef');
        assertSettlementGuard(owner.assertCurrent);
        if (state.subscriptionRelease.kind) {
          const {sourceRef, releaseEvidenceRef, writerFenceEvidenceRef} = review;
          const verified = stateText({...state, ownerSettlement: {sourceRef, releaseEvidenceRef, writerFenceEvidenceRef}});
          database.prepare('UPDATE transfers SET state_json = ? WHERE transfer_id = ?')
            .run(verified.encoded, transferId);
        }
      }
      if (revision === Number.MAX_SAFE_INTEGER) reject('REVISION_EXHAUSTED', 'transfer revision is exhausted');
      const nextRevision = revision + 1;
      const nextToken = token();
      database.prepare(
        'UPDATE transfers SET revision = ?, settled = 1 WHERE transfer_id = ?',
      ).run(nextRevision, transferId);
      database.prepare(
        'UPDATE scopes SET active_transfer_id = NULL, fence_token = ? WHERE scope_ref = ?',
      ).run(nextToken, lease.scopeRef);
      commitSettledOutputs(lease.scopeRef, transferId, lease.writerThreadId, state);
      releaseReservedOutputs(lease.scopeRef, transferId);
      return immutable({revision: nextRevision, scope: {
        scopeRef: lease.scopeRef,
        writerThreadId: lease.writerThreadId,
        activeTransferId: null,
        token: nextToken,
      }});
    });
  }

  function settleFailedTransfer(transferId, revision, expectedLease, reconciliation, assertCurrent) {
    // Effect/authority verification belongs to the caller. This transaction
    // only closes an exactly observed failed source lease, retaining its history.
    ensureOpen();
    text(transferId, 'transferId');
    safeInteger(revision, 'revision');
    const lease = exactLease(expectedLease);
    if (lease.transferId !== transferId) throw new TypeError('lease transfer differs');
    const receipt = immutable(reconciliation);
    return runWriteTransaction(() => {
      const state = prepareSettlementState(transferId, revision, lease, 'scope lease or transfer revision changed');
      const targetId = state.target?.threadId ?? null;
      if (!['held', 'reconciliation-required'].includes(state.phase) || state.pendingEffect !== null ||
          state.writer !== 'source' || state.writerThreadId !== lease.writerThreadId ||
          state.source?.threadId !== lease.writerThreadId || state.sourceRecovery !== 'retained' ||
          state.continuationTurn !== null || !plainObject(state.failure) ||
          state.failure.writerTransferred !== false || state.failure.targetThreadId !== targetId ||
          !plainObject(receipt) || receipt.kind !== 'failed-transfer' ||
          receipt.originalPhase !== state.phase || receipt.originalPendingEffect !== state.pendingEffect ||
          !isDeepStrictEqual(receipt.originalFailure, state.failure) ||
          !plainObject(receipt.connection) || !plainObject(receipt.evidenceRefs) ||
          typeof receipt.sourceReadDigest !== 'string' || !/^[a-f0-9]{64}$/.test(receipt.sourceReadDigest) ||
          (targetId === null ? receipt.targetReadDigest !== null :
            typeof receipt.targetReadDigest !== 'string' || !/^[a-f0-9]{64}$/.test(receipt.targetReadDigest))) {
        reject('FAILED_TRANSFER_NOT_SETTLEABLE', 'failed source transfer or reconciliation receipt differs');
      }
      for (const key of ['connectionId', 'hostVersion']) text(receipt.connection[key], `reconciliation.connection.${key}`);
      for (const key of ['priorAttempt', 'effects', 'sourceRecovery', 'target']) {
        text(receipt.evidenceRefs[key], `reconciliation.evidenceRefs.${key}`);
      }
      text(receipt.verificationSourceRef, 'reconciliation.verificationSourceRef');
      const owned = Object.hasOwn(state, 'ownerDecision') || Object.hasOwn(receipt, 'ownerDecision');
      if (owned && (!state.ownerDecision || !isDeepStrictEqual(state.ownerDecision, receipt.ownerDecision)))
        reject('OWNER_REVIEW_REQUIRED', 'failed transfer must preserve its original owner');
      // Ordinary transfers can also have a live receiver. Check its activity
      // inside this transaction, before releasing the source lease.
      if (owned || assertCurrent !== undefined) assertSettlementGuard(assertCurrent);
      if (revision === Number.MAX_SAFE_INTEGER) reject('REVISION_EXHAUSTED', 'transfer revision is exhausted');
      const next = stateText({...state, phase: 'failed-source-reconciled',
        expectedLease: lease, observedLease: lease, failedReconciliation: receipt});
      const nextRevision = revision + 1;
      const nextToken = rotatedToken(lease.token);
      database.prepare('UPDATE transfers SET revision = ?, state_json = ?, settled = 1 WHERE transfer_id = ?')
        .run(nextRevision, next.encoded, transferId);
      database.prepare('UPDATE scopes SET active_transfer_id = NULL, fence_token = ? WHERE scope_ref = ?')
        .run(nextToken, lease.scopeRef);
      releaseReservedOutputs(lease.scopeRef, transferId);
      return immutable({revision: nextRevision, scope: {scopeRef: lease.scopeRef,
        writerThreadId: lease.writerThreadId, activeTransferId: null, token: nextToken}});
    });
  }

  // External MCP sources have no subscription on the target's owned transport.
  // Keep this terminal shape distinct from native unsubscribe and old records.
  // Semantic acceptance and actual effect/resource verification belong to the
  // caller; this transaction only settles its exact observed cooperative lease.
  function settleExternal(transferId, revision, expectedLease) {
    ensureOpen();
    text(transferId, 'transferId'); safeInteger(revision, 'revision');
    const lease = exactLease(expectedLease);
    if (lease.transferId !== transferId) throw new TypeError('lease transfer differs');
    return runWriteTransaction(() => {
      const state = prepareSettlementState(transferId, revision, lease, 'external transfer lease or revision changed');
      const targetId = state.target?.threadId;
      const complete = state.kind === 'external-source-handoff/v1' && state.phase === 'external-completed' &&
        !receiverReviewRequired(state) &&
        state.pendingEffect === null && state.writer === 'target' && state.writerThreadId === targetId &&
        targetId === lease.writerThreadId && state.sourceRecovery === 'controller-owned' &&
        state.source?.kind === 'codex-mcp-request-metadata' &&
        state.source.threadId === state.source.sessionTreeId && state.source.threadId !== targetId &&
        state.release?.kind === 'cooperative-duty-release' &&
        state.release.sourceThreadId === state.source.threadId && state.release.callId === state.source.callId &&
        state.release.epoch === state.basis?.epoch &&
        state.firstContinuation?.threadId === targetId && state.firstContinuation.terminal === 'completed' &&
        state.postReleaseTurn?.threadId === targetId && state.postReleaseTurn.terminal === 'completed' &&
        state.postReleaseTurn.observedAfterRelease === true &&
        state.postReleaseTurn.turnId !== state.firstContinuation.turnId &&
        Array.isArray(state.postReleaseTurn.events) && state.postReleaseTurn.events.length > 0 &&
        state.nativeClosed?.closed === true && state.nativeClosed.exitCode === 0 && state.nativeClosed.forced === false;
      if (!complete) reject('EXTERNAL_TRANSFER_NOT_SETTLEABLE', 'external source release, continuation or resources are unverified');
      for (const key of ['prepare', 'targetCreated', 'commit', 'release', 'result', 'closed']) text(state.verification?.[key], `verification.${key}`);
      for (const value of [state.source.callId, state.source.turnId, state.firstContinuation.turnId, state.postReleaseTurn.turnId]) text(value, 'external identity');
      if (revision === Number.MAX_SAFE_INTEGER) reject('REVISION_EXHAUSTED', 'transfer revision is exhausted');
      const nextRevision = revision + 1, nextToken = rotatedToken(lease.token);
      database.prepare('UPDATE transfers SET revision = ?, settled = 1 WHERE transfer_id = ?').run(nextRevision, transferId);
      database.prepare('UPDATE scopes SET active_transfer_id = NULL, fence_token = ? WHERE scope_ref = ?').run(nextToken, lease.scopeRef);
      commitSettledOutputs(lease.scopeRef, transferId, lease.writerThreadId, state);
      releaseReservedOutputs(lease.scopeRef, transferId);
      return immutable({revision: nextRevision, scope: {scopeRef: lease.scopeRef,
        writerThreadId: lease.writerThreadId, activeTransferId: null, token: nextToken}});
    });
  }

  function inspectExternalStopped(transferId, scopeRef) {
    const snapshot = read(transferId, scopeRef);
    if (!externalStopped(snapshot.state, snapshot.lease, interruptedCreation(snapshot.state, snapshot.lease))) reject('EXTERNAL_STOPPED_NOT_APPLICABLE', 'external effects or actor closure are not known stopped');
    return snapshot;
  }
  function settleExternalStopped(transferId, revision, expectedLease, reconciliation) {
    ensureOpen(); text(transferId, 'transferId'); safeInteger(revision, 'revision');
    const lease = exactLease(expectedLease), receipt = immutable(reconciliation);
    if (lease.transferId !== transferId) throw new TypeError('lease transfer differs');
    return runWriteTransaction(() => {
      const state = prepareSettlementState(transferId, revision, lease, 'external stopped lease changed');
      const created = interruptedCreation(state, lease);
      if (!externalStopped(state, lease, created) || receipt.kind !== 'external-known-stopped' ||
          (receiverReviewRequired(state)
            ? typeof receipt.receiverChangeSourceRef !== 'string' || !receipt.receiverChangeSourceRef.trim() ||
              receipt.receiverChangeSourceRef.length > 4096 || receipt.receiverChangeSourceRef.includes('\0')
            : Object.hasOwn(receipt, 'receiverChangeSourceRef')) ||
          (created ? !isDeepStrictEqual(receipt.originalPendingEffect, state.pendingEffect) ||
            receipt.currentBasis?.inputComplete !== true || receipt.currentBasis.paused !== false ||
            receipt.currentBasis.recoveryRequired !== false ||
            receipt.currentBasis.sourceThreadId !== state.source.threadId ||
            receipt.currentBasis.sourceTurnId !== receipt.currentSource?.turnId :
            Object.hasOwn(receipt, 'originalPendingEffect')) ||
          receipt.recordRevision !== revision || receipt.recordSha256 !== stateDigest(state) ||
          receipt.leaseSha256 !== stateDigest(lease) || receipt.originalPhase !== state.phase ||
          !isDeepStrictEqual(receipt.originalFailure, state.failure) ||
          receipt.originalDeadlineMs !== state.plan?.deadlineMs ||
          receipt.currentSource?.kind !== 'codex-mcp-request-metadata' ||
          receipt.currentSource?.threadId !== state.source.threadId ||
          receipt.currentSource.sessionTreeId !== state.source.threadId ||
          receipt.decision !== 'allow') reject('EXTERNAL_STOPPED_NOT_APPLICABLE', 'stopped reconciliation differs from exact original evidence');
      for (const key of ['turnId', 'callId']) text(receipt.currentSource[key], 'currentSource.' + key);
      for (const key of ['epoch', 'authorityRef', 'snapshotRef', 'protectedInputsDigest']) text(receipt.currentBasis?.[key], 'currentBasis.' + key);
      safeInteger(receipt.currentBasis.revision, 'currentBasis.revision');
      for (const key of ['sourceRef', 'observationSha256', 'decisionEvidence']) text(receipt[key], 'reconciliation.' + key);
      if (![receipt.observationSha256, receipt.decisionEvidence, receipt.currentBasis.snapshotRef,
        receipt.currentBasis.protectedInputsDigest].every(value => /^[a-f0-9]{64}$/.test(value))) {
        reject('EXTERNAL_STOPPED_NOT_APPLICABLE', 'reconciliation evidence hashes are invalid');
      }
      if (revision === Number.MAX_SAFE_INTEGER) reject('REVISION_EXHAUSTED', 'transfer revision is exhausted');
      const next = stateText({...state, ...(created ? {target: created, pendingEffect: null} : {}),
        phase: 'external-source-retained', reconciliation: receipt});
      const nextRevision = revision + 1, nextToken = rotatedToken(lease.token);
      database.prepare('UPDATE transfers SET revision = ?, state_json = ?, settled = 1 WHERE transfer_id = ?')
        .run(nextRevision, next.encoded, transferId);
      database.prepare('UPDATE scopes SET active_transfer_id = NULL, fence_token = ? WHERE scope_ref = ?').run(nextToken, lease.scopeRef);
      releaseReservedOutputs(lease.scopeRef, transferId);
      return immutable({revision: nextRevision, scope: {scopeRef: lease.scopeRef,
        writerThreadId: lease.writerThreadId, activeTransferId: null, token: nextToken}});
    });
  }

  function close() {
    if (closed) return;
    database.close();
    closed = true;
  }

  function inspectExternalStoppedTarget(transferId, scopeRef) {
    const snapshot = read(transferId, scopeRef);
    if (!externalStoppedTarget(snapshot.state, snapshot.lease)) reject('EXTERNAL_TARGET_NOT_SETTLEABLE', 'target identity, original actor closure or dispatch evidence is unavailable');
    return snapshot;
  }
  function settleExternalStoppedTarget(transferId, revision, expectedLease, reconciliation) {
    ensureOpen(); text(transferId, 'transferId'); safeInteger(revision, 'revision');
    const lease = exactLease(expectedLease), receipt = immutable(reconciliation);
    return runWriteTransaction(() => {
      const state = prepareSettlementState(transferId, revision, lease, 'target recovery lease changed');
      const current = receipt.currentSource;
      if (!externalStoppedTarget(state, lease) || receipt.kind !== 'external-known-stopped-target' ||
          receiverReviewRequired(state) && (typeof receipt.receiverChangeSourceRef !== 'string' || !receipt.receiverChangeSourceRef.trim()) ||
          state.writer === 'source' && receipt.writerDisposition !== 'source-current' ||
          receipt.recordRevision !== revision || receipt.recordSha256 !== stateDigest(state) || receipt.leaseSha256 !== stateDigest(lease) ||
          receipt.originalStateEvidence !== receipt.recordSha256 || !Number.isSafeInteger(receipt.recoveryDeadlineMs) ||
          receipt.recoveryDeadlineMs <= Date.now() || receipt.recoveryDeadlineMs > Date.now() + 300000 ||
          receipt.originalDeadlineMs !== state.plan.deadlineMs || !isDeepStrictEqual(receipt.originalFailure, state.failure) ||
          current?.kind !== 'codex-mcp-request-metadata' || current.threadId !== state.source.threadId || current.sessionTreeId !== current.threadId ||
          receipt.decision !== 'allow' || !['source-current', 'target-retained'].includes(receipt.writerDisposition) ||
          receipt.currentBasis?.inputComplete !== true || receipt.currentBasis.paused !== false || receipt.currentBasis.recoveryRequired !== false ||
          receipt.scopeBinding?.scopeRef !== state.scopeRef || receipt.scopeBinding.sourceThreadId !== current.threadId ||
          receipt.scopeBinding.scopeRef !== stateDigest({threadId: current.threadId, cwd: receipt.scopeBinding.cwd, scope: receipt.scopeBinding.requestedScope}) ||
          receipt.readerClosed?.closed !== true || receipt.readerClosed.receiverCheck !== 'unchanged' ||
          receipt.readerClosed.primaryProcessClosed !== true ||
          receipt.readerClosed.exitObserved !== true || receipt.readerClosed.closeObserved !== true ||
          receipt.readerClosed.forced !== false || receipt.readerClosed.exitCode !== 0 || receipt.readerClosed.signal !== null ||
          receipt.readerClosed.recoveryRequired !== false || receipt.readerClosed.terminationAttempt !== null) reject('EXTERNAL_TARGET_NOT_SETTLEABLE', 'target recovery receipt does not bind the observed state');
      for (const key of ['turnId', 'callId']) text(current[key], 'currentSource.' + key);
      text(receipt.scopeBinding.requestedScope, 'scopeBinding.requestedScope');
      if (!pathModule.isAbsolute(text(receipt.scopeBinding.cwd, 'scopeBinding.cwd'))) reject('EXTERNAL_TARGET_NOT_SETTLEABLE', 'scope cwd must be absolute');
      for (const key of ['epoch', 'authorityRef', 'snapshotRef', 'protectedInputsDigest']) text(receipt.currentBasis[key], 'currentBasis.' + key);
      safeInteger(receipt.currentBasis.revision, 'currentBasis.revision'); text(receipt.sourceRef, 'sourceRef');
      for (const key of ['observationSha256', 'decisionEvidence', 'materialSha256', 'nativeFactsSha256', 'originalStateEvidence']) {
        if (!/^[a-f0-9]{64}$/.test(receipt[key] || '')) reject('EXTERNAL_TARGET_NOT_SETTLEABLE', 'target recovery evidence digest is invalid');
      }
      if (revision === Number.MAX_SAFE_INTEGER) reject('REVISION_EXHAUSTED', 'transfer revision is exhausted');
      const hadTransferredWriter = state.writer === 'target';
      const writerThreadId = receipt.writerDisposition === 'source-current' ? current.threadId : state.target.threadId;
      const next = stateText({...state, phase: 'external-target-reconciled',
        writer: receipt.writerDisposition === 'source-current' ? 'source' : 'target', writerThreadId,
        sourceRecovery: receipt.writerDisposition === 'source-current' ? 'current-source' : state.sourceRecovery,
        pendingEffect: null, reconciliation: {...receipt, originalWriter: state.writer,
          originalPendingEffect: state.pendingEffect, originalSourceRecovery: state.sourceRecovery, originalPhase: state.phase}});
      const nextRevision = revision + 1, nextToken = rotatedToken(lease.token);
      database.prepare('UPDATE transfers SET revision = ?, state_json = ?, settled = 1 WHERE transfer_id = ?')
        .run(nextRevision, next.encoded, transferId);
      database.prepare('UPDATE scopes SET writer_thread_id = ?, active_transfer_id = NULL, fence_token = ? WHERE scope_ref = ?')
        .run(writerThreadId, nextToken, lease.scopeRef);
      if (hadTransferredWriter) commitSettledOutputs(lease.scopeRef, transferId, writerThreadId, state);
      releaseReservedOutputs(lease.scopeRef, transferId);
      return immutable({revision: nextRevision, scope: {scopeRef: lease.scopeRef, writerThreadId, activeTransferId: null, token: nextToken}});
    });
  }

  if (readOnly) return Object.freeze({readScope, readScopeTransfer, listScopes, summarizeOwnership, inspectSourceBindings, read, close});
  return Object.freeze({bindScope, readScope, readScopeTransfer, listScopes, summarizeOwnership, inspectSourceBindings, claimScope, begin, beginFromScope, beginWithScope, compareAndSet, read, settle, settleOwnerTransfer, settleFailedTransfer, settleExternal,
    inspectExternalStopped, settleExternalStopped, inspectExternalStoppedTarget, settleExternalStoppedTarget, close});
}

module.exports = {openCarrierRecorder, CarrierRecorderError, workspaceWriteResumeParams, verifiedIntakeTurns, receiverReviewRequired};
