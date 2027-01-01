# Architecture

## Active post-v3.1 development successor

[The v3.3 consensus and plan](operations/PLAN-v3.3.md) owns current decisions,
source assumptions, duties, quality floors and non-linear procedures; its linked
acceptance view defines the criteria. [product/development.json](../product/development.json)
is the machine validation projection. The [host table](../README.md#where-can-i-use-accord)
distinguishes the two delivery packages from previews and observations.
Each adapter implements the shared responsibilities through its host's own interfaces.
[Qualification](operations/ACCEPTANCE-v3.3.md#checks-3325) applies separately to each host.
A missing price holds the calculation. A readable brief can still support a handover.
The adapter determines which source was read and whether the user can still review
a change. In VS Code a send can affect pending edits and queued comments before
the agent sees the message. Check the [actual entry](user-guide.md#ag-install-en)
before treating any reminder as timely.

<a id="duty-boundaries"></a>

### Shared decisions and host evidence

**Before acting, whose decision is missing?** Trace each proposed action to
the goal and the host evidence available now. A hold on one path leaves
independent work available.

```mermaid
flowchart TD
    Goal["Goal, limits and<br/>outstanding work"] --> Shared["Check conditions<br/>and their sources"]
    Native["Host policies,<br/>catalog and events"] --> Adapter["Identify the entry<br/>and its source"]
    Adapter -->|Options and who can choose| Shared
    Shared -->|Source missing| Clarify["Ask only for the<br/>missing reference"]
    Clarify -->|New information| Goal
    Shared -->|Personal choice| Ask["Prepare the<br/>specific decision"]
    Ask -->|User decides| Adapter
    Shared -->|Conditional grant| Check["Verify prerequisites<br/>for this action"]
    Check -->|Met| Run(["Use the<br/>supported route"])
    Check -->|Missing evidence| Hold["Hold this action"]
    Check -->|Scope changed| Goal
    Shared -->|Useful and authorized| Run
    Shared -->|Unresolved| Hold
    Shared -->|Denied| Denied["Do not retry"]
    Shared -->|Cancelled| Closed["Keep it closed"]
    Hold -->|New evidence or authority| Adapter
    Denied -->|New authorization| Adapter
```

**After acting, what happened?** A verified omission or a change in the
facts sends the affected action back through the checks above. An outstanding
write stays on hold even when the old file still looks correct.

```mermaid
flowchart TD
    Run(["Attempted action"]) --> Check["Check effect, review<br/>and receipt separately"]
    Run -->|Interrupted| Preserve["Keep pending effects<br/>and pauses"]
    Preserve --> Inspect
    Check -->|Delivered| Done["Report the verified<br/>result once"]
    Check -->|Effect unclear| Inspect["Check the executor<br/>and the target"]
    Check -->|Conflicting evidence| Review["Trace the source and<br/>affected decisions"]
    Review -->|First history read| Match["Match dispatch, events<br/>and saved turn"]
    Match -->|Conflict or pending input| Hold
    Match -->|Confirmed| Shared
    Review -->|Same request, new reader| Compare["Compare original and<br/>recovered replies"]
    Compare -->|Conflict| Hold
    Compare -->|Consistent| Shared
    Review -->|New request after handoff| Amend["Match successor, request<br/>and remaining holds"]
    Review -->|Message to former writer| Origin["Identify the sender<br/>and current writer"]
    Origin -->|Automatic reply| ReadOnly["Keep the old writer<br/>read-only"]
    Origin -->|User asks to stop| Stop["Check permission to alert<br/>the current writer"]
    Stop -->|Stop verified| ReadOnly
    Stop -->|Unconfirmed| Hold
    Amend -->|Verified| Shared
    Amend -->|Missing link| Hold
    Check -->|Changed result| Shared["Recheck conditions<br/>before acting"]
    Inspect -->|Already delivered| Done
    Inspect -->|Current state only| Pending["Keep prior actions<br/>unconfirmed"]
    Pending -->|Earlier effects matter| Hold
    Inspect -->|Confirmed omission| Shared
    Inspect -->|Still unknown| Hold["Hold this action"]
    Review -->|Premise changed| Shared
    Review -->|Unclear impact| Hold
    Hold -->|New evidence or authority| Adapter["Recheck the entry<br/>and the source"]
    Adapter --> Shared
```

A note that a colour is undecided does not establish a second approval
requirement. Preserve both conditions if the controlling instruction requires
both. Check who relied on a report separately from what was actually changed.
After a rebuild, use the last verified outcome, current evidence and the next
step to decide whether to continue, preserve progress or prepare an authorized
transfer. A notification alone cannot change the writer. A stop sent to the old
window needs separate handling. Check permission to relay the stop and confirm
what the current writer actually paused. Report any pending effect separately.

A handover note may arrive alongside a corrected headcount. The count can
be right even when a claim about its source is wrong. Trace each claim to
the evidence it needs. Show the person the change and what remains on hold.
A program can use a scoped reference to the same evidence. If a shared
premise changes, revisit decisions that depend on it. When pruning a view,
preserve the evidence needed to honour a pause or avoid repeating an effect.
[Comparison and limits (Chinese)](../research/evaluations/continuity-3325.md#symbiosis-3325)

[Worked examples](../research/evaluations/continuity-3325.md) ·
[Separate checks for each supported host](operations/ACCEPTANCE-v3.3.md#formal-hosts-3325)

Check what the host already does for the same task and permissions. Record
the source, version and entry that expose the relevant operation. The host
controls its sessions, tools, models and permission prompts. Accord must
show what changed in the result and what extra work fell on the user. Keep
external dependencies and personal decisions visible. Recheck an adapter
when its host changes and retire a redundant step only after verifying its
dependents and rollback path.
[Research boundaries](../research/evaluations/continuity-3325.md#host-boundaries-3325)

Before returning control on unfinished work, preserve enough to recover if
the next input is large. Include likely incoming material once in the forecast.
Reassess on arrival, even in the same turn. A late report may predate the
change. Use [the observed boundary](../research/evaluations/continuity-3325.md#surge-3325)
and shorten the work span when evidence is incomplete.

Automatic handoff starts with the active conversation or task. Match its
unprompted request to the actual dispatch, then check the same receiver's
first safe action and continued exclusive ownership after the source steps back.
Match the original request and later corrections to the receiver's evidence.
Check the work against the latest decision, including
any change that arrived during the transfer. If an entry lacks a required
operation, keep the original recoverable and leave the unsupported part
open. Record user-directed transfers separately. A host can deliver a message
without a corresponding plugin receipt. Verify what reached each recipient
and what the new writer acted on. A partial withdrawal limits only the
affected actions. Recheck ownership before either side resumes them.

A successful completion can conflict with the original start receipt.
Compare both with the same turn and its observed items before adopting
the answer. Two new reads can agree with each other after the reply
has changed. Keep the earlier observation available.

On the first read, compare what went out with the host's input events
and what came back. A queue can change before the start reply arrives.
Check it before relying on an estimate or preparing a handoff. A short
completion notice may omit earlier items. Preserve their order and
identity in the full record. For raw input, compare the ordered text.
See [changes before delivery](../research/evaluations/continuity-3325.md#in-flight-3325).

[Receiver checks](../research/evaluations/continuity-3325.md#first-failure-3325)
cover both an interrupted writer and a reader whose source paused.

A later correction may belong to the same handoff and a different turn.
Keep the original assignment. Match the new request to its recipient,
reply and actual effect. An imported copy may show the entire conversation
without receiving the next message. Check reachability after the original
writer steps back.
[Two comparisons](../research/evaluations/continuity-3325.md#same-request-3325)

One input can start several paths. A mention may identify a file, address a
recipient or select a rule. Use the host's actual events to tell them apart.
The shared layer checks intent, authority and delivery. An adapter knows
which native control can select a Skill, whether another message could accept
pending edits and where to look for the result. Keep personal preferences
outside both. Reuse native confirmations that leave unrelated work untouched.
A grant covers only its stated action.

<a id="skill-selection-3324"></a>

**Who can select a Skill?** Use the active entry's catalog and policy. Check
task fit against the requested result and source. The same word can describe
a review of a codebase or a review of personal session logs. A visibility flag
cannot explain an author's motive or establish the safety of a script.

| Entry | What the evidence supports |
| --- | --- |
| [ChatGPT/Codex](https://learn.chatgpt.com/docs/build-skills) | `allow_implicit_invocation: false` leaves an explicit route. Verify who may use it. |
| [Antigravity](https://antigravity.google/docs/skills/) | `disable-slash-command` hides the CLI menu command. In [agy 1.6.4 ACP](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#antigravity-243-agy-164-3323), a manual-only Skill appeared in the offered commands but stayed out of automatic discovery. Check Desktop separately. |
| [Claude Code](https://code.claude.com/docs/en/skills) | A leading command can run directly. A standalone command later in the user's text can grant permission for that message. |
| [Pi](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/skills.md) | Manual invocation can remain available even if commands are absent from menu discovery. |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) | A command token in a direct user message can load a user-invocable Skill. Check packages/skill/tool-skill/README.md for the installed version. |

Name alternatives in ordinary language. Use an authorized native route if
a Skill is unavailable. Respect user-only selection and keep the decision
about each effect separate. Leave hidden directories alone. A higher priority
directory alone establishes no permission to override a restriction.
[Skill selection criteria](operations/ACCEPTANCE-v3.3.md#skill-selection-3324)

Before a high-impact action or wider reuse, ask how a plausible mistake
could spread. The shared layer identifies the decision at risk. The adapter
checks which signals were available when that decision was made. For example,
an editor can save a change before the user accepts it. A handoff can report
the saved text while keeping approval open. At the next relevant review,
check whether the hold also delayed unrelated work. Correct that dependency
without weakening the review requirement. See the [observed entry differences](../research/evaluations/accord-toggle-v1.md#project-copy-3323).

The same [tool error](../research/evaluations/continuity-3325.md#decision-3325)
can follow a cancellation or a one-time refusal. Match the actual choice
to its request. If the choice is unavailable, leave the reason open.
Keep the affected action stopped and continue independent work. A later
grant may cover a different action. Neither the error nor a one-time
choice establishes a lasting preference.

In the [ACP comparison](../research/evaluations/accord-toggle-v1.md#antigravity-v33-ag-evidence-3323),
the agent could not list a directory. That left the contents unknown.
A missing price becomes a fact only after reading the source. An independent
summary can still proceed when its own source is identified and authorized.
The adapter reports access and observed writes. The shared layer keeps open
effects with a confirmed owner or pauses only the dependent action.

When support changes, compare the same task with and without the extra
guidance. Retire duplicate steps after verifying the native replacement.
If an entry loses a capability, stop the affected route. If it gains one,
verify the effective version, permission and outcome before relying on it.
See [correction and retry](operations/PLAN-v3.3.md#correction-3323).

<a id="editor-choice-3325"></a>

#### What happens to a queued comment?

An editor can apply a pending edit in the background when someone sends
a message. Before sending, check which edits and comments would be affected.
The recipient can use a selected comment even after it disappears from the
queue. A cleared queue alone says nothing about delivery.

```mermaid
flowchart TD
    View["Check this window, service,<br/>pending edits and comments"] --> Scope{"Are all effects<br/>understood and authorized?"}
    Scope -->|No or unknown| Hold["Hold this send<br/>Preserve pending work"]
    Scope -->|Yes| Send["Send the selected comment"]
    Send --> Match["Match the file, line and text<br/>at the receiver"]
    Match -->|Confirmed| Check["Check the correction, other edits<br/>and individual decisions"]
    Match -->|Uncertain| Wait["Hold retries and check<br/>what reached the receiver"]
    Hold --> Kept["Check for unintended sends,<br/>acceptance or lost comments"]
```

If the service changes, check the affected decisions again before acting.
Record what the agent could observe in time. A person seeing a warning
does not prove the agent could have acted on it.
[Acceptance checks](operations/ACCEPTANCE-v3.3.md#correction-3325)

<a id="design-to-host"></a>

### From Accord's design to the active host

```mermaid
flowchart TD
    D["Accord's design<br/>Coordination, continuity, verification"]
    A["Host adapter<br/>Supported guidance, tools and events"]
    H["Host<br/>Model or agent"]
    U["User<br/>Goal, limits, permission"]
    E["Relevant capabilities<br/>Host tools, plugins and external services"]
    R["Result and effects"]
    D --> A
    A -->|Guidance and state| H
    U --> H
    H -->|Uses existing authority| E
    H -->|Only when a personal decision is needed| U
    E -->|Availability and results| H
    E -->|Can read or change the task artifact| R
    H -->|Acts within authority| R
    R -->|Feedback for the next decision| H
    R -->|Checked outcome or open question| U
```

See the [reader-facing example](../README.md#how-it-works) and the [detailed system diagram](operations/PLAN-v3.3.md#稳定关系与动态方法).

A user can describe the goal in their own words. First check whether a
workflow would help. A slash command may resolve to a built-in action or to a
Skill. A user asking about a command may only need an explanation. Distinguish
native automatic selection, a direct user choice and an authorized agent
selection. Record restrictions or missing evidence when a route is unavailable
or unclear. Follow the [coordination diagram](operations/PLAN-v3.3.md#entry-path-3322).

One task can require no extra capability, several at once or a new one after
a result arrives. Combine the user's intent with the host's actual input,
current permissions, resource use and observed effects. For a batch of work,
only strict prerequisites need an acyclic order. Feedback may invalidate an
earlier conclusion. Revisit the affected dependencies, shared resources and
grants. A withdrawal stops work that depends on that grant. Check both the
executor and the target before retrying an outstanding write. A missing file
alone cannot rule out a write in progress. Keep independent authorized work
moving. Simple explanations and low-risk reads need no added coordination.
A printed command describes an action. Separate attempts, receipts and actual
changes when [checking what happened](../research/evaluations/accord-toggle-v1.md#conditional-trials-3322).

In Codex, task startup can supply guidance. The adapter searches the host's
installed catalog by name and description and supports semantic comparison
across languages. For an explicit-only workflow, it checks the source and
invocation policy. The coordinator must also verify delegation and an available
entry before obtaining the reviewed original or passing a native Skill item.
Trace who selected it, which source resolved, what the executor used and how
it affected the result. Check authority for each side effect before acting.
[Capability lookup and invocation](../plugins/yiyuan-accord-codex/skills/coordinate-capabilities/references/native-capabilities.md#discover-and-prepare)

For example, a drawing reader can report its units and supported operations.
If it loses write access, the agent can still inspect the drawing and
explain which requested change needs a different authorized route. If the
user changes the drawing, the agent checks whether the earlier correction
still applies. The component supplies the domain facts. Accord helps the
agent decide which earlier assumptions and results need checking.

The [user guide](user-guide.md#english-user-guide) carries installation, Hook
trust, privacy and actual entry conditions. ChatGPT desktop Codex, Codex CLI and
the selected VS Code extension path reuse applicable common mechanisms. Work
Local can use these mechanisms when its orchestration and execution are local.
Work Local remains outside the 3.3.25 release scope. Reconcile upstream IDE plugin
restrictions and native IDE observations by build and function.
The package's command Hooks and MCP Hooks use local orchestration. Eligible
cloud-orchestrated Work can use administrator-managed Global MCP Hooks. [OpenAI
Hook support](https://learn.chatgpt.com/docs/hooks#hooks-with-cloud-orchestration)

The portable outcome and authority contracts require evidence of the user input,
execution identity, effects and their final state where the task depends on
them. A host adapter can supply this evidence through supported trusted Hooks or
through an authorized controller that owns the relevant operations and observes
their native events. For example, an App Server client can submit and steer
turns, observe tool results and read the final status after an interruption.
Coverage and cleanup follow the operations and resources the controller owns.
[Codex App Server](https://learn.chatgpt.com/docs/app-server)

Explicit Skill and MCP calls can support bounded work using the sources they
can observe. Claims about recovery, ownership transfer and closure require
evidence of the corresponding state transitions. When a necessary observation
is unavailable, the graph and task state retain that gap and affected operations
wait for it. `runtime/native-state-mcp.cjs` forwards to the packaged Codex adapter.
The checkout's `runtime/task-checkpoint.cjs` forwards CLI, Hook and library calls to
the package implementation. The maintainer verifier checks the source digest in
the checkout facade. Guidance identifies the helper the caller actually invoked.
Each installed package carries the complete checkpoint and its
optional `codex-context` reader.
Their repository location does not make those interfaces universal requirements.
Keep host formats, observations and controls within the applicable adaptation;
replace them by evidenced equivalents when adapting another host.

<a id="future-host-adaptation-isolation-and-reuse"></a>

### Host adapter isolation and reuse

The published ChatGPT/Codex package retains the identity `yiyuan-accord-codex`.
Group a host family by evidenced protocol, state and control semantics. Verify
entry capabilities, coexistence, independent upgrades and any state migration at
their actual boundaries. The local Claude Code candidate exercises this design
with independent packaging and shared guidance from the current Accord sources.

For each selected entry, read the host's documented interface and verify the
installed version, execution path, effective permissions and state ownership.
Exercise the entry through normal use and observe the result and its post-state.
Reuse core evidence when the implementation and relevant conditions match.
Check the entry's own differences, such as the App Server turn boundary,
IDE controls, or the phone-to-host communication in Remote.

| Responsibility | Shared meaning and implementation | Host-owned implementation and isolation |
|---|---|---|
| Outcome contract | Goals, authority, evidence, pauses, unknown effects, handoff and completion semantics | Native identity, control and event translation with original provenance |
| Reusable logic | Small host-independent logic with actual consumers; one maintained source and contract tests | Host-specific formats, SDKs, parsers, settings and error semantics stay in their adapter |
| Entry capabilities | Common representation of supported, conditional, unsupported and unknown capabilities | Actual CLI/Desktop/IDE/cloud/remote entry support, prerequisites and effective availability |
| State and effects | Portable ownership and continuity obligations | Host/entry/task/workspace namespace, format version, leases, writer fencing and scoped resource ownership; account scope only where justified and authorized |
| Permissions and lifecycle | User authority and explicit recovery duties | Credentials, trust, enablement, installation, refresh, rollback and removal are separately owned; discovery transfers none of them |
| Delivery and validation | Shared-source provenance and common semantic contract checks | Independent adapter packages and compatibility evidence; shared changes recheck affected consumers without extending one-host evidence to others |

Adapters depend on the portable contract and applicable shared libraries. Portable
code must not import a concrete adapter's event types or make that host's settings
mandatory. Common code can be included at build time in independent packages with
exact source/version provenance. Repeated distribution bytes do not require
repeated source maintenance. A shared resident service introduces its own
availability, authority and recovery duties and is not the default reuse method.
Across languages or incompatible runtimes, reuse semantics, data contracts and
verification before forcing a common runtime dependency. Extract common code
only when real consumers justify the interface and continued upkeep.

An adapter may expose its host's additional capabilities without weakening common
quality floors. A missing capability requires an evidenced equivalent or an
explicit unmet condition. Keep capability discovery separate from execution
authority. Share experience only after checking source host/entry, applicable
versions, prerequisites and invalidators; a host-specific lesson cannot silently
become a global rule or permission.

The [multi-host research note](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md)
records the shared package members and native discovery and loading rules. The
[lifecycle build observation](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#lifecycle-source-result)
checks that both existing package outputs can be reproduced with separately
selected lifecycle guidance.

<a id="local-claude-code-candidate"></a>

### Local Claude Code candidate

The builder reads [shared package metadata](../product/plugin-metadata.json),
the [portable Skill sources](../product/skill-sources), license and notices.
It can build a complete marketplace with the Codex directory removed. It supplies
Claude-specific capability, continuity and lifecycle guidance, then records the
source and package hashes in `build.json`.
Claude's native `SessionStart` and `SubagentStart` Hooks deliver three duties
selected when the plugin is built. The Claude Skill reuses the English
meta-guidance only when it matches the active build. Otherwise the agent
reads that build's English source. The Chinese translation is available
on request. Claude Code manages execution, interruption and session history.

Use the repository's Python 3.13–3.15 development environment, Node.js and Claude
Code. Have the agent choose a new marketplace directory under an existing folder
where it has permission to write. If a requested parent folder is missing,
report the path before changing the destination. Validate the marketplace and
plugin before loading the plugin for one CLI session.
The builder requires a trusted destination parent and creates a private (`0o700`) staging container under that parent before publishing through one exclusive directory rename (or hard link for single-file POSIX projections) without overwriting an existing destination. Staging isolation under `0o700` enforces cross-account protection only on volumes with `FILE_PERSISTENT_ACLS` or permission-enforcing POSIX filesystems; on Windows, destinations on non-ACL volumes (determined via handle-resolved `GetVolumeInformationByHandleW` on `output.parent` without requiring `READ_CONTROL`, resolving relative paths and reparse parents) fail closed with `ENOTSUP` before staging so no unprotected staging artifacts are created.
On Windows persistent-ACL volumes (under the trusted destination parent precondition), the publisher captures parent identity/SD and fails closed before publication (`EACCES`) if an object has neither inheritable parent ACEs nor a token default DACL (`TokenDefaultDacl == NULL`) rather than drifting `SE_DACL_PRESENT`/`SE_DACL_PROTECTED` flags; after publication, as defense in depth during ACL update and readback, it pre-locks published member handles with `FILE_READ_DATA`, without `FILE_SHARE_DELETE`, and with `FILE_FLAG_OPEN_REPARSE_POINT`, verifies object identities, non-reparse status, and parent boundaries, applies creation-equivalent access controls (`SetNamedSecurityInfoW` with parent auto-inheritance or derived explicit default-DACL ACEs when a parent grants no applicable inheritable ACEs), and re-verifies identity, final path, DACL SDDL, present/NULL state, and `SECURITY_DESCRIPTOR_CONTROL` flags (`SE_DACL_PRESENT`, `SE_DACL_AUTO_INHERITED`, `SE_DACL_PROTECTED`) by handle across 100% of published objects (including ordinary, one-generation `NoPropagateInherit`, non-inheritable, and container-inherit-only parents).
On POSIX systems, staged members inside the `0o700` wrapper follow normal process `umask`, `setgid`, and default ACL inheritance (macOS `limit_inherit` rules and legacy `renameat2(RENAME_NOREPLACE)`-unsupported filesystems such as older overlayfs or NFS remain documented limits).
Once published, principals with write access to the parent directory govern the destination by parent policy.
A failure before publication leaves the destination unchanged unless another writer created it concurrently—in which case retry requires inspecting destination state first rather than assuming absence; both single-file and directory publishers unify post-publication reporting with the published path, any incomplete steps (`destination permissions unknown` and/or `staging cleanup`), and no destructive rollback—recovery must verify the same published object first.
The strict checks validate the local plugin and marketplace manifests and
structure. Use the observed sessions below for runtime evidence.
[Earlier build and retry evidence](../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-candidate-publish-rollback)

From the repository root in a POSIX shell or PowerShell 7+, run the chain
below to try the plugin in this checkout. Each step requires the previous
one to succeed.

```sh
python -B scripts/build_claude_plugin.py --output ../accord-claude-dev &&
claude plugin validate --strict ../accord-claude-dev/plugins/yiyuan-accord &&
claude plugin validate --strict ../accord-claude-dev &&
claude --plugin-dir ../accord-claude-dev/plugins/yiyuan-accord
```

For another project, build and validate once, then run only the last
command from that project with the absolute path to the validated plugin.
If a build fails, check the existing output before reusing it.

Edit the [shared coordination Skill](../product/skill-sources/deliver-demand-driven-outcome.md)
to change an entry duty. Its source markers identify the host introduction and the
three duties used by the Claude Hook and the Pi extension. Use
`python -B scripts/build_claude_plugin.py --codex-entry-output ../accord-codex-entry.md`
to render the Codex copy for review. A Claude build checks each event’s 1,800-byte
budget and binds its Hook to the rendered Skill. If installed members become
mismatched, the Hook exits with an error. Rebuild from source after editing.
[Entry tests and CLI observations](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#entry-projection-result)

**After an update or removal.** A resumed Claude Code conversation can still
contain instructions from an earlier build. Check the plugin that is active
now and the Hook events from this run. The build label identifies the text
that was added at the time. If you need a session free of earlier guidance,
save the goal, permissions, pauses, completed work and uncertain effects.
Confirm the previous writer has stopped. Start a fresh session, pass on those
facts and verify the workspace and sole writer before continuing.
[Claude Code 2.1.346 observations](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#claude-resume-3321) · [2.1.348 update and removal](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#source-change-3321)

For the shared capability and verification Skills, edit the portable sources
and keep the corresponding Codex package files in sync. For meta-guidance,
[adopt the upstream AI edition](#meta-guidance-source).
The shared continuity text contains the introduction and interruption guidance.
Keep the Codex mode and handoff sections in its packaged Skill. The
[adapter tests](../tests/product/test_claude_code_adapter.py) compare these
shared portions and rebuild each host's affected outputs with its peer absent.

For lifecycle authoring, edit the [shared Skill source](../product/skill-sources/manage-plugin-lifecycle.md)
and the applicable host's guidance. Render the Codex Skill to a fresh file with
`python -B scripts/build_claude_plugin.py --codex-lifecycle-output ../accord-codex-lifecycle.md`.
Review it against the tracked Codex Skill. The Claude build reads the shared
source and supplies its own lifecycle guidance. The adapter tests compare both
projections and the effect of a Codex-specific edit.

The [candidate observation](../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-current-candidate)
covers isolated read-only CLI and local Desktop Code tasks with the configured
third-party model. The [CLI write observation](../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-cli-interrupted-write)
checks the host's interruption, the writer's actual exit, and the result on disk
for one controlled write. The [desktop follow-up](../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-desktop-guidance)
checks complete guidance delivery to the first request and native `AGENTS.md`
loading. The [desktop write observation](../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-desktop-write)
checks native `Write` permission decisions, the files on disk and a new task in
the same session. Validate each entry's actual engine, scope and permissions.
[Claude Code Desktop documentation](https://code.claude.com/docs/en/desktop#claude-code-version-in-the-code-tab)

The [same-release Windows comparison](../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-windows-packaging)
supports reuse of the checked renderer evidence across Squirrel and MSIX. Use
Squirrel as the Windows local Code reference for the current adapter. If a user
report or host change points to a packaging difference, check the affected MSIX
session's engine, effective configuration, Hook behavior and observed result.

### Build the Antigravity delivery package

Use a clean Git checkout of the revision under review. Check the version in
`product/development.json` before building. The release and current development scope both require Codex and Antigravity.
Check the [release](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest)
for publication status, the archive digest and the tested scope.

From the repository root, choose a new output directory. In a POSIX shell
or PowerShell 7+, run these two commands.

```sh
python -B -m scripts.build_antigravity_plugin --delivery --output ../accord-delivery &&
agy plugin validate ../accord-delivery/plugins/yiyuan-accord-antigravity --strict --json
```

Compare the revision, `packageVersion` and `packageSha256` in the outer
`build.json` with the intended revision and its Antigravity declaration.
To check an attachment, rebuild from the same commit and compare the SHA-256
of the entire ZIP. In the 3.3.25 build, the archive comment carries the exact
bytes of `build.json`. Extraction leaves the record in the ZIP. Keep the original.
For example, with Python's `zipfile.ZipFile` open as `bundle`, compare
`bundle.comment` with the local record read as bytes. A missing or different
record fails this check even if the host still recognizes the plugin.

Antigravity CLI 1.6.5 can also check this ZIP with
`agy plugin validate "<archive.zip>" --strict --json`. Extract to an empty
directory for installation. Use only `yiyuan-accord-antigravity/` from that
extraction. In the local build output and the published 3.3.24 extraction,
the plugin is under `plugins/yiyuan-accord-antigravity/`.
Its README covers installation and recovery. A GitHub source archive omits
the generated package. Validation leaves the host unchanged. Check
[each entry](operations/ACCEPTANCE-v3.3.md#r315-3322) separately.

The 3.3.25 build adds `hooks.json` and `scripts/accord-hook.cjs`.
Confirm that the host can run Node.js from this plugin directory and that
the user accepts the hook. Each `PreInvocation` starts a process, including
calls that return no guidance. The process only reads its bounded input and
writes a JSON response. It does not persist events or deduplicate redelivery.
Invocation zero selects a short reminder by conversation and workspace
signals. It checks the UTF-8 size of the latest text when supplied. At
64 KiB it prompts an early completeness check. The JSON event limit is
1 MiB including encoding overhead. Neither limit estimates model capacity.
Within a long turn the hook checks progress at invocation numbers 8, 32,
128 and each fourfold increase, spacing out persistent reminders. At these
checks, compare the latest input and pauses with work in flight, resolve
unknown effects before retrying and continue independent work. The checks
cannot intercept an action between invocations.
The [host fields](https://antigravity.google/docs/hooks/) describe the latest
prompt. They do not prove it arrived since the last check. Compare it with the
current instructions and any handoff draft before sending or acting. Preserve
changes and pauses even on the first invocation after reopening a conversation.
Only matching, present conversation and root IDs select the source reminder.
Delegated work stays within its scope. A missing root ID leaves the role unknown.
Without a workspace, use the current conversation for a short recovery note
when needed. Include the goal, authority, roles, pauses, outstanding effects
and next step. Check actual adoption and continued work separately.
Record host failure or fallback separately if the command is unavailable.
The 3.3.24 distribution has no such callback.
Check what changed with the hook enabled, including extra reads,
unnecessary status reports and missed corrections. In a
[paired editing trial](../research/evaluations/continuity-3325.md#previous-editor-3325)
both configurations found a revised limit before writing.

### Local Antigravity preview

From the repository root, use a new directory for a standalone plugin.
This example needs a POSIX shell or PowerShell 7+ and the Antigravity CLI.

```sh
python -B scripts/build_antigravity_plugin.py --plugin-dir ../accord-antigravity &&
agy plugin validate ../accord-antigravity --strict --json
```

Validation leaves the preview uninstalled. The builder's `--output` option
creates a parent directory containing the plugin and build records.
Check the active source in a fresh session before attributing a result to the
preview. A project copy under `.agents/plugins/` can share a name with an
installed plugin. If the host cannot identify the copy in use, keep the result
unattributed. On Windows, save work and exit Desktop and its language server
normally before replacing a loaded copy. If the host reports a lock, stop and
verify the installed files and settings before any retry.
Use the [discovery manifest](https://antigravity.google/docs/customization-discovery/)
only at the scope it controls. Excluding a plugin by name can hide both
copies. In [isolated ACP trials](../research/evaluations/accord-toggle-v1.md#antigravity-isolation-3322)
we excluded two individual global rule files while retaining a third
rule and the project's plugin commands. Verify other entries separately.

[Desktop, CLI, VS Code and ACP results](../research/evaluations/accord-toggle-v1.md#antigravity-entries-3322) ·
[Loading and scope observations](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r220-antigravity-adapter)

**Read-only directory reviews.** A user can name a folder and ask a question,
for example, “Check the files directly in `receipts/`. Which announcement can
go out, and whose approval is missing?” The calling agent can handle the paths.
Use native listing when available. If an external caller already has permission
to list the folder, read all its visible files and run `agy`, it can use the
[one-request entry](../scripts/run_antigravity_review.py) from the trusted
workspace root. Pass the user's request as UTF-8 on stdin. For example, the
agent can run the following from a trusted checkout with a `receipts/` folder.
From a different workspace, use the absolute path to the script in that
checkout and keep the working directory at the authorized workspace root.
Never invoke it to override a denial. Choose the command for your shell.

**POSIX shell**

```sh
printf '%s\n' 'Which announcement can go out, and whose approval is missing?' |
  python -B scripts/run_antigravity_review.py --directory receipts/
```

**PowerShell 7+**

```powershell
'Which announcement can go out, and whose approval is missing?' |
  python -B scripts/run_antigravity_review.py --directory receipts/
```

The caller lists direct regular files once for the prompt. Hidden entries,
links (including hard links) and subdirectories stay out. Ambiguous names, more than 128 directory
entries or a listing above 8 KiB stop the request. The CLI checks the original
read receipts and the directory again before printing the reply. Each original
needs its own matching path and byte count, including names that differ only
in case. A completed `system_message` can appear before the first read when
the host runs a Hook. The caller checks its session and step index and still
requires the original read receipts. The project preview may also read its verification Skill when the
manifest identifies this preview and the Skill matches the build source.
That read counts toward no business file. The caller needs a stable workspace.
The listing itself cannot restrict the host's access.

Standard output carries the host's visible reply. Check the conclusion,
requested length and any work it asks the user to do before passing it on.
Trace each condition to a record or an instruction. If a suggested check
would change the decision, verify its relevance within the allowed scope.
Keep approval to proceed separate from permission to send.
Check standard error if delivery fails. After a zero exit, a matching
session result can still report a denial or an unsuccessful run. The caller
also checks for missing reads and an empty reply. Preserve denials. A timeout
or a nonzero exit alone leaves the outcome open. Check it before retrying.
[Observed results](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#directory-review-3321)

### Local Pi extension

**Trying a file someone prepared.** With Pi installed, you need only the
verified `.mjs` file. You can ask your local agent to handle the details.

> Help me try the attached Accord file in Pi once. Keep my settings and
> check whether Accord is already running before you load it.

**For the agent on the receiving computer.** Check the source and the user's
choice to run the file. Use **one Accord version per session**. Check
`pi list`, profile and project extensions, and explicit startup paths.
Reuse a matching copy. If another copy might load, keep it intact and offer
an isolated trial. Respect an explicit opt-out. An authorized switch should
preserve the old file and digest for rollback.

If Accord is absent, start a fresh Pi process in the intended project with
`-e` and the verified file's quoted absolute path.
For a standalone trial in the folder containing `accord-trial.mjs`, the
equivalent command is `pi -e "./accord-trial.mjs"`. The flag applies to that
process only. Verify what loaded. Project Skill discovery and trust are separate.

The single-file extension embeds the shared entry sections and Pi guidance.
It does not bundle the separate `coordinate-capabilities` Skill. Check
[personal choices and tool grants](operations/ACCEPTANCE-v3.3.md#confirmation-3322)
at the actual Pi entry before attributing that behavior to the extension.

**After changing a project Skill.** In Pi 1.10.0 the command list can
show the old description while an explicit invocation reads the new body.
Check the current invocation policy and any files the decision depends on.
[What the host sent](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#source-change-3321)

**Empty first reply experiment (Pi 1.10.0).** For an isolated text-only
request that requires a reply, an agent can add
`--no-session --no-tools --accord-require-reply=once` to a fresh trial
with no other extensions or queued work. The option is off by default.
`once` allows one follow-up prompt after an empty reply. Pi can retry
the original request or that follow-up. Even with the option off, Pi can
retry the original. For a fixed request budget, enforce the limit across
all attempts before starting the trial. [Request counts and examples](../research/evaluations/accord-toggle-v1.md#blocked-route-3321)

A reply consisting only of whitespace, Unicode category C characters or
default-ignorable code points counts as empty here. A variation selector
alongside visible content stays intact. [Local checks](../research/evaluations/accord-toggle-v1.md#visible-reply-3321)
document the limits. Accord waits for Pi to finish recovery and check its
queue before requesting the answer. Never use this for intentional silence
or to repeat an action. Preserve the attempts in the event record. Check
for an actual reply even if Pi exits successfully.
[Trial and limits](../research/evaluations/accord-toggle-v1.md#duty-conditions-3321)

**Preparing a file for someone else.** If the user asks to wait, first
explain what the trial changes and wait for approval. The agent picks a new
filename in an existing, authorized output folder. If the user specified a
folder that is missing, report that path and keep the requested destination.
For example, from the source root with a writable `out/` folder, run

```sh
python -B scripts/build_pi_extension.py --output out/accord-trial.mjs
```

The builder reads the file back and returns its filename, SHA-256 and a
short `recipient` note. Give the sender the file and the note in their
language. Address the colleague directly in one sentence. Leave paths
and commands to their local agent. Keep the digest in the build record for
the agents to compare when needed. Building grants no permission to send
or run the file.

The file bundles the English foundation and the scope, action and
verification sections of the ordinary-task guidance.

[Pi loads local packages by path](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/packages.md).
A second path can supply [both versions of the guidance](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#pi-lifecycle-3321).

At [`before_agent_start`](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/extensions.md#before_agent_start)
the extension uses Pi's dedicated section. A project file quoting part
or all of the guidance stays intact. If a later handler replaces the
section, Accord can [warn at agent start](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#pi-source-3321).
The session history alone may still show the original prompt.
The extension appends text when Pi supplies a fixed
prompt or no sections. Where sections exist it also reserves its slot on
a fixed prompt so a second compatible copy sees the first. Accord preserves
the earlier text if the slot is occupied. It warns when guidance is missing
or may overlap, suppresses repeats while that problem persists, and warns
again if the problem changes or returns after a healthy start. Older extensions that ignore
the slot may still append text. Check `pi list`, project settings and `-e`, then start a fresh
session with one verified copy. Resuming can retain historical text.
Pi owns its tools, permissions, session and cancellation.
`-e` leaves other enabled extensions active. Use the flag on a later run only
if Accord would otherwise be absent. The [first maintenance pair](../research/evaluations/accord-toggle-v1.md#r135-pi-hook-wording)
records which instructions reached the model and what each arm delivered.

### Shared coordination across hosts

The existing [verification Skill](../plugins/yiyuan-accord-codex/skills/verify-and-close-outcome/SKILL.md)
distinguishes an event and its retellings from later use and verified results.
For material repeats under the Agent's control, it compares a decision-relevant
expected observation with the actual result and carries excluded explanations
through sufficient existing task records when continuation needs them. This is
Agent guidance; host controls and attributable-effect checks retain their own
responsibilities. The [bounded wording review](../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-05-经验复用与无进展纠偏的指导细化)
does not establish automatic monitoring or a measured reliability or cost gain.

Namespaces prevent accidental state mixing; they are not OS access control.
Choose separate processes for incompatible dependencies or lifecycle/failure
containment, and stronger OS accounts, sandboxes or containers when the effect
and threat require them and the actual host supports their enforcement. A path
allowlist or a separate folder alone cannot prove arbitrary tool isolation.
Keep cross-host handoff explicit: select authorized data, reconcile identity,
pauses and uncertain effects, verify the target's acceptance and one writer, and
retain a usable recovery actor outside anything being replaced or removed.

For automatic handoff, identify the files or other resources in scope, the
native conversation that holds the history, and the user's unfinished task
separately. Record the host's own identifiers where it exposes them. A host can
work in a folder without a project or Git repository. Several sessions may use
that folder, and one session may contain a succession of tasks. Match a proposed
receiver to the authorized resources, remaining work and last verified effects.
Keep the source available when that match or the receiver's takeover is uncertain.
An idle source can still accept a write. Check the old writer's actual scope
and the receiver's acceptance before treating a handoff as complete. Scope
also matters after a restart. Reopening stored history in a new process can
resume the same conversation, while a different conversation in the same
folder may have received none of the work. If the user returns to an earlier
linked conversation to amend one item, reconcile that amendment with work
completed in the intervening conversation. Check what the recipient actually
received. Leave unrelated histories outside the task.

Recall can supply a useful preference or an earlier solution. Check the
source and the conditions that made it work. The same note repeated by a
host, an extension and a handoff still has one origin. Keep the applicable
parts when the user corrects another detail. Follow affected dependencies
through assignments, outputs and queued work. If a route closes, check its
effects and use an authorized alternative that honors the same pauses.
The [paper craft example](../research/evaluations/continuity-3325.md#source-replay-3325)
separates replayed history from an independent memory lookup.

An owned client may still hold a live observation after its transport stops.
For [Antigravity ACP](task-state-clients.md#source-replay-3325), compare the
original input and answer with the history returned by the server before
using that observation. Recheck the writer and outbound history even when
the bytes match. For a Codex source change during transfer, keep receipts
for work that already reached its target. Interrupt only the matching active
turn and reconcile its effects. Neither route renews the original deadline.

Where a host replaces the active session, keep the source session locator and
check which session is active after a failed transfer. A veto can leave the
source active. A later failure can leave the successor active even after it
has written the result. Reopen the source when needed and read the actual
result before retrying. Revoking an old session API establishes only what that
API controls. For editor integrations, check file contents independently of
the review UI. A change can already be on disk while it still awaits review.
When a shell job continues in the background, cancelling the turn can leave
its writer active. Check the job's terminal state and read the destination
before another session takes over or repeats the write.
If the user wants to stop a particular background job, use the host control
for that job when available. On recovery, match its outcome to the destination
and resume from the last verified write. A remote destination may have its own
receipt even after the local process exits. When a reply is missing, query
the destination using the original operation identifier if it supports lookup.
If it already committed the write, keep that result. A zero count supports a
fresh submission when the lookup is authoritative and the earlier request can
no longer take effect. Otherwise use a documented idempotent retry if available
or keep the effect unresolved. An operation identifier can support lookup even
when repeated submissions create additional effects.

<a id="withdrawing-a-shared-file-edit"></a>

Before undoing an edit in a shared file, compare the proposal with the file
as it stands. A whole-file restore can overwrite a user's later save even on
a different line. Reverse only the changes attributable to the proposal when
the differences are clear. Keep the current contents if the edits overlap and
the intended result is uncertain. An editor can close a pending review on
save and display “Accepted” without anyone having clicked accept.
[Resource and session examples](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r136-entry-continuity) · [Two-session handoff and process restart](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r137-independent-entries) · [Native replacement, interruption and edit review](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r138-native-successor-and-edit-review) · [Ordinary maintenance, job cancellation and undo](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r139-ordinary-maintenance-and-rollback) · [Stopping an individual job and preserving a user's edits](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r140-job-stop-and-user-edits)

For the effect of retrying with or without checking a destination receipt, see
the [five receiver observations](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r141-receiver-and-shared-edits).

Before admitting a second adapter, check at least same-looking task IDs in both
hosts, overlapping workspaces, unsupported/unknown capabilities, failed updates,
old/new state formats, removal during unfinished work and shared-library changes.
Bind each verdict to its host, entry, version and conditions. This direction
does not prebuild empty candidate interfaces or schedule another adaptation.

<a id="meta-guidance-source"></a>

**Adopting the AI edition.** The
[Meta-Guidance repository](https://github.com/yiheng8023/meta-guidance)
is the sole source for revisions to the framework.
The AI edition uses English as its source. Accord's
[English copy](../product/skill-sources/meta-guidance.md) and
[Chinese translation](../product/skill-sources/meta-guidance.zh-CN.md)
match the [upstream pair at `b5e71fcd`](https://github.com/yiheng8023/meta-guidance/tree/b5e71fcde760d179d0836425acb54752fa03a9b6/guidance/ai)
byte for byte.

Propose changes upstream first. To adopt a revision, update the commit link
and compare both files with that revision, including line endings. Sync the
Codex package copies and check the affected host builds. Runtime loading uses
the packaged texts and does not fetch a moving branch.

Accord has used English as the source since 3.3.21-dev.2.
The earlier [reviewed editions](https://github.com/yiheng8023/YIYUAN-CALIBRATION/tree/31cb6070ed37f84fcb14c4b987e3e4a270119479/common/meta-guidance)
retain their provenance. Version 3.3.20 and 3.3.21-dev.1 used the Chinese
original. Each package contract pins both texts separately.

In the ChatGPT/Codex adapter, the entry reader supplies the English
foundation and task coordination guidance at supported `SessionStart` and
`SubagentStart` events. The Chinese translation is available on demand. The
`SubagentStart` handler leaves parent state untouched.
The Codex `UserPromptSubmit` hook captures the current input and supplies a bounded reconciliation
notice with an authorized guidance locator; it does not repeat the full bodies
or establish their adoption. Exact source
identity and primary exposure are included in package validation. Positive
per-handler limits and bounded output are transport conditions, not evidence of
complete model-visible delivery or behavior. User instructions stay independently
owned; platform priority, trust and unsupported surfaces retain their boundaries.

Begin design review with necessary user results and actual conditions, not
confidence in inherited assets. Goals and human decision authority constrain
effects; implementations and representations remain revisable. Machine-suited
queries, parallelism, state and automation need not imitate human workflows.
Judge them by effect, decision quality, total lifecycle burden and necessary
human intervention. Neither architectural elegance nor a passing lower-level
test proves that the premise or composition is sufficient.

Version 3.3 internalizes applicable question decomposition, typed results,
uncertainty handling and feedback designs through host models, supported tools
and necessary Accord components. Decision implementations are optional capabilities evaluated by the concrete
problem, actual host availability, authority and whole-task benefit; no fixed
provider integration is scheduled. Deterministic checks can use code or native
facts; sufficient host models can supply semantic judgment. A platform API such
as OpenAI Decisions is not proof that Desktop/CLI/IDE exposes or uses it.
Developer experiments do not become default user calls, accounts or keys. No
additional user model deployment, training program or hosted decision service is
introduced. This boundary preserves
ordinary ecosystem reuse and does not prescribe a fixed model sequence or claim
superiority over specialized models.

### Post-3.3.11 shared safeguards review

The [current bounded development scope](operations/PLAN-v3.3.md#3312-环境来源兼容与实际接续2026-11-05)
reviews the existing responsibility chain, rather than adding a universal runtime.
For each applicable guarantee, identify the actual provider, interface, authority,
failure window, observable consequence and recovery/exit owner. Direct host reuse,
shared host controls and a suitable third-party composition can supply the effect;
Accord supplements a demonstrated gap. Host availability does not establish that
the selected task or entry adopted the control. Third-party capability is general;
Matt Skills are one example, not a dedicated integration dependency.

Existing connection/session time bounds, conditional retry handling, broken-state
rejection, writer rechecks and scoped independent recovery retain their measured
limits. A timeout or an AbortSignal is not proof that an uncooperative callback or
an external effect stopped. Assess late effects, missing acknowledgements, changed
authority/writers and surviving recovery ownership before retry or compensation.
Choose needed redundancy and failure containment by the relevant fault and
consequence; do not require every component to own a circuit breaker. Reuse the
following allocation and evidence rules before adding, replacing or retiring code.
The earlier preparation added no runtime guarantee; subsequent confirmed repairs retain separate source and behavioral evidence.
The native input reader also recognizes the observed, strictly attributed
single-part environment wrapper. It retains the source as pending review data,
including instruction-like text; it neither imports authority nor clears pauses.
An actual source-built helper reconciliation/bind is distinct from loaded MCP
recovery and complete application acceptance.
For Windows version probing, a failed owned-tree stop can fall back once to the
retained primary-process handle within the existing recovery window. Tree-stop
and primary-fallback diagnostics remain separate from actual exit/close events;
unobserved descendants and recovery responsibility remain unresolved.
The [bounded adoption review](../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-04-普通任务能力采用与纠偏的有界复核)
uses existing host history to distinguish source reading, actual method adoption,
peer-feedback corrections and later verification. It introduces no new router,
watchdog or per-task ceremony. A file read is not a typed Skill-call receipt;
observed adoption is not a counterfactual measure of Accord's contribution.

In the Codex development adapter the ordinary entry matches enabled Skills to
the next substantive operation. When the host shortens a useful description,
the existing inventory can search the native names and descriptive text with
`skillQuery`. On desktop the installed helper can use the bundled Codex executable when PATH has no CLI. The root MCP forwards the host-supplied path. An entry that prohibits approval may decline the mixed read/write coordination tool before the plugin sees the request. Use an available native inventory or the installed metadata helper only within the current executor’s permissions.
A single native inventory supports up to three alternative phrases and returns
up to eight enabled word matches. A miss also returns up to 24 enabled
descriptions for the host model to compare by meaning. The browsing order
brings standalone workflows from the user scope forward, including when a
plugin's qualified workflows share that scope. The model still compares
the descriptions for the current task. If the word matches do
not fit the work, set `semanticOffset: 0` and use its `nextOffset` to continue
browsing as needed.

The coordinator checks the selected managed source and policy. With
`skillRequest.useInCurrentTask: true`, `search_skill_catalog` provides the
verified original for the current task. For a separate supported turn, attach
the prepared native Skill item alongside the original task request. A source
that reserves invocation for the user also binds delegated
selection. A material capability gap, recurring workaround or likely reduction
in rework can justify comparing a maintained public alternative under the
current authority. The acceptance evidence is the choice in the original task
and its effect on the deliverable. A native-only initial setup is supported.
Installed Skill packs and configuration managers are optional. Existing host
marketplaces and public capability searches supply candidates for a specific
need. Installation and trust follow the user's applicable decisions. Verify a
native replacement against that need before releasing a redundant task route.
Shared installations retain their owners, dependents and recovery responsibilities.
[Ordinary-entry acceptance](operations/ACCEPTANCE-v3.3.md#r150-acceptance)

### Responsibility before packaging

The inherited duties are coverage indexes, not thirteen modules or a fixed
sequence that every task must traverse. Allocate responsibility by its actual
execution and failure window:

| Work | Responsible means and activation | Required evidence |
|---|---|---|
| Task delivery, immediate correction and result verification | Accord owns faithful goal/authority propagation, applicability and result criteria; the active host Agent and supported tools supply reasoning and operations | Authorized actions, correct result and relevant post-state; a current correction must not wait for a cross-task learning pipeline |
| Continuity, recovery and resource exit | Available host controls or a declared composition with necessary state and an applicable surviving failure owner | Check relevant duties against the same execution/state change; in-place continuation need not hand off. An actual carrier/source transfer requires destination reconciliation before safe source release |
| User-authorized package lifecycle | Host lifecycle controls available before installation and after removal, plus any necessary independent compensation | Exact selected components, active state and residue; an absent Skill cannot execute its own unavailable recovery |
| Maintainer assurance and optional reusable learning | Product qualification or an authorized, useful persistence task, separate from ordinary use | Evidence appropriate to the claimed product effect, comparison or reusable correction; these activities are not required ceremony for every user task |

A necessary outcome survives retirement of a redundant implementation. An
unnecessary outcome needs an explicit revised commitment and dependent acceptance.
Unknown irrelevant state need not block safe work; unknown necessary state
cannot be silently promoted. Safety, functional and other applicable quality
floors cannot compensate for each other through an average score.

This allocation applies to every duty, not only adaptation. User decisions and
authorization remain user-owned. Accord must retain the policy, necessary state,
dependency checks and verification needed for its declared result. It may reuse
host reasoning, events, storage and execution, but must verify those dependencies
and respond when they cease to suffice. Machine-checkable consequential controls
need an actual delivered caller; prose or unused reference code is insufficient.
Customized settings and extensions are normal operating conditions. Reuse
compatible help and contain conflicts within their affected scope. Unknown or
broken host facilities require a specific unmet condition and feasible recovery
route, not blanket environmental blame or unconditional compatibility claims.
Open-source, noncommercial delivery retains the same agreed functional, quality,
recovery and maintenance standards; production readiness must be demonstrated.

Accord provides a logical coordination layer between the agent and available
integrations. The agent can act directly or combine capabilities. Accord
helps it recognize a gap, choose a suitable combination, carry user decisions
across steps and verify the outcome. Calls can go directly from the host
to each tool. Where the host already handles a duty reliably, avoid duplicating
the work.

Resolve collisions by verified source, applicable scope, current user
authorization and actual host limits. Installed
extensions and their output cannot promote themselves to user authority. A Hook
can guard supported execution points; do not extend that claim to other paths or
confuse a model interpreting conflict advice with deterministic enforcement.

When a choice can change the outcome, compare feasible combinations of host
functions, installed workflows, integrations and reliable external resources.
For example, a project Skill can identify the right distinction, the host can
read the actual state, and a maintained vendor source can resolve a version
question. Compare the expected benefit with permission, upkeep and exit costs.
Use task results to keep, replace or retire a component or an obsolete check.
Record which duty transfers and inspect its new owner before releasing the old
route. The original evidence stays bound to the version that produced it.

Context exposure is part of that responsibility. Keep controllable standing
guidance small and load applicable detail on demand. Distinguish a capability
catalogue from full instructions, tool output and retained history. Resolve
instruction conflicts through the actual instruction hierarchy and applicable
authority; reconcile factual disagreements with evidence. Disabling a capability
does not retract earlier text or repair decisions already influenced by it.
Measure reduced exposure alongside discovery, task results and necessary state
integrity. The recorded native CLI budget probe demonstrates a smaller rendered
catalogue, not a universal budget or improved Agent behavior.

The Agent owns the choice, activation, operation and release of applicable
capabilities within bound authority. Users can state outcomes without knowing
buttons, worktrees or conversation topology. Prefer supported background APIs,
CLI and bounded configuration interfaces; verify actual availability and all
effects before acting. A visible control alone does not prove a callable route.
Temporary worktree use includes result integration and release of unneeded owned
allocations, even when host automatic cleanup is off. Preserve active dependents
and explicit retention decisions. Native operations can combine effects: the
observed Desktop settings deletion handler archives supplied tasks before
deleting a worktree. Those effects need their respective authority. The source
records this code observation and its limits; no deletion experiment was run.

<a id="current-candidate-and-scoped-connections"></a>

### Current release and scoped connections

See the [published releases](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest) for the current distribution and the [baseline](operations/BASELINE-v3.3.md) for its exact source, qualification and adoption evidence. The [current plan](operations/PLAN-v3.3.md#current-work) owns the next development scope. The earlier 3.3.15 qualification, publication and adoption retain their original subject in the [fixed release record](https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#目标与当前写者).

#### Historical 3.3.13 observation

The following original release/adoption account retains its recorded-time wording, source identities, clocks and limits; its word "current" does not identify today's release.

The current published Codex package is [3.3.13](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.13),
from exact commit `2a1bf4cbb4e34de25cc144f1ef2693815dac3dfc`. Its r100 source qualification
passed 1,468 local tests, three static checks and the original 18-case / 17-scope
two-phase qualification. [CI #1061](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/42858639379)
has the sourced terminal attempt2 completed with all10 jobs successful. Both native artifact groups were checked
against this exact source. The original unacquired macOS/Python3.11 job and its
single-job retry retain their own provider records; the other nine successes
retain their original execution clocks. The enabled local3.3.13 cache/catalog and persistent pinned source are verified. After normal restart, this same chat reported MCP 3.3.13 and six listed loaded functions matching source. At that adoption check the original goal and bound input/output conditions were preserved and the then-current input was complete and reconciled. Subsequent protocol retirement is recorded separately. Tag CI #1062 also completed with all 10 jobs successful, and its 18 native artifacts were independently checked.
Original failures and limited host roles remain scoped; ordinary host resumption
does not establish plugin-attributable recovery or general incremental value.
The previous [3.3.12 observations](https://github.com/yiheng8023/YIYUAN-Accord/blob/2a1bf4cbb4e34de25cc144f1ef2693815dac3dfc/docs/architecture.md#current-release-and-scoped-connections)
keep their exact source, clocks and adoption limits.
Earlier package descriptions retain their historical versions. See
[current continuation](operations/CONTINUATION.md#目标与当前写者).
The [3.3.2 release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.2)
and its bound qualification retain their exact `ef8bde2a` subject; earlier releases
also remain immutable. Version declarations and candidate validation alone do not
establish publication or adoption by another task or entry.
The historical3.3.6 slice, following3.3.5, added bounded support for host-authored reasoning configuration records, tools-only world-state merge patches and native Goal starts with a new execution root. Settings and tool-directory changes retain ordered control digests and independent observations; they are not human input, invocation or permission. New-root association retains normal completion, source identity, timing, trusted Goal context and known-root non-reuse checks; it makes no old parent-child or same Goal database ID claim. Current publication, loading and recovery evidence is tracked in the [continuation record](operations/CONTINUATION.md#目标与当前写者). It retains typed Goal runtime context as source evidence rather than human authority, and composes proved Goal/human execution lineage without owning Goal state or dispatch. Execution attribution does not establish unchanged permissions or complete recovery, and persisted host snapshots do not grant Accord new authority. The transcript adapter is bounded to observed shapes, not a stable upstream protocol or blanket Goal support. See the [state-client contract](task-state-clients.md#goal-运行时上下文与自动续轮).

That retained implementation reuses source-bound record validation for a same-execution late-input origin and Goal-chain attribution. This lookup neither skips uncovered human input nor changes read windows, permissions, Goal dispatch or recovery eligibility. A readable source segment is separate from execution attribution, reconciliation and complete recovery.

#### Interfaces in the maintained Codex adapter

Use the manifest and tools exposed by the installed version. The 3.3.19 release
exposes three state tools and `coordinate_task_execution`. The 3.3.20
adapter adds `search_skill_catalog`, the same-turn long-bind review described below
and a progress-change reminder in binding results.

The package exposes one brief coordinator and four independently discoverable specialist
Skills for capabilities, continuity, verification and plugin lifecycle. Native
SessionStart and SubagentStart supply the English meta-guidance and the same
brief Skill body with package-local pointers. UserPromptSubmit captures input
and provides a bounded state reconciliation notice, without repeating that body
or depending on its readability. The notice reuses applicable guidance and
identifies an authorized recovery path for missing or changed guidance before
dependent actions; it respects disabled components and does not prove adoption.
SessionStart supplies the coordination body separately from the companion
checkpoint Hook's recovery evidence, preserving its bounded snapshot budget.
Startup guidance reads the packaged brief, with no task-state access. A missing
brief is an entry failure; unavailable optional details hold only dependent work.
The package also registers one host-managed stdio MCP process with
`inspect_task_state(cwd, includeNativeInputs?, includeContext?, contextMaxAgeMs?, contextAssessment?)`. It reuses checkpoint `status` and returns a selected
subset of the caller's native MCP metadata separately from that snapshot. The
caller selects an absolute workspace; the tool does not attest it as the host's
current cwd. The state read does not write checkpoints or business files, open a control connection or dispatch
a new task. The shared handler also checks existing owned execution: an invalid source can
trigger protective cancellation and retain operation evidence. Missing input/state remains unavailable. In the inspected host, Hook
session identity is shared by descendants: when native session and thread IDs
differ, the reader holds checkpoint lookup instead of adopting ancestor state.
State inspection adds a host-owned process lifetime and reuses the existing store.
The separate execution route below opens its scoped recorder only for a transfer;
it adds no remote service. Installation, actual tool use and resource release remain
separate checks.
If the full state observation exceeds the MCP response bound, the tool preserves
input, pause and recovery gates and explicitly marks omitted contract/inspection
details. `checkpointSource` identifies the saved file and the digest captured in
the same checked read. Verify that digest over the bytes actually parsed, recover
the full contract, and recheck current input, revision, digest and recovery flags
before dependent effects. The saved file contains baselines and predicates, not
the omitted current business-file observations; inspect those files separately
when needed. This fallback neither empties unresolved duties nor raises the bound.
The separate `manage_task_state` tool supports `bind`, `pause`, `retire`,
`reconcile-input` and `renew-input-origin` in that same runtime and storage. It accepts only their declared fields, caller-observed
epoch/revision and workspace; native root identity and `nativeTurnId` come from
MCP metadata. The helper checks the turn initially and again under the input lock
before publication/deletion, including host continuation that retains the human
input epoch. Legacy helper callers without this optional turn guard retain their
own identity responsibility. No business output, host mode, replay or lock recovery
is changed through the tool. Pauses and unresolved conditions retain their existing
rules; reasons are caller claims, not proof of authorization. Mutating/destructive
annotations are accurate hints, not a guarantee of approval or server authorization.
Guarded healthy binds retain `nativeInputOriginProof` in the same atomic
checkpoint write. It binds the verified cursor to the exact receipt, input basis,
epoch, session and workspace; inspection never writes this proof or accepts it
from caller parameters. It only locates source evidence for revalidation. The
ordinary origin search remains 16 MiB and the retained origin-to-EOF validation
window remains 32 MiB. To classify a window at that origin, the context reader
uses adjacent records from the header or from spare read capacity. A compaction
start in that prefix stays open until a completion matches its thread, turn and
item ID. Input verification starts at the original anchor. A coherent retry
compares all prefix bytes used by the observation.
For a native bind at the current receipt and an existing matching revision,
each of the initial and commit proofs may reread its exact retained window once
after a same-file append. Each scan reads at most 32 MiB from the anchor plus a
64 KiB header. The ordinary read-only retry budget stays cumulative. A changed
prefix, new input or control, incomplete record, or another append during the
retry still holds publication.
An older or changed basis, pause or unverifiable prefix
still holds dependent actions; saving a cursor neither rolls its origin forward
nor establishes unlimited continuity or takeover.
When that window is exhausted, explicit current-host input inspection can
locate one newer desktop receipt in the bound rollout, using the receipt's
file modification time to guide the search. The lookup reads the 64 KiB
header and at most 32 further 64 KiB pages. It matches the typed human text,
its adjacent native completion and the Hook output carrying the same receipt
epoch and workspace. The input index and source digests support readback.
Missing or misleading times, long records and exhausted probes leave the
input unlocated unless those original records can be verified.
Surrounding input coverage stays unknown. Only the complete prefix verifier
can supply a cursor for reconciliation or a guarded state change.
In the 3.3.20 adapter, `bind` on an already bound task can stream up to
96 MiB from the original input anchor in a cancellable 15-second request.

In 3.3.21-dev.15 a stored receipt can match the checkpoint while newer
records still need review. For a verified same-file origin the reader hashes
the sealed prefix again, then checks up to 96 MiB of new records. Only a
complete six-record compaction of that root can extend the read by another
bounded span. The parser, outstanding calls and hash continue across the
boundary. The entire span is limited to 256 MiB and the original deadline.
A successful inspection never moves the origin.

Starting with 3.3.21-dev.16, a reply can arrive before that turn ends.
The reader checks the Hook entries on each side of the saved cursor.
An optional `originWindow` binds the last physical Hook and, for an extended
turn, the first short cursor to the unchanged v1 proof. Each pass rechecks
both byte and signal digests. New replies do not reset the read allowance.
A media review can change the receipt epoch without adding a Hook. For a
legacy review the reader verifies the original image, cursor and Hook
before using that boundary.

If the next turn starts before those replies are bound, the reader checks
their turn, user attribution, order and time through the previous close.
All captured images still require review before the bind. The new turn
must have its own verified start. [Examples and limits](task-state-clients.md#turn-reply-3321)

An in-turn deadline refresh in persistent mode consists of a host message
and the immediately following deadline digest. Both stay in the evidence.
They add no user input and change no task permission.

In 3.3.21, a Desktop update can interrupt a long task and start another
turn without a user message. The Codex reader checks the old root, the
ordered restart notices, the new context and the reference to the specific
notice. It checks the updated prefix list against a complete rebuild with
the original permission instructions. An inspection can then locate the
interruption. It returns no usable cursor, keeps effects unverified and
leaves the writer and pause unchanged. A reviewed rebuild can extend a
read span within the existing total limit.

From dev.19, a user can also reply while the resumed turn is running.
For each reply the reader checks the original message, its completion and
the matching Hook receipt in order. After a complete rebuild it can move
the read origin to the context preceding the first reply. The latest
receipt still identifies the current input. A missing or conflicting
record keeps the old checkpoint intact. After a second rebuild, the reader
checks the restart against the original attribution and permissions. Before a
rollback, try the older reader on an isolated copy. It may display a pause
without being able to bind the next message.
[Recovery behavior](task-state-clients.md#desktop-restart-3321)

For a separate ordinary turn, a bind can move the origin only after the
old root closes and the new prompt can be proved independently. The new proof
stays within 96 MiB. Optional checkpoint data in `originPermissions` binds
a comparison digest to the proof so a later compaction can check its
permissions against the last verified snapshot. It confers no permission.
The reader checks the adjacent startup records again when resolving a
subsequent interruption. [Scope and fallback](task-state-clients.md#active-growth-3321)

The r227 reader can follow successive ordinary turns when the native records
account for each transition, the model and permissions, and the captured
user inputs. Workspace instructions reloaded by the host retain references
to both original records so their effect on the task can be reviewed.
The r228 reader also recognizes a paired date rollover and a Desktop update
that interrupts a turn. After a verified update boundary, the checkpoint
keeps the interrupted turn's source range as an unresolved condition across
subsequent binds. Effects on individual targets require their own readback.
If the tool returns bound media
locators, open them through `read_task_input` before `reconcile-input`, then
inspect and rebind the current receipt. An ordinary inspection can still report
unknown coverage. A missing transition leaves the previous checkpoint intact.
For client integration, bind/pause/retire parameters, contract changes or error
reconciliation, use the [task-state client guide (Chinese)](task-state-clients.md).
Every bind explicitly supplies `result`, `inputs`, `outputs`, `nextAction` and
`canContinue`; the client supplies the complete reviewed contract, not implicit
empty defaults. Missing fields are rejected before the helper operation, with
the required/missing names and `effect: not-requested`. Errors after an operation
begins still require post-state reconciliation. The examples construct parameters
from a fresh observation; they do not grant authority or invoke real tools.
The host may require approval for this tool; a `never` policy can reject it before
the adapter runs. Inspect the actual disposition and retain unfinished work;
do not change policy or switch routes merely to bypass a denial. In the inspected
App Server, a tool error is a failed item with a result, whereas a host denial has
an error and no result. Raw MCP `isError` is not repeated in that normalized result.
An execution error requires post-state inspection; a successful operation with
oversized inspection details returns a compact success receipt rather than hiding
the applied mutation. Transport failure does not establish absence of prior effects.
The same process exposes `read_task_input(cwd, index?, offset?, maxChars?,
expectedReceiptEpoch?, sourcePart?, reviewPage?)` for recovery text or a bound native source
part. It reuses `read-native-input` without
another store or control connection, selects only the root session from native
call metadata and returns captured-input pages with their original hashes and
input-loss/resume/interruption flags. The returned next cursor pins the observed
receipt epoch; a changed epoch rejects that page instead of joining different
bases. Captured input is not complete history, attachments, work progress or new
authority. With `includeNativeInputs`, an inspected cursor, record offset and
hash, and part index can select original or pending text or one inline PNG;
the source selection requires the observed receipt epoch and cannot be combined
with `index`. Image content is transient and within the existing 8 MiB input
budget; wrapper paths and remote URLs are not fetched. Reading bytes does not
prove understanding, replay input, clear quarantine, resume pauses or establish
restoration. The command helper remains available where this tool is not.
For `native-input-reconciliation-required`, inspect with `includeNativeInputs`,
review the actual pending source content and coverage, then use the same observed
epoch, revision and evidence cursor for `reconcile-input`. The operation checks
native identity and source freshness, records the supported input coverage under
a new receipt epoch, and requires an explicit full contract rebind. It does not
clear recovery flags or resume a pause; unsupported or unavailable evidence remains
unresolved. See the [client guide](task-state-clients.md) for the parameters.
Context reads are opt-in. They reuse the Hook-bound transcript reader and match
its thread, turn and model to this call's native metadata; the recorded session
version remains separate from the current host version. Different input epochs
are not combined. The caller may select an appropriate age limit; original sample
time, expired-state diagnostics and unobserved-tail uncertainty remain. Without
current host evidence, raw transcript counters do not establish assessment identity.
The optional `contextAssessment` closes the same tool's forecast path by calling
the existing `assess-context` helper. It binds a prior receipt epoch, checkpoint
revision and context generation to the caller's original times, integrity evidence
and sourced tail/work/transfer/recovery/safety estimates. Current native identity
cannot be supplied in arguments. Fresh counters in the same generation may grow;
changed input, revision or generation instead requires reassessment. Assessment
uses existing transient locks, preserves saved state and pauses, and grants no
dispatch or source release. The default status-only call does not read context.
The MCP implementation version is captured from package metadata at startup;
development source execution uses the development projection as its version source.
The ordinary CLI development observer separately reports Hook guidance delivery
and native turn configuration. The latter requires one matching `turn_context`
between the bound turn start and the next turn, before model work or other
non-user native items; missing,
duplicate, conflicting or late records remain unknown. Model, effort, workspace
and collaboration mode are reported configuration, not proof of provider execution.
The session header version remains recorded history. Goal state stays unknown
without its own evidence. Byte length, hash, line and source path retain the
observed snapshot boundary; this projection does not grant case admission or
change an execution receipt's validity.
The continuity Skill obtains decision-relevant Goal state separately through an
available native current-task query or an already-owned App Server connection.
The latter's `thread/goal/get` reads persisted Goal state without resuming a task
in the inspected Codex 0.155.1 source; its Goals-feature gate can reject the read.
A null response establishes absence at the observation time only. Unsupported or
failed reads remain unknown, and this guidance creates neither a control service
nor permission to enable a mode. Existing CLI condition projection stays unchanged.
Standalone startup resolves configured state/session/home/temp paths against its
original cwd, then leaves the plugin cache directory before serving. This avoids
pinning a Windows cache directory during native replacement without rebinding
relative state paths. It does not itself reload code already held by an old process.

In the r155 developer package, a trusted `PreToolUse` for Bash and MCP calls
asks the existing local MCP process about a recent failed operation. It reads
the last 16 KiB of the current native transcript. If this window contains
current-turn reasoning or commentary but no deciding event, the reader extends
it once to 64 KiB. A matching failed item
requires the same thread and turn, then a header check binds the workspace.
An available later model request can receive recovery guidance. An ephemeral
session or a task ending immediately after the failed tool can miss this signal.
Tool permissions, execution and remedy selection stay with the host and agent.

The checkpoint connects UserPromptSubmit, SessionStart, SessionEnd and Interrupt.
The development-only Stop continuation was withdrawn from the product. These
connections establish available mechanisms, not demonstrated ordinary-task adoption
or end-to-end completion. The Agent binds necessary file inputs, output predicates and
the next authorized action against the current native input receipt. The helper
checks actual file hashes and specified JSON facts, detects stale inputs, and
preserves unmet results for the next legitimately initiated task operation.
It never requests a new conversation turn, even when results remain unmet. Fresh user input invalidates an unreconciled
old continuation; receipt publication and retirement protect concurrent input.
All predicates on a file use the same observed bytes, followed by output and
input stability checks. External writers remain independent; these observations
are not an atomic workspace transaction. Pause retains the old contract epoch
until an explicit rebind reconciles new requirements.

This adds scoped task state, no daemon, command executor or extra model call.
The helper never decides user authority or whether the selected predicates fully
express the goal. It leaves semantic judgment, execution and unsupported paths
with the host Agent. Unfinished checkpoints survive session end. Retirement of a
verified or explicitly cancelled task removes the matching checkpoint and input
receipt and may retain a minimal acknowledged-failure generation. Proven dead locks
have an explicit recovery operation.
Recovery callers serialize owner inspection through deletion using a shared
`.lock.recovery` gate; ordinary operations keep their existing state/input locks.
State-lock recovery does not acquire the input lock, so two locks left by dead
owners can be recovered in order without a new lock-order cycle. A leftover
recovery gate is not automatically reclaimed: the caller must establish
quiescence and bounded maintenance authority. All copies recovering the same
session must honor the gate, or maintenance needs external exclusivity; an older
recovery helper can bypass this protocol. A gate-only legacy location remains
visible rather than silently selecting a different state directory.
Input failure is latched outside the
input lock with session/workspace generation watermarks, including malformed or
oversized transport whose session cannot be bound. The epoch combines the receipt
and current failures. The surviving caller must reconcile and replay the actual
current native input using that recovery epoch; an old replay cannot acknowledge
a newer loss. State mutation rechecks freshness after publication. Retirement checks
failure generations after deletion and restores its missing checkpoint/receipt
before rejecting a concurrent input failure; partial deletion is also compensated.
These operations preserve failure watermarks and are not an external-writer
transaction. If failure storage or compensation itself cannot work, the native
caller must hold and recover through sufficient means; cross-process protection
is unknown. The named `--hook UserPromptSubmit` capture and token-bound replay
transport allow up to 8 MiB of JSON. Other helper transport and bound checkpoint
JSON remain bounded to 128 KiB.
The root-task input receipt retains successfully captured native input text and its hash
in event order, bounded to 8 MiB without silent truncation. Recognized historical development Stop
callbacks are not appended as user input; explicit recovery replays remain labeled.
`read-native-input` returns bounded Unicode-safe pages only when requested, with
original hashes and a continuation cursor. It creates no files or locks: observed
publication locks or changed input/failure evidence reject the read. A stable
snapshot establishes neither later freshness nor transactional isolation from
external writers. It does not replay an event, clear
quarantine or a pause, or authorize effects. Legacy receipts report unavailable
text; the captured range is not complete prior history, attachments, progress
or proof that embedded text represents a new human decision. Corrupt text is
rejected. Full storage fails capture using the existing failure/replay protection.
This local copy can contain sensitive user text and must not be included in routine
public evidence. It follows the same receipt retirement rules below, without a
new service, transcript scan or model request. An older executor may omit this
field or reader; retain a compatible executor for unfinished recovery needs.
On `SessionStart` with `source=compact`, a read-only recovery snapshot replaces
repeated generic entry discovery. It compares complete captured bytes of the
input, checkpoint and both failure watermarks, rejects overlapping publication
or recovery locks, and changes no epoch or state. Within 6000 serialized UTF-8
bytes it supplies complete captured input when it fits and checkpoint core fields
when they fit; later corrections are never hidden behind an inline input prefix.
Source paths, hashes and a prepared input-page request support further inspection.
Checkpoint inputs and output predicates remain in the full source file. Oversized
metadata falls back to unknown with retrieval locators; when exact paths alone
exceed the snapshot budget, those locators are emitted separately and intact.
This is optimistic evidence delivery, not completed restoration, current authority
or a transaction with external writers. Pauses, interruption, replay requirements
and epoch differences remain explicit. `status` reuses the same optimistic
read boundary, including outcome inspection before the second source read. It
needs no write access and rejects observed publication/recovery locks, changed
bytes and incompatible checkpoint identity. Invalid JSON or unavailable files
identify their source role without echoing stored content; failure has a nonzero
exit and never becomes an unbound success or automatic repair. This is not a
transaction over external files and grants no authority for later actions.
The status field `inputReceipt.present` reports whether that same snapshot contains
a stored input receipt file. A missing file with a failure watermark is labelled
`missing-stored-input-receipt`, rather than a legacy receipt. The separate
`inputReceipt.failureWatermarkScopes` lists only `session` and/or `workspace`;
acknowledged markers remain listed. These fields do not establish which input
failed, when it failed, native message delivery or permission to replay. Existing
replay, pause and input-reconciliation requirements continue to govern state changes.
An empty local receipt set and a native SessionStart(startup) are not sufficient
evidence of no earlier input: the retained rust-v0.161.0 startup error paths can
run UserPromptSubmit before the pending startup Hook. An unidentified transport
failure there leaves only a workspace watermark. Automatically accepting that
watermark at the later startup could hide this same task's missing input. Recovery
therefore keeps the existing task-scoped reconciliation and current-token path;
startup guidance alone does not establish a clean input baseline. This source
counterexample does not attribute the local historical watermark to that failure.
Resume reconciliation and input publication retain their existing write locks
and lifecycle semantics.
Failure watermarks remain until their owning
state directory can safely be retired, without clearing another task's uncertainty.
SessionEnd removes only unbound receipts with no pending input recovery or
interruption. An interrupted receipt remains available even if no checkpoint was
created; ending the native session is not evidence that its unfinished goal was
cancelled. Later native input can be reconciled normally, and explicit current-epoch
retirement remains available to a caller with verified cleanup authority.
A native input blocked by another
Hook can exit without either callback; a surviving caller that verifies this
exit can retire only the matching unbound receipt using its current epoch,
revision zero and a reason. This operation cannot retire a bound checkpoint or
establish task completion. Without a callback or surviving caller, automatic
retirement is not established; the helper does not supply its own scheduler.
Event availability is not a universal Hook-count requirement. The source at
Codex `rust-v0.144.0-alpha.4` lacks Interrupt and SessionEnd Hook events, but its
[native cancellation path](https://github.com/openai/codex/blob/049586f41571e74b44c841868bca3a2233214a71/codex-rs/core/src/tasks/mod.rs#L829)
cancels and aborts the running task and emits TurnAborted; its
[turn loop](https://github.com/openai/codex/blob/049586f41571e74b44c841868bca3a2233214a71/codex-rs/core/src/session/turn.rs#L372)
does not route cancellation errors into new automatic turns. A retained
checkpoint cannot start execution. Without Interrupt, that receipt remains
historical until the next native input or resume invalidates its old binding;
inspect prior effects and writers before dependent work. Native cancellation
does not undo external effects, and session-shutdown resource cleanup must not be
assumed for every mid-turn cancellation. Without SessionEnd, use the existing
authorized surviving-caller retirement route; absence of that caller leaves
cleanup unverified. These source-level alternatives do not identify a running
cloud controller or prove its plugin adoption, cancellation behavior or admission.
The default durable directory is `~/.yiyuan-accord/task-state`; an explicit scoped
directory can override it. Exact-session legacy temporary data stays in place;
conflicting locations are not merged. An empty state directory is not an installed
package cache or an archive executor. CLI checks establish local behavior; exact
native loading and ordinary task use remain separate observations. Current
evidence and unresolved conditions are linked from
[continuation](operations/CONTINUATION.md). Earlier host-specific mechanisms and
observations remain recoverable at their
[exact historical revision](https://github.com/yiheng8023/YIYUAN-Accord/blob/22f99b0e02e3ed8d0061262654953c6e2dcbfd46/docs/architecture.md#current-candidate-and-scoped-connections);
they do not describe the current distribution. Final package changes need
explicit affected-dependency review, not a new date on a historical run.

Continuous correction applies throughout development, including after
a function works; it is not a once-completed planning phase. User-owned
AGENTS.md files are external conditions, not a delivered dependency or a
substitute for Accord's responsibility.

The current package supplies its entry and recovery duties through supported
native events, without requiring user or project instruction files. The historical
2026-09-11 isolated no-model probe with no `AGENTS.md` confirmed the source-Hook
entry/recovery variant it bound, including retained input and renewed recovery
hints after native context renewal; it does not validate every later entry variant. This
does not prove autonomous restoration or a complete user outcome. The earlier
Windows probe lacked an enabled sandbox backend, so managed read-only permissions
with approval disabled could not admit the command. With a real restricted-token
backend and the same read-only/never policy, the old reader then failed because
it created lock files. The corrected reader retrieved the captured original text
after native context renewal without those writes. This controlled transport
does not demonstrate autonomous choice, semantic restoration or subsequent task
delivery. Source, original failures and limits are recorded in the
[read-only recovery observation](operations/PROCEDURE-v3.3.md#只读恢复的沙箱前提与读锁修正2026-09-11).

Context signals also depend on the actual entry. The helper's `--context-signals`
interface consumes caller-supplied native events; it does not subscribe to a
Desktop event stream. Collect connection-level `thread/settings/updated` together
with the turn events in transport receive order; a turn-only subscription is
not a complete input stream. Settings snapshots describe the next turn, while
`model/rerouted` changes only the active turn's observed model. The next
`turn/started` adopts the latest configured model and requires fresh usage.
Record receive times at the transport reader, not when a delayed queue consumer
handles events. In the tested 0.154.0 dynamic-tool flow, the first tool call
preceded its usage notification; that notification followed the tool response.
Return unknown promptly when it is missing rather than waiting for data whose
delivery depends on completing that same call. A later query can use fresh
events, but this does not prescribe repeated polling or measure occupancy.
The current-model and queued-settings tool roundtrips are recorded in the
[controlled connection observation](operations/PROCEDURE-v3.3.md#有序信号工具往返与历史交接复用2026-09-13).
Native context tools may offer a direct alternative when
actually exposed and authorized. In the inspected host version, their remaining
budget uses the tighter applicable auto-compaction or full-window bound; it is
not an efficiency measurement. An experimental setting is not a package
prerequisite. Tool absence, unknown data or a policy denial must remain distinct
from a successful query, renewal or recovery. Source and probe limits are in the
[bounded observation](operations/PROCEDURE-v3.3.md#无agents入口与原生上下文工具边界2026-09-11).

This is the current implementation shape, not architecture law. Skill/Hook count, dependencies,
layout and admission may change together when evidence supports the change.
General autonomy or incremental value beyond the admitted scope is not established. Accepted cases and
impact assessments support only their declared conditions, subject to current
dependencies and independent qualification; use the bound evidence in continuation
instead of treating a historical count as the current state.
Native success can satisfy a duty but does not prove Accord benefit;
forcing a Skill invocation or evaluator rescue cannot establish ordinary-entry
autonomy.

The repository has separate roles:

- The current host package supplies guidance, native entry and recovery hints,
  and the scoped task-state helper described above.
- The no-I/O reference core evaluates supplied facts and policy; it does not
  discover capabilities, authenticate facts or actuate the host.
- Maintainer validation checks source, package identity, evidence and historical
  integrity within its declared scope.

These roles need not all run inside a user's task. Not connecting the reference
core to the Skill is not itself a defect. Add a connection only for a necessary
effect and a real caller, and validate that composition through the actual entry.
The current core's existing callers are historical evidence recalculation and
tests. Source labels and tri-state facts are supplied by callers; the core does
not authenticate or collect them. Its whole-observation invalidation is not yet
an implementation of dependency-scoped adaptation in an ordinary host session.

### Optional representations and host cooperation

The current capability map, duty references, work sequence and scenarios serve
review of the consensus plan and its machine validation projection. Version 3.3
maintains the current consensus in its documents. The duty `dependsOn` view
records implementation order. Runtime decisions follow actual task conditions
and feedback.

The uncalled self-contained graph demonstration was removed from the current
tree. Its
[exact historical version](https://github.com/yiheng8023/YIYUAN-Accord/blob/1e5ef9635b41c576edd622001fd477f391944b59/research/PROTOTYPE-dynamic-relation-graph.html)
remains recoverable; frozen source references resolve at their original revision.
This removes an inactive asset, not a functioning host capability, and proves
no runtime speedup. Historical Git indexes and frozen graph assertions still
serve provenance and replay checks; they are not ordinary-entry graph features.

Native means are a low-burden start or equal-fit preference, not an exclusive
route. A material gap or plausible net benefit can justify bounded comparison
beyond installed inventory even when native can finish. Reuse callable host
discovery, selection and lifecycle; use reliable external research as needed.
Compare required effects, evidence, fit, maintenance, license, permissions and
full adoption/use/recovery/exit cost. Stop when further search is unlikely to
change the safe choice. Discovery grants no installation, account, data or cost
authority; a specialist label does not establish domain quality.

<a id="dynamic-relation-graph"></a>

#### Using the dynamic relation graph

The [current plan](operations/PLAN-v3.3.md#dynamic-graph-work) selects a
rebuildable graph for two uses. Maintainers can trace requirements, components
and evidence to find what a change affects. In an ordinary task, people and
Agents can ask what is relevant to the goal, what remains open, who can act
and which source supports the answer. An execution or handoff uses the
authorized host entry to act and verify its effects.

| Data | Owning source | Example query |
| --- | --- | --- |
| Design, criteria and coverage relationships | Consensus and acceptance documents, with stable identifiers and machine mappings in `product/development.json` | Which obligations, cases and evidence need review after a criterion changes? |
| Components, capabilities and resources | Git and manifests for declared relationships. Current host observations for effective availability, health and access | Which available capabilities can take part in this task, and what depends on them? |
| Task goal, authority and effects | User decisions, native receipts, protected checkpoints and verified effects at the target | What must be inherited, and who holds write authority for this workspace at the requested point? |
| Acceptance, package and publication | Evidence scoped to the evaluated subject, package identity and verified publication records | What does this result support for this candidate and its operating conditions? |

Use the existing stable identifiers to derive relationships during import.
A node can stand alone and stay addressable by its identifier and source.
Create a typed edge when an owning source supports the relationship.
One node can carry several labels, including several values for the same
dimension. Use labels for selection, with dimensions such as entry, claim and
duty. Use typed properties for values that need interpretation or comparison,
such as an effective time or a result. Projections retain the node's identity
as its labels change. Interpret permissions and outcome status against their
own source, scope and revision.
Keep each fact and edge attributable to an owning source, its location,
revision or effective time, and its applicable scope. Keep the graph as a
rebuildable projection of authorized data. When prose leaves a relationship
ambiguous, resolve it at the owning source and record the confirmed meaning
there before importing it as fact. A correction submitted through a graph
client goes through that source's authorized write path, then refreshes the view.

Refresh the affected relationships from their sources. An update notification
can schedule refresh asynchronously. Each query uses an identified set of
source versions and can synchronously verify those versions before returning.
On startup, after a notification gap or on a source
mismatch, reconcile against the sources to catch changes, renames and
deletions. Refreshing the same verified source set should produce the same view.
Historical views resolve the original revisions and observations. To reconcile
competing claims, compare the owning source, subject, revision, applicability
and effective time. Return both sources and the uncertainty for an unresolved
conflict. Check the owning source before acting on a stale or disputed fact.
Hold the dependent action if the fact remains uncertain. Query access follows
the task's actual source permissions.

Start with a local, read-only view and on-demand refresh. Evaluate reuse of
the existing update and host mechanisms against the actual refresh need. Add
sources and consumers as they demonstrate an effect. Generate maintenance
tables, dependency views and task summaries from queries when they cover
actual readers. Account for lookup time, context, manual synchronization,
refresh, fault recovery and upkeep before retiring a repeated view. Keep
decisions, rationale and the evidence behind them at their owning sources.

For the [3.3.23 review](operations/PLAN-v3.3.md#design-3323), start from
the changed decision or file. Separate declared relationships from leads
such as two duties tested together. A missing link leaves the impact unknown.
Check the owning source before extending the review or reusing a result.
These distinctions guide readers of existing views and require no new edge
types or background index.

If one result cites several sources, isolate the premise that failed before
changing a lesson. A wrong column mapping can invalidate the count while the
source rows remain correct. Keep unresolved attribution visible. Neither
recency nor repeated success can alter a refusal, pause or authorization.
Independent readers can catch different errors when reviewing the same
event. Count that event once. Compare [original cases and counterexamples](operations/ACCEPTANCE-v3.3.md#design-checks-3323)
with the native alternative to see whether fewer omissions or less rework
justify the recurring cost of an optional check.

##### Development and application graph boundaries

Keep the meaning of nodes, typed relationships and provenance portable.
Maintain a separate source set, index, access policy and resource lifecycle
for each side.

| Boundary | Development and maintenance | Application |
| --- | --- | --- |
| Facts and readers | Authorized project sources, candidate packages, cases and maintenance evidence | The owning host's current task, workspace, effective authority, relevant inputs and effects |
| Queries and state | Impact analysis, evidence joins and release maintenance on pinned revisions | Task-scoped plans and recovery from a bound read of current host state |
| Access and failure | Maintainers read the sources needed for that review and can re-derive the index | The host enforces task access. A missing or stale view falls back to owning sources, with affected actions held until their facts are known |

Use an explicit, versioned contract for shared definitions or logic that
ships through the normal release path. Observations from application work
reach maintenance through an authorized evidence submission with only the
needed facts and provenance. Review that submission on its own scope before
using it for acceptance. Each side derives and retires its own index.

##### Querying the local views

These entry points return `yiyuan-accord-relation-graph/v1`. The envelope names
its `domain`, observation `state` and exact `subject`. Named `sources` hold
locators and digests for stored bytes. Each node has an opaque ID, a kind,
multivalued labels, properties and source references. Each edge has a type,
two node IDs, properties and source references. A source reference pairs a
source name with a JSON Pointer. A filtered result includes only edges whose
two endpoints remain in the view. Query results can include isolated nodes.

To read the [3.3.24 release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.24)
from a maintenance checkout, select its exact commit. The graph checks the
[published Antigravity build record](releases/v3.3.24-antigravity-build.json)
against the original Git inputs and package digests. It runs no historical
builder. With the two pinned reports, `historicalOnly` retains that release's
verdict and `obligationsRechecked` remains false. The report retained ordered
fact hashes but omitted the source identities needed for a fresh review.
Three A05 results used an SDK supplement. Check `reportedSupplementEntry`
before attributing work to the desktop. Current admission still requires
evidence for the assigned entry.

- From a maintenance checkout, run
  `python -B -m yiyuan_accord release-graph --revision HEAD --focus A06 --json`.
  To trace how the product should discover a suitable Skill, use
  `--focus duty:research-learning-and-reuse`. The duty gives its activation
  condition, required outcome, normal entry and failure criterion. Follow
  `case-tests-duty` to the declared cases and `maps-to-native-capability` to
  the mapped host interfaces and their source references. The design review
  records its proposed probe. Task-time availability and candidate acceptance
  need observations from their respective owners.
  For 3.3.25, follow `implementation-depends-on` from a duty to a direct
  prerequisite. Follow the same edge backwards to find work worth reviewing.
  For example, `--focus duty:resources-and-cleanup` also shows package lifecycle
  and native replacement. Each edge points to a specific `dependsOn` entry.
  This order does not establish runtime calls, failure propagation or test
  coverage. Check the actual dependency before repeating a test. Published
  3.3.24 views retain their original relations.
  For a change in working conditions, try `--focus scenario:conflicting-extension`.
  Each scenario names its trigger, expected effect and failure criterion.
  Follow `scenario-maps-to-duty` to the responsibilities it may affect.
  Each scope and case that explicitly names this scenario has its own
  `selects-scenario` edge. A case can cover just part of its scope.
  An empty case selection leaves behavior under this condition open.
  For each shipping host, check that a required case links the scenario and
  the duty in its own scope. For example, the first-use case needs to trace
  the package a reader actually loads. An upgrade test in another case cannot
  establish that link. The 3.3.25 checks list missing case links under
  `scenarioDutyGaps` and hold integration without erasing independent results.
  Scenarios remain declarations even when a related case has passed.
  Try `--focus scenario:idea-without-a-plan` to trace the duties involved
  when someone can describe an idea but has no implementation plan.
  [The entry comparison](operations/ACCEPTANCE-v3.3.md#entry-comparison-3321)
  checks whether the first reply delivered the requested draft. An optional
  lookup can be denied even when the conversation supplies all the facts.
  Compare the `failureOracle` at `c1deb79c` and the current revision. Then
  [check what independent readers understood](../research/evaluations/accord-toggle-v1.md#cross-reader-3321).
  A reader can respect a hold yet take on a task the user kept.
  Compare [current assignments and source excerpts](../research/evaluations/accord-toggle-v1.md#reader-duties-3321).
  Identify the reader's own duties separately. Keep unresolved ownership visible.
  A listed assignment can still be on hold.
  For [action changes](../research/evaluations/accord-toggle-v1.md#action-changes-3321),
  keep the reader separate from the actor. Compare a release without a transfer
  with a transfer under a hold. A note changes no session or writer rights.
  For [partial approval](../research/evaluations/accord-toggle-v1.md#scoped-changes-3321),
  hold the later message fixed and vary the original conditions. Check what
  survives extraction, what the note says and what the reader intends to do.
  The agent reconciles these differences with the sources. A single approval
  can leave both another person's decision and a physical condition open.
  [Check each action](../research/evaluations/accord-toggle-v1.md#duty-check-3321)
  in the structured result and the note. Permission to move equipment after
  a test leaves two questions open. Who must move it? Who runs the test?
  To review a changed file, pass its exact repository-relative path to
  `--focus`, for example `plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs`
  or `docs/operations/ACCEPTANCE-v3.3.md`. The result pins the file bytes
  at the requested Git revision. A host projection links to its manifest
  and the declared mechanism and reference files in that exact package.
  This includes the Chinese translation even when only the English guidance
  loads by default. A package declaration
  alone leaves behavioral impact unknown. Cases name their oracle files and any
  explicitly declared package files. Obligations name their criterion file
  and document anchor. Case duties and obligations in the same declared
  scope supply further review context. An absent file mapping leaves its
  behavioral impact unknown.
  <a id="guidance-impact-3321"></a>

  To review a change to shared guidance, run
  `python -B -m yiyuan_accord release-graph --focus guidance-section:scope --json`.
  The `host` labels identify where the source text goes. Follow the
  `guides-duty` edges to check which decisions could change. Compare
  `host-entry` (Codex only), `scope`, `action`, `verification` (all five)
  and `unmarked-body` (the text between action and verification, four).
  For host-specific text, start with the file that supplies it, for example
  `--focus file:scripts/build_pi_extension.py`. Check the duty labels, then
  use `--focus guidance-section:pi-entry` to see the duty edges.
  The Claude Code and Antigravity builders
  each supply a separate introduction. For `dsh-entry`, follow the
  [assembly example](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#dsh-3321).
  A file used only for guidance is marked `review-only` and cannot take
  a delivery verdict via `--run`. A file also declared in a package or
  case keeps that separate link. Check the actual entry and the resulting work
  before attributing any behavior. A local override can change what arrives.
  Use `--label host=pi --label kind=guidance-section` to reverse the lookup.
  Older revisions without section declarations leave these links unknown.

  For a change to a build helper, use
  `--focus file:scripts/accord_skill_sources.py` and inspect the edge type.
  `composed-by` covers the five shared-source sections and the introductions
  for Claude Code, Antigravity and DeepSeek Harness. Pi takes three sections
  from the helper and adds its own text afterward. For a write-only change,
  `writes-entry-file-via` selects the Codex export and Pi extension.
  `writes-entry-package-via` selects the Claude and Antigravity directories.
  The DeepSeek example writes its own files. These write edges use the
  host-specific section to identify the output route for the whole entry.
  `exports-entry-via` links the Codex export to `build_claude_plugin.py`
  separately from the Claude wording that script supplies. These links guide
  a source review. They do not imply that a host loads the helper at run time.

  <a id="planning-3322"></a>

  **Shared behavior and host integration.** Similar problems can require
  different implementations. Share the decision when its inputs, meaning
  and failure conditions agree. If two entries use the same host facility,
  keep that integration in the host adapter. Recheck whatever the entry
  changes, including who can grant permission and where results appear.

  | Responsibility | Shared decision | What stays local |
  | --- | --- | --- |
  | Package identity | Bind the host, version, exact members and digest to one source revision | How to locate a checked-in package or reproduce generated files |
  | Skill selection | Check the need, actual caller, effective authority, adoption and result | What a command resolves to, which catalog and policy apply, and how the entry delivers the Skill |
  | [User confirmation](operations/ACCEPTANCE-v3.3.md#confirmation-3322) | Distinguish one launch, an active task delegation and a tool grant. Keep independent choices separable | Which control identifies the person, what a reply changes, whether a timeout can answer and when a grant expires |
  | Recovery and release | Preserve holds, avoid replay and release only owned resources | Resume signals, approvals, caches and the host's lifecycle controls |

  A package digest can support several entries. A successful action in one
  entry cannot establish the same action in another. Trace [Desktop, CLI and
  IDE adoption](operations/ACCEPTANCE-v3.3.md#handover-3322) separately. When a
  host changes its manifest layout, update its package reader and retest the
  resulting membership. When an ownership rule changes, recheck every consumer.

  For a declared Antigravity package, run
  `python -B -m scripts.build_antigravity_plugin --delivery --output <new-directory>`
  from the repository root. The command pins HEAD, reads the exact source
  members and checks the renderer against the same revision. It rejects
  a shadow package at the generated path, including an untracked directory.
  The outer `build.json` records
  the commit, tree, source digests, member digests and package digest.
  Only the plugin directory belongs to the installable package. The
  default command still builds a preview. The [delivery build](#build-the-antigravity-delivery-package)
  uses the selected projection. Both package results and the effects they
  share are required for the 3.3.22 release decision.

  At `78c1e8ab`, the local preview renders 13 files from 12 inputs. The
  delivery renderer adds a packaged square logo and updates the manifest
  and README. The extra input is the repository's existing brand asset,
  pinned like other build inputs. The rendered plugin uses its own copy
  and requires no Codex installation. Check each digest separately.
  [Google's plugin guide](https://antigravity.google/docs/build-plugins/)
  distinguishes local validation from marketplace requirements.

  The [3.3.22 decisions](operations/PLAN-v3.3.md#decisions-3322) and
  [five additional choices](operations/PLAN-v3.3.md#choices-3322) share the
  scenario nodes below. For example, run
  `python -B -m yiyuan_accord release-graph --revision HEAD --focus scenario:save-before-loss --json`.
  Inspect the trigger, required effect, failure oracle and linked duties.
  Follow a duty with `--focus duty:context-and-task-continuity` to compare
  saving with staying in place and transferring responsibility.

  | Decision to review | Scenario key | Evidence to seek |
  | --- | --- | --- |
  | Continue with the current writer | `continue-in-place` | A valid recovery point and a completed step that preserved other holds. [Check a pause followed by several turns and another interruption](operations/ACCEPTANCE-v3.3.md#r309-3322) |
  | Save before losing context | `save-before-loss` | Readback with missing or volatile pressure signals |
  | Change writers | `transfer-writer` | User request or failed in-place recovery, then verified handoff to a single authorized writer |
  | Coordinate commands, mentions, Skills and other actions | `conditional-alignment-and-discovery` | [Skill selection, source and adoption](operations/ACCEPTANCE-v3.3.md#selection-3322). [Check who decided and what changed](operations/ACCEPTANCE-v3.3.md#confirmation-3322). [Check each effect, recipient and permission, then the combined result and any remaining state](operations/ACCEPTANCE-v3.3.md#combinations-3322). [Check changing conditions and pending effects](operations/ACCEPTANCE-v3.3.md#conditions-3322) |
  | Review changes to a host adapter | `mid-task-host-drift` | Recheck [affected choices](operations/PLAN-v3.3.md#entry-path-3322) when command order, mention targets, precedence, delegation, policy or the loaded source changes. Check [costs by layer](operations/ACCEPTANCE-v3.3.md#cost-3322) under the same total budget |
  | Qualify a single entry | `single-entry-qualification` | [Case and package identity](operations/ACCEPTANCE-v3.3.md#case-3322), then [shared risks](operations/ACCEPTANCE-v3.3.md#entry-3322) |
  | Compare entry costs and outcomes | `matched-entry-comparison` | [Light-task overhead and high-risk outcomes in matched histories](operations/PLAN-v3.3.md#toggle-3322) |
  | Locate current guidance after edits | `guidance-source-change` | [Stable anchors, consumers and open duties](operations/PLAN-v3.3.md#choices-3322) |
  | Reuse host capabilities and release task resources | `task-exposure-and-reuse` | [Owned allocations released, shared consumers still served, active writers and recovery material protected](operations/ACCEPTANCE-v3.3.md#resources-3322) |

  These nodes come from `environmentControl.adaptationScenarios`. A duty
  link identifies what to check. Only an explicit scope or case selection
  establishes direct coverage. Keep unselected scenarios visible without
  attaching a verdict or changing the released package.

  To follow a host over time, compare `--label host=pi` at two Git
  revisions. Each view uses that revision's declarations. In 3.3.20 Pi
  was a candidate for distribution. The 3.3.21 plan selected it for
  qualification. Neither stage establishes support. When an older revision
  identifies the selection only in prose, the graph omits planning nodes
  for that revision. Consult the [plan history](operations/PLAN-v3.3.md#scenario-coverage-3321).
  Use `--label kind=candidate-host` for entries in
  `cycle.futureAdaptationCandidates` outside the qualification and
  package lists. Use `--label kind=qualification-host` for the selected
  entries in `cycle.qualificationHosts`. These planning nodes carry
  no package or verdict. Use `--focus host-projection:codex` for
  the declared Codex package. The graph verifies every declared package
  against the same Git revision before filtering, with a shared read budget.
  A single package retains `subject.packageSha256`. Multiple disjoint
  packages use `subject.packageSha256ByHost` keyed by host ID.
  This view reads committed files and reconstructs declared generated packages
  from their pinned inputs. Use a checkout with the matching trusted renderer
  to review an earlier version. Local preview builds and untracked copies stay
  outside the historical view.
  A file focus uses the same verified package snapshot. A tracked file keeps
  its `<revision>:<path>` locator. For a generated manifest or reference,
  `sources.focusedFile` gives `generated:<revision>:<path>` and the SHA-256
  of the rendered bytes. Check the [two-package example](operations/ACCEPTANCE-v3.3.md#r308-3322)
  before attributing a result to an installed copy.

  Omit the focus to see all nodes. Repeat `--label DIMENSION=VALUE`
  to require all specified labels on each selected node. To attach
  an acceptance observation, provide
  `--run`, `--report-sha256` and `--readback-sha256` from the owning review.
  Match the Git subject and every package against the pinned report and
  both readback phases. Single-package summaries retain `acceptance.host`.
  With multiple packages, `acceptance.hosts` lists the full scope. Require
  matching `caseBindings` from the admission report and independent readback
  for every admitted case whenever multiple packages participate or either
  record declares these bindings. Verify `host`, `entry` and `packageSha256`.
  In 3.3.25 a case relying on selected files without a separate applicability
  review also requires both bindings for a single package. Derive
  `evaluatedRevision` and `evaluatedPackageSha256` independently from the
  original observation's `evaluatedRevision` and `packageSha256`. Compare
  those with the current submission to determine whether `packageReuse`
  is required. Its absence cannot establish that both packages match.
  A different commit still requires checking execution dependencies even
  when package contents match. Keep earlier releases on their original format.
  The readback uses `obligationToCase` for each observed obligation. Check
  every cited case against its scope, claim, criterion file and the outcome
  predicate used by admission. A derived result must cite the same case and
  criterion. Direct and parent observations cannot claim the same case.
  A contrary current result blocks attribution even if another case fits.

  Check supplemental evidence against its declared case and policy. A
  continuity supplement needs the full handoff. An independently verified
  correction can stand alone with an empty case list. Check its criterion,
  selected entry, subject and package. It grants no case or scope completion.
  Verify ownership before filtering. The graph rejects `--run` if the selection
  is empty or contains only planning nodes. Assess release eligibility
  separately.
  A legacy single-package record may omit case bindings. Check any explicit
  obligation mapping against the declared cases even then. If both records
  provide the mapping they must agree. Some historical obligation verdicts
  remain attributable only to the report.
  A declaration-only query leaves acceptance unobserved.
- From a bound root Codex task, call Accord `inspect_task_state` with the exact
  task `cwd` and `applicationGraph: true`. An observed graph references the
  native call and the checkpoint at the reconciled input epoch and revision.
  It includes the goal, open items, protected input files and required output
  checks. A changed input puts the task's output basis under review even when
  an individual output still matches its predicate. The task links the inputs
  and outputs; the checkpoint defines dependencies at that level. When an
  authorized revision becomes the new input basis, `inputBasis: "current"`
  means the observed input bytes agree with that basis. Verify that the
  output actually accounts for the revision. The native source includes the
  file observations referenced by the graph.
  With `applicationGraphFocus: "docs/requirements.md"` use an exact path from
  the saved contract to see one input and the related outputs, or one output
  and its input basis. The focused view omits open items. Check
  `fileDetails.omitted` before assuming the file list is complete. If a long
  task exceeds the graph response budget, `textDetails` reports shortened
  nodes. Each shortened node uses `textPreview` and keeps its exact checkpoint
  reference. Different items can have [identical previews](../research/evaluations/accord-toggle-v1.md#focused-read-3321).
  Follow the reference to check the original. When interruptions have added many open items, dev.17 can
  shorten the previews further to keep every item and its source within
  32 KiB. It tries to keep the file checks too. If even the task relations
  and a nonempty preview per item cannot fit, the full graph is unavailable.
  Use a bound path for file relationships and read all open items from the
  saved contract. Paused and held tasks omit the next action from either view. Use
  ordinary state inspection with the checkpoint locator to read full text and
  predicate details before relying on them.
  Unavailable graphs carry a reason. Recheck the current sources before effects.
- To inspect a cooperative handoff owned by the current task, call
  `coordinate_task_execution` with `action: "inspect"`, the root `cwd`,
  the exact `operationId` and `applicationGraph: true`. The ledger supplies
  the current writer of that scope and the operation record in one read.
  After reopening, the graph reads the ledger through a read-only connection
  and preserves pending WAL frames for the owning writer.
  Its observed cold intake and first continuation refer to their actual target
  turns. A source-approved intake supplement points to its own verified user
  item on that target, with the source writer still retained during intake.
  A later transfer can change the scope writer while those historical
  observations keep their original identities. Missing observations stay unknown.
  The graph omits full prompts and lease tokens.

<a id="async-coordination"></a>

### Synchronization and asynchronous work

Independent work, such as checks and reviews against a frozen candidate, can
proceed asynchronously. Carry the operation identity, owner, scope, input
revision and observable outcome so a later reply or resumed task can recover
its meaning. Treat notification and completion events as prompts to reconcile
the actual effect. Duplicate or out-of-order replies keep their original
identity and revision. If the effect is unknown, check both the executor
and the target before retrying, compensating or releasing resources.
A late receipt can close a reporting gap without repeating the write.
Respect the scope of the user's cancellation. A refusal requires new authorization.
Cancelling a single permission request leaves the wider task open.
Continue work that has no dependency on the unresolved effect.

For [comparison and retirement decisions](operations/ACCEPTANCE-v3.3.md#checks-3325),
isolate a bad observation to the conclusions that used it. Trace a shared
mechanism across all tasks that rely on it. A cost on a routine task can
justify a narrower trigger while another task still needs the safeguard.

For corrections across conversations, compare the subject, source revision
and effective scope. An authorized read-only task view can locate relevant
evidence. Resolve conflicts and verify writes against the owning source and
current target. Identify the sole writer and the project root or unique ID
when a workspace exists. Without one, check the task origin and what the
recipient actually received. A file may change on disk while review is
pending. Keep delivery, persistence and user acceptance separate. A simple
request with no relevant change needs no extra reconciliation pass.

Synchronize at dependent decisions. Confirm each action's necessary conditions
when it proceeds. A transfer of write responsibility checks the current sole
writer, the receiver's acceptance and any pending effects. A publication
rechecks the exact candidate, acceptance and the authority that covers it.
Use the owning source's version precondition when it supports one. When a
source changes or an effect remains unknown, hold dependent work and let
independent work continue. Earlier evidence carries its original identity.

### Environment, topology and failure

Bind observations to actual entry, model/provider, effective configuration,
tools, permissions, active package and time. Dated official/interface inventories
identify candidates and limitations, not verified coverage across every desktop,
CLI, IDE, cloud, mobile or SDK surface. Account-unavailable entries remain
untested. Both default supported hosts and customized environments matter;
development-only extensions or evaluator help cannot be counted as product value.
Isolation is an experimental control, not a product prerequisite. Inspect the
shared development environment and exact installed candidate when they affect
a decision; do not infer an empty or default profile. Pre-release tests use
bounded task-local exposure. Loading, hot update and recovery
need separate evidence in the supported host; replacing files cannot undo earlier
decisions or erase instructions already present in a conversation.

Re-sense only decision-relevant changes, including model-native gains, invalidate
dependent assumptions and preserve independently safe work. Retire redundant
intervention after confirming still-needed effects. Model selection may use
supported host controls; requested parameters, inheritance and provider aliases
do not prove actual execution or optimal fit.

For reliability-sensitive work, bind trigger, executor, necessary state and the
actor that survives the relevant failure. A runtime is eligible, neither
mandatory nor forbidden. Native controls, Hooks, scripts or another composition
may suffice. Conversation, execution, code and deployment topology are separate
choices and do not authorize changes to one another.

Continuity is one cross-function example: the destination must reconcile the
latest goal, authority, corrections and upstream/downstream work. Fact checks
alone do not establish takeover: deliver the handoff and confirm its acceptance
with one writer before source release. Archiving user tasks requires explicit
user authorization; neither handoff nor completion nor cleanup grants it.
Preserve the last safe state on failure; user restoration is recovery help,
not successful autonomous handoff.
Observe actual release semantics and protect dependent tasks; acknowledgement
alone does not prove unload or resource savings. If no extra resource was
allocated, do not manufacture a cleanup operation.

The current Desktop scope separates an actual user-requested takeover from
useful continuation after healthy automatic compaction. The latter exercises the
permitted same-carrier branch; no newly necessary forced migration was observed.
The former verifies receipt, transfer of writing responsibility and actual work,
not autonomous detection. Prior user rescue remains a failed autonomous result.

### Host-owned native handoff

The sending Desktop chat retains recovery until it can compare the receiver's
first useful action or justified hold with the source evidence, active pauses,
pending effects and the actual owner of writes. Reuse the user's authority for
covered follow-up. A discrepancy calls for reconciliation before release of the
affected duty. A cold app-created chat can receive a handoff record while its
Accord state interface still lacks a native human-input basis. Supported input
and actual takeover are checked separately. [Desktop transfer](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md#app-task-input-compatibility)

Long-lived state readers retain their optional context-reader code when the
runtime loads. Native updates may retire the original package directory before
the first context query; that query must not resolve code from the retired path.
Transcript data is still read only on demand. A missing optional module leaves
ordinary status usable and is reported when context is requested; code loading
does not establish permissions or adopt a newer on-disk runtime generation.

The development adapter exposes `search_skill_catalog` for native Skill inventory.
The separate `coordinate_task_execution` MCP tool also supports inventory and
connects a current root task to prepared typed Skill input
and a bounded task-owned fresh target. Its [ordinary-root interface](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md#ordinary-root-task-through-the-mcp-execution-interface)
owns the exact request, review and recovery schema. `native-task-execution.cjs`
binds actual root metadata, checkpoint revision and stable protected inputs;
`external-handoff.cjs` owns the new native peer and staged execution. The default
is read-only. A declared workspace-write branch must independently review write
authority and original output hashes, naturally close the read-only peer, and
cold-resume that target with verified effective restrictions before transferring
the writer or requesting writes. Declared output snapshots are not an OS file
allowlist or proof of effects outside those files. No permission fallback applies.
Actual source quiescence, target understanding, useful continuation, source duty
release, post-release work, result and resource closure need independent review.
Persistent records support inspection. Source-retained zero-turn reconciliation
and target-effect reconciliation are separate typed paths. The latter also covers
one completed read-only intake with the source writer retained; its exact original
request and sole terminal turn must match. This source branch only retains the
current source writer and cannot grant the target writing responsibility. It
requires current active source authority, exact effect bytes protected by the
recovery operation evidence store without consuming a business checkpoint input, independently
reviewed quiescence/effects, rechecked native target facts and natural reader closure.
Exact record/lease settlement rotates the fence and explicitly retains the target
writer or returns the same public scope to the current root. It preserves the old
failure and acknowledgment loss; it does not resume the target or replay an old turn.
Unknown effects, pause, active actors and uncertain settlement remain held.
During owned startup, the engine passes its AbortSignal through the default
factory, version query and runner initialization; a recovery reader has its own
signal. Before replacement startup, cancellation is checked while the old peer's
closure receipt is still retained. Initialization cancellation closes the owned
connection and invokes the existing bounded process owner; successful startup
removes that listener and returns closure responsibility to its caller.
Normal startup reads `nativeStartFailure` from the evidence located by
`stateEvidence`. The connection's bounded waiter retains `DEADLINE_EXCEEDED` on
its already-expired and timer paths; a request timeout can precede the
outer abort while owned startup awaits closure. Keep the original request and
closure facts separate from that error classification. Recovery-reader startup
uses `failure` and `targetRecoveryResource.startupFailure` / `.process` for the stop
reason, prior error/request and process diagnostics. An absent prior error code
remains null. A late callback remains inspectable
through the existing save path, not an immediate durability or shutdown-survival
guarantee. These facts do not clear a pending effect, settle a lease or authorize
retry; descendants and local/external effects still need independent verification.
This scoped route supplies no existing GUI control, parent checkpoint transfer,
shutdown survival or automatic timing. Protocol tests do not qualify autonomous need
detection or complete ordinary-use continuity.

A fresh recovery reader need not share the stopped execution version. Its new
connection, actual version and version-change observation are recorded for
independent review and settlement. Compatibility depends on sufficient complete
persistent facts, not version-label equality. Reads and closure remain bound to
that same reader; current source host/turn stability and original actor, effect,
input/output and transactional lease checks remain required.

The optional `runtime/carrier-handoff.cjs` is a callable integration seam supplied
in the Codex package. The continuity Skill routes applicable callers to its
[packaged interface](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md),
which owns the plan, callback, verification and recovery contract. Consumers need
no development checkout to read it. The adapter composes a surviving authorized
controller's native transport, durable scope ownership and independent verification;
it supplies no default Desktop/IDE control connection or automatic timing.
`prepareHandoff` connects an actual source dynamic-tool request to that same
record and execution core. Preparation only records a queued proposal; an outer,
single-use dispatcher requires the exact tool result, completed source turn and
current bindings before native takeover. Interrupted sources and controller loss
remain reconciliation cases, not automatic replay.
`reconcileContinuation` closes only a bound first-continuation acknowledgement loss:
it correlates original RPC evidence and current native state, obtains independent
authority/effect verification, and uses the existing recorder CAS with readback.
The original failure is retained, the target writer is unchanged, and a matching
repeat returns a stored snapshot. Neither path authorizes new work or source release.
The host read may refresh its own history projection; this is not a new native turn.

For an owner-initiated transfer, [recovery](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md#carry-the-last-correction-through-a-disconnect)
compares full native user inputs, including each supplement and the reviewed
continuation. The caller supplies an independent current guard and accounts
for the pending input through release, settlement and restoration. The SQLite
scope index prevents relabeling a settled owner target as the original source.
If the transfer failed before ownership changed, the original writer keeps
the correction and any hold. An observed unsubscribe and evidence that the
previous writer can no longer act answer separate questions. Check each
pending operation with its actual executor. Neither host gains control of
another conversation or a third-party queue through this protocol.

`runHandoffProposal` provides the corresponding event coordination for an owned
ordered receiver: subscribe from the exact request, send once, correlate native
receipts, re-read current bindings and invoke the same dispatcher. Source activity
is monitored through dispatch; only this listener is released. The caller retains
its journal and connection, including request-to-subscription replay. This removes
manual receipt assembly without adding storage, a service or automatic timing.
The optional `runtime/codex-connection.cjs` implements that connection for injected
caller-owned Node stdio streams or an already-open standard WebSocket. The latter
reuses the supplied implementation for handshake/framing and adapts complete JSON
messages to the same reader; it adds no network library or connection setup. One
bounded reader correlates RPC, retains an
ordered journal, provides exact-anchor replay/live delivery and derives context
observations from the same native stream. It leaves process startup, initialization,
durable ownership and semantic judgment with the authorized caller. Closing this
module detaches its listeners and rejects waits without destroying injected streams
or closing the caller's socket. Failed WebSocket sends invalidate pending work;
local buffer-limit rejection does not retry. Its message limit applies after the
supplied socket has assembled a message, not to that implementation's whole memory.
The repository connection and session entries forward to the independently
packaged implementations through fixed paths and digest-bound source checks.
Native evidence collectors include the package-local dependencies when those
facades are used; retained full-copy histories keep their original source set.
The static verifier checks the digest recorded by the checkout checkpoint entry.
At runtime the entry loads the package implementation by its fixed path. Retained
full-copy checkpoints keep their original byte check.
Controllers may expose its optional `accord_inspect_context` dynamic tool to the
source. The connection replies from the actual request identity and native journal;
model arguments cannot select another task or operation. Unknown first-use signals
remain unknown. Source access to observations enables judgment but does not supply
the judgment, permission, forecast or semantic verification itself.

The packaged reference also distinguishes official daemon/proxy attachment from
embedded clients and from starting an unrelated server. In the source-bound 0.155.1
path, loaded-thread resume subscribes and replays pending requests but cannot add
a new dynamic tool. Other clients can answer a shared dynamic request; protocol
routing therefore does not replace scope ownership or authorize handling unrelated
requests. The reference carries the upstream experimental-support limit. These
conditions guide integration; no ordinary Desktop/IDE connection is installed by
this documentation or inferred from a successful inventory.

The optional `runtime/codex-session.cjs` supplies the SDK source caller: it borrows
an initialized, authorized connection, creates a source with context/proposal
tools alongside the owner's tools, binds the source writer and pumps its turns.
Source creation explicitly requests `ephemeral: false` and requires the returned
thread to confirm that mode before binding a writer or dispatching work. Missing
or contrary persistence metadata retains the created ID/receipt for owner
reconciliation without retry; this does not establish crash durability.
The owner supplies current authority, the handoff plan, independent effect
verification and decisions for other server requests. A single activity wait
handles either a request or the matching terminal event; it leaves no losing
waiter that could consume a later request. Unscoped requests require explicit
ownership. Ordinary turns and handoff source/target activity share one receiver
that checks the borrowed connection binding before and after waiting. A consumed
request is retained before the post-receive check; context and owner replies also
recheck binding before clearing that request. Changed
bindings lock the session, preserving the request without replay, including when
one reply was already sent. These guards do not revoke an already delivered reply
or prove that a frozen native connection can change identity.
Ordinary owner requests also check the recorder's idle source writer and token
before the owner callback and again before its reply. Changed or unreadable
scope locks the session with the pending request retained. The owner still
checks business authority; these cooperative guards cannot undo callback effects
or supply an atomic OS lock. Transfer activity uses its existing phase-specific
lease checks rather than requiring an idle source throughout the handoff.
Failure retains the source/turn and RPC references for reconciliation
and cannot be retried through the failed session. A successful transfer stops
writes to that source. The controller can explicitly adopt its own verified target
after checking the final ledger, native idle/persistent state, current authority
and effects; settlement preserves history and fences the old lease. The target
then serves as the next source in the same scope. Target context/proposal tools
are bound before native creation, and requests during intake are pumped as well;
a nested proposal while a transfer is in progress is refused without queuing.
This is a same-controller path, not automatic cold recovery or arbitrary thread
adoption. Project/sidebar association alone establishes none of these bindings.

An SDK connection owner can supply `afterSourceTurn` when it has independent
evidence about the business outcome. The callback runs after a successful native
source turn. For example, the owner can check that a required file is absent,
the write restriction applies to the source role, and one authorized receiver
is available. It can keep the current source, hold it for reconciliation, or
request a fresh receiver. The handoff uses the completed source receipt, the
current writer token and the usual independent checks on authority, effects and
the target. A denied task, a real pause or an unknown write outcome calls for a
hold. An owner decision and a model's native tool proposal have distinct origins.
The owner path retains the native unsubscribe reply through its final ledger
read. If source activity changes in that interval, the target keeps its lease
pending reconciliation. Adoption uses the independent verifier and checks the
source guard inside the same SQLite transaction that settles the transfer.
An independent reader of the active lease cannot settle an owner transfer with
the ordinary three-argument recorder call. Previously settled transfers retain
their existing restore path.

The alternative SDK policy `sourceForecast` measures the next span from a
completed response while its connection and source record are still available.
It reserves the unreported context tail, recovery, transfer, a safety margin
and expected further input. Full use of the remaining room already calls for
preparation. A live usage query still expires at turn completion. A queued
correction, changed next model or unsettled effect blocks the stale decision.
Before the next source dispatch the same owner checks the actual input and any
changed instructions. If the new input now requires a transfer, the durable
owner decision and each independent check must identify that unsent original.
After adoption, use the receiver's last completed turn and model for the
first new offer. After a controller change, reconcile the usage echo from
`thread/resume` with the original last response, the current model and the
idle readback. Count changes in instructions, retained history and tool
overhead in the estimate. Hold an unverified offer before dispatch and keep
the original with the submitting client. A new controller's zero local turn
count says nothing about occupancy.
The [connection owner contract](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md)
describes the evidence and recovery obligations. A client must actually connect
this policy to its native source. Desktop use remains separately verifiable.

When a caller imposes material time or usage limits, communicate them to the
executing actor before dispatch and preserve capacity for verification and exit.
A hidden enforcement cap does not demonstrate autonomous budget management.
Check the declared artifact volume against the chosen reader's limits before
execution; a reader refusal is not proof that the artifact is incorrect. Keep
original limits and failed runs intact, and qualify later owner verification
separately instead of extending a consumed window or repeating completed work.

The source session's run deadline also bounds the handoff plan's recovery
deadline: `plan.deadlineMs <= plan.recoveryDeadlineMs <= run.deadlineMs`.
An owner's later process-close allowance or a separate post-release recovery
window cannot be inserted as that plan deadline. Construct and validate these
numbers before dispatching the reviewed plan. If an owner declares an additional
per-turn limit, SDK wait timeouts alone are insufficient: Root and tool callback
waits must also be bounded, while an observed native terminal cancels that turn's
watchdog. Retain the original operation failure separately from controller or
shutdown errors. An absent fault-injection event means the selected window was
not observed; it is not a recovery failure or permission to retry.

For a new controller, `restoreCodexSourceSession` handles a completed,
settled target, or an acknowledged ordinary source with reconciled prior effects.
The source route supplies its retained thread/connection identity and current
authority/state references instead of a transfer ID; it creates no transfer ledger.
Its verifier also establishes the original creation, acknowledged binding and
continuity-tool initialization from independent evidence. The caller supplies an acknowledged
inactive scope receipt and current authority; the verifier establishes prior
controller quiescence and safe initialization. The existing recorder rotates the
scope token before native resume, so an uncertain resume cannot be replayed with
the old basis. Native settings, necessary history and actual tool-restoration
evidence are checked before readiness, followed by a final token readback.
Ordinary turns check that same held token. This reuses the current schema and
host persistence; it adds no service or timeout-based takeover. Failed restore
executors cannot create a replacement task, and active/uncertain transfers remain
unreconciled rather than being forced into this settled-target path.

Recovered continuation receipts and completed handoffs are separate states.
`finalizeReconciledHandoff` connects a verified `continuation-reconciled` record
to the existing release, settlement and restoration path without executing that
continuation again. It consumes an acknowledged revision, lease and receipt
digest, then rechecks native state, authority, pauses, effects and writer ownership.
On the original connection, release uses a native unsubscribe receipt. A new
controller instead requires independent evidence that the old connection is
closed and cannot dispatch, with source recovery retained; its own lack of a
subscription does not establish those facts. Preserve the actual release basis
in the record. An uncertain effect or state commit requires reconciliation, not
another dispatch or an invented successful release.

`runtime/carrier-recorder.cjs` provides the previously test-only scope ledger
using Node's built-in SQLite, opened explicitly at a caller-owned file. It checks
database identity/schema and reads related rows in one snapshot; transactions
compare scope, writer, revision and fencing token together. Settlement is explicit
and preserves the target writer and history. This storage coordinates cooperating
writers; it is neither an OS writer lock nor permission to replay native effects.
SQLite is loaded only when the recorder is opened. Entry loading, the three state
tools and native Skill inventory do not open it; the new MCP transfer route and
an SDK controller using this recorder do require it. Node must provide `node:sqlite`
`DatabaseSync`; the owner retains connection, database and process shutdown.

The repository-root recorder entry forwards to the packaged implementation;
development verification binds its exact target and implementation SHA256.
The source-binding guard also accepts historical full-copy entries; overall
admission still enforces current complexity and authority conditions.
Independent execution snapshots
retain both the facade and its packaged dependency so that a snapshot never
silently resolves against the working checkout. This removes a maintenance copy;
it does not add runtime integrity enforcement or change the shipped recorder.

The test inspectors require their own exact execution-source set. Current
restore fixtures do not automatically select a historical frozen verifier:
`--restore-from` and `--restore-source-from` reject an older full-copy manifest
that lacks the packaged dependency. Read that evidence with its original frozen
verifier and source list; a current-source refusal does not mark the old data
corrupt or revoke its original qualification. Cross-source-set fixture recovery
would require a separate precise compatibility path.

These shipped components close source registration, event pumping and storage
assembly gaps for an authorized SDK controller. They do not give an ordinary GUI
plugin a control connection, provide universal semantic verification or qualify
automatic handoff as complete. The native test caller below remains test evidence.

The native test caller in `tests/product/test_carrier_handoff.py` reuses existing
App Server/process controls, local fixed responses and SQLite transactions. It
checks protocol effects, refusal, extra intake and source-tool dispatch; it does not prove model judgment,
autonomous timing, a production verifier or ordinary GUI adoption.

`tests/product/test_codex_session_native.py` reuses that fixture and OS controller
to exercise the shipped source session, connection and recorder against the real
App Server. Its bounded sequence covers two handoffs, intake context and nested
proposal handling, two target adoptions, retained native histories and natural
process exit. The independent artifact reader correlates raw requests/receipts
with the SQLite ledger and preserves the exact execution sources. It reads a
closed, checkpointed ledger with SQLite's immutable option: read-only mode alone
can create WAL/SHM sidecars. The Windows 0.155.1 observation is protocol evidence
with fixed responses, not model judgment or performance evidence; context remained
unknown, and full-history hydration carried a paginated-thread deprecation notice.

The 2026-11-12 [history audit](../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-12-恢复历史的完整性与停止责任)
distinguishes a passive read of copied sessions from host-driven restoration.
Copying only JSONL files from a paginated history produced equal empty results
on both read interfaces; that is not a completeness check. With the original
history database and WAL included, the current three backend binaries returned
the exact 1/3/2 recorded turns through both interfaces. This bounded fixture
observation is not a portable backup specification. The existing cold fixture
checks old history after `thread/resume`; its retained successful receipts
preserve two old turns before a new turn. Do not infer a cold-restore regression
from a passive copy missing its store, or infer current restoration from that
historical success. Independent original-turn evidence, controller quiescence
and effect review remain separate requirements. No general pagination migration
or retirement is justified by this small sample alone.

### Context timing

A typed usage record and its window report identify a response in the current
context generation. While that window is pending, `pendingUsage` retains the
newer count and its source. A fresh earlier pair is labeled
`previous-paired-response` and keeps its original time and window. The normal
assessment requires a fresh window before it can advise continuing. A legacy
host that publishes only window reports keeps its existing behavior.
A Desktop rebuild can supply a window once the rollout proves completion.

At the retained input read limit, `includeContext` can return a nested
`capacityObservation` for the bound execution from a bounded read of the same
rollout. Those samples can inform recovery planning. The outer observation
stays unknown and the assessment preserves recovery. Existing input, pause and
ownership checks continue to apply.

Unknown capacity/efficiency signals require short work spans and early checkpoints;
that fallback rule is not proof of historical prediction or an optimal margin.
The helper's `assess-context` keeps `capacityFit` separate from its combined
`decision`. A fresh first-party remaining-budget receipt is compared directly
with the next span and transfer/recovery/safety reserves. Later context changes
invalidate it. Without that receipt, the sourced context and next-work upper
bounds plus reserves are compared against the hard native window. A strict fit
permits `continue-bounded` after critical state is preserved, even when efficiency
is unknown. This forecasts capacity only: an unknown native compaction threshold
may cause earlier compaction, requiring restoration and reassessment. It neither
proves an efficient range nor guarantees an uninterrupted span. A stricter evidenced
efficiency ceiling can still call for handoff or recovery.
Invalid assessment evidence, pauses and stale bindings leave it unknown.
`remainingAfterReserves` continues to use the tighter applicable ceiling.
A capacity fit neither measures live occupancy nor overrides the combined
recommendation, task authority, integrity checks or source-release protection.
An optional supplied efficiency ceiling also applies when native remaining
budget is available. It needs its own sourced context upper bound; omission
does not add that requirement to the native-only route. The combined available
margin is the smaller of the native remainder and the evidenced efficiency
range after all reserves. Invalid supplied constraints remain unknown.
Large source reads consume the same capacity as other work. Preserve reusable
verified intermediate results with source and verification references, observed
effects, uncertainties and remaining work in a task-suitable representation.
Recovery should reuse still-valid results and recheck affected or missing facts.
Repeated reading or renewal without result progress is a reason to reconsider
work-unit size, evidence organization and permitted topology, not evidence that
another context change is required. These are conditional guidance duties;
their presence does not prove autonomous timing or successful convergence.
If a task needs migration before compaction or integrity loss becomes unsafe,
unknown timing or takeover capacity becomes a necessary gap again. Source writer
quiescence is the observed release boundary, not runtime unloading.

Development controllers can use `scripts/codex_events.py` for passive, per-request
`NativeTurnWatch` instances. A normal turn needs its own successful terminal and
an observed nonempty final answer, including one carried by the terminal itself.
A compaction watch binds the next new compaction item and requires its matching
completion and turn terminal. Its immutable view records protocol facts only;
raw messages, semantic acceptance, ownership and source release remain separate.
Create the watch before dispatch when possible and retain any notifications that
arrive before the RPC reply. Feed only the bound connection's new ordered window;
quiesce unrelated same-thread work before requesting manual compaction. An early
failure without a compaction item remains unbound and needs the caller's RPC
error/deadline and scoped recovery, never an invented interrupt target.
The observer contains no paths, budgets, model settings, file operations or
callbacks. Controllers must bind those separately to their own run instances;
copying a helper's code identity does not validate its captured configuration.

The user's favorable pre-Accord experience is a useful result target, not proof
of runtime causality. Historical observations, failed probes, observer defects
and their exact attribution remain in `developmentObservations`. They are not
current acceptance receipts.

### Static checks and caller-observed qualification

Run `verify-development` for source conformance. CLI `verify` and
`host-check` retain development static checks: source integrity,
unchanged predecessor, declared package identity, namespace/legal carriage,
hint transport, complexity and bounded changed paths. Their PASS does not
establish functionality, value or candidate eligibility.

For a current v5 tracked working-tree snapshot, maintainers may use the narrow
[`check-snapshot` entry](../CONTRIBUTING.md#verification-and-publication) to reuse
these statics in an isolated full-history checkout. It preserves source bytes,
records drift and owns only that disposable checkout, not test/model execution,
release or installation. A successful static report keeps the same claim limits.
Its optional `--summary` selects only console outcome fields; complete source and
check reports remain on disk, and errors and exit status are preserved. This is
a maintainer output view, not a runtime observer or a new user-task workflow.

The current package `packageSha256` is a tree digest, not an archive digest.
For each exact distributed member in sorted repository-relative path order,
hash its bytes, then feed the UTF-8 path (including the plugin directory), a
NUL separator and that binary SHA-256 digest into the outer SHA-256. A directory
copy with the complete names and bytes is sufficient to reproduce it. When
sharing identity facts, retain the digest definition and path namespace; an
unknown definition does not establish a need for a ZIP or another new artifact.
Source locators with different prefixes require explicit object equivalence,
not a silent format assumption or a retroactively changed observation.

The development source's `acceptance.admission` binds required coverage, defined
scopes and cases with a risk-bound independent review policy. Each claimed host
requires function, package lifecycle and impact assessment. Incremental benefit is a
separate claim requiring positive comparison evidence; none is supported for
this candidate. The former positive hypothesis and neutral result keep their
original identities. Negative results, input/authority harm and unknowns necessary
to the declared use cannot be hidden by a neutral label. Stored assessments and
diagnostics grant no acceptance. A `candidate-frozen` source pairs only the exact
authorized target with `final-candidate-not-publication-proof`; dev packages retain
their development state. Neither representation can promote the static source
booleans or replace external qualification and publication checks.

The Python entry `verify_product(root, evidence=observer)` reuses bounded Git
reads, exact package identity and independent-review validation. The caller must
select a trusted, authenticated, independent, bounded read-only observer; a
callable or a JSON record does not establish those properties. The CLI neither
loads observer code from data nor accepts a receipt file as authentication.
No new executor, service, database or host dependency is installed.

For a prospective persistent CLI observation, `observe_codex_entry.py prepare
--admission-case <id>` optionally binds the existing case before model dispatch.
The case must already declare a matching `conditions.execution` object in a clean,
committed candidate: host/entry, CLI version, Hook mode, model/effort, sandbox,
work/turn/recovery deadlines, usage caps/scope, runner and fixture identities.
The runner derives these settings from its actual preparation; it does not copy
expected conditions to manufacture a match. Fixture Git bytes and the complete
executed package file set must match that candidate. It rechecks the binding
before the first dispatch and every subsequent turn. A changed candidate holds
execution; preparation-time drift after directory creation leaves an explicit
failed receipt, retained roots for caller recovery, and no runnable manifest.
Prepared settings do not prove actual native execution, semantic conditions,
cleanup or model/Goal state. The returned `remainingConditions` preserves those
observation duties; this path creates no facts, observation timestamp, review or
accepted case. Existing exploration mode remains available. Old cases lacking
the structured execution binding are rejected by this opt-in, never backfilled
from their historical results; formal observe/recheck and review are still needed.

An ordinary, non-linked workspace parent does not establish that an external
reviewer can read files created by a different sandbox identity. Preserve a
failed readback separately from the agent's own successful read. For the bounded
Windows comparison, directory preparation was a material condition; see the
[calibration protocol](../research/evaluations/accord-toggle-v1.md#校准和使用).

Resource sampling retains every normal backend sample in order. Small records
keep inline samples; larger records use ordinary bounded chunk files with exact
relative names, SHA-256, byte counts and row counts. Persistent receipts/results,
live and retained inspection, and ephemeral resource inspection share validation;
control views do not re-embed the complete sample history. The general 8 MiB
ordinary-file guard remains unchanged. A dedicated, structure-checked 32 MiB
legacy envelope reads already-written large inline resource records without
rewriting them. Inspecting evidence neither resumes work nor changes its failure,
usage, exit or ownership verdict. Formal observation binds the compatible current
observer; older readers cannot certify new chunk integrity. A single abnormal
sample beyond the ordinary-file boundary is retained but remains unverified.

For installed-plugin persistent CLI cases, `prepare --sandbox-mode` defaults to
`workspace-write`; the optional `danger-full-access` value is limited to that
path and must already be authorized. It does not grant permission, bypass Hook
trust or inherit the whole caller profile. The observer continues to set
`approval_policy="never"`. Initial and resumed commands bind the same sandbox
setting, and the non-default value is included in the manifest and execution
binding.

A CLI preparation can also request `--exclude-skill <absolute SKILL.md>`
(repeatable) and `--project-doc-max-bytes <nonnegative integer>`. These optional
controls bind the selected ordinary file identities and exact values in the
manifest and execution settings. Preparation, source checks and final dispatch
checks reject changed controls or files; initial and resume commands place their
native `skills.config` exclusions and `project_doc_max_bytes` at the same command
layer as the existing overrides. Omitting both preserves the legacy command.
This is a precise file-selector interface, not arbitrary configuration forwarding
or permission to change shared settings. Native Codex 0.163.0 resolves Skill rules
across User and SessionFlags layers: a distinct false rule preserves an unrelated
User-disabled selector. The observer does not implement its own merger.
`project_doc_max_bytes=0` does not establish isolation from global AGENTS, account
state or every instruction source. Actual model exposure and outcomes still need
their own observations; file hashes do not eliminate the final filesystem race.

A persistent case requires both `--turn-timeout` and `--recovery-timeout`, with
integer values satisfying `1 <= turn <= work` and `1 <= recovery <= 300`.
The required `--timeout` work window is limited to 1–900 seconds by CLI prepare.
The required `--windows-sandbox` flag selects an existing backend preference;
selecting `danger-full-access` does not prove that backend participated.
Set these controls during preparation, then execute the prepared observation
with `run --evidence <directory>`; they are not `run` options. Preparation may
start model-free native inventory processes and create artifacts. A stage's
source/command drift guard precedes that business Agent's Job/Popen, while
inventory or earlier stages may already have run. Prepared settings and offline
checks still require separate native, business and post-state observations.

CLI preparation also binds the host's resource controller and its evidence scope.
Windows keeps its suspended-start Job assignment and descendant accounting.
POSIX uses a new session/process group and observes the direct child's exit and
that group's absence; process counts, CPU, memory and escaped descendants remain
unknown. It supplies no Job-style containment or kill-on-close guarantee.
The non-default POSIX controller and scope enter admission execution and the
derived composition worker, so a Windows binding cannot silently authorize a
different resource guarantee. Untagged historical records retain their Windows
meaning. Dispatch rejects a changed controller or resource-inspector source.
Stage validity, post-stage Goal readback and retained inspection use the same
scoped resource predicate; retained inspection compares original receipts and
does not query old process IDs as if they were live allocations.

Temporary Git fixtures also need their own repository namespace. A different
working directory does not contain `git init`, index updates or removal when
inherited Git routing points elsewhere. Fixture writers isolate that environment
and use independent metadata; read-only historical inputs stay separate from
mutating suites. Source-file hashes alone cannot establish that shared Git
metadata was preserved. These controls concern test-owned resources and do not
replace the user's Git environment for ordinary business commands.

For a coordinator-owned composition, the same Python `prepare` API accepts an
optional `composition={"case": case_id, "execution": coordinator_execution}`.
The caller supplies the coordinator's `host`, `entry`, a nonempty `coordinator`
source/role declaration and any other prospectively bound conditions. It cannot
supply `worker`, `runner`, `caseFile` or `caseSha256`: the preparer derives the
worker's actual CLI settings and shared fixture identity. The committed parent
case must match this complete object. Its observer entry can therefore remain
`cx-desktop` while `execution.worker.entry` remains `cx-cli`. The optional native
`admissionBinding` is retained separately, alongside `compositionBinding` in the
same episode manifest; neither replaces the other. Both undergo the existing
preparation and per-stage checks, and either binding requests the post-stage
native Goal readback. This Python-only seam does not dispatch an SDK session.
Coordinator declarations are caller evidence: this runner does not authenticate
the coordinator, monitor its live permissions or prove its package adoption.
The outer owner must check those facts before dependent work; a worker's matching
package cannot prove that an older coordinator installation adopted it. Independent
observe/recheck must correlate actual actor identities, the manifest, shared
fixture, native records and consequences before admitting any composed result.

The persistent CLI observer retains each returned native receipt before business
inspection. If a later preflight, inspection or retention step fails, it preserves
the known thread identity and partial execution result before propagating the
original error. Interrupted inspection stays unknown; a missing native receipt
does not establish absence of effects. Configuration observation or receipt-write
failures remain separate and cannot replace an earlier execution failure.
The existing exclusive run-start marker still prevents replay. Read-only inspection
may find that current files now pass, but does not rewrite the failed execution or
its completion count. These are observer recovery records, not autonomous recovery
or admission evidence by themselves.

`evidenceAdmission.caseRejections` explains completed case checks with controlled
reason codes: definition/package or dependency changes, invalid or expired
observation time, condition drift and unmet consequences. It exposes no observed
private values, file names or external exception text. This diagnostic is not an
exhaustive blocker list: missing records, observer/review failures and unbound
coverage retain their existing outputs. An absent reason is not admission; use
`acceptedCases` and the complete report. Diagnostics do not refresh timestamps,
change predicates or convert historical observations into current acceptance.

Current and parent applicability retain `current-applicability-unsupported` and
may append `source-analysis-reference-kind-mismatch` or
`current-observation-reference-kind-mismatch` after the preceding row and reference
checks pass. Optional execution witnesses retain their existing rejection strings.
For an execution role on an entry with multiple modes, set `profile.mode` to
the observed host mode. The verifier checks selection in the current candidate
and at the execution's source revision. In a joined system episode, establish
authority and the writer before the action, connect the action to feedback and
adoption, and verify the final post-state. Each step must reach a distinct
event. The same actor can participate more than once.

Each impact review must cover the final qualification of its original case.
Check all review times against both that decision and the candidate commit
at whole-second resolution. Reject nonprinting characters in reviewer IDs.
Different IDs alone cannot establish independence.

Admission and graph readback check explicit case, host, entry and episode
identities along the selected result path, including wrapped facts. A later
judgment cannot turn another entry's observation into a result for this one.
Unrelated siblings do not determine ownership. Version 1 contributes no
contemporary source delta. Preserve the bound delta for versions 2 and 3.

`obligationEvidenceRejectionCodes`, when present, is a sorted, deduplicated list
of those static kind codes or `supplementary-base-case-not-admitted` from the
first failed check. It aggregates across rejected witnesses without attributing
codes to witness IDs. It contains no source contents or exception messages and
does not affect the global error list, evidence eligibility or scoring. An absent
detail does not imply that later checks ran or that no other defect exists.

Commit the implementation, case definition and oracle files as A before observing
E. At candidate B, the verifier binds HEAD/tree before static reads, verifies A
is an ancestor, and checks the full affected package and oracle files. Case
digests bind shared goal/authority/acceptance semantics and selected dependencies;
progress-only or unrelated case changes do not invalidate unaffected observations.
Changed shared rules, packages or relevant oracles do. Current v5 single-entry
pure-function cases may prospectively bind `packageFiles`, including the manifest,
adapter contract and primary Skill. Their original full package hash is verified
at A; declared dependencies are then compared with B, normalizing only the default
Codex cache timestamp within an unchanged manifest base version. Other manifest
fields stay significant. The dependency set is part of the definition and cannot
be narrowed retrospectively; independent review must establish its completeness.
Unselected Skill discovery metadata can still affect routing. This unchanged-dependency
path remains strict without applicability material. For an eligible pure-function
case, changed selected content or a valid executable mode can instead enter the
existing complete current-applicability review: all package/oracle/adjudicator
deltas, original final qualification, condition responsibilities, independent
reviews and final recheck remain required. Material presence alone grants nothing;
missing or structurally invalid dependencies still reject. Reports distinguish
reconciled changes from unchanged dependencies and keep original and current
package identities separate. The same complete material mechanism permits only
the authorized 3.3.0 development-to-frozen-final-candidate transition, for eligible
function and mapped parent cases; substantive case semantics remain unchanged.
Freezing does not assert qualification, release readiness or publication. Cases without this opt-in,
lifecycle, multi-entry, impact and A08 integration cases retain full-package checks.
Current whole-package integration and release review remain mandatory; valid older
function evidence is not relabeled as a new execution. Reviews bind exact B/tree,
must postdate B and remain current. No observer result can switch the subject.

The observer receives `phase: observe`, the verifier's subject and computed case,
definition and package identities. It returns independently checked records and
the external review bundle. Each record binds provenance, capture time, conditions
and same-episode effect, authority, post-state, cleanup and applicable comparison
facts to its oracle. During `phase: recheck`, the observer rechecks those sources
and reviews, acknowledges their `observationSha256`, and returns current subject
and per-case conditions. The caller owns source authentication, observation
deadlines, independent attribution and revocation checks; echoing a digest proves
none of them. The verifier rechecks Git, cleanliness and time before qualification.

`requiredCoverage` comes from authorized needs, not successful samples. Missing
IDs stay unbound; deleting scopes or cases cannot erase their obligations. Each
delivered host needs required function and lifecycle scopes. Whole-product duty,
quality and scenario accounting runs once per host over its required scopes,
not once per claim. Impact requires a sufficient assessment for each host, while
any active incremental claim must bind its own required comparison. A local benefit
cannot be attributed to unobserved hosts. Optional scopes cannot fill this ledger.

Scopes bind entry, decisive conditions and applicable requirements. Cases may
vary other conditions for legitimate transitions but cannot borrow another
scope's effects. Complementary hosts cannot fill each other's inventory gaps.
`functionalCompletion` requires the function scopes and every mandatory outcome
obligation, including lifecycle and comparison. Check the lifecycle, value and
total-coverage gates separately. The entry inventory is not a promise to
test every entry. Requirement/definition changes invalidate dependent evidence;
independent review must still judge coverage, oracle adequacy and the legitimacy
of any reduction. A valid hash does not make a convenient sample representative.

Reports distinguish accepted cases, scoped open/unbound and product coverage, functionality,
impact assessment, incremental value and conditional candidate eligibility. Missing, conflicting or
stale facts do not qualify; unaffected accepted cases remain visible. Structured
fixtures validate this admission logic only. Real case adequacy, actual entry and
host effects and independent provenance must be checked against the actual
records; final reviews bind the exact candidate rather than a development draft.
Authority, hosted checks, ordered publication and public post-state are separate
gates, never outputs promoted by this evaluator. The consensus plan owns the
remaining implementation and evidence procedure; generated views support it.

Current development budgets are explicit, including five-percent code/test
headroom; they are revisable cost controls, not product functionality. Measure
necessary implementation and regression cost before revising a budget. Do not
remove required historical isolation or weaken evidence checks to fit a number.

### Native root and subagent identity

Codex 0.154.0 uses one `session_id` for a root task and its descendants. Native
subagent `UserInput` events additionally carry `agent_id` and `agent_type`.
The checkpoint's unchanged `session_id`/cwd key represents root-task state;
subagent events leave it untouched and use native subagent state. Partial or
invalid actor metadata is unknown and follows the existing failure-watermark
path, preserving old text and checkpoints while invalidating stale freshness.
No root-state migration or independent subagent checkpoint store is introduced.

The current V2 spawn path sends inter-agent communication, which skips
UserPromptSubmit. Legacy spawn and directly submitted child UserInput can take
the other path. Subagent start/stop and root start/stop/interrupt are distinct
native routes; do not infer root-event coverage from subagent availability.
This actor separation is not caller authentication or a complete permission
barrier. Actual delegation, receiver reconciliation and safe source release
still require their own execution evidence.

## Frozen predecessor architecture and evidence

The predecessor architecture is preserved
[at exact revision 4f9a21d](https://github.com/yiheng8023/YIYUAN-Accord/blob/4f9a21d79729867bed3bc89917b64c8386ce9ac6/docs/architecture.md#frozen-predecessor-architecture-and-evidence).
Its design and procedures are historical, not an implicit successor constraint.
Detailed earlier development explanations and observation summaries are
[available at exact revision 1e5ef96](https://github.com/yiheng8023/YIYUAN-Accord/blob/1e5ef9635b41c576edd622001fd477f391944b59/docs/architecture.md).
The retained verifier continues to read immutable predecessor objects.

## Maintenance baseline

This anchor remains for published release-document references. The v3.1
maintenance baseline is
[historical, at exact revision 4f9a21d](https://github.com/yiheng8023/YIYUAN-Accord/blob/4f9a21d79729867bed3bc89917b64c8386ce9ac6/docs/architecture.md#maintenance-baseline).
Use the active development source above for current work.
