// The development builder embeds the shared text in the distributable extension.
const guidance = /* compiled guidance */ null;

export default function accord(pi) {
  if (!guidance) {
    throw new Error("Build this extension with scripts/build_pi_extension.py first.");
  }
  pi.on("before_agent_start", (event) => {
    const missing = guidance.filter((part) => !event.systemPrompt.includes(part));
    if (missing.length) {
      return { systemPrompt: [event.systemPrompt, ...missing].join("\n\n") };
    }
  });
}
