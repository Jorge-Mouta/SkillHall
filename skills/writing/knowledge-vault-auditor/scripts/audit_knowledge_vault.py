#!/usr/bin/env python3
"""Deterministic, offline, read-only knowledge vault integrity auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes vault notes.

Checks:
  - Malformed or unclosed YAML frontmatter '---' (CRITICAL)
  - Broken [[wikilink]] and ![[embed]] targets (CRITICAL)
  - Broken relative Markdown [text](./path.md) links (CRITICAL)
  - Duplicate ambiguous note stems or aliases (MODERATE)
  - Empty, frontmatter-only, or heading-only stub notes (MODERATE)
  - Orphan notes with zero inbound and zero outbound links (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing/non-directory target
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    ".obsidian",
    ".trash",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
}

EXTERNAL_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
HEADING_ONLY_RE = re.compile(r"^ {0,3}#{1,6}(\s+.*)?$")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
WIKILINK_RE = re.compile(r"(!?)\[\[([^\[\]\r\n]+)\]\]")
MD_LINK_RE = re.compile(r"(!?)\[[^\[\]\r\n]*\]\(([^()\r\n]+)\)")
PERCENT_HEX_RE = re.compile(r"%([0-9a-fA-F]{2})")
KEY_VALUE_RE = re.compile(r"^([A-Za-z0-9_.\-/]+)\s*:(.*)$")
INLINE_CODE_RE = re.compile(r"(`+)(?!`)(.*?)(?<!`)\1")

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    line: int
    message: str
    suggestion: str


@dataclass
class NoteRecord:
    rel_path: str
    stem_norm: str
    rel_no_ext_norm: str
    rel_with_ext_norm: str
    aliases: List[str]
    frontmatter_ok: bool
    frontmatter_error: str | None
    body_start_line: int
    body_lines: List[Tuple[int, str]]
    is_stub: bool


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only PKM / Obsidian / Logseq Markdown vault auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_dir",
        nargs="?",
        default=".",
        help="Path to the Markdown knowledge vault directory (default: current directory).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without exiting non-zero on CRITICAL issues (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    parser.add_argument(
        "--ignore",
        default="",
        help="Comma-separated extra directory names to skip alongside defaults.",
    )
    return parser.parse_args(argv)


def offline_percent_decode(text: str) -> str:
    """Decode %XX escapes offline without importing networking modules."""
    raw = bytearray()
    idx = 0
    length = len(text)
    while idx < length:
        if text[idx] == "%" and idx + 2 < length:
            hex_part = text[idx + 1 : idx + 3]
            if all(ch in "0123456789abcdefABCDEF" for ch in hex_part):
                raw.append(int(hex_part, 16))
                idx += 3
                continue
        raw.extend(text[idx].encode("utf-8"))
        idx += 1
    return raw.decode("utf-8", errors="replace")


def normalize_key(value: str) -> str:
    return value.replace("\\", "/").strip().strip("/").lower()


def strip_matching_quotes(value: str) -> str:
    s = value.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        return s[1:-1].strip()
    return s


def has_balanced_quotes_and_brackets(value: str) -> Tuple[bool, str | None]:
    in_quote: str | None = None
    escaped = False
    square = 0
    curly = 0
    for ch in value:
        if escaped:
            escaped = False
            continue
        if in_quote == '"' and ch == "\\":
            escaped = True
            continue
        if in_quote is not None:
            if ch == in_quote:
                in_quote = None
            continue
        if ch in ("'", '"'):
            in_quote = ch
        elif ch == "[":
            square += 1
        elif ch == "]":
            square -= 1
            if square < 0:
                return False, "unmatched closing bracket ']'"
        elif ch == "{":
            curly += 1
        elif ch == "}":
            curly -= 1
            if curly < 0:
                return False, "unmatched closing brace '}'"
        elif ch == "#":
            # Inline YAML comment outside quotes/brackets
            break
    if in_quote is not None:
        return False, f"unclosed quote ({in_quote})"
    if square != 0:
        return False, "unclosed inline list bracket '['"
    if curly != 0:
        return False, "unclosed inline mapping brace '{'"
    return True, None


def split_inline_yaml_list(value: str) -> List[str]:
    inner = value.strip()[1:-1]
    if not inner.strip():
        return []
    items: List[str] = []
    buf: List[str] = []
    in_quote: str | None = None
    escaped = False
    for ch in inner:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if in_quote == '"' and ch == "\\":
            escaped = True
            continue
        if in_quote is not None:
            if ch == in_quote:
                in_quote = None
            buf.append(ch)
            continue
        if ch in ("'", '"'):
            in_quote = ch
            buf.append(ch)
        elif ch == ",":
            cleaned = strip_matching_quotes("".join(buf))
            if cleaned:
                items.append(cleaned)
            buf = []
        else:
            buf.append(ch)
    cleaned = strip_matching_quotes("".join(buf))
    if cleaned:
        items.append(cleaned)
    return items


def parse_frontmatter(lines: List[str]) -> Tuple[bool, str | None, List[str], int]:
    """Return (ok, error_message, aliases, body_start_index)."""
    if not lines or lines[0].strip() != "---":
        return True, None, [], 0

    closing_idx: int | None = None
    for idx in range(1, len(lines)):
        marker = lines[idx].strip()
        if marker in ("---", "..."):
            closing_idx = idx
            break

    if closing_idx is None:
        return False, "Frontmatter starts with '---' on line 1 but has no closing '---' delimiter.", [], len(lines)

    header_lines = lines[1:closing_idx]
    aliases: List[str] = []
    current_key: str | None = None
    in_block_scalar = False
    block_scalar_indent = 0

    for offset, raw in enumerate(header_lines, start=2):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        leading_prefix = raw[: len(raw) - len(raw.lstrip(" \t"))]
        if "\t" in leading_prefix:
            return False, f"Line {offset}: tab indentation is not valid in YAML frontmatter.", aliases, closing_idx + 1

        indent = len(leading_prefix)
        if in_block_scalar:
            if indent > block_scalar_indent:
                continue
            in_block_scalar = False

        if indent == 0:
            if stripped.startswith("- "):
                if current_key is None:
                    return False, f"Line {offset}: list item appears before any YAML key.", aliases, closing_idx + 1
                item = strip_matching_quotes(stripped[2:])
                if current_key in ("aliases", "alias") and item:
                    aliases.append(item)
                continue

            match = KEY_VALUE_RE.match(stripped)
            if not match:
                return False, f"Line {offset}: invalid YAML mapping line '{stripped}'.", aliases, closing_idx + 1
            key = match.group(1).strip().lower()
            val = match.group(2).strip()
            current_key = key

            if val in ("|", "|-", "|+", ">", ">-", ">+"):
                in_block_scalar = True
                block_scalar_indent = indent
                continue

            if val:
                ok, err = has_balanced_quotes_and_brackets(val)
                if not ok:
                    return False, f"Line {offset}: malformed value for '{key}': {err}.", aliases, closing_idx + 1
                if key in ("aliases", "alias"):
                    if val.startswith("[") and val.endswith("]"):
                        aliases.extend(split_inline_yaml_list(val))
                    else:
                        cleaned = strip_matching_quotes(val.split(" #", 1)[0])
                        if cleaned:
                            aliases.append(cleaned)
        else:
            if stripped.startswith("- "):
                if current_key is None:
                    return False, f"Line {offset}: indented list item has no parent YAML key.", aliases, closing_idx + 1
                item_val = stripped[2:].strip()
                ok, err = has_balanced_quotes_and_brackets(item_val)
                if not ok:
                    return False, f"Line {offset}: malformed list entry: {err}.", aliases, closing_idx + 1
                if current_key in ("aliases", "alias"):
                    cleaned = strip_matching_quotes(item_val.split(" #", 1)[0])
                    if cleaned:
                        aliases.append(cleaned)
            elif ":" in stripped:
                _, nested_val = stripped.split(":", 1)
                if nested_val.strip():
                    ok, err = has_balanced_quotes_and_brackets(nested_val.strip())
                    if not ok:
                        return False, f"Line {offset}: malformed nested value: {err}.", aliases, closing_idx + 1
            elif current_key is None:
                return False, f"Line {offset}: unexpected indented content in YAML frontmatter.", aliases, closing_idx + 1

    return True, None, aliases, closing_idx + 1


def extract_non_fenced_lines(lines: List[str], start_idx: int) -> List[Tuple[int, str]]:
    """Return (1-based line_number, line_text) pairs outside fenced code blocks."""
    result: List[Tuple[int, str]] = []
    fence_char: str | None = None
    fence_len = 0

    for idx in range(start_idx, len(lines)):
        line = lines[idx]
        if fence_char is None:
            m = FENCE_OPEN_RE.match(line)
            if m:
                marker = m.group(1)
                fence_char = marker[0]
                fence_len = len(marker)
                continue
            result.append((idx + 1, line))
        else:
            close_pat = re.compile(rf"^ {{0,3}}{re.escape(fence_char)}{{{fence_len},}}\s*$")
            if close_pat.match(line):
                fence_char = None
                fence_len = 0
    return result


def mask_inline_code(line: str) -> str:
    return INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), line)


def is_stub_body(raw_body_lines: List[str]) -> bool:
    joined = "\n".join(raw_body_lines)
    without_comments = HTML_COMMENT_RE.sub("", joined)
    for line in without_comments.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if HEADING_ONLY_RE.match(stripped):
            continue
        return False
    return True


def strip_wikilink_target(raw_inner: str) -> str:
    no_alias = raw_inner.split("|", 1)[0]
    no_heading = no_alias.split("#", 1)[0]
    return no_heading.strip()


def resolve_relative_link(target: str, source_note: Path, vault_root: Path) -> Tuple[bool, str | None]:
    """Return (exists, resolved_rel_md_path_if_note)."""
    cleaned = target.strip()
    if cleaned.startswith("<") and cleaned.endswith(">"):
        cleaned = cleaned[1:-1].strip()
    if not cleaned:
        return True, None
    if cleaned.startswith("#"):
        return True, None
    if EXTERNAL_SCHEME_RE.match(cleaned):
        return True, None
    if cleaned.startswith("//"):
        return True, None

    # Remove fragment and query
    cleaned = cleaned.split("#", 1)[0].split("?", 1)[0].strip()
    if not cleaned:
        return True, None

    decoded = offline_percent_decode(cleaned)
    if decoded.startswith("/"):
        base_candidate = (vault_root / decoded.lstrip("/")).resolve()
    else:
        base_candidate = (source_note.parent / decoded).resolve()

    vault_resolved = vault_root.resolve()
    try:
        base_candidate.relative_to(vault_resolved)
    except ValueError:
        return False, None

    candidates = [base_candidate]
    if not base_candidate.suffix:
        candidates.append(base_candidate.with_suffix(".md"))

    for cand in candidates:
        if cand.exists():
            rel = cand.relative_to(vault_resolved).as_posix()
            if cand.is_file() and cand.suffix.lower() == ".md":
                return True, rel
            return True, None
    return False, None


def audit_vault(vault_dir: Path, extra_ignores: Set[str], dry_run: bool) -> Dict[str, object]:
    ignored_dirs = set(DEFAULT_IGNORED_DIRS) | extra_ignores
    findings: List[Finding] = []
    notes: Dict[str, NoteRecord] = {}
    all_files_norm: Dict[str, str] = {}
    all_basenames_norm: Dict[str, List[str]] = defaultdict(list)

    for root_str, dirnames, filenames in os.walk(vault_dir, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored_dirs)
        current = Path(root_str)
        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.is_symlink():
                continue
            rel_posix = fpath.relative_to(vault_dir).as_posix()
            norm_full = normalize_key(rel_posix)
            all_files_norm[norm_full] = rel_posix
            all_basenames_norm[fname.lower()].append(rel_posix)

            if fpath.suffix.lower() != ".md":
                continue

            try:
                raw_text = fpath.read_text(encoding="utf-8-sig", errors="replace")
            except OSError as exc:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="UNREADABLE_NOTE",
                        path=rel_posix,
                        line=1,
                        message=f"Could not read note file: {exc}",
                        suggestion="Verify file permissions and UTF-8 encoding.",
                    )
                )
                continue

            lines = raw_text.splitlines()
            fm_ok, fm_err, aliases, body_start_idx = parse_frontmatter(lines)
            if not fm_ok and fm_err:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="MALFORMED_FRONTMATTER",
                        path=rel_posix,
                        line=1,
                        message=fm_err,
                        suggestion="Fix YAML frontmatter closure and syntax so aliases and tags parse cleanly.",
                    )
                )

            non_fenced = extract_non_fenced_lines(lines, body_start_idx)
            raw_body_lines = lines[body_start_idx:]
            stub = is_stub_body(raw_body_lines)
            rel_no_ext = rel_posix[:-3] if rel_posix.lower().endswith(".md") else rel_posix
            stem = Path(rel_posix).stem

            notes[rel_posix] = NoteRecord(
                rel_path=rel_posix,
                stem_norm=normalize_key(stem),
                rel_no_ext_norm=normalize_key(rel_no_ext),
                rel_with_ext_norm=norm_full,
                aliases=aliases,
                frontmatter_ok=fm_ok,
                frontmatter_error=fm_err,
                body_start_line=body_start_idx + 1,
                body_lines=non_fenced,
                is_stub=stub,
            )

    stem_index: Dict[str, List[str]] = defaultdict(list)
    rel_no_ext_index: Dict[str, str] = {}
    alias_index: Dict[str, List[str]] = defaultdict(list)

    for rel_posix, note in sorted(notes.items()):
        stem_index[note.stem_norm].append(rel_posix)
        rel_no_ext_index[note.rel_no_ext_norm] = rel_posix
        seen_self_aliases: Set[str] = set()
        for alias in note.aliases:
            norm_alias = normalize_key(alias)
            if not norm_alias or norm_alias in seen_self_aliases:
                continue
            seen_self_aliases.add(norm_alias)
            alias_index[norm_alias].append(rel_posix)

    # Duplicate stems
    for stem_norm, paths in sorted(stem_index.items()):
        if len(paths) > 1:
            sorted_paths = sorted(paths)
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="DUPLICATE_NOTE_TITLE",
                    path=sorted_paths[0],
                    line=1,
                    message=(
                        f"Duplicate note title/stem '{stem_norm}' across {len(sorted_paths)} notes: "
                        f"{', '.join(sorted_paths)}."
                    ),
                    suggestion="Rename duplicates or qualify links with folder paths to prevent ambiguous wikilinks.",
                )
            )

    # Duplicate / colliding aliases
    for norm_alias, owners in sorted(alias_index.items()):
        unique_owners = sorted(set(owners))
        stem_owners = sorted(set(stem_index.get(norm_alias, [])))
        other_stem_owners = [p for p in stem_owners if p not in unique_owners]
        if len(unique_owners) > 1:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="DUPLICATE_ALIAS",
                    path=unique_owners[0],
                    line=1,
                    message=(
                        f"Alias '{norm_alias}' is defined on multiple notes: "
                        f"{', '.join(unique_owners)}."
                    ),
                    suggestion="Assign unique aliases per concept to remove wikilink ambiguity.",
                )
            )
        elif other_stem_owners:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="DUPLICATE_ALIAS",
                    path=unique_owners[0],
                    line=1,
                    message=(
                        f"Alias '{norm_alias}' collides with note stem on: "
                        f"{', '.join(other_stem_owners)}."
                    ),
                    suggestion="Disambiguate the alias so it does not shadow an existing note title.",
                )
            )

    # Stub notes
    for rel_posix, note in sorted(notes.items()):
        if note.is_stub:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="EMPTY_STUB_NOTE",
                    path=rel_posix,
                    line=1,
                    message="Note is empty, frontmatter-only, or contains only headings with no body content.",
                    suggestion="Populate the note, merge with an existing topic note, or archive after confirmation.",
                )
            )

    inbound: Dict[str, Set[str]] = defaultdict(set)
    outbound: Dict[str, Set[str]] = defaultdict(set)
    total_links_checked = 0

    for rel_posix, note in sorted(notes.items()):
        note_abs = vault_dir / rel_posix
        for line_no, raw_line in note.body_lines:
            masked = mask_inline_code(raw_line)

            for match in WIKILINK_RE.finditer(masked):
                is_embed = match.group(1) == "!"
                inner = match.group(2)
                raw_target = strip_wikilink_target(inner)
                if not raw_target:
                    # Pure heading anchor like [[#Section]]
                    continue
                total_links_checked += 1
                norm_target = normalize_key(raw_target)
                norm_no_md = norm_target[:-3] if norm_target.endswith(".md") else norm_target

                matched_note: str | None = None
                if norm_target in all_files_norm:
                    candidate = all_files_norm[norm_target]
                    if candidate.lower().endswith(".md"):
                        matched_note = candidate
                elif norm_no_md in rel_no_ext_index:
                    matched_note = rel_no_ext_index[norm_no_md]
                elif norm_no_md in stem_index:
                    matched_note = stem_index[norm_no_md][0]
                elif norm_no_md in alias_index:
                    matched_note = alias_index[norm_no_md][0]
                elif is_embed and norm_target in all_basenames_norm:
                    # Attachment embed found by basename
                    continue
                elif "/" not in norm_target and norm_target in all_basenames_norm:
                    # Direct attachment reference like [[diagram.pdf]]
                    continue
                else:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="BROKEN_WIKILINK",
                            path=rel_posix,
                            line=line_no,
                            message=f"Broken wikilink target '[[{raw_target}]]' does not match any note or alias.",
                            suggestion="Update the link to an existing note stem/alias or create the target note with approval.",
                        )
                    )
                    continue

                if matched_note and matched_note != rel_posix:
                    outbound[rel_posix].add(matched_note)
                    inbound[matched_note].add(rel_posix)

            for match in MD_LINK_RE.finditer(masked):
                raw_url = match.group(2).strip()
                if not raw_url or raw_url.startswith("#") or EXTERNAL_SCHEME_RE.match(raw_url):
                    continue
                # Strip optional markdown link title e.g. (./note.md "Title")
                url_part = raw_url.split()[0] if not raw_url.startswith("<") else raw_url
                if url_part.startswith("#") or EXTERNAL_SCHEME_RE.match(url_part) or url_part.startswith("//"):
                    continue
                total_links_checked += 1
                exists, resolved_note = resolve_relative_link(url_part, note_abs, vault_dir)
                if not exists:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="BROKEN_RELATIVE_LINK",
                            path=rel_posix,
                            line=line_no,
                            message=f"Broken relative Markdown link target '{url_part}' does not exist.",
                            suggestion="Verify relative path, filename casing, and percent-encoding for spaces.",
                        )
                    )
                elif resolved_note and resolved_note != rel_posix:
                    outbound[rel_posix].add(resolved_note)
                    inbound[resolved_note].add(rel_posix)

    # Orphan notes: zero inbound AND zero outbound edges
    orphan_count = 0
    for rel_posix in sorted(notes.keys()):
        if not inbound.get(rel_posix) and not outbound.get(rel_posix):
            orphan_count += 1
            findings.append(
                Finding(
                    severity="MINOR",
                    code="ORPHAN_NOTE",
                    path=rel_posix,
                    line=1,
                    message="Note has zero inbound and zero outbound links to other notes in the vault.",
                    suggestion="Link from a relevant topic index/MOC or confirm it is intentionally standalone.",
                )
            )

    findings.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 99), f.code, f.path, f.line))

    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif findings:
        status = "findings"
    else:
        status = "clean"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1

    return {
        "status": status,
        "dry_run": dry_run,
        "target": vault_dir.as_posix(),
        "ignored_dirs": sorted(ignored_dirs),
        "summary": {
            "notes_scanned": len(notes),
            "links_checked": total_links_checked,
            "orphan_notes": orphan_count,
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(f) for f in findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Knowledge Vault Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Notes: {summary['notes_scanned']} | Links checked: {summary['links_checked']} | "
            f"Orphans: {summary['orphan_notes']}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    findings = report["findings"]
    if findings:
        lines.append("")
        for item in findings:
            lines.append(
                f"{item['severity']} | {item['code']} | {item['path']}:{item['line']} | {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target_dir = Path(args.target_dir).resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        sys.stderr.write(f"error: vault directory does not exist or is not a directory: {args.target_dir}\n")
        return 2

    extra_ignores = {part.strip() for part in args.ignore.split(",") if part.strip()}
    report = audit_vault(vault_dir=target_dir, extra_ignores=extra_ignores, dry_run=args.dry_run)

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
