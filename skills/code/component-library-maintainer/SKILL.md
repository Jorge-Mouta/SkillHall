---
name: component-library-maintainer
description: "Maintains reusable public UI components by governing variant and state APIs, compatibility, accessibility and visual contracts, deprecation, and downstream migration. Use when adding or changing a shared component contract and rolling it out safely; do not use for brand styling, page-specific layout, or choosing route rendering."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "component-api,variants,state-semantics,keyboard-contract,deprecation"
  status: "VERIFIED"
---

# Component Library Maintainer

Evolve shared component contracts compatibly while preserving interaction, accessibility, and downstream behavior. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Public component API, exported states, events, slots, and styling hooks
- Usage inventory and downstream consumer constraints
- Keyboard, focus, form, and accessibility contract
- Compatibility policy and release or migration constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory the public surface and real usages; classify each change as additive, behavioral, or breaking.
2. Separate state semantics such as loading, disabled, selected, and error from visual variants, and reject impossible combinations explicitly.
3. Define controlled and uncontrolled behavior, keyboard and focus handling, accessible naming, form participation, and visual state contract without imposing brand styling.
4. Choose additive props or defaults where compatible; otherwise provide a deprecation path, migration guidance, and mechanical codemod only when known usages support it.
5. Test interaction, keyboard, focus return, visual states, server rendering and hydration, and representative downstream fixtures.
6. Roll out in stages, observe deprecation warnings or consumer failures, and remove legacy paths only after inventory and compatibility obligations are met.
7. Verify that downstream pages retain expected behavior and document any unresolved contract ambiguity.

## STOP and escalation

- Stop when a breaking change lacks a migration path for a critical downstream consumer.
- Stop when the public contract is ambiguous across controlled, disabled, loading, or selection states and cannot be specified without owner input.
- Stop when a proposed change would alter keyboard or focus behavior without an accessibility review plan.

## Output contract

- Public API and state-semantics map
- Compatibility and deprecation decision with migration guidance
- Interaction, accessibility, visual-state, and consumer verification matrix
- Remaining contract ambiguities and rollout assumptions

## Degraded-mode fallback

- If the usage inventory is incomplete, keep the legacy behavior functional, add deprecation visibility, and mark removal timing provisional.
- If an inaccessible legacy behavior must remain temporarily, document the exception and specify the replacement contract and migration test.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
