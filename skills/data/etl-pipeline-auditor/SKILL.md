---
name: etl-pipeline-auditor
description: Audit ETL and batch data pipeline scripts in .py, .sql, and .yml files for operational data-loss hazards including non-idempotent INSERT or APPEND loads without upsert or deduplication keys, non-atomic TRUNCATE plus INSERT without a transaction wrapper, unsafe direct file overwrites instead of temp-file plus rename, swallowed row-parse errors without dead-letter queues, missing schema validation at ingest, hardcoded local paths, and unpartitioned full-table reloads. Use when reviewing batch jobs, ingestion DAGs, or warehouse reload scripts before deployment. Do not use for profiling a single CSV file's nulls or outliers, auditing web scraper robots.txt etiquette, auditing SQL query index hints, or auditing GitHub Actions CI permissions.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "etl,pipeline,idempotency,dlq,reliability,batch,data-loss"
  status: "VERIFIED"
---

# etl-pipeline-auditor

Audit `.py`, `.sql`, and `.yml`/`.yaml` ETL and batch data pipeline code for operational data-loss, silent corruption, and non-idempotent reload hazards before deployment. Favor deterministic static checks, explicit dead-letter handling, atomic writes, and safe transaction boundaries.

## Inputs Expected

- Target ETL file or directory path (`<target-path>`) containing `.py`, `.sql`, `.yml`, or `.yaml` pipeline code (`read_target`).
- Optional `--ignore` list of extra directories to skip alongside defaults.
- Optional inline pipeline snippets when local verifier execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: discover `.py`, `.sql`, `.yml`, and `.yaml` ETL files under the target path without mutating code.
- `read_target`: inspect transaction wrappers, exception handlers, write patterns, ingest validation, and path configuration.
- `run_verifier`: execute `scripts/audit_etl_pipeline.py` offline in `--dry-run` or strict mode to collect deterministic findings.
- `propose_diff`: emit minimal safe fixes (transaction blocks, DLQ routing, atomic temp+replace, `MERGE`/`ON CONFLICT`, watermark filters); never silently rewrite production jobs.
- `verify_state`: confirm scanned file counts, exit code, and raw verifier JSON output before issuing a verdict.
- `emit_report`: output a prioritized reliability verdict (`SAFE`, `NEEDS-HARDENING`, `BLOCKED`) with actionable remediations.

## Execution Protocol

1. Load `references/etl-reliability-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` severity taxonomy, transaction atomicity rules, idempotency patterns, and dead-letter queue (DLQ) checklist.
2. Run the deterministic static verifier first via `run_verifier`:
   - `python scripts/audit_etl_pipeline.py <target-path> --dry-run --format json`
   - Pass `--ignore <csv>` only when generated or vendored directories must be excluded.
   - To enforce a non-zero exit gate on `CRITICAL` hazards in local or CI checks, omit `--dry-run`: `python scripts/audit_etl_pipeline.py <target-path> --format json`.
3. Inspect high-risk data-loss hazards (`CRITICAL`):
   - `TRUNCATE` + `INSERT` in the same script without an explicit transaction wrapper (`BEGIN`/`COMMIT` or transactional context manager).
   - Swallowed row-parse or load exceptions (`except ...: pass` / `continue` / `...`, PL/pgSQL `EXCEPTION WHEN ... THEN NULL`, or YAML `ignore_errors: true`) lacking dead-letter logging or quarantine routing.
4. Inspect operational reliability hazards (`MODERATE` / `MINOR`):
   - Direct `open(..., "w")` overwrites of data output files without atomic temp-file + replace semantics.
   - `INSERT INTO` loads without `ON CONFLICT`, `MERGE`, `ON DUPLICATE KEY`, or deduplication guards.
   - Hardcoded local paths (`/tmp/`, `C:\`) that break portability and concurrent runners.
   - Unbounded `SELECT * FROM` full-table extractions missing watermark, partition, or `WHERE`/`LIMIT` filters.
   - Data ingestion code lacking explicit schema or contract validation (`MINOR`).
5. Deliver minimal, prioritized remediation steps grouped by severity without altering pipeline semantics unconfirmed.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt production deployment approval instead of guessing when:

1. **Missing or unsupported target**: No ETL file, directory path, or snippet is provided, or the target contains no `.py`, `.sql`, or `.yml`/`.yaml` files.
2. **Destructive non-atomic reload**: `TRUNCATE` followed by `INSERT` runs outside a transaction boundary (`BLOCKED`) — a mid-run failure wipes destination tables.
3. **Silent row drop**: Row-parse or ingestion exceptions are swallowed with `pass`/`continue` and zero dead-letter queue (DLQ) or quarantine record — data disappears invisibly.
4. **Unverified business idempotency key**: Do not invent a natural primary key or deduplication column for `MERGE`/`ON CONFLICT` without confirming uniqueness semantics with the data owner.
5. **Post-compaction drift**: In multi-file pipeline audits or after context compaction, stop before approving deployment until scanned files and verifier JSON output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/etl-reliability-rules.md` manually against the supplied code, print `python scripts/audit_etl_pipeline.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large DAG repository:** Audit one pipeline file or stage per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <path:line> | FIX: <minimal remediation>`
- **Post-compaction re-anchoring:** After compaction or interrupted batch audits, re-anchor via `read_target` on the active target list and saved verifier JSON output, and confirm finding counts via `verify_state` before summarizing conclusions.

## Output Contract

```markdown
## ETL Pipeline Reliability Audit - <target>

### Verdict & Summary
- Verdict: `SAFE` | `NEEDS-HARDENING` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Sequence
1. **Blockers (`CRITICAL`)**: wrap destructive reloads in transactions and add DLQ routing for bad rows.
2. **Hardening (`MODERATE`)**: convert direct writes to atomic temp+replace, add idempotency guards, parameterize paths, and bound extractions.
3. **Observability (`MINOR`)**: add ingest schema validation and row-count reconciliation checks.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified idempotency keys, or skipped files.
```

## Gotchas

- `TRUNCATE` is transactional in PostgreSQL and DuckDB but triggers an implicit commit in MySQL and Oracle; verify target engine semantics before assuming a `BEGIN`/`COMMIT` block rolls back cleanly.
- Catching bad rows into a DLQ without recording source offset, raw payload hash, and error reason turns quarantine into an unusable dump.
- Writing to `<target>.tmp` and renaming across different filesystems fails with cross-device link errors; create the temp file in the destination directory before replacing.
- A `DELETE` + `INSERT` or `INSERT ... ON CONFLICT` guard still duplicates rows if the natural key lacks a database `UNIQUE` constraint.
