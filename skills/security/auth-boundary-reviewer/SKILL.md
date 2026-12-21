---
name: auth-boundary-reviewer
description: Review authentication flows, session and JWT verification, role and tenant checks, IDOR resource ownership guards, and database Row-Level Security (RLS) policies to catch fail-open bypasses, missing ownership checks, unauthenticated admin or signup routes, CORS wildcard credential flaws, and client-exposed service-role credentials. Use when auditing backend routes, auth middleware, JWT helpers, or SQL RLS policies. Do not use for scanning raw files for leaked high-entropy API keys, auditing SQL schema migration locking/rollback safety, reviewing frontend WCAG accessibility, or auditing Docker/CI workflow YAML.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "auth,jwt,idor,rbac,rls,cors,security"
  status: "VERIFIED"
---

# auth-boundary-reviewer

Audit authentication and authorization boundaries so every protected route, object lookup, token check, and database policy fails closed. Combine deterministic static scanning with structured ownership, tenant-scoping, and middleware review before approving auth-sensitive changes.

## Inputs Expected

- Target source file, route directory, auth middleware, or SQL policy path (`<target-path>`).
- Optional role/tenant matrix describing public routes, authenticated user scopes, and privileged admin operations.
- Optional ignore list (`--ignore`) for excluding generated or vendor directories.

## Abstract Capability Contract

- `list_workspace`: enumerate backend source, middleware, frontend config, and SQL policy files without mutating them.
- `read_target`: inspect route handlers, JWT verification helpers, CORS setup, RLS statements, and client-side key references.
- `search_corpus`: trace callers of shared auth decorators, middleware exemptions, and service-role clients across the codebase.
- `run_verifier`: execute `scripts/audit_auth_boundaries.py` in `--dry-run` or gating mode to capture deterministic auth findings.
- `propose_diff`: emit minimal fail-closed fixes (enforced JWT verification, ownership/tenant predicates, scoped RLS policies, restricted CORS origins).
- `verify_state`: re-run the static verifier after edits and confirm zero remaining `CRITICAL` bypasses on disk.
- `emit_report`: output a prioritized auth verdict (`FAIL-CLOSED`, `NEEDS-FIX`, `BLOCKED`) with exploitability and remediation steps.

## Execution Protocol

1. Load `references/auth-boundary-checklist.md` for the IDOR ownership matrix, JWT verification pitfalls, SQL RLS policy checklist, fail-open vs fail-closed middleware rules, and multi-tenant scoping patterns.
2. Run the deterministic static verifier first via `run_verifier`:
   - `python scripts/audit_auth_boundaries.py <target-path> --dry-run --format json`
   - Pass `--ignore <csv>` only when excluding generated outputs or test snapshots that are outside scope.
   - To enforce a non-zero exit gate on `CRITICAL` auth flaws in CI, re-run without `--dry-run`: `python scripts/audit_auth_boundaries.py <target-path> --format json`.
3. Audit authentication & token verification paths via `read_target`:
   - Verify every JWT decode enforces cryptographic signature verification, explicit allowed algorithms (never `none`), and expiration (`exp`) checks.
   - Confirm session cookies/tokens are checked on every non-public route and that missing/malformed auth fails closed (`401`/`403`), never falling through to a default user or admin role.
4. Audit authorization, IDOR, and multi-tenant boundaries:
   - Confirm resource lookups filter by both resource ID and authenticated owner/tenant ID from the verified session—never trusting client-supplied `user_id`, `tenant_id`, or `role` fields.
   - Verify admin, billing, role-change, and privileged signup/invite routes require explicit server-side role checks.
5. Audit database Row-Level Security (RLS) and cross-origin exposure:
   - Flag `USING (true)` or `WITH CHECK (true)` on write (`INSERT`, `UPDATE`, `DELETE`, `ALL`) RLS policies and tables with RLS disabled.
   - Flag wildcard CORS (`*`) combined with credentials and client-public prefixes carrying service-role keys.
6. Check shared helper blast radius via `search_corpus` to ensure fixing one route does not leave sibling endpoints unprotected.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt merge/deploy recommendations instead of guessing when:

1. **Missing or incomplete target**: No code, SQL policy, or target path is provided, or the route's middleware/caller chain is missing.
2. **Confirmed fail-open bypass or unauthenticated privileged route**: A `CRITICAL` flaw allows signature bypass, `alg: none`, hardcoded auth skip, unrestricted write RLS, wildcard CORS with credentials, or unauthenticated admin/signup elevation.
3. **Ambiguous public-vs-protected intent**: It is unclear whether a route, `SELECT` RLS policy, or webhook endpoint is intentionally public or requires tenant authentication.
4. **Request to weaken verification to unblock delivery**: Never recommend disabling signature verification, enabling permissive RLS, or adding hardcoded bypass flags for staging/production fixes.
5. **Multi-step auth refactor drift**: After context compaction or multi-file remediation, stop before issuing a `FAIL-CLOSED` verdict until modified handlers and policies are re-anchored from disk and re-verified.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/auth-boundary-checklist.md` manually against the supplied files, print `python scripts/audit_auth_boundaries.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large backend:** Review one boundary slice per pass (JWT helpers, route handlers, SQL RLS policies, CORS config) and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | RULE: <id> | LOC: <relpath:line> | FIX: <minimal fail-closed change>`
- **Post-compaction re-anchoring:** After compaction or interrupted edits, re-anchor via `read_target` on the auth middleware, edited routes, and RLS policies, then run `verify_state` with `scripts/audit_auth_boundaries.py <target-path> --dry-run --format json` before closing the review.

## Output Contract

```markdown
## Auth Boundary Review - <target>

### Verdict & Summary
- Verdict: `FAIL-CLOSED` | `NEEDS-FIX` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files_scanned=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Rule | Location | Exploit / Impact | Fail-Closed Fix |
| :--- | :--- | :--- | :--- | :--- |

### Boundary Checklist Status
- JWT & session verification: `PASS` | `FAIL` | `UNVERIFIED`
- RBAC / IDOR ownership & tenant scoping: `PASS` | `FAIL` | `UNVERIFIED`
- Database RLS policies: `PASS` | `FAIL` | `UNVERIFIED`
- CORS & client service-role exposure: `PASS` | `FAIL` | `UNVERIFIED`

### Escalations & Gaps
- Any `[ESCALATE]` items, missing middleware files, or routes awaiting human intent confirmation.
```

## Gotchas

- Decoding a JWT payload (for example via client-side base64 decode helpers) parses claims without verifying the signature—never base authorization decisions on unverified claims.
- A table with `ENABLE ROW LEVEL SECURITY` and zero policies denies access by default, whereas adding a permissive `FOR ALL USING (true)` policy silently opens every row to any authenticated or anonymous role.
- Reading `tenant_id` or `role` from the request body instead of the verified session token turns a valid login into trivial horizontal or vertical privilege escalation.
- Wildcard `Access-Control-Allow-Origin: *` paired with credentials reflects misconfiguration across frameworks—always validate against an explicit origin allowlist.
