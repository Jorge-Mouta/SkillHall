---
name: transaction-isolation-auditor
description: "Audits concrete concurrent transaction interleavings against the storage invariants the application depends on, including isolation-level effects, constraints, locks, deadlocks and retry behavior. Use when duplicate writes, lost updates, write skew, phantom reads or retry side effects put a read or write invariant at risk. Do not use for generic database migration planning, query tuning, or API idempotency key design outside storage state."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "transaction-isolation,concurrency,data-integrity,deadlock-retry,invariant-audit"
  status: "VERIFIED"
---

# Transaction Isolation Auditor

Prove or refute that concurrent transactions preserve named storage invariants, with concrete interleavings and enforceable constraints. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Named invariant and the reads and writes expected in each transaction
- Isolation levels, conflict handling, lock or constraint definitions and retry wrapper
- Concurrent workload pattern and any observed anomalies or deadlock logs

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. State the invariant in checkable terms, including which rows or predicates are read and which writes must preserve it.
2. Reconstruct each transaction statement order under the claimed isolation level and enumerate interleavings relevant to the invariant.
3. Show a concrete schedule for each suspected anomaly: lost update, non-repeatable read, phantom, write skew or dirty read, including commit order.
4. Test whether unique, check, foreign-key or predicate constraints enforce the invariant, and identify gaps where application checks alone race.
5. Analyze deadlock formation and lock ordering; specify retry scope and ensure retries do not duplicate non-transactional effects or reuse stale reads.
6. Recommend the smallest fix: constraint, row or predicate lock, atomic update, serializable retry or conflict handling, with tradeoffs.
7. Define verification: concurrent test schedule, invariant assertion and expected lock or conflict outcomes; mark untested claims as unverified.

## STOP and escalation

- Stop once the invariant and one reproducing or ruling-out interleaving are established, with an enforceable constraint or lock recommendation.
- If schema or DDL is unavailable, provide a provisional fix and name the missing evidence needed for confirmation.

## Output contract

- Invariant statement and transaction read and write mapping
- Concrete interleaving sequence with the anomaly or proof that it cannot occur
- Recommended constraints, locks or isolation and deadlock-retry rules with tradeoffs
- Verification plan and unverified assumptions

## Degraded-mode fallback

- Without the actual DDL, describe required constraints and locking semantics abstractly and label them provisional.
- If only logs are available, reconstruct the likely interleaving and request a minimal concurrent reproduction.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
