---
name: synthesis-matrix-builder
description: "Builds a thematic evidence synthesis matrix from supplied studies or source extracts, grouping findings by population, method, and direction while keeping claims anchored to exact locators Use when you have 5 to 40 papers, reports, or source excerpts and need a structured comparison matrix and evidence-weighted synthesis skeleton before writing a report section Do not use for auditing PRISMA screening flow ledgers (route to research/review-screening-auditor), running a new deep web research study from scratch (route to research/deep-research-protocol), or verifying manuscript footnote scope after writing (route to research/citation-scope-verifier)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "evidence-matrix,literature-synthesis,study-comparison,claim-grounding,structured-synthesis"
  status: "VERIFIED"
---

# Synthesis Matrix Builder

A synthesis matrix turns a pile of papers into an inspectable map: what each study measured, in whom, how strongly, and where results agree or conflict — without inventing a smooth story. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Supplied study texts, abstracts, or structured notes with unique source IDs or DOIs/URLs and publication dates
- Review or synthesis question defining relevant population/intervention/exposure/outcome scope
- Grouping dimensions requested (theme, method, population, outcome, geography) or default dimensions
- Target deliverable format (matrix table + synthesis skeleton bullets, word/row budget)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to save the evidence matrix and synthesis outline as a Markdown artifact when path given.
- - `search_corpus` to locate exact sample sizes, effect values, confidence intervals, and limitations in each supplied source.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Build a Source Registry assigning clean Matrix IDs (`M01`, `M02`...) mapping to original citation ID/DOI/title + supplied locator (page/section) and publication year — verify no duplicate papers appear twice under different titles (flag suspected preprint/journal duplicates as `POSSIBLE_DUPLICATE` rather than counting as two studies).
2. Extract one structured row per independent study: Study ID, Population & context (with `n` sample size), Method/design class (RCT, cohort, cross-sectional, qualitative interview, benchmark simulation, theoretical review), Exposure/Intervention & Comparator, Outcome metric & exact reported value (`effect`, CI if supplied, exact unit), Direction of finding (`POSITIVE` / `NULL_OR_NO_DIFFERENCE` / `NEGATIVE` relative to study hypothesis — define direction convention in legend so mixed directions are interpretable), Key limitation stated by authors.
3. Handle incomplete abstracts honestly: if abstract omits CI or exact `n` or only gives `p<0.05`, record what is present verbatim and mark missing fields `[NOT-REPORTED]` — never fill in plausible effect sizes.
4. Group rows into thematic or method clusters requested by synthesis question; for each cluster count independent studies by finding direction (e.g., `4 POSITIVE, 1 NULL_OR_NO_DIFFERENCE, 0 NEGATIVE` — weight by direction and method rigor, noting when two papers share one dataset via author/ sample overlap flag `SHARED_DATASET_OVERLAP` to avoid pseudo-replication).
5. Identify divergence clusters where outcomes conflict within similar populations (mark cluster `CONTESTED` and name exact likely explanation from rows: different follow-up window, different dose/metric definition, or small n with wide CI) rather than blending numbers into an unverified pooled average.
6. Write Synthesis Skeleton paragraphs/bullets strictly citing Matrix IDs for every claim (for example `[M01, M03, M07]` for convergent cluster, `[M04 vs M09]` for contested pair) and label any interpretive bridge between clusters as `AUTHOR SYNTHESIS INFERENCE` — not a finding directly tested in one study.
7. Run `verify_state` check that every Matrix ID cited in synthesis skeleton exists in Source Registry and every numeric value in matrix row matches supplied text verbatim.

## STOP and escalation
- STOP before performing quantitative meta-analysis pooling effect sizes unless explicit effect sizes, variances/SEs, and methodological homogeneity are supplied — qualitative/structured matrix synthesis only (mark pooled estimates out of scope).
- Never fabricate sample sizes, effect estimates, DOIs, or page numbers — use `[NOT-REPORTED]` when absent from supplied text.
- Do not treat multiple subgroup analyses from the SAME cohort paper as multiple independent studies — consolidate or flag shared dataset overlap.
- ESCALATE to subject-matter expert when study populations/interventions differ so fundamentally that grouping them in one thematic cluster risks misleading clinical or policy conclusions.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Source Registry (Matrix ID, supplied citation/URL, year, deduplication note, `[NOT-REPORTED]` field notes)
- Evidence Synthesis Matrix with all required columns (Population & n, Method, Intervention/Comparator, Outcome & exact values, Direction tag, Limitation, Source locator)
- Cluster Summary counts by finding direction plus `CONTESTED` or `SHARED_DATASET_OVERLAP` flags
- Grounded Synthesis Skeleton citing Matrix IDs on every bullet and explicitly labeling `AUTHOR SYNTHESIS INFERENCE` bridges
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If only unstructured notes exist without full text, extract from notes with citation locator `supplied note <id>` and mark unverified source details `[UNVERIFIED-SOURCE]`.
- For >40 studies beyond single-context capacity, process one thematic cluster per pass into a saved matrix file and merge counts from saved files on disk (re-anchor before merging).
- When direction labels are ambiguous because study had multiple outcomes with opposing signs, split into one row per predeclared primary outcome or label row `MIXED_OUTCOME_DIRECTIONS` with per-outcome values.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
