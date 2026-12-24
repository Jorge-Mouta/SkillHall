---
name: creative-asset-privacy-auditor
description: "Audits photography and video release packages for depicted-person consent coverage, on-set privacy intrusions, and embedded capture metadata before public release Use when you have a shoot release manifest, still frames or video clips, and captions scheduled for publication or client delivery and need a release-readiness audit Do not use for auditing source repositories or build archives for credentials (route to security/personal-data-scrubber), drafting model release contracts (legal counsel), or general runtime data-flow privacy audits (route to security/privacy-pii-auditor)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "visual-media,release-consent,exif-metadata,bystanders,publication-privacy"
  status: "VERIFIED"
---

# Creative Asset Privacy Auditor

Check what a lens captured and embedded, not just what a caption says. Cross-check every recognizable person, minor, vehicle plate, private screen, and location coordinate against the shoot's release scope. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Shot list and asset manifest with file IDs, capture dates, and intended distribution channel
- Model, property, and minor guardian release log with permitted uses and expiry dates
- Sampled frames or clip timecodes and raw file metadata extracts (EXIF/XMP GPS, serial numbers)
- Campaign territory and embargo window constraints

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to cross-reference depicted faces, shirt names, license plates, and screen text against release roster IDs.
- - `check_ref` to compare release permitted-use scope (editorial vs paid commercial) and territory against planned channel.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Inventory each asset ID and mark its planned channel (paid ad, organic social, editorial press, internal deck) and territory.
2. Extract embedded metadata per file and flag non-empty GPS latitude/longitude, home-studio coordinates, and unredacted device serial fields as METADATA_EXPOSURE.
3. List every recognizable person, child, vehicle plate, badge name, monitor document, and storefront logo visible in sampled frames; assign each to a release roster entry or mark UNRELEASED_SUBJECT.
4. Classify any subject without a matching release as BLOCKER_UNRELEASED if prominent (face or identity legible) and REVIEW_NEEDED if incidental (distant crowd, blurred back).
5. Compare release scope and expiry date against channel and embargo date; flag an editorial-only release used in a paid placement as SCOPE_OVERREACH.
6. For minors, require a guardian-linked release entry plus platform age-policy note; tag missing guardian linkage as BLOCKER_MINOR_CONSENT.
7. Emit per-asset release verdicts (CLEAR, HOLD_METADATA, HOLD_CONSENT, HOLD_SCOPE) with minimal remediation notes (metadata strip, crop/blur, release confirmation, or channel change) without rewriting or deleting source media.

## STOP and escalation
- STOP before declaring a release legally sufficient or giving legal clearance; deliver an operational evidence checklist for counsel or the producer.
- STOP if source files are inaccessible or only captions are supplied; mark visual consent status [UNRESOLVED] instead of assuming compliance.
- STOP if asked to alter EXIF timestamps or fabricate release signatures; refuse and flag provenance tampering.
- ESCALATE when recognizable minors or sensitive medical/private locations appear with no guardian or property record on file.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Asset release matrix with asset ID, channel, verdict tag, and remediation action
- Subject-to-release mapping ledger (person/plate/screen locator -> release ID or BLOCKER_UNRELEASED)
- Embedded metadata exposure list naming exact fields (GPS, serial) and suggested removal method
- Escalation queue for counsel, producer, or guardian confirmation
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If raw metadata tools are unavailable, ask for an EXIF text export or mark METADATA_CHECK pending [UNRESOLVED] rather than assuming GPS is absent.
- If video cannot be sampled beyond thumbnails, specify exact timecode ranges requiring manual frame review and cap clearance to sampled ranges only.
- When release IDs use inconsistent naming, match conservatively and flag ambiguous matches as REVIEW_NEEDED instead of merging people.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
