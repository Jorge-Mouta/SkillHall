---
name: brand-identity-architect
description: Define cohesive product and developer-tool brand character, visual voice, naming and positioning hierarchy, typographic pairing, restrained color token discipline, iconography language rules, and OpenGraph or social preview contracts. Use when establishing brand direction, aligning visual identity across docs and web surfaces, specifying typography and color roles, or defining social share preview cards. Do not use for writing application code, database modeling, or legal trademark registration.
license: MIT
metadata:
  version: "0.1.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "brand,identity,typography,voice,positioning,opengraph"
  status: "DRAFT"
---

# brand-identity-architect

Define a coherent, durable brand identity for products and developer tools.
Anchor visual voice, positioning hierarchy, typography, color discipline,
iconography rules, and social preview contracts in one portable specification.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Product name, target audience (e.g., engineers, operators, designers), and core value proposition.
- Existing docs, landing surfaces, stylesheets, or metadata files in scope.
- Brand character constraints (tone attributes, forbidden cliches, accessibility targets).
- Required distribution surfaces (web docs, repository header, social preview cards).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: inventory brand assets, docs, metadata templates, and font declarations.
- `read_target`: inspect existing naming, copy voice, palette tokens, and preview tags.
- `search_corpus`: locate conflicting product labels, inconsistent capitalization, or stray colors.
- `check_ref`: verify contrast pairs, OpenGraph dimensions, and typographic scale ratios.
- `propose_diff`: draft minimal alignment changes to specs or metadata definitions.
- `write_artifact`: emit brand specification documents and social preview contracts.
- `run_verifier`: execute metadata, link, or asset-consistency checks with raw logs.
- `verify_state`: assert single canonical naming, complete preview tags, and valid token pairs.
- `emit_report`: deliver the structured brand identity report.

Degraded fallback: if automated metadata or contrast checking is unavailable,
verify required fields statically, tag checks `[UNVERIFIED-LOCAL-RUN]`, and list
exact manual inspection commands.

## Execution Protocol

1. Capture product character and audience before selecting aesthetics: state
   three concrete voice attributes and three anti-attributes (what the brand
   never sounds or looks like).
2. Lock naming and positioning hierarchy: define one canonical product name,
   one short descriptor, one sentence-level positioning statement, and strict
   capitalization rules across headings, navigation, and metadata.
3. Specify typographic pairing: pair at most two primary families (display/body
   plus optional monospace for technical identifiers) with explicit fallback
   stacks, modular scale ratios, weight caps, and line-height targets.
4. Enforce restrained color token discipline: separate neutral monochrome
   surfaces and ink from at most one primary accent and compact semantic state
   tokens, ensuring readable contrast in both light and dark modes.
5. Define iconography language rules: lock stroke weight, corner radius, grid
   size, fill policy, and optical padding rules without generating raster art.
6. Specify the OpenGraph and social preview contract: declare exact canvas
   dimensions (1200x630), safe margins, title/subtitle character limits, theme
   polarity, fallback image path, and required meta tag keys (`og:title`,
   `og:description`, `og:image`, `twitter:card`).
7. Validate internal consistency via `search_corpus` and `check_ref`, then run
   any repository metadata checks via `run_verifier` and `verify_state`.

## STOP and Escalation Rules

- `STOP` if product audience, canonical name, or positioning intent are missing
  or contradictory across primary inputs.
- `STOP` if a brand specification introduces an unconstrained rainbow palette
  without neutral monochrome hierarchy or contrast rules.
- `STOP` if voice guidelines mix conflicting registers (for example, terse
  clinical precision paired with hype-driven exclamation slogans).
- `STOP` if an OpenGraph or social preview contract omits dimensions, required
  meta keys, or accessible text contrast constraints.
- `ESCALATE` if resolving naming conflicts or domain positioning requires legal
  clearance or executive product renaming.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Brand identity report

### Positioning and voice contract
- Canonical name, descriptor, positioning line, 3 voice attributes, 3 anti-attributes

### Typography and color token rules
| Role | Specification | Light / Dark or Fallback | Constraint |
|---|---|---|---|

### Iconography language rules
- Grid, stroke weight, radius, fill policy, and scaling limits

### OpenGraph and social preview contract
| Field | Value / Limit | Safe-zone or Fallback Rule |
|---|---|---|

### Verification evidence
- Check: raw command and exit result

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If no existing brand doc exists, synthesize a minimal v0.1 contract and flag
  unconfirmed stakeholder decisions as `[UNCERTAIN]`.
- If structured tables fail on a compact output surface, emit tagged lines:
  `ROLE: <id> | SPEC: <value> | CONSTRAINT: <rule> | STATUS: <state>`
- If automated OpenGraph or contrast verifiers are absent, output required tags
  and mark validation `[UNVERIFIED-LOCAL-RUN]`.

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
- `fixtures/conflicting-voice-register.md`
- `fixtures/missing-og-contract.md`
- `fixtures/unconstrained-palette.md`
- `fixtures/expected.json`
