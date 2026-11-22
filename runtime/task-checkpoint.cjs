'use strict';
// Packaged implementation SHA256: f2afce0d3d6f5cf00ed36e37cc9435d5d853506a00486a1f051fb9656ff07383
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
