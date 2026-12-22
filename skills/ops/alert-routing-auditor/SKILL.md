---
name: alert-routing-auditor
description: "Audit alert rules and routing for actionable signals, clear ownership, urgency fit, grouping, suppression, runbooks, and test-firing evidence. Use when reviewing paging policies or diagnosing noisy or misrouted alerts from supplied rule exports and logs. Do not use for creating monitoring checks, acknowledging live pages, or claiming delivery results without test-fire records."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "alert-audit,on-call-routing,runbook-review,test-firing,alert-suppression"
  status: "VERIFIED"
---

# Alert Routing Auditor

Judge whether alert rules are actionable, owned, correctly routed, tested, and safe from avoidable storm behavior. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Alert rule export with labels, severity, thresholds, and timing
- Routing, ownership, escalation, grouping, inhibition, and silence policy
- Runbook links or text and ownership map
- Test-fire logs with timestamps and recipient/delivery results

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory rules by signal, severity, owner, threshold, and threshold duration.
2. Test actionability: tie each page to a user-impact or preventive action; flag noisy or low-signal pages.
3. Verify owner and escalation route against the ownership map and routing policy.
4. Check urgency fit: severity should match response expectation; flag P1 for low thresholds or non-urgent conditions.
5. Review grouping, inhibition, and suppression for storms and dependency outages; require scoped, time-bounded silences.
6. Validate runbooks for diagnosis and mitigation steps, not just a general wiki link.
7. Compare test-fire logs to intended recipient and timing; mark untested rules unverified and propose a controlled test.

## STOP and escalation

- Mark rules unverified and provide a test-fire plan when no test-fire logs exist; do not claim delivery success.
- Do not send live pages, acknowledge alerts, or change production routing as part of the audit.
- Stop if the rule export is incomplete enough that ownership or suppression cannot be evaluated.

## Output contract

- Rule inventory with severity, owner, signal, and actionability assessment.
- Routing, grouping, suppression, and runbook findings with evidence references.
- Test-fire status per rule: verified, failed, or unverified.
- Prioritized remediation and controlled re-test list.

## Degraded-mode fallback

- Provide a provisional rule triage table with gaps and a controlled test-fire request.
- Offer a minimal severity/ownership/runbook template for rules whose metadata is incomplete.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
