---
name: email-deliverability-auditor
description: Audit transactional and newsletter email DNS record exports (SPF, DKIM, DMARC JSON, zone, text, or YAML) and HTML email templates for deliverability blockers including missing or permissive +all SPF records, SPF >10 DNS lookup overflows, missing or unmonitored DMARC policies, missing DKIM selectors, blocked HTML tags (<script>, <iframe>, <form>), missing List-Unsubscribe headers or visible unsubscribe links, image-only HTML emails without text fallback, and spam-trigger subject or header patterns. Use when validating outbound email authentication, pre-flighting newsletter or transactional HTML templates, or triaging inbox placement failures. Do not use for writing cold-outreach spam bots, auditing web page SEO sitemaps, reviewing OAuth login flows, or designing web CSS dark-mode palettes.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "email,deliverability,spf,dkim,dmarc,html,dns"
  status: "VERIFIED"
---

# email-deliverability-auditor

Audit outbound email DNS exports and HTML templates offline before messages hit spam folders or bounce. Produce a deterministic finding inventory across SPF, DKIM, DMARC, headers, and HTML structure, then prescribe minimal, reversible remediations ordered by severity.

## Inputs Expected

- Target file or directory path (`<target>`) containing DNS record exports (`.json`, `.txt`, `.zone`, `.yaml`, `.yml`) and/or email templates (`.html`, `.htm`).
- Optional message classification (`transactional`, `marketing`, or `auto`) indicating whether unsubscribe headers and links are mandatory.
- Optional raw DNS TXT snippets, email headers, or HTML markup pasted inline when local script execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: enumerate target DNS export files and HTML email templates without mutating files.
- `read_target`: inspect SPF/DKIM/DMARC records, header metadata, subject lines, and HTML template markup.
- `run_verifier`: execute `scripts/audit_email_deliverability.py` offline in `--dry-run` or strict mode to collect deterministic findings.
- `propose_diff`: emit minimal DNS TXT record fixes, header additions, and HTML template patches without publishing live DNS changes.
- `verify_state`: confirm raw verifier JSON output, DNS lookup counts, and post-edit re-audit results on disk.
- `emit_report`: output a prioritized deliverability verdict (`PASS`, `NEEDS-FIXES`, `BLOCKED`) with exact severities and remediations.

## Execution Protocol

1. Load `references/email-deliverability-checklist.md` for the `CRITICAL` / `MODERATE` / `MINOR` severity taxonomy, SPF lookup budget rules, DMARC ramp-up guidance, HTML client constraints, and unsubscribe compliance rules.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_email_deliverability.py <target> --dry-run --format json`
   - Pass `--message-type marketing` or `--message-type transactional` when message intent cannot be inferred from filenames or metadata (default: `auto`).
   - To enforce a non-zero exit gate on `CRITICAL` deliverability blockers in CI, re-run without `--dry-run`: `python scripts/audit_email_deliverability.py <target> --format json`.
3. Verify DNS authentication exports via `read_target`:
   - **SPF:** Confirm a single `v=spf1` record exists, reject `+all` or bare `all`, count every DNS-querying mechanism (`include`, `a`, `mx`, `ptr`, `exists`, `redirect=`) against the 10-lookup RFC 7208 ceiling, and flag deprecated `ptr`.
   - **DMARC:** Confirm a `v=DMARC1` record exists; flag `p=none` without `rua=` as `CRITICAL`, `p=none` with `rua=` as `MODERATE` (monitor-only), and `p=quarantine`/`p=reject` lacking `rua=` as `MINOR`.
   - **DKIM:** Confirm at least one selector/record (`v=DKIM1` or `._domainkey`) is configured and non-revoked (non-empty `p=` key material).
4. Review email headers and HTML templates:
   - Flag `<script>`, `<iframe>`, and `<form>` tags as `CRITICAL` client-blocked markup.
   - Require `List-Unsubscribe` header (and visible unsubscribe link) on marketing/newsletter emails; recommend `List-Unsubscribe-Post: List-Unsubscribe=One-Click`.
   - Flag image-only HTML emails lacking meaningful text body and check `<img>` tags for `alt`, `width`, and `height`.
   - Flag spam-trigger subject patterns (all-caps shouting, repeated punctuation/currency symbols, bait phrases).
5. Propose minimal, staged fixes via `propose_diff`: flatten SPF safely, deploy DMARC reporting before enforcing `p=quarantine`/`p=reject`, add DKIM selector rotation guidance, and patch HTML/header issues. Never claim live DNS propagation without external verification.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt remediation diffs instead of guessing when:

1. **Missing or ambiguous target**: No DNS export, header block, HTML template, or workspace path is supplied.
2. **Live DNS cutover risk**: Switching DMARC directly from missing/`p=none` to `p=reject` or deleting active SPF `include:` entries without aggregate `rua=` traffic evidence risks blocking legitimate mail.
3. **Abuse or spam-evasion request**: Requests asking to write cold-outreach spam bots, rotate throwaway domains to evade filters, spoof `From:` domains, or strip mandatory unsubscribe controls from marketing mail.
4. **Multi-provider SPF ownership unknown**: Reaching `> 10` SPF lookups when third-party sender ownership is undocumented requires owner confirmation before removing any `include:`.
5. **State drift after compaction**: During multi-template audits or after context compaction, stop before issuing new patches until state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/email-deliverability-checklist.md` manually against the pasted DNS records, headers, and HTML markup, print `python scripts/audit_email_deliverability.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large export or small context window:** Audit one domain or template per pass and emit compact lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <relpath> | FIX: <minimal action>`
- **Post-compaction re-anchoring:** After compaction or lost session state, re-anchor via `read_target` on the target DNS export, template files, and latest verifier JSON output, then confirm active findings via `verify_state` before proposing further edits.

## Output Contract

```markdown
## Email Deliverability Audit - <target>

### Verdict & Summary
- Verdict: `PASS` | `NEEDS-FIXES` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | dns_files=<n> | html_files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Path | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Staged Remediation Plan
1. **Authentication blockers (DNS)**: SPF, DMARC, and DKIM fixes (stage reporting before enforcement).
2. **Client-blocked HTML & accessibility**: remove unsafe tags, add plain-text fallback and image attributes.
3. **Headers & unsubscribe hygiene**: add `List-Unsubscribe`, one-click header, and clean subject lines.
4. **Verification**: re-run `audit_email_deliverability.py` offline, then confirm live DNS propagation separately.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified live sender inventory, or skipped checks.
```

## Gotchas

- Bare `all` at the end of an SPF record is equivalent to `+all` and authorizes the entire internet to spoof your domain.
- Nested `include:` records count toward the RFC 7208 10-lookup limit even when you only see 3-4 direct includes in a local export; flag near-limit records early.
- Adding `p=reject` on day one without `rua=` telemetry frequently drops valid CRM, billing, or support mail.
- Transactional receipts do not require marketing unsubscribe links, but newsletters and promotional campaigns require both `List-Unsubscribe` and a visible body link.
- Web HTML habits (`<script>`, `<form>`, `<iframe>`, image-only banners) silently break rendering or trigger spam filters across desktop and webmail clients.
