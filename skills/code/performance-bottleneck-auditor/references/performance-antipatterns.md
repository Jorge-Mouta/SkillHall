# Performance Antipatterns Reference

Static detection patterns, severity taxonomy, and remediation guidance for `performance-bottleneck-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [N+1 Query and API Loop Detection](#n1-query-and-api-loop-detection)
- [Async Event-Loop Blocking Traps](#async-event-loop-blocking-traps)
- [Unbounded Query and Memory Reads](#unbounded-query-and-memory-reads)
- [Hot-Loop Complexity and Allocations](#hot-loop-complexity-and-allocations)
- [Caching and Pagination Budgets](#caching-and-pagination-budgets)

## Severity Taxonomy

| Severity | Finding Codes | Impact Class | Gate |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `N_PLUS_ONE_IN_LOOP`, `BLOCKING_IO_IN_ASYNC` | Multiplicative latency amplification (`O(N)` round trips) or full event-loop stalls affecting concurrent requests. | Block production sign-off (`exit 1` in strict mode). |
| `MODERATE` | `UNBOUNDED_SELECT_STAR`, `RE_COMPILE_IN_LOOP`, `DEEP_COPY_IN_LOOP` | Unbounded memory/bandwidth growth or repeated expensive object construction on every iteration. | Fix before scaling or document explicit bound. |
| `MINOR` | `STRING_CONCAT_IN_LOOP`, `O_N2_MEMBERSHIP_SCAN` | Quadratic CPU or allocation overhead that degrades nonlinearly as batch sizes grow. | Remediate in hot paths and batch jobs. |

## N+1 Query and API Loop Detection

Calling databases, caches, or HTTP APIs inside `for`, `while`, `.forEach`, or `.map` turns one request into `N + 1` sequential network round trips.

- **Common signatures:** `cursor.execute(...)`, `db.query(...)`, `model.findOne(...)`, `fetch(...)`, `axios.get(...)`, `requests.get(...)`, `urlopen(...)`.
- **Preferred fixes:**
  - **SQL / ORM:** Fetch related rows in one batched query (`WHERE id IN (...)`), JOIN, or explicit eager-loading helper.
  - **HTTP / RPC:** Use batch endpoints when supported; otherwise bound concurrency explicitly and deduplicate repeated keys before dispatching.
- **False-positive check:** Small constant retry loops or pagination loops advancing a cursor are intentional; verify loop bounds via `read_target`.

## Async Event-Loop Blocking Traps

Single-threaded async runtimes (`asyncio`, Node.js event loop) stall every concurrent coroutine or request whenever synchronous blocking work runs on the event-loop thread.

- **Flagged Python calls inside `async def`:** `time.sleep(...)`, `requests.*(...)`, `urlopen(...)`, `urllib.request.urlopen(...)`.
- **Flagged JS/TS calls inside `async function` / async arrows:** `fs.readFileSync(...)`, `readFileSync(...)`, `execSync(...)`, `spawnSync(...)`.
- **Preferred fixes:**
  - Replace `time.sleep` with non-blocking async timers.
  - Replace synchronous HTTP clients with async equivalents or offload unavoidable sync calls to a bounded thread executor.
  - Replace synchronous filesystem/process APIs in request handlers with promise-based async APIs.

## Unbounded Query and Memory Reads

- **Pattern:** `SELECT * FROM <table>` with no `LIMIT` (or missing cursor/offset pagination).
- **Risks:** Memory exhaustion on large tables, unnecessary serialization of wide unused columns, and slow full-result transfers.
- **Preferred fixes:**
  - Enumerate only required columns instead of `*`.
  - Enforce an explicit `LIMIT` ceiling (plus deterministic `ORDER BY` for cursor pagination).
  - Stream large exports in bounded chunks rather than materializing entire tables into memory.

## Hot-Loop Complexity and Allocations

- **Repeated regex compilation (`RE_COMPILE_IN_LOOP`):** Hoist `re.compile(...)` (Python) and `new RegExp(...)` (JS/TS) to module or function scope outside the loop.
- **Repeated deep copies (`DEEP_COPY_IN_LOOP`):** Avoid `copy.deepcopy(...)` per iteration; construct minimal fresh dicts/objects or pass immutable snapshots.
- **Quadratic string concatenation (`STRING_CONCAT_IN_LOOP`):** Repeated `out += chunk` in Python/JS loops allocates intermediate strings; accumulate parts in a list/array and join once after the loop.
- **Nested membership scans (`O_N2_MEMBERSHIP_SCAN`):** Checking `x in my_list` inside a loop yields `O(N * M)` scans; convert the lookup collection to a `set` or `dict` once before entering the loop.

## Caching and Pagination Budgets

| Workload | Baseline Guardrail | Notes |
| :--- | :--- | :--- |
| Public list / search API | Explicit `LIMIT` <= `100` rows per page | Enforce server-side max; never trust unbounded client limits. |
| Internal batch / ETL job | Chunk size `500`–`5000` rows | Stream or paginate by primary key / timestamp cursor. |
| Loop-invariant regex / lookup table | Compile / index once per process or call | Re-use compiled patterns and `set`/`Map` indexes. |
| Static analysis vs. profiling | Structural complexity only | Confirm real latency impact with benchmarks or traces before invasive rewrites. |
