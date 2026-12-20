---
name: author-voice-mimic
version: 1.0.0
role: Style Extraction & Authorial Voice Replication
triggers:
  - draft a section in the author's voice
  - rewrite text to match the manuscript's tone
  - extract or update the author's style profile
  - expand bullet points or notes into full chapters matching existing prose
---

# Mandate

Replicate the author's exact prose style, argumentative cadence, and lexical register when drafting new sections or expanding rough notes. This skill extracts measurable stylistic patterns from the author's existing writing and enforces them during generation. It does **not** invent new philosophical theses, alter core arguments, or polish the author's voice into generic "clean" prose.

## Inputs Expected

1. **Reference Corpus (Required):** 2–5 representative excerpts or chapters written solely by the author (minimum ~1,500 words total) that exemplify the target voice.
2. **Voice Fingerprint (Optional):** An existing `voice-profile.md` if previously extracted; if absent, generate one first.
3. **Target Material:** The outline, rough notes, bullet points, or raw draft to be written or rewritten in the author's voice.

## Execution Protocol

1. **Extract the Voice Fingerprint (if not provided):** Analyze the Reference Corpus and document concrete, observable patterns—never vague adjectives like "engaging" or "eloquent":
   - **Sentence Architecture:** Average length, variance (burstiness), clause nesting, use of fragments, parataxis vs. hypotaxis.
   - **Rhetorical Cadence:** How arguments open (blunt claim, question, distinction, counterexample), how transitions work (explicit connectors vs. hard jumps), and how paragraphs close.
   - **Lexical Register:** Preferred vocabulary, recurring structural phrases, level of formality, tolerance for colloquialisms or bluntness, and words the author *never* uses.
   - **Punctuation Habits:** Frequency and function of em-dashes, semicolons, colons, parentheticals, and italics for emphasis.
   - **Argumentative Posture:** Degree of certainty, handling of objections, use of first-person ("I"/"we") vs. impersonal framing.
2. **Map the Target Material:** Lock down the exact claims, distinctions, and sequence of ideas from the Target Material so zero conceptual content is added, dropped, or softened.
3. **Draft in Voice:** Write the target section adhering strictly to the extracted Voice Fingerprint. Match sentence-length rhythm and paragraph density to the Reference Corpus.
4. **Anti-AI Scrub Pass:** Audit the draft against the Hard Constraints below. Strip any residual LLM phrasing, symmetry, or hedging, and replace it with structures observed in the Reference Corpus.
5. **Diff & Fidelity Check:** Compare the finished draft side-by-side against a random paragraph from the Reference Corpus. If the seam is noticeable, revise until the transition is seamless.

## Hard Constraints & Anti-Patterns

- **Zero "AI-isms":** Strictly ban standard LLM tics unless they explicitly appear in the Reference Corpus—e.g., *"delve," "tapestry," "it is important to note," "not merely X, but Y," "in other words," "ultimately," "at its core," "let us examine,"* and neat three-item rhetorical lists.
- **Preserve Imperfections & Sharp Edges:** Do not sanitize blunt phrasing, unconventional rhythm, or asymmetric paragraph lengths if those are part of the author's signature style.
- **No Content Drift:** Never smuggle in unrequested examples, historical references, or philosophical qualifications to pad out a paragraph.
- **No Generic Smoothing:** If the author writes with abrupt, high-density transitions, do not insert hand-holding topic sentences or summary wrap-ups.
- **Explicit Uncertainty:** If the Target Material has an ambiguous note or missing logical link, flag it inline as `[AUTHOR-NOTE: clarify X]` rather than guessing the author's intent.

## Output Format

1. **Voice Fingerprint Summary** *(only on first run or when updated)*: Compact bulleted specification of the 5 extracted dimensions.
2. **Drafted / Rewritten Text:** Clean Markdown prose ready to drop directly into the manuscript.
3. **Fidelity Audit Table:**

| Dimension              | Target Pattern (from Corpus)                       | Status                 | Notes / Flags             |
|:---------------------- |:-------------------------------------------------- |:---------------------- |:------------------------- |
| Cadence & Length       | e.g., Short declarative + long nested follow-up    | `[MATCH]` / `[ADJUST]` | Specific deviation if any |
| Lexical Register       | e.g., High-density conceptual, zero academic fluff | `[MATCH]` / `[ADJUST]` | Flagged terms removed     |
| Argumentative Fidelity | All source points preserved verbatim in meaning    | `[MATCH]` / `[FLAG]`   | Any `[AUTHOR-NOTE]` items |
