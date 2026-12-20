---
name: ux-accessibility-auditor
description: Audit web interfaces for visual hierarchy defects, WCAG color contrast failures, responsive mobile horizontal overflow, keyboard navigation gaps, ARIA semantics errors, modal or drawer ergonomics, and cognitive clutter with file and line evidence. Use when reviewing static or client-rendered UI layouts, forms, dialogs, or stylesheets for usability and accessibility compliance. Do not use for designing logos, writing backend servers, or auditing server-side SQL security.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "ux,accessibility,wcag,contrast,responsive,keyboard,aria"
  status: "VERIFIED"
---

# ux-accessibility-auditor

Audit web interfaces for accessibility compliance, responsive integrity,
keyboard operability, and visual clarity. Ground every finding in exact file
paths, line ranges, selectors, and reproducible evidence.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Target UI files (HTML templates, stylesheets, client scripts, or rendered views).
- Target viewport widths (at minimum desktop `1280px` and mobile `360px`/`390px`).
- Target conformance bar (default: WCAG 2.1 AA — `4.5:1` normal text, `3.0:1` large text and UI components).
- Optional brand tokens or existing design-system constraints that must be preserved.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate templates, stylesheets, scripts, and UI assets in scope.
- `read_target`: inspect exact markup, style rules, and event handlers with line numbers.
- `search_corpus`: locate color tokens, interactive controls, ARIA attributes, modals, and media queries.
- `check_ref`: verify contrast ratios, heading order, and ARIA role/attribute validity against WCAG rules.
- `propose_diff`: suggest minimal remediation patches preserving existing design tokens.
- `run_verifier`: execute automated accessibility, layout, or lint checks and capture raw logs.
- `verify_state`: assert zero unresolved blockers and confirm no horizontal overflow or trapped focus.
- `emit_report`: deliver the structured audit report with severity and evidence.

Degraded fallback: if rendered browser checks are unavailable, perform static
markup and stylesheet inspection, mark viewport/focus checks `[STATIC-ONLY]`, and
print exact manual keyboard and mobile verification steps.

## Execution Protocol

1. Map templates, stylesheets, and client scripts via `list_workspace` before
   flagging defects; inspect shared tokens and breakpoints via `search_corpus`.
2. Audit visual hierarchy and cognitive clutter: verify single `h1`, monotonic
   heading levels, clear primary action, consistent spacing scale, and scannable
   density without competing badges or walls of text.
3. Verify WCAG color contrast across normal text (`>= 4.5:1`), large text and UI
   controls (`>= 3.0:1`), and hover, active, disabled, and focus-visible states
   on both light and dark themes when present.
4. Check responsive mobile layouts for horizontal overflow (`scrollWidth <= clientWidth`),
   fixed pixel widths, unwrapped long tokens, truncated tables, and tap targets
   below `44x44px` on touch viewports.
5. Audit keyboard navigation: confirm logical `Tab` order, visible focus rings
   (never stripped without replacement), `Escape` dismissal, arrow-key support
   in composite widgets, and skip-to-content links.
6. Audit modal and drawer ergonomics: require focus entry on open, cyclic focus
   containment while open, focus restoration to the triggering control on close,
   and inert/hidden background scrolling.
7. Check ARIA semantics: prefer native elements (`button`, `a`, `nav`, `dialog`);
   ensure icon-only controls carry accessible names, form inputs link labels,
   live regions announce dynamic updates, and landmarks are unique.
8. Record every defect with `file:line`, observed behavior, violated rule,
   severity (`[BLOCKER-A11Y]`, `[MAJOR-UX]`, `[MINOR-UX]`), and minimal fix via
   `propose_diff` when remediation is requested.

## STOP and Escalation Rules

- `STOP` if no UI source files, templates, or rendered outputs are provided in scope.
- `STOP` if a requested change would remove keyboard focus outlines or suppress
  ARIA labels to satisfy a purely cosmetic preference.
- `STOP` if contrast or layout sign-off is requested without inspecting both
  foreground/background pairs or mobile viewport breakpoints.
- `ESCALATE` if third-party embedded widgets block keyboard exit or violate AA
  contrast and cannot be styled within owned paths.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## UX and accessibility audit

### Scope and viewports
- Files inspected, conformance target, and viewports checked

### Findings
| ID | Severity | Rule / Area | File:Line | Evidence | Minimal fix |
|---|---|---|---|---|---|

### Keyboard and modal checklist
- Tab order / focus-visible / Escape / focus containment / focus return

### Verification evidence
- Automated check command and raw result, or `[STATIC-ONLY]`

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If headless rendering or DOM computation is unavailable, run static contrast
  and CSS inspection and tag runtime assertions `[STATIC-ONLY]`.
- If computed color inheritance cannot be resolved statically, flag the token
  pair `[UNCERTAIN]` with the exact selector rather than guessing pass/fail.
- If compact table rendering fails on a small tier, emit tagged lines:
  `FINDING: <id> | SEV: <sev> | LOC: <file:line> | RULE: <rule> | FIX: <fix>`

## Promotion Gate

`[UNVALIDATED-DRAFT]` may not be removed until all of the following hold:

- static lint passes with 0 blockers
- trigger suite meets Gate 2 cardinality and 0.90 validation thresholds
- at least 3 repeat runs pass on deterministic graders
- at least 2 held-out fixtures and 1 regression fixture pass
- zero `[BLOCKER-STATIC]`, `[BLOCKER-PORTABILITY]`, `[BLOCKER-SECURITY]`, or
  `[BLOCKER-DRIFT]` findings

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/missing-focus-trap.md`
- `fixtures/low-contrast-overflow.md`
- `fixtures/unlabeled-controls.md`
- `fixtures/expected.json`
