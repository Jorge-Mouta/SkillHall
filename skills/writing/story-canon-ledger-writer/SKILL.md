---
name: story-canon-ledger-writer
description: "Builds and updates a compact, versioned story canon ledger with chapter provenance for character facts, timelines, world rules, and open plot threads so writing can resume after context loss Use when writing a long novel, serial fiction, or multi-author worldbuilding project across many sessions where full manuscripts exceed context windows Do not use for auditing an existing finished manuscript for inconsistencies from scratch (route to writing/consistency-auditor), structuring plot beats or act arcs (route to arts/narrative-structure-editor), or editing prose line-by-line."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "story-canon,continuity-ledger,worldbuilding-state,context-reanchor,serial-fiction"
  status: "VERIFIED"
---

# Story Canon Ledger Writer

Borrow state-contract re-anchoring for fiction: store exact world canon with provenance and timestamps, mark rumors versus confirmed truth, and re-anchor on the ledger rather than a model's memory. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Chapters, scenes, or author notes supplied since last ledger version (with chapter/scene IDs)
- Previous ledger file on disk (if exists — re-read via `read_target`, never update from memory)
- Author-declared canon hierarchy (published manuscript > author outline > character rumor/dialogue claim)
- Ledger size budget (e.g., <= 1,500 tokens active packet plus archive file for inactive entries)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to write updated `canon-ledger.md` and `canon-archive.md` when output path supplied (always read prior version before overwriting).
- - `search_corpus` to find conflicting earlier statements across supplied chapters before updating a canon fact.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Re-anchor Before Update rule: if ledger file exists on disk, ALWAYS `read_target` the current ledger file (in sequential line-range chunks if file exceeds remaining context) and record its `Ledger Version` label (use `L-001`, `L-002`... counters distinct from package version) and last chapter covered — never update ledger from conversational memory after compaction.
2. Maintain Four Canon Tables with chapter provenance on every row: (1) Character Fact Sheet (character ID, canonical fact value, truth status `CONFIRMED_CANON` vs `CHARACTER_CLAIM` vs `CHARACTER_BELIEF` vs `RUMOR_UNVERIFIED`, established chapter, last updated chapter); (2) Timeline & Location Clock (track BOTH `Story Chronology Date` and `Reading Order Chapter #` separately for non-linear flashbacks, plus per-POV location, flagging physical impossibility `TIMELINE_TRAVEL_CONFLICT` only on same-timeline travel); (3) World Rules & Mechanics Constraints (exact numeric limits like jump range km or cooldown hours with source chapter and effective chapter bounds for retcons); (4) Open Plot Threads (`OPEN` thread ID, planted chapter, last touched chapter — flag `DORMANT_THREAD` with chapters-dormant count after configurable threshold as author reminder, never auto-resolve).
3. Distinguish Canonical Truth from Unreliable Speech: what a character says in dialogue (`I never went to Harbor`) is `CHARACTER_CLAIM` not `CONFIRMED_CANON` — record observed narrator fact alongside character's public claim and who heard it so dramatic irony and deception plots survive instead of being flattened into false errors.
4. Handle Retcons & Overrides Explicitly: author-approved retcons go in `RETCON LOG` with `Old value (chapter) -> New value (chapter) | Effective chapter range | Author confirmed: YES`; if retcon is explicitly 'effective Chapter N onwards' (non-retroactive), earlier chapters BEFORE N still obey OLD rule and scenes there must be checked against old rule (`RETROACTIVE_SCOPE_CHECK`); draft contradictions without author override go into `CONTINUITY_CONFLICT [UNRESOLVED]` block rather than silently overwriting.
5. Budget Split Active vs Archive: keep `canon-ledger.md` active packet within token budget (holding active characters in last/next chapters plus permanent rules and compact 1-line dormant-thread watch entries) and move inactive characters and detailed retired-thread history to `canon-archive.md` with pointer — keep a single active source of truth per character row (never have stale duplicate row in both files with conflicting states!).
6. Verify Ledger Integrity via `verify_state`: count character rows before and after update (new active + archived count must equal prior total unless author explicitly merged/deleted characters in `MERGE LOG`!), check every `OPEN` thread references known IDs, check chapter locators non-empty on every row, and compute active token estimate (`chars/4`) vs budget before atomic write.
7. Emit Session Re-Anchor Brief at top of active ledger (<=10 lines): current story day/location of main POV, physical condition (exact injury side!), who currently believes what false/true claims, must-remember active constraints (cooldown hours, retcon effective point), and immediate open crisis from last chapter.

## STOP and escalation
- STOP before updating from memory after context compaction without `read_target` on existing ledger file on disk — memory hallucination silently deletes characters and rewrites canon.
- Never promote `CHARACTER_CLAIM` or `RUMOR_UNVERIFIED` to `CONFIRMED_CANON` without narrated evidence or explicit author note.
- STOP if retcon effective scope (retroactive vs from-chapter-onwards) is ambiguous and changes whether a past scene violates rules — mark effective scope `[UNRESOLVED]` and ask author.
- Do not invent plot resolutions for open threads — record author intent only when supplied, otherwise `Payoff plan: [UNPLANNED-OPEN]`.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- `canon-ledger.md` Header (`Ledger Version L-###`, last chapter covered, active token estimate vs budget, 10-line Session Re-Anchor Brief)
- Character Canon Table (`CONFIRMED_CANON` / `CHARACTER_CLAIM` / `CHARACTER_BELIEF` / `RUMOR_UNVERIFIED` truth tags and chapter locators)
- Dual-Axis Timeline & POV Location Clock (`Story Chronology Date` + `Chapter #`, `FLASHBACK` tags vs `TIMELINE_TRAVEL_CONFLICT`)
- World Rules Table and Open Plot Threads (`DORMANT_THREAD` compact watch lines)
- `RETCON LOG` (with `Effective chapter range`), `CONTINUITY_CONFLICT [UNRESOLVED]` block, and archive pointer to `canon-archive.md` with row-count reconciliation
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If only chapter summaries without full text supplied, record provenance tag `SUMMARY-ONLY` and verify exact quotes/numbers in full chapter before treating as immutable.
- When two POV characters hold conflicting beliefs, store one row per POV belief tagged by owner rather than merging into one disputed fact.
- If output path not supplied, emit full updated ledger text inside labeled Markdown block `FILE: canon-ledger.md` and mark `INLINE_ONLY_NOT_WRITTEN`.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
