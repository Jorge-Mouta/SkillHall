---
name: palette-separation-auditor
description: "Audits multi-swatch palettes for distinguishability between adjacent or compared swatches under normal vision and common color-vision deficiencies Use when a chart, map, diagram, or game HUD needs 3 to 12 series colors that remain separable under deuteranopia, protanopia, and tritanopia as well as grayscale Do not use for designing expressive painterly palettes from mood words, auditing WCAG text-on-background contrast for UI components, or generating CSS theme token ramps."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "palette-separation,cvd-safety,colorblind-simulation,colormap-sequence,categorical-color"
  status: "VERIFIED"
---

# Palette Separation Auditor

A palette can look harmonious on the artist's monitor yet collapse into three identical brown-green blobs for color-blind viewers. Measure pairwise separation and lightness monotonicity, and pair color with shape or label redundancy. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Palette swatches with exact hex values and semantic role of each swatch (series A/B, category label, sequential step)
- Swatch usage mode: categorical (unordered groups), sequential (ordered magnitude), or diverging
- Required minimum series count and background surface hex (light or dark)
- Any brand-mandated anchor colors that cannot be changed

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `check_ref` to compare lightness order across sequential steps and pairwise lightness deltas between competing categories.
- - `propose_diff` to emit replacement swatch hex values or redundant encoding rules (line dash, marker shape, direct label).
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Classify usage mode before judging colors: categorical palettes must maximize pairwise separation without implying rank; sequential palettes require monotonic lightness from low to high value; diverging palettes require two distinct hue directions meeting at a shared light/neutral midpoint.
2. Compute relative luminance Y for each hex (sRGB linearized: L = 0.2126R + 0.7152G + 0.0722B with gamma decoding) and pairwise lightness separation; flag categorical pairs with tiny lightness difference and confusable hue as LOW_SEPARATION.
3. Simulate conceptually and structurally against deuteranopia/protanopia (red-green confusion axis: pairs separated only by red vs green or red vs brown with similar luminance, such as #D55E00 vs #009E73 when both mid-dark) and tritanopia (blue-yellow axis: blue vs teal or purple vs pink with close lightness) — tag risky pairs CVD_COLLISION_RISK.
4. Check grayscale collapse: any two categories that also fall close in luminance lose color-only coding in print or monochrome export; require redundant encoding (different line dash pattern, marker shape, hatch texture, or direct end-of-line label) whenever a pair cannot be made both color- and grayscale-separable.
5. Verify sequential steps have strictly monotonic lightness steps (no flat plateau where two middle steps share near-identical luminance like L* jumps < 5) and no lightness reversal.
6. Respect brand-locked swatches: mark locked hexes immutable and adjust only unlocked swatches via `propose_diff`, never silently altering a locked brand hex.
7. Deliver revised swatch list with hex values, locked/unlocked notes, pairwise risk table, and mandatory non-color redundant encoding rules per series.

## STOP and escalation
- STOP before changing brand-locked hex values without explicit permission; emit alternates for unlocked neighbors instead.
- STOP if asked to certify exact WCAG contrast ratios or full WCAG compliance for UI text; delegate UI contrast audits to design/wcag-a11y-auditor.
- Do not claim mathematical color-difference or simulation values were measured by a color-science library if you only computed sRGB luminance — state exact calculation method used and label CVD simulation qualitative/heuristic.
- ESCALATE when user requires more series colors than a single palette can separate (e.g., >8 uncoded categories) and no faceting or grouping option is acceptable.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Usage-mode assessment (categorical / sequential / diverging) and series count
- Pairwise collision risk table (hex pair, shared confusion axis, CVD_COLLISION_RISK or LOW_SEPARATION tag)
- Revised hex palette via `propose_diff` respecting locked swatches
- Redundant non-color encoding table (dash, marker, hatch, label) per series and monotonic lightness report for sequences
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If exact CVD simulation matrices cannot be run locally, compute sRGB relative luminance numerically in analysis and evaluate red-green/blue-yellow confusability heuristically labeled [HEURISTIC-CVD].
- When more than 10 categories must coexist on one plot, recommend faceting into small multiples or grouping rare series into Other as primary fix rather than 14 tiny hue shifts.
- If background surface hex is missing, assume neutral #FFFFFF and flag surface contrast check on dark mode as [UNRESOLVED].
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
