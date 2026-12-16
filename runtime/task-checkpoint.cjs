'use strict';
// Packaged implementation SHA256: b307cc1794d7e51c4c077ba370b4d344072a1ee8d61a34dfcf1d821ff96a4510
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
