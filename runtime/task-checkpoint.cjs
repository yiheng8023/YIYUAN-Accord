'use strict';
// Packaged implementation SHA256: 0feb239f79f36f04102c3e00853278a5114ebb5fea2ce607685a2f28d6f7bad1
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
