'use strict';
// Packaged implementation SHA256: 9609beec32f4948c308eface54cd4cd05298b8a983160415a6167f715a9b47d6
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
