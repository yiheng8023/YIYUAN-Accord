'use strict';
// Packaged implementation SHA256: e9afdbcaf0895b52c58dc401657a861e8f42ee51750a5deebe27caf0b220fafe
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
