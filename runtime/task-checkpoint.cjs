'use strict';
// Packaged implementation SHA256: 464910e5b9328c384f6cc9a713913e3edc46d7371fc8858fee6f55733ef81b90
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
