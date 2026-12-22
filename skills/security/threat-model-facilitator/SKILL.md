---
name: threat-model-facilitator
description: "Facilitates a bounded architecture threat model covering assets, actors, data flows, trust boundaries, realistic misuse cases, mitigations, and test evidence. Use when a design or meaningful change needs a defensive security review with clear scope and residual-risk tracking. Do not use for exploit instructions, penetration testing, compliance certification, or an unbounded enterprise security program."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "threat-modeling,trust-boundaries,defensive-design,misuse-cases,test-evidence,data-flow"
  status: "VERIFIED"
---

# Threat Model Facilitator

Produce a scoped, defensive threat model that links assets and boundaries to realistic misuse cases, mitigations, and concrete verification evidence. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Bounded system scope, version or change description, out-of-scope items, and review goal
- Architecture description or diagram covering components, data stores, queues, and external dependencies
- Asset and data classifications, actors, entrypoints, and trust boundaries
- Existing controls, assumptions, and known accepted risks

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Agree the bounded scope, system version, assumptions, out-of-scope items, and assurance goal before enumerating threats.
2. Inventory assets and data classes, actors including external users, administrators, insiders, and third parties, plus entrypoints and dependencies.
3. Draw data flows and mark trust boundaries across browser, API, services, storage, queues, administrative paths, and third-party integrations.
4. Derive realistic misuse cases from actor goals and boundary crossings; describe conditions and defensive impact without providing exploit steps.
5. Map existing controls and assumptions to each misuse case; identify gaps and rank by plausible impact and likelihood within the scoped context.
6. Propose mitigations tied to specific components and define test evidence, such as negative authorization tests, signature checks, audit alerts, configuration verification, or staging validation.
7. Record residual risks, open questions, owners, and review triggers; avoid claiming controls are verified when evidence is missing.

## STOP and escalation

- If scope is unbounded, bound it provisionally to the named system or change, list exclusions, and continue rather than stalling.
- Stop and decline requests for exploit steps, live attack execution, or credential collection; provide defensive misuse descriptions instead.
- Defer compliance certification, legal conclusions, or enterprise-wide risk acceptance to the appropriate authoritative reviewer.

## Output contract

- A bounded scope statement with assets, actors, data flows, and trust boundaries
- Misuse cases with existing controls, gaps, ranked mitigations, and owners
- Concrete test evidence or verification steps for each priority mitigation
- Residual risks, assumptions, and triggers for re-review

## Degraded-mode fallback

- If architecture details are incomplete, create a provisional model with explicit assumptions and mark flows needing confirmation.
- If test evidence is unavailable, specify the exact tests and expected observations as open verification items.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
