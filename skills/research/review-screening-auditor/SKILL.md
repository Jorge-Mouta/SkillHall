---
name: review-screening-auditor
description: "Use when auditing a supplied single-source new-review screening ledger and reconciling records, reports, studies, duplicate links, exclusion reasons, and stage totals; Do not use for deciding study eligibility, resolving reviewer disagreements, making medical claims, or handling broader PRISMA variants."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: research
  tags: "systematic-review, prisma-2020, screening-ledger, audit, flow-counts"
  status: "VERIFIED"
---

# Review Screening Auditor

> Catalog note: `status: "VERIFIED"` is a legacy catalog label only. This package is Layer 1 only (deterministic local validation); empirical Gate 7 is deferred, and no empirical test, deployment, or tool execution is claimed.

## Scope
Audit an explicit, single-source new review with a supplied record/report/study ledger. Distinguish records, reports, and studies; multiple reports may belong to one study. Screening decisions are human-supplied. Missing full text, unresolved decisions, and disagreements remain unknown. Never decide study eligibility or make medical claims. Broader PRISMA variants are manual.

## Inputs and capability contract
- `read_target`: read only the JSON ledger at `--input`; no network, environment reads, exec, subprocess, or file writes.
- `check_ref`: validate record, report, study, duplicate-link, disagreement-target, and study-membership references.
- `run_verifier`: apply stable rules in `references/contract.md` and `scripts/audit.py`.
- `verify_state`: compute stage counts from the ledger and compare each supplied total independently; never conflate report and study counts.
- `emit_report`: emit one JSON object `{"status":"PASS|FAIL|WARN|ERROR","findings":[{"kind":"stable-rule","record":{...}}]}`.

## Procedure
1. `read_target` the ledger at `--input`; require schema `1.0`, `source_mode` `single-source-new-review`, all eight `stage_totals`, and a nonempty `records` array.
2. `check_ref` record IDs, `duplicate_of` links, report IDs, `record_id` links, study IDs, `report_ids`, and disagreement targets.
3. `run_verifier` human-supplied decisions: exclusion requires a reason; unresolved decisions stay unknown; unresolved disagreements must not target a finalized include/exclude; missing full text stays unknown; multiple reports may share one study.
4. `verify_state` counts by stage: records identified, records after duplicates, reports sought/not retrieved/assessed/excluded/included, and studies included. Compare each supplied total separately.
5. `emit_report` one JSON object. CLI: `scripts/audit.py --input <ledger.json> --format json [--dry-run]`. Contract: `references/contract.md`. Fixtures: `fixtures/cases.json`, `fixtures/trigger-suite.json`, `fixtures/eval-suite.json`.

## STOP and escalation
- STOP and return `ERROR` (exit 2) for unreadable/malformed JSON, unsupported schema or scope, missing required evidence, or invalid types.
- Return `FAIL` (exit 1) for duplicate IDs, unknown references, missing exclusion reasons, invalid stage transitions, finalized unresolved disagreements, study-membership errors, or count mismatches.
- Return `WARN` (exit 0) and keep unknowns unknown for unresolved screening, unresolved disagreements, missing full text, or retrieved-but-not-assessed reports.
- Escalate to a human for eligibility decisions, disagreement resolution, broader PRISMA variants, and medical claims. Do not repair or infer silently.

## Output contract
One JSON object only: `{"status":"PASS|FAIL|WARN|ERROR","findings":[{"kind":"stable-rule","record":{...}}]}`. Exit 0 for PASS/WARN, 1 for FAIL, 2 for ERROR/malformed/unreadable. `--dry-run` is accepted and performs the same read-only validation with no writes.

## Degraded-mode fallback
- Unreadable or malformed input: emit `unreadable_input` or `malformed_json` with `ERROR`, exit 2.
- No local execution tool: do not claim a run; mark `[UNVERIFIED-LOCAL-RUN]` and use the manual checklist in `references/contract.md`. Never issue PASS without evidence.
- Out-of-scope variant, eligibility question, or medical claim: STOP and escalate manually.
- Missing full text, unresolved decision, or disagreement: keep unknown; do not infer a final decision.

## Mechanical verification scope and limitations
Layer 1 only: deterministic schema, reference, rule, and count checks. Empirical Gate 7 is deferred. This package does not verify search completeness, PRISMA variant suitability, quality of human screening, or medical claims, and it does not execute external tools. `status: "VERIFIED"` is a legacy catalog label only.

## References
- PRISMA 2020 flow diagram: visualizes screening phases and identified/included/excluded counts with reasons; multiple variants exist. https://www.prisma-statement.org/prisma-2020-flow-diagram
- PRISMA 2020 reporting statement: reporting guidance. https://www.prisma-statement.org/prisma-2020