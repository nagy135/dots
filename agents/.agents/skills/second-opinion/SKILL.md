---
name: second-opinion
description: Get two independent reviews when asked for a second opinion on findings, assumptions, or a proposed fix.
---

# Second opinion

Spawn two independent, read-only reviewers in parallel with high reasoning. In T3 Code, set `target.model` and `target.options` as follows.

- Opus 5.5 — `claude-opus-5-5` with `{"effort":"high"}`
- GPT-6.3 Astra — `gpt-6.3-astra` with `{"reasoningEffort":"high"}`

Disclose unavailable settings or missing reviews. Never silently substitute models. Give both the same problem, expected behavior, claims, evidence, exact diff if available, and instructions below.

## Reviewer instructions

Check the diagnosis and assumptions against the evidence. If there’s a patch, trace the original failure through it and check for likely regressions. Mark each claim supported, contradicted, or uncertain. Cite evidence and gaps.

**Look first for realistic failures that would score 9 or 10.** Score by relevance, likelihood, and impact from 0 (irrelevant) to 10 (application-wide failure). A 9 means critical harm such as data loss. A 7–8 means a likely, consequential mistake.

Use 7 only as the reporting threshold. Report every 7–10 finding with its score, evidence, trigger, impact, and smallest fix. Skip unrelated issues, unlikely scenarios, and nitpicks. Below 7, include only optional improvements with clear benefits and minimal added code or complexity.

## User report

Lead with whether the diagnosis holds and the fix works. Verify both reports, explain disagreements, and merge duplicates. Keep unique findings.

Use one numbered table with each finding, evidence, trigger, impact, separate Opus and Astra scores, and smallest fix. Sort highest first, optional items last. If nothing qualifies, say so and stop.

Ask which rows to implement. Stop without making changes.
