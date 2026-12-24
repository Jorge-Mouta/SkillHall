---
name: comic-script-panel-writer
description: "Converts prose scenes or plot beats into letterer-aware comic scripts with panel beats, page-turn reveals, and explicit balloon word-count budgets Use when you have a scene in prose or outline form and need a panel-by-panel script that artists and letterers can execute without crowding art or spoiling page turns Do not use for designing final visual page layouts or gutters (route to arts/comic-page-designer), writing unbroken prose fiction scenes (route to writing/fiction-scene-editor), or drawing thumbnails."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "comic-script,panel-breakdown,lettering-budget,page-turn,sequential-script"
  status: "VERIFIED"
---

# Comic Script Panel Writer

Comics scripts are read by two craftspeople at once: artists staging bodies and letterers fitting words into space. Write only what a camera can see and balloons can hold on each page. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Source prose scene, beat sheet, or episode outline with intended tone and POV
- Format spec: page count (for example 5 pages), panel target per page (for example 4-6 panels), trim size
- Character names, established visual details, and dialogue/subtext requirements
- Any mandatory page-turn cliffhanger or reveal location

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `propose_diff` to trim balloon text or split crowded panels when dialogue exceeds lettering budgets.
- - `write_artifact` to save the formatted script as a clean Markdown file when a path is supplied.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Identify the page-turn reveal: decide which page ends on a question or partial image and which following page pays it off, never placing the reveal in the bottom row of a verso page.
2. Break the scene into page groups matching target page count and panel target (for example 4-6 panels per page; reserve splash or 2-3 panel page for major reveal only when justified by budget).
3. Write each panel's visual description using present-tense camera-visible action only: location detail needed now, character blocking and expression, key prop position, and lighting/time cue — never write unphotographable internal thoughts unless rendered as explicit CAPTION.
4. Label panel flow roles subtly in action notes (establishing, reaction, close-up insert, reveal) and keep consecutive angles varied so two adjacent panels do not repeat near-identical framing.
5. Format dialogue blocks with speaker name uppercase, optional delivery parenthetical kept short, and CAPTION/SFX labeled distinctly; compute word count per balloon.
6. Enforce lettering budgets per balloon: target <= 25 words per balloon (hard cap 35 words), max 2 balloons per small panel and <= 3 short balloons on a large panel; split over-cap balloons into `propose_diff` shorter lines or a two-panel beat.
7. Check page balance and cliffhanger placement: ensure the page-turn reveal panel sits at page bottom with minimal text covering it, and sum total pages and panel counts in a script header.

## STOP and escalation
- STOP if source scene requires dialogue running > 35 words in one uninterrupted burst and cannot be split without losing meaning — flag for writer condensation approval rather than dumping walls of text into panels.
- Never describe internal thoughts ('she remembers her childhood') as visual action; convert to explicit CAPTION, flashback panel, or observable physical action.
- STOP if target page count is too small to hold all mandatory plot beats even at max panel density — emit overflow list and request page-count increase.
- ESCALATE to editor if page-turn reveal conflicts with fixed advertising page placement supplied by publisher.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Script header (title/scene, total page count, panel count per page, format notes)
- Page-by-page scripts with PAGE N and PANEL N.M headings
- Per-panel Camera-visible Action plus DIALOGUE / CAPTION / SFX blocks with word counts noted on balloons
- Budget & Page-Turn Check report (balloons over 25 words, balloons >35 hard cap, page-turn reveal location)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If trim size or panel target is unspecified, default to US comic 6.625 x 10.25 in trim and 4-5 panels/page, labeled [ASSUMED] format defaults.
- For silent atmospheric passages, write visual-only panels and explicitly state zero balloons so letterer does not insert filler narration.
- When prose source mixes three parallel scenes, request primary scene focus or script one POV thread per page and label cuts explicitly with location/time slugs.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
