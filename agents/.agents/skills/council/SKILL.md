---
name: council
description: Run a seven-reviewer code council on the current branch or worktree. Use when asked to do council, optionally with a minimum score such as "do council 7".
---

# Council

Run a read-only review. `do council` shows scores above 8. An explicit cutoff from 0 to 10 is inclusive, as in `do council 7` or `$council 7`.

## Scope

Review staged, unstaged, and non-ignored untracked changes against HEAD, or the empty tree if HEAD is unborn. On a feature branch, also review the cumulative diff from the merge base to HEAD. Prefer the user-specified or PR base, then the default branch. If the scope is empty or the feature base is unknown, report it and stop.

Give every reviewer the same worktree path, commit IDs, change layers, and task context. Verify HEAD and local content before scoring and reporting. Report a blocker if the snapshot changed.

## Review

Spawn three `claude-opus-5-6`, one `claude-fable-5-2`, and three `gpt-6.3-astra` reviewers under the host's delegation rules. Each independently reviews the entire scope in the shared worktree and returns concrete findings with file and line, trigger, impact, relevance, and a proposed fix.

Merge duplicates into one anonymous table with stable row IDs. Keep unique findings and material disagreements. If the table is empty, report the outcome.

## Score and report

Send the full table and scope to all seven reviewers. For T3 delegated re-checks, start fresh tasks with the same model lineup. Ask for one independent integer score from 0 to 10 and a brief reason per row. Weigh impact, strength of evidence, and relevance to the reviewed changes. Give unrelated findings low scores.

Require all seven scores per row. Retry missing results once with the same model and report any remaining blocker.

Average the seven scores equally and apply the cutoff before rounding. State the scope and cutoff. Show only passing rows in a table, highest score first, with score, location, impact, and proposed fix. Say if none pass.
