# Privacy & PII Auditing Rules

Reference classification, redaction, and remediation guidance for `privacy-pii-auditor`. Covers logging hygiene, query-string exposure, browser storage, analytics telemetry, API serializers, and GDPR data minimization.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Redaction Discipline](#redaction-discipline)
- [Logging & Exception Safety](#logging--exception-safety)
- [URL Query Strings & Headers](#url-query-strings--headers)
- [Client Storage & Browser Exposure](#client-storage--browser-exposure)
- [Analytics & Telemetry Minimization](#analytics--telemetry-minimization)
- [API Serializers & GDPR Minimization](#api-serializers--gdpr-minimization)

## Severity Taxonomy

| Rule Code | Severity | Privacy / Compliance Impact | Default Gate |
| :--- | :--- | :--- | :--- |
| `PII_LOGGED_CRITICAL` | `CRITICAL` | Passwords, bearer/session tokens, SSNs, CVVs, or card PANs written to logs persist beyond request lifetime and expose accounts or payment data. | Block release |
| `PII_IN_QUERY_STRING` | `CRITICAL` | Sensitive PII or auth tokens in URL query parameters leak via access logs, browser history, proxies, and `Referer` headers. | Block release |
| `RAW_SSN_LITERAL` | `CRITICAL` | Unredacted national identification numbers (US SSN format) create severe identity-theft and breach-notification exposure. | Block release |
| `RAW_LUHN_CARD_PAN` | `CRITICAL` | Luhn-valid payment card PAN literals in logs, source, or JSON exports violate cardholder data minimization rules. | Block release |
| `RAW_EMAIL_LITERAL` | `CRITICAL` (`.log`/`.json`) / `MODERATE` (source) | Unredacted email addresses in exported logs or JSON outputs leak personal contact data into shared pipelines. | Block release on logs/JSON |
| `PII_LOGGED_MODERATE` | `MODERATE` | Direct logging of emails, phone numbers, dates of birth, or street addresses expands breach blast radius and complicates erasure requests. | Fix before release |
| `PII_IN_CLIENT_STORAGE` | `MODERATE` | Tokens or PII stored in `localStorage` or `sessionStorage` are accessible to any JavaScript running in the origin. | Fix before release |
| `ANALYTICS_RAW_PII` | `MODERATE` | Sending raw PII in analytics `track()` or `identify()` calls replicates personal data across third-party processors. | Fix before release |

## Redaction Discipline

Never echo raw matched PII in audit reports, tickets, terminal logs, or PR comments. Use consistent deterministic masks:

- **Email addresses:** keep at most the first local character and domain (`a***@example.org`), or `***@***` when the domain itself is sensitive.
- **US SSNs:** mask the first five digits and retain at most the last four (`***-**-1234`).
- **Payment card PANs:** mask all leading digits and retain at most the last four (`****-****-****-1234`).
- **Phone numbers:** mask area and exchange digits (`***-***-1234`).
- **Tokens and passwords:** emit fixed placeholders (`[REDACTED]`) or short masked previews (`ab12...yz`) for opaque non-password tokens only; never show partial password characters.

## Logging & Exception Safety

- Configure a structured redaction filter at the root logger level so sensitive keys (`password`, `passwd`, `ssn`, `card_number`, `cvv`, `access_token`, `refresh_token`, `authorization`, `cookie`) are replaced before serialization.
- Never log full request bodies, form payloads, exception locals, or ORM entity `__dict__` dumps.
- Log opaque correlation IDs (`request_id`, `user_id` UUID, `order_id`) instead of emails, phone numbers, or addresses to support debugging without exposing identity.
- Distinguish static operational messages (`"password reset requested"`) from actual field logging (`logger.info("user=%s", password)` or `f"email={user.email}"`).

## URL Query Strings & Headers

- Never place `email`, `ssn`, `password`, `token`, `access_token`, `refresh_token`, `card_number`, `cvv`, `phone`, or `dob` in URL query parameters (`?token=...`, `?email=...`) or `URLSearchParams`.
- Transmit credentials in `Authorization` headers or `HttpOnly` cookies, and transmit search/lookup PII inside `POST` request bodies over TLS.
- For email verification or password reset links, pass a short-lived, single-use opaque random token and strip it from the URL immediately on page load using a server-side redirect or history replace; never embed the user's email or password.
- Ensure proxy and web-server access logs redact sensitive headers and any legacy query parameters during migration.

## Client Storage & Browser Exposure

- Avoid storing session tokens, JWTs, refresh tokens, passwords, SSNs, card details, emails, phone numbers, or street addresses in `localStorage` or `sessionStorage`.
- Use `HttpOnly`, `Secure`, `SameSite=Lax` (or `Strict`) cookies for authentication sessions so browser scripts cannot exfiltrate tokens.
- Keep only non-sensitive UI preferences (theme polarity, sidebar collapsed state, sort order) in browser storage.

## Analytics & Telemetry Minimization

- Never pass raw `email`, `phone`, `address`, `full_name`, `ssn`, `card_number`, `dob`, or raw IP addresses into analytics calls (`track()`, `identify()`, `capture()`, `logEvent()`, `gtag()`).
- Send a pseudonymous, rotated, or one-way-hashed opaque analytics identifier paired with coarse behavioral event properties (`plan_tier`, `step_name`, `feature_flag`).
- Strip query strings and form input values from automatic pageview and session-replay telemetry collectors.

## API Serializers & GDPR Minimization

- **Explicit allowlist DTOs:** Serialize API responses through explicit schemas/DTOs that declare only the fields the caller needs—never return raw database rows or spread internal user objects.
- **Purpose limitation:** Collect and retain only fields strictly required for the documented feature.
- **Right to erasure support:** Avoid copying personal identifiers into append-only logs, immutable event streams, and third-party analytics stores where deletion requests cannot reliably reach them.
- **Retention & access controls:** Define explicit TTL/retention windows on logs and JSON exports, encrypt stored archives, and restrict read access by least privilege.
