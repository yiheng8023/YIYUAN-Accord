'use strict';
// Packaged implementation SHA256: 7c664851a39fab373bbb7854c5761306454b10fd80da344863352c9165658ca8
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
