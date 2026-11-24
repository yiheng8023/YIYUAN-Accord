'use strict';
// Packaged implementation SHA256: e774f0b4c5d715dc59866ae4308ba97e352320cccd9e9817fac4381b39b21a5b
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
