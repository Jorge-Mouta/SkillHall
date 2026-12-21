# ML Dataset Hygiene Rules

Reference taxonomy, schema expectations, hashing normalization rules, and remediation guidance for `ml-dataset-hygiene-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Split Leakage Detection](#split-leakage-detection)
- [Supported JSONL and CSV Schemas](#supported-jsonl-and-csv-schemas)
- [Duplicate and Class Imbalance Thresholds](#duplicate-and-class-imbalance-thresholds)
- [Safe Remediation Decision Tree](#safe-remediation-decision-tree)

## Severity Taxonomy

| Severity | Defect Code | Definition | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `SPLIT_LEAKAGE` | Exact normalized text or prompt SHA-256 hash appears in both `train` and `val`/`eval` or `test`. | Block training and evaluation until overlaps are separated and re-audited. |
| `CRITICAL` | `EMPTY_LABEL_OR_COMPLETION` | Missing, `null`, empty, or whitespace-only target label, completion, or assistant message content. | Exclude or repair affected rows in a new versioned split before training. |
| `CRITICAL` | `MALFORMED_JSONL` | Invalid JSON syntax, non-object JSONL row, or structurally invalid chat `messages` entry. | Fix serializer or quarantine offending line numbers; never train through silent skips. |
| `CRITICAL` | `EMPTY_SPLIT_FILE` | A discovered or explicitly supplied split file contains zero data records. | Stop pipeline and verify export step. |
| `MODERATE` | `DUPLICATE_TRAINING_RECORDS` | Repeated normalized training inputs exceed `--max-dup-pct` (default `2.0%`). | Deduplicate intentionally or document weighted upsampling. |
| `MODERATE` | `CLASS_IMBALANCE` | Discrete class ratio `max_count / min_count` exceeds `--max-imbalance` (default `10.0`). | Apply stratified splitting, resampling, or class-weighted loss. |
| `MINOR` | `MISSING_EVAL_SPLIT` | Only `train` was supplied; no `val`/`eval`/`test` split exists to test for leakage. | Add a held-out evaluation split before running model selection. |

Never downgrade split leakage or malformed target rows into `MINOR` warnings. Use `MODERATE` for statistical skew or duplication that degrades generalization without breaking parser validity.

## Split Leakage Detection

### Normalization Pipeline

Before hashing each sample for exact overlap checks:

1. Extract the canonical prompt/input string:
   - **Chat JSONL (`messages`)**: concatenate `content` of all non-`assistant` messages (or all messages if none are marked `assistant`) separated by single spaces.
   - **Instruction JSONL**: combine recognized prompt fields (`instruction`, `prompt`, `input`, `question`, `query`, `text`) in deterministic order separated by single spaces.
   - **CSV classification table**: use the recognized text column (`text`, `prompt`, `input`, `question`, `instruction`, `query`, `content`, `sentence`, `document`), or fall back to joining all non-label columns.
2. Normalize text:
   - Lowercase.
   - Strip leading and trailing whitespace.
   - Collapse internal whitespace runs (`\s+`) to a single ASCII space.
3. Compute the UTF-8 SHA-256 digest and compare sets: `train` hashes intersected with `val`/`eval` and `train` hashes intersected with `test`.

### Scope Limitations

- Exact hash matching detects verbatim and whitespace/case-normalized duplicates only.
- It does **not** detect semantic paraphrases, templated prompt overlap, or entity-group leakage (for example, same patient/user/document appearing in multiple splits). Flag those as unverified residual risks when reporting results.

## Supported JSONL and CSV Schemas

### Chat JSONL (`messages`)

- Top-level JSON value on each non-empty line must be an object containing a non-empty `messages` list.
- Every element in `messages` must be an object with string `role` and `content` fields.
- At least one message with `role == "assistant"` must exist and contain non-whitespace `content`; otherwise emit `EMPTY_LABEL_OR_COMPLETION`.

### Instruction / Prompt-Completion JSONL

- Top-level JSON value must be an object.
- Recognized prompt/input keys: `prompt`, `instruction`, `input`, `question`, `query`, `text`.
- Recognized target/label keys: `completion`, `response`, `output`, `answer`, `chosen`, `label`, `target`, `class`, `category`, `sentiment`, `intent`.
- If a recognized target key exists and its value is `None`, empty string, or whitespace-only, emit `EMPTY_LABEL_OR_COMPLETION`.
- If no recognized target key exists on a row, emit `EMPTY_LABEL_OR_COMPLETION`.

### CSV Classification Tables

- Must contain a header row and at least one data row.
- Recognized label columns: `label`, `target`, `class`, `category`, `sentiment`, `intent`, `y`.
- If no recognized label column name matches and the table has at least two columns, fall back to the final column and note the assumption.
- Any row with an empty, whitespace-only, or sentinel null (`null`, `none`, `nan`, `n/a`) target cell emits `EMPTY_LABEL_OR_COMPLETION`.

## Duplicate and Class Imbalance Thresholds

### Duplicate Rate (`--max-dup-pct`)

- Default: `2.0%` of valid `train` records.
- Formula: `duplicate_records = valid_train_rows - unique_train_hashes`; `dup_pct = (duplicate_records / valid_train_rows) * 100`.
- Deliberate oversampling of rare classes should be documented in the remediation note rather than silently bypassing the check.

### Class Imbalance Ratio (`--max-imbalance`)

- Default: `10.0` (10:1 largest class to smallest class).
- Evaluated only when the target field behaves as discrete labels (`2 <= unique_labels <= 100` and `unique_labels < 0.5 * total_labeled_rows`, or when the column/key name is explicitly a discrete label key such as `label`, `target`, `class`, `category`, `sentiment`, `intent`, `y` with `>= 2` unique values).
- Free-form generative completions (fine-tuning answers) are excluded from class-ratio calculation so natural text diversity does not trigger false positives.

## Safe Remediation Decision Tree

1. **Preserve raw data**: Never overwrite source `train`/`val`/`test` files in place. Create a versioned output folder (for example, `dataset_v2/`).
2. **Fix structural failures first**: Repair JSON serialization errors and drop or backfill rows with missing labels/completions. Log every excluded line number.
3. **Eliminate split leakage**:
   - Prefer keeping the frozen `test` benchmark intact and removing overlapping records from `train` when evaluating against a published benchmark.
   - If rebuilding all splits from scratch, deduplicate on normalized input (or group key) first, then apply stratified random splitting.
4. **Control duplicates**: Deduplicate exact repeats in `train` or justify intentional upsampling with exact class weights.
5. **Rebalance carefully**: For severe imbalance (`> 10:1`), prefer stratified splits, class-weighted loss, or targeted data collection over naive random oversampling (which inflates duplicate rate).
6. **Re-audit strictly**: Run `scripts/audit_ml_dataset.py <cleaned-dir> --format json` without `--dry-run` and require exit code `0` (`critical=0`) before starting training.
