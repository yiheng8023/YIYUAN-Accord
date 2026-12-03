'use strict';
// Packaged implementation SHA256: c547e132e81d56aae225a9b36dcac13977b94e982f657ee4aabac534ad49baf3
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
