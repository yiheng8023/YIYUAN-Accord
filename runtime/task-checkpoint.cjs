'use strict';
// Packaged implementation SHA256: 03ad17bbfc5f3abd2e6a1be387b2ecf1cadcafe7d60dfaf1f89e7fcd86769d57
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
