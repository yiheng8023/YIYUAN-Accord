'use strict';
// Packaged implementation SHA256: 16139566e5eb0d6afc77ea4a3299964325493fa239542bfd7b465b10850ba9ab
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
