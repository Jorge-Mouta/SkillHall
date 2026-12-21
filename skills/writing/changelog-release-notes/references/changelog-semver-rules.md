# Changelog and SemVer Rules

Reference specification for `changelog-release-notes`. Rules follow Keep a Changelog 1.1.0 and Semantic Versioning 2.0.0 with strict source fidelity.

## Table of Contents

- [Heading and Ordering Rules](#heading-and-ordering-rules)
- [Section Categories](#section-categories)
- [SemVer Bump Criteria](#semver-bump-criteria)
- [Commit-to-Note Translation](#commit-to-note-translation)
- [Breaking Change Migration Template](#breaking-change-migration-template)
- [Finding Severity Taxonomy](#finding-severity-taxonomy)

## Heading and Ordering Rules

- Use level-2 headings for every release entry:
  - Unreleased work: `## [Unreleased]`
  - Released version: `## [x.y.z] - YYYY-MM-DD` (pre-release allowed: `## [x.y.z-rc.1] - YYYY-MM-DD`)
- Place `## [Unreleased]` at the top when present; never place it below a released version.
- Order released versions strictly descending by SemVer 2.0.0 precedence:
  - Compare `(major, minor, patch)` numerically, not lexicographically (`1.10.0` comes above `1.2.0`).
  - A final release (`2.0.0`) sorts above its pre-releases (`2.0.0-rc.1`, `2.0.0-beta.2`).
- Never duplicate a version heading (two `## [1.2.0]` blocks or two `## [Unreleased]` blocks).
- Always use valid calendar ISO dates (`YYYY-MM-DD`), never literal placeholders like `YYYY-MM-DD`, `TBD`, or `TODO`.

## Section Categories

Use only the subsections that contain verified user-facing items. Omit empty headers.

1. `### Breaking Changes` — incompatible API, CLI, schema, or behavior changes (always include migration steps).
2. `### Added` — new features, commands, endpoints, or capabilities.
3. `### Changed` — modifications to existing functionality that remain compatible.
4. `### Deprecated` — soon-to-be-removed features with replacement guidance and target removal version.
5. `### Removed` — features, flags, or endpoints removed in this release.
6. `### Fixed` — bug fixes described by user-visible symptom and resolved behavior.
7. `### Security` — vulnerability fixes, dependency patches addressing CVEs, and hardening notes.

## SemVer Bump Criteria

| Bump | Trigger | Example |
| :--- | :--- | :--- |
| `MAJOR` (`x+1.0.0`) | Incompatible public API, CLI flag removal/rename, config schema break, raised minimum runtime without compatibility layer. | Dropped `--legacy-mode` flag; changed JSON output root from array to object. |
| `MINOR` (`x.y+1.0`) | Backward-compatible feature addition or formal deprecation notice. | Added `--format json` flag; deprecated `old_endpoint()` in favor of `new_endpoint()`. |
| `PATCH` (`x.y.z+1`) | Backward-compatible bug fix, documentation fix bundled in package, or security patch with no API break. | Fixed UTF-8 crash on empty input files; patched XSS sanitization gap. |

For `0.y.z` pre-1.0 projects, document breaking changes under `### Breaking Changes` with migration steps even when the project bumps minor (`0.y+1.0`).

## Commit-to-Note Translation

Translate maintainer-focused commits into concise, outcome-focused sentences written for end users.

- **Include:** features, behavior changes, bug fixes with visible symptoms, deprecations, removals, security fixes, runtime requirement changes.
- **Exclude (noise):** `WIP`, `merge branch`, `merge pull request`, `fix typo`, `lint`, `format`, `bump ci`, `oops`, `minor tweaks`, `rebase`, `squash`, dead-code cleanup with zero runtime effect.
- **Format:** start each bullet with a concrete past-tense verb (`Added`, `Fixed`, `Removed`, `Renamed`, `Updated`), identify the affected surface (command, flag, endpoint, option), and reference verified PR/issue numbers only when supplied in the source log.
- **Never invent:** do not synthesize unverified CVE IDs, latency numbers, PR numbers, contributor handles, or undocumented fixes.

## Breaking Change Migration Template

Every breaking change entry must state impact and a concrete upgrade path:

```markdown
### Breaking Changes
- Removed `--raw` output flag in favor of `--format text`. **Migration:** Replace `--raw` with `--format text` in CI scripts and automation wrappers.
```

Minimum elements required to avoid `BREAKING_MISSING_MIGRATION`:
- What broke or changed (old symbol/flag/behavior).
- Explicit migration keyword and action (`Migration:`, `Upgrade:`, `Replace with`, `Action required`, or `Before`/`After`).

## Finding Severity Taxonomy

| Severity | Code | Meaning |
| :--- | :--- | :--- |
| `CRITICAL` | `NO_VALID_RELEASE_HEADING` | Document has zero valid `## [x.y.z] - YYYY-MM-DD` or `## [Unreleased]` headings. |
| `CRITICAL` | `DUPLICATE_VERSION_SECTION` | Same version or `Unreleased` heading appears more than once. |
| `CRITICAL` | `PLACEHOLDER_TEXT` | Contains `TBD`, `TODO`, `FIXME`, `XXX`, `[INSERT ...]`, or unreplaced date template. |
| `MODERATE` | `OUT_OF_ORDER_VERSION` | Versions are not sorted descending by SemVer 2.0.0, or `Unreleased` appears below a release. |
| `MODERATE` | `INVALID_RELEASE_DATE` | Release heading lacks a valid ISO `YYYY-MM-DD` date. |
| `MODERATE` | `EMPTY_SECTION_HEADER` | A `###` category header or released `## [x.y.z]` section contains no entries. |
| `MODERATE` | `INTERNAL_COMMIT_NOISE` | Raw internal commit messages (`WIP`, `merge branch`, `fix typo`, etc.) leaked into notes. |
| `MODERATE` | `BREAKING_MISSING_MIGRATION` | Breaking change lacks upgrade or migration instructions. |
