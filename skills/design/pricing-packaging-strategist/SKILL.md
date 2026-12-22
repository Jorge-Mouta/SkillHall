---
name: pricing-packaging-strategist
description: "Compare and design transparent SaaS or product plans, entitlements, upgrade boundaries, value and cost scenarios, and pricing experiments from supplied constraints. Use when you need to evaluate packaging, feature gating, or a pricing test with explicit assumptions and guardrails. Do not use for investment, tax, accounting, or legal advice, and do not use for open-source support or game-specific monetization."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "pricing,packaging,saas-plans,feature-gating,pricing-experiments"
  status: "VERIFIED"
---

# Pricing Packaging Strategist

Design transparent plan entitlements and upgrade boundaries with scenario math, guardrails, and explicit evidence gaps. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Current plans, prices, and entitlements
- Cost-to-serve or usage data, if supplied
- Target segment value drivers and buyer constraints
- Experiment constraints, billing rules, and review requirements

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Build a plan matrix with price, entitlement, target user, and cost driver; flag missing cost or usage data.
2. Choose a value metric that matches perceived value and cost exposure, then test it for gaming or double-charging.
3. Map entitlements to customer jobs and set upgrade boundaries where value or cost changes materially.
4. Write two or three scenarios covering a light user, heavy user, and upgrade trigger, showing assumptions and arithmetic.
5. Check margin, fairness, and transparency; reject hidden fees, false scarcity, and confusing auto-renewal defaults.
6. Design a pricing experiment with hypothesis, arms, primary metric, guardrails, and decision threshold.
7. Route tax, contract, and regulated pricing questions to finance or legal review and do not present the result as professional advice.

## STOP and escalation

- Stop when plans, boundaries, scenarios, and an experiment or no-test recommendation are explicit.
- If cost data is missing, deliver provisional ranges and a sensitivity analysis rather than a firm price.
- Defer to finance or legal review for tax, contract, or regulated issues.

## Output contract

- Plan and entitlement matrix with upgrade boundaries
- Scenario calculations with stated assumptions
- Pricing experiment design with guardrails and decision rules

## Degraded-mode fallback

- Deliver a packaging matrix with open questions and a data request for cost and usage inputs.
- Use qualitative price-sensitivity conversations and clearly label willingness-to-pay estimates as hypotheses.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
