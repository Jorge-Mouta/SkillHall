---
name: plain-summary-fidelity-auditor
description: "Audits plain-language summaries, explainer pages, or simplified guides against their formal source texts to ensure readability edits never drop conditions, exceptions, caps, or deadlines Use when a legal, policy, insurance, or terms document has been simplified for general readers and you must verify the simplified text preserves the formal terms Do not use for triaging contracts for red-flag clauses without comparing a summary (route to research/contract-clause-triager), giving legal advice, or formatting bibliographies."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "plain-language,summary-fidelity,condition-preservation,terms-summary,readability-safety"
  status: "VERIFIED"
---

# Plain Summary Fidelity Auditor

Readability gains can become legal misstatements when a simplifier drops 'except', 'up to', or 'within 30 days of delivery'. Compare condition structures, not just gist. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Source formal document text (terms of service, policy rules, benefits summary, warranty text) with section/clause locators
- Draft plain-language summary or simplified FAQ with bullet IDs or line locators
- Reading-level target (e.g., grade 8 plain language) and summary length cap
- Mandatory non-waiver / authoritative-source notice policy supplied by organization or legal (verbatim text if required)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to extract numbers, deadlines, caps, conjunctions (`unless`, `except`, `provided that`, `only if`, `subject to`), and negations from source clauses.
- - `propose_diff` to restore omitted qualifiers and conditions with minimal plain-language edits.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Decompose Source Clauses into Logical Condition Trees: for each clause extract tuple `(Actor, Obligation/Right/Prohibition, Trigger condition, Scope limit, Exceptions, Quantitative cap/floor, Deadline and time anchor, Consequence)` with exact section locator. Preserve modal force: `may` (permission/discretion to request) vs `must` (mandatory obligation) vs `will` (commitment) — flag modal upgrades like `'we may refund'` -> `'we will refund'` as `MODAL_FORCE_ESCALATION`.
2. Verify Every Logical Operator & Exception: conditionals (`if`, `only when`, `provided that` — cumulative `AND` conditions must stay cumulative not turned into `or`), exceptions (`except`, `excluding`, `unless`), subordinations (`subject to` — check cross-referenced sections `subject to §6` are also in supplied source text, else tag cross-section dependency `[SOURCE-MISSING]` even on bullets citing present sections!), and quantifiers (`up to`, `at least`, `not exceeding`).
3. Check Quantitative Caps & Deadline Anchors verbatim on numbers and dimensions: distinguish per-claim cap vs per-year aggregate cap (`CAP_SCOPE_CONFLATION`), fixed `$500` vs `up to $500` (`QUANTIFIER_DROP`), and deadline start-anchor `30 days of delivery` vs `30 days of ordering` (`DEADLINE_ANCHOR_SHIFT` — order vs delivery vs receipt vs invoice date are different start events!).
4. Check Polarity & Negations: flag summary reversing exclusion into inclusion (`shipping excluded` -> `shipping refunded` = `POLARITY_INVERSION` CRITICAL) and equally flag UNDERSTATEMENT of confirmed rights (`shipping included` source summarized as `not covered`). Source absence of refund right (`non-refundable`) summarized as a money-back guarantee is `CONTRADICTED_SOURCE` `POLARITY_INVERSION` CRITICAL.
5. Reject Generic Disclaimer Cop-Out: adding tiny grey text or generic `'terms apply'` footer NEVER cures an affirmative false or misleading summary statement (`GENERIC_CAVEAT_COPOUT`) — restore omitted conditions inline in plain words first; non-waiver footer is an additional layer used verbatim ONLY when supplied by legal policy (never invent legal footer wording).
6. Write Plain-Language `propose_diff` Patches that keep BOTH fidelity and readability (replace legalese `in the event that` -> `if`, `prior to` -> `before`, use short sentences with concrete numbers and bounds like `up to $250 per claim`, gloss technical legal words carefully marked for counsel check e.g., consequential `(indirect)` gloss tagged for `[LEGAL-VERIFY]` since legal definitions vary by jurisdiction).
7. Assign item verdicts (`FAITHFUL_PLAIN`, `SIMPLIFIED_ACCEPTABLE` with listed non-material omissions, `DROPPED_CONDITION`, `QUANTIFIER_OR_CAP_DISTORTION`, `CAP_SCOPE_CONFLATION`, `DEADLINE_ANCHOR_SHIFT`, `MODAL_FORCE_ESCALATION`, `POLARITY_INVERSION`, `[SOURCE-MISSING]`) and overall status `READY_FOR_LEGAL_REVIEW` (only when 0 CRITICAL/MAJOR distortion on bullets with full source coverage) vs `BLOCKED_FIDELITY_ERRORS` vs `CANNOT CERTIFY — PARTIAL SOURCE COVERAGE` when source sections are missing.

## STOP and escalation
- STOP before declaring summary legally enforceable or legally compliant — licensed legal counsel review is required before external publication.
- Never issue a blanket 'all bullets faithful' certificate when source sections referenced by summary are missing or blank (`CANNOT CERTIFY` partial coverage).
- Never change numeric values, units, time windows, or caps to make summary shorter or more appealing.
- ESCALATE to legal counsel via `[ESCALATE]` on `POLARITY_INVERSION` of rights/exclusions, statutory/user `DEADLINE_ANCHOR_SHIFT`, or safety-critical modification invitations that contradict conditions.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Fidelity Verification Matrix (item ID, summary locator+text, source locator, missing/changed condition component, severity, verdict tag)
- Quantitative & Deadline Cross-Check (value + unit + bound `up to`/exact + time anchor + cap scope per-claim vs annual)
- Modal & Polarity Checks (source modal verb vs summary verb, polarity flips with exact quotes)
- Plain-Language `propose_diff` Patches (short sentences preserving every condition/exception inline) + verbatim supplied footer (only if supplied by policy) + Overall Status tag
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If source PDF has no OCR text, request OCR export or page images — never guess clause text from headings.
- When word budget prevents listing all edge exceptions, use concrete top-exclusion naming plus specific section pointer and escalate trade-off to legal owner rather than generic 'conditions apply' alone.
- If sentence readability checker script unavailable, report sentence word counts explicitly as measurable proxy and label grade-level estimate as unmeasured.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
