---
name: technical-prose-editor
description: Use this skill to edit philosophical and technical prose for precision, formal rigor, active voice, and zero AI-slop filler while preserving exact terminology and logical structure. Trigger when tightening dense analytical drafts, stripping synthetic clichés, or clarifying convoluted sentences without altering claims. Do not use for auditing cross-chapter contradictions, steelmanning opposing arguments, or verifying external citations.
license: MIT
metadata:
  version: "1.0.0"
  status: "VERIFIED"
  spec: "agentskills.io/v1"
---

# technical-prose-editor

Edit philosophical and technical prose for maximum precision, clarity, and formal rigor—eliminating filler, hedging clusters, and synthetic AI clichés without altering the author's thesis or defined terms.

## Inputs Expected

- Target prose file or excerpt (`read_target`).
- Optional list of protected technical terms that must not be paraphrased.

## Abstract Capability Contract

- `read_target`: read the exact prose excerpt to edit.
- `run_verifier`: execute `scripts/check_prose_slop.py` to detect banned AI-slop lexicon and filler patterns.
- `propose_diff`: emit minimal, reviewable before/after edits rather than rewriting unrelated passages.
- `emit_report`: deliver the edited prose and change rationale.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of guessing when:

1. **Protected-term ambiguity**: A sentence is so ambiguous that editing it requires choosing between two distinct philosophical meanings (present both candidate readings and halt).
2. **Logic alteration risk**: Never drop modal qualifiers (`necessary`, `sufficient`, `prima facie`, `ceteris paribus`) or quantifiers (`some`, `all`, `at most`) to make a sentence sound punchier.
3. **Verifier unavailable**: If `scripts/check_prose_slop.py` cannot execute, run the lexicon check manually and tag `[UNVERIFIED-LOCAL-RUN]`.

## Execution Protocol

1. Load `references/prose-rigor-rules.md` for formal style invariants.
2. Run `python scripts/check_prose_slop.py <target-file> --format json` via `run_verifier` to flag AI-slop phrases, throat-clearing openings, and stacked hedges.
3. Lock all defined technical terms, formal symbols, and modal/quantifier qualifiers as immutable.
4. Apply three surgical passes:
   - **Cut filler**: Remove throat-clearing ("It is important to note that..."), synthetic clichés ("delve", "tapestry", "underscore", "testament to"), and redundant adverbs.
   - **Clarify syntax**: Convert nominalizations and buried verbs into direct active clauses; split sentences exceeding 45 words unless parallelism requires it.
   - **Preserve register**: Keep formal analytical tone—never inject conversational fluff, rhetorical questions, or marketing cadence.
5. Emit minimal diffs plus a summary of preserved qualifiers.

## Degraded-Mode Fallbacks

- **No local script execution:** Scan manually against `references/prose-rigor-rules.md`, print `python scripts/check_prose_slop.py <target-file> --format json`, and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Edit one paragraph per pass using `BEFORE:` / `AFTER:` blocks.

## Output Contract

```markdown
## Technical Prose Edit

### Verifier Summary
- Slop/filler hits before: <n> | after: <n> (or `[UNVERIFIED-LOCAL-RUN]`)

### Revised Text
<edited prose>

### Change Log
| Edit | Reason | Preserved Qualifiers |
| :--- | :--- | :--- |
```

## Gotchas

- Stripping `prima facie` or `all else equal` makes prose shorter at the cost of making the philosophical claim false.
- Do not paraphrase an author's defined technical term with a "prettier" synonym.
