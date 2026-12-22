---
name: budget-variance-auditor
description: "Audits budget-versus-actual data for compatible periods and dimensions, correct sign conventions, reconciliation, missing or duplicate records, and evidence-backed variance drivers. Use when a variance report or budget-actual table needs tie-out and exception review. Do not use for building budgets, accounting entries, investment advice, or non-financial driver speculation."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "budget-variance,reconciliation,finance-ops,sign-conventions,variance-drivers"
  status: "VERIFIED"
---

# Budget Variance Auditor

Verify budget-to-actual variances, reconciliation status, sign conventions, and supported drivers without giving financial advice. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Budget and actual tables with period, dimension, and currency fields
- Sign-convention notes for revenue and expense
- Missing-record, duplicate, or adjustment notes
- Supplied volume/rate/mix or driver detail, if any

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Confirm budget and actual cover the same period, currency, dimension members, and granularity; flag or remap mismatches before any arithmetic.
2. Record the sign convention for revenue and expense, then convert actual-minus-budget into favorable/unfavorable labels explicitly.
3. Tie budget and actual totals to supplied control totals and compute residuals; treat duplicate or missing dimension rows as unresolved until corrected.
4. Decompose variance only into drivers supported by supplied volume, rate, mix, or adjustment detail; do not invent attribution.
5. Label each variance favorable/unfavorable per convention and quantify unresolved gaps with a provisional range when data are incomplete.
6. Verify final tables sum to control totals and footnote reconciliation status, assumptions, and the non-advice caveat.

## STOP and escalation

- Supplied totals reconcile or residual gaps are isolated with quantified impact and a named data fix.
- If period or dimension mapping remains ambiguous, deliver provisional variance with flags rather than blocking.
- Do not continue into financial advice, investment decisions, or accounting treatment.

## Output contract

- Variance table by period and dimension with favorable/unfavorable status
- Tie-out summary and residual exception list
- Driver notes limited to supplied evidence
- Caveats, assumptions, and unresolved record list

## Degraded-mode fallback

- If control totals are missing, reconcile internally, label totals unverified, and report the gap.
- When data issues prevent a clean tie-out, return provisional figures with explicit unresolved items.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
