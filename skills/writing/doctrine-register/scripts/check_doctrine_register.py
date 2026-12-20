#!/usr/bin/env python3
"""Offline doctrine-register validator and corpus-first open-question checker.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set

ENTRY_RE = re.compile(r"^###\s+(DR-\d{3,})\s*\|\s*(.+?)\s*$")
FIELD_RE = re.compile(r"^-\s+\*\*(Status|Date|Source|Ruling|Supersedes):\*\*\s*(.+?)\s*$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VALID_STATUSES = {"ACTIVE", "SUPERSEDED", "REVOKED"}
STOPWORDS = {"the", "and", "for", "with", "that", "this", "from", "into", "what", "when", "does", "should", "about", "how", "are", "not"}


def tokenize(text: str) -> Set[str]:
    return {w for w in re.findall(r"[a-z0-9]{3,}", text.lower()) if w not in STOPWORDS}


def parse_register(path: Path) -> List[Dict[str, str]]:
    entries: List[Dict[str, str]] = []
    current: Optional[Dict[str, str]] = None
    for idx, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
        m = ENTRY_RE.match(line)
        if m:
            if current:
                entries.append(current)
            current = {"id": m.group(1), "title": m.group(2), "line": str(idx)}
            continue
        if current:
            fm = FIELD_RE.match(line)
            if fm:
                current[fm.group(1).lower()] = fm.group(2).strip()
    if current:
        entries.append(current)
    return entries


def validate_register(reg_path: Path, corpus_root: Optional[Path] = None) -> Dict[str, object]:
    entries = parse_register(reg_path)
    findings: List[Dict[str, str]] = []
    seen_ids: Set[str] = set()
    active_entries: List[Dict[str, str]] = []

    for e in entries:
        eid = e["id"]
        loc = f"{reg_path.name}:{e['line']}"
        if eid in seen_ids:
            findings.append({"severity": "BLOCKER-DUPLICATE-RULING", "location": loc, "detail": f"Duplicate ruling ID {eid}"})
        seen_ids.add(eid)

        status_raw = e.get("status", "")
        status_head = status_raw.split()[0].upper() if status_raw else ""
        if status_head not in VALID_STATUSES:
            findings.append({"severity": "BLOCKER-SCHEMA", "location": loc, "detail": f"Invalid or missing Status on {eid}: {status_raw!r}"})

        date_val = e.get("date", "")
        if not ISO_DATE_RE.match(date_val):
            findings.append({"severity": "BLOCKER-PROVENANCE", "location": loc, "detail": f"Missing or non-ISO Date on {eid}: {date_val!r}"})

        src_val = e.get("source", "")
        if not src_val:
            findings.append({"severity": "BLOCKER-PROVENANCE", "location": loc, "detail": f"Missing Source on {eid}"})
        elif corpus_root is not None:
            src_file = src_val.split(":", 1)[0].split("#", 1)[0].strip()
            if not (corpus_root / src_file).exists():
                findings.append({"severity": "BLOCKER-PROVENANCE", "location": loc, "detail": f"Source file not found in corpus: {src_file}"})

        if not e.get("ruling"):
            findings.append({"severity": "BLOCKER-SCHEMA", "location": loc, "detail": f"Missing Ruling text on {eid}"})

        if status_head == "ACTIVE":
            active_entries.append(e)

    # Check semantic topic duplication among ACTIVE rulings
    for i in range(len(active_entries)):
        t_i = tokenize(active_entries[i]["title"])
        for j in range(i + 1, len(active_entries)):
            t_j = tokenize(active_entries[j]["title"])
            if not t_i or not t_j:
                continue
            jaccard = len(t_i & t_j) / len(t_i | t_j)
            if jaccard >= 0.70:
                findings.append({
                    "severity": "BLOCKER-DUPLICATE-RULING",
                    "location": f"{reg_path.name}:{active_entries[j]['line']}",
                    "detail": f"Active ruling {active_entries[j]['id']} duplicates topic of {active_entries[i]['id']} (overlap={jaccard:.2f})",
                })

    return {
        "status": "PASS" if not findings else "FAIL",
        "entry_count": len(entries),
        "active_count": len(active_entries),
        "findings": findings,
    }


def check_question_against_corpus(query: str, reg_path: Path, corpus_root: Optional[Path]) -> Dict[str, object]:
    q_tokens = tokenize(query)
    hits: List[Dict[str, object]] = []
    files_to_search: List[Path] = [reg_path]
    if corpus_root and corpus_root.is_dir():
        for fp in sorted(corpus_root.rglob("*.md")):
            if fp.resolve() != reg_path.resolve() and not any(p in {".git", "__pycache__"} for p in fp.parts):
                files_to_search.append(fp)

    threshold = max(2, min(len(q_tokens), 3)) if q_tokens else 1
    for fp in files_to_search:
        rel = fp.relative_to(corpus_root).as_posix() if corpus_root and fp.is_relative_to(corpus_root) else fp.name
        for idx, line in enumerate(fp.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
            overlap = q_tokens & tokenize(line)
            if len(overlap) >= threshold:
                hits.append({
                    "location": f"{rel}:{idx}",
                    "matched_terms": sorted(overlap),
                    "snippet": line.strip()[:140],
                })
                if len(hits) >= 10:
                    break
        if len(hits) >= 10:
            break

    return {
        "query": query,
        "query_tokens": sorted(q_tokens),
        "files_checked": len(files_to_search),
        "status": "ALREADY_ANSWERED" if hits else "UNANSWERED_VERIFIED",
        "hit_count": len(hits),
        "hits": hits,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Validate doctrine register and run corpus-first open-question checks.")
    parser.add_argument("register", help="Path to DOCTRINE_REGISTER.md")
    parser.add_argument("--corpus-root", help="Corpus root directory for source-path verification and question search")
    parser.add_argument("--check-question", help="Candidate open question to check against register + corpus before asking")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only check (default)")
    args = parser.parse_args(argv)

    reg_path = Path(args.register)
    if not reg_path.is_file():
        print(f"ERROR: Register file not found: {reg_path}", file=sys.stderr)
        return 2
    corpus_root = Path(args.corpus_root) if args.corpus_root else None
    if corpus_root and not corpus_root.is_dir():
        print(f"ERROR: Corpus root not found: {corpus_root}", file=sys.stderr)
        return 2

    reg_report = validate_register(reg_path, corpus_root)
    output: Dict[str, object] = {"register_validation": reg_report}
    exit_code = 0 if reg_report["status"] == "PASS" else 1

    if args.check_question:
        q_report = check_question_against_corpus(args.check_question, reg_path, corpus_root)
        output["question_check"] = q_report
        if q_report["status"] == "ALREADY_ANSWERED":
            exit_code = 1

    if args.format == "json":
        print(json.dumps(output, indent=2))
    else:
        print(f"REGISTER: {reg_report['status']} | entries={reg_report['entry_count']} | active={reg_report['active_count']}")
        for f in reg_report["findings"]:
            print(f"  [{f['severity']}] {f['location']}: {f['detail']}")
        if "question_check" in output:
            qc = output["question_check"]
            print(f"QUESTION_CHECK: {qc['status']} | files_checked={qc['files_checked']} | hits={qc['hit_count']}")
            for h in qc["hits"]:
                print(f"  [HIT] {h['location']}: {h['snippet']}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
