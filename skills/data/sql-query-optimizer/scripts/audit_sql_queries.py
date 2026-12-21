#!/usr/bin/env python3
"""Deterministic, offline, read-only SQL query optimizer & safety auditor.

Python 3.10+ stdlib only. Never modifies files and never connects to databases.

Supported inputs:
  - Standalone .sql files
  - Embedded SQL strings inside .py (parsed via ast), .ts, and .js files

Checks:
  - Raw SQL string interpolation / concatenation (CRITICAL)
  - Accidental comma-separated cross join without WHERE join predicate (CRITICAL)
  - SELECT * full-row fetch (MODERATE)
  - Non-sargable function-wrapped column in WHERE predicate (MODERATE)
  - Leading-wildcard LIKE '%...' / ILIKE '%...' (MODERATE)
  - Unbounded SELECT missing LIMIT / FETCH FIRST / FETCH NEXT / TOP (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing target, or unsupported single file type
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

SUPPORTED_EXTENSIONS: Set[str] = {".sql", ".py", ".ts", ".js"}
DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
    "_site",
}

SQL_KEYWORDS_RE = re.compile(
    r"(?is)\b(?:SELECT\s+.+?\s+FROM|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM)\b"
)
SQL_START_RE = re.compile(r"(?is)\b(?:SELECT|INSERT|UPDATE|DELETE|WITH)\b")

SELECT_STAR_RE = re.compile(r"(?is)\bSELECT\s+(?:DISTINCT\s+)?(?:TOP\s+\d+\s+)?(?:\w+\.)?\*(?=\s*(?:,|FROM\b|$))")
LEADING_WILDCARD_RE = re.compile(r"(?is)\bI?LIKE\s+['\"]%")
NON_SARGABLE_RE = re.compile(
    r"(?is)\b(?:LOWER|UPPER|DATE|YEAR|MONTH|DAY|SUBSTR|SUBSTRING|CAST|TRIM)\s*\(\s*"
    r"(?:[a-zA-Z_][\w.]*)"
    r"(?:\s+AS\s+[a-zA-Z_]\w*)?\s*\)\s*"
    r"(?:=|!=|<>|<=|>=|<|>|\bLIKE\b|\bILIKE\b|\bBETWEEN\b|\bIN\b)"
)
HAS_LIMIT_RE = re.compile(r"(?is)\b(?:LIMIT\s+\S+|FETCH\s+(?:FIRST|NEXT)\s+\S+|SELECT\s+(?:DISTINCT\s+)?TOP\s+\S+)")
PURE_AGG_RE = re.compile(
    r"(?is)^\s*SELECT\s+(?:COUNT|SUM|AVG|MIN|MAX)\s*\([^)]*\)\s*(?:AS\s+\w+\s*)?FROM\b"
)
WHERE_CLAUSE_RE = re.compile(
    r"(?is)\bWHERE\b(.*?)(?=\b(?:GROUP\s+BY|ORDER\s+BY|HAVING|LIMIT|OFFSET|FETCH\s+(?:FIRST|NEXT)|UNION|INTERSECT|EXCEPT)\b|;|$)"
)
FROM_CLAUSE_RE = re.compile(
    r"(?is)\bFROM\b\s+(.*?)(?=\b(?:WHERE|JOIN|INNER\s+JOIN|LEFT\s+JOIN|RIGHT\s+JOIN|FULL\s+JOIN|CROSS\s+JOIN|GROUP\s+BY|ORDER\s+BY|HAVING|LIMIT|UNION|SET)\b|;|$)"
)
JOIN_EQ_RE = re.compile(r"(?is)\b([a-zA-Z_]\w*)\.([a-zA-Z_]\w*)\s*=\s*([a-zA-Z_]\w*)\.([a-zA-Z_]\w*)\b")
ANY_EQ_COLS_RE = re.compile(r"(?is)\b([a-zA-Z_]\w*)\s*=\s*([a-zA-Z_]\w*)\b")

JS_TEMPLATE_RE = re.compile(r"`([^`]*\$\{[^`]+)`", re.DOTALL)
JS_STRING_CONCAT_RE = re.compile(
    r"""(?P<quote>['"])(?P<sql>(?:SELECT|INSERT|UPDATE|DELETE)\b[^'"\n]*)(?P=quote)\s*\+\s*(?P<rhs>[a-zA-Z_$][\w.$()]*)""",
    re.IGNORECASE,
)
JS_REVERSE_CONCAT_RE = re.compile(
    r"""(?P<lhs>[a-zA-Z_$][\w.$()]*)\s*\+\s*(?P<quote>['"])(?P<sql>[^'"\n]*\b(?:FROM|WHERE|SET|VALUES)\b[^'"\n]*)(?P=quote)""",
    re.IGNORECASE,
)
JS_QUOTED_STR_RE = re.compile(r"""(?P<quote>['"`])(?P<body>(?:\\.|(?!\1).)*?)(?P=quote)""", re.DOTALL)

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}


@dataclass
class Finding:
    severity: str
    code: str
    file: str
    line: int
    snippet: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only offline SQL query optimizer and safety auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        help="Path to a .sql/.py/.ts/.js file or directory.",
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


def compact_snippet(text: str, max_len: int = 120) -> str:
    flat = " ".join(text.split())
    if len(flat) <= max_len:
        return flat
    return flat[: max_len - 3] + "..."


def strip_sql_comments_preserve_lines(sql_text: str) -> str:
    """Remove -- and /* */ comments outside quotes while preserving newline counts."""
    out: List[str] = []
    i = 0
    n = len(sql_text)
    in_single = False
    in_double = False
    while i < n:
        ch = sql_text[i]
        nxt = sql_text[i + 1] if i + 1 < n else ""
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
            while i < n and sql_text[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i < n:
                if sql_text[i] == "\n":
                    out.append("\n")
                if sql_text[i] == "*" and i + 1 < n and sql_text[i + 1] == "/":
                    i += 2
                    break
                i += 1
            continue
        if ch == "'":
            in_single = True
        elif ch == '"':
            in_double = True
        out.append(ch)
        i += 1
    return "".join(out)


def split_sql_statements(cleaned_sql: str) -> List[Tuple[int, str]]:
    """Split SQL text on top-level semicolons, returning (1-based start_line, stmt)."""
    stmts: List[Tuple[int, str]] = []
    buf: List[str] = []
    line = 1
    stmt_start_line: Optional[int] = None
    in_single = False
    in_double = False
    i = 0
    n = len(cleaned_sql)
    while i < n:
        ch = cleaned_sql[i]
        nxt = cleaned_sql[i + 1] if i + 1 < n else ""
        if stmt_start_line is None and not ch.isspace() and ch != ";":
            stmt_start_line = line
        if ch == "\n":
            line += 1
        if in_single:
            buf.append(ch)
            if ch == "'" and nxt == "'":
                buf.append(nxt)
                i += 2
                continue
            if ch == "'":
                in_single = False
            i += 1
            continue
        if in_double:
            buf.append(ch)
            if ch == '"':
                in_double = False
            i += 1
            continue
        if ch == "'":
            in_single = True
            buf.append(ch)
        elif ch == '"':
            in_double = True
            buf.append(ch)
        elif ch == ";":
            text = "".join(buf).strip()
            if text:
                stmts.append((stmt_start_line or line, text))
            buf = []
            stmt_start_line = None
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        stmts.append((stmt_start_line or line, tail))
    return stmts


def has_top_level_comma(text: str) -> bool:
    """Return True if text has a comma outside parentheses and quotes."""
    depth = 0
    in_single = False
    in_double = False
    for ch in text:
        if in_single:
            if ch == "'":
                in_single = False
            continue
        if in_double:
            if ch == '"':
                in_double = False
            continue
        if ch == "'":
            in_single = True
        elif ch == '"':
            in_double = True
        elif ch == "(":
            depth += 1
        elif ch == ")" and depth > 0:
            depth -= 1
        elif ch == "," and depth == 0:
            return True
    return False


def has_join_predicate(where_text: str) -> bool:
    """Detect whether WHERE text contains a column-to-column equality join predicate."""
    if JOIN_EQ_RE.search(where_text):
        return True
    for match in ANY_EQ_COLS_RE.finditer(where_text):
        lhs, rhs = match.group(1), match.group(2)
        if lhs.lower() != rhs.lower() and not rhs.isdigit() and rhs.lower() not in ("true", "false", "null"):
            # Heuristic: ignore quoted literals (already excluded by regex) and common placeholder words
            if rhs.lower() not in ("status", "type", "active"):
                return True
    return False


def analyze_sql_statement(
    stmt: str,
    rel_file: str,
    line_num: int,
    findings: List[Finding],
    check_limit: bool = True,
) -> None:
    if not SQL_START_RE.search(stmt):
        return
    snip = compact_snippet(stmt)

    # 1. SELECT * full-row fetch (MODERATE)
    if SELECT_STAR_RE.search(stmt):
        findings.append(
            Finding(
                severity="MODERATE",
                code="SELECT_STAR",
                file=rel_file,
                line=line_num,
                snippet=snip,
                message="Query uses SELECT *, fetching all columns instead of explicit fields.",
                suggestion="List only required columns to reduce I/O and enable index-only scans.",
            )
        )

    # 2. Accidental comma-separated cross join without WHERE join predicate (CRITICAL)
    from_match = FROM_CLAUSE_RE.search(stmt)
    if from_match:
        from_part = from_match.group(1).strip()
        if has_top_level_comma(from_part):
            where_match = WHERE_CLAUSE_RE.search(stmt)
            where_body = where_match.group(1) if where_match else ""
            if not where_match or not has_join_predicate(where_body):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="ACCIDENTAL_CROSS_JOIN",
                        file=rel_file,
                        line=line_num,
                        snippet=snip,
                        message="Comma-separated FROM tables lack a column-to-column join predicate in WHERE.",
                        suggestion="Rewrite using explicit INNER JOIN ... ON conditions to prevent Cartesian explosion.",
                    )
                )

    # 3. Non-sargable WHERE predicate (MODERATE)
    for where_match in WHERE_CLAUSE_RE.finditer(stmt):
        where_body = where_match.group(1)
        ns_match = NON_SARGABLE_RE.search(where_body)
        if ns_match:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="NON_SARGABLE_WHERE",
                    file=rel_file,
                    line=line_num,
                    snippet=snip,
                    message=f"Non-sargable function-wrapped column in WHERE predicate: '{compact_snippet(ns_match.group(0), 60)}'.",
                    suggestion="Rewrite as a range predicate on the raw column or back it with a matching expression index.",
                )
            )
            break

    # 4. Leading-wildcard LIKE / ILIKE (MODERATE)
    if LEADING_WILDCARD_RE.search(stmt):
        findings.append(
            Finding(
                severity="MODERATE",
                code="LEADING_WILDCARD_LIKE",
                file=rel_file,
                line=line_num,
                snippet=snip,
                message="Query uses a leading-wildcard LIKE/ILIKE pattern ('%...'), preventing B-tree prefix scans.",
                suggestion="Use prefix matching, full-text search, or a trigram index where infix matching is required.",
            )
        )

    # 5. Missing LIMIT / FETCH FIRST / TOP on SELECT (MINOR)
    if check_limit and re.match(r"(?is)^\s*(?:WITH\b.+?\b)?SELECT\b", stmt) and re.search(r"(?is)\bFROM\b", stmt):
        has_group_by = re.search(r"(?is)\bGROUP\s+BY\b", stmt) is not None
        is_pure_agg = PURE_AGG_RE.search(stmt) is not None and not has_group_by
        if not is_pure_agg and not HAS_LIMIT_RE.search(stmt):
            findings.append(
                Finding(
                    severity="MINOR",
                    code="MISSING_LIMIT",
                    file=rel_file,
                    line=line_num,
                    snippet=snip,
                    message="SELECT query omits LIMIT, FETCH FIRST, FETCH NEXT, or TOP bound.",
                    suggestion="Add an explicit row bound or keyset pagination to avoid unbounded result sets.",
                )
            )


def _extract_static_text_from_joinedstr(node: ast.JoinedStr) -> str:
    parts: List[str] = []
    for val in node.values:
        if isinstance(val, ast.Constant) and isinstance(val.value, str):
            parts.append(val.value)
        else:
            parts.append("__INTERP__")
    return "".join(parts)


def _looks_like_sql(text: str) -> bool:
    return bool(SQL_KEYWORDS_RE.search(text))


def _looks_like_sql_fragment(text: str) -> bool:
    return bool(re.search(r"(?is)\b(?:SELECT|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM)\b", text))


def audit_python_file(path: Path, rel_file: str, findings: List[Finding]) -> int:
    try:
        source = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    try:
        tree = ast.parse(source, filename=rel_file)
    except SyntaxError:
        return 0

    statements_checked = 0
    reported_interp_lines: Set[int] = set()
    skip_const_ids: Set[int] = set()

    def flag_interp(line_num: int, snippet: str, reason: str) -> None:
        if line_num in reported_interp_lines:
            return
        reported_interp_lines.add(line_num)
        findings.append(
            Finding(
                severity="CRITICAL",
                code="SQL_STRING_INTERPOLATION",
                file=rel_file,
                line=line_num,
                snippet=compact_snippet(snippet),
                message=reason,
                suggestion="Use parameterized query placeholders instead of interpolating variables into SQL.",
            )
        )

    for node in ast.walk(tree):
        # f-strings containing SQL keywords and formatted values
        if isinstance(node, ast.JoinedStr):
            has_expr = any(isinstance(v, ast.FormattedValue) for v in node.values)
            if has_expr:
                joined = _extract_static_text_from_joinedstr(node)
                if _looks_like_sql_fragment(joined):
                    statements_checked += 1
                    line_num = getattr(node, "lineno", 1)
                    flag_interp(
                        line_num,
                        joined,
                        "SQL query built with Python f-string interpolation (SQL injection risk).",
                    )
                    analyze_sql_statement(joined, rel_file, line_num, findings)
                for v in node.values:
                    if isinstance(v, ast.Constant):
                        skip_const_ids.add(id(v))

        # Binary concatenation ("SELECT ..." + var) or % formatting ("SELECT ... %s" % var)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
            left_is_str = isinstance(node.left, ast.Constant) and isinstance(node.left.value, str)
            right_is_str = isinstance(node.right, ast.Constant) and isinstance(node.right.value, str)
            if isinstance(node.op, ast.Add) and (left_is_str != right_is_str):
                str_node = node.left if left_is_str else node.right
                assert isinstance(str_node, ast.Constant) and isinstance(str_node.value, str)
                if _looks_like_sql_fragment(str_node.value):
                    statements_checked += 1
                    line_num = getattr(node, "lineno", 1)
                    flag_interp(
                        line_num,
                        str_node.value + " + <expr>",
                        "SQL query built via raw '+' string concatenation (SQL injection risk).",
                    )
                    analyze_sql_statement(str_node.value, rel_file, line_num, findings)
                    skip_const_ids.add(id(str_node))
            elif isinstance(node.op, ast.Mod) and left_is_str:
                assert isinstance(node.left, ast.Constant) and isinstance(node.left.value, str)
                if _looks_like_sql_fragment(node.left.value):
                    statements_checked += 1
                    line_num = getattr(node, "lineno", 1)
                    flag_interp(
                        line_num,
                        node.left.value,
                        "SQL query formatted using '%' string operator (SQL injection risk).",
                    )
                    analyze_sql_statement(node.left.value, rel_file, line_num, findings)
                    skip_const_ids.add(id(node.left))

        # "...".format(...)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "format"
            and isinstance(node.func.value, ast.Constant)
            and isinstance(node.func.value.value, str)
        ):
            sql_str = node.func.value.value
            if _looks_like_sql_fragment(sql_str):
                statements_checked += 1
                line_num = getattr(node, "lineno", 1)
                flag_interp(
                    line_num,
                    sql_str,
                    "SQL query built with .format() interpolation (SQL injection risk).",
                )
                analyze_sql_statement(sql_str, rel_file, line_num, findings)
                skip_const_ids.add(id(node.func.value))

    # Plain string literals containing full SQL queries (safe parameterized strings still audited for perf)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip_const_ids:
            text = node.value
            if _looks_like_sql(text):
                line_num = getattr(node, "lineno", 1)
                if line_num in reported_interp_lines:
                    continue
                statements_checked += 1
                cleaned = strip_sql_comments_preserve_lines(text)
                for offset, stmt in split_sql_statements(cleaned):
                    analyze_sql_statement(stmt, rel_file, line_num + offset - 1, findings)

    return statements_checked


def strip_js_comments_preserve_lines(text: str) -> str:
    """Strip // and /* */ comments in JS/TS outside string literals while keeping newlines."""
    out: List[str] = []
    i = 0
    n = len(text)
    quote: Optional[str] = None
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if quote is not None:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch == "/" and nxt == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i < n:
                if text[i] == "\n":
                    out.append("\n")
                if text[i] == "*" and i + 1 < n and text[i + 1] == "/":
                    i += 2
                    break
                i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
        out.append(ch)
        i += 1
    return "".join(out)


def audit_js_ts_file(path: Path, rel_file: str, findings: List[Finding]) -> int:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    cleaned = strip_js_comments_preserve_lines(raw)
    statements_checked = 0
    flagged_lines: Set[int] = set()

    def line_at(pos: int) -> int:
        return cleaned.count("\n", 0, pos) + 1

    # Template literals with ${...}
    for match in JS_TEMPLATE_RE.finditer(cleaned):
        body = match.group(1)
        if _looks_like_sql_fragment(body):
            ln = line_at(match.start())
            statements_checked += 1
            if ln not in flagged_lines:
                flagged_lines.add(ln)
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="SQL_STRING_INTERPOLATION",
                        file=rel_file,
                        line=ln,
                        snippet=compact_snippet(body),
                        message="SQL query built with JS/TS template literal interpolation (SQL injection risk).",
                        suggestion="Use parameterized bind placeholders ($1, ?) instead of ${...} inside SQL.",
                    )
                )
            analyze_sql_statement(body, rel_file, ln, findings)

    # Concatenation: "SELECT ..." + variable
    for match in JS_STRING_CONCAT_RE.finditer(cleaned):
        body = match.group("sql")
        ln = line_at(match.start())
        statements_checked += 1
        if ln not in flagged_lines:
            flagged_lines.add(ln)
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="SQL_STRING_INTERPOLATION",
                    file=rel_file,
                    line=ln,
                    snippet=compact_snippet(match.group(0)),
                    message="SQL query built via raw '+' string concatenation (SQL injection risk).",
                    suggestion="Use parameterized query arguments instead of concatenating variables into SQL.",
                )
            )
        analyze_sql_statement(body, rel_file, ln, findings)

    for match in JS_REVERSE_CONCAT_RE.finditer(cleaned):
        ln = line_at(match.start())
        if ln in flagged_lines:
            continue
        statements_checked += 1
        flagged_lines.add(ln)
        findings.append(
            Finding(
                severity="CRITICAL",
                code="SQL_STRING_INTERPOLATION",
                file=rel_file,
                line=ln,
                snippet=compact_snippet(match.group(0)),
                message="SQL query built via raw '+' string concatenation (SQL injection risk).",
                suggestion="Use parameterized query arguments instead of concatenating variables into SQL.",
            )
        )

    # Plain string literals containing SQL queries
    for match in JS_QUOTED_STR_RE.finditer(cleaned):
        body = match.group("body")
        if "${" in body:
            continue
        if _looks_like_sql(body):
            ln = line_at(match.start())
            if ln in flagged_lines:
                continue
            statements_checked += 1
            for offset, stmt in split_sql_statements(body):
                analyze_sql_statement(stmt, rel_file, ln + offset - 1, findings)

    return statements_checked


def audit_sql_file(path: Path, rel_file: str, findings: List[Finding]) -> int:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    cleaned = strip_sql_comments_preserve_lines(raw)
    stmts = split_sql_statements(cleaned)
    for start_line, stmt in stmts:
        analyze_sql_statement(stmt, rel_file, start_line, findings)
    return len(stmts)


def discover_files(target: Path, extra_ignores: Set[str]) -> Tuple[List[Path], Path]:
    if target.is_file():
        return [target], target.parent
    ignored = set(DEFAULT_IGNORED_DIRS) | extra_ignores
    files: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored)
        current = Path(root_str)
        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.suffix.lower() in SUPPORTED_EXTENSIONS and not fpath.is_symlink():
                files.append(fpath)
    return files, target


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"SQL Query Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | Statements: {summary['statements_checked']}"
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
                f"{item['severity']} | {item['code']} | {item['file']}:{item['line']} | {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target}\n")
        return 2
    if target.is_file() and target.suffix.lower() not in SUPPORTED_EXTENSIONS:
        sys.stderr.write(
            f"error: unsupported file extension '{target.suffix}'; expected one of "
            f"{sorted(SUPPORTED_EXTENSIONS)}\n"
        )
        return 2

    extra_ignores = {p.strip() for p in args.ignore.split(",") if p.strip()}
    files, base_dir = discover_files(target, extra_ignores)
    findings: List[Finding] = []
    statements_checked = 0

    for fpath in files:
        rel_file = fpath.name if target.is_file() else fpath.relative_to(base_dir).as_posix()
        ext = fpath.suffix.lower()
        if ext == ".sql":
            statements_checked += audit_sql_file(fpath, rel_file, findings)
        elif ext == ".py":
            statements_checked += audit_python_file(fpath, rel_file, findings)
        elif ext in (".ts", ".js"):
            statements_checked += audit_js_ts_file(fpath, rel_file, findings)

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.file, item.line, item.code))
    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif findings:
        status = "findings"
    else:
        status = "clean"

    exit_code = 0 if (args.dry_run or counts["CRITICAL"] == 0) else 1
    report: Dict[str, object] = {
        "status": status,
        "dry_run": args.dry_run,
        "target": target.as_posix(),
        "summary": {
            "files_scanned": len(files),
            "statements_checked": statements_checked,
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(f) for f in findings],
        "exit_code": exit_code,
    }

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
