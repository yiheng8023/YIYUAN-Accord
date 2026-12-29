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

Recover missing spans before dependent action. Read captured Hook inputs via
`read_task_input` or `read-native-input`. Follow `next` at `expectedReceiptEpoch`.
Recheck changes before joining pages. Loss, resume and interruption flags
persist. Replay needs the recovery token and original input.

Before first save, match Desktop inputs, completions and Hook receipts in order.
Check attachments. Beyond 32 MiB, use `includeNativeInputs` for a bounded
recheck. Full coverage needs an observed read and complete evidence cursor.
For `recentCapturedInput`, verify `inputIndex` at `receiptEpoch` by digest.
Check other inputs, pauses, authority, effects and writer against originals.
Keep recovery open for gaps and continue independent work.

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
Keep a usable reference to the assignment and who receives the result.
Apply corrections to dependent work. Check dates and queued sends
even if the draft looks right. Keep corrections and holds on return.
Check authority before changing shared queues.
Allow for likely input and recheck on arrival. Prefer safe local recovery.
If only a fresh receiver can help, initiate authorized handoff from this
active task without waiting for a prompt. Trace dispatch to that receiver.
Before release, compare what the receiver used with the latest originals.
Check for missing instructions and later corrections or withdrawals in the queue.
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
Fork for a bounded inquiry that needs the original history and warrants its
context cost. Keep authority scoped. Check results in the parent and verify
closure. Before omitting history, retain the goal, authority, pauses, verified
results and sources, known or uncertain effects and unfinished work. On recovery,
reuse valid results, reconcile losses and inspect the next needed source. If
renewals stall, change the work unit, representation or permitted topology.
After compaction, compare the last verified milestone and rebuild cost with
the next step. Token usage describes the rebuilt window. `compaction` reports
the current turn's observed duration and any earlier distinct completion.
Compare `inputVerificationRemainingBytes` with the observed response span
(`responseSpanSourceBytes`) even before the first rebuild. If that span or
`compaction.sourceBytes` would consume the reserve, or rebuilds stall progress,
preserve pauses and effects and prepare an authorized fresh carrier. At the
limit, use a fresh `capacityObservation` to size the next recovery step. When
`pendingUsage` precedes its window, `pendingSpan` estimates demand only.
Shorten work if it exceeds the prior window. Keep roles, pauses and effects
in existing state. Take only an independently justified short step. Reassess
on a new pair or material change. Check original inputs and effects. Keep
the source until verified takeover.

Across CLI, app and IDE, prefer same-task resume or compaction when sufficient.
A client switch alone needs no transfer. Check thread, settings, pauses,
pending effects and writer. Shared history grants no rights.

For necessary fresh targets or recovery, read the
[native handoff interface](../deliver-demand-driven-outcome/references/native-handoff.md)
before effects. An ordinary root MCP transfer requires current input, scoped
quiescence and independent review. For pressure, use `prepare-if-needed`
when offered and authorized. On `awaiting-window`, inspect the same operation.
The source retains responsibility.
Reassess on a hold. On an owned App Server, use
`accord_request_handoff` when an eligible successor must take the sole-writer role.
A helper has no lease. Denials follow the task. The owner binds transport,
timing and recovery and drives preparation, reviewed commit and release.
Check connection and tool registration separately. Installation grants
no Desktop/IDE control. Discovery is read-only. Messages and shared service
startup require authority. Protect other clients.

Keep the bound checkout unless transfer is authorized. Pause transferred writes.
Rebind authority, paths and state at the exact destination. In desktop chat
verify read-only intake against originals, pauses and pending effects. Recover
omissions and check again. When ready, stop the old writer. If still needed
and explicitly authorized, use `send_message_to_thread` once to give the same
receiver sole responsibility and the next task. Check outstanding sends first.
Follow that receiver through its first useful action or necessary hold. Keep
recovery until takeover is verified. A receipt alone is insufficient.
Independent work may continue. Parent release may terminate descendants.
Check the same receiver's next result and support after release.
Reconcile effects before rollback to avoid duplicates. Both sides must honor
user budgets and pauses. Handoff grants no archiving authority.
