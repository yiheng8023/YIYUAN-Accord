'use strict';
// Packaged implementation SHA256: 3dd0fb03a1d57ec5f6604ac23b746c3360b5244fc36f8dc20e55868920968aca
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
