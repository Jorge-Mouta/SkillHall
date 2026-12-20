# Project Sheet: Open Skill Library

**Status:** Pre-release (`v0.1` architecture defined; `agnostic-skill-authoring` at `v2.1` static build)  
**Operating Model:** Lean solo-operator, zero fixed hosting cost, MIT/Apache open-source  
**Primary Distribution:** GitHub repository + GitHub Sponsors (secondary upside rail)

---

## 1. Thesis & Core Invariant

Most public agent skill repositories are unverified prompt dumps tied to a single runner or model family. This project takes a different position: **skills are compiled, testable contracts, not prose essays.**

* **Harness-agnostic:** Canonical skills use abstract capability verbs (`read_target`, `propose_diff`, `verify_state`, `emit_report`) rather than vendor tool names, CLI flags, or runtime paths. Runner-specific formats (`SKILL.md` bundles, flat `.md` packs, `AGENTS.md` projections) are generated via thin build adapters.
* **Model-agnostic:** Behavioral invariants are decoupled from output wrappers, with explicit degraded-mode fallbacks for smaller or quantized local models.
* **Non-coding depth:** Initial flagship pack targets rigorous, long-form technical **philosophical** writing, auditing, and author-voice replication—where coding-focused skill repos fall short.

---

## 2. Repository Layout (v0.1)

```text
open-skills/
├── spec/
│   ├── skill.schema.json          # Validates frontmatter & required sections
│   └── capability-map.md          # Abstract I/O verbs (no runner tool names)
├── skills/
│   ├── core/
│   │   └── agnostic-skill-authoring/   # v2.1 contract, linter, self-tests & fixtures
│   └── writing-phil/                   # Flagship non-coding domain pack
│       ├── 01-conceptual-architect.md
│       ├── 02-adversarial-reviewer.md
│       ├── 03-consistency-auditor.md
│       ├── 04-precision-line-editor.md
│       ├── 05-structure-style-linter.md
│       └── 06-author-voice-mimic.md
├── adapters/                      # Thin projections (flat-md, agents-md, etc.)
└── scripts/
    └── lint_skill.py              # Zero-dependency stdlib validator & security gate
```

---

## 3. Core Methodology (`agnostic-skill-authoring` v2.1)

A skill must clear eight gates before earning `APPROVE`:

1. **Gate 0 — Baseline & Line-Deletion Test:** Ground rules in observed no-skill failure traces. Cut any line whose removal does not cause a fixture failure.
2. **Gate 1 — Spec & Capability Isolation:** Restrict canonical frontmatter to `agentskills.io/v1` portable fields (`name`, `description`, `license`, `compatibility`, `metadata`). Ban vendor-only keys and leaked tool/path names.
3. **Gate 2 — Trigger Engineering:** Pair third-person retrieval descriptions (with explicit *"Do not use for..."* negative boundaries) with `fixtures/trigger-suite.json` (≥ 8 positives, ≥ 8 near-miss negatives, ≥ 4 sibling distractors).
4. **Gate 3 — Progressive Disclosure & Freedom Calibration:** Keep `SKILL.md` under 500 lines / 5,000 tokens (target < 200 lines). Offload heavy references and scripts into 1-level-deep directories with TOCs on references > 100 lines.
5. **Gate 4 — Falsifiable Closure & Degraded Modes:** Require concrete output contracts, `STOP / ESCALATE` rules, and explicit fallbacks for smaller/quantized models.
6. **Gate 5 — Security & Trust-Boundary Hygiene:** Treat all skill text and `references/` as untrusted input flattened into context. Zero filename exemptions in static/AST scanning (blocks `eval`, `exec`, `shell=True`, `os.environ`, `.env`/credential reads, hidden zero-width Unicode, and prompt-injection strings).
7. **Gate 6 — Dual Fixtures & Doc-Script Alignment:** Run deterministic static checks (`lint_skill.py` + `test_lint_skill.py`) with `expected.json` assertion contracts. Verify all cited scripts, CLI flags (via AST), references, and fixtures exist.
8. **Gate 7 — Cross-Matrix Promotion Gate:** Test on a minimum **2×2 matrix** (≥ 2 model tiers including one local/quantized tier × ≥ 2 harnesses):
   * Positive lift over no-skill baseline (`delta > 0`)
   * Repeatability reported as `pass^k` (`k >= 3`), not `pass@1` alone
   * Trigger precision & recall `>= 0.90`
   * Pass on ≥ 2 unseen holdout fixtures + ≥ 1 regression fixture from the latest failure trace

---

## 4. Current Assets Built

* **`agnostic-skill-authoring` v2.1 (`9.5/10` static build, 16 files, zero external deps):**
  * `SKILL.md` (118 lines / ~2,106 tokens), auto-infers `AUTHOR` / `AUDIT` / `PROMOTE` modes
  * `references/`: `capability-vocabulary.md`, `promotion-gate.md`, `security-red-flags.md`
  * `scripts/`: `lint_skill.py` (multiline YAML parser, AST security/flag audit, full `references/` scan) and `test_lint_skill.py`
  * `fixtures/`: `trigger-suite.json`, `audit-bad-skill/` (24 blockers caught, 20/20 assertions passed), and `valid-multiline-skill/` (`0` blockers, `0` warnings)
* **Local philosophical book pack (`C:/skills/`):** 6-skill draft specification covering conceptual architecture, adversarial steelmanning, internal consistency/cross-ref auditing, precision line editing, Markdown structure linting, and author-voice replication.

---

## 5. Risks & Mitigations

| Risk | Mitigation |
| :--- | :--- |
| **Prompt-rot / harness drift** | Single canonical source + generated runner adapters; consumer version/commit pinning |
| **Bloated skills hurting accuracy** | Mandatory no-skill baseline check + Gate 0 line-deletion test |
| **Supply-chain / prompt injection** | Declarative Markdown + stdlib-only scripts; AST/regex security gate with zero filename exemptions |
| **Weak direct monetization** | Zero fixed costs; treat GitHub Sponsors as upside, keep core open, monetize adjacent CI/eval suites or audited bundles only after real external pull |

---

## 6. Next Milestones

1. **Close the final 0.5 on `agnostic-skill-authoring`:** Run the 2×2 Gate 7 matrix (frontier model + local quantized model across 2 harnesses) on `audit-bad-skill` and record `pass^3` and `delta > 0`.
2. **Dogfood on `writing-phil`:** Convert `03-consistency-auditor.md` using `agnostic-skill-authoring` in `AUTHOR` mode from real manuscript misses, with seeded contradiction and broken internal-reference fixtures.
3. **Publish `v0.1` on GitHub:** Push repo with CI running `test_lint_skill.py` and `lint_skill.py`, ship a one-command flat-`md` adapter, and enable GitHub Sponsors once external issues/PRs appear.
