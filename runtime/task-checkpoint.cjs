'use strict';
// Packaged implementation SHA256: 69c9666fcc958e362ec9eb98641df9a9e7a9b768950c3724bdfbe41d210b6c47
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
