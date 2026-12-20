# Repository Hygiene Checklist

Reference taxonomy and decision rules for `repo-hygiene-auditor`. All rules favor reversible, dry-run-first maintenance and strict public-vs-private ignore boundaries.

## Table of Contents

- [Hygiene Taxonomy](#hygiene-taxonomy)
- [Root Clutter Thresholds](#root-clutter-thresholds)
- [Ignore Boundary Checklist](#ignore-boundary-checklist)
- [Encoding, Naming, and Duplicate Checks](#encoding-naming-and-duplicate-checks)
- [Safe Quarantine and Cleanup Decision Tree](#safe-quarantine-and-cleanup-decision-tree)

## Hygiene Taxonomy

| Severity | Definition | Typical Examples | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Clutter or boundary failures that risk leaking local artifacts, breaking portability, or polluting version control history. | Unignored `_site/`, `dist/`, `build/`, `scratch/`, `eval_runs/`, `.pytest_cache/`; stray backup/temp/OS-junk files (`*.bak`, `*.tmp`, `*.orig`, `*.swp`, `*~`, `.DS_Store`, `Thumbs.db`). | Block clean verdict; fix `.gitignore` or stage reversible removal after reference check and confirmation. |
| `MODERATE` | Structural drift or file anomalies that degrade maintainability, cross-platform diffs, or tooling reliability. | Non-placeholder zero-byte files; UTF-8 BOM headers; root directory exceeding `--max-root-files` threshold. | Schedule cleanup in a small, isolated commit after checking callers and scripts. |
| `MINOR` | Low-risk organizational friction or informational signals worth reviewing during routine maintenance. | Empty directories; mixed CRLF/LF line endings within a single text file; duplicate basenames across unrelated folders; inconsistent file naming styles. | Batch safely or document intentional exceptions. |

Never escalate style preferences into `CRITICAL` findings. Escalate only on boundary leaks, stray artifact pollution, broken encoding expectations, or unverified destructive actions.

## Root Clutter Thresholds

- **Default ceiling:** `15` direct loose files at repository root (configurable via `--max-root-files`).
- **Expected root files:** primary project documentation (`README.md`, `LICENSE`, `CHANGELOG.md`, `CONTRIBUTING.md`), build/runtime manifests (`pyproject.toml`, `package.json`, `Cargo.toml`, `Makefile`), and dotfile policies (`.gitignore`, `.gitattributes`, `.editorconfig`).
- **Commonly misplaced root files and target destinations:**
  - Ad-hoc notes, design memos, and guides -> `docs/`
  - One-off automation or maintenance scripts -> `scripts/`
  - Sample payloads, test assets, and seed data -> `fixtures/` or `tests/`
  - Local logs, exports, and experiment outputs -> `scratch/` (ignored) or outside the repository
- When relocating any root file, update documentation links, CI commands, and script paths in the same verified change set.

## Ignore Boundary Checklist

Verify `<target-dir>/.gitignore` enforces a crisp separation between shareable source files and private/generated workspace output:

- **Build and generated output:** `_site/`, `dist/`, `build/`, compiled bytecode (`__pycache__/`, `*.pyc`).
- **Test and tool caches:** `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, coverage reports (`htmlcov/`, `.coverage`).
- **Dependency and virtual environments:** `node_modules/`, `.venv/`, `venv/`.
- **Local scratch and evaluation artifacts:** `scratch/`, `eval_runs/`, temporary exports, ad-hoc debug dumps.
- **OS and editor junk:** `.DS_Store`, `Thumbs.db`, `*.swp`, `*.swo`, `*~`, `*.bak`, `*.tmp`, `*.orig`.
- **Private local config and credentials:** ensure local-only secret configuration files and personal credential stores remain outside version control and are ignored at the repository boundary.
- **Retroactive tracking check:** adding a rule to `.gitignore` only affects untracked files. Flag already-tracked artifacts separately and require confirmation before untracking them from index.

## Encoding, Naming, and Duplicate Checks

- **UTF-8 without BOM:** Source code, Markdown, JSON, YAML, and shell scripts should omit the `EF BB BF` byte-order mark so parsers, diff tools, and shebangs behave consistently across platforms.
- **Consistent line endings:** Mixed CRLF (`\r\n`) and LF (`\n`) inside the same text file cause noisy diffs and broken POSIX scripts. Normalize per `.gitattributes` rules rather than ad-hoc bulk rewrites.
- **Zero-byte files:** Exclude intentional markers (`__init__.py`, `.gitkeep`, `.nojekyll`, `.keep`). Treat all other 0-byte files as likely truncated writes or leftover placeholders needing confirmation before removal.
- **Duplicate basenames:**
  - Expected repeats: package entrypoints (`__init__.py`, `index.html`, `README.md`, `SKILL.md`, `expected.json`, `trigger-suite.json`, `eval-suite.json`).
  - Suspicious repeats: copied scripts with identical basenames across unrelated folders (`*copy*`, `old_*`, `v2_*`, backup clones). Compare content and inbound references before proposing consolidation.
- **Naming consistency:** Prefer one convention per directory (`kebab-case` for docs/assets/skill directories, `snake_case` for Python modules) and avoid spaces, version suffixes (`-final`, `-new`, `-old`), or ambiguous names (`temp`, `misc`, `stuff`).

## Safe Quarantine and Cleanup Decision Tree

1. **Inventory (read-only):** Run `scripts/audit_repo_hygiene.py <target-dir> --dry-run --format json` and inspect `summary` and `findings[]`.
2. **Classify provenance:** Is the candidate file/directory tracked, untracked-ignored, or untracked-unignored?
   - Untracked generated artifact in an ignored folder -> verify it is safe to recreate, then list as a low-risk local cleanup candidate.
   - Untracked artifact in an unignored folder -> add the matching `.gitignore` rule first, then confirm whether the folder should stay locally or be archived.
   - Tracked or uncommitted file -> **STOP** and require explicit human approval before proposing deletion.
3. **Verify references:** Use `search_corpus` to check code imports, script invocations, Markdown links, CI workflows, and test fixtures for any reference to the candidate path.
   - Any active reference found -> do not delete; either keep the file or include link/path updates in the proposed diff.
   - External/unknown consumers possible -> emit `[ESCALATE]` and defer removal.
4. **Prefer quarantine over immediate deletion:** For ambiguous or superseded files, propose moving them to an ignored archive folder (or git branch/stash) with a manifest of original paths and rationale.
5. **Confirm and re-verify:** After approved changes are applied, re-run `scripts/audit_repo_hygiene.py <target-dir> --format json` and confirm via `verify_state` that no new orphans, broken references, or boundary gaps were introduced.
