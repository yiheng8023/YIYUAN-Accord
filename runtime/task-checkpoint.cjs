'use strict';
// Packaged implementation SHA256: 62b7f924989e2d31311188526188b53490d52040a5de89a66954c7208173516f
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
