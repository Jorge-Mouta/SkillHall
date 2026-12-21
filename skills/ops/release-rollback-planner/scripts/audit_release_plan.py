#!/usr/bin/env python3
"""Deterministic, offline, read-only release and rollback plan auditor.

Python 3.10+ stdlib only. Never modifies files, executes commands, or accesses networks.

Checks Markdown or JSON release plans/runbooks for required fail-closed gates:
  - Pre-flight checks section/items (CRITICAL if missing)
  - Explicit rollback steps (CRITICAL if missing)
  - Explicit rollback trigger thresholds / abort criteria (CRITICAL if missing)
  - Pinned target version, commit SHA, or artifact hash (CRITICAL if unpinned or uses :latest/TBD/TODO)
  - Post-deploy smoke/health verification (MODERATE if missing)
  - Database/state reversibility note when migrations are referenced (MODERATE if missing)
  - Owner/on-call or RTO bound (MINOR if missing)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing file, or unreadable/malformed JSON
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)]|\[[ xX]\])\s+\S")

PREFLIGHT_HEADING_RE = re.compile(
    r"\b(?:pre[- ]?flight|pre[- ]?deploy(?:ment)?|readiness\s+checks?|release\s+gates?|checklist)\b",
    re.IGNORECASE,
)
ROLLBACK_HEADING_RE = re.compile(
    r"\b(?:roll[- ]?back|revert|back[- ]?out|recovery\s+steps?|undo)\b",
    re.IGNORECASE,
)
TRIGGER_HEADING_RE = re.compile(
    r"\b(?:trigger|abort|stop\s+condition|go\s*/\s*no[- ]?go|escalation\s+criteria)\b",
    re.IGNORECASE,
)
SMOKE_HEADING_RE = re.compile(
    r"\b(?:smoke|health|probe|canary|post[- ]?deploy|verification|monitoring|validation)\b",
    re.IGNORECASE,
)
DB_HEADING_RE = re.compile(
    r"\b(?:database|schema|migration|reversib|state|backfill)\b",
    re.IGNORECASE,
)

TRIGGER_CONTENT_RE = re.compile(
    r"\b(?:trigger|abort|halt|stop\s+rollout|auto[- ]?rollback|revert\s+if|rollback\s+if|rollback\s+when)\b",
    re.IGNORECASE,
)
THRESHOLD_SIGNAL_RE = re.compile(
    r"(?:\d+(?:\.\d+)?\s*(?:%|ms|s|sec|seconds?|m|min|minutes?|x|req/s|errors?)|"
    r"[<>]=?\s*\d+|\b(?:5xx|4xx|p95|p99|error\s+rate|latency|consecutive\s+fail)\b)",
    re.IGNORECASE,
)

SMOKE_CONTENT_RE = re.compile(
    r"\b(?:smoke\s+test|health\s*check|health\s*probe|readiness\s*probe|liveness\s*probe|"
    r"canary|/health|/ready|/readyz|/livez|synthetic\s+check|post[- ]?deploy\s+verif)\b",
    re.IGNORECASE,
)

MIGRATION_REF_RE = re.compile(
    r"\b(?:migration|migrations|alembic|prisma|flyway|liquibase|schema\s+change|"
    r"alter\s+table|drop\s+column|db\s+migration|database\s+schema)\b",
    re.IGNORECASE,
)
REVERSIBILITY_NOTE_RE = re.compile(
    r"\b(?:reversible|irreversible|expand[- ]and[- ]contract|backward[- ]compatib|"
    r"backwards[- ]compatib|forward[- ]fix|downgrade|down\s+migration|snapshot|restore|"
    r"point[- ]in[- ]time|pitr|no\s+destructive)\b",
    re.IGNORECASE,
)

OWNER_OR_RTO_RE = re.compile(
    r"\b(?:owner|on[- ]?call|release\s+driver|incident\s+commander|rto|recovery\s+time)\b",
    re.IGNORECASE,
)

SEMVER_RE = re.compile(r"\bv?\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?\b")
SHA256_RE = re.compile(r"\bsha256:[0-9a-fA-F]{12,64}\b")
COMMIT_SHA_RE = re.compile(r"\b(?=[0-9a-fA-F]{7,40}\b)(?=.*\d)(?=.*[a-fA-F])[0-9a-fA-F]{7,40}\b")

MUTABLE_TAG_RE = re.compile(r":(?:latest|edge|nightly|main|master)\b", re.IGNORECASE)
PLACEHOLDER_RE = re.compile(
    r"(?:\b(?:TBD|TODO|FIXME|UNPINNED|CHANGEME)\b|<\s*(?:version|sha|commit|digest|tag|hash)\s*>)",
    re.IGNORECASE,
)
NEGATION_PREFIX_RE = re.compile(
    r"\b(?:no|not|never|avoid|ban|banned|forbid|forbidden|without|reject|disallow)\b",
    re.IGNORECASE,
)


@dataclass
class Finding:
    severity: str
    code: str
    section: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Offline release and rollback plan auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "plan_path",
        help="Path to a Markdown or JSON release plan / runbook file.",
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


def _flatten_to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, list):
        return "\n".join(_flatten_to_text(item) for item in value if _flatten_to_text(item))
    if isinstance(value, dict):
        parts: List[str] = []
        for k, v in value.items():
            sub = _flatten_to_text(v)
            if sub:
                parts.append(f"{k}: {sub}")
        return "\n".join(parts)
    return str(value)


def _has_actionable_content(text: str) -> bool:
    cleaned = text.strip()
    if not cleaned:
        return False
    if cleaned.lower() in {"none", "n/a", "na", "tbd", "todo", "nil", "null", "[]", "{}"}:
        return False
    return bool(re.search(r"[a-zA-Z0-9]", cleaned))


def _find_unpinned_tokens(text: str) -> List[str]:
    hits: List[str] = []
    for line in text.splitlines():
        low = line.strip()
        if not low:
            continue
        mutable_matches = MUTABLE_TAG_RE.findall(line)
        for tok in mutable_matches:
            # Skip explicit policy lines like "Never deploy :latest"
            if NEGATION_PREFIX_RE.search(line) and "image" not in low.lower() and "tag:" not in low.lower():
                continue
            hits.append(tok)
        placeholder_matches = PLACEHOLDER_RE.findall(line)
        for tok in placeholder_matches:
            hits.append(tok)
    deduped: List[str] = []
    for item in hits:
        if item not in deduped:
            deduped.append(item)
    return deduped


def _has_pinned_identifier(text: str) -> bool:
    return bool(SHA256_RE.search(text) or SEMVER_RE.search(text) or COMMIT_SHA_RE.search(text))


def _parse_markdown_sections(text: str) -> List[Tuple[str, str]]:
    """Parse Markdown headings into (heading_title, body_text) pairs, ignoring fenced code headings."""
    sections: List[Tuple[str, str]] = []
    current_title = "document"
    current_lines: List[str] = []
    in_fence = False

    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            current_lines.append(line)
            continue
        if not in_fence:
            match = HEADING_RE.match(line)
            if match:
                if current_lines or current_title != "document":
                    sections.append((current_title, "\n".join(current_lines).strip()))
                current_title = match.group(2).strip()
                current_lines = []
                continue
        current_lines.append(line)

    if current_lines or current_title != "document":
        sections.append((current_title, "\n".join(current_lines).strip()))
    return sections


def _audit_json_plan(data: Any) -> Tuple[List[Finding], bool]:
    findings: List[Finding] = []
    if not isinstance(data, dict):
        return (
            [
                Finding(
                    severity="CRITICAL",
                    code="INVALID_PLAN_STRUCTURE",
                    section="root",
                    message="JSON release plan must be an object containing release gate fields.",
                    suggestion="Provide keys for version/artifact, preflight, rollback, triggers, and smoke_checks.",
                )
            ],
            False,
        )

    full_text = _flatten_to_text(data)
    key_map = {k.lower(): v for k, v in data.items()}

    def pick_values(aliases: Sequence[str]) -> str:
        chunks: List[str] = []
        for alias in aliases:
            if alias in key_map:
                chunks.append(_flatten_to_text(key_map[alias]))
        return "\n".join(chunks).strip()

    # 1. Pre-flight
    preflight_text = pick_values(
        ("preflight", "pre_flight", "preflight_checks", "pre_flight_checks", "pre_deploy", "pre_deploy_checks", "checklist")
    )
    if not _has_actionable_content(preflight_text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_PREFLIGHT",
                section="preflight",
                message="Release plan is missing pre-flight checks.",
                suggestion="Add CI verification, config parity, backup confirmation, and owner sign-off items.",
            )
        )

    # 2. Rollback steps
    rollback_raw = None
    for alias in ("rollback", "rollback_plan", "rollback_steps", "revert", "backout"):
        if alias in key_map:
            rollback_raw = key_map[alias]
            break
    rollback_text = ""
    trigger_text_from_rollback = ""
    if isinstance(rollback_raw, dict):
        for rk, rv in rollback_raw.items():
            rk_low = rk.lower()
            if "trigger" in rk_low or "abort" in rk_low or "criteria" in rk_low or "threshold" in rk_low:
                trigger_text_from_rollback += "\n" + _flatten_to_text(rv)
            else:
                rollback_text += "\n" + _flatten_to_text(rv)
    else:
        rollback_text = _flatten_to_text(rollback_raw)

    if not _has_actionable_content(rollback_text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_ROLLBACK_STEPS",
                section="rollback",
                message="Release plan is missing explicit rollback steps.",
                suggestion="Document ordered commands or traffic-shift steps to restore the previous known-good version.",
            )
        )

    # 3. Rollback triggers
    triggers_text = (
        pick_values(("triggers", "rollback_triggers", "abort_criteria", "abort_triggers", "stop_conditions"))
        + "\n"
        + trigger_text_from_rollback
    ).strip()
    has_trigger = _has_actionable_content(triggers_text) and bool(THRESHOLD_SIGNAL_RE.search(triggers_text))
    if not has_trigger:
        fallback_trigger = bool(TRIGGER_CONTENT_RE.search(full_text) and THRESHOLD_SIGNAL_RE.search(full_text))
        if not fallback_trigger:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_ROLLBACK_TRIGGERS",
                    section="triggers",
                    message="Release plan lacks explicit rollback trigger thresholds or abort criteria.",
                    suggestion="Add numeric stop conditions (e.g. 5xx error rate > 1% for 5m, p99 latency breach, failed smoke probe).",
                )
            )

    # 4. Version / commit / artifact pin
    version_text = pick_values(
        ("version", "target_version", "artifact", "image", "commit", "commit_sha", "digest", "release", "tag")
    )
    unpinned_hits = _find_unpinned_tokens(version_text if version_text else full_text)
    if not version_text or not _has_pinned_identifier(version_text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNPINNED_VERSION",
                section="version",
                message="Release plan is missing a pinned target version, commit SHA, or sha256 artifact digest.",
                suggestion="Pin an exact semver, commit SHA (>=7 hex chars), or immutable sha256 digest.",
            )
        )
    elif unpinned_hits:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNPINNED_VERSION",
                section="version",
                message=f"Release plan contains unpinned or placeholder reference(s): {', '.join(unpinned_hits)}.",
                suggestion="Replace mutable tags and placeholders with immutable versions, commit SHAs, or digests.",
            )
        )

    # 5. Post-deploy smoke/health verification
    smoke_text = pick_values(
        ("smoke", "smoke_checks", "smoke_tests", "health_checks", "health_probes", "verification", "canary", "post_deploy")
    )
    if not (_has_actionable_content(smoke_text) or SMOKE_CONTENT_RE.search(full_text)):
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_SMOKE_VERIFICATION",
                section="smoke_checks",
                message="Release plan lacks post-deploy smoke test or health probe verification.",
                suggestion="Define readiness/liveness probe checks, synthetic smoke assertions, and a canary bake window.",
            )
        )

    # 6. DB reversibility note when migrations referenced
    references_migrations = bool(MIGRATION_REF_RE.search(full_text))
    db_text = pick_values(("database", "db", "migrations", "schema", "reversibility", "database_reversibility"))
    if references_migrations and not (
        REVERSIBILITY_NOTE_RE.search(db_text) or REVERSIBILITY_NOTE_RE.search(full_text)
    ):
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_DB_REVERSIBILITY_NOTE",
                section="database",
                message="Release plan references migrations/schema changes without an explicit reversibility note.",
                suggestion="State whether changes are backward-compatible/expand-only, require forward-fix, or rely on a snapshot restore.",
            )
        )

    # 7. Owner / RTO note
    owner_rto_text = pick_values(("owner", "on_call", "oncall", "rto", "recovery_time_objective"))
    if not (_has_actionable_content(owner_rto_text) or OWNER_OR_RTO_RE.search(full_text)):
        findings.append(
            Finding(
                severity="MINOR",
                code="MISSING_OWNER_OR_RTO",
                section="metadata",
                message="Release plan does not name a release owner/on-call responder or target RTO bound.",
                suggestion="Add an accountable release owner and target Recovery Time Objective (e.g. RTO <= 10m).",
            )
        )

    return findings, references_migrations


def _audit_markdown_plan(text: str) -> Tuple[List[Finding], bool]:
    findings: List[Finding] = []
    sections = _parse_markdown_sections(text)

    preflight_bodies: List[str] = []
    rollback_bodies: List[str] = []
    trigger_bodies: List[str] = []
    smoke_bodies: List[str] = []
    db_bodies: List[str] = []

    for title, body in sections:
        if PREFLIGHT_HEADING_RE.search(title):
            preflight_bodies.append(body)
        if ROLLBACK_HEADING_RE.search(title):
            rollback_bodies.append(body)
        if TRIGGER_HEADING_RE.search(title):
            trigger_bodies.append(body)
        if SMOKE_HEADING_RE.search(title):
            smoke_bodies.append(body)
        if DB_HEADING_RE.search(title):
            db_bodies.append(body)

    preflight_combined = "\n".join(preflight_bodies)
    rollback_combined = "\n".join(rollback_bodies)
    trigger_combined = "\n".join(trigger_bodies)
    smoke_combined = "\n".join(smoke_bodies)
    db_combined = "\n".join(db_bodies)

    # 1. Pre-flight checks
    if not _has_actionable_content(preflight_combined):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_PREFLIGHT",
                section="pre-flight",
                message="Release plan is missing a pre-flight checks section with actionable items.",
                suggestion="Add a '## Pre-Flight Checks' section covering CI status, config parity, backups, and sign-off.",
            )
        )

    # 2. Rollback steps
    has_rollback_steps = _has_actionable_content(rollback_combined) and (
        any(LIST_ITEM_RE.match(ln) for ln in rollback_combined.splitlines())
        or "```" in rollback_combined
        or len(rollback_combined.split()) >= 8
    )
    if not has_rollback_steps:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_ROLLBACK_STEPS",
                section="rollback",
                message="Release plan is missing explicit rollback steps.",
                suggestion="Add a '## Rollback Steps' section listing ordered commands or traffic-shift actions to revert.",
            )
        )

    # 3. Rollback trigger thresholds
    has_trigger_section = _has_actionable_content(trigger_combined) and bool(THRESHOLD_SIGNAL_RE.search(trigger_combined))
    has_inline_trigger = bool(
        TRIGGER_CONTENT_RE.search(rollback_combined) and THRESHOLD_SIGNAL_RE.search(rollback_combined)
    ) or bool(TRIGGER_CONTENT_RE.search(text) and THRESHOLD_SIGNAL_RE.search(text))
    if not (has_trigger_section or has_inline_trigger):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_ROLLBACK_TRIGGERS",
                section="rollback-triggers",
                message="Release plan lacks explicit rollback trigger thresholds or abort criteria.",
                suggestion="Specify numeric stop conditions (e.g. 5xx error rate > 1% for 5m, p99 latency > 500ms, failed probe).",
            )
        )

    # 4. Pinned version / commit / artifact hash
    unpinned_hits = _find_unpinned_tokens(text)
    if not _has_pinned_identifier(text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNPINNED_VERSION",
                section="version",
                message="Release plan does not pin a target version, commit SHA, or sha256 artifact digest.",
                suggestion="Pin an exact semver, commit SHA (>=7 hex chars), or immutable sha256 digest.",
            )
        )
    elif unpinned_hits:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNPINNED_VERSION",
                section="version",
                message=f"Release plan contains unpinned or placeholder reference(s): {', '.join(unpinned_hits)}.",
                suggestion="Replace mutable tags (:latest, :main, :edge) and TBD/TODO placeholders with immutable pins.",
            )
        )

    # 5. Post-deploy smoke / health verification
    if not (_has_actionable_content(smoke_combined) or SMOKE_CONTENT_RE.search(text)):
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_SMOKE_VERIFICATION",
                section="verification",
                message="Release plan lacks post-deploy smoke test or health probe verification.",
                suggestion="Add readiness/liveness probe checks, synthetic smoke tests, and a canary bake window.",
            )
        )

    # 6. DB / state reversibility note when migrations are referenced
    references_migrations = bool(MIGRATION_REF_RE.search(text))
    if references_migrations and not (
        REVERSIBILITY_NOTE_RE.search(db_combined) or REVERSIBILITY_NOTE_RE.search(text)
    ):
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_DB_REVERSIBILITY_NOTE",
                section="database",
                message="Release plan references migrations/schema changes without an explicit reversibility note.",
                suggestion="Document backward compatibility, expand-and-contract safety, forward-fix plan, or snapshot restore path.",
            )
        )

    # 7. Owner / RTO note
    if not OWNER_OR_RTO_RE.search(text):
        findings.append(
            Finding(
                severity="MINOR",
                code="MISSING_OWNER_OR_RTO",
                section="metadata",
                message="Release plan does not name a release owner/on-call responder or target RTO bound.",
                suggestion="Record the release driver, on-call responder, and target RTO (e.g. RTO <= 10m).",
            )
        )

    return findings, references_migrations


def audit_plan_file(plan_path: Path, dry_run: bool) -> Tuple[Optional[Dict[str, object]], Optional[str]]:
    try:
        raw_text = plan_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        return None, f"could not read plan file: {exc}"

    is_json = plan_path.suffix.lower() == ".json"
    if is_json:
        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            return None, f"invalid JSON in release plan: {exc}"
        findings, references_migrations = _audit_json_plan(data)
        plan_format = "json"
    else:
        findings, references_migrations = _audit_markdown_plan(raw_text)
        plan_format = "markdown"

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.section))

    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif findings:
        status = "findings"
    else:
        status = "ready"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1

    return (
        {
            "status": status,
            "dry_run": dry_run,
            "target": plan_path.as_posix(),
            "plan_format": plan_format,
            "references_migrations": references_migrations,
            "summary": {
                "total_findings": len(findings),
                "critical": counts["CRITICAL"],
                "moderate": counts["MODERATE"],
                "minor": counts["MINOR"],
            },
            "findings": [asdict(item) for item in findings],
            "exit_code": exit_code,
        },
        None,
    )


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Release & Rollback Plan Audit: {report['target']}",
        (
            f"Status: {report['status']} | Format: {report['plan_format']} | "
            f"Dry-run: {report['dry_run']} | Migrations referenced: {report['references_migrations']}"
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
                f"{item['severity']} | {item['code']} | {item['section']} | {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    plan_path = Path(args.plan_path).resolve()
    if not plan_path.exists() or not plan_path.is_file():
        sys.stderr.write(f"error: plan path does not exist or is not a file: {args.plan_path}\n")
        return 2

    report, err = audit_plan_file(plan_path=plan_path, dry_run=args.dry_run)
    if err or report is None:
        sys.stderr.write(f"error: {err}\n")
        return 2

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
