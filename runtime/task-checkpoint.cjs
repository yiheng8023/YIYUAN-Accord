'use strict';
// Packaged implementation SHA256: ce86b11c7e577fb8204339cacbb8adbd61730bcac4d25c78dc783b4852a67e4b
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
