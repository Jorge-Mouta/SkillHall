---
name: portable-ui-spec-writer
description: "Translates an approved visual design or mockup into a vendor-neutral UI implementation specification with exact spacing/type tokens, interactive state matrices, breakpoints, and accessibility semantics Use when engineering teams using different stacks (React, SwiftUI, web components, Flutter, vanilla HTML) need one unambiguous UI contract without framework-specific code Do not use for building production frontend code directly (route to design/anti-slop-frontend-builder), restructuring page layout architecture from scratch (route to design/ui-architecture-designer), or designing brand logos."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "ui-spec,design-handoff,state-matrix,design-tokens,portable-contract"
  status: "VERIFIED"
---

# Portable UI Spec Writer

A Figma link alone leaves developers guessing disabled opacity, focus rings, error spacing, and mobile wrapping. Write one stack-neutral contract specifying tokens, states, and behavior — and stop before code. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Approved visual mockup description, annotated screenshot notes, or design token export
- Screen size context (reference artboard width in px, target breakpoints or device range)
- Interaction behaviors and data states (empty, loading, error, populated, disabled)
- Brand tokens or typography scale supplied by design system (if available)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to save the UI spec document to a declared Markdown file.
- - `propose_diff` to rewrite ambiguous visual notes ('some breathing room', 'blue highlight') into exact token values.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Record reference baseline & layout model: reference artboard width (e.g., 1440px desktop, 390px mobile), container max-width and horizontal padding (in `px` and `rem` equivalents using 16px root base — state `1rem = 16px` assumption if not overridden by design system), grid columns/gutters, and stack/row direction at each target breakpoint.
2. Extract Spacing & Sizing tokens on an explicit spacing scale (e.g., 4px base scale: `4, 8, 12, 16, 24, 32, 48` px -> `0.25, 0.5, 0.75, 1, 1.5, 2, 3` rem): padding per component part, gap between siblings, border radius (`px` values), border width (`1px` etc.), and touch/click target minimums (recommend >= 44px touch target guidance with >= 24px WCAG 2.2 SC 2.5.8 minimum — state which applies and never silently claim WCAG pass without audit).
3. Extract Typography tokens: font family role (body/heading/monospace — vendor-neutral stack name or system fallback stack), font size in `px` and `rem`, line-height in unitless multiplier (for example `1.5`, avoiding mismatched px line heights on scaling), font weight numeric (`400`, `500`, `600`), and letter-spacing in `em` if non-zero.
4. Build Complete Interactive State Matrix for every interactive component with all applicable states (`default`, `hover`, `focus-visible`, `active/pressed`, `disabled`, `loading`, `error`, `selected`): specify exact background hex, text/icon hex, border color, focus ring color + thickness (`2px`) + offset (`2px`), cursor behavior, and visual non-color indicator for selected/error states (icon/text, not color alone).
5. Define Responsive & Overflow Behavior: how component reflows at breakpoints (exact px thresholds e.g., `< 768px` stack columns, `< 480px` full-width buttons), text truncation rules (`max 2 lines` line-clamp vs wrap vs ellipsis with full accessible name preserved), long-content min-width=0 flex behavior guidance in prose tokens, and RTL/localization expansion note (test 30% longer labels).
6. Write Accessibility & Semantics contract (stack-neutral): landmark/role intent (button, link, dialog, tablist — use native semantic element where possible rather than div+role), accessible name source (visible text vs aria-label), keyboard interaction expectation (Tab/Shift+Tab, Enter/Space, Arrow keys per pattern), `aria-expanded`/`aria-selected`/`aria-busy` state attribute mapping, focus management on open/close for overlays, and contrast targets (`>= 4.5:1` normal text, `>= 3:1` large text/UI boundaries) marked for verifier audit.
7. Separate spec parameters from implementation code: deliver structured token tables and behavior rules in vendor-neutral notation (JSON-like key:value tables or CSS-like variable names for tokens ONLY — no JSX/Vue/SwiftUI code blocks, honoring STOP-before-code boundary).

## STOP and escalation
- STOP before generating frontend component code (React/HTML/SwiftUI) — deliver spec only and hand off to implementation workflow.
- Never invent exact brand hex codes or font families as 'existing design-system tokens' when not supplied — mark values `[PROPOSED]` or `[UNVERIFIED-TOKEN]` from mockup estimation.
- STOP if mockup lacks critical interactive states (disabled/error/loading) — emit minimal neutral defaults tagged `[ASSUMED]` and require designer sign-off.
- ESCALATE to design lead when spec introduces layout conflicts (fixed heights clipping translated text or sub-minimum tap targets) that mockup implies.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Reference & Breakpoint table (artboard widths, container max-width/padding, grid layout rules)
- Token Tables: Spacing/Radius/Border (`px` + `rem`), Typography (`px`, `rem`, unitless line-height, weight), Color Roles with hex and contrast target
- Interactive State Matrix (all components x all applicable states with exact visual and `aria-*` mapping)
- Responsive, Overflow, and Accessibility Semantics rules + `[ASSUMED]` / `[UNVERIFIED-TOKEN]` confirmation list (zero code)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- When color values are only approximate visual reads from compressed screenshots, label hex values `APPROX_FROM_SCREENSHOT` and request design token export.
- If font metrics unavailable, specify system fallback stack and relative scale ratio, marking font family replacement risk on text wrapping.
- For screens with dozens of components, emit component-level spec sections and group identical shared tokens once in a base token table.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
