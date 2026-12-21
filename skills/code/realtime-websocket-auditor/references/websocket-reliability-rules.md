# WebSocket and SSE Reliability Rules

Reference taxonomy, security invariants, and remediation patterns for `realtime-websocket-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Transport, Auth, and CSWSH Validation](#transport-auth-and-cswsh-validation)
- [Message Size Caps and Backpressure](#message-size-caps-and-backpressure)
- [Heartbeats and Connection Registry Cleanup](#heartbeats-and-connection-registry-cleanup)
- [Client Reconnect Backoff and Jitter](#client-reconnect-backoff-and-jitter)
- [Server-Sent Events (SSE) Specific Checks](#server-sent-events-sse-specific-checks)
- [False-Positive Tuning](#false-positive-tuning)

## Severity Taxonomy

| Severity | Definition | Typical Finding Codes | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Security exposure or outage multiplier affecting transport confidentiality, upgrade authorization, CSWSH, or reconnect storms. | `CLEARTEXT_WS_URL`, `MISSING_WS_AUTH`, `MISSING_ORIGIN_CHECK`, `TIGHT_RECONNECT_LOOP` | Fail CI gate and block release until remediated or explicitly escalated with proxy evidence. |
| `MODERATE` | Resource-exhaustion or leak risk from missing frame limits, silent half-open sockets, or stale registry entries. | `MISSING_MAX_PAYLOAD`, `MISSING_HEARTBEAT`, `MISSING_DISCONNECT_CLEANUP` | Fix in the current hardening pass before high-concurrency load. |
| `MINOR` | Hygiene and observability improvements such as missing retry hints or structured close codes. | `MISSING_CLOSE_CODE`, `MISSING_SSE_RETRY` | Batch during routine maintenance. |

## Transport, Auth, and CSWSH Validation

- **TLS transport (`CLEARTEXT_WS_URL`):**
  - Always use `wss://` for non-loopback hosts so session tokens, cookies, and stream payloads are encrypted in transit.
  - Loopback development URLs (`localhost`, `127.0.0.1`, `[::1]`, `0.0.0.0`) are exempt from `CRITICAL` failures.
- **Upgrade authentication (`MISSING_WS_AUTH`):**
  - Validate credentials during the HTTP upgrade handshake or before subscribing the socket to channels and registries.
  - Because browsers do not support custom headers on `new WebSocket(url)`, prefer HttpOnly `SameSite` cookies paired with Origin checks, short-lived one-time connection tickets, or a strict post-open auth timeout that closes unauthenticated sockets.
  - Never accept a raw `user_id` query parameter without a verified signature or session lookup.
- **Origin validation / CSWSH (`MISSING_ORIGIN_CHECK`):**
  - Browsers attach cookies automatically during WebSocket handshakes without enforcing CORS.
  - Reject upgrade requests whose `Origin` header does not match an exact allowlist (`parsed.origin` / `set` membership).
  - Avoid regex or substring checks (`includes`, `startswith`) that match attacker subdomains like `https://trusted.example.com.attacker.test`.
  - For non-browser service clients that omit `Origin`, require explicit bearer/mTLS authentication instead of treating missing `Origin` as implicitly trusted.

## Message Size Caps and Backpressure

- **Inbound frame cap (`MISSING_MAX_PAYLOAD`):**
  - Node `ws`: pass explicit `maxPayload` (for example `64 * 1024` or `1024 * 1024` bytes) to `new WebSocketServer({ maxPayload })`.
  - Python `websockets`: pass explicit `max_size` to `websockets.serve(..., max_size=65536)` and `max_queue` to bound queued inbound frames.
  - FastAPI / Starlette / Socket.IO: enforce payload size checks before JSON decoding or buffering into memory.
- **Outbound backpressure:**
  - Inspect `socket.bufferedAmount` (JS) or bounded `asyncio.Queue(maxsize=...)` (Python) before enqueueing broadcast payloads.
  - Drop, coalesce, or disconnect slow consumers instead of letting per-connection memory grow unboundedly.

## Heartbeats and Connection Registry Cleanup

- **Heartbeat sweep (`MISSING_HEARTBEAT`):**
  - TCP connections can stay half-open after mobile handoffs or NAT timeouts without firing `close`.
  - Run a periodic `ping`/`pong` sweep (typically every 15s-30s) and terminate connections that fail to respond within one or two intervals.
  - Always clear heartbeat `setInterval` / background tasks inside the `close` or `finally` path to avoid timer leaks.
- **Registry cleanup (`MISSING_DISCONNECT_CLEANUP`):**
  - Every `Map`, `Set`, `dict`, or `list` storing active connections, room memberships, or subscriber queues must delete entries inside `close`, `error`, `disconnect`, or `try/finally`.
  - Guard removal so re-connecting the same user key does not accidentally delete a newer active socket reference.

## Client Reconnect Backoff and Jitter

- **Tight reconnect loop (`TIGHT_RECONNECT_LOOP`):**
  - Calling `new WebSocket(...)` directly inside `onclose` or an error handler without a delay triggers immediate reconnect storms when the server restarts or rate-limits clients.
- **Recommended full-jitter formula:**
  - `delay = random() * min(maxDelayMs, baseDelayMs * (2 ** attempt))`
  - Typical defaults: `baseDelayMs = 500`, `maxDelayMs = 30000`, reset `attempt = 0` only after a sustained successful open (not instantaneously if the server rejects immediately after handshake).
  - Do not reconnect on intentional client close (`1000`), auth failure (`4401`/`4403`), or component unmount.

## Server-Sent Events (SSE) Specific Checks

- Always detect client disconnect (`req.on("close", ...)` in Node, `await request.is_disconnected()` or `try/finally` around async generators in Python) and cancel upstream subscriptions.
- Send periodic comment keep-alive lines (`: ping\n\n`) so proxies do not silently drop idle streams.
- Include `retry: <ms>` with sensible bounds so browser `EventSource` clients do not reconnect too aggressively.
- Support `Last-Event-ID` if clients must resume ordered events without gaps or duplicates.

## False-Positive Tuning

- Exclude test fixtures, documentation examples, and loopback mocks from release-blocking counts only after verifying production paths are scanned separately.
- When authentication or `Origin` enforcement is performed by middleware in a separate module, trace the call site via `search_corpus` before clearing a finding; if that middleware lives outside the workspace, emit `[ESCALATE]`.
- Keep handler audits read-only until the remediation diff is reviewed, since changing auth or close codes can break deployed clients.
