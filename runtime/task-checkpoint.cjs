'use strict';
// Packaged implementation SHA256: 0820f9598552dc150dab95e5ac210db255903a6a825ea5b7bd371ae22171e55c
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
