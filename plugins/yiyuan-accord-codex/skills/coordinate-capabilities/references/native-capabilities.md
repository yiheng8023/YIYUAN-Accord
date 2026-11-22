# Native capabilities, Skill input and delegation evidence

Read for native inventory, deliberate Skill input or missing delegation receipts.
Use the native inventory and the current task's authority, enabled choices and
source restrictions. A separately configured manager is an optional source of
ownership information. An initial installation can have zero third-party Skills.
This interface supplies metadata and a prepared input; the coordinator still owns
workflow fit, target control, execution, verification and resource closure.

## Discover and prepare

When available, call `coordinate_task_execution` with the actual receipt `cwd`:

- `action: "inventory"` obtains that workspace's native Skill metadata without
  starting a model turn. Treat load errors as incomplete discovery. Inspect the
  selected managed source, including its `SKILL.md` and policy, before dispatch.
  When a trigger is abridged or the name is unfamiliar, supply `skillQuery`.
  Choose one phrase or up to three alternatives from the task and likely catalog
  vocabulary, including another language if useful. The CLI accepts alternatives
  by repeating `--skill-query`. A single native list supplies up to eight enabled
  matches. All words in a phrase must appear in an entry's native name or
  descriptive text, including its display name and short descriptions.
  Use `totalMatches` to refine broad queries.
  If there are no matches but `enabledSkillCount` is positive, use one bounded
  lookup with other relevant words when the result could change the work.
  A zero enabled count with no load errors means this native list has no enabled
  entries. A positive `loadErrorCount` leaves coverage incomplete. Continue by
  an available route if discovery adds no evidence.
  Matching MCP and CLI queries return `skillUse` for the current task. If the
  source cannot be read under existing permissions, use a permitted alternative
  or deliver what the available sources establish and state what remains to be
  verified. A matching root MCP query also returns the conditional preparation
  route for a necessary, already authorized dispatch.
- `action: "prepare-skill"` takes `skillRequest` containing `originalRequest`,
  `delegation: {sourceRef, scope}` and `selection: {name, path,
  expectedSha256, expectedPolicySha256}`. Keep the exact native name, including
  the plugin prefix in `plugin:skill`, and the enabled native path;
  the hashes bind the reviewed Skill and policy (`null` denotes absent policy).
  Preserve the actual request and delegation, rather than inventing a human
  request naming the Skill. A reference identifies evidence, not permission.
  When known, provide `selection.firstSelection` with its `origin` and
  `sourceRef` for the first choice or reminder. The receipt records who
  dispatched the native input. A missing first decision stays `unknown`.

The source policy can suppress native implicit matching while leaving an
explicit path usable. Under the user's delegated selection authority, Accord
can choose that supported path. Source-defined prohibitions, disabled components,
user exclusions and new trust/data/cost boundaries still apply. Policy parsing is
metadata only; inspect the body for restrictions the metadata cannot express.
When `disable-model-invocation: true` is present, review whether the user's
ordinary request or standing delegation covers the workflow and its effects.
Use the supported explicit native input when the source and host permit
delegated operation. Leave genuine personal actions with their owner.
In `selection.invocationReview`, record `disposition: "delegated-explicit"`,
`sourceRef` for that review and a short `basis`. Pin both reviewed hashes.
Use `personal-action-required` for a source or effect requiring the person.
An ambiguous source declaration stays held. The host receives the original
request and the coordinator's selection. A user never needs to learn a Skill
name or type a command for delegated work.

The installed [helper](../../../runtime/codex-capabilities.cjs) provides the same
bounded preparation when the MCP action is unavailable. Run its `--help`, then
`inventory --cwd ABSOLUTE` or pipe the structured request to `prepare --cwd ABSOLUTE`.
For a shared-session subtask, an `inventoryRead` response supplies the installed
helper path and argument list. Run that inventory once through the subtask's own
permitted Node executor in its authorized workspace. If the host disallows it,
retain the discovery gap and continue with the available evidence. Parent
receipt reads, execution preparation and task control stay with their owner.
An explicit `--codex` selects an absolute executable or installed JavaScript launcher;
it neither installs a CLI nor changes shared configuration. Retain the returned
owned-process state. Failed or unverified closure holds that route for recovery.

The returned `process.queryPhase` is the last attempted query stage, not proof
that the peer received it. Termination diagnostics retain only the helper exit
code, signal, error code and elapsed milliseconds in `terminationExitCode`,
`terminationSignal`, `terminationError` and `terminationElapsedMs`; absent
observations remain `null`. These fields do not prove native exit or descendant
closure. Evaluate the actual exit and close observations separately, preserving
an unverified result even if later fixture or operator cleanup succeeds.

## Execute through the actual target

Preparation returns `nativeInput` with a typed Skill item bound to the selected
path. An authorized Codex delegation can pass these items with the bounded task
through `spawn_agent.items` when the current interface offers it. For an existing
recipient, send `send_input.items` into a new turn after its current work finishes.
A running recipient can accept a submission and receive the text alone. Check
what reached it before depending on the workflow or repeating any action.
For a message-only interface, use the unique `$name` form where supported.
If only the brief reached the recipient, it can read the reviewed source
within its permissions when the source allows that use. Record how the method
reached the recipient and verify its application to the result. A native Skill message may carry the user role even when the
coordinator made the choice. The caller still owns its original delegation.
For work in the current turn, use an available permitted source reader.
Select delegation only when the task itself calls for it. For an owned CLI
target, when `cli.available` is true, `cli.stdin` supports
the normal explicit Skill route in `codex exec`; it still needs the bounded task
instructions and suitable current model, permissions, deadline and cleanup.
Name ambiguity withholds this CLI form; use the exact native path or resolve the
source ambiguity before dispatch. Never broaden target access to make a test pass.

Verify that the native host actually loaded the selected source before dependent
work, inspect the useful result against original material, and record the
coordinator's adoption or rejection with reasons. Recheck source identity and
owned process closure. A formatted input, metadata receipt or target assertion is
insufficient. Keep manager-owned files and policy unchanged.

For a gap or plausible benefit, look for a suitable capability in an available
host marketplace or on the public web. Check the candidate's source, fit,
permissions and upkeep. Present anything needing a new installation decision
to the user. Reuse a prior confirmation that covers the same effect and conditions.
After installation check actual loading, task use and outcome. If a native
feature takes over, test it against the original need, end the redundant
task route, and use the owner's existing controls for any authorized freeze
or retirement. Preserve shared dependents and a recovery route.
The [official Skill policy](https://learn.chatgpt.com/docs/build-skills)
distinguishes implicit matching from explicit invocation; actual dispatch and
support remain bound to the current host version and task authority.

## Retrieve delegation evidence

When dispatch returns a name or path, retain that handle and check supported host
history before declaring execution records unavailable. In Codex Desktop, when
`read_thread` is available, inspect the owning thread's structured
`subAgentActivity` for the matching `agentPath` and `agentThreadId`. Use that exact
thread ID to read the child's commands and results; an activity ID, agent name or
path is not its thread ID. Bound history reads to the relevant turn and fields.

Check command status, exit code, output truncation and source identity for the
claimed action. Retrieve needed missing output before dependent conclusions.
Host-reported settings establish their stated scope; requested settings and
self-reports do not substitute for observations. Missing metadata stays unknown.
Source retrieval, understanding, adoption and causal value need distinct evidence.

For execution with retained operation/evidence IDs and deadline/recovery controls,
use the existing [native execution interface](../../deliver-demand-driven-outcome/references/native-handoff.md#ordinary-root-task-through-the-mcp-execution-interface).
Check its actual control scope: a child deadline does not mechanically bound the
coordinator's later verification or closeout. Preserve the original timing result
when later evidence or corrective cleanup becomes available.
