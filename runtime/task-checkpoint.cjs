'use strict';
// Packaged implementation SHA256: 0aa465c49f179952ccb544769bac46a525263c88ceb4e25ad1ca3194647856ad
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
