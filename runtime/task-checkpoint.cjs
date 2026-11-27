'use strict';
// Packaged implementation SHA256: 88cec87cad6cf299dff1d87fd4b1e0d261544b852e4eba416e89529d895ffd45
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
