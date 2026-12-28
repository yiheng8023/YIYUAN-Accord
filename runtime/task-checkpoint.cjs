'use strict';
// Packaged implementation SHA256: c81ec74118ac4c3eebdabe1b044630f2409bfa89360f3eefa5701301dd3e22b0
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
