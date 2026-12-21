#!/usr/bin/env python3
"""Deterministic offline static performance bottleneck auditor for Python, JS, and TS.

Zero external dependencies (Python 3.10+ stdlib only).
Zero network access, zero dynamic execution, zero environment variable reads.

Checks:
  - CRITICAL: N+1 DB/HTTP calls inside loops (N_PLUS_ONE_IN_LOOP)
  - CRITICAL: Synchronous blocking I/O inside async functions (BLOCKING_IO_IN_ASYNC)
  - MODERATE: Unbounded SELECT * FROM without LIMIT (UNBOUNDED_SELECT_STAR)
  - MODERATE: re.compile / new RegExp inside loops (RE_COMPILE_IN_LOOP)
  - MODERATE: copy.deepcopy inside loops (DEEP_COPY_IN_LOOP)
  - MINOR:    += string concatenation inside loops (STRING_CONCAT_IN_LOOP)
  - MINOR:    O(n^2) list membership scan inside loops (O_N2_MEMBERSHIP_SCAN)

Exit codes:
  0 = --dry-run set OR zero CRITICAL findings
  1 = One or more CRITICAL findings without --dry-run
  2 = Usage or I/O error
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

IGNORED_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    "_site",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}

PY_EXTENSIONS = {".py"}
JS_EXTENSIONS = {".js", ".ts", ".jsx", ".tsx"}

N_PLUS_ONE_METHODS = {"execute", "query", "findOne", "fetch"}
REQUESTS_METHODS = {"get", "post", "put", "delete", "patch", "head", "options", "request"}
HTTPX_METHODS = {"get", "post", "put", "delete", "patch", "head", "options", "request"}
BLOCKING_BASE_CALLS = {"readFileSync", "execSync", "spawnSync", "urlopen"}

SELECT_STAR_REGEX = re.compile(r"(?is)\bSELECT\s+\*\s+FROM\b")
LIMIT_CLAUSE_REGEX = re.compile(r"(?i)\bLIMIT\b")

JS_N_PLUS_ONE_REGEX = re.compile(
    r"\b(?:(?:[A-Za-z_$][\w$]*\.)*(?:execute|query|findOne|fetch)|"
    r"axios\.(?:get|post|put|delete|patch)|requests\.(?:get|post|put|delete|patch))\s*\("
)
JS_BLOCKING_REGEX = re.compile(
    r"\b(?:fs\.readFileSync|readFileSync|execSync|spawnSync|time\.sleep|requests\.[A-Za-z_]\w*)\s*\("
)
JS_NEW_REGEXP_REGEX = re.compile(r"\bnew\s+RegExp\s*\(")
JS_LOOP_HEADER_REGEX = re.compile(r"\b(?:for|while)\s*\(")
JS_FOREACH_MAP_REGEX = re.compile(r"\.(?:forEach|map)\s*\(")
JS_ASYNC_HEADER_REGEX = re.compile(
    r"(?:\basync\s+function\b|\basync\s*\([^)]*\)\s*=>|\basync\s+[A-Za-z_$][\w$]*\s*=>|\basync\s+[A-Za-z_$][\w$]*\s*\([^)]*\)\s*\{)"
)
JS_STR_INIT_REGEX = re.compile(r"\b(?:let|var|const)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:['\"`])")
JS_PLUS_EQ_REGEX = re.compile(r"\b([A-Za-z_$][\w$]*)\s*\+=\s*(.+?)(?:;|$)")
JS_STR_RHS_REGEX = re.compile(r"^\s*(?:['\"`]|String\s*\()")
JS_DECL_IGNORE_REGEX = re.compile(r"\bfunction\s+(?:execute|query|findOne|fetch)\s*\(")


@dataclass
class Finding:
    severity: str
    code: str
    file: str
    line: int
    evidence: str
    fix: str


def dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def rel_display(path: Path, base: Path) -> str:
    try:
        if base.is_file():
            return path.name
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _is_string_expr(node: ast.AST, str_vars: Set[str]) -> bool:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return True
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.Call) and dotted_name(node.func) == "str":
        return True
    if isinstance(node, ast.Name) and node.id in str_vars:
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _is_string_expr(node.left, str_vars) or _is_string_expr(node.right, str_vars)
    return False


def _is_n_plus_one_call(call_name: str) -> bool:
    if not call_name:
        return False
    parts = call_name.split(".")
    tail = parts[-1]
    if tail in N_PLUS_ONE_METHODS:
        return True
    if tail == "urlopen":
        return True
    if len(parts) >= 2 and parts[-2] == "requests" and tail in REQUESTS_METHODS:
        return True
    if len(parts) >= 2 and parts[-2] == "httpx" and tail in HTTPX_METHODS:
        return True
    return False


def _is_blocking_call(call_name: str) -> bool:
    if not call_name:
        return False
    if call_name == "time.sleep":
        return True
    parts = call_name.split(".")
    tail = parts[-1]
    if tail in BLOCKING_BASE_CALLS:
        return True
    if len(parts) >= 2 and parts[-2] == "requests":
        return True
    if call_name == "fs.readFileSync":
        return True
    return False


def _extract_sql_literal(node: ast.AST) -> Optional[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return " ".join(
            part.value for part in node.values if isinstance(part, ast.Constant) and isinstance(part.value, str)
        )
    return None


class PythonPerfVisitor(ast.NodeVisitor):
    def __init__(self, rel: str, source_lines: List[str]) -> None:
        self.rel = rel
        self.source_lines = source_lines
        self.findings: List[Finding] = []
        self.loop_depth = 0
        self.in_async = False
        self.str_vars_stack: List[Set[str]] = [set()]
        self.list_vars_stack: List[Set[str]] = [set()]
        self.set_vars_stack: List[Set[str]] = [set()]
        self._seen: Set[Tuple[str, int]] = set()

    def _add(self, severity: str, code: str, line: int, evidence: str, fix: str) -> None:
        key = (code, line)
        if key in self._seen:
            return
        self._seen.add(key)
        self.findings.append(Finding(severity, code, self.rel, line, evidence, fix))

    def _str_vars(self) -> Set[str]:
        return set().union(*self.str_vars_stack)

    def _list_vars(self) -> Set[str]:
        return set().union(*self.list_vars_stack)

    def _set_vars(self) -> Set[str]:
        return set().union(*self.set_vars_stack)

    def _snippet(self, line: int) -> str:
        if 1 <= line <= len(self.source_lines):
            return self.source_lines[line - 1].strip()[:120]
        return ""

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        prev_async, prev_loop = self.in_async, self.loop_depth
        self.in_async = False
        self.loop_depth = 0
        self.str_vars_stack.append(set())
        self.list_vars_stack.append(set())
        self.set_vars_stack.append(set())
        self.generic_visit(node)
        self.str_vars_stack.pop()
        self.list_vars_stack.pop()
        self.set_vars_stack.pop()
        self.in_async, self.loop_depth = prev_async, prev_loop

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        prev_async, prev_loop = self.in_async, self.loop_depth
        self.in_async = True
        self.loop_depth = 0
        self.str_vars_stack.append(set())
        self.list_vars_stack.append(set())
        self.set_vars_stack.append(set())
        self.generic_visit(node)
        self.str_vars_stack.pop()
        self.list_vars_stack.pop()
        self.set_vars_stack.pop()
        self.in_async, self.loop_depth = prev_async, prev_loop

    def visit_Lambda(self, node: ast.Lambda) -> None:
        prev_async, prev_loop = self.in_async, self.loop_depth
        self.in_async = False
        self.loop_depth = 0
        self.generic_visit(node)
        self.in_async, self.loop_depth = prev_async, prev_loop

    def visit_For(self, node: ast.For) -> None:
        self.visit(node.iter)
        self.loop_depth += 1
        for stmt in node.body:
            self.visit(stmt)
        self.loop_depth -= 1
        for stmt in node.orelse:
            self.visit(stmt)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self.visit(node.iter)
        self.loop_depth += 1
        for stmt in node.body:
            self.visit(stmt)
        self.loop_depth -= 1
        for stmt in node.orelse:
            self.visit(stmt)

    def visit_While(self, node: ast.While) -> None:
        self.visit(node.test)
        self.loop_depth += 1
        for stmt in node.body:
            self.visit(stmt)
        self.loop_depth -= 1
        for stmt in node.orelse:
            self.visit(stmt)

    def visit_Assign(self, node: ast.Assign) -> None:
        for target in node.targets:
            if isinstance(target, ast.Name):
                if isinstance(node.value, (ast.List, ast.ListComp)):
                    self.list_vars_stack[-1].add(target.id)
                elif isinstance(node.value, (ast.Set, ast.SetComp, ast.Dict, ast.DictComp)):
                    self.set_vars_stack[-1].add(target.id)
                elif _is_string_expr(node.value, self._str_vars()):
                    self.str_vars_stack[-1].add(target.id)
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if isinstance(node.target, ast.Name) and node.value is not None:
            if isinstance(node.value, (ast.List, ast.ListComp)):
                self.list_vars_stack[-1].add(node.target.id)
            elif isinstance(node.value, (ast.Set, ast.SetComp, ast.Dict, ast.DictComp)):
                self.set_vars_stack[-1].add(node.target.id)
            elif _is_string_expr(node.value, self._str_vars()):
                self.str_vars_stack[-1].add(node.target.id)
        self.generic_visit(node)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        if self.loop_depth >= 1 and isinstance(node.op, ast.Add) and isinstance(node.target, ast.Name):
            str_vars = self._str_vars()
            if node.target.id in str_vars or _is_string_expr(node.value, str_vars):
                self._add(
                    "MINOR",
                    "STRING_CONCAT_IN_LOOP",
                    node.lineno,
                    f"String '+=' inside loop: {self._snippet(node.lineno)}",
                    "Collect fragments in a list and combine once with ''.join(parts) after the loop.",
                )
        self.generic_visit(node)

    def visit_Compare(self, node: ast.Compare) -> None:
        if self.loop_depth >= 1:
            list_vars = self._list_vars()
            set_vars = self._set_vars()
            for op, comp in zip(node.ops, node.comparators):
                if isinstance(op, (ast.In, ast.NotIn)) and isinstance(comp, ast.Name):
                    if comp.id in list_vars or (self.loop_depth >= 2 and comp.id not in set_vars):
                        self._add(
                            "MINOR",
                            "O_N2_MEMBERSHIP_SCAN",
                            node.lineno,
                            f"Membership check against '{comp.id}' inside loop: {self._snippet(node.lineno)}",
                            "Convert the lookup collection to a set or dict once before the loop.",
                        )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        call_name = dotted_name(node.func)

        if isinstance(node.func, ast.Attribute) and node.func.attr == "append" and isinstance(node.func.value, ast.Name):
            self.list_vars_stack[-1].add(node.func.value.id)

        if self.in_async and _is_blocking_call(call_name):
            self._add(
                "CRITICAL",
                "BLOCKING_IO_IN_ASYNC",
                node.lineno,
                f"Blocking call '{call_name}()' inside async function: {self._snippet(node.lineno)}",
                "Use an async non-blocking API or offload to a bounded thread executor.",
            )

        if self.loop_depth >= 1:
            if _is_n_plus_one_call(call_name):
                self._add(
                    "CRITICAL",
                    "N_PLUS_ONE_IN_LOOP",
                    node.lineno,
                    f"Potential N+1 I/O call '{call_name}()' inside loop: {self._snippet(node.lineno)}",
                    "Batch or eager-load records outside the loop, or deduplicate and bound concurrency.",
                )
            elif call_name == "re.compile":
                self._add(
                    "MODERATE",
                    "RE_COMPILE_IN_LOOP",
                    node.lineno,
                    f"Repeated regex compilation inside loop: {self._snippet(node.lineno)}",
                    "Hoist re.compile() to module or enclosing function scope outside the loop.",
                )
            elif call_name in ("copy.deepcopy", "deepcopy"):
                self._add(
                    "MODERATE",
                    "DEEP_COPY_IN_LOOP",
                    node.lineno,
                    f"Repeated deepcopy() inside loop: {self._snippet(node.lineno)}",
                    "Avoid deep copying per iteration; build minimal fresh objects or reuse immutable data.",
                )

        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str):
            sql = node.value
            if SELECT_STAR_REGEX.search(sql) and not LIMIT_CLAUSE_REGEX.search(sql):
                self._add(
                    "MODERATE",
                    "UNBOUNDED_SELECT_STAR",
                    node.lineno,
                    f"Unbounded SELECT * query without LIMIT: {self._snippet(node.lineno)}",
                    "Project only required columns and enforce an explicit LIMIT or pagination cursor.",
                )

    def visit_JoinedStr(self, node: ast.JoinedStr) -> None:
        sql = _extract_sql_literal(node)
        if sql and SELECT_STAR_REGEX.search(sql) and not LIMIT_CLAUSE_REGEX.search(sql):
            self._add(
                "MODERATE",
                "UNBOUNDED_SELECT_STAR",
                node.lineno,
                f"Unbounded SELECT * f-string query without LIMIT: {self._snippet(node.lineno)}",
                "Project only required columns and enforce an explicit LIMIT or pagination cursor.",
            )
        self.generic_visit(node)


def audit_python_file(path: Path, base: Path, findings: List[Finding]) -> None:
    rel = rel_display(path, base)
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError as exc:
        findings.append(
            Finding(
                "MINOR",
                "PARSE_ERROR",
                rel,
                exc.lineno or 1,
                f"Skipped unparseable Python file: {exc.msg}",
                "Fix syntax error before re-running static performance audit.",
            )
        )
        return
    visitor = PythonPerfVisitor(rel, text.splitlines())
    visitor.visit(tree)
    findings.extend(visitor.findings)


def _strip_js_comments_preserve_lines(source: str) -> str:
    """Strip // and /* */ comments while preserving string literals and line numbers."""
    out: List[str] = []
    i = 0
    n = len(source)
    in_quote: Optional[str] = None
    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if in_quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(source[i + 1])
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            in_quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and source[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i < n and not (source[i] == "*" and i + 1 < n and source[i + 1] == "/"):
                if source[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def audit_js_file(path: Path, base: Path, findings: List[Finding]) -> None:
    rel = rel_display(path, base)
    raw_text = path.read_text(encoding="utf-8", errors="replace")
    raw_lines = raw_text.splitlines()
    clean_lines = _strip_js_comments_preserve_lines(raw_text).splitlines()

    scope_stack: List[str] = []
    pending_tags: List[str] = []
    str_vars: Set[str] = set()
    seen: Set[Tuple[str, int]] = set()

    def add(severity: str, code: str, line_no: int, evidence: str, fix: str) -> None:
        key = (code, line_no)
        if key in seen:
            return
        seen.add(key)
        findings.append(Finding(severity, code, rel, line_no, evidence, fix))

    for line_no, line in enumerate(clean_lines, start=1):
        stripped = line.strip()
        raw_snip = raw_lines[line_no - 1].strip()[:120] if line_no <= len(raw_lines) else stripped[:120]

        for m in JS_STR_INIT_REGEX.finditer(line):
            str_vars.add(m.group(1))

        in_async = any(tag == "async" for tag in scope_stack)
        loop_depth = sum(1 for tag in scope_stack if tag == "loop")

        line_is_async = JS_ASYNC_HEADER_REGEX.search(line) is not None
        line_is_loop = JS_LOOP_HEADER_REGEX.search(line) is not None or JS_FOREACH_MAP_REGEX.search(line) is not None

        if (in_async or line_is_async) and JS_BLOCKING_REGEX.search(line):
            add(
                "CRITICAL",
                "BLOCKING_IO_IN_ASYNC",
                line_no,
                f"Blocking synchronous call inside async function: {raw_snip}",
                "Replace synchronous API with its non-blocking async/promise equivalent.",
            )

        if loop_depth >= 1 and not JS_DECL_IGNORE_REGEX.search(line):
            if JS_N_PLUS_ONE_REGEX.search(line):
                add(
                    "CRITICAL",
                    "N_PLUS_ONE_IN_LOOP",
                    line_no,
                    f"Potential N+1 DB/HTTP call inside loop: {raw_snip}",
                    "Batch queries outside the loop or replace sequential calls with a bulk endpoint.",
                )
            if JS_NEW_REGEXP_REGEX.search(line):
                add(
                    "MODERATE",
                    "RE_COMPILE_IN_LOOP",
                    line_no,
                    f"Repeated RegExp construction inside loop: {raw_snip}",
                    "Hoist RegExp creation outside the loop.",
                )
            plus_m = JS_PLUS_EQ_REGEX.search(line)
            if plus_m:
                lhs, rhs = plus_m.group(1), plus_m.group(2)
                if lhs in str_vars or JS_STR_RHS_REGEX.search(rhs):
                    add(
                        "MINOR",
                        "STRING_CONCAT_IN_LOOP",
                        line_no,
                        f"String '+=' inside loop: {raw_snip}",
                        "Push fragments into an array and call .join('') once after the loop.",
                    )

        if SELECT_STAR_REGEX.search(line) and not LIMIT_CLAUSE_REGEX.search(line):
            add(
                "MODERATE",
                "UNBOUNDED_SELECT_STAR",
                line_no,
                f"Unbounded SELECT * query without LIMIT: {raw_snip}",
                "Select only required columns and add an explicit LIMIT or pagination cursor.",
            )

        if line_is_async:
            pending_tags.append("async")
        if line_is_loop:
            pending_tags.append("loop")

        for ch in line:
            if ch == "{":
                if pending_tags:
                    scope_stack.append(pending_tags.pop(0))
                else:
                    scope_stack.append("block")
            elif ch == "}":
                if scope_stack:
                    scope_stack.pop()

        # Drop single-line header tags that never opened a brace
        if ";" in line and pending_tags and "{" not in line:
            pending_tags.clear()


def collect_source_files(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    files: List[Path] = []
    for item in sorted(target.rglob("*")):
        if not item.is_file():
            continue
        rel_parts = item.relative_to(target).parts
        if any(part in IGNORED_DIRS for part in rel_parts[:-1]):
            continue
        if item.suffix.lower() in PY_EXTENSIONS or item.suffix.lower() in JS_EXTENSIONS:
            files.append(item)
    return files


def render_text(target: Path, files: List[Path], findings: List[Finding], counts: Dict[str, int], dry_run: bool) -> str:
    lines = [
        f"Performance Bottleneck Audit: {target.as_posix()}",
        f"Mode: {'dry-run' if dry_run else 'strict'} | Files: {len(files)} | "
        f"CRITICAL: {counts['critical']} | MODERATE: {counts['moderate']} | MINOR: {counts['minor']}",
    ]
    if not findings:
        lines.append("No static performance bottlenecks detected.")
    else:
        for f in findings:
            lines.append(f"[{f.severity}] {f.code} {f.file}:{f.line}: {f.evidence}")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Offline static performance bottleneck auditor for Python, JS, and TS.")
    parser.add_argument("target", help="Target directory or source file to audit.")
    parser.add_argument("--dry-run", action="store_true", help="Advisory mode; always exit 0 even on CRITICAL findings.")
    parser.add_argument("--format", choices=("json", "text"), default="json", help="Output format (default: json).")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"Error: target path does not exist: {target}", file=sys.stderr)
        return 2

    files = collect_source_files(target)
    findings: List[Finding] = []
    for src in files:
        ext = src.suffix.lower()
        if ext in PY_EXTENSIONS:
            audit_python_file(src, target, findings)
        elif ext in JS_EXTENSIONS:
            audit_js_file(src, target, findings)

    counts = {
        "files": len(files),
        "critical": sum(1 for f in findings if f.severity == "CRITICAL"),
        "moderate": sum(1 for f in findings if f.severity == "MODERATE"),
        "minor": sum(1 for f in findings if f.severity == "MINOR"),
    }
    verdict = "BLOCKED" if counts["critical"] > 0 else ("NEEDS-OPTIMIZATION" if (counts["moderate"] > 0 or counts["minor"] > 0) else "PASS")

    if args.format == "text":
        print(render_text(target, files, findings, counts, args.dry_run))
    else:
        payload = {
            "target": target.as_posix(),
            "mode": "dry-run" if args.dry_run else "strict",
            "verdict": verdict,
            "summary": counts,
            "findings": [asdict(f) for f in findings],
        }
        print(json.dumps(payload, indent=2))

    if args.dry_run:
        return 0
    return 1 if counts["critical"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
