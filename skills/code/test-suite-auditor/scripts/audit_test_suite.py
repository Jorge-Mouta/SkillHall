#!/usr/bin/env python3
"""Deterministic test-suite quality auditor for Python (pytest/unittest) and JS/TS (jest/vitest).

Zero external dependencies (Python 3.10+ stdlib only). Offline and read-only.
Exit codes:
  0 = Zero CRITICAL findings (or --dry-run)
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
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}

PY_TEST_RE = re.compile(r"^(test_.*\.py|.*_test\.py)$")
JS_TEST_RE = re.compile(r"\.(test|spec)\.(js|ts|jsx|tsx)$")

PY_SKIP_DECORATORS = {
    "pytest.mark.skip",
    "pytest.mark.skipif",
    "mark.skip",
    "mark.skipif",
    "unittest.skip",
    "unittest.skipIf",
    "unittest.skipUnless",
    "skip",
    "skipIf",
    "skipUnless",
}

PY_MOCK_CALLS = {
    "patch",
    "mock.patch",
    "unittest.mock.patch",
    "patch.object",
    "mock.patch.object",
    "MagicMock",
    "mock.MagicMock",
    "unittest.mock.MagicMock",
    "Mock",
    "mock.Mock",
    "unittest.mock.Mock",
    "AsyncMock",
    "mock.AsyncMock",
    "unittest.mock.AsyncMock",
    "create_autospec",
    "mock.create_autospec",
    "mocker.patch",
    "mocker.spy",
    "monkeypatch.setattr",
}

PY_SLEEP_CALLS = {"time.sleep", "asyncio.sleep", "sleep"}
PY_EXCEPTION_ASSERT_CALLS = {
    "pytest.raises",
    "raises",
    "pytest.warns",
    "warns",
    "self.assertRaises",
    "self.assertRaisesRegex",
    "self.assertWarns",
    "self.assertLogs",
    "pytest.fail",
    "self.fail",
}

JS_MOCK_RE = re.compile(
    r"\b(?:jest|vi)\.(?:fn|mock|spyOn)\s*\(|\.(?:mockReturnValue|mockResolvedValue|mockRejectedValue|mockImplementation)\w*\s*\("
)
JS_ASSERT_RE = re.compile(r"\b(?:expect|assert)\s*\(|\bassert\.[a-zA-Z_$][\w$]*\s*\(|\.should\b")
JS_SLEEP_RE = re.compile(r"\b(?:setTimeout|setInterval)\s*\(")
JS_SKIP_RE = re.compile(r"\b(?:test|it|describe)\.skip\s*\(|\b(?:xit|xtest)\s*\(")
JS_TEST_START_RE = re.compile(
    r"(?:^|[\s;{}])(?P<fn>(?:test|it)(?:\.(?:only|skip|concurrent))?|xit|xtest)\s*\(",
    re.MULTILINE,
)
JS_TAUTOLOGY_RE = re.compile(
    r"\bexpect\s*\(\s*(true)\s*\)\s*\.\s*(?:toBe|toEqual|toStrictEqual)\s*\(\s*true\s*\)"
    r"|\bexpect\s*\(\s*(false)\s*\)\s*\.\s*(?:toBe|toEqual|toStrictEqual)\s*\(\s*false\s*\)"
    r"|\bexpect\s*\(\s*true\s*\)\s*\.\s*toBeTruthy\s*\(\s*\)"
    r"|\bexpect\s*\(\s*false\s*\)\s*\.\s*toBeFalsy\s*\(\s*\)"
    r"|\bexpect\s*\(\s*([0-9]+(?:\.[0-9]+)?|['\"][^'\"]*['\"]|[a-zA-Z_$][\w$]*)\s*\)\s*\.\s*(?:toBe|toEqual|toStrictEqual)\s*\(\s*\3\s*\)"
    r"|\bassert(?:\.ok)?\s*\(\s*true\s*\)"
    r"|\bassert\.(?:strictEqual|equal|deepStrictEqual|deepEqual)\s*\(\s*([0-9]+(?:\.[0-9]+)?|['\"][^'\"]*['\"]|true|false)\s*,\s*\4\s*\)"
)
JS_CATCH_RE = re.compile(r"\bcatch\s*(?:\([^)]*\))?\s*\{")


@dataclass
class Finding:
    severity: str  # CRITICAL | MODERATE
    code: str
    file: str
    line: int
    detail: str
    remediation: str


def _dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def _is_always_truthy_constant(node: ast.AST) -> bool:
    return isinstance(node, ast.Constant) and bool(node.value)


def _is_tautological_assert(test_node: ast.AST) -> Optional[str]:
    if _is_always_truthy_constant(test_node):
        return f"assert {ast.unparse(test_node)} is always true"
    if isinstance(test_node, ast.UnaryOp) and isinstance(test_node.op, ast.Not):
        if isinstance(test_node.operand, ast.Constant) and not bool(test_node.operand.value):
            return f"assert {ast.unparse(test_node)} is always true"
    if isinstance(test_node, ast.Compare) and len(test_node.ops) == 1 and len(test_node.comparators) == 1:
        op = test_node.ops[0]
        left = test_node.left
        right = test_node.comparators[0]
        if isinstance(op, (ast.Eq, ast.Is, ast.LtE, ast.GtE)):
            if ast.dump(left) == ast.dump(right):
                return f"comparison '{ast.unparse(test_node)}' compares identical operands"
    return None


def _is_tautological_assert_call(call_node: ast.Call) -> Optional[str]:
    name = _dotted_name(call_node.func)
    if name in ("self.assertTrue", "assertTrue") and call_node.args:
        if _is_always_truthy_constant(call_node.args[0]):
            return f"{name}({ast.unparse(call_node.args[0])}) is always true"
    if name in ("self.assertFalse", "assertFalse") and call_node.args:
        if isinstance(call_node.args[0], ast.Constant) and not bool(call_node.args[0].value):
            return f"{name}({ast.unparse(call_node.args[0])}) is always true"
    if name in ("self.assertEqual", "self.assertEquals", "self.assertIs", "assertEqual") and len(call_node.args) >= 2:
        if ast.dump(call_node.args[0]) == ast.dump(call_node.args[1]):
            return f"{name} compares identical operands ({ast.unparse(call_node.args[0])})"
    return None


def _handler_swallows_exception(handler: ast.ExceptHandler) -> bool:
    if not handler.body:
        return True
    meaningful = False
    for stmt in ast.walk(handler):
        if isinstance(stmt, ast.Assert) or isinstance(stmt, ast.Raise):
            meaningful = True
            break
        if isinstance(stmt, ast.Call):
            cname = _dotted_name(stmt.func)
            if cname in ("pytest.fail", "self.fail", "fail") or "assert" in cname.lower():
                meaningful = True
                break
    if meaningful:
        return False
    # Check if body is strictly pass / ellipsis / continue / return (ignoring docstrings/prints)
    for stmt in handler.body:
        if isinstance(stmt, (ast.Pass, ast.Continue, ast.Return)):
            continue
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
            continue
        return False
    return True


def _is_test_class(node: ast.ClassDef) -> bool:
    if node.name.startswith("Test") or node.name.endswith("Test") or node.name.endswith("Tests"):
        return True
    for base in node.bases:
        bname = _dotted_name(base)
        if bname.endswith("TestCase"):
            return True
    return False


def _decorator_is_skip(dec: ast.AST) -> bool:
    target = dec.func if isinstance(dec, ast.Call) else dec
    name = _dotted_name(target)
    return name in PY_SKIP_DECORATORS or name.endswith(".skip") or name.endswith(".skipif") or name.endswith(".skipIf") or name.endswith(".skipUnless")


def _decorator_is_mock(dec: ast.AST) -> bool:
    target = dec.func if isinstance(dec, ast.Call) else dec
    name = _dotted_name(target)
    return name in PY_MOCK_CALLS or name.endswith(".patch") or name.endswith(".patch.object")


def _audit_python_file(path: Path, rel: str, max_mock_ratio: float, findings: List[Finding]) -> Tuple[int, int, int]:
    """Return (test_count, assert_count, mock_count) for a Python test file."""
    try:
        raw = path.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        text = raw.decode("utf-8")
        tree = ast.parse(text, filename=rel)
    except (OSError, UnicodeDecodeError, SyntaxError) as exc:
        findings.append(
            Finding(
                severity="MODERATE",
                code="PARSE_ERROR",
                file=rel,
                line=getattr(exc, "lineno", 1) or 1,
                detail=f"Could not parse Python test file: {exc}",
                remediation="Fix syntax or encoding errors so automated test auditing can inspect this file.",
            )
        )
        return 0, 0, 0

    test_nodes: List[Tuple[ast.FunctionDef | ast.AsyncFunctionDef, bool]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            test_nodes.append((node, False))
        elif isinstance(node, ast.ClassDef) and _is_test_class(node):
            cls_skipped = any(_decorator_is_skip(d) for d in node.decorator_list)
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test"):
                    test_nodes.append((item, cls_skipped))

    file_asserts = 0
    file_mocks = 0

    # Also count module-level mock setups outside test defs
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            cname = _dotted_name(node.func)
            if cname in PY_MOCK_CALLS:
                file_mocks += 1

    for fn, cls_skipped in test_nodes:
        skipped = cls_skipped
        for dec in fn.decorator_list:
            if _decorator_is_skip(dec):
                skipped = True
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="SKIPPED_TEST",
                        file=rel,
                        line=dec.lineno,
                        detail=f"test '{fn.name}' is skipped via decorator '@{_dotted_name(dec.func if isinstance(dec, ast.Call) else dec)}'",
                        remediation="Confirm an active ticket or environment guard justifies skipping; otherwise re-enable and fix.",
                    )
                )
            elif _decorator_is_mock(dec):
                # Decorator mock call was already counted in file_mocks walk when it's ast.Call
                if not isinstance(dec, ast.Call):
                    file_mocks += 1

        fn_asserts = 0
        for sub in ast.walk(fn):
            if isinstance(sub, ast.Assert):
                fn_asserts += 1
                file_asserts += 1
                taut = _is_tautological_assert(sub.test)
                if taut:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="TAUTOLOGICAL_ASSERTION",
                            file=rel,
                            line=sub.lineno,
                            detail=f"in '{fn.name}': {taut}",
                            remediation="Assert actual output/state from the system under test against an expected value.",
                        )
                    )
            elif isinstance(sub, ast.Call):
                cname = _dotted_name(sub.func)
                base = cname.split(".")[-1]
                if cname in PY_EXCEPTION_ASSERT_CALLS or cname.startswith("self.assert") or base.startswith("assert_"):
                    fn_asserts += 1
                    file_asserts += 1
                    taut = _is_tautological_assert_call(sub)
                    if taut:
                        findings.append(
                            Finding(
                                severity="CRITICAL",
                                code="TAUTOLOGICAL_ASSERTION",
                                file=rel,
                                line=sub.lineno,
                                detail=f"in '{fn.name}': {taut}",
                                remediation="Replace tautological assertion with a real behavioral check.",
                            )
                        )
                elif cname in ("pytest.skip", "self.skipTest", "unittest.skip"):
                    skipped = True
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="SKIPPED_TEST",
                            file=rel,
                            line=sub.lineno,
                            detail=f"test '{fn.name}' calls '{cname}()'",
                            remediation="Document the skip reason or restore execution when resolved.",
                        )
                    )
                if cname in PY_SLEEP_CALLS:
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="SLEEP_FLAKINESS",
                            file=rel,
                            line=sub.lineno,
                            detail=f"in '{fn.name}': fixed delay '{cname}()' risks timing flakiness",
                            remediation="Replace wall-clock sleep with fake timers, events, or bounded polling.",
                        )
                    )
            elif isinstance(sub, ast.ExceptHandler):
                if _handler_swallows_exception(sub):
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="SWALLOWED_EXCEPTION",
                            file=rel,
                            line=sub.lineno,
                            detail=f"in '{fn.name}': exception handler silently swallows errors without assert/raise",
                            remediation="Use pytest.raises / assertRaises or re-raise unexpected exceptions.",
                        )
                    )

        if fn_asserts == 0 and not skipped:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="ASSERTION_FREE_TEST",
                    file=rel,
                    line=fn.lineno,
                    detail=f"test '{fn.name}' contains no assertions",
                    remediation="Add assertions verifying return values, state transitions, or raised exceptions.",
                )
            )

    if test_nodes and file_mocks > 0:
        ratio = file_mocks / max(1, file_asserts)
        if ratio > max_mock_ratio:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="EXCESSIVE_MOCK_RATIO",
                    file=rel,
                    line=1,
                    detail=f"mock-to-assert ratio {ratio:.2f} exceeds ceiling {max_mock_ratio:.2f} (mocks={file_mocks}, asserts={file_asserts})",
                    remediation="Replace unnecessary mocks with real logic or in-memory fakes and add behavioral assertions.",
                )
            )

    return len(test_nodes), file_asserts, file_mocks


def _strip_js_comments_keep_lines(source: str) -> str:
    """Blank out // and /* */ comments and preserve string contents without losing line numbers."""
    out: List[str] = []
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c = source[i]
                out.append(c)
                if c == "\\" and i + 1 < n:
                    out.append(source[i + 1])
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                i += 1
            continue
        if ch == "/" and nxt == "/":
            out.append("  ")
            i += 2
            while i < n and source[i] != "\n":
                out.append(" ")
                i += 1
            continue
        if ch == "/" and nxt == "*":
            out.append("  ")
            i += 2
            while i < n:
                if source[i] == "*" and i + 1 < n and source[i + 1] == "/":
                    out.append("  ")
                    i += 2
                    break
                out.append("\n" if source[i] == "\n" else " ")
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _find_matching_brace(text: str, open_idx: int) -> int:
    depth = 0
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                i += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, idx) + 1


def _audit_js_file(path: Path, rel: str, max_mock_ratio: float, findings: List[Finding]) -> Tuple[int, int, int]:
    """Return (test_count, assert_count, mock_count) for a JS/TS test file."""
    try:
        raw = path.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        source = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        findings.append(
            Finding(
                severity="MODERATE",
                code="PARSE_ERROR",
                file=rel,
                line=1,
                detail=f"Could not read JS/TS test file: {exc}",
                remediation="Fix encoding or read permissions so automated test auditing can inspect this file.",
            )
        )
        return 0, 0, 0

    clean = _strip_js_comments_keep_lines(source)

    for m in JS_SKIP_RE.finditer(clean):
        findings.append(
            Finding(
                severity="MODERATE",
                code="SKIPPED_TEST",
                file=rel,
                line=_line_of(clean, m.start()),
                detail=f"skipped test marker '{m.group(0).strip()}' detected",
                remediation="Confirm an active ticket justifies skipping; otherwise restore and fix.",
            )
        )

    for m in JS_TAUTOLOGY_RE.finditer(clean):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="TAUTOLOGICAL_ASSERTION",
                file=rel,
                line=_line_of(clean, m.start()),
                detail=f"tautological assertion '{m.group(0).strip()}' is always true",
                remediation="Assert on real output or state instead of literals or self-equality.",
            )
        )

    for m in JS_SLEEP_RE.finditer(clean):
        findings.append(
            Finding(
                severity="MODERATE",
                code="SLEEP_FLAKINESS",
                file=rel,
                line=_line_of(clean, m.start()),
                detail=f"timer delay '{m.group(0).strip()}' risks timing flakiness",
                remediation="Use fake timers (vi.useFakeTimers / jest.useFakeTimers) or deterministic async signals.",
            )
        )

    for m in JS_CATCH_RE.finditer(clean):
        open_idx = m.end() - 1
        close_idx = _find_matching_brace(clean, open_idx)
        if close_idx != -1:
            body = clean[open_idx + 1 : close_idx].strip()
            if not body or (
                not re.search(r"\b(?:throw|expect|assert)\b", body)
                and not re.search(r"\breject\s*\(", body)
                and not re.search(r"\bdone\s*\(", body)
            ):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="SWALLOWED_EXCEPTION",
                        file=rel,
                        line=_line_of(clean, m.start()),
                        detail="catch block swallows errors without rethrowing or asserting",
                        remediation="Use expect(...).rejects.toThrow(...) or rethrow unexpected errors.",
                    )
                )

    test_count = 0
    for m in JS_TEST_START_RE.finditer(clean):
        fn_name = m.group("fn")
        if fn_name in ("xit", "xtest") or fn_name.endswith(".skip"):
            test_count += 1
            continue
        # Scan forward up to next line(s) for callback opening brace
        brace_idx = clean.find("{", m.end())
        semi_idx = clean.find("\n", m.end())
        if brace_idx == -1:
            continue
        # Ensure callback starts on the same header area (within 240 chars)
        if brace_idx - m.end() > 240:
            continue
        close_idx = _find_matching_brace(clean, brace_idx)
        if close_idx == -1:
            continue
        test_count += 1
        body = clean[brace_idx + 1 : close_idx]
        if not JS_ASSERT_RE.search(body) and ".rejects" not in body and ".resolves" not in body:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="ASSERTION_FREE_TEST",
                    file=rel,
                    line=_line_of(clean, m.start()),
                    detail=f"test block '{fn_name}(...)' contains no assertions",
                    remediation="Add expect()/assert checks verifying observable behavior or rejected promises.",
                )
            )
        _ = semi_idx

    file_asserts = len(JS_ASSERT_RE.findall(clean)) + clean.count(".rejects") + clean.count(".resolves")
    file_mocks = len(JS_MOCK_RE.findall(clean))
    if test_count > 0 and file_mocks > 0:
        ratio = file_mocks / max(1, file_asserts)
        if ratio > max_mock_ratio:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="EXCESSIVE_MOCK_RATIO",
                    file=rel,
                    line=1,
                    detail=f"mock-to-assert ratio {ratio:.2f} exceeds ceiling {max_mock_ratio:.2f} (mocks={file_mocks}, asserts={file_asserts})",
                    remediation="Reduce excessive mocks and assert real observable outcomes.",
                )
            )

    return test_count, file_asserts, file_mocks


def _discover_test_files(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    results: List[Path] = []
    for item in sorted(target.rglob("*")):
        if not item.is_file():
            continue
        if any(part in SKIP_DIRS for part in item.relative_to(target).parts):
            continue
        if PY_TEST_RE.match(item.name) or JS_TEST_RE.search(item.name):
            results.append(item)
    return results


def _format_text(report: Dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        f"Test Suite Audit: {report['target']}",
        f"Verdict: {report['verdict']} (dry_run={report['dry_run']}, max_mock_ratio={report['max_mock_ratio']})",
        f"Counts:  files={s['files']} tests={s['tests']} asserts={s['asserts']} mocks={s['mocks']} critical={s['critical']} moderate={s['moderate']}",
    ]
    if report["findings"]:
        lines.append("")
        for f in report["findings"]:
            lines.append(f"[{f['severity']}] {f['code']} @ {f['file']}:{f['line']}: {f['detail']}")
    else:
        lines.append("No test quality issues detected.")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Audit Python and JS/TS test suites for quality illusions.")
    parser.add_argument("target", help="Path to a test file or directory.")
    parser.add_argument("--dry-run", action="store_true", help="Report findings without returning a failing exit code.")
    parser.add_argument("--max-mock-ratio", type=float, default=3.0, help="Maximum allowed mock-to-assert ratio per file (default: 3.0).")
    parser.add_argument("--format", choices=("json", "text"), default="json", help="Output format (json or text).")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"Error: target path does not exist: {target}", file=sys.stderr)
        return 2
    if args.max_mock_ratio < 0:
        print("Error: --max-mock-ratio must be non-negative.", file=sys.stderr)
        return 2

    files = _discover_test_files(target)
    base_dir = target.parent if target.is_file() else target

    findings: List[Finding] = []
    total_tests = 0
    total_asserts = 0
    total_mocks = 0

    for fp in files:
        rel = fp.name if target.is_file() else fp.relative_to(base_dir).as_posix()
        if fp.suffix == ".py":
            t, a, m = _audit_python_file(fp, rel, args.max_mock_ratio, findings)
        elif JS_TEST_RE.search(fp.name):
            t, a, m = _audit_js_file(fp, rel, args.max_mock_ratio, findings)
        else:
            continue
        total_tests += t
        total_asserts += a
        total_mocks += m

    critical_count = sum(1 for f in findings if f.severity == "CRITICAL")
    moderate_count = sum(1 for f in findings if f.severity == "MODERATE")
    if critical_count > 0:
        verdict = "HOLLOW"
    elif moderate_count > 0:
        verdict = "FRAGILE"
    else:
        verdict = "SOUND"

    report: Dict[str, Any] = {
        "target": str(target),
        "dry_run": bool(args.dry_run),
        "max_mock_ratio": args.max_mock_ratio,
        "verdict": verdict,
        "summary": {
            "files": len(files),
            "tests": total_tests,
            "asserts": total_asserts,
            "mocks": total_mocks,
            "critical": critical_count,
            "moderate": moderate_count,
            "total": len(findings),
        },
        "findings": [asdict(f) for f in findings],
    }

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(_format_text(report))

    if args.dry_run:
        return 0
    return 1 if critical_count > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
