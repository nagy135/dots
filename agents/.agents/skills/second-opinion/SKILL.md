---
name: second-opinion
description: Get independent, read-only reviews from Opus 5.5 and GPT-6.3 Astra when the user asks for a second opinion on a diagnosis, assumptions, findings, or whether a change solves the issue.
---

# Second opinion

## Brief both reviewers

State the original problem, expected behavior, and the specific claims to check. Give both reviewers the same evidence, including relevant logs, tests, and the exact code changes or worktree path and revision. Distinguish observations from assumptions. If there is no patch yet, review the reasoning on its own.

Spawn two independent reviewers in parallel under the host's delegation rules. Set high reasoning explicitly for each. In T3 Code, use the following delegation settings.

| Reviewer | `target.model` | `target.options` |
| --- | --- | --- |
| Claude Opus 5.5 | `claude-opus-5-5` | `{"effort":"high"}` |
| GPT-6.3 Astra | `gpt-6.3-astra` | `{"reasoningEffort":"high"}` |

Include the instructions below in both briefs. Keep the reviews independent until both return. If a requested model or setting is unavailable, disclose the gap and label any partial review. Do not silently substitute another reviewer.

## Instructions for each reviewer

Work read-only. Check whether the evidence supports the diagnosis and assumptions, whether the change fixes the original failure, and whether it introduces a likely regression in the affected behavior. Trace a realistic input through the relevant code or test the claim against the supplied evidence. Stay within that scope.

Look first for the most serious failures that could realistically occur, including issues that would score 9 or 10. Follow the evidence and score each finding on the full 0–10 scale based on relevance, likelihood in actual use, and impact. A 10 means merging would break the application as a whole. A 9 means a critical failure such as data loss or a broken core workflow. A 7–8 means a likely, consequential mistake. A 0 is irrelevant.

Use 7 only as the reporting threshold. Report every finding scoring 7–10, highest first. Omit unrelated defects, improbable hypotheticals, style preferences, and nitpicks. Below 7, include only **optional** suggestions with a concrete benefit and a simple local fix that adds little or no code or complexity. A cheap edit alone is insufficient.

Return a verdict on each claim (supported, contradicted, or uncertain), the evidence checked, and any material gaps. For each finding or optional suggestion, give the score, source location or evidence, likely trigger, consequence, and smallest sound fix. Say when nothing qualifies.

## Summarize for the user

Lead with whether the diagnosis holds and the issue appears solved. Identify what remains uncertain. Check the reports against the evidence, merge duplicates, retain findings raised by only one reviewer, and explain material disagreements. Keep individual scores visible.

Use one numbered table, highest priority first, with optional suggestions last. Use a dash when a reviewer did not raise an item. If nothing qualifies, say so and skip the table.

| # | Priority | Finding and evidence | Trigger and impact | Opus /10 | Astra /10 | Smallest fix |
| --- | --- | --- | --- | --- | --- | --- |

Leave all changes to the user’s decision. If there are rows, ask which numbers to implement and stop. Apply nothing during the review, including optional fixes.
