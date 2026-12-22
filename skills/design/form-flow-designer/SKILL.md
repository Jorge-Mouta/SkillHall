---
name: form-flow-designer
description: "Designs multi-step input and form flows, including field purpose, validation and recovery, save/resume, review and submission states, and accessible labels. Use when shaping a data-entry journey from first field through confirmation and handling errors or interruption. Do not use for checkout-specific audits, payment compliance review, or backend implementation."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "form-design,multi-step-flows,validation,accessibility,error-recovery,save-resume"
  status: "VERIFIED"
---

# Form Flow Designer

Produce an accessible multi-step form flow with justified fields, clear validation/recovery, interruption handling, and explicit review/submission states. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Data fields to collect and the decision or service each enables
- Step context, device constraints, and any known user interruption patterns
- Validation rules and conditional logic available from product/backend owners
- Requirements for save/resume, review, submission, and accessible error handling

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory every field with purpose, required/optional status, conditional rule, and who uses the data; remove or defer fields without a current purpose.
2. Group fields into steps around user decisions or tasks, with progress context, one primary action per step, and back navigation that preserves input.
3. Decide validation timing: inline after blur or attempt, submit-level summary for cross-field errors, and messages that state what is wrong and how to fix it.
4. Preserve user input on errors, move focus to the error summary or first invalid field, and associate messages with fields through accessible labels and descriptions.
5. Define save/resume behavior for drafts, including what is saved, when, where it resumes, expiry, and how users can discard; prevent duplicate submission.
6. Specify review and submission states: editable summary, pending state, success confirmation, failure/retry, and what happens if the session expires.
7. Check the flow with keyboard and screen reader on error, interruption, and long-input paths; mark rules that backend owners have not confirmed as provisional.

## STOP and escalation

- Stop when each field has a purpose, steps and validation/recovery are defined, save/resume and submission states are specified, and labels/error association are covered.
- If backend validation or save rules are unconfirmed, document provisional behavior and the exact questions to resolve rather than assuming final rules.

## Output contract

- Step-by-step flow map with field purpose and required/conditional status
- Validation, error-message, and recovery specification
- Save/resume, review, submission, and duplicate-submit handling
- Accessible labeling and focus behavior notes with open rule questions

## Degraded-mode fallback

- Use conservative draft saving and a clearly labeled 'not submitted' state when autosave semantics are unknown.
- If conditional logic is unavailable, keep the flow linear and mark deferred conditional steps as provisional.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
