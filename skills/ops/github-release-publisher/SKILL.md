---
name: github-release-publisher
description: "Plans, publishes, verifies, and corrects GitHub Releases with version-parity checks, reproducible asset digests, direct-download verification, and superseded-release cleanup Use when preparing, publishing, verifying, or correcting a GitHub Release, including tag and target-branch parity, Latest label control, reproducible asset digests and SHA-256 checks, direct-download URL checks, factual commit-derived release notes, or auditing superseded releases Do not use for general commit or PR hygiene (route to ops/git-pr-workflow), browser extension store submission (route to ops/extension-store-publisher), standalone SemVer changelog writing (route to writing/changelog-release-notes), project license selection or multi-surface license parity (route to ops/project-license-advisor), signing-key custody, force-pushing protected branches, or destructive release deletion without explicit owner confirmation."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "github-releases,release-assets,sha256-verification,version-parity,release-hygiene"
  status: "VERIFIED"
---

# GitHub Release Publisher

Apply release-gate discipline to GitHub Releases: freeze a release plan from the exact tag commit, prove version and license parity before upload, verify remote asset digests and download URLs after publish, and treat published releases as immutable audit artifacts unless the owner explicitly authorizes replacement. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Repository identity, target branch, intended tag (for example v0.2.2), and previous release tag
- Package manifests, LICENSE file, README license line, and asset build inputs from the repository
- Existing release metadata, uploaded asset names, sizes, digests, and direct-download URLs when auditing or correcting an existing release
- Owner policy for Latest label and superseded-release retention or deletion

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `read_release` to inspect existing release metadata, asset lists, digests, and direct-download URLs for the target repository.
- - `compute_digest` to calculate SHA-256 digests over built release assets and compare them against remote release asset metadata.
- - `write_artifact` to write the release plan, release notes draft, and verification receipt when an output path is supplied.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Freeze the Release Plan before any write: record repository, tag, target commitish branch, release title, prerelease and Latest flags, previous tag, asset list, and license source commit; verify tag-to-commit mapping (tag commit must equal the intended release commit and be contained in target branch history) and refuse if the tag points at an unexpected commit.
2. Build a Version Parity Matrix: compare tag version without the leading v, every package manifest version, asset filenames, and release title; every row must read MATCH and any mismatch is a blocker.
3. Assemble Assets from the Exact Tagged Tree: build each archive or binary from the tag commit, confirm the LICENSE and README inside the asset match the tagged tree rather than an unmerged local copy, and record local SHA-256 digests before upload; stale license wording is a `STALE_ASSET` blocker.
4. Draft Release Notes from Commits Only: list commits between the previous tag and target tag, group them factually, and quote license wording only from the tagged LICENSE; never claim changes absent from commits.
5. Publish Draft First then Verify and Publish: create a draft release, upload assets, read back remote release metadata and asset digests via `read_release`, compare local versus remote SHA-256, resolve every direct-download URL, and only then publish with the owner-approved Latest flag.
6. Audit Superseded Releases: identify older releases whose assets carry stale license wording or superseded artifacts; mark each `SUPERSEDED` with the replacement tag, unmark stale Latest, and list any deletion candidate as `[REQUIRES CONFIRMATION]` with exact tag and replacement verification evidence.
7. Correction Cycle: when a published asset is wrong (for example stale license text), do not silently overwrite the tag or its assets; cut a new patch version from the corrected commit, verify it, publish it as Latest, and keep the superseded release marked for owner-approved cleanup.
8. Emit a Verification Receipt: table with asset name, local SHA-256, remote SHA-256, direct-download status, license parity, and overall status tags `VERIFIED`, `MISMATCH`, or `[UNRESOLVED]`.

## STOP and escalation
- STOP before force-pushing, moving, or deleting a published tag, or silently replacing assets on an already published release; record the correction as a new patch release unless the owner explicitly authorizes replacement.
- STOP and emit `[ESCALATE]` when version parity or tag-to-branch mapping fails, or when a built asset contains stale LICENSE wording relative to the tag commit.
- Never claim an asset digest or download URL is verified without reading remote metadata or resolving the URL; mark unverified items `[UNRESOLVED]`.
- Never delete or edit superseded releases without explicit owner confirmation naming the exact tags; route license selection to ops/project-license-advisor.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Release Plan table (tag, target commitish, commit parity, previous tag, asset list, Latest policy)
- Version Parity Matrix (tag, manifests, asset names, title, each PASS or MISMATCH)
- Asset Digest Ledger (asset name, source tag commit, local SHA-256, remote SHA-256, direct-download status, license parity)
- Factual Release Notes draft derived from commits between tags
- Superseded Release Audit with `SUPERSEDED` markers and `[REQUIRES CONFIRMATION]` deletion candidates
- Final Verification Receipt with `VERIFIED`, `MISMATCH`, or `[UNRESOLVED]` status tags
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If remote release metadata or digest API is unavailable, mark remote SHA-256 and URL checks `[UNRESOLVED]` and provide the exact read-back commands and expected values for later verification.
- If asset build tooling cannot reproduce the tagged tree, state the limitation and refuse to mark the release VERIFIED.
- If the owner has not decided Latest or cleanup policy, default to draft-only plan output with explicit open decisions.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
