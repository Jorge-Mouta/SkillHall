---
name: dataset-snapshot-pin-auditor
description: "Audits data pipelines and analysis scripts for mutable input references (live tables, un-timestamped SQL queries, unhashed remote CSV URLs, sliding date windows) so results can be reproduced from immutable snapshots Use when you have a dataset pipeline, training data build script, or analysis notebook and need to verify that its input data can be reproduced byte-for-byte or query-exactly later Do not use for auditing full computational reproducibility of software environments and seeds (route to research/reproducibility-auditor), auditing ETL orchestration DAG scheduling, or checking cryptographic code signatures."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "dataset-pinning,snapshot-immutability,reproducibility-inputs,lineage-pins,mutable-queries"
  status: "VERIFIED"
---

# Dataset Snapshot Pin Auditor

Pinning code in git does not pin the data it read. If inputs come from live tables or un-timestamped URLs, tomorrow's run reads different rows under the same code commit. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Data build or ETL ingestion code/SQL files and config manifests (YAML/JSON/TOML) with source locations and query strings
- Any manifest or lockfile of resolved data snapshots (dataset versions, object storage URIs with version IDs, content digests, row counts)
- Orchestration schedule parameters (runtime date macros like `current_date`, `today`, `now()`)
- Sample input manifests or data catalog snapshot IDs supplied

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to locate SQL queries against un-snapshotted tables, runtime date macros, and remote URLs lacking digest fields in pipeline configs.
- - `run_verifier` to compute SHA-256 of supplied local input snapshot files and compare against recorded digests in manifest.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Inventory every external data input source per pipeline step: source type (`WAREHOUSE_TABLE`, `OBJECT_STORAGE_FILE`, `REMOTE_HTTP_CSV`, `LOCAL_FILE`, `API_FEED`, `STREAM_TOPIC`), reference string (table name, bucket URI, URL, file path), and how version identity is specified.
2. Classify pin strength per input into 4 levels: `PIN_IMMUTABLE_DIGEST` (content SHA-256 digest verified/recorded OR object-storage immutable version ID), `PIN_SNAPSHOT_ID` (warehouse snapshot/time-travel clause or dataset version tag with immutable semantics — note warehouse time-travel has retention limits, flag expiry horizon if known), `PIN_DATE_PARTITION_ONLY` (fixed date partition filter but mutable partition table where rows can be backfilled/late-arriving rewritten -> flag `MUTABLE_PARTITION_RISK`), or `UNPINNED_MUTABLE` (live table `FROM prod.users` with no snapshot, URL without digest, latest-API endpoint).
3. Audit date/time macros in SQL and configs: flag `CURRENT_DATE`, `NOW()`, `today`, `{{ ds }}` evaluated at run time without a pinned `AS_OF_DATE` / run parameter passed explicitly from an immutable run manifest as `SLIDING_WINDOW_UNPINNED` — re-running job on a different day silently reads a different time window even on fixed tables.
4. Audit local relative file paths in version control: files tracked in Git commit are pinned **by commit SHA** (record commit SHA, note working-tree modifications via dirty check override), while uncommitted local files (`data/raw/latest.csv` untracked or `.gitignore`d) lack version identity -> mark `LOCAL_UNTRACKED_INPUT` requiring content hash recording.
5. Check completeness of snapshot manifest fields: for every input require `source_uri_or_table`, `snapshot_or_version_id`, `content_sha256` (for files) OR `snapshot_timestamp_utc_and_query_hash` (for warehouse snapshot queries), `row_count` (expected row count to detect silent upstream change), and schema fingerprint (column names/types hash) — flag missing fields per input.
6. Design minimal pinning remediation without executing data downloads: propose `AS_OF_TIMESTAMP` parameter pinned in run manifest, content-addressed object key or immutable release URL, explicit `SELECT col1, col2` column projection instead of `SELECT *` (schema additions won't silently alter feature order!), and a `snapshot-manifest.json` lockfile recording resolved digests + row counts at materialization time.
7. Verify state via `verify_state` on supplied local snapshots: compute SHA-256 over exact local bytes and compare with recorded manifest digest; any mismatch triggers `[ESCALATE]` integrity mismatch and blocks certifying snapshot reproducibility.

## STOP and escalation
- STOP before downloading large external datasets or querying production warehouses to 'check what is there now' — that reads a mutable later state and violates non-mutation scope; inspect configs and local supplied snapshots only.
- Never mark an input `PIN_IMMUTABLE_DIGEST` if digest is missing or mismatched — local hash mismatch is an integrity blocker.
- Do not certify full end-to-end reproducibility of models/results — this audits **input snapshot pinning**; runtime/library/random-seed reproducibility belongs to `research/reproducibility-auditor`.
- ESCALATE if manifest digest mismatch found on supplied local file (potential data corruption or silent overwrite).
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Input Source Pin Inventory (source ID, type, reference, current pin level `PIN_IMMUTABLE_DIGEST` / `PIN_SNAPSHOT_ID` / `PIN_DATE_PARTITION_ONLY` / `UNPINNED_MUTABLE`)
- Mutable-Input Findings with severity (`BLOCKER_UNPINNED_INPUT` for unpinned primary training/analysis inputs, `WARN_MUTABLE_PARTITION` for backfillable date partitions, `SLIDING_WINDOW_UNPINNED` for unpinned date macros)
- Proposed `snapshot-manifest.json` lockfile template with resolved fields (`source_uri`, `version_id`, `sha256`, `row_count`, `as_of_timestamp_utc`, `query_sha256`)
- Required columns projection (`SELECT *` replacements) and handoff note for `research/reproducibility-auditor` on code/seed environment
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If upstream remote sources cannot be hashed without downloading them (not authorized), emit exact `sha256sum` or Python hashing command for operator to run after snapshotting and mark current upstream digest `[UNRESOLVED]`.
- When SQL runs through dbt/template macros not rendered locally, mark macro-resolved table names `[UNRESOLVED]` and audit macro logic / target snapshot overrides in config.
- For streaming sources where immutable snapshots aren't native, require bounded micro-batch watermark windows (`window_start_utc`/`window_end_utc` + committed offset snapshot IDs) pinned per run.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
