---
name: chart-report-binding-auditor
description: "Use when tracing an exported dashboard, chart, or report binding to approved metric and query IDs and comparing normalized output schema, dimensions, units, time grain, filters, and transforms; do not use for SQL review, metric formula changes, chart aesthetics or accessibility review, live query execution, or building charts."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "data,lineage,semantic-layer,charts,binding-audit"
  status: "VERIFIED"
---

# Chart Report Binding Auditor

Audit only the binding between an approved semantic contract and an exported dashboard, chart, or report. A PASS is limited to the supplied normalized evidence.

## Verification status

`VERIFIED` is a legacy catalog label. This package is **Layer 1 only**: specification and deterministic mechanical verification. Empirical Gate 7 is deferred; no empirical precision/recall, model run, deployment, or live execution is claimed.

## Inputs

Pass one JSON object with `contract` and `binding`; the full schema and rules are in `references/contract.md`.

- `contract`: `metric_id`, `query_id`, `output_schema` fields (`name`, `type`, optional `unit`, `aggregation`, `time_grain`, `calculated`), plus explicit evidence for `dimensions`, `units`, `time_grain`, `filters`, and `transforms`; optional `calculated_fields`.
- `binding`: matching identity and evidence, actual `output_schema` when available, `dimensions`, `units`, `time_grain`, `filters`, `transforms`, explicit `encoding` channels (use normalized display-column mappings for table reports) (`field`, `type`, `aggregation`, `timeUnit`), and optional `calculated_fields`.
- `output_schema` types: `quantitative`, `nominal`, `ordinal`, `temporal`, `geojson`. Supported simple transform is `timeUnit`; any other transform, or a truthy bin, is reported unknown. `schema_available: false` means schema unavailable; a missing schema is missing evidence, never PASS. Explicit aggregation is accepted only when the contract states it. Calculated fields require contract and binding evidence.

## Capability contract

- `read_target`: read only the supplied normalized JSON input. No live query, warehouse, dashboard, or network access.
- `check_ref`: verify exact `metric_id` and `query_id`, field names, and bindings against the contract and supplied evidence.
- `run_verifier`: run `scripts/audit.py` (or apply the same deterministic rules manually when no tool is available). The script is standard-library-only, read-only, and makes no network, environment, execution, subprocess, or file-write calls.
- `verify_state`: map findings to PASS, FAIL, WARN, or ERROR; never infer missing facts.
- `emit_report`: emit one JSON object with only `status` and `findings`; do not add claims outside the evidence.

## Procedure

1. `read_target`: load `--input`. Malformed JSON, unreadable input, wrong types, or missing required identity/schema structure -> ERROR (`input-malformed`), exit 2.
2. `check_ref`: compare metric/query IDs exactly; mismatch -> FAIL `identity-mismatch`. Unknown output fields in schema, dimensions, units, or encoding -> FAIL `unknown-field`; missing contracted output fields -> FAIL `missing-field`.
3. `verify_state`: require complete contract/binding evidence. Missing data -> WARN `missing-evidence`; `schema_available: false` -> WARN `schema-unavailable`. Never return PASS when schema or required evidence is absent.
4. Compare normalized fields and visual bindings. Per Vega-Lite, field/type and aggregation/bin/timeUnit transform affect encoding, and scale properties map domain to visual values (paraphrased from https://vega.github.io/vega-lite/docs/encoding.html and https://vega.github.io/vega-lite/docs/scale.html). Check type, explicit aggregation, unit, time grain, filters, encoding `timeUnit`/`aggregation`, and supported transforms. Report changed values as `type-mismatch`, `aggregation-mismatch`, `unit-mismatch`, `dimension-mismatch`, `grain-mismatch`, `filter-mismatch`, or `transform-mismatch`.
5. Treat unknown/complex transforms or unmodeled bin behavior as `unsupported-transform-unknown` WARN; do not claim equivalence. Calculated fields lacking contract `formula_ref`/evidence or binding evidence -> FAIL `calculated-field-unverified`.
6. `run_verifier`: `python scripts/audit.py --input <path> --format json [--dry-run]` (or paste evidence when no tool). Exit `0` for PASS/WARN, `1` for FAIL, `2` for ERROR.
7. `emit_report`: return the JSON object exactly as specified below.

### STOP and escalation

Stop before PASS and escalate to the semantic-layer or BI owner when evidence is unreadable, schema is unavailable, a transform's effect is unknown, or metric/query identity cannot be established. Request the approved contract, exported schema, transform definition, and evidence for calculated fields. Do not guess, execute a live query, or substitute a near match.

## Output contract

Return one JSON object, no markdown or prose:

{"status":"PASS|FAIL|WARN|ERROR","findings":[{"kind":"rule-id","record":{"rule":"...","path":"...","message":"...","expected":"...","actual":"..."}}]}

`expected`/`actual` are optional when not applicable. PASS requires valid input, complete evidence, and zero findings; WARN requires warnings only; FAIL means at least one non-warning finding; ERROR means malformed/unreadable input. The stable rule identifier appears in `kind` and `record.rule`.

## Degraded-mode fallback

- No tool/file access: ask for the normalized contract/binding JSON, apply the same rules manually, and mark the response `[UNVERIFIED-LOCAL-RUN]`; do not claim the script ran.
- Schema unavailable: return WARN `schema-unavailable` and audit only available identity and properties.
- Missing property: return WARN `missing-evidence`; do not fill gaps from memory.
- Unsupported transform: return WARN `unsupported-transform-unknown`; do not infer semantics.
- If input cannot be parsed or is unreadable: return ERROR `input-malformed` with exit 2.

## Mechanical verification scope and limitations

This is a normalized, deterministic comparison of supplied values. It does not re-audit SQL, metric formulas, query correctness, chart aesthetics, accessibility, or live data. Scale, axis, and format properties are visual-mapping concerns and are not treated as proof of a valid binding. Unknown semantics are never converted into PASS. Fixtures: `fixtures/cases.json` (11 independent cases), `fixtures/trigger-suite.json` (disjoint 5/5/2 train and 3/3/2 validation), and `fixtures/eval-suite.json` (unexecuted; `[UNVERIFIED-LOCAL-RUN]`).