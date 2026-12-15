'use strict';
// Packaged implementation SHA256: 24bc4e0f11d6db83f2c3a128ea7d58f0806bea1cd26373be6e8f8e8625346830
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
