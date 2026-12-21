#!/usr/bin/env python3
"""Deterministic, offline secret leak scanner (Python 3.10+ stdlib only).

Scans files or directories for provider API keys, PEM private-key headers,
client-bundle service-role key exposure, committed dotenv/credential files,
hardcoded secret assignments, and high-entropy literal strings.

Always redacts matched secret values as `first4...last2` (or `*` for short values).

Exit codes:
  0 = CLEAN or --dry-run
  1 = One or more CRITICAL leaks found (without --dry-run)
  2 = Usage or I/O error
"""

from __future__ import annotations

import argparse
import json
import math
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
    ".tox",
}

BINARY_EXTENSIONS: Set[str] = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
    ".eot",
    ".pdf",
    ".zip",
    ".tar",
    ".gz",
    ".tgz",
    ".7z",
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".pyc",
    ".pyo",
    ".mp3",
    ".mp4",
    ".wav",
    ".mov",
    ".sqlite",
    ".db",
}

SAFE_ENV_SUFFIXES: Tuple[str, ...] = (
    ".example",
    ".sample",
    ".template",
    ".dist",
    ".defaults",
)

PLACEHOLDER_TOKENS: Tuple[str, ...] = (
    "redacted",
    "example",
    "placeholder",
    "your_",
    "your-",
    "changeme",
    "change_me",
    "replace_me",
    "replace-me",
    "dummy",
    "mock",
    "sample",
    "todo",
    "fixture",
    "test_only",
    "fake_",
    "xxxx",
    "****",
    "<",
    ">",
)

BENIGN_CONTEXT_KEYWORDS: Tuple[str, ...] = (
    "sha256",
    "sha512",
    "sha1",
    "md5",
    "integrity",
    "checksum",
    "digest",
    "commit",
    "revision",
    "etag",
    "uuid",
    "guid",
    "fingerprint",
    "xmlns",
    "data:image/",
    "data:font/",
)

UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
HEX_ONLY_RE = re.compile(r"^[0-9a-fA-F]+$")
URL_RE = re.compile(r"^https?://[^@/\s]+(?:/|$)")
QUOTED_LITERAL_RE = re.compile(r"""(["'])([^"'\r\n]{24,256})\1""")

# Build credential filenames and regex patterns from segments to avoid self-match false positives.
DOTENV_NAME = "." + "env"
SENSITIVE_FILENAMES: Set[str] = {
    "id_" + "rsa",
    "id_" + "ed25519",
    "id_" + "ecdsa",
    "id_" + "dsa",
    ".net" + "rc",
    ".npm" + "rc",
}


@dataclass
class LeakFinding:
    severity: str
    rule: str
    path: str
    line: int
    preview: str
    message: str


def redact_secret(value: str) -> str:
    """Redact secret values using first4...last2 (or asterisks for <= 8 chars)."""
    clean = value.strip()
    if len(clean) <= 8:
        return "*" * len(clean)
    return f"{clean[:4]}...{clean[-2:]}"


def shannon_entropy(text: str) -> float:
    """Compute Shannon entropy in bits per character."""
    if not text:
        return 0.0
    counts: Dict[str, int] = {}
    for ch in text:
        counts[ch] = counts.get(ch, 0) + 1
    length = len(text)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def is_placeholder(value: str) -> bool:
    low = value.lower()
    if not low.strip():
        return True
    if any(tok in low for tok in PLACEHOLDER_TOKENS):
        return True
    if len(set(low)) <= 2:
        return True
    return False


def is_mixed_entropy_candidate(value: str) -> bool:
    if any(ch.isspace() for ch in value):
        return False
    if UUID_RE.match(value):
        return False
    if URL_RE.match(value) and ":" not in value.split("://", 1)[1].split("/", 1)[0]:
        return False
    if value.startswith(("/", "./", "../")) and value.count("/") >= 2:
        return False
    if "\\b" in value or "\\s" in value or "\\d" in value or "\\w" in value:
        return False
    classes = sum(
        [
            any(ch.islower() for ch in value),
            any(ch.isupper() for ch in value),
            any(ch.isdigit() for ch in value),
            any(not ch.isalnum() for ch in value),
        ]
    )
    if HEX_ONLY_RE.match(value):
        return len(value) >= 32
    return classes >= 3


def compile_provider_rules() -> List[Tuple[str, str, Pattern[str], str]]:
    """Compile high-signal provider and structural secret regex rules."""
    stripe_prefix = r"(?:" + "sk" + "_" + "live" + "_|" + "sk" + "_" + "test" + "_|" + "rk" + "_" + "live" + "_)"
    gh_prefix = r"(?:" + "ghp" + "_|" + "gho" + "_|" + "ghu" + "_|" + "ghs" + "_|" + "ghr" + "_|" + "github" + "_pat_)"
    aws_prefix = r"(?:" + "AK" + "IA|" + "AS" + "IA)"
    google_prefix = "AI" + "za"
    slack_prefix = r"(?:" + "xox" + "b-|" + "xox" + "p-|" + "xox" + "a-|" + "xox" + "s-)"
    model_prefix = r"(?:" + "sk-" + "proj-|" + "sk-" + "ant-)"
    mail_prefix = "SG" + r"\."
    pem_header = "-----" + "BEGIN " + r"(?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?" + "PRIVATE" + " KEY-----"
    client_var = (
        r"\b(?:NEXT_PUBLIC|VITE|REACT_APP|PUBLIC|NUXT_PUBLIC|EXPO_PUBLIC)"
        r"_[A-Z0-9_]*(?:SERVICE_ROLE|SERVICE_KEY|SECRET_KEY|PRIVATE_KEY|JWT_SECRET|ADMIN_TOKEN|DATABASE_URL|DB_PASSWORD)[A-Z0-9_]*\b"
    )
    assign_key = (
        r"(?i)\b(?:password|passwd|secret|jwt_secret|api_key|apikey|access_token|"
        r"auth_token|client_secret|private_key|webhook_secret|service_role_key|signing_key)\b"
        r"\s*[:=]\s*[\"']([^\"'\r\n]{8,256})[\"']"
    )
    jwt_shape = r"\beyJ" + r"[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"

    return [
        ("CRITICAL", "PROVIDER_STRIPE_KEY", re.compile(rf"\b{stripe_prefix}[A-Za-z0-9]{{16,}}"), "Stripe-style secret key detected."),
        ("CRITICAL", "PROVIDER_GITHUB_TOKEN", re.compile(rf"\b{gh_prefix}[A-Za-z0-9_]{{20,}}"), "GitHub personal/app token detected."),
        ("CRITICAL", "PROVIDER_AWS_ACCESS_KEY", re.compile(rf"\b{aws_prefix}[0-9A-Z]{{16}}\b"), "AWS-style access key ID detected."),
        ("CRITICAL", "PROVIDER_GOOGLE_API_KEY", re.compile(rf"\b{google_prefix}[0-9A-Za-z_-]{{35}}\b"), "Google-style API key detected."),
        ("CRITICAL", "PROVIDER_SLACK_TOKEN", re.compile(rf"\b{slack_prefix}[A-Za-z0-9-]{{10,}}"), "Slack-style workspace token detected."),
        ("CRITICAL", "PROVIDER_MODEL_API_KEY", re.compile(rf"\b{model_prefix}[A-Za-z0-9_-]{{20,}}"), "Model-provider API key detected."),
        ("CRITICAL", "PROVIDER_SENDGRID_KEY", re.compile(rf"\b{mail_prefix}[A-Za-z0-9_-]{{16,}}\.[A-Za-z0-9_-]{{16,}}"), "SendGrid-style API key detected."),
        ("CRITICAL", "PEM_PRIVATE_KEY", re.compile(pem_header), "PEM private key header detected."),
        ("CRITICAL", "CLIENT_BUNDLE_SERVICE_KEY", re.compile(client_var), "Privileged secret or service-role key uses a client-public prefix."),
        ("CRITICAL", "HARDCODED_SECRET_ASSIGNMENT", re.compile(assign_key), "Hardcoded credential or signing secret assignment detected."),
        ("MODERATE", "JWT_LITERAL_TOKEN", re.compile(jwt_shape), "Hardcoded JWT-shaped token detected."),
    ]


def is_sensitive_filename(path: Path) -> Optional[str]:
    low = path.name.lower()
    if low == DOTENV_NAME:
        return "COMMITTED_DOTENV_FILE"
    if low.startswith(DOTENV_NAME + "."):
        if any(low.endswith(sfx) for sfx in SAFE_ENV_SUFFIXES):
            return None
        return "COMMITTED_DOTENV_FILE"
    if low in SENSITIVE_FILENAMES:
        return "COMMITTED_CREDENTIAL_FILE"
    return None


def iter_target_files(target: Path, skip_dirs: Set[str]) -> Iterable[Path]:
    if target.is_file():
        yield target
        return
    for item in sorted(target.rglob("*")):
        if not item.is_file():
            continue
        rel_parts = item.relative_to(target).parts[:-1]
        if any(part in skip_dirs for part in rel_parts):
            continue
        yield item


def scan_file(
    path: Path,
    rel_path: str,
    rules: List[Tuple[str, str, Pattern[str], str]],
    entropy_threshold: float,
    max_file_bytes: int,
) -> Tuple[List[LeakFinding], Optional[str]]:
    findings: List[LeakFinding] = []
    file_rule = is_sensitive_filename(path)
    if file_rule is not None:
        findings.append(
            LeakFinding(
                severity="CRITICAL",
                rule=file_rule,
                path=rel_path,
                line=1,
                preview=redact_secret(path.name),
                message=f"Sensitive credential file present in workspace: {path.name}.",
            )
        )

    if path.suffix.lower() in BINARY_EXTENSIONS:
        return findings, f"skipped-binary:{rel_path}"

    try:
        size = path.stat().st_size
    except OSError as exc:
        return findings, f"stat-error:{rel_path}:{exc}"

    if size > max_file_bytes:
        return findings, f"skipped-oversized:{rel_path}"

    try:
        raw = path.read_bytes()
    except OSError as exc:
        return findings, f"read-error:{rel_path}:{exc}"

    if b"\x00" in raw[:4096]:
        return findings, f"skipped-binary-content:{rel_path}"

    text = raw.decode("utf-8", errors="replace")
    seen_hits: Set[Tuple[int, str, str]] = set()

    for line_no, line in enumerate(text.splitlines(), start=1):
        low_line = line.lower()
        line_flagged_critical = False

        for severity, rule_id, pattern, msg in rules:
            for match in pattern.finditer(line):
                val = match.group(1) if match.groups() else match.group(0)
                if rule_id in ("HARDCODED_SECRET_ASSIGNMENT", "PROVIDER_STRIPE_KEY", "PROVIDER_GITHUB_TOKEN", "PROVIDER_AWS_ACCESS_KEY", "PROVIDER_GOOGLE_API_KEY", "PROVIDER_SLACK_TOKEN", "PROVIDER_MODEL_API_KEY", "PROVIDER_SENDGRID_KEY"):
                    if is_placeholder(val):
                        continue
                if rule_id == "HARDCODED_SECRET_ASSIGNMENT" and ("password" in low_line or "passwd" in low_line):
                    sev = "MODERATE"
                elif rule_id == "CLIENT_BUNDLE_SERVICE_KEY":
                    sev = severity
                elif rule_id == "JWT_LITERAL_TOKEN" and "service_role" in low_line:
                    sev = "CRITICAL"
                else:
                    sev = severity

                preview = redact_secret(val) if rule_id != "CLIENT_BUNDLE_SERVICE_KEY" else match.group(0)
                key = (line_no, rule_id, preview)
                if key in seen_hits:
                    continue
                seen_hits.add(key)
                if sev == "CRITICAL":
                    line_flagged_critical = True
                findings.append(
                    LeakFinding(
                        severity=sev,
                        rule=rule_id,
                        path=rel_path,
                        line=line_no,
                        preview=preview,
                        message=msg,
                    )
                )

        if line_flagged_critical or any(kw in low_line for kw in BENIGN_CONTEXT_KEYWORDS):
            continue

        for match in QUOTED_LITERAL_RE.finditer(line):
            candidate = match.group(2)
            if is_placeholder(candidate) or not is_mixed_entropy_candidate(candidate):
                continue
            entropy = shannon_entropy(candidate)
            if entropy >= entropy_threshold:
                preview = redact_secret(candidate)
                key = (line_no, "HIGH_ENTROPY_LITERAL", preview)
                if key in seen_hits:
                    continue
                seen_hits.add(key)
                findings.append(
                    LeakFinding(
                        severity="MODERATE",
                        rule="HIGH_ENTROPY_LITERAL",
                        path=rel_path,
                        line=line_no,
                        preview=preview,
                        message=f"High-entropy literal string detected (H={entropy:.2f} bits/char >= {entropy_threshold:.2f}).",
                    )
                )

    return findings, None


def format_text(payload: Dict[str, object]) -> str:
    lines = [
        f"Secret Leak Scan: {payload['target']}",
        f"Verdict: {payload['verdict']} | Mode: {'dry-run' if payload['dry_run'] else 'gate'}",
        f"Files scanned: {payload['files_scanned']} | CRITICAL: {payload['counts']['critical']} | MODERATE: {payload['counts']['moderate']} | MINOR: {payload['counts']['minor']}",
    ]
    findings = payload["findings"]
    if not findings:
        lines.append("Findings: none")
    else:
        for item in findings:
            lines.append(
                f"[{item['severity']}] {item['rule']} {item['path']}:{item['line']} preview={item['preview']} - {item['message']}"
            )
    if payload["skipped"]:
        lines.append(f"Skipped: {len(payload['skipped'])} file(s)")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline deterministic secret leak scanner with mandatory redaction."
    )
    parser.add_argument("target", help="File or directory path to scan.")
    parser.add_argument("--dry-run", action="store_true", help="Report findings without failing exit code.")
    parser.add_argument("--format", choices=("json", "text"), default="text", help="Output format.")
    parser.add_argument("--entropy-threshold", type=float, default=4.5, help="Shannon entropy threshold (default: 4.5).")
    parser.add_argument("--max-file-size-kb", type=int, default=1024, help="Maximum file size to scan in KiB (default: 1024).")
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

    rules = compile_provider_rules()
    all_findings: List[LeakFinding] = []
    skipped: List[str] = []
    files_scanned = 0
    max_file_bytes = max(1, args.max_file_size_kb) * 1024
    base = target.parent if target.is_file() else target

    for item in iter_target_files(target, skip_dirs):
        rel = item.relative_to(base).as_posix()
        file_findings, skip_note = scan_file(item, rel, rules, args.entropy_threshold, max_file_bytes)
        all_findings.extend(file_findings)
        if skip_note is not None:
            skipped.append(skip_note)
        else:
            files_scanned += 1

    crit = sum(1 for f in all_findings if f.severity == "CRITICAL")
    mod = sum(1 for f in all_findings if f.severity == "MODERATE")
    minor = sum(1 for f in all_findings if f.severity == "MINOR")
    verdict = "LEAK-DETECTED" if all_findings else "CLEAN"

    payload: Dict[str, object] = {
        "target": str(args.target),
        "dry_run": bool(args.dry_run),
        "entropy_threshold": args.entropy_threshold,
        "verdict": verdict,
        "files_scanned": files_scanned,
        "counts": {
            "critical": crit,
            "moderate": mod,
            "minor": minor,
            "total": len(all_findings),
        },
        "findings": [asdict(f) for f in all_findings],
        "skipped": skipped,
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
