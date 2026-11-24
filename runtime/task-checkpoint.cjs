'use strict';
// Packaged implementation SHA256: 401cc6b2d1196988be98c23691d2e0b4805acc966a2f256091fbae39d10746e7
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
