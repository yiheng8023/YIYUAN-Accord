'use strict';
// Packaged implementation SHA256: 8929d9f23970af586bb04a50f934260fcf97eebc8b881b55a899809e729767f3
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
