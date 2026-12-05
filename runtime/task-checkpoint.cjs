'use strict';
// Packaged implementation SHA256: 8724e1540503be1f2303729a0daf03ba9a4637e321eafc24fe0e8ce2a91890e9
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
