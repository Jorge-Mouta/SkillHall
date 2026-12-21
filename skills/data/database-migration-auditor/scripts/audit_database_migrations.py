#!/usr/bin/env python3
"""Deterministic, offline, read-only database migration safety auditor.

Python 3.10+ stdlib only. Never modifies, executes, or connects to databases.

Scans .sql (including Prisma migration.sql) and Python Alembic migration .py files for:
  - DROP TABLE / DROP DATABASE / TRUNCATE in forward path (CRITICAL)
  - DROP COLUMN in forward path (CRITICAL)
  - DELETE FROM or UPDATE ... SET without WHERE in forward path (CRITICAL)
  - CREATE INDEX without CONCURRENTLY in .sql forward path (MODERATE)
  - ALTER TABLE ... ADD COLUMN ... NOT NULL without DEFAULT (MODERATE)
  - Missing SQL down/rollback section or empty Alembic downgrade() body (MODERATE)
  - Missing ENABLE ROW LEVEL SECURITY on CREATE TABLE when --require-rls is set (MODERATE)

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
from typing import Dict, List, Optional, Sequence, Set, Tuple

SKIP_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
}

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

DOWN_MARKER_RE = re.compile(
    r"^\s*--\s*(?:(?:\+goose\s+)?down|migrate\s*:\s*down|rollback|@rollback|@undo)\b.*$",
    re.IGNORECASE | re.MULTILINE,
)

UP_MARKER_RE = re.compile(
    r"^\s*--\s*(?:(?:\+goose\s+)?up|migrate\s*:\s*up)\b.*$",
    re.IGNORECASE | re.MULTILINE,
)

DROP_TABLE_RE = re.compile(r"\bDROP\s+TABLE\b", re.IGNORECASE)
DROP_DATABASE_RE = re.compile(r"\bDROP\s+(?:DATABASE|SCHEMA)\b", re.IGNORECASE)
TRUNCATE_RE = re.compile(r"\bTRUNCATE\s+(?:TABLE\s+)?[a-zA-Z0-9_.\"`\[\]]+", re.IGNORECASE)
DROP_COLUMN_RE = re.compile(
    r"\bALTER\s+TABLE\b[\s\S]*?\bDROP\s+(?:COLUMN\s+)?(?:IF\s+EXISTS\s+)?[a-zA-Z0-9_\"`\[\]]+",
    re.IGNORECASE,
)
DELETE_FROM_RE = re.compile(r"^\s*(?:WITH\b[\s\S]+?\)\s*)?DELETE\s+FROM\b", re.IGNORECASE)
UPDATE_SET_RE = re.compile(r"^\s*(?:WITH\b[\s\S]+?\)\s*)?UPDATE\b[\s\S]+?\bSET\b", re.IGNORECASE)
WHERE_RE = re.compile(r"\bWHERE\b", re.IGNORECASE)
CREATE_INDEX_RE = re.compile(
    r"\bCREATE\s+(?:UNIQUE\s+)?INDEX\b(?!\s+CONCURRENTLY\b)",
    re.IGNORECASE,
)
ADD_COL_NOT_NULL_RE = re.compile(
    r"\bADD\s+(?:COLUMN\s+)?(?:IF\s+NOT\s+EXISTS\s+)?[a-zA-Z0-9_\"`\[\]]+[^,;]*\bNOT\s+NULL\b",
    re.IGNORECASE,
)
DEFAULT_RE = re.compile(r"\bDEFAULT\b", re.IGNORECASE)
CREATE_TABLE_RE = re.compile(
    r"\bCREATE\s+(?:UNLOGGED\s+|TEMP(?:ORARY)?\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([a-zA-Z0-9_.\"`\[\]]+)",
    re.IGNORECASE,
)
ENABLE_RLS_RE = re.compile(
    r"\bALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?([a-zA-Z0-9_.\"`\[\]]+)\s+ENABLE\s+ROW\s+LEVEL\s+SECURITY\b",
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
        description="Offline database migration safety auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Path to a migration file or directory to scan (default: current directory).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without failing on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--require-rls",
        action="store_true",
        help="Flag CREATE TABLE statements lacking ENABLE ROW LEVEL SECURITY as MODERATE.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    return parser.parse_args(argv)


def normalize_ident(raw: str) -> str:
    cleaned = raw.strip().strip(";").strip()
    parts = [p.strip().strip('"').strip("`").strip("[]") for p in cleaned.split(".")]
    return parts[-1].lower() if parts else cleaned.lower()


def strip_sql_comments_preserve_lines(sql: str) -> str:
    """Replace SQL line and block comments with spaces while preserving newlines and string literals."""
    out: List[str] = []
    i = 0
    n = len(sql)
    in_single = False
    in_double = False
    dollar_tag: Optional[str] = None

    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""

        if dollar_tag is not None:
            if sql.startswith(dollar_tag, i):
                out.append(dollar_tag)
                i += len(dollar_tag)
                dollar_tag = None
            else:
                out.append(ch)
                i += 1
            continue

        if in_single:
            out.append(ch)
            if ch == "'" and nxt == "'":
                out.append(nxt)
                i += 2
                continue
            if ch == "'":
                in_single = False
            i += 1
            continue

        if in_double:
            out.append(ch)
            if ch == '"':
                in_double = False
            i += 1
            continue

        if ch == "-" and nxt == "-":
            while i < n and sql[i] != "\n":
                out.append(" ")
                i += 1
            continue

        if ch == "/" and nxt == "*":
            out.append(" ")
            out.append(" ")
            i += 2
            while i < n:
                if sql[i] == "*" and (i + 1 < n and sql[i + 1] == "/"):
                    out.append(" ")
                    out.append(" ")
                    i += 2
                    break
                out.append("\n" if sql[i] == "\n" else " ")
                i += 1
            continue

        if ch == "'":
            in_single = True
            out.append(ch)
            i += 1
            continue

        if ch == '"':
            in_double = True
            out.append(ch)
            i += 1
            continue

        if ch == "$":
            match = re.match(r"\$[a-zA-Z0-9_]*\$", sql[i:])
            if match:
                tag = match.group(0)
                dollar_tag = tag
                out.append(tag)
                i += len(tag)
                continue

        out.append(ch)
        i += 1

    return "".join(out)


def split_sql_statements(sql: str) -> List[Tuple[str, int]]:
    """Split comment-stripped SQL into (statement, 1-based start line) tuples."""
    statements: List[Tuple[str, int]] = []
    buf: List[str] = []
    line = 1
    stmt_start_line: Optional[int] = None
    in_single = False
    in_double = False
    dollar_tag: Optional[str] = None
    i = 0
    n = len(sql)

    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""

        if stmt_start_line is None and not ch.isspace() and ch != ";":
            stmt_start_line = line

        if dollar_tag is not None:
            if sql.startswith(dollar_tag, i):
                buf.append(dollar_tag)
                line += dollar_tag.count("\n")
                i += len(dollar_tag)
                dollar_tag = None
            else:
                buf.append(ch)
                if ch == "\n":
                    line += 1
                i += 1
            continue

        if in_single:
            buf.append(ch)
            if ch == "'" and nxt == "'":
                buf.append(nxt)
                i += 2
                continue
            if ch == "'":
                in_single = False
            if ch == "\n":
                line += 1
            i += 1
            continue

        if in_double:
            buf.append(ch)
            if ch == '"':
                in_double = False
            if ch == "\n":
                line += 1
            i += 1
            continue

        if ch == "'":
            in_single = True
            buf.append(ch)
            i += 1
            continue

        if ch == '"':
            in_double = True
            buf.append(ch)
            i += 1
            continue

        if ch == "$":
            match = re.match(r"\$[a-zA-Z0-9_]*\$", sql[i:])
            if match:
                tag = match.group(0)
                dollar_tag = tag
                buf.append(tag)
                i += len(tag)
                continue

        if ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                statements.append((stmt, stmt_start_line or line))
            buf = []
            stmt_start_line = None
            i += 1
            continue

        buf.append(ch)
        if ch == "\n":
            line += 1
        i += 1

    tail = "".join(buf).strip()
    if tail:
        statements.append((tail, stmt_start_line or line))
    return statements


def split_up_down_sql(raw_sql: str) -> Tuple[str, Optional[str]]:
    """Split a SQL migration into forward (UP) and optional rollback (DOWN) bodies."""
    match = DOWN_MARKER_RE.search(raw_sql)
    if not match:
        return raw_sql, None
    up_part = raw_sql[: match.start()]
    down_part = raw_sql[match.end() :]
    return up_part, down_part


def audit_sql_statements(
    raw_sql: str,
    rel_path: str,
    require_rls: bool,
    check_rollback: bool,
    check_non_concurrent_index: bool,
    base_line: int = 1,
) -> List[Finding]:
    findings: List[Finding] = []
    up_raw, down_raw = split_up_down_sql(raw_sql) if check_rollback else (raw_sql, None)
    up_clean = strip_sql_comments_preserve_lines(up_raw)
    statements = split_sql_statements(up_clean)

    created_tables: List[Tuple[str, int]] = []
    rls_enabled_tables: Set[str] = set()

    for stmt, rel_line in statements:
        line_no = base_line + rel_line - 1
        compact = " ".join(stmt.split())

        if DROP_DATABASE_RE.search(compact):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="DROP_DATABASE",
                    path=rel_path,
                    line=line_no,
                    message="Destructive DROP DATABASE or DROP SCHEMA statement in forward migration.",
                    suggestion="Remove from automated migrations; require explicit backup verification and manual approval.",
                )
            )
        if DROP_TABLE_RE.search(compact):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="DROP_TABLE",
                    path=rel_path,
                    line=line_no,
                    message="Destructive DROP TABLE statement in forward migration.",
                    suggestion="Use expand-and-contract across releases and confirm a verified backup before dropping tables.",
                )
            )
        if TRUNCATE_RE.search(compact):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="TRUNCATE_TABLE",
                    path=rel_path,
                    line=line_no,
                    message="Destructive TRUNCATE statement irreversibly wipes table rows.",
                    suggestion="Replace with scoped, reversible batch operations or require explicit approval and snapshot.",
                )
            )
        if DROP_COLUMN_RE.search(compact):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="DROP_COLUMN",
                    path=rel_path,
                    line=line_no,
                    message="ALTER TABLE DROP COLUMN destroys column data and breaks older app replicas.",
                    suggestion="Remove application references first, observe a deploy cycle, then drop in a contract migration.",
                )
            )
        if DELETE_FROM_RE.search(compact) and not WHERE_RE.search(compact):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNGUARDED_DELETE",
                    path=rel_path,
                    line=line_no,
                    message="DELETE FROM statement without a WHERE clause deletes all rows.",
                    suggestion="Add a scoped WHERE predicate and run data backfills separately from schema DDL.",
                )
            )
        elif UPDATE_SET_RE.search(compact) and not WHERE_RE.search(compact):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNGUARDED_UPDATE",
                    path=rel_path,
                    line=line_no,
                    message="UPDATE ... SET statement without a WHERE clause mutates every row.",
                    suggestion="Add a bounded WHERE clause and batch updates to prevent lock contention and accidental corruption.",
                )
            )
        if check_non_concurrent_index and CREATE_INDEX_RE.search(compact):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="NON_CONCURRENT_INDEX",
                    path=rel_path,
                    line=line_no,
                    message="CREATE INDEX without CONCURRENTLY can block writes on existing tables.",
                    suggestion="Use CREATE INDEX CONCURRENTLY outside a transaction block (or document empty-table exception).",
                )
            )
        if re.match(r"^\s*ALTER\s+TABLE\b", compact, re.IGNORECASE):
            for match in ADD_COL_NOT_NULL_RE.finditer(compact):
                clause = match.group(0)
                if not DEFAULT_RE.search(clause):
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="NOT_NULL_WITHOUT_DEFAULT",
                            path=rel_path,
                            line=line_no,
                            message="ALTER TABLE ADD COLUMN ... NOT NULL lacks a DEFAULT value.",
                            suggestion="Add column as nullable, backfill rows in batches, validate CHECK NOT VALID, then set NOT NULL.",
                        )
                    )

        for ct in CREATE_TABLE_RE.finditer(compact):
            created_tables.append((normalize_ident(ct.group(1)), line_no))
        for rls in ENABLE_RLS_RE.finditer(compact):
            rls_enabled_tables.add(normalize_ident(rls.group(1)))

    if require_rls:
        seen_missing: Set[str] = set()
        for tbl_name, tbl_line in created_tables:
            if tbl_name not in rls_enabled_tables and tbl_name not in seen_missing:
                seen_missing.add(tbl_name)
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="MISSING_RLS",
                        path=rel_path,
                        line=tbl_line,
                        message=f"Newly created table '{tbl_name}' is missing ENABLE ROW LEVEL SECURITY.",
                        suggestion=(
                            f"Add 'ALTER TABLE {tbl_name} ENABLE ROW LEVEL SECURITY;' and explicit "
                            "tenant/user CREATE POLICY rules in the same migration."
                        ),
                    )
                )

    if check_rollback:
        has_valid_down = False
        if down_raw is not None:
            down_clean = strip_sql_comments_preserve_lines(down_raw)
            has_valid_down = len(split_sql_statements(down_clean)) > 0
        if not has_valid_down:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_ROLLBACK",
                    path=rel_path,
                    line=1,
                    message="SQL migration is missing a non-empty rollback section (e.g. '-- down').",
                    suggestion="Add a '-- down' section with inverse SQL, or document a snapshot/compensating script for forward-only runners.",
                )
            )

    return findings


def is_alembic_python_file(path: Path, text: str) -> bool:
    if path.suffix != ".py":
        return False
    return bool(
        re.search(r"\bdef\s+(?:upgrade|downgrade)\s*\(", text)
        or re.search(r"\bfrom\s+alembic\b|\bimport\s+alembic\b", text)
    )


def _is_empty_function_body(body: Sequence[ast.stmt]) -> bool:
    effective: List[ast.stmt] = []
    for stmt in body:
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
            continue
        if isinstance(stmt, ast.Pass):
            continue
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and stmt.value.value is Ellipsis:
            continue
        if isinstance(stmt, ast.Raise):
            exc = stmt.exc
            if isinstance(exc, ast.Call) and isinstance(exc.func, ast.Name) and exc.func.id == "NotImplementedError":
                continue
            if isinstance(exc, ast.Name) and exc.id == "NotImplementedError":
                continue
        effective.append(stmt)
    return len(effective) == 0


def _call_name(node: ast.Call) -> str:
    if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
        return f"{node.func.value.id}.{node.func.attr}"
    if isinstance(node.func, ast.Name):
        return node.func.id
    return ""


def _column_is_not_null_without_default(col_call: ast.Call) -> bool:
    nullable_false = False
    has_default = False
    for kw in col_call.keywords:
        if kw.arg == "nullable" and isinstance(kw.value, ast.Constant) and kw.value.value is False:
            nullable_false = True
        if kw.arg in ("server_default", "default") and not (
            isinstance(kw.value, ast.Constant) and kw.value.value is None
        ):
            has_default = True
    return nullable_false and not has_default


def audit_alembic_file(path: Path, rel_path: str, text: str, require_rls: bool) -> List[Finding]:
    findings: List[Finding] = []
    try:
        tree = ast.parse(text, filename=rel_path)
    except SyntaxError as exc:
        findings.append(
            Finding(
                severity="MODERATE",
                code="PARSE_ERROR",
                path=rel_path,
                line=exc.lineno or 1,
                message=f"Could not parse Python migration file: {exc.msg}",
                suggestion="Fix Python syntax before auditing migration safety.",
            )
        )
        return findings

    upgrade_fn: Optional[ast.FunctionDef] = None
    downgrade_fn: Optional[ast.FunctionDef] = None

    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            if node.name == "upgrade":
                upgrade_fn = node
            elif node.name == "downgrade":
                downgrade_fn = node

    if downgrade_fn is None or _is_empty_function_body(downgrade_fn.body):
        line_no = downgrade_fn.lineno if downgrade_fn is not None else 1
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_ROLLBACK",
                path=rel_path,
                line=line_no,
                message="Alembic migration has a missing or empty downgrade() function.",
                suggestion="Implement inverse schema operations in downgrade() or document a verified restore plan.",
            )
        )

    if upgrade_fn is None:
        return findings

    created_tables: List[Tuple[str, int]] = []
    rls_enabled_tables: Set[str] = set()

    for node in ast.walk(upgrade_fn):
        if not isinstance(node, ast.Call):
            continue
        cname = _call_name(node)

        if cname == "op.drop_table":
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="DROP_TABLE",
                    path=rel_path,
                    line=node.lineno,
                    message="Destructive op.drop_table() call in Alembic upgrade().",
                    suggestion="Use expand-and-contract across releases and confirm a verified backup before dropping tables.",
                )
            )
        elif cname == "op.drop_column":
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="DROP_COLUMN",
                    path=rel_path,
                    line=node.lineno,
                    message="op.drop_column() destroys column data and breaks older app replicas.",
                    suggestion="Remove application reads/writes first, deploy, then drop the column in a later release.",
                )
            )
        elif cname == "op.add_column" and len(node.args) >= 2 and isinstance(node.args[1], ast.Call):
            if _column_is_not_null_without_default(node.args[1]):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="NOT_NULL_WITHOUT_DEFAULT",
                        path=rel_path,
                        line=node.lineno,
                        message="op.add_column() adds a NOT NULL column without server_default or default.",
                        suggestion="Add as nullable first, backfill in batches, validate constraint, then set nullable=False.",
                    )
                )
        elif cname == "op.create_table" and node.args:
            if isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                created_tables.append((normalize_ident(node.args[0].value), node.lineno))
        elif cname == "op.execute" and node.args:
            sql_arg = node.args[0]
            sql_text: Optional[str] = None
            if isinstance(sql_arg, ast.Constant) and isinstance(sql_arg.value, str):
                sql_text = sql_arg.value
            elif (
                isinstance(sql_arg, ast.Call)
                and bool(sql_arg.args)
                and isinstance(sql_arg.args[0], ast.Constant)
                and isinstance(sql_arg.args[0].value, str)
            ):
                sql_text = sql_arg.args[0].value

            if sql_text:
                sub_findings = audit_sql_statements(
                    raw_sql=sql_text,
                    rel_path=rel_path,
                    require_rls=False,
                    check_rollback=False,
                    check_non_concurrent_index=False,
                    base_line=node.lineno,
                )
                findings.extend(sub_findings)
                clean_sql = strip_sql_comments_preserve_lines(sql_text)
                for ct in CREATE_TABLE_RE.finditer(clean_sql):
                    created_tables.append((normalize_ident(ct.group(1)), node.lineno))
                for rls in ENABLE_RLS_RE.finditer(clean_sql):
                    rls_enabled_tables.add(normalize_ident(rls.group(1)))

    if require_rls:
        seen_missing: Set[str] = set()
        for tbl_name, tbl_line in created_tables:
            if tbl_name not in rls_enabled_tables and tbl_name not in seen_missing:
                seen_missing.add(tbl_name)
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="MISSING_RLS",
                        path=rel_path,
                        line=tbl_line,
                        message=f"Newly created table '{tbl_name}' is missing ENABLE ROW LEVEL SECURITY.",
                        suggestion=(
                            f"Execute 'ALTER TABLE {tbl_name} ENABLE ROW LEVEL SECURITY;' and define "
                            "explicit tenant/user policies in upgrade()."
                        ),
                    )
                )

    return findings


def discover_migration_files(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    files: List[Path] = []
    for item in sorted(target.rglob("*")):
        if not item.is_file():
            continue
        if any(part in SKIP_DIRS for part in item.relative_to(target).parts):
            continue
        if item.suffix.lower() in (".sql", ".py"):
            files.append(item)
    return files


def audit_migrations(target: Path, require_rls: bool, dry_run: bool) -> Dict[str, object]:
    candidates = discover_migration_files(target)
    findings: List[Finding] = []
    sql_count = 0
    alembic_count = 0
    base_dir = target.parent if target.is_file() else target

    for fpath in candidates:
        rel_path = fpath.relative_to(base_dir).as_posix()
        try:
            text = fpath.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue

        if fpath.suffix.lower() == ".sql":
            sql_count += 1
            findings.extend(
                audit_sql_statements(
                    raw_sql=text,
                    rel_path=rel_path,
                    require_rls=require_rls,
                    check_rollback=True,
                    check_non_concurrent_index=True,
                )
            )
        elif fpath.suffix.lower() == ".py":
            if target.is_file() or is_alembic_python_file(fpath, text):
                alembic_count += 1
                findings.extend(audit_alembic_file(fpath, rel_path, text, require_rls=require_rls))

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.path, item.line, item.code))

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
        "require_rls": require_rls,
        "target": target.as_posix(),
        "summary": {
            "files_scanned": sql_count + alembic_count,
            "sql_files": sql_count,
            "alembic_files": alembic_count,
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Database Migration Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Require RLS: {report['require_rls']} | "
            f"Files: {summary['files_scanned']} (sql={summary['sql_files']}, alembic={summary['alembic_files']})"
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

    report = audit_migrations(target=target, require_rls=args.require_rls, dry_run=args.dry_run)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
