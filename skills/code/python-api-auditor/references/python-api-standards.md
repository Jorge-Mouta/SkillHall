# Python API Reliability Standards

Reference taxonomy and remediation guide for `python-api-auditor`. Covers FastAPI, Starlette, Flask, and Django REST backend handlers with deterministic AST-backed checks.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Outbound HTTP Timeouts](#outbound-http-timeouts)
- [Exception Handling Hygiene](#exception-handling-hygiene)
- [Event-Loop Safety in Async Routes](#event-loop-safety-in-async-routes)
- [Debug Mode and Unsafe Deserialization](#debug-mode-and-unsafe-deserialization)
- [Mutable Defaults and Request Validation](#mutable-defaults-and-request-validation)
- [Framework Remediation Patterns](#framework-remediation-patterns)

## Severity Taxonomy

| Severity | Code | Definition | Default Action |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `DEBUG_MODE_ENABLED` | `debug=True` in an app constructor/runner or top-level `DEBUG = True` setting. | Block release; disable debug mode outside explicit local development configuration. |
| `CRITICAL` | `BARE_EXCEPT` | Bare `except:` catches `SystemExit`, `KeyboardInterrupt`, and masks fatal bugs. | Replace with specific exception classes and structured error handling. |
| `CRITICAL` | `SWALLOWED_EXCEPTION` | `except Exception:` (or `BaseException`) whose body only executes `pass` or `...`. | Log/propagate with explicit failure semantics or narrow the caught exception type. |
| `CRITICAL` | `MISSING_HTTP_TIMEOUT` | Outbound `requests.*`, `httpx.*`, or `urlopen` call without bounded `timeout=`. | Add an explicit connect/read timeout matching downstream SLA budgets. |
| `CRITICAL` | `BLOCKING_IO_IN_ASYNC` | Synchronous `requests.*` or `time.sleep()` executed directly inside `async def`. | Switch to `httpx.AsyncClient` / `asyncio.sleep()`, or offload sync work to a threadpool. |
| `CRITICAL` | `UNSAFE_DESERIALIZATION` | `pickle.load`/`pickle.loads` or `yaml.load`/`yaml.load_all` without `SafeLoader`. | Replace with JSON, Pydantic validation, or `yaml.safe_load`. |
| `MODERATE` | `MUTABLE_DEFAULT_ARG` | Default parameter set to `[]`, `{}`, `set()`, `list()`, `dict()`, or `set()`. | Use `None` default and initialize a fresh container inside the function body. |
| `MODERATE` | `UNVALIDATED_REQUEST_JSON` | Raw `request.json()` payload consumed without schema validation at the boundary. | Validate with Pydantic, Marshmallow, or DRF Serializer before business logic. |
| `MODERATE` | `PARSE_ERROR` | Target Python file could not be parsed as valid Python 3 syntax. | Fix syntax or exclude non-Python templates before certifying reliability. |

Never downgrade an unbounded socket call or swallowed exception to `MINOR` without verified wrapper-level enforcement.

## Outbound HTTP Timeouts

Outbound calls without timeouts allow a stalled upstream dependency to exhaust worker threads, event-loop tasks, and connection pools across the entire service.

- **Do:** Pass a bounded numeric or tuple timeout (`timeout=5.0` or `timeout=(2.0, 10.0)`) on every `requests`, `httpx`, and `urlopen` call.
- **Do:** Centralize shared timeouts in a reusable `httpx.AsyncClient(timeout=...)` or `requests.Session` wrapper and verify callers do not override it with `timeout=None`.
- **Avoid:** Treating retry decorators as a substitute for timeouts; retries without per-attempt timeouts multiply hung workers.
- **Avoid:** Hardcoding arbitrary multi-minute timeouts on interactive request handlers without matching upstream SLA budgets.

## Exception Handling Hygiene

- **Bare `except:`:** Traps `KeyboardInterrupt`, `SystemExit`, and `CancelledError` (in Python 3.8+, `BaseException` subclasses). Never use bare `except:` in API handlers or background tasks.
- **Swallowed `except Exception: pass`:** Converts database outages, JSON decode errors, and upstream 500s into silent partial state or misleading `200 OK` responses.
- **Do:** Catch the narrowest expected exception (for example `httpx.TimeoutException`, `KeyError`, `ValueError`), attach structured context, and either fail closed with an appropriate HTTP status (`502`, `503`, `400`, `422`) or re-raise.
- **Best-effort cleanup exception:** When suppressing a specific benign error (for example `FileNotFoundError` during temp-file removal), catch only that exact exception and document why suppression is safe.

## Event-Loop Safety in Async Routes

In FastAPI, Starlette, and async Django views, every `async def` handler executes on a shared event loop. Blocking calls freeze all concurrent requests on that worker process.

- **Do:** Replace `time.sleep(n)` with `await asyncio.sleep(n)`.
- **Do:** Replace `requests.get(...)` with `async with httpx.AsyncClient(timeout=...) as client: await client.get(...)`.
- **Do:** When an SDK is strictly synchronous and unavoidable, run it in a worker thread (`await anyio.to_thread.run_sync(...)` or `await asyncio.to_thread(...)`), or declare a synchronous `def` endpoint in FastAPI so the framework dispatches it to its threadpool.
- **Avoid:** Ignoring blocking I/O inside helper coroutines called transitively from an `async def` route.

## Debug Mode and Unsafe Deserialization

- **Debug mode (`debug=True`):** Exposes interactive tracebacks, local variable dumps, arbitrary code execution consoles (for example Werkzeug debugger in Flask), and auto-reloaders unsuitable for multi-worker deployments.
- **Pickle (`pickle.load` / `pickle.loads`):** Executing untrusted pickled bytes grants arbitrary code execution. Migrate wire formats and caches to JSON, MessagePack, or schema-validated binary formats.
- **YAML (`yaml.load` / `yaml.load_all`):** Without `SafeLoader` (or `CSafeLoader`), YAML tags can instantiate arbitrary Python objects. Always prefer `yaml.safe_load` / `yaml.safe_load_all`.

## Mutable Defaults and Request Validation

- **Mutable default arguments:** Default values are evaluated once at function definition time. Lists, dicts, or sets used as defaults accumulate state across requests, causing cross-tenant data leaks and subtle race conditions.
  - Replace `def collect(items=[]):` with `def collect(items: list[str] | None = None): items = [] if items is None else items`.
- **Unvalidated request dicts:** Calling `request.json()` and indexing keys directly leads to unhandled `KeyError`/`TypeError` 500s, mass-assignment bugs, and missing bounds checks.
  - Wrap the parsed payload immediately in a typed schema (`OrderCreate.model_validate(raw)` in Pydantic v2, `schema.load(raw)` in Marshmallow, or a DRF serializer with `is_valid(raise_exception=True)`).

## Framework Remediation Patterns

- **FastAPI / Starlette:** Prefer Pydantic model parameters on route signatures over manual `await request.json()`. Reuse a lifespan-managed `httpx.AsyncClient` with explicit timeout settings.
- **Flask:** Keep `app.run(debug=False)` in entrypoints and run behind a production WSGI server. Validate JSON bodies with Pydantic or Marshmallow before mutating state.
- **Django REST Framework:** Use explicit `Serializer` classes for all write endpoints. Keep `DEBUG = False` in production settings modules and enforce outbound timeouts on all client integrations.
