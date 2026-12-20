---
name: web-color-architect
description: Design and audit website color systems and CSS custom-property token architectures across dark and light modes. Specify neutral canvas, surface, and border elevation ramps, disciplined semantic accent allocation (success, warning, danger without rainbow noise), deterministic WCAG contrast thresholds (4.5:1 body text, 3:1 large text and UI boundaries), non-color-only status encoding for colorblind accessibility, and zero-flash theme polarity switching. Use when defining theme tokens, fixing dark/light contrast defects, structuring CSS variable scales, or auditing semantic status palettes. Do not use for print CMYK prepress, logo geometry drawing, or prose copywriting.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "color,palette,tokens,contrast,theming,wcag"
  status: "VERIFIED"
---

# web-color-architect

Design and audit durable website color systems and CSS custom-property token
architectures across dark and light modes. Enforce neutral elevation ramps,
disciplined semantic accents, deterministic WCAG contrast math, colorblind-safe
status cues, and zero-flash theme polarity switching.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Target web surfaces, supported theme polarities (light, dark, system preference), and primary UI roles.
- Existing CSS custom properties, theme files, status badge styles, and polarity-switching logic.
- Accessibility targets (WCAG AA default: `>= 4.5:1` body text, `>= 3:1` large text and UI boundaries).
- Semantic states required by the interface (for example, neutral, info, success, warning, danger).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: inventory stylesheet token files, theme switchers, and status component definitions.
- `read_target`: inspect CSS custom properties, polarity selectors, foreground/background pairings, and badge markup.
- `search_corpus`: locate hardcoded hex literals, low-contrast pairs, color-only status cues, or late-applied theme classes.
- `check_ref`: verify WCAG contrast ratios, semantic token separation, and `color-scheme` declarations.
- `propose_diff`: draft minimal CSS token or polarity-bootstrap updates to fix contrast or theme flaws.
- `write_artifact`: emit color system specifications and CSS custom-property contracts.
- `run_verifier`: execute contrast audits, token lint checks, and theme polarity checks with raw logs.
- `verify_state`: assert passing contrast ratios, non-color-only status cues, and zero-flash polarity bootstrap.
- `emit_report`: deliver the structured web color architecture report.

Degraded fallback: if automated contrast calculation is unavailable, record
exact foreground/background hex pairs, mark ratios `[UNVERIFIED-LOCAL-RUN]`, and
provide exact manual verification commands.

## Execution Protocol

1. Lock neutral elevation ramps first: define distinct CSS custom properties
   for canvas, raised surface, subtle sunken surface, primary/muted ink, and
   hairline borders in both light and dark modes (for example, `--color-canvas`,
   `--color-surface`, `--color-border`, `--color-text`, `--color-text-muted`).
2. Allocate semantic accents with discipline: keep neutral tokens dominant,
   assign at most one primary brand accent, and reserve success, warning, and
   danger tokens strictly for meaningful state feedback with no rainbow noise.
3. Verify deterministic WCAG contrast thresholds via `check_ref`: enforce
   `>= 4.5:1` for normal body and secondary text, `>= 3:1` for large text
   (`>= 24px` regular or `>= 18.66px` bold) and interactive UI boundaries,
   focus rings, and form borders across both polarities.
4. Enforce non-color-only status encoding: require every status indicator,
   chart series, or validation alert to pair color tokens with an icon, glyph,
   dot shape, pattern, or explicit text label for colorblind accessibility.
5. Specify zero-flash theme polarity switching: declare CSS `color-scheme`,
   hydrate the initial polarity attribute before first paint (inline bootstrap
   or server-rendered root attribute), and avoid post-mount canvas flashes.
6. Audit hardcoded color drift via `search_corpus`: replace stray raw literals
   with semantic custom properties so mode switching stays atomic.
7. Run `run_verifier` and `verify_state` to confirm every declared pair meets
   its contrast threshold and every theme switch avoids flash of unthemed canvas.

## STOP and Escalation Rules

- `STOP` if body or secondary text fails `>= 4.5:1` contrast, or large text
  and UI boundaries fail `>= 3:1` contrast in either light or dark mode.
- `STOP` if status badges, alerts, or validation states rely on color alone
  with no non-color-only icon, shape, pattern, or text label cue.
- `STOP` if theme switching defers polarity selection until after first paint
  without a zero-flash bootstrap and `color-scheme` declaration.
- `STOP` if a token system introduces competing unsemantic accent hues
  (rainbow noise) that blur interactive priority or state meaning.
- `ESCALATE` if mandated corporate brand colors cannot meet WCAG contrast
  floors without hue darkening or lightness adjustment approval.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Web color architecture report

### Neutral elevation and token architecture
| Token | Light Value | Dark Value | Role |
|---|---|---|---|

### Semantic accents and non-color-only status cues
| State | Light / Dark Pair | Contrast Ratio | Non-Color Cue |
|---|---|---|---|

### Contrast and theme polarity audit
- Body text (`>= 4.5:1`), large text / UI boundary (`>= 3:1`), `color-scheme`, zero-flash bootstrap status

### Verification evidence
- Check: raw command and exit result

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If no CSS token file exists, emit a minimal `:root` and dark-mode custom
  property contract and tag unconfirmed brand hues `[UNCERTAIN]`.
- If structured tables fail on a compact output surface, emit tagged lines:
  `TOKEN: <name> | LIGHT: <hex> | DARK: <hex> | RATIO: <n:1> | STATUS: <state>`
- If an automated contrast checker is absent, emit the exact hex pairs and tag
  ratio checks `[UNVERIFIED-LOCAL-RUN]`.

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
- `fixtures/low-contrast-body-text.md`
- `fixtures/color-only-status-badges.md`
- `fixtures/fouc-theme-flash.md`
- `fixtures/expected.json`
