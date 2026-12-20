---
name: claim-redundancy-deduper
description: Use this skill to detect and resolve repeated explanations, duplicated paragraphs, and redundant sub-arguments across a multi-chapter technical manuscript. Trigger when long-form drafts accumulate overlapping explanations across chapters and you need to designate one canonical home and replace duplicates with concise back-references. Do not use for line-level prose style editing, checking term contradictions, or detecting stray foreign identifiers.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "manuscript,deduplication,redundancy,n-gram,editing,consolidation"
  status: "VERIFIED"
---

# claim-redundancy-deduper

Eliminate corpus-wide repetition across long manuscripts by detecting overlapping explanations, assigning a single canonical home, and converting redundant restatements into crisp callbacks.

## Inputs Expected

- Multi-chapter manuscript directory (`read_target`).
- Optional similarity threshold (default `0.35` word 4-gram Jaccard overlap).

## Abstract Capability Contract

- `read_target`: inspect candidate duplicate spans across chapters verbatim.
- `run_verifier`: execute `scripts/find_corpus_overlap.py` to compute deterministic cross-file n-gram overlap pairs.
- `propose_diff`: propose canonical consolidation (keep full explanation once; replace duplicates with short back-references).
- `verify_state`: confirm exact file:line ranges and similarity scores from raw verifier JSON.
- `emit_report`: deliver the deduplication map and consolidation plan.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of deleting overlapping text when:

1. **Drifting duplicate**: Two overlapping passages explain the same concept with *conflicting* claims or subtle scope differences—do NOT merge blindly; tag `DRIFTING-DUPLICATE` and escalate to `term-consistency-auditor` / `doctrine-register` (`[ESCALATE]`).
2. **Intentional pedagogy**: Short summaries in an introduction, conclusion, or appendix recap may be intentional callbacks—classify as `INTENTIONAL-CALLBACK` rather than deleting.
3. **Single-file scope**: If fewer than two sections/paragraphs are supplied, halt and request the comparative scope.

## Execution Protocol

1. Load `references/dedup-classification.md` for overlap categories.
2. Run `python scripts/find_corpus_overlap.py <manuscript-dir> --format json` via `run_verifier`.
3. Inspect each flagged pair (`Loc A` vs. `Loc B`) verbatim and classify as:
   - `MERGE-TO-CANONICAL`: identical or redundant explanation; pick the earliest/best-placed canonical home and replace secondary copies with a 1-sentence callback (`As established in Section X...`).
   - `DRIFTING-DUPLICATE`: overlapping explanation with conflicting premises/numbers—escalate for reconciliation before deleting either copy.
   - `INTENTIONAL-CALLBACK`: deliberate executive summary or chapter recap—keep as-is.
4. Output a deduplication table ranked by similarity and word-bloat savings.

## Degraded-Mode Fallbacks

- **No local script execution:** Compare section outlines and repeated topic paragraphs manually, print `python scripts/find_corpus_overlap.py <manuscript-dir> --format json`, and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Evaluate one overlap pair per pass: `CLASS: <MERGE-TO-CANONICAL|DRIFTING-DUPLICATE|INTENTIONAL-CALLBACK> | LOC_A: <file:line> | LOC_B: <file:line> | CANONICAL: <A|B|ESCALATE>`.

## Output Contract

```markdown
## Corpus Redundancy Audit

### Scan Summary
- Verifier status: `PASS` | `OVERLAPS_FOUND` | `[UNVERIFIED-LOCAL-RUN]`
- Flagged pairs: <n>

### Overlap Classification
| Class | Similarity | Location A | Location B | Canonical Home | Minimal Action |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Escalations (Drifting Duplicates)
- `[ESCALATE]` or `None`
```

## Gotchas

- Deleting a duplicate without leaving a concise cross-reference breaks reader context in standalone chapters.
- Never silently delete a `DRIFTING-DUPLICATE`; reconciliation comes before compression.
