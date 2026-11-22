---
name: maintain-task-continuity
description: Preserve task state and unfinished work. Use before large reads or long work, on material context or user-selected mode changes, or for interruption, reconnect, recovery and handoff. 长任务接续、上下文压缩、中断恢复和跨聊天交接时，保留目标、暂停和未完工作。
---

# Maintain task continuity

Use current goal/authority and [entry duties](../deliver-demand-driven-outcome/SKILL.md) if absent.

## Interruptions and changed surroundings

A lost connection does not establish whether an operation stopped or succeeded.
Retain action identity and inspect the actual target to distinguish not dispatched,
in flight, applied, verified and unknown effects. Use supported queries or
idempotency before retry or compensation; a missing receipt is not retry permission.
Reconcile current authority, pauses and the responsible writer before proceeding.

New tools, extensions, settings or external actors can change shared resources,
outputs or credentials during an interruption. Recheck affected dependencies,
compatibility and ownership even when Accord did not cause the change. Preserve
unrelated user components and unresolved conflicts; old state cannot override them.
Confirm a live authorized actor can resume through a supported startup/reconnect
route. Saved files do not wake execution, and normal restart survival does not
prove power-loss or remote-effect durability.
