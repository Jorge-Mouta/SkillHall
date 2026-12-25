#!/usr/bin/env python3
"""Deterministic verifier for a socratic-interlocutor dialectic ledger."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

REQUIRED_HEADINGS = [
    "## Session & Source Mode",
    "## Adopted Commitments",
    "## Rejected Options",
    "## Parked Tensions",
    "## Foil Positions",
    "## Open Forks",
]

SOURCE_MODES = {"closed-book", "foils", "web-sourced"}
CLUSTER_STATUSES = {"INTERROGATING", "BUDGET-HALTED", "READY-FOR-DRAFT"}
BAD_PLACEHOLDERS = {"", "tbd", "todo", "none", "n/a", "na", "unknown"}


def _is_blank_value(val: str) -> bool:
    clean = val.strip().strip('"').strip("'").rstrip(".").lower()
    return clean in BAD_PLACEHOLDERS


def _field(block: str, label: str) -> str:
    m = re.search(r"(?m)^\s*-\s*" + re.escape(label) + r"\s*:\s*([^\n]*)$", block)
    return m.group(1).strip() if m else ""


def _inline_field(line: str, label: str) -> str:
    m = re.search(r"(?:^|\|)\s*" + re.escape(label) + r"\s*:\s*([^|]+)", line)
    return m.group(1).strip() if m else ""


def _sections(text: str) -> Dict[str, str]:
    matches = list(re.finditer(r"^## (?!#).+$", text, re.MULTILINE))
    out: Dict[str, str] = {}
    for idx, m in enumerate(matches):
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        out[m.group(0).strip()] = text[m.end():end].strip()
    return out


def _decision_blocks(section: str) -> List[Tuple[str, str]]:
    matches = list(re.finditer(r"(?m)^###\s+(D-\d+)\s*$", section))
    blocks: List[Tuple[str, str]] = []
    for idx, m in enumerate(matches):
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(section)
        blocks.append((m.group(1), section[m.end():end]))
    return blocks


def check_ledger(text: str) -> List[str]:
    errors: List[str] = []
    actual_headings = [m.group(0).strip() for m in re.finditer(r"^## (?!#).+$", text, re.MULTILINE)]
    if actual_headings != REQUIRED_HEADINGS:
        errors.append("HEADINGS-MISMATCH: expected exact six headings in order; got " + json.dumps(actual_headings))
        return errors

    sec = _sections(text)
    for h in REQUIRED_HEADINGS:
        if not sec.get(h, "").strip():
            errors.append(f"EMPTY-SECTION: {h} must contain entries or an explicit None placeholder line")

    # 1. Session & Source Mode
    s_sec = sec["## Session & Source Mode"]
    mode = _field(s_sec, "Source Mode")
    if mode not in SOURCE_MODES:
        errors.append(f"INVALID-SOURCE-MODE: expected {sorted(SOURCE_MODES)}, got {mode!r}")
    status = _field(s_sec, "Cluster Status")
    if status not in CLUSTER_STATUSES:
        errors.append(f"INVALID-CLUSTER-STATUS: got {status!r}")

    rb_raw = _field(s_sec, "Round Budget")
    cr_raw = _field(s_sec, "Current Round")
    rb = int(rb_raw) if rb_raw.isdigit() else 0
    cr = int(cr_raw) if cr_raw.isdigit() else 0
    if rb < 1:
        errors.append(f"INVALID-ROUND-BUDGET: Round Budget must be a positive integer, got {rb_raw!r}")
    if cr < 1:
        errors.append(f"INVALID-CURRENT-ROUND: Current Round must be a positive integer, got {cr_raw!r}")
    elif rb >= 1 and cr > rb:
        errors.append(f"ROUND-BUDGET-EXCEEDED: Current Round ({cr}) exceeds Round Budget ({rb})")

    # Source-mode hygiene
    if mode in {"closed-book", "foils"}:
        if "[EXTERNAL-SOURCE]" in text or "http://" in text or "https://" in text:
            errors.append("SOURCE-MODE-VIOLATION: external source tags or URLs are forbidden in closed-book and foils modes")

    # 2. Adopted Commitments
    blocks = _decision_blocks(sec["## Adopted Commitments"])
    if not blocks and not re.search(r"(?m)^\s*-\s*None adopted yet\.\s*$", sec["## Adopted Commitments"]):
        errors.append("EMPTY-ADOPTED-UNMARKED: use '### D-01' blocks or '- None adopted yet.'")

    seen_ids = set()
    active_props: Dict[str, str] = {}
    active_adopted_count = 0
    for did, body in blocks:
        if did in seen_ids:
            errors.append(f"DUPLICATE-DECISION-ID: {did} appears more than once")
        seen_ids.add(did)

        prop = _field(body, "Proposition")
        scope = _field(body, "Scope")
        bound = _field(body, "Boundary")
        quote = _field(body, "Author Quote").strip('"').strip("'").strip()
        fork = _field(body, "Fork")
        rnd_raw = _field(body, "Round")
        d_status = _field(body, "Status")

        for label, val in (("Proposition", prop), ("Scope", scope), ("Boundary", bound)):
            if _is_blank_value(val):
                errors.append(f"MISSING-DECISION-FIELD: {did} has blank or placeholder {label}")
        if len(quote) < 4 or _is_blank_value(quote):
            errors.append(f"MISSING-AUTHOR-QUOTE: {did} needs a verbatim or confirmed Author Quote (>=4 chars)")
        if not re.fullmatch(r"F-\d+", fork):
            errors.append(f"INVALID-FORK-REF: {did} Fork must look like F-01, got {fork!r}")
        rnd = int(rnd_raw) if rnd_raw.isdigit() else 0
        if rnd < 1 or (cr >= 1 and rnd > cr):
            errors.append(f"INVALID-DECISION-ROUND: {did} Round ({rnd_raw!r}) must be >=1 and <= Current Round ({cr})")
        if not _is_blank_value(prop) and not _is_blank_value(scope) and not _is_blank_value(bound):
            nb = bound.lower().rstrip(".")
            ns = scope.lower().rstrip(".")
            overlap = len(set(nb.split()) & set(ns.split())) / max(1, len(set(nb.split()) | set(ns.split())))
            if nb == ns or nb == f"not {ns}" or overlap >= 0.8:
                errors.append(f"TAUTOLOGICAL-BOUNDARY: {did} Boundary merely repeats or near-repeats Scope")

        if d_status == "SUPERSEDED":
            sup = _field(body, "Superseded By")
            if not re.fullmatch(r"D-\d+", sup) or sup == did:
                errors.append(f"MISSING-SUPERSEDED-BY: {did} needs Superseded By: D-NN pointing to a different entry")
        elif d_status != "ADOPTED":
            errors.append(f"INVALID-DECISION-STATUS: {did} Status must be ADOPTED or SUPERSEDED, got {d_status!r}")
        else:
            active_adopted_count += 1
            if not _is_blank_value(prop):
                key = re.sub(r"\s+", " ", prop.lower().strip())
                if key in active_props:
                    errors.append(f"DUPLICATE-ACTIVE-PROPOSITION: {did} and {active_props[key]} share an active Proposition")
                active_props[key] = did

    for did, body in blocks:
        if _field(body, "Status") == "SUPERSEDED":
            sup = _field(body, "Superseded By")
            if re.fullmatch(r"D-\d+", sup) and sup not in seen_ids:
                errors.append(f"DANGLING-SUPERSEDED-BY: {did} Superseded By {sup} does not match any D-entry")

    # 3. Rejected Options
    rej_lines = [l for l in sec["## Rejected Options"].splitlines() if l.strip().startswith("-")]
    has_real_rej = False
    for l in rej_lines:
        if re.match(r"^\s*-\s*None yet\.\s*$", l):
            continue
        has_real_rej = True
        if not re.match(r"^\s*-\s*\[F-\d+\]", l):
            errors.append(f"REJECTED-MISSING-FORK: rejected line needs [F-NN] tag ({l.strip()[:50]})")
        reason = _inline_field(l, "Reason")
        if len(reason) < 5 or _is_blank_value(reason):
            errors.append(f"REJECTED-MISSING-REASON: rejected option needs a substantive Reason ({l.strip()[:50]})")
    if not rej_lines:
        errors.append("EMPTY-REJECTED-SECTION: list rejected options or '- None yet.'")

    # 4. Parked Tensions
    park_lines = [l for l in sec["## Parked Tensions"].splitlines() if l.strip().startswith("-")]
    if not park_lines:
        errors.append("EMPTY-PARKED-SECTION: list parked tensions or '- None yet.'")
    for l in park_lines:
        if re.match(r"^\s*-\s*None yet\.\s*$", l):
            continue
        if not re.match(r"^\s*-\s*\[F-\d+\]", l):
            errors.append(f"PARKED-MISSING-FORK: parked line needs [F-NN] tag ({l.strip()[:50]})")
        for fld in ("Pull A", "Pull B", "Stakes"):
            if _is_blank_value(_inline_field(l, fld)):
                errors.append(f"PARKED-MISSING-FIELD: parked line needs non-empty {fld} ({l.strip()[:50]})")

    # 5. Foil Positions
    foil_lines = [l for l in sec["## Foil Positions"].splitlines() if l.strip().startswith("-")]
    if not foil_lines:
        errors.append("EMPTY-FOIL-SECTION: list foils or '- None yet.'")
    for l in foil_lines:
        if re.match(r"^\s*-\s*None yet\.\s*$", l):
            continue
        if "[FOIL]" not in l or not re.match(r"^\s*-\s*\[F-\d+\]", l):
            errors.append(f"FOIL-MISSING-TAG: foil lines require [F-NN] and [FOIL] tags ({l.strip()[:50]})")
        if "Status: ADOPTED" in l or "ADOPTED" in l:
            errors.append(f"FOIL-MARKED-ADOPTED: foil entries cannot be marked ADOPTED ({l.strip()[:50]})")

    # 6. Open Forks
    open_lines = [l for l in sec["## Open Forks"].splitlines() if l.strip().startswith("-")]
    if not open_lines:
        errors.append("EMPTY-OPEN-SECTION: list open forks or '- None open.'")
    seen_open = set()
    load_bearing_open = 0
    for l in open_lines:
        if re.match(r"^\s*-\s*None open\.\s*$", l):
            continue
        m = re.match(r"^\s*-\s*\[(F-\d+)\]\s*([^|]+)", l)
        if not m or _is_blank_value(m.group(2) if m else ""):
            errors.append(f"OPEN-FORK-MALFORMED: expected '- [F-NN] question | Load-bearing: yes|no' ({l.strip()[:50]})")
            continue
        fid = m.group(1)
        if fid in seen_open:
            errors.append(f"DUPLICATE-OPEN-FORK: {fid} appears more than once in Open Forks")
        seen_open.add(fid)
        lm = re.search(r"Load-bearing:\s*(yes|no)\b", l, re.I)
        if not lm:
            errors.append(f"OPEN-FORK-MISSING-LOAD-BEARING: {fid} needs Load-bearing: yes or no")
        elif lm.group(1).lower() == "yes":
            load_bearing_open += 1

    if status == "READY-FOR-DRAFT":
        if load_bearing_open > 0:
            errors.append(f"UNCLOSED-LOAD-BEARING-FORK: READY-FOR-DRAFT forbidden while {load_bearing_open} Load-bearing open fork(s) remain")
        if active_adopted_count < 1:
            errors.append("READY-WITHOUT-COMMITMENTS: READY-FOR-DRAFT requires at least one active ADOPTED commitment")
    elif status == "INTERROGATING" and rb >= 1 and cr >= rb and load_bearing_open > 0:
        errors.append("ROUND-BUDGET-MUST-HALT: Current Round equals Round Budget with open load-bearing forks; set Cluster Status: BUDGET-HALTED")

    _ = has_real_rej
    return errors


def main(argv: Any = None) -> int:
    parser = argparse.ArgumentParser(description="Verify a socratic-interlocutor dialectic ledger.")
    parser.add_argument("path", help="Path to the dialectic ledger Markdown file")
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

    errors = check_ledger(text)
    out_status = "PASS" if not errors else "FAIL"
    if args.format == "json":
        print(json.dumps({"status": out_status, "error_count": len(errors), "errors": errors}, indent=2))
    else:
        print(f"STATUS: {out_status} (errors={len(errors)})")
        for e in errors:
            print(f"  ERROR: {e}")
    return 0 if out_status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
