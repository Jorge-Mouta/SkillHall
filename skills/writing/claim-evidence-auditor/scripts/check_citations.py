#!/usr/bin/env python3
"""Deterministic Markdown footnote/citation key integrity checker.

Zero external dependencies (Python 3.10+ stdlib only).
Checks that every inline footnote citation [^key] has a matching [^key]: definition
and reports orphan citations or unused definitions.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set

DEF_RE = re.compile(r"^\[\^([A-Za-z0-9_.-]+)\]:", re.MULTILINE)
USE_RE = re.compile(r"\[\^([A-Za-z0-9_.-]+)\](?!:)")


def audit_citations(target: Path) -> Dict[str, object]:
    files = [target] if target.is_file() else sorted(target.rglob("*.md"))
    defined: Set[str] = set()
    used: Set[str] = set()
    per_file: List[Dict[str, object]] = []

    for fp in files:
        if not fp.is_file():
            continue
        rel = fp.name if target.is_file() else fp.relative_to(target).as_posix()
        text = fp.read_text(encoding="utf-8", errors="replace")
        f_def = set(DEF_RE.findall(text))
        f_use = set(USE_RE.findall(text))
        defined.update(f_def)
        used.update(f_use)
        per_file.append({"file": rel, "defined": sorted(f_def), "used": sorted(f_use)})

    orphans = sorted(used - defined)
    unused = sorted(defined - used)
    return {
        "files_scanned": len(files),
        "status": "PASS" if not orphans else "FAIL",
        "orphan_citations": orphans,
        "unused_definitions": unused,
        "details": per_file,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check Markdown footnote/citation key integrity.")
    parser.add_argument("target", help="Markdown file or directory to check")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    parser.add_argument("--dry-run", action="store_true", help="Read-only check mode (default behavior)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"ERROR: Path not found: {target}", file=sys.stderr)
        return 2

    report = audit_citations(target)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(
            f"STATUS: {report['status']} | files={report['files_scanned']} | "
            f"orphans={len(report['orphan_citations'])} | unused={len(report['unused_definitions'])}"
        )
        for o in report["orphan_citations"]:
            print(f"  [ORPHAN] [^{o}]")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
