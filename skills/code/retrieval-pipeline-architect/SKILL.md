---
name: retrieval-pipeline-architect
description: "Design retrieval stages, chunk metadata, query rewrite and rerank flow, source visibility, citation contracts, and invalidation or grounding checks for a retrieval-augmented system. Use when you need an architecture or contract for how sources are retrieved, filtered, cited, and invalidated. Do not use for LLM training, reranker fine-tuning, or standalone embedding-index consistency audits."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "retrieval-architecture,chunk-metadata,reranking,citation-contract,source-visibility,grounding-checks"
  status: "VERIFIED"
---

# Retrieval Pipeline Architect

Specify retrieval stages and source-to-citation contracts that remain valid under filtering and updates. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Query classes, source collections, freshness needs, and answer or citation requirements
- Access-control and tenant visibility rules for source content
- Chunking, embedding, reranking, and storage capabilities available to the pipeline

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define query classes, source collections, visibility and tenant rules, freshness needs, and answer contract before choosing stages.
2. Design chunking with stable chunk_id, source_id, version, effective date, paragraph anchor, and tenant or ACL metadata.
3. Specify stage order: query rewrite or expansion, filtered retrieval, optional rerank, deduplication and context assembly, and citation mapping.
4. Keep metadata attached through rerank and context assembly; reranking changes order but not citation identity.
5. Define citation contract: answer claims map to chunk IDs and source versions; unsupported claims must be removed or the answer abstains.
6. Define invalidation and grounding checks: source version changes invalidate chunks and caches, grounding verifies claim support, and publishing triggers reindex.
7. Validate with no-evidence, stale-source, and cross-tenant queries before rollout.

## STOP and escalation

- Stop once stage order, metadata, citation, visibility, invalidation, and grounding contracts are specified; defer threshold tuning to measured relevance work.
- Do not block on model selection or fine-tuning; mark reranker and query-rewrite choices provisional pending evaluation.

## Output contract

- Architecture spec with stages, inputs and outputs, and metadata carried per stage
- Citation and grounding contract plus invalidation rules
- Test matrix for no-evidence, stale-source, and cross-tenant retrieval

## Degraded-mode fallback

- If no reranker or evaluation data exists, ship filtered retrieval with metadata and citation contract first, and mark rerank as a future stage.
- If source versioning is unavailable, use content hashes and conservative invalidation; flag citations as provisional.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
