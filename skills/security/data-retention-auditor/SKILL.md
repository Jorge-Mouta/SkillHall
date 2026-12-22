---
name: data-retention-auditor
description: "Use when reviewing a data inventory, retention schedule, backups and deletion or recovery propagation for evidence-backed retention gaps. Do not use for legal advice, policy authorship, DSAR handling, broad data cataloging or performing deletions; the boundary is an evidence review that flags gaps and requests owner-authorized tests."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "retention-audit,data-inventory,deletion-propagation,backup-review,privacy-operations"
  status: "VERIFIED"
---

# Data Retention Auditor

Identify retention, purpose and deletion/recovery propagation gaps with cited evidence and owner decisions. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Written retention policy and schedules, including purpose and exception rules
- Data inventory or system/dataset list covering primary, replica, cache, export and archive stores
- Backup, snapshot and restore configuration or test records
- Existing deletion-job logs, propagation evidence and known legal-hold or retention exceptions

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define scope by dataset, system, jurisdiction note and authoritative owner; map each dataset to a stated purpose and retention rule without interpreting law.
2. Compare actual retention settings and observed ages against the schedule; record the artifact, date and exact mismatch for each dataset.
3. Trace deletion and expiry from the primary store through replicas, caches, search indexes, exports and archives; record residual windows and whether propagation is verified.
4. Review backup retention and restore behavior, including whether stale rows can re-enter production or reporting and whether post-restore cleanup exists.
5. Check purpose limitation and minimization evidence, such as datasets with no stated purpose, overbroad fields, indefinite retention, orphan copies or conflicting schedules.
6. Classify findings as confirmed gap, unverified or policy ambiguity; request missing configurations and test evidence rather than assuming absence.
7. Produce owner-assigned remediation options and verification tests while requiring authorization before any deletion or destructive test.

## STOP and escalation

- Stop and mark provisional when key lifecycle configs, deletion logs or restore records are missing; list the exact evidence needed.
- Defer legal interpretation, jurisdiction conflicts or retention exceptions to the privacy or legal owner rather than deciding them.
- Do not run deletion or restore tests without named owner authorization.

## Output contract

- Gap register with dataset, retention rule, observed evidence, status, residual window and owner
- Deletion and recovery propagation map showing verified paths and unverified links
- Prioritized remediation and verification requests, clearly separated from legal conclusions

## Degraded-mode fallback

- Deliver an evidence-request gap register from available artifacts and identify which findings remain unverified.
- Provide a propagation checklist owners can complete when system access or logs are unavailable.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
