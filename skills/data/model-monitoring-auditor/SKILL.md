---
name: model-monitoring-auditor
description: "Reviews a deployed model's monitoring specification for signal definitions, drift detection, delayed-label handling, slice coverage, alarms, and response thresholds. Use when auditing an existing monitoring plan or alert rule set before launch or during periodic review. Do not use for evaluating model accuracy on new data, auditing training pipelines, monitoring infrastructure uptime, or building the monitoring implementation."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "model-monitoring,drift-review,delayed-labels,slice-analysis,alarm-thresholds"
  status: "VERIFIED"
---

# Model Monitoring Auditor

Find concrete monitoring blind spots and unsafe alert semantics without asserting unmeasured accuracy. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Monitoring specification or dashboard metric definitions
- Label arrival cadence, source, and finalization rules
- Slice definitions, traffic mix, and minimum-support expectations
- Alarm thresholds, aggregation windows, owners, and response procedures

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Map every metric to its definition, data source, aggregation window, denominator, and update cadence; mark undefined or proxy metrics.
2. Classify drift signals as input drift, prediction drift, or label drift, and record the reference population and whether comparisons are time-aware.
3. Trace delayed-label paths: expected delay, provisional versus finalized cohorts, and how alarms avoid mixing them.
4. Inventory slices and check whether low-volume groups suppress or inflate alarms; require minimum support and explicit missing-slice handling.
5. Test each threshold against false-alarm and missed-alert behavior using supplied history; if history is absent, label thresholds provisional and require a shadow period.
6. Check the response mapping for severity, owner, escalation, and rollback or retrain triggers; flag accuracy claims that lack label evidence.

## STOP and escalation

- Some metric definitions are missing: return an audit with a gap list and provisional threshold guidance rather than blocking.
- No label history is supplied: mark accuracy and threshold-calibration claims unverified.
- Slice volumes are low or unknown: flag minimum-support risk instead of assuming the slices are adequately monitored.

## Output contract

- Signal-by-signal audit table with defect, evidence, and severity
- Drift and delayed-label handling verdicts with provisional caveats
- Slice and alarm-threshold risks plus required minimum-support changes
- Prioritized fixes and evidence needed before treating alarms as calibrated

## Degraded-mode fallback

- If raw monitoring data is unavailable, audit the specification and provide a minimum evidence checklist.
- If labels arrive only infrequently, recommend proxy monitoring explicitly labeled as non-accuracy and a delayed final-label review.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Craft or technical reference

[NIST AI Risk Management Framework Measure Playbook](https://airc.nist.gov/airmf-resources/playbook/measure/) — ongoing documented monitoring and risk measures.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
