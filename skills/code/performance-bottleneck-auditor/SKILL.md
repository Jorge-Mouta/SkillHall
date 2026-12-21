---
name: performance-bottleneck-auditor
description: Statically audit Python, JavaScript, and TypeScript application code for high-impact performance bottlenecks before production, including N+1 database or API queries inside loops, unbounded SELECT * or missing pagination limits, synchronous blocking I/O inside async functions, repeated regex compilation or deep copies in hot loops, and O(n^2) nested membership scans or loop string concatenation. Use when reviewing backend services, API handlers, or batch scripts for latency and scaling regressions before deployment. Do not use for auditing SQL migration DDL locks or rollback scripts, reviewing OWASP or auth security flaws, profiling live OS kernel flamegraphs, or optimizing CSS layout paint frames.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "performance,n-plus-one,async,queries,complexity,bottlenecks"
  status: "VERIFIED"
---

# performance-bottleneck-auditor

Statically audit Python, JavaScript, and TypeScript application code for high-impact scaling and latency bottlenecks before production deployment. Produce a deterministic static inventory first, rank N+1 queries, async event-loop blockers, unbounded reads, and hot-loop waste by severity, and recommend minimal targeted fixes.

## Inputs Expected

- Target repository path, subdirectory, or source file (`<target-path>`) containing `.py`, `.js`, `.ts`, `.jsx`, or `.tsx` code.
- Optional expected data scale, endpoint SLA, or pagination limits to prioritize findings by real traffic impact.
- Optional code snippets when local verifier execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: enumerate application source files while skipping dependencies, build artifacts, and caches.
- `read_target`: inspect flagged handlers, loops, SQL literals, and surrounding caller context to eliminate false positives.
- `run_verifier`: execute `scripts/audit_performance_patterns.py` in `--dry-run` or strict mode to collect deterministic AST and structural findings.
- `search_corpus`: locate callers, ORM query helpers, or pagination constants referenced by flagged paths.
- `propose_diff`: emit minimal batching, async non-blocking, LIMIT/pagination, hoisting, or set-lookup fixes without speculative rewrites.
- `verify_state`: confirm raw verifier JSON output, severity counts, and targeted fixes on disk before sign-off.
- `emit_report`: output a prioritized performance verdict (`PASS`, `NEEDS-OPTIMIZATION`, `BLOCKED`) with actionable remediations.

## Execution Protocol

1. Load `references/performance-antipatterns.md` for N+1 query detection, async event-loop blocking traps, unbounded query budgets, loop complexity patterns, and caching/pagination thresholds.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_performance_patterns.py <target-path> --dry-run --format json`
   - Use `--format text` when a compact terminal summary is requested.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-release checks, re-run without `--dry-run`: `python scripts/audit_performance_patterns.py <target-path> --format json`.
3. Confirm `CRITICAL` runtime bottlenecks via `read_target`:
   - Verify whether DB or HTTP calls (`execute`, `query`, `findOne`, `fetch`, `requests.get`, `urlopen`) inside `for`/`while` loops are true N+1 round trips that should be batched or eager-loaded.
   - Verify whether synchronous blocking calls (`time.sleep`, `requests.*`, `fs.readFileSync`, `execSync`) inside `async def` or `async function` stall the event loop and need async clients or thread offloading.
4. Review `MODERATE` and `MINOR` efficiency patterns:
   - Flag unbounded `SELECT * FROM` queries lacking `LIMIT` or pagination caps.
   - Flag repeated `re.compile`, `new RegExp`, or `copy.deepcopy` calls inside hot loops that can be hoisted out or replaced with shallow structures.
   - Flag `+=` string concatenation and `O(n^2)` list membership scans inside loops where `join` or `set` lookup cuts asymptotic cost.
5. Check proposed fixes preserve behavior, pagination determinism, and error semantics before recommending changes.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt production sign-off instead of guessing when:

1. **Missing or ambiguous target**: No file path, directory, or code snippet is provided, or the target path does not exist.
2. **Unresolved N+1 or blocking I/O on hot path**: A confirmed `CRITICAL` N+1 query loop or synchronous blocking call inside an async request handler lacks a safe batching or non-blocking fix.
3. **Unbounded read without memory/data-volume bounds**: A query selects all columns without `LIMIT` or pagination on a table whose row count is unknown or potentially large.
4. **Static-only blind spot**: Dynamic query builders, ORM lazy relationships, or runtime flamegraph latency spikes cannot be proved statically; recommend targeted profiling instead of inventing metrics.
5. **Post-compaction or multi-file drift**: After session compaction or interrupted audits, stop before recommending refactors until flagged files and latest verifier output are re-read from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/performance-antipatterns.md` manually against the provided code, print `python scripts/audit_performance_patterns.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large repo:** Audit one service or module directory per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | FILE: <relpath>:<line> | FIX: <minimal fix>`
- **Post-compaction re-anchoring:** After compaction or interrupted review, re-anchor via `read_target` on the flagged source files and saved verifier JSON output on disk before issuing optimization diffs or verdicts.

## Output Contract

```markdown
## Performance Bottleneck Audit - <target>

### Verdict & Summary
- Verdict: `PASS` | `NEEDS-OPTIMIZATION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Event-loop & N+1 blockers**: batch looped I/O and replace blocking calls in async handlers.
2. **Query & allocation bounds**: add explicit column lists, `LIMIT`/pagination, and hoist loop-invariant objects.
3. **Hot-loop complexity**: convert list membership scans to sets and replace `+=` string loops with joins.

### Escalations & Gaps
- Any `[ESCALATE]` items, dynamic ORM blind spots, or unverified runtime volume assumptions.
```

## Gotchas

- Never invent latency numbers or benchmark speedups from static analysis alone; report structural complexity and round-trip count instead.
- A tiny fixed-size loop (such as 2-3 retries) can trigger an N+1 heuristic; read surrounding context before recommending batch rewrites.
- Moving a blocking HTTP client into a `def` helper called from `async def` still blocks the event loop unless offloaded to a worker thread or replaced with an async client.
- Replacing `SELECT *` with `LIMIT` alone still wastes network bandwidth if wide BLOB/JSON columns are unused; project only required columns.
