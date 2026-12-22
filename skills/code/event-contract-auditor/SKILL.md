---
name: event-contract-auditor
description: "Audits event schemas and their evolution across producers, consumers, ordering keys, timestamps, delivery guarantees and replay behavior. Use when changing event fields or versions, diagnosing consumer breakage, or verifying ordering and replay semantics. Do not use for REST API request or response contract review, idempotency-key endpoint audits, or job queue lease design."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "event-contracts,schema-evolution,consumer-compatibility,ordering,replay-safety"
  status: "VERIFIED"
---

# Event Contract Auditor

Verify that event producers and consumers share a versioned, compatible contract with explicit ordering, timestamp and replay semantics. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Event schema versions and producer or consumer code and contract expectations
- Ordering key, partition or stream topology and delivery or retention settings
- Timestamp meaning, event time versus ingest time, and replay or backfill expectations
- Compatibility policy and consumer deployment or migration constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory event type, version, required and optional fields, types, nullability and defaults, and identify each producer-consumer pair.
2. Classify proposed changes under the stated compatibility policy: additive optional fields, widened types, renamed or removed fields, required additions and semantic changes.
3. Check producer and consumer compatibility in both directions for the rollout window, including old consumers reading new events and new consumers reading retained old events.
4. Verify ordering key and partition semantics: which entities must be ordered, whether key changes break ordering, and how consumers handle out-of-order or redelivery.
5. Clarify event timestamp versus ingest timestamp and clock assumptions; state how consumers use timestamps for ordering, windows, dedupe and late events.
6. Audit replay semantics: retention horizon, offset reset, idempotent consumer keys, duplicate suppression and version-aware replay of older events.
7. Define migration and verification: dual-publish or dual-read or a translation layer if needed, contract tests with old and new fixtures, and deprecation criteria.

## STOP and escalation

- Stop once compatibility, ordering key, timestamp meaning and replay behavior are classified for the proposed change.
- If consumer inventory or schema registry policy is missing, mark affected pairs provisional and state the evidence needed rather than blocking.

## Output contract

- Event contract inventory and compatibility classification per producer-consumer pair
- Ordering-key, timestamp and replay semantics with concrete failure modes
- Required versioning or migration steps and rollout sequencing
- Contract-test fixtures or checks and unresolved assumptions

## Degraded-mode fallback

- If consumers cannot be inventoried, assume mixed old and new readers during rollout and require backward-compatible optional fields plus an explicit verification list.
- If replay tooling is unavailable, specify a bounded manual or dual-read replay with dedupe keys and flag operational risk.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
