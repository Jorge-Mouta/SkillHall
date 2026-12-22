---
name: usability-test-planner
description: "Plans task-based usability tests with neutral moderation, participant criteria, explicit success and failure definitions, observation capture, and privacy handling. Use when preparing a moderated or unmoderated usability session for a flow or prototype and defining how evidence will be judged. Do not use for running statistical surveys, checkout-specific audits, or claiming findings before sessions occur."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "usability-testing,moderation,research-planning,participant-recruitment,privacy,task-design"
  status: "VERIFIED"
---

# Usability Test Planner

Create a task-based usability test plan that can be run neutrally and analyzed against predefined success criteria. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Prototype, flow, or product slice to test and the research questions
- Target user criteria and recruitment constraints
- Recording, consent, and data-retention constraints
- Session format and available moderation/observation roles

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Translate research questions into realistic task scenarios with a starting state, goal, and no UI hints or forbidden vocabulary.
2. Define participant criteria, screening questions, and recruit mix; exclude internal or expert users unless the plan explains why.
3. Define success, partial success, and failure for each task using observable evidence, not only time or preference.
4. Write a neutral moderation guide: think-aloud prompt, consistent task wording, non-leading probes, and rules for when to intervene.
5. Plan observation capture: note-taker fields, severity or issue categories, and how contradicting evidence will be recorded.
6. Specify consent, recording, anonymization, storage, and retention; do not collect unnecessary personal data.
7. Pilot the tasks and revise ambiguous wording; state that findings are not empirical until the planned sessions are actually run.

## STOP and escalation

- Stop when tasks, participant criteria, success/failure definitions, moderation, and privacy handling are ready for a pilot.
- If the prototype is incomplete, test a clearly bounded slice and list untested paths instead of waiting for a full build.

## Output contract

- Test plan with research questions, participant criteria, and session logistics
- Task scenarios with success, partial, and failure definitions
- Neutral moderation guide and intervention rules
- Observation, consent, recording, and retention protocol with planned analysis

## Degraded-mode fallback

- Use a low-fidelity prototype or unmoderated remote format with explicit limits when moderated sessions or a complete prototype are unavailable.
- If analysis capacity is missing, predefine a lightweight evidence log and mark conclusions as provisional until review.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
