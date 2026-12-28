// Antigravity supplies one JSON event on stdin. All injected text is static.
// Do not copy input, open a transcript, change tool policy, or resume a turn.
'use strict';

const nonblank = value => typeof value === 'string' && value.trim().length > 0;

function guidance(event) {
  if (event?.hookEventName !== 'PreInvocation' || event.invocationNum !== 0 ||
      !Number.isSafeInteger(event.initialNumSteps) || event.initialNumSteps < 0 ||
      !nonblank(event.conversationId)) return {};

  const lines = ['Accord continuity check. Follow the current request within existing authority.'];
  if (event.initialNumSteps > 1) {
    lines.push('Reconcile corrections against the original inputs. Preserve earlier pauses and unfinished work.');
  }
  if (nonblank(event.rootConversationId) &&
      event.rootConversationId.trim() !== event.conversationId.trim()) {
    lines.push('Stay within the delegated scope. Verify the sole writer before taking over.');
  }
  if (!nonblank(event.cwd) && !(Array.isArray(event.workspacePaths) && event.workspacePaths.some(nonblank))) {
    lines.push('Do not assume a workspace. Search other conversations only within explicitly authorized scope.');
  }
  lines.push('Check pending writes and the actual target before retrying. Respect refusals. Deliver independent work.',
    'Before context loss preserve decisions and unknown effects. A stopped loop cannot prove handoff.');
  return {injectSteps: [{systemMessage: {systemMessage: lines.join(' ')}}]};
}

async function readEvent() {
  const chunks = [];
  let size = 0;
  for await (const chunk of process.stdin) {
    size += chunk.length;
    if (size > 256 * 1024) return {};
    chunks.push(chunk);
  }
  const text = new TextDecoder('utf-8', {fatal: true}).decode(Buffer.concat(chunks));
  return guidance(JSON.parse(text));
}

readEvent().catch(() => ({})).then(reply => process.stdout.write(JSON.stringify(reply) + '\n'));
