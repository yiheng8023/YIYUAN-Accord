'use strict';
// Packaged implementation SHA256: 6b9663de8ea5cb9f866fdc0ba58c9c662dc6a2e9caf612ae5add7a9ec223f341
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
