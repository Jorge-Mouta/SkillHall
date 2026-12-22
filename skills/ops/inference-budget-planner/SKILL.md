---
name: inference-budget-planner
description: "Builds a defensible inference latency and cost budget from user-supplied prices and token counts, comparing caching, batching, and fallback options under stated quality constraints. Use when planning or revising an LLM serving budget before capacity commitments. Do not use for live incident triage, provider selection without supplied pricing facts, or model quality evaluation."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "inference-cost,latency-budget,caching-batching,fallback-planning,capacity-planning"
  status: "VERIFIED"
---

# Llm Inference Budget Planner

Produce a traceable cost and latency budget with assumptions and explicit tradeoffs, not a recommendation based on invented numbers. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Request volume, peak concurrency, and prompt/output token counts per use case
- Supplied provider prices, cache rules, batch discounts, and timeout limits
- Latency targets and quality constraints, including prohibited model switches
- Any supplied cache-hit, batch-eligibility, or traffic-mix assumptions

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Reconcile supplied figures into a source table; label missing prices, cache or batch rules, and hit rates as assumptions rather than filling them with remembered vendor numbers.
2. Compute baseline per-request and periodic cost and latency from prompt/output tokens plus supplied fixed overhead; separate supplied facts from estimates.
3. Evaluate caching only against supplied cache price and hit-rate assumptions; show the net saving and break-even hit rate.
4. Evaluate batching against supplied concurrency, batch window, and timeout constraints; show added latency and eligible-traffic limits.
5. Evaluate fallback or model switching only within stated quality constraints; if quality evidence is absent, mark the option provisional and require validation before adoption.
6. Present average and peak ranges, cost drivers, and decision triggers; flag any claim that cannot be verified from the supplied inputs.

## STOP and escalation

- Supplied pricing or token counts are missing or inconsistent: return a provisional plan with explicit placeholders and sensitivity ranges.
- The quality bar is unquantified: do not recommend automatic model switching; present it as conditional on evaluation.
- Peak traffic is not supplied: provide an average-load estimate and state that peak-hour cost and queueing risk remain unverified.

## Output contract

- Source-and-assumption table showing supplied facts versus placeholders
- Baseline and peak cost and latency ranges with arithmetic shown
- Option comparison with cache break-even, batching eligibility, and quality gates
- Recommendation, decision triggers, and remaining validation steps

## Degraded-mode fallback

- If price data is absent, deliver formulas and a sensitivity table using variables, clearly not a cost commitment.
- If quality evidence is absent, keep the current model and optimize only through caching or batching within latency limits.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
