---
name: ml-dataset-hygiene-auditor
description: Audit machine-learning and fine-tuning datasets (JSONL instruction or chat pairs and CSV classification tables across train, val, and test splits) for exact split leakage, severe class imbalance, duplicate training records, missing or empty target labels and completions, and malformed JSONL schema entries. Use when validating training splits before fine-tuning or model evaluation, checking dataset hygiene in CI, or preparing a safe remediation plan for corrupted records. Do not use for profiling general business CSV exports without ML splits, auditing RAG vector-chunk indexes, designing agent eval suites, or auditing SQL table schemas.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "ml,dataset,hygiene,leakage,jsonl,fine-tuning"
  status: "VERIFIED"
---

# ml-dataset-hygiene-auditor

Catch training-corrupting defects in machine-learning and fine-tuning datasets before spending compute on a run. Produce a deterministic, read-only audit of split boundaries, record integrity, duplicate rates, and class balance, then propose minimal, non-destructive remediation steps.

## Inputs Expected

- Dataset directory containing `train.*` and optional `val.*` / `eval.*` / `test.*` JSONL or CSV files, or explicit file paths (`--train`, `--eval`, `--test`).
- Optional thresholds: duplicate training rate ceiling (`--max-dup-pct`, default `2.0`) and class imbalance ratio ceiling (`--max-imbalance`, default `10.0`).
- Optional schema summary or sample rows when local verifier execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: discover split files (`train`, `val`, `eval`, `test`) in a dataset directory without modifying data.
- `read_target`: inspect headers, sample JSONL/CSV entries, label columns, and message schemas in read-only mode.
- `run_verifier`: execute `scripts/audit_ml_dataset.py` in `--dry-run` or strict mode to gather deterministic findings.
- `propose_diff`: emit minimal split-rebuilding, deduplication, or record-repair guidance; never silently mutate source datasets.
- `verify_state`: confirm raw verifier JSON output, split counts, and post-remediation re-audit status on disk.
- `emit_report`: output a prioritized hygiene verdict (`CLEAN`, `NEEDS-REMEDIATION`, `BLOCKED`) with actionable evidence.

## Execution Protocol

1. Load `references/ml-dataset-hygiene-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` severity taxonomy, normalization rules, JSONL/CSV schema expectations, and remediation decision tree.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - Directory mode: `python scripts/audit_ml_dataset.py <target-dir> --dry-run --format json`
   - Explicit split mode: `python scripts/audit_ml_dataset.py --train <train-file> --eval <val-file> --test <test-file> --dry-run --format json`
   - Override thresholds only when justified: `--max-dup-pct <float>` (default `2.0`) or `--max-imbalance <float>` (default `10.0`).
   - For a CI gate that exits non-zero on `CRITICAL` findings, omit `--dry-run`: `python scripts/audit_ml_dataset.py <target-dir> --format json`.
3. Inspect `CRITICAL` defects first:
   - **Split leakage (`SPLIT_LEAKAGE`)**: exact normalized prompt/text SHA-256 hash overlap between `train` and `val`/`eval`/`test`.
   - **Malformed records (`MALFORMED_JSONL`)**: unparseable JSON lines, non-object rows, or invalid chat `messages` entries.
   - **Empty targets (`EMPTY_LABEL_OR_COMPLETION`)**: null, empty, or whitespace-only labels, completions, or assistant messages.
   - **Empty splits (`EMPTY_SPLIT_FILE`)**: zero usable records in a supplied or discovered split file.
4. Inspect `MODERATE` and `MINOR` defects:
   - **Duplicate training rows (`DUPLICATE_TRAINING_RECORDS`)**: repeated normalized prompts in `train` exceeding `--max-dup-pct`.
   - **Class imbalance (`CLASS_IMBALANCE`)**: largest-to-smallest discrete class count ratio exceeding `--max-imbalance`.
   - **Missing eval/test split (`MISSING_EVAL_SPLIT`)**: warn when only `train` is supplied because leakage cannot be verified.
5. Propose non-destructive remediation preserving original raw files (write cleaned splits to a new versioned directory and record dropped row counts and rationale).

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt remediation or training sign-off instead of guessing when:

1. **Missing or ambiguous dataset target**: No file path, directory, or sample schema is supplied, or `train` cannot be identified.
2. **In-place dataset overwrite requested**: Never silently delete, deduplicate, or overwrite original raw training/eval/test splits. Require a versioned output path and explicit confirmation.
3. **Unresolved split leakage**: Any exact overlap remains between `train` and `val`/`eval`/`test`; do not approve training or benchmark evaluation until splits are separated and re-audited.
4. **Ambiguous label or schema mapping**: A CSV or JSONL lacks an identifiable label/completion field and guessing could drop valid examples or misclassify targets.
5. **Multi-step remediation drift**: After context compaction or across multi-pass dataset repairs, stop before proposing row drops until state is re-anchored against the raw split files and latest verifier JSON.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/ml-dataset-hygiene-rules.md` manually against the provided schema and samples, print `python scripts/audit_ml_dataset.py <target-dir> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large dataset or tight context window:** Summarize counts per split and emit plain findings lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | SPLIT: <name> | DETAIL: <concise evidence>`
- **Post-compaction re-anchoring:** After compaction or session reset during remediation, re-anchor via `read_target` on the split manifest, raw file names, and active thresholds, and confirm via `verify_state` against the latest verifier JSON output before issuing further remediation steps.

## Output Contract

```markdown
## ML Dataset Hygiene Audit - <target>

### Verdict & Summary
- Verdict: `CLEAN` | `NEEDS-REMEDIATION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `critical=<n> | moderate=<n> | minor=<n> | leakage=<n> | dup_pct=<pct>% | imbalance_ratio=<ratio>`

### Findings
| Severity | Code | Split | Location | Evidence | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Preserve raw splits**: keep original files immutable; write cleaned outputs to a new versioned path.
2. **Resolve critical blockers**: fix malformed JSONL, empty labels/completions, and remove train/eval/test overlaps.
3. **Rebalance & deduplicate**: address duplicate rate or class imbalance above thresholds with documented justification.
4. **Re-verify**: re-run `scripts/audit_ml_dataset.py` without `--dry-run` before launching training.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified near-duplicate risks, or missing splits.
```

## Gotchas

- Exact hash matching misses near-duplicates (paraphrases, minor punctuation tweaks, template variants); note that gap explicitly when reporting `CLEAN`.
- Removing leaked samples from `train` instead of `test` changes benchmark integrity differently; always document which side is adjusted and freeze `test` whenever possible.
- Deduplicating aggressively on short generic prompts (such as `"Summarize:"`) without including the input context can discard distinct valid examples.
- Extreme class imbalance in binary classification can hide behind high accuracy; pair ratio findings with macro-F1 or stratified sampling guidance.
