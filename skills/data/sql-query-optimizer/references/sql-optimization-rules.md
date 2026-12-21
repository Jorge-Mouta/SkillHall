# SQL Query Optimization Rules

Reference taxonomy, detection patterns, and safe rewrite guides for `sql-query-optimizer`. Rules focus strictly on query-level safety and performance in `.sql`, `.py`, `.ts`, and `.js` sources.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [SQL Injection & String Interpolation](#sql-injection--string-interpolation)
- [Accidental Cross Joins](#accidental-cross-joins)
- [SELECT * Full-Row Fetches](#select--full-row-fetches)
- [Non-Sargable WHERE Predicates](#non-sargable-where-predicates)
- [Leading-Wildcard LIKE Scans](#leading-wildcard-like-scans)
- [Missing LIMIT Bounds](#missing-limit-bounds)
- [Safe Rewrite Checklist](#safe-rewrite-checklist)

## Severity Taxonomy

| Severity | Finding Code | Risk Summary | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `SQL_STRING_INTERPOLATION` | Raw variable interpolation or concatenation inside SQL enables SQL injection and defeats plan caching. | Block `CLEAN` verdict; exit code `1` outside `--dry-run`. |
| `CRITICAL` | `ACCIDENTAL_CROSS_JOIN` | Comma-separated tables in `FROM` without a column-to-column join predicate produce `M × N` Cartesian explosion. | Block `CLEAN` verdict; rewrite to explicit `JOIN ... ON`. |
| `MODERATE` | `SELECT_STAR` | Fetches unnecessary columns, increases I/O/network cost, and breaks index-only scans. | Replace `*` with explicit required column names. |
| `MODERATE` | `NON_SARGABLE_WHERE` | Function-wrapped columns inside `WHERE` prevent standard B-tree index seeks. | Rewrite as range comparison or add matching expression index. |
| `MODERATE` | `LEADING_WILDCARD_LIKE` | `LIKE '%term'` prevents prefix B-tree lookups and triggers full scans. | Switch to prefix search, full-text index, or trigram index. |
| `MINOR` | `MISSING_LIMIT` | Unbounded `SELECT` queries risk excessive memory/latency as tables grow. | Add `LIMIT`, `FETCH FIRST`, `TOP`, or keyset pagination. |

## SQL Injection & String Interpolation

**Bad patterns (flagged `CRITICAL`):**
- Python f-string: `f"SELECT id FROM users WHERE email = '{email}'"`
- Python concatenation: `"SELECT id FROM users WHERE id = " + user_id`
- Python `%` formatting: `"SELECT id FROM users WHERE email = '%s'" % email`
- Python `.format()`: `"SELECT id FROM users WHERE email = '{}'".format(email)`
- JS/TS template literal: `` `SELECT id FROM users WHERE email = '${email}'` ``
- JS/TS concatenation: `"SELECT id FROM users WHERE id = " + userId`

**Safe parameterized rewrites:**
- Python DB-API / psycopg: `cursor.execute("SELECT id FROM users WHERE email = %s", (email,))`
- Python sqlite3: `cursor.execute("SELECT id FROM users WHERE email = ?", (email,))`
- Node `pg`: `client.query("SELECT id FROM users WHERE email = $1", [email])`

When dynamic identifiers (column names, sort directions, table names) cannot use bind parameters, map them through a strict hardcoded allowlist before interpolating.

## Accidental Cross Joins

**Bad pattern (flagged `CRITICAL`):**
```sql
SELECT u.id, o.total
FROM users u, orders o
WHERE o.status = 'paid'
LIMIT 50;
```
No predicate links `u` and `o`, multiplying every user by every paid order.

**Safe rewrite:**
```sql
SELECT u.id, o.total
FROM users u
INNER JOIN orders o ON o.user_id = u.id
WHERE o.status = 'paid'
LIMIT 50;
```

## SELECT * Full-Row Fetches

**Bad pattern (flagged `MODERATE`):**
```sql
SELECT * FROM orders WHERE customer_id = 42 LIMIT 20;
```

**Safe rewrite:**
```sql
SELECT id, status, total_cents, created_at
FROM orders
WHERE customer_id = 42
LIMIT 20;
```
Note: `COUNT(*)` is an aggregate function, not a wildcard row fetch, and is excluded by `scripts/audit_sql_queries.py`.

## Non-Sargable WHERE Predicates

Wrapping a column in a function hides its sort order from B-tree indexes:

| Anti-pattern | Sargable Rewrite |
| :--- | :--- |
| `WHERE YEAR(created_at) = 2026` | `WHERE created_at >= '2026-01-01' AND created_at < '2027-01-01'` |
| `WHERE DATE(created_at) = '2026-04-12'` | `WHERE created_at >= '2026-04-12' AND created_at < '2026-04-13'` |
| `WHERE LOWER(email) = 'a@b.example'` | Store normalized lowercase email or create a functional index on `LOWER(email)` |
| `WHERE CAST(order_id AS TEXT) = '100'` | Keep column native type: `WHERE order_id = 100` |

## Leading-Wildcard LIKE Scans

- **Flagged (`MODERATE`):** `WHERE sku LIKE '%409'` or `WHERE name ILIKE '%widget%'`.
- **Rewrites:**
  - Prefix match when trailing context suffices: `WHERE sku LIKE '409%'`.
  - Full-text search (`tsvector` / `MATCH ... AGAINST`) for multi-word search.
  - Trigram index (`pg_trgm` GIN/GiST) when arbitrary infix matching is mandatory on PostgreSQL.

## Missing LIMIT Bounds

- List queries without `LIMIT`, `FETCH FIRST n ROWS ONLY`, `FETCH NEXT n ROWS ONLY`, or `SELECT TOP n` risk unbounded payloads as row counts grow.
- Pure ungrouped aggregates (`SELECT COUNT(*) FROM users`, `SELECT SUM(amount) FROM invoices`) return one row and are excluded from `MISSING_LIMIT`.
- For large offset pagination, prefer keyset pagination (`WHERE id > $last_id ORDER BY id ASC LIMIT 50`).

## Safe Rewrite Checklist

1. Confirm whether dynamic inputs are values (use bind parameters) or identifiers (use allowlists).
2. Verify join cardinality before converting comma joins to `INNER JOIN` or `LEFT JOIN`.
3. Confirm all downstream consumers before removing columns from `SELECT *`.
4. Verify timezone boundaries when rewriting `DATE(col)` or `YEAR(col)` into half-open timestamp intervals.
5. Check query plans (`EXPLAIN`) on a staging replica and re-run `scripts/audit_sql_queries.py <target> --format json`.
