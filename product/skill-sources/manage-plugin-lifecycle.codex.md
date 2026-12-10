On the tested ChatGPT desktop, users review each pending hook and click **Allow**
— shown as **Trust** in some localized interfaces — after the first installation
and after every update. Both labels confirm the same Hook once. Check
**Settings → Hooks → YIYUAN Accord**. The hook indicator beside the chat input
also opens pending approvals and disappears after allowance. Ask the user to act
only while approval is pending. Once allowed, verify the relevant Hook event in
the target session. In the Codex CLI, use `/hooks` to review the current
definitions.

In Codex 0.154.0, a changed active plugin root is rechecked when creating the next
turn, including external-process version switches. Same-root, same-version edits
do not have that assurance. Use a supported distinct build identity and reinstall
for such development updates, then verify exact bytes; a version suffix is not
content verification. Skill file watching, MCP reload and Hook refresh have
different triggers and limits. Hook trust covers the normalized declaration,
not the referenced script bytes; unchanged trust is not proof of unchanged code.
A changed declaration may require renewed trust under the host's effective policy;
respect disabled choices and the actual authorization boundary. Recheck these
version-bound facts when the host changes: [native turn refresh](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/core/src/session/turn_context.rs#L956),
[active-root cache check](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/core-plugins/src/manager.rs#L567),
[Hook trust](https://learn.chatgpt.com/docs/hooks), and
[App Server refresh interfaces](https://learn.chatgpt.com/docs/app-server).

When upgrading a v1 handoff recorder to 3.3.20, check whether the caller needs
to retain a rollback path to 3.3.19. For that path, create and verify a
consistent v1 SQLite snapshot with committed WAL data before the first 3.3.20
write. The first successful write upgrades the recorder to v2.

Before rolling back to 3.3.19, verify and resolve checkpoint `unresolved` items
down to at most 32, then verify 3.3.19 can read the checkpoint and resume the
actual input. Before restoring a v1 snapshot, reconcile the handoffs and file
writes that occurred after it was taken.
