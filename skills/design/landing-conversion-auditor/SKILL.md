---
name: landing-conversion-auditor
description: Audit SaaS, indie product, and waitlist landing pages (.html, .css) for conversion architecture including a single clear above-the-fold H1 value proposition and primary CTA, concrete proof elements (demo, screenshot, verifiable claim), low-friction form field counts (<= 4 ideal), clear social and trust signals without dark patterns, and zero placeholder copy or broken CTA links. Use when reviewing product landing pages, waitlist pages, or signup flows before launch. Do not use for writing Show HN launch posts, editing long-form philosophical prose, auditing backend payment webhook HMAC signatures, or designing geometric SVG brand logos.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "landing,conversion,cro,cta,waitlist,saas,copy-audit"
  status: "VERIFIED"
---

# landing-conversion-auditor

Audit SaaS, indie product, and waitlist landing pages (`.html`, `.css`) for conversion clarity, friction, trust integrity, and broken call-to-action paths. Combine deterministic HTML parsing with qualitative evaluation of value-proposition sharpness, proof elements, and ethical persuasion.

## Inputs Expected

- Target HTML (and optional CSS) landing page file(s) or directory (`<target>`).
- Optional `--max-form-fields <int>` threshold (default `5` required inputs flagged as `MODERATE`; `<= 4` fields recommended for lead/waitlist forms).
- Optional page goal (waitlist signup, free trial, demo booking, or direct purchase).

## Abstract Capability Contract

- `list_workspace`: locate landing page HTML and companion CSS files while skipping dependency caches.
- `read_target`: inspect headline hierarchy, hero CTA wiring, proof sections, form inputs, metadata, and visible copy read-only.
- `run_verifier`: execute `scripts/audit_landing_conversion.py` in `--dry-run` or strict mode for deterministic HTML checks.
- `verify_state`: confirm exact `file:line` findings, raw verifier JSON telemetry, and exit codes before issuing a verdict.
- `emit_report`: emit a prioritized conversion audit verdict (`READY`, `NEEDS-FIX`, `BLOCKED`) with minimal, copy-ready improvements.

## Execution Protocol

1. Load `references/landing-conversion-rubric.md` for above-the-fold clarity standards, proof hierarchy, form-friction ceilings, dark-pattern bans, and severity codes.
2. Run the deterministic HTML verifier first via `run_verifier`:
   - `python scripts/audit_landing_conversion.py <target> --dry-run --format json`
   - Pass `--max-form-fields <int>` (default `5`) or `--ignore <csv>` only when page requirements justify different limits.
   - To enforce a non-zero exit gate on `CRITICAL` findings, re-run without `--dry-run`: `python scripts/audit_landing_conversion.py <target> --format json`.
3. Evaluate deterministic findings:
   - **H1 structure (`CRITICAL`)**: enforce exactly one clear `<h1>` (`MISSING_H1` or `MULTIPLE_H1`).
   - **Hero primary CTA (`CRITICAL`)**: confirm at least one actionable `<a href="...">` or enabled `<button>` exists in the hero/above-the-fold region (`MISSING_HERO_CTA`).
   - **Broken or placeholder CTA links (`CRITICAL`)**: flag empty `href=""`, bare `href="#"`, and `javascript:void(0)` links (`BROKEN_OR_PLACEHOLDER_CTA_HREF`).
   - **Placeholder copy (`CRITICAL`)**: flag `Lorem ipsum`, `TBD`, `Coming soon`, and unfinished copy tokens (`PLACEHOLDER_COPY`).
   - **Form friction (`MODERATE`)**: flag lead/signup `<form>` elements with `> 5` required inputs (`BLOATED_FORM_FIELDS`); recommend `<= 4` fields for waitlists and trials.
   - **Metadata & proof imagery (`MODERATE`)**: flag missing/empty `<title>` (`MISSING_TITLE`), `<meta name="description">` (`MISSING_META_DESCRIPTION`), and hero/proof `<img>` missing `alt` (`HERO_IMG_MISSING_ALT`).
4. Review qualitative conversion architecture via `read_target`:
   - Check that the hero states who it serves, what problem it solves, and the next action without vague buzzwords.
   - Confirm concrete proof elements exist (interactive demo, annotated screenshot, benchmark, or verifiable customer quote) rather than unattributed star badges or fake scarcity timers.
   - Flag dark patterns (pre-checked marketing consent boxes, confirmshaming decline links, fabricated countdowns).
5. Keep the audit read-only; propose concrete, minimal HTML/copy diffs without modifying project files unless requested.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt fabricated critiques instead of guessing when:

1. **No landing page source supplied**: No `.html` file, directory path, or markup snippet is provided to audit.
2. **No fabricated conversion metrics**: Never claim specific uplift percentages, bounce-rate drops, or A/B test winners from static HTML alone.
3. **Unrequested mutations or deceptive patterns**: Never add fake testimonials, fabricated scarcity countdowns, hidden opt-ins, or unverified revenue claims.
4. **Out-of-scope requests**: Requests to write Show HN launch posts, edit philosophical essays, audit webhook HMAC signatures, or draw geometric SVG logos belong to other workflows.
5. **Post-compaction drift**: After compaction during a multi-page audit, stop before issuing the final verdict until page findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/landing-conversion-rubric.md` manually against the provided HTML, print `python scripts/audit_landing_conversion.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or oversized HTML:** Audit one page section per pass (`head`, `hero`, `proof`, `forms`, `footer`) and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <file:line> | ISSUE: <short text> | FIX: <minimal fix>`
- **Post-compaction re-anchoring:** After compaction during a multi-page audit, re-anchor via `read_target` on the target HTML hero/forms and the latest saved verifier JSON output on disk before summarizing final counts.

## Output Contract

```markdown
## Landing Conversion Audit - <target>

### Verdict & Summary
- Verdict: `READY` | `NEEDS-FIX` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `pages=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Proof & Trust Review
- Above-the-fold clarity, concrete proof presence, dark-pattern check, and form-friction recommendation (`<= 4` fields ideal).

### Escalations & Gaps
- Any `[ESCALATE]` items, skipped files, or runtime analytics checks (above-the-fold viewport crop, live CTA destination).
```

## Gotchas

- Multiple `<h1>` tags commonly come from wrapping the brand logo in `<h1>` inside `<header>` alongside the hero headline; keep the logo in `<a>` or `<span>`.
- Valid in-page anchor CTAs like `href="#pricing"` or `href="#waitlist"` work cleanly and should not be flagged as broken; only bare `#`, empty `""`, or `javascript:` URLs are defects.
- A `<nav>` "Log in" button alone does not satisfy the hero primary CTA requirement when the hero itself lacks an action link or button.
- Decorative background shapes may use `alt=""` with `aria-hidden="true"` or `role="presentation"`, whereas hero screenshots and proof images need descriptive `alt` text.
- Asking for company size, phone number, role, and address on an early waitlist form creates avoidable abandonment; defer enrichment until after signup.
