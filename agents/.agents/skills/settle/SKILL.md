---
name: settle
description: Commit conversation work, push to origin, and settle the current T3 Code thread only when the worktree is clean. Use only when explicitly invoked.
disable-model-invocation: true
---

# Settle

Start only when explicitly invoked as `$settle` or `/settle`. This authorizes
the workflow without routine confirmation. Editing the skill does not invoke it.

1. Inspect the conversation, repository instructions, changes, and unpushed
   commits. Commit everything we worked on in this thread. Exclude unrelated
   work, including staged changes and commits; preserve its staged/unstaged state.
   Select files or hunks explicitly. Ask if ownership is unclear.
2. Choose `origin/develop` or `origin/main` from repository context, honoring an
   explicit user or repository destination. Ask if unclear.
3. Run relevant tests if available, unless they already passed for the current
   changes. Inspect recent commits with authors and follow Viktor's Conventional
   Commit style. Skip empty commits.
4. Integrate and push only our work to the chosen destination without force,
   preserving concurrent work. Verify the commits reached `origin`. Report
   blockers and leave the thread active if delivery is incomplete.
5. After committing and checking delivery, inspect the original
   worktree with `git status --porcelain=v1 --untracked-files=all --ignore-submodules=none`.
   Settle only when delivery is verified and the status check succeeds with no
   output. Report a failed status check and leave the thread active. If changes
   remain, leave the thread active and end the turn with a cleanup summary.
   Group changes worth keeping into proposed commits with their files or hunks.
   List anything that should be removed and flag anything whose disposition is
   unclear. Account for staged, unstaged, and untracked changes. Leave these
   changes untouched.
6. Call T3 Code's `t3_thread_organize` with `{"action":"settle"}` and no
   `threadId`. Settlement takes effect when the turn ends. If unavailable or
   failed, say so.
7. Report commit SHA(s), destination, and settlement status.

If the user follows up by asking to commit and push after the cleanup summary,
resume this workflow with the approved changes. Get explicit approval for any
proposed removals. After verifying the push, recheck the original worktree. If
it is clean, settle without a second `$settle` invocation or confirmation. If
changes remain, leave the thread active and report the updated cleanup plan.
