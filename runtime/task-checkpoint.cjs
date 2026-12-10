'use strict';
// Packaged implementation SHA256: 4347772f0fbcd68ce5528c8270300f9e9e836d802cf4247af035b8d6edf72c82
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
