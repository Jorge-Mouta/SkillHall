---
name: sql-query-optimizer
description: Statically audit .sql query files and embedded SQL strings in .py, .ts, and .js files for query performance and safety defects including SELECT * full-row fetches, raw string interpolation or concatenation (SQL injection risk), non-sargable WHERE predicates (LOWER/DATE/YEAR wrapped columns), leading-wildcard LIKE '%term' scans, missing LIMIT bounds on list queries, and accidental comma-separated cross joins. Use when reviewing SQL queries, ORM raw query strings, or backend data-access modules before production release. Do not use for auditing DDL ALTER TABLE or DROP TABLE database migrations, checking analytical KPI numerator and denominator definitions, reviewing JSON Schema drift, or configuring Postgres OS memory settings.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "sql,query,optimization,performance,sargable,safety"
  status: "VERIFIED"
---

# sql-query-optimizer

Statically audit SQL query files and embedded SQL strings in Python, TypeScript, and JavaScript to eliminate injection-prone string interpolation, accidental Cartesian joins, index-defeating predicates, and unbounded reads. Run the offline Python 3.10+ stdlib verifier first to get deterministic, line-referenced findings.

## Inputs Expected

- Target `.sql`, `.py`, `.ts`, or `.js` file path or directory (`<target>`).
- Optional `--ignore <csv>` list of extra directory names to skip alongside defaults.
- Optional query snippets, table indexes, or `EXPLAIN` output when local verifier execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: enumerate `.sql`, `.py`, `.ts`, and `.js` source files inside the target scope without mutating files.
- `read_target`: inspect raw SQL statements and embedded query literals read-only.
- `run_verifier`: execute `scripts/audit_sql_queries.py` in `--dry-run` or strict mode to collect deterministic findings.
- `verify_state`: confirm exact file paths, line numbers, raw verifier JSON output, and surrounding query context before proposing rewrites.
- `propose_diff`: emit minimal parameterized query rewrites, explicit column lists, sargable range predicates, and explicit `JOIN ... ON` or `LIMIT` clauses.
- `emit_report`: output a prioritized query audit verdict (`CLEAN`, `NEEDS-OPTIMIZATION`, `BLOCKED`) with safe rewrite recommendations.

## Execution Protocol

1. Load `references/sql-optimization-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, sargable rewrite patterns, parameterization templates, and cross-join remediation rules.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_sql_queries.py <target> --dry-run --format json`
   - Pass `--ignore <csv>` when excluding generated or vendored directories.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-merge review, re-run without `--dry-run`: `python scripts/audit_sql_queries.py <target> --format json`.
3. Triage `CRITICAL` safety and scale blockers first via `verify_state`:
   - `SQL_STRING_INTERPOLATION`: replace f-strings, template literals, `+` concatenation, `%` formatting, and `.format()` with parameterized bind placeholders (`?`, `$1`, `%s` passed as a separate argument tuple).
   - `ACCIDENTAL_CROSS_JOIN`: replace comma-separated `FROM a, b` without a join equality predicate with explicit `INNER JOIN ... ON` conditions.
4. Review `MODERATE` performance smells:
   - `SELECT_STAR`: replace `SELECT *` with explicit required column names.
   - `NON_SARGABLE_WHERE`: unwrap functions (`LOWER()`, `UPPER()`, `DATE()`, `YEAR()`, `CAST()`) from indexed columns—prefer half-open date ranges or functional/expression indexes.
   - `LEADING_WILDCARD_LIKE`: avoid `LIKE '%term'` on large tables; recommend prefix matches, full-text search, or trigram indexes where substring search is genuinely required.
5. Review `MINOR` hygiene findings:
   - `MISSING_LIMIT`: add `LIMIT`, `FETCH FIRST`, or `TOP` (or keyset pagination) on unbounded list queries.
6. Confirm rewrites preserve result semantics via `propose_diff` and re-run `audit_sql_queries.py` after changes are applied.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt automatic rewrites instead of guessing when:

1. **Missing or unsupported target**: No file path, directory, or SQL snippet is supplied, or the target path does not exist or contains only unsupported file types.
2. **Unverified schema or index assumptions**: Never claim a specific composite or expression index exists without schema evidence; mark index suggestions as unverified until confirmed.
3. **Out-of-scope database work**: Refuse to treat DDL migration locking (`ALTER TABLE`/`DROP TABLE`), KPI formula definitions, JSON Schema drift, or OS/Postgres memory tuning as SQL query lint findings.
4. **Live production execution risk**: Never run audited queries directly against a production database to test timing without explicit human approval and a read-only replica.
5. **Context loss during multi-file audit**: After compaction or lost session state, stop before proposing further SQL rewrites until verifier JSON output and affected line numbers are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/sql-optimization-rules.md` manually to supplied SQL snippets, print `python scripts/audit_sql_queries.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large repository or small context window:** Audit one directory or service module per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <file>:<line> | FIX: <minimal rewrite>`
- **Post-compaction re-anchoring:** After compaction during a multi-file audit, re-anchor via `read_target` on the active target files and re-run `verify_state` on the latest verifier JSON output before finalizing verdicts or proposing rewrites.

## Output Contract

```markdown
## SQL Query Audit - <target>

### Verdict & Summary
- Verdict: `CLEAN` | `NEEDS-OPTIMIZATION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | statements=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Rewrite |
| :--- | :--- | :--- | :--- | :--- |

### Prioritized Rewrite Plan
1. **Security & Cartesian blockers (`CRITICAL`)**: parameterize interpolated SQL and fix accidental cross joins.
2. **Index & payload tuning (`MODERATE`)**: list explicit columns, make `WHERE` predicates sargable, and address leading wildcards.
3. **Result bounds (`MINOR`)**: add `LIMIT`/`FETCH FIRST`/`TOP` or cursor pagination to list queries.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified index/schema assumptions, or dynamic query builders requiring manual review.
```

## Gotchas

- Parameterized calls like `cursor.execute("SELECT id FROM users WHERE email = %s", (email,))` are safe—only `%` *string formatting* on the query itself is flagged as interpolation.
- `SELECT COUNT(*) FROM orders` is an aggregate, not a `SELECT *` full-row fetch; never rewrite `COUNT(*)` blindly.
- `WHERE created_at >= '2026-01-01' AND created_at < '2027-01-01'` uses an index; `WHERE YEAR(created_at) = 2026` forces a scan unless a matching expression index exists.
- Static regex/AST analysis cannot inspect runtime query-builder chains or actual table row counts; verify high-traffic rewrites with `EXPLAIN` on a non-production dataset.
