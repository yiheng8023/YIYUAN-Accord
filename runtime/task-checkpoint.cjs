'use strict';
// Packaged implementation SHA256: e0f41eefe5ea18d599044fcda6fc8fc73c93625b1196aa8fe74ae6ae2871468a
const shared = require('../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs');
module.exports = {...shared,
  entryGuidance: context => shared.entryGuidance(context, __filename),
  hook: event => shared.hook(event, __filename),
};
if (require.main === module) shared.main(__filename);
