---
name: progressive-ux-architect
description: Design and audit progressive disclosure and simple-first UX so web apps and developer tools stay calm for first-time visitors while keeping power-user workflows one click away. Use when simplifying crowded toolbars into layered controls (Essential, On-Demand, Deep), wiring accessible collapsible filter panels with live active-count badges, keeping active filter chips visible when drawers are closed, persisting disclosure state with URL deep-link auto-expand, or adding plain-English comparison guidance for overlapping items. Do not use for designing color palettes or OKLCH token scales, drawing SVG logos, writing backend APIs, or running raw WCAG contrast and screen-reader audits.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "ux,progressive-disclosure,simple-first,onboarding,controls,usability"
  status: "VERIFIED"
---

# progressive-ux-architect

Keep the default screen focused on the primary user goal while preserving full
power-user capability behind predictable, accessible disclosure layers. Never
solve clutter by deleting real functionality; organize complexity across
`Essential -> On-Demand -> Deep`.

## Inputs Expected

- Target HTML templates, client scripts, and stylesheets in scope.
- Primary first-time user goal versus secondary power-user workflows.
- Any URL query parameters, filter facets, view modes, or starter packs that
  participate in client-side state.
- Toolbar density budget (default: `--max-visible-toolbar-controls 8`).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: inventory HTML templates, scripts, and UI state modules.
- `read_target`: inspect toolbar markup, disclosure panels, and state logic.
- `search_corpus`: locate `aria-controls`, `aria-expanded`, `hidden`,
  `URLSearchParams`, and `localStorage` handlers.
- `run_verifier`: run deterministic progressive-disclosure checks via script.
- `propose_diff`: draft minimal markup and state patches inside owned paths.
- `verify_state`: confirm zero `CRITICAL` findings and intact toggle wiring.
- `emit_report`: deliver the structured progressive-UX report and patch plan.

## Execution Protocol

1. **Map layers against the 3-tier budget.** Load
   `references/progressive-disclosure-patterns.md` before proposing changes.
   Classify every control into:
   - **Layer 1 (Default visible):** primary search or action, top-level
     navigation/categories, and scannable results.
   - **Layer 2 (Collapsible panel, e.g. Tools & Filters):** secondary filters,
     sort modes, view switches, copy modes, and starter packs—collapsed
     (`hidden`) by default behind an accessible toggle with a live active-count
     badge when non-default values are active.
   - **Layer 3 (On-demand drawer, modal, or inspector):** detailed specs, audit
     receipts, advanced snippets, and side-by-side comparison guidance.
2. **Audit the default surface deterministically.** Execute via `run_verifier`:
   - `python scripts/audit_progressive_ux.py <target-dir> --dry-run --format json`
   - `python scripts/audit_progressive_ux.py <target-dir> --format json --max-visible-toolbar-controls 8`
   Treat any broken `aria-controls` target or missing `aria-expanded` on a
   disclosure toggle as `CRITICAL`. Treat uncollapsed default panels or
   over-budget toolbars without a disclosure toggle as `MODERATE`.
3. **Verify the active-state visibility invariant.** Active filter chips and a
   clear/reset control must sit *outside* any collapsed Layer 2 container so a
   user never wonders why results are narrowed when the panel is closed.
4. **Enforce state continuity.** Persist the user's manual open/closed
   preference in `localStorage` (wrapped in safe error handling), and
   auto-expand Layer 2 whenever a deep link (`URLSearchParams`) explicitly
   activates a Layer 2 parameter (such as `?view=`, `?tag=`, or `?pack=`).
   Do not let a saved "closed" preference mask an incoming deep-link parameter.
5. **Add decision clarity for overlapping options.** When multiple similar
   items or tools compete in the same domain, render a compact indicator in
   Layer 1 and plain-English "When to choose X vs Y" guidance inside Layer 3.
6. **Verify and re-check.** After applying changes via `propose_diff`, re-run
   `scripts/audit_progressive_ux.py` and confirm zero `CRITICAL` findings via
   `verify_state`.

## STOP and Escalation Rules

- `STOP` if a simplification request asks to delete power-user features outright
  instead of layering them into Layer 2 or Layer 3.
- `STOP` if active filters, sort overrides, or scoped modes would remain hidden
  inside a collapsed disclosure panel with no visible active chip or reset path.
- `STOP` if a disclosure toggle points `aria-controls` at a missing `id` or
  omits `aria-expanded` (cannot ship broken accessibility state).
- `STOP` if continuing a multi-file or stateful refactor after context
  compaction without re-reading the active HTML/JS targets on disk.
- `ESCALATE` when deciding which features belong in Layer 1 vs Layer 2 changes
  core product positioning or requires removing an advertised primary workflow.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No script runner (`run_verifier` unavailable):** Audit `aria-controls`,
  `aria-expanded`, `hidden`, toolbar control counts, active-chip placement, and
  `URLSearchParams`/`localStorage` hooks manually from source; mark checks
  `[UNVERIFIED-LOCAL-RUN]` and print the exact
  `python scripts/audit_progressive_ux.py <target-dir> --format json` command.
- **Compact output surface or table drift:** Emit tagged lines instead of
  Markdown tables:
  `ITEM: <id> | LAYER: <1|2|3> | SEV: <CRITICAL|MODERATE|INFO> | LOC: <file:line> | FIX: <change>`
- **Post-compaction re-anchor rule:** After any context compaction or session
  reset, call `read_target` on the modified HTML/JS files and re-inspect the
  latest verifier JSON output via `verify_state` before proposing further diffs
  or issuing a pass verdict.

## Output Contract

```markdown
## Progressive UX report

### Scope and complexity budget
- Target directory, primary Layer 1 goal, and `--max-visible-toolbar-controls` limit

### Layer classification
| Control / feature | Layer | Default state | Active-state visibility |
|---|---|---|---|

### Findings
| Severity | Check | File:Line | Evidence | Minimal fix |
|---|---|---|---|---|

### State continuity and overlap guidance
- `localStorage` preference behavior, `URLSearchParams` auto-expand rules, and "When to choose X vs Y" coverage

### Verification evidence
- Raw verifier command, exit code, and finding counts (or `[UNVERIFIED-LOCAL-RUN]`)

### Escalations and next step
- `[ESCALATE]` / `[STOP]` items or `none`, plus one concrete next action
```

## Gotchas

- **Hiding active state is worse than clutter:** Collapsing a filter bar while
  keeping an active facet applied silently breaks user trust.
- **Saved state fighting deep links:** Always let explicit `URLSearchParams`
  override a persisted collapsed preference on initial load so shared links
  reveal the control that shaped the view.
- **Confusing progressive disclosure with feature deletion:** Layering keeps
  beginners calm and experts fast; deleting controls breaks power workflows.
- **Wrong skill boundary:** Hand off palette/OKLCH work to
  `web-color-architect`, logo drawing to `svg-logo-designer`, and raw WCAG
  contrast/screen-reader audits to `wcag-a11y-auditor`.
