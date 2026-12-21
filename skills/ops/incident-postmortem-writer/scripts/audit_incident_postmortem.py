#!/usr/bin/env python3
"""Deterministic offline auditor for blameless engineering incident postmortems.

Supports Markdown/text (.md, .markdown, .txt) and structured JSON (.json) using
Python 3.10+ stdlib only. No network access, no subprocess calls, no env access.

Exit codes:
  0 = PASS (critical == 0) or --dry-run mode
  1 = FAIL (one or more CRITICAL findings in strict mode)
  2 = Usage, I/O, or parse error
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
TIME_HHMM_RE = re.compile(r"\b(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?\b")
UTC_MARKER_RE = re.compile(r"(?:\bUTC\b|\bGMT\b|\+00:?00\b|-00:?00\b|\b\d{1,2}:\d{2}(?::\d{2})?\s*Z\b|T\d{2}:\d{2}(?::\d{2})?Z)", re.IGNORECASE)

PLACEHOLDER_RE = re.compile(r"\b(?:TBD|TODO|FIXME)\b|<\s*insert\b[^>]*>|\[\s*insert\b[^\]]*\]", re.IGNORECASE)

OWNER_RE = re.compile(r"(?:@[a-zA-Z0-9][a-zA-Z0-9_.-]*|\b(?:owner|assignee|assigned\s+to)\s*[:=]\s*[^\s|,;]+)", re.IGNORECASE)
DUE_OR_PRIORITY_RE = re.compile(
    r"(?:\b\d{4}-\d{2}-\d{2}\b|\bQ[1-4]\s*20\d{2}\b|\bP[0-3]\b|\bSEV-[1-4]\b|\b(?:due|due\s*date|target\s*date|deadline|priority)\s*[:=]\s*[^\s|,;]+)",
    re.IGNORECASE,
)

METRICS_RE = re.compile(r"\b(?:TTD|TTM|TTR|MTTD|MTTR|time\s+to\s+detect|time\s+to\s+mitigate|time\s+to\s+resolve|time\s+to\s+recover)\b", re.IGNORECASE)
CONTRIBUTING_RE = re.compile(r"\b(?:contributing\s+factor|systemic|trigger)\b", re.IGNORECASE)

BLAME_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bhuman\s+error\b", re.IGNORECASE), "human error"),
    (re.compile(r"\b(?:developer|engineer|operator|admin|dev|on-?call|staff|someone)\s+forgot\b", re.IGNORECASE), "individual forgot"),
    (re.compile(r"\bsomeone\s+carelessly\b", re.IGNORECASE), "someone carelessly"),
    (re.compile(r"\bnegligen(?:ce|t)\b", re.IGNORECASE), "negligence"),
    (re.compile(r"\bcareless(?:ly)?\b", re.IGNORECASE), "careless phrasing"),
    (re.compile(r"\buser\s+error\b", re.IGNORECASE), "user error"),
    (re.compile(r"\bstupid\s+mistake\b", re.IGNORECASE), "stupid mistake"),
    (re.compile(r"\bincompetent\b", re.IGNORECASE), "incompetent"),
    (re.compile(r"\bshould\s+have\s+known\b", re.IGNORECASE), "should have known"),
    (re.compile(r"\bfailed\s+to\s+pay\s+attention\b", re.IGNORECASE), "failed to pay attention"),
]

NEGATION_PREFIX_RE = re.compile(r"(?:no|not|without|avoid|avoiding|blameless|instead\s+of|rather\s+than|never)\s+(?:blaming\s+|labeling\s+|saying\s+)?[\"'`]?$", re.IGNORECASE)

REQUIRED_SECTIONS: List[Tuple[str, re.Pattern[str]]] = [
    ("Impact/Summary", re.compile(r"\b(?:impact|summary|executive\s+summary|overview)\b", re.IGNORECASE)),
    ("Timeline", re.compile(r"\b(?:timeline|chronology|event\s+log)\b", re.IGNORECASE)),
    ("Root Cause", re.compile(r"\b(?:root\s+cause|rca|cause\s+analysis|what\s+went\s+wrong)\b", re.IGNORECASE)),
    ("Action Items", re.compile(r"\b(?:action\s+items?|remediation|follow[- ]?ups?|preventive\s+actions?)\b", re.IGNORECASE)),
]

BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+(?:\[[ xX]\]\s+)?(.+)$")
TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?\s*$")


@dataclass
class Finding:
    severity: str
    code: str
    location: str
    evidence: str
    fix: str


def check_blame_language(text: str, location_prefix: str, findings: List[Finding]) -> None:
    for lineno, line in enumerate(text.splitlines(), start=1):
        low = line.lower()
        # Skip rewrite examples explicitly contrasting "avoid" vs "prefer"
        if "avoid (" in low or "prefer (" in low:
            continue
        for pat, label in BLAME_PATTERNS:
            for match in pat.finditer(line):
                before = line[max(0, match.start() - 32) : match.start()]
                if NEGATION_PREFIX_RE.search(before):
                    continue
                loc = f"{location_prefix}:L{lineno}" if location_prefix == "document" else location_prefix
                findings.append(Finding(
                    severity="MODERATE",
                    code="BLAMEFUL_LANGUAGE",
                    location=loc,
                    evidence=f"Blameful phrase ({label}) in: {line.strip()[:120]!r}",
                    fix="Rewrite using system-centered framing describing the missing guardrail or automation.",
                ))


def check_placeholders(text: str, location_prefix: str, findings: List[Finding]) -> None:
    for lineno, line in enumerate(text.splitlines(), start=1):
        for match in PLACEHOLDER_RE.finditer(line):
            loc = f"{location_prefix}:L{lineno}" if location_prefix == "document" else location_prefix
            findings.append(Finding(
                severity="CRITICAL",
                code="PLACEHOLDER_TEXT",
                location=loc,
                evidence=f"Unresolved placeholder {match.group(0)!r} found.",
                fix="Replace with verified evidence or escalate missing details before sign-off.",
            ))


def parse_markdown_sections(text: str) -> Dict[str, str]:
    sections: Dict[str, List[str]] = {}
    current = "__preamble__"
    sections[current] = []
    for line in text.splitlines():
        m = HEADING_RE.match(line)
        if m:
            current = m.group(2).strip()
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def find_section_content(sections: Dict[str, str], pattern: re.Pattern[str]) -> Tuple[Optional[str], Optional[str]]:
    for heading, content in sections.items():
        if heading == "__preamble__":
            continue
        if pattern.search(heading):
            return heading, content
    return None, None


def audit_markdown_action_items(content: str, heading: str, findings: List[Finding]) -> None:
    lines = [ln for ln in content.splitlines() if ln.strip()]
    item_entries: List[Tuple[str, bool, bool]] = []

    # Parse Markdown table if present
    table_lines = [ln for ln in lines if "|" in ln]
    header_cols: List[str] = []
    owner_col: Optional[int] = None
    due_col: Optional[int] = None
    priority_col: Optional[int] = None
    in_table = False

    for ln in lines:
        stripped = ln.strip()
        if TABLE_SEP_RE.match(stripped):
            in_table = True
            continue
        if stripped.startswith("|") or (in_table and "|" in stripped):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            lower_cells = [c.lower() for c in cells]
            if not header_cols and any(tok in c for c in lower_cells for tok in ("action", "task", "item", "owner", "due", "priority")):
                header_cols = lower_cells
                for idx, h in enumerate(header_cols):
                    if owner_col is None and any(k in h for k in ("owner", "assignee")):
                        owner_col = idx
                    if due_col is None and any(k in h for k in ("due", "target", "date", "deadline")):
                        due_col = idx
                    if priority_col is None and "priority" in h:
                        priority_col = idx
                continue
            if header_cols and in_table:
                row_text = " | ".join(cells)
                has_owner = bool(OWNER_RE.search(row_text))
                if not has_owner and owner_col is not None and owner_col < len(cells):
                    val = cells[owner_col].strip()
                    has_owner = bool(val) and not PLACEHOLDER_RE.search(val) and val.lower() not in ("-", "none", "n/a", "unassigned")
                has_due_or_pri = bool(DUE_OR_PRIORITY_RE.search(row_text))
                if not has_due_or_pri and due_col is not None and due_col < len(cells):
                    val = cells[due_col].strip()
                    has_due_or_pri = bool(val) and not PLACEHOLDER_RE.search(val) and val.lower() not in ("-", "none", "n/a")
                if not has_due_or_pri and priority_col is not None and priority_col < len(cells):
                    val = cells[priority_col].strip()
                    has_due_or_pri = bool(val) and not PLACEHOLDER_RE.search(val) and val.lower() not in ("-", "none", "n/a")
                item_entries.append((row_text, has_owner, has_due_or_pri))
                continue

        bm = BULLET_RE.match(ln)
        if bm:
            entry_text = bm.group(1).strip()
            has_owner = bool(OWNER_RE.search(entry_text))
            has_due_or_pri = bool(DUE_OR_PRIORITY_RE.search(entry_text))
            item_entries.append((entry_text, has_owner, has_due_or_pri))

    if not item_entries:
        # Ignore the pure-table header case if someone wrote prose without bullets/table
        if not table_lines:
            findings.append(Finding(
                severity="CRITICAL",
                code="EMPTY_ACTION_ITEMS",
                location=heading,
                evidence="Action Items section contains no bulleted or tabulated remediation items.",
                fix="Add concrete action items with an owner and due date or priority.",
            ))
        return

    for idx, (entry_text, has_owner, has_due_or_pri) in enumerate(item_entries, start=1):
        short = entry_text[:100]
        if not has_owner:
            findings.append(Finding(
                severity="CRITICAL",
                code="ACTION_ITEM_MISSING_OWNER",
                location=f"{heading} #{idx}",
                evidence=f"Missing explicit owner in action item: {short!r}",
                fix="Assign a specific owner (e.g., '@team-name' or 'Owner: <name>').",
            ))
        if not has_due_or_pri:
            findings.append(Finding(
                severity="CRITICAL",
                code="ACTION_ITEM_MISSING_DUE_OR_PRIORITY",
                location=f"{heading} #{idx}",
                evidence=f"Missing target date or priority in action item: {short!r}",
                fix="Add a due date (YYYY-MM-DD) or explicit priority (P0-P3).",
            ))


def audit_markdown(text: str) -> List[Finding]:
    findings: List[Finding] = []
    sections = parse_markdown_sections(text)

    found_sections: Dict[str, Tuple[str, str]] = {}
    for canonical_name, pat in REQUIRED_SECTIONS:
        heading, content = find_section_content(sections, pat)
        if heading is None:
            findings.append(Finding(
                severity="CRITICAL",
                code="MISSING_SECTION",
                location="document",
                evidence=f"Required section '{canonical_name}' not found.",
                fix=f"Add a '## {canonical_name}' section with verified details.",
            ))
        else:
            found_sections[canonical_name] = (heading, content or "")

    if "Timeline" in found_sections:
        t_heading, t_content = found_sections["Timeline"]
        has_time = bool(TIME_HHMM_RE.search(t_content))
        has_utc = bool(UTC_MARKER_RE.search(t_content))
        if not has_time or not has_utc:
            reason = "no HH:MM timestamps found" if not has_time else "timestamps omit explicit UTC/Z/+00:00 marker"
            findings.append(Finding(
                severity="MODERATE",
                code="MISSING_UTC_TIMESTAMP",
                location=t_heading,
                evidence=f"Timeline {reason}.",
                fix="Record every timeline event using explicit 24-hour UTC timestamps (e.g., '14:05 UTC' or '14:05Z').",
            ))

    if "Root Cause" in found_sections:
        rc_heading, rc_content = found_sections["Root Cause"]
        if not CONTRIBUTING_RE.search(rc_content):
            findings.append(Finding(
                severity="MINOR",
                code="MISSING_CONTRIBUTING_FACTORS",
                location=rc_heading,
                evidence="Root Cause section does not distinguish trigger from systemic cause or list contributing factors.",
                fix="Document the immediate trigger, systemic root cause, and contributing factors separately.",
            ))

    if "Action Items" in found_sections:
        ai_heading, ai_content = found_sections["Action Items"]
        audit_markdown_action_items(ai_content, ai_heading, findings)

    if not METRICS_RE.search(text):
        findings.append(Finding(
            severity="MINOR",
            code="MISSING_METRICS",
            location="document",
            evidence="Postmortem omits detection, mitigation, and recovery metrics (TTD/TTM/TTR).",
            fix="Add TTD, TTM, and TTR derived from the verified UTC timeline.",
        ))

    check_blame_language(text, "document", findings)
    check_placeholders(text, "document", findings)
    return findings


def audit_json(data: Any) -> List[Finding]:
    if not isinstance(data, dict):
        raise ValueError("JSON postmortem root must be an object.")
    findings: List[Finding] = []
    lowered = {str(k).strip().lower(): (k, v) for k, v in data.items()}

    def get_any(keys: Tuple[str, ...]) -> Tuple[Optional[str], Any]:
        for k in keys:
            if k in lowered:
                return lowered[k]
        return None, None

    summary_k, summary_v = get_any(("impact", "summary", "executive_summary", "overview"))
    timeline_k, timeline_v = get_any(("timeline", "chronology", "events"))
    rc_k, rc_v = get_any(("root_cause", "root_causes", "rca", "cause_analysis"))
    contrib_k, contrib_v = get_any(("contributing_factors", "factors"))
    metrics_k, metrics_v = get_any(("metrics", "slo_metrics"))
    ai_k, ai_v = get_any(("action_items", "remediation", "follow_ups", "preventive_actions"))

    def is_present(val: Any) -> bool:
        if val is None:
            return False
        if isinstance(val, str):
            return bool(val.strip())
        if isinstance(val, (list, dict)):
            return len(val) > 0
        return True

    for label, key, val in (
        ("Impact/Summary", summary_k, summary_v),
        ("Timeline", timeline_k, timeline_v),
        ("Root Cause", rc_k, rc_v),
        ("Action Items", ai_k, ai_v),
    ):
        if key is None or not is_present(val):
            findings.append(Finding(
                severity="CRITICAL",
                code="MISSING_SECTION",
                location="json",
                evidence=f"Required section '{label}' is missing or empty.",
                fix=f"Populate the '{label}' field with verified incident details.",
            ))

    if is_present(timeline_v):
        tl_text = json.dumps(timeline_v, ensure_ascii=False)
        has_time = bool(TIME_HHMM_RE.search(tl_text))
        has_utc = bool(UTC_MARKER_RE.search(tl_text))
        if not has_time or not has_utc:
            findings.append(Finding(
                severity="MODERATE",
                code="MISSING_UTC_TIMESTAMP",
                location=timeline_k or "timeline",
                evidence="Timeline entries lack HH:MM timestamps with explicit UTC/Z/+00:00 markers.",
                fix="Format timestamps as ISO-8601 UTC (e.g., '2026-04-01T14:05:00Z').",
            ))

    if is_present(rc_v) and not is_present(contrib_v) and not CONTRIBUTING_RE.search(json.dumps(rc_v, ensure_ascii=False)):
        findings.append(Finding(
            severity="MINOR",
            code="MISSING_CONTRIBUTING_FACTORS",
            location=rc_k or "root_cause",
            evidence="No contributing_factors field or trigger-vs-systemic distinction found.",
            fix="Add a 'contributing_factors' list describing conditions that amplified the outage.",
        ))

    if isinstance(ai_v, list) and ai_v:
        for idx, item in enumerate(ai_v, start=1):
            loc = f"{ai_k or 'action_items'}[{idx - 1}]"
            if isinstance(item, dict):
                low_item = {str(k).strip().lower(): v for k, v in item.items()}
                owner_val = str(low_item.get("owner") or low_item.get("assignee") or "").strip()
                due_val = str(
                    low_item.get("due_date")
                    or low_item.get("due")
                    or low_item.get("target_date")
                    or low_item.get("deadline")
                    or ""
                ).strip()
                pri_val = str(low_item.get("priority") or "").strip()
                if not owner_val or PLACEHOLDER_RE.search(owner_val):
                    findings.append(Finding(
                        severity="CRITICAL",
                        code="ACTION_ITEM_MISSING_OWNER",
                        location=loc,
                        evidence="Action item is missing a confirmed owner/assignee.",
                        fix="Set 'owner' to a concrete handle or team name.",
                    ))
                if (not due_val or PLACEHOLDER_RE.search(due_val)) and (not pri_val or PLACEHOLDER_RE.search(pri_val)):
                    findings.append(Finding(
                        severity="CRITICAL",
                        code="ACTION_ITEM_MISSING_DUE_OR_PRIORITY",
                        location=loc,
                        evidence="Action item is missing both target date and priority.",
                        fix="Set 'due_date' (YYYY-MM-DD) or 'priority' (P0-P3).",
                    ))
            elif isinstance(item, str):
                if not OWNER_RE.search(item):
                    findings.append(Finding(
                        severity="CRITICAL",
                        code="ACTION_ITEM_MISSING_OWNER",
                        location=loc,
                        evidence=f"Missing explicit owner in action item: {item[:100]!r}",
                        fix="Include '@owner' or convert to an object with an 'owner' key.",
                    ))
                if not DUE_OR_PRIORITY_RE.search(item):
                    findings.append(Finding(
                        severity="CRITICAL",
                        code="ACTION_ITEM_MISSING_DUE_OR_PRIORITY",
                        location=loc,
                        evidence=f"Missing due date or priority in action item: {item[:100]!r}",
                        fix="Include a YYYY-MM-DD date or P0-P3 priority.",
                    ))

    if not is_present(metrics_v) and not METRICS_RE.search(json.dumps(data, ensure_ascii=False)):
        findings.append(Finding(
            severity="MINOR",
            code="MISSING_METRICS",
            location="json",
            evidence="No TTD/TTM/TTR metrics field or duration references found.",
            fix="Add a 'metrics' object with ttd, ttm, and ttr values.",
        ))

    def walk_strings(obj: Any, path: str) -> None:
        if isinstance(obj, str):
            check_blame_language(obj, path, findings)
            check_placeholders(obj, path, findings)
        elif isinstance(obj, list):
            for i, elem in enumerate(obj):
                walk_strings(elem, f"{path}[{i}]")
        elif isinstance(obj, dict):
            for k, v in obj.items():
                walk_strings(v, f"{path}.{k}" if path else str(k))

    walk_strings(data, "")
    return findings


def summarize(findings: List[Finding]) -> Dict[str, Any]:
    counts = {
        "critical": sum(1 for f in findings if f.severity == "CRITICAL"),
        "moderate": sum(1 for f in findings if f.severity == "MODERATE"),
        "minor": sum(1 for f in findings if f.severity == "MINOR"),
    }
    if counts["critical"] > 0:
        verdict = "BLOCKED"
    elif counts["moderate"] > 0 or counts["minor"] > 0:
        verdict = "NEEDS-REVISION"
    else:
        verdict = "COMPLETE"
    return {
        "verdict": verdict,
        "counts": counts,
        "findings": [asdict(f) for f in findings],
    }


def render_text(report: Dict[str, Any], target: str, dry_run: bool) -> str:
    c = report["counts"]
    lines = [
        f"Incident Postmortem Audit - {target}",
        f"Verdict: {report['verdict']} | Dry-run: {dry_run}",
        f"Counts: critical={c['critical']} | moderate={c['moderate']} | minor={c['minor']}",
    ]
    if not report["findings"]:
        lines.append("Findings: None")
    else:
        lines.append("Findings:")
        for f in report["findings"]:
            lines.append(f"  [{f['severity']}] {f['code']} ({f['location']}): {f['evidence']} -> {f['fix']}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Audit blameless engineering incident postmortems offline.")
    parser.add_argument("target", help="Path to .md, .markdown, .txt, or .json postmortem document.")
    parser.add_argument("--format", choices=("json", "text"), default="text", help="Output format (default: text).")
    parser.add_argument("--dry-run", action="store_true", help="Always exit 0 after emitting audit findings.")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    target_path = Path(args.target)

    if not target_path.is_file():
        msg = f"Target postmortem file not found: {target_path}"
        if args.format == "json":
            print(json.dumps({"error": msg}, indent=2))
        else:
            print(f"Error: {msg}", file=sys.stderr)
        return 2

    try:
        raw_text = target_path.read_text(encoding="utf-8-sig")
        suffix = target_path.suffix.lower()
        if suffix == ".json":
            findings = audit_json(json.loads(raw_text))
        elif suffix in (".md", ".markdown", ".txt"):
            findings = audit_markdown(raw_text)
        else:
            raise ValueError(f"Unsupported extension {suffix!r}; expected .md, .markdown, .txt, or .json.")
    except Exception as exc:
        msg = f"Failed to parse postmortem {target_path}: {exc}"
        if args.format == "json":
            print(json.dumps({"error": msg}, indent=2))
        else:
            print(f"Error: {msg}", file=sys.stderr)
        return 2

    report = summarize(findings)
    report["target"] = str(target_path)
    report["dry_run"] = bool(args.dry_run)

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report, str(target_path), bool(args.dry_run)))

    if args.dry_run:
        return 0
    return 1 if report["counts"]["critical"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
