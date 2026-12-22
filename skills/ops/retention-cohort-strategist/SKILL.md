---
name: retention-cohort-strategist
description: "Use supplied cohort retention data to define segments, form retention experiments, and choose honest success and guardrail metrics without claiming causation or forecasting revenue from correlation. Use when a team has a retention table and needs testable next steps. Do not use for causal lift estimates, churn prediction, revenue forecasting, onboarding planning, or sales pipeline design."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "retention-analysis,cohort-analysis,experiment-design,guardrail-metrics,segmentation"
  status: "VERIFIED"
---

# Retention Cohort Strategist

Convert supplied cohort retention data into testable retention experiments with honest metrics and explicit limits. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Cohort retention table with definitions, denominators, and observation windows
- Available segment fields and business constraints for experiments
- Guardrail and success metric definitions if already agreed
- Supplied constraints on experiment capacity, traffic, or time

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Validate the supplied table: cohort unit, retention definition, observation window, denominators, and missing cohorts; do not fill gaps with assumptions.
2. Describe observed patterns by cohort age and segment, showing absolute counts and percentages; label every pattern associational, not causal.
3. State competing explanations and data limits, including seasonality, mix shifts, and small denominators; avoid revenue or churn predictions from correlation.
4. Choose one or two segments and one to three experiment hypotheses with a concrete behavior change, eligible population, and exposure rule.
5. Define primary success metric, guardrail metrics, minimum detectable difference only if supplied, and decision rule; if power inputs are absent, say sample and time are provisional.
6. Design verification: pre-register event definitions, compare treatment and control on the same cohort window, check guardrails and novelty effects, and record inconclusive results.
7. Return an experiment backlog and a data request list for gaps; if only one cohort exists, mark all inference provisional.

## STOP and escalation

- Stop once experiments have explicit populations, success and guardrail metrics, and verification rules, or when data gaps are listed as provisional.
- Stop if asked to prove causation, predict churn, or forecast revenue from cohort correlation; provide an associational readout and experiment plan instead.
- If cohort data has no denominators or definitions, stop and request a minimal fixed table rather than decode ambiguous numbers.

## Output contract

- Validated cohort readout with observed counts, percentages, and limits
- Experiment cards with hypothesis, population, exposure, success metric, guardrails, decision rule
- Data gaps and provisional sample or time notes
- Associational-only statement with no causal or revenue forecast

## Degraded-mode fallback

- Provide a hypothesis-only experiment backlog with required data fields and no numeric claims.
- Summarize patterns at cohort level only and flag missing segment or guardrail data.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
