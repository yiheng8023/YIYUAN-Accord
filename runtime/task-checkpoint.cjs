'use strict';
// Packaged implementation SHA256: 001bd982b8f9e2d36f1819eaa41303861c25c9a9f3240cfba516eceeae099898
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
