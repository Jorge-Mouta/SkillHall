#!/usr/bin/env python3
"""Offline internal cross-reference, heading-anchor, and chapter-order checker.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set

HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*$")
MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)\s]+)\)")
EARLIER_CH_RE = re.compile(r"(?i)\b(?:earlier|above|previously)\s+in\s+chapter\s+(\d+)\b")
CH_NUM_RE = re.compile(r"(?i)(?:ch|chapter)[_-]?0*(\d+)")


def slugify(heading: str) -> str:
    s = heading.strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"\s+", "-", s)
    return s


def index_anchors(fp: Path) -> Set[str]:
    anchors: Set[str] = set()
    counts: Dict[str, int] = {}
    in_fence = False
    for line in fp.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = HEADING_RE.match(line)
        if m:
            base = slugify(m.group(1))
            n = counts.get(base, 0)
            counts[base] = n + 1
            anchors.add(base if n == 0 else f"{base}-{n}")
    return anchors


def audit_cross_refs(root: Path) -> Dict[str, object]:
    files = sorted(
        p for p in root.rglob("*.md")
        if not any(part in {".git", "__pycache__", "node_modules"} for part in p.parts)
    )
    anchor_map: Dict[Path, Set[str]] = {fp.resolve(): index_anchors(fp) for fp in files}
    findings: List[Dict[str, str]] = []

    for fp in files:
        rel = fp.relative_to(root).as_posix()
        cur_ch_m = CH_NUM_RE.search(fp.stem)
        cur_ch = int(cur_ch_m.group(1)) if cur_ch_m else None
        in_fence = False

        for idx, line in enumerate(fp.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue

            for m in MD_LINK_RE.finditer(line):
                raw = m.group(1).strip()
                if not raw or raw.startswith(("http://", "https://", "mailto:")):
                    continue
                if "<" in raw or ">" in raw:
                    continue
                path_part, _, frag = raw.partition("#")
                target_fp = fp.resolve() if not path_part else (fp.parent / path_part).resolve()
                if not target_fp.exists():
                    findings.append({
                        "severity": "BLOCKER-REF",
                        "class": "BROKEN-FILE-LINK",
                        "location": f"{rel}:{idx}",
                        "ref": raw,
                    })
                    continue
                if frag and target_fp.suffix.lower() == ".md":
                    known = anchor_map.get(target_fp)
                    if known is None:
                        known = index_anchors(target_fp)
                        anchor_map[target_fp] = known
                    if frag.lower() not in known:
                        findings.append({
                            "severity": "BLOCKER-REF",
                            "class": "BROKEN-ANCHOR",
                            "location": f"{rel}:{idx}",
                            "ref": raw,
                        })

            if cur_ch is not None:
                for em in EARLIER_CH_RE.finditer(line):
                    ref_ch = int(em.group(1))
                    if ref_ch >= cur_ch:
                        findings.append({
                            "severity": "MAJOR-ORDER",
                            "class": "BACKWARD-FORWARD-INVERSION",
                            "location": f"{rel}:{idx}",
                            "ref": f"{em.group(0)} inside Chapter {cur_ch}",
                        })

    return {
        "files_scanned": len(files),
        "status": "PASS" if not findings else "FAIL",
        "finding_count": len(findings),
        "findings": findings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check internal Markdown links, anchors, and chapter ordering references.")
    parser.add_argument("target", help="Manuscript root directory")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only check (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.is_dir():
        print(f"ERROR: Directory not found: {target}", file=sys.stderr)
        return 2

    report = audit_cross_refs(target)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"STATUS: {report['status']} | files={report['files_scanned']} | findings={report['finding_count']}")
        for f in report["findings"]:
            print(f"  [{f['severity']}] {f['class']} {f['location']}: {f['ref']}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
