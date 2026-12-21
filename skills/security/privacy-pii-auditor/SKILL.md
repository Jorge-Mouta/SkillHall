---
name: privacy-pii-auditor
description: Audit application logs, API response serializers, analytics events, and client storage (.py, .js, .ts, .json, .log) for unredacted PII exposure including emails, SSNs, phone numbers, credit card PANs, street addresses, raw user tokens, and passwords in logs, localStorage, or URL query strings, plus GDPR and privacy minimization gaps. Use when reviewing logging pipelines, telemetry events, browser storage, response DTOs, or sample log exports for PII leakage. Do not use for scanning source code for cloud API secrets or PEM keys, reviewing RBAC/IDOR route permissions, auditing SQL database migrations, or drafting legal privacy policies.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "privacy,pii,gdpr,logging,redaction,analytics,security"
  status: "VERIFIED"
---

# privacy-pii-auditor

Audit logs, serializers, analytics events, and client storage to prevent unredacted personally identifiable information (PII) and sensitive user credentials from leaking across telemetry, URLs, or browser storage. Always redact matched values in reports and enforce strict data minimization defaults.

## Inputs Expected

- Target file or directory containing code, serializers, analytics helpers, JSON payloads, or log exports (`<target-path>`).
- Optional ignore list (`--ignore`) for excluding vendor directories, build caches, or unrelated assets.
- Optional privacy scope (for example GDPR minimization, retention windows, or regional identifiers).

## Abstract Capability Contract

- `list_workspace`: enumerate target source, config, JSON, and log files (`.py`, `.js`, `.jsx`, `.ts`, `.tsx`, `.mjs`, `.cjs`, `.json`, `.log`) without mutating them.
- `read_target`: inspect flagged logging calls, URL builders, storage writes, serializer DTOs, and analytics event payloads.
- `search_corpus`: trace shared logger formatters, telemetry wrappers, and response serializers across callers to measure spread.
- `run_verifier`: execute `scripts/audit_privacy_pii.py` in `--dry-run` or gating mode to collect deterministic redacted findings.
- `propose_diff`: emit minimal privacy-safe changes (field allowlists, structured redaction, header/POST transport instead of query strings, opaque analytics IDs).
- `verify_state`: re-run the static auditor after edits and confirm zero remaining `CRITICAL` PII exposures on disk.
- `emit_report`: output a redacted privacy verdict (`CLEAN`, `PII-EXPOSED`, `BLOCKED`) with containment and minimization steps.

## Execution Protocol

1. Load `references/privacy-pii-rules.md` for PII classification tiers, redaction formatting rules, query-string and storage risks, analytics minimization standards, and GDPR data-handling checks.
2. Run the deterministic read-only auditor first via `run_verifier`:
   - `python scripts/audit_privacy_pii.py <target-path> --dry-run --format json`
   - Pass `--ignore <csv>` only when excluding generated outputs or out-of-scope directories.
   - To enforce a non-zero exit gate on `CRITICAL` PII leaks in CI or pre-push checks, re-run without `--dry-run`: `python scripts/audit_privacy_pii.py <target-path> --format json`.
3. Enforce strict redaction discipline on every finding:
   - Report only redacted previews (for example `a***@domain.com`, `***-**-1234`, `****-****-****-1234`) and never echo full raw emails, SSNs, PANs, phone numbers, or passwords.
4. Review high-risk exposure surfaces via `read_target`:
   - **Logs & console output:** flag raw passwords, tokens, SSNs, and card PANs (`CRITICAL`), plus emails, phone numbers, dates of birth, and street addresses (`MODERATE`).
   - **URL query strings:** flag auth tokens, passwords, SSNs, emails, or card fields placed in query parameters because URLs persist in proxies, referer headers, and access logs.
   - **Client storage & analytics:** flag tokens or PII written to `localStorage`/`sessionStorage` and raw user PII forwarded to analytics `track()` or `identify()` calls.
   - **Sample logs & JSON outputs:** flag raw email, SSN, and Luhn-valid card PAN literals (`CRITICAL`).
5. Check API response serializers for over-broad object dumping (returning full user/ORM records instead of explicit allowlisted DTO fields) and note GDPR minimization gaps.
6. Check shared logger or telemetry wrappers via `search_corpus` to prevent fixing one call site while leaving identical leaks active across sibling services.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt release/export recommendations instead of guessing when:

1. **Missing or unreadable target**: No file path, snippet, log sample, or target directory is provided, or the path does not exist.
2. **Confirmed `CRITICAL` PII exposure in logs, URLs, or shared outputs**: Unredacted SSNs, Luhn-valid payment cards, raw passwords/tokens, or bulk customer emails appear in logs, JSON exports, or query strings. Halt sharing/publishing and trigger containment and retention purge review.
3. **Request to echo raw PII or disable redaction**: Never print unredacted sensitive literals, weaken redaction helpers, or suppress `CRITICAL` findings just to pass CI.
4. **Incident notification or deletion authority needed**: Do not delete production log archives or make legal GDPR breach-notification determinations autonomously; escalate to privacy/security owners.
5. **Multi-step remediation drift**: After context compaction or multi-file remediation, stop before issuing a `CLEAN` verdict until modified files are re-anchored from disk and the auditor is re-run.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <redacted refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/privacy-pii-rules.md` manually against the supplied files or log samples, print `python scripts/audit_privacy_pii.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large log bundle:** Scan one service or log shard per pass and emit plain redacted lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | RULE: <id> | LOC: <relpath:line> | PREVIEW: <redacted> | ACTION: <minimal fix>`
- **Post-compaction re-anchoring:** After compaction or interrupted edits, re-anchor via `read_target` on modified serializers, logger filters, and analytics helpers, then run `verify_state` with `scripts/audit_privacy_pii.py <target-path> --dry-run --format json` before closing the review.

## Output Contract

```markdown
## Privacy & PII Audit - <target>

### Verdict & Summary
- Verdict: `CLEAN` | `PII-EXPOSED` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files_scanned=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings (Redacted Only)
| Severity | Rule | Location | Redacted Preview | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Containment & Minimization Plan
1. **Immediate containment**: restrict access to exposed log exports/URLs and rotate any logged user tokens or passwords.
2. **Code & serializer fixes**: enforce logger redaction filters, move sensitive inputs out of query strings, replace browser storage with `HttpOnly` cookies, and apply explicit DTO field allowlists.
3. **Analytics hygiene**: replace raw PII traits with opaque pseudonymous user IDs.
4. **Gate verification**: re-run the auditor without `--dry-run` in CI before release.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified downstream log sinks, or retention-purge decisions awaiting owner approval.
```

## Gotchas

- Logging an entire `request.body` or ORM user object leaks future sensitive columns automatically even if today's fields look harmless—use explicit field allowlists.
- Putting an email or reset token in a URL query string leaks it to browser history, proxy logs, CDN access logs, and outbound `Referer` headers even over HTTPS.
- `localStorage` and `sessionStorage` are readable by any script executing in the origin (including XSS payloads and compromised third-party tags); prefer `HttpOnly`, `Secure`, `SameSite` cookies for session credentials.
- Forwarding raw emails or phone numbers to third-party analytics `track()` events spreads PII into external processors outside your primary deletion and GDPR erasure pipelines.
