---
name: migration-guide-writer
description: "Writes developer upgrade and migration guides from breaking-change contracts, linking exact old-to-new API mappings, deprecation deadlines, verification steps, and rollback instructions Use when a library or API has a new version with breaking changes and users need a step-by-step upgrade guide grounded in actual contract diffs and changelogs Do not use for auditing drift between existing docs and code without an upgrade target (route to writing/docs-code-drift-auditor), reviewing API backward compatibility of a PR (route to code/api-contract-checker), or writing introductory tutorials."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "migration-guide,upgrade-docs,breaking-changes,deprecation,rollback"
  status: "VERIFIED"
---

# Migration Guide Writer

A changelog lists what changed; an upgrade guide gets a developer from A to B without downtime. Every breaking item needs old code, new code, behavior delta, and how to prove the migration worked. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Source version and target version pins with release dates and support/deprecation windows
- Contract diff or breaking-change list (endpoints, methods, config keys, data schemas, CLI flags)
- Before/after code snippets or type signatures for changed calls
- Runtime dependencies, deployment topology, and rollback constraints (database state, persisted payloads)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to save the complete upgrade guide as a Markdown document when a path is supplied.
- - `propose_diff` to show exact BEFORE/AFTER migration edits for each changed call pattern.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Open with Scope & Version Matrix stating exact from/to versions, minimum intermediate version required (e.g., must upgrade to v2.9 before v3.0 if bridge release exists), support end date of old version, and estimated reader effort with basis.
2. Separate changes into 4 tracks: (1) Mechanical replacements (rename/config move) safe for codemods or find-replace with stated caveats, (2) Code changes with behavior shifts (same syntax, different result — highlight loudly), (3) Data/persistence changes (schemas, serialization formats), and (4) Infrastructure/runtime prerequisites (minimum runtime version, OS or DB requirements).
3. Write a numbered Upgrade Sequence in dependency-safe order (prerequisites -> data/schema expand phase -> code/config update -> traffic switch -> cleanup/contract phase) rather than random changelog order.
4. For each breaking item include: Change ID (B1, B2...), Before snippet and After snippet (BEFORE/AFTER blocks), exact behavioral delta (units, defaults, error types, sync vs async), and Required Action (`CODEMOD`, `MANUAL_EDIT`, `CONFIG_ONLY`, `DATA_MIGRATION`).
5. Add a dedicated Database & State Compatibility section distinguishing expand-contract-safe changes from irreversible writes, and specify whether old app instances can read data written by new code during rolling deploys.
6. Give concrete Verification steps with real commands only where verified from supplied repo/config (mark unverified test commands as placeholders for team commands [ASSUMED]) and pass criteria (contract tests, canary error budget, smoke checks).
7. Close with Rollback steps per phase stating the exact point of no return (`POINT_OF_NO_RETURN` labeled clearly, e.g., after irreversible column drop or non-backward-compatible message write) and what backup/export or compensating step is required before crossing it.

## STOP and escalation
- STOP before claiming a migration is reversible after an irreversible schema drop or data format rewrite — label `POINT_OF_NO_RETURN` and require backup/restore verification.
- Never fabricate codemod package names, CLI flags, or official migration tool URLs not present in supplied docs — mark codemod availability [UNVERIFIED].
- STOP if source or target version is unpinned — version-specific upgrade instructions require exact version pair; tag draft provisional.
- ESCALATE to release owner when upgrade requires coordinated multi-service cutover with shared persisted state and no backward-compatible bridge exists.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Scope & Version Matrix (from/to pins, bridge requirement, old version EOL, effort basis)
- Sequenced Upgrade Steps with Change IDs and per-change BEFORE/AFTER code blocks and Required Action tag
- Behavioral Delta callouts (silent semantic shifts, changed defaults, error handling changes)
- Verification Commands/Checks with Pass Criteria and Rollback Plan with explicit `POINT_OF_NO_RETURN` markers
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If official migration guide is missing and only raw changelogs are supplied, reconstruct candidate steps from diff entries and tag unverified commands/snippets [ASSUMED] for team testing.
- When code before/after snippets are partial, show the smallest complete compilable-looking context (imports included) and mark surrounding boilerplate omitted.
- If runtime prerequisites are unknown, list 'Confirm runtime compatibility from release notes' as Step 0 blocking action rather than guessing minimum versions.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
