---
name: permission-matrix-auditor
description: "Reviews an authorized role, resource, and action permission matrix, default policy, tenant ownership, and object-level authorization using negative tests. Use when checking whether roles map least privilege and whether handlers enforce both role and object ownership across single-resource, bulk, search, export, and nested routes. Do not use for generic authentication code review, OAuth flow auditing, session cookie review, or exploit development."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "rbac,object-authorization,multi-tenant,least-privilege,negative-testing,default-deny"
  status: "VERIFIED"
---

# Permission Matrix Auditor

Find permission matrix gaps and object-level authorization failures through matrix mapping, handler review, and negative test evidence. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Role, resource, and action matrix with role definitions and default policy
- Route and handler inventory with resource lookup and ownership model
- Tenant or ownership schema and authentication context source
- Existing positive and negative authorization tests

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Confirm authorization and map every role, resource, action, endpoint, and data owner; record unlisted routes and actions as gaps.
2. Verify default-deny behavior: unknown roles, unknown actions, and new routes must not inherit access; check framework middleware ordering and fallback handlers.
3. Separate role checks from object-level checks; verify ownership or tenant scope is derived from the authenticated session and enforced in the data query or policy layer, not from client input.
4. Enumerate object-level cases beyond simple reads: nested resources, bulk operations, exports, search results, GraphQL fields, file downloads, and indirect references through related IDs.
5. Design negative tests for unauthenticated, wrong role, cross-tenant, stale role, deleted object, and privilege-elevation paths; define the expected status and response policy.
6. Check whether denial responses leak object existence and whether server-side audit logs record denied access; verify tests assert both status and absence of data.
7. Report matrix gaps, missing enforcement points, and remediation, and label untested routes explicitly.

## STOP and escalation

- Stop before using real customer data or testing production authorization boundaries without documented authorization; use synthetic tenants or approved staging data.
- If the matrix or route inventory is incomplete, perform a provisional review of supplied paths and list the missing inventory items rather than claiming exhaustive coverage.
- Escalate regulated or contractual access-control requirements to the system owner or compliance reviewer.

## Output contract

- Permission matrix gap table with role, resource, action, expected policy, observed enforcement, and remediation
- Object-level authorization findings mapped to each affected handler or query
- A negative-test plan with expected status and data-leak checks
- Explicit list of untested routes and assumptions

## Degraded-mode fallback

- If no matrix exists, derive an observed matrix from route and role checks, mark it provisional, and recommend owner confirmation.
- If negative tests are unavailable, provide concrete test cases and expected outcomes for the implementation team to run.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
