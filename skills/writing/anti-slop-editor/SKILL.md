---
name: anti-slop-editor
description: Make a narrow filler-removal pass on editorial and technical drafts, such as reports, essays, posts and README bodies. Remove redundant throat-clearing, buzzwords and repeated summaries while preserving every claim, quantity, meaningful hedge, source reference and intended register. Use when the author requests a minimal de-slop edit and a claim-preservation checklist. Do not use for hero or UI copy, broad formal prose restructuring, term or contradiction audits, citation verification, or mechanical replacements a script alone can perform.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "editorial,anti-slop,filler,claim-preservation,minimal-edit"
  status: "VERIFIED"
---

# Anti-slop editor

Verification scope: Layer 1 static contract, security and deterministic fixture checks. Controlled no-skill baseline and Gate 7 evaluation remain pending.

## Inputs

- Original draft or clearly scoped excerpt, intended audience and requested restrictions.
- Claims, terminology, references, quantities and qualifiers to preserve, when specified.

## Capability contract

- `read_target`: inspect the original text, its register and constraints.
- `propose_diff`: make only the minimum deletions and local repairs.
- `run_verifier`: compare original and proposed text using the supplied read-only checker.
- `verify_state`: review each changed passage and the checker output before delivering it.
- `emit_report`: provide the revision, edit log and preservation evidence.

## Procedure

1. Establish the boundary. Work on the requested excerpt. Record the original text and identify its factual assertions, quantities, units, negations, uncertainty, causal scope, references and protected terminology before editing. Load `references/claim-preservation-rules.md`.
2. Mark phrases that add no new meaning: throat-clearing, duplicate conclusions, marketing clichés, stacked redundant hedges and ornamental transitions. Distinguish stylistic hedging from uncertainty that qualifies the evidence. Keep transitions that convey a real causal or logical relationship.
3. Perform the smallest deletion or local grammatical repair that preserves the proposition and register. Leave substantive restructuring for a separate authorized edit. Do not merge distinct claims merely because they contain repeated words.
4. Compare the candidate with the original sentence by sentence. Every claim and meaningful qualifier must survive with the same scope, attribution and numerical value. If ambiguous, retain the original and report the decision instead of guessing.
5. Encode the original and candidate as `before` and `after` in JSON, and enumerate literal protected spans in `protected` (such as numerical units, modal qualifiers and source anchors). For a semantically redundant complete sentence repeated verbatim, keep the first occurrence and list that exact sentence once in optional `removed_exact_repetitions`; do not use this exception for paraphrased or context-dependent claims. Run `scripts/check_claim_preservation.py --input <path> --format json`. Use its numeric sequence and exact span-count checks as a mechanical gate. A pass cannot establish semantic equivalence; review paraphrases independently. Do not approve a change with a failed gate.

## STOP / escalation

- `[ESCALATE]` if the original text is unavailable or the requested edit requires changing a claim, evidence qualifier or meaning. Report the missing input or conflict.
- If a protected span or numeric sequence changes, return the original affected passage and report the discrepancy. A change to factual content requires separate authorization.
- If a sentence's meaning is ambiguous, keep it and report the ambiguity. Do not remove legitimate uncertainty to make language sound more confident.

## Output contract

1. **Revised text:** the complete revised excerpt (or unchanged original when blocked).
2. **Minimal edit log:** before → after, with the specific removable filler and reason for each change. Identify retained ambiguous phrases.
3. **Claim-preservation checklist:** claims and protected qualifiers, quantities and references; mechanical checker status (`PASS`, `FAIL`, or `[UNVERIFIED-LOCAL-RUN]`) and semantic review result. Report unresolved uncertainty explicitly.
4. **Escalations:** exact passage and reason, or none.

## Degraded-mode fallback

If the verifier cannot run, manually compare quantities, units, qualifiers and anchors, mark the mechanical check `[UNVERIFIED-LOCAL-RUN]`, and supply the command. For long drafts, work passage by passage with the original and proposed text side by side. After context loss, re-read both text versions and the actual checker result before approving any revision.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/preservation-cases.json`
