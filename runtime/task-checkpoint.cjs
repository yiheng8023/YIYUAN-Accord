'use strict';
// Packaged implementation SHA256: 69d034e317d1b1baa38bd10a516b394b7875d7365ea66ee8c6459f134037d356
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
