---
name: style-token-contract-writer
description: "Translates visual direction and reference notes into a portable vendor-neutral style token contract with exact numeric tokens, forbidden motifs, and clear review boundaries Use when art direction must drive multiple tools, studios, or model-agnostic generators without locking into one vendor's prompt syntax or vague adjectives Do not use for writing CSS custom-property UI color ramps (route to design/web-color-architect), building a full software module, or judging subjective artwork without reference criteria."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "style-tokens,portable-contract,visual-parameters,vendor-neutral,design-handoff"
  status: "VERIFIED"
---

# Style Token Contract Writer

Replace 'moody cinematic warm vibes' with exact, tool-neutral parameters. Separate deterministic visual tokens from subjective aesthetic goals so every executor knows what can be checked mechanically and what needs human judgment. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Visual direction notes, approved reference descriptions, or existing moodboard specs
- Medium and output surface (print CMYK, sRGB web illustration, 3D render, 2D animation)
- Known constraints (resolution, aspect ratio, color space, line art vs painterly, forbidden elements)
- Reference examples labeled by the art director with what specifically to borrow

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to emit the token contract as clean Markdown or YAML-compatible key-value tables on request.
- - `propose_diff` to rewrite vague adjectives in an existing brief into measurable parameters.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Identify target medium and color space first (for example sRGB hex vs CMYK vs Rec.709) because numeric color and contrast tokens are meaningless without their space.
2. Extract Color & Value tokens: named roles with exact hex codes, value range bounds (for example shadow luminance <= 20%), saturation ceiling per role, and warm/cool accent ratio (for example 80:20 neutral-to-accent).
3. Extract Shape, Line, and Texture tokens: proportion ratios, stroke width bounds in px or pt, corner radius ranges, edge sharpness rule (for example hard silhouette edges 80%, soft interior transitions 20%), and grain/texture frequency in concrete terms.
4. Extract Composition & Camera tokens: horizon placement fraction, focal subject screen-area percentage bounds (for example 15% to 25%), lens/equivalent focal length range (for example 35mm to 50mm full-frame equivalent), and lighting direction angle.
5. Write a Forbidden Motifs and Anti-Patterns list pairing each Do rule with its Avoid failure (for example Do use #D97706 at <=10% area; Avoid flooding background with saturated orange).
6. Split every rule into Deterministic Check (measurable value, regex/schema/color check, dimension bound) versus Human Aesthetic Review (taste, emotional resonance, originality) so verification claims stay honest.
7. Keep contract syntax vendor-neutral: named keys, plain units, and explicit ranges; never embed one model vendor's parameter flags or magic seed syntax.

## STOP and escalation
- STOP before fabricating numeric values for visual attributes the input never specified or implied; tag invented defaults as [ASSUMED] defaults for approval or leave [UNRESOLVED].
- STOP before claiming a subjective aesthetic goal (for example 'melancholic mood') is deterministically verifiable; mark it human-review-only.
- Never copy proprietary seed strings or vendor-specific parameter flags into a portable contract.
- ESCALATE when requested color space and reproduction medium conflict (for example neon RGB hex outside CMYK gamut) and no gamut mapping rule is given.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Style Token Contract tables (Color/Value, Shape/Line, Texture, Composition/Camera) with units, spaces, and bounds
- Do / Avoid anti-pattern pairings
- Deterministic vs Human Review split listing exact check types and unmeasurable qualities
- [ASSUMED] default values list requiring art director confirmation
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If reference files are unavailable and only adjectives are given, provide a labeled starting hypothesis of numeric tokens tagged [ASSUMED] rather than presenting them as measured specs.
- If output color space is unstated, state sRGB as a default assumption and flag CMYK print proofing conversion as pending human prepress review.
- When a numeric range conflicts with a taboo (for example saturation ceiling vs required neon accent), surface the conflict and set status to [UNRESOLVED] pending art director choice.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
