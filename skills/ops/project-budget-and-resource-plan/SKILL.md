---
name: project-budget-and-resource-plan
description: "Builds and audits a project budget and resource plan with allocation by workstream, capacity caps, burn-rate checkpoints, and variance triggers Use when turning an authorized budget ceiling and task graph into an allocation plan, checking whether staffing and spend fit the ceiling, or setting burn-rate checkpoints before work starts Do not use for auditing actual-versus-budget financial reports (route to data/budget-variance-auditor), governing cloud infrastructure spend (route to ops/infrastructure-cost-governance), planning runtime load tests (route to ops/capacity-load-planner), or setting inference token budgets (route to ops/inference-budget-planner)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "project-budget,resource-allocation,capacity-caps,burn-checkpoints,variance-triggers"
  status: "VERIFIED"
---

# Project Budget and Resource Plan

A project budget plan ties each allocation to an estimated work package, a capacity cap, and a checkpoint that triggers action before the ceiling is breached. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Authorized budget ceiling, currency, time window, and spending approval rules
- Task graph or work packages with effort ranges and named owners
- Team availability, shared-resource commitments, and known non-labor costs

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `extract_ceilings` to locate authorized budget, currency, and period limits with source locators.
- - `allocate_by_package` to map effort ranges and non-labor costs onto workstreams and capacity caps.
- - `check_burn` to compare planned burn-rate checkpoints against ceilings and capacity windows.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Anchor the Ceiling: record the authorized budget number, currency, period, and approval owner with source locator; mark any missing ceiling `[UNRESOLVED]` and never invent one.
2. Inventory Resource Capacity: list each named contributor or team, available effort in the period, and pre-existing commitments; flag `OVERCOMMITTED_CAPACITY` where allocations exceed availability.
3. Allocate by Work Package: map each work package's low, likely, and high effort ranges to named resources and non-labor line items, preserving the range rather than collapsing to a single point.
4. Compute Burn-Rate Checkpoints: derive planned cumulative spend and effort at each milestone or calendar checkpoint using the likely case, plus the high-case exposure.
5. Set Variance Triggers: define the threshold that forces a review (for example high-case projection exceeding 90% of ceiling or a slip of one checkpoint), the owner, and the required decision.
6. Check for Unfunded Work: compare allocated work packages against the scope baseline and flag `UNFUNDED_SCOPE` for any deliverable with no allocation or an explicit deferral.
7. Run the Plan Gate: verify currency consistency, capacity fit, ceiling alignment, and checkpoint traceability; report `READY`, `BLOCKED`, or `[UNRESOLVED]`.
8. Emit the Budget and Resource Plan: present the ceiling, allocation table, capacity matrix, burn checkpoints, variance triggers, and audit receipt.

## STOP and escalation
- STOP and flag `CEILING_BREACH` when likely or high-case allocations exceed the authorized ceiling; do not rebalance silently without an owner decision.
- Never fabricate labor rates, vendor prices, or team availability absent from supplied artifacts.
- If the budget ceiling is missing, mark `[UNRESOLVED]` and require an owner-supplied ceiling before allocating spend.
- Do not approve purchases, hiring, or budget transfers; produce the plan and variance triggers only.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Authorized ceiling record (amount, currency, period, approver, locator)
- Work-package allocation table with low, likely, and high effort ranges
- Resource capacity matrix and planned burn-rate checkpoints
- Variance triggers, unfunded-scope flags, and audit receipt (`READY` / `BLOCKED` / `[UNRESOLVED]`)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
