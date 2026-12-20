---
name: visual-browser-auditor
description: Audit rendered web pages in a real headless browser across desktop (1440x900) and mobile (390x844) viewports in dark and light themes, verifying core interactions, console and page error absence, horizontal overflow, broken images, font loading, and basic accessibility attributes from a visual-audit-receipt.json artifact. Do not use for unit-testing backend logic, writing CSS from scratch without a rendered page, or static-only code formatting.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "visual-qa,browser,screenshots,responsive,overflow,accessibility"
  status: "VERIFIED"
---

# visual-browser-auditor

Inspect rendered web interfaces by serving `_site/` locally through
`tools/visual_audit.py`, capturing dark and light screenshots across desktop
(`1440x900`) and mobile (`390x844`) viewports, testing core interactions, and
validating `visual-audit-receipt.json` with the bundled offline script.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the promotion gate passes.

## Inputs Expected

- Built static site directory (default: `_site/`).
- Output directory for screenshots and `visual-audit-receipt.json` (default: `scratch/visual-audit/`).
- Required viewports (default: `1440x900,390x844`) and themes (default: `dark,light`).
- Optional CSS or template files in scope when applying fixes and re-capturing.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `read_target`: inspect `visual-audit-receipt.json`, screenshots, and stylesheets tied to reported defects.
- `propose_diff`: prepare minimal, targeted CSS or markup patches for verified visual defects.
- `run_verifier`: invoke `tools/visual_audit.py` to capture the site and run `scripts/audit_rendered_report.py --receipt <path> --format json`.
- `verify_state`: confirm zero console errors, zero page errors, zero horizontal overflow, zero broken images, zero failed fonts, and zero missing accessibility attributes after re-capture.
- `emit_report`: output the structured visual audit report with exact fix table and receipt evidence.

## Execution Protocol

1. Plan or execute local capture against `_site/` via `run_verifier`:
   - Preview matrix first when unsure: `python tools/visual_audit.py --site-dir _site --out-dir scratch/visual-audit --viewports 1440x900,390x844 --themes dark,light --dry-run`.
   - Run live capture to serve `_site/` on `127.0.0.1`, render every `(viewport, theme)` pair (`1440x900`, `390x844` x `dark`, `light`), and exercise core interactions: search input, view toggle, modal open and tabs, and drawer open/close.
2. Validate the generated receipt offline with the bundled validator:
   `python skills/design/visual-browser-auditor/scripts/audit_rendered_report.py --receipt scratch/visual-audit/visual-audit-receipt.json --require-themes dark,light --require-viewports 1440x900,390x844 --format json`
   - To inspect the validation plan without a receipt yet, run:
     `python skills/design/visual-browser-auditor/scripts/audit_rendered_report.py --dry-run --format json`
3. Inspect the JSON report and screenshots via `read_target`. Check every capture for:
   - `console_errors` empty and `page_errors` empty.
   - `horizontal_overflow` false (`scroll_width <= client_width`).
   - `broken_images == 0` and `failed_fonts == 0`.
   - `missing_aria_or_alt == 0` (images have `alt`, icon-only buttons have `aria-label`).
   - Interaction checks (`search`, `view_toggle`, `modal_tabs`, `drawer`) did not throw errors or trigger overflow.
4. For every defect found, document the exact selector, severity (`[BLOCKER-RUNTIME]`, `[BLOCKER-LAYOUT]`, `[BLOCKER-ASSET]`, `[BLOCKER-A11Y]`, `[MAJOR-VISUAL]`), and minimal CSS or markup fix via `propose_diff`.
5. After applying any fix, re-run capture and `scripts/audit_rendered_report.py --receipt <path> --format json` to prove the defect is resolved via `verify_state`. Never mark a fix verified without a fresh passing receipt.

## STOP and Escalation Rules

- `STOP` immediately if `visual-audit-receipt.json` shows `console_errors`, `page_errors`, or `horizontal_overflow` without an applied and re-verified fix.
- `STOP` and emit `[UNVERIFIED-LOCAL-RUN]` with the exact install command `pip install playwright && python -m playwright install chromium` if the browser runner is unavailable. Never claim visual checks passed without live browser captures.
- `STOP` if `_site/` (or the configured `--site-dir`) does not exist or contains no entry HTML file.
- `ESCALATE` if a third-party font, embedded asset, or external script causes runtime errors outside owned source paths.
- Required escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

Emit the report using this exact structure and defect table columns:

```markdown
## Visual browser audit

### Capture scope
- Site dir, viewports (`1440x900`, `390x844`), themes (`dark`, `light`), receipt path, validator exit status

### Defects
| viewport | component | severity | exact CSS fix |
|---|---|---|---|

### Interaction and asset checks
- search / view toggle / modal tabs / drawer
- console_errors / page_errors / horizontal_overflow / broken_images / failed_fonts / missing_aria_or_alt

### Verification evidence
- `tools/visual_audit.py` and `scripts/audit_rendered_report.py` results, or `[UNVERIFIED-LOCAL-RUN]`

### Escalations
- `[ESCALATE]` lines or `none`

### Next step
- one concrete action (re-capture after fix, install browser runner, or approve)
```

## Degraded-Mode Fallbacks

- **Browser runner missing:** If Playwright is unavailable, record `status: "UNVERIFIED-LOCAL-RUN"` in the receipt, emit `[UNVERIFIED-LOCAL-RUN]` with `pip install playwright && python -m playwright install chromium`, and do not fabricate screenshot findings.
- **Partial interaction selectors:** If a page lacks an optional widget (such as a drawer or view toggle), log that interaction as `skipped` and continue verifying remaining checks.
- **Post-compaction re-anchoring:** After context compaction or interruption, re-read `visual-audit-receipt.json` and re-run `scripts/audit_rendered_report.py --receipt <path> --format json` before quoting any error counts, viewport results, or pass/fail status.
- **Compact output fallback:** If markdown table rendering breaks on a constrained tier, emit tagged lines:
  `DEFECT: <viewport> | COMPONENT: <component> | SEV: <severity> | FIX: <exact CSS fix>`

## Promotion Gate

`[UNVALIDATED-DRAFT]` may not be removed until all of the following hold:

- static lint passes with 0 blockers and 0 warnings
- trigger suite meets Gate 2 cardinality and `0.90` validation thresholds
- at least 3 repeat runs pass on deterministic graders
- at least 2 held-out fixtures and 1 regression fixture pass
- live receipt re-capture demonstrates zero unresolved runtime, overflow, asset, or accessibility blockers

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/console-error-receipt.md`
- `fixtures/mobile-overflow-receipt.md`
- `fixtures/missing-browser-runner.md`
- `fixtures/expected.json`
