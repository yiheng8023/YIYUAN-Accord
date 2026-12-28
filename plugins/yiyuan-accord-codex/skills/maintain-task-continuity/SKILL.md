---
name: maintain-task-continuity
description: Preserve task state and unfinished work. Use before large reads or long work, on material context or user-selected mode changes, or for interruption, reconnect, recovery and handoff.
---

# Maintain task continuity

Use current goal/authority and [entry duties](../deliver-demand-driven-outcome/SKILL.md) if absent.

## Modes and saved task state

Honor the user's mode, goals, pauses, budgets and unfinished work. Collaboration
and permission modes are separate. Ordinary continuation preserves the chosen
mode, budget and pauses. Start Plan or Goal only on explicit user selection.
Complete achieved Goals through their lifecycle. Plans may
change. For bound windows use [closeout](../verify-and-close-outcome/SKILL.md).
To inspect Goal state, use `get_goal` or `thread/goal/get` on an owned connection.
Bind the read to its task and time. Null means absent then. Failed reads leave
status unknown. Observation requires no mode change.

Use native state where sufficient. Bind a checkpoint when input freshness,
recovery or completion needs more protection. Honor existing bindings and
pauses. Call `inspect_task_state` at the workspace. Native call metadata
identifies the caller. A shared session gives descendants no parent write right.
For long work request `includeContext: true`. `recordedHostVersion` is historical.
For `contextAssessment` (`assess-context`), supply the observed `epoch`,
`expectedRevision` and `contextGeneration`, original observation and expiry, integrity evidence and
sourced tail, work, handoff, recovery and safety estimates. Count likely
extra input once in `anticipatedInputTokens`. On arrival, reassess with
current counters and any unmeasured tail. Reassess revision or generation
changes. Set `contextMaxAgeMs` for the work. A fit grants no authority.

Use `manage_task_state` with current authority and the inspected epoch/revision.
Preserve baselines, output predicates, pauses and unmet duties. Supply revision
reasons and dispositions. Bind `result` to the authorized outcome and scope.
Record progress in `nextAction`, with the remaining conditions and evidence.
Retire only resolved or explicitly cancelled
duties. File matches alone cannot establish completion. Honor access decisions
and reconcile effects before retry. Trusted helper `status` and
`read-native-input` give file observations without proving MCP identity or version.
Keep replay and lock recovery separate.

`canContinue` records concrete, safe, authorized work. It dispatches nothing.
Set it to false for necessary user or external input. Preserve the task, its
unmet conditions and later inputs. A false value alone changes no task lifecycle.

Recover missing reply spans from the original before dependent action. Read
captured Hook inputs with `read_task_input` or `read-native-input`. Follow
`next` at its `expectedReceiptEpoch`. Reconcile receipt changes before joining
pages. Reads preserve loss, resume and interruption flags. Replay requires the
recovery token and the actual retained input.

Full reconciliation needs an observed read and complete evidence cursor. Beyond
32 MiB, `includeNativeInputs` may return `recentCapturedInput`. Read `inputIndex`
at `receiptEpoch` and verify its digest. Check all other inputs, pauses, authority,
effects and writer against their sources. An unknown read leaves coverage unknown.
Keep unmet duties and continue work with independent evidence.

Before the first checkpoint, Codex can locate a long Desktop turn by its
first Hook receipt. Match each original input, completion and receipt
in order. Check attachments separately. A gap, a lone receipt or an
unchecked part leaves recovery open. Keep the source available.

A same-turn rebind can return attachment locators in `nativeInputEvidence.enrichments`.
Page with `read_task_input(reviewPage)` at the same epoch. Read the required
text and images via `sourcePart` (indices 0 through `partCount - 1`). Use
`reconcile-input` with the cursor. With the new epoch, reread a covered part or
rebind the reviewed contract. Preserve pauses and unknown effects. Inspect
changed sources before continuing.

Verify the owner is dead before lock recovery. Preserve other sessions and
failure watermarks. Recover sufficient evidence through an authorized host.

## Interruptions and changed surroundings

With or without a workspace, use authorized originals. A shared folder
or recent chat cannot establish a handoff. Before loss or yielding,
preserve decisions and sources, roles, workflow, pauses and pending effects.
Allow for likely input and recheck on arrival. Prefer safe local recovery.
If only a fresh receiver can help, initiate authorized handoff from this
active task without waiting for a prompt. Trace dispatch to that receiver.
Check receipt against linked originals for gaps and later corrections or withdrawals.
Recover gaps without asking users to repeat known facts. Hold only dependent
actions. Keep unaffected commitments and pauses.
Keep recovery until a verified sole writer takes over. Check the receiver's
first useful action or necessary hold against the original task.

A lost connection does not establish whether an operation stopped or succeeded.
Retain action identity and inspect the actual target to distinguish not dispatched,
in flight, applied, verified and unknown effects. Use supported queries or
idempotency before retry or compensation. A missing receipt cannot authorize retry.
Reconcile current authority, pauses and the responsible writer before proceeding.

After an interruption, check for changes to shared resources, outputs or
credentials by tools, extensions, settings or others. Recheck compatibility,
dependencies and ownership. Preserve unrelated user components and unresolved
conflicts. Verify a live authorized actor can start or reconnect and resume.
Saved files cannot restart work. A normal restart proves neither power-loss
recovery nor remote durability.

## Context capacity and handoff

Before large reads or long work, reserve verification, handoff, takeover and
recovery with native signals and sourced estimates. Distinguish occupancy,
cumulative usage, window and compaction threshold. On unknowns, shorten
spans and preserve state early. Recheck stale signals and host/model changes.
For an actual gap, `observe-context` reads the Hook-bound transcript; `assess-context`
with `nativeContext: true` re-reads counters with sourced tail/work/reserve forecasts.
App Server callers may supply bound signals through `--context-signals`. These
operations provide evidence and advisory arithmetic, not dispatch or permission.
On an owned App Server source that exposes `accord_inspect_context`, use that
read-only native-call route for needed signals. It may be unknown before the
first usage event; preserve state and choose a smaller justified next step instead
of polling unchanged evidence. Arguments cannot choose another thread or model.

Choose supported compaction, same-task renewal or a fresh task by the needed effect.
Use a host fork when an alternative inquiry needs the history at the point of
divergence and the result justifies its cost. Keep the question and authority
bounded, reconcile its actual conclusion in the parent and verify closure of any
owned work. A copied history carries the original context cost. Before history can be omitted, retain
the goal, authority and pauses, verified results with source references, observed
or unknown effects and unfinished work. On recovery, reuse valid results, reconcile
loss and inspect the next necessary source. Repeated reads or renewals without
progress call for changing the work unit, representation or permitted topology.
After compaction, compare the last verified milestone and rebuild cost with
the next step. Token usage describes the rebuilt window. `compaction` reports
the current turn's observed duration and any earlier distinct completion.
Compare `inputVerificationRemainingBytes` with the observed response span
(`responseSpanSourceBytes`) even before the first rebuild. If that span or
`compaction.sourceBytes` would consume the reserve, or rebuilds stall progress,
preserve pauses and effects and prepare an authorized fresh carrier. At the
limit, use a fresh `capacityObservation` to size the next recovery step. When
`pendingUsage` appears, its window report may arrive after the tool returns. Keep
the earlier pair's own time and window. Preserve verified progress and take a
short step with an independent basis or prepare recovery. Reassess on a new
paired report or material change. Reconcile inputs, pauses and effects from
original host records. Keep the source until verified takeover.

Local CLI, app and IDE clients share a Codex foundation. Prefer same-task
resume or compaction when sufficient. A client switch alone needs no transfer.
Check thread, settings, pauses, pending effects and writer. Reuse proven
behavior. Shared history grants no rights.

For necessary fresh targets or recovery, read the
[native handoff interface](../deliver-demand-driven-outcome/references/native-handoff.md)
before effects. An ordinary root MCP transfer requires current input, scoped
quiescence and independent review. On an owned App Server, use the registered
`accord_request_handoff` when an eligible successor must take the sole-writer role.
A helper has no lease. Denials follow the task. The owner binds transport,
timing and recovery and drives preparation, reviewed commit and release.
Check connection and tool registration separately. Installation grants
no Desktop/IDE control. Discovery is read-only. Messages and shared service
startup require authority. Protect other clients.

Keep the bound checkout unless transfer is authorized. Quiesce transferred writes,
rebind the exact destination's authority, paths and state, and keep recovery until
it has inspected the handoff and demonstrated safe continuation or the required
pause. In a desktop chat, the source follows the successor through its first useful
action or justified hold. Check the action against original evidence, each pause,
pending effect and the writer. If any is missing, keep recovery, use the existing
handoff authority to close the gap through permitted channels, and verify again.
A summary or receipt alone is not takeover. Commit to one writer for shared
effects; independent work may continue. Parent release may terminate descendants,
so verify the successor and its required support can survive release. After target
effects begin, reconcile them before rollback to avoid duplication. Handoff grants
no archiving authority. Source and destination must respect user-selected budgets
and pauses throughout.
