---
name: oauth-flow-auditor
description: "Audits an authorized OAuth 2.0/OIDC application configuration and authorization flow for redirect exactness, state and nonce use, PKCE, issuer and audience validation, token storage, and consent scope. Use when reviewing a registered client, callback handling, token lifecycle, or consent design against applicable OAuth/OIDC guidance. Do not use for token replay, exploitation, secret harvesting, penetration testing, or general API authorization design."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "oauth2,oidc,pkce,redirect-uri,token-lifecycle,consent"
  status: "VERIFIED"
---

# Oauth Flow Auditor

Identify OAuth/OIDC configuration and flow defects from authorized, redacted evidence and map each to a minimal remediation. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Redacted client configuration: client type, registered redirect URIs, allowed scopes, grant types, and issuer settings
- Redacted authorization request and response traces or callback handling code
- Description of token storage, refresh behavior, logout, and revocation
- Written authorization and the review boundary

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Confirm the authorized scope and identify client type, grant flow, and applicable OAuth/OIDC profile before judging controls.
2. Compare every registered redirect URI byte-for-byte, including scheme, host, port, path, and query handling; flag wildcards, fragments, open redirects, and unregistered callbacks.
3. Verify state is generated, bound to the user agent session, and checked on callback where the flow requires CSRF binding; verify nonce only where OIDC uses it and confirm it is bound to the ID token.
4. Require PKCE with S256 for public clients using authorization code and for any profile that requires it; flag missing, plain, or downgraded code challenge handling.
5. Check exact issuer matching and ID token audience or authorized party binding to this client; separately check access token audience for the intended API.
6. Review token storage location, refresh rotation, revocation, logout, and consent scope against least privilege; distinguish configured intent from observed behavior.
7. Report findings with evidence, status, severity, remediation, and an explicit unverified-items list; do not assert compliance from missing evidence.

## STOP and escalation

- Stop before any live authorization request, token replay, secret access, or testing of a provider without explicit authorization; continue from supplied evidence.
- If a specific determination is blocked by missing configuration or traces, mark it unverified and complete a provisional review rather than stalling the whole audit.
- Escalate standard-version ambiguity or regulated compliance questions to authoritative review instead of claiming a current requirement.

## Output contract

- A finding table with control, evidence, status, severity, and minimal remediation
- An explicit unverified-items list with the evidence needed to close each item
- A short flow summary showing the tested authorization and token paths
- Standard mapping with a version caveat where versions are not supplied

## Degraded-mode fallback

- If traces are unavailable, review the configuration and code, label runtime checks unverified, and list exact captures needed.
- If client type is ambiguous, analyze public and confidential assumptions separately and mark conditional controls.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Craft or technical reference

[OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html) — check current guidance for the application profile in use.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
