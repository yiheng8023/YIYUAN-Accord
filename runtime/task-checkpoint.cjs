'use strict';
// Packaged implementation SHA256: c9d24fd0ea15836053e26645c33862eadf224962b30db6b22986584d680b0211
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
