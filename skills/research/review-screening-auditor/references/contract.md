# Contract: review-screening-auditor

## Scope
Deterministic local audit of an explicit single-source new-review screening ledger. Records, reports, and studies are distinct; multiple reports may map to one study. Screening decisions are supplied by people. Missing full text, unresolved decisions, and disagreements remain unknown. Do not decide study eligibility or make medical claims. Broader PRISMA variants are manual.

Primary references (paraphrased): the PRISMA 2020 flow diagram visualizes screening phases and identified/included/excluded counts with reasons and has multiple variants (https://www.prisma-statement.org/prisma-2020-flow-diagram); the PRISMA 2020 reporting statement provides reporting guidance (https://www.prisma-statement.org/prisma-2020).

## Capability contract
- `read_target`: read only `--input` JSON; no network, environment reads, exec, subprocess, or file writes.
- `check_ref`: validate IDs, duplicate links, disagreement targets, and study membership.
- `run_verifier`: apply stable rules; no eligibility judgment.
- `verify_state`: compute stage counts and compare each supplied total independently.
- `emit_report`: one JSON object to stdout; exit codes 0/1/2.

## CLI
`python scripts/audit.py --input <ledger.json> --format json [--dry-run]`
- `--input` required path to one ledger object.
- `--format json` required value; only `json` is accepted.
- `--dry-run` accepted; behavior is identical and read-only.
`fixtures/cases.json` is a test array, not a direct ledger input.

## Input schema
Top-level object keys: `schema_version` (`1.0`), `review_id` (nonempty string), `source_mode` (`single-source-new-review`), `records` (nonempty array), `reports` (array), `studies` (array), `disagreements` (array), `stage_totals` (object).

Record fields: `record_id` (unique nonempty string), `duplicate_of` (null or canonical non-duplicate record ID; duplicates must be excluded from screening), `screening_decision` (`include`, `exclude`, or `unresolved`), `screening_by` (nonempty string), `exclusion_reason` (required when decision is `exclude`).

A report must originate from a canonical record. Excluded records cannot advance to reports; unresolved records can have pending report retrieval but must not have a finalized report decision. An included record with no report sought remains unresolved.

Report fields: `report_id` (unique), `record_id` (existing record), `sought`/`retrieved`/`assessed` (booleans), `screening_decision` (`include`, `exclude`, `unresolved`, or null when not assessed), `screening_by` (required for any non-null decision), `exclusion_reason` (required when assessed and excluded), `study_id` (required when assessed and included; null otherwise). Multiple reports may share a study ID.

Study fields: `study_id` (unique), `report_ids` (nonempty array of existing report IDs; no duplicates; each report's `study_id` must match).

Disagreement fields: `id`, `target_type` (`record` or `report`), `target_id`, `resolved` (boolean), `resolution` (required when resolved is true). An unresolved disagreement must not target a finalized `include` or `exclude`; unknown stays unknown.

`stage_totals` requires nonnegative integers for: `records_identified`, `records_after_duplicates`, `reports_sought`, `reports_not_retrieved`, `reports_assessed`, `reports_excluded`, `reports_included`, `studies_included`.

## Stage reconciliation
- `records_identified`: length of `records`.
- `records_after_duplicates`: `records_identified` minus records with non-null `duplicate_of`.
- `reports_sought`: reports with `sought: true`.
- `reports_not_retrieved`: reports with `sought: true` and `retrieved: false`.
- `reports_assessed`: reports with `assessed: true`.
- `reports_excluded`: assessed reports with decision `exclude`.
- `reports_included`: assessed reports with decision `include`.
- `studies_included`: studies containing at least one included report.
Each stage is compared only to its matching supplied total. Report and study counts are never conflated.

## Stable rules and severities
ERROR (exit 2): `malformed_json`, `unreadable_input`, `invalid_type`, `missing_evidence`, `unsupported_schema`, `unsupported_scope`.

FAIL (exit 1): `duplicate_record_id`, `duplicate_report_id`, `duplicate_study_id`, `self_duplicate_link`, `unknown_duplicate_target`, `invalid_duplicate_target`, `invalid_record_report_link`, `unknown_record_ref`, `unknown_report_ref`, `missing_exclusion_reason`, `missing_study_id`, `unresolved_disagreement_finalized`, `unknown_disagreement_target`, `invalid_stage_transition`, `premature_decision`, `unresolved_report_has_study`, `unassessed_report_has_study`, `excluded_report_has_study`, `duplicate_study_report_ref`, `study_membership_mismatch`, `missing_study_link`, `empty_study`, `missing_resolution`, `count_mismatch`.

WARN (exit 0): `unresolved_screening`, `unresolved_disagreement`, `missing_full_text`, `unresolved_assessment`.

## STOP and escalation
STOP with ERROR for malformed/unreadable input, unsupported schema/scope, missing required evidence, or invalid types. FAIL rules are not auto-repaired. WARN findings stay unknown and are escalated to a human. Eligibility, disagreement resolution, broader PRISMA variants, and medical claims are out of scope and manual.

## Output contract
One JSON object only: `{"status":"PASS|FAIL|WARN|ERROR","findings":[{"kind":"stable-rule","record":{...}}]}`. Exit 0 for PASS/WARN, 1 for FAIL, 2 for ERROR/malformed/unreadable. No file writes, network, environment reads, exec, or subprocess.

## Degraded-mode fallback
If input is unreadable/malformed, emit `unreadable_input`/`malformed_json` with ERROR and exit 2. If no local tool run is available, state `[UNVERIFIED-LOCAL-RUN]` and use this contract manually; do not claim execution or PASS without evidence. If the case is out of scope or requires judgment, stop and escalate.

## Mechanical verification scope and limitations
Layer 1 deterministic checks only. Empirical Gate 7 is deferred. The script does not verify search completeness, PRISMA variant suitability, human screening quality, or medical claims, and does not execute external tools. Catalog `status: "VERIFIED"` is a legacy label only.

## Fixtures
- `fixtures/cases.json`: 10 independent cases (PASS, distinct mutations, malformed, missing evidence).
- `fixtures/trigger-suite.json`: routing thresholds and disjoint train/validation sets.
- `fixtures/eval-suite.json`: 4 authored tasks; `[UNVERIFIED-LOCAL-RUN]`.