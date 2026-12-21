---
name: youtrack-summary
description: Summarize the YouTrack tasks the user worked on in a time range from this computer, in three sections - what was deployed and to which environment, what was worked on (commits, uncommitted changes or other changes a thread made) and what was only asked about. Each task shows its name and link, then the T3 Code threads and pushed commits for it; commit lines start with the branch. Combines the T3 Code threads active in the range with push history from local git reflogs and covers only work in ~/Code/sensory-minds. Defaults to yesterday and accepts "today", "last week", "monday", "since 2026-12-01" or any date range. Read-only. Use when the user says youtrack-summary, "what did I do yesterday", "what did I work on last week" or asks for a work or timesheet recap.
---

# YouTrack Summary

List the YouTrack tasks the user worked on from this computer in a time range, in three sections:

1. **Deployed:** what reached which environment.
2. **Worked on:** tasks with commits, uncommitted changes, or a thread that changed something.
3. **Only asked about:** tasks whose threads only answered questions, caught up, investigated or drafted text.

For each task, show the T3 Code threads and the commits pushed, with the branches those commits went to. There are two sources, and both are always used:

- **T3 Code threads**: almost every piece of work has a thread, including work that never produced a commit.
- **Git repositories on this machine**: push history from the reflogs, gathered by `summary.py` in this skill's directory.

Only **work** counts: repositories and T3 projects inside `~/Code/sensory-minds`, including T3 worktrees of those repositories under `~/.t3/worktrees`. Everything else is left out entirely: personal projects, dotfiles and "No project" threads.

## Input

`$ARGUMENTS` is the time range in any wording. An empty argument means **yesterday**. Resolve it to local-time `--since` (inclusive) and `--until` (exclusive) values in the user's time zone, Europe/Berlin unless known otherwise:

| Wording | since | until |
| --- | --- | --- |
| (empty), `yesterday` | yesterday 00:00 | today 00:00 |
| `today` | today 00:00 | tomorrow 00:00 |
| `monday`, `friday`, … | the most recent past such day, never today, 00:00 | the next day 00:00 |
| `this week` | this Monday 00:00 | tomorrow 00:00 |
| `last week` | Monday of the previous week 00:00 | this Monday 00:00 |
| `last N days` | N days before today 00:00 (today counts as one of the N days) | tomorrow 00:00 |
| `2026-12-07`, `7.12.` | that day 00:00 | the next day 00:00 |
| `2026-12-01..2026-12-05`, `1.–5. Dec` | first day 00:00 | the day after the last day 00:00 |
| `since 2026-12-01` | that day 00:00 | tomorrow 00:00 |
| `this morning`, `14:00–18:00` | as stated, `YYYY-MM-DDTHH:MM` | as stated |

"Yesterday" is the literal previous calendar day, even on a Monday. If the user wrote "tasks only" or "only YouTrack", pass `--tasks-only` to `render`. It drops the "No YouTrack task" groups.

Put every file in this session's scratchpad directory when one is listed, otherwise in `${TMPDIR:-/tmp}/youtrack-summary/`. Below, `<dir>` means that directory.

## Steps

1. **Load the tools** in one ToolSearch call if they are deferred:
   `select:mcp__youtrack__get_issue,mcp__t3-code__t3_thread_list,mcp__t3-code__t3_thread_read,mcp__t3-code__t3_project_list`

2. **Scan the repositories:**
   ```sh
   python3 ~/.claude/skills/youtrack-summary/summary.py collect --since <since> --until <until> > <dir>/data.json
   ```
   The JSON contains:
   - `work_root` (`~/Code/sensory-minds`) and `work_folders`, its subfolders;
   - `qualified_repos`: the git repositories there, with `name`, `path` and `worktrees`;
   - `repos`: the user's commits in the range;
   - `dirty`: worktrees with uncommitted changes in files last edited inside the range;
   - `ids`: the task ID candidates in those commits and dirty branches.

   It takes a second or two per day.

3. **Find the threads active in the range.**
   1. **List the threads.** Call `t3_thread_list` with `allProjects: true` and `limit: 100`. The list is sorted by `updatedAt`, newest first. Follow `nextCursor` until the last thread on a page has an `updatedAt` before `since`.
   2. **Pick candidates.** Keep threads with no `parentThreadId` (subagent and delegated threads belong to their parent), `createdAt` before `until` and `updatedAt` at or after `since`.
   3. **Map projects to paths.** Call `t3_project_list`, following `nextCursor`, to map each `projectId` to its `workspaceRoot`.
   4. **Keep only work threads.** A thread is work when its `workspaceRoot` lies inside `work_root`, or its `worktreePath` is one of a qualified repository's `worktrees`. Its `repo` is the first folder below `work_root`, or the qualified repository the worktree belongs to. Drop every other thread without reading it. Also drop runs of overview skills that touch many issues, such as youtrack-inbox and youtrack-summary.
   5. **Check activity.** `updatedAt` also changes when a thread is settled or snoozed, so it is not proof of work. Read each candidate with `t3_thread_read`, newest first, using `limit: 10` and `maxCharsPerItem: 300`, and check `recentRuns[0].requestedAt`:
      - **Before `since`:** the thread was not worked on in the range. Drop it.
      - **Inside the range:** the thread counts.
      - **After `until`:** page back with `beforePosition` set to `earlierPosition`. Keep the thread if a `user_message` with `createdBy: "user"` falls inside the range. Drop it once the items are older than `since`. `/compact` and other system messages do not count.
   6. **Assign each thread one task.** Check these sources in order:
      1. a task ID in the title;
      2. a task ID in `branch`, but **only when the thread has its own `worktreePath`**. Without a worktree, `branch` is only the shared checkout's current branch and is often wrong;
      3. an ID or YouTrack link in the first user message, read with `afterPosition: -1` and `limit: 1`;
      4. an ID that the user's messages or the thread's results in the range clearly point to, such as a report named `hdinf-121-kafka`.

      Otherwise the task is `null`. Never guess a task from the topic alone.
   7. **Classify what the thread did in the range.** Read the thread's items inside the range, paging back with `beforePosition` until the items are older than `since`, using `maxCharsPerItem: 300`. Raise it for single items with `itemId` when a result is cut off before it says what happened.
      - `kind: "changed"`: inside the range the thread committed, pushed, merged, tagged, rebased, edited files, deployed, started a pipeline, ran a migration or changed a server or its config.
      - `kind: "asked"`: it only answered questions, caught up (`catch-up`, `youtrack-continue`), investigated, read logs, reviewed, or drafted comments, messages, diagrams or reports. When in doubt, it is `asked`.
      - `deploys`: every deployment the thread's results in the range report as finished or started, even when the user started the deploy job: `{"env", "what"}`. `env` is the environment the thread names, in lower case (`prod`, `staging`, `dev`); when it names none, the branch or tag whose pipeline deployed. `what` is one short phrase: the release tag or the change, and which apps or clients when several. Add `"task"` only when the deploy belongs to another task than the thread's. Leave out pushes to environment-named branches such as `staging` when nothing else is known about them: the script lists those itself. A pushed tag or a built image whose deploy jobs nobody ran is not a deployment.
   8. **Write `<dir>/threads.json`** as a list of `{"link", "task", "repo", "branch", "worktree", "time", "kind", "deploys"}`:
      - `link`: the thread's `link`, verbatim;
      - `task`: the ID in upper case, or `null`;
      - `repo`: the work folder or repository name from step 4;
      - `branch`: the worktree branch, or `null`;
      - `worktree`: the thread's `worktreePath`, or `null`;
      - `time`: the earliest user message in the range, or the latest run's `requestedAt`, as ISO;
      - `kind` and `deploys`: from sub-step 7.

   With more than about 12 candidates, split the activity checks, task assignment and classification into batches of about 10 for parallel general-purpose subagents. Each subagent loads `t3_thread_read` through ToolSearch, follows sub-steps 5–7 above, read-only, and returns `threads.json` entries.

4. **Resolve titles.** Call `get_issue` with `recentCommentsCount: 0` for every ID in `data.json`'s `ids` and every `task` in `threads.json`, all in parallel. Write `<dir>/titles.json`, mapping each ID to its issue `summary`, or to `null` when `get_issue` finds no issue.

5. **Render** the result and output it verbatim as the reply:
   ```sh
   python3 ~/.claude/skills/youtrack-summary/summary.py render <dir>/data.json <dir>/titles.json --threads <dir>/threads.json [--tasks-only]
   ```
   Add nothing before the list. After it, add at most one line, and only when it changes how to read the list: for example, a thread whose task you could not determine although it clearly was task work.

## What the output means

```
**What you did — Mon 14 Dec 2026** · 3 tasks · 4 threads · 2 commits · 2 deployments

### Deployed

- **prod** · **metzler-website-relaunch-2026** · **No YouTrack task**: v1.0.68 (Node security fix) · [Fix BusyBox Container Vulnerability](t3-thread://…)
- **staging** · **metzler-website-relaunch-2026** · **BMWR-119 — CMS testing | internal feedback**: fix(bmwr-119): keep filters and search when switching between root and all pages

### Worked on

- **metzler-website-relaunch-2026** · **BMWR-119 — CMS testing | internal feedback** · https://agile.sensory-minds.com/issue/BMWR-119
  - thread: [Clarify CMS Testing Feedback](t3-thread://…)
  - `feature/bmwr-119-page-scope-buttons` → `staging`: fix(bmwr-119): keep filters and search when switching between root and all pages
  - `feature/bmwr-119-page-scope-buttons`: uncommitted changes in 2 files _(metzler-bmwr-119)_
- **metzler-website-relaunch-2026** · **No YouTrack task**
  - thread: [Fix BusyBox Container Vulnerability](t3-thread://…)
  - `fix/navigation` → `develop` → `main`: fix(header): ignore hidden nav children when marking the open page

### Only asked about

- **hdplusbusinessengine** · **HDINF-121 — Send service logs to Kafka/Elastic from all HD+ applications** · https://agile.sensory-minds.com/issue/HDINF-121
  - thread: [Centralize HD+ Service Logging](t3-thread://…)
```

- **Sections:** empty ones are left out.
  - **Deployed** lists each environment, then repository and task, with what went out and the threads that report it, production first. It combines the threads' `deploys` with pushes to environment-named branches (`staging`, `stage`, `stg`, `test`, `testing`, `qa`, `uat`, `preprod`, `production`, `prod`, `live`).
  - **Worked on** holds tasks with a commit, uncommitted changes, or a thread of `kind: "changed"`. A task's threads that only asked stay with it here.
  - **Only asked about** holds tasks where every thread only asked and nothing was committed or left uncommitted. Threads without a task are split per repository: changed ones go to Worked on, asking ones here.
- **Task:** comes from the thread, as above. For a commit, it is the first known-project ID in the subject, then the body, then the branch. A thread without a task joins the task of a commit pushed from its worktree branch, if there is one. The ID must exist in YouTrack.
- **Repository first:** every entry starts with its repository in bold. A task belongs to the repository with most of its threads and commits; a thread counts double. Other repositories it touched follow in brackets, and their commit lines name the repository. Repositories with the most tasks come first. Within a repository, tasks are ordered by first activity, and its "No YouTrack task" entry comes last.
- **Threads** come first, as clickable T3 links. **Commits** follow, one line per pushed change, then **uncommitted changes**, one line per worktree: its branch, how many changed files were last edited inside the range, and the worktree folder. Their task comes from an ID in the branch, then from a thread working in that worktree. Deleted files cannot be dated, and files edited again after the range are not counted.
  - **Branches:** every remote branch the commit, or a cherry-pick with the same subject, was pushed to in the range, in push order.
  - **Subject:** verbatim. SHAs and merge commits are omitted.
  - **Author:** only the user's own commits; promotions do not pull in colleagues' work.
- **Status suffix**, for commits made in the range but not pushed in it:
  - _(not pushed)_: only on a local branch;
  - _(pushed later …)_: pushed after the range, at the stated time;
  - _(pushed, no push record)_: on a remote, but this machine has no push record. Either the remote branch was pruned after a merge, or the commit was pushed another way.

## How the repository scan works

`git push` writes an `update by push` entry with a timestamp into the remote-tracking ref's reflog. For an existing branch, the pushed commits are `old..new`, minus any commit a base branch (`main`, `master`, `develop`, `development`, `dev`) already contained just before the push; merging or rebasing `develop` into a feature branch therefore re-reports nothing, and releasing commits already on `develop` to `main` adds nothing either, while merging feature commits into `develop` still counts. For a new branch, they are the commits that no other remote ref contained just before the push; each ref's earlier value comes from its own reflog. Commits made in the range come from the HEAD reflogs of the main checkout and every worktree. Amended and rebased-away commits are skipped. Uncommitted changes come from `git --no-optional-locks status` in every worktree, which leaves the index untouched, and the files' modification times. A repository counts when its main checkout lies in `~/Code/sensory-minds`; T3 worktrees are resolved to their main checkout first.

## Rules

- **Read-only.** Do not run `git fetch`, `git pull`, `git gc`, `git reflog expire` or anything else that changes a repository. Pruning a remote-tracking branch deletes its push history. Do not write to YouTrack. Do not send messages to, settle or snooze threads.
- Never edit `summary.py` or reformat its output during a run. Report a script failure in one line with the error.
- Work without both a thread and a commit, such as YouTrack comments written in the browser, does not appear. Say so only if the user asks why a task is missing.
