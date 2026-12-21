#!/usr/bin/env python3
"""Deterministic, offline, read-only tabular dataset profiler.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.
Zero network calls, zero subprocesses, zero dynamic code execution.

Supported formats: .csv, .tsv, .jsonl (.ndjson), .json

Checks:
  - Invalid UTF-8 encoding (CRITICAL) and UTF-8 BOM (MODERATE)
  - Empty or duplicate header names (CRITICAL)
  - Ragged rows with mismatched column counts (CRITICAL)
  - Malformed JSON/JSONL records (CRITICAL)
  - Empty datasets (MODERATE)
  - Missing --key-col (MODERATE) and duplicate key values (MODERATE)
  - Exact duplicate rows (MODERATE)
  - Columns exceeding --max-null-pct missingness (default 20.0) (MODERATE)
  - Mixed data types inside a column (MODERATE)
  - Numeric outliers beyond 3x IQR (MINOR)
  - Raw SSN pattern columns (CRITICAL) and raw email/phone columns (MODERATE)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing file, or unsupported format
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import statistics
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

UTF8_BOM = b"\xef\xbb\xbf"
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
NULL_STRINGS: Set[str] = {"", "na", "n/a", "null", "none", "nan"}
BOOL_STRINGS: Set[str] = {"true", "false"}

SSN_RE = re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\w)(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}(?!\w)")


@dataclass
class Finding:
    severity: str
    code: str
    column: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Offline tabular dataset profiler (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_file",
        help="Path to .csv, .tsv, .json, or .jsonl dataset file.",
    )
    parser.add_argument(
        "--key-col",
        default="",
        help="Optional primary-key column name to check for duplicate IDs.",
    )
    parser.add_argument(
        "--max-null-pct",
        type=float,
        default=20.0,
        help="Maximum allowed null/missing percentage per column (default: 20.0).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report profile and findings without failing on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    return parser.parse_args(argv)


def detect_format(path: Path) -> Optional[str]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return "csv"
    if suffix == ".tsv":
        return "tsv"
    if suffix in (".jsonl", ".ndjson"):
        return "jsonl"
    if suffix == ".json":
        return "json"
    return None


def is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip().lower() in NULL_STRINGS
    return False


def classify_value(value: Any) -> Tuple[str, Optional[float]]:
    """Return (type_label, numeric_value_if_numeric)."""
    if isinstance(value, bool):
        return "bool", None
    if isinstance(value, (int, float)):
        fval = float(value)
        if math.isfinite(fval):
            return "numeric", fval
        return "string", None
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.lower() in BOOL_STRINGS:
            return "bool", None
        try:
            fval = float(stripped)
            if math.isfinite(fval):
                return "numeric", fval
        except ValueError:
            pass
        return "string", None
    return "complex", None


def decode_dataset_bytes(raw: bytes, findings: List[Finding]) -> str:
    if raw.startswith(UTF8_BOM):
        findings.append(
            Finding(
                severity="MODERATE",
                code="UTF8_BOM",
                column="<file>",
                message="File starts with a UTF-8 BOM (EF BB BF).",
                suggestion="Re-encode dataset as UTF-8 without BOM before ingestion.",
            )
        )
        raw = raw[3:]
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="ENCODING_ERROR",
                column="<file>",
                message=f"Invalid UTF-8 byte sequence at offset {exc.start}: {exc.reason}.",
                suggestion="Re-export the file using clean UTF-8 encoding and verify source characters.",
            )
        )
        return raw.decode("utf-8", errors="replace")


def check_headers(headers: List[str], findings: List[Finding]) -> None:
    empty_indices = [idx + 1 for idx, name in enumerate(headers) if not name.strip()]
    if empty_indices:
        sample = ", ".join(str(i) for i in empty_indices[:5])
        findings.append(
            Finding(
                severity="CRITICAL",
                code="EMPTY_HEADER",
                column="<header>",
                message=f"Found {len(empty_indices)} empty header name(s) at column position(s): {sample}.",
                suggestion="Assign explicit, unique column names in the header row before ingestion.",
            )
        )

    counts = Counter(name.strip() for name in headers if name.strip())
    duplicates = sorted(name for name, cnt in counts.items() if cnt > 1)
    for dup in duplicates:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="DUPLICATE_HEADER",
                column=dup,
                message=f"Header name '{dup}' appears {counts[dup]} times.",
                suggestion="Rename duplicate columns uniquely to avoid silent key overwrites.",
            )
        )


def parse_delimited(text: str, delimiter: str, findings: List[Finding]) -> Tuple[List[str], List[List[Any]]]:
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    all_rows = list(reader)
    if not all_rows:
        return [], []

    raw_headers = all_rows[0]
    check_headers(raw_headers, findings)
    headers = [name.strip() if name.strip() else f"__col_{idx}" for idx, name in enumerate(raw_headers)]
    expected_len = len(headers)

    # Deduplicate internal tracking keys while keeping original check_headers finding
    seen: Dict[str, int] = {}
    unique_headers: List[str] = []
    for h in headers:
        if h in seen:
            seen[h] += 1
            unique_headers.append(f"{h}__dup_{seen[h]}")
        else:
            seen[h] = 0
            unique_headers.append(h)

    rows: List[List[Any]] = []
    ragged_lines: List[Tuple[int, int]] = []
    for row_idx, row in enumerate(all_rows[1:], start=2):
        if len(row) != expected_len:
            ragged_lines.append((row_idx, len(row)))
            padded = row[:expected_len] + [""] * max(0, expected_len - len(row))
            rows.append(padded)
        else:
            rows.append(list(row))

    if ragged_lines:
        sample = ", ".join(f"line {ln} ({cols} cols)" for ln, cols in ragged_lines[:5])
        findings.append(
            Finding(
                severity="CRITICAL",
                code="RAGGED_ROW",
                column="<rows>",
                message=(
                    f"Found {len(ragged_lines)} ragged row(s) with column count != {expected_len}: {sample}."
                ),
                suggestion="Repair delimiter escaping, embedded newlines, or truncated rows at source.",
            )
        )

    return unique_headers, rows


def records_to_matrix(records: List[Any], findings: List[Finding]) -> Tuple[List[str], List[List[Any]]]:
    if not records:
        return [], []

    dict_records = [r for r in records if isinstance(r, dict)]
    list_records = [r for r in records if isinstance(r, list)]
    other_count = len(records) - len(dict_records) - len(list_records)

    if other_count > 0:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MALFORMED_RECORD",
                column="<rows>",
                message=f"Found {other_count} record(s) that are neither JSON objects nor row arrays.",
                suggestion="Ensure every record in the tabular dataset is a consistent JSON object or array.",
            )
        )

    if dict_records and not list_records:
        ordered_cols: List[str] = []
        seen_cols: Set[str] = set()
        for rec in dict_records:
            for key in rec.keys():
                kstr = str(key)
                if kstr not in seen_cols:
                    seen_cols.add(kstr)
                    ordered_cols.append(kstr)
        rows = [[rec.get(col, None) for col in ordered_cols] for rec in dict_records]
        return ordered_cols, rows

    if list_records and not dict_records:
        expected_len = len(list_records[0])
        headers = [f"col_{i}" for i in range(expected_len)]
        rows = []
        ragged = []
        for idx, rec in enumerate(list_records, start=1):
            if len(rec) != expected_len:
                ragged.append((idx, len(rec)))
                padded = rec[:expected_len] + [None] * max(0, expected_len - len(rec))
                rows.append(padded)
            else:
                rows.append(list(rec))
        if ragged:
            sample = ", ".join(f"row {rn} ({ln} cols)" for rn, ln in ragged[:5])
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="RAGGED_ROW",
                    column="<rows>",
                    message=f"Found {len(ragged)} array row(s) with length != {expected_len}: {sample}.",
                    suggestion="Align all row arrays to a uniform schema length before loading.",
                )
            )
        return headers, rows

    if dict_records and list_records:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MALFORMED_RECORD",
                column="<rows>",
                message="Dataset mixes JSON object records and array records.",
                suggestion="Normalize all records to a single tabular shape.",
            )
        )
        return [], []

    return [], []


def parse_jsonl(text: str, findings: List[Finding]) -> Tuple[List[str], List[List[Any]]]:
    records: List[Any] = []
    bad_lines: List[int] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            records.append(json.loads(stripped))
        except json.JSONDecodeError:
            bad_lines.append(line_no)

    if bad_lines:
        sample = ", ".join(str(ln) for ln in bad_lines[:5])
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MALFORMED_RECORD",
                column="<rows>",
                message=f"Found {len(bad_lines)} invalid JSON line(s): line(s) {sample}.",
                suggestion="Fix or quarantine unparseable JSONL lines before ingestion.",
            )
        )
    return records_to_matrix(records, findings)


def parse_json(text: str, findings: List[Finding]) -> Tuple[List[str], List[List[Any]]]:
    stripped = text.strip()
    if not stripped:
        return [], []
    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MALFORMED_RECORD",
                column="<file>",
                message=f"Invalid JSON document at line {exc.lineno}, column {exc.colno}: {exc.msg}.",
                suggestion="Fix JSON syntax errors before profiling or ingestion.",
            )
        )
        return [], []

    if not isinstance(payload, list):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MALFORMED_RECORD",
                column="<file>",
                message="Top-level JSON value must be an array of row objects or arrays.",
                suggestion="Wrap tabular records in a top-level JSON array or export as JSONL/CSV.",
            )
        )
        return [], []

    return records_to_matrix(payload, findings)


def canonical_row_key(row: List[Any]) -> str:
    return json.dumps(row, sort_keys=True, ensure_ascii=False, default=str)


def profile_dataset(
    target_file: Path,
    fmt: str,
    key_col: str,
    max_null_pct: float,
    dry_run: bool,
) -> Dict[str, Any]:
    findings: List[Finding] = []
    raw = target_file.read_bytes()
    text = decode_dataset_bytes(raw, findings)

    if fmt == "csv":
        headers, rows = parse_delimited(text, ",", findings)
    elif fmt == "tsv":
        headers, rows = parse_delimited(text, "\t", findings)
    elif fmt == "jsonl":
        headers, rows = parse_jsonl(text, findings)
    else:
        headers, rows = parse_json(text, findings)

    row_count = len(rows)
    col_count = len(headers)

    if row_count == 0:
        findings.append(
            Finding(
                severity="MODERATE",
                code="EMPTY_DATASET",
                column="<file>",
                message="Dataset contains zero data rows.",
                suggestion="Confirm whether an empty extract is expected before downstream processing.",
            )
        )

    # Exact duplicate row detection
    if row_count > 1:
        row_counter = Counter(canonical_row_key(row) for row in rows)
        dup_row_count = sum(cnt - 1 for cnt in row_counter.values() if cnt > 1)
        if dup_row_count > 0:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="DUPLICATE_ROW",
                    column="<rows>",
                    message=f"Found {dup_row_count} exact duplicate row(s) out of {row_count} total.",
                    suggestion="Deduplicate at the source extract or verify whether repeated rows are expected.",
                )
            )

    # Key column uniqueness check
    if key_col:
        if key_col not in headers:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="KEY_COLUMN_MISSING",
                    column=key_col,
                    message=f"Requested --key-col '{key_col}' was not found in dataset columns.",
                    suggestion="Confirm exact header spelling or update --key-col before enforcing uniqueness.",
                )
            )
        else:
            key_idx = headers.index(key_col)
            non_null_keys = [
                json.dumps(row[key_idx], ensure_ascii=False, default=str)
                if not isinstance(row[key_idx], str)
                else row[key_idx].strip()
                for row in rows
                if not is_missing(row[key_idx])
            ]
            key_counts = Counter(non_null_keys)
            dup_keys = {k: c for k, c in key_counts.items() if c > 1}
            if dup_keys:
                extra_rows = sum(c - 1 for c in dup_keys.values())
                sample_keys = ", ".join(sorted(dup_keys.keys())[:5])
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="DUPLICATE_KEY",
                        column=key_col,
                        message=(
                            f"Primary key '{key_col}' has {len(dup_keys)} duplicated value(s) "
                            f"({extra_rows} duplicate row(s)); sample: {sample_keys}."
                        ),
                        suggestion="Investigate upstream joins or upsert logic causing duplicate primary keys.",
                    )
                )

    column_profiles: List[Dict[str, Any]] = []
    for col_idx, col_name in enumerate(headers):
        null_count = 0
        distinct_values: Set[str] = set()
        type_counts: Counter[str] = Counter()
        numeric_vals: List[float] = []
        ssn_hits = 0
        email_hits = 0
        phone_hits = 0

        for row in rows:
            val = row[col_idx] if col_idx < len(row) else None
            if is_missing(val):
                null_count += 1
                continue

            distinct_values.add(
                val.strip() if isinstance(val, str) else json.dumps(val, sort_keys=True, default=str)
            )
            tlabel, fval = classify_value(val)
            type_counts[tlabel] += 1
            if fval is not None:
                numeric_vals.append(fval)

            if isinstance(val, str):
                text_val = val.strip()
                matched_ssn = False
                if SSN_RE.search(text_val):
                    ssn_hits += 1
                    matched_ssn = True
                if EMAIL_RE.search(text_val):
                    email_hits += 1
                if not matched_ssn and PHONE_RE.search(text_val):
                    phone_hits += 1

        null_pct = round((null_count / row_count) * 100.0, 2) if row_count > 0 else 0.0

        if row_count > 0 and null_pct > max_null_pct:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="HIGH_MISSINGNESS",
                    column=col_name,
                    message=(
                        f"Column '{col_name}' has {null_pct:.2f}% missing values "
                        f"({null_count}/{row_count}), exceeding max_null_pct={max_null_pct:.2f}%."
                    ),
                    suggestion="Confirm whether sparsity is expected, fix upstream joins, or define imputation rules.",
                )
            )

        if len(type_counts) > 1:
            breakdown = ", ".join(f"{k}={v}" for k, v in sorted(type_counts.items()))
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MIXED_DATA_TYPE",
                    column=col_name,
                    message=f"Column '{col_name}' mixes multiple data types ({breakdown}).",
                    suggestion="Standardize column casting and quarantine malformed non-conforming values.",
                )
            )

        numeric_stats: Optional[Dict[str, Any]] = None
        if numeric_vals:
            outlier_count = 0
            lower_fence: Optional[float] = None
            upper_fence: Optional[float] = None
            q1: Optional[float] = None
            q3: Optional[float] = None
            iqr: Optional[float] = None
            if len(numeric_vals) >= 4:
                q1_val, _q2_val, q3_val = statistics.quantiles(numeric_vals, n=4, method="inclusive")
                q1 = round(q1_val, 4)
                q3 = round(q3_val, 4)
                iqr_val = q3_val - q1_val
                iqr = round(iqr_val, 4)
                if iqr_val > 0:
                    lower_val = q1_val - 3.0 * iqr_val
                    upper_val = q3_val + 3.0 * iqr_val
                    lower_fence = round(lower_val, 4)
                    upper_fence = round(upper_val, 4)
                    outlier_count = sum(1 for x in numeric_vals if x < lower_val or x > upper_val)
                    if outlier_count > 0:
                        findings.append(
                            Finding(
                                severity="MINOR",
                                code="NUMERIC_OUTLIER",
                                column=col_name,
                                message=(
                                    f"Column '{col_name}' has {outlier_count} extreme outlier(s) beyond "
                                    f"3x IQR fences [{lower_fence}, {upper_fence}] "
                                    f"(min={round(min(numeric_vals), 4)}, max={round(max(numeric_vals), 4)})."
                                ),
                                suggestion="Review extremes for unit mismatches or data-entry glitches before filtering.",
                            )
                        )
            numeric_stats = {
                "count": len(numeric_vals),
                "min": round(min(numeric_vals), 4),
                "max": round(max(numeric_vals), 4),
                "mean": round(statistics.fmean(numeric_vals), 4),
                "median": round(statistics.median(numeric_vals), 4),
                "q1": q1,
                "q3": q3,
                "iqr": iqr,
                "outlier_count_3iqr": outlier_count,
            }

        if ssn_hits > 0:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="PII_SSN",
                    column=col_name,
                    message=f"Column '{col_name}' contains {ssn_hits} raw SSN-like value(s) (redacted).",
                    suggestion="Block sharing/modeling, isolate source file, and remove or tokenize SSN values.",
                )
            )
        if email_hits > 0:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="PII_EMAIL",
                    column=col_name,
                    message=f"Column '{col_name}' contains {email_hits} raw email-like value(s) (redacted).",
                    suggestion="Classify as PII and mask, hash, or restrict access before downstream distribution.",
                )
            )
        if phone_hits > 0:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="PII_PHONE",
                    column=col_name,
                    message=f"Column '{col_name}' contains {phone_hits} raw phone-like value(s) (redacted).",
                    suggestion="Classify as PII and mask, hash, or restrict access before downstream distribution.",
                )
            )

        column_profiles.append(
            {
                "name": col_name,
                "null_count": null_count,
                "null_pct": null_pct,
                "distinct_count": len(distinct_values),
                "types": dict(sorted(type_counts.items())),
                "numeric_stats": numeric_stats,
                "pii_hits": {"ssn": ssn_hits, "email": email_hits, "phone": phone_hits},
            }
        )

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.column))

    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif findings:
        status = "findings"
    else:
        status = "clean"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1

    return {
        "status": status,
        "dry_run": dry_run,
        "target": target_file.as_posix(),
        "format_detected": fmt,
        "max_null_pct": max_null_pct,
        "key_col": key_col or None,
        "summary": {
            "rows": row_count,
            "columns": col_count,
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "columns": column_profiles,
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        f"Tabular Dataset Profile: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Format: {report['format_detected']} | Rows: {summary['rows']} | Columns: {summary['columns']}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    findings = report["findings"]
    if findings:
        lines.append("")
        for item in findings:
            lines.append(
                f"{item['severity']} | {item['code']} | {item['column']} | {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.max_null_pct < 0.0 or args.max_null_pct > 100.0:
        sys.stderr.write("error: --max-null-pct must be between 0 and 100\n")
        return 2

    target_file = Path(args.target_file).resolve()
    if not target_file.exists() or not target_file.is_file():
        sys.stderr.write(f"error: target file does not exist or is not a file: {args.target_file}\n")
        return 2

    fmt = detect_format(target_file)
    if fmt is None:
        sys.stderr.write(
            f"error: unsupported format for {args.target_file}; expected .csv, .tsv, .json, or .jsonl\n"
        )
        return 2

    report = profile_dataset(
        target_file=target_file,
        fmt=fmt,
        key_col=args.key_col.strip(),
        max_null_pct=args.max_null_pct,
        dry_run=args.dry_run,
    )

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
