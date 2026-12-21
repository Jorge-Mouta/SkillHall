#!/usr/bin/env python3
"""Deterministic, offline, read-only web scraper compliance auditor.

Python 3.10+ stdlib only. Never performs network calls, executes target code,
or modifies files on disk.

Checks (.py, .js, .ts, .mjs, .cjs, .jsx, .tsx):
  - TLS_VERIFICATION_DISABLED (CRITICAL)
  - ANTIBOT_OR_CAPTCHA_BYPASS (CRITICAL)
  - HTTP_CALL_MISSING_TIMEOUT (CRITICAL)
  - TIGHT_FETCH_LOOP_NO_RATE_LIMIT (MODERATE)
  - MISSING_CUSTOM_USER_AGENT (MODERATE)
  - MISSING_ROBOTS_TXT_AWARENESS (MODERATE)
  - OPAQUE_OR_SPOOFED_USER_AGENT (MINOR)
  - HARDCODED_OUTPUT_OVERWRITE (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target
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

SUPPORTED_EXTENSIONS: Set[str] = {".py", ".js", ".ts", ".mjs", ".cjs", ".jsx", ".tsx"}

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

SEVERITY_RANK: Dict[str, int] = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

PY_HTTP_MODULES: Set[str] = {"requests", "httpx", "curl_cffi", "cloudscraper", "urllib"}
PY_HTTP_METHODS: Set[str] = {
    "get",
    "post",
    "put",
    "delete",
    "patch",
    "head",
    "request",
    "urlopen",
}

ANTIBOT_PATTERNS: Tuple[Tuple[str, str], ...] = (
    (r"\b2captcha\b", "2captcha solver reference"),
    (r"\banticaptcha\b|\banti-captcha\b", "anti-captcha solver reference"),
    (r"\bcapsolver\b", "capsolver solver reference"),
    (r"\bcapmonster\b", "capmonster solver reference"),
    (r"\bundetected_chromedriver\b", "undetected_chromedriver stealth driver"),
    (r"\bplaywright_stealth\b", "playwright_stealth evasion package"),
    (r"puppeteer-extra-plugin-stealth", "puppeteer stealth evasion plugin"),
    (r"\bcloudscraper\b", "cloudscraper anti-bot bypass library"),
    (r"\bcurl_cffi\b", "curl_cffi TLS-fingerprint impersonation library"),
    (r"\b(bypass_cloudflare|solve_captcha|captcha_solver|turnstile_solver|hcaptcha_solver|recaptcha_solver|bypass_paywall|paywall_bypass)\b", "anti-bot or paywall bypass routine"),
)

RATE_LIMIT_TOKENS_RE = re.compile(
    r"(?i)\b(sleep|rate_limit|ratelimiter|throttle|backoff|retry_after|retry-after|limiter|semaphore|crawl_delay|crawldelay|delay|bottleneck|p-limit|plimit|settimeout)\b"
)

ROBOTS_TOKENS_RE = re.compile(
    r"(?i)(robots\.txt|robotparser|robotfileparser|robots-parser|robotsparser|can_fetch|isallowed)"
)

USER_AGENT_KEY_RE = re.compile(r"(?i)['\"]?user-agent['\"]?\s*[:=]")
SPOOFED_UA_RE = re.compile(r"(?i)user-agent['\"]?\s*[:=]\s*['\"][^'\"]*mozilla/5\.0[^'\"]*['\"]")
IDENTIFYING_UA_HINT_RE = re.compile(r"(?i)(https?://|mailto:|@[a-z0-9.-]+\.[a-z]{2,}|\+[a-z0-9._-]+|bot/|crawler/|scraper/|indexer/)")

CHECKPOINT_TOKENS_RE = re.compile(
    r"(?i)\b(checkpoint|resume|state_file|statefile|seen_urls|seenurls|visited|cursor|offset|sqlite|upsert|rename|replace|atomic|append|jsonl)\b"
)

JS_HTTP_CALL_RE = re.compile(r"\b(fetch|axios\.(?:get|post|put|delete|patch|head|request)|got\.(?:get|post|put|delete|patch)?|superagent\.(?:get|post|put|delete|patch))\s*\(")
JS_LOOP_START_RE = re.compile(r"\b(for|while)\s*\(")
JS_TLS_DISABLE_RE = re.compile(r"(?i)(rejectunauthorized\s*:\s*false|node_tls_reject_unauthorized\s*=\s*['\"]?0)")
JS_TIMEOUT_RE = re.compile(r"(?i)(abortsignal\.timeout|abortcontroller|\btimeout\s*:|\bsignal\s*:)")
JS_WRITE_OVERWRITE_RE = re.compile(r"\b(writeFileSync|fs\.writeFile|writeFile)\s*\(")

COMPILED_ANTIBOT: Tuple[Tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pat, re.IGNORECASE), label) for pat, label in ANTIBOT_PATTERNS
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
        description="Deterministic offline scraper compliance auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Target scraper file or directory to audit (default: current directory).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without returning exit code 1 on CRITICAL items.",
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


def strip_js_comments(source: str) -> str:
    """Replace JS/TS comments with spaces while preserving line numbers."""
    pattern = re.compile(
        r"//[^\n]*|/\*[\s\S]*?\*/|'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`(?:\\.|[^`\\])*`"
    )

    def replacer(match: re.Match[str]) -> str:
        text = match.group(0)
        if text.startswith("//") or text.startswith("/*"):
            return re.sub(r"[^\n]", " ", text)
        return text

    return pattern.sub(replacer, source)


def strip_py_comments_and_docstrings(source: str) -> str:
    """Return source with # comment lines cleared while keeping line count aligned."""
    cleaned: List[str] = []
    for line in source.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#"):
            cleaned.append("")
        else:
            cleaned.append(line)
    return "\n".join(cleaned)


def collect_target_files(target: Path, extra_ignores: Set[str]) -> List[Path]:
    if target.is_file():
        return [target] if target.suffix.lower() in SUPPORTED_EXTENSIONS else []
    ignored = set(DEFAULT_IGNORED_DIRS) | extra_ignores
    results: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored)
        root_path = Path(root_str)
        for fname in sorted(filenames):
            fpath = root_path / fname
            if fpath.is_symlink():
                continue
            if fpath.suffix.lower() in SUPPORTED_EXTENSIONS:
                results.append(fpath)
    return results


def is_py_http_call(node: ast.Call, http_aliases: Set[str]) -> bool:
    name = dotted_name(node.func)
    if not name:
        return False
    parts = name.split(".")
    base = parts[-1]
    if base == "urlopen":
        return True
    if len(parts) >= 2 and base in PY_HTTP_METHODS:
        root = parts[0]
        if root in http_aliases:
            return True
        if any(tok in root.lower() for tok in ("session", "client", "http", "scraper", "fetcher")):
            return True
    return False


def call_has_valid_timeout(node: ast.Call) -> bool:
    for kw in node.keywords:
        if kw.arg == "timeout":
            if isinstance(kw.value, ast.Constant) and kw.value.value is None:
                return False
            return True
    return False


def check_user_agent(
    text: str, rel_path: str, has_http: bool, findings: List[Finding]
) -> None:
    if not has_http:
        return
    ua_match = USER_AGENT_KEY_RE.search(text)
    if not ua_match:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_CUSTOM_USER_AGENT",
                path=rel_path,
                line=1,
                message="HTTP client code does not define a custom User-Agent header.",
                suggestion="Set an identifying User-Agent header including application name and contact URL or email.",
            )
        )
        return
    spoof_match = SPOOFED_UA_RE.search(text)
    if spoof_match and not IDENTIFYING_UA_HINT_RE.search(spoof_match.group(0)):
        line_no = text.count("\n", 0, spoof_match.start()) + 1
        findings.append(
            Finding(
                severity="MINOR",
                code="OPAQUE_OR_SPOOFED_USER_AGENT",
                path=rel_path,
                line=line_no,
                message="User-Agent appears to mimic a generic browser without an identifying bot name or contact.",
                suggestion="Use a transparent bot User-Agent with contact info unless explicitly authorized otherwise.",
            )
        )


def check_antibot_patterns(text: str, rel_path: str, findings: List[Finding]) -> None:
    seen_labels: Set[str] = set()
    for regex, label in COMPILED_ANTIBOT:
        match = regex.search(text)
        if match and label not in seen_labels:
            seen_labels.add(label)
            line_no = text.count("\n", 0, match.start()) + 1
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="ANTIBOT_OR_CAPTCHA_BYPASS",
                    path=rel_path,
                    line=line_no,
                    message=f"Detected potential anti-bot, CAPTCHA, or paywall bypass tooling: {label}.",
                    suggestion="Remove bypass tooling and request authorized API access, bulk exports, or written permission.",
                )
            )


def audit_python_file(path: Path, rel_path: str) -> Tuple[List[Finding], bool]:
    findings: List[Finding] = []
    try:
        source = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return findings, False

    code_text = strip_py_comments_and_docstrings(source)
    check_antibot_patterns(code_text, rel_path, findings)

    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError:
        return findings, False

    http_aliases: Set[str] = set(PY_HTTP_MODULES)
    has_http = False
    has_http_in_loop = False
    has_overwrite = False
    overwrite_line = 1

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in PY_HTTP_MODULES:
                    http_aliases.add(alias.asname or root)
        elif isinstance(node, ast.ImportFrom):
            mod_root = (node.module or "").split(".")[0]
            if mod_root in PY_HTTP_MODULES:
                for alias in node.names:
                    http_aliases.add(alias.asname or alias.name)
        elif isinstance(node, ast.Attribute):
            if node.attr in ("CERT_NONE", "_create_unverified_context"):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="TLS_VERIFICATION_DISABLED",
                        path=rel_path,
                        line=getattr(node, "lineno", 1),
                        message=f"Insecure TLS configuration detected: {node.attr}.",
                        suggestion="Use default verified SSL context or configure a trusted CA bundle.",
                    )
                )
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                tname = dotted_name(target)
                if tname.endswith("check_hostname") and isinstance(node.value, ast.Constant) and node.value.value is False:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="TLS_VERIFICATION_DISABLED",
                            path=rel_path,
                            line=getattr(node, "lineno", 1),
                            message="TLS hostname checking disabled (check_hostname = False).",
                            suggestion="Keep check_hostname enabled and fix certificate trust configuration.",
                        )
                    )
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == "verify" and isinstance(kw.value, ast.Constant) and kw.value.value is False:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="TLS_VERIFICATION_DISABLED",
                            path=rel_path,
                            line=getattr(node, "lineno", 1),
                            message="TLS certificate verification disabled via verify=False.",
                            suggestion="Remove verify=False and use default CA verification or a pinned CA bundle.",
                        )
                    )
            if is_py_http_call(node, http_aliases):
                has_http = True
            cname = dotted_name(node.func)
            base = cname.split(".")[-1] if cname else ""
            if base == "open":
                mode_is_write = False
                if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str):
                    if node.args[1].value in ("w", "wb", "wt", "w+"):
                        mode_is_write = True
                for kw in node.keywords:
                    if kw.arg == "mode" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        if kw.value.value in ("w", "wb", "wt", "w+"):
                            mode_is_write = True
                if mode_is_write:
                    has_overwrite = True
                    overwrite_line = getattr(node, "lineno", 1)
            elif base in ("write_text", "write_bytes", "to_csv", "to_json"):
                has_overwrite = True
                overwrite_line = getattr(node, "lineno", 1)

    lines = source.splitlines()
    for node in ast.walk(tree):
        if isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
            loop_calls = [
                sub for sub in ast.walk(node)
                if isinstance(sub, ast.Call) and is_py_http_call(sub, http_aliases)
            ]
            if not loop_calls:
                continue
            has_http_in_loop = True
            start_ln = max(1, getattr(node, "lineno", 1))
            end_ln = getattr(node, "end_lineno", start_ln) or start_ln
            loop_segment = "\n".join(lines[start_ln - 1 : end_ln])

            for call in loop_calls:
                if not call_has_valid_timeout(call):
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="HTTP_CALL_MISSING_TIMEOUT",
                            path=rel_path,
                            line=getattr(call, "lineno", start_ln),
                            message="HTTP request inside loop is missing a finite timeout argument.",
                            suggestion="Pass an explicit timeout (e.g., timeout=(5, 15)) to prevent indefinite hangs.",
                        )
                    )

            if not RATE_LIMIT_TOKENS_RE.search(loop_segment):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="TIGHT_FETCH_LOOP_NO_RATE_LIMIT",
                        path=rel_path,
                        line=start_ln,
                        message="Fetch loop contains no visible rate limit, sleep delay, semaphore, or backoff.",
                        suggestion="Add bounded pacing (e.g., sleep >= 1s per origin) and Retry-After exponential backoff.",
                    )
                )

    check_user_agent(code_text, rel_path, has_http, findings)

    if has_http_in_loop and not ROBOTS_TOKENS_RE.search(code_text):
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_ROBOTS_TXT_AWARENESS",
                path=rel_path,
                line=1,
                message="Loop-based HTTP crawler has no robots.txt parser or check reference.",
                suggestion="Verify origin robots.txt (e.g., urllib.robotparser.RobotFileParser) before queueing crawl paths.",
            )
        )

    if has_http and has_overwrite and not CHECKPOINT_TOKENS_RE.search(code_text):
        findings.append(
            Finding(
                severity="MINOR",
                code="HARDCODED_OUTPUT_OVERWRITE",
                path=rel_path,
                line=overwrite_line,
                message="Scraper writes output with overwrite semantics and no visible checkpoint or resume state.",
                suggestion="Persist visited URLs/cursors and write atomically (temp file + rename) or append JSONL records.",
            )
        )

    return findings, has_http


def find_js_block_end(text: str, start_idx: int) -> int:
    brace_start = text.find("{", start_idx)
    if brace_start == -1:
        return min(len(text), start_idx + 400)
    depth = 0
    for idx in range(brace_start, len(text)):
        ch = text[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return idx + 1
    return len(text)


def audit_js_file(path: Path, rel_path: str) -> Tuple[List[Finding], bool]:
    findings: List[Finding] = []
    try:
        source = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return findings, False

    code_text = strip_js_comments(source)
    check_antibot_patterns(code_text, rel_path, findings)

    for tls_match in JS_TLS_DISABLE_RE.finditer(code_text):
        line_no = code_text.count("\n", 0, tls_match.start()) + 1
        findings.append(
            Finding(
                severity="CRITICAL",
                code="TLS_VERIFICATION_DISABLED",
                path=rel_path,
                line=line_no,
                message="TLS certificate verification disabled (rejectUnauthorized: false or NODE_TLS_REJECT_UNAUTHORIZED=0).",
                suggestion="Remove TLS bypass and configure a valid CA certificate bundle.",
            )
        )

    has_http = bool(JS_HTTP_CALL_RE.search(code_text))
    has_http_in_loop = False

    for loop_match in JS_LOOP_START_RE.finditer(code_text):
        end_idx = find_js_block_end(code_text, loop_match.start())
        block = code_text[loop_match.start() : end_idx]
        http_match = JS_HTTP_CALL_RE.search(block)
        if not http_match:
            continue
        has_http_in_loop = True
        loop_line = code_text.count("\n", 0, loop_match.start()) + 1
        call_line = code_text.count("\n", 0, loop_match.start() + http_match.start()) + 1

        if not JS_TIMEOUT_RE.search(block):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="HTTP_CALL_MISSING_TIMEOUT",
                    path=rel_path,
                    line=call_line,
                    message="HTTP request inside loop has no visible timeout or AbortSignal.",
                    suggestion="Pass signal: AbortSignal.timeout(15000) or an explicit axios timeout option.",
                )
            )
        if not RATE_LIMIT_TOKENS_RE.search(block):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="TIGHT_FETCH_LOOP_NO_RATE_LIMIT",
                    path=rel_path,
                    line=loop_line,
                    message="Fetch loop contains no visible rate limit, delay, or backoff.",
                    suggestion="Add bounded sleep/throttling and Retry-After exponential backoff.",
                )
            )

    check_user_agent(code_text, rel_path, has_http, findings)

    if has_http_in_loop and not ROBOTS_TOKENS_RE.search(code_text):
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_ROBOTS_TXT_AWARENESS",
                path=rel_path,
                line=1,
                message="Loop-based HTTP crawler has no robots.txt parser or check reference.",
                suggestion="Check origin robots.txt (e.g., robots-parser) before fetching queued paths.",
            )
        )

    write_match = JS_WRITE_OVERWRITE_RE.search(code_text)
    if has_http and write_match and not CHECKPOINT_TOKENS_RE.search(code_text):
        line_no = code_text.count("\n", 0, write_match.start()) + 1
        findings.append(
            Finding(
                severity="MINOR",
                code="HARDCODED_OUTPUT_OVERWRITE",
                path=rel_path,
                line=line_no,
                message="Scraper overwrites output files without visible checkpoint or resume state.",
                suggestion="Persist visited URLs/cursors and write atomically (temp file + rename) or append records.",
            )
        )

    return findings, has_http


def run_audit(target: Path, extra_ignores: Set[str], dry_run: bool) -> Dict[str, object]:
    files = collect_target_files(target, extra_ignores)
    base_root = target.parent if target.is_file() else target
    findings: List[Finding] = []
    http_files = 0

    for fpath in files:
        rel_path = fpath.relative_to(base_root).as_posix()
        if fpath.suffix.lower() == ".py":
            file_findings, has_http = audit_python_file(fpath, rel_path)
        else:
            file_findings, has_http = audit_js_file(fpath, rel_path)
        if has_http:
            http_files += 1
        findings.extend(file_findings)

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.path, item.line))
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
            "http_files_detected": http_files,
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
        f"Scraper Compliance Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | HTTP files: {summary['http_files_detected']}"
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
    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target}\n")
        return 2

    extra_ignores = {part.strip() for part in args.ignore.split(",") if part.strip()}
    report = run_audit(target=target, extra_ignores=extra_ignores, dry_run=args.dry_run)

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
