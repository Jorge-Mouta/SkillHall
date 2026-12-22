---
name: community-governance-planner
description: "Design community governance covering roles, behavioral policy, moderation and appeals, participation, feedback triage, escalation, and consent. Use when a team needs a written governance plan for a forum, chat, or membership community. Do not use for executing moderation actions, accessing private messages, legal advice, or developer onboarding."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "community-governance,moderation-policy,roles-permissions,escalation,consent"
  status: "VERIFIED"
---

# Community Governance Planner

Produce a consent-aware community governance and moderation plan without taking live moderation actions. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Community purpose, audience, and platform capabilities
- Policy boundaries, privacy and consent constraints, and legal review contacts (supplied)
- Moderation capacity, coverage hours, languages, and escalation chain
- Existing rules or incident examples, if supplied

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Clarify community purpose, audience, spaces, and who owns policy; mark missing policy or legal review as required before launch.
2. Define roles and least-privilege permissions: member, contributor, moderator, admin, policy owner; separate content decisions from account decisions.
3. Write behavioral policy with prohibited conduct, severity tiers, evidence handling, permitted responses, appeals route, and confidentiality; avoid requiring private-message access or secrets.
4. Design participation and feedback triage: intake forms, public versus private handling, response labels, prioritization, and status updates.
5. Create an escalation matrix by severity and risk, with coverage hours, handoff to policy or legal owners, and emergency safety routes; note this is a plan, not an executed action.
6. Specify consent and data handling: what members are told, opt-outs, retention, and no removal, ban, or external contact without authorized human action.
7. Verify with tabletop scenarios: harassment report, doxxing threat, spam raid, and appeal; confirm each has owner, evidence rule, response tier, and escalation; list unresolved policy gaps.

## STOP and escalation

- Stop once roles, policy tiers, triage, escalation, consent, and tabletop verification are documented, with gaps marked provisional.
- Stop and refuse live moderation actions such as ban, delete, or report real users, or access to private messages; provide the decision path instead.
- If legal or safety requirements are unclear, stop short of definitive policy and flag policy or legal review.

## Output contract

- Role and permission matrix
- Moderation policy with severity tiers, evidence, appeals, and confidentiality
- Feedback triage and escalation path with consent rules
- Tabletop verification notes and unresolved policy or legal questions

## Degraded-mode fallback

- Deliver a policy-only draft with explicit assumptions and a review checklist for policy and legal owners.
- Provide a tabletop scenario pack and role matrix when platform details are missing.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
