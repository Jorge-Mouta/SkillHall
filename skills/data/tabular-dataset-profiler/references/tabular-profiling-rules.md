# Tabular Dataset Profiling Rules

Reference taxonomy, statistical formulas, and privacy safeguards for `tabular-dataset-profiler`. All checks run deterministically offline without modifying source datasets.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Structural and Encoding Checks](#structural-and-encoding-checks)
- [Missingness and Duplicate Checks](#missingness-and-duplicate-checks)
- [Type Drift and Outlier Detection](#type-drift-and-outlier-detection)
- [PII Pattern Detection and Redaction](#pii-pattern-detection-and-redaction)
- [Remediation Decision Matrix](#remediation-decision-matrix)

## Severity Taxonomy

| Severity | Definition | Rule Codes | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Structural corruption, unreadable encoding, or raw high-sensitivity PII that breaks parsing or creates immediate exposure risk. | `ENCODING_ERROR`, `EMPTY_HEADER`, `DUPLICATE_HEADER`, `RAGGED_ROW`, `MALFORMED_RECORD`, `PII_SSN` | Verdict `BLOCKED`; exit code `1` in strict mode. Halt analytics/modeling until remediated. |
| `MODERATE` | Quality degradation, key integrity defects, or direct contact PII that can silently skew aggregates or violate privacy handling. | `UTF8_BOM`, `EMPTY_DATASET`, `KEY_COLUMN_MISSING`, `DUPLICATE_KEY`, `DUPLICATE_ROW`, `HIGH_MISSINGNESS`, `MIXED_DATA_TYPE`, `PII_EMAIL`, `PII_PHONE` | Verdict `NEEDS-CLEANING`; clean, classify, or confirm intentional semantics before production use. |
| `MINOR` | Statistical anomalies worth reviewing with domain owners before filtering or modeling. | `NUMERIC_OUTLIER` | Document and inspect extremes; never drop automatically without business verification. |

## Structural and Encoding Checks

- **UTF-8 validity (`ENCODING_ERROR`, `CRITICAL`):** Decode raw bytes strictly as UTF-8 first. If decoding fails, fall back to replacement characters only to finish inspecting the file and emit a `CRITICAL` finding.
- **UTF-8 BOM (`UTF8_BOM`, `MODERATE`):** Detect leading `EF BB BF` bytes. BOM headers corrupt the first CSV/TSV column name in naive parsers and break downstream joins.
- **Header integrity (`EMPTY_HEADER`, `DUPLICATE_HEADER`, `CRITICAL`):**
  - Trim surrounding whitespace when checking empty headers (`""` or `"   "`).
  - Detect duplicate header names (exact or whitespace-trimmed). Duplicate names cause silent dictionary key overwrites during ETL ingestion.
- **Ragged rows (`RAGGED_ROW`, `CRITICAL`):**
  - For `.csv`/`.tsv`, every data row must match the exact header column count.
  - For array-based `.json`/`.jsonl` row lists, every row must match the first row's length.
- **Malformed records (`MALFORMED_RECORD`, `CRITICAL`):**
  - Invalid JSON lines in `.jsonl` or non-object/non-list entries in tabular `.json` datasets must be reported rather than silently skipped.
- **Empty dataset (`EMPTY_DATASET`, `MODERATE`):**
  - Zero-byte files or header-only files with zero data rows trigger a `MODERATE` finding so callers do not confuse an empty extract with a clean load.

## Missingness and Duplicate Checks

- **Standard missing tokens:** Treat `None`, empty string `""`, whitespace-only strings, and case-insensitive tokens `na`, `n/a`, `null`, `none`, `nan` as missing values.
- **Default ceiling:** `--max-null-pct` defaults to `20.0`. Any column with `(null_count / total_rows) * 100.0 > max_null_pct` emits `HIGH_MISSINGNESS` (`MODERATE`).
- **Exact duplicate rows (`DUPLICATE_ROW`, `MODERATE`):** Compare normalized row representations (preserving column order) and count duplicates beyond the first occurrence.
- **Primary-key uniqueness (`DUPLICATE_KEY`, `MODERATE`):** When `--key-col` is provided:
  - If the column does not exist in the dataset schema, emit `KEY_COLUMN_MISSING` (`MODERATE`).
  - Ignore null key cells for duplicate counting (nulls are tracked via missingness), and count repeated non-null key values.

## Type Drift and Outlier Detection

- **Value type classification order:**
  1. Missing token -> excluded from non-null type counts.
  2. Boolean (`bool` in JSON, or lowercase `true`/`false` strings in CSV/TSV) -> `bool`.
  3. Finite numeric (`int`/`float` in JSON excluding `bool`, or numeric string parsing to a finite float in CSV/TSV) -> `numeric`.
  4. Everything else -> `string`.
- **Mixed type drift (`MIXED_DATA_TYPE`, `MODERATE`):** Flag any column containing more than one observed non-null type (e.g., `numeric` mixed with `string` such as `"120.5"` and `"pending"` or `"$120"`).
- **Extreme numeric outliers (`NUMERIC_OUTLIER`, `MINOR`):**
  - Compute only when a column contains at least `4` finite numeric values.
  - Compute `Q1` (25th percentile) and `Q3` (75th percentile) via inclusive quartiles (`statistics.quantiles(..., n=4, method="inclusive")`).
  - `IQR = Q3 - Q1`.
  - When `IQR > 0`, define extreme fences: `lower = Q1 - 3.0 * IQR`, `upper = Q3 + 3.0 * IQR`.
  - Values strictly `< lower` or `> upper` are flagged as `3x IQR` extreme outliers. Report count, fence bounds, and column min/max.

## PII Pattern Detection and Redaction

Never echo raw matched PII strings in audit reports, JSON findings, or sample lists.

| Pattern Class | Code | Severity | Match Scope |
| :--- | :--- | :--- | :--- |
| Raw US SSN | `PII_SSN` | `CRITICAL` | Hyphenated 9-digit SSN format excluding invalid area/group/serial prefixes (`000`, `666`, `9xx`, `-00-`, `-0000`). |
| Raw Email | `PII_EMAIL` | `MODERATE` | Standard local-part `@` domain `.` TLD pattern. |
| Raw Phone | `PII_PHONE` | `MODERATE` | North American / `+1` formatted phone numbers with separators (`-`, `.`, space, or parentheses), evaluated only when a value did not already match `PII_SSN`. |

When PII is detected:
- Report column name, finding code, severity, and hit count only.
- Require explicit classification, masking/hashing, or removal before publishing the dataset for analytics or training.

## Remediation Decision Matrix

1. **Structural or encoding failure (`CRITICAL`):** Fix upstream export delimiter, quoting, UTF-8 encoding, or header generation; re-run profiler before downstream ingestion.
2. **Raw SSN (`CRITICAL`):** Quarantine the raw file immediately, strip or tokenize the column at the source extract boundary, and verify access logs.
3. **Contact PII (`MODERATE`):** Confirm lawful purpose, apply hashing/redaction for non-privileged consumers, or isolate in a restricted zone.
4. **High missingness / mixed types / duplicates (`MODERATE`):** Document imputation rules, cast/reject malformed strings, and resolve duplicate IDs deterministically at the source key.
5. **Outliers (`MINOR`):** Check for unit-mix errors (cents vs. dollars, seconds vs. milliseconds) or genuine heavy-tail events before applying winsorization or filters.
