---
name: motif-collision-auditor
description: "Audits proposed motifs, emblems, silhouettes, or faction symbols against an existing motif register to flag accidental self-duplication and confusion Use when a team generating many characters, houses, badges, or icon motifs has a register of existing motifs and wants to avoid repeating the same visual idea internally Do not use for searching external trademark databases, giving legal clearance on IP infringement, critiquing single-image lighting, or designing a brand-new motif from scratch."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "motif-deduplication,silhouette-overlap,crest-collision,ip-register,visual-identity"
  status: "VERIFIED"
---

# Motif Collision Auditor

Cross-check new visual ideas against your own catalog before they ship. Separate real structural collision (same silhouette skeleton + key motif) from superficial resemblance so teams diversify on purpose. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- New motif descriptions, sketches notes, or SVG/shape structural summaries with candidate IDs
- Existing motif register with motif ID, owner faction/product, core shape skeleton, signature symbol, and value pattern
- Scope of collision (entire catalog vs within one product line or faction)
- Threshold policy for acceptable family resemblance (same franchise family vs distinct brands)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to find register entries sharing geometric primitives, animal/object archetypes, or value-layout patterns.
- - `propose_diff` to suggest minimal motif mutation moves (change silhouette mass, swap secondary symbol, shift value block) for flagged candidates.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Normalize every candidate and register entry into a comparable motif fingerprint: outer silhouette family (circle, shield, triangle, organic), dominant mass axis (vertical, diagonal, horizontal), 1-3 key symbols, and high-level value distribution.
2. Compare candidates against in-scope register entries on three independent dimensions: silhouette skeleton (match / partial / distinct), primary symbol archetype (match / related / distinct), and value-negative-space pattern (match / distinct).
3. Classify collision severity: SELF_DUPLICATE (all three dimensions match), HIGH_CONFUSION (2 of 3 match including silhouette or primary symbol), FAMILY_ECHO (intended shared family DNA on 1 dimension, documented as intentional), or DISTINCT.
4. Respect documented family-DNA exceptions: shared franchise borders or house crests are FAMILY_ECHO only when the project brief explicitly says they belong to that family; otherwise flag HIGH_CONFUSION.
5. For every SELF_DUPLICATE or HIGH_CONFUSION pair, list exact matching attributes side by side with register ID and owner so reviewers can verify quickly.
6. Propose at least two concrete differentiation moves per flagged pair via `propose_diff` that change structure (silhouette mass, orientation, negative space cut, symbol swap) rather than only hue shifts.
7. Summarize candidates ready to pass (DISTINCT or approved FAMILY_ECHO) versus candidates held for redesign, noting external trademark search is out of scope.

## STOP and escalation
- STOP before claiming a motif is trademark-safe or legally clear externally; this audit covers only supplied internal registers.
- STOP if the existing motif register is missing or covers only part of the catalog; mark coverage boundary and label unscanned owners [UNRESOLVED].
- Never treat a simple hue change alone as sufficient differentiation from a SELF_DUPLICATE silhouette and symbol.
- ESCALATE when a new client-facing flagship mark collides with a core hero motif of a different product line.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Motif fingerprint summary per candidate (silhouette, primary symbols, value pattern)
- Collision matrix (candidate ID x nearest register IDs, dimension matches, classification tag)
- Differentiation moves via `propose_diff` changing structure rather than color alone
- Register coverage and external IP out-of-scope note
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- When sketches cannot be measured numerically, describe silhouette and negative-space features textually and mark geometric precision [ASSUMED] until vector outlines are supplied.
- If register entries lack descriptions, use supplied thumbnails/filenames only to flag candidates for human visual check and mark automatic comparison incomplete.
- For large registers exceeding context, compare by archetype buckets first and report bucket counts and borderline near-misses explicitly.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
