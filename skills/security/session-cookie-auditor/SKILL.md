---
name: session-cookie-auditor
description: "Audits an authorized application's session lifecycle, cookie attributes, CSRF defenses, expiration, rotation, logout, and user or tenant isolation. Use when reviewing Set-Cookie behavior, login and privilege change handling, session fixation, or state-changing request protections. Do not use for token harvesting, session hijacking, exploitation, OAuth flow design, or broad role authorization review."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "session-management,cookie-security,csrf,rotation,logout,isolation"
  status: "VERIFIED"
---

# Session Cookie Auditor

Review session creation, protection, rotation, and termination for concrete weaknesses from authorized configuration and trace evidence. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Redacted Set-Cookie examples and cookie configuration
- Session architecture notes: creation, storage, idle and absolute expiry, TLS termination
- CSRF implementation and state-changing route list
- Logout, password change, rotation, and concurrent-session behavior

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Confirm authorization and establish the session architecture, cookie names, TLS boundary, and which routes create or change sessions.
2. Inspect each session cookie for Secure, HttpOnly, SameSite, Domain, Path, Max-Age or Expires, and prefix use; flag overly broad scope or missing protections.
3. Trace session ID creation, login, privilege elevation, password change, idle timeout, and absolute expiry; verify rotation at authentication and elevation and rejection of stale IDs.
4. Check server-side logout invalidation, clearing of cookies and related artifacts, and options to revoke other sessions; confirm whether logout is client-only.
5. Review CSRF defenses for all state-changing routes: SameSite plus synchronizer or double-submit token binding, Origin or Referer checks, and rejection of state-changing GET requests.
6. Check session isolation across users and tenants, cache headers on authenticated responses, concurrent-session policy, and whether session IDs appear in URLs or logs.
7. Report evidence, severity, and remediation; mark runtime checks unverified when traces are missing.

## STOP and escalation

- Stop before harvesting cookies, replaying sessions, or testing third-party systems; use supplied redacted evidence unless authorized staging tests are documented.
- If route coverage or session traces are incomplete, produce a provisional review and list the exact captures needed rather than claiming full coverage.
- Escalate compliance or framework-specific requirements that are not supplied to authoritative review.

## Output contract

- Cookie assessment table with attribute, observed value, status, and remediation
- Session lifecycle timeline showing creation, rotation, expiry, and logout behavior
- CSRF control review mapped to each state-changing route class
- Unverified runtime checks and required evidence

## Degraded-mode fallback

- If Set-Cookie headers are unavailable, audit session lifecycle and CSRF code and flag cookie attributes as unverified.
- If TLS termination is unclear, state Secure-cookie assumptions and recommend verifying at the edge before deployment.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Craft or technical reference

[OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — authorized session lifecycle and cookie controls.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
