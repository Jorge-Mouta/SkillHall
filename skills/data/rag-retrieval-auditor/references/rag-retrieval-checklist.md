# RAG Retrieval Pipeline Checklist

Reference taxonomy, numeric bounds, and grounding invariants for `rag-retrieval-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Chunk Size and Overlap Bounds](#chunk-size-and-overlap-bounds)
- [Metadata and Tenant-Scoping Invariants](#metadata-and-tenant-scoping-invariants)
- [Similarity Threshold and Abstention Rules](#similarity-threshold-and-abstention-rules)
- [Citation Grounding Contract](#citation-grounding-contract)
- [Index Freshness Tracking](#index-freshness-tracking)

## Severity Taxonomy

| Severity | Definition | Typical Defects | Default Gate |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Security, isolation, grounding, or splitter integrity failure that must block release. | Missing `source_id`/`doc_id`/`url` on chunks; missing `tenant_id`/`namespace` filter on multi-tenant configs; `overlap >= chunk_size`; ungrounded answer returned for zero-hit retrieval logs. | Exit `1` (unless `--dry-run`). Emit `[ESCALATE]` for tenant or grounding gaps. |
| `MODERATE` | Retrieval precision, recall, or cost defect that degrades answer quality or context utilization. | Oversized chunk (`> max_chunk_chars`); tiny fragment (`< min_chunk_chars`); duplicate chunk hash; missing `min_score`/`similarity_threshold`; `top_k > 25`. | Schedule fix prior to GA; document temporary tuning overrides. |
| `MINOR` | Operational observability gap that reduces trust or debugging speed. | Missing index timestamp (`indexed_at`/`updated_at`/`last_indexed`); stale index manifest exceeding freshness SLA (> 90 days by default). | Track in maintenance backlog and automate refresh alerts. |

## Chunk Size and Overlap Bounds

- **Default character window:** `min_chunk_chars = 120`, `max_chunk_chars = 4000` (roughly 30 to 1,000 tokens for English prose).
- **Oversized chunks (`> max_chunk_chars`):** Dilute semantic focus of dense embeddings, crowd out sibling passages inside the prompt window, and raise latency. Split by structural boundaries (headings, paragraphs, tables) before falling back to fixed character windows.
- **Tiny fragments (`< min_chunk_chars`):** Usually headers, footers, page numbers, or dangling bullets lacking standalone meaning. Merge short siblings with adjacent context or strip boilerplate before embedding.
- **Overlap invariants:**
  - **Hard invariant:** `overlap < chunk_size` strictly. When `overlap >= chunk_size`, splitters either stall, loop indefinitely, or emit duplicate sliding windows.
  - **Recommended band:** 10% to 20% of `chunk_size` so cross-boundary sentences stay intact without bloating storage.
- **Deduplication:** Normalize chunk text (trim, collapse whitespace, lowercase) and compute a content hash (SHA-256). Duplicate hashes waste index capacity and cause top-k slots to collapse onto identical passages.

## Metadata and Tenant-Scoping Invariants

- **Mandatory citation keys on every chunk:** At least one non-empty stable identifier at top level or inside `metadata`:
  - `source_id`, `doc_id`, `url`, `source_url`, or `source`.
  - Recommended companions: `section_title`, `page_number`, `chunk_index`, and `content_hash`.
- **Multi-tenant isolation:**
  - Whenever `multi_tenant`, `tenant_isolation`, or per-tenant indexing is enabled, every retrieval query must bind a server-derived `tenant_id` or `namespace` filter **before** nearest-neighbor search.
  - Never rely on client-supplied tenant IDs without auth-layer validation, and never apply tenant filtering only as a post-retrieval reranking step.
  - Single-tenant internal sandboxes must explicitly declare single-tenant scope rather than omitting filters silently.

## Similarity Threshold and Abstention Rules

- **Score cutoff:** Every retrieval configuration must define an explicit floor (`min_score`, `similarity_threshold`, `score_threshold`, `abstention_threshold`, or `min_similarity`) calibrated against an offline evaluation set of in-domain and out-of-domain queries.
- **Top-k ceiling:** Default ceiling is `top_k <= 25`. Values above `25` increase context noise, latency, and "lost in the middle" degradation unless paired with a documented second-stage reranker.
- **Empty-retrieval abstention:** When retrieval returns zero hits (either no records matched filters or every candidate fell below the score floor), the generation layer must abstain explicitly (for example: "No relevant source documents were found to answer this question.") rather than synthesizing an answer from parametric memory.

## Citation Grounding Contract

- Every factual claim in a RAG answer must map to a returned chunk identifier that exists in the current query's hit list.
- Reject dangling citations (IDs not present in retrieved hits), empty source objects, or URLs stripped during ingestion.
- Keep `source_id`/`doc_id` immutable across re-chunking runs where possible so downstream links and audit logs remain stable; use a separate `chunk_id` or `chunk_index` for split-level identity.

## Index Freshness Tracking

- Persist an ISO-8601 UTC timestamp (`indexed_at`, `updated_at`, or `last_indexed`) plus corpus/schema version in every index manifest.
- Flag manifests missing a timestamp or exceeding the domain freshness SLA (default heuristic: older than 90 days) so operators can verify incremental sync jobs have not silently stalled.
- Record ingestion deletions/tombstones alongside updates so revoked or expired documents stop appearing in top-k results.
