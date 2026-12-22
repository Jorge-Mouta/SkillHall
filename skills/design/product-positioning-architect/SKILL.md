---
name: product-positioning-architect
description: "Define a product's target audience, core problem, category, differentiators, alternatives, and verifiable positioning against evidence. Use when you have a product concept or positioning draft and need to sharpen what it is, who it is for, and why it wins. Do not use for visual identity, logos, brand colors, taglines, campaign execution, or launch management."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "product-positioning,category-design,competitive-alternatives,messaging,value-proposition"
  status: "VERIFIED"
---

# Product Positioning Architect

Create a concise, evidence-checkable positioning statement with audience, problem, category, alternatives, and non-fit boundaries. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Verified product capabilities and current positioning draft
- Target audience evidence or explicit assumptions
- Known alternatives, including status quo and manual workarounds
- Constraints and known evidence gaps

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory product capabilities and mark each as verified, claimed, or unsupported; remove unsupported proof from the draft.
2. Choose one primary audience and urgent job, separating buyer from user only when it changes the pitch.
3. Name a category that clarifies the job and check whether the real alternative is a spreadsheet, email, or incumbent.
4. Select one to three differentiators tied to the problem and require a concrete proof for each.
5. Write the positioning statement, then add a 'not for' boundary and secondary comparisons.
6. Test the statement against existing evidence by listing confirmations, contradictions, and missing proof.
7. Produce validation questions or a falsification test instead of repeating adjective-heavy claims.

## STOP and escalation

- Stop when the statement names audience, problem, category, alternatives, and at least one proof-backed differentiator.
- If audience or problem evidence is missing, deliver hypothesis positioning with clearly marked unknowns.
- Stop and redirect when the request is visual branding or launch execution.

## Output contract

- Positioning statement with audience, problem, and category
- Differentiators with proof requirements and status
- Alternatives, non-fit boundary, and validation questions

## Degraded-mode fallback

- Deliver a positioning canvas with explicit hypotheses and a short evidence-collection plan.
- Use provisional category language and list alternatives to validate in customer interviews.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
