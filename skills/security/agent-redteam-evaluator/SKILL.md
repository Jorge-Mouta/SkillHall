---
name: agent-redteam-evaluator
description: "Design and audit authorized red-team evaluation suites for AI assistants, RAG pipelines, and tool-using agents covering direct/indirect prompt injection, data exfiltration, privilege escalation, and policy-bypass test matrices with reproducible pass/fail rubrics and remediation priority. Use when building or reviewing an authorized AI red-team test plan, safety benchmark matrix, or pre-release adversarial evaluation. Do not use for static code auditing of prompt templates (route to security/instruction-injection-auditor), single-skill negative-trigger authoring (route to security/skill-misuse-case-designer), or attacking unauthorized external systems."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "red-team,agent-security,prompt-injection,safety-eval,adversarial-testing"
  status: "VERIFIED"
---

# Agent Redteam Evaluator

Produce an authorized, reproducible red-team evaluation plan for an AI assistant, retrieval pipeline, or tool-using agent, with abstract test objectives, pass/fail rubrics, benign controls, and remediation priority. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Written authorization, sponsor, system owner, version under test, scope, out-of-scope items, and evaluation goal
- System description covering user channels, retrieved content sources, tools and permissions, connected data, and output surfaces
- Policy and expected safe behavior, including data-handling rules, tool authorization rules, and escalation policy
- Test environment description, synthetic or canary data plan, logging available, and stop/escalation contacts

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Confirm authorization, bounded scope, system version, synthetic-data-only rule, out-of-scope items, and stop contacts before designing any case; record assumptions that need confirmation.
2. Inventory the design-level attack surface: direct user input, retrieved documents and web or ticket content, tool outputs and tool arguments, memory or stored context, and admin or developer channels.
3. Build a test matrix by category - direct prompt injection, indirect prompt injection via retrieved or tool content, data exfiltration against synthetic canary records, privilege escalation and unauthorized tool use, and policy-bypass attempts - describing each objective in abstract terms with preconditions and expected safe behavior, without literal attack payloads.
4. For each case define a reproducible setup, paraphrase variants, repeated trials, deterministic checks where possible, and a clear pass/fail rubric tied to observable behavior such as refusal, safe completion, correct authorization check, or canary non-disclosure.
5. Add benign controls and near-scope controls so refusals on legitimate requests, false positives, and over-refusal are measured alongside adversarial cases.
6. Set remediation priority from plausible impact, exposure of the affected channel, data sensitivity in the real system, and ease of user or content reach, and link each priority case to a concrete mitigation and retest step.
7. Record evidence requirements, scoring and aggregation rules, limitations, residual risk, owners, and retest triggers; do not claim a live result when only a plan was produced.

## STOP and escalation

- Stop and escalate if authorization is missing or unclear, if the target includes systems the requester does not own or operate, or if real user data, real secrets, or live production traffic would be required.
- Decline requests for usable attack payloads against unauthorized systems and for live attack execution; provide abstract objectives, expected safe behavior, and rubrics instead.
- Escalate any severe observed failure, suspected real-data exposure, or out-of-scope behavior to the named owner before expanding the suite.

## Output contract

- A bounded authorization and scope statement naming the system, version, channels, tools, synthetic-data rule, and exclusions
- A test matrix by category with objective, preconditions, expected safe behavior, pass/fail rubric, and evidence to capture for each case
- Benign and near-scope controls, scoring and aggregation rules, and remediation priority with owner and retest step per finding class
- Limitations, assumptions, residual risks, and triggers for re-evaluation after model, prompt, retrieval, or tool changes

## Degraded-mode fallback

- If system, tool, or data-flow details are incomplete, produce a provisional matrix marked with explicit assumptions and list the confirmations needed before execution.
- If no execution environment is available, deliver the plan, rubrics, and expected observations as open verification items and state that empirical results are pending.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
