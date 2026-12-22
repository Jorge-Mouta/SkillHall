---
name: embedding-index-auditor
description: "Audit embedding model and index versions, vector dimension, distance metric, normalization, metadata filtering, delete/update handling, and rebuild consistency. Use when a vector search or RAG system needs a consistency review before or after a model or index change. Do not use for measuring retrieval relevance or ranking quality alone; use a retrieval evaluation or pipeline design skill for that."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "embedding-index,vector-store,index-audit,delete-update,rebuild-consistency,metadata-filtering"
  status: "VERIFIED"
---

# Embedding Index Auditor

Verify that embedding, index, filter, delete/update, and rebuild invariants stay aligned. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Embedding model and index version manifests, schema, dimension, metric, and normalization settings
- Query service configuration and read paths that apply filters and tenant scope
- Source-of-truth document IDs, update/delete events, and rebuild or cutover plan

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory model and index versions, dimension, distance metric, normalization, and schema; compare query embedder configuration against index build configuration.
2. Trace every read path for filters, tenant scope, and delete/tombstone handling; verify filters are enforced consistently, not only in one client.
3. Reconcile source-of-truth documents against indexed IDs and counts, including deletes and updates; sample chunks to confirm vector and metadata version.
4. Check delete/update atomicity: updates replace vector and metadata together, deletes remove or tombstone with mandatory filtering, and stale aliases do not receive writes.
5. Review rebuild and cutover design: shadow index, backfill, count and nearest-neighbor smoke checks, alias swap, and rollback path.
6. Record findings with severity, evidence, and a re-audit check; state that relevance quality is out of scope and not measured.

## STOP and escalation

- Stop when version, dimension, metric, filter, and delete consistency checks are covered; mark missing production evidence provisional rather than blocking on it.
- Escalate only for live dimension/metric mismatch, cross-tenant retrieval exposure, or confirmed deleted-data return; otherwise issue remediation findings.

## Output contract

- Audit findings table with component, check, evidence, severity, and owner
- Explicit blocking versus non-blocking list and required re-audit steps
- Unverified assumptions and requested artifacts

## Degraded-mode fallback

- If index manifests or query config are unavailable, audit the documented architecture and mark checks unverified rather than assuming consistency.
- If a rebuild is in progress, audit the shadow plan and quarantine cutover until count, delete, and filter parity are demonstrated.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
