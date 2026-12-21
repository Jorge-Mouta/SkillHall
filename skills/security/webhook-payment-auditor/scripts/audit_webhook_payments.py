#!/usr/bin/env python3
"""Deterministic, offline webhook & payment handler auditor (Python 3.10+ stdlib only).

Scans Python, JavaScript, and TypeScript files for high-signal webhook and
payment security defects:
  - Missing cryptographic signature verification in webhook handlers [CRITICAL]
  - Non-constant-time signature comparison (== / ===) [CRITICAL]
  - Parsed JSON body passed to HMAC / signature verification [MODERATE]
  - Missing replay timestamp tolerance check [MODERATE]
  - Floating-point currency arithmetic on amount/price/total [MODERATE]
  - Client-supplied req.body/request.json amount or price trusted in charges [CRITICAL]
  - Missing idempotency key / event deduplication handling [MODERATE]

Exit codes:
  0 = PASS (no CRITICAL findings) or --dry-run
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
from typing import Iterable, List, Optional, Set, Tuple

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
}

WEBHOOK_CONTEXT_RE = re.compile(
    r"""(?i)(?:webhook|stripe_hook|payment_hook|/hooks/|construct_event|constructEvent|svix-signature|stripe-signature|x-hub-signature)"""
)

HANDLER_MARKER_RE = re.compile(
    r"""(?i)(?:@(?:app|router|bp)\.(?:post|put|route)\b|\b(?:app|router|express)\.(?:post|put)\b|\bexport\s+(?:async\s+)?function\s+POST\b|\bdef\s+\w*(?:webhook|hook|stripe|payment_event|ipn)\w*\s*\(|\bfunction\s+\w*(?:webhook|hook|stripe|paymentEvent|ipn)\w*\s*\(|\b(?:req|request)\.(?:body|headers|get_data|json)\b)"""
)

SIG_VERIFY_RE = re.compile(
    r"""(?:construct_event|constructEvent|verify_header|verifyHeader|verify_signature|verifySignature|verifyWebhook|hmac\.new|hmac\.HMAC|createHmac|Webhook\.verify|svix\.verify)"""
)

CONSTANT_TIME_RE = re.compile(r"""\b(?:compare_digest|timingSafeEqual|constant_time_compare|secure_compare)\b""")

SIG_VAR_NAME = r"""(?:sig|signature|hmac|digest|mac|expected_sig|expectedSig|computed_sig|computedSig|received_sig|receivedSig|provided_sig|providedSig|webhook_sig|webhookSig|stripe_sig|stripeSig)"""

NAIVE_SIG_EQ_RE = re.compile(
    rf"""(?i)(?:\b[a-zA-Z0-9_]*{SIG_VAR_NAME}[a-zA-Z0-9_]*\b\s*(?:===|!==|==|!=)\s*[^\n;]+|[^\n;=!()]+\s*(?:===|!==|==|!=)\s*\b[a-zA-Z0-9_]*{SIG_VAR_NAME}[a-zA-Z0-9_]*\b)"""
)

SAFE_NONE_CHECK_RE = re.compile(
    r"""(?i)(?:===|!==|==|!=)\s*(?:None|null|undefined|""|''|True|False|true|false)\b|\b(?:None|null|undefined|""|''|True|False|true|false)\s*(?:===|!==|==|!=)"""
)

PARSED_BODY_IN_HMAC_RE = re.compile(
    r"""(?i)(?:construct_event|constructEvent|hmac\.new|hmac\.HMAC|createHmac|\.update)\s*\([^)\n]*(?:json\.dumps\s*\(|JSON\.stringify\s*\(|request\.get_json\s*\(|request\.json\b|req\.json\s*\(|req\.body\b)"""
)

RAW_BODY_HINT_RE = re.compile(
    r"""(?i)(?:raw_body|rawBody|get_data|request\.body\s*\(\)|await\s+req\.text\s*\(\)|await\s+request\.text\s*\(\)|express\.raw)"""
)

MANUAL_HMAC_RE = re.compile(r"""(?:hmac\.new|hmac\.HMAC|createHmac)""")

TIMESTAMP_TOLERANCE_RE = re.compile(
    r"""(?i)(?:tolerance|replay|skew|max_age|maxAge|timestamp_valid|time\.time\s*\(|Date\.now\s*\(|datetime\.now|t=)"""
)

DISABLED_TOLERANCE_RE = re.compile(
    r"""(?i)\btolerance\s*[:=]\s*(?:0|None|null|False|false)\b"""
)

MONEY_VAR = r"""(?:amount|price|total|subtotal|unit_amount|unitAmount|charge_amount|chargeAmount|refund_amount|refundAmount|tax|discount|fee|balance)"""

FLOAT_CALL_RE = re.compile(
    rf"""(?i)\b(?:float|parseFloat)\s*\([^)\n]*\b{MONEY_VAR}\b"""
)

FLOAT_ARITH_RE = re.compile(
    rf"""(?i)\b{MONEY_VAR}\b\s*(?:\*|/|\+=|-=|\*=|/=)\s*(?:\d*\.\d+)|\b\d*\.\d+\s*\*\s*\b{MONEY_VAR}\b"""
)

INT_FLOAT_CAST_RE = re.compile(
    rf"""(?i)\bint\s*\(\s*[^)\n]*\b{MONEY_VAR}\b\s*\*\s*100\b|\bMath\.floor\s*\(\s*[^)\n]*\b{MONEY_VAR}\b\s*\*\s*100\b"""
)

CHARGE_CREATE_RE = re.compile(
    r"""(?i)(?:PaymentIntent\.create|paymentIntents\.create|Charge\.create|charges\.create|checkout\.Session\.create|checkout\.sessions\.create|Refund\.create|refunds\.create|create_charge|createCharge|process_payment|processPayment|charge_customer|chargeCustomer)\s*\("""
)

DIRECT_CLIENT_AMOUNT_RE = re.compile(
    r"""(?i)(?:req\.body(?:\[["'](?:amount|price|total|unit_amount|unitAmount)["']\]|\.(?:amount|price|total|unit_amount|unitAmount))|request\.json(?:\.get\s*\(\s*["'](?:amount|price|total|unit_amount)["']|\[["'](?:amount|price|total|unit_amount)["']\]|\.(?:amount|price|total|unit_amount))|request\.get_json\s*\([^)]*\)\s*(?:\.get\s*\(\s*["'](?:amount|price|total|unit_amount)["']|\[["'](?:amount|price|total|unit_amount)["']\]))"""
)

TAINT_ASSIGN_RE = re.compile(
    r"""(?i)\b([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(?:req\.body|request\.json|request\.get_json\s*\([^)]*\))(?:\.(?:amount|price|total|unit_amount|unitAmount)|\.get\s*\(\s*["'](?:amount|price|total|unit_amount|unitAmount)["']|\[["'](?:amount|price|total|unit_amount|unitAmount)["']\])"""
)

TAINT_DESTRUCTURE_RE = re.compile(
    r"""(?i)(?:const|let|var)\s*\{[^}]*\b(amount|price|total|unit_amount|unitAmount)\b[^}]*\}\s*=\s*(?:req\.body|await\s+req\.json\s*\(\)|await\s+request\.json\s*\(\))"""
)

IDEMPOTENCY_RE = re.compile(
    r"""(?i)(?:idempotency|idempotency_key|idempotencyKey|Idempotency-Key|processed_events|processedEvents|event_exists|eventExists|dedup|mark_processed|markProcessed|seen_events|seenEvents)"""
)

PAYMENT_SIDE_EFFECT_RE = re.compile(
    r"""(?i)(?:payment_intent|charge\.|invoice\.|checkout\.session|customer\.subscription|fulfill|grant_access|grantAccess|credit_account|creditAccount|add_credits|addCredits|\.insert\(|\.update\(|\.create\()"""
)


@dataclass
class PaymentFinding:
    severity: str
    rule: str
    path: str
    line: int
    snippet: str
    message: str


def truncate_snippet(line: str, limit: int = 120) -> str:
    clean = line.strip()
    if len(clean) <= limit:
        return clean
    return clean[: limit - 3] + "..."


def is_comment_line(line: str, suffix: str) -> bool:
    stripped = line.lstrip()
    if not stripped:
        return True
    if suffix == ".py":
        return stripped.startswith("#")
    return stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*")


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


def collect_tainted_amount_vars(lines: List[str], suffix: str) -> Set[str]:
    tainted: Set[str] = set()
    for line in lines:
        if is_comment_line(line, suffix):
            continue
        for match in TAINT_ASSIGN_RE.finditer(line):
            tainted.add(match.group(1))
        for match in TAINT_DESTRUCTURE_RE.finditer(line):
            tainted.add(match.group(1))
    return tainted


def audit_file(file_path: Path, rel_path: str) -> List[PaymentFinding]:
    findings: List[PaymentFinding] = []
    suffix = file_path.suffix.lower()
    try:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return findings

    lines = text.splitlines()
    code_lines = [
        (idx + 1, ln) for idx, ln in enumerate(lines) if not is_comment_line(ln, suffix)
    ]
    code_text = "\n".join(ln for _, ln in code_lines)

    has_webhook_ctx = bool(WEBHOOK_CONTEXT_RE.search(code_text))
    has_handler = bool(HANDLER_MARKER_RE.search(code_text))
    has_sig_verify = bool(SIG_VERIFY_RE.search(code_text))
    has_manual_hmac = bool(MANUAL_HMAC_RE.search(code_text))
    has_charge_create = bool(CHARGE_CREATE_RE.search(code_text))
    has_idempotency = bool(IDEMPOTENCY_RE.search(code_text))
    tainted_vars = collect_tainted_amount_vars(lines, suffix)

    # 1. Missing signature verification in webhook handler
    if has_webhook_ctx and has_handler and not has_sig_verify:
        first_line = next(
            (ln_no for ln_no, ln in code_lines if WEBHOOK_CONTEXT_RE.search(ln) or HANDLER_MARKER_RE.search(ln)),
            1,
        )
        snippet = lines[first_line - 1] if 0 < first_line <= len(lines) else ""
        findings.append(
            PaymentFinding(
                severity="CRITICAL",
                rule="WEBHOOK_MISSING_SIGNATURE",
                path=rel_path,
                line=first_line,
                snippet=truncate_snippet(snippet),
                message="Webhook handler lacks cryptographic signature verification (HMAC or provider constructEvent/construct_event).",
            )
        )

    # 2. Missing replay timestamp tolerance on manual HMAC or explicitly disabled tolerance
    for ln_no, ln in code_lines:
        if DISABLED_TOLERANCE_RE.search(ln):
            findings.append(
                PaymentFinding(
                    severity="MODERATE",
                    rule="MISSING_REPLAY_TIMESTAMP",
                    path=rel_path,
                    line=ln_no,
                    snippet=truncate_snippet(ln),
                    message="Webhook replay timestamp tolerance is explicitly disabled.",
                )
            )
    if has_webhook_ctx and has_manual_hmac and not TIMESTAMP_TOLERANCE_RE.search(code_text):
        hmac_line = next(
            (ln_no for ln_no, ln in code_lines if MANUAL_HMAC_RE.search(ln)),
            1,
        )
        findings.append(
            PaymentFinding(
                severity="MODERATE",
                rule="MISSING_REPLAY_TIMESTAMP",
                path=rel_path,
                line=hmac_line,
                snippet=truncate_snippet(lines[hmac_line - 1]),
                message="Manual HMAC webhook verification lacks replay timestamp tolerance validation.",
            )
        )

    # 3. Line-level checks
    reported_client_lines: Set[int] = set()
    for idx, (ln_no, ln) in enumerate(code_lines):
        # Naive signature comparison (== / ===)
        if NAIVE_SIG_EQ_RE.search(ln) and not CONSTANT_TIME_RE.search(ln) and not SAFE_NONE_CHECK_RE.search(ln):
            findings.append(
                PaymentFinding(
                    severity="CRITICAL",
                    rule="NON_CONSTANT_TIME_SIG_COMPARE",
                    path=rel_path,
                    line=ln_no,
                    snippet=truncate_snippet(ln),
                    message="Signature digest compared with non-constant-time operator; use hmac.compare_digest or crypto.timingSafeEqual.",
                )
            )

        # Parsed JSON body passed to HMAC / construct_event
        if PARSED_BODY_IN_HMAC_RE.search(ln):
            is_raw_safe = bool(RAW_BODY_HINT_RE.search(ln))
            if not is_raw_safe:
                findings.append(
                    PaymentFinding(
                        severity="MODERATE",
                        rule="PARSED_BODY_IN_HMAC",
                        path=rel_path,
                        line=ln_no,
                        snippet=truncate_snippet(ln),
                        message="Parsed JSON body appears passed to HMAC/signature verification; pass exact raw request bytes instead.",
                    )
                )

        # Floating-point currency math
        if FLOAT_CALL_RE.search(ln) or FLOAT_ARITH_RE.search(ln) or INT_FLOAT_CAST_RE.search(ln):
            if "Decimal(" not in ln:
                findings.append(
                    PaymentFinding(
                        severity="MODERATE",
                        rule="FLOAT_CURRENCY_MATH",
                        path=rel_path,
                        line=ln_no,
                        snippet=truncate_snippet(ln),
                        message="Floating-point arithmetic or conversion detected on monetary value; use integer minor units or Decimal.",
                    )
                )

        # Client-supplied amount/price trusted in charge/payment creation
        if CHARGE_CREATE_RE.search(ln):
            window_slice = code_lines[idx : min(idx + 12, len(code_lines))]
            window_text = "\n".join(w_ln for _, w_ln in window_slice)
            flagged = False
            if DIRECT_CLIENT_AMOUNT_RE.search(window_text):
                findings.append(
                    PaymentFinding(
                        severity="CRITICAL",
                        rule="CLIENT_AMOUNT_TRUSTED",
                        path=rel_path,
                        line=ln_no,
                        snippet=truncate_snippet(ln),
                        message="Charge or payment creation trusts client-supplied amount/price from request body; compute totals server-side.",
                    )
                )
                reported_client_lines.add(ln_no)
                flagged = True
            if not flagged and tainted_vars:
                for var in sorted(tainted_vars):
                    use_pat = re.compile(rf"""(?i)\b(?:amount|price|unit_amount|unitAmount|total)\s*[:=]\s*{re.escape(var)}\b|\{{\s*[^}}]*\b{re.escape(var)}\b\s*[,}}]""")
                    if use_pat.search(window_text):
                        if ln_no not in reported_client_lines:
                            findings.append(
                                PaymentFinding(
                                    severity="CRITICAL",
                                    rule="CLIENT_AMOUNT_TRUSTED",
                                    path=rel_path,
                                    line=ln_no,
                                    snippet=truncate_snippet(ln),
                                    message=f"Payment creation passes client-controlled variable '{var}' as amount/price; derive price server-side.",
                                )
                            )
                            reported_client_lines.add(ln_no)
                            break

    # 4. Missing idempotency handling on webhook side effects or charge creation
    if (has_charge_create or (has_webhook_ctx and PAYMENT_SIDE_EFFECT_RE.search(code_text))) and not has_idempotency:
        anchor_line = next(
            (ln_no for ln_no, ln in code_lines if CHARGE_CREATE_RE.search(ln) or PAYMENT_SIDE_EFFECT_RE.search(ln)),
            1,
        )
        findings.append(
            PaymentFinding(
                severity="MODERATE",
                rule="MISSING_IDEMPOTENCY_KEY",
                path=rel_path,
                line=anchor_line,
                snippet=truncate_snippet(lines[anchor_line - 1]),
                message="Payment creation or webhook handler lacks idempotency key or event-ID deduplication for safe retries.",
            )
        )

    return findings


def render_text(report: dict) -> str:
    s = report["summary"]
    out = [
        f"Webhook & Payment Audit: {report['target']}",
        f"Verdict: {report['verdict']} | Dry-run: {report['dry_run']}",
        f"Files: {s['files_scanned']} | Critical: {s['critical']} | Moderate: {s['moderate']} | Minor: {s['minor']}",
    ]
    if not report["findings"]:
        out.append("No webhook or payment defects detected.")
        return "\n".join(out)
    out.append("")
    for f in report["findings"]:
        out.append(f"[{f['severity']}] {f['rule']} {f['path']}:{f['line']} - {f['message']}")
        if f["snippet"]:
            out.append(f"  {f['snippet']}")
    return "\n".join(out)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Deterministic offline auditor for payment and webhook handlers."
    )
    parser.add_argument("target", help="Target file or directory to scan.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without exiting non-zero on CRITICAL issues.",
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
    findings: List[PaymentFinding] = []
    for fpath in files:
        findings.extend(audit_file(fpath, rel_display(fpath, target)))

    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1

    verdict = "NEEDS-FIX" if (counts["CRITICAL"] > 0 or counts["MODERATE"] > 0) else "FAIL-CLOSED"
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
