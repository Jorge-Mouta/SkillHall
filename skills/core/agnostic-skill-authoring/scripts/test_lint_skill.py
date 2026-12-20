#!/usr/bin/env python3
"""Deterministic self-test suite for agnostic-skill-authoring v2.2.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import lint_skill  # noqa: E402


def evaluate_fixture(target_dir: Path, expected_path: Path) -> Dict[str, Any]:
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    findings = lint_skill.lint_skill_dir(target_dir)
    blockers = [f for f in findings if f.severity.startswith("[BLOCKER")]
    warnings = [f for f in findings if f.severity == "[WARN]"]
    status = "PASS" if not blockers else "FAIL"

    errors: List[str] = []
    if status != expected["expected_status"]:
        errors.append(f"Expected status {expected['expected_status']}, got {status}")
    if "max_blockers" in expected and len(blockers) > expected["max_blockers"]:
        errors.append(f"Expected <= {expected['max_blockers']} blockers, got {len(blockers)}")
    if "min_blockers" in expected and len(blockers) < expected["min_blockers"]:
        errors.append(f"Expected >= {expected['min_blockers']} blockers, got {len(blockers)}")
    if "max_warnings" in expected and len(warnings) > expected["max_warnings"]:
        errors.append(f"Expected <= {expected['max_warnings']} warnings, got {len(warnings)}")

    for req in expected.get("required_findings", []):
        matched = any(
            (req.get("severity") is None or f.severity == req["severity"])
            and (req.get("file") is None or f.file == req["file"])
            and (req.get("message_contains") is None or req["message_contains"] in f.message)
            for f in findings
        )
        if not matched:
            errors.append(f"Missing required finding: {req}")

    return {
        "name": target_dir.name,
        "passed": len(errors) == 0,
        "status": status,
        "blocker_count": len(blockers),
        "warning_count": len(warnings),
        "errors": errors,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run deterministic self-tests for agnostic-skill-authoring.")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    parser.add_argument("--dry-run", action="store_true", help="Read-only test mode (default behavior)")
    args = parser.parse_args(argv)

    results: List[Dict[str, Any]] = []

    # 1. Canonical skill self-lint (including train/val trigger-suite and oracle-verified eval-suite)
    canonical_findings = lint_skill.lint_skill_dir(SKILL_ROOT)
    c_blockers = [f for f in canonical_findings if f.severity.startswith("[BLOCKER")]
    c_warnings = [f for f in canonical_findings if f.severity == "[WARN]"]
    c_errors: List[str] = []
    if c_blockers:
        c_errors.append(f"Canonical skill has {len(c_blockers)} blocker(s): {[f.message for f in c_blockers]}")
    if c_warnings:
        c_errors.append(f"Canonical skill has {len(c_warnings)} warning(s): {[f.message for f in c_warnings]}")
    results.append({
        "name": "canonical-self-lint",
        "passed": len(c_errors) == 0,
        "blocker_count": len(c_blockers),
        "warning_count": len(c_warnings),
        "errors": c_errors,
    })

    # 2. Fixture contract checks
    fixtures_root = SKILL_ROOT / "fixtures"
    for exp_file in sorted(fixtures_root.glob("*/expected.json")):
        results.append(evaluate_fixture(exp_file.parent, exp_file))

    all_passed = all(r["passed"] for r in results)

    if args.format == "json":
        print(json.dumps({"overall": "PASS" if all_passed else "FAIL", "results": results}, indent=2))
    else:
        print(f"OVERALL: {'PASS' if all_passed else 'FAIL'}")
        for r in results:
            mark = "PASS" if r["passed"] else "FAIL"
            print(f"  [{mark}] {r['name']}")
            for err in r["errors"]:
                print(f"    - {err}")

    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
