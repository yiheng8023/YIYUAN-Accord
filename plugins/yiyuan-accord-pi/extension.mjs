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
  const framed = "<yiyuan_accord>\n" + section + "\n</yiyuan_accord>";
  const heading = parts[0].split("\n\n", 2).join("\n\n");
  const normalize = text => inline(text).replace(/\r\n/g, "\n");
  // An isolated caller can budget one continuation. Normal sessions
  // never register a settlement boundary or incur its context projection.
  const flag = "accord-require-reply";
  pi.registerFlag?.(flag, {type: "string", default: "off",
    description: "Use =once for one text-only continuation after an empty reply with --no-tools --no-session (Pi may retry requests)"});
  let first = true, detach;
  function disarm() {
    detach?.();
    detach = undefined;
  }
  function checkReply(event, ctx) {
    disarm();
    if (!first) return;
    first = false;
    if (event.messageType !== "user" || event.images?.length || pi.getFlag?.(flag) !== "once" ||
        ctx.sessionManager.getSessionFile() !== undefined || pi.getActiveTools().length) return;
    // Pi can retry after turn_end(error). Only act after its recovery and queue handling.
    detach = pi.on("agent_before_settle", (end, current) => {
      if (!detach) return;
      disarm();
      const {context} = end;
      if (end.outcome !== "completed" || current.signal?.aborted || pi.getFlag(flag) !== "once" ||
          current.sessionManager.getSessionFile() !== undefined || pi.getActiveTools().length ||
          end.continue !== false || end.entries?.length !== 0 || context?.pendingMessages?.length !== 0 ||
          context.canContinue !== false || !Array.isArray(context.llmMessages)) return;
      const messages = context.llmMessages.filter(m => m?.role !== "system");
      const [user, message] = messages;
      // Pi normalizes attachments after before_agent_start. Check the actual input too.
      if (messages.length !== 2 || user?.role !== "user" ||
          !(typeof user.content === "string" || Array.isArray(user.content) && user.content.length &&
            user.content.every(p => p?.type === "text" && typeof p.text === "string")) ||
          message?.role !== "assistant" || message.stopReason !== "stop" || !Array.isArray(message.content) ||
          !message.content.every(p => p?.type === "thinking" ? !p.redacted :
            p?.type === "text" && typeof p.text === "string" &&
            !/[^\s\p{C}\p{Default_Ignorable_Code_Point}]/u.test(p.text))) return;
      // The projection hides failed attempts. Permit only empty errors removed by Pi.
      const branch = current.sessionManager.getBranch?.();
      if (!Array.isArray(branch)) return;
      const rows = branch.filter(e => e.type !== "model_change" && e.type !== "thinking_level_change" &&
        e.type !== "session_info" && !(e.type === "message" && e.message?.role === "system"));
      if (rows[0]?.type !== "message" || rows[0].message !== user ||
          rows.at(-1).type !== "message" || rows.at(-1).message !== message) return;
      for (let i = 1; i < rows.length - 1; i += 2) {
        const failed = rows[i], edit = rows[i + 1];
        if (failed.type !== "message" || failed.message?.role !== "assistant" ||
            failed.message.stopReason !== "error" || !Array.isArray(failed.message.content) ||
            failed.message.content.length !== 0 || edit.type !== "context_edit" || !failed.id ||
            edit.targetId !== failed.id || edit.replacement !== null) return;
      }
      return {continue: true, entries: [{type: "custom_message", customType: "accord-empty-reply",
        content: "The requested reply was empty. Answer the original request from the available material without tools.",
        display: false}]};
    });
  }
  let lastWarning, pending, expected;
  function warn(ctx, missing = false) {
    pending = undefined; // A known conflict already accounts for this start.
    const message = missing
      ? "Accord guidance is missing from the active prompt. Check which extension replaces the system prompt."
      : "Accord guidance may overlap. Check pi list and -e, then use one copy in a fresh session.";
    if (message === lastWarning) return;
    lastWarning = message;
    if (ctx.hasUI) ctx.ui.notify(message, "warning");
    else console.error(message);
  }
  pi.on("before_agent_start", (event, ctx) => {
    checkReply(event, ctx);
    const prompt = normalize(event.systemPrompt);
    const options = event.systemPromptOptions;
    pending = options ?? null;
    const slot = options?.sections?.yiyuan_accord;
    // A project file or a neighboring extension may quote any part of the Skill.
    if (options?.sections && options.forceSystemPrompt === undefined) {
      expected = framed;
      if (slot === undefined) options.sections.yiyuan_accord = section;
      else if (slot !== section) warn(ctx);
      return;
    }
    // Fixed prompts bypass sections. Another handler can append text after a legacy block.
    expected = prompt.includes(framed) ? framed : section;
    if (prompt.includes(section)) return;
    if (slot !== undefined || (prompt.includes(heading) && prompt.includes(parts.at(-1)))) return warn(ctx);
    const addition = prompt.endsWith(parts[0]) ? parts.slice(1).join("\n\n") : section;
    if (options?.sections) options.sections.yiyuan_accord = addition;
    return { systemPrompt: [event.systemPrompt, addition].join("\n\n") };
  });
  // Later handlers may append or replace the prompt. Observe without rewriting it.
  pi.on("agent_start", (_, ctx) => {
    const options = pending;
    pending = undefined;
    if (options === undefined) return;
    const prompt = normalize(ctx.getSystemPrompt());
    if (options?.sections && options.forceSystemPrompt === undefined) {
      if (options.sections.yiyuan_accord !== section || !prompt.includes(section)) return warn(ctx, true);
    } else {
      const at = prompt.indexOf(expected);
      if (at < 0) return warn(ctx, true);
      if (prompt.includes(heading, at + expected.length)) return warn(ctx);
    }
    lastWarning = undefined;
  });
}
