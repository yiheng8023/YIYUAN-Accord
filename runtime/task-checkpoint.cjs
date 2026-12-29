'use strict';
// Packaged implementation SHA256: cd2467a5a199d8951a2cd32afe789acef514cda122764b3a72b6d8a720cfa087
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
