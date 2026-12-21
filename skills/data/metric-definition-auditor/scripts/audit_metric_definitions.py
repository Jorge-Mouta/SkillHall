#!/usr/bin/env python3
"""Deterministic, offline, read-only metric definition auditor.

Python 3.10+ stdlib only. Zero network, subprocess, eval/exec, or os imports.

Scans .sql, .py, .json, .yml, and .yaml files for analytical metric risks:
  - Raw SQL division '/' without NULLIF(..., 0) or CASE WHEN ... = 0 (CRITICAL)
  - AVG()/SUM() over un-coalesced or fan-out LEFT JOIN without COUNT(DISTINCT ...) (MODERATE)
  - CURRENT_DATE / NOW() / datetime.now() without explicit UTC normalization (MODERATE)
  - Inclusive date-window boundaries ('>=' and '<=' on date/time filters) (MODERATE)
  - JSON/YAML metric specs missing denominator, grain (CRITICAL), or owner (MODERATE)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target path
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Set, Tuple

SKIP_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".pytest_cache",
}

SCAN_EXTENSIONS: Set[str] = {".sql", ".py", ".json", ".yml", ".yaml"}
SQL_EXTENSIONS: Set[str] = {".sql"}
PY_EXTENSIONS: Set[str] = {".py"}
SPEC_EXTENSIONS: Set[str] = {".json", ".yml", ".yaml"}

NON_METRIC_JSON_NAMES: Set[str] = {
    "package.json",
    "package-lock.json",
    "tsconfig.json",
    "trigger-suite.json",
    "eval-suite.json",
    "domains.json",
}

MAX_FILE_BYTES = 2_097_152
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

CASE_ZERO_GUARD_RE = re.compile(
    r"(?i)CASE\s+WHEN[^;]*?(?:=|!=|<>|>)\s*0(?:\.0+)?"
)
NULLIF_OPEN_RE = re.compile(r"(?i)\bNULLIF\s*\(")


def has_nullif_zero_guard(text: str) -> bool:
    """Return True if text contains NULLIF(<expr>, 0) handling nested parentheses."""
    for match in NULLIF_OPEN_RE.finditer(text):
        idx = match.end()
        depth = 1
        top_comma_idx = -1
        while idx < len(text) and depth > 0:
            ch = text[idx]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            elif ch == "," and depth == 1:
                top_comma_idx = idx
            idx += 1
        if depth == 0 and top_comma_idx != -1:
            second_arg = text[top_comma_idx + 1 : idx].strip()
            if re.fullmatch(r"0(?:\.0+)?", second_arg):
                return True
    return False


def has_division_guard(text: str) -> bool:
    return has_nullif_zero_guard(text) or bool(CASE_ZERO_GUARD_RE.search(text))
SQL_DIV_RE = re.compile(
    r"(?P<lhs>[A-Za-z0-9_.)\]'\s]+)\s*/\s*(?P<rhs>(?:\(|[A-Za-z_][A-Za-z0-9_.]*|[0-9]+(?:\.[0-9]+)?))"
)
SQL_LEFT_JOIN_RE = re.compile(r"(?i)\bLEFT\s+(?:OUTER\s+)?JOIN\b")
SQL_AGG_RE = re.compile(r"(?i)\b(?:AVG|SUM)\s*\(")
SQL_COUNT_DISTINCT_RE = re.compile(r"(?i)\bCOUNT\s*\(\s*DISTINCT\b")
SQL_COALESCE_RE = re.compile(r"(?i)\bCOALESCE\s*\(")

NAIVE_TIME_SQL_RE = re.compile(r"(?i)\b(?:CURRENT_DATE\b|NOW\s*\(\s*\))")
NAIVE_TIME_PY_RE = re.compile(r"\bdatetime\.now\s*\(\s*\)")
UTC_HINT_RE = re.compile(
    r"(?i)(AT\s+TIME\s+ZONE\s+'UTC'|timezone\.utc|ZoneInfo\(\s*['\"]UTC['\"]\s*\)|\bUTC\b)"
)

DATE_IDENT_RE = re.compile(
    r"(?i)\b[a-z0-9_]*(?:date|time|ts|_at|day|month|year|window|created|updated|event)\w*\b"
)
INCLUSIVE_GTE_RE = re.compile(r">=")
INCLUSIVE_LTE_RE = re.compile(r"<=")
BETWEEN_DATE_RE = re.compile(r"(?i)\bBETWEEN\b.+\bAND\b")

SQL_KEYWORD_RE = re.compile(
    r"(?i)\b(?:SELECT|FROM|WHERE|GROUP\s+BY|LEFT\s+JOIN|INNER\s+JOIN|SUM\s*\(|AVG\s*\(|COUNT\s*\()\b"
)
METRIC_INDICATOR_KEYS: Set[str] = {
    "metric",
    "metrics",
    "formula",
    "numerator",
    "kpi",
    "calculation_method",
    "type_params",
}
REQUIRED_CRITICAL_FIELDS: Tuple[str, ...] = ("denominator", "grain")
REQUIRED_MODERATE_FIELDS: Tuple[str, ...] = ("owner",)


@dataclass
class Finding:
    severity: str
    code: str
    risk_class: str
    path: str
    line: int
    evidence: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only analytical metric definition auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Target file or directory containing SQL, Python, JSON, or YAML metric definitions.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without exiting non-zero on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format (default: json).",
    )
    return parser.parse_args(argv)


def iter_files(root: Path) -> Iterable[Path]:
    stack: List[Path] = [root]
    while stack:
        current = stack.pop()
        try:
            entries = sorted(current.iterdir(), key=lambda p: p.name)
        except OSError:
            continue
        for entry in entries:
            if entry.is_dir():
                if entry.name not in SKIP_DIRS:
                    stack.append(entry)
            elif entry.is_file() and entry.suffix.lower() in SCAN_EXTENSIONS:
                yield entry


def read_text_safe(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def mask_sql_comments_and_strings(text: str) -> str:
    """Replace SQL comments (--, /* */) and single-quoted string contents with spaces
    while preserving newlines for accurate line numbering."""
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == "-" and nxt == "-":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
        elif ch == "/" and nxt == "*":
            out.append("  ")
            i += 2
            while i < n:
                if text[i] == "*" and i + 1 < n and text[i + 1] == "/":
                    out.append("  ")
                    i += 2
                    break
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
        elif ch == "'":
            out.append("'")
            i += 1
            while i < n:
                if text[i] == "'" and i + 1 < n and text[i + 1] == "'":
                    out.append("  ")
                    i += 2
                    continue
                if text[i] == "'":
                    out.append("'")
                    i += 1
                    break
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
        elif ch == "{" and nxt == "#":
            out.append("  ")
            i += 2
            while i < n:
                if text[i] == "#" and i + 1 < n and text[i + 1] == "}":
                    out.append("  ")
                    i += 2
                    break
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def audit_sql_statements(raw_text: str, rel: str, findings: List[Finding]) -> None:
    masked = mask_sql_comments_and_strings(raw_text)
    raw_lines = raw_text.splitlines()
    masked_lines = masked.splitlines()

    # Check raw division line by line with local statement guard context
    statements = re.split(r";", masked)
    line_cursor = 1
    for stmt in statements:
        stmt_line_count = stmt.count("\n")
        stmt_has_left_join = bool(SQL_LEFT_JOIN_RE.search(stmt))
        stmt_has_agg = bool(SQL_AGG_RE.search(stmt))
        stmt_has_count_distinct = bool(SQL_COUNT_DISTINCT_RE.search(stmt))
        stmt_has_coalesce = bool(SQL_COALESCE_RE.search(stmt))

        if stmt_has_left_join and stmt_has_agg and not (stmt_has_count_distinct and stmt_has_coalesce):
            if not stmt_has_count_distinct:
                join_offset = 0
                for off, sl in enumerate(stmt.splitlines()):
                    if SQL_LEFT_JOIN_RE.search(sl):
                        join_offset = off
                        break
                lineno = min(line_cursor + join_offset, max(1, len(raw_lines)))
                snippet = raw_lines[lineno - 1].strip()[:160] if raw_lines else ""
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="AGG_LEFT_JOIN_FANOUT",
                        risk_class="double-counting",
                        path=rel,
                        line=lineno,
                        evidence=snippet,
                        suggestion="Pre-aggregate 1-to-many LEFT JOIN sources to target grain or guard entity counts with COUNT(DISTINCT ...).",
                    )
                )

        # Check division guards per line within statement
        stmt_guard_global = has_division_guard(stmt)
        for off, sl in enumerate(stmt.splitlines()):
            lineno = line_cursor + off
            if lineno < 1 or lineno > len(raw_lines):
                continue
            raw_line = raw_lines[lineno - 1]
            if "/" in sl:
                # Ignore Jinja closing tags or division by literal non-zero numeric constants like / 100.0
                for m in SQL_DIV_RE.finditer(sl):
                    rhs = m.group("rhs").strip()
                    if re.fullmatch(r"[1-9]\d*(?:\.\d+)?", rhs):
                        continue
                    if not (has_division_guard(sl) or (stmt_guard_global and "NULLIF" in sl.upper())):
                        # Allow guard spanning adjacent lines when CASE WHEN appears directly above
                        window_start = max(0, lineno - 3)
                        window_end = min(len(masked_lines), lineno + 1)
                        local_ctx = "\n".join(masked_lines[window_start:window_end])
                        if has_division_guard(local_ctx):
                            continue
                        findings.append(
                            Finding(
                                severity="CRITICAL",
                                code="UNSAFE_SQL_DIVISION",
                                risk_class="division-by-zero",
                                path=rel,
                                line=lineno,
                                evidence=raw_line.strip()[:160],
                                suggestion="Wrap denominator with NULLIF(denom, 0) or an explicit CASE WHEN denom = 0 THEN NULL guard.",
                            )
                        )
                        break

        # Check naive CURRENT_DATE / NOW() without UTC
        for off, sl in enumerate(stmt.splitlines()):
            lineno = line_cursor + off
            if lineno < 1 or lineno > len(raw_lines):
                continue
            if NAIVE_TIME_SQL_RE.search(sl):
                ctx = "\n".join(
                    raw_lines[max(0, lineno - 2) : min(len(raw_lines), lineno + 1)]
                )
                if not UTC_HINT_RE.search(ctx):
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="NAIVE_TIMEZONE_WINDOW",
                            risk_class="timezone-drift",
                            path=rel,
                            line=lineno,
                            evidence=raw_lines[lineno - 1].strip()[:160],
                            suggestion="Normalize metric window clock expressions explicitly to UTC (e.g. AT TIME ZONE 'UTC').",
                        )
                    )

        # Check inclusive date-window boundaries (>= and <= on date/time filters)
        stmt_lines = stmt.splitlines()
        for off, sl in enumerate(stmt_lines):
            lineno = line_cursor + off
            if lineno < 1 or lineno > len(raw_lines):
                continue
            if not DATE_IDENT_RE.search(sl):
                continue
            has_between = bool(BETWEEN_DATE_RE.search(sl))
            has_line_bound = bool(INCLUSIVE_GTE_RE.search(sl) or INCLUSIVE_LTE_RE.search(sl))
            local_pair = sl
            if has_line_bound and off + 1 < len(stmt_lines):
                nxt = stmt_lines[off + 1]
                if (INCLUSIVE_GTE_RE.search(nxt) or INCLUSIVE_LTE_RE.search(nxt)) and (
                    "AND" in sl.upper() or "AND" in nxt.upper()
                ):
                    local_pair = sl + " " + nxt
            has_both = bool(INCLUSIVE_GTE_RE.search(local_pair) and INCLUSIVE_LTE_RE.search(local_pair))
            if has_both or has_between:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="INCLUSIVE_DATE_BOUNDARY",
                        risk_class="window-overlap",
                        path=rel,
                        line=lineno,
                        evidence=raw_lines[lineno - 1].strip()[:160],
                        suggestion="Use half-open window boundaries (>= start AND < end) to avoid double-counting boundary events.",
                    )
                )

        line_cursor += stmt_line_count


def audit_python(text: str, rel: str, findings: List[Finding]) -> None:
    lines = text.splitlines()
    for lineno, raw_line in enumerate(lines, start=1):
        stripped = raw_line.lstrip()
        if stripped.startswith("#"):
            continue
        snippet = raw_line.strip()[:160]

        if NAIVE_TIME_PY_RE.search(raw_line) and not UTC_HINT_RE.search(raw_line):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="NAIVE_TIMEZONE_WINDOW",
                    risk_class="timezone-drift",
                    path=rel,
                    line=lineno,
                    evidence=snippet,
                    suggestion="Use datetime.now(timezone.utc) for deterministic UTC metric windows.",
                )
            )

        if DATE_IDENT_RE.search(raw_line):
            has_line_bound = bool(INCLUSIVE_GTE_RE.search(raw_line) or INCLUSIVE_LTE_RE.search(raw_line))
            local = raw_line
            if has_line_bound and lineno < len(lines):
                nxt = lines[lineno]
                if (INCLUSIVE_GTE_RE.search(nxt) or INCLUSIVE_LTE_RE.search(nxt)) and (
                    "and" in raw_line.lower() or "and" in nxt.lower()
                ):
                    local = raw_line + " " + nxt
            if INCLUSIVE_GTE_RE.search(local) and INCLUSIVE_LTE_RE.search(local):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="INCLUSIVE_DATE_BOUNDARY",
                        risk_class="window-overlap",
                        path=rel,
                        line=lineno,
                        evidence=snippet,
                        suggestion="Use half-open date windows (>= start and < end) across consecutive reporting periods.",
                    )
                )

        if SQL_KEYWORD_RE.search(raw_line) and NAIVE_TIME_SQL_RE.search(raw_line) and not UTC_HINT_RE.search(raw_line):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="NAIVE_TIMEZONE_WINDOW",
                    risk_class="timezone-drift",
                    path=rel,
                    line=lineno,
                    evidence=snippet,
                    suggestion="Normalize embedded SQL window timestamps explicitly to UTC.",
                )
            )

        if SQL_KEYWORD_RE.search(raw_line) and "/" in raw_line and not has_division_guard(raw_line):
            # Ignore URLs and file paths inside strings
            if "://" not in raw_line:
                m = SQL_DIV_RE.search(raw_line)
                if m and not re.fullmatch(r"[1-9]\d*(?:\.\d+)?", m.group("rhs").strip()):
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="UNSAFE_SQL_DIVISION",
                            risk_class="division-by-zero",
                            path=rel,
                            line=lineno,
                            evidence=snippet,
                            suggestion="Wrap SQL denominator with NULLIF(denom, 0) or explicit zero-check.",
                        )
                    )


def check_metric_dict(
    entry: Dict[str, Any], rel: str, lineno: int, label: str, findings: List[Finding]
) -> None:
    keys = {str(k).strip().lower() for k in entry.keys()}
    for req in REQUIRED_CRITICAL_FIELDS:
        val = entry.get(req)
        if req not in keys or (val is None and req != "denominator") or (isinstance(val, str) and not val.strip()):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_METRIC_SPEC_FIELD",
                    risk_class="spec-completeness",
                    path=rel,
                    line=lineno,
                    evidence=f"Metric '{label}' is missing required field '{req}'.",
                    suggestion=f"Add explicit '{req}' to metric spec '{label}' before publishing.",
                )
            )
    for req in REQUIRED_MODERATE_FIELDS:
        val = entry.get(req)
        if req not in keys or val is None or (isinstance(val, str) and not val.strip()):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_METRIC_SPEC_FIELD",
                    risk_class="spec-completeness",
                    path=rel,
                    line=lineno,
                    evidence=f"Metric '{label}' is missing required field '{req}'.",
                    suggestion=f"Assign an accountable '{req}' on metric spec '{label}'.",
                )
            )


def looks_like_metric_object(obj: Dict[str, Any]) -> bool:
    keys = {str(k).strip().lower() for k in obj.keys()}
    if keys & METRIC_INDICATOR_KEYS:
        return True
    if "name" in keys and bool(keys & {"sql", "expression", "formula", "denominator", "grain"}):
        return True
    return False


def audit_json_spec(text: str, rel: str, path: Path, findings: List[Finding]) -> None:
    if path.name.lower() in NON_METRIC_JSON_NAMES:
        return
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return

    if isinstance(data, dict):
        if isinstance(data.get("metrics"), list):
            for idx, item in enumerate(data["metrics"], start=1):
                if isinstance(item, dict):
                    label = str(item.get("name") or f"metrics[{idx}]")
                    check_metric_dict(item, rel, 1, label, findings)
            return
        if isinstance(data.get("metrics"), dict):
            for name, item in data["metrics"].items():
                if isinstance(item, dict):
                    check_metric_dict(item, rel, 1, str(name), findings)
            return
        if looks_like_metric_object(data):
            label = str(data.get("name") or data.get("metric") or path.stem)
            check_metric_dict(data, rel, 1, label, findings)


def parse_yaml_metric_blocks(text: str) -> List[Tuple[str, int, Dict[str, str]]]:
    """Minimal stdlib YAML extractor for metric definitions under `metrics:` lists or flat metric files."""
    lines = text.splitlines()
    blocks: List[Tuple[str, int, Dict[str, str]]] = []

    in_metrics = False
    metrics_indent = -1
    current_fields: Dict[str, str] | None = None
    current_line = 1
    current_name = ""

    def flush() -> None:
        nonlocal current_fields, current_name, current_line
        if current_fields is not None:
            label = current_name or current_fields.get("name") or "unnamed"
            blocks.append((label, current_line, current_fields))
            current_fields = None
            current_name = ""

    for lineno, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))

        if re.match(r"^metrics\s*:\s*$", stripped):
            flush()
            in_metrics = True
            metrics_indent = indent
            continue

        if in_metrics:
            if indent <= metrics_indent and not stripped.startswith("- "):
                flush()
                in_metrics = False
                continue
            if stripped.startswith("- "):
                flush()
                current_fields = {}
                current_line = lineno
                rest = stripped[2:].strip()
                if ":" in rest:
                    k, v = rest.split(":", 1)
                    key = k.strip().lower()
                    val = v.strip().strip("'\"")
                    current_fields[key] = val
                    if key == "name":
                        current_name = val
                continue
            if current_fields is not None and ":" in stripped:
                k, v = stripped.split(":", 1)
                key = k.strip().lower()
                val = v.strip().strip("'\"")
                current_fields[key] = val
                if key == "name" and not current_name:
                    current_name = val

    flush()
    if blocks:
        return blocks

    # Fallback: single flat metric YAML file
    flat: Dict[str, str] = {}
    for raw in lines:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if len(raw) - len(raw.lstrip(" ")) == 0 and ":" in stripped:
            k, v = stripped.split(":", 1)
            flat[k.strip().lower()] = v.strip().strip("'\"")
    if looks_like_metric_object(flat):
        label = flat.get("name") or flat.get("metric") or "metric"
        return [(label, 1, flat)]
    return []


def audit_yaml_spec(text: str, rel: str, path: Path, findings: List[Finding]) -> None:
    lower_parts = {p.lower() for p in path.parts}
    if ".github" in lower_parts or "workflows" in lower_parts:
        return
    for label, lineno, fields in parse_yaml_metric_blocks(text):
        check_metric_dict(fields, rel, lineno, label, findings)


def format_text(payload: Dict[str, object]) -> str:
    summary = payload["summary"]
    assert isinstance(summary, dict)
    lines = [
        f"Metric Definition Audit: {payload['target']}",
        (
            f"Verdict: {summary['verdict']} | "
            f"files={summary['files_scanned']} | "
            f"critical={summary['critical']} | "
            f"moderate={summary['moderate']} | "
            f"minor={summary['minor']} | "
            f"dry_run={payload['dry_run']}"
        ),
    ]
    findings = payload["findings"]
    assert isinstance(findings, list)
    for item in findings:
        assert isinstance(item, dict)
        lines.append(
            f"[{item['severity']}] {item['code']} ({item['risk_class']}) "
            f"{item['path']}:{item['line']} - {item['evidence']} | Fix: {item['suggestion']}"
        )
    if not findings:
        lines.append("No metric integrity issues detected.")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target_path)
    if not target.exists():
        sys.stderr.write(f"Error: target path does not exist: {target}\n")
        return 2

    single_file = target.is_file()
    files = [target] if single_file else list(iter_files(target))
    base_dir = target.parent if single_file else target

    findings: List[Finding] = []
    files_scanned = 0

    for file_path in files:
        ext = file_path.suffix.lower()
        if ext not in SCAN_EXTENSIONS:
            continue
        text = read_text_safe(file_path)
        if text is None:
            continue
        files_scanned += 1
        try:
            rel = file_path.relative_to(base_dir).as_posix()
        except ValueError:
            rel = file_path.name

        if ext in SQL_EXTENSIONS:
            audit_sql_statements(text, rel, findings)
        elif ext in PY_EXTENSIONS:
            audit_python(text, rel, findings)
        elif ext == ".json":
            audit_json_spec(text, rel, file_path, findings)
        elif ext in (".yml", ".yaml"):
            audit_yaml_spec(text, rel, file_path, findings)

    findings.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.path, f.line, f.code))
    critical = sum(1 for f in findings if f.severity == "CRITICAL")
    moderate = sum(1 for f in findings if f.severity == "MODERATE")
    minor = sum(1 for f in findings if f.severity == "MINOR")
    verdict = "BLOCKED" if critical > 0 else ("NEEDS-FIX" if (moderate + minor) > 0 else "VALID")

    payload = {
        "target": str(target),
        "dry_run": bool(args.dry_run),
        "status": "PASS" if (args.dry_run or critical == 0) else "FAIL",
        "summary": {
            "verdict": verdict,
            "files_scanned": files_scanned,
            "critical": critical,
            "moderate": moderate,
            "minor": minor,
        },
        "findings": [asdict(f) for f in findings],
    }

    if args.format == "json":
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    else:
        sys.stdout.write(format_text(payload) + "\n")

    if args.dry_run or critical == 0:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
