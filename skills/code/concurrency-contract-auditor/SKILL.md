---
name: concurrency-contract-auditor
description: "Audit concurrent and asynchronous code for shared-state invariants, race windows, cancellation and cleanup, lock ordering, and object or task lifecycle, with concrete interleaving evidence. Use when awaits, callbacks, workers, or locks can interleave and corrupt state or leak resources. Do not use for database isolation-level analysis, cache freshness policy, offline conflict design, or throughput-based lock tuning."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "concurrency-audit,race-conditions,lock-ordering,cancellation,shared-state"
  status: "VERIFIED"
---

# Concurrency Contract Auditor

Audit concurrent code contracts through explicit interleavings, ownership, cancellation, and lifecycle invariants. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Code or state-machine description of shared state and entry points
- Lock, queue, and task ownership rules
- Cancellation, timeout, retry, and shutdown behavior
- Lifecycle assumptions for start, stop, restart, and disposal

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. State each shared invariant and ownership rule, then list every task or thread entry point that reads or mutates it; mark unstated assumptions.
2. Enumerate interleavings at awaits, callbacks, queue handoffs, and check-then-act sections; look for missing happens-before and read-modify-write gaps.
3. Build the lock-ordering graph; flag cycles, locks held across await or I/O, reentrant acquisition, and blocking calls under lock.
4. Verify cancellation and timeouts: token propagation, non-retry of cancellation, permit and lock release, and cleanup on all paths; flag orphaned tasks and leaked resources.
5. Review lifecycle transitions: initialization, accepting-new-work flag, drain, restart, and dispose; check for duplicate start, use-after-dispose, and queued callbacks after shutdown.
6. Document each defect with a concrete A/B interleaving or state sequence, separate proven from suspected, and do not claim timing outcomes without measurements.

## STOP and escalation

- If the relevant synchronization or lifecycle code is absent, provide a provisional review with modeled interleavings and explicit assumptions.
- Stop when the task is database isolation analysis, cache freshness, offline conflict semantics, or performance benchmarking.
- Do not require a reproducible failure if the interleaving is unsound on inspection; label it as a proven-by-inspection risk with missing runtime evidence.

## Output contract

- Findings with task or thread interleaving trace and violated invariant
- Lock-order and ownership table with flagged cycles or I/O-under-lock
- Cancellation, cleanup, and lifecycle gaps
- Recommended synchronization and interleaving tests, with unverified timing claims marked

## Degraded-mode fallback

- If only fragments are available, model the shared state and return interleaving questions plus required synchronization.
- If the full system is unavailable, propose deterministic concurrency tests using barriers or controlled scheduling for the named interleavings.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
