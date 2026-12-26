'use strict';
// Packaged implementation SHA256: 79b3925f5c504152b51ffd4c9d06eda070469aa1da50782cc98c6d3e6bd21695
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
