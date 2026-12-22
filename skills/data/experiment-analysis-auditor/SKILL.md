---
name: experiment-analysis-auditor
description: "Audits experiment assignment, sample-ratio health, exclusions, predeclared metrics, uncertainty, and confounding, and verifies supplied computations without inventing significance. Use when an A/B or controlled-test readout needs a confirmatory or exploratory review. Do not use for test design, sample-size planning, go/no-go business decisions, or pure prediction modeling."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "experiment-audit,sample-ratio,uncertainty,predeclared-metrics,confounding"
  status: "VERIFIED"
---

# Experiment Analysis Auditor

Audit experiment validity, assignment balance, exclusions, uncertainty, and predeclared metrics without inventing statistical significance. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Assignment counts, randomization plan, and analysis population
- Predeclared primary and secondary metrics
- Outcome counts or supplied estimates with uncertainty and p-values
- Exclusion log and baseline balance variables

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Confirm assigned unit, randomization plan, analysis population, and predeclared primary metric before reading outcomes.
2. Recompute arm counts and check sample-ratio mismatch against the planned split; investigate logging or assignment before interpreting effects.
3. Apply exclusions only if predeclared and balanced; label post-outcome exclusions or metric switches exploratory.
4. Verify conversion rates, lift, uncertainty intervals, and supplied p-values from counts; do not rely on reported significance claims.
5. Check baseline balance and confounding variables such as device, geography, or tenure; note whether adjustment was pre-specified.
6. Report effect with uncertainty and decision status; avoid win claims unless predeclared analysis supports them.

## STOP and escalation

- Assignment counts, primary metric, and uncertainty checks are complete; report descriptive result even if sample-ratio issue remains, with caveat.
- If sample-ratio mismatch or confounding is unresolved, deliver a provisional readout and explicit blocking issue rather than a causal claim.
- No go/no-go business recommendation unless the analysis is confirmatory.

## Output contract

- Assignment and sample-ratio check
- Primary metric estimate with confidence interval and verification
- Exclusions and confounding audit notes
- Interpretation status: confirmatory, exploratory, or blocked

## Degraded-mode fallback

- If raw counts are missing, audit the reported statistics and flag untestable claims.
- If the primary metric was not predeclared, treat all outcomes as exploratory.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
