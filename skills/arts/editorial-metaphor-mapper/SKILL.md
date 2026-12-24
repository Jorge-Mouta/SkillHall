---
name: editorial-metaphor-mapper
description: "Maps abstract editorial or policy claims into concrete, non-cliché visual metaphor briefs with explicit property mappings and breakdown boundaries Use when you have an abstract article thesis (economics, policy, science, technology) and need original cover or feature art concepts that illuminate the argument without distorting it Do not use for finalizing a detailed shot or illustration execution brief with full render specs (route to arts/illustration-brief-director), generating pure decorative patterns, or writing the article's body prose."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "visual-metaphor,editorial-illustration,concept-mapping,anti-cliche,misleading-metaphor"
  status: "VERIFIED"
---

# Editorial Metaphor Mapper

A good editorial metaphor carries the argument's mechanism, not just its mood. Map specific parts of the claim to specific visual elements — and always state where the metaphor stops being true. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Article thesis paragraph or abstract policy argument with 2-4 core causal claims
- Key nuance or tradeoff the writer insists must not be lost
- Target placement (cover, opener spread, inline spot) and trim/aspect ratio
- Visual clichés already rejected by editor (e.g., puzzle pieces, lightbulbs, tightrope walkers)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `propose_diff` to refine metaphor object mappings when a proposed image implies an argument the text rejects.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Distill the thesis into its causal mechanism sentence (who does what to whom, and what tension or feedback loop follows) — reject metaphors that illustrate only a topic noun (e.g., drawing a generic chip for 'semiconductor export policy').
2. List 3 banned visual clichés from editor input plus default stock tropes (lightbulbs for ideas, puzzle pieces for solutions, handshakes for deals, tightropes for risk) and forbid them in output concepts.
3. Generate 3 to 4 orthogonal metaphor directions using different physical mechanisms (container/pressure, erosion/flow, optical refraction, mechanical gearing, biological graft) — ensure concepts do not all reuse the same visual metaphor family.
4. For each concept, build an explicit Mapping Table: Claim element -> Visual element, Process/tension -> Action or physical state in image, and missing element the image leaves out.
5. Run the Misleading Implication Test on each concept: state the strongest way a viewer could misread the image as arguing the opposite or an unintended policy position (for example showing a broken bridge implies trade should be severed when thesis is trade interdependence risk).
6. Add Breakdown Boundary line for each concept stating exactly where the metaphor fails if pushed further (for example gravity always pulls equally, but market rebounds are policy-dependent).
7. Recommend one primary concept with reasoning tied to thesis mechanism fidelity and visual clarity at thumbnail cover size, and flag which concept needs fact-check with writer.

## STOP and escalation
- STOP if thesis text is too vague to state a causal mechanism — ask for or extract the claim and mark mapping assumptions [ASSUMED] rather than drawing a topic noun.
- Never choose a metaphor whose unintended political or causal implication contradicts the article's stated conclusion without flagging it explicitly.
- Do not use rejected editor clichés even as 'reimagined' versions without explicit editor permission.
- ESCALATE to writer/editor when a strong visual concept requires taking a stronger stance than the article text supports.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Causal mechanism summary sentence and banned-cliché list
- 3 to 4 distinct metaphor concepts, each with a Claim-to-Visual Mapping Table
- Misleading Implication and Breakdown Boundary note per concept
- Primary recommendation with rationale and writer fact-check questions
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If placement dimensions are unstated, assume vertical cover 4:5 ratio and note responsive crop considerations as [ASSUMED].
- When a concept needs a specific cultural reference that may not translate globally, add localization sensitivity note and alternative local object.
- If all initial concepts converge on one metaphor family, discard two and re-generate from a different physical domain (fluid, optics, mechanics, ecology).
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
