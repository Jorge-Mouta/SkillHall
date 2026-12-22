---
name: offline-sync-architect
description: "Design an offline-first synchronization model for editable data, including resumable local operations, stable operation identity, conflict semantics, version and tombstone policy, retry, and user-visible progress and recovery. Use when clients can edit while disconnected and must reconcile with a server without duplicates or lost updates. Do not use for generic PWA asset precaching, service-worker cache strategy, or browser storage performance tuning."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "offline-sync,conflict-resolution,operation-log,tombstones,resumable-sync"
  status: "VERIFIED"
---

# Offline Sync Architect

Design resumable, idempotent offline edit synchronization with explicit conflict and recovery semantics. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Editable entities and their invariants, including relationships and deletes
- Offline edit and conflict-resolution requirements
- Identity, base-version, and server change-tracking model
- Failure, retry, crash-recovery, and progress requirements

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define local entity identity with client-generated stable IDs, the server base version for edits, and which operations are allowed or deferred offline.
2. Create an immutable operation envelope containing operation ID or idempotency key, entity ID, base version, dependencies or order, and payload; persist it before upload.
3. Choose conflict policy per entity or field: field merge, server-priority, or explicit manual resolution; define deterministic tie-breakers and never silently overwrite concurrent deletes or incompatible state transitions.
4. Specify version and tombstone rules: monotonic server versions or change cursor, delete tombstones with retention and compaction, and rejection or translation of stale-base edits.
5. Design the resumable sync state machine with queued, in-flight, acked, conflicted, and dead-letter states; persist per-operation acknowledgements and cursors atomically, and make retries idempotent with backoff and jitter.
6. Define progress, recovery, and verification: item-level status, retry and conflict UI, restart reconciliation, duplicate-delivery tests, and no unmeasured battery or performance claims.

## STOP and escalation

- If conflict semantics or business rules are missing, provide a provisional design with explicit policy choices and open questions.
- Stop and defer when the request is PWA asset caching, CDN or cache performance, or legal or regulated data-handling review.
- Do not require server internals that were not supplied; define the contract the server must satisfy instead.

## Output contract

- Sync state machine and operation envelope with identity, idempotency, and version fields
- Conflict policy table by entity or field, including delete-versus-edit behavior
- Tombstone, version, and cursor policy with retention assumptions
- Resume, retry, progress, and recovery requirements plus open decisions

## Degraded-mode fallback

- For a prototype, propose a minimal persisted operation log with idempotent uploads, explicit conflict responses, and tombstones; note the upgrade path to field-level merge or manual resolution.
- If the server API is unknown, specify the required request and response contract for operation deduplication, base-version checks, conflict payloads, and change cursors.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Craft or technical reference

[MDN: Progressive web app caching](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Caching) — browser resource caching and offline availability as a distinct concern from domain synchronization.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
