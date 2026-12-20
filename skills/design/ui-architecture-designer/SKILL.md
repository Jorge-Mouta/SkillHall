---
name: ui-architecture-designer
description: Design and restructure web UI layout architecture, visual hierarchy, monochrome-plus-accent design token palettes, responsive grid and table ergonomics, control placement, and anti-clutter discipline. Use when organizing page chrome, placing primary content above the fold, fixing sticky header bloat, eliminating pill soup or horizontal overflow, or defining light and dark theme token contracts. Do not use for backend API design, copywriting, or writing brand legal guidelines.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "ui,layout,architecture,hierarchy,tokens,responsive"
  status: "VERIFIED"
---

# ui-architecture-designer

Structure web interfaces for clarity, low cognitive load, and resilient
responsiveness across viewports and themes. Keep primary content above the fold,
preserve strict token discipline, and eliminate decorative clutter.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Target screens, routes, templates, or stylesheet paths in scope.
- Primary user tasks and content priority order (above-the-fold vs secondary).
- Viewport targets (mobile, tablet, desktop) and supported theme modes (light/dark).
- Existing design tokens, component primitives, and layout constraints.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: inventory layout templates, stylesheets, and UI components.
- `read_target`: inspect existing markup, grid rules, and token definitions.
- `search_corpus`: locate shared styles, z-index layers, and duplicated badge/card patterns.
- `check_ref`: verify contrast ratios, spacing scale consistency, and breakpoint rules.
- `propose_diff`: draft minimal structural and stylesheet changes within scope.
- `write_artifact`: produce layout blueprints, token tables, or updated templates.
- `run_verifier`: execute build, layout, or visual regression checks with raw logs.
- `verify_state`: assert zero horizontal overflow, valid token references, and passing checks.
- `emit_report`: deliver the structured UI architecture report.

Degraded fallback: if automated viewport or contrast tooling is unavailable,
perform static markup and CSS token inspection, mark checks `[UNVERIFIED-LOCAL-RUN]`,
and emit exact manual verification commands.

## Execution Protocol

1. Inventory the primary user task, content hierarchy, and target viewports
   before proposing any layout or stylesheet modifications.
2. Enforce above-the-fold discipline: place the core workspace, table, or
   primary action inside the initial viewport; cap persistent chrome height
   (headers, banners, toolbars) so it never crowds primary content.
3. Apply a restrained design token contract: anchor surfaces and ink in a
   light/dark monochrome scale, reserve semantic accent tokens strictly for
   meaningful state (success, warning, danger, active focus), and forbid raw
   ad-hoc hex values in component rules.
4. Design responsive grid and table ergonomics: specify explicit column
   priorities, wrapping or truncation rules, horizontal scroll containment
   inside table wrappers (never page-level overflow), and keyboard-reachable
   controls.
5. Eliminate anti-clutter defects: remove pill soup (excess adjacent status
   pills), redundant nested borders/cards, unrequested decorative gradients or
   floating chrome, and duplicate action triggers competing at equal weight.
6. Verify control placement: align primary actions consistently, group related
   filters near the content they affect, and demote rare or destructive actions
   behind clear hierarchy.
7. Run static and build checks via `run_verifier` and confirm zero horizontal
   overflow, valid token references, and intact semantics via `verify_state`.

## STOP and Escalation Rules

- `STOP` if primary user goals, viewport targets, or in-scope template paths
  are missing or ambiguous.
- `STOP` if a requested change introduces persistent sticky header bloat that
  hides primary content above the fold on standard desktop or mobile viewports.
- `STOP` if a layout relies on page-level horizontal overflow, unreadable
  contrast, or unbounded pill soup without clear priority grouping.
- `STOP` if ad-hoc colors bypass the declared light/dark monochrome and
  semantic accent token contract.
- `ESCALATE` if resolving layout density conflicts requires dropping product
  features or changing core navigation architecture.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## UI architecture report

### Hierarchy and viewport summary
- Primary above-the-fold content and target breakpoints

### Token and surface plan
| Token role | Light value | Dark value | Usage rule |
|---|---|---|---|

### Layout and control adjustments
| Area | Defect / anti-pattern | Structural fix | Overflow / density check |
|---|---|---|---|

### Verification evidence
- Check: raw command and exit result

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If visual browser verification is unavailable, audit computed spacing, fixed
  heights, and overflow rules statically and tag `[UNVERIFIED-LOCAL-RUN]`.
- If structured tables fail on a compact output surface, emit tagged lines:
  `AREA: <id> | DEFECT: <type> | FIX: <change> | CHECK: <status>`
- If an existing codebase lacks dark or light theme tokens, propose a minimal
  paired token stub without overwriting unrelated component styles.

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
- `fixtures/sticky-header-bloat.md`
- `fixtures/pill-soup-overflow.md`
- `fixtures/missing-design-tokens.md`
- `fixtures/expected.json`
