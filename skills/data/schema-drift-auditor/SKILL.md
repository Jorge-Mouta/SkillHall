---
name: schema-drift-auditor
description: Use this skill to audit JSON schemas, table definitions, event contracts, and metric specifications for breaking schema drift, type narrowing, unit mismatches, and unmasked PII exposure across versions. Trigger when validating data pipeline contract changes before migration or ingestion. Do not use for reviewing application code diffs, infrastructure configs, or literary manuscripts.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "schema-drift,data-contracts,compatibility,pii,migration"
  status: "VERIFIED"
---

# schema-drift-auditor

Catch breaking data-contract drift, silent type/unit changes, and unguarded PII columns before they poison downstream pipelines, ML features, or analytics.

## Inputs Expected

- Baseline schema/contract file (`v1`) and candidate schema/contract file (`v2`) (`read_target`).
- Optional downstream consumer list or PII classification policy.

## Abstract Capability Contract

- `read_target`: read baseline and candidate JSON Schema or field-contract files.
- `run_verifier`: execute `scripts/diff_schema_contracts.py` for deterministic breaking-change and PII checks.
- `verify_state`: verify exact field paths and verifier exit codes before issuing a verdict.
- `emit_report`: emit compatibility verdict (`BACKWARD-COMPATIBLE`, `BREAKING`, or `PII-BLOCKED`) and migration guidance.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of approving a schema change when:

1. **Missing baseline**: Only one schema version is provided with no prior contract to diff against.
2. **Unmasked PII addition**: A new field matching direct PII identifiers (`email`, `ssn`, `phone`, `passport`, `dob`) is added without explicit `pii_policy` / `classification` / masking metadata (`[BLOCKER-PII]`).
3. **Silent semantic/unit shift**: A field keeps the same name and numeric type (`amount`, `latency`) while changing units (e.g., dollars to cents, seconds to milliseconds)—flag `[BLOCKER-UNIT-DRIFT]`.

## Execution Protocol

1. Load `references/schema-compatibility-rules.md` for compatibility classification.
2. Run `python scripts/diff_schema_contracts.py <baseline.json> <candidate.json> --format json` via `run_verifier`.
3. Inspect all field changes across four defect classes:
   - `BREAKING-REMOVAL`: existing field removed or renamed without deprecation alias.
   - `BREAKING-TYPE`: field type changed incompatibly or newly tightened constraint (`required` added on existing payload without default).
   - `UNIT-DRIFT`: unit/currency/timezone description changed without versioning the field name.
   - `PII-UNCLASSIFIED`: new PII-like field lacking classification/redaction metadata.
4. Emit a concrete compatibility verdict and safe rollout plan (dual-write, version bump, or backfill).

## Degraded-Mode Fallbacks

- **No local script execution:** Compare baseline vs. candidate fields manually, print `python scripts/diff_schema_contracts.py <baseline.json> <candidate.json> --format json`, and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Emit one field diff per line: `CLASS: <type> | FIELD: <name> | V1: <type> | V2: <type> | ACTION: <fix>`.

## Output Contract

```markdown
## Schema Drift Audit Report

### Compatibility Verdict
- Verdict: `BACKWARD-COMPATIBLE` | `BREAKING` | `PII-BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`

### Field Changes
| Severity | Class | Field | Baseline -> Candidate | Safe Migration |
| :--- | :--- | :--- | :--- | :--- |

### Escalations
- `[ESCALATE]` or `None`
```

## Gotchas

- Adding a new *optional* field with no PII exposure is normally backward-compatible; do not over-flag additive non-breaking changes.
- Unit changes hidden inside description text (`ms` -> `s`) are invisible to naive type-only diff tools—always compare field descriptions and units.
