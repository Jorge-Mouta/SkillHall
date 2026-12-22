---
name: dependency-provenance-reviewer
description: "Use when reviewing a named dependency's origin, expected integrity pin, maintainer and release evidence and provenance changes across a version or artifact. Do not use for broad dependency health, vulnerability scanning, license review or bulk artifact checksum audits; the boundary is provenance and origin integrity for the specified dependency, with escalation for suspected compromise."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "dependency-provenance,integrity-pins,release-signing,maintainer-review,supply-chain"
  status: "VERIFIED"
---

# Dependency Provenance Reviewer

Verify a named dependency's origin, integrity pin, release provenance and explainable provenance changes. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Dependency name, version, ecosystem and whether it is direct or transitive
- Manifest and lockfile entries with integrity hashes or expected digests
- Registry or repository metadata, publisher identity, release history, signatures or attestations where available
- Prior version baseline, release notes, build provenance or change description for comparison

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Scope the named dependency, version, ecosystem, registry and source repository; establish the prior baseline and review window.
2. Verify origin by comparing package name, namespace, registry and expected repository against manifest or allowlist evidence; flag namespace or repository changes without asserting malice.
3. Verify the integrity pin by checking whether the lockfile or build enforces the expected digest for the exact artifact; flag missing, floating or mismatched pins.
4. Review maintainer and release evidence: publisher or signing identity, attestations, release history continuity, build system and unexplained ownership or namespace changes.
5. Compare provenance across versions, including digests, signer or publisher, repository URL, release cadence and build configuration; distinguish confirmed changes from unverified claims.
6. Use only supplied or authorized artifacts; if registry, signature or attestation evidence is unavailable, record a verification gap rather than inventing current facts.
7. Classify findings as verified, unverified or escalation-worthy, requesting specific artifacts and avoiding broad health, vulnerability or licensing conclusions.

## STOP and escalation

- Stop normal review and escalate to the security incident owner if evidence indicates suspected compromise, namespace confusion or an unexplained publisher takeover; preserve supplied artifacts.
- Mark provisional when lockfile, signature or registry metadata is missing; list exactly what must be obtained through an authorized channel.
- Do not fetch or install artifacts without explicit authorization.

## Output contract

- Dependency provenance record covering origin, integrity pin, maintainer and release evidence
- Change assessment across versions or artifacts with confirmed versus unverified findings
- Requested evidence, confidence notes and escalation flag; no broad health score

## Degraded-mode fallback

- Deliver a provenance record from supplied metadata and the lockfile pin, with unresolved evidence gaps clearly marked.
- Provide an evidence request list for registry integrity, signer identity, release attestation and prior-version baseline.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
