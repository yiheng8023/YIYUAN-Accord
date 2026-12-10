---
name: manage-plugin-lifecycle
description: Manage plugin lifecycle within existing authority. Use for setup, installation, update, reload, rollback, removal or host upgrades; verify prerequisites, actual adoption and recovery while preserving unrelated settings and user components.
---

# Manage plugin lifecycle

Use the current goal and authority. If Accord's coordination duties are not
already available, first read the [brief entry](../deliver-demand-driven-outcome/SKILL.md).
Read other specialist Skills only for a concrete dependency; invoking this
Skill grants no new work or permission.

## First setup and missing prerequisites

When the host invokes this Skill for Accord setup, use its healthy native tools.
Setup can proceed without Accord's Node commands or state MCP.
Preserve the requested installation scope and existing work;
use host state where sufficient, not a broken Accord tool as a setup prerequisite.

Check the actual host entry/backend, execution environment, package source and
available runtime. Prefer supported, stable host resources or a compatible existing
runtime. If a prerequisite is missing, prepare the smallest authorized remedy;
do not ask a novice to choose Node versions or repair PATH. Use only verified
sources and supported installation controls. Reuse authority covering the actual
preparation and request only an uncovered change. Merely exposing setup metadata
does not authorize installation, enablement or trust.

Keep runtime preparation out of ordinary Hook execution. Do not by default replace
the host's runtime, change global PATH or bundle every external tool.
Separate required runtime components from optional capabilities discovered for
a particular task. A private runtime needs clear ownership, update and recovery
conditions; do not assume an installer or a stable host-runtime path exists.

Finish setup only after the selected entry actually loads the intended package,
required guidance and tools, and passes its needed checks. Report a specific
unmet condition when that cannot be verified; metadata or a successful download
alone is not readiness. Continue lifecycle checks below as applicable.

For plugin-based participation, first check that the host permits plugin use in
the target entry/account and that the plugin is enabled in its effective scope.
A global plugin-use switch, per-plugin enablement, required trust/connections and
actual loading are separate conditions. Preserve disabled choices; establish only
authorized missing conditions. If the plugin is blocked before its entry loads,
use the user's host controls or another permitted recovery actor rather than
claiming that the inactive plugin can enable itself.

Before installing, query supported native inventory for the candidate's canonical
identity and source, applicable version/build, execution location and installation
scope. Confirm availability in the actual task. Reuse a compatible healthy
installation; avoid duplicate copies for aliases or repeat requests. A disabled
or disconnected component is not absent: preserve the user's choice and establish
only the authorized missing condition. An incompatible version, damaged install
or different execution environment needs its own evidenced update, repair or
deployment decision. Unknown inventory holds dependent installation until resolved.
Recheck affected facts immediately before mutation when concurrent changes could
invalidate them. An intentional repair, upgrade or verification retry retains its
specific purpose and authority; it is not ordinary duplicate installation.

Preserve prior source/state and a recovery actor outside the changed component.
Separate immutable evidence and recovery copies from active paths that an
authorized change may replace or retire. Bind preserved bytes outside that target
before the effect; then check the intended new state and retained copies separately.
Do not require an authorized retired path to remain present or recreate it to
satisfy an obsolete guard. Unexpected loss or changed evidence still holds the
affected route. After a later guard or procedure failure, reconcile completed,
pending and unknown effects before choosing recovery or retry; preserve the failed
procedure without inferring that an already correct target needs the same write.
Reconcile requested and host-selected sources before mutation. If supported
inspection proves the selected source invalid, reject that change, verify healthy
state and report the blocker; do not continue unrelated exploration. Unknown
prerequisites hold only dependent changes.

Use supported controls and verify installed bytes, registration and fresh loading;
a version or exit code is insufficient. On mismatch, stop dependent use and
restore/verify known-good state within authority. Same-version caches may retain
bad bytes; do not overwrite shared caches or invent force options. Verify the
blocker's disposition and post-state. Containment is not task completion.

Verify the persistent source used by the next startup as well as the source
selected for this installation. Reconcile its repository, revision or local
catalog with the intended package. A task-local catalog can install correct
bytes while a persisted old revision later restores an older package. Update
only the owned source registration within authority, then check default-source
resolution and fresh loading without the temporary catalog override.

For Accord plugin reloads and relevant host upgrades, distinguish the running host entry/binary,
installed package, enabled components, current Hook trust, live consumers and
guidance already injected into task history. Use supported refresh for the affected
component and observe participation before dependent use. A new Hook message does
not establish that an existing MCP worker or tool catalog refreshed. Compare the
affected existing task with a fresh entry; use an available native refresh on the
host that owns the task, within current authority. Starting a separate controller
does not refresh the original host. If the needed control is unavailable, preserve
work and request only the necessary user action. Repeated unchanged installations
or waits do not resolve stale exposure. Successful installation, discovery or a
restart alone does not prove that all components adopted the change.
Reconcile changed guidance, already accepted pending work, pauses and state compatibility after
the switch. Preserve a recoverable source until the successor works. If the entry
itself is unavailable, its own Hook cannot certify or initiate recovery; use the
previously retained host control or other authorized recovery actor.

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
