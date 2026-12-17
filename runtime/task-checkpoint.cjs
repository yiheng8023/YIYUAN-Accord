'use strict';
// Packaged implementation SHA256: 72e91deacbf8b799a7673951c07d0ad6c3f9eca350247993db3c00eae0a0e75d
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
