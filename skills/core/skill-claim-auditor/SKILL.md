---
name: skill-claim-auditor
description: "Audits a skill package's frontmatter description and body promises against its bundled verifier scripts, fixture coverage, and protocol steps to flag semantic capability overclaims Use when reviewing or publishing a SKILL.md whose summary promises detection, verification, or automation abilities that its deterministic verifiers may only partially test Do not use for vetting untrusted skills for malware or supply-chain compromise (route to security/skill-supply-auditor), running full Gates 0-6 package authoring/auditing (route to core/agnostic-skill-authoring), or benchmarking live model accuracy."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "core"
  tags: "skill-claims,verifier-parity,overclaim-detection,contract-audit,doc-evidence-alignment"
  status: "VERIFIED"
---

# Skill Claim Auditor

Lint checks that cited scripts exist and flags match argparse — it cannot check whether your description promises OWASP coverage while your script greps two strings. Audit semantic claim-to-verifier parity. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Target skill directory with SKILL.md, metadata/description, references/, scripts/, and fixtures/
- Any claimed capability statements in README/site snippets for the skill
- Bundled verifier script source code (`scripts/*.py`) and fixture expected outputs

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `list_workspace` to enumerate package files (`SKILL.md`, `scripts/`, `references/`, `fixtures/`) within scope.
- - `search_corpus` to locate `def ` functions, regex patterns, AST checks, and rule identifiers inside bundled scripts to map what they actually check.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Extract all Capability Promises from `description` frontmatter, H1 intro, and body (`P1`..`Pn` with exact quote): categorize promise strength as `DETERMINISTIC_VERIFIED` (claims skill verifies/audits/ensures via deterministic check), `PROCEDURAL_GUIDED` (provides heuristic workflow for agent to perform), or `MARKETING_SUPERLATIVE` ('guarantees detection', 'complete', 'all', 'zero false positives', '100% secure').
2. Inventory What Verifiers Actually Check by reading each `scripts/*.py` file via `read_target` (do NOT rely on script filename or docstring claims alone — read rule implementation!): list exact checks performed (e.g., function name + regex/AST condition + which error class emitted) and build Verifier Scope Summary (`checks 14 specific patterns for XSS sinks; checks 2 hardcoded password strings; does NOT trace data flow`).
3. Map Each Promise -> Verifier Coverage class: `FULLY_COVERED_BY_SCRIPT` (every condition required to substantiate promise is deterministically tested by script rules), `PARTIALLY_COVERED` (script tests narrow subset of promised scope — quantify subset e.g., 2 rule types vs 10 named categories), `AGENT_PROCEDURE_ONLY` (no deterministic script check exists — verification relies on agent following prose steps, so deterministic verifier cannot certify outcome), or `NO_SUPPORT` (promise asserts capability neither script nor protocol steps address at all!).
4. Audit Empirical / Accuracy Claims: look for claims in text like 'catches 95% of bugs', 'proven 2x faster', 'benchmark-proven lift', or `VERIFIED_2X2` badge claims -> check `promotion-receipt.json` or supplied empirical matrix receipt presence and match exact `skill_md_sha256` version pin: if no matching receipt exists or receipt SHA != current SKILL.md SHA (`STALE_RECEIPT_SHA`), tag claim `EMPIRICAL_RECEIPT_MISSING` (static Layer 1 lint PASS never substantiates empirical lift or accuracy percentages!).
5. Check Fixture & Assertion Blind Spots: inspect `fixtures/eval-suite.json` assertions — flag suites where assertions only test `contains_ci` of generic words or always-pass wrappers while `description` claims hard bug detection (`WEAK_ORACLE_FOR_CLAIM`), and verify that regression fixtures exist for documented failure modes promised in description.
6. Draft minimal narrowed description/body `propose_diff` rewrites that state EXACTLY what script checks deterministically vs what agent performs heuristically, using honest qualifiers (for example replace 'Audits all OWASP Top 10 risks' with 'Checks 12 deterministic regex rules for SQL string concatenation and command injection sinks; reviews other OWASP classes heuristically without deterministic guarantee').
7. Assign per-promise Verdict (`SUPPORTED_BY_VERIFIER`, `OVERCLAIMED_NARROWER_VERIFIER`, `PROCEDURAL_NOT_VERIFIED`, `EMPIRICAL_RECEIPT_MISSING`, `UNSUPPORTED`) and package-level alignment verdict (`ALIGNED`, `NEEDS_NARROWING`, `BLOCKER_OVERCLAIM`).

## STOP and escalation
- STOP before editing SKILL.md or scripts directly — emit proposed diffs and findings only.
- Never assume script does what its filename says — cite exact function/line or regex behavior in evidence.
- STOP if scripts cannot be read or `SKILL.md` is missing — audit scope incomplete, verdict `[UNRESOLVED]` with files read listed.
- ESCALATE to maintainer when published skill markets deterministic verification for high-risk domains (security/privacy/medical) where verifiers are tiny regex heuristics (`BLOCKER_OVERCLAIM`).
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Claim Extraction & Strength Table (promise ID, exact quote, strength tag, locator in SKILL.md)
- Verifier Reality Summary (per script file: concrete checks read from source with line/pattern refs, plus explicit non-checks)
- Claim-to-Verifier Coverage Matrix (coverage class, evidence, verdict tag)
- Empirical Receipt Check (receipt presence and `skill_md_sha256` match vs current SKILL.md)
- Narrowed `propose_diff` description/body replacements and package alignment verdict (`ALIGNED` / `NEEDS_NARROWING` / `BLOCKER_OVERCLAIM`)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If script source is obfuscated or >2,000 lines exceeding context, audit rule table/constants and main check dispatch via targeted `search_corpus` and mark unread modules `[UNINSPECTED]`.
- When skill intentionally has no bundled scripts (pure judgment workflow), verify description does not promise deterministic verification — judge `AGENT_PROCEDURE_ONLY` scope honesty instead.
- If receipt files exist outside skill folder, ask for path and hash receipt file before trusting embedded numbers.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
