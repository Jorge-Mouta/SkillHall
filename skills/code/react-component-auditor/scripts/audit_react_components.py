#!/usr/bin/env python3
"""Deterministic, offline, read-only React component auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Checks (.jsx, .tsx):
  - dangerouslySetInnerHTML usage (CRITICAL)
  - useEffect calling setState unconditionally with missing or non-empty deps (CRITICAL)
  - useEffect missing dependency array (MODERATE)
  - key={index} / key={i} / key={idx} or .map second param used as key (MODERATE)
  - "use client" directive in files with zero hooks, handlers, context, or browser APIs (MODERATE)
  - window. / document. accessed directly during render outside effects/handlers/guards (MODERATE)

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

REACT_EXTENSIONS: Set[str] = {".jsx", ".tsx"}
SEVERITY_RANK: Dict[str, int] = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

USE_CLIENT_RE = re.compile(r'^\s*(?:"use client"|\x27use client\x27)\s*;?', re.MULTILINE)
DANGEROUS_HTML_RE = re.compile(r"\bdangerouslySetInnerHTML\b")
HOOK_CALL_RE = re.compile(r"\b(?:React\.)?use[A-Z][A-Za-z0-9_]*\s*\(")
EVENT_HANDLER_ATTR_RE = re.compile(r"\bon[A-Z][A-Za-z0-9_]*\s*=")
CLIENT_API_RE = re.compile(
    r"\b(?:createContext|addEventListener|localStorage|sessionStorage|window\.|document\.|navigator\.|"
    r"extends\s+(?:React\.)?(?:Pure)?Component)\b"
)
USE_EFFECT_RE = re.compile(r"\b(?:React\.)?useEffect\s*\(")
SET_STATE_RE = re.compile(r"\bset[A-Z][A-Za-z0-9_]*\s*\(")
MAP_CALL_RE = re.compile(r"\.map\s*\(")
GLOBAL_ACCESS_RE = re.compile(r"\b(window|document)\.")
TYPEOF_GUARD_RE = re.compile(r"\btypeof\s+(window|document)\s*[!=]==?")
HANDLER_DEF_RE = re.compile(
    r"(?:\bfunction\s+(?:handle|on)[A-Z]\w*\s*\(|\b(?:const|let|var)\s+(?:handle|on)[A-Z]\w*\s*(?::[^=]+)?=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>)"
)
EFFECT_OR_CALLBACK_RE = re.compile(r"\b(?:React\.)?(?:useEffect|useLayoutEffect|useCallback)\s*\(")
INLINE_EVENT_PROP_RE = re.compile(r"\bon[A-Z][A-Za-z0-9_]*\s*=\s*\{")

CONTROL_KEYWORDS = {"if", "else", "switch", "for", "while", "catch", "try"}
COMMON_INDEX_NAMES = {"index", "i", "idx"}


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
        description="Read-only React component auditor (Python 3.10+ stdlib)."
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
    return parser.parse_args(argv)


def line_number_at(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def mask_comments_and_strings(text: str) -> str:
    """Replace comments and quoted/template string interiors with spaces, preserving newlines and offsets."""
    chars = list(text)
    n = len(chars)
    i = 0
    while i < n:
        ch = chars[i]
        if ch == "/" and i + 1 < n and chars[i + 1] == "/":
            chars[i] = " "
            chars[i + 1] = " "
            i += 2
            while i < n and chars[i] != "\n":
                chars[i] = " "
                i += 1
            continue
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


def find_matching_delim(text: str, open_idx: int, open_ch: str, close_ch: str) -> int:
    depth = 0
    for idx in range(open_idx, len(text)):
        ch = text[idx]
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return idx
    return -1


def split_top_level_args(arg_text: str) -> List[str]:
    parts: List[str] = []
    start = 0
    paren = 0
    brace = 0
    bracket = 0
    for i, ch in enumerate(arg_text):
        if ch == "(":
            paren += 1
        elif ch == ")":
            paren -= 1
        elif ch == "{":
            brace += 1
        elif ch == "}":
            brace -= 1
        elif ch == "[":
            bracket += 1
        elif ch == "]":
            bracket -= 1
        elif ch == "," and paren == 0 and brace == 0 and bracket == 0:
            parts.append(arg_text[start:i])
            start = i + 1
    tail = arg_text[start:]
    if tail.strip():
        parts.append(tail)
    return parts


def has_use_client_directive(raw: str) -> bool:
    """Check if the file begins with a 'use client' directive (ignoring leading comments/whitespace)."""
    stripped = raw
    pos = 0
    n = len(stripped)
    while pos < n:
        while pos < n and stripped[pos] in " \t\r\n":
            pos += 1
        if stripped.startswith("//", pos):
            nl = stripped.find("\n", pos)
            pos = n if nl == -1 else nl + 1
            continue
        if stripped.startswith("/*", pos):
            end = stripped.find("*/", pos + 2)
            pos = n if end == -1 else end + 2
            continue
        break
    prefix = stripped[pos : pos + 20]
    return bool(USE_CLIENT_RE.match(prefix))


def extract_callback_body(callback_src: str) -> str:
    """Return the body of an arrow or function callback."""
    # Prefer the body after the first top-level '=>' or 'function(...) {'
    stripped = callback_src.strip()
    paren_depth = 0
    brace_depth = 0
    bracket_depth = 0
    for i in range(len(stripped) - 1):
        ch = stripped[i]
        if ch == "(":
            paren_depth += 1
        elif ch == ")":
            paren_depth -= 1
        elif ch == "{":
            if paren_depth == 0 and bracket_depth == 0 and brace_depth == 0 and stripped.startswith("function"):
                end = find_matching_delim(stripped, i, "{", "}")
                return stripped[i + 1 : end] if end != -1 else stripped[i + 1 :]
            brace_depth += 1
        elif ch == "}":
            brace_depth -= 1
        elif ch == "[":
            bracket_depth += 1
        elif ch == "]":
            bracket_depth -= 1
        elif ch == "=" and stripped[i + 1] == ">" and paren_depth == 0 and brace_depth == 0 and bracket_depth == 0:
            rest = stripped[i + 2 :].lstrip()
            if rest.startswith("{"):
                end = find_matching_delim(rest, 0, "{", "}")
                return rest[1:end] if end != -1 else rest[1:]
            return rest
    return stripped


def has_unconditional_top_level_set_state(body: str) -> Optional[str]:
    """Detect setX(...) called at top level of a useEffect body (not inside if/return/nested callback)."""
    # Strip nested brace blocks belonging to if/else/switch/for/while/try/catch or nested functions/arrows
    n = len(body)
    brace_depth = 0
    paren_depth = 0
    i = 0
    top_level_chars: List[str] = []
    # Track statement starts; when encountering '=>' or 'function' or control keyword, skip nested {...}
    while i < n:
        ch = body[i]
        if ch == "{":
            # Check whether this block belongs to a control guard, callback, or nested function
            prev = body[max(0, i - 60) : i]
            if (
                re.search(r"(?:\b(?:if|else|switch|for|while|catch|try)\b|\b(?:then|catch|finally)\s*\(|=>\s*$|\bfunction\b)", prev)
                or paren_depth > 0
            ):
                end = find_matching_delim(body, i, "{", "}")
                if end != -1:
                    top_level_chars.append(" ")
                    i = end + 1
                    continue
            brace_depth += 1
            top_level_chars.append(" ")
            i += 1
            continue
        if ch == "}":
            brace_depth = max(0, brace_depth - 1)
            top_level_chars.append(" ")
            i += 1
            continue
        if ch == "(":
            paren_depth += 1
        elif ch == ")":
            paren_depth = max(0, paren_depth - 1)
        if brace_depth == 0:
            top_level_chars.append(ch)
        else:
            top_level_chars.append(" ")
        i += 1

    flat = "".join(top_level_chars)
    for stmt in re.split(r"[;\n]+", flat):
        s = stmt.strip()
        if not s:
            continue
        # Ignore cleanup return statements or guarded ternaries/logical-AND statements
        if s.startswith("return ") or s.startswith("if ") or s.startswith("if("):
            continue
        if "&&" in s or "||" in s or "?" in s:
            continue
        if "=>" in s:
            continue
        if ".then(" in s or ".catch(" in s or "addEventListener(" in s or "setTimeout(" in s or "setInterval(" in s:
            continue
        m = SET_STATE_RE.search(s)
        if m:
            return m.group(0).rstrip("(").strip()
    return None


def mask_span(chars: List[str], start: int, end: int) -> None:
    for idx in range(max(0, start), min(len(chars), end)):
        if chars[idx] != "\n":
            chars[idx] = " "


def build_render_only_view(masked: str) -> str:
    """Mask out hooks/effect callbacks, event handlers, and typeof-guarded blocks for SSR global checks."""
    chars = list(masked)

    # 1. Mask useEffect / useLayoutEffect / useCallback argument lists
    for m in EFFECT_OR_CALLBACK_RE.finditer(masked):
        open_paren = m.end() - 1
        close_paren = find_matching_delim(masked, open_paren, "(", ")")
        if close_paren != -1:
            mask_span(chars, m.start(), close_paren + 1)

    # 2. Mask inline JSX event props: onClick={...}
    for m in INLINE_EVENT_PROP_RE.finditer(masked):
        open_brace = m.end() - 1
        close_brace = find_matching_delim(masked, open_brace, "{", "}")
        if close_brace != -1:
            mask_span(chars, open_brace, close_brace + 1)

    # 3. Mask named handler functions: function handleClick() { ... } or const handleClick = () => { ... }
    for m in HANDLER_DEF_RE.finditer(masked):
        brace_idx = masked.find("{", m.end())
        semi_idx = masked.find(";", m.end())
        nl_idx = masked.find("\n", m.end())
        if brace_idx != -1 and (semi_idx == -1 or brace_idx < semi_idx):
            # Ensure brace is reasonably close (not jumping to another function)
            between = masked[m.end() : brace_idx]
            if "\n\n" not in between:
                close_brace = find_matching_delim(masked, brace_idx, "{", "}")
                if close_brace != -1:
                    mask_span(chars, m.start(), close_brace + 1)
                    continue
        if nl_idx != -1:
            mask_span(chars, m.start(), nl_idx)

    # 4. Mask `if (typeof window !== ...)` guarded blocks
    for m in re.finditer(r"\bif\s*\([^)]*\btypeof\s+(?:window|document)\b[^)]*\)\s*\{", masked):
        open_brace = m.end() - 1
        close_brace = find_matching_delim(masked, open_brace, "{", "}")
        if close_brace != -1:
            mask_span(chars, m.start(), close_brace + 1)

    return "".join(chars)


def extract_map_index_param(map_arg: str) -> Optional[str]:
    stripped = map_arg.strip()
    m_arrow = re.match(r"^(?:async\s+)?\(([^)]*)\)\s*=>", stripped)
    m_func = re.match(r"^(?:async\s+)?function\s*[A-Za-z0-9_$]*\s*\(([^)]*)\)", stripped)
    match = m_arrow or m_func
    if not match:
        return None
    params = [p.strip() for p in match.group(1).split(",") if p.strip()]
    if len(params) < 2:
        return None
    second = re.sub(r"[:=].*$", "", params[1]).strip()
    if re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*$", second):
        return second
    return None


def audit_react_file(path: Path, rel_path: str) -> List[Finding]:
    findings: List[Finding] = []
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return findings

    masked = mask_comments_and_strings(raw)

    # 1. dangerouslySetInnerHTML (CRITICAL)
    for m in DANGEROUS_HTML_RE.finditer(masked):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="DANGEROUSLY_SET_INNER_HTML",
                path=rel_path,
                line=line_number_at(masked, m.start()),
                message="dangerouslySetInnerHTML creates an XSS sink if input is not strictly sanitized.",
                suggestion="Replace with declarative JSX or verify allowlist sanitization at the render boundary.",
            )
        )

    # 2. "use client" overuse (MODERATE)
    if has_use_client_directive(raw):
        has_hooks = bool(HOOK_CALL_RE.search(masked))
        has_handlers = bool(EVENT_HANDLER_ATTR_RE.search(masked))
        has_client_api = bool(CLIENT_API_RE.search(masked))
        if not (has_hooks or has_handlers or has_client_api):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="UNNECESSARY_USE_CLIENT",
                    path=rel_path,
                    line=1,
                    message='"use client" directive found in a file with zero hooks, event handlers, context, or browser APIs.',
                    suggestion='Remove "use client" so this component remains a Server Component and shrinks the client bundle.',
                )
            )

    # 3. useEffect checks (CRITICAL / MODERATE)
    for m in USE_EFFECT_RE.finditer(masked):
        open_paren = m.end() - 1
        close_paren = find_matching_delim(masked, open_paren, "(", ")")
        if close_paren == -1:
            continue
        arg_text = masked[open_paren + 1 : close_paren]
        args = split_top_level_args(arg_text)
        line_no = line_number_at(masked, m.start())
        if not args:
            continue

        cb_body = extract_callback_body(args[0])
        setter = has_unconditional_top_level_set_state(cb_body)

        if len(args) == 1:
            if setter:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="USE_EFFECT_UNCONDITIONAL_SET_STATE",
                        path=rel_path,
                        line=line_no,
                        message=(
                            f"useEffect calls `{setter}(...)` unconditionally with no dependency array, "
                            "causing an infinite render loop."
                        ),
                        suggestion="Derive the value during render or guard the update with explicit dependencies and a condition.",
                    )
                )
            else:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="USE_EFFECT_MISSING_DEPS",
                        path=rel_path,
                        line=line_no,
                        message="useEffect is missing a dependency array and will re-run on every render.",
                        suggestion="Add an explicit dependency array (and cleanup function if subscribing or fetching).",
                    )
                )
        else:
            deps = args[1].strip()
            is_empty_deps = deps in ("[]", "[ ]") or re.match(r"^\[\s*\]$", deps) is not None
            if setter and not is_empty_deps:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="USE_EFFECT_UNCONDITIONAL_SET_STATE",
                        path=rel_path,
                        line=line_no,
                        message=(
                            f"useEffect calls `{setter}(...)` unconditionally with non-empty dependencies `{deps}`, "
                            "risking render loops or redundant derived-state renders."
                        ),
                        suggestion="Compute derived values during render or guard state updates behind an explicit condition.",
                    )
                )

    # 4. key={index} / key={i} inside .map(...) (MODERATE)
    seen_key_lines: Set[int] = set()
    for m in MAP_CALL_RE.finditer(masked):
        open_paren = m.end() - 1
        close_paren = find_matching_delim(masked, open_paren, "(", ")")
        if close_paren == -1:
            continue
        map_arg = masked[open_paren + 1 : close_paren]
        index_param = extract_map_index_param(map_arg)
        key_names = set(COMMON_INDEX_NAMES)
        if index_param:
            key_names.add(index_param)
        key_pattern = re.compile(
            r"\bkey\s*=\s*\{\s*(" + "|".join(re.escape(k) for k in sorted(key_names)) + r")\s*\}"
        )
        for km in key_pattern.finditer(map_arg):
            line_no = line_number_at(masked, open_paren + 1 + km.start())
            if line_no in seen_key_lines:
                continue
            seen_key_lines.add(line_no)
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="INDEX_AS_KEY",
                    path=rel_path,
                    line=line_no,
                    message=f"Array index `{km.group(1)}` used as React `key` inside `.map(...)`.",
                    suggestion="Use a stable, unique item identifier (such as `item.id`) instead of the array index.",
                )
            )

    # 5. window. / document. accessed directly during render (MODERATE)
    render_view = build_render_only_view(masked)
    lines = render_view.splitlines()
    for m in GLOBAL_ACCESS_RE.finditer(render_view):
        line_no = line_number_at(render_view, m.start())
        line_text = lines[line_no - 1] if 0 < line_no <= len(lines) else ""
        prev_line = lines[line_no - 2] if line_no > 1 else ""
        if TYPEOF_GUARD_RE.search(line_text) or TYPEOF_GUARD_RE.search(prev_line):
            continue
        findings.append(
            Finding(
                severity="MODERATE",
                code="SSR_UNSAFE_GLOBAL_ACCESS",
                path=rel_path,
                line=line_no,
                message=f"`{m.group(1)}.` accessed directly during render outside useEffect, handler, or typeof guard.",
                suggestion=(
                    f"Move `{m.group(1)}.` access into `useEffect` / an event handler, or guard with "
                    f'`typeof {m.group(1)} !== "undefined"`.'
                ),
            )
        )

    return findings


def audit_directory(
    target_dir: Path,
    extra_ignores: Set[str],
    dry_run: bool,
) -> Dict[str, object]:
    ignored_dirs = set(DEFAULT_IGNORED_DIRS) | extra_ignores
    findings: List[Finding] = []
    files_scanned = 0

    for root_str, dirnames, filenames in os.walk(target_dir, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored_dirs)
        current = Path(root_str)
        rel_dir = current.relative_to(target_dir)
        is_root = rel_dir == Path(".")

        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.is_symlink():
                continue
            if fpath.suffix.lower() not in REACT_EXTENSIONS:
                continue
            rel_path = (rel_dir / fname).as_posix() if not is_root else fname
            files_scanned += 1
            findings.extend(audit_react_file(fpath, rel_path))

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
        "ignored_dirs": sorted(ignored_dirs),
        "summary": {
            "files_scanned": files_scanned,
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
        f"React Component Audit: {report['target']}",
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
    target_dir = Path(args.target_dir).resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        sys.stderr.write(f"error: target directory does not exist or is not a directory: {args.target_dir}\n")
        return 2

    extra_ignores = {part.strip() for part in args.ignore.split(",") if part.strip()}
    report = audit_directory(
        target_dir=target_dir,
        extra_ignores=extra_ignores,
        dry_run=args.dry_run,
    )

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
