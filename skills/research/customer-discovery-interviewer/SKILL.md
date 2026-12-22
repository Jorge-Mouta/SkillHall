---
name: customer-discovery-interviewer
description: "Plan and run evidence-grounded, neutral customer discovery interviews with recruitment, consent, probes, synthesis, and decision implications. Use when you need to understand a customer problem or workflow before committing to a product decision. Do not use for sales demos, pitching, usability testing, NPS surveys, or recruiting beta testers."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "customer-discovery,interviewing,qualitative-research,consent,evidence-synthesis"
  status: "VERIFIED"
---

# Customer Discovery Interviewer

Produce a neutral interview plan and decision-ready synthesis that separates evidence from assumptions without pitching. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Decision the interviews should inform
- Target role or segment and recruitment constraints
- Current assumptions and existing evidence
- Time, consent, and recording constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. State the decision and list assumptions that interviews must test; mark each as untested.
2. Define eligibility and write a short screener that excludes prospects unlikely to have relevant experience.
3. Draft consent language covering voluntariness, skipping questions, recording, retention, withdrawal, and quoting.
4. Build a neutral guide that asks about recent behavior and workarounds before opinions; include probes for who, what, cost, and alternatives.
5. Run sessions with verbatim notes, separate observation from interpretation, and record disconfirming evidence.
6. Synthesize into themes with counts, negative cases, confidence, and decision implications; label small samples provisional.
7. Recommend next interviews or decision gates rather than forcing a roadmap conclusion.

## STOP and escalation

- Stop when the decision is supported, themes repeat, and negative evidence is recorded; otherwise continue to a defined interview count.
- Stop and decline or pause when consent is refused or recording permission is missing.
- If access is limited, deliver a provisional synthesis that states what remains unverified.

## Output contract

- Neutral interview guide with consent script and probes
- Recruitment screener and eligibility criteria
- Evidence table with themes, negative cases, and confidence
- Decision implications and next evidence steps

## Degraded-mode fallback

- Use 3-5 async written interviews or existing support transcripts as weaker evidence and mark the sample limitation.
- Return the guide, screener, and consent text without synthesis when no interviews have been run.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
