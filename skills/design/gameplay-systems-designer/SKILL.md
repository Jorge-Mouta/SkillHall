---
name: gameplay-systems-designer
description: "Design original repeatable gameplay loops, player verbs, consequential decisions, state transitions and feedback for action, platformer, strategy and simulation games. Use when defining a playable prototype, choosing genre mechanics, or designing observable playtest questions. Do not use for frame-loop code audits, RPG-specific progression curves, marketing or reproducing existing game assets."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "gameplay,game-design,mechanics,prototype,playtest"
  status: "VERIFIED"
---

# Gameplay Systems Designer

Layer 1 static contract verification only. Empirical effectiveness is unmeasured. Do not claim measured player outcomes.

## Scope
- In scope: original repeatable loops, player verbs, decision points, state transitions, feedback/progression interactions, prototype slices, playtest success signals.
- Broad genre contexts: action, platformer, strategy, simulation; preserve artistic and genre freedom.
- Out of scope: implementation code, game-loop code/performance audit, RPG-specific build/progression spreadsheets, narrative/dialogue writing, marketing, monetization, or copying existing title assets.

## Inputs
- Required: genre/tone context, target session or loop duration, player fantasy or intended feeling, at least one hard constraint (scope, platform feel, or production limit), and a success question for playtesting.
- Optional: references to original inspirations (not for reproduction), constraints, existing state model, telemetry/playtest access.

## Capability contract
- `read_target`: parse the brief and identify missing required inputs, constraints, and success question.
- `run_verifier`: check each proposed loop/verb/decision against constraints; check state transitions are explicit and feedback is observable; check playtest criteria are testable.
- `verify_state`: confirm the output separates design proposal from unmeasured claims and marks any assumption.
- `emit_report`: return structured sections: Brief, Core loop, Player verbs, Decisions, State transitions, Feedback/progression, Prototype slice, Playtest success criteria, Risks, Open questions.

## Protocol
1. Restate only supplied constraints and success question; label assumptions.
2. If a required input (genre context, duration, constraint, or success question) is missing, STOP and ask for it. Do not fill gaps with invented evidence.
3. Define the repeatable loop as a short cycle: player goal -> verb -> world/system response -> decision -> state change -> return to goal. State the loop period and exit condition.
4. List the few player verbs required by the proposed slice with purpose, input feel, and counterplay/risk; map each to a decision.
5. Name meaningful decisions as trade-offs (risk/reward, tempo, resource, positioning, information). When a decision is meant to be meaningful, test for dominance, including player knowledge and context.
6. Specify state transitions: before state, trigger, after state, observable feedback. Call out progression interactions without forcing an RPG spreadsheet.
7. Add a prototype slice: smallest playable scene, at least one loop repetition with a decision, state change and feedback cue.
8. Define playtest success criteria as observable signals (e.g., players can explain the goal, choose differently across runs, recover after failure). Keep criteria testable, not vanity metrics.
9. Preserve genre/artistic freedom: present options as rationales, not decrees; do not prescribe a specific art style or copy a known game.
10. Review the stated design constraints and evidence. Run actual supplied playtest checks only if available; otherwise use degraded mode.

## Hard STOP / escalation
- STOP if genre context, target duration, at least one hard constraint, or success question is missing.
- STOP if the request asks for code, a code audit, monetization, marketing, RPG progression spreadsheets, or reproduction of an existing title's assets/levels.
- Escalate to the user when constraints conflict (e.g., loop length vs. required content depth) or when the verifier cannot confirm a decision is non-dominant.

## Degraded mode
When playtests or telemetry are unavailable, produce a proxy playtest plan and explicitly mark outcomes as unmeasured. State which assumptions would need validation. Do not claim empirical effectiveness. When only a partial brief exists, produce a bounded design sketch tagged `unvalidated` and list the exact missing inputs before any recommendation.

## Output contract
- Return Markdown with the sections in `emit_report`; include a Constraints table, Loop diagram in text, Verb/Decision table, State-transition table, Prototype slice, Playtest criteria, Risks, Open questions.
- Mark unmeasured claims as `[unmeasured]` and assumptions as `[assumption]`.
- End with `Verifier: PASS|STOP|DEGRADED` and one-line reason.
- A PASS means the supplied constraints and design contract were reviewed; it does not establish that the game is enjoyable or empirically balanced. Never fabricate playtest results or validation.

## Fixtures
- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
