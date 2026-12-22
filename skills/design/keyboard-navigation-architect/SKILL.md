---
name: keyboard-navigation-architect
description: "Designs keyboard interaction for desktop-heavy applications: predictable tab order, scoped shortcuts, roving focus in composite widgets, dialog focus trap and restoration. Use when an existing desktop UI needs a keyboard flow design or focused revision across trees, grids, toolbars, panes and dialogs. Do not use for a full WCAG compliance audit, screen-reader certification, or mobile touch navigation."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "keyboard-navigation,focus-management,shortcuts,roving-tabindex,dialogs,desktop-ux"
  status: "VERIFIED"
---

# Keyboard Navigation Architect

Specify a predictable keyboard model for desktop app regions, shortcuts, composite widgets and dialogs. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- screen or component map and current focusable elements
- existing shortcut list and target OS conventions
- dialog, pane and grid behaviors plus asynchronous state changes
- known focus bugs or user reports

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory focusable regions and composite widgets; decide one tab stop per composite and the arrow-key model.
2. Define the primary tab order across toolbar, navigation, content and detail regions, with Escape and back behavior.
3. Specify roving tabindex or active-descendant behavior, wrap rules and what happens when items are virtualized or removed.
4. Design shortcut scopes, modifier choices, conflict handling and editable-field suppression.
5. Specify dialog initial focus, focus trap, topmost-layer Escape and restoration to the trigger or nearest logical target.
6. Define focus movement for dynamic changes such as split, merge, delete and async load.
7. Produce a keyboard-only test matrix covering order, shortcuts, dialogs, dynamic focus and conflicts.

## STOP and escalation

- Stop when every in-scope widget has tab, arrow, shortcut and dialog behavior specified.
- If platform conventions are unstated, state the assumed convention and mark it for confirmation.
- Do not expand into WCAG conformance review or screen-reader testing.

## Output contract

- Tab order and roving-focus specification per region
- Scoped shortcut table with suppression and conflict rules
- Dialog and dynamic-focus restoration rules
- Keyboard-only verification matrix

## Degraded-mode fallback

- If the UI map is partial, specify the named components and mark unlisted regions out of scope.
- If shortcuts are undocumented, inventory visible UI affordances and flag conflicts as provisional.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
