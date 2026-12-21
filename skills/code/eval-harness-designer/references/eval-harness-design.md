# Evaluation Harness Design Guide

Reference taxonomy, split hygiene rules, assertion contracts, and statistical reliability guidance for `eval-harness-designer`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Task Split Taxonomy](#task-split-taxonomy)
- [Deterministic Assertions vs Subjective Judges](#deterministic-assertions-vs-subjective-judges)
- [Train, Validation, and Holdout Hygiene](#train-validation-and-holdout-hygiene)
- [Leakage Detection and Anti-Gaming Rubrics](#leakage-detection-and-anti-gaming-rubrics)
- [Sample Size and Reliability Stability](#sample-size-and-reliability-stability)

## Severity Taxonomy

| Severity | Definition | Typical Defects | Default Gate |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Harness integrity or contamination failure that invalidates benchmark scores. | Duplicate task IDs; missing `prompt`/`input`; empty `assertions` and `expected`; `train`/`validation`/`holdout` prompt overlap; tautological assertion (`value: ""` or `.*`); invalid regex; `oracle_output` failing its own assertion. | Exit `1` (unless `--dry-run`). Emit `[ESCALATE]` before trusting metrics. |
| `MODERATE` | Coverage gap that weakens regression protection or generalization confidence. | Missing `holdout` category tasks; missing `regression` category tasks. | Add balanced coverage before promoting suite to a release gate. |
| `MINOR` | Ergonomic or statistical tightening opportunity. | Small trial count for high-variance workflows; ambiguous task metadata lacking domain tag. | Track in suite maintenance backlog. |

## Task Split Taxonomy

A durable evaluation harness separates three distinct task categories:

1. **Capability (`cap-*`):** Measure whether the system can perform core intended tasks under realistic inputs. Use these to track forward progress.
2. **Regression (`reg-*`):** Lock down previously observed bugs, safety refusals, boundary escalations, and edge cases. Never delete a regression task silently once added.
3. **Holdout (`holdout-*`):** Unseen tasks reserved strictly for generalization checks. Do not tune prompts or instructions directly against holdout wording; if a holdout task exposes a systemic gap, write a generalized regression task instead.

Healthy starting ratios for a compact suite: roughly 35%–50% capability, 25%–35% regression, and 20%–35% holdout.

## Deterministic Assertions vs Subjective Judges

Prefer deterministic assertions whenever correctness can be checked programmatically:

- **`contains` / `contains_ci`:** Exact (or case-insensitive) substring presence. Always use non-empty, discriminating values.
- **`not_contains` / `not_contains_ci`:** Block forbidden phrases, fabricated fields, or unsafe instructions.
- **`regex` / `not_regex`:** Structural or pattern checks (ID formats, verdicts, escalation payloads). Avoid tautologies such as `.*` or `^.*$`, and validate regex syntax statically.
- **`max_words` / `min_words`:** Guard verbosity ceilings or minimum completeness (`min_words` must be `>= 1`).
- **`valid_json`:** Enforce strict JSON parsability for machine-consumed outputs.

**Subjective / LLM-judge pitfalls to guard against:**
- Position bias (preferring the first option in pairwise grading), verbosity bias (rewarding longer answers), and self-preference bias (same model family grading itself).
- Non-deterministic variance across temperatures and prompt phrasing.
- Whenever a subjective rubric is unavoidable, pair it with explicit binary criteria, anchor examples, and deterministic pre-checks (JSON validity, required fields, forbidden tokens).

## Train, Validation, and Holdout Hygiene

- Normalize prompts before overlap comparison: trim outer whitespace, lowercase, and collapse internal whitespace runs.
- Keep zero overlap between:
  - `train` and `validation` (for trigger/router tuning)
  - `train` and `holdout`
  - `validation` and `holdout`
- Freeze `holdout` splits under version control with explicit review required before any modification.

## Leakage Detection and Anti-Gaming Rubrics

- Attach unique `leakage_markers` (fictional project names, synthetic IDs, rare phrases) to each task fixture.
- Verify no leakage marker appears in the system prompt, skill instructions, or reference documents under evaluation.
- Audit assertions for **reward hacking**:
  - Can an empty string pass? (Flags `.*`, `value: ""`, `min_words: 0`.)
  - Can boilerplate pass without solving the task? Pair positive keyword checks with negative assertions (`not_contains`) and structural regexes.
  - Does every `oracle_output` pass 100% of its task assertions? If not, either the grader or oracle is broken.

## Sample Size and Reliability Stability

- **`pass@k`:** Probability that at least **1 of `k` independent trials** succeeds. Useful for capability discovery and offline search where a verifier selects the best attempt.
- **`pass^k`:** Probability that **all `k` independent trials** succeed. Required for user-facing production workflows, safety guardrails, and compliance gates where a single failure is unacceptable.
- **Practical stability checklist:**
  - Single-run (`k = 1`) scores on stochastic agents have wide confidence intervals; report both numerator/denominator (`18/20`) and trial count (`k = 3` or `k = 5`).
  - Compare candidate vs baseline on the **exact same frozen task split** to reduce variance.
  - Treat deltas smaller than 2–3 tasks on small suites (< 30 tasks) as directional noise rather than proven regressions or wins.
