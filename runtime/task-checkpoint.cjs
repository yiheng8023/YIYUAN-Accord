'use strict';
// Packaged implementation SHA256: 31c6164bf5195826ed9cda0c2be0008ba8aef3f954818ddbb0a93e79e036e244
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
