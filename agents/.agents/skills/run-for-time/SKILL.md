---
name: run-for-time
description: Use when the user asks to keep working and iterating for a full duration, e.g. $run-for-time 2h. Delegate discovery of 10 improvements and implement the top 5 each round. Skip for estimates, time limits alone, timers and passive monitoring.
---

# Run for time

`$run-for-time <time> [task]` takes a duration first, such as `2h`, `45m` or `1h30m`. Read it from the invocation or `$ARGUMENTS`. Accept an explicit duration in prose too. With just a duration, continue the current thread's objective, even if the previous turn reported it complete. Preserve the user's constraints and definition of success. Ask for any missing objective or missing, ambiguous or nonpositive duration before starting. Never infer a new duration from a past run.

## Set one deadline

Read the clock. Add the duration to the invocation time and tell the user the objective and local finish time, including the date if it crosses midnight. Keep the absolute deadline, current round, outstanding assignments and verification state through handoffs and compaction. Check the clock before dispatching work, after each return and before wrapping up. Never restart the clock between rounds. Give every delegate a cutoff inside the same window.

Work for the full window. Complete and verify the original request first. Delegate independent implementation, investigation and testing whenever possible, including during this initial work. If the deliverable is already complete, begin the first review immediately.

## Repeat until the deadline

1. **Delegate discovery.** Assign a fresh read-only review agent each round. Prefer a different model from the main agent when available and permitted. Give the reviewer the goal, constraints and access to the latest integrated result, including uncommitted changes. Ask for 10 distinct, actionable improvements ranked by impact on the user's goal. Require evidence, expected benefit and a way to verify each one. The main agent must never generate the candidate list. If fewer than 10 survive validation, have a delegate examine another relevant scenario or use fresh test results. Never pad the list or count completed work again.
2. **Choose five.** Validate the findings and select the five most important viable improvements. Prioritize unmet requirements, regressions and user-visible impact. Replace duplicates, out-of-scope or blocked items with the next strongest findings. If fewer than five genuine candidates remain, use those and tell the user why.
3. **Delegate the changes.** Give workers clear ownership, acceptance checks and a cutoff that leaves time to integrate and verify. Run independent assignments in parallel and sequence overlapping edits. The main agent coordinates, handles work that cannot be split and integrates the results. Workers return their changes and evidence without starting their own rounds.
4. **Verify the whole batch.** Check the combined result against the goal, run relevant tests and fix regressions. Resolve failed assignments or replace them from the ranked list. Start the next review only after all selected changes are applied and verified. Give the next reviewer the updated result for a fresh set of 10.

If discovery is unavailable, retry with an available delegate. Meanwhile, continue useful checks against the original requirements and finish any already selected work. If reviews find nothing worthwhile, use the remaining time for deeper validation and give delegates the new evidence. Avoid idle waits, cosmetic churn and scope expansion. Report a genuine blocker if no authorized work can continue.

## Finish

Reserve time inside the window for final verification and delivery. If a full round no longer fits, complete only the highest-ranked changes that can be verified in time. Keep checking the result through the deadline. Stop on user cancellation, respect any revised deadline and leave no workers running past the cutoff. Report elapsed time, completed rounds, verified outcomes and any unfinished work or blockers. Never claim time or checks that did not actually run.
