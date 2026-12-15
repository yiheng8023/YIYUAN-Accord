'use strict';
// Packaged implementation SHA256: 4661fc07bcab6930d19a453c1b9d993365764e4f233bcfc778069c28f735eb09
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
