# Assessment Alignment Auditor Contract

## Verification boundary

Layer 1 structural and mechanical verification only. Empirical Gate 7 evaluation is deferred. The verifier does not grade learner work, assign scores, make accreditation decisions, process learner data, or decide semantic alignment. Semantic alignment is manual judgement.

Primary reference basis, paraphrased:
- Carnegie Mellon University, Assessment Basics: Alignment (https://www.cmu.edu/teaching/assessment/basics/alignment.html): assessments should elicit the intended learning, and instructional activities should support the objectives.
- Carnegie Mellon University, Design and Teach: Learning Objectives (https://www.cmu.edu/teaching/designteach/design/learningobjectives.html): objectives, assessments, and instructional strategies should be aligned.

## Input schema

Top-level JSON object required keys: `objectives` (non-empty array), `practices` (array), `assessments` (array), `links` (array). Missing keys or wrong types produce `ERROR` with `invalid-input` and exit code 2.

Objective: `id` non-empty string; `statement` non-empty string; optional `exempt` boolean (default false); optional `exemption_rationale` string. If `exempt` is true, a non-empty rationale is required or the result is FAIL `missing-exemption-rationale`.

Practice: `id` non-empty string; optional `title` string.

Assessment: `id` non-empty string; `graded` boolean (default true); optional `items` array of `{id, points}`; optional `rubric` object `{total, criteria}` where `criteria` is an array of `{id, points}`. Point values and rubric totals are non-negative decimal strings (maximum 40 characters) matching `[0-9]+([.][0-9]+)?`. Graded assessments require non-empty `items` and a `rubric` with `total` and non-empty `criteria`; missing evidence is FAIL `missing-evidence`. Non-graded assessments (`graded: false`) are accepted without points or rubric; supplied arithmetic evidence is still checked.

Link: `source_id` and `target_id` non-empty strings; optional `semantic_alignment` string. A link must connect an objective to a practice, an assessment, an assessment item or a rubric criterion. Item/criterion links count toward their owning assessment; explicit item-level mapping enables finer review. Duplicate links have the same `(source_id, target_id)` pair.

## Stable rule kinds

- `duplicate-id` (FAIL): an ID repeats across objectives, practices, assessments, items, or rubric criteria.
- `orphan-link` (FAIL): a link endpoint is not a known ID.
- `duplicate-link` (FAIL): the same source and target pair appears more than once.
- `invalid-link` (FAIL): endpoints are known but do not connect an objective to a practice, assessment, item or rubric criterion.
- `missing-practice` (FAIL): a non-exempt objective has no linked practice.
- `missing-assessment` (FAIL): a non-exempt objective has no linked assessment, item or rubric criterion.
- `missing-exemption-rationale` (FAIL): an exempt objective lacks a non-empty rationale.
- `missing-evidence` (FAIL): a graded assessment lacks non-empty items, a rubric, rubric total, or non-empty criteria.
- `points-sum-mismatch` (FAIL): sum of assessment item points does not equal the rubric total.
- `rubric-total-mismatch` (FAIL): sum of rubric criteria points does not equal the rubric total.
- `manual-semantic-alignment` (WARN): a link is marked `unknown`, `manual`, or `needs_manual_review`; a human must judge semantic alignment.
- `invalid-input` (ERROR): unreadable structure, wrong type, or missing required top-level key.
- `input-error` (ERROR): file cannot be read or is not valid JSON.
- `invalid-format` (ERROR): `--format` is not `json`.

## Arithmetic

All arithmetic uses exact decimal values, never floating point. For each assessment with supplied items and rubric total, the verifier compares item sum to rubric total and reports `points-sum-mismatch` with exact string sums. For each assessment with supplied criteria and rubric total, it compares criteria sum to rubric total and reports `rubric-total-mismatch` with exact string sums. Non-graded assessments do not require arithmetic evidence.

## Output and exit codes

The verifier emits one JSON object: `status` is `PASS`, `FAIL`, `WARN`, or `ERROR`; `findings` is an array of `{kind, record}` objects. Status priority is ERROR, then FAIL, then WARN, then PASS. Exit codes: `0` for PASS or WARN, `1` for FAIL, `2` for ERROR. A PASS requires at least one objective and no findings; missing required top-level keys are ERROR, and missing graded evidence is FAIL, so no vacuous PASS is possible.

## CLI and safety

Run `python scripts/audit.py --input <path> --format json`. Optional `--dry-run` runs the same read-only audit with no additional side effects. The script is stdlib-only, read-only, and performs no network access, environment reads, execution, subprocess calls, or file writes.

## Capability contract

- `read_target`: read the supplied JSON artifact.
- `check_ref`: validate IDs, links, coverage, exemptions, and decimal evidence.
- `run_verifier`: run `scripts/audit.py` with the CLI flags above.
- `verify_state`: inspect the emitted status and exit code.
- `emit_report`: return the single JSON object.

## Fixtures

- `fixtures/cases.json`: 11 independent verifier cases with one PASS, distinct FAIL/WARN mutations, a missing-evidence case, and a malformed case.
- `fixtures/trigger-suite.json`: trigger suite with train positives 5, near-miss negatives 5, sibling distractors 2; validation 3/3/2 disjoint.
- `fixtures/eval-suite.json`: capability, regression, and holdout tasks; authoring is marked `[UNVERIFIED-LOCAL-RUN]`.

## Limitations

Mechanical checks cannot prove semantic alignment, learning effectiveness, grading validity, or accreditation fitness. Unknown semantic alignment escalates to manual review. Exemptions require human-supplied rationale. No empirical Gate 7 evaluation, deployment, or script execution is claimed in authoring.
