---
name: visual-canon-packet-writer
description: "Compresses a sprawling art-direction bible into a task-scoped visual canon packet that preserves non-negotiable design invariants within a stated token or length budget Use when a studio needs to hand art direction to a new illustrator, vendor, or context-limited agent session without dropping binding palette hexes, proportions, motifs, or taboos Do not use for editing plot structure in fiction prose (route to arts/narrative-structure-editor), generating a full multi-domain research brief, or setting project-wide look from a blank page (route to arts/project-art-director)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "visual-canon,context-packet,art-bible,handoff-compression,invariant-preservation"
  status: "VERIFIED"
---

# Visual Canon Packet Writer

Long art bibles dilute under context limits when teams summarize them loosely. Preserve measurable visual canon and named taboos verbatim first, then cut lore history and repetition to fit the budget. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Source art bible or style guide (Markdown, PDF text, or token export) with section locators
- Target task or shot scope (e.g., Chapter 3 night interiors, boss enemy idle animation)
- Hard context budget (max estimated tokens or max words/characters for the packet)
- Change log of approved canon amendments after the last bible version

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to save the compact canon packet as a self-contained Markdown brief when a path is supplied.
- - `check_ref` to verify every retained hex code, ratio, and prop name against its source section locator.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Define the target task boundary first so irrelevant canon sections (spin-off eras, unused factions, alternate costumes) are excluded from the packet scope.
2. Extract binding visual invariants verbatim: exact palette hex/oklch values with named roles, proportion ratios (for example head-to-height 1:7.5), line weights in px/pt, camera/lens rules, and required motifs.
3. Extract hard taboos (forbidden colors, anachronisms, silhouette breaks, non-canon symbol usage) and attach source section locators to every invariant block.
4. Fold in approved amendment-log overrides and explicitly note where a newer amendment supersedes an older bible value, never blending old and new values.
5. Compress supporting context into one-sentence rationale per invariant; cut historical lore, production anecdotes, duplicate examples, and prose filler before touching numeric canon.
6. Measure packet size against the stated budget (estimated tokens ~= chars/4 or word count); if still over budget, rank invariants by task relevance and move background examples to a labeled optional tier with a pointer to the source bible section.
7. Run a final self-check via `verify_state` that no hex value, ratio, or taboo from the must-keep list was altered, rounded, or dropped silently.

## STOP and escalation
- STOP before dropping or rounding a numeric palette, ratio, or proportion invariant to fit the token budget; move examples to optional tier or escalate budget increase instead.
- STOP if source bible sections contradict each other and no approved amendment resolves them; flag both values [UNRESOLVED] and require art director ruling.
- Never invent new hex codes, proportions, or lore facts to fill gaps in a thin bible.
- ESCALATE to the art director if two binding taboos conflict within the target shot scope (for example silhouette rule vs required prop size).
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Scoped Visual Canon Packet with Must-Keep Invariants (hex codes, ratios, units, and source locators)
- Hard Taboos list with exact forbidden values or motifs
- Amendment overrides note naming superseded values
- Budget report (estimated tokens before and after, optional-tier items deferred, and conflicts [UNRESOLVED])
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If exact token counting is unavailable, estimate tokens as characters/4 and label the figure an estimate with <= margin guidance.
- If the art bible is image-only without text tokens, record observable visual notes as [ASSUMED] and request hex/measurement exports for binding values.
- If budget is smaller than the minimal invariant set for the task, emit the minimal invariant-only packet and flag that background rationale had to be omitted.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
