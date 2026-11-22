'use strict';
// Packaged implementation SHA256: 34fd7a9534a792f10fd90c95228c798f982ea8fe9d0946874f36108949021794
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
