'use strict';
// Packaged implementation SHA256: 500f9560748084c8c09f690433af994fa22401e76625e129084ae89dcacfa6b8
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
