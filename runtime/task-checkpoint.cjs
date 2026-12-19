'use strict';
// Packaged implementation SHA256: 78c768743061b82e8f192e43bd2391972155f3058d1b74ce3a34ebd0eeca6517
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
