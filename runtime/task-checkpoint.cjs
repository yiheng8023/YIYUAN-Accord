'use strict';
// Packaged implementation SHA256: a4e5cfdd444609a92e7bcc8397f5403d93cfd41554be3137d71dcd7facfca3ed
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
