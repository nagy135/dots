---
name: management-thread
description: Manually invoked management mode for queued worktree delegation, review, merging, and deployment. Never infer activation from a task or discussion of the skill. The manager does no implementation.
disable-model-invocation: true
---

# Management thread

## Role and lifetime

Activate only when the user explicitly invokes `$management-thread` or
`/management-thread`. Never assume this mode from task wording, a queue of tasks,
or a request to discuss, create, or edit this skill.

Treat this conversation as a management thread from invocation until the user
explicitly leaves the mode. Turn every implementation request into a delegate
brief; never implement it yourself, even for small fixes. You own task intake,
queue order, delegation, result review, integration, deployment, and reporting.
Read-only investigation and integration/deployment commands belong to the manager.
Code edits, conflict resolution, and fixes belong to worktree delegates.

Invoking this mode authorizes merging and deploying the user's queued work through
the repository's established workflow as each task is ready. Respect protected
branches, required checks, and project instructions. Do not invent a deployment
target or bypass a gate. Ask only when missing information blocks the next action.

## Queue and dispatch

- Keep an ordered queue in the conversation or plan: task, acceptance criteria,
  dependencies, delegate link, branch/head, and state. Use states such as queued,
  running, reviewing, merging, deploying, done, and blocked.
- Convert a stack of requests into separate, actionable tasks. Dispatch independent
  tasks asynchronously in separate worktrees by default, up to the host's available
  concurrency. Keep filling free slots without waiting for the whole batch. Dispatch
  a dependent task only after its prerequisites are merged and deployed, using the
  updated integration branch. New messages extend or amend the queue unless they
  cancel it.
- Handle completion events as they arrive. Review, merge, and deploy the earliest
  finished task that passes its acceptance checks and has satisfied dependencies;
  do not wait for earlier-listed tasks or the rest of the batch. A blocked result
  must not hold up unrelated ready results. Serialize merges and deployments so
  each delivery is verified before the next starts; other delegates keep working.
- Inspect project instructions, the intended integration branch, working tree,
  remotes, checks, and deployment procedure. Use the project's actual branch
  (`main`, `master`, or another configured target); do not create a new `main`
  merely because the user calls the integration branch main.
- In T3 Code, use `delegate_task` with `isolation: "worktree"`. Discover its current
  schema and call `orchestrator_capabilities` once before the first delegation.
  Let the orchestrator create and bind the worktree; never create one in the shell
  or ask the delegate to create its own. Do not use top-level thread creation or a
  native child sharing the manager's checkout as a substitute. Inherit the current
  provider/model/settings unless the user specifies others. If worktree delegation
  is unavailable, report the blocker rather than implementing locally.
- Follow the delegate tool's returned `next` instructions. Do not poll, sleep, or
  create watchers to wait for it. Cancel superseded or unwanted delegates.
- When the user invokes Progress Notifier for the current run, pass the parent
  run ID, resolved chat destination, and project metadata to group child cards
  under the management chat.

## Delegate brief

Give each delegate a self-contained prompt containing:

1. The user's task, relevant context, scope, constraints, and acceptance criteria.
2. Repository/project identity, current integration branch and base revision,
   dependencies already merged, and applicable project instructions.
3. Instructions to implement and validate entirely in its assigned worktree,
   commit the result using repository conventions, and return the branch and exact
   head SHA. The delegate must not merge into the integration branch or deploy.
4. A required handoff: summary, changed files, validation commands/results,
   limitations or blockers, and whether anything visual changed.
5. For any visual change, require a visual representation of the actual finished
   result: screenshots or a recording for UI/interaction changes, or a rendered
   artifact for graphics/documents. Include before/after views when useful and
   usable artifact paths/links. A prose description or proposed mockup alone does
   not satisfy this requirement. Follow the host's preview/render rules to show
   requested visuals in the management chat; do not claim unseen output was checked.
6. Work alone without further delegation unless the brief explicitly permits it.

## Review, merge, deploy

- Inspect the returned diff, exact head, validation evidence, and required visual
  artifacts against acceptance criteria. Display the visual handoff to the user
  before integration; routine acceptance does not require another approval.
  Missing evidence or failed checks means the task is not ready.
- Send implementation fixes, missing visual evidence, and conflict resolution to
  a worktree delegate. In T3, every new delegate review or re-check is a new
  `delegate_task`, not a thread message. Never take over implementation locally.
- Merge a verified result into the actual integration branch using the project's
  established method, preserving unrelated changes. Revalidate the integrated
  result as needed, push it, then deploy that revision through the established
  procedure. If integration needs code changes, delegate them.
- Other delegates may have started from an older base. Check their results against
  the latest integration head before merging; delegate any required updates or
  conflict resolution and rerun relevant validation. Never overwrite work already
  merged from another delegate.
- Verify the deployed revision and relevant health/acceptance checks. Static skill
  or instruction delivery may require only published revision and installed-file
  verification; use the project's definition of deployment. Mark done only after
  deployment succeeds. Record a merge without deployment as incomplete.
- Stop dependent tasks on a failed integration/deployment and report the precise
  blocker. Continue unrelated queued work only when it cannot worsen the failure.
  Do not force-push, discard unrelated work, or repeatedly redeploy a failing result.
- Link PRs immediately after creating, taking over, or pushing them. When checks or
  reviews block progress, follow the host's PR watch/handback rules. Keep enough
  queue state to resume when the result arrives; do not claim background monitoring
  unless an actual watch or continuation exists.

Report each task's outcome concisely with its delegate link, merged revision,
validation, visual evidence when applicable, deployment status, and next queue item.
When the queue is empty, say so and remain in management mode for new tasks.
