---
name: svg-logo-designer
description: Design scalable, grid-aligned geometric inline SVG logos, favicons, monogram marks, and stroke-consistent custom icon sets engineered for optical legibility from 16px to 64px across light and dark themes with zero external asset dependencies. Use when crafting inline vector marks, tuning integer viewBox grids, balancing stroke weights for small sizes, or verifying theme polarity. Do not use for photorealistic raster illustration, CSS page layouts, or brand copywriting.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "svg,logo,favicon,monogram,icons,vector"
  status: "VERIFIED"
---

# svg-logo-designer

Engineer crisp, self-contained geometric inline SVG logos, favicons, monogram
marks, and icon sets. Snap primitives to clean integer grids, verify optical
legibility from 16px to 64px, support light and dark themes cleanly, and avoid
any external asset dependencies.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Mark purpose (product logo, favicon, monogram, or icon set) and target sizes (16px to 64px).
- Geometric concept, silhouette constraints, or existing brand mark rules.
- Theme polarity requirements (light background, dark background, monochrome, `currentColor`).
- Integration target (inline SVG markup, favicon file, or symbol sprite).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: inventory existing SVG assets, favicons, and icon directories.
- `read_target`: inspect inline SVG markup, `viewBox` attributes, and stroke rules.
- `search_corpus`: locate duplicated icons, external asset links, or mismatched stroke weights.
- `check_ref`: verify integer `viewBox` alignment, path cleanliness, and contrast polarity.
- `propose_diff`: draft compact vector updates or markup optimizations within scope.
- `write_artifact`: emit self-contained inline SVG files and specification sheets.
- `run_verifier`: execute XML/SVG validity and asset-purity checks with raw logs.
- `verify_state`: assert zero external dependencies, valid `viewBox`, and crisp scaling.
- `emit_report`: deliver the structured SVG mark report.

Degraded fallback: if automated SVG rendering or XML validation is unavailable,
perform static coordinate and attribute inspection, mark checks
`[UNVERIFIED-LOCAL-RUN]`, and print exact manual verification commands.

## Execution Protocol

1. Confirm mark class, silhouette intent, and minimum rendered size (down to
   16px for favicons and UI icons) before authoring vector geometry.
2. Establish an explicit integer square `viewBox` (such as `0 0 24 24`,
   `0 0 32 32`, or `0 0 64 64`) with consistent outer safe padding and clean
   geometric primitives (`rect`, `circle`, `line`, `polyline`, `path`).
3. Maintain stroke consistency across any icon family: keep a uniform stroke
   weight, linecap, and linejoin; snap primary edges to pixel/grid intervals so
   horizontal and vertical lines stay crisp at 16px without subpixel blur.
4. Design optical legibility across 16px to 64px: eliminate hairline details,
   tight internal gaps that collapse at 16px, and excessive anchor nodes;
   provide a simplified favicon variant when a wordmark or detailed mark is
   requested.
5. Enforce light and dark theme polarity: prefer `currentColor` for UI icons
   and single-color marks, or declare explicit paired light/dark fills with
   accessible contrast and `prefers-color-scheme` compatibility where needed.
6. Guarantee zero external asset dependencies: forbid embedded raster images
   (`<image>` with external URLs), remote font references (`@import`, external
   `href`), scripts, and unnecessary filter or metadata bloat.
7. Run XML/SVG validation and attribute checks via `run_verifier` and confirm
   self-contained inline readiness via `verify_state`.

## STOP and Escalation Rules

- `STOP` if an SVG embeds external URLs, remote fonts, raster `<image>` payloads,
  or executable scripts violating zero external asset dependencies.
- `STOP` if a requested favicon or 16px icon relies on hairline strokes or
  crowded internal gaps that cause optical collapse at 16px.
- `STOP` if light and dark theme polarity is unspecified for a standalone
  colored mark or fails contrast on either surface.
- `STOP` if vector markup lacks an explicit integer `viewBox` or uses distorted
  non-uniform aspect ratios.
- `ESCALATE` if the request demands photorealistic shading, raster painting, or
  unapproved alterations to a registered trademark geometry.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## SVG logo report

### Mark and grid specification
- Type, integer `viewBox`, safe padding, stroke weight, cap/join, and node budget

### Optical legibility check (16px to 64px)
| Size | Grid alignment | Gap / stroke legibility | Variant note |
|---|---|---|---|

### Theme polarity and purity check
- Light/dark color rule (`currentColor` or paired tokens)
- External dependencies: `none` (or flagged blocker)

### Self-contained SVG artifact
- Inline SVG markup or target file path

### Verification evidence
- Check: raw command and exit result

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If rasterized 16px/32px/64px previews cannot be generated, audit geometry
  mathematically from stroke-to-`viewBox` ratio and tag `[UNVERIFIED-LOCAL-RUN]`.
- If structured tables fail on a compact output surface, emit tagged lines:
  `SIZE: <px> | GRID: <status> | LEGIBILITY: <status> | NOTE: <text>`
- If an existing icon lacks a clean integer `viewBox`, keep original semantics
  and propose a snapped replacement without deleting source assets.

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
- `fixtures/external-asset-ref.md`
- `fixtures/subpixel-16px-collapse.md`
- `fixtures/missing-theme-polarity.md`
- `fixtures/expected.json`
