'use strict';
// Packaged implementation SHA256: a326ba8935cbcaff2a8e3951395c8cf6d2671cd565fe82539eec37d99c294fa8
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
