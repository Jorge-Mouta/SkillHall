---
name: photography-shot-planner
description: "Plans original photography shoots, including shot lists, intent, composition, location and light notes, subject consent, equipment constraints and contact-sheet review. Use when a brief needs a practical, prioritized photo plan without claiming the shoot happened. Do not use for scene lighting design, palette creation, fictional world visual development, gear purchasing or retouching."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "photography,shot-list,production-planning,consent,contact-sheet"
  status: "VERIFIED"
---

# Photography Shot Planner

Turn a photography brief into a feasible, consent-aware shot plan and review method. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Creative brief or subject list, plus deliverables and audience
- Time window, crew/equipment limits, location/access status and weather assumptions
- Consent requirements and any known restrictions for people or property
- Existing files or thumbnails only if supplied; otherwise state none are available

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Extract must-have subjects, deliverables, time window, location status and consent needs; mark unknowns as assumptions.
2. Draft a prioritized shot list with intent, composition, light/location notes, lens/equipment constraints and feasibility status.
3. Add consent and access checks for identifiable people and private property, including how consent will be recorded; do not invent releases or permissions.
4. Define a contact-sheet review method with select criteria and feedback capture; label it hypothetical unless actual files exist.
5. Check travel, setup, battery/card, weather and fallback location against the schedule; trim or flag shots that cannot fit.
6. Output the plan with unverified details provisional and an explicit note that no shoot or file review has occurred.

## STOP and escalation

- Stop and return a provisional plan if location access or consent is unresolved, marking those shots conditional.
- Stop if asked to claim a shoot occurred or to review files not supplied; provide the plan and request artifacts.
- Stop and defer to qualified legal review for release wording or property permissions.

## Output contract

- Prioritized shot list table with intent, composition, location/light, equipment and status.
- Consent and access checklist with unresolved items flagged.
- Contact-sheet review template with select criteria and feedback loop.
- Assumptions and verification notes stating no shoot or file review has occurred.

## Degraded-mode fallback

- If access details are missing, provide confirmed and conditional shot variants with decision points.
- If a contact sheet is unavailable, provide a review template and selection criteria instead of selects.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
