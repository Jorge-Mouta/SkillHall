---
name: git-pr-workflow
description: Enforce clean git and pull-request engineering workflows covering conventional commit messages, atomic scoped diffs, branch and worktree safety (banning destructive force-pushes to protected branches), pre-push self-review checklists, and high-signal PR descriptions with verification evidence. Use when preparing commits, organizing branches or worktrees, reviewing PR readiness, drafting PR descriptions, or auditing commit logs and diffs before push or merge. Do not use for writing public SemVer changelogs for end users, auditing GitHub Actions YAML permissions, scanning files for leaked API keys, or reviewing deep application business logic regressions.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "git,pull-request,commits,conventional-commits,diff,workflow,code-review"
  status: "VERIFIED"
---

# git-pr-workflow

Enforce clean, reviewable, reversible git and pull-request workflows before code leaves a local branch. Keep commits atomic and conventional, protect shared branches from destructive history rewrites, verify diffs stay scoped to one concern, and attach concrete verification evidence to every pull request.

## Inputs Expected

- Target artifact path: a commit-log text file, unified `.diff`/`.patch`, or PR description `.md`/`.json` (or pasted inline content when local execution is unavailable).
- Optional branch context: current branch name, base/target branch (e.g., `main`, `release/*`), and whether the branch is shared or protected.
- Optional size thresholds (`--max-diff-lines`, `--max-files`, `--max-subject-len`) and check mode (`--mode auto|commits|diff|pr`).

## Abstract Capability Contract

- `read_target`: inspect the commit log, unified diff, PR description, or branch metadata without mutating git history.
- `run_verifier`: execute `scripts/audit_git_pr.py` in `--dry-run` or strict mode to produce deterministic findings on commits, diffs, and PR payloads.
- `propose_diff`: emit rewritten conventional commit headers, split plans for mixed-concern diffs, safe branch/worktree commands, and structured PR descriptions.
- `verify_state`: confirm zero unresolved conflict markers, zero destructive bypass flags, and real test/verification output attached before recommending push or merge.
- `emit_report`: produce a prioritized readiness verdict (`READY`, `NEEDS-REVISION`, `BLOCKED`) with actionable fixes.

## Execution Protocol

1. Load `references/git-pr-standards.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, conventional commit rules, branch and worktree safety rules, diff sizing thresholds, and PR description template.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_git_pr.py <target-path> --dry-run --format json`
   - Pass `--mode commits`, `--mode diff`, or `--mode pr` when auto-detection is ambiguous.
   - To enforce a non-zero exit gate on `CRITICAL` findings, re-run without `--dry-run`: `python scripts/audit_git_pr.py <target-path> --format json`.
3. Inspect commit hygiene and branch safety via `read_target`:
   - Verify every commit header follows `<type>(<scope>): <imperative summary>` within the subject ceiling (default `72` chars).
   - Flag `WIP`, `fixup!`, `squash!`, `amend!`, and placeholder commit messages before push or merge.
   - Reject destructive force-pushes to protected branches (`main`, `master`, `release/*`, `prod`) and reject `--no-verify` hook bypasses.
   - Recommend isolated branches or git worktrees for parallel work rather than switching dirty checkouts or discarding uncommitted changes.
4. Check diff atomicity and scope:
   - Flag unresolved merge conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`).
   - Compare changed line count against `--max-diff-lines` (default `400`) and file count against `--max-files` (default `15`).
   - Identify mixed-concern diffs (for example, mixing feature logic, unrelated refactors, formatting sweeps, and infra changes) and emit a concrete commit-split plan.
5. Audit PR description quality and verification evidence:
   - Require a concise **Summary / Why**, **Scope / Changes**, **Verification Evidence / Test Plan** (actual commands and outcomes, not claims), and **Rollback / Risk Notes** when behavior or schema changes.
   - Flag placeholder markers (`TODO`, `TBD`, `FIXME`, `<fill in>`) and unchecked pre-merge checklist items.
6. Run the pre-push self-review checklist from `references/git-pr-standards.md` and emit the structured readiness report with concrete rewritten commit messages or PR body edits via `propose_diff`.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt push/merge recommendations instead of guessing when:

1. **Destructive force-push on protected or shared branch**: Any command attempts `git push --force` / `-f` (or unapproved `--force-with-lease`) against `main`, `master`, `release/*`, `prod`, or a shared branch.
2. **Hook or verification bypass**: Any workflow uses `--no-verify` (or skips required pre-commit/pre-push checks) to push broken or unverified changes.
3. **Unresolved merge conflicts**: Conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`) remain in any diff hunk or target file.
4. **Missing target or ambiguous branch state**: No commit log, diff, PR description, or inline content is provided, or the target branch cannot be determined for a history-rewriting action.
5. **Unverified evidence claims**: A PR claims tests passed with no command, log snippet, or verifiable outcome attached, or asks to mark a PR ready without running checks.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/git-pr-standards.md` manually against the supplied commit log, diff, or PR text, print `python scripts/audit_git_pr.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Oversized diff or small context window:** Audit one file group per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <line-or-section> | FIX: <minimal safe action>`
- **Post-compaction re-anchoring:** After context compaction on a multi-commit cleanup or PR prep session, re-anchor via `read_target` on the latest branch state, commit log, and PR draft, and re-run `verify_state` on the latest verifier JSON output before approving push or merge steps.

## Output Contract

```markdown
## Git & PR Workflow Audit - <target>

### Verdict & Summary
- Verdict: `READY` | `NEEDS-REVISION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Mode: `commits` | `diff` | `pr`
- Counts: `critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Pre-Push Action Plan
1. **Blockers to clear**: conflict markers, protected force-pushes, or `--no-verify` bypasses.
2. **Commit & diff hygiene**: rewritten conventional commit headers or atomic split plan.
3. **PR description & evidence**: required summary, test commands, and observed results.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified checks, or missing branch context.
```

## Gotchas

- `git push --force-with-lease` is safer than `--force` on personal feature branches, but it is still unsafe on shared or protected branches unless explicitly coordinated.
- Passing `git commit -n` silently invokes `--no-verify`; audit short flags as well as long flags.
- Squashing `WIP` commits into one giant commit fixes the message count but destroys atomicity; prefer interactive split/reorder before opening review.
- Saying "tests pass" without naming the command and result is not verification evidence; always record the exact check run and outcome (or state why it could not run).
