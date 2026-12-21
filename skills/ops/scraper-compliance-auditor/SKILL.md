---
name: scraper-compliance-auditor
description: Audit web scraping and crawling scripts (.py, .js, .ts) for ethical compliance, resilience, and anti-abuse engineering including robots.txt awareness, request timeouts, rate limiting and backoff on retry loops, TLS verification, identifying User-Agent headers, and checkpointed output storage. Use when reviewing crawlers, fetch loops, or scraper PRs before production runs. Do not use for bypassing CAPTCHAs or paywalls (strictly prohibited), auditing SQL ETL database jobs, auditing frontend WCAG accessibility, or scanning for leaked cloud keys.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "scraping,crawling,compliance,robots-txt,rate-limiting,resilience"
  status: "VERIFIED"
---

# scraper-compliance-auditor

Audit web scraping and crawling scripts (`.py`, `.js`, `.ts`) so automated fetches respect target servers, verify TLS certificates, apply bounded timeouts and pacing, identify themselves transparently, and persist progress safely without duplicating load.

## Inputs Expected

- Target scraper file or directory path (`<target>`), containing `.py`, `.js`, `.ts`, `.mjs`, or `.cjs` code.
- Optional crawl context: intended target domains, expected request rate ceiling, and confirmation of authorization or terms review.
- Optional code snippet pasted inline when local verifier execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: enumerate candidate crawler files in `<target>` while skipping caches, dependencies, and build outputs.
- `read_target`: inspect HTTP client calls, loop structures, retry logic, header definitions, TLS options, and output writers.
- `search_corpus`: locate shared HTTP session helpers, `robots.txt` parsers, rate limiters, and checkpoint stores across the project.
- `run_verifier`: execute `scripts/audit_scraper_compliance.py` in `--dry-run` or strict mode to collect deterministic findings.
- `propose_diff`: emit minimal, targeted hardening patches (timeouts, backoff, `robots.txt` checks, identifying `User-Agent`, checkpointing).
- `verify_state`: re-run the verifier after remediation and confirm raw JSON findings match disk state.
- `emit_report`: output a prioritized compliance verdict (`COMPLIANT`, `NEEDS-REMEDIATION`, `BLOCKED`) with line-referenced fixes.

## Execution Protocol

1. Load `references/scraper-compliance-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, timeout/backoff baselines, identifying `User-Agent` guidance, and checkpointing patterns.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_scraper_compliance.py <target> --dry-run --format json`
   - Pass `--ignore <csv>` only when custom generated or fixture directories should be skipped.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or local checks, re-run without `--dry-run`: `python scripts/audit_scraper_compliance.py <target> --format json`.
3. Verify critical safety boundaries via `read_target`:
   - Confirm zero TLS verification bypasses (`verify=False`, `rejectUnauthorized: false`, `CERT_NONE`).
   - Confirm zero CAPTCHA, paywall, or anti-bot bypass tooling or solver integrations.
   - Confirm every HTTP call inside a loop sets an explicit, finite timeout.
4. Review anti-abuse pacing and transparency:
   - Check that fetch and retry loops enforce bounded sleep, token-bucket throttling, or exponential backoff honoring `Retry-After`.
   - Check for an identifying `User-Agent` containing application name and contact endpoint instead of missing or deceptive browser-only strings.
   - Check for `robots.txt` parsing (`urllib.robotparser`, `robots-parser`) before crawling new host paths.
5. Inspect output durability via `search_corpus` and `read_target`:
   - Flag hardcoded output overwrites in crawler scripts lacking checkpoint/resume tracking, deduplication, or atomic writes.
6. Emit prioritized remediations, keeping changes minimal and leaving unrelated application logic untouched.

## STOP and Escalation Rules

Emit `[ESCALATE]` and refuse to assist with bypass or unsafe deployment when:

1. **CAPTCHA, paywall, or anti-bot bypass request**: Never write, tune, keep, or recommend solvers, stealth drivers, fingerprint spoofing, or paywall workarounds. Stop immediately and direct the user to obtain authorized API access or explicit permission.
2. **Missing or ambiguous target**: No file path, directory, or code snippet was supplied, or `<target>` does not exist.
3. **Unresolved TLS verification disablement**: Never silently leave `verify=False` or `rejectUnauthorized: false` active against production hosts; require fixing the CA bundle or escalating for explicit local-only justification.
4. **Unbounded hammering / missing authorization**: When a script crawls external hosts at high concurrency with zero rate limit, timeout, or `robots.txt` check, block production rollout until pacing and terms compliance are confirmed.
5. **Multi-file audit drift**: During multi-file remediation or after context compaction, stop before proposing further patches until verifier state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/scraper-compliance-rules.md` manually against the supplied code, print `python scripts/audit_scraper_compliance.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large crawler repository or small context window:** Audit one crawler module per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <path:line> | FIX: <minimal safe action>`
- **Post-compaction re-anchoring:** After compaction or lost session state during remediation, re-anchor via `read_target` on the active crawler files and latest verifier JSON output on disk, and re-run `verify_state` before emitting further edits.

## Output Contract

```markdown
## Scraper Compliance Audit - <target>

### Verdict & Summary
- Verdict: `COMPLIANT` | `NEEDS-REMEDIATION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | http_files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Immediate blockers**: remove anti-bot/bypass code, restore TLS verification, add finite timeouts.
2. **Pacing & transparency**: add bounded rate limit/backoff, `Retry-After` handling, `robots.txt` guard, identifying `User-Agent`.
3. **Durability**: add checkpointing or atomic append/resume state before re-running crawls.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified external helper modules, or manual terms-of-service checks.
```

## Gotchas

- Setting a timeout on a single startup request while omitting it inside a pagination or retry loop still risks hung workers.
- Spoofing a desktop browser `User-Agent` without identifying your bot can violate site policies and hinder incident contact; prefer a descriptive bot string with a contact URL or email.
- Respecting `robots.txt` is necessary baseline hygiene, not a substitute for checking Terms of Service or copyright restrictions.
- Static checks cannot see rate limiters hidden in external reverse proxies or schedulers; confirm shared wrappers via `search_corpus` before downgrading a finding.
