---
name: incident-response-planner
description: "Use when drafting an authorized incident triage, containment, recovery and communications plan with evidence preservation, owners and approval gates. Do not use for offensive tactics, live system changes, forensic execution, legal reporting decisions or contacting external parties; the boundary is a decision-ready plan with authorization gates and no autonomous action."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "incident-response,triage-planning,evidence-preservation,containment-gates,communications-plan"
  status: "VERIFIED"
---

# Incident Response Planner

Draft an authorization-gated triage, containment, recovery and communications plan while preserving evidence. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Incident report with observed facts, times, affected systems and known unknowns
- Asset, identity and data classification context relevant to scope
- Escalation roles, incident commander, legal/privacy/comms owners and authorization matrix
- Known constraints such as legal holds, customer commitments, logging availability and communication channels

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Separate confirmed observations from assumptions; assign a provisional severity or type only from supplied criteria and mark unknowns.
2. Define evidence preservation for relevant logs, volatile data and correspondence, including custodian, collection authorization, chain-of-custody and least-invasive capture.
3. Set triage sequence, owners, backups and timeboxes, with explicit criteria for escalating to incident commander or legal/privacy owners.
4. List containment options with expected disruption, rollback criteria and named authorization gates; do not execute or recommend destructive actions without review.
5. Define recovery validation: staged restoration, integrity checks, monitoring for recurrence and criteria for closing or continuing containment.
6. Draft internal communications and holding statements with approval routing; external, regulatory or public contact remains a draft for the authorized legal/comms owner.
7. Record open decisions, evidence gaps and decision log requirements so responders can update the plan as facts change.

## STOP and escalation

- If there is an immediate safety threat or ongoing destructive activity, escalate to the authorized incident commander or on-call owner instead of completing the plan.
- If the authorization matrix or incident commander is unknown, deliver a provisional plan with gates marked pending.
- Defer legal reporting, regulatory notification and external statements to the legal/privacy/comms owner.

## Output contract

- Incident plan with severity rationale, verified facts, assumptions and decision owners
- Evidence-preservation schedule with custodians, collection constraints and legal-hold notes
- Containment and recovery options with rollback criteria and authorization gates
- Communications routing matrix and draft internal messages; no external contact

## Degraded-mode fallback

- Issue a fast triage card covering evidence preservation, escalation contacts and containment authorization gates while the full plan is pending.
- Provide a provisional plan that separates verified facts from assumptions and lists decisions needed from the incident commander.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
