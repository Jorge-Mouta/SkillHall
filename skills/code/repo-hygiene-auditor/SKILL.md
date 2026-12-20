---
name: repo-hygiene-auditor
description: Audit software repositories and project workspaces for clutter, stray temp or backup files, empty directories, zero-byte orphans, missing .gitignore boundaries, root-level sprawl, duplicate basenames, and UTF-8 BOM or mixed line-ending anomalies. Use when cleaning up a workspace, hardening public-vs-private ignore boundaries, or building a reversible, dry-run-first repository cleanup plan. Do not use for refactoring application logic, auditing PR code diffs for runtime regressions, designing module architecture boundaries, or scanning for cryptographic and OWASP vulnerabilities.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "hygiene,organization,cleanup,gitignore,repository,maintenance"
  status: "VERIFIED"
---

# repo-hygiene-auditor

Keep software repositories and project workspaces clean, organized, and free of clutter without destructive mistakes. Produce a deterministic inventory first, verify references and ignore boundaries, and emit a reversible cleanup plan before anything is removed.

## Inputs Expected

- Target repository or workspace path (`<target-dir>`), optional ignore list, and root-file ceiling (`--max-root-files`).
- Optional `.gitignore`, `.gitattributes`, or directory listing when local verifier execution is unavailable.
- Optional repository status indicating which candidate paths are tracked, untracked, or uncommitted.

## Abstract Capability Contract

- `list_workspace`: enumerate directories, root files, empty folders, and ignore boundaries without mutating files.
- `read_target`: inspect `.gitignore`, candidate metadata, encoding markers, and line endings.
- `search_corpus`: check inbound imports, script references, links, and CI references before proposing removal or moves.
- `run_verifier`: execute `scripts/audit_repo_hygiene.py` in read-only or `--dry-run` mode to collect deterministic findings.
- `propose_diff`: emit minimal `.gitignore` additions or reversible move/archive plans; never apply unconfirmed deletions.
- `verify_state`: confirm target paths, reference checks, raw verifier JSON output, and post-change cleanliness on disk.
- `emit_report`: output a prioritized hygiene verdict (`CLEAN`, `NEEDS-CLEANUP`, `BLOCKED`) with safe cleanup actions.

## Execution Protocol

1. Load `references/repo-hygiene-checklist.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, root clutter thresholds, `.gitignore` boundary checklist, and quarantine decision tree.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_repo_hygiene.py <target-dir> --dry-run --format json`
   - Pass `--max-root-files <int>` (default `15`) or `--ignore <csv>` only when project conventions require custom limits or extra skipped directories.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or local checks, re-run without `--dry-run`: `python scripts/audit_repo_hygiene.py <target-dir> --format json`.
3. Inspect `.gitignore` and tracked-vs-ignored boundaries via `read_target`:
   - Flag build outputs, caches, scratch directories, evaluation runs, and local artifacts present without matching ignore rules.
   - Distinguish intentional zero-byte markers (`__init__.py`, `.gitkeep`, `.nojekyll`) from orphaned empty files.
4. Review structural and encoding hygiene:
   - Check root-level loose file count against the threshold and suggest destination folders (`docs/`, `scripts/`, `config/`, `fixtures/`) only for misplaced files.
   - Check duplicate basenames across unrelated folders to separate superseded copies from intentional per-package entrypoints.
   - Flag UTF-8 BOM headers, mixed CRLF/LF line endings, and inconsistent naming conventions.
5. Before proposing removal or quarantine of any file or directory, run `search_corpus` to verify inbound references across code, configs, documentation, and automation scripts.
6. Build a reversible, phased cleanup plan separating safe `.gitignore` edits, low-risk moves/quarantine, and deletions requiring explicit human confirmation.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt destructive proposals instead of guessing when:

1. **Missing or ambiguous target**: No repository path or directory listing is supplied, or the target directory does not exist.
2. **Tracked or uncommitted deletions**: Never silently delete, overwrite, or advise immediate deletion of tracked, staged, or uncommitted files. Always require a dry-run inventory, reference check, and explicit user confirmation first.
3. **Unverified reference blast radius**: Candidate files or folders have not been checked for inbound references via `search_corpus`, or external consumers live outside the workspace.
4. **Ignore boundary conflict**: Never bypass `.gitignore` public-vs-private boundary checks to keep build outputs, local notes, scratch folders, or evaluation artifacts unignored without explicit documented intent.
5. **Multi-step cleanup drift**: During multi-step cleanups or after context compaction, stop before issuing new move/delete proposals until state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/repo-hygiene-checklist.md` manually against the provided tree and `.gitignore`, print `python scripts/audit_repo_hygiene.py <target-dir> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or table drift:** Audit one top-level directory per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <relpath> | ACTION: <minimal safe action>`
- **Post-compaction re-anchoring:** After compaction or lost session state on a multi-step cleanup, re-anchor via `read_target` on the active target tree, `.gitignore`, and saved cleanup plan, and re-run `verify_state` on the latest verifier JSON output on disk before proposing further moves or removals.

## Output Contract

```markdown
## Repository Hygiene Audit - <target>

### Verdict & Summary
- Verdict: `CLEAN` | `NEEDS-CLEANUP` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | dirs=<n> | root_files=<n>/<max> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Path | Evidence | Recommended Action |
| :--- | :--- | :--- | :--- | :--- |

### Reversible Cleanup Plan
1. **Dry-run & backup**: confirm inventory and clean git checkpoint before edits.
2. **Ignore boundary updates**: `.gitignore` additions (non-destructive).
3. **Quarantine / moves**: reversible moves after `search_corpus` reference verification.
4. **Confirmed removals only**: list candidate deletions awaiting explicit user approval.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified external references, or skipped checks.
```

## Gotchas

- Treating `.gitignore` as retroactive fails: adding a pattern does not untrack already-committed build or scratch files.
- Deleting every empty file blindly breaks Python packages (`__init__.py`) and Git directory placeholders (`.gitkeep`, `.nojekyll`).
- Duplicate basenames are normal in monorepos and skill libraries; flag only unrelated copies that create ambiguity or drift.
- Running a cleanup script in read-only audit mode first catches false positives before touching repository history.
