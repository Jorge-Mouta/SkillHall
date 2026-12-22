---
name: technical-tutorial-designer
description: "Author a procedural tutorial that starts at a normal entry point, states prerequisites and version constraints, gives reproducible steps with expected outputs, and includes recovery paths. Use when the job is to teach one concrete technical task from supplied setup, commands, and behavior. Do not use for README marketing copy, API reference, release notes, or setup paths and flags that are not grounded in supplied facts."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "technical-writing,procedural-tutorial,prerequisites,version-constraints,troubleshooting,verification"
  status: "VERIFIED"
---

# Technical Tutorial Designer

Write a grounded, runnable tutorial that helps a reader complete one technical task and recover from named failures. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Task outcome and intended reader
- Supported versions, platforms, and normal entry point
- Supplied commands, inputs, and expected observable outputs
- Known errors, recovery actions, and constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. State one task outcome, the starting state, and a prerequisite checklist; label any version or platform fact that was not supplied as needing confirmation.
2. Start at the normal entry point supplied for the tool and keep required actions in order; do not invent flags, menus, file paths, credentials, or hidden setup steps.
3. Write one action per numbered step with exact input or command and the expected observable output; place version constraints beside the steps they affect.
4. Add a verification after each major phase that confirms the prior state before the reader continues; distinguish expected output from error symptoms.
5. For each named failure, give a safe diagnosis, a recovery or rollback, and when to stop; do not recommend broad permission changes, destructive resets, or sharing secrets.
6. Mark placeholders clearly and keep optional variations separate so the main path stays reproducible.
7. Walk the sequence once checking prerequisites-before-use, ordering, output-to-next-step continuity, and unverified claims; flag anything that still needs testing.

## STOP and escalation

- Stop when each step has a prerequisite or prior state, exact action, expected output, verification, and next state, or is explicitly marked unverified.
- Stop if the supplied entry point, versions, or commands are too incomplete for a safe path; deliver a draft with labeled gaps and no invented details.

## Output contract

- Tutorial with one outcome, prerequisites, and version or platform constraints
- Numbered steps with exact commands or inputs and expected observable outputs
- Verification points and a recovery table for named failures
- Explicit gaps, placeholders, and untested assumptions

## Degraded-mode fallback

- If expected output is missing, use a neutral observation prompt such as what the reader should see and flag it for verification rather than inventing output.
- If version support is unknown, mark the constraint as must-confirm and keep platform-specific branches explicit.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
