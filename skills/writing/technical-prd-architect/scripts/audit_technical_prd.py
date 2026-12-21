#!/usr/bin/env python3
"""Deterministic, offline, read-only Technical PRD auditor.

Python 3.10+ stdlib only. Never modifies files, reads secrets, or makes network calls.

Supports:
  - Markdown/text PRDs (.md, .markdown, .txt)
  - Structured JSON PRDs (.json)

Checks:
  - Missing Problem / Context section (CRITICAL)
  - Missing Explicit Non-Goals / Out of Scope section (CRITICAL)
  - Missing Acceptance Criteria section (CRITICAL)
  - Unresolved TBD / TODO / FIXME / XXX placeholders (CRITICAL)
  - Missing Goals / Success Metrics section (MODERATE)
  - Missing User Flows / Requirements section (MODERATE)
  - Missing Edge Cases / Failure Modes / Risks section (MODERATE)
  - Empty or stub required sections (MODERATE)
  - Vague, unmeasurable success metrics without numeric targets (MODERATE)
  - Missing Open Questions section (MINOR)
  - Unstructured Acceptance Criteria lacking list/GWT items (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

PRD_EXTENSIONS = {".md", ".markdown", ".txt", ".json"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

SECTION_SPECS: List[Tuple[str, str, str, Tuple[str, ...]]] = [
    (
        "problem",
        "MISSING_PROBLEM_SECTION",
        "CRITICAL",
        (
            "problem",
            "context",
            "background",
            "motivation",
            "why",
            "overview",
            "problem statement",
            "problem & context",
        ),
    ),
    (
        "goals",
        "MISSING_GOALS_METRICS_SECTION",
        "MODERATE",
        (
            "goals",
            "success metrics",
            "metrics",
            "kpis",
            "objectives",
            "goals & success metrics",
            "goals and success metrics",
            "success criteria",
            "outcomes",
        ),
    ),
    (
        "non_goals",
        "MISSING_NON_GOALS_SECTION",
        "CRITICAL",
        (
            "non-goals",
            "non goals",
            "nongoals",
            "explicit non-goals",
            "out of scope",
            "not in scope",
            "exclusions",
            "non-goals & out of scope",
        ),
    ),
    (
        "flows",
        "MISSING_USER_FLOWS_SECTION",
        "MODERATE",
        (
            "user flows",
            "user journeys",
            "requirements",
            "functional requirements",
            "user flows & requirements",
            "user flows and requirements",
            "user flows & functional requirements",
            "user stories",
            "proposed flow",
            "scope",
        ),
    ),
    (
        "acceptance",
        "MISSING_ACCEPTANCE_CRITERIA",
        "CRITICAL",
        (
            "acceptance criteria",
            "acceptance",
            "definition of done",
            "verification criteria",
            "testable acceptance criteria",
            "exit criteria",
        ),
    ),
    (
        "edge_cases",
        "MISSING_EDGE_CASES_SECTION",
        "MODERATE",
        (
            "edge cases",
            "failure modes",
            "risks",
            "edge cases & failure modes",
            "edge cases and failure modes",
            "edge cases & risks",
            "risks & mitigations",
            "error handling",
            "failure handling",
        ),
    ),
    (
        "open_questions",
        "MISSING_OPEN_QUESTIONS_SECTION",
        "MINOR",
        (
            "open questions",
            "resolved questions",
            "decisions",
            "questions",
            "assumptions & open questions",
        ),
    ),
]

SECTION_LABELS = {
    "problem": "Problem / Context",
    "goals": "Goals / Success Metrics",
    "non_goals": "Explicit Non-Goals",
    "flows": "User Flows / Requirements",
    "acceptance": "Acceptance Criteria",
    "edge_cases": "Edge Cases / Failure Modes / Risks",
    "open_questions": "Open Questions",
}

PLACEHOLDER_REGEX = re.compile(r"\b(TBD|TODO|FIXME|XXX)\b", re.IGNORECASE)
BRACKET_PLACEHOLDER_REGEX = re.compile(r"\[(?:insert|placeholder|fill in)[^\]]*\]", re.IGNORECASE)
HEADING_REGEX = re.compile(r"^(#{1,4})\s+(.+?)\s*#*\s*$")
BOLD_HEADING_REGEX = re.compile(r"^\*\*([A-Za-z0-9 &/\-]+):?\*\*\s*$")
NUMERIC_TARGET_REGEX = re.compile(
    r"(?:[<>]=?\s*\d+|\b\d+(?:\.\d+)?\s*(?:%|ms|s|sec|secs|second|seconds|min|mins|minute|minutes|hr|hrs|hour|hours|day|days|week|weeks|month|months|x|rps|qps|users?|tickets?|requests?|errors?|rows?|items?|kb|mb|gb|pts?|points?|p\d{2})\b|\bp(?:50|90|95|99)\b|\b\d+(?:\.\d+)?\s*/\s*\w+)",
    re.IGNORECASE,
)
ANY_MEANINGFUL_NUMBER_REGEX = re.compile(r"\b\d+(?:\.\d+)?%?\b")
VAGUE_METRIC_WORDS = (
    "improve",
    "improved",
    "improving",
    "increase",
    "increased",
    "reduce",
    "reduced",
    "faster",
    "better",
    "higher",
    "lower",
    "seamless",
    "delightful",
    "scalable",
    "significant",
    "significantly",
    "smoother",
    "easier",
    "more intuitive",
    "quicker",
    "streamline",
    "enhance",
    "optimize",
)


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    section: str
    evidence: str
    recommendation: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Deterministic offline auditor for Markdown and JSON Technical PRDs."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Target PRD file or directory containing PRD files (.md, .markdown, .txt, .json).",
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


def normalize_heading(raw: str) -> str:
    cleaned = raw.strip().lower()
    cleaned = re.sub(r"^\d+(?:\.\d+)*[.)]?\s+", "", cleaned)
    cleaned = re.sub(r"[:\-–—]+$", "", cleaned).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def match_section_key(heading: str) -> str | None:
    norm = normalize_heading(heading)
    for key, _code, _sev, aliases in SECTION_SPECS:
        for alias in aliases:
            if norm == alias:
                return key
    for key, _code, _sev, aliases in SECTION_SPECS:
        for alias in aliases:
            if alias in norm:
                # Guard against "non-goals" matching "goals"
                if key == "goals" and ("non-goal" in norm or "non goal" in norm or "nongoal" in norm):
                    continue
                if key == "problem" and "open question" in norm:
                    continue
                return key
    return None


def strip_fenced_code(text: str) -> str:
    lines: List[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            lines.append(line)
    return "\n".join(lines)


def parse_markdown_sections(text: str) -> Tuple[Dict[str, str], str]:
    cleaned = strip_fenced_code(text)
    sections: Dict[str, List[str]] = {}
    current_key: str | None = None
    in_heading_section = False

    for line in cleaned.splitlines():
        h_match = HEADING_REGEX.match(line)
        b_match = BOLD_HEADING_REGEX.match(line.strip()) if not h_match else None
        if h_match or b_match:
            raw_title = h_match.group(2) if h_match else b_match.group(1)  # type: ignore[union-attr]
            matched = match_section_key(raw_title)
            current_key = matched
            in_heading_section = True
            if matched is not None:
                sections.setdefault(matched, [])
            continue
        if current_key is not None and in_heading_section:
            sections[current_key].append(line)

    joined = {k: "\n".join(v).strip() for k, v in sections.items()}
    return joined, cleaned


def json_value_to_text(val: object) -> str:
    if isinstance(val, str):
        return val.strip()
    if isinstance(val, list):
        parts: List[str] = []
        for item in val:
            txt = json_value_to_text(item)
            if txt:
                parts.append(f"- {txt}")
        return "\n".join(parts)
    if isinstance(val, dict):
        parts = []
        for k, v in val.items():
            txt = json_value_to_text(v)
            if txt:
                parts.append(f"- {k}: {txt}")
        return "\n".join(parts)
    if val is None:
        return ""
    return str(val).strip()


def parse_json_sections(data: object) -> Tuple[Dict[str, str], str]:
    sections: Dict[str, str] = {}
    full_text = json.dumps(data, ensure_ascii=False)
    if not isinstance(data, dict):
        return sections, full_text

    # Support optional wrapper {"sections": {...}} or flat dict
    source: Dict[str, object] = data
    if isinstance(data.get("sections"), dict) and len(data) <= 5:
        merged = dict(data)
        for k, v in data["sections"].items():
            merged.setdefault(k, v)
        source = merged

    for key, val in source.items():
        norm_key = key.replace("_", " ")
        matched = match_section_key(norm_key)
        if matched is not None:
            txt = json_value_to_text(val)
            if matched in sections and sections[matched]:
                sections[matched] = sections[matched] + "\n" + txt
            else:
                sections[matched] = txt
    return sections, full_text


def check_placeholders(raw_text: str, rel_path: str, findings: List[Finding]) -> None:
    lines = strip_fenced_code(raw_text).splitlines()
    for line_no, line in enumerate(lines, start=1):
        # Skip inline code literal mentions like `TBD` only? Keep conservative: flag unresolved markers.
        m = PLACEHOLDER_REGEX.search(line)
        bm = BRACKET_PLACEHOLDER_REGEX.search(line) if not m else None
        if m:
            token = m.group(1)
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNRESOLVED_PLACEHOLDER",
                    path=rel_path,
                    section=f"line {line_no}",
                    evidence=f"Unresolved placeholder '{token}' on line {line_no}: {line.strip()[:100]}",
                    recommendation="Replace placeholder with a concrete decision or escalate to stakeholder before kickoff.",
                )
            )
        elif bm:
            token = bm.group(0)
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNRESOLVED_PLACEHOLDER",
                    path=rel_path,
                    section=f"line {line_no}",
                    evidence=f"Unresolved placeholder '{token}' on line {line_no}: {line.strip()[:100]}",
                    recommendation="Replace bracketed placeholder with concrete content before kickoff.",
                )
            )


def check_metrics_specificity(goals_text: str, rel_path: str, findings: List[Finding]) -> None:
    lines = [ln.strip() for ln in goals_text.splitlines() if ln.strip()]
    if not lines:
        return

    # Check bullet items or non-empty lines individually for vague words without numbers
    vague_items: List[str] = []
    any_numeric = False

    for line in lines:
        cleaned = re.sub(r"^[-*•]\s+|\d+[.)]\s+|\[[ xX]\]\s+", "", line).strip()
        if not cleaned:
            continue
        has_num = bool(NUMERIC_TARGET_REGEX.search(cleaned) or ANY_MEANINGFUL_NUMBER_REGEX.search(cleaned))
        if has_num:
            any_numeric = True
        low = cleaned.lower()
        has_vague = any(word in low for word in VAGUE_METRIC_WORDS)
        if has_vague and not has_num:
            vague_items.append(cleaned[:90])

    if vague_items:
        for item in vague_items:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="VAGUE_SUCCESS_METRIC",
                    path=rel_path,
                    section="Goals / Success Metrics",
                    evidence=f"Qualitative metric lacks numeric target or threshold: '{item}'.",
                    recommendation="Add a measurable KPI, baseline, numeric target, and observation window.",
                )
            )
    elif not any_numeric:
        findings.append(
            Finding(
                severity="MODERATE",
                code="VAGUE_SUCCESS_METRIC",
                path=rel_path,
                section="Goals / Success Metrics",
                evidence="Goals / Success Metrics section contains no numeric target, percentage, or threshold.",
                recommendation="Quantify each goal with a target value, unit, and measurement timeframe.",
            )
        )


def check_acceptance_structure(acc_text: str, rel_path: str, findings: List[Finding]) -> None:
    if not acc_text.strip():
        return
    lines = [ln.strip() for ln in acc_text.splitlines() if ln.strip()]
    has_list_or_gwt = any(
        re.match(r"^([-*•]|\d+[.)]|-\s*\[[ xX]\])", ln)
        or re.search(r"(?i)\bgiven\b.+\bwhen\b.+\bthen\b", ln)
        or re.search(r"(?i)^\*{0,2}(given|when|then)\b", ln)
        for ln in lines
    )
    if not has_list_or_gwt:
        findings.append(
            Finding(
                severity="MINOR",
                code="UNSTRUCTURED_ACCEPTANCE_CRITERIA",
                path=rel_path,
                section="Acceptance Criteria",
                evidence="Acceptance Criteria is written as unstructured prose without checklist items or Given/When/Then clauses.",
                recommendation="Rewrite as testable bullets (- [ ] ...) or Given/When/Then pass/fail statements.",
            )
        )


def audit_prd_file(path: Path, rel_path: str, findings: List[Finding]) -> None:
    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNREADABLE_FILE",
                path=rel_path,
                section="file",
                evidence=str(exc),
                recommendation="Verify file permissions and UTF-8 encoding.",
            )
        )
        return

    if path.suffix.lower() == ".json":
        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="INVALID_JSON",
                    path=rel_path,
                    section="file",
                    evidence=f"Failed to parse JSON PRD: {exc}",
                    recommendation="Fix JSON syntax before running the PRD auditor.",
                )
            )
            return
        sections, placeholder_text = parse_json_sections(data)
    else:
        sections, placeholder_text = parse_markdown_sections(raw_text)

    for key, code, severity, _aliases in SECTION_SPECS:
        label = SECTION_LABELS[key]
        if key not in sections:
            findings.append(
                Finding(
                    severity=severity,
                    code=code,
                    path=rel_path,
                    section=label,
                    evidence=f"Required PRD section '{label}' is missing.",
                    recommendation=f"Add a clear '{label}' section matching references/technical-prd-template.md.",
                )
            )
        elif len(sections[key].strip()) < 15:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="EMPTY_OR_STUB_SECTION",
                    path=rel_path,
                    section=label,
                    evidence=f"Section '{label}' is empty or too short ({len(sections[key].strip())} chars).",
                    recommendation=f"Populate '{label}' with concrete, actionable content.",
                )
            )

    check_placeholders(placeholder_text, rel_path, findings)

    if "goals" in sections and len(sections["goals"].strip()) >= 15:
        check_metrics_specificity(sections["goals"], rel_path, findings)

    if "acceptance" in sections and len(sections["acceptance"].strip()) >= 15:
        check_acceptance_structure(sections["acceptance"], rel_path, findings)


def collect_prd_files(target: Path) -> Tuple[List[Path], Path]:
    if target.is_file():
        return ([target] if target.suffix.lower() in PRD_EXTENSIONS else []), target.parent

    files: List[Path] = []
    for item in sorted(target.rglob("*")):
        if not item.is_file():
            continue
        if any(part.startswith(".") or part == "__pycache__" for part in item.relative_to(target).parts):
            continue
        if item.suffix.lower() in PRD_EXTENSIONS:
            files.append(item)
    return files, target


def run_audit(target: Path, dry_run: bool) -> Dict[str, object]:
    files, base_dir = collect_prd_files(target)
    findings: List[Finding] = []

    for fpath in files:
        rel = fpath.relative_to(base_dir).as_posix()
        audit_prd_file(fpath, rel, findings)

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.path, item.section))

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
        f"Technical PRD Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']}"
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
                f"{item['severity']} | {item['code']} | {item['path']} [{item['section']}] | {item['evidence']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target}\n")
        return 2

    report = run_audit(target=target, dry_run=args.dry_run)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
