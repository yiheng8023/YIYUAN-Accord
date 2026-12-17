'use strict';
// Packaged implementation SHA256: 8c6a9cf8712d39fd2f122120da99a018f263f1764fa440cc641153e427c78785
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
