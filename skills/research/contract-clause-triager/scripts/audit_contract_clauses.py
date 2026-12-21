#!/usr/bin/env python3
"""Deterministic, offline, read-only vendor contract clause triager.

Python 3.10+ stdlib only. Supports .txt, .md, and .docx (via zipfile + xml.etree.ElementTree).
Automated operational triage only; not legal advice.

Checks:
  - Unlimited / uncapped liability or indemnity phrasing (CRITICAL)
  - Unilateral terms modification without notice (CRITICAL)
  - Perpetual / irrevocable license to train models on customer data (CRITICAL)
  - Unfilled template blanks ([CLIENT NAME], TBD, ____) (CRITICAL)
  - Automatic renewal clauses (MODERATE)
  - Missing termination, governing law, confidentiality clauses (MODERATE, MSA/SaaS/NDA)
  - Missing DPA / data-breach notification terms (MODERATE, MSA/SaaS)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing target, or unreadable archive
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

LEGAL_DISCLAIMER = (
    "Automated operational triage only; not legal advice. "
    "Escalate findings to qualified legal counsel."
)
SUPPORTED_EXTENSIONS = {".txt", ".md", ".docx"}
IGNORED_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
MAX_DOCX_XML_BYTES = 10_000_000

CLAUSE_PATTERNS: Tuple[Tuple[str, str, re.Pattern[str], str, str], ...] = (
    (
        "CRITICAL",
        "UNLIMITED_LIABILITY",
        re.compile(
            r"\b(?:unlimited\s+liability|uncapped\s+(?:customer\s+)?liability|"
            r"liability\s+shall\s+not\s+be\s+limited|uncapped\s+indemnif\w*|"
            r"indemnif\w*\s+(?:without|with\s+no)\s+(?:limit|cap))\b",
            re.IGNORECASE,
        ),
        "Detected unlimited or uncapped liability/indemnity language.",
        "Escalate to qualified legal counsel to review mutual liability caps and narrow carve-outs.",
    ),
    (
        "CRITICAL",
        "UNILATERAL_MODIFICATION",
        re.compile(
            r"\b(?:modify|change|amend|update)\s+(?:these\s+terms|this\s+agreement|the\s+terms)"
            r"[^.\n]{0,60}(?:at\s+any\s+time[^.\n]{0,40}without\s+(?:prior\s+)?notice|"
            r"without\s+(?:prior\s+)?notice|unilaterally)\b",
            re.IGNORECASE,
        ),
        "Detected unilateral terms modification clause without prior notice.",
        "Escalate to counsel to evaluate advance notice periods and termination-for-objection rights.",
    ),
    (
        "CRITICAL",
        "BROAD_DATA_TRAINING_LICENSE",
        re.compile(
            r"\b(?:perpetual|irrevocable)[^.\n]{0,120}\b(?:train(?:ing)?\s+(?:models?|ai|ml|machine\s+learning|algorithms?)|"
            r"model\s+training)[^.\n]{0,100}\b(?:customer|client|confidential)\b|"
            r"\b(?:perpetual|irrevocable)[^.\n]{0,120}\b(?:customer|client|confidential)[^.\n]{0,80}"
            r"\b(?:train(?:ing)?|ai\s+models?|machine\s+learning)\b",
            re.IGNORECASE,
        ),
        "Detected broad perpetual/irrevocable license referencing model training on customer or confidential data.",
        "Escalate to qualified legal counsel and privacy reviewers before sharing confidential inputs.",
    ),
    (
        "MODERATE",
        "AUTO_RENEWAL",
        re.compile(
            r"\b(?:automatically\s+renew\w*|auto[- ]renew\w*|renew\w*\s+automatically)\b",
            re.IGNORECASE,
        ),
        "Detected automatic renewal clause; verify opt-out notice window and renewal price terms.",
        "Confirm cancellation notice lead time and track renewal date before execution.",
    ),
)

PLACEHOLDER_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\[(?:CLIENT|COMPANY|VENDOR|CUSTOMER|PROVIDER|PARTY|INSERT|EFFECTIVE\s+DATE|LEGAL\s+ENTITY|ADDRESS)[^\]]*\]", re.IGNORECASE),
    re.compile(r"\b(?:TBD|TODO|FIXME)\b"),
    re.compile(r"(?m)(?!^_{3,}\s*$)[^\n]*?_{4,}[^\n]*"),
)

MSA_SAAS_DETECT_RE = re.compile(
    r"\b(?:master\s+services?\s+agreement|software\s+as\s+a\s+service|\bsaas\b|"
    r"subscription\s+(?:term|services?|fees?)|order\s+form|service\s+level|customer\s+data)\b",
    re.IGNORECASE,
)
NDA_DETECT_RE = re.compile(
    r"\b(?:non[- ]disclosure\s+agreement|\bnda\b|mutual\s+confidentiality\s+agreement|"
    r"confidentiality\s+agreement)\b",
    re.IGNORECASE,
)

BASELINE_CHECKS: Tuple[Tuple[str, re.Pattern[str], Tuple[str, ...], str, str], ...] = (
    (
        "MISSING_TERMINATION_CLAUSE",
        re.compile(r"\b(?:termination|terminate\s+(?:this\s+agreement|for\s+cause|for\s+convenience)|material\s+breach)\b", re.IGNORECASE),
        ("msa", "saas", "nda"),
        "No termination or termination-for-cause clause detected.",
        "Confirm term expiration, breach cure period, and exit obligations with counsel.",
    ),
    (
        "MISSING_GOVERNING_LAW",
        re.compile(r"\b(?:governing\s+law|governed\s+by\s+the\s+laws?\s+of|jurisdiction|choice\s+of\s+law)\b", re.IGNORECASE),
        ("msa", "saas", "nda"),
        "No governing law or jurisdiction clause detected.",
        "Confirm applicable governing law and dispute venue with counsel.",
    ),
    (
        "MISSING_CONFIDENTIALITY",
        re.compile(
            r"\b(?:confidentiality|confidential\s+information|"
            r"(?:protect|maintain|preserve|keep|treat\s+as)\s+[^.\n]{0,20}\bconfidential|"
            r"non[- ]disclosure|proprietary\s+information)\b",
            re.IGNORECASE,
        ),
        ("msa", "saas", "nda"),
        "No confidentiality obligation clause detected.",
        "Verify mutual confidentiality protections and survival period with counsel.",
    ),
    (
        "MISSING_DATA_BREACH_NOTICE",
        re.compile(
            r"\b(?:data\s+breach|security\s+incident|breach\s+notif\w*|data\s+processing\s+(?:agreement|addendum)|\bdpa\b|"
            r"notify[^.\n]{0,40}\b(?:breach|incident|unauthorized\s+access))\b",
            re.IGNORECASE,
        ),
        ("msa", "saas"),
        "No DPA reference or data-breach notification clause detected in MSA/SaaS agreement.",
        "Check sibling DPA/security exhibits or ask counsel to confirm breach-notification window (e.g., 48-72h).",
    ),
)


@dataclass
class Finding:
    severity: str
    code: str
    file: str
    message: str
    evidence: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Offline non-legal-advice vendor contract clause triager (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Path to a .txt, .md, or .docx agreement file or directory.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report triage findings without failing exit code on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format (default: json).",
    )
    parser.add_argument(
        "--agreement-type",
        choices=("auto", "msa", "saas", "nda"),
        default="auto",
        help="Agreement type for baseline missing-clause checks (default: auto).",
    )
    return parser.parse_args(argv)


def _strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def extract_docx_text(path: Path) -> str:
    """Safely extract readable paragraph text from a .docx zip archive using stdlib XML."""
    parts: List[str] = []
    with zipfile.ZipFile(path, "r") as zf:
        names = sorted(
            name
            for name in zf.namelist()
            if name == "word/document.xml"
            or re.fullmatch(r"word/(?:header|footer)\d*\.xml", name)
        )
        if "word/document.xml" not in names:
            raise ValueError("DOCX archive is missing word/document.xml")

        for name in names:
            info = zf.getinfo(name)
            if info.file_size > MAX_DOCX_XML_BYTES:
                raise ValueError(f"XML member {name} exceeds safe size ceiling ({MAX_DOCX_XML_BYTES} bytes)")
            raw_xml = zf.read(name)
            root = ET.fromstring(raw_xml)
            for elem in root.iter():
                local = _strip_ns(elem.tag)
                if local == "p":
                    texts: List[str] = []
                    for child in elem.iter():
                        clocal = _strip_ns(child.tag)
                        if clocal == "t" and child.text:
                            texts.append(child.text)
                        elif clocal == "tab":
                            texts.append("\t")
                        elif clocal == "br":
                            texts.append("\n")
                    line = "".join(texts).strip()
                    if line:
                        parts.append(line)
    return "\n".join(parts)


def read_agreement_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        return extract_docx_text(path)
    return path.read_text(encoding="utf-8")


def _excerpt(text: str, start: int, end: int, radius: int = 45) -> str:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    snippet = re.sub(r"\s+", " ", text[lo:hi]).strip()
    if lo > 0:
        snippet = "..." + snippet
    if hi < len(text):
        snippet = snippet + "..."
    return snippet[:180]


def detect_agreement_type(text: str, requested: str) -> str:
    if requested != "auto":
        return requested
    if MSA_SAAS_DETECT_RE.search(text):
        return "saas" if re.search(r"\b(?:saas|software\s+as\s+a\s+service|subscription)\b", text, re.IGNORECASE) else "msa"
    if NDA_DETECT_RE.search(text):
        return "nda"
    return "msa"


def triage_text(rel_path: str, text: str, requested_type: str) -> Tuple[str, List[Finding]]:
    findings: List[Finding] = []
    detected_type = detect_agreement_type(text, requested_type)

    # 1. Clause regex checks
    for severity, code, pattern, message, suggestion in CLAUSE_PATTERNS:
        matches = list(pattern.finditer(text))
        if matches:
            first = matches[0]
            evidence = _excerpt(text, first.start(), first.end())
            if len(matches) > 1:
                message = f"{message} ({len(matches)} occurrences)"
            findings.append(
                Finding(
                    severity=severity,
                    code=code,
                    file=rel_path,
                    message=message,
                    evidence=evidence,
                    suggestion=suggestion,
                )
            )

    # 2. Template blanks / unfilled placeholders (CRITICAL)
    blank_hits: List[str] = []
    for pat in PLACEHOLDER_PATTERNS:
        for match in pat.finditer(text):
            val = re.sub(r"\s+", " ", match.group(0)).strip()
            if pat.pattern.startswith("(?m)") and not re.search(r"_{4,}", val):
                continue
            if pat.pattern.startswith("(?m)"):
                u_match = re.search(r"_{4,}", val)
                if u_match:
                    val = _excerpt(text, match.start() + u_match.start(), match.start() + u_match.end(), radius=20)
            if val not in blank_hits:
                blank_hits.append(val)
            if len(blank_hits) >= 5:
                break
        if len(blank_hits) >= 5:
            break
    if blank_hits:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="TEMPLATE_BLANK_OR_PLACEHOLDER",
                file=rel_path,
                message=f"Found {len(blank_hits)}+ unfilled template blank(s) or placeholder marker(s).",
                evidence="; ".join(blank_hits[:4]),
                suggestion="Complete or confirm all bracketed placeholders, TBD/TODO tags, and blank lines before review/signature.",
            )
        )

    # 3. Missing baseline clauses for detected/requested agreement type
    for code, pattern, applies_to, message, suggestion in BASELINE_CHECKS:
        if detected_type not in applies_to:
            continue
        if not pattern.search(text):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code=code,
                    file=rel_path,
                    message=message,
                    evidence=f"agreement_type={detected_type}; no matching clause found",
                    suggestion=suggestion,
                )
            )

    return detected_type, findings


def collect_target_files(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    files: List[Path] = []
    for item in sorted(target.rglob("*")):
        if item.is_dir():
            continue
        if any(part in IGNORED_DIRS for part in item.parts):
            continue
        if item.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append(item)
    return files


def audit_target(target_path: Path, dry_run: bool, agreement_type: str) -> Tuple[Dict[str, Any], bool]:
    base_dir = target_path.parent if target_path.is_file() else target_path
    files = collect_target_files(target_path)
    all_findings: List[Finding] = []
    parse_errors: List[str] = []
    detected_types: Dict[str, str] = {}

    for fpath in files:
        rel = fpath.relative_to(base_dir).as_posix()
        try:
            text = read_agreement_text(fpath)
        except (OSError, UnicodeDecodeError, zipfile.BadZipFile, ET.ParseError, ValueError) as exc:
            parse_errors.append(f"{rel}: {exc}")
            continue
        if not text.strip():
            parse_errors.append(f"{rel}: no extractable text found")
            continue
        dtype, f_items = triage_text(rel, text, agreement_type)
        detected_types[rel] = dtype
        all_findings.extend(f_items)

    all_findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.file))
    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in all_findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "escalate_to_counsel"
    elif all_findings:
        status = "needs_clarification"
    else:
        status = "no_flags_found"

    hard_error = len(files) > 0 and len(parse_errors) == len(files)
    exit_code = 2 if hard_error else (0 if (dry_run or counts["CRITICAL"] == 0) else 1)

    report = {
        "legal_disclaimer": LEGAL_DISCLAIMER,
        "status": status,
        "dry_run": dry_run,
        "target": target_path.as_posix(),
        "requested_agreement_type": agreement_type,
        "detected_agreement_types": detected_types,
        "summary": {
            "files_scanned": len(files),
            "parse_errors": len(parse_errors),
            "total_findings": len(all_findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "parse_errors": parse_errors,
        "findings": [asdict(item) for item in all_findings],
        "exit_code": exit_code,
    }
    return report, hard_error


def format_text_report(report: Dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        f"Contract Clause Triage: {report['target']}",
        f"Disclaimer: {report['legal_disclaimer']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | Parse errors: {summary['parse_errors']}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    if report["parse_errors"]:
        lines.append("")
        for err in report["parse_errors"]:
            lines.append(f"ERROR | {err}")
    if report["findings"]:
        lines.append("")
        for item in report["findings"]:
            lines.append(
                f"{item['severity']} | {item['code']} | {item['file']} | {item['message']}"
            )
            lines.append(f"  evidence: {item['evidence']}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target_path).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target_path}\n")
        return 2
    if target.is_file() and target.suffix.lower() not in SUPPORTED_EXTENSIONS:
        sys.stderr.write(
            f"error: unsupported file extension {target.suffix!r}; expected one of {sorted(SUPPORTED_EXTENSIONS)}\n"
        )
        return 2

    report, _ = audit_target(target, dry_run=args.dry_run, agreement_type=args.agreement_type)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
