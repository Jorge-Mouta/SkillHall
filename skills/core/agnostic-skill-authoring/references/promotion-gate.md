# Cross-Matrix Promotion Gate

A skill earns `APPROVE` for an open or shared library only when machine-checkable receipts satisfy every requirement below.

## 1. Minimum Test Matrix (2x2)

Run a compliant external evaluation runner (kept outside bundled skill `scripts/` so skill packages remain offline and zero-privilege) across at least:

- **2 model tiers**: one `frontier`/`flagship` model and one `small` or `quantized` model (or explicitly declare `compatibility` exclusions if a tier is unsupported).
- **2 distinct harnesses**: two different agent runners or execution adapters consuming the same canonical `SKILL.md`.

Aggregate all cell runs into a `promotion-receipt.json` conforming to `spec/promotion-receipt.schema.json` and bound to the exact `skill_md_sha256` of the published `SKILL.md`.

## 2. Quantitative Release Thresholds

| Metric | Requirement | Rationale |
| :--- | :--- | :--- |
| **Oracle Pass Rate** | `100%` on all eval tasks | Proves tasks and graders are solvable |
| **Leakage Audit** | `0` leakage findings | Prevents memorized fixture answers |
| **Discriminating Lift (`delta`)** | `with_skill - no_skill > 0` on discriminating checks | Prevents padded or no-op skills |
| **Repeatability (`pass^k`)** | `k >= 3` trials; `pass^k` reported with mean/stdev | Exposes variance hidden by `pass@1` |
| **Regression Suite** | `>= 0.95` pass rate, zero regressions vs. baseline | Locks in fixes against future edits |
| **Validation Trigger P/R** | Precision `>= 0.90` and Recall `>= 0.90` on held-out `validation` | Prevents keyword overfitting |
| **Efficiency Ceiling** | `SKILL.md` <= 500 lines / 5,000 tokens; completion token ratio `<= 2.00` (or declared ceiling) | Prevents attention dilution and output/loop bloat |
| **Blind A/B (Subjective)** | Position-swapped win rate `> 0.50` (when enabled) | Evaluates nuance beyond regex assertions |
| **Holdouts & Regressions** | `>= 2` unseen holdout tasks + `>= 1` real-failure regression task | Blocks overfitting |
| **Dual-Hash Integrity** | Both `archive_sha256` and installed `skill_md_sha256` match | Prevents silent bundle/file drift |

## 3. Zero-Blocker Rule

Any unresolved finding in these classes forces `REJECT`:

- `[BLOCKER-STATIC]`: Invalid UTF-8/BOM, invalid frontmatter, syntax-broken script, missing required fields, or depth violation.
- `[BLOCKER-PORTABILITY]`: Vendor-only frontmatter keys or leaked harness tool/path names in `SKILL.md` or `references/`.
- `[BLOCKER-SECURITY]`: Prompt-injection strings, hidden directives, secret/env harvesting, dynamic code eval, shell execution, or unpinned remote downloads.
- `[BLOCKER-DRIFT]`: Script paths, CLI flags, reference files, or fixture paths cited in `SKILL.md` that do not match the package.
- `[BLOCKER-EVAL]`: Failing oracle output, fixture answer leakage, or missing train/validation trigger split.
