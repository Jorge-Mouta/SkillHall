---
name: model-serving-interface-designer
description: "Designs a versioned request and response contract for a model-serving interface, including pre/postprocessing boundaries, batching, timeouts, error semantics, and compatibility with existing clients. Use when specifying a new inference endpoint or changing an existing one. Do not use for training-serving feature parity audits, model quality evaluation, or internal model architecture design."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "serving-api,interface-contract,versioning,batching-timeouts,error-semantics"
  status: "VERIFIED"
---

# Model Serving Interface Designer

Specify an implementable, versioned serving contract that preserves client compatibility and makes failure behavior explicit. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Model input/output schema and expected preprocessing or postprocessing
- Current client payloads and compatibility constraints
- Latency and throughput targets including batch and timeout limits
- Error, retry, and idempotency requirements

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define request fields, types, required or optional status, units, and pre/postprocessing ownership; keep raw input and model-ready data separated by an explicit transformation boundary.
2. Assign a contract version and compatibility policy: additive optional fields within a version, while breaking changes require a new version or endpoint; document fallback behavior.
3. Specify batching semantics: client-supplied or server-side, maximum batch size and window, per-item failure isolation, ordering, and partial-success response shape.
4. Set deadline layers for client, gateway, queue, and model; define cancellation and retry safety, and align them with the stated latency target.
5. Define a structured error contract with code, status, retryable flag, stable message, request ID, and redaction rules; separate validation, throttle, timeout, overload, and model failures.
6. Verify compatibility with representative existing payloads and a migration plan; add contract tests for optional fields, old clients, partial batches, and timeout retries; mark unverified latency claims.

## STOP and escalation

- Existing client payloads or compatibility needs are unknown: produce a draft contract with explicit open questions and a compatibility gate.
- Latency targets are absent: set provisional batching and timeout defaults and mark them for validation.
- Error taxonomy is incomplete: include a baseline error set, mark gaps, and do not claim production readiness.

## Output contract

- Versioned request and response schema with preprocessing boundary
- Batching and deadline semantics including partial-failure behavior
- Structured error table with retryability and request correlation
- Compatibility policy, migration steps, and contract-test coverage

## Degraded-mode fallback

- If current clients cannot be enumerated, place the new contract behind a new endpoint and require a shadow comparison before cutover.
- If batching support is unknown, specify the single-item path first and make batching opt-in.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
