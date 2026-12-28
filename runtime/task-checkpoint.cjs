'use strict';
// Packaged implementation SHA256: 541f82ed0b68bdff9e39db9e66f033e68a08808bcb56532466d5571a544109e9
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
