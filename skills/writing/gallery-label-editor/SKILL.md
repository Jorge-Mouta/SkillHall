---
name: gallery-label-editor
description: "Edits gallery labels, object captions, and exhibition wall text that stay strictly grounded in supplied object records and separate documented facts from curatorial interpretation Use when you have object metadata records (accession number, date, medium, provenance notes) and curatorial notes and need concise label copy for public display Do not use for writing general technical prose outside object labels (route to writing/technical-prose-editor), writing fiction dialogue (route to writing/fiction-scene-editor), or authenticating artworks."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "gallery-label,museum-writing,object-record,attribution-hedging,exhibition-text"
  status: "VERIFIED"
---

# Gallery Label Editor

Museum labels fail in two ways: dumping a catalog record or inventing a poetic story the object cannot support. Every date, material, and attribution gets its exact qualifier, and interpretation is framed as reading, not fact. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Object record fields: accession/catalog ID, title, artist/maker attribution, date or date range, medium/materials, dimensions
- Curatorial research notes, provenance summary, and exhibition theme statement
- Label type and hard word budget (tombstone label 40-75 words, short label 100 words, wall text up to 200 words)
- Target audience reading level and language variant

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to save formatted label copy ready for typesetter review when requested.
- - `propose_diff` to emit narrowed rewrites when draft labels overstate attribution or symbolism.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Extract verbatim object facts from the object record into a Tombstone Header: Title (italicized or quoted per house style), Artist/Maker exactly as attributed, Date exactly as stated (keeping `c.`, `ca.`, `late 15th century`, or `?` qualifiers), Medium/Materials, and Accession ID.
2. Audit attribution strength in source record: if record says `attributed to`, `circle of`, `workshop of`, or `possibly by`, keep that exact qualifier in prose — never shorten `circle of X` to `by X`.
3. Separate three claim layers in the body: Documented Fact (record field or cited provenance note), Curatorial Interpretation (how visual or thematic reading works — use verbs like 'invites', 'frames', 'echoes' rather than stating historical motive as fact), and Speculation (mark and omit or explicitly hedge as unverified).
4. Write to the hard word budget inclusive of body words (state word count in header/footer outside label copy or at end); cut art-historical jargon (`painterly verisimilitude`, `dialectic of form`) unless audience brief explicitly requests specialist register.
5. Check display-first sentences: open body on what a visitor can see or understand now (concrete material behavior, scale, or visual relationship) before historical context, so a 40-second reader gains a complete idea.
6. Verify every numeric detail in label (year range, dimensions, owner/city, gift year) against object record locators; flag any dimension, donor, or provenance date not in supplied records as [SOURCE-MISSING] and omit rather than invent.
7. Deliver clean label text plus an editor's note block listing preserved qualifiers, word count, and any source conflicts between curatorial note and object record.

## STOP and escalation
- STOP before inventing missing dates, birth/death years, dimensions, accession numbers, or provenance anecdotes — omit or tag [SOURCE-MISSING] in editor's notes.
- STOP if curatorial note asserts symbolism or artist intent with no evidence supplied (for example 'this dog represents marital fidelity' stated flatly) — rewrite as interpretive reading ('has often been read as...') only if supplied notes support that reading, else omit.
- Never exceed the hard word budget; cut modifiers and secondary anecdotes before dropping the core visual observation.
- ESCALATE to curator when object record date/attribution conflicts directly with draft text or curatorial note.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Final label copy (Tombstone header + body within stated word budget)
- Word count and label-type compliance note
- Preserved attribution/date qualifiers list and `[SOURCE-MISSING]` omissions
- Curator escalation items where record and draft/notes conflict
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If object record fields are partially blank (no dimensions, no date), format Tombstone with only populated fields and omit blank lines cleanly rather than printing placeholders inside public copy.
- For multilingual labels, preserve object title and attribution exactly and flag translated medium terms for native speaker review.
- If hard word budget is under 35 words, deliver tombstone-plus-one-sentence minimal label and note trade-off.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
