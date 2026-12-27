'use strict';
// Packaged implementation SHA256: 5a46db0afc564772fbe111c74dea332040ed123f08cf7c5f3bb00306ea3d71f6
const {run} = require('../plugins/yiyuan-accord-codex/runtime/accord-hook.cjs');
run(context => require('./task-checkpoint.cjs').entryGuidance(context));
