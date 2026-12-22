---
name: mobile-privacy-auditor
description: "Use when reviewing mobile app permission and data-flow inventories, third-party SDK behavior, telemetry disclosures and user controls against supplied evidence and current official platform requirements. Do not use for legal certification, privacy policy drafting, runtime penetration testing, manifest edits or backend retention audits; the boundary is an evidence-based discrepancy review with verification gaps."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "mobile-privacy,permission-review,sdk-telemetry,disclosure-review,user-controls"
  status: "VERIFIED"
---

# Mobile Privacy Auditor

Review mobile permissions, SDK data flows, disclosures and user controls with explicit verification limits. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- App manifests or Info.plist and permission declarations for the target app version
- SDK and dependency inventory with versions and known data-collection behavior
- Store privacy labels, Data safety responses, privacy policy text and consent flows
- Telemetry or data-flow inventory plus user-control specifications for consent, tracking opt-out and deletion

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Establish app version, platform and evidence baseline; verify applicable platform requirements from current official documentation and record the source and retrieval date or mark verification unavailable.
2. Inventory declared and runtime permissions and sensitive APIs, mapping each to a user-facing feature, purpose, consent timing and minimization need.
3. Inventory third-party SDKs and telemetry events or identifiers; record initialization timing, data types, purpose, sharing, retention and consent gating using version-specific documentation or team-supplied test evidence.
4. Compare actual inventory against App Store privacy labels, Google Play Data safety, privacy policy and in-app notices; flag missing, contradictory or unverified data types.
5. Review user controls such as granular permissions, consent withdrawal, tracking opt-out, account deletion and data access; verify each control maps to the relevant data flow.
6. Check platform-specific requirements that apply to the app, such as tracking permission, foreground-service disclosure or exact-alarm justification, only when supported by evidence and current official guidance.
7. Record findings as confirmed discrepancy, unverified behavior or legal-review item, with requested artifacts and no certification.

## STOP and escalation

- Mark provisional when SDK versions, event schemas or runtime behavior evidence is missing; list the artifacts needed.
- If current platform requirements cannot be verified from authoritative documentation, record a verification gap rather than claiming compliance.
- Defer legal interpretation, children's-privacy conclusions and certification requests to counsel or the privacy owner.

## Output contract

- Permission and data-flow inventory with feature purpose, consent timing and evidence
- SDK telemetry inventory and disclosure discrepancy table with status and confidence
- User-control review and platform-requirement verification notes with sources, dates and gaps
- Requested evidence and legal-review items, without certification

## Degraded-mode fallback

- Deliver a static discrepancy review from manifests, SDK documentation and disclosures, with runtime tests listed as unverified.
- Provide an evidence request list for each permission, SDK and disclosure mismatch.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
