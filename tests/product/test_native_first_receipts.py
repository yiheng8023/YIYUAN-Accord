"""Cold Desktop input checks on an unbound native MCP connection."""

import base64
import hashlib
import json
import os
import unittest

from tests.product.test_native_state_mcp import (
    NativeStateMcpFixture, completed_user_input, hook_message, host_input_provenance,
    output_contract, rollout_item, source_part, typed_user_text,
)


class FirstReceiptTests(NativeStateMcpFixture, unittest.TestCase):
    def first_receipt_span(self, *, media=False, padding=34, opening_gap=False):
        notice = self.native_context(v2=True)['hookSpecificOutput']['additionalContext']
        path, records = self.read_current_rollout()
        meta = self.turn_metadata
        thread, turn = meta['session_id'], meta['turn_id']
        text = 'Continue this work.'
        user = typed_user_text(turn, 'initial', text)
        if media:
            user['payload']['content'] = self.wrapped_png(self.png_fixture())['content']
            user['payload']['internal_chat_message_metadata_passthrough'].update(
                content_item_kinds=['user.text', 'images.wrapper', 'user.image', 'images.wrapper'],
                content_item_metadata=[{'provenance': {'type': 'user'}}, host_input_provenance(),
                                       {'provenance': {'type': 'user'}}, host_input_provenance()])
        completion = completed_user_input(thread, turn, 'initial', text, 10, 10,
            *([{'type': 'local_image', 'path': 'gone.png'}] if media else []))
        rows = records[:3] + [user, completion, hook_message(turn, notice)]
        stamp = records[0]['timestamp']
        self.write_rollout(path, [dict(row, ordinal=i, timestamp=stamp) for i, row in enumerate(rows)])
        first = self.native_input_preview()
        self.assert_observed(first['nativeInputEvidence'])
        if opening_gap:
            unseen = typed_user_text(turn, 'hold', 'Do not continue the pending write.')
            prefix = records[:3] + [unseen] + [rollout_item('reasoning', data='p' * 1048576)] * 17
            rows = prefix + [records[2]] + rows[3:]
            self.write_rollout(path, [dict(row, ordinal=i, timestamp=stamp) for i, row in enumerate(rows)])
        with path.open('ab') as out:
            filler = rollout_item('reasoning', data='x' * (1024 * 1024))
            for i in range(len(rows), len(rows) + padding):
                out.write(json.dumps(dict(filler, ordinal=i, timestamp=stamp)).encode() + b'\r\n')
        return path, first, len(rows) + padding, stamp

    def test_unbound_first_receipts_reuse_the_overlapping_header(self):
        self.check_first_receipt_boundary(16, file_size=True)

    def test_stream_first_receipts_confirms_every_input_before_initial_bind(self):
        path, first, ordinal, stamp = self.first_receipt_span()
        initial = first['nativeInputEvidence']
        self.assertEqual(initial.get('firstReceiptRemainingBytes'), 96 * 1024 * 1024 -
                         (initial['cursor']['endOffset'] - initial['cursor']['anchorOffset']))
        meta = self.turn_metadata
        thread, turn, text = meta['session_id'], meta['turn_id'], 'Continue this work.'
        second = self.submit_native_prompt(text, path, meta)['hookSpecificOutput']['additionalContext']
        for i, row in enumerate([typed_user_text(turn, 'later', text),
                completed_user_input(thread, turn, 'later', text, 11, 11), hook_message(turn, second)]):
            self.append_rollout(path, dict(row, ordinal=ordinal+i, timestamp=stamp))
        before = self.state_snapshot()
        call = self.direct_state_caller()
        preview = call('inspect_task_state', includeNativeInputs=True)
        self.assert_mcp_success(preview)
        state = preview['structuredContent']['checkpoint']['snapshot']
        self.assertEqual(state['mode'], 'unbound')
        self.assert_unchanged(before)
        ev = state['nativeInputEvidence']
        self.assert_complete_inputs(ev)
        self.assertEqual([item['itemId'] for item in ev['records']], ['initial', 'later'])
        self.assertEqual(ev['cursor']['anchorOffset'], first['nativeInputEvidence']['cursor']['anchorOffset'])
        self.assertGreater(ev['cursor']['endOffset'] - ev['cursor']['anchorOffset'], 32 * 1024 * 1024)
        self.assertFalse(ev['sourceReleaseAllowed'])
        with path.open('rb') as src:
            src.seek(ev['cursor']['anchorOffset'])
            self.assertEqual(ev['cursor']['prefixSha256'], hashlib.file_digest(src, 'sha256').hexdigest())
        args = dict(action='bind', epoch=state['epoch'], expectedRevision=0,
                    **output_contract('Preserve the original', 'Check one effect', unresolved=['Do not resend']))
        self.assert_mcp_failure(call('manage_task_state', cancel=True, **args))
        self.assert_unchanged(before)
        self.assert_mcp_success(call('manage_task_state', **args))
        bound = json.loads(self.checkpoint_path().read_bytes())
        self.assertEqual(bound['nativeInputOriginProof']['cursor'], ev['cursor'])
        self.assertEqual(bound['unresolved'], ['Do not resend'])
        self.assert_mcp_failure(call('manage_task_state', **args))
        self.assertEqual(json.loads(self.checkpoint_path().read_bytes()), bound)
        bound_inputs = call('inspect_task_state', includeNativeInputs=True)[
            'structuredContent']['checkpoint']['snapshot']['nativeInputEvidence']
        self.assert_complete_inputs(bound_inputs)
        self.assertNotIn('firstReceiptRemainingBytes', bound_inputs)

    def test_stream_first_receipts_rejects_mismatches_and_unseen_holds(self):
        path, first, ordinal, stamp = self.first_receipt_span()
        call = self.direct_state_caller()
        saved = self.state_snapshot()
        size = path.stat().st_size
        hold = typed_user_text(self.turn_metadata['turn_id'], 'stop', 'Pause the shared effect.')
        for row in (dict(hold, ordinal=ordinal), dict(rollout_item('reasoning', data='x'), ordinal=ordinal+1)):
            with self.subTest(kind=row['payload']['type']):
                self.append_rollout(path, dict(row, timestamp=stamp))
                evidence = call('inspect_task_state', includeNativeInputs=True)[
                    'structuredContent']['checkpoint']['snapshot']['nativeInputEvidence']
                self.assertEqual(evidence['state'], 'unknown')
                self.assertNotIn('cursor', evidence)
                self.assert_mcp_failure(call('manage_task_state', action='bind', expectedRevision=0,
                    epoch=first['epoch'], **output_contract('Hold', 'Review the source')))
                self.assert_unchanged(saved)
                with path.open('r+b') as out:
                    out.truncate(size)

    def test_unbound_first_receipts_cover_the_boundary_between_scans(self):
        self.check_first_receipt_boundary(32, file_size=True)

    def test_stream_first_receipts_measures_the_limit_from_the_checked_context(self):
        self.check_first_receipt_boundary(96, file_size=False)

    def check_first_receipt_boundary(self, megabytes, *, file_size):
        path, first, ordinal, stamp = self.first_receipt_span(padding=megabytes - 1)
        anchor = first['nativeInputEvidence']['cursor']['anchorOffset']
        # A short read charges the header separately. Long recovery starts at the anchor.
        target = megabytes * 1024 * 1024 + (0 if file_size else anchor)
        line = dict(rollout_item('reasoning', data='checked'), ordinal=ordinal, timestamp=stamp)
        data = json.dumps(line).encode()
        pad = target - path.stat().st_size - len(data) - 2
        self.assertGreater(pad, 0)
        with path.open('ab') as out:
            out.write(data + b' ' * pad + b'\n')
        before = self.state_snapshot()
        call = self.direct_state_caller(timeout=24)
        for delta in (-1, 0, 1):
            with self.subTest(delta=delta):
                if delta >= 0:
                    with path.open('r+b') as out:
                        out.seek(-1, os.SEEK_END)
                        out.write(b' \n')
                self.assertEqual(path.stat().st_size, target + delta)
                ev = call('inspect_task_state', includeNativeInputs=True)[
                    'structuredContent']['checkpoint']['snapshot']['nativeInputEvidence']
                if file_size or delta <= 0:
                    self.assert_complete_inputs(ev)
                    self.assertEqual(ev['cursor']['anchorOffset'], anchor)
                    self.assertEqual(ev['cursor']['endOffset'], target + delta)
                    self.assertEqual(ev.get('firstReceiptRemainingBytes'),
                                     96 * 1024 * 1024 - (target + delta - anchor))
                    self.assertNotIn('inputVerificationRemainingBytes', ev)
                    self.assertFalse(ev['sourceReleaseAllowed'])
                else:
                    self.assertEqual(ev['state'], 'unknown')
                    self.assertNotIn('cursor', ev)
                    self.assertNotIn('firstReceiptRemainingBytes', ev)
                    self.assert_mcp_failure(call('manage_task_state', action='bind', expectedRevision=0,
                        epoch=first['epoch'], **output_contract('Hold', 'Check the unreviewed prefix')))
                self.assert_unchanged(before)

    def test_stream_first_receipts_rejects_missing_or_reordered_proof_and_oversize_records(self):
        path, first, ordinal, stamp = self.first_receipt_span()
        with path.open('rb') as src:
            head = [json.loads(src.readline()) for _ in range(6)]
            tail = src.read()
        call = self.direct_state_caller()
        before = self.state_snapshot()
        for fault in ('marker', 'copied', 'completion', 'reordered', 'duplicate', 'oversize'):
            with self.subTest(fault=fault):
                rows = json.loads(json.dumps(head))
                if fault in ('marker', 'copied'):
                    text = rows[5]['payload']['content'][0]['text']
                    rows[5] = rollout_item('reasoning', data=text if fault == 'copied' else 'no receipt')
                if fault == 'completion':
                    rows[4] = rollout_item('reasoning', data='no completion')
                if fault == 'reordered':
                    rows[4], rows[5] = rows[5], rows[4]
                self.write_rollout(path, [dict(row, ordinal=i, timestamp=stamp) for i, row in enumerate(rows)])
                with path.open('ab') as out:
                    out.write(tail)
                if fault == 'duplicate':
                    for i, row in enumerate(head[3:]):
                        self.append_rollout(path, dict(row, ordinal=ordinal+i, timestamp=stamp))
                if fault == 'oversize':
                    self.append_rollout(path, dict(rollout_item('reasoning', data='p' * (16 * 1024 * 1024)),
                                                  ordinal=ordinal, timestamp=stamp))
                self.assert_mcp_failure(call('manage_task_state', action='bind', expectedRevision=0,
                    epoch=first['epoch'], **output_contract('Review', 'Keep pending')))
                self.assert_unchanged(before)

    def test_stream_first_receipts_cannot_substitute_a_context_after_an_unseen_pause(self):
        path, first, *_ = self.first_receipt_span(opening_gap=True)
        before = self.state_snapshot()
        call = self.direct_state_caller()
        for active in (True, False):
            with self.subTest(long_recovery=active):
                if not active:
                    with path.open('r+b') as out:
                        out.truncate(path.stat().st_size - 18 * 1024 * 1024)
                        out.seek(-2 * 1024 * 1024, os.SEEK_END)
                        last = out.tell() + out.read().rfind(b'\n')
                        out.truncate(last + 1)
                reply = call('manage_task_state', action='bind', expectedRevision=0,
                             epoch=first['epoch'], **output_contract('Review', 'Do not send'))
                self.assert_mcp_failure(reply)
                self.assert_unchanged(before)

    def test_stream_first_receipts_requires_hook_ownership(self):
        path, first, *_ = self.first_receipt_span()
        with path.open('rb') as src:
            opening = [json.loads(src.readline()) for _ in range(6)]
            tail = src.read()
        call = self.direct_state_caller()
        before = self.state_snapshot()
        for name in ('thread_id', 'session_id', 'root_turn_id'):
            with self.subTest(owner=name):
                changed = dict(opening[-1], payload={**opening[-1]['payload'], name: 'another-owner'})
                self.write_rollout(path, opening[:-1] + [changed])
                with path.open('ab') as out:
                    out.write(tail)
                reply = call('manage_task_state', action='bind', expectedRevision=0,
                             epoch=first['epoch'], **output_contract('Review', 'Do not send'))
                self.assert_mcp_failure(reply)
                self.assert_unchanged(before)

    def test_stream_first_receipts_cannot_publish_over_late_input_or_a_failure_watermark(self):
        path, first, *_ = self.first_receipt_span()
        trigger = self.root / 'change-during-commit'
        failure = self.receipt_path().with_suffix('').with_suffix('.input-failure.json')
        preload = self.root / 'first-fence.cjs'
        preload.write_text(r"""
const fs = require('node:fs'), sync = fs.fsyncSync, read = fs.readSync;
const {CHANGE_TRIGGER: trigger, CHANGE_SOURCE: source, CHANGE_FAILURE: failure, CHANGE_STATE: state} = process.env;
let event;
fs.fsyncSync = function(fd) {
  const result = sync(fd);
  if (fs.existsSync(trigger)) {
    event = fs.readFileSync(trigger, 'utf8');
    fs.unlinkSync(trigger);
    if (event === 'writer') fs.writeFileSync(state, 'existing checkpoint', {flag:'wx'});
    if (event === 'pause') fs.appendFileSync(source, JSON.stringify({type:'response_item',
      payload:{type:'message',role:'user',content:[{type:'input_text',text:'Pause the write.'}]}})+'\n');
  }
  return result;
};
fs.readSync = function(fd, buffer, offset, size, position) {
  const result = read.apply(this, arguments);
  if (event === 'failure' && position === 0 && size === 65536) {
    event = null;
    fs.writeFileSync(failure, JSON.stringify({schema:1, generation:require('node:crypto').randomUUID()}));
  }
  return result;
};
""", encoding='utf-8')
        state = self.receipt_path().with_suffix('').with_suffix('.state.json')
        self.env.update(CHANGE_TRIGGER=str(trigger), CHANGE_SOURCE=str(path), CHANGE_FAILURE=str(failure),
                        CHANGE_STATE=str(state),
                        NODE_OPTIONS='--require "' + preload.as_posix() + '"')
        call = self.direct_state_caller()
        before = self.state_snapshot()
        size = path.stat().st_size
        for event in ('pause', 'writer', 'failure'):
            with self.subTest(event=event):
                trigger.write_text(event, encoding='ascii')
                reply = call('manage_task_state', action='bind', epoch=first['epoch'], expectedRevision=0,
                             **output_contract('Review', 'Keep the source'))
                self.assertFalse(trigger.exists())
                self.assert_mcp_failure(reply)
                self.assertEqual(reply['structuredContent']['effect'], 'not-requested')
                if event == 'writer':
                    self.assertEqual(state.read_bytes(), b'existing checkpoint')
                    state.unlink()
                if event == 'failure':
                    self.assertTrue(failure.is_file())
                    before[failure.name] = failure.read_bytes()
                self.assert_unchanged(before)
                with path.open('r+b') as out:
                    out.truncate(size)

    def test_stream_first_receipts_rechecks_media_and_rejects_stale_coverage(self):
        path, first, ordinal, stamp = self.first_receipt_span(media=True)
        call = self.direct_state_caller()
        def read():
            return call('inspect_task_state', includeNativeInputs=True)['structuredContent']['checkpoint']['snapshot']
        state = read()
        ev = state['nativeInputEvidence']
        self.assert_observed(ev)
        self.assertFalse(ev['latestNativeInputsComplete'])
        saved = self.state_snapshot()
        args = dict(expectedRevision=0, epoch=first['epoch'])
        contract = output_contract('Keep the attachment', 'Review the source')
        pending = call('manage_task_state', action='bind', **args, **contract)
        self.assert_mcp_failure(pending)
        self.assertEqual(pending['structuredContent']['reason'], 'native-input-content-coverage-unknown')
        locators = pending['structuredContent']['nativeInputEvidence']
        self.assertEqual(locators['cursor'], ev['cursor'])
        self.assertFalse(locators['sourceReleaseAllowed'])
        self.assertEqual(locators['enrichments'][0]['partCount'], 4)
        record, = ev['enrichments']
        image = call('read_task_input', expectedReceiptEpoch=first['epoch'], sourcePart=source_part(ev, record, 2))
        self.assert_mcp_success(image)
        self.assertEqual(base64.b64decode(next(x['data'] for x in image['content'] if x['type']=='image')),
                         self.png_fixture())
        self.assert_unchanged(saved)
        review = dict(action='reconcile-input', evidenceCursor=ev['cursor'], **args)
        with path.open('r+b') as out:
            out.seek(-1024, os.SEEK_END)
            original = out.read(1)
            out.seek(-1, os.SEEK_CUR)
            out.write(b'y')
        self.assert_mcp_failure(call('manage_task_state', **review))
        self.assert_unchanged(saved)
        with path.open('r+b') as out:
            out.seek(-1024, os.SEEK_END)
            out.write(original)
        self.assert_mcp_success(call('manage_task_state', **review))
        ready = read()
        self.assert_complete_inputs(ready['nativeInputEvidence'])
        self.assert_mcp_success(call('manage_task_state', action='bind', expectedRevision=0,
                                     epoch=ready['epoch'], **contract))
