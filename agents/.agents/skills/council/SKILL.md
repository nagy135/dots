---
name: council
description: Run a seven-reviewer code council on the current branch or worktree. Use when asked to do council, optionally with a minimum score such as "do council 7".
---

# Council

Run a read-only review in two rounds. Accept `do council`, `do council <score>`, or `$council` with the same optional score. An explicit score must be a number from 0 to 10 and is inclusive. With no score, show findings strictly above 8. If the argument is invalid, explain the accepted range before starting the review.

## Set the review scope

- On a feature branch, honor a base specified by the user or already established for this work, such as the base of its pull request. Otherwise use the repository's default branch. Resolve the base and HEAD to commit IDs and review the cumulative diff from their merge base to HEAD, plus local staged, unstaged, and non-ignored untracked changes in the current worktree. A feature branch's tracking ref for the same branch is not its base.
- On the default branch or an otherwise non-feature checkout, review the staged, unstaged, and non-ignored untracked changes against HEAD. With no HEAD, use the empty tree as the baseline and still inspect all three layers. If a feature base cannot be established, report that scope blocker before launching reviewers.
- Give every reviewer the same absolute worktree path, commit IDs, change layers, and task context. Use the actual worktree so reviewers see local files. Record HEAD and a fingerprint of the staged diff, unstaged diff, and untracked paths and contents at the start. Check them before scoring and before reporting so both rounds assess the same inputs. If there are no changes in scope, report that and stop.

## Round 1 — Independent review

Spawn seven independent reviewers. Each reviews the entire scope.

| Reviewer IDs | Model | Model ID |
| --- | --- | --- |
| O1, O2, O3 | Claude Opus 5.5 | `claude-opus-5-5` |
| F1 | Claude Fable 5.2 | `claude-fable-5-2` |
| S1, S2, S3 | GPT-6.2 Sol | `gpt-6.2-sol` |

- Use the host's native delegation for supported same-provider reviewers and its cross-provider delegation for the others. In T3 Code, call `orchestrator_capabilities` before the first `delegate_task`, use the exact available provider and model IDs, and follow each delegated task's `next`. Use the shared checkout and instruct children to use the supplied worktree path. Run as many reviewers concurrently as the host permits and queue the rest. Pass progress metadata to children as required by `progress-notifier`, with a distinct card name for each task.
- Give each reviewer a self-contained brief. Ask them to trace affected behavior and return concrete findings with file and line, triggering condition, consequence, fix, and evidence tying the issue to the reviewed changes. Ask them to flag pre-existing issues they happen to find as such. Require an explicit result when they find nothing. Keep reviewers' findings private from one another until round 2. Tell reviewers to leave the workspace and remote services untouched and to run no further delegates.
- Once all seven reviews return, combine duplicates that describe the same underlying problem. Keep distinct problems as separate rows and retain findings raised by only one reviewer. Produce one table with stable finding IDs, location, issue and consequence, evidence of relevance to the change, and proposed fix. Preserve material disagreements about the evidence. Omit reviewer identities, report counts, and any tentative scores from the table. If the table is empty, skip scoring and report the scope and outcome.

## Round 2 — Score every row

- Send the same complete table and scope to all seven reviewer IDs, including the reviewer who raised each finding. Keep other reviewers' scores private. Reuse reviewers when the host supports follow-up. For T3 delegated re-checks, start a fresh `delegate_task` with the same exact model for each reviewer ID, supplying the full table and original scope.
- Ask each reviewer for one integer score from 0 to 10 and a short reason for every finding ID. Score the urgency of fixing the issue **as part of this change**, weighing both impact and evidence that the change introduced, worsened, or exposed it. Use this scale:

  | Score | Meaning |
  | --- | --- |
  | 0–2 | Unsupported, incidental, or pre-existing with no material connection to the change |
  | 3–5 | Weakly related or minor impact |
  | 6–7 | Credible, related issue with limited impact or a practical workaround |
  | 8 | Substantial issue with a clear link to the change |
  | 9–10 | Severe regression or release blocker directly attributable to the change |

- Validate one score per reviewer per row. If a task fails or returns an incomplete result, try once to recover the result with the same exact model. If the full panel is unavailable, the worktree changes during review, or votes remain missing, report the blocker and coverage. Final council scores require all seven votes, with no model substitutions.

## Report

For each row, use the arithmetic mean of the seven scores, weighted equally. Apply the cutoff to the unrounded mean, then sort passing rows by descending score. Show only passing findings in a table with score out of 10, file and line, issue and impact, and proposed fix. State the reviewed scope and cutoff. If none pass, say so without displaying the filtered findings. Fixes require a separate request.
