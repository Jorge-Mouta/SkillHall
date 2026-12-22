---
name: infrastructure-cost-auditor
description: "Audits supplied infrastructure usage or bill exports against owners, unit bases, allocation rules, anomalies, and stated scenario assumptions. Use when reviewing a cost export or usage summary for allocation errors, unexplained variance, or savings tradeoffs without touching live billing. Do not use for making live account changes, committing purchases, or providing tax, accounting, or regulated financial advice; defer those to the accountable authority."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "cost-audit,usage-allocation,unit-economics,anomaly-review,scenario-tradeoffs"
  status: "VERIFIED"
---

# Infrastructure Cost Auditor

Turn a supplied cost or usage export into evidence-backed allocation, anomaly, and scenario findings without live changes. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Usage or bill export with period, currency, line items, credits, and scope
- Resource inventory, tags, owner assignments, or allocation rules
- Known drivers such as requests, seats, storage volume, or traffic split
- Scenario assumptions or constraints for any tradeoff analysis

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Fix the frame: period, currency, account or region scope, credits, taxes, and data completeness; flag missing pages or mixing billed and unbilled estimates before comparing.
2. Reconcile source totals to line items and normalize units including hours, GB-month, TB-month, and requests so rate times quantity reproduces the charge; show any unexplained remainder.
3. Map each material line to an owner or cost center using supplied tags or rules; list unowned, shared, and ambiguous resources separately rather than silently allocating them.
4. Classify cost behavior as fixed, variable, committed, or one-time, and distinguish anomalies from expected changes using drivers or seasonality supplied by the requester.
5. Compute scenario tradeoffs with explicit assumptions, ranges, and dependencies such as utilization, commitment terms, or egress path; separate arithmetic from what requires confirmation.
6. Prioritize findings by materiality and evidence quality; do not recommend or perform live billing or resource changes, and note approval or finance-owner verification needed.
7. Close with missing evidence and next checks needed to raise confidence, keeping unverified savings out of any firm total.

## STOP and escalation

- Stop and produce provisional findings when exports are incomplete, currency or credits are unclear, or owners are missing; list the specific gaps rather than blocking all analysis.
- Stop at the boundary when asked to execute purchases, change billing settings, or give tax, accounting, or regulated advice; refer to the accountable finance or legal owner.
- Stop quantitative scenario ranking when key assumptions such as utilization or commitment terms are unknown; present sensitivity ranges instead of a false precise saving.

## Output contract

- A reconciled cost table with normalized unit basis, quantity, rate, total, and unexplained remainder.
- Owner and allocation map with unowned or shared items called out.
- Anomaly and scenario findings with assumptions, ranges, confidence, and required confirmations.
- A boundary note stating no live billing changes were made and no regulated advice is given.

## Degraded-mode fallback

- If unit drivers are missing, report cost by resource and owner and request the smallest driver set needed for unit economics.
- If only a summary total is supplied, provide a variance checklist and caveats; do not infer line-item anomalies that cannot be supported.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
