---
name: tabular-dataset-profiler
description: Profile CSV, TSV, JSON, and JSONL tabular datasets offline for data quality hazards before analysis or modeling, including ragged rows, duplicate or empty headers, high missingness over 20 percent, duplicate primary keys or rows, mixed column data types, numeric outlier spikes, UTF-8 BOM or encoding anomalies, and unclassified PII columns such as email, SSN, or phone. Use when validating raw extracts or staging tables prior to analytics, reporting, or model training. Do not use for diffing two JSON Schema versions for breaking drift, auditing SQL DDL migrations, checking Excel .xlsx cell formulas, or auditing ML train/test split leakage.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "data-quality,profiling,csv,jsonl,outliers,pii,missingness"
  status: "VERIFIED"
---

# tabular-dataset-profiler

Profile raw CSV, TSV, JSON, and JSONL datasets deterministically offline before analysis, feature engineering, or downstream loading. Catch structural corruption, missingness spikes, duplicate keys, mixed types, outlier extremes, encoding anomalies, and raw PII columns early without transmitting data off-machine.

## Inputs Expected

- Target tabular dataset path (`<dataset-file>`) in `.csv`, `.tsv`, `.json`, or `.jsonl` format (`read_target`).
- Optional primary-key column name (`--key-col`) for duplicate ID checks.
- Optional missingness threshold (`--max-null-pct`, default `20.0`).
- Optional pasted sample rows and headers when local script execution is unavailable.

## Abstract Capability Contract

- `read_target`: inspect dataset format, encoding markers, header integrity, and record structure without mutating source files.
- `run_verifier`: execute `scripts/profile_tabular_dataset.py` offline in `--dry-run` or strict mode to collect deterministic profile stats and findings.
- `verify_state`: confirm row/column counts, exit code, and raw verifier JSON output on disk before issuing a readiness verdict.
- `emit_report`: output a prioritized dataset verdict (`CLEAN`, `NEEDS-CLEANING`, `BLOCKED`) with per-column metrics and remediation steps.

## Execution Protocol

1. Load `references/tabular-profiling-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` severity taxonomy, null token rules, IQR outlier formulas, and PII handling policy.
2. Run the offline deterministic profiler first via `run_verifier`:
   - `python scripts/profile_tabular_dataset.py <dataset-file> --dry-run --format json`
   - Add `--key-col <column>` when a primary key or unique record ID is expected.
   - Add `--max-null-pct <float>` (default `20.0`) only when domain tolerances differ from the default ceiling.
   - To enforce a non-zero exit gate on `CRITICAL` hazards in local or CI checks, omit `--dry-run`: `python scripts/profile_tabular_dataset.py <dataset-file> --format json`.
3. Verify structural and encoding integrity:
   - Check UTF-8 validity, BOM headers (`EF BB BF`), duplicate headers, empty header names, ragged row column counts, and malformed JSON/JSONL records.
   - Confirm exact duplicate rows and, when `--key-col` is supplied, duplicate key values.
4. Review column distributions and privacy risk:
   - Flag columns exceeding `--max-null-pct` missingness and columns mixing numeric, boolean, and string values.
   - Flag numeric outliers beyond `3 * IQR` as `MINOR` review signals (never drop outliers automatically without domain review).
   - Flag raw SSN (`CRITICAL`) and raw email/phone (`MODERATE`) pattern matches; never echo raw PII values in reports.
5. Produce a concise remediation plan separating structural blockers, cleaning transforms, and privacy/masking actions.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt readiness approval instead of guessing when:

1. **Missing or unsupported target**: No dataset path or sample rows are supplied, the file does not exist, or the format is outside `.csv`, `.tsv`, `.json`, `.jsonl`.
2. **Unmasked raw SSN or sensitive PII**: Raw SSN patterns appear in an unclassified dataset — block downstream sharing, analytics, or modeling (`BLOCKED`) and avoid copying raw PII into logs or reports.
3. **Corrupt encoding or structural mismatch**: Invalid UTF-8 bytes, duplicate/empty headers, or ragged rows prevent reliable column alignment; do not silently skip or truncate broken rows.
4. **Ambiguous key semantics**: When `--key-col` is missing from the dataset or duplicate IDs appear in a table expected to be unique, escalate before deduplicating arbitrarily.
5. **Post-compaction drift**: In multi-dataset profiling batches or after context compaction, stop before issuing final readiness verdicts until counts and verifier JSON output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/tabular-profiling-rules.md` manually against provided headers and sample rows, print `python scripts/profile_tabular_dataset.py <dataset-file> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or wide table drift:** Profile 10 columns per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | COL: <name> | DETAIL: <summary> | ACTION: <fix>`
- **Post-compaction re-anchoring:** After compaction or interrupted multi-file runs, re-anchor via `read_target` on the target dataset metadata and saved profiler JSON output, and confirm row/column counts via `verify_state` before summarizing findings.

## Output Contract

```markdown
## Tabular Dataset Profile - <dataset>

### Verdict & Summary
- Verdict: `CLEAN` | `NEEDS-CLEANING` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `format=<fmt> | rows=<n> | cols=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Column / Scope | Evidence (Redacted) | Remediation |
| :--- | :--- | :--- | :--- | :--- |

### Column Profile Highlights
| Column | Null % | Distinct | Types | Notes |
| :--- | :--- | :--- | :--- | :--- |

### Escalations & Next Steps
- Any `[ESCALATE]` items, masked PII actions, or unverified assumptions.
```

## Gotchas

- Treating `0`, `false`, or `"N/A"` inconsistently skews null percentages; document which literal tokens count as missing before comparing runs.
- In Python JSON parsing, `bool` subclasses `int`; check booleans before numerics so `true`/`false` flags are not counted as `1`/`0` outliers.
- Echoing example email addresses, phone numbers, or SSNs in audit reports leaks the exact PII you just detected; report counts and column names only.
- A `3 * IQR` outlier flag highlights extreme skew or unit glitches, not guaranteed bad data; verify with domain owners before deleting records.
