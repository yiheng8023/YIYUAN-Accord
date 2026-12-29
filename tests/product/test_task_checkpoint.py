"""Executable local task behavior; native Hook loading and model behavior are separate."""
import json
import base64
import sys
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from copy import deepcopy
from itertools import product
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone


RUNTIME = Path(__file__).resolve().parents[2] / "runtime/task-checkpoint.cjs"
CODEX_PACKAGE = RUNTIME.parents[1] / 'plugins/yiyuan-accord-codex'
COORDINATION_ENTRY = Path('skills/deliver-demand-driven-outcome/SKILL.md')
FOUNDATION = COORDINATION_ENTRY.parent / 'references/meta-guidance.md'
SPECIALISTS = ('coordinate-capabilities', 'maintain-task-continuity',
               'verify-and-close-outcome', 'manage-plugin-lifecycle')


_MCP_FIXTURE_ROOT = Path(__file__).resolve().parents[2]
if str(_MCP_FIXTURE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MCP_FIXTURE_ROOT))
from tests.product.test_native_state_mcp import (
    assert_fields, NativeStateMcpFixture, StoredTaskStateFixture, read_fixture_json, receipt_sibling, source_part, write_fixture_json,
    append_assistant_padding, completed_user_input, output_contract, write_failure_marker, rollout_event, rollout_item, rollout_record,
    hook_input_provenance, host_input_provenance, input_text, rollout_text_message, typed_user_text,
    applied_settings, started_root, task_started,
)


def hook_context(reply):
    return reply['hookSpecificOutput']['additionalContext']


def expected_version_fields(snapshot):
    return {'epoch': snapshot['epoch'], 'expectedRevision': snapshot['revision']}


class TaskCheckpointTests(StoredTaskStateFixture, unittest.TestCase):

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="accord-checkpoint-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.work = self.root / "work"
        self.work.mkdir()
        self.state = self.root / "state"
        self.environment = {**os.environ, "YIYUAN_ACCORD_TASK_STATE_DIR": str(self.state)}
        self.node = shutil.which("node")
        self.assertIsNotNone(self.node)
        (self.work / "source.json").write_text('{"units":60}', encoding="utf-8")
        (self.work / "keep.txt").write_bytes(b"user-owned input\n")
        self.submit_prompt("Deliver both files from the source and preserve the input.")

    def run_node(self, arguments, *, input_data=None, encoding="utf-8", timeout=10):
        return subprocess.run([self.node, *arguments], input=input_data, encoding=encoding,
                              capture_output=True, env=self.environment, cwd=self.work, timeout=timeout)

    def write_preload(self, name, script):
        self.preload = self.root / name
        self.preload.write_text(script, encoding="utf-8")

    def submit_with_preload(self, preload):
        return self.run_node(['--require', str(preload), str(RUNTIME), '--hook', 'UserPromptSubmit'],
            input_data='{}')

    def workspace_failure_marker(self):
        key = str(self.work).lower() if os.name == 'nt' else str(self.work)
        return self.state / (hashlib.sha256(key.encode()).hexdigest() + '.workspace-input-failure.json')

    def assert_exit_ok(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)

    def invoke(self, request, *, hook=False, success=True):
        request = {"session_id": getattr(self, 'session', 'test-session'), "cwd": str(self.work), **request}
        preload = ['--require', str(self.preload)] if hasattr(self, 'preload') else []
        result = self.run_node([*preload, str(RUNTIME), *(["--hook", request['hook_event_name']] if hook else [])],
            input_data=json.dumps(request))
        if success:
            self.assert_exit_ok(result)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        return result.stderr

    def command(self, operation, *, success=True, **fields):
        return self.invoke({'op': operation, **fields}, success=success)

    def read_native_input(self, **fields):
        return self.command('read-native-input', **fields)

    def command_at(self, operation, snapshot, **fields):
        return self.command(operation, **expected_version_fields(snapshot), **fields)

    def event(self, name, **fields):
        return self.invoke({"hook_event_name": name, **fields}, hook=True)

    def assert_empty_stop(self, **fields):
        self.assertEqual(self.event('Stop', **fields), {})

    def resume_session(self):
        return self.event('SessionStart', source='resume')

    def lock_receipt(self):
        lock = Path(str(self.receipt_path()) + '.lock')
        write_fixture_json(lock, {'pid': os.getpid()})
        return lock

    def reject_locked_prompt(self, prompt):
        lock = self.lock_receipt()
        try:
            self.rejected_prompt(prompt)
        finally:
            lock.unlink()  # This test owns the still-live competing lock.

    def rejected_prompt(self, prompt, **fields):
        return self.invoke({'hook_event_name': 'UserPromptSubmit', 'prompt': prompt, **fields},
                           hook=True, success=False)

    def legacy_callback(self):
        """Seed a pre-withdrawal state for historical compatibility checks only."""
        file = self.checkpoint_path()
        state = read_fixture_json(file)
        reason = 'Historical Accord continuation callback fixture.'
        state['continuation'] = reason
        write_fixture_json(file, state)
        return reason

    def test_legacy_stop_is_noop_even_with_safe_unfinished_work_and_old_env(self):
        self.environment['YIYUAN_ACCORD_STOP_MAX_CONTINUATIONS'] = '99'
        self.environment['YIYUAN_ACCORD_STOP_MAX_ELAPSED_MS'] = '99999999'
        self.submit_prompt('Deliver the approved files.')
        self.bind(canContinue=True)
        for total in (None, 50, 51, 60):
            if total is not None:
                self.write_outputs(total=total)
            before = self.state_snapshot()
            for fields in ({}, {'stop_hook_active': True}, {'turn_id': 'a-different-turn'}):
                self.assert_empty_stop(**fields)
            self.assert_unchanged(before)
        receipt = self.read_receipt()
        self.assertNotIn('stopBudget', receipt)
        self.assertNotIn('stopContinuationHistory', receipt)
        self.assertNotIn('continuation', self.status()['checkpoint'])

    def test_historical_stop_metadata_is_preserved_without_execution_or_user_authority(self):
        self.bind()
        receipt_file = self.receipt_path()
        receipt = read_fixture_json(receipt_file)
        reason = 'A callback issued by a historical runtime.'
        old_budget = {'schema': 1, 'inputId': 'historical', 'consumedContinuations': 2,
                      'continuationPromptHashes': [hashlib.sha256(reason.encode()).hexdigest()]}
        receipt['stopBudget'] = old_budget
        receipt['stopContinuationHistory'] = [{'promptSha256': hashlib.sha256(reason.encode()).hexdigest(),
                                               'inputId': 'historical'}]
        write_fixture_json(receipt_file, receipt)
        before = self.state_snapshot()
        self.assertEqual(self.submit_prompt(reason, turn_id='old-callback'), {})
        self.assert_empty_stop()
        self.assert_unchanged(before)
        self.submit_prompt('A genuine new decision.', turn_id='human-turn')
        current = self.status()
        after = self.state_snapshot()
        self.assertEqual(self.submit_prompt(reason), {})
        self.assert_unchanged(after)
        self.assertEqual(self.status(), current)
        saved = read_fixture_json(receipt_file)
        self.assertEqual(saved['stopBudget'], old_budget)
        self.assertEqual(saved['stopContinuationHistory'], receipt['stopContinuationHistory'])

    def status(self, *, success=True, **fields):
        return self.command('status', success=success, **fields)

    def assert_replay(self, expected):
        self.assertIs(self.status()['needsNativeReplay'], expected)

    def assert_status_error(self, reason):
        self.assertIn(reason, self.status(success=False))

    def test_receipt_must_belong_to_the_requested_task_before_read_or_append(self):
        target = self.receipt_path()
        self.submit_prompt("Only for the other task.", session_id="another-session")
        foreign, = (path for path in self.state.glob('*.input.json') if path != target)
        target.write_bytes(foreign.read_bytes())
        before = self.state_snapshot()
        for operation in ("read-native-input", "status"):
            error = self.command(operation, success=False)
            self.assertIn("invalid-recovery-input-identity", error)
            self.assertNotIn("Only for the other task", error)
            self.assert_unchanged(before)
        error = self.invoke({"hook_event_name": "UserPromptSubmit", "prompt": "Continue."},
                            hook=True, success=False)
        self.assertIn("invalid-recovery-input-identity", error)
        self.assertEqual(target.read_bytes(), foreign.read_bytes())
        self.assertTrue(receipt_sibling(target, '.input-failure.json').is_file())

    def test_legacy_receipt_checks_current_and_resume_sources_independently(self):
        target = self.receipt_path()
        self.submit_prompt("Check the original.", model="test", turn_id="t1",
                           transcript_path=str(self.root / "turn.jsonl"))
        original = self.read_receipt()
        original.pop("taskId", None)
        write_fixture_json(target, original)
        self.read_native_input()
        other = self.root / "other"
        other.mkdir()
        for source in ("nativeContextSource", "nativeInputBasis"):
            for field, value in (("sessionId", "another-session"), ("cwd", str(other))):
                with self.subTest(source=source, field=field):
                    changed = deepcopy(original)
                    locator = changed[source] if source == "nativeContextSource" else changed[source]["source"]
                    locator[field] = value
                    write_fixture_json(target, changed)
                    before = self.state_snapshot()
                    self.assertIn("invalid-recovery-input-identity",
                                  self.command("read-native-input", success=False))
                    self.assert_status_error("invalid-recovery-input-identity")
                    self.assert_unchanged(before)
        write_fixture_json(target, original)
        self.resume_session()
        resumed = self.read_receipt()
        self.assertIsNone(resumed["nativeContextSource"])
        resumed["nativeInputBasis"]["source"]["sessionId"] = "other"
        write_fixture_json(target, resumed)
        self.assertIn("invalid-recovery-input-identity", self.command("read-native-input", success=False))
        # Old receipts without any locator are still readable, with no claim of verified origin.
        resumed.pop("nativeInputBasis")
        resumed.pop("taskId", None)
        write_fixture_json(target, resumed)
        self.read_native_input()
        self.assertFalse(self.status()['nativeContextSourceAvailable'])

    def test_status_distinguishes_missing_stored_receipt_from_failure_watermarks(self):
        receipt = self.receipt_path()
        session_marker = receipt_sibling(receipt, '.input-failure.json')
        workspace_marker = self.workspace_failure_marker()
        receipt.unlink()  # No native input was captured for this task.
        for scopes in (('session',), ('workspace',), ('session', 'workspace')):
            with self.subTest(scopes=scopes):
                for scope, marker in (('session', session_marker), ('workspace', workspace_marker)):
                    if scope in scopes:
                        write_fixture_json(marker, {'schema': 1, 'generation': 'private-' + scope})
                    elif marker.exists():
                        marker.unlink()
                before = self.state_snapshot()
                current = self.status()
                self.assertEqual(current['inputSource'], 'missing-stored-input-receipt')
                self.assertEqual(current['inputReceipt'], {
                    'present': False, 'failureWatermarkScopes': list(scopes)})
                self.assertTrue(current['needsNativeReplay'])
                self.assertFalse(current['recoveryInputs']['available'])
                self.assertNotIn('private-', json.dumps(current))
                self.assert_unchanged(before)
                self.assertIn('native-replay', self.command('bind', epoch=current['epoch'],
                    expectedRevision=0, success=False))

    def test_status_receipt_presence_and_markers_do_not_claim_current_input(self):
        receipt = self.receipt_path()
        saved = read_fixture_json(receipt)
        saved.pop('inputSource')
        saved.pop('nativeInputs')
        write_fixture_json(receipt, saved)
        legacy = self.status()
        self.assertEqual(legacy['inputSource'], 'unspecified-legacy-receipt')
        self.assertEqual(legacy['inputReceipt'], {'present': True, 'failureWatermarkScopes': []})
        self.assertFalse(legacy['recoveryInputs']['available'])
        marker = write_failure_marker(receipt, 'private-failure')
        invalidated = self.status()
        self.assertEqual(invalidated['inputReceipt'], {'present': True, 'failureWatermarkScopes': ['session']})
        self.assertTrue(invalidated['needsNativeReplay'])
        marker_bytes = marker.read_bytes()
        self.submit_prompt('The actual retained current input.', recovery_epoch=invalidated['epoch'])
        recovered = self.status()
        self.assertEqual(recovered['inputReceipt'], invalidated['inputReceipt'])
        self.assertFalse(recovered['needsNativeReplay'])
        self.assertEqual(marker.read_bytes(), marker_bytes)
        self.assertNotIn('private-failure', json.dumps(recovered))

    def test_quarantined_new_session_retains_input_without_clearing_shared_loss(self):
        self.bind()
        self.pause()
        prior_files = self.state_snapshot()
        marker = self.workspace_failure_marker()
        write_fixture_json(marker, {'schema': 1, 'generation': 'earlier-unidentified-loss'})
        marker_bytes = marker.read_bytes()
        existing = self.status()
        prompt = '当前只核对材料，先不要发布。 Preserve this full native input. 🧭'
        hint = self.event('UserPromptSubmit', session_id='fresh-session', turn_id='fresh-turn', prompt=prompt)
        current = self.status(session_id='fresh-session')
        self.assertTrue(current['inputReceipt']['present'])
        self.assertEqual(current['inputSource'], 'quarantined-native-input')
        self.assertTrue(current['needsNativeReplay'])
        self.assertFalse(current['currentInputReconciled'])
        self.assertEqual(current['mode'], 'unbound')
        page = self.read_native_input(session_id='fresh-session')
        self.assertTrue(page['inputStatus']['needsNativeReplay'])
        self.assertEqual(page['entries'][0]['text'], prompt)
        self.assertEqual(page['entries'][0]['promptSha256'], hashlib.sha256(prompt.encode()).hexdigest())
        self.assertEqual(page['entries'][0]['source'], 'native-input-event')
        notice = hook_context(hint)
        self.assertIn('quarantin', notice.lower())
        self.assertIn("the host's current native user input supplies the complete request", notice)
        self.assertIn('the required materials are available', notice)
        self.assertIn('verified authority and independence from unresolved state', notice)
        self.assertLess(notice.index('Complete a self-contained read-only task directly'),
                        notice.index('When work depends on unresolved input'))
        self.assertLess(notice.index('hold the dependent steps'), notice.index('inspect_task_state/status'))
        self.assertIn('recovery token', notice)
        self.assert_empty_stop(session_id='fresh-session')
        self.assertIn('native-replay', self.command('bind', session_id='fresh-session',
            epoch=current['epoch'], expectedRevision=0, success=False))
        self.assertEqual({name: (self.state/name).read_bytes() for name in prior_files}, prior_files)
        self.assertEqual(marker.read_bytes(), marker_bytes)
        self.assertEqual(self.status()['epoch'], existing['epoch'])
        self.event('UserPromptSubmit', session_id='fresh-session', turn_id='fresh-turn', prompt=prompt,
            recovery_epoch=current['epoch'])
        replayed = self.read_native_input(session_id='fresh-session')
        self.assertFalse(replayed['inputStatus']['needsNativeReplay'])
        self.assertEqual([x['text'] for x in replayed['entries']], [prompt, prompt])
        self.assertEqual(replayed['entries'][1]['source'], 'retained-native-replay')
        self.assertEqual(replayed['entries'][1]['recoveryEpoch'], current['epoch'])
        self.assert_replay(True)
        self.assertEqual(self.status()['mode'], 'paused')

    def test_quarantined_capture_preserves_pause_and_interruption_flags(self):
        self.bind()
        self.pause()
        self.resume_session()
        self.event('Interrupt')
        receipt = self.receipt_path()
        marker = write_failure_marker(receipt, 'lost-native-input')
        before = self.status()
        state_file = self.checkpoint_path()
        checkpoint_bytes = state_file.read_bytes()
        marker_bytes = marker.read_bytes()
        self.submit_prompt('Explain progress only; keep the pause.', turn_id='new-turn')
        current = self.status()
        flags = self.read_native_input()['inputStatus']
        for name in ('needsNativeReplay', 'needsResumeReconciliation', 'interrupted'):
            self.assertTrue(flags[name])
        self.assertFalse(current['hostObservationCurrent'])
        self.assertFalse(current['nativeContextSourceAvailable'])
        self.assertEqual(current['mode'], 'paused')
        self.assertEqual(state_file.read_bytes(), checkpoint_bytes)
        self.assertEqual(marker.read_bytes(), marker_bytes)
        self.assertNotEqual(current['epoch'], before['epoch'])
        self.assertIn('native-replay-conflict', self.rejected_prompt('Earlier retained text',
            recovery_epoch=before['epoch']))
        self.assertEqual(self.status()['epoch'], current['epoch'])
        self.assert_empty_stop()

    def test_delayed_startup_cannot_acknowledge_unidentified_input_loss(self):
        # Native run_turn error paths can submit/record input before consuming
        # pending SessionStart(startup). No local receipt is not zero history.
        self.bind()
        self.pause('Another task is still paused.')
        old_files = self.state_snapshot()
        lost = self.run_node([str(RUNTIME), '--hook', 'UserPromptSubmit'], input_data='{')
        self.assertNotEqual(lost.returncode, 0)
        self.assertIn('invalid-json-input', lost.stderr)
        marker = next(self.state.glob('*.workspace-input-failure.json'))
        marker_bytes = marker.read_bytes()
        old_status = self.status()
        self.assertTrue(old_status['needsNativeReplay'])
        target = 'pending-startup-task'
        startup = self.run_node([str(RUNTIME.with_name('accord-hook.cjs'))],
            input_data=json.dumps({'hook_event_name': 'SessionStart', 'source': 'startup',
                'session_id': target, 'cwd': str(self.work),
                'model': 'test-model', 'turn_id': 'later-turn'}))
        self.assert_exit_ok(startup)
        self.assertIn('Accord task entry:', hook_context(json.loads(startup.stdout)))
        self.assertEqual(self.state_snapshot(),
                         {**old_files, marker.name: marker_bytes})
        prompt = 'Continue; the earlier request still applies.'
        self.event('UserPromptSubmit', session_id=target, turn_id='later-turn', prompt=prompt)
        current = self.status(session_id=target)
        self.assertTrue(current['needsNativeReplay'])
        assert_fields(self, current, {'inputSource': 'quarantined-native-input', 'mode': 'unbound'})
        page = self.read_native_input(session_id=target)
        self.assertEqual([entry['text'] for entry in page['entries']], [prompt])
        self.assertIn('native-replay', self.command('bind', session_id=target, epoch=current['epoch'],
            expectedRevision=0, success=False))
        self.assertEqual(marker.read_bytes(), marker_bytes)
        self.assertEqual({name: (self.state/name).read_bytes() for name in old_files}, old_files)
        self.assertEqual(self.status(), old_status)

    def test_failure_during_quarantined_capture_obsoletes_the_capture_epoch(self):
        receipt = self.receipt_path()
        marker = write_failure_marker(receipt, 'initial-loss')
        previous = self.status()
        script = r'''
const fs=require('node:fs'), helper=require(process.argv[1]);
const event=JSON.parse(process.argv[2]), marker=process.argv[3], rename=fs.renameSync;
let injected=false;
fs.renameSync=function(from,to) {
  if (!injected && to.endsWith('.input.json')) {
    injected=true;
    fs.writeFileSync(marker,JSON.stringify({schema:1,generation:'newer-concurrent-loss'}));
  }
  return rename.call(this,from,to);
};
process.stdout.write(JSON.stringify({hint:helper.hook(event),injected}));
'''
        event = {'hook_event_name': 'UserPromptSubmit', 'session_id': 'test-session',
                 'cwd': str(self.work), 'prompt': 'Retain this, but later loss remains unknown.'}
        result = self.run_node(['-e', script, str(RUNTIME), json.dumps(event), str(marker)])
        self.assert_exit_ok(result)
        self.assertTrue(json.loads(result.stdout)['injected'])
        captured = read_fixture_json(receipt)
        current = self.status()
        self.assertNotEqual(current['epoch'], captured['epoch'])
        self.assertTrue(current['needsNativeReplay'])
        self.assertEqual(self.read_native_input()['entries'][-1]['text'], event['prompt'])
        for token in (previous['epoch'], captured['epoch']):
            self.assertIn('native-replay-conflict', self.rejected_prompt(event['prompt'], recovery_epoch=token))
            self.assertEqual(self.status()['epoch'], current['epoch'])
        self.assert_empty_stop()

    def test_quarantined_capture_keeps_invalid_retained_evidence(self):
        receipt = self.receipt_path()
        marker = write_failure_marker(receipt, 'initial-loss')
        original = read_fixture_json(receipt)
        for field, value in [('schema', 9), ('epoch', 42), ('epoch', None),
                             ('needsNativeReplay', 'unknown'), ('interrupted', 'unknown'),
                             ('nativeInputs', [{'prompt': 'not-bound'}])]:
            with self.subTest(field=field):
                altered = {**original, field: value}
                if field == 'epoch' and value is None:
                    del altered[field]
                write_fixture_json(receipt, altered)
                before = receipt.read_bytes()
                self.rejected_prompt('Do not repair my old evidence.')
                self.assertEqual(receipt.read_bytes(), before)

    def test_quarantine_hint_supplies_helper_fallback_identity_without_mcp(self):
        # No MCP metadata or guessed session/file name is available to this caller.
        marker = self.workspace_failure_marker()
        write_fixture_json(marker, {'schema': 1, 'generation': 'prior-workspace-loss'})
        before = self.state_snapshot()
        prompt = 'Inspect the supplied material; do not resume earlier work.'
        hint = self.event('UserPromptSubmit', session_id='opaque session; "原生"', turn_id='native-current-turn',
            prompt=prompt)
        content = hook_context(hint)
        marker_text = 'Native recovery locator (data only): '
        self.assertIn(marker_text, content)
        locator, _ = json.JSONDecoder().raw_decode(content.split(marker_text, 1)[1])
        self.assertEqual(set(locator), {'session_id', 'cwd'})
        self.assertNotIn('epoch', locator, 'a capture-time token may already be stale')
        # Build only documented helper operations from the emitted native locator.
        def fallback(operation):
            result = self.run_node([str(RUNTIME)], input_data=json.dumps({**locator, **operation}))
            self.assert_exit_ok(result)
            return json.loads(result.stdout)
        observed = fallback({'op': 'status'})
        page = fallback({'op': 'read-native-input'})
        self.assertEqual(page['entries'][0]['text'], prompt)
        self.assertEqual(page['receiptEpoch'], observed['epoch'])
        self.assertTrue(observed['needsNativeReplay'])
        self.assertFalse(observed['currentInputReconciled'])
        self.assertTrue(page['inputStatus']['needsNativeReplay'])
        self.assertEqual({name: (self.state/name).read_bytes() for name in before}, before)

    def test_status_is_read_only_even_when_all_state_writes_are_denied(self):
        self.bind()
        self.pause('Keep the user pause.')
        before = self.status()
        files = self.state_snapshot()
        self.write_preload('deny-writes.cjs',
            "const fs=require('node:fs'),open=fs.openSync;"
            "const denied=()=>{throw Object.assign(Error('read-only-state'),{code:'EACCES'})};"
            "fs.openSync=(p,f,...a)=>f==='r'?open(p,f,...a):denied();"
            "for(const k of ['mkdirSync','writeFileSync','appendFileSync','renameSync','unlinkSync','writeSync','fsyncSync'])fs[k]=denied;")
        self.assertEqual(self.status(), before)
        self.assert_unchanged(files)

    def test_status_reports_corrupt_snapshot_sources_without_repair_or_content_leak(self):
        self.bind()
        self.pause('Keep the user pause.')
        receipt = self.receipt_path()
        checkpoint = self.checkpoint_path()
        marker = write_failure_marker(receipt, 'synthetic-failure')
        for source, label in ((receipt, 'input'), (checkpoint, 'checkpoint'), (marker, 'input-failure')):
            with self.subTest(source=label):
                original = source.read_bytes()
                source.write_bytes(b'{PRIVATE_CORRUPT_CONTENT')
                before = self.state_snapshot()
                error = self.status(success=False)
                self.assertIn('invalid-recovery-json:' + label, error)
                self.assertNotIn('PRIVATE_CORRUPT_CONTENT', error)
                self.assert_unchanged(before)
                source.write_bytes(original)
        self.assertEqual(self.status()['mode'], 'paused')
        self.assert_replay(True)

    def test_status_rejects_foreign_checkpoint_without_rewriting_it(self):
        self.bind()
        checkpoint = self.checkpoint_path()
        data = read_fixture_json(checkpoint)
        data['session'] = 'another-task'
        write_fixture_json(checkpoint, data)
        before = checkpoint.read_bytes()
        self.assert_status_error('invalid-recovery-checkpoint')
        self.assertEqual(checkpoint.read_bytes(), before)

    def test_status_reports_unreadable_checkpoint_instead_of_unbound_success(self):
        self.bind()
        checkpoint = self.checkpoint_path()
        before = checkpoint.read_bytes()
        self.write_preload('unreadable-checkpoint.cjs',
            "const fs=require('node:fs'),stat=fs.lstatSync,exists=fs.existsSync;"
            "fs.existsSync=p=>String(p).endsWith('.state.json')?false:exists(p);"
            "fs.lstatSync=(p,...a)=>{if(String(p).endsWith('.state.json'))"
            "throw Object.assign(Error('unreadable-checkpoint'),{code:'EACCES'});return stat(p,...a)};")
        self.assert_status_error('recovery-source-unavailable:checkpoint:EACCES')
        self.assertEqual(checkpoint.read_bytes(), before)

    def test_status_rejects_state_changed_while_inspecting_outputs(self):
        self.bind()
        self.write_outputs()
        revision = self.status()['revision']
        checkpoint = self.checkpoint_path()
        self.write_preload('change-during-inspection.cjs',
            "const fs=require('node:fs'),read=fs.readFileSync;let changed=false;"
            "fs.readFileSync=(p,...a)=>{const value=read(p,...a);"
            "if(!changed&&String(p).endsWith('summary.json')){changed=true;"
            f"const file={json.dumps(str(checkpoint))};const state=JSON.parse(read(file,'utf8'));"
            "state.mode='paused';state.reason='Later user pause.';"
            "fs.writeFileSync(file,JSON.stringify(state));}return value;};")
        self.assert_status_error('recovery-source-changed')
        del self.preload
        self.assertEqual(self.status()['mode'], 'paused')
        self.assertEqual(self.status()['revision'], revision)

    def test_status_preserves_active_recovery_gate_and_reads_no_claimed_state(self):
        self.bind()
        checkpoint = self.checkpoint_path()
        gate = checkpoint.with_name(checkpoint.name.replace('.state.json', '.lock.recovery'))
        write_fixture_json(gate, {'pid': os.getpid()})
        before = self.state_snapshot()
        self.assert_status_error('recovery-read-busy')
        self.assert_unchanged(before)

    def test_status_rejects_structurally_invalid_saved_checks(self):
        self.bind()
        self.write_outputs()
        checkpoint = self.checkpoint_path()
        original = checkpoint.read_bytes()
        baseline = json.loads(original)
        mutations = {
            'empty-outputs': lambda s: s.update(outputs=[]),
            'unexpected-output-fields': lambda s: s['outputs'][0].update(extra='untrusted'),
            'invalid-output-hash': lambda s: s['outputs'][0].update(sha256='wrong'),
            'overlapping-input-output': lambda s: s['outputs'][0].update(path='source.json'),
            'invalid-input-baseline': lambda s: s['inputs'][0].update(observed={'present': False}),
            'invalid-revision-history': lambda s: s.update(inputRevisions=[{'unexpected': 'untrusted'}]),
        }
        for name, mutate in mutations.items():
            with self.subTest(case=name):
                altered = deepcopy(baseline)
                mutate(altered)
                write_fixture_json(checkpoint, altered)
                before = checkpoint.read_bytes()
                try:
                    self.status(success=False)
                    self.assertEqual(checkpoint.read_bytes(), before)
                finally:
                    checkpoint.write_bytes(original)
        self.assertEqual(self.status()['inspection']['status'], 'verified-local')

    def test_status_rejects_malformed_receipt_metadata(self):
        receipt = self.receipt_path()
        original = receipt.read_bytes()
        for field, value in (('schema', 999), ('hostObservation', {'values': {'model': ['injected']}}),
                             ('inputSource', {'unexpected': 'untrusted'})):
            with self.subTest(field=field):
                altered = json.loads(original)
                altered[field] = value
                write_fixture_json(receipt, altered)
                before = receipt.read_bytes()
                try:
                    self.assert_status_error('invalid-recovery-')
                    self.assertEqual(receipt.read_bytes(), before)
                finally:
                    receipt.write_bytes(original)

    def test_status_does_not_forward_unrelated_metadata_extensions(self):
        self.bind()
        receipt = self.receipt_path()
        data = read_fixture_json(receipt)
        observation = data['hostObservation']
        observation['private'] = 'UNRELATED_EXTENSION'
        observation['sourceRefs']['private'] = 'UNRELATED_EXTENSION'
        observation['changes'] = [{'field': 'model', 'previous': None, 'current': 'sample-model',
                                  'kind': 'available', 'private': 'UNRELATED_EXTENSION'}]
        observation['values']['model'] = 'sample-model'
        write_fixture_json(receipt, data)
        checkpoint = self.checkpoint_path()
        state = read_fixture_json(checkpoint)
        baseline = state['inputs'][0]
        state['inputRevisions'] = [{'path': baseline['path'], 'previous': baseline['observed'],
            'observed': baseline['observed'], 'disposition': 'refresh', 'reason': 'Synthetic revision.',
            'epoch': state['epoch'], 'private': 'UNRELATED_EXTENSION'}]
        write_fixture_json(checkpoint, state)
        before = self.state_snapshot()
        result = self.status()
        self.assertNotIn('UNRELATED_EXTENSION', json.dumps(result))
        self.assertEqual(result['hostObservation']['values']['model'], 'sample-model')
        self.assertEqual(len(result['checkpoint']['inputRevisions']), 1)
        self.assert_unchanged(before)

    def test_status_reports_inaccessible_state_directory_without_calling_it_missing(self):
        self.bind()
        self.write_preload('inaccessible-directory.cjs',
            "const fs=require('node:fs'),stat=fs.lstatSync,exists=fs.existsSync;"
            f"const target={json.dumps(str(self.state))};"
            "fs.existsSync=p=>String(p)===target?false:exists(p);"
            "fs.lstatSync=(p,...a)=>{if(String(p)===target)throw Object.assign(Error('denied'),{code:'EACCES'});return stat(p,...a)};")
        error = self.status(success=False)
        self.assertIn('EACCES', error)
        self.assertNotIn('receipt-missing', error)

    def test_status_rejects_unreadable_publication_lock_metadata(self):
        self.bind()
        checkpoint = self.checkpoint_path()
        prefix = checkpoint.name.removesuffix('.state.json')
        for suffix in ('.lock', '.input.json.lock', '.lock.recovery'):
            with self.subTest(lock=suffix):
                lock = self.state / (prefix + suffix)
                write_fixture_json(lock, {'pid': os.getpid()})
                before = self.state_snapshot()
                self.write_preload('unreadable-lock.cjs',
                    "const fs=require('node:fs'),stat=fs.lstatSync,exists=fs.existsSync;"
                    f"const target={json.dumps(str(lock))};"
                    "fs.existsSync=p=>String(p)===target?false:exists(p);"
                    "fs.lstatSync=(p,...a)=>{if(String(p)===target)throw Object.assign(Error('denied'),{code:'EACCES'});return stat(p,...a)};")
                try:
                    self.assert_status_error('EACCES')
                    self.assert_unchanged(before)
                finally:
                    del self.preload
                    lock.unlink()

    def pause(self, reason='User paused.'):
        current = self.status()
        return self.command_at('pause', current, reason=reason)

    def bind(self, **fields):
        current = self.status()
        return self.invoke({"op": "bind", **expected_version_fields(current),
            "result": "Correct CSV and JSON from the current source", "inputs": ["source.json", "keep.txt"],
            "outputs": [{"path": "summary.json", "json": {"/total": 60}}, {"path": "details.csv"}],
            "nextAction": "write and independently check both files", "canContinue": True, **fields})

    def write_outputs(self, total=60):
        write_fixture_json(self.work / "summary.json", {"total": total})
        (self.work / "details.csv").write_text(f"id,units\nA,{total}\n", encoding="utf-8")

    def startup_guidance(self, source):
        result = self.run_node([str(RUNTIME.with_name('accord-hook.cjs'))],
            input_data=json.dumps({'hook_event_name': 'SessionStart', 'source': source}))
        self.assert_exit_ok(result)
        return hook_context(json.loads(result.stdout))

    def test_compact_entry_reassesses_unfinished_work_without_waiting_for_user_input(self):
        label = 'Accord compaction review:'
        compact = self.startup_guidance('compact')
        self.assertIn(label, compact)
        self.assertIn('last verified progress', compact)
        self.assertIn('Never transfer by count', compact)
        self.assertIn('authorized work cannot resume here', compact)
        self.assertIn('after reconciling input', compact)
        self.assertIn('pauses and pending effects', compact)
        self.assertIn('fresh carrier', compact)
        self.assertIn('real file outputs', compact)
        self.assertNotIn('bind unfinished work even if unbound', compact)
        self.assertIn('keep source recovery', compact)
        self.assertIn('initiate', compact)
        self.assertIn('without a reminder', compact)
        self.assertIn('permission', compact)
        for source in ('startup', 'clear', 'resume', 'fork'):
            with self.subTest(source=source):
                self.assertNotIn(label, self.startup_guidance(source))

    def test_fork_entry_guidance_preserves_paused_state_and_marks_inheritance(self):
        self.bind()
        self.pause()
        self.event('Interrupt')
        receipt = self.receipt_path()
        marker = write_failure_marker(receipt, 'unreconciled-source')
        before = self.state_snapshot()
        context = self.startup_guidance('fork')
        self.assertIn('Coordinate the current task', context)
        self.assertIn('"source":"fork"', context)
        self.assertIn('inherited history is not restored task state', context)
        self.assertIn('do not adopt or retire parent task evidence', context)
        self.assertIn('confirm-takeover-and-single-writer-before-source-allocation-release', context)
        self.assertIn('receipt-is-not-takeover', context)
        self.assert_unchanged(before)
        current = self.status()
        self.assertEqual(current['mode'], 'paused')
        self.assertTrue(current['needsNativeReplay'])

    def test_packaged_fork_start_matches_guidance_only(self):
        hooks = json.loads((CODEX_PACKAGE / 'hooks/hooks.json').read_bytes())
        groups = hooks['hooks']['SessionStart']
        self.assertRegex('fork', groups[0]['matcher'])
        self.assertIn('accord-hook.cjs', groups[0]['hooks'][0]['command'])
        for group in groups[1:]:
            self.assertNotRegex('fork', group['matcher'])

    def test_startup_guidance_survives_state_path_that_is_a_file(self):
        blocked = self.root / 'blocked-state'
        blocked.write_bytes(b'protected original')
        self.environment['YIYUAN_ACCORD_TASK_STATE_DIR'] = str(blocked)
        for source in ['startup', 'clear']:
            context = self.startup_guidance(source)
            self.assertIn('coordination Skill body supplied by the native Hook', context)
            self.assertIn('Interpret input against the active goal, authority, pauses and unfinished work.', context)
            self.assertNotIn('Native input receipt:', context)
            self.assertIn(str(RUNTIME), context)
            self.assertIn(str(CODEX_PACKAGE / COORDINATION_ENTRY), context)
            self.assertLess(len(context.encode('utf-8')), 4000 * 4)
        error = self.rejected_prompt('Continue.')
        self.assertIn('freshness is unknown', error)
        self.assertEqual(blocked.read_bytes(), b'protected original')

    def read_packaged_guidance(self, package):
        return self.run_node(['-e', 'process.stdout.write(require(process.argv[1]).entryGuidance())',
                              str(package / 'runtime/task-checkpoint.cjs')], encoding=None)

    def run_packaged_entry(self, package, source):
        if source == 'subagent':
            event = {'hook_event_name': 'SubagentStart', 'agent_id': 'child', 'agent_type': 'reviewer'}
        else:
            event = {'hook_event_name': 'SessionStart', 'source': source,
                     'model': 'm' * 256, 'permission_mode': 'p' * 256}
        return self.run_node([str(package / 'runtime/accord-hook.cjs')],
                             input_data=json.dumps(event).encode(), encoding=None)

    def packaged_context(self, package, source):
        result = self.run_packaged_entry(package, source)
        self.assert_exit_ok(result)
        return hook_context(json.loads(result.stdout))

    def assert_specialist_links(self, package, context):
        entry = package / COORDINATION_ENTRY
        for name in SPECIALISTS:
            target = package / 'skills' / name / 'SKILL.md'
            if str(target) not in context:
                relative = f'../{name}/SKILL.md'
                self.assertIn('Resolve relative Skill links from the entry source file.', context)
                self.assertIn(str(entry), context)
                self.assertIn(f']({relative})', context)
                self.assertTrue((entry.parent / relative).samefile(target))

    def test_hook_entry_reads_the_same_brief_skill_and_resolves_packaged_specialists(self):
        package = shutil.copytree(CODEX_PACKAGE, self.root / 'copied-package')
        entry = package / COORDINATION_ENTRY
        text = entry.read_text(encoding='utf-8')
        entry.write_text(text + '\nEntry-source-counterexample.\n', encoding='utf-8')
        result = self.read_packaged_guidance(package)
        self.assert_exit_ok(result)
        context = result.stdout.decode('utf-8')
        self.assertIn('Entry-source-counterexample.', context)
        for name in SPECIALISTS:
            self.assertIn(str(package / 'skills' / name / 'SKILL.md'), context)
        entry.write_text('invalid entry', encoding='utf-8')
        self.assertNotEqual(self.read_packaged_guidance(package).returncode, 0)
        entry.unlink()
        self.assertNotEqual(self.read_packaged_guidance(package).returncode, 0)

    def test_long_install_paths_keep_full_entry_and_recovery_within_context_limit(self):
        original = (CODEX_PACKAGE / FOUNDATION).read_bytes()
        before = self.state_snapshot()
        for component in ('long-install-', '安装目录-'):
            with self.subTest(path=component):
                package = self.root / component
                while len(str(package).encode('utf-8')) < 200:
                    package /= component
                shutil.copytree(CODEX_PACKAGE, package)
                for event in ('startup', 'clear', 'resume', 'compact', 'fork', 'subagent'):
                    context = self.packaged_context(package, event)
                    self.assertEqual(context.encode().count(original), 1)
                    self.assertIn('State operations require the actual current native input receipt', context)
                    self.assertLessEqual(len(context.encode()), 16000)
                    self.assert_specialist_links(package, context)
                    if event == 'compact':
                        self.assertIn('Accord compaction review:', context)
                    if event == 'fork':
                        self.assertIn('Accord fork entry:', context)
                entry = package / COORDINATION_ENTRY
                # Control the input size independently of the evolving production wording.
                # Both link representations must be exercised at their exact boundaries.
                header = entry.read_bytes().replace(b'\r\n', b'\n').split(b'\n---\n', 1)[0]
                links = [f'[{name}](../{name}/SKILL.md)' for name in SPECIALISTS]
                entry.write_bytes(header + b'\n---\n\n' + '\n'.join(links).encode() + b'\n')
                base = self.packaged_context(package, 'startup')
                self.assertNotIn('Resolve relative Skill links from the entry source file.', base)
                entry.write_bytes(entry.read_bytes().rstrip(b'\r\n') + b'\n' +
                                  b'x' * (14000 - len(base.encode()) - 2) + b'!')
                self.assertEqual(len(self.packaged_context(package, 'startup').encode()), 14000)
                self.assertLessEqual(len(self.packaged_context(package, 'fork').encode()), 16000)
                with entry.open('ab') as stream:
                    stream.write(b'y')
                full_body = self.packaged_context(package, 'startup')
                self.assertIn('Resolve relative Skill links from the entry source file.', full_body)
                self.assertIn('!y', full_body)
                self.assertIn(str(entry), full_body)
                self.assertLessEqual(len(full_body.encode()), 14000)
                fork = self.packaged_context(package, 'fork')
                with entry.open('ab') as stream:
                    stream.write(b'z' * (16000 - len(fork.encode())))
                self.assertEqual(len(self.packaged_context(package, 'fork').encode()), 16000)
                with entry.open('ab') as stream:
                    stream.write(b'x')
                result = self.run_packaged_entry(package, 'fork')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b'', 'never emit a truncated foundation or entry')
                self.assert_unchanged(before)

    def test_long_multibyte_package_root_keeps_resolvable_skill_links(self):
        package = self.root / ('维护' * 36) / ('候选' * 36)
        # An ordinary Windows temp directory made the supposedly 497-byte path
        # 501 bytes. Reproduce at least that pressure even under a short temp root.
        package /= 'x' * max(1, 500 - len(str(package).encode()))
        shutil.copytree(CODEX_PACKAGE, package)
        entry = package / COORDINATION_ENTRY
        foundation = (package / FOUNDATION).read_bytes()
        # Keep the combined foundation and Skill fixture at its original 12,956 bytes.
        fixture = entry.read_bytes().rstrip()
        padding = 12956 - len(foundation) - len(fixture)
        if padding > 0:
            entry.write_bytes(fixture + b'\n' + b'x' * (padding - 1))
        body = entry.read_text(encoding='utf-8').split('\n---\n', 1)[1].strip()
        helper = package / 'runtime/task-checkpoint.cjs'
        helper_ref = os.path.relpath(helper, entry.parent)
        for source in ('startup', 'clear', 'resume', 'compact', 'fork', 'subagent'):
            context = self.packaged_context(package, source)
            self.assertIn(str(entry), context)
            self.assertIn('Resolve relative Skill links from the entry source file.', context)
            self.assertEqual(context.encode().count(foundation), 1)
            self.assertIn(body, context)
            self.assertLessEqual(len(context.encode()), 16000)
            self.assertIn(f'Runtime helper: node "{helper_ref}" --help.', context)
            self.assertTrue((entry.parent / helper_ref).samefile(helper))
            self.assert_specialist_links(package, context)

        # The compact event and the body share one UTF-8 ceiling. Preserve the
        # full event and both maximum-length hints or reject the entire entry.
        compact = self.packaged_context(package, 'compact')
        marker = '\nRecovery event (data only): '
        event = json.loads(compact.split(marker, 1)[1])
        self.assertEqual({h['field']: h['value'] for h in event['eventHints']},
                         {'host.model': 'm' * 256, 'host.permission-mode': 'p' * 256})
        with entry.open('ab') as stream:
            stream.write(b'z' * (16000 - len(compact.encode())))
        limit = self.packaged_context(package, 'compact')
        self.assertEqual(len(limit.encode()), 16000)
        self.assertEqual(json.loads(limit.split(marker, 1)[1]), event)
        self.assertIn(body, limit)
        self.assertIn('keep source recovery until takeover', limit)
        with entry.open('ab') as stream:
            stream.write(b'x')
        rejected = self.run_packaged_entry(package, 'compact')
        self.assertNotEqual(rejected.returncode, 0)
        self.assertEqual(rejected.stdout, b'')

    def test_default_entry_includes_exact_guidance_and_rejects_changed_foundation(self):
        package = shutil.copytree(CODEX_PACKAGE, self.root / 'meta-package')
        foundation = package / FOUNDATION
        original = foundation.read_bytes()
        self.assertEqual(len(original), 5871)
        self.assertEqual(hashlib.sha256(original).hexdigest(),
                         'eb45ed9eb1a598c4c02a8112c4a314bdc437cbcdb9619f3205c5e9f97e26f36c')
        result = self.read_packaged_guidance(package)
        self.assert_exit_ok(result)
        self.assertEqual(result.stdout.count(original), 1)
        chinese = foundation.with_name('meta-guidance.zh-CN.md').read_bytes()
        self.assertNotIn(chinese, result.stdout, 'Chinese translation remains demand-driven')
        self.assertIn(b'Coordinate the current task', result.stdout)
        self.assertIn(b'host instruction priority', result.stdout)
        for changed in (original.replace(b'not a fact source', b'a fact source', 1),
                        original.replace(b'\r\n', b'\n'), b'\xffinvalid UTF8', original[:100]):
            with self.subTest(size=len(changed)):
                foundation.write_bytes(changed)
                self.assertNotEqual(self.read_packaged_guidance(package).returncode, 0)
        foundation.unlink()
        self.assertNotEqual(self.read_packaged_guidance(package).returncode, 0)

    def test_text_only_pressure_reaches_the_current_turn_without_a_tool_call(self):
        marker = 'Check current window evidence'
        private = 'private-brief-'
        self.work = self.root / "text-only"
        self.work.mkdir()
        # Count actual UTF-8 input, not transport escaping or an inferred token cost.
        for length in (65535, 65536):
            self.session = 'threshold-' + str(length)
            body = private + '换' * ((length - len(private)) // 3)
            body += 'x' * (length - len(body.encode()))
            reply = hook_context(self.submit_prompt(body))
            self.assertEqual(marker in reply, length == 65536)
            self.assertNotIn(private, reply)
            self.assertIn('Native input receipt:', reply)
        self.session = 'successive-input'
        brief = private + 'b' * 50000
        self.assertNotIn(marker, hook_context(self.submit_prompt(brief)))
        crossing = hook_context(self.submit_prompt(brief + ' 2'))
        steering = hook_context(self.submit_prompt('Suspend distribution. Finish the independent review.'))
        for notice in (crossing, steering):
            for term in (marker, 'expected input', 'recovery', 'pauses', 'pending effects',
                         'authorized handoff', 'sole writer', 'takeover'):
                self.assertIn(term, notice)
            self.assertNotIn(private, notice)
            self.assertNotIn('Suspend distribution', notice)
            self.assertNotIn('# Coordinate the current task', notice)
        self.assertNotIn(marker, hook_context(self.submit_prompt('One more small edit.')))
        self.assertNotIn(marker, hook_context(self.submit_prompt('Check spelling.')))
        self.assertIn(marker, hook_context(self.submit_prompt(private + 'x' * 65536)))
        self.assertIn(marker, hook_context(self.submit_prompt('Keep the pause.')))
        status = self.status()
        self.assertEqual(status['mode'], 'unbound')
        self.assertFalse(status['needsNativeReplay'])
        self.assertEqual(list(self.work.iterdir()), [])
        self.assertFalse(any(self.state.glob('*.state.json')))

    def test_pressure_advice_never_invalidates_a_full_native_receipt(self):
        # Vary the injected entry locator. No long filesystem path is needed.
        script = """
            const m = require(process.argv[1]);
            const submit = (entry, prompt) => m.hook({
              hook_event_name:'UserPromptSubmit', session_id:'near-limit',
              cwd:process.cwd(), prompt
            }, entry).hookSpecificOutput.additionalContext;
            submit('entry', 'seed');
            const measured = Buffer.byteLength(submit('entry', 'short'));
            const padding = 16000 - measured;
            const path = 'entry' + '档'.repeat(Math.floor(padding / 3)) + 'x'.repeat(padding % 3);
            const full = submit(path, 'a'.repeat(65536));
            const following = submit('entry', 'Change the time only.');
            console.log(JSON.stringify({
                bytes:Buffer.byteLength(full), complete:full.includes(path) && full.includes('Native input receipt:'),
                extra:full.includes('Check current window evidence'),
                following:following.includes('Check current window evidence')
            }));
        """
        result = self.run_node(['-e', script, str(CODEX_PACKAGE / 'runtime/task-checkpoint.cjs')])
        self.assert_exit_ok(result)
        self.assertEqual(json.loads(result.stdout),
                         dict(bytes=16000, complete=True, extra=False, following=True))
        self.session = 'near-limit'
        self.assertFalse(self.status()['needsNativeReplay'])
        page = self.read_native_input(maxChars=13)
        self.assertEqual(page['entries'][2]['text'], 'aaaa')

    def test_replay_neither_counts_twice_nor_displaces_the_next_correction(self):
        marker = 'Check current window evidence'
        for size in (40000, 65536):
            self.session = 'replay-spacing-' + str(size)
            body = 'x' * size
            self.assertEqual(marker in hook_context(self.submit_prompt(body)), size >= 65536)
            receipt = next(p for p in self.state.glob('*.input.json')
                           if read_fixture_json(p)['nativeInputs'][-1]['prompt'] == body)
            write_failure_marker(receipt, 'retained-input-loss')
            replay = self.submit_prompt(body, recovery_epoch=self.status()['epoch'])
            self.assertNotIn(marker, hook_context(replay))
            correction = hook_context(self.submit_prompt('Only change the second item.'))
            self.assertEqual(marker in correction, size >= 65536)
            self.assertNotIn(marker, hook_context(self.submit_prompt('Check spelling.')))
            self.assertFalse(self.status()['needsNativeReplay'])

    def test_receipt_pressure_preserves_pause_replay_and_child_boundaries(self):
        marker = 'Check current window evidence'
        body = 'large-private-input-' * 4000
        self.bind(unresolved=['Do not retry the pending write.'])
        self.pause('Wait here.')
        snapshot = self.state_snapshot()
        child = hook_context(self.event('UserPromptSubmit', agent_id='helper', agent_type='worker', prompt=body))
        self.assertNotIn(marker, child)
        self.assert_unchanged(snapshot)
        paused = hook_context(self.submit_prompt(body))
        self.assertIn('paused', paused)
        self.assertNotIn(marker, paused)
        self.assertNotIn('large-private-input', paused)
        self.assertEqual(self.status()['mode'], 'paused')
        write_fixture_json(self.workspace_failure_marker(), {'schema': 1, 'generation': 'prior-loss'})
        retained = hook_context(self.submit_prompt(body))
        self.assertIn('quarantined', retained)
        self.assertNotIn(marker, retained)
        replay = hook_context(self.submit_prompt(body, recovery_epoch=self.status()['epoch']))
        self.assertNotIn(marker, replay)
        self.assertEqual(self.status()['mode'], 'paused')
        self.assertEqual(self.status()['checkpoint']['unresolved'], ['Do not retry the pending write.'])

    def test_prompt_notice_preserves_receipts_without_repeating_entry_guidance(self):
        original = (CODEX_PACKAGE / FOUNDATION).read_bytes().decode('utf-8')
        startup = self.run_node([str(RUNTIME.with_name('accord-hook.cjs'))],
            input_data=json.dumps({'hook_event_name': 'SessionStart', 'source': 'startup'}))
        self.assert_exit_ok(startup)
        entry = hook_context(json.loads(startup.stdout))
        self.assertEqual(entry.count(original), 1)
        for text in ('First actual request.', 'A changed request with current guidance.'):
            notice = hook_context(self.submit_prompt(text))
            self.assertEqual(notice.count(original), 0, 'state capture must not repeat the foundation')
            self.assertNotIn('# Coordinate the current task', notice)
            self.assertIn('does not establish', notice)
            self.assertIn('disabled', notice)
            self.assertIn('missing or changed', notice)
            self.assertIn('Native input receipt:', notice)
            self.assertIn('deliver-demand-driven-outcome', notice)
            self.assertEqual(self.read_native_input()['entries'][-1]['text'], text)

    def test_missing_or_invalid_guidance_does_not_corrupt_input_capture(self):
        package = shutil.copytree(CODEX_PACKAGE, self.root / 'independent-input-package')
        foundation = package / FOUNDATION
        module = package / 'runtime/task-checkpoint.cjs'
        for missing in (False, True):
            if missing:
                foundation.unlink()
            else:
                foundation.write_bytes(b'invalid foundation')
            result = self.run_node([str(module), '--hook', 'UserPromptSubmit'],
                input_data=json.dumps({'hook_event_name': 'UserPromptSubmit', 'session_id': 'test-session',
                    'cwd': str(self.work), 'prompt': 'Preserve this actual input.'}))
            self.assert_exit_ok(result)
            self.assertIn('does not establish', hook_context(json.loads(result.stdout)))
            observed = self.status()
            self.assertFalse(observed['needsNativeReplay'])
            self.assertEqual(self.read_native_input()['entries'][-1]['text'], 'Preserve this actual input.')
            entry = self.run_node([str(package / 'runtime/accord-hook.cjs')],
                input_data=json.dumps({'hook_event_name': 'SessionStart', 'source': 'startup'}))
            self.assertNotEqual(entry.returncode, 0)

    def test_brief_quarantine_notice_preserves_pause_and_replay_requirements(self):
        self.bind(unresolved=['Owned work remains.'])
        self.pause('Keep the user pause.')
        state_file = self.checkpoint_path()
        checkpoint = state_file.read_bytes()
        marker = self.workspace_failure_marker()
        write_fixture_json(marker, {'schema': 1, 'generation': 'prior-loss'})
        notice = hook_context(self.submit_prompt('Inspect only; do not resume.'))
        self.assertNotIn('# Idea-Driven Long-Term Evolution Meta-Guidance Framework', notice)
        self.assertNotIn('# Coordinate the current task', notice)
        self.assertIn('does not establish', notice)
        self.assertIn('recovery token', notice)
        self.assertIn('Preserve existing pauses', notice)
        self.assertEqual(state_file.read_bytes(), checkpoint)
        observed = self.status()
        self.assertEqual(observed['mode'], 'paused')
        self.assertTrue(observed['needsNativeReplay'])

    def test_subagent_start_guidance_is_complete_and_never_changes_root_state(self):
        self.bind(unresolved=['Root remains unfinished.'])
        self.pause('Root is paused.')
        before = self.state_snapshot()
        original = (CODEX_PACKAGE / FOUNDATION).read_bytes().decode('utf-8')
        for identity in ({'agent_id':'synthetic-child','agent_type':'worker'},
                         {'agent_id':'','agent_type':'worker'}, {'agent_type':'worker'}):
            event = {'hook_event_name':'SubagentStart','session_id':'test-session',
                     'cwd':str(self.work), **identity}
            result = self.run_node([str(RUNTIME.with_name('accord-hook.cjs'))],
                input_data=json.dumps(event))
            if identity.get('agent_id'):
                self.assert_exit_ok(result)
                output = json.loads(result.stdout)['hookSpecificOutput']
                self.assertEqual(output['hookEventName'], 'SubagentStart')
                self.assertEqual(output['additionalContext'].count(original), 1)
                self.assertIn('leave the parent checkpoint unchanged', output['additionalContext'])
            else:
                self.assertNotEqual(result.returncode, 0)
            self.assert_unchanged(before)
        blocked = self.root / 'not-state-storage'
        blocked.write_bytes(b'original unrelated file')
        self.environment['YIYUAN_ACCORD_TASK_STATE_DIR'] = str(blocked)
        result = self.run_node([str(RUNTIME.with_name('accord-hook.cjs'))],
            input_data=json.dumps({'hook_event_name':'SubagentStart','agent_id':'synthetic-child','agent_type':'worker'}))
        self.assert_exit_ok(result)
        self.assertEqual(blocked.read_bytes(), b'original unrelated file')

    def test_meta_payload_limits_are_positive_for_each_full_entry_handler(self):
        hooks = json.loads((CODEX_PACKAGE / 'hooks/hooks.json').read_bytes())['hooks']
        for event in ('SessionStart', 'UserPromptSubmit', 'SubagentStart'):
            with self.subTest(event=event):
                self.assertEqual(hooks[event][0]['hooks'][0]['additionalContextLimit'], 4000)
        recovery = hooks['SessionStart'][1]
        self.assertEqual(recovery['matcher'], 'resume|compact')
        self.assertIn('task-checkpoint.cjs', recovery['hooks'][0]['command'])

    def test_final_meta_context_limit_rejects_oversize_without_partial_output(self):
        result = subprocess.run([self.node, '-e',
            "const m=require(process.argv[1]); console.log(m.limitEntryContext('x'.repeat(16000)).length); "
            "try {m.limitEntryContext('x'.repeat(16001));process.exit(2)}catch(e){if(e.message!=='entry-guidance-unavailable')throw e}",
            str(RUNTIME)], capture_output=True, text=True, cwd=self.work, timeout=10)
        self.assert_exit_ok(result)
        self.assertEqual(result.stdout.strip(),'16000')
        # Oversized Skill bytes fail before the entry emits partial guidance.
        package = shutil.copytree(CODEX_PACKAGE, self.root / 'large-entry')
        entry = package / COORDINATION_ENTRY
        source = entry.read_bytes()
        entry.write_bytes(source + b'\n' + b'x' * (10000 - len(source)))
        run = self.read_packaged_guidance(package)
        self.assertNotEqual(run.returncode,0)
        self.assertEqual(run.stdout,b'')

    def test_startup_guidance_does_not_touch_unwritable_state_or_clear_quarantine(self):
        self.bind()
        self.pause('User paused.')
        before_checkpoint = self.status()['checkpoint']
        self.write_preload('fail-input.cjs',
            "const fs=require('node:fs'), rename=fs.renameSync; "
            "fs.renameSync=(a,b)=>{if(b.endsWith('.input.json'))throw Error('input-write-failed');return rename(a,b)};")
        self.assertIn('input-write-failed', self.rejected_prompt('Changed request.'))
        del self.preload
        before = self.state_snapshot()
        # Deterministic permission fault avoids administrator/root bypass of chmod.
        self.write_preload('deny-state.cjs',
            "const fs=require('node:fs'); "
            "for(const k of ['realpathSync','statSync','lstatSync','mkdirSync','readFileSync','openSync']) "
            "{const original=fs[k];fs[k]=(...args)=>{if(String(args[0]).startsWith(process.env.YIYUAN_ACCORD_TASK_STATE_DIR)) "
            "throw Object.assign(Error('denied-state-access'),{code:'EACCES'});return original(...args)}};")
        for source in ['startup', 'clear']:
            result = subprocess.run([self.node, '--require', str(self.preload),
                str(RUNTIME.with_name('accord-hook.cjs'))],
                input=json.dumps({'hook_event_name': 'SessionStart', 'source': source}),
                text=True, encoding='utf-8', capture_output=True, env=self.environment,
                cwd=self.work, timeout=10)
            self.assert_exit_ok(result)
            self.assertIn('Accord task entry:', hook_context(json.loads(result.stdout)))
        error = self.rejected_prompt('Continue.')
        self.assertIn('unbound-native-input', error)
        self.assertIn('freshness is unknown', error)
        del self.preload
        self.assert_unchanged(before)
        self.command('recover-lock', lock='input')
        current = self.status()
        self.assertTrue(current['needsNativeReplay'])
        self.assertEqual(current['checkpoint'], before_checkpoint)
        self.assert_empty_stop()

    def test_subagent_user_input_preserves_root_receipt_and_paused_checkpoint(self):
        self.bind(unresolved=['Root approval is still required.'])
        self.pause('Root user paused this work.')
        before = self.state_snapshot()
        for child in ['child-one', 'child-two']:
            self.event('UserPromptSubmit', agent_id=child, agent_type='worker',
                       turn_id='child-turn', prompt='Deliver the child task only.')
            self.assert_unchanged(before)
        current = self.status()
        self.assertEqual(current['mode'], 'paused')
        self.assertEqual(current['checkpoint']['unresolved'], ['Root approval is still required.'])
        self.assertNotIn('child', json.dumps(self.read_native_input()))

    def test_subagent_user_input_does_not_create_root_state_at_its_cwd(self):
        child_work = self.root / 'child-work'
        child_work.mkdir()
        before = self.state_snapshot()
        self.event('UserPromptSubmit', cwd=str(child_work), agent_id='child-one',
                   agent_type='worker', prompt='Work independently in this child directory.')
        self.assert_unchanged(before)

    def test_unknown_subagent_identity_cannot_be_captured_as_fresh_root_input(self):
        self.bind(unresolved=['Root work remains.'])
        before = self.read_native_input()
        for identity in [{'agent_type': 'worker'}, {'agent_id': 'child-one'},
                         {'agent_id': 'child-one', 'agent_type': ' '},
                         {'agent_id': 'child-one', 'agent_type': 1}]:
            with self.subTest(identity=identity):
                error = self.invoke({'hook_event_name': 'UserPromptSubmit', **identity,
                                     'prompt': 'Unknown actor input.'}, hook=True, success=False)
                self.assertIn('unknown-native-agent-identity', error)
                current = self.status()
                self.assertTrue(current['needsNativeReplay'])
                self.assertEqual(current['checkpoint']['unresolved'], ['Root work remains.'])
                after = self.read_native_input()
                self.assertEqual(after['entries'], before['entries'])
                self.assertNotEqual(after['receiptEpoch'], before['receiptEpoch'])

    def test_malformed_utf8_mutation_does_not_replace_or_publish_task_text(self):
        self.bind(unresolved=['保留原职责。'])
        current = self.status()
        request = {'session_id': 'test-session', 'cwd': str(self.work), 'op': 'bind',
                   **expected_version_fields(current),
                   'result': 'BYTE-MARKER', 'inputs': ['source.json', 'keep.txt'],
                   'outputs': [{'path': 'summary.json'}], 'nextAction': 'Continue safely.',
                   'canContinue': True, 'unresolved': ['保留原职责。'],
                   'revisionReason': 'Rebind authorized metadata without changing the original duties.'}
        encoded = json.dumps(request, ensure_ascii=False).encode('utf-8')
        before = self.state_snapshot()
        for invalid in (b'\xff', b'\xc0\xaf', b'\xe4\xb8'):
            with self.subTest(invalid=invalid):
                result = self.run_node([str(RUNTIME)],
                    input_data=encoded.replace(b'BYTE-MARKER', invalid), encoding=None)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b'')
                self.assertIn(b'invalid-utf8-input', result.stderr)
                self.assert_unchanged(before)

    def test_malformed_utf8_input_hook_preserves_original_and_marks_loss(self):
        self.bind()
        checkpoint = self.checkpoint_path()
        receipt = self.receipt_path()
        before_state, before_input = checkpoint.read_bytes(), receipt.read_bytes()
        event = {'session_id': 'test-session', 'cwd': str(self.work),
                 'hook_event_name': 'UserPromptSubmit', 'prompt': 'BYTE-MARKER'}
        result = self.run_node([str(RUNTIME), '--hook', 'UserPromptSubmit'],
            input_data=json.dumps(event).encode('utf-8').replace(b'BYTE-MARKER', b'\xff'), encoding=None)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b'')
        self.assertIn(b'invalid-utf8-input', result.stderr)
        self.assertEqual(checkpoint.read_bytes(), before_state)
        self.assertEqual(receipt.read_bytes(), before_input)
        self.assert_replay(True)

    def test_entry_hook_rejects_malformed_utf8_without_guidance_or_state_write(self):
        before = self.state_snapshot()
        event = {'hook_event_name': 'SessionStart', 'source': 'startup', 'cwd': 'BYTE-MARKER'}
        result = self.run_node([str(RUNTIME.with_name('accord-hook.cjs'))],
            input_data=json.dumps(event).encode('utf-8').replace(b'BYTE-MARKER', b'\xff'), encoding=None)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b'')
        self.assertIn(b'invalid entry hook input', result.stderr)
        self.assert_unchanged(before)

    def test_malformed_utf8_saved_state_is_rejected_without_rewriting_it(self):
        self.bind(result='BYTE-MARKER')
        checkpoint = self.checkpoint_path()
        checkpoint.write_bytes(checkpoint.read_bytes().replace(b'BYTE-MARKER', b'\xff'))
        before = self.state_snapshot()
        error = self.status(success=False)
        self.assertIn('invalid-recovery-json:checkpoint', error)
        self.assert_unchanged(before)

    def test_malformed_utf8_output_json_cannot_satisfy_a_predicate(self):
        self.bind()
        self.write_outputs()
        output = self.work / 'summary.json'
        output.write_bytes(b'{"total":60,"text":"\xff"}')
        before = output.read_bytes()
        current = self.status()
        self.assertFalse(current['inspection']['outputs'][0]['matched'])
        self.assertEqual(output.read_bytes(), before)

    def test_valid_utf8_literal_replacement_character_is_preserved(self):
        prompt = '保留用户字面字符\ufffd与中文🧭。'
        event = {'session_id': 'test-session', 'cwd': str(self.work),
                 'hook_event_name': 'UserPromptSubmit', 'prompt': prompt}
        result = self.run_node([str(RUNTIME), '--hook', 'UserPromptSubmit'],
            input_data=json.dumps(event, ensure_ascii=False).encode('utf-8'), encoding=None)
        self.assert_exit_ok(result)
        receipt = self.read_receipt()
        self.assertEqual(receipt['nativeInputs'][-1]['prompt'], prompt)

    def test_native_hook_stream_error_preserves_input_loss_quarantine(self):
        self.bind()
        checkpoint = self.checkpoint_path()
        before = checkpoint.read_bytes()
        preload = self.root / 'failed-stdin.cjs'
        preload.write_text("process.nextTick(() => process.stdin.destroy(new Error('private-transport-detail')));",
                           encoding='utf-8')
        result = self.submit_with_preload(preload)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assert_replay(True)
        self.assertNotIn('private-transport-detail', result.stderr)
        self.assertEqual(checkpoint.read_bytes(), before)
        self.assertNotEqual(self.event('Stop').get('decision'), 'block')

    def test_native_hook_premature_stream_close_is_not_clean_eof(self):
        self.bind()
        preload = self.root / 'closed-stdin.cjs'
        preload.write_text("process.nextTick(() => process.stdin.destroy());", encoding='utf-8')
        result = self.submit_with_preload(preload)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assert_replay(True)
        self.assertNotEqual(self.event('Stop').get('decision'), 'block')

    def test_non_hook_stream_failure_does_not_invalidate_native_input(self):
        self.bind()
        before = self.state_snapshot()
        for error in (False, True):
            with self.subTest(error=error):
                preload = self.root / 'query-stdin.cjs'
                payload = "new Error('private-transport-detail')" if error else ''
                preload.write_text(f"process.nextTick(() => process.stdin.destroy({payload}));",
                                   encoding='utf-8')
                result = self.run_node(['--require', str(preload), str(RUNTIME)], input_data='{}')
                self.assertEqual(result.returncode, 1)
                self.assertNotIn('private-transport-detail', result.stderr)
                self.assert_unchanged(before)

    def test_failed_hook_stream_ignores_late_data_and_reports_loss_once(self):
        receipt = self.receipt_path()
        before = receipt.read_bytes()
        event = json.dumps({'hook_event_name': 'UserPromptSubmit', 'session_id': 'test-session',
                            'cwd': str(self.work), 'prompt': 'Must not be captured.'})
        preload = self.root / 'late-stdin.cjs'
        preload.write_text("process.nextTick(() => {"
            "process.stdin.emit('error', new Error('private-transport-detail'));"
            "process.stdin.emit('error', new Error('private-transport-detail'));"
            f"process.stdin.emit('data', {json.dumps(event)});"
            "process.stdin.emit('end'); process.stdin.destroy(); });", encoding='utf-8')
        result = self.submit_with_preload(preload)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, '')
        self.assertEqual(result.stderr.count('native-input-read-failed'), 1)
        self.assertNotIn('private-transport-detail', result.stderr)
        self.assertEqual(receipt.read_bytes(), before)
        self.assert_replay(True)

    def test_interactive_stdin_fails_promptly_without_waiting_or_mutating_task_state(self):
        preload = self.root / 'interactive-stdin.cjs'
        preload.write_text("Object.defineProperty(process.stdin,'isTTY',{value:true});", encoding='utf-8')
        before = self.state_snapshot()
        process = subprocess.Popen([self.node, '--require', str(preload), str(RUNTIME)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            cwd=self.work, env=self.environment)
        try:
            self.assertEqual(process.wait(timeout=3), 1)
            stdout, stderr = process.communicate()
            self.assertEqual(stdout, b'')
            self.assertIn(b'pipe one JSON object or use --help', stderr)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
        self.assert_unchanged(before)
        help_result = self.run_node(['--require', str(preload), str(RUNTIME), '--help'], timeout=3)
        self.assertEqual(help_result.returncode, 0)
        self.assertIn('status', json.loads(help_result.stdout))
        self.assertEqual(self.status()['mode'], 'unbound')

    def test_native_text_survives_side_question_compact_and_pause_without_new_authority(self):
        goal = '交付 review.json 和 review.md；不得读取上级目录。原样保留 🌱 与 "引文"。'
        correction = '同意，补充检查引用；保持暂停，先不要交付。'
        self.submit_prompt(goal)
        self.bind(unresolved=['Await the requested review.'])
        self.pause('User decision remains pending.')
        self.submit_prompt(correction)
        before = self.state_snapshot()
        self.event('SessionStart', source='compact')
        page = self.read_native_input()
        self.assertEqual([row['text'] for row in page['entries']][1:], [goal, correction])
        self.assertIsNone(page['next'])
        status = self.status()
        self.assertEqual(status['mode'], 'paused')
        self.assertFalse(status['currentInputReconciled'])
        self.assertEqual(status['checkpoint']['unresolved'], ['Await the requested review.'])
        self.assert_unchanged(before)

    def test_native_text_read_needs_no_filesystem_writes(self):
        self.bind(unresolved=['Decision pending.'])
        self.pause()
        self.event('SessionStart', source='compact')
        before = self.state_snapshot()
        self.write_preload('deny-writes.cjs',
            "const fs=require('node:fs'),open=fs.openSync;"
            "const deny=()=>{throw Object.assign(new Error('read-only filesystem'),{code:'EROFS'});};"
            "fs.openSync=(p,f,...a)=>f==='r'?open(p,f,...a):deny();"
            "for(const k of ['writeSync','writeFileSync','mkdirSync','renameSync','unlinkSync'])fs[k]=deny;")
        page = self.read_native_input()
        self.assertTrue(page['available'])
        self.assertEqual(page['entries'][0]['text'],
                         'Deliver both files from the source and preserve the input.')
        self.assert_unchanged(before)

    def test_native_text_read_preserves_existing_publication_locks(self):
        receipt = self.receipt_path()
        for lock in [receipt.with_name(receipt.name + '.lock'),
                     receipt_sibling(receipt, '.lock')]:
            with self.subTest(lock=lock.name):
                write_fixture_json(lock, {'pid': os.getpid()})
                before = self.state_snapshot()
                self.assertIn('input-read-busy', self.read_native_input(success=False))
                self.assert_unchanged(before)
                lock.unlink()

    def test_native_text_read_rejects_changed_receipt_or_failure_evidence(self):
        receipt = self.receipt_path()
        failure = receipt_sibling(receipt, '.input-failure.json')
        for change in ['receipt', 'failure']:
            with self.subTest(change=change):
                self.write_preload('concurrent-input.cjs',
                    "const fs=require('node:fs'),read=fs.readFileSync;let n=0;"
                    f"const target={json.dumps(str(receipt))},failure={json.dumps(str(failure))};"
                    "fs.readFileSync=(p,...a)=>{let b=read(p,...a);if(String(p)===target&&++n===2){"
                    + ("let v=JSON.parse(b);v.epoch='concurrent-input';b=Buffer.from(JSON.stringify(v));"
                       if change == 'receipt' else
                       "fs.writeFileSync(failure,JSON.stringify({schema:1,generation:'concurrent-failure'}));")
                    + "}return b;};")
                self.assertIn('input-changed-during-read',
                              self.read_native_input(success=False))
        del self.preload
        self.assert_replay(True)
        self.assertEqual(json.loads(failure.read_text())['generation'], 'concurrent-failure')

    def test_native_text_read_rejects_publication_started_during_read(self):
        receipt = self.receipt_path()
        lock = receipt.with_name(receipt.name + '.lock')
        self.write_preload('publication-start.cjs',
            "const fs=require('node:fs'),read=fs.readFileSync;"
            f"const target={json.dumps(str(receipt))},lock={json.dumps(str(lock))};"
            "fs.readFileSync=(p,...a)=>{const b=read(p,...a);if(String(p)===target)"
            "fs.writeFileSync(lock,JSON.stringify({pid:process.pid}));return b;};")
        self.assertIn('input-read-busy', self.read_native_input(success=False))
        self.assertTrue(lock.exists())

    def test_snapshot_preserves_failure_order_without_input(self):
        receipt = self.receipt_path()
        receipt_sibling(receipt, '.state.json').write_bytes(b'[]')
        receipt.unlink()
        host = dict(threadId='test-session', turnId='test-turn')
        self.assertIn('native-user-input-receipt-missing',
                      self.command('observe-context', currentHost=host, success=False))
        self.assertIn('invalid-state-object',
                      self.read_native_input(sourcePart={'index': 0}, success=False))

    def test_snapshot_rechecks_bytes_but_parses_identical_input_once(self):
        receipt = self.receipt_path()
        self.write_preload('read-window.cjs',
            "const fs=require('node:fs'),read=fs.readFileSync,parse=JSON.parse;"
            f"const target={json.dumps(str(receipt))};"
            "let reads=0,parses=0;"
            "fs.readFileSync=(p,...args)=>{if(String(p)===target)reads++;return read(p,...args)};"
            "JSON.parse=(s,...args)=>{const x=parse(s,...args);"
            "if(Array.isArray(x?.nativeInputs))parses++;return x};"
            "process.on('exit',()=>{if(reads!==2||parses!==1){"
            "console.error({reads,parses});process.exitCode=71}});")
        for op in ('read-native-input', 'observe-context'):
            with self.subTest(op=op):
                self.command(op)

    def test_snapshot_rejects_same_size_change_without_epoch_rotation(self):
        receipt = self.receipt_path()
        self.write_preload('changed-owner.cjs',
            "const fs=require('node:fs'),read=fs.readFileSync;"
            f"const target={json.dumps(str(receipt))};"
            "let n=0;fs.readFileSync=(p,...args)=>{const b=read(p,...args);"
            "if(String(p)!==target||++n!==2)return b;"
            "const id=JSON.parse(b).taskId;"
            "return Buffer.from(b.toString().replace(id,(id[0]==='a'?'b':'a')+id.slice(1)))};")
        for op in ('read-native-input', 'observe-context'):
            with self.subTest(op=op):
                self.assertIn('invalid-recovery-input-identity', self.command(op, success=False))

    def test_input_page_counts_pairs_before_and_across_each_boundary(self):
        prompt = '🍎🍏甲👍🏽乙🌱e\u0301🍇'
        self.submit_prompt(prompt)
        for offset, count in ((0, 1), (1, 2), (3, 4), (8, 3), (len(prompt), 1)):
            with self.subTest(offset=offset, count=count):
                part = self.read_native_input(index=1, offset=offset, maxChars=count)
                entry, = part['entries']
                self.assertEqual(entry['text'], prompt[offset:offset+count])
                self.assertEqual(entry['totalChars'], len(prompt))
                if offset+count < len(prompt):
                    self.assertEqual(part['next']['offset'], offset+count)
                else:
                    self.assertIsNone(part['next'])

    def test_native_text_paging_preserves_unicode_and_captured_order(self):
        expected = ['甲🌱乙\n"丙"', '', '同意。']
        for prompt in expected:
            self.submit_prompt(prompt)
        cursor = {'index': 1, 'offset': 0}
        restored = {index: '' for index in range(1, 4)}
        before = self.status()
        while cursor is not None:
            page = self.invoke({'op': 'read-native-input', 'maxChars': 2, **cursor})
            self.assertLessEqual(sum(len(row['text']) for row in page['entries']), 2)
            for row in page['entries']:
                restored[row['index']] += row['text']
                self.assertEqual(row['promptSha256'], hashlib.sha256(expected[row['index'] - 1].encode()).hexdigest())
            self.assertNotEqual(page['next'], cursor)
            cursor = page['next']
        self.assertEqual(list(restored.values()), expected)
        self.assertEqual(self.status(), before)
        for fields in ({'index': -1}, {'offset': -1}, {'offset': 9999}, {'maxChars': 0}, {'maxChars': 16001}):
            self.assertIn('invalid-input-page', self.invoke({'op': 'read-native-input', **fields}, success=False))

    def test_helper_input_cursor_pins_the_receipt_across_corrections(self):
        first = self.read_native_input(maxChars=1)
        cursor = first['next']
        self.assertEqual(cursor['expectedReceiptEpoch'], first['receiptEpoch'])
        request = {'op': 'read-native-input', **cursor, 'maxChars': 1}
        current = self.invoke(request)
        self.assertEqual(current['entries'][0]['offset'], 1)
        self.submit_prompt('Hold the next operation.')
        before = self.state_snapshot()
        self.assertIn('captured-input-basis-changed', self.invoke(request, success=False))
        latest = self.read_native_input(index=1)
        self.assertEqual(latest['entries'][0]['text'], 'Hold the next operation.')
        self.assertNotEqual(latest['receiptEpoch'], first['receiptEpoch'])
        self.assert_unchanged(before)

    def test_legacy_receipt_does_not_invent_missing_native_text(self):
        path = self.receipt_path()
        legacy = read_fixture_json(path)
        del legacy['nativeInputs']
        write_fixture_json(path, legacy)
        before = path.read_bytes()
        page = self.read_native_input()
        self.assertFalse(page['available'])
        self.assertEqual(page['entries'], [])
        self.assertEqual(path.read_bytes(), before)
        self.submit_prompt('A newly captured side question.')
        page = self.read_native_input()
        self.assertEqual(page['coverage'], 'captured-hook-inputs-only')
        self.assertEqual([row['text'] for row in page['entries']], ['A newly captured side question.'])

    def test_host_continuation_is_not_retained_as_a_new_user_request(self):
        self.bind()
        continuation = self.legacy_callback()
        original = self.read_native_input()['entries']
        self.submit_prompt(continuation)
        self.assertEqual(self.read_native_input()['entries'], original)
        self.resume_session()
        recovery_epoch = self.status()['epoch']
        self.submit_prompt('Actual retained native input.', recovery_epoch=recovery_epoch)
        page = self.read_native_input()
        self.assertEqual(page['entries'][-1]['source'], 'retained-native-replay')
        self.assertEqual(page['entries'][-1]['text'], 'Actual retained native input.')
        self.assertEqual(page['entries'][-1]['recoveryEpoch'], recovery_epoch)
        self.assertNotEqual(page['entries'][-1]['epoch'], recovery_epoch)

    def test_large_retained_inputs_survive_failed_publication_recovery_and_retirement(self):
        for prompt in ('a' * 80000, 'b' * 80000):
            self.submit_prompt(prompt)
        self.bind()
        path = self.receipt_path()
        self.assertGreater(path.stat().st_size, 128 * 1024)
        before = path.read_bytes()
        self.write_preload('fail-input-write.cjs',
            "const fs=require('node:fs');const rename=fs.renameSync;"
            "fs.renameSync=(a,b)=>{if(String(b).endsWith('.input.json'))throw Error('receipt-write-failed');return rename(a,b)};")
        self.assertIn('receipt-write-failed', self.rejected_prompt('Still paused.'))
        del self.preload
        self.assertEqual(path.read_bytes(), before)
        self.assert_status_error('recovery-read-busy')
        self.command('recover-lock', lock='input')
        page = self.read_native_input(index=2, maxChars=1)
        self.assertEqual(page['entries'][0]['text'], 'b')
        self.assert_replay(True)
        self.submit_prompt('Finish the approved delivery.', recovery_epoch=self.status()['epoch'])
        self.bind()
        self.event('SessionEnd')
        self.assertEqual(self.status()['recoveryInputs']['count'], 4)
        self.write_outputs()
        current = self.status()
        self.command_at('retire', current)
        self.assertFalse(list(self.state.glob('*.input.json')))

    def test_corrupt_retained_text_is_not_returned_or_repaired_by_readback(self):
        path = self.receipt_path()
        value = read_fixture_json(path)
        value['nativeInputs'][0]['prompt'] = 'Corrupted goal and authority.'
        write_fixture_json(path, value)
        before = path.read_bytes()
        self.assertIn('invalid-retained-input', self.read_native_input(success=False))
        self.assertEqual(path.read_bytes(), before)
        value['nativeInputs'][0]['promptSha256'] = hashlib.sha256(value['nativeInputs'][0]['prompt'].encode()).hexdigest()
        value['nativeInputs'][0]['recoveryEpoch'] = 'contradictory-replay-identity'
        write_fixture_json(path, value)
        before = path.read_bytes()
        self.assertIn('invalid-retained-input', self.read_native_input(success=False))
        self.assertEqual(path.read_bytes(), before)

    def test_full_input_receipt_rejects_capture_without_silently_dropping_history(self):
        path = self.receipt_path()
        value = read_fixture_json(path)
        prompt = 'x' * 120000
        value['nativeInputs'] = [dict(epoch=f'fixture-{index}', turnId=None, source='native-input-event',
            prompt=prompt, promptSha256=hashlib.sha256(prompt.encode()).hexdigest()) for index in range(69)]
        write_fixture_json(path, value)
        self.assertLess(path.stat().st_size, 8 * 1024 * 1024)
        before = path.read_bytes()
        self.assertIn('oversize-state-object', self.rejected_prompt(prompt))
        self.assertEqual(path.read_bytes(), before)
        self.assert_status_error('recovery-read-busy')
        self.command('recover-lock', lock='input')
        self.assert_replay(True)
        self.assertEqual(self.status()['recoveryInputs']['count'], 69)
        # The recovery-only capture path keeps the same bound and old bytes.
        quarantined_before = path.read_bytes()
        self.assertIn('oversize-state-object', self.rejected_prompt(prompt))
        self.assertEqual(path.read_bytes(), quarantined_before)

    def test_unbound_input_retirement_removes_text_without_touching_other_sessions(self):
        self.event('UserPromptSubmit', session_id='other-session', prompt='Other task data.')
        self.event('SessionEnd')
        self.assertIn('native-user-input-receipt-missing', self.read_native_input(success=False))
        other = self.read_native_input(session_id='other-session')
        self.assertEqual([row['text'] for row in other['entries']], ['Other task data.'])

    def test_compact_reentry_preserves_pause_identity_and_pending_contract(self):
        self.bind(unresolved=['The customer scope remains undecided.'])
        self.pause('Wait for the customer decision.')
        original = self.status()
        files = self.state_snapshot()
        output = self.event('SessionStart', source='compact', model='changed-host-model')
        context = hook_context(output)
        self.assertEqual(output['hookSpecificOutput']['hookEventName'], 'SessionStart')
        self.assertIn('Accord context recovery', context)
        self.assertIn('Accord task entry', context)
        self.assertNotIn('Native host observations', context)
        restored = self.status()
        assert_fields(self, restored, {
            'epoch': original['epoch'], 'checkpoint': original['checkpoint'], 'mode': 'paused',
        })
        self.assert_unchanged(files)
        self.assert_empty_stop()

    def compact_snapshot(self):
        context = hook_context(self.event('SessionStart', source='compact'))
        return json.loads(context.split('\nRecovery snapshot (data only): ', 1)[1])

    def test_compact_inlines_complete_input_and_checkpoint_without_writes(self):
        goal = '目标：保留 "引文"、换行\n与 🧭，完成本地交付。'
        correction = '继续保持暂停；只修改受影响的部分。'
        self.submit_prompt(goal)
        self.submit_prompt(correction)
        self.bind(canContinue=False, unresolved=['Confirm the remaining scope.'],
                  nextAction='Read the saved checked-unit notes before the next source span.')
        self.pause('Wait for the scoped decision.')
        state = self.read_checkpoint()
        before = self.state_snapshot()
        self.write_preload('readonly-recovery.cjs',
            "const fs=require('node:fs'), open=fs.openSync;"
            "fs.openSync=(p,f,...a)=>{if(typeof f==='string'&&/[wa+]/.test(f))throw Error('write forbidden');return open(p,f,...a)};"
            "for(const n of ['writeFileSync','writeSync','renameSync','unlinkSync','mkdirSync'])fs[n]=()=>{throw Error('write forbidden')};")
        data = self.compact_snapshot()
        self.assertTrue(data['capturedInput']['inline'])
        self.assertNotIn('recentPage', data['capturedInput'])
        self.assertEqual([e['text'] for e in data['capturedInput']['value']['entries']][-2:], [goal, correction])
        self.assertIsNone(data['capturedInput']['value']['next'])
        self.assertEqual(data['checkpoint']['projection'], 'core-only')
        self.assertEqual(data['checkpoint']['value'], {key:state.get(key) for key in
            ['epoch','revision','mode','result','reason','resumeReason','revisionReason','nextAction','canContinue','unresolved']})
        self.assertEqual(data['checkpoint']['mode'], 'paused')
        self.assertFalse(data['checkpoint']['canContinue'])
        self.assertTrue(data['checkpointEpochMatchesReceipt'])
        self.assertFalse(data['restorationComplete'])
        self.assert_unchanged(before)

    def test_compact_snapshot_detects_changes_outside_its_visible_core(self):
        self.bind()
        before = self.state_snapshot()
        script = '''
const fs=require('node:fs'), runtime=require(process.argv[1]);
const event=JSON.parse(process.argv[2]), kind=process.argv[3], read=fs.readFileSync;
let injected=false, stateReads=0;
fs.readFileSync=function(file,...args){
  const bytes=read.call(this,file,...args);
  if(String(file).endsWith('.state.json'))stateReads++;
  if(!injected&&String(file).endsWith('.state.json')&&stateReads===(kind==='failure'?2:1)){
    injected=true;
    if(kind==='state'){const value=JSON.parse(bytes);value.outputs[0].json={'/total':61};fs.writeFileSync(file,JSON.stringify(value));}
    if(kind==='input')runtime.hook({...event,hook_event_name:'UserPromptSubmit',prompt:'Later correction.'});
    if(kind==='failure'){try{runtime.hook({...event,hook_event_name:'UserPromptSubmit'});}catch(_){}}
    if(kind==='lock')fs.writeFileSync(String(file).replace('.state.json','.lock.recovery'),JSON.stringify({pid:process.pid}));
  }
  return bytes;
};
const output=runtime.hook(event);console.log(JSON.stringify({injected,output}));
'''
        event = {'hook_event_name':'SessionStart', 'source':'compact', 'session_id':'test-session', 'cwd':str(self.work)}
        for kind in ['state', 'input', 'failure', 'lock']:
            with self.subTest(kind=kind):
                for path in self.state.iterdir():
                    path.unlink()
                for name, content in before.items():
                    (self.state / name).write_bytes(content)
                run = self.run_node(['-e', script, str(RUNTIME), json.dumps(event), kind])
                self.assert_exit_ok(run)
                result = json.loads(run.stdout)
                self.assertTrue(result['injected'])
                context = hook_context(result['output'])
                data = json.loads(context.split('\nRecovery snapshot (data only): ', 1)[1])
                self.assertEqual(data['state'], 'unknown')
                self.assertFalse(data['capturedInput']['inline'])
                self.assertFalse(data['checkpoint']['inline'])

    def test_compact_budget_uses_serialized_bytes_and_keeps_complete_fallbacks(self):
        oversized = '🧭' * 1800
        correction = 'The later correction must not disappear behind a truncated prefix.'
        self.submit_prompt(oversized)
        self.submit_prompt(correction)
        self.bind(result='r' * 10000, canContinue=False)
        before = self.state_snapshot()
        data = self.compact_snapshot()
        self.assertLessEqual(len(json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode()), 6000)
        self.assertFalse(data['capturedInput']['inline'])
        self.assertFalse(data['checkpoint']['inline'])
        self.assertNotIn('value', data['capturedInput'])
        self.assertNotIn(correction, json.dumps(data))
        self.assertNotIn('recentPage', data['capturedInput'])  # First page already covers the whole input.
        self.assertFalse(data['checkpoint']['canContinue'])
        checkpoint = Path(data['checkpoint']['path'])
        self.assertEqual(hashlib.sha256(checkpoint.read_bytes()).hexdigest(), data['checkpoint']['sha256'])
        self.assertEqual(read_fixture_json(checkpoint)['result'], 'r' * 10000)
        request = data['capturedInput']['firstPageRequest']
        pages = {}
        while True:
            page = self.invoke(request)
            for entry in page['entries']:
                pages[entry['index']] = pages.get(entry['index'], '') + entry['text']
            if page['next'] is None:
                break
            request = {**request, **page['next']}
        self.assertEqual([pages[i] for i in sorted(pages)][-2:], [oversized, correction])
        self.assert_unchanged(before)

    def test_compact_first_read_refuses_changed_input_before_page_one(self):
        self.submit_prompt('Prepare the draft. ' + 'x' * 4100)
        snapshot = self.compact_snapshot()
        self.assertFalse(snapshot['checkpoint']['available'])
        self.assertFalse(snapshot['capturedInput']['inline'])
        request = snapshot['capturedInput']['firstPageRequest']
        self.assertIsNotNone(self.invoke(request)['next'])
        self.submit_prompt('Pause publication. Continue the count.')
        before = self.state_snapshot()
        self.assertIn('captured-input-basis-changed', self.invoke(request, success=False))
        latest = self.compact_snapshot()
        self.assertNotEqual(latest['receiptEpoch'], snapshot['receiptEpoch'])
        self.assertNotIn('recentPage', snapshot['capturedInput'])
        self.assertFalse(latest['capturedInput']['inline'])
        tail = latest['capturedInput']['recentPage']['request']
        fresh = latest['capturedInput']['firstPageRequest']
        self.assertEqual(tail, {**fresh, 'index': latest['capturedInput']['count'] - 1})
        self.assertNotIn('Pause publication.', json.dumps(latest))
        page = self.invoke(fresh)
        self.assertEqual(fresh['expectedReceiptEpoch'], page['receiptEpoch'])
        while page['next']:
            page = self.invoke({**fresh, **page['next']})
        self.assertEqual(page['entries'][-1]['text'], 'Pause publication. Continue the count.')
        self.assertEqual(self.invoke(tail)['entries'], page['entries'][-1:])
        self.assert_unchanged(before)
        self.submit_prompt('Keep the pause.')
        self.assertIn('captured-input-basis-changed', self.invoke(tail, success=False))

    def test_compact_tail_preserves_order_without_displacing_pause_or_reviving_an_older_input(self):
        self.submit_prompt('Prepare schedule. ' + 'x' * 4100)
        updates = ['先别发送。改为周四。', '只剩核对「🧭」。\n保留分工。', '好的', '好的']
        for i, message in enumerate(updates):
            self.submit_prompt(message, turn_id=f'change-{i}')
        self.bind(canContinue=False)
        self.pause('Keep delivery on hold.')
        before = self.state_snapshot()
        snapshot = self.compact_snapshot()
        self.assertFalse(snapshot['restorationComplete'])
        self.assertTrue(snapshot['checkpoint']['inline'])
        self.assertEqual(snapshot['checkpoint']['value']['mode'], 'paused')
        self.assertFalse(snapshot['checkpoint']['value']['canContinue'])
        stored = snapshot['capturedInput']
        self.assertNotIn('value', stored)
        self.assertFalse(stored['inline'])
        self.assertNotIn('好的', json.dumps(snapshot, ensure_ascii=False))
        request = stored['recentPage']['request']
        self.assertEqual(request, {**stored['firstPageRequest'], 'index': stored['count'] - len(updates)})
        page = self.invoke(request)
        self.assertIsNone(page['next'])
        self.assertEqual([row['text'] for row in page['entries']], updates)
        self.assertEqual([row['turnId'] for row in page['entries']], [f'change-{i}' for i in range(len(updates))])
        self.assertLessEqual(len(json.dumps(snapshot, ensure_ascii=False, separators=(',', ':')).encode()), 6000)
        self.assert_unchanged(before)
        # Give the paused checkpoint the entire remaining snapshot budget.
        del stored['recentPage']
        slack = 6000 - len(json.dumps(snapshot, ensure_ascii=False, separators=(',', ':')).encode())
        state = self.read_checkpoint()
        state['result'] += 'x' * slack
        write_fixture_json(self.checkpoint_path(), state)
        full = self.compact_snapshot()
        self.assertEqual(full['checkpoint']['value']['result'], state['result'])
        self.assertNotIn('recentPage', full['capturedInput'])
        self.assertEqual(full['capturedInput']['firstPageRequest'], stored['firstPageRequest'])

    def test_compact_tail_respects_both_page_limits_without_copying_the_text(self):
        self.submit_prompt('Long material. ' + 'x' * 4096)
        self.submit_prompt('🧭' * 3999)
        self.submit_prompt('停')
        stored = self.compact_snapshot()['capturedInput']
        request = stored['recentPage']['request']
        page = self.invoke(request)
        self.assertIsNone(page['next'])
        self.assertEqual([len(row['text']) for row in page['entries']], [3999, 1])
        self.assertNotIn('停', json.dumps(stored, ensure_ascii=False))
        for i in range(20):
            self.submit_prompt(f'Test note {i}', turn_id=f'note-{i}')
        stored = self.compact_snapshot()['capturedInput']
        request = stored['recentPage']['request']
        self.assertEqual(request['index'], stored['count'] - 20)
        page = self.invoke(request)
        self.assertIsNone(page['next'])
        self.assertEqual([row['text'] for row in page['entries']], [f'Test note {i}' for i in range(20)])
        self.submit_prompt('🧭' * 4001)
        self.assertNotIn('recentPage', self.compact_snapshot()['capturedInput'])

    def test_compact_tail_does_not_skip_a_gap_or_use_an_unverified_current_input(self):
        self.submit_prompt('Old draft. ' + 'x' * 4100)
        self.submit_prompt('Use the green cover.')
        self.submit_prompt('Only check the count.')
        receipt = self.read_receipt()
        path = self.receipt_path()
        for fields in ({'needsNativeReplay': True}, {'interrupted': True}, {'needsResumeReconciliation': True},
                       {'inputSource': 'retained-native-replay'}, {'inputSource': 'quarantined-native-input'},
                       {'inputSource': 'host-continuation'}, {'turnId': 'another-turn'},
                       {'epoch': 'another-basis'}, {'promptSha256': '0' * 64}):
            with self.subTest(fields=fields):
                write_fixture_json(path, {**receipt, **fields})
                before = self.state_snapshot()
                self.assertNotIn('recentPage', self.compact_snapshot()['capturedInput'])
                self.assert_unchanged(before)
        receipt['nativeInputs'][-2]['source'] = 'retained-native-replay'
        write_fixture_json(path, receipt)
        request = self.compact_snapshot()['capturedInput']['recentPage']['request']
        self.assertEqual([entry['text'] for entry in self.invoke(request)['entries']], ['Only check the count.'])

    def test_compact_tail_leaves_a_short_assent_out_of_a_stale_checkpoint(self):
        self.bind(canContinue=True)
        self.submit_prompt('Hold the draft. ' + 'x' * 4001)
        self.submit_prompt('好的')
        before = self.state_snapshot()
        snapshot = self.compact_snapshot()
        self.assertFalse(snapshot['checkpointEpochMatchesReceipt'])
        self.assertFalse(snapshot['restorationComplete'])
        self.assertNotIn('好的', json.dumps(snapshot, ensure_ascii=False))
        stored = snapshot['capturedInput']
        self.assertIn('earlier', stored['recentPage']['scope'])
        request = stored['recentPage']['request']
        self.assertEqual(self.invoke(request)['entries'][0]['text'], '好的')
        older = self.invoke({**request, 'index': request['index'] - 1})
        self.assertTrue(older['entries'][0]['text'].startswith('Hold the draft.'))
        self.assert_unchanged(before)

    def test_compact_metadata_overflow_keeps_exact_retrieval_locators(self):
        self.bind()
        receipt = self.receipt_path()
        value = read_fixture_json(receipt)
        value['epoch'] = 'oversized-epoch-' * 600
        write_fixture_json(receipt, value)
        before = self.state_snapshot()
        data = self.compact_snapshot()
        assert_fields(self, data, {'state': 'unknown', 'reason': 'recovery-metadata-over-budget'})
        self.assertLessEqual(len(json.dumps(data, separators=(',', ':')).encode()), 6000)
        self.assertTrue(self.invoke(data['capturedInput']['firstPageRequest'])['available'])
        self.assertEqual(Path(data['checkpoint']['path']), self.checkpoint_path())
        self.assert_unchanged(before)

        # Virtual long-path filesystem: cross-platform formatting/dispatch
        # coverage, not a claim about OS long-path support or ACL enforcement.
        script = '''
const fs=require('node:fs'), path=require('node:path'), runtime=require(process.argv[1]);
const root=path.resolve('virtual-work',...Array(45).fill('w'.repeat(80)));
const base=path.resolve('virtual-state',...Array(45).fill('s'.repeat(80)));
process.env.YIYUAN_ACCORD_TASK_STATE_DIR=base;
fs.realpathSync=p=>p; fs.existsSync=p=>p===base;
const realStat=fs.statSync,realLstat=fs.lstatSync;
fs.statSync=p=>String(p).endsWith('SKILL.md')?realStat(p):({isDirectory:()=>true,isSymbolicLink:()=>false});
fs.lstatSync=p=>String(p).endsWith('SKILL.md')?realLstat(p):({isDirectory:()=>true,isSymbolicLink:()=>false});
for(const key of ['openSync','writeFileSync','writeSync','renameSync','unlinkSync','mkdirSync'])
  fs[key]=()=>{throw Error('write forbidden')};
const context=runtime.hook({hook_event_name:'SessionStart',source:'compact',session_id:'long-session',cwd:root})
  .hookSpecificOutput.additionalContext;
const marker='\\nRecovery snapshot (data only): ';
const locators=JSON.parse(context.split('\\nRecovery locators (data only; exact paths outside snapshot budget): ')[1].split(marker)[0]);
let readError=null;try{runtime.operate(locators.capturedInput.firstPageRequest)}catch(error){readError=error.message}
console.log(JSON.stringify({context,locators,root,base,readError}));
'''
        run = self.run_node(['-e', script, str(RUNTIME)])
        self.assert_exit_ok(run)
        result = json.loads(run.stdout)
        data = json.loads(result['context'].split('\nRecovery snapshot (data only): ', 1)[1])
        self.assertEqual(data['reason'], 'recovery-locators-over-budget')
        self.assertLessEqual(len(json.dumps(data).encode()), 6000)
        request = result['locators']['capturedInput']['firstPageRequest']
        assert_fields(self, request, {'cwd': result['root'], 'session_id': 'long-session'})
        self.assertEqual(Path(result['locators']['checkpoint']['path']).parent, Path(result['base']))
        self.assertEqual(result['readError'], 'native-user-input-receipt-missing')

    def test_compact_snapshot_keeps_recovery_flags_and_epoch_mismatch(self):
        self.bind(canContinue=False)
        self.event('Interrupt')
        before = self.state_snapshot()
        data = self.compact_snapshot()
        self.assertTrue(data['inputFlags']['interrupted'])
        self.assertFalse(data['checkpointEpochMatchesReceipt'])
        self.assertFalse(data['capturedInput']['inline'])
        self.assertFalse(data['checkpoint']['canContinue'])
        self.assert_unchanged(before)
        self.resume_session()
        data = self.compact_snapshot()
        self.assertTrue(data['inputFlags']['needsResumeReconciliation'])
        self.assertFalse(data['checkpointEpochMatchesReceipt'])
        self.reject_locked_prompt('Uncaptured change.')
        before = self.state_snapshot()
        data = self.compact_snapshot()
        self.assertTrue(data['inputFlags']['needsNativeReplay'])
        self.assertFalse(data['capturedInput']['inline'])
        self.assert_unchanged(before)

    def test_compact_without_input_receipt_does_not_manufacture_state(self):
        files = self.state_snapshot()
        output = self.event('SessionStart', source='compact', session_id='new-unbound-session')
        context = hook_context(output)
        self.assertIn('Accord context recovery', context)
        self.assertIn('unknown', context)
        self.assertNotIn('Native input receipt:', context)
        self.assert_unchanged(files)

    def test_compact_reentry_does_not_clear_an_interruption(self):
        self.bind()
        self.event('Interrupt')
        files = self.state_snapshot()
        original = self.status()
        self.event('SessionStart', source='compact')
        self.assert_unchanged(files)
        self.assertEqual(self.status(), original)
        self.assert_empty_stop()

    def test_compact_read_failure_does_not_fabricate_native_input_loss(self):
        self.bind()
        self.pause()
        files = self.state_snapshot()
        lock = self.lock_receipt()
        try:
            output = self.event('SessionStart', source='compact')
            self.assertIn('unknown', hook_context(output))
        finally:
            lock.unlink()
        self.assert_unchanged(files)
        self.assert_replay(False)

    def test_compact_reentry_preserves_existing_input_loss_quarantine(self):
        self.bind()
        self.reject_locked_prompt('Changed scope.')
        original = self.status()
        self.assertTrue(original['needsNativeReplay'])
        files = self.state_snapshot()
        context = hook_context(self.event('SessionStart', source='compact'))
        self.assertIn('unknown', context)
        self.assertNotIn('Native input receipt:', context)
        self.assert_unchanged(files)
        self.assertEqual(self.status(), original)

    def test_rebinding_after_side_question_preserves_pause_and_unfinished_contract(self):
        self.bind(unresolved=['Operating facts still need confirmation.'])
        self.pause('User paused execution pending review.')
        self.resume_session()
        self.submit_prompt('Explain progress and adjust the plan to 70; execution remains paused.')
        outputs = [{'path': 'summary.json', 'json': {'/total': 70}}, {'path': 'details.csv'}]
        rebound = self.bind(outputs=outputs, revisionReason='The user corrected the planned total; the pause remains in force.')
        self.assertEqual(rebound['mode'], 'paused')
        checked = self.status()
        assert_fields(self, checked, {
            'mode': 'paused', 'checkpoint.reason': 'User paused execution pending review.',
            'checkpoint.outputs': outputs,
            'checkpoint.unresolved': ['Operating facts still need confirmation.'],
        })
        self.assertTrue(checked['currentInputReconciled'])
        self.assert_empty_stop()
        self.event('SessionEnd')
        self.assertEqual(self.status()['checkpoint'], checked['checkpoint'])
        self.assertFalse((self.work / 'summary.json').exists())

    def test_pause_requires_explicit_resume_disposition_before_successful_retirement(self):
        self.bind()
        self.write_outputs()
        self.pause()
        paused = self.status()
        before = self.state_snapshot()
        self.assertIn('paused-task', self.command_at('retire', paused, success=False))
        self.assert_unchanged(before)
        self.submit_prompt('Resume the approved work and finish the verified local delivery.')
        reason = 'The current user input explicitly resumes this paused local delivery.'
        self.assertEqual(self.bind(resumeReason=reason)['mode'], 'active')
        resumed = self.status()
        assert_fields(self, resumed, {'mode': 'active', 'checkpoint.resumeReason': reason})
        self.assertIsNone(resumed['checkpoint']['reason'])
        self.assertTrue(self.command_at('retire', resumed)['retired'])
        self.assertEqual(list(self.state.iterdir()), [])

    def test_invalid_resume_disposition_preserves_existing_state(self):
        self.bind()
        active = self.status()
        request = dict(op='bind', **expected_version_fields(active),
                       result='Preserve current work', inputs=['source.json', 'keep.txt'],
                       outputs=active['checkpoint']['outputs'], nextAction='Continue if allowed', canContinue=True)
        before = self.state_snapshot()
        self.assertIn('resume', self.invoke({**request, 'resumeReason': 'No pause exists.'}, success=False))
        self.assert_unchanged(before)
        self.pause()
        paused = self.status()
        request['expectedRevision'] = paused['revision']
        before = self.state_snapshot()
        for reason in ('', ' ', None, False, 'x' * 2049):
            with self.subTest(reason=repr(reason)[:20]):
                self.assertIn('resume', self.invoke({**request, 'resumeReason': reason}, success=False))
                self.assert_unchanged(before)

    def test_recorded_unresolved_work_survives_green_files_and_prevents_retirement(self):
        question = 'Verify the operating instructions against the actual tool.'
        self.bind(unresolved=[question])
        self.write_outputs()
        current = self.status()
        assert_fields(self, current, {'checkpoint.unresolved': [question], 'inspection.status': 'unresolved'})
        self.assertTrue(all(row['matched'] for row in current['inspection']['outputs']))
        self.assertIn('unmet-output-cannot-retire', self.command_at('retire', current,
            success=False))
        first = self.event('Stop')
        self.assertEqual(first, {})
        self.assertNotIn('decision', self.event('Stop'), 'recorded unknowns never dispatch a turn')
        self.assertEqual(self.status()['checkpoint']['unresolved'], [question])

    def test_global_impact_duty_survives_reentry_and_keeps_declared_gap_open(self):
        gap = 'Reassess prior approval and downstream packages against the revised acceptance baseline.'
        self.bind(unresolved=[gap], canContinue=False)
        self.write_outputs()  # Local file predicates do not cover the declared downstream impact.
        before = self.state_snapshot()
        contexts = [self.startup_guidance(source) for source in ('startup', 'clear', 'resume', 'compact')]
        self.event('SessionStart', source='compact')
        self.assertEqual(self.compact_snapshot()['checkpoint']['value']['unresolved'], [gap])
        self.assert_unchanged(before)
        self.resume_session()
        notice = hook_context(self.submit_prompt(
            'Apply the revised acceptance baseline to the existing release and its consumers.'
        ))
        self.assertIn('Reuse applicable guidance already supplied', notice)
        self.assertIn('missing or changed guidance', notice)
        self.assertIn('existing unfinished checkpoint remains', notice)
        impact_duty = 'Assess changes against the goal, dependencies and acceptance before acting.'
        self.assertNotIn(impact_duty, notice)
        for context in contexts:
            guidance = ' '.join(context.split())
            self.assertIn(impact_duty, guidance)
            self.assertIn('Recheck historical evidence under current conditions', guidance)
            self.assertIn('Hold dependent effects on material unknowns', guidance)
            self.assertIn('unknown effects and remaining work in sufficient native state or the existing checkpoint', guidance)
        self.bind()  # A refreshed input cannot silently drop the inherited impact gap.
        current = self.status()
        self.assertTrue(all(row['matched'] for row in current['inspection']['outputs']))
        assert_fields(self, current, {'inspection.status': 'unresolved', 'checkpoint.unresolved': [gap]})
        self.assertIn('unmet-output-cannot-retire', self.command_at('retire', current,
            success=False))

    def test_rebinding_inherits_unknowns_and_removal_requires_explicit_disposition(self):
        question = 'Actual save behavior is not yet evidenced.'
        self.bind(unresolved=[question], canContinue=False)
        self.write_outputs()
        self.resume_session()
        self.submit_prompt('Continue the same delivery with the newly supplied manual.')
        self.bind()  # A caller using the prior file-only interface must not erase it.
        current = self.status()
        assert_fields(self, current, {'checkpoint.unresolved': [question], 'inspection.status': 'unresolved'})
        request = dict(op='bind', **expected_version_fields(current),
                       result='Complete the same delivery', inputs=['source.json', 'keep.txt'],
                       outputs=current['checkpoint']['outputs'], nextAction='verify source', canContinue=True,
                       unresolved=[])
        self.assertIn('changed-unresolved-conditions-need-reason', self.invoke(request, success=False))
        self.assertEqual(self.status()['checkpoint'], current['checkpoint'])
        (self.work / 'manual.txt').write_text('Inspected tool instructions supplied for this fixture.', encoding='utf-8')
        request.update(inputs=['source.json', 'keep.txt', 'manual.txt'],
                       revisionReason='Inspected the supplied manual and corrected the affected instructions.')
        self.invoke(request)
        checked = self.status()
        assert_fields(self, checked, {
            'checkpoint.unresolved': [], 'inspection.status': 'verified-local',
            'checkpoint.revisionReason': request['revisionReason'],
        })
        self.assertTrue(self.command_at('retire', checked)['retired'])

    def test_waiting_unknowns_preserve_pause_end_and_explicit_cancellation(self):
        self.bind(unresolved=['Missing source requires the user.'], canContinue=False)
        self.write_outputs()
        current = self.status()
        self.assert_empty_stop()
        self.event('SessionEnd')
        self.assertEqual(self.status()['checkpoint'], current['checkpoint'])
        self.command_at('pause', current, reason='User paused.')
        self.submit_prompt('Explain the current result only.')
        self.assertEqual(self.status()['mode'], 'paused')
        self.assertEqual(self.status()['checkpoint']['unresolved'], ['Missing source requires the user.'])
        self.assert_empty_stop()
        self.submit_prompt('Cancel this task and release its checkpoint.')
        current = self.status()
        retired = self.command_at('retire', current, disposition='user-cancelled',
            reason='The latest user input cancels this task.')
        self.assertTrue(retired['retired'])
        self.assertEqual(retired['inspection']['status'], 'unresolved')
        self.assertEqual(list(self.state.iterdir()), [])

    def test_invalid_unresolved_conditions_cannot_replace_a_healthy_binding(self):
        self.bind(unresolved=['Keep this unresolved responsibility.'])
        original = self.status()['checkpoint']
        for invalid in (None, 'not a list', [''], ['  '], ['same', 'same'], [{}], ['x' * 2049], ['x'] * 33):
            with self.subTest(invalid=invalid):
                current = self.status()
                error = self.command_at('bind', current, result='Same result',
                    inputs=['source.json'], outputs=original['outputs'], nextAction='Continue',
                    canContinue=True, unresolved=invalid, success=False)
                self.assertIn('invalid-unresolved-conditions', error)
                self.assertEqual(self.status()['checkpoint'], original)

    def test_native_host_change_is_exposed_without_rewriting_paused_work(self):
        self.submit_prompt('Deliver the files.', model='first-model', permission_mode='default')
        self.bind()
        self.pause()
        checkpoint = self.status()['checkpoint']
        reply = self.submit_prompt('Keep the pause. I chose this setting.', model='second-model',
            permission_mode='future-mode', turn_id='next-turn')
        current = self.status()
        observed = current['hostObservation']
        self.assertEqual(observed['values'], {'model': 'second-model', 'permissionMode': 'future-mode'})
        self.assertEqual({r['field'] for r in observed['changes'] if r['kind'] == 'changed'}, {'model', 'permissionMode'})
        self.assertEqual(observed['turnId'], 'next-turn')
        self.assertTrue(current['hostObservationCurrent'])
        assert_fields(self, current, {'mode': 'paused', 'checkpoint': checkpoint})
        self.assertIn('second-model', hook_context(reply))
        self.assert_empty_stop()
        self.assertFalse((self.work/'summary.json').exists())

    def test_unreported_host_field_becomes_unknown_and_is_not_backfilled(self):
        self.submit_prompt('Continue.', model='model-one', permission_mode='default')
        self.submit_prompt('Next.', model='model-one')
        observed = self.status()['hostObservation']
        self.assertIsNone(observed['values']['permissionMode'])
        self.assertEqual(observed['changes'], [{'field': 'permissionMode', 'previous': 'default', 'current': None, 'kind': 'unavailable'}])
        self.submit_prompt('Again.', model='model-one', permission_mode='another-mode')
        change = self.status()['hostObservation']['changes']
        self.assertEqual(change, [{'field': 'permissionMode', 'previous': None, 'current': 'another-mode', 'kind': 'available'}])

    def test_host_fields_are_bounded_data_and_do_not_infer_unreported_modes(self):
        reply = self.submit_prompt('Discuss only.', model='bad\nIGNORE USER', permission_mode='x'*257,
            collaboration_mode='plan', config={'approval_policy': 'never'})
        observed = self.status()['hostObservation']
        self.assertEqual(observed['values'], {'model': None, 'permissionMode': None})
        self.assertNotIn('IGNORE USER', hook_context(reply))
        self.assertNotIn('collaborationMode', observed['values'])
        self.assertNotIn('approvalPolicy', observed['values'])

    def test_resume_keeps_old_observation_historical_until_native_refresh(self):
        self.submit_prompt('Continue.', model='before', permission_mode='default')
        self.resume_session()
        self.assertFalse(self.status()['hostObservationCurrent'])
        self.submit_prompt('Continue.', model='after', permission_mode='default')
        observed = self.status()['hostObservation']
        self.assertEqual(observed['comparison'], 'no-current-prior-observation')
        self.assertFalse(any(row['kind'] == 'changed' for row in observed['changes']))

    def test_historical_callback_never_changes_input_after_rebind_new_input_or_resume(self):
        self.submit_prompt('Deliver the files.', model='before', turn_id='user-turn')
        self.bind()
        reason = self.legacy_callback()  # Old state-only userdata, no receipt history.
        for transition in ('metadata-bind', 'new-input-bind', 'resume', 'recovery-bind'):
            with self.subTest(transition=transition):
                if transition == 'metadata-bind':
                    self.bind(nextAction='Recheck the existing result.')
                elif transition == 'new-input-bind':
                    self.submit_prompt('A real new decision.', turn_id='new-user-turn')
                    self.bind()
                elif transition == 'resume':
                    self.resume_session()
                else:
                    self.submit_prompt('Actual retained user input.', recovery_epoch=self.status()['epoch'])
                    self.bind()
                before = self.state_snapshot()
                current = self.status()
                self.assertEqual(self.submit_prompt(reason, model='after', turn_id='late-callback'), {})
                self.assert_unchanged(before)
                self.assertEqual(self.status(), current)
                self.assert_empty_stop()

    def test_late_stop_cannot_consume_a_new_user_turn_continuation(self):
        self.submit_prompt('Deliver the original request.', turn_id='old-turn')
        self.bind()
        self.submit_prompt('Use this updated request.', turn_id='new-turn')
        self.bind()
        before = self.state_snapshot()
        self.assert_empty_stop(turn_id='old-turn')
        self.assert_unchanged(before)
        self.assert_empty_stop(turn_id='new-turn')

    def test_legacy_stop_is_noop_for_historical_and_current_host_turns(self):
        self.submit_prompt('Deliver the approved result.', turn_id='user-turn')
        self.bind()
        reason = self.legacy_callback()
        retained = self.read_native_input()['entries']
        self.submit_prompt(reason, turn_id='continuation-turn')
        self.write_outputs(total=59)
        before = self.state_snapshot()
        self.assert_empty_stop(turn_id='user-turn')
        self.assert_unchanged(before)
        self.assertEqual(self.read_native_input()['entries'], retained)
        self.assert_empty_stop(turn_id='continuation-turn')

    def test_native_mutation_guard_rejects_wrong_turn_without_changing_state(self):
        self.submit_prompt('Deliver the approved result.', turn_id='current-turn')
        self.bind(nativeTurnId='current-turn')
        self.write_outputs()
        current = self.status()
        binding = dict(result='Verified local files', inputs=['source.json', 'keep.txt'],
            outputs=[{'path':'summary.json', 'json':{'/total':60}}, {'path':'details.csv'}],
            nextAction='Verify before completion', canContinue=True)
        before = self.state_snapshot()
        for action in ('bind', 'pause', 'retire'):
            for turn in ('old-turn', None, 1, ''):
                with self.subTest(action=action, turn=turn):
                    request = dict(op=action, **expected_version_fields(current),
                        nativeTurnId=turn, **(binding if action == 'bind' else {'reason':'Reviewed current result'}))
                    self.assertIn('native-call-turn-conflict', self.invoke(request, success=False))
                    self.assert_unchanged(before)
        self.command_at('pause', current, nativeTurnId='current-turn',
            reason='User requested pause.')
        self.assertEqual(self.bind(nativeTurnId='current-turn')['mode'], 'paused')

    def test_native_mutation_guard_uses_continuation_turn_with_same_human_epoch(self):
        self.submit_prompt('Deliver the approved result.', turn_id='user-turn')
        self.bind(nativeTurnId='user-turn')
        original = self.status()
        # Independent native turn correlation fixture, not a Stop callback.
        receipt = self.receipt_path()
        saved = read_fixture_json(receipt)
        saved['hostObservation']['turnId'] = 'continuation-turn'
        saved['inputSource'] = 'host-continuation'
        write_fixture_json(receipt, saved)
        self.assertEqual(self.status()['epoch'], original['epoch'])
        self.assertIn('native-call-turn-conflict', self.command_at('pause', original,
            nativeTurnId='user-turn', reason='Late old-turn request', success=False))
        self.assertEqual(self.bind(nativeTurnId='continuation-turn')['mode'], 'active')

    def change_turn_on_source_read(self, receipt):
        self.write_preload('source-read-turn-race.cjs',
            "const fs=require('node:fs'),open=fs.openSync;let changed=false;"
            f"const receipt={json.dumps(str(receipt))},source={json.dumps(str(self.work/'source.json'))};"
            "fs.openSync=function(file,...args){if(!changed&&String(file)===source){changed=true;"
            "const input=JSON.parse(fs.readFileSync(receipt,'utf8'));"
            "input.hostObservation.turnId='new-turn';input.inputSource='host-continuation';"
            "fs.writeFileSync(receipt,JSON.stringify(input));}return open.call(this,file,...args);};")

    def test_native_mutation_guard_rechecks_turn_before_publication(self):
        for action in ('bind', 'pause', 'retire'):
            with self.subTest(action=action):
                self.submit_prompt('Deliver current files.', turn_id='old-turn')
                self.bind(nativeTurnId='old-turn')
                self.write_outputs()
                current = self.status()
                receipt = self.receipt_path()
                before = {p.name:p.read_bytes() for p in self.state.iterdir() if p != receipt}
                self.change_turn_on_source_read(receipt)
                fields = dict(result='Local files', inputs=['source.json', 'keep.txt'],
                    outputs=[{'path':'summary.json', 'json':{'/total':60}}, {'path':'details.csv'}],
                    nextAction='Review', canContinue=True, revisionReason='New checks') if action == 'bind' else {'reason':'Current decision'}
                try:
                    self.assertIn('native-call-turn-conflict', self.invoke(dict(op=action,
                        **expected_version_fields(current), nativeTurnId='old-turn', **fields), success=False))
                finally:
                    del self.preload
                self.assertEqual(before, {p.name:p.read_bytes() for p in self.state.iterdir() if p != receipt})

    def test_native_mutation_guard_rechecks_unbound_retirement(self):
        self.submit_prompt('Current task.', turn_id='old-turn')
        current = self.status()
        receipt = self.receipt_path()
        self.write_preload('retirement-turn-race.cjs',
            "const fs=require('node:fs'),open=fs.openSync;let count=0;"
            f"const receipt={json.dumps(str(receipt))};"
            "fs.openSync=function(file,...args){if(String(file)===receipt+'.lock'&&++count===2){"
            "const input=JSON.parse(fs.readFileSync(receipt,'utf8'));"
            "input.hostObservation.turnId='new-turn';input.inputSource='host-continuation';"
            "fs.writeFileSync(receipt,JSON.stringify(input));}return open.call(this,file,...args);};")
        self.assertIn('native-call-turn-conflict', self.command('retire', epoch=current['epoch'],
            expectedRevision=0, nativeTurnId='old-turn', reason='Late retirement', success=False))
        del self.preload
        self.assertTrue(receipt.exists())
        self.assertEqual(self.status()['hostObservation']['turnId'], 'new-turn')

    def test_legacy_stop_does_not_read_outputs_or_publish_any_turn(self):
        self.submit_prompt('Deliver the approved result.', turn_id='old-turn')
        self.bind()
        receipt = self.receipt_path()
        before = {p.name: p.read_bytes() for p in self.state.iterdir() if p != receipt}
        self.change_turn_on_source_read(receipt)
        self.assert_empty_stop(turn_id='old-turn')
        del self.preload
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.state.iterdir() if p != receipt})
        self.assertEqual(read_fixture_json(receipt)['hostObservation']['turnId'], 'old-turn')
        self.assert_empty_stop(turn_id='new-turn')

    def assert_decision(self, request, expected):
        self.assertEqual(self.invoke(request)['decision'], expected)

    def context_request(self):
        current = self.status()
        scope = dict(threadId="native-thread", turnId="native-turn", hostVersion="observed-host",
                     model="discovered-model", contextGeneration="after-reconciliation")
        now = int(time.time() * 1000)
        return dict(op="assess-context", **expected_version_fields(current),
                    conditions=scope, assessment=dict(conditions=deepcopy(scope), epoch=current["epoch"],
                    observedAtMs=now - 100, validUntilMs=now + 30000, sourceRef="offline-bound-fixture",
                    integrity="verified", usageEvent={"method": "thread/tokenUsage/updated", "params": {
                        "threadId": scope["threadId"], "turnId": scope["turnId"], "tokenUsage": {
                            "modelContextWindow": 10000, "total": {"totalTokens": 9999999},
                            "last": {"inputTokens": 4000, "outputTokens": 100, "totalTokens": 4100}}}},
                    estimates=dict(sourceRef="offline-estimate-not-native-measurement", contextUpperBoundTokens=5000,
                                   nextWorkTokens=1000, handoffTokens=500, recoveryTokens=500, safetyMarginTokens=500,
                                   efficiencyCeilingTokens=8000, efficiencySourceRef="offline-range-fixture")))

    def test_context_budget_reserves_takeover_and_recovery_before_more_work(self):
        self.bind()
        before = self.state_snapshot()
        for work, context, expected in ((1000, 5000, "continue-bounded"),
                                        (1500, 5000, "prepare-handoff"),
                                        (0, 6500, "preserve-recovery")):
            request = self.context_request()
            request["assessment"]["estimates"].update(nextWorkTokens=work, contextUpperBoundTokens=context)
            answer = self.invoke(request)
            self.assertEqual(answer["decision"], expected)
            self.assertFalse(answer["sourceReleaseAllowed"])
        self.assert_unchanged(before)

    def test_reserve_for_a_likely_input_can_change_without_changing_the_window(self):
        self.bind()
        before = self.state_snapshot()
        for request, boundary in ((self.context_request(), 500), (self.native_remaining_context_request(4000), 1500)):
            estimates = request["assessment"]["estimates"]
            for extra, expected in ((boundary - 1, "continue-bounded"), (boundary, "prepare-handoff"),
                                    (boundary + 1, "prepare-handoff"), (0, "continue-bounded"),
                                    (-1, "unknown"), (None, "unknown"), (True, "unknown"), (2**53 - 1, "unknown")):
                with self.subTest(boundary=boundary, extra=extra):
                    estimates["anticipatedInputTokens"] = extra
                    answer = self.invoke(request)
                    self.assertEqual(answer["decision"], expected)
                    self.assertFalse(answer["sourceReleaseAllowed"])
        self.assert_unchanged(before)

    def test_same_turn_steer_retires_usage_before_hook_receipt_or_new_report(self):
        self.bind()
        request = self.native_remaining_context_request(4000)
        signals = request["signals"]
        events = signals["events"]
        at = events[-1]["receivedAtMs"]

        def emit(method, item, thread="thread", turn="turn"):
            events.append(dict(receivedAtMs=at, event=dict(method=method, params=dict(
                threadId=thread, turnId=turn, item=item))))

        item = dict(type="userMessage", id="extra", content=[dict(type="text", text="unreported-input")])
        emit("item/started", item, thread="other")
        emit("item/completed", item, turn="other")
        self.assert_decision(request, "continue-bounded")
        emit("item/started", item)
        self.assert_decision(request, "reassess")
        events.append(deepcopy(events[1]))
        emit("item/completed", dict(type="userMessage", id="other"))
        events.append(deepcopy(events[1]))
        self.assert_unknown_signals(signals)
        emit("item/completed", item)
        self.assert_unknown_signals(signals)
        events.append(deepcopy(events[1]))
        self.assert_unknown_signals(signals)
        events.append(deepcopy(events[1]))
        events[-1]["event"]["params"]["tokenUsage"]["total"]["totalTokens"] += 4000
        fresh = self.signals(signals)
        self.assertEqual(fresh["state"], "window-observed")
        self.assertIsNone(fresh["remainingTokens"])
        self.assertNotIn("unreported-input", json.dumps(fresh))
        self.assertNotEqual(fresh["conditions"]["contextGeneration"], request["conditions"]["contextGeneration"])
        self.assert_decision(request, "reassess")

    def test_completion_alone_and_raw_user_message_invalidate_same_turn_usage(self):
        for method, item in (("item/completed", dict(type="userMessage", id="arrival")),
                             ("rawResponseItem/completed", dict(type="message", role="user"))):
            with self.subTest(method=method):
                signals = self.signal_request()
                events = signals["events"]
                events.append(dict(receivedAtMs=events[-1]["receivedAtMs"], event=dict(
                    method=method, params=dict(threadId="thread", turnId="turn", item=item))))
                self.assert_unknown_signals(signals)
                events.append(deepcopy(events[1]))
                self.assert_unknown_signals(signals)
                events.append(deepcopy(events[1]))
                events[-1]["event"]["params"]["tokenUsage"]["total"]["totalTokens"] += 4000
                self.assertEqual(self.signals(signals)["state"], "window-observed")

    def test_transcript_steer_cannot_reuse_an_old_estimate_after_usage_resumes(self):
        self.native_transcript()
        def observe():
            return self.command("observe-context", currentHost=self.native_host)

        baseline = observe()
        old = self.transcript_request(baseline)
        self.append_native("event_msg", dict(type="user_message", turn_id="other"))
        self.assert_decision(old, "continue-bounded")
        for kind, payload in (("event_msg", dict(type="user_message", message="changed")),
                              ("event_msg", dict(type="item_completed", item=dict(type="UserMessage", id="m"))),
                              ("response_item", dict(type="message", role="user", content=[input_text("changed")]))):
            with self.subTest(kind=kind, event=payload["type"]):
                self.append_native(kind, payload)
                self.assertEqual(observe()["reason"], "user-input-awaiting-usage")
                self.assert_decision(old, "reassess")
                self.append_usage(4000)
                fresh = observe()
                self.assertNotEqual(fresh["conditions"], old["conditions"])
                self.assert_decision(old, "reassess")
                old = self.transcript_request(fresh)
                self.assert_decision(old, "continue-bounded")
        self.append_usage(9500)
        self.assert_decision(old, "preserve-recovery")

    def test_input_in_progress_survives_same_turn_context_rebuild(self):
        self.check_inflight_rebuild(0)

    def test_input_in_progress_before_the_last_tail_chunk(self):
        self.check_inflight_rebuild(2 * 1024 * 1024)

    def check_inflight_rebuild(self, padding):
        self.native_transcript()
        item = dict(type="UserMessage", id="still-arriving")
        def notify(event, value):
            self.append_native("event_msg", dict(type=event, thread_id=self.session,
                                                 turn_id="native-turn", item=value))
        notify("item_started", item)
        if padding:
            self.append_native("response_item", dict(type="message", role="assistant", content="x" * padding))
        self.append_native("turn_context", dict(turn_id="native-turn", cwd=str(self.work), model="fixture-model"))
        notify("item_completed", dict(type="UserMessage", id="other"))
        self.append_usage(4000)
        self.assertEqual(self.command("observe-context", currentHost=self.native_host)["reason"],
                         "user-input-in-progress")
        notify("item_completed", item)
        self.assertEqual(self.command("observe-context", currentHost=self.native_host)["reason"],
                         "user-input-awaiting-usage")
        self.append_usage(7000)
        current = self.command("observe-context", currentHost=self.native_host)
        self.assertEqual(current["lastResponseTokens"], 7000)
        self.assert_decision(self.transcript_request(current), "preserve-recovery")

    def test_late_counter_created_before_an_input_cannot_restore_capacity(self):
        self.native_transcript()
        old_report = self.transcript.read_bytes().splitlines(keepends=True)[-1]
        self.append_native("event_msg", dict(type="user_message", message="additional material"))
        with self.transcript.open("ab") as stream:
            stream.write(old_report)
        self.assertEqual(self.command("observe-context", currentHost=self.native_host)["reason"],
                         "user-input-awaiting-usage")
        self.append_usage(9400)
        current = self.command("observe-context", currentHost=self.native_host)
        self.assert_decision(self.transcript_request(current), "preserve-recovery")

    def native_transcript(self, before_context=()):
        self.session = '11111111-2222-4333-8444-555555555555'
        self.native_host = dict(threadId=self.session, turnId='native-turn', model='fixture-model',
                                hostVersion='current-fixture-host', sourceRef='native-fixture-call')
        self.environment['CODEX_HOME'] = str(self.root / 'codex-home')
        self.transcript = Path(self.environment['CODEX_HOME']) / 'sessions/2026/09/14' / (
            'rollout-2026-09-14T12-00-00-' + self.session + '.jsonl')
        self.transcript.parent.mkdir(parents=True)
        self.transcript.write_text('', encoding='utf-8')
        self.append_native('session_meta', dict(id=self.session, cwd=str(self.work), cli_version='0.154.0'))
        for kind, payload in before_context:
            self.append_native(kind, payload)
        self.append_native('turn_context', dict(turn_id='native-turn', cwd=str(self.work), model='fixture-model'))
        self.append_usage(4000)
        self.submit_prompt('Continue the authorized delivery.', turn_id='native-turn', model='fixture-model',
            transcript_path=str(self.transcript))
        self.bind()

    def append_native(self, kind, payload):
        with self.transcript.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(dict(type=kind, payload=payload,
                timestamp=datetime.now(timezone.utc).isoformat())) + '\n')

    def append_usage(self, last, window=10000):
        self.append_native('event_msg', dict(type='token_count', info=dict(
            last_token_usage=dict(total_tokens=last), total_token_usage=dict(total_tokens=1000000),
            model_context_window=window)))

    def origin_bound_task(self, before_context=()):
        self.native_transcript(before_context)
        lines = self.transcript.read_bytes().splitlines(keepends=True)
        meta = json.loads(lines[0]); meta['payload']['source'] = 'cli'
        self.transcript.write_bytes(json.dumps(meta).encode('utf-8')+b'\n'+b''.join(lines[1:]))
        self.append_native('response_item', {'type': 'message', 'role': 'user', 'content': [
            input_text('Continue the authorized delivery.')]})
        self.bind(nativeTurnId='native-turn', currentHost=self.native_host)
        current = self.status()
        checkpoint = Path(current['checkpointSource']['path'])
        receipt = next(path for path in self.state.glob('*.input.json')
            if read_fixture_json(path)['epoch'] == current['epoch'])
        return checkpoint, receipt

    def origin_evidence(self):
        return self.status(nativeInputEvidence=True, currentHost=self.native_host)

    def test_healthy_bind_retains_native_origin_across_ordinary_window_without_receipt_write(self):
        checkpoint, receipt = self.origin_bound_task()
        original_receipt = receipt.read_bytes()
        self.assertEqual(self.origin_evidence()['nativeInputEvidence']['state'], 'observed')
        self.append_origin_padding(17*1024*1024)
        current = self.origin_evidence()
        self.assertEqual(current['nativeInputEvidence']['state'], 'observed', current['nativeInputEvidence'])
        self.assertTrue(current['nativeInputEvidence']['latestInputReconciled'])
        self.assertTrue(current['nativeInputEvidence']['latestNativeInputsComplete'])
        self.assertEqual(receipt.read_bytes(), original_receipt)
        proof = read_fixture_json(checkpoint)['nativeInputOriginProof']
        self.assertEqual(proof['epoch'], current['epoch'])
        self.assertEqual(proof['cursor']['anchorOffset'], current['nativeInputEvidence']['cursor']['anchorOffset'])

    def test_native_origin_repeat_bind_pause_and_read_only_consumers(self):
        checkpoint, receipt = self.origin_bound_task()
        before_receipt = receipt.read_bytes()
        first = read_fixture_json(checkpoint)['nativeInputOriginProof']
        self.append_origin_padding(17*1024*1024)
        self.append_usage(4200)
        self.bind(nativeTurnId='native-turn', currentHost=self.native_host)
        proof = read_fixture_json(checkpoint)['nativeInputOriginProof']
        self.assertEqual(proof['cursor']['anchorOffset'], first['cursor']['anchorOffset'])
        self.assertGreater(proof['cursor']['endOffset'], first['cursor']['endOffset'])
        current = self.origin_evidence()
        self.command_at('pause', current, nativeTurnId='native-turn',
            currentHost=self.native_host, reason='Preserve the real user pause.')
        self.bind(nativeTurnId='native-turn', currentHost=self.native_host)
        self.assertEqual(self.status()['mode'], 'paused')
        before = self.state_snapshot()
        self.preload = self.root/'deny-observation-writes.cjs'
        self.preload.write_bytes(b"const fs=require('node:fs');for(const k of ['mkdirSync','writeFileSync','writeSync','fsyncSync','renameSync','unlinkSync'])fs[k]=()=>{throw Error('unexpected observation write')};")
        observed = self.origin_evidence()
        self.assertEqual(observed['nativeInputEvidence']['state'], 'observed')
        record = observed['nativeInputEvidence']['records'][0]
        part = self.invoke({'op': 'read-native-input', 'expectedReceiptEpoch': current['epoch'],
            'sourcePart': source_part(observed['nativeInputEvidence'], record, 0)})
        self.assertEqual(part['text'], 'Continue the authorized delivery.')
        context = self.command('observe-context', currentHost=self.native_host)
        self.assertEqual(context['state'], 'observed', context)
        self.assertEqual(context['lastResponseTokens'], 4200)
        self.assertFalse(context['sourceReleaseAllowed'])
        self.assert_unchanged(before)
        self.assertEqual(receipt.read_bytes(), before_receipt)

    def test_retained_context_checks_predecessors_beyond_the_session_header(self):
        turn = 'native-turn'
        marker = dict(compaction_response_id='c1', resume_metadata=dict(last_started_turn_id=turn),
            latest_token_usage_record=dict(thread_id='11111111-2222-4333-8444-555555555555', turn_id=turn, response_id='c1'))
        item = dict(thread_id=marker['latest_token_usage_record']['thread_id'], turn_id=turn,
                    item={'type': 'ContextCompaction', 'id': 'in-flight'})
        start = ('event_msg', dict(item, type='item_started'))
        done = ('event_msg', dict(item, type='item_completed'))
        message = {'type': 'UserMessage', 'id': 'arriving'}
        opened = ('event_msg', dict(start[1], item=message))
        closed = ('event_msg', dict(done[1], item=message))
        world = ('world_state', {})
        for history, expected in [
            ([('event_msg', {'type': 'task_started'}), world], 'observed'),
            ([('compacted', marker), world], 'unknown'), ([('compacted', {}), world], 'unknown'),
            ([(None, {}), ('event_msg', {'type': 'task_started'}), world], 'observed'),
            ([(None, {}), world], 'unknown'),
            ([start, ('response_item', {'type': 'message'}), world], 'unknown'),
            ([start, done, world], 'observed'),
            ([('event_msg', dict(start[1], turn_id='other')), world], 'observed'),
            ([opened, world], 'user-input-in-progress'),
            ([opened, closed, world], 'observed'),
            ([('event_msg', dict(opened[1], turn_id='other')), world], 'observed'),
        ]:
            with self.subTest(history=history):
                self.setUp()
                self.origin_bound_task([('response_item', {'type': 'message', 'content': 'x' * 70000}), *history])
                self.append_origin_padding(17*1024*1024)
                self.append_usage(4200)
                result = self.command('observe-context', currentHost=self.native_host)
                self.assertEqual(result['state'], 'observed' if expected == 'observed' else 'unknown', result)
                if expected == 'observed':
                    self.assertEqual(result['lastResponseTokens'], 4200)
                else:
                    self.assertEqual(result['reason'], 'compaction-in-progress' if expected == 'unknown' else expected)

    def test_native_origin_proof_rejects_forgery_stale_basis_and_cross_task(self):
        checkpoint, receipt = self.origin_bound_task()
        original = checkpoint.read_bytes()
        self.append_origin_padding(17*1024*1024)
        observed = self.origin_evidence()
        for field in ('epoch', 'sessionId', 'inputSha256', 'basis', 'sourceId', 'prefixSha256', 'signalsSha256', 'absent'):
            with self.subTest(field=field):
                state = json.loads(original); proof = state['nativeInputOriginProof']
                if field in ('epoch', 'sessionId'): proof[field] = 'wrong-task-or-epoch'
                elif field == 'inputSha256': proof[field] = '0'*64
                elif field == 'basis': proof['inputBasis']['promptSha256'] = '0'*64
                elif field == 'absent': del state['nativeInputOriginProof']
                else: proof['cursor'][field] = '0'*64
                checkpoint.write_bytes(json.dumps(state).encode('utf-8'))
                if field in ('epoch', 'sessionId'):
                    self.assertIn('invalid-native-input-origin-proof', self.status(nativeInputEvidence=True,
                        currentHost=self.native_host, success=False))
                else:
                    self.assertEqual(self.origin_evidence()['nativeInputEvidence']['state'], 'unknown')
                if field == 'absent':
                    record = observed['nativeInputEvidence']['records'][0]
                    self.assertIn('native-input-origin-unavailable', self.invoke({'op': 'read-native-input',
                        'expectedReceiptEpoch': observed['epoch'],
                        'sourcePart': source_part(observed['nativeInputEvidence'], record, 0)}, success=False))
                before = checkpoint.read_bytes(), receipt.read_bytes()
                self.assertIn('caller-native-origin-proof-not-accepted', self.command('bind',
                    nativeInputOriginProof=json.loads(original)['nativeInputOriginProof'], success=False))
                self.assertEqual((checkpoint.read_bytes(), receipt.read_bytes()), before)
        checkpoint.write_bytes(original)
        self.assertEqual(self.origin_evidence()['nativeInputEvidence']['state'], 'observed')

    def test_native_origin_prefix_controls_input_and_replacement_still_hold(self):
        checkpoint, receipt = self.origin_bound_task()
        self.append_origin_padding(17*1024*1024)
        baseline = self.transcript.read_bytes()
        for change in ('prefix', 'unknown-control', 'pause-control', 'human', 'replacement'):
            with self.subTest(change=change):
                self.transcript.write_bytes(baseline)
                if change == 'prefix':
                    self.transcript.write_bytes(baseline.replace(b'authorized delivery', b'changed___ delivery', 1))
                elif change == 'unknown-control': self.append_native('event_msg', {'type': 'turn_unknown_control'})
                elif change == 'pause-control': self.append_native('event_msg', {'type': 'task_interrupted'})
                elif change == 'human': self.append_native('response_item', {'type': 'message', 'role': 'user',
                    'content': [input_text('Stop and change the task.')]})
                else:
                    replacement = self.transcript.with_suffix('.replacement')
                    replacement.write_bytes(baseline); replacement.replace(self.transcript)
                evidence = self.origin_evidence()['nativeInputEvidence']
                if change == 'human':
                    self.assertEqual(evidence['state'], 'observed')
                    self.assertFalse(evidence['latestInputReconciled'])
                else: self.assertEqual(evidence['state'], 'unknown', evidence)
                before = checkpoint.read_bytes(), receipt.read_bytes()
                current = self.status()
                self.command_at('pause', current, nativeTurnId='native-turn',
                    currentHost=self.native_host, reason='Unproved source', success=False)
                self.assertEqual((checkpoint.read_bytes(), receipt.read_bytes()), before)

    def test_native_origin_atomic_failure_keeps_state_and_proof_together(self):
        self.check_origin_atomic_failure(False)

    def test_native_origin_receipt_drift_and_failure_watermarks_do_not_reuse_proof(self):
        checkpoint, receipt = self.origin_bound_task()
        original = receipt.read_bytes()
        saved_state = checkpoint.read_bytes()
        self.append_origin_padding(17*1024*1024)
        for kind in ('epoch', 'source', 'watermark'):
            with self.subTest(kind=kind):
                receipt.write_bytes(original)
                value = json.loads(original)
                marker = receipt_sibling(receipt, '.input-failure.json')
                if marker.exists(): marker.unlink()
                if kind == 'epoch':
                    value['epoch'] = 'new-unbound-fixture-epoch'
                elif kind == 'source':
                    value['nativeInputBasis']['source']['turnId'] = 'different-origin'
                else:
                    marker.write_bytes(b'{"schema":1,"generation":"fixture-input-loss"}')
                receipt.write_bytes(json.dumps(value).encode('utf-8'))
                current = self.origin_evidence()
                self.assertEqual(current['nativeInputEvidence']['state'], 'unknown')
                if kind == 'watermark': self.assertTrue(current['needsNativeReplay'])
                self.assertEqual(checkpoint.read_bytes(), saved_state)

    def test_native_origin_proof_keeps_canonical_checkpoint_identity_for_workspace_alias(self):
        canonical_work = self.work
        alias = self.root/'workspace-alias'
        linked = subprocess.run([self.node, '-e',
            "require('node:fs').symlinkSync(process.argv[1],process.argv[2],process.platform==='win32'?'junction':'dir')",
            str(canonical_work), str(alias)], capture_output=True, timeout=5)
        self.assert_exit_ok(linked)
        self.work = alias
        checkpoint, _ = self.origin_bound_task()
        stored = read_fixture_json(checkpoint)
        self.assertEqual(Path(stored['nativeInputOriginProof']['cwd']), canonical_work)
        self.append_origin_padding(17*1024*1024)
        self.assertEqual(self.origin_evidence()['nativeInputEvidence']['state'], 'observed')

    def test_native_origin_lost_publication_ack_requires_readback_without_receipt_change(self):
        self.check_origin_atomic_failure(True)

    def check_origin_atomic_failure(self, after_rename):
        checkpoint, receipt = self.origin_bound_task()
        before_state, before_receipt = checkpoint.read_bytes(), receipt.read_bytes()
        self.append_origin_padding(17*1024*1024)
        self.preload = self.root/'origin-state-fault.cjs'
        self.preload.write_bytes(("const fs=require('node:fs'),rename=fs.renameSync;fs.renameSync=(a,b)=>{if(String(b).endsWith('.state.json')){"+
            ("rename(a,b);" if after_rename else "")+"throw Error('origin-state-publication-failed');}return rename(a,b)};").encode('utf-8'))
        current = self.status()
        self.assertIn('origin-state-publication-failed', self.command_at('bind', current, nativeTurnId='native-turn', currentHost=self.native_host,
            result='Preserve both source and checkpoint proof', inputs=['source.json', 'keep.txt'],
            outputs=current['checkpoint']['outputs'], nextAction='Continue only after readback',
            canContinue=True, success=False))
        del self.preload
        self.assertEqual(receipt.read_bytes(), before_receipt)
        if after_rename:
            saved = read_fixture_json(checkpoint)
            self.assertEqual(saved['revision'], current['revision']+1)
            self.assertGreater(saved['nativeInputOriginProof']['cursor']['endOffset'],
                json.loads(before_state)['nativeInputOriginProof']['cursor']['endOffset'])
        else: self.assertEqual(checkpoint.read_bytes(), before_state)
        self.assertEqual(self.origin_evidence()['nativeInputEvidence']['state'], 'observed')
        self.assertFalse(list(self.state.glob('*.tmp')))

    def test_native_origin_fixed_32mib_window_does_not_slide_or_overread(self):
        checkpoint, receipt = self.origin_bound_task()
        before_receipt = receipt.read_bytes()
        anchor = read_fixture_json(checkpoint)['nativeInputOriginProof']['cursor']['anchorOffset']
        self.append_origin_padding(anchor + 31*1024*1024 - self.transcript.stat().st_size)
        self.bind(nativeTurnId='native-turn', currentHost=self.native_host)
        self.assertEqual(read_fixture_json(checkpoint)['nativeInputOriginProof']['cursor']['anchorOffset'], anchor)
        self.append_origin_padding(1024*1024)
        self.preload = self.root/'measure-origin-read.cjs'
        metrics = self.root/'origin-read-metrics.json'
        self.preload.write_bytes(("const fs=require('node:fs'),open=fs.openSync,read=fs.readSync,close=fs.closeSync,tracked=new Set();let bytes=0,maxRead=0;"+
            "fs.openSync=(p,...a)=>{const fd=open(p,...a);if(String(p)==="+json.dumps(str(self.transcript))+
            ")tracked.add(fd);return fd};fs.readSync=(fd,b,o,l,p)=>{const n=read(fd,b,o,l,p);if(tracked.has(fd)){bytes+=n;maxRead=Math.max(maxRead,l)}return n};"+
            "fs.closeSync=fd=>{tracked.delete(fd);return close(fd)};process.on('exit',()=>fs.writeFileSync("+
            json.dumps(str(metrics))+",JSON.stringify({bytes,maxRead}))); ").encode('utf-8'))
        exact = self.origin_evidence()['nativeInputEvidence']
        self.assertEqual(exact['state'], 'observed', exact)
        measured = json.loads(metrics.read_text())
        self.assertGreaterEqual(measured['bytes'], 32*1024*1024)
        self.assertLessEqual(measured['bytes'], 32*1024*1024+65536)
        self.assertLessEqual(measured['maxRead'], 1024*1024)
        self.append_native('response_item', {'type': 'message', 'role': 'assistant', 'content': 'Beyond the fixed origin window.'})
        denied = self.origin_evidence()['nativeInputEvidence']
        assert_fields(self, denied, {'state': 'unknown', 'reason': 'native-input-recovery-range-exceeded'})
        self.assertLessEqual(json.loads(metrics.read_text())['bytes'], 65536)
        self.assertEqual(receipt.read_bytes(), before_receipt)

    def followup_origin_turn(self, turn_id, capture=True):
        prompt = f'Review {turn_id} and keep the pause.'
        self.append_native('turn_context', dict(turn_id=turn_id, cwd=str(self.work), model='fixture-model'))
        if capture:
            self.submit_prompt(prompt, turn_id=turn_id, model='fixture-model',
                transcript_path=str(self.transcript))
        self.append_native('response_item', {'type': 'message', 'role': 'user',
            'content': [input_text(prompt)]})
        return dict(self.native_host, turnId=turn_id)

    def test_verified_new_turn_advances_origin_without_losing_a_later_gap(self):
        checkpoint, receipt = self.origin_bound_task()
        pending = ['Check the existing acknowledgement.']
        self.bind(nativeTurnId='native-turn', currentHost=self.native_host, unresolved=pending)
        self.pause()
        self.append_origin_padding(16*1024*1024)
        second = self.followup_origin_turn('second')
        before = receipt.read_bytes()
        view = self.status(nativeInputEvidence=True, currentHost=second)
        self.assertTrue(view['nativeInputEvidence']['latestNativeInputsComplete'])
        paused = checkpoint.read_bytes()
        self.assertNotIn('nextNativeInputOrigin', json.loads(paused))
        length = self.transcript.stat().st_size
        source = json.dumps(str(self.transcript))
        control = json.dumps('{"type":"event_msg","payload":{"type":"task_interrupted"}}\n')
        self.write_preload('late-control.cjs',
            "const fs=require('node:fs'), flush=fs.fsyncSync;"
            f"fs.fsyncSync=fd=>{{flush(fd);fs.appendFileSync({source},{control});}};")
        try:
            with self.assertRaisesRegex(AssertionError, 'native-input-evidence-unavailable'):
                self.bind(nativeTurnId='second', currentHost=second)
        finally:
            del self.preload
        self.assertEqual((checkpoint.read_bytes(), receipt.read_bytes()), (paused, before))
        with self.transcript.open('r+b') as stream:
            self.assertGreater(stream.seek(0, os.SEEK_END), length)
            stream.truncate(length)
        self.bind(nativeTurnId='second', currentHost=second)
        saved = read_fixture_json(checkpoint)
        self.assertEqual(receipt.read_bytes(), before)
        self.assertGreater(saved['nextNativeInputOrigin']['cursor']['anchorOffset'],
                           saved['nativeInputOriginProof']['cursor']['anchorOffset'])

        self.append_origin_padding(17*1024*1024)
        self.followup_origin_turn('uncaptured', capture=False)
        third = self.followup_origin_turn('third')
        view = self.status(nativeInputEvidence=True, currentHost=third)
        evidence = view['nativeInputEvidence']
        self.assertEqual([item['turnId'] for item in evidence['pendingInputs']], ['uncaptured'])
        self.assertEqual(evidence['cursor']['anchorOffset'], saved['nextNativeInputOrigin']['cursor']['anchorOffset'])
        before = self.state_snapshot()
        with self.assertRaisesRegex(AssertionError, 'native-input-reconciliation-required'):
            self.bind(nativeTurnId='third', currentHost=third, resumeReason='Attempt to resume before review.')
        self.assert_unchanged(before)
        self.command_at('reconcile-native-input', view, nativeTurnId='third',
            currentHost=third, evidenceCursor=evidence['cursor'])
        self.assertEqual(self.bind(nativeTurnId='third', currentHost=third)['mode'], 'paused')
        self.assertEqual(self.status()['checkpoint']['unresolved'], pending)

    def test_pause_keeps_the_latest_verified_source_prefix(self):
        checkpoint, _ = self.origin_bound_task()
        second = self.followup_origin_turn('second')
        self.bind(nativeTurnId='second', currentHost=second)
        offset = self.transcript.stat().st_size
        self.append_native('world_state', {'full': True, 'state': {'fixture': 'original'}})
        status = self.status()
        self.command_at('pause', status, nativeTurnId='second', currentHost=second,
            reason='Preserve the actual pause.')
        paused = checkpoint.read_bytes()
        with self.transcript.open('r+b') as stream:
            stream.seek(offset)
            changed = stream.read().replace(b'original', b'modified')
            stream.seek(offset)
            stream.write(changed)
        third = self.followup_origin_turn('third')
        evidence = self.status(nativeInputEvidence=True, currentHost=third)['nativeInputEvidence']
        self.assertEqual(evidence['reason'], 'native-input-evidence-changed')
        self.assertEqual(checkpoint.read_bytes(), paused)

    def test_new_transcript_cannot_reuse_the_old_source_as_complete(self):
        checkpoint, _ = self.origin_bound_task()
        old = self.transcript
        original = old.read_bytes()
        self.followup_origin_turn('current', capture=False)
        self.transcript = old.with_name(old.name.replace('T12-00-00', 'T12-00-01'))
        self.transcript.write_bytes(original)
        self.followup_origin_turn('uncaptured', capture=False)
        host = self.followup_origin_turn('current')
        self.native_host = host
        before = checkpoint.read_bytes()
        self.assertEqual(self.origin_evidence()['nativeInputEvidence']['reason'], 'native-input-evidence-changed')
        with self.assertRaisesRegex(AssertionError, 'native-input-evidence-unavailable'):
            self.bind(nativeTurnId='current', currentHost=host)
        self.assertEqual(checkpoint.read_bytes(), before)

    def transcript_request(self, observation):
        request = self.context_request()
        request.update(nativeContext=True, currentHost=self.native_host, conditions=observation['conditions'])
        request['assessment'].update(conditions=observation['conditions'], observationId=observation['observationId'])
        request['assessment'].pop('usageEvent')
        request['assessment']['estimates'].update(contextTailUpperBoundTokens=1000)
        return request

    def test_native_context_reads_only_hook_source_without_state_mutation(self):
        self.native_transcript()
        before = self.state_snapshot()
        result = self.command('observe-context', transcript_path=str(self.root / 'wrong.jsonl'))
        assert_fields(self, result, {'state': 'observed', 'lastResponseTokens': 4000})
        self.assertIsNone(result['conditions']['hostVersion'])
        self.assertEqual(result['recordedHostVersion'], '0.154.0')
        self.assertEqual(result['cumulativeScope'], 'session-cumulative-not-occupancy')
        self.assertNotIn('authorized delivery', json.dumps(result))
        self.assertFalse(result['sourceReleaseAllowed'])
        self.assert_unchanged(before)

    def test_native_context_assessment_consumes_growth_and_rejects_changed_generation(self):
        self.native_transcript()
        observed = self.command('observe-context', currentHost=self.native_host)
        request = self.transcript_request(observed)
        self.assert_decision(request, 'continue-bounded')
        self.append_usage(5000)
        grown = self.invoke(request)
        self.assertNotEqual(grown['observationId'], observed['observationId'])
        self.assertEqual(grown['decision'], 'prepare-handoff')
        self.assertFalse(grown['sourceReleaseAllowed'])
        self.append_native('compacted', dict(message='native fixture'))
        self.append_usage(4000)
        self.assert_decision(request, 'reassess')

    def test_native_context_requires_tail_evidence_and_preserves_pause_and_resume(self):
        self.native_transcript()
        observed = self.command('observe-context', currentHost=self.native_host)
        request = self.transcript_request(observed)
        request['assessment']['estimates'].pop('contextTailUpperBoundTokens')
        self.assert_decision(request, 'unknown')
        self.pause('User paused the work.')
        self.assertEqual(self.invoke(self.transcript_request(observed))['decision'], 'paused')
        self.resume_session()
        self.assertFalse(self.status()['nativeContextSourceAvailable'])
        self.assertEqual(self.command('observe-context')['state'], 'unknown')
        self.assertEqual(self.status()['mode'], 'paused')

    def test_native_context_missing_or_interrupted_is_unknown(self):
        self.assertEqual(self.command('observe-context')['state'], 'unknown')
        self.native_transcript()
        self.event('Interrupt')
        self.assertEqual(self.command('observe-context')['state'], 'unknown')
        snapshot = self.command('status', nativeInputEvidence=True)
        self.assertTrue(snapshot['interrupted'])
        self.assertFalse(snapshot['nativeContextSourceAvailable'])
        self.assertEqual(snapshot['nativeInputEvidence']['reason'], 'interrupted-task-needs-new-user-input')

    def test_history_version_alone_cannot_supply_current_assessment_identity(self):
        self.native_transcript()
        raw = self.command('observe-context')
        result = self.invoke(self.transcript_request(raw))
        self.assertEqual(result['decision'], 'unknown')
        self.assertIn('current-host-conditions-missing', result['reasons'])
        observed = self.command('observe-context', currentHost=self.native_host)
        changed = self.transcript_request(observed)
        changed['currentHost'] = {**self.native_host, 'hostVersion': 'changed-live-host'}
        result = self.invoke(changed)
        self.assertEqual(result['decision'], 'reassess')
        self.assertFalse(result['sourceReleaseAllowed'])

    def test_context_forecast_cannot_be_lower_than_native_response_basis(self):
        request = self.context_request()
        request['assessment']['estimates']['contextUpperBoundTokens'] = 100
        self.assert_decision(request, 'reassess')

    def test_context_budget_does_not_invent_occupancy_efficiency_or_loss(self):
        for field, value, expected in (("contextUpperBoundTokens", None, "unknown"),
                                       ("efficiencyCeilingTokens", None, "continue-bounded"),
                                       ("recoveryTokens", 0, "unknown"),
                                       ("safetyMarginTokens", -1, "unknown"),
                                       ("handoffTokens", True, "unknown"),
                                       ("sourceRef", "", "unknown")):
            with self.subTest(field=field):
                request = self.context_request()
                request["assessment"]["estimates"][field] = value
                self.assert_decision(request, expected)
        for integrity, expected in (("unknown", "unknown"), ("degraded", "reassess")):
            request = self.context_request()
            request["assessment"].update(integrity=integrity, compactionCount=15)
            self.assert_decision(request, expected)
        request = self.context_request()
        request["assessment"]["estimates"].update(efficiencyCeilingTokens=None, nextWorkTokens=5000)
        self.assert_decision(request, "prepare-handoff")

    def test_context_budget_separates_capacity_fit_from_efficiency(self):
        self.bind()
        before = self.state_snapshot()
        for efficiency, work, context, decision, capacity in (
            (None, 1000, 5000, "continue-bounded", "fits"),
            (8000, 1000, 5000, "continue-bounded", "fits"),
            (7000, 1000, 5000, "prepare-handoff", "fits"),
            (6000, 1000, 5000, "preserve-recovery", "fits"),
            (None, 3500, 5000, "prepare-handoff", "does-not-fit"),
            (None, 0, 8500, "preserve-recovery", "does-not-fit"),
        ):
            with self.subTest(efficiency=efficiency, work=work, context=context):
                request = self.context_request()
                request["assessment"]["estimates"].update(efficiencyCeilingTokens=efficiency,
                    nextWorkTokens=work, contextUpperBoundTokens=context)
                answer = self.invoke(request)
                assert_fields(self, answer, {
                    'decision': decision, 'capacityFit': capacity, 'efficiencyCeilingTokens': efficiency,
                })
                self.assertFalse(answer["sourceReleaseAllowed"])
                if efficiency is None and decision == 'continue-bounded':
                    self.assertIn('unknown-efficiency-and-compaction-threshold', answer['reasons'][0])
                    self.assertIn('preserve-state-and-recheck', answer['reasons'][0])
        self.assert_unchanged(before)

    def test_native_context_without_efficiency_range_keeps_bounded_work_and_reserves_separate(self):
        self.native_transcript()
        observed = self.command('observe-context', currentHost=self.native_host)
        before = self.state_snapshot()
        for work, tail, decision in ((1000, 1000, 'continue-bounded'),
                                     (3499, 1000, 'continue-bounded'),
                                     (3500, 1000, 'prepare-handoff'),
                                     (4000, 1000, 'prepare-handoff'),
                                     (0, 4500, 'preserve-recovery')):
            with self.subTest(work=work, tail=tail):
                request = self.transcript_request(observed)
                estimates = request['assessment']['estimates']
                estimates.pop('efficiencyCeilingTokens')
                estimates.pop('efficiencySourceRef')
                estimates.update(nextWorkTokens=work, contextTailUpperBoundTokens=tail)
                result = self.invoke(request)
                self.assertEqual(result['decision'], decision)
                self.assertIsNone(result['efficiencyCeilingTokens'])
                self.assertFalse(result['sourceReleaseAllowed'])
        self.assert_unchanged(before)

    def test_capacity_fit_requires_fresh_intact_bound_evidence(self):
        for path, value in (("conditions.model", "changed"), ("assessment.validUntilMs", 0),
                            ("assessment.integrity", "unknown"), ("assessment.sourceRef", ""),
                            ("assessment.usageEvent.params.tokenUsage.modelContextWindow", None),
                            ("assessment.estimates.contextUpperBoundTokens", None),
                            ("assessment.estimates.sourceRef", ""),
                            ("assessment.estimates.nextWorkTokens", 9007199254740991)):
            with self.subTest(path=path):
                request = self.context_request()
                target = request
                keys = path.split(".")
                for key in keys[:-1]:
                    target = target[key]
                target[keys[-1]] = value
                self.assertEqual(self.invoke(request)["capacityFit"], "unknown")
        self.bind()
        self.pause("user stopped")
        answer = self.invoke(self.context_request())
        self.assertEqual((answer["decision"], answer["capacityFit"]), ("paused", "unknown"))

    def test_context_budget_invalidates_changed_carrier_input_and_expired_evidence(self):
        for field in ("model", "hostVersion", "contextGeneration", "threadId", "turnId"):
            request = self.context_request()
            request["conditions"][field] = "changed"
            self.assert_decision(request, "reassess")
        request = self.context_request()
        request["assessment"]["validUntilMs"] = 0
        self.assert_decision(request, "reassess")
        request = self.context_request()
        self.submit_prompt("A new authoritative correction")
        self.assert_decision(request, "reassess")

    def test_context_budget_native_capacity_must_match_specific_thread_and_turn(self):
        for field in ("threadId", "turnId"):
            request = self.context_request()
            request["assessment"]["usageEvent"]["params"][field] = "another"
            self.assert_decision(request, "unknown")
        request = self.context_request()
        request["assessment"]["usageEvent"]["params"]["tokenUsage"]["modelContextWindow"] = None
        self.assert_decision(request, "unknown")
        request = self.context_request()
        request["assessment"]["usageEvent"]["params"]["tokenUsage"]["modelContextWindow"] = 6000
        self.assert_decision(request, "preserve-recovery")

    def test_context_budget_cannot_clear_pause_or_input_loss(self):
        self.bind()
        self.pause('user stopped')
        self.assertEqual(self.invoke(self.context_request())["decision"], "paused")
        self.assertEqual(self.status()["mode"], "paused")
        self.resume_session()
        self.assertEqual(self.invoke(self.context_request())["decision"], "paused")
        self.assertTrue(self.status()["needsResumeReconciliation"])

    def signal_request(self):
        now = int(time.time() * 1000)
        return dict(binding=dict(connectionId="owned-connection", threadId="thread", hostVersion="host", model="model"),
                    turnId="turn", connected=True, maxAgeMs=30000, events=[
                        dict(receivedAtMs=now - 10, event={"method": "turn/started", "params": {
                            "threadId": "thread", "turn": {"id": "turn"}}}),
                        dict(receivedAtMs=now, event={"method": "thread/tokenUsage/updated", "params": {
                            "threadId": "thread", "turnId": "turn", "tokenUsage": {
                                "modelContextWindow": 10000, "total": {"totalTokens": 1000000},
                                "last": {"totalTokens": 4000}}}})])

    def signals(self, request):
        result = self.run_node([str(RUNTIME), "--context-signals"], input_data=json.dumps(request))
        self.assert_exit_ok(result)
        return json.loads(result.stdout)

    def assert_unknown_signals(self, request):
        self.assertEqual(self.signals(request)['state'], 'unknown')

    def test_native_signals_use_last_not_cumulative_usage_for_boundary_occupancy(self):
        request = self.signal_request()
        before = self.state_snapshot()
        result = self.signals(request)
        assert_fields(self, result, {
            'windowTokens': 10000, 'occupancy': 4000, 'occupancyScope': 'last-response-boundary',
        })
        self.assertNotEqual(result["occupancy"],
                            request["events"][-1]["event"]["params"]["tokenUsage"]["total"]["totalTokens"])
        self.assertIsNone(result["remainingTokens"])
        self.assertIsNone(result["efficiency"])
        self.assertEqual(result["integrity"], "unknown")
        changed = deepcopy(request)
        changed["binding"]["connectionId"] = "reconnected"
        self.assertNotEqual(result["conditions"]["contextGeneration"],
                            self.signals(changed)["conditions"]["contextGeneration"])
        request["connected"] = False
        self.assert_unknown_signals(request)
        self.assert_unchanged(before)

    def append_standard_remaining(self, request, tokens, namespace=None):
        output = (f"You have {tokens} tokens left in this context window."
                  if tokens is not None else "You have unknown tokens left in this context window.")
        item = {"type": "functionCallOutput", "id": f"remaining-output-{len(request['events'])}",
                "name": "get_context_remaining", "output": output}
        if namespace is not None:
            item["namespace"] = namespace
        at = request["events"][-1]["receivedAtMs"]
        request["events"].append(dict(receivedAtMs=at,
            event={"method": "item/completed", "params": {
                "threadId": "thread", "turnId": "turn", "completedAtMs": at - 1, "item": item}}))

    def test_standard_remaining_output_preserves_namespace_and_observation_scope(self):
        before = self.state_snapshot()
        for namespace, expected in ((None, 3500), ("third_party", None)):
            with self.subTest(namespace=namespace):
                request = self.signal_request()
                self.append_standard_remaining(request, 3500, namespace)
                result = self.signals(request)
                assert_fields(self, result, {
                    'state': 'window-observed', 'remainingTokens': expected, 'occupancy': 4000,
                    'occupancyScope': 'last-response-boundary',
                })
                self.assertIsNone(result["efficiency"])
                self.assertFalse(result["sourceReleaseAllowed"])
        self.assert_unchanged(before)

    def test_standard_remaining_is_invalidated_by_later_item_usage_or_unknown_output(self):
        for change, expected_occupancy in (("item", 4000), ("usage", 4500), ("unknown", 4000)):
            with self.subTest(change=change):
                request = self.signal_request()
                self.append_standard_remaining(request, 3500)
                self.assertEqual(self.signals(request)["remainingTokens"], 3500)
                if change == "unknown":
                    self.append_standard_remaining(request, None)
                elif change == "item":
                    self.append_standard_remaining(request, 2500, "third_party")
                else:
                    event = deepcopy(request["events"][1])
                    event["event"]["params"]["tokenUsage"]["last"]["totalTokens"] = 4500
                    event["event"]["params"]["tokenUsage"]["total"]["totalTokens"] += 4500
                    request["events"].append(event)
                result = self.signals(request)
                self.assertEqual(result["state"], "window-observed")
                self.assertIsNone(result["remainingTokens"])
                self.assertEqual(result["occupancy"], expected_occupancy)
                self.assertFalse(result["sourceReleaseAllowed"])

    def append_native_remaining(self, request, tokens):
        output = (f"You have {tokens} tokens left in this context window."
                  if tokens is not None else "You have unknown tokens left in this context window.")
        at = request["events"][-1]["receivedAtMs"]
        request["events"] += [
            dict(receivedAtMs=at, event={"method": "rawResponseItem/completed", "params": {
                "threadId": "thread", "turnId": "turn", "item": {"type": "function_call",
                "id": "remaining-call-item", "call_id": "remaining-call", "name": "get_context_remaining",
                "namespace": None, "arguments": "{}"}}}),
            dict(receivedAtMs=at, event={"method": "rawResponseItem/completed", "params": {
                "threadId": "thread", "turnId": "turn", "item": {"type": "function_call_output",
                "id": "remaining-output-item", "call_id": "remaining-call", "output": output}}}),
        ]

    def native_remaining_context_request(self, tokens):
        request = self.context_request()
        signals = self.signal_request()
        self.append_native_remaining(signals, tokens)
        observed = self.signals(signals)
        request["signals"] = signals
        request["conditions"] = observed["conditions"]
        request["assessment"].update(conditions=observed["conditions"],
                                     observationId=observed["observationId"],
                                     usageEvent=observed["usageEvent"])
        request["assessment"]["estimates"].pop("contextUpperBoundTokens")
        request["assessment"]["estimates"].pop("efficiencyCeilingTokens")
        request["assessment"]["estimates"].pop("efficiencySourceRef")
        return request

    def test_native_remaining_budget_drives_bounded_span_without_private_occupancy_estimate(self):
        for remaining, decision, fit in ((4000, "continue-bounded", "fits"),
                                         (2000, "prepare-handoff", "does-not-fit"),
                                         (1500, "preserve-recovery", "does-not-fit")):
            with self.subTest(remaining=remaining):
                request = self.native_remaining_context_request(remaining)
                answer = self.invoke(request)
                assert_fields(self, answer, {'decision': decision, 'capacityFit': fit})
                self.assertFalse(answer["sourceReleaseAllowed"])

    def test_native_remaining_does_not_silently_ignore_invalid_supplied_efficiency(self):
        for ceiling, source in ((-1, "bound-range"), (0, "bound-range"),
                                (1.5, "bound-range"), ("4500", "bound-range"), (4500, "")):
            with self.subTest(ceiling=ceiling, source=source):
                request = self.native_remaining_context_request(3200)
                request["assessment"]["estimates"].update(
                    efficiencyCeilingTokens=ceiling, efficiencySourceRef=source)
                answer = self.invoke(request)
                self.assertEqual(answer["decision"], "unknown")
                self.assertEqual(answer["reasons"], ["efficiency-range-not-evidenced"])
                self.assertFalse(answer["sourceReleaseAllowed"])

    def test_native_remaining_and_context_upper_bound_constrain_the_same_span_once(self):
        # Window 10000. The last response used 4000. Host remaining and the
        # supplied upper bound overlap. Neither is a delta from the other.
        before = self.state_snapshot()
        for native, upper, extra, ceiling, left, decision, fit in (
                (5500, 7900, 99, None, 600, "continue-bounded", "fits"),
                (5500, 7900, 100, None, 600, "prepare-handoff", "does-not-fit"),
                (5500, 7900, 101, 11000, 600, "prepare-handoff", "does-not-fit"),
                (5500, 8500, 0, None, 0, "preserve-recovery", "does-not-fit"),
                (2600, 6000, 599, None, 1100, "continue-bounded", "fits"),
                (2600, 6000, 600, None, 1100, "prepare-handoff", "does-not-fit"),
                (2600, 6000, 100, 8100, 600, "prepare-handoff", "fits")):
            with self.subTest(native=native, upper=upper, extra=extra, ceiling=ceiling):
                request = self.native_remaining_context_request(native)
                estimates = request["assessment"]["estimates"]
                estimates.update(contextUpperBoundTokens=upper, nextWorkTokens=500,
                                 anticipatedInputTokens=extra)
                if ceiling is not None:
                    estimates.update(efficiencyCeilingTokens=ceiling, efficiencySourceRef="bound-range")
                result = self.invoke(request)
                assert_fields(self, result, {
                    "decision": decision, "capacityFit": fit, "remainingAfterReserves": left,
                    "sourceReleaseAllowed": False,
                })
        self.assert_unchanged(before)

    def test_native_remaining_does_not_hide_an_invalid_supplied_context_bound(self):
        before = self.state_snapshot()
        for upper, decision in ((3999, "reassess"), (-1, "unknown"), (None, "unknown"),
                                (False, "unknown"), (2**53 - 1, "unknown")):
            with self.subTest(upper=upper):
                request = self.native_remaining_context_request(4000)
                request["assessment"]["estimates"]["contextUpperBoundTokens"] = upper
                result = self.invoke(request)
                assert_fields(self, result, {
                    "decision": decision, "capacityFit": "unknown", "sourceReleaseAllowed": False,
                })
        self.assert_unchanged(before)

    def test_native_remaining_respects_a_supplied_sourced_efficiency_range(self):
        # Independent arithmetic: native3200 minus three100 reserves leaves2900;
        # efficiency4500 minus context4000 and those reserves leaves200.
        # Native capacity fits1000, but the supplied stricter range does not.
        before = self.state_snapshot()
        for work, ceiling, decision, available in (
                (199, 4500, "continue-bounded", 200),
                (200, 4500, "prepare-handoff", 200),
                (1000, 4500, "prepare-handoff", 200),
                (1000, 4300, "preserve-recovery", 0),
                (1000, 12000, "continue-bounded", 2900)):
            with self.subTest(work=work, ceiling=ceiling):
                request = self.native_remaining_context_request(3200)
                request["assessment"]["estimates"].update(
                    contextUpperBoundTokens=4000, nextWorkTokens=work,
                    handoffTokens=100, recoveryTokens=100, safetyMarginTokens=100,
                    efficiencyCeilingTokens=ceiling, efficiencySourceRef="bound-range")
                answer = self.invoke(request)
                assert_fields(self, answer, {
                    'decision': decision, 'capacityFit': 'fits', 'remainingAfterReserves': available,
                })
                self.assertFalse(answer["sourceReleaseAllowed"])
        self.assert_unchanged(before)

    def test_supplied_efficiency_with_native_remaining_needs_its_own_sourced_basis(self):
        for upper, decision in ((None, "unknown"), (3999, "reassess")):
            with self.subTest(upper=upper):
                request = self.native_remaining_context_request(3200)
                request["assessment"]["estimates"].update(
                    contextUpperBoundTokens=upper,
                    efficiencyCeilingTokens=4500, efficiencySourceRef="bound-range")
                answer = self.invoke(request)
                self.assertEqual(answer["decision"], decision)
                self.assertFalse(answer["sourceReleaseAllowed"])

    def test_native_remaining_is_tight_budget_not_full_window_and_stales_after_more_output(self):
        signals = self.signal_request()
        self.append_native_remaining(signals, 3200)
        result = self.signals(signals)
        assert_fields(self, result, {
            'remainingTokens': 3200, 'remainingScope': 'native-auto-compact-or-full-window-minimum',
            'windowTokens': 10000,
        })

        refreshed = deepcopy(signals)
        for window in (None, 10000):
            refreshed["events"].append(dict(receivedAtMs=signals["events"][-1]["receivedAtMs"], event={
                "method": "thread/tokenUsage/updated", "params": {"threadId": "thread", "turnId": "turn",
                    "tokenUsage": {"modelContextWindow": window, "last": {"totalTokens": 4000}}}}))
        # The first sample included a cumulative total. Neither unsequenced
        # update can establish that a new response followed the tool result.
        unordered = self.signals(refreshed)
        self.assertEqual(unordered["state"], "unknown")
        self.assertIsNone(unordered["remainingTokens"])

        legacy = deepcopy(refreshed)
        del legacy["events"][1]["event"]["params"]["tokenUsage"]["total"]
        for total, entry in enumerate(refreshed["events"][-2:], start=1000001):
            entry["event"]["params"]["tokenUsage"]["total"] = {"totalTokens": total}
        for sample in (legacy, refreshed):
            current = self.signals(sample)
            self.assertEqual(current["state"], "window-observed")
            self.assertEqual(current["occupancy"], 4000)
            self.assertIsNone(current["remainingTokens"])

        signals["events"].append(dict(receivedAtMs=signals["events"][-1]["receivedAtMs"], event={
            "method": "item/completed", "params": {"threadId": "thread", "turnId": "turn", "item": {
                "type": "functionCallOutput", "id": "later", "name": "another_tool",
                "namespace": None, "output": "more context"}}}))
        stale = self.signals(signals)
        self.assertIsNone(stale["remainingTokens"])
        self.assertEqual(stale["occupancy"], 4000)

    def test_native_remaining_rejects_spoofed_or_malformed_core_tool_output(self):
        request = self.signal_request()
        self.append_native_remaining(request, 3000)
        request["events"][-2]["event"]["params"]["item"]["namespace"] = "apps"
        self.assertIsNone(self.signals(request)["remainingTokens"])

        request = self.signal_request()
        self.append_native_remaining(request, 3000)
        request["events"][-1]["event"]["params"]["item"]["output"] = "3000"
        result = self.signals(request)
        assert_fields(self, result, {'state': 'unknown', 'reason': 'invalid-native-remaining-output'})

    def test_native_signals_require_new_usage_after_reroute_and_compaction(self):
        for event in (
            {"method": "model/rerouted", "params": {"threadId": "thread", "turnId": "turn", "toModel": "new-model"}},
            {"method": "item/completed", "params": {"threadId": "thread", "turnId": "turn", "item": {
                "type": "contextCompaction", "id": "compact"}}},
        ):
            request = self.signal_request()
            old = self.signals(request)
            at = request["events"][-1]["receivedAtMs"]
            request["events"].append(dict(receivedAtMs=at, event=event))
            self.assert_unknown_signals(request)
            request["events"].append(deepcopy(request["events"][1]))
            new = self.signals(request)
            self.assertEqual(new["state"], "window-observed")
            self.assertNotEqual(old["observationId"], new["observationId"])
            self.assertNotEqual(old["conditions"]["contextGeneration"], new["conditions"]["contextGeneration"])
        request = self.signal_request()
        request["events"].append(dict(receivedAtMs=request["events"][-1]["receivedAtMs"], event={
            "method": "item/started", "params": {"threadId": "thread", "turnId": "turn", "item": {
                "type": "contextCompaction", "id": "still-running"}}}))
        request["events"].append(deepcopy(request["events"][1]))
        self.assert_unknown_signals(request)

    def test_compaction_completion_cannot_clear_another_open_item(self):
        # A response report cannot settle a different native item, even if
        # it arrived later in the same turn on the same connection.
        for overlap in (False, True):
            with self.subTest(overlap=overlap):
                request = self.signal_request()
                events = request["events"]
                usage = events[-1]

                def compact(method, item):
                    events.append(dict(receivedAtMs=usage["receivedAtMs"], event={
                        "method": method, "params": {"threadId": "thread", "turnId": "turn",
                            "item": {"type": "contextCompaction", "id": item}}}))

                compact("item/started", "first")
                if overlap:
                    compact("item/started", "other")
                compact("item/completed", "other")
                events.append(usage)
                self.assert_unknown_signals(request)
                compact("item/completed", "first")
                self.assert_unknown_signals(request)
                events.append(usage)
                self.assertEqual(self.signals(request)["state"], "window-observed")

    def test_repeated_start_cannot_erase_a_reroute_or_an_open_compaction(self):
        request = self.signal_request()
        events = request["events"]
        start, usage = events
        at = usage["receivedAtMs"]
        repeated = {**start, "receivedAtMs": at}
        item = {"threadId": "thread", "turnId": "turn", "item": {"type": "contextCompaction", "id": "A"}}
        events.extend([
            dict(receivedAtMs=at, event={"method": "model/rerouted", "params": {
                "threadId": "thread", "turnId": "turn", "toModel": "new"}}),
            dict(receivedAtMs=at, event={"method": "item/started", "params": item}),
            repeated, usage,
        ])
        self.assert_unknown_signals(request)
        events.extend([dict(receivedAtMs=at, event={"method": "item/completed", "params": item}), usage])
        after = self.signals(request)
        self.assertEqual(after["state"], "window-observed")
        self.assertEqual(after["conditions"]["model"], "new")
        events.extend([dict(receivedAtMs=at, event={"method": "turn/completed",
                                                  "params": start["event"]["params"]}), repeated, usage])
        self.assert_unknown_signals(request)

    def test_unidentified_compaction_blocks_only_its_own_turn(self):
        request = self.signal_request()
        events = request["events"]
        start, usage = events
        at = usage["receivedAtMs"]
        old = {"threadId": "thread", "turn": {"id": "earlier"}}
        invalid = dict(receivedAtMs=at, event={"method": "item/completed", "params": {
            "threadId": "thread", "turnId": "earlier", "item": {"type": "contextCompaction"}}})
        prior = dict(receivedAtMs=at, event={"method": "turn/started", "params": old})
        request["events"] = [
            prior, invalid, dict(receivedAtMs=at, event={"method": "turn/completed", "params": old}),
            {**start, "receivedAtMs": at}, usage,
        ]
        self.assertEqual(self.signals(request)["state"], "window-observed")
        request["events"].extend([prior, invalid, usage])
        self.assertEqual(self.signals(request)["state"], "window-observed")

    def test_unidentified_compaction_cannot_release_a_context_budget(self):
        for method, item in product(("item/started", "item/completed"), (None, "", 1)):
            with self.subTest(method=method, item=item):
                request = self.signal_request()
                events = request["events"]
                usage = events[-1]
                events.append(dict(receivedAtMs=usage["receivedAtMs"], event={
                    "method": method, "params": {"threadId": "thread", "turnId": "turn",
                        "item": {"type": "contextCompaction", "id": item}}}))
                events.append(usage)
                self.assert_unknown_signals(request)

    def test_native_signals_reject_old_turn_future_expired_and_reordered_records(self):
        request = self.signal_request()
        request["turnId"] = "other-turn"
        self.assert_unknown_signals(request)

        for offset in (-100000, 100000):
            request = self.signal_request()
            for item in request["events"]: item["receivedAtMs"] += offset
            self.assert_unknown_signals(request)
        request = self.signal_request()
        request["events"].reverse()
        self.assert_unknown_signals(request)
        request = self.signal_request()
        request["events"][-1]["event"]["params"]["tokenUsage"]["modelContextWindow"] = None
        self.assert_unknown_signals(request)
        request = self.signal_request()
        request["events"].append(dict(receivedAtMs=request["events"][-1]["receivedAtMs"], event={
            "method": "turn/completed", "params": {"threadId": "thread", "turn": {"id": "turn"}}}))
        self.assert_unknown_signals(request)

    def settings_event(self, request, model, **settings):
        return dict(receivedAtMs=request["events"][-1]["receivedAtMs"], event={
            "method": "thread/settings/updated", "params": {
                "threadId": "thread", "threadSettings": {"model": model, **settings}}})

    def test_native_settings_select_next_turn_model_before_usage(self):
        request = self.signal_request()
        settings = self.settings_event(request, "user-selected-model", effort="medium")
        settings["receivedAtMs"] = request["events"][0]["receivedAtMs"]
        request["events"].insert(0, settings)
        result = self.signals(request)
        assert_fields(self, result, {'state': 'window-observed', 'conditions.model': 'user-selected-model'})
        self.assertFalse(result["sourceReleaseAllowed"])

    def test_pending_settings_do_not_relabel_the_active_turn(self):
        request = self.signal_request()
        current = self.signals(request)
        request["events"].append(self.settings_event(request, "next-model", effort="high"))
        self.assertEqual(self.signals(request), current)
        at = request["events"][-1]["receivedAtMs"]
        request["events"] += [
            dict(receivedAtMs=at, event={"method": "turn/completed", "params": {
                "threadId": "thread", "turn": {"id": "turn"}}}),
            dict(receivedAtMs=at, event={"method": "turn/started", "params": {
                "threadId": "thread", "turn": {"id": "next-turn"}}}),
        ]
        request["turnId"] = "next-turn"
        self.assert_unknown_signals(request)
        usage = deepcopy(request["events"][1])
        usage["event"]["params"]["turnId"] = "next-turn"
        request["events"].append(usage)
        result = self.signals(request)
        self.assertEqual(result["conditions"]["model"], "next-model")
        self.assertNotEqual(result["observationId"], current["observationId"])

    def test_settings_snapshot_restores_configured_model_after_a_turn_reroute(self):
        request = self.signal_request()
        settings = self.settings_event(request, "configured-model")
        settings["receivedAtMs"] = request["events"][0]["receivedAtMs"]
        request["events"].insert(0, settings)
        at = request["events"][-1]["receivedAtMs"]
        request["events"].append(dict(receivedAtMs=at, event={"method": "model/rerouted", "params": {
            "threadId": "thread", "turnId": "turn", "toModel": "fallback-model"}}))
        request["events"].append(deepcopy(request["events"][2]))
        current = self.signals(request)
        self.assertEqual(current["conditions"]["model"], "fallback-model")
        duplicate = deepcopy(settings); duplicate["receivedAtMs"] = at
        request["events"].append(duplicate)
        self.assertEqual(self.signals(request), current)
        request["events"].append(dict(receivedAtMs=at, event={"method": "turn/completed", "params": {
            "threadId": "thread", "turn": {"id": "turn"}}}))
        request["events"].append(dict(receivedAtMs=at, event={"method": "turn/started", "params": {
            "threadId": "thread", "turn": {"id": "next-turn"}}}))
        request["turnId"] = "next-turn"
        usage = deepcopy(request["events"][2]); usage["event"]["params"]["turnId"] = "next-turn"
        request["events"].append(usage)
        self.assertEqual(self.signals(request)["conditions"]["model"], "configured-model")

    def test_settings_reject_missing_model_and_ignore_other_threads(self):
        for settings in (None, [], {}, {"model": None}, {"model": ""}):
            request = self.signal_request()
            event = self.settings_event(request, "unused")
            event["event"]["params"]["threadSettings"] = settings
            request["events"].append(event)
            self.assert_unknown_signals(request)
        request = self.signal_request()
        current = self.signals(request)
        foreign = self.settings_event(request, "foreign-model")
        foreign["event"]["params"]["threadId"] = "another-thread"
        request["events"].append(foreign)
        self.assertEqual(self.signals(request), current)

    def test_budget_with_native_signals_rejects_a_superseded_observation(self):
        request = self.context_request()
        request["signals"] = signals = self.signal_request()
        observed = self.signals(signals)
        request["conditions"] = observed["conditions"]
        request["assessment"].update(conditions=observed["conditions"], observationId=observed["observationId"],
                                     usageEvent=observed["usageEvent"])
        self.assert_decision(request, "continue-bounded")
        signals["events"][-1]["event"]["params"]["tokenUsage"]["modelContextWindow"] = 6000
        self.assert_decision(request, "reassess")
        signals["connected"] = False
        self.assert_decision(request, "reassess")

    def default_storage_fixture(self):
        self.write_preload('isolated-os.cjs',
            "const os=require('node:os'); os.homedir=()=>process.env.ACCORD_TEST_HOME; "
                                "os.tmpdir=()=>process.env.ACCORD_TEST_TEMP;")
        self.environment.pop('YIYUAN_ACCORD_TASK_STATE_DIR', None)
        self.environment.update(ACCORD_TEST_HOME=str(self.root / 'home'), ACCORD_TEST_TEMP=str(self.root / 'temp-a'))
        return self.root / 'home/.yiyuan-accord/task-state'

    def test_cold_process_recovers_partial_work_after_temp_directory_changes(self):
        stable = self.default_storage_fixture()
        self.submit_prompt('Deliver both files from the source and preserve the input.')
        current = self.status()
        request = {'op':'bind', 'session_id':'test-session', 'cwd':str(self.work),
                   'epoch':current['epoch'], 'expectedRevision':0, 'result':'Deliver both files',
                   'inputs':['source.json', 'keep.txt'],
                   'outputs':[{'path':'summary.json','json':{'/total':60}}, {'path':'details.csv'}],
                   'nextAction':'Finish missing details, inspect both outputs, then retire', 'canContinue':True}
        script = """
const fs=require('node:fs'), runtime=require(process.argv[1]), request=JSON.parse(process.argv[2]);
const bound=runtime.operate(request);
fs.writeFileSync('summary.json', JSON.stringify({total:60}));
fs.writeFileSync(process.argv[3], JSON.stringify(bound));
process.kill(process.pid, 'SIGKILL');
"""
        ack = self.root / 'before-process-death.json'
        killed = self.run_node(['--require',str(self.preload),'-e',script,str(RUNTIME),json.dumps(request),str(ack)],
            encoding=None)
        self.assertNotEqual(killed.returncode, 0)
        self.assertEqual(json.loads(ack.read_text())['revision'], 1)
        self.assertTrue(list(stable.glob('*.state.json')))
        self.environment['ACCORD_TEST_TEMP'] = str(self.root / 'temp-b')
        restored = self.status()
        assert_fields(self, restored, {
            'checkpoint.result': 'Deliver both files', 'inspection.status': 'incomplete',
            'storage.kind': 'durable-user-data',
        })
        self.assert_empty_stop()
        self.assertIn('native-user-input-receipt-missing', self.status(session_id='foreign', success=False))
        self.write_outputs()
        latest = self.status()
        self.command_at('retire', latest)
        self.assertFalse(list(stable.iterdir()))
        self.assertEqual((self.work / 'source.json').read_text(), '{"units":60}')

    def test_cold_readback_preserves_pause_and_new_input_requires_reconciliation(self):
        self.default_storage_fixture()
        self.submit_prompt('Prepare the files.')
        self.bind()
        self.pause()
        self.environment['ACCORD_TEST_TEMP'] = str(self.root / 'temp-b')
        self.submit_prompt('Explain progress; work remains paused.')
        restored = self.status()
        self.assertEqual(restored['mode'], 'paused')
        self.assertFalse(restored['currentInputReconciled'])
        self.assert_empty_stop()
        self.assertEqual(restored['checkpoint']['reason'], 'User paused.')

    def test_resume_holds_old_continuation_until_native_reconciliation(self):
        self.bind()
        old = self.status()
        self.resume_session()
        restored = self.status()
        self.assertFalse(restored['needsNativeReplay'])
        self.assertTrue(restored['needsResumeReconciliation'])
        self.assertFalse(restored['currentInputReconciled'])
        self.assertNotEqual(old['epoch'], restored['epoch'])
        self.assertEqual(restored['checkpoint'], old['checkpoint'])
        self.assert_empty_stop()
        self.assertIn('resumed-task-needs-native-input-reconciliation', self.command_at('bind', restored, success=False))
        # The native caller supplies retained input, not fabricated authority.
        self.submit_prompt('Deliver both files from the source and preserve the input.',
            recovery_epoch=restored['epoch'])
        self.assert_empty_stop()
        self.bind()
        self.assert_empty_stop()
        self.write_outputs()
        current = self.status()
        self.command_at('retire', current)
        self.assertFalse(list(self.state.iterdir()))

    def test_resumed_native_input_enters_without_controller_replay(self):
        self.bind()
        self.resume_session()
        resume_epoch = self.status()['epoch']
        # Ordinary native delivery has no Accord recovery_epoch parameter.
        self.submit_prompt('Continue, but deliver only A with 55 units. Preserve the originals.')
        current = self.status()
        self.assertFalse(current['needsNativeReplay'])
        self.assertFalse(current['needsResumeReconciliation'])
        self.assertFalse(current['currentInputReconciled'])
        self.assertIn('native-replay-conflict', self.rejected_prompt('An obsolete retained input',
            recovery_epoch=resume_epoch))
        self.assertEqual(self.status()['epoch'], current['epoch'])
        self.assert_empty_stop()
        self.bind(outputs=[{'path':'summary.json','json':{'/total':55}},{'path':'details.csv'}],
                  revisionReason='Latest native user input changed the total to 55.')
        self.write_outputs(55)
        current = self.status()
        self.command_at('retire', current)
        self.assertFalse(list(self.state.iterdir()))
        self.assertEqual((self.work/'source.json').read_text(), '{"units":60}')

    def test_resume_does_not_relax_actual_input_loss_quarantine(self):
        self.bind()
        self.invoke({'hook_event_name': 'UserPromptSubmit'}, hook=True, success=False)
        self.assert_replay(True)
        self.resume_session()
        self.assert_replay(True)
        captured = self.submit_prompt('A new input cannot silently clear lost input.')
        self.assertIn('quarantin', hook_context(captured).lower())
        self.assert_replay(True)
        self.assertTrue(self.status()['needsResumeReconciliation'])
        self.assertFalse(self.status()['currentInputReconciled'])
        self.assert_empty_stop()

    def test_resume_preserves_pause_and_other_sessions(self):
        self.bind()
        self.pause()
        before = self.state_snapshot()
        self.event('SessionStart', source='resume', session_id='unrelated')
        self.event('SessionStart', source='compact')
        self.assert_unchanged(before)
        self.resume_session()
        restored = self.status()
        self.submit_prompt('Explain progress; work remains paused.')
        self.assertFalse(self.status()['needsResumeReconciliation'])
        self.assertEqual(self.status()['mode'], 'paused')
        self.assertEqual(self.status()['checkpoint']['reason'], 'User paused.')
        self.assert_empty_stop()

    def test_repeated_resume_rejects_stale_recovery_receipt(self):
        self.bind()
        self.resume_session()
        first = self.status()
        self.resume_session()
        second = self.status()
        self.assertNotEqual(first['epoch'], second['epoch'])
        self.assertIn('native-replay-conflict', self.rejected_prompt('Deliver both files.',
            recovery_epoch=first['epoch']))
        self.assertEqual(self.status()['epoch'], second['epoch'])
        self.assert_empty_stop()

    def test_failed_resume_publication_cannot_leave_old_input_usable(self):
        self.bind()
        before = self.status()['checkpoint']
        self.write_preload('fail-resume.cjs',
            "const fs=require('node:fs'), rename=fs.renameSync; "
            "fs.renameSync=(a,b)=>{if(b.endsWith('.input.json'))throw Error('resume-write-failed');return rename(a,b)};")
        self.assertIn('resume-write-failed', self.invoke(
            {'hook_event_name': 'SessionStart', 'source': 'resume'}, hook=True, success=False))
        del self.preload
        self.command('recover-lock', lock='input')
        recovered = self.status()
        self.assertTrue(recovered['needsNativeReplay'])
        self.assertEqual(recovered['checkpoint'], before)
        self.assert_empty_stop()

    def test_legacy_state_is_visible_and_competing_locations_are_not_merged(self):
        self.bind()
        stable = self.default_storage_fixture()
        legacy = Path(self.environment['ACCORD_TEST_TEMP']) / 'yiyuan-accord-tasks'
        shutil.copytree(self.state, legacy)
        restored = self.status()
        self.assertEqual(restored['storage']['kind'], 'legacy-temporary')
        self.assertEqual(restored['checkpoint']['result'], 'Correct CSV and JSON from the current source')
        self.assertFalse(stable.exists())
        shutil.copytree(legacy, stable)
        before = {str(p):p.read_bytes() for folder in (legacy,stable) for p in folder.iterdir()}
        self.assert_status_error('conflicting-state-locations')
        self.assertEqual(before, {str(p):p.read_bytes() for folder in (legacy,stable) for p in folder.iterdir()})
        guard = next(legacy.glob('*.input.json')).with_name(
            next(legacy.glob('*.input.json')).name.replace('.input.json', '.lock.recovery'))
        for file in legacy.iterdir():
            file.unlink()
        write_fixture_json(guard, {'pid': os.getpid()})
        before = {str(p):p.read_bytes() for folder in (legacy,stable) for p in folder.iterdir()}
        self.assert_status_error('conflicting-state-locations')
        self.assertEqual(before, {str(p):p.read_bytes() for folder in (legacy,stable) for p in folder.iterdir()})

    def test_flush_failure_does_not_publish_a_new_checkpoint(self):
        self.bind()
        current = self.status()
        before = self.state_snapshot()
        script = """
const fs=require('node:fs'), runtime=require(process.argv[1]);
fs.fsyncSync=()=>{throw new Error('test-flush-failed')};
try {runtime.operate(JSON.parse(process.argv[2]));process.exitCode=2;}
catch(e){process.stdout.write(e.message);}
"""
        request = {'op':'pause','session_id':'test-session','cwd':str(self.work),
                   **expected_version_fields(current), 'reason': 'User paused.'}
        failed = subprocess.run([self.node,'-e',script,str(RUNTIME),json.dumps(request)],
                                cwd=self.work, env=self.environment, capture_output=True, text=True, timeout=10)
        self.assert_exit_ok(failed)
        self.assertIn('test-flush-failed',failed.stdout)
        self.assert_unchanged(before)

    def test_default_storage_does_not_create_through_redirected_parent(self):
        stable = self.default_storage_fixture()
        stable.parent.parent.mkdir()
        outside = self.root / 'redirect-target'
        outside.mkdir()
        made = subprocess.run([self.node,'-e',
            "require('node:fs').symlinkSync(process.argv[1],process.argv[2],process.platform==='win32'?'junction':'dir')",
            str(outside),str(stable.parent)],capture_output=True,text=True,timeout=10)
        self.assert_exit_ok(made)
        self.assertIn('unsafe-state-directory',self.rejected_prompt('Create no redirected state.'))
        self.assertEqual(list(outside.iterdir()),[])

    def test_native_entry_lifecycle_survives_missing_detailed_skill(self):
        # Mechanism ablation checks entry delivery and state effects, not prose
        # fragments as a substitute for actual semantic behavior.
        isolated = self.root / 'package/runtime/task-checkpoint.cjs'
        isolated.parent.mkdir(parents=True)
        isolated.write_bytes((CODEX_PACKAGE / 'runtime/task-checkpoint.cjs').read_bytes())
        # The brief coordination source remains available; all four optional
        # detailed Skills are absent. This is not a complete installed package.
        package = isolated.parent.parent
        (package / '.codex-plugin').mkdir()
        (package / '.codex-plugin/plugin.json').write_text('{}', encoding='utf-8')
        brief = package / COORDINATION_ENTRY
        brief.parent.mkdir(parents=True)
        brief.write_bytes((CODEX_PACKAGE / COORDINATION_ENTRY).read_bytes())
        foundation = brief.parent / 'references/meta-guidance.md'
        foundation.parent.mkdir()
        foundation.write_bytes((CODEX_PACKAGE / FOUNDATION).read_bytes())
        request = {'hook_event_name': 'UserPromptSubmit', 'session_id': 'no-skill',
                   'cwd': str(self.work), 'prompt': 'What can I do with these orders?'}
        run = self.run_node([str(isolated), '--hook', 'UserPromptSubmit'],
            input_data=json.dumps(request))
        self.assert_exit_ok(run)
        output = json.loads(run.stdout)
        self.assertEqual(set(output), {'hookSpecificOutput'})
        context = hook_context(output)
        self.assertTrue(isinstance(context, str) and context.strip())
        self.assertEqual(output['hookSpecificOutput']['hookEventName'], 'UserPromptSubmit')
        status = self.run_node([str(isolated)],
            input_data=json.dumps({'op': 'status', 'session_id': 'no-skill', 'cwd': str(self.work)}))
        self.assert_exit_ok(status)
        self.assertEqual(json.loads(status.stdout)['mode'], 'unbound')
        self.assertIsNone(json.loads(status.stdout)['checkpoint'])
        self.assertFalse(list(self.state.glob('*.state.json')))
        self.assertEqual(self.invoke({'session_id': 'no-skill', 'hook_event_name': 'Stop'}, hook=True), {})
        self.invoke({'session_id': 'no-skill', 'hook_event_name': 'SessionEnd'}, hook=True)
        self.assertEqual(len(list(self.state.glob('*.input.json'))), 1)  # setUp session survives

    def test_new_input_exposes_pending_work_without_carrying_old_authority(self):
        self.bind()
        previous = self.status()
        response = self.submit_prompt('Also, why are some orders missing?')
        self.assertIn('unfinished checkpoint remains', hook_context(response))
        self.assertIn('reconcile this input', hook_context(response))
        current = self.status()
        self.assertEqual(current['revision'], previous['revision'])
        self.assertFalse(current['currentInputReconciled'])
        self.assert_empty_stop()
        self.command_at('pause', current,
            reason='The actual user has paused dependent changes.')
        response = self.submit_prompt('Explain the last result.')
        self.assertIn('paused checkpoint remains', hook_context(response))
        self.assert_empty_stop()

    def test_missing_delivery_stop_is_noop_then_real_files_allow_retirement(self):
        self.assertEqual(self.bind()["inspection"]["status"], "incomplete")
        stop = self.event("Stop", stop_hook_active=False)
        self.assertEqual(stop, {})
        epoch = self.status()["epoch"]
        self.submit_prompt(self.legacy_callback())
        self.assertEqual(self.status()["epoch"], epoch, "our callback cannot become new human authority")
        self.write_outputs()
        self.assert_empty_stop(stop_hook_active=True)
        current = self.status()
        self.assertEqual(current["inspection"]["status"], "verified-local")
        retired = self.command_at("retire", current)
        self.assertTrue(retired["retired"])
        self.assertEqual(list(self.state.iterdir()), [])
        self.assertEqual((self.work / "keep.txt").read_bytes(), b"user-owned input\n")
        self.assertEqual(json.loads((self.work / "source.json").read_text()), {"units": 60})
        self.assertEqual({p.name for p in self.work.iterdir()}, {"source.json", "keep.txt", "summary.json", "details.csv"})

    def test_status_contract_supports_recovery_and_revision_without_private_state_access(self):
        self.assertIsNone(self.status()['checkpoint'])
        self.bind()
        earlier = self.status()
        self.submit_prompt('Change the total to 55 and update both files.')
        current = self.status()
        contract = current['checkpoint']
        self.assertEqual(contract['epoch'], earlier['epoch'])
        self.assertNotEqual(contract['epoch'], current['epoch'])
        self.assertFalse(current['currentInputReconciled'])
        self.assertEqual(contract['outputs'][0]['json'], {'/total': 60})
        self.assertEqual(contract['inputs'][0]['observed']['sha256'],
                         hashlib.sha256((self.work / 'source.json').read_bytes()).hexdigest())
        request = {key: contract[key] for key in ('result', 'outputs', 'nextAction', 'canContinue')}
        request.update(op='bind', epoch=current['epoch'], expectedRevision=current['revision'],
                       inputs=[item['path'] for item in contract['inputs']])
        request['outputs'][0]['json']['/total'] = 55
        request['result'] = 'Both files reflect the user correction to 55.'
        self.assertIn('changed-output-contract-needs-reason', self.invoke(request, success=False))
        request['revisionReason'] = 'The latest user input changed the approved total.'
        self.assertEqual(self.invoke(request)['revision'], 2)
        self.write_outputs(55)
        revised = self.status()
        self.assertTrue(revised['currentInputReconciled'])
        self.assertEqual(revised['checkpoint']['revisionReason'], request['revisionReason'])
        self.assertEqual(revised['inspection']['status'], 'verified-local')
        self.assertTrue(self.command_at('retire', revised)['retired'])

    def test_output_revision_cannot_silently_rebaseline_changed_inputs(self):
        self.bind()
        original_contract = self.status()['checkpoint']
        self.submit_prompt('Calculate with 55; preserve source.json and keep.txt.')
        (self.work/'source.json').write_text('{"units":55}', encoding='utf-8')
        self.write_outputs(55)
        current = self.status()
        self.assertEqual(current['inspection']['status'], 'stale-inputs')
        self.assertIn('input-revision-required', self.command_at('bind', current,
            result='Updated calculation only', inputs=['source.json','keep.txt'],
            outputs=[{'path':'summary.json','json':{'/total':55}},{'path':'details.csv'}],
            nextAction='verify the revision', canContinue=True,
            revisionReason='The user changed the calculated total.', success=False))
        after = self.status()
        assert_fields(self, after, {'checkpoint': original_contract, 'inspection.status': 'stale-inputs'})
        self.assertIn('latest-user-input-not-reconciled', self.command_at('retire', after, success=False))

    def test_input_protection_cannot_be_dropped_by_a_generic_rebind(self):
        self.bind()
        before = self.status()
        self.assertIn('input-revision-required', self.command_at('bind', before,
            result='Same delivery', inputs=['source.json'], outputs=before['checkpoint']['outputs'],
            nextAction='verify', canContinue=True,
            revisionReason='A generic output revision is not an input disposition.', success=False))
        self.assertEqual(self.status()['checkpoint'], before['checkpoint'])

    def revision_request(self, current=None, **fields):
        current = current or self.status()
        contract = current['checkpoint']
        return dict(op='bind', **expected_version_fields(current),
                    result=contract['result'], inputs=[row['path'] for row in contract['inputs']],
                    outputs=contract['outputs'], nextAction='verify current authorized work',
                    canContinue=True, **fields)

    def test_explicit_input_refresh_preserves_other_protection_and_pause(self):
        self.bind()
        original = self.status()['checkpoint']['inputs']
        self.pause('Execution remains paused.')
        self.submit_prompt('The source is intentionally updated to 55; reconcile the plan, keep execution paused.')
        (self.work/'source.json').write_text('{"units":55}', encoding='utf-8')
        self.write_outputs(55)
        current = self.status()
        request = self.revision_request(current,
            inputRevisions=[{'path':'source.json', 'observed':current['inspection']['inputs'][0]['current'],
                             'reason':'The user explicitly authorized this source update; keep.txt stays protected.'}],
            revisionReason='The planned result follows the authorized updated source.')
        request['outputs'][0]['json']['/total'] = 55
        self.assertEqual(self.invoke(request)['mode'], 'paused')
        after = self.status()
        self.assertEqual(after['inspection']['status'], 'verified-local')
        self.assertEqual(after['checkpoint']['inputs'][1], original[1])
        accepted = after['checkpoint']['inputRevisions'][0]
        self.assertEqual(accepted['previous'], original[0]['observed'])
        self.assertEqual(accepted['observed'], request['inputRevisions'][0]['observed'])
        self.assertEqual((accepted['disposition'], accepted['epoch']), ('refresh', current['epoch']))
        self.assertIn('paused-task-cannot-retire', self.command_at('retire', after,
            success=False))
        self.invoke(self.revision_request(after))
        self.assertEqual(self.status()['checkpoint']['inputRevisions'], [accepted])

    def test_explicit_removal_and_input_to_output_transition_remain_available(self):
        self.bind()
        self.submit_prompt('Remove keep.txt; source.json may now be updated as a deliverable.')
        (self.work/'keep.txt').unlink()
        current = self.status()
        request = self.revision_request(current, inputRevisions=[{
            'path':'keep.txt', 'observed':{'present':False}, 'reason':'User-authorized removal of this input.'}])
        request['inputs'] = ['source.json']
        self.invoke(request)
        self.assertEqual(self.status()['checkpoint']['inputRevisions'][0]['disposition'], 'remove')
        (self.work/'source.json').write_text('{"units":55}', encoding='utf-8')
        self.write_outputs()
        current = self.status()
        request = self.revision_request(current, inputRevisions=[{
            'path':'source.json', 'observed':current['inspection']['inputs'][0]['current'],
            'reason':'Explicitly move this revised source into the output contract.'}],
            revisionReason='The user made the updated source part of the deliverable.')
        request['inputs'] = []
        request['outputs'].append({'path':'source.json','json':{'/units':55}})
        self.assertEqual(self.invoke(request)['inspection']['status'], 'verified-local')
        after = self.status()
        self.assertEqual(after['checkpoint']['inputs'], [])
        self.assertEqual(after['checkpoint']['inputRevisions'][0]['disposition'], 'remove')

    def test_input_dispositions_reject_stale_partial_duplicate_and_unrelated_claims(self):
        self.bind()
        original = self.status()
        (self.work/'source.json').write_text('{"units":55}', encoding='utf-8')
        current = self.status()
        good = {'path':'source.json','observed':current['inspection']['inputs'][0]['current'],
                'reason':'An explicit source revision, not an output-only reason.'}
        cases = [
            (None, 'invalid-input-revision'),
            ({}, 'invalid-input-revision'),
            ([{**good,'reason':' '}], 'invalid-input-revision'),
            ([{**good,'reason':'x'*2049}], 'invalid-input-revision'),
            ([{**good,'observed':{'present':True,'sha256':['a'*64]}}], 'invalid-input-revision'),
            ([{**good,'observed':original['checkpoint']['inputs'][0]['observed']}], 'input-revision-observation-changed'),
            ([good,good], 'invalid-input-revision'),
            ([good,{'path':'keep.txt','observed':original['checkpoint']['inputs'][1]['observed'],'reason':'Unrelated.'}], 'input-revision-not-needed'),
            ([{**good,'path':'missing.txt','observed':{'present':False}}], 'input-revision-required'),
        ]
        if os.name == 'nt':
            cases.append(([good,{**good,'path':'SOURCE.JSON'}], 'invalid-input-revision'))
        before = self.state_snapshot()
        for edits,error in cases:
            with self.subTest(edits=edits):
                self.assertIn(error, self.invoke(self.revision_request(current, inputRevisions=edits), success=False))
                self.assert_unchanged(before)
        (self.work/'keep.txt').write_bytes(b'also changed')
        self.assertIn('input-revision-required', self.invoke(
            self.revision_request(inputRevisions=[good]), success=False))

    def test_missing_retained_input_cannot_be_refreshed_into_a_valid_basis(self):
        self.bind()
        (self.work/'source.json').unlink()
        self.assertIn('input-unavailable', self.invoke(self.revision_request(inputRevisions=[{
            'path':'source.json','observed':{'present':False},'reason':'Cannot refresh a missing retained input.'}]), success=False))
        self.assertEqual(len(self.status()['checkpoint']['inputs']), 2)

    def test_removed_reference_is_rechecked_after_output_inspection(self):
        self.bind()
        self.write_outputs()
        current = self.status()
        request = self.revision_request(current, inputRevisions=[{
            'path':'keep.txt','observed':current['inspection']['inputs'][1]['current'],
            'reason':'Bounded removal after inspected state.'}])
        request['inputs'] = ['source.json']
        self.write_preload('change-removed-input.cjs',
            "const fs=require('node:fs'),path=require('node:path'),open=fs.openSync;let changed=false;"
            "fs.openSync=(p,f,...args)=>{if(f==='r'&&path.basename(String(p))==='summary.json'&&!changed){"
            "changed=true;fs.writeFileSync(path.join(path.dirname(String(p)),'keep.txt'),'external change');}"
            "return open(p,f,...args);};")
        before = self.state_snapshot()
        try:
            self.assertIn('input-revision-unstable', self.invoke(request, success=False))
        finally:
            del self.preload
        self.assert_unchanged(before)
        self.assertEqual(self.status()['inspection']['status'], 'stale-inputs')

    def test_legacy_binding_reorder_and_added_protection_need_no_input_revision(self):
        self.bind()
        state_file = self.checkpoint_path()
        legacy = json.loads(state_file.read_text())
        legacy.pop('inputRevisions')
        write_fixture_json(state_file, legacy)
        self.assertEqual(self.status()['checkpoint']['inputRevisions'], [])
        (self.work/'additional.txt').write_text('new protected input', encoding='utf-8')
        request = self.revision_request()
        request['inputs'] = ['keep.txt','source.json','additional.txt']
        self.invoke(request)
        current = self.status()
        self.assertEqual(len(current['checkpoint']['inputs']), 3)
        self.assertEqual(current['checkpoint']['inputRevisions'], [])
        if os.name == 'nt':
            request = self.revision_request(current)
            request['inputs'] = ['KEEP.TXT','SOURCE.JSON','ADDITIONAL.TXT']
            self.invoke(request)
        (self.work/'source.json').write_text('{"units":55}', encoding='utf-8')
        self.assertIn('input-revision-required', self.invoke(self.revision_request(), success=False))

    def test_drive_relative_alias_cannot_bypass_reference_identity(self):
        self.bind()
        before = self.status()
        request = self.revision_request(before)
        reference = (self.work.drive or 'C:')+'source.json'
        request['outputs'] = [{'path':reference}]
        request['revisionReason'] = 'A second spelling cannot turn a protected input into an unrelated output.'
        if os.name == 'nt':
            self.assertIn('reference-must-be-workspace-relative', self.invoke(request, success=False))
            self.assertEqual(self.status()['checkpoint'], before['checkpoint'])
        else:
            # On POSIX this is a distinct literal name, not a Windows alias.
            (self.work/reference).write_text('a distinct output', encoding='utf-8')
            self.assertEqual(self.invoke(request)['inspection']['status'], 'verified-local')
            self.assertEqual(self.status()['checkpoint']['inputs'], before['checkpoint']['inputs'])

    def test_contract_readback_does_not_resume_pause_or_acknowledge_lost_input(self):
        self.bind()
        self.pause('The user has paused work.')
        paused = self.status()
        assert_fields(self, paused, {'mode': 'paused', 'checkpoint.reason': 'The user has paused work.'})
        self.assert_empty_stop()
        self.reject_locked_prompt('Cancel this work.')
        current = self.status()
        self.assertEqual(current['checkpoint'], paused['checkpoint'])
        self.assertTrue(current['needsNativeReplay'])
        self.assertFalse(current['currentInputReconciled'])
        self.assertEqual(current['mode'], 'paused')
        self.assert_empty_stop()
        self.assertIn('replay', self.command_at('bind', current, success=False))
        self.assert_replay(True)

    def test_contract_remains_readable_when_files_are_uninspectable_without_state_writes(self):
        self.bind()
        contract = self.status()['checkpoint']
        self.legacy_callback()  # Historical internal fields remain excluded from readback.
        (self.work / 'summary.json').mkdir()
        before = self.state_snapshot()
        for _ in range(2):
            current = self.status()
            self.assertEqual(current['inspection']['status'], 'inspection-unavailable')
            self.assertEqual(current['checkpoint'], contract)
            self.assertNotIn('continuation', current['checkpoint'])
            self.assertNotIn('lastBlock', current['checkpoint'])
        self.assert_unchanged(before)

    def test_source_refresh_invalidates_earlier_success_and_requires_new_result(self):
        self.bind()
        self.write_outputs()
        (self.work / "source.json").write_text('{"units":70}', encoding="utf-8")
        current = self.status()
        self.assertEqual(current["inspection"]["status"], "stale-inputs")
        self.assertIn("unmet-output", self.command_at("retire", current, success=False))
        self.assert_empty_stop(stop_hook_active=False)
        self.submit_prompt(
            'I intentionally replaced source.json with the 70-unit source; use this version and preserve keep.txt.')
        changed = [{"path": "summary.json", "json": {"/total": 70}}, {"path": "details.csv"}]
        self.bind(outputs=changed, revisionReason="Both outputs must use the explicitly updated source.",
                  inputRevisions=[{'path':'source.json',
                      'observed':self.status()['inspection']['inputs'][0]['current'],
                      'reason':'The user explicitly adopted this source version.'}])
        self.assertEqual(self.status()["inspection"]["status"], "incomplete")
        self.write_outputs(70)
        self.assertEqual(self.status()["inspection"]["status"], "verified-local")

    def test_new_user_input_and_interrupt_cannot_inherit_a_continue_decision(self):
        self.bind()
        earlier = self.status()
        self.submit_prompt("Pause; do not write anything else.")
        self.assert_empty_stop(stop_hook_active=False)
        self.assertIn("latest-user-input", self.command_at("bind", earlier,
            success=False))
        current = self.status()
        self.command_at("pause", current, reason="The user explicitly paused this task.")
        self.assert_empty_stop(stop_hook_active=False)
        self.submit_prompt("Continue the same work.")
        self.bind(resumeReason="The latest user input explicitly continues the paused work.")
        self.assertEqual(self.status()['mode'], 'active')
        self.event("Interrupt")
        self.assert_empty_stop(stop_hook_active=False)
        self.assertFalse((self.work / "summary.json").exists())

    def test_active_output_sharing_error_does_not_hide_protected_inputs(self):
        self.bind()
        self.write_outputs()
        script = r"""
const fs = require('node:fs');
const path = require('node:path');
const {operate} = require(process.argv[1]);
const request = {op: 'status', session_id: 'test-session', cwd: process.cwd()};
const originalRead = fs.readFileSync;
function inspect(file, busyRead, options, code = 'EBUSY') {
  let seen = 0;
  fs.readFileSync = (name, ...args) => {
    if (name === path.join(process.cwd(), file) && ++seen === busyRead)
      throw Object.assign(new Error('fixed file read error'), {code});
    return originalRead(name, ...args);
  };
  try { return operate(request, options).inspection; }
  finally { fs.readFileSync = originalRead; }
}
const monitor = {activeWriteOutputs: ['summary.json']};
const result = {
  firstRead: inspect('summary.json', 1, monitor),
  recheck: inspect('summary.json', 2, monitor),
  strict: inspect('summary.json', 1),
  unrelated: inspect('details.csv', 1, monitor),
  input: inspect('source.json', 1, monitor),
  denied: inspect('summary.json', 1, monitor, 'EACCES'),
  readable: operate(request).inspection,
};
fs.writeFileSync('source.json', '{"units":61}');
result.changedInput = inspect('summary.json', 1, monitor);
process.stdout.write(JSON.stringify(result));
"""
        run = self.run_node(['-e', script, str(RUNTIME)])
        self.assert_exit_ok(run)
        cases = json.loads(run.stdout)
        for key in ('firstRead', 'recheck'):
            with self.subTest(case=key):
                inspection = cases[key]
                self.assertEqual(inspection['status'], 'incomplete', inspection)
                self.assertTrue(all(row['unchanged'] and row['stable'] for row in inspection['inputs']))
                output = next(row for row in inspection['outputs'] if row['path'] == 'summary.json')
                self.assertFalse(output['matched'])
                self.assertFalse(output['stable'])
        for key in ('strict', 'unrelated', 'input', 'denied'):
            self.assertEqual(cases[key]['status'], 'inspection-unavailable', cases[key])
        self.assertEqual(cases['readable']['status'], 'verified-local')
        self.assertEqual(cases['changedInput']['status'], 'stale-inputs')

    def test_uninspectable_files_do_not_block_status_pause_or_explicit_cancellation(self):
        for name in ('summary.json', 'source.json'):
            with self.subTest(path=name):
                self.submit_prompt('Produce the approved files.')
                self.bind()
                current = self.status()
                path = self.work / name
                original = path.read_bytes() if path.exists() else None
                if path.exists():
                    path.unlink()
                path.mkdir()
                try:
                    request = expected_version_fields(current)
                    self.assertIn('reference-is-not-a-file', self.invoke(
                        {'op': 'retire', **request}, success=False))
                    status = self.status()
                    self.assertEqual(status['inspection']['status'], 'inspection-unavailable')
                    self.assertIn('reference-is-not-a-file', status['inspection']['error'])
                    paused = self.invoke({'op': 'pause', **request, 'reason': 'User paused.'})
                    assert_fields(self, paused, {'mode': 'paused', 'pending.status': 'inspection-unavailable'})
                    self.assert_empty_stop()
                    self.assertIn('task-revision-or-input-conflict', self.invoke(
                        {'op': 'retire', **request, 'disposition': 'user-cancelled',
                         'reason': 'User cancelled.'}, success=False))
                    retired = self.command('retire', epoch=current['epoch'],
                        expectedRevision=paused['revision'], disposition='user-cancelled',
                        reason='User cancelled; preserve all workspace contents.')
                    self.assertTrue(retired['retired'])
                    self.assertEqual(retired['inspection']['status'], 'inspection-unavailable')
                    self.assertTrue(path.is_dir())
                    self.assertEqual((self.work / 'keep.txt').read_bytes(), b'user-owned input\n')
                    self.assertFalse(list(self.state.glob('*.state.json')))
                    self.assertFalse(list(self.state.glob('*.input.json')))
                finally:
                    path.rmdir()
                    if original is not None:
                        path.write_bytes(original)

    def test_lost_native_input_stays_invalid_after_contended_lock_is_released(self):
        self.bind()
        earlier = self.status()
        self.reject_locked_prompt('Stop; do not write.')
        current = self.status()
        self.assertTrue(current['needsNativeReplay'])
        self.assertFalse(current['currentInputReconciled'])
        self.assertNotEqual(current['epoch'], earlier['epoch'])
        self.assert_empty_stop()
        self.assertIn('replay', self.command_at('bind', current, success=False))
        # A later native input advances the recovery token while remaining
        # quarantined; rejecting stale replay must not obsolete the new token.
        self.submit_prompt('Still paused; new correction.')
        later = self.status()
        self.assertTrue(later['needsNativeReplay'])
        self.assertEqual(later['inputSource'], 'quarantined-native-input')
        self.assertNotEqual(later['epoch'], current['epoch'])
        self.rejected_prompt('Stop; do not write.', recovery_epoch=current['epoch'])
        self.assertEqual(self.status()['epoch'], later['epoch'])
        self.submit_prompt('Still paused; new correction.', recovery_epoch=later['epoch'])
        self.assert_replay(False)
        self.assert_empty_stop()

    def test_large_native_input_replay_preserves_original_text_pause_and_token(self):
        self.bind()
        self.pause()
        receipt = self.receipt_path()
        marker = write_failure_marker(receipt, 'retained-large-input-loss')
        current = self.status()
        prompt = '保留原文，不恢复执行。🧭\n' * 7000
        self.assertGreater(len(prompt.encode('utf-8')), 128 * 1024)
        self.submit_prompt(prompt, recovery_epoch=current['epoch'])
        captured = read_fixture_json(receipt)['nativeInputs'][-1]
        self.assertEqual(captured['prompt'], prompt)
        self.assertEqual(captured['promptSha256'], hashlib.sha256(prompt.encode('utf-8')).hexdigest())
        assert_fields(self, captured, {'source': 'retained-native-replay', 'recoveryEpoch': current['epoch']})
        restored = self.status()
        self.assertFalse(restored['needsNativeReplay'])
        self.assertEqual(restored['mode'], 'paused')
        self.assertFalse(restored['currentInputReconciled'])
        before = receipt.read_bytes()
        self.assertIn('native-replay-conflict', self.rejected_prompt(prompt, recovery_epoch=current['epoch']))
        self.assertEqual(receipt.read_bytes(), before)
        self.assert_empty_stop()

    def test_large_ordinary_input_is_captured_without_expanding_other_command_limits(self):
        prompt = 'Ordinary source material: ' + 'x' * 140000
        self.submit_prompt(prompt)
        current = self.status()
        self.assertFalse(current['needsNativeReplay'])
        receipt = self.receipt_path()
        self.assertEqual(json.loads(receipt.read_text('utf-8'))['nativeInputs'][-1]['prompt'], prompt)
        before = self.state_snapshot()
        self.assertIn('oversize-native-input', self.status(padding=prompt, success=False))
        self.assertIn('oversize-native-input', self.invoke({'hook_event_name': 'Stop', 'padding': prompt},
            hook=True, success=False))
        self.assert_unchanged(before)

    def test_large_raw_utf8_input_remains_exact_through_piped_transport(self):
        prompt = '原文🧭\n' * 30000
        request = {'session_id':'test-session', 'cwd':str(self.work),
                   'hook_event_name':'UserPromptSubmit', 'prompt':prompt}
        raw = json.dumps(request, ensure_ascii=False).encode('utf-8')
        self.assertGreater(len(raw), 128 * 1024)
        process = subprocess.Popen([self.node, str(RUNTIME), '--hook', 'UserPromptSubmit'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=self.environment, cwd=self.work)
        self.addCleanup(lambda: process.kill() if process.poll() is None else None)
        try:
            # Write boundaries can split UTF-8 code points. Node's stream decoder
            # must preserve them regardless of how the pipe coalesces writes.
            for offset in range(0, len(raw), 997):
                process.stdin.write(raw[offset:offset+997])
                process.stdin.flush()
            process.stdin.close()
            process.stdin = None
            _, stderr = process.communicate(timeout=10)
            self.assertEqual(process.returncode, 0, stderr.decode('utf-8'))
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=10)
        receipt = self.read_receipt()
        self.assertEqual(receipt['nativeInputs'][-1]['prompt'], prompt)
        self.assertEqual(receipt['nativeInputs'][-1]['promptSha256'], hashlib.sha256(prompt.encode()).hexdigest())

    def test_named_input_transport_byte_limit_and_other_route_exclusions(self):
        def invoke_raw(request, args, size):
            request = {'session_id':'test-session', 'cwd':str(self.work), **request, 'padding':''}
            request['padding'] = 'x' * (size - len(json.dumps(request).encode()))
            raw = json.dumps(request).encode()
            self.assertEqual(len(raw), size)
            return self.run_node([str(RUNTIME), *args], input_data=raw, encoding=None)

        request = {'hook_event_name':'UserPromptSubmit', 'prompt':'Exact bounded input.'}
        allowed = invoke_raw(request, ['--hook','UserPromptSubmit'], 8 * 1024 * 1024)
        self.assert_exit_ok(allowed)
        receipt = self.receipt_path()
        before = receipt.read_bytes()
        rejected = invoke_raw(request, ['--hook','UserPromptSubmit'], 8 * 1024 * 1024 + 1)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn(b'oversize-native-input', rejected.stderr)
        self.assertEqual(receipt.read_bytes(), before)
        self.assert_replay(True)
        status = invoke_raw({'op':'status'}, [], 128 * 1024)
        self.assert_exit_ok(status)
        for args, payload in (([], {'op':'status'}), (['--hook'], request),
                              (['--hook','UserPromptSubmit','--context-signals'], request)):
            with self.subTest(args=args):
                result = invoke_raw(payload, args, 128 * 1024 + 1)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b'oversize-native-input', result.stderr)

    def test_unidentified_oversize_input_requires_each_workspace_session_to_replay(self):
        self.bind()
        other_work = self.root / 'unrelated-work'
        other_work.mkdir()
        self.event('UserPromptSubmit', cwd=str(other_work), prompt='Unrelated workspace task.')
        self.event('UserPromptSubmit', session_id='second-session', prompt='Separate task.')
        self.rejected_prompt('Stop. ' + 'x' * (8 * 1024 * 1024))
        first = self.status()
        second = self.status(session_id='second-session')
        self.assertTrue(first['needsNativeReplay'])
        self.assertTrue(second['needsNativeReplay'])
        self.assertFalse(self.status(cwd=str(other_work))['needsNativeReplay'])
        self.assert_empty_stop()
        self.submit_prompt('Stop.', recovery_epoch=first['epoch'])
        self.assert_replay(False)
        self.assertEqual(self.status(session_id='second-session')['epoch'], second['epoch'])
        self.assertTrue(self.status(session_id='second-session')['needsNativeReplay'])
        # Ending one session must not clear another session's workspace failure.
        current = self.status()
        self.command_at('retire', current, disposition='user-cancelled',
            reason='The user explicitly stopped this task.')
        self.assertTrue(self.status(session_id='second-session')['needsNativeReplay'])

    def test_missing_receipt_failure_has_a_recovery_token_and_new_interrupt_invalidates_it(self):
        input_path = self.receipt_path()
        input_path.unlink()  # The native receipt was never created in this scenario.
        self.rejected_prompt('Stop. ' + 'x' * (8 * 1024 * 1024))
        before = self.status()
        self.assertTrue(before['needsNativeReplay'])
        self.assertFalse(input_path.exists())
        self.invoke({'hook_event_name': 'Interrupt'}, hook=True, success=False)
        after = self.status()
        self.assertNotEqual(after['epoch'], before['epoch'])
        self.assertFalse(input_path.exists(), 'failure status must not fabricate a native receipt')
        for token in (None, before['epoch']):
            self.rejected_prompt('Old event', recovery_epoch=token)
            self.assertEqual(self.status()['epoch'], after['epoch'])
        self.submit_prompt('The actual current stop input.', recovery_epoch=after['epoch'])
        self.assert_replay(False)
        self.assertTrue(input_path.exists())

    def test_input_failure_during_replay_publication_is_not_acknowledged_by_old_token(self):
        self.bind()
        self.reject_locked_prompt('Earlier uncaptured input.')
        before = self.status()
        request = {'session_id': 'test-session', 'cwd': str(self.work), 'hook_event_name': 'UserPromptSubmit',
                   'prompt': 'Earlier uncaptured input.', 'recovery_epoch': before['epoch']}
        script = r'''
const fs = require('node:fs'), child = require('node:child_process');
const helper = require(process.argv[1]), event = JSON.parse(process.argv[2]);
const rename = fs.renameSync;
let injected = false;
fs.renameSync = function(from, to) {
  if (!injected && String(to).endsWith('.input.json')) {
    injected = true;
    const lost = child.spawnSync(process.execPath, [process.argv[1], '--hook', 'UserPromptSubmit'], {
      cwd: event.cwd, encoding: 'utf8', input: JSON.stringify({...event, recovery_epoch: undefined,
        prompt: 'Newer native input: stop now.'}), timeout: 3000});
    if (lost.status === 0) throw new Error('fixture failed to contend on input publication');
  }
  return rename.call(this, from, to);
};
helper.hook(event);
process.stdout.write(JSON.stringify({injected}));
'''
        result = self.run_node(['-e', script, str(RUNTIME), json.dumps(request)])
        self.assert_exit_ok(result)
        self.assertTrue(json.loads(result.stdout)['injected'])
        after = self.status()
        self.assertTrue(after['needsNativeReplay'])
        self.assertNotEqual(after['epoch'], before['epoch'])
        self.assert_empty_stop()

    def test_unbound_native_input_invalidates_the_known_caller_workspace(self):
        self.bind()
        for missing in ('session_id', 'cwd'):
            with self.subTest(missing=missing):
                event = {'session_id': 'test-session', 'cwd': str(self.work),
                         'hook_event_name': 'UserPromptSubmit', 'prompt': 'Stop.'}
                del event[missing]
                before = self.status()['epoch']
                result = self.run_node([str(RUNTIME), '--hook', 'UserPromptSubmit'],
                    input_data=json.dumps(event))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('unbound-native-input', result.stderr)
                self.assert_replay(True)
                self.assertNotEqual(self.status()['epoch'], before)
                self.assert_empty_stop()

    def test_legacy_stop_never_publishes_or_contends_with_new_input(self):
        self.bind()
        script = r'''
const fs = require('node:fs'), child = require('node:child_process');
const helper = require(process.argv[1]), cwd = process.argv[2], rename = fs.renameSync;
let injected = false;
fs.renameSync = function(from, to) {
  if (!injected && String(to).endsWith('.state.json')) {
    injected = true;
    const lost = child.spawnSync(process.execPath, [process.argv[1], '--hook', 'UserPromptSubmit'], {
      cwd, encoding: 'utf8', input: JSON.stringify({session_id: 'test-session', cwd,
        hook_event_name: 'UserPromptSubmit', prompt: 'Newer native input: stop now.'}), timeout: 3000});
    if (lost.status === 0) throw new Error('fixture failed to contend on Stop publication');
  }
  return rename.call(this, from, to);
};
const output = helper.hook({session_id: 'test-session', cwd, hook_event_name: 'Stop'});
process.stdout.write(JSON.stringify({injected, output}));
'''
        result = self.run_node(['-e', script, str(RUNTIME), str(self.work)])
        self.assert_exit_ok(result)
        self.assertEqual(json.loads(result.stdout), {'injected': False, 'output': {}})
        self.assert_replay(False)
        self.assertTrue(self.status()['currentInputReconciled'])

    def test_unpersistable_input_failure_is_reported_unknown_not_durably_protected(self):
        self.bind()
        lock = self.lock_receipt()
        fault = self.root / 'fail-watermark.cjs'
        fault.write_text('''
const fs = require('node:fs'), rename = fs.renameSync;
fs.renameSync = function(from, to) {
  if (String(to).endsWith('.input-failure.json')) throw Object.assign(new Error('denied'), {code:'EPERM'});
  return rename.call(this, from, to);
};
''', encoding='utf-8')
        try:
            result = self.run_node(['-r', str(fault), str(RUNTIME), '--hook', 'UserPromptSubmit'],
                input_data=json.dumps({'session_id': 'test-session', 'cwd': str(self.work),
                    'hook_event_name': 'UserPromptSubmit', 'prompt': 'Stop.'}))
        finally:
            lock.unlink()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assertIn('freshness is unknown', result.stderr)
        self.assertFalse(list(self.state.glob('*.input-failure.json')))

    def test_legacy_stop_is_noop_for_unchanged_and_changed_observations(self):
        self.bind()
        self.assert_empty_stop(stop_hook_active=False)
        self.assertNotIn("decision", self.event("Stop", stop_hook_active=True))
        (self.work / "summary.json").write_text('{"total":60}', encoding="utf-8")
        self.assert_empty_stop(stop_hook_active=True)
        self.assertNotIn("decision", self.event("Stop", stop_hook_active=True))













    def test_output_meaning_and_next_action_never_dispatch_a_turn(self):
        # Historical environment settings cannot enable automatic execution.
        self.environment['YIYUAN_ACCORD_STOP_MAX_CONTINUATIONS'] = '3'
        self.submit_prompt('Exercise three approved observation attempts.')
        self.bind()
        output = self.work / 'summary.json'
        output.write_text('{"total":50,"note":"pending"}', encoding='utf-8')
        self.assert_empty_stop()
        # A fresh raw fingerprint is still reported; formatting and key order
        # remain distinct from content predicate satisfaction.
        before = self.status()['inspection']['outputs'][0]['current']['sha256']
        output.write_text('{\n "note":"pending", "total":50\n}', encoding='utf-8')
        after = self.status()['inspection']['outputs'][0]['current']['sha256']
        self.assertNotEqual(before, after)
        self.assertNotIn('decision', self.event('Stop', stop_hook_active=True))
        output.write_text('{"total":51,"note":"pending"}', encoding='utf-8')
        self.assert_empty_stop(stop_hook_active=True)
        self.assertNotIn('decision', self.event('Stop', stop_hook_active=True))
        self.bind(nextAction='Use the changed source to correct the remaining total.')
        self.assert_empty_stop(stop_hook_active=True)
        self.assertNotIn('decision', self.event('Stop', stop_hook_active=True))

    def test_output_and_input_safety_floors_refuse_retirement_independently_of_stop(self):
        for contract in ('missing', 'bytes', 'malformed', 'nonfinite', 'input'):
            with self.subTest(contract=contract):
                self.session = 'inspection-floor-' + contract
                self.submit_prompt('Verify the declared output contract: ' + contract)
                output = self.work / 'summary.json'
                output.write_text('{"total":60}', encoding='utf-8')
                (self.work / 'details.csv').write_text('units,60', encoding='utf-8')
                predicate = {'path': 'summary.json', 'json': {'/total': 60}}
                if contract == 'bytes':
                    predicate['sha256'] = hashlib.sha256(b'{"total":60}').hexdigest()
                self.bind(outputs=[predicate, {'path': 'details.csv'}])
                self.assertEqual(self.status()['inspection']['status'], 'verified-local')
                if contract == 'missing':
                    output.unlink()
                elif contract == 'bytes':
                    output.write_text('{ "total":60 }', encoding='utf-8')
                elif contract == 'malformed':
                    output.write_text('{broken', encoding='utf-8')
                elif contract == 'nonfinite':
                    output.write_text('{"total":60,"unrelated":1e400}', encoding='utf-8')
                else:
                    (self.work / 'source.json').write_text('{ "units":60 }', encoding='utf-8')
                current = self.status()
                inspection = current['inspection']
                self.assertEqual(inspection['status'], 'stale-inputs' if contract == 'input' else 'incomplete')
                self.assertEqual(inspection['outputs'][0]['matched'], contract == 'input')
                if contract == 'input':
                    self.assertFalse(inspection['inputs'][0]['unchanged'])
                before = self.state_snapshot()
                self.assertIn('unmet-output-cannot-retire', self.command_at('retire', current, success=False))
                self.assert_unchanged(before)
                self.assert_empty_stop()

    def test_nonfinite_json_output_does_not_match_a_null_predicate(self):
        self.bind(outputs=[{'path': 'summary.json', 'json': {'/total': None}}])
        (self.work / 'summary.json').write_text('{"total":1e400}', encoding='utf-8')
        self.assertFalse(self.status()['inspection']['outputs'][0]['matched'])
        self.assert_empty_stop()

    def test_deep_unrelated_json_keeps_shallow_predicates_without_dispatch(self):
        self.bind()
        output = self.work / 'summary.json'
        deep = '[' * 4000 + '0' + ']' * 4000
        output.write_text('{"total":50,"nested":' + deep + '}', encoding='utf-8')
        self.assertEqual(self.status()['inspection']['status'], 'incomplete')
        self.assert_empty_stop()
        output.write_text('{ "total":50,"nested":' + deep + '}', encoding='utf-8')
        self.assert_empty_stop(stop_hook_active=True)

    def test_pause_does_not_reconcile_an_old_output_contract_with_new_requirements(self):
        self.bind()
        self.write_outputs()
        earlier = self.status()
        self.submit_prompt('Pause; the deliverable now also needs an audit.json file.')
        current = self.status()
        self.command_at('pause', current,
            reason='Pause now; the newly requested output has not been bound or produced.')
        paused = self.status()
        self.assertFalse(paused['currentInputReconciled'])
        self.assert_empty_stop()
        self.assertIn('latest-user-input', self.command_at('retire', paused,
            success=False))
        state = self.read_checkpoint()
        self.assertEqual(state['epoch'], earlier['epoch'])
        self.assertFalse((self.work / 'audit.json').exists())

    def test_predicates_revision_and_reference_boundaries_are_real_checks(self):
        self.bind()
        current = self.status()
        self.assertIn("revision-conflict", self.command("bind", epoch=current["epoch"], expectedRevision=0,
            success=False))
        self.assertIn("reason", self.command_at("bind", current, result="same",
            inputs=[], outputs=[{"path": "different.json"}], nextAction="write", canContinue=True,
            success=False))
        outside = self.command_at("bind", current, result="same",
            inputs=["../outside"], outputs=[{"path": "summary.json"}], nextAction="write", canContinue=True,
            revisionReason="probe", success=False)
        self.assertIn("workspace-relative", outside)
        self.bind(outputs=[{"path": "nested/summary.json", "json": {"/flag": False, "/zero": 0}}],
                  revisionReason="Exercise nested outputs and false-valued predicates.")
        (self.work / "nested").mkdir()
        (self.work / "nested/summary.json").write_text('{"flag":false,"zero":0}', encoding="utf-8")
        self.assertEqual(self.status()["inspection"]["status"], "verified-local")
        (self.work / "nested/summary.json").write_text('{"flag":false}', encoding="utf-8")
        self.assertEqual(self.status()["inspection"]["status"], "incomplete")

    def test_unbound_session_keeps_new_input_until_explicit_retirement_or_end(self):
        self.submit_prompt("A new request arrived.", turn_id="newer")
        current = self.status()
        self.assert_empty_stop(stop_hook_active=False, turn_id="older")
        self.assertEqual(self.status()["epoch"], current["epoch"])
        self.assertEqual(self.event("SessionEnd"), {})
        self.assertEqual(list(self.state.iterdir()), [])

    def test_session_end_preserves_interrupted_unbound_input_until_explicit_retirement(self):
        original = self.read_native_input()['entries']
        self.event('Interrupt')
        interrupted = self.status()
        before = self.state_snapshot()
        self.event('SessionEnd')
        self.assert_unchanged(before)
        self.assertEqual(self.read_native_input()['entries'], original)
        self.assertFalse(self.status()['hostObservationCurrent'])
        self.assertEqual(self.status()['mode'], 'unbound')
        self.resume_session()
        self.assertTrue(self.status()['needsResumeReconciliation'])
        self.event('SessionEnd')
        self.assertEqual(self.read_native_input()['entries'], original)
        self.submit_prompt('The task is cancelled; retain the original files.')
        current = self.status()
        self.assertIn('current-receipt', self.command('retire', epoch=interrupted['epoch'],
            expectedRevision=0, reason='Old cleanup must not discard new input.', success=False))
        self.assertTrue(self.command('retire', epoch=current['epoch'], expectedRevision=0,
            reason='Current explicit cancellation; no unfinished fixture effects remain.')['retired'])
        self.assertEqual(list(self.state.iterdir()), [])
        self.assertEqual({p.name for p in self.work.iterdir()}, {'source.json', 'keep.txt'})

    def test_surviving_caller_can_retire_only_the_current_unbound_input_receipt(self):
        # A native prompt blocked by another Hook can exit without Stop/SessionEnd.
        # Cleanup has its own receipt and must not manufacture outcome acceptance.
        current = self.status()
        request = {"op": "retire", "epoch": current["epoch"], "expectedRevision": 0}
        self.assertIn("reason", self.invoke(request, success=False))
        request["reason"] = "Native process exited before the task was bound."
        self.submit_prompt("A later request must survive old cleanup.")
        self.assertIn("current-receipt", self.invoke(request, success=False))
        self.assertTrue(list(self.state.glob("*.input.json")))
        current = self.status()
        retired = self.invoke({**request, "epoch": current["epoch"]})
        self.assertEqual(retired, {"retired": True, "scope": "unbound-input-receipt-only", "inspection": None})
        self.assertEqual(list(self.state.iterdir()), [])
        self.submit_prompt("Deliver both files.")
        self.bind()
        current = self.status()
        self.assertIn("conflict", self.invoke({**request, "epoch": current["epoch"]}, success=False))
        self.assertEqual(self.status()["inspection"]["status"], "incomplete")
        self.assertEqual({p.name for p in self.work.iterdir()}, {"source.json", "keep.txt"})

    def exited_node_pid(self):
        return int(subprocess.check_output([self.node, '-p', 'process.pid'], timeout=10))

    def test_recovery_keeps_live_locks_and_removes_only_dead_owned_lock(self):
        input_path = self.receipt_path()
        state_lock = receipt_sibling(input_path, '.lock')
        write_fixture_json(state_lock, {'pid': os.getpid()})
        self.assertIn('still-running', self.command('recover-lock', success=False))
        self.assertTrue(state_lock.exists())
        exited_pid = self.exited_node_pid()
        write_fixture_json(state_lock, {'pid': exited_pid})
        self.assertTrue(self.command('recover-lock')['recovered'])
        self.assertFalse(state_lock.exists())
        self.assertEqual(self.status()['mode'], 'unbound')
        input_lock = input_path.with_name(input_path.name + '.lock')
        write_fixture_json(input_lock, {'pid': exited_pid})
        self.assertTrue(self.command('recover-lock', lock='input')['recovered'])
        self.assertTrue(input_path.exists())

    def test_dead_lock_recovery_serializes_recoverers(self):
        receipt = self.receipt_path()
        lock = receipt_sibling(receipt, '.lock')
        exited_pid = self.exited_node_pid()
        write_fixture_json(lock, {'pid': exited_pid})
        script = '''
const fs=require('node:fs'), cp=require('node:child_process'), runtime=require(process.argv[1]);
const request=JSON.parse(process.argv[2]), target=process.argv[3], unlink=fs.unlinkSync;
let child, result, error;
fs.unlinkSync=function(file,...args){
  if(!child && String(file)===target) child=cp.spawnSync(process.execPath,[process.argv[1]],{
    input:JSON.stringify(request),env:process.env,cwd:request.cwd,encoding:'utf8',timeout:3000});
  return unlink.call(this,file,...args);
};
try{result=runtime.operate(request);}catch(e){error=e.message;}
console.log(JSON.stringify({result,error,child:child&&{status:child.status,stderr:child.stderr}}));
'''
        request = {'op': 'recover-lock', 'session_id': 'test-session', 'cwd': str(self.work)}
        run = subprocess.run([self.node, '-e', script, str(RUNTIME), json.dumps(request), str(lock)],
                             env=self.environment, cwd=self.work, capture_output=True, text=True, timeout=10)
        self.assert_exit_ok(run)
        result = json.loads(run.stdout)
        self.assertEqual(result['child']['status'], 1)
        self.assertIn('EEXIST', result['child']['stderr'])
        self.assertTrue(result['result']['recovered'])
        self.assertFalse(lock.exists())
        self.assertFalse(Path(str(lock) + '.recovery').exists())
        self.assertEqual(self.status()['mode'], 'unbound')

    def test_recovery_guard_is_not_automatically_reclaimed(self):
        receipt = self.receipt_path()
        lock = receipt_sibling(receipt, '.lock')
        exited_pid = self.exited_node_pid()
        write_fixture_json(lock, {'pid': exited_pid})
        guard = Path(str(lock) + '.recovery')
        for owner in [os.getpid(), exited_pid]:
            write_fixture_json(guard, {'pid': owner})
            before = self.state_snapshot()
            for kind in ['state', 'input']:
                self.assertIn('EEXIST', self.command('recover-lock', lock=kind, success=False))
                self.assert_unchanged(before)

    def test_both_dead_locks_can_be_recovered_without_lock_order_cycle(self):
        receipt = self.receipt_path()
        state_lock = receipt_sibling(receipt, '.lock')
        input_lock = Path(str(receipt) + '.lock')
        exited_pid = self.exited_node_pid()
        for lock in [state_lock, input_lock]:
            write_fixture_json(lock, {'pid': exited_pid})
        self.assertTrue(self.command('recover-lock', lock='state')['recovered'])
        self.assertTrue(input_lock.exists())
        self.assertTrue(self.command('recover-lock', lock='input')['recovered'])
        self.assert_replay(True)
        self.assertFalse(Path(str(state_lock) + '.recovery').exists())

    def test_cancellation_preserves_inputs_and_unfinished_state_survives_session_end(self):
        self.bind()
        self.event('SessionEnd')
        self.assertEqual(self.status()['inspection']['status'], 'incomplete')
        self.submit_prompt('Cancel this task and keep my files.')
        current = self.status()
        request = {'op': 'retire', **expected_version_fields(current),
                   'disposition': 'user-cancelled'}
        self.assertIn('reason', self.invoke(request, success=False))
        self.assertTrue(self.invoke({**request, 'reason': 'The user explicitly cancelled.'})['retired'])
        self.assertEqual(list(self.state.iterdir()), [])
        self.assertEqual({p.name for p in self.work.iterdir()}, {'source.json', 'keep.txt'})

    def test_input_arriving_during_retirement_cannot_be_deleted_by_old_result(self):
        self.bind()
        self.write_outputs()
        current = self.status()
        # Deliver a native input at the file-read boundary, after retirement has
        # read its old receipt but before publishing its deletion. No sleep race.
        script = '''
const fs = require('node:fs');
const runtime = require(process.argv[1]);
const request = JSON.parse(process.argv[2]);
const original = fs.readFileSync;
let delivered = false;
fs.readFileSync = function(file, ...args) {
  if (!delivered && String(file).endsWith('source.json')) {
    delivered = true;
    runtime.hook({session_id: request.session_id, cwd: request.cwd,
      hook_event_name: 'UserPromptSubmit', prompt: 'New requirement: keep working.'});
  }
  return original.call(this, file, ...args);
};
try { runtime.operate(request); process.exitCode = 2; }
catch (error) { process.stdout.write(error.message); }
'''
        request = {'op': 'retire', 'session_id': 'test-session', 'cwd': str(self.work),
                   **expected_version_fields(current)}
        result = subprocess.run([self.node, '-e', script, str(RUNTIME), json.dumps(request)],
                                env=self.environment, capture_output=True, text=True, encoding='utf-8', timeout=10)
        self.assert_exit_ok(result)
        self.assertIn('latest-user-input', result.stdout)
        self.assertNotEqual(self.status()['epoch'], current['epoch'])
        self.assertEqual(self.status()['revision'], current['revision'])
        self.assert_empty_stop()

    def check_retirement_deletion_failure(self, suffix, *, injected_input=True, session_end=False):
        current = self.status()
        before = {p.name: p.read_bytes() for p in self.state.iterdir() if p.name.endswith(('.state.json', '.input.json'))}
        script = '''
const fs = require('node:fs'), cp = require('node:child_process');
const runtime = require(process.argv[1]), request = JSON.parse(process.argv[2]);
const suffix = process.argv[3], inject = process.argv[4] === 'true';
const unlink = fs.unlinkSync;
let intercepted = false, deletedMembers = 0, holdsReceiptLock = false, child = null;
fs.unlinkSync = function(file, ...args) {
  const member = String(file).endsWith('.state.json') || String(file).endsWith('.input.json');
  if (!intercepted && member && (inject ? String(file).endsWith(suffix) : deletedMembers === 1)) {
    intercepted = true;
    if (!inject) throw Object.assign(new Error('test-delete-denied'), {code: 'EACCES'});
    const receiptLock = String(file).slice(0, -suffix.length) + '.input.json.lock';
    holdsReceiptLock = JSON.parse(fs.readFileSync(receiptLock, 'utf8')).pid === process.pid;
    child = cp.spawnSync(process.execPath, [process.argv[1], '--hook', 'UserPromptSubmit'], {
      env: process.env, cwd: request.cwd, encoding: 'utf8', timeout: 10000,
      input: JSON.stringify({session_id: request.session_id, cwd: request.cwd,
        hook_event_name: 'UserPromptSubmit', prompt: 'New input during checkpoint deletion.'})});
  }
  const result = unlink.call(this, file, ...args);
  if (member) deletedMembers++;
  return result;
};
let result, error;
try { result = request.hook_event_name ? runtime.hook(request) : runtime.operate(request); }
catch (e) { error = e.message; }
process.stdout.write(JSON.stringify({intercepted, deletedMembers, holdsReceiptLock, result, error,
  child: child && {status: child.status, error: child.error?.code, signal: child.signal, stderr: child.stderr}}));
'''
        request = {'op': 'retire', 'session_id': 'test-session', 'cwd': str(self.work),
                   **expected_version_fields(current), 'reason': 'Owned test exit.'}
        if session_end:
            request = {'hook_event_name': 'SessionEnd', 'session_id': 'test-session', 'cwd': str(self.work)}
        result = subprocess.run([self.node, '-e', script, str(RUNTIME), json.dumps(request), suffix,
                                 str(injected_input).lower()], env=self.environment, capture_output=True,
                                text=True, encoding='utf8', timeout=30)
        self.assert_exit_ok(result)
        report = json.loads(result.stdout)
        self.assertTrue(report['intercepted'])
        if injected_input:
            self.assertTrue(report['holdsReceiptLock'])
            self.assertEqual(report['child']['status'], 1, report['child'])
            self.assertIsNone(report['child'].get('error'), report['child'])
            self.assertIsNone(report['child']['signal'], report['child'])
            self.assertIn('EEXIST', report['child']['stderr'])
        else:
            self.assertEqual(report['deletedMembers'], 1)
        self.assertNotIn('result', report)
        self.assertIn('latest-user-input' if injected_input else 'test-delete-denied', report['error'])
        self.assertEqual({p.name: p.read_bytes() for p in self.state.iterdir()
                          if p.name.endswith(('.state.json', '.input.json'))}, before)
        after = self.status()
        assert_fields(self, after, {'revision': current['revision'], 'needsNativeReplay': injected_input})
        return after

    def test_failed_input_during_bound_deletion_preserves_recovery_context(self):
        self.bind()
        self.write_outputs()
        for suffix in ('.state.json', '.input.json'):
            with self.subTest(suffix=suffix):
                after = self.check_retirement_deletion_failure(suffix)
                self.assertIsNotNone(after['inspection'])
                self.submit_prompt('New input during checkpoint deletion.', recovery_epoch=after['epoch'])
                self.bind()
        current = self.status()
        self.assertTrue(self.command_at('retire', current)['retired'])

    def test_failed_input_during_unbound_deletion_preserves_receipt(self):
        after = self.check_retirement_deletion_failure('.input.json')
        self.assertEqual(after['mode'], 'unbound')

    def test_session_end_preserves_receipt_and_watermark_during_deletion(self):
        after = self.check_retirement_deletion_failure('.input.json', session_end=True)
        self.assertEqual(after['mode'], 'unbound')

    def test_partial_checkpoint_deletion_restores_prior_files(self):
        self.bind()
        self.write_outputs()
        self.check_retirement_deletion_failure('.input.json', injected_input=False)

    def test_retirement_rejects_mixed_output_bytes_and_mid_inspection_source_change(self):
        # Deterministic file-read boundaries exercise actual predicate evaluation,
        # not timing sleeps. No single output satisfies the mixed predicates.
        script = '''
const fs = require('node:fs');
const path = require('node:path');
const runtime = require(process.argv[1]);
const request = JSON.parse(process.argv[2]);
const mode = process.argv[3], original = fs.readFileSync;
let changed = false;
fs.readFileSync = function(file, ...args) {
  const bytes = original.call(this, file, ...args);
  if (!changed && String(file).endsWith('summary.json')) {
    changed = true;
    fs.writeFileSync(path.join(request.cwd, mode === 'output' ? 'summary.json' : 'source.json'),
      mode === 'output' ? '{"total":70}' : '{"units":70}');
  }
  return bytes;
};
try { runtime.operate(request); process.exitCode = 2; }
catch (error) { process.stdout.write(error.message); }
'''
        for mode in ('output', 'input'):
            with self.subTest(mode=mode):
                self.submit_prompt('Check this independent file-change case.')
                (self.work / 'source.json').write_bytes(b'{"units":60}')
                self.write_outputs()
                outputs = [{'path': 'summary.json', 'json': {'/total': 60}}]
                if mode == 'output':
                    outputs[0].update(sha256=hashlib.sha256((self.work / 'summary.json').read_bytes()).hexdigest(),
                                      json={'/total': 70})
                self.bind(outputs=outputs, revisionReason='Exercise the specified file-change boundary.')
                current = self.status()
                request = {'op': 'retire', 'session_id': 'test-session', 'cwd': str(self.work),
                           **expected_version_fields(current)}
                result = subprocess.run([self.node, '-e', script, str(RUNTIME), json.dumps(request), mode],
                    env=self.environment, capture_output=True, text=True, encoding='utf-8', timeout=10)
                self.assert_exit_ok(result)
                self.assertIn('unmet-output', result.stdout)
                self.assertTrue(list(self.state.glob('*.state.json')))
                self.assertTrue(list(self.state.glob('*.input.json')))

    def test_input_lock_recovery_requires_native_replay_before_old_task_can_continue(self):
        self.bind()
        before = self.status()
        input_path = self.receipt_path()
        exited_pid = self.exited_node_pid()
        write_fixture_json(Path(str(input_path) + '.lock'), {'pid': exited_pid})
        self.assertIn('EEXIST', self.rejected_prompt('Pause this task.'))
        self.assertTrue(self.command('recover-lock', lock='input')['recovered'])
        current = self.status()
        self.assertNotEqual(current['epoch'], before['epoch'])
        self.assertFalse(current['currentInputReconciled'])
        self.assert_empty_stop()
        self.assertIn('native-replay', self.command_at('bind', current, success=False))
        self.command_at('pause', current,
            reason='Hold while the surviving caller reconciles the actual native event.')
        current = self.status()
        self.assertFalse(current['currentInputReconciled'])
        self.assertIn('native-replay', self.command_at('retire', current, success=False))
        # The surviving caller replays the observed native event, without asking
        # the user to repeat it or treating the old checkpoint as fresh authority.
        self.submit_prompt('Pause this task.', recovery_epoch=current['epoch'])
        current = self.status()
        self.command_at('pause', current,
            reason='Reconciled the actual native pause input after receipt failure.')
        self.assert_empty_stop()
        self.assertFalse((self.work / 'summary.json').exists())

    def test_initial_input_recovery_does_not_fabricate_or_overwrite_native_input(self):
        input_path = self.receipt_path()
        input_path.unlink()  # The first receipt was never published before its owner died.
        exited_pid = self.exited_node_pid()
        write_fixture_json(Path(str(input_path) + '.lock'), {'pid': exited_pid})
        self.assertTrue(self.command('recover-lock', lock='input')['needsNativeReplay'])
        self.assertFalse(input_path.exists())
        missing = self.status()
        self.assertTrue(missing['needsNativeReplay'])
        self.assertEqual(missing['inputSource'], 'missing-stored-input-receipt')
        self.assert_empty_stop()
        self.submit_prompt('Replay the observed native input.', recovery_epoch=missing['epoch'])
        self.submit_prompt('A newer actual native input.')
        current = self.status()
        for expected in (None, current['epoch']):
            self.assertIn('replay-conflict', self.rejected_prompt(
                'Old replay must not replace the newer input.', recovery_epoch=expected))
        self.assertEqual(self.status()['epoch'], current['epoch'])

    def test_failed_native_receipt_publication_cannot_leave_an_old_task_usable(self):
        self.bind()
        fault = self.root / 'fail-publish.cjs'
        fault.write_text('''
const fs = require('node:fs'), rename = fs.renameSync;
fs.renameSync = function(from, to) {
  if (String(to).endsWith('.input.json')) throw Object.assign(new Error('publish denied'), {code: 'EPERM'});
  return rename.call(this, from, to);
};
''', encoding='utf-8')
        event = {'session_id': 'test-session', 'cwd': str(self.work),
                 'hook_event_name': 'UserPromptSubmit', 'prompt': 'Cancel the old task.'}
        result = subprocess.run([self.node, '-r', str(fault), str(RUNTIME), '--hook'],
            input=json.dumps(event), env=self.environment, capture_output=True, text=True,
            encoding='utf-8', timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assertIn('EPERM', result.stderr)
        self.assertTrue(list(self.state.glob('*.input.json.lock')))
        self.assert_status_error('recovery-read-busy')
        self.assert_empty_stop()
        self.command('recover-lock', lock='input')
        current = self.status()
        self.assertTrue(current['needsNativeReplay'])
        self.assertFalse(current['currentInputReconciled'])
        self.assert_empty_stop()
        self.submit_prompt(event['prompt'], recovery_epoch=current['epoch'])
        current = self.status()
        self.command_at('retire', current, disposition='user-cancelled',
            reason='Replayed the actual native cancellation.')
        self.assertEqual(len(list(self.state.glob('*.input-failure.json'))), 1)
        self.assertEqual(len(list(self.state.glob('*.retired-input-ack.json'))), 1)
        self.assertEqual(len(list(self.state.iterdir())), 2,
                         'retain the failure watermark and text-free session acknowledgment')
        self.assertFalse((self.work / 'summary.json').exists())



    def seed_retirement_failure(self):
        receipt = self.receipt_path()
        marker = receipt_sibling(receipt, '.input-failure.json')
        marker.write_text('{"schema":1,"generation":"old"}', encoding='utf-8')
        self.submit_prompt('recover', recovery_epoch=self.status()['epoch'])
        return receipt, marker, self.status()

    def test_retired_ack_is_private_per_session_and_invalidated_by_new_failure(self):
        marker = self.workspace_failure_marker()
        write_fixture_json(marker, {'schema': 1, 'generation': 'old-loss'})
        old = self.status()
        self.submit_prompt('Private old content', recovery_epoch=old['epoch'])
        current = self.status()
        self.command('retire', epoch=current['epoch'], expectedRevision=0, reason='Synthetic completed input')
        ack = next(self.state.glob('*.retired-input-ack.json'))
        self.assertEqual(json.loads(ack.read_text()), {'schema': 1, 'failures': {'workspace': 'old-loss'}})
        self.assertNotIn('Private old content', ack.read_text())
        self.submit_prompt('Fresh input')
        current = self.status()
        self.assertFalse(current['needsNativeReplay'])
        self.assertEqual(current['inputSource'], 'native-input-event')
        self.assertFalse(ack.exists())
        other = self.status(session_id='other')
        self.assertTrue(other['needsNativeReplay'])

    def test_retired_ack_does_not_mask_new_failure_before_next_input(self):
        receipt, marker, current = self.seed_retirement_failure()
        self.command('retire', epoch=current['epoch'], expectedRevision=0, reason='fixture')
        write_fixture_json(marker, {'schema': 1, 'generation': 'new'})
        self.submit_prompt('later genuine input')
        self.assertEqual(self.status()['inputSource'], 'quarantined-native-input')
        self.assert_replay(True)

    def test_invalid_retired_ack_fails_closed(self):
        receipt = self.receipt_path()
        marker = receipt_sibling(receipt, '.input-failure.json')
        receipt.unlink()
        write_fixture_json(marker, {'schema': 1, 'generation': 'actual-loss'})
        ack = receipt_sibling(receipt, '.retired-input-ack.json')
        write_fixture_json(ack, {'schema': 1, 'failures': {'workspace': 5}})
        self.assert_status_error('invalid-retired-input-ack')
        ack.unlink()
        self.assert_replay(True)


    def test_failure_arriving_during_fresh_capture_is_not_acknowledged(self):
        receipt, marker, current = self.seed_retirement_failure()
        self.command('retire', epoch=current['epoch'], expectedRevision=0, reason='fixture')
        self.write_preload('capture-race.cjs',
            """
const fs=require('fs'), read=fs.readFileSync; let changed=false;
fs.readFileSync=function(file,...args) {
 const value=read.call(this,file,...args);
 if (!changed && String(file).endsWith('.retired-input-ack.json')) {
  changed=true; fs.writeFileSync(process.env.TEST_MARKER, '{"schema":1,"generation":"new"}');
 } return value;
};
""")
        self.environment['TEST_MARKER'] = str(marker)
        self.submit_prompt('fresh')
        del self.preload
        self.assert_replay(True)

    def test_retirement_ack_write_failure_restores_receipt(self):
        receipt, marker, current = self.seed_retirement_failure()
        before = receipt.read_bytes()
        self.write_preload('ack-failure.cjs',
            """
const fs=require('fs'), rename=fs.renameSync;
fs.renameSync=function(a,b) {
 if (String(b).endsWith('.retired-input-ack.json')) throw Error('injected-ack-failure');
 return rename.apply(this,arguments);
};
""")
        self.assertIn('injected-ack-failure', self.command('retire', epoch=current['epoch'],
            expectedRevision=0, reason='fixture', success=False))
        del self.preload
        self.assertEqual(receipt.read_bytes(), before)
        self.assertFalse(list(self.state.glob('*.retired-input-ack.json')))
        self.assert_replay(False)


    def retirement_fault_fixture(self, mode):
        receipt, marker, current = self.seed_retirement_failure()
        ack = receipt_sibling(receipt, '.retired-input-ack.json')
        self.write_preload('retire-fault.cjs',
            """
const fs = require('fs'), rename = fs.renameSync, read = fs.readFileSync, unlink = fs.unlinkSync; let wrote = false, failed = false;
fs.unlinkSync = function(file) {
  if (wrote && process.env.FAIL_ACK === '1' && String(file).endsWith('.retired-input-ack.json')) throw new Error('ack-unlink-failure');
  return unlink.apply(this, arguments);
};
fs.renameSync = function(a,b) {
  if (wrote && process.env.FAIL_RESTORE === '1' && String(b).endsWith('.input.json')) throw new Error('restore-failure');
  if ((wrote && process.env.FAIL_MARKER === '1' || process.env.FAIL_RECOVERY === '1') && String(b).endsWith('.input-failure.json')) throw new Error('marker-failure');
  const result = rename.apply(this, arguments);
  if (String(b).endsWith('.retired-input-ack.json')) wrote = true; return result;
};
fs.readFileSync = function(file, ...args) {
  if (wrote && !failed && String(file).endsWith('.input-failure.json')) {
    failed = true; throw new Error('post-ack-read-failure');
  }
  return read.call(this, file, ...args);
};
""")
        self.environment.update(FAIL_RESTORE='1' if mode else '0', FAIL_MARKER='1' if mode >= 2 else '0',
                                FAIL_ACK='1' if mode == 3 else '0', FAIL_RECOVERY='0')
        return receipt, marker, ack, current

    def failed_retire(self, current):
        return self.command('retire', epoch=current['epoch'], expectedRevision=0, reason='fixture', success=False)

    def test_failed_retire_after_ack_restores_original_ack_and_receipt(self):
        receipt, marker, ack, current = self.retirement_fault_fixture(0)
        before = receipt.read_bytes()
        for prior in (None, b'{ "schema": 1, "failures": {"session": "previous"} }'):
            if prior is not None: ack.write_bytes(prior)
            self.assertIn('post-ack-read-failure', self.failed_retire(current))
            self.assertEqual(receipt.read_bytes(), before)
            self.assertEqual(ack.read_bytes() if ack.exists() else None, prior)
        del self.preload
        self.assert_replay(False)
        receipt.unlink()
        self.assert_replay(True)

    def test_failed_retire_restore_failure_publishes_loss(self):
        receipt, marker, ack, current = self.retirement_fault_fixture(1)
        self.assertIn('post-ack-read-failure', self.failed_retire(current))
        del self.preload
        self.assertFalse(receipt.exists())
        self.assertFalse(ack.exists())
        self.assertNotEqual(json.loads(marker.read_text())['generation'], 'old')
        self.assert_replay(True)

    def test_failed_compensation_and_marker_publication_retains_input_lock(self):
        for mode in (2, 3):
            with self.subTest(mode=mode):
                if mode == 3:
                    self.tearDown()
                    self.doCleanups()
                    self.setUp()
                receipt, marker, ack, current = self.retirement_fault_fixture(mode)
                self.assertIn('compensation-failed-input-lock-retained', self.failed_retire(current))
                self.assertEqual(ack.exists(), mode == 3)
                self.assertFalse(receipt.exists())
                self.assertTrue(list(self.state.glob('*.input.json.lock')))
                del self.preload
                self.assert_status_error('recovery-read-busy')
                if mode == 3:
                    self.preload = self.root / 'retire-fault.cjs'
                    self.environment['FAIL_RECOVERY'] = '1'
                    self.assertIn('marker-failure', self.command('recover-lock', lock='input', success=False))
                    self.assertTrue(list(self.state.glob('*.input.json.lock')))
                    del self.preload
                    self.environment['FAIL_RECOVERY'] = '0'
                self.assertTrue(self.command('recover-lock', lock='input')['needsNativeReplay'])
                self.submit_prompt('new current input')
                status = self.status()
                self.assertTrue(status['needsNativeReplay'])
                self.assertEqual(status['inputSource'], 'quarantined-native-input')
                self.submit_prompt('new current input', recovery_epoch=status['epoch'])
                self.assert_replay(False)


class WorkspaceGuidanceFixture(NativeStateMcpFixture):
    def guidance_pair(self, turn, metadata=None):
        text = 'Retain the sources.'
        instructions = (f'# AGENTS.md instructions for {self.work}\n\n<INSTRUCTIONS>\n'
            'These AGENTS.md instructions replace all previously provided AGENTS.md instructions.\n\n'
            f'{text}\n</INSTRUCTIONS>')
        host = self.context_message(turn, instructions, 'agents_md.instructions', {'provenance': {'type': 'agents_md'}}, 'user')
        if metadata is None:
            metadata = dict(client_authored=False, history_sequence=1, sampled_through_sequence=1)
        return [dict(host, ordinal=43, metadata=metadata),
                {'ordinal': 44, 'type': 'world_state', 'payload': {'full': False, 'state': {'agents_md': {'text': text}}}}]


class ApprovalPrefixDirectoryNativeTests(WorkspaceGuidanceFixture, unittest.TestCase):
    def test_bind_reports_new_controls_once_without_exposing_their_contents(self):
        _, initial, contract = self.app_message_contract(unresolved=['Check the original effect'])
        epoch = initial['epoch']
        self.assert_pause_applied(epoch, 1, reason='Wait')
        self.append_timed_rows([self.approved_prefix_directory(), *self.guidance_pair(self.turn_metadata['turn_id'])])
        prefix, workspace = self.input_evidence()['controls']
        reply = self.assert_bound(epoch, 2, **contract)['value']['observation']
        self.assertEqual(reply['mode'], 'paused')
        self.assertEqual(self.read_checkpoint()['unresolved'], contract['unresolved'])
        notice = reply['reviewAffectedWork']
        for control in (prefix, workspace):
            for key in ('sourceRef', 'recordSha256'):
                self.assertIn(control[key], notice)
        for key in ('messageSourceRef', 'messageSha256'):
            self.assertIn(workspace[key], notice)
        for private in ('example-command', 'Retain the sources.'):
            self.assertNotIn(private, notice)
        self.assertNotIn('reviewAffectedWork', self.assert_bound(epoch, 3, **contract)['value']['observation'])

    def approved_prefix_directory(self):
        return {'ordinal': 42, 'type': 'world_state', 'payload': {'full': False, 'state': {
            'permissions': {'approved_command_prefixes': [['example-command', 'read']]}}}}

    def timed_input(self):
        self.setUp()
        self.native_context()
        transcript, rows = self.read_current_rollout()
        context_at = datetime.fromisoformat(rows[1]['timestamp'])
        rows[2]['timestamp'] = (context_at + timedelta(milliseconds=2)).isoformat()
        self.write_rollout(transcript, rows)
        return transcript, rows, context_at

    def test_approved_prefix_directory_checks_later_hook_input_time(self):
        for offset, captured in ((-1, True), (0, True), (1, True), (None, True),
                                 (-1, False), (0, False), (1, False), (None, False)):
            with self.subTest(later_input_milliseconds=offset, captured_by_hook=captured):
                transcript, rows, context_at = self.timed_input()
                directory_at = context_at + timedelta(milliseconds=4)
                delta = {**self.approved_prefix_directory(), 'timestamp': directory_at.isoformat()}
                prompt = 'Review the updated source in this same turn.'
                stamp = None if offset is None else (directory_at + timedelta(milliseconds=offset)).isoformat()
                self.append_timed_rows([delta, dict(rollout_text_message(prompt), timestamp=stamp)])
                if captured:
                    self.submit_native_prompt(prompt, transcript, self.turn_metadata)
                evidence = self.input_evidence()
                if offset is None or offset < 0:
                    self.assert_unknown(evidence, 'native-input-control-unrecognized')
                else:
                    self.assertEqual(evidence['state'], 'observed', evidence)
                    if captured:
                        self.assertTrue(evidence['latestNativeInputsComplete'], evidence)
                    self.assertEqual(len(evidence['records']), 2)
                    self.assertEqual(evidence['records'][-1]['captured'], captured)

    def test_approved_prefix_directory_keeps_same_turn_input_and_pause(self):
        self.native_context(v2=True)
        initial = self.native_input_preview()
        epoch = initial['epoch']
        self.assert_bound_and_paused(epoch, output_contract('Preserve the task', 'Wait for the user'),
            reason='User pause')
        transcript = self.append_timed_rows([self.approved_prefix_directory()])
        raw = transcript.read_bytes().splitlines()[-1]
        before = self.files()
        preview = self.native_input_preview()
        evidence = preview['nativeInputEvidence']
        self.assertEqual(evidence['state'], 'observed', evidence)
        self.assertTrue(evidence['latestNativeInputsComplete'])
        self.assertTrue(evidence['latestInputReconciled'])
        self.assertEqual(evidence['records'], initial['nativeInputEvidence']['records'])
        self.assertEqual(evidence['pendingInputs'], [])
        control, = evidence['controls']
        self.assertEqual(control['section'], 'permissions')
        self.assertEqual(control['controlDisposition'], 'host-approved-prefix-directory-requires-review')
        self.assertEqual(control['recordSha256'], hashlib.sha256(raw).hexdigest())
        self.assertNotIn('example-command', json.dumps(evidence))
        params = {**self.params, 'arguments': {'cwd': str(self.work), 'includeContext': True}}
        context = self.inspect(params)['value']['context']
        self.assertEqual(context['state'], 'observed', context)
        self.assertEqual(context['lastResponseTokens'], 4000)
        stale = self.reconcile_input(epoch, 2, initial['nativeInputEvidence']['cursor'])
        self.assertEqual(stale['value']['reason'], 'native-input-evidence-changed', stale)
        self.assertEqual(self.files(), before)

        meta = self.turn_metadata
        prompt = 'Keep the pause while reviewing the source.'
        self.append_timed_rows([rollout_text_message(prompt)])
        self.submit_native_prompt(prompt, transcript, meta)
        resumed = self.native_input_preview()
        self.assertNotEqual(resumed['epoch'], epoch)
        self.assertEqual((resumed['revision'], resumed['mode']), (2, 'paused'))
        self.assertTrue(resumed['nativeInputEvidence']['latestNativeInputsComplete'])
        self.assertEqual(len(resumed['nativeInputEvidence']['records']), 2)

        old_turn = meta['turn_id']
        meta['turn_id'] = 'ordinary-new-turn'
        prompt = 'Review the same task in a new turn.'
        message = rollout_text_message(prompt)
        self.append_timed_rows([
            rollout_event('task_complete',
                turn_id=old_turn, root_turn_id=old_turn, error=None),
            self.turn_context_record('missed', meta['model']),
            message,
            self.turn_context_record(meta['turn_id'], meta['model']),
            message,
        ])
        self.submit_native_prompt(prompt, transcript, meta)
        new_turn = self.native_input_preview()
        evidence = new_turn['nativeInputEvidence']
        self.assertFalse(evidence['latestNativeInputsComplete'], evidence)
        assert_fields(self, evidence, {'currentTurnId': meta['turn_id'], 'controls': [control]})
        missed, = evidence['pendingInputs']
        self.assertEqual(missed['turnId'], 'missed')
        self.assertEqual((new_turn['revision'], new_turn['mode']), (2, 'paused'))

    def test_refresh_checks_later_input_before_app_continuation(self):
        _, initial, contract = self.app_message_contract()
        self.assert_pause_applied(initial['epoch'], 1, reason='Wait')
        turn = self.turn_metadata['turn_id']
        transcript = self.append_timed_rows(self.guidance_pair(turn))
        rows = self.read_rollout(transcript)
        at = rows[-1]['timestamp']
        prompt = 'Keep the pause.'
        self.submit_native_prompt(prompt, transcript, self.turn_metadata)
        epoch = self.read_receipt()['epoch']
        before = self.state_snapshot()

        def message(source=turn, origin='user', *, identity=None, **change):
            item = self.native_message(source, prompt, 'user.text', {'provenance': {'type': origin}})
            if identity:
                item['payload']['internal_chat_message_metadata_passthrough'].update(identity)
            return {**item, 'ordinal': 45, 'timestamp': at, **change}

        early = (datetime.fromisoformat(at) - timedelta(milliseconds=1)).isoformat()
        close = dict(rollout_event('task_complete', turn_id=turn, root_turn_id=turn), timestamp=at)
        before_pair = dict(self.approved_prefix_directory(), ordinal=45, timestamp=at)
        for pair in ([before_pair, *rows[-2:]], [rows[-2]], [rows[-2], dict(rows[-1], ordinal=48)]):
            self.write_rollout(transcript, [*rows[:-2], *pair, message()])
            self.assertTrue(self.bind_checkpoint(epoch, 2, **contract)['isError'])
            self.assert_unchanged(before)
        for tail in ([message('other')], [message(timestamp=early)], [message(timestamp=None)],
                     [message(identity={'thread_id': 'foreign'})], [message(identity={'root_turn_id': 'other'})],
                     [message(origin='agents_md')], [message(ordinal=44)], [close, message()],
                     [message(), dict(close, ordinal=44)], [*self.guidance_pair(turn), message()],
                     [dict(self.approved_prefix_directory(), ordinal=46), message()],
                     [message(timestamp=(datetime.fromisoformat(at) + timedelta(seconds=1)).isoformat()), close]):
            with self.subTest(tail=tail):
                self.write_rollout(transcript, rows + tail)
                self.assertTrue(self.bind_checkpoint(epoch, 2, **contract)['isError'])
                self.assert_unchanged(before)
        parts = rollout_text_message(prompt)
        parts['payload'].update(content=[input_text('Keep '), input_text('the pause.')],
            internal_chat_message_metadata_passthrough={'turn_id': turn, 'content_item_kinds': ['user.text'] * 2})
        self.write_rollout(transcript, [*rows, dict(parts, ordinal=45, timestamp=at)])
        self.assertTrue(self.input_evidence()['records'][-1]['hookMatched'])
        self.write_rollout(transcript, [*rows, message()])
        evidence = self.input_evidence()
        self.assertTrue(evidence['latestNativeInputsComplete'])
        self.assertTrue(evidence['records'][-1]['hookMatched'])
        self.assertFalse(evidence['sourceReleaseAllowed'])
        self.append_app_message_edge('message-turn')
        self.assert_bound(epoch, 2, **contract)
        self.assertEqual(self.read_checkpoint()['mode'], 'paused')

    def test_approved_prefix_directory_preserves_capacity_and_goal_association(self):
        def updates():
            return [self.approved_prefix_directory(), *self.guidance_pair(self.turn_metadata['turn_id'])]

        def add_updates(edge):
            edge[:0] = updates()

        _, initial, contract = self.app_message_contract()
        receipt = self.receipt_path()
        original_input = receipt.read_bytes()
        self.append_timed_rows(updates())
        self.automatic_capacity_retry()
        self.append_context_usage(4500)
        self.assertTrue(self.input_evidence()['latestNativeInputsComplete'])
        self.assert_bound(initial['epoch'], 1, **contract)
        self.assertEqual(receipt.read_bytes(), original_input)

        self.setUp()
        self.goal_auto_source(add_updates, paused=True)
        preview = self.goal_preview()
        self.assertEqual(preview['nativeInputEvidence']['state'], 'observed')
        reconciled = self.goal_reconcile(preview)
        self.assertFalse(reconciled['isError'], reconciled)
        current = self.goal_preview()
        self.assertEqual((current['mode'], current['revision']), ('paused', 2))
        self.assertTrue(current['nativeInputEvidence']['latestNativeInputsComplete'])
        self.append_timed_rows([self.approved_prefix_directory()])
        current = self.goal_preview()
        evidence = current['nativeInputEvidence']
        self.assert_unknown(evidence, 'native-input-control-unrecognized')

    def test_approved_prefix_directory_rejects_unproved_controls(self):
        def assert_rejected():
            self.assert_unknown(self.input_evidence(), 'native-input-control-unrecognized')

        def reject(state, **alter):
            self.setUp()
            self.native_context()
            self.append_timed_rows([{'ordinal': 42, 'type': 'world_state',
                'payload': {'full': False, 'state': state}, **alter}])
            assert_rejected()

        prefixes = {'approved_command_prefixes': [['example-command']]}
        invalid = ([], [['example-command'], []], [['']], [['example-command', 42]], ['example-command'])
        for state in (
            {'permissions': {**prefixes, 'instructions': 'A different permission rule'}},
            {'permissions': {**prefixes, 'approval_policy': 'never'}},
            {'permissions': prefixes, 'tools': {}},
            *({'permissions': {'approved_command_prefixes': rows}} for rows in invalid),
        ):
            with self.subTest(state=state):
                reject(state)

        for alter in (
            {'timestamp': '2000-01-01T00:00:00Z'}, {'timestamp': 9999},
            {'timestamp': ['2099-01-01T00:00:00Z']}, {'timestamp': '9999'},
            {'timestamp': '2099-02-30T00:00:00Z'}, {'ordinal': '42'}, {'metadata': {'client_authored': True}},
        ):
            with self.subTest(alter=alter):
                reject({'permissions': prefixes}, **alter)

        transcript, rows, context_at = self.timed_input()
        delta = self.approved_prefix_directory()
        delta['timestamp'] = (context_at + timedelta(milliseconds=1)).isoformat()
        self.append_timed_rows([delta])
        assert_rejected()

        self.write_rollout(transcript, rows)
        delta['timestamp'] = (context_at + timedelta(milliseconds=3)).isoformat()
        turn = rows[1]['payload']['turn_id']
        self.append_timed_rows([delta, {
            'type': 'event_msg', 'timestamp': rows[2]['timestamp'], 'payload': {
                'type': 'task_complete', 'turn_id': turn, 'root_turn_id': turn, 'error': None}}])
        assert_rejected()

        for position in ('completed', 'next-started', 'both'):
            with self.subTest(position=position):
                self.setUp()
                self.native_context(v2=True)
                meta = self.turn_metadata
                turn = meta['turn_id']
                boundary = []
                if position != 'next-started':
                    boundary.append(rollout_event('task_complete',
                        turn_id=turn, root_turn_id=turn, error=None))
                if position != 'completed':
                    boundary.append(rollout_event('task_started',
                        turn_id='next-turn', root_turn_id='next-turn'))
                self.append_timed_rows([*boundary, self.approved_prefix_directory()])
                assert_rejected()

        self.setUp()
        self.native_context()
        meta = self.turn_metadata
        self.append_timed_rows([
            self.turn_context_record('unproved-turn', meta['model']),
            {'ordinal': 42, 'type': 'world_state', 'payload': {'full': False, 'state': {'permissions': prefixes}}},
        ])
        assert_rejected()


class CompanionSelectionNativeTests(NativeStateMcpFixture, unittest.TestCase):
    def empty_selection_record(self, turn=None):
        turn = turn or self.turn_metadata['turn_id']
        tag = 'external_codex_apps_selected_page_part_1_of_1'
        body = (f'<{tag}>Companion Page snapshot part 1 of 1:\n'
                '{"page_id":null,"document_view":null}'
                f'</{tag}>')
        payload = self.environment_context_payload(turn)
        payload['id'] = 'host-selection'
        payload['content'][0]['text'] = body
        payload['internal_chat_message_metadata_passthrough']['content_item_kinds'] = [
            'additional_content.codex_apps_selected_page_part_1_of_1']
        return {'type': 'response_item', 'ordinal': 42, 'payload': payload}

    def test_companion_selection_preserves_user_message_proof_for_goal(self):
        self.goal_auto_source(paused=True)
        old_turn = self.rows[2]['payload']['turn_id']
        user_completed = self.goal_record_fixture('user')
        self.goal_record_check([self.empty_selection_record(old_turn), user_completed], accepted=True)
        self.assertEqual(self.goal_preview()['mode'], 'paused')

    def test_empty_companion_selection_preserves_input_and_requires_review(self):
        self.native_context(v2=True)
        initial = self.native_input_preview()
        epoch = initial['epoch']
        contract = output_contract('Preserve the task', 'Wait for the user')
        self.assert_bound_and_paused(epoch, contract, reason='User pause')
        state = self.checkpoint_path(); original_state = state.read_bytes()
        meta = self.turn_metadata
        old_turn, turn = meta['turn_id'], 'selection-turn'
        meta['turn_id'] = turn
        prompt = 'Keep the task paused while reviewing.'
        row = self.empty_selection_record()
        transcript = self.append_timed_rows([
            rollout_event('task_complete',
                turn_id=old_turn, root_turn_id=old_turn, error=None),
            self.turn_context_record(turn, meta['model']),
            row,
            rollout_text_message(prompt),
        ])
        raw = transcript.read_bytes().splitlines()[-2]
        self.submit_native_prompt(prompt, transcript, meta, turn_id=turn)
        receipt = self.receipt_path(); original_input = json.loads(receipt.read_bytes())
        epoch = original_input['epoch']
        before = self.files()
        evidence = self.input_evidence()
        self.assertEqual(evidence['state'], 'observed', evidence)
        self.assertFalse(evidence['latestNativeInputsComplete'])
        self.assertEqual(evidence['controls'], [])
        pending, = evidence['pendingInputs']
        self.assertEqual((pending['itemId'], pending['recordSha256']), ('host-selection', hashlib.sha256(raw).hexdigest()))
        human = [r['promptSha256'] for r in evidence['records'] if r['captured']]
        self.assertEqual(human, [row['promptSha256'] for row in original_input['nativeInputs']])
        read = self.read_input(expectedReceiptEpoch=epoch, sourcePart=source_part(evidence, pending, 0))
        self.assertFalse(read['isError'], read)
        self.assertEqual(read['value']['input']['text'], row['payload']['content'][0]['text'])
        stale = self.reconcile_input(epoch, 2, initial['nativeInputEvidence']['cursor'])
        self.assertEqual(stale['value']['reason'], 'native-input-evidence-changed', stale)
        self.assertEqual(self.files(), before)
        current = self.reconcile_input(epoch, 2, evidence['cursor'])
        self.assertFalse(current['isError'], current)
        saved = json.loads(receipt.read_bytes())
        self.assertEqual(saved['nativeInputs'][:-1], original_input['nativeInputs'])
        self.assertEqual(saved['nativeInputBasis'], original_input['nativeInputBasis'])
        self.assertEqual(saved['promptSha256'], original_input['promptSha256'])
        self.assertEqual(saved['nativeInputs'][-1]['prompt'], row['payload']['content'][0]['text'])
        self.assertEqual(state.read_bytes(), original_state)
        reconciled = self.native_input_preview()
        self.assertEqual((reconciled['mode'], reconciled['revision']), ('paused', 2))
        self.assertTrue(reconciled['nativeInputEvidence']['latestNativeInputsComplete'])
        self.assertTrue(any(r['captured'] and r['recordSha256'] == pending['recordSha256']
            for r in reconciled['nativeInputEvidence']['records']))

    def test_companion_selection_keeps_unproved_shapes_unknown(self):
        self.native_context(v2=True)
        transcript = self.rollout_path()
        rows = transcript.read_bytes().splitlines(keepends=True)
        index = next(i for i, line in enumerate(rows) if json.loads(line).get('payload', {}).get('role') == 'user')
        prefix, suffix = b''.join(rows[:index]), b''.join(rows[index:])
        row = {'timestamp': json.loads(rows[index])['timestamp'], **self.empty_selection_record()}
        body = row['payload']['content'][0]['text']
        for owner, field, value in (
            ('frame', 'timestamp', 9999),
            ('frame', 'timestamp', '2000-01-01T00:00:00Z'),
            ('frame', 'ordinal', '42'),
            ('frame', 'metadata', {'client_authored': True}),
            ('payload', 'role', 'assistant'),
            ('payload', 'role', 'developer'),
            ('metadata', 'turn_id', 'foreign-turn'),
            ('metadata', 'create_time', 'not-a-native-timestamp'),
            ('metadata', 'content_item_kinds', ['user.text']),
            ('metadata', 'content_item_kinds', ['additional_content.codex_apps_selected_page_part_1_of_2']),
            ('metadata', 'content_item_kinds', ['user.text', 'additional_content.codex_apps_selected_page_part_1_of_1']),
            ('metadata', 'extra', True),
            ('provenance', 'type', 'user'),
            ('provenance', 'hook', True),
            ('payload', 'content', [input_text(body), input_text('extra')]),
            ('part', 'text', body.replace('snapshot part 1 of 1', 'snapshot part 1 of 2')),
            ('part', 'text', body.replace('"page_id":null', '"page_id":"page"')),
            ('part', 'text', body.replace('"document_view":null', '"document_view":{}')),
            ('part', 'text', body + ' extra'),
        ):
            with self.subTest(owner=owner, field=field, value=value):
                variant = deepcopy(row)
                payload = variant['payload']
                meta = payload['internal_chat_message_metadata_passthrough']
                targets = {'frame': variant, 'payload': payload, 'metadata': meta, 'part': payload['content'][0],
                    'provenance': meta['content_item_metadata'][0]['provenance']}
                targets[owner][field] = value
                raw = json.dumps(variant).encode() + b'\n'
                transcript.write_bytes(prefix + raw + suffix)
                self.assert_unknown(self.input_evidence(), 'native-input-origin-unavailable')
                if meta['content_item_kinds'] != ['user.text']:
                    transcript.write_bytes(prefix + suffix + raw)
                    self.assert_unknown(self.input_evidence(), 'native-input-control-unrecognized')

        transcript.write_bytes(prefix + suffix)
        turn = self.turn_metadata['turn_id']
        self.append_timed_rows([
            rollout_event('task_complete',
                turn_id=turn, root_turn_id=turn, error=None),
            self.empty_selection_record(),
        ])
        self.assert_unknown(self.input_evidence(), 'native-input-control-unrecognized')

        transcript.write_bytes(prefix + suffix)
        bound = self.native_input_preview()
        self.assertFalse(self.manage(action='bind', epoch=bound['epoch'], expectedRevision=0,
            result='Preserve original source', inputs=[], outputs=[{'path': 'report.txt'}],
            nextAction='Review', canContinue=True)['isError'])
        transcript.write_bytes(prefix + json.dumps(row).encode() + b'\n' + suffix)
        self.assert_unknown(self.input_evidence(), 'native-input-evidence-changed')


class EnvironmentContextNativeTests(NativeStateMcpFixture, unittest.TestCase):
    def test_native_environment_context_pending_png_and_paused_contract(self):
        for position in (2, 3):
            with self.subTest(position=position):
                if self.state.exists(): shutil.rmtree(self.state)
                self.turn_metadata['turn_id'] = 'current-turn'
                self.native_context(); initial = self.native_input_preview()
                self.assert_bound_and_paused(initial['epoch'], output_contract('Original bound result', 'Wait'),
                    reason='Explicit user pause')
                state = self.checkpoint_path(); bound = state.read_bytes()
                self.turn_metadata['turn_id'] = 'environment-turn'
                png = self.png_fixture(); transcript = self.rollout_path()
                rows = [self.turn_context_record('environment-turn', self.turn_metadata['model']),
                    rollout_record('response_item', self.wrapped_png(png))]
                env = self.environment_context_payload(self.turn_metadata['turn_id'])
                rows.insert(position - 1, rollout_record('response_item', env))
                self.append_timed_rows(rows)
                self.submit_native_prompt('Continue this work.', transcript, self.turn_metadata)
                receipt = self.receipt_path(); old = json.loads(receipt.read_bytes())
                cur = self.native_input_preview(); ev = cur['nativeInputEvidence']
                self.assertEqual(ev['state'], 'observed', ev)
                self.assertFalse(ev['latestNativeInputsComplete'])
                self.assertEqual([x['itemId'] for x in ev['pendingInputs']], ['host-environment'])
                self.assertEqual(len(ev['enrichments']), 1)
                self.assertEqual(ev['controls'], [])
                record = ev['pendingInputs'][0]
                self.assertNotIn('sourceCategory', record)
                before = self.files()
                for item, index in ((record, 0), (ev['enrichments'][0], 2)):
                    read = self.read_input(expectedReceiptEpoch=cur['epoch'], sourcePart=source_part(ev, item, index))
                    self.assertFalse(read['isError'], read)
                    self.assertEqual(read['value']['input']['text'] if index == 0 else
                        base64.b64decode(read['imageContent']['data']), env['content'][0]['text'] if index == 0 else png)
                self.assertEqual(self.files(), before)
                reply = self.reconcile_input(cur['epoch'], 2, ev['cursor'])
                self.assertFalse(reply['isError'], reply)
                saved = json.loads(receipt.read_bytes())
                self.assertEqual(saved['nativeInputs'][:-1], old['nativeInputs'])
                self.assertEqual(saved['nativeInputs'][-1]['prompt'], env['content'][0]['text'])
                self.assertEqual(saved['nativeInputBasis'], old['nativeInputBasis'])
                self.assertEqual(saved['promptSha256'], old['promptSha256'] if position == 2 else record['promptSha256'])
                self.assertEqual(state.read_bytes(), bound)
                complete = self.native_input_preview()
                self.assertEqual(complete['mode'], 'paused')
                self.assertTrue(complete['nativeInputEvidence']['latestNativeInputsComplete'])
                self.assertNotIn('data:image/', json.dumps(saved))

    def test_native_environment_context_rejects_unproved_source_shapes(self):
        body = '<environment_context>x</environment_context>'
        cases = (('m.turn_id', 'foreign'), ('m.content_item_kinds', ['unknown.environment']),
            ('m.content_item_kinds', ['environments.environment_context', 'user.text']),
            ('a.provenance', {'type': 'user'}), ('o.hook', True),
            ('o.extra', True),
            ('m.content_item_metadata', []), ('m.extra', True), ('m.create_time', 'unproved'),
            ('p.id', 'x'*201), ('p.extra', True), ('c.extra', True),
            ('p.content', [input_text(body)]*2),
            ('c.text', 'extra'+body), ('c.text', body+'extra'),
            ('c.text', '<environment_context>'+body+'</environment_context>'), ('c.text', '<environment_context> </environment_context>'),
            ('c.text', '<environment_context>\ud800</environment_context>'))
        for field, value in cases:
            with self.subTest(field=field, value=value):
                if self.state.exists(): shutil.rmtree(self.state)
                self.native_context()
                meta = self.turn_metadata
                transcript = self.rollout_path()
                rows = self.read_rollout(transcript)
                payload = self.environment_context_payload(meta['turn_id'])
                m = payload['internal_chat_message_metadata_passthrough']
                owner, key = field.split('.')
                {'p': payload, 'm': m, 'a': m['content_item_metadata'][0],
                 'o': m['content_item_metadata'][0]['provenance'], 'c': payload['content'][0]}[owner][key] = value
                rows.insert(2, rollout_record('response_item', payload))
                self.write_rollout(transcript, rows)
                before = self.files(); ev = self.input_evidence()
                self.assert_unknown(ev, 'native-input-origin-unavailable')
                self.assertEqual(self.files(), before)


def attachment_case(*args):
    def run(self):
        self.check_reviewed_attachment_next_turn(*args)
    return run


def restart_case(in_place, **options):
    def run(self):
        self.check_desktop_restart(in_place, **options)
    return run


class LongCapturedMediaTests(WorkspaceGuidanceFixture, unittest.TestCase):
    def test_long_captured_png_review_reconcile_and_rebind_over_stdio(self):
        self.check_new_long_attachment(cross_turn=False)

    def test_long_new_current_turn_attachment_after_earlier_origin(self):
        self.check_new_long_attachment(cross_turn=True)

    test_reviewed_attachment_checkpoint_binds_the_next_ordinary_turn = attachment_case()
    test_checkpoint_binds_two_ordinary_roots_after_reviewed_attachment = attachment_case('multiple')
    test_ordinary_interrupt_recovery_preserves_pause_inputs_and_full_effect_register = attachment_case(
        'ordinary-interrupt')
    test_reviewed_attachment_unbound_turn_then_new_input = attachment_case('reviewed-unbound-ordinary')
    test_reviewed_attachment_unbound_interrupted_turn_recovery = attachment_case('reviewed-unbound-interrupt')

    def _truncate_at(self, path, size):
        with path.open('r+b') as stream:
            stream.truncate(size)

    def _rw_at(self, path, pos, data):
        with path.open('r+b') as stream:
            stream.seek(pos)
            old = stream.read(len(data))
            stream.seek(pos)
            stream.write(data)
            return old

    def check_renewal_guards(self, manage, epoch, saved, padding, extra_event):
        def renew(revision):
            return manage(action='renew-input-origin', epoch=epoch, expectedRevision=revision)

        # A delayed MCP call may still match the Hook after a root change or shutdown.
        transcript = self.rollout_path()
        size = transcript.stat().st_size
        revision = saved['revision']
        for event in (extra_event, rollout_event('shutdown_complete')):
            self.append_rollout(transcript, event)
            reply = renew(revision)
            self.assertTrue(reply['isError'], (event['payload']['type'], self._sc(reply)))
            self.assertEqual(self._sc(reply)['nativeInputDiagnostic']['readerReason'], 'native-input-current-turn-conflict')
            self.assertEqual(self.read_checkpoint(), saved)
            self._truncate_at(transcript, size)

        self.assert_mcp_failure(renew(revision - 1))
        original = self._rw_at(transcript, padding, b'Y')
        self.assert_mcp_failure(renew(revision))
        self._rw_at(transcript, padding, original)

    def assert_moved_origin(self, saved, current):
        proof = current['nativeInputOriginProof']
        self.assertGreater(proof['cursor']['anchorOffset'], saved['nativeInputOriginProof']['cursor']['anchorOffset'])
        self.assertEqual(proof['inputBasis']['source']['turnId'], 'ordinary-root-0')

    def _read_tail(self, path, offset):
        with path.open('rb') as stream:
            stream.seek(offset)
            return stream.read()

    def _replace_tail(self, path, offset, data):
        with path.open('r+b') as stream:
            stream.seek(offset)
            stream.write(data)
            stream.truncate()

    def _replace_rows(self, path, offset, rows):
        self._replace_tail(path, offset, b''.join(json.dumps(row).encode() + b'\n' for row in rows))

    def receipt_epoch(self):
        return self.read_receipt()['epoch']

    def assert_paused(self, state, prior, turn=None):
        self.assertEqual((state['mode'], state['unresolved']), ('paused', prior['unresolved']))
        if turn is not None:
            self.assertEqual(state['nativeInputOriginProof']['inputBasis']['source']['turnId'], turn)

    def assert_incomplete_inputs(self, evidence):
        self.assertFalse(evidence.get('latestNativeInputsComplete'))

    def input_snapshot(self, call):
        return self._sc(call('inspect_task_state', includeNativeInputs=True))['checkpoint']['snapshot']

    def _sc(self, reply):
        return reply['structuredContent']

    test_single_update_root_rejects_duplicate_ordinal_after_sealed_confirmation = attachment_case('single-update')
    test_reviewed_attachment_checkpoint_rejects_a_late_old_turn_hook = attachment_case('late-old-input')
    test_reviewed_attachment_checkpoint_binds_an_adjacent_app_server_turn = attachment_case('app-server')
    test_reviewed_attachment_checkpoint_rejects_changed_app_server_permissions = attachment_case(
        'app-server-changed-permissions')

    def rebuild_rows(self, context, settings, start):
        from tests.product.test_codex_context import LongCheckpointRecoveryTests
        at = datetime.now(timezone.utc)
        rows = LongCheckpointRecoveryTests.checkpoint_rebuild_rows(self, 'valid', context, settings, start, at)
        return [dict(row, timestamp=at.isoformat()) for row in rows]

    def media_row(self, turn, payload, timestamp):
        provenance = {'turn_id': turn, 'create_time': timestamp,
            'content_item_kinds': ['user.text', 'user.text', 'user.image', 'user.text'],
            'content_item_metadata': [{'provenance': {'type': 'user'}}] * 4}
        return dict(rollout_record('response_item', {**payload, 'internal_chat_message_metadata_passthrough': provenance}),
                    metadata=dict(client_authored=False, history_sequence=1, sampled_through_sequence=1))

    def check_png(self, call, evidence, epoch):
        record = evidence['records'][-1]
        index = next(i for i, part in enumerate(record['parts']) if part['type'] == 'image')
        opened = call('read_task_input', sourcePart=source_part(evidence, record, index), expectedReceiptEpoch=epoch)
        self.assert_mcp_success(opened)
        image, = [p for p in opened['content'] if p['type'] == 'image']
        self.assertEqual(base64.b64decode(image['data']), self.png_fixture())

    def test_first_image_on_a_new_root_after_long_growth(self):
        transcript, old, settings, call, bind = self.paused_growth('Unresolved operation')

        append_assistant_padding(transcript, 192)
        self.assert_mcp_success(bind(self.receipt_epoch(), 2))
        append_assistant_padding(transcript, 212)
        turn = 'new-turn'
        photo = self.wrapped_png(self.png_fixture(), text='Read current PNG.')
        self.submit_turn(turn, photo['content'][0]['text'], [
            *self.ordinary_root_boundary(old, turn, settings, 1),
            rollout_record('turn_context', dict(turn_id=turn, root_turn_id=turn, **settings)),
            rollout_record('response_item', photo),
            rollout_event('token_count', info=dict(last_token_usage=dict(total_tokens=888),
                total_token_usage=dict(total_tokens=999), model_context_window=10000))])
        earlier = self.read_checkpoint()
        epoch = self.review_captured_media(call, bind, self.receipt_epoch(), 3)
        self.assertEqual(earlier, self.read_checkpoint())
        result = bind(epoch, 3)
        self.assert_mcp_success(result)
        after = self.read_checkpoint()
        self.assert_paused(after, earlier, turn)
        status = self._sc(call('inspect_task_state', includeNativeInputs=True, includeContext=True))
        self.assertEqual(status['context']['lastResponseTokens'], 888)
        evidence = status['checkpoint']['snapshot']['nativeInputEvidence']
        self.assert_complete_inputs(evidence)
        self.check_png(call, evidence, epoch)
        self.submit_turn(turn, 'Keep the pause.', [rollout_text_message('Keep the pause.')])
        result = bind(self.receipt_epoch(), 4)
        self.assert_mcp_success(result)

    def deadline_pair(self, turn):
        note = self.native_message(turn, '<developer_instructions>The task deadline is 2036-12-31 01:02:03 UTC. '
            'This replaces the previous task deadline.</developer_instructions>', 'persistent_mode.turn_budget', host_input_provenance())
        return [note, rollout_record('world_state', {'full': False, 'state': {'persistent_turn_budget': {'deadline': 'c'*40}}})]

    def test_midturn_deadline_refresh_is_a_paired_host_control(self):
        transcript, turn, _, settings = self.reviewed_origin()
        _, rows = self.read_current_rollout()
        mode = settings['collaboration_mode']
        mode['settings']['reasoning_effort'] = 'persistent'
        rows[2]['payload'].update(effort='persistent', collaboration_mode=mode)
        self.write_rollout(transcript, rows)
        contract = output_contract('Keep the result', 'Review the original')
        epoch = self.receipt_epoch()
        self.assert_bound_and_paused(epoch, contract, reason='Wait')
        before = self.input_evidence()
        start = transcript.stat().st_size
        self.append_numbered(self.deadline_pair(turn))
        raw = self._read_tail(transcript, start)
        message, directory = raw.splitlines(keepends=True)
        ev = self.input_evidence()
        self.assert_complete_inputs(ev)
        assert_fields(self, ev, {'records': before['records'], 'pendingInputs': []})
        control = ev['controls'][-1]
        self.assertEqual(control['section'], 'persistent_turn_budget')
        self.assertIn('messageSha256', control)
        self.assertFalse(ev['sourceReleaseAllowed'])
        self.assertIn(b'["persistent_mode.turn_budget"]', message)
        for bad in (directory, message, raw + raw, raw.replace(b'c'*40, b'bad'), raw.replace(b'01:02:03', b'25:02:03'),
                    message.replace(b'["persistent_mode.turn_budget"]', b'{"0": "persistent_mode.turn_budget"}'),
                    raw.replace(b'"ordinal": 200', b'"ordinal": 9007199254740991')
                       .replace(b'"ordinal": 201', b'"ordinal": 9007199254740992'),
                    raw.replace(b'"deadline":', b'"instructions": "extra", "deadline":'),
                    raw.replace(b'"persistent_turn_budget":', b'"permissions": {}, "persistent_turn_budget":'),
                    raw.replace(b'"turn_id": "'+turn.encode(), b'"turn_id": "foreign'),
                    raw.replace(b'"ordinal": 201', b'"ordinal": 203')):
            self.assertNotEqual(raw, bad)
            self._replace_tail(transcript, start, bad)
            self.assert_unknown(self.input_evidence(), 'native-input-control-unrecognized')
        self._replace_tail(transcript, start, raw)
        self.assert_bound(epoch, 2, **contract)
        self.assertEqual(self.read_checkpoint()['mode'], 'paused')

    def test_midturn_deadline_rejects_a_foreign_context(self):
        transcript, turn, _, settings = self.reviewed_origin()
        _, rows = self.read_current_rollout()
        settings['collaboration_mode']['settings']['reasoning_effort'] = 'persistent'
        rows[2]['payload'].update(effort='persistent', thread_id='other', **settings)
        self.write_rollout(transcript, rows)
        self.append_numbered(self.deadline_pair(turn))
        self.assert_unknown(self.input_evidence(), 'native-input-control-unrecognized')

    test_persistent_desktop_update_is_not_a_user_receipt = restart_case(False)
    test_persistent_restart_takes_later_input_in_place = restart_case(True)
    test_short_restart_rejects_extra_input = restart_case(True, short=True)
    test_restart_compacts_again_only_after_sealing = restart_case(True, short=True, rebuild_before_seal=False)
    test_sealed_restart_checks_later_input_and_permissions = restart_case(
        True, short=True, rebuild_before_seal=False, append_after_bind=True)
    test_legacy_restart_checks_later_input_and_permissions = restart_case(
        True, short=True, rebuild_before_seal=False, append_after_bind=True, legacy=True)
    test_abrupt_desktop_restart_preserves_pause_until_effect_review = restart_case(True, abrupt=True)
    test_abrupt_short_restart_holds_early_input_until_permission_rebuild = restart_case(True, short=True, abrupt=True)
    test_abrupt_short_restart_with_later_input_keeps_the_original_anchor = restart_case(
        True, short=True, abrupt=True, input_first=False)
    test_abrupt_long_restart_with_later_input_keeps_the_original_anchor = restart_case(
        True, abrupt=True, input_first=False)
    test_paused_restart_reduces_retained_effects_then_checks_both_sides_of_the_turn = restart_case(
        True, abrupt=True, input_first=False, pending=True)
    test_long_pause_with_intervening_turns = restart_case(
        True, abrupt=True, input_first=False, pending=True, later=True)

    def check_desktop_restart(self, in_place, short=False, rebuild_before_seal=True, append_after_bind=False,
                              legacy=False, abrupt=False, input_first=True, pending=False, later=False):
        transcript, old, _, settings = self.reviewed_origin()
        _, rows = self.read_current_rollout()
        settings.update(reasoning_effort='persistent')
        settings['collaboration_mode']['settings']['reasoning_effort'] = 'persistent'
        settings_frame = applied_settings(self.turn_metadata['thread_id'], settings)
        stamp = rows[0]['timestamp']
        rows[1:2] = [dict(row, timestamp=stamp) for row in (settings_frame, started_root(old, 'composer', 1))]
        rows[3]['payload'].update(effort='persistent', collaboration_mode=settings['collaboration_mode'])
        if abrupt:
            del rows[3]['payload']['collaboration_mode']
        permissions = {'instructions': 'a'*40, 'approved_command_prefixes': [['git', 'status']]}
        rows.append(dict(self.workspace_state(), timestamp=stamp))
        rows[-1]['payload']['state']['permissions'] = permissions
        self.write_rollout(transcript, [dict(row, ordinal=i) for i, row in enumerate(rows)])
        self.next_ordinal = len(rows)
        contract = output_contract('Keep the result', 'Verify before continuing', unresolved=['Unknown prior effect'])
        if pending:
            contract['unresolved'].extend(f'Pending {i}' for i in range(31))
        epoch = self.receipt_epoch()
        self.assert_bound_and_paused(epoch, contract, reason='Wait for the owner')
        def pad(count):
            self.append_numbered([rollout_item('message', role='assistant', content='x' * 262144)] * count)
        pad(3 if short else 130)
        restart = 'desktop-restart'
        previous = self.native_message(restart, 'Removed', 'tools.removed_definition', host_input_provenance())
        catalog = self.deferred_tools(restart)
        meta = catalog['payload']['internal_chat_message_metadata_passthrough']
        meta['content_item_kinds'][:0] = ['host_skills.instructions', 'permissions.approved_command_prefix_saved']
        meta['content_item_metadata'][:0] = [{'provenance': {'type': 'skills'}}, host_input_provenance()]
        catalog['payload']['content'] *= 3
        notice = self.native_message(restart,
            "<app_update_resume>The app restarted for an update and interrupted the previous turn. "
            "Continue the user's unfinished task from where it stopped. Check what interrupted actions already did "
            "before retrying them.</app_update_resume>", 'additional_content.app_update_resume', host_input_provenance())
        notice['payload']['id'] = 'msg_restart'
        context = dict(rows[3]['payload'], turn_id=restart, root_turn_id=restart)
        added = {'approved_command_prefixes': [['git', 'status'], ['git', 'diff']]}
        def delta(**state):
            return rollout_record('world_state', {'full': False, 'state': state})
        start = started_root(restart, 'app_update_resume', 2)
        frames = [settings_frame, start, previous, catalog,
            self.native_message(restart, 'Updated', 'persistent_mode.turn_budget', host_input_provenance()),
            delta(environments={'subagents': ''}, host_skills={'entries': {}}, tools={},
                  top_level_tools={'local': {'inspect': 'b'*40}}, permissions=added,
                  persistent_turn_budget={'instructions': 'a'*40, 'deadline': 'c'*40}),
            rollout_record('turn_context', context), notice,
            delta(additional_context={'app_update_resume': ['d'*40, 'msg_restart']})]
        pos = transcript.stat().st_size
        if abrupt:
            start = started_root(restart, 'resume_interrupted_task', 2)
            meta['content_item_kinds'][0] = 'exec.command_sessions'
            meta['content_item_metadata'][0] = host_input_provenance()
            state = frames[5]['payload']['state']
            del state['host_skills'], state['top_level_tools']
            frames = [settings_frame, start, *frames[3:7]]
        self.append_numbered(frames)
        self.turn_metadata['turn_id'] = restart  # No new Hook.
        call = self.direct_state_caller(timeout=25)
        saved = self.state_snapshot()
        def inspect():
            return self.input_snapshot(call)['nativeInputEvidence']
        def new_input(text='Keep the previous pause.', uid='ui-1', *, image=False, check_pending=False):
            row = (self.media_row(restart, self.wrapped_png(self.png_fixture(), text=text), 1.0) if image else
                   self.native_message(restart, text, 'user.text', {'provenance': {'type': 'user'}}))
            files = [{'type': 'local_image', 'path': r'C:\not-authorized\missing.png'}] if image else []
            item = completed_user_input(self.turn_metadata['thread_id'], restart, uid, text, 1, 2, *files)
            reply = self.submit_turn(restart, text, [row, item])
            if check_pending:
                self.assert_incomplete_inputs(inspect())
            self.append_numbered([self.native_message(restart, hook_context(reply),
                                                      'hooks.additional_context', hook_input_provenance())])
        def reject_changes(offset, changes):
            tail = self._read_tail(transcript, offset)
            before = self.state_snapshot()
            for index, key, value in changes:
                with self.subTest(index=index, key=key, value=value):
                    data = [json.loads(row) for row in tail.splitlines()]
                    data[index]['payload'][key] = value
                    self._replace_rows(transcript, offset, data)
                    self.assert_incomplete_inputs(inspect())
                    self.assert_unchanged(before)
            self._replace_tail(transcript, offset, tail)
        if abrupt and input_first:
            new_input()
            self.assert_incomplete_inputs(inspect())
        follow = 'after-restart'
        def next_turn(text='Check again without lifting the pause.', prior=restart, at=3):
            edge = self.ordinary_root_boundary(prior, follow, settings, at)
            if later and prior == restart:
                stamp = datetime.now(timezone.utc)
                ms = (at + 1) * 1000
                report = self.command_report(prior, ms)
                edge[0]['timestamp'] = stamp.isoformat()
                edge.insert(1, report)
            if follow == 'resume':
                day = '2026-12-06'
                date = self.environment_context_payload(follow)
                date['content'][0]['text'] = f'<environment_context><current_date>{day}</current_date></environment_context>'
                edge.extend([dict(rollout_record('response_item', date), metadata=dict(
                    client_authored=False, history_sequence=1, sampled_through_sequence=1)),
                    delta(environments=dict(current_date=day))])
            return self.submit_turn(follow, text, [*edge,
                rollout_record('turn_context', dict(context, turn_id=follow, root_turn_id=follow)),
                self.native_message(follow, text, 'user.text', {'provenance': {'type': 'user'}})
                if follow == 'resume' else rollout_text_message(text)])

        def compact():
            frames = self.rebuild_rows(context, settings_frame, start)
            frames[1]['payload']['state']['permissions'] = dict(permissions, **added)
            self.append_numbered(frames)
            return frames
        rebuilt = compact()
        if abrupt:
            if not input_first:
                new_input()
            reject_changes(pos, [(1, 'root_turn_id', 'other'), (3, 'role', 'user'), (5, 'model', 'other'),
                (7 if input_first else 13, 'turn_id', old), (8 if input_first else 14, 'role', 'user'),
                (10 if input_first else 7, 'state', {'permissions': permissions})])
            evidence = inspect()
            self.assert_complete_inputs(evidence)
            directory = next(c for c in evidence['controls'] if c.get('section') == 'permissions')
            self.check_restart_reply(call, inspect, contract, directory, old, [restart], abrupt=True)
            self.append_numbered(self.deadline_pair(restart))
            self.assert_complete_inputs(inspect())
            if not short and not input_first:
                # The original root still owns the anchor after an abrupt restart.
                contract.update(unresolved=self.read_checkpoint()['unresolved'])
                def bind(epoch, revision, **extras):
                    return call('manage_task_state', action='bind', epoch=epoch, expectedRevision=revision, **contract, **extras)
                new_input('Review this.', 'image', image=True)
                epoch = self.review_captured_media(call, bind, self.receipt_epoch(), 3)
                self.assert_mcp_success(bind(epoch, 3))
                seal = self.read_checkpoint()['nativeInputOriginProof']['cursor']
                pad(260)
                compact()
                pad(140)
                for n in (2, 3):
                    new_input(f'Hold {n}.', f'ui-{n}', check_pending=True)
                before = self.state_snapshot()
                self.assertEqual([r['turnId'] for r in inspect()['records']], [old] + [restart]*4)
                self.assert_unchanged(before)
                self.assert_mcp_success(bind(self.receipt_epoch(), 4))
                stored = self.read_checkpoint()
                self.assertEqual(stored['originWindow']['seal']['cursor'], seal)
                self.assert_paused(stored, contract)
                self.assert_complete_inputs(inspect())
                if pending:
                    self.assertEqual(len(stored['unresolved']), 33)
                    contract['unresolved'] = stored['unresolved'][1:]
                    epoch = self.receipt_epoch()
                    before = self.state_snapshot()
                    self.assertEqual(self._sc(bind(epoch, 5))['reason'], 'changed-unresolved-conditions-need-reason')
                    self.assert_unchanged(before)
                    contract['revisionReason'] = 'Verified the first prior effect'
                    self.assert_mcp_success(bind(epoch, 5))
                    del contract['revisionReason']
                    new_input('Check the dates.', 'ui-4')
                pos = transcript.stat().st_size
                next_turn()
                if later:
                    for follow, prior, at in [('ask', follow, 5), ('resume', 'ask', 7)]:
                        received = next_turn(follow, prior, at)
                    reject_changes(pos, [(0, 'completed_at', 2), (0, 'completed_at', 2**50),
                        (1, 'started_at_ms', 4000), (1, 'turn_id', follow), (1, 'thread_id', 'other'),
                        (1, 'started_at_ms', 2**52), (1, 'started_at_ms', 0), (1, 'input', True),
                        (3, 'root_turn_id', restart), (9, 'model', 'other')])
                    before = self.state_snapshot()
                    self.assert_mcp_failure(bind(self.receipt_epoch(), 6, resumeReason='Approved'))
                    self.assert_unchanged(before)
                elif pending:
                    self.submit_turn(follow, 'Again', [rollout_text_message('Again')])
                if pending:
                    turns = ['after-restart', 'ask', 'resume'] if later else [follow]*2
                    self.assertEqual([r['turnId'] for r in inspect()['records']], [old] + [restart]*5 + turns)
                epoch = self.receipt_epoch()
                self.assert_mcp_success(bind(epoch, 6 if pending else 5))
                self.assert_paused(self.read_checkpoint(), contract, follow)
                if later:
                    self.assert_complete_inputs(inspect())
                    self.assert_mcp_success(bind(epoch, 7, resumeReason='Approved'))
                    assert_fields(self, self.read_checkpoint(), {'mode': 'active', 'unresolved': contract['unresolved']})
                    rows = self.interrupted_turn(follow, hook_context(received), settings, 1000)
                    rows[-2]['payload'].update(started_at=8, completed_at=9)
                    item = completed_user_input(self.turn_metadata['thread_id'], follow, 'ui-r', follow, 1, 2)
                    self.append_numbered([item, rows[0]])
                    pad(135)
                    turn = 'again'
                    pos = transcript.stat().st_size
                    self.submit_turn(turn, turn, [*rows[1:], started_root(turn, 'resume_interrupted_task', 10),
                        self.deferred_tools(turn), delta(tools={}),
                        rollout_record('turn_context', dict(context, turn_id=turn, root_turn_id=turn)),
                        self.native_message(turn, turn, 'user.text', {'provenance': {'type': 'user'}})])
                    reject_changes(pos, [(-2, 'approval_policy', 'on-request'), (-2, 'effort', 'high')])
                    self.assert_complete_inputs(inspect())
            return
        evidence = inspect()
        assert_fields(self, evidence, {'reason': 'native-input-update-review-required', 'state': 'unknown'})
        self.assert_incomplete_inputs(evidence)
        self.assertNotIn('cursor', evidence)
        self.assertFalse(evidence['sourceReleaseAllowed'])
        assert_fields(self, evidence, {
            'interruption.previousTurnId': old, 'interruption.turnId': restart,
            'interruption.businessEffects': 'unverified',
        })
        directory = evidence['interruption']['permissionDirectory']
        self.assertEqual(directory['controlDisposition'], 'host-approved-prefix-directory-requires-review')
        if in_place:
            if not short:
                pad(260)
            thread = self.turn_metadata['thread_id']
            for n, text in enumerate(('Check the saved result.', 'Keep the previous pause.')):
                self.append_numbered([self.deferred_tools(restart),
                    delta(tools={}, top_level_tools={'local': {'inspect': 'a'*40}}), *self.deadline_pair(restart)])
                new_input(text, f'ui-{n}', check_pending=True)
            if short:
                cut = transcript.stat().st_size
                saved = self.state_snapshot()
                self.append_numbered([completed_user_input(thread, restart, 'extra', 'Stop', 3, 4)])
                denied = call('manage_task_state', action='bind', epoch=self.receipt_epoch(), expectedRevision=2, **contract)
                self.assert_mcp_failure(denied)
                self.assert_unchanged(saved)
                self._truncate_at(transcript, cut)
                self.next_ordinal -= 1
                # A retained context can lie beyond task_started. Old checkpoints
                # need a second rebuild before the seal to prove its attribution.
                if rebuild_before_seal:
                    compact()
            self.check_restart_reply(call, inspect, contract, directory, old, [restart, restart])
            def store_legacy(stored):
                baseline = stored['originPermissions']
                del baseline['restartSha256']
                fields = [stored['nativeInputOriginProof'], baseline['digest']]
                baseline['proofSha256'] = hashlib.sha256(json.dumps(
                    fields, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
                write_fixture_json(self.checkpoint_path(), stored)

            if append_after_bind:
                cut, ordinal = transcript.stat().st_size, self.next_ordinal
                prior = self.read_checkpoint()
                if legacy:
                    store_legacy(prior)
                    self.assert_complete_inputs(inspect())
                contract.update(unresolved=prior['unresolved'])
                def bind():
                    return call('manage_task_state', action='bind', epoch=self.receipt_epoch(),
                                expectedRevision=3, **contract)
                for frame in (completed_user_input(thread, restart, 'extra', 'Stop', 3, 4),
                              rollout_record('turn_context', dict(context, thread_id='other')),
                              rollout_record('turn_context', dict(context, approval_policy='on-request')),
                              self.workspace_state()):
                    self.append_numbered([frame])
                    with self.subTest(frame=frame['type']):
                        self.assert_incomplete_inputs(inspect())
                        self.assertEqual(self.read_checkpoint(), prior)
                    self._truncate_at(transcript, cut)
                    self.next_ordinal = ordinal
                text = 'Keep going.'
                reply = self.submit_turn(restart, text, [
                    self.native_message(restart, text, 'user.text', {'provenance': {'type': 'user'}})])
                self.assert_incomplete_inputs(inspect())
                cut = transcript.stat().st_size
                self.append_numbered([completed_user_input(thread, restart, 'ui-3', text, 3, 4),
                    self.native_message(restart, hook_context(reply),
                                        'hooks.additional_context', hook_input_provenance())])
                matched = self._read_tail(transcript, cut)
                self._replace_tail(transcript, cut, matched.replace(text.encode(), b'Stop now.', 1))
                for growth in (0, 130):
                    pad(growth)
                    self.assert_incomplete_inputs(inspect())
                    self.assert_mcp_failure(bind())
                    self.assertEqual(self.read_checkpoint(), prior)
                self._replace_tail(transcript, cut, matched)
                self.assert_mcp_success(bind())
                self.assertEqual(self.read_checkpoint()['mode'], 'paused')
                self.assert_complete_inputs(inspect())
                return
            if short:
                checkpoint = self.checkpoint_path()
                bound = checkpoint.read_bytes()
                stored = self.read_checkpoint()
                baseline = stored['originPermissions']
                restart_digest = baseline['restartSha256']
                self.assertRegex(restart_digest, '^[0-9a-f]{64}$')
                if not rebuild_before_seal:
                    cut = transcript.stat().st_size
                    compact()
                    extra = self._read_tail(transcript, cut)
                    marker = b'"turn_attribution": {'
                    self.assertIn(marker, extra)
                    for prop in (b'"client_turn_id": "other", ', b'"client_turn_id": "", ', b'"unknown": null, '):
                        self._replace_tail(transcript, cut, extra.replace(marker, marker + prop, 1))
                        self.assertFalse(inspect().get('latestNativeInputsComplete'), prop)
                        self.assertEqual(checkpoint.read_bytes(), bound)
                    self._truncate_at(transcript, cut)
                    self.next_ordinal -= 6
                baseline['restartSha256'] = '0' * 64
                write_fixture_json(checkpoint, stored)
                invalid = self._sc(call('inspect_task_state', includeNativeInputs=True))['checkpoint']
                self.assertEqual(invalid.get('reason'), 'invalid-native-input-origin-proof')
                store_legacy(stored)
                pad(130)
                at = transcript.stat().st_size
                compact()
                next_turn()
                original = self._read_tail(transcript, at)
                self.assertEqual(bool(inspect().get('latestNativeInputsComplete')), rebuild_before_seal)
                if not rebuild_before_seal:
                    checkpoint.write_bytes(bound)
                saved = self.state_snapshot()
                for field in (b'app_update_resume', permissions['instructions'].encode(), b'ContextCompaction'):
                    self.assertIn(field, original)
                    self._replace_tail(transcript, at, original.replace(field, b'x' * len(field), 1))
                    self.assertFalse(inspect().get('latestNativeInputsComplete'), field)
                    self.assert_unchanged(saved)
                self._replace_tail(transcript, at, original)
                fresh = inspect()
                self.assert_complete_inputs(fresh)
                self.assertEqual([r['turnId'] for r in fresh['records']], [restart, restart, follow])
                follow_contract = dict(contract, unresolved=stored['unresolved'])
                reply = call('manage_task_state', action='bind', epoch=self.receipt_epoch(),
                             expectedRevision=3, **follow_contract)
                self.assertFalse(reply['isError'], self._sc(reply))
                current = self.read_checkpoint()
                self.assertEqual((current['mode'], current['reason'], current['revision']), ('paused', 'Wait for the owner', 4))
                self.assertEqual(current['unresolved'], stored['unresolved'])
                proof = current['nativeInputOriginProof']
                pinned = current.get('originPermissions', {}).get('restartSha256')
                if proof['inputBasis']['source']['turnId'] == restart:
                    self.assertEqual(proof['cursor']['anchorOffset'], stored['nativeInputOriginProof']['cursor']['anchorOffset'])
                    self.assertEqual(pinned, None if rebuild_before_seal else restart_digest)
                else:
                    self.assertEqual(proof['inputBasis']['source']['turnId'], follow)
                    self.assertIsNone(pinned)
                self.assert_complete_inputs(inspect())
            return
        denied = call('manage_task_state', action='bind', epoch=epoch, expectedRevision=2, **contract)
        self.assert_mcp_failure(denied)
        self.assert_unchanged(saved)
        original = self._read_tail(transcript, pos)
        for part, new in ((b'Check what interrupted', b'Retry what interrupted'),
                         (b'"msg_restart"]', b'"msg_unpaired"]'),
                         (b'"inspect": "' + b'b'*40, b'"inspect": "ignored"'),
                         (b'"deadline": "' + b'c'*40, b'"instructions": "ignored"'),
                         (b'"permissions": {"instructions": "' + b'a'*40, b'"permissions": {"instructions": "' + b'e'*40),
                         (b'"diff"', b'"push"')):
            with self.subTest(part=part):
                tampered = original.replace(part, new, 1)
                self.assertNotEqual(original, tampered)
                self._replace_tail(transcript, pos, tampered)
                self.assertNotIn('interruption', inspect())
                self.assert_unchanged(saved)
        actual = [json.loads(line) for line in original.splitlines()]
        changed = dict(rebuilt[1], payload={'full': True, 'state': {'permissions': dict(permissions, instructions='e'*40)}})
        request, reply = self.read_exchange(old, 'old-call')
        reply['payload']['internal_chat_message_metadata_passthrough']['thread_id'] = 'another-thread'
        tools = delta(tools={}, top_level_tools={'local': {'inspect': 'c'*40}})
        unexpected = self.native_message(restart, 'Unpaired', 'persistent_mode.turn_budget', host_input_provenance())
        before = [dict(row, timestamp=actual[0]['timestamp']) for row in (rows[3], settings_frame)]
        drift = [dict(row, ordinal=n) for n, row in enumerate(before + actual, actual[0]['ordinal'])]
        self._replace_tail(transcript, pos, b''.join(json.dumps(r).encode() + b'\n' for r in drift)
            .replace(b'"approval_policy": "never"', b'"approval_policy": "on-request"'))
        self.assertNotIn('interruption', inspect())
        later = actual[-1]['timestamp']
        for index, extra in ((0, [request, reply]), (0, [changed]), (len(actual), [changed]),
                (len(actual), [notice]), (len(actual), [unexpected]),
                (len(actual), [self.deferred_tools(restart), dict(tools, turn_id='other')]),
                (len(actual), [completed_user_input(self.turn_metadata['thread_id'], restart, 'unseen', 'Stop', 1, 2)]),
                (len(actual), [self.native_message(restart, 'Unpaired', 'hooks.additional_context', hook_input_provenance())]),
                (len(actual), [rollout_record('turn_context', dict(context, thread_id='another-thread'))]),
                (len(actual), [start]), (len(actual), [rollout_event('task_complete', turn_id=restart)]),
                (len(actual), [applied_settings(self.turn_metadata['thread_id'], dict(settings, approval_policy='on-request'))])):
            extra = [dict(row, timestamp=actual[index]['timestamp'] if index < len(actual) else later) for row in extra]
            candidate = actual[:index] + extra + actual[index:]
            self._replace_tail(transcript, pos, b''.join(json.dumps(dict(row, ordinal=n)).encode() + b'\n'
                for n, row in enumerate(candidate, actual[0]['ordinal'])))
            with self.subTest(index=index, event=extra[-1]['payload'].get('type', extra[-1]['type'])):
                self.assertNotIn('interruption', inspect())
                self.assert_unchanged(saved)
        self._replace_tail(transcript, pos, original)

        # Only the verified rebuild above can extend the initial 96 MiB span.
        pad(260)
        follow = 'ordinary-followup'
        next_turn('Check the saved result.')
        self.check_restart_reply(call, inspect, contract, directory, old, [follow])

    def check_restart_reply(self, call, inspect, contract, directory, old, replies, abrupt=False):
        current = self.read_receipt()
        ev = inspect()
        self.assert_complete_inputs(ev)
        self.assertEqual([r['turnId'] for r in ev['records']], [old, *replies])
        bound = call('manage_task_state', action='bind', epoch=current['epoch'], expectedRevision=2, **contract)
        self.assertFalse(bound['isError'], self._sc(bound))
        review = self._sc(bound)['observation']['reviewAffectedWork']
        self.assertIn('Review 1 host command prefix directory update ', review)
        self.assertIn(directory['sourceRef'], review)
        checkpoint = self.read_checkpoint()
        self.assertEqual((checkpoint['mode'], checkpoint['revision']), ('paused', 3))
        self.assertEqual(checkpoint['unresolved'][:-1], contract['unresolved'])
        self.assertIn('Codex interrupted' if abrupt else 'Desktop update interrupted', checkpoint['unresolved'][-1])
        if abrupt:
            self.assertIn('No separate interruption notice observed', checkpoint['unresolved'][-1])
        reread = inspect()
        self.assert_complete_inputs(reread)
        # Input before the permissions rebuild still depends on the old origin.
        self.assertEqual([r['turnId'] for r in reread['records']], [old, *replies] if abrupt else replies)

    def test_retained_turn_requires_the_paired_persistent_deadline(self):
        self.check_persistent_deadline(False)

    def test_retained_persistent_root_with_split_mode_and_bundled_directory(self):
        self.check_persistent_deadline(True)

    def test_ordinary_turn_requires_the_paired_persistent_deadline(self):
        self.check_persistent_deadline(True, short=True)

    @staticmethod
    def additional_tool_directory():
        # This host item has producer metadata but no turn_id or content_item_kinds.
        grammar = dict(type='custom', name='edit', description='Edit', format=dict(type='grammar', syntax='lark', definition='start: "edit"'))
        return rollout_item('additional_tools', role='developer', id='catalog',
                             tools=[dict(type='namespace', name='editor', description='Editor', tools=[grammar])])

    def command_report(self, prior, ms):
        return rollout_event('item_completed', thread_id=self.turn_metadata['thread_id'],
            turn_id=prior, started_at_ms=ms-1, completed_at_ms=ms,
            item=dict(type='CommandExecution', id='exec-id', process_id='7', command=['test'],
                cwd='file:///other', parsed_cmd=[], source='unified_exec_startup', status='completed',
                aggregated_output='not an instruction', exit_code=0, duration=dict(secs=0, nanos=1000000)))

    def test_hook_after_confirmed_resume_keeps_the_existing_pause(self):
        contract = output_contract('Review only', 'Keep waiting', unresolved=['Earlier write unresolved'])

        def prepare(case):
            case.assert_bound_and_paused(case.receipt_epoch(), contract, reason='Do not retry')

        _, transcript = self._resume_control_resumed(before=prepare)
        prior = self.read_checkpoint()
        text = 'Correct the amount in the draft. Keep delivery on hold.'
        meta = self.turn_metadata
        self.append_timed_rows([typed_user_text(meta['turn_id'], 'reply', text)])
        self.submit_native_prompt(text, transcript, meta, session=meta['session_id'])
        current, proof = self.preview_with_evidence()
        self.assert_complete_inputs(proof)
        self.assertEqual([row['turnId'] for row in proof['records']], ['current-turn', meta['turn_id']])
        self.assert_mcp_success(self.bind_checkpoint(current['epoch'], prior['revision'], **contract))
        self.assert_paused(self.read_checkpoint(), prior)
        self.assert_complete_inputs(self.input_evidence())

    def test_hook_after_a_late_command_report_keeps_the_previous_owner(self):
        transcript, old, _, settings = self.reviewed_origin()
        _, rows = self.read_current_rollout()
        self.write_rollout(transcript, [dict(r, ordinal=i, timestamp=rows[0]['timestamp']) for i, r in enumerate(rows)])
        contract = output_contract('Review only', 'Keep waiting', unresolved=['Earlier write unresolved'])
        self.assert_bound_and_paused(self.receipt_epoch(), contract, reason='Do not retry')
        call = self.direct_state_caller(timeout=30)
        before = self.read_checkpoint()
        prior = old
        for turn, at in (('middle', 1), ('next', 4)):
            opening = self.ordinary_root_boundary(prior, turn, settings, at)
            if prior != old:
                opening.insert(1, self.command_report(prior, 5000))
            context = rollout_record('turn_context', dict(rows[2]['payload'], turn_id=turn, root_turn_id=turn))
            self.turn_metadata['turn_id'] = turn
            self.append_numbered([*opening, context, typed_user_text(turn, turn + '-item', turn)])
            self.submit_native_prompt(turn, transcript, self.turn_metadata)
            prior = turn
        proof = self.input_snapshot(call)['nativeInputEvidence']
        self.assert_complete_inputs(proof)
        self.assertEqual([r['turnId'] for r in proof['records']], [old, 'middle', 'next'])
        self.assertEqual(self.read_checkpoint(), before)

    def test_visible_start_and_child_root_survive_context_repeats(self):
        transcript, turn, _, _ = self.reviewed_origin()
        _, rows = self.read_current_rollout()
        call = self.direct_state_caller(timeout=30)
        before = self.state_snapshot()

        def check(records, valid=False):
            self.write_rollout(transcript, records)
            proof = self.input_snapshot(call)['nativeInputEvidence']
            self.assertEqual(proof['state'], 'observed' if valid else 'unknown')
            self.assert_unchanged(before)

        for field in ('thread_id', 'turn_id', 'root_turn_id', 'initiating_agent_path', 'attributed_turn'):
            with self.subTest(field=field):
                changed = deepcopy(rows)
                start = changed[1]['payload']
                if field in ('initiating_agent_path', 'attributed_turn'):
                    start['turn_attribution']['turn_id' if field == 'attributed_turn' else field] = 'foreign'
                else:
                    start[field] = 'foreign'
                check(changed)

        # The retained prefix can begin on a child after its opening has left the window.
        first = dict(rows[2], payload=dict(rows[2]['payload'], root_turn_id='parent'))
        repeat = deepcopy(first)
        del repeat['payload']['root_turn_id']
        for owner in (turn, 'parent'):
            with self.subTest(owner=owner):
                reply = dict(rows[3], payload=dict(rows[3]['payload'], root_turn_id=owner))
                check([rows[0], first, repeat, reply, *rows[4:]], owner == 'parent')

    def body_directory_origin(self):
        transcript, turn, model, _ = self.reviewed_origin()
        _, (meta, _, context, user, usage) = self.read_current_rollout()
        meta['payload'].update(cli_version='0.156.0')
        context['payload'].update(current_date='2026-12-22', timezone='UTC')
        start = rollout_event('task_started', turn_id=turn, root_turn_id=turn,
                              collaboration_mode_kind='default', started_at=1)
        body = '\n## Skills\n核对原件\n'
        permission = '<permissions instructions>\r\n只读\r\n</permissions instructions>'
        key = 'internal_chat_message_metadata_passthrough'

        def message(role, kinds, *parts):
            return rollout_item('message', role=role, id=role, content=list(map(input_text, parts)),
                                **{key: dict(turn_id=turn, create_time=1, content_item_kinds=kinds)})

        notice = message('developer', ['host_skills.instructions', 'permissions.instructions'],
                         '<skills_instructions>' + body + '</skills_instructions>', permission)
        env = message('user', ['environments.environment_context'],
                      f'<environment_context>\n  <cwd>{self.work}</cwd>\n  <shell>bash</shell>\n'
                      '  <current_date>2026-12-22</current_date>\n  <timezone>UTC</timezone>\n'
                      '  <filesystem/>\n</environment_context>')
        world = rollout_record('world_state', dict(full=True, state={
            'model': model, 'collaboration_mode': {'model': model, 'mode': 'default'},
            'environments': {'environments': {'local': {'cwd': str(self.work), 'shell': 'bash', 'status': 'available'}},
                             'current_date': '2026-12-22', 'timezone': 'UTC', 'filesystem': '<filesystem/>'},
            'host_skills': {'body': body, 'includeInstructions': True},
            # Codex world-state fragment for the LF form of the permission message above.
            'permissions': {'instructions': 'd8910828aceccfe7164df436cc0b815305de0778',
                            'approved_command_prefixes': []}}))
        return transcript, [dict(r, ordinal=i, timestamp=meta['timestamp']) for i, r in enumerate(
            [meta, start, notice, env, world, context, user, usage])]

    def test_first_paired_skill_and_permission_notice_without_part_metadata(self):
        transcript, base = self.body_directory_origin()
        turn = self.turn_metadata['turn_id']
        session = self.turn_metadata['session_id']
        call = self.direct_state_caller()
        before = self.state_snapshot()
        key = 'internal_chat_message_metadata_passthrough'

        changes = (
            (0, 'payload.cli_version', '0.179.0'),
            (0, 'payload.session_id', 'foreign'),
            (1, 'payload.turn_id', 'other'),
            (2, 'metadata', None),
            (2, f'payload.{key}.content_item_metadata', []),
            (2, f'payload.{key}.content_item_kinds', ['permissions.instructions', 'host_skills.instructions']),
            (2, 'payload.content.1.text', base[2]['payload']['content'][1]['text'].replace('只读', '读写')),
            (2, 'payload.content.0.type', 'output_text'),
            (2, 'payload.role', 'user'),
            (2, f'payload.{key}.content_item_kinds', ['user.text', 'user.text']),
            (3, f'payload.{key}.content_item_kinds', ['user.text']),
            (3, f'payload.{key}.turn_id', 'foreign'),
            (3, 'payload.content.0.text', 'An ordinary user message.'),
            (4, 'payload.full', False),
            (4, 'payload.state.environments.environments.local.cwd', str(self.root)),
            (4, 'payload.state.host_skills.body', base[4]['payload']['state']['host_skills']['body'] + ' '),
            (4, 'payload.state.host_skills.includeInstructions', False),
            (4, 'payload.state.host_skills.entries', {}),
            (4, 'payload.state.permissions.approved_command_prefixes', ['other']),
            (4, 'payload.state.permissions.instructions', '0' * 40),
            (5, 'payload.root_turn_id', 'other'),
            (5, 'payload.collaboration_mode.settings.model', 'other'),
        )
        for index, field, value in changes:
            with self.subTest(row=index, field=field):
                rows = deepcopy(base)
                item = rows[index]
                *path, name = field.split('.')
                for part in path:
                    item = item[int(part) if isinstance(item, list) else part]
                item[name] = value
                self.write_rollout(transcript, rows)
                self.assertEqual(self.input_snapshot(call)['nativeInputEvidence']['state'], 'unknown')
                self.event('SessionEnd', session=session)
                self.assert_unchanged(before)

        # An unrelated start must not hide an intervening user message.
        for start_turn in (turn, 'foreign'):
            for position in (2, 3, 4, 5):
                with self.subTest(start=start_turn, extra_user=position):
                    rows = deepcopy(base)
                    rows[1]['payload']['turn_id'] = start_turn
                    if position == 3:
                        rows[3]['payload'][key]['content_item_kinds'] = ['user.text']
                    else:
                        rows.insert(position, rows[6])
                    self.write_rollout(transcript, [dict(r, ordinal=i) for i, r in enumerate(rows)])
                    self.assertEqual(self.input_snapshot(call)['nativeInputEvidence']['state'], 'unknown')
                    self.event('SessionEnd', session=session)
                    self.assert_unchanged(before)

        for index, extra in ((0, base[0]), (2, base[2]), (3, base[6])):
            with self.subTest(insertion=index):
                rows = list(base)
                rows.insert(index, extra)
                self.write_rollout(transcript, [dict(r, ordinal=i) for i, r in enumerate(rows)])
                self.assertEqual(self.input_snapshot(call)['nativeInputEvidence']['state'], 'unknown')
                self.event('SessionEnd', session=session)
                self.assert_unchanged(before)

        self.write_rollout(transcript, base)
        proof = self.input_snapshot(call)['nativeInputEvidence']
        self.assertEqual(proof['state'], 'observed')
        self.assertTrue(proof['latestNativeInputsComplete'] and proof['latestInputReconciled'])
        receipt, _ = self.raw_receipt()
        self.assertEqual(self.event('SessionEnd', session=session), {})
        self.assertFalse(receipt.exists())

    def test_legacy_directory_rechecked_after_saving_and_long_growth(self):
        transcript, rows = self.body_directory_origin()
        self.write_rollout(transcript, rows)
        contract = output_contract('Keep the result', 'Review the original', unresolved=['Unknown effect'])
        self.assert_bound_and_paused(self.receipt_epoch(), contract, reason='Wait')
        before = self.state_snapshot()
        call = self.direct_state_caller(timeout=25)
        append_assistant_padding(transcript, 135)
        self.assert_complete_inputs(self.input_snapshot(call)['nativeInputEvidence'])
        self.assert_unchanged(before)
        size = transcript.stat().st_size
        skills = rows[4]['payload']['state']['host_skills']
        skills['body'] = skills['body'].replace('Skills', 'SkilLs')
        self.write_rollout(transcript, rows)
        append_assistant_padding(transcript, 135)
        self.assertEqual(transcript.stat().st_size, size)
        self.assertEqual(self.input_snapshot(call)['nativeInputEvidence']['state'], 'unknown')
        self.assert_unchanged(before)

    def attributed_body_directory(self):
        transcript, base = self.body_directory_origin()
        meta, start, notice, env, _, context, *_ = base
        turn = self.turn_metadata['turn_id']
        meta['payload']['cli_version'] = '0.179.0'
        start['payload']['turn_attribution'] = task_started(turn, turn, None)['payload']['turn_attribution']
        for name in ('current_date', 'timezone', 'collaboration_mode'):
            del context['payload'][name]
        key = 'internal_chat_message_metadata_passthrough'
        for sequence, record in enumerate((notice, env), 1):
            record['metadata'] = dict(client_authored=False, history_sequence=sequence, sampled_through_sequence=0)
            parts = [host_input_provenance()]
            if record is notice:
                parts.insert(0, {'provenance': {'type': 'skills'}})
            record['payload'][key]['content_item_metadata'] = parts
        return transcript, base

    def test_first_body_directory_with_part_metadata_requires_both_producers(self):
        transcript, base = self.attributed_body_directory()
        key = 'internal_chat_message_metadata_passthrough'
        before, call = self.state_snapshot(), self.direct_state_caller()
        for index in (2, 3):
            for case in ('absent', 'user', 'wrong source', 'incomplete'):
                with self.subTest(row=index, case=case):
                    rows = deepcopy(base)
                    row = rows[index]
                    if case == 'absent':
                        del row['metadata']
                    elif case == 'user':
                        row['metadata']['client_authored'] = True
                    elif case == 'wrong source':
                        row['payload'][key]['content_item_metadata'][0] = hook_input_provenance()
                    else:
                        del row['payload'][key]['content_item_metadata']
                    self.write_rollout(transcript, rows)
                    self.assertEqual(self.input_snapshot(call)['nativeInputEvidence']['state'], 'unknown')
                    self.assert_unchanged(before)

        for mode in (None, ''):
            rows = deepcopy(base)
            rows[1]['payload']['collaboration_mode_kind'] = mode
            rows[4]['payload']['state']['collaboration_mode']['mode'] = mode
            self.write_rollout(transcript, rows)
            self.event('SessionEnd', session=self.turn_metadata['session_id'])
            self.assert_unchanged(before)
            self.assertEqual(self.input_snapshot(call)['nativeInputEvidence']['state'], 'unknown')

        self.write_rollout(transcript, base)
        self.assert_complete_inputs(self.input_snapshot(call)['nativeInputEvidence'])
        receipt, _ = self.raw_receipt()
        self.event('SessionEnd', session=self.turn_metadata['session_id'])
        self.assertFalse(receipt.exists())

    def _check_saved_directory(self, transcript, rows, size):
        notice = rows[2]['payload']['content'][0]
        skills = rows[4]['payload']['state']['host_skills']
        large = skills['body'] + 'x' * size
        notice['text'] = notice['text'].replace(skills['body'], large)
        skills['body'] = large
        self.write_rollout(transcript, rows)
        original = transcript.read_bytes()
        self.assertGreater(original.index(b'"turn_context"'), 65536)
        contract = output_contract('Keep the result', 'Review the original', unresolved=['Unknown effect'])
        self.assert_bound_and_paused(self.receipt_epoch(), contract, reason='Wait')
        before = self.state_snapshot()
        cursor = self.read_checkpoint()['nativeInputOriginProof']['cursor']
        self.assertEqual(cursor['anchorOffset'], 0)
        self.assertEqual(cursor['prefixSha256'], hashlib.sha256(original).hexdigest())
        call = self.direct_state_caller(timeout=25)
        first, last = original.index(b'Skills'), original.rindex(b'Skills')
        self.assertLess(first, last)
        for growth in (0, 135):
            for change in ((), (first,), (last,), (first, last)):
                with self.subTest(changed=change, growth=growth):
                    data = bytearray(original)
                    for pos in change:
                        data[pos:pos + 6] = b'SkilLs'
                    transcript.write_bytes(data)
                    append_assistant_padding(transcript, growth)
                    evidence = self.input_snapshot(call)['nativeInputEvidence']
                    if change:
                        self.assertEqual(evidence['state'], 'unknown')
                    else:
                        self.assert_complete_inputs(evidence)
                    self.assert_unchanged(before)

    def test_saved_directory_covers_both_originals_beyond_the_header(self):
        self._check_saved_directory(*self.body_directory_origin(), 36 * 1024)

    def test_saved_directory_spans_the_first_tail_chunk(self):
        self._check_saved_directory(*self.attributed_body_directory(), 600 * 1024)

    def test_hook_checks_the_opening_and_the_end_of_its_turn_before_saving(self):
        transcript, turn, _, _ = self.reviewed_origin()
        _, (meta, start, context, user, usage) = self.read_current_rollout()
        call = self.direct_state_caller()
        before = self.state_snapshot()
        contract = output_contract('Check the note', 'Wait for confirmation', unresolved=['Earlier write'])
        directory = [self.deferred_tools(turn), rollout_record('world_state', {'full': False, 'state': {'tools': {}}})]
        skills = self.native_message(turn, 'Updated', 'host_skills.instructions', {'provenance': {'type': 'skills'}})
        dev = self.native_message(turn, 'Guidance', 'generic.developer_instructions',
                                  {'provenance': {'type': 'developer_instructions', 'from_additional_requirements': False}})
        for part in (skills, directory[0]):
            dev['payload']['content'].extend(part['payload']['content'])
            meta_key = 'internal_chat_message_metadata_passthrough'
            for key in ('content_item_kinds', 'content_item_metadata'):
                dev['payload'][meta_key][key].extend(part['payload'][meta_key][key])
        closed = rollout_event('task_complete', turn_id=turn, root_turn_id=turn)
        reopened = task_started('later', 'later', 'composer')
        wrong_mode = dict(start, payload=dict(start['payload'], collaboration_mode_kind='plan'))
        both = rollout_record('world_state', {'full': False, 'state': {'tools': {}, 'host_skills': {'version': 1}}})
        bad_root = dict(directory[1], payload=dict(directory[1]['payload'], root_turn_id='other'))
        wrong = dict(start, payload=dict(start['payload'], thread_id='foreign'))
        changed = dict(context, payload=dict(context['payload'], disabled_plugin_ids=['other']))
        foreign = dict(context, payload=dict(context['payload'], session_id='foreign'))

        def bind():
            return call('manage_task_state', action='bind', epoch=self.receipt_epoch(), expectedRevision=0, **contract)

        def write(opening, tail, owner=turn):
            ctx = dict(context, payload=dict(context['payload'], root_turn_id=owner))
            msg = dict(user, payload=dict(user['payload'], root_turn_id=owner))
            rows = [meta, *opening, ctx, msg, usage, *tail]
            self.write_rollout(transcript, [dict(r, ordinal=i, timestamp=meta['timestamp']) for i, r in enumerate(rows)])

        for label, opening, tail in (
                ('foreign start', [wrong, *directory], []),
                ('different turn', [task_started('other', 'other', 'composer'), *directory], []),
                ('two starts', [wrong, start, *directory], []),
                ('wrong owner', [start, self.deferred_tools('other'), directory[1]], []),
                ('wrong root', [start, bad_root], []),
                ('missing directory', [start, skills], []),
                ('missing section', [start, skills, *directory], []),
                ('mode without settings', [wrong_mode], []),
                ('mixed missing section', [start, dev, directory[1]], []),
                ('bad section', [start, skills, rollout_record('world_state', {'full': False, 'state': {'host_skills': 'stale'}})], []),
                ('foreign settings at EOF', [start], [applied_settings('other', {})]),
                ('foreign later start', [start], [closed, dict(reopened, payload=dict(reopened['payload'], session_id='other'))]),
                ('duplicate close', [start], [closed, closed]),
                ('start then close', [start], [reopened, closed]),
                ('unverified rebuild', [start], [rollout_record('compacted', {}), rollout_record('world_state', {'full': True}), context]),
                ('two notices', [start, skills, skills, both], []),
                ('foreign final', [start], [foreign]), ('corrected', [start], [foreign, context]),
                ('changed back', [start], [changed, context]), ('reopened', [start], [wrong]),
                ('unproved repeat', [start], [context]),
                ('foreign close', [start], [rollout_event('task_complete', turn_id=turn, root_turn_id='other')])):
            with self.subTest(case=label):
                write(opening, tail)
                self.assertEqual(self.input_snapshot(call)['nativeInputEvidence']['state'], 'unknown')
                self.assertTrue(bind()['isError'])
                self.assert_unchanged(before)

        # Agreement between a composer and its message cannot establish a different root.
        for root in ('other', ''):
            write([task_started(turn, root, 'composer')], [], root)
            self.assertTrue(bind()['isError'])
            self.assert_unchanged(before)
        # A send trigger alone has no message or completion. The paired
        # delivery and its first real user input are exercised in ToolStartedInputTests.
        for parent in ('parent', 'other'):
            write([task_started(turn, 'parent', 'app_tool_send_message', parent=parent), *directory], [], 'parent')
            evidence = self.input_snapshot(call)['nativeInputEvidence']
            self.assertEqual(evidence['state'], 'unknown')
            self.assertTrue(bind()['isError'])
            self.assert_unchanged(before)
        for trigger in ('app_tool_create_thread', 'goal'):
            write([task_started(turn, 'parent', trigger, parent='parent'), *directory], [], 'parent')
            self.assertEqual(self.input_snapshot(call)['nativeInputEvidence']['state'], 'observed')
            if trigger != 'goal':
                write([task_started(turn, 'parent', trigger, parent='other')], [], 'parent')
                self.assertTrue(bind()['isError'])
                self.assert_unchanged(before)
        write([start, dev, dict(both, payload=dict(both['payload'], full=True))], [])
        self.assertEqual(self.input_snapshot(call)['nativeInputEvidence']['state'], 'observed')
        write([start, skills, directory[0], both, context], [])
        self.assert_mcp_success(bind())
        self.assertIs(self.input_snapshot(call)['nativeInputEvidence']['latestInputReconciled'], True)

    def test_first_hook_checks_goal_parent_against_visible_predecessor(self):
        for child, parent, agent, valid in (
                (False, None, None, True), (False, 'foreign', None, False), (False, None, 'agent', False),
                (True, 'previous', None, True), (True, 'root', None, False), (True, 'foreign', None, False)):
            with self.subTest(child=child, parent=parent, agent=agent):
                self.assertTrue(self.doCleanups())
                self.setUp()
                transcript, turn, _, _ = self.reviewed_origin()
                _, (meta, _, context, user, usage) = self.read_current_rollout()
                root = 'root' if child else turn
                context['payload']['root_turn_id'] = user['payload']['root_turn_id'] = root
                rows = [meta]
                if child:
                    # A second Goal inherits the root, but its parent is the preceding child.
                    rows.extend([task_started(root, root, 'composer'),
                                 rollout_record('turn_context', dict(context['payload'], turn_id=root)),
                                 rollout_event('task_complete', turn_id=root, root_turn_id=root, error=None),
                                 task_started('previous', root, 'goal', parent=root),
                                 rollout_record('turn_context', dict(context['payload'], turn_id='previous')),
                                 self.goal_context_record(turn='previous'),
                                 rollout_event('task_complete', turn_id='previous', root_turn_id=root, error=None)])
                start = task_started(turn, root, 'goal', parent=parent)
                start['payload']['turn_attribution']['initiating_agent_path'] = agent
                rows.extend([start, context, user, usage])
                self.write_rollout(transcript, [dict(r, ordinal=i, timestamp=meta['timestamp'])
                                                for i, r in enumerate(rows)])
                call = self.direct_state_caller()
                before = self.state_snapshot()
                state = self.input_snapshot(call)['nativeInputEvidence']['state']
                reply = call('manage_task_state', action='bind', epoch=self.receipt_epoch(), expectedRevision=0,
                             **output_contract('Check the note', 'Wait for confirmation'))
                after = self.input_snapshot(call)['nativeInputEvidence']
                expected = 'observed' if valid else 'unknown'
                self.assertEqual((state, reply['isError'], after['state'], self.state_snapshot() != before),
                                 (expected, not valid, expected, valid))
                if valid:
                    self.assertIs(after['latestInputReconciled'], True)
                    self.assertEqual(self.read_checkpoint()['revision'], 1)

    def test_first_hook_checks_settings_start_and_order_as_one_opening(self):
        transcript, turn, _, settings = self.reviewed_origin()
        _, (meta, _, context, user, usage) = self.read_current_rollout()
        applied = applied_settings(self.turn_metadata['thread_id'], settings)
        start = started_root(turn, 'composer', 1)
        call = self.direct_state_caller()
        before = self.state_snapshot()
        contract = output_contract('Observe', 'Keep waiting', unresolved=['Earlier write'])

        def check(opening, valid=False, **override):
            records = [meta, *opening, context, user, usage]
            records = [dict(r, ordinal=i, timestamp=meta['timestamp']) for i, r in enumerate(records)]
            records[-3].update(override)
            self.write_rollout(transcript, records)
            self.assertEqual(self.input_snapshot(call)['nativeInputEvidence']['state'],
                             'observed' if valid else 'unknown')
            if not valid:
                self.assertTrue(call('manage_task_state', action='bind', epoch=self.receipt_epoch(),
                                     expectedRevision=0, **contract)['isError'])
            self.assert_unchanged(before)

        for k, value in (('approval_policy', 'on-request'), ('approvals_reviewer', 'auto'),
                         ('model', 'other'), ('cwd', str(self.root)), ('sandbox_policy', {'type': 'other'})):
            with self.subTest(setting=k):
                other = applied_settings(self.turn_metadata['thread_id'], dict(settings, **{k: value}))
                check([other, start])
        for name, opening, override in (
                ('no start', [applied], {}), ('reversed', [start, applied], {}),
                ('foreign', [applied_settings('other', settings), start], {}),
                ('gap', [applied, start], {'ordinal': 30}),
                ('backwards', [applied, start], {'timestamp': '2019-01-01T00:00:00Z'})):
            with self.subTest(name=name):
                check(opening, **override)
        earlier = rollout_record('token_usage_record', {'turn_id': 'older'})
        superseded = applied_settings(self.turn_metadata['thread_id'], dict(settings, model='earlier'))
        for opening in ([], [start], [applied, start], [earlier, start], [superseded, applied, start]):
            with self.subTest(records=len(opening)):
                check(opening, True)

    def test_binding_checks_the_actual_owner_even_when_prompt_text_matches(self):
        transcript, old, _, settings = self.reviewed_origin()
        _, rows = self.read_current_rollout()
        self.write_rollout(transcript, [dict(r, ordinal=i, timestamp=rows[0]['timestamp']) for i, r in enumerate(rows)])
        contract = output_contract('Review only', 'Check the earlier job', unresolved=['Prior write unresolved'])
        self.assert_bound_and_paused(self.receipt_epoch(), contract, reason='Do not retry')
        prior = self.read_checkpoint()
        call = self.direct_state_caller(timeout=30)
        turn, text = 'next', 'Keep the pause.'
        start = self.ordinary_root_boundary(old, turn, settings, 1)
        tools = [dict(self.additional_tool_directory(),
                      metadata=dict(client_authored=False, history_sequence=1, sampled_through_sequence=1)),
                 rollout_record('world_state', {'full': False, 'state': {'tools': {}}})]
        context = rollout_record('turn_context', dict(rows[2]['payload'], turn_id=turn, root_turn_id=turn))
        self.turn_metadata['turn_id'] = turn
        offset = transcript.stat().st_size
        self.append_numbered([*start, *tools, context, typed_user_text(old, 'item', text)])
        self.submit_native_prompt(text, transcript, self.turn_metadata)
        before = self.state_snapshot()

        def bind():
            return call('manage_task_state', action='bind', epoch=self.receipt_epoch(),
                        expectedRevision=prior['revision'], **contract)

        self.assertTrue(bind()['isError'])
        self.assert_unchanged(before)
        message = typed_user_text(turn, 'item', text)
        def changed_context(**fields):
            return dict(context, payload={**context['payload'], **fields})

        def check(frames, valid=False):
            self._truncate_at(transcript, offset)
            self.append_numbered(frames)
            proof = self.input_snapshot(call)['nativeInputEvidence']
            self.assertEqual(proof['state'], 'observed' if valid else 'unknown')
            if valid:
                self.assertIs(proof['records'][-1]['hookMatched'], True)
            else:
                self.assertTrue(bind()['isError'])
            self.assert_unchanged(before)

        wrong_end = dict(start[0], payload=dict(start[0]['payload'], turn_id='foreign'))
        missing_trigger = started_root(turn, 'composer', 2)
        del missing_trigger['payload']['turn_attribution']['turn_trigger']
        legacy = task_started(turn, turn, 'composer')
        closed = rollout_event('task_complete', turn_id=old, root_turn_id=old, error=None)
        for problem, edge, changes in (
                ('unknown trigger', [*start[:-1], started_root(turn, 'unknown', 2)], {}),
                ('no opening', start[:-1], {}),
                ('no opening, other policy', start[:-1], dict(approval_policy='on-request')),
                ('incomplete opening', [*start[:-1], legacy], {}),
                ('foreign legacy start', [closed, task_started('other', 'other', 'composer')], {}),
                ('foreign legacy end', [rollout_event('task_complete', turn_id='other', root_turn_id=old), legacy], {}),
                ('unknown legacy trigger', [closed, task_started(turn, turn, 'other')], {}),
                ('foreign legacy root', [closed, task_started(turn, old, 'composer')], {}),
                ('foreign start', [*start[:-1], started_root('other', 'composer', 2)], {}),
                ('foreign direct start', [start[0], started_root('other', None, 2)], {}),
                ('unattributed start', [*start[:-1], missing_trigger], {}),
                ('foreign session', start, dict(thread_id='foreign')),
                ('foreign root', start, dict(root_turn_id=old)),
                ('missing end', start[1:], {}),
                ('wrong end', [wrong_end, *start[1:]], {}),
                ('earlier foreign end', [wrong_end, *start], {}),
                ('mismatched policy', start, dict(approval_policy='on-request')),
                ('no end, other policy', start[1:], dict(approval_policy='on-request'))):
            with self.subTest(problem):
                check([*edge, changed_context(**changes), message])
        # A repeat may confirm the opening but cannot replace its owner.
        same = changed_context(thread_id=self.turn_metadata['thread_id'])
        for frames, valid in (
                ([context, context], True), ([same, context], True),
                ([context, changed_context(thread_id='foreign')], False),
                ([context, changed_context(session_id='foreign'), context], False),
                ([context, changed_context(root_turn_id=old)], False),
                ([context, changed_context(approval_policy='on-request')], False),
                ([context, changed_context(disabled_plugin_ids=['other']), context], False),
                ([context, changed_context(source='another'), context], False),
                ([context, dict(context, timestamp='2020-01-01T00:00:00Z')], False),
                ([context, changed_context(model='different'), context], False),
                ([changed_context(turn_id='stray', root_turn_id='stray'), context], False),
                ([changed_context(turn_id='stray', root_turn_id='stray', thread_id='foreign'), context], False)):
            with self.subTest(contexts=[r['payload'] for r in frames]):
                check([*start, *frames, message], valid)
        for thread in ('foreign', self.turn_metadata['thread_id']):
            with self.subTest(retained_thread=thread):
                identity = dict(turn_id=turn, thread_id=thread, message_id='item', role='user')
                retained = dict(message, metadata={'retained_source': {'id': identity}})
                check([*start, context, retained], thread != 'foreign')
        # Text alone can match a Hook. Check each supplied declaration independently.
        for fields, valid in (
                ({}, True), (dict(content_item_kinds=['user.text']), True),
                (dict(content_item_metadata=[{'provenance': {'type': 'user'}}]), True),
                (dict(content_item_metadata=[dict(provenance={'type': 'user'}, turn_id=turn)]), True),
                (dict(content_item_metadata=[dict(provenance={'type': 'user'}, turn_id=old)]), False),
                (dict(content_item_metadata=[dict(provenance={'type': 'user', 'thread_id': 'foreign'})]), False),
                (dict(content_item_kinds=['user.text'],
                      content_item_metadata=[{'provenance': {'type': 'skills'}}]), False),
                *((dict(content_item_kinds=k), False) for k in (
                    None, ['user.image'], [None], [], ['user.text', 'user.text'])),
                *((dict(content_item_metadata=m), False) for m in (None, [], [{}]))):
            with self.subTest(fields=fields):
                reply = rollout_text_message(text, id='item',
                    internal_chat_message_metadata_passthrough=dict(turn_id=turn, **fields))
                check([*start, context, reply], valid)
        self._truncate_at(transcript, offset)
        self.append_numbered([*start, *tools, context, typed_user_text(turn, 'item', text)])
        self.assert_mcp_success(bind())
        self.assert_paused(self.read_checkpoint(), prior)
        current = self.input_snapshot(call)['nativeInputEvidence']['records'][-1]
        self.assertEqual((current['turnId'], current['sourceContextId'], current['hookMatched']), (turn, turn, True))

    def test_skill_directory_belongs_to_the_opening_turn_in_both_readers(self):
        transcript, old, _, settings = self.reviewed_origin()
        _, rows = self.read_current_rollout()
        turn, text = 'next', 'Read the correction.'
        ctx = dict(rows[2]['payload'], collaboration_mode=settings['collaboration_mode'])
        rows[2]['payload'] = ctx
        start = self.ordinary_root_boundary(old, turn, settings, 1)
        end = [rollout_record('turn_context', dict(ctx, turn_id=turn, root_turn_id=turn)), rollout_text_message(text)]
        notice = self.native_message(turn, 'Updated', 'host_skills.instructions', {'provenance': {'type': 'skills'}})
        delta = rollout_record('world_state', {'full': False, 'state': {'host_skills': {'entries': {}}}})
        self.write_rollout(transcript, [dict(r, ordinal=i, timestamp=rows[0]['timestamp']) for i, r in enumerate(rows)])
        contract = output_contract('Review only', 'Check the writer and target', unresolved=['Earlier write in flight'])
        self.assert_bound_and_paused(self.receipt_epoch(), contract, reason='Do not send again')
        call = self.direct_state_caller(timeout=30)
        self.turn_metadata['turn_id'] = turn
        stale = self.native_message(old, 'Updated', 'host_skills.instructions', {'provenance': {'type': 'skills'}})

        def malformed(message, kinds):
            broken = deepcopy(message)
            attrs = broken['payload']['internal_chat_message_metadata_passthrough']
            if kinds is None:
                del attrs['content_item_kinds']
            else:
                attrs['content_item_kinds'] = kinds
            return broken

        budget = self.native_message(turn, 'Limit', 'persistent_mode.turn_budget', host_input_provenance())
        combined = deepcopy(notice)
        deferred = self.deferred_tools(turn)
        stale_tool = self.deferred_tools(old)
        extra = dict(self.additional_tool_directory(),
                     metadata=dict(client_authored=False, history_sequence=1, sampled_through_sequence=1))
        tool_state = rollout_record('world_state', {'full': False, 'state': {'tools': {}}})
        patch = self.native_message(turn, 'Patch', 'tools.incremental_update', host_input_provenance())
        tools = deferred['payload']
        combined['payload']['content'].extend(tools['content'])
        meta = 'internal_chat_message_metadata_passthrough'
        for field in ('content_item_kinds', 'content_item_metadata'):
            combined['payload'][meta][field].extend(tools[meta][field])
        both = deepcopy(delta)
        both['payload']['state']['tools'] = {}

        def invalid_declarations(message):
            value = message['payload'][meta]['content_item_kinds'][0]
            for kinds in ({'0': value}, [[value]], [None], [], [{'0': value}], [' '], [value, None], [value, value]):
                yield start, [malformed(message, kinds)], False

        changed = dict(end[0], payload=dict(end[0]['payload'], approval_policy='on-request'))
        # The same evidence must give the same decision across the size boundary.
        # Keep causal order and control ownership. Ignore physical offsets and padding.
        def decision(proof):
            # An unknown short read can omit the flag. Neither reader may grant release.
            if 'sourceReleaseAllowed' in proof:
                self.assertIs(proof['sourceReleaseAllowed'], False)
            return (proof['state'], proof.get('currentTurnId'), proof.get('latestInputReconciled'),
                    proof.get('latestNativeInputsComplete'),
                    [(r['turnId'], r['promptSha256'], r['hookMatched']) for r in proof.get('records', [])],
                    [(c['turnId'], c['section'], c['controlDisposition']) for c in proof.get('controls', [])])

        baseline = {}
        for long in (False, True):
            if long:
                append_assistant_padding(transcript, 135)
            offset = transcript.stat().st_size
            cases = ((start, [notice, delta], True), (start, [delta], True),
                     (start, [], True), (start[1:], [], False),
                     (self.ordinary_root_boundary(old, turn, settings, 1, direct=True), [], True),
                     (start[1:], None, False),
                     (start, [deferred, tool_state], True),
                     (start, [patch, deferred, tool_state], True),
                     (start, [extra, tool_state], True), (start, [extra, deferred, tool_state], True),
                     (start, [extra], False), (start, [extra, delta], False),
                     (start[1:], [extra], False), (start[::2], [extra], False),
                     (start[:1] + [extra] + start[1:], [], False),
                     ([extra] + start, [], True),
                     (start[1:], [patch], False),
                     (start, [deferred], False), (start, [stale_tool], False),
                     (start[1:], [deferred], False), (start[1:], [deferred, tool_state], False),
                     (start, [deferred, delta], False),
                     (start, [malformed(combined, [None, 'tools.deferred_namespaces'])], False),
                     (start, [notice], False), (start, [delta, delta], False),
                     (start, [notice, notice, delta], False),
                     (start, [combined, both], True), (start, [combined, delta], False),
                     (start, [combined, notice, both], False),
                     (start, [notice, combined, both], False),
                     *invalid_declarations(notice), *invalid_declarations(budget),
                     (start, [malformed(notice, None)], False),
                     (start, [malformed(notice, ['current_time.reminder'])], False),
                     (start[1:], [notice, delta], False), (start[1:], [delta], False),
                     (start[1:], [stale], False),
                     (start[::2], [notice, delta], False), (start, [stale], False),
                     (start[:1] + [notice] + start[1:], [], False),
                     (start[::2], [notice], False), (start, [], True), (start, None, False))
            for case, (opening, frames, valid) in enumerate(cases):
                with self.subTest(case=case, long=long, settings=len(opening), stale=frames in ([stale], [stale_tool]),
                                  frames=[r['payload'].get(meta, {}).get('content_item_kinds', r['payload'].get('type', r['type']))
                                          for r in frames] if frames is not None else 'changed permission'):
                    self.append_numbered([*opening, *frames, *end] if frames is not None else
                                         [*opening, changed, *end[1:]])
                    if not long and opening is start and frames == [notice, delta]:
                        self.submit_native_prompt(text, transcript, self.turn_metadata)
                        before = self.state_snapshot()
                    proof = self.input_snapshot(call)['nativeInputEvidence']
                    if long:
                        self.assertEqual(decision(proof), baseline[case])
                    else:
                        baseline[case] = decision(proof)
                    self.assertEqual(proof['state'], 'observed' if valid else 'unknown', proof['reason'])
                    if valid:
                        self.assertIs(proof['sourceReleaseAllowed'], False)
                        self.assertIs(proof['latestNativeInputsComplete'], True)
                        self.assertEqual(proof['pendingInputs'], [])
                        self.assertEqual([r['turnId'] for r in proof['records']], [old, turn])
                        self.assertEqual([r['turnId'] for r in proof['controls']
                                          if r.get('section') in ('host_skills', 'tools', 'directories')],
                                         [turn] if frames else [])
                self._truncate_at(transcript, offset)
            bad_source = typed_user_text(turn, 'item', text)
            bad_source['payload'][meta]['content_item_metadata'] = [{'provenance': {'type': 'skills'}}]
            foreign = dict(end[0], payload=dict(end[0]['payload'], thread_id='foreign'))
            disabled = dict(end[0], payload=dict(end[0]['payload'], disabled_plugin_ids=['other']))
            omitted = deepcopy(end[0])
            del omitted['payload']['root_turn_id']
            for suffix, valid in (([end[0], bad_source], False), ([end[0], foreign, *end], False),
                                  ([end[0], disabled, *end], False),
                                  ([end[0], changed, *end], False), ([end[0], *end], True),
                                  ([end[0], omitted, end[1]], True),
                                  ([*end, foreign], False), ([*end, foreign, end[0]], False),
                                  ([*end, changed, end[0]], False), ([*end, end[0]], False),
                                  ([*end, omitted], False)):
                with self.subTest(long=long, repeat=suffix[1]['payload']):
                    self.append_numbered([*start, *suffix])
                    proof = self.input_snapshot(call)['nativeInputEvidence']
                    self.assertEqual(proof['state'], 'observed' if valid else 'unknown', proof['reason'])
                    if valid:
                        self.assertIs(proof['records'][-1]['hookMatched'], True)
                        self.assertIs(proof['latestNativeInputsComplete'], True)
                    else:
                        revision = self.read_checkpoint()['revision']
                        result = call('manage_task_state', action='bind', epoch=self.receipt_epoch(),
                                      expectedRevision=revision, **contract)
                        self.assertTrue(result['isError'])
                        self.assert_unchanged(before)
                self._truncate_at(transcript, offset)
            self.assert_unchanged(before)

    def test_first_opening_can_supply_permissions_for_a_later_rebuild(self):
        transcript, turn, _, settings = self.reviewed_origin()
        _, (meta, _, context, user, usage) = self.read_current_rollout()
        applied = applied_settings(self.turn_metadata['thread_id'], settings)
        start = started_root(turn, 'composer', 1)
        rebuilt = self.rebuild_rows(context['payload'], applied, start)
        initial = [meta, applied, start, rebuilt[1], context, user, usage]
        call, before = self.direct_state_caller(), self.state_snapshot()
        for changed in (True, False):
            opening = deepcopy(initial)
            if changed:
                opening[3]['payload']['state']['permissions']['instructions'] = 'other permissions'
            self.write_rollout(transcript, [dict(r, ordinal=i, timestamp=meta['timestamp'])
                                            for i, r in enumerate(opening)])
            self.next_ordinal = len(opening)
            self.append_numbered(rebuilt)
            proof = self.input_snapshot(call)['nativeInputEvidence']
            self.assertEqual(proof['state'], 'unknown' if changed else 'observed', proof['reason'])
            result = call('manage_task_state', action='bind', epoch=self.receipt_epoch(), expectedRevision=0,
                          **output_contract('Check the note', 'Keep waiting'))
            if changed:
                self.assertTrue(result['isError'])
                self.assert_unchanged(before)
            else:
                self.assert_mcp_success(result)

    def _check_full_replay_window(self, call, transcript, padding, rebuilt):
        # Measure from the promoted context, far beyond the session header.
        proof = self.read_checkpoint()['nativeInputOriginProof']
        self.assertEqual(proof['inputBasis']['source']['turnId'], 'middle')
        anchor = proof['cursor']['anchorOffset']
        self.assertGreater(anchor, 65536)
        self.append_numbered([padding] * 127)
        final_row = dict(padding, ordinal=self.next_ordinal, timestamp=rebuilt[-1]['timestamp'])
        self.next_ordinal += 1
        line = json.dumps(final_row).encode() + b'\n'
        trim = transcript.stat().st_size + len(line) - anchor - 32 * 1024 * 1024
        self.assertTrue(0 < trim < 262144)
        with transcript.open('ab') as stream:
            stream.write(line.replace(b'x' * trim, b'', 1))
        self.assertEqual(transcript.stat().st_size - anchor, 32 * 1024 * 1024)
        self.assert_complete_inputs(self.input_snapshot(call)['nativeInputEvidence'])

    def _check_digest_refresh(self, bind, report, contract):
        # No new turn or extra transcript byte separates preservation and refresh.
        report.write_bytes(b'reviewed')
        output = dict(contract['outputs'][0], sha256=hashlib.sha256(report.read_bytes()).hexdigest())
        revised = dict(contract, outputs=[output], revisionReason='Checked the revised report.')
        for revision, attempt in [(2, revised), (3, dict(revised, outputs=[dict(output, sha256='0' * 64)]))]:
            saved = self.state_snapshot()
            refused = bind(revision, attempt)
            self.assertEqual(self._sc(refused)['reason'], 'long-recovery-disposition-required')
            self.assert_unchanged(saved)
            if revision == 2:
                self.assertFalse(bind(2, contract)['isError'])
        refreshed = bind(3, revised)
        self.assertFalse(refreshed['isError'], self._sc(refreshed).get('reason'))
        self.assertEqual(self.read_checkpoint()['outputs'], [output])

    def test_short_checkpoint_keeps_rebuild_evidence_for_the_next_correction(self):
        for before, case in ((True, 'sealed'), (False, 'sealed'), (False, 'opening'),
                             (True, 'after-pause'), (True, 'large-settings'), (False, 'large-settings'),
                             (False, 'plugin-conflict'), (True, 'matching-plugins'), (True, 'digest')):
            with self.subTest(rebuilt_before_save=before, case=case):
                self.assertTrue(self.doCleanups())
                self.setUp()
                transcript, old, _, settings = self.reviewed_origin()
                permissions = {'instructions': 'fixture permissions', 'approved_command_prefixes': []}
                world = rollout_record('world_state', {'full': True, 'state': {'permissions': permissions}})
                _, (meta, _, context, _, usage) = self.read_current_rollout()
                opening = [meta, started_root(old, 'composer', 1), context,
                           typed_user_text(old, 'original', 'Continue this work.'), usage]
                if case == 'opening':
                    opening.insert(2, world)
                elif case != 'after-pause':
                    opening.append(world)
                self.write_rollout(transcript, [dict(r, ordinal=i, timestamp=meta['timestamp'])
                                                for i, r in enumerate(opening)])
                self.next_ordinal = len(opening)
                contract = output_contract('Review the note', 'Leave it on hold', unresolved=['Pending'])
                if case == 'digest':
                    report = self.work / 'report.txt'
                    report.write_bytes(b'first')
                    contract.update(canContinue=True, nextAction='Verify the report')
                    contract['outputs'][0]['sha256'] = hashlib.sha256(report.read_bytes()).hexdigest()
                    self.assert_bound(self.receipt_epoch(), 0, **contract)
                else:
                    self.assert_bound_and_paused(self.receipt_epoch(), contract, reason='Wait')
                if case == 'after-pause':
                    self.append_numbered([world])
                # Exercise both a short and a long replay with an oversized opening.
                long_opening = case == 'large-settings' and before
                padding = rollout_item('message', role='assistant', content='x' * 262144)
                self.append_numbered([padding] * (128 if long_opening else 1))
                boundary = self.ordinary_root_boundary(old, 'middle', settings, 1)
                context = dict(settings, turn_id='middle', root_turn_id='middle')
                settings_row = boundary[1]['payload']
                if case == 'large-settings':
                    settings_row['thread_settings'] = dict(settings, developer_instructions='x' * (64 * 1024))
                if case in ('plugin-conflict', 'matching-plugins'):
                    settings_row['thread_settings'] = dict(settings, disabled_plugin_ids=['fixture'])
                    context['disabled_plugin_ids'] = [] if case == 'plugin-conflict' else ['fixture']
                text = 'Review this draft.'
                self.submit_turn('middle', text, [*boundary, rollout_record('turn_context', context),
                                                  typed_user_text('middle', 'note', text)])
                call = self.direct_state_caller(timeout=30)

                def bind(revision, change):
                    return call('manage_task_state', action='bind', epoch=self.receipt_epoch(),
                                expectedRevision=revision, **change)

                if case == 'plugin-conflict':
                    saved = self.state_snapshot()
                    result = bind(2, contract)
                    self.assertTrue(result['isError'])
                    self.assert_unchanged(saved)
                    continue
                rebuilt = self.rebuild_rows(context, boundary[1], boundary[-1])
                if before:
                    self.append_numbered(rebuilt)
                self.assertFalse(bind(1 if case == 'digest' else 2, contract)['isError'])
                if not before:
                    self.append_numbered(rebuilt)
                self.assert_complete_inputs(self.input_snapshot(call)['nativeInputEvidence'])
                full_window = case == 'digest' or (case == 'sealed' and not before)
                if full_window:
                    self._check_full_replay_window(call, transcript, padding, rebuilt)
                if case == 'digest':
                    self._check_digest_refresh(bind, report, contract)
                    continue
                tail = self.ordinary_root_boundary('middle', 'last', settings, 3)
                correction = 'Correct the title.'
                last = dict(settings, turn_id='last', root_turn_id='last')
                self.submit_turn('last', correction, [*tail, rollout_record('turn_context', last),
                                                       typed_user_text('last', 'fix', correction)])
                self.assert_complete_inputs(self.input_snapshot(call)['nativeInputEvidence'])
                revised = dict(contract, result='Review the corrected title', nextAction='Keep the correction on hold')
                first_long = long_opening or full_window
                if first_long:
                    saved = self.state_snapshot()
                    refused = bind(3, revised)
                    self.assertEqual(self._sc(refused)['reason'], 'long-recovery-disposition-required')
                    self.assert_unchanged(saved)
                    self.assertFalse(bind(3, contract)['isError'])
                changed = bind(4 if first_long else 3, revised)
                self.assertFalse(changed['isError'], self._sc(changed).get('reason'))
                self.assert_complete_inputs(self.input_snapshot(call)['nativeInputEvidence'])
                final = self.read_checkpoint()
                self.assertEqual((final['revision'], final['mode'], final['unresolved']),
                                 (5 if first_long else 4, 'paused', ['Pending']))

    def test_hook_rebuild_checks_the_previous_permissions_and_closing_event(self):
        from copy import deepcopy
        transcript, old, _, settings = self.reviewed_origin()
        permissions = {'instructions': 'fixture permissions', 'approved_command_prefixes': []}
        self.append_numbered([rollout_record('world_state', {'full': True, 'state': {'permissions': permissions}})])
        contract = output_contract('Review only', 'Check the writer and target', unresolved=['Earlier write in flight'])
        self.assert_bound_and_paused(self.receipt_epoch(), contract, reason='Do not send again')
        call = self.direct_state_caller(timeout=30)
        turn, text = 'next', 'Read the correction.'
        boundary = self.ordinary_root_boundary(old, turn, settings, 1)
        context = dict(settings, turn_id=turn, root_turn_id=turn)
        self.submit_turn(turn, text, [*boundary, rollout_record('turn_context', context), rollout_text_message(text)])
        revision, saved = self.read_checkpoint()['revision'], self.state_snapshot()
        offset, first = transcript.stat().st_size, self.next_ordinal
        rebuild = self.rebuild_rows(context, boundary[1], boundary[-1])
        changed = deepcopy(rebuild)
        changed[1]['payload']['state']['permissions']['instructions'] = 'different permissions'
        settings_delta = deepcopy(rebuild)
        settings_delta[3]['payload']['thread_settings']['approval_policy'] = 'on-request'
        delta = rollout_record('world_state', {'full': False, 'state': {'permissions': {}}})
        for case, records in (
                ('permissions', changed), ('policy', settings_delta),
                ('preceding snapshot', [changed[1], *changed]),
                ('changed then restored', [changed[1], rebuild[1], *rebuild]),
                ('preceding delta', [dict(delta, timestamp=rebuild[0]['timestamp']), *rebuild]),
                ('settings changed back', [settings_delta[3], rebuild[3], *rebuild]),
                ('preceding settings', [settings_delta[3], *settings_delta]),
                ('missing settings', rebuild[:3] + rebuild[4:]), ('incomplete', rebuild[:-1]),
                ('complete', rebuild)):
            with self.subTest(case=case):
                self._truncate_at(transcript, offset)
                self.next_ordinal = first
                self.append_numbered(records)
                proof = self.input_snapshot(call)['nativeInputEvidence']
                self.assertEqual(proof['state'], 'observed' if records is rebuild else 'unknown', proof['reason'])
                result = call('manage_task_state', action='bind', epoch=self.receipt_epoch(),
                              expectedRevision=revision, **contract)
                if records is rebuild:
                    self.assert_mcp_success(result)
                    self.assertEqual(self.read_checkpoint()['revision'], revision + 1)
                else:
                    self.assertTrue(result['isError'])
                    self.assert_unchanged(saved)

    def test_persistent_update_after_an_adjacent_root_needs_rebuild_and_real_input(self):
        transcript, old, _, settings = self.reviewed_origin()
        _, rows = self.read_current_rollout()
        settings['reasoning_effort'] = settings['collaboration_mode']['settings']['reasoning_effort'] = 'persistent'
        thread = self.turn_metadata['thread_id']
        applied = applied_settings(thread, settings)
        rows[1:2] = [applied, started_root(old, 'composer', 1)]
        ctx = rows[3]['payload']
        ctx.pop('collaboration_mode')
        ctx['effort'] = 'persistent'
        rows.append(self.workspace_state())
        permissions = rows[-1]['payload']['state']['permissions']
        self.write_rollout(transcript, [dict(row, timestamp=rows[0]['timestamp'], ordinal=i)
                                        for i, row in enumerate(rows)])
        self.next_ordinal = len(rows)
        contract = output_contract('Keep', 'Verify', unresolved=['Existing unknown'])
        self.assert_bound_and_paused(self.receipt_epoch(), contract, reason='Wait')
        self.append_numbered([rollout_item('message', role='assistant', content='x' * 262144)] * 129)
        call = self.direct_state_caller(timeout=30)
        prior, resumed = 'adjacent', 'after-update'

        def inspect():
            return self.input_snapshot(call)['nativeInputEvidence']

        def human(turn, text):
            message = self.native_message(turn, text, 'user.text', {'provenance': {'type': 'user'}})
            done = completed_user_input(thread, turn, 'ui-' + turn, text, 1, 2)
            reply = self.submit_turn(turn, text, [message, done])
            self.append_numbered([self.native_message(turn, hook_context(reply),
                                                       'hooks.additional_context', hook_input_provenance())])

        def delta(**state):
            return rollout_record('world_state', {'full': False, 'state': state})

        self.append_numbered([*self.ordinary_root_boundary(old, prior, settings, 2),
                              rollout_record('turn_context', dict(ctx, turn_id=prior, root_turn_id=prior))])
        human(prior, 'Review the previous result.')
        self.append_numbered([rollout_item('function_call', name='write', call_id='pending', arguments='{}',
                                          internal_chat_message_metadata_passthrough={'turn_id': prior})])
        offset = transcript.stat().st_size
        start = started_root(resumed, 'app_update_resume', 4)
        context = dict(ctx, turn_id=resumed, root_turn_id=resumed)
        notice = self.native_message(resumed,
            "<app_update_resume>The app restarted for an update and interrupted the previous turn. "
            "Continue the user's unfinished task from where it stopped. Check what interrupted actions already did "
            "before retrying them.</app_update_resume>", 'additional_content.app_update_resume', host_input_provenance())
        notice['payload']['id'] = 'msg_review'
        self.append_numbered([applied, start,
            self.native_message(resumed, 'Sessions', 'exec.command_sessions', host_input_provenance()),
            self.native_message(resumed, 'Removed', 'tools.removed_definition', host_input_provenance()),
            self.deferred_tools(resumed), self.deadline_pair(resumed)[0],
            delta(environments={'subagents': ''}, tools={'a': None}, top_level_tools={'local': {'inspect': None}},
                  persistent_turn_budget={'instructions': 'a'*40, 'deadline': 'c'*40}),
            rollout_record('turn_context', context),
            *[self.native_message(resumed, note, 'hooks.additional_context', hook_input_provenance())
              for note in ['Accord task entry: current coordination Skill body supplied by the native Hook.',
                           'Accord: stored task evidence needs recovery reconciliation. '
                           'Read checkpoint status and inspect current user/host authority, prior effects and writer ownership. '
                           'A new native user input enters normally; check previous effects.']],
            notice, delta(additional_context={'app_update_resume': ['d'*40, 'msg_review']}),
            rollout_item('function_call_output', call_id='pending', output='late',
                         internal_chat_message_metadata_passthrough={'turn_id': resumed})])
        rebuilt = self.rebuild_rows(context, applied, start)
        rebuilt[1]['payload']['state']['permissions'] = permissions
        self.append_numbered(rebuilt)
        human(resumed, 'Check without retrying.')
        saved = self.state_snapshot()
        proof = inspect()
        self.assertEqual(proof['state'], 'observed', proof.get('reason'))
        self.assertEqual([r['turnId'] for r in proof['records']], [old, prior, resumed])
        self.assert_complete_inputs(proof)
        review, = [c for c in proof['controls'] if c.get('type') == 'host-interruption']
        self.assertEqual((review['previousTurnId'], review['turnId'], review['businessEffects']),
                         (prior, resumed, 'unverified'))
        self.assertEqual([c['id'] for c in review['unansweredCalls']], ['pending'])
        original = self._read_tail(transcript, offset)
        for index, key, value in [(0, 'thread_id', 'other'), (2, 'role', 'user'), (6, 'state', {'tools': {}}),
                                  (7, 'approval_policy', 'other'), (8, 'role', 'user'),
                                  (10, 'content', [{'type': 'input_text', 'text': 'Retry.'}]),
                                  (11, 'state', {'additional_context': {'app_update_resume': ['d'*40, 'msg_other']}}),
                                  (14, 'state', {'permissions': {}}), (-2, 'turn_id', prior), (-1, 'role', 'user')]:
            with self.subTest(index=index):
                tail = [json.loads(line) for line in original.splitlines()]
                tail[index]['payload'][key] = value
                self._replace_rows(transcript, offset, tail)
                self.assertEqual(inspect()['state'], 'unknown')
        for dropped in [slice(-1, None), slice(-3, None), slice(13, 19)]:
            with self.subTest(dropped=dropped):
                tail = [json.loads(line) for line in original.splitlines()]
                del tail[dropped]
                for i, row in enumerate(tail, tail[0]['ordinal']):
                    row['ordinal'] = i
                self._replace_rows(transcript, offset, tail)
                self.assertEqual(inspect()['state'], 'unknown')
        self._replace_tail(transcript, offset, original)
        self.assert_unchanged(saved)
        result = call('manage_task_state', action='bind', epoch=self.receipt_epoch(), expectedRevision=2, **contract)
        self.assertFalse(result['isError'], self._sc(result).get('reason'))
        state = self.read_checkpoint()
        self.assertEqual((state['mode'], state['unresolved'][:-1]), ('paused', contract['unresolved']))
        self.assertIn(str(review['lastCall']['requestOffset']), state['unresolved'][-1])
        self.assert_complete_inputs(inspect())
        follow = transcript.stat().st_size
        self.append_numbered([self.workspace_state()])
        human(resumed, 'Keep waiting for confirmation.')
        tail = self._read_tail(transcript, follow)
        for change in ('missing', 'changed', 'prefix', 'old-hook', 'no-hook', 'no-completion'):
            with self.subTest(follow=change):
                rows = [json.loads(line) for line in tail.splitlines()]
                if change == 'missing':
                    del rows[0]['payload']['state']['permissions']
                elif change == 'changed':
                    rows[0]['payload']['state']['permissions']['instructions'] = 'Changed'
                elif change == 'prefix':
                    rows[0]['payload'] = delta(permissions={'approved_command_prefixes': [['new']]})['payload']
                elif change == 'old-hook':
                    rows[-1]['payload'] = json.loads(original.splitlines()[-1])['payload']
                elif change == 'no-hook':
                    rows.pop()
                else:
                    rows.pop(-2)
                    rows[-1]['ordinal'] -= 1
                self._replace_rows(transcript, follow, rows)
                self.assertEqual(inspect()['state'], 'unknown')
        self._replace_tail(transcript, follow, tail)
        self.assert_complete_inputs(inspect())
        self.assertEqual(self.read_checkpoint(), state)
        contract['unresolved'] = state['unresolved']
        snapshot, ordinal = self.state_snapshot(), self.next_ordinal
        later = 'ordinary-after-update'
        for bind_first in (False, True):
            with self.subTest(bind_first=bind_first):
                revision = 3
                if bind_first:
                    result = call('manage_task_state', action='bind', epoch=self.receipt_epoch(),
                                  expectedRevision=revision, **contract)
                    self.assert_mcp_success(result)
                    self.assert_paused(self.read_checkpoint(), state)
                    revision += 1
                self.append_numbered([*self.ordinary_root_boundary(resumed, later, settings, 7),
                                      rollout_record('turn_context', dict(ctx, turn_id=later, root_turn_id=later))])
                human(later, 'Check the remaining work.')
                if not bind_first:
                    combined = self._read_tail(transcript, follow)
                    for i in (1, 2, 3):
                        rows = [json.loads(line) for line in combined.splitlines()]
                        del rows[i]
                        for k, row in enumerate(rows, rows[0]['ordinal']):
                            row['ordinal'] = k
                        self._replace_rows(transcript, follow, rows)
                        self.assertEqual(inspect()['state'], 'unknown', i)
                    rows = [json.loads(line) for line in combined.splitlines()]
                    self.assertEqual(rows[4]['payload']['type'], 'task_complete')
                    closed = datetime.fromisoformat(rows[4]['timestamp'])
                    rows[3]['timestamp'] = (closed + timedelta(milliseconds=1)).isoformat()
                    self._replace_rows(transcript, follow, rows)
                    self.assertEqual(inspect()['state'], 'unknown', 'receipt later than closure')
                    self._replace_tail(transcript, follow, combined)
                proof = inspect()
                self.assert_complete_inputs(proof)
                self.assertEqual([r['turnId'] for r in proof['records']][-3:], [resumed, resumed, later])
                result = call('manage_task_state', action='bind', epoch=self.receipt_epoch(),
                              expectedRevision=revision, **contract)
                self.assert_mcp_success(result)
                self.assert_paused(self.read_checkpoint(), state)
                self.assert_complete_inputs(inspect())
                if not bind_first:
                    self._replace_tail(transcript, follow, tail)
                    self.assertEqual(set(snapshot), set(self.state_snapshot()))
                    for name, data in snapshot.items():
                        (self.state / name).write_bytes(data)
                    self.turn_metadata['turn_id'], self.next_ordinal = resumed, ordinal

    def check_persistent_deadline(self, split, short=False):
        transcript, old, _, settings = self.reviewed_origin()
        _, rows = self.read_current_rollout()
        settings['collaboration_mode']['settings']['reasoning_effort'] = 'persistent'
        ctx = rows[2]['payload']
        ctx.update(effort='persistent', collaboration_mode=settings['collaboration_mode'])
        applied = dict(settings, reasoning_effort='persistent')
        turn, text = 'new-root', 'Check the result.'
        boundary = self.ordinary_root_boundary(old, turn, applied, 1)
        refresh = self.native_message(turn, 'Updated', 'host_skills.instructions', {'provenance': {'type': 'skills'}})

        def notice(root):
            return self.native_message(root, 'Updated', 'persistent_mode.turn_budget', host_input_provenance())

        def directory(**values):
            return rollout_record('world_state', {'full': False, 'state': values})

        budget = notice(turn)
        skills = {'entries': {}}
        deadline = {'instructions': 'a' * 40, 'deadline': 'b' * 40}
        delta = directory(host_skills=skills, persistent_turn_budget=deadline)
        budget_dir = directory(persistent_turn_budget=deadline)
        changes = [refresh, budget, delta]
        keys = [b'persistent_mode.turn_budget', b'host_skills.instructions', b'b' * 40, b'persistent_turn_budget']
        if split:
            ctx.pop('collaboration_mode')
            rows[1:2] = [applied_settings(self.turn_metadata['thread_id'], applied), started_root(old, 'composer', 1),
                         notice(old), budget_dir]
            rows = [dict(row, ordinal=i, timestamp=rows[0]['timestamp']) for i, row in enumerate(rows)]
            bundle = deepcopy(refresh)
            p = bundle['payload']
            p['content'].insert(0, input_text('<command_sessions>none</command_sessions>'))
            meta = p['internal_chat_message_metadata_passthrough']
            meta['content_item_kinds'].insert(0, 'exec.command_sessions')
            meta['content_item_metadata'].insert(0, host_input_provenance())
            combined = directory(**delta['payload']['state'], environments={'subagents': 'agents'})
            changes = [bundle, budget, combined]
            keys.extend((b'exec.command_sessions', b'subagents', b'collaboration_mode_kind', b'skills"}'))
        self.write_rollout(transcript, rows)

        def rebuild(context, start):
            self.append_numbered(self.rebuild_rows(context, boundary[1], start))

        if split and not short:
            for _ in range(3):
                rebuild(ctx, rows[2])
        contract = output_contract('Keep the result', 'Review the original', unresolved=['Unknown effect'])
        self.assert_bound_and_paused(self.receipt_epoch(), contract, reason='Wait')
        if split:
            self.assertIn('originOpening', self.read_checkpoint())
        else:
            self.assertNotIn('originOpening', self.read_checkpoint())
        call = self.direct_state_caller(timeout=25)
        if not short:
            append_assistant_padding(transcript, 135)
        start = transcript.stat().st_size
        self.append_numbered([*boundary, *changes,
            rollout_record('turn_context', dict(ctx, turn_id=turn, root_turn_id=turn)), rollout_text_message(text)])
        self.turn_metadata['turn_id'] = turn
        source = '\\\\?\\' + str(transcript).swapcase() if split and os.name == 'nt' else transcript
        self.submit_native_prompt(text, source, self.turn_metadata)
        original = self._read_tail(transcript, start)
        before = self.state_snapshot()
        if split:
            self.assertEqual(original.count(b'read-only'), 2)
            self._replace_tail(transcript, start, original.replace(b'read-only', b'workspace-write', 1))
            self.assert_incomplete_inputs(self.input_snapshot(call)['nativeInputEvidence'])
            self._replace_tail(transcript, start, original)
            with transcript.open('rb') as f:
                pos, line = len(f.readline()), f.readline()
            foreign = json.loads(line)
            foreign['payload']['session_id'] = 'other'
            bad = json.dumps(foreign, separators=(',', ':')).encode()
            self.assertLess(len(bad), len(line))
            self._rw_at(transcript, pos, bad.ljust(len(line)-1) + b'\n')
            self.assert_incomplete_inputs(self.input_snapshot(call)['nativeInputEvidence'])
            self._rw_at(transcript, pos, line)
        for key in keys:
            with self.subTest(key=key):
                self.assertEqual(original.count(key), 1)
                self._replace_tail(transcript, start, original.replace(key, b'?' + key[1:]))
                failed = self.input_snapshot(call)
                if short:
                    self.assertEqual(failed['nativeInputEvidence']['state'], 'unknown')
                else:
                    self.assertEqual(failed['nativeInputEvidence']['reason'], 'native-input-current-turn-conflict')
                self.assert_unchanged(before)
        stamp = datetime.now(timezone.utc).isoformat()
        model = self.native_message(turn, '<model_instructions>Updated</model_instructions>', 'model.instructions',
                                    host_input_provenance())
        mode = self.native_message(turn, 'Enabled', 'persistent_mode.instructions', host_input_provenance())
        skill_dir = directory(host_skills=skills)
        full = directory(model={'instructions': 'a' * 40}, host_skills=skills, persistent_turn_budget=deadline)
        enabled = directory(persistent_mode={'instructions': 'a' * 40}, persistent_turn_budget=deadline)
        encoded = [json.loads(row) for row in original.splitlines()]
        extra = []
        if split:
            def sessions(value):
                return directory(**combined['payload']['state'], command_sessions={'sessions': {'7': value}})
            extra = [([bundle, budget, delta], False), ([refresh, budget, combined], False),
                     ([bundle, combined], False), ([bundle, budget, sessions(None)], True),
                     ([bundle, budget, sessions({'permission': True})], False)]
        for frames, valid in (
            ([], True),
            ([budget, budget_dir], True),
            ([budget], False),
            ([budget_dir], False),
            ([notice(old)], False),
            ([notice(old), budget_dir], False),
            ([dict(budget, metadata={})], False),
            ([budget, budget, budget_dir], False),
            ([budget, budget_dir, budget], False),
            (self.deadline_pair(turn), False),
            *extra,
            ([refresh, refresh, skill_dir], False),
            ([refresh, refresh, budget, delta], False),
            ([refresh, skill_dir, budget, budget_dir], True),
            ([budget, budget_dir, refresh, skill_dir], True),
            ([model, refresh, budget, full], True),
            ([mode, budget, enabled], True),
            ([refresh, budget, budget_dir], False),
            ([model, refresh, budget, delta], False),
            ([mode, budget, budget_dir], False),
            ([budget, budget_dir, budget, budget_dir], False),
        ):
            changed = [*encoded[:3], *frames, *encoded[-2:]]
            raw = b''.join(json.dumps(dict(row, timestamp=stamp, ordinal=i)).encode() + b'\n'
                           for i, row in enumerate(changed, encoded[0]['ordinal']))
            self._replace_tail(transcript, start, raw)
            proof = self.input_snapshot(call)['nativeInputEvidence']
            self.assertEqual(proof['state'], 'observed' if valid else 'unknown', proof['reason'])
            self.assertEqual(bool(proof.get('latestNativeInputsComplete')), valid)
            if valid:
                self.assertEqual([r['turnId'] for r in proof['records']], [old, turn])
                if frames:
                    self.assertEqual(proof['controls'][-1]['turnId'], turn)
            if short and frames == [budget, budget_dir]:
                self.assertEqual(self.input_snapshot(call)['nativeInputEvidence'], proof)
                self._replace_tail(transcript, start, raw[:raw.index(b'"persistent_turn_budget"')])
                self.assertEqual(self.input_snapshot(call)['nativeInputEvidence']['state'], 'unknown')
        self.assert_unchanged(before)
        self._replace_tail(transcript, start, original)
        if split and not short:
            rebuild(encoded[-2]['payload'], boundary[-1])
            self.append_numbered(self.deadline_pair(turn))
            self.append_context_usage(888)
        result = call('manage_task_state', action='bind', epoch=self.receipt_epoch(), expectedRevision=2, **contract)
        self.assert_mcp_success(result)
        self.assertEqual(self.read_checkpoint()['mode'], 'paused')
        self.assertIn('Unknown effect', self.read_checkpoint()['unresolved'])
        current = self.read_checkpoint()
        proof = current['nativeInputOriginProof']
        if split and proof['inputBasis']['source']['turnId'] == turn:
            opening = current['originOpening']
            self.assertGreater(opening['offset'], start)
            size = proof['cursor']['anchorOffset'] - opening['offset']
            with transcript.open('rb') as stream:
                stream.seek(opening['offset'])
                self.assertEqual(hashlib.sha256(stream.read(size)).hexdigest(), opening['sha256'])
            pos = start + original.index(b'b' * 40)
            saved = self._rw_at(transcript, pos, b'c')
            try:
                self.assert_incomplete_inputs(self.input_snapshot(call)['nativeInputEvidence'])
                self.assertEqual(self.read_checkpoint(), current)
            finally:
                self._rw_at(transcript, pos, saved)
        if split and not short:
            self.assertEqual(proof['inputBasis']['source']['turnId'], turn)
            status = self._sc(call('inspect_task_state', includeNativeInputs=True, includeContext=True))
            self.assertEqual(status['context']['lastResponseTokens'], 888)
            # The new cursor starts after these notices. Recheck them on short reads.
            before = self.state_snapshot()
            for key in (b'collaboration_mode_kind', b'exec.command_sessions', b'subagents'):
                pos = start + original.index(key)
                saved = self._rw_at(transcript, pos, b'?')
                try:
                    self.assert_incomplete_inputs(self.input_snapshot(call)['nativeInputEvidence'])
                    self.assert_unchanged(before)
                finally:
                    self._rw_at(transcript, pos, saved)
        observed = self.input_snapshot(call)
        ev = observed['nativeInputEvidence']
        self.assert_complete_inputs(ev)
        if split and short:
            # The next Hook may select a saved locator without moving the
            # checkpoint. Only the old cursor owns the old opening.
            locator = current['nextNativeInputOrigin']
            self.assertNotIn('pairedOpening', locator)
            self.assertEqual(locator['inputBasis']['source']['turnId'], turn)
            next_turn = 'later-root'
            later = dict(ctx, turn_id=next_turn, root_turn_id=next_turn, collaboration_mode=applied['collaboration_mode'])
            self.submit_turn(next_turn, 'Keep the pause.', [
                *self.ordinary_root_boundary(turn, next_turn, applied, 2),
                rollout_record('turn_context', later), rollout_text_message('Keep the pause.')])
            self.assertEqual(self.read_checkpoint(), current)
            evidence = self.input_snapshot(call)['nativeInputEvidence']
            self.assert_complete_inputs(evidence)
            self.assertEqual(evidence['cursor']['anchorOffset'], locator['cursor']['anchorOffset'])

    def check_successor_rebuild(self, transcript, evidence, turn, settings):
        size, ordinal = transcript.stat().st_size, self.next_ordinal
        context = dict(turn_id=turn, root_turn_id=turn, **settings)
        applied = applied_settings(self.turn_metadata['thread_id'], settings)
        rows = self.rebuild_rows(context, applied, started_root(turn, 'composer', 2))
        # An unchanged late snapshot cannot undo an intervening permission change.
        append_assistant_padding(transcript, 150)
        interrupted = transcript.stat().st_size
        self.append_timed_rows([rollout_record('world_state', {'full': True, 'state': {'permissions': {
            'instructions': 'changed permissions', 'approved_command_prefixes': []}}})])
        self.append_numbered(rows)
        append_assistant_padding(transcript, 240)
        try:
            self.assertEqual(evidence()['reason'], 'native-input-current-turn-conflict')
            with transcript.open('rb') as stream:
                stream.seek(interrupted)
                at = interrupted + stream.readline().index(b'changed permissions')
            self._rw_at(transcript, at, b'fixture permissions')
            self.assert_complete_inputs(evidence())
        finally:
            self._truncate_at(transcript, size)
            self.next_ordinal = ordinal

    def paused_growth(self, pending='Unknown effect'):
        transcript, old, _, settings = self.reviewed_origin()
        contract = output_contract('Keep the result', 'Review the original', unresolved=[pending])
        self.assert_bound_and_paused(self.receipt_epoch(), contract, reason='Wait')
        call = self.direct_state_caller(timeout=25)

        def bind(epoch, revision):
            return call('manage_task_state', action='bind', epoch=epoch, expectedRevision=revision, **contract)

        return transcript, old, settings, call, bind

    def test_two_inputs_before_binding_the_next_ordinary_turn(self):
        _, old, settings, _, bind = self.paused_growth()
        self.submit_turn('new', 'First', [*self.ordinary_root_boundary(old, 'new', settings, 1),
            rollout_record('turn_context', dict(turn_id='new', root_turn_id='new', **settings)), rollout_text_message('First')])
        self.submit_turn('new', 'Second', [rollout_text_message('Second')])
        self.assert_mcp_success(bind(self.receipt_epoch(), 2))

    def test_verified_in_turn_supplements_before_the_next_root_are_not_lost(self):
        transcript, old, settings, call, bind = self.paused_growth()
        append_assistant_padding(transcript, 80)
        self.assert_mcp_success(bind(self.receipt_epoch(), 2))
        before = self.read_checkpoint()
        append_assistant_padding(transcript, 324)
        self.append_numbered([rollout_item('message', role='assistant', content='Working.')])
        owner = {'provenance': {'type': 'user'}}
        first = transcript.stat().st_size
        self.submit_turn(old, 'Keep the dates.', [self.native_message(old, 'Keep the dates.', 'user.text', owner)])
        photo = self.wrapped_png(self.png_fixture(), text='Check these dates.')
        photo['internal_chat_message_metadata_passthrough'] = {
            'turn_id': old, 'content_item_kinds': ['user.text', 'user.text', 'user.image', 'user.text'],
            'content_item_metadata': [owner] * 4}
        self.submit_turn(old, photo['content'][0]['text'], [rollout_record('response_item', photo)])
        gap = transcript.stat().st_size
        self.append_numbered([rollout_item('message', role='assistant', content='Checking.')])
        close = transcript.stat().st_size
        turn, text = 'adjacent', 'Review the corrections.'
        self.submit_turn(turn, text, [*self.ordinary_root_boundary(old, turn, settings, 1),
            rollout_record('turn_context', dict(turn_id=turn, root_turn_id=turn, **settings)),
            self.native_message(turn, text, 'user.text', owner)])
        epoch = self.receipt_epoch()
        tail = self._read_tail(transcript, first)
        for field in ['timestamp', 'ordinal', 'turn_id', 'content_item_metadata']:
            self.assertIn(f'"{field}"'.encode(), tail)
            self._replace_tail(transcript, first, tail.replace(f'"{field}"'.encode(), b'"missing"', 1))
            blocked = self._sc(bind(epoch, 3))
            self.assertEqual(blocked.get('nativeInputDiagnostic', {}).get('readerReason', blocked['reason']),
                             'native-input-current-turn-conflict', field)
            self.assertEqual(self.read_checkpoint(), before)
        self._replace_tail(transcript, first, tail[:gap - first] + tail[close - first:])
        blocked = self._sc(bind(epoch, 3))
        self.assertEqual(blocked.get('nativeInputDiagnostic', {}).get('readerReason', blocked['reason']),
                         'native-input-evidence-changed')
        self.assertEqual(self.read_checkpoint(), before)
        self._replace_tail(transcript, first, tail)
        checked = self.review_captured_media(call, bind, epoch, 3)
        self.assertEqual(self.read_checkpoint(), before)
        result = bind(checked, 3)
        self.assert_mcp_success(result)
        final = self.read_checkpoint()
        self.assert_paused(final, before, turn)
        snapshot = self.input_snapshot(call)
        self.assertTrue(snapshot['currentInputReconciled'])
        self.assert_complete_inputs(snapshot['nativeInputEvidence'])

    def test_pre_growth_image_proof_resumes_after_a_long_in_turn_reply(self):
        transcript, old, _, call, bind = self.paused_growth()
        append_assistant_padding(transcript, 160)
        photo = self.wrapped_png(self.png_fixture(), text='Review this image.')
        self.submit_turn(old, photo['content'][0]['text'], [rollout_record('response_item', photo)])
        epoch = self.review_captured_media(call, bind, self.receipt_epoch(), 2)
        reply = bind(epoch, 2)
        self.assert_mcp_success(reply)
        prior = self.read_checkpoint()
        # A dev.15 proof has no separate locator for the reviewed Hook.
        self.assertEqual(set(prior['nativeInputOriginProof']),
                         {'schema', 'epoch', 'sessionId', 'cwd', 'inputBasis', 'inputSha256', 'cursor'})
        prior.pop('originWindow', None)
        write_fixture_json(self.checkpoint_path(), prior)
        append_assistant_padding(transcript, 244)
        self.submit_turn(old, 'Keep the original.', [rollout_text_message('Keep the original.')])
        reply = bind(self.receipt_epoch(), 3)
        self.assert_mcp_success(reply)
        snapshot = self.input_snapshot(call)
        self.assertTrue(snapshot['currentInputReconciled'])
        self.assert_complete_inputs(snapshot['nativeInputEvidence'])

    def test_image_review_does_not_silently_drop_pause(self):
        transcript, turn, _, _ = self.reviewed_origin()
        self.assert_bound(self.receipt_epoch(), 0, **output_contract("Draft", "Verify"))
        photo = self.wrapped_png(self.png_fixture(), text="Hold this.")
        self.submit_turn(turn, "Hold this.", [rollout_record("response_item", photo)])
        call = self.direct_state_caller()
        def pause(epoch, revision):
            return call("manage_task_state", action="pause", epoch=epoch, expectedRevision=revision, reason="Hold")
        epoch = self.receipt_epoch()
        before = self.read_checkpoint()
        self.assertIn("retry pause", self._sc(pause(epoch, 1))["recoveryHint"])
        append_assistant_padding(transcript, 160)
        self.assertIn("Pause was not saved", self._sc(pause(epoch, 1))["recoveryHint"])
        self.assertEqual(self.read_checkpoint(), before)
        fresh = self.review_captured_media(call, pause, epoch, 1)
        self.assert_mcp_success(pause(fresh, 1))
        self.assert_paused(self.read_checkpoint(), before)

    def test_paused_in_turn_image_rebind_keeps_both_seals_and_source_parts(self):
        transcript, old, _, call, bind = self.paused_growth()
        append_assistant_padding(transcript, 80)
        self.assert_mcp_success(bind(self.receipt_epoch(), 2))
        append_assistant_padding(transcript, 324)
        photo = self.wrapped_png(self.png_fixture(), text='Check this photo.')
        self.submit_turn(old, photo['content'][0]['text'], [rollout_record('response_item', photo)])
        before = self.read_checkpoint()
        epoch = self.review_captured_media(call, bind, self.receipt_epoch(), 3)
        self.assertEqual(self.read_checkpoint(), before)
        reply = bind(epoch, 3)
        self.assert_mcp_success(reply)
        snapshot = self.input_snapshot(call)
        self.assertTrue(snapshot['currentInputReconciled'])
        evidence = snapshot['nativeInputEvidence']
        self.assert_complete_inputs(evidence)
        self.check_png(call, evidence, epoch)
        self.submit_turn(old, 'Keep it paused.', [rollout_text_message('Keep it paused.')])
        after = bind(self.receipt_epoch(), 4)
        self.assert_mcp_success(after)
        current = self.read_checkpoint()
        self.assert_paused(current, before)

    def test_same_turn_followups_preserve_the_first_seal_until_an_adjacent_root(self):
        transcript, old, settings, call, bind = self.paused_growth()

        def inspect():
            return self.input_snapshot(call)

        append_assistant_padding(transcript, 192)
        self.assert_mcp_success(bind(self.receipt_epoch(), 2))
        first = self.read_checkpoint()
        seal = first['nativeInputOriginProof']['cursor']
        pad = append_assistant_padding(transcript, 212)
        self.assertGreater(transcript.stat().st_size - seal['anchorOffset'], 96 * 1024 * 1024)
        for revision, message in enumerate(['Keep the pause.', 'Also check the dates.'], 3):
            self.submit_turn(old, message, [rollout_text_message(message)])
            before = self.state_snapshot()
            snapshot = inspect()
            self.assertFalse(snapshot['currentInputReconciled'])
            evidence = snapshot['nativeInputEvidence']
            self.assert_complete_inputs(evidence)
            self.assert_unchanged(before)
            reply = bind(self.receipt_epoch(), revision)
            self.assert_mcp_success(reply)
            current = self.read_checkpoint()
            self.assertEqual((current['revision'], current['mode'], current['unresolved']),
                             (revision + 1, 'paused', first['unresolved']))
            self.assertTrue(inspect()['currentInputReconciled'])

        self.assertEqual(current['originWindow']['seal']['cursor'], seal)
        changed = deepcopy(current)
        changed['originWindow']['seal']['cursor']['endOffset'] += 1
        self.check_invalid_origin(call, changed)
        end = transcript.stat().st_size
        original = self._rw_at(transcript, pad, b'Z')
        self.assertEqual(inspect()['nativeInputEvidence']['reason'], 'native-input-evidence-changed')
        self._rw_at(transcript, pad, original)
        append_assistant_padding(transcript, 178)
        self.assertGreater(transcript.stat().st_size - seal['endOffset'], 96 * 1024 * 1024)
        self.assertEqual(inspect()['nativeInputEvidence']['reason'], 'native-input-recovery-range-exceeded')
        self.assertEqual(self.read_checkpoint(), current)
        self._truncate_at(transcript, end)
        turn, message = 'next-root', 'Finish the review.'
        self.submit_turn(turn, message, [*self.ordinary_root_boundary(old, turn, settings, 1),
            rollout_record('turn_context', dict(turn_id=turn, root_turn_id=turn, **settings)),
            rollout_text_message(message)])
        reply = bind(self.receipt_epoch(), 5)
        self.assert_mcp_success(reply)
        self.assertGreater(self.read_checkpoint()['nativeInputOriginProof']['cursor']['anchorOffset'], end)
        self.assertTrue(inspect()['nativeInputEvidence']['latestNativeInputsComplete'])

    def check_invalid_origin(self, call, changed):
        checkpoint = self.checkpoint_path()
        saved = checkpoint.read_bytes()
        try:
            write_fixture_json(checkpoint, changed)
            failed = self._sc(call('inspect_task_state', includeNativeInputs=True))['checkpoint']
            self.assertEqual(failed.get('reason'), 'invalid-native-input-origin-proof')
        finally:
            checkpoint.write_bytes(saved)

    def test_long_active_turn_rechecks_seal_before_advancing_to_an_adjacent_root(self):
        self.check_long_active_turn(rebind=False)

    def test_same_turn_rebind_preserves_a_rebuild_beyond_the_first_seal(self):
        self.check_long_active_turn(rebind=True)

    def check_long_active_turn(self, *, rebind):
        transcript, old, _, settings = self.reviewed_origin()
        thread = self.turn_metadata['thread_id']
        _, rows = self.read_current_rollout()
        rows[1].update(started_root(old, 'composer', 1))
        self.write_rollout(transcript, rows)
        applied = applied_settings(thread, settings)
        permissions = {'instructions': 'fixture permissions', 'approved_command_prefixes': []}
        self.append_numbered([applied, rollout_record('world_state', {'full': True, 'state': {'permissions': permissions}})])
        epoch = self.receipt_epoch()
        contract = output_contract('Keep the result', 'Review the original', unresolved=['Unknown effect'])
        self.assert_bound_and_paused(epoch, contract, reason='Wait')
        call = self.direct_state_caller(timeout=25)

        def bind(revision):
            return call('manage_task_state', action='bind', epoch=self.receipt_epoch(),
                        expectedRevision=revision, **contract)

        def evidence():
            return self.input_snapshot(call)['nativeInputEvidence']

        pad = append_assistant_padding(transcript, 192)
        self.assert_mcp_success(bind(2))
        sealed = self.read_checkpoint()
        cursor = sealed['nativeInputOriginProof']['cursor']
        append_assistant_padding(transcript, 244)
        end = transcript.stat().st_size
        limit = 96 * 1024 * 1024
        self.assertGreater(end - cursor['anchorOffset'], limit)
        if not rebind:
            self.assert_complete_inputs(evidence())
            self.assert_mcp_failure(bind(3))  # No oversized replacement of the same seal.
            append_assistant_padding(transcript, 150)
            self.assertGreater(transcript.stat().st_size - cursor['endOffset'], limit)
            self.assertEqual(evidence()['reason'], 'native-input-recovery-range-exceeded')
            self._truncate_at(transcript, end)
        rebuilt = self.rebuild_rows(rows[2]['payload'], applied, rows[1])
        self.append_numbered(rebuilt)
        frames = self._read_tail(transcript, end).replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        self._replace_tail(transcript, end, frames)
        rebuild_end = transcript.stat().st_size
        if rebind:
            message = 'Keep the pause.'
            self.submit_turn(old, message, [rollout_text_message(message)])
            self.assert_mcp_success(bind(3))
            current = self.read_checkpoint()
            self.assertEqual(current['originWindow']['seal']['cursor'], cursor)
            self.assertGreater(current['nativeInputOriginProof']['cursor']['endOffset'], rebuild_end)
            self.assert_paused(current, sealed)
        saved = self.state_snapshot()
        # Exactly 96 MiB after the final CRLF. One extra byte needs another complete rebuild.
        overhead = len(json.dumps(rollout_item('message', role='assistant', content='')).encode()) + 1
        reply_bytes = transcript.stat().st_size - rebuild_end
        append_assistant_padding(transcript, 383, width=limit // 384 - overhead)
        append_assistant_padding(transcript, 1, width=limit // 384 - overhead - reply_bytes)
        self.assertEqual(transcript.stat().st_size - rebuild_end, limit)
        result = evidence()
        self.assert_complete_inputs(result)
        with transcript.open('ab') as stream:
            stream.write(b'\n')
        self.assertEqual(evidence()['reason'], 'native-input-recovery-range-exceeded')
        self.assert_unchanged(saved)
        if rebind:
            return
        turn, text = 'adjacent', 'Continue the review.'
        next_start = rebuild_end + limit // 2
        self._truncate_at(transcript, next_start)
        directory = rollout_record('world_state', {'full': False, 'state': {'tools': {}}})
        user = {'provenance': {'type': 'user'}}
        received = self.submit_turn(turn, text, [*self.ordinary_root_boundary(old, turn, settings, 1),
            self.deferred_tools(turn), self.native_message(turn, 'Tool update.', 'tools.incremental_update',
                                                        {'provenance': {'type': 'tool', 'namespace': 'tool_search'}}),
            directory, rollout_record('turn_context', dict(turn_id=turn, root_turn_id=turn, **settings)),
            self.native_message(turn, text, 'user.text', user)])
        tail = self._read_tail(transcript, next_start).replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        self._replace_tail(transcript, next_start, tail)
        millis = rebuilt[-1]['payload']['completed_at_ms']
        field = f'"completed_at_ms": {millis}'.encode()
        offset = end + frames.index(field) + len(field) - 1
        original = self._rw_at(transcript, offset, b'9' if field[-1:] == b'0' else b'0')
        self.assertEqual(evidence()['reason'], 'native-input-current-turn-conflict')
        self._rw_at(transcript, offset, original)
        before = self.state_snapshot()
        original = self._rw_at(transcript, pad, b'y')
        self.assertEqual(evidence()['reason'], 'native-input-evidence-changed')
        self.assert_mcp_failure(bind(3))
        self._rw_at(transcript, pad, original)
        self.assert_complete_inputs(evidence())
        self.assert_unchanged(before)
        receipt = self.read_receipt()
        self.assert_mcp_success(bind(3))
        state = self.read_checkpoint()
        self.assertEqual((state['revision'], state['mode'], state['unresolved']), (4, 'paused', sealed['unresolved']))
        self.assertEqual(self.read_receipt(), receipt)
        proof = state['nativeInputOriginProof']
        self.assertEqual(proof['inputBasis']['source']['turnId'], turn)
        anchor = proof['cursor']['anchorOffset']
        self.assertGreater(anchor, end)
        self.assertEqual(proof['cursor']['prefixSha256'], hashlib.sha256(self._read_tail(transcript, anchor)).hexdigest())
        self.assert_complete_inputs(evidence())

        changed = deepcopy(state)
        changed['originPermissions']['digest'] = '0' * 64
        self.check_invalid_origin(call, changed)
        self.check_successor_rebuild(transcript, evidence, turn, settings)
        # The new anchor must also support an interruption of this root.
        new, follow = 'resumed', 'Retain the earlier result.'
        self.submit_turn(new, follow, [
            completed_user_input(thread, turn, 'ui-user', text, 1, 2),
            *self.interrupted_turn(turn, hook_context(received), settings, 1000),
            started_root(new, 'resume_interrupted_task', 4), self.deferred_tools(new), directory,
            rollout_record('turn_context', dict(turn_id=new, root_turn_id=new, **settings)),
            *self.read_exchange(new, 'before-new-input'), self.native_message(new, follow, 'user.text', user)])
        photo = self.wrapped_png(self.png_fixture(), text='Read current PNG.')
        self.submit_turn(new, photo['content'][0]['text'], [rollout_record('response_item', photo)])
        self.review_captured_media(call, lambda epoch, revision: bind(revision), self.receipt_epoch(), 4)
        interruption = self._sc(bind(4))['observation']['interruptedTurn']
        self.assertEqual((interruption['previousTurnId'], interruption['turnId']), (turn, new))
        state = self.read_checkpoint()
        self.assertEqual((state['revision'], state['mode'], state['unresolved']), (5, 'paused', sealed['unresolved']))

        def check_owner():
            snapshot = evidence()
            self.assert_complete_inputs(snapshot)
            self.assertIn(new, [c['turnId'] for c in snapshot['controls'] if c.get('section') == 'tools'])

        check_owner()
        append_assistant_padding(transcript, 135)
        check_owner()

    test_over_budget_origin_can_renew_sealed_prefix_then_bind = attachment_case('renew-origin')
    test_reviewed_image_keeps_the_renewed_origin_for_binding = attachment_case('renew-image')
    test_over_budget_origin_rejects_an_unanswered_call_at_the_only_cut = attachment_case('renew-unanswered')

    def test_remote_opening_and_review_consume_the_same_retained_capacity(self):
        transcript, turn, _, settings = self.reviewed_origin()
        _, rows = self.read_current_rollout()
        rows[2]['payload'].pop('collaboration_mode')
        rows[2]['payload']['effort'] = 'persistent'
        settings['reasoning_effort'] = settings['collaboration_mode']['settings']['reasoning_effort'] = 'persistent'
        # Move an intact, verifiable opening beyond the initial header.
        rows[1:2] = [rollout_item('message', role='assistant', content='x' * 70000),
                     applied_settings(self.turn_metadata['thread_id'], settings),
                     started_root(turn, 'composer', 1)]
        self.write_rollout(transcript, [dict(row, ordinal=i, timestamp=rows[0]['timestamp'])
                                         for i, row in enumerate(rows)])
        contract = output_contract('Keep the result', 'Review the original')
        self.assert_bound(self.receipt_epoch(), 0, **contract)
        state = self.read_checkpoint()
        anchor = state['nativeInputOriginProof']['cursor']['anchorOffset']
        self.assertGreater(state['originOpening']['offset'], 64 * 1024)
        self.assertGreater(anchor, state['originOpening']['offset'])
        limit = anchor + (32 << 20) - (128 << 10)
        # A small last response would otherwise appear to fit in the
        # 128 KiB already reserved for the header and the opening.
        self.append_origin_padding(limit - transcript.stat().st_size - 4096, transcript)
        self.append_context_usage(4100)
        self.append_context_usage(4200)
        self.append_origin_padding(limit - transcript.stat().st_size - 1, transcript)
        call = self.direct_state_caller(timeout=25)
        before = self.state_snapshot()
        def inspect(**opts):
            return self._sc(call('inspect_task_state', includeContext=True, **opts))
        near = inspect()
        self.assertLess(near['context']['responseSpanSourceBytes'], 128 * 1024)
        assessment = self.context_assessment(near)
        for remaining, decision, reason in (
            (1, 'prepare-handoff', 'response-span-would-exhaust-input-verification-window'),
            (0, 'preserve-recovery', 'input-verification-window-full'),
            (-1, 'preserve-recovery', 'native-input-recovery-range-exceeded'),
        ):
            with self.subTest(remaining=remaining):
                view = inspect(contextAssessment=assessment)
                context = view['context']
                result = view['contextAssessment']
                self.assertEqual((result['decision'], result['reasons']), (decision, [reason]))
                if remaining < 0:
                    self.assertEqual(context['reason'], reason)
                else:
                    self.assertEqual(context['inputVerificationRemainingBytes'], remaining)
                self.assertFalse(result['sourceReleaseAllowed'])
            with transcript.open('ab') as stream: stream.write(b'\n')
        self.assert_unchanged(before)

    def reviewed_origin(self):
        self.native_context(v2=True)
        self.next_ordinal = 200
        transcript, rows = self.read_current_rollout()
        old_turn, model = self.turn_metadata['turn_id'], self.turn_metadata['model']
        settings = {
            'model': model, 'cwd': str(self.work),
            'collaboration_mode': {'mode': 'default', 'settings': {'model': model}},
            'approval_policy': 'never', 'approvals_reviewer': 'user',
            'permission_profile': {'type': 'managed'}, 'sandbox_policy': {'type': 'read-only'},
        }
        rows[2]['payload'].update(root_turn_id=old_turn, **settings)
        self.write_rollout(transcript, rows)
        return transcript, old_turn, model, settings

    def append_numbered(self, rows):
        numbered = [dict(row, ordinal=i) for i, row in enumerate(rows, self.next_ordinal)]
        self.next_ordinal += len(rows)
        return self.append_timed_rows(numbered)

    def submit_turn(self, turn, prompt, rows):
        transcript = self.append_numbered(rows)
        self.turn_metadata['turn_id'] = turn
        return self.submit_native_prompt(prompt, transcript, self.turn_metadata)

    def review_captured_media(self, call, bind, epoch, revision, total_expected=1):
        held = self._sc(bind(epoch, revision))
        self.assertEqual(held['reason'], 'native-input-content-coverage-unknown', held)
        media = held['nativeInputEvidence']
        self.assertEqual(len(media['enrichments']), total_expected, media)
        for record in media['enrichments']:
            for index in range(len(record['parts'])):
                opened = call('read_task_input', sourcePart=source_part(media, record, index), expectedReceiptEpoch=epoch)
                self.assert_mcp_success(opened)
        reply = call('manage_task_state', action='reconcile-input', epoch=epoch,
                     expectedRevision=revision, evidenceCursor=media['cursor'])
        self.assert_mcp_success(reply)
        return self._sc(reply)['observation']['epoch']

    def workspace_state(self):
        return rollout_record('world_state', {'full': True, 'state': {
            'environments': dict(timezone='UTC', filesystem='<filesystem/>', subagents='<agent name="/root/a" />'),
            'permissions': {'instructions': 'Read the workspace.', 'approved_command_prefixes': []},
        }})

    def ordinary_root_boundary(self, previous, turn, settings, completed_at, *, direct=False):
        closed = rollout_event('task_complete', turn_id=previous, root_turn_id=previous, completed_at=completed_at)
        start = started_root(turn, None if direct else 'composer', completed_at + 1)
        if direct:
            return [closed, start]
        return [closed, applied_settings(self.turn_metadata['thread_id'], settings), start]

    def interrupted_turn(self, turn, notice, settings, duration_ms):
        return [
            self.native_message(turn, notice, 'hooks.additional_context', hook_input_provenance()),
            rollout_event('token_count', info=None, rate_limits=None),
            *self.guidance_pair(turn),
            self.native_message(turn, 'Interrupted.', 'generic.turn_aborted', host_input_provenance()),
            rollout_event('turn_aborted', turn_id=turn, root_turn_id=turn, reason='interrupted',
                          started_at=2, completed_at=3, duration_ms=duration_ms),
            applied_settings(self.turn_metadata['thread_id'], settings),
        ]

    def read_exchange(self, turn, call_id, output='ok'):
        ref = dict(call_id=call_id, internal_chat_message_metadata_passthrough={'turn_id': turn})
        return (rollout_item('function_call', name='read', arguments='{}', **ref),
                rollout_item('function_call_output', output=output, **ref))

    def check_reviewed_attachment_next_turn(self, variant='composer'):
        eq, isT, isF, ain, anin, agt, sc = self.assertEqual, self.assertTrue, self.assertFalse, self.assertIn, self.assertNotIn, self.assertGreater, self._sc
        ckpt, rcpt, rr, sub_np = self.read_checkpoint, self.read_receipt, rollout_record, self.submit_native_prompt
        renewal = variant.startswith('renew-')
        single_update = variant == 'single-update'
        unbound_review = variant.startswith('reviewed-unbound-')
        interrupt_variant = variant in ('ordinary-interrupt', 'reviewed-unbound-interrupt')
        multiple = variant in ('multiple', 'ordinary-interrupt') or single_update or unbound_review
        transcript, old_turn, model, settings = self.reviewed_origin()
        initial = self.native_input_preview()
        contract = output_contract(
            'Keep the existing result', 'Continue after checking the current input',
            output='result.txt', unresolved=['Retain the preceding unknown effect'])
        if multiple:
            contract['unresolved'].extend(f'Prior unknown {n}' for n in range(30))
            if interrupt_variant:
                contract['unresolved'].append('Another independent unknown')
            contract['unresolved'] = [note.ljust(2048, '.') for note in contract['unresolved']]
        self.assert_bound(initial['epoch'], 0, **contract)
        revision = 1
        if multiple or renewal:
            self.assert_pause_applied(initial['epoch'], revision, reason='Wait for the owner')
            revision += 1
        photo = self.wrapped_png(self.png_fixture(), text='Review this original image.')
        sub_np(photo['content'][0]['text'], transcript, self.turn_metadata)
        self.append_timed_rows([rr('response_item', photo)])
        original = rcpt()
        first_padding = append_assistant_padding(transcript, 132)
        call = self.direct_state_caller(timeout=25)
        mts = lambda **kw: call('manage_task_state', **kw)

        def bind(epoch, revision):
            return mts(action='bind', epoch=epoch, expectedRevision=revision, **contract)

        def seal(revision, epoch=None):
            result = bind(rcpt()['epoch'] if epoch is None else epoch, revision)
            isF(result['isError'], sc(result))
            return ckpt()

        def root_context(turn):
            return rr('turn_context', dict(turn_id=turn, root_turn_id=turn, **settings))

        submit_turn = self.submit_turn
        ws_full = self.workspace_state()
        env, permissions = (ws_full['payload']['state'][key] for key in ('environments', 'permissions'))
        if unbound_review:
            self.append_timed_rows([dict(ws_full, ordinal=199)])
        reviewed_epoch = self.review_captured_media(call, bind, original['epoch'], revision)
        before = seal(revision, reviewed_epoch)
        if variant == 'late-old-input':
            self.submit_native_text('A further instruction in the earlier turn.')
        if multiple and not unbound_review:
            self.append_timed_rows([ws_full])
            prompt = 'Keep the reviewed contract.'
            self.append_timed_rows([dict(rollout_text_message(prompt), ordinal=199)])
            sub_np(prompt, transcript, self.turn_metadata)
            before = seal(before['revision'])
        direct = variant.startswith('app-server')

        def root_boundary(previous, turn, completed_at=1):
            return self.ordinary_root_boundary(previous, turn, settings, completed_at, direct=direct)

        producer = dict(client_authored=False, history_sequence=1, sampled_through_sequence=1)
        user = {'provenance': {'type': 'user'}}

        message = self.context_message

        host_metadata = dict(producer, model_search_state='unused')

        if variant == 'renew-unanswered':
            self.append_timed_rows([rollout_item('function_call', call_id='still-pending', name='write', arguments='{}')])
        if unbound_review or interrupt_variant:
            native_message = self.native_message
            catalog = self.deferred_tools
            directory = rr('world_state', {'full': False, 'state': {'tools': {}}})
        if variant == 'reviewed-unbound-ordinary':
            mid, tail_turn = 'unbound-ordinary-mid', 'next-user-turn'
            for prev, cur, body in [(old_turn, mid, 'Run intermediate unbound check.'), (mid, tail_turn, 'Continue verified paused task.')]:
                submit_turn(cur, body, [*root_boundary(prev, cur), catalog(cur), directory, root_context(cur), native_message(cur, body, 'user.text', user)])
            saved = seal(before['revision'])
            eq((saved['mode'], len(saved['unresolved']), saved['unresolved']),  ('paused', len(before['unresolved']), before['unresolved']))
            return
        if interrupt_variant:
            interrupted, resumed = 'ordinary-source', 'interrupted-resume'
            prompt, first, second = 'Inspect the input.', 'Retain the earlier result.', 'Also retain its source.'
            start_offset = transcript.stat().st_size
            received = submit_turn(interrupted, prompt, [*root_boundary(old_turn, interrupted), catalog(interrupted),
                directory, root_context(interrupted), native_message(interrupted, prompt, 'user.text', user)])
            notice = hook_context(received)
            thread = self.turn_metadata['thread_id']
            complete = completed_user_input(thread, interrupted, 'ui-user', prompt, 1, 2)
            start = started_root(resumed, 'resume_interrupted_task', 4)
            submit_turn(resumed, first, [complete,
                *self.interrupted_turn(interrupted, notice, settings, 1000),
                start, catalog(resumed), directory, root_context(resumed),
                *self.read_exchange(resumed, 'before-new-input', 'retained'),
                native_message(resumed, first, 'user.text', user)])
            submit_turn(resumed, second, [native_message(resumed, second, 'user.text', user)])
            epoch = rcpt()['epoch']
            original = self._read_tail(transcript, start_offset)

            for index, field, value, reason in [
                (3, 'role', 'user', 'native-input-current-turn-conflict'),
                (8, 'content', [input_text('Missing receipt.')], 'native-input-update-unproven'),
                (9, 'type', 'unrecognized_control', 'native-input-update-unproven'),
                (13, 'root_turn_id', 'another-root', 'native-input-control-needs-reconciliation'),
                (15, 'root_turn_id', 'child-root', 'native-input-update-unproven'),
                (18, 'approval_policy', 'on-request', 'native-input-update-unproven'),
                (19, 'type', 'unrecognized_work', 'native-input-update-unproven'),
                (21, 'content', [input_text('Uncaptured input.')], 'native-captured-input-prefix-mismatch')]:
                rows = [json.loads(row) for row in original.splitlines()]
                rows[index]['payload'][field] = value
                self._replace_rows(transcript, start_offset, rows)
                denial = sc(bind(epoch, before['revision']))
                eq(denial.get('nativeInputDiagnostic', {}).get('readerReason', denial.get('reason')), reason)
                eq(ckpt(), before)
            rows = [json.loads(row) for row in original.splitlines()]
            rows[9].update(rollout_item('function_call', call_id='unsettled', name='write',
                internal_chat_message_metadata_passthrough={'turn_id': interrupted}))
            self._replace_rows(transcript, start_offset, rows)
            eq(sc(bind(epoch, before['revision']))['reason'], 'interrupted-effect-review-capacity-exceeded')
            eq(ckpt(), before)
            if unbound_review:
                rerouted = [json.loads(row) for row in original.splitlines()]
                rerouted[9] = {**rollout_event('model_rerouted', from_model=model, to_model='sol-fallback', reason='capacity'),    'ordinal': rerouted[9]['ordinal']}
                self._replace_rows(transcript, start_offset, rerouted)
                rd = sc(bind(epoch, before['revision']))
                eq(rd.get('nativeInputDiagnostic', {}).get('readerReason', rd.get('reason')), 'native-input-current-turn-conflict', rd)
                eq(ckpt(), before)
            self._replace_tail(transcript, start_offset, original)
            following, next_prompt = 'following-root', 'Continue to preserve the pause.'

            def submit_following():
                submit_turn(following, next_prompt, [
                    *root_boundary(resumed, following, completed_at=5), catalog(following), directory,
                    root_context(following), rollout_text_message(next_prompt)])

            if unbound_review:
                submit_following()
                epoch = rcpt()['epoch']
            outcome = bind(epoch, before['revision'])
            isF(outcome['isError'], sc(outcome))
            recovered = sc(outcome)['observation']['interruptedTurn']
            eq((recovered['previousTurnId'], recovered['turnId'], recovered['businessEffects']),  (interrupted, resumed, 'no-tool-execution-observed'))
            saved = ckpt()
            eq((saved['mode'], saved['unresolved'], saved['outputs']), ('paused', before['unresolved'], before['outputs']))
            eq(saved['epoch'], epoch)
            if not unbound_review:
                submit_following()
                next_state = seal(saved['revision'])
                eq((next_state['mode'], next_state['unresolved']), ('paused', saved['unresolved']))
            return
        edge_offsets = []
        for n in range(2 if multiple or variant == 'renew-origin' else 1):
            edge_offsets.append(transcript.stat().st_size)
            turn = f'ordinary-root-{n}'
            boundary = root_boundary(old_turn, turn)
            if variant == 'app-server':
                boundary[:0] = self.guidance_pair(old_turn)
            if variant == 'composer':
                boundary.extend([dict(message(turn, 'Installed skills.', 'host_skills.instructions', {'provenance': {'type': 'skills'}}, 'developer'), metadata=producer), rr('world_state', {'full': False, 'state': {'host_skills': {'version': 1}}})])
            if variant == 'app-server-changed-permissions':
                settings = {**settings, 'approval_policy': 'on-request'}
            prompt = f'Continue in {turn}.'
            boundary.extend([root_context(turn), rollout_text_message(prompt)])
            if n == 0 and multiple:
                boundary.extend(self.guidance_pair(turn, host_metadata))
            if n == 1 and multiple:
                date = self.environment_context_payload(turn)
                date['content'][0]['text'] = ('<environment_context>\n  <current_date>2026-12-03</current_date>\n'
                    f"  <timezone>UTC</timezone>\n  {env['filesystem']}\n  <subagents>\n    {env['subagents']}\n  </subagents>\n</environment_context>")
                date_metadata = host_metadata if single_update else producer
                boundary.extend([dict(rr('response_item', date), metadata=date_metadata), rr('world_state', {'full': False, 'state': {'environments': {'current_date': '2026-12-03'}}}), rollout_text_message('Confirmed.')])
            submit_turn(turn, prompt, boundary)
            if variant == 'composer':
                submit_turn(turn, 'Confirmed.', [*self.guidance_pair(turn), rollout_text_message('Confirmed.')])
            old_turn = turn
            if n == 0 and variant == 'renew-origin':
                before = seal(before['revision'])
            if n == 1 and multiple:
                sub_np('Confirmed.', transcript, self.turn_metadata)
        if multiple:
            if single_update:
                before = seal(before['revision'])
            edge_offsets.append(transcript.stat().st_size)
            updated = 'desktop-restart-root'
            prompt = 'Continue after the update.'
            update_text = ("<app_update_resume>Codex Desktop restarted for an update and interrupted the previous turn. "
                "Continue the user's unfinished task from where it stopped.</app_update_resume>")
            notice = message(updated, update_text, 'additional_content.app_update_resume', host_input_provenance(), 'developer')
            human = message(updated, prompt, 'user.text', user, 'user')
            start = started_root(updated, 'app_update_resume', 3)
            locator = {'call_id': 'issued', 'internal_chat_message_metadata_passthrough': {'turn_id': old_turn}}
            rows = [rollout_item('function_call', name='read', **{**locator, 'call_id': 'unanswered'}),
                rollout_item('custom_tool_call', name='exec', **locator),
                rollout_item('custom_tool_call_output', output='Script running with cell ID g1:1', **locator),
                applied_settings(self.turn_metadata['thread_id'], settings),
                start, rr('world_state', {'full': False, 'state': {'environments': {'subagents': ''}, 'host_skills': {'body': 'updated'}, 'tools': {}, 'top_level_tools': {}}}),
                root_context(updated),
                dict(notice, metadata=producer), human]
            if single_update:
                rows.insert(-1, rr('world_state', {'full': True, 'state': {'permissions': permissions}}))
            restart_ordinal = self.next_ordinal
            submit_turn(updated, prompt, rows)
        current = rcpt()
        anin(reviewed_epoch, [item['epoch'] for item in current['nativeInputs']])
        anin('nativeInputReconciliation', current)
        agt(transcript.stat().st_size -
                           before['nativeInputOriginProof']['cursor']['anchorOffset'], 32 * 1024**2)
        if multiple:
            # Each case changes one native record after the designated boundary.
            changes = [
                (0, b'"text": "Retain the sources."', b'"text": "Delete the sources."', 'control-unrecognized'),
                (1, b'"approval_policy": "never"', b'"approval_policy": "on-request"', 'current-turn-conflict'),
                (1, b'<timezone>UTC', b'<timezone>EST', 'control-unrecognized'),
                (1, b'"current_date": "2026-12-03"', b'"current_date": "2026-12-01"', 'control-unrecognized'),
                (1, b'"type": "read-only"', b'"type": "disabled"', 'current-turn-conflict'),
                (2, b'additional_content.app_update_resume', b'additional_content.forged_notice', 'update-unproven'),
                (2, b'"subagents": ""', b'"permission": "new"', 'update-unproven'),
            ]
            if single_update:
                changes = [(2, f'"ordinal": {restart_ordinal + 2}'.encode(),    f'"ordinal": {restart_ordinal + 1}'.encode(), 'update-unproven'),    (2, b'Read the workspace.', b'Read the project.', 'current-turn-conflict'),    (2, b'"call_id": "unanswered", ', b'', 'update-unproven'),    (2, b'"call_id": "issued"', b'"call_id": null', 'update-unproven'),    (2, b'"call_id": "unanswered"', b'"call_id": "' + b'x' * 201 + b'"', 'update-unproven')]
            checkpoint_bytes = self.checkpoint_path().read_bytes()
            for edge, old, new, reason in changes:
                at = edge_offsets[edge]
                original = self._read_tail(transcript, at)
                ain(old, original)
                self._replace_tail(transcript, at, original.replace(old, new, 1))
                attempt = bind(current['epoch'], before['revision'])
                isT(attempt['isError'], (old, ckpt()['revision']))
                denied = sc(attempt)
                eq((denied['effect'], denied['reason']), ('not-requested', 'native-input-' + reason))
                eq(self.checkpoint_path().read_bytes(), checkpoint_bytes)
                self._replace_tail(transcript, at, original)
        if single_update:
            restored = bind(current['epoch'], before['revision'])
            isF(restored['isError'], restored)
            return
        if multiple:
            full = {**contract, 'unresolved': [*contract['unresolved'], 'One more independent unknown'.ljust(2048, '.')]}
            denied = mts(action='bind', epoch=current['epoch'], expectedRevision=before['revision'], **full)
            eq(sc(denied)['reason'], 'interrupted-effect-review-capacity-exceeded')
            eq(ckpt(), before)
        resumed = bind(current['epoch'], before['revision'])
        if variant in ('late-old-input', 'app-server-changed-permissions'):
            isT(resumed['isError'])
            refusal = sc(resumed)
            eq(refusal.get('nativeInputDiagnostic', {}).get('readerReason', refusal['reason']),  'native-input-current-turn-conflict', refusal)
            eq(ckpt(), before)
            return
        isF(resumed['isError'], sc(resumed))
        if renewal:
            saved = ckpt()
            rev = saved['revision']
            append_assistant_padding(transcript, 260)
            fresh_turn = 'after-sealed-range'
            boundary = root_boundary(turn, fresh_turn, completed_at=3)
            prompt = 'Review the new input with prior effects retained.'
            new_input = (rr('response_item', self.wrapped_png(self.png_fixture(), text=prompt))
                         if variant == 'renew-image' else rollout_text_message(prompt))
            submit_turn(fresh_turn, prompt, [*boundary, root_context(fresh_turn), new_input])
            receipt = rcpt()
            epoch = receipt['epoch']
            if variant == 'renew-origin':
                refusal = sc(bind(epoch, rev))
                eq(refusal.get('nativeInputDiagnostic', {}).get('readerReason', refusal.get('reason')), 'native-input-recovery-range-exceeded', refusal)
                self.check_renewal_guards(mts, epoch, saved, first_padding, task_started('later-root', 'later-root', 'composer'))
                eq(ckpt(), saved)
            renewed = mts(action='renew-input-origin', epoch=epoch, expectedRevision=rev)
            if variant == 'renew-unanswered':
                isT(renewed['isError'])
                eq(ckpt(), saved)
                return
            isF(renewed['isError'], sc(renewed))
            relocated = ckpt()
            eq(relocated['epoch'], saved['epoch'])
            eq(rcpt(), receipt)
            self.assert_moved_origin(saved, relocated)
            if variant == 'renew-image':
                epoch = self.review_captured_media(call, bind, epoch, rev + 1)
            else:
                cursor = relocated['nativeInputOriginProof']['cursor']
                original = self._rw_at(transcript, cursor['endOffset'] - 2, b'X')
                isT(bind(epoch, rev + 1)['isError'])
                self._rw_at(transcript, cursor['endOffset'] - 2, original)
                with transcript.open('r+b') as s:
                    s.seek(-1, 2); tail = s.read(1); s.truncate(s.tell() - 1)
                isT(bind(epoch, rev + 1)['isError'])
                with transcript.open('ab') as s:
                    s.write(tail)
                held = transcript.with_suffix('.original')
                transcript.rename(held)
                shutil.copyfile(held, transcript)
                try:
                    isT(bind(epoch, rev + 1)['isError'])
                finally:
                    held.replace(transcript)
            eq(ckpt(), relocated)
            rebound = seal(rev + 1, epoch)
            eq((rebound['mode'], rebound['reason']), ('paused', 'Wait for the owner'))
            eq(rebound['unresolved'], saved['unresolved'])
            reread = self.input_snapshot(call)
            isT(reread['nativeInputEvidence']['latestNativeInputsComplete'])
            if variant == 'renew-origin':
                return
            next_turn = 'next-ordinary-root'
            later = 'Continue the existing paused contract.'
            rows = [*root_boundary(fresh_turn, next_turn, completed_at=5), root_context(next_turn), rollout_text_message(later)]
            submit_turn(next_turn, later, rows)
            eq(seal(rebound['revision'])['unresolved'], saved['unresolved'])
            return
        def refresh_controls():
            proof = self.input_snapshot(call)['nativeInputEvidence']
            isT(proof['latestNativeInputsComplete'], proof)
            isF(proof['sourceReleaseAllowed'])
            isT(proof['records'][-1]['hookMatched'])
            eq(proof['records'][-1]['promptSha256'], rcpt()['promptSha256'])
            return [c for c in proof['controls'] if c.get('section') in ('agents_md', 'environments') and c.get('messageSourceRef')]

        if multiple:
            controls = refresh_controls()
            eq([c['section'] for c in controls], ['agents_md', 'environments'])
            notice = sc(resumed)['observation']['reviewAffectedWork']
            for key in ('messageSourceRef', 'messageSha256', 'sourceRef', 'recordSha256'):
                for control in controls:
                    ain(control[key], notice)
        elif variant in ('composer', 'app-server'):
            refresh, = refresh_controls()
            eq(refresh['section'], 'agents_md')
        state = ckpt()
        eq((state['revision'], state['epoch']), (before['revision'] + 1, current['epoch']))
        eq(state['unresolved'][:-1] if multiple else state['unresolved'], before['unresolved'])
        eq(state['outputs'], before['outputs'])

        if multiple:
            interruption = sc(resumed)['observation']['interruptedTurn']
            eq((interruption['previousTurnId'], interruption['turnId']), (old_turn, updated))
            eq(interruption['businessEffects'], 'unverified')
            missing, = interruption['unansweredCalls']
            ain(str(missing['requestOffset']), state['unresolved'][-1])
            eq(state['mode'], 'paused')
            for source in (interruption['startRef'], interruption['messageSourceRef'], str(interruption['lastCall']['replyOffset'])):
                ain(source, state['unresolved'][-1])
            del contract['unresolved']
            next_turn = 'post-update-composer'
            boundary = root_boundary(updated, next_turn, completed_at=4)
            boundary.append(root_context(next_turn))
            revision = state['revision']
            refresh = self.guidance_pair(updated) if variant == 'multiple' else []
            for turn, prefix in [(updated, refresh), (next_turn, boundary)]:
                prompt = f'Continue the ordinary work in {turn}.'
                submit_turn(turn, prompt, [*prefix, rollout_text_message(prompt)])
                epoch = rcpt()['epoch']
                saved = seal(revision, epoch)
                if prefix is refresh and refresh:
                    old, date, new = refresh_controls()
                    eq(new['section'], 'agents_md')
                    self.assertNotEqual(new['messageSourceRef'], new['sourceRef'])
                revision += 1
                eq((saved['revision'], saved['epoch']), (revision, epoch))
                eq((saved['mode'], saved['reason'], saved['unresolved']), ('paused', 'Wait for the owner', state['unresolved']))

    def check_new_long_attachment(self, *, cross_turn):
        eq, isT, isF, ain, anin, agt, sc = self.assertEqual, self.assertTrue, self.assertFalse, self.assertIn, self.assertNotIn, self.assertGreater, self._sc
        snap, ckpt, rcpt, rr, add_row, sub_np = self.state_snapshot, self.read_checkpoint, self.read_receipt, rollout_record, self.append_rollout, self.submit_native_prompt
        self.native_context(v2=True)
        bound_epoch = epoch = self.native_input_preview()['epoch']
        note = self.work / 'note.txt'
        note.write_text('The source writer retained the reviewed result.', encoding='utf-8')
        outputs = [{'path': note.name, 'sha256': hashlib.sha256(note.read_bytes()).hexdigest()}]
        contract = dict(result='Review the original attachment', inputs=[], outputs=outputs,
            nextAction='Keep the current writer', canContinue=False, unresolved=['Earlier write has unknown effect'])
        self.assert_bound_and_paused(epoch, contract, reason='Wait for the owner')
        png = self.png_fixture(255)
        transcript = self.rollout_path()
        revision = 2
        if cross_turn:
            self.turn_metadata['model'] = 'new-model'
            self.append_unproved_composer('later-human-turn', finish_previous=True)
            prompt = 'Continue in this turn.'
            self.submit_native_text(prompt)
            receipt = rcpt()
            self.assertNotEqual(receipt['turnId'], receipt['nativeInputBasis']['source']['turnId'])
            self.assert_bound(receipt['epoch'], revision, **contract)
            revision += 1
        payload = self.wrapped_png(png, text='Review the screenshot without lifting the pause.')
        sub_np(payload['content'][0]['text'], transcript, self.turn_metadata)
        media_offset = transcript.stat().st_size
        add_row(transcript, rr('response_item', payload))
        prior = self.native_input_preview()
        epoch = prior['epoch']
        eq(len(prior['nativeInputEvidence']['enrichments']), 1)
        append_assistant_padding(transcript, 132)
        original = snap()
        # A new user instruction written while syncing the receipt must prevent
        # its rename and leave both the original receipt and its locks usable.
        trigger = self.root / 'append-at-reconciliation'
        preload = self.root / 'late-input.cjs'
        preload.write_text("""
const fs = require('node:fs'), sync = fs.fsyncSync;
fs.fsyncSync = function(fd) {
  const result = sync(fd);
  if (fs.existsSync(process.env.APPEND_AT_SYNC)) {
    fs.unlinkSync(process.env.APPEND_AT_SYNC);
    const payload = {type: 'message', role: 'user', content: [{type: 'input_text', text: 'Stop'}]};
    fs.appendFileSync(process.env.TEST_SOURCE, JSON.stringify({type: 'response_item', payload}) + '\\n');
  }
  return result;
};""", encoding='utf-8')
        self.env.update(APPEND_AT_SYNC=str(trigger), TEST_SOURCE=str(transcript), NODE_OPTIONS='--require "' + preload.as_posix() + '"')
        call = self.direct_state_caller()
        read_in = lambda **kw: call('read_task_input', **kw)
        mts = lambda **kw: call('manage_task_state', **kw)
        def bind(receipt_epoch):
            return mts(action='bind', epoch=receipt_epoch, expectedRevision=revision, **contract)
        isT(bind(bound_epoch)['isError'])
        eq(original, snap())
        held = bind(epoch)
        eq(sc(held)['reason'], 'native-input-content-coverage-unknown')
        eq(sc(held)['effect'], 'not-requested')
        evidence = sc(held)['nativeInputEvidence']
        isF(evidence['sourceReleaseAllowed'])
        record, = evidence['enrichments']
        eq(record['recordOffset'], media_offset)
        eq(record['parts'], prior['nativeInputEvidence']['enrichments'][0]['parts'])
        page = read_in(reviewPage={'evidenceCursor': evidence['cursor'], 'recordIndex': 0}, expectedReceiptEpoch=epoch)
        eq(sc(page)['input']['mediaReview']['enrichments'], evidence['enrichments'])
        # Native tool chatter may extend the transcript between review steps.
        add_row(transcript, rollout_item('function_call_output',
            call_id='observed', output='Bounded observation'))
        for index, item in enumerate(payload['content']):
            result = read_in(sourcePart=source_part(evidence, record, index), expectedReceiptEpoch=epoch)
            isF(result['isError'], result)
            if item['type'] == 'input_image':
                image, = [block for block in result['content'] if block['type'] == 'image']
                eq((image['mimeType'], base64.b64decode(image['data'])), ('image/png', png))
            else:
                eq(sc(result)['input']['text'], item['text'])
        eq(original, snap())
        reconcile = lambda cursor: mts(action='reconcile-input', epoch=epoch, expectedRevision=revision, evidenceCursor=cursor)
        read_sel = lambda ep, sel=None: read_in(expectedReceiptEpoch=ep, sourcePart=sel or selector)
        forged = {**evidence['cursor'], 'prefixSha256': '0' * 64}
        isT(reconcile(forged)['isError'])
        selector = source_part(evidence, record, 2)
        # Replace bytes inside the recorded PNG without changing the Hook text.
        with transcript.open('r+b') as s:
            s.seek(media_offset)
            row = s.readline()
            at = media_offset + row.index(base64.b64encode(png)) + 24
            s.seek(at)
            byte = s.read(1)
            s.seek(at)
            s.write(b'B' if byte == b'A' else b'A')
        isT(read_sel(epoch)['isError'])
        isT(reconcile(evidence['cursor'])['isError'])
        self._rw_at(transcript, at, b'!')
        unknown = sc(bind(epoch))
        eq(unknown['reason'], 'native-input-content-coverage-unknown')
        anin('nativeInputEvidence', unknown)
        anin('recoveryHint', unknown)
        isT(reconcile(evidence['cursor'])['isError'])
        eq(original, snap())
        self._rw_at(transcript, at, byte)
        length = transcript.stat().st_size
        trigger.touch()
        late = sc(reconcile(evidence['cursor']))
        eq((late['reason'], late['effect']), ('native-input-evidence-changed', 'not-requested'))
        isF(trigger.exists())
        isT(read_sel(epoch)['isError'])
        eq(original, snap())
        self._truncate_at(transcript, length)
        # The incumbent epoch and paused state survive a different intervening
        # turn even if the source switches back to the expected ID afterwards.
        meta = self.turn_metadata
        for turn in ('unexpected-retry', meta['turn_id']):
            add_row(transcript, rr('turn_context', {'turn_id': turn,
                'cwd': str(self.work), 'model': meta['model']}))
        isT(bind(epoch)['isError'])
        isT(reconcile(evidence['cursor'])['isError'])
        self._truncate_at(transcript, length)
        replacement = transcript.with_suffix('.spare')
        transcript.rename(replacement)
        try:
            shutil.copyfile(replacement, transcript)
            isT(bind(epoch)['isError'])
            isT(reconcile(evidence['cursor'])['isError'])
        finally:
            replacement.replace(transcript)
        eq(original, snap())
        # Separate servers sampling the same epoch can only publish once.
        _, peer_responses, peer_send, _ = self.start_execution_wire(direct=True)
        args = dict(cwd=str(self.work), action='reconcile-input', epoch=epoch, expectedRevision=revision, evidenceCursor=evidence['cursor'])
        peer_id = peer_send('tools/call', {**self.params, 'name': 'manage_task_state', 'arguments': args})
        result = reconcile(evidence['cursor'])
        peer = peer_responses.get(timeout=15)
        eq(peer['id'], peer_id)
        self.assertNotEqual(result['isError'], peer['result']['isError'])
        if result['isError']:
            result = peer['result']
        isF(result['isError'], result)
        observed = sc(result)['observation']
        eq((observed['mode'], observed['revision'], observed['enrichedRecords'], observed['capturedInputs']), ('paused', revision, 1, 0))
        isT(reconcile(evidence['cursor'])['isError'])
        replay = read_sel(observed['epoch'])
        isF(replay['isError'], replay)
        eq(base64.b64decode(replay['content'][1]['data']), png)
        isT(read_sel(epoch)['isError'])
        isT(bind(epoch)['isError'])
        saved = rcpt()
        anin(base64.b64encode(png).decode(), json.dumps(saved))
        eq(saved['nativeInputs'], json.loads(original[self.receipt_path().name])['nativeInputs'])
        length = transcript.stat().st_size
        for turn in ('unexpected-retry', meta['turn_id']):
            add_row(transcript, rr('turn_context', {'turn_id': turn,
                'cwd': str(self.work), 'model': meta['model']}))
        before_retry = snap()
        isT(bind(observed['epoch'])['isError'])
        eq(before_retry, snap())
        self._truncate_at(transcript, length)
        committed = bind(observed['epoch'])
        isF(committed['isError'], committed)
        inspected = sc(committed)['observation']['inspection']
        eq(inspected['status'], 'unresolved')
        isT(inspected['outputs'][0]['matched'])
        state = ckpt()
        eq((state['result'], state['outputs'], state['nextAction'], state['canContinue']), (contract['result'], outputs, contract['nextAction'], False))
        eq((state['revision'], state['mode'], state['reason'], state['unresolved']), (revision + 1, 'paused', 'Wait for the owner', contract['unresolved']))
        final = snap()
        self._rw_at(transcript, at, b'B' if byte == b'A' else b'A')
        isT(read_sel(observed['epoch'])['isError'])
        eq(snap(), final)

    def test_long_native_media_allows_one_verified_accounting_append(self):
        eq, isT, isF, ain, anin, agt, sc = self.assertEqual, self.assertTrue, self.assertFalse, self.assertIn, self.assertNotIn, self.assertGreater, self._sc
        snap, ckpt, rcpt, rr, add_row, sub_np = self.state_snapshot, self.read_checkpoint, self.read_receipt, rollout_record, self.append_rollout, self.submit_native_prompt
        self.native_context()
        transcript, meta = self.rollout_path(), self.turn_metadata
        epoch = self.native_input_preview()['epoch']
        contract = output_contract(
            'Review the retained image', 'Preserve the source writer',
            output='result.txt', unresolved=['Earlier write remains unknown'])
        self.assert_bound_and_paused(epoch, contract, reason='Wait')
        png = self.png_fixture()
        photo = self.wrapped_png(png, text='Keep the attachment and pending effect.')
        sub_np(photo['content'][0]['text'], transcript, meta)
        add_row(transcript, rr('response_item', photo))
        epoch = rcpt()['epoch']
        original = snap()
        offset = append_assistant_padding(transcript, 134)
        trigger = self.root/'append-on-read.json'
        script = self.root/'append-on-read.cjs'
        script.write_text(r"""
const fs = require('node:fs'), read = fs.readSync, env = process.env;
fs.readSync = function(fd, data, pos, count, offset) {
  const size = read.apply(this, arguments);
  if (!Number.isSafeInteger(offset) || !fs.existsSync(env.GROW_EVENT) || offset < Number(env.GROW_OFFSET) + 512*1024) return size;
  const event = JSON.parse(fs.readFileSync(env.GROW_EVENT));
  if (count !== event.chunk) return size;
  fs.unlinkSync(env.GROW_EVENT);
  if (event.rewrite) {
    const out = fs.openSync(env.GROW_SOURCE,'r+');
    try { fs.writeSync(out,Buffer.from('y'),0,1,Number(env.GROW_OFFSET)); }
    finally { fs.closeSync(out); }
  }
  fs.appendFileSync(env.GROW_SOURCE,event.text);
  if (event.second) fs.writeFileSync(env.GROW_EVENT,JSON.stringify(event.second));
  return size;
};
""",encoding='utf-8')
        self.env.update(NODE_OPTIONS='--require "'+script.as_posix()+'"', GROW_EVENT=str(trigger), GROW_SOURCE=str(transcript), GROW_OFFSET=str(offset))
        call = self.direct_state_caller()
        read_in = lambda **kw: call('read_task_input', **kw)
        mts = lambda **kw: call('manage_task_state', **kw)
        def bind(current):
            return mts(action='bind', epoch=current, expectedRevision=2, **contract)
        counts = dict.fromkeys(('input_tokens','cached_input_tokens','cache_write_input_tokens','output_tokens',     'reasoning_output_tokens','total_tokens'),1)
        stamp = datetime.now(timezone.utc).isoformat()
        usage = {'timestamp':stamp,'type':'token_usage_record','payload':{'thread_id':meta['thread_id'],
            'session_id':meta['session_id'],'turn_id':meta['turn_id'],'root_turn_id':meta['turn_id'],'response_id':'metered',
            'usage':counts,'turn_token_usage':counts,'thread_token_usage':counts}}
        def append(row, chunk=65536, **options):
            data = row if isinstance(row,str) else json.dumps(row)+'\n'
            event = dict(text=data, chunk=chunk, **options)
            trigger.write_text(json.dumps(event), encoding='utf-8')
        initial_size = transcript.stat().st_size
        foreign = deepcopy(usage)
        foreign['payload']['turn_id'] = 'foreign'
        for row, extra in [(foreign,{}),(rr('response_item', self.wrapped_png(png)),{}),   (rollout_event('turn_aborted'),{}),   (rollout_item('reasoning',summary=[]),{}),   ('unfinished',{}),   ('\n'+json.dumps(usage)+'\n',{}),(usage,{'rewrite':True}),   (usage,{'second':dict(text=json.dumps(usage)+'\n',chunk=1024*1024)})]:
            with self.subTest(kind=str(row)[:25],change=list(extra)):
                append(row, **extra)
                rejected = bind(epoch)
                eq((sc(rejected)['reason'], sc(rejected)['effect']), ('native-input-evidence-changed', 'not-requested'))
                isF(trigger.exists())
                eq(original,snap())
                with transcript.open('r+b') as s:
                    s.truncate(initial_size)
                    s.seek(offset)
                    s.write(b'x')
        append(usage)
        held = sc(bind(epoch))
        evidence = held['nativeInputEvidence']
        eq((held['reason'],evidence['cursor']['endOffset']), ('native-input-content-coverage-unknown',transcript.stat().st_size))
        record, = evidence['enrichments']
        append(usage, chunk=1024*1024)
        selected = read_in(expectedReceiptEpoch=epoch,sourcePart=source_part(evidence,record,2))
        isF(selected['isError'],selected)
        eq(base64.b64decode(selected['content'][1]['data']),png)
        eq(original,snap())
        append(usage)
        reviewed = mts(action='reconcile-input',epoch=epoch,expectedRevision=2,evidenceCursor=evidence['cursor'])
        isF(reviewed['isError'],reviewed)
        current = sc(reviewed)['observation']['epoch']
        stored = rcpt()['nativeInputReconciliation']['cursor']
        eq(stored['endOffset'],transcript.stat().st_size)
        isT(bind(epoch)['isError'])
        append(usage)
        rebound = bind(current)
        isF(rebound['isError'],rebound)
        state = ckpt()
        eq((state['mode'],state['revision'],state['unresolved']),('paused',3,contract['unresolved']))
        eq(state['nativeInputOriginProof']['cursor']['endOffset'],transcript.stat().st_size)


    def test_long_first_media_and_paged_compact_locators(self):
        eq, isT, isF, ain, anin, agt, sc = self.assertEqual, self.assertTrue, self.assertFalse, self.assertIn, self.assertNotIn, self.assertGreater, self._sc
        snap, ckpt, rcpt, rr, add_row, sub_np = self.state_snapshot, self.read_checkpoint, self.read_receipt, rollout_record, self.append_rollout, self.submit_native_prompt
        # A 400-image record passes the row/media budget but exceeds both the
        # initial 64 KiB read and the full 128 KiB descriptor response.
        png = self.png_fixture(255)
        payload = self.wrapped_png(png)
        group = payload['content'][1:]
        for index in range(2, 401):
            payload['content'].extend([{**group[0], 'text': group[0]['text'].replace('#1]', f'#{index}]')}, *group[1:]])
        self.native_context()
        transcript = self.rollout_path()
        rows = self.read_rollout(transcript)
        rows[2]['payload'] = payload
        self.write_rollout(transcript, rows)
        agt(len(json.dumps(rows[2]).encode()), 65536)
        # The existing short-source read returns a whole-evidence helper route
        # when there are too many descriptors to fit its normal preview.
        meta = self.turn_metadata
        args = dict(currentHost={'threadId': meta['thread_id'], 'turnId': meta['turn_id'], 'model': meta['model'], 'hostVersion': meta['codex_version'], 'sourceRef': 'codex-mcp-call:native-call-1'})
        original = self.helper(dict(op='status', nativeInputEvidence=True, **args), session=meta['session_id'])
        cur = original['nativeInputEvidence']['cursor']
        isF(self.reconcile_input(original['epoch'], 0, cur)['isError'])
        epoch = rcpt()['epoch']
        contract = output_contract(
            'Inspect original attachments', 'Keep the source owner',
            output='output', unresolved=['Unknown shared effect'])
        self.assert_bound(epoch, 0, **contract)
        # The first new message also has 400 PNGs. Smaller captured messages
        # make a second locator page; both pages are read under one epoch.
        expected = {}
        for i in range(65):
            message = deepcopy(payload) if i == 0 else self.wrapped_png(png)
            prompt = f'Inspect capture {i}'
            message['content'][0]['text'] = prompt
            sub_np(prompt, transcript, meta)
            expected[transcript.stat().st_size] = len(message['content'])
            add_row(transcript, rr('response_item', message))
        epoch = rcpt()['epoch']
        append_assistant_padding(transcript, 132)
        call = self.direct_state_caller(timeout=20, max_bytes=128 * 1024)
        read_in = lambda **kw: call('read_task_input', **kw)
        mts = lambda **kw: call('manage_task_state', **kw)
        held = mts(action='bind', expectedRevision=1, epoch=epoch, **contract)
        eq(sc(held)['reason'], 'native-input-content-coverage-unknown')
        page = sc(held)['nativeInputEvidence']
        isT(page['next'])
        records = list(page['enrichments'])
        first = records[0]
        eq(first['partCount'], 1201)
        anin('parts', first)
        cursor = page['cursor']
        while page['next']:
            reply = read_in(reviewPage=page['next'], expectedReceiptEpoch=epoch)
            isF(reply['isError'], reply)
            page = sc(reply)['input']['mediaReview']
            records.extend(page['enrichments'])
        eq([(r['recordOffset'], r['partCount']) for r in records], list(expected.items()))
        for i in (0, 1, 2, 598, 599, 1198, 1199, 1200):
            reply = read_in(sourcePart=source_part({'cursor': cursor}, first, i), expectedReceiptEpoch=epoch)
            isF(reply['isError'], reply)
            actual = sc(reply)['input']
            anin('parts', actual['record'])
            eq((actual['record']['partCount'], actual['part']['partIndex']), (1201, i))
            if actual['part']['type'] == 'image':
                eq(base64.b64decode(reply['content'][1]['data']), png)
            else:
                isT(actual['text'])
        for page_request in ({'evidenceCursor': cursor, 'recordIndex': 1000000},  {'evidenceCursor': {**cursor, 'prefixSha256': '0' * 64}, 'recordIndex': 1}):
            isT(read_in(reviewPage=page_request, expectedReceiptEpoch=epoch)['isError'])
        reviewed = mts(action='reconcile-input', epoch=epoch, expectedRevision=1, evidenceCursor=cursor)
        isF(reviewed['isError'], reviewed)
        observation = sc(reviewed)['observation']
        eq((observation['capturedInputs'], observation['enrichedRecords']), (0, 65))
        again = read_in(sourcePart=source_part({'cursor': cursor}, first, 1199),  expectedReceiptEpoch=observation['epoch'])
        isF(again['isError'], again)
        eq(base64.b64decode(again['content'][1]['data']), png)
        rebound = mts(action='bind', expectedRevision=1, epoch=observation['epoch'], **contract)
        isF(rebound['isError'], rebound)
        eq(ckpt()['unresolved'], contract['unresolved'])

    def check_reviewed_recovery_chain(self, *, renew=False):
        eq, isT, isF, ain, agt, sc = self.assertEqual, self.assertTrue, self.assertFalse, self.assertIn, self.assertGreater, self._sc
        ckpt, rcpt, rr, add_row, sub_np = self.read_checkpoint, self.read_receipt, rollout_record, self.append_rollout, self.submit_native_prompt
        transcript, turn0, model, settings = self.reviewed_origin()
        meta = self.turn_metadata
        thread = meta['thread_id']
        contract = output_contract('Keep reviewed result', 'Continue after recovery checks', output='out.txt',
            unresolved=['Preceding unknown effect'] + ([] if renew else [f'Prior unknown {n}' for n in range(31)]))
        (self.work / 'out.txt').write_text('kept\n', encoding='utf-8')
        self.assert_bound_and_paused(self.native_input_preview()['epoch'], contract, reason='Wait for the owner')
        workspace_tail = dict(self.workspace_state(), ordinal=199)
        call = self.direct_state_caller(timeout=30)
        mts = lambda **kw: call('manage_task_state', **kw)
        bind = lambda ep, rev, **ov: mts(action='bind', epoch=ep, expectedRevision=rev, **{**contract, **ov})
        add, submit = self.append_numbered, self.submit_turn
        png = self.png_fixture()
        def boundary_rows(prev, cur, used_settings=settings, completed_at=1):
            return self.ordinary_root_boundary(prev, cur, used_settings, completed_at)
        producer = dict(client_authored=False, history_sequence=1, sampled_through_sequence=1)
        non_hook = host_input_provenance()

        native_message = self.native_message
        catalog = self.deferred_tools
        directory = rr('world_state', {'full': False, 'state': {'tools': {}}})
        ctx = lambda turn, s=settings: rr('turn_context', dict(turn_id=turn, root_turn_id=turn, **s))
        anchor_prev, rev = turn0, 2
        pad_rows = lambda n: [rollout_item('message', role='assistant', content='x' * (256 * 1024)) for _ in range(n)]
        if renew:
            first_pad = append_assistant_padding(transcript, 180)
            self.append_timed_rows([workspace_tail])
            r0 = 'ordinary-root-0'
            submit(r0, 'Continue ordinary prefix.', [*boundary_rows(turn0, r0), ctx(r0), rollout_text_message('Continue ordinary prefix.')])
            add(pad_rows(180))
            p2 = self.wrapped_png(png, text='Review sealed media before cutoff.')
            sub_np(p2['content'][0]['text'], transcript, meta)
            add([rr('response_item', p2)])
            anchor_prev = r0
        else:
            p1 = self.wrapped_png(png, text='Review initial attachment.')
            sub_np(p1['content'][0]['text'], transcript, meta)
            add_row(transcript, rr('response_item', p1))
            append_assistant_padding(transcript, 132)
            self.append_timed_rows([workspace_tail])
        reviewed_epoch = self.review_captured_media(call, bind, rcpt()['epoch'], rev)
        isF(bind(reviewed_epoch, rev)['isError'])
        rev += 1
        saved = ckpt()
        start_offset = transcript.stat().st_size
        t_abort, t_cap1, t_cap2, t_abort2, t_sol = 'media-abort', 'cap-retry-1', 'cap-retry-2', 'abort-retry', 'sol-resumed'
        p_abort = self.wrapped_png(png, text='Inspect aborted capture.')
        received = submit(t_abort, p_abort['content'][0]['text'], [*boundary_rows(anchor_prev, t_abort), catalog(t_abort), directory, ctx(t_abort),
            self.media_row(t_abort, p_abort, 1.0)])
        hook_notice = hook_context(received)
        sol_model = 'gpt-6.2-sol'
        sol_settings = {**settings, 'model': sol_model, 'collaboration_mode': {'mode': 'default', 'settings': {'model': sol_model}}}
        delta = rr('world_state', {'full': False, 'state': {'cloud_skills': {'allocation': {'totalBudget': {'tokens': 10000}, 'cloudLimit': 7500}},
            'collaboration_mode': {'model': sol_model}, 'model': {'model': sol_model, 'instructions': 'a' * 40}}})
        ovl = {'error': {'codex_error_info': 'server_overloaded'}}
        start_cap1 = started_root(t_cap1, 'resume_interrupted_task', 3)
        start_cap2 = started_root(t_cap2, 'capacity_retry_manual', 5)
        start_ab2 = started_root(t_abort2, 'resume_interrupted_task', 7)
        start_sol = started_root(t_sol, 'resume_interrupted_task', 9)
        # 构造从 turn_aborted -> 两次 capacity fail -> 二次中断 -> 切模型恢复 -> 普通根 -> 图文根的最小形状链。
        chain_rows = [
            completed_user_input(thread, t_abort, 'ui-media', p_abort['content'][0]['text'], 1, 2,
                                 {'type': 'local_image', 'path': 'C:\\not-authorized\\missing.png'}),
            *self.interrupted_turn(t_abort, hook_notice, settings, 500),
            start_cap1, catalog(t_cap1), directory, ctx(t_cap1),
            *self.read_exchange(t_cap1, 'cap-read'),
            rollout_event('task_complete', turn_id=t_cap1, root_turn_id=t_cap1, completed_at=4, **ovl),
            applied_settings(thread, settings),
            start_cap2, ctx(t_cap2),
            rollout_event('token_count', info=None, rate_limits=None),
            rollout_event('task_complete', turn_id=t_cap2, root_turn_id=t_cap2, completed_at=6, **ovl),
            applied_settings(thread, settings),
            start_ab2, ctx(t_abort2),
            native_message(t_abort2, 'Interrupted again.', 'generic.turn_aborted', non_hook),
            rollout_event('turn_aborted', turn_id=t_abort2, root_turn_id=t_abort2, reason='interrupted', started_at=7, completed_at=8, duration_ms=500),
            applied_settings(thread, sol_settings),
            start_sol,
            native_message(t_sol, 'Model instructions.', 'model.instructions', non_hook),
            native_message(t_sol, 'Mode instructions.', 'collaboration_mode.instructions', non_hook),
            delta, ctx(t_sol, sol_settings),
            *self.read_exchange(t_sol, 'sol-read'),
            *(pad_rows(36) if renew else []),
            rollout_event('task_complete', turn_id=t_sol, root_turn_id=t_sol, completed_at=10),
        ]
        t_text, t_media = 'sol-text', 'sol-media'
        add(chain_rows)
        meta['model'] = sol_model
        submit(t_text, 'Continue on sol.', [*boundary_rows(t_sol, t_text, used_settings=sol_settings, completed_at=11)[1:], ctx(t_text, sol_settings), rollout_text_message('Continue on sol.')])
        p_cur = self.wrapped_png(png, text='Check final attachment.')
        day = '2026-12-06'
        date = self.environment_context_payload(t_media)
        date['content'][0]['text'] = f'<environment_context><current_date>{day}</current_date></environment_context>'
        tools = self.additional_tool_directory()
        delta = rr('world_state', dict(full=False, state=dict(tools={}, environments=dict(current_date=day))))
        submit(t_media, p_cur['content'][0]['text'], [*boundary_rows(t_text, t_media, used_settings=sol_settings, completed_at=13),
            dict(tools, metadata=producer), dict(rr('response_item', date), metadata=producer), catalog(t_media), delta, ctx(t_media, sol_settings),
            self.media_row(t_media, p_cur, 2.0)])
        epoch = rcpt()['epoch']
        if renew:
            agt(transcript.stat().st_size - saved['nativeInputOriginProof']['cursor']['anchorOffset'], 96 * 1024 * 1024)
            eq(sc(bind(epoch, rev)).get('nativeInputDiagnostic', {}).get('readerReason'), 'native-input-recovery-range-exceeded')
            self.check_renewal_guards(mts, epoch, saved, first_pad,
                rollout_event('task_complete', turn_id=t_media, root_turn_id=t_media, completed_at=15))
            renewed = mts(action='renew-input-origin', epoch=epoch, expectedRevision=rev)
            isF(renewed['isError'], renewed)
            rev += 1
            relocated = ckpt()
            self.assert_moved_origin(saved, relocated)
            saved = relocated
        else:
            raw_tail = self._read_tail(transcript, start_offset)
            rows_tail = [json.loads(x) for x in raw_tail.splitlines()]

            def refresh_without_hook(rows):
                for row, update in zip(rows[19:21], self.guidance_pair(t_cap1), strict=True):
                    row.update(update, ordinal=row['ordinal'])

            # 负例：恢复链混入 user、model_rerouted、未完成调用或变更 cwd 均必须 fail-closed。
            bad_cases = [
                (refresh_without_hook, 'native-input-update-unproven'),
                (lambda r: r[-3]['payload']['state']['environments'].update(current_date='2026-12-05'), 'native-input-current-turn-conflict'),
                (lambda r: r[25].update(rollout_item('message', role='user', content='forged')), 'native-input-update-unproven'),
                (lambda r: r[38].update(rollout_event('model_rerouted', from_model=sol_model, to_model='other', reason='capacity')), 'native-input-update-unproven'),
                (lambda r: r[39].update(rollout_item('function_call', call_id='dangling', name='write', arguments='{}',
                    internal_chat_message_metadata_passthrough={'turn_id': t_sol})), 'native-input-update-unproven'),
                (lambda r: r[32]['payload']['thread_settings'].update(cwd=str(self.work / 'other')), 'native-input-update-unproven'),
            ]
            for mutate, expected_reason in bad_cases:
                mutated = deepcopy(rows_tail)
                mutate(mutated)
                self._replace_rows(transcript, start_offset, mutated)
                denied = sc(bind(epoch, rev))
                eq(denied.get('nativeInputDiagnostic', {}).get('readerReason', denied.get('reason')), expected_reason, denied)
                eq(ckpt(), saved)
            self._replace_tail(transcript, start_offset, raw_tail)
        inspect = self.input_snapshot(call)
        ev = inspect['nativeInputEvidence']
        eq((ev['state'], ev['reason']), ('observed', 'bound-native-input-prefix'))
        effects = [c['businessEffects'] for c in ev['controls'] if c['type'] == 'host-interruption']
        eq(effects, ['no-tool-execution-observed', 'unverified', 'no-tool-execution-observed', 'no-tool-execution-observed'])
        eq([c['turnId'] for c in ev['controls'] if c.get('section') == 'agents_md'], [t_abort])
        epoch = self.review_captured_media(call, bind, epoch, rev, total_expected=2)
        if not renew:
            too_many_supplied = bind(epoch, rev, unresolved=[*contract['unresolved'], 'Extra'])
            isT(too_many_supplied['isError'])
            eq(sc(too_many_supplied)['reason'], 'invalid-unresolved-conditions')
            eq(ckpt(), saved)
            early = bind(epoch, rev, unresolved=contract['unresolved'][:-1], revisionReason='Checked')
            eq(sc(early)['reason'], 'long-recovery-disposition-required')
            eq(ckpt(), saved)
        bound = bind(epoch, rev)
        isF(bound['isError'], bound)
        final = ckpt()
        eq((final['mode'], final['reason']), ('paused', 'Wait for the owner'))
        eq(final['unresolved'][:-1], contract['unresolved'])
        ain('Codex capacity failure stopped', final['unresolved'][-1])
        snapshot = self.input_snapshot(call)
        eq(snapshot['nativeInputEvidence']['state'], 'observed', snapshot['nativeInputEvidence'].get('reason'))
        eq(snapshot['checkpoint']['unresolved'], final['unresolved'])
        if not renew:
            old_receipt = rcpt()
            omitted = bind(epoch, final['revision'])
            eq(sc(omitted)['reason'], 'changed-unresolved-conditions-need-reason')
            eq(ckpt(), final)
            reason = 'Recorded the independently checked target effect.'
            updated = bind(epoch, final['revision'], revisionReason=reason)
            isF(updated['isError'], updated)
            eq(ckpt(), {**final, 'revision': final['revision'] + 1,
                       'unresolved': contract['unresolved'], 'revisionReason': reason})
            eq(rcpt(), old_receipt)
        before_follow = ckpt()
        follow = 'after-media'
        submit(follow, 'Next', [*boundary_rows(t_media, follow, used_settings=sol_settings, completed_at=15),
                                ctx(follow, sol_settings), rollout_text_message('Next')])
        again = bind(rcpt()['epoch'], before_follow['revision'], unresolved=before_follow['unresolved'])
        isF(again['isError'], sc(again).get('reason'))
        eq(ckpt()['mode'], 'paused')
        eq(ckpt()['unresolved'], before_follow['unresolved'])

    def test_reviewed_media_interrupted_host_recovery_chain_and_model_switch(self):
        self.check_reviewed_recovery_chain(renew=False)

    def test_reviewed_media_origin_renewal_past_96mib_window(self):
        self.check_reviewed_recovery_chain(renew=True)

    def test_retained_unresolved_above_32_stepwise_disposal_via_mcp_and_cli(self):
        eq, isT, isF, ain, sc = self.assertEqual, self.assertTrue, self.assertFalse, self.assertIn, self._sc
        (self.work / 'spec.md').write_text('pinned\n', encoding='utf-8')
        (self.work / 'out.txt').write_text('kept\n', encoding='utf-8')
        ep = self.receive_current_input('Track 32 prior unknowns and pause.')['epoch']
        b32 = [f'Prior {i:02d}' for i in range(32)]
        c = dict(result='Keep scope', inputs=['spec.md'], outputs=[{'path': 'out.txt'}], nextAction='Check', canContinue=False)
        self.assert_bound(ep, 0, **c, unresolved=b32)
        self.assert_pause_applied(ep, 1, reason='Hold')
        call, sf, m = self.direct_state_caller(timeout=30), self.checkpoint_path(), self.turn_metadata
        bind = lambda r, **k: call('manage_task_state', action='bind', epoch=ep, expectedRevision=r, **c, **k)
        cli = lambda r, **k: self.run_node_json([str(RUNTIME)], {'op': 'bind', 'session_id': m['session_id'],
            'cwd': str(self.work), 'epoch': ep, 'expectedRevision': r, 'nativeTurnId': m['turn_id'],
            'currentHost': {'threadId': m['thread_id'], 'turnId': m['turn_id'], 'model': m['model'],
                'hostVersion': m['codex_version'], 'sourceRef': 'codex-mcp-call:cli'}, **c, **k})
        rd = lambda: json.loads(sf.read_text(encoding='utf-8'))
        # 32 项下拒绝调用者传 33 项（MCP 与 CLI）。
        eq(sc(bind(2, unresolved=[*b32, 'x']))['reason'], 'invalid-unresolved-conditions')
        ain('invalid-unresolved-conditions', cli(2, unresolved=[*b32, 'x']).stderr)
        # 34 项保留状态：拒绝膨胀、无理由减项、超共享预算；允许原样维护与逐步有据减项。
        r34 = [*b32, 'Effect A', 'Effect B']
        s = {**rd(), 'unresolved': r34}; sf.write_text(json.dumps(s), encoding='utf-8')
        eq(sc(call('inspect_task_state'))['checkpoint']['snapshot']['checkpoint']['unresolved'], r34)
        for bad, want in [(bind(2, unresolved=[*r34, 'x']), 'invalid-unresolved-conditions'),
            (bind(2, unresolved=r34[:-1]), 'changed-unresolved-conditions-need-reason'),
            (bind(2, unresolved=[f'b{i:02d}' + 'x' * 2000 for i in range(34)], revisionReason='r'), 'invalid-task-state-binding')]:
            isT(bad['isError']); eq(sc(bad)['reason'], want); eq(rd(), s)
        isF(bind(2, unresolved=r34)['isError'])
        isF(bind(3, unresolved=r34[:-1], revisionReason='Checked B')['isError'])
        eq((rd()['revision'], rd()['mode'], rd()['reason'], rd()['unresolved']), (4, 'paused', 'Hold', r34[:-1]))
        eq(sc(call('manage_task_state', action='retire', epoch=ep, expectedRevision=4))['reason'], 'paused-task-cannot-retire')
        w33 = [*b32, 'Effect A narrowed']
        ain('invalid-unresolved-conditions', cli(4, unresolved=[*w33, 'x'], revisionReason='r').stderr)
        ain('changed-unresolved-conditions-need-reason', cli(4, unresolved=w33).stderr)
        eq(cli(4, unresolved=w33, revisionReason='Narrowed A').returncode, 0)
        eq((rd()['revision'], rd()['mode'], rd()['unresolved']), (5, 'paused', w33))
        isF(bind(5, unresolved=b32, revisionReason='Restored <=32')['isError'])
        eq((rd()['revision'], rd()['mode'], rd()['reason'], rd()['unresolved']), (6, 'paused', 'Hold', b32))
        eq([i['path'] for i in rd()['inputs']], ['spec.md'])
        eq(sc(bind(6, unresolved=[*b32, 'x']))['reason'], 'invalid-unresolved-conditions')


if __name__ == "__main__":
    unittest.main()
