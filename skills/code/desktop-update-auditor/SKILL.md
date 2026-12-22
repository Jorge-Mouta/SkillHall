---
name: desktop-update-auditor
description: "Use when reviewing a desktop updater's manifest, integrity verification, version and rollback rules, interrupted-update retry, safe install path, and release evidence. Do not use for raw deployment automation, signing-key custody, or app-store submission planning. It returns an audit verdict with evidence gaps and concrete defects, not an updater implementation."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "desktop-updater-audit,update-integrity,rollback-safety,interrupted-update,safe-install-path,release-evidence"
  status: "VERIFIED"
---

# Desktop Update Auditor

Audit desktop update integrity, retry, rollback, install-path safety, and release evidence against explicit failure cases. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Updater manifest/channel policy, versions, and artifact metadata
- Signature, key rotation, and digest verification design; references only, never secrets
- Retry, staging, rollback, install-path, and privilege behavior
- Release evidence available: build logs, checksums, test records, or explicit gaps

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Establish the trust anchor: which signed root or manifest authorizes updates, how signatures are verified before parsing/install, how keys rotate or revoke, and whether transport TLS is being mistaken for payload integrity.
2. Check version and channel rules: monotonic version/build ordering, channel isolation, anti-downgrade enforcement, rollback eligibility, and data/schema compatibility; reject unsigned downgrade paths.
3. Audit artifact integrity and staging: digest covers the exact installed payload, verification fails closed, staging is app-owned and atomic, symlinks/TOCTOU and path traversal are rejected, and permissions follow per-user versus system install.
4. Exercise interrupted retry: partial downloads, disk-full, network loss, crash during verification or swap, idempotent retry, cleanup, and health check with automatic revert or safe retry; avoid boot loops and duplicate installs.
5. Reconcile release evidence: map each claim to build, signing identity, manifest, artifact digest, channel assignment, test or tabletop result, and known gaps; label unverified claims instead of assuming.
6. Issue a verdict: accept, accept with conditions, or reject with severity and exact failure scenario; specify minimal verification for each gap and route implementation or deployment elsewhere.

## STOP and escalation

- Stop once every claimed integrity, retry, rollback, and install-path property is marked verified, defective, or evidence-gapped.
- Do not require private signing keys, a live update server, or publishing access; reference-only evidence is enough for conditional review.
- Hand off raw CI/CD automation, key custody, or updater implementation to the appropriate skill.

## Output contract

- Audit verdict plus severity-ranked defects tied to concrete failure scenarios
- Integrity/version/retry/rollback/install-path verification matrix with evidence references or gaps
- Release evidence gap list and minimal next checks, with no deployment actions

## Degraded-mode fallback

- Perform a static manifest and design tabletop, marking runtime and signing claims as unverified until evidence arrives.
- If only partial evidence exists, give a conditional verdict with the smallest safe test set.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
