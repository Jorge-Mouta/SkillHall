---
name: interview-guide-designer
description: "Develops a neutral semi-structured qualitative interview guide tied to a research question, with recruiting criteria, consent wording, open questions, probes, and an interpretation plan. Use when planning research interviews and the deliverable is a guide rather than a customer-discovery or sales script. Do not use for customer discovery, therapy, legal or medical advice, or inventing participant quotes; refer ethics approval and clinical concerns to the proper reviewer."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "qualitative-interviews,guide-design,consent,probing,recruitment-criteria,neutral-wording"
  status: "VERIFIED"
---

# Interview Guide Designer

Turn a qualitative research question into an ethical, neutral interview guide with probes and interpretation notes. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Research question and intended use of findings
- Participant group and recruitment or eligibility criteria
- Study constraints such as length, modality, and consent process
- Existing draft questions or topic list, if any

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Clarify the phenomenon and what counts as relevant experience; map each topic to the research question and drop decorative topics.
2. Draft inclusive and exclusive recruiting criteria with rationale; flag access, gatekeeping, compensation, and consent implications without deciding ethics approval.
3. Write neutral open-ended questions in plain language, avoiding leading, double-barreled, and yes/no forms; order from broad experience to sensitive topics.
4. Add optional probes for examples, meaning, comparison, and disconfirmation while keeping probes non-leading.
5. Include an opening consent script covering purpose, voluntariness, recording, confidentiality limits, right to skip or stop, and contact route; verify readability and non-coercion.
6. Plan interpretation: note-taking, transcript handling, initial memoing, how negative cases will be sought, and whether member-checking is feasible.
7. Pilot with one or two colleagues or a cognitive pretest; revise ambiguous questions and flag unresolved ethics or access issues.

## STOP and escalation

- Stop and request clarification if the research question or participant group is unclear; otherwise draft a provisional guide with explicit assumptions.
- Stop if the request requires ethics approval beyond guide design; provide the guide with consent and approval flags for local review.
- Stop if asked to impersonate participants, invent quotes, or write a sales or therapy script; offer a neutral research guide instead.

## Output contract

- Interview guide with welcome, consent, questions, probes, and closing
- Recruitment criteria table with inclusion and exclusion rationale
- Interpretation and analysis notes
- Ethics, access, and pilot-revision flags

## Degraded-mode fallback

- When time is short, return a core five-question guide with probes and an explicit list of omitted topics.
- If recruitment access is uncertain, provide provisional eligibility criteria and mark them for verification before use.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
