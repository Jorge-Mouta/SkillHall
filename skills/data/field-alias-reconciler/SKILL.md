---
name: field-alias-reconciler
description: "Builds a cross-table canonical field mapping registry reconciling column name aliases, key formats, unit scales, and timezone conventions so joins and aggregations do not silently double-count or mis-scale Use when merging data from two or more systems, exports, or tables where fields mean related things but use different names, units, key formats, or timezones Do not use for detecting schema version changes over time in one pipeline (route to data/schema-drift-auditor), defining business KPI formulas (route to data/metric-definition-auditor), or executing production schema migrations."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "field-aliases,unit-reconciliation,canonical-schema,join-keys,semantic-drift"
  status: "VERIFIED"
---

# Field Alias Reconciler

Merging `amount` in dollars with `amount_cents` in cents or joining `user_id` to `customer_external_id` silently corrupts numbers. Write a canonical mapping contract with explicit conversion rules and unmapped warnings. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Schema/column listings per source table with sample values (5 to 20 representative non-sensitive values per field)
- Data dictionary, producer documentation, or field descriptions supplied per source
- Target canonical table/join purpose (revenue reporting, user identity join, event merge)
- Known business keys and grain of each source table (one row per order vs one row per order line item)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `run_verifier` to run an offline deterministic local Python check on supplied CSV extracts verifying value-format patterns, unit ratio distributions (checking median ratio `amount_cents/amount` ~100), and key overlap rates.
- - `write_artifact` to save the canonical mapping registry as a Markdown or JSON artifact.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Record table grain first before matching fields: state grain per table (`1 row = 1 order`, `1 row = 1 order item line`, `1 row = 1 daily user snapshot`) — flag grain mismatches where joining directly would fan out and double-count metrics (`GRAIN_FANOUT_RISK` with expected join multiplicity factor).
2. Group candidate field aliases into Canonical Concepts (for example `canonical_user_id`, `order_total_amount_usd`, `created_at_utc`, `currency_code`) listing each source's physical field name, table name, data type, and evidence for mapping (`EXACT_NAME`, `DOC_CONFIRMED`, `SAMPLE_PATTERN_MATCH`, or `NAME_GUESS_ONLY` — never auto-approve `NAME_GUESS_ONLY` mappings without confirmation).
3. Check unit and currency scale per numeric concept: compare sample distributions and ratio checks (`amount_cents` integer values ~100x `amount` decimal -> `SCALE_FACTOR 100 cents per dollar`; distinguish USD vs EUR via `currency` column — flag missing currency code on money fields as `CURRENCY_UNVERIFIED` and forbid cross-currency summation without FX rate + date).
4. Check key format compatibility: `user_id` integer `1042` vs `uid` string `'usr_1042'` vs `'001042'` — normalize explicitly in registry (`strip_prefix('usr_')`, integer casting with overflow/null check, case normalization for emails ONLY on domain part or specified case-insensitive rule — do not lowercase case-sensitive IDs blindly); verify key uniqueness per table grain and overlap rate (join key collision rate / unmatched orphan count from local script or sample test -> report orphan percentage).
5. Check time & timezone semantics: `created_at` timestamp with offset vs naive local time vs Unix epoch seconds vs epoch milliseconds — require explicit canonical timezone `UTC` and conversion expression (`epoch_ms / 1000`, `local naive America/New_York -> UTC`) and flag naive timestamps without declared source timezone as `TIMEZONE_UNVERIFIED`.
6. Write Canonical Mapping Registry table with columns: Canonical Field, Canonical Type & Unit/Timezone, Source A Table.Field -> Transform Rule, Source B Table.Field -> Transform Rule, Confidence (`VERIFIED_DOC` / `VERIFIED_DATA` / `NEEDS_CONFIRMATION`), and Null-Semantics note (does null mean `0` or `unknown`? never coerce unknown null revenue to `$0` without flagging!).
7. Define Pre-Join Pre-Flight Checks (`run_verifier` verification queries/scripts): (1) uniqueness of join key per grain, (2) fan-out ratio check (output row count / input row count must equal expected ratio — flag unexpected >1.05 fan-out on 1:1 expected joins), (3) unit parity spot-check on shared matched keys (compare converted `amount_cents/100` against `amount` on same order IDs — report mismatch rate %!).

## STOP and escalation
- STOP before summing monetary amounts across currencies without explicit currency conversion table/date — block summation and mark `CURRENCY_UNVERIFIED`.
- Never silently cast ambiguous string IDs that collide after normalization (e.g., `'00123'` and `'123'` both -> `123` distinct accounts or `'A-01'` vs `'a-01'` case-fold collisions) — run collision check first and report collision count.
- STOP if grain fan-out is unaddressed on a financial aggregation — do not let users sum pre-join measures after 1:N join.
- ESCALATE to domain data owner on `NAME_GUESS_ONLY` mappings for high-stakes fields (revenue, refunds, user identity) lacking doc or value evidence.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Grain & Key Profile per source table (grain statement, primary key candidate, uniqueness, row count)
- Canonical Mapping Registry (canonical field, type/unit/timezone, per-source field + transform expression, confidence, null semantics)
- Risk flags (`GRAIN_FANOUT_RISK`, `CURRENCY_UNVERIFIED`, `TIMEZONE_UNVERIFIED`, `NAME_GUESS_ONLY`, normalization collisions with counts)
- Pre-Join `run_verifier` Verification Checks (fan-out ratio, orphan %, unit-parity mismatch % on shared keys)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If only column names are supplied with zero sample values or data dictionary, classify every non-identical-name mapping as `NEEDS_CONFIRMATION` (`NAME_GUESS_ONLY`) and provide suggested transforms in unverified draft state.
- For wide schemas (>100 columns per source), prioritize fields used in target joins, filters, and aggregations and list unmapped columns explicitly in an `UNMAPPED` appendix.
- When date formats are mixed (`MM/DD/YYYY` vs `DD/MM/YYYY`), test day>12 disambiguation samples and flag ambiguous dates (day<=12) count rather than guessing.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
