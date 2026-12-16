'use strict';
// Packaged implementation SHA256: 5f2dfd6a14f550cd55097a7b682796e6badc5c9b4595946a887f7e065708df5f
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
