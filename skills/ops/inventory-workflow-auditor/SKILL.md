---
name: inventory-workflow-auditor
description: "Traces inventory movements—receipts, reservations, picks, adjustments, returns, and transfers—against source events to identify audit-trail breaks and propose discrepancy-closure steps. Use when reconciling a stock discrepancy or reviewing whether a workflow preserves traceable quantity and ownership. Do not use for accounting policy, valuation or costing advice, or executing inventory mutations; route those to authorized finance and system owners."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "inventory-trace,audit-trail,discrepancy-closure,reservation-audit,returns-traceability"
  status: "VERIFIED"
---

# Inventory Workflow Auditor

Reconstruct inventory flows and isolate the first unsupported movement without changing records or advising on accounting treatment. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Inventory event exports or logs with timestamps, event IDs, SKU, location, quantity, and document references
- Order, reservation, return, transfer, and adjustment records
- Count snapshot or cycle-count results and any supplied workflow rules
- Named process owner and approved closure constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Set the scope, starting snapshot, and unique keys; order events by timestamp and flag missing IDs or overlapping documents.
2. Reconstruct the quantity chain per SKU and location across receipts, picks, shipments, reservations, releases, returns, adjustments, and transfers; separate on-hand, reserved, and available quantities.
3. Test supplied invariants such as movement totals against adjustments, reservation availability rules, return-to-original-order linkage, and adjustment reason or approver requirements.
4. Locate the first divergent event using source evidence and classify the likely cause: duplicate posting, missing receipt, unlogged movement, stale reservation, return misclassification, or timing cut-off.
5. Propose discrepancy-closure steps that identify the owning role, evidence needed, and condition for closure; do not mutate records.
6. Verify every open discrepancy is quantified, tied to source events, and has either a supported closure path or an explicit evidence gap.

## STOP and escalation

- Source logs lack event IDs or an opening snapshot: deliver a partial replay for complete segments and list missing data.
- The request asks to post an adjustment, approve a write-off, or change inventory: decline and route to the authorized system or finance owner.
- The question is about valuation, costing, or accounting policy: decline and defer to finance policy review.

## Output contract

- An event timeline for the discrepant SKU and location with source references
- The quantified discrepancy and first break or evidence gap
- A cause classification and supported closure steps with owning role
- A statement of what remains unverified and no accounting advice or mutation

## Degraded-mode fallback

- Provide a replayable timeline for traceable events and a gap list for segments that cannot be reconstructed.
- Offer a provisional discrepancy hypothesis with the evidence required to confirm or reject it.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
