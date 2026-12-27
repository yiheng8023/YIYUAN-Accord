'use strict';
// Packaged implementation SHA256: 3448cea04b904ac66c9df854fdd562b8ea36de41276b93e940ab7f23899df299
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
