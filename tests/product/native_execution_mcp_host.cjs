'use strict';
// Deterministic integration fixture: real MCP stdio plus a fixed native peer.
// This is not a provider, model, GUI or actual human authorization observation.
const path = require('node:path');
const {existsSync} = require('node:fs');
const bridge = require('../../plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs');
const capabilities = require('../../plugins/yiyuan-accord-codex/runtime/codex-capabilities.cjs');
const {createOwnedNativeRunner} = require('../../plugins/yiyuan-accord-codex/runtime/external-handoff.cjs');
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const catalogFixture = process.argv[3];
bridge.serve(process.stdin, process.stdout, 'fixed-execution-fixture', {
  nativeFactory: async opts => {
    const mode = process.argv[4] || 'normal';
    const runner = await createOwnedNativeRunner({...opts, executable: process.execPath,
      args: [path.join(__dirname, 'external_handoff_host.cjs'), process.argv[2], mode],
      hostVersion: mode.startsWith('reader-') ? 'fixed-native-fixture-next' : 'fixed-native-fixture', cleanupTimeoutMs: 1000});
    let version = mode === 'reader-empty' ? '' : runner.hostVersion;
    return {...runner, connectionId: process.env.ACCORD_TEST_READER_CONNECTION_ID || runner.connectionId,
      get hostVersion() { return version; },
      request(method, params, deadline, beforeSend) {
        // One snapshot may need several reads. Inject drift at the chosen
        // boundary independently of the history format or page count.
        if ((mode === 'reader-drift-initial' && (params?.includeTurns || method === 'thread/turns/list')) ||
            (mode === 'reader-drift' && existsSync(process.argv[2] + '.reader-reviewed'))) {
          version = 'drifted-reader';
        }
        return runner.request(method, params, deadline, beforeSend ? ref => beforeSend(
          mode === 'reader-bad-ref' ? {...ref, connectionId: 'unbound-reader'} : ref) : undefined);
      }};
  },
  capabilities: catalogFixture ? {
    inventory: options => capabilities.inventory({...options, codexPath: catalogFixture}),
    prepare: (request, options) => capabilities.prepare(request, {...options, codexPath: catalogFixture}),
    prepareBatch: (requests, options) => capabilities.prepareBatch(requests, {...options, codexPath: catalogFixture}),
  } : {
    async inventory({cwd}) { await delay(200); return {schema: 'fixed-no-model-inventory', cwd, skills: [], fixture: true}; },
    async prepare(request, {cwd}) { await delay(200); return {schema: 'fixed-no-model-skill-preparation', cwd, request, fixture: true}; },
  },
}).catch(() => { process.stderr.write('fixed execution fixture stopped\n'); process.exitCode = 1; });
