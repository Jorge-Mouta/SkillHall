---
name: concept-development
description: "Use this skill to grow a raw technical or philosophical note into a rigorous, publication-grade concept dossier through the five-stage loop: notes -> claim -> mechanism -> gaps -> develop. Trigger when turning fragmented observations, outlines, or marginalia into an articulated claim, explicit causal/structural mechanism, enumerated gaps, and targeted draft text. Do not use for ordering book chapters (use conceptual-architect), repairing corrupted identifiers, or polishing finished prose."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "manuscript,concept-development,dossier,mechanism,gaps,writing"
  status: "VERIFIED"
---

# concept-development

Grow raw author notes into structured, falsifiable technical or philosophical concepts via the five-stage loop: **Notes -> Claim -> Mechanism -> Gaps -> Develop**.

## Inputs Expected

- Raw note(s), fragment(s), or marginalia with source location (`read_target`).
- Optional active `doctrine-register` entries constraining terminology or axioms (`search_corpus`).

## Abstract Capability Contract

- `read_target`: read raw source notes verbatim without inventing unstated premises.
- `search_corpus`: check existing doctrine rulings and prior chapters so the developed concept integrates cleanly without contradicting settled doctrine.
- `run_verifier`: execute `scripts/check_concept_dossier.py` to verify all five pipeline stages, source anchors, scope bounds, and explicit gap tagging.
- `verify_state`: confirm verifier exit code `0` before marking a concept dossier ready for chapter integration.
- `emit_report`: output the structured five-stage concept dossier.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of fabricating depth when:

1. **No raw note supplied**: Refuse to invent a concept from a bare title alone (`[MISSING-SOURCE-NOTE]`).
2. **Metaphor-as-mechanism trap**: If the note states an evocative analogy with no causal, formal, or operational mechanism, DO NOT paper over it with fluent prose; halt the `Mechanism` stage and log `[OPEN-GAP: MECHANISM-MISSING]`.
3. **Doctrine conflict**: If developing the claim contradicts an `ACTIVE` entry in `doctrine-register`, halt and emit `[ESCALATE]` (`[DOCTRINE-CONFLICT]`) citing the exact `DR-NNN` ID.
4. **No silent certainty**: Unresolved empirical or formal unknowns discovered in Stage 4 MUST remain explicitly tagged `[OPEN-GAP]` in Stage 5 rather than smoothed away.

## Execution Protocol

1. Load `references/concept-loop-rubric.md` for stage exit criteria.
2. **Stage 1 — Source Notes (`## 1. Source Notes`)**: Quote or anchor the raw note(s) verbatim with exact `source_file:line` references; separate author text from worker synthesis.
3. **Stage 2 — Claim (`## 2. Claim`)**: Distill one sharp, falsifiable proposition with explicit `Scope (holds for)` and `Boundary (does not hold for)`.
4. **Stage 3 — Mechanism (`## 3. Mechanism`)**: Specify the concrete causal chain, formal rule, or structural invariant by which the claim holds (what inputs/conditions produce what outputs/effects, and what breaks it).
5. **Stage 4 — Gaps (`## 4. Gaps`)**: Enumerate missing derivations, unverified empirical premises, edge cases, and open tensions as numbered `[OPEN-GAP]` items (distinguishing `SOLVABLE-NOW` vs. `NEEDS-AUTHOR-DECISION`).
6. **Stage 5 — Development (`## 5. Development`)**: Expand only the `SOLVABLE-NOW` gaps into concrete draft prose/formal notation while keeping every `NEEDS-AUTHOR-DECISION` item visibly flagged.
7. Run `python scripts/check_concept_dossier.py <dossier.md> --format json` via `run_verifier`.

## Degraded-Mode Fallbacks

- **No local script execution:** Verify all 5 headings, source anchors, scope boundaries, and `[OPEN-GAP]` tags manually; print `python scripts/check_concept_dossier.py <dossier.md> --format json` and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Complete one stage per turn, outputting `STAGE: <1..5> | ANCHOR: <file:line> | CONTENT: <text> | OPEN_GAPS: <list>`.

## Output Contract

```markdown
# Concept Dossier: <Concept Name>

## 1. Source Notes
- Anchor: `<file:line>` — "<verbatim note>"

## 2. Claim
- **Proposition:** ...
- **Scope (holds for):** ...
- **Boundary (does not hold for):** ...

## 3. Mechanism
- ...

## 4. Gaps
- `[OPEN-GAP]` (`SOLVABLE-NOW` | `NEEDS-AUTHOR-DECISION`): ...

## 5. Development
- ...
```

## Gotchas

- `conceptual-architect` orders chapters across the book; `concept-development` builds the internal machinery of one concept out of a raw note—keep them cleanly separated.
- Skipping straight from `Notes` to polished prose hides broken mechanisms behind fluent sentences.
