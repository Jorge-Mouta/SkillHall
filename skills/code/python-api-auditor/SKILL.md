---
name: python-api-auditor
description: "Audit Python backend web APIs (FastAPI, Starlette, Flask, Django REST) for reliability and safety defects: missing outbound HTTP timeouts, bare except or swallowed exceptions, mutable default arguments, unvalidated raw request dicts, blocking sync I/O inside async def routes, and debug mode left enabled. Use when reviewing Python API handlers, backend services, or route modules before release. Do not use for diffing OpenAPI JSON schemas for backward compatibility, auditing SQL migration DDL locks, reviewing OAuth/JWT RBAC policies, or auditing React frontend code."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "python,api,fastapi,flask,django,reliability"
  status: "VERIFIED"
---

# python-api-auditor

Audit Python backend web APIs for runtime reliability, event-loop safety, and unsafe deserialization or debug configuration defects. Produce deterministic AST-backed findings before proposing targeted, minimal fixes.

## Inputs Expected

- Target Python file or backend service directory (`<target-path>`), optional ignored directories (`--ignore`), and framework context (FastAPI, Starlette, Flask, Django REST).
- Optional route snippets or module excerpts when local verifier execution is unavailable.
- Optional runtime expectations (sync WSGI vs async ASGI worker model, outbound client wrappers, schema validation library).

## Abstract Capability Contract

- `list_workspace`: enumerate Python modules and route packages without mutating source files.
- `read_target`: inspect route handlers, outbound HTTP helpers, deserialization boundaries, and app runner configuration.
- `search_corpus`: trace wrapper helpers, shared HTTP client factories, and global exception handlers across the codebase.
- `run_verifier`: execute `scripts/audit_python_api.py` in read-only or `--dry-run` mode to collect deterministic AST findings.
- `propose_diff`: suggest minimal, framework-idiomatic remediations (explicit timeouts, typed request schemas, safe loaders, async-safe I/O) without changing public API contracts silently.
- `verify_state`: confirm target syntax, raw verifier JSON output, and absence of regressions after approved edits.
- `emit_report`: output a prioritized reliability verdict (`PASS`, `NEEDS-FIX`, `BLOCKED`) with line-referenced findings.

## Execution Protocol

1. Load `references/python-api-standards.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, framework-specific remediation patterns, and async vs sync guidelines.
2. Run the deterministic AST verifier first via `run_verifier`:
   - `python scripts/audit_python_api.py <target-path> --dry-run --format json`
   - Pass `--ignore <csv>` only to skip generated or vendored directories outside project scope.
   - To enforce a non-zero exit gate on `CRITICAL` defects in CI or pre-release checks, re-run without `--dry-run`: `python scripts/audit_python_api.py <target-path> --format json`.
3. Inspect each flagged site via `read_target` and surrounding callers via `search_corpus`:
   - Verify outbound `requests`, `httpx`, and `urlopen` calls carry explicit bounded `timeout=` values (never omitted or `None`).
   - Flag bare `except:` clauses, swallowed `except Exception: pass` blocks, and unsafe `pickle.loads` / `yaml.load` without `SafeLoader`.
   - Flag blocking synchronous I/O (`requests.*`, `time.sleep`) inside `async def` handlers that stall the ASGI event loop.
   - Flag `debug=True` left enabled in app runners or constructors.
4. Review structural reliability defects not covered by syntax alone:
   - Mutable default arguments (`[]`, `{}`, `set()`) leaking state across requests.
   - Raw `request.json()` payloads consumed directly without Pydantic, Marshmallow, or serializer validation.
5. Check whether custom HTTP client wrappers inject a default timeout or whether middleware masks swallowed failures before finalizing severity.
6. Present concrete, minimal remediation diffs ordered by severity (`CRITICAL` first) without altering external request/response schemas unexpectedly.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt remediation edits instead of guessing when:

1. **Missing or unreadable target**: No Python file, directory, or route snippet is supplied, or the target path does not exist.
2. **Unparseable source syntax**: One or more target modules fail Python AST parsing; report the exact file and line rather than skipping silently.
3. **Production debug or unsafe deserialization**: `debug=True` on a production runner or untrusted `pickle.loads` / unsafe `yaml.load` is detected and safe replacement semantics require architectural input.
4. **Timeout budget uncertainty**: Choosing an outbound timeout value depends on unknown downstream SLA or retry-amplification budgets; never invent arbitrary production SLAs silently.
5. **Multi-file audit drift**: During large service audits or after context compaction, stop before proposing further patches until findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/python-api-standards.md` manually against the supplied Python modules, print `python scripts/audit_python_api.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large backend monorepo:** Audit one package or router module per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <relpath>:<line> | FIX: <minimal remediation>`
- **Post-compaction re-anchoring:** After compaction or interrupted multi-file review, re-anchor via `read_target` on the active target modules and saved verifier JSON output, and re-run `verify_state` before proposing further changes.

## Output Contract

```markdown
## Python API Reliability Audit - <target>

### Verdict & Summary
- Verdict: `PASS` | `NEEDS-FIX` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n> | parse_errors=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Immediate blockers (`CRITICAL`)**: outbound timeouts, swallowed/bare exceptions, blocking async I/O, unsafe deserialization, debug runners.
2. **Hardening (`MODERATE`)**: mutable default arguments and unvalidated raw request payloads.
3. **Verification**: re-run `python scripts/audit_python_api.py <target-path> --format json` and targeted API tests.

### Escalations & Gaps
- Any `[ESCALATE]` items, unknown downstream timeout SLAs, or uninspected wrapper modules.
```

## Gotchas

- `timeout=None` satisfies a naive keyword-presence check but leaves sockets blocked indefinitely; always verify the value is bounded.
- Nested synchronous `def` helpers inside an `async def` route may be intended for threadpool execution (`anyio.to_thread.run_sync`); check execution context before flagging.
- `yaml.safe_load` and `yaml.load(..., Loader=yaml.SafeLoader)` are safe; flag only unguarded `yaml.load` / `yaml.load_all` calls.
- Mutable defaults on internal helpers still leak state across concurrent requests in long-lived API workers; default to `None` and allocate inside the body.
