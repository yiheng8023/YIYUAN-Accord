'use strict';
// Packaged implementation SHA256: d141f9ed1a2ee904e0052b00ff2d981b8d39f742704ef1c0c9bd4ba8db6acaac
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
