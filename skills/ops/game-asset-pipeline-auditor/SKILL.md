---
name: game-asset-pipeline-auditor
description: "Audits original game asset import and build pipelines for source-to-generated provenance, platform variants, naming, licenses, dimensions, memory, animation dependencies, and rebuild evidence. Use when reviewing repository assets, import settings, or build manifests. Do not use for generating or editing game art, audio, or animation content."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "asset-pipeline,build-evidence,licensing,platform-variants,dependencies"
  status: "VERIFIED"
---

# Game Asset Pipeline Auditor

Audit provenance, variants, licensing, dependencies, and rebuildability of game assets. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Asset manifest and source/generated tree
- Import and build scripts with platform presets
- License and provenance records
- Dependency references from scenes, controllers, and prefabs

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Build a source versus generated inventory; flag generated-only assets lacking a named source and rebuild command.
2. Verify each asset records license, source, and attribution needed for distribution.
3. Check per-platform variants: dimensions, compression, mip policy, and memory estimate against target budgets.
4. Trace animation, audio, and prefab dependencies; identify orphan and missing-reference risks.
5. Run or compare a clean rebuild from source, recording tool versions and output hashes.
6. Audit naming and folder conventions and duplicate variants.
7. Separate release blockers from cleanup items in the report.

## STOP and escalation

- Source art or license records are absent; mark provenance unverifiable rather than assume ownership.
- Build scripts are unavailable; provide a manifest checklist and request rebuild evidence.

## Output contract

- Source, generated, and license table with missing provenance
- Platform variant and dependency risk list
- Rebuild evidence status: reproduced or unverified
- Release blockers separated from cleanup items

## Degraded-mode fallback

- Use manual hash and dependency spot-checks if a clean rebuild is impossible.
- Mark memory estimates as unmeasured when target profile data is missing.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
