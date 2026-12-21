# CI Flakiness Taxonomy & Triage Reference

## Table of Contents

- [Flake Signature Classes](#flake-signature-classes)
- [Severity Rubric](#severity-rubric)
- [Flake vs Regression Decision Tree](#flake-vs-regression-decision-tree)
- [Minimal Reproduction Recipes](#minimal-reproduction-recipes)
- [Quarantine vs Fix Rules](#quarantine-vs-fix-rules)
- [Remediation Patterns](#remediation-patterns)

## Flake Signature Classes

| Class | Typical Signatures | Common Root Cause | Primary Fix |
| :--- | :--- | :--- | :--- |
| Timing / Race | `TimeoutError`, `ETIMEDOUT`, `deadlock detected`, intermittent assertion mismatch | Fixed sleeps, unawaited async work, missing readiness probe | Replace sleeps with bounded polling on explicit state/event |
| Port / Filesystem Collision | `EADDRINUSE`, `ConnectionRefusedError`, hardcoded `localhost:3000` or `127.0.0.1:8000`, shared `/tmp/` file paths | Parallel workers binding identical ports or writing identical temp filenames | Bind ephemeral port `0` and allocate per-test unique temp directories |
| Clock / Timezone | `datetime.now()`, `Date.now()`, midnight or DST boundary failures | Wall-clock comparisons assuming local timezone or steady execution speed | Inject or freeze clock in UTC inside tests |
| Unseeded Randomness | `random.`, `Math.random()`, property test failures that vanish on rerun | Unseeded RNG, random fixtures, unordered sets/dict iteration | Seed RNG per test and log the seed on failure |
| External Network | `Rate limit exceeded`, `429 Too Many Requests`, DNS/TLS resets, upstream timeouts | Live HTTP calls against third-party APIs or registries during tests | Stub/record network boundaries and cache immutable fixtures |
| Order Dependence | Passes alone, fails in full suite or shuffled order | Leaked global singletons, module caches, unrolled DB transactions, leftover files | Isolate state per test and reset fixtures in teardown |
| CI Masking | `continue-on-error: true`, blanket job retries with no tracking | Workarounds hiding red builds instead of fixing nondeterminism | Remove masking; fix root cause or apply bounded test-level quarantine |

## Severity Rubric

- **CRITICAL**: Actively masks failures (`CI_CONTINUE_ON_ERROR`), causes severe concurrency/state corruption (`FLAKY_LOG_DEADLOCK`), collides on hardcoded ports during runs (`FLAKY_LOG_PORT_IN_USE`), or hits hard external rate limits (`FLAKY_LOG_RATE_LIMIT`). Blocks clean CI trust.
- **MODERATE**: Latent nondeterminism or transient failure signature (`FLAKY_LOG_TIMEOUT`, `FLAKY_LOG_CONNECTION_REFUSED`, `HARDCODED_TEST_PORT`, `SHARED_TMP_PATH`, `WALL_CLOCK_COMPARISON`, `UNSEEDED_RANDOMNESS`).
- **MINOR**: Hygiene or observability gaps such as missing failure seed logging, unpinned runner image tags, or missing repeat-run artifact uploads.

## Flake vs Regression Decision Tree

1. **Does the failure reproduce 3/3 times on the exact same commit, clean workspace, and fixed seed?**
   - Yes -> Classify as `REGRESSION` (deterministic bug or broken test/contract). Do not quarantine or retry-mask.
   - No -> Continue to step 2.
2. **Does the failure pass when isolated (single test, single worker) but fail in full or parallel suite?**
   - Yes -> Likely `port/filesystem collision` or `order dependence`.
3. **Does the failure correlate with UTC midnight, runner timezone, or slow CPU load?**
   - Yes -> Likely `clock/timezone` or `timing/race`.
4. **Does the log contain `429 Too Many Requests`, `Rate limit exceeded`, `ETIMEDOUT`, or `ConnectionRefusedError`?**
   - Yes -> Likely `external network` or service startup race.
5. **Is there insufficient evidence (single log snippet, no retry history, no commit/seed info)?**
   - Yes -> Emit `[ESCALATE]` and request rerun evidence before choosing quarantine.

## Minimal Reproduction Recipes

- **Python repeated isolation:** `pytest <test-file>::<test-name> --count=20 -x` (or shell loop running `pytest` N times until first failure).
- **Python order dependence:** run suite with reversed or randomized order and fixed seed, printing the seed so failures replay identically.
- **Node/JS timing & concurrency:** run the single spec repeatedly with `--workers=1` then `--workers=4` to differentiate logic flake from parallel collision.
- **Port & temp-dir stress:** launch 2+ workers concurrently while verifying each worker allocates a unique ephemeral port and temp directory.
- **Clock boundary check:** pin test execution to `23:59:59Z`, leap-day, and DST transitions.

## Quarantine vs Fix Rules

**Fix immediately (do not quarantine)** when:
- A test binds a hardcoded port, writes to a shared `/tmp/` path, omits an RNG seed, or compares raw wall-clock timestamps.
- A CI YAML step uses `continue-on-error: true` to hide test failures.

**Bounded quarantine (last resort)** is allowed only when all 4 conditions hold:
1. **Evidence:** Verified nondeterministic failure rate on the same commit (not a deterministic regression).
2. **Owner & ticket:** Named owner and linked remediation issue.
3. **Expiry date:** Concrete removal/review deadline (typically 7-14 days).
4. **Visibility:** Test still executes in a non-blocking lane reporting failure rate; never deleted or silently skipped.

## Remediation Patterns

- **Ports:** Bind `("127.0.0.1", 0)` or `listen(0)` and read the assigned port from the socket/server handle.
- **Temp files:** Use `tempfile.TemporaryDirectory()` / `tmp_path` (Python) or `fs.mkdtemp()` (Node) with cleanup in teardown.
- **Clocks:** Pass an injectable clock interface or use a deterministic clock-freezing helper pinned to UTC.
- **Randomness:** Instantiate a local seeded RNG (`random.Random(seed)`) and print `seed` on assertion failure.
- **Readiness:** Poll an explicit health endpoint or event promise with a bounded timeout instead of sleeping a fixed duration.
