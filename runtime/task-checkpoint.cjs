'use strict';
// Packaged implementation SHA256: e3b04ca6f25eb1f646038f5d9571d675f3698fa5651a36c10796259dcee00cc7
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
