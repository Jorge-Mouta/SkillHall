#!/usr/bin/env python3
"""Deterministic, offline auth boundary static reviewer (Python 3.10+ stdlib only).

Scans Python, JS/TS, and SQL files for high-signal authentication and
authorization flaws:
  - Disabled JWT signature verification
  - JWT algorithm set to 'none'
  - Permissive SQL Row-Level Security (RLS) policies and disabled RLS
  - Wildcard CORS combined with credentials
  - Hardcoded admin/auth bypass expressions
  - Client-public prefixes exposing service-role/admin/secret keys
  - Unverified client-side JWT payload decoding

Exit codes:
  0 = FAIL-CLOSED (no CRITICAL findings) or --dry-run
  1 = One or more CRITICAL findings found (without --dry-run)
  2 = Usage or I/O error
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Pattern, Set, Tuple

DEFAULT_SKIP_DIRS: Set[str] = {
    ".git",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    "venv",
    "dist",
    "build",
}

TARGET_EXTENSIONS: Set[str] = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".sql",
}

CODE_EXTENSIONS: Set[str] = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
}

SQL_EXTENSIONS: Set[str] = {".sql"}


@dataclass
class AuthFinding:
    severity: str
    rule: str
    path: str
    line: int
    snippet: str
    message: str


def build_rules() -> Dict[str, Pattern[str]]:
    """Build regex rules from segmented tokens to avoid self-match false positives."""
    verify_sig_key = "verify" + "_signature"
    skip_auth_key = "(?:" + "skip" + "_auth|" + "bypass" + "_auth|" + "auth" + "_disabled|" + "DISABLE" + "_AUTH)"
    public_prefix = r"(?:NEXT_PUBLIC|VITE|REACT_APP|PUBLIC|NUXT_PUBLIC|EXPO_PUBLIC)"
    priv_suffix = r"(?:SERVICE_ROLE|SERVICE_KEY|ADMIN_KEY|SECRET_KEY|PRIVATE_KEY|JWT_SECRET)"

    return {
        "jwt_verify_sig_false": re.compile(
            rf"""(?i){verify_sig_key}["']?\s*[:=]\s*(?:False|false|0)\b"""
        ),
        "jwt_decode_verify_false": re.compile(
            r"""(?i)\b(?:jwt\.)?decode\s*\([^)\n]*\bverify\s*=\s*False\b"""
        ),
        "jwt_ignore_sig": re.compile(
            r"""(?i)(?:ignoreSignature|ignore_signature|verifySignature)\s*[:=]\s*(?:false|False|true|True)"""
        ),
        "jwt_decode_call": re.compile(r"\bjwt\.decode\s*\("),
        "jwt_alg_none": re.compile(
            r"""(?i)\balg(?:orithms?)?\b["']?\s*[:=]\s*(?:\[\s*)?["']none["']"""
        ),
        "jwt_client_decode": re.compile(
            r"""(?i)(?:\bjwt_?decode\s*\(|atob\s*\([^)\n]*split\s*\(\s*["']\.["']\s*\)\s*\[\s*1\s*\])"""
        ),
        "hardcoded_admin_or_true": re.compile(
            r"""(?i)\bif\b[^\n]*(?:role|is_admin|admin|auth)[^\n]*(?:==|===)[^\n]*(?:["']admin["']|true|True)[^\n]*\b(?:or\s+True|\|\|\s*true)\b"""
        ),
        "hardcoded_skip_flag": re.compile(
            rf"""(?i)\b{skip_auth_key}\b\s*[:=]\s*(?:True|true|1|["']true["'])"""
        ),
        "client_service_role": re.compile(
            rf"\b{public_prefix}_[A-Z0-9_]*{priv_suffix}[A-Z0-9_]*\b"
        ),
        "cors_wildcard_origin": re.compile(
            r"""(?i)(?:Access-Control-Allow-Origin["']?\s*[:=,]\s*["']\*["']|allow_origins\s*=\s*\[\s*["']\*["']\s*\]|origin\s*:\s*["']\*["'])"""
        ),
        "cors_credentials_true": re.compile(
            r"""(?i)(?:Access-Control-Allow-Credentials["']?\s*[:=,]\s*["']?true["']?|allow_credentials\s*=\s*True|credentials\s*:\s*true)"""
        ),
        "cors_reflect_origin": re.compile(
            r"""(?i)Access-Control-Allow-Origin["']?\s*[:=,]\s*(?:req\.headers|request\.headers)"""
        ),
        "rls_disable": re.compile(
            r"(?i)\bDISABLE\s+ROW\s+LEVEL\s+SECURITY\b"
        ),
        "sql_policy_block": re.compile(
            r"(?is)\bCREATE\s+POLICY\b[\s\S]*?(?:;|$)"
        ),
        "sql_policy_action": re.compile(
            r"(?i)\bFOR\s+(INSERT|UPDATE|DELETE|ALL|SELECT)\b"
        ),
        "sql_permissive_clause": re.compile(
            r"(?is)\b(?:USING|WITH\s+CHECK)\s*\(\s*true\s*\)"
        ),
    }


def line_number_for_offset(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def truncate_snippet(line: str, limit: int = 120) -> str:
    clean = line.strip()
    if len(clean) <= limit:
        return clean
    return clean[: limit - 3] + "..."


def iter_target_files(target: Path, skip_dirs: Set[str]) -> Iterable[Path]:
    if target.is_file():
        if target.suffix.lower() in TARGET_EXTENSIONS:
            yield target
        return
    for item in sorted(target.rglob("*")):
        if not item.is_file():
            continue
        if item.suffix.lower() not in TARGET_EXTENSIONS:
            continue
        rel_parts = item.relative_to(target).parts[:-1]
        if any(part in skip_dirs for part in rel_parts):
            continue
        yield item


def scan_code_file(text: str, rel_path: str, rules: Dict[str, Pattern[str]]) -> List[AuthFinding]:
    findings: List[AuthFinding] = []
    lines = text.splitlines()
    seen: Set[Tuple[int, str]] = set()

    def add(severity: str, rule: str, line_no: int, message: str) -> None:
        key = (line_no, rule)
        if key in seen:
            return
        seen.add(key)
        snippet = truncate_snippet(lines[line_no - 1]) if 1 <= line_no <= len(lines) else ""
        findings.append(
            AuthFinding(
                severity=severity,
                rule=rule,
                path=rel_path,
                line=line_no,
                snippet=snippet,
                message=message,
            )
        )

    for line_no, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if stripped.startswith(("#", "//", "/*", "*")):
            continue

        if rules["jwt_verify_sig_false"].search(line) or rules["jwt_decode_verify_false"].search(line):
            add("CRITICAL", "JWT_VERIFY_DISABLED", line_no, "JWT signature verification is explicitly disabled.")
        elif rules["jwt_ignore_sig"].search(line):
            low = line.lower()
            if ("ignoresignature" in low or "ignore_signature" in low) and "true" in low:
                add("CRITICAL", "JWT_VERIFY_DISABLED", line_no, "JWT signature checking appears bypassed via ignore option.")
            elif "verifysignature" in low and "false" in low:
                add("CRITICAL", "JWT_VERIFY_DISABLED", line_no, "JWT signature checking appears disabled via verify option.")

        if rules["jwt_alg_none"].search(line):
            add("CRITICAL", "JWT_ALG_NONE", line_no, "JWT algorithm allows unsigned 'none' tokens.")

        if rules["jwt_client_decode"].search(line):
            add("MODERATE", "JWT_UNVERIFIED_DECODE", line_no, "JWT payload decoded without cryptographic signature verification.")

        if rules["hardcoded_admin_or_true"].search(line) or rules["hardcoded_skip_flag"].search(line):
            add("CRITICAL", "HARDCODED_AUTH_BYPASS", line_no, "Hardcoded auth bypass or always-true admin condition detected.")

        if rules["client_service_role"].search(line):
            add("CRITICAL", "CLIENT_SERVICE_ROLE_EXPOSURE", line_no, "Client-public prefix exposes a privileged service-role or secret key.")

    # Multi-line checks: jwt.decode without algorithms/verify guidance
    for match in rules["jwt_decode_call"].finditer(text):
        window = text[match.start() : match.start() + 260]
        if "verify_signature" in window and re.search(r"(?i)false", window):
            add("CRITICAL", "JWT_VERIFY_DISABLED", line_number_for_offset(text, match.start()), "jwt.decode call disables signature verification.")
        elif "options" not in window and "algorithms" not in window and "secret" not in window.lower():
            add("MODERATE", "JWT_MISSING_ALGORITHMS", line_number_for_offset(text, match.start()), "jwt.decode call omits explicit algorithm allowlist; review verification options.")

    # File-scoped CORS wildcard + credentials check
    wildcard_match = rules["cors_wildcard_origin"].search(text)
    creds_match = rules["cors_credentials_true"].search(text)
    reflect_match = rules["cors_reflect_origin"].search(text)
    if wildcard_match and creds_match:
        add(
            "CRITICAL",
            "CORS_WILDCARD_CREDENTIALS",
            line_number_for_offset(text, wildcard_match.start()),
            "CORS wildcard origin '*' combined with credentials enabled.",
        )
    elif reflect_match and creds_match:
        add(
            "MODERATE",
            "CORS_REFLECT_ORIGIN_CREDENTIALS",
            line_number_for_offset(text, reflect_match.start()),
            "Request Origin header appears reflected alongside credentials; verify strict allowlist.",
        )

    return findings


def scan_sql_file(text: str, rel_path: str, rules: Dict[str, Pattern[str]]) -> List[AuthFinding]:
    findings: List[AuthFinding] = []
    lines = text.splitlines()
    seen: Set[Tuple[int, str]] = set()

    def add(severity: str, rule: str, line_no: int, message: str) -> None:
        key = (line_no, rule)
        if key in seen:
            return
        seen.add(key)
        snippet = truncate_snippet(lines[line_no - 1]) if 1 <= line_no <= len(lines) else ""
        findings.append(
            AuthFinding(
                severity=severity,
                rule=rule,
                path=rel_path,
                line=line_no,
                snippet=snippet,
                message=message,
            )
        )

    for match in rules["rls_disable"].finditer(text):
        add(
            "MODERATE",
            "RLS_DISABLED_TABLE",
            line_number_for_offset(text, match.start()),
            "Row-Level Security is explicitly disabled on a table.",
        )

    for match in rules["sql_policy_block"].finditer(text):
        stmt = match.group(0)
        if not rules["sql_permissive_clause"].search(stmt):
            continue
        action_match = rules["sql_policy_action"].search(stmt)
        action = action_match.group(1).upper() if action_match else "ALL"
        line_no = line_number_for_offset(text, match.start())
        if action in ("INSERT", "UPDATE", "DELETE", "ALL"):
            add(
                "CRITICAL",
                "PERMISSIVE_RLS_WRITE_POLICY",
                line_no,
                f"Permissive RLS policy FOR {action} uses USING (true) or WITH CHECK (true).",
            )
        else:
            add(
                "MODERATE",
                "PERMISSIVE_RLS_SELECT_POLICY",
                line_no,
                "Permissive RLS policy FOR SELECT uses USING (true); confirm table is intentionally public.",
            )

    return findings


def format_text(payload: Dict[str, object]) -> str:
    lines = [
        f"Auth Boundary Review: {payload['target']}",
        f"Verdict: {payload['verdict']} | Mode: {'dry-run' if payload['dry_run'] else 'gate'}",
        f"Files scanned: {payload['files_scanned']} | CRITICAL: {payload['counts']['critical']} | MODERATE: {payload['counts']['moderate']} | MINOR: {payload['counts']['minor']}",
    ]
    findings = payload["findings"]
    if not findings:
        lines.append("Findings: none")
    else:
        for item in findings:
            lines.append(
                f"[{item['severity']}] {item['rule']} {item['path']}:{item['line']} - {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline deterministic authentication and authorization boundary reviewer."
    )
    parser.add_argument("target", help="File or directory path to review.")
    parser.add_argument("--dry-run", action="store_true", help="Report findings without failing exit code.")
    parser.add_argument("--format", choices=("json", "text"), default="text", help="Output format.")
    parser.add_argument("--ignore", default="", help="Comma-separated extra directory names to skip.")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"ERROR: Target path does not exist: {args.target}", file=sys.stderr)
        return 2

    skip_dirs = set(DEFAULT_SKIP_DIRS)
    for extra in args.ignore.split(","):
        cleaned = extra.strip()
        if cleaned:
            skip_dirs.add(cleaned)

    rules = build_rules()
    all_findings: List[AuthFinding] = []
    files_scanned = 0
    base = target.parent if target.is_file() else target

    for item in iter_target_files(target, skip_dirs):
        try:
            text = item.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        files_scanned += 1
        rel = item.relative_to(base).as_posix()
        ext = item.suffix.lower()
        if ext in SQL_EXTENSIONS:
            all_findings.extend(scan_sql_file(text, rel, rules))
        elif ext in CODE_EXTENSIONS:
            all_findings.extend(scan_code_file(text, rel, rules))

    crit = sum(1 for f in all_findings if f.severity == "CRITICAL")
    mod = sum(1 for f in all_findings if f.severity == "MODERATE")
    minor = sum(1 for f in all_findings if f.severity == "MINOR")
    verdict = "NEEDS-FIX" if all_findings else "FAIL-CLOSED"

    payload: Dict[str, object] = {
        "target": str(args.target),
        "dry_run": bool(args.dry_run),
        "verdict": verdict,
        "files_scanned": files_scanned,
        "counts": {
            "critical": crit,
            "moderate": mod,
            "minor": minor,
            "total": len(all_findings),
        },
        "findings": [asdict(f) for f in all_findings],
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(format_text(payload))

    if args.dry_run:
        return 0
    return 1 if crit > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
