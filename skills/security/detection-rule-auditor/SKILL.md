---
name: detection-rule-auditor
description: "Audit SIEM and EDR detection rules (Sigma, KQL, SPL, and structured alert logic) and log-source coverage against threat hypotheses for telemetry blind spots, brittle static indicators, false-positive alert fatigue, missing required log fields, and untested validation cases. Use when reviewing detection rules before production rollout, tuning noisy SOC alerts, or mapping log coverage gaps. Do not use for auditing PII redaction in application logs (route to security/privacy-pii-auditor), general service observability SLOs (route to ops/observability-logging-auditor), or crafting defensive-evasion malware."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "siem,detection-engineering,sigma,kql,attck,soc,alerting"
  status: "VERIFIED"
---

# Detection Rule Auditor

Audit defensive detection rules and their log-source coverage against explicit threat hypotheses, so blind spots, brittle logic, and untested alert paths are surfaced before production rollout. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Detection rules under review in their native form (Sigma, KQL, SPL, or structured alert logic) plus rule names, severities, and owners
- Threat hypotheses each rule claims to cover, with adversary technique mapping where available
- Log-source inventory: sources feeding the SIEM or EDR, fields present per source, ingestion latency, and known gaps
- Tuning history, false-positive examples, suppression or exception lists, and alert triage outcomes
- Validation evidence: test events, replay results, or exercise records showing each rule firing and not firing as intended

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Restate each rule as a testable hypothesis: the malicious behavior it intends to detect, the telemetry it depends on, and the expected alert outcome. Flag rules whose intent cannot be stated in one sentence.
2. Check required log fields: verify every field the rule logic references is present in the named log sources, fresh, and correctly typed; list missing or renamed fields as blocking defects.
3. Map coverage against the hypothesis set (such as ATT&CK techniques in scope) and inventory telemetry blind spots where no rule and no log source exists. Separate "no log" gaps from "log present, no rule" gaps.
4. Review rule logic for brittle static indicators: hardcoded single values, exact strings, or one-host literals that break on routine change. Recommend behavioral or threshold-based conditions where the hypothesis allows, without writing evasion guidance.
5. Assess false-positive and alert-fatigue risk: require benign explanations, exception hygiene, and expected firing volume; propose tuning, aggregation, or severity changes tied to observed triage data rather than guesses.
6. Verify validation cases: each rule needs positive cases (should fire), negative cases (should not fire), and edge cases such as missing fields or delayed ingestion. Mark rules with no validation evidence as untested, not effective.
7. Check operational readiness: ownership, runbook or triage notes, suppression expiry, severity consistency, and change control for rollout. Record residual blind spots with owners and planned telemetry or rule work.

## STOP and escalation

- Stop and decline any request to craft defensive-evasion malware, disable detections on production systems, or blind a SOC; provide defensive coverage analysis instead.
- If log-source inventory or field definitions are unavailable, mark coverage conclusions as provisional and list the exact inventory items required to confirm them.
- Do not certify that an environment is "fully covered"; escalate residual-risk acceptance to the detection owner or SOC lead with the gap list attached.
- If a rule cannot be parsed or its required fields cannot be verified, report it as unauditable rather than assuming it works.

## Output contract

- Rule-by-rule verdicts: hypothesis, required fields checked, logic risks, false-positive risk, and validation status per rule
- Coverage map: hypotheses or techniques covered, blind spots split into missing-log versus missing-rule, with owners
- Tuning recommendations: concrete logic, threshold, exception, or severity changes with the evidence behind each
- Validation plan: positive, negative, and edge test cases still to run, with expected outcomes
- Rollout decision: ready, ready with tracked gaps, or not ready, with residual risks and triggers for re-review

## Degraded-mode fallback

- If validation evidence is unavailable, specify the exact test events and expected observations as open items; do not claim effectiveness.
- If log inventory is incomplete, audit the rules against stated assumptions and mark every field-presence conclusion provisional.
- If tuning or triage history is missing, assess false-positive risk qualitatively and label the volume estimate as unverified.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
