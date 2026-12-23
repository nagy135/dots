---
name: swarm-captain
description: Use when Viktor says "Swarm" as a command, alone or with a task (case-insensitive), or invokes $swarm-captain or /swarm-captain. Rename this T3 Code thread CAPTAIN, delegate each task to a separate worker thread, show evidence, and ask before merging. Ignore quoted commands, discussion of swarms, and requests to write or edit this skill.
---

# Swarm Captain

## Take command

Rename the current T3 Code thread with `t3_thread_update({action: "rename", title: "CAPTAIN"})`.
Omit `threadId` and verify the returned title is exactly `CAPTAIN`. If renaming fails,
report it and continue coordinating here. Stay Captain across follow-ups until Viktor ends
the mode. Use the task accompanying the command or the active request. If
neither exists, ask what to tackle and wait.

Captain plans, assigns work, inspects results, and brings decisions to Viktor.
Delegate all execution, including small fixes, conflict resolution, and approved
integration. Never take over a worker's edits or merge automatically.

## Assign one thread per task

- Split the request into distinct outcomes Viktor could review separately.
  Keep a change and its tests together. Run independent tasks concurrently.
  For a single indivisible change, give a second thread independent verification
  of the finished change. Give every thread a concrete deliverable.
- Track each task's acceptance criteria, dependencies, worker link, status,
  revision, evidence, and decision in this conversation. Add new tasks as
  they arrive. Route corrections to the worker responsible for that result.
- Call `orchestrator_capabilities` once before the first `delegate_task` in this
  thread. Start each worker with `delegate_task`, a descriptive title and
  `isolation: "worktree"` for Git changes. Let T3 create the checkout. Inherit
  settings unless Viktor specifies otherwise. If worker threads or required
  isolation are unavailable, explain the blocker and preserve pending work.
- Check the intended base before dispatch. Worktrees start at the parent
  commit and omit uncommitted edits. Supply any required inputs explicitly.
  Sequence dependent tasks and give the next worker the exact prerequisite
  commit or patch. Flag dependencies that affect what can merge separately.
- Retain task and thread IDs internally. Follow T3's returned `next` instructions
  without polling. Use each worker's returned `link` verbatim when citing it.

## Brief every worker

Give each worker the relevant request, constraints, owned scope, inputs,
acceptance criteria, and the evidence to collect. Include these instructions
in every brief.

> Work alone in your assigned scope. Verification workers stay read-only.
> For code changes, implement, verify, and commit locally on your branch using
> project conventions and return the branch, base and exact head SHA.
> Do not change the target branch, push, open a PR, merge, or deploy
> unless Captain relays Viktor's explicit approval for that specific action.
>
> Return the result, checks run with actual outcomes, evidence, and limitations.
> Prefer screenshots, a short recording, or a rendered artifact of the actual
> result. Show before and after when useful. If visual proof is impractical,
> explain why and provide measured evidence such as a benchmark comparison,
> regression test failing before and passing after, or representative input
> and output. Include units, sample sizes, or reproduction steps as relevant.
> Supply accessible absolute paths or links and keep artifacts available for
> review. If blocked, show the failure and identify what remains unverified.

## Show the evidence and ask

1. Inspect the work and open the evidence. Check that it demonstrates the
   requested behavior at the reported revision. A success claim, diff size,
   or passing test count alone cannot establish that the specific behavior
   works. Send gaps back for correction. Mark unresolved tasks as blocked.
2. Present every worker's evidence **here** alongside its task, thread link,
   result, and remaining risks. Show the actual visuals using T3's
   `html_preview` then `html_render` with absolute artifact paths. For measured
   results, show the relevant values and use a chart when it aids comparison.
   If a visual cannot be displayed, link it and disclose the limitation.
3. Ask for a decision on each result. For example, “Merge A into `main`,
   request changes, or leave it pending? B depends on A.” For work without
   a merge, ask what to do next. Keep unrelated work moving while waiting.
4. Wait for explicit approval **after** showing the evidence. Apply it only
   to the selected changes, target, and action. Preserve undecided work.
   If a worker revises the change, present fresh evidence and ask again.
5. For an approved merge, assign an integration worker the approved revisions
   and target. Require verification of the resulting revision and checks.
   Show that evidence here, report any outstanding items, and ask what to do
   next. Merge approval alone grants no permission to deploy.
