# GraphQL Safety Rules Reference

Deterministic rules, DoS thresholds, batching patterns, and schema-evolution checks for `graphql-schema-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Cyclic Types and Depth Limits](#cyclic-types-and-depth-limits)
- [Unbounded List Pagination](#unbounded-list-pagination)
- [Introspection and Server Hardening](#introspection-and-server-hardening)
- [N+1 Resolver Batching](#n1-resolver-batching)
- [Mutations and Nullability Evolution](#mutations-and-nullability-evolution)
- [Audit Decision Tree](#audit-decision-tree)

## Severity Taxonomy

| Severity | Definition | Examples | Gate Behavior |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Directly exploitable DoS amplification or severe cascading database load inside GraphQL execution. | Cyclic object type graph (`User -> Post -> User`) with no depth/complexity limit config; nested field resolver running unbatched `db.query` / `findOne` / `findUnique` without DataLoader. | Verdict `NEEDS-REMEDIATION`; exit `1` without `--dry-run`. |
| `MODERATE` | Production hardening gaps or unbounded payload shapes that risk memory/network exhaustion or schema exposure. | Hardcoded `introspection: true`; list fields (`[Item!]!`) on `Query` or object types lacking pagination arguments (`first`, `limit`, `offset`, `after`). | Verdict `NEEDS-REMEDIATION` (exit `0` alone). |
| `MINOR` | Schema-evolution ergonomics issues that make future backward-compatible changes harder. | Mutation returning bare `Boolean` / `Boolean!` instead of a structured payload; mutation taking multiple inline arguments instead of a dedicated `*Input` object. | Tracked for incremental cleanup. |

## Cyclic Types and Depth Limits

1. **Why cycles matter**: Any directed cycle between GraphQL object types (for example `User -> Post -> User` or `Comment -> Comment`) lets an attacker craft arbitrarily nested queries whose cost grows exponentially (`O(b^d)`).
2. **Detection rule (`CYCLIC_TYPE_NO_DEPTH_LIMIT`, `CRITICAL`)**:
   - Build directed edges from every object `type` field to referenced object `type` names (unwrapping `[]` and `!`; ignoring built-in scalars `ID`, `String`, `Int`, `Float`, `Boolean`, custom `scalar`, and `enum`).
   - Run cycle detection across the object graph.
   - If any cycle exists and no depth/complexity limiter is found in `.ts`/`.js`/`.py` server files, emit `CRITICAL`.
3. **Accepted guard signals**:
   - Validation rules referencing `depthLimit`, `graphql-depth-limit`, `maxDepth`, `QueryDepthLimiter`, `queryComplexity`, `graphql-query-complexity`, `createComplexityLimitRule`, `costLimit`, or `complexityLimit`.
4. **Recommended starting caps**:
   - Depth limit: `5` to `8` for typical public APIs (higher only when justified by client queries).
   - Complexity/cost limit: assign higher weights to paginated lists multiplied by `first`/`limit`.

## Unbounded List Pagination

1. **Detection rule (`UNBOUNDED_LIST_FIELD`, `MODERATE`)**:
   - Every list field (`[...]`) on `type Query` or any object `type` should accept at least one pagination argument (`first`, `last`, `limit`, `offset`, `after`, `before`, `page`, `pageSize`, `skip`, `take`, `cursor`).
   - Exempt wrapper metadata fields such as `edges` inside `*Connection` types and `errors` / `userErrors` inside `*Payload` types.
2. **Server-side cap requirement**:
   - Always clamp client-supplied `first` or `limit` on the server (for example default `25`, maximum `100`) so clients cannot request `first: 999999`.
3. **Preferred shape**:
   - Relay-style cursor pagination (`items(first: Int = 25, after: String): ItemConnection!`) avoids deep `OFFSET` scans and stabilizes ordering under concurrent writes.

## Introspection and Server Hardening

1. **Detection rule (`INTROSPECTION_ENABLED`, `MODERATE`)**:
   - Flag hardcoded `introspection: true` (JS/TS) or `introspection=True` / `"introspection": True` (Python) in server setup files.
2. **Remediation**:
   - Enable introspection only in local development or behind authenticated internal tooling; disable it in public production deployments.
   - Pair disabled introspection with persisted operations/allowlists when serving first-party clients only.

## N+1 Resolver Batching

1. **Detection rule (`RESOLVER_N_PLUS_ONE`, `CRITICAL`)**:
   - Flag nested object-type field resolvers (not top-level `Query` / `Mutation` / `Subscription`) executing per-item database calls (`db.query`, `db.execute`, `findOne`, `findUnique`, `findFirst`, `findById`, `session.query`, `.objects.get(`) without DataLoader or batching calls (`.load(`, `.loadMany(`, `.load_many(`, `DataLoader`, `dataloader`, `batch_load`) in the same resolver scope.
2. **Per-request DataLoader rule**:
   - Construct DataLoader instances inside the per-request context factory so batching caches never leak data across concurrent users or tenants.
   - Always return results in the exact key order requested, substituting `None`/`null` for missing keys.

## Mutations and Nullability Evolution

1. **Structured mutation payloads (`MUTATION_BARE_BOOLEAN`, `MINOR`)**:
   - Prefer returning a dedicated `*Payload` type (for example `UpdateProfilePayload { profile: Profile, userErrors: [UserError!]! }`) over bare `Boolean` so future fields and typed domain errors can be added without breaking clients.
2. **Input objects (`MUTATION_MISSING_INPUT_TYPE`, `MINOR`)**:
   - When a mutation accepts two or more arguments, wrap them in a single `input: CreateOrderInput!` argument so new optional parameters never force signature sprawl.
3. **Breaking nullability transitions** (manual baseline-vs-candidate review):
   - **Input argument `T` -> `T!`**: BREAKING (existing callers omitting the field fail validation).
   - **Output field `T!` -> `T`**: BREAKING (strictly typed clients expecting non-null crash or fail type-checking).
   - **Removing a field or enum value**: BREAKING (add `@deprecated` first and verify zero usage in telemetry).

## Audit Decision Tree

1. **Run offline scan**: execute `scripts/audit_graphql_schema.py <target-path> --dry-run --format json`.
2. **Check cycles first**: if `depth_limit_configured` is `false` and any cycle exists, add depth and complexity validation rules immediately.
3. **Inspect nested resolvers**: replace per-item DB calls with per-request DataLoaders.
4. **Harden production config and lists**: gate introspection and add bounded pagination arguments.
5. **Re-verify**: run `scripts/audit_graphql_schema.py <target-path> --format json` and require exit code `0` (`critical=0`).
