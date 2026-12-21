# Observability and Logging Specification

Reference taxonomy, structured logging contract, redaction checklist, and health-probe rules for `observability-logging-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Structured JSON Logging Contract](#structured-json-logging-contract)
- [Secret and Auth-Header Redaction](#secret-and-auth-header-redaction)
- [Exception and Stack-Trace Capture](#exception-and-stack-trace-capture)
- [Health and Readiness Probes](#health-and-readiness-probes)
- [Correlation and Request-ID Propagation](#correlation-and-request-id-propagation)
- [Remediation Workflow](#remediation-workflow)

## Severity Taxonomy

| Severity | Verifier Code | Rule Summary | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `SECRET_LOGGED` | Log, `print()`, or `console.*` statement references unredacted secret/auth fields (`authorization`, `cookie`, `api_key`, `password`, `token`, `x-api-key`, `set-cookie`). | Block release; redact or drop fields and evaluate credential rotation if logs reached sinks. |
| `MODERATE` | `BARE_EXCEPTION_LOG` | `except` or `catch` handler logs only a generic message without exception object, stack trace, or `exc_info=True`. | Attach structured exception context or stack trace without leaking secrets. |
| `MODERATE` | `UNSTRUCTURED_STDOUT_LOG` | Service handler uses raw `print()` (Python) or `console.log()` (JS/TS) instead of a structured logger. | Replace with structured JSON logger using explicit severity levels. |
| `MODERATE` | `MISSING_HEALTH_PROBE` | Service directory defines no `/health`, `/healthz`, or `/readyz` probe route. | Add liveness and readiness probe routes with clear dependency checks. |
| `MINOR` | `MISSING_CORRELATION_ID` | Service directory lacks correlation or request-ID propagation (`X-Request-ID`, `X-Correlation-ID`, `traceparent`, `request_id`). | Add middleware to extract/generate request IDs and attach them to every log line. |

## Structured JSON Logging Contract

Emit single-line JSON log records to standard output or standard error with consistent field names across Python, JavaScript, and TypeScript services:

- `timestamp`: ISO-8601 UTC timestamp.
- `level`: lowercase severity (`debug`, `info`, `warn`, `error`).
- `service`: logical service identifier.
- `event`: concise, stable machine-readable event name.
- `request_id` / `trace_id`: correlation identifier propagated from inbound headers.
- `duration_ms`: numeric latency for completed operations (where applicable).
- `error_type` / `stack`: structured exception fields for failure events.

Avoid interpolating user-controlled strings into unstructured message templates where they break parsing or hide field boundaries.

## Secret and Auth-Header Redaction

Treat the following fields as sensitive and forbidden in raw log output:

- Credentials: `password`, `passwd`, `secret`, `api_key`, `apikey`, `token`, `access_token`, `refresh_token`.
- Auth headers: `authorization`, `cookie`, `set-cookie`, `x-api-key`, `proxy-authorization`.
- Full request/response header dictionaries or raw session objects serialized wholesale.

Safe logging alternatives:

- Allowlist specific non-sensitive fields (for example `method`, `path`, `status_code`, `user_id`, `content_length`) instead of logging full request objects.
- Replace sensitive values centrally inside a logger redaction filter with `[REDACTED]`, or emit only safe metadata such as presence booleans or lengths.
- If sensitive tokens or headers were emitted to production log sinks, emit `[ESCALATE]`, purge affected log streams according to incident policy, and rotate impacted credentials.

## Exception and Stack-Trace Capture

- **Python**: prefer `logger.exception("event_name", extra={...})` inside `except` blocks, or pass `exc_info=True` to `logger.error(...)` / `logger.warning(...)`.
- **JavaScript / TypeScript**: pass the caught error object (`logger.error({ err, requestId }, "event_name")`) so the structured serializer captures error name, message, and stack trace.
- Log the error once at the handling boundary instead of duplicating identical stack traces across every call frame.
- Avoid swallowing exceptions silently or replacing them with bare generic text that erases exception type and traceback context.

## Health and Readiness Probes

Separate process liveness from dependency readiness:

- **Liveness (`/healthz` or `/health`)**: fast, zero-external-dependency check confirming the process event loop or server is alive and responding.
- **Readiness (`/readyz`)**: verifies critical downstream dependencies required to serve traffic (database pool ping, cache connectivity, required queue reachability) using short timeouts.
- Return `200` when healthy/ready and `503` with minimal non-sensitive status metadata when degraded; never expose stack traces, connection strings, or secret config in probe responses.

## Correlation and Request-ID Propagation

- Check inbound headers in middleware (`X-Request-ID`, `X-Correlation-ID`, or W3C `traceparent`).
- Validate format and length; generate a fresh UUID/random ID when absent or malformed.
- Bind the ID into request-scoped logging context (Python `contextvars`, Node `AsyncLocalStorage`, or framework request logger).
- Echo `X-Request-ID` on HTTP responses and forward correlation headers on outbound service-to-service calls.

## Remediation Workflow

1. Run `python scripts/audit_observability_logging.py <target-path> --dry-run --format json`.
2. Remediate every `CRITICAL` `SECRET_LOGGED` finding first and escalate live exposure for rotation.
3. Replace raw `print()` / `console.log()` calls and add exception context in `except` / `catch` blocks.
4. Confirm `/healthz` and `/readyz` probe routes and request-ID middleware are wired across the service.
5. Re-run `python scripts/audit_observability_logging.py <target-path> --format json` and confirm exit code `0` with zero `CRITICAL` items.
