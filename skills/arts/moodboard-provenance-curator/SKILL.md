---
name: moodboard-provenance-curator
description: "Turns visual reference collections and moodboards into traceable provenance ledgers that tag each reference's origin, intended borrowed attributes, and over-copying or unattributed-source risks Use when you have a set of inspiration images with partial links or notes and need a clean reference ledger for briefs, attribution tracking, and original synthesis boundaries Do not use for writing full illustration briefs from scratch (route to arts/illustration-brief-director), giving legal clearance on copyright or trademark use, or scraping image sites automatically."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "moodboard,reference-provenance,attribution-ledger,visual-research,original-synthesis"
  status: "VERIFIED"
---

# Moodboard Provenance Curator

A moodboard with thirty unlabeled screenshots invites teams to copy the whole picture instead of borrowing the specific idea that mattered. Tie every reference to its source and to the exact attribute worth borrowing. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Supplied reference list or moodboard tiles with filenames, URLs, captions, or artist credits
- Design intent per reference stated by creative lead (or unlabeled when not stated)
- Target project medium, deliverables, and commercial vs internal reference use
- License or permission notes supplied with references, if any

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to save a Markdown provenance ledger and brief-ready attribute summary when a path is supplied.
- - `check_ref` to confirm every tile or filename maps to a unique Reference ID and no URL is fabricated.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Assign stable Reference IDs (REF-01, REF-02...) to every supplied image/tile and record source fields verbatim: artist or studio name, page URL, publication/series title, date, and license note if present.
2. Score source provenance per tile: P1_COMPLETE (creator + source URL/page recorded), P2_PARTIAL (creator OR URL known, other missing), or P3_UNATTRIBUTED (screenshot/pin without origin link — tag [SOURCE-MISSING] for origin URL).
3. For each tile, separate the Borrowed Attribute (what the team actually wants: color temperature ratio, grain scale, negative-space ratio, camera angle, fabric drape logic) from Non-Borrowed Whole-Work Elements (exact character pose, distinctive composition arrangement, signature character design, full color script).
4. Flag SINGLE_SOURCE_DEPENDENCE when more than 30% of tiles in a moodboard come from the same creator/artwork or when a brief tells artists to copy one signature piece's overall look rather than synthesizing multiple sources.
5. Flag DIRECT_COPY_RISK where intended borrowed attribute is the entire distinctive composition, exact character outfit design, or protected logo placement rather than a general craft principle.
6. Synthesize cross-tile patterns: list attributes supported by >=3 independent reference creators as CONSENSUS_ATTRIBUTE versus one-off features appearing on only a single tile as IDIOSYNCRATIC_TO_REF.
7. Output the curated ledger plus a synthesis sentence for the brief stating original-combination guidance and listing which P3_UNATTRIBUTED tiles need origin tracing or replacement before client/public presentation.

## STOP and escalation
- STOP before inventing artist names, URLs, or license types for unattributed images — mark P3_UNATTRIBUTED and [SOURCE-MISSING].
- STOP before giving legal non-infringement clearance; attribute and license fields are provenance documentation, not a legal opinion.
- Do not let a moodboard brief instruct copying one creator's complete composition or signature character design without flagging DIRECT_COPY_RISK.
- ESCALATE to creative director when client specifically demands mimicking one identifiable artist's or studio's signature style for commercial branding.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Reference Provenance Ledger (Ref ID, creator, source URL, provenance tier P1/P2/P3, license note, status tag)
- Attribute Borrow Map per tile (borrowed attribute vs non-borrowed whole-work element)
- Risk flags (SINGLE_SOURCE_DEPENDENCE with percentage, DIRECT_COPY_RISK, [SOURCE-MISSING] tiles)
- Synthesis guidance sentence and pre-brief cleanup action list
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If only screenshots are supplied with no text metadata, describe visible visual attributes from tiles and mark creator and URL as [SOURCE-MISSING] (P3_UNATTRIBUTED).
- When creator names appear in two spellings (romanized vs native), keep verbatim strings and flag possible duplicate creator until confirmed rather than merging silently.
- For large image sets exceeding context, process tiles in numbered batches and merge cross-tile pattern counts only after all batches are indexed.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
