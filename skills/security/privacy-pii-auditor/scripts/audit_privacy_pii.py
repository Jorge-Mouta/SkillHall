#!/usr/bin/env python3
"""Deterministic, offline privacy & PII exposure auditor (Python 3.10+ stdlib only).

Scans source files, JSON payloads, and log files (.py, .js, .jsx, .ts, .tsx,
.mjs, .cjs, .json, .log) for unredacted PII exposure:
  - Sensitive PII or credentials written to application logs [CRITICAL / MODERATE]
  - Sensitive PII or auth tokens placed in URL query strings [CRITICAL]
  - Auth tokens or PII written to localStorage / sessionStorage [MODERATE]
  - Raw email, US SSN, and Luhn-valid payment card PAN literals [CRITICAL / MODERATE]
  - Analytics track/identify calls forwarding raw PII fields [MODERATE]

All matched literal PII values are strictly redacted in output previews and snippets.

Exit codes:
  0 = CLEAN (no CRITICAL findings) or --dry-run
  1 = One or more CRITICAL findings detected (without --dry-run)
  2 = Usage or I/O error
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Set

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
    ".json",
    ".log",
}

DATA_LOG_EXTENSIONS: Set[str] = {".log", ".json"}
CODE_EXTENSIONS: Set[str] = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}

EMAIL_RE = re.compile(r"""\b([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})\b""")
SSN_RE = re.compile(r"""\b((?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4})\b""")
CARD_CANDIDATE_RE = re.compile(r"""(?<!\d)((?:\d[ -]?){12,18}\d)(?!\d)""")
PHONE_LITERAL_RE = re.compile(r"""(?<!\d)(?:\+?1[ .-])?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)""")

LOG_CALL_RE = re.compile(
    r"""(?i)\b(?:logger|logging|log|console)\.(?:debug|info|warn|warning|error|critical|exception|log|trace)\s*\(|\bprint\s*\("""
)

CRITICAL_LOG_TOKEN_CHECK_RE = re.compile(
    r"""(?i)(?:\b(?:ssn|social_security|socialSecurity|credit_card|creditCard|card_number|cardNumber|cvv|cvc|password|passwd|pwd|access_token|accessToken|refresh_token|refreshToken|auth_token|authToken|session_token|sessionToken|id_token|idToken)\b\s*[:=]|["'](?:ssn|social_security|socialSecurity|credit_card|creditCard|card_number|cardNumber|pan|cvv|cvc|password|passwd|pwd|access_token|accessToken|refresh_token|refreshToken|auth_token|authToken|session_token|sessionToken|id_token|idToken)["']\s*:|\{\s*[\w.]*\b(?:ssn|social_security|socialSecurity|credit_card|creditCard|card_number|cardNumber|pan|cvv|cvc|password|passwd|pwd|access_token|accessToken|refresh_token|refreshToken|auth_token|authToken|session_token|sessionToken|id_token|idToken)\b|,\s*(?:[\w.[\]"']*\.)?(?:ssn|social_security|socialSecurity|credit_card|creditCard|card_number|cardNumber|cvv|cvc|password|passwd|pwd|access_token|accessToken|refresh_token|refreshToken|auth_token|authToken|session_token|sessionToken|id_token|idToken)\b)"""
)

MODERATE_LOG_TOKEN_CHECK_RE = re.compile(
    r"""(?i)(?:\b(?:email|phone|phone_number|phoneNumber|address|street_address|streetAddress|home_address|homeAddress|dob|date_of_birth|dateOfBirth)\b\s*[:=]|["'](?:email|phone|phone_number|phoneNumber|address|street_address|streetAddress|home_address|homeAddress|dob|date_of_birth|dateOfBirth)["']\s*:|\{\s*[\w.]*\b(?:email|phone|phone_number|phoneNumber|address|street_address|streetAddress|home_address|homeAddress|dob|date_of_birth|dateOfBirth)\b|,\s*(?:[\w.[\]"']*\.)?(?:email|phone|phone_number|phoneNumber|address|street_address|streetAddress|home_address|homeAddress|dob|date_of_birth|dateOfBirth)\b)"""
)

QUERY_STRING_PII_RE = re.compile(
    r"""(?i)(?:[?&](?:email|ssn|social_security|password|passwd|pwd|token|access_token|refresh_token|auth_token|id_token|card_number|credit_card|cvv|pan|phone|phone_number|dob)=|URLSearchParams[^;\n]*\.(?:append|set)\s*\(\s*["'](?:email|ssn|password|token|access_token|refresh_token|auth_token|card_number|credit_card|cvv|phone|dob)["'])"""
)

URL_SEARCH_PARAMS_CALL_RE = re.compile(
    r"""(?i)\bparams\.(?:append|set)\s*\(\s*["'](?:email|ssn|password|token|access_token|refresh_token|auth_token|card_number|credit_card|cvv|phone|dob)["']"""
)

CLIENT_STORAGE_RE = re.compile(
    r"""(?i)\b(?:localStorage|sessionStorage)\.setItem\s*\(\s*["']([^"']+)["']"""
)

SENSITIVE_STORAGE_KEY_RE = re.compile(
    r"""(?i)(?:token|auth|jwt|session|ssn|social|credit|card|cvv|pan|password|passwd|email|phone|address|dob|pii|user_data|userData)"""
)

ANALYTICS_CALL_RE = re.compile(
    r"""(?i)\b(?:analytics\.track|analytics\.identify|mixpanel\.track|mixpanel\.people\.set|amplitude\.track|amplitude\.logEvent|posthog\.capture|posthog\.identify|segment\.track|segment\.identify|gtag|track|identify)\s*\("""
)

ANALYTICS_PII_FIELD_RE = re.compile(
    r"""(?i)(?:["']?(?:email|phone|phone_number|phoneNumber|address|street_address|streetAddress|full_name|fullName|ssn|credit_card|card_number|dob|date_of_birth|ip_address|ipAddress)["']?\s*[:=,)]|\.(?:email|phone|phone_number|phoneNumber|address|street_address|streetAddress|full_name|fullName|ssn|dob)\b)"""
)

PLACEHOLDER_EMAIL_PARTS = ("redacted", "***", "placeholder", "your_", "<", ">", "noreply")


@dataclass
class PrivacyFinding:
    severity: str
    rule: str
    path: str
    line: int
    preview: str
    message: str


def passes_luhn(digits: str) -> bool:
    if not digits.isdigit():
        return False
    length = len(digits)
    if length < 13 or length > 19:
        return False
    if len(set(digits)) == 1:
        return False
    valid_prefix = (
        digits[0] in ("3", "4", "5", "6")
        or (length >= 4 and 2221 <= int(digits[:4]) <= 2720)
    )
    if not valid_prefix:
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def redact_email(email: str) -> str:
    if "@" not in email:
        return "***@***"
    local, domain = email.split("@", 1)
    first = local[0] if local else "*"
    return f"{first}***@{domain}"


def redact_ssn(ssn: str) -> str:
    digits = re.sub(r"\D", "", ssn)
    last4 = digits[-4:] if len(digits) >= 4 else "****"
    return f"***-**-{last4}"


def redact_card(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    last4 = digits[-4:] if len(digits) >= 4 else "****"
    return f"****-****-****-{last4}"


def redact_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    last4 = digits[-4:] if len(digits) >= 4 else "****"
    return f"***-***-{last4}"


def redact_line(line: str, limit: int = 120) -> str:
    redacted = SSN_RE.sub(lambda m: redact_ssn(m.group(1)), line)

    def _card_sub(match: re.Match[str]) -> str:
        raw = match.group(1)
        digits = re.sub(r"\D", "", raw)
        if passes_luhn(digits):
            return redact_card(raw)
        return raw

    redacted = CARD_CANDIDATE_RE.sub(_card_sub, redacted)
    redacted = EMAIL_RE.sub(lambda m: redact_email(m.group(1)), redacted)
    redacted = PHONE_LITERAL_RE.sub(lambda m: redact_phone(m.group(0)), redacted)
    redacted = re.sub(
        r"""(?i)((?:password|passwd|pwd|access_token|refresh_token|auth_token|token)\s*[:=]\s*["'])([^"'\r\n]+)(["'])""",
        r"\1[REDACTED]\3",
        redacted,
    )
    redacted = re.sub(
        r"""(?i)([?&](?:password|passwd|pwd|token|access_token|refresh_token|auth_token)=)([^&\s"'\r\n]+)""",
        r"\1[REDACTED]",
        redacted,
    )
    clean = redacted.strip()
    if len(clean) <= limit:
        return clean
    return clean[: limit - 3] + "..."


def is_placeholder_email(email: str) -> bool:
    low = email.lower()
    return any(tok in low for tok in PLACEHOLDER_EMAIL_PARTS)


def is_comment_line(line: str, suffix: str) -> bool:
    stripped = line.lstrip()
    if not stripped:
        return True
    if suffix == ".py":
        return stripped.startswith("#")
    if suffix in CODE_EXTENSIONS:
        return stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*")
    return False


def iter_target_files(target: Path, skip_dirs: Set[str]) -> Iterable[Path]:
    if target.is_file():
        if target.suffix.lower() in TARGET_EXTENSIONS:
            yield target
        return
    for item in sorted(target.rglob("*")):
        if not item.is_file():
            continue
        if any(part in skip_dirs for part in item.relative_to(target).parts):
            continue
        if item.suffix.lower() in TARGET_EXTENSIONS:
            yield item


def rel_display(file_path: Path, target: Path) -> str:
    if target.is_file():
        return file_path.name
    try:
        return file_path.relative_to(target).as_posix()
    except ValueError:
        return file_path.as_posix()


def audit_file(file_path: Path, rel_path: str) -> List[PrivacyFinding]:
    findings: List[PrivacyFinding] = []
    suffix = file_path.suffix.lower()
    is_data_or_log = suffix in DATA_LOG_EXTENSIONS
    try:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return findings

    lines = text.splitlines()
    for ln_no, ln in enumerate(lines, start=1):
        if not ln.strip():
            continue
        if not is_data_or_log and is_comment_line(ln, suffix):
            continue

        # 1. Raw SSN literal (always CRITICAL)
        for m in SSN_RE.finditer(ln):
            masked = redact_ssn(m.group(1))
            findings.append(
                PrivacyFinding(
                    severity="CRITICAL",
                    rule="RAW_SSN_LITERAL",
                    path=rel_path,
                    line=ln_no,
                    preview=masked,
                    message="Unredacted US SSN-format identifier detected; redact and purge from outputs.",
                )
            )

        # 2. Luhn-valid payment card PAN (always CRITICAL)
        for m in CARD_CANDIDATE_RE.finditer(ln):
            raw = m.group(1)
            digits = re.sub(r"\D", "", raw)
            if passes_luhn(digits):
                masked = redact_card(raw)
                findings.append(
                    PrivacyFinding(
                        severity="CRITICAL",
                        rule="RAW_LUHN_CARD_PAN",
                        path=rel_path,
                        line=ln_no,
                        preview=masked,
                        message="Unredacted Luhn-valid payment card PAN detected; tokenize and redact immediately.",
                    )
                )

        # 3. Raw email literal (CRITICAL in logs/JSON, MODERATE in source)
        for m in EMAIL_RE.finditer(ln):
            email = m.group(1)
            if is_placeholder_email(email):
                continue
            masked = redact_email(email)
            sev = "CRITICAL" if is_data_or_log else "MODERATE"
            findings.append(
                PrivacyFinding(
                    severity=sev,
                    rule="RAW_EMAIL_LITERAL",
                    path=rel_path,
                    line=ln_no,
                    preview=masked,
                    message="Unredacted email address detected; replace with pseudonymous ID or redacted preview.",
                )
            )

        # Skip code-only checks on .log files except query strings
        if QUERY_STRING_PII_RE.search(ln) or (not is_data_or_log and URL_SEARCH_PARAMS_CALL_RE.search(ln)):
            findings.append(
                PrivacyFinding(
                    severity="CRITICAL",
                    rule="PII_IN_QUERY_STRING",
                    path=rel_path,
                    line=ln_no,
                    preview=redact_line(ln),
                    message="Sensitive PII or auth token placed in URL query string; move to headers or POST body.",
                )
            )

        if is_data_or_log:
            continue

        # 4. Logging sensitive PII fields
        if LOG_CALL_RE.search(ln):
            if CRITICAL_LOG_TOKEN_CHECK_RE.search(ln):
                findings.append(
                    PrivacyFinding(
                        severity="CRITICAL",
                        rule="PII_LOGGED_CRITICAL",
                        path=rel_path,
                        line=ln_no,
                        preview=redact_line(ln),
                        message="High-sensitivity PII or credential field logged; remove or redact before emitting logs.",
                    )
                )
            if MODERATE_LOG_TOKEN_CHECK_RE.search(ln):
                findings.append(
                    PrivacyFinding(
                        severity="MODERATE",
                        rule="PII_LOGGED_MODERATE",
                        path=rel_path,
                        line=ln_no,
                        preview=redact_line(ln),
                        message="Personal identifier field logged; prefer opaque correlation or user IDs.",
                    )
                )

        # 5. Client storage (localStorage / sessionStorage)
        storage_match = CLIENT_STORAGE_RE.search(ln)
        if storage_match:
            key_name = storage_match.group(1)
            if SENSITIVE_STORAGE_KEY_RE.search(key_name) or SENSITIVE_STORAGE_KEY_RE.search(ln[storage_match.end() :]):
                findings.append(
                    PrivacyFinding(
                        severity="MODERATE",
                        rule="PII_IN_CLIENT_STORAGE",
                        path=rel_path,
                        line=ln_no,
                        preview=redact_line(ln),
                        message=f"Sensitive auth or PII key '{key_name}' written to browser storage; use HttpOnly cookies or avoid persisting PII.",
                    )
                )

        # 6. Analytics track/identify forwarding raw PII
        if ANALYTICS_CALL_RE.search(ln):
            window = " ".join(lines[ln_no - 1 : min(ln_no + 4, len(lines))])
            # Exclude local helper definitions like `def track(` or `function track(`
            if not re.search(r"""(?i)\b(?:def|function)\s+(?:track|identify)\s*\(""", ln):
                if ANALYTICS_PII_FIELD_RE.search(window):
                    findings.append(
                        PrivacyFinding(
                            severity="MODERATE",
                            rule="ANALYTICS_RAW_PII",
                            path=rel_path,
                            line=ln_no,
                            preview=redact_line(ln),
                            message="Analytics call appears to pass raw PII field; substitute an opaque pseudonymous identifier.",
                        )
                    )

    return findings


def render_text(report: dict) -> str:
    s = report["summary"]
    out = [
        f"Privacy & PII Audit: {report['target']}",
        f"Verdict: {report['verdict']} | Dry-run: {report['dry_run']}",
        f"Files: {s['files_scanned']} | Critical: {s['critical']} | Moderate: {s['moderate']} | Minor: {s['minor']}",
    ]
    if not report["findings"]:
        out.append("No PII exposures detected.")
        return "\n".join(out)
    out.append("")
    for f in report["findings"]:
        out.append(f"[{f['severity']}] {f['rule']} {f['path']}:{f['line']} - {f['message']}")
        if f["preview"]:
            out.append(f"  preview: {f['preview']}")
    return "\n".join(out)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Deterministic offline auditor for unredacted PII exposure (always redacts output)."
    )
    parser.add_argument("target", help="Target file or directory to scan.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report redacted findings without exiting non-zero on CRITICAL issues.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="text",
        help="Output format (json or text).",
    )
    parser.add_argument(
        "--ignore",
        default="",
        help="Comma-separated directory names to skip in addition to defaults.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    target = Path(args.target)
    if not target.exists():
        print(f"Error: target path does not exist: {target}", file=sys.stderr)
        return 2

    skip_dirs = set(DEFAULT_SKIP_DIRS)
    if args.ignore:
        for entry in args.ignore.split(","):
            name = entry.strip()
            if name:
                skip_dirs.add(name)

    files = list(iter_target_files(target, skip_dirs))
    findings: List[PrivacyFinding] = []
    for fpath in files:
        findings.extend(audit_file(fpath, rel_display(fpath, target)))

    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1

    verdict = "PII-EXPOSED" if (counts["CRITICAL"] > 0 or counts["MODERATE"] > 0) else "CLEAN"
    report = {
        "target": str(target),
        "dry_run": bool(args.dry_run),
        "verdict": verdict,
        "summary": {
            "files_scanned": len(files),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(f) for f in findings],
    }

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))

    if counts["CRITICAL"] > 0 and not args.dry_run:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
