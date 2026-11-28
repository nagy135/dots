---
name: audit-codebase
description: Audit an entire codebase for correctness, security, reliability, test gaps, performance, and unnecessary complexity. Use when asked to audit a repository or review a complete subsystem.
---

# Audit the codebase

Produce a read-only, prioritized audit of the whole repository by default. Honor an explicitly requested package or subsystem.

## Map the repository

- Inventory first-party packages and subsystems, including build and CI configuration, deployment, migrations, and tests. State the revision and whether the snapshot includes local changes. Identify generated or vendored content and review relevant integration points.
- Read entry points and trace major flows end to end, from input and authorization through storage, output and failure recovery. Use deployment config and documentation to establish expected load and state any assumption that affects a finding.
- Give each first-party area an initial pass. Then inspect the paths with the largest consequences in more depth, including data mutations, shared state, authentication, external inputs, jobs, and migrations where present. Track which areas were read in depth, sampled, or left unreviewed. Cross-check contracts between subsystems.

## Verify findings

Prioritize correctness, security and data integrity, behavior under expected load, missing regression coverage, performance, and unnecessary complexity. Trace the relevant path and confirm the condition that causes the problem. Run existing checks when they can validate a material claim. Record which checks ran and any gaps.

For simplifications, identify concrete duplication, unused code, unnecessary dependencies or needless indirection. Before calling something unused, check public exports, config, tests, fixtures, and dynamic references. Prefer fixes that reuse existing behavior and preserve validation, failure handling and accessibility.

## Report

Summarize what the codebase does and any workload assumptions. Number findings in impact order. Give each finding a file and line, the condition that exposes the problem, its consequence and the smallest sound fix. Call out cross-cutting causes once and link representative locations.

End with what to fix first, checks run, and a compact coverage summary by subsystem. State any verification gaps and distinguish a repo-wide inventory from paths actually inspected in depth. Keep source files and repository state untouched.
