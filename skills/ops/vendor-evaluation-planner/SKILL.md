---
name: vendor-evaluation-planner
description: "Builds a transparent vendor comparison from stated requirements, supplied evidence, pricing basis, dependency risks, and a named decision owner. Use when evaluating two or more vendors or a renewal and the comparison must expose assumptions and missing evidence. Do not use for purchase approval, legal or security clearance, or vendor negotiation; those require separate authorized review."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "vendor-comparison,requirements-traceability,pricing-normalization,dependency-risk,decision-record"
  status: "VERIFIED"
---

# Vendor Evaluation Planner

Produce an evidence-linked vendor comparison that supports an informed decision without granting approval. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Requirements with must-have and optional weights or priorities
- Vendor claims, proposals, demos, and supplied evidence references
- Pricing sheets, billing units, term assumptions, and constraints
- Named decision owner and deadline or decision forum

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Normalize requirements into must-have and desired criteria; mark any unverifiable criterion as an evidence gap.
2. Map each vendor claim to a supplied source or mark it as missing, assumed, or verbal evidence.
3. Normalize pricing across a common term and usage basis, exposing one-time, recurring, overage, exit, currency, and tax assumptions; do not invent totals where inputs are incomplete.
4. List dependency and lock-in risks such as integrations, migration, support coverage, renewal, and data portability, tied to evidence.
5. Present the comparison matrix with criteria, evidence, gaps, and any scoring formula or sensitivity; avoid false precision.
6. State only a conditional preference if evidence supports it, identify the decision owner, and list specific evidence requests.
7. Verify every requirement and claim has a source or explicit gap and that no approval, legal, or security clearance language appears.

## STOP and escalation

- A critical must-have lacks evidence: deliver a provisional comparison with gaps rather than a final pick.
- Pricing units cannot be normalized without guessing: provide a normalized basis matrix and flag unresolved assumptions.
- The request asks for purchase approval, legal clearance, or negotiation: decline that scope and route to the authorized owner.

## Output contract

- A comparison matrix with criteria, vendor evidence references, and visible gaps
- A pricing normalization note showing assumptions and any calculated scenarios
- Dependency and lock-in risks tied to evidence
- A conditional recommendation or pending status, decision owner, and next evidence requests

## Degraded-mode fallback

- Provide an evidence-gap matrix, qualified vendor list, and evidence request list instead of a ranked recommendation.
- Compare only the vendors with sufficient supplied evidence and explicitly exclude unverified claims from scoring.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
