'use strict';
// Packaged implementation SHA256: 45107f30ae2539add4b8ae59d45837825b257b51f08ab363ed4dcec458e2970a
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
