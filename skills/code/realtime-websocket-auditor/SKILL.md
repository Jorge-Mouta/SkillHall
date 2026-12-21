---
name: realtime-websocket-auditor
description: Audit WebSocket and Server-Sent Events (SSE) servers and clients (.py, .js, .ts, .tsx) for connection leaks, security flaws, and reconnect storms, including unauthenticated upgrade handlers, missing Origin validation (CSWSH), missing ping/pong heartbeat timeouts, unbounded connection or message buffers, missing maxPayload size caps, and tight client reconnect loops without exponential backoff and jitter. Use when reviewing realtime streaming handlers, Socket/SSE endpoints, or browser reconnect logic. Do not use for auditing REST OpenAPI schemas, auditing GraphQL SDL depth limits, auditing HTTP scraper politeness, or auditing frontend CSS animations.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "websocket,sse,realtime,security,reliability,backoff,cswsh"
  status: "VERIFIED"
---

# realtime-websocket-auditor

Audit WebSocket and Server-Sent Events (SSE) servers and clients for security exposures, resource leaks, and reconnect storms. Combine deterministic static scanning with manual inspection of upgrade flows, buffering limits, heartbeat cleanup, and retry backoff.

## Inputs Expected

- Target repository, directory, or source file path (`<target-path>`) containing `.py`, `.js`, `.ts`, or `.tsx` WebSocket or SSE code.
- Optional deployment context (reverse proxy TLS termination, allowed browser Origins, expected max message size, and auth mechanism).
- Optional pasted handler snippets when local verifier execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: locate server and client files implementing WebSocket or SSE endpoints without modifying source.
- `read_target`: inspect upgrade/connect handlers, message parsers, connection registries, heartbeat timers, and client reconnect handlers.
- `search_corpus`: trace shared auth middleware, Origin allowlists, disconnect cleanup hooks, and connection registry references across modules.
- `run_verifier`: execute `scripts/audit_websocket_handlers.py` in `--dry-run` or strict mode to collect deterministic findings.
- `propose_diff`: emit minimal, targeted remediation patches (Origin check, auth gate, `maxPayload`, heartbeat sweep, jittered backoff, cleanup).
- `verify_state`: re-check target paths, raw verifier JSON output, and handler assumptions after edits or compaction.
- `emit_report`: deliver a prioritized audit verdict (`PASS`, `FAIL`, `BLOCKED`) with severity-ranked findings and concrete fixes.

## Execution Protocol

1. Load `references/websocket-reliability-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, CSWSH rules, heartbeat sweep patterns, buffer limits, SSE rules, and reconnect backoff formulas.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_websocket_handlers.py <target-path> --dry-run --format json`
   - Pass `--ignore <csv>` only to skip additional generated or vendored directories beyond defaults.
   - To enforce a non-zero CI gate on `CRITICAL` findings, re-run without `--dry-run`: `python scripts/audit_websocket_handlers.py <target-path> --format json`.
3. Inspect server upgrade and connect handlers via `read_target` and `search_corpus`:
   - Verify non-localhost client and server URLs use `wss://` rather than cleartext `ws://`.
   - Confirm authentication (JWT, session cookie, signed ticket, or middleware check) runs before accepting or registering the socket.
   - Confirm `Origin` header validation against an explicit allowlist prevents Cross-Site WebSocket Hijacking (CSWSH).
   - Verify explicit `maxPayload` / `max_size` message size caps and bounded send/receive queues prevent memory exhaustion.
4. Inspect lifecycle, heartbeat, and SSE stream cleanup:
   - Confirm periodic `ping`/`pong` heartbeats terminate half-open connections and clear timers on close.
   - Verify `close`, `error`, and `disconnect` listeners remove entries from in-memory connection registries and abort SSE streams cleanly.
   - Check SSE endpoints for keep-alive comments, `retry:` hints, and `Last-Event-ID` handling where replay matters.
5. Inspect client reconnect behavior:
   - Reject `onclose` or `error` handlers that immediately invoke `new WebSocket(...)` or reconnect in a tight loop.
   - Require capped exponential backoff with jitter, a retry ceiling or circuit breaker, and clean teardown on unmount/shutdown.
6. Synthesize findings with exact file paths, line numbers, severity codes, and minimal remediation diffs using `propose_diff`.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt remediation or release sign-off instead of guessing when:

1. **Missing or ambiguous target**: No path or source snippet is provided, or the target path does not exist.
2. **Unverified external auth or Origin proxy**: Authentication or `Origin` enforcement is claimed to live in an external API gateway, CDN, or reverse proxy whose configuration is absent from the workspace.
3. **Production cleartext or unauthenticated exposure**: A production-facing endpoint uses `ws://` or accepts upgrades with no verifiable auth and Origin check.
4. **Destructive refactor risk**: Fixing connection lifecycle or backoff semantics alters wire protocol framing, auth handshake contracts, or shared session state without confirmation.
5. **Post-compaction drift**: During multi-file audits or after context compaction, stop before approving fixes until findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/websocket-reliability-rules.md` manually to every supplied handler, print `python scripts/audit_websocket_handlers.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large repo:** Audit one directory or handler file per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <file:line> | FIX: <minimal remediation>`
- **Post-compaction re-anchoring:** After compaction or interrupted multi-file reviews, re-anchor via `read_target` on active handler files and saved audit notes, and re-run `verify_state` on the latest verifier JSON output before approving remediation.

## Output Contract

```markdown
## Realtime WebSocket & SSE Audit - <target>

### Verdict & Summary
- Verdict: `PASS` | `FAIL` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Security blockers (`CRITICAL`)**: TLS (`wss://`), upgrade auth, Origin allowlist, reconnect backoff with jitter.
2. **Reliability guards (`MODERATE`)**: `maxPayload` / `max_size` caps, heartbeat sweep, disconnect registry cleanup.
3. **Verification**: re-run `python scripts/audit_websocket_handlers.py <target-path> --format json` and targeted connection tests.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified proxy/gateway rules, or skipped files.
```

## Gotchas

- Browser `WebSocket` constructors cannot attach arbitrary `Authorization` headers; use short-lived single-use tickets, HttpOnly SameSite cookies plus Origin validation, or first-message auth with a short timeout.
- Setting `verifyClient` or an `Origin` check with a substring match (such as `origin.includes("example.com")`) is bypassable; compare parsed origins against an exact allowlist.
- A `ws://` URL is expected for local loopback tests (`localhost`, `127.0.0.1`, `[::1]`); do not flag loopback development endpoints as production `CRITICAL` defects.
- Reconnecting with pure fixed backoff synchronizes thundering-herd retries after a server restart; always pair exponential delay with random jitter.
- Removing a socket from a registry only in the happy-path message handler leaks memory on network drops and thrown exceptions; register cleanup in `close`/`disconnect` handlers.
