// The development builder embeds the shared text in the distributable extension.
const guidance = /* compiled guidance */ null;

export default function accord(pi) {
  if (!guidance) {
    throw new Error("Build this extension with scripts/build_pi_extension.py first.");
  }
  pi.on("before_agent_start", (event) => {
    // The single-file extension has no sibling Markdown files.
    const inline = (text) => text.replaceAll("[Chinese translation](meta-guidance.zh-CN.md)", "Chinese translation");
    const prompt = inline(event.systemPrompt).replace(/\r\n/g, "\n");
    const missing = guidance.map(inline).filter((part) => !prompt.includes(part));
    if (missing.length) {
      return { systemPrompt: [event.systemPrompt, ...missing].join("\n\n") };
    }
  });
}
