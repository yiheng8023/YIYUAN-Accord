'use strict';
// Packaged implementation SHA256: 075e8560dbe5232221510dbf13de20499412c7e42fd818f3f6e6ca9f1882e204
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
