# ETL Pipeline Reliability Rules

Reference taxonomy, detection rules, and remediation patterns for `etl-pipeline-auditor`. All static checks are read-only and offline.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Atomicity and Transaction Safety](#atomicity-and-transaction-safety)
- [Error Handling and Dead-Letter Queues](#error-handling-and-dead-letter-queues)
- [Idempotency and Atomic File Writes](#idempotency-and-atomic-file-writes)
- [Portability, Watermarks, and Ingest Validation](#portability-watermarks-and-ingest-validation)
- [Remediation Patterns](#remediation-patterns)

## Severity Taxonomy

| Severity | Definition | Rule Codes | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Patterns that can silently destroy or drop production data during retries or partial failures. | `NON_ATOMIC_TRUNCATE_INSERT`, `SWALLOWED_ROW_ERROR` | Verdict `BLOCKED`; exit code `1` in strict mode. Fix before deployment. |
| `MODERATE` | Reliability hazards that risk duplicate rows, truncated output files, unportable runs, or runaway full-table reloads. | `UNSAFE_DIRECT_OVERWRITE`, `NON_IDEMPOTENT_INSERT`, `HARDCODED_LOCAL_PATH`, `UNBOUNDED_SELECT_STAR` | Verdict `NEEDS-HARDENING`; remediate prior to scaling or automated backfill. |
| `MINOR` | Preventive data-contract gap at pipeline ingestion boundaries. | `MISSING_SCHEMA_VALIDATION` | Add explicit schema validation and row-count reconciliation. |

## Atomicity and Transaction Safety

- **Non-atomic `TRUNCATE` + `INSERT` (`NON_ATOMIC_TRUNCATE_INSERT`, `CRITICAL`):**
  - If a script executes both `TRUNCATE [TABLE]` and `INSERT INTO` without an explicit transaction wrapper (`BEGIN`/`START TRANSACTION` + `COMMIT`, or Python context managers such as `with conn:` / `with engine.begin():` / `with conn.transaction():` or explicit `rollback()` paired with `commit()`), any failure between the two statements leaves the destination table empty.
  - Engine caveat: MySQL and Oracle implicitly commit on `TRUNCATE`; on those engines use staging-table swap or `DELETE` + `INSERT` inside a transaction.

## Error Handling and Dead-Letter Queues

- **Swallowed row errors (`SWALLOWED_ROW_ERROR`, `CRITICAL`):**
  - In Python (`.py`): any `except` handler whose body executes only `pass`, `continue`, or `...` (ellipsis) silently drops failed rows or batches with zero observability.
  - In SQL (`.sql`): PL/pgSQL `EXCEPTION WHEN ... THEN NULL;` silently ignores write or cast failures.
  - In YAML (`.yml`/`.yaml`): `ignore_errors: true`, `continue_on_error: true`, or `on_error: skip|ignore|continue` without a sibling `dead_letter`, `dlq`, or `quarantine` sink.
  - Required remediation: route malformed records to a dead-letter queue/table storing source identifier, timestamp, error class/message, and payload reference, plus emit a metric/alert threshold.

## Idempotency and Atomic File Writes

- **Unsafe direct file overwrite (`UNSAFE_DIRECT_OVERWRITE`, `MODERATE`):**
  - Opening a target data file directly with write mode (`"w"`, `"wb"`, `"wt"`, `"w+"`) truncates existing output before the new write completes. A crash mid-write leaves a partial or zero-byte file.
  - Safe pattern: write to a temporary file in the same directory (`tempfile.NamedTemporaryFile(..., dir=target.parent, delete=False)`), flush and `fsync` if required, then atomically swap via `replace` / `rename`.
- **Non-idempotent `INSERT INTO` (`NON_IDEMPOTENT_INSERT`, `MODERATE`):**
  - Bare `INSERT INTO <table>` without `ON CONFLICT`, `MERGE`, `ON DUPLICATE KEY`, `INSERT OR IGNORE`/`REPLACE`, `WHERE NOT EXISTS`, or a preceding transactional `DELETE` duplicates rows whenever a job retries or backfills.
  - Never guess the deduplication key: confirm natural primary key or surrogate idempotency key with the data owner.

## Portability, Watermarks, and Ingest Validation

- **Hardcoded local paths (`HARDCODED_LOCAL_PATH`, `MODERATE`):**
  - References to `/tmp/`, `/var/tmp/`, or Windows drive paths (`C:\`, `D:\`) fail across containers, schedulers, and parallel workers, and risk cross-job collisions.
  - Parameterize paths via CLI arguments, runtime config, or managed object-store URIs.
- **Unbounded `SELECT *` extraction (`UNBOUNDED_SELECT_STAR`, `MODERATE`):**
  - `SELECT * FROM <table>` lacking a `WHERE`, `LIMIT`, `FETCH FIRST`, `TABLESAMPLE`, partition predicate (`event_date`, `ds =`, `ingestion_date`), or watermark column (`updated_at`, `created_at`) triggers full-table scans, OOM failures, and schema-drift breakage.
- **Missing schema validation (`MISSING_SCHEMA_VALIDATION`, `MINOR`):**
  - Python ETL scripts reading files (`read_csv`, `read_parquet`, `read_json`, `csv.reader`, `csv.DictReader`, `json.load`) without checking expected columns, types, or contract validators (`schema`, `validate`, `pydantic`, `pandera`, `jsonschema`, `great_expectations`, `expected_cols`, `required_columns`, `assert`) risk propagating malformed extracts downstream.

## Remediation Patterns

1. **Staging swap / transaction:** Load into a staging table, validate row count and schema, then swap or commit atomically.
2. **Dead-letter routing:** Capture parse exceptions with row context into a DLQ sink and fail the job if reject rate exceeds threshold.
3. **Atomic file publish:** Write `.tmp` in the target directory, close cleanly, then call atomic replace.
4. **Incremental watermark:** Filter source queries using explicit column projections and `[window_start, window_end)` bounds.
