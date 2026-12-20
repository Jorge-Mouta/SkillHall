# Canonical Naming Methodology

Names are permanent public APIs in an open skill library. Slugs appear in CLI commands, lockfiles, web URLs, and agent retrieval prompts—renaming later breaks downstream users. Every rule below is enforced deterministically by `scripts/lint_skill.py`.

## 1. Canonical Skill Identifier

- **Full ID:** `<domain>/<skill-name>` (for example, `writing/consistency-auditor`, `ops/token-quota-saver`, `core/agnostic-skill-authoring`).
- **Global Slug Uniqueness:** `<skill-name>` must be globally unique across all domains in `skills/` so bare CLI commands (`install consistency-auditor`) never collide or resolve ambiguously.
- **Directory Parity (`[BLOCKER-STATIC]`):** The parent folder name must match frontmatter `name` exactly.

## 2. Controlled Domain Taxonomy (`spec/domains.json`)

Every cataloged skill must live under an approved domain directory listed in `spec/domains.json`:

`core`, `writing`, `code`, `ops`, `research`, `data`, `security`, `design`

- Domain folders use lowercase single words (no spaces, underscores, or ad-hoc buckets like `misc/` or `writing-phil/`—use `tags` in `metadata` for sub-topics like philosophy).
- Adding a new domain requires updating `spec/domains.json` in a dedicated PR with at least 3 distinct skills justifying it.

## 3. Skill Slug Grammar (`<target>-<role>`)

Choose a concrete **2-to-5 word** `kebab-case` noun-phrase slug describing **what the skill operates on and what role it performs**:

- **Valid pattern:** `^[a-z][a-z0-9]*(-[a-z0-9]+){1,4}$` (max 64 characters; must start with a lowercase letter).
- **Preferred shape:** `<subject>-<role>` (e.g., `consistency-auditor`, `author-voice-mimic`, `token-quota-saver`, `agnostic-skill-authoring`).

| Rule | Severity | Rejected Example | Canonical Replacement |
| :--- | :--- | :--- | :--- |
| **No numeric ordering prefixes** | `[BLOCKER-STATIC]` | `03-consistency-auditor` | `consistency-auditor` |
| **No single-word generic slugs** | `[BLOCKER-STATIC]` | `auditor`, `linter` | `consistency-auditor`, `markdown-structure-linter` |
| **No >5 word slugs** | `[BLOCKER-STATIC]` | `long-form-philosophical-book-cross-ref-auditor` | `internal-reference-auditor` |
| **No vendor/model/harness tokens** | `[BLOCKER-PORTABILITY]` | `claude-code-reviewer`, `qwen-prose-editor` | `diff-security-reviewer`, `precision-prose-editor` |
| **No redundant filler prefixes** | `[BLOCKER-STATIC]` | `ai-quota-saver`, `llm-text-cleaner`, `my-auditor` | `token-quota-saver`, `prose-slop-cleaner` |
| **No redundant domain echo** | `[BLOCKER-STATIC]` | `ops/ops-quota-saver`, `writing/writing-editor` | `ops/token-quota-saver`, `writing/precision-line-editor` |

## 4. Companion File and Fixture Naming

- **`references/*.md`:** `kebab-case` descriptive topic names (`naming-conventions.md`, `promotion-gate.md`). Vague names (`notes.md`, `misc.md`, `temp.md`, `draft.md`, `todo.md`) are blocked.
- **`scripts/*.py`:** `snake_case` verb-noun names (`lint_skill.py`, `test_lint_skill.py`). Vague names (`helper.py`, `utils.py`, `script.py`, `main.py`) are blocked.
- **`fixtures/eval-suite.json` task IDs:** Must start with their lifecycle prefix so graders and reports separate task tiers cleanly:
  - `capability` -> `cap-<kebab-case>`
  - `regression` -> `reg-<kebab-case>`
  - `holdout` -> `holdout-<kebab-case>`

## 5. Renames and Deprecation

Never silently rename a published skill slug. To retire a bad name, add `metadata.deprecated: "true"` and `metadata.replaced_by: "<domain>/<new-name>"` for at least one minor release before removing the old slug.
