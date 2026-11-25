'use strict';
// Packaged implementation SHA256: 3b4c6f53f7af0de9873a7b8a710609a8206e2f6e6bb43eaabd10fbda5523a2aa
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
