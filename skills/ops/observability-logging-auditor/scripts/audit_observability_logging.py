#!/usr/bin/env python3
"""Deterministic, offline, read-only observability and logging auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Scans .py, .js, and .ts backend service files for:
  - Logging secrets or auth headers (authorization, cookie, api_key, password, token) (CRITICAL)
  - except/catch blocks logging a generic message without exception context/stack (MODERATE)
  - Raw print() / console.log() calls in service code instead of structured logger (MODERATE)
  - Missing /health, /healthz, or /readyz probe route across a service directory (MODERATE)
  - Missing correlation / request-id header propagation across a service directory (MINOR)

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

SKIP_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
    "coverage",
    ".pytest_cache",
}

SUPPORTED_EXTENSIONS: Set[str] = {".py", ".js", ".ts"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

SECRET_FIELD_RE = re.compile(
    r"\b(?:authorization|cookie|set-cookie|x-api-key|api_?key|passwd|password|access_token|refresh_token|auth_token|token)\b",
    re.IGNORECASE,
)
SAFE_REDACTION_RE = re.compile(
    r"(?:\[?redacted\]?|\*{3,}|masked|sanitized|len\s*\(|\.length\b|bool\s*\()",
    re.IGNORECASE,
)
LOG_METHOD_NAMES: Set[str] = {
    "debug",
    "info",
    "warning",
    "warn",
    "error",
    "critical",
    "fatal",
    "exception",
    "log",
}
PY_LOGGER_BASES: Set[str] = {"logger", "log", "logging", "structlog"}
JS_LOG_CALL_RE = re.compile(
    r"\b(?:logger|log|pino|winston|console)\.(?:debug|info|warn|warning|error|fatal|trace|log)\s*\(",
    re.IGNORECASE,
)
JS_CONSOLE_LOG_RE = re.compile(r"\bconsole\.log\s*\(")
JS_CATCH_RE = re.compile(r"\bcatch\s*(?:\(\s*([A-Za-z_$][A-Za-z0-9_$]*)(?:\s*:\s*[^)]+)?\s*\))?\s*\{")
HEALTH_ROUTE_RE = re.compile(r"""['"`]/(?:health|healthz|ready|readyz|livez)(?:['"`/?])""", re.IGNORECASE)
CORRELATION_ID_RE = re.compile(
    r"\b(?:x-request-id|request_id|requestid|x-correlation-id|correlation_id|correlationid|traceparent|trace_id|traceid)\b",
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
        description="Read-only backend observability and logging auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Target service directory or source file (.py, .js, .ts).",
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
    return parser.parse_args(argv)


def is_test_file(path: Path) -> bool:
    name = path.name.lower()
    if name.startswith("test_") or name.endswith("_test.py"):
        return True
    if name.endswith((".test.js", ".spec.js", ".test.ts", ".spec.ts")):
        return True
    parts_low = {p.lower() for p in path.parts}
    if "tests" in parts_low or "__tests__" in parts_low:
        return True
    return False


def discover_source_files(target: Path) -> List[Path]:
    if target.is_file():
        return [target] if target.suffix.lower() in SUPPORTED_EXTENSIONS else []
    files: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        root_path = Path(root_str)
        for fname in sorted(filenames):
            fpath = root_path / fname
            if fpath.suffix.lower() in SUPPORTED_EXTENSIONS and not is_test_file(fpath):
                files.append(fpath)
    return files


def _dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def _is_python_log_call(call: ast.Call) -> Tuple[bool, str, str]:
    """Return (is_log_call, base_name, method_name)."""
    name = _dotted_name(call.func)
    if name == "print":
        return True, "builtin", "print"
    if "." not in name:
        return False, "", ""
    parts = name.split(".")
    method = parts[-1].lower()
    base = parts[0].lower()
    if method in LOG_METHOD_NAMES and (
        base in PY_LOGGER_BASES or base.endswith("log") or base.endswith("logger")
    ):
        return True, base, method
    if len(parts) >= 2 and method in LOG_METHOD_NAMES and (
        parts[-2].lower() in PY_LOGGER_BASES
        or parts[-2].lower().endswith("log")
        or parts[-2].lower().endswith("logger")
    ):
        return True, parts[-2].lower(), method
    return False, "", ""


def _node_mentions_secret(node: ast.AST) -> Optional[str]:
    """Inspect non-constant AST expressions or formatted strings for secret field references."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return None
    src = ast.unparse(node) if hasattr(ast, "unparse") else ""
    if not src or SAFE_REDACTION_RE.search(src):
        return None
    match = SECRET_FIELD_RE.search(src)
    return match.group(0) if match else None


def _call_has_secret_exposure(call: ast.Call) -> Optional[str]:
    for arg in call.args:
        if isinstance(arg, ast.JoinedStr):
            for part in arg.values:
                if isinstance(part, ast.FormattedValue):
                    hit = _node_mentions_secret(part.value)
                    if hit:
                        return hit
        elif isinstance(arg, ast.Dict):
            for val in arg.values:
                if val is not None:
                    hit = _node_mentions_secret(val)
                    if hit:
                        return hit
        elif isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            # Ignore pure prose messages mentioning e.g. "token expired" with no interpolated value
            continue
        else:
            hit = _node_mentions_secret(arg)
            if hit:
                return hit
    for kw in call.keywords:
        if kw.arg == "extra":
            hit = _node_mentions_secret(kw.value)
            if hit:
                return hit
        elif kw.arg and SECRET_FIELD_RE.search(kw.arg):
            val_src = ast.unparse(kw.value) if hasattr(ast, "unparse") else ""
            if not SAFE_REDACTION_RE.search(val_src):
                return kw.arg
        else:
            hit = _node_mentions_secret(kw.value)
            if hit:
                return hit
    return None


def _call_has_exception_context(call: ast.Call, method: str, exc_name: Optional[str]) -> bool:
    if method == "exception":
        return True
    for kw in call.keywords:
        if kw.arg == "exc_info":
            if isinstance(kw.value, ast.Constant) and bool(kw.value.value) is False:
                continue
            return True
        if kw.arg in {"stack_info", "stack"}:
            return True
    for node in call.args + [kw.value for kw in call.keywords]:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            continue
        src = ast.unparse(node) if hasattr(ast, "unparse") else ""
        if exc_name and re.search(rf"\b{re.escape(exc_name)}\b", src):
            return True
        if re.search(r"\b(?:traceback|format_exc|exc_info)\b", src):
            return True
    return False


def audit_python_file(text: str, rel_path: str, findings: List[Finding]) -> None:
    try:
        tree = ast.parse(text, filename=rel_path)
    except SyntaxError:
        return

    reported_bare_except_lines: Set[int] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            exc_name = node.name
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call):
                    is_log, _base, method = _is_python_log_call(sub)
                    if is_log and method != "print":
                        if not _call_has_exception_context(sub, method, exc_name):
                            line_no = getattr(sub, "lineno", node.lineno)
                            if line_no not in reported_bare_except_lines:
                                reported_bare_except_lines.add(line_no)
                                findings.append(
                                    Finding(
                                        severity="MODERATE",
                                        code="BARE_EXCEPTION_LOG",
                                        path=rel_path,
                                        line=line_no,
                                        message="Exception handler logs a generic message without exception context or stack trace.",
                                        suggestion="Use logger.exception(...) or pass exc_info=True.",
                                    )
                                )

        if isinstance(node, ast.Call):
            is_log, _base, method = _is_python_log_call(node)
            if not is_log:
                continue
            line_no = getattr(node, "lineno", 0)
            if method == "print":
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="UNSTRUCTURED_STDOUT_LOG",
                        path=rel_path,
                        line=line_no,
                        message="Raw print() call used instead of a structured JSON logger.",
                        suggestion="Replace print() with a structured logger emitting JSON with level and request_id.",
                    )
                )
            secret_hit = _call_has_secret_exposure(node)
            if secret_hit:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="SECRET_LOGGED",
                        path=rel_path,
                        line=line_no,
                        message=f"Log statement references sensitive field '{secret_hit}' without redaction.",
                        suggestion="Remove or redact sensitive credentials and auth headers before logging.",
                    )
                )


def _strip_js_line_comment(line: str) -> str:
    stripped = line.lstrip()
    if stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
        return ""
    return line


def _extract_call_args_snippet(lines: List[str], start_idx: int, col_after_paren: int) -> str:
    """Extract balanced-parenthesis argument text starting after '(' across up to 8 lines."""
    depth = 1
    chunks: List[str] = []
    first = lines[start_idx][col_after_paren:]
    for offset, segment in enumerate([first] + lines[start_idx + 1 : start_idx + 8]):
        for ch in segment:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return "".join(chunks)
            chunks.append(ch)
        chunks.append(" ")
        if offset >= 7:
            break
    return "".join(chunks)


def _js_args_have_secret_exposure(args_text: str) -> Optional[str]:
    if not args_text or SAFE_REDACTION_RE.search(args_text):
        return None
    # Strip pure single/double-quoted static messages that have no dynamic expressions
    cleaned = re.sub(r"""(?<!\$)(?:'[^']*'|"[^"]*")""", " ", args_text)
    # Inside template literals keep only ${...} expressions
    template_exprs = " ".join(re.findall(r"\$\{([^}]+)\}", args_text))
    cleaned_no_tpl = re.sub(r"`[^`]*`", " ", cleaned)
    probe = f"{cleaned_no_tpl} {template_exprs}"
    match = SECRET_FIELD_RE.search(probe)
    return match.group(0) if match else None


def audit_js_ts_file(text: str, rel_path: str, findings: List[Finding]) -> None:
    lines = text.splitlines()
    for idx, raw_line in enumerate(lines):
        line_no = idx + 1
        code_line = _strip_js_line_comment(raw_line)
        if not code_line:
            continue

        if JS_CONSOLE_LOG_RE.search(code_line):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="UNSTRUCTURED_STDOUT_LOG",
                    path=rel_path,
                    line=line_no,
                    message="Raw console.log() call used instead of a structured JSON logger.",
                    suggestion="Replace console.log() with a structured JSON logger with level and request_id.",
                )
            )

        for match in JS_LOG_CALL_RE.finditer(code_line):
            args_text = _extract_call_args_snippet(lines, idx, match.end())
            secret_hit = _js_args_have_secret_exposure(args_text)
            if secret_hit:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="SECRET_LOGGED",
                        path=rel_path,
                        line=line_no,
                        message=f"Log statement references sensitive field '{secret_hit}' without redaction.",
                        suggestion="Remove or redact sensitive credentials and auth headers before logging.",
                    )
                )

    # Brace-aware inspection of catch blocks for bare log messages
    brace_lines = lines
    for idx, raw_line in enumerate(brace_lines):
        code_line = _strip_js_line_comment(raw_line)
        if not code_line:
            continue
        cmatch = JS_CATCH_RE.search(code_line)
        if not cmatch:
            continue
        err_var = cmatch.group(1)
        depth = 1
        block_lines: List[Tuple[int, str]] = []
        remainder = code_line[cmatch.end() :]
        scan_items: List[Tuple[int, str]] = [(idx + 1, remainder)] + [
            (j + 1, _strip_js_line_comment(brace_lines[j]))
            for j in range(idx + 1, min(len(brace_lines), idx + 40))
        ]
        for lno, seg in scan_items:
            buf: List[str] = []
            for ch in seg:
                if ch == "{":
                    depth += 1
                    buf.append(ch)
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        break
                    buf.append(ch)
                else:
                    buf.append(ch)
            block_lines.append((lno, "".join(buf)))
            if depth == 0:
                break

        for lno, bline in block_lines:
            lmatch = JS_LOG_CALL_RE.search(bline)
            if not lmatch:
                continue
            args_text = bline[lmatch.end() :]
            if ")" in args_text:
                args_text = args_text.split(")", 1)[0]
            has_err = bool(err_var and re.search(rf"\b{re.escape(err_var)}\b", args_text))
            has_stack = bool(re.search(r"\b(?:stack|err|error)\b", args_text, re.IGNORECASE))
            if not has_err and not has_stack:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="BARE_EXCEPTION_LOG",
                        path=rel_path,
                        line=lno,
                        message="catch block logs a generic message without error object or stack trace.",
                        suggestion="Include the caught error object (with stack trace) in the structured log payload.",
                    )
                )


def audit_target(target_path: Path, dry_run: bool) -> Dict[str, object]:
    base_root = target_path.parent if target_path.is_file() else target_path
    files = discover_source_files(target_path)
    findings: List[Finding] = []
    has_health_probe = False
    has_correlation_id = False

    for fpath in files:
        try:
            rel_path = fpath.relative_to(base_root).as_posix()
        except ValueError:
            rel_path = fpath.name
        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        if HEALTH_ROUTE_RE.search(text):
            has_health_probe = True
        if CORRELATION_ID_RE.search(text):
            has_correlation_id = True

        suffix = fpath.suffix.lower()
        if suffix == ".py":
            audit_python_file(text, rel_path, findings)
        elif suffix in {".js", ".ts"}:
            audit_js_ts_file(text, rel_path, findings)

    if files and target_path.is_dir():
        if not has_health_probe:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_HEALTH_PROBE",
                    path=".",
                    line=0,
                    message="No /health, /healthz, or /readyz probe route detected across service files.",
                    suggestion="Expose lightweight /healthz (liveness) and /readyz (readiness) routes.",
                )
            )
        if not has_correlation_id:
            findings.append(
                Finding(
                    severity="MINOR",
                    code="MISSING_CORRELATION_ID",
                    path=".",
                    line=0,
                    message="No correlation or request-ID header propagation detected across service files.",
                    suggestion="Read or generate X-Request-ID in middleware and attach it to every structured log line.",
                )
            )

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.path, item.line, item.code))

    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif findings:
        status = "findings"
    else:
        status = "observable"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1

    return {
        "status": status,
        "dry_run": dry_run,
        "target": target_path.as_posix(),
        "summary": {
            "files_scanned": len(files),
            "has_health_probe": has_health_probe,
            "has_correlation_id": has_correlation_id,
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
        f"Observability & Logging Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | HealthProbe: {summary['has_health_probe']} | "
            f"CorrelationID: {summary['has_correlation_id']}"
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
            loc = f"{item['path']}:{item['line']}" if item["line"] else item["path"]
            lines.append(f"{item['severity']} | {item['code']} | {loc} | {item['message']}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target_path = Path(args.target_path).resolve()
    if not target_path.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target_path}\n")
        return 2

    report = audit_target(target_path=target_path, dry_run=args.dry_run)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
