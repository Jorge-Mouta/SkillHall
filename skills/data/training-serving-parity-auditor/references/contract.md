# Contract: training-serving-parity-auditor

## Verifier
- Path: `scripts/audit.py`
- Command: `python scripts/audit.py --input <file.json> --format json [--dry-run]`
- Stdlib only; read-only; no network, environment reads, exec/subprocess, or file writes. `--dry-run` emits the same report and changes nothing.
- Output is one JSON object with `status` in `PASS|WARN|FAIL|ERROR` and `findings` as an array of objects with stable `kind` and `record`. Exit 0 for `PASS`/`WARN`, 1 for `FAIL`, 2 for `ERROR`.
- Fixtures: `fixtures/cases.json`, `fixtures/trigger-suite.json`, `fixtures/eval-suite.json`.

## Input JSON
Top-level object; required fields are `training_contract`, `serving_contract`, `numeric_tolerance`, and `paired_fixtures`; `training_only_labels` is optional and defaults to `[]`.
- Contracts: each has `features`, an ordered array. Each feature requires:
  - `name`: non-empty unique string.
  - `dtype`: one of `bool`, `int64`, `float64`, `string`, `category`.
  - `default`: JSON scalar matching dtype or null; null is an explicit no-default value and compares equal only to null.
  - `category_map`: null unless dtype is `category`; otherwise object mapping string keys to string or int values (not bool). Compared deeply with key order ignored.
  - `transform_params`: JSON object; compared deeply, type-sensitively, key order ignored.
- `training_only_labels`: unique non-empty strings. Declared labels may appear only as keys of training fixture `labels`; never as feature names and never in a feature vector.
- `numeric_tolerance`: required finite number (not bool), >= 0. Absolute tolerance for numeric values. Missing, string, negative, NaN, or Infinity is `ERROR`.
- `paired_fixtures`: array; may be empty, which yields `WARN` `paired_evidence_missing`. Each pair requires unique non-empty `id`, and `training`/`serving` sides with non-empty distinct `caller` and positional `feature_vector`; `labels` is optional object (training only; serving must be empty). A missing or null side yields `WARN` `paired_evidence_missing`.
- Value types in vectors: `bool` accepts only JSON bool; `int64` signed 64-bit integer not bool; `float64` finite int/float not bool; `string` only string; `category` string or int not bool. Null is invalid in vectors. Labels values are scalars and are not compared.

## Rules and status
1. Validate schema and types. Any violation or unreadable input is `ERROR` with `malformed_input`, exit 2. No vacuous pass: `PASS` requires at least one feature, at least one paired fixture, distinct caller IDs, and no findings.
2. Declared training-only labels overlapping feature names fail with `training_only_label_in_feature_contract`. Two empty feature contracts yield `WARN` `insufficient_feature_contract`.
3. Compare ordered feature names. If different, fail `contract_feature_order_mismatch` and skip deeper contract/fixture value checks. Otherwise compare dtype, default, category map, and transform parameters with strict equality (bools distinct from numbers; numeric int/float equal by value; dict key order ignored).
4. For each pair: length mismatch fails `vector_length_mismatch`; dtype mismatch fails `value_type_mismatch`; equal caller IDs warn `caller_independence_unverified`; undeclared training labels fail `undeclared_training_label`; non-empty serving labels fail `serving_label_present`.
5. For type-valid vectors of equal length, a mismatch beyond positional tolerance with the same multiset is consistent with reordering and fails `reordered_vector` and suppresses positional findings for that pair. Otherwise compare positionally: bool exact (`boolean_value_mismatch`), category exact (`category_value_mismatch`), string exact (`nonnumeric_value_mismatch`), numeric absolute difference <= tolerance or fail `tolerance_violation`.
6. Precedence is `ERROR` > `FAIL` > `WARN` > `PASS`. `FAIL` if any non-warning finding; else `WARN` if any warning; else `PASS`.

## Stable kinds
- Contract: `contract_feature_order_mismatch`, `contract_dtype_mismatch`, `contract_default_mismatch`, `contract_category_map_mismatch`, `contract_transform_params_mismatch`, `training_only_label_in_feature_contract`.
- Fixture: `vector_length_mismatch`, `value_type_mismatch`, `reordered_vector`, `boolean_value_mismatch`, `category_value_mismatch`, `nonnumeric_value_mismatch`, `tolerance_violation`, `undeclared_training_label`, `serving_label_present`.
- Warnings: `paired_evidence_missing`, `caller_independence_unverified`, `insufficient_feature_contract`.
- Error: `malformed_input`. Manual fallback only: `verifier_unavailable`.

## References and mechanical limits
Paraphrased primary references: reuse consistent fitted preprocessing from training in test and production rather than fitting on test (https://scikit-learn.org/stable/common_pitfalls.html); training-serving skew handling allows legitimate environment-specific labels, so exclude declared training-only labels from feature vectors (https://www.tensorflow.org/tfx/guide/tfdv); serving must apply the same transformation logic and parameters as training (https://www.tensorflow.org/tfx/guide/tft_bestpractices).

Only declared normalized JSON and supplied fixtures are mechanically checked. The verifier does not execute arbitrary models or transforms, authenticate real callers, infer absent evidence, estimate distribution skew, or claim accuracy/fairness; it is not a dataset or schema duplication audit.
