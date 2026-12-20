---
name: anti-slop-frontend-builder
description: Implement and refactor static HTML5, CSS, and Vanilla JS strictly from site/DESIGN.md with zero template tropes. Enforces one clear visual anchor per viewport, intentional hierarchy instead of uniform card walls, complete UI states (loading, empty, error, active filter, 390px mobile, keyboard focus), prefers-reduced-motion, self-hosted fonts without external CDNs, subpath-safe relative URLs, and strict XSS hygiene using textContent for untrusted text. Use when building, refactoring, or auditing static web pages, stylesheets, or client scripts against a locked DESIGN.md spec. Do not use for backend API engineering, database schema modeling, or brand naming strategy.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "frontend,anti-slop,html,css,layout,xss"
  status: "VERIFIED"
---

# anti-slop-frontend-builder

Implement and refactor static HTML5, CSS, and Vanilla JS strictly from
`site/DESIGN.md` with zero generic template tropes, full interactive state
coverage, subpath-safe URLs, and strict DOM XSS hygiene. Verify outputs with
`scripts/lint_frontend_slop.py`.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Locked `site/DESIGN.md` specifying tokens, Brand Mode vs Product Mode, typography, and motion rules.
- Target static site files under `site/` (`.html`, `.css`, `.js`).
- User journeys and required data views (tables, filters, drawers, forms, detail views).
- Security and hosting constraints (subpath hosting, zero external CDNs, untrusted skill text inputs).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: inventory HTML, CSS, JS, and font assets under `site/`.
- `read_target`: inspect `site/DESIGN.md`, markup, token blocks, layout rules, and DOM renderers.
- `search_corpus`: locate raw hex colors, external CDNs, root-absolute URLs, inline styles, and unsafe HTML sinks.
- `propose_diff`: draft minimal, token-bound HTML/CSS/JS changes matching `site/DESIGN.md`.
- `write_artifact`: emit clean static markup, stylesheet rules, and safe Vanilla JS modules.
- `run_verifier`: execute `scripts/lint_frontend_slop.py` and capture raw output logs.
- `verify_state`: assert clean scan counts, complete UI states, `390px` layout fit, and `textContent` hygiene.
- `emit_report`: deliver the structured frontend implementation report.

## Execution Protocol

1. Re-read `site/DESIGN.md` before changing any layout or style: bind every
   color, radius, spacing step, elevation layer, and font family to declared CSS
   custom properties rather than raw hex literals.
2. Enforce one clear visual anchor per viewport and intentional hierarchy:
   - Avoid uniform card walls where every item shares identical visual weight.
   - Separate primary content from secondary metadata via scale, spacing, and
     surface tone instead of decorative borders around every box.
3. Reject generic template tropes:
   - Ban purple/cyan neon glows, rainbow tag pills, decorative `01/02/03`
     eyebrows, gratuitous glassmorphism, and fake KPI banners.
   - Ban default system-font-only primary typography whenever `site/DESIGN.md`
     specifies self-hosted `.woff2` font families.
   - Ban external CDN `<link>`, `<script>`, and CSS `@import` URLs.
4. Implement complete UI states for every interactive view:
   - `loading`, `empty`, `error`, and `active filter` states with clear recovery
     controls and non-color-only status cues.
   - Responsive fit at `390px` mobile width with zero horizontal overflow.
   - Visible keyboard focus indicators (`:focus-visible`) and logical tab order.
   - Honor `prefers-reduced-motion: reduce` on transitions and animations.
5. Enforce subpath safety and strict XSS hygiene:
   - Use relative paths (never root-absolute `"/api/`, `"/archives/`,
     `"/catalog.json`, or `"/dist/` URLs).
   - Move presentation rules out of HTML inline `style=` attributes into classes.
   - Render untrusted skill text with `textContent` or safe DOM node creation;
     never pass dynamic data to `innerHTML`, `outerHTML`, `insertAdjacentHTML`,
     or `document.write`.
6. Run the static anti-slop and security verifier:
   `python scripts/lint_frontend_slop.py --site-dir site --format json`
   (pass `--dry-run` when inspecting target file counts before editing).

## STOP and Escalation Rules

- `STOP` if `site/DESIGN.md` is missing or leaves primary tokens, polarity, or
  font families unlocked before implementation begins.
- `STOP` if code introduces external CDN links, scripts, or CSS `@import` URLs.
- `STOP` if JavaScript renders untrusted or external text through `innerHTML`,
  `outerHTML`, `insertAdjacentHTML`, or `document.write`.
- `STOP` if a view ships without loading, empty, error, active-filter, `390px`
  mobile, or visible keyboard focus states.
- `STOP` if styling relies on purple/cyan neon glows, rainbow pill soup,
  decorative `01/02/03` eyebrows, or root-absolute URLs that break subpath hosting.
- `ESCALATE` if a requested feature requires dynamic server-side rendering,
  third-party tracking scripts, or weakening Content Security Policy rules.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Anti-slop frontend report

### Visual hierarchy and trope check
- Primary visual anchor per viewport and layout structure
- Anti-slop exclusions verified (neon glows, rainbow pills, 01/02/03 eyebrows, uniform card walls)

### UI state and accessibility matrix
| State / Check | Implementation | Status |
|---|---|---|
| Loading / Empty / Error / Active filter | concrete handler summary | PASS / GAP |
| Mobile 390px / Focus / Reduced motion | CSS / DOM summary | PASS / GAP |

### Security and portability checks
- Subpath-safe relative URLs, zero external CDNs, zero inline style sprawl, `textContent` DOM rendering

### Verification evidence
- Check: raw `scripts/lint_frontend_slop.py` command, exit code, blocker/warning counts

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If `scripts/lint_frontend_slop.py` cannot execute locally, run manual pattern
  inspection for raw hex colors, external URLs, root-absolute paths, inline
  styles, and unsafe DOM sinks, tag results `[UNVERIFIED-LOCAL-RUN]`, and list
  the exact command to run later.
- If `site/DESIGN.md` exists only partially, implement strictly against the
  confirmed tokens and mark missing spacing or motion choices `[UNCERTAIN]`.
- **Post-compaction disk re-anchoring**: after context compaction or session
  resumption, re-read `site/DESIGN.md` and the affected `.html`, `.css`, and
  `.js` files directly from disk via `read_target` and `list_workspace` before
  emitting diffs; never trust remembered selectors or token names.
- On compact output surfaces, emit tagged lines instead of wide tables:
  `CHECK: <id> | FILE: <path> | RULE: <constraint> | STATUS: <state>`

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
- `fixtures/neon-slop-card-wall.md`
- `fixtures/unsafe-innerhtml-cdn.md`
- `fixtures/root-absolute-inline-styles.md`
- `fixtures/expected.json`
