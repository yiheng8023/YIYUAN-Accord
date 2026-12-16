'use strict';
// Packaged implementation SHA256: 8a9063fdebe5d5a7f7ecdfdd919e332ada639c496a874a8e11fdee296284dc70
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
