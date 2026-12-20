# Four-Layer Empirical Skill Evaluation Methodology

## Table of Contents

- [1. Why Static Linting Is Insufficient](#1-why-static-linting-is-insufficient)
- [2. Layer 1: Static, Portability, and Security Gate](#2-layer-1-static-portability-and-security-gate)
- [3. Layer 2: Trigger Evaluation With Train/Validation Split](#3-layer-2-trigger-evaluation-with-trainvalidation-split)
- [4. Layer 3: Paired Execution, Oracles, and Discriminating Assertions](#4-layer-3-paired-execution-oracles-and-discriminating-assertions)
- [5. Subjective Domains: Blind Randomized A/B Judging](#5-subjective-domains-blind-randomized-ab-judging)
- [6. Layer 4: Transcript Autopsy and Efficiency Ceilings](#6-layer-4-transcript-autopsy-and-efficiency-ceilings)
- [7. Capability vs. Regression Task Lifecycle](#7-capability-vs-regression-task-lifecycle)

## 1. Why Static Linting Is Insufficient

Empirical benchmarks (SkillsBench, ETH Zurich context studies, NVIDIA SkillEvaluator, and Agent Skills eval suites) demonstrate that syntactically valid skills frequently fail to improve outcomes—and verbose or self-generated skills often reduce pass rates while inflating token cost by 20% or more. A skill is proven effective only after clearing all four evaluation layers.

## 2. Layer 1: Static, Portability, and Security Gate

Run `scripts/lint_skill.py` and `scripts/test_lint_skill.py` before spending any inference tokens. Layer 1 eliminates malformed frontmatter, UTF-8 BOM bugs, leaked runner tools, AST security violations, unsplit trigger suites, missing oracle outputs, and doc-script drift deterministically in under 2 seconds.

## 3. Layer 2: Trigger Evaluation With Train/Validation Split

Most real-world skill failures happen at discovery before `SKILL.md` loads.

- Split `fixtures/trigger-suite.json` into `train` (used to diagnose misses and iterate on `description`) and `validation` (held out strictly for model selection and promotion gating).
- Include indirect, casual phrasings in positives and realistic domain-adjacent prompts in near-miss negatives plus sibling-skill distractors.
- Measure precision, recall, and F1 on `validation` separately from `train`. Never tune `description` on `validation` misses.

## 4. Layer 3: Paired Execution, Oracles, and Discriminating Assertions

Every task in `fixtures/eval-suite.json` must execute in **paired runs**: identical prompt, identical isolated workspace, and identical temperature/sampling—once with no skill (`baseline`) and once with the target skill (`with_skill`) across `k >= 3` independent trials.

- **Oracle Verification (Pre-Run Gate):** Run every task's deterministic assertions against its `oracle_output` before calling any LLM. If any oracle fails, the grader or task is broken—halt immediately.
- **Leakage Audit:** Inspect `SKILL.md` and `references/` for verbatim fixture answers or hard-coded test tokens (`leakage_markers`). Skills must teach generalizable procedure, not memorized fixture outputs.
- **Discriminating-Assertion Filter:** Classify every assertion across paired trials:
  - `always_pass`: passed 100% in both baseline and with-skill (non-discriminating padding).
  - `always_fail`: failed 100% in both baseline and with-skill (inspect for broken grader or impossible task).
  - `discriminating`: differentiates baseline from with-skill. Report both overall pass rate and discriminating Skill Lift (`delta_discriminating`).
- **Repeatability (`pass^k`):** Compute `pass^k` (fraction of tasks passing all `k` trials) alongside mean and standard deviation. Single-shot `pass@1` masks flakiness.

## 5. Subjective Domains: Blind Randomized A/B Judging

For philosophical rigor, steelmanning depth, or author-voice fidelity, deterministic regex/schema assertions catch hard structural defects but miss prose quality.

- Pair deterministic hard-invariant checks with a **blind pairwise A/B judge**: anonymize baseline and with-skill outputs as `Response X` and `Response Y`.
- Run **position-swapped dual passes** (`(A=baseline, B=skill)` and `(A=skill, B=baseline)`). Count a win only when both orderings agree; disagreeing orderings count as `TIE` (eliminating position bias).
- Calibrate judge rubrics against spot human reviews on at least 5 real samples before trusting automated win rates.

## 6. Layer 4: Transcript Autopsy and Efficiency Ceilings

Inspect saved transcripts (`eval_runs/<skill>/transcripts/`) for every failed, tied, or high-token trial:

1. Separate **grader bugs** from **skill ambiguity** from **model-tier limits**.
2. Flag obedience traps (excessive steps, repeated file reads, or >1.5x token bloat without compensating lift).
3. Extract recurring mechanical steps into a bundled offline `scripts/` verifier.
4. Make the smallest surgical edit to `SKILL.md`, then re-run both train and held-out suites.

## 7. Capability vs. Regression Task Lifecycle

- **`capability` tasks:** Hard tasks where the no-skill baseline struggles; primary metric is Skill Lift (`delta > 0`) and `pass^k`.
- **`regression` tasks:** Previously solved or bug-fixed tasks (including failures caught during authoring); must remain at `>= 0.95` pass rate with zero regressions.
- Once a `capability` task saturates across the 2x2 matrix, graduate it to `regression` and add harder capability cases.
