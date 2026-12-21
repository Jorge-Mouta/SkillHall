---
name: cli-ergonomics-designer
description: "Design and audit command-line tools (Python, Node, Go, Rust) for developer-grade CLI ergonomics: clear --help usage and examples, deterministic non-zero exit codes, machine-readable --json or --format output, --dry-run for mutating actions, strict stdout data versus stderr logs and errors separation, and cross-platform path handling. Use when building, reviewing, or refactoring CLI entrypoints, argument parsers, and terminal automation tools. Do not use for designing web browser hero onboarding widgets, writing REST API OpenAPI contracts, auditing Docker container privileges, or building graphical desktop UIs."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "cli,ergonomics,dx,exit-codes,stdout,cross-platform"
  status: "VERIFIED"
---

# cli-ergonomics-designer

Design and audit command-line tools so both humans and scripts can rely on predictable flags, clean stream separation, safe dry-run previews, deterministic exit codes, and cross-platform paths.

## Inputs Expected

- Target CLI entrypoint file or tool directory (`<target-path>`), optional ignored directories (`--ignore`), and implementation language (Python, Node/TS, Go, Rust).
- Optional parser snippet, help output, or mutating command specification when local verifier execution is unavailable.
- Optional automation constraints (piped stdout consumers, CI exit-code gates, OS targets).

## Abstract Capability Contract

- `list_workspace`: enumerate CLI entrypoints and command modules without mutating source files.
- `read_target`: inspect argument parsers, error handlers, exit paths, output streams, and filesystem operations.
- `search_corpus`: trace shared logger helpers, path utilities, and subcommand registration across the tool.
- `run_verifier`: execute `scripts/audit_cli_ergonomics.py` in read-only or `--dry-run` mode to collect deterministic ergonomic findings.
- `propose_diff`: emit minimal parser, exit-code, stream-separation, `--dry-run`, or cross-platform path improvements without breaking documented flags silently.
- `verify_state`: confirm raw verifier JSON output, `--help` clarity, and exit-code behavior across success and error paths.
- `emit_report`: output a prioritized CLI ergonomics verdict (`PASS`, `NEEDS-IMPROVEMENT`, `BLOCKED`) with actionable fixes.

## Execution Protocol

1. Load `references/cli-ergonomics-guidelines.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, cross-language CLI patterns (Python, Node, Go, Rust), and stream/exit-code contracts.
2. Run the deterministic verifier first via `run_verifier`:
   - `python scripts/audit_cli_ergonomics.py <target-path> --dry-run --format json`
   - Pass `--ignore <csv>` only to skip generated, build, or fixture directories outside scope.
   - To enforce a non-zero exit gate on `CRITICAL` defects in CI, re-run without `--dry-run`: `python scripts/audit_cli_ergonomics.py <target-path> --format json`.
3. Inspect each CLI entrypoint via `read_target` and helpers via `search_corpus`:
   - Confirm error handlers never exit with status `0` on failure (`sys.exit(0)` / `process.exit(0)` inside error branches).
   - Confirm human diagnostics, warnings, and errors go to `stderr`, keeping `stdout` strictly for command output and machine-readable payloads.
   - Confirm parsers declare a clear description, usage synopsis, and concise examples under `--help`.
4. Audit mutating actions and scriptability:
   - Require `--dry-run` (or preview mode) on destructive or filesystem-mutating commands.
   - Recommend `--format json|text` or `--json` for tools consumed by CI pipelines, shell pipes, or automation agents.
5. Audit cross-platform portability:
   - Flag hardcoded OS-specific path literals (Windows drive letters or Unix `/tmp/` assumptions) and replace them with `pathlib.Path`, `tempfile`, `path.join`, `filepath.Join`, or `std::path::PathBuf`.
6. Propose backward-compatible ergonomic improvements ordered by severity (`CRITICAL` first) and flag any breaking flag renames for explicit confirmation.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt breaking interface edits instead of guessing when:

1. **Missing or ambiguous target**: No CLI file, directory, or entrypoint snippet is supplied, or the target path does not exist.
2. **Breaking public CLI flag contract**: Renaming or removing an existing flag, subcommand, or exit-code meaning could break downstream scripts or CI pipelines without a deprecation window.
3. **Unparseable entrypoint syntax**: A Python entrypoint fails AST parsing; report the exact file and line rather than skipping it silently.
4. **Silent success masking failure**: Error paths returning exit code `0` conflict with unclear retry/partial-failure semantics; confirm intended exit code contract before modifying automation callers.
5. **Multi-command audit drift**: During large CLI suites or after context compaction, stop before proposing further refactors until entrypoint state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/cli-ergonomics-guidelines.md` manually against the supplied CLI code (including Go and Rust entrypoints), print `python scripts/audit_cli_ergonomics.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or multi-command suite:** Audit one subcommand or entrypoint file per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <relpath>:<line> | FIX: <minimal change>`
- **Post-compaction re-anchoring:** After compaction or interrupted multi-file audit, re-anchor via `read_target` on the active CLI entrypoints and latest verifier JSON output, and re-run `verify_state` before proposing further changes.

## Output Contract

```markdown
## CLI Ergonomics Audit - <target>

### Verdict & Summary
- Verdict: `PASS` | `NEEDS-IMPROVEMENT` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | entrypoints=<n> | critical=<n> | moderate=<n> | minor=<n> | parse_errors=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Ergonomic Improvement Plan
1. **Exit-code blockers (`CRITICAL`)**: eliminate zero exit codes on error paths.
2. **Safety & stream hygiene (`MODERATE`)**: add `--help` descriptions, `--dry-run` on mutating ops, `stderr` routing for errors, and portable path APIs.
3. **Automation polish (`MINOR`)**: expose `--json` or `--format json|text` for structured consumers.

### Escalations & Gaps
- Any `[ESCALATE]` items, breaking flag changes awaiting approval, or non-Python/JS files reviewed manually.
```

## Gotchas

- Printing progress banners or error lines to `stdout` breaks downstream `jq` and pipe consumers even when `--json` is passed.
- Using `/tmp/` directly fails on Windows and restricted containers; always resolve temp storage via `tempfile.gettempdir()`, `os.tmpdir()`, `os.TempDir()`, or `std::env::temp_dir()`.
- Exit code `0` inside a `catch` or `except` block fools CI gates into reporting green builds after real failures.
- Keep `SKILL.md` examples consistent across flags: document `--dry-run` behavior explicitly so users know it performs zero mutations and returns `0` for preview-only runs.
