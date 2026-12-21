---
name: changelog-release-notes
description: Generate and audit accurate, user-facing SemVer changelogs and release notes (Keep a Changelog format) from git commit logs and PR summaries, clearly separating Breaking Changes, Added, Changed, Fixed, and Security with migration steps and zero hallucinated entries. Use when drafting or auditing CHANGELOG.md files, preparing versioned release notes, or categorizing commit history for public consumers. Do not use for linting raw git branch workflows or commit hooks, planning production deployment rollbacks, drafting Show HN launch marketing posts, or auditing academic citations.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "changelog,release-notes,semver,keep-a-changelog,writing,documentation"
  status: "VERIFIED"
---

# changelog-release-notes

Turn raw commit histories, PR summaries, and release diffs into accurate, user-facing SemVer changelogs and release notes following the Keep a Changelog structure. Separate breaking changes, additions, modifications, fixes, and security updates with explicit migration guidance and zero invented entries.

## Inputs Expected

- Target `CHANGELOG.md` or release notes Markdown file (`<target-file>`) when auditing existing notes.
- Source evidence when generating notes: git commit log, PR titles/summaries, issue references, or release diff.
- Target SemVer version (`x.y.z`) and ISO release date (`YYYY-MM-DD`), or explicit `[Unreleased]` status.

## Abstract Capability Contract

- `list_workspace`: locate `CHANGELOG.md`, release note drafts, and related version manifests without mutating files.
- `read_target`: inspect existing changelog entries, commit logs, PR summaries, and linked migration guides.
- `search_corpus`: verify cited PR/issue numbers, renamed flags, removed endpoints, or security advisories against source evidence.
- `run_verifier`: execute `scripts/audit_changelog.py` in `--dry-run` or strict mode to collect deterministic findings.
- `propose_diff`: draft user-facing release sections and minimal changelog edits grounded strictly in verified changes.
- `write_artifact`: update the target changelog or release notes file only when edits are requested and verified.
- `verify_state`: re-run `scripts/audit_changelog.py` after edits and confirm exit code `0` with zero `CRITICAL` issues.
- `emit_report`: deliver the drafted notes or prioritized audit report with verdict (`PASS`, `NEEDS-FIX`, `BLOCKED`).

## Execution Protocol

1. Load `references/changelog-semver-rules.md` for Keep a Changelog structure, SemVer bump criteria, commit-to-note translation rules, and migration block templates.
2. When auditing an existing file, run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_changelog.py <target-file> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-release checks, re-run without `--dry-run`: `python scripts/audit_changelog.py <target-file> --format json`.
3. When generating notes from git logs or PR summaries, filter and translate strictly from supplied evidence:
   - Drop internal noise (`WIP`, merge commits, typo fixes, formatting-only churn, internal refactors with no user impact).
   - Group user-facing changes under `### Breaking Changes`, `### Added`, `### Changed`, `### Deprecated`, `### Removed`, `### Fixed`, and `### Security` in canonical order; omit empty headers.
   - Verify SemVer bump consistency via `search_corpus`: any incompatible public API change requires a `MAJOR` bump (`0.x` exceptions documented explicitly).
4. Require concrete migration steps for every breaking change: what changed, who is affected, and the exact before/after upgrade action.
5. Check ordering, dates, and duplicates:
   - Keep `## [Unreleased]` first (when present), followed by `## [x.y.z] - YYYY-MM-DD` in strict descending SemVer order.
   - Remove duplicate version headings and all `TBD` / `TODO` / placeholder tokens before release.
6. Verify every claim against source commits or PR summaries—never invent features, bug fixes, CVE IDs, or benchmarks—and re-run `scripts/audit_changelog.py <target-file> --format json` via `verify_state`.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt release-note finalization instead of guessing when:

1. **Missing source evidence**: No commit log, PR summary, diff, or target changelog file is provided, or entries are requested for unverified changes.
2. **Version / date ambiguity**: A public release heading lacks a confirmed SemVer version or ISO date (`YYYY-MM-DD`), or SemVer bump conflicts with a detected breaking change.
3. **Breaking change lacking migration path**: A `BREAKING CHANGE` entry exists without enough detail to write accurate upgrade instructions.
4. **Unresolved placeholders or hallucinated entries**: Draft contains `TBD`, `TODO`, unverified CVE/PR numbers, or claims absent from the source evidence.
5. **Multi-release drift**: During multi-version edits or after context compaction, stop before appending new release sections until the live `CHANGELOG.md` and latest git tags are re-read from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/changelog-semver-rules.md` manually against the changelog text, print `python scripts/audit_changelog.py <target-file> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or wide release diff:** Audit or draft one version section per pass using plain tagged lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <line_or_version> | ACTION: <minimal fix>`
- **Post-compaction re-anchoring:** After compaction or interrupted editing on a release changelog, re-anchor via `read_target` on the top of `CHANGELOG.md`, the active version manifest, and the supplied commit log, and re-run `verify_state` with `scripts/audit_changelog.py` before emitting final release notes.

## Output Contract

```markdown
## Changelog & Release Notes Report - <target>

### Verdict & Summary
- Verdict: `PASS` | `NEEDS-FIX` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `versions=<n> | unreleased=<yes|no> | critical=<n> | moderate=<n>`

### Findings
| Severity | Code | Line / Version | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Draft / Revised Notes
- Clean Keep a Changelog Markdown (only when drafting or revising is requested).

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified commits, or missing migration steps.
```

## Gotchas

- Commit logs are written for maintainers, not users: dumping raw `merge branch`, `fix typo`, or `WIP` lines hides real impact behind noise.
- Empty `### Added` or `### Fixed` headings left over from templates clutter release notes and confuse automated release parsers.
- Listing a breaking change without a concrete upgrade step turns a minor SemVer update into a support incident; include exact renamed flags or replacement calls.
- Pre-release tags (`1.2.0-rc.1`) sort below their final release (`1.2.0`) under SemVer 2.0.0; verify descending order carefully during RC cuts.
