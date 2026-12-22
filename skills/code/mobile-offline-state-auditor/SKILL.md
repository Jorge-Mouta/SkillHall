---
name: mobile-offline-state-auditor
description: "Audits an existing mobile app's local and offline data flow: writes, interrupted lifecycle, retry and idempotency, cache expiry, conflict handling and recovery UX. Use when reviewing mobile feature code, state-flow specs or bug reports for offline persistence and interrupted recovery. Do not use for greenfield architecture planning, backend distributed-consistency audits, or cross-platform path/schema portability reviews."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "mobile-offline,state-recovery,retry-queue,cache-expiry,lifecycle-audit,recovery-ux"
  status: "VERIFIED"
---

# Mobile Offline State Auditor

Review an existing mobile offline flow for lost writes, duplicate retries, stale cache and dead-end recovery states. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- mobile feature code or state-flow specification
- offline data contract: cache keys, TTLs, retry and conflict rules if available
- interruption scenarios or bug symptoms with logs
- existing recovery UI copy or screens

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Map every local write/read, cache key, TTL and sync-queue entry to the user action that triggers it.
2. Trace interruption windows such as background, process kill, rotation and network drop, and identify where completion or confirmation can be lost.
3. Inspect retry policy for bounded backoff, attempt limit, idempotency key and duplicate-suppression evidence.
4. Test expiry and staleness at render time, not only fetch time, and define what the user sees for expired offline data.
5. Review conflict/merge rules for local edits made while offline and verify no silent overwrite.
6. Specify recovery UX states such as saved offline, pending, paused, retry and discard, and how each exits.
7. Report prioritized findings with reproduction or verification evidence; keep recommendations inside the current flow.

## STOP and escalation

- Stop when each in-scope offline path has a finding or a documented evidence gap.
- If the data contract is missing, stop after marking provisional assumptions and listing the exact evidence needed.
- Do not expand into backend consistency or new architecture.

## Output contract

- Prioritized findings with flow references, evidence and confidence
- Interruption and retry verification matrix
- Recovery UX state list with trigger, message and exit action
- Explicit constraints that must not change, such as no redesign

## Degraded-mode fallback

- If code is unavailable, audit the supplied state-flow spec and mark code-level claims unverified.
- If TTL or retry policy is unspecified, use provisional assumptions labeled as such and list what to confirm.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
