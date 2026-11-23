'use strict';
// Packaged implementation SHA256: 26b677846b035f0e4f617b5778776835b0100a091327657c9cc9c3c5914e5870
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
