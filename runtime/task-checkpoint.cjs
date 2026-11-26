'use strict';
// Packaged implementation SHA256: 0994262f6004e405eee24f938c3299f2b452b076ba32920aa5ff933ff23374ac
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
