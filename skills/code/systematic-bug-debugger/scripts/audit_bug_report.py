#!/usr/bin/env python3
"""Deterministic, offline, read-only bug-fix / debugging report auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Checks (Markdown or JSON debugging reports):
  - Missing Reproduction steps or command (CRITICAL)
  - Missing Expected vs Actual behavior (CRITICAL)
  - Missing or speculative Root Cause without concrete evidence (CRITICAL)
  - Missing or skipped/unrun Regression Test verification (CRITICAL)
  - Speculative or symptom-masking patch anti-patterns (CRITICAL)
  - Missing Hypotheses / Investigation Log section (MODERATE)
  - Missing Impact / Blast Radius note (MINOR)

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
    "reproduction": re.compile(r"(?i)\b(repro(?:duction)?(?:\s+steps|\s+command)?|steps to reproduce|minimal repro)\b"),
    "expected": re.compile(r"(?i)\b(expected(?:\s+behavior|\s+result|\s+output)?)\b"),
    "actual": re.compile(r"(?i)\b(actual(?:\s+behavior|\s+result|\s+output)?|observed(?:\s+behavior|\s+output)?)\b"),
    "hypotheses": re.compile(r"(?i)\b(hypothes(?:is|es)|investigation log|evidence log)\b"),
    "root_cause": re.compile(r"(?i)\b(root cause(?:\s*(?:&|and)\s*fix)?)\b"),
    "fix": re.compile(r"(?i)\b(fix|patch|resolution|changes? applied|root cause\s*(?:&|and)\s*fix)\b"),
    "regression_test": re.compile(r"(?i)\b(regression(?:\s+test|\s+guard)?|verification|tests?\s+run|test verification)\b"),
    "blast_radius": re.compile(r"(?i)\b(blast radius|impact|scope of fix|affected callers?)\b"),
}

JSON_SECTION_ALIASES: Dict[str, Tuple[str, ...]] = {
    "reproduction": ("reproduction", "repro_steps", "repro_command", "steps_to_reproduce"),
    "expected": ("expected", "expected_behavior", "expected_output"),
    "actual": ("actual", "actual_behavior", "actual_output", "observed"),
    "hypotheses": ("hypotheses", "investigation_log", "evidence_log"),
    "root_cause": ("root_cause", "rootCause", "root_cause_evidence"),
    "fix": ("fix", "patch", "resolution"),
    "regression_test": ("regression_test", "regressionTest", "regression_guard", "verification"),
    "blast_radius": ("blast_radius", "blastRadius", "impact", "scope"),
}

SPECULATIVE_PATTERN = re.compile(
    r"(?i)\b(probably|maybe|guess(?:ing)?|likely due to|seems? like|not sure|try changing|band-aid|workaround only|might be)\b"
)

EVIDENCE_ANCHOR_PATTERN = re.compile(
    r"("
    r"[a-zA-Z0-9_./\\-]+\.(?:py|js|ts|tsx|jsx|go|rs|java|rb|c|cpp|h|sql|json|yaml|yml|md):\d+|"
    r"\bline\s+\d+\b|"
    r"\btraceback\b|"
    r"\bstack trace\b|"
    r"\bassertionerror\b|"
    r"\b(?:returned|returns|observed|measured|got|exit code|status)\s+[`'\"]?[a-zA-Z0-9_.-]+|"
    r"\bcommit\s+[0-9a-f]{7,40}\b|"
    r"\bpassed\b|\bfailed before\b"
    r")",
    re.IGNORECASE,
)

UNRUN_TEST_PATTERN = re.compile(
    r"(?i)\b(skipped|not run|untested|todo|tbd|later|manual only|no test added|without test|pending verification)\b"
)

SYMPTOM_PATCH_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"(?i)except\s+(?:exception|baseexception|\w*)?\s*:\s*pass"),
        "Broad exception swallowing (`except ...: pass`) masks the underlying failure.",
    ),
    (
        re.compile(r"(?i)catch\s*(?:\([^)]*\))?\s*\{\s*\}"),
        "Empty `catch {}` block silently suppresses errors.",
    ),
    (
        re.compile(r"(?i)\b(swallow(?:ed|ing)?\s+(?:the\s+)?(?:error|exception)|suppress(?:ed|ing)?\s+(?:the\s+)?(?:error|exception)|ignore(?:d|s)?\s+(?:the\s+)?error)\b"),
        "Suppressing or ignoring errors hides the root cause.",
    ),
    (
        re.compile(r"(?i)\b(add(?:ed)?\s+(?:a\s+)?(?:blind\s+)?sleep|sleep\s*\(\s*\d+|settimeout\s*\(\s*\d+)\b"),
        "Arbitrary sleep/timeout delay used as a workaround masks timing or state defects.",
    ),
    (
        re.compile(r"(?i)\b(comment(?:ed)?\s+out\s+(?:the\s+)?(?:test|check|assert)|disable(?:d)?\s+(?:the\s+)?(?:check|validation|assert)|remove(?:d)?\s+(?:the\s+)?assertion)\b"),
        "Disabling or removing checks/assertions creates a false green pass.",
    ),
    (
        re.compile(r"(?i)\b(just\s+retry|blind\s+retry|shotgun\s+(?:fix|patch|edit)|try[- ]and[- ]see|fallback\s+to\s+(?:null|none|empty)\s+on\s+error)\b"),
        "Speculative retry or silent fallback masks the root cause instead of fixing it.",
    ),
)

NEGATED_ANTI_PATTERN_LINE = re.compile(
    r"(?i)\b(no|without|avoid(?:ed)?|never|not)\b.{0,24}\b(symptom|swallow|suppress|ignore|sleep|retry|disable|workaround|shotgun|fallback)\b"
)

HEADING_PATTERN = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*$")
BOLD_LABEL_PATTERN = re.compile(r"^\s*(?:[-*]\s*)?\*\*([^*]+)\*\*\s*:(.*)$")
PLAIN_LABEL_PATTERN = re.compile(r"^\s*(?:[-*]\s*)?([A-Za-z][A-Za-z0-9 &/_-]{1,36}):\s+(.+)$")


@dataclass
class Finding:
    severity: str
    code: str
    location: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only debugging log and bug-fix report auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "report_path",
        help="Path to a Markdown (.md/.txt) or JSON (.json) debugging report.",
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
    return parser.parse_args(argv)


def _is_non_empty(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return True


def _check_symptom_patches(
    lines: Sequence[Tuple[str, str]],
    findings: List[Finding],
) -> None:
    seen_codes: Set[Tuple[str, str]] = set()
    for location, text in lines:
        if NEGATED_ANTI_PATTERN_LINE.search(text):
            continue
        for pattern, message in SYMPTOM_PATCH_PATTERNS:
            if pattern.search(text):
                key = (location, message)
                if key not in seen_codes:
                    seen_codes.add(key)
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="SPECULATIVE_SYMPTOM_PATCH",
                            location=location,
                            message=message,
                            suggestion="Replace the symptom-masking workaround with a minimal fix targeting the proven root cause.",
                        )
                    )


def _audit_sections_and_content(
    section_text: Dict[str, str],
    all_lines: Sequence[Tuple[str, str]],
    findings: List[Finding],
) -> Set[str]:
    found: Set[str] = {k for k, v in section_text.items() if v.strip()}

    if "reproduction" not in found:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_REPRODUCTION",
                location="document",
                message="Report is missing deterministic reproduction steps or command.",
                suggestion="Add the exact failing command, minimal input fixture, and repeatable steps.",
            )
        )

    missing_ea: List[str] = []
    if "expected" not in found:
        missing_ea.append("expected")
    if "actual" not in found:
        missing_ea.append("actual")
    if missing_ea:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_EXPECTED_ACTUAL",
                location="document",
                message=f"Report is missing behavior comparison field(s): {', '.join(missing_ea)}.",
                suggestion="State both expected behavior (contract/invariant) and actual observed output.",
            )
        )

    root_text = section_text.get("root_cause", "").strip()
    if not root_text:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_ROOT_CAUSE_EVIDENCE",
                location="document",
                message="Report is missing a root-cause section with supporting evidence.",
                suggestion="Explain the proven defect mechanism with file:line references, stack frames, or measured values.",
            )
        )
    else:
        spec_match = SPECULATIVE_PATTERN.search(root_text)
        has_anchor = bool(EVIDENCE_ANCHOR_PATTERN.search(root_text))
        if spec_match or not has_anchor:
            reason = (
                f"Root cause uses speculative wording ('{spec_match.group(0)}')"
                if spec_match
                else "Root cause lacks concrete evidence anchors (file:line, stack trace, or measured output)"
            )
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_ROOT_CAUSE_EVIDENCE",
                    location="root_cause",
                    message=f"{reason}.",
                    suggestion="Confirm the exact mechanism by reproducing and citing observed file:line or runtime values.",
                )
            )

    reg_text = section_text.get("regression_test", "").strip()
    if not reg_text:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_REGRESSION_GUARD",
                location="document",
                message="Report is missing regression test or verification results.",
                suggestion="Add a failing-before / passing-after regression test and record the command and result.",
            )
        )
    else:
        unrun_match = UNRUN_TEST_PATTERN.search(reg_text)
        if unrun_match:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_REGRESSION_GUARD",
                    location="regression_test",
                    message=f"Regression verification appears incomplete ('{unrun_match.group(0)}').",
                    suggestion="Run the regression test and paste the observed pass/fail result before closing.",
                )
            )

    _check_symptom_patches(all_lines, findings)

    if "hypotheses" not in found:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_HYPOTHESIS_LOG",
                location="document",
                message="Report lacks a Hypotheses / Investigation Log tracing tested explanations.",
                suggestion="List the 1-3 hypotheses tested, verification checks, and CONFIRMED/REFUTED outcomes.",
            )
        )

    if "blast_radius" not in found:
        findings.append(
            Finding(
                severity="MINOR",
                code="MISSING_BLAST_RADIUS",
                location="document",
                message="Report does not document impact or blast radius of the fix.",
                suggestion="Note affected callers/modules and adjacent tests verified after the patch.",
            )
        )

    return found


def audit_markdown_report(text: str) -> Tuple[Set[str], List[Finding], int]:
    findings: List[Finding] = []
    lines = text.splitlines()
    section_chunks: Dict[str, List[str]] = {}
    active_sections: List[str] = []
    patch_lines: List[Tuple[str, str]] = []

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        heading_match = HEADING_PATTERN.match(line)
        if heading_match:
            heading_text = heading_match.group(2)
            active_sections = [
                key for key, pattern in SECTION_PATTERNS.items() if pattern.search(heading_text)
            ]
            continue

        if not stripped:
            continue

        label_match = BOLD_LABEL_PATTERN.match(line) or PLAIN_LABEL_PATTERN.match(line)
        if label_match:
            label_text = label_match.group(1)
            label_value = label_match.group(2).strip()
            for key, pattern in SECTION_PATTERNS.items():
                if pattern.search(label_text) and label_value:
                    section_chunks.setdefault(key, []).append(label_value)

        for key in active_sections:
            section_chunks.setdefault(key, []).append(stripped)

        if any(sec in ("fix", "root_cause", "regression_test") for sec in active_sections) or (
            label_match and re.search(r"(?i)\b(fix|patch|resolution|root cause|minimal fix)\b", label_match.group(1))
        ):
            patch_lines.append((f"line {idx}", stripped))

    if not patch_lines:
        # Still inspect whole document lines for blatant symptom-masking directives.
        patch_lines = [(f"line {idx}", ln.strip()) for idx, ln in enumerate(lines, start=1) if ln.strip()]

    section_text = {k: "\n".join(v) for k, v in section_chunks.items()}
    found = _audit_sections_and_content(section_text, patch_lines, findings)
    return found, findings, len(lines)


def _stringify(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    return json.dumps(value, ensure_ascii=False)


def _flatten_json_strings(value: Any, prefix: str) -> List[Tuple[str, str]]:
    items: List[Tuple[str, str]] = []
    if isinstance(value, str):
        items.append((prefix, value))
    elif isinstance(value, list):
        for idx, elem in enumerate(value):
            items.extend(_flatten_json_strings(elem, f"{prefix}[{idx}]"))
    elif isinstance(value, dict):
        for k, v in value.items():
            sub = f"{prefix}.{k}" if prefix else str(k)
            items.extend(_flatten_json_strings(v, sub))
    return items


def audit_json_report(data: Any) -> Tuple[Set[str], List[Finding], int]:
    if not isinstance(data, dict):
        raise ValueError("Top-level JSON bug report must be an object.")

    findings: List[Finding] = []
    section_text: Dict[str, str] = {}
    for canonical_key, aliases in JSON_SECTION_ALIASES.items():
        for alias in aliases:
            if alias in data and _is_non_empty(data[alias]):
                section_text[canonical_key] = _stringify(data[alias])
                break

    patch_lines = _flatten_json_strings(data, "")
    found = _audit_sections_and_content(section_text, patch_lines, findings)
    return found, findings, len(patch_lines)


def audit_report_file(report_path: Path, dry_run: bool) -> Dict[str, Any]:
    raw_text = report_path.read_text(encoding="utf-8")
    if raw_text.startswith("\ufeff"):
        raw_text = raw_text[1:]

    if report_path.suffix.lower() == ".json":
        parsed = json.loads(raw_text)
        found_sections, findings, units_scanned = audit_json_report(parsed)
        format_detected = "json"
    else:
        found_sections, findings, units_scanned = audit_markdown_report(raw_text)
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
        status = "verified"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1

    return {
        "status": status,
        "dry_run": dry_run,
        "target": report_path.as_posix(),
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
        f"Bug Report Audit: {report['target']}",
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
    report_path = Path(args.report_path).resolve()
    if not report_path.exists() or not report_path.is_file():
        sys.stderr.write(f"error: bug report file does not exist or is not a file: {args.report_path}\n")
        return 2

    try:
        report = audit_report_file(report_path=report_path, dry_run=args.dry_run)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, OSError) as exc:
        sys.stderr.write(f"error: failed to parse bug report file: {exc}\n")
        return 2

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
