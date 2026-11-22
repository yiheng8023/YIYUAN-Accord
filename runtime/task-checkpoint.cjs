'use strict';
// Packaged implementation SHA256: 04486e37f74b463e29827b452c3034e82ee01abdd2834fd75db34c6f50d47365
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
