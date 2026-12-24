---
name: editorial-rule-contract-writer
description: "Translates vague brand voice and tone guidelines into falsifiable editorial rule contracts separating objective lintable rules from subjective voice judgment with concrete boundary examples Use when a style guide says 'be bold, warm, and clear' or 'sophisticated but approachable' and editors or models apply it inconsistently Do not use for linting a manuscript's heading structure and footnote syntax (route to writing/structure-style-linter), editing filler out of a single article directly (route to writing/anti-slop-editor), or writing marketing campaigns."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "editorial-contract,style-rules,voice-tone-spec,falsifiable-criteria,brand-voice"
  status: "VERIFIED"
---

# Editorial Rule Contract Writer

A style rule you cannot test is a wish, not a contract. Separate deterministic lexical/syntactic rules from subjective voice goals — and never pretend subjective taste is machine-checkable. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Existing brand voice and tone guide text or stakeholder adjectives (e.g., 'witty, premium, human')
- Content channels and formats covered (UI microcopy, long-form blog, support macros, technical docs — rules often differ per channel!)
- Hard constraints supplied (reading level ceiling, jargon ban list, forbidden claims, regional spelling standard)
- 3–5 approved exemplar passages written by brand team (for calibrating subjective examples)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to save the editorial rule contract Markdown to a path.
- - `propose_diff` to rewrite vague style adjectives into paired positive and negative rule statements.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Split brand adjectives into Decomposition Triplets: for each adjective (e.g., 'warm', 'bold') write (a) Intended Reader Effect, (b) Concrete Linguistic Behaviors that produce it, and (c) **Overdrive Failure Mode** (what 'warm' becomes when overdone — saccharine fake familiarity using user's first name 4 times and exclamation marks everywhere; what 'bold' becomes — ALL CAPS hype and unverified superlatives).
2. Separate rules into two clean verification tiers with explicit tags: **Tier A Deterministic/Lintable Rules** (regex/token countable — e.g., banned phrase list exact strings, sentence length ceiling in words `<= 24` words average per paragraph or `<= 30` max words per sentence, passive-voice heuristic rate or specific banned constructions, exclamation mark budget `<= 1` per 200 words or `0` in error messages, Oxford comma rule on/off, regional spelling `en-US` vs `en-GB`, specific capitalizations of product terms verbatim) vs **Tier B Subjective Judgment Rules** (humor quality, appropriate warmth for context, originality of metaphor, brand attitude — explicitly marked `REQUIRES_HUMAN_OR_RUBRIC_REVIEW`, never represented as regex-verifiable!).
3. Define context-scoped rule exceptions explicitly: same brand voice differs by channel and severity — rule overrides per channel (for example 'witty voice allowed in marketing blog — FORBIDDEN in billing error messages, data-loss warnings, or security alerts where tone MUST be plain and direct'). Build a Channel Tone Override Matrix so global rule never overrides safety/clarity-critical message context!
4. Write For / Against Lexical & Phrase Lists with exact strings: Prefer list (words/constructions fitting voice — concrete verbs, second person `you` where appropriate) and Avoid list (corporate jargon like `synergize`, `leverage` as verb, hype adjectives `revolutionary`, `world-class`, or brand-specific forbidden terms) with exact-match case sensitivity stated (`contains_ci` vs case-sensitive) so linter implementers know how to match.
5. Author Boundary Pair Examples (Before / After triplets) for every major rule: Weak/Breaches rule (label exact rule ID breached e.g., `R-03` sentence >30 words and exclamation budget exceeded), Revised/Passes deterministic rules, and Why-it-passes with numbers counted (word count computed exactly — never say 'shorter sentence' without word counts!).
6. Write Grader & Escalation Rules for skill authors using this contract: how to write non-brittle assertions (`contains_ci` for mandated terminology or punctuation bans on narrow scope — warn that asserting `not_contains_ci 'excited'` breaks 'not excited'? irrelevant — write clean grader guidance: assert specific forbidden hype terms on sentences where context disallows them, never ban generic words that appear inside words like `key` in `keyboard`), `max_words` checks for tight snippets, and explicit fallback for Tier B rules (blind human review rubric on 1–5 anchored scale with exemplar anchors from input exemplars — tag anchors not supplied as `[NEED-EXEMPLARS]`).
7. Run `verify_state` audit on contract itself: every Tier A rule states measurable unit (words, count, exact string, spelling dictionary), every Tier B rule carries review-method label, and every rule ID referenced in Before examples exists in contract table.

## STOP and escalation
- STOP before declaring subjective voice quality deterministically guaranteed — label Tier B rules judgment-only.
- Do not invent brand-specific forbidden words as if company policy mandates them — mark suggested defaults `[PROPOSED]` pending brand owner sign-off.
- STOP if style rules conflict with clarity/safety instructions (e.g., 'always be quirky and use puns' applied to medical dosage instructions) — safety/clarity override must win explicitly and escalate.
- ESCALATE to brand owner when exemplar passages contradict stated rules (e.g., exemplar uses 3 exclamation marks while adjective rule says none — surface contradiction rather than silently picking).
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Adjective Decomposition Table (adjective, reader effect, concrete behaviors, overdrive failure mode)
- Editorial Rule Contract Table (`R-01`..`Rn`, Tier `TIER_A_LINTABLE` vs `TIER_B_SUBJECTIVE`, exact rule & parameters, scope/channel, verification method or grader hint)
- Channel Tone Override Matrix (channel/message type vs tone override rules and mandatory clarity style)
- Prefer / Avoid Exact Lists (case-sensitivity noted) and Before / After Boundary Pairs with exact word counts
- Rubric Anchors for Tier B (`[NEED-EXEMPLARS]` flagged if exemplars missing) and Contradiction Escalations
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If zero brand exemplar passages supplied, mark Tier B rubric anchors `ILLUSTRATIVE-ONLY` (constructed illustrative examples, not calibrated brand ground truth) and request 3 approved brand samples.
- For non-English languages, separate rules requiring language-specific tokenizer/hyphenation from direct translations (word counts differ across languages — specify unit per language).
- When existing style guide is purely visual (fonts/colors), clarify scope mismatch — deliver only editorial prose rules and route visual tokens to design spec skill.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
