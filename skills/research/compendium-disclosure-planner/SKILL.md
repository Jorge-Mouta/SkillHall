---
name: compendium-disclosure-planner
description: "Restructures oversized multi-topic research compendia into a compact decision brief plus one-level appendix files with explicit load triggers and source-preserving locators Use when a research effort has produced hundreds of pages or tens of thousands of tokens of notes and synthesis that cannot be loaded together without context dilution Do not use for conducting new research on a fresh topic (route to research/deep-research-protocol), linting heading typography on a normal-length essay, or writing code modules."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "progressive-disclosure,compendium-structure,context-efficiency,evidence-ledger,research-navigation"
  status: "VERIFIED"
---

# Compendium Disclosure Planner

Borrow Gate 3 progressive disclosure for research: a lean core brief that answers the decision, plus self-contained evidence slices loaded only when a specific sub-question demands them. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Oversized research compendium text or folder of notes with section headings and citation lists
- Target decision questions and audience roles (executive, engineer, analyst) that will consume compendium
- Token/word budget for the Core Brief and per-appendix maximum size
- Output directory path (or inline plan only if no path supplied)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to write the Core Brief, Appendix Markdown files, and `MANIFEST.md` index when output path supplied.
- - `check_ref` to verify every source citation ID in the Core Brief resolves to full bibliographic entry in Source Register appendix and every cross-reference link target file exists.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Map topic clusters & decision relevance first: inventory all sections/notes and cluster by the 3–7 orthogonal sub-questions or decision dimensions they answer (never organize purely by chronological collection order — group by question so reader finds all evidence on question Q2 in one slice!).
2. Design Two-Tier Information Architecture: **Core Brief** (hard budget — aim <= 2,000 tokens / ~1,400 words default unless user overrides) containing ONLY executive answer summary per question, key quantitative findings with `[S#]` citation IDs, open disagreements `[CONTESTED]`, and an Appendix Router table mapping each sub-question to exact appendix filename; **Appendices** kept **one level deep** (all appendix `.md` files sit directly inside one declared appendices folder — NO nested subdirectories deeper than one level, per progressive-disclosure depth rule!) with one file per sub-question (`q1-standards.md`, `q2-benchmarks.md`, etc. — descriptive kebab-case filenames not vague `notes.md`!).
3. Assign Load Triggers to each appendix in router table with concrete conditions ('Load `appendices/q3-latency.md` ONLY when comparing latency budgets or interpreting percentile table' — prevents loading all appendices by default!). Prepend a **Table of Contents** to every appendix file that will exceed 100 lines (mandatory TOC for appendix files over 100 lines!).
4. Preserve Evidence & Source Integrity on split: create ONE canonical Source Register appendix (`appendices/source-register.md`) holding full bibliographic entries (`[S1]` Title, URL/DOI, Tier 1/2, version/date) so citation IDs are never duplicated inconsistently across files — every `[S#]` cited anywhere in Core Brief or cluster appendices resolves uniquely in Source Register (via `check_ref`).
5. Separate Raw Evidence from Synthesis Inference inside each appendix: keep quoted numbers/specs in clearly marked Finding blocks with source locators, keep cross-source interpretation in `Synthesis Note` labeled `SYNTHESIS-INFERENCE`, and preserve `[UNVERIFIED]` / `[CONTESTED]` tags from raw compendium — **never silently resolve a contradiction while compacting** (if raw compendium said X and Y conflict, both survive in relevant appendix and Core Brief carries `CONTESTED` flag!).
6. Write Manifest & Budget Ledger (`MANIFEST.md`): list every output file, line count, estimated tokens (`chars/4`), load trigger, and which original compendium sections were folded into it — ensure **every original section is accounted for** either in Core Brief or a named appendix or explicitly listed in `Omitted Non-Decision Material` with reason (pure duplicate boilerplate only — never silently drop unique evidence without logging omission!).
7. Run `verify_state` structural checks: Core Brief within token budget, each appendix file within per-file budget, all filenames one-level deep, TOCs present on >100-line files, zero broken `[S#]` citations and zero broken relative links to appendix files.

## STOP and escalation
- STOP before dropping unique numeric findings or conflicting evidence during compaction — move them to an appendix rather than deleting; log any pure-duplicate omission explicitly.
- Never create nested subdirectories deeper than 1 level under appendices folder or use vague filenames like `notes.md` / `misc.md` / `temp.md`.
- Do not write merged files overwriting original compendium source file — write to new declared output directory or inline proposal so original stays intact.
- ESCALATE to user if stated Core Brief budget is smaller than number of must-answer questions (e.g., 12 decision questions inside 200-token budget — impossible without dropping answers).
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- `MANIFEST.md` router (files, token estimates, load triggers, original-section mapping, Omitted Non-Decision Material log)
- `core-brief.md` (within stated Core token budget: answers per decision question with `[S#]` citations, `[CONTESTED]` flags, and Appendix Load Trigger table)
- One-level Appendix files (`appendices/<topic>.md` — no nested subfolders; TOC at top if >100 lines; each with source locators and `SYNTHESIS-INFERENCE` labels)
- `appendices/source-register.md` canonical `[S#]` citation registry verified via `check_ref`
- Structural Verification Report (Core tokens vs budget, max appendix tokens vs budget, depth check, broken refs = 0)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If no output path supplied by user, emit complete file-by-file content blocks in response separated by `FILE: <relative-path>` headers instead of writing files to disk.
- When compendium exceeds single-context window, index section headings and citation IDs into a running disk ledger first and process one question cluster per pass (re-anchor on `MANIFEST.md` between passes).
- If appendices would exceed 100 lines frequently, split along natural sub-question boundaries (still one level deep!) rather than shrinking font or removing TOC.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
