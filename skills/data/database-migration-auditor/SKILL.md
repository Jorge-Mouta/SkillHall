---
name: database-migration-auditor
description: Audit SQL, Prisma, and Alembic database migrations for destructive data loss (DROP TABLE, DROP COLUMN, TRUNCATE, unguarded DELETE or UPDATE without WHERE), table-locking DDL (ADD COLUMN NOT NULL without default, non-concurrent index builds), missing rollback or down paths, and newly created user or tenant tables missing Row-Level Security. Use when reviewing schema migrations, pre-merge migration diffs, or production rollout safety for relational databases. Do not use for comparing REST/OpenAPI JSON response shapes, auditing JSON Schema analytical dataset drift, reviewing application-layer JWT/OAuth middleware, or writing application ORM queries.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "database,migration,sql,schema,safety,rls"
  status: "VERIFIED"
---

# database-migration-auditor

Inspect relational database migrations for destructive changes, production table locks, missing rollback paths, and tenant isolation gaps before anything executes against live data. Run the deterministic static checker first, then review multi-step rollout safety and reversibility.

## Inputs Expected

- Path to a migration file or directory (`<target-path>`) containing `.sql` (including Prisma `migration.sql`) or Alembic `.py` files.
- Optional `--require-rls` policy flag when new user-facing or multi-tenant tables must enable Row-Level Security.
- Optional target engine context (PostgreSQL, MySQL, SQLite), table row-count estimates, and whether the migration targets an active production database.

## Abstract Capability Contract

- `list_workspace`: locate SQL, Prisma, and Alembic migration files in order without mutating them.
- `read_target`: inspect raw migration files, up/down markers, Alembic `upgrade()`/`downgrade()` blocks, and RLS policies.
- `run_verifier`: execute `scripts/audit_database_migrations.py` in read-only or `--dry-run` mode to collect deterministic findings.
- `verify_state`: confirm target paths, RLS flag status, raw verifier JSON output, and absence of unreviewed destructive statements.
- `emit_report`: output a prioritized safety verdict (`SAFE`, `NEEDS-REMEDIATION`, `BLOCKED`) with lock-safe expand-and-contract guidance.

## Execution Protocol

1. Load `references/migration-safety-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, expand-and-contract stages, lock-safe DDL rules, concurrent indexing, rollback expectations, and RLS checklist.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_database_migrations.py <target-path> --dry-run --format json`
   - Add `--require-rls` when auditing schemas that contain user-owned or tenant-scoped tables.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-merge checks, re-run without `--dry-run`: `python scripts/audit_database_migrations.py <target-path> --format json`.
3. Audit forward (`up` / `upgrade()`) statements for destructive data loss and locking:
   - Flag `DROP TABLE`, `DROP DATABASE`, `TRUNCATE`, `DROP COLUMN`, and unguarded `DELETE FROM` or `UPDATE ... SET` statements lacking a `WHERE` clause as `CRITICAL`.
   - Flag non-concurrent `CREATE INDEX` builds in SQL migrations and `ADD COLUMN ... NOT NULL` without a `DEFAULT` (or `server_default` in Alembic) as `MODERATE`.
   - Note engine-specific lock nuances (for example, PostgreSQL 11+ fast default metadata-only adds vs volatile defaults and MySQL `ALGORITHM=INPLACE`).
4. Verify rollback and reversibility coverage:
   - Require a non-empty down/rollback section (`-- down`, `-- +goose Down`, `-- migrate:down`, `-- rollback`) in `.sql` migrations or a substantive `downgrade()` body in Alembic `.py` files.
   - For forward-only tools such as Prisma, document the backup snapshot, compensating SQL script, or expand-and-contract recovery plan.
5. Verify tenant isolation when `--require-rls` applies:
   - Confirm every newly created user or tenant table enables `ENABLE ROW LEVEL SECURITY` and pairs it with explicit tenant/user `CREATE POLICY` statements rather than permissive default-allow rules.
6. Emit safe remediation steps favoring expand-and-contract phases over destructive single-step migrations.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt approval instead of guessing when:

1. **Missing or ambiguous target**: No migration file, directory, or migration text is supplied, or the target path does not exist.
2. **Unapproved destructive production DDL/DML**: Any `DROP TABLE`, `DROP DATABASE`, `TRUNCATE`, `DROP COLUMN`, or unguarded `DELETE`/`UPDATE` without `WHERE` targets production data without documented backup verification, expand-and-contract sequencing, and explicit human approval.
3. **Missing rollback on irreversible change**: A migration mutates or destroys existing data with no down migration, compensating script, or verified snapshot/restore path.
4. **Missing RLS on tenant-scoped table**: `--require-rls` is active (or schema exposes multi-tenant/user data) and a new table omits `ENABLE ROW LEVEL SECURITY`.
5. **Multi-migration drift or compaction**: During multi-file audits or after context compaction, stop approving migrations until active file scope and latest verifier output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/migration-safety-rules.md` manually line by line against the supplied migration text, print `python scripts/audit_database_migrations.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large migration batch or small context window:** Audit one migration file per pass in chronological order and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | FILE: <relpath:line> | ACTION: <minimal safe remediation>`
- **Post-compaction re-anchoring:** After compaction or interrupted review on a migration series, re-anchor via `read_target` on the remaining migration files and saved verifier JSON output, and confirm `--require-rls` policy state via `verify_state` before issuing a final verdict.

## Output Contract

```markdown
## Database Migration Audit - <target>

### Verdict & Summary
- Verdict: `SAFE` | `NEEDS-REMEDIATION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | sql=<n> | alembic=<n> | critical=<n> | moderate=<n> | minor=<n>`
- RLS enforcement: `ENABLED` | `NOT-REQUESTED`

### Findings
| Severity | Code | Location | Evidence | Remediation |
| :--- | :--- | :--- | :--- | :--- |

### Safe Remediation Sequence
1. **Expand**: add nullable columns, dual-write paths, or concurrent indexes.
2. **Backfill & verify**: populate rows in bounded batches with lock/statement timeouts.
3. **Constrain**: attach `NOT VALID` constraints or `NOT NULL` checks and enable RLS policies.
4. **Contract (later release)**: drop superseded columns or tables only after traffic stops reading them and backups are confirmed.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified row counts, engine version unknowns, or forward-only rollback caveats.
```

## Gotchas

- Auditing the entire `.sql` file blindly flags legitimate `DROP TABLE` statements inside `-- down` rollback blocks; inspect forward and rollback sections separately.
- `CREATE INDEX CONCURRENTLY` cannot execute inside a transaction block in PostgreSQL; disable wrapping transactions for that migration file.
- Adding `ENABLE ROW LEVEL SECURITY` without explicit `CREATE POLICY` statements denies all non-owner access by default, breaking application reads/writes immediately.
- Deleting a column in the same deploy that removes ORM references breaks rolling deploys because older replicas still query the dropped column.
