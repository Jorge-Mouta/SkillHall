#!/usr/bin/env python3
"""Deterministic static auditor for scannable product microcopy in HTML files.

Offline, read-only, Python 3.10+ stdlib only (no external dependencies).

Checks:
  - Feature-banner / hero subheads (classes containing subtitle, bootstrap-desc,
    banner-desc, lead, subhead): flags > --max-subhead-words (MODERATE) or
    > 28 words (CRITICAL).
  - Feature-banner / hero headlines (<h1>, or <h2>/<h3> with classes containing
    hero-title or bootstrap-title): flags > 65 chars (MODERATE).
  - Button / CTA labels (<button> or <a class="...btn...">): flags generic
    vague labels (submit, click here, learn more, read more) and labels
    exceeding --max-cta-chars (MODERATE).
  - Banned marketing fluff (revolutionary, game-changing, synergy,
    best-in-class, seamless) as MODERATE and placeholders (Lorem ipsum, TBD,
    Coming soon) as CRITICAL.

Exit codes:
  0 = PASS (zero CRITICAL findings) or --dry-run on valid target dir
  1 = FAIL (one or more CRITICAL findings)
  2 = Invalid arguments or missing target directory
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)

IGNORED_TEXT_TAGS = frozenset({"script", "style", "svg", "noscript"})

SUBHEAD_CLASS_SUBSTRINGS = (
    "subtitle",
    "bootstrap-desc",
    "banner-desc",
    "lead",
    "subhead",
)

HEADLINE_CLASS_SUBSTRINGS = ("hero-title", "bootstrap-title")

GENERIC_CTA_LABELS = frozenset(
    {"submit", "click here", "learn more", "read more"}
)

PLACEHOLDER_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("Lorem ipsum", re.compile(r"\blorem\s+ipsum\b", re.IGNORECASE)),
    ("TBD", re.compile(r"\btbd\b", re.IGNORECASE)),
    ("Coming soon", re.compile(r"\bcoming\s+soon\b", re.IGNORECASE)),
)

FLUFF_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("revolutionary", re.compile(r"\brevolutionary\b", re.IGNORECASE)),
    ("game-changing", re.compile(r"\bgame-changing\b", re.IGNORECASE)),
    ("synergy", re.compile(r"\bsynergy\b", re.IGNORECASE)),
    ("best-in-class", re.compile(r"\bbest-in-class\b", re.IGNORECASE)),
    ("seamless", re.compile(r"\bseamless\b", re.IGNORECASE)),
)

BTN_CLASS_RE = re.compile(r"(?:^|[-_])btn(?:$|[-_])", re.IGNORECASE)
WHITESPACE_RE = re.compile(r"\s+")
HEADLINE_MAX_CHARS = 65
SUBHEAD_CRITICAL_WORDS = 28


@dataclass
class Finding:
    severity: str
    check: str
    file: str
    line: int
    evidence: str
    recommendation: str


@dataclass
class TrackedElement:
    tag: str
    line: int
    kind: str
    parts: List[str]


def normalize_text(raw: str) -> str:
    return WHITESPACE_RE.sub(" ", raw).strip()


def has_class_substring(class_attr: str, needles: Tuple[str, ...]) -> bool:
    if not class_attr:
        return False
    low = class_attr.lower()
    return any(token in low for token in needles)


def is_btn_class(class_attr: str) -> bool:
    if not class_attr:
        return False
    for token in class_attr.split():
        if BTN_CLASS_RE.search(token):
            return True
    return False


def classify_element(tag: str, attrs: Dict[str, str]) -> Optional[str]:
    cls = attrs.get("class", "")
    if tag == "h1":
        return "headline"
    if tag in ("h2", "h3") and has_class_substring(cls, HEADLINE_CLASS_SUBSTRINGS):
        return "headline"
    if tag == "button":
        return "cta"
    if tag == "a" and is_btn_class(cls):
        return "cta"
    if has_class_substring(cls, SUBHEAD_CLASS_SUBSTRINGS):
        return "subhead"
    return None


class MicrocopyHTMLParser(HTMLParser):
    def __init__(self, rel_path: str, max_subhead_words: int, max_cta_chars: int) -> None:
        super().__init__(convert_charrefs=True)
        self.rel_path = rel_path
        self.max_subhead_words = max_subhead_words
        self.max_cta_chars = max_cta_chars
        self.findings: List[Finding] = []
        self._stack: List[Tuple[str, Optional[TrackedElement]]] = []
        self._ignore_depth = 0
        self._seen_text_hits: set[Tuple[int, str, str]] = set()

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag_low = tag.lower()
        if tag_low in VOID_TAGS:
            return
        if tag_low in IGNORED_TEXT_TAGS:
            self._ignore_depth += 1
            self._stack.append((tag_low, None))
            return

        attr_map: Dict[str, str] = {}
        for key, value in attrs:
            if key:
                attr_map[key.lower()] = value or ""

        tracked: Optional[TrackedElement] = None
        if self._ignore_depth == 0:
            kind = classify_element(tag_low, attr_map)
            if kind is not None:
                line_no = self.getpos()[0]
                tracked = TrackedElement(tag=tag_low, line=line_no, kind=kind, parts=[])

        self._stack.append((tag_low, tracked))

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        # Self-closing void/icon tags do not push onto the stack.
        return

    def handle_endtag(self, tag: str) -> None:
        tag_low = tag.lower()
        match_idx = -1
        for idx in range(len(self._stack) - 1, -1, -1):
            if self._stack[idx][0] == tag_low:
                match_idx = idx
                break
        if match_idx == -1:
            return

        popped = self._stack[match_idx:]
        del self._stack[match_idx:]

        for popped_tag, tracked in reversed(popped):
            if popped_tag in IGNORED_TEXT_TAGS and self._ignore_depth > 0:
                self._ignore_depth -= 1
            if tracked is not None:
                self._evaluate_element(tracked)

    def handle_data(self, data: str) -> None:
        if self._ignore_depth > 0:
            return
        if not data:
            return

        for _, tracked in self._stack:
            if tracked is not None:
                tracked.parts.append(data)

        if data.strip():
            line_no = self.getpos()[0]
            self._scan_text_patterns(data, line_no)

    def close(self) -> None:
        super().close()
        while self._stack:
            popped_tag, tracked = self._stack.pop()
            if popped_tag in IGNORED_TEXT_TAGS and self._ignore_depth > 0:
                self._ignore_depth -= 1
            if tracked is not None:
                self._evaluate_element(tracked)

    def _scan_text_patterns(self, text: str, line_no: int) -> None:
        snippet = normalize_text(text)[:120]
        for label, pattern in PLACEHOLDER_PATTERNS:
            if pattern.search(text):
                key = (line_no, "placeholder-copy", label.lower())
                if key not in self._seen_text_hits:
                    self._seen_text_hits.add(key)
                    self.findings.append(
                        Finding(
                            severity="CRITICAL",
                            check="placeholder-copy",
                            file=self.rel_path,
                            line=line_no,
                            evidence="Placeholder '" + label + "' in: " + snippet,
                            recommendation="Replace placeholder copy with approved, concrete product text before release.",
                        )
                    )
        for label, pattern in FLUFF_PATTERNS:
            if pattern.search(text):
                key = (line_no, "marketing-fluff", label.lower())
                if key not in self._seen_text_hits:
                    self._seen_text_hits.add(key)
                    self.findings.append(
                        Finding(
                            severity="MODERATE",
                            check="marketing-fluff",
                            file=self.rel_path,
                            line=line_no,
                            evidence="Banned fluff '" + label + "' in: " + snippet,
                            recommendation="Replace superlative with a falsifiable, plain-English benefit.",
                        )
                    )

    def _evaluate_element(self, elem: TrackedElement) -> None:
        text = normalize_text("".join(elem.parts))
        if not text:
            return

        if elem.kind == "subhead":
            word_count = len(text.split())
            if word_count > SUBHEAD_CRITICAL_WORDS:
                self.findings.append(
                    Finding(
                        severity="CRITICAL",
                        check="run-on-subhead",
                        file=self.rel_path,
                        line=elem.line,
                        evidence=str(word_count) + " words (critical > " + str(SUBHEAD_CRITICAL_WORDS) + "): " + text[:140],
                        recommendation="Cut to a single-breath subhead (<= 16 words) and move extra clauses into a 3-beat benefit triad.",
                    )
                )
            elif word_count > self.max_subhead_words:
                self.findings.append(
                    Finding(
                        severity="MODERATE",
                        check="subhead-word-budget",
                        file=self.rel_path,
                        line=elem.line,
                        evidence=str(word_count) + " words (budget <= " + str(self.max_subhead_words) + "): " + text[:140],
                        recommendation="Trim to <= " + str(self.max_subhead_words) + " words (ideal <= 16) or split compound promises into 3 short beats.",
                    )
                )
            return

        if elem.kind == "headline":
            char_len = len(text)
            if char_len > HEADLINE_MAX_CHARS:
                self.findings.append(
                    Finding(
                        severity="MODERATE",
                        check="headline-length",
                        file=self.rel_path,
                        line=elem.line,
                        evidence=str(char_len) + " chars (max " + str(HEADLINE_MAX_CHARS) + "): " + text[:140],
                        recommendation="Front-load the outcome in 3-6 words (<= 60 chars target, <= 65 max).",
                    )
                )
            return

        if elem.kind == "cta":
            cleaned = text.strip().rstrip(".!->»→").strip().lower()
            if cleaned in GENERIC_CTA_LABELS:
                self.findings.append(
                    Finding(
                        severity="MODERATE",
                        check="vague-cta",
                        file=self.rel_path,
                        line=elem.line,
                        evidence="Generic CTA label: " + text,
                        recommendation="Use a task-specific, verb-first CTA that states what happens next.",
                    )
                )
            if len(text) > self.max_cta_chars:
                self.findings.append(
                    Finding(
                        severity="MODERATE",
                        check="cta-length",
                        file=self.rel_path,
                        line=elem.line,
                        evidence=str(len(text)) + " chars (max " + str(self.max_cta_chars) + "): " + text[:100],
                        recommendation="Shorten CTA to a crisp verb-first label (<= 30 chars target, <= " + str(self.max_cta_chars) + " max).",
                    )
                )


def collect_html_files(target_dir: Path) -> List[Path]:
    files: List[Path] = []
    for path in sorted(target_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in (".html", ".htm"):
            continue
        if any(part.startswith(".") or part == "__pycache__" for part in path.relative_to(target_dir).parts):
            continue
        files.append(path)
    return files


def audit_directory(
    target_dir: Path,
    max_subhead_words: int,
    max_cta_chars: int,
    dry_run: bool,
) -> Tuple[Dict[str, object], int]:
    html_files = collect_html_files(target_dir)
    rel_files = [p.relative_to(target_dir).as_posix() for p in html_files]

    if dry_run:
        payload: Dict[str, object] = {
            "target": str(target_dir),
            "mode": "dry-run",
            "files_scanned": len(html_files),
            "files": rel_files,
            "max_subhead_words": max_subhead_words,
            "max_cta_chars": max_cta_chars,
            "critical_count": 0,
            "moderate_count": 0,
            "status": "DRY-RUN",
            "findings": [],
        }
        return payload, 0

    all_findings: List[Finding] = []
    for path, rel in zip(html_files, rel_files):
        raw = path.read_bytes()
        text = raw.decode("utf-8-sig", errors="replace")
        parser = MicrocopyHTMLParser(rel, max_subhead_words, max_cta_chars)
        parser.feed(text)
        parser.close()
        all_findings.extend(parser.findings)

    critical_count = sum(1 for f in all_findings if f.severity == "CRITICAL")
    moderate_count = sum(1 for f in all_findings if f.severity == "MODERATE")
    status = "FAIL" if critical_count > 0 else "PASS"

    payload = {
        "target": str(target_dir),
        "mode": "audit",
        "files_scanned": len(html_files),
        "files": rel_files,
        "max_subhead_words": max_subhead_words,
        "max_cta_chars": max_cta_chars,
        "critical_count": critical_count,
        "moderate_count": moderate_count,
        "status": status,
        "findings": [asdict(f) for f in all_findings],
    }
    return payload, (1 if critical_count > 0 else 0)


def emit_error(message: str, fmt: str) -> None:
    if fmt == "json":
        print(json.dumps({"error": message}, indent=2))
    else:
        print("ERROR: " + message, file=sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Audit HTML files for scannable product microcopy, CTA clarity, placeholders, and fluff."
    )
    parser.add_argument(
        "target_dir",
        nargs="?",
        default="site",
        metavar="target-dir",
        help="Target directory containing HTML files (default: site)",
    )
    parser.add_argument(
        "--max-subhead-words",
        type=int,
        default=18,
        help="Maximum words allowed in feature-banner/hero subheads before MODERATE warning (default: 18)",
    )
    parser.add_argument(
        "--max-cta-chars",
        type=int,
        default=32,
        help="Maximum characters allowed in CTA labels before MODERATE warning (default: 32)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List HTML files that would be scanned without failing on content findings",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="text",
        help="Output format (default: text)",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 2
        return 0 if code == 0 else 2

    if args.max_subhead_words <= 0:
        emit_error("--max-subhead-words must be a positive integer.", args.format)
        return 2
    if args.max_cta_chars <= 0:
        emit_error("--max-cta-chars must be a positive integer.", args.format)
        return 2

    target_dir = Path(args.target_dir)
    if not target_dir.is_dir():
        emit_error("Directory not found: " + str(target_dir), args.format)
        return 2

    payload, exit_code = audit_directory(
        target_dir=target_dir,
        max_subhead_words=args.max_subhead_words,
        max_cta_chars=args.max_cta_chars,
        dry_run=args.dry_run,
    )

    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(
            "STATUS: "
            + str(payload["status"])
            + " (files="
            + str(payload["files_scanned"])
            + ", critical="
            + str(payload["critical_count"])
            + ", moderate="
            + str(payload["moderate_count"])
            + ")"
        )
        findings = payload.get("findings", [])
        if isinstance(findings, list):
            for item in findings:
                if isinstance(item, dict):
                    print(
                        "  ["
                        + str(item["severity"])
                        + "] "
                        + str(item["check"])
                        + " "
                        + str(item["file"])
                        + ":"
                        + str(item["line"])
                        + " - "
                        + str(item["evidence"])
                    )
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
