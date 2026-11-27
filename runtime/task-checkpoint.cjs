'use strict';
// Packaged implementation SHA256: 52c4efa5f82ca08f23a5d2c634378b168e956d79cd14b62d1be7464b00ca003f
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
