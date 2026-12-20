#!/usr/bin/env python3
"""Deterministic AI-slop and filler scanner for philosophical/technical Markdown prose.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

SLOP_PATTERNS = [
    r"\bdelve\b",
    r"\btapestry\b",
    r"\btestament to\b",
    r"\bunderscore[sd]?\b",
    r"\bpivotal\b",
    r"\brealm\b",
    r"\bseamless(?:ly)?\b",
    r"\bsupercharge[sd]?\b",
    r"\brevolutionize[sd]?\b",
    r"\bit is important to note that\b",
    r"\bin today'?s fast-paced\b",
]


def scan_prose(target: Path) -> Dict[str, object]:
    files = [target] if target.is_file() else sorted(target.rglob("*.md"))
    hits: List[Dict[str, object]] = []
    compiled = [(p, re.compile(p, re.IGNORECASE)) for p in SLOP_PATTERNS]

    for fp in files:
        if not fp.is_file():
            continue
        rel = fp.name if target.is_file() else fp.relative_to(target).as_posix()
        text = fp.read_text(encoding="utf-8", errors="replace")
        for idx, line in enumerate(text.splitlines(), start=1):
            for pat_str, pat in compiled:
                for m in pat.finditer(line):
                    hits.append({"file": rel, "line": idx, "match": m.group(0), "pattern": pat_str})

    return {
        "files_scanned": len(files),
        "hit_count": len(hits),
        "status": "PASS" if not hits else "FAIL",
        "hits": hits,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Scan Markdown prose for banned AI-slop and filler phrases.")
    parser.add_argument("target", help="Markdown file or directory to scan")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    parser.add_argument("--dry-run", action="store_true", help="Read-only scan mode (default behavior)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"ERROR: Path not found: {target}", file=sys.stderr)
        return 2

    report = scan_prose(target)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"STATUS: {report['status']} | files={report['files_scanned']} | hits={report['hit_count']}")
        for h in report["hits"]:
            print(f"  [SLOP] {h['file']}:{h['line']}: {h['match']!r}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
