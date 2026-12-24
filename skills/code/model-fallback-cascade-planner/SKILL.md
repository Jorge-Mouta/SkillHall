---
name: model-fallback-cascade-planner
description: "Designs and audits multi-model fallback cascades so failures and invalid structured outputs escalate predictably without infinite retries or runaway token spend Use when designing or reviewing a chain of primary, fallback, and escalation models for an agent or service and needing explicit trigger conditions, validation gates, retry budgets, and cost ceilings per cascade step Do not use for building static token and latency cost budgets from supplied prices (route to ops/inference-budget-planner), designing the request and response contract for one model endpoint (route to code/model-serving-interface-designer), auditing tool parameter schemas (route to code/agent-tool-schema-auditor), or designing evaluation datasets (route to data/evaluation-dataset-designer)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "model-fallback,cascade-budget,validation-gates,retry-caps,degradation"
  status: "VERIFIED"
---

# Model Fallback Cascade Planner

A cascade is a state machine with a budget: each step needs an explicit trigger, a validation gate before escalating, a hard retry cap, and a total cost ceiling so fallback never becomes an unbounded spend loop. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Candidate models per tier with owner-supplied prices, latency, and context limits
- Task quality requirements, output schema or acceptance checks, and observed failure modes
- Per-request budget ceiling and provider rate-limit or error policies

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `simulate_cascade` to walk a failure scenario through cascade steps and count attempts and estimated spend.
- - `define_gates` to specify validation gates and escalation triggers between steps.
- - `budget_ceiling` to compute worst-case attempts and cost across cascade depth.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Define the Task Contract and Error Classes: state task type, output schema or acceptance checks, and quality floor; classify errors as retryable (timeout, transient rate limit), escalation-worthy (schema violation after retries, refusal, low confidence), or terminal (invalid request, policy refusal).
2. Design Cascade Steps: order models from cheapest or fastest to strongest with one primary and a bounded fallback set; record each step model tier, timeout, max attempts, validation gate, and escalation trigger; prevent routing back to an earlier step (`LOOP_RISK`).
3. Place Validation Gates: require deterministic schema or format validation before accepting output or escalating; define whether a failed gate retries the same model, escalates to a stronger model, or ends terminally; flag `UNVALIDATED_ESCALATION` when raw output is escalated without validation.
4. Cap Retries and Cascade Depth: set explicit max attempts per model, total cascade attempts, and a circuit breaker for repeated provider errors such as rate limits or 5xx responses; flag `UNBOUNDED_RETRY` or `UNBOUNDED_CASCADE`.
5. Enforce Budget Ceilings: compute worst-case token and cost spend across all attempts including prompt overhead from resent failed attempts, and set a per-request ceiling with early stop; flag `COST_BLOWUP` when worst case exceeds ceiling and `PROMPT_AMPLIFICATION` when retries resend growing transcripts.
6. Define Predictable Degradation: specify terminal behavior when all steps fail such as a typed error to the caller, partial result with explicit status, or queued retry; never present unvalidated fallback output as primary-quality success (`SILENT_DEGRADE`).
7. Emit the Cascade Spec and Simulation Receipt: table of steps with trigger, gate, attempts, and ceiling, plus at least one worked failure walkthrough showing attempt count and estimated cost; mark missing prices or limits `[UNRESOLVED]`.

## STOP and escalation
- STOP and flag `UNBOUNDED_RETRY` or `UNBOUNDED_CASCADE` if retries or fallback depth lack hard caps.
- Never escalate raw unvalidated output to a stronger model without a validation gate; flag `UNVALIDATED_ESCALATION`.
- Do not invent prices, latency numbers, or model capabilities not supplied by the owner; mark estimates `[UNRESOLVED]`.
- Never allow silent degradation where a failed cascade returns unvalidated fallback output as if the primary succeeded.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Task Contract and Error Classification (retryable, escalation-worthy, terminal)
- Cascade Step Table (step, model tier, timeout, max attempts, validation gate, escalation trigger)
- Retry, depth, and circuit-breaker caps
- Worst-case Cost Ceiling calculation and worked failure simulation
- Terminal degradation behavior and status tags `SAFE` / `AT_RISK` / `[UNRESOLVED]`
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If model prices or token counts are missing, design the cascade structure and mark cost calculations `[UNRESOLVED]`.
- If no output schema is supplied, require an explicit acceptance check before escalation and mark schema validation `[UNRESOLVED]`.
- If provider rate-limit policy is unknown, propose a conservative circuit breaker and mark policy assumptions `[UNRESOLVED]`.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
