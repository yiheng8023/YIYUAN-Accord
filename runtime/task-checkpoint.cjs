'use strict';
// Packaged implementation SHA256: 295b0c0ceec8711d2d4946709739ff53c3cf1ab7e2963d5a84b9c65c7f74c196
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
