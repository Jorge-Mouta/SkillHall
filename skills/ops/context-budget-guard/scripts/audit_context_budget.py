#!/usr/bin/env python3
"""Deterministic, offline, read-only context window budget auditor.

Python 3.10+ stdlib only. Zero network calls, zero subprocesses, zero env access,
zero dynamic code execution. Never modifies target files.

Checks:
  - Token estimation per file using max(1, len(text) // 4).
  - FILE_TOKEN_BUDGET_EXCEEDED: MODERATE if > --max-file-tokens,
    CRITICAL if > 2 * --max-file-tokens.
  - TOTAL_TOKEN_BUDGET_EXCEEDED (CRITICAL): total tokens > --max-total-tokens.
  - DUPLICATE_BLOCK_CHUNK (MODERATE): exact duplicate paragraph/block chunks
    (>= 200 chars after normalization) repeated across distinct files.
  - GIANT_SINGLE_LINE_BLOB (MODERATE): single line > 2000 chars (minified/generated).

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target path
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

SCANNABLE_EXTENSIONS: Set[str] = {
    ".md",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".html",
    ".css",
    ".sql",
    ".csv",
    ".xml",
    ".sh",
    ".ps1",
    ".ini",
    ".cfg",
}

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

MAX_FILE_BYTES = 10_485_760
DUPLICATE_MIN_CHARS = 200
GIANT_LINE_CHARS = 2000
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
BLANK_LINE_SPLIT_RE = re.compile(r"\n[ \t]*\n+")


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    line: int
    tokens: int
    message: str
    remediation: str
    related_paths: List[str] = field(default_factory=list)


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only context window budget auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Target file or directory to audit (default: current directory).",
    )
    parser.add_argument(
        "--max-total-tokens",
        type=int,
        default=32000,
        help="Maximum allowed total estimated tokens across target (default: 32000).",
    )
    parser.add_argument(
        "--max-file-tokens",
        type=int,
        default=8000,
        help="Maximum allowed estimated tokens per file (default: 8000).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report budget measurements and findings without failing on CRITICAL items.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format (default: json).",
    )
    parser.add_argument(
        "--ignore",
        default="",
        help="Comma-separated extra directory names to skip.",
    )
    return parser.parse_args(argv)


def collect_files(target: Path, extra_ignore: Set[str]) -> Tuple[List[Path], List[str]]:
    ignored = DEFAULT_IGNORED_DIRS | extra_ignore
    skipped: List[str] = []
    if target.is_file():
        if target.suffix.lower() in SCANNABLE_EXTENSIONS:
            return [target], skipped
        return [], [str(target)]

    files: List[Path] = []
    for item in sorted(target.rglob("*")):
        if not item.is_file():
            continue
        rel_parts = item.relative_to(target).parts
        if any(part in ignored for part in rel_parts[:-1]):
            continue
        if item.suffix.lower() not in SCANNABLE_EXTENSIONS:
            continue
        files.append(item)
    return files, skipped


def scan_target(
    target: Path,
    files: List[Path],
    max_total_tokens: int,
    max_file_tokens: int,
    dry_run: bool,
    skipped_files: List[str],
) -> dict:
    findings: List[Finding] = []
    file_stats: List[Dict[str, object]] = []
    total_tokens = 0
    scanned = 0
    block_occurrences: Dict[str, List[Tuple[str, int, str]]] = defaultdict(list)

    for fpath in files:
        rel = fpath.name if fpath == target else fpath.relative_to(target).as_posix()
        try:
            raw = fpath.read_bytes()
        except OSError:
            skipped_files.append(rel)
            continue

        if len(raw) > MAX_FILE_BYTES or b"\x00" in raw[:4096]:
            skipped_files.append(rel)
            continue

        text = raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        tokens = estimate_tokens(text)
        total_tokens += tokens
        scanned += 1
        lines = text.split("\n")
        file_stats.append(
            {
                "path": rel,
                "chars": len(text),
                "lines": len(lines),
                "estimated_tokens": tokens,
            }
        )

        # 1. Per-file token ceiling
        if tokens > max_file_tokens:
            sev = "CRITICAL" if tokens > (2 * max_file_tokens) else "MODERATE"
            findings.append(
                Finding(
                    severity=sev,
                    code="FILE_TOKEN_BUDGET_EXCEEDED",
                    path=rel,
                    line=1,
                    tokens=tokens,
                    message=(
                        f"File estimated at {tokens} tokens exceeds --max-file-tokens "
                        f"ceiling ({max_file_tokens})."
                    ),
                    remediation=(
                        "Split into smaller topic files behind progressive-disclosure pointers "
                        "or load only relevant line ranges."
                    ),
                )
            )

        # 2. Giant single-line minified/generated blobs
        longest_line_no = 0
        longest_line_len = 0
        giant_count = 0
        for idx, line in enumerate(lines, start=1):
            llen = len(line)
            if llen > GIANT_LINE_CHARS:
                giant_count += 1
                if llen > longest_line_len:
                    longest_line_len = llen
                    longest_line_no = idx
        if giant_count > 0:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="GIANT_SINGLE_LINE_BLOB",
                    path=rel,
                    line=longest_line_no,
                    tokens=estimate_tokens("x" * longest_line_len),
                    message=(
                        f"Found {giant_count} line(s) > {GIANT_LINE_CHARS} chars "
                        f"(longest: {longest_line_len} chars at line {longest_line_no})."
                    ),
                    remediation=(
                        "Exclude minified/generated blobs or single-line dumps from prompt context "
                        "and enforce explicit truncation caps."
                    ),
                )
            )

        # 3. Record normalized paragraph/block chunks (>= 200 chars) for cross-file dedupe
        cursor = 0
        seen_in_file: Set[str] = set()
        for match in BLANK_LINE_SPLIT_RE.finditer(text):
            chunk = text[cursor : match.start()]
            start_line = text.count("\n", 0, cursor) + 1
            cursor = match.end()
            norm = chunk.strip()
            if len(norm) >= DUPLICATE_MIN_CHARS:
                digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()
                if digest not in seen_in_file:
                    seen_in_file.add(digest)
                    preview = " ".join(norm.split())[:80]
                    block_occurrences[digest].append((rel, start_line, preview))
        # Final trailing chunk
        tail = text[cursor:]
        if len(tail.strip()) >= DUPLICATE_MIN_CHARS:
            norm = tail.strip()
            digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()
            if digest not in seen_in_file:
                start_line = text.count("\n", 0, cursor) + 1
                preview = " ".join(norm.split())[:80]
                block_occurrences[digest].append((rel, start_line, preview))

    # Emit duplicate block findings for chunks appearing in >= 2 distinct files
    for digest in sorted(block_occurrences):
        occ = block_occurrences[digest]
        if len(occ) < 2:
            continue
        first_path, first_line, preview = occ[0]
        all_paths = [f"{p}:{ln}" for p, ln, _ in occ]
        extra_copies = len(occ) - 1
        findings.append(
            Finding(
                severity="MODERATE",
                code="DUPLICATE_BLOCK_CHUNK",
                path=first_path,
                line=first_line,
                tokens=max(1, len(preview) // 4),
                message=(
                    f"Exact block (>= {DUPLICATE_MIN_CHARS} chars) repeated across {len(occ)} files "
                    f"({extra_copies} redundant copy/copies): '{preview}...'"
                ),
                remediation=(
                    "Keep one canonical copy in a shared reference file and replace duplicates "
                    "with concise path pointers."
                ),
                related_paths=all_paths,
            )
        )

    # 4. Total payload token ceiling
    if total_tokens > max_total_tokens:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="TOTAL_TOKEN_BUDGET_EXCEEDED",
                path=".",
                line=1,
                tokens=total_tokens,
                message=(
                    f"Total estimated payload ({total_tokens} tokens) exceeds "
                    f"--max-total-tokens ceiling ({max_total_tokens})."
                ),
                remediation=(
                    "Trim redundant excerpts, exclude generated artifacts, split large docs, "
                    "and load deep references on demand."
                ),
            )
        )

    findings.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 99), -f.tokens, f.path, f.line, f.code))
    largest_files = sorted(file_stats, key=lambda x: (-int(x["estimated_tokens"]), str(x["path"])))[:10]

    crit = sum(1 for f in findings if f.severity == "CRITICAL")
    mod = sum(1 for f in findings if f.severity == "MODERATE")
    minor = sum(1 for f in findings if f.severity == "MINOR")
    utilization_pct = round((total_tokens / max_total_tokens) * 100.0, 1)

    if crit > 0:
        verdict = "BLOCKED"
        status = "FAIL"
    elif mod > 0 or minor > 0:
        verdict = "OVER-BUDGET"
        status = "PASS"
    else:
        verdict = "WITHIN-BUDGET"
        status = "PASS"

    return {
        "status": status,
        "verdict": verdict,
        "target": str(target),
        "dry_run": dry_run,
        "max_total_tokens": max_total_tokens,
        "max_file_tokens": max_file_tokens,
        "files_scanned": scanned,
        "skipped_files": skipped_files,
        "total_tokens": total_tokens,
        "utilization_pct": utilization_pct,
        "largest_files": largest_files,
        "counts": {
            "critical": crit,
            "moderate": mod,
            "minor": minor,
            "total": len(findings),
        },
        "findings": [asdict(f) for f in findings],
    }


def render_text(report: dict) -> str:
    counts = report["counts"]
    lines = [
        f"Context Budget Audit - {report['target']}",
        f"Verdict: {report['verdict']} | Status: {report['status']} | Dry-run: {report['dry_run']}",
        (
            f"Tokens: {report['total_tokens']}/{report['max_total_tokens']} "
            f"({report['utilization_pct']}%) | max_file={report['max_file_tokens']} | "
            f"files={report['files_scanned']}"
        ),
        (
            f"Counts: critical={counts['critical']} | moderate={counts['moderate']} | "
            f"total={counts['total']}"
        ),
    ]
    if report["largest_files"]:
        lines.append("Largest files:")
        for entry in report["largest_files"][:5]:
            lines.append(f"  - {entry['path']}: ~{entry['estimated_tokens']} tokens ({entry['chars']} chars)")
    if not report["findings"]:
        lines.append("Findings: none")
        return "\n".join(lines)
    lines.append("Findings:")
    for f in report["findings"]:
        lines.append(
            f"  [{f['severity']}] {f['code']} ({f['path']}:{f['line']}) - {f['message']}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.max_total_tokens <= 0 or args.max_file_tokens <= 0:
        print("Error: --max-total-tokens and --max-file-tokens must be positive integers.", file=sys.stderr)
        return 2

    target = Path(args.target_path)
    if not target.exists():
        print(f"Error: target path does not exist: {target}", file=sys.stderr)
        return 2

    extra_ignore = {part.strip() for part in args.ignore.split(",") if part.strip()}
    files, skipped = collect_files(target, extra_ignore)
    report = scan_target(
        target=target,
        files=files,
        max_total_tokens=args.max_total_tokens,
        max_file_tokens=args.max_file_tokens,
        dry_run=args.dry_run,
        skipped_files=skipped,
    )

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))

    if args.dry_run:
        return 0
    return 1 if report["counts"]["critical"] > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
