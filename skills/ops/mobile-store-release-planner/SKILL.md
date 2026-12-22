---
name: mobile-store-release-planner
description: "Use when preparing a mobile app-store release: assets, signed build identity, test tracks, privacy declarations, staged rollout, readiness evidence, and current platform-rule verification from official docs. Do not use for actual submission, generating or storing signing secrets, raw deployment automation, or legal advice. It produces a ready or blocked release plan with an authorization gate, not store actions."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "mobile-release-planning,app-store-readiness,signed-build-checks,test-tracks,privacy-declarations,staged-rollout"
  status: "VERIFIED"
---

# Mobile Store Release Planner

Plan and evidence a staged mobile store release while verifying current platform rules and guarding submission authorization. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Target stores/platforms, app version/build, and desired release window
- Signed build identity references, bundle/application ID, and test-track status; never secrets
- Store assets and privacy/data-collection facts, including third-party SDK inventory
- Desired staged rollout, halt criteria, and named submission authorizer

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define release scope and ownership: stores, bundle/application ID, version/build, supported devices/OS, release window, test tracks, and the named person authorized to submit; do not accept secrets in chat or repo.
2. Verify current platform requirements from official store documentation as of the release date: metadata, screenshots, privacy/data-safety, tracking, content/age rules, account deletion, and encryption/export; record source section and checked date instead of relying on memory.
3. Check signed build identity and versioning: signing reference and provisioning/entitlements match bundle ID, build is uploaded to an internal or closed track, version/build is unique and monotonic, and release notes align; flag mismatches or missing evidence.
4. Prepare assets by locale and device class: icons, screenshots/previews, title/subtitle/description, support and privacy URLs, and accessibility text; verify no placeholder, stale year, or unsupported claim.
5. Reconcile privacy declarations with app behavior: data types, purposes, sharing, retention, tracking/consent, third-party SDKs, and deletion; resolve contradictions before release and flag legal questions for authoritative review.
6. Plan staged rollout and evidence gate: internal/closed test feedback, production percentages with crash/feedback halt thresholds, no irreversible-rollback assumption, support readiness, and a checklist marked verified, blocked, or unverified; actual submission waits for explicit authorization.

## STOP and escalation

- Stop when each target store has a verified, blocked, or unverified readiness checklist, privacy reconciliation, staged-rollout plan, and authorization gate.
- When current rules are uncertain, mark them for official-doc verification with owner and date; do not invent requirements or block the whole plan.
- Do not submit, upload production releases, request secrets, or provide legal conclusions; hand off to authorized release or legal owners.

## Output contract

- Per-store release readiness checklist with verified, blocked, or unverified status and evidence references
- Privacy declaration reconciliation and asset/version/signed-build checks
- Staged rollout and halt plan with an explicit submission-authorization gate

## Degraded-mode fallback

- Produce a provisional readiness checklist with rule checks marked pending official verification and keep production rollout at 0% until cleared.
- If signed-build or privacy evidence is missing, plan a test-track dry run and blocked production gate rather than assuming readiness.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
