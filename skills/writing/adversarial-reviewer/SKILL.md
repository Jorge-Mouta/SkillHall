---
name: adversarial-reviewer
description: Interrogate a draft for logical and philosophical soundness, exposing unstated premises, equivocation, category errors, non-sequiturs, and weak analogies, then formulate the strongest counterargument (steelman). Use when reviewing, critiquing, or stress-testing a thesis. Do not use for prose editing, structural reordering, citation verification, or term-consistency auditing.
license: MIT
metadata:
  version: "1.0.1"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "adversarial,logic,steelman,critique,philosophy,argument"
  status: "VERIFIED"
---

# adversarial-reviewer

Interrogate a draft for logical and philosophical soundness: unstated premises,
equivocation, category errors, non-sequiturs, motte-and-bailey shifts, and weak
analogies. Formulate the strongest possible counterargument (steelman). Zero
sycophancy: no praise, no softening. Does not edit prose, restructure, or
check facts.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- The draft, argument, or thesis to interrogate.
- Optional target audience or opposing school of thought to steelman against.

## Abstract Capability Contract

- `read_target`: read the exact argument text without truncating premises.
- `search_corpus`: check whether the author already addressed an objection elsewhere.
- `propose_diff`: deliver the structured adversarial review.
- `emit_report`: output the steelman and attack vectors.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of fabricating objections when:

1. **No arguable thesis**: The input is purely descriptive, an outline, or a raw data table with no inferential claim.
2. **Missing premise context**: The excerpt references an external proof or prior chapter not supplied (mark `[MISSING-PROOF-CONTEXT]`).
3. **Anti-sycophancy**: Never praise the argument before attacking it; never soften a fatal counterexample.

## Execution Protocol

1. Load `references/argument-attack-checklist.md` for complex multi-step arguments.
2. Reconstruct in standard form: premises (P1..Pn), hidden premises (H1..Hm), conclusion (C).
3. Steelman first: state the strongest charitable version before attacking.
4. Execute attack vectors: unstated premises, equivocation, category errors, non-sequiturs, motte-and-bailey, weak analogies.
5. Produce counterexample: one concrete scenario where premises hold but conclusion fails.

## Output Contract

Use exactly these headings, in order:

1. `## Standard-Form Reconstruction` (P1..Pn, H1..Hm, C).
2. `## Steelman`.
3. `## Attack Vectors` (each with severity; name the flaw, for example `Category error`).
4. `## Counterexample`.
5. `## Verdict` (one word: sound, weakened, or defeated).

## Degraded-Mode Fallbacks

- If no thesis is present, emit `[NO-ARGUABLE-THESIS]` and halt.
- If premise context is missing, mark `[MISSING-PROOF-CONTEXT]` and limit scope.
- If the checker is unavailable, audit manually and tag `[UNVERIFIED-LOCAL-RUN]`.
