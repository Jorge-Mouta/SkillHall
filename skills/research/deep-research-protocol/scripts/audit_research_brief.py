#!/usr/bin/env python3
"""Deterministic read-only auditor for Markdown research briefs.

Zero external dependencies (Python 3.10+ stdlib only). Offline, non-interactive.
Validates:
  1. Required brief sections (Queries, Sources, Extracted Specs, Anti-Patterns, Action Map)
  2. Minimum distinct cited sources (URLs and named primary standards)
  3. Quantitative/concrete spec token density inside Extracted Specs section
  4. Absence of unresolved placeholder / filler tokens

Exit codes:
  0 = PASS (zero CRITICAL findings) or --dry-run mode
  1 = FAIL (one or more CRITICAL findings)
  2 = Invalid CLI arguments or missing/unreadable file
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")

URL_RE = re.compile(r"https?://[^\s<>)\]]+", re.IGNORECASE)
STANDARD_RE = re.compile(
    r"\b(?:RFC|PEP|IEEE|ISO(?:/IEC)?|NIST\s+SP|WCAG|ECMA|OWASP|W3C)\s*[-:]?\s*(?=[A-Za-z0-9.-]*\d)[A-Za-z0-9]+(?:\.[A-Za-z0-9]+)*(?:-\d+)*",
    re.IGNORECASE,
)

QUANT_TOKEN_RE = re.compile(
    r"(?:"
    r"(?:>=|<=|≥|≤)\s*\d+(?:\.\d+)?(?::1|%|\s*(?:px|rem|em|ms|s|kb|mb|gb|hz|ch|vw|vh|deg|rps)\b)?"
    r"|\b\d+(?:\.\d+)?%"
    r"|\b\d+(?:\.\d+)?:1\b"
    r"|\b\d+(?:\.\d+)?\s*(?:px|rem|em|ms|s|kb|mb|gb|hz|ch|vw|vh|deg|rps)\b"
    r"|#[0-9a-fA-F]{3,8}\b"
    r"|\b(?:rgba?|hsla?|oklch)\s*\("
    r"|\bv\d+(?:\.\d+)*\b"
    r")",
    re.IGNORECASE,
)

PLACEHOLDER_PATTERNS: List[Tuple[str, str]] = [
    (r"\bTBD\b", "Unresolved placeholder token: TBD"),
    (r"\bTODO\b", "Unresolved placeholder token: TODO"),
    (r"(?i)\blorem ipsum\b", "Placeholder text: Lorem ipsum"),
    (r"(?i)\binsert citation\b", "Missing citation placeholder: insert citation"),
    (r"(?i)\[\s*(?:citation needed|add source|insert url|todo|tbd)\s*\]", "Bracketed unresolved placeholder"),
]

REQUIRED_SECTIONS: List[Tuple[str, str, List[str]]] = [
    ("queries", "MODERATE", ["queries", "sub-questions", "subquestions", "question decomposition", "decomposition"]),
    ("sources", "CRITICAL", ["sources", "references", "source ledger", "citations"]),
    ("extracted_specs", "CRITICAL", ["extracted specs", "findings", "specifications", "concrete specs", "specs"]),
    ("anti_patterns", "MODERATE", ["anti-patterns", "anti patterns", "antipatterns", "tradeoffs", "trade-offs"]),
    ("action_map", "MODERATE", ["action map", "verification", "action plan", "translation"]),
]


@dataclass
class Finding:
    check: str
    severity: str
    message: str
    line: Optional[int] = None


def parse_sections(lines: List[str]) -> List[Tuple[str, int, int]]:
    """Return list of (heading_title, start_line_idx_0, end_line_idx_0_exclusive).

    Ignores headings inside fenced code blocks.
    """
    headings: List[Tuple[str, int, int]] = []
    in_fence = False
    for idx, line in enumerate(lines):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING_RE.match(line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()
            headings.append((title, level, idx))

    sections: List[Tuple[str, int, int]] = []
    for pos, (title, level, start_idx) in enumerate(headings):
        end_idx = len(lines)
        for next_pos in range(pos + 1, len(headings)):
            _, next_level, next_idx = headings[next_pos]
            if next_level <= level:
                end_idx = next_idx
                break
        sections.append((title, start_idx, end_idx))
    return sections


def match_section(
    sections: List[Tuple[str, int, int]],
    aliases: List[str],
) -> Optional[Tuple[str, int, int]]:
    for title, start_idx, end_idx in sections:
        lowered = title.lower()
        for alias in aliases:
            if alias in lowered:
                return (title, start_idx, end_idx)
    return None


def strip_fenced_code_lines(lines: List[str]) -> List[str]:
    result: List[str] = []
    in_fence = False
    for line in lines:
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            result.append(line)
    return result


def normalize_url(raw: str) -> str:
    return raw.rstrip(".,;:!?`'\"/")


def count_distinct_sources(lines: List[str]) -> Tuple[int, List[str], List[str]]:
    """Count distinct URLs and named primary standards outside fenced code blocks.

    To avoid double-counting a line that pairs a primary standard ID with its URL,
    standard IDs on a line that already contains a URL are not counted separately.
    """
    prose_lines = strip_fenced_code_lines(lines)
    urls: Set[str] = set()
    standards: Set[str] = set()

    for line in prose_lines:
        line_urls = [normalize_url(u) for u in URL_RE.findall(line)]
        if line_urls:
            for u in line_urls:
                urls.add(u.lower())
        else:
            for std in STANDARD_RE.findall(line):
                cleaned = re.sub(r"\s+", " ", std).strip().upper()
                standards.add(cleaned)

    total = len(urls) + len(standards)
    return total, sorted(urls), sorted(standards)


def count_spec_tokens(lines: List[str]) -> Tuple[int, List[str]]:
    joined = "\n".join(lines)
    tokens = [m.group(0) for m in QUANT_TOKEN_RE.finditer(joined)]
    unique_sample: List[str] = []
    seen: Set[str] = set()
    for tok in tokens:
        key = tok.lower()
        if key not in seen:
            seen.add(key)
            unique_sample.append(tok)
    return len(tokens), unique_sample[:12]


def audit_brief_text(text: str, min_sources: int) -> Tuple[List[Finding], Dict[str, object]]:
    lines = text.splitlines()
    sections = parse_sections(lines)
    findings: List[Finding] = []

    sections_found: List[str] = []
    sections_missing: List[str] = []
    specs_slice: Optional[List[str]] = None
    sources_slice: Optional[List[str]] = None

    for key, severity, aliases in REQUIRED_SECTIONS:
        matched = match_section(sections, aliases)
        if matched is None:
            sections_missing.append(key)
            expected_label = " / ".join(aliases[:2])
            findings.append(
                Finding(
                    check="required_sections",
                    severity=severity,
                    message=f"Missing required section matching: {expected_label}",
                )
            )
        else:
            title, start_idx, end_idx = matched
            sections_found.append(key)
            if key == "extracted_specs":
                specs_slice = lines[start_idx + 1 : end_idx]
            elif key == "sources":
                sources_slice = lines[start_idx + 1 : end_idx]

    source_lines = sources_slice if sources_slice is not None else lines
    distinct_sources, url_list, std_list = count_distinct_sources(source_lines)
    if distinct_sources == 0:
        findings.append(
            Finding(
                check="sources",
                severity="CRITICAL",
                message="Zero distinct cited sources (URLs or named primary standards) found.",
            )
        )
    elif distinct_sources < min_sources:
        findings.append(
            Finding(
                check="sources",
                severity="MODERATE",
                message=(
                    f"Found {distinct_sources} distinct source(s), below --min-sources threshold of {min_sources}."
                ),
            )
        )

    spec_token_count = 0
    spec_token_sample: List[str] = []
    if specs_slice is not None:
        spec_token_count, spec_token_sample = count_spec_tokens(specs_slice)
        if spec_token_count == 0:
            findings.append(
                Finding(
                    check="spec_density",
                    severity="MODERATE",
                    message=(
                        "Extracted Specs section contains zero measurable/quantitative tokens "
                        "(e.g., px, rem, %, ms, :1, #hex, rgba, >=, <=, vX.Y)."
                    ),
                )
            )

    placeholder_count = 0
    for idx, line in enumerate(lines, start=1):
        for pattern, msg in PLACEHOLDER_PATTERNS:
            if re.search(pattern, line):
                placeholder_count += 1
                findings.append(
                    Finding(
                        check="placeholders",
                        severity="CRITICAL",
                        message=msg,
                        line=idx,
                    )
                )

    critical_count = sum(1 for f in findings if f.severity == "CRITICAL")
    moderate_count = sum(1 for f in findings if f.severity == "MODERATE")

    metrics: Dict[str, object] = {
        "sections_found": sections_found,
        "sections_missing": sections_missing,
        "distinct_sources": distinct_sources,
        "url_source_count": len(url_list),
        "standard_source_count": len(std_list),
        "spec_token_count": spec_token_count,
        "spec_token_sample": spec_token_sample,
        "placeholder_count": placeholder_count,
        "critical_count": critical_count,
        "moderate_count": moderate_count,
    }
    return findings, metrics


def emit_error(message: str, out_format: str) -> None:
    if out_format == "json":
        print(json.dumps({"status": "ERROR", "error": message}, indent=2))
    else:
        print(f"ERROR: {message}", file=sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Audit a Markdown research brief for sections, sources, spec density, and placeholders."
    )
    parser.add_argument("brief_path", help="Path to a Markdown research brief file")
    parser.add_argument(
        "--min-sources",
        type=int,
        default=3,
        help="Minimum number of distinct cited sources (default: 3)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without failing exit code on CRITICAL defects",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="text",
        help="Output format (default: text)",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.min_sources < 1:
        emit_error("--min-sources must be an integer >= 1.", args.format)
        return 2

    target = Path(args.brief_path)
    if not target.exists():
        emit_error(f"Brief file not found: {target}", args.format)
        return 2
    if not target.is_file():
        emit_error(f"Target path is not a regular file: {target}", args.format)
        return 2

    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        emit_error(f"Failed to read UTF-8 brief file {target}: {exc}", args.format)
        return 2

    findings, metrics = audit_brief_text(text, min_sources=args.min_sources)
    critical_count = int(metrics["critical_count"])  # type: ignore[arg-type]
    moderate_count = int(metrics["moderate_count"])  # type: ignore[arg-type]
    status = "PASS" if critical_count == 0 else "FAIL"

    if args.format == "json":
        payload = {
            "file": str(target),
            "status": status,
            "dry_run": bool(args.dry_run),
            "min_sources": args.min_sources,
            "metrics": metrics,
            "findings": [asdict(f) for f in findings],
        }
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"STATUS: {status} (critical={critical_count}, moderate={moderate_count}, "
            f"sources={metrics['distinct_sources']}, spec_tokens={metrics['spec_token_count']})"
        )
        for f in findings:
            loc = f" (line {f.line})" if f.line is not None else ""
            print(f"  [{f.severity}] [{f.check}]{loc}: {f.message}")

    if args.dry_run:
        return 0
    return 0 if critical_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
