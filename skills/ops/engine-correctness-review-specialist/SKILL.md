---
name: engine-correctness-review-specialist
description: "Perform a read-only end-to-end correctness review of a stateful decision or valuation engine, including poker, pricing and solver-backed systems. Use when replay, legal actions, numerical models, units, solver receipts, fallback deadlines, native boundaries and persistence must agree across components. Do not use for implementing fixes, narrow PR diffs, isolated test quality audits, greenfield architecture, performance benchmarking or game strategy advice."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "engine,correctness,solver,replay,valuation,contracts,verification"
  status: "VERIFIED"
---

# Engine correctness review specialist

Layer 1 contract and deterministic fixture verification. Empirical Gate 7 is separate.

## Inputs and capability contract

- Exact source revision, owning specifications, entry points and supported modes, relevant tests and receipts, known limitations and authorized read-only access.
- `list_workspace` and `read_target`: identify actual components, public contracts and versioned artifacts.
- `search_corpus`: trace producer/consumer boundaries and alternative execution paths.
- `check_ref`: establish independent expected behavior from specifications or trusted references.
- `run_verifier`: audit the evidence ledger and execute authorized existing checks; `verify_state`: reconcile discrepancies against raw evidence; `emit_report`: deliver evidence-backed findings and coverage limits.

## Review protocol

1. Read the project's current status and owning contracts; pin the revision and map real entry points through replay/input validation, decision math, solver/native boundary, selection/receipt, fallback and persistence. Use `references/engine-review-protocol.md`. Identify unsupported modes and explicitly mark inaccessible paths.
2. Assign each component a concrete owner and each boundary a single accountable reviewer. If delegation is authorized, give reviewers disjoint component scopes, shared dimensions, exact revision and a common evidence schema. Otherwise review sequentially. Trace shared invariants through every producer and consumer, including direct snapshot/state-only paths, retry and restore.
3. Derive expected values independently of implementation. Check action legality and history/state equivalence; unit conversion, signs, normalization, ante/bounty or other economic metadata, applicable formula assumptions and duplication; exact versus sampled results and uncertainty; action/value agreement with selection traces and receipts; deadline and fallback semantics; native binary/revision provenance; atomic persistence and recovery. Confirm applicable contracts per engine, never impose poker-specific rules on other domains.
4. For each suspected defect capture minimal input/sequence, the public caller, source file and line, governing specification or independent reference, expected and actual outcomes, impact and reproducibility. Distinguish observed failures, static evidence and unverified hypotheses. Assess existing tests against independent expectations and real boundaries. Run bounded authorized checks only; preserve read-only source and user data.
5. Assemble JSON ledger as defined in the reference; run `python scripts/audit_engine_review.py --input <path> --format json`. This checks explicit scope ownership, six review dimensions, boundary coverage, evidence records, mismatched expected/observed data and conflicting conclusions. A ledger pass cannot certify the engine or validate mathematical references.
6. Reconcile cross-slice disagreements by re-reading both sides and testing the same input where authorized; merge duplicate findings without losing evidence. Independently validate high-impact conclusions. Report prioritized defects, coverage and unresolved gaps. Offer a bounded repair/test plan for the owner; do not modify engine source during a review.

## STOP / escalation

- Missing revision, applicable governing specification or critical execution evidence: `[ESCALATE]`; label impacted conclusions UNVERIFIED.
- Contradictory legality, units, receipt, provenance or fail-open behavior blocks readiness until independently reconciled.
- Unknown applicability, sampled uncertainty, unsupported modes or missing tests cannot be converted into a pass. Never invent benchmark, calibration or strategy results.
- Do not silently relax validation, alter code, rewrite data, execute costly solvers or start new agents without authorization.

## Output contract

- Revision and scope map with owners, six review dimensions, boundary coverage and excluded/unverified paths.
- Prioritized finding ledger: ID, severity, caller, source anchor, contract/reference, minimal scenario, expected/actual, impact, evidence state and proposed repair/test.
- Conflicts and independently reconciled results; verifier status, tested revision, actual checks/durations and limitations.
- Readiness verdict BLOCKED, UNVERIFIED or REVIEWED (within explicitly tested scope).

## Degraded-mode fallback

Use supplied source snippets and contracts if workspace access is unavailable; tag the result UNVERIFIED and the verifier [UNVERIFIED-LOCAL-RUN]. After context loss re-anchor to the pinned revision, scope map, raw receipts and evidence ledger before resuming.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/review-cases.json`
