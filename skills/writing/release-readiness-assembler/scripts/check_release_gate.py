#!/usr/bin/env python3
"""Offline fail-closed pre-publication manuscript release gate.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

DRAFT_LEAK_RE = re.compile(
    r"(\[(?:AUTHOR-FLAG|OPEN-GAP|UNVALIDATED-DRAFT|ESCALATE|TBD|TODO)[^\]]*\]|(?<!\w)_{3,}(?!\w)|\b(?:TBD|TODO|FIXME)\b)"
)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


def check_release(chapters_dir: Path, manifest_path: Optional[Path] = None) -> Dict[str, object]:
    disk_files = {
        fp.relative_to(chapters_dir).as_posix(): fp
        for fp in sorted(chapters_dir.rglob("*.md"))
        if not any(part in {".git", "__pycache__", "node_modules"} for part in fp.parts)
    }
    blockers: List[Dict[str, str]] = []
    rollup: List[Dict[str, object]] = []

    if manifest_path:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        listed = list(manifest.get("chapters") or [])
        listed_set = set(listed)
        for ch in listed:
            if ch not in disk_files:
                blockers.append({"class": "BLOCKER-MANIFEST-PARITY", "location": ch, "detail": "Listed in manifest but missing on disk"})
        for rel in sorted(disk_files):
            if rel not in listed_set:
                blockers.append({"class": "BLOCKER-MANIFEST-PARITY", "location": rel, "detail": "Present on disk but unlisted in manifest"})

    total_words = 0
    for rel, fp in disk_files.items():
        raw = fp.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            blockers.append({"class": "BLOCKER-ENCODING", "location": f"{rel}:1", "detail": "UTF-8 BOM detected"})
        text = raw.decode("utf-8", errors="replace")
        words = len(re.findall(r"\b\w+\b", text))
        total_words += words
        rollup.append({"file": rel, "words": words})

        in_fence = False
        has_h1 = False
        prev_level = 0
        for idx, line in enumerate(text.splitlines(), start=1):
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            m_leak = DRAFT_LEAK_RE.search(line)
            if m_leak:
                blockers.append({
                    "class": "BLOCKER-DRAFT-LEAK",
                    "location": f"{rel}:{idx}",
                    "detail": f"Surviving draft marker: {m_leak.group(0)}",
                })
            m_h = HEADING_RE.match(line)
            if m_h:
                level = len(m_h.group(1))
                if level == 1:
                    has_h1 = True
                if prev_level and level > prev_level + 1:
                    blockers.append({
                        "class": "BLOCKER-STRUCTURE",
                        "location": f"{rel}:{idx}",
                        "detail": f"Skipped heading level h{prev_level} -> h{level}",
                    })
                prev_level = level

        if not has_h1:
            blockers.append({"class": "BLOCKER-STRUCTURE", "location": f"{rel}:1", "detail": "Chapter missing top-level H1 heading"})

    verdict = "RELEASE-READY" if not blockers else "HOLD-RELEASE"
    return {
        "verdict": verdict,
        "chapters_checked": len(disk_files),
        "total_words": total_words,
        "blocker_count": len(blockers),
        "blockers": blockers,
        "rollup": rollup,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Fail-closed pre-publication manuscript release gate.")
    parser.add_argument("target", help="Chapters directory")
    parser.add_argument("--manifest", help="Optional book-manifest.json with ordered `chapters` list")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only check (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.is_dir():
        print(f"ERROR: Directory not found: {target}", file=sys.stderr)
        return 2
    manifest = Path(args.manifest) if args.manifest else None
    if manifest and not manifest.is_file():
        print(f"ERROR: Manifest not found: {manifest}", file=sys.stderr)
        return 2

    report = check_release(target, manifest)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(
            f"VERDICT: {report['verdict']} | chapters={report['chapters_checked']} | "
            f"words={report['total_words']} | blockers={report['blocker_count']}"
        )
        for b in report["blockers"]:
            print(f"  [{b['class']}] {b['location']}: {b['detail']}")
    return 0 if report["verdict"] == "RELEASE-READY" else 1


if __name__ == "__main__":
    sys.exit(main())
