'use strict';
// Packaged implementation SHA256: 671e18a94751aeca3cd9d9f57f73e9d19281bf8b8e5afa605c024eda3d8b9c4e
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
