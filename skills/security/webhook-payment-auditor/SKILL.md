---
name: webhook-payment-auditor
description: Audit Stripe, payment, and inbound webhook handlers (.py, .js, .ts) for missing HMAC or cryptographic signature verification, non-constant-time signature comparison, parsed JSON body passed to HMAC instead of raw bytes, missing replay timestamp tolerance, missing idempotency key handling on retries, floating-point currency math, and client-supplied price or amount trust. Use when reviewing payment endpoints, checkout creators, billing webhooks, or signature verification helpers. Do not use for scanning raw files for hardcoded API keys, reviewing user login JWT/RBAC middleware, auditing SQL DDL locks, or calculating financial spreadsheet models.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "webhooks,payments,hmac,idempotency,stripe,currency,security"
  status: "VERIFIED"
---

# webhook-payment-auditor

Audit payment creation routes and inbound webhook handlers so every event is cryptographically verified over raw bytes in constant time, protected against replay and duplicate delivery, and priced strictly from server-side integer minor units. Combine deterministic static scanning with structured business-logic review before approving billing changes.

## Inputs Expected

- Target file or directory containing webhook handlers, payment routes, or checkout builders (`<target-path>`).
- Optional ignore list (`--ignore`) for excluding generated bundles, test snapshots, or vendor folders.
- Optional provider context (for example Stripe, custom HMAC-SHA256, or Svix) and currency precision rules.

## Abstract Capability Contract

- `list_workspace`: enumerate backend handler files (`.py`, `.js`, `.jsx`, `.ts`, `.tsx`, `.mjs`, `.cjs`) without mutating them.
- `read_target`: inspect webhook verification helpers, body parsers, payment creation calls, and retry handlers.
- `search_corpus`: trace shared middleware, raw-body parsing overrides, and idempotency storage helpers across callers.
- `run_verifier`: execute `scripts/audit_webhook_payments.py` in `--dry-run` or gating mode to collect deterministic findings.
- `propose_diff`: emit minimal fail-closed fixes (raw-body HMAC verification, constant-time compare, replay window, idempotency guard, integer minor-unit math, server-side pricing).
- `verify_state`: re-run the static verifier after edits and confirm zero remaining `CRITICAL` payment or webhook flaws on disk.
- `emit_report`: output a prioritized verdict (`FAIL-CLOSED`, `NEEDS-FIX`, `BLOCKED`) with exploit impact and concrete remediation.

## Execution Protocol

1. Load `references/webhook-payment-rules.md` for signature verification mechanics, raw-body middleware pitfalls, replay-tolerance windows, idempotency state machines, integer minor-unit currency rules, and server-side pricing patterns.
2. Run the deterministic static verifier first via `run_verifier`:
   - `python scripts/audit_webhook_payments.py <target-path> --dry-run --format json`
   - Pass `--ignore <csv>` only when excluding generated outputs or out-of-scope fixture directories.
   - To enforce a non-zero exit gate on `CRITICAL` flaws in CI or pre-merge checks, re-run without `--dry-run`: `python scripts/audit_webhook_payments.py <target-path> --format json`.
3. Audit webhook authenticity and replay defense via `read_target`:
   - Confirm every inbound webhook verifies a cryptographic signature (HMAC-SHA256 or provider SDK equivalent) before parsing or acting on payload fields.
   - Confirm digest comparisons use constant-time primitives (`hmac.compare_digest` in Python, `crypto.timingSafeEqual` in Node) rather than `==` or `===`.
   - Confirm signature calculation reads the exact raw request bytes before JSON parsing or re-serialization.
   - Confirm manual HMAC checks enforce a bounded timestamp replay tolerance (for example `<= 300s`) and reject stale or future timestamps.
4. Audit retry safety and payment integrity:
   - Confirm webhook processors record and deduplicate provider event IDs idempotently, and outbound payment/refund calls pass an idempotency key.
   - Confirm currency math uses integer minor units (cents) or exact fixed-point decimals (`Decimal`), never binary floating-point operations.
   - Confirm charge, intent, and checkout amounts are computed server-side from authoritative catalog/order records, never copied from client request bodies.
5. Check shared middleware blast radius via `search_corpus` to ensure global JSON body parsing does not strip raw bytes on sibling webhook routes.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt merge/deploy recommendations instead of guessing when:

1. **Missing or incomplete target**: No handler file, snippet, or target directory is provided, or signature verification helpers live outside the supplied path.
2. **Confirmed `CRITICAL` payment or webhook flaw**: Missing signature verification, naive `==`/`===` digest comparison, or client-supplied price/amount trusted directly in charge or checkout creation.
3. **Request to disable verification or weaken tolerance**: Never recommend skipping HMAC checks, setting replay tolerance to `0`/`None`, or trusting client totals to unblock testing or staging.
4. **Ambiguous money precision or multi-currency rounding**: Currency minor units (such as zero-decimal currencies) or authoritative pricing sources are undefined for the affected flow.
5. **Multi-step billing refactor drift**: After context compaction or multi-file remediation, stop before issuing a `FAIL-CLOSED` verdict until modified handlers and middleware are re-anchored from disk and re-verified.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/webhook-payment-rules.md` manually against the supplied handlers, print `python scripts/audit_webhook_payments.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large billing module:** Audit one slice per pass (signature/raw-body check, replay/idempotency logic, currency/pricing math) and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | RULE: <id> | LOC: <relpath:line> | FIX: <minimal fail-closed change>`
- **Post-compaction re-anchoring:** After compaction or interrupted edits, re-anchor via `read_target` on the body-parser config, edited webhook/payment handlers, and idempotency store, then run `verify_state` with `scripts/audit_webhook_payments.py <target-path> --dry-run --format json` before closing the audit.

## Output Contract

```markdown
## Webhook & Payment Audit - <target>

### Verdict & Summary
- Verdict: `FAIL-CLOSED` | `NEEDS-FIX` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files_scanned=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Rule | Location | Exploit / Risk | Fail-Closed Fix |
| :--- | :--- | :--- | :--- | :--- |

### Control Checklist Status
- Signature verification & constant-time compare: `PASS` | `FAIL` | `UNVERIFIED`
- Raw-body HMAC & replay timestamp window: `PASS` | `FAIL` | `UNVERIFIED`
- Idempotency & retry safety: `PASS` | `FAIL` | `UNVERIFIED`
- Integer/Decimal currency & server-side pricing: `PASS` | `FAIL` | `UNVERIFIED`

### Escalations & Gaps
- Any `[ESCALATE]` items, missing middleware files, or unverified pricing sources.
```

## Gotchas

- Express `express.json()` and similar global parsers consume and re-serialize request bodies; passing `JSON.stringify(req.body)` to HMAC breaks legitimate signatures or invites canonicalization mismatches.
- `stripe.Webhook.construct_event` / `constructEvent` enforces replay tolerance by default, so passing `tolerance=0` or disabling header timestamp checks quietly reopens replay attacks.
- Returning `200 OK` after verifying a signature but before persisting an event ID causes double fulfillment when networks time out and the provider retries delivery.
- Converting dollars to cents with `int(price * 100)` truncates IEEE 754 drift (for example `19.99 * 100` becoming `1998.9999...`); parse decimal strings directly into integer minor units or `Decimal` with explicit rounding.
