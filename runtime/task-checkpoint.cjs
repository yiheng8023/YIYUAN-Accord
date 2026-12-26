'use strict';
// Packaged implementation SHA256: 2fffce0b30e2687d26a1143a8a06d17256f1ebb2d0e72dc9960892fc60599a84
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
