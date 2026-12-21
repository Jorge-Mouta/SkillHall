# Scraper Compliance Rules

Deterministic taxonomy and engineering standards for `scraper-compliance-auditor`. All rules favor ethical data collection, target server protection, TLS integrity, and resumable crawls.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [TLS Verification and Anti-Bot Prohibition](#tls-verification-and-anti-bot-prohibition)
- [Timeouts, Rate Limiting, and Backoff](#timeouts-rate-limiting-and-backoff)
- [Robots Policy and Identifying User-Agent](#robots-policy-and-identifying-user-agent)
- [Checkpointing and Idempotent Storage](#checkpointing-and-idempotent-storage)
- [Remediation Decision Matrix](#remediation-decision-matrix)

## Severity Taxonomy

| Severity | Code | Definition | Default Action |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `TLS_VERIFICATION_DISABLED` | Disabled certificate validation (`verify=False`, `rejectUnauthorized: false`, `CERT_NONE`). | Block rollout; restore default CA verification or configure a pinned internal CA bundle. |
| `CRITICAL` | `ANTIBOT_OR_CAPTCHA_BYPASS` | CAPTCHA solver services, stealth browser patches, or paywall/anti-bot bypass packages. | Emit `[ESCALATE]`; refuse to assist with bypassing access controls and switch to authorized APIs. |
| `CRITICAL` | `HTTP_CALL_MISSING_TIMEOUT` | HTTP request inside a loop without a finite `timeout` / `AbortSignal.timeout`. | Add explicit connect/read timeout bounds on every request or shared session. |
| `MODERATE` | `TIGHT_FETCH_LOOP_NO_RATE_LIMIT` | Fetch or retry loop with no delay, sleep, semaphore, throttle, or exponential backoff. | Introduce bounded concurrency, minimum delay, and `Retry-After` backoff. |
| `MODERATE` | `MISSING_CUSTOM_USER_AGENT` | HTTP client code lacks any custom `User-Agent` header. | Set a descriptive identifying `User-Agent` with app name and contact URL or email. |
| `MODERATE` | `MISSING_ROBOTS_TXT_AWARENESS` | Loop-based crawler contains no `robots.txt` check or parser reference. | Fetch and evaluate `robots.txt` per origin before queueing crawl paths. |
| `MINOR` | `OPAQUE_OR_SPOOFED_USER_AGENT` | Hardcoded browser-only `User-Agent` string lacking app/contact identifier. | Replace with an honest bot identifier unless explicitly required and authorized. |
| `MINOR` | `HARDCODED_OUTPUT_OVERWRITE` | HTTP scraper overwrites output files without checkpointing, resume state, or deduplication. | Persist cursor/visited URLs and write atomically (temp file + rename) or append records. |

## TLS Verification and Anti-Bot Prohibition

- **Never disable TLS verification in crawlers:** Passing `verify=False` (Python) or `rejectUnauthorized: false` (Node.js) exposes scraped data and session headers to man-in-the-middle interception.
- **Correct CA handling:** Fix missing root certificates using system trust stores or `certifi`, never by disabling checks globally.
- **Strict anti-bot boundary:** Do not integrate, recommend, or preserve:
  - Automated CAPTCHA solving APIs or challenge-bypass libraries.
  - Stealth/fingerprint-evasion drivers intended to defeat bot protections.
  - Paywall circumvention scripts or unauthorized credential reuse.
- When a target resource blocks automated crawling behind an anti-bot or authentication gate, stop and recommend official APIs, bulk data exports, or written permission.

## Timeouts, Rate Limiting, and Backoff

- **Explicit finite timeouts:** Every HTTP call must enforce a bounded timeout (for example `timeout=(5, 15)` in Python sync clients or `AbortSignal.timeout(15000)` in JS/TS `fetch`).
- **Polite baseline pacing:** Start sequential crawls at `>= 1.0` second delay per origin (or slower when `Crawl-delay` is declared). Avoid tight unpaced `for` / `while` fetch loops.
- **Retry discipline:**
  - Retry only transient statuses (`429`, `502`, `503`, `504`) and connection resets.
  - Honor the `Retry-After` response header before falling back to exponential backoff with jitter.
  - Cap retry attempts (typically `3` to `5`) and never loop indefinitely on `4xx` client errors.
- **Shared rate limiting:** If concurrency is used, enforce per-host semaphores and token buckets so multiple workers cannot multiply load against a single origin.

## Robots Policy and Identifying User-Agent

- **`robots.txt` check before traversal:**
  - Python stdlib provides `urllib.robotparser.RobotFileParser`.
  - Node.js ecosystems commonly use `robots-parser`.
  - Cache parsed `robots.txt` per scheme+host with a bounded TTL (e.g., 24 hours) and treat unreachable `5xx` responses conservatively by backing off.
- **Transparent `User-Agent` format:**
  - Include product/bot name, version, and a reachable contact URL or email address:
    `CatalogIndexer/1.0 (+https://example.org/bot-info; contact@example.org)`
  - Avoid bare generic strings or impersonating desktop browsers to conceal automated traffic.
- **Terms & legal scope:** `robots.txt` expresses crawling preference, not a license grant. Flag manual Terms of Service review under Escalations & Gaps when crawling third-party sites.

## Checkpointing and Idempotent Storage

- **Resumable progress:** Persist visited URLs, pagination cursors, or item IDs in a durable store (JSONL checkpoint, SQLite table, or key-value ledger) so interrupted runs resume cleanly instead of re-fetching already-processed pages.
- **Atomic writes:** Write completed snapshots to a temporary sibling file and atomically rename into place so crashes never truncate the previous valid export.
- **Deduplication:** Key output rows by canonical URL or source ID so retries remain idempotent.
- **Conditional requests:** Support `ETag` / `If-None-Match` and `Last-Modified` / `If-Modified-Since` where target servers provide them to cut bandwidth and server load.

## Remediation Decision Matrix

| Situation | Safe Action |
| :--- | :--- |
| Script triggers `ANTIBOT_OR_CAPTCHA_BYPASS` | Emit `[ESCALATE]`, halt automation changes, ask user for official API or permission. |
| Script triggers `TLS_VERIFICATION_DISABLED` | Replace with default verification; escalate if targeting an internal self-signed host. |
| Loop has `HTTP_CALL_MISSING_TIMEOUT` | Add explicit connect/read timeout inside loop or on the shared client constructor. |
| Loop has `TIGHT_FETCH_LOOP_NO_RATE_LIMIT` | Add bounded sleep/throttle, max retry count, and `Retry-After` handling. |
| Crawler lacks `User-Agent` or `robots.txt` | Add identifying `User-Agent` header and origin-level `robots.txt` check before queueing URLs. |
| Crawler overwrites CSV/JSON on every run | Add cursor/URL checkpointing and atomic write-then-rename. |
