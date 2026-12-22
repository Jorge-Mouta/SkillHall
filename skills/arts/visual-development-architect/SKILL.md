---
name: visual-development-architect
description: "Plans coherent original fictional-world visual development, including shape grammar, locations, culturally specific details without stereotypes, environment-prop continuity, scale and production studies. Use when a team needs an environment and prop development packet that can survive production handoff. Do not use for whole-project brand direction, character costume patterns, photography planning or palette-only work."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "visual-development,shape-grammar,environment-design,prop-continuity,cultural-review"
  status: "VERIFIED"
---

# Visual Development Architect

Turn a fictional-world premise into a coherent, production-ready visual development packet. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- World premise, story use, intended viewing distance and production format
- Locations, recurring props, cultures and any supplied references or constraints
- Known production limits such as modularity, scale and medium, plus open questions
- Sensitive cultural areas needing review by appropriate advisers

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Extract premise, viewing distance, production format, recurring props, locations and cultural references; mark assumptions.
2. Define shape grammar and material language using silhouettes, edges and motifs tied to the world's function.
3. Map locations and cultures through specific lived details; avoid stereotype shorthand and flag sensitive elements for cultural review.
4. Track environment-prop continuity with identifiers, wear patterns, scale and placement rules.
5. Add scale studies for people, doors, vehicles and stairs, plus production studies such as turnarounds, kits and modular variants.
6. Test silhouette readability at the intended camera distance and revise contrasts.
7. Deliver the packet as environment visual development, separate from whole-project brand direction, with unresolved production constraints noted.

## STOP and escalation

- Stop if asked for whole-project brand direction such as logo, typography, marketing voice or mascot system; narrow to environment and prop visual development and refer the brand owner.
- Stop or mark provisional when cultural context is underspecified; request specialist cultural review instead of substituting generic motifs.
- Stop if scale or production format is unknown; return provisional studies with human-relative scale bars and decision points.

## Output contract

- Shape grammar brief with silhouettes, edges, materials and functional logic.
- Location and culture notes with specific details, stereotype guardrails and review flags.
- Environment-prop continuity register for recurring items and wear or placement rules.
- Scale and production study list with silhouette readability checks and unresolved constraints.

## Degraded-mode fallback

- If cultural references are vague, use invented functional details tied to the world and flag them for review before canon.
- If scale data is missing, provide human-relative scale studies with two size variants.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
