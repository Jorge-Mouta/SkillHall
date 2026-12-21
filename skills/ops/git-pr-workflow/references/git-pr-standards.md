# Git & PR Workflow Standards

Reference taxonomy, conventional commit rules, branch/worktree safety guardrails, diff sizing thresholds, and PR description template for `git-pr-workflow`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Conventional Commit Specification](#conventional-commit-specification)
- [Branch and Worktree Safety](#branch-and-worktree-safety)
- [Atomic Diff Sizing and Concern Boundaries](#atomic-diff-sizing-and-concern-boundaries)
- [Pre-Push Self-Review Checklist](#pre-push-self-review-checklist)
- [High-Signal PR Description Template](#high-signal-pr-description-template)

## Severity Taxonomy

| Severity | Definition | Typical Examples | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Integrity, branch-safety, or unmerged-state defects that block push or merge immediately. | Unresolved merge conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`); force-push commands (`--force`, `-f`) targeting protected/shared branches; `--no-verify` / `-n` hook bypasses. | Block verdict (`BLOCKED`); emit `[ESCALATE]` and halt until resolved. |
| `MODERATE` | Workflow defects that obscure history, weaken reviewability, or leave PR readiness unverified. | Non-conventional commit headers; `WIP`/`fixup!`/`squash!`/`amend!` commits; oversized diffs exceeding `--max-diff-lines` or `--max-files`; missing PR Summary or Verification/Test Plan; `TBD`/`TODO`/`FIXME` placeholders in PR body. | Mark `NEEDS-REVISION`; rewrite commits, split diff, or complete evidence before merge. |
| `MINOR` | Low-risk polish signals that improve scanning and review ergonomics. | Commit subject longer than `--max-subject-len` (default `72` chars); mixed-concern directories inside a modest diff; unchecked PR checklist items (`- [ ]`). | Clean up during pre-push polish or document why intentionally deferred. |

## Conventional Commit Specification

Format: `<type>(<optional-scope>)<!>: <imperative summary>`

- **Allowed types:**
  - `feat`: new user- or API-visible capability
  - `fix`: bug fix in existing behavior
  - `docs`: documentation-only changes
  - `style`: formatting/whitespace with zero logic change
  - `refactor`: structural change with preserved external behavior
  - `perf`: measurable performance improvement
  - `test`: adding or updating tests only
  - `build`: build system or dependency changes
  - `ci`: continuous integration pipeline changes
  - `chore`: routine maintenance outside production code
  - `revert`: reverting a prior commit
- **Subject rules:**
  - Use imperative, present tense ("add retry guard", not "added retry guard").
  - Keep subject length `<= 72` characters (default `--max-subject-len`).
  - Omit trailing periods on the subject line.
  - Mark breaking changes with `!` before `:` and explain migration impact in the commit body or footer (`BREAKING CHANGE: ...`).
- **Disallowed before push/merge:** `WIP`, `fixup!`, `squash!`, `amend!`, `temp`, `tmp`, `misc updates`, `DO NOT MERGE`.

## Branch and Worktree Safety

- **Protected branches (`main`, `master`, `release/*`, `prod`, `production`):**
  - Never force-push (`git push --force`, `git push -f`, or unapproved `--force-with-lease`).
  - Prefer pull requests with linear or squash merges per repository policy.
  - To undo a pushed commit on a protected branch, use `git revert <sha>` rather than `git reset --hard`.
- **Feature branches:**
  - Use `--force-with-lease` only on a solo, unshared feature branch after rebase, never bare `--force`.
  - Keep branch names descriptive and kebab-cased (`feat/retry-backoff`, `fix/null-cursor`, `docs/adr-index`).
- **Worktrees for parallel work:**
  - Prefer `git worktree add ../repo-task-b -b feat/task-b main` over stashing and switching mid-change.
  - Inspect `git status` and `git diff --stat` before removing a worktree; never force-remove a worktree holding uncommitted edits.
- **Hook integrity:**
  - Never pass `--no-verify` or `git commit -n` to dodge failing linters, formatters, or test hooks. Fix the underlying failure or escalate the blocker.

## Atomic Diff Sizing and Concern Boundaries

- **Default review ceilings:**
  - Changed lines (`additions + deletions`): `400` (`--max-diff-lines`).
  - Modified files: `15` (`--max-files`).
- **Concern buckets to separate into distinct commits or PRs:**
  - `src` / `lib` / `app` (production logic)
  - `tests` / `fixtures` (new tests coupled with a single fix/feature are fine; unrelated test overhauls belong separately)
  - `docs` (standalone documentation rewrites)
  - `infra` / `ci` / `.github` / `deploy` (pipeline and deployment configuration)
  - `migrations` / `schema` (database or contract changes)
- **Splitting pattern:** Keep mechanical renames, formatting sweeps, and refactors in separate commits/PRs from behavioral changes so reviewers can verify intent quickly and reverts stay surgical.

## Pre-Push Self-Review Checklist

Before pushing or marking a PR ready for review, verify:

1. **Conflicts:** zero unresolved `<<<<<<<`, `=======`, `>>>>>>>` markers anywhere in the diff.
2. **Scope:** every changed hunk serves the stated PR goal; no stray debug prints, unrelated edits, or generated artifacts.
3. **Commits:** each commit is atomic, conventional, and free of `WIP` / `fixup!` / `squash!` prefixes.
4. **Safety:** no force-push to protected branches and no `--no-verify` bypasses.
5. **Verification:** exact commands executed and concise outcomes recorded (tests, linter, build, or manual check).
6. **Risk & rollback:** note breaking changes, feature flags, or rollback steps for behavioral/schema edits.

## High-Signal PR Description Template

```markdown
## Summary
- <1-3 bullets explaining what changed and why>

## Scope & Changes
- `<path>`: <concise reason for change>
- Explicitly out of scope: <what was intentionally left untouched>

## Verification Evidence
- `<exact command run>` -> `<PASS/FAIL summary with counts>`
- `<manual or edge-case check>` -> `<observed result>`

## Risk & Rollback
- Risk level: Low | Medium | High
- Rollback plan: `<git revert <sha> or flag toggle>`
```
