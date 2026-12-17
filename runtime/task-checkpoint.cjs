'use strict';
// Packaged implementation SHA256: 9285ba05f51d364183bbe9d735f8ce38bce19046702ea8e87300c1f70001a173
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
