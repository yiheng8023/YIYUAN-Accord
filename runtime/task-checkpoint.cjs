'use strict';
// Packaged implementation SHA256: 34fff7ff7b599d46e216f5ffce5a374f262e3ded589119df29d20d4cb2ec8330
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
