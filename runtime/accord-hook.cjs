'use strict';
// Packaged implementation SHA256: ea9842b82b2b22e33c5d75bdc4d18e58a651260164d795b4e0502dc27a622809
const {run} = require('../plugins/yiyuan-accord-codex/runtime/accord-hook.cjs');
run(context => require('./task-checkpoint.cjs').entryGuidance(context));
