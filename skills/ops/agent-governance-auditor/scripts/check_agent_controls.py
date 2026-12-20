#!/usr/bin/env python3
"""Offline JSON manifest checker for autonomous AI agent governance controls.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

ROLLING_ALIAS_RE = re.compile(r"(?i)(^|[-_:])(latest|preview|auto|default)$")
HIGH_IMPACT_TOOLS = {"send_email", "http_post", "db_write", "execute_shell", "transfer_funds", "delete_record"}


def audit_manifest(data: Dict[str, object]) -> Dict[str, object]:
    findings: List[Dict[str, str]] = []

    model_id = str(data.get("model_id", "")).strip()
    if not model_id or ROLLING_ALIAS_RE.search(model_id):
        findings.append({
            "severity": "BLOCKER-GOV",
            "domain": "VENDOR-CHANGE-CONTROL",
            "evidence": f"model_id={model_id!r}",
            "fix": "Pin model_id to an immutable dated snapshot.",
        })

    if not data.get("prompt_sha256") and not data.get("prompt_version"):
        findings.append({
            "severity": "MAJOR",
            "domain": "LOGIC-DOCUMENTATION",
            "evidence": "Missing prompt_version / prompt_sha256",
            "fix": "Pin versioned system prompt with SHA-256 hash.",
        })

    max_iters = data.get("max_iterations")
    if not isinstance(max_iters, int) or max_iters <= 0 or max_iters > 100:
        findings.append({
            "severity": "BLOCKER-GOV",
            "domain": "ACTION-SCOPE",
            "evidence": f"max_iterations={max_iters!r}",
            "fix": "Configure explicit integer max_iterations within bounded range (1..100).",
        })

    if not data.get("kill_switch_enabled"):
        findings.append({
            "severity": "BLOCKER-GOV",
            "domain": "ACTION-SCOPE",
            "evidence": "kill_switch_enabled is false or missing",
            "fix": "Implement and test an immediate kill switch.",
        })

    tools = set(str(t) for t in (data.get("tools") or []))
    risky = sorted(tools & HIGH_IMPACT_TOOLS)
    approval_tools = set(str(t) for t in (data.get("human_approval_required_for") or []))
    unapproved_risky = [t for t in risky if t not in approval_tools]
    if unapproved_risky:
        findings.append({
            "severity": "BLOCKER-GOV",
            "domain": "COMBINED-ACTION-SCOPE",
            "evidence": f"High-impact tools without approval gate: {unapproved_risky}",
            "fix": "Require human approval checkpoint for external/destructive tools.",
        })

    if not data.get("audit_log_sink"):
        findings.append({
            "severity": "MAJOR",
            "domain": "AUDIT-TRAIL",
            "evidence": "Missing audit_log_sink",
            "fix": "Enable immutable decision and tool-call logging from day one.",
        })

    blockers = sum(1 for f in findings if f["severity"] == "BLOCKER-GOV")
    majors = sum(1 for f in findings if f["severity"] == "MAJOR")
    verdict = "HOLD-DEPLOYMENT" if blockers else ("CONDITIONAL-PILOT" if majors else "READY")
    return {
        "verdict": verdict,
        "blocker_count": blockers,
        "major_count": majors,
        "findings": findings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check AI agent manifest for governance controls.")
    parser.add_argument("target", help="Path to agent governance JSON manifest")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only check (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.is_file():
        print(f"ERROR: Manifest file not found: {target}", file=sys.stderr)
        return 2

    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON: {exc}", file=sys.stderr)
        return 2

    report = audit_manifest(data)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"VERDICT: {report['verdict']} | blockers={report['blocker_count']} | majors={report['major_count']}")
        for f in report["findings"]:
            print(f"  [{f['severity']}] {f['domain']}: {f['evidence']} -> {f['fix']}")
    return 0 if report["verdict"] == "READY" else 1


if __name__ == "__main__":
    sys.exit(main())
