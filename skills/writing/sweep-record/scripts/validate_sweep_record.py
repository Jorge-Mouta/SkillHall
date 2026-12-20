#!/usr/bin/env python3
"""Offline validator & rollup aggregator for canonical sweep records.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set

META_RE = re.compile(r"^-\s+\*\*(Sweep-ID|Date|Scope|Pass-Type|Status):\*\*\s*(.+?)\s*$")
SWEEP_ID_RE = re.compile(r"^SWEEP-\d{3,}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REQUIRED_HEADINGS = [
    "## Findings",
    "## What's Good",
    "## What's Missing",
    "## Flags for the Author",
]
LOC_RE = re.compile(r"[A-Za-z0-9_./-]+\.[A-Za-z0-9]+:\d+")


def validate_one(path: Path) -> Dict[str, object]:
    text = path.read_text(encoding="utf-8", errors="replace")
    meta: Dict[str, str] = {}
    for line in text.splitlines()[:25]:
        m = META_RE.match(line)
        if m:
            meta[m.group(1)] = m.group(2).strip()

    errors: List[str] = []
    sweep_id = meta.get("Sweep-ID", "")
    if not SWEEP_ID_RE.match(sweep_id):
        errors.append(f"Invalid or missing Sweep-ID: {sweep_id!r}")
    if not ISO_DATE_RE.match(meta.get("Date", "")):
        errors.append(f"Invalid or missing ISO Date: {meta.get('Date', '')!r}")
    for req_k in ("Scope", "Pass-Type", "Status"):
        if not meta.get(req_k):
            errors.append(f"Missing metadata field: {req_k}")

    positions: List[int] = []
    for h in REQUIRED_HEADINGS:
        idx = text.find(h)
        if idx == -1:
            errors.append(f"Missing required section: {h}")
        else:
            positions.append(idx)

    if len(positions) == len(REQUIRED_HEADINGS) and positions != sorted(positions):
        errors.append("Required sections appear out of canonical order.")

    open_flags = 0
    finding_rows = 0
    if len(positions) == len(REQUIRED_HEADINGS) and positions == sorted(positions):
        bounds = positions + [len(text)]
        sections = {
            REQUIRED_HEADINGS[i]: text[bounds[i] + len(REQUIRED_HEADINGS[i]):bounds[i + 1]].strip()
            for i in range(len(REQUIRED_HEADINGS))
        }
        for h, body in sections.items():
            if not body:
                errors.append(f"Empty section: {h}")

        # Count table finding rows (excluding header & separator)
        for line in sections["## Findings"].splitlines():
            s = line.strip()
            if s.startswith("|") and not s.startswith("| ID") and not re.match(r"^\|\s*:?---", s):
                finding_rows += 1
                if not LOC_RE.search(s):
                    errors.append(f"Finding row lacks file:line locator: {s[:80]}")

        # Validate preservation anchors in What's Good (unless explicitly None)
        good_body = sections["## What's Good"]
        if good_body.lower() not in {"none", "- none"} and not LOC_RE.search(good_body):
            errors.append("Section `## What's Good` lacks concrete file:line preservation anchors.")

        # Validate author flags carry corpus-check tag
        for line in sections["## Flags for the Author"].splitlines():
            if "[AUTHOR-FLAG]" in line:
                open_flags += 1
                if "[CORPUS-CHECKED: 0 HITS]" not in line:
                    errors.append(f"Author flag missing `[CORPUS-CHECKED: 0 HITS]` tag: {line.strip()[:80]}")

    return {
        "file": path.name,
        "sweep_id": sweep_id or "<missing>",
        "status": "PASS" if not errors else "FAIL",
        "finding_count": finding_rows,
        "author_flag_count": open_flags,
        "errors": errors,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Validate canonical sweep record file(s) and emit rollup.")
    parser.add_argument("target", help="Sweep record Markdown file or directory of sweep records")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only validation (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"ERROR: Target not found: {target}", file=sys.stderr)
        return 2

    files = [target] if target.is_file() else sorted(target.rglob("*.md"))
    records = [validate_one(fp) for fp in files if fp.is_file()]
    seen_ids: Set[str] = set()
    dup_ids: List[str] = []
    for r in records:
        sid = str(r["sweep_id"])
        if sid != "<missing>":
            if sid in seen_ids:
                dup_ids.append(sid)
                r["errors"].append(f"Duplicate Sweep-ID across directory: {sid}")
                r["status"] = "FAIL"
            seen_ids.add(sid)

    overall = "PASS" if records and all(r["status"] == "PASS" for r in records) else "FAIL"
    summary = {
        "status": overall,
        "sweeps_checked": len(records),
        "total_findings": sum(int(r["finding_count"]) for r in records),
        "total_author_flags": sum(int(r["author_flag_count"]) for r in records),
        "duplicate_ids": dup_ids,
        "records": records,
    }

    if args.format == "json":
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"STATUS: {summary['status']} | sweeps={summary['sweeps_checked']} | "
            f"findings={summary['total_findings']} | author_flags={summary['total_author_flags']}"
        )
        for r in records:
            if r["errors"]:
                print(f"  [FAIL] {r['file']} ({r['sweep_id']}): {'; '.join(r['errors'])}")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
