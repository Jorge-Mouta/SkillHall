---
name: table-context-packet-builder
description: "Builds token-budgeted context packets from large tables or CSV extracts combining schema, aggregate profiles, and explicitly labeled sample rows so agents never mistake samples for full-table totals Use when a table has thousands or millions of rows and cannot fit into an agent's context window, yet a user needs questions answered accurately about it Do not use for profiling full datasets without context constraints (route to data/tabular-dataset-profiler), executing SQL aggregations on a live warehouse, or cleaning/repairing source data."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "tabular-context,sampling-disclosure,token-budget,data-packet,aggregation-guard"
  status: "VERIFIED"
---

# Table Context Packet Builder

Hand an agent 50 random CSV rows and ask for total revenue, and it will confidently sum 50 rows. Separate Full-Population Aggregates (computed by code, never sampled) from Labeled Sample Rows (for qualitative shape only). Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Table or CSV file path / extract with column names, row count (exact if computed, else labeled unknown), and file size
- User's analytical question(s) to support (filter conditions, grouping columns, target metrics)
- Hard token budget for the table context packet
- Privacy/redaction rules for direct identifiers (email, phone, full name columns) before rows enter context

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `run_verifier` to run an offline deterministic local aggregation script (Python stdlib `csv`/`sqlite3` on supplied local file, read-only) for exact population aggregates and reservoir/deterministic sample selection — never estimate totals mentally from rows.
- - `write_artifact` to write the packet manifest and redacted packet text to declared output paths when requested.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Define question-driven packet sections: (1) Table Metadata & Provenance block (source file name, SHA-256 content hash, total row count exact from local row counter, byte size, extraction timestamp UTC, column list with inferred types), (2) Exact Full-Population Aggregates for question-relevant metrics (computed by `run_verifier` over ALL rows locally — never from sample!), (3) Column Cardinality & Null-Rate summary for filter/group columns, and (4) Labeled Sample Rows block.
2. Enforce strict sample labeling on every sample section: header `[SAMPLED ROWS — NOT FOR TOTALS OR RANKINGS]`, exact sample method stated (`first N rows (order-biased)` vs `deterministic stride k` vs `seeded reservoir sample seed=42 of size N` — never call convenience head/tail sample 'random'), sample row count `n_sample` vs population row count `N_total` and sample fraction `n_sample/N_total` (`< 1%` etc.).
3. Select sample strategy matched to analytical purpose: default seeded reservoir or stratified sample for unbiased qualitative view; add targeted edge-case/stratum samples (minimum/maximum values, rare categories present in full-population group counts) explicitly labeled `[TARGETED-STRATUM SAMPLE]` so stratification weights are never misread as population proportions.
4. Budget token allocation explicitly before emitting: allocate ~15% tokens to schema/metadata, ~35% to precomputed exact aggregates & group summaries (much denser and more accurate than raw rows!), ~50% to sample rows and notes; compute estimated tokens (`chars/4`) and trim sample row count — never truncate columns silently mid-cell or drop aggregate caveats to fit.
5. Apply privacy & safety filter before sample inclusion: drop/hash/mask direct identifier columns per supplied policy, scan for unexpected secrets in free-text columns, and note which columns were excluded from sample display.
6. Attach Answer Contract rules inside packet footer: (a) For any question about totals, counts, averages, group rankings, or percentages over the full table, answer ONLY from Section 2 Precomputed Aggregates or re-run local aggregation — NEVER sum/average Section 4 sample rows; (b) For qualitative questions about typical formats/values/patterns, cite `[SAMPLED]` tag and sample size; (c) If question asks for a group breakdown not precomputed in Section 2, state `GROUP NOT PRECOMPUTED — run local aggregation script` rather than estimating from sample.
7. Verify via `verify_state` that aggregate sums in packet equal `run_verifier` script output on the complete file (reconciliation check `sum of group counts == N_total` when groups partition population, flagging null-key group explicitly!).

## STOP and escalation
- STOP before presenting sample-derived averages or sums as full-table metrics — label sample aggregates if computed for inspection `SAMPLE-ONLY ESTIMATE` with `n_sample` and warning, and require full-table script run for exact values.
- Never claim 'representative random sample' for `head(N)` first-N-row selection — label `HEAD_SAMPLE (order-dependent)` explicitly.
- STOP before including raw direct PII or secrets in packet when redaction policy supplied — mask first.
- ESCALATE if file is corrupt/unparseable or schema delimiter unknown after inspection — report parse errors and exact row line number rather than dropping malformed rows silently.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Packet Section 1: Table Provenance & Schema (exact row count N_total, SHA-256 hash, types, excluded columns)
- Packet Section 2: Exact Full-Population Aggregates (computed via `run_verifier` on all rows, with query/filter scope stated)
- Packet Section 3: Sample Block with mandatory header `[SAMPLED ROWS — NOT FOR TOTALS]`, method, seed, `n_sample`, sample fraction
- Budget Report (`chars/4` token estimate vs budget, rows included vs omitted) and Answer Contract rules
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If exact full-table aggregation cannot be executed (file remote/unreadable), build schema+sample-only packet and stamp Section 2 `NOT COMPUTED — full-table totals [UNRESOLVED]`, forbidding total claims from sample.
- If exact row count unknown because file is streaming/infinite, cap read to declared max scan rows and mark coverage `PARTIAL FILE SCAN (first M rows)` rather than full-population N.
- When free-text columns blow up row token width, truncate only sample free-text preview with explicit `…[truncated]` marker inside cell and note truncated column names — never truncate metric numbers.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
