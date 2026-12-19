'use strict';
// Packaged implementation SHA256: 2016175bda20102abeb70920eab92ac7d676c3149d078b1c697e07086547fc6d
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
