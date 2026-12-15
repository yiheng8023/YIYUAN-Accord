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
  const title = parts[0].split("\n", 1)[0];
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
  let warned = false;
  function warn(ctx) {
    if (warned) return;
    warned = true;
    const message = "Accord guidance may overlap. Check pi list and -e, then use one copy in a fresh session.";
    if (ctx.hasUI) ctx.ui.notify(message, "warning");
    else console.error(message);
  }
  pi.on("before_agent_start", (event, ctx) => {
    checkReply(event, ctx);
    const prompt = inline(event.systemPrompt).replace(/\r\n/g, "\n");
    const missing = parts.filter((part) => !prompt.includes(part));
    if (!missing.length) return;
    const options = event.systemPromptOptions;
    // Two releases can share the same foundation but disagree on a task duty.
    if (options?.sections?.yiyuan_accord !== undefined ||
        (prompt.includes(title) && prompt.includes(parts.at(-1)))) {
      return warn(ctx);
    }
    // Even with a fixed prompt, a later copy checks this slot before
    // appending its own revision. Keep all neighboring sections intact.
    if (options?.sections) {
      options.sections.yiyuan_accord = missing.join("\n\n");
      if (options.forceSystemPrompt === undefined) return;
    }
    return { systemPrompt: [event.systemPrompt, ...missing].join("\n\n") };
  });
  // A legacy extension can run after this handler. Never rewrite its contribution.
  pi.on("agent_start", (_, ctx) => {
    if (warned) return;
    const prompt = ctx.getSystemPrompt();
    if (prompt.indexOf(title) !== prompt.lastIndexOf(title) && prompt.includes(parts.at(-1))) warn(ctx);
  });
}
