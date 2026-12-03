'use strict';
// Packaged implementation SHA256: 14bcbf408305bc52ca2d910afaa09cc840c1376f7cb3d603f4bcafe6b6eca98a
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
