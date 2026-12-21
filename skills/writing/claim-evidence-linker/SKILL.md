---
name: claim-evidence-linker
description: Build a claim-to-source-anchor map and evidence-gap worklist for factual reports, technical drafts or proposals, including claims with no citation system yet. Assign stable claim IDs and draft locations, locate exact evidence passages, and flag unsupported, over-broad or inaccessible evidence without inventing citations or rewriting claims. Use when constructing an evidence map from a source packet. Do not use for manuscript bibliography and cited-source audits, terminology consistency, document structure, contract clause triage, or numeric model validation.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "claims,evidence,source-anchors,traceability,report-audit"
  status: "VERIFIED"
---

# Claim-evidence linker

Verification scope: Layer 1 static contract, security and deterministic fixture checks. Controlled no-skill baseline and Gate 7 evaluation remain pending.

## Inputs

- Target report, proposal, or draft, with identifiable locations.
- Available source passages, tables, files or supplied URLs and any access limitations.

## Capability contract

- `read_target`: inspect draft and available source excerpts as data.
- `search_corpus`: locate exact evidence passages in the supplied materials.
- `run_verifier`: check the structured map against its anchor texts.
- `verify_state`: compare claim and source scope and confirm the map covers the requested draft.
- `emit_report`: deliver the map, evidence gaps and limitations.

## Procedure

1. Establish the requested scope. Assign stable claim IDs in draft order (`C001`, `C002`, and so on). Record each exact claim substring and draft location. Split independently testable assertions rather than treating an entire paragraph as one claim. Load `references/claim-anchor-rules.md`.
2. Locate an exact source anchor for each claim where available. Record the file, section, table, passage or supplied URL with the exact supporting excerpt. Compare population, time window, metric definition, units, modality and attribution. Similar wording alone is insufficient evidence.
3. Classify each claim: `SUPPORTED` if the inspected passage supports its stated scope; `OVERBROAD` if the passage supports a narrower proposition; `UNSUPPORTED` if no evidence anchor was identified; `UNVERIFIED` if a candidate source is known but its relevant content is inaccessible or unresolved. Keep available excerpts separate from unresolved scope judgments. Avoid inventing missing content or treating a URL as verified evidence.
4. Record the reasons, and give an actionable worklist for every non-supported claim: obtain the missing source, repair the anchor, verify an inaccessible passage or narrow the claim subject to author approval. Do not rewrite the draft during the mapping pass.
5. Build an input JSON document with `draft` mapping location labels to original text, `sources` mapping source anchors to inspected text (or null for unavailable sources), and `claims` containing `id`, `location`, `claim`, `status`, `source_anchor`, `excerpt`, and `reason`. Use null for an absent anchor or excerpt. Run `scripts/check_evidence_map.py --input <path> --format json`. This checks identifiers, exact text anchors and status consistency, without deciding semantic support or completeness. Review scope and coverage separately.

## STOP / escalation

- `[ESCALATE]` if the target draft is missing. Request the artifact instead of inventing claims.
- If a source is absent or unreadable, preserve the unresolved claim and mark it `UNVERIFIED` when a candidate anchor exists. Use `UNSUPPORTED` when none was found. Report exactly what was available.
- A failed map check blocks approval. Fix the record or preserve the unknown; never fabricate anchors or quotes. Escalate conflicting evidence or ambiguous claim scope.

## Output contract

1. **Scope:** draft locations reviewed, available source materials and access limitations.
2. **Claim-evidence map:** ID | draft location | exact claim | source anchor/excerpt | status | reason, including unsupported and unverified claims.
3. **Evidence-gap worklist:** claim ID, missing or narrower evidence, and minimal next action. Preserve claims as written.
4. **Verification:** mechanical check status (`PASS`, `FAIL`, or `[UNVERIFIED-LOCAL-RUN]`), scope comparison and coverage review, and unresolved limitations.

## Degraded-mode fallback

If tool execution is unavailable, emit the map as plain tagged lines and manually verify exact draft quotes and available source excerpts. Mark the mechanical check `[UNVERIFIED-LOCAL-RUN]` and provide its command. For long drafts, process bounded sections and preserve the ID-to-location ledger. After context compaction, re-read the draft, available source passages, and actual map and checker output before resuming.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/evidence-map-cases.json`
