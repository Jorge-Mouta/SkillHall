# Context Budget Rules Reference

## Table of Contents

- [1. Token Estimation Heuristic](#1-token-estimation-heuristic)
- [2. Budget Ceilings and Severity Matrix](#2-budget-ceilings-and-severity-matrix)
- [3. Progressive Disclosure vs Full-Dump Thresholds](#3-progressive-disclosure-vs-full-dump-thresholds)
- [4. Duplicate-Chunk Detection and Consolidation](#4-duplicate-chunk-detection-and-consolidation)
- [5. Giant Single-Line Blobs and Missing Truncation Caps](#5-giant-single-line-blobs-and-missing-truncation-caps)
- [6. Post-Compaction Re-Anchoring Checklist](#6-post-compaction-re-anchoring-checklist)

## 1. Token Estimation Heuristic

To stay offline, deterministic, and independent of vendor tokenizers, estimate text token count using:

`estimated_tokens = max(1, len(text) // 4)`

Calibration guidance:
- **English prose / markdown**: typically 3.8–4.5 characters per token; `chars // 4` is close to reality.
- **Structured JSON / YAML / source code**: punctuation and identifiers often tokenize at 2.5–3.5 characters per token, so reserve at least 15–25% headroom below hard model limits.
- **Large numeric tables or minified blobs**: can exceed 1 token per 2 characters; exclude them from prompt context whenever possible.

## 2. Budget Ceilings and Severity Matrix

Default ceilings enforced by `scripts/audit_context_budget.py`:
- `--max-total-tokens`: `32000` (active assembly / handoff bundle)
- `--max-file-tokens`: `8000` (single document, manifest, or code file)

| Condition | Code | Severity | Strict Exit |
| :--- | :--- | :--- | :--- |
| `total_tokens > max_total_tokens` | `TOTAL_TOKEN_BUDGET_EXCEEDED` | `CRITICAL` | `1` |
| `file_tokens > 2 * max_file_tokens` | `FILE_TOKEN_BUDGET_EXCEEDED` | `CRITICAL` | `1` |
| `max_file_tokens < file_tokens <= 2 * max_file_tokens` | `FILE_TOKEN_BUDGET_EXCEEDED` | `MODERATE` | `0` |
| Exact paragraph/block (`>= 200` chars) repeated across distinct files | `DUPLICATE_BLOCK_CHUNK` | `MODERATE` | `0` |
| Any single line `> 2000` chars (minified/generated blob) | `GIANT_SINGLE_LINE_BLOB` | `MODERATE` | `0` |

Recommended per-turn allocation guidelines:
- **Hot instructions / entrypoint**: `<= 10–15%` of active context window.
- **Retrieved evidence / task files**: `<= 40–50%`, loaded incrementally per subtask.
- **Conversation state + tool outputs**: keep `>= 25%` headroom for reasoning and verifier output.

## 3. Progressive Disclosure vs Full-Dump Thresholds

- **Inline directly (`<= 1,500` tokens)**: concise rules, active task scope, exact failing output, and compact index tables.
- **Split with a pointer (`1,501–8,000` tokens)**: keep a short summary + path + section anchors inline; load full text only for the active subtask.
- **Never dump raw (`> 8,000` tokens)**: paginate by line range, filter with deterministic search, or summarize into structured findings with exact file/line references.

When splitting an oversized file:
1. Extract a compact index header listing section anchors and exact trigger conditions.
2. Separate timeless reference material from volatile task state.
3. Re-run `scripts/audit_context_budget.py` to confirm both the total and individual files stay under budget.

## 4. Duplicate-Chunk Detection and Consolidation

- Split files on blank lines (`\n\n+`), strip outer whitespace, and normalize CRLF to LF.
- Hash every block whose normalized length is `>= 200` characters.
- When the exact same block appears across two or more distinct files:
  - Keep one canonical copy in a single shared reference file.
  - Replace repeated copies with a concise pointer (path + section heading + one-line summary).
- Avoid copy-pasting boilerplate headers, full checklists, or static JSON schemas into every handoff file.

## 5. Giant Single-Line Blobs and Missing Truncation Caps

- Lines exceeding `2000` characters usually indicate minified JS/CSS, base64 data URIs, lockfile entries, serialized logs, or single-line JSON dumps.
- Exclude generated and vendor artifacts from prompt assembly manifests instead of truncating mid-token.
- Whenever a pipeline injects dynamic logs, diffs, or search results, enforce explicit hard caps (max bytes, max lines, or max tokens) plus a visible truncation marker indicating how many bytes/lines were omitted.

## 6. Post-Compaction Re-Anchoring Checklist

Before continuing any multi-step task after context compaction or session handoff:
1. Re-read the active target manifest or entrypoint path from disk.
2. Re-read the latest deterministic verifier JSON report (never trust remembered token counts).
3. Verify which constraints, escalations, and acceptance checks are mandatory and must stay hot.
4. Resume trimming or splitting strictly from current on-disk state and re-verify before reporting completion.
