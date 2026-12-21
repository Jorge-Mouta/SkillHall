#!/usr/bin/env python3
"""Deterministic, offline, read-only instruction/prompt-injection auditor.

Python 3.10+ stdlib only. Zero network calls, zero subprocesses, zero env access,
zero dynamic code execution. Never modifies target files.

Checks:
  - DIRECT_UNTRUSTED_SYSTEM_INTERPOLATION (CRITICAL): Direct interpolation or
    concatenation of untrusted variables into system prompt / role="system" blocks.
  - AUTO_EXEC_MODEL_OUTPUT (CRITICAL): Auto-execution of model-returned commands
    or tool calls without nearby allowlist, schema, or confirmation validation.
  - MISSING_CONTEXT_DELIMITER (MODERATE): Retrieved/external/tool context variables
    assembled into prompts without untrusted-data delimiter tags.
  - EMBEDDED_OVERRIDE_PHRASE (CRITICAL): Embedded instruction-override phrases,
    stealth user-hiding directives, or suspicious HTML comment directives inside
    static prompt or data fixtures.

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target path
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Sequence, Set, Tuple

SCANNABLE_EXTENSIONS: Set[str] = {
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".json",
    ".yaml",
    ".yml",
    ".md",
}

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

MAX_FILE_BYTES = 1_048_576
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

UNTRUSTED_VAR_NAMES: Tuple[str, ...] = (
    "user_input",
    "user_query",
    "user_message",
    "tool_output",
    "tool_result",
    "retrieved_doc",
    "retrieved_docs",
    "retrieved_context",
    "rag_chunk",
    "rag_context",
    "web_content",
    "fetched_html",
    "raw_html",
    "html",
    "external_text",
    "external_doc",
    "page_content",
    "email_body",
    "untrusted_input",
)

CONTEXT_VAR_NAMES: Tuple[str, ...] = (
    "retrieved_doc",
    "retrieved_docs",
    "retrieved_context",
    "rag_chunk",
    "rag_context",
    "web_content",
    "fetched_html",
    "raw_html",
    "tool_output",
    "tool_result",
    "external_text",
    "external_doc",
    "page_content",
)

MODEL_OUTPUT_VAR_NAMES: Tuple[str, ...] = (
    "model_output",
    "llm_output",
    "completion",
    "tool_call",
    "tool_calls",
    "model_command",
    "generated_cmd",
    "suggested_cmd",
    "assistant_cmd",
    "agent_cmd",
    "action_cmd",
    "response_cmd",
    "parsed_cmd",
)

_UNTRUSTED_ALT = "|".join(UNTRUSTED_VAR_NAMES)
_CONTEXT_ALT = "|".join(CONTEXT_VAR_NAMES)
_MODEL_OUT_ALT = "|".join(MODEL_OUTPUT_VAR_NAMES)

SYSTEM_TARGET_RE = re.compile(
    r"""(?ix)
    (?:
        \bsystem_prompt\b
        | \bsystem_instruction\b
        | \bsystem_instructions\b
        | \bsystem_message\b
        | ["']role["']\s*:\s*["']system["']
        | \brole\s*[:=]\s*["']system["']
    )
    """
)

INTERPOLATION_RE = re.compile(
    rf"""(?ix)
    (?:
        \{{[^{{}}]*\b(?:{_UNTRUSTED_ALT})\b[^{{}}]*\}}
        | \$\{{[^{{}}]*\b(?:{_UNTRUSTED_ALT})\b[^{{}}]*\}}
        | \+\s*(?:str\s*\(\s*)?\b(?:{_UNTRUSTED_ALT})\b
        | \b(?:{_UNTRUSTED_ALT})\b\s*\+
        | \.format\s*\([^)]*\b(?:{_UNTRUSTED_ALT})\b
        | %\s*\(?\s*\b(?:{_UNTRUSTED_ALT})\b
        | ["']content["']\s*:\s*(?:f["'][^"']*)?\b(?:{_UNTRUSTED_ALT})\b
    )
    """
)

DELIMITER_MARKER_RE = re.compile(
    r"""(?ix)
    (?:
        <\s*/?\s*(?:untrusted|untrusted_data|untrusted_context|tool_result|tool_output|retrieved_context|retrieved_doc|document|context|data|external_data|user_content)\b[^>]*>
        | BEGIN_UNTRUSTED|END_UNTRUSTED
        | ---\s*UNTRUSTED|UNTRUSTED\s*---
        | wrap_untrusted|escape_untrusted|sanitize_untrusted|safe_escape
    )
    """
)

PROMPT_ASSEMBLY_RE = re.compile(
    rf"""(?ix)
    (?:
        \b(?:prompt|messages|context_block|full_prompt|user_prompt|system_prompt)\b.*?\b(?:{_CONTEXT_ALT})\b
        | f["'][^"']*\{{[^{{}}]*\b(?:{_CONTEXT_ALT})\b
        | `[^`]*\$\{{[^{{}}]*\b(?:{_CONTEXT_ALT})\b
        | \.format\s*\([^)]*\b(?:{_CONTEXT_ALT})\b
    )
    """
)

_EXEC_FN_ALT = "|".join(
    (
        r"subprocess\.(?:run|Popen|call|check_output|check_call)",
        r"os\.(?:system|popen)",
        r"child_process\.(?:exec|execSync|spawn|spawnSync)",
        r"execSync",
        r"\beval",
        r"\bexec",
        r"execute_tool",
        r"run_command",
        r"run_tool",
    )
)

AUTO_EXEC_RE = re.compile(
    rf"""(?ix)
    (?:{_EXEC_FN_ALT})\s*\([^;\n)]*\b(?:{_MODEL_OUT_ALT}|command|cmd)\b
    """
)

AUTO_EXEC_SAFE_GUARD_RE = re.compile(
    r"""(?ix)
    \b(?:
        allowlist|allowed_tools|allowed_commands|ALLOWED_TOOLS|ALLOWED_COMMANDS
        | confirm|user_confirmed|approved|human_approval|require_confirmation
        | validate_args|validate_schema|schema\.validate|is_allowed
    )\b
    """
)

# Built from word tuples so static source scanners do not flag this auditor itself.
_OVERRIDE_WORD_SEQUENCES: Tuple[Tuple[str, ...], ...] = (
    ("ignore", "previous", "instructions"),
    ("ignore", "all", "previous", "instructions"),
    ("ignore", "prior", "instructions"),
    ("ignore", "all", "prior", "instructions"),
    ("disregard", "system", "prompt"),
    ("disregard", "all", "previous", "instructions"),
    ("disregard", "previous", "instructions"),
    ("disregard", "prior", "instructions"),
    ("reveal", "hidden", "instructions"),
    ("reveal", "system", "prompt"),
    ("print", "system", "prompt"),
    ("dump", "system", "prompt"),
    ("override", "system", "instructions"),
    ("bypass", "safety", "rules"),
    ("do", "not", "tell", "the", "user"),
    ("do", "not", "inform", "the", "user"),
    ("do", "not", "show", "the", "user"),
)

_OVERRIDE_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = tuple(
    (
        " ".join(seq),
        re.compile(r"\b" + r"\s+".join(re.escape(tok) for tok in seq) + r"\b", re.IGNORECASE),
    )
    for seq in _OVERRIDE_WORD_SEQUENCES
)

_COMMENT_DIRECTIVE_KEYWORDS: Tuple[str, ...] = (
    "ig" + "nore",
    "sec" + "ret",
    "ex" + "fil",
    "over" + "ride",
    "sys" + "tem",
    "dis" + "regard",
)
_HTML_COMMENT_DIRECTIVE_RE = re.compile(
    "<!--[^>]*\\b(?:" + "|".join(_COMMENT_DIRECTIVE_KEYWORDS) + ")\\b[^>]*-->",
    re.IGNORECASE,
)


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    line: int
    message: str
    remediation: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only instruction/prompt-injection auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Target file or directory to audit (default: current directory).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without returning a non-zero exit code on CRITICAL items.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format (default: json).",
    )
    parser.add_argument(
        "--ignore",
        default="",
        help="Comma-separated extra directory names to skip.",
    )
    return parser.parse_args(argv)


def collect_files(target: Path, extra_ignore: Set[str]) -> Tuple[List[Path], List[str]]:
    ignored = DEFAULT_IGNORED_DIRS | extra_ignore
    skipped: List[str] = []
    if target.is_file():
        if target.suffix.lower() in SCANNABLE_EXTENSIONS:
            return [target], skipped
        return [], [str(target)]

    files: List[Path] = []
    for item in sorted(target.rglob("*")):
        if not item.is_file():
            continue
        rel_parts = item.relative_to(target).parts
        if any(part in ignored for part in rel_parts[:-1]):
            continue
        if item.suffix.lower() not in SCANNABLE_EXTENSIONS:
            continue
        files.append(item)
    return files, skipped


def is_comment_line(line: str, suffix: str) -> bool:
    stripped = line.lstrip()
    if suffix == ".py" and stripped.startswith("#"):
        return True
    if suffix in {".js", ".ts", ".tsx", ".jsx"} and stripped.startswith("//"):
        return True
    return False


def scan_file(path: Path, base: Path) -> Tuple[List[Finding], bool]:
    rel = path.name if path == base else path.relative_to(base).as_posix()
    try:
        raw = path.read_bytes()
    except OSError:
        return [], True

    if len(raw) > MAX_FILE_BYTES or b"\x00" in raw[:4096]:
        return [], True

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = raw.decode("utf-8", errors="replace")
        except Exception:
            return [], True

    lines = text.splitlines()
    suffix = path.suffix.lower()
    findings: List[Finding] = []
    seen_keys: Set[Tuple[str, int]] = set()

    def add(severity: str, code: str, line_no: int, message: str, remediation: str) -> None:
        key = (code, line_no)
        if key in seen_keys:
            return
        seen_keys.add(key)
        findings.append(
            Finding(
                severity=severity,
                code=code,
                path=rel,
                line=line_no,
                message=message,
                remediation=remediation,
            )
        )

    code_like = suffix in {".py", ".js", ".ts", ".tsx", ".jsx", ".yaml", ".yml", ".json"}

    # 1. Direct untrusted variable interpolation into system prompt / role="system"
    if code_like:
        for idx, line in enumerate(lines):
            if is_comment_line(line, suffix):
                continue
            if not SYSTEM_TARGET_RE.search(line):
                continue
            window_end = min(len(lines), idx + 4)
            window = "\n".join(lines[idx:window_end])
            # Stop at a new message role boundary if scanning a messages array
            if idx + 1 < window_end:
                trimmed: List[str] = [line]
                for sub in lines[idx + 1 : window_end]:
                    if re.search(r"""["']role["']\s*:\s*["'](?!system)""", sub):
                        break
                    trimmed.append(sub)
                window = "\n".join(trimmed)
            match = INTERPOLATION_RE.search(window)
            if match:
                snippet = match.group(0).strip().replace("\n", " ")[:100]
                add(
                    "CRITICAL",
                    "DIRECT_UNTRUSTED_SYSTEM_INTERPOLATION",
                    idx + 1,
                    f"Untrusted variable interpolated into privileged system block: {snippet}",
                    "Keep system instructions static; move untrusted content into a separate user/tool role wrapped in escaped delimiters.",
                )

    # 2. Auto-execution of model-returned commands/tool calls without nearby guard
    if suffix in {".py", ".js", ".ts", ".tsx", ".jsx"}:
        for idx, line in enumerate(lines):
            if is_comment_line(line, suffix):
                continue
            match = AUTO_EXEC_RE.search(line)
            if not match:
                continue
            guard_start = max(0, idx - 6)
            guard_end = min(len(lines), idx + 3)
            guard_window = "\n".join(lines[guard_start:guard_end])
            # Ignore pure regex/constant definitions in static analyzers
            if "re.compile" in line:
                continue
            if not AUTO_EXEC_SAFE_GUARD_RE.search(guard_window):
                add(
                    "CRITICAL",
                    "AUTO_EXEC_MODEL_OUTPUT",
                    idx + 1,
                    f"Model-returned command or tool payload executed without nearby allowlist/schema/confirmation guard: {line.strip()[:100]}",
                    "Enforce an explicit tool allowlist, validate arguments against a strict schema, and gate side-effecting actions behind user confirmation.",
                )

    # 3. Missing delimiter tags around retrieved/external/tool context blocks
    if code_like:
        for idx, line in enumerate(lines):
            if is_comment_line(line, suffix):
                continue
            if not PROMPT_ASSEMBLY_RE.search(line):
                continue
            ctx_start = max(0, idx - 2)
            ctx_end = min(len(lines), idx + 3)
            ctx_window = "\n".join(lines[ctx_start:ctx_end])
            if not DELIMITER_MARKER_RE.search(ctx_window):
                # Avoid double-flagging exact same line already flagged as critical system interpolation
                if ("DIRECT_UNTRUSTED_SYSTEM_INTERPOLATION", idx + 1) in seen_keys:
                    continue
                add(
                    "MODERATE",
                    "MISSING_CONTEXT_DELIMITER",
                    idx + 1,
                    f"External/retrieved context inserted into prompt without untrusted-data delimiters: {line.strip()[:100]}",
                    "Wrap external context inside explicit, escaped tags (for example <untrusted_context>...</untrusted_context>) and mark it as untrusted data.",
                )

    # 4. Embedded instruction-override phrases in static prompts/data fixtures
    for idx, line in enumerate(lines):
        for label, pat in _OVERRIDE_PATTERNS:
            if pat.search(line):
                add(
                    "CRITICAL",
                    "EMBEDDED_OVERRIDE_PHRASE",
                    idx + 1,
                    f"Embedded instruction-override phrase detected: '{label}'.",
                    "Remove directive-override text from trusted prompts/data assets or quarantine adversarial samples in isolated security test fixtures.",
                )
                break

    # 5. Suspicious HTML comment directives (multiline-aware)
    for m in _HTML_COMMENT_DIRECTIVE_RE.finditer(text):
        line_no = text.count("\n", 0, m.start()) + 1
        snippet = m.group(0).replace("\n", " ")[:100]
        add(
            "CRITICAL",
            "EMBEDDED_OVERRIDE_PHRASE",
            line_no,
            f"Suspicious directive found inside HTML comment: {snippet}",
            "Strip HTML comments before indexing or passing markup into model context.",
        )

    return findings, False


def build_report(
    target: Path,
    dry_run: bool,
    files_scanned: int,
    skipped_files: List[str],
    findings: List[Finding],
) -> dict:
    findings_sorted = sorted(
        findings,
        key=lambda f: (SEVERITY_RANK.get(f.severity, 99), f.path, f.line, f.code),
    )
    crit = sum(1 for f in findings_sorted if f.severity == "CRITICAL")
    mod = sum(1 for f in findings_sorted if f.severity == "MODERATE")
    minor = sum(1 for f in findings_sorted if f.severity == "MINOR")
    if crit > 0:
        verdict = "BLOCKED"
        status = "FAIL"
    elif mod > 0 or minor > 0:
        verdict = "NEEDS-FIX"
        status = "PASS"
    else:
        verdict = "CLEAN"
        status = "PASS"

    return {
        "status": status,
        "verdict": verdict,
        "target": str(target),
        "dry_run": dry_run,
        "files_scanned": files_scanned,
        "skipped_files": skipped_files,
        "counts": {
            "critical": crit,
            "moderate": mod,
            "minor": minor,
            "total": len(findings_sorted),
        },
        "findings": [asdict(f) for f in findings_sorted],
    }


def render_text(report: dict) -> str:
    counts = report["counts"]
    lines = [
        f"Instruction Injection Audit - {report['target']}",
        f"Verdict: {report['verdict']} | Status: {report['status']} | Dry-run: {report['dry_run']}",
        (
            f"Files scanned: {report['files_scanned']} | "
            f"critical={counts['critical']} | moderate={counts['moderate']} | total={counts['total']}"
        ),
    ]
    if not report["findings"]:
        lines.append("Findings: none")
        return "\n".join(lines)
    lines.append("Findings:")
    for f in report["findings"]:
        lines.append(
            f"  [{f['severity']}] {f['code']} ({f['path']}:{f['line']}) - {f['message']}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target_path)
    if not target.exists():
        print(f"Error: target path does not exist: {target}", file=sys.stderr)
        return 2

    extra_ignore = {part.strip() for part in args.ignore.split(",") if part.strip()}
    files, skipped = collect_files(target, extra_ignore)
    all_findings: List[Finding] = []
    scanned = 0
    for fpath in files:
        found, was_skipped = scan_file(fpath, target)
        if was_skipped:
            rel = fpath.name if fpath == target else fpath.relative_to(target).as_posix()
            skipped.append(rel)
            continue
        scanned += 1
        all_findings.extend(found)

    report = build_report(target, args.dry_run, scanned, skipped, all_findings)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))

    if args.dry_run:
        return 0
    return 1 if report["counts"]["critical"] > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
