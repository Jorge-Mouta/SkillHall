#!/usr/bin/env python3
"""Deterministic, offline, read-only CLI ergonomics auditor.

Python 3.10+ stdlib only. Uses Python AST analysis for .py files and
lightweight structural checks for .js/.ts/.mjs/.cjs CLI entrypoints.
Never imports target code, never accesses network, and never modifies files.

Checks:
  - sys.exit(0) / exit(0) / SystemExit(0) / process.exit(0) in error blocks (CRITICAL)
  - Missing --help / parser description on CLI entrypoints (MODERATE)
  - Mutating file operations without --dry-run flag on CLI entrypoints (MODERATE)
  - Error print() / console.log() routed to stdout instead of stderr (MODERATE)
  - Hardcoded OS-specific path literals (Windows drive letters or Unix /tmp/) (MODERATE)
  - Missing --format / --json machine-readable output option on CLI entrypoints (MINOR)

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
import re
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

PY_MUTATING_CALLS: Set[str] = {
    "shutil.rmtree",
    "shutil.move",
    "shutil.copy",
    "shutil.copy2",
    "shutil.copytree",
    "os.remove",
    "os.unlink",
    "os.rename",
    "os.replace",
}

PY_MUTATING_METHODS: Set[str] = {
    "unlink",
    "rmdir",
    "write_text",
    "write_bytes",
}

JS_SUFFIXES: Set[str] = {".js", ".ts", ".mjs", ".cjs"}
ERROR_PREFIX_RE = re.compile(r"^\s*(error|fatal|failed|warning)\s*:", re.IGNORECASE)
WIN_DRIVE_PATH_RE = re.compile(r"^[A-Za-z]:\\[^ \t\r\n]*")
UNIX_TMP_PATH_RE = re.compile(r"^/tmp(?:/|$)")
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
        description="Read-only CLI ergonomics auditor for Python and JS/TS entrypoints (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Target file or directory to audit (default: current directory).",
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


def is_zero_constant(node: ast.AST) -> bool:
    return isinstance(node, ast.Constant) and type(node.value) is int and node.value == 0


def is_hardcoded_os_path(value: str) -> bool:
    if len(value) < 4 or "\n" in value:
        return False
    # Ignore regex anchors/metacharacters
    if value.startswith("^") or "(?:" in value or "[^" in value:
        return False
    return bool(WIN_DRIVE_PATH_RE.match(value) or UNIX_TMP_PATH_RE.match(value))


def collect_target_files(target: Path, extra_ignores: Set[str]) -> List[Path]:
    if target.is_file():
        return [target] if target.suffix == ".py" or target.suffix in JS_SUFFIXES else []
    ignored_dirs = DEFAULT_IGNORED_DIRS | extra_ignores
    files: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored_dirs)
        current = Path(root_str)
        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.is_symlink():
                continue
            if fpath.suffix == ".py" or fpath.suffix in JS_SUFFIXES:
                files.append(fpath)
    return files


class PyCliVisitor(ast.NodeVisitor):
    def __init__(self, rel_path: str, source: str) -> None:
        self.rel_path = rel_path
        self.source = source
        self.findings: List[Finding] = []
        self.except_depth = 0
        self.has_main_guard = False
        self.has_parser_lib = False
        self.uses_sys_argv = False
        self.parser_calls_total = 0
        self.parser_calls_with_desc = 0
        self.declared_flags: Set[str] = set()
        self.mutating_lines: List[Tuple[int, str]] = []
        self.docstring_nodes: Set[int] = set()
        self.imported_aliases: Dict[str, str] = {}

    def _add(self, severity: str, code: str, line: int, message: str, suggestion: str) -> None:
        self.findings.append(
            Finding(
                severity=severity,
                code=code,
                path=self.rel_path,
                line=max(1, int(line)),
                message=message,
                suggestion=suggestion,
            )
        )

    def _mark_docstring(self, body: Sequence[ast.stmt]) -> None:
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
            if isinstance(body[0].value.value, str):
                self.docstring_nodes.add(id(body[0].value))

    def _resolve_call_name(self, call: ast.Call) -> str:
        raw = dotted_name(call.func)
        if not raw:
            return ""
        parts = raw.split(".", 1)
        root_resolved = self.imported_aliases.get(parts[0], parts[0])
        return f"{root_resolved}.{parts[1]}" if len(parts) > 1 else root_resolved

    def visit_Module(self, node: ast.Module) -> None:
        self._mark_docstring(node.body)
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._mark_docstring(node.body)
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._mark_docstring(node.body)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._mark_docstring(node.body)
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            local = alias.asname or alias.name.split(".")[0]
            self.imported_aliases[local] = alias.name
            if alias.name in {"argparse", "click", "typer", "optparse"}:
                self.has_parser_lib = True
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        mod = node.module or ""
        if mod in {"argparse", "click", "typer", "optparse"}:
            self.has_parser_lib = True
        for alias in node.names:
            full = f"{mod}.{alias.name}" if mod else alias.name
            local = alias.asname or alias.name
            self.imported_aliases[local] = full
        self.generic_visit(node)

    def visit_If(self, node: ast.If) -> None:
        if (
            isinstance(node.test, ast.Compare)
            and isinstance(node.test.left, ast.Name)
            and node.test.left.id == "__name__"
            and any(isinstance(c, ast.Constant) and c.value == "__main__" for c in node.test.comparators)
        ):
            self.has_main_guard = True
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if dotted_name(node) == "sys.argv":
            self.uses_sys_argv = True
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        self.except_depth += 1
        self.generic_visit(node)
        self.except_depth -= 1

    def visit_Raise(self, node: ast.Raise) -> None:
        if self.except_depth > 0 and isinstance(node.exc, ast.Call):
            exc_name = dotted_name(node.exc.func)
            if exc_name == "SystemExit" and node.exc.args and is_zero_constant(node.exc.args[0]):
                self._add(
                    "CRITICAL",
                    "ZERO_EXIT_ON_ERROR",
                    node.lineno,
                    "raise SystemExit(0) inside except block masks failure as success.",
                    "Exit with a non-zero status code (1 for runtime failure, 2 for usage errors).",
                )
        self.generic_visit(node)

    def _print_targets_stderr(self, call: ast.Call) -> bool:
        for kw in call.keywords:
            if kw.arg == "file":
                target_name = dotted_name(kw.value)
                if "stderr" in target_name:
                    return True
        return False

    def _first_str_literal(self, node: ast.AST) -> str | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.JoinedStr) and node.values:
            first = node.values[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                return first.value
        return None

    def visit_Call(self, node: ast.Call) -> None:
        raw = dotted_name(node.func)
        resolved = self._resolve_call_name(node)
        tail = raw.split(".")[-1] if raw else ""

        # Track parser creation and description
        if resolved in {"argparse.ArgumentParser", "ArgumentParser", "optparse.OptionParser"}:
            self.has_parser_lib = True
            self.parser_calls_total += 1
            for kw in node.keywords:
                if kw.arg == "description":
                    if not (isinstance(kw.value, ast.Constant) and not str(kw.value.value).strip()):
                        self.parser_calls_with_desc += 1
                        break

        # Track declared CLI flags
        if tail in {"add_argument", "option", "Option", "Argument"}:
            for arg in node.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith("--"):
                    self.declared_flags.add(arg.value)

        # Check exit(0) inside except
        if self.except_depth > 0 and resolved in {"sys.exit", "exit", "os._exit"}:
            if node.args and is_zero_constant(node.args[0]):
                self._add(
                    "CRITICAL",
                    "ZERO_EXIT_ON_ERROR",
                    node.lineno,
                    f"{resolved}(0) inside except block masks failure as success.",
                    "Exit with a non-zero status code (1 for runtime error, 2 for invalid usage).",
                )

        # Check print() error output sent to stdout instead of stderr
        if raw == "print" and not self._print_targets_stderr(node):
            is_error_msg = False
            if self.except_depth > 0:
                is_error_msg = True
            elif node.args:
                lead = self._first_str_literal(node.args[0])
                if lead and ERROR_PREFIX_RE.match(lead):
                    is_error_msg = True
            if is_error_msg:
                self._add(
                    "MODERATE",
                    "ERROR_TO_STDOUT",
                    node.lineno,
                    "Error or exception message printed to stdout instead of stderr.",
                    "Pass file=sys.stderr to print() or call sys.stderr.write() so stdout stays pipe-safe.",
                )

        # Track mutating file ops
        if resolved in PY_MUTATING_CALLS:
            self.mutating_lines.append((node.lineno, resolved))
        elif tail in PY_MUTATING_METHODS and raw:
            self.mutating_lines.append((node.lineno, raw))

        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str) and id(node) not in self.docstring_nodes:
            if is_hardcoded_os_path(node.value):
                self._add(
                    "MODERATE",
                    "HARDCODED_OS_PATH",
                    node.lineno,
                    f"Hardcoded OS-specific path literal: {node.value!r}.",
                    "Use pathlib.Path joining and tempfile.gettempdir() for cross-platform portability.",
                )
        self.generic_visit(node)

    def finalize_entrypoint_checks(self) -> bool:
        has_shebang = self.source.startswith("#!")
        is_cli_entrypoint = self.has_main_guard or self.has_parser_lib or self.uses_sys_argv or has_shebang
        if not is_cli_entrypoint:
            return False

        if self.parser_calls_total > 0 and self.parser_calls_with_desc == 0:
            self._add(
                "MODERATE",
                "MISSING_HELP_DESCRIPTION",
                1,
                "ArgumentParser is missing a clear description= for --help output.",
                "Add description='...' (and optional epilog examples) to ArgumentParser().",
            )
        elif self.parser_calls_total == 0 and self.uses_sys_argv and not self.has_parser_lib:
            self._add(
                "MODERATE",
                "MISSING_HELP_DESCRIPTION",
                1,
                "CLI reads sys.argv directly without a structured parser providing --help.",
                "Use argparse, click, or typer with a clear description and usage examples.",
            )

        if self.mutating_lines and "--dry-run" not in self.declared_flags and "--dry-run" not in self.source:
            line, op_name = self.mutating_lines[0]
            self._add(
                "MODERATE",
                "MUTATING_WITHOUT_DRY_RUN",
                line,
                f"CLI performs mutating operation '{op_name}' without exposing --dry-run.",
                "Add a --dry-run flag that previews changes without mutating files.",
            )

        has_machine_flag = any(
            flag in self.declared_flags for flag in ("--format", "--json", "--output-format")
        ) or ("--json" in self.source or "--format" in self.source)
        if not has_machine_flag:
            self._add(
                "MINOR",
                "MISSING_MACHINE_OUTPUT_FORMAT",
                1,
                "CLI entrypoint does not declare a --format or --json option for machine output.",
                "Add --format json|text or --json so scripts and CI pipelines can parse output reliably.",
            )

        return True


def audit_js_ts_file(rel_path: str, source: str) -> Tuple[List[Finding], bool]:
    findings: List[Finding] = []
    lines = source.splitlines()
    is_cli = bool(
        source.startswith("#!")
        or re.search(r"\bprocess\.argv\b", source)
        or re.search(r"""\brequire\(['"](commander|yargs)['"]\)|\bfrom\s+['"](commander|yargs)['"]""", source)
    )

    in_catch = False
    catch_depth = 0
    brace_depth = 0
    has_dry_run = "--dry-run" in source
    has_machine_flag = bool(re.search(r"--(json|format|output-format)\b", source))
    has_desc = bool(re.search(r"\.(description|usage|help)\s*\(", source))
    first_mutation: Tuple[int, str] | None = None

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("//") or stripped.startswith("*"):
            continue

        # Handle '} catch (...) {' accurately by applying braces before 'catch' first.
        catch_match = re.search(r"\bcatch\b", line)
        entered_catch_this_line = False
        if catch_match:
            before_catch = line[: catch_match.start()]
            after_catch = line[catch_match.start() :]
            brace_depth += before_catch.count("{") - before_catch.count("}")
            in_catch = True
            catch_depth = brace_depth
            entered_catch_this_line = True
            brace_depth += after_catch.count("{") - after_catch.count("}")
        else:
            brace_depth += line.count("{") - line.count("}")

        if in_catch:
            if re.search(r"\bprocess\.exit\s*\(\s*0\s*\)", line):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="ZERO_EXIT_ON_ERROR",
                        path=rel_path,
                        line=idx,
                        message="process.exit(0) inside catch block masks failure as success.",
                        suggestion="Set process.exitCode = 1 or exit with a non-zero status code on errors.",
                    )
                )
            if re.search(r"\bconsole\.log\s*\(", line):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="ERROR_TO_STDOUT",
                        path=rel_path,
                        line=idx,
                        message="console.log() used inside catch block writes errors to stdout.",
                        suggestion="Use console.error() so error diagnostics go to stderr.",
                    )
                )

        if re.search(r"""\bconsole\.log\s*\(\s*['"`]\s*(error|fatal|failed|warning)\s*:""", line, re.IGNORECASE):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="ERROR_TO_STDOUT",
                    path=rel_path,
                    line=idx,
                    message="Error or warning message written via console.log() to stdout.",
                    suggestion="Route diagnostics to stderr using console.error().",
                )
            )

        for match in re.finditer(r"""(['"])([^'"\r\n]{4,})\1""", line):
            lit = match.group(2)
            if is_hardcoded_os_path(lit):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="HARDCODED_OS_PATH",
                        path=rel_path,
                        line=idx,
                        message=f"Hardcoded OS-specific path literal: {lit!r}.",
                        suggestion="Use node:path (path.join) and node:os (os.tmpdir()) for portability.",
                    )
                )

        mut_match = re.search(
            r"\b(fs\.(?:unlink|rm|writeFile|rename)(?:Sync)?|(?:unlink|rm|writeFile|rename)Sync)\s*\(",
            line,
        )
        if mut_match and first_mutation is None:
            first_mutation = (idx, mut_match.group(1))

        if in_catch and brace_depth <= catch_depth and not (entered_catch_this_line and "{" not in line[catch_match.start():]):
            if "}" in (line[catch_match.start():] if entered_catch_this_line else line):
                in_catch = False

    if is_cli:
        if not has_desc:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_HELP_DESCRIPTION",
                    path=rel_path,
                    line=1,
                    message="JS/TS CLI entrypoint is missing a parser description or usage help.",
                    suggestion="Add .description() / .usage() help metadata and concise examples.",
                )
            )
        if first_mutation is not None and not has_dry_run:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MUTATING_WITHOUT_DRY_RUN",
                    path=rel_path,
                    line=first_mutation[0],
                    message=f"CLI performs mutating operation '{first_mutation[1]}' without --dry-run.",
                    suggestion="Add a --dry-run flag to preview destructive or write operations safely.",
                )
            )
        if not has_machine_flag:
            findings.append(
                Finding(
                    severity="MINOR",
                    code="MISSING_MACHINE_OUTPUT_FORMAT",
                    path=rel_path,
                    line=1,
                    message="JS/TS CLI entrypoint does not expose --json or --format output.",
                    suggestion="Add --format json|text or --json for automated consumers.",
                )
            )

    return findings, is_cli


def audit_target(target: Path, extra_ignores: Set[str], dry_run: bool) -> Dict[str, object]:
    files = collect_target_files(target, extra_ignores)
    base_dir = target if target.is_dir() else target.parent
    findings: List[Finding] = []
    parse_errors = 0
    entrypoints = 0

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
                    message=f"Could not read file as UTF-8: {exc}",
                    suggestion="Save source file as UTF-8 without invalid byte sequences.",
                )
            )
            continue

        if fpath.suffix == ".py":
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
                        suggestion="Fix syntax errors so AST checks can inspect this entrypoint.",
                    )
                )
                continue
            visitor = PyCliVisitor(rel_path, source)
            visitor.visit(tree)
            if visitor.finalize_entrypoint_checks():
                entrypoints += 1
            findings.extend(visitor.findings)
        else:
            js_findings, is_cli = audit_js_ts_file(rel_path, source)
            if is_cli:
                entrypoints += 1
            findings.extend(js_findings)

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
            "entrypoints_detected": entrypoints,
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
        f"CLI Ergonomics Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | Entrypoints: {summary['entrypoints_detected']} | "
            f"Parse errors: {summary['parse_errors']}"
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
