---
name: visual-signature-designer
description: Give web applications and developer tools distinct visual character and atmosphere without sacrificing legibility or speed. Specify subtle masked inline-SVG domain watermarks and motifs (4-11% opacity), architectural surface textures, purposeful micro-interactions, empty-state personality, dark/light surface elevation, and reduced-motion respect while banning heavy raster backgrounds, noisy low-contrast patterns, and flashy bounce animations. Use when enriching sparse interfaces with cohesive visual craft, domain motifs, tactile elevation, or restrained motion cues. Do not use for brand naming strategy, backend API design, or photorealistic marketing illustration.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "atmosphere,character,motifs,textures,microinteractions,ui"
  status: "VERIFIED"
---

# visual-signature-designer

Give web applications and developer tools distinct visual character and
atmosphere without sacrificing legibility, runtime speed, or accessibility.
Anchor motifs, textures, elevation, empty states, and motion in one portable
specification.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Target product domain, primary interface views, and theme polarity (dark, light, or both).
- Existing stylesheet tokens, layout templates, inline SVG assets, and motion rules in scope.
- Atmosphere goals (for example, crisp architectural precision, calm observatory, quiet drafting table).
- Performance and accessibility budgets (inline SVG byte cap, text contrast floor, reduced-motion policy).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: inventory stylesheet files, SVG motif assets, layout views, and empty-state templates.
- `read_target`: inspect surface tokens, background rules, animation keyframes, and SVG markup.
- `search_corpus`: locate heavy raster backgrounds, high-opacity patterns, or unguarded animations.
- `check_ref`: verify motif opacity range (4-11%), radial mask falloff, elevation steps, and motion guards.
- `propose_diff`: draft minimal CSS or inline-SVG changes to apply atmosphere cleanly.
- `write_artifact`: emit visual signature specifications and reusable inline motif definitions.
- `run_verifier`: execute CSS/SVG checks, payload budgets, and motion-policy checks with raw logs.
- `verify_state`: assert bounded opacity, masked safe-zones, lightweight SVG assets, and reduced-motion coverage.
- `emit_report`: deliver the structured visual signature report.

Degraded fallback: if automated CSS or SVG budget checks are unavailable, audit
declared rules statically, tag results `[UNVERIFIED-LOCAL-RUN]`, and list exact
manual inspection steps.

## Execution Protocol

1. Capture domain atmosphere before adding ornament: pick two concrete craft
   cues tied to the product domain and list three visual anti-patterns to reject.
2. Specify masked inline-SVG domain motifs or watermarks: keep fill/stroke
   opacity within `4-11%` (0.04-0.11), apply a soft radial or linear edge mask
   so motifs fade away behind text columns, and cap each inline SVG motif at a
   lightweight vector budget (`<= 4 KB` gzipped or raw primitive count).
3. Define architectural surface textures and elevation: differentiate canvas,
   card, overlay, and sunken layers across dark and light modes using subtle
   1px hairlines, tonal steps, and restrained highlights instead of heavy drop
   shadows or noisy tiled bitmaps.
4. Author purposeful micro-interactions: limit transitions to fast, calm curves
   (`120-220ms`, ease-out or standard cubic-bezier) tied to focus, hover, expand,
   and state confirmation; ban perpetual bounce, rubber-band, or distracting
   shimmer loops on core content.
5. Design empty-state personality: pair one compact inline motif, a concise
   domain-specific message, and one clear next action without bloated cartoon
   banners or blocking modals.
6. Enforce `prefers-reduced-motion: reduce` across every non-essential
   transition, transform, and ambient loop so motion gracefully collapses to
   instant state switches or opacity fades.
7. Run `search_corpus`, `check_ref`, `run_verifier`, and `verify_state` to
   confirm zero heavy raster backgrounds, zero noisy low-contrast patterns, and
   complete reduced-motion coverage.

## STOP and Escalation Rules

- `STOP` if a design introduces a heavy raster background behind primary UI
  content or data tables that degrades load speed or text legibility.
- `STOP` if a background motif or texture exceeds `11%` opacity behind reading
  columns or creates a noisy low-contrast pattern without an edge mask.
- `STOP` if an interface ships flashy bounce animations, perpetual attention
  loops, or non-essential motion without a `prefers-reduced-motion` guard.
- `STOP` if surface elevation layers collapse into identical tonal values in
  either dark or light mode, erasing structural depth.
- `ESCALATE` if bespoke editorial artwork or licensed photography is requested
  beyond lightweight inline-SVG motifs.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Visual signature report

### Atmosphere and craft direction
- Domain metaphor, 2 craft cues, 3 banned anti-patterns

### Motifs, textures, and surface elevation
| Layer / Element | Mechanism | Opacity / Value | Legibility / Budget Guard |
|---|---|---|---|

### Micro-interactions and empty states
- Timing curve, duration cap, empty-state structure, `prefers-reduced-motion` rule

### Verification evidence
- Check: raw command and exit result

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If no existing theme tokens exist, propose minimal dark/light surface tiers
  and tag unconfirmed product mood choices as `[UNCERTAIN]`.
- If structured tables fail on a compact output surface, emit tagged lines:
  `LAYER: <id> | MECHANISM: <value> | GUARD: <rule> | STATUS: <state>`
- If automated payload or animation checks are absent, verify rules statically
  and tag results `[UNVERIFIED-LOCAL-RUN]`.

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
- `fixtures/heavy-raster-background.md`
- `fixtures/noisy-unmasked-pattern.md`
- `fixtures/bounce-animation-no-reduced-motion.md`
- `fixtures/expected.json`
