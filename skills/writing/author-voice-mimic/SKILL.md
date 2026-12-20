---
name: author-voice-mimic
description: Replicate an author's exact prose style, argumentative cadence, and lexical register when drafting new sections or expanding rough notes from a reference corpus. Use when drafting in an author's voice, extracting a voice fingerprint, or rewriting text to match a manuscript's tone. Do not use for generic prose editing, logic auditing, citation verification, or structural reordering.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "voice,style,authorial,prose,drafting,fingerprint"
  status: "VERIFIED"
---

# author-voice-mimic

Replicate an author's exact prose style, argumentative cadence, and lexical register
when drafting new sections or expanding rough notes. Extract measurable stylistic
patterns from a reference corpus and enforce them during generation. Never invent
new theses, alter core arguments, or smooth the author's voice into generic prose.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Reference corpus: 2-5 representative excerpts written solely by the author (minimum ~1,500 words).
- Optional voice fingerprint (`voice-profile.md`) if previously extracted.
- Target material: outline, rough notes, bullet points, or raw draft to write or rewrite.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `read_target`: read the reference corpus and target material without truncation.
- `search_corpus`: locate recurring stylistic patterns and protected terms across the corpus.
- `propose_diff`: draft the voice-matched text and fidelity audit.
- `write_artifact`: persist the voice fingerprint and drafted text.
- `run_verifier`: execute anti-AI slop checks on the drafted text.
- `verify_state`: assert all source claims are preserved and no AI-isms remain.
- `emit_report`: deliver the voice fingerprint, drafted text, and fidelity audit table.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of guessing when:

1. **Insufficient corpus**: The reference corpus is below ~1,500 words or mixes multiple authors' voices.
2. **Ambiguous target**: The target material contains an ambiguous note or missing logical link (flag `[AUTHOR-NOTE: clarify X]` and halt).
3. **Content drift risk**: Drafting would require adding unrequested examples, references, or qualifications.
4. **Verifier unavailable**: If the slop checker cannot run, audit manually and tag `[UNVERIFIED-LOCAL-RUN]`.

## Execution Protocol

1. Extract the voice fingerprint (if not provided): sentence architecture, rhetorical cadence, lexical register, punctuation habits, argumentative posture.
2. Map the target material: lock exact claims, distinctions, and sequence so no content is added, dropped, or softened.
3. Draft in voice: adhere strictly to the extracted fingerprint; match sentence-length rhythm and paragraph density.
4. Anti-AI scrub pass: strip residual LLM phrasing, symmetry, hedging; replace with structures from the corpus.
5. Diff and fidelity check: compare against a random corpus paragraph; revise until the seam is seamless.

## Hard Constraints

- Ban AI-isms unless explicitly in the corpus: "delve", "tapestry", "it is important to note", "not merely X, but Y", "in other words", "ultimately", "at its core", "let us examine", neat three-item rhetorical lists.
- Preserve imperfections and sharp edges: do not sanitize blunt phrasing or asymmetric paragraphs that are part of the author's signature.
- No content drift: never smuggle unrequested examples, references, or qualifications.
- No generic smoothing: do not insert hand-holding topic sentences or summary wrap-ups.
- Explicit uncertainty: flag ambiguous notes as `[AUTHOR-NOTE: clarify X]`.

## Output Contract

1. Voice fingerprint summary (first run or when updated): compact bulleted specification of the 5 dimensions.
2. Drafted/rewritten text: clean Markdown prose ready to drop into the manuscript.
3. Fidelity audit table: Dimension | Target Pattern | Status (`[MATCH]`/`[ADJUST]`/`[FLAG]`) | Notes.

## Degraded-Mode Fallbacks

- If the reference corpus is too short, request more text and tag `[INSUFFICIENT-CORPUS]`.
- If no voice fingerprint is provided and extraction is impossible, produce a best-effort draft tagged `[UNVERIFIED-VOICE]`.
- If the slop checker is unavailable, run the lexicon check manually and tag `[UNVERIFIED-LOCAL-RUN]`.
