#!/usr/bin/env python3
# Deterministic, read-only ledger audit for single-source new review screening.
import argparse
import json
import sys

ALLOWED_DECISIONS = ('include', 'exclude', 'unresolved')
STAGE_KEYS = (
    'records_identified',
    'records_after_duplicates',
    'reports_sought',
    'reports_not_retrieved',
    'reports_assessed',
    'reports_excluded',
    'reports_included',
    'studies_included',
)
TOP_KEYS = (
    'schema_version',
    'review_id',
    'source_mode',
    'records',
    'reports',
    'studies',
    'disagreements',
    'stage_totals',
)
ERROR_KINDS = {
    'malformed_json', 'unreadable_input', 'invalid_type', 'missing_evidence',
    'unsupported_schema', 'unsupported_scope',
}
FAIL_KINDS = {
    'duplicate_record_id', 'duplicate_report_id', 'duplicate_study_id',
    'self_duplicate_link', 'unknown_duplicate_target', 'invalid_duplicate_target', 'invalid_record_report_link', 'unknown_record_ref',
    'unknown_report_ref', 'missing_exclusion_reason', 'missing_study_id',
    'unresolved_disagreement_finalized', 'unknown_disagreement_target',
    'invalid_stage_transition', 'premature_decision',
    'unresolved_report_has_study', 'unassessed_report_has_study',
    'excluded_report_has_study', 'duplicate_study_report_ref',
    'study_membership_mismatch', 'missing_study_link', 'empty_study',
    'missing_resolution', 'count_mismatch',
}
WARN_KINDS = {
    'unresolved_screening', 'unresolved_disagreement', 'missing_full_text',
    'unresolved_assessment',
}
EXIT_CODES = {'PASS': 0, 'WARN': 0, 'FAIL': 1, 'ERROR': 2}

def _is_str(value):
    return isinstance(value, str) and value.strip() != ''

def _is_nonneg_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0

def _add(findings, kind, record):
    findings.append({'kind': kind, 'record': record})

def _status(findings):
    kinds = {item['kind'] for item in findings}
    if kinds & ERROR_KINDS:
        return 'ERROR'
    if kinds & FAIL_KINDS:
        return 'FAIL'
    if kinds & WARN_KINDS:
        return 'WARN'
    return 'PASS'

def audit(data):
    findings = []
    if not isinstance(data, dict):
        _add(findings, 'invalid_type', {'expected': 'object', 'actual': type(data).__name__})
        return _status(findings), findings
    structural = False
    for key in TOP_KEYS:
        if key not in data:
            _add(findings, 'missing_evidence', {'field': key})
            structural = True
    if structural:
        return _status(findings), findings
    if not isinstance(data['schema_version'], str):
        _add(findings, 'invalid_type', {'field': 'schema_version'})
        structural = True
    elif data['schema_version'] != '1.0':
        _add(findings, 'unsupported_schema', {'reported': data['schema_version'], 'supported': '1.0'})
        structural = True
    if not _is_str(data['review_id']):
        if isinstance(data['review_id'], str):
            _add(findings, 'missing_evidence', {'field': 'review_id'})
        else:
            _add(findings, 'invalid_type', {'field': 'review_id'})
        structural = True
    if not isinstance(data['source_mode'], str):
        _add(findings, 'invalid_type', {'field': 'source_mode'})
        structural = True
    elif data['source_mode'] != 'single-source-new-review':
        _add(findings, 'unsupported_scope', {'reported': data['source_mode'], 'supported': 'single-source-new-review'})
        structural = True
    for key in ('records', 'reports', 'studies', 'disagreements'):
        if not isinstance(data[key], list):
            _add(findings, 'invalid_type', {'field': key, 'expected': 'array'})
            structural = True
    if not isinstance(data['stage_totals'], dict):
        _add(findings, 'invalid_type', {'field': 'stage_totals', 'expected': 'object'})
        structural = True
    else:
        for key in STAGE_KEYS:
            if key not in data['stage_totals']:
                _add(findings, 'missing_evidence', {'field': 'stage_totals.' + key})
                structural = True
            elif not _is_nonneg_int(data['stage_totals'][key]):
                _add(findings, 'invalid_type', {'field': 'stage_totals.' + key, 'expected': 'nonnegative integer'})
                structural = True
    if isinstance(data['records'], list) and len(data['records']) == 0:
        _add(findings, 'missing_evidence', {'field': 'records', 'reason': 'empty ledger'})
        structural = True
    if structural:
        return _status(findings), findings

    records = data['records']
    record_by_id = {}
    record_ids = set()
    for index, rec in enumerate(records):
        if not isinstance(rec, dict):
            _add(findings, 'invalid_type', {'field': 'records[' + str(index) + ']', 'expected': 'object'})
            continue
        rid = rec.get('record_id')
        if not _is_str(rid):
            if isinstance(rid, str) or rid is None:
                _add(findings, 'missing_evidence', {'field': 'records[' + str(index) + '].record_id'})
            else:
                _add(findings, 'invalid_type', {'field': 'records[' + str(index) + '].record_id'})
            continue
        if rid in record_ids:
            _add(findings, 'duplicate_record_id', {'record_id': rid, 'index': index})
        else:
            record_ids.add(rid)
            record_by_id[rid] = rec
        decision = rec.get('screening_decision')
        if decision not in ALLOWED_DECISIONS:
            if decision is None:
                _add(findings, 'missing_evidence', {'field': 'records[' + str(index) + '].screening_decision', 'record_id': rid})
            else:
                _add(findings, 'invalid_type', {'field': 'records[' + str(index) + '].screening_decision', 'record_id': rid})
        else:
            if decision == 'unresolved':
                _add(findings, 'unresolved_screening', {'entity': 'record', 'id': rid})
            if decision == 'exclude' and not _is_str(rec.get('exclusion_reason')):
                _add(findings, 'missing_exclusion_reason', {'entity': 'record', 'id': rid})
        if not _is_str(rec.get('screening_by')):
            _add(findings, 'missing_evidence', {'field': 'records[' + str(index) + '].screening_by', 'record_id': rid})
    for rec in records:
        if not isinstance(rec, dict):
            continue
        rid = rec.get('record_id')
        dup = rec.get('duplicate_of')
        if dup is None:
            continue
        if not _is_str(dup):
            _add(findings, 'invalid_type', {'field': 'record.duplicate_of', 'record_id': rid})
        elif rid == dup:
            _add(findings, 'self_duplicate_link', {'record_id': rid})
        elif dup not in record_ids:
            _add(findings, 'unknown_duplicate_target', {'record_id': rid, 'duplicate_of': dup})
        elif record_by_id[dup].get('duplicate_of') is not None or rec.get('screening_decision') != 'exclude':
            _add(findings, 'invalid_duplicate_target', {'record_id': rid, 'duplicate_of': dup})

    reports = data['reports']
    report_by_id = {}
    report_ids = set()
    included_report_ids = set()
    sought_record_ids = set()
    for index, rep in enumerate(reports):
        if not isinstance(rep, dict):
            _add(findings, 'invalid_type', {'field': 'reports[' + str(index) + ']', 'expected': 'object'})
            continue
        pid = rep.get('report_id')
        if not _is_str(pid):
            if isinstance(pid, str) or pid is None:
                _add(findings, 'missing_evidence', {'field': 'reports[' + str(index) + '].report_id'})
            else:
                _add(findings, 'invalid_type', {'field': 'reports[' + str(index) + '].report_id'})
            continue
        if pid in report_ids:
            _add(findings, 'duplicate_report_id', {'report_id': pid, 'index': index})
        else:
            report_ids.add(pid)
            report_by_id[pid] = rep
        rec_id = rep.get('record_id')
        if not _is_str(rec_id):
            _add(findings, 'missing_evidence', {'field': 'reports[' + str(index) + '].record_id', 'report_id': pid})
        elif rec_id not in record_ids:
            _add(findings, 'unknown_record_ref', {'report_id': pid, 'record_id': rec_id})
        elif (record_by_id[rec_id].get('duplicate_of') is not None
              or record_by_id[rec_id].get('screening_decision') == 'exclude'
              or (record_by_id[rec_id].get('screening_decision') == 'unresolved'
                  and rep.get('screening_decision') in ('include', 'exclude'))):
            _add(findings, 'invalid_record_report_link', {'report_id': pid, 'record_id': rec_id})
        elif rep.get('sought') is True:
            sought_record_ids.add(rec_id)
        bools = {}
        for field in ('sought', 'retrieved', 'assessed'):
            value = rep.get(field)
            if not isinstance(value, bool):
                if value is None:
                    _add(findings, 'missing_evidence', {'field': 'reports[' + str(index) + '].' + field, 'report_id': pid})
                else:
                    _add(findings, 'invalid_type', {'field': 'reports[' + str(index) + '].' + field, 'report_id': pid})
                bools[field] = None
            else:
                bools[field] = value
        decision = rep.get('screening_decision')
        if decision is not None and decision not in ALLOWED_DECISIONS:
            _add(findings, 'invalid_type', {'field': 'reports[' + str(index) + '].screening_decision', 'report_id': pid})
            decision = None
        if decision is not None and not _is_str(rep.get('screening_by')):
            _add(findings, 'missing_evidence', {'field': 'reports[' + str(index) + '].screening_by', 'report_id': pid})
        study_id = rep.get('study_id')
        if study_id is not None and not _is_str(study_id):
            _add(findings, 'invalid_type', {'field': 'reports[' + str(index) + '].study_id', 'report_id': pid})
            study_id = None
        if bools['sought'] is False and bools['retrieved'] is True:
            _add(findings, 'invalid_stage_transition', {'report_id': pid, 'rule': 'retrieved_requires_sought'})
        if bools['assessed'] is True and bools['retrieved'] is False:
            _add(findings, 'invalid_stage_transition', {'report_id': pid, 'rule': 'assessed_requires_retrieved'})
        if bools['sought'] is True and bools['retrieved'] is False:
            _add(findings, 'missing_full_text', {'report_id': pid})
        if bools['sought'] is True and bools['retrieved'] is True and bools['assessed'] is False:
            _add(findings, 'unresolved_assessment', {'report_id': pid})
        if bools['assessed'] is True:
            if decision is None:
                _add(findings, 'missing_evidence', {'field': 'reports[' + str(index) + '].screening_decision', 'report_id': pid})
            elif decision == 'exclude':
                if not _is_str(rep.get('exclusion_reason')):
                    _add(findings, 'missing_exclusion_reason', {'entity': 'report', 'id': pid})
                if study_id is not None:
                    _add(findings, 'excluded_report_has_study', {'report_id': pid, 'study_id': study_id})
            elif decision == 'include':
                if study_id is None:
                    _add(findings, 'missing_study_id', {'report_id': pid})
                else:
                    included_report_ids.add(pid)
            elif decision == 'unresolved':
                _add(findings, 'unresolved_screening', {'entity': 'report', 'id': pid})
                if study_id is not None:
                    _add(findings, 'unresolved_report_has_study', {'report_id': pid, 'study_id': study_id})
        else:
            if decision in ('include', 'exclude'):
                _add(findings, 'premature_decision', {'report_id': pid, 'decision': decision})
            if decision == 'unresolved':
                _add(findings, 'unresolved_screening', {'entity': 'report', 'id': pid})
            if study_id is not None:
                _add(findings, 'unassessed_report_has_study', {'report_id': pid, 'study_id': study_id})

    for rid, record in record_by_id.items():
        if record.get('duplicate_of') is None and record.get('screening_decision') == 'include' and rid not in sought_record_ids:
            _add(findings, 'unresolved_assessment', {'record_id': rid, 'reason': 'no report sought'})

    studies = data['studies']
    study_by_id = {}
    study_ids = set()
    for index, study in enumerate(studies):
        if not isinstance(study, dict):
            _add(findings, 'invalid_type', {'field': 'studies[' + str(index) + ']', 'expected': 'object'})
            continue
        sid = study.get('study_id')
        if not _is_str(sid):
            if isinstance(sid, str) or sid is None:
                _add(findings, 'missing_evidence', {'field': 'studies[' + str(index) + '].study_id'})
            else:
                _add(findings, 'invalid_type', {'field': 'studies[' + str(index) + '].study_id'})
            continue
        if sid in study_ids:
            _add(findings, 'duplicate_study_id', {'study_id': sid, 'index': index})
        else:
            study_ids.add(sid)
            study_by_id[sid] = study
        rids = study.get('report_ids')
        if not isinstance(rids, list):
            _add(findings, 'invalid_type', {'field': 'studies[' + str(index) + '].report_ids', 'expected': 'array'})
            continue
        if len(rids) == 0:
            _add(findings, 'empty_study', {'study_id': sid})
        seen = set()
        for j, rid in enumerate(rids):
            if not _is_str(rid):
                _add(findings, 'invalid_type', {'field': 'studies[' + str(index) + '].report_ids[' + str(j) + ']'})
                continue
            if rid in seen:
                _add(findings, 'duplicate_study_report_ref', {'study_id': sid, 'report_id': rid})
            seen.add(rid)
            if rid not in report_ids:
                _add(findings, 'unknown_report_ref', {'study_id': sid, 'report_id': rid})
            else:
                rep = report_by_id.get(rid)
                if rep is not None and rep.get('study_id') != sid:
                    _add(findings, 'study_membership_mismatch', {'study_id': sid, 'report_id': rid, 'report_study_id': rep.get('study_id')})
    for pid in sorted(included_report_ids):
        rep = report_by_id.get(pid)
        sid = rep.get('study_id') if rep is not None else None
        if not _is_str(sid) or sid not in study_ids:
            _add(findings, 'missing_study_link', {'report_id': pid, 'study_id': sid})
        else:
            study = study_by_id.get(sid)
            rids = study.get('report_ids') if study is not None else None
            if not isinstance(rids, list) or pid not in rids:
                _add(findings, 'study_membership_mismatch', {'study_id': sid, 'report_id': pid, 'report_study_id': sid})

    for index, item in enumerate(data['disagreements']):
        if not isinstance(item, dict):
            _add(findings, 'invalid_type', {'field': 'disagreements[' + str(index) + ']', 'expected': 'object'})
            continue
        did = item.get('id')
        if not _is_str(did):
            _add(findings, 'missing_evidence', {'field': 'disagreements[' + str(index) + '].id'})
        target_type = item.get('target_type')
        target_id = item.get('target_id')
        target = None
        if target_type not in ('record', 'report'):
            _add(findings, 'invalid_type', {'field': 'disagreements[' + str(index) + '].target_type'})
        elif not _is_str(target_id):
            _add(findings, 'missing_evidence', {'field': 'disagreements[' + str(index) + '].target_id'})
        else:
            if target_type == 'record':
                target = record_by_id.get(target_id)
            else:
                target = report_by_id.get(target_id)
            if target is None:
                _add(findings, 'unknown_disagreement_target', {'id': did, 'target_type': target_type, 'target_id': target_id})
        resolved = item.get('resolved')
        if not isinstance(resolved, bool):
            if resolved is None:
                _add(findings, 'missing_evidence', {'field': 'disagreements[' + str(index) + '].resolved'})
            else:
                _add(findings, 'invalid_type', {'field': 'disagreements[' + str(index) + '].resolved'})
            continue
        if resolved:
            if not _is_str(item.get('resolution')):
                _add(findings, 'missing_resolution', {'id': did})
        else:
            _add(findings, 'unresolved_disagreement', {'id': did, 'target_type': target_type, 'target_id': target_id})
            if target is not None:
                if target_type == 'record':
                    if target.get('screening_decision') != 'unresolved':
                        _add(findings, 'unresolved_disagreement_finalized', {'id': did, 'target_type': target_type, 'target_id': target_id, 'decision': target.get('screening_decision')})
                else:
                    decision = target.get('screening_decision')
                    if decision in ('include', 'exclude'):
                        _add(findings, 'unresolved_disagreement_finalized', {'id': did, 'target_type': target_type, 'target_id': target_id, 'decision': decision})

    records_identified = len(records)
    duplicate_count = 0
    for rec in records:
        if isinstance(rec, dict) and rec.get('duplicate_of') is not None:
            duplicate_count += 1
    records_after_duplicates = records_identified - duplicate_count
    reports_sought = 0
    reports_not_retrieved = 0
    reports_assessed = 0
    reports_excluded = 0
    reports_included = 0
    for rep in reports:
        if not isinstance(rep, dict):
            continue
        if rep.get('sought') is True:
            reports_sought += 1
        if rep.get('sought') is True and rep.get('retrieved') is False:
            reports_not_retrieved += 1
        if rep.get('assessed') is True:
            reports_assessed += 1
            if rep.get('screening_decision') == 'exclude':
                reports_excluded += 1
            if rep.get('screening_decision') == 'include':
                reports_included += 1
    studies_included = 0
    for study in studies:
        if not isinstance(study, dict):
            continue
        rids = study.get('report_ids')
        if isinstance(rids, list) and any(isinstance(rid, str) and rid in included_report_ids for rid in rids):
            studies_included += 1
    expected_counts = {
        'records_identified': records_identified,
        'records_after_duplicates': records_after_duplicates,
        'reports_sought': reports_sought,
        'reports_not_retrieved': reports_not_retrieved,
        'reports_assessed': reports_assessed,
        'reports_excluded': reports_excluded,
        'reports_included': reports_included,
        'studies_included': studies_included,
    }
    for key in STAGE_KEYS:
        reported = data['stage_totals'].get(key)
        expected = expected_counts[key]
        if reported != expected:
            _add(findings, 'count_mismatch', {'stage': key, 'reported': reported, 'expected': expected})
    return _status(findings), findings

def _emit(status, findings):
    sys.stdout.write(json.dumps({'status': status, 'findings': findings}, ensure_ascii=False, indent=2) + '\n')

def main(argv=None):
    parser = argparse.ArgumentParser(description='Read-only screening ledger audit.')
    parser.add_argument('--input', required=True, help='Path to JSON ledger.')
    parser.add_argument('--format', default='json', choices=('json',), help='Output format.')
    parser.add_argument('--dry-run', action='store_true', help='Accepted; no writes are performed.')
    args = parser.parse_args(argv)
    try:
        with open(args.input, 'r', encoding='utf-8') as handle:
            raw = handle.read()
    except (OSError, UnicodeError) as exc:
        _emit('ERROR', [{'kind': 'unreadable_input', 'record': {'path': args.input, 'error': type(exc).__name__}}])
        return 2
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        _emit('ERROR', [{'kind': 'malformed_json', 'record': {'path': args.input, 'line': exc.lineno, 'column': exc.colno}}])
        return 2
    status, findings = audit(data)
    _emit(status, findings)
    return EXIT_CODES[status]

if __name__ == '__main__':
    sys.exit(main())