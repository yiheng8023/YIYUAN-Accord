'use strict';
// Packaged implementation SHA256: fb12da553adbd77f3039ce115d6cbc7857188e2ef218ac767a15a62bc853b247
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
