'use strict';
// Packaged implementation SHA256: cec7b1d1cffa55d86a9a2202346733b96f47cc6dc1ea3f11bd3cd7cd465f6d64
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
