---
name: cache-consistency-auditor
description: "Audit an existing cache design for source-of-truth alignment, tenant and key isolation, invalidation and versioning, stale and negative caching, concurrent update races, and failure behavior. Use when a cache can return data that disagrees with the authoritative store or leak across scopes. Do not use for HTTP or CDN latency tuning, capacity sizing, or benchmark-driven cache performance optimization."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "cache-consistency,source-of-truth,invalidation,key-isolation,stale-data"
  status: "VERIFIED"
---

# Cache Consistency Auditor

Review cache consistency and isolation invariants against the authoritative store and failure paths. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Authoritative store and all write/delete paths that affect cached values
- Cache key schema, tenant/partition scoping, and value representation/versioning
- Invalidation, TTL, stale/negative caching, and refresh policy
- Concurrency model and cache-failure behavior

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Map the authoritative store and every create/update/delete path to cache reads, writes, and invalidations; flag write paths with no invalidation or version bump.
2. Inspect key composition for tenant/partition isolation, entity identity, representation/schema version, and collision risk; note where authorization happens relative to cache access.
3. Evaluate invalidation ordering and semantics: delete vs write-through vs versioned writes, commit timing, outbox/retry, and concurrent read-repopulate races.
4. Check stale and negative policy: maximum staleness per use case, TTL/refresh behavior, empty/not-found caching, and whether newly created entities can be hidden.
5. Trace failure and concurrency cases: cache unavailable, partial invalidation, retry, duplicate delivery, and lagging read replicas; determine fail-open/fail-closed and data exposure.
6. Separate consistency findings from performance tuning, label unmeasured performance claims as unverified, and produce prioritized findings with evidence and minimal remediation.

## STOP and escalation

- If the authoritative write paths or key schema are missing, produce a provisional audit with explicit assumptions and list the missing evidence.
- Stop and defer when the request is only performance or latency tuning or when legal or authorization handling needs authoritative review.
- Do not speculate about benchmark or load outcomes without supplied measurements.

## Output contract

- Prioritized findings with severity, evidence, violated invariant, and minimal remediation
- Key/isolation and invalidation-path matrix, including commit ordering and race window
- Stale/negative policy decisions with unresolved assumptions
- Explicit out-of-scope notes for performance tuning and unmeasured claims

## Degraded-mode fallback

- If code is unavailable, audit the stated design and failure cases, marking each finding as design-level.
- If only a cache snippet exists, restrict findings to observable key, TTL, and invalidation behavior and request missing write paths.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Craft or technical reference

[Microsoft Azure Architecture Center: application design practices](https://learn.microsoft.com/azure/architecture/best-practices/index-best-practices) — caching, transient fault handling and tradeoffs.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
