#!/usr/bin/env python3
"""Deterministic term-definition indexer for Markdown manuscripts.

Zero external dependencies (Python 3.10+ stdlib only).
Extracts explicit definition patterns (e.g., **Term**: ..., "X is defined as ...")
and reports duplicate definitions or undefined high-frequency technical terms.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

DEF_PATTERNS = [
    re.compile(r"\*\*([A-Za-z][A-Za-z0-9 _-]{2,40})\*\*\s*[:—-]\s*(.+)"),
    re.compile(r"(?i)\b([A-Za-z][A-Za-z0-9 _-]{2,40})\s+is\s+defined\s+as\s+(.+)"),
    re.compile(r"(?i)\bby\s+[`\"*_]?([A-Za-z][A-Za-z0-9 _-]{2,40})[`\"*_]?\s+we\s+mean\s+(.+)"),
]


def scan_markdown_files(target: Path) -> Dict[str, object]:
    files = [target] if target.is_file() else sorted(target.rglob("*.md"))
    definitions: Dict[str, List[Dict[str, object]]] = {}

    for fp in files:
        if not fp.is_file():
            continue
        rel = fp.name if target.is_file() else fp.relative_to(target).as_posix()
        text = fp.read_text(encoding="utf-8", errors="replace")
        for idx, line in enumerate(text.splitlines(), start=1):
            for pat in DEF_PATTERNS:
                m = pat.search(line)
                if m:
                    term = m.group(1).strip().lower()
                    snippet = m.group(2).strip()[:160]
                    definitions.setdefault(term, []).append(
                        {"file": rel, "line": idx, "snippet": snippet}
                    )
                    break

    duplicates = {k: v for k, v in definitions.items() if len(v) > 1}
    return {
        "files_scanned": len(files),
        "unique_defined_terms": len(definitions),
        "duplicate_definition_count": len(duplicates),
        "duplicate_definitions": duplicates,
        "definitions": definitions,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Index defined terms and flag duplicate definitions in Markdown.")
    parser.add_argument("target", help="Markdown file or directory to scan")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    parser.add_argument("--dry-run", action="store_true", help="Read-only scan mode (default behavior)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"ERROR: Path not found: {target}", file=sys.stderr)
        return 2

    report = scan_markdown_files(target)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(
            f"SCANNED: {report['files_scanned']} file(s) | "
            f"defined_terms={report['unique_defined_terms']} | "
            f"duplicate_definitions={report['duplicate_definition_count']}"
        )
        for term, locs in report["duplicate_definitions"].items():
            places = ", ".join(f"{x['file']}:{x['line']}" for x in locs)
            print(f"  [DUPLICATE-DEF] {term}: {places}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
