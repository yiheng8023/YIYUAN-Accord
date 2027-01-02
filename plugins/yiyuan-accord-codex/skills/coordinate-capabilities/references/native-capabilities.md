# Native capabilities, Skill input and delegation evidence

Read for native inventory, deliberate Skill input or missing delegation receipts.
Use the native inventory and the current task's authority, enabled choices and
source restrictions. A separately configured manager is an optional source of
ownership information. An initial installation can have zero third-party Skills.
This interface supplies metadata and a prepared input; the coordinator still owns
workflow fit, target control, execution, verification and resource closure.

## Discover and prepare

Use `search_skill_catalog` with the actual root workspace `cwd` and `skillQuery`.

- This tool obtains native Skill metadata without starting a model turn,
  observing execution state or changing an in-progress operation. It uses the
  workspace from this call's native PreToolUse Hook. A legacy Hook without a
  call ID uses the consistent workspace observed for the current root turn.
  The lookup starts a temporary native App Server on the effective profile
  and owns its shutdown. If the workspace is missing or conflicting, use a
  permitted native catalog or metadata helper. On Windows, supply an absolute
  local-drive workspace.
  The temporary Windows lookup blocks Git transfers while reading installed
  sources. The host may still refresh via HTTP. Use the marketplace for updates.
  Treat load errors as incomplete
  discovery. Inspect the selected `SKILL.md` and policy before dispatch.
  Generic tools can already be available. The model's initial list can omit
  enabled workflows whose sources require explicit invocation. Looking up
  candidate metadata leaves the choice of invocation for source and authority review.
  Choose one phrase or up to three alternatives from the task and likely catalog
  vocabulary. Translate terms when the catalog uses another language. Repeat
  `--skill-query` for CLI alternatives. A single native list supplies up to eight
  enabled matches. All words in a phrase must appear in an entry's native name or
  descriptive text, including its display name and short descriptions.
  Exact names lead the preview. The remaining places are shared across the
  supplied phrases in native order. Use `totalMatches` to refine broad queries.
  A word-search miss can return `semanticCandidates` descriptions. Use
  `semanticOffset: 0` to browse when the matches have no fit. Let the host
  compare descriptions with the original task across languages. Request more
  with `semanticOffset: nextOffset` or query a selected exact name for its path.
  A zero enabled count with no load errors means this native list has no enabled
  entries in the returned snapshot. A positive `loadErrorCount` leaves coverage
  incomplete. A fresh host can report its local list before installed plugin
  Skills appear. The helper rechecks the same workspace within its query deadline
  when an exact `plugin:skill` or a previously observed plugin family is missing.
  The first task-word lookup without an exact name match can also recheck an
  empty or partial list. Use `catalogCoverage.reads`,
  `requestedExactUnconfirmed`, `priorNamespacesMissing` and `recheckFailed` to
  interpret either an empty or a successful partial query. A missing family
  includes one seen earlier in the same lookup. Use the latest list without
  restoring older entries. If a recheck fails
  after a valid list and the process closes normally, the earlier snapshot
  remains available with that failure. A snapshot alone leaves startup
  completeness unknown. Preparation verifies the exact source against the full
  native snapshot. A missing qualified source with a reviewed hash may receive
  up to two later reads inside the same request deadline. Continue by an
  available route if discovery adds no evidence.
  Matching queries return `skillUse`. If a permitted reader cannot start, a
  previously reviewed source can still be used in an already authorized native
  turn. Pass the absolute `cwd` and the existing `skillRequest` to
  `search_skill_catalog`, including `expectedSha256` and `expectedPolicySha256`
  (null for an absent policy). The result supplies a typed `skillItem` and the
  first selection record. Check the exact item is enabled in the destination,
  then attach it to the original task as a native input on that turn. Check the
  full source in the model request and its effect on the work. A tool receipt
  can contain more text than the model receives. If the source, enabled state
  or delegation is uncertain, use an available permitted method.
  A hash mismatch calls for review. A user refusal still applies across routes.
  Recheck the source and policy. If the delegation covers the replacement and
  no refusal applies, pin both current hashes and continue without asking again.
  An exact-version grant covers only that version.

- To apply the reviewed original in the current task, set
  `skillRequest.useInCurrentTask` on `search_skill_catalog`. The same workspace,
  enabled-source, pinned-hash and invocation-policy checks apply. Use the returned
  `reviewedSource` in the current task, then verify its effect on the work. A long
  source can be read through the existing permitted exact-source route. Use the
  typed `skillItem` for a separate native turn that needs a Skill input.

- Start a receiving turn with both the original task text and its typed Skill
  items. Use a host interface that can carry both. During adapter validation,
  verify the original request and Skill body in the receiving turn's first
  model request, then verify how the delivered work used the method.

- For a necessary, already authorized dispatch, `coordinate_task_execution`
  action `prepare-skill` takes `skillRequest` containing `originalRequest`,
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
Both `disable-model-invocation: true` in `SKILL.md` and
`allow_implicit_invocation: false` in `agents/openai.yaml` select this explicit
route. Review whether the existing delegation covers the workflow and effects.
Use the supported explicit native input when the source and host permit
delegated operation. Leave genuine personal actions with their owner.
In `selection.invocationReview`, record `disposition: "delegated-explicit"`,
`sourceRef` for that review and a short `basis`. Pin both reviewed hashes.
Use `personal-action-required` for a source or effect requiring the person.
An ambiguous source declaration stays held. The host receives the original
request and the coordinator's selection. A user never needs to learn a Skill
name or type a command for delegated work.

The installed [helper](../../../runtime/codex-capabilities.cjs) provides the same
bounded lookup and preparation when the MCP route is unavailable. Run its
`--help`, then `inventory --cwd ABSOLUTE` or pipe the structured request to
`prepare --cwd ABSOLUTE`.
If the working directory is missing or conflicting, run the returned helper
with Node in the current task's authorized directory. `inventoryRead` queries
that directory. For `reviewedSkillRead`, pipe the same `skillRequest` as JSON
to `prepare --cwd .` with `useInCurrentTask` set to true and both hashes pinned.
Keep the returned arguments, including any root `--codex` launcher. Check the
returned original and apply it within the delegation. Shared-session subtasks
use their own permitted executor and launcher.
If the host disallows the lookup,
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
On Linux, the temporary group leader is local to this query. The launcher exit,
pipe closure and absence of `processGroupId` are separate observations. A retained
group, including unreaped zombies, holds the result. `groupSample` counts live
and zombie members in the last bounded sample. The check covers this group;
descendants that leave it remain unobserved. On Windows, normal exit and pipe
closure describe the launcher. Open pipes after its exit still hold the result.

## Execute through the actual target

When using App Server, prefer a `skill` item with the name and path alongside
the invocation text. Verify who initiated it. A `tool/requestUserInput`
answer may resolve automatically (`autoResolutionMs`). Check for a human
decision before relying on it. Apply a file or network grant only to its
approved targets and lifetime (current turn by default, session if granted).
Neither a form answer nor a tool grant substitutes for a required Skill launch.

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

Compare any listed candidates with the required task and permissions. Even a
nonempty search can leave an operation uncovered. For a gap or plausible
benefit, look in an available host marketplace or on the public web. Use the host's plugin search when offered.
In Codex CLI, `codex plugin list --available --json` includes uninstalled
marketplace entries; scope it to a known marketplace with `--marketplace NAME`
when appropriate. Respect network limits and submit only public search terms.
Check the candidate's source, fit,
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

## Transfer responsibility

Inspect task state first. A controller-owned source proposes transfer with the
registered `accord_request_handoff`. An ordinary root with
`coordinate_task_execution` can use `prepare` after binding the authorized
scope and quiescence evidence.

For execution with retained operation/evidence IDs and deadline/recovery controls,
use the existing [native execution interface](../../deliver-demand-driven-outcome/references/native-handoff.md#ordinary-root-task-through-the-mcp-execution-interface).
Check its actual control scope: a child deadline does not mechanically bound the
coordinator's later verification or closeout. Preserve the original timing result
when later evidence or corrective cleanup becomes available.
