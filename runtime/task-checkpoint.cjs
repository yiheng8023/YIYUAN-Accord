'use strict';
// Packaged implementation SHA256: 6f6fde82c841f5664aaeef3cceda0eb23c23141db2d3bd1c4b9bb6b404615c40
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
