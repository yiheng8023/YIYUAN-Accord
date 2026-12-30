# Native carrier handoff interface

Read for a necessary fresh target and its recovery. For a desktop conversation,
start with [the app](#app-task-input-compatibility). Use the
[MCP route](#ordinary-root-task-through-the-mcp-execution-interface)
for bounded execution with real task files and a verified checkpoint.
The SDK sections apply to an authorized owned App Server controller that survives
its source and target. Resolve paths from this installed plugin:
[adapter contract](../../../adapter.json) and
[Node module](../../../runtime/carrier-handoff.cjs). Ordinary context assessment,
compaction and causal forks do not require this interface.

The CommonJS module exports `handoff(plan, {transport, recorder, verify})` and
`CarrierHandoffError`, plus `HANDOFF_PROPOSAL_TOOL`, `prepareHandoff` and
`runHandoffProposal` for the
[source proposal path](#source-proposal-and-outer-dispatch). It opens no process,
connection, account or recovery service.
`reconcileContinuation` resolves only a verified first-continuation acknowledgement
loss in the existing recorder, as described below; it does not resume a handoff.
For a failed handoff that still owns the source writer, use the narrower
[failed-transfer reconciliation](#close-a-verified-failed-transfer-while-retaining-the-source-writer)
entry after actual effects and owner quiescence are verified.
Use an existing suitable controller or establish one within current authority;
installation does not give ordinary Desktop/IDE Hooks control of those tasks.
The caller decides when a transfer is needed from current evidence and owns the
semantic checks, native configuration, authentication, budgets and recovery route.
This module performs the bounded transfer after those conditions are established.

## App task input compatibility

For an authorized Desktop chat transfer, preserve the source record. Give
the receiver the original evidence, roles, reporting
route, pauses, pending effects, unfinished work and any bound checkout. A
text-only task needs no project files. Reuse the user's grant within the scope
of each app tool. Honor any requirement for an explicit user request to create
a thread or send a message. Do not create a file just to enable transfer.

Keep one writer during the read-only check. Trace corrections to their
originals, including any received while waiting. Check the receiver's
understanding of the work order, reporting route and pauses. Resolve gaps
with that same receiver. Verify the route and any required checkpoint below
before changing ownership.

When ready, stop the source writes in scope and verify quiescence, including
queued actions. If the receiver stopped at intake and dispatch is authorized,
assign the remaining work and next concrete action to the same receiver as
sole writer with one `send_message_to_thread`. Do not resend on silence,
unknown delivery or work already under way. Inspect the receiving activity
and actual effects first. Keep a review-only assignment read-only.

When recovering an assignment, check the correct receiver and turn. With an
existing input receipt, inspect `nativeInputEvidence.controls` for
`app-delegation`. Read the text with `read_task_input`, the receipt epoch and
`sourcePart` at index 0. Check the declared sender against the original task.
Keep independent review separate from responsibility for making the change.

For the initial assignment or an earlier turn outside that evidence, use
the authorized app activity query on the receiving thread. Page by turn and
item to the incoming `codex_app` output of `create_thread` or
`send_message_to_thread`. Match its ID and check for truncation. Read just
that original when available. A local send acknowledgement, a quotation or a
sender's summary cannot replace it. No message grants new user authority.

At the source, follow the exact target and turn with `read_thread` or the
available app activity query. Check its first useful result or necessary
hold against the originals. For a draft or
calculation, verify the actual text. For an external change, check the target.
A receiver can repeat the goal and commit while losing a release pause or
treating an unacknowledged write as safe to repeat. Either discrepancy keeps
source recovery open and blocks only the affected work. Reconcile the missing
fact and writer before reporting takeover. A safe read can prove continuation
without granting a second writer. Verify the single writer separately.
When work remains after release, verify the same receiver can continue.
Check the next actual result or required pause. For a later correction, verify
the affected outputs and the unchanged constraints. Report the result and any
unresolved work to the user through the agreed route.

Tell the user who took over and where to continue. Keep the former writer
read-only for that work. A notification cannot reopen it. Distinguish a
stop from the user in the old thread from text quoted in a notification.
Where authorized and safe, alert the current writer to the stop. Check the
actual response and any queued effects. Report an unconfirmed stop if
delivery or execution is unclear. Do not forward ordinary requests or
repeat the alert just because a reply is missing.

Before choosing app `create_thread` or `send_message_to_thread` for a transfer,
check the selected route's input support. The native task-state reader recognizes
an observed app-tool successor using an existing trusted native input basis.
A cold task with only tool-origin content and no stored input basis cannot use that path;
delegation authority and a native user-input receipt are separate evidence.
Repeating the app message does not supply the missing basis.

Do not prompt the user just to seed a receipt. Before releasing the source,
have the receiver check the authorized originals, recover roles and workflow,
and demonstrate the next permitted action. If a required checkpoint cannot
be established, keep the original writer and use supported in-place recovery
or an eligible transfer route. Continue independent checks within authority.

Observed native user text in a later turn can be explicitly reconciled against
the retained input basis. Reading alone does not reconcile state, resume a pause
or establish permission.

Choose the MCP route when bounded owned execution meets the goal. An independent
app Root needs its own supported input route. Preserve source recovery and report
the specific unsupported condition before requesting any necessary personal action.

## Ordinary root task through the MCP execution interface

Use `coordinate_task_execution` only when its loaded runtime actually exposes the
tool and a fresh target serves the current authorized work. Healthy compaction or
same-task continuation needs no transfer. This route owns a bounded execution
under the root's current task; it cannot control an existing GUI thread,
change its permissions, survive arbitrary host shutdown or archive a chat.
The source cooperatively releases the transferred duty while retaining recovery
and respecting one writer per scope. Independent source work may continue.
Use an entry that can obtain any approvals required for execution. For saved
state or input alone, use the permitted `status` or `read-native-input`
checkpoint helper with the current Hook scope. File reads do not establish
current MCP identity or write ownership.

1. Inspect current state with the actual receipt `cwd` and complete native-input
   evidence. Reconcile changes, pauses, effects and authority. The bound checkpoint
   must be active, current and executable, with stable protected inputs. Inspect
   the transferred scope's actual writers and effects; bind a protected source
   containing the quiescence evidence. A file saying `true` is insufficient.
   If the only missing observation is `native-input-recovery-range-exceeded`
   and the current checkpoint and authority are established, use its current
   epoch and revision for `prepare`. The execution entry verifies the retained
   source and protected files before it records a scope or starts a target.
2. Use `prepare-if-needed` for capacity pressure when the loaded tool offers it.
   Use `prepare` for an independently established transfer. Both require the
   inspected `epoch`/`expectedRevision`, bounded `scopeRef`,
   actual `authoritySourceRef` and protected `quiescenceSourceRef`, selected supported
   `model`/optional `effort`, absolute UTC-millisecond `deadlineMs`, and three inputs:
   `intake`, `continuation` and `postRelease`. Intake carries goal, authority, pauses,
   checkout/paths, results with original sources, unknown effects and unfinished work;
   the latter inputs assign useful work under the same scope. The installed
   [execution module](../../../runtime/native-task-execution.cjs) defines the schema.
   Set a future deadline no more than one hour from preparation. Each of
   the three strings can use up to 32,768 UTF-16 code units. The entire
   serialized JSON-RPC request must also fit in 128 KiB of UTF-8, including
   the envelope, metadata, escapes and any CR before the final LF.
   For a complete oversized line the server reports `-32600` with a null
   ID. Check the actual operation before retrying. The client may not be
   able to match the error to that request. Three inputs of 15,000 common Chinese
   characters each can already exceed that budget. Check the encoded size
   before sending. Keep exact, authorized references to longer originals
   that the receiver can verify. Keep the actual pauses and authorizations
   intact and hold the transfer if the receiver cannot recover them.
   This route uses the existing CLI account and defaults to read-only target settings,
   with no automatic permission escalation or credential copying. Transfer also requires
   the runtime's available built-in `node:sqlite` recorder; its absence holds that
   route while sufficient native continuation or other permitted work can proceed.
   For conditional preparation, also supply the same sourced `contextAssessment`
   and age limit (`contextMaxAgeMs`, default 30000) as for `inspect_task_state`.
   Explain at its `sourceRef` whether compaction or same-task recovery suffices.
   Set `inPlaceRecovery` to `sufficient`, `unknown` or `insufficient`. Only the
   last can enter review, with verified pressure and room for transfer.
   A host may publish its window only after each tool returns. This version
   briefly waits for that exact report by default when the prior pair and
   recovery checks permit it. Set `waitForWindow` to false to skip the wait
   during preparation and subsequent checks. On `awaiting-window`,
   keep the same `operationId` and use `inspect` or `cancel`. The source still
   owns the task. This brief wait ends with the connection. It grants no
   lease, approval or capacity. Inspect the resulting review or hold before
   proceeding. A later response cannot answer the earlier check.
   For `phase: not-started`, inspect the reason and preserve the source. There is
   no preparation to resume. Check any cleanup evidence in `failureEvidence`.
   Reassess on new evidence. Never use `prepare` to bypass
   a hold. Review the forecast against the original, including later input.
   The runtime rechecks it before creating the target and sending the intake.
   A read-only `pendingSpan` estimates the window this plan would need.
   `previousWindowTokens` belongs to the earlier response. Neither field
   proves present capacity. Shorten the next step if demand exceeds that
   window. Keep progress, roles, holds and pending effects in existing
   state while the current window is unknown.
   If stopped after creation, inspect the target and reconcile verified effects
   before reusing the scope. An empty target can still have a recorded lease.
3. Retain the returned `operationId`. Preparation, `supplement-intake`, `commit` and `release` proceed asynchronously;
   use `inspect` for a changed phase or `read-evidence` for the exact hash-bound
   observation and its pagination. For each `reviewRequest`, independently inspect
   original sources and native effects, then call `review` with that `reviewId`,
   `observationSha256`, `decision` and the actual review `sourceRef`. These are the
   coordinator's judgments, not additional user approvals or target self-approval.
   After a denial, `inspect` retains `lastDeniedReview` across MCP restarts. Read
   that evidence to recover the reviewer's `sourceRef` and `observationSha256`.
   A later denial links the earlier one through `previousDenialSha256`. Use the
   original evidence and current authority to resolve the gap, preserving pauses
   and checking outstanding effects before any further business write. For older
   records without this locator, consult the original source review.
   If the receiver identifies a specific missing source or effect while
   awaiting intake review, use `supplement-intake` with the same `operationId`,
   the needed context in `intake` and the gap's actual `sourceRef`. The same
   receiver reads it under the original authorization. The source keeps the
   writer. Check the new `intakeSupplementCount` and read the exact updated
   evidence before allowing commit. Recheck roles, work order, corrections,
   pauses and outstanding effects. If the scope and authority still hold,
   send the observed `latestSupplementSha256` as `supplementSha256` on
   `commit` with both reviewed texts, `continuation` and `postRelease`.
   Reuse unchanged text only after review. Without supplements, omit all
   three fields. A stale or missing review leaves the original writer in
   place. Inspect the same operation and review the latest evidence.
   A supplemental request can be at most
   32,768 UTF-16 code units. Up to four verified rounds fit one operation. The same
   text and source reference are accepted once. When a round's effect is
   uncertain, preserve it and use the stopped-operation checks.
   Use `inspect` with `applicationGraph: true` and the same `operationId` to
   trace the recorded scope writer, cold receiver, verified supplemental
   input and first continuation.
   Read the associated evidence for independent judgment.
4. The optional `sandbox: "workspace-write"` branch requires `writeScope` with a
   protected `authoritySourceRef` and 1–64 `outputs`. Each output names an existing
   checkpoint output `path`, its exact `expectedSha256` (or `null` for absent), and
   `expectedEffect`. Read the authority and original files; reference strings and
   hashes do not establish permission. Paths cannot escape the workspace, follow
   symlinks or overlap protected inputs. Each snapshot may contain up to 1 MiB of
   selected file bytes. Local evidence can retain original, result and recovery
   bytes encoded as Base64. Its limits are 4 MiB per record and 16 MiB per
   operation slot. Keep these records private and share only reviewed findings.
   Verify the applicable native write restrictions and material effects outside
   the selected files independently.
   Review `intake.coldBinding` before authorizing commit or a write-policy
   transition. Match the target thread, native input item and digest, source
   checkpoint, scope and original authorization. The input origin is
   `controller-delegated`. The first continuation refers to the same cold
   binding and has its own native input receipt.
   For a writable task, that input also carries the recorder's approved
   `writerAssignment`. It identifies the current operation, scope, target writer,
   commit revision, and approval references for the native write policy and
   commit. Check it alongside the bound output paths and the original cold
   receipt. Accord checks the current recorder lease before dispatch and
   verifies the actual native input digest afterward.
   During a target write turn, including its native start acknowledgment, a
   Windows sharing violation on an authorized output leaves that output
   unverified. Accord still checks protected inputs for changes. The terminal
   turn, output reviews and settlement require strict reads of the actual files.
   All targets start with read-only intake. After the `write-prepare` review, the
   owned read-only peer must naturally exit and close. A new owned peer cold-resumes
   the same target; reported cwd, model, approval and effective workspace policy
   must match the restricted plan before commit review or business writes. Network,
   extra writable roots and temporary-directory access remain disabled. The peer
   loads the host sandbox settings for its own startup. On Windows, verify the
   effective sandbox and that scoped commands can run in the peer's actual
   configuration. A reported downgrade
   to read-only holds the attempt and retains the source writer. Check the host's
   sandbox state before preparing another scoped write attempt.
5. An optional `skillRequest` uses the same exact source, enabled native selection
   and delegation contract as [prepare-skill](../../coordinate-capabilities/references/native-capabilities.md).
   When the work needs a main Skill and companion Skills, supply `skillRequests`
   instead. List up to eight distinct Skills in dispatch order. Review every
   selected body and its restrictions, and bind both hashes for each request.
   A companion named in the main Skill still needs its own review. Use `null`
   for a policy hash only after checking the policy file is absent. The runtime
   prepares the group from one native catalog observation at each verification
   stage and sends the typed inputs together in the first continuation. A changed
   source, policy or enabled state holds dependent work. Verify the target's actual
   loading and use separately from preparation.
6. After verified target intake and any write preparation, `commit` conditionally transfers the durable
   writer lease and requests first useful continuation. Only after that work is
   verified, `release` records the source duty release and starts the specified
   post-release work. Check `postReleaseTurn.receipt` against the single
   received user message, its ID and the expected input digest. A receiver
   may deliver a file silently if the task permits it. Verify the requested
   result and process closure before settlement. If the receipt is missing
   or differs, keep the writer and inspect possible effects before retrying.
   Keep listening to each owned peer until its output ends, including
   the interval after closing input. Check `receiverCheck` alongside
   process closure. A same-target notice or an incomplete stream holds
   the write transition or final settlement. Check for work already done.
   If a turn stops mid-flight, follow its original request through the
   end of the stream. An unchanged interval does not settle a missing
   acknowledgment. A pending owner request on that connection also needs
   review. Never answer it by inferring a choice from a later status.
   Verify any work already done and the current writer.
   Completion requires the recorder to return the same
   completed transfer and the final scope writer. If settlement might have
   applied before the response was lost, reread the recorder and actual effects
   before any recovery. Queued requests, intake acknowledgments and source release
   alone are insufficient takeover evidence. Normal independent review stages are
   `prepare`, `target-created`, optional `write-prepare`, `commit`, `release`,
   `result` and `closed`; use each actual request rather than inventing a receipt.

For an identified transcript-read race, the source guard may make one complete
new observation within the original deadline, after checking the other source
gates. Every final input, pause, authority, protected-source and revision check
still applies. Repeated changes or actual new input/control hold dependent work;
no receipt is advanced and no business turn is replayed. A failed source check
retains only bounded gate diagnostics. Use `sourceFailureEvidence` with
`read-evidence`; `sourceFailureDiagnosticError` reports a failed diagnostic write
without replacing the original failure. These observations do not establish a
historical incident's cause or prove arbitrary host recovery.

For a larger retained source, the execution guard can verify an eligible
same-turn or cross-turn record asynchronously. It checks the same input receipt,
checkpoint, current host identity and protected files again before using the
proof. During a target wait it may reuse an unchanged observation. The native
dispatch and ownership checkpoints get a fresh proof. Cancellation and deadlines
apply to pending reads. Incomplete input, an observed pause or changed scope
holds dependent effects.

Current input/control changes stop dependent dispatch. Read retained evidence and
actual effects before recovery; `cancel` preserves responsibility and requests
closure, rather than proving it. Unknown effects or unverified process closure stay
held. The owned startup path forwards cancellation/deadline signals through the
version query and initialization, including a recovery reader. After the old
read-only peer closes, cancellation is checked before a replacement is started.
For normal startup, read `nativeStartFailure` from the evidence located by
`stateEvidence`. For recovery-reader
startup, read `failure` plus `targetRecoveryResource.startupFailure` and `.process`
for the stop reason, prior error/request and closure diagnostics. An absent prior
error code remains null. A late callback's final facts need
an existing inspect/save observation; they are not immediate durability proof.
None of these observations clears pending effects, returns a writer or settles a
lease automatically. A new scope identifier cannot evade an unresolved lease. Completion applies
only to the independently verified scope; it does not close the root's whole goal.
If preparation fails before registration, no `operationId` exists. Inspect any
`preparationCleanup` alongside the original failure: `removed-empty` applies only
to the identified new operation directory, while `not-returned` does not prove an
underlying database closed. Nonempty, changed or unverified resources remain for
owner review. `recorderCleanup: {state: "close-unverified", code}` preserves a
secondary initialization-close failure without replacing its primary error.
The shared recorder database and retained evidence are not disposable residue.
MCP restart retains inspectable records but does not recreate a lost controller or
authorize replay. For a verified stopped attempt that never dispatched a target
turn and still retains the source writer, `inspect` may expose
`reconciliationBasis: {recordRevision, recordSha256, leaseSha256}`. Verify
natural closure and a consistent lease. An unresolved request blocks
settlement. A previous controller may have saved a successful first
`thread/start` reply before rechecking the source. Match the request
and reply to the original peer, host version, model request, workspace,
read-only policy and persistent target. The request still reserves the
output. Settlement moves it to `reconciliation.originalPendingEffect`
and clears the active slot.
A cancellation still applies. Never send the first input to settle a record.
Use `reconcile` with those exact fields, `operationId`, the current checkpoint
`epoch`/`expectedRevision` and a separate future `deadlineMs` of at most five minutes.
Read its `external-known-stopped` review observation; independently verify old actor
quiescence, initialization effects, original pause disposition and current authority
before the exact `review` decision. If the request marks
`receiverChangeSourceRequired: true`, investigate the receiver's
notice or missing observations first. An `allow` decision must include
`receiverChangeSourceRef` naming that evidence. Check its contents
independently. Denial needs no resolution of the notice.
This settles only the stopped attempt and
retains its original failure and deadline. After readback confirms source ownership
and no active transfer, a newly justified `prepare` can use the same scope and
current basis. Transferred writers, unknown turn dispatch, forced/unverified closure
and stale review or lease remain held; no prior request is replayed.

After target input, use the separate `reconcile-target` effect-review branch.
If the source paused as a reply arrived, check the original connection first.
A start acknowledgment only identifies the turn. A buffered, unique terminal
with no pending owner request may still document a read-only intake or supplement.
Keep a writer's stopped turn and its unreviewed effects separate. Compare
observed items with the target read before effect review. Two identical new
reads can both disagree with the reply received before the interruption.
Do not resume the turn or replay the request to find out what happened.

With the source writer retained, every completed read-only intake turn and
supplement must match the recorded target and connection, and the peer must
have closed naturally. This source-retained branch requires a verified effect
inventory, with no pending request or business continuation. Settle to
`source-current` after verifying those facts.

<a id="stopped-policy-review"></a>

If the source stopped while switching to workspace writes, check the
original intake receipt and its peer's natural closure. Only the recorded
`intake-closed` stage with that same connection, closure and intake receipt
can establish a stop before replacement. Once a replacement connects,
verify its distinct identity and natural closure too. A confirmed resume
must bind that peer to the original persistent target. An unresolved start
or resume stays on hold. A policy receipt grants no business write.
Recovery still requires the effect review below.

`inspect` may expose `targetReconciliationBasis` with the
exact record revision and record/lease hashes. Supply those fields, `operationId`,
current `epoch`/`expectedRevision`, a future `deadlineMs` of at most five minutes,
`writerDisposition: "source-current" | "target-retained"` and a workspace-relative
`effectSourceRef`. Its exact bytes are hash-bound in the recovery operation evidence
store and re-read before settlement; no business checkpoint input slot is needed.
Existing protected-input sources remain supported. That JSON must be
`kind: "external-target-effects/v1"`, bind the
operation and `recordSha256`, and contain `actorSourceRef`, `authoritySourceRef`,
`effects: [{disposition: "no-effect-verified" | "applied-verified" |
"partial-effects-reviewed", sourceRef}]` and `unresolved: []`. Independently
verify each reference and check for other actors.

If a reader observes a receiver change or cannot verify its stream, check
`receiverInterruption` and inspect the latest basis again. The prior state
remains available through `priorRecordSha256`. A queue notice does not reveal
the user's words. Check the host's delivered input and actual effects.
Ask only for any consequential detail that remains unavailable.
For a recorded interruption, a receiver hold or an unverified receiver check,
include `receiverChangeSourceRef` in the updated effects document. It must
identify the evidence resolving that change. Review it before settlement.
A new read of identical history cannot clear an earlier queue notice.

Both recovery routes require an active source with complete input. They can
verify the retained source beyond the ordinary read window when the current
checkpoint basis is established. Reopen the stopped operation by its recorded
basis in the same controller or after reconnect. Independently review the
`external-known-stopped-target` request: actual target facts, old actor quiescence,
original protected inputs, declared outputs, current authority and all consequential
local or external effects. The owned reader only reads persistent target facts;
it does not resume the target. `notLoaded` alone does not exclude other controllers.
The fresh reader may report a different version from the stopped execution. Its
connection and actual version, the old version and the version-change observation
are bound into review evidence and the settlement receipt. Independently verify
current read compatibility and sufficient complete persistent facts; a version label
alone proves neither equivalence nor authority. The same reader must supply both
reads. Current source host/turn stability remains required.

Target facts and effect/input/output bindings are checked again, and the reader
must naturally close before exact settlement and readback. The transaction ends
the old transfer and rotates its fence; `source-current` explicitly returns the
writer to this actual root. Use the returned `scopeBinding.requestedScope` for
later work under that same scope; an internal scope hash is not its public name.
Handle only the actual remaining work from the verified post-state. This branch
neither dispatches a business turn nor claims that the old business completed or
that source release happened. Original failures, deadline, missing acknowledgment
and effects remain in history. Pauses, active actors, stale evidence, dependent
unknown effects and unknown settlement remain held; never retry an uncertain CAS.

Retain the version-bound App Server support limit below.

An intake acknowledgment can retain uncertain target protocol recovery without
proving native input loss. A separately authorized read-only continuation may
use independently verified actual native input while that recovery remains held.
Dependent writes or bound-state changes still require supported recovery and the
actual authority and policy; an intake contract that requests only acknowledgment
remains acknowledgment-only.

## Find a usable host connection

First distinguish a host's native continuation controls, an already owned App
Server connection, and an embedded client with no exposed control endpoint. Use
sufficient native continuity without adding a server. The presence of this module,
a saved thread id or an installed MCP server does not establish control of that
thread or register the proposal tool.

Local CLI, app and IDE clients share Codex configuration; the app and IDE can
continue the same project chat. A supported same-task resume is native continuity,
not this fresh-task transfer protocol. Use it when sufficient, checking the actual
thread, effective settings, pauses, pending effects and current writer. Keep UI
sharing, stored-history access and live control distinct. Sources: [shared settings
and chats](https://learn.chatgpt.com/docs/developer-settings),
[App Server](https://learn.chatgpt.com/docs/app-server).

In the inspected Codex 0.155.1 implementation, `codex app-server daemon version`
only probes the default official control endpoint. `codex app-server proxy`
connects raw stdio bytes to an already running control socket; `--sock` selects an
explicitly bound endpoint. It is a byte tunnel, not a JSONL-to-WebSocket converter:
its peer must perform the WebSocket handshake and framing expected by that socket.
Do not feed the plain JSONL connection below directly into the proxy.
Connection failure leaves that route unavailable or unknown; it
does not authorize starting, bootstrapping, restarting or pairing a shared service.
`codex queue` sends a user message and can initialize a session-command runtime;
it is not a read-only discovery command or a transfer acknowledgment. Preserve the
user's selected configuration rather than removing overrides to force daemon reuse.

On a suitable shared App Server, official `thread/resume` can attach a new client
to a loaded thread and replay its pending server requests. The inspected resume
schema cannot add `dynamicTools`: the source proposal tool must already have been
registered at `thread/start`. Do not turn an MCP call or shell result into a forged
`item/tool/call` envelope to bypass that requirement. A separately authorized direct
`handoff()` still needs its own source quiescence, writer and recovery evidence.

Multiple clients can receive the same pending dynamic-tool request. A responding
client is not thereby its task owner. Before answering, bind the exact source,
turn, call and scope; leave unrelated tool, permission and input requests for
their responsible clients. Reconcile already resolved requests instead of replying
again. Keep the recovery controller subscribed/alive through takeover. Releasing
one subscription does not by itself close other clients or prove the thread has
unloaded. Reconcile any later host-authorized source input as a state change;
all writers must honor the scoped handoff before continuing shared writes.

These are version-bound implementation facts, not GUI adoption evidence. Recheck
material host changes against the actual entry. Sources: [daemon probe](https://github.com/openai/codex/blob/be2951ea34f0d295ed0becf97079f92fa5f6950e/codex-rs/app-server-daemon/src/lib.rs#L547),
[queue](https://github.com/openai/codex/blob/be2951ea34f0d295ed0becf97079f92fa5f6950e/codex-rs/tui/src/session_queue_commands.rs#L29),
[subscription and replay](https://github.com/openai/codex/blob/be2951ea34f0d295ed0becf97079f92fa5f6950e/codex-rs/app-server/src/request_processors/thread_lifecycle.rs#L696),
[resume input](https://github.com/openai/codex/blob/be2951ea34f0d295ed0becf97079f92fa5f6950e/codex-rs/app-server/src/request_processors/thread_processor.rs#L3701).
The [official interface](https://learn.chatgpt.com/docs/app-server) labels App Server
and WebSocket transport experimental and unsupported for production workloads;
retain this upstream limit in any integration/support claim. It is not evidence
that every other native continuity route is unsuitable.

## Source proposal and outer dispatch

### Use the SDK source session and durable recorder

`runtime/codex-session.cjs` exports `createCodexSourceSession(options)`. This is
the caller for a newly created source on an already initialized, authorized
connection. The owned connection checks for changes from the start request
through the first writer check. If the queue changes, retain the new source
identity and scope for review without sending the first input. This entry
cannot attach to an existing GUI task. Supply `connection`,
`recorder`, `scopeRef`, explicit native `threadStart` settings, `planResolver`,
`verify`, `current` and `ownerRequest`. Use receiver-free or pre-bound callbacks.
It preserves the owner's canonical unnamespaced function tools and appends
context/proposal tools. SDK source `threadStart.dynamicTools` and resolver
`target.dynamicTools` entries must explicitly use `type: "function"` and cannot
use a non-null legacy `namespace` field or a namespace container. Missing or
unsupported formats and reserved SDK names are rejected before source creation
or transfer effects; the SDK does not rewrite caller tools to another format.
This prevents mixing legacy caller definitions with the SDK's canonical tools,
which the observed Codex 0.162.1 host rejects. Other native validation and older
host compatibility still require their own evidence. The direct handoff core's
existing tool contract and immutable restoration records remain unchanged.
The source request explicitly uses `ephemeral: false`. The returned thread must
also report `ephemeral: false` before its writer scope is bound or work is sent.
Missing or contrary persistence metadata raises `SOURCE_PERSISTENCE_UNVERIFIED`,
retaining the created thread ID and receipt for owner reconciliation without
retrying creation. This confirms the host's declared mode, not crash durability.

Optionally supply `afterSourceTurn(context)` when the connection owner can
verify the business result independently. The context includes the completed
native terminal, source thread and turn, scope receipt, deadline and abort
signal. Return `{decision: 'continue-source', reason, sourceRef}` for an ordinary
completed turn, or `{decision: 'hold-source', reason, sourceRef}` for a pause,
scope-wide denial or unsettled effect. A held session rejects further runs.
Return `{decision: 'handoff', sourceRef, plan}` only with a verified unmet duty,
current permission to transfer that duty, an eligible receiver and available
budget. Bind `sourceRef` to the actual decision evidence. Provide the idle
source thread ID in the plan and omit its completed turn ID. The adapter checks
the native terminal and writer receipt again and uses the same transfer and
target adoption paths. Read `record.state.ownerDecision` in the reopened transfer
record for the initiating owner, source turn and decision evidence reference.
The connection also checks source activity through the release acknowledgement
and the final ledger read. A confirmed unsubscribe is recorded even when a new
source turn prevents acceptance. Use the same session's `adoptTarget()` for an
owner-initiated transfer. It checks fresh authority and effects, then guards
settlement against source changes. Reading the active lease alone grants no
right to settle it. Preserve the active target and receipts when the original
connection is lost before settlement.
A correction can arrive on the same turn. For both proposals and owner
decisions, recheck source messages, queued work, settings and context changes
through adoption and the settlement readback. Stop on a changed basis. If the
writer changed before a late notice, retain that receipt and reconcile the
actual owner before any retry. An unrelated thread cannot invalidate this one.
With both owner options absent a completed ordinary turn returns to its source.

For a capacity-based decision, use `sourceForecast` in place of
`afterSourceTurn`. Supply `{maxAgeMs, estimate, prepare}`. The connection
reads the last usable native report before the exact completed turn. Live
`context()` still expires on completion. Check the owner record in
`estimate(context)` and return the following fields only when verified.

```js
{
  observationId: context.observation.observationId,
  integrity: 'verified', paused: false, sourceRef, authorityRef, stateRef,
  estimates: {
    sourceRef: budgetEvidence,
    contextTailUpperBoundTokens, nextWorkTokens, anticipatedInputTokens,
    handoffTokens, recoveryTokens, safetyMarginTokens
  }
}
```

Cover the unmeasured tail since the reported response and include further input
expected before the next safe stop. The smaller of native remaining space and
window minus last usage governs. Reserve transfer, recovery and safety first.
When the next span would use all available room, `prepare(context)` receives
the assessment and returns the same idle-source plan described above. Return
`null` to hold. A changed source, an unresolved pause, missing evidence or
insufficient transfer room stops dispatch. For this option `current` must
confirm `paused: false` along with the scope, writer, authority and state.

If a correction is queued outside the native thread, report its digest even
before dispatch. Without a matching offer, that digest stops preparation,
handoff or resumption. When nothing is pending, omit `pendingInputSha256`
or return `null`. A standing size estimate alone identifies no original.

Before sending the next input on a retained source, the owner receives
`context.pending` with the actual `input`, `turn` options and their canonical
SHA-256. Check the original and any changed duty, permission or pause. Include
the digest as `pendingInputSha256` in the estimate and current record. Supply
a positive `estimates.pendingInputTokens` upper bound, counting only further
arrivals in `anticipatedInputTokens`. If the new offer needs a receiver,
bind the original to the plan's durable state. Verify that binding and the
receiver's use at each applicable stage. Each verifier must confirm the same
digest from `facts.ownerDecision`. A hold or transfer returns
`inputSentToSource: false`. Keep the original until its actual disposition
is confirmed. Never resend on a lost receipt. Session snapshots and a digest
alone cannot recover the input. A client must supply this policy and evidence
on its owned connection. Installation alone supplies neither.

### Carry the last correction through a disconnect

Keep the original decision separately. For a connection-owner transfer, pass
`completedSource: {ownerDecision, assertCurrent}` in the dependencies of
`reconcileFailedTransfer`, `reconcileContinuation` and
`finalizeReconciledHandoff`. The guard must synchronously check the original
generation, outstanding inputs and pauses. Throw on change. A new connection
needs independent access to that basis. Copying the ledger cannot supply it.
At each applicable review, check the offered original and return the matching
`pendingInputSha256` if present. This includes release, observed or recovered
release, settlement and both restore reviews.

Keep checking that basis through the acknowledgement and readback of each
recovery write. If it changes during a confirmed commit, reconcile the
reported phase and revision before another effect. `OWNER_BASIS_CHANGED`
preserves the committed position. Do not repeat the write or count a
successful readback as permission to proceed.

For an owner transfer also check the original source's native history.
Its last turn must be the unique completed turn named in the decision.
Compare every target intake and the first continuation with full native user
text. Check the last reviewed revision after a correction. A turn ID, summary,
duplicate message, altered content or missing revision cannot support release.
Retain verified work and hold dependent action without resending. Recover
missing facts from the original records before asking the user.

The session admits one operation at a time. It acquires that right before
reading options, including getters. Nested runs and adoptions fail with
`RUN_IN_PROGRESS` even while validation or an owner callback is pending.
Rejected arguments release the operation slot without dispatching a turn.

Call `session.run({input, deadlineMs, turn?})` with a nonempty text/native input and
an absolute Unix millisecond deadline. `turn` carries the owner's explicit native
turn settings; it cannot replace the source identity or input. The session
creates and binds the source, starts the turn, answers context observations and
dispatches a proposal through the existing handoff core. The source validates the
proposal's native connection, thread, turn, call ID and arguments before calling
`planResolver(request, context)`, which returns the bound plan described below.
If a fresh carrier is unnecessary and current source work remains authorized,
the owner may instead return exactly `{decision: "continue-source", reason,
sourceRef}` with nonempty bounded strings. This is the owner's affirmative
decision to continue within current permission and pauses; it is not a fallback
for uncertainty, revoked authority or an actual pause. The adapter checks its
held writer scope before and after sending one `HANDOFF_DECLINED` tool reply
(`success: false`, `accepted: false`) and continues the same turn. It creates no
transfer, preserves the source, and permits a later newly justified proposal.
An invalid decision, callback failure, changed scope or uncertain send still
locks the session with the pending request retained. The post-send scope check
cannot retract a reply already delivered; the owner must serialize authority
changes and retain native responses. A reference or successful local send does
not prove model compliance or renewed permission. `current(context)` returns
current scope/authority/state/writer references, and `verify` retains the core's
independent stage-by-stage contract. The session supplies no semantic verdict.

Bind the writer, scope, input and authority to the same current revision.
A paused record, an outstanding effect or a changed writer token blocks
new work. Keep the checks active while the owner decides, the receiver
answers and the controller records the release. Check the dispatch,
start reply and turn-start notification against each other. A pause,
goal change or incomplete input can precede either reply. Resolve these
before relying on the budget, even if the source could stay. After an
interruption, match the actual terminal to the first complete history
and watch for corrections through release. A source queue change can
invalidate the old decision without telling us what the user now wants.
Read the new input before interpreting it. Keep acknowledgements for any
work or unsubscribe request that already reached the server.

If the connection can still prove the exact target turn is running and
belongs to this transfer, the controller can request one interruption and
check its terminal event. Never interrupt a replacement turn. An interrupted
turn may already have changed the destination. Reconcile its effects and
writer against the native receipts before further use. When the connection
cannot confirm the outcome, keep it unknown and preserve the request.

Other server requests go to `ownerRequest(request, context)`, which returns
exactly `{result}` or `{error}` according to the owner's authority. Contexts carry
a deadline and cancellation signal; callback timeout does not forcibly terminate
the owner's asynchronous work or permit replay. Threadless requests stay with
their existing owner unless `ownUnscopedRequests: true` explicitly assigns them
to this session. The borrowed connection remains the sole protocol reader.

During an ordinary turn, including one after adoption, the supplied connection's
`ownerRequestGuard` checks from the original request through dispatch. A change
to the same thread's queue, settings or user input can invalidate an approval
even while the turn remains active. Retain the unanswered request and verify
its effect before resuming. A normal echo of the initiating input and unrelated
thread activity can still proceed.

After the queued proposal reply, the session still handles requests from that
source turn until its terminal receipt. Owner callbacks receive phase
`handoff-source`; queued status adds no permission for source writes. Context
queries use the existing read-only route, and another proposal receives
`TRANSFER_IN_PROGRESS`. A failed request retains its own identity for recovery.
The original deadline and quiescence checks still precede target creation.

Before handing over, identify the constraints that survive a small edit.
For example, changing an end time leaves a draft on hold when the user
reserved the choice of recipient. Give the receiver access to the necessary
originals and ask it to check the draft or honor the hold. An unchanged
last message cannot establish any of these facts by itself.

On an owned connection, check the persistent, idle, empty receiver before
the first intake. Require no fork and no preview. Read the summary first.
For a paginated receiver, compare two ascending scans between summary reads.
Do not force a full read to initialize a new thread. Some hosts report that
the first page is unavailable before the first user message. Accept this
only for the same guarded creation, before any turn request, with two exact
matching replies for that thread and no other history. Only in this case
can all three equal creation, update and recency times move forward together.
A generic error, mixed result or truncated page cannot establish emptiness.
An ordinary empty page also requires the live receiver check. It grants
no exception for timestamps. An owned transport supplies its own
`ownedReceiverGuard` through handoff, reconciliation and release. Keep it
paired with its original reader. A new reader can attest only to activity
since it opened. Custom adapters must preserve that binding themselves.
On the original connection, compare the recorded terminal status, any
failure, completed items and visible answer with the full history. A
confirmed failed intake can support a read-only review of what happened.
It cannot authorize continuation.

When rebuilding from an owned request, keep both checks for failed transfer
settlement, continuation reconciliation and release. Recovery calls the extra
`receiverGuard(threadId, null, 'recovery', boundary)`. The boundary carries
`reader` (the request function), `original` (whether this is the original
connection) and `turnId` (null for an empty receiver). Either check can stop
the next action. A local check cannot replace the request's native journal.
A conflicting override of the declared owned guard is invalid.
If a change races a write, read back the committed facts and writer
before deciding what remains blocked.

For either a proposal or an owner decision, pin the source once the exact
terminal is known. Keep the tip check through reviews. At the initial check
and before creating the receiver, sending each intake, passing the writer
role, starting continuation or unsubscribing, check the entire source.
Request one full turn per descending page, following each cursor to the end.
Compare order, identity, status, contents and any revision. Legacy sources
supply all turns with `thread/read` and `includeTurns: true`. The owned
connection delivers solicited history to its caller without replaying it
as live activity or displacing the events needed for review. The same
deadline and frame limits apply.

The start receipt may omit status or still report `inProgress`. A reported
failure on start conflicts with a later success, even on a recovered connection.
Check the thread, turn and explicit status before relying on completion.
For both managed and external receivers, compare the completion events
and terminal notification with the first full history. Match every item
in a full notification and the listed items in order in a summary.
Pin the full history, including answers and effects,
then compare the reviewed prefix before any extension. Recheck both sides
before the first unsubscribe after reconciliation. Preserve the actual
writer and unknown effects on disagreement. Custom connections must supply
equivalent checks. Unsent drafts and changes after a page was read remain
outside that observation. Verify them separately.

Completed ordinary turns can continue through the same session. Concurrent runs,
failed sessions and writes after a successful transfer are rejected. Read
`session.snapshot()` and the thrown error's state/RPC reference to reconcile an
unknown effect. Persist necessary receipts in the owner's existing evidence path;
the in-memory session does not automatically reconstruct itself after a crash.
The session appends its context/proposal tools to the explicitly bound target
tool list before the core's preparation and target-settings checks. Other target
tools come only from `plan.target.dynamicTools`; source tools are not silently
copied. During intake and first continuation, context requests are answered and
other requests go to their owner. A nested handoff proposal receives
`TRANSFER_IN_PROGRESS` without dispatch or queued replay.

After a successful transfer, use `session.adoptTarget({deadlineMs})` to continue
with this session's own target under the same controller. It accepts no arbitrary
thread or directory. The adapter rechecks the exact final durable record/lease,
registered tools and current native idle/persistent target, then invokes
`verify('adopt-target', facts, deadline)`. The verdict must bind the same current
scope/authority/state, identify its evidence with `sourceRef`, allow adoption and
affirm `adoptionAuthorized`, `singleWriter` and `effectsVerified`. The verifier
must inspect actual current permission, pauses and effects; stored strings are
not new authority. A stale record, missing tools, busy target or denied verdict
leaves the target unadopted and the old source unwritable.

Only then does the adapter settle the completed transfer once and re-read its
scope before making the target the next source. A later `run` uses a new transfer
identity if another handoff is needed. Ambiguous settlement or failed readback
locks the session for owner reconciliation and preserves receipts; it cannot be
retried as another settlement. Full history stays in the recorder. Do not reopen
a new source to evade an unresolved scope, missing receipt or retained pause.

With `sourceForecast`, the next offer is checked against the adopted target's
last completed turn, including its continuation when present. Keep that
connection's journal available. Check the receiver's model and current
instructions, account for tool changes and price the actual offered input
before sending. Check for changes through the entire handoff, including
between estimating the budget and sending the next input. A closed receiver
cannot take new work. A pause, stale sample or model change blocks that dispatch.
Adoption keeps the target's native settings; it does not restore the former
source's model, approval policy or sandbox implicitly. Bind any authorized next
turn settings through `run.turn` and verify the effective environment as needed.
The source connection owner must serialize its writes through this session;
scope reads before and after a turn do not create an OS lock or eliminate a
check-to-send race against an unrelated controller that ignores this ownership.

### Restore a settled target on a new controller

`await restoreCodexSourceSession(options, {transferId, expectedScope, deadlineMs,
resume})` reuses the same session executor after a completed, settled transfer.
`options` supplies the connection, recorder, scope and existing callbacks; it must
not contain `threadStart`. `expectedScope` is the exact inactive scope receipt
previously acknowledged by adoption/restoration, with `scopeRef`, `writerThreadId`,
`activeTransferId: null` and `token`. Retain that receipt in the owner's recovery
state. Reading the newest token after an uncertain attempt is not a replacement
for reconciling its effects.

Both restore paths require `recorder.readScopeTransfer(scopeRef)`. Return the
latest ordered transfer ID, or `null` only for verified empty history. An
old wrapper must forward this method too. The packaged implementation reads
the existing scope index. Unknown order, missing capability or a stale ID
stops restoration before any claim or resume. Preserve legacy records for
independent inspection.

The adapter derives the native target from the retained transfer. It rejects
active transfers, pending effects, mismatched receipts and reused controller
identity. A summary `thread/read` may show an idle or unloaded persistent target;
`notLoaded` on this connection does not prove another controller stopped.
`verify('restore-prepare', facts, deadline)` must bind the current scope/authority/
state and evidence source, allow restoration, and affirm prior-controller
quiescence, reconciled pending effects, single-writer ownership and safe resume
initialization. Missing current authority or a retained pause holds restoration.
The required affirmative fields are `pauseStateVerified`,
`priorControllerQuiesced`, `pendingEffectsReconciled`, `restorationAuthorized`,
`singleWriter` and `resumeInitializationSafe`, alongside `decision: "allow"` and
the matching references above.

Only after that check does `claimScope` atomically rotate the acknowledged token,
followed by readback and native `thread/resume`. This order consumes the old basis
before resume can cause initialization effects. A lost claim/resume receipt
cannot be retried by opening a new executor with the old basis. Any uncertain
effect requires owner reconciliation; the adapter never refreshes the basis or
replays automatically. Failed restoration executors cannot fall back to creating
a new source.

`resume` explicitly supplies `cwd`, `sandbox` and `approvalPolicy`. Optional
`model`/`modelProvider` are forwarded; omission uses native restoration behavior
and does not establish that the current user choice is satisfied. Explicit
`effort` maps to the version-supported `config.model_reasoning_effort` override.
The fixed 0.155.1 resume API has no direct `effort` field. No arbitrary config,
history, path or dynamic-tool replacement is accepted. `excludeTurns: true`
keeps the resume receipt small. The session reads history separately.
A custom connection must expose `receiverGuard` before a scope claim and
forward `receiverGuard(threadId, null, 'thread/resume', {resume, idle})`
with the original response objects from this connection. Return a synchronous
check that throws if the reviewed thread changes. Supply complete legacy
turns or full pages with stable order and a matching final header.
Missing capability stops the claim. A failed read after a claim requires
reconciliation against the new token.

After resume, `verify('restore-resumed', facts, deadline)` must verify actual
settings, retained history, effects and restored continuity tools, including a
`nativeToolEvidenceRef`. The saved Accord plan alone is not evidence that the
host restored tools. A final scope read must still match the claimed token before
the session becomes ready. Ordinary turns also recheck their held token, so a
stale cooperating executor cannot continue after a new claim. This covers a
settled target with reconciled effects; active-transfer/crash recovery and
arbitrary external writes require their own reconciliation path.
The resumed verdict requires matching references, `decision: "allow"`,
`continuityToolsRestored`, `targetSettingsMatch`, `historyRetained`, `singleWriter`
and `effectsVerified` all true, plus the nonempty native tool evidence reference.

#### Check the first offer after either form of restoration

Begin watching the selected receiver before preparation and the claim.
Check for new activity again before resume. Recheck the history
after resume, before approving the result, even without forecasting.
Match the admitted intake and continuation prefix for a settled target.
Review later turns separately. Check after the scope readback and before
dispatching the first input. With forecasting, check again after estimation.
One matching goal-clear notification during initialization can belong to
the resume exchange. Reconcile it against current instructions. A later
clear or a queued correction invalidates the old approval. A full history
that cannot be checked in time leaves the first input unsent.

For `sourceForecast`, return `lastCompleted` from the resumed verifier only
after matching the last completed turn against independent native history.
Supply its `sourceRef`, `threadId`, `turnId`, `hostVersion`, `model`, full
`tokenUsage` from the final response and the tighter reliable
`remainingTokens` if observed (otherwise `null`). Check for later compaction,
edits and unresolved effects. Keep any restriction on external actions.

The owned connection matches a single usage echo between the resume
acknowledgement and idle readback. Its age measures the time since that echo.
The usage still describes the previous response. The first estimate receives
`terminal: null`, `restoredFrom` and `pending`. Reconcile any goal clear
reported in `observation.goalCleared` with the original and current task.
Charge the unreported tail, including changes to tools and instructions,
before adding the pending input and expected work. Return current writer,
pause, authority, state and pending digest as for any later offer.

With no matching original, connection support or echo, the first `run` holds
before sending. Retain the unsent original and prior task. Resolve the
missing observation with the owner without asking for known task details
again. Ordinary restoration without this policy retains its verifier duties.

### Restore an acknowledged source on an inactive scope

The same `restoreCodexSourceSession` also accepts
`{source: {threadId, connectionId, authorityRef, stateRef}, expectedScope,
deadlineMs, resume}` instead of `transferId`. This restores the session executor
for an already acknowledged ordinary source; it creates neither a task nor a
transfer record. `threadId` must equal the acknowledged inactive scope's writer,
and the retained source connection must differ from the new owner connection.
The four source fields locate evidence; they do not authenticate it.
Verifier facts contain this `source`, with `record: null` and `transferId: null`.
Use the transfer path for a settled owner target. A reconciled failed owner
transfer returns to the original source with `facts.ownerDecision` and
the same correction. Verify origin and outstanding corrections independently.
After failed-transfer reconciliation, retain that separate failed history and use
the returned source/scope receipt; the restoration checks below still apply.

The shared prepare verifier must additionally return `sourceOriginVerified: true`
and a nonempty `sourceOriginEvidenceRef`. Establish the original native creation,
acknowledged scope binding and actual continuity-tool initialization from retained
receipts or independent native records. A scope token or caller-supplied fields
alone are insufficient. Unknown first creation/binding acknowledgements remain
owner-reconciliation cases; never guess a task or substitute the latest token.

All existing pause, prior-controller quiescence, pending-effect reconciliation,
single-writer and resume-initialization checks still precede the atomic claim.
The native source must be persistent and idle or unloaded; `notLoaded` alone does
not show that another controller stopped. Claim/readback, resume and post-resume
tool/history/settings/effect verification use the same path as settled-target
restoration. Lost receipts remain non-replayable with the old scope basis.
The new executor's turn/transfer counts start locally; an empty `transfers` list
does not erase or deny earlier native history. This is explicit caller-owned
restoration, not an automatic crash detector or arbitrary-thread adoption.

`runtime/carrier-recorder.cjs` exports
`openCarrierRecorder({path, create?, busyTimeoutMs?})`. The path must be an
absolute, ordinary caller-owned database file. `create: true` exclusively creates
a new file. Opening and reading a supported v1 database preserve its schema.
The first successful recorder write upgrades v1 to v2 in the same transaction.
Version 3.3.20 can open v2. If you need to return to a v1-only release such
as 3.3.19, verify a consistent v1 snapshot including committed WAL data before
the first write. Reconcile later transfers and file writes before restoring it.
Test checkpoint recovery separately on a copy, even for 3.3.20.
`readScope` throws `SCOPE_NOT_FOUND` for an unbound scope. `bindScope`, `begin`,
`compareAndSet` and `read` implement the core's existing durable recorder contract.
`claimScope(scopeRef, expectedScope)` rotates only an unchanged inactive scope's
token in one transaction, preserving its writer and transfer history. It cannot
clear an active transfer, change writers, expire another owner or grant authority.
Explicit `settle(transferId, revision, lease)` only releases an active transfer
whose stored state has the verified source-release shape; it preserves the target
writer and history, rotates the token and does not grant another action.
`settleFailedTransfer` supports the separate failed-source reconciliation path
below and preserves its failed history instead of manufacturing source release.

The recorder lazily uses [Node's built-in SQLite](https://nodejs.org/download/release/v24.8.0/docs/api/sqlite.html)
`DatabaseSync`, available in the tested Node 24 runtime. That optional API remains
version-sensitive; absence is an explicit error, not a silent volatile fallback.
Hook/MCP loading does not open SQLite. Close the recorder and the owned host through
their respective owners after preserving unfinished state; the session closes
neither borrowed resource. Ledger CAS coordinates cooperating controllers, not
arbitrary external writers or user authority.

### Reuse an owned Node stdio connection

For a caller that already owns a suitable process, the accompanying
`runtime/codex-connection.cjs` exports `createOwnedAppServerConnection({stdin,
stdout, connectionId, hostVersion, maxMessageBytes?, maxJournalBytes?})`.
Pass that process's Node writable/readable streams and its actual connection and
version identity. Attach before initialization or other requests; this module
is the exclusive protocol reader, while a caller may separately retain raw bytes.
It does not discover, spawn, initialize, authenticate, restart or close a process.
Give each connection lifetime its own `connectionId`; reconnecting must not reuse
the old identity merely because the endpoint and host version stayed the same.

The returned `transport` supplies `request`, `notify` and `waitTerminal` using
absolute `performance.now()` deadlines. The caller sends the native `initialize`
request and `initialized` notification and registers the proposal tool at source
thread creation. Unmatched server requests, including approvals, remain for their
authorized handler; this connection never grants them automatically.
`receiveRequest(predicate, deadline)` returns an actual retained server request
with the fixed connection metadata. Pass that object to both `runHandoffProposal`
and `proposalChannel(request, current)`; the latter implements the channel below
with exact request-anchor replay and live events from its single reader.

`context(threadId, turnId, maxAgeMs)` feeds the same originally timed journal to
the existing context reader. Its initial model comes only from this connection's
actual thread start/resume response. Missing or evicted identity/history,
disconnect, reroute, compaction or expiry leaves affected observations unknown;
it does not infer authority, current-input reconciliation or a need to transfer.
Use the existing assessment with independently checked task state and forecasts.

To expose those observations to a source Agent, register the exported
`CONTEXT_OBSERVATION_TOOL` (`accord_inspect_context`) alongside any required
dynamic tools at `thread/start`. Its only optional argument is `maxAgeMs`;
the default is 30000 ms. On the exact corresponding native tool request, call
`connection.replyContext(request, deadline)`. It derives the thread/turn from
that retained request, reads the same native journal and replies once with
`yiyuan-accord-native-context-reply/v1`. It returns the sent payload to the
controller as well. Invalid arguments receive a failed tool result without
identity or operation overrides; foreign requests/namespaces are not answered.

An unknown observation is a successful read of unavailable evidence, not known
capacity. The first dynamic call may precede the first native usage event; later
completed responses may supply new signals. Do not poll an unchanged absence or
relabel the sample time. This query supplies no task text, semantics, forecast,
permission or handoff decision. The Agent/controller must still decide the next
useful span and satisfy the existing transfer conditions. Ordinary Desktop/IDE
installations do not acquire this tool through the plugin's MCP registration.

Frames default to 1 MiB and the in-memory journal to 4 MiB; pending work and
retained request handling are also bounded. These are transport limits, not model
capacity. An evicted anchor cannot be replayed; the caller must reconcile instead
of treating a truncated journal as complete. `close()` detaches only this module's
listeners and rejects its pending waits; process termination, durable evidence,
scope storage and recovery remain with the caller. No ambiguous send is retried.

This reuses the [official Node stdio protocol](https://learn.chatgpt.com/docs/app-server#protocol)
and built-in Node streams without a new package dependency. It is a usable
connection for an already authorized controller, not a default Desktop connection
or an autonomous timing/semantic-verification engine. Preserve the upstream
experimental support qualification described above.

### Reuse an owned WebSocket

`createOwnedAppServerWebSocketConnection({socket, connectionId, hostVersion,
maxMessageBytes?, maxJournalBytes?, maxBufferedBytes?})` accepts an already-open
standard WebSocket supplied by the caller. It exposes the same transport,
context, request and proposal interfaces as the stdio connection. Reuse a supported
WebSocket implementation for handshakes, authentication headers, fragmentation and
network I/O, such as [Node's implementation](https://github.com/nodejs/undici/blob/main/docs/docs/api/WebSocket.md)
where available; Accord adds no WebSocket dependency or framing implementation.
The caller binds the actual endpoint, authorization and host version before passing
the socket and supplies one RPC reader/writer owner per connection; separate clients
use separate sockets. This adapter never discovers, opens, authenticates or closes a socket,
starts a listener, or attaches to an ordinary Desktop task by itself.

One text message carries one JSON RPC object; valid whitespace is normalized for
the existing bounded reader. Binary, malformed or oversized messages invalidate
the bridge. Closing, socket errors or failed sends reject pending work and detach
only the adapter's listeners. A local send-buffer limit rejects the unsent call
without retry. The default outbound buffer cap is 4 MiB; unknown buffered capacity
is not zero. A successful send only means local queuing, not delivery, an accepted
effect or transfer authority. The message limit applies after the supplied
WebSocket assembles a message; it does not bound that library's internal buffering.
The caller remains responsible for socket shutdown and recovery.

An authorized `app-server --listen ws://127.0.0.1:0` can select a local port and
reports its actual endpoint. Bind its supported authentication and verify access
rather than assuming loopback is sufficient. On Windows, a `unix://PATH` listener
requires a private socket directory: the native implementation creates a new
directory with a user-only DACL and rejects an unsafe existing one without repair.
Do not weaken that check or modify unrelated directory ACLs. A newly created task
also needs a materialized native history before `thread/resume` by id; creation
alone is not evidence of a resumable source. These are connection prerequisites,
not a requirement to start another service for adequate native continuity.
Sources: [raw proxy dispatch](https://github.com/openai/codex/blob/be2951ea34f0d295ed0becf97079f92fa5f6950e/codex-rs/cli/src/main.rs#L1427)
and [private-directory creation](https://github.com/openai/codex/blob/be2951ea34f0d295ed0becf97079f92fa5f6950e/codex-rs/uds/src/windows_security.rs#L54).

For a controller-owned source to request transfer, register the exported
`HANDOFF_PROPOSAL_TOOL` in its native `thread/start.dynamicTools` with the host's
experimental API enabled. Its unnamespaced tool is `accord_request_handoff`;
arguments contain a bounded `reason` and optional `checkpointRef`. Treat these as
proposal data; the controller binds the plan, authority, scope, destination and
budgets. A source request is neither a takeover nor a new permission.

Pass the actual `item/tool/call` JSON-RPC request to
`prepareHandoff(plan, {transport, recorder, verify}, nativeRequest)`, adding the
bound `connectionId` and `hostVersion` to its envelope. The plan must identify the
same source thread and turn. Preparation performs only the existing recorder's
begin/CAS, retains the source writer and records `proposal-response-pending` with
the request identity, argument digest and pending tool response. It sends no native
request. The returned `{response, dispatch}` handle has no extra queue or store.

Send `response` as the answer to that server request. It acknowledges only `queued`
and asks the source to finish its current turn without further actions on the
transferred work. Preserve raw ordered events in the existing controller loop.
Do not run handoff inside the still-pending tool callback or nest requests on a
serialized receiver. After the exact successful dynamic tool `item/completed` and
source `turn/completed`, re-read current scope/authority/state/writer evidence and
invoke the handle once:

```js
await prepared.dispatch({
  toolCompleted,
  sourceTerminal,
  current: {scopeRef, authorityRef, stateRef, writerThreadId},
});
```

The tool receipt must match thread, turn, call, tool, namespace and returned
content, with `success: true`. This proposal path requires source status
`completed`; interruption or failure retains pending responsibility for
reconciliation, rather than being interpreted as permission to proceed. Dispatch
uses the original record/revision/lease and deadlines, and runs the existing
handoff checks without interrupting an already completed source. Current-reference
strings still require the independent `verify` checks below.

The handle is single-use, including after failed validation. Concurrent or repeated
dispatch cannot start a second transfer. Connection change, expired budgets or
uncertain CAS preserve unresolved state. This interface does not rebuild a handle
after controller failure or replay a tool response: the surviving authorized caller
must reconcile the durable record and actual native effects first. Existing
`handoff()` remains available for a separately bound direct transfer, including its
supported active-source quiescence; do not use it to bypass an unresolved proposal.

## Plan and call

Load the module from the installed plugin root; retain the same controller and
callback identities throughout the call. `handoff` returns a Promise. The plan is
plain data with these exact keys (only fields marked optional may be omitted):

| Field | Meaning |
|---|---|
| `transferId` | Unique operation identity; a reused record requires reconciliation. |
| `scopeRef` | Shared effects whose already-authorized writer the recorder arbitrates. |
| `authorityRef`, `stateRef` | Current authority and recoverable task-state references. |
| `source` | `{threadId, turnId?}`; supply the exact active turn when it must be stopped. |
| `target` | `{cwd, model, modelProvider?, effort?, dynamicTools?}`; explicitly bound destination, model, optional reasoning effort and native tool specifications. |
| `handoffText` | Authorized intake context, including goal, pauses, evidence and unfinished work. |
| `continuation` | `{input, sandboxPolicy}` for the first bounded continuation after acceptance. |
| `deadlineMs`, `recoveryDeadlineMs` | Future absolute UTC millisecond deadlines; recovery must be at least the work deadline. |

References must be nonempty bounded strings. Inputs are bounded to 1,048,576 UTF-16
code units; this is an API size ceiling, not a token budget. Sandbox policy is a
native structured object, not an authorization grant. Preserve user-selected modes
and pauses when choosing the destination and continuation. A paused responsibility
requires an authorized preservation action, not resuming its effects.

The optional `target.dynamicTools` list is part of the immutable plan and target
settings checked by the verifier. It allows at most 64 unique `(namespace, name)`
identities and 1 MiB of encoded JSON. These are adapter input ceilings; the full
RPC envelope and host validation may impose lower usable limits. The controller
must handle their requests throughout intake and continuation. Direct core users
who omit this field retain the previous target behavior; it grants no tool action.

When an effort choice must survive transfer, bind `target.effort` to the current
authorized choice after checking the host model's supported values. The adapter
forwards it unchanged to every read-only intake and the first continuation via
the official [turn/start effort field](https://learn.chatgpt.com/docs/app-server#turns).
Omission adds no override; it is not proof of inheriting the source's selection.
The adapter neither maintains a model/effort catalogue nor retries a rejected value
with another value. Requested settings are not actual adoption evidence: verify
the native target context through the existing verifier. A later user choice or
changed support invalidates dependent allowances; do not restore a stale selection.

UTC deadlines convert once to Node `performance.now()` budgets. Every callback
deadline below uses that monotonic clock domain. A cross-process bridge translates
remaining duration into its own clock. Timeouts do not cancel native effects.
Callbacks must be receiver-free or pre-bound; immutable data arguments and checked
identities cannot authenticate a callback's hidden routing.

## Caller interfaces

`transport` supplies fixed `connectionId`, `hostVersion` and:

- `request(method, params, deadline)` returns the native response object, without
  a JSON-RPC envelope. Use bounded native requests on the owned connection.
- `waitTerminal(threadId, turnId, deadline)` returns the exact ordered
  `turn/completed` notification: `{method, params: {threadId, turn: {id, status}}}`.
  Intake and continuation require `status: "completed"`; source interruption may
  also finish as `interrupted` or `failed`. Preserve events arriving before the
  waiter is registered and correlate native effects with transfer/revision.

`recorder` supplies durable, atomic scope ownership across controllers and restarts:

- `begin(transferId, planDigest, initialState)` checks the already-bound source
  writer and excludes an in-flight transfer for the same scope. Return
  `{created: true, revision, lease: {scopeRef, transferId, token, writerThreadId}}`.
  The initial revision is a nonnegative safe integer and writer is the source.
- `compareAndSet(transferId, revision, nextState, expectedLease)` compares both
  revision and scope lease atomically, stores the full next state and changes
  ownership as requested. Return `{revision, lease}` with a strictly greater
  revision, matching scope/transfer and requested writer. Tokens must be nonempty.

Persist the full supplied state before returning success. Scope ownership remains
with the target after success. All cooperating writers must honor that authority;
this is not an OS lock. The caller owns protected storage, recovery reads and
eventual record retirement. Payloads and leases can contain sensitive task data.
Neither an in-memory map nor unconditional success callbacks provide these duties.

`verify(stage, facts, deadline)` independently checks current authority, state,
effects, budgets, modes and writer ownership. Facts include `packet` (the bound
plan and connection), `ledger`, and stage-specific native observations. Fetch any
missing decision-relevant evidence through the authorized controller; native
terminal receipts and model self-reports alone do not prove semantic acceptance.

To permit a stage, return `decision: "allow"`, matching `authorityRef`, `stateRef`,
`scopeRef`, a sourced nonempty `sourceRef`, `sourceRecoveryReady: true`, and the
following true predicates. Each assertion needs current evidence; copying the
required booleans is not verification.

| Stage | Additional predicates |
|---|---|
| `prepare` | `targetInitializationSafe` |
| `quiesced` | `quiesced`, `noOtherWriters` |
| `target-created` | `targetSettingsMatch`, `initializationEffectsVerified` |
| `accepted` | `accepted`, `sourceIdle`, `intakeEffectsVerified` |
| `continue` | `singleWriter` |
| `continued`, `release` | `effectsVerified`, `singleWriter` |

Only at `accepted`, the verifier may instead return `decision: "request-context"`
with sourced `additionalInput`, all common reference/recovery fields,
`sourceIdle: true` and `intakeEffectsVerified: true`. The module runs another
read-only intake within the original budgets, retaining the source writer.
After additional intake, a final `allow` must also supply
`revisedContinuation: {intakeTurnId, intakeDigest, input}`. Take the ID
and digest from the last verified `intakeTurns` entry's `turnId` and
`inputDigest`. Select the bounded next action after reconciling the full
sequence. Keep the original sandbox and scope. At `continue`, verify
`continuationInput` against the approved action. If a receipt is lost,
use the reviewed action with the original request, never replay the old plan.
Unresolved acceptance otherwise denies the transfer.

Filesystem read-only does not constrain every Hook, MCP, network or host effect.
Check initialization exposure before target creation, effective settings after
creation, and actual effects after each intake and continuation. Changed authority,
user intervention or shared state invalidates dependent prior allowances.

## Completion and recovery

The module records intent, stops the exact source turn if supplied, checks source
quiescence, creates a persistent fresh read-only target, verifies intake, atomically
transfers writer ownership, runs and verifies the first bounded continuation, then
unsubscribes the source. It never enables Plan/Goal or issues archive/delete
operations. `status: "handed-off"` includes target/turn identities,
recorder revision/lease and evidence references. Subscription release does not
prove process unload, resource savings or completion of the overall user goal.
`source.archived` and `source.deleted` describe this adapter's actions; they do not
inspect changes made by other actors or guarantee that an ephemeral source exists.

`source.ephemeral` and `nativeHistoryRetained` follow the current source
`thread/read` metadata. An explicitly persistent source reports retained native
history; an ephemeral source reports false; missing or unavailable persistence
metadata reports null, even if an earlier read was known. Conflicting known values
require reconciliation. The final record preserves these facts separately from
`sourceRecovery: "retained"`. General `sourceRecoveryRetained` still depends on the
independent verifier and may be supported by a caller-owned checkpoint; it does
not establish native history or power-loss durability. Ephemeral or unknown
sources remain usable when that independent recovery requirement is met.

Reconciled finalization retains earlier ledger persistence fields in
`priorSourcePersistence`; they never fill in missing current metadata. A conflict
between known current and prior values holds before release authorization or unsubscribe.

On failure retain `CarrierHandoffError.code`, `stage`, `reconciliationRequired`,
`details` and `state`, alongside the durable recorder and raw native receipts.
Recorder or connection uncertainty prevents further mutations; an ambiguous native
request prevents another native action. A known owned active target may be stopped
within the original recovery budget only while routing and ownership remain known.
Late or malformed results require the surviving caller to reconcile actual effects
and writer ownership before retry, rollback or source release. The module does not
resume an interrupted transfer; reconcile first rather than blindly calling it
again with either the same or a new transfer identity.

### Close a verified failed transfer while retaining the source writer

Use `reconcileFailedTransfer(input, {transport, recorder, verify})` when an
actual failed handoff still blocks its source scope. `input` binds `transferId`,
`scopeRef`, `authorityRef`, `stateRef`, `expectedRevision`, the exact active
`expectedLease`, and a fresh bounded `deadlineMs`. Read the retained failure and
reconcile the owner's actual effects before selecting that basis. This entry
does not resume the interrupted transfer or replay its requests.

The supported window has a recorded `held` or `reconciliation-required` failure,
`writer: "source"`, no continuation and `pendingEffect: null`. An absent target
is accepted only for a failure before target creation was attempted. A known
target requires a persistent idle or unloaded thread and its exact, fully
terminal intake history, including the original inputs. Unknown requests,
unlocated targets, active or changed history and a transferred writer remain
held. A null pending field, an idle thread or an RPC error alone proves no
absence of effects. A budget expiry that left no durable failure record is also
outside this entry; retain its original materials for owner reconciliation.

If a new target was denied before its first turn, only its original live
connection can attest the host's specific before-first-message response.
Verify the same empty opening twice per read, before and after review.
A different reader must supply actual history. A last-page failure before
any creation request leaves no target to read. Check the original attempt
and source before settling it.

For plain-text intake, require exact `type` and `text`. An empty
`text_elements` or `textElements` array may be absent. Hold nonempty
annotations, unknown fields and additional content or messages.

Failed-transfer intake and continuation reconciliation hold an explicitly
non-full `itemsView` on an input-bearing turn. Omitted legacy metadata remains
compatible but proves no completeness; `full` covers that turn's items only.
The caller must establish the required turn set and item coverage, using supported
native history pages when existing observations are insufficient. Independent
authority/effect verification remains necessary. Existing reconciled records are
not retroactively revalidated by this input-view guard.

`verify('failed-transfer-reconcile', facts, deadline)` receives the immutable
input, exact `ledger`, original/current connection identities, `sourceRead` and
`targetRead` (null only in the pre-creation window). It must independently verify
current authority and pauses, cessation of the old controller's/in-flight
actions, source recoverability, single ownership and all initialization/intake
effects. A stopped turn does not undo its effects. Keep the source and target
quiescent through settlement; the recorder fences cooperating controllers only.
The verdict needs matching scope/authority/state references, `decision: "allow"`,
`sourceRef`, and these true fields: `pauseStateVerified`, `priorAttemptQuiesced`,
`pendingEffectsReconciled`, `sourceRecoveryReady`, `singleWriter`,
`effectsVerified`, `reconciliationAuthorized`. Supply nonempty
`priorAttemptEvidenceRef`, `effectsEvidenceRef`, `sourceRecoveryEvidenceRef` and
`targetEvidenceRef` that locate the supporting observations. Retain raw native
receipts and effect evidence externally; these references and verdict fields
cannot create that evidence. Native source/target reads are repeated after
verification and must remain unchanged.

The recorder's `settleFailedTransfer(transferId, revision, lease, reconciliation, assertCurrent)`
atomically retains the original failure and pending field, adds the reconciled
evidence references/read digests, records `failed-source-reconciled`, closes the
active transfer and rotates its token while retaining the source writer. The
existing schema and historical rows remain readable. This storage operation
does not perform the native/authority verification itself; call it through the
reconciliation entry for this workflow. Ordinary successful `settle` is unchanged.

Success returns `status: "failed-transfer-reconciled"`, the verified inactive
`scope`, and `restore: {source, expectedScope}`. Use that receipt with the existing
known-source `restoreCodexSourceSession` on a fresh controller, adding the explicit
resume settings and deadline; restoration retains all its existing checks. The
failed executor remains locked. Reconciliation sends only `thread/read` and
grants neither a new turn nor source release. Once settlement was invoked, a
lost, late or malformed acknowledgement or changed readback returns
`RECORDER_COMMIT_UNKNOWN`: inspect the durable history and scope, reconcile the
actual outcome, and preserve the receipt before subsequent recovery. Replaying
the old settlement basis is rejected, not used as a fresh success claim.

The owned connection attaches a frozen `rpcRequest` to a failed allocated call:
`{connectionId, hostVersion, requestId, method}`. It does not duplicate parameters
or claim that the call was sent or executed. The handoff adapter copies a bounded
reference into `pendingEffect.requestRef` and error details only when the connection,
version and method match the failing call. Foreign or malformed references do not
resolve uncertainty. The normal recorder persists that pending effect when available;
this does not close a hard-crash window before the failure record is saved.
A caller deadline that expires before the transport reports its failure may also
leave no reference; retain the original journal and the unresolved effect.

The surviving recovery owner first reads the current scope, revision and writer
lease. Correlate the reference with the retained original RPC request/response and
ordered native events, then query the exact target using `thread/read` with
`includeTurns: true` or supported paginated turn/item reads. Verify the identified
turn and actual effects through the existing verifier. Reconcile the original
operation instead of repeating `turn/start` to obtain another receipt. A missing
reference or an incomplete log is not proof that nothing ran. If the target owns
the scope, retain that writer while resolving uncertainty; a new transfer id is
not a bypass. Do not release source recovery from a locator or model report alone.

Preserve the native storage needed by the chosen recovery route, not just a copy
of its visible files. In inspected Codex 0.155.1 paginated history, full turn reads
validate [rollout lineage](https://github.com/openai/codex/blob/be2951ea34f0d295ed0becf97079f92fa5f6950e/codex-rs/thread-store/src/local/rollout_lineage.rs)
against selected rollout paths as well as SQLite history. Moving DB/WAL/SHM and
JSONL files alone does not relocate those references. Use an evidenced native
migration/restore route with resolvable lineage; do not rewrite database paths to
manufacture acceptance. A fresh process reading restored state does not establish
a resumed writer, a valid business workspace or current permission to continue.

## Reconcile a verified first continuation

Call `reconcileContinuation(input, {transport, recorder, verify})` only for an
existing `reconciliation-required` record whose writer already is the target and
whose pending effect is the first continuation's failed `turn/start` acknowledgement.
It does not resolve arbitrary effects, change writer, start/resume a native task,
enable modes, unsubscribe the source or authorize subsequent execution.

`input` has exactly `transferId`, `scopeRef`, `authorityRef`, `stateRef`, a fresh
absolute UTC `deadlineMs`, and `receipt: {requestRef, request, response}`. Supply
the retained original JSON-RPC request and successful response, not reconstructed
model reports. Current references must match the frozen plan and record. The old
plan's expired deadlines are evidence only; they cannot renew work or authority.

The ordinary `handoff` recorder contract is unchanged. This operation needs:

- `read(transferId, scopeRef, deadline)` returns an atomic current snapshot
  `{revision, state, lease}`, including the actual active scope lease.
- `compareAndSet(transferId, revision, nextState, expectedLease, deadline)` uses
  the existing atomic revision/lease fence. Scope, transfer and target writer stay
  fixed; the store may rotate its lease token. Persist the supplied state before
  acknowledging. Deadlines use the same monotonic clock as the other callbacks.

The helper correlates the pending reference, full request parameters and response,
then requests the target's full turns with `thread/read`. Exactly the recorded
intake turns and this completed continuation must be present, with matching input
and no additional/active turn. It uses no native mutation method; the host read
may itself refresh a persisted history projection for a loaded thread.

`verify("continuation-reconcile", facts, deadline)` receives the current input,
atomic ledger snapshot, original/current connections, native target read and
observed turn. Return matching scope/authority/state, a sourced `sourceRef`,
`decision: "allow"`, and true `sourceRecoveryReady`, `singleWriter`, `effectsVerified`,
`priorAttemptQuiesced`, `receiptVerified`, `reconciliationAuthorized`. Independently
verify original receipt provenance, consequential effects including native read
housekeeping, current pauses/authority, ownership and that the prior attempt can
no longer dispatch. The controller process itself need not be killed. Booleans
without evidence are not a verifier.

One CAS records `continuation-reconciled`, clears only this active pending effect
and preserves its original pending/failure evidence in `reconciliation`. A final
atomic read must match the commit. Conflicts, late or malformed acknowledgements
hold with no automatic retry. After uncertain commit, a fresh invocation with the
same receipt can return `already-reconciled` from an exact stored transition.
Check the retained source tip and earlier history digests when present.
An older receipt without these values cannot prove prior history. Reject
malformed values and conflicts with the pinned source. This shortcut only
verifies the stored decision. Current activity still needs a live check.
Both results leave `sourceReleaseAllowed` and `continuationAllowed` false.
These flags preserve existing authority. They grant no new permission.
The caller establishes any later
action from current authority and conditions, without inventing another human gate.

## Finish a reconciled continuation

`reconcileContinuation` does not itself finish the handoff. After its receipt and
current effects have been checked, call
`finalizeReconciledHandoff(input, {transport, recorder, verify})` to connect that
state to the existing settlement and restoration path. It never starts another
continuation or resumes the source merely to obtain a subscription.

The exact input fields are `transferId`, `scopeRef`, `authorityRef`, `stateRef`,
fresh absolute `deadlineMs`, `expectedRevision`, `expectedLease`, `receiptDigest`
(the reconciled record's digest, or `null` only for the release-failure recovery
below) and `releaseKind`. The lease has `scopeRef`, `transferId`, `token` and
`writerThreadId`; initially use the acknowledged reconciled record's revision,
lease and receipt digest. For an interrupted finalization, inspect its actual
record and pending effects before binding the current revision and lease to the
same reconciliation digest. A newly read token cannot replace missing
reconciliation or permission. `releaseKind` selects one of two evidenced cases:

- `native-unsubscribe`: the original connection remains available. Verify that
  its prior attempt is quiescent and release is currently authorized, then inspect
  the actual unsubscribe response. A recognized absence belongs to that exact
  connection; it does not establish that all other controllers are stopped.
- `prior-controller-closed`: this is a different controller, and an independent
  source proves that the old connection has closed and cannot dispatch, while
  source recovery remains available. Do not create or resume a source subscription
  to remove it. This branch makes no unsubscribe call.

The `reconciled-release` verifier receives the bound input and ledger, original,
reconciliation and current connections, source and target reads, and the completed
continuation. Check current authority, pauses, effects, receipt provenance, writer
ownership and recoverability. The second branch also needs actual old-controller
closure evidence. A `notSubscribed` or `notLoaded` response from a new connection
cannot supply that evidence. Permission to release and proof of an already
released subscription are different facts.

The native branch checks the actual response through
`reconciled-release-observed`; a missing or unrecognized response instead remains
pending until `reconciled-release-recover` has independent evidence. Neither
callback may invent a native status. A different recovery controller can use
proven old-controller closure without repeating the pending unsubscribe; retain
the original release intent separately from the actual completion basis.
When a distinct reconciliation controller also existed, verify its closure and
quiescence rather than silently assuming only the original controller mattered.
Apply the same rule to the controller recorded in an interrupted release intent;
reuse evidence for identical connections, and never require the current controller
to prove that it has itself closed.

An atomic revision/lease transition precedes dependent release effects; final
readback preserves the original reconciliation and actual release basis.
Unknown native or commit results remain held for inspection, never replayed.
For ordinary transfers use the result's exact `settle` arguments. For a
recovered owner transfer use `settleOwnerTransfer(transferId, revision, lease,
review, assertCurrent)` with the same three arguments, a current independent
review and the original guard. Bind `ownerDecision`, `pendingInputSha256`
when present, `connectionId` of the finalizer, `authorityRef`, `stateRef`,
`writerThreadId` and `sourceRef`. Match `releaseEvidenceRef` to the subscription
release. Supply `writerFenceEvidenceRef` for the separate check of old writers
and outstanding effects. Unsubscribing alone cannot establish this. Keep
the recorded `ownerSettlement` references. Use a fresh controller distinct
from the original and the finalizer. Only the acknowledged inactive scope
receipt can then be used with
`restoreCodexSourceSession` where that operation's own prerequisites hold.
Neither release nor a repeated stored result proves current readiness,
business completion, arbitrary crash recovery or permission for a new turn.

## Recover a verified handoff whose release stayed unknown

When a normal, fully verified handoff fails at `release:source-unsubscribe`, the
surviving record keeps the `release-authorized` phase and preserves the original
attempt without reconstructing it: before dispatch, `normalReleaseAttempt`
binds the exact source/target, connection, request, verified continuation
terminal and verifier references. `verification.normalReleaseAuthorized`
retains the original release authorization separately from the later result.
Failure capture then retains `releaseIntent` (kind, source thread, source
and current connection), `releaseObservation` (verbatim native response or
`null`, the raw status string or `null`, and the native request reference when
the request itself failed), the pending effect and the original failure code, message, stage and details.
A known native request reference must still match exactly; a changed or erased
reference is rejected. No
native receipt exists, so no digest is fabricated.

The same `finalizeReconciledHandoff` entry accepts this record as a distinct
source: pass `receiptDigest: null` — the honest basis. It is refused for a
ledger without the preserved intent, for a ledger that still carries a
`reconciliation` record (that path keeps its own rules), and for a release
intent that carries a digest. The reconciled first-continuation path and all
existing pause, writer and CAS rules are unchanged.

The recovery never resends `thread/unsubscribe` and never sends `turn/start`,
resume, archive or delete. The release is confirmed only from the original
attempt's preserved recognized native result (for example a verbatim
`notSubscribed` response checked through `reconciled-release-observed`), or
from a fresh, independent verifier observation bound to that connection and
thread, returned by `reconciled-release-recover` as `nativeStatus` with release
evidence. With neither, the call returns the read-only result
`{status: "held", reason: "SOURCE_RELEASE_OBSERVATION_UNSUPPORTED"}` and the
ledger keeps every retained material unchanged; a later call may supply better
evidence. Idle or `notLoaded` threads, intent digests and caller text never
substitute for a supported release observation.

A different controller proves old-controller closure through the existing
`prior-controller-closed` evidence chain, and the settled record keeps the
original `native-unsubscribe` intent as `originalIntentKind`. A repeated
finalization of an already settled release returns `already-finalized` when the
same original basis is intact and echoed; a normal-release recovery always
uses null and never accepts an injected digest. The first-continuation route
still requires its completed turn to match the retained continuation identity; a different digest, connection, target,
scope or stale revision or lease is rejected without requests or side effects.

## Event-driven proposal dispatch

Controllers with an ordered native event receiver can instead call
`runHandoffProposal(plan, dependencies, nativeRequest, channel)`. It uses the same
proposal record, one-shot dispatcher and verification core. The controller still
decides whether the proposal serves the authorized task; this function does not
choose a context threshold or discover a control connection.

`channel` has exactly three receiver-free or pre-bound callbacks:

- `subscribe(listener, requestAnchor)` synchronously subscribes and returns a
  synchronous function that removes only this listener. Bind to the supplied
  validated request identity on the same connection. Replay the ordered journal
  **after that request** and join live delivery without a gap, including events
  between receiving the request and invoking this function. If that continuity
  cannot be established, throw before acknowledging the proposal. Supply each
  native notification with `connectionId` and `hostVersion` beside `method` and
  `params`. These labels are caller provenance, not authentication. Keep the raw
  journal independently; only two correlated receipts (each bounded to the
  adapter's text ceiling) are retained here.
- `respond(response, deadline, checkCurrent)` sends the exact native tool response once and
  resolves when that local send completes. Keep the receiver pumping while it
  runs. A send acknowledgment alone is not native tool success; rejection or
  timeout never causes an automatic resend. The supplied synchronous guard checks
  detected proposal invalidation and bound callbacks; invoke it before additional
  effects and after asynchronous owner work. The source session captures that
  guard for both source and target request pumps. It rejects late callbacks after
  proposal processing ends. This guard does not establish business permission or
  undo effects begun before invalidation; reconcile those actual effects separately.
- `current(deadline)` independently re-reads and returns
  `{scopeRef, authorityRef, stateRef, writerThreadId}` after both receipts arrive.
  These references do not replace the existing semantic verifier or source-state
  reads. Connection identity and callbacks remain bound throughout the operation.

All deadlines use the monotonic clock described above. Subscription happens before
preparation and sending. Unrelated tasks are ignored; identical duplicate receipts
do not create another dispatch. Conflicting receipts, a new source turn from the
request anchor onward, a mismatched connection or out-of-order source terminal
hold the operation for reconciliation. An unordered event source must first supply
its own evidenced ordering; arrival alone must not be relabeled causal order.
Missing receipts expire under the existing plan deadline. Once both arrive, the
module rechecks current references and invokes the same dispatcher automatically.
Listening continues through intake, continuation and source release, so later
source activity invalidates subsequent dependent actions as well.

The listener is removed on success or failure; the shared native connection is
not closed. A failed listener release reports `PROPOSAL_CHANNEL_RELEASE_FAILED`;
when transfer already completed, `details.completedResult` retains that result.
Reconcile the listener and actual effects, never replay the transfer. Failure
before record creation leaves responsibility with the caller's retained request;
later failures preserve the existing record and pending effect. This adapter does
not provide a journal, survive controller loss itself or prove GUI integration.
