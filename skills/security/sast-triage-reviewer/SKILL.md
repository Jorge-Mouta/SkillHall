---
name: sast-triage-reviewer
description: "Triage SAST, DAST, and OWASP static-analysis alert backlogs by verifying data-flow reachability and trust-boundary exposure to separate exploitable true positives from false positives, deduplicating shared root causes, and sequencing minimal verified fixes with regression tests. Use when clearing noisy security scanner findings, prioritizing AppSec PR alerts, or documenting justified false-positive suppressions. Do not use for reconciling third-party dependency CVE applicability (route to security/cve-scope-reconciler), scanning raw repositories for leaked secrets (route to security/secret-leak-scanner), or greenfield architecture threat modeling (route to security/threat-model-facilitator)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "appsec,sast,dast,owasp,triage,vulnerability-management"
  status: "VERIFIED"
---

# SAST Triage Reviewer

Produce a provenance-preserving triage ledger that converts scanner alerts into reachable true positives, root-cause clusters, minimal verified fixes, and justified suppressions. Analysis is defensive and uses no weaponized payloads. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Bounded alert batch with stable alert IDs, scanner name and version, rule or CWE identifier, OWASP category, file, line, and reported severity
- Relevant source files, call sites, framework configuration, and route or entrypoint definitions
- Trust-boundary map, authentication and authorization guards, validation, encoding, and sanitizer implementations
- Repository suppression policy, release constraints, and regression-test harness availability

## Abstract Capability Contract

- `read_target` to inspect the alert export, source context, and binding triage constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve alert provenance, distinguish verified reachability from assumptions, and confirm every disposition against its constraints.
- `emit_report` to deliver the triage decisions, fix sequence, and suppression rationale with evidence and next action.

## Execution protocol

1. Bound the batch and inventory every alert with its stable ID, rule metadata, location, and scanner version; record the disposition set up front: true positive, duplicate, false positive, or needs evidence.
2. For each alert, trace the tainted source through assignments, wrappers, and helpers to the sink; note each validation, encoding, parameterization, or framework escaping step encountered along the path.
3. Identify the trust boundaries crossed from entrypoint to sink, including untrusted request fields, stored data, inter-service messages, and privileged internal callers; distinguish attacker-controlled values from trusted configuration.
4. Confirm reachability from a real entrypoint using route definitions, guards, feature flags, and build conditions; classify false positives caused by dead code, unreachable branches, sanitized flows, or scanner model gaps with specific evidence.
5. Deduplicate alerts that share one root cause, helper, or sink into a canonical finding with all child alert IDs preserved; never drop an alert ID without a recorded disposition.
6. Rank canonical findings by verified reachability, trust-boundary exposure, and realistic defensive impact within the OWASP category; place unverified high-severity alerts in a separate evidence-needed queue rather than asserting exploitability.
7. Specify minimal fixes at the boundary: parameterized queries, context-aware output encoding, server-side authorization checks, safe deserialization configuration, or explicit allowlists; prefer local corrections over bulk rule suppressions.
8. Pair each fix with a deterministic regression test using benign representative inputs, a positive functional test, and a static re-scan acceptance criterion; document justified suppressions with rationale, scope, owner, and review expiry.

## STOP and escalation

- Stop and decline requests for working exploit payloads, weaponized proof-of-concept code, or attacks against systems; provide reachability reasoning and defensive test criteria instead.
- If source context, callers, or configuration are missing, mark the alert as needs evidence rather than guessing reachability or issuing a suppression.
- Do not apply blanket rule suppressions or edit scanner thresholds to clear a backlog; escalate disputed rule behavior to the AppSec owner with reproducible evidence.
- Defer third-party dependency CVE applicability to security/cve-scope-reconciler, secret scanning to security/secret-leak-scanner, and architecture threat modeling to security/threat-model-facilitator.

## Output contract

- Triage ledger mapping every input alert ID to exactly one disposition with evidence and owner
- Verified data-flow and trust-boundary rationale for each true positive and false positive
- Root-cause clusters with canonical finding IDs and deduplicated child alert IDs
- Prioritized minimal fixes, paired regression tests, and re-scan acceptance criteria
- Justified suppressions with expiry, plus an evidence-needed queue and residual risks

## Degraded-mode fallback

- If call-graph or entrypoint context is incomplete, classify affected alerts as needs evidence and list the exact files or configuration to inspect.
- If the test harness is unavailable, specify the exact regression tests and expected assertions as open verification items.
- If an artifact, test, or measurement is unavailable, state that evidence is pending; do not claim a verified fix or live scan result.
- After lost session context, re-read the alert export and recorded dispositions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
