---
name: eval-harness-designer
description: Design and audit deterministic evaluation suites for agents, prompts, classifiers, and data pipelines covering balanced capability, regression, and holdout splits, train-vs-validation leakage checks, verified oracle assertions, pass@k and pass^k reliability thresholds, and anti-gaming rubrics. Use when building a new evaluation harness, auditing eval JSON/JSONL suites for leakage or tautological assertions, or setting statistical release gates. Do not use for auditing standard unit test suites for mock abuse in Python/JS application code, running live cloud LLM benchmarks directly, reviewing database migrations, or writing production backend business logic.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "evaluation,harness,assertions,leakage,oracle,reliability,benchmarks"
  status: "VERIFIED"
---

# eval-harness-designer

Design and audit deterministic evaluation harnesses for agents, prompts, classifiers, and data pipelines. Catch duplicate task IDs, missing inputs or assertions, train/validation/holdout prompt leakage, tautological checks, missing split coverage, and failing oracle outputs before trusting benchmark numbers.

## Inputs Expected

- Suite path (`<suite-path>`) pointing to an evaluation JSON/JSONL file or directory containing suite files.
- Optional reliability target specifying whether the workflow gates on `pass@k` (discovery) or `pass^k` (production consistency).
- Optional task taxonomy constraints (required capability, regression, and holdout counts or subjective rubric boundaries).

## Abstract Capability Contract

- `list_workspace`: enumerate evaluation suite files, split manifests, and fixture directories without mutating records.
- `read_target`: inspect task IDs, prompts, splits, `oracle_output` examples, and deterministic assertion specs.
- `search_corpus`: verify prompt strings and fixture markers do not leak into system instructions or reference docs.
- `run_verifier`: execute `scripts/audit_eval_harness.py` in offline read-only or `--dry-run` mode to collect deterministic findings.
- `propose_diff`: emit minimal suite repairs, split rebalancing edits, or hardened assertion specs without silently altering holdout ground truth.
- `verify_state`: confirm verifier JSON counts, oracle assertion passes, and zero split overlap on disk.
- `emit_report`: output a prioritized harness verdict (`READY`, `NEEDS-REPAIR`, `BLOCKED`) with actionable evidence.

## Execution Protocol

1. Load `references/eval-harness-design.md` for the severity taxonomy, capability/regression/holdout split ratios, deterministic assertion types vs subjective judge pitfalls, leakage detection, and `pass@k` vs `pass^k` stability rules.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_eval_harness.py <suite-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` harness defects in CI or pre-release checks, re-run without `--dry-run`: `python scripts/audit_eval_harness.py <suite-path> --format json`.
3. Audit structural integrity and split hygiene via `read_target`:
   - Verify every task has a unique `id`, non-empty `prompt` or `input`, and non-empty `assertions` or `expected`.
   - Verify zero normalized prompt overlap across `train`, `validation`, and `holdout` splits.
   - Verify both `regression` and `holdout` categories are present alongside `capability` tasks.
4. Audit assertion rigor and anti-gaming robustness:
   - Replace tautological assertions (empty strings, wildcard `.*` regexes, `min_words <= 0`) with falsifiable checks.
   - Verify every `oracle_output` passes every attached deterministic assertion (`contains`, `contains_ci`, `not_contains`, `not_contains_ci`, `regex`, `not_regex`, `max_words`, `min_words`, `valid_json`).
   - Run `search_corpus` to confirm unique task markers do not leak into the evaluated prompt or reference files.
5. Set reliability thresholds matching risk level (`pass^k` for repeatable production behavior, `pass@k` for exploratory capability) and emit a prioritized repair plan.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt benchmark sign-off instead of guessing when:

1. **Missing or unreadable suite**: No suite path or fixture JSON/JSONL payload is supplied, or the target fails JSON parsing.
2. **Split contamination**: Any normalized prompt or fixture item overlaps between `train` and `validation`, or leaks into `holdout`.
3. **Broken oracle or tautological grader**: An `oracle_output` fails its own assertions, or assertions pass vacuously on empty output.
4. **Silently rewriting holdout tasks**: Never weaken failing assertions or delete holdout tasks to manufacture a higher score without explicit approval and audit trail.
5. **Multi-pass audit drift**: After context compaction or multi-file suite edits, stop issuing new task changes until counts and split hashes are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/eval-harness-design.md` manually against the supplied JSON/JSONL tasks, print `python scripts/audit_eval_harness.py <suite-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large suite or small context window:** Audit one split file or task batch per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | TASK: <task-id-or-path> | EVIDENCE: <concise detail>`
- **Post-compaction re-anchoring:** After compaction or interrupted suite authoring, re-anchor via `read_target` on the active suite file(s) and re-run `verify_state` on the latest verifier JSON output on disk before proposing assertion or split edits.

## Output Contract

```markdown
## Eval Harness Audit - <suite>

### Verdict & Summary
- Verdict: `READY` | `NEEDS-REPAIR` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | tasks=<n> | critical=<n> | moderate=<n> | minor=<n>`
- Category coverage: `capability=<n> | regression=<n> | holdout=<n>`

### Findings
| Severity | Code | Task / Path | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Repair & Reliability Plan
1. **Blocking integrity fixes (`CRITICAL`)**: duplicate IDs, missing prompts/assertions, split overlap, tautological checks, oracle mismatches.
2. **Coverage & split balance (`MODERATE`)**: add missing `regression` or `holdout` tasks.
3. **Reliability gate**: recommended `pass@k` or `pass^k` threshold and minimum trial count.

### Escalations & Gaps
- Any `[ESCALATE]` items, subjective-judge caveats, or skipped checks.
```

## Gotchas

- Reporting `pass@3` on a production workflow hides flakiness; use `pass^k` (all `k` trials must pass) when reliability matters.
- Validating assertions only against model failures misses broken graders; always verify every `oracle_output` passes every deterministic assertion first.
- Case-insensitive substring checks without word boundaries or negative assertions invite false passes on hedged or contradictory responses.
- Tuning instructions against holdout failures turns the holdout split into training data; freeze holdout tasks and promote new edge cases into `regression` instead.
