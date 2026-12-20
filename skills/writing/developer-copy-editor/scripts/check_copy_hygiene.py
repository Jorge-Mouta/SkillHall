#!/usr/bin/env python3
"""Deterministic developer copy hygiene checker.

Python 3.10+ stdlib only. Zero network calls, zero subprocesses, zero env access.

Scans .html and .md files under --target-dir for:
  - banned filler/slop lexicon (word-boundary, case-insensitive)
  - placeholder strings (Lorem ipsum, TBD, Coming soon)
  - <h1> text length > --max-h1-chars (default: 70)
  - <meta name="description"> content length > --max-meta-chars (default: 160)

Exit codes:
  0 = PASS (or clean --dry-run)
  1 = FAIL (one or more blockers found)
  2 = Usage or I/O error
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

BANNED_SLOP_WORDS = (
    "delve",
    "unlock",
    "seamless",
    "supercharge",
    "revolutionize",
    "elevate",
    "game-changing",
    "next-generation",
    "effortlessly",
)

PLACEHOLDER_PHRASES = (
    "Lorem ipsum",
    "TBD",
    "Coming soon",
)

SLOP_PATTERNS = [
    (term, re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE))
    for term in BANNED_SLOP_WORDS
]

PLACEHOLDER_PATTERNS = [
    (phrase, re.compile(rf"\b{re.escape(phrase)}\b", re.IGNORECASE))
    for phrase in PLACEHOLDER_PHRASES
]

MD_H1_RE = re.compile(r"^#\s+(.+?)\s*#*\s*$")


class CopyHTMLParser(HTMLParser):
    """Extract visible text, h1 contents, and meta description content from HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.in_h1 = False
        self.h1_parts: List[str] = []
        self.h1_list: List[str] = []
        self.meta_descriptions: List[str] = []
        self.visible_parts: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t in ("script", "style"):
            self.skip_depth += 1
            return
        if t == "h1":
            self.in_h1 = True
            self.h1_parts = []
        elif t == "meta":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            if attr_map.get("name", "").strip().lower() == "description":
                content = attr_map.get("content", "").strip()
                self.meta_descriptions.append(content)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("script", "style") and self.skip_depth > 0:
            self.skip_depth -= 1
            return
        if t == "h1" and self.in_h1:
            self.in_h1 = False
            heading = " ".join("".join(self.h1_parts).split())
            if heading:
                self.h1_list.append(heading)
            self.h1_parts = []

    def handle_data(self, data: str) -> None:
        if self.skip_depth > 0:
            return
        if self.in_h1:
            self.h1_parts.append(data)
        self.visible_parts.append(data)

    @property
    def visible_text(self) -> str:
        return " ".join(self.visible_parts)


def scan_text_patterns(
    text: str, rel: str, blockers: List[Dict[str, str]]
) -> None:
    for term, pattern in SLOP_PATTERNS:
        matches = pattern.findall(text)
        if matches:
            blockers.append({
                "check": "banned_slop",
                "file": rel,
                "message": f"Banned filler term {term!r} found ({len(matches)} occurrence(s)).",
            })
    for phrase, pattern in PLACEHOLDER_PATTERNS:
        matches = pattern.findall(text)
        if matches:
            blockers.append({
                "check": "placeholder",
                "file": rel,
                "message": f"Placeholder copy {phrase!r} found ({len(matches)} occurrence(s)).",
            })


def scan_directory(
    target_root: Path, max_h1_chars: int, max_meta_chars: int
) -> Dict[str, Any]:
    files = sorted(
        p for p in target_root.rglob("*")
        if p.is_file() and p.suffix.lower() in (".html", ".md")
    )
    blockers: List[Dict[str, str]] = []

    for path in files:
        rel = path.relative_to(target_root).as_posix()
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            blockers.append({
                "check": "encoding",
                "file": rel,
                "message": f"Cannot read UTF-8 file: {exc}",
            })
            continue

        if path.suffix.lower() == ".html":
            parser = CopyHTMLParser()
            parser.feed(content)
            parser.close()

            scan_text_patterns(parser.visible_text, rel, blockers)
            for desc in parser.meta_descriptions:
                scan_text_patterns(desc, rel, blockers)
                if len(desc) > max_meta_chars:
                    blockers.append({
                        "check": "meta_description_length",
                        "file": rel,
                        "message": f"Meta description length {len(desc)} exceeds --max-meta-chars={max_meta_chars}.",
                    })
            for heading in parser.h1_list:
                if len(heading) > max_h1_chars:
                    blockers.append({
                        "check": "h1_length",
                        "file": rel,
                        "message": f"<h1> length {len(heading)} exceeds --max-h1-chars={max_h1_chars}: {heading!r}",
                    })
        else:
            scan_text_patterns(content, rel, blockers)
            for lineno, line in enumerate(content.splitlines(), start=1):
                m = MD_H1_RE.match(line)
                if m:
                    heading = m.group(1).strip()
                    if len(heading) > max_h1_chars:
                        blockers.append({
                            "check": "h1_length",
                            "file": f"{rel}:{lineno}",
                            "message": f"Markdown H1 length {len(heading)} exceeds --max-h1-chars={max_h1_chars}: {heading!r}",
                        })

    return {
        "target_dir": str(target_root),
        "file_count": len(files),
        "max_h1_chars": max_h1_chars,
        "max_meta_chars": max_meta_chars,
        "status": "PASS" if not blockers else "FAIL",
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check .html and .md files for banned slop lexicon, placeholders, H1 length, and meta description length."
    )
    parser.add_argument("--target-dir", required=True, help="Directory containing .html and .md files to scan")
    parser.add_argument("--max-h1-chars", type=int, default=70, help="Maximum allowed H1 character length (default: 70)")
    parser.add_argument("--max-meta-chars", type=int, default=160, help="Maximum allowed meta description character length (default: 160)")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    parser.add_argument("--dry-run", action="store_true", help="List files that would be scanned and exit 0")
    args = parser.parse_args(argv)

    target_root = Path(args.target_dir).resolve()
    if not target_root.is_dir():
        msg = f"Target directory not found: {target_root}"
        if args.format == "json":
            print(json.dumps({"error": msg}, indent=2))
        else:
            print(f"ERROR: {msg}", file=sys.stderr)
        return 2

    if args.max_h1_chars < 1 or args.max_meta_chars < 1:
        msg = "Character ceilings must be positive integers."
        if args.format == "json":
            print(json.dumps({"error": msg}, indent=2))
        else:
            print(f"ERROR: {msg}", file=sys.stderr)
        return 2

    if args.dry_run:
        files = sorted(
            p.relative_to(target_root).as_posix()
            for p in target_root.rglob("*")
            if p.is_file() and p.suffix.lower() in (".html", ".md")
        )
        payload = {
            "target_dir": str(target_root),
            "dry_run": True,
            "status": "DRY_RUN",
            "file_count": len(files),
            "max_h1_chars": args.max_h1_chars,
            "max_meta_chars": args.max_meta_chars,
            "files": files,
        }
        if args.format == "json":
            print(json.dumps(payload, indent=2))
        else:
            print(f"DRY_RUN: {len(files)} file(s) would be scanned (max_h1={args.max_h1_chars}, max_meta={args.max_meta_chars})")
            for f in files:
                print(f"  - {f}")
        return 0

    result = scan_directory(target_root, args.max_h1_chars, args.max_meta_chars)
    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        print(
            f"STATUS: {result['status']} (files={result['file_count']}, "
            f"blockers={result['blocker_count']})"
        )
        for b in result["blockers"]:
            print(f"  [BLOCKER] [{b['check']}] {b['file']}: {b['message']}")

    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
