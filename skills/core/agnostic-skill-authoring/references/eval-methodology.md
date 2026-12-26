# Four-Layer Empirical Skill Evaluation Methodology (Quality-First v2.4)

## Table of Contents

- [1. Quality-First Principle and the Honest Ladder](#1-quality-first-principle-and-the-honest-ladder)
- [2. Layer 1: Mandatory `--strict-quality` Static, Depth, Portability, and Security Gate](#2-layer-1-mandatory---strict-quality-static-depth-portability-and-security-gate)
- [3. Layer 2: Trigger Evaluation With Train/Validation Split](#3-layer-2-trigger-evaluation-with-trainvalidation-split)
- [4. Layer 3: Paired Execution, Oracles, and Discriminating Assertions](#4-layer-3-paired-execution-oracles-and-discriminating-assertions)
- [5. Subjective Domains: Blind Randomized A/B Judging](#5-subjective-domains-blind-randomized-ab-judging)
- [6. Layer 4: Transcript Autopsy and Efficiency Ceilings](#6-layer-4-transcript-autopsy-and-efficiency-ceilings)
- [7. Capability vs. Regression Task Lifecycle](#7-capability-vs-regression-task-lifecycle)

## 1. Quality-First Principle and the Honest Ladder

Empirical benchmarks (SkillsBench, ETH Zurich context studies, NVIDIA SkillEvaluator, and Agent Skills eval suites) show that syntactically valid skills frequently fail to improve outcomes—and that thin, self-generated, or token-starved skills degrade accuracy while inflating token cost by 20% or more. Quality-First v2.4 replaces token-minimization-first editing with **substance-first authoring plus context discipline**: give the model the failure modes, anti-patterns, worked examples, output contracts, and deterministic verifiers it needs, and offload detail to `references/` rather than deleting it.

Static linting proves only Layer-1 contract compliance. Empirical effectiveness is proven only after clearing all four evaluation layers and producing a SHA-pinned `promotion-receipt.json` bound to the exact published `SKILL.md`.

### The 4-Level Honest Quality Ladder

| Level | Tagging | Badge | Authoring & verification bar |
| :--- | :--- | :--- | :--- |
| **L0 Prompt-Only** | `depth_tier: prompt-only` | `Lint-Pass` | Legacy/grandfathered thin `SKILL.md`-only skills that pass static lint. **Never allowed for new skills.** **Never labeled `Verified`.** Empirical lift is unknown; record as Layer-1 only. |
| **L1 Playbook** | `depth_tier: playbook` | `Playbook` | Minimum bar for new pure-judgment skills (`writing`, `research`, `arts`). Deep `SKILL.md` containing explicit failure modes/anti-patterns, a worked example, a verification-before-done protocol, a concrete output contract, a negative `Do not use for` boundary, and degraded/`STOP` rules; plus a `references/` domain rubric; plus mandatory `fixtures/trigger-suite.json` (train + validation splits) and `fixtures/eval-suite.json` (capability + regression + >=2 holdout tasks). |
| **L2 Verifier-Backed** | `depth_tier: verifier-backed` | `Verifier-Backed` | **Required default for all new technical skills** (`code`, `security`, `ops`, `data`, `design`, `core`). Everything in L1 plus a deterministic Python 3.10+ stdlib verifier in `scripts/` that compiles cleanly (`ast.parse`), uses zero external dependencies and zero network, passes on good fixtures, and **fails closed on bad fixtures**. |
| **L3 2×2 Verified** | `verification_tier: VERIFIED_2X2` | `2×2 Verified` | Gate-7 empirical promotion via a real SHA-pinned `promotion-receipt.json` (`spec/promotion-receipt.schema.json`) across >=2 model tiers (including a smaller/quantized tier) × >=2 distinct harnesses, with `pass^k (k >= 3)`, `delta_discriminating > 0`, `regression >= 0.95`, and validation trigger precision/recall >= 0.90. |

### Verification Stamp Ban

**Never stamp `status: VERIFIED` (or badge `2×2 Verified`) on a lint-only skill without a real SHA-pinned `promotion-receipt.json` bound to the current `SKILL.md` SHA-256.** A passing static lint yields Layer-1 contract status only: `Lint-Pass`, `Playbook`, or `Verifier-Backed`, paired with `LAYER1_ONLY` or `CONTRACT-TESTED` where the catalog reports empirical tier. A receipt for an older digest, a mock receipt, or a receipt in another directory does not transfer to a modified `SKILL.md`. See `references/promotion-gate.md` for the exact receipt and hash-binding rules.

## 2. Layer 1: Mandatory `--strict-quality` Static, Depth, Portability, and Security Gate

**Mandatory authoring and CI gate for every new or modified skill:**

```
python scripts/lint_skill.py --strict-quality <skill_dir>
```

Run from the skill package root with the bundled verifier and require zero blockers. `--strict-quality` promotes these v2.4 checks to hard blockers:

- `[BLOCKER-EVAL]`: missing `fixtures/trigger-suite.json` or `fixtures/eval-suite.json`, missing train/validation split, missing `capability` or `regression` tasks, fewer than 2 `holdout` tasks, failing oracle assertions, or leakage markers.
- `[BLOCKER-DEPTH]`: missing `references/` rubric, missing `scripts/` verifier for technical domains (`code`, `security`, `ops`, `data`, `design`, `core`), missing negative `Do not use for` boundary, missing Output Contract, or missing degraded-mode fallback.
- `[BLOCKER-SCRIPT]`: Python syntax errors or any non-stdlib / non-local import in bundled `scripts/`; every verifier must be Python 3.10+ stdlib-only and offline.
- `[BLOCKER-DRIFT]`, `[BLOCKER-STATIC]`, `[BLOCKER-PORTABILITY]`, `[BLOCKER-SECURITY]`: broken relative paths, undeclared CLI flags, invalid frontmatter or UTF-8 BOM, vendor-only frontmatter keys, leaked runner identifiers, and unsafe code patterns.

Supporting commands: `python scripts/lint_skill.py <skill_dir> --format json`, `python scripts/lint_skill.py --all <skills_root> --format json`, and `python scripts/test_lint_skill.py --format json`. Layer 1 is deterministic and runs in under 2 seconds—before spending any inference tokens.

### L1/L2 Depth Rubric (What Token-Minimization Must Not Cut)

For **L1 Playbook** and **L2 Verifier-Backed** skills, `SKILL.md` must contain all of the following regardless of token budget:

1. **Explicit failure modes and anti-patterns** drawn from observed agent errors, not generic advice.
2. **At least one worked example** showing input, decision path, and verified output.
3. **Verification-before-done protocol** naming the exact checks that must pass before declaring completion.
4. **Concrete output contract** enumerating every required field, status tag, and severity label.
5. **Negative `Do not use for` boundary** in `description` plus body scope limits.
6. **Degraded-mode and `STOP` / `ESCALATE` rules** for smaller/quantized models, missing tools, and conflicting inputs.
7. **Domain rubric in `references/`** with explicit load triggers; heavy tables belong there, not in `SKILL.md`.

For **L2**, additionally supply both good and bad fixtures with `expected.json`, so the stdlib verifier is proven to pass on valid work and fail closed on corrupted, incomplete, or leaking output. Append a minimal regression fixture after every non-zero authoring exit.

## 3. Layer 2: Trigger Evaluation With Train/Validation Split

Most real-world skill failures happen at discovery before `SKILL.md` loads.

- Split `fixtures/trigger-suite.json` into `train` (used to diagnose misses and iterate on `description`) and `validation` (held out strictly for model selection and promotion gating).
- Include indirect, casual phrasings in positives and realistic domain-adjacent prompts in near-miss negatives plus sibling-skill distractors.
- Measure precision, recall, and F1 on `validation` separately from `train`. Never tune `description` on `validation` misses. Gate 7 requires `validation` precision and recall >= 0.90.

## 4. Layer 3: Paired Execution, Oracles, and Discriminating Assertions

Every task in `fixtures/eval-suite.json` must execute in **paired runs**: identical prompt, identical isolated workspace, and identical temperature/sampling—once with no skill (`baseline`) and once with the target skill (`with_skill`) across `k >= 3` independent trials.

- **Oracle Verification (Pre-Run Gate):** Run every task's deterministic assertions against its `oracle_output` before calling any LLM. If any oracle fails, the grader or task is broken—halt immediately.
- **Leakage Audit:** Inspect `SKILL.md` and `references/` for verbatim fixture answers or hard-coded test tokens. Skills must teach generalizable procedure, not memorized fixture outputs.
- **Discriminating-Assertion Filter:** Classify every assertion across paired trials:
  - `always_pass`: passed 100% in both baseline and with-skill (non-discriminating padding).
  - `always_fail`: failed 100% in both baseline and with-skill (inspect for broken grader or impossible task).
  - `discriminating`: differentiates baseline from with-skill. Report both overall pass rate and discriminating Skill Lift (`delta_discriminating`), requiring `delta_discriminating > 0`.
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
3. Extract recurring mechanical steps into a bundled offline `scripts/` verifier rather than longer prose rules.
4. Make the smallest surgical edit that preserves L1/L2 substance, then re-run both train and held-out suites.

## 7. Capability vs. Regression Task Lifecycle

- `capability` tasks: Hard tasks where the no-skill baseline struggles; primary metric is Skill Lift (`delta_discriminating > 0`) and `pass^k`.
- `regression` tasks: Previously solved or bug-fixed tasks (including failures caught during authoring); must remain at `>= 0.95` pass rate with zero regressions.
- `holdout` tasks: At least 2 unseen tasks per eval suite to block overfitting.
- Once a `capability` task saturates across the 2×2 matrix, graduate it to `regression` and add harder capability cases.
