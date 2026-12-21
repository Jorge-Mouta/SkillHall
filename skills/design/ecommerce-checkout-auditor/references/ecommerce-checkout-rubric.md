# E-Commerce Checkout Rubric

Reference taxonomy, dark-pattern rules, `autocomplete` token mapping, and disclosure checks for `ecommerce-checkout-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Pre-Checked Dark-Pattern Rules](#pre-checked-dark-pattern-rules)
- [Paste and Autocomplete Rules](#paste-and-autocomplete-rules)
- [Price, Order Summary, and Disclosure Checks](#price-order-summary-and-disclosure-checks)
- [Placeholder Copy and Submit-Control Checks](#placeholder-copy-and-submit-control-checks)
- [Remediation Decision Tree](#remediation-decision-tree)

## Severity Taxonomy

| Severity | Definition | Finding Codes | Default Action |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Deceptive defaults, broken payment flows, or severe UX/compliance defects that block legitimate checkout completion. | `PRECHECKED_DARK_PATTERN`, `PASTE_DISABLED`, `AUTOCOMPLETE_BLOCKED`, `MISSING_ORDER_TOTAL`, `PLACEHOLDER_COPY`, `BROKEN_SUBMIT_CONTROL` | Block release (`SHIP-READY` denied) until fixed in source templates. |
| `MODERATE` | Friction or missing transparency that harms conversion, trust, or consumer disclosure compliance. | `MISSING_DISCLOSURE`, `MISSING_PRICE_CURRENCY`, `MISSING_AUTOCOMPLETE` | Remediate prior to production rollout or document approved shared-component coverage. |
| `MINOR` | Low-risk polish improvements that do not block completion or obscure terms. | `OPTIONAL_HINT_MISSING` | Queue for routine UX refinement. |

Never downgrade pre-checked paid add-ons, paste blocking on card/email inputs, or placeholder copy (`TBD` / `Lorem ipsum`) into `MINOR`.

## Pre-Checked Dark-Pattern Rules

Flag any checkbox `<input type="checkbox">` carrying `checked`, `checked="checked"`, `checked={true}`, or `defaultChecked` (without `={false}`) when the input attributes or adjacent label copy reference opt-in add-ons or marketing:

- Paid extras: `upsell`, `add-on`, `addon`, `warranty`, `insurance`, `protection`, `priority`, `donation`, `tip`, `club`, `membership`, `upgrade`, `bundle`, `express`.
- Marketing/communications: `newsletter`, `marketing`, `promo`, `promotional`, `subscribe`, `sms`, `offers`, `updates`, `email-list`, `opt-in`, `optin`.

Exempt clearly benign operational defaults such as `same-as-shipping` / `billing-same` or `remember-device` unless the label bundles marketing consent or an extra fee.

## Paste and Autocomplete Rules

- **Never block paste:** `onpaste="return false"`, `onpaste="event.preventDefault()"`, or React `onPaste` handlers calling `preventDefault()` break password managers, digital wallets, and accessible assistive workflows (`CRITICAL` `PASTE_DISABLED`).
- **Never block browser autofill on checkout forms:** `autocomplete="off"`, `autoComplete="off"`, or bogus disable values like `autocomplete="nope"` defeat card and address managers (`CRITICAL` `AUTOCOMPLETE_BLOCKED`).
- **Standard token mapping (`MODERATE` `MISSING_AUTOCOMPLETE` when omitted):**
  - Email input -> `autocomplete="email"`
  - Street / address line 1 -> `autocomplete="street-address"` or `address-line1`
  - Postal / ZIP code -> `autocomplete="postal-code"`
  - City / locality -> `autocomplete="address-level2"`
  - Card number -> `autocomplete="cc-number"`
  - Card expiry -> `autocomplete="cc-exp"`
  - Card security code (CVV/CVC) -> `autocomplete="cc-csc"`
  - Full name / cardholder name -> `autocomplete="name"` or `cc-name`

In JSX/TSX templates, use camelCase `autoComplete="..."`.

## Price, Order Summary, and Disclosure Checks

- **Order total / summary clarity (`CRITICAL` `MISSING_ORDER_TOTAL`):** Every checkout template must clearly surface the final payable amount (`Order Summary`, `Order Total`, `Total Due`, `Grand Total`, `Amount Due`, or `Total:`).
- **Price & currency clarity (`MODERATE` `MISSING_PRICE_CURRENCY`):** Display an explicit currency symbol (`$`, `€`, `£`, `¥`) or ISO-4217 currency code (`USD`, `EUR`, `GBP`, `CAD`, `AUD`, etc.) next to amounts so international buyers know the exact charge currency.
- **Pre-payment disclosures (`MODERATE` `MISSING_DISCLOSURE`):** Provide visible links or concise copy covering shipping terms, returns, or refunds before the final pay button. If these live in an imported footer component, confirm via `search_corpus` before closing the finding.

## Placeholder Copy and Submit-Control Checks

- **Placeholder copy (`CRITICAL` `PLACEHOLDER_COPY`):** Block launch when templates contain `TBD`, `Lorem ipsum`, `TODO:`, `FIXME`, or `placeholder text`.
- **Broken or placeholder submit controls (`CRITICAL` `BROKEN_SUBMIT_CONTROL`):**
  - Primary pay/checkout `<button>` with a static `disabled` attribute (as opposed to dynamic `disabled={isSubmitting}` / `disabled={loading}`).
  - Anchor link styled or labeled as a checkout/pay/place-order CTA pointing to `href="#"`, `href=""`, or `javascript:void(0)`.
  - Empty submit control lacking visible label text or `aria-label`.

## Remediation Decision Tree

1. **Inventory & scan (read-only):** Run `python scripts/audit_ecommerce_checkout.py <target-path> --dry-run --format json`.
2. **Verify shared components:** Use `search_corpus` to confirm whether missing disclosures or order totals are rendered in imported wrapper components.
3. **Fix `CRITICAL` launch blockers first:** Uncheck dark-pattern opt-ins, remove paste/autocomplete blockers, replace placeholder copy, restore order total visibility, and fix dead submit controls.
4. **Fix `MODERATE` trust & ergonomics items:** Add explicit currency symbols/codes, pre-payment shipping/return/refund disclosures, and standard `autocomplete` tokens.
5. **Re-verify strictly:** Re-run `scripts/audit_ecommerce_checkout.py <target-path> --format json` without `--dry-run` and confirm exit code `0` and `SHIP-READY`.
