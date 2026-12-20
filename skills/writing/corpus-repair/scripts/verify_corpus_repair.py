#!/usr/bin/env python3
"""Offline corpus-repair verifier: stray multi-word phrases, placeholders, and anti-wipe checks.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

PLACEHOLDER_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("UNDERSCORE-RUN", re.compile(r"(?<!\w)_{3,}(?!\w)")),
    ("UNDERSCORE-TEMPLATE", re.compile(r"\b(?:[A-Z0-9]+_)?(?:PLACEHOLDER|TBD|TODO|INSERT|FILL_IN|REPLACE_ME|TEMPLATE)(?:_[A-Z0-9]+)*\b", re.IGNORECASE)),
    ("UNDERSCORE-WRAPPED-STUB", re.compile(r"(?<!\w)_(?:insert|todo|tbd|placeholder|fill|replace|missing|name|title|date)[a-z0-9_-]*_(?!\w)", re.IGNORECASE)),
    ("DOUBLE-BRACE", re.compile(r"\{\{[^{}\n]{1,80}\}\}")),
    ("BRACKET-STUB", re.compile(r"\[(?:TBD|TODO|FIXME|XXX|PLACEHOLDER|INSERT[^\]]{0,60}|FILL[^\]]{0,60})\]", re.IGNORECASE)),
    ("ANGLE-STUB", re.compile(r"<(?:TBD|TODO|PLACEHOLDER|INSERT[^>]{0,60}|FILL[^>]{0,60})>", re.IGNORECASE)),
]

HEADING_RE = re.compile(r"^(#{1,2})\s+(.+?)\s*$")


def load_banned_phrases(path: Optional[Path]) -> List[Tuple[str, re.Pattern[str]]]:
    if not path:
        return []
    phrases: List[Tuple[str, re.Pattern[str]]] = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        phrase = raw.strip()
        if not phrase or phrase.startswith("#"):
            continue
        tokens = [re.escape(tok) for tok in phrase.split()]
        pat = re.compile(r"(?i)(?<!\w)" + r"\s+".join(tokens) + r"(?!\w)")
        phrases.append((phrase, pat))
    return phrases


def collect_md_files(root: Path) -> Dict[str, Path]:
    if root.is_file():
        return {root.name: root}
    result: Dict[str, Path] = {}
    for fp in sorted(root.rglob("*.md")):
        if any(part in {".git", "__pycache__", "node_modules"} for part in fp.parts):
            continue
        result[fp.relative_to(root).as_posix()] = fp
    return result


def extract_top_headings(text: str) -> List[str]:
    headings: List[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = HEADING_RE.match(line)
        if m:
            headings.append(f"{m.group(1)} {m.group(2).strip()}")
    return headings


def verify_corpus(
    target: Path,
    reference: Optional[Path] = None,
    banned_list: Optional[Path] = None,
    max_shrink_pct: float = 5.0,
) -> Dict[str, object]:
    target_files = collect_md_files(target)
    banned = load_banned_phrases(banned_list)
    findings: List[Dict[str, object]] = []

    for rel, fp in target_files.items():
        text = fp.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()

        # 1. Placeholder detection (line-level, ignoring fenced code blocks)
        in_fence = False
        for idx, line in enumerate(lines, start=1):
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for p_cls, pat in PLACEHOLDER_PATTERNS:
                for m in pat.finditer(line):
                    findings.append({
                        "severity": "BLOCKER-PLACEHOLDER",
                        "class": p_cls,
                        "location": f"{rel}:{idx}",
                        "match": m.group(0),
                    })

        # 2. Multi-word stray phrase detection (across full text, including line wraps)
        for phrase, pat in banned:
            for m in pat.finditer(text):
                line_no = text.count("\n", 0, m.start()) + 1
                findings.append({
                    "severity": "BLOCKER-STRAY",
                    "class": "STRAY-PHRASE",
                    "location": f"{rel}:{line_no}",
                    "match": m.group(0),
                    "banned_phrase": phrase,
                })

    # 3. Anti-wipe / no-silent-deletion verification against reference
    missing_files: List[str] = []
    dropped_headings: List[Dict[str, str]] = []
    shrinkage_alerts: List[Dict[str, object]] = []

    if reference and reference.exists():
        ref_files = collect_md_files(reference)
        for rel, ref_fp in ref_files.items():
            if rel not in target_files:
                missing_files.append(rel)
                findings.append({
                    "severity": "BLOCKER-WIPE",
                    "class": "MISSING-FILE",
                    "location": rel,
                    "match": "File present in reference but missing in target",
                })
                continue
            ref_text = ref_fp.read_text(encoding="utf-8", errors="replace")
            tgt_text = target_files[rel].read_text(encoding="utf-8", errors="replace")
            ref_len = len(ref_text.strip())
            tgt_len = len(tgt_text.strip())
            if ref_len > 0:
                shrink_pct = ((ref_len - tgt_len) / ref_len) * 100.0
                if shrink_pct > max_shrink_pct:
                    alert = {
                        "file": rel,
                        "ref_chars": ref_len,
                        "target_chars": tgt_len,
                        "shrink_pct": round(shrink_pct, 2),
                    }
                    shrinkage_alerts.append(alert)
                    findings.append({
                        "severity": "BLOCKER-WIPE",
                        "class": "CONTENT-SHRINKAGE",
                        "location": rel,
                        "match": f"Shrank by {alert['shrink_pct']}% ({ref_len} -> {tgt_len} chars)",
                    })

            ref_heads = extract_top_headings(ref_text)
            tgt_heads = set(extract_top_headings(tgt_text))
            for h in ref_heads:
                if h not in tgt_heads:
                    dropped_headings.append({"file": rel, "heading": h})
                    findings.append({
                        "severity": "BLOCKER-WIPE",
                        "class": "DROPPED-HEADING",
                        "location": rel,
                        "match": h,
                    })

    status = "CLEAN" if not findings else "BLOCKED"
    return {
        "status": status,
        "target_files": len(target_files),
        "finding_count": len(findings),
        "missing_files": missing_files,
        "dropped_headings": dropped_headings,
        "shrinkage_alerts": shrinkage_alerts,
        "findings": findings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Verify corpus repair integrity (stray phrases, placeholders, anti-wipe).")
    parser.add_argument("target", help="Target Markdown file or directory")
    parser.add_argument("--reference", help="Reference/baseline file or directory for anti-wipe comparison")
    parser.add_argument("--banned-list", help="Text file with one stray/banned phrase per line")
    parser.add_argument("--max-shrink-pct", type=float, default=5.0, help="Max allowed character shrinkage %% before BLOCKER-WIPE")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only verification (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"ERROR: Target path not found: {target}", file=sys.stderr)
        return 2

    ref = Path(args.reference) if args.reference else None
    banned = Path(args.banned_list) if args.banned_list else None
    if ref and not ref.exists():
        print(f"ERROR: Reference path not found: {ref}", file=sys.stderr)
        return 2
    if banned and not banned.is_file():
        print(f"ERROR: Banned list not found: {banned}", file=sys.stderr)
        return 2

    report = verify_corpus(target, ref, banned, args.max_shrink_pct)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"STATUS: {report['status']} | files={report['target_files']} | findings={report['finding_count']}")
        for f in report["findings"]:
            print(f"  [{f['severity']}] {f['class']} {f['location']}: {f['match']}")
    return 0 if report["status"] == "CLEAN" else 1


if __name__ == "__main__":
    sys.exit(main())
