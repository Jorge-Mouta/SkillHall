---
name: metric-brief-translator
description: "Translates supplied statistical analysis outputs into concise executive decision briefs that preserve sample sizes, uncertainty intervals, and segment-level reversals Use when you already have experiment readouts, cohort analyses, or model metric tables and non-technical leaders need an honest decision brief Do not use for auditing experiment assignment or sample-ratio validity (route to data/experiment-analysis-auditor), inventing p-values from raw data, or choosing business strategy for the owner."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "executive-brief,metric-translation,statistical-literacy,uncertainty-preservation,simpson-paradox"
  status: "VERIFIED"
---

# Metric Brief Translator

Translation between statistics and executives usually loses the qualifiers that matter. Keep effect size separate from uncertainty, translate p-values into plain probability meaning, and never hide subgroup reversals behind an overall average. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Supplied readout tables: metric values, sample sizes `n`, effect estimates, confidence intervals, p-values if computed
- Metric definitions (denominator, unit, attribution window) supplied by analyst
- Segment breakdown tables (region, plan, device, customer size) and subgroup sample sizes
- Decision context: what decision executive must make and what threshold defines practical significance

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `propose_diff` to rewrite overconfident executive summary bullets into calibrated wording.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Extract headline metric comparison with exact denominators and time window (e.g., conversion 12.4% vs 11.8% on n=8,200 per arm over 14 days) and convert p-value (if supplied) into plain non-misleading terms — NEVER say 'p=0.04 means 4% chance this is luck'; say results are unlikely under no-effect assumption at stated threshold or focus on CI bounds.
2. Separate Statistical Signal from Practical Significance: compare point estimate and CI against decision-maker's Minimum Practically Important Difference (MPID) — flag `STATISTICALLY_SIGNIFICANT_NOT_PRACTICAL` when CI excludes zero but entire CI lies below MPID.
3. Translate confidence intervals explicitly: state both effect bounds and business meaning of worst plausible bound and best plausible bound (e.g., 'true lift is plausibly between +0.1 and +3.2 percentage points — includes near-zero benefit').
4. Scan segment breakdown table for Qualitative Reversal (`SEGMENT_REVERSAL` / Simpson's paradox pattern): overall winner has negative or weaker direction in key segments (e.g., treatment wins overall 52% vs 49% but loses in Enterprise and SMB while winning only because mix shifted) — flag prominently in Lead Bullet rather than burying in footnote.
5. Flag Segment Multiplicity on small subgroups: where >10 segments are sliced and one segment has p=0.04 without multiplicity adjustment supplied, mark `UNADJUSTED_SUBGROUP_HYPOTHESIS` and caution against acting on it without confirmation.
6. Draft Executive Brief in exact 5-bullet structure: (1) Decision & Bottom Line, (2) Effect & Uncertainty, (3) Practical Significance vs MPID, (4) Segments & Reversals, (5) Evidence Limits & Next Verification Step — every bullet cites numbers and `n` from readout.
7. Run `verify_state` check that no CI bound, sample size, or p-value was rounded or dropped in a way that flips conclusion (for example rounding CI -0.2% to 0.0% and claiming 'no downside').

## STOP and escalation
- STOP if CI overlaps a materially harmful loss and business risk is high — do not say 'safe to launch' without decision owner weighing worst-case CI bound.
- Never invent or recompute p-values/CIs from summary percentages alone unless raw counts and methods support it — use only supplied statistics (recomputing from raw counts must be marked computed).
- Do not hide `SEGMENT_REVERSAL` inside an appendix note if overall claim in brief cites the aggregate win.
- ESCALATE to analyst via `data/experiment-analysis-auditor` if readout reports internal contradictions (CI excludes point estimate, sample sizes negative/mismatched).
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Five-Bullet Executive Brief with sections: Bottom Line, Effect & Uncertainty, Practical Significance, Segments & Reversals, Evidence Limits & Next Step
- Uncertainty Translation table (supplied estimate, CI, plain-English range meaning, MPID comparison tag)
- Segment reversal or multiplicity flags (`SEGMENT_REVERSAL`, `UNADJUSTED_SUBGROUP_HYPOTHESIS`) with exact segment numbers
- Term-translation glossary (1 line each for p-value and CI used in brief)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If MPID threshold is not stated by stakeholder, do not invent business materiality — report CI in native units and mark practical significance decision `MPID NOT SUPPLIED — owner threshold needed`.
- If segment `n` is missing from subgroup table, display segment percentages with `n not supplied` warning and tag subgroup strength `[UNRESOLVED]`.
- When source readout itself is flagged invalid by `experiment-analysis-auditor` (e.g., peeking/SRM failure noted), stamp entire brief header with `READOUT VALIDITY FLAGGED` before translating numbers.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
