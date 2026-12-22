---
name: background-job-architect
description: "Designs or audits the delivery contract for background work: how jobs are queued, leased, retried, deduplicated, poisoned, replayed and observed. Use when specifying worker concurrency, backoff, visibility timeouts, dead-letter handling or replay safety for asynchronous jobs. Do not use for CI job troubleshooting, API request idempotency contracts, or transaction interleaving analysis."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "background-jobs,queueing,retry-backoff,poison-handling,observability"
  status: "VERIFIED"
---

# Background Job Architect

Specify a bounded, observable, replay-safe background job execution contract from enqueue through terminal failure. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Job purpose, payload, side effects and required completion semantics
- Queue or broker capabilities and current worker lease and ack semantics
- Failure tolerance, retry horizon, concurrency limits and replay requirements
- Observability signals and operational ownership

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Classify the delivery semantics required for the side effect, usually at-least-once, and make handlers idempotent with a durable job or effect key.
2. Define lease acquisition, visibility timeout, heartbeat or extension and ack timing relative to maximum work duration; prevent ack after lease loss.
3. Specify retry policy: retryable versus terminal errors, exponential backoff with jitter, maximum attempts and retry horizon aligned to business freshness.
4. Separate poison handling from ordinary retries: cap attempts, preserve payload and error context, move to dead-letter or quarantine, and document inspection and replay.
5. Define replay procedure: select jobs by key and time, reset state safely, deduplicate effects, and avoid replaying terminal successes blindly.
6. Set bounded concurrency per worker and per tenant or partition, plus fairness and ordering constraints if required.
7. Name metrics, logs and traces and alerts: queue age, attempts, lease expiries, poison count, dead-letter depth, duplicate-effect detections and throughput or latency.

## STOP and escalation

- Stop when the queue contract, retry and poison policy, concurrency bounds and observability are specified with explicit assumptions.
- If broker capabilities are missing, choose a conservative at-least-once design and mark lease or visibility features as provisional.

## Output contract

- Job lifecycle contract: enqueue, lease, heartbeat, ack or nack, retry, quarantine and replay
- Idempotency key or effect ledger and duplicate-prevention rule
- Backoff, attempt cap, concurrency bounds and poison thresholds
- Observability and verification plan for crashes, lease expiry, retries and replay

## Degraded-mode fallback

- If the broker offers no delayed retries or dead-letter support, specify application-managed retry records and quarantine with a scheduler.
- If side effects are not idempotent and cannot be made so, require a reconciliation or compensation step and flag the risk.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Craft or technical reference

[Microsoft Azure Architecture Center: Competing Consumers](https://learn.microsoft.com/azure/architecture/patterns/competing-consumers) — message processing tradeoffs.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
