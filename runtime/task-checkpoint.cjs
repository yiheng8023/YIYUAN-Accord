'use strict';
// Packaged implementation SHA256: ade34975849393187bff0dcc27e229e396e23c8469c4cc68b33fa480d6b438d2
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
