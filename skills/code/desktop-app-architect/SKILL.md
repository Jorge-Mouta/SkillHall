---
name: desktop-app-architect
description: "Use when planning process boundaries, native-renderer communication, filesystem isolation, offline behavior, and platform integration for a desktop application. Do not use for generic web architecture, raw deployment automation, or detailed updater-manifest review. It yields an architecture decision record, IPC/filesystem policy, and verification plan rather than implementation code."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "desktop-architecture,process-isolation,ipc-security,filesystem-isolation,offline-architecture,platform-integration"
  status: "VERIFIED"
---

# Desktop App Architect

Design a defensible desktop process and privilege model with explicit native-renderer contracts and offline/platform constraints. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Product goal, primary user workflows, and supported desktop platforms
- Renderer/native framework or shell constraints and existing components
- Files/directories, local data, and OS integrations the app needs
- Distribution, offline, and update expectations; updater details may be deferred

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory trust zones and assets: renderer/web content, native main process, privileged helpers, local data, and external OS services; mark what is untrusted and what must never cross IPC.
2. Choose process boundaries and least privilege; keep filesystem, secrets, and shell execution in a privileged broker and deny renderer direct access to arbitrary paths, Node-style APIs, or OS commands.
3. Specify a typed IPC allowlist with request/response schemas, sender validation, size/rate limits, error mapping, and no generic eval/execute channel; record which messages are one-way.
4. Define filesystem broker rules: user-selected roots, canonical path resolution, symlink/TOCTOU checks, write permissions, and explicit consent for out-of-scope paths; include denial tests.
5. Decide offline/local state ownership, cache and conflict rules, crash/restart recovery, and the update boundary; defer signature and rollback details to the updater auditor.
6. Map platform integration behind adapters for menus, tray, file associations, permissions, and notifications; verify offline install/startup plus one denied-IPC and one path-escape case, flagging unverified OS behavior.

## STOP and escalation

- Stop when the process/trust-zone map, IPC allowlist, filesystem policy, offline/distribution boundary, and verification cases have named owners.
- If the request turns into generic web architecture, actual deployment automation, or detailed updater audit, hand off to the appropriate skill.
- When platform constraints are missing, provide a provisional architecture with explicit assumptions and verification questions rather than blocking.

## Output contract

- Architecture decision record with trust zones, process boundaries, and least-privilege rationale
- IPC allowlist contract and filesystem broker policy with denial and verification cases
- Offline/distribution integration notes, assumptions, and unresolved platform verifications

## Degraded-mode fallback

- Use a platform-neutral two-process baseline with a privileged broker and mark OS-specific adapters as provisional.
- Defer updater signing and rollback to code/desktop-update-auditor; if offline constraints are unclear, default to local-first with explicit sync boundaries.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
