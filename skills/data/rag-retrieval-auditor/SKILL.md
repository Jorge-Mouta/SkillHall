---
name: rag-retrieval-auditor
description: Audit retrieval-augmented generation (RAG) pipelines, chunking configs, index manifests, and retrieval logs for chunk-size and overlap defects, missing source metadata or citation IDs, tenant-filter omissions, stale index timestamps, ungrounded zero-hit answers, and missing low-score abstention thresholds. Use when auditing chunking configs, vector index metadata, multi-tenant retrieval scoping, or citation grounding before production release. Do not use for auditing SQL database schema migrations, verifying historical citations in academic manuscripts, designing frontend search UI components, or tuning neural embedding weights directly.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "rag,retrieval,chunking,citations,grounding,metadata,vector-index"
  status: "VERIFIED"
---

# rag-retrieval-auditor

Audit retrieval-augmented generation (RAG) pipelines, chunking configurations, index manifests, and retrieval logs deterministically. Catch missing citation provenance, cross-tenant filter leaks, defective chunking ratios, stale indexes, and ungrounded zero-hit answers before release.

## Inputs Expected

- Target path (`<target-path>`) pointing to a JSON/JSONL chunk dump, index manifest, retrieval log, Python/JS/TS retrieval config, or directory containing them.
- Optional chunk-size bounds (`--min-chunk-chars`, `--max-chunk-chars`).
- Optional deployment context stating whether the index is multi-tenant, what staleness SLA applies, and which score threshold governs abstention.

## Abstract Capability Contract

- `list_workspace`: enumerate index manifests, chunk exports, retrieval logs, and retrieval config modules without mutating files.
- `read_target`: inspect chunk records, metadata fields, filter definitions, timestamps, and abstention rules.
- `search_corpus`: locate all retriever call sites and ingestion pipelines to confirm filter and metadata propagation.
- `run_verifier`: execute `scripts/audit_rag_retrieval.py` in offline read-only or `--dry-run` mode to collect deterministic findings.
- `propose_diff`: emit minimal config or ingestion-schema remediation steps without overwriting index data.
- `verify_state`: confirm target paths, verifier JSON counts, and post-fix abstention and scoping invariants on disk.
- `emit_report`: output a prioritized audit verdict (`PASS`, `NEEDS-REMEDIATION`, `BLOCKED`) with actionable evidence.

## Execution Protocol

1. Load `references/rag-retrieval-checklist.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, chunk-size and overlap bounds, tenant-scoping invariants, similarity threshold rules, and citation grounding contract.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_rag_retrieval.py <target-path> --dry-run --format json`
   - Pass `--min-chunk-chars <int>` (default `120`) or `--max-chunk-chars <int>` (default `4000`) when domain documents require custom chunk windows.
   - To enforce a non-zero exit gate on `CRITICAL` defects, re-run without `--dry-run`: `python scripts/audit_rag_retrieval.py <target-path> --format json`.
3. Inspect chunking and index provenance via `read_target`:
   - Verify every indexed chunk carries at least one stable citation identifier (`source_id`, `doc_id`, or `url`).
   - Verify `overlap < chunk_size` and inspect oversized chunks, tiny fragments, and duplicate chunk hashes.
   - Verify index manifests record a fresh indexing timestamp (`indexed_at`, `updated_at`, or `last_indexed`).
4. Inspect scoping and abstention safeguards across retrieval configs via `search_corpus`:
   - In multi-tenant indexes, verify an explicit `tenant_id` or `namespace` filter is enforced server-side before vector search.
   - Verify a low-score cutoff (`min_score` or `similarity_threshold`) is configured and `top_k <= 25`.
   - Inspect retrieval logs for zero-hit responses that fabricate answers instead of abstaining.
5. Compile prioritized remediation steps separating release-blocking `CRITICAL` defects from tuning adjustments (`MODERATE` / `MINOR`).

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt release-readiness sign-off instead of guessing when:

1. **Missing or unreadable target**: No file or directory path is supplied, or the target path cannot be parsed.
2. **Cross-tenant leak risk**: Multi-tenant retrieval is enabled or suspected, and no verifiable `tenant_id` or `namespace` filter is present.
3. **Unverifiable grounding**: Indexed chunks lack source identifiers or retrieval logs show ungrounded answers on empty hit sets.
4. **Silent threshold removal**: Removing or weakening a `min_score` / `similarity_threshold` gate or raising `top_k` above `25` is requested without documented recall/precision evidence.
5. **Audit drift across passes**: After context compaction or multi-file remediation, stop issuing fixes until findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/rag-retrieval-checklist.md` manually against supplied chunks, configs, and logs, print `python scripts/audit_rag_retrieval.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large index or small context window:** Audit one manifest or config file per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <relpath> | EVIDENCE: <concise detail>`
- **Post-compaction re-anchoring:** After compaction or interrupted multi-file reviews, re-anchor via `read_target` on the active config/manifest paths and re-run `verify_state` on the latest verifier JSON report on disk before issuing further remediation proposals.

## Output Contract

```markdown
## RAG Retrieval Audit - <target>

### Verdict & Summary
- Verdict: `PASS` | `NEEDS-REMEDIATION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | chunks=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Path | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Release blockers (`CRITICAL`)**: tenant filters, citation metadata, overlap defects, ungrounded zero-hit answers.
2. **Retrieval quality (`MODERATE`)**: chunk size bounds, duplicate chunks, score threshold, `top_k` cap.
3. **Hygiene (`MINOR`)**: missing or stale index timestamps.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified production retrievers, or skipped checks.
```

## Gotchas

- Storing `source_id` only in the document record while omitting it from chunk metadata breaks citation rendering after top-k retrieval.
- Setting `overlap >= chunk_size` causes infinite loops, stalled ingestion jobs, or extreme duplicate storage depending on the splitter.
- Missing a low-score threshold forces the retriever to return weakly related chunks on out-of-domain queries, encouraging confident hallucinations.
- Applying tenant filters as a post-retrieval rerank step instead of a pre-filter leaks cross-tenant document counts and snippets into the candidate pool.
