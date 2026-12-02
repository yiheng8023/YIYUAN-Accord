'use strict';
// Packaged implementation SHA256: 6a8cff596d4546efee8d40a5c8d8a7674a7b506fe59a321dcd283ccbacbbe9b4
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
