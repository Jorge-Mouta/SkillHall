---
name: customer-feedback-triage
description: "Triages user feedback into evidence-backed issues with deduplication, severity, prioritization rationale, provenance, and review-ready follow-up drafts. Use when a batch of feedback must become a traceable issue list without contacting users or promising fixes. Do not use for automated messaging, feature commitments, or roadmap approval; those require authorized owner review."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "feedback-triage,provenance,deduplication,severity-rubric,issue-prioritization"
  status: "VERIFIED"
---

# Customer Feedback Triage

Convert mixed feedback into a source-linked, deduplicated issue list and unsent follow-up drafts. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Raw feedback items with source, channel, date, and account metadata where supplied
- Product or process context and any supplied issue or severity rubric
- Existing issue list or dedupe references if available
- Constraints on customer contact, sensitive data, and commitments

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Preserve each raw item with ID, source, timestamp, and verbatim quote; separate observed fact from request and sentiment.
2. Normalize into issue candidates with problem, context, affected segment or account, and impact; mark unclear items.
3. Dedupe only when the same underlying problem is described; keep provenance links, source counts, and a record of merges, and do not merge distinct problems by wording alone.
4. Assign severity using a supplied rubric; if none exists, use and label a provisional rubric, then prioritize by reach, harm, evidence strength, and supplied strategic input without inventing impact claims.
5. Identify evidence gaps and validation questions such as missing reproduction steps, low source count, or unclear account impact; do not contact users.
6. Draft internal summaries or customer follow-ups for human approval, clearly labeled unsent and minimized for sensitive data.
7. Verify every issue traces to at least one source, dedupe decisions are disclosed, and no commitment or automatic-send language appears.

## STOP and escalation

- Raw items lack source or date: include them as unverified leads with a provenance gap rather than fabricating origin.
- The request asks to send messages, commit a fix, or approve roadmap priority: provide triage and drafts only and route authorization.
- Sensitive personal data is present: minimize or redact it before summarizing and note the redaction.

## Output contract

- An issue list with issue IDs, severity, priority rationale, dedupe links, and source references
- Evidence gaps and validation questions
- Internal or customer follow-up drafts labeled for human approval and unsent
- A note on provisional rubrics, redactions, and unverified claims

## Degraded-mode fallback

- Deliver a provenance-preserving issue inventory with provisional severity and gaps when prioritization inputs are missing.
- Provide dedupe candidates and internal follow-up drafts for human review without ranking.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
