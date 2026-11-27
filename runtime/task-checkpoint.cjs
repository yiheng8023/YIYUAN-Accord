'use strict';
// Packaged implementation SHA256: 1ac123e4403cb39bfba7bee905525cc6c2e0fb90d105fd2e04201fb8fd31e59d
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
