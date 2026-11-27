'use strict';
// Packaged implementation SHA256: d28ab7f8fe668d0c902f6d6042ff5592076e1ab70fb3c7fc0dfe10f2fe4fef06
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
