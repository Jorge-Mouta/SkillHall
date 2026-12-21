# Auth Boundary Review Checklist

## Table of Contents

- [Fail-Open vs Fail-Closed Middleware](#fail-open-vs-fail-closed-middleware)
- [JWT and Session Verification Pitfalls](#jwt-and-session-verification-pitfalls)
- [IDOR and Resource Ownership Matrix](#idor-and-resource-ownership-matrix)
- [Multi-Tenant Scoping Rules](#multi-tenant-scoping-rules)
- [Database Row-Level Security Checklist](#database-row-level-security-checklist)
- [CORS and Client Service-Role Exposure](#cors-and-client-service-role-exposure)

## Fail-Open vs Fail-Closed Middleware

Every protected route must deny access by default when auth state is missing, expired, malformed, or raises an exception.

| Pattern | Classification | Why It Fails | Fail-Closed Fix |
| :--- | :--- | :--- | :--- |
| `try { verify() } catch { next() }` | `CRITICAL` | Exception skips auth and runs handler | Return `401 Unauthorized` in `catch` |
| `if (skip_auth) return true` | `CRITICAL` | Flag can leak into production config | Delete bypass; gate local fixtures via isolated test harness |
| `if (role == "admin" or True)` | `CRITICAL` | Always-true condition grants admin to all users | Compare verified session role against strict allowlist |
| `if (!req.path.startsWith('/api')) next()` | `MODERATE` | Trailing-slash/case/encoding bypasses path match | Apply auth by default on router group; explicitly allowlist public handlers |
| Missing role check on admin/invite/signup route | `CRITICAL` | Authenticated user self-promotes or reads admin state | Require explicit `require_role("admin")` server-side |

## JWT and Session Verification Pitfalls

Confirm every server-side token verifier checks all five properties:

1. **Signature verification enabled**: Reject `verify_signature=False`, `verify=False`, or `ignoreSignature: true`.
2. **Explicit algorithm allowlist**: Pin expected algorithms (e.g., `["RS256"]` or `["HS256"]`); reject `alg: "none"` and never trust the token header's `alg` blindly.
3. **Standard claims validated**: Enforce `exp`, `nbf`, and expected `iss` / `aud` claims.
4. **No unverified decode for authz**: Helpers such as `jwt_decode()` or manual base64 payload splitting (`atob(token.split('.')[1])`) must never gate access or supply `user_id`/`role`.
5. **Session revocation / logout**: Sensitive operations check server-side session state or short-lived tokens with rotation.

## IDOR and Resource Ownership Matrix

Test every endpoint accepting an object identifier (`id`, `order_id`, `org_id`, `file_id`, `slug`):

| Operation | Required Server-Side Check | Common AI-Coding Failure |
| :--- | :--- | :--- |
| `GET /resource/:id` | Filter by `id = :id AND owner_id = session.user_id` (or `tenant_id = session.tenant_id`) | Queries strictly by `id`, leaking other users' records |
| `POST /resource` | Derive `owner_id`/`tenant_id` from verified session, ignore body overrides | Blindly inserts request payload (`{ ...req.body }`) allowing spoofing |
| `PATCH / PUT /resource/:id` | Enforce ownership predicate AND explicit editable-field allowlist | Mass assignment lets users set `role`, `is_admin`, or `plan` |
| `DELETE /resource/:id` | Enforce ownership/admin check inside the same transaction or `WHERE` clause | Checks existence first, skips ownership verification |
| Bulk/list endpoints | Always scope query to `session.tenant_id` | Returns global table rows when filter query param is omitted |

## Multi-Tenant Scoping Rules

- Derive tenant identity from the verified session/JWT claim or signed server-side membership lookup—never from a raw query param, URL segment, or request header alone.
- When a user belongs to multiple tenants, verify active membership (`(user_id, tenant_id)`) before querying tenant-scoped resources.
- Ensure background jobs, exports, and caches include `tenant_id` in cache keys and query filters to prevent cross-tenant data bleed.

## Database Row-Level Security Checklist

Audit every SQL migration and policy definition on multi-tenant or user-owned tables:

- Confirm `ALTER TABLE <name> ENABLE ROW LEVEL SECURITY;` is present and never reversed by `DISABLE ROW LEVEL SECURITY`.
- Flag `USING (true)` or `WITH CHECK (true)` on `INSERT`, `UPDATE`, `DELETE`, or `ALL` policies as `CRITICAL`—they disable write isolation.
- Require explicit identity predicates such as `auth.uid() = user_id` or `tenant_id = current_setting('app.tenant_id', true)::uuid`.
- Audit `SELECT` policies using `USING (true)` as `MODERATE` unless the table is explicitly documented as public reference data.
- Watch `SECURITY DEFINER` database functions: verify they explicitly check caller role/identity and pin `SET search_path = public, pg_temp`.
- Never execute normal end-user requests with a service-role client that bypasses RLS unless ownership is enforced explicitly in server code before querying.

## CORS and Client Service-Role Exposure

- Never pair wildcard origin (`*`) with `Access-Control-Allow-Credentials: true` or `allow_credentials=True` / `credentials: true`.
- Avoid reflecting the incoming `Origin` header unconditionally alongside credentials; validate against an exact allowlist.
- Never attach privileged database/admin keys (`SERVICE_ROLE`, `ADMIN_KEY`, `SECRET_KEY`, `PRIVATE_KEY`) to browser-exposed prefixes (`NEXT_PUBLIC_`, `VITE_`, `REACT_APP_`, `PUBLIC_`). Service-role credentials bypass RLS completely and belong strictly on trusted servers.
