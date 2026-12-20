---
name: wcag-a11y-auditor
description: Use this skill to audit actual HTML pages, templates, and UI component source files against WCAG 2.2 Level A and AA accessibility criteria including semantic landmarks, heading order, form labels, alt text, ARIA misuse, and keyboard focus hygiene. Trigger when reviewing web interfaces for accessibility compliance before launch. Do not use for general brand styling, SEO canonical audits, or backend security reviews.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "accessibility,wcag,a11y,html-audit,aria"
  status: "VERIFIED"
---

# wcag-a11y-auditor

Audit actual HTML templates, components, and CSS stylesheets against WCAG 2.2 Level A/AA criteria—separating statically verifiable DOM failures from runtime browser/screen-reader checks.

## Inputs Expected

- Target HTML, template, component, or CSS files (`read_target`).
- Target conformance level (`A` or `AA`, defaulting to `AA`).

## Abstract Capability Contract

- `read_target`: inspect actual markup and CSS files read-only.
- `run_verifier`: execute `scripts/audit_html_a11y.py` for deterministic DOM and CSS accessibility checks.
- `verify_state`: confirm exact file:line citations and verifier exit codes.
- `emit_report`: emit WCAG-mapped findings with exact markup/CSS fixes and runtime-only test items.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of auditing an imagined UI when:

1. **No markup or component source supplied**: Refuse to fabricate an accessibility audit from a vague feature description alone.
2. **Static vs. runtime honesty**: Static HTML inspection cannot prove computed color contrast over dynamic themes, live focus order across JS modals, or screen-reader announcements—list those under `Needs Runtime Browser Check`.
3. **Read-only audit**: Do not modify source files unless explicitly requested in a follow-up edit pass.

## Execution Protocol

1. Load `references/wcag-22-checklist.md` for criterion IDs (`1.1.1`, `1.3.1`, `2.1.1`, `2.4.7`, `3.1.1`, `4.1.2`).
2. Run `python scripts/audit_html_a11y.py <target-dir> --format json` via `run_verifier`.
3. Inspect markup and CSS for concrete violations:
   - `CRITICAL` (blocks assistive tech / keyboard users): `<img>` missing `alt`, icon-only `<button>` or `<a>` with no accessible name, clickable `<div>`/`<span>` without keyboard role/tabindex, `<input>` missing label, `outline: none` with no `:focus-visible` replacement.
   - `MODERATE`: missing `<html lang>`, skipped heading levels (`<h1>` -> `<h3>`), missing `<main>` landmark, generic link text (`click here`).
   - `MINOR`: redundant ARIA roles on native semantic elements.
4. Map every finding to its exact WCAG 2.2 criterion, `file:line`, and minimal HTML/CSS replacement.

## Degraded-Mode Fallbacks

- **No local script execution:** Audit HTML/CSS manually against `references/wcag-22-checklist.md`, print `python scripts/audit_html_a11y.py <target-dir> --format json`, and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Audit one template per pass: `SEV: <CRITICAL|MODERATE|MINOR> | WCAG: <id> | LOC: <file:line> | ISSUE: <text> | FIX: <markup>`.

## Output Contract

```markdown
## WCAG 2.2 Accessibility Audit

### Scope & Verification
- Target level: `WCAG 2.2 AA`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`

### Findings
| Severity | WCAG Criterion | Location | Defect | Minimal Fix |
| :--- | :--- | :--- | :--- | :--- |

### Needs Runtime Browser Check
- ...
```

## Gotchas

- `placeholder` is NOT a valid accessible label for `<input>` (WCAG 1.3.1 / 3.3.2).
- Decorative images should use `alt=""`, not omit the `alt` attribute altogether.
