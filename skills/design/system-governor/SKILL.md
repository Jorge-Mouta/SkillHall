---
name: system-governor
description: "Governs design system component and token lifecycle, variants, documentation, ownership, change, deprecation, and migration checks. Use when a shared component or token needs clear status, supported variants, docs, owners, and a safe change or retirement path. Do not use for creating brand identity or writing production CSS and component code."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "design-system,governance,tokens,deprecation,component-lifecycle,documentation"
  status: "VERIFIED"
---

# Design System Governor

Define and maintain a governed lifecycle for design system components and tokens from proposal through migration or deprecation. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Component and token inventory with current consumers or representative usage samples
- Ownership model and contribution/review roles
- Product/release constraints and known breaking changes
- Documentation and migration expectations, including accessibility and visual review needs

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory components and tokens, assign an owner to each, and record known consumers; if usage data is missing, sample repositories and label adoption unknown.
2. Assign a lifecycle state (proposed, beta, stable, deprecated, removed) with entry and exit criteria, not just a status label.
3. Define supported variant axes and naming, and explicitly reject unsupported combinations instead of allowing one-off variants.
4. Specify required documentation per item: purpose, anatomy/props or token intent, states, do/don't, accessibility behavior, and changelog.
5. Define the change process: proposal, impact review, version or release note, migration path, and deprecation window for breaking changes.
6. Add migration checks such as consumer searches for deprecated names, hard-coded values, and visual/accessibility review of migrated screens.
7. Record exceptions with expiry and mark unverified adoption or migration completeness as provisional.

## STOP and escalation

- Stop when each item has a lifecycle state, owner, variants, docs requirements, and a change/deprecation path with migration checks.
- If consumer usage is unknown, proceed with sampled consumers and mark migration completeness as provisional rather than blocking.

## Output contract

- Lifecycle matrix with states, entry/exit criteria, owners, and consumer notes
- Variant and naming specification for components and tokens
- Documentation checklist and change/deprecation policy
- Migration and verification checks with open exceptions

## Degraded-mode fallback

- Use a conservative deprecation window and a manual sampled consumer audit when telemetry or repository-wide search is unavailable.
- For urgent fixes, allow a beta exception with an owner, expiry, and documented follow-up instead of inventing a stable release.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
