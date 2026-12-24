---
name: effort-estimate-confidence-auditor
description: "Audits effort estimates for false precision, hidden assumptions, reference-class anchors, uncertainty ranges, and calibration signals Use when reviewing a project estimate before committing dates or budget, converting single-point guesses into defensible ranges, or explaining estimation uncertainty to a decision owner Do not use for auditing budget-versus-actual variances (route to data/budget-variance-auditor), designing load-test profiles and throughput models (route to ops/capacity-load-planner), forecasting demand from time-series data (route to data/forecast-validation-auditor), or setting cloud cost budgets (route to ops/infrastructure-cost-governance)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "estimation,confidence-range,reference-class,false-precision,calibration"
  status: "VERIFIED"
---

# Effort Estimate Confidence Auditor

An estimate is a range with named assumptions and a reference class, not a single number with false precision; confidence comes from evidence, not from rounding. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Task graph or work packages with scope boundaries and owners
- Proposed effort estimates and any target dates or budget ceilings
- Historical delivery records, comparable past projects, or throughput data if available

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `extract_estimates` to collect every stated estimate, unit, owner, and confidence label from supplied artifacts.
- - `find_reference_class` to identify comparable past work and measured actuals in supplied records.
- - `test_precision` to flag single-point numbers, unjustified tight ranges, and missing assumption links.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Build the Estimate Inventory: list each work package, stated estimate, unit (hours, days, engineer-days), owner, and source locator; mark unit mismatches `UNIT_MISMATCH`.
2. Check for False Precision: flag single-point commitments and narrow ranges without a stated basis as `FALSE_PRECISION`; reject invented decimal precision or false certainty.
3. Identify Hidden Assumptions: list the conditions the estimate silently depends on (stable requirements, available reviewers, no legacy surprises, environment access) and link each to the assumption ledger.
4. Find a Reference Class: search supplied historical records for comparable tasks and actual effort; if none exists, mark `NO_REFERENCE_CLASS` and widen the stated confidence range rather than fabricating a baseline.
5. Derive Bounded Ranges: express each estimate as a low, likely, and high range with an explicit confidence label and the driver that moves low to high; never collapse the range into a commitment without an owner decision.
6. Check Capacity and Dependency Load: verify whether summed likely effort fits the stated capacity window and whether blocking dependencies stretch the critical path beyond the target date.
7. Produce the Calibration Summary: compare the estimate against any supplied actuals from prior milestones and state whether historical optimism bias is evident.
8. Emit the Audit Receipt: give `CALIBRATED`, `UNCALIBRATED`, or `[UNRESOLVED]` with every false-precision flag and missing assumption listed.

## STOP and escalation
- STOP and flag `FALSE_PRECISION` when a single-point estimate is used as a commitment without a stated range or basis.
- Never fabricate historical velocity, throughput, or reference-class actuals that are absent from supplied artifacts.
- If no reference class exists, mark `NO_REFERENCE_CLASS` and require an owner risk-acceptance decision before committing to a date.
- Do not convert an estimate into a budget or schedule commitment; the decision owner owns that trade-off.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Estimate inventory with units, owners, and locators
- False-precision and hidden-assumption findings linked to the assumption ledger
- Bounded low/likely/high ranges with confidence labels and drivers
- Calibration summary and audit receipt (`CALIBRATED` / `UNCALIBRATED` / `[UNRESOLVED]`)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
