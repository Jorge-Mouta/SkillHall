---
name: slo-budget-planner
description: "Plan service-level objectives for a named user journey from supplied event definitions and counts. Use when defining valid-event denominators, success thresholds, windows, error budgets, and error-budget action policies. Do not use for monitoring implementation, incident root-cause analysis, or inventing traffic, latency, or reliability numbers."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "slo-planning,error-budget,service-level-objectives,reliability-policy,metrics-design"
  status: "VERIFIED"
---

# Slo Budget Planner

Turn supplied journey facts into a concrete SLO, error budget, and action policy without fabricating values. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Named user journey and success definition
- Supplied valid-event, success, failure, retry, and exclusion counts
- Target threshold, window, and any action-policy constraints
- Known telemetry gaps or unresolved definitions

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Name the journey and define valid events, including any supplied exclusions and why they are excluded.
2. State the success predicate and measurement window; flag missing definitions as unresolved rather than filling them in.
3. Verify counts reconcile: retain denominator, successes, failures, and exclusions; mark unknown totals.
4. Compute error budget only from supplied counts and threshold, showing the formula and arithmetic.
5. Compare consumed and remaining budget; classify state under the supplied action policy, if any.
6. Check retries, duplicate events, and excluded events for double-counting; record assumptions.
7. Return the SLO plan with provisional fields clearly marked and no invented targets or traffic figures.

## STOP and escalation

- Stop and return a provisional template if counts, denominator, target, or window are missing; do not invent values.
- Stop the calculation if supplied counts conflict or overlap without a documented exclusion rule.
- Do not continue into monitoring implementation or incident investigation; hand those off.

## Output contract

- A journey/SLI table naming valid events, exclusions, success predicate, threshold, and window.
- Error-budget arithmetic with consumed and remaining values, or an explicit unresolved formula.
- An action policy or state classification tied only to supplied thresholds.
- A short list of assumptions and missing inputs.

## Degraded-mode fallback

- Provide a parameterized SLO worksheet with formulas and unresolved fields for the journey.
- Ask only for the minimum counts, target, and window needed to complete the budget arithmetic.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Craft or technical reference

[Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/) — user journeys, indicators and error budgets.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
