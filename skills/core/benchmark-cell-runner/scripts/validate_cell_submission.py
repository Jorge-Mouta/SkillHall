#!/usr/bin/env python3
"""Offline stdlib validator for SkillHall empirical cell submissions."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

SKILL_ID_RE = re.compile(r"^[a-z][a-z0-9-]*/[a-z][a-z0-9-]*$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
VALID_TIERS = {"frontier", "flagship", "small", "quantized"}
VALID_EFFORTS = {"none", "low", "medium", "high", "xhigh", "default", "unknown"}
MOCK_RE = re.compile(r"\bmock\b", re.IGNORECASE)
SECRET_RE = re.compile(r"(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|BEGIN PRIVATE KEY)")


def validate_submission(data: Any) -> Dict[str, Any]:
    findings: List[Dict[str, str]] = []

    if not isinstance(data, dict):
        return {
            "status": "FAIL",
            "blocker_count": 1,
            "warning_count": 0,
            "findings": [
                {
                    "severity": "BLOCKER",
                    "field": "$",
                    "message": "Submission root must be a JSON object.",
                }
            ],
        }

    def add(sev: str, field: str, msg: str) -> None:
        findings.append({"severity": sev, "field": field, "message": msg})

    if data.get("schema_version") != "1.0.0":
        add("BLOCKER", "schema_version", "schema_version must be '1.0.0'.")

    sid = data.get("skill_id")
    if not isinstance(sid, str) or not SKILL_ID_RE.fullmatch(sid):
        add("BLOCKER", "skill_id", "skill_id must match '<domain>/<name>'.")

    sha = data.get("skill_md_sha256")
    if not isinstance(sha, str) or not SHA256_RE.fullmatch(sha):
        add("BLOCKER", "skill_md_sha256", "skill_md_sha256 must be a 64-char lowercase hex digest.")

    for key in ("harness", "model"):
        val = data.get(key)
        if not isinstance(val, str) or len(val.strip()) < 2:
            add("BLOCKER", key, f"{key} must be a non-empty string.")
        elif MOCK_RE.search(val):
            add("BLOCKER", key, f"{key} contains forbidden 'mock' marker.")

    tier = data.get("model_tier")
    if tier not in VALID_TIERS:
        add("BLOCKER", "model_tier", f"model_tier must be one of {sorted(VALID_TIERS)}.")

    effort = data.get("reasoning_effort")
    if effort not in VALID_EFFORTS:
        add("BLOCKER", "reasoning_effort", f"reasoning_effort must be one of {sorted(VALID_EFFORTS)}.")

    k = data.get("k")
    if not isinstance(k, int) or isinstance(k, bool) or k < 3:
        add("BLOCKER", "k", "k must be an integer >= 3.")

    if data.get("blind_protocol_confirmed") is not True:
        add("WARNING", "blind_protocol_confirmed", "Set blind_protocol_confirmed to true to attest blind ordering.")

    no_trials = data.get("no_skill_trials")
    with_trials = data.get("with_skill_trials")
    for arm_name, trials in (("no_skill_trials", no_trials), ("with_skill_trials", with_trials)):
        if not isinstance(trials, list) or len(trials) < 3:
            add("BLOCKER", arm_name, f"{arm_name} must contain at least 3 trial objects.")
            continue
        if isinstance(k, int) and not isinstance(k, bool) and len(trials) < k:
            add("BLOCKER", arm_name, f"{arm_name} length ({len(trials)}) is less than k ({k}).")
        key_sets = []
        serialized = []
        for idx, tr in enumerate(trials):
            if not isinstance(tr, dict) or not tr:
                add("BLOCKER", f"{arm_name}[{idx}]", "Each trial must be a non-empty object mapping task_id -> response.")
                continue
            key_sets.append(set(tr.keys()))
            serialized.append(json.dumps(tr, sort_keys=True))
            for tid, resp in tr.items():
                if not isinstance(resp, str) or not resp.strip():
                    add("BLOCKER", f"{arm_name}[{idx}].{tid}", "Trial response must be a non-empty string.")
                elif SECRET_RE.search(resp):
                    add("BLOCKER", f"{arm_name}[{idx}].{tid}", "Possible secret or credential detected in response.")
        if key_sets and any(ks != key_sets[0] for ks in key_sets[1:]):
            add("BLOCKER", arm_name, f"Inconsistent task_id keys across {arm_name}.")
        if len(serialized) >= 3 and len(set(serialized)) == 1:
            add("WARNING", arm_name, f"All {len(serialized)} trials in {arm_name} are byte-identical.")

    if (
        isinstance(no_trials, list)
        and isinstance(with_trials, list)
        and no_trials
        and with_trials
        and isinstance(no_trials[0], dict)
        and isinstance(with_trials[0], dict)
    ):
        if set(no_trials[0].keys()) != set(with_trials[0].keys()):
            add("BLOCKER", "with_skill_trials", "Task IDs in with_skill_trials must match no_skill_trials.")

    trig = data.get("trigger_val")
    if not isinstance(trig, dict) or not trig:
        add("BLOCKER", "trigger_val", "trigger_val must be a non-empty map of T1..Tn -> boolean.")
    else:
        for tk, tv in trig.items():
            if not isinstance(tv, bool):
                add("BLOCKER", f"trigger_val.{tk}", "Every trigger classification must be a boolean.")

    blockers = sum(1 for f in findings if f["severity"] == "BLOCKER")
    warnings = sum(1 for f in findings if f["severity"] == "WARNING")
    return {
        "status": "PASS" if blockers == 0 else "FAIL",
        "blocker_count": blockers,
        "warning_count": warnings,
        "findings": findings,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate a SkillHall empirical cell submission JSON offline."
    )
    parser.add_argument("submission", help="Path to empirical-cell-submission.json")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--dry-run", action="store_true", help="Check file readability without failing on content")
    args = parser.parse_args(argv)

    path = Path(args.submission)
    if not path.is_file():
        err = {"status": "ERROR", "error": f"File not found: {path}"}
        print(json.dumps(err, indent=2) if args.format == "json" else f"ERROR: File not found: {path}")
        return 1

    if args.dry_run:
        res = {"mode": "dry-run", "status": "PASS", "file": str(path), "bytes": path.stat().st_size}
        print(json.dumps(res, indent=2) if args.format == "json" else f"DRY-RUN PASS: {path} ({res['bytes']} bytes)")
        return 0

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        err = {"status": "FAIL", "blocker_count": 1, "warning_count": 0, "findings": [{"severity": "BLOCKER", "field": "$", "message": f"Invalid JSON: {exc}"}]}
        print(json.dumps(err, indent=2) if args.format == "json" else f"STATUS: FAIL (invalid JSON: {exc})")
        return 1

    report = validate_submission(data)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"STATUS: {report['status']} (blockers={report['blocker_count']}, warnings={report['warning_count']})")
        for f in report["findings"]:
            print(f"[{f['severity']}] {f['field']}: {f['message']}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
