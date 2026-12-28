'use strict';
// Packaged implementation SHA256: 9ad580c7fc0997030a5695ea5b1d8117cef6695cd85efd9024ece1cd87fbe732
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
