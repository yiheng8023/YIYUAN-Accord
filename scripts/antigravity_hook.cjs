// Antigravity supplies one JSON event on stdin. All injected text is static.
// Do not copy input, open a transcript, change tool policy, or resume a turn.
'use strict';

const nonblank = value => typeof value === 'string' &&
  /[^\s\p{Default_Ignorable_Code_Point}\p{Cc}\p{Cf}\u2800]/u.test(value);
const exactId = value => nonblank(value) && !/[\s\p{C}\p{Z}\p{Default_Ignorable_Code_Point}\u2800]/u.test(value);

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
  const lines = ['Accord.'];
  if (opening) {
    if (priorSteps || delegated) {
      lines.push('Check originals: roles, order, corrections, exceptions.');
    }
    if (nonblank(event.lastUserInput)) {
      lines.push('Compare the latest input. Hold stale drafts.');
    }
    lines.push('Check pending writes at target despite approval.');
  } else {
    // A steering message may have arrived during the turn. The host can
    // also repeat the same prompt, so never infer a fresh instruction here.
    lines.push('Check progress, latest input, pauses. A repeated prompt grants nothing. Hold stale drafts. Check effects before retry. Do independent work.');
  }
  // A denial can occur before the first progress reminder. Count the
  // attempt even if the host returns success with an error in the output.
  lines.push('Failed tries count. Hold denied actions. No wider retry.');
  if (large) lines.push('Large input: check gaps.');
  lines.push('Keep unknowns open. Honor reply permissions.');
  if (noWorkspace) lines.push('No workspace. Only explicitly authorized history.');
  else lines.push('A default folder grants no authority.');

  // A direct follow-up can reach a peer after the parent stopped. Its final
  // text may be delivered to the parent even when the peer sends no message.
  lines.push('Idle notices can carry full replies. Withhold restricted text unless isolated. Verify changes at source.');
  if (!rootKnown) {
    lines.push('Name who decides. Source role unconfirmed. Preserve evidence and verify responsibility first. Assume no takeover.');
  } else if (delegated) {
    // A delegated message can be cut independently of lastUserInput. Quoted
    // notices and the size of this event cannot establish a delivery failure.
    lines.push('Name who decides. Check your current assignment and delegated scope.' +
      ' Keep roles, holds and prior outcomes distinct across turns.' +
      ' If cut short, hold affected work. Seek only the missing part from the sender if allowed.' +
      ' Report only through an authorized channel. Your parent may receive replies without tools.' +
      ' Delegation grants no takeover. Verify any change of owner.');
  } else {
    // The host can wake the old parent with a reply after it released the work.
    lines.push('Wakeup grants no writes.');
    if (large || priorSteps || !opening) {
      lines.push('Check native window, next input, reserve.');
    }
    const location = noWorkspace
      ? ' here. No file by default' : '';
    lines.push('Before loss preserve goal, roles, authority, pauses, pending effects, next step' + location + '.');
    // A delegated author can get a direct correction after the reviewer exits.
    // Use the space on a short opening turn to spell out the outbound check.
    if (opening && !large && !priorSteps) {
      lines.push('Name who decides. Limit delegation prompt to only permitted context needed later:' +
        ' role limits, holds, each prior outcome, allowed reply tools.' +
        ' Distinguish failures from unknowns. Verify the actual brief.');
    } else {
      lines.push('Name who decides. Limit delegation prompts to permitted roles, holds, outcomes, reply tools.');
    }
    lines.push('Owner only: if local recovery fails, hand off to an authorized receiver. Check readback, sole writer and work before and after release.');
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
