---
name: idempotency-contract-auditor
description: "Audits whether retried or concurrently processed requests are identified, fingerprinted, and side-effected exactly once from the caller's view. Use when reviewing idempotency keys, duplicate detection, stored responses, expiry, or atomic operation records across workers. Do not use for webhook signature verification, generic transaction isolation, or job queue scheduling."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "idempotency,retry-safety,distributed-systems,concurrency,contract-audit"
  status: "VERIFIED"
---

# Idempotency Contract Auditor

Verify that operation identity, request fingerprint, side-effect serialization, duplicate response and expiry form one coherent retry contract. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Operation handler or API contract and its retry and duplicate semantics
- Idempotency record schema, key scope, fingerprint inputs and storage or transaction boundaries
- External side-effect calls, response mapping and expiry or retention policy
- Concurrency model and observed duplicate or race evidence

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define operation identity and key scope: caller or tenant, route or operation name, key, and whether identical keys may legitimately represent different operations.
2. Reconstruct the request fingerprint from method, path, normalized body and relevant headers; flag fields omitted or included inconsistently across code paths.
3. Map ordering of claim, external side effect and response persistence; require an atomic claim or side-effect ledger before any non-idempotent call, never a transaction held across the call.
4. Specify duplicate outcomes for pending, completed and mismatched-fingerprint requests, including status, body and header reuse or conflict response.
5. Check expiry against the caller and provider retry horizon; prevent deletion while an attempt is pending or before late retries can arrive.
6. Test concrete concurrent interleavings and crash points: two claimants, crash after effect before save, crash after save before reply, and expiry boundary.
7. State residual risks and verification: unique constraints, reconciliation path and tests that must fail before the fix.

## STOP and escalation

- Stop when the contract, key scope, fingerprint and ordering are specified and a concrete race or expiry defect is accepted or ruled out.
- If the external service lacks lookup or idempotency support, plan provisional reconciliation and flag the residual risk rather than blocking. Do not require production access or secrets.

## Output contract

- Contract summary covering operation identity, key scope, fingerprint, pending and completed states, duplicate response and expiry
- Concrete interleaving or interleavings showing the defect or proving ordering, with affected side effects
- Required invariants and changes: unique claim or ledger, conflict behavior, reconciliation, expiry and verification tests
- Residual risks and provisional assumptions where provider or storage evidence is missing

## Degraded-mode fallback

- If provider semantics are unknown, assume at-least-once delivery and specify a pending and reconciliation ledger with explicit residual risk.
- If no storage DDL is supplied, model the required unique constraint verbally and mark it as a verification dependency.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Craft or technical reference

[Microsoft Azure Architecture Center: Idempotent Consumer](https://learn.microsoft.com/ga-ie/azure/architecture/patterns/idempotent-consumer) — duplicate processing and atomic outcome records.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
