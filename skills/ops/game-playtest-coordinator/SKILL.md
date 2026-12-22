---
name: game-playtest-coordinator
description: "Designs practical opt-in playtest sessions including recruitment, scenarios, observation, consent, telemetry boundaries, and debrief questions. Use when planning or coordinating opt-in playtests with players and observers. Do not use for claiming playtest outcomes without participants, certifying usability or collecting data without consent."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "playtest,participant-recruitment,observation,consent,debrief,telemetry"
  status: "VERIFIED"
---

# Game Playtest Coordinator

Plan an ethical, feasible playtest that separates reported experience from measured telemetry. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Build, scenario, and learning questions
- Participant criteria, session length, location, and available budget
- Available observation and telemetry tools and their limits
- Consent, recording, privacy, and accessibility constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define two or three learning questions and the evidence that would answer each, without promising outcomes.
2. Plan opt-in recruitment with criteria, outreach, scheduling, compensation, accessibility needs, and no pressure to join.
3. Design the session flow: consent, tech check, think-aloud instruction if optional, tasks, breaks, and debrief within the target duration.
4. Write neutral task prompts and an observation sheet for behavior, blockers, exact quotes, and facilitator notes.
5. Separate telemetry such as completion and timestamps from reported experience such as quotes and ratings, and mark missing instrumentation.
6. Dry-run the session, verify consent and recording choices, and prepare data handling and opt-out.
7. Run the debrief around what was clear, confusing, and worth changing, then report small-sample observations without claimed outcomes.

## STOP and escalation

- If consent or recording approval is missing, run notes-only or defer recording rather than proceeding.
- If learning questions cannot be measured with available tools, label the session exploratory.
- Stop and decline unauthorized recording, pressure-based recruitment, or claims that the session proves outcomes.

## Output contract

- Recruitment and session plan with timing and consent steps
- Scenario script and observation sheet
- Telemetry versus reported-experience table
- Debrief guide and privacy or limitation notes

## Degraded-mode fallback

- Use a remote moderated session with notes only and fewer scenarios.
- Run a small pilot with one facilitator, a short task list, and a debrief guide, marking missing telemetry as a limitation.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
