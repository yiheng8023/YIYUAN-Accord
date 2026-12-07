'use strict';
// Packaged implementation SHA256: 7066a6d24316f4e31ef483c5633aa6f051e13684979289bc0c49991cba48f04b
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
