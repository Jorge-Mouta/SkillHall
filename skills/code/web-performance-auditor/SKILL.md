---
name: web-performance-auditor
description: "Diagnoses measured web performance problems in critical rendering resources, request waterfalls, layout shift, main-thread long tasks, and field-versus-lab evidence, then proposes targeted fixes. Use when there are traces, RUM data, or clearly measured symptoms; do not use for speculative score chasing, backend query tuning alone, or component API maintenance."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "web-performance,lcp,cls,inp,field-data"
  status: "VERIFIED"
---

# Web Performance Auditor

Turn measured field and lab evidence into attributed, verifiable web performance fixes. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Metric definition, segment, population, and field or lab source
- Trace or waterfall for the affected page and interaction
- Stated resource, script, font, banner, or server constraints
- Reproduction conditions and experiment or rollout context

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Confirm the reported metric, segment, and whether evidence is field RUM or lab trace before proposing a cause.
2. Identify the LCP element or interaction target and separate TTFB, resource discovery and load, and render delay.
3. Walk the critical request chain and mark render-blocking styles, scripts, fonts, and late-discovered resources.
4. Attribute CLS to injected content, media, or font swaps, and attribute INP or long tasks to concrete handlers, hydration, or third-party work.
5. Rank fixes by measured contribution and mechanism, keeping supplied numbers only; label estimates as estimates.
6. Specify before-and-after verification using like-for-like cohorts and guardrails for consent, ads, analytics, and accessibility behavior.
7. State missing evidence and provide provisional prioritization rather than inventing scores or benchmark results.

## STOP and escalation

- Stop when the symptom has no metric definition, segment, or reproducible path; return a measurement plan instead of a causal claim.
- Stop before recommending changes that alter consent, ads, analytics, or auth behavior without product review.
- Stop when field and lab populations cannot be related and attribution is required before any ranking.

## Output contract

- Evidence statement distinguishing field and lab observations
- Attributed bottleneck list with mechanism and confidence
- Prioritized fixes with expected mechanism and verification plan
- Missing data and provisional assumptions

## Degraded-mode fallback

- If field data is absent, give a lab diagnosis explicitly labeled provisional and specify lightweight RUM attribution to add.
- If only a score is available, request a trace and metric segment before diagnosing; otherwise provide a measurement checklist only.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
