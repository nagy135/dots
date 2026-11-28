---
name: review-changes
description: Review recent code changes on demand. Use when asked to review current work, the last few commits, or a named commit or range.
---

# Review changes

Produce a read-only code review. Start when asked for a review. A request to commit or push alone does not invoke this skill.

## Select the snapshot

- Honor the requested scope. For example, review the index for "staged only" and committed snapshots for "last 3 commits" or an explicit range. Include working-tree changes in a commit review only if requested.
- By default, inspect the net tracked diff against HEAD along with relevant untracked files. Check Git status and inspect staged and unstaged diffs separately when partial staging obscures the change. If the working tree is clean, review the latest commit. In a repository with no HEAD, review staged and relevant untracked content as initial additions.
- For the last N commits, inspect the cumulative change from before the oldest selected commit to the selected tip. Use an empty baseline if the selection includes the root commit. Inspect individual commits when their sequence matters. State the actual scope and flag any ambiguity that affects it.
- For a historical review, read callers, config and tests at the reviewed revision. Run checks when useful and feasible. If the available test run includes other changes, identify the snapshot it actually checked.

## Follow the change

Read the diff, then trace the affected entry points, callers, data flow, configuration and tests. When a contract changes, search for all consumers, including ones outside the changed files. Check the intended behavior against the task, tests or documented contract where available. Attribute findings to the reviewed change and inspect the base when that attribution is unclear.

Prioritize correctness, security and data integrity, behavior under expected load, missing regression coverage, performance, and unnecessary complexity. Look for a specific input, failure, retry or concurrency condition. For simplifications, name the reusable code, redundant dependency, or removable abstraction and verify its usages. Preserve validation, failure handling and accessibility. Raise missing tests for concrete regression risks.

## Report

State the scope. List findings in impact order and number them for follow-up. For each finding, give the file and line, triggering condition, consequence and smallest sound fix. Tie performance and scale findings to the workload the code is expected to handle. Omit speculative and style-only findings.

Close with the items to address first, the checks actually run and any material verification gaps. If there are no findings, state what you reviewed and verified. Keep source files, the Git index and refs untouched.
