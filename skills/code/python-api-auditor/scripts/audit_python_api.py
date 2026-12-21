#!/usr/bin/env python3
"""Deterministic, offline, read-only Python backend API reliability auditor.

Python 3.10+ stdlib only. Uses Python AST analysis; never imports target code,
never accesses network, and never modifies files.

Checks:
  - debug=True in app runners/constructors or DEBUG = True assignment (CRITICAL)
  - bare except: clauses (CRITICAL)
  - except Exception/BaseException: pass or ellipsis (CRITICAL)
  - mutable default arguments: [], {}, set(), list(), dict() (MODERATE)
  - outbound requests.*/httpx.*/urlopen calls missing bounded timeout= (CRITICAL)
  - blocking requests.* or time.sleep() inside async def functions (CRITICAL)
  - pickle.load/loads and yaml.load/load_all without SafeLoader (CRITICAL)
  - unvalidated raw request.json() calls (MODERATE)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target path
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
}

HTTP_METHODS: Set[str] = {
    "get",
    "post",
    "put",
    "patch",
    "delete",
    "head",
    "options",
    "request",
}

APP_RUNNER_NAMES: Set[str] = {
    "run",
    "FastAPI",
    "Starlette",
    "Flask",
    "create_app",
    "make_app",
    "uvicorn.run",
    "app.run",
}

SAFE_YAML_LOADERS: Set[str] = {
    "SafeLoader",
    "CSafeLoader",
    "BaseLoader",
    "CBaseLoader",
}

SCHEMA_VALIDATION_METHODS: Set[str] = {
    "model_validate",
    "model_validate_json",
    "parse_obj",
    "validate",
    "load",
    "from_dict",
}

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}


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
        description="Read-only Python backend API reliability auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Target Python file or directory to audit (default: current directory).",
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


def dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def is_none_constant(node: ast.AST) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def is_empty_pass_body(body: Sequence[ast.stmt]) -> bool:
    meaningful: List[ast.stmt] = []
    for stmt in body:
        if (
            isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str)
        ):
            continue
        meaningful.append(stmt)
    if not meaningful:
        return True
    for stmt in meaningful:
        if isinstance(stmt, ast.Pass):
            continue
        if (
            isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and stmt.value.value is Ellipsis
        ):
            continue
        return False
    return True


def catches_broad_exception(handler_type: ast.expr | None) -> bool:
    if handler_type is None:
        return False
    if isinstance(handler_type, ast.Name) and handler_type.id in {"Exception", "BaseException"}:
        return True
    if isinstance(handler_type, ast.Tuple):
        return any(catches_broad_exception(elt) for elt in handler_type.elts)
    return False


def is_mutable_default(node: ast.expr | None) -> bool:
    if node is None:
        return False
    if isinstance(node, (ast.List, ast.Dict, ast.Set)):
        return True
    if isinstance(node, ast.Call):
        name = dotted_name(node.func)
        if name in {"list", "dict", "set"}:
            return True
    return False


def has_bounded_timeout(call: ast.Call) -> Tuple[bool, str]:
    for kw in call.keywords:
        if kw.arg == "timeout":
            if is_none_constant(kw.value):
                return False, "timeout=None disables socket timeout."
            return True, ""
    return False, "missing explicit timeout= keyword argument."


def has_safe_yaml_loader(call: ast.Call) -> bool:
    for kw in call.keywords:
        if kw.arg == "Loader":
            name = dotted_name(kw.value)
            tail = name.split(".")[-1] if name else ""
            return tail in SAFE_YAML_LOADERS
    return False


def collect_python_files(target: Path, extra_ignores: Set[str]) -> List[Path]:
    if target.is_file():
        return [target] if target.suffix == ".py" else []
    ignored_dirs = DEFAULT_IGNORED_DIRS | extra_ignores
    files: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored_dirs)
        current = Path(root_str)
        for fname in sorted(filenames):
            if fname.endswith(".py"):
                fpath = current / fname
                if not fpath.is_symlink():
                    files.append(fpath)
    return files


class ApiFileVisitor(ast.NodeVisitor):
    def __init__(self, rel_path: str) -> None:
        self.rel_path = rel_path
        self.findings: List[Finding] = []
        self.imported_aliases: Dict[str, str] = {}
        self.async_depth = 0
        self.parent_calls: Set[int] = set()

    def _add(self, severity: str, code: str, node: ast.AST, message: str, suggestion: str) -> None:
        line = int(getattr(node, "lineno", 1) or 1)
        self.findings.append(
            Finding(
                severity=severity,
                code=code,
                path=self.rel_path,
                line=line,
                message=message,
                suggestion=suggestion,
            )
        )

    def _resolve_call_name(self, call: ast.Call) -> str:
        raw = dotted_name(call.func)
        if not raw:
            return ""
        parts = raw.split(".", 1)
        root_resolved = self.imported_aliases.get(parts[0], parts[0])
        return f"{root_resolved}.{parts[1]}" if len(parts) > 1 else root_resolved

    def _is_outbound_http_call(self, resolved: str, raw: str) -> bool:
        if resolved in {"urllib.request.urlopen", "urlopen"} or raw == "urlopen":
            return True
        for prefix in ("requests.", "httpx."):
            if resolved.startswith(prefix):
                method = resolved[len(prefix) :].split(".")[-1]
                if method in HTTP_METHODS:
                    return True
        return False

    def _is_blocking_in_async_call(self, resolved: str) -> str | None:
        if resolved == "time.sleep":
            return "time.sleep()"
        if resolved.startswith("requests."):
            method = resolved[len("requests.") :].split(".")[-1]
            if method in HTTP_METHODS:
                return f"{resolved}()"
        return None

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            local = alias.asname or alias.name.split(".")[0]
            self.imported_aliases[local] = alias.name
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        mod = node.module or ""
        for alias in node.names:
            full = f"{mod}.{alias.name}" if mod else alias.name
            local = alias.asname or alias.name
            self.imported_aliases[local] = full
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        if isinstance(node.value, ast.Constant) and node.value.value is True:
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == "DEBUG":
                    self._add(
                        "CRITICAL",
                        "DEBUG_MODE_ENABLED",
                        node,
                        "DEBUG = True assignment detected.",
                        "Set DEBUG = False for production and gate local development explicitly.",
                    )
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.type is None:
            self._add(
                "CRITICAL",
                "BARE_EXCEPT",
                node,
                "Bare 'except:' catches SystemExit, KeyboardInterrupt, and masks defects.",
                "Catch specific exception types and handle or re-raise explicitly.",
            )
        elif catches_broad_exception(node.type) and is_empty_pass_body(node.body):
            self._add(
                "CRITICAL",
                "SWALLOWED_EXCEPTION",
                node,
                "Broad exception handler silently discards errors via pass/ellipsis.",
                "Log structured error context, narrow the exception type, or fail closed.",
            )
        self.generic_visit(node)

    def _check_function_defaults(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        all_defaults: List[ast.expr | None] = list(node.args.defaults) + list(node.args.kw_defaults)
        for default_node in all_defaults:
            if is_mutable_default(default_node):
                self._add(
                    "MODERATE",
                    "MUTABLE_DEFAULT_ARG",
                    default_node or node,
                    f"Mutable default argument in function '{node.name}'.",
                    "Default to None and allocate a new list, dict, or set inside the function body.",
                )

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._check_function_defaults(node)
        prev_async = self.async_depth
        self.async_depth = 0
        self.generic_visit(node)
        self.async_depth = prev_async

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._check_function_defaults(node)
        self.async_depth += 1
        self.generic_visit(node)
        self.async_depth -= 1

    def visit_Call(self, node: ast.Call) -> None:
        raw = dotted_name(node.func)
        resolved = self._resolve_call_name(node)
        tail = raw.split(".")[-1] if raw else ""

        # Track direct schema validation wrapper calls around request.json()
        if tail in SCHEMA_VALIDATION_METHODS:
            for arg in node.args:
                if isinstance(arg, ast.Await) and isinstance(arg.value, ast.Call):
                    self.parent_calls.add(id(arg.value))
                elif isinstance(arg, ast.Call):
                    self.parent_calls.add(id(arg))

        # 1. debug=True on app runners/constructors
        if raw in APP_RUNNER_NAMES or tail in {"run", "FastAPI", "Starlette", "Flask"}:
            for kw in node.keywords:
                if kw.arg == "debug" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    self._add(
                        "CRITICAL",
                        "DEBUG_MODE_ENABLED",
                        node,
                        f"debug=True enabled in '{raw or tail}()'.",
                        "Set debug=False in application code and use an explicit dev server command locally.",
                    )

        # 2. Outbound HTTP calls missing bounded timeout
        if self._is_outbound_http_call(resolved, raw):
            ok, reason = has_bounded_timeout(node)
            if not ok:
                self._add(
                    "CRITICAL",
                    "MISSING_HTTP_TIMEOUT",
                    node,
                    f"Outbound HTTP call '{resolved or raw}()' has {reason}",
                    "Pass a bounded timeout= value (for example timeout=5.0 or timeout=(2.0, 10.0)).",
                )

        # 3. Blocking sync I/O inside async def
        if self.async_depth > 0:
            blocking_name = self._is_blocking_in_async_call(resolved)
            if blocking_name:
                self._add(
                    "CRITICAL",
                    "BLOCKING_IO_IN_ASYNC",
                    node,
                    f"Blocking call '{blocking_name}' executed inside async def.",
                    "Use httpx.AsyncClient / asyncio.sleep() or offload synchronous calls to a threadpool.",
                )

        # 4. Unsafe deserialization
        if resolved in {"pickle.load", "pickle.loads", "_pickle.load", "_pickle.loads", "cPickle.load", "cPickle.loads"}:
            self._add(
                "CRITICAL",
                "UNSAFE_DESERIALIZATION",
                node,
                f"Unsafe deserialization call '{resolved}()' can execute arbitrary code.",
                "Replace pickle with JSON or schema-validated serialization formats.",
            )
        elif resolved in {"yaml.load", "yaml.load_all"} and not has_safe_yaml_loader(node):
            self._add(
                "CRITICAL",
                "UNSAFE_DESERIALIZATION",
                node,
                f"'{resolved}()' called without an explicit SafeLoader.",
                "Use yaml.safe_load() / yaml.safe_load_all() or pass Loader=yaml.SafeLoader.",
            )

        # 5. Unvalidated raw request.json()
        if raw in {"request.json", "req.json"} and id(node) not in self.parent_calls:
            self._add(
                "MODERATE",
                "UNVALIDATED_REQUEST_JSON",
                node,
                f"Raw '{raw}()' payload is not directly wrapped in schema validation.",
                "Validate request JSON with Pydantic, Marshmallow, or a DRF serializer before use.",
            )

        self.generic_visit(node)


def audit_target(target: Path, extra_ignores: Set[str], dry_run: bool) -> Dict[str, object]:
    files = collect_python_files(target, extra_ignores)
    base_dir = target if target.is_dir() else target.parent
    findings: List[Finding] = []
    parse_errors = 0

    for fpath in files:
        rel_path = fpath.relative_to(base_dir).as_posix()
        try:
            source = fpath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            parse_errors += 1
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="PARSE_ERROR",
                    path=rel_path,
                    line=1,
                    message=f"Could not read Python file as UTF-8: {exc}",
                    suggestion="Ensure source file is valid UTF-8 before running reliability checks.",
                )
            )
            continue

        try:
            tree = ast.parse(source, filename=rel_path)
        except SyntaxError as exc:
            parse_errors += 1
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="PARSE_ERROR",
                    path=rel_path,
                    line=int(exc.lineno or 1),
                    message=f"Python syntax error: {exc.msg}",
                    suggestion="Fix syntax errors so AST checks can inspect this module completely.",
                )
            )
            continue

        visitor = ApiFileVisitor(rel_path)
        visitor.visit(tree)
        findings.extend(visitor.findings)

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
        "target": target.as_posix(),
        "summary": {
            "files_scanned": len(files),
            "parse_errors": parse_errors,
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
        f"Python API Reliability Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | Parse errors: {summary['parse_errors']}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    for item in report["findings"]:
        lines.append(
            f"{item['severity']} | {item['code']} | {item['path']}:{item['line']} | {item['message']}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target}\n")
        return 2
    if not target.is_file() and not target.is_dir():
        sys.stderr.write(f"error: target path is not a file or directory: {args.target}\n")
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
