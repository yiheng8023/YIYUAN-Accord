After installation, update or rollback, check Hook status in the target entry.
On desktop, use **Settings → Hooks → YIYUAN Accord** or the Hook
indicator beside the chat input. In Codex CLI, use `/hooks`.
Ask the user to act only while approval is pending for a needed Hook.
Even in a short reply, make their choice clear. They review each Hook and
select **Allow** or **Trust** only for Hooks they accept. Keep disabled Hooks off.
If the only option is **Trust all**, skip it unless they accept every item.
If they decline, leave the Hook untrusted, explain what will be skipped and
continue unaffected work. Never grant trust for the user or ask again for
a decision already in effect. Current Codex rules require a new review when
a bundled script changes, even if the Hook definition stays the same.
Older versions may differ. Check the target entry before prompting.
Once allowed, verify the relevant Hook event in the target session.

Codex 0.154.0 rechecked a changed active plugin root on the next turn,
including switches by another process. That did not guarantee a refresh for
edits under the same root and version. Use a distinct supported build identity,
reinstall and verify exact bytes. Skill file watching, MCP reload and Hook
refresh have different triggers. Recheck these behaviors on host changes.
Consult the historical [native turn refresh](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/core/src/session/turn_context.rs#L956)
and [active-root cache check](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/core-plugins/src/manager.rs#L567)
alongside the current [Hook trust rules](https://learn.chatgpt.com/docs/hooks#plugin-bundled-hooks) and
[App Server refresh interfaces](https://learn.chatgpt.com/docs/app-server).

Before rolling back a session that used Desktop restart recovery, preserve
the working runtime and its matching checkpoint, input receipt and transcript.
Test full input inspection and rebinding on a copy before the older runtime
receives any new input. A visible pause alone does not prove recovery.
If verification fails, keep the compatible reader and all pending duties.

When upgrading a v1 handoff recorder to 3.3.20 or later, check whether the
caller needs to retain a rollback path to 3.3.19. For that path, create and
verify a consistent v1 SQLite snapshot with committed WAL data before the
first write. The first successful write upgrades the recorder to v2.

Before rolling back to 3.3.19, verify and resolve checkpoint `unresolved` items
down to at most 32, then verify 3.3.19 can read the checkpoint and resume the
actual input. Before restoring a v1 snapshot, reconcile the handoffs and file
writes that occurred after it was taken.
