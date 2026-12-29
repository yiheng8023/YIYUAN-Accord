'use strict';
// Packaged implementation SHA256: 476d9c4bbfb32745867f773ccc324354ca59047c2c899edeb8384acda7cf96be
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
