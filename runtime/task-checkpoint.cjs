'use strict';
// Packaged implementation SHA256: 23cecfcaeaa20ccd4ea99c6fa936299c373a5afdc1a621c3fc5c38ba870dce87
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
