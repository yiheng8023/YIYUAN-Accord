'use strict';
// Packaged implementation SHA256: 30676da44116420861575a97917494ab17ddefca47dd9a75768f5cbc7040765a
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
