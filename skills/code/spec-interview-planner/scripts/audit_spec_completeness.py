#!/usr/bin/env python3
"""Deterministic, offline, read-only specification completeness auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Checks (Markdown or JSON spec files):
  - Missing Goals / Objective section (CRITICAL)
  - Missing Non-Goals / Out-of-Scope section (CRITICAL)
  - Missing Failure Modes / Error Handling / Edge Cases section (CRITICAL)
  - Missing Acceptance Criteria / Verification section (CRITICAL)
  - Unresolved placeholders: TBD, TODO, FIXME, XXX, ??? (CRITICAL)
  - Unresolved Open Questions items (CRITICAL)
  - Missing Data Contracts / Interfaces / Schema section (MODERATE)
  - Ambiguous modal/qualifier words without measurable thresholds (MODERATE; CRITICAL with --strict-modals)
  - Missing Rollout / Rollback / Migration notes (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing/non-file target, or unparseable JSON/UTF-8
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Set, Tuple

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

SECTION_PATTERNS: Dict[str, re.Pattern[str]] = {
    "goals": re.compile(r"(?i)\b(goals?|objectives?|purpose|problem statement)\b"),
    "non_goals": re.compile(r"(?i)\b(non[- ]?goals?|out[- ]of[- ]scope|exclusions?|explicitly excluded)\b"),
    "data_contracts": re.compile(
        r"(?i)\b(data contracts?|contracts?|api|schema|interfaces?|inputs?\s*(?:&|and|/)\s*outputs?|payloads?)\b"
    ),
    "failure_modes": re.compile(
        r"(?i)\b(failure modes?|error handling|edge cases?|failure handling|timeouts?|faults?|exceptions?)\b"
    ),
    "acceptance_criteria": re.compile(
        r"(?i)\b(acceptance criteria|test plan|verification|definition of done|pass/fail)\b"
    ),
    "open_questions": re.compile(r"(?i)\b(open questions?|unresolved questions?|tbds?)\b"),
    "rollout_rollback": re.compile(r"(?i)\b(rollout|rollback|migration|backward compatibility|deployment plan)\b"),
}

JSON_SECTION_ALIASES: Dict[str, Tuple[str, ...]] = {
    "goals": ("goals", "goal", "objectives", "objective", "purpose"),
    "non_goals": ("non_goals", "nonGoals", "out_of_scope", "exclusions"),
    "data_contracts": ("data_contracts", "dataContracts", "contracts", "interfaces", "schema", "api"),
    "failure_modes": ("failure_modes", "failureModes", "error_handling", "edge_cases"),
    "acceptance_criteria": ("acceptance_criteria", "acceptanceCriteria", "test_plan", "verification"),
    "open_questions": ("open_questions", "openQuestions"),
    "rollout_rollback": ("rollout_rollback", "rollout", "rollback", "migration"),
}

PLACEHOLDER_PATTERN = re.compile(r"\b(TBD|TODO|FIXME|XXX)\b|\?\?\?|<\s*placeholder\s*>", re.IGNORECASE)

AMBIGUOUS_MODAL_PATTERN = re.compile(
    r"\b("
    r"should|might|could|maybe|possibly|"
    r"gracefully|properly|appropriately|efficiently|"
    r"fast|quickly|soon|reasonable|reasonably|"
    r"scalable|robust|user-friendly|as needed|etc\."
    r")\b",
    re.IGNORECASE,
)

MEASURABLE_PATTERN = re.compile(
    r"("
    r"\d+(?:\.\d+)?\s*(?:ms|s|sec|secs|second|seconds|min|mins|minute|minutes|h|hr|hrs|hours|"
    r"b|kb|mb|gb|tb|bytes?|%|req/s|rps|qps|retries|retry|attempts?|rows?|items?|chars?|lines?|px)\b|"
    r"\b(?:http|status)\s+[1-5]\d{2}\b|"
    r"\bexit(?:\s+code)?\s+\d+\b|"
    r"(?:<=|>=|<|>|=)\s*\d+|"
    r"\bp\d{2}\b|"
    r"\bmust\s+(?:not\s+)?(?:return|reject|emit|fail|limit|cap|store|accept|timeout|exit)\b"
    r")",
    re.IGNORECASE,
)

RESOLVED_MARKER_PATTERN = re.compile(r"(?i)\b(resolved|answered|closed|decided|none|n/a)\b|^\s*-\s*\[[xX]\]")
HEADING_PATTERN = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*$")
CHECKLIST_UNCHECKED_PATTERN = re.compile(r"^\s*[-*]\s*\[\s\]\s+")
LIST_ITEM_PATTERN = re.compile(r"^\s*(?:[-*]|\d+\.)\s+(.+)$")


@dataclass
class Finding:
    severity: str
    code: str
    location: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only implementation specification completeness auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "spec_path",
        help="Path to a Markdown (.md/.txt) or JSON (.json) specification file.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without returning a non-zero exit code on CRITICAL items.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    parser.add_argument(
        "--strict-modals",
        action="store_true",
        help="Treat ambiguous modal verbs without measurable thresholds as CRITICAL instead of MODERATE.",
    )
    return parser.parse_args(argv)


def _is_non_empty(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return True


def _check_text_lines_for_issues(
    lines: Sequence[Tuple[str, str]],
    modal_severity: str,
    findings: List[Finding],
    seen_modal_locations: Set[str],
) -> None:
    for location, raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            continue
        placeholder_match = PLACEHOLDER_PATTERN.search(stripped)
        if placeholder_match:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNRESOLVED_PLACEHOLDER",
                    location=location,
                    message=f"Unresolved placeholder '{placeholder_match.group(0)}' found.",
                    suggestion="Replace placeholder with a concrete decision or escalate to the feature owner.",
                )
            )
        # Skip markdown headings and table separator rows for modal-verb checks.
        if stripped.startswith("#") or re.match(r"^\|[\s:\-|]+\|$", stripped):
            continue
        modal_match = AMBIGUOUS_MODAL_PATTERN.search(stripped)
        if modal_match and not MEASURABLE_PATTERN.search(stripped):
            if location not in seen_modal_locations:
                seen_modal_locations.add(location)
                findings.append(
                    Finding(
                        severity=modal_severity,
                        code="AMBIGUOUS_MODAL_VERB",
                        location=location,
                        message=(
                            f"Ambiguous qualifier '{modal_match.group(0)}' lacks a measurable "
                            "threshold, status code, or deterministic requirement."
                        ),
                        suggestion="Rewrite with exact bounds, numeric limits, status codes, or a MUST rule.",
                    )
                )


def _audit_missing_sections(
    found_sections: Set[str],
    findings: List[Finding],
) -> None:
    required_critical = (
        (
            "goals",
            "MISSING_GOALS",
            "Specification is missing a non-empty Goals / Objective section.",
            "Add a Goals section stating the problem and measurable outcomes.",
        ),
        (
            "non_goals",
            "MISSING_NON_GOALS",
            "Specification is missing a Non-Goals / Out-of-Scope section.",
            "List at least two explicit exclusions to prevent scope creep during implementation.",
        ),
        (
            "failure_modes",
            "MISSING_FAILURE_MODES",
            "Specification is missing a Failure Modes / Error Handling / Edge Cases section.",
            "Specify triggers, error codes, retries/timeouts, and degraded behavior for failure cases.",
        ),
        (
            "acceptance_criteria",
            "MISSING_ACCEPTANCE_CRITERIA",
            "Specification is missing an Acceptance Criteria / Verification section.",
            "Add deterministic pass/fail assertions covering positive, negative, and boundary inputs.",
        ),
    )
    for key, code, msg, suggestion in required_critical:
        if key not in found_sections:
            findings.append(
                Finding(severity="CRITICAL", code=code, location="document", message=msg, suggestion=suggestion)
            )

    if "data_contracts" not in found_sections:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_DATA_CONTRACT",
                location="document",
                message="Specification lacks a Data Contracts / API / Schema section.",
                suggestion="Document input/output fields, types, bounds, invariants, and compatibility rules.",
            )
        )

    if "rollout_rollback" not in found_sections:
        findings.append(
            Finding(
                severity="MINOR",
                code="MISSING_ROLLOUT_OR_ROLLBACK",
                location="document",
                message="Specification does not document rollout, migration, or rollback strategy.",
                suggestion="Add a concise note covering rollout steps, backward compatibility, and rollback trigger.",
            )
        )


def audit_markdown_spec(text: str, strict_modals: bool) -> Tuple[Set[str], List[Finding], int]:
    findings: List[Finding] = []
    modal_severity = "CRITICAL" if strict_modals else "MODERATE"
    lines = text.splitlines()
    found_sections: Set[str] = set()
    active_sections: List[str] = []
    section_has_content: Dict[str, bool] = {}
    in_code_fence = False
    seen_modal_locations: Set[str] = set()
    text_lines: List[Tuple[str, str]] = []

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_code_fence = not in_code_fence
            continue
        if in_code_fence:
            continue

        heading_match = HEADING_PATTERN.match(line)
        if heading_match:
            heading_text = heading_match.group(2)
            # Heading itself may contain "Goals & Non-Goals", so collect all matching keys.
            matched_keys: List[str] = []
            for key, pattern in SECTION_PATTERNS.items():
                if pattern.search(heading_text):
                    # Avoid matching "Goals" solely inside "Non-Goals".
                    if key == "goals" and re.fullmatch(r"(?i)\s*non[- ]?goals?\s*", heading_text):
                        continue
                    matched_keys.append(key)
                    section_has_content.setdefault(key, False)
            active_sections = matched_keys
            continue

        if stripped:
            for key in active_sections:
                section_has_content[key] = True

            # Also detect inline bold labels such as "**Goals:** ..." or "**Non-Goals:** ..."
            for key, pattern in SECTION_PATTERNS.items():
                if re.match(r"^\s*(?:[-*]\s*)?\*\*[^*]+\*\*\s*:", line):
                    label = re.match(r"^\s*(?:[-*]\s*)?\*\*([^*]+)\*\*\s*:", line)
                    if label:
                        label_text = label.group(1)
                        if key == "goals" and re.fullmatch(r"(?i)\s*non[- ]?goals?\s*", label_text):
                            continue
                        if pattern.search(label_text):
                            remainder = line[label.end() :].strip()
                            if remainder:
                                section_has_content[key] = True

            if "open_questions" in active_sections:
                if CHECKLIST_UNCHECKED_PATTERN.match(line):
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="UNRESOLVED_OPEN_QUESTION",
                            location=f"line {idx}",
                            message=f"Unchecked open question remains: {stripped}",
                            suggestion="Resolve the question with stakeholders or escalate before marking spec ready.",
                        )
                    )
                else:
                    item_match = LIST_ITEM_PATTERN.match(line)
                    if item_match:
                        item_text = item_match.group(1).strip()
                        if not RESOLVED_MARKER_PATTERN.search(item_text) and (
                            "?" in item_text or len(item_text) > 0
                        ):
                            findings.append(
                                Finding(
                                    severity="CRITICAL",
                                    code="UNRESOLVED_OPEN_QUESTION",
                                    location=f"line {idx}",
                                    message=f"Unresolved open question entry: {item_text}",
                                    suggestion="Mark resolved with the decided answer or remove once incorporated.",
                                )
                            )

        text_lines.append((f"line {idx}", line))

    for key, has_content in section_has_content.items():
        if has_content:
            found_sections.add(key)

    _check_text_lines_for_issues(text_lines, modal_severity, findings, seen_modal_locations)
    _audit_missing_sections(found_sections, findings)
    return found_sections, findings, len(lines)


def _flatten_json_strings(value: Any, prefix: str) -> List[Tuple[str, str]]:
    items: List[Tuple[str, str]] = []
    if isinstance(value, str):
        items.append((prefix, value))
    elif isinstance(value, list):
        for idx, elem in enumerate(value):
            items.extend(_flatten_json_strings(elem, f"{prefix}[{idx}]"))
    elif isinstance(value, dict):
        for k, v in value.items():
            sub_prefix = f"{prefix}.{k}" if prefix else str(k)
            items.extend(_flatten_json_strings(v, sub_prefix))
    return items


def audit_json_spec(data: Any, strict_modals: bool) -> Tuple[Set[str], List[Finding], int]:
    if not isinstance(data, dict):
        raise ValueError("Top-level JSON specification must be an object.")

    findings: List[Finding] = []
    modal_severity = "CRITICAL" if strict_modals else "MODERATE"
    found_sections: Set[str] = set()
    seen_modal_locations: Set[str] = set()

    for canonical_key, aliases in JSON_SECTION_ALIASES.items():
        for alias in aliases:
            if alias in data and _is_non_empty(data[alias]):
                found_sections.add(canonical_key)
                break

    for alias in JSON_SECTION_ALIASES["open_questions"]:
        raw_questions = data.get(alias)
        if isinstance(raw_questions, list):
            for idx, entry in enumerate(raw_questions):
                entry_text = json.dumps(entry) if not isinstance(entry, str) else entry
                if not RESOLVED_MARKER_PATTERN.search(entry_text):
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="UNRESOLVED_OPEN_QUESTION",
                            location=f"{alias}[{idx}]",
                            message=f"Unresolved open question entry: {entry_text}",
                            suggestion="Resolve the question with a concrete decision or escalate.",
                        )
                    )
        elif isinstance(raw_questions, str) and raw_questions.strip():
            if not RESOLVED_MARKER_PATTERN.search(raw_questions):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="UNRESOLVED_OPEN_QUESTION",
                        location=alias,
                        message=f"Unresolved open question entry: {raw_questions.strip()}",
                        suggestion="Resolve the question with a concrete decision or escalate.",
                    )
                )

    string_items = _flatten_json_strings(data, "")
    _check_text_lines_for_issues(string_items, modal_severity, findings, seen_modal_locations)
    _audit_missing_sections(found_sections, findings)
    return found_sections, findings, len(string_items)


def audit_spec_file(spec_path: Path, dry_run: bool, strict_modals: bool) -> Dict[str, Any]:
    raw_text = spec_path.read_text(encoding="utf-8")
    if raw_text.startswith("\ufeff"):
        raw_text = raw_text[1:]

    is_json = spec_path.suffix.lower() == ".json"
    if is_json:
        parsed = json.loads(raw_text)
        found_sections, findings, units_scanned = audit_json_spec(parsed, strict_modals)
        format_detected = "json"
    else:
        found_sections, findings, units_scanned = audit_markdown_spec(raw_text, strict_modals)
        format_detected = "markdown"

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.location))

    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "blocked"
    elif findings:
        status = "incomplete"
    else:
        status = "ready"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1

    return {
        "status": status,
        "dry_run": dry_run,
        "strict_modals": strict_modals,
        "target": spec_path.as_posix(),
        "format_detected": format_detected,
        "summary": {
            "units_scanned": units_scanned,
            "sections_found": sorted(found_sections),
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        f"Spec Completeness Audit: {report['target']}",
        (
            f"Status: {report['status']} | Format: {report['format_detected']} | "
            f"Dry-run: {report['dry_run']} | Sections: {len(summary['sections_found'])}"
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
                f"{item['severity']} | {item['code']} | {item['location']} | {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    spec_path = Path(args.spec_path).resolve()
    if not spec_path.exists() or not spec_path.is_file():
        sys.stderr.write(f"error: specification file does not exist or is not a file: {args.spec_path}\n")
        return 2

    try:
        report = audit_spec_file(
            spec_path=spec_path,
            dry_run=args.dry_run,
            strict_modals=args.strict_modals,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, OSError) as exc:
        sys.stderr.write(f"error: failed to parse specification file: {exc}\n")
        return 2

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
