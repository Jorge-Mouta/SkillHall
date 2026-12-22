---
name: game-save-state-auditor
description: "Audits player save data versioning, atomic persistence, corruption recovery, autosave and load roundtrips, and save-schema migrations. Use when reviewing local or player-facing save/load code and version migration steps. Do not use for backend database migration audits or server account storage design."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "save-data,persistence,versioning,migration,atomic-write"
  status: "VERIFIED"
---

# Game Save State Auditor

Review save versioning, atomic writes, recovery, and migration correctness. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Save/load source and save-format schema
- Migration scripts or version map
- Crash, corruption, and roundtrip test logs
- Autosave policy and slot configuration

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Identify the write path and check for temp-file write, flush, and atomic replace; flag direct in-place writes.
2. Map the version header and migration chain; verify ordered, idempotent steps that preserve unknown fields and avoid silent defaults.
3. Verify load validates checksum and structure before mutating game state.
4. Check autosave rotation, last-known-good fallback, and corruption quarantine.
5. Test roundtrips across versions and interrupted-write crash points.
6. Verify future-version and downgrade behavior rejects cleanly without partial parsing or overwriting the file.
7. Report with a concrete crash and version compatibility matrix.

## STOP and escalation

- Save format or migration code is absent; return a provisional policy checklist.
- Migration target schema is ambiguous; request the version map before claiming compatibility.

## Output contract

- Atomicity verdict with write-sequence evidence
- Migration chain risks and field-preservation gaps
- Recovery and roundtrip test matrix
- Unverified compatibility claims listed

## Degraded-mode fallback

- Provide a crash-injection test plan when runtime hooks are unavailable.
- If only one version sample exists, mark cross-version claims unverified.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
