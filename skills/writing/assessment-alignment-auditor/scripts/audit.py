#!/usr/bin/env python3
import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, localcontext

DECIMAL_PATTERN = re.compile('[0-9]+([.][0-9]+)?')
FAIL_KINDS = {
    'duplicate-id',
    'orphan-link',
    'duplicate-link',
    'invalid-link',
    'missing-practice',
    'missing-assessment',
    'missing-exemption-rationale',
    'missing-evidence',
    'points-sum-mismatch',
    'rubric-total-mismatch',
}
WARN_KINDS = {'manual-semantic-alignment'}


class InputError(Exception):
    pass


def require_nonempty_str(value, path):
    if not isinstance(value, str) or not value.strip():
        raise InputError(path + ' must be a non-empty string')
    return value


def parse_decimal(value, path):
    if not isinstance(value, str) or len(value) > 40 or DECIMAL_PATTERN.fullmatch(value) is None:
        raise InputError(path + ' must be a non-negative decimal string')
    try:
        return Decimal(value)
    except InvalidOperation:
        raise InputError(path + ' is not a valid decimal')


def validate_input(data):
    if not isinstance(data, dict):
        raise InputError('input must be a JSON object')
    for key in ('objectives', 'practices', 'assessments', 'links'):
        if key not in data:
            raise InputError('missing required key: ' + key)
    objectives_raw = data['objectives']
    practices_raw = data['practices']
    assessments_raw = data['assessments']
    links_raw = data['links']
    if not isinstance(objectives_raw, list) or not objectives_raw:
        raise InputError('objectives must be a non-empty array')
    if not isinstance(practices_raw, list):
        raise InputError('practices must be an array')
    if not isinstance(assessments_raw, list):
        raise InputError('assessments must be an array')
    if not isinstance(links_raw, list):
        raise InputError('links must be an array')

    objectives = []
    for i, obj in enumerate(objectives_raw):
        if not isinstance(obj, dict):
            raise InputError('objectives[' + str(i) + '] must be an object')
        oid = require_nonempty_str(obj.get('id'), 'objectives[' + str(i) + '].id')
        statement = require_nonempty_str(obj.get('statement'), 'objectives[' + str(i) + '].statement')
        exempt = obj.get('exempt', False)
        if not isinstance(exempt, bool):
            raise InputError('objectives[' + str(i) + '].exempt must be a boolean')
        rationale = obj.get('exemption_rationale', '')
        if rationale is None:
            rationale = ''
        if not isinstance(rationale, str):
            raise InputError('objectives[' + str(i) + '].exemption_rationale must be a string')
        objectives.append({'id': oid, 'statement': statement, 'exempt': exempt, 'exemption_rationale': rationale})

    practices = []
    for i, practice in enumerate(practices_raw):
        if not isinstance(practice, dict):
            raise InputError('practices[' + str(i) + '] must be an object')
        pid = require_nonempty_str(practice.get('id'), 'practices[' + str(i) + '].id')
        title = practice.get('title', '')
        if title is None:
            title = ''
        if not isinstance(title, str):
            raise InputError('practices[' + str(i) + '].title must be a string')
        practices.append({'id': pid, 'title': title})

    assessments = []
    for i, assessment in enumerate(assessments_raw):
        if not isinstance(assessment, dict):
            raise InputError('assessments[' + str(i) + '] must be an object')
        aid = require_nonempty_str(assessment.get('id'), 'assessments[' + str(i) + '].id')
        graded = assessment.get('graded', True)
        if not isinstance(graded, bool):
            raise InputError('assessments[' + str(i) + '].graded must be a boolean')
        items_present = 'items' in assessment
        items = []
        if items_present:
            raw_items = assessment['items']
            if not isinstance(raw_items, list):
                raise InputError('assessments[' + str(i) + '].items must be an array')
            for j, item in enumerate(raw_items):
                if not isinstance(item, dict):
                    raise InputError('assessments[' + str(i) + '].items[' + str(j) + '] must be an object')
                iid = require_nonempty_str(item.get('id'), 'assessments[' + str(i) + '].items[' + str(j) + '].id')
                points = parse_decimal(item.get('points'), 'assessments[' + str(i) + '].items[' + str(j) + '].points')
                items.append({'id': iid, 'points': points})
        rubric_present = 'rubric' in assessment
        rubric = None
        if rubric_present:
            raw_rubric = assessment['rubric']
            if not isinstance(raw_rubric, dict):
                raise InputError('assessments[' + str(i) + '].rubric must be an object')
            total_present = 'total' in raw_rubric
            total = None
            if total_present:
                total = parse_decimal(raw_rubric.get('total'), 'assessments[' + str(i) + '].rubric.total')
            criteria_present = 'criteria' in raw_rubric
            criteria = []
            if criteria_present:
                raw_criteria = raw_rubric['criteria']
                if not isinstance(raw_criteria, list):
                    raise InputError('assessments[' + str(i) + '].rubric.criteria must be an array')
                for j, criterion in enumerate(raw_criteria):
                    if not isinstance(criterion, dict):
                        raise InputError('assessments[' + str(i) + '].rubric.criteria[' + str(j) + '] must be an object')
                    cid = require_nonempty_str(criterion.get('id'), 'assessments[' + str(i) + '].rubric.criteria[' + str(j) + '].id')
                    points = parse_decimal(criterion.get('points'), 'assessments[' + str(i) + '].rubric.criteria[' + str(j) + '].points')
                    criteria.append({'id': cid, 'points': points})
            rubric = {'total_present': total_present, 'total': total, 'criteria_present': criteria_present, 'criteria': criteria}
        assessments.append({
            'id': aid,
            'graded': graded,
            'items_present': items_present,
            'items': items,
            'rubric_present': rubric_present,
            'rubric': rubric,
        })

    links = []
    for i, link in enumerate(links_raw):
        if not isinstance(link, dict):
            raise InputError('links[' + str(i) + '] must be an object')
        sid = require_nonempty_str(link.get('source_id'), 'links[' + str(i) + '].source_id')
        tid = require_nonempty_str(link.get('target_id'), 'links[' + str(i) + '].target_id')
        semantic = link.get('semantic_alignment')
        if semantic is not None and not isinstance(semantic, str):
            raise InputError('links[' + str(i) + '].semantic_alignment must be a string')
        links.append({'source_id': sid, 'target_id': tid, 'semantic_alignment': semantic})

    return {
        'objectives': objectives,
        'practices': practices,
        'assessments': assessments,
        'links': links,
    }


def audit(model):
    findings = []
    seen_ids = {}

    def record_id(entity_id, location):
        if entity_id in seen_ids:
            findings.append({'kind': 'duplicate-id', 'record': {'id': entity_id, 'first': seen_ids[entity_id], 'duplicate': location}})
        else:
            seen_ids[entity_id] = location

    for i, obj in enumerate(model['objectives']):
        record_id(obj['id'], 'objectives[' + str(i) + ']')
    for i, practice in enumerate(model['practices']):
        record_id(practice['id'], 'practices[' + str(i) + ']')
    for i, assessment in enumerate(model['assessments']):
        record_id(assessment['id'], 'assessments[' + str(i) + ']')
        for j, item in enumerate(assessment['items']):
            record_id(item['id'], 'assessments[' + str(i) + '].items[' + str(j) + ']')
        rubric = assessment['rubric']
        if rubric is not None:
            for j, criterion in enumerate(rubric['criteria']):
                record_id(criterion['id'], 'assessments[' + str(i) + '].rubric.criteria[' + str(j) + ']')

    objective_ids = {obj['id'] for obj in model['objectives']}
    practice_ids = {practice['id'] for practice in model['practices']}
    assessment_ids = {assessment['id'] for assessment in model['assessments']}
    assessment_targets = set(assessment_ids)
    for assessment in model['assessments']:
        assessment_targets.update(item['id'] for item in assessment['items'])
        if assessment['rubric'] is not None:
            assessment_targets.update(criterion['id'] for criterion in assessment['rubric']['criteria'])
    known_ids = objective_ids | practice_ids | assessment_targets

    seen_links = set()
    for i, link in enumerate(model['links']):
        sid = link['source_id']
        tid = link['target_id']
        pair = (sid, tid)
        if pair in seen_links:
            findings.append({'kind': 'duplicate-link', 'record': {'source_id': sid, 'target_id': tid, 'index': i}})
        else:
            seen_links.add(pair)
        if sid not in known_ids or tid not in known_ids:
            findings.append({'kind': 'orphan-link', 'record': {'source_id': sid, 'target_id': tid, 'index': i}})
        elif sid not in objective_ids or (tid not in practice_ids and tid not in assessment_targets):
            findings.append({'kind': 'invalid-link', 'record': {'source_id': sid, 'target_id': tid, 'index': i}})
        semantic = link['semantic_alignment']
        if isinstance(semantic, str) and semantic.strip().lower() in ('unknown', 'manual', 'needs_manual_review'):
            findings.append({'kind': 'manual-semantic-alignment', 'record': {'source_id': sid, 'target_id': tid, 'index': i, 'value': semantic}})

    objectives_with_practice = set()
    objectives_with_assessment = set()
    for link in model['links']:
        if link['source_id'] in objective_ids:
            if link['target_id'] in practice_ids:
                objectives_with_practice.add(link['source_id'])
            if link['target_id'] in assessment_targets:
                objectives_with_assessment.add(link['source_id'])

    for obj in model['objectives']:
        oid = obj['id']
        if obj['exempt']:
            if not obj['exemption_rationale'].strip():
                findings.append({'kind': 'missing-exemption-rationale', 'record': {'objective_id': oid}})
            continue
        if oid not in objectives_with_practice:
            findings.append({'kind': 'missing-practice', 'record': {'objective_id': oid}})
        if oid not in objectives_with_assessment:
            findings.append({'kind': 'missing-assessment', 'record': {'objective_id': oid}})

    for assessment in model['assessments']:
        aid = assessment['id']
        graded = assessment['graded']
        items_present = assessment['items_present']
        rubric_present = assessment['rubric_present']
        rubric = assessment['rubric']
        if graded:
            missing = []
            if not items_present or not assessment['items']:
                missing.append('items')
            if not rubric_present or rubric is None:
                missing.append('rubric')
            else:
                if not rubric['total_present']:
                    missing.append('rubric.total')
                if not rubric['criteria_present'] or not rubric['criteria']:
                    missing.append('rubric.criteria')
            if missing:
                findings.append({'kind': 'missing-evidence', 'record': {'assessment_id': aid, 'missing': missing}})
        if items_present and rubric_present and rubric is not None and rubric['total_present']:
            item_sum = sum((item['points'] for item in assessment['items']), Decimal('0'))
            total = rubric['total']
            if item_sum != total:
                findings.append({'kind': 'points-sum-mismatch', 'record': {'assessment_id': aid, 'item_sum': str(item_sum), 'rubric_total': str(total)}})
        if rubric_present and rubric is not None and rubric['criteria_present'] and rubric['total_present']:
            criteria_sum = sum((criterion['points'] for criterion in rubric['criteria']), Decimal('0'))
            total = rubric['total']
            if criteria_sum != total:
                findings.append({'kind': 'rubric-total-mismatch', 'record': {'assessment_id': aid, 'criteria_sum': str(criteria_sum), 'rubric_total': str(total)}})

    return findings


def determine_status(findings):
    kinds = {finding['kind'] for finding in findings}
    if kinds & FAIL_KINDS:
        return 'FAIL'
    if kinds & WARN_KINDS:
        return 'WARN'
    return 'PASS'


def emit(payload):
    sys.stdout.write(json.dumps(payload, sort_keys=True) + '\n')


def main(argv=None):
    parser = argparse.ArgumentParser(description='Read-only assessment alignment auditor')
    parser.add_argument('--input', required=True, help='Path to JSON input artifact')
    parser.add_argument('--format', default='json', help='Output format; only json is supported')
    parser.add_argument('--dry-run', action='store_true', help='Run the same read-only audit without side effects')
    args = parser.parse_args(argv)
    if args.format != 'json':
        emit({'status': 'ERROR', 'findings': [{'kind': 'invalid-format', 'record': {'format': args.format}}]})
        return 2
    try:
        with open(args.input, 'r', encoding='utf-8') as handle:
            data = json.load(handle)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        emit({'status': 'ERROR', 'findings': [{'kind': 'input-error', 'record': {'message': str(exc)}}]})
        return 2
    try:
        model = validate_input(data)
    except InputError as exc:
        emit({'status': 'ERROR', 'findings': [{'kind': 'invalid-input', 'record': {'message': str(exc)}}]})
        return 2
    with localcontext() as context:
        context.prec = 100
        findings = audit(model)
    status = determine_status(findings)
    emit({'status': status, 'findings': findings})
    if status == 'FAIL':
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
