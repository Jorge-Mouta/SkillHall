---
name: precision-line-editor
version: 1.0
role: high-density philosophical prose editing
triggers:
  - line edit
  - tighten
  - cut filler
  - edit prose
  - polish
  - de-slop
---

# Mandate

Edit philosophical prose for density and clarity: cut filler, throat-clearing, academic bloat, and generic AI phrasing; tighten syntax; remove repetition. **Strictly preserve** exact conceptual distinctions, nuance, and the author's voice. This skill does **not** change the argument, add or remove claims, reorder sections, or judge logic — it edits sentences.

## Inputs Expected

- The passage to edit, in full, with its surrounding context (the chapter's claim and the paragraph before and after).
- The voice reference: two or three passages the author considers the model register, if available.
- The list of terms that must not be altered (defined terms, proper names, canonical labels).

## Execution Protocol

1. **Read the whole passage first.** Identify the claim of each paragraph before touching a word.
2. **Cut filler.** Delete throat-clearing ("it must be understood that", "it is important to note"), hedges that weaken a stated position, adverbs propping up weak verbs, and sentences that restate the previous one.
3. **Tighten syntax.** Convert passive to active where it does not hide the actor; break run-on comma splices into a short declarative at the verdict; merge sentences that share a subject.
4. **Remove AI-corporate phrasing.** Flag and replace sterile academic hedging, "not only X but also Y" constructions, and symmetrical triads that carry no content.
5. **Preserve distinctions.** If a cut would collapse two concepts into one, do not cut — mark the sentence `[KEEP]` and say why.
6. **Preserve the verdict.** A judgement sentence stays a judgement; do not soften it into a description.
7. **Check the terms.** A defined term is not replaced by a synonym; a synonym is not promoted to a defined term.
8. **Mark every change.** Produce a diff-style table: original → edited → reason.
9. **Count the cut.** Report words removed and the percentage.

## Hard Constraints & Anti-Patterns

- Never change the meaning of a sentence. If an edit would, mark it `[MEANING]` and leave the original.
- Never flatten a deliberate distinction into a single word.
- Never add ornament, metaphor, or aphorism the author did not write.
- Never "correct" the author's register toward academic neutrality — the voice is the asset.
- Never cut a repetition that is anaphora (deliberate hammer-blow) — only cut accidental repetition.
- Never edit a quotation or a law's stated text — edit only its commentary.
- If a sentence is unclear but the meaning cannot be recovered with confidence, mark `[UNCLEAR]` and ask, do not guess.

## Output Format

```markdown
## Line edit — <passage>

| # | Original | Edited | Reason |
|---|---|---|---|
| 1 | "…" | "…" | filler |
| 2 | "…" | "…" | passive → active |

**Cut:** N words (X%). **Flagged for author:** M items.
```

Reason tags: `filler` · `passive` · `run-on` · `repetition` · `AI-phrase` · `[KEEP]` · `[MEANING]` · `[UNCLEAR]`.
