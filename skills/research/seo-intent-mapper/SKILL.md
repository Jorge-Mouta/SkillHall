---
name: seo-intent-mapper
description: "Use when you have supplied queries plus evidence such as search-console exports, SERP notes, or customer questions and need intent labels, one owning page per cluster, topic gaps, and cannibalization risks. Do not use for technical SEO audits, crawl or index fixes, link building, or scraping personal data; it maps intent and content ownership only."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "seo-intent,query-mapping,content-ownership,cannibalization,topic-gaps"
  status: "VERIFIED"
---

# Seo Intent Mapper

Translate query evidence into intent labels, page ownership, gaps, and cannibalization flags. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Supplied query list with volumes or frequency if available
- Anonymized evidence such as search-console rows, SERP notes, or customer questions
- Existing page inventory with page names or URLs and topics
- Business priority or conversion goal for ambiguous intents

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Normalize and cluster supplied queries by meaning; strip personal or identifying data and do not fetch, crawl, or scrape anything.
2. Assign each cluster a provisional intent such as informational, commercial investigation, transactional, navigational, or mixed, with confidence and exact supplied evidence; do not force ambiguous clusters.
3. Check the supplied page inventory and assign one owning page per cluster or mark a gap; record secondary supporting pages separately.
4. Flag cannibalization where multiple pages target the same cluster or intent; recommend consolidation, differentiation, or internal-link emphasis rather than technical redirects or canonicals.
5. Prioritize gaps by supplied evidence volume and business relevance, separating evidence from assumptions.
6. Verify every intent label cites a source row or note and every page comes from supplied inventory; deliver limitations and next validation steps.

## STOP and escalation

- Stop if supplied evidence contains personal data and ask for anonymized rows before mapping.
- If the request asks for a technical crawl or index audit, link building, or scraped competitor PII, decline that part and offer intent mapping from supplied data.
- If page inventory is missing, produce a provisional map with ownership marked unassigned rather than blocking.

## Output contract

- Cluster table with query examples, intent, confidence, evidence, and owning page or gap
- Prioritized topic-gap list
- Cannibalization and overlap register with recommended content action and owner
- Assumptions and evidence limitations

## Degraded-mode fallback

- Produce a provisional cluster and intent map from the query list alone, flagging low-confidence labels and missing page data.
- If no query evidence is supplied, request an anonymized query sample or a small seed list instead of guessing volumes.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
