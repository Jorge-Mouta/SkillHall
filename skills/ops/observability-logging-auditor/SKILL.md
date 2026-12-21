---
name: observability-logging-auditor
description: Audit backend services (.py, .js, .ts) for production observability readiness covering structured JSON logging instead of raw print() or console.log(), correlation and request-ID propagation, secret and auth-header redaction in log statements, actionable /healthz and /readyz probes, and exception stack-trace capture instead of bare string logs. Use when reviewing backend service logging, health probe coverage, or request tracing before production release. Do not use for scanning raw repository configs for hardcoded API keys, writing blameless incident postmortems after an outage, auditing SQL query performance, or triaging flaky unit tests.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "observability,logging,structured-logs,healthz,tracing,redaction"
  status: "VERIFIED"
---

# observability-logging-auditor

Audit Python, JavaScript, and TypeScript backend services for production observability readiness. Verify structured JSON logging, secret redaction, exception context capture, request-ID propagation, and health/readiness probes using the deterministic verifier before recommending release approval.

## Inputs Expected

- Target backend service directory or source file path (`<target-path>`) containing `.py`, `.js`, or `.ts` service modules.
- Optional log format standard, correlation header convention (for example `X-Request-ID` or `traceparent`), or probe route overrides.
- Optional inline code excerpts when local verifier execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: enumerate `.py`, `.js`, and `.ts` service files while skipping tests, dependency folders, and build outputs.
- `read_target`: inspect logger setup, log statements, `except`/`catch` handlers, middleware headers, and health/readiness probe routes.
- `run_verifier`: execute `scripts/audit_observability_logging.py` in read-only or `--dry-run` mode to collect deterministic findings.
- `propose_diff`: emit minimal patches introducing structured logging, redaction, exception context, correlation propagation, and health probes.
- `verify_state`: confirm raw verifier JSON output, redacted log fields, and probe/tracing presence after edits.
- `emit_report`: output a prioritized observability verdict (`OBSERVABLE`, `NEEDS-INSTRUMENTATION`, `BLOCKED`) with actionable fixes.

## Execution Protocol

1. Load `references/observability-logging-spec.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, structured JSON schema, redaction rules, exception logging patterns, and probe contracts.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_observability_logging.py <target-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` secret-logging findings in CI or pre-release checks, re-run without `--dry-run`: `python scripts/audit_observability_logging.py <target-path> --format json`.
3. Inspect `CRITICAL` redaction gates:
   - Flag any log, `print()`, or `console.*` call emitting `authorization`, `cookie`, `api_key`, `password`, `token`, or auth-header payloads without explicit redaction or masking.
   - Require immediate removal from logs and credential rotation if live secrets already reached centralized log sinks.
4. Inspect `MODERATE` logging and probe gates:
   - **Exception context**: check `except` and `catch` blocks for bare string logs lacking `exc_info=True`, `logger.exception(...)`, or the bound error object/stack trace.
   - **Structured logging**: flag raw `print()` and `console.log()` calls in service handlers; replace with a structured JSON logger carrying level, timestamp, service, and event fields.
   - **Health and readiness probes**: confirm at least one actionable `/health`, `/healthz`, or `/readyz` route exists across the service directory, distinguishing liveness from dependency readiness.
5. Inspect `MINOR` tracing correlation gates:
   - Confirm inbound request/correlation ID headers (`X-Request-ID`, `X-Correlation-ID`, or `traceparent`) are read, generated when absent, attached to structured logs, and forwarded to downstream calls.
6. Emit minimal, diff-ready remediation patches, then re-run `run_verifier` to verify zero remaining `CRITICAL` findings.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt release approval instead of guessing when:

1. **Missing or ambiguous target**: No service directory, file path, or source excerpt is supplied, or the target path does not exist.
2. **Active credential or auth-header logging**: Log statements serialize raw `authorization`, `cookie`, `api_key`, `password`, or `token` values; block release and recommend log scrubbing plus credential rotation if emitted in live environments.
3. **Request to suppress redaction or disable probes**: A user asks to log raw bearer tokens or ship a production service without health/readiness probes.
4. **Incomplete service context**: Only a partial handler file was provided and directory-wide probe or middleware checks cannot be verified from disk.
5. **Multi-file instrumentation drift or compaction**: During iterative logging refactors or after context compaction, stop approving patches until active logger configuration, probe routes, and latest verifier JSON output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/observability-logging-spec.md` manually against the supplied code, print `python scripts/audit_observability_logging.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large service:** Audit one module directory per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | TARGET: <file:line> | ACTION: <minimal safe fix>`
- **Post-compaction re-anchoring:** After compaction or resumed review on multi-file logging changes, re-anchor via `read_target` on the logger initialization module, middleware/probe definitions, and latest verifier JSON output via `verify_state` before proposing further edits.

## Output Contract

```markdown
## Observability & Logging Audit - <target>

### Verdict & Summary
- Verdict: `OBSERVABLE` | `NEEDS-INSTRUMENTATION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Instrumentation Patch Plan
1. **Redaction fixes (critical)**: strip or mask secret/auth-header fields and escalate rotation if emitted live.
2. **Structured logging & exceptions**: replace raw `print()`/`console.log()` calls and attach stack/exception context in `except`/`catch` handlers.
3. **Probes & correlation IDs**: add `/healthz` and `/readyz` routes and propagate request/correlation IDs across handlers and logs.

### Escalations & Gaps
- Any `[ESCALATE]` items, rotation requirements, or unverified middleware/runtime context.
```

## Gotchas

- Logging full HTTP request header maps accidentally dumps `Authorization` and `Cookie` values even when no variable is literally named `password` or `token`.
- Calling `logger.error("request failed")` inside an `except` block drops the stack trace and root exception type, making production incidents far harder to diagnose.
- A `/healthz` endpoint that only returns a static `"ok"` string verifies process liveness, not whether database pools or message queues are ready (`/readyz`).
- Raw `print()` and `console.log()` output loses log levels, timestamps, and structured keys, breaking log aggregation filters and alert rules.
