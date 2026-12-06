'use strict';
// Packaged implementation SHA256: 8fa2ef6b2f47609542f7570174ef258f8bfa91c1ee38f79e9f38a4d0049c0f18
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
