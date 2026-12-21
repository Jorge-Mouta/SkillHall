---
name: context-budget-guard
description: Audit prompt assemblies, workspace context manifests, instruction packs, and agent handoff files for oversized token payloads, duplicated excerpts, unbudgeted file dumps, missing truncation caps, and runaway context growth before inference degrades or stalls. Use when checking context-window utilization, trimming redundant handoff bundles, enforcing per-file or total token ceilings, or planning progressive disclosure splits. Do not use for negotiating model pricing tiers or API billing quotas, rewriting long-form prose for literary style, auditing SQL database schemas, or scanning source files for leaked secrets.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "context-window,token-budget,progressive-disclosure,deduplication,handoff,ops"
  status: "VERIFIED"
---

# context-budget-guard

Keep prompt assemblies, context manifests, instruction packs, and agent handoff bundles within explicit token ceilings so inference stays fast, focused, and free of silent truncation or compaction drift.

## Inputs Expected

- Target file or directory path (`<target-path>`) representing the prompt assembly, instruction pack, manifest bundle, or handoff directory.
- Optional total ceiling (`--max-total-tokens`, default `32000`) and single-file ceiling (`--max-file-tokens`, default `8000`).
- Optional extra skip list (`--ignore`) for directories excluded from the active context bundle.

## Abstract Capability Contract

- `list_workspace`: enumerate text, markdown, config, JSON, and source files entering `<target-path>` without mutating state.
- `read_target`: inspect oversized files, duplicate chunks, single-line minified blobs, and active truncation caps.
- `search_corpus`: identify repeated instruction blocks or redundant excerpts spread across multiple handoff or manifest files.
- `run_verifier`: execute `scripts/audit_context_budget.py` in `--dry-run` or strict mode to capture deterministic token measurements.
- `propose_diff`: emit targeted progressive-disclosure splits, deduplication plans, pointer-based references, and explicit truncation caps.
- `verify_state`: re-run the verifier after trimming or splitting to confirm total and per-file budgets pass on disk.
- `emit_report`: output a budget verdict (`WITHIN-BUDGET`, `OVER-BUDGET`, `BLOCKED`) with utilization, top consumers, and concrete reductions.

## Execution Protocol

1. Load `references/context-budget-rules.md` for token estimation heuristics, per-turn and per-file ceilings, progressive disclosure thresholds, duplicate-chunk rules, and post-compaction re-anchoring guidance.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_context_budget.py <target-path> --dry-run --format json`
   - Pass `--max-total-tokens <int>` (default `32000`), `--max-file-tokens <int>` (default `8000`), or `--ignore <csv>` when the target runtime requires custom limits.
   - To fail CI or pre-handoff gates on `CRITICAL` budget breaches, run without `--dry-run`: `python scripts/audit_context_budget.py <target-path> --format json`.
3. Inspect the largest contributors returned in `largest_files`:
   - Files above `--max-file-tokens` trigger `MODERATE`; files above `2x` that ceiling trigger `CRITICAL`.
   - Total payload above `--max-total-tokens` triggers `CRITICAL`.
4. Review structural bloat beyond raw size:
   - Check `DUPLICATE_BLOCK_CHUNK` findings (`>= 200` chars repeated across distinct files) via `search_corpus` and consolidate into one canonical reference file.
   - Check `GIANT_SINGLE_LINE_BLOB` findings (`> 2000` chars on one line) to exclude minified bundles, lockfile dumps, or serialized snapshots from prompt context.
   - Confirm every full-file inclusion has a stated truncation cap or pointer fallback before adding it to a handoff.
5. Propose minimal, reversible reductions via `propose_diff`: replace full dumps with selective excerpts, move deep references behind progressive-disclosure pointers, and preserve active decision state.
6. Re-verify via `verify_state` and confirm zero `CRITICAL` breaches remain.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt automatic trimming instead of silently dropping required context when:

1. **Missing or ambiguous target**: No `<target-path>`, manifest, or bundle size breakdown was provided, or the target path does not exist.
2. **Invalid or contradictory ceilings**: Requested budget limits are non-positive, or `--max-file-tokens` exceeds `--max-total-tokens` without documented intent.
3. **Destructive truncation risk**: Reaching the budget requires dropping safety constraints, active verification rules, unresolved escalations, or authoritative user instructions.
4. **Silent full-dump override**: Someone asks to force an over-budget payload into context by disabling checks rather than splitting, deduplicating, or setting an explicit truncation cap.
5. **Post-compaction drift**: After context compaction during a multi-step handoff reduction, stop issuing trimming edits until remaining files and budget counts are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Estimate tokens manually as `max(1, chars // 4)` using `references/context-budget-rules.md`, print `python scripts/audit_context_budget.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window:** Audit one subdirectory or top-level manifest at a time and emit plain lines:
  `SEV: <CRITICAL|MODERATE> | CODE: <id> | PATH: <relpath> | EST_TOKENS: <n> | FIX: <reduction step>`
- **Post-compaction re-anchoring:** After compaction or lost session state, re-anchor via `read_target` on the manifest index and latest verifier JSON report on disk before proposing any further trims or splits.

## Output Contract

```markdown
## Context Budget Audit - <target>

### Verdict & Summary
- Verdict: `WITHIN-BUDGET` | `OVER-BUDGET` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Budget: `total_tokens=<n>/<max_total> (<pct>%) | max_file=<max_file> | files=<n> | critical=<n> | moderate=<n>`

### Findings
| Severity | Code | Path | Tokens / Detail | Recommended Reduction |
| :--- | :--- | :--- | :--- | :--- |

### Reduction Plan
1. **Immediate cap fixes (`CRITICAL`)**: split files over `2x` ceiling and bring total payload under `--max-total-tokens`.
2. **Deduplication & blob removal (`MODERATE`)**: consolidate repeated blocks and exclude minified/generated single-line dumps.
3. **Progressive disclosure**: keep concise entrypoints hot and link deep detail on demand.

### Escalations & Gaps
- Any `[ESCALATE]` items, unmeasured external attachments, or skipped files.
```

## Gotchas

- Character-divided-by-four (`chars // 4`) is a deterministic heuristic, not a model-specific tokenizer; dense JSON, minified code, or non-ASCII text often consumes more tokens than prose.
- Compressing context blindly destroys exact line numbers, error strings, and safety rules; keep exact pointers and constraints hot while offloading bulky narrative examples.
- Deduplicating paragraphs across files helps only when callers load a single canonical pointer instead of pasting the shared snippet back into every manifest.
- A single generated bundle or lockfile accidentally sitting inside a handoff directory can silently double total token load without changing source code size.
