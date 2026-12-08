import base64
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[2]
RECORDER = ROOT / "runtime" / "carrier-recorder.cjs"
PLUGIN_RECORDER = ROOT / "plugins" / "yiyuan-accord-codex" / "runtime" / "carrier-recorder.cjs"


RUNNER = r"""
'use strict';
const fs = require('node:fs');
const request = JSON.parse(Buffer.from(process.argv[2], 'base64').toString('utf8'));
const {openCarrierRecorder} = require(request.module);
function reply(value) { process.stdout.write(JSON.stringify({ok: true, value})); }
try {
  if (request.action === 'create') {
    const recorder = openCarrierRecorder({path: request.path, create: true, busyTimeoutMs: 3000});
    const value = recorder.bindScope(request.scopeRef, request.writerThreadId);
    recorder.close(); reply(value);
  } else if (request.action === 'open') {
    const recorder = openCarrierRecorder({path: request.path, busyTimeoutMs: 3000});
    recorder.close(); reply({opened: true});
  } else if (request.action === 'bind') {
    const recorder = openCarrierRecorder({path: request.path, busyTimeoutMs: 3000});
    const value = recorder.bindScope(request.scopeRef, request.writerThreadId);
    recorder.close(); reply(value);
  } else if (request.action === 'scope') {
    const recorder = openCarrierRecorder({path: request.path, busyTimeoutMs: 3000,
      ...(request.readOnly ? {readOnly: true} : {})});
    if (request.readOnly && 'bindScope' in recorder) throw new Error('reader exposes a write method');
    const value = recorder.readScope(request.scopeRef);
    recorder.close(); reply(value);
  } else if (request.action === 'claim' || request.action === 'waitClaim') {
    if (request.action === 'waitClaim') {
      const until = Date.now() + 5000;
      while (!fs.existsSync(request.gate) && Date.now() < until) {
        Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10);
      }
      if (!fs.existsSync(request.gate)) throw new Error('gate timeout');
    }
    const recorder = openCarrierRecorder({path: request.path, busyTimeoutMs: 3000});
    const value = recorder.claimScope(request.scopeRef, request.expectedScope);
    recorder.close(); reply(value);
  } else if (request.action === 'begin' || request.action === 'waitBegin') {
    if (request.action === 'waitBegin') {
      const until = Date.now() + 5000;
      while (!fs.existsSync(request.gate) && Date.now() < until) {
        Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10);
      }
      if (!fs.existsSync(request.gate)) throw new Error('gate timeout');
    }
    const recorder = openCarrierRecorder({path: request.path, busyTimeoutMs: 3000});
    const value = request.withScope
      ? recorder.beginWithScope(request.transferId, request.planDigest, request.state)
      : recorder.begin(request.transferId, request.planDigest, request.state);
    recorder.close(); reply(value);
  } else if (request.action === 'read') {
    const recorder = openCarrierRecorder({path: request.path, busyTimeoutMs: 3000});
    const value = recorder.read(request.transferId, request.scopeRef);
    recorder.close(); reply(value);
  } else if (request.action === 'cas') {
    const recorder = openCarrierRecorder({path: request.path, busyTimeoutMs: 3000});
    const value = recorder.compareAndSet(
      request.transferId, request.revision, request.state, request.lease,
    );
    recorder.close(); reply(value);
  } else if (['settleFailed', 'waitSettleFailed', 'failSettlement'].includes(request.action)) {
    if (request.action === 'waitSettleFailed') {
      const until = Date.now() + 5000;
      while (!fs.existsSync(request.gate) && Date.now() < until) {
        Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10);
      }
      if (!fs.existsSync(request.gate)) throw new Error('gate timeout');
    }
    const recorder = openCarrierRecorder({path: request.path, busyTimeoutMs: 3000});
    if (request.action === 'failSettlement') {
      // Install after opening, then fail the second statement in the actual
      // transaction. Remove this test-only trigger before reopen validation.
      const {DatabaseSync} = require('node:sqlite');
      const fault = new DatabaseSync(request.path);
      fault.exec("CREATE TRIGGER fail_scope_update BEFORE UPDATE ON scopes BEGIN SELECT RAISE(ABORT, 'fixture scope fault'); END");
      let error;
      try { recorder.settleFailedTransfer(request.transferId, request.revision, request.lease, request.receipt); }
      catch (e) { error = {code: e.code, message: e.message}; }
      finally {fault.exec('DROP TRIGGER fail_scope_update');fault.close();recorder.close();}
      reply({error});
    } else {
      const value = recorder.settleFailedTransfer(request.transferId, request.revision, request.lease, request.receipt);
      recorder.close(); reply(value);
    }
  } else if (request.action === 'settle') {
    const recorder = openCarrierRecorder({path: request.path, busyTimeoutMs: 3000});
    const value = recorder.settle(request.transferId, request.revision, request.lease);
    recorder.close(); reply(value);
  } else if (request.action === 'churn') {
    const until = Date.now() + 5000;
    while (!fs.existsSync(request.gate) && Date.now() < until) {
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10);
    }
    const recorder = openCarrierRecorder({path: request.path, busyTimeoutMs: 3000});
    let snapshot = recorder.read(request.transferId, request.scopeRef);
    for (let index = 0; index < request.count; index += 1) {
      const state = {...snapshot.state, phase: `concurrent-${index}`};
      const committed = recorder.compareAndSet(
        request.transferId, snapshot.revision, state, snapshot.lease,
      );
      snapshot = {revision: committed.revision, state, lease: committed.lease};
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 1);
    }
    recorder.close(); reply({revision: snapshot.revision});
  } else if (request.action === 'observeMany') {
    const until = Date.now() + 5000;
    while (!fs.existsSync(request.gate) && Date.now() < until) {
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10);
    }
    let revision = -1;
    for (let index = 0; index < request.count; index += 1) {
      const recorder = openCarrierRecorder({path: request.path, busyTimeoutMs: 3000});
      revision = recorder.read(request.transferId, request.scopeRef).revision;
      recorder.close();
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 1);
    }
    reply({revision});
  } else if (request.action === 'rawCrash') {
    const {DatabaseSync} = require('node:sqlite');
    const database = new DatabaseSync(request.path, {timeout: 3000, allowExtension: false});
    database.exec('BEGIN IMMEDIATE');
    database.prepare('UPDATE transfers SET revision = ? WHERE transfer_id = ?').run(
      request.revision, request.transferId,
    );
    process.exit(17);
  } else {
    throw new Error('unknown action');
  }
} catch (error) {
  process.stdout.write(JSON.stringify({
    ok: false, code: error.code || null, name: error.name, message: error.message,
  }));
}
"""


class CarrierRecorderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="accord-carrier-recorder-")
        self.root = Path(self.temp.name)
        self.runner = self.root / "runner.cjs"
        self.runner.write_text(textwrap.dedent(RUNNER), encoding="utf-8")
        self.db = self.root / "recorder.sqlite"

    def tearDown(self):
        self.temp.cleanup()

    def test_initialization_owns_statements_and_failed_close_is_not_idempotent_success(self):
        script = r"""
const assert=require('node:assert/strict'),path=require('node:path'),sqlite=require('node:sqlite');
const Real=sqlite.DatabaseSync,api=require(process.argv[1]),rows=[];
for(const mode of ['scope','transfer','scope-close','validation-close','retry-close','normal']){
 const file=path.join(process.argv[2],mode+'.sqlite');
 const seed=api.openCarrierRecorder({path:file,create:true});seed.close();
 const handles=[],errors=[];
 class Controlled extends Real{
  constructor(file,options){super(file,options);this.readonly=options.readOnly===true;this.calls=0;this.closed=false;handles.push(this);}
  prepare(sql){
   if(mode==='validation-close'&&this.readonly)throw Object.assign(Error('validation fixture'),{code:'INJECTED_VALIDATION'});
   if(!this.readonly&&((mode.startsWith('scope')&&sql.endsWith('FROM scopes WHERE scope_ref = ?'))||
      (mode==='transfer'&&sql.endsWith('FROM transfers WHERE transfer_id = ?'))))
    throw Object.assign(Error('statement fixture'),{code:'STATEMENT_FAILED'});
   return super.prepare(sql);
  }
  close(){this.calls++;
   if((mode==='scope-close'&&!this.readonly)||(mode==='validation-close'&&this.readonly)||
      (mode==='retry-close'&&!this.readonly&&this.calls===1))
    throw Object.assign(Error('secret close detail'),{code:'CLOSE_FAILED'});
   super.close();this.closed=true;
  }
 }
 sqlite.DatabaseSync=Controlled;
 try{
  let recorder;
  try{recorder=api.openCarrierRecorder({path:file});}catch(e){errors.push({code:e.code,cleanup:e.recorderCleanup});}
  if(recorder)for(let i=0;i<3;i++){try{recorder.close();}catch(e){errors.push({code:e.code});}}
  const states=handles.map(x=>({readonly:x.readonly,calls:x.calls,closed:x.closed}));
  rows.push({mode,errors,states});
 }finally{
  sqlite.DatabaseSync=Real;
  for(const db of handles)if(!db.closed){Real.prototype.close.call(db);db.closed=true;}
  assert(handles.every(db=>db.closed));
 }
}
console.log(JSON.stringify(rows));
"""
        for index, module in enumerate((RECORDER, PLUGIN_RECORDER)):
            with self.subTest(module=module):
                directory = self.root / str(index); directory.mkdir()
                run = subprocess.run(['node', '-e', script, str(module), str(directory)],
                                     capture_output=True, text=True, encoding='utf-8', timeout=15)
                self.assertEqual(run.returncode, 0, run.stderr)
                for row in json.loads(run.stdout):
                    with self.subTest(mode=row['mode']):
                        states, errors = row['states'], row['errors']
                        self.assertEqual(states[-1]['calls'], 2 if row['mode']=='retry-close' else 1, row)
                        if row['mode'] in ('scope-close', 'validation-close'):
                            self.assertFalse(states[-1]['closed'], row)
                            self.assertEqual(errors[0]['cleanup'], {'state':'close-unverified','code':'CLOSE_FAILED'})
                        else:
                            self.assertTrue(states[-1]['closed'], row)
                        expected = {'scope':'STATEMENT_FAILED','transfer':'STATEMENT_FAILED',
                                    'scope-close':'STATEMENT_FAILED','validation-close':'DATABASE_INVALID',
                                    'retry-close':'CLOSE_FAILED'}
                        self.assertEqual([e['code'] for e in errors], [] if row['mode']=='normal' else [expected[row['mode']]], row)

    def request(self, action, *, check=True, module=RECORDER, **values):
        request = {"action": action, "module": str(module), **values}
        encoded = base64.b64encode(json.dumps(request).encode()).decode()
        completed = subprocess.run(
            ["node", str(self.runner), encoded], cwd=ROOT, text=True,
            capture_output=True, timeout=15, check=False,
        )
        if check:
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue(completed.stdout, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertTrue(result["ok"], result)
            return result["value"]
        return completed

    def encoded_request(self, action, **values):
        request = {"action": action, "module": str(RECORDER), **values}
        return base64.b64encode(json.dumps(request).encode()).decode()

    @staticmethod
    def initial(transfer, scope="scope-a", writer="source", digest=None):
        digest = digest or f"digest-{transfer}"
        return {
            "phase": "prepared",
            "transferId": transfer,
            "planDigest": digest,
            "scopeRef": scope,
            "writer": "source",
            "writerThreadId": writer,
            "sourceRecovery": "retained",
            "source": {"threadId": writer},
            "target": None,
            "continuationTurn": None,
            "pendingEffect": None,
        }

    def create(self, scope="scope-a", writer="source"):
        return self.request(
            "create", path=str(self.db), scopeRef=scope, writerThreadId=writer,
        )

    def test_read_only_recorder_observes_retained_wal_without_checkpointing(self):
        self.create()
        subprocess.run(["node", "-e", """
            const db = new (require('node:sqlite').DatabaseSync)(process.argv[1]);
            db.exec("PRAGMA journal_mode=WAL; UPDATE scopes SET writer_thread_id='recovered'");
            process.exit(0);
            """, str(self.db)], check=True, capture_output=True, timeout=10)
        wal = self.db.with_suffix(".sqlite-wal")
        files = (self.db, wal)
        before = [path.read_bytes() for path in files]
        scope = self.request("scope", path=str(self.db), scopeRef="scope-a", readOnly=True)
        self.assertEqual(scope["writerThreadId"], "recovered")
        self.assertEqual([path.read_bytes() for path in files], before)

    def test_optional_sqlite_unavailable_keeps_entry_usable_and_files_unchanged(self):
        plugin_checkpoint = PLUGIN_RECORDER.with_name("task-checkpoint.cjs")
        missing = self.root / "not-created.sqlite"
        self.db.write_bytes(b"retained input, not a database")
        before = {path.name: path.read_bytes() for path in self.root.iterdir()}
        script = r"""
const [recorderPath, checkpointPath, missingPath, retainedPath, mode] = process.argv.slice(1);
const Module = require('node:module');
const load = Module._load;
let sqliteRequests = 0;
Module._load = function (id, ...args) {
  if (id === 'node:sqlite') {
    sqliteRequests += 1;
    if (mode === 'missing-export') return {};
    throw Object.assign(new Error('fixture: SQLite unavailable'), {code: 'ERR_UNKNOWN_BUILTIN_MODULE'});
  }
  return load.call(this, id, ...args);
};
const {openCarrierRecorder} = require(recorderPath);
const guidance = require(checkpointPath).entryGuidance();
const entrySqliteRequests = sqliteRequests;
const codes = [];
for (const [path, create] of [[missingPath, true], [retainedPath, false]]) {
  try { openCarrierRecorder({path, create}); codes.push('unexpected-success'); }
  catch (error) { codes.push(error.code); }
}
process.stdout.write(JSON.stringify({guidancePresent: Boolean(guidance), entrySqliteRequests, codes}));
"""
        for module in (RECORDER, PLUGIN_RECORDER):
            for mode in ("missing-module", "missing-export"):
                with self.subTest(module=module, mode=mode):
                    completed = subprocess.run(
                        ["node", "-e", script, str(module), str(plugin_checkpoint),
                         str(missing), str(self.db), mode],
                        cwd=ROOT, text=True, capture_output=True, timeout=15,
                    )
                    self.assertEqual(completed.returncode, 0, completed.stderr)
                    self.assertEqual(json.loads(completed.stdout), {
                        "guidancePresent": True, "entrySqliteRequests": 0,
                        "codes": ["SQLITE_UNAVAILABLE", "SQLITE_UNAVAILABLE"],
                    })
                    self.assertEqual(
                        {path.name: path.read_bytes() for path in self.root.iterdir()}, before,
                    )

    def test_two_processes_compete_for_one_scope(self):
        self.assertTrue(self.create()["created"])
        gate = self.root / "start.gate"
        requests = []
        processes = []
        for transfer in ("transfer-one", "transfer-two"):
            state = self.initial(transfer)
            encoded = self.encoded_request(
                "waitBegin", path=str(self.db), gate=str(gate), transferId=transfer,
                planDigest=state["planDigest"], state=state,
            )
            process = subprocess.Popen(
                ["node", str(self.runner), encoded], cwd=ROOT, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            processes.append(process)
            requests.append(transfer)
        gate.write_text("go", encoding="ascii")
        results = []
        for process in processes:
            stdout, stderr = process.communicate(timeout=15)
            self.assertEqual(process.returncode, 0, stderr)
            results.append(json.loads(stdout))
        self.assertTrue(all(result["ok"] for result in results), results)
        created = [result["value"] for result in results if result["value"]["created"]]
        rejected = [result["value"] for result in results if not result["value"]["created"]]
        self.assertEqual(len(created), 1)
        self.assertEqual(len(rejected), 1)
        self.assertEqual(rejected[0], {"created": False, "revision": 0})
        scope = self.request("scope", path=str(self.db), scopeRef="scope-a")
        self.assertIn(scope["activeTransferId"], requests)
        self.assertEqual(scope["writerThreadId"], "source")

    def test_two_processes_claim_one_inactive_scope_only_once(self):
        self.create()
        expected = self.request("scope", path=str(self.db), scopeRef="scope-a")
        gate = self.root / "claim.gate"
        processes = []
        for _ in range(2):
            encoded = self.encoded_request(
                "waitClaim", path=str(self.db), gate=str(gate),
                scopeRef="scope-a", expectedScope=expected,
            )
            processes.append(subprocess.Popen(
                ["node", str(self.runner), encoded], cwd=ROOT, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            ))
        gate.write_text("go", encoding="ascii")
        results = []
        for process in processes:
            stdout, stderr = process.communicate(timeout=15)
            self.assertEqual(process.returncode, 0, stderr)
            results.append(json.loads(stdout))
        successes = [result["value"] for result in results if result["ok"]]
        conflicts = [result for result in results if not result["ok"]]
        self.assertEqual(len(successes), 1, results)
        self.assertEqual(len(conflicts), 1, results)
        self.assertEqual(conflicts[0]["code"], "CLAIM_CONFLICT")
        claimed = successes[0]["scope"]
        self.assertEqual(claimed["scopeRef"], expected["scopeRef"])
        self.assertEqual(claimed["writerThreadId"], expected["writerThreadId"])
        self.assertIsNone(claimed["activeTransferId"])
        self.assertNotEqual(claimed["token"], expected["token"])
        reopened = self.request("scope", path=str(self.db), scopeRef="scope-a")
        self.assertEqual(reopened, claimed)
        stale = self.request(
            "claim", check=False, path=str(self.db), scopeRef="scope-a",
            expectedScope=expected,
        )
        self.assertEqual(json.loads(stale.stdout)["code"], "CLAIM_CONFLICT")

    def test_claim_requires_the_exact_inactive_scope_snapshot(self):
        self.create()
        expected = self.request("scope", path=str(self.db), scopeRef="scope-a")
        cases = (
            ({**expected, "writerThreadId": "other"}, "CLAIM_CONFLICT"),
            ({**expected, "activeTransferId": "transfer"}, None),
            ({**expected, "extra": True}, None),
        )
        for candidate, code in cases:
            with self.subTest(candidate=candidate):
                rejected = self.request(
                    "claim", check=False, path=str(self.db), scopeRef="scope-a",
                    expectedScope=candidate,
                )
                result = json.loads(rejected.stdout)
                self.assertFalse(result["ok"])
                self.assertEqual(result["code"], code)
                if code is None:
                    self.assertEqual(result["name"], "TypeError")
                self.assertEqual(
                    self.request("scope", path=str(self.db), scopeRef="scope-a"), expected,
                )

    def test_claim_refuses_active_transfer_and_preserves_settled_history(self):
        self.create()
        initial_scope = self.request("scope", path=str(self.db), scopeRef="scope-a")
        active_state = self.initial("transfer-active")
        active = self.request(
            "begin", path=str(self.db), transferId="transfer-active",
            planDigest=active_state["planDigest"], state=active_state,
        )
        rejected = self.request(
            "claim", check=False, path=str(self.db), scopeRef="scope-a",
            expectedScope=initial_scope,
        )
        self.assertEqual(json.loads(rejected.stdout)["code"], "SCOPE_BUSY")
        self.assertEqual(
            self.request("scope", path=str(self.db), scopeRef="scope-a"),
            {"scopeRef": "scope-a", "writerThreadId": "source",
             "activeTransferId": "transfer-active", "token": active["lease"]["token"]},
        )

        transferred = {
            **active_state, "phase": "source-subscription-released", "writer": "target",
            "writerThreadId": "target", "target": {"threadId": "target"},
            "continuationTurn": {"threadId": "target", "turnId": "turn-1"},
            "pendingEffect": None, "verification": {"release": "evidence-release"},
            "subscriptionRelease": {"threadId": "source", "observed": True},
        }
        committed = self.request(
            "cas", path=str(self.db), transferId="transfer-active", revision=0,
            state=transferred, lease=active["lease"],
        )
        settled = self.request(
            "settle", path=str(self.db), transferId="transfer-active",
            revision=committed["revision"], lease=committed["lease"],
        )
        history_before = self.request(
            "read", path=str(self.db), transferId="transfer-active", scopeRef="scope-a",
        )
        claimed = self.request(
            "claim", path=str(self.db), scopeRef="scope-a", expectedScope=settled["scope"],
        )["scope"]
        history_after = self.request(
            "read", path=str(self.db), transferId="transfer-active", scopeRef="scope-a",
        )
        self.assertEqual(claimed["writerThreadId"], "target")
        self.assertIsNone(claimed["activeTransferId"])
        self.assertNotEqual(claimed["token"], settled["scope"]["token"])
        self.assertEqual(history_after["revision"], history_before["revision"])
        self.assertEqual(history_after["state"], history_before["state"])
        self.assertEqual(history_after["lease"], {
            "scopeRef": "scope-a", "transferId": None,
            "token": claimed["token"], "writerThreadId": "target",
        })

    def failed_basis(self):
        self.create()
        state = {**self.initial('failed-transfer'), 'phase': 'held', 'failure': {
            'code': 'VERIFICATION_DENIED', 'stage': 'prepare', 'writerTransferred': False,
            'targetThreadId': None, 'targetTurnId': None, 'targetTurnTerminal': False}}
        begun = self.request('begin', path=str(self.db), transferId=state['transferId'],
                             planDigest=state['planDigest'], state=state)
        # Storage-contract fixture only; native effect verification is tested by
        # FailedTransferRecoveryTests using actual handoff execution.
        receipt = {'kind': 'failed-transfer', 'originalPhase': state['phase'],
            'originalFailure': state['failure'], 'originalPendingEffect': None,
            'connection': {'connectionId': 'fixture', 'hostVersion': 'fixture'},
            'sourceReadDigest': 'a' * 64, 'targetReadDigest': None,
            'verificationSourceRef': 'fixture:verification',
            'evidenceRefs': dict.fromkeys(('priorAttempt', 'effects', 'sourceRecovery', 'target'), 'fixture:storage')}
        return state, begun, receipt

    def test_failed_settlement_validates_receipt_and_rolls_back_both_rows_on_fault(self):
        state, begun, receipt = self.failed_basis()
        before = self.request('read', path=str(self.db), transferId=state['transferId'], scopeRef='scope-a')
        scope = self.request('scope', path=str(self.db), scopeRef='scope-a')
        invalid = ({**receipt, 'originalPhase': 'fabricated'},
                   {**receipt, 'originalFailure': {**state['failure'], 'stage': 'different'}},
                   {**receipt, 'originalPendingEffect': {'method': 'turn/start'}},
                   {**receipt, 'sourceReadDigest': 'invalid'},
                   {**receipt, 'evidenceRefs': {**receipt['evidenceRefs'], 'effects': ''}})
        for candidate in invalid:
            with self.subTest(candidate=candidate):
                rejected = self.request('settleFailed', check=False, path=str(self.db),
                    transferId=state['transferId'], revision=begun['revision'], lease=begun['lease'], receipt=candidate)
                self.assertFalse(json.loads(rejected.stdout)['ok'])
                self.assertEqual(self.request('read', path=str(self.db), transferId=state['transferId'], scopeRef='scope-a'), before)
                self.assertEqual(self.request('scope', path=str(self.db), scopeRef='scope-a'), scope)
        fault = self.request('failSettlement', path=str(self.db), transferId=state['transferId'],
                            revision=begun['revision'], lease=begun['lease'], receipt=receipt)
        self.assertIn('fixture scope fault', fault['error']['message'])
        self.assertEqual(self.request('read', path=str(self.db), transferId=state['transferId'], scopeRef='scope-a'), before)
        self.assertEqual(self.request('scope', path=str(self.db), scopeRef='scope-a'), scope)
        connection = sqlite3.connect(self.db)
        try:
            self.assertEqual(connection.execute('SELECT settled FROM transfers').fetchone()[0], 0)
        finally:
            connection.close()

    def test_two_processes_close_one_failed_source_lease_only_once(self):
        state, begun, receipt = self.failed_basis()
        gate = self.root / 'failed-settlement.gate'
        encoded = self.encoded_request('waitSettleFailed', path=str(self.db), gate=str(gate),
            transferId=state['transferId'], revision=begun['revision'], lease=begun['lease'], receipt=receipt)
        processes = [subprocess.Popen(['node', str(self.runner), encoded], cwd=ROOT, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(2)]
        gate.write_text('go', encoding='ascii')
        results = []
        for process in processes:
            stdout, stderr = process.communicate(timeout=15)
            self.assertEqual(process.returncode, 0, stderr)
            results.append(json.loads(stdout))
        self.assertEqual(sum(result['ok'] for result in results), 1, results)
        self.assertEqual(next(r for r in results if not r['ok'])['code'], 'CAS_CONFLICT')
        winner = next(r['value'] for r in results if r['ok'])
        self.assertEqual(winner['scope']['writerThreadId'], 'source')
        self.assertIsNone(winner['scope']['activeTransferId'])
        self.assertNotEqual(winner['scope']['token'], begun['lease']['token'])
        reopened = self.request('read', path=str(self.db), transferId=state['transferId'], scopeRef='scope-a')
        self.assertEqual(reopened['state']['failure'], state['failure'])
        self.assertEqual(reopened['state']['failedReconciliation'], receipt)
        self.assertEqual(reopened['revision'], begun['revision'] + 1)
        rebound = self.request('claim', path=str(self.db), scopeRef='scope-a', expectedScope=winner['scope'])
        self.assertNotEqual(rebound['scope']['token'], winner['scope']['token'])

    def test_cas_fences_stale_revision_and_lease_and_reopens(self):
        self.create()
        initial = self.initial("transfer-a")
        begun = self.request(
            "begin", path=str(self.db), transferId="transfer-a",
            planDigest=initial["planDigest"], state=initial,
        )
        next_state = {**initial, "phase": "writer-transferred", "writer": "target",
                      "writerThreadId": "target", "target": {"threadId": "target"}}
        committed = self.request(
            "cas", path=str(self.db), transferId="transfer-a", revision=0,
            state=next_state, lease=begun["lease"],
        )
        stale_revision = self.request(
            "cas", check=False, path=str(self.db), transferId="transfer-a", revision=0,
            state=next_state, lease=begun["lease"],
        )
        stale_revision_result = json.loads(stale_revision.stdout)
        self.assertFalse(stale_revision_result["ok"])
        self.assertEqual(stale_revision_result["code"], "CAS_CONFLICT")
        stale_lease = self.request(
            "cas", check=False, path=str(self.db), transferId="transfer-a",
            revision=committed["revision"], state=next_state, lease=begun["lease"],
        )
        self.assertEqual(json.loads(stale_lease.stdout)["code"], "CAS_CONFLICT")
        reopened = self.request(
            "read", path=str(self.db), transferId="transfer-a", scopeRef="scope-a",
        )
        self.assertEqual(reopened["revision"], committed["revision"])
        self.assertEqual(reopened["state"], next_state)
        self.assertEqual(reopened["lease"], committed["lease"])

    def test_crash_with_uncommitted_sqlite_transaction_keeps_prior_state(self):
        self.create()
        initial = self.initial("transfer-crash")
        begun = self.request(
            "begin", path=str(self.db), transferId="transfer-crash",
            planDigest=initial["planDigest"], state=initial,
        )
        committed_state = {**initial, "phase": "target-created"}
        committed = self.request(
            "cas", path=str(self.db), transferId="transfer-crash", revision=0,
            state=committed_state, lease=begun["lease"],
        )
        crashed = self.request(
            "rawCrash", check=False, path=str(self.db), transferId="transfer-crash",
            revision=999,
        )
        self.assertEqual(crashed.returncode, 17, crashed.stderr)
        reopened = self.request(
            "read", path=str(self.db), transferId="transfer-crash", scopeRef="scope-a",
        )
        self.assertEqual(reopened["revision"], committed["revision"])
        self.assertEqual(reopened["state"], committed_state)

    def test_concurrent_reopen_observes_only_atomic_cas_snapshots(self):
        self.create()
        initial = self.initial("transfer-concurrent")
        self.request(
            "begin", path=str(self.db), transferId="transfer-concurrent",
            planDigest=initial["planDigest"], state=initial,
        )
        gate = self.root / "validation.gate"
        processes = []
        for action in ("churn", "observeMany"):
            encoded = self.encoded_request(
                action, path=str(self.db), gate=str(gate), count=80,
                transferId="transfer-concurrent", scopeRef="scope-a",
            )
            processes.append(subprocess.Popen(
                ["node", str(self.runner), encoded], cwd=ROOT, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            ))
        gate.write_text("go", encoding="ascii")
        results = []
        for process in processes:
            stdout, stderr = process.communicate(timeout=20)
            self.assertEqual(process.returncode, 0, stderr)
            results.append(json.loads(stdout))
        self.assertTrue(all(result["ok"] for result in results), results)
        final = self.request(
            "read", path=str(self.db), transferId="transfer-concurrent", scopeRef="scope-a",
        )
        self.assertEqual(final["revision"], 80)

    def test_settle_requires_complete_shape_then_allows_next_transfer(self):
        self.create()
        initial = self.initial("transfer-first")
        begun = self.request(
            "begin", path=str(self.db), transferId="transfer-first",
            planDigest=initial["planDigest"], state=initial,
        )
        pending = {
            **initial, "phase": "release-authorized", "writer": "target",
            "writerThreadId": "target", "target": {"threadId": "target"},
            "continuationTurn": {"threadId": "target", "turnId": "turn-1"},
            "pendingEffect": {"method": "thread/unsubscribe"},
            "verification": {"release": "evidence-release"},
        }
        pending_commit = self.request(
            "cas", path=str(self.db), transferId="transfer-first", revision=0,
            state=pending, lease=begun["lease"],
        )
        rejected = self.request(
            "settle", check=False, path=str(self.db), transferId="transfer-first",
            revision=pending_commit["revision"], lease=pending_commit["lease"],
        )
        self.assertEqual(json.loads(rejected.stdout)["code"], "TRANSFER_NOT_SETTLEABLE")
        complete = {
            **pending, "phase": "source-subscription-released", "pendingEffect": None,
            "subscriptionRelease": {"threadId": "source", "observed": True},
        }
        final_commit = self.request(
            "cas", path=str(self.db), transferId="transfer-first",
            revision=pending_commit["revision"], state=complete,
            lease=pending_commit["lease"],
        )
        settled = self.request(
            "settle", path=str(self.db), transferId="transfer-first",
            revision=final_commit["revision"], lease=final_commit["lease"],
        )
        self.assertGreater(settled["revision"], final_commit["revision"])
        self.assertIsNone(settled["scope"]["activeTransferId"])
        self.assertEqual(settled["scope"]["writerThreadId"], "target")
        self.assertNotEqual(settled["scope"]["token"], final_commit["lease"]["token"])
        rebound = self.request(
            "bind", path=str(self.db), scopeRef="scope-a", writerThreadId="target",
        )
        self.assertFalse(rebound["created"])
        second = self.initial("transfer-second", writer="target")
        next_begin = self.request(
            "begin", path=str(self.db), transferId="transfer-second",
            planDigest=second["planDigest"], state=second,
        )
        self.assertTrue(next_begin["created"])
        stale = self.request(
            "cas", check=False, path=str(self.db), transferId="transfer-first",
            revision=final_commit["revision"], state=complete,
            lease=final_commit["lease"],
        )
        self.assertEqual(json.loads(stale.stdout)["code"], "CAS_CONFLICT")
        old = self.request(
            "read", path=str(self.db), transferId="transfer-first", scopeRef="scope-a",
        )
        self.assertEqual(old["state"], complete)
        self.assertEqual(old["lease"], next_begin["lease"])

    def test_unknown_corrupt_and_linked_databases_are_rejected_without_repair(self):
        unknown = self.root / "unknown.sqlite"
        connection = sqlite3.connect(unknown)
        connection.execute("CREATE TABLE unrelated(value TEXT)")
        connection.execute("INSERT INTO unrelated VALUES ('preserve-me')")
        connection.commit()
        connection.close()
        before = hashlib.sha256(unknown.read_bytes()).digest()
        result = self.request("open", check=False, path=str(unknown))
        self.assertEqual(json.loads(result.stdout)["code"], "SCHEMA_UNKNOWN")
        self.assertEqual(hashlib.sha256(unknown.read_bytes()).digest(), before)

        corrupt = self.root / "corrupt.sqlite"
        corrupt.write_bytes(b"not a sqlite database\x00preserve")
        before = hashlib.sha256(corrupt.read_bytes()).digest()
        result = self.request("open", check=False, path=str(corrupt))
        self.assertEqual(json.loads(result.stdout)["code"], "DATABASE_INVALID")
        self.assertEqual(hashlib.sha256(corrupt.read_bytes()).digest(), before)

        invalid_rows = self.root / "invalid-rows.sqlite"
        self.request(
            "create", path=str(invalid_rows), scopeRef="scope-invalid",
            writerThreadId="source",
        )
        connection = sqlite3.connect(invalid_rows)
        connection.execute(
            "UPDATE scopes SET fence_token = '' WHERE scope_ref = 'scope-invalid'"
        )
        connection.commit()
        connection.close()
        result = self.request("open", check=False, path=str(invalid_rows))
        self.assertEqual(json.loads(result.stdout)["code"], "CORRUPT_RECORD")
        moved = self.root / "invalid-rows-moved.sqlite"
        os.replace(invalid_rows, moved)
        self.assertTrue(moved.is_file())

        self.create()
        linked = self.root / "linked.sqlite"
        os.link(self.db, linked)
        before = hashlib.sha256(self.db.read_bytes()).digest()
        result = self.request("open", check=False, path=str(linked))
        self.assertEqual(json.loads(result.stdout)["code"], "DATABASE_PATH_UNSAFE")
        self.assertEqual(hashlib.sha256(self.db.read_bytes()).digest(), before)

    def test_create_is_exclusive_and_root_shares_packaged_implementation(self):
        self.create()
        result = self.request(
            "create", check=False, path=str(self.db), scopeRef="scope-a",
            writerThreadId="source",
        )
        self.assertEqual(json.loads(result.stdout)["code"], "DATABASE_EXISTS")
        subprocess.run([
            "node", "-e",
            "if (require(process.argv[1]) !== require(process.argv[2])) process.exit(1);",
            str(RECORDER), str(PLUGIN_RECORDER),
        ], check=True, capture_output=True, text=True, timeout=10)


class ExternalTargetSettlementTests(unittest.TestCase):
    def test_typed_target_settlement_is_atomic_fenced_and_preserves_history(self):
        script = r'''
const {openCarrierRecorder}=require(process.argv[1]);
const {DatabaseSync}=require('node:sqlite');
const crypto=require('node:crypto'),mode=process.argv[3];
const sourceIntake=mode.startsWith('source-intake');
const hash=x=>crypto.createHash('sha256').update(JSON.stringify(x)).digest('hex');
const source={kind:'codex-mcp-request-metadata',threadId:'source',sessionTreeId:'source',turnId:'old-turn',callId:'old-call'};
const scopeBinding={requestedScope:'bounded-work',cwd:process.cwd(),sourceThreadId:'source'};
scopeBinding.scopeRef=hash({threadId:'source',cwd:scopeBinding.cwd,scope:scopeBinding.requestedScope});
const plan={scopeRef:scopeBinding.scopeRef,cwd:process.cwd(),deadlineMs:100,intake:'Read the fixed intake without changing the task.'},basis={epoch:'old'};
if(mode.startsWith('source-intake-policy'))plan.sandbox='workspace-write';
const closed={closed:true,primaryProcessClosed:true,exitObserved:true,closeObserved:true,exitCode:0,
 forced:false,signal:null,pid:12345,recoveryRequired:false,terminationAttempt:null}; // Fixture facts, not a live process claim.
const r=openCarrierRecorder({path:process.argv[2],create:true});r.bindScope(scopeBinding.scopeRef,'source');
const initial={kind:'external-source-handoff/v1',transferId:'transfer',scopeRef:scopeBinding.scopeRef,plan,source,basis,
 planDigest:hash({plan,source,basis}),writer:'source',writerThreadId:'source',phase:'prepared'};
const begun=r.begin('transfer',initial.planDigest,initial);
const pending={kind:'native-request',method:'turn/start',params:{threadId:'target'},
 requestRef:{connectionId:'owned-connection',method:'turn/start',requestId:'missing-ack'}};
const state={...initial,phase:'held',writer:'target',writerThreadId:'target',target:{threadId:'target'},
 connection:{connectionId:'owned-connection',hostVersion:'fixture'},turnStarts:2,sourceRecovery:'retained',
 failure:{code:'ACK_LOST',priorPhase:'writer-transferred'},pendingEffect:pending,nativeClosed:{...closed}};
if(sourceIntake){
 Object.assign(state,{phase:'cancelled-held',writer:'source',writerThreadId:'source',turnStarts:1,pendingEffect:null,
  failure:{code:'execution-stopped',cancelReason:'User paused the fixed attempt.',closureError:null,priorPhase:'awaiting-intake-review'},
  intake:{threadId:'target',turnId:'intake-turn',terminal:'completed',output:'Fixed intake completed.',observedAfterRelease:false,
   events:[{method:'item/completed',threadId:'target',turnId:'intake-turn',itemType:'agentMessage'}]},
  lastNativeReceipt:{method:'turn/start',response:{turn:{id:'intake-turn'}},request:{kind:'native-request',sequence:1,method:'turn/start',
   params:{threadId:'target',input:[{type:'text',text:plan.intake}],sandboxPolicy:{type:'readOnly'}},
   requestRef:{connectionId:'owned-connection',hostVersion:'fixture',method:'turn/start',requestId:'intake-request'}}}});
 if(mode==='source-intake-wrong-thread')state.intake.threadId='other-target';
 if(mode==='source-intake-wrong-turn')state.intake.turnId='other-turn';
 if(mode==='source-intake-missing-receipt')delete state.lastNativeReceipt;
 if(mode==='source-intake-wrong-receipt-method')state.lastNativeReceipt.method='thread/start';
 if(mode==='source-intake-wrong-request-method')state.lastNativeReceipt.request.method='thread/start';
 if(mode==='source-intake-wrong-receipt-thread')state.lastNativeReceipt.request.params.threadId='other-target';
 if(mode==='source-intake-wrong-receipt-turn')state.lastNativeReceipt.response.turn.id='other-turn';
 if(mode==='source-intake-wrong-connection')state.lastNativeReceipt.request.requestRef.connectionId='other-connection';
 if(mode==='source-intake-wrong-host-version')state.lastNativeReceipt.request.requestRef.hostVersion='other-version';
 if(mode==='source-intake-wrong-policy')state.lastNativeReceipt.request.params.sandboxPolicy={type:'workspaceWrite'};
 if(mode==='source-intake-extra-turn')state.turnStarts=2;
 if(mode==='source-intake-pending')state.pendingEffect={kind:'native-turn',threadId:'target',turnId:'intake-turn',purpose:'intake'};
 if(mode==='source-intake-first-continuation')state.firstContinuation={threadId:'target',turnId:'business-turn',terminal:'completed'};
 if(mode==='source-intake-stopped-turn')state.stoppedTurn={threadId:'target',turnId:'business-turn',purpose:'first-continuation',terminal:'interrupted'};
 if(mode==='source-intake-post-release')state.postReleaseTurn={threadId:'target',turnId:'business-turn',terminal:'completed'};
 if(mode==='source-intake-release')state.release={kind:'cooperative-duty-release',sourceThreadId:'source'};
 if(mode==='source-intake-committed')state.verification={commit:'fixture-prior-commit'};
 if(mode==='source-intake-incomplete-terminal')state.intake.terminal='interrupted';
 if(mode==='source-intake-wrong-phase')state.failure.priorPhase='writer-transferred';
 if(mode.startsWith('source-intake-policy')){
  state.failure.priorPhase='write-policy-transition';state.verification={writePrepare:'independent-write-prepare'};
  state.priorNative={connection:{...state.connection},closure:{...closed},intakeReceipt:structuredClone(state.lastNativeReceipt)};
  state.connection={connectionId:'replacement-connection',hostVersion:'fixture'};
  if(mode!=='source-intake-policy-no-resume'){
   const ref={connectionId:'replacement-connection',hostVersion:'fixture',method:'thread/resume',requestId:'resume-request'};
   const sandbox={type:'readOnly'};
   state.lastNativeReceipt={method:'thread/resume',response:{thread:{id:'target',ephemeral:false},sandbox},
    request:{kind:'native-request',method:'thread/resume',requestRef:ref,params:{threadId:'target',excludeTurns:true,
     sandbox:'workspace-write',approvalPolicy:'never',config:{'sandbox_workspace_write.writable_roots':[],
      'sandbox_workspace_write.network_access':false,'sandbox_workspace_write.exclude_tmpdir_env_var':true,
      'sandbox_workspace_write.exclude_slash_tmp':true}}}};
   state.writePolicy={sandbox,resumeRequest:ref};
  }
  if(mode==='source-intake-policy-old-forced')state.priorNative.closure.forced=true;
  if(mode==='source-intake-policy-old-unknown')state.priorNative.closure.closeObserved=false;
  if(mode==='source-intake-policy-new-forced')state.nativeClosed.forced=true;
  if(mode==='source-intake-policy-new-unknown')state.nativeClosed.exitObserved=false;
  if(mode==='source-intake-policy-same-connection')state.connection.connectionId='owned-connection';
  if(mode==='source-intake-policy-host-change')state.connection.hostVersion='different-host';
  if(mode==='source-intake-policy-missing-intake')delete state.priorNative.intakeReceipt;
  if(mode==='source-intake-policy-wrong-intake')state.priorNative.intakeReceipt.request.requestRef.connectionId='other';
  if(mode==='source-intake-policy-wrong-resume')state.lastNativeReceipt.request.params.threadId='other';
  if(mode==='source-intake-policy-wrong-response')state.lastNativeReceipt.response.thread.id='other';
  if(mode==='source-intake-policy-ephemeral')state.lastNativeReceipt.response.thread.ephemeral=true;
  if(mode==='source-intake-policy-wrong-connection')state.lastNativeReceipt.request.requestRef.connectionId='other';
  if(mode==='source-intake-policy-wrong-pointer')state.writePolicy.resumeRequest={...state.writePolicy.resumeRequest,requestId:'other'};
  if(mode==='source-intake-policy-pending-resume')state.pendingEffect={...state.lastNativeReceipt.request};
  if(mode==='source-intake-policy-pending-start')state.pendingEffect={kind:'owned-native-start'};
  if(mode==='source-intake-policy-extra-turn')state.turnStarts=2;
  if(mode==='source-intake-policy-committed')state.verification.commit='prior-commit';
 }
}
if(mode==='forced')state.nativeClosed.forced=true;
if(mode==='unknown-resource')state.nativeClosed.closeObserved=false;
const moved=r.compareAndSet('transfer',begun.revision,state,begun.lease);
let exact=r.read('transfer',scopeBinding.scopeRef);
const receipt={kind:'external-known-stopped-target',recordRevision:exact.revision,recordSha256:hash(exact.state),leaseSha256:hash(exact.lease),
 originalDeadlineMs:100,originalFailure:state.failure,currentSource:{...source,turnId:'new-turn',callId:'new-call'},
 currentBasis:{epoch:'new',revision:2,authorityRef:'current-authority',snapshotRef:'a'.repeat(64),protectedInputsDigest:'b'.repeat(64),inputComplete:true,paused:false,recoveryRequired:false},
 decision:'allow',sourceRef:'independent-effect-actor-authority-judgment',writerDisposition:['retain','source-intake-retain'].includes(mode)?'target-retained':'source-current',
 scopeBinding,readerClosed:closed,observationSha256:'c'.repeat(64),decisionEvidence:'d'.repeat(64),materialSha256:'e'.repeat(64),nativeFactsSha256:'f'.repeat(64),
 originalStateEvidence:hash(exact.state),recoveryDeadlineMs:Date.now()+10000};
if(mode==='wrong-source')receipt.currentSource.threadId='other';
if(mode==='expired')receipt.recoveryDeadlineMs=Date.now()-1;
if(mode==='stale')r.compareAndSet('transfer',exact.revision,exact.state,exact.lease);
let fault;
if(mode==='atomic-fault'){fault=new DatabaseSync(process.argv[2]);fault.exec("CREATE TRIGGER fail_target_scope BEFORE UPDATE ON scopes BEGIN SELECT RAISE(ABORT,'fixed failure'); END");}
const beforeSettlement=r.read('transfer',scopeBinding.scopeRef);
let result=null,error=null;
try{result=r.settleExternalStoppedTarget('transfer',exact.revision,exact.lease,receipt);}catch(e){error={code:e.code||null,message:e.message};}
if(fault){fault.exec('DROP TRIGGER fail_target_scope');fault.close();}
const after=r.read('transfer',scopeBinding.scopeRef);let staleWrite=null;
try{r.compareAndSet('transfer',exact.revision,exact.state,exact.lease);}catch(e){staleWrite=e.code;}
console.log(JSON.stringify({mode,result,error,before:exact,beforeSettlement,after,staleWrite}));r.close();
'''
        with tempfile.TemporaryDirectory(prefix='accord-target-settlement-') as directory:
            modes = (
                'source', 'retain', 'stale', 'wrong-source', 'expired', 'forced', 'unknown-resource', 'atomic-fault',
                'source-intake', 'source-intake-retain', 'source-intake-wrong-thread', 'source-intake-wrong-turn',
                'source-intake-missing-receipt', 'source-intake-wrong-receipt-method',
                'source-intake-wrong-request-method', 'source-intake-wrong-receipt-thread',
                'source-intake-wrong-receipt-turn', 'source-intake-wrong-connection',
                'source-intake-wrong-host-version', 'source-intake-wrong-policy',
                'source-intake-extra-turn', 'source-intake-pending', 'source-intake-first-continuation',
                'source-intake-stopped-turn', 'source-intake-post-release', 'source-intake-release',
                'source-intake-committed', 'source-intake-incomplete-terminal',
                'source-intake-wrong-phase',
                'source-intake-policy', 'source-intake-policy-no-resume',
                'source-intake-policy-old-forced', 'source-intake-policy-old-unknown',
                'source-intake-policy-new-forced', 'source-intake-policy-new-unknown',
                'source-intake-policy-same-connection', 'source-intake-policy-host-change',
                'source-intake-policy-missing-intake', 'source-intake-policy-wrong-intake',
                'source-intake-policy-wrong-resume', 'source-intake-policy-wrong-response',
                'source-intake-policy-ephemeral', 'source-intake-policy-wrong-connection',
                'source-intake-policy-wrong-pointer', 'source-intake-policy-pending-resume',
                'source-intake-policy-pending-start', 'source-intake-policy-extra-turn', 'source-intake-policy-committed',
            )
            for mode in modes:
                with self.subTest(mode=mode):
                    run = subprocess.run(['node', '-e', script, str(PLUGIN_RECORDER),
                        str(Path(directory)/(mode+'.sqlite')), mode], cwd=ROOT, text=True,
                        encoding='utf-8', capture_output=True, timeout=10)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    result = json.loads(run.stdout)
                    if mode in ('source', 'retain', 'source-intake', 'source-intake-policy', 'source-intake-policy-no-resume'):
                        self.assertIsNone(result['error'])
                        self.assertEqual(result['after']['state']['phase'], 'external-target-reconciled')
                        self.assertEqual(result['after']['lease']['writerThreadId'], 'target' if mode=='retain' else 'source')
                        self.assertIsNone(result['after']['lease']['transferId'])
                        self.assertNotEqual(result['after']['lease']['token'], result['before']['lease']['token'])
                        self.assertEqual(result['after']['state']['failure'], result['before']['state']['failure'])
                        self.assertEqual(result['after']['state']['plan']['deadlineMs'], 100)
                        self.assertEqual(result['after']['state']['reconciliation']['originalPendingEffect'], result['before']['state']['pendingEffect'])
                        self.assertEqual(result['staleWrite'], 'CAS_CONFLICT')
                        if mode.startswith('source-intake'):
                            self.assertEqual(result['after']['state']['intake'], result['before']['state']['intake'])
                            self.assertEqual(result['after']['state']['reconciliation']['originalPhase'], 'cancelled-held')
                            self.assertEqual(result['after']['state']['reconciliation']['originalSourceRecovery'], 'retained')
                            for key in ('firstContinuation', 'postReleaseTurn', 'release'):
                                self.assertNotIn(key, result['after']['state'])
                    else:
                        self.assertIsNotNone(result['error'])
                        self.assertEqual(result['after']['state'], result['beforeSettlement']['state'])
                        self.assertEqual(result['after']['lease'], result['beforeSettlement']['lease'])
                        self.assertEqual(result['after']['lease']['transferId'], 'transfer')
                        if mode.startswith('source-intake'):
                            self.assertEqual(result['error']['code'], 'EXTERNAL_TARGET_NOT_SETTLEABLE')
                        self.assertEqual(result['after']['revision'], result['beforeSettlement']['revision'])

    def test_list_scopes_exposes_write_outputs_across_read_only_and_rejects_after_close(self):
        script = r'''
const {openCarrierRecorder} = require(process.argv[1]);
const crypto = require('node:crypto');
const hash = (value) => crypto.createHash('sha256').update(JSON.stringify(value)).digest('hex');
const source = {kind: 'codex-mcp-request-metadata', threadId: 'source', sessionTreeId: 'source', turnId: 'turn-1', callId: 'call-1'};
const plan = {
  scopeRef: 'scope-list-test',
  cwd: process.cwd(),
  deadlineMs: 1000,
  sandbox: 'workspace-write',
  intake: 'Inspect bounded outputs.',
  writeScope: {authoritySourceRef: 'drain.json', outputs: [{path: 'out-a.json', expectedSha256: null, expectedEffect: 'Write output'}]},
};
const basis = {epoch: 'epoch-1'};
const initial = {
  kind: 'external-source-handoff/v1',
  transferId: 'transfer-list-1',
  scopeRef: 'scope-list-test',
  plan,
  source,
  basis,
  planDigest: hash({plan, source, basis}),
  writer: 'source',
  writerThreadId: 'source',
  phase: 'prepared',
};
const rw = openCarrierRecorder({path: process.argv[2], create: true});
rw.bindScope('scope-list-test', 'source');
const begun = rw.begin('transfer-list-1', initial.planDigest, initial);
const activeRw = rw.listScopes();
const ro = openCarrierRecorder({path: process.argv[2], readOnly: true});
const activeRo = ro.listScopes();
ro.close();
const settledState = {
  ...initial,
  phase: 'external-completed',
  writer: 'target',
  writerThreadId: 'target-thread',
  target: {threadId: 'target-thread'},
  connection: {connectionId: 'conn-1', hostVersion: 'fixture'},
  turnStarts: 3,
  sourceRecovery: 'controller-owned',
  pendingEffect: null,
  release: {kind: 'cooperative-duty-release', sourceThreadId: 'source', callId: 'call-1', epoch: 'epoch-1'},
  firstContinuation: {threadId: 'target-thread', turnId: 'turn-cont', terminal: 'completed'},
  postReleaseTurn: {threadId: 'target-thread', turnId: 'turn-post', terminal: 'completed', observedAfterRelease: true, events: [{method: 'item/completed'}]},
  verification: {prepare: 'e1', targetCreated: 'e2', commit: 'e3', release: 'e4', result: 'e5', closed: 'e6'},
  nativeClosed: {closed: true, primaryProcessClosed: true, exitObserved: true, closeObserved: true, exitCode: 0, forced: false, signal: null, recoveryRequired: false, terminationAttempt: null},
};
const cas = rw.compareAndSet('transfer-list-1', begun.revision, settledState, begun.lease);
rw.settleExternal('transfer-list-1', cas.revision, cas.lease);
rw.close();
let closedErr = null;
try { rw.listScopes(); } catch (err) { closedErr = err.code || err.message; }
const roAfter = openCarrierRecorder({path: process.argv[2], readOnly: true});
const settledRo = roAfter.listScopes();
roAfter.close();
let roClosedErr = null;
try { roAfter.listScopes(); } catch (err) { roClosedErr = err.code || err.message; }
console.log(JSON.stringify({activeRw, activeRo, settledRo, closedErr, roClosedErr}));
'''
        with tempfile.TemporaryDirectory(prefix='accord-list-scopes-') as directory:
            run = subprocess.run(
                ['node', '-e', script, str(PLUGIN_RECORDER), str(Path(directory) / 'carrier.sqlite')],
                cwd=ROOT,
                text=True,
                encoding='utf-8',
                capture_output=True,
                timeout=10,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            data = json.loads(run.stdout)
            self.assertEqual(data['activeRw'], data['activeRo'])
            self.assertEqual(data['activeRw'][0]['activeTransferId'], 'transfer-list-1')
            self.assertEqual(data['activeRw'][0]['writeOutputs'], ['out-a.json'])
            self.assertIs(data['activeRw'][0]['settled'], False)
            self.assertEqual(data['settledRo'][0]['writerThreadId'], 'target-thread')
            self.assertIsNone(data['settledRo'][0]['activeTransferId'])
            self.assertIs(data['settledRo'][0]['settled'], True)
            self.assertEqual(data['settledRo'][0]['phase'], 'external-completed')
            self.assertEqual(data['settledRo'][0]['writeOutputs'], ['out-a.json'])
            self.assertEqual(data['closedErr'], 'RECORDER_CLOSED')
            self.assertEqual(data['roClosedErr'], 'RECORDER_CLOSED')

            # Explicit recording order (recordSeq) must supersede earlier attempt even with smaller deadlineMs and lower revision.
            multi = r'''
const {openCarrierRecorder} = require(process.argv[1]);
const crypto = require('node:crypto');
const hash = (value) => crypto.createHash('sha256').update(JSON.stringify(value)).digest('hex');
const source = {kind: 'codex-mcp-request-metadata', threadId: 'source', sessionTreeId: 'source', turnId: 'turn-1', callId: 'call-1'};
const rw = openCarrierRecorder({path: process.argv[2], create: true});
rw.bindScope('scope-multi', 'source');
const p1 = {scopeRef: 'scope-multi', cwd: process.cwd(), deadlineMs: 9000, sandbox: 'workspace-write', intake: 'First attempt.', writeScope: {authoritySourceRef: 'drain.json', outputs: [{path: 'old.json', expectedSha256: null, expectedEffect: 'Old'}]}};
const s1 = {kind: 'external-source-handoff/v1', transferId: 'z-old-transfer', scopeRef: 'scope-multi', plan: p1, source, basis: {epoch: 'e1'}, planDigest: hash({plan: p1, source, basis: {epoch: 'e1'}}), writer: 'source', writerThreadId: 'source', phase: 'prepared'};
const b1 = rw.begin('z-old-transfer', s1.planDigest, s1);
const c1a = rw.compareAndSet('z-old-transfer', b1.revision, {...s1, phase: 'held'}, b1.lease);
const c1 = rw.compareAndSet('z-old-transfer', c1a.revision, {...s1, phase: 'held', sourceRecovery: 'retained', pendingEffect: null, continuationTurn: null, failure: {writerTransferred: false, targetThreadId: null}}, c1a.lease);
const settledOld = rw.settleFailedTransfer('z-old-transfer', c1.revision, c1.lease, {
  kind: 'failed-transfer',
  originalPhase: 'held',
  originalPendingEffect: null,
  originalFailure: {writerTransferred: false, targetThreadId: null},
  connection: {connectionId: 'conn-1', hostVersion: 'fixture'},
  sourceReadDigest: 'a'.repeat(64),
  targetReadDigest: null,
  verificationSourceRef: 'check-1',
  evidenceRefs: {priorAttempt: 'e0', effects: 'e1', sourceRecovery: 'e2', target: 'e3'},
});
const claimed = rw.claimScope('scope-multi', settledOld.scope);
const p2 = {scopeRef: 'scope-multi', cwd: process.cwd(), deadlineMs: 100, sandbox: 'workspace-write', intake: 'Second attempt.', writeScope: {authoritySourceRef: 'drain.json', outputs: [{path: 'new.json', expectedSha256: null, expectedEffect: 'New'}]}};
const s2 = {kind: 'external-source-handoff/v1', transferId: 'a-new-transfer', scopeRef: 'scope-multi', plan: p2, source, basis: {epoch: 'e2'}, planDigest: hash({plan: p2, source, basis: {epoch: 'e2'}}), writer: 'source', writerThreadId: 'source', phase: 'prepared'};
const b2 = rw.beginFromScope('a-new-transfer', s2.planDigest, s2, claimed.scope);
const c2 = rw.compareAndSet('a-new-transfer', b2.revision, {...s2, phase: 'held', sourceRecovery: 'retained', pendingEffect: null, continuationTurn: null, failure: {writerTransferred: false, targetThreadId: null}}, b2.lease);
rw.settleFailedTransfer('a-new-transfer', c2.revision, c2.lease, {
  kind: 'failed-transfer',
  originalPhase: 'held',
  originalPendingEffect: null,
  originalFailure: {writerTransferred: false, targetThreadId: null},
  connection: {connectionId: 'conn-1', hostVersion: 'fixture'},
  sourceReadDigest: 'b'.repeat(64),
  targetReadDigest: null,
  verificationSourceRef: 'check-2',
  evidenceRefs: {priorAttempt: 'e4', effects: 'e5', sourceRecovery: 'e6', target: 'e7'},
});
const scopes = rw.listScopes();
const ownership = rw.summarizeOwnership({sourceThreadId: 'source', cwd: process.cwd(), checkpointOutputs: ['old.json', 'new.json']});
rw.close();
console.log(JSON.stringify({scopes, ownership}));
'''
            run2 = subprocess.run(
                ['node', '-e', multi, str(PLUGIN_RECORDER), str(Path(directory) / 'carrier-multi.sqlite')],
                cwd=ROOT,
                text=True,
                encoding='utf-8',
                capture_output=True,
                timeout=10,
            )
            self.assertEqual(run2.returncode, 0, run2.stderr)
            multi_data = json.loads(run2.stdout)
            scopes = multi_data['scopes']
            self.assertEqual(scopes[0]['transferId'], 'a-new-transfer')
            self.assertEqual(scopes[0]['revision'], 2)
            self.assertEqual(scopes[0]['recordSeq'], 2)
            self.assertEqual(scopes[0]['writeOutputs'], [])
            self.assertEqual(multi_data['ownership']['relevantScopes'][0]['transferId'], 'a-new-transfer')
            self.assertEqual(multi_data['ownership']['relevantScopes'][0]['recordSeq'], 2)

    def test_two_processes_compete_for_overlapping_normalized_output_across_scopes(self):
        with tempfile.TemporaryDirectory(prefix='accord-output-race-') as directory:
            root = Path(directory)
            db_path = root / 'carrier.sqlite'
            init = r'''
const {openCarrierRecorder} = require(process.argv[1]);
const r = openCarrierRecorder({path: process.argv[2], create: true});
r.close();
'''
            subprocess.run(['node', '-e', init, str(PLUGIN_RECORDER), str(db_path)], check=True, capture_output=True, timeout=10)
            gate = root / 'race.gate'
            base_state = lambda transfer, scope, out_path: {
                'kind': 'external-source-handoff/v1',
                'transferId': transfer,
                'scopeRef': scope,
                'plan': {
                    'scopeRef': scope,
                    'cwd': str(root),
                    'deadlineMs': 1000,
                    'sandbox': 'workspace-write',
                    'intake': 'Inspect output.',
                    'writeScope': {
                        'authoritySourceRef': 'drain.json',
                        'outputs': [{'path': out_path, 'expectedSha256': None, 'expectedEffect': 'Write'}],
                    },
                },
                'source': {'kind': 'codex-mcp-request-metadata', 'threadId': 'source', 'sessionTreeId': 'source', 'turnId': 't1', 'callId': 'c1'},
                'basis': {'epoch': 'e1'},
                'writer': 'source',
                'writerThreadId': 'source',
                'phase': 'prepared',
            }
            out_a = 'sub/./out.json'
            out_b = 'SUB\\out.json' if os.name == 'nt' else 'sub/out.json'
            specs = [('t-race-a', 'scope-race-a', out_a), ('t-race-b', 'scope-race-b', out_b)]
            (root / 'runner.cjs').write_text(textwrap.dedent(RUNNER), encoding='utf-8')
            procs = []
            for tid, scope, out_path in specs:
                state = base_state(tid, scope, out_path)
                digest_js = json.dumps({'plan': state['plan'], 'source': state['source'], 'basis': state['basis']}, separators=(',', ':'))
                plan_digest = hashlib.sha256(digest_js.encode()).hexdigest()
                state['planDigest'] = plan_digest
                encoded = base64.b64encode(json.dumps({
                    'action': 'waitBegin',
                    'module': str(PLUGIN_RECORDER),
                    'path': str(db_path),
                    'gate': str(gate),
                    'withScope': True,
                    'transferId': tid,
                    'planDigest': plan_digest,
                    'state': state,
                }).encode()).decode()
                procs.append(subprocess.Popen(['node', str(root / 'runner.cjs'), encoded], cwd=ROOT, text=True,
                                              stdout=subprocess.PIPE, stderr=subprocess.PIPE))
            gate.write_text('go', encoding='ascii')
            results = []
            for p in procs:
                out, err = p.communicate(timeout=15)
                self.assertEqual(p.returncode, 0, err)
                results.append(json.loads(out))
            winners = [r['value'] for r in results if r['ok']]
            losers = [r for r in results if not r['ok']]
            self.assertEqual(len(winners), 1, results)
            self.assertEqual(len(losers), 1, results)
            self.assertEqual(losers[0]['code'], 'SCOPE_BUSY')

            # Assert zero orphan scope/transfer/reservation rows from the losing attempt, and independent output still succeeds.
            verify = r'''
const {openCarrierRecorder} = require(process.argv[1]);
const crypto = require('node:crypto');
const {DatabaseSync} = require('node:sqlite');
const hash = (v) => crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');
const r = openCarrierRecorder({path: process.argv[2]});
const scopesBefore = r.listScopes();
const planInd = {
  scopeRef: 'scope-indep',
  cwd: process.argv[3],
  deadlineMs: 2000,
  sandbox: 'workspace-write',
  intake: 'Independent output.',
  writeScope: {authoritySourceRef: 'drain.json', outputs: [{path: 'sub/other.json', expectedSha256: null, expectedEffect: 'Other'}]},
};
const src = {kind: 'codex-mcp-request-metadata', threadId: 'source', sessionTreeId: 'source', turnId: 't1', callId: 'c1'};
const sInd = {kind: 'external-source-handoff/v1', transferId: 't-indep', scopeRef: 'scope-indep', plan: planInd, source: src, basis: {epoch: 'e1'}, planDigest: hash({plan: planInd, source: src, basis: {epoch: 'e1'}}), writer: 'source', writerThreadId: 'source', phase: 'prepared'};
const indepBegun = r.beginWithScope('t-indep', sInd.planDigest, sInd);
r.close();
const db = new DatabaseSync(process.argv[2], {readOnly: true});
const counts = {
  scopes: db.prepare('SELECT COUNT(*) AS c FROM scopes').get().c,
  transfers: db.prepare('SELECT COUNT(*) AS c FROM transfers').get().c,
  reserved: db.prepare('SELECT COUNT(*) AS c FROM reserved_outputs').get().c,
};
db.close();
console.log(JSON.stringify({scopesBefore, indepCreated: indepBegun.created, counts}));
'''
            check = subprocess.run(['node', '-e', verify, str(PLUGIN_RECORDER), str(db_path), str(root)],
                                   cwd=ROOT, text=True, encoding='utf-8', capture_output=True, timeout=10)
            self.assertEqual(check.returncode, 0, check.stderr)
            checked = json.loads(check.stdout)
            self.assertEqual(len(checked['scopesBefore']), 1)
            self.assertTrue(checked['indepCreated'])
            self.assertEqual(checked['counts'], {'scopes': 2, 'transfers': 2, 'reserved': 2})

    def test_clean_source_hold_vs_unclean_hold_and_v1_readonly_compatibility(self):
        script = r'''
const {openCarrierRecorder} = require(process.argv[1]);
const {DatabaseSync} = require('node:sqlite');
const crypto = require('node:crypto');
const hash = (v) => crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');

// 1. Clean source hold allows overlapping takeover and settling the old hold does not clear the winner's reservation.
const rw = openCarrierRecorder({path: process.argv[2], create: true});
const src = {kind: 'codex-mcp-request-metadata', threadId: 'source', sessionTreeId: 'source', turnId: 't1', callId: 'c1'};
const basis = {epoch: 'e1'};
const p1 = {scopeRef: 'scope-hold', cwd: process.cwd(), deadlineMs: 5000, sandbox: 'workspace-write', intake: 'Read.', writeScope: {authoritySourceRef: 'drain.json', outputs: [{path: 'shared.json', expectedSha256: null, expectedEffect: 'Write'}]}};
const pd1 = hash({plan: p1, source: src, basis});
const s1 = {kind: 'external-source-handoff/v1', transferId: 't-hold', scopeRef: 'scope-hold', plan: p1, source: src, basis, planDigest: pd1, writer: 'source', writerThreadId: 'source', phase: 'prepared'};
const b1 = rw.beginWithScope('t-hold', pd1, s1);
const cleanClosed = {closed: true, primaryProcessClosed: true, exitObserved: true, closeObserved: true, exitCode: 0, forced: false, signal: null, pid: 1001, recoveryRequired: false, terminationAttempt: null};
const cleanHeld = {
  ...s1,
  phase: 'held',
  pendingEffect: null,
  turnStarts: 0,
  sourceRecovery: 'retained',
  target: null,
  lastNativeReceipt: null,
  nativeClosed: cleanClosed,
  failure: {code: 'VERIFICATION_DENIED', priorPhase: 'prepared'},
};
const c1 = rw.compareAndSet('t-hold', b1.revision, cleanHeld, b1.lease);

// Non-clean hold on scope-unclean (forced closure) must still block with SCOPE_BUSY.
const pUnclean = {scopeRef: 'scope-unclean', cwd: process.cwd(), deadlineMs: 5000, sandbox: 'workspace-write', intake: 'Read.', writeScope: {authoritySourceRef: 'drain.json', outputs: [{path: 'unclean.json', expectedSha256: null, expectedEffect: 'Write'}]}};
const pdUnclean = hash({plan: pUnclean, source: src, basis});
const sUnclean = {kind: 'external-source-handoff/v1', transferId: 't-unclean', scopeRef: 'scope-unclean', plan: pUnclean, source: src, basis, planDigest: pdUnclean, writer: 'source', writerThreadId: 'source', phase: 'prepared'};
const bUnclean = rw.beginWithScope('t-unclean', pdUnclean, sUnclean);
rw.compareAndSet('t-unclean', bUnclean.revision, {...cleanHeld, transferId: 't-unclean', scopeRef: 'scope-unclean', plan: pUnclean, planDigest: pdUnclean, nativeClosed: {...cleanClosed, closed: false, forced: true}}, bUnclean.lease);

let uncleanBlocked = null;
try {
  const pRetry = {scopeRef: 'scope-unclean-2', cwd: process.cwd(), deadlineMs: 6000, sandbox: 'workspace-write', intake: 'Retry.', writeScope: {authoritySourceRef: 'drain.json', outputs: [{path: 'unclean.json', expectedSha256: null, expectedEffect: 'Write'}]}};
  const pdRetry = hash({plan: pRetry, source: src, basis});
  rw.beginWithScope('t-unclean-2', pdRetry, {kind: 'external-source-handoff/v1', transferId: 't-unclean-2', scopeRef: 'scope-unclean-2', plan: pRetry, source: src, basis, planDigest: pdRetry, writer: 'source', writerThreadId: 'source', phase: 'prepared'});
} catch (err) { uncleanBlocked = err.code; }

const p2 = {scopeRef: 'scope-takeover', cwd: process.cwd(), deadlineMs: 4000, sandbox: 'workspace-write', intake: 'Takeover.', writeScope: {authoritySourceRef: 'drain.json', outputs: [{path: 'shared.json', expectedSha256: null, expectedEffect: 'Takeover'}]}};
const pd2 = hash({plan: p2, source: src, basis});
const s2 = {kind: 'external-source-handoff/v1', transferId: 't-takeover', scopeRef: 'scope-takeover', plan: p2, source: src, basis, planDigest: pd2, writer: 'source', writerThreadId: 'source', phase: 'prepared'};
const b2 = rw.beginWithScope('t-takeover', pd2, s2);
const beforeSettleState = rw.read('t-hold', 'scope-hold');
rw.settleExternalStopped('t-hold', beforeSettleState.revision, beforeSettleState.lease, {
  kind: 'external-known-stopped',
  recordRevision: beforeSettleState.revision,
  recordSha256: hash(beforeSettleState.state),
  leaseSha256: hash(beforeSettleState.lease),
  originalPhase: beforeSettleState.state.phase,
  originalFailure: beforeSettleState.state.failure,
  originalDeadlineMs: beforeSettleState.state.plan.deadlineMs,
  currentSource: {...src, turnId: 't2', callId: 'c2'},
  currentBasis: {epoch: 'e2', revision: 1, authorityRef: 'auth', snapshotRef: 'a'.repeat(64), protectedInputsDigest: 'b'.repeat(64)},
  decision: 'allow',
  sourceRef: 'review',
  observationSha256: 'c'.repeat(64),
  decisionEvidence: 'd'.repeat(64),
});
const summaryAfterSettle = rw.summarizeOwnership({sourceThreadId: 'source', cwd: process.cwd(), checkpointOutputs: ['shared.json', 'unclean.json']});
rw.close();

// 2. Construct legacy schema v1 DB directly and verify readOnly summary works cleanly without writes.
const v1Db = new DatabaseSync(process.argv[3]);
v1Db.exec(`
  PRAGMA journal_mode=WAL;
  CREATE TABLE metadata (key TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL) WITHOUT ROWID;
  CREATE TABLE scopes (scope_ref TEXT PRIMARY KEY NOT NULL, writer_thread_id TEXT NOT NULL, active_transfer_id TEXT, fence_token TEXT NOT NULL) WITHOUT ROWID;
  CREATE TABLE transfers (transfer_id TEXT PRIMARY KEY NOT NULL, scope_ref TEXT NOT NULL, plan_digest TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision >= 0), state_json TEXT NOT NULL, settled INTEGER NOT NULL CHECK(settled IN (0, 1))) WITHOUT ROWID;
`);
v1Db.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)').run('module_id', 'yiyuan-accord/carrier-recorder');
v1Db.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)').run('schema_version', '1');
const pV1 = {scopeRef: 'v1-scope', cwd: process.cwd(), deadlineMs: 500, sandbox: 'workspace-write', intake: 'v1', writeScope: {authoritySourceRef: 'drain.json', outputs: [{path: 'legacy.json', expectedSha256: null, expectedEffect: 'Legacy'}]}};
const pdV1 = hash({plan: pV1, source: src, basis});
const sV1 = {kind: 'external-source-handoff/v1', transferId: 't-v1', scopeRef: 'v1-scope', plan: pV1, source: src, basis, planDigest: pdV1, writer: 'target', writerThreadId: 'target-v1', phase: 'external-completed'};
v1Db.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run('v1-scope', 'target-v1', 'tok-v1');
v1Db.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('t-v1', 'v1-scope', pdV1, 5, JSON.stringify(sV1));
v1Db.close();

const roV1 = openCarrierRecorder({path: process.argv[3], readOnly: true});
const v1Scopes = roV1.listScopes();
const v1Summary = roV1.summarizeOwnership({sourceThreadId: 'source', cwd: process.cwd(), checkpointOutputs: ['legacy.json']});
roV1.close();

console.log(JSON.stringify({
  uncleanBlocked,
  takeoverCreated: b2.created,
  summaryAfterSettle,
  v1Scopes,
  v1Summary,
}));
'''
        with tempfile.TemporaryDirectory(prefix='accord-clean-hold-v1-') as directory:
            v2_path = Path(directory) / 'v2.sqlite'
            v1_path = Path(directory) / 'v1.sqlite'
            run = subprocess.run(['node', '-e', script, str(PLUGIN_RECORDER), str(v2_path), str(v1_path)],
                                 cwd=ROOT, text=True, encoding='utf-8', capture_output=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stderr)
            out = json.loads(run.stdout)
            self.assertEqual(out['uncleanBlocked'], 'SCOPE_BUSY')
            self.assertTrue(out['takeoverCreated'])
            self.assertEqual(out['summaryAfterSettle']['reservedCheckpointOutputs'], ['shared.json', 'unclean.json'])
            self.assertEqual(out['summaryAfterSettle']['writerOwnership'], 'source-preparing')
            self.assertEqual(out['v1Scopes'][0]['writerThreadId'], 'target-v1')
            self.assertEqual(out['v1Summary']['writerOwnership'], 'delegated')
            self.assertEqual(out['v1Summary']['delegatedCheckpointOutputs'], ['legacy.json'])
            self.assertTrue(out['v1Summary']['sourceWriterRelinquished'])

    def test_v2_settled_ownership_survives_followup_failures_and_independent_transfers(self):
        script = r'''
const {openCarrierRecorder} = require(process.argv[1]);
const {DatabaseSync} = require('node:sqlite');
const crypto = require('node:crypto');
const hash = (v) => crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');
const closed = {closed: true, primaryProcessClosed: true, exitObserved: true, closeObserved: true, exitCode: 0, forced: false, signal: null, pid: 1001, recoveryRequired: false, terminationAttempt: null};
const src = (id) => ({kind: 'codex-mcp-request-metadata', threadId: id, sessionTreeId: id, turnId: 't0', callId: 'c0'});
const makePlan = (sid, outPath) => ({
  scopeRef: sid, cwd: process.cwd(), deadlineMs: 1000, sandbox: 'workspace-write', intake: sid,
  writeScope: {authoritySourceRef: 'drain.json', outputs: [{path: outPath, expectedSha256: null, expectedEffect: 'W'}]},
});
const makeInit = (tid, sid, srcObj, outPath, epoch) => {
  const plan = makePlan(sid, outPath), basis = {epoch}, pd = hash({plan, source: srcObj, basis});
  return {kind: 'external-source-handoff/v1', transferId: tid, scopeRef: sid, plan, source: srcObj, basis, planDigest: pd, writer: 'source', writerThreadId: srcObj.threadId, phase: 'prepared'};
};
const rw = openCarrierRecorder({path: process.argv[2], create: true});

// 1. Transfer T1 on scope-s1 delegates a.json from source -> target1.
const s1 = makeInit('t1', 'scope-s1', src('source'), 'a.json', 'e1');
const b1 = rw.beginWithScope('t1', s1.planDigest, s1);
const c1 = rw.compareAndSet('t1', b1.revision, {...s1, phase: 'external-completed', writer: 'target', writerThreadId: 'target1', target: {threadId: 'target1'}, connection: {connectionId: 'conn-1', hostVersion: 'f'}, turnStarts: 3, sourceRecovery: 'controller-owned', pendingEffect: null, release: {kind: 'cooperative-duty-release', sourceThreadId: 'source', callId: 'c0', epoch: 'e1'}, firstContinuation: {threadId: 'target1', turnId: 'tc', terminal: 'completed'}, postReleaseTurn: {threadId: 'target1', turnId: 'tp', terminal: 'completed', observedAfterRelease: true, events: [{method: 'item/completed'}]}, verification: {prepare: 'p', targetCreated: 'tc', commit: 'cm', release: 'rl', result: 'rs', closed: 'cl'}, nativeClosed: closed}, b1.lease);
rw.settleExternal('t1', c1.revision, c1.lease);

// 2. Target1 starts follow-up T2 on scope-s1 for a.json and fails via settleFailedTransfer -> must NOT erase settled a.json!
const s2 = makeInit('t2', 'scope-s1', src('target1'), 'a.json', 'e2');
const b2 = rw.beginWithScope('t2', s2.planDigest, s2);
const c2 = rw.compareAndSet('t2', b2.revision, {...s2, phase: 'held', sourceRecovery: 'retained', pendingEffect: null, continuationTurn: null, failure: {writerTransferred: false, targetThreadId: null}}, b2.lease);
rw.settleFailedTransfer('t2', c2.revision, c2.lease, {kind: 'failed-transfer', originalPhase: 'held', originalPendingEffect: null, originalFailure: {writerTransferred: false, targetThreadId: null}, connection: {connectionId: 'conn-2', hostVersion: 'f'}, sourceReadDigest: 'a'.repeat(64), targetReadDigest: null, verificationSourceRef: 'chk', evidenceRefs: {priorAttempt: 'p', effects: 'e', sourceRecovery: 's', target: 't'}});
const afterFail = rw.summarizeOwnership({sourceThreadId: 'source', cwd: process.cwd(), checkpointOutputs: ['a.json']});

// 3. Target1 starts T3 on scope-s1 transferring a DIFFERENT output b.json -> target2 via settleExternal.
const s3 = makeInit('t3', 'scope-s1', src('target1'), 'b.json', 'e3');
const b3 = rw.beginWithScope('t3', s3.planDigest, s3);
const c3 = rw.compareAndSet('t3', b3.revision, {...s3, phase: 'external-completed', writer: 'target', writerThreadId: 'target2', target: {threadId: 'target2'}, connection: {connectionId: 'conn-3', hostVersion: 'f'}, turnStarts: 3, sourceRecovery: 'controller-owned', pendingEffect: null, release: {kind: 'cooperative-duty-release', sourceThreadId: 'target1', callId: 'c0', epoch: 'e3'}, firstContinuation: {threadId: 'target2', turnId: 'tc3', terminal: 'completed'}, postReleaseTurn: {threadId: 'target2', turnId: 'tp3', terminal: 'completed', observedAfterRelease: true, events: [{method: 'item/completed'}]}, verification: {prepare: 'p', targetCreated: 'tc', commit: 'cm', release: 'rl', result: 'rs', closed: 'cl'}, nativeClosed: closed}, b3.lease);
rw.settleExternal('t3', c3.revision, c3.lease);
const afterDiff = rw.summarizeOwnership({sourceThreadId: 'source', cwd: process.cwd(), checkpointOutputs: ['a.json', 'b.json']});

// 4. Target2 tries to begin a new scope reserving a.json (still owned by target1) -> must reject WRITER_CONFLICT.
let target2Blocked = null;
const s4 = makeInit('t4', 'scope-s2', src('target2'), 'a.json', 'e4');
try { rw.beginWithScope('t4', s4.planDigest, s4); } catch (e) { target2Blocked = e.code; }

// 5. Reclaiming a separate failed source-current scope-s3 must NEVER touch settled_outputs for a.json/b.json.
const s5 = makeInit('t5', 'scope-s3', src('source'), 'c.json', 'e5');
const b5 = rw.beginWithScope('t5', s5.planDigest, s5);
const c5 = rw.compareAndSet('t5', b5.revision, {...s5, phase: 'held', turnStarts: 0, sourceRecovery: 'retained', pendingEffect: null, failure: {priorPhase: 'prepared'}, target: null, lastNativeReceipt: null, connection: {connectionId: 'c5', hostVersion: 'f'}, nativeClosed: closed}, b5.lease);
rw.settleExternalStopped('t5', c5.revision, c5.lease, {kind: 'external-known-stopped', recordRevision: c5.revision, recordSha256: hash(parseStateObj()), leaseSha256: hash(c5.lease), originalPhase: 'held', originalFailure: {priorPhase: 'prepared'}, originalDeadlineMs: 1000, currentSource: src('source'), currentBasis: {epoch: 'e5', revision: 1, authorityRef: 'auth', snapshotRef: 'a'.repeat(64), protectedInputsDigest: 'b'.repeat(64)}, decision: 'allow', sourceRef: 'rev', observationSha256: 'c'.repeat(64), decisionEvidence: 'd'.repeat(64)});
function parseStateObj() { return rw.read('t5', 'scope-s3').state; }
rw.close();

// 6. Mixed scope: non-source settled_outputs (m-settled.json) + active source preparing (m-prep.json) must stay delegated.
const dbMix = new DatabaseSync(process.argv[2]);
const sMix = makeInit('t-mix-prep', 'scope-mix', src('source'), 'm-prep.json', 'emix');
dbMix.prepare('INSERT INTO scopes VALUES (?, ?, ?, ?, ?, ?)').run('scope-mix', 'source', 't-mix-prep', 'tok-mix', 't-mix-prep', 99);
dbMix.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, ?, ?)').run('t-mix-settled', 'scope-mix', hash({mix: 1}), 1, JSON.stringify({...makeInit('t-mix-settled', 'scope-mix', src('source'), 'm-settled.json', 'em1'), writer: 'target', writerThreadId: 'target-mix', phase: 'external-completed'}), 1, 98);
dbMix.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, ?, ?)').run('t-mix-prep', 'scope-mix', sMix.planDigest, 0, JSON.stringify(sMix), 0, 99);
dbMix.prepare('INSERT INTO settled_outputs VALUES (?, ?, ?, ?, ?, ?, ?)').run((process.platform === 'win32' ? require('node:path').resolve(process.cwd(), 'm-settled.json').toLowerCase() : require('node:path').resolve(process.cwd(), 'm-settled.json')), 'scope-mix', 't-mix-settled', 'target-mix', 'm-settled.json', 98, 'ordered');
dbMix.prepare('INSERT INTO reserved_outputs VALUES (?, ?, ?, ?)').run((process.platform === 'win32' ? require('node:path').resolve(process.cwd(), 'm-prep.json').toLowerCase() : require('node:path').resolve(process.cwd(), 'm-prep.json')), 'scope-mix', 't-mix-prep', 'm-prep.json');
dbMix.close();

const ro = openCarrierRecorder({path: process.argv[2], readOnly: true});
const finalSummary = ro.summarizeOwnership({sourceThreadId: 'source', cwd: process.cwd(), checkpointOutputs: ['a.json', 'b.json', 'c.json']});
const mixSummary = ro.summarizeOwnership({sourceThreadId: 'source', cwd: process.cwd(), checkpointOutputs: ['m-prep.json']});
ro.close();
const db = new DatabaseSync(process.argv[2], {readOnly: true});
const settledRows = db.prepare('SELECT output_path, writer_thread_id FROM settled_outputs ORDER BY output_key ASC').all();
db.close();
console.log(JSON.stringify({afterFail, afterDiff, target2Blocked, finalSummary, mixSummary, settledRows}));
'''
        with tempfile.TemporaryDirectory(prefix='accord-v2-settled-') as directory:
            run = subprocess.run(['node', '-e', script, str(PLUGIN_RECORDER), str(Path(directory) / 'v2.sqlite')],
                                 cwd=ROOT, text=True, encoding='utf-8', capture_output=True, timeout=15)
            self.assertEqual(run.returncode, 0, run.stderr)
            out = json.loads(run.stdout)
            self.assertEqual((out['afterFail']['writerOwnership'], out['afterFail']['delegatedCheckpointOutputs'],
                              out['afterFail']['orderingProven']), ('delegated', ['a.json'], True))
            self.assertEqual((out['afterDiff']['writerOwnership'], sorted(out['afterDiff']['delegatedCheckpointOutputs'])),
                             ('delegated', ['a.json', 'b.json']))
            self.assertEqual(out['target2Blocked'], 'WRITER_CONFLICT')
            self.assertEqual(sorted(out['finalSummary']['delegatedCheckpointOutputs']), ['a.json', 'b.json'])
            mix_scope = next(s for s in out['mixSummary']['relevantScopes'] if s['scopeRef'] == 'scope-mix')
            self.assertEqual((mix_scope['ownership'], mix_scope['writerThreadId']), ('delegated', 'target-mix'))
            self.assertIn('m-settled.json', mix_scope['writeOutputs'])
            self.assertNotIn('m-prep.json', mix_scope['writeOutputs'])
            self.assertEqual({r['output_path']: r['writer_thread_id'] for r in out['settledRows']},
                             {'a.json': 'target1', 'b.json': 'target2', 'm-settled.json': 'target-mix'})

    def test_legacy_v1_preserves_settled_outputs_and_reports_ambiguous_ordering(self):
        script = r'''
const {openCarrierRecorder} = require(process.argv[1]);
const {DatabaseSync} = require('node:sqlite');
const crypto = require('node:crypto');
const hash = (v) => crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');
const src = (id) => ({kind: 'codex-mcp-request-metadata', threadId: id, sessionTreeId: id, turnId: 't', callId: 'c'});
const makePlan = (sid, outPath) => ({scopeRef: sid, cwd: process.cwd(), deadlineMs: 500, sandbox: 'workspace-write', intake: sid, writeScope: {authoritySourceRef: 'd', outputs: [{path: outPath, expectedSha256: null, expectedEffect: 'W'}]}});
const mkState = (tid, sid, srcId, writer, outPath, phase) => {
  const plan = makePlan(sid, outPath), source = src(srcId), basis = {epoch: 'e'};
  return {kind: 'external-source-handoff/v1', transferId: tid, scopeRef: sid, plan, source, basis, planDigest: hash({plan, source, basis}), writer: writer === srcId ? 'source' : 'target', writerThreadId: writer, phase};
};
const createV1 = (filePath) => {
  const db = new DatabaseSync(filePath);
  db.exec(`
    PRAGMA journal_mode=WAL;
    CREATE TABLE metadata (key TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL) WITHOUT ROWID;
    CREATE TABLE scopes (scope_ref TEXT PRIMARY KEY NOT NULL, writer_thread_id TEXT NOT NULL, active_transfer_id TEXT, fence_token TEXT NOT NULL) WITHOUT ROWID;
    CREATE TABLE transfers (transfer_id TEXT PRIMARY KEY NOT NULL, scope_ref TEXT NOT NULL, plan_digest TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision >= 0), state_json TEXT NOT NULL, settled INTEGER NOT NULL CHECK(settled IN (0, 1))) WITHOUT ROWID;
  `);
  db.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)').run('module_id', 'yiyuan-accord/carrier-recorder');
  db.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)').run('schema_version', '1');
  return db;
};

// 1. Disjoint settled T1(a.json->target1) + active follow-up T2(b.json->target1) must NOT hide a.json.
const db1 = createV1(process.argv[2]);
const s1a = mkState('t1', 's1', 'source', 'target1', 'a.json', 'external-completed');
const s1b = mkState('t2', 's1', 'target1', 'target1', 'b.json', 'prepared');
db1.prepare('INSERT INTO scopes VALUES (?, ?, ?, ?)').run('s1', 'target1', 't2', 'tok-1');
db1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('t1', 's1', s1a.planDigest, 4, JSON.stringify(s1a));
db1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 0)').run('t2', 's1', s1b.planDigest, 0, JSON.stringify(s1b));
db1.close();
const ro1 = openCarrierRecorder({path: process.argv[2], readOnly: true});
const sumActiveFollowup = ro1.summarizeOwnership({sourceThreadId: 'source', cwd: process.cwd(), checkpointOutputs: ['a.json', 'b.json']});
ro1.close();

// 2. Two settled transfers on distinct outputs (a.json, b.json): both preserved, orderingProven=false, transferId=null.
const db2 = createV1(process.argv[3]);
const s2a = mkState('t-a', 's2', 'source', 'target1', 'a.json', 'external-completed');
const s2b = mkState('t-b', 's2', 'target1', 'target2', 'b.json', 'external-completed');
db2.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run('s2', 'target2', 'tok-2');
db2.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('t-a', 's2', s2a.planDigest, 9, JSON.stringify(s2a));
db2.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('t-b', 's2', s2b.planDigest, 2, JSON.stringify(s2b));
db2.close();
const ro2 = openCarrierRecorder({path: process.argv[3], readOnly: true});
const sumMultiSettled = ro2.summarizeOwnership({sourceThreadId: 'source', cwd: process.cwd(), checkpointOutputs: ['a.json', 'b.json']});
const listMultiSettled = ro2.listScopes();
ro2.close();

// 3. Conflicting settled writers for same a.json -> fail closed unknown + LEGACY_V1_ORDERING_AMBIGUOUS + begin blocks.
const db3 = createV1(process.argv[4]);
const s3a = mkState('t-x', 's3', 'source', 'target1', 'a.json', 'external-completed');
const s3b = mkState('t-y', 's3', 'source', 'source', 'a.json', 'external-target-reconciled');
db3.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run('s3', 'source', 'tok-3');
db3.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('t-x', 's3', s3a.planDigest, 5, JSON.stringify(s3a));
db3.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('t-y', 's3', s3b.planDigest, 6, JSON.stringify(s3b));
db3.close();
const rw3 = openCarrierRecorder({path: process.argv[4]});
const sumAmbiguous = rw3.summarizeOwnership({sourceThreadId: 'source', cwd: process.cwd(), checkpointOutputs: ['a.json']});
const sNew = mkState('t-new', 's-new', 'source', 'source', 'a.json', 'prepared');
let beginErr = null;
try { rw3.beginWithScope('t-new', sNew.planDigest, sNew); } catch (e) { beginErr = e.code; }
rw3.close();
console.log(JSON.stringify({sumActiveFollowup, sumMultiSettled, listMultiSettled, sumAmbiguous, beginErr}));
'''
        with tempfile.TemporaryDirectory(prefix='accord-v1-settled-') as directory:
            p1, p2, p3 = Path(directory) / 'v1a.sqlite', Path(directory) / 'v1b.sqlite', Path(directory) / 'v1c.sqlite'
            run = subprocess.run(['node', '-e', script, str(PLUGIN_RECORDER), str(p1), str(p2), str(p3)],
                                 cwd=ROOT, text=True, encoding='utf-8', capture_output=True, timeout=15)
            self.assertEqual(run.returncode, 0, run.stderr)
            out = json.loads(run.stdout)
            self.assertEqual(sorted(out['sumActiveFollowup']['delegatedCheckpointOutputs']), ['a.json', 'b.json'])
            self.assertEqual(out['sumActiveFollowup']['writerOwnership'], 'delegated')
            self.assertEqual(sorted(out['sumMultiSettled']['delegatedCheckpointOutputs']), ['a.json', 'b.json'])
            self.assertIs(out['sumMultiSettled']['orderingProven'], False)
            self.assertIsNone(out['listMultiSettled'][0]['transferId'])
            self.assertIs(out['listMultiSettled'][0]['orderingProven'], False)
            self.assertEqual((out['sumAmbiguous']['writerOwnership'], out['sumAmbiguous']['reason'],
                              out['sumAmbiguous']['orderingProven'], out['beginErr']),
                             ('unknown', 'LEGACY_V1_ORDERING_AMBIGUOUS', False, 'WRITER_CONFLICT'))

    def test_v2_readonly_validation_skips_full_historical_json_parsing(self):
        script = r'''
const {openCarrierRecorder} = require(process.argv[1]);
const {DatabaseSync} = require('node:sqlite');
const crypto = require('node:crypto');
const hash = (v) => crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');
const closed = {closed: true, primaryProcessClosed: true, exitObserved: true, closeObserved: true, exitCode: 0, forced: false, signal: null, pid: 1001, recoveryRequired: false, terminationAttempt: null};
const src = {kind: 'codex-mcp-request-metadata', threadId: 'source', sessionTreeId: 'source', turnId: 't0', callId: 'c0'};
const rw = openCarrierRecorder({path: process.argv[2], create: true});
for (let i = 0; i < 60; i++) {
  const sid = `s-${i}`, tid = `t-${i}`;
  const plan = {scopeRef: sid, cwd: process.cwd(), deadlineMs: 500, sandbox: 'workspace-write', intake: sid, writeScope: {authoritySourceRef: 'd', outputs: [{path: `f-${i}.json`, expectedSha256: null, expectedEffect: 'W'}]}};
  const pd = hash({plan, source: src, basis: {epoch: sid}});
  const init = {kind: 'external-source-handoff/v1', transferId: tid, scopeRef: sid, plan, source: src, basis: {epoch: sid}, planDigest: pd, writer: 'source', writerThreadId: 'source', phase: 'prepared'};
  const b = rw.beginWithScope(tid, pd, init);
  const c = rw.compareAndSet(tid, b.revision, {...init, phase: 'external-completed', writer: 'target', writerThreadId: `target-${i}`, target: {threadId: `target-${i}`}, connection: {connectionId: 'c', hostVersion: 'f'}, turnStarts: 3, sourceRecovery: 'controller-owned', pendingEffect: null, release: {kind: 'cooperative-duty-release', sourceThreadId: 'source', callId: 'c0', epoch: sid}, firstContinuation: {threadId: `target-${i}`, turnId: 'tc', terminal: 'completed'}, postReleaseTurn: {threadId: `target-${i}`, turnId: 'tp', terminal: 'completed', observedAfterRelease: true, events: [{method: 'item/completed'}]}, verification: {prepare: 'p', targetCreated: 'tc', commit: 'cm', release: 'rl', result: 'rs', closed: 'cl'}, nativeClosed: closed}, b.lease);
  rw.settleExternal(tid, c.revision, c.lease);
}
rw.close();
const rawDb = new DatabaseSync(process.argv[2]);
rawDb.prepare("UPDATE transfers SET state_json = '{broken' WHERE transfer_id = 't-0'").run();
rawDb.close();
const ro = openCarrierRecorder({path: process.argv[2], readOnly: true});
const roSummary = ro.summarizeOwnership({sourceThreadId: 'source', cwd: process.cwd(), checkpointOutputs: ['f-59.json']});
ro.close();
let rwErr = null;
try { openCarrierRecorder({path: process.argv[2]}); } catch (e) { rwErr = e.code; }
const rawNullDb = new DatabaseSync(process.argv[2]);
rawNullDb.prepare("UPDATE transfers SET state_json = (SELECT state_json FROM transfers WHERE transfer_id = 't-1') WHERE transfer_id = 't-0'").run();
rawNullDb.prepare("UPDATE scopes SET active_transfer_id = 't-act', last_transfer_id = NULL WHERE scope_ref = 's-0'").run();
rawNullDb.prepare("INSERT INTO transfers VALUES ('t-act', 's-0', ?, 0, ?, 0, 999)").run(
  JSON.parse(rawNullDb.prepare("SELECT state_json FROM transfers WHERE transfer_id = 't-1'").get().state_json).planDigest,
  JSON.stringify({...JSON.parse(rawNullDb.prepare("SELECT state_json FROM transfers WHERE transfer_id = 't-1'").get().state_json), transferId: 't-act', scopeRef: 's-0'}),
);
rawNullDb.close();
let roNullErr = null, rwNullErr = null;
try { openCarrierRecorder({path: process.argv[2], readOnly: true}); } catch (e) { roNullErr = e.code; }
try { openCarrierRecorder({path: process.argv[2]}); } catch (e) { rwNullErr = e.code; }
console.log(JSON.stringify({roSummary, rwErr, roNullErr, rwNullErr}));
'''
        with tempfile.TemporaryDirectory(prefix='accord-v2-prop-') as directory:
            run = subprocess.run(['node', '-e', script, str(PLUGIN_RECORDER), str(Path(directory) / 'prop.sqlite')],
                                 cwd=ROOT, text=True, encoding='utf-8', capture_output=True, timeout=15)
            self.assertEqual(run.returncode, 0, run.stderr)
            out = json.loads(run.stdout)
            self.assertEqual((out['roSummary']['writerOwnership'], out['roSummary']['delegatedCheckpointOutputs'],
                              out['rwErr'], out['roNullErr'], out['rwNullErr']),
                             ('delegated', ['f-59.json'], 'CORRUPT_RECORD', 'CORRUPT_RECORD', 'CORRUPT_RECORD'))

    def test_legacy_v1_unambiguous_on_write_upgrade_preserves_chain_and_per_output_owners(self):
        script = r'''
const {openCarrierRecorder} = require(process.argv[1]);
const {DatabaseSync} = require('node:sqlite');
const crypto = require('node:crypto');
const hash = (v) => crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');
const closed = {closed: true, primaryProcessClosed: true, exitObserved: true, closeObserved: true, exitCode: 0, forced: false, signal: null, pid: 1001, recoveryRequired: false, terminationAttempt: null};
const src = (id) => ({kind: 'codex-mcp-request-metadata', threadId: id, sessionTreeId: id, turnId: 't0', callId: 'c0'});
const mkPlan = (sid, outPath) => ({scopeRef: sid, cwd: process.cwd(), deadlineMs: 1000, sandbox: 'workspace-write', intake: sid, writeScope: {authoritySourceRef: 'drain.json', outputs: [{path: outPath, expectedSha256: null, expectedEffect: 'W'}]}});
const mkInit = (tid, sid, srcId, outPath, epoch) => {
  const plan = mkPlan(sid, outPath), source = src(srcId), basis = {epoch};
  return {kind: 'external-source-handoff/v1', transferId: tid, scopeRef: sid, plan, source, basis, planDigest: hash({plan, source, basis}), writer: 'source', writerThreadId: srcId, phase: 'prepared'};
};
const createV1 = (filePath) => {
  const db = new DatabaseSync(filePath);
  db.exec(`
    PRAGMA journal_mode=WAL;
    CREATE TABLE metadata (key TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL) WITHOUT ROWID;
    CREATE TABLE scopes (scope_ref TEXT PRIMARY KEY NOT NULL, writer_thread_id TEXT NOT NULL, active_transfer_id TEXT, fence_token TEXT NOT NULL) WITHOUT ROWID;
    CREATE TABLE transfers (transfer_id TEXT PRIMARY KEY NOT NULL, scope_ref TEXT NOT NULL, plan_digest TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision >= 0), state_json TEXT NOT NULL, settled INTEGER NOT NULL CHECK(settled IN (0, 1))) WITHOUT ROWID;
  `);
  db.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)').run('module_id', 'yiyuan-accord/carrier-recorder');
  db.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)').run('schema_version', '1');
  return db;
};
const settledVer = (p) => { const d = new DatabaseSync(p, {readOnly: true}); const v = d.prepare("SELECT value FROM metadata WHERE key = 'schema_version'").get().value; d.close(); return v; };

// 1. V1 A->B settled; B->C via normal API upgrades to v2 cleanly and confirms C; C can begin t3.
const s1 = hash({threadId: 'A', cwd: process.cwd(), scope: 'sc-chain'});
const db1 = createV1(process.argv[2]);
const t1Init = mkInit('t1', s1, 'A', 'a.json', 'e1');
const t1Done = {...t1Init, phase: 'external-completed', writer: 'target', writerThreadId: 'B', target: {threadId: 'B'}};
db1.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run(s1, 'B', 'tok-b');
db1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('t1', s1, t1Init.planDigest, 5, JSON.stringify(t1Done));
db1.close();

const roBefore = openCarrierRecorder({path: process.argv[2], readOnly: true});
const beforeSum = roBefore.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['a.json']});
const verAfterRo = settledVer(process.argv[2]);

const openedBeforeUpgrade = openCarrierRecorder({path: process.argv[2]});
const rwChain = openCarrierRecorder({path: process.argv[2]});
const t2Init = mkInit('t2', s1, 'B', 'a.json', 'e2');
const b2 = rwChain.beginWithScope('t2', t2Init.planDigest, t2Init);
rwChain.bindScope('independent-owner', 'C');
let staleWriteConflict = null;
try { openedBeforeUpgrade.bindScope('independent-owner', 'B'); } catch (error) { staleWriteConflict = error.code; }
const secondWriterCreated = openedBeforeUpgrade.bindScope('independent-scope', 'A').created;
openedBeforeUpgrade.close();
const c2 = rwChain.compareAndSet('t2', b2.revision, {...t2Init, phase: 'external-completed', writer: 'target', writerThreadId: 'C', target: {threadId: 'C'}, connection: {connectionId: 'conn-c', hostVersion: 'f'}, turnStarts: 3, sourceRecovery: 'controller-owned', pendingEffect: null, release: {kind: 'cooperative-duty-release', sourceThreadId: 'B', callId: 'c0', epoch: 'e2'}, firstContinuation: {threadId: 'C', turnId: 'tc', terminal: 'completed'}, postReleaseTurn: {threadId: 'C', turnId: 'tp', terminal: 'completed', observedAfterRelease: true, events: [{method: 'item/completed'}]}, verification: {prepare: 'p', targetCreated: 'tc', commit: 'cm', release: 'rl', result: 'rs', closed: 'cl'}, nativeClosed: closed}, b2.lease);
rwChain.settleExternal('t2', c2.revision, c2.lease);
const verAfterUpgrade = settledVer(process.argv[2]);
const afterCSumFromA = rwChain.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['a.json']});
const afterCSumFromB = rwChain.summarizeOwnership({sourceThreadId: 'B', cwd: process.cwd(), checkpointOutputs: ['a.json']});
const t3Init = mkInit('t3', s1, 'C', 'a.json', 'e3');
const b3 = rwChain.beginWithScope('t3', t3Init.planDigest, t3Init);
rwChain.close();
const secondReader = roBefore.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['a.json']});
roBefore.close();

// 2. Failed write on unambiguous v1 rolls back DDL cleanly to schema_version='1'.
const db2 = createV1(process.argv[3]);
db2.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run(s1, 'B', 'tok-b');
db2.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('t1', s1, t1Init.planDigest, 5, JSON.stringify(t1Done));
db2.close();
const rwRollback = openCarrierRecorder({path: process.argv[3]});
let rollbackErr = null;
const badC = mkInit('t-bad', s1, 'C', 'a.json', 'eb');
try { rwRollback.beginWithScope('t-bad', badC.planDigest, badC); } catch (e) { rollbackErr = e.code; }
const verAfterRollback = settledVer(process.argv[3]);
const roAfterRollback = openCarrierRecorder({path: process.argv[3], readOnly: true});
const rollbackList = roAfterRollback.listScopes();
roAfterRollback.close();
rwRollback.close();

// 3. Ambiguous v1 DB rolls back failed conflicting write to '1'; independent write upgrades to '2' while keeping a.json ambiguous and ind.json ordered!
const db3 = createV1(process.argv[4]);
db3.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run(s1, 'A', 'tok-amb');
db3.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('tx', s1, t1Init.planDigest, 4, JSON.stringify({...t1Done, transferId: 'tx'}));
db3.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('ty', s1, t1Init.planDigest, 5, JSON.stringify({...t1Init, transferId: 'ty', writer: 'source', writerThreadId: 'A', phase: 'external-target-reconciled'}));
db3.close();
const rwAmb = openCarrierRecorder({path: process.argv[4]});
let ambBeginErr = null;
try { rwAmb.beginWithScope('t-z', mkInit('t-z', s1, 'A', 'a.json', 'ez').planDigest, mkInit('t-z', s1, 'A', 'a.json', 'ez')); } catch (e) { ambBeginErr = e.code; }
const ambSum = rwAmb.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['a.json']});
const verAfterFailedAmb = settledVer(process.argv[4]);
const sInd = hash({threadId: 'A', cwd: process.cwd(), scope: 'sc-ind'});
const iInit = mkInit('ti1', sInd, 'A', 'ind.json', 'ei1');
const bi = rwAmb.beginWithScope('ti1', iInit.planDigest, iInit);
const ci = rwAmb.compareAndSet('ti1', bi.revision, {...iInit, phase: 'external-completed', writer: 'target', writerThreadId: 'D', target: {threadId: 'D'}, connection: {connectionId: 'conn-d', hostVersion: 'f'}, turnStarts: 3, sourceRecovery: 'controller-owned', pendingEffect: null, release: {kind: 'cooperative-duty-release', sourceThreadId: 'A', callId: 'c0', epoch: 'ei1'}, firstContinuation: {threadId: 'D', turnId: 'tc', terminal: 'completed'}, postReleaseTurn: {threadId: 'D', turnId: 'tp', terminal: 'completed', observedAfterRelease: true, events: [{method: 'item/completed'}]}, verification: {prepare: 'p', targetCreated: 'tc', commit: 'cm', release: 'rl', result: 'rs', closed: 'cl'}, nativeClosed: closed}, bi.lease);
rwAmb.settleExternal('ti1', ci.revision, ci.lease);
const verAfterIndUpgrade = settledVer(process.argv[4]);
let postUpgradeAmbErr = null;
try { rwAmb.beginWithScope('t-z2', mkInit('t-z2', s1, 'A', 'a.json', 'ez2').planDigest, mkInit('t-z2', s1, 'A', 'a.json', 'ez2')); } catch (e) { postUpgradeAmbErr = e.code; }
const ambAfterUpgradeSum = rwAmb.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['a.json']});
const indAfterUpgradeSum = rwAmb.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['ind.json']});
rwAmb.close();
const verAfterAmb = verAfterFailedAmb;

// 4. V2 source-current settlement + differing scope/output owners + moved output between scopes.
const rw4 = openCarrierRecorder({path: process.argv[5], create: true});
const mkRec = (stateObj, leaseObj, srcId, reqScope) => ({
  kind: 'external-known-stopped-target', recordRevision: 1, recordSha256: hash(stateObj), leaseSha256: hash(leaseObj),
  originalStateEvidence: hash(stateObj), recoveryDeadlineMs: Date.now() + 60000, originalDeadlineMs: stateObj.plan.deadlineMs,
  originalFailure: stateObj.failure, currentSource: src(srcId), decision: 'allow', writerDisposition: 'source-current',
  currentBasis: {inputComplete: true, paused: false, recoveryRequired: false, epoch: 'er', authorityRef: 'auth', snapshotRef: 'a'.repeat(64), protectedInputsDigest: 'b'.repeat(64), revision: 1},
  scopeBinding: {scopeRef: stateObj.scopeRef, sourceThreadId: srcId, cwd: process.cwd(), requestedScope: reqScope},
  readerClosed: closed, sourceRef: 'rev', observationSha256: 'a'.repeat(64), decisionEvidence: 'a'.repeat(64), materialSha256: 'a'.repeat(64), nativeFactsSha256: 'a'.repeat(64),
});
const sSrc = hash({threadId: 'A', cwd: process.cwd(), scope: 'sc-src'});
const a0 = mkInit('ta', sSrc, 'A', 'ret.json', 'ea');
const ba = rw4.beginWithScope('ta', a0.planDigest, a0);
const aStopped = {...a0, phase: 'held', writer: 'target', writerThreadId: 'B', target: {threadId: 'B'}, connection: {connectionId: 'c', hostVersion: 'f'}, turnStarts: 1, sourceRecovery: 'controller-owned', pendingEffect: null, failure: {code: 'INTERRUPTED'}, nativeClosed: closed};
const ca = rw4.compareAndSet('ta', ba.revision, aStopped, ba.lease);
rw4.settleExternalStoppedTarget('ta', ca.revision, ca.lease, mkRec(aStopped, ca.lease, 'A', 'sc-src'));
let blockBOnRet = null;
const tryB = mkInit('tb-ret', hash({threadId: 'B', cwd: process.cwd(), scope: 'sc-other'}), 'B', 'ret.json', 'ebr');
try { rw4.beginWithScope('tb-ret', tryB.planDigest, tryB); } catch (e) { blockBOnRet = e.code; }

const sB = hash({threadId: 'B', cwd: process.cwd(), scope: 'sc-b'});
const b0 = mkInit('tb', sB, 'B', 'b-ret.json', 'eb');
const bb = rw4.beginWithScope('tb', b0.planDigest, b0);
const bStopped = {...b0, phase: 'held', writer: 'target', writerThreadId: 'C', target: {threadId: 'C'}, connection: {connectionId: 'c', hostVersion: 'f'}, turnStarts: 1, sourceRecovery: 'controller-owned', pendingEffect: null, failure: {code: 'INTERRUPTED'}, nativeClosed: closed};
const cb = rw4.compareAndSet('tb', bb.revision, bStopped, bb.lease);
rw4.settleExternalStoppedTarget('tb', cb.revision, cb.lease, mkRec(bStopped, cb.lease, 'B', 'sc-b'));
const rootSeesBRet = rw4.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['b-ret.json']});

// Scope/output divergence + output moving between scopes:
const sDiv = 'scope-div', d1 = mkInit('td1', sDiv, 'A', 'out1.json', 'ed1');
const bd1 = rw4.beginWithScope('td1', d1.planDigest, d1);
const cd1 = rw4.compareAndSet('td1', bd1.revision, {...d1, phase: 'external-completed', writer: 'target', writerThreadId: 'B', target: {threadId: 'B'}, connection: {connectionId: 'c', hostVersion: 'f'}, turnStarts: 3, sourceRecovery: 'controller-owned', pendingEffect: null, release: {kind: 'cooperative-duty-release', sourceThreadId: 'A', callId: 'c0', epoch: 'ed1'}, firstContinuation: {threadId: 'B', turnId: 'tc', terminal: 'completed'}, postReleaseTurn: {threadId: 'B', turnId: 'tp', terminal: 'completed', observedAfterRelease: true, events: [{method: 'item/completed'}]}, verification: {prepare: 'p', targetCreated: 'tc', commit: 'cm', release: 'rl', result: 'rs', closed: 'cl'}, nativeClosed: closed}, bd1.lease);
rw4.settleExternal('td1', cd1.revision, cd1.lease);
const d2 = mkInit('td2', sDiv, 'B', 'out2.json', 'ed2');
const bd2 = rw4.beginWithScope('td2', d2.planDigest, d2);
const cd2 = rw4.compareAndSet('td2', bd2.revision, {...d2, phase: 'external-completed', writer: 'target', writerThreadId: 'C', target: {threadId: 'C'}, connection: {connectionId: 'c', hostVersion: 'f'}, turnStarts: 3, sourceRecovery: 'controller-owned', pendingEffect: null, release: {kind: 'cooperative-duty-release', sourceThreadId: 'B', callId: 'c0', epoch: 'ed2'}, firstContinuation: {threadId: 'C', turnId: 'tc', terminal: 'completed'}, postReleaseTurn: {threadId: 'C', turnId: 'tp', terminal: 'completed', observedAfterRelease: true, events: [{method: 'item/completed'}]}, verification: {prepare: 'p', targetCreated: 'tc', commit: 'cm', release: 'rl', result: 'rs', closed: 'cl'}, nativeClosed: closed}, bd2.lease);
rw4.settleExternal('td2', cd2.revision, cd2.lease);
const divSum = rw4.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['out1.json']});

// Move out1.json from sDiv -> sMove (B -> D); sDiv must no longer claim out1.json!
const sMove = 'scope-move', dm = mkInit('tdm', sMove, 'B', 'out1.json', 'edm');
const bdm = rw4.beginWithScope('tdm', dm.planDigest, dm);
const cdm = rw4.compareAndSet('tdm', bdm.revision, {...dm, phase: 'external-completed', writer: 'target', writerThreadId: 'D', target: {threadId: 'D'}, connection: {connectionId: 'c', hostVersion: 'f'}, turnStarts: 3, sourceRecovery: 'controller-owned', pendingEffect: null, release: {kind: 'cooperative-duty-release', sourceThreadId: 'B', callId: 'c0', epoch: 'edm'}, firstContinuation: {threadId: 'D', turnId: 'tc', terminal: 'completed'}, postReleaseTurn: {threadId: 'D', turnId: 'tp', terminal: 'completed', observedAfterRelease: true, events: [{method: 'item/completed'}]}, verification: {prepare: 'p', targetCreated: 'tc', commit: 'cm', release: 'rl', result: 'rs', closed: 'cl'}, nativeClosed: closed}, bdm.lease);
rw4.settleExternal('tdm', cdm.revision, cdm.lease);
const moveSum = rw4.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['out1.json', 'out2.json']});
rw4.close();

console.log(JSON.stringify({
  verAfterRo, beforeSum, verAfterUpgrade, afterCSumFromA, afterCSumFromB, t3Created: b3.created,
  staleWriteConflict, secondWriterCreated, secondReader,
  rollbackErr, verAfterRollback, rollbackList,
  ambBeginErr, ambSum, verAfterAmb, verAfterIndUpgrade, postUpgradeAmbErr, ambAfterUpgradeSum, indAfterUpgradeSum,
  blockBOnRet, rootSeesBRet, divSum, moveSum,
}));
'''
        with tempfile.TemporaryDirectory(prefix='accord-v1-upgrade-') as directory:
            paths = [str(Path(directory) / f'u{i}.sqlite') for i in range(1, 5)]
            run = subprocess.run(['node', '-e', script, str(PLUGIN_RECORDER), *paths],
                                 cwd=ROOT, text=True, encoding='utf-8', capture_output=True, timeout=20)
            self.assertEqual(run.returncode, 0, run.stderr)
            out = json.loads(run.stdout)
            self.assertEqual((out['verAfterRo'], out['beforeSum']['writerOwnership'], out['verAfterUpgrade']),
                             ('1', 'delegated', '2'))
            self.assertEqual((out['afterCSumFromA']['writerOwnership'], out['afterCSumFromA']['orderingProven'],
                              out['afterCSumFromA']['relevantScopes'][0]['writerThreadId'],
                              out['afterCSumFromB']['writerOwnership'], out['afterCSumFromB']['delegatedCheckpointOutputs'],
                              out['t3Created']),
                             ('delegated', True, 'C', 'delegated', ['a.json'], True))
            self.assertEqual((out['staleWriteConflict'], out['secondWriterCreated']), ('WRITER_CONFLICT', True))
            self.assertEqual((out['secondReader']['orderingProven'], out['secondReader']['delegatedCheckpointOutputs']),
                             (True, ['a.json']))
            self.assertEqual((out['rollbackErr'], out['verAfterRollback'], out['rollbackList'][0]['writerThreadId']),
                             ('WRITER_CONFLICT', '1', 'B'))
            self.assertEqual((out['ambBeginErr'], out['ambSum']['writerOwnership'], out['ambSum']['reason'], out['verAfterAmb']),
                             ('WRITER_CONFLICT', 'unknown', 'LEGACY_V1_ORDERING_AMBIGUOUS', '1'))
            self.assertEqual((out['verAfterIndUpgrade'], out['postUpgradeAmbErr'],
                              out['ambAfterUpgradeSum']['writerOwnership'], out['ambAfterUpgradeSum']['reason'],
                              out['indAfterUpgradeSum']['writerOwnership'], out['indAfterUpgradeSum']['orderingProven'],
                              out['indAfterUpgradeSum']['delegatedCheckpointOutputs'],
                              out['indAfterUpgradeSum']['relevantScopes'][0]['writerThreadId']),
                             ('2', 'WRITER_CONFLICT', 'unknown', 'LEGACY_V1_ORDERING_AMBIGUOUS',
                              'delegated', True, ['ind.json'], 'D'))
            self.assertEqual(out['blockBOnRet'], 'WRITER_CONFLICT')
            self.assertEqual((out['rootSeesBRet']['writerOwnership'], out['rootSeesBRet']['delegatedCheckpointOutputs']),
                             ('delegated', ['b-ret.json']))
            self.assertEqual(out['divSum']['relevantScopes'][0]['writerThreadId'], 'B')
            s_div = next(s for s in out['moveSum']['relevantScopes'] if s['scopeRef'] == 'scope-div')
            s_move = next(s for s in out['moveSum']['relevantScopes'] if s['scopeRef'] == 'scope-move')
            self.assertEqual((s_div['writerThreadId'], s_div['writeOutputs']), ('C', ['out2.json']))
            self.assertEqual((s_move['writerThreadId'], s_move['writeOutputs']), ('D', ['out1.json']))

    def test_stopped_readonly_intake_and_same_owner_v1_provenance(self):
        script = r'''
const {openCarrierRecorder} = require(process.argv[1]);
const {DatabaseSync} = require('node:sqlite');
const crypto = require('node:crypto');
const hash = (v) => crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');
const src = (id) => ({kind: 'codex-mcp-request-metadata', threadId: id, sessionTreeId: id, turnId: 't', callId: 'c'});
const makePlan = (sid, outPath, sandbox = 'workspace-write') => ({scopeRef: sid, cwd: process.cwd(), deadlineMs: Date.now() + 60000, sandbox, intake: sid, writeScope: {authoritySourceRef: 'd', outputs: [{path: outPath, expectedSha256: null, expectedEffect: 'W'}]}});
const mkInit = (tid, sid, srcId, outPath, epoch) => {
  const plan = makePlan(sid, outPath), source = src(srcId), basis = {epoch};
  return {kind: 'external-source-handoff/v1', transferId: tid, scopeRef: sid, plan, source, basis, planDigest: hash({plan, source, basis}), writer: 'source', writerThreadId: srcId, phase: 'prepared'};
};
const closed = {closed: true, primaryProcessClosed: true, exitObserved: true, closeObserved: true, exitCode: 0, forced: false, signal: null, pid: 5555, recoveryRequired: false, terminationAttempt: null};
const mkRec = (stateObj, leaseObj, srcId, reqScope, disp = 'source-current') => ({
  kind: 'external-known-stopped-target', recordRevision: stateObj._rev ?? 2, recordSha256: hash(stateObj.s), leaseSha256: hash(leaseObj),
  originalStateEvidence: hash(stateObj.s), recoveryDeadlineMs: Date.now() + 60000, originalDeadlineMs: stateObj.s.plan.deadlineMs,
  originalFailure: stateObj.s.failure, currentSource: src(srcId), decision: 'allow', writerDisposition: disp,
  currentBasis: {inputComplete: true, paused: false, recoveryRequired: false, epoch: 'er', authorityRef: 'auth', snapshotRef: 'a'.repeat(64), protectedInputsDigest: 'b'.repeat(64), revision: 1},
  scopeBinding: {scopeRef: stateObj.s.scopeRef, sourceThreadId: srcId, cwd: process.cwd(), requestedScope: reqScope},
  readerClosed: closed, sourceRef: 'rev', observationSha256: 'a'.repeat(64), decisionEvidence: 'a'.repeat(64), materialSha256: 'a'.repeat(64), nativeFactsSha256: 'a'.repeat(64),
});
const intakeConn = {connectionId: 'conn-i', hostVersion: 'f'};
const mkIntakeStopped = (initObj) => {
  const rec = {requestRef: {method: 'turn/start', connectionId: intakeConn.connectionId, hostVersion: intakeConn.hostVersion, requestId: 'req-i'}};
  return {
    ...initObj, phase: 'cancelled-held', writer: 'source', writerThreadId: initObj.source.threadId,
    target: {threadId: 'T-intake'}, connection: intakeConn, turnStarts: 1, sourceRecovery: 'retained', pendingEffect: null,
    failure: {priorPhase: 'intake-complete', code: 'CANCELLED'}, nativeClosed: closed,
    intake: {threadId: 'T-intake', turnId: 'ti', terminal: 'completed', coldBinding: {kind: 'external-target-cold-intake/v1', scopeRef: initObj.scopeRef, receipt: rec}},
    lastNativeReceipt: {method: 'turn/start', request: {method: 'turn/start', params: {threadId: 'T-intake', sandboxPolicy: {type: 'readOnly'}}, requestRef: rec.requestRef}, response: {turn: {id: 'ti'}}},
  };
};
const mkExtDone = (initObj, targetId) => ({
  ...initObj, phase: 'external-completed', writer: 'target', writerThreadId: targetId, target: {threadId: targetId},
  connection: {connectionId: 'conn-e', hostVersion: 'f'}, turnStarts: 3, sourceRecovery: 'controller-owned', pendingEffect: null,
  release: {kind: 'cooperative-duty-release', sourceThreadId: initObj.source.threadId, callId: initObj.source.callId, epoch: initObj.basis.epoch},
  firstContinuation: {threadId: targetId, turnId: 'tc', terminal: 'completed'},
  postReleaseTurn: {threadId: targetId, turnId: 'tp', terminal: 'completed', observedAfterRelease: true, events: [{method: 'item/completed'}]},
  verification: {prepare: 'p', targetCreated: 'tc', commit: 'cm', release: 'rl', result: 'rs', closed: 'cl'}, nativeClosed: closed,
});

// Part A: Blocker 1 - Stopped read-only intake closed after a newer settled transfer must NOT clobber newer owner.
const rw = openCarrierRecorder({path: process.argv[2], create: true});
const s1 = hash({threadId: 'S', cwd: process.cwd(), scope: 'sc-1'});
const s2 = hash({threadId: 'S', cwd: process.cwd(), scope: 'sc-2'});
const t1 = mkInit('t1', s1, 'S', 'a.json', 'e1');
const b1 = rw.beginWithScope('t1', t1.planDigest, t1);
const st1 = mkIntakeStopped(t1);
const c1 = rw.compareAndSet('t1', b1.revision, st1, b1.lease);

const t2 = mkInit('t2', s2, 'S', 'a.json', 'e2');
const b2 = rw.beginWithScope('t2', t2.planDigest, t2);
const st2 = mkExtDone(t2, 'T2');
const c2 = rw.compareAndSet('t2', b2.revision, st2, b2.lease);
rw.settleExternal('t2', c2.revision, c2.lease);

rw.settleExternalStoppedTarget('t1', c1.revision, c1.lease, mkRec({s: st1, _rev: c1.revision}, c1.lease, 'S', 'sc-1'));
const afterIntakeCloseRec = rw.read('t1', s1);
const sumAfterIntakeClose = rw.summarizeOwnership({sourceThreadId: 'S', cwd: process.cwd(), checkpointOutputs: ['a.json']});

// Confirmed return after a real transfer (writer='target' -> source-current) MUST persist source & block former target.
const s3 = hash({threadId: 'S', cwd: process.cwd(), scope: 'sc-3'});
const t3 = mkInit('t3', s3, 'S', 'ret2.json', 'e3');
const b3 = rw.beginWithScope('t3', t3.planDigest, t3);
const st3 = {...t3, phase: 'held', writer: 'target', writerThreadId: 'T3', target: {threadId: 'T3'}, connection: {connectionId: 'c3', hostVersion: 'f'}, turnStarts: 1, sourceRecovery: 'controller-owned', pendingEffect: null, failure: {code: 'STOPPED'}, nativeClosed: closed};
const c3 = rw.compareAndSet('t3', b3.revision, st3, b3.lease);
rw.settleExternalStoppedTarget('t3', c3.revision, c3.lease, mkRec({s: st3, _rev: c3.revision}, c3.lease, 'S', 'sc-3'));
const afterConfirmedReturn = rw.read('t3', s3);
let formerTargetBlocked = null;
const tTry = mkInit('t3-try', hash({threadId: 'T3', cwd: process.cwd(), scope: 'sc-other'}), 'T3', 'ret2.json', 'e3t');
try { rw.beginWithScope('t3-try', tTry.planDigest, tTry); } catch (e) { formerTargetBlocked = e.code; }
rw.close();

const dbA = new DatabaseSync(process.argv[2], {readOnly: true});
const rowsA = dbA.prepare('SELECT output_path, writer_thread_id, record_seq, provenance FROM settled_outputs ORDER BY output_path').all();
dbA.close();

// Part B: Blocker 2 - Legacy V1 same-owner multi-settlement provenance & upgrading legacy intake reconciliation.
const dbV1 = new DatabaseSync(process.argv[3]);
dbV1.exec(`
  PRAGMA journal_mode=WAL;
  CREATE TABLE metadata (key TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL) WITHOUT ROWID;
  CREATE TABLE scopes (scope_ref TEXT PRIMARY KEY NOT NULL, writer_thread_id TEXT NOT NULL, active_transfer_id TEXT, fence_token TEXT NOT NULL) WITHOUT ROWID;
  CREATE TABLE transfers (transfer_id TEXT PRIMARY KEY NOT NULL, scope_ref TEXT NOT NULL, plan_digest TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision >= 0), state_json TEXT NOT NULL, settled INTEGER NOT NULL CHECK(settled IN (0, 1))) WITHOUT ROWID;
`);
dbV1.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)').run('module_id', 'yiyuan-accord/carrier-recorder');
dbV1.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)').run('schema_version', '1');

const svSame = hash({threadId: 'A', cwd: process.cwd(), scope: 'sc-same'});
const stA = mkInit('t-aaa', svSame, 'A', 'same.json', 'es1');
const stZ = mkInit('t-zzz', svSame, 'A', 'same.json', 'es2');
dbV1.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run(svSame, 'B', 'tok-same');
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('t-aaa', svSame, stA.planDigest, 4, JSON.stringify(mkExtDone(stA, 'B')));
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('t-zzz', svSame, stZ.planDigest, 5, JSON.stringify(mkExtDone(stZ, 'B')));

// Cross-scope multi-settlement with same owner B on same2.json:
const svC1 = hash({threadId: 'A', cwd: process.cwd(), scope: 'sc-c1'});
const svC2 = hash({threadId: 'A', cwd: process.cwd(), scope: 'sc-c2'});
const stC1 = mkInit('tc1', svC1, 'A', 'same2.json', 'ec1');
const stC2 = mkInit('tc2', svC2, 'A', 'same2.json', 'ec2');
dbV1.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run(svC1, 'B', 'tok-c1');
dbV1.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run(svC2, 'B', 'tok-c2');
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('tc1', svC1, stC1.planDigest, 4, JSON.stringify(mkExtDone(stC1, 'B')));
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('tc2', svC2, stC2.planDigest, 4, JSON.stringify(mkExtDone(stC2, 'B')));

// Also seed a legacy V1 reconciled stopped read-only intake + newer settled transfer on intake-ok.json:
const svInt = hash({threadId: 'A', cwd: process.cwd(), scope: 'sc-int-v1'});
const svExt = hash({threadId: 'A', cwd: process.cwd(), scope: 'sc-ext-v1'});
const stInt = mkInit('t-int-v1', svInt, 'A', 'intake-ok.json', 'eint');
const intDone = {...mkIntakeStopped(stInt), phase: 'external-target-reconciled', writer: 'source', writerThreadId: 'A', sourceRecovery: 'current-source', reconciliation: {originalSourceRecovery: 'retained'}};
const stExt = mkInit('t-ext-v1', svExt, 'A', 'intake-ok.json', 'eext');
dbV1.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run(svInt, 'A', 'tok-int');
dbV1.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run(svExt, 'T-int', 'tok-ext');
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('t-int-v1', svInt, stInt.planDigest, 3, JSON.stringify(intDone));
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('t-ext-v1', svExt, stExt.planDigest, 5, JSON.stringify(mkExtDone(stExt, 'T-int')));
dbV1.close();

const rwV1 = openCarrierRecorder({path: process.argv[3]});
// Trigger v1->v2 upgrade via independent scope bind:
rwV1.bindScope('trigger-upgrade', 'X');
const dbV2Check = new DatabaseSync(process.argv[3], {readOnly: true});
const sameRowBefore = dbV2Check.prepare("SELECT scope_ref, transfer_id, writer_thread_id, record_seq, provenance FROM settled_outputs WHERE output_path = 'same.json'").get();
const same2RowBefore = dbV2Check.prepare("SELECT scope_ref, transfer_id, writer_thread_id, record_seq, provenance FROM settled_outputs WHERE output_path = 'same2.json'").get();
const intRow = dbV2Check.prepare("SELECT writer_thread_id, provenance FROM settled_outputs WHERE output_path = 'intake-ok.json'").get();
dbV2Check.close();

const scopesBefore = rwV1.listScopes();
const sumSameBefore = rwV1.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['same.json']});
const sumSame2Before = rwV1.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['same2.json']});
const sumInt = rwV1.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['intake-ok.json']});
let blockAOnSame = null;
const tryASame = mkInit('ta-same', svSame, 'A', 'same.json', 'e-try');
try { rwV1.beginWithScope('ta-same', tryASame.planDigest, tryASame); } catch (e) { blockAOnSame = e.code; }

// Confirmed writer B starts and settles a new transfer B -> C on same.json:
const stBC = mkInit('t-bc', svSame, 'B', 'same.json', 'ebc');
const bBC = rwV1.beginWithScope('t-bc', stBC.planDigest, stBC);
const cBC = rwV1.compareAndSet('t-bc', bBC.revision, mkExtDone(stBC, 'C'), bBC.lease);
rwV1.settleExternal('t-bc', cBC.revision, cBC.lease);
const scopesAfter = rwV1.listScopes();
const sumSameAfter = rwV1.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['same.json']});
rwV1.close();

console.log(JSON.stringify({
  afterIntakeCloseOrigWriter: afterIntakeCloseRec.state.reconciliation.originalWriter,
  sumAfterIntakeClose,
  afterConfirmedReturnOrigWriter: afterConfirmedReturn.state.reconciliation.originalWriter,
  formerTargetBlocked,
  rowsA,
  sameRowBefore, same2RowBefore, intRow,
  scopesBefore, sumSameBefore, sumSame2Before, sumInt, blockAOnSame,
  scopesAfter, sumSameAfter,
}));
'''
        with tempfile.TemporaryDirectory(prefix='accord-b1-b2-') as directory:
            p1, p2 = str(Path(directory) / 'b1.sqlite'), str(Path(directory) / 'b2.sqlite')
            run = subprocess.run(['node', '-e', script, str(PLUGIN_RECORDER), p1, p2],
                                 cwd=ROOT, text=True, encoding='utf-8', capture_output=True, timeout=20)
            self.assertEqual(run.returncode, 0, run.stderr)
            out = json.loads(run.stdout)
            self.assertEqual((out['afterIntakeCloseOrigWriter'], out['sumAfterIntakeClose']['writerOwnership'],
                              out['sumAfterIntakeClose']['delegatedCheckpointOutputs'],
                              out['sumAfterIntakeClose']['relevantScopes'][0]['writerThreadId']),
                             ('source', 'delegated', ['a.json'], 'T2'))
            self.assertEqual((out['afterConfirmedReturnOrigWriter'], out['formerTargetBlocked']), ('target', 'WRITER_CONFLICT'))
            self.assertEqual({r['output_path']: (r['writer_thread_id'], r['provenance']) for r in out['rowsA']},
                             {'a.json': ('T2', 'ordered'), 'ret2.json': ('S', 'ordered')})
            self.assertEqual((out['sameRowBefore']['transfer_id'], out['sameRowBefore']['writer_thread_id'],
                              out['sameRowBefore']['record_seq'], out['sameRowBefore']['provenance']),
                             (None, 'B', 0, 'legacy-v1-same-owner-unordered'))
            self.assertEqual((out['same2RowBefore']['scope_ref'], out['same2RowBefore']['transfer_id'],
                              out['same2RowBefore']['writer_thread_id'], out['same2RowBefore']['provenance']),
                             (None, None, 'B', 'legacy-v1-same-owner-unordered'))
            self.assertEqual((out['intRow']['writer_thread_id'], out['intRow']['provenance']),
                             ('T-int', 'legacy-v1-single'))
            self.assertEqual(out['sumInt']['writerOwnership'], 'delegated')
            s_same_before = next(s for s in out['scopesBefore'] if s['transferId'] is None and 'same.json' in s['writeOutputs'])
            self.assertFalse(s_same_before['orderingProven'])
            self.assertEqual((out['sumSameBefore']['writerOwnership'], out['sumSameBefore']['orderingProven'],
                              out['sumSameBefore']['delegatedCheckpointOutputs']),
                             ('delegated', False, ['same.json']))
            self.assertEqual((out['sumSame2Before']['writerOwnership'], out['sumSame2Before']['orderingProven'],
                              out['sumSame2Before']['delegatedCheckpointOutputs']),
                             ('delegated', False, ['same2.json']))
            self.assertEqual(out['blockAOnSame'], 'WRITER_CONFLICT')
            s_same_after = next(s for s in out['scopesAfter'] if s['scopeRef'] == s_same_before['scopeRef'])
            self.assertEqual((s_same_after['transferId'], s_same_after['writerThreadId'], s_same_after['orderingProven']),
                             ('t-bc', 'C', True))
            self.assertEqual((out['sumSameAfter']['writerOwnership'], out['sumSameAfter']['orderingProven'],
                              out['sumSameAfter']['relevantScopes'][0]['writerThreadId']),
                             ('delegated', True, 'C'))

    def test_readonly_v1_and_v2_provenance_parity_and_historical_query_budget(self):
        script = r'''
const {openCarrierRecorder} = require(process.argv[1]);
const {DatabaseSync} = require('node:sqlite');
const crypto = require('node:crypto');
const hash = (v) => crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');
const src = (id) => ({kind: 'codex-mcp-request-metadata', threadId: id, sessionTreeId: id, turnId: 't', callId: 'c'});
const makePlan = (sid, outPath) => ({scopeRef: sid, cwd: process.cwd(), deadlineMs: Date.now() + 60000, sandbox: 'workspace-write', intake: sid, writeScope: {authoritySourceRef: 'd', outputs: [{path: outPath, expectedSha256: null, expectedEffect: 'W'}]}});
const mkInit = (tid, sid, srcId, outPath, epoch) => {
  const plan = makePlan(sid, outPath), source = src(srcId), basis = {epoch};
  return {kind: 'external-source-handoff/v1', transferId: tid, scopeRef: sid, plan, source, basis, planDigest: hash({plan, source, basis}), writer: 'source', writerThreadId: srcId, phase: 'prepared'};
};
const closed = {closed: true, primaryProcessClosed: true, exitObserved: true, closeObserved: true, exitCode: 0, forced: false, signal: null, pid: 6666, recoveryRequired: false, terminationAttempt: null};
const mkExtDone = (initObj, targetId) => ({
  ...initObj, phase: 'external-completed', writer: 'target', writerThreadId: targetId, target: {threadId: targetId},
  connection: {connectionId: 'conn-e', hostVersion: 'f'}, turnStarts: 3, sourceRecovery: 'controller-owned', pendingEffect: null,
  release: {kind: 'cooperative-duty-release', sourceThreadId: initObj.source.threadId, callId: initObj.source.callId, epoch: initObj.basis.epoch},
  firstContinuation: {threadId: targetId, turnId: 'tc', terminal: 'completed'},
  postReleaseTurn: {threadId: targetId, turnId: 'tp', terminal: 'completed', observedAfterRelease: true, events: [{method: 'item/completed'}]},
  verification: {prepare: 'p', targetCreated: 'tc', commit: 'cm', release: 'rl', result: 'rs', closed: 'cl'}, nativeClosed: closed,
});

// 1. V1 vs V2 exact-output-set provenance parity across 6 queries:
const dbV1 = new DatabaseSync(process.argv[2]);
dbV1.exec(`
  PRAGMA journal_mode=WAL;
  CREATE TABLE metadata (key TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL) WITHOUT ROWID;
  CREATE TABLE scopes (scope_ref TEXT PRIMARY KEY NOT NULL, writer_thread_id TEXT NOT NULL, active_transfer_id TEXT, fence_token TEXT NOT NULL) WITHOUT ROWID;
  CREATE TABLE transfers (transfer_id TEXT PRIMARY KEY NOT NULL, scope_ref TEXT NOT NULL, plan_digest TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision >= 0), state_json TEXT NOT NULL, settled INTEGER NOT NULL CHECK(settled IN (0, 1))) WITHOUT ROWID;
`);
dbV1.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)').run('module_id', 'yiyuan-accord/carrier-recorder');
dbV1.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)').run('schema_version', '1');

// 1a. s-multi: two settled transfers on distinct outputs (m1.json -> T1, m2.json -> T2)
const tm1 = mkInit('tm1', 's-multi', 'A', 'm1.json', 'em1');
const tm2 = mkInit('tm2', 's-multi', 'T1', 'm2.json', 'em2');
dbV1.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run('s-multi', 'T2', 'tok-m');
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('tm1', 's-multi', tm1.planDigest, 5, JSON.stringify(mkExtDone(tm1, 'T1')));
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('tm2', 's-multi', tm2.planDigest, 5, JSON.stringify(mkExtDone(tm2, 'T2')));
const tm3 = mkInit('tm3', 's-multi', 'T2', 'm3.json', 'em3');
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 0)').run('tm3', 's-multi', tm3.planDigest, 0, JSON.stringify(tm3));
dbV1.prepare('UPDATE scopes SET active_transfer_id = ? WHERE scope_ref = ?').run('tm3', 's-multi');


// 1b. Cross-scope same-owner (same-cross.json -> B across s-c1 & s-c2)
const tc1 = mkInit('tc1', 's-c1', 'A', 'same-cross.json', 'ec1');
const tc2 = mkInit('tc2', 's-c2', 'A', 'same-cross.json', 'ec2');
dbV1.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run('s-c1', 'B', 'tok-c1');
dbV1.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run('s-c2', 'B', 'tok-c2');
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('tc1', 's-c1', tc1.planDigest, 5, JSON.stringify(mkExtDone(tc1, 'B')));
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('tc2', 's-c2', tc2.planDigest, 5, JSON.stringify(mkExtDone(tc2, 'B')));

// 1c. Ambiguous output (amb.json: B and confirmed A return on s-amb held by A)
const tax = mkInit('tax', 's-amb', 'A', 'amb.json', 'eax');
const tay = mkInit('tay', 's-amb', 'A', 'amb.json', 'eay');
dbV1.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run('s-amb', 'A', 'tok-a');
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('tax', 's-amb', tax.planDigest, 5, JSON.stringify(mkExtDone(tax, 'B')));
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('tay', 's-amb', tay.planDigest, 5, JSON.stringify({...tay, writer: 'source', writerThreadId: 'A', phase: 'external-target-reconciled'}));

// 1d. Unrelated single-settled output (ind.json -> D on s-ind)
const tind = mkInit('tind', 's-ind', 'A', 'ind.json', 'eind');
dbV1.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?)').run('s-ind', 'D', 'tok-d');
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 1)').run('tind', 's-ind', tind.planDigest, 5, JSON.stringify(mkExtDone(tind, 'D')));
const failed = {...mkInit('tind-fail', 's-ind', 'D', 'next.json', 'efail'), phase: 'held',
  sourceRecovery: 'retained', pendingEffect: null, continuationTurn: null,
  failure: {writerTransferred: false, targetThreadId: null}};
dbV1.prepare('INSERT INTO transfers VALUES (?, ?, ?, ?, ?, 0)').run(
  failed.transferId, 's-ind', failed.planDigest, 1, JSON.stringify(failed));
dbV1.prepare('UPDATE scopes SET active_transfer_id = ? WHERE scope_ref = ?').run(failed.transferId, 's-ind');

dbV1.close();

const pick = (s) => ({
  writerOwnership: s.writerOwnership,
  reason: s.reason ?? null,
  orderingProven: s.orderingProven,
  delegatedCheckpointOutputs: s.delegatedCheckpointOutputs,
  sourceWriterRelinquished: s.sourceWriterRelinquished,
  delegatedCount: s.counts.delegated,
});
const querySets = [
  ['same-cross.json'],
  ['ind.json'],
  ['clean.json'],
  ['m1.json'],
  ['amb.json'],
  [],
];
const ro1 = openCarrierRecorder({path: process.argv[2], readOnly: true});
const v1Summaries = querySets.map((outs) => pick(ro1.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: outs})));
const v1ListOrder = ro1.listScopes().find((row) => row.scopeRef === 's-multi').orderingProven;
ro1.close();

// Trigger atomic upgrade on unrelated bind:
const rwUp = openCarrierRecorder({path: process.argv[2]});
rwUp.bindScope('trigger-parity', 'A');
const v2Summaries = querySets.map((outs) => pick(rwUp.summarizeOwnership({sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: outs})));
const v2ListOrder = rwUp.listScopes().find((row) => row.scopeRef === 's-multi').orderingProven;
const activeLegacy = rwUp.read('tm3', 's-multi');
const complete = rwUp.compareAndSet('tm3', activeLegacy.revision, mkExtDone(tm3, 'T3'), activeLegacy.lease);
rwUp.settleExternal('tm3', complete.revision, complete.lease);
const afterListOrder = rwUp.listScopes().find((row) => row.scopeRef === 's-multi').orderingProven;
const earlierOutput = pick(rwUp.summarizeOwnership({
  sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['m1.json'],
}));

const stoppedLegacy = rwUp.read(failed.transferId, 's-ind');
rwUp.settleFailedTransfer(failed.transferId, stoppedLegacy.revision, stoppedLegacy.lease, {
  kind: 'failed-transfer', originalPhase: 'held', originalPendingEffect: null, originalFailure: failed.failure,
  connection: {connectionId: 'conn', hostVersion: 'fixture'}, sourceReadDigest: 'a'.repeat(64),
  targetReadDigest: null, verificationSourceRef: 'review',
  evidenceRefs: {priorAttempt: 'p', effects: 'e', sourceRecovery: 's', target: 't'},
});
const afterFailure = pick(rwUp.summarizeOwnership({
  sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['ind.json'],
}));
rwUp.close();

// 2. Early pre-provenance 6-column candidate v2 DB must reject fail-closed with SCHEMA_UNKNOWN:
const earlyDb = new DatabaseSync(process.argv[3]);
earlyDb.exec(`
  PRAGMA journal_mode=WAL;
  CREATE TABLE metadata (key TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL) WITHOUT ROWID;
  CREATE TABLE reserved_outputs (output_key TEXT PRIMARY KEY NOT NULL, scope_ref TEXT NOT NULL, transfer_id TEXT NOT NULL, output_path TEXT NOT NULL) WITHOUT ROWID;
  CREATE TABLE settled_outputs (output_key TEXT PRIMARY KEY NOT NULL, scope_ref TEXT NOT NULL, transfer_id TEXT NOT NULL, writer_thread_id TEXT NOT NULL, output_path TEXT NOT NULL, record_seq INTEGER NOT NULL CHECK(record_seq > 0)) WITHOUT ROWID;
  CREATE TABLE scopes (scope_ref TEXT PRIMARY KEY NOT NULL, writer_thread_id TEXT NOT NULL, active_transfer_id TEXT, fence_token TEXT NOT NULL, last_transfer_id TEXT, last_record_seq INTEGER NOT NULL DEFAULT 0 CHECK(last_record_seq >= 0)) WITHOUT ROWID;
  CREATE TABLE transfers (transfer_id TEXT PRIMARY KEY NOT NULL, scope_ref TEXT NOT NULL, plan_digest TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision >= 0), state_json TEXT NOT NULL, settled INTEGER NOT NULL CHECK(settled IN (0, 1)), record_seq INTEGER NOT NULL CHECK(record_seq > 0)) WITHOUT ROWID;
  CREATE INDEX idx_scopes_writer ON scopes(writer_thread_id);
  CREATE INDEX idx_scopes_active ON scopes(active_transfer_id) WHERE active_transfer_id IS NOT NULL;
  CREATE INDEX idx_scopes_seq ON scopes(last_record_seq DESC, scope_ref ASC);
  CREATE INDEX idx_reserved_outputs_scope ON reserved_outputs(scope_ref);
  CREATE INDEX idx_settled_outputs_scope ON settled_outputs(scope_ref);
  CREATE INDEX idx_settled_outputs_writer ON settled_outputs(writer_thread_id);
`);
earlyDb.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)').run('module_id', 'yiyuan-accord/carrier-recorder');
earlyDb.prepare('INSERT INTO metadata(key, value) VALUES (?, ?)').run('schema_version', '2');
earlyDb.close();
let earlyRoErr = null, earlyRwErr = null;
try { openCarrierRecorder({path: process.argv[3], readOnly: true}); } catch (e) { earlyRoErr = e.code; }
try { openCarrierRecorder({path: process.argv[3]}); } catch (e) { earlyRwErr = e.code; }

// 3. Historical-scope observation budget & query plans on 600 scopes:
const rwBig = openCarrierRecorder({path: process.argv[4], create: true});
rwBig.close();
const rawBig = new DatabaseSync(process.argv[4]);
rawBig.exec('BEGIN IMMEDIATE');
const insScope = rawBig.prepare('INSERT INTO scopes VALUES (?, ?, NULL, ?, ?, ?)');
const insTransfer = rawBig.prepare('INSERT INTO transfers VALUES (?, ?, ?, 5, ?, 1, ?)');
const insSettled = rawBig.prepare("INSERT INTO settled_outputs VALUES (?, ?, ?, ?, ?, ?, 'ordered')");
let seq = 0;
for (let i = 0; i < 600; i++) {
  const sid = `h-${String(i).padStart(4, '0')}`;
  if (i < 300) {
    insScope.run(sid, 'A', `tok-${i}`, null, 0);
  } else if (i < 595) {
    seq += 1;
    const tid = `th-${i}`;
    const st = mkInit(tid, sid, 'A', `src-${i}.json`, `eh-${i}`);
    insScope.run(sid, 'A', `tok-${i}`, tid, seq);
    insTransfer.run(tid, sid, st.planDigest, JSON.stringify({...st, phase: 'failed-source-reconciled'}), seq);
  } else {
    seq += 1;
    const tid = `td-${i}`;
    const st = mkInit(tid, sid, 'A', `del-${i}.json`, `ed-${i}`);
    insScope.run(sid, 'T-del', `tok-${i}`, tid, seq);
    insTransfer.run(tid, sid, st.planDigest, JSON.stringify(mkExtDone(st, 'T-del')), seq);
    const outputPath = st.plan.writeScope.outputs[0].path;
    const absoluteOutput = require('node:path').resolve(outputPath);
    const outputKey = process.platform === 'win32' ? absoluteOutput.toLowerCase() : absoluteOutput;
    insSettled.run(outputKey, sid, tid, 'T-del', outputPath, seq);
  }
}
rawBig.exec('COMMIT');
rawBig.close();

const prepared = new Set();
const nativePrepare = DatabaseSync.prototype.prepare;
const roBig = openCarrierRecorder({path: process.argv[4], readOnly: true});
DatabaseSync.prototype.prepare = function (sql) {
  prepared.add(sql);
  return nativePrepare.call(this, sql);
};
const query = {sourceThreadId: 'A', cwd: process.cwd(), checkpointOutputs: ['del-599.json']};
let sparse, dense, bigScopes;
try {
  sparse = roBig.summarizeOwnership(query);
  dense = roBig.summarizeOwnership({...query, sourceThreadId: 'fresh-source'});
  roBig.summarizeOwnership({...query, checkpointOutputs: []});
  bigScopes = roBig.listScopes();
} finally {
  DatabaseSync.prototype.prepare = nativePrepare;
  roBig.close();
}
const planConnection = new DatabaseSync(process.argv[4], {readOnly: true});
const plansFor = (matches) => [...prepared].filter(matches).map((sql) =>
  planConnection.prepare('EXPLAIN QUERY PLAN ' + sql).all(
    ...Array((sql.match(/\?/g) ?? []).length).fill(null),
  ).map((row) => row.detail));
const delegatePlans = plansFor((sql) => sql.includes('scopes') && sql.includes('settled_outputs'));
const historyPlans = plansFor((sql) => sql.includes('FROM transfers') && sql.includes('HAVING COUNT(*) > 1'));
planConnection.close();

console.log(JSON.stringify({
  v1Summaries, v2Summaries, v1ListOrder, v2ListOrder, afterListOrder, earlierOutput, afterFailure,
  earlyRoErr, earlyRwErr,
  delegatePlans, historyPlans,
  sparse: {counts: sparse.counts, relevant: sparse.relevantScopes.length, outputs: sparse.delegatedCheckpointOutputs},
  dense: {counts: dense.counts, relevant: dense.relevantScopes.length, outputs: dense.delegatedCheckpointOutputs},
  scopes: bigScopes.length,
}));
'''
        with tempfile.TemporaryDirectory(prefix='accord-parity-budget-') as directory:
            paths = [str(Path(directory) / f'p{i}.sqlite') for i in range(1, 4)]
            run = subprocess.run(['node', '-e', script, str(PLUGIN_RECORDER), *paths],
                                 cwd=ROOT, text=True, encoding='utf-8', capture_output=True, timeout=20)
            self.assertEqual(run.returncode, 0, run.stderr)
            out = json.loads(run.stdout)
            self.assertEqual(out['v1Summaries'], out['v2Summaries'])
            same_cross, ind, clean, multi, amb, unfilt = out['v1Summaries']
            self.assertEqual((same_cross['writerOwnership'], same_cross['orderingProven'], same_cross['delegatedCheckpointOutputs']),
                             ('delegated', False, ['same-cross.json']))
            self.assertEqual((ind['writerOwnership'], ind['orderingProven'], ind['delegatedCheckpointOutputs']),
                             ('delegated', True, ['ind.json']))
            self.assertEqual((clean['writerOwnership'], clean['orderingProven']), ('source', True))
            self.assertEqual((multi['writerOwnership'], multi['orderingProven']), ('delegated', False))
            self.assertEqual((out['v1ListOrder'], out['v2ListOrder'], out['afterListOrder']), (False, False, False))
            self.assertEqual((out['earlierOutput']['writerOwnership'], out['earlierOutput']['orderingProven']),
                             ('delegated', False))
            self.assertEqual((amb['writerOwnership'], amb['reason'], amb['orderingProven'], amb['delegatedCheckpointOutputs']),
                             ('unknown', 'LEGACY_V1_ORDERING_AMBIGUOUS', False, []))
            self.assertEqual((out['afterFailure']['writerOwnership'], out['afterFailure']['orderingProven']),
                             ('delegated', True))
            self.assertEqual((unfilt['writerOwnership'], unfilt['reason'], unfilt['orderingProven']),
                             ('unknown', 'LEGACY_V1_ORDERING_AMBIGUOUS', False))
            self.assertEqual((out['earlyRoErr'], out['earlyRwErr']), ('SCHEMA_UNKNOWN', 'SCHEMA_UNKNOWN'))
            self.assertEqual(len(out['delegatePlans']), 2)
            for plan in out['delegatePlans']:
                self.assertIn('idx_settled_outputs_scope', '\n'.join(plan))
                self.assertNotIn('UNION USING TEMP B-TREE', '\n'.join(plan))
            self.assertTrue(out['historyPlans'])
            for plan in out['historyPlans']:
                self.assertNotIn('CORRELATED SCALAR SUBQUERY', '\n'.join(plan))
            for mode, expected_delegated, expected_relevant in (('sparse', 5, 5), ('dense', 600, 8)):
                summary = out[mode]
                self.assertEqual((summary['counts']['scopes'], summary['counts']['delegated'],
                                  summary['relevant'], summary['outputs']),
                                 (600, expected_delegated, expected_relevant, ['del-599.json']))
            self.assertEqual(out['scopes'], 600)


if __name__ == "__main__":
    unittest.main()
