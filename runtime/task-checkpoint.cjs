'use strict';
// Packaged implementation SHA256: 79a38fcefa7bb912b1c9fa4fec2a16ecccd933f454f398e0ff5936bbf0c7b844
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
