---
name: interaction-pattern-benchmarker
description: "Benchmarks how comparable products implement one specific interaction pattern across supplied screenshots, flows, or recordings with step counts, edge states, and tradeoffs Use when designers need to compare a narrow interaction (like destructive confirmations, date-range pickers, or permission priming) across 3 to 8 products using supplied evidence Do not use for comparing vendor market positioning or pricing tiers (route to research/competitor-landscape-auditor), designing a brand-new pattern without reference evidence, or running live automated browser scraping."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "interaction-patterns,competitive-ux-benchmark,pattern-comparison,micro-interactions,design-research"
  status: "VERIFIED"
---

# Interaction Pattern Benchmarker

Benchmark mechanisms, not vibes. Compare how each product handles the same micro-task step by step — including error, keyboard, and recovery states — then map tradeoffs to your constraints. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Target interaction pattern defined as a precise user micro-task (e.g., undo after deleting a project, applying date-range filters and clearing them)
- Supplied evidence per product: annotated screenshots in sequence, click-flow recordings transcript, or documented flow notes with product/version label
- Context constraints for our product (mobile vs desktop, keyboard-heavy power users, accessibility target, risk severity of mistakes)
- Specific evaluation criteria requested (step efficiency, error prevention, discoverability, undo cost)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to save the benchmark matrix and synthesis recommendation as a Markdown report when requested.
- - `check_ref` to verify every claimed step or state is visible in supplied evidence before counting it.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Define the canonical task script for the pattern so all products are compared on identical goals (for example 'user applies two filters, then removes only one filter, then clears all filters' — not vague 'filtering UX').
2. Inventory supplied evidence per product and tag evidence completeness per task state: `EVIDENCE_COMPLETE` (all target steps + edge states captured), `EVIDENCE_PARTIAL` (happy path only — missing edge states), or `EVIDENCE_MISSING` (product listed without usable flow evidence). Never infer missing states as present or absent — mark `[UNVERIFIED]` per unobserved state.
3. Extract per-product flow table: total interaction steps/clicks for canonical task, intermediate state feedback (how user sees active filters or pending action), error prevention mechanism (confirm modal vs inline validation vs disabled invalid options vs none), reversibility/recovery path (undo toast with duration seconds if shown, history restore, or irreversible delete), and progressive disclosure choice.
4. Audit accessibility and keyboard hooks ONLY where visible in supplied evidence (focus outline visible in screenshots, documented keyboard shortcuts, labels present) — mark unverified screen-reader or keyboard behavior as `NOT_OBSERVED` rather than passing/failing blind.
5. Compare pattern archetypes (not vendor copy-paste): group products into archetype mechanisms (e.g., friction-before vs recovery-after for destructive actions) and map the specific tradeoff each archetype creates (accidental-action rate vs expert speed/click count).
6. Synthesize 2-3 concrete design options for our product tied to OUR constraints from inputs (risk severity, user frequency, keyboard workflow), citing which benchmarked tradeoff each option inherits — do not declare 'majority does X so we must do X' when our risk profile differs.
7. Deliver comparison matrix, tradeoff narrative, and recommended option with explicit unresolved evidence gaps and a small validation check before committing.

## STOP and escalation
- STOP before counting steps or features not shown in supplied product evidence — mark unobserved steps `[UNVERIFIED]` and cap benchmark scope.
- Never scrape live competitor sites, bypass logins, or use dark-pattern copy verbatim for production without rewriting to our voice and legal review.
- Do not copy protected brand illustrations or distinctive visual branding from competitor screenshots — benchmark interaction structure only.
- ESCALATE to accessibility specialist when no supplied evidence shows keyboard/screen-reader behavior and pattern touches high-risk flows.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Canonical Task Script and Evidence Coverage table per product (`EVIDENCE_COMPLETE` / `EVIDENCE_PARTIAL` / `EVIDENCE_MISSING`)
- Pattern Comparison Matrix (steps, active-state feedback, error prevention, recovery path, disclosure model, observed keyboard cues, `[UNVERIFIED]`/`NOT_OBSERVED` tags)
- Archetype & Tradeoff summary (friction-before vs recovery-after mechanisms and their costs)
- Recommended pattern option(s) for our constraints with evidence caveats and pre-build validation step
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If fewer than 3 products have usable flow evidence, label report `LIMITED_SAMPLE_BENCHMARK` and avoid claiming industry-standard consensus.
- When screenshots omit timing (e.g., toast undo duration), state duration as `NOT_OBSERVED` rather than guessing standard 5 seconds.
- If products are desktop-only while our target is mobile, flag transferability gap and separate desktop tradeoffs from mobile implications.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
