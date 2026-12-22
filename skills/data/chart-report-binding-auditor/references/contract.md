# Binding Audit Contract

## Scope and sources

This reference defines the normalized evidence and stable rules used by `scripts/audit.py` and `SKILL.md`. It compares a supplied contract with a supplied binding; it does not verify SQL, metric formulas, chart aesthetics/accessibility, or execute queries. Field/type, aggregation, bin, and timeUnit effects on encoding are paraphrased from https://vega.github.io/vega-lite/docs/encoding.html; domain-to-visual mapping background is from https://vega.github.io/vega-lite/docs/scale.html.

## Input envelope

The root must be an object with `contract` and `binding` objects. Required identity fields on both are non-empty strings `metric_id` and `query_id`; `contract.output_schema` is required and non-empty. Other contract evidence (`dimensions`, `units`, `time_grain`, `filters`, `transforms`) is required for PASS but may be absent, which yields WARN `missing-evidence`. Binding evidence uses the same keys; `output_schema` is required unless `schema_available` is explicitly `false`. `encoding` is required for PASS (use normalized display-column mappings for table reports); `calculated_fields` is optional.

| Element | Shape |
| --- | --- |
| output field | object: `name` string, `type` in `quantitative`, `nominal`, `ordinal`, `temporal`, `geojson`; optional `unit`, `aggregation`, `time_grain` strings or null; optional `calculated` boolean |
| units | object mapping output field names to unit string or null |
| dimensions | non-empty array of unique output field names |
| time_grain | non-empty string; also checked on temporal output fields |
| filters | array of objects with `field`, `op`, and `value` except `is_null`/`not_null`; extra keys preserved |
| transforms | array of objects with `op`; `timeUnit` requires `field` and `value` strings |
| encoding | non-empty object of channels; each channel requires `field` and may include `type`, `aggregation`, `timeUnit` |
| calculated_fields | optional object whose entries may include `formula_ref` and `evidence` strings |

`transforms: []`, `filters: []`, and empty optional maps are explicit values and are not missing evidence.

## Stable rules

| Rule | Status | Trigger |
| --- | --- | --- |
| `input-malformed` | ERROR | unreadable input, invalid JSON, wrong type, missing required identity/schema structure, duplicate field/dimension |
| `identity-mismatch` | FAIL | binding `metric_id` or `query_id` differs from contract |
| `schema-unavailable` | WARN | binding sets `schema_available` to `false` |
| `missing-evidence` | WARN | required contract/binding evidence or schema is absent |
| `unknown-field` | FAIL | schema, unit map, dimension, or encoding names a field outside the contract or exported schema |
| `missing-field` | FAIL | contracted output field is absent from exported schema |
| `type-mismatch` | FAIL | exported/encoded field type differs from contract |
| `aggregation-mismatch` | FAIL | normalized exported/encoded aggregation differs from contract |
| `unit-mismatch` | FAIL | unit map or field unit differs from contract or internal binding unit |
| `dimension-mismatch` | FAIL | normalized dimension sets differ |
| `grain-mismatch` | FAIL | global time grain, temporal field grain, or encoding timeUnit differs |
| `filter-mismatch` | FAIL | normalized filter lists differ |
| `transform-mismatch` | FAIL | normalized supported transform lists differ |
| `calculated-field-unverified` | FAIL | calculated field lacks contract declaration, formula_ref, or binding evidence |
| `unsupported-transform-unknown` | WARN | non-timeUnit transform or truthy bin is not modeled; semantics unknown |

## Normalization

IDs and field names compare exactly as supplied. Aggregation is lower-cased; absent, null, and `none` normalize to `none`. An aggregation value passes only when it equals the contract; explicit aggregation is not invented. Dimensions compare as sets. Units compare by field with null meaning no unit. Filters compare as sorted canonical JSON; `op` is lower-cased and `in`/`not_in` values are sorted. Supported transforms compare as sorted canonical `timeUnit` records. Temporal field grain falls back to the global `time_grain`. Encoding checks only explicit `field`, `type`, `aggregation`, and `timeUnit`; scale, axis, and format properties are out of scope for binding approval.

Binding `calculated_fields` entries and output fields marked `calculated: true` require a contract entry with non-empty `formula_ref` and `evidence` plus binding evidence. A bin property that is not absent/false is reported `unsupported-transform-unknown`; no PASS claim is made about it.

## Output and exit

The script emits one JSON object with `status` `PASS|FAIL|WARN|ERROR` and `findings` entries whose `kind` is `stable-rule` and whose `record` carries `rule`, `path`, `message`, and optional `expected`/`actual`. `record.rule` is the stable rule identifier. Exit codes: `0` PASS or WARN, `1` FAIL, `2` malformed/unreadable ERROR. PASS requires valid input, complete evidence, and zero findings. In `fixtures/cases.json`, `kind` is the expected finding kind (`stable-rule`) or null for PASS.

## Verification boundary

Mechanical checks are limited to the supplied normalized evidence. They do not establish SQL correctness, metric formula correctness, query freshness, visual quality, accessibility, or live-source equivalence. Unknown or absent evidence must remain WARN/ERROR and be escalated to the contract owner.