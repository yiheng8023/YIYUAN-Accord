'use strict';
// Packaged implementation SHA256: 116eaabc3046b052eb02a4f04159de0a9eec0f644533325028448318ca2205d3
const {run} = require('../plugins/yiyuan-accord-codex/runtime/accord-hook.cjs');
run(context => require('./task-checkpoint.cjs').entryGuidance(context));
