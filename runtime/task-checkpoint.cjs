'use strict';
// Packaged implementation SHA256: ca344a21737c571b04d3115b8b44d049d6f91a388dd63644d68d81f6e6aab41d
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
