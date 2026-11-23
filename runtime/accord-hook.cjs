'use strict';
// Packaged implementation SHA256: 9eb2451ec4b623978deaa54eaaf1cd059ead90b4b80b3309acb1373ccace4017
const {run} = require('../plugins/yiyuan-accord-codex/runtime/accord-hook.cjs');
run(context => require('./task-checkpoint.cjs').entryGuidance(context));
