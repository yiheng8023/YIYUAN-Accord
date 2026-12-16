'use strict';
// Packaged implementation SHA256: d22dab07d5ea622baf2ffc367f16bccb083c1bc55541248b3b173010f36daf73
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
