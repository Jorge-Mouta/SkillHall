---
name: cross-platform-storage-auditor
description: "Reviews cross-platform app storage where durable records must survive multiple operating systems: platform-specific locations, sandbox permissions, shared record identity, upgrade and migration atomicity, and Unicode or case-sensitive path compatibility. Use when an existing storage layer or migration proposal spans targets and needs a defect-focused portability review. Do not use for cloud schema migrations, penetration testing, or any filesystem mutation without explicit permission."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "cross-platform,app-storage,path-portability,schema-upgrade,sandbox-permissions,unicode-paths"
  status: "VERIFIED"
---

# Cross Platform Storage Auditor

Find portability, collision, permission and upgrade defects in storage shared across operating systems. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- storage code, adapter configuration and platform target list
- record schema plus upgrade and migration history
- sample file names, Unicode forms, case variants and permission states
- known platform-specific bug reports if available

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Enumerate every target platform and the platform API or adapter used to resolve app data locations; flag hand-built paths.
2. Map durable record identity, display name, file name and metadata so collisions are checked independently.
3. Check that permissions are app-scoped or user-selected and persist only as long as the platform allows.
4. Review the upgrade path for temp-write, validation, atomic replace, backup and rollback; flag in-place rewrites and overwrites.
5. Test Unicode normalization, case behavior, reserved names, trailing dots or spaces, path length and traversal.
6. Report defects with concrete reproduction cases; do not edit files during review.
7. Identify minimal compatibility tests for each target.

## STOP and escalation

- Stop when paths, identities, permissions and upgrade behavior are covered for the named targets.
- If the target list or schema is incomplete, deliver provisional findings and list the missing inputs.
- Do not run migrations or mutate user files.

## Output contract

- Portability findings per platform with evidence and severity
- Collision and normalization test cases
- Upgrade and migration safety requirements including rollback
- Permission boundary and evidence gaps

## Degraded-mode fallback

- If runtime access is unavailable, review code or spec and mark behavior as unverified on device.
- If a platform target is unknown, exclude it from conclusions and state the exclusion.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
