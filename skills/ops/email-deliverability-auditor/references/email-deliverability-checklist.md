# Email Deliverability Checklist

Reference taxonomy and offline verification rules for `email-deliverability-auditor`. Covers DNS authentication exports (SPF, DKIM, DMARC), sender headers, unsubscribe compliance, and HTML email template safety.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [SPF Authentication Rules](#spf-authentication-rules)
- [DMARC Policy and Reporting Rules](#dmarc-policy-and-reporting-rules)
- [DKIM Selector Rules](#dkim-selector-rules)
- [Headers, Unsubscribe, and Spam-Trigger Checks](#headers-unsubscribe-and-spam-trigger-checks)
- [HTML Email Template Rules](#html-email-template-rules)
- [Staged Remediation Decision Tree](#staged-remediation-decision-tree)

## Severity Taxonomy

| Severity | Definition | Typical Examples | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Hard deliverability or spoofing blockers that cause bounces, spam-folder routing, or broken client rendering. | Missing SPF, SPF `+all`/bare `all`, SPF `> 10` lookup mechanisms, multiple `v=spf1` records, missing DMARC, DMARC `p=none` without `rua=`, `<script>`/`<iframe>`/`<form>` in HTML email. | Block `PASS` verdict; exit code `1` in strict mode; fix before sending. |
| `MODERATE` | Authentication gaps, compliance omissions, or content risks that hurt inbox placement over time. | Missing DKIM selector config, revoked/empty DKIM key (`p=`), DMARC `p=none` with `rua=` (monitor-only), SPF `?all` or deprecated `ptr`, missing `List-Unsubscribe` or visible unsubscribe link on marketing email, image-only HTML without text fallback, spam-trigger subject lines. | Remediate in the same release cycle or document staged rollout plan. |
| `MINOR` | Accessibility, resilience, and one-click hygiene improvements. | `<img>` missing `alt`, `width`, or `height`; DMARC `p=quarantine`/`p=reject` missing `rua=`; marketing email missing `List-Unsubscribe-Post`; suspicious sender header hint. | Fix opportunistically alongside template or DNS updates. |

Never downgrade an authentication failure or client-blocked HTML tag to `MINOR`. Conversely, do not force marketing unsubscribe links onto pure transactional alerts (password resets, receipts, security codes).

## SPF Authentication Rules

- **Single record only:** A domain may publish at most one `v=spf1` TXT record. Two or more cause a `PermError` and fail SPF evaluation.
- **Qualifier safety:**
  - `-all` (hardfail) or `~all` (softfail with DMARC enforcement) are recommended.
  - `?all` (neutral) provides minimal spoofing protection (`MODERATE`).
  - `+all` or unqualified `all` permits any host to send as the domain (`CRITICAL`).
- **10 DNS lookup ceiling (RFC 7208):** Count `include`, `a`, `mx`, `ptr`, `exists`, and `redirect=` mechanisms toward the limit of 10. Static IP mechanisms (`ip4`, `ip6`) and `all` do not consume lookups.
  - Exceeding 10 triggers `PermError` (`CRITICAL`).
  - Local exports may undercount nested lookups inside third-party `include:` targets; treat exports at 8-10 lookups as a warning to audit live recursion.
- **Deprecated mechanisms:** Avoid `ptr` (`MODERATE`) because reverse DNS lookups are slow, unreliable, and explicitly discouraged by RFC 7208.

## DMARC Policy and Reporting Rules

- **Record prefix:** Publish a valid TXT record at `_dmarc.<domain>` beginning with `v=DMARC1;`.
- **Missing DMARC (`CRITICAL`):** Major mailbox providers require DMARC for bulk senders and penalize unauthenticated domains.
- **Staged rollout:**
  1. Start with `p=none; rua=mailto:dmarc-reports@<domain>;` to observe real senders (`MODERATE` — monitor-only, not enforced).
  2. Never leave `p=none` without `rua=` (`CRITICAL` — blind policy collects no telemetry and provides no protection).
  3. After verifying all legitimate SPF/DKIM streams pass alignment, advance to `p=quarantine` (optionally with `pct=25` -> `pct=100`).
  4. Advance to `p=reject` once aligned failure rate is confirmed near zero.
- **Reporting on enforced policies:** Keep `rua=` active on `p=quarantine` and `p=reject` so new SaaS senders or misconfigurations are detected quickly (`MINOR` if omitted).

## DKIM Selector Rules

- **Required selector presence (`MODERATE`):** Export should include at least one DKIM selector record (`<selector>._domainkey.<domain>` or `v=DKIM1`) or JSON selector configuration.
- **Non-empty public key:** Verify `p=` is present and non-empty. An empty `p=` value revokes the selector (`MODERATE`).
- **Key hygiene:** Recommend 2048-bit RSA keys (or Ed25519 where supported) and periodic selector rotation without deleting the old selector until queued mail has drained.

## Headers, Unsubscribe, and Spam-Trigger Checks

- **Marketing / newsletter emails:**
  - Must include a `List-Unsubscribe` header (prefer HTTPS URL plus optional `mailto:`). Missing header is `MODERATE`.
  - Should include `List-Unsubscribe-Post: List-Unsubscribe=One-Click` for modern inbox one-click compliance (`MINOR` if missing when `List-Unsubscribe` is present).
  - Must include a visible unsubscribe link inside the HTML body (`MODERATE`).
- **Transactional emails:** Password resets, MFA codes, invoices, and order confirmations are exempt from marketing unsubscribe checks unless misclassified.
- **Subject / header spam triggers (`MODERATE`):**
  - Excessive all-caps words or shouted subjects (e.g., `ACT NOW FREE OFFER`).
  - Repeated exclamation marks (`!!!`) or currency symbols (`$$$`).
  - High-risk bait phrases (`free money`, `100% guaranteed`, `urgent winner`, `click here immediately`, `wire transfer`, `no obligation`, `limited time only`).
- **Sender identity:** Ensure `From` uses a real, aligned domain and matches expected brand identity; avoid mismatched free-webmail `From` addresses for automated bulk sends.

## HTML Email Template Rules

- **Blocked tags (`CRITICAL`):** Email clients strip or block `<script>`, `<iframe>`, and `<form>`. Remove all JavaScript, embedded frames, and inline HTML forms; link to a hosted web page instead.
- **Image-only emails (`MODERATE`):** Templates containing `<img>` tags with almost no readable text (`< 40` visible characters) and no plain-text fallback trigger spam heuristics and fail when images are blocked. Add real HTML text copy and ship a `text/plain` MIME part.
- **Image attributes (`MINOR`):**
  - Include descriptive `alt` text on every `<img>` (use `alt=""` explicitly for purely decorative images — still requires the `alt` attribute).
  - Include explicit numeric `width` and `height` attributes to prevent layout shift across Outlook and webmail clients.
- **Unsubscribe link (`MODERATE`):** On marketing templates, include an anchor tag whose href or visible text clearly references unsubscribing or managing preferences.

## Staged Remediation Decision Tree

1. **Run offline verifier:** `python scripts/audit_email_deliverability.py <target> --dry-run --format json`.
2. **Fix `CRITICAL` blockers first:**
   - Replace `+all` / bare `all` with `~all` or `-all`.
   - Deduplicate multiple `v=spf1` records into one merged record.
   - Flatten or remove obsolete SPF `include:` entries (after confirming sender owners) to stay `<= 10` lookups.
   - Publish `_dmarc` with `v=DMARC1; p=none; rua=mailto:...;` if missing or blind.
   - Remove `<script>`, `<iframe>`, and `<form>` from HTML templates.
3. **Fix `MODERATE` gaps:**
   - Add DKIM selector config and confirm non-empty `p=` key material.
   - Add `List-Unsubscribe` header, visible unsubscribe link, and text fallback on image-heavy marketing templates.
   - Rewrite spam-trigger subjects into concise, factual descriptions.
4. **Fix `MINOR` hygiene:**
   - Add `alt`, `width`, and `height` to `<img>` tags.
   - Add `List-Unsubscribe-Post: List-Unsubscribe=One-Click` and maintain `rua=` on enforced DMARC policies.
5. **Re-verify:** Re-run without `--dry-run` to confirm exit code `0`, then separately verify live DNS propagation and seed inbox tests.
