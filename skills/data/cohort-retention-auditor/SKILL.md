---
name: cohort-retention-auditor
description: "Audits cohort retention definitions, denominators, deduplication, censoring, observation windows, and baseline comparability while separating retention from activity. Use when a retention metric or cohort table needs validation before reporting. Do not use for causal impact claims, churn revenue forecasting, or campaign design."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "cohort-analysis,retention-metrics,denominators,censoring,activity-vs-retention"
  status: "VERIFIED"
---

# Cohort Retention Auditor

Validate cohort retention calculations, denominators, windows, duplicates, and baseline comparisons without causal claims. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Cohort entry event, cohort size, and observation windows
- Period-level returning-user counts or event data
- Activity counts such as logins or sessions
- Baseline cohort definition and comparison window

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Lock the cohort entry event, cohort size, and observation windows; reject mixed definitions before computing retention.
2. Deduplicate to unique users per cohort and period, then verify the denominator is the eligible original cohort, not active users or events.
3. Separate retention (returning or retained users) from activity (logins, sessions, usage) and do not substitute one for the other.
4. Check censoring by marking windows not fully elapsed as interim and compare only cohorts with equal observation time.
5. Validate numerators against source counts, document exclusions and duplicate handling, and quantify impact if unresolved.
6. Compare to baseline only with comparable cohort definition and window; describe differences descriptively and avoid causal language.

## STOP and escalation

- Cohort definition, denominator, deduplication, and window are resolved; report configured retention or a provisional censored rate.
- If baseline assignment is unknown, report descriptive differences only and do not claim causal effect.
- Do not block on unavailable causal data; flag the limit and proceed.

## Output contract

- Cohort retention table by period with numerator and denominator
- Data-quality notes on duplicates, exclusions, and censoring
- Activity-versus-retention clarification
- Baseline comparison limited to comparable definitions

## Degraded-mode fallback

- If event deduplication is incomplete, give a bounded range and label the result provisional.
- When windows are censored, report interim rates with an elapsed-day caveat.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
