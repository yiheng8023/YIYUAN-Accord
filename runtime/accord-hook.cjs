'use strict';
// Packaged implementation SHA256: 17e125262b58202d3230dac891d5ef9469ecc9d6bd2d5db1c72dab1e564bc48c
const {run} = require('../plugins/yiyuan-accord-codex/runtime/accord-hook.cjs');
run(context => require('./task-checkpoint.cjs').entryGuidance(context));
