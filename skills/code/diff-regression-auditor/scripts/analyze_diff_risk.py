#!/usr/bin/env python3
"""Offline unified-diff risk analyzer for code reviews.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

ADDED_RISKS = [
    ("SILENT-FAILURE", "BLOCKER", re.compile(r"^\+\s*except(\s+Exception)?\s*:\s*(pass|return\s+None)?\s*$")),
    ("DEBUG-LEFTOVER", "MINOR", re.compile(r"^\+.*\b(breakpoint\(\)|pdb\.set_trace\(\)|console\.log\()")),
    ("TODO-STUB", "MAJOR", re.compile(r"^\+.*\b(TODO|FIXME|NotImplementedError)\b")),
]

DELETED_RISKS = [
    ("REMOVED-GUARD", "MAJOR", re.compile(r"^-\s*(if\s+.*(is\s+None|==\s*None|not\s+)|assert\s+|raise\s+)")),
    ("SIGNATURE-CHANGE", "MAJOR", re.compile(r"^-\s*(def |async def |function |export function )")),
]


def analyze_diff(text: str) -> Dict[str, object]:
    current_file = "<unknown>"
    touched_files: List[str] = []
    findings: List[Dict[str, object]] = []
    code_files = 0
    test_files = 0

    for idx, line in enumerate(text.splitlines(), start=1):
        if line.startswith("+++ b/"):
            current_file = line[6:].strip()
            if current_file not in touched_files:
                touched_files.append(current_file)
                low = current_file.lower()
                if "test" in low or "spec" in low or "fixture" in low:
                    test_files += 1
                else:
                    code_files += 1
            continue
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+"):
            for cls, sev, pat in ADDED_RISKS:
                if pat.search(line):
                    findings.append({"severity": sev, "class": cls, "location": f"{current_file}:diff:{idx}", "line": line[:120]})
        elif line.startswith("-"):
            for cls, sev, pat in DELETED_RISKS:
                if pat.search(line):
                    findings.append({"severity": sev, "class": cls, "location": f"{current_file}:diff:{idx}", "line": line[:120]})

    if code_files > 0 and test_files == 0:
        findings.append({
            "severity": "MAJOR",
            "class": "TEST-GAP",
            "location": "<diff>",
            "line": f"{code_files} non-test file(s) changed with 0 test files updated.",
        })

    blockers = sum(1 for f in findings if f["severity"] == "BLOCKER")
    majors = sum(1 for f in findings if f["severity"] == "MAJOR")
    verdict = "BLOCK" if blockers else ("REQUEST-CHANGES" if majors else "APPROVE")
    return {
        "files_touched": touched_files,
        "code_files": code_files,
        "test_files": test_files,
        "verdict": verdict,
        "findings": findings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze a unified git diff for regression risks.")
    parser.add_argument("target", help="Path to unified diff / patch file")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only analysis (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.is_file():
        print(f"ERROR: Diff file not found: {target}", file=sys.stderr)
        return 2

    report = analyze_diff(target.read_text(encoding="utf-8", errors="replace"))
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"VERDICT: {report['verdict']} | files={len(report['files_touched'])} | findings={len(report['findings'])}")
        for f in report["findings"]:
            print(f"  [{f['severity']}] {f['class']} {f['location']}: {f['line']}")
    return 0 if report["verdict"] == "APPROVE" else 1


if __name__ == "__main__":
    sys.exit(main())
