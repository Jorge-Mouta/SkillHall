# CLI Ergonomics Guidelines

Reference taxonomy and cross-language patterns for `cli-ergonomics-designer`. Covers Python, Node/TypeScript, Go, and Rust command-line tools.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Help, Usage, and Examples](#help-usage-and-examples)
- [Exit Code Contract](#exit-code-contract)
- [Stream Separation: stdout vs stderr](#stream-separation-stdout-vs-stderr)
- [Dry-Run Safety and Machine Output](#dry-run-safety-and-machine-output)
- [Cross-Platform Path Handling](#cross-platform-path-handling)
- [Cross-Language Idioms](#cross-language-idioms)

## Severity Taxonomy

| Severity | Code | Definition | Default Action |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `ZERO_EXIT_ON_ERROR` | Error handler (`except` / `catch`) exits with status `0`, masking failure from callers and CI. | Change to deterministic non-zero exit code (`1` runtime failure, `2` usage error). |
| `MODERATE` | `MISSING_HELP_DESCRIPTION` | CLI argument parser lacks a clear description, usage summary, or help metadata. | Add concise one-sentence description, argument help text, and usage examples. |
| `MODERATE` | `MUTATING_WITHOUT_DRY_RUN` | CLI entrypoint performs destructive or file-mutating operations without `--dry-run`. | Add `--dry-run` to preview planned actions without modifying disk or remote state. |
| `MODERATE` | `ERROR_TO_STDOUT` | Error messages or exception diagnostics are written to `stdout` instead of `stderr`. | Route errors, warnings, and progress logs exclusively to `stderr`. |
| `MODERATE` | `HARDCODED_OS_PATH` | Hardcoded OS-specific path literal (Windows drive letter or Unix `/tmp/` path). | Replace with stdlib cross-platform path joining and temp-directory APIs. |
| `MODERATE` | `PARSE_ERROR` | Python target file failed UTF-8 decoding or AST syntax parsing. | Repair syntax before certifying CLI ergonomics. |
| `MINOR` | `MISSING_MACHINE_OUTPUT_FORMAT` | CLI entrypoint does not expose `--json` or `--format` for structured output. | Add `--format json|text` (or `--json`) for scriptable downstream consumption. |

Treat `ZERO_EXIT_ON_ERROR` as a release blocker because silent success corrupts automation pipelines, cron jobs, and CI checks.

## Help, Usage, and Examples

A first-time user running `<tool> --help` should understand what the tool does and run a working command in seconds:

- Lead with a one-line purpose statement (what it operates on and whether it is read-only by default).
- Group flags logically with defaults, allowed enum values (`choices`), and short/long aliases where conventional.
- Include 2–3 copy-pasteable usage examples covering the common case, `--dry-run`, and `--format json`.
- Print `--help` and `--version` cleanly to `stdout` with exit code `0`.

## Exit Code Contract

| Code | Meaning | When to Return |
| :--- | :--- | :--- |
| `0` | Success (or preview completed) | Command succeeded, `--help`/`--version` shown, or `--dry-run` finished without fatal errors. |
| `1` | Operational / policy failure | Runtime error, failed verification gate, or one or more `CRITICAL` findings in strict mode. |
| `2` | Invalid usage / bad input | Unknown flag, invalid option value, or missing required target path. |

Never catch an exception only to print a message and return `0`. If a command intentionally allows soft warnings, exit `0` only on non-fatal warnings and document the threshold explicitly.

## Stream Separation: stdout vs stderr

- **`stdout` (data channel):** Structured payloads (`--format json`), tables, lists, generated artifacts, and requested results. Must remain parseable when piped (`my-cli --format json | jq .`).
- **`stderr` (diagnostic channel):** Error messages (`error: ...`), warnings, spinners, progress updates, and interactive prompts.
- When `stdout` is not a TTY, avoid ANSI escape codes, interactive confirmations, or multi-line decorative banners that corrupt pipes.

## Dry-Run Safety and Machine Output

- **Mutating operations:** Any command that deletes, overwrites, moves, renames, or publishes state should support `--dry-run` and clearly print what *would* change without touching the filesystem or network.
- **Stable JSON contract:** Use explicit top-level keys (`status`, `summary`, `findings`, `exit_code`) with deterministic ordering so diffs and automated checks stay reproducible.
- **Avoid mixing text and JSON:** When `--format json` is selected, emit valid JSON only on `stdout`. Send human diagnostics to `stderr`.

## Cross-Platform Path Handling

- **Python:** Use `pathlib.Path` for joining and normalization, `as_posix()` when emitting portable JSON paths, and `tempfile.gettempdir()` / `TemporaryDirectory` instead of hardcoded `/tmp/` strings.
- **Node / TypeScript:** Use `node:path` (`path.join`, `path.resolve`) and `node:os` (`os.tmpdir()`).
- **Go:** Use `path/filepath` (`filepath.Join`, `filepath.Clean`) and `os.TempDir()`.
- **Rust:** Use `std::path::{Path, PathBuf}` and `std::env::temp_dir()`.
- Avoid assuming case-sensitive filesystems or `\` vs `/` separators inside string concatenation.

## Cross-Language Idioms

- **Python (`argparse` / `click` / `typer`):** Provide `ArgumentParser(description=..., epilog=...)`, explicit `choices=("json", "text")`, `sys.stderr.write(...)` or `print(..., file=sys.stderr)`, and `raise SystemExit(code)`.
- **Node / TypeScript (`commander` / `yargs` / `node:util.parseArgs`):** Set `.name()`, `.description()`, and `.usage()`, write errors with `console.error(...)`, and set `process.exitCode = 1` instead of abrupt `process.exit(0)` in `catch`.
- **Go (`flag` / `cobra`):** Populate `Short`, `Long`, and `Example` fields, write errors to `os.Stderr`, return non-zero from `os.Exit(1)` after deferred cleanup.
- **Rust (`clap`):** Derive `#[command(name, about, long_about, after_help)]`, emit errors via `eprintln!`, and return `ExitCode::FAILURE` / `std::process::ExitCode` cleanly.
