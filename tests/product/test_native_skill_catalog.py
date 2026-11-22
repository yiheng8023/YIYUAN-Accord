"""Read-only Skill catalog behavior at the native MCP boundary."""

import json
import os
import unittest

from tests.product.test_native_state_mcp import NativeStateMcpFixture


class NativeSkillCatalogTests(NativeStateMcpFixture, unittest.TestCase):
    def test_readonly_skill_catalog_uses_the_native_inventory_and_validates_its_scope(self):
        fixture, _ = self.execution_skill()
        _, responses, send, legacy = self.start_execution_wire(capability_cli=fixture)

        def search(arguments):
            request_id = send('tools/call', {**self.params, 'name': 'search_skill_catalog', 'arguments': arguments})
            response = responses.get(timeout=5)
            self.assertEqual(response['id'], request_id, response)
            return response['result']

        args = {'cwd': str(self.work), 'skillQuery': ['接续', 'unused description']}
        self.catalog_workspace(send, responses, turn_id='previous-turn')
        self.assertEqual(search(args)['structuredContent']['reason'], 'native-workspace-unavailable')
        self.catalog_workspace(send, responses)
        result = search(args)
        self.assertFalse(result['isError'], result)
        value = result['structuredContent']
        previous = legacy('inventory', skillQuery=args['skillQuery'])['structuredContent']
        self.assertEqual(value['totalMatches'], 2)
        self.assertEqual(value['skills'], previous['skills'])
        self.assertEqual(json.loads(result['content'][0]['text']), value)
        self.assertNotIn('nativePreparation', value['skillUse'])
        empty = search({**args, 'skillQuery': 'no-such-native-match'})
        self.assertFalse(empty['isError'], empty)
        self.assertEqual(empty['structuredContent']['totalMatches'], 0)
        self.assertGreater(empty['structuredContent']['enabledSkillCount'], 0)
        before = self.files()
        for invalid, reason in (
                ({'cwd': str(self.work)}, 'explicit-workspace-and-skill-query-required'),
                ({**args, 'action': 'cancel'}, 'explicit-workspace-and-skill-query-required'),
                ({**args, 'skillQuery': []}, 'INVALID_INPUT'),
                ({**args, 'cwd': str(self.root/'missing')}, 'native-workspace-mismatch'),
                ({**args, 'cwd': str(self.root)}, 'native-workspace-mismatch')):
            with self.subTest(invalid=invalid):
                unavailable = search(invalid)
                self.assertTrue(unavailable['isError'], unavailable)
                self.assertEqual(unavailable['structuredContent']['reason'], reason)
                self.assertNotIn('skills', unavailable['structuredContent'])
        if os.name == 'nt':
            network = search({**args, 'cwd': r'\\not-a-local-root\lookup'})
            self.assertEqual(network['structuredContent']['reason'], 'local-workspace-required')
        source = self.params['_meta']['x-codex-turn-metadata']
        self.catalog_workspace(send, responses, cwd=self.root)
        self.assertEqual(search(args)['structuredContent']['reason'], 'native-workspace-unavailable')
        source['turn_id'] = 'missing-workspace-turn'
        missing = self.root/'missing'
        self.catalog_workspace(send, responses, cwd=missing)
        self.assertEqual(search({**args, 'cwd': str(missing)})['structuredContent']['reason'], 'execution-directory-missing')
        source['thread_id'] = 'child-review'
        fallback = search(args)
        self.assertTrue(fallback['isError'], fallback)
        self.assertEqual(fallback['structuredContent']['reason'], 'shared-session-scope-requires-reconciliation')
        self.assertEqual(fallback['structuredContent']['inventoryRead']['args'],
                         ['inventory', '--cwd', str(self.work), '--skill-query', '接续', '--skill-query', 'unused description'])
        del source['turn_id']
        self.assertEqual(search(args)['structuredContent']['reason'], 'native-call-metadata-unavailable')
        self.assertEqual(self.files(), before)
        self.assertFalse(self.state.exists())

    def test_readonly_skill_catalog_leaves_an_owned_execution_untouched(self):
        contract = self.execution_contract()
        _, responses, send, execute = self.start_execution_wire()
        operation_id = self.execution_intake(execute, contract)
        # Changing a protected input would stop the execution if this lookup
        # passed through the ordinary execution observer.
        (self.work/'drain.json').write_text('changed quiescence evidence', encoding='utf-8')
        before = self.files()
        self.catalog_workspace(send, responses)
        request_id = send('tools/call', {**self.params, 'name': 'search_skill_catalog',
            'arguments': {'cwd': str(self.work), 'skillQuery': 'review'}})
        response = responses.get(timeout=5)
        self.assertEqual(response['id'], request_id, response)
        self.assertFalse(response['result']['isError'], response)
        self.assertEqual(self.files(), before)
        execute('inspect', operationId=operation_id)
        self.execution_at_phase(execute, operation_id, 'cancelled-held')
        self.assertNotEqual(self.files(), before)

    def test_readonly_skill_catalog_distinguishes_failed_native_list_from_zero_matches(self):
        fixture, _ = self.execution_skill(catalog_mode='foreign-cwd')
        _, responses, send, _ = self.start_execution_wire(capability_cli=fixture)
        self.catalog_workspace(send, responses)
        request_id = send('tools/call', {**self.params, 'name': 'search_skill_catalog',
            'arguments': {'cwd': str(self.work), 'skillQuery': 'sample'}})
        response = responses.get(timeout=5)
        self.assertEqual(response['id'], request_id, response)
        self.assertTrue(response['result']['isError'], response)
        value = response['result']['structuredContent']
        self.assertEqual((value['state'], value['reason']), ('unavailable', 'NATIVE_QUERY_FAILED'))
        self.assertNotIn('totalMatches', value)
        self.assertTrue(value['process']['closeObserved'])
        self.assertFalse(self.state.exists())
