'use strict';
// Packaged implementation SHA256: e9a9477d8a8e3eacf3f0b049b5d6bfffff06497fa1da25cbd9eb7a14a47733b4
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
