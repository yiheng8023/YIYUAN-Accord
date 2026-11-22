'use strict';
// Packaged implementation SHA256: 0349d608ce2a13120f17e2913a5673b985ddb1fb08a928ace71bbca3bc0ee0e2
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
