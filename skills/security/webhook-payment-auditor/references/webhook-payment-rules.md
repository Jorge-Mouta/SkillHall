# Webhook & Payment Security Rules

Reference taxonomy and remediation rules for `webhook-payment-auditor`. Covers inbound webhook authentication, replay defense, idempotent retry safety, currency precision, and server-side pricing integrity.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Signature Verification & Constant-Time Comparison](#signature-verification--constant-time-comparison)
- [Raw Body Handling](#raw-body-handling)
- [Replay Timestamp Tolerance](#replay-timestamp-tolerance)
- [Idempotency & Retry Safety](#idempotency--retry-safety)
- [Currency Precision & Arithmetic](#currency-precision--arithmetic)
- [Server-Side Price & Amount Integrity](#server-side-price--amount-integrity)

## Severity Taxonomy

| Rule Code | Severity | Security / Financial Impact | Default Gate |
| :--- | :--- | :--- | :--- |
| `WEBHOOK_MISSING_SIGNATURE` | `CRITICAL` | Attackers can forge payment-succeeded, refund, or entitlement events without possessing the signing secret. | Block merge/deploy |
| `NON_CONSTANT_TIME_SIG_COMPARE` | `CRITICAL` | Standard `==` / `===` comparisons short-circuit on the first mismatched byte, enabling timing side-channel recovery of valid digests. | Block merge/deploy |
| `CLIENT_AMOUNT_TRUSTED` | `CRITICAL` | Clients can tamper with request payloads to purchase items for zero, negative, or arbitrarily low amounts. | Block merge/deploy |
| `PARSED_BODY_IN_HMAC` | `MODERATE` | Signing re-serialized JSON diverges from exact wire bytes due to key ordering or whitespace differences and breaks cryptographic binding. | Fix before release |
| `MISSING_REPLAY_TIMESTAMP` | `MODERATE` | Valid captured webhooks can be replayed indefinitely to re-trigger side effects unless a signed timestamp window is enforced. | Fix before release |
| `FLOAT_CURRENCY_MATH` | `MODERATE` | Binary floating-point drift causes rounding losses, off-by-one-cent charges, and reconciliation mismatches. | Fix before release |
| `MISSING_IDEMPOTENCY_KEY` | `MODERATE` | Network retries or duplicate webhook deliveries cause double charges, double refunds, or duplicate fulfillment. | Fix before release |

## Signature Verification & Constant-Time Comparison

- Verify signatures at the very start of the webhook handler, before deserializing untrusted payload fields or mutating database state.
- Prefer the payment provider's official verification helper (for example `stripe.Webhook.construct_event` or `stripe.webhooks.constructEvent`) when available.
- For custom HMAC-SHA256 webhooks:
  - Compute the digest using the shared signing secret stored in runtime configuration.
  - Decode hex or base64 signatures consistently before comparison.
  - Compare computed and received digests using constant-time functions only:
    - Python: `hmac.compare_digest(expected_sig, received_sig)`
    - Node.js / TypeScript: `crypto.timingSafeEqual(expectedBuf, receivedBuf)` after verifying equal byte lengths (`expectedBuf.length === receivedBuf.length`) so length mismatches return `401`/`400` instead of throwing.
- Reject missing, empty, or malformed signature headers immediately with `400` or `401`. Never fall through to event processing when verification fails.

## Raw Body Handling

- Cryptographic HMAC signatures cover the exact raw byte sequence transmitted over HTTP, not a parsed dictionary or re-serialized JSON string.
- Python pitfalls:
  - Avoid `json.dumps(request.get_json())` or `json.dumps(request.json)`.
  - Use raw bytes (`await request.body()` in FastAPI/Starlette, `request.get_data(cache=False, as_text=False)` in Flask, `request.body` in Django).
- Node.js / TypeScript pitfalls:
  - Global `app.use(express.json())` parses the stream before route-level raw handlers run.
  - Mount `express.raw({ type: "application/json" })` specifically on the webhook route before any global JSON parser, or capture `req.rawBody` via the parser `verify` callback.
  - In Next.js App Router, read `const rawBody = await request.text()` rather than `await request.json()`.

## Replay Timestamp Tolerance

- Include a signed timestamp inside the HMAC message payload (for example `${timestamp}.${rawBody}`) so attackers cannot alter the timestamp independently.
- Validate that `abs(now - signed_timestamp) <= tolerance_seconds`, with a tight default such as `300` seconds (5 minutes).
- Reject timestamps that are either too old or skewed too far into the future.
- When using SDK helpers that enforce timestamp tolerance by default, never override `tolerance` with `0`, `None`, `null`, or `false` in production code.

## Idempotency & Retry Safety

- **Inbound webhooks:** Providers guarantee at-least-once delivery. Store each verified event ID in a durable store with a `UNIQUE` constraint before executing business side effects. If the event ID already exists, acknowledge with `200 OK` without repeating fulfillment, credits, or emails.
- **Outbound payment mutations:** Attach a deterministic `idempotency_key` (Python) or `idempotencyKey` (Node.js) tied to the logical order/attempt ID when creating payment intents, charges, captures, or refunds.
- Perform database state transitions inside atomic transactions so a crash mid-handler cannot leave an event marked processed while skipping the balance update (or vice versa).

## Currency Precision & Arithmetic

- Represent monetary values as integer minor units (for example cents for USD/EUR) or exact fixed-point decimals (`decimal.Decimal` in Python, dedicated decimal/integer libraries in JS/TS).
- Watch for zero-decimal currencies (for example JPY, KRW) and three-decimal currencies (for example KWD, BHD) instead of hardcoding `* 100` everywhere.
- Never apply binary floats (`float()`, `parseFloat()`, decimal literals like `0.08` multiplied into `amount`) to currency values.
- Use explicit banker's or policy-approved rounding modes (`ROUND_HALF_UP` / `ROUND_HALF_EVEN`) at the final step only, never intermediate steps.

## Server-Side Price & Amount Integrity

- Treat every price, unit amount, subtotal, discount, tax rate, and currency code arriving in a client request body as untrusted input.
- Accept only immutable identifiers (product/SKU ID, plan ID, quantity, coupon code) from the client; validate quantities are positive bounded integers.
- Look up authoritative prices and active discounts from the server-side database or provider catalog, compute totals using integer minor units, and pass the server-computed amount into charge/intent/checkout creation calls.
- On webhook fulfillment, verify both the payment status and the settled `amount_received` / `currency` match the persisted order record before granting entitlements.
