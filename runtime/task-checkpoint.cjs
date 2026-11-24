'use strict';
// Packaged implementation SHA256: bcf8019f2fc35bfa6d5dcbdf640feaa825319cc4129625ec82475654b4564ed1
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
