'use strict';
// Packaged implementation SHA256: bad9a3d034f8eb6b8ee1b323c4f1b0286bb395a489857ca802ab2f11da3658fd
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
