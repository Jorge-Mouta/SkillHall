---
name: visual-review-packet-planner
description: "Selects the minimal set of viewport, breakpoint, and interaction-state captures needed for a visual QA review under a context budget without dropping high-risk states Use when a product page or component has dozens of possible screenshots and states but a visual review can only inspect a bounded packet of images Do not use for performing the visual defect audit on images already captured (route to design/visual-browser-auditor), writing browser automation scripts to capture screenshots, or fixing CSS."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "visual-review,screenshot-packet,viewport-states,context-budget,coverage-matrix"
  status: "VERIFIED"
---

# Visual Review Packet Planner

Ten pretty desktop screenshots tell you nothing about 320px overflow, focus rings, error banners, or dark mode. Plan coverage by risk and state first, deduplicate redundant shots, and label what stays uninspected. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Component or page inventory under review (routes, key components, user flows)
- Available or planned capture matrix: viewports (widths x heights), themes (light/dark), states (default, hover, focus, active, error, loading, empty), languages
- Token/image budget (max number of images or estimated image tokens for reviewer)
- Recent change scope (what UI changed in this release/PR — higher priority for visual review)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to save a shot-list manifest (capture IDs, URL/route, viewport, state setup steps) to a path.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Build full Candidate Capture Matrix (`route/component` x `viewport` x `state` x `theme`) and tag which cells correspond to **changed scope** in this release/PR — changed scope gets priority unless unchanged scope covers a regression boundary (e.g., shared global header/token change affects all pages).
2. Select minimal Viewport Coverage Spine based on layout risk rather than capturing every width: minimum viable spine = 320px narrow mobile (catches horizontal overflow/clipping — WCAG 1.4.10 reflow benchmark 320 CSS px width), 390px standard mobile touch viewport, 768px tablet breakpoint boundary, and 1280px/1440px desktop — PLUS exact breakpoint boundary pair (`bp - 1px` and `bp` e.g., `767px` and `768px` if CSS breakpoint is `@media (min-width: 768px)`) when a custom breakpoint introduces layout switch! Flag exact viewport heights needed for above-the-fold vs full-page capture.
3. Assign Mandatory State Coverage slots per high-risk interactive component: never omit focus-visible state on primary controls (verifies focus ring visibility — cannot be checked on default state), error/validation state on forms (checks error message wrapping/contrast layout), loading/skeleton state (layout shift check), empty state, and long-content stress state (long German/unbroken-string text or max-length names — catches overflow better than lorem ipsum short text).
4. Pack Budget Constrained Selection with explicit token accounting: estimate per-image token cost from image dimensions/detail level (state estimation formula or model-agnostic budget label `images counted` if exact model image tokenizer unknown — never claim exact token count without tokenizer formula; use `max_images` and `estimated_tokens` tagged estimate method). Priority tiers: P0 changed-flow default at 320px + desktop + focus + error states; P1 breakpoint boundary pairs, dark theme on changed surfaces, long-content stress; P2 polish/hover subtleties and secondary pages.
5. Deduplicate redundant captures: collapse identical static pages where viewport change provably does not alter layout (fluid text-only pages still keep 320px + desktop), and prefer multi-state composite or grouped component sheet only if resolution per state remains legible (warn if shrinking 6 states into one thumbnail makes text contrast/layout defects invisible — legibility rule: component captures at 1x native CSS pixel scale minimum, never downscale 320px text below legibility).
6. Define Deterministic State Setup Recipe per selected capture ID so capture script (written by separate tooling) reproduces exact state: URL route, viewport width x height, device pixel ratio (note DPR=1 vs DPR=2 affects blur/1px border rendering — specify DPR=1 baseline unless testing retina assets), pre-action steps (`keyboard Tab x 3` vs `mouse click` to trigger `:focus-visible` vs `:focus` — crucial! Mouse click often does NOT show `:focus-visible` ring -> capture focus ring using keyboard Tab focus, label which!), data fixture ID (empty account vs overdue account), and theme toggle setting.
7. Deliver selected packet manifest PLUS Explicit Uninspected Coverage Ledger listing every high-risk state/theme/viewport cell excluded by budget so reviewer and PM know what visual claims were NOT verified — never report full visual coverage when budget forced omissions.

## STOP and escalation
- STOP before claiming 'full visual QA complete' when budget dropped required states/viewports — coverage verdict must state exact % cells included and uninspected cells listed.
- Never omit 320px mobile reflow and keyboard focus states from P0 budget cuts to keep extra desktop hover shots — state priority rule explicitly.
- Do not specify pixel-perfect assertions from thumbnails — instruct native 1x scale captures and `fullPage` vs `viewport` mode explicitly.
- ESCALATE to QA/design lead if budget is too small to cover even P0 critical states of changed scope (list minimum P0 image count required vs budget allowed).
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Selected Capture Shot List (Capture ID, route/component, viewport W×H, DPR, theme, state, exact trigger/setup steps, tier P0/P1/P2)
- Budget Summary (`selected_images / max_images`, estimated tokens with estimation basis, reserved buffer)
- Coverage Matrix showing covered vs deferred cells
- Explicit Uninspected Coverage Ledger (uninspected viewports/states/themes due to budget) and legibility rules
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If CSS breakpoint values unknown, use standard minimum spine (320, 390, 768, 1024, 1440 px) plus `767px`/`768px` probe and mark exact breakpoint boundaries `[UNVERIFIED]` until stylesheet media queries checked.
- When image token estimator formula not supplied, budget primarily by `max_images` and pixel area class (small component crop vs full-page screenshot) and label token estimate approximate.
- If only static mockups exist without runnable app, list planned shot manifest marked `CAPTURES NOT YET TAKEN` — never describe unrendered visual appearance.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
