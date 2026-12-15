// The development builder embeds the shared text in the distributable extension.
const guidance = /* compiled guidance */ null;

export default function accord(pi) {
  if (!guidance) {
    throw new Error("Build this extension with scripts/build_pi_extension.py first.");
  }
  // The single-file extension has no sibling Markdown files.
  const inline = (text) => text
    .replaceAll("[Chinese translation](meta-guidance.zh-CN.md)", "Chinese translation")
    .replaceAll("[Chinese source](meta-guidance.zh-CN.md)", "Chinese source");
  const parts = guidance.map(inline);
  const section = parts.join("\n\n");
  const copies = (text, fragment) => text.split(fragment).length - 1;
  const heading = parts[0].split("\n\n", 2).join("\n\n");
  const normalize = text => inline(text).replace(/\r\n/g, "\n");
  // An isolated caller can budget one more text request. Normal sessions
  // never register a turn boundary or incur its context projection.
  const flag = "accord-require-reply";
  pi.registerFlag?.(flag, {type: "string", default: "off",
    description: "Use =once for one extra request on an empty first reply with --no-tools --no-session"});
  let first = true, detach;
  function disarm() {
    detach?.();
    detach = undefined;
  }
  function checkReply(event, ctx) {
    disarm();
    if (!first) return;
    first = false;
    if (event.messageType !== "user" || pi.getFlag?.(flag) !== "once" ||
        ctx.sessionManager.getSessionFile() !== undefined || pi.getActiveTools().length) return;
    detach = pi.on("turn_end", (turn, current) => {
      if (!detach) return;
      disarm();
      const {context, message} = turn;
      if (turn.turnIndex !== 0 || turn.outcome !== "completed" || current.signal?.aborted ||
          current.sessionManager.getSessionFile() !== undefined ||
          turn.continue || turn.entries.length || turn.toolResults.length || pi.getActiveTools().length ||
          context?.pendingMessages.length !== 0 || context.canContinue ||
          context.llmMessages.filter(m => m.role !== "system").map(m => m.role).join() !== "user,assistant" ||
          message.role !== "assistant" || message.stopReason !== "stop" ||
          !message.content.every(p => p.type === "thinking" ? !p.redacted :
            p.type === "text" && typeof p.text === "string" && !/[^\s\p{C}]/u.test(p.text))) return;
      return {continue: true, entries: [{type: "custom_message", customType: "accord-empty-reply",
        content: "The requested reply was empty. Answer the original request from the available material without tools.",
        display: false}]};
    });
  }
  let warned = false, pending, expectedHeadings, expectedCopies;
  function warn(ctx, missing = false) {
    if (warned) return;
    warned = true;
    const message = missing
      ? "Accord guidance is missing from the active prompt. Check which extension replaces the system prompt."
      : "Accord guidance may overlap. Check pi list and -e, then use one copy in a fresh session.";
    if (ctx.hasUI) ctx.ui.notify(message, "warning");
    else console.error(message);
  }
  pi.on("before_agent_start", (event, ctx) => {
    checkReply(event, ctx);
    const prompt = normalize(event.systemPrompt);
    const options = event.systemPromptOptions;
    pending = options ?? null;
    const slot = options?.sections?.yiyuan_accord;
    expectedHeadings = copies(prompt, heading);
    expectedCopies = copies(prompt, section);
    // A project file or a neighboring extension may quote any part of the Skill.
    if (options?.sections && options.forceSystemPrompt === undefined) {
      if (slot !== undefined) {
        expectedCopies = Math.max(1, expectedCopies);
        if (slot !== section) warn(ctx);
        return;
      }
      options.sections.yiyuan_accord = section;
      expectedHeadings++;
      expectedCopies++;
      return;
    }
    // Fixed prompts bypass all sections. Older extensions append a complete block.
    if (prompt.endsWith(section)) return;
    if (slot !== undefined || (prompt.includes(heading) && prompt.endsWith(parts.at(-1)))) return warn(ctx);
    const preloaded = prompt.endsWith(parts[0]);
    if (!preloaded) expectedHeadings++;
    expectedCopies++;
    const addition = preloaded ? parts.slice(1).join("\n\n") : section;
    if (options?.sections) options.sections.yiyuan_accord = addition;
    return { systemPrompt: [event.systemPrompt, addition].join("\n\n") };
  });
  // Later handlers may append or replace the prompt. Observe without rewriting it.
  pi.on("agent_start", (_, ctx) => {
    const options = pending;
    pending = undefined;
    if (warned || options === undefined) return;
    const prompt = normalize(ctx.getSystemPrompt());
    if (options?.sections && options.forceSystemPrompt === undefined) {
      if (options.sections.yiyuan_accord !== section || !prompt.includes(section)) warn(ctx, true);
    } else if (copies(prompt, section) < expectedCopies) warn(ctx, true);
    else if (copies(prompt, heading) > expectedHeadings) warn(ctx);
  });
}
