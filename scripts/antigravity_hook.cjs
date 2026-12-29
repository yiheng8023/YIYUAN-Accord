// Antigravity supplies one JSON event on stdin. All injected text is static.
// Do not copy input, open a transcript, change tool policy, or resume a turn.
'use strict';

const nonblank = value => typeof value === 'string' && value.trim().length > 0;
const exactId = value => nonblank(value) && !/[\s\p{C}\p{Z}]/u.test(value);

// Space the checks out because injected steps can stay in the conversation.
// Neither step counts nor input bytes tell us how many tokens are available.
function checkProgress(invocation) {
  for (let next = 8; next <= invocation; next *= 4) {
    if (invocation === next) return true;
  }
  return false;
}

function guidance(event) {
  if (event?.hookEventName !== 'PreInvocation' ||
      !Number.isSafeInteger(event.invocationNum) || event.invocationNum < 0 ||
      !Number.isSafeInteger(event.initialNumSteps) || event.initialNumSteps < 0 ||
      !nonblank(event.conversationId)) return {};

  const rootKnown = exactId(event.conversationId) && exactId(event.rootConversationId);
  const delegated = rootKnown && event.rootConversationId !== event.conversationId;
  const noWorkspace = !nonblank(event.cwd) &&
    !(Array.isArray(event.workspacePaths) && event.workspacePaths.some(nonblank));
  const opening = event.invocationNum === 0;
  if (!opening && !checkProgress(event.invocationNum)) return {};
  // Invocation zero can recur on a follow-up. A short last input says
  // nothing about the room left after the preceding work.
  const priorSteps = event.initialNumSteps > 1;
  const large = typeof event.lastUserInput === 'string' &&
    Buffer.byteLength(event.lastUserInput) >= 64 * 1024;
  const lines = ['Accord. Be concise.'];
  if (opening) {
    if (priorSteps || delegated) {
      lines.push('Check roles, order, corrections, pauses and exceptions in authorized originals.');
    }
    if (nonblank(event.lastUserInput)) {
      lines.push('Compare the latest input to open work and hold stale drafts.');
    }
    lines.push('Check pending writes at target before retry. New approval cannot settle old effects. Honor refusals.');
  } else {
    // A steering message may have arrived during the turn. The host can
    // also repeat the same prompt, so never infer a fresh instruction here.
    lines.push('Recheck latest input and pauses. A repeated prompt grants no new authority. Hold stale drafts. Resolve unknown effects before retry.');
  }
  if (large) lines.push('Large input. Check gaps.');
  lines.push('Continue independent work. Name who decides. Keep unknowns open. Honor reply permissions.');
  if (noWorkspace) lines.push('Assume no workspace. Use only explicitly authorized history.');
  else lines.push('A default folder grants no authority.');

  // A direct follow-up can reach a peer after the parent stopped. Its final
  // text may be delivered to the parent even when the peer sends no message.
  lines.push('Idle notices can carry full replies. Withhold restricted text unless isolated. Verify changes at source.');
  if (!rootKnown) {
    lines.push('Source role unconfirmed. Preserve evidence and verify responsibility first. Assume no takeover.');
  } else if (delegated) {
    lines.push('Check your current assignment and delegated scope. Report only through an authorized channel.' +
      ' Your parent may receive your reply even without tools. Delegation grants no takeover.');
  } else {
    if (large || priorSteps || !opening) {
      lines.push('Check native window for next input, work, recovery reserve.');
    }
    const location = noWorkspace
      ? ' in this conversation without files' : '';
    lines.push('Before loss, preserve goal, authority, roles, pauses, pending effects and next step' + location +
      '. If needed, hand off to an authorized receiver. Verify read-back, work and sole writer before release. Recheck progress.');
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
