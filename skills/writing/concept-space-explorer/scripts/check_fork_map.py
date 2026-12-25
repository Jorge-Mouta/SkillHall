#!/usr/bin/env python3
"""Deterministic structural verifier for a concept-space-explorer fork map."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

REQUIRED_HEADINGS = [
    "## Seed & Source Mode",
    "## Term Sense Map",
    "## Position Space & Axes of Disagreement",
    "## Intuition Pumps",
    "## Limit Cases & Inversions",
    "## Analogies & Breaking Points",
    "## Personal-Source Prompts",
    "## Fork Ledger",
]

SOURCE_MODES = {"closed-book", "foils", "web-sourced"}
PROVENANCE_TAGS = ("[AUTHOR-SEED]", "[EXPLORER-CONSTRUCTION]", "[FOIL]", "[EXTERNAL-SOURCE]")
BROKEN_ANALOGY_EXCUSES = {"none", "n/a", "na", "no limits", "nowhere", "never", "none at all"}


def _section_bodies(text: str) -> Dict[str, str]:
    matches = list(re.finditer(r"^## (?!#).+$", text, re.MULTILINE))
    sections: Dict[str, str] = {}
    for idx, m in enumerate(matches):
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        sections[m.group(0).strip()] = text[start:end].strip()
    return sections


def _field_value(line: str, label: str) -> str:
    m = re.search(r"(?:^|\|)\s*" + re.escape(label) + r"\s*:\s*([^|]+)", line)
    return m.group(1).strip() if m else ""


def check_fork_map(text: str) -> List[str]:
    errors: List[str] = []

    actual_headings = [m.group(0).strip() for m in re.finditer(r"^## (?!#).+$", text, re.MULTILINE)]
    if actual_headings != REQUIRED_HEADINGS:
        errors.append(
            "HEADINGS-MISMATCH: expected exact eight headings in order; got "
            + json.dumps(actual_headings, ensure_ascii=False)
        )
        return errors

    sec = _section_bodies(text)
    for heading in REQUIRED_HEADINGS:
        if not sec.get(heading, "").strip():
            errors.append(f"EMPTY-SECTION: {heading} has no content")

    # 1. Seed & Source Mode
    mode_lines = re.findall(r"(?m)^\s*-\s*Source Mode:\s*([^\n]+)$", sec["## Seed & Source Mode"])
    mode = mode_lines[0].strip() if mode_lines else ""
    if mode not in SOURCE_MODES:
        errors.append(f"INVALID-SOURCE-MODE: expected one of {sorted(SOURCE_MODES)}, got {mode!r}")
    seed_line = re.search(r"(?m)^\s*-\s*Seed:\s*([^\n]+)$", sec["## Seed & Source Mode"])
    if not seed_line or len(seed_line.group(1).strip().strip('"')) < 3:
        errors.append("MISSING-SEED-QUOTE: Seed must quote the author's seed verbatim")

    # Source-mode hygiene across the full document
    if mode in {"closed-book", "foils"}:
        if "[EXTERNAL-SOURCE]" in text or "http://" in text or "https://" in text:
            errors.append("SOURCE-MODE-VIOLATION: external source tags or URLs are forbidden in closed-book and foils modes")
    if mode == "closed-book" and "[FOIL]" in text:
        errors.append("CLOSED-BOOK-FOIL-LEAK: closed-book mode forbids model-knowledge foil entries")

    # 2. Term Sense Map
    sense_lines = [l for l in sec["## Term Sense Map"].splitlines() if re.match(r"^\s*-\s*T\d+\b", l)]
    if len(sense_lines) < 2:
        errors.append("INSUFFICIENT-SENSES: need at least 2 T-entries in Term Sense Map")
    for l in sense_lines:
        if not _field_value(l, "In") or not _field_value(l, "Out"):
            errors.append(f"SENSE-MISSING-EXAMPLES: sense line needs non-empty In: and Out: examples ({l.strip()[:60]})")

    # 3. Position Space
    axis_lines = [l for l in sec["## Position Space & Axes of Disagreement"].splitlines() if re.match(r"^\s*-\s*Axis A\d+\b", l)]
    if len(axis_lines) < 2:
        errors.append("INSUFFICIENT-AXES: need at least 2 Axis A-entries")
    pos_lines = [l for l in sec["## Position Space & Axes of Disagreement"].splitlines() if re.match(r"^\s*-\s*P\d+\b", l)]
    if len(pos_lines) < 3:
        errors.append("INSUFFICIENT-POSITIONS: need at least 3 P-entries in Position Space")
    for l in pos_lines:
        if not any(tag in l for tag in PROVENANCE_TAGS):
            errors.append(f"MISSING-PROVENANCE-TAG: position entry lacks provenance tag ({l.strip()[:60]})")
        steel = _field_value(l, "Steelman")
        if len(steel.split()) < 3:
            errors.append(f"WEAK-STEELMAN: position needs a substantive Steelman (>=3 words) ({l.strip()[:60]})")
    if not any("[ASSUMPTION-DENIER]" in l for l in pos_lines):
        errors.append("MISSING-ASSUMPTION-DENIER: Position Space needs at least one [ASSUMPTION-DENIER] family")

    # 4. Intuition Pumps
    pump_lines = [l for l in sec["## Intuition Pumps"].splitlines() if re.match(r"^\s*-\s*E\d+\b", l)]
    if len(pump_lines) < 2:
        errors.append("INSUFFICIENT-PUMPS: need at least 2 E-entry intuition pumps")
    for l in pump_lines:
        if "Splits" not in l:
            errors.append(f"PUMP-MISSING-SPLITS: pump must name what it Splits ({l.strip()[:60]})")
        va = _field_value(l, "Verdict A")
        vb = _field_value(l, "Verdict B")
        ask = _field_value(l, "Ask")
        if not va or not vb:
            errors.append(f"PUMP-MISSING-VERDICTS: pump needs Verdict A and Verdict B ({l.strip()[:60]})")
        elif va.lower().strip(".") == vb.lower().strip("."):
            errors.append(f"PUMP-NON-DIFFERENTIAL: Verdict A and Verdict B are identical ({l.strip()[:60]})")
        if "?" not in ask:
            errors.append(f"PUMP-MISSING-ASK: pump needs an Ask differential question ending in ? ({l.strip()[:60]})")

    # 5. Limit Cases
    limit_lines = [l for l in sec["## Limit Cases & Inversions"].splitlines() if re.match(r"^\s*-\s*L\d+\b", l)]
    if len(limit_lines) < 2:
        errors.append("INSUFFICIENT-LIMIT-CASES: need at least 2 L-entries")
    for l in limit_lines:
        if not _field_value(l, "Implication"):
            errors.append(f"LIMIT-MISSING-IMPLICATION: limit case needs Implication field ({l.strip()[:60]})")

    # 6. Analogies & Breaking Points
    analogy_lines = [l for l in sec["## Analogies & Breaking Points"].splitlines() if re.match(r"^\s*-\s*A\d+\b", l)]
    if len(analogy_lines) < 1:
        errors.append("MISSING-ANALOGY: need at least 1 A-entry analogy")
    for l in analogy_lines:
        if not _field_value(l, "Maps"):
            errors.append(f"ANALOGY-MISSING-MAPS: analogy needs non-empty Maps field ({l.strip()[:60]})")
        brk = re.search(r"Breaks Down Where\s*:\s*([^\n]+)$", l)
        brk_val = brk.group(1).strip().lower().rstrip(".") if brk else ""
        if not brk_val or brk_val in BROKEN_ANALOGY_EXCUSES:
            errors.append(f"ANALOGY-NO-BREAKING-POINT: Breaks Down Where must state a real boundary ({l.strip()[:60]})")

    # 7. Personal-Source Prompts
    personal_lines = [l for l in sec["## Personal-Source Prompts"].splitlines() if re.match(r"^\s*-\s*Q\d+\b", l) and "?" in l]
    if len(personal_lines) < 2:
        errors.append("INSUFFICIENT-PERSONAL-PROMPTS: need at least 2 Q-entries phrased as questions")

    # 8. Fork Ledger
    fork_lines = [l for l in sec["## Fork Ledger"].splitlines() if re.match(r"^\s*-\s*F-\d+\b", l)]
    if len(fork_lines) < 3:
        errors.append("INSUFFICIENT-FORKS: need at least 3 F- entries in Fork Ledger")
    seen_forks = set()
    for l in fork_lines:
        fid = re.match(r"^\s*-\s*(F-\d+)\b", l).group(1)
        if fid in seen_forks:
            errors.append(f"DUPLICATE-FORK-ID: {fid} appears more than once")
        seen_forks.add(fid)
        if "ADOPTED" in l:
            errors.append(f"AUTHOR-COMMITMENT-FABRICATION: explorer cannot mark {fid} ADOPTED; forks must be OPEN")
        elif "[OPEN]" not in l and "Status: OPEN" not in l:
            errors.append(f"FORK-NOT-OPEN: {fid} must be tagged [OPEN] or Status: OPEN")
        load = re.search(r"Load-bearing:\s*(yes|no)\b", l, re.I)
        if not load:
            errors.append(f"FORK-MISSING-LOAD-BEARING: {fid} needs Load-bearing: yes or no")
        if not _field_value(l, "From"):
            errors.append(f"FORK-MISSING-FROM: {fid} needs From: link to source entries")

    return errors


def main(argv: Any = None) -> int:
    parser = argparse.ArgumentParser(description="Verify a concept-space-explorer fork map.")
    parser.add_argument("path", help="Path to the fork map Markdown file")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    parser.add_argument("--dry-run", action="store_true", help="Read-only check (accepted for CLI parity)")
    args = parser.parse_args(argv)

    target = Path(args.path)
    if not target.is_file():
        payload = {"status": "ERROR", "errors": [f"File not found: {args.path}"]}
        print(json.dumps(payload, indent=2) if args.format == "json" else "STATUS: ERROR (file not found)")
        return 2
    try:
        text = target.read_bytes().decode("utf-8")
    except (UnicodeDecodeError, OSError) as exc:
        payload = {"status": "ERROR", "errors": [f"Cannot read UTF-8 file: {exc}"]}
        print(json.dumps(payload, indent=2) if args.format == "json" else f"STATUS: ERROR ({exc})")
        return 2

    errors = check_fork_map(text)
    status = "PASS" if not errors else "FAIL"
    if args.format == "json":
        print(json.dumps({"status": status, "error_count": len(errors), "errors": errors}, indent=2))
    else:
        print(f"STATUS: {status} (errors={len(errors)})")
        for e in errors:
            print(f"  ERROR: {e}")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
