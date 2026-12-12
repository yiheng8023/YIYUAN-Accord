'use strict';
// Packaged implementation SHA256: 5c8181fd9e21eb844d0186e25a9cc5cb237533c372bcd21e1607ffa4d25cac32
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
