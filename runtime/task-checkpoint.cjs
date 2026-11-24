'use strict';
// Packaged implementation SHA256: c4c6e06675203c2f5c7cfb6da26475a7515480205792ec245745a18119894313
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
