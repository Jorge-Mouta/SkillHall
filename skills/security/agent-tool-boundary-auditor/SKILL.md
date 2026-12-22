---
name: agent-tool-boundary-auditor
description: "Audit agent tool capabilities, trusted versus untrusted inputs, tenant scope, execution and confirmation policies, and sensitive side effects. Use when an agent can call tools that read, write, send, delete, or spend and the boundary needs a defensive review. Do not use for exploit payload development, offensive red-team payloads, or general retrieval or index design."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "agent-tools,tool-security,trust-boundary,tenant-scope,confirmation-policy,side-effects"
  status: "VERIFIED"
---

# Agent Tool Boundary Auditor

Review agent tool boundaries so untrusted inputs cannot trigger unauthorized or unconfirmed side effects. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Tool inventory or manifests with inputs, side effects, data access, and network or filesystem scope
- Agent instruction, context, and tool-call path showing session and tenant identity sources
- Confirmation, approval, logging, rate-limit, and sandbox policies

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory every tool: purpose, inputs, side effects, data accessed, network egress, persistence, and reversibility.
2. Classify inputs as trusted, such as session, signed config, or server state, versus untrusted, such as model output, retrieved text, web content, or user-supplied tool arguments.
3. Verify tenant and user scope is bound server-side from authentication and that model-supplied scope arguments are ignored or rejected.
4. Apply least privilege and default-deny per tool and per tenant; separate read-only from mutating tools and restrict filesystem or network where feasible.
5. Set confirmation policy by side effect: preview plus explicit approval for outbound messages, deletions, payments, permission changes, and high-value actions.
6. Define execution controls: idempotency keys, rate or amount caps, timeouts, sandboxing, audit logging, and safe failure behavior.
7. Test with non-destructive fixtures and negative cases such as missing confirmation, cross-tenant ID, or over-cap request; do not generate exploit payloads or probe production.

## STOP and escalation

- Stop when tools, trust boundaries, scope, confirmation, and side-effect controls are audited; exploit development is out of scope.
- Escalate only for confirmed cross-tenant exposure, unchecked sensitive side effects, or missing confirmation on irreversible actions; otherwise issue remediation findings.

## Output contract

- Tool inventory with trust classification and side-effect severity
- Required versus recommended controls, including server-side scope and confirmation policy
- Safe test cases plus residual risks and unverified items

## Degraded-mode fallback

- If tool code is unavailable, audit declared manifests and policies, mark runtime enforcement unverified, and request read-only traces.
- If no test tenant exists, specify a safe test plan rather than live probing.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
