---
name: brand-likeness-boundary-planner
description: "Translates supplied likeness, talent, or mascot permission terms into concrete visual production guardrails for briefs, pose sheets, and scene concepts Use when a creative team has permission terms or brand character rules and needs clear approved poses, contexts, pairings, and forbidden depictions for illustrators or art directors Do not use for giving legal opinions on IP or publicity rights, auditing contract red-flag clauses (route to research/contract-clause-triager), or designing original character anatomy from scratch (route to arts/character-visual-designer)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "likeness-guardrails,mascot-rules,brand-safety,creative-brief,usage-permissions"
  status: "VERIFIED"
---

# Brand Likeness Boundary Planner

Artists should never have to read legal prose to know what a character or celebrity likeness may not do in frame. Convert supplied permission terms into drawable positive and negative rules while flagging gaps for legal review. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Supplied permission summary or brand character usage manual (non-confidential excerpts)
- Target deliverable formats (OOH, packaging, social sticker, event backdrop) and dates
- Talent or brand list of approved products, tones, and co-branding restrictions
- Approver contacts and escalation path for edge-case concepts

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `propose_diff` to emit replacement guardrail text for a draft brief where a proposed scene crosses a boundary.
- - `check_ref` to verify each Do and Avoid rule cites its source clause or brand-manual page.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Separate permission facts from assumptions: list each documented allowance (channel, territory, duration, product category) with its source locator and tag unlocated terms [UNVERIFIED].
2. Define the canonical look block: must-keep facial proportions, signature palette tokens, costume/logo lockups, and minimum clear-space or size limits supplied by the brand.
3. Write an Approved Contexts table pairing permitted settings, props, gestures, and co-branded products with concrete visual examples that artists can draw directly.
4. Write a Forbidden Depictions table derived from stated exclusions (for example: no alcohol pairing, no political endorsement, no altered facial proportions, no implied personal quote).
5. Add high-risk gray-zone tests: satire/exaggeration limits, before/after body edits, crisis/news contexts, competitor placement in adjacent frame, and AI face-swap or voice pairing.
6. Draft replacement brief language via `propose_diff` whenever an existing concept brief violates a rule, preserving creative intent while changing setting or gesture.
7. Attach an approval routing line naming the exact sign-off owner and required review stage before final art is commissioned.

## STOP and escalation
- STOP if asked whether a usage is legally permitted or infringement-free; label legal conclusions out of scope and route to counsel.
- STOP if permission terms are missing or contradictory; emit a provisional boundary sheet tagged [UNRESOLVED] rather than inventing allowed uses.
- Do not invent fake quotes or testimonial endorsements attributed to real talent in examples or mockups.
- ESCALATE to brand owner or legal when a concept requires editing face/body proportions or placing the likeness beside controversial subjects.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Permission basis ledger with source locators and [UNVERIFIED] tags
- Canonical look block (must-keep proportions, palette, lockups, clear-space rules)
- Approved Contexts and Forbidden Depictions tables with concrete visual examples
- Gray-zone escalation checklist and brief `propose_diff` rewrites
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- When brand guidelines are image-only or partially missing, state which visual tokens could not be measured and use named descriptive placeholders marked [ASSUMED].
- If deliverable channel or territory is unspecified, default to strictest supplied channel and territory and label the assumption.
- If multiple permission documents disagree on dates, keep both dates visible and block final art sign-off until the owner resolves the conflict.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
