#!/usr/bin/env python3
"""Deterministic, offline, read-only ETL pipeline reliability auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.
Zero network calls, zero subprocesses, zero dynamic code execution.

Scans .py, .sql, .yml, and .yaml files for:
  - TRUNCATE + INSERT without transaction wrapper (CRITICAL)
  - Swallowed row-parse errors without dead-letter logging (CRITICAL)
  - Direct open(..., "w") overwrite without atomic temp+replace (MODERATE)
  - INSERT INTO without ON CONFLICT / MERGE / idempotency guard (MODERATE)
  - Hardcoded /tmp/ or Windows drive data paths (MODERATE)
  - Unbounded SELECT * extraction without watermark/partition filter (MODERATE)
  - Missing schema validation at ingest in Python readers (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target path
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Set, Tuple

TARGET_EXTENSIONS: Set[str] = {".py", ".sql", ".yml", ".yaml"}
DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

TRUNCATE_RE = re.compile(r"\bTRUNCATE\s+(?:TABLE\s+)?[A-Za-z0-9_.\"`]+", re.IGNORECASE)
INSERT_INTO_RE = re.compile(r"\bINSERT\s+(?:OR\s+(?:IGNORE|REPLACE)\s+|IGNORE\s+)?INTO\s+([A-Za-z0-9_.\"`]+)", re.IGNORECASE)
SELECT_STAR_RE = re.compile(r"\bSELECT\s+\*\s+FROM\s+([A-Za-z0-9_.\"`]+)", re.IGNORECASE)

SQL_TX_BEGIN_RE = re.compile(r"\b(?:BEGIN(?:\s+TRANSACTION)?|START\s+TRANSACTION)\b", re.IGNORECASE)
SQL_TX_COMMIT_RE = re.compile(r"\bCOMMIT(?:\s+TRANSACTION)?\b", re.IGNORECASE)
PY_TX_RE = re.compile(
    r"(?:\bwith\s+[^\n:]*\.(?:begin|transaction)\s*\(|\bwith\s+(?:conn|connection|tx|txn|session)\s*:|\btransactional\s*:\s*true\b|\batomic\s*:\s*true\b)",
    re.IGNORECASE,
)

IDEMPOTENCY_GUARD_RE = re.compile(
    r"\b(?:ON\s+CONFLICT|MERGE\s+INTO|MERGE\b|ON\s+DUPLICATE\s+KEY|INSERT\s+OR\s+IGNORE|INSERT\s+OR\s+REPLACE|INSERT\s+IGNORE|UPSERT|WHERE\s+NOT\s+EXISTS)\b",
    re.IGNORECASE,
)
BOUND_FILTER_RE = re.compile(
    r"\b(?:WHERE|LIMIT|FETCH\s+FIRST|SAMPLE|TABLESAMPLE|PARTITION|updated_at|created_at|event_date|ingestion_date|watermark|ds\s*=)\b",
    re.IGNORECASE,
)
SQL_SWALLOW_RE = re.compile(r"\bEXCEPTION\s+WHEN\b[\s\S]{0,120}\bTHEN\s+NULL\s*;", re.IGNORECASE)
YAML_SWALLOW_RE = re.compile(
    r"\b(?:ignore_errors\s*:\s*true|continue_on_error\s*:\s*true|on_error\s*:\s*(?:skip|ignore|continue))\b",
    re.IGNORECASE,
)
DLQ_TOKEN_RE = re.compile(r"\b(?:dlq|dead_letter|deadletter|quarantine|rejects?)\b", re.IGNORECASE)
LOCAL_PATH_TMP_RE = re.compile(r"(?:/var)?/tmp/[^\s\"'`,;)\]}]+")
LOCAL_PATH_WIN_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:(?:\\|/(?!/))[^\s\"'`,;)\]}]*")

PY_INGEST_RE = re.compile(
    r"\b(?:read_csv|read_parquet|read_json|read_table|csv\.reader|csv\.DictReader|json\.load|json\.loads)\s*\("
)
PY_SCHEMA_CHECK_RE = re.compile(
    r"\b(?:schema|validate|validator|pydantic|pandera|jsonschema|great_expectations|expected_cols|expected_columns|required_columns|assert\b)",
    re.IGNORECASE,
)


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    line: int
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only ETL pipeline reliability auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Target ETL file or directory containing .py, .sql, .yml/.yaml scripts.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without failing on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    parser.add_argument(
        "--ignore",
        default="",
        help="Comma-separated extra directory names to skip alongside defaults.",
    )
    return parser.parse_args(argv)


def collect_target_files(target: Path, extra_ignores: Set[str]) -> List[Path]:
    if target.is_file():
        return [target] if target.suffix.lower() in TARGET_EXTENSIONS else []

    ignored = set(DEFAULT_IGNORED_DIRS) | extra_ignores
    results: List[Path] = []

    def walk_dir(current: Path) -> None:
        try:
            entries = sorted(current.iterdir(), key=lambda p: p.name)
        except OSError:
            return
        for entry in entries:
            if entry.is_symlink():
                continue
            if entry.is_dir():
                if entry.name in ignored:
                    continue
                walk_dir(entry)
            elif entry.is_file() and entry.suffix.lower() in TARGET_EXTENSIONS:
                results.append(entry)

    walk_dir(target)
    return results


def is_comment_line(line: str, ext: str) -> bool:
    stripped = line.lstrip()
    if ext == ".sql":
        return stripped.startswith("--")
    return stripped.startswith("#")


def strip_sql_block_comments(text: str) -> str:
    def _blank(match: re.Match[str]) -> str:
        return "\n" * match.group(0).count("\n")

    return re.sub(r"/\*[\s\S]*?\*/", _blank, text)


def line_number_for_offset(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def has_transaction_wrapper(text: str, ext: str) -> bool:
    if SQL_TX_BEGIN_RE.search(text) and SQL_TX_COMMIT_RE.search(text):
        return True
    if ext == ".py":
        if PY_TX_RE.search(text):
            return True
        if re.search(r"\.rollback\s*\(", text) and re.search(r"\.commit\s*\(", text):
            return True
    if ext in (".yml", ".yaml"):
        if PY_TX_RE.search(text):
            return True
    return False


def check_truncate_and_insert(cleaned: str, ext: str, rel: str, findings: List[Finding]) -> None:
    trunc_match = TRUNCATE_RE.search(cleaned)
    insert_match = INSERT_INTO_RE.search(cleaned)
    if not (trunc_match and insert_match):
        return
    if has_transaction_wrapper(cleaned, ext):
        return
    ln = line_number_for_offset(cleaned, trunc_match.start())
    findings.append(
        Finding(
            severity="CRITICAL",
            code="NON_ATOMIC_TRUNCATE_INSERT",
            path=rel,
            line=ln,
            message="File runs TRUNCATE and INSERT without an explicit transaction wrapper.",
            suggestion="Wrap TRUNCATE/DELETE + INSERT inside BEGIN...COMMIT (or engine-safe staging swap).",
        )
    )


def check_inserts_idempotency(lines: List[str], cleaned: str, ext: str, rel: str, findings: List[Finding]) -> None:
    for match in INSERT_INTO_RE.finditer(cleaned):
        ln = line_number_for_offset(cleaned, match.start())
        if ln - 1 < len(lines) and is_comment_line(lines[ln - 1], ext):
            continue
        start = match.start()
        stmt_end = cleaned.find(";", start)
        if stmt_end == -1:
            stmt_end = min(len(cleaned), start + 600)
        window = cleaned[start:stmt_end]
        # Also inspect immediate prior lines for DELETE FROM same table pattern
        prev_start = max(0, start - 300)
        prev_window = cleaned[prev_start:start]
        table_name = match.group(1)
        has_guard = bool(IDEMPOTENCY_GUARD_RE.search(window))
        has_preceding_delete = bool(
            re.search(rf"\bDELETE\s+FROM\s+{re.escape(table_name)}\b", prev_window, re.IGNORECASE)
            and has_transaction_wrapper(cleaned, ext)
        )
        if not has_guard and not has_preceding_delete:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="NON_IDEMPOTENT_INSERT",
                    path=rel,
                    line=ln,
                    message=f"INSERT INTO {table_name} lacks ON CONFLICT, MERGE, or deduplication guard.",
                    suggestion="Use MERGE/ON CONFLICT on a confirmed unique key or transactional DELETE+INSERT.",
                )
            )


def check_unbounded_selects(lines: List[str], cleaned: str, ext: str, rel: str, findings: List[Finding]) -> None:
    for match in SELECT_STAR_RE.finditer(cleaned):
        ln = line_number_for_offset(cleaned, match.start())
        if ln - 1 < len(lines) and is_comment_line(lines[ln - 1], ext):
            continue
        start = match.start()
        stmt_end = cleaned.find(";", start)
        if stmt_end == -1:
            stmt_end = min(len(cleaned), start + 400)
        # Bound Python inline SQL strings at closing quote on same or later lines
        window = cleaned[start:stmt_end]
        if not BOUND_FILTER_RE.search(window):
            table_name = match.group(1)
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="UNBOUNDED_SELECT_STAR",
                    path=rel,
                    line=ln,
                    message=f"Unbounded SELECT * FROM {table_name} without watermark, partition, or WHERE/LIMIT filter.",
                    suggestion="Project explicit columns and filter by watermark or partition key.",
                )
            )


def check_hardcoded_paths(lines: List[str], ext: str, rel: str, findings: List[Finding]) -> None:
    for idx, line in enumerate(lines, start=1):
        if is_comment_line(line, ext):
            continue
        tmp_hit = LOCAL_PATH_TMP_RE.search(line)
        win_hit = LOCAL_PATH_WIN_RE.search(line)
        if tmp_hit:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="HARDCODED_LOCAL_PATH",
                    path=rel,
                    line=idx,
                    message=f"Hardcoded local temp path detected: '{tmp_hit.group(0)}'.",
                    suggestion="Parameterize data paths via config/CLI args or object-store URIs.",
                )
            )
        elif win_hit:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="HARDCODED_LOCAL_PATH",
                    path=rel,
                    line=idx,
                    message=f"Hardcoded Windows local drive path detected: '{win_hit.group(0)}'.",
                    suggestion="Parameterize data paths via config/CLI args or portable URIs.",
                )
            )


def is_swallowing_body(stmts: List[ast.stmt]) -> bool:
    if not stmts:
        return True
    for stmt in stmts:
        if isinstance(stmt, (ast.Pass, ast.Continue)):
            continue
        if (
            isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and stmt.value.value is Ellipsis
        ):
            continue
        return False
    return True


def scope_has_atomic_write(scope_node: ast.AST) -> bool:
    text_hits = {"namedtemporaryfile", "mkstemp", "replace", "rename", "move"}
    for node in ast.walk(scope_node):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id.lower() in text_hits:
                return True
            if isinstance(node.func, ast.Attribute) and node.func.attr.lower() in text_hits:
                return True
    return False


def call_is_write_open(call: ast.Call) -> Tuple[bool, str]:
    is_open = False
    is_path_open = False
    if isinstance(call.func, ast.Name) and call.func.id == "open":
        is_open = True
    elif isinstance(call.func, ast.Attribute) and call.func.attr == "open":
        is_path_open = True
    if not (is_open or is_path_open):
        return False, ""

    mode_val: str | None = None
    if is_open and len(call.args) >= 2 and isinstance(call.args[1], ast.Constant) and isinstance(call.args[1].value, str):
        mode_val = call.args[1].value
    elif is_path_open and len(call.args) >= 1 and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str):
        mode_val = call.args[0].value
    for kw in call.keywords:
        if kw.arg == "mode" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
            mode_val = kw.value.value

    if mode_val is None or "w" not in mode_val:
        return False, ""

    # Skip obvious temp file path literals ending in .tmp
    if is_open and call.args and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str):
        if call.args[0].value.lower().endswith(".tmp"):
            return False, ""
    return True, mode_val


def audit_python_ast(text: str, rel: str, findings: List[Finding]) -> bool:
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError:
        return False

    # Check swallowed exceptions
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and is_swallowing_body(node.body):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="SWALLOWED_ROW_ERROR",
                    path=rel,
                    line=node.lineno,
                    message="Exception handler swallows errors (pass/continue/...) without dead-letter logging.",
                    suggestion="Route failed records to a dead-letter queue/sink with context and track reject counts.",
                )
            )

    # Check unsafe direct overwrites per function/class/module scope
    checked_calls: Set[int] = set()
    scopes: List[ast.AST] = [
        node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    scopes.append(tree)

    for scope in scopes:
        has_atomic = scope_has_atomic_write(scope)
        for node in ast.walk(scope):
            if not isinstance(node, ast.Call):
                continue
            call_id = id(node)
            if call_id in checked_calls:
                continue
            if scope is not tree:
                # Mark as handled by its enclosing function scope
                is_write, mode = call_is_write_open(node)
                if is_write:
                    checked_calls.add(call_id)
                    if not has_atomic:
                        findings.append(
                            Finding(
                                severity="MODERATE",
                                code="UNSAFE_DIRECT_OVERWRITE",
                                path=rel,
                                line=node.lineno,
                                message=f"Direct file open(..., '{mode}') overwrites target without atomic temp-file + replace.",
                                suggestion="Write to a temp file in the destination directory, then atomically replace target.",
                            )
                        )
            else:
                is_write, mode = call_is_write_open(node)
                if is_write:
                    checked_calls.add(call_id)
                    if not has_atomic:
                        findings.append(
                            Finding(
                                severity="MODERATE",
                                code="UNSAFE_DIRECT_OVERWRITE",
                                path=rel,
                                line=node.lineno,
                                message=f"Direct file open(..., '{mode}') overwrites target without atomic temp-file + replace.",
                                suggestion="Write to a temp file in the destination directory, then atomically replace target.",
                            )
                        )
    return True


def audit_python_regex_fallback(lines: List[str], rel: str, findings: List[Finding]) -> None:
    swallow_re = re.compile(r"^\s*except\b.*:\s*(?:pass|continue|\.\.\.)\s*$")
    open_w_re = re.compile(r"\bopen\s*\([^)]*[\"']w[bt+]*[\"']")
    has_atomic = bool(re.search(r"\b(?:NamedTemporaryFile|mkstemp|replace|rename|shutil\.move)\b", "\n".join(lines)))
    for idx, line in enumerate(lines, start=1):
        if is_comment_line(line, ".py"):
            continue
        if swallow_re.search(line):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="SWALLOWED_ROW_ERROR",
                    path=rel,
                    line=idx,
                    message="Exception handler swallows errors without dead-letter logging.",
                    suggestion="Route failed records to a dead-letter queue/sink with context.",
                )
            )
        if open_w_re.search(line) and not has_atomic:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="UNSAFE_DIRECT_OVERWRITE",
                    path=rel,
                    line=idx,
                    message="Direct file overwrite open(..., 'w') without atomic temp-file + replace.",
                    suggestion="Write to a temp file in the destination directory, then atomically replace target.",
                )
            )


def audit_file(fpath: Path, root: Path) -> List[Finding]:
    findings: List[Finding] = []
    rel = fpath.as_posix() if root == fpath else fpath.relative_to(root).as_posix()
    ext = fpath.suffix.lower()

    try:
        text = fpath.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return findings

    lines = text.splitlines()
    cleaned = strip_sql_block_comments(text) if ext == ".sql" else text

    check_truncate_and_insert(cleaned, ext, rel, findings)
    check_inserts_idempotency(lines, cleaned, ext, rel, findings)
    check_unbounded_selects(lines, cleaned, ext, rel, findings)
    check_hardcoded_paths(lines, ext, rel, findings)

    if ext == ".py":
        parsed_ok = audit_python_ast(text, rel, findings)
        if not parsed_ok:
            audit_python_regex_fallback(lines, rel, findings)
        if PY_INGEST_RE.search(text) and not PY_SCHEMA_CHECK_RE.search(text):
            findings.append(
                Finding(
                    severity="MINOR",
                    code="MISSING_SCHEMA_VALIDATION",
                    path=rel,
                    line=1,
                    message="Data ingestion calls found without explicit schema or contract validation checks.",
                    suggestion="Validate required columns, data types, and row counts before transforming or loading.",
                )
            )
    elif ext == ".sql":
        for match in SQL_SWALLOW_RE.finditer(cleaned):
            ln = line_number_for_offset(cleaned, match.start())
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="SWALLOWED_ROW_ERROR",
                    path=rel,
                    line=ln,
                    message="SQL EXCEPTION handler discards errors with THEN NULL without dead-letter logging.",
                    suggestion="Log failed rows/errors to a dead-letter audit table or re-raise the exception.",
                )
            )
    elif ext in (".yml", ".yaml"):
        has_dlq = bool(DLQ_TOKEN_RE.search(text))
        for match in YAML_SWALLOW_RE.finditer(text):
            ln = line_number_for_offset(text, match.start())
            if is_comment_line(lines[ln - 1], ext):
                continue
            if not has_dlq:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="SWALLOWED_ROW_ERROR",
                        path=rel,
                        line=ln,
                        message=f"Pipeline config ignores errors ('{match.group(0)}') without dead-letter routing.",
                        suggestion="Configure a dead-letter/quarantine destination and alert threshold.",
                    )
                )

    return findings


def audit_target(target: Path, extra_ignores: Set[str], dry_run: bool) -> Dict[str, Any]:
    files = collect_target_files(target, extra_ignores)
    all_findings: List[Finding] = []
    for fpath in files:
        all_findings.extend(audit_file(fpath, target))

    all_findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.path, item.line))
    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in all_findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif all_findings:
        status = "findings"
    else:
        status = "clean"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1

    return {
        "status": status,
        "dry_run": dry_run,
        "target": target.as_posix(),
        "summary": {
            "files_scanned": len(files),
            "total_findings": len(all_findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in all_findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        f"ETL Pipeline Reliability Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']}"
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
                f"{item['severity']} | {item['code']} | {item['path']}:{item['line']} | {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target_path).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target_path}\n")
        return 2
    if target.is_file() and target.suffix.lower() not in TARGET_EXTENSIONS:
        sys.stderr.write(
            f"error: unsupported file extension for {args.target_path}; expected .py, .sql, .yml, or .yaml\n"
        )
        return 2

    extra_ignores = {part.strip() for part in args.ignore.split(",") if part.strip()}
    report = audit_target(target=target, extra_ignores=extra_ignores, dry_run=args.dry_run)

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
