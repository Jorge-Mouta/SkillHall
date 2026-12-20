#!/usr/bin/env python3
"""Offline validator for 5-stage concept development dossiers.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

REQUIRED_SECTIONS = [
    "## 1. Source Notes",
    "## 2. Claim",
    "## 3. Mechanism",
    "## 4. Gaps",
    "## 5. Development",
]
ANCHOR_RE = re.compile(r"[A-Za-z0-9_./-]+\.[A-Za-z0-9]+:\d+")
PLACEHOLDER_RE = re.compile(r"(?<!\w)_{3,}(?!\w)|\b(?:TBD|TODO|FIXME|PLACEHOLDER)\b")


def validate_dossier(path: Path) -> Dict[str, object]:
    text = path.read_text(encoding="utf-8", errors="replace")
    findings: List[Dict[str, str]] = []
    positions: List[int] = []

    for sec in REQUIRED_SECTIONS:
        idx = text.find(sec)
        if idx == -1:
            findings.append({"severity": "BLOCKER-STAGE", "detail": f"Missing required section: {sec}"})
        else:
            positions.append(idx)

    if len(positions) == len(REQUIRED_SECTIONS) and positions != sorted(positions):
        findings.append({"severity": "BLOCKER-ORDER", "detail": "Required 5 stages appear out of order."})

    # Extract section slices when all 5 exist in order
    if len(positions) == len(REQUIRED_SECTIONS) and positions == sorted(positions):
        bounds = positions + [len(text)]
        slices = {
            REQUIRED_SECTIONS[i]: text[bounds[i] + len(REQUIRED_SECTIONS[i]):bounds[i + 1]].strip()
            for i in range(len(REQUIRED_SECTIONS))
        }
        for sec, body in slices.items():
            if len(body) < 20:
                findings.append({"severity": "BLOCKER-EMPTY", "detail": f"Section too thin/empty: {sec}"})

        if not ANCHOR_RE.search(slices["## 1. Source Notes"]):
            findings.append({"severity": "BLOCKER-ANCHOR", "detail": "Stage 1 lacks a `file:line` source anchor."})

        claim_body = slices["## 2. Claim"].lower()
        if "scope" not in claim_body or "boundary" not in claim_body:
            findings.append({"severity": "BLOCKER-SCOPE", "detail": "Stage 2 must state both Scope and Boundary."})

        if "[OPEN-GAP]" not in slices["## 4. Gaps"] and "none" not in slices["## 4. Gaps"].lower():
            findings.append({"severity": "MAJOR-GAPS", "detail": "Stage 4 should enumerate `[OPEN-GAP]` items or explicitly justify `None`."})

    for idx, line in enumerate(text.splitlines(), start=1):
        if PLACEHOLDER_RE.search(line):
            findings.append({"severity": "BLOCKER-PLACEHOLDER", "detail": f"Unresolved placeholder at line {idx}: {line.strip()[:80]}"})

    blockers = [f for f in findings if f["severity"].startswith("BLOCKER")]
    return {
        "file": path.name,
        "status": "PASS" if not blockers else "FAIL",
        "blocker_count": len(blockers),
        "finding_count": len(findings),
        "findings": findings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a 5-stage concept-development dossier.")
    parser.add_argument("target", help="Path to concept dossier Markdown file")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only validation (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.is_file():
        print(f"ERROR: Dossier file not found: {target}", file=sys.stderr)
        return 2

    report = validate_dossier(target)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"STATUS: {report['status']} | file={report['file']} | blockers={report['blocker_count']}")
        for f in report["findings"]:
            print(f"  [{f['severity']}] {f['detail']}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
