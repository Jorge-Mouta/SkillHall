#!/usr/bin/env python3
"""Deterministic, offline, read-only changelog and release-notes auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Checks:
  - Valid SemVer headings `## [x.y.z] - YYYY-MM-DD` or `## [Unreleased]`
    (CRITICAL if zero valid release headings)
  - Invalid/missing ISO release date on versioned headings (MODERATE)
  - Duplicate version sections (CRITICAL)
  - Descending SemVer 2.0.0 ordering & Unreleased-first ordering (MODERATE)
  - Empty section headers / empty released versions (MODERATE)
  - Raw internal commit noise (`WIP`, `merge branch`, `fix typo`, etc.) (MODERATE)
  - Breaking changes missing migration guidance (MODERATE)
  - Placeholder strings (`TBD`, `TODO`, `FIXME`, `[INSERT ...]`, etc.) (CRITICAL)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing/non-file target
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

RELEASE_HEADING_RE = re.compile(
    r"^##\s+\[(?P<version>Unreleased|\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)\]"
    r"(?:\s*-\s*(?P<date>[^\s(]+))?.*$"
)
SUBSECTION_HEADING_RE = re.compile(r"^###\s+(.+?)\s*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

PLACEHOLDER_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bTBD\b", re.IGNORECASE), "TBD"),
    (re.compile(r"\bTODO\b", re.IGNORECASE), "TODO"),
    (re.compile(r"\bFIXME\b", re.IGNORECASE), "FIXME"),
    (re.compile(r"\bXXX\b"), "XXX"),
    (re.compile(r"\[INSERT[^\]]*\]", re.IGNORECASE), "[INSERT ...]"),
    (re.compile(r"\bYYYY-MM-DD\b"), "YYYY-MM-DD"),
    (re.compile(r"\blorem ipsum\b", re.IGNORECASE), "Lorem ipsum"),
)

COMMIT_NOISE_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bWIP\b", re.IGNORECASE), "WIP"),
    (re.compile(r"\bmerge branch\b", re.IGNORECASE), "merge branch"),
    (re.compile(r"\bmerge pull request\b", re.IGNORECASE), "merge pull request"),
    (re.compile(r"\bfix typo(?:s)?\b", re.IGNORECASE), "fix typo"),
    (re.compile(r"\bminor tweaks?\b", re.IGNORECASE), "minor tweak"),
    (re.compile(r"\btemp commit\b", re.IGNORECASE), "temp commit"),
    (re.compile(r"\boops\b", re.IGNORECASE), "oops"),
    (re.compile(r"\bbump ci\b", re.IGNORECASE), "bump ci"),
    (re.compile(r"\bsquash(?:ed)?\b", re.IGNORECASE), "squash"),
    (re.compile(r"\brebase(?:d)?\b", re.IGNORECASE), "rebase"),
    (re.compile(r"\blint fix(?:es)?\b", re.IGNORECASE), "lint fix"),
)

BREAKING_TRIGGER_RE = re.compile(
    r"(?i)(?:###\s+breaking\s+changes?|\bbreaking\s+change(?:s)?\b|\bbreaking\s*:)"
)

MIGRATION_GUIDANCE_RE = re.compile(
    r"(?i)(migrat\w*|upgrade\w*|replace\s+(?:with|by)|instead\s+of|action\s+required|"
    r"how\s+to\s+(?:update|switch|port)|deprecated\s+in\s+favor\s+of|before\s*:.*after\s*:)"
)

LINK_REF_RE = re.compile(r"^\[[^\]]+\]:\s+\S+")
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}


@dataclass
class Finding:
    severity: str
    code: str
    line: int
    section: str
    message: str
    suggestion: str


@dataclass
class ReleaseSection:
    version: str
    date: Optional[str]
    line: int
    lines: List[Tuple[int, str]]


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only Keep a Changelog / SemVer release notes auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        help="Path to CHANGELOG.md or release notes Markdown file.",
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


def _semver_key(version: str) -> Tuple[int, int, int, int, Tuple[Tuple[int, int, str], ...]]:
    """Convert SemVer 2.0.0 string to a comparable tuple."""
    core = version.split("+", 1)[0]
    if "-" in core:
        nums_part, pre_part = core.split("-", 1)
        is_release = 0
        pre_items: List[Tuple[int, int, str]] = []
        for token in pre_part.split("."):
            if token.isdigit():
                pre_items.append((0, int(token), ""))
            else:
                pre_items.append((1, 0, token))
        pre_tuple: Tuple[Tuple[int, int, str], ...] = tuple(pre_items)
    else:
        nums_part = core
        is_release = 1
        pre_tuple = ()
    major_s, minor_s, patch_s = nums_part.split(".")
    return (int(major_s), int(minor_s), int(patch_s), is_release, pre_tuple)


def _is_valid_iso_date(value: str) -> bool:
    if not DATE_RE.match(value):
        return False
    try:
        datetime.date.fromisoformat(value)
        return True
    except ValueError:
        return False


def _strip_code_fences(lines: Sequence[str]) -> List[Tuple[int, str, bool]]:
    """Return list of (1-based line_no, text, in_fence)."""
    out: List[Tuple[int, str, bool]] = []
    in_fence = False
    for idx, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            out.append((idx, line, True))
            continue
        out.append((idx, line, in_fence))
    return out


def _is_substantive(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if LINK_REF_RE.match(stripped):
        return False
    if stripped in ("---", "***", "___"):
        return False
    return True


def audit_changelog_text(text: str, target_label: str, dry_run: bool) -> Dict[str, object]:
    raw_lines = text.splitlines()
    annotated = _strip_code_fences(raw_lines)
    findings: List[Finding] = []
    sections: List[ReleaseSection] = []
    current: Optional[ReleaseSection] = None

    for line_no, line, in_fence in annotated:
        if not in_fence:
            match = RELEASE_HEADING_RE.match(line.strip())
            if match:
                current = ReleaseSection(
                    version=match.group("version"),
                    date=match.group("date"),
                    line=line_no,
                    lines=[],
                )
                sections.append(current)
                continue
        if current is not None:
            current.lines.append((line_no, line))

    # Global placeholder scan (outside code fences)
    for line_no, line, in_fence in annotated:
        if in_fence:
            continue
        for pat, label in PLACEHOLDER_PATTERNS:
            if pat.search(line):
                sec_name = _section_for_line(sections, line_no)
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="PLACEHOLDER_TEXT",
                        line=line_no,
                        section=sec_name,
                        message=f"Placeholder token '{label}' found in release notes.",
                        suggestion="Replace placeholder with verified release content or remove before publishing.",
                    )
                )
                break

    if not sections:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="NO_VALID_RELEASE_HEADING",
                line=1,
                section="document",
                message="No valid SemVer heading ('## [x.y.z] - YYYY-MM-DD') or '## [Unreleased]' found.",
                suggestion="Add release headings using Keep a Changelog format, e.g. '## [1.0.0] - 2026-01-15'.",
            )
        )

    seen_versions: Dict[str, int] = {}
    prev_version: Optional[str] = None
    seen_released = False
    unreleased_present = False

    for sec in sections:
        norm_key = sec.version.lower()
        if norm_key in seen_versions:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="DUPLICATE_VERSION_SECTION",
                    line=sec.line,
                    section=sec.version,
                    message=f"Duplicate heading for [{sec.version}] (first seen at line {seen_versions[norm_key]}).",
                    suggestion="Merge entries under a single heading for each version.",
                )
            )
        else:
            seen_versions[norm_key] = sec.line

        if norm_key == "unreleased":
            unreleased_present = True
            if seen_released:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="OUT_OF_ORDER_VERSION",
                        line=sec.line,
                        section=sec.version,
                        message="'## [Unreleased]' appears after a released version heading.",
                        suggestion="Move '## [Unreleased]' to the top of the changelog above all released versions.",
                    )
                )
        else:
            seen_released = True
            if sec.date is None or not _is_valid_iso_date(sec.date):
                if sec.date != "YYYY-MM-DD":
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="INVALID_RELEASE_DATE",
                            line=sec.line,
                            section=sec.version,
                            message=(
                                f"Release [{sec.version}] has missing or invalid ISO date: "
                                f"{sec.date!r}."
                            ),
                            suggestion="Use an ISO 8601 calendar date: '## [x.y.z] - YYYY-MM-DD'.",
                        )
                    )
            if prev_version is not None:
                if _semver_key(sec.version) > _semver_key(prev_version):
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="OUT_OF_ORDER_VERSION",
                            line=sec.line,
                            section=sec.version,
                            message=(
                                f"Version [{sec.version}] appears after older version [{prev_version}]."
                            ),
                            suggestion="Sort released versions in strict descending SemVer 2.0.0 order.",
                        )
                    )
            prev_version = sec.version

        _audit_section_body(sec, findings)

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.line, item.code))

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
        "target": target_label,
        "summary": {
            "versions_found": sum(1 for s in sections if s.version.lower() != "unreleased"),
            "unreleased_present": unreleased_present,
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }


def _section_for_line(sections: Sequence[ReleaseSection], line_no: int) -> str:
    chosen = "preamble"
    for sec in sections:
        if sec.line <= line_no:
            chosen = sec.version
        else:
            break
    return chosen


def _audit_section_body(sec: ReleaseSection, findings: List[Finding]) -> None:
    in_fence = False
    current_sub: Optional[Tuple[int, str, List[str]]] = None
    subsections: List[Tuple[int, str, List[str]]] = []
    any_substantive = False
    has_breaking = False
    breaking_line = sec.line
    body_text_parts: List[str] = []

    for line_no, line in sec.lines:
        stripped_left = line.lstrip()
        if stripped_left.startswith("```") or stripped_left.startswith("~~~"):
            in_fence = not in_fence
            any_substantive = True
            if current_sub is not None:
                current_sub[2].append(line)
            body_text_parts.append(line)
            continue

        if not in_fence:
            sub_match = SUBSECTION_HEADING_RE.match(line.strip())
            if sub_match:
                if current_sub is not None:
                    subsections.append(current_sub)
                title = sub_match.group(1)
                current_sub = (line_no, title, [])
                if BREAKING_TRIGGER_RE.search(line):
                    has_breaking = True
                    breaking_line = line_no
                continue

            for pat, label in COMMIT_NOISE_PATTERNS:
                if pat.search(line):
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="INTERNAL_COMMIT_NOISE",
                            line=line_no,
                            section=sec.version,
                            message=f"Raw internal commit noise '{label}' leaked into public release notes.",
                            suggestion="Rewrite into a user-facing outcome or remove if there is no external impact.",
                        )
                    )
                    break

            if BREAKING_TRIGGER_RE.search(line) and not has_breaking:
                has_breaking = True
                breaking_line = line_no

        if _is_substantive(line):
            any_substantive = True
            if current_sub is not None:
                current_sub[2].append(line)
        body_text_parts.append(line)

    if current_sub is not None:
        subsections.append(current_sub)

    for sub_line, sub_title, sub_items in subsections:
        if not sub_items:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="EMPTY_SECTION_HEADER",
                    line=sub_line,
                    section=sec.version,
                    message=f"Empty subsection header '### {sub_title}' contains no entries.",
                    suggestion="Remove the empty header or populate it with verified changes.",
                )
            )

    if sec.version.lower() != "unreleased" and not any_substantive and not subsections:
        findings.append(
            Finding(
                severity="MODERATE",
                code="EMPTY_SECTION_HEADER",
                line=sec.line,
                section=sec.version,
                message=f"Release heading '## [{sec.version}]' contains no entries.",
                suggestion="Add verified release items or remove the empty release heading.",
            )
        )

    if has_breaking:
        combined = "\n".join(body_text_parts)
        if not MIGRATION_GUIDANCE_RE.search(combined):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="BREAKING_MISSING_MIGRATION",
                    line=breaking_line,
                    section=sec.version,
                    message=f"Breaking change in [{sec.version}] lacks migration or upgrade guidance.",
                    suggestion="Add concrete migration steps stating what changed and the exact upgrade action.",
                )
            )


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Changelog Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Versions: {summary['versions_found']} | Unreleased: {summary['unreleased_present']}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    for item in report["findings"]:
        lines.append(
            f"{item['severity']} | {item['code']} | line {item['line']} [{item['section']}] | {item['message']}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target)
    if not target.exists() or not target.is_file():
        sys.stderr.write(f"error: target file does not exist or is not a file: {args.target}\n")
        return 2
    try:
        text = target.read_text(encoding="utf-8")
    except OSError as exc:
        sys.stderr.write(f"error: unable to read file: {exc}\n")
        return 2

    report = audit_changelog_text(text=text, target_label=target.as_posix(), dry_run=args.dry_run)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
