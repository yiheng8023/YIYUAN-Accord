'use strict';
// Packaged implementation SHA256: 4ce5ec2608aece8827e34f6b3dd8b1741411e947a6c1fdefe98f4942ebdf723d
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
