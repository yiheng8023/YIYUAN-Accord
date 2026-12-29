'use strict';
// Packaged implementation SHA256: 7612bab31ed11961ea276314a3160e475601cd30f5cf83dd7aec701fd8d48467
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
