'use strict';
// Packaged implementation SHA256: abb5684ad5e8d7a4431f071bbc19cbfaf7199392f65e3124a7cb50b2791749ce
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
