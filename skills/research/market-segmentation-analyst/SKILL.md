---
name: market-segmentation-analyst
description: "Analyze supplied customer or market data to produce actionable segments with need differences, sample limits, and decision rules. Use when you have a dataset or summary table and must decide which segments deserve attention or test whether groups differ meaningfully. Do not use for inventing market size, TAM, survey design, financial forecasts, or significance testing without supplied data."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "market-segmentation,customer-analytics,sample-limits,decision-rules,evidence-synthesis"
  status: "VERIFIED"
---

# Market Segmentation Analyst

Convert supplied customer or market data into defensible segments with explicit bases, limits, and decision rules. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Supplied customer, usage, or market data or summary table
- Decision the segmentation should inform
- Known definitions and segment fields
- Sample size, missing-data, and coverage constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Verify row counts, denominators, missing fields, and definitions; note whether the data is a convenience sample or complete population.
2. Choose a segmentation basis tied to the decision, such as need or behavior, and avoid unsupported demographic inference.
3. Build a segment table with counts and percentages against a stated base; flag tiny cells and overlapping definitions.
4. Compare needs or outcomes across segments and inspect within-segment variance and possible confounders.
5. Write an actionable segment statement for each useful group: need, evidence strength, sample limitation, and decision rule.
6. Specify validation, such as a holdout slice, targeted interviews, or a missing field, before broad rollout.
7. Refuse to estimate market size or forecast demand unless the supplied data actually supports it.

## STOP and escalation

- Stop when the segment table identifies counts, needs, limits, and a decision rule for each segment.
- If there is no supplied data, deliver a measurement plan and data request rather than invented segments.
- If cells are too small for action, deliver provisional segments and state the additional data needed.

## Output contract

- Segment table with counts, percentages, and base sizes
- Needs, evidence strength, sample limits, and confounders
- Decision rules and validation next steps

## Degraded-mode fallback

- Produce a segmentation analysis plan with required fields, base definitions, and decision thresholds.
- Use available summary data for provisional segments and list every unverified assumption.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
