---
name: training-serving-parity-auditor
description: "Use when auditing explicitly normalized training and serving feature contracts and independent paired caller fixture outputs for feature-vector parity. Do not use for dataset or schema duplication review, model accuracy or fairness evaluation, distribution-skew estimation, executing models or transforms, or auditing non-feature label semantics."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: data
  tags: "training-serving-parity, feature-contract, feature-vector, caller-fixtures, data, verification"
  status: "VERIFIED"
---

# Training-Serving Parity Auditor

Scope note: `VERIFIED` is a legacy catalog label only. This package is Layer 1 only: static contract and supplied-fixture rule checks. Empirical Gate 7 evaluation is deferred; no empirical tests were executed. The script does not execute models or transforms and does not certify accuracy, fairness, distribution skew, or dataset/schema duplication.

## Inputs and capability contract

- `read_target`: read exactly one caller-supplied UTF-8 JSON file from `--input`; no network, environment, shell, or extra reads.
- `check_ref`: consult the cited primary references and applicable version-specific documentation.
- `run_verifier`: run `scripts/audit.py --input <path> --format json` (add `--dry-run` for a side-effect-free report; output is identical because the verifier is read-only).
- `verify_state`: accept `PASS` only with a non-empty feature contract, at least one compared paired fixture, distinct caller IDs, explicit finite non-negative tolerance, and no findings. Missing paired evidence yields `WARN` with `paired_evidence_missing` (unknown), never a vacuous pass.
- `emit_report`: emit exactly one JSON object with `status` in `PASS|FAIL|WARN|ERROR` and `findings` as an array of `{kind, record}` objects. Exit 0 for `PASS`/`WARN`, 1 for `FAIL`, 2 for `ERROR`.

Input JSON is specified in `references/contract.md`: top-level `training_contract`, `serving_contract`, `training_only_labels` (optional), `numeric_tolerance`, and `paired_fixtures`. Each feature has ordered `name`, `dtype`, `default`, `category_map`, and `transform_params`. Each pair has training and serving `caller` IDs plus positional `feature_vector` values; training `labels` are separate.

## Procedure

1. `read_target` the JSON and validate types and required fields. Missing or malformed schema, unsupported dtype, missing/non-finite/negative tolerance, or unreadable input is `ERROR` / exit 2. Do not infer absent values.
2. Compare ordered feature contracts: names/order, dtype, default, category map, and transform parameters. A declared training-only label must not appear in either feature contract; training labels are allowed only in the separate training `labels` object.
3. Compare each paired fixture by feature position. Bools are type-sensitive and compared exactly; strings and categories are exact; numeric features use absolute difference against the supplied finite tolerance. Flag positional mismatches consistent with reordering, length/type mismatches, category changes, tolerance violations, and label misuse.
4. If `paired_fixtures` is empty or a pair lacks a side, emit `WARN` with `paired_evidence_missing`; parity is unknown. If caller IDs are equal, parity is not certified (`caller_independence_unverified`).
5. Reference grounding: preprocessing fitted for training must be the same fitted preprocessing reused in test and production, not refit on test (https://scikit-learn.org/stable/common_pitfalls.html); environment-specific labels can legitimately differ, so keep labels out of feature-vector comparison (https://www.tensorflow.org/tfx/guide/tfdv); identical transformation logic and parameters must be used in training and serving (https://www.tensorflow.org/tfx/guide/tft_bestpractices).

## STOP and escalation

STOP and return `ERROR` for malformed/unreadable input, non-finite or missing tolerance, or unsupported types. STOP and return `WARN` when paired evidence is absent; do not claim parity. Return `FAIL` on confirmed contract or fixture mismatches. Escalate to a human when asked to authenticate real callers, execute arbitrary transformation/model code, estimate skew/accuracy/fairness, or audit datasets/schemas; those are out of scope.

## Output contract

Report the verifier result and separately assess actual caller provenance and runtime readiness. Findings use stable kinds: `contract_feature_order_mismatch`, `contract_dtype_mismatch`, `contract_default_mismatch`, `contract_category_map_mismatch`, `contract_transform_params_mismatch`, `training_only_label_in_feature_contract`, `vector_length_mismatch`, `value_type_mismatch`, `reordered_vector`, `boolean_value_mismatch`, `category_value_mismatch`, `nonnumeric_value_mismatch`, `tolerance_violation`, `paired_evidence_missing`, `caller_independence_unverified`, `undeclared_training_label`, `serving_label_present`, `insufficient_feature_contract`, and `malformed_input` for `ERROR`. Fixtures are `fixtures/cases.json`, `fixtures/trigger-suite.json`, and `fixtures/eval-suite.json`.

Mechanical scope: only declared normalized JSON and supplied fixture values are checked. The verifier cannot prove normalization correctness, caller authenticity or independence beyond IDs, label semantics, actual transform behavior, distributions, accuracy, or fairness. No network/env reads, exec/subprocess, or file writes occur; `--dry-run` changes no state.

## Degraded-mode fallback

If Python or `scripts/audit.py` cannot run, do not fabricate `PASS`. Report [UNVERIFIED-LOCAL-RUN], list unchecked rules and mark parity unknown; do not invent an execution exit code. If only some paired evidence is available, report `WARN` with `paired_evidence_missing` and the checked subset.
