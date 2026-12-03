'use strict';
// Packaged implementation SHA256: 58f8c43635385a4934f088612a3c22574c252fcde845af10a2535688a1386cad
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
