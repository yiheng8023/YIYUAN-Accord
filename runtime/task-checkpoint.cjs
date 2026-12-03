'use strict';
// Packaged implementation SHA256: a3f216c7d1358e4b33eda9ccaca89b03e666151f00955960ec4e13910bc5c8e8
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
