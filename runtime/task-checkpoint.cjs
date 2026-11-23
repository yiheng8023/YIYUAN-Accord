'use strict';
// Packaged implementation SHA256: 576b8e2304476329a4c3672fe51c156a20dcc33eda231b23bc61ea936bc6ab97
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
