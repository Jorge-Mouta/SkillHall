#!/usr/bin/env python3
"""Deterministic, offline, read-only repurposed content pack auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Supports Markdown and JSON derivative content packs, optionally paired with
`--source <file>` for numeric metric fidelity verification.

Checks:
  - Social thread post length <= --max-thread-chars (default 280) (MODERATE)
  - Newsletter subject line length <= --max-subject-chars (default 60) (MODERATE)
  - Banned placeholders: TBD, TODO, FIXME, [INSERT ...], [PLACEHOLDER], Lorem ipsum (CRITICAL)
  - Banned AI hype filler words/phrases (MODERATE)
  - Unverified numeric metrics (%, $, x) introduced in derivative vs --source (CRITICAL)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing file, or invalid JSON input
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

PLACEHOLDER_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bTBD\b", re.IGNORECASE), "TBD"),
    (re.compile(r"\bTODO\b", re.IGNORECASE), "TODO"),
    (re.compile(r"\bFIXME\b", re.IGNORECASE), "FIXME"),
    (re.compile(r"\[INSERT[^\]]*\]", re.IGNORECASE), "[INSERT ...]"),
    (re.compile(r"\[PLACEHOLDER[^\]]*\]", re.IGNORECASE), "[PLACEHOLDER]"),
    (re.compile(r"\blorem ipsum\b", re.IGNORECASE), "Lorem ipsum"),
)

HYPE_FILLER_TERMS: Tuple[str, ...] = (
    "delve",
    "unlock",
    "seamless",
    "supercharge",
    "revolutionize",
    "elevate",
    "game-changing",
    "next-generation",
    "effortlessly",
    "tapestry",
    "unleash",
    "cutting-edge",
    "paradigm shift",
    "synergy",
    "holistic",
    "leverage the power of",
)

HYPE_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(rf"(?i)\b{re.escape(term)}\b"), term) for term in HYPE_FILLER_TERMS
)

METRIC_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"(?<![A-Za-z0-9_.])\d+(?:,\d{3})*(?:\.\d+)?%"),
    re.compile(r"(?<![A-Za-z0-9_])\$\d+(?:,\d{3})*(?:\.\d+)?[KMBkmb]?\b"),
    re.compile(r"(?<![A-Za-z0-9_.])\d+(?:\.\d+)?[xX]\b"),
)

THREAD_HEADING_RE = re.compile(r"(?i)^#{1,4}\s+.*(thread|social|posts?)\b")
HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
SUBJECT_LINE_MD_RE = re.compile(
    r"(?i)^(?:\*\*|-\s*\*\*|#{1,4}\s*)?(?:newsletter\s+)?subject(?:\s+line)?(?:\*\*)?:\s*(.+?)\s*$"
)
LIST_ITEM_RE = re.compile(r"^(?:[-*]|\d+[.)]|\d+/\d+)\s+(.*)$")
POST_LABEL_RE = re.compile(r"(?i)^\*\*(?:post|tweet)\s*\d+(?:/\d+)?\s*:?\*\*\s*")
JSON_THREAD_KEYS = {"thread", "posts", "social_thread"}
JSON_SUBJECT_KEYS = {"subject", "subject_line", "email_subject"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}


@dataclass
class Finding:
    severity: str
    code: str
    location: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only repurposed content pack auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        help="Path to derivative Markdown (.md) or JSON (.json) content pack.",
    )
    parser.add_argument(
        "--source",
        default=None,
        help="Optional path to verified source file for numeric metric fidelity checks.",
    )
    parser.add_argument(
        "--max-thread-chars",
        type=int,
        default=280,
        help="Maximum allowed characters per social thread post (default: 280).",
    )
    parser.add_argument(
        "--max-subject-chars",
        type=int,
        default=60,
        help="Maximum allowed characters for newsletter subject lines (default: 60).",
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
    return parser.parse_args(argv)


def _normalize_metric(token: str) -> str:
    return token.strip().replace(",", "").lower()


def extract_metrics(text: str) -> List[Tuple[str, str]]:
    """Return list of (raw_token, normalized_token) in order of appearance."""
    results: List[Tuple[str, str]] = []
    for pat in METRIC_PATTERNS:
        for match in pat.finditer(text):
            raw = match.group(0)
            results.append((raw, _normalize_metric(raw)))
    return results


def _clean_subject(raw: str) -> str:
    val = raw.strip().strip("*").strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'", "`"):
        val = val[1:-1].strip()
    return val


def extract_markdown_items(
    text: str,
) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str]], List[Tuple[str, str]]]:
    """Return (text_chunks, thread_posts, subjects) as lists of (location, content)."""
    lines = text.splitlines()
    text_chunks: List[Tuple[str, str]] = []
    thread_posts: List[Tuple[str, str]] = []
    subjects: List[Tuple[str, str]] = []

    in_fence = False
    in_thread = False
    thread_level = 0
    post_buf: List[str] = []
    post_start = 0
    post_idx = 0

    def flush_post() -> None:
        nonlocal post_buf, post_idx
        joined = " ".join(part.strip() for part in post_buf if part.strip()).strip()
        post_buf = []
        if not joined:
            return
        joined = POST_LABEL_RE.sub("", joined).strip()
        if joined:
            post_idx += 1
            thread_posts.append((f"thread[{post_idx}] (line {post_start})", joined))

    for line_no, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        if stripped:
            text_chunks.append((f"line {line_no}", line))

        subj_match = SUBJECT_LINE_MD_RE.match(stripped)
        if subj_match:
            subj = _clean_subject(subj_match.group(1))
            if subj:
                subjects.append((f"subject (line {line_no})", subj))

        head_match = HEADING_RE.match(stripped)
        if head_match:
            level = len(head_match.group(1))
            title = head_match.group(2)
            if in_thread:
                flush_post()
                if level <= thread_level:
                    in_thread = False
                else:
                    # Subheading starts a new post slot inside the thread section
                    post_start = line_no
                    continue
            if THREAD_HEADING_RE.match(stripped):
                in_thread = True
                thread_level = level
                post_idx = 0
                post_start = line_no
            continue

        if in_thread:
            if stripped in ("---", "***", "___"):
                flush_post()
                continue
            item_match = LIST_ITEM_RE.match(stripped)
            if item_match:
                flush_post()
                post_start = line_no
                post_buf.append(item_match.group(1))
                continue
            if not stripped:
                if post_buf:
                    flush_post()
                continue
            if not post_buf:
                post_start = line_no
            post_buf.append(stripped)

    if in_thread:
        flush_post()

    return text_chunks, thread_posts, subjects


def extract_json_items(
    data: Any,
) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str]], List[Tuple[str, str]]]:
    """Recursively extract (text_chunks, thread_posts, subjects) from JSON pack."""
    text_chunks: List[Tuple[str, str]] = []
    thread_posts: List[Tuple[str, str]] = []
    subjects: List[Tuple[str, str]] = []

    def walk(node: Any, path: str, in_thread_list: bool = False) -> None:
        if isinstance(node, dict):
            for key, val in node.items():
                low = key.lower()
                child_path = f"{path}.{key}" if path else key
                if low in JSON_SUBJECT_KEYS and isinstance(val, str):
                    subj = val.strip()
                    if subj:
                        subjects.append((child_path, subj))
                    text_chunks.append((child_path, val))
                elif low in JSON_THREAD_KEYS and isinstance(val, list):
                    walk(val, child_path, in_thread_list=True)
                else:
                    walk(val, child_path, in_thread_list=False)
        elif isinstance(node, list):
            for idx, item in enumerate(node, start=1):
                child_path = f"{path}[{idx}]"
                if in_thread_list and isinstance(item, str):
                    cleaned = item.strip()
                    if cleaned:
                        thread_posts.append((child_path, cleaned))
                    text_chunks.append((child_path, item))
                elif in_thread_list and isinstance(item, dict) and isinstance(item.get("text"), str):
                    cleaned = item["text"].strip()
                    if cleaned:
                        thread_posts.append((child_path, cleaned))
                    walk(item, child_path, in_thread_list=False)
                else:
                    walk(item, child_path, in_thread_list=False)
        elif isinstance(node, str):
            if node.strip():
                text_chunks.append((path or "root", node))

    walk(data, "")
    return text_chunks, thread_posts, subjects


def audit_derivative(
    target_text: str,
    target_label: str,
    is_json: bool,
    source_text: Optional[str],
    max_thread_chars: int,
    max_subject_chars: int,
    dry_run: bool,
) -> Tuple[Optional[Dict[str, object]], Optional[str]]:
    if is_json:
        try:
            parsed = json.loads(target_text)
        except json.JSONDecodeError as exc:
            return None, f"invalid JSON in target file: {exc}"
        text_chunks, thread_posts, subjects = extract_json_items(parsed)
    else:
        text_chunks, thread_posts, subjects = extract_markdown_items(target_text)

    findings: List[Finding] = []

    for loc, content in thread_posts:
        length = len(content)
        if length > max_thread_chars:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="THREAD_POST_TOO_LONG",
                    location=loc,
                    message=(
                        f"Social thread post is {length} characters, exceeding "
                        f"limit of {max_thread_chars}."
                    ),
                    suggestion="Split into two focused posts or tighten phrasing without dropping caveats.",
                )
            )

    for loc, subj in subjects:
        length = len(subj)
        if length > max_subject_chars:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="SUBJECT_LINE_TOO_LONG",
                    location=loc,
                    message=(
                        f"Newsletter subject line is {length} characters, exceeding "
                        f"limit of {max_subject_chars}."
                    ),
                    suggestion="Front-load the core topic and trim filler words to fit <= 60 characters.",
                )
            )

    seen_unverified: Set[Tuple[str, str]] = set()
    source_metrics: Set[str] = set()
    if source_text is not None:
        source_metrics = {norm for _, norm in extract_metrics(source_text)}

    for loc, chunk in text_chunks:
        for pat, label in PLACEHOLDER_PATTERNS:
            if pat.search(chunk):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="PLACEHOLDER_STRING",
                        location=loc,
                        message=f"Placeholder token '{label}' found in derivative content.",
                        suggestion="Replace placeholder with verified source content or remove before publishing.",
                    )
                )

        for pat, term in HYPE_PATTERNS:
            if pat.search(chunk):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="HYPE_FILLER",
                        location=loc,
                        message=f"Banned AI hype filler term '{term}' found.",
                        suggestion="Replace with concrete, source-backed language.",
                    )
                )

        if source_text is not None:
            for raw_tok, norm_tok in extract_metrics(chunk):
                if norm_tok not in source_metrics:
                    dedupe_key = (loc, norm_tok)
                    if dedupe_key in seen_unverified:
                        continue
                    seen_unverified.add(dedupe_key)
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="UNVERIFIED_METRIC",
                            location=loc,
                            message=(
                                f"Metric '{raw_tok}' appears in derivative but does not "
                                f"appear in the verified source."
                            ),
                            suggestion="Remove the invented figure or mirror the exact metric from the source.",
                        )
                    )

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.location))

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

    report: Dict[str, object] = {
        "status": status,
        "dry_run": dry_run,
        "target": target_label,
        "format_detected": "json" if is_json else "markdown",
        "source_checked": source_text is not None,
        "limits": {
            "max_thread_chars": max_thread_chars,
            "max_subject_chars": max_subject_chars,
        },
        "summary": {
            "thread_posts_checked": len(thread_posts),
            "subject_lines_checked": len(subjects),
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }
    return report, None


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Repurposed Content Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Source checked: {report['source_checked']} | "
            f"Thread posts: {summary['thread_posts_checked']} | "
            f"Subjects: {summary['subject_lines_checked']}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    for item in report["findings"]:
        lines.append(
            f"{item['severity']} | {item['code']} | {item['location']} | {item['message']}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.max_thread_chars <= 0 or args.max_subject_chars <= 0:
        sys.stderr.write("error: character limits must be > 0\n")
        return 2

    target = Path(args.target)
    if not target.exists() or not target.is_file():
        sys.stderr.write(f"error: target file does not exist or is not a file: {args.target}\n")
        return 2
    try:
        target_text = target.read_text(encoding="utf-8")
    except OSError as exc:
        sys.stderr.write(f"error: unable to read target file: {exc}\n")
        return 2

    source_text: Optional[str] = None
    if args.source is not None:
        source_path = Path(args.source)
        if not source_path.exists() or not source_path.is_file():
            sys.stderr.write(f"error: source file does not exist or is not a file: {args.source}\n")
            return 2
        try:
            source_text = source_path.read_text(encoding="utf-8")
        except OSError as exc:
            sys.stderr.write(f"error: unable to read source file: {exc}\n")
            return 2

    is_json = target.suffix.lower() == ".json"
    report, err = audit_derivative(
        target_text=target_text,
        target_label=target.as_posix(),
        is_json=is_json,
        source_text=source_text,
        max_thread_chars=args.max_thread_chars,
        max_subject_chars=args.max_subject_chars,
        dry_run=args.dry_run,
    )
    if err is not None or report is None:
        sys.stderr.write(f"error: {err}\n")
        return 2

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
