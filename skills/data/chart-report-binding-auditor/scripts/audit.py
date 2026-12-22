#!/usr/bin/env python3
'''Read-only chart/report binding auditor. Uses only supplied JSON evidence; no network, env, exec, subprocess, or file writes.'''
import argparse
import json
import sys

FIELD_TYPES = {'quantitative', 'ordinal', 'temporal', 'nominal', 'geojson'}
WARN_RULES = {'missing-evidence', 'schema-unavailable', 'unsupported-transform-unknown'}
MISSING = object()


class InputError(Exception):
    def __init__(self, path, message):
        Exception.__init__(self, message)
        self.path = path
        self.message = message


class JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def is_str(value):
    return isinstance(value, str) and value.strip() != ''


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def bad(path, message):
    raise InputError(path, message)


class Audit:
    def __init__(self):
        self.findings = []

    def add(self, rule, path, message, expected=MISSING, actual=MISSING):
        record = {'rule': rule, 'path': path, 'message': message}
        if expected is not MISSING:
            record['expected'] = expected
        if actual is not MISSING:
            record['actual'] = actual
        self.findings.append({'kind': rule, 'record': record})


def parse_field_list(value, path):
    if not isinstance(value, list) or len(value) == 0:
        bad(path, 'must be a non-empty array of field objects')
    fields = {}
    for index, item in enumerate(value):
        p = '%s[%d]' % (path, index)
        if not isinstance(item, dict):
            bad(p, 'field must be an object')
        name = item.get('name')
        if not is_str(name):
            bad(p + '.name', 'must be a non-empty string')
        if name in fields:
            bad(p + '.name', 'duplicate field name')
        ftype = item.get('type')
        if ftype not in FIELD_TYPES:
            bad(p + '.type', 'must be one of ' + ', '.join(sorted(FIELD_TYPES)))
        if 'unit' in item and item['unit'] is not None and not is_str(item['unit']):
            bad(p + '.unit', 'must be a non-empty string or null')
        if 'aggregation' in item and item['aggregation'] is not None and not is_str(item['aggregation']):
            bad(p + '.aggregation', 'must be a non-empty string or null')
        if 'time_grain' in item and item['time_grain'] is not None and not is_str(item['time_grain']):
            bad(p + '.time_grain', 'must be a non-empty string or null')
        if 'calculated' in item and not isinstance(item['calculated'], bool):
            bad(p + '.calculated', 'must be a boolean')
        fields[name] = item
    return fields


def parse_string_list(value, path):
    if not isinstance(value, list) or len(value) == 0:
        bad(path, 'must be a non-empty array of strings')
    out = []
    seen = set()
    for index, item in enumerate(value):
        p = '%s[%d]' % (path, index)
        if not is_str(item):
            bad(p, 'must be a non-empty string')
        if item in seen:
            bad(p, 'duplicate entry')
        seen.add(item)
        out.append(item)
    return out


def parse_units(value, path):
    if not isinstance(value, dict):
        bad(path, 'must be an object mapping field names to unit strings or null')
    out = {}
    for key, unit in value.items():
        if not is_str(key):
            bad(path, 'keys must be non-empty field names')
        if unit is not None and not is_str(unit):
            bad(path + '.' + key, 'must be a non-empty string or null')
        out[key] = unit
    return out


def parse_filters(value, path):
    if not isinstance(value, list):
        bad(path, 'must be an array of filter objects')
    normalized = []
    for index, item in enumerate(value):
        p = '%s[%d]' % (path, index)
        if not isinstance(item, dict):
            bad(p, 'filter must be an object')
        field = item.get('field')
        op = item.get('op')
        if not is_str(field):
            bad(p + '.field', 'must be a non-empty string')
        if not is_str(op):
            bad(p + '.op', 'must be a non-empty string')
        op_lower = op.lower()
        if 'value' not in item and op_lower not in ('is_null', 'not_null'):
            bad(p + '.value', 'is required for filter op ' + op_lower)
        norm = {'field': field, 'op': op_lower}
        if 'value' in item:
            val = item['value']
            if op_lower in ('in', 'not_in'):
                if not isinstance(val, list):
                    bad(p + '.value', 'must be an array for op ' + op_lower)
                val = sorted(val, key=canon)
            norm['value'] = val
        extras = {k: item[k] for k in item if k not in ('field', 'op', 'value')}
        if extras:
            norm['extra'] = extras
        normalized.append(norm)
    return sorted(normalized, key=canon)


def parse_transforms(value, path, audit):
    if not isinstance(value, list):
        bad(path, 'must be an array of transform objects')
    supported = []
    for index, item in enumerate(value):
        p = '%s[%d]' % (path, index)
        if not isinstance(item, dict):
            bad(p, 'transform must be an object')
        op = item.get('op')
        if not is_str(op):
            bad(p + '.op', 'must be a non-empty string')
        if op.lower() == 'timeunit':
            field = item.get('field')
            unit = item.get('value')
            if not is_str(field):
                bad(p + '.field', 'must be a non-empty string for timeUnit')
            if not is_str(unit):
                bad(p + '.value', 'must be a non-empty string for timeUnit')
            norm = {'op': 'timeUnit', 'field': field, 'value': unit}
            extras = {k: item[k] for k in item if k not in ('op', 'field', 'value')}
            if extras:
                norm['extra'] = extras
            supported.append(norm)
        else:
            audit.add('unsupported-transform-unknown', p + '.op', 'Transform op %r is not modeled; its semantic effect is unknown.' % op, expected='supported simple transform', actual=op)
    return sorted(supported, key=canon)


def parse_encoding(value, path):
    if not isinstance(value, dict) or len(value) == 0:
        bad(path, 'must be a non-empty object of encoding channels')
    out = {}
    for channel, spec in value.items():
        if not is_str(channel):
            bad(path, 'channel names must be non-empty strings')
        p = path + '.' + channel
        if not isinstance(spec, dict):
            bad(p, 'channel binding must be an object')
        field = spec.get('field')
        if not is_str(field):
            bad(p + '.field', 'must be a non-empty string')
        if 'type' in spec and spec['type'] not in FIELD_TYPES:
            bad(p + '.type', 'must be one of ' + ', '.join(sorted(FIELD_TYPES)))
        if 'aggregation' in spec and spec['aggregation'] is not None and not is_str(spec['aggregation']):
            bad(p + '.aggregation', 'must be a non-empty string or null')
        if 'timeUnit' in spec and not is_str(spec['timeUnit']):
            bad(p + '.timeUnit', 'must be a non-empty string')
        out[channel] = spec
    return out


def parse_calculated(value, path):
    if value is None:
        return None
    if not isinstance(value, dict):
        bad(path, 'must be an object')
    out = {}
    for name, entry in value.items():
        if not is_str(name):
            bad(path, 'keys must be non-empty field names')
        if not isinstance(entry, dict):
            bad(path + '.' + name, 'must be an object')
        for key in ('formula_ref', 'evidence'):
            if key in entry and entry[key] is not None and not is_str(entry[key]):
                bad(path + '.' + name + '.' + key, 'must be a non-empty string')
        out[name] = entry
    return out


def build_contract(data, audit):
    c = data.get('contract')
    if not isinstance(c, dict):
        bad('contract', 'must be an object')
    out = {}
    for key in ('metric_id', 'query_id'):
        if not is_str(c.get(key)):
            bad('contract.' + key, 'must be a non-empty string')
        out[key] = c[key]
    if 'output_schema' not in c:
        bad('contract.output_schema', 'is required')
    out['fields'] = parse_field_list(c['output_schema'], 'contract.output_schema')
    out['dimensions'] = None
    if 'dimensions' in c:
        dims = parse_string_list(c['dimensions'], 'contract.dimensions')
        unknown = [d for d in dims if d not in out['fields']]
        if unknown:
            bad('contract.dimensions', 'references unknown field(s): ' + ', '.join(unknown))
        out['dimensions'] = dims
    out['units'] = None
    if 'units' in c:
        units = parse_units(c['units'], 'contract.units')
        for name in units:
            if name not in out['fields']:
                bad('contract.units', 'contains unit for unknown field ' + repr(name))
        for name, field in out['fields'].items():
            if 'unit' in field and name in units and field['unit'] != units[name]:
                bad('contract.output_schema', 'field unit conflicts with contract.units for ' + repr(name))
        out['units'] = units
    out['time_grain'] = None
    if 'time_grain' in c:
        if not is_str(c['time_grain']):
            bad('contract.time_grain', 'must be a non-empty string')
        out['time_grain'] = c['time_grain']
    out['filters'] = None
    if 'filters' in c:
        out['filters'] = parse_filters(c['filters'], 'contract.filters')
    out['transforms'] = None
    if 'transforms' in c:
        out['transforms'] = parse_transforms(c['transforms'], 'contract.transforms', audit)
    out['calculated_fields'] = None
    if 'calculated_fields' in c:
        calcs = parse_calculated(c['calculated_fields'], 'contract.calculated_fields')
        for name in calcs or {}:
            if name not in out['fields']:
                bad('contract.calculated_fields', 'references unknown field ' + repr(name))
        out['calculated_fields'] = calcs
    return out


def build_binding(data, audit):
    b = data.get('binding')
    if not isinstance(b, dict):
        bad('binding', 'must be an object')
    out = {}
    for key in ('metric_id', 'query_id'):
        if not is_str(b.get(key)):
            bad('binding.' + key, 'must be a non-empty string')
        out[key] = b[key]
    out['schema_available'] = b.get('schema_available', MISSING)
    if out['schema_available'] is not MISSING and not isinstance(out['schema_available'], bool):
        bad('binding.schema_available', 'must be a boolean')
    out['fields'] = None
    if 'output_schema' in b:
        out['fields'] = parse_field_list(b['output_schema'], 'binding.output_schema')
    out['dimensions'] = None
    if 'dimensions' in b:
        out['dimensions'] = parse_string_list(b['dimensions'], 'binding.dimensions')
    out['units'] = None
    if 'units' in b:
        out['units'] = parse_units(b['units'], 'binding.units')
    out['time_grain'] = None
    if 'time_grain' in b:
        if not is_str(b['time_grain']):
            bad('binding.time_grain', 'must be a non-empty string')
        out['time_grain'] = b['time_grain']
    out['filters'] = None
    if 'filters' in b:
        out['filters'] = parse_filters(b['filters'], 'binding.filters')
    out['transforms'] = None
    if 'transforms' in b:
        out['transforms'] = parse_transforms(b['transforms'], 'binding.transforms', audit)
    out['encoding'] = None
    if 'encoding' in b:
        out['encoding'] = parse_encoding(b['encoding'], 'binding.encoding')
    out['calculated_fields'] = None
    if 'calculated_fields' in b:
        out['calculated_fields'] = parse_calculated(b['calculated_fields'], 'binding.calculated_fields')
    return out


def normalize_agg(value):
    if value is None:
        return 'none'
    text = value.strip().lower()
    return 'none' if text == 'none' else text


def audit_pair(contract, binding, audit):
    cfields = contract['fields']
    ccalc = contract['calculated_fields'] or {}
    bcalc = binding['calculated_fields'] or {}
    if contract['dimensions'] is None:
        audit.add('missing-evidence', 'contract.dimensions', 'Contract dimensions were not supplied.')
    if contract['units'] is None:
        audit.add('missing-evidence', 'contract.units', 'Contract unit map was not supplied.')
    else:
        for name in cfields:
            if name not in contract['units']:
                audit.add('missing-evidence', 'contract.units.' + name, 'No contract unit is recorded for field ' + repr(name) + '.')
    if contract['time_grain'] is None:
        audit.add('missing-evidence', 'contract.time_grain', 'Contract time grain was not supplied.')
    if contract['filters'] is None:
        audit.add('missing-evidence', 'contract.filters', 'Contract filter list was not supplied.')
    if contract['transforms'] is None:
        audit.add('missing-evidence', 'contract.transforms', 'Contract transform list was not supplied.')
    for name, cf in cfields.items():
        if cf.get('bin') is not None and cf.get('bin') is not False:
            audit.add('unsupported-transform-unknown', 'contract.output_schema.' + name + '.bin', 'Field bin is not modeled; its semantic effect is unknown.', expected='no unmodeled bin', actual=cf.get('bin'))
        if cf.get('calculated') is True:
            entry = ccalc.get(name)
            if not isinstance(entry, dict) or not is_str(entry.get('formula_ref')) or not is_str(entry.get('evidence')):
                audit.add('missing-evidence', 'contract.calculated_fields.' + name, 'Contract marks field calculated but does not declare formula_ref and evidence.', expected='formula_ref and evidence', actual='missing')
    for name, entry in ccalc.items():
        if not is_str(entry.get('formula_ref')):
            audit.add('missing-evidence', 'contract.calculated_fields.' + name + '.formula_ref', 'Calculated field lacks a formula reference.')
        if not is_str(entry.get('evidence')):
            audit.add('missing-evidence', 'contract.calculated_fields.' + name + '.evidence', 'Calculated field lacks contract evidence.')
    if binding['dimensions'] is None:
        audit.add('missing-evidence', 'binding.dimensions', 'Binding dimensions were not supplied.')
    if binding['units'] is None:
        audit.add('missing-evidence', 'binding.units', 'Binding unit map was not supplied.')
    if binding['time_grain'] is None:
        audit.add('missing-evidence', 'binding.time_grain', 'Binding time grain was not supplied.')
    if binding['filters'] is None:
        audit.add('missing-evidence', 'binding.filters', 'Binding filter list was not supplied.')
    if not binding['encoding']:
        audit.add('missing-evidence', 'binding.encoding', 'No displayed field mapping was supplied.')
    if binding['transforms'] is None:
        audit.add('missing-evidence', 'binding.transforms', 'Binding transform list was not supplied.')

    for key, label in (('metric_id', 'metric'), ('query_id', 'query')):
        if contract[key] != binding[key]:
            audit.add('identity-mismatch', 'binding.' + key, 'Binding ' + label + ' ID does not match the approved contract.', expected=contract[key], actual=binding[key])

    schema_checked = False
    bfields = None
    if binding['schema_available'] is False:
        audit.add('schema-unavailable', 'binding.schema_available', 'Binding declares output schema unavailable; schema-dependent checks were skipped.', expected='available output schema', actual=False)
    elif binding['fields'] is None:
        audit.add('missing-evidence', 'binding.output_schema', 'No exported output schema was supplied; field checks cannot pass.', expected='output schema', actual='missing')
    else:
        schema_checked = True
        bfields = binding['fields']
        for name in bfields:
            if name not in cfields:
                audit.add('unknown-field', 'binding.output_schema.' + name, 'Exported output field is not in the approved contract.', expected='contract output field', actual=name)
        for name in cfields:
            if name not in bfields:
                audit.add('missing-field', 'binding.output_schema.' + name, 'Approved contract field is absent from the exported output schema.', expected=name, actual='missing')
        for name, cf in cfields.items():
            if name in bfields and cf['type'] != bfields[name]['type']:
                audit.add('type-mismatch', 'binding.output_schema.' + name + '.type', 'Exported field type differs from the approved contract.', expected=cf['type'], actual=bfields[name]['type'])
        for name, bf in bfields.items():
            if bf.get('bin') is not None and bf.get('bin') is not False:
                audit.add('unsupported-transform-unknown', 'binding.output_schema.' + name + '.bin', 'Field bin is not modeled; its semantic effect is unknown.', expected='no unmodeled bin', actual=bf.get('bin'))

    if binding['units'] is not None:
        for name in binding['units']:
            if name not in cfields:
                audit.add('unknown-field', 'binding.units.' + name, 'Binding unit map names an unknown output field.', expected='contract output field', actual=name)
        for name in cfields:
            if name not in binding['units']:
                audit.add('missing-evidence', 'binding.units.' + name, 'No binding unit is recorded for field ' + repr(name) + '.')
    if contract['units'] is not None and binding['units'] is not None:
        for name, expected_unit in contract['units'].items():
            if name in binding['units'] and binding['units'][name] != expected_unit:
                audit.add('unit-mismatch', 'binding.units.' + name, 'Exported unit differs from the approved contract unit.', expected=expected_unit, actual=binding['units'][name])
    if schema_checked:
        for name, bf in bfields.items():
            if name not in cfields:
                continue
            cf = cfields[name]
            b_units = binding['units']
            if 'unit' in bf and b_units is not None and name in b_units and bf['unit'] != b_units[name]:
                audit.add('unit-mismatch', 'binding.output_schema.' + name + '.unit', 'Exported field unit conflicts with binding.units.', expected=b_units[name], actual=bf['unit'])
            expected_unit = MISSING
            if contract['units'] is not None and name in contract['units']:
                expected_unit = contract['units'][name]
            elif 'unit' in cf:
                expected_unit = cf['unit']
            actual_unit = MISSING
            if 'unit' in bf:
                actual_unit = bf['unit']
            elif b_units is not None and name in b_units:
                actual_unit = b_units[name]
            if expected_unit is not MISSING and actual_unit is not MISSING and expected_unit != actual_unit:
                audit.add('unit-mismatch', 'binding.output_schema.' + name + '.unit', 'Exported field unit differs from the approved contract unit.', expected=expected_unit, actual=actual_unit)

    if contract['dimensions'] is not None and binding['dimensions'] is not None:
        for dim in binding['dimensions']:
            if dim not in cfields:
                audit.add('unknown-field', 'binding.dimensions.' + dim, 'Binding dimension is not an approved output field.', expected='contract output field', actual=dim)
            elif bfields is not None and dim not in bfields:
                audit.add('unknown-field', 'binding.dimensions.' + dim, 'Binding dimension is absent from the exported output schema.', expected='exported output field', actual=dim)
        if set(contract['dimensions']) != set(binding['dimensions']):
            audit.add('dimension-mismatch', 'binding.dimensions', 'Binding dimension set differs from the approved contract.', expected=sorted(contract['dimensions']), actual=sorted(binding['dimensions']))

    if contract['time_grain'] is not None and binding['time_grain'] is not None and contract['time_grain'] != binding['time_grain']:
        audit.add('grain-mismatch', 'binding.time_grain', 'Binding time grain differs from the approved contract grain.', expected=contract['time_grain'], actual=binding['time_grain'])
    if schema_checked:
        for name, bf in bfields.items():
            if name not in cfields:
                continue
            cf = cfields[name]
            if cf['type'] != 'temporal' and 'time_grain' not in cf and 'time_grain' not in bf:
                continue
            expected_grain = cf.get('time_grain', contract['time_grain'])
            actual_grain = bf.get('time_grain', binding['time_grain'])
            if expected_grain is not None and actual_grain is not None and expected_grain != actual_grain:
                audit.add('grain-mismatch', 'binding.output_schema.' + name + '.time_grain', 'Exported field time grain differs from the approved contract.', expected=expected_grain, actual=actual_grain)
        for name, bf in bfields.items():
            if name not in cfields:
                continue
            expected_agg = normalize_agg(cfields[name].get('aggregation'))
            actual_agg = normalize_agg(bf.get('aggregation'))
            if expected_agg != actual_agg:
                audit.add('aggregation-mismatch', 'binding.output_schema.' + name + '.aggregation', 'Exported aggregation differs from the approved contract.', expected=expected_agg, actual=actual_agg)

    if contract['filters'] is not None and binding['filters'] is not None and contract['filters'] != binding['filters']:
        audit.add('filter-mismatch', 'binding.filters', 'Normalized binding filters differ from the approved contract filters.', expected=contract['filters'], actual=binding['filters'])
    if contract['transforms'] is not None and binding['transforms'] is not None and contract['transforms'] != binding['transforms']:
        audit.add('transform-mismatch', 'binding.transforms', 'Normalized supported binding transforms differ from the approved contract.', expected=contract['transforms'], actual=binding['transforms'])
    if binding['encoding'] is not None:
        for channel, spec in binding['encoding'].items():
            path = 'binding.encoding.' + channel
            if 'bin' in spec and spec['bin'] is not None and spec['bin'] is not False:
                audit.add('unsupported-transform-unknown', path + '.bin', 'Encoding bin is not modeled; its semantic effect is unknown.', expected='no unmodeled bin', actual=spec['bin'])
            field = spec['field']
            if field not in cfields:
                audit.add('unknown-field', path + '.field', 'Encoding references an unknown output field.', expected='contract output field', actual=field)
                continue
            if bfields is not None and field not in bfields:
                audit.add('unknown-field', path + '.field', 'Encoding references a field absent from the exported output schema.', expected='exported output field', actual=field)
            cf = cfields[field]
            if 'type' in spec and spec['type'] != cf['type']:
                audit.add('type-mismatch', path + '.type', 'Encoding type differs from the approved contract field type.', expected=cf['type'], actual=spec['type'])
            if 'aggregation' in spec and spec['aggregation'] is not None:
                expected_agg = normalize_agg(cf.get('aggregation'))
                actual_agg = normalize_agg(spec['aggregation'])
                if expected_agg != actual_agg:
                    audit.add('aggregation-mismatch', path + '.aggregation', 'Encoding aggregation differs from the approved contract.', expected=expected_agg, actual=actual_agg)
            if 'timeUnit' in spec:
                expected_grain = cf.get('time_grain', contract['time_grain'])
                if expected_grain is not None and spec['timeUnit'] != expected_grain:
                    audit.add('grain-mismatch', path + '.timeUnit', 'Encoding timeUnit differs from the approved time grain.', expected=expected_grain, actual=spec['timeUnit'])
    if binding['calculated_fields'] is not None:
        for name, entry in binding['calculated_fields'].items():
            if not is_str(entry.get('evidence')):
                audit.add('calculated-field-unverified', 'binding.calculated_fields.' + name + '.evidence', 'Binding calculated field lacks evidence.', expected='non-empty evidence', actual='missing')
            entry_c = ccalc.get(name)
            if not isinstance(entry_c, dict) or not is_str(entry_c.get('formula_ref')) or not is_str(entry_c.get('evidence')):
                audit.add('calculated-field-unverified', 'binding.calculated_fields.' + name, 'Binding calculated field is not declared with evidence in the approved contract.', expected='declared evidence', actual='missing')
    if schema_checked:
        for name, bf in bfields.items():
            if bf.get('calculated') is True:
                entry_c = ccalc.get(name)
                entry_b = bcalc.get(name)
                if not isinstance(entry_c, dict) or not is_str(entry_c.get('formula_ref')) or not is_str(entry_c.get('evidence')) or not isinstance(entry_b, dict) or not is_str(entry_b.get('evidence')):
                    audit.add('calculated-field-unverified', 'binding.output_schema.' + name + '.calculated', 'Calculated output field lacks contract and binding evidence.', expected='declared formula_ref and evidence', actual='unverified')


def make_error(path, message):
    return {'status': 'ERROR', 'findings': [{'kind': 'input-malformed', 'record': {'rule': 'input-malformed', 'path': path, 'message': message}}]}


def run_audit(data):
    if not isinstance(data, dict):
        return make_error('$', 'Input root must be a JSON object')
    audit = Audit()
    try:
        contract = build_contract(data, audit)
        binding = build_binding(data, audit)
        audit_pair(contract, binding, audit)
    except InputError as exc:
        return make_error(exc.path, exc.message)
    findings = audit.findings
    if any(item['record']['rule'] not in WARN_RULES for item in findings):
        status = 'FAIL'
    elif findings:
        status = 'WARN'
    else:
        status = 'PASS'
    return {'status': status, 'findings': findings}


class ReadError(Exception):
    pass


def load_json(path):
    try:
        if path == '-':
            text = sys.stdin.read()
        else:
            with open(path, 'r', encoding='utf-8') as handle:
                text = handle.read()
    except (OSError, UnicodeError) as exc:
        raise ReadError(str(exc))
    try:
        return json.loads(text)
    except ValueError as exc:
        raise ReadError(str(exc))


def emit(result):
    sys.stdout.write(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n')


def main(argv=None):
    parser = JsonArgumentParser(description='Read-only chart/report binding auditor.')
    parser.add_argument('--input', required=True, help='JSON input path, or - for stdin')
    parser.add_argument('--format', choices=['json'], default='json', help='Output format (json)')
    parser.add_argument('--dry-run', action='store_true', help='Run the same read-only audit; no writes occur')
    try:
        args = parser.parse_args(argv)
    except ValueError as exc:
        emit(make_error('args', str(exc)))
        return 2
    try:
        data = load_json(args.input)
    except ReadError as exc:
        emit(make_error('$', 'Input could not be read or parsed: ' + str(exc)))
        return 2
    result = run_audit(data)
    emit(result)
    if result['status'] == 'ERROR':
        return 2
    if result['status'] == 'FAIL':
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())