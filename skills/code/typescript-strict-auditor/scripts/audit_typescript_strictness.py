#!/usr/bin/env python3
"""Deterministic, offline, read-only TypeScript strictness auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Checks:
  - tsconfig*.json missing strict: true (CRITICAL) or strict: false (CRITICAL)
  - tsconfig*.json missing/disabled noUncheckedIndexedAccess (MINOR)
  - tsconfig*.json parse error (MODERATE)
  - @ts-nocheck suppressions (CRITICAL)
  - @ts-ignore without explanation (MODERATE) / with explanation (MINOR)
  - Unsafe casts: `as unknown as` (CRITICAL), `as any` (CRITICAL)
  - Explicit `: any` annotations (MODERATE)
  - Excessive non-null `!` assertions per file vs --max-non-null (MODERATE)
  - Empty catch {} blocks (MODERATE)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing/non-directory target
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".next",
    "dist",
    "build",
    "out",
    "coverage",
    ".venv",
    "venv",
}

TS_EXTENSIONS: Set[str] = {".ts", ".tsx"}
SEVERITY_RANK: Dict[str, int] = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

TS_NOCHECK_RE = re.compile(r"@ts-nocheck\b")
TS_IGNORE_RE = re.compile(r"@ts-ignore\b([^\n*]*)")
DOUBLE_CAST_RE = re.compile(r"\bas\s+unknown\s+as\b")
AS_ANY_RE = re.compile(r"\bas\s+any\b")
COLON_ANY_RE = re.compile(r":\s*any\b")
NON_NULL_RE = re.compile(r"[\w\)\]]!(?=\.|\[|\()")
EMPTY_CATCH_RE = re.compile(r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}")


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
        description="Read-only TypeScript strictness auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_dir",
        nargs="?",
        default=".",
        help="Target repository or directory to audit (default: current directory).",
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
    parser.add_argument(
        "--max-non-null",
        type=int,
        default=2,
        help="Maximum non-null assertions (!., ![, !() allowed per file before flagging (default: 2).",
    )
    return parser.parse_args(argv)


def line_number_at(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def strip_jsonc(raw: str) -> str:
    """Strip // and /* */ comments and trailing commas from JSONC while keeping strings intact."""
    out: List[str] = []
    i = 0
    n = len(raw)
    in_str = False
    while i < n:
        ch = raw[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                i += 1
                out.append(raw[i])
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and raw[i + 1] == "/":
            i += 2
            while i < n and raw[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and raw[i + 1] == "*":
            i += 2
            while i + 1 < n and not (raw[i] == "*" and raw[i + 1] == "/"):
                if raw[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    cleaned = "".join(out)
    # Remove trailing commas before } or ] outside strings
    result: List[str] = []
    i = 0
    n = len(cleaned)
    in_str = False
    while i < n:
        ch = cleaned[i]
        if in_str:
            result.append(ch)
            if ch == "\\" and i + 1 < n:
                i += 1
                result.append(cleaned[i])
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            result.append(ch)
            i += 1
            continue
        if ch == ",":
            j = i + 1
            while j < n and cleaned[j] in " \t\r\n":
                j += 1
            if j < n and cleaned[j] in "}]":
                i += 1
                continue
        result.append(ch)
        i += 1
    return "".join(result)


def mask_comments_and_strings(text: str) -> str:
    """Replace comments and quoted/template string interiors with spaces, preserving newlines and offsets."""
    chars = list(text)
    n = len(chars)
    i = 0
    while i < n:
        ch = chars[i]
        # Line comment
        if ch == "/" and i + 1 < n and chars[i + 1] == "/":
            chars[i] = " "
            chars[i + 1] = " "
            i += 2
            while i < n and chars[i] != "\n":
                chars[i] = " "
                i += 1
            continue
        # Block comment
        if ch == "/" and i + 1 < n and chars[i + 1] == "*":
            chars[i] = " "
            chars[i + 1] = " "
            i += 2
            while i + 1 < n and not (chars[i] == "*" and chars[i + 1] == "/"):
                if chars[i] != "\n":
                    chars[i] = " "
                i += 1
            if i + 1 < n:
                chars[i] = " "
                chars[i + 1] = " "
                i += 2
            continue
        # String or template literal
        if ch in ("'", '"', "`"):
            quote = ch
            chars[i] = " "
            i += 1
            while i < n:
                c = chars[i]
                if c == "\\" and i + 1 < n:
                    if chars[i] != "\n":
                        chars[i] = " "
                    if chars[i + 1] != "\n":
                        chars[i + 1] = " "
                    i += 2
                    continue
                if c == quote:
                    chars[i] = " "
                    i += 1
                    break
                if c != "\n":
                    chars[i] = " "
                i += 1
            continue
        i += 1
    return "".join(chars)


def is_tsconfig_file(filename: str) -> bool:
    low = filename.lower()
    return low == "tsconfig.json" or (low.startswith("tsconfig.") and low.endswith(".json"))


def has_meaningful_explanation(tail: str) -> bool:
    cleaned = re.sub(r"^[\s:\-\u2013\u2014]+", "", tail).strip()
    words = re.findall(r"[A-Za-z0-9_]{2,}", cleaned)
    return len(words) >= 3


def audit_tsconfig(path: Path, rel_path: str) -> List[Finding]:
    findings: List[Finding] = []
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return findings

    try:
        data = json.loads(strip_jsonc(raw))
    except json.JSONDecodeError as exc:
        findings.append(
            Finding(
                severity="MODERATE",
                code="TSCONFIG_PARSE_ERROR",
                path=rel_path,
                line=exc.lineno,
                message=f"Could not parse tsconfig JSON/JSONC: {exc.msg}.",
                suggestion="Fix JSON syntax so compiler strictness options can be verified deterministically.",
            )
        )
        return findings

    if not isinstance(data, dict):
        return findings

    has_extends = bool(data.get("extends"))
    compiler_options = data.get("compilerOptions")
    if not isinstance(compiler_options, dict):
        compiler_options = {}

    if "strict" in compiler_options:
        if compiler_options["strict"] is False:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="TSCONFIG_STRICT_DISABLED",
                    path=rel_path,
                    line=1,
                    message='compilerOptions.strict is explicitly set to false.',
                    suggestion='Set "strict": true in compilerOptions to restore full strict type checking.',
                )
            )
    elif not has_extends:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="TSCONFIG_STRICT_MISSING",
                path=rel_path,
                line=1,
                message='compilerOptions.strict is missing (defaults to false) in a standalone tsconfig.',
                suggestion='Add "strict": true under compilerOptions.',
            )
        )

    if "noUncheckedIndexedAccess" in compiler_options:
        if compiler_options["noUncheckedIndexedAccess"] is False:
            findings.append(
                Finding(
                    severity="MINOR",
                    code="TSCONFIG_NO_UNCHECKED_INDEXED_ACCESS",
                    path=rel_path,
                    line=1,
                    message='compilerOptions.noUncheckedIndexedAccess is explicitly false.',
                    suggestion='Enable "noUncheckedIndexedAccess": true to guard array and record indexing.',
                )
            )
    elif not has_extends:
        findings.append(
            Finding(
                severity="MINOR",
                code="TSCONFIG_NO_UNCHECKED_INDEXED_ACCESS",
                path=rel_path,
                line=1,
                message='compilerOptions.noUncheckedIndexedAccess is not enabled.',
                suggestion='Consider enabling "noUncheckedIndexedAccess": true for safer indexed lookups.',
            )
        )

    return findings


def audit_ts_source(path: Path, rel_path: str, max_non_null: int) -> List[Finding]:
    findings: List[Finding] = []
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return findings

    # 1. Comment-based suppressions (@ts-nocheck, @ts-ignore)
    for line_idx, line in enumerate(raw.splitlines(), start=1):
        if TS_NOCHECK_RE.search(line):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="TS_NOCHECK",
                    path=rel_path,
                    line=line_idx,
                    message="File disables TypeScript checking with @ts-nocheck.",
                    suggestion="Remove @ts-nocheck and resolve errors or isolate specific lines with @ts-expect-error.",
                )
            )
        for match in TS_IGNORE_RE.finditer(line):
            tail = match.group(1) or ""
            if has_meaningful_explanation(tail):
                findings.append(
                    Finding(
                        severity="MINOR",
                        code="TS_IGNORE_PREFER_EXPECT_ERROR",
                        path=rel_path,
                        line=line_idx,
                        message="@ts-ignore used with explanation; stale suppressions will stay silent.",
                        suggestion="Replace @ts-ignore with @ts-expect-error while keeping the reason comment.",
                    )
                )
            else:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="TS_IGNORE_UNEXPLAINED",
                        path=rel_path,
                        line=line_idx,
                        message="@ts-ignore suppresses compiler errors without an explanation.",
                        suggestion="Fix the type error or switch to @ts-expect-error with a clear reason (>= 3 words).",
                    )
                )

    # 2. Code-level checks on comment/string-masked text
    masked = mask_comments_and_strings(raw)

    double_cast_spans: List[Tuple[int, int]] = []
    for match in DOUBLE_CAST_RE.finditer(masked):
        double_cast_spans.append(match.span())
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNSAFE_DOUBLE_CAST",
                path=rel_path,
                line=line_number_at(masked, match.start()),
                message="Unsafe double cast `as unknown as` bypasses structural type checking.",
                suggestion="Validate or narrow the value at runtime with a type guard or schema parser instead.",
            )
        )

    for match in AS_ANY_RE.finditer(masked):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="AS_ANY_CAST",
                path=rel_path,
                line=line_number_at(masked, match.start()),
                message="Unsafe cast `as any` disables type checking on this expression.",
                suggestion="Replace `as any` with `unknown` narrowing, proper generics, or an explicit interface.",
            )
        )

    for match in COLON_ANY_RE.finditer(masked):
        findings.append(
            Finding(
                severity="MODERATE",
                code="EXPLICIT_ANY",
                path=rel_path,
                line=line_number_at(masked, match.start()),
                message="Explicit `: any` type annotation weakens type safety.",
                suggestion="Use `unknown` with runtime narrowing or define a concrete type/generic parameter.",
            )
        )

    non_null_lines: List[int] = []
    for match in NON_NULL_RE.finditer(masked):
        non_null_lines.append(line_number_at(masked, match.start()))
    if len(non_null_lines) > max_non_null:
        sample = ", ".join(str(ln) for ln in non_null_lines[:6])
        findings.append(
            Finding(
                severity="MODERATE",
                code="NON_NULL_ASSERTION_ABUSE",
                path=rel_path,
                line=non_null_lines[0],
                message=(
                    f"File has {len(non_null_lines)} non-null assertions (exceeds max_non_null={max_non_null}; "
                    f"lines: {sample})."
                ),
                suggestion="Replace repeated `!` assertions with optional chaining, null checks, or early returns.",
            )
        )

    for match in EMPTY_CATCH_RE.finditer(masked):
        findings.append(
            Finding(
                severity="MODERATE",
                code="EMPTY_CATCH_BLOCK",
                path=rel_path,
                line=line_number_at(masked, match.start()),
                message="Empty catch {} block silently swallows runtime errors.",
                suggestion="Handle the specific failure mode, return a typed error, or rethrow unexpected exceptions.",
            )
        )

    return findings


def audit_directory(
    target_dir: Path,
    extra_ignores: Set[str],
    max_non_null: int,
    dry_run: bool,
) -> Dict[str, object]:
    ignored_dirs = set(DEFAULT_IGNORED_DIRS) | extra_ignores
    findings: List[Finding] = []
    config_files_scanned = 0
    source_files_scanned = 0

    for root_str, dirnames, filenames in os.walk(target_dir, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored_dirs)
        current = Path(root_str)
        rel_dir = current.relative_to(target_dir)
        is_root = rel_dir == Path(".")

        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.is_symlink():
                continue
            rel_path = (rel_dir / fname).as_posix() if not is_root else fname

            if is_tsconfig_file(fname):
                config_files_scanned += 1
                findings.extend(audit_tsconfig(fpath, rel_path))
            elif fpath.suffix.lower() in TS_EXTENSIONS:
                source_files_scanned += 1
                findings.extend(audit_ts_source(fpath, rel_path, max_non_null=max_non_null))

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
        "target": target_dir.as_posix(),
        "max_non_null": max_non_null,
        "ignored_dirs": sorted(ignored_dirs),
        "summary": {
            "configs_scanned": config_files_scanned,
            "source_files_scanned": source_files_scanned,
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
        f"TypeScript Strictness Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Configs: {summary['configs_scanned']} | Source files: {summary['source_files_scanned']}"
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
    if args.max_non_null < 0:
        sys.stderr.write("error: --max-non-null must be >= 0\n")
        return 2

    target_dir = Path(args.target_dir).resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        sys.stderr.write(f"error: target directory does not exist or is not a directory: {args.target_dir}\n")
        return 2

    extra_ignores = {part.strip() for part in args.ignore.split(",") if part.strip()}
    report = audit_directory(
        target_dir=target_dir,
        extra_ignores=extra_ignores,
        max_non_null=args.max_non_null,
        dry_run=args.dry_run,
    )

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
