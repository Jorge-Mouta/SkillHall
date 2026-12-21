#!/usr/bin/env python3
"""Deterministic auditor for ML and fine-tuning datasets (JSONL/CSV splits).

Zero external dependencies (Python 3.10+ stdlib only). Offline, read-only.
Checks:
  - SPLIT_LEAKAGE (CRITICAL): exact normalized prompt/text SHA-256 overlap between train and val/eval/test
  - EMPTY_LABEL_OR_COMPLETION (CRITICAL): null/empty/whitespace target labels or assistant completions
  - MALFORMED_JSONL (CRITICAL): invalid JSON syntax, non-object entries, or broken chat message schema
  - EMPTY_SPLIT_FILE (CRITICAL): split file contains zero records
  - DUPLICATE_TRAINING_RECORDS (MODERATE): duplicate train prompts exceeding --max-dup-pct (default 2.0%)
  - CLASS_IMBALANCE (MODERATE): discrete label max/min ratio exceeding --max-imbalance (default 10.0)
  - MISSING_EVAL_SPLIT (MINOR): no val/eval/test split provided for leakage checking

Exit codes:
  0 = --dry-run OR critical_count == 0
  1 = critical_count > 0 (when --dry-run is not set)
  2 = invalid usage or missing input path
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

PROMPT_KEYS = ("instruction", "prompt", "input", "question", "query", "text", "content", "sentence", "document")
TARGET_KEYS = ("completion", "response", "output", "answer", "chosen", "label", "target", "class", "category", "sentiment", "intent")
DISCRETE_LABEL_KEYS = {"label", "target", "class", "category", "sentiment", "intent", "y"}
CSV_TEXT_KEYS = ("text", "prompt", "input", "question", "instruction", "query", "content", "sentence", "document")
NULL_SENTINELS = {"", "null", "none", "nan", "n/a"}
WHITESPACE_RE = re.compile(r"\s+")
SUPPORTED_EXTS = {".jsonl", ".json", ".csv"}


@dataclass
class Finding:
    severity: str
    code: str
    split: str
    location: str
    message: str
    evidence: str


@dataclass
class ParsedSplit:
    name: str
    path: Path
    total_rows: int
    valid_rows: int
    hashes: List[Tuple[str, int]]
    labels: List[str]
    has_explicit_label_key: bool
    findings: List[Finding]


def normalize_text(text: str) -> str:
    return WHITESPACE_RE.sub(" ", text.strip().lower())


def hash_text(text: str) -> str:
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


def is_empty_value(val: object) -> bool:
    if val is None:
        return True
    if isinstance(val, str):
        return val.strip().lower() in NULL_SENTINELS
    if isinstance(val, (list, dict)):
        return len(val) == 0
    return False


def parse_jsonl_split(split_name: str, path: Path) -> ParsedSplit:
    findings: List[Finding] = []
    hashes: List[Tuple[str, int]] = []
    labels: List[str] = []
    total_rows = 0
    valid_rows = 0
    has_discrete_key = False

    try:
        raw = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        findings.append(Finding("CRITICAL", "MALFORMED_JSONL", split_name, path.name, f"Unable to read file as UTF-8: {exc}", path.name))
        return ParsedSplit(split_name, path, 0, 0, [], [], False, findings)

    for line_no, raw_line in enumerate(raw.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        total_rows += 1
        loc = f"{path.name}:{line_no}"
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            findings.append(Finding("CRITICAL", "MALFORMED_JSONL", split_name, loc, f"Invalid JSON syntax: {exc.msg}", line[:120]))
            continue

        if not isinstance(obj, dict):
            findings.append(Finding("CRITICAL", "MALFORMED_JSONL", split_name, loc, f"Expected JSON object, got {type(obj).__name__}", line[:120]))
            continue

        if "messages" in obj:
            msgs = obj.get("messages")
            if not isinstance(msgs, list) or not msgs:
                findings.append(Finding("CRITICAL", "MALFORMED_JSONL", split_name, loc, "Field 'messages' must be a non-empty list", line[:120]))
                continue
            schema_bad = False
            prompt_parts: List[str] = []
            assistant_parts: List[str] = []
            for idx, msg in enumerate(msgs):
                if not isinstance(msg, dict) or not isinstance(msg.get("role"), str) or "content" not in msg:
                    findings.append(Finding("CRITICAL", "MALFORMED_JSONL", split_name, loc, f"messages[{idx}] missing string 'role' or 'content'", line[:120]))
                    schema_bad = True
                    break
                content = msg.get("content")
                role = msg["role"].strip().lower()
                if role == "assistant":
                    assistant_parts.append("" if content is None else str(content))
                else:
                    if content is not None:
                        prompt_parts.append(str(content))
            if schema_bad:
                continue
            if not assistant_parts or all(not p.strip() for p in assistant_parts):
                findings.append(Finding("CRITICAL", "EMPTY_LABEL_OR_COMPLETION", split_name, loc, "Missing or empty assistant message content", "role=assistant"))
                continue
            canonical_prompt = " ".join(p for p in prompt_parts if p.strip())
            if not canonical_prompt:
                canonical_prompt = " ".join(p for p in assistant_parts if p.strip())
            hashes.append((hash_text(canonical_prompt), line_no))
            valid_rows += 1
            continue

        # Instruction / prompt-completion / classification JSON object
        prompt_parts = [str(obj[k]) for k in PROMPT_KEYS if k in obj and obj[k] is not None and str(obj[k]).strip()]
        matched_target_key: Optional[str] = None
        for tk in TARGET_KEYS:
            if tk in obj:
                matched_target_key = tk
                break

        if matched_target_key is None:
            findings.append(Finding("CRITICAL", "EMPTY_LABEL_OR_COMPLETION", split_name, loc, "Missing recognized target label or completion field", ",".join(sorted(obj.keys()))[:120]))
            continue

        target_val = obj[matched_target_key]
        if is_empty_value(target_val):
            findings.append(Finding("CRITICAL", "EMPTY_LABEL_OR_COMPLETION", split_name, loc, f"Target field '{matched_target_key}' is empty or null", f"{matched_target_key}={target_val!r}"))
            continue

        if matched_target_key in DISCRETE_LABEL_KEYS:
            has_discrete_key = True
        labels.append(str(target_val).strip())

        canonical_prompt = " ".join(prompt_parts) if prompt_parts else str(target_val)
        hashes.append((hash_text(canonical_prompt), line_no))
        valid_rows += 1

    if total_rows == 0:
        findings.append(Finding("CRITICAL", "EMPTY_SPLIT_FILE", split_name, path.name, "Split file contains zero JSONL records", path.name))

    return ParsedSplit(split_name, path, total_rows, valid_rows, hashes, labels, has_discrete_key, findings)


def parse_csv_split(split_name: str, path: Path) -> ParsedSplit:
    findings: List[Finding] = []
    hashes: List[Tuple[str, int]] = []
    labels: List[str] = []
    total_rows = 0
    valid_rows = 0

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                findings.append(Finding("CRITICAL", "EMPTY_SPLIT_FILE", split_name, path.name, "CSV file is missing a header row", path.name))
                return ParsedSplit(split_name, path, 0, 0, [], [], False, findings)

            header_map = {col.strip().lower(): col for col in reader.fieldnames if col is not None}
            label_col: Optional[str] = None
            explicit_label = False
            for key in DISCRETE_LABEL_KEYS:
                if key in header_map:
                    label_col = header_map[key]
                    explicit_label = True
                    break
            if label_col is None:
                for key in TARGET_KEYS:
                    if key in header_map:
                        label_col = header_map[key]
                        break
            if label_col is None and len(reader.fieldnames) >= 2:
                label_col = reader.fieldnames[-1]

            text_cols = [header_map[k] for k in CSV_TEXT_KEYS if k in header_map and header_map[k] != label_col]
            if not text_cols:
                text_cols = [col for col in reader.fieldnames if col is not None and col != label_col]

            for row_idx, row in enumerate(reader, start=2):
                if not any((v or "").strip() for v in row.values() if isinstance(v, str)):
                    continue
                total_rows += 1
                loc = f"{path.name}:{row_idx}"

                if label_col is None:
                    findings.append(Finding("CRITICAL", "EMPTY_LABEL_OR_COMPLETION", split_name, loc, "No label column found in CSV", ",".join(reader.fieldnames)[:120]))
                    continue

                raw_label = row.get(label_col)
                if is_empty_value(raw_label):
                    findings.append(Finding("CRITICAL", "EMPTY_LABEL_OR_COMPLETION", split_name, loc, f"Empty or null label in column '{label_col}'", f"{label_col}={raw_label!r}"))
                    continue

                prompt_parts = [str(row.get(c, "")).strip() for c in text_cols if str(row.get(c, "")).strip()]
                canonical_prompt = " ".join(prompt_parts) if prompt_parts else str(raw_label).strip()
                hashes.append((hash_text(canonical_prompt), row_idx))
                labels.append(str(raw_label).strip())
                valid_rows += 1
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        findings.append(Finding("CRITICAL", "MALFORMED_JSONL", split_name, path.name, f"Unable to parse CSV file: {exc}", path.name))
        return ParsedSplit(split_name, path, 0, 0, [], [], False, findings)

    if total_rows == 0:
        findings.append(Finding("CRITICAL", "EMPTY_SPLIT_FILE", split_name, path.name, "CSV split contains zero data rows", path.name))

    return ParsedSplit(split_name, path, total_rows, valid_rows, hashes, labels, explicit_label, findings)


def parse_split_file(split_name: str, path: Path) -> ParsedSplit:
    if path.suffix.lower() == ".csv":
        return parse_csv_split(split_name, path)
    return parse_jsonl_split(split_name, path)


def discover_splits(target: Optional[Path], train: Optional[Path], eval_path: Optional[Path], test_path: Optional[Path]) -> Tuple[List[Tuple[str, Path]], Optional[str]]:
    discovered: List[Tuple[str, Path]] = []

    if train is not None:
        if not train.is_file():
            return [], f"Train file not found: {train}"
        discovered.append(("train", train))
        if eval_path is not None:
            if not eval_path.is_file():
                return [], f"Eval file not found: {eval_path}"
            discovered.append(("eval", eval_path))
        if test_path is not None:
            if not test_path.is_file():
                return [], f"Test file not found: {test_path}"
            discovered.append(("test", test_path))
        return discovered, None

    if target is None:
        return [], "Provide a dataset directory or --train <path>."
    if target.is_file():
        if target.suffix.lower() not in SUPPORTED_EXTS:
            return [], f"Unsupported dataset file extension: {target.suffix}"
        return [("train", target)], None
    if not target.is_dir():
        return [], f"Target path not found: {target}"

    for item in sorted(target.iterdir()):
        if not item.is_file() or item.suffix.lower() not in SUPPORTED_EXTS:
            continue
        stem = item.stem.lower()
        if stem == "train" or stem.startswith("train_") or stem.startswith("train-"):
            discovered.append(("train", item))
        elif stem in ("val", "valid", "validation", "eval", "dev") or stem.startswith(("val_", "val-", "eval_", "eval-", "dev_")):
            discovered.append(("eval", item))
        elif stem == "test" or stem.startswith("test_") or stem.startswith("test-"):
            discovered.append(("test", item))

    if not discovered:
        return [], f"No train/val/eval/test JSONL or CSV files found in {target}"
    return discovered, None


def check_class_imbalance(split: ParsedSplit, max_imbalance: float) -> Tuple[Optional[float], List[Finding]]:
    if not split.labels:
        return None, []
    counts = Counter(split.labels)
    unique_count = len(counts)
    if unique_count < 2:
        return 1.0, []
    is_discrete = split.has_explicit_label_key or (unique_count <= 100 and unique_count < 0.5 * len(split.labels))
    if not is_discrete:
        return None, []

    most_label, max_count = counts.most_common(1)[0]
    least_label, min_count = counts.most_common()[-1]
    ratio = round(max_count / min_count, 2)
    findings: List[Finding] = []
    if ratio > max_imbalance:
        findings.append(
            Finding(
                "MODERATE",
                "CLASS_IMBALANCE",
                split.name,
                split.path.name,
                f"Class imbalance ratio {ratio}:1 exceeds threshold {max_imbalance}:1",
                f"max={most_label}({max_count}), min={least_label}({min_count})",
            )
        )
    return ratio, findings


def run_audit(
    split_specs: List[Tuple[str, Path]],
    max_dup_pct: float,
    max_imbalance: float,
    target_label: str,
    dry_run: bool,
) -> Dict[str, object]:
    findings: List[Finding] = []
    parsed_splits: List[ParsedSplit] = []
    split_summary: Dict[str, Dict[str, object]] = {}

    for split_name, path in split_specs:
        parsed = parse_split_file(split_name, path)
        parsed_splits.append(parsed)
        findings.extend(parsed.findings)
        unique_hashes = len({h for h, _ in parsed.hashes})
        split_summary[split_name] = {
            "file": path.name,
            "total_rows": parsed.total_rows,
            "valid_rows": parsed.valid_rows,
            "unique_prompts": unique_hashes,
        }

    train_splits = [s for s in parsed_splits if s.name == "train"]
    heldout_splits = [s for s in parsed_splits if s.name != "train"]

    leakage_count = 0
    dup_pct = 0.0
    imbalance_ratio: Optional[float] = None

    if train_splits:
        train_hash_lines: Dict[str, List[int]] = {}
        total_train_valid = 0
        combined_labels: List[str] = []
        any_explicit_label = False

        for ts in train_splits:
            total_train_valid += ts.valid_rows
            combined_labels.extend(ts.labels)
            any_explicit_label = any_explicit_label or ts.has_explicit_label_key
            for h, ln in ts.hashes:
                train_hash_lines.setdefault(h, []).append(ln)

        unique_train = len(train_hash_lines)
        dup_count = max(0, total_train_valid - unique_train)
        dup_pct = round((dup_count / total_train_valid) * 100.0, 2) if total_train_valid > 0 else 0.0
        if total_train_valid > 0 and dup_pct > max_dup_pct:
            findings.append(
                Finding(
                    "MODERATE",
                    "DUPLICATE_TRAINING_RECORDS",
                    "train",
                    train_splits[0].path.name,
                    f"Duplicate training records {dup_pct}% ({dup_count}/{total_train_valid}) exceed threshold {max_dup_pct}%",
                    f"duplicates={dup_count}, unique={unique_train}",
                )
            )

        pseudo_train = ParsedSplit(
            "train",
            train_splits[0].path,
            sum(s.total_rows for s in train_splits),
            total_train_valid,
            [],
            combined_labels,
            any_explicit_label,
            [],
        )
        imbalance_ratio, imb_findings = check_class_imbalance(pseudo_train, max_imbalance)
        findings.extend(imb_findings)

        if not heldout_splits:
            findings.append(
                Finding(
                    "MINOR",
                    "MISSING_EVAL_SPLIT",
                    "eval",
                    target_label,
                    "Only train split provided; cannot verify train-vs-eval/test leakage",
                    "no val/eval/test split found",
                )
            )
        else:
            train_hash_set = set(train_hash_lines.keys())
            for hs in heldout_splits:
                overlap_hashes: Dict[str, List[int]] = {}
                for h, ln in hs.hashes:
                    if h in train_hash_set:
                        overlap_hashes.setdefault(h, []).append(ln)
                if overlap_hashes:
                    leakage_count += len(overlap_hashes)
                    sample_items = list(overlap_hashes.items())[:3]
                    sample_ev = ", ".join(f"{h[:10]}@{hs.path.name}:{lines[0]}" for h, lines in sample_items)
                    findings.append(
                        Finding(
                            "CRITICAL",
                            "SPLIT_LEAKAGE",
                            f"train<->{hs.name}",
                            hs.path.name,
                            f"{len(overlap_hashes)} exact normalized sample(s) overlap between train and {hs.name}",
                            sample_ev,
                        )
                    )

    critical_count = sum(1 for f in findings if f.severity == "CRITICAL")
    moderate_count = sum(1 for f in findings if f.severity == "MODERATE")
    minor_count = sum(1 for f in findings if f.severity == "MINOR")

    if critical_count > 0:
        verdict = "BLOCKED"
    elif moderate_count > 0:
        verdict = "NEEDS-REMEDIATION"
    else:
        verdict = "CLEAN"

    return {
        "target": target_label,
        "verdict": verdict,
        "dry_run": dry_run,
        "thresholds": {
            "max_dup_pct": max_dup_pct,
            "max_imbalance": max_imbalance,
        },
        "splits": split_summary,
        "summary": {
            "critical": critical_count,
            "moderate": moderate_count,
            "minor": minor_count,
            "leakage_count": leakage_count,
            "duplicate_pct": dup_pct,
            "imbalance_ratio": imbalance_ratio,
        },
        "findings": [asdict(f) for f in findings],
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Audit ML/fine-tuning JSONL and CSV splits for leakage, duplicates, imbalance, and malformed records.")
    parser.add_argument("target", nargs="?", help="Dataset directory containing train/val/test files (or single file)")
    parser.add_argument("--train", help="Explicit path to training split (JSONL or CSV)")
    parser.add_argument("--eval", dest="eval_file", help="Explicit path to validation/eval split (JSONL or CSV)")
    parser.add_argument("--test", help="Explicit path to test split (JSONL or CSV)")
    parser.add_argument("--max-dup-pct", type=float, default=2.0, help="Maximum allowed duplicate training record percentage (default: 2.0)")
    parser.add_argument("--max-imbalance", type=float, default=10.0, help="Maximum allowed majority/minority class ratio (default: 10.0)")
    parser.add_argument("--dry-run", action="store_true", help="Read-only audit mode; always exits 0 on valid input")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    args = parser.parse_args(argv)

    target_path = Path(args.target) if args.target else None
    train_path = Path(args.train) if args.train else None
    eval_path = Path(args.eval_file) if args.eval_file else None
    test_path = Path(args.test) if args.test else None

    if args.max_dup_pct < 0:
        print("ERROR: --max-dup-pct must be >= 0", file=sys.stderr)
        return 2
    if args.max_imbalance < 1.0:
        print("ERROR: --max-imbalance must be >= 1.0", file=sys.stderr)
        return 2

    split_specs, err = discover_splits(target_path, train_path, eval_path, test_path)
    if err:
        if args.format == "json":
            print(json.dumps({"error": err}, indent=2))
        else:
            print(f"ERROR: {err}", file=sys.stderr)
        return 2

    label = str(target_path or train_path)
    result = run_audit(split_specs, args.max_dup_pct, args.max_imbalance, label, args.dry_run)

    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        summary = result["summary"]
        assert isinstance(summary, dict)
        print(
            f"VERDICT: {result['verdict']} "
            f"(critical={summary['critical']}, moderate={summary['moderate']}, minor={summary['minor']}, "
            f"leakage={summary['leakage_count']}, dup_pct={summary['duplicate_pct']}%, "
            f"imbalance_ratio={summary['imbalance_ratio']})"
        )
        for item in result["findings"]:  # type: ignore[union-attr]
            print(
                f"  [{item['severity']}] {item['code']} ({item['split']}) "
                f"{item['location']}: {item['message']} [{item['evidence']}]"
            )

    if args.dry_run:
        return 0
    return 1 if result["summary"]["critical"] > 0 else 0  # type: ignore[index]


if __name__ == "__main__":
    sys.exit(main())
