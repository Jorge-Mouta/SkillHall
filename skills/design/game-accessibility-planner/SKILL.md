---
name: game-accessibility-planner
description: "Plans original game accessibility features across input remapping, subtitles, visual and audio feedback, motion options, difficulty assistance, and accessibility testing from supplied platform and control constraints. Use when designing input, feedback or difficulty accessibility features and an associated playtest plan. Do not use for certifying compliance, legal review or auditing web WCAG."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "game-accessibility,input-remapping,subtitles,motion-settings,assist-modes,testing"
  status: "VERIFIED"
---

# Game Accessibility Planner

Produce a scoped, testable accessibility plan without claiming formal compliance. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Platform and supported input devices
- Control list and critical gameplay feedback channels
- Supplied audience access needs or research questions
- Existing feature constraints and features explicitly out of scope

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory supplied inputs and critical gameplay feedback, and mark features or platforms that are not supplied.
2. Define remap rules: every gameplay action remappable, conflict warnings, hold or toggle choices, and one-handed or alternative presets; specify menu behavior after remapping.
3. Plan subtitles with speaker labels, direction cues, adjustable size and background, and off-screen indicators; label unknown audio as needing caption review.
4. Design redundant visual and audio feedback: combine color with shape or icon, add volume channels, and use haptics only where the platform supports them.
5. Specify motion options such as camera shake, field-of-view changes, flashes, and blur intensity, with sensible defaults and saved preferences.
6. Define difficulty and assistance options without erasing core challenge by default, including aim assist, hold or toggle prompts, damage reduction, and retry options.
7. Create an accessibility testing matrix across tasks, devices, and settings, and separate observed findings from compliance claims.

## STOP and escalation

- If platform capabilities or available features are unknown, deliver a provisional plan with explicit verification gaps.
- Stop and defer to qualified standards, legal, or expert review when asked for compliance certification or normative thresholds.
- Do not block on missing research; label assumptions and include them in the test plan.

## Output contract

- Feature matrix with setting, default, affected players, and verification step
- Accessibility test plan with tasks, devices, settings, and observation notes
- Boundary statement that the plan is not a compliance certification
- Open questions and unsupported platform assumptions

## Degraded-mode fallback

- Plan for generic keyboard, mouse, and gamepad and mark console, touch, and haptics as unverified.
- If feature scope is unclear, provide a minimal plan covering remapping, subtitles, reduced motion, and one assist option plus validation steps.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
