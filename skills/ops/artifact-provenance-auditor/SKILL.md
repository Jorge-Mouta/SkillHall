---
name: artifact-provenance-auditor
description: "Reviews supplied artifact evidence including digest, source revision, dependency and pipeline records, signature expectations, and promotion boundary to decide whether promotion is supported. Use when a release candidate must be traced from approved source and build pipeline to the exact artifact being promoted. Do not use for broad supply-chain trust scoring, vulnerability scanning, runtime deployment health, or incident response; those are separate reviews."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "artifact-provenance,digest-verification,source-traceability,promotion-gate,pipeline-evidence"
  status: "VERIFIED"
---

# Artifact Provenance Auditor

Determine whether a specific artifact's source, build, digest, and signature evidence supports crossing a promotion boundary. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Artifact reference and immutable digest, plus the claimed source revision or build
- Pipeline run record, builder identity, dependency lock or SBOM evidence, and build logs where supplied
- Signature or attestation evidence and the organization's stated acceptance policy
- Promotion source and target environments, with the boundary rule and approver

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Bind the case to immutable identity first: artifact repository or registry, digest, source commit, build run, and promotion path; treat mutable tags and labels as claims, not identity.
2. Trace the digest backward to the build that produced it; compare source revision, dependency lock or declared inputs, and builder identity against the approved pipeline record.
3. Check that dependency and base-image evidence corresponds to the same build, not a later edit or a different branch; note missing linkage instead of inferring it.
4. Evaluate digest, signature, or attestation evidence only against the policy the team supplied; if policy is absent or the signer scope is unknown, mark acceptance unconfirmed.
5. Test the promotion boundary: does the candidate digest equal the tested digest, and are source, pipeline, and approval records linked for that same digest?
6. Classify mismatches by type including source revision, build run, dependency state, digest, signer, or boundary, and block promotion only for concrete mismatches; list evidence gaps separately.
7. State what must be rebuilt, re-signed, or re-verified to clear the boundary, and record the exact evidence needed for a later decision.

## STOP and escalation

- Stop with a promotion hold when the candidate digest has no traceable build or conflicts with the approved source revision or pipeline.
- Stop provisional when signature policy or builder identity is missing; list what must be supplied without declaring trust or distrust.
- Stop at the boundary when the request becomes vulnerability triage, malware analysis, runtime health verification, or broad vendor trust assessment.

## Output contract

- An identity table linking artifact digest, source commit, build run, dependency or SBOM evidence, and signer.
- A promotion decision of supported, blocked, or provisional, with mismatch type and evidence gaps.
- Required remediation or evidence before the promotion boundary can be crossed.
- Boundary note separating this review from vulnerability scanning and runtime health.

## Degraded-mode fallback

- If the digest cannot be resolved, provide a manual reconciliation checklist for source, pipeline, and promotion records and leave promotion pending.
- If only a tag or build number is available, require digest resolution before any traceability conclusion.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
