---
name: config-drift-auditor
description: "Audit configuration drift by comparing an authoritative declared deployment source with an authorized observed source for the same environment and release. Use when classifying replicas, image tags, feature flags, or environment-isolation differences and documenting evidence. Do not use for reading secret values, applying automatic remediation, or comparing unrelated environments as production drift."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "config-drift,deployment-audit,release-revision,environment-isolation,drift-triage"
  status: "VERIFIED"
---

# Config Drift Auditor

Classify declared-versus-observed deployment differences for the same environment and release without touching secrets or making changes. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Declared deployment config and release revision
- Authorized observed source for a named environment and revision
- Environment inventory and approved exception list
- Non-sensitive comparison scope and redaction constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Confirm the declared source and release revision, then obtain an authorized observed source for the same environment.
2. Normalize fields and compare only within the approved non-sensitive scope; reject staging-to-production comparisons.
3. Record each difference with declared value, observed value, field, environment, and revision.
4. Classify drift as approved exception, unapproved, environment-isolation violation, or unverifiable due to redaction.
5. Check release revision alignment and flag mismatches separately from config differences.
6. Escalate secret-bearing exports as a handling defect; never reproduce values or request credentials.
7. Return evidence and owner/change-path recommendations only; do not apply remediation or delete data.

## STOP and escalation

- Return drift hypotheses clearly labeled unverified when no authorized observed source or revision is supplied.
- Do not access secret values, request credentials, or inspect plaintext secrets in exports.
- Do not execute remediation, rollback, or deletion; hand off a change request instead.

## Output contract

- Drift table with declared, observed, environment, revision, and classification.
- Environment-isolation and revision-alignment findings.
- Evidence limitations and any secret-handling or redaction notes.
- Owner/change-path recommendation with no applied changes.

## Degraded-mode fallback

- Provide a normalized comparison checklist and a drift evidence table with unverified fields marked.
- Request a redacted or key-presence-only authorized export when sensitive values are present.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
