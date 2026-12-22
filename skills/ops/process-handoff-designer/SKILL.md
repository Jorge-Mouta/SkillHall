---
name: process-handoff-designer
description: "Designs a human operational handoff between roles with explicit entry and exit conditions, an owning role, acceptance evidence, escalation, and exception handling. Use when work crosses teams, queues, or shifts and both sides need a testable definition of done. Do not use for generic software project delivery, sprint planning, or organization design; those require separate delivery and people processes."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "operational-handoff,definition-of-done,role-ownership,escalation-path,exception-handling"
  status: "VERIFIED"
---

# Process Handoff Designer

Turn a vague queue transfer into a testable human handoff contract with clear ownership and acceptance. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Upstream and downstream roles, triggering event, and work item type
- Required evidence, systems, and acceptance constraints
- Known exceptions, failure modes, and escalation contacts
- Supplied timing or service constraints; otherwise label assumptions

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Identify the triggering event and boundary, and name a single owning role for each state plus a backup where supplied.
2. Define entry criteria as observable evidence with source and format, not words like complete or ready.
3. Define exit and acceptance checks, who verifies them, what counts as pass or fail, and the rework route.
4. Specify notification, queue, or status mechanism and any timing using supplied constraints only.
5. Define escalation triggers, the receiving escalation role, expected response, and stop-work conditions.
6. Enumerate exceptions such as missing evidence, partial completion, urgent bypass, and sensitive cases with an authorized decider and logging rule.
7. Test the contract against one normal and one exception scenario; verify each condition has an owner and evidence and no state is orphaned.

## STOP and escalation

- The downstream owner or trigger is unknown: deliver a provisional contract with a marked TBD owner and validation question.
- The request is a software delivery plan, project schedule, or org design: decline and route to the relevant delivery or people process.
- The request asks to approve policy, legal terms, or staffing decisions: provide the design only and refer approval to the authorized owner.

## Output contract

- A handoff contract table with stages, owning roles, entry criteria, exit criteria, and acceptance evidence
- An escalation and exception matrix with authorized deciders and logging
- Normal and exception test walkthroughs with identified gaps
- A short list of unresolved assumptions or decisions

## Degraded-mode fallback

- Deliver a handoff table with entry and exit evidence, marked assumptions, and open owner questions.
- Offer two options for the exception path and flag the decision needed from the process owner.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
