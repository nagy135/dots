---
name: catch-up
description: Rebase the current branch on its latest base and briefly explain why this thread exists, PR or MR readiness, blockers and one recommended next step. Use when asked to catch up on a development thread or branch and bring it up to date. Skip for read-only summaries.
---

# Catch Up

Use the current thread and checkout by default. Recover the original problem, the last decision and any unfinished work from the conversation. Check those against the actual changes and live review before answering.

## Bring the branch up to date

1. Read the repo instructions. Check `git status --short --branch`, the current branch, upstream and remotes. Record the starting HEAD. Run `git fetch origin` on every catch-up.
2. Find the GitHub PR or GitLab MR from the thread or by source repository and branch. Verify the match. Use its actual target, including a parent branch in a stack. Without a request, use the branch this work started from when known, then the repo integration branch (usually `origin/develop`), then the verified origin default (e.g. `origin/main` or `origin/master`). For a fork, fetch the base from the target repository. Set `$base` to the freshly fetched tip of that branch.
3. If the fetch failed, the target is ambiguous, HEAD is detached, the checkout is dirty or another Git operation is active, leave the checkout alone and continue the briefing. Never reset, stash or switch away from the user's work. Check the published source branch separately. If it advanced, fast-forward with `git merge --ff-only "$source"` using the matching remote ref. If it has diverged, check for equivalent patches from a previous rebase and pause the update if remote work would be missed.
4. Check `git rev-list --left-right --count "$base...HEAD"` (behind, ahead). If behind, run `git rebase --no-autostash --no-update-refs "$base"` on the feature branch. Preserve intentional merge commits with `--rebase-merges`. On the base branch itself, only fast-forward to its remote counterpart. If a rebase conflicts, record the affected paths, abort only the rebase you started and verify the pre-rebase HEAD and working tree were restored.
5. Recheck status and the counts. Only report up to date when the first count is zero. Compare HEAD with the published head and flag unpublished changes. Continue the briefing even if the update was blocked.

## Check PR or MR status

Inspect the branch-only commits and `git diff "$base...HEAD"` to see what changed locally. Keep all PR/MR access read-only. Read the description and all pages of reviews, general comments and unresolved inline discussions. Check outstanding requests against the latest changes. Mention feedback only when it affects readiness, remaining work or the next decision. Skip comment summaries.

For the published head, check draft/open/closed/merged state, conflicts, required checks, approvals, outstanding change requests and any merge restrictions. A clean local rebase leaves the published PR unchanged. Call it ready only when the host confirms the merge requirements are met. Distinguish no matching PR from unavailable data and name any material unknown.

## Identify the YouTrack task

Look for YouTrack links or issue IDs in the conversation, branch name, branch-only commits and PR/MR title and description. Check that the task matches the work. Use read-only YouTrack lookups if needed and available. If the evidence is missing or ambiguous, continue without guessing.

## Brief the user

Keep these four sections short. Skip the activity log.

1. **Problem** — One sentence stating what prompted this thread and why it still matters, or what resolved it. On the next line, give the bare YouTrack URL (use `https://agile.sensory-minds.com/issue/<ID>` for a Sensory issue ID) or say “The related YouTrack task is unknown.”
2. **Current state** — Say what is done, which base was used and whether the local branch is current. If there is a PR/MR, link it and explain whether it has conflicts and whether it is ready to merge. Give the decisive facts about checks, approvals and restrictions.
3. **What's left** — Use separate bullets for **Blockers** and **Remaining work**. Name concrete tasks or decisions. Say “None” where verified. Keep optional suggestions out of blockers.
4. **Next step** — End with exactly one line under this heading. Start the line with the matching icon and bold the key message.

   - ✅ **Done. Nothing left to do.** — Use this exact wording only when the goal is complete and nothing remains pending.
   - ⏳ **Waiting. No action needed from you.** — Use this wording when progress depends on someone else or a pending check and the user has nothing to do now. Append a short sentence naming who or what is pending.
   - 👉 **Fix the failing integration test** before requesting another review. — Adapt this example to the one concrete action or decision the user should take now. Name the file, check, reviewer or choice when useful.

Stop after that line. Do not draft or post comments, reply to or resolve threads, push, merge a request or start implementing the next step as part of catching up.
