#!/usr/bin/env python3
"""Deterministic, offline, read-only TDD discipline auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Supports three target modes:
  1. JSON TDD execution log/plan (cycle-by-cycle Red-Green-Refactor evidence)
  2. Markdown TDD transcript (phase order, red failure, green pass, refactor re-run)
  3. Source + test directory (paired test files, non-trivial assertions, skipped tests),
     optionally combined with --log <json|md> for full transcript verification.

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing path, or unreadable/invalid JSON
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
from typing import Any, Dict, List, Sequence, Set, Tuple

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

SOURCE_EXTENSIONS: Set[str] = {".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".rs"}
IGNORED_SOURCE_NAMES: Set[str] = {"__init__.py", "conftest.py", "setup.py", "index.d.ts"}
SEVERITY_RANK: Dict[str, int] = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

TRIVIAL_TEXT_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\bassert\s+True\b"),
    re.compile(r"\bassert\s+1\s*==\s*1\b"),
    re.compile(r"\bassert\s+0\s*==\s*0\b"),
    re.compile(r"\bassertTrue\s*\(\s*True\s*\)"),
    re.compile(r"\bassertEqual\s*\(\s*1\s*,\s*1\s*\)"),
    re.compile(r"\bexpect\s*\(\s*true\s*\)\s*\.\s*toBe\s*\(\s*true\s*\)"),
    re.compile(r"\bexpect\s*\(\s*1\s*\)\s*\.\s*toBe\s*\(\s*1\s*\)"),
    re.compile(r"\bexpect\s*\(\s*true\s*\)\s*\.\s*toBeTruthy\s*\(\s*\)"),
)

NON_PY_ASSERT_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\bexpect\s*\("),
    re.compile(r"\bassert\b"),
    re.compile(r"\bassert_eq!\s*\("),
    re.compile(r"\bassert!\s*\("),
    re.compile(r"\bt\.(?:Error|Errorf|Fatal|Fatalf|Fail)\s*\("),
)

SKIP_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"pytest\.mark\.skip"),
    re.compile(r"unittest\.skip"),
    re.compile(r"\bit\.skip\s*\("),
    re.compile(r"\btest\.skip\s*\("),
    re.compile(r"\bdescribe\.skip\s*\("),
    re.compile(r"\bt\.Skip\s*\("),
)

NON_BEHAVIORAL_ERROR_RE = re.compile(r"(?i)\b(SyntaxError|IndentationError|TabError)\b")
PASS_SIGNAL_RE = re.compile(
    r"(?i)\b(pass|passed|passing|green|ok|all tests passed|0 failed|exit[_ ]code\s*[:=]\s*0)\b"
)
FAIL_SIGNAL_RE = re.compile(
    r"(?i)\b(fail|failed|failing|assertionerror|error|exception|exit[_ ]code\s*[:=]\s*[1-9]\d*|non-zero)\b"
)
SKIPPED_WORD_RE = re.compile(r"(?i)\b(skip|skipped|omitted|not run|pending)\b")
ASSERTION_MUTATION_RE = re.compile(
    r"(?i)(weakened|removed|deleted|loosened|commented out|relaxed|disabled)\s+(?:existing\s+|old\s+|behavioral\s+)?assertion"
)
SPECULATIVE_RE = re.compile(
    r"(?i)\b(speculative abstraction|premature abstraction|unused plugin|unused hook|unrequested factory)\b"
)


@dataclass
class Finding:
    severity: str
    code: str
    location: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only TDD Red-Green-Refactor discipline auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Target JSON log, Markdown transcript, or source+test directory (default: .).",
    )
    parser.add_argument(
        "--log",
        default="",
        help="Optional JSON or Markdown TDD execution log path when auditing a directory.",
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


def is_test_file(rel_path: Path) -> bool:
    name = rel_path.name
    stem = rel_path.stem
    parts = {p.lower() for p in rel_path.parts[:-1]}
    if name in {"conftest.py", "__init__.py"}:
        return False
    if name.startswith("test_") and name.endswith(".py"):
        return True
    if name.endswith(("_test.py", "_test.go", "_test.rs")):
        return True
    if re.search(r"\.(?:test|spec)\.(?:js|ts|jsx|tsx)$", name):
        return True
    if ("tests" in parts or "__tests__" in parts) and stem.startswith("test"):
        return True
    return False


def normalized_module_stem(rel_path: Path) -> str:
    name = rel_path.name
    if name.endswith(".py"):
        stem = rel_path.stem
        if stem.startswith("test_"):
            return stem[5:]
        if stem.endswith("_test"):
            return stem[:-5]
        return stem
    if name.endswith(("_test.go", "_test.rs")):
        return rel_path.stem[:-5]
    stripped = re.sub(r"\.(?:test|spec)\.(?:js|ts|jsx|tsx)$", "", name)
    if stripped != name:
        return stripped
    return rel_path.stem


def is_constant_truthy_pair(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant) and node.value is True:
        return True
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
        left = node.left
        right = node.comparators[0]
        op = node.ops[0]
        if isinstance(op, (ast.Eq, ast.Is)) and isinstance(left, ast.Constant) and isinstance(right, ast.Constant):
            if type(left.value) is type(right.value) and left.value == right.value:
                return True
    return False


def is_assertion_call(node: ast.Call) -> bool:
    func = node.func
    attr = ""
    if isinstance(func, ast.Attribute):
        attr = func.attr
    elif isinstance(func, ast.Name):
        attr = func.id
    if attr.startswith("assert") or attr in {"fail", "raises", "warns", "expect"}:
        return True
    return False


def is_trivial_assertion_call(node: ast.Call) -> bool:
    func = node.func
    attr = func.attr if isinstance(func, ast.Attribute) else (func.id if isinstance(func, ast.Name) else "")
    if attr in {"assertTrue", "assertFalse"} and len(node.args) == 1:
        if isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, bool):
            return True
    if attr == "assertEqual" and len(node.args) == 2:
        a, b = node.args
        if isinstance(a, ast.Constant) and isinstance(b, ast.Constant):
            if type(a.value) is type(b.value) and a.value == b.value:
                return True
    return False


def is_skip_decorator(dec: ast.AST) -> bool:
    target = dec.func if isinstance(dec, ast.Call) else dec
    if isinstance(target, ast.Attribute) and target.attr in {"skip", "skipIf", "skipUnless"}:
        return True
    if isinstance(target, ast.Name) and target.id in {"skip", "skipIf", "skipUnless"}:
        return True
    return False


def audit_python_test_file(fpath: Path, rel_str: str, findings: List[Finding]) -> Tuple[int, int]:
    """Return (test_func_count, assertion_count)."""
    try:
        src = fpath.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0, 0

    try:
        tree = ast.parse(src, filename=rel_str)
    except SyntaxError as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="TEST_SYNTAX_ERROR",
                location=rel_str,
                message=f"Python test file failed to parse at line {exc.lineno}: {exc.msg}",
                suggestion="Fix test syntax before evaluating TDD Red/Green status.",
            )
        )
        return 0, 0

    test_funcs = 0
    total_assertions = 0

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            test_funcs += 1
            if any(is_skip_decorator(dec) for dec in node.decorator_list):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="SKIPPED_TEST",
                        location=f"{rel_str}:{node.lineno}",
                        message=f"Test '{node.name}' is decorated as skipped.",
                        suggestion="Re-enable skipped tests or record explicit deferred tracking rationale.",
                    )
                )
            func_assertions = 0
            for sub in ast.walk(node):
                if isinstance(sub, ast.Assert):
                    func_assertions += 1
                    if is_constant_truthy_pair(sub.test):
                        findings.append(
                            Finding(
                                severity="CRITICAL",
                                code="TRIVIAL_ASSERTION",
                                location=f"{rel_str}:{sub.lineno}",
                                message=f"Tautological assert found in '{node.name}'.",
                                suggestion="Assert observable output, return value, or raised error instead of a constant.",
                            )
                        )
                elif isinstance(sub, ast.Call) and is_assertion_call(sub):
                    func_assertions += 1
                    if is_trivial_assertion_call(sub):
                        findings.append(
                            Finding(
                                severity="CRITICAL",
                                code="TRIVIAL_ASSERTION",
                                location=f"{rel_str}:{sub.lineno}",
                                message=f"Tautological assertion call found in '{node.name}'.",
                                suggestion="Compare actual behavior against an expected value.",
                            )
                        )
                elif isinstance(sub, ast.With) or isinstance(sub, ast.AsyncWith):
                    for item in sub.items:
                        if isinstance(item.context_expr, ast.Call) and is_assertion_call(item.context_expr):
                            func_assertions += 1
            total_assertions += func_assertions
            if func_assertions == 0:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="NO_ASSERTIONS",
                        location=f"{rel_str}:{node.lineno}",
                        message=f"Test function '{node.name}' contains zero assertions.",
                        suggestion="Add an assertion verifying observable behavior for this test case.",
                    )
                )

    if test_funcs == 0:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="NO_ASSERTIONS",
                location=rel_str,
                message="Test file contains no test_* functions.",
                suggestion="Add at least one behavioral test function before implementing code.",
            )
        )

    return test_funcs, total_assertions


def audit_non_python_test_file(fpath: Path, rel_str: str, findings: List[Finding]) -> None:
    try:
        src = fpath.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return

    for pat in SKIP_PATTERNS:
        if pat.search(src):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="SKIPPED_TEST",
                    location=rel_str,
                    message="Test file contains skipped or disabled test directive.",
                    suggestion="Re-enable skipped tests or record explicit rationale.",
                )
            )
            break

    has_trivial = any(pat.search(src) for pat in TRIVIAL_TEXT_PATTERNS)
    if has_trivial:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="TRIVIAL_ASSERTION",
                location=rel_str,
                message="Test file contains a tautological assertion.",
                suggestion="Replace tautologies with assertions on observable behavior.",
            )
        )

    has_assert = any(pat.search(src) for pat in NON_PY_ASSERT_PATTERNS)
    if not has_assert:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="NO_ASSERTIONS",
                location=rel_str,
                message="Test file contains no recognizable assertion calls.",
                suggestion="Add explicit behavioral assertions.",
            )
        )


def check_assertion_list(assertions: Sequence[str], loc: str, findings: List[Finding]) -> None:
    if not assertions:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="NO_ASSERTIONS",
                location=loc,
                message="Cycle lists zero behavioral assertions.",
                suggestion="Record concrete assertions proving observable behavior.",
            )
        )
        return
    for expr in assertions:
        if any(pat.search(str(expr)) for pat in TRIVIAL_TEXT_PATTERNS):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="TRIVIAL_ASSERTION",
                    location=loc,
                    message=f"Tautological assertion recorded: {str(expr)!r}.",
                    suggestion="Replace with a concrete assertion against observable output or error.",
                )
            )


def phase_is_failing(phase: Dict[str, Any]) -> bool:
    if "exit_code" in phase and phase["exit_code"] is not None:
        try:
            return int(phase["exit_code"]) != 0
        except (TypeError, ValueError):
            pass
    if phase.get("failed") is True:
        return True
    status = str(phase.get("status", "")).strip().lower()
    if status in {"fail", "failed", "failing", "red", "error"}:
        return True
    return False


def phase_is_passing(phase: Dict[str, Any]) -> bool:
    if "exit_code" in phase and phase["exit_code"] is not None:
        try:
            return int(phase["exit_code"]) == 0
        except (TypeError, ValueError):
            pass
    if phase.get("passed") is True:
        return True
    status = str(phase.get("status", "")).strip().lower()
    if status in {"pass", "passed", "passing", "green", "ok"}:
        return True
    return False


def audit_json_log(data: Any, source_label: str, findings: List[Finding]) -> int:
    if isinstance(data, dict) and isinstance(data.get("cycles"), list):
        cycles = data["cycles"]
    elif isinstance(data, dict) and any(k in data for k in ("red_phase", "green_phase", "refactor_phase")):
        cycles = [data]
    elif isinstance(data, list):
        cycles = data
    else:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_RED_EVIDENCE",
                location=source_label,
                message="JSON log contains no TDD 'cycles' list or red/green/refactor phase records.",
                suggestion="Provide structured cycle entries with red_phase, green_phase, and refactor_phase.",
            )
        )
        return 0

    if not cycles:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_RED_EVIDENCE",
                location=source_label,
                message="TDD cycles list is empty.",
                suggestion="Record at least one Red-Green-Refactor cycle.",
            )
        )
        return 0

    for idx, cycle in enumerate(cycles, start=1):
        if not isinstance(cycle, dict):
            continue
        cid = str(cycle.get("id") or cycle.get("name") or f"cycle-{idx}")
        loc = f"{source_label}#{cid}"

        order = cycle.get("phase_order")
        if isinstance(order, list) and order:
            norm = [str(p).strip().lower() for p in order]
            if "red" in norm and "green" in norm and norm.index("green") < norm.index("red"):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="PHASE_ORDER_VIOLATION",
                        location=loc,
                        message=f"Phase order {norm} runs green/implementation before red.",
                        suggestion="Execute and record a failing Red test before writing Green code.",
                    )
                )

        if "assertions" in cycle and isinstance(cycle["assertions"], list):
            check_assertion_list(cycle["assertions"], loc, findings)

        red = cycle.get("red_phase")
        if not isinstance(red, dict) or not red:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_RED_EVIDENCE",
                    location=loc,
                    message="Cycle is missing red_phase failing-first evidence.",
                    suggestion="Run the new behavioral test before implementation and record its failure output.",
                )
            )
        else:
            red_status = str(red.get("status", "")).strip().lower()
            if red_status in {"skipped", "omitted", "none", "missing"}:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="MISSING_RED_EVIDENCE",
                        location=loc,
                        message="Red phase was skipped or omitted.",
                        suggestion="Write and run a failing behavioral test before coding Green.",
                    )
                )
            elif phase_is_passing(red):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="RED_NOT_FAILING",
                        location=loc,
                        message="Red-phase test passed before implementation.",
                        suggestion="Verify the test actually exercises missing/broken behavior before Green.",
                    )
                )
            elif not phase_is_failing(red):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="MISSING_RED_EVIDENCE",
                        location=loc,
                        message="Red phase lacks explicit failing status or non-zero exit_code.",
                        suggestion="Record exit_code or status='failed' plus error_summary from the Red run.",
                    )
                )
            red_text = f"{red.get('error_summary', '')} {red.get('output', '')}"
            if NON_BEHAVIORAL_ERROR_RE.search(red_text):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="RED_NON_BEHAVIORAL_FAILURE",
                        location=loc,
                        message="Red failure appears caused by a syntax or indentation error instead of behavior.",
                        suggestion="Fix syntax issues and re-run Red until it fails on observable behavior.",
                    )
                )

        green = cycle.get("green_phase")
        if not isinstance(green, dict) or not green or not phase_is_passing(green):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_GREEN_EVIDENCE",
                    location=loc,
                    message="Cycle lacks passing green_phase test evidence.",
                    suggestion="Run tests after minimal implementation and record exit_code=0 / status='passed'.",
                )
            )

        speculative = cycle.get("speculative_abstractions")
        if speculative is True or (isinstance(speculative, list) and len(speculative) > 0):
            detail = f": {', '.join(str(x) for x in speculative)}" if isinstance(speculative, list) else ""
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="SPECULATIVE_ABSTRACTION",
                    location=loc,
                    message=f"Green phase introduced speculative abstractions{detail}.",
                    suggestion="Keep Green minimal; defer generalization until repeated tests demand it.",
                )
            )

        refactor = cycle.get("refactor_phase")
        if isinstance(refactor, dict):
            performed = refactor.get("performed")
            ref_status = str(refactor.get("status", "")).strip().lower()
            if refactor.get("changed_assertions") is True:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="ASSERTIONS_MODIFIED_IN_REFACTOR",
                        location=loc,
                        message="Behavioral assertions were modified or weakened during refactor.",
                        suggestion="Restore original assertions and perform structural cleanup without altering behavior.",
                    )
                )
            if performed is True or (performed is None and ref_status not in {"", "skipped", "none"}):
                if not phase_is_passing(refactor):
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="MISSING_POST_REFACTOR_GREEN",
                            location=loc,
                            message="Refactor was performed without verified passing green re-run evidence.",
                            suggestion="Re-run the test suite after refactoring and record exit_code=0 / status='passed'.",
                        )
                    )
            elif performed is False or ref_status in {"skipped", "none"}:
                findings.append(
                    Finding(
                        severity="MINOR",
                        code="REFACTOR_SKIPPED",
                        location=loc,
                        message="Refactor phase was skipped; confirm implementation has no duplication or clarity debt.",
                        suggestion="Leave clean code as-is or record a small post-green cleanup cycle.",
                    )
                )
        else:
            findings.append(
                Finding(
                    severity="MINOR",
                    code="REFACTOR_SKIPPED",
                    location=loc,
                    message="No refactor_phase record present for this cycle.",
                    suggestion="Record refactor status (performed or explicitly skipped if already minimal).",
                )
            )

    return len(cycles)


def extract_markdown_sections(text: str) -> List[Tuple[str, str]]:
    """Split Markdown by headings or phase label lines into (phase, body) tuples."""
    phase_re = re.compile(r"(?im)^(?:#{1,4}\s*|\*\*)?(red|green|refactor)(?:\s+phase)?\b[:\s*—-]*.*$")
    matches = list(phase_re.finditer(text))
    if not matches:
        return []
    sections: List[Tuple[str, str]] = []
    for i, match in enumerate(matches):
        phase = match.group(1).lower()
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections.append((phase, text[start:end]))
    return sections


def audit_markdown_transcript(text: str, source_label: str, findings: List[Finding]) -> int:
    sections = extract_markdown_sections(text)
    if not sections:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_RED_EVIDENCE",
                location=source_label,
                message="Markdown transcript contains no recognizable RED/GREEN/REFACTOR phase sections.",
                suggestion="Document explicit Red, Green, and Refactor sections with actual test runner outcomes.",
            )
        )
        return 0

    phases_seen = [name for name, _ in sections]
    red_sections = [body for name, body in sections if name == "red"]
    green_sections = [body for name, body in sections if name == "green"]
    refactor_sections = [body for name, body in sections if name == "refactor"]

    if "red" not in phases_seen:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_RED_EVIDENCE",
                location=source_label,
                message="Transcript is missing a RED phase section.",
                suggestion="Verify and record a failing behavioral test before writing implementation code.",
            )
        )
    elif "green" in phases_seen and phases_seen.index("green") < phases_seen.index("red"):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="PHASE_ORDER_VIOLATION",
                location=source_label,
                message="Transcript records GREEN phase before RED phase.",
                suggestion="Run a failing Red test prior to writing Green implementation code.",
            )
        )

    for body in red_sections:
        if SKIPPED_WORD_RE.search(body) and not FAIL_SIGNAL_RE.search(body):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_RED_EVIDENCE",
                    location=f"{source_label}#red",
                    message="RED section indicates phase was skipped or omitted.",
                    suggestion="Execute the new test before coding and capture its failure output.",
                )
            )
        elif not FAIL_SIGNAL_RE.search(body):
            if PASS_SIGNAL_RE.search(body):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="RED_NOT_FAILING",
                        location=f"{source_label}#red",
                        message="RED section indicates test passed instead of failing first.",
                        suggestion="Ensure the test fails against current behavior before implementing Green.",
                    )
                )
            else:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="MISSING_RED_EVIDENCE",
                        location=f"{source_label}#red",
                        message="RED section lacks explicit failing test evidence.",
                        suggestion="Include actual failing assertion output or non-zero exit code.",
                    )
                )
        if NON_BEHAVIORAL_ERROR_RE.search(body):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="RED_NON_BEHAVIORAL_FAILURE",
                    location=f"{source_label}#red",
                    message="RED output mentions SyntaxError/IndentationError rather than a behavioral assertion.",
                    suggestion="Fix syntax issues and verify failure stems from expected behavior.",
                )
            )

    if not green_sections:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_GREEN_EVIDENCE",
                location=source_label,
                message="Transcript is missing a GREEN phase section.",
                suggestion="Record minimal implementation and passing test output.",
            )
        )
    else:
        if not any(PASS_SIGNAL_RE.search(body) for body in green_sections):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_GREEN_EVIDENCE",
                    location=f"{source_label}#green",
                    message="GREEN section lacks explicit passing test evidence.",
                    suggestion="Record passing output (exit code 0 / PASSED) after minimal implementation.",
                )
            )

    if not refactor_sections:
        findings.append(
            Finding(
                severity="MINOR",
                code="REFACTOR_SKIPPED",
                location=source_label,
                message="No REFACTOR section found in transcript.",
                suggestion="Note whether cleanup was performed or skipped because code was already minimal.",
            )
        )
    else:
        for body in refactor_sections:
            if ASSERTION_MUTATION_RE.search(body):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="ASSERTIONS_MODIFIED_IN_REFACTOR",
                        location=f"{source_label}#refactor",
                        message="Transcript reports assertions were weakened, removed, or disabled during REFACTOR.",
                        suggestion="Preserve existing behavioral assertions during structural refactoring.",
                    )
                )
            skipped_refactor = bool(SKIPPED_WORD_RE.search(body)) and not bool(PASS_SIGNAL_RE.search(body))
            if not skipped_refactor and not PASS_SIGNAL_RE.search(body):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="MISSING_POST_REFACTOR_GREEN",
                        location=f"{source_label}#refactor",
                        message="REFACTOR section lacks post-cleanup passing Green re-run evidence.",
                        suggestion="Re-run the test command after refactoring and record passing output.",
                    )
                )

    for pat in TRIVIAL_TEXT_PATTERNS:
        if pat.search(text):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="TRIVIAL_ASSERTION",
                    location=source_label,
                    message="Transcript contains a tautological assertion.",
                    suggestion="Use meaningful behavioral assertions.",
                )
            )
            break

    if SPECULATIVE_RE.search(text):
        findings.append(
            Finding(
                severity="MODERATE",
                code="SPECULATIVE_ABSTRACTION",
                location=source_label,
                message="Transcript mentions speculative or premature abstraction during Green.",
                suggestion="Keep Green implementation minimal.",
            )
        )

    return max(1, len(red_sections))


def audit_directory(
    target_dir: Path,
    extra_ignores: Set[str],
    findings: List[Finding],
    has_log: bool,
) -> Dict[str, int]:
    ignored = set(DEFAULT_IGNORED_DIRS) | extra_ignores
    source_files: List[Path] = []
    test_files: List[Path] = []
    test_stems: Set[str] = set()
    test_funcs_total = 0
    assertions_total = 0

    for root_str, dirnames, filenames in os.walk(target_dir, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored)
        current = Path(root_str)
        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.is_symlink():
                continue
            rel = fpath.relative_to(target_dir)
            if rel.suffix not in SOURCE_EXTENSIONS:
                continue
            if is_test_file(rel):
                test_files.append(rel)
                test_stems.add(normalized_module_stem(rel))
                if rel.suffix == ".py":
                    tf, ac = audit_python_test_file(fpath, rel.as_posix(), findings)
                    test_funcs_total += tf
                    assertions_total += ac
                else:
                    audit_non_python_test_file(fpath, rel.as_posix(), findings)
            elif fname not in IGNORED_SOURCE_NAMES:
                if rel.suffix == ".rs":
                    try:
                        rs_text = fpath.read_text(encoding="utf-8", errors="replace")
                        if "#[cfg(test)]" in rs_text:
                            test_stems.add(normalized_module_stem(rel))
                    except OSError:
                        pass
                source_files.append(rel)

    for srel in source_files:
        stem = normalized_module_stem(srel)
        if stem not in test_stems:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_TEST_PAIR",
                    location=srel.as_posix(),
                    message=f"Implementation module '{srel.as_posix()}' has no corresponding test file.",
                    suggestion=f"Add a paired test module (e.g., test_{stem}.py or {stem}.test.ts) covering observable behavior.",
                )
            )

    if not has_log:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_TDD_TRANSCRIPT",
                location=target_dir.as_posix(),
                message="No --log JSON/Markdown transcript supplied; Red-first order and post-refactor re-run cannot be proven from files alone.",
                suggestion="Pass --log <path> with recorded Red, Green, and Refactor execution outputs.",
            )
        )

    return {
        "source_files": len(source_files),
        "test_files": len(test_files),
        "test_functions": test_funcs_total,
        "assertions": assertions_total,
    }


def load_and_audit_log(log_path: Path, findings: List[Finding]) -> Tuple[int, str | None]:
    try:
        raw = log_path.read_text(encoding="utf-8")
    except OSError as exc:
        return 0, f"failed to read log file {log_path}: {exc}"

    if log_path.suffix.lower() == ".json":
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            return 0, f"invalid JSON in {log_path}: {exc}"
        return audit_json_log(data, log_path.name, findings), None
    return audit_markdown_transcript(raw, log_path.name, findings), None


def build_report(
    target: Path,
    mode: str,
    dry_run: bool,
    findings: List[Finding],
    cycles_audited: int,
    dir_stats: Dict[str, int],
) -> Dict[str, object]:
    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.location))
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
        "mode": mode,
        "dry_run": dry_run,
        "target": target.as_posix(),
        "summary": {
            "cycles_audited": cycles_audited,
            "source_files": dir_stats.get("source_files", 0),
            "test_files": dir_stats.get("test_files", 0),
            "test_functions": dir_stats.get("test_functions", 0),
            "assertions": dir_stats.get("assertions", 0),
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
        f"TDD Discipline Audit: {report['target']} (mode={report['mode']})",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Cycles: {summary['cycles_audited']} | "
            f"Source: {summary['source_files']} | Tests: {summary['test_files']}"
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
                f"{item['severity']} | {item['code']} | {item['location']} | {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target}\n")
        return 2

    findings: List[Finding] = []
    cycles_audited = 0
    dir_stats: Dict[str, int] = {}

    if target.is_dir():
        mode = "directory"
        has_log = bool(args.log)
        if has_log:
            log_path = Path(args.log).resolve()
            if not log_path.is_file():
                sys.stderr.write(f"error: --log file does not exist: {args.log}\n")
                return 2
            cycles_audited, err = load_and_audit_log(log_path, findings)
            if err:
                sys.stderr.write(f"error: {err}\n")
                return 2
            mode = "directory+log"
        extra_ignores = {part.strip() for part in args.ignore.split(",") if part.strip()}
        dir_stats = audit_directory(target, extra_ignores, findings, has_log=has_log)
    elif target.is_file():
        if target.suffix.lower() == ".json":
            mode = "json-log"
        else:
            mode = "markdown-transcript"
        cycles_audited, err = load_and_audit_log(target, findings)
        if err:
            sys.stderr.write(f"error: {err}\n")
            return 2
    else:
        sys.stderr.write(f"error: unsupported target path: {args.target}\n")
        return 2

    report = build_report(
        target=target,
        mode=mode,
        dry_run=args.dry_run,
        findings=findings,
        cycles_audited=cycles_audited,
        dir_stats=dir_stats,
    )
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
