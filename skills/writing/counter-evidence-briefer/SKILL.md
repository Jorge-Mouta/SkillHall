---
name: counter-evidence-briefer
description: "Builds a structured counter-case brief testing a one-sided claim or pitch memo with primary counterexamples, falsifying conditions, and explicit refutation-strength ratings Use when before making a high-stakes decision you want the strongest evidence-backed opposing case to a proposal or thesis, not generic devil's-advocate brainstorming Do not use for copyediting argument flow or prose of a manuscript (route to writing/adversarial-reviewer for structural text critique), writing neutral literature reviews, or attacking people rather than evidence."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "counter-evidence,steelman-opposition,red-team-claims,refutation-strength,evidence-testing"
  status: "VERIFIED"
---

# Counter Evidence Briefer

A real counter-brief hunts for disconfirming primary evidence rather than rhetorical nitpicks. Distinguish a direct falsification of a claim from a mere boundary condition where it works less well. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Original claim, thesis statement, or pitch memo with explicit claims/numbers and target scope (population, conditions, timeframe)
- Evidence base currently cited by claim proponent (so counter-brief addresses, not ignores, their best evidence)
- Supplied external primary sources/datasets or permission to research via `search_corpus` (note: run searches via abstract verbs, tag offline sources `[UNVERIFIED-NO-WEB]` when no web)
- Decision at stake (what decision depends on claim being true vs false)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to find primary studies, official datasets, failure reports, or postmortems reporting outcomes against the claim.
- - `check_ref` to compare counterexample scope (population, version, timeframe, denominator) against original claim scope.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Decompose original thesis into falsifiable sub-claims (`C1`, `C2`...) with their stated scope and strength wording (universal 'always/never' vs probabilistic 'usually/improves by X%' — a claim only saying 'can improve' is NOT falsified by one failure case!).
2. Extract proponent's strongest supporting evidence and score its quality (sample size, control group, primary vs advocacy source) — counter-brief must acknowledge what survives scrutiny rather than strawmanning.
3. Search for disconfirming evidence in three distinct classes: (a) Direct counterexamples inside claimed scope (where claim predicts success and measured outcome failed), (b) Boundary reversals (claim holds in condition A but reverses sign in condition B — label `CONDITIONAL_BOUNDARY` not universal falsification), and (c) Alternative causal explanations (measured correlation explained by confounder Z rather than proposed cause — label `ALTERNATIVE_MECHANISM` requiring design evidence to separate).
4. For each counter-evidence item build a Source-to-Claim Map: Source locator/URL, publication date, study/system/sample scope, exact counter finding value, and Scope Overlap with target claim (`EXACT_SCOPE_MATCH`, `PARTIAL_SCOPE_OVERLAP` with differing parameter named, or `OUTSIDE_SCOPE` — discard or relegate outside-scope evidence).
5. Rate Refutation Strength per sub-claim honestly: `STRONG_REFUTATION` (multiple independent primary studies matching exact claim scope show opposite outcome or direct factual contradiction of stated number), `MODERATE_CHALLENGE` (credible counterexamples on partial scope or boundary conditions), `WEAK_OR_ANECDOTAL` (small unverified cases or non-independent commentary), or `NO_MATERIAL_COUNTER_FOUND` (record honestly when search fails to find counter-evidence — do NOT invent opposition to look balanced!).
6. Steelman the proponent's best rebuttal to each strong counterexample (how they would legitimately explain it away if scope differs) and state what additional evidence would settle the dispute.
7. Deliver concise Counter-Case Brief ending with Practical Risk Implications (what happens if original claim fails on C1/C2 in our specific decision) and concrete pre-commitment tests/pilots to resolve contested points.

## STOP and escalation
- STOP before fabricating counter-studies, URLs, or failure statistics — every counter-evidence item needs a verifiable supplied locator or real `search_corpus` result.
- Do not misrepresent a `PARTIAL_SCOPE_OVERLAP` counterexample as universal disproof of a narrow claim — match claim strength wording exactly.
- STOP if user asks for a dishonest hit piece hiding strong counter-rebuttals — provide steelman rebuttal side-by-side.
- ESCALATE if proponent and opponent sources disagree on underlying raw data authenticity or fraud allegations — route to domain audit rather than declaring fraud.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Sub-claim Decomposition & Proponent Evidence Audit (C1..Cn, stated scope and claim strength)
- Counter-Evidence & Refutation Matrix (counter ID, source+locator+date, exact finding, scope overlap tag, mechanism class, Refutation Strength tag)
- Steelman Rebuttal & Adjudication columns (strongest proponent rebuttal + evidence that would settle it)
- Decision Risk Implications and Pre-Commitment Verification tests (or `[UNVERIFIED-NO-WEB]` offline gap note)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If offline and no external primary sources supplied locally, build counter-case structure from supplied materials and internal logic checks, mark external empirical refutations `[UNVERIFIED-NO-WEB]` and list exact queries to run when online.
- When claim text is emotional/rhetorical, restate it neutrally in falsifiable form before testing and show restatement to user.
- If only advocacy or commentary sources exist on opposing side, label them `COMMENTARY-TIER` and cap refutation strength at `WEAK_OR_ANECDOTAL`.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
