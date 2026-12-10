'use strict';
// Packaged implementation SHA256: 0224da7d7ddb9215d2e9ec912ce32fbadf52c296e00d4baf62739b24b61e3886
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
