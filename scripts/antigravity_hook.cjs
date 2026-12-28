// Antigravity supplies one JSON event on stdin. All injected text is static.
// Do not copy input, open a transcript, change tool policy, or resume a turn.
'use strict';

const nonblank = value => typeof value === 'string' && value.trim().length > 0;

// Space the checks out because injected steps can stay in the conversation.
// Neither step counts nor input bytes tell us how many tokens are available.
function checkProgress(invocation) {
  for (let next = 8; next <= invocation; next *= 4) {
    if (invocation === next) return true;
  }
  return false;
}

function guidance(event) {
  if (event?.hookEventName !== 'PreInvocation' || !Number.isSafeInteger(event.invocationNum) ||
      !Number.isSafeInteger(event.initialNumSteps) || event.initialNumSteps < 0 ||
      !nonblank(event.conversationId)) return {};

  const delegated = nonblank(event.rootConversationId) &&
    event.rootConversationId.trim() !== event.conversationId.trim();
  const lines = ['Accord continuity check.'];
  if (event.invocationNum === 0) {
    if (event.initialNumSteps > 1 || delegated) {
      lines.push('Recover roles, work order, corrections and pauses from authorized originals. Ask the source for missing evidence before asking the user.');
    }
    if (!nonblank(event.cwd) && !(Array.isArray(event.workspacePaths) && event.workspacePaths.some(nonblank))) {
      lines.push('Assume no workspace. Search history only within explicitly authorized scope.');
    }
    if (typeof event.lastUserInput === 'string' && Buffer.byteLength(event.lastUserInput) >= 64 * 1024) {
      lines.push('Large input. Check completeness and preserve prior decisions before expanding context.');
    }
    lines.push('Check pending writes and the actual target before retrying. A new approval cannot settle an unknown earlier result. Respect refusals. Continue independent work.');
  } else if (!checkProgress(event.invocationNum)) return {};

  if (delegated) {
    lines.push('Stay within the delegated scope. Return evidence or gaps to the source. Delegation grants no takeover.');
  } else {
    lines.push('If progress or recovery is at risk, preserve the goal, authority, roles, pauses, pending effects and next step now. Start authorized handoff if needed. Verify a single writer and continued work after release.');
  }
  return {injectSteps: [{systemMessage: {systemMessage: lines.join(' ')}}]};
}

async function readEvent() {
  const chunks = [];
  let size = 0;
  for await (const chunk of process.stdin) {
    size += chunk.length;
    if (size > 1024 * 1024) return {};
    chunks.push(chunk);
  }
  const text = new TextDecoder('utf-8', {fatal: true}).decode(Buffer.concat(chunks));
  return guidance(JSON.parse(text));
}

readEvent().catch(() => ({})).then(reply => process.stdout.write(JSON.stringify(reply) + '\n'));
