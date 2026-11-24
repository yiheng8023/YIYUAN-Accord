'use strict';
// Packaged implementation SHA256: bf2f04cbbb9cdc7224b65575f6ee482cf7827a3ad6f8e5169bb45577605f0170
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
