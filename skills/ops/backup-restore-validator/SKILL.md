---
name: backup-restore-validator
description: "Validate whether backup and restore evidence actually supports recovery for specified systems and data. Use when checking backup coverage, artifact identity and checksums, dependency restoration, RTO/RPO results, and restore drill recency. Do not use for deleting or rotating backups, running destructive restores, or approving recovery from job exit codes alone."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "backup-validation,restore-drills,rto-rpo,checksum-verification,recovery-testing"
  status: "VERIFIED"
---

# Backup Restore Validator

Determine whether real backup and restore evidence proves recovery within stated RTO/RPO and coverage expectations. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- System/data inventory and RTO/RPO targets
- Backup coverage listing and artifact metadata/checksums
- Restore drill logs, timing, data-loss point, and dependency results
- Approved exclusions or known recovery constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory systems and data classes; map backups to each item and flag uncovered or excluded assets.
2. Identify the artifact used in the restore test by revision, timestamp, and checksum or manifest; reject identity gaps.
3. Confirm dependency restoration order and results, including services or stores needed after the primary database.
4. Compare measured restore time and data-loss point to supplied RTO and RPO; calculate misses only from supplied values.
5. Assess drill recency and scope; treat old or partial drills as unverified or partial evidence.
6. Check that the test plan is non-destructive; never delete production data or run late destructive steps.
7. Return a coverage/evidence verdict with pass, gap, and unverified items; request missing evidence rather than assuming success.

## STOP and escalation

- Return a gap register rather than a pass when checksums, restore logs, or dependency results are missing.
- Do not perform or recommend destructive deletion or an unisolated production restore.
- Defer final recovery acceptance to the system owner when RTO/RPO targets are undefined or disputed.

## Output contract

- Coverage matrix mapping inventory items to backup and restore evidence.
- Artifact identity findings: revision, timestamp, and checksum or manifest result.
- RTO/RPO and dependency results with pass, miss, or unverified status.
- Prioritized gaps and a non-destructive follow-up test plan.

## Degraded-mode fallback

- Produce a non-destructive restore-test plan and evidence checklist when drill logs are absent.
- Mark missing coverage or dependency evidence as a gap and request the specific artifact or log.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
