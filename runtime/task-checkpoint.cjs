'use strict';
// Packaged implementation SHA256: b999d35eefcf4606de0e9cfcfedcd808f45c7a2998ba51c28a37b6dd1d0dc3d1
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
