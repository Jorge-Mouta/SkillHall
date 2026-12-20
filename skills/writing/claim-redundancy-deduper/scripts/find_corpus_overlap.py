#!/usr/bin/env python3
"""Offline cross-file paragraph redundancy detector using word shingle Jaccard similarity.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

WORD_RE = re.compile(r"[a-z0-9]{2,}")


def extract_paragraphs(root: Path, min_words: int) -> List[Dict[str, object]]:
    files = sorted(
        p for p in root.rglob("*.md")
        if not any(part in {".git", "__pycache__", "node_modules"} for part in p.parts)
    )
    paras: List[Dict[str, object]] = []
    for fp in files:
        rel = fp.relative_to(root).as_posix()
        lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
        buf: List[str] = []
        start_line = 1
        in_fence = False

        def flush() -> None:
            nonlocal buf
            if not buf:
                return
            text = " ".join(buf).strip()
            words = WORD_RE.findall(text.lower())
            if len(words) >= min_words:
                shingles = {tuple(words[i:i + 4]) for i in range(len(words) - 3)}
                paras.append({
                    "location": f"{rel}:{start_line}",
                    "file": rel,
                    "word_count": len(words),
                    "shingles": shingles,
                    "snippet": text[:100],
                })
            buf = []

        for idx, line in enumerate(lines, start=1):
            if line.strip().startswith("```"):
                flush()
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            if not line.strip() or line.lstrip().startswith("#"):
                flush()
                continue
            if not buf:
                start_line = idx
            buf.append(line.strip())
        flush()
    return paras


def find_overlaps(root: Path, threshold: float = 0.35, min_words: int = 20) -> Dict[str, object]:
    paras = extract_paragraphs(root, min_words)
    overlaps: List[Dict[str, object]] = []

    for i in range(len(paras)):
        si: Set[Tuple[str, ...]] = paras[i]["shingles"]  # type: ignore[assignment]
        if not si:
            continue
        for j in range(i + 1, len(paras)):
            if paras[i]["file"] == paras[j]["file"]:
                continue
            sj: Set[Tuple[str, ...]] = paras[j]["shingles"]  # type: ignore[assignment]
            if not sj:
                continue
            inter = len(si & sj)
            if inter == 0:
                continue
            score = inter / len(si | sj)
            if score >= threshold:
                overlaps.append({
                    "similarity": round(score, 3),
                    "location_a": paras[i]["location"],
                    "location_b": paras[j]["location"],
                    "snippet_a": paras[i]["snippet"],
                    "snippet_b": paras[j]["snippet"],
                })

    overlaps.sort(key=lambda x: float(x["similarity"]), reverse=True)
    return {
        "paragraphs_indexed": len(paras),
        "status": "PASS" if not overlaps else "OVERLAPS_FOUND",
        "overlap_count": len(overlaps),
        "overlaps": overlaps,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Find cross-chapter redundant paragraphs using word shingle Jaccard similarity.")
    parser.add_argument("target", help="Manuscript root directory")
    parser.add_argument("--threshold", type=float, default=0.35, help="Minimum Jaccard similarity threshold (default 0.35)")
    parser.add_argument("--min-words", type=int, default=20, help="Minimum words per paragraph (default 20)")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only scan (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.is_dir():
        print(f"ERROR: Directory not found: {target}", file=sys.stderr)
        return 2

    report = find_overlaps(target, args.threshold, args.min_words)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"STATUS: {report['status']} | paragraphs={report['paragraphs_indexed']} | overlaps={report['overlap_count']}")
        for o in report["overlaps"]:
            print(f"  [OVERLAP {o['similarity']}] {o['location_a']} <-> {o['location_b']}")
    return 0 if report["overlap_count"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
