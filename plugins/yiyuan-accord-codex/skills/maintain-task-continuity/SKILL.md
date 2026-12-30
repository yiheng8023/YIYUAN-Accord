---
name: maintain-task-continuity
description: Preserve task state and unfinished work. Use before large reads or long work, on material context or user-selected mode changes, or for interruption, reconnect, recovery and handoff.
---

# Maintain task continuity

Use current goal/authority and [entry duties](../deliver-demand-driven-outcome/SKILL.md) if absent.

## Modes and saved task state

Preserve the user's mode, goal, budget, pauses and unfinished work.
Collaboration and permission modes differ. Start Plan or Goal only on
explicit selection. Complete achieved Goals through their lifecycle.
Plans may change. For bound windows use [closeout](../verify-and-close-outcome/SKILL.md).
Inspect via `get_goal` or owned `thread/goal/get` without changing mode.
Null means absent for that task then. Failure leaves status unknown.

Use native state if sufficient. Bind for freshness, recovery or completion.
Respect bindings. At the workspace call `inspect_task_state`. Native metadata
identifies the caller. Descendants gain no parent write right.
For long work request `includeContext: true`. `recordedHostVersion` is historical.
For `contextAssessment` (`assess-context`), supply observed `epoch`,
`expectedRevision`, `contextGeneration`, original observation and expiry,
integrity evidence and sourced tail, work, handoff, recovery and safety
estimates. Count likely extra input once in `anticipatedInputTokens`.
On arrival or revision/generation change, reassess with current counters
and unmeasured tail. Set `contextMaxAgeMs`. Fit grants no authority.

Call `manage_task_state` with current authority and inspected epoch/revision.
Keep baselines, output predicates, pauses and unmet duties. Explain revisions
and dispositions. Bind `result` to authorized outcome and scope. Record
progress, conditions and evidence in `nextAction`. Retire only resolved
or explicitly cancelled duties. Matching files cannot prove completion.
Honor access decisions. Reconcile effects before retry. Trusted helper
`status` and `read-native-input` show files without proving MCP identity
or version. Separate replay from lock recovery.

`canContinue` records safe authorized work. It cannot dispatch or end a task.
Set false when blocked on a person or external input. Retain unmet conditions
and later inputs.

Recover missing spans before dependent action. Read captured Hook inputs via
`read_task_input` or `read-native-input`. Follow `next` at `expectedReceiptEpoch`.
Recheck changes before joining pages. Loss, resume and interruption flags
persist. Replay needs the recovery token and original input.

For long Desktop work, check `includeNativeInputs` early and before
large reads or yields. Before first save, match inputs, completions,
attachments and Hook receipts in order. A bounded recheck beyond 32 MiB
needs a verified opening. `firstReceiptRemainingBytes`, when present,
measures the 96 MiB span from that opening, separate from model tokens.
Allow for incoming records. Preserve work before either window runs out.
Full coverage needs an observed read and complete evidence cursor.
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

When taking or passing on work, check advice against original evidence.
What links the reported event to that cause? Separately, does the rule
apply to this person, action and target now? In saved work and replies,
keep unproven causes open. If a rule's scope is uncertain, say when it
would apply. Check the next actor's actual starting point and authority.
An earlier location or a lifted restriction proves neither. Preserve actual
holds across handoffs without extending them to other work. Check what
still blocks the next step. If it is safe and authorized, an unexplained
past failure alone need not delay it. Continue unaffected work. State the
decision and any remaining conditions briefly. Avoid repeating saved text.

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

Before large reads or long work reserve verification, handoff, takeover
and recovery. Distinguish occupancy, cumulative usage, window and
compaction threshold. Shorten work and save early on unknowns. Recheck
stale signals or host/model changes. For gaps use `observe-context` on the
Hook-bound transcript. `assess-context` with `nativeContext: true` rereads
counters with sourced tail, work and reserve forecasts. App Server callers
can pass bound `--context-signals`. Assessments cannot authorize or dispatch.
Prefer read-only `accord_inspect_context` on an owned App Server source
when available. Callers cannot select another thread or model. Before the
first usage event preserve state and take justified short steps. Avoid polling.

Choose supported compaction, same-task renewal or fresh task by need.
Fork only for a scoped inquiry worth the history cost. Verify results and
closure in the parent. Before history loss preserve authority, goal,
pauses, results, sources, effects including unknowns and remaining work.
Reconcile losses and reuse verified results. When stuck change the work
unit, representation or authorized topology. Compare the last milestone
and rebuild cost with the next step. Usage measures the rebuilt window.
`compaction` reports rebuild duration for this turn and any earlier
distinct completion.
Compare `inputVerificationRemainingBytes` with the observed response span
(`responseSpanSourceBytes`) even before the first rebuild. If that span or
`compaction.sourceBytes` would exhaust the reserve or rebuilds stall
progress, prepare an authorized fresh carrier. Preserve roles, pauses
and effects. Size recovery at the limit with a fresh `capacityObservation`.
When `pendingUsage` precedes its window, `pendingSpan` estimates demand
only. Shorten work if it exceeds the prior window. Take only independently
justified short steps. Reassess on new pairs or material change. Check
originals and effects. Retain the source through verified takeover.

Switching CLI, app or IDE alone needs no transfer. Prefer same-task resume
or compaction when sufficient. Check thread, settings, pauses, pending
effects and writer. Shared history grants no rights.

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

Keep the bound checkout unless transfer is authorized. Pause transferred
writes. Rebind authority, paths and state at the exact target. In desktop
chat verify read-only intake against originals, pauses and pending effects.
Recover gaps and recheck. Stop the old writer when ready. Check outstanding
sends. If needed and explicitly authorized, use `send_message_to_thread`
once to give the same receiver sole responsibility and the next task.
Verify first useful work or required hold. A receipt cannot prove takeover.
Parent release may end descendants. Check that receiver's support and next
result after release. Reconcile effects before rollback. Honor user budgets
and pauses on both sides. Handoff grants no archiving authority.
