# Database Migration Safety Rules

Reference rules, severity taxonomy, and remediation patterns for `database-migration-auditor`. Rules prioritize zero-downtime execution, data preservation, rollback readiness, and tenant isolation.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Expand-and-Contract Pattern](#expand-and-contract-pattern)
- [Lock-Safe PostgreSQL and MySQL DDL](#lock-safe-postgresql-and-mysql-ddl)
- [Concurrent Indexing Rules](#concurrent-indexing-rules)
- [Rollback and Down-Migration Requirements](#rollback-and-down-migration-requirements)
- [Row-Level Security Checklist](#row-level-security-checklist)
- [Dev vs Prod Guardrails](#dev-vs-prod-guardrails)

## Severity Taxonomy

| Severity | Definition | Typical Examples | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Irreversible data loss, mass-mutation hazard, or breaking schema destruction affecting live replicas. | `DROP TABLE`, `DROP DATABASE`, `TRUNCATE`, `DROP COLUMN`, `DELETE FROM` without `WHERE`, `UPDATE ... SET` without `WHERE`, Alembic `op.drop_table` or `op.drop_column`. | Block approval (`exit 1`); require expand-and-contract redesign, verified backup, and explicit human sign-off. |
| `MODERATE` | Table-locking DDL, missing rollback path, or unguarded new tenant table likely to cause outages or recovery gaps. | `CREATE INDEX` without `CONCURRENTLY` (SQL), `ADD COLUMN ... NOT NULL` without `DEFAULT` (or `server_default`), missing `-- down` section or empty `downgrade()`, missing `ENABLE ROW LEVEL SECURITY` when `--require-rls` is active. | Require remediation before production rollout; document explicit exception if table is provably empty or scratch-only. |
| `MINOR` | Hygiene and operational improvements that reduce rollout surprise without immediate outage risk. | Missing `lock_timeout` / `statement_timeout` guard comments, overly broad multi-table transaction combining DDL and large backfill, ambiguous naming. | Batch into the same migration PR when low-effort. |

## Expand-and-Contract Pattern

Break incompatible schema changes across separate releases so older and newer application instances stay compatible throughout rolling deploys:

1. **Expand (Release N):**
   - Add the new column as nullable (or with a safe constant default) or create the new table.
   - Do not remove, rename, or tighten constraints on the legacy column yet.
   - Create supporting indexes concurrently outside transactions.
2. **Dual-write and backfill (Release N+1):**
   - Deploy application code that writes to both legacy and new schema locations while reading safely with fallback.
   - Backfill historical rows in bounded chunks (for example, 1,000-10,000 rows per batch with brief sleep/throttling) to avoid replication lag and long row locks.
3. **Validate and switch reads (Release N+2):**
   - Verify parity counts and null rates between old and new columns.
   - Add `CHECK (... IS NOT NULL) NOT VALID` followed by `VALIDATE CONSTRAINT`, then enforce `NOT NULL`.
   - Switch application reads to the new schema location.
4. **Contract (Release N+3):**
   - Remove code references to the old column/table first and observe at least one full deploy cycle.
   - Take a verified snapshot before dropping the deprecated column or table in a dedicated cleanup migration.

## Lock-Safe PostgreSQL and MySQL DDL

- **`ADD COLUMN ... NOT NULL` without `DEFAULT`:**
  - Always fails on populated tables and encourages ad-hoc backfills inside the same transaction.
  - Safe alternative: add nullable first, backfill in batches, then validate a `NOT VALID` check constraint before setting `NOT NULL`.
- **`ADD COLUMN ... DEFAULT` nuances:**
  - PostgreSQL 11+ handles constant, non-volatile defaults as a metadata-only operation without rewriting rows.
  - Volatile defaults (such as `uuid_generate_v4()` or non-immutable expressions) still rewrite the entire table and hold `ACCESS EXCLUSIVE` locks.
  - MySQL 8.0 supports `ALGORITHM=INSTANT` for trailing nullable or constant-default columns; older versions or mid-table column positions (`AFTER ...`) trigger table copy.
- **Foreign keys and `CHECK` constraints:**
  - In PostgreSQL, add with `NOT VALID` first (brief lock), then run `ALTER TABLE ... VALIDATE CONSTRAINT ...` in a separate step (non-blocking `SHARE UPDATE EXCLUSIVE` lock).
- **Column renames and type changes:**
  - Never run `ALTER TABLE ... ALTER COLUMN ... TYPE` directly on hot tables if it forces a rewrite (for example, `integer` to `text` or shrinking `varchar`). Use expand-and-contract instead.
- **Timeouts:**
  - Prepend safe migration timeouts (`SET lock_timeout = '3s'; SET statement_timeout = '30s';`) so stalled DDL aborts cleanly instead of piling up blocked queries behind `ACCESS EXCLUSIVE` locks.

## Concurrent Indexing Rules

- **PostgreSQL:**
  - Always use `CREATE INDEX CONCURRENTLY` and `DROP INDEX CONCURRENTLY` on existing live tables.
  - `CONCURRENTLY` **cannot** run inside an explicit `BEGIN`/`COMMIT` transaction block. Mark the migration non-transactional in your migration runner (for example, Alembic `with op.get_context().autocommit_block():` or runner directive).
  - If a concurrent index build fails midway, it leaves an `INVALID` index behind. Inspect `pg_index.indisvalid = false` and drop/rebuild it before retrying.
- **MySQL:**
  - Specify `ALGORITHM=INPLACE, LOCK=NONE` when supported so DML continues during index creation.
- **SQLite / empty brand-new tables:**
  - A `CREATE INDEX` on a table created in the same migration with zero rows is low-risk, though documenting the exception keeps automated reviews transparent.

## Rollback and Down-Migration Requirements

- **Raw SQL migrations (`.sql`):**
  - Include an explicit rollback marker such as `-- down`, `-- +goose Down`, `-- migrate:down`, or `-- rollback` containing inverse DDL statements.
  - Ensure forward-path auditing inspects only statements **before** the down marker so valid inverse statements like `DROP TABLE new_table;` do not trigger false `CRITICAL` alerts.
  - Empty markers (comment header with no SQL statements) count as missing rollbacks.
- **Alembic migrations (`.py`):**
  - Implement a real `downgrade()` body that reverses `upgrade()`.
  - `pass`, `...`, docstring-only bodies, or `raise NotImplementedError` fail the rollback check.
- **Forward-only tools (Prisma):**
  - Prisma generates forward-only `migration.sql` files by default. When a `-- down` block is absent, document a verified pre-migration snapshot/restore plan or pair the PR with a separate compensating rollback SQL file.
- **Irreversible data migrations:**
  - Dropping columns, truncating tables, or rewriting values destructively cannot be undone by schema DDL alone. Require a verified backup/snapshot and explicit human approval before execution.

## Row-Level Security Checklist

When `--require-rls` is active (or a migration creates user-owned or tenant-scoped tables):

1. Enable RLS immediately in the same migration that creates the table:
   ```sql
   ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
   ```
2. Add explicit per-command policies (`SELECT`, `INSERT`, `UPDATE`, `DELETE`) scoped to the authenticated tenant or user context:
   - Use `USING (...)` for read/update/delete row visibility.
   - Use `WITH CHECK (...)` for insert/update write integrity.
3. Avoid overly permissive policies (such as `USING (true)` on multi-tenant tables).
4. Evaluate `FORCE ROW LEVEL SECURITY` if the application connects using the table owner role, while keeping migration/admin roles explicitly accounted for.
5. Verify automated tests confirm cross-tenant reads and writes are denied before rollout.

## Dev vs Prod Guardrails

- **Staging dry-run first:** Execute every migration against a production-like staging database populated with representative row counts and measure lock duration.
- **Row-count and DML safety:** Never ship unguarded `DELETE FROM <table>;` or `UPDATE <table> SET ...;` without a bounded `WHERE` predicate.
- **Separate schema from bulk data:** Keep DDL migrations isolated from long-running data backfills so failures roll back cleanly without holding schema locks.
- **Backup checkpoint:** Confirm a recent restorable snapshot or point-in-time recovery window exists before any `CRITICAL` change or contract-phase drop.
