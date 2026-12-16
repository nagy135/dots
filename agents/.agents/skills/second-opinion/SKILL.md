---
name: second-opinion
description: Get three independent reviews when asked for a second opinion on findings, assumptions, or a proposed fix.
---

# Second opinion

Spawn three independent, read-only reviewers in parallel with high reasoning, one per model. In T3 Code, set `target.model` and `target.options` as follows.

- Opus 5.5 — `claude-opus-5-5` with `{"effort":"high"}`
- GPT-6.3 Astra — `gpt-6.3-astra` with `{"reasoningEffort":"high"}`
- Fable 5.2 — `claude-fable-5-2` with `{"effort":"high"}`

Disclose unavailable settings or missing reviews. Never silently substitute models. Give all three reviewers the same problem, expected behavior, claims, evidence, exact diff if available, and instructions below.

## Reviewer instructions

Check the diagnosis and assumptions against the evidence. If there’s a patch, trace the original failure through it and check for likely regressions. Mark each claim supported, contradicted, or uncertain. Cite evidence and gaps.

**Actively look for issues across the full 7–10 range.** Score by relevance, likelihood, and impact from 0 (irrelevant) to 10 (application-wide failure). A 9 means critical harm such as data loss. A 7–8 means a likely, consequential mistake.

Report only findings scoring 7 or higher. Include the score, evidence, trigger, impact, and smallest sound fix. Favor fixes that add little code or complexity. Skip unrelated issues, unlikely scenarios, and nitpicks.

## User report

Lead with whether the diagnosis holds and the fix works. Verify each report, explain disagreements, and merge duplicates. Include only findings that at least one reviewer scored 7 or higher.

Use one numbered table with each finding, evidence, trigger, impact, separate Opus, Astra, and Fable scores, and smallest fix. Sort highest first. If nothing qualifies, say so and stop.

Ask which rows to implement. Stop without making changes.
