---
name: brand-identity-architect
description: Establish unmistakable brand character and persist a durable design system in site/DESIGN.md before any HTML or CSS is coded. Separates Brand Mode (editorial voice, custom geometric SVG mark, intentional color temperature) from Product Mode (dense tables, filters, inspector drawers), defines OKLCH color tokens, type scale, spacing rhythm, surface hierarchy, self-hosted .woff2 typography with zero external CDNs, iconography rules, and OpenGraph contracts. Use when defining brand direction, authoring site/DESIGN.md, locking OKLCH palettes, or specifying social preview cards. Do not use for writing application HTML/CSS/JS, database modeling, or legal trademark registration.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "brand,identity,design-md,typography,oklch,woff2,opengraph"
  status: "VERIFIED"
---

# brand-identity-architect

Establish unmistakable brand character and persist a durable design system in
`site/DESIGN.md` before any HTML or CSS is written. Lock voice, mode separation,
OKLCH color tokens, self-hosted typography, iconography, and OpenGraph rules in
one portable specification verified by `scripts/check_design_tokens.py`.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Product name, target audience, core value proposition, and required web surfaces.
- Existing `site/DESIGN.md`, `site/styles.css`, `site/fonts/`, and metadata templates in scope.
- Brand character goals (three voice attributes, three anti-attributes, forbidden cliches).
- Accessibility targets (WCAG AA default: `>= 4.5:1` body text, `>= 3.0:1` UI/large pairs).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: inventory `site/DESIGN.md`, stylesheets, `site/fonts/`, and preview assets.
- `read_target`: inspect naming, voice rules, OKLCH/hex tokens, `@font-face` blocks, and meta tags.
- `search_corpus`: find conflicting product labels, external font CDN URLs, or stray hex colors.
- `propose_diff`: draft minimal updates aligning `site/DESIGN.md` and token definitions.
- `write_artifact`: persist `site/DESIGN.md` and brand contract tables before UI coding.
- `run_verifier`: execute `scripts/check_design_tokens.py` and capture raw output logs.
- `verify_state`: assert token parity, passing WCAG contrast, real `.woff2` files, and preview keys.
- `emit_report`: deliver the structured brand identity report.

## Execution Protocol

1. Lock Brand Mode vs Product Mode before visual styling:
   - **Brand Mode**: editorial character, custom geometric SVG mark, intentional
     color temperature, expressive headings, and calm breathing room on landing
     and documentation entry surfaces.
   - **Product Mode**: high-density tables, crisp filters, inspector drawers,
     compact metadata rows, and rapid scanability with neutral-dominant chrome.
2. Lock naming and voice hierarchy: define one canonical product name, one short
   descriptor, one positioning sentence, three concrete voice attributes, and
   three anti-attributes (what the brand never sounds or looks like).
3. Persist `site/DESIGN.md` before any HTML/CSS is authored:
   - Declare OKLCH color tokens (neutral monochrome surface hierarchy plus at
     most one primary accent and compact semantic states) for light and dark
     polarities, with explicit foreground/background contrast pairs.
   - Define the modular type scale, spacing rhythm, border radii, and surface
     elevation hierarchy (canvas, raised surface, overlay, sunken codewell).
4. Lock self-hosted typography (`site/fonts/`): pair at most two primary
   families (plus optional monospace for identifiers), declare `font-display: swap`,
   specify explicit fallback stacks, and reference only local `.woff2` files.
   Never pull fonts from external CDNs and never write empty or fake `.woff2`
   placeholder stubs.
5. Define iconography language rules: lock grid size, stroke weight, corner
   radius, fill policy, and optical padding without generating raster artwork.
6. Specify the OpenGraph and social preview contract: exact canvas dimensions
   (`1200x630`), safe margins, title/subtitle length limits, polarity, fallback
   image path, and required keys (`og:title`, `og:description`, `og:image`,
   `twitter:card`).
7. Verify token parity, contrast ratios, and local `.woff2` integrity with:
   `python scripts/check_design_tokens.py --design-doc site/DESIGN.md --styles site/styles.css --fonts-dir site/fonts --format json`
   (use `--dry-run` first when inspecting paths without failing on missing files).

## STOP and Escalation Rules

- `STOP` if product audience, canonical name, or positioning intent are missing
  or contradictory across primary inputs.
- `STOP` if any workflow proposes writing empty, zero-byte, or fake `.woff2`
  stub files, or loading typography from external CDNs.
- `STOP` if HTML/CSS coding starts before `site/DESIGN.md` locks tokens, modes,
  and typography rules.
- `STOP` if a brand specification introduces an unconstrained rainbow palette
  without neutral monochrome hierarchy or contrast targets.
- `STOP` if voice guidelines mix conflicting registers (for example, terse
  clinical precision paired with hype-driven exclamation slogans).
- `STOP` if an OpenGraph contract omits dimensions, required meta keys, or
  accessible contrast rules.
- `ESCALATE` if resolving naming conflicts or domain positioning requires legal
  clearance or executive product renaming.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Brand identity report

### Mode separation and voice contract
- Canonical name, descriptor, positioning line
- Brand Mode rules (editorial character, geometric SVG mark, color temperature)
- Product Mode rules (dense tables, filters, inspector drawers)
- 3 voice attributes, 3 anti-attributes

### Design tokens, typography, and surface hierarchy
| Token / Role | Specification (OKLCH / Scale) | Contrast / Fallback | Constraint |
|---|---|---|---|

### Iconography and OpenGraph contract
| Field | Value / Limit | Safe-zone or Fallback Rule |
|---|---|---|

### Verification evidence
- Check: raw `scripts/check_design_tokens.py` command, exit code, and counts

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If no `site/DESIGN.md` exists yet, emit a minimal draft covering Brand Mode,
  Product Mode, OKLCH neutral scale, and font contract; mark unconfirmed
  stakeholder choices `[UNCERTAIN]`.
- If `scripts/check_design_tokens.py` cannot run locally, audit declared tokens,
  contrast pairs, and `@font-face` paths statically, tag results
  `[UNVERIFIED-LOCAL-RUN]`, and list the exact verification command.
- **Post-compaction disk re-anchoring**: after context compaction or session
  resumption, re-read `site/DESIGN.md`, `site/styles.css`, and `site/fonts/`
  directly from disk via `read_target` and `list_workspace` before making any
  token or typography decision; never rely on summarized memory of token names.
- On compact output surfaces, emit tagged lines instead of wide tables:
  `ROLE: <id> | SPEC: <value> | CONSTRAINT: <rule> | STATUS: <state>`

## Promotion Gate

`[UNVALIDATED-DRAFT]` may not be removed until all of the following hold:

- static lint passes with 0 blockers and 0 warnings
- trigger suite meets Gate 2 cardinality and 0.90 validation thresholds
- at least 3 repeat runs pass on deterministic graders
- at least 2 held-out fixtures and 1 regression fixture pass
- zero `[BLOCKER-STATIC]`, `[BLOCKER-PORTABILITY]`, `[BLOCKER-SECURITY]`, or
  `[BLOCKER-DRIFT]` findings

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/conflicting-voice-register.md`
- `fixtures/missing-og-contract.md`
- `fixtures/unconstrained-palette.md`
- `fixtures/fake-woff2-stub.md`
- `fixtures/expected.json`
