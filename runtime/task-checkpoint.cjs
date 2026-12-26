'use strict';
// Packaged implementation SHA256: 03aa375d4c605c67a708f4b1a5adfec69cb797aa2a132275a21d6cad3eb091b4
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
