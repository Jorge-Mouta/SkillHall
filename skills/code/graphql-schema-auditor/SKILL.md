---
name: graphql-schema-auditor
description: Audit GraphQL SDL schemas (.graphql, .gql) and server or resolver code (.ts, .js, .py) for DoS and reliability hazards including cyclic object types without depth or complexity limits, unbounded list fields missing pagination arguments, introspection hardcoded to true in production configs, N+1 unbatched database lookups inside nested field resolvers, mutations returning bare booleans or missing input types, and nullable-vs-non-null breaking changes. Use when reviewing GraphQL schemas, server hardening, or resolver implementations. Do not use for diffing REST OpenAPI JSON specs, auditing WebSocket heartbeat/reconnect loops, auditing SQL DDL migrations, or auditing React component render hooks.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "graphql,schema,sdl,dos,pagination,introspection,n-plus-one"
  status: "VERIFIED"
---

# graphql-schema-auditor

Audit GraphQL SDL schemas and resolver/server configs for query-depth DoS exposure, unbounded list amplification, production introspection leaks, N+1 resolver lookups, and breaking schema-evolution risks. Produce deterministic findings and safe, backward-compatible remediation diffs before release.

## Inputs Expected

- Target GraphQL schema file, server file, or directory containing `.graphql`, `.gql`, `.ts`, `.js`, or `.py` files (`<target-path>`).
- Optional baseline SDL schema when reviewing pull requests for nullable-vs-non-null breaking changes.
- Optional production gateway context indicating whether depth limiting, complexity scoring, or persisted queries run upstream.

## Abstract Capability Contract

- `list_workspace`: locate `.graphql`/`.gql` SDL files and `.ts`/`.js`/`.py` server/resolver files in `<target-path>` without mutating files.
- `read_target`: inspect type definitions, list arguments, mutations, server validation rules, and nested resolver bodies.
- `run_verifier`: execute `scripts/audit_graphql_schema.py` in read-only `--dry-run` or strict mode to collect deterministic findings.
- `search_corpus`: confirm existing DataLoader instances, gateway validation rules, and client queries before changing nullability or pagination contracts.
- `propose_diff`: emit backward-compatible SDL additions, validation-rule configs, and DataLoader batching fixes.
- `verify_state`: verify raw verifier JSON output, exact file/line references, and re-run results after remediation edits.
- `emit_report`: output a prioritized schema safety verdict (`PASS`, `NEEDS-REMEDIATION`, `BLOCKED`) with severity-ranked findings.

## Execution Protocol

1. Load `references/graphql-safety-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, cycle/depth guard rules, pagination specs, DataLoader patterns, and nullability compatibility rules.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_graphql_schema.py <target-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or local checks, re-run without `--dry-run`: `python scripts/audit_graphql_schema.py <target-path> --format json`.
   - For human-readable output, pass `--format text`: `python scripts/audit_graphql_schema.py <target-path> --format text`.
3. Evaluate schema and server hazards deterministically:
   - **Cyclic types without depth/complexity limits (`CRITICAL`)**: flag recursive object cycles (`User -> Post -> User`) when no depth or complexity limit configuration is detected across the scanned server files.
   - **N+1 unbatched nested resolvers (`CRITICAL`)**: flag `db.query`, `findOne`, `findUnique`, and similar lookups inside nested field resolvers lacking DataLoader or batching calls.
   - **Hardcoded introspection (`MODERATE`)**: flag `introspection: true` / `introspection=True` in server configs.
   - **Unbounded list fields (`MODERATE`)**: flag list fields (`[Item!]!`) on `Query` or object types missing pagination arguments (`first`, `limit`, `offset`, `after`).
   - **Mutation ergonomics (`MINOR`)**: flag mutations returning bare `Boolean` or taking multiple inline scalar arguments instead of an `*Input` object.
4. When a baseline schema is supplied, manually compare nullability transitions (`T` -> `T!` on arguments or `T!` -> `T` on output fields are breaking changes) and confirm client impact via `search_corpus`.
5. Propose backward-compatible fixes: add depth/complexity limits before enabling recursive graphs, introduce Relay connections or bounded `limit` defaults, disable production introspection, and wrap nested lookups in per-request DataLoaders.
6. Re-run the verifier after edits to confirm `critical=0`.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt schema approval or breaking edits when:

1. **Missing or ambiguous target**: No `.graphql`/`.gql` schema, server file, or directory path is supplied, or the target path does not exist.
2. **Breaking nullability change without client verification**: Request asks to tighten input nullability (`T` -> `T!`) or loosen output non-nullability (`T!` -> `T`) blindly without checking active clients or providing a deprecation window.
3. **Unverified upstream DoS guard**: A cyclic schema relies on an undocumented API gateway or persisted-query layer not included in the audited repository.
4. **Unparseable schema or truncated resolver file**: Missing braces or incomplete SDL prevents verifying cycles, pagination, or resolver batching accurately.
5. **Context drift during multi-file audits**: Stop emitting schema diffs after session loss or compaction until active SDL/server files and verifier output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/graphql-safety-rules.md` manually against supplied SDL and resolver snippets, print `python scripts/audit_graphql_schema.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large federation graph:** Audit one subgraph schema and its matching resolver file per pass using plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <relpath> | ACTION: <minimal fix>`
- **Post-compaction re-anchoring:** After context compaction during a multi-file audit, re-anchor via `read_target` on the target `.graphql`/`.gql` files, server config, and saved verifier JSON output on disk, then confirm finding counts via `verify_state` before proposing further changes.

## Output Contract

```markdown
## GraphQL Schema & Resolver Safety Audit - <target>

### Verdict & Summary
- Verdict: `PASS` | `NEEDS-REMEDIATION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `sdl_files=<n> | code_files=<n> | depth_limit_configured=<true|false> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Path | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Immediate blockers (`CRITICAL`)**: add depth/complexity limits for cyclic graphs and batch nested resolver lookups with DataLoader.
2. **Hardening (`MODERATE`)**: gate introspection by deployment mode and add pagination arguments with server-side maximum caps.
3. **Evolution (`MINOR`)**: return structured mutation payloads and accept dedicated `*Input` objects.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified upstream gateway controls, or baseline comparison gaps.
```

## Gotchas

- Adding a `first`/`limit` argument without enforcing a server-side maximum cap still permits DoS via `first: 1000000`.
- Disabling introspection alone does not stop cyclic query-depth attacks; field suggestion errors can also leak schema names if left on.
- Instantiating a `DataLoader` at module scope instead of per-request leaks cached records across users and tenants.
- Tightening a mutation argument from `String` to `String!` or changing a return field from `User!` to `User` breaks existing typed clients immediately.
