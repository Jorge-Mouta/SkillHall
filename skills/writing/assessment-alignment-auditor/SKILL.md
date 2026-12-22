---
name: assessment-alignment-auditor
description: "Use when auditing declared learning objectives, practice activities, assessments, rubrics, and point totals for traceability in a course artifact; Do not use for grading learner work, accreditation decisions, or judging the semantic quality of objectives."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "assessment-alignment, learning-objectives, rubric-audit, traceability, curriculum-design"
  status: "VERIFIED"
---

# Assessment Alignment Auditor

Catalog status note: `VERIFIED` is a legacy catalog label. This package is **Layer 1 only** (structural/mechanical audit). Empirical Gate 7 evaluation is deferred. It is not evidence of empirical validation, deployment, learner outcomes, grading accuracy, or accreditation fitness.

## Scope

Mechanically audit a declared alignment artifact:
- known IDs and duplicate IDs;
- orphan links, duplicate links, and link orientation;
- each non-exempt objective linked to at least one practice and one assessment, assessment item or rubric criterion;
- explicit exemptions carry a non-empty rationale;
- exact decimal item-point sums and rubric criteria sums against each assessment's rubric total;
- non-graded assessments are not forced to supply point/rubric arithmetic;
- links marked `semantic_alignment: "unknown"` are surfaced as a manual-review warning.

Do not grade learner work, assign scores, make accreditation claims, analyze learner data, or decide whether an objective and assessment are semantically aligned. Semantic alignment is a manual judgement; the auditor only reports structural evidence and explicit `unknown` markers.

## Inputs and capability contract

The verifier consumes one JSON object with required arrays `objectives` (non-empty), `practices`, `assessments`, and `links`. Decimal values are non-negative decimal strings. Full schema and stable rule kinds are in `references/contract.md`.

Capabilities used by this package:
- `read_target`: read the supplied JSON artifact; read-only, no network or environment reads.
- `check_ref`: validate IDs, links, coverage, exemptions, and decimal evidence.
- `run_verifier`: execute `scripts/audit.py --input <path> --format json` (optional `--dry-run`).
- `verify_state`: confirm exit code `0` for PASS/WARN, `1` for FAIL, `2` for malformed/unreadable.
- `emit_report`: return the single JSON object `{"status":"PASS|FAIL|WARN|ERROR","findings":[{"kind":"stable-rule","record":...}]}`.

The verifier is stdlib-only and read-only. It performs no network access, environment reads, execution, subprocess calls, or file writes. `--dry-run` has no additional side effects; it runs the same read-only audit.

## Procedure

1. `read_target` the JSON artifact. STOP with `ERROR` (exit 2) if unreadable, not JSON, or structurally malformed (wrong types or missing required top-level keys).
2. `check_ref` all IDs across objectives, practices, assessments, items, and rubric criteria; report duplicate IDs. Validate links against known IDs; report orphan links, duplicate links, and invalid orientation.
3. For each objective: if `exempt` is true, require a non-empty `exemption_rationale`; otherwise require at least one link to a practice and at least one link to an assessment, assessment item or rubric criterion. Missing coverage is FAIL.
4. For each graded assessment: require non-empty `items` and a `rubric` with `total` and non-empty `criteria`; missing evidence is FAIL. Sum item points and criteria points with exact decimal arithmetic and compare each sum to the rubric total. Report mismatches.
5. For non-graded assessments (`graded: false`): do not require points or a rubric. If arithmetic evidence is supplied, check it with the same exact rules.
6. Surface links with `semantic_alignment` equal to `unknown`, `manual`, or `needs_manual_review` as WARN `manual-semantic-alignment`. Do not invent semantic conclusions.
7. `run_verifier`, then `verify_state`, then `emit_report`.

STOP/escalate to a human reviewer when semantic alignment is unknown, when an exemption rationale is disputed, or when the artifact contains learner data or accreditation claims. Do not infer missing evidence.

## Output contract

One JSON object only:
- `status`: `PASS`, `FAIL`, `WARN`, or `ERROR`.
- `findings`: array of objects with stable `kind` and evidence `record`.
Exit codes: `0` for PASS/WARN, `1` for FAIL, `2` for malformed/unreadable/ERROR.

## Degraded-mode fallback

If the verifier cannot run, do not claim execution. Report `[UNVERIFIED-LOCAL-RUN]` and provide a manual checklist using the same rules in `references/contract.md`. If input cannot be read, emit `ERROR` with `input-error` or `invalid-input`; never return a vacuous PASS.

## Fixtures

- `fixtures/cases.json`: 11 independent verifier cases (PASS, duplicate ID, orphan link, duplicate link, missing practice, point-sum mismatch, rubric-total mismatch, manual semantic warning, missing rubric evidence, malformed input).
- `fixtures/trigger-suite.json`: trigger precision/recall suite with disjoint train and validation splits.
- `fixtures/eval-suite.json`: capability, regression, and holdout eval tasks; authoring run is marked `[UNVERIFIED-LOCAL-RUN]`.

## References

- Carnegie Mellon University, Assessment Basics: Alignment. https://www.cmu.edu/teaching/assessment/basics/alignment.html â€” assessments should elicit the intended learning, and instructional activities should support the objectives.
- Carnegie Mellon University, Design and Teach: Learning Objectives. https://www.cmu.edu/teaching/designteach/design/learningobjectives.html â€” alignment among objectives, assessments, and instructional strategies.
