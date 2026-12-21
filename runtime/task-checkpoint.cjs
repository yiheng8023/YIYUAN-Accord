'use strict';
// Packaged implementation SHA256: de1bcd10fa327ee770531c2d725909ed3816d14c8b23e2f255ed62679fa85047
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
