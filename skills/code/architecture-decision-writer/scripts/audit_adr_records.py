#!/usr/bin/env python3
"""Deterministic, offline, read-only Architecture Decision Record (ADR) auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Checks every target Markdown ADR file (or *.md in a directory, excluding index/readme):
  - Top-level ADR title heading (MINOR)
  - Filename matches NNNN-kebab-case.md convention (MINOR)
  - Required Status field/section (CRITICAL if missing; MODERATE if invalid value)
  - Decision date in YYYY-MM-DD format (MODERATE if missing)
  - Superseding link/reference when Status is Superseded (CRITICAL if missing)
  - Required Context section, non-empty (CRITICAL)
  - Required Decision section, non-empty (CRITICAL)
  - Required Alternatives Considered / Rejected Alternatives section, >= 2 items (MODERATE)
  - Required Consequences / Trade-offs section, non-empty (MODERATE)
  - Required Explicit Constraints / Invariants section with imperative rules (MODERATE)
  - Placeholder tokens (TBD/TODO/FIXME/lorem ipsum/[fill in]/<placeholder>)
    (CRITICAL inside Accepted ADR; MODERATE otherwise)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing/unreadable target
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
SKIP_DIR_FILENAMES = {"readme.md", "index.md"}
ADR_FILENAME_RE = re.compile(r"^\d{3,5}-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")

VALID_STATUSES = {
    "draft",
    "proposed",
    "accepted",
    "deprecated",
    "superseded",
    "rejected",
}

DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
STATUS_META_RE = re.compile(
    r"(?im)^[-*]?\s*\*{0,2}status\*{0,2}\s*:\s*\*{0,2}\s*([A-Za-z][A-Za-z _-]*)"
)
DATE_META_RE = re.compile(r"(?im)^[-*]?\s*\*{0,2}date\*{0,2}\s*:\s*([^\n]+)")
SUPERSEDED_BY_RE = re.compile(
    r"(?i)(?:superseded\s+by|replaced\s+by)\s*[:\-]?\s*\*?\*?\s*(?!none\b|n/a\b|tbd\b|todo\b)"
    r"(\[[^\]]+\]\([^)]+\)|adr[-\s]?\d+|\d{3,5}-[a-z0-9-]+)"
)
PLACEHOLDER_RE = re.compile(
    r"(?i)\b(TBD|TODO|FIXME|lorem ipsum)\b|<placeholder>|<fill\s+in>|\[fill\s+in\]|\[TBD\]"
)
IMPERATIVE_RULE_RE = re.compile(
    r"(?im)^[-*\d.]+\s*(?:\*{0,2})(never|must\s+not|must|always|forbidden|do\s+not|shall\s+not|shall)\b"
)
OPTION_HEADING_RE = re.compile(r"(?im)^#{3,4}\s+(?:option|alternative|\d+[.)]|[^\n]+)")
OPTION_BULLET_RE = re.compile(
    r"(?im)^[-*\d.]+\s*(?:\*{0,2})(?:option|alternative|[a-z0-9][^\n]{2,80}\((?:selected|rejected)\))"
)

SECTION_PATTERNS: Dict[str, re.Pattern[str]] = {
    "status": re.compile(r"(?im)^#{2,3}\s+status\b"),
    "context": re.compile(r"(?im)^#{2,3}\s+(context|problem|background|drivers)\b"),
    "decision": re.compile(r"(?im)^#{2,3}\s+(decision|decision\s+outcome|chosen\s+option)\b"),
    "alternatives": re.compile(
        r"(?im)^#{2,3}\s+(rejected\s+alternatives|alternatives(?:\s+considered)?|options(?:\s+considered)?|considered\s+options)\b"
    ),
    "consequences": re.compile(
        r"(?im)^#{2,3}\s+(consequences|trade[\s-]?offs|consequences\s+and\s+trade[\s-]?offs|impact)\b"
    ),
    "constraints": re.compile(
        r"(?im)^#{2,3}\s+(explicit\s+constraints|constraints|invariants|boundary\s+constraints|never\s+do|guardrails)\b"
    ),
}


@dataclass
class Finding:
    severity: str
    code: str
    file: str
    message: str
    suggestion: str
    evidence: List[str] = field(default_factory=list)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only ADR Markdown auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        help="Path to an ADR Markdown file or directory containing ADR .md files.",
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
        help="Output format (default: json).",
    )
    return parser.parse_args(argv)


def extract_section(text: str, heading_re: re.Pattern[str]) -> Tuple[bool, str]:
    match = heading_re.search(text)
    if not match:
        return False, ""
    after = text[match.end() :]
    next_h2 = re.search(r"(?m)^#{1,2}\s+", after)
    body = after[: next_h2.start()] if next_h2 else after
    return True, body.strip()


def extract_status(text: str) -> Tuple[bool, str]:
    meta_match = STATUS_META_RE.search(text)
    if meta_match:
        raw = meta_match.group(1).strip().strip("*").strip()
        first_word = raw.split()[0].lower() if raw else ""
        return True, first_word
    found, sec = extract_section(text, SECTION_PATTERNS["status"])
    if found and sec:
        first_line = sec.splitlines()[0].strip().strip("-*").strip()
        first_word = first_line.split()[0].lower() if first_line else ""
        return True, first_word
    return found, ""


def audit_single_adr(path: Path) -> List[Finding]:
    findings: List[Finding] = []
    fname = path.name
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNREADABLE_ADR",
                file=fname,
                message=f"Could not read ADR as UTF-8: {exc}",
                suggestion="Save file as UTF-8 without BOM.",
            )
        )
        return findings

    if not ADR_FILENAME_RE.match(fname):
        findings.append(
            Finding(
                severity="MINOR",
                code="ADR_FILENAME_CONVENTION",
                file=fname,
                message="ADR filename does not match `NNNN-kebab-title.md` convention.",
                suggestion="Rename using a zero-padded numeric prefix and kebab-case slug.",
            )
        )

    if not re.search(r"(?m)^#\s+\S+", text):
        findings.append(
            Finding(
                severity="MINOR",
                code="MISSING_TITLE_HEADING",
                file=fname,
                message="ADR is missing a top-level `# Title` heading.",
                suggestion="Add `# ADR-NNNN: <Short Decision Title>` at the top.",
            )
        )

    has_status, status_val = extract_status(text)
    is_accepted = status_val == "accepted"
    if not has_status or not status_val:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_STATUS",
                file=fname,
                message="ADR is missing a Status field or section.",
                suggestion="Add `- **Status:** Proposed | Accepted | Deprecated | Superseded | Rejected`.",
            )
        )
    elif status_val not in VALID_STATUSES:
        findings.append(
            Finding(
                severity="MODERATE",
                code="INVALID_STATUS",
                file=fname,
                message=f"Unrecognized ADR status value: `{status_val}`.",
                suggestion="Use one of: Draft, Proposed, Accepted, Deprecated, Superseded, Rejected.",
                evidence=[status_val],
            )
        )

    date_meta = DATE_META_RE.search(text)
    has_date = bool((date_meta and DATE_RE.search(date_meta.group(1))) or DATE_RE.search(text[:600]))
    if not has_date:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_DECISION_DATE",
                file=fname,
                message="ADR is missing an ISO decision date (`YYYY-MM-DD`).",
                suggestion="Add `- **Date:** YYYY-MM-DD` to the ADR metadata header.",
            )
        )

    if status_val == "superseded" and not SUPERSEDED_BY_RE.search(text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_SUPERSEDING_LINK",
                file=fname,
                message="Superseded ADR does not reference the replacing ADR.",
                suggestion="Add `Superseded by: [ADR-NNNN](NNNN-new-title.md)` so readers avoid stale rules.",
            )
        )

    # Required content sections
    for key, code, sev, label in (
        ("context", "MISSING_CONTEXT", "CRITICAL", "Context"),
        ("decision", "MISSING_DECISION", "CRITICAL", "Decision"),
        ("alternatives", "MISSING_ALTERNATIVES", "MODERATE", "Alternatives Considered"),
        ("consequences", "MISSING_CONSEQUENCES", "MODERATE", "Consequences / Trade-offs"),
        ("constraints", "MISSING_CONSTRAINTS", "MODERATE", "Explicit Constraints / Invariants"),
    ):
        found, body = extract_section(text, SECTION_PATTERNS[key])
        if not found:
            findings.append(
                Finding(
                    severity=sev,
                    code=code,
                    file=fname,
                    message=f"ADR is missing required `{label}` section.",
                    suggestion=f"Add a `## {label}` section.",
                )
            )
        elif not body:
            findings.append(
                Finding(
                    severity=sev,
                    code=f"EMPTY_{key.upper()}",
                    file=fname,
                    message=f"Required `{label}` section is empty.",
                    suggestion=f"Populate `## {label}` with concrete decision content.",
                )
            )
        elif key == "alternatives":
            opt_count = len(OPTION_HEADING_RE.findall(body)) + len(OPTION_BULLET_RE.findall(body))
            if opt_count < 2:
                # Fallback: count top-level list items
                bullet_count = len(re.findall(r"(?m)^[-*\d.]+\s+\S+", body))
                if bullet_count < 2:
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="INSUFFICIENT_ALTERNATIVES",
                            file=fname,
                            message="Alternatives Considered documents fewer than two options.",
                            suggestion="Document at least two evaluated options with rejection reasons.",
                        )
                    )
        elif key == "constraints":
            if not IMPERATIVE_RULE_RE.search(body):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="NON_IMPERATIVE_CONSTRAINTS",
                        file=fname,
                        message="Explicit Constraints section lacks imperative rules (`MUST`, `NEVER`, `MUST NOT`).",
                        suggestion="Rewrite rules as crisp, testable boundaries (e.g., `- NEVER import infra/ from domain/`).",
                    )
                )

    for idx, line in enumerate(text.splitlines(), start=1):
        if PLACEHOLDER_RE.search(line):
            sev = "CRITICAL" if is_accepted else "MODERATE"
            findings.append(
                Finding(
                    severity=sev,
                    code="PLACEHOLDER_TEXT",
                    file=fname,
                    message=(
                        f"Placeholder marker found at line {idx}"
                        + (" inside an Accepted ADR." if is_accepted else ".")
                    ),
                    suggestion="Replace placeholder with real rationale/constraints or revert status to Draft.",
                    evidence=[f"line:{idx}: {line.strip()[:90]}"],
                )
            )

    return findings


def collect_adr_files(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    return sorted(
        p for p in target.glob("*.md") if p.is_file() and p.name.lower() not in SKIP_DIR_FILENAMES
    )


def build_report(
    target: Path, files: List[Path], findings: List[Finding], dry_run: bool
) -> Dict[str, object]:
    findings_sorted = sorted(
        findings, key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.file, f.code)
    )
    counts = {"critical": 0, "moderate": 0, "minor": 0}
    for f in findings_sorted:
        key = f.severity.lower()
        if key in counts:
            counts[key] += 1

    if counts["critical"] > 0:
        verdict = "BLOCKED"
    elif counts["moderate"] > 0 or counts["minor"] > 0:
        verdict = "NEEDS-REVISION"
    else:
        verdict = "COMPLETE"

    return {
        "target": target.name,
        "files_audited": len(files),
        "dry_run": dry_run,
        "verdict": verdict,
        "counts": counts,
        "findings": [asdict(f) for f in findings_sorted],
    }


def render_text(report: Dict[str, object]) -> str:
    counts = report["counts"]
    assert isinstance(counts, dict)
    lines = [
        f"ADR Audit Report - {report['target']} (files={report['files_audited']})",
        f"Verdict: {report['verdict']} | dry_run={report['dry_run']}",
        f"Counts: critical={counts['critical']} | moderate={counts['moderate']} | minor={counts['minor']}",
    ]
    findings = report["findings"]
    assert isinstance(findings, list)
    if not findings:
        lines.append("Findings: none.")
    else:
        lines.append("Findings:")
        for item in findings:
            lines.append(
                f"  [{item['severity']}] {item['code']} @ {item['file']}: {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target)
    if not target.exists():
        print(f"Error: target path not found: {target}", file=sys.stderr)
        return 2

    files = collect_adr_files(target)
    if not files:
        print(f"Error: no Markdown ADR files found in: {target}", file=sys.stderr)
        return 2

    all_findings: List[Finding] = []
    for adr_file in files:
        all_findings.extend(audit_single_adr(adr_file))

    report = build_report(target, files, all_findings, args.dry_run)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))

    counts = report["counts"]
    assert isinstance(counts, dict)
    if args.dry_run or counts["critical"] == 0:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
