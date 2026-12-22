---
name: client-state-architect
description: "Maps ownership of client, server, URL, and derived state and specifies async ordering, optimistic updates, invalidation, reset, and navigation behavior for a web feature. Use when state is duplicated, requests race, or cached data goes stale across filters, mutations, logout, or tenant changes; do not use for generic folder architecture, route rendering selection, or component styling."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "state-ownership,async-ordering,optimistic-ui,cache-invalidation,navigation-lifecycle"
  status: "VERIFIED"
---

# Client State Architect

Assign state ownership and lifecycle rules that keep server data coherent across interaction, mutation, and navigation. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Feature flow with values, sources, lifetimes, and consumers
- Server endpoints, mutation semantics, and payload shapes
- Navigation, auth, and tenant lifecycle events
- Observed race, stale-cache, rollback, or reset defects

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory each state value with its source of truth, lifetime, consumers, and allowed mutators.
2. Place shareable navigation and filter state in the URL, durable remote data in a server cache, and ephemeral UI state local to its owner.
3. Define request identity, deduplication, ordering, cancellation, and stale-response rejection tied to cache keys.
4. Specify optimistic updates with a previous snapshot, failure rollback, and reconciliation against the server response.
5. List mutation-triggered invalidation keys and refetch rules; avoid invalidating unrelated queries or losing active filters.
6. Define reset on logout, tenant or user switch, and route changes, including aborting in-flight work and clearing tenant-specific UI.
7. Verify with delayed and out-of-order responses, double submits, failed mutations, logout during a request, and back/forward restoration.

## STOP and escalation

- Stop when cache or request keys would span tenants or users without an identity partition.
- Stop when client rollback cannot preserve correctness because the server accepts conflicting writes; document the provisional client behavior and required server guarantee.
- Stop when ownership of a shared value conflicts between two authoritative backends.

## Output contract

- State ownership table covering URL, server cache, derived, and local UI state
- Async ordering, deduplication, optimistic update, and invalidation rules
- Reset and navigation lifecycle behavior
- Verification scenarios for races, rollback, and identity changes

## Degraded-mode fallback

- If backend conflict semantics are unknown, specify optimistic UI with rollback and mark conflict resolution provisional pending server concurrency support.
- If the full usage inventory is unavailable, define ownership for the known flow and flag consumers that may duplicate state.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
