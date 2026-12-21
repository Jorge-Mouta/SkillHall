# Test Quality Antipatterns

Reference taxonomy, thresholds, and remediation patterns for `test-suite-auditor`. Designed to catch green-but-hollow tests across Python (`pytest`, `unittest`) and JavaScript/TypeScript (`jest`, `vitest`).

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Assertion-Free Tests](#assertion-free-tests)
- [Tautological Assertions](#tautological-assertions)
- [Swallowed Exceptions](#swallowed-exceptions)
- [Mock-to-Assert Ratio Thresholds](#mock-to-assert-ratio-thresholds)
- [Flakiness Triggers](#flakiness-triggers)
- [Skipped and Disabled Tests](#skipped-and-disabled-tests)
- [Integration vs. Mock Balance](#integration-vs-mock-balance)

## Severity Taxonomy

| Severity | Definition | Default Handling |
| :--- | :--- | :--- |
| `CRITICAL` | Testing illusion where a broken implementation still passes green (`ASSERTION_FREE_TEST`, `TAUTOLOGICAL_ASSERTION`, `SWALLOWED_EXCEPTION`). | Verdict `HOLLOW`; exit code `1` without `--dry-run`. |
| `MODERATE` | Reliability or signal risk that hides regressions or causes nondeterministic failures (`SLEEP_FLAKINESS`, `SKIPPED_TEST`, `EXCESSIVE_MOCK_RATIO`). | Verdict `FRAGILE` when `critical=0`; exit code `0`. |

## Assertion-Free Tests

A test function that executes production code without asserting outputs, side effects, state transitions, or raised exceptions can only fail on an unhandled crash.

**Common illusions:**
- Calling `result = compute_total(items)` and returning without asserting `result`.
- Rendering a component or running a CLI command with no `expect(...)` / `assert`.
- Wrapping a call in `with pytest.raises(...)` is **valid**; omit from assertion-free flags.

**Remediation:** Assert the exact contract outcome (return value, HTTP status, persisted row, or expected error message/type).

## Tautological Assertions

Assertions that always evaluate to true regardless of production behavior give zero regression protection.

| Language | Tautological Examples | Fix |
| :--- | :--- | :--- |
| Python | `assert True`, `assert 1 == 1`, `assert x == x`, `assert x is x`, `assert not False`, `self.assertTrue(True)`, `self.assertEqual(a, a)` | Compare the actual output of the system under test against an independently computed expected value. |
| JS / TS | `expect(true).toBe(true)`, `expect(false).toBe(false)`, `expect(true).toBeTruthy()`, `expect(1).toEqual(1)`, `expect(x).toBe(x)`, `assert.ok(true)` | Assert on the real returned object, DOM node, or thrown error instead of literals or self-equality. |

## Swallowed Exceptions

Catching exceptions inside a test body without re-raising or asserting turns runtime crashes into silent green passes.

- **Python:** `try: run() except Exception: pass` or `except ValueError: return` with no `assert`/`raise`/`pytest.fail`.
- **JS / TS:** `try { await run(); } catch (err) {}` or comment-only `catch {}`.

**Remediation:** Replace with `pytest.raises(ExpectedError)` / `self.assertRaises(...)` in Python or `await expect(run()).rejects.toThrow(...)` in JS/TS.

## Mock-to-Assert Ratio Thresholds

- **Formula:** `mock_ratio = mock_count / max(1, assert_count)` per test file.
- **Default ceiling:** `3.0` (configurable via `--max-mock-ratio`).
- **Interpretation:**
  - `0.0 – 1.0`: healthy balance; mocks stay sparse relative to observable checks.
  - `1.1 – 3.0`: acceptable for heavily orchestrated unit tests; review whether collaborators should be real fakes or in-memory stubs.
  - `> 3.0`: `MODERATE` (`EXCESSIVE_MOCK_RATIO`). The test setup likely specifies more fake wiring than behavioral verification.

## Flakiness Triggers

- **Wall-clock sleeps (`SLEEP_FLAKINESS`):** `time.sleep(...)`, `asyncio.sleep(...)`, `setTimeout(...)`, and `setInterval(...)` create timing races on loaded CI machines and slow down feedback loops. Replace with fake timers (`vi.useFakeTimers()` / `jest.useFakeTimers()`), event synchronization, or deterministic retry polling with explicit timeouts.
- **Unseeded randomness:** Calling random generators without a fixed seed produces non-reproducible failures. Seed explicitly or pass deterministic inputs.
- **Test order dependence:** Tests mutating shared module globals, env state, or disk paths without cleanup fail when run in parallel or shuffled order. Use isolated temp fixtures (`tmp_path`).
- **External network/clock coupling:** Pin wall-clock timestamps and stub external HTTP boundaries cleanly.

## Skipped and Disabled Tests

- **Python:** `@pytest.mark.skip`, `@pytest.mark.skipif`, `@unittest.skip`, `@unittest.skipIf`, `@unittest.skipUnless`, `pytest.skip(...)`, `self.skipTest(...)`.
- **JS / TS:** `test.skip(...)`, `it.skip(...)`, `describe.skip(...)`, `xit(...)`, `xtest(...)`.
- **Policy:** Every skip must cite a concrete reason (OS/runtime constraint or active ticket ID). Unexplained skips hiding failing assertions should be escalated rather than left dormant.

## Integration vs. Mock Balance

1. **Unit tests:** Keep pure logic free of mocks; assert input-to-output transformations directly.
2. **Boundary tests:** Prefer lightweight in-memory fakes (temp directory, in-memory SQLite, local stub server) over mocking internal private functions.
3. **Contract tests:** Keep at least one unmocked integration path across critical serialization, persistence, and error-handling boundaries so mock assumptions cannot drift from real dependencies.
