---
name: mobile-notification-designer
description: "Use when designing user-consented mobile notifications, including priority, frequency caps, quiet hours, opt-out controls, accessibility, and fallback channels. Do not use for sending pushes, writing growth-spam campaigns, or implementing push delivery infrastructure. It produces a notification policy and verification matrix, not live sends or backend code."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "mobile-notifications,notification-consent,quiet-hours,frequency-caps,accessible-notifications,opt-out-design"
  status: "VERIFIED"
---

# Mobile Notification Designer

Design useful, consented mobile notifications with explicit priority, frequency, quiet-hour, accessibility, and fallback rules. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- User journeys and candidate notification events with user value
- Consent assumptions and audience needs, including transactional versus optional content
- Platform capabilities and known constraints; accessibility and fallback needs
- Desired controls: categories, pause, frequency, quiet hours, and opt-out

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Build a notification inventory: for each event name the user benefit, trigger, urgency, content owner, and whether it is transactional or optional; delete events with no clear benefit.
2. Separate consent by category, keep optional or marketing defaults off, and never use prechecked bundling or repeated permission prompts; define consent capture, proof, and easy withdrawal.
3. Assign priority tiers of time-sensitive, normal, and digest/silent with channel behavior and interruption rules; reserve high priority for explicit time-bound value and respect OS focus/DND without making it the only control.
4. Set frequency policy: per-category caps, dedupe keys, cooldowns, batching, per-user time zone, quiet hours with boundary behavior, and user overrides; include a no-notification path.
5. Design controls and accessibility: per-category opt-out, pause/vacation, preview, plain language, screen-reader labels/actions, no color-only urgency, sound/haptic alternatives, and content understandable without opening.
6. Define fallback and verification: in-app inbox as default fallback, email/SMS only with separate consent and cost disclosure, permission-denied degradation; test quiet hours/time zones, caps, dedupe, opt-out latency, DND, and accessibility, never claiming unmeasured engagement gains.

## STOP and escalation

- Stop when every notification has a value, consent, priority, frequency, opt-out, and fallback rule, with a verification matrix.
- Use provisional assumptions for missing platform behavior; do not block for missing live push credentials.
- Do not send notifications, configure production campaigns, or write backend delivery code; hand those off.

## Output contract

- Notification inventory tying each event to benefit, category, consent state, priority, and content
- Policy table for frequency caps, dedupe/cooldown, quiet hours/time zones, pause, and per-category opt-out
- Accessibility and fallback specification plus verification matrix for denial, DND, caps, and opt-out

## Degraded-mode fallback

- Route important updates to an in-app inbox or pull model and keep optional push off until consent and preference controls are implemented.
- If push permission is denied, degrade to in-app or independently consented email/SMS; never loop permission prompts.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
