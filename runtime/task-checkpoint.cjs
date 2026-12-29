'use strict';
// Packaged implementation SHA256: c3b1d04c49098b1c544e120f86fe7c3a7d59a6a208d06b75bcd793a66b7c69eb
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
