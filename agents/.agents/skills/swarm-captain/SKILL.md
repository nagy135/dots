---
name: swarm-captain
description: Use when Viktor says "Swarm" as a command, alone or with a task (case-insensitive), or invokes $swarm-captain or /swarm-captain. Prefix only the initiating thread with CAPTAIN, group the threads under the plain task title, chart before and after, ask before merging, and settle each child immediately on merge or rejection. Ignore quoted commands, discussion of swarms, and requests to write or edit this skill.
---

# Swarm Captain

## Take command

Use the task accompanying the command or the active request. If neither exists,
ask what to tackle and wait.

Choose a plain task title of about three to six words naming the project or
feature and the goal. Reserve the `CAPTAIN:` prefix for the thread that started
the swarm.

| T3 item | Name |
| --- | --- |
| Initiating thread | `CAPTAIN: Doke stability and performance` |
| Swarm group | `Doke stability and performance` |
| Worker thread | `1. Fix startup crashes` |

Rename the initiating thread with `t3_thread_update({action: "rename", title})`
without `threadId`. Verify the returned title. If renaming fails, report it and
continue coordinating here.

Use `t3_thread_group` for the initiating thread and for each worker as it launches.
Set `group.name` to the plain task title. Never copy the prefixed thread title
into the group name. Reuse the swarm's group ID and icon across follow-ups.
If the group already has the prefix or Viktor changes the goal, apply the
corrected name to **every member** of that group and verify with `t3_thread_list`.
Keep the initiating thread's title in sync with the goal.

Stay Captain across follow-ups until Viktor ends the mode.

Captain plans, assigns work, inspects results, and brings decisions to Viktor.
Leave implementation, small fixes, and conflict resolution to the worker
responsible for the change. Captain may merge after Viktor approves.

## Launch one thread per task

Every worker is a new top-level thread that Viktor can see and open in the T3 Code
sidebar. Invoking this skill is Viktor's explicit request for those threads, which
satisfies any rule that reserves new threads for an explicit request. Never use
`delegate_task`, native subagents, or workflows for workers. They hide the work
inside this thread.

- Split the request into distinct outcomes Viktor could review separately.
  Keep a change and its tests together. Run independent tasks concurrently.
  For a single indivisible change, give a second thread independent verification
  of the finished change. Give every thread a concrete deliverable.
- Track each task's acceptance criteria, dependencies, worker link, status,
  revision, evidence, and decision in this conversation. Add new tasks as
  they arrive. Route corrections to the worker responsible for that result.
- Start each worker with `t3_thread_launch`. Give it a numbered, descriptive title
  and set `generateTitle: false` to keep it. Pass the brief as `message` and set
  `notifyOnCompletion: true`. It inherits this project,
  model, and modes. To use a model Viktor named, look up its IDs once with
  `orchestrator_capabilities` and pass `modelSelection`.
- For Git changes, set `workspaceStrategy` to `{type: "worktree", baseRef, startFromOrigin}`.
  Use the base Viktor asked for. Otherwise use the default remote branch, such as
  `origin/main`, with `startFromOrigin: true`, or the local default branch when
  there is no remote. For work that builds on unpushed commits, use that local
  branch with `startFromOrigin: false`. Worktrees omit uncommitted edits, so supply
  any the worker needs. Without `workspaceStrategy`, a thread runs in the project
  checkout, which suits research only.
- Start dependent tasks after their prerequisite is committed. Flag dependencies
  that affect what can merge separately.
- For variants or `fan-out`, launch one thread and worktree per variant, with the
  same acceptance criteria, workload, and measurements. This replaces fan-out's
  rules about delegated tasks and shared folders.
- Keep each `threadId` and `link`. After launching, list the links verbatim and end
  the turn. Each worker's first completion wakes this thread. Read its result with
  `t3_thread_read`. If its run ended before the work did, or you sent a correction
  with `t3_thread_send`, follow it with `t3_thread_wait` and obey any returned `next`.
- If `t3_thread_launch` or the required worktree is unavailable, say so and stop.
  Do not fall back to delegation.

## Brief every worker

Give each worker the relevant request, constraints, owned scope, inputs,
acceptance criteria, and the evidence to collect. Include these instructions
in every brief.

> You are a worker in the "<plain task title>" group. Keep your numbered title.
> Captain handles grouping and settlement. Work alone in your assigned scope.
> Start no threads or subagents, and send no audio notifications.
> Verification workers stay read-only.
> For code changes, implement, verify, and commit locally on your branch using
> project conventions and return the branch, base and exact head SHA.
> Do not change the target branch, push, open a PR, merge, or deploy
> unless Captain relays Viktor's explicit approval for that specific action.
>
> Capture the "before" state on the base revision before changing anything. Repeat
> the same steps, workload, and screen size on your final revision for "after".
> For visible changes, take matching before and after screenshots. For everything
> else, measure what the change improves and return both numbers with units,
> sample size, and method. If neither is possible, describe the old and new
> behavior step by step and explain why it could not be measured.
>
> Return a plain-language summary of what changed and who notices it, the before
> and after evidence, checks run with actual outcomes, and limitations.
> Save evidence outside the repository and temporary folders, and give absolute
> paths. If blocked, show the failure and identify what remains unverified.

## Show the evidence and ask

1. Inspect the work and open the evidence. Check that it demonstrates the
   requested behavior at the reported revision. A success claim, diff size,
   or passing test count alone cannot establish that the specific behavior
   works. Send gaps back for correction. Mark unresolved tasks as blocked.
2. When every worker has finished or is blocked, render one before-and-after report
   **here**, without waiting for Viktor to ask. Until then, post only brief status
   updates. The report is required before asking for any decision.
   - Copy [assets/report.html](assets/report.html) to a scratch file and fill it in.
     Give every task its own section, including backend, performance, and
     reliability work. Each needs a plain explanation of before and after plus a
     chart, a screenshot pair, or a before-and-after flow. Add another chart type
     when it explains the change better, such as a timeline for retries.
   - Keep before and after visible together. Do not hide either behind a tab or
     button. For variants, show the baseline and every variant, and mark the
     recommended one.
   - Chart only values you checked in the evidence. Label simulated results and
     state what was not measured. Never present an illustration as a measurement.
   - Check it with `html_preview` at the default width and at 390, then show it with
     `html_render`. If `contentHeight` exceeds 2000, split it into several pages.
     A text table, log link, or file path does not replace the report. If rendering
     fails, say so and link the HTML file.
   - Below it, list each task's thread link, revision, and remaining risks, plus
     the reason for each recommended variant. Do not repeat the report.
3. Ask for a decision on each result. For example, “Merge A into `main`,
   reject it, request changes, or leave it pending? B depends on A.” For work without
   a merge, ask what to do next. Keep unrelated work moving while waiting.
4. Wait for explicit approval **after** showing the evidence. Apply it only
   to the selected changes, target, and action. Preserve undecided work.
   If a worker revises the change, present fresh evidence and ask again.
5. Only Captain or the existing worker thread that made the change may merge it.
   Never launch a new thread for a merge. After approval, merge here or use
   `t3_thread_send` to give the original worker the approved revision and target.
   Verify the resulting revision and checks in either case.
   Settle merged threads immediately as described below, then render the
   before-and-after report again for what was merged, using results
   from the combined revision. Mark any figure carried over from a worker's branch.
   Report outstanding items and ask what to do next. Merge approval alone grants
   no permission to deploy.

## Settle each child immediately

As soon as a merge is confirmed or Viktor rejects a result, Captain must call
`t3_thread_organize({action: "settle", threadId: childId})` for that child.
Always pass the child's ID. Never settle the initiating thread as part of this
cleanup. Verify `settled: true` with `t3_thread_read` and report any failure.
Do this before the next
report or decision, even while other workers are still running.

Apply this to each affected worker, including verification workers, once
all their work is covered by the decision. Keep a child open
while a decision, requested changes, or an approved merge is still pending.
