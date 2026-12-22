---
name: structured-output-validator
description: "Design typed schemas for extraction and structured model output, parse, reject, and repair boundaries, validation, unknown handling, retry exhaustion, and downstream safe use. Use when model output must become a validated object consumed by code or a workflow. Do not use for building a model evaluation suite, prompt-quality benchmarking, or model fine-tuning."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "structured-output,schema-validation,repair-loop,unknown-handling,retry-exhaustion,downstream-contract"
  status: "VERIFIED"
---

# Structured Output Validator

Define a typed extraction contract with bounded repair and safe failure behavior. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Target typed fields, required and optional semantics, enums, ranges, and cross-field business rules
- Raw model output samples and the downstream consumer contract
- Allowed repair budget, parse strictness, logging, and human-review path

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define the typed schema with required versus nullable or unknown fields, enums, ranges, cross-field checks, and explicit handling for unreadable values.
2. Set the parse boundary: strict JSON parsing, reject malformed output, unknown extra fields, wrong types, and oversized payloads; never eval output.
3. Validate against the schema and business rules, distinguishing missing or unknown from valid zero or empty.
4. Design bounded repair: include validation errors and schema in the repair request, cap attempts and cost, and do not relax schema to make output pass.
5. Define retry exhaustion: return a typed failure with reason and attempts, log safely, quarantine raw output, and route to human review.
6. Define downstream safe use: pass only validated typed objects, require null or unknown checks, add schema version and extraction metadata, and fail closed on mismatch.

## STOP and escalation

- Stop when schema, parse and reject, validation, bounded repair, exhaustion, and downstream use are specified; model accuracy evaluation is separate.
- Do not block on model choice; design the contract and use a provisional extraction prompt, labeling accuracy unmeasured.

## Output contract

- Schema plus validation and business-rule checks
- Parse and repair state machine with retry budget and exhaustion behavior
- Downstream contract for typed use and failure handling

## Degraded-mode fallback

- If schema requirements are unsettled, use a minimal schema with explicit unknown fields and version it; avoid guessing required fields.
- If repair budget is exhausted, return typed failure and human review rather than weakening validation.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
