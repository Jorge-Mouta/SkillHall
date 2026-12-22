---
name: frontend-rendering-architect
description: "Chooses server, static, or client rendering per route from data freshness, SEO, auth, interaction, caching, and failure constraints, with hydration and fallback boundaries. Use when planning or diagnosing a route's rendering and hydration behavior; do not use for framework or version selection, component API design, or client state ownership."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "rendering-strategy,hydration,route-architecture,web-delivery,caching"
  status: "VERIFIED"
---

# Frontend Rendering Architect

Select and verify a per-route rendering and hydration plan from concrete delivery constraints. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Route inventory with data source, freshness, SEO, and auth needs
- Caching topology, personalization rules, and traffic assumptions
- Interaction, offline, and failure requirements
- Stated or measured HTML, TTFB, and hydration constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Classify each route by public indexability, per-user data, write density, freshness, and cacheability.
2. Assign static, revalidated static, server-rendered, client-rendered, or hybrid output per route; record why alternatives were rejected.
3. Place data fetching at build, request, or client time according to the route assignment; keep secrets and auth cookies server-side.
4. Define hydration boundaries plus loading, error, not-found, and partial-failure behavior for each rendered shell.
5. Specify cache keys and revalidation triggers so personal or tenant data cannot be shared; split personalization from cacheable shells.
6. Verify initial HTML, hydration behavior, slow-data fallback, logout, and tenant isolation using source inspection and controlled tests.
7. Label decisions provisional where traffic, auth, or data contracts are unverified rather than inventing assumptions.

## STOP and escalation

- Stop when a cache design would mix tenant or user data and no isolation contract exists.
- Stop when a route needs authenticated first paint but the server data contract is unavailable; return a provisional matrix with the missing dependency named.
- Stop when shared-shell hydration or error-boundary ownership is unassigned.

## Output contract

- Per-route rendering matrix with chosen mode and rejected alternatives
- Data-fetch, caching, personalization, hydration, and failure-boundary decisions
- Verification checks for HTML, hydration, cache isolation, and slow or failed data
- Open assumptions and provisional decisions

## Degraded-mode fallback

- If traffic or freshness data is missing, provide a provisional route matrix and state which decisions are most sensitive to those inputs.
- If server data access is unavailable, isolate the affected route as client-only with explicit SEO and first-paint limitations rather than silently changing the whole app.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
