---
name: ecommerce-checkout-auditor
description: Audit storefront product and checkout HTML, JSX, and TSX templates for conversion-killing UX and compliance defects including missing price, currency, or order-total clarity, missing shipping, return, or refund disclosures before payment, pre-checked upsell or newsletter dark-pattern checkboxes, disabled paste and blocked autocomplete on payment or email inputs, missing standard autocomplete tokens, placeholder copy, and broken checkout submit controls. Use when reviewing storefront carts, checkout flows, or order-summary templates before launch. Do not use for auditing backend Stripe webhook HMAC verification, auditing SaaS waitlist landing pages without a cart or checkout, auditing native mobile app manifests, or auditing WCAG color contrast math in isolation.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "ecommerce,checkout,conversion,dark-patterns,ux,compliance,forms"
  status: "VERIFIED"
---

# ecommerce-checkout-auditor

Audit storefront product and checkout templates (`.html`, `.htm`, `.jsx`, `.tsx`) for friction, deceptive defaults, and pre-payment compliance gaps before shipping to shoppers. Pair deterministic static verification with structured UX and disclosure review.

## Inputs Expected

- Target template file or directory path (`<target-path>`) containing `.html`, `.htm`, `.jsx`, or `.tsx` checkout/cart templates, or inline template markup when script execution is unavailable.
- Optional storefront context specifying whether a template is a product detail page vs. an active payment/checkout step.

## Abstract Capability Contract

- `list_workspace`: enumerate storefront product, cart, and checkout template files without mutating source code.
- `read_target`: inspect form markup, input attributes, order-summary blocks, policy disclosures, and submit controls.
- `search_corpus`: trace shared layout components (footers, disclosure drawers, checkout buttons) referenced by templates.
- `run_verifier`: execute `scripts/audit_ecommerce_checkout.py` in `--dry-run` or strict mode to collect deterministic findings.
- `propose_diff`: emit minimal markup fixes removing dark patterns and restoring standard form affordances.
- `verify_state`: confirm raw verifier JSON output, target file scope, and resolved counts on disk.
- `emit_report`: output a prioritized checkout audit verdict (`SHIP-READY`, `NEEDS-FIXES`, `BLOCKED`) with remediation steps.

## Execution Protocol

1. Load `references/ecommerce-checkout-rubric.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, dark-pattern rules, standard `autocomplete` token mapping, and disclosure requirements.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_ecommerce_checkout.py <target-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-release checks, re-run without `--dry-run`: `python scripts/audit_ecommerce_checkout.py <target-path> --format json`.
3. Audit deceptive defaults and input blockers (`CRITICAL`):
   - Flag pre-checked upsell, add-on, warranty, protection, donation, or newsletter checkboxes (`checked`, `defaultChecked`, `checked={true}`).
   - Flag `onpaste="return false"`, `onPaste` handlers calling `preventDefault()`, and `autocomplete="off"` / `autoComplete="off"` on checkout fields blocking password and card managers.
   - Flag placeholder copy (`TBD`, `Lorem ipsum`, `TODO:`, `FIXME`) and broken submit controls (statically `disabled` pay buttons, `href="#"` or `javascript:void(0)` checkout CTAs).
4. Audit price, summary, and disclosure clarity:
   - Verify a visible order total/summary block (`CRITICAL` when missing on checkout templates).
   - Verify explicit price/currency markers (`MODERATE` when absent).
   - Verify shipping, return, or refund policy disclosures appear before the payment action (`MODERATE` when absent).
5. Audit form-fill ergonomics:
   - Confirm email, street address, postal code, card number, expiry, and security-code inputs carry standard `autocomplete` / `autoComplete` tokens (`email`, `street-address`, `postal-code`, `cc-number`, `cc-exp`, `cc-csc`).
6. Emit a prioritized remediation plan separating launch blockers (`CRITICAL`) from conversion/disclosure gaps (`MODERATE`). Verify shared components via `search_corpus` before claiming a disclosure is missing globally.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt launch sign-off instead of guessing when:

1. **Missing or ambiguous target**: No template path or inline markup is supplied, the target does not exist, or no `.html`/`.htm`/`.jsx`/`.tsx` files match.
2. **Dark-pattern or blocker remains live**: Any pre-checked upsell/add-on checkbox, paste blocker, `autocomplete="off"` on payment fields, placeholder copy, or broken checkout submit control remains unresolved.
3. **Consent or pricing policy conflict**: Stakeholders ask to keep pre-selected paid add-ons or hide shipping/refund terms behind post-payment steps.
4. **Unverified shared component**: Disclosures or order summaries may live in an uninspected imported component outside the provided slice.
5. **Post-compaction or multi-template drift**: During multi-page audits or after context compaction, stop issuing ship-readiness verdicts until verifier JSON is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/ecommerce-checkout-rubric.md` manually against the provided markup, print `python scripts/audit_ecommerce_checkout.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large storefront:** Audit one route/template per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | FILE: <relpath> | ACTION: <minimal markup fix>`
- **Post-compaction re-anchoring:** After compaction or lost session state during a multi-template audit, re-anchor via `read_target` on the active checkout files and re-run `verify_state` on the latest verifier JSON output on disk before summarizing counts or approving release.

## Output Contract

```markdown
## E-Commerce Checkout Audit - <target>

### Verdict & Summary
- Verdict: `SHIP-READY` | `NEEDS-FIXES` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | File | Line | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Prioritized Remediation Plan
1. **Launch blockers (`CRITICAL`)**: remove dark-pattern defaults, paste/autocomplete blocks, placeholder copy, missing totals, and broken submit controls.
2. **Disclosure & ergonomics (`MODERATE`)**: add pre-payment shipping/return/refund terms, currency clarity, and standard `autocomplete` tokens.

### Escalations & Gaps
- Any `[ESCALATE]` items, uninspected imported layout components, or dynamic client-state limits.
```

## Gotchas

- JSX uses camelCase attributes (`autoComplete`, `onPaste`, `defaultChecked`) and braced booleans (`checked={true}`); regexes that only match lowercase HTML miss React regressions.
- A dynamically disabled submit button (`disabled={isSubmitting}`) is healthy double-submit protection; only statically `disabled` buttons or dead anchor links (`href="#"`) are broken controls.
- Pre-checked "Remember my shipping address" or "Billing same as shipping" defaults differ from dark-pattern paid add-on or newsletter opt-ins—always check adjacent label copy before escalating.
- Static template inspection cannot prove rendered visual hierarchy or live payment gateway callbacks; pair this audit with backend security reviews when auditing payment webhooks.
