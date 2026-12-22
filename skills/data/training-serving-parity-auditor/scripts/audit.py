#!/usr/bin/env python3
import argparse
import json
import math
import sys
from collections import Counter

SUPPORTED_DTYPES = ('bool', 'int64', 'float64', 'string', 'category')
WARN_KINDS = {'paired_evidence_missing', 'caller_independence_unverified', 'insufficient_feature_contract'}


class InputError(Exception):
    pass


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_finite_number(value):
    if not is_number(value):
        return False
    if isinstance(value, int):
        return True
    return math.isfinite(value)


def json_type(value):
    if isinstance(value, bool):
        return 'boolean'
    if isinstance(value, int):
        return 'integer'
    if isinstance(value, float):
        return 'number'
    if isinstance(value, str):
        return 'string'
    if value is None:
        return 'null'
    if isinstance(value, list):
        return 'array'
    if isinstance(value, dict):
        return 'object'
    return type(value).__name__


def matches_dtype(value, dtype):
    if dtype == 'bool':
        return isinstance(value, bool)
    if dtype == 'int64':
        return isinstance(value, int) and not isinstance(value, bool) and -(2 ** 63) <= value < 2 ** 63
    if dtype == 'float64':
        return is_finite_number(value)
    if dtype == 'string':
        return isinstance(value, str)
    if dtype == 'category':
        return isinstance(value, str) or (isinstance(value, int) and not isinstance(value, bool))
    return False


def matches_default(value, dtype):
    if value is None:
        return True
    return matches_dtype(value, dtype)


def strict_equal(left, right):
    if left is None or right is None:
        return left is None and right is None
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    if is_number(left) and is_number(right):
        return left == right
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        if set(left.keys()) != set(right.keys()):
            return False
        return all(strict_equal(left[key], right[key]) for key in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(strict_equal(a, b) for a, b in zip(left, right))
    return left == right


def ensure_finite_json(value):
    if isinstance(value, float) and not math.isfinite(value):
        raise InputError('non-finite number in input')
    if isinstance(value, dict):
        for item in value.values():
            ensure_finite_json(item)
    elif isinstance(value, list):
        for item in value:
            ensure_finite_json(item)


def reject_constant(token):
    raise ValueError('non-finite JSON constant: ' + token)


def validate_features(contract, role):
    if not isinstance(contract, dict):
        raise InputError(role + ' must be an object')
    features = contract.get('features')
    if not isinstance(features, list):
        raise InputError(role + '.features must be an array')
    seen_names = set()
    for index, feature in enumerate(features):
        if not isinstance(feature, dict):
            raise InputError(role + '.features[' + str(index) + '] must be an object')
        for key in ('name', 'dtype', 'default', 'category_map', 'transform_params'):
            if key not in feature:
                raise InputError(role + '.features[' + str(index) + '] missing ' + key)
        name = feature['name']
        dtype = feature['dtype']
        category_map = feature['category_map']
        transform_params = feature['transform_params']
        if not isinstance(name, str) or not name:
            raise InputError(role + ' feature name must be a non-empty string')
        if name in seen_names:
            raise InputError(role + ' duplicate feature name: ' + name)
        seen_names.add(name)
        if dtype not in SUPPORTED_DTYPES:
            raise InputError(role + ' unsupported dtype: ' + str(dtype))
        if not matches_default(feature['default'], dtype):
            raise InputError(role + ' feature ' + name + ' default does not match dtype')
        if dtype != 'category' and category_map is not None:
            raise InputError(role + ' feature ' + name + ' non-category category_map must be null')
        if category_map is not None:
            if not isinstance(category_map, dict):
                raise InputError(role + ' feature ' + name + ' category_map must be object or null')
            for key, value in category_map.items():
                if not isinstance(key, str):
                    raise InputError(role + ' category_map keys must be strings')
                if not (isinstance(value, str) or (isinstance(value, int) and not isinstance(value, bool))):
                    raise InputError(role + ' category_map values must be string or int')
        if not isinstance(transform_params, dict):
            raise InputError(role + ' feature ' + name + ' transform_params must be an object')
    return features


def numeric_check(left, right, tolerance):
    if left == right:
        return True, 0.0
    try:
        difference = abs(left - right)
    except OverflowError:
        return False, None
    if isinstance(difference, float) and not math.isfinite(difference):
        return False, None
    try:
        within = difference <= tolerance
    except OverflowError:
        within = False
    if isinstance(difference, int):
        out = difference
    else:
        out = difference if math.isfinite(difference) else None
    return within, out


def vector_tokens(values):
    tokens = []
    for value in values:
        if isinstance(value, bool):
            tokens.append(('bool', value))
        elif is_number(value):
            tokens.append(('number', value))
        elif isinstance(value, str):
            tokens.append(('string', value))
        else:
            tokens.append(('other', repr(value)))
    return tokens


def audit(data):
    if not isinstance(data, dict):
        raise InputError('top-level JSON must be an object')
    for key in ('training_contract', 'serving_contract', 'numeric_tolerance', 'paired_fixtures'):
        if key not in data:
            raise InputError('missing top-level field: ' + key)
    training_features = validate_features(data['training_contract'], 'training_contract')
    serving_features = validate_features(data['serving_contract'], 'serving_contract')
    tolerance = data['numeric_tolerance']
    if not is_finite_number(tolerance) or tolerance < 0:
        raise InputError('numeric_tolerance must be a finite non-negative number')
    labels_value = data.get('training_only_labels', [])
    if not isinstance(labels_value, list):
        raise InputError('training_only_labels must be an array')
    declared_labels = []
    seen_labels = set()
    for label in labels_value:
        if not isinstance(label, str) or not label:
            raise InputError('training_only_labels entries must be non-empty strings')
        if label in seen_labels:
            raise InputError('duplicate training_only_label: ' + label)
        seen_labels.add(label)
        declared_labels.append(label)
    pairs = data['paired_fixtures']
    if not isinstance(pairs, list):
        raise InputError('paired_fixtures must be an array')

    findings = []

    def add(kind, **record):
        findings.append({'kind': kind, 'record': record})

    training_names = [feature['name'] for feature in training_features]
    serving_names = [feature['name'] for feature in serving_features]
    for label in declared_labels:
        sides = []
        if label in training_names:
            sides.append('training')
        if label in serving_names:
            sides.append('serving')
        if sides:
            add('training_only_label_in_feature_contract', label=label, sides=sides)

    if not training_features and not serving_features:
        add('insufficient_feature_contract', reason='both feature contracts are empty')

    order_matches = training_names == serving_names
    if not order_matches:
        add('contract_feature_order_mismatch', training_names=training_names, serving_names=serving_names)
    else:
        for training_feature, serving_feature in zip(training_features, serving_features):
            name = training_feature['name']
            if training_feature['dtype'] != serving_feature['dtype']:
                add('contract_dtype_mismatch', feature=name, training_dtype=training_feature['dtype'], serving_dtype=serving_feature['dtype'])
            if not strict_equal(training_feature['default'], serving_feature['default']):
                add('contract_default_mismatch', feature=name, training_default=training_feature['default'], serving_default=serving_feature['default'])
            if not strict_equal(training_feature['category_map'], serving_feature['category_map']):
                add('contract_category_map_mismatch', feature=name, training_category_map=training_feature['category_map'], serving_category_map=serving_feature['category_map'])
            if not strict_equal(training_feature['transform_params'], serving_feature['transform_params']):
                add('contract_transform_params_mismatch', feature=name, training_transform_params=training_feature['transform_params'], serving_transform_params=serving_feature['transform_params'])

    seen_fixture_ids = set()
    if not pairs:
        add('paired_evidence_missing', reason='no_paired_fixtures')
    for pair in pairs:
        if not isinstance(pair, dict):
            raise InputError('paired fixture must be an object')
        fixture_id = pair.get('id')
        if not isinstance(fixture_id, str) or not fixture_id:
            raise InputError('paired fixture id must be a non-empty string')
        if fixture_id in seen_fixture_ids:
            raise InputError('duplicate paired fixture id: ' + fixture_id)
        seen_fixture_ids.add(fixture_id)
        training_side = pair.get('training')
        serving_side = pair.get('serving')
        if training_side is None or serving_side is None:
            missing = []
            if training_side is None:
                missing.append('training')
            if serving_side is None:
                missing.append('serving')
            add('paired_evidence_missing', fixture=fixture_id, missing_sides=missing)
            continue
        if not isinstance(training_side, dict) or not isinstance(serving_side, dict):
            raise InputError('paired fixture sides must be objects: ' + fixture_id)
        sides_for_validation = (('training', training_side), ('serving', serving_side))
        for side_name, side in sides_for_validation:
            caller = side.get('caller')
            if not isinstance(caller, str) or not caller.strip():
                raise InputError(fixture_id + ' ' + side_name + ' caller must be a non-empty string')
            vector = side.get('feature_vector')
            if not isinstance(vector, list):
                raise InputError(fixture_id + ' ' + side_name + ' feature_vector must be an array')
            if 'labels' in side and not isinstance(side['labels'], dict):
                raise InputError(fixture_id + ' ' + side_name + ' labels must be an object')
        if training_side['caller'] == serving_side['caller']:
            add('caller_independence_unverified', fixture=fixture_id, caller=training_side['caller'])

        training_labels = training_side.get('labels', {})
        serving_labels = serving_side.get('labels', {})
        for label in training_labels:
            if label not in seen_labels:
                add('undeclared_training_label', fixture=fixture_id, label=label)
        if serving_labels:
            add('serving_label_present', fixture=fixture_id, labels=sorted(serving_labels.keys()))

        training_vector = training_side['feature_vector']
        serving_vector = serving_side['feature_vector']
        if len(training_vector) != len(training_features) or len(serving_vector) != len(serving_features):
            add('vector_length_mismatch', fixture=fixture_id, expected_training=len(training_features), expected_serving=len(serving_features), actual_training=len(training_vector), actual_serving=len(serving_vector))
            continue
        types_valid = True
        for side_name, side, vector, features in (('training', training_side, training_vector, training_features), ('serving', serving_side, serving_vector, serving_features)):
            for index, (value, feature) in enumerate(zip(vector, features)):
                if not matches_dtype(value, feature['dtype']):
                    add('value_type_mismatch', fixture=fixture_id, side=side_name, feature=feature['name'], expected_dtype=feature['dtype'], actual_type=json_type(value), actual_value=value)
                    types_valid = False
        if not order_matches or not types_valid:
            continue
        training_tokens = vector_tokens(training_vector)
        serving_tokens = vector_tokens(serving_vector)
        positional_mismatch = any(
            not numeric_check(left, right, tolerance)[0]
            if feature['dtype'] in ('int64', 'float64') else not strict_equal(left, right)
            for left, right, feature in zip(training_vector, serving_vector, training_features)
        )
        if positional_mismatch and training_tokens != serving_tokens and Counter(training_tokens) == Counter(serving_tokens):
            add('reordered_vector', fixture=fixture_id, features=training_names, training_vector=training_vector, serving_vector=serving_vector)
            continue
        for index, feature in enumerate(training_features):
            left = training_vector[index]
            right = serving_vector[index]
            dtype = feature['dtype']
            if dtype == 'bool':
                if left != right:
                    add('boolean_value_mismatch', fixture=fixture_id, feature=feature['name'], training_value=left, serving_value=right)
            elif dtype == 'category':
                if not strict_equal(left, right):
                    add('category_value_mismatch', fixture=fixture_id, feature=feature['name'], training_value=left, serving_value=right)
            elif dtype == 'string':
                if left != right:
                    add('nonnumeric_value_mismatch', fixture=fixture_id, feature=feature['name'], training_value=left, serving_value=right)
            else:
                within, difference = numeric_check(left, right, tolerance)
                if not within:
                    add('tolerance_violation', fixture=fixture_id, feature=feature['name'], training_value=left, serving_value=right, tolerance=tolerance, absolute_difference=difference)

    if any(finding['kind'] not in WARN_KINDS for finding in findings):
        status = 'FAIL'
    elif findings:
        status = 'WARN'
    else:
        status = 'PASS'
    return {'status': status, 'findings': findings}


def emit(result, exit_code):
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
    return exit_code


def emit_error(code, message):
    return emit({'status': 'ERROR', 'findings': [{'kind': 'malformed_input', 'record': {'code': code, 'message': message}}]}, 2)


def main():
    parser = argparse.ArgumentParser(description='Read-only training-serving parity auditor')
    parser.add_argument('--input', required=True)
    parser.add_argument('--format', choices=('json',), default='json')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    _ = args.dry_run
    try:
        with open(args.input, 'r', encoding='utf-8') as handle:
            text = handle.read()
    except OSError as exc:
        return emit_error('input_unreadable', str(exc))
    try:
        data = json.loads(text, parse_constant=reject_constant)
    except (json.JSONDecodeError, ValueError) as exc:
        return emit_error('invalid_json', str(exc))
    try:
        ensure_finite_json(data)
        result = audit(data)
    except InputError as exc:
        return emit_error('malformed_input', str(exc))
    exit_code = 0 if result['status'] in ('PASS', 'WARN') else 1
    return emit(result, exit_code)


if __name__ == '__main__':
    raise SystemExit(main())
