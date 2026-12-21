#!/usr/bin/env python3
"""Deterministic, offline, read-only evaluation harness auditor.

Python 3.10+ stdlib only. Zero network, zero subprocess, zero dynamic execution.

Parses JSON/JSONL evaluation suite files (or directories containing them) and checks:
  - Duplicate task IDs (CRITICAL)
  - Missing prompt/input (CRITICAL)
  - Empty assertions and expected fields (CRITICAL)
  - Train/validation or holdout normalized prompt overlap (CRITICAL)
  - Tautological assertions (empty value, wildcard regex like .*, min_words <= 0) (CRITICAL)
  - Invalid assertion regex syntax (CRITICAL)
  - Oracle output mismatches against deterministic assertions (CRITICAL)
  - Missing holdout or regression category coverage in task suites (MODERATE)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing path, or unreadable/invalid JSON
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

SKIP_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

SUITE_EXTENSIONS: Set[str] = {".json", ".jsonl"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
TAUTOLOGICAL_REGEXES: Set[str] = {
    "",
    ".*",
    "^.*$",
    "^.*",
    ".*$",
    "(?:.*)",
    "(.*)",
    "[\\s\\S]*",
    "^[\\s\\S]*$",
    "[\\s\\S]*$",
    "^[\\s\\S]*",
    "(.|\\n)*",
    "^(.|\\n)*$",
    "(?:.|\\n)*",
}
SPLIT_GROUPS: Tuple[str, ...] = ("positives", "near_miss_negatives", "sibling_distractors", "tasks", "prompts")


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Offline deterministic evaluation harness auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "suite_path",
        help="Path to an evaluation JSON/JSONL file or directory containing suite files.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without failing on CRITICAL defects (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    return parser.parse_args(argv)


def _normalize_prompt(text: str) -> str:
    return " ".join(text.strip().lower().split())


def _extract_prompt(task: Dict[str, Any]) -> Optional[str]:
    for key in ("prompt", "input", "query"):
        val = task.get(key)
        if isinstance(val, str) and val.strip():
            return val
    return None


def _extract_expected_present(task: Dict[str, Any]) -> bool:
    for key in ("expected", "expected_output", "expected_label", "target"):
        if key not in task:
            continue
        val = task.get(key)
        if isinstance(val, str) and val.strip():
            return True
        if isinstance(val, (list, dict)) and len(val) > 0:
            return True
        if isinstance(val, (int, float, bool)):
            return True
    return False


def _infer_split(task: Dict[str, Any]) -> Optional[str]:
    split_val = task.get("split")
    if isinstance(split_val, str) and split_val.strip():
        low = split_val.strip().lower()
        if low in ("val", "valid", "validation"):
            return "validation"
        if low in ("train", "training"):
            return "train"
        if low in ("holdout", "test"):
            return "holdout"
        return low
    kind_val = str(task.get("kind") or task.get("category") or "").strip().lower()
    if kind_val == "holdout":
        return "holdout"
    if kind_val in ("capability", "regression", "train"):
        return "train"
    return None


def _infer_category(task: Dict[str, Any]) -> str:
    for key in ("kind", "category", "split"):
        val = task.get(key)
        if isinstance(val, str) and val.strip():
            low = val.strip().lower()
            if low in ("cap", "capability"):
                return "capability"
            if low in ("reg", "regression"):
                return "regression"
            if low in ("holdout", "test"):
                return "holdout"
    tid = str(task.get("id", "")).lower()
    if tid.startswith("holdout-"):
        return "holdout"
    if tid.startswith("reg-"):
        return "regression"
    if tid.startswith("cap-"):
        return "capability"
    return ""


def _check_tautological_assertion(assertion: Dict[str, Any]) -> Optional[str]:
    kind = str(assertion.get("type", "")).strip()
    val = assertion.get("value")
    if kind in ("contains", "contains_ci"):
        if val is None or (isinstance(val, str) and not val.strip()):
            return f"Assertion type '{kind}' has an empty value and matches every output."
    elif kind in ("not_contains", "not_contains_ci"):
        if val is None or (isinstance(val, str) and not val.strip()):
            return f"Assertion type '{kind}' has an empty value and is degenerate."
    elif kind == "regex":
        if val is None or not isinstance(val, str):
            return "Assertion type 'regex' requires a non-empty string pattern."
        stripped = val.strip()
        if stripped in TAUTOLOGICAL_REGEXES:
            return f"Regex pattern {val!r} is tautological and matches empty/all outputs."
        try:
            re.compile(val, re.MULTILINE)
        except re.error as exc:
            return f"Invalid regex pattern {val!r}: {exc}"
    elif kind == "not_regex":
        if val is None or not isinstance(val, str) or not val.strip():
            return "Assertion type 'not_regex' requires a non-empty string pattern."
        try:
            re.compile(val, re.MULTILINE)
        except re.error as exc:
            return f"Invalid regex pattern {val!r}: {exc}"
    elif kind == "min_words":
        try:
            if int(val) <= 0:
                return f"Assertion 'min_words' with value={val!r} is tautological."
        except (TypeError, ValueError):
            return f"Assertion 'min_words' requires a positive integer, got {val!r}."
    elif kind == "max_words":
        try:
            if int(val) < 0:
                return f"Assertion 'max_words' requires a non-negative integer, got {val!r}."
        except (TypeError, ValueError):
            return f"Assertion 'max_words' requires a non-negative integer, got {val!r}."
    return None


def _evaluate_assertion(text: str, assertion: Dict[str, Any]) -> Tuple[Optional[bool], str]:
    kind = str(assertion.get("type", "")).strip()
    val = assertion.get("value")
    if kind == "contains":
        return str(val) in text, f"expected substring {val!r}"
    if kind == "contains_ci":
        return str(val).lower() in text.lower(), f"expected case-insensitive substring {val!r}"
    if kind == "not_contains":
        return str(val) not in text, f"forbidden substring {val!r} found"
    if kind == "not_contains_ci":
        return str(val).lower() not in text.lower(), f"forbidden case-insensitive substring {val!r} found"
    if kind == "regex":
        try:
            return re.search(str(val), text, re.MULTILINE) is not None, f"regex {val!r} did not match"
        except re.error as exc:
            return False, f"invalid regex {val!r}: {exc}"
    if kind == "not_regex":
        try:
            return re.search(str(val), text, re.MULTILINE) is None, f"forbidden regex {val!r} matched"
        except re.error as exc:
            return False, f"invalid regex {val!r}: {exc}"
    if kind == "max_words":
        try:
            limit = int(val)
        except (TypeError, ValueError):
            return False, f"invalid max_words limit {val!r}"
        actual = len(text.split())
        return actual <= limit, f"word count {actual} exceeds max_words={limit}"
    if kind == "min_words":
        try:
            limit = int(val)
        except (TypeError, ValueError):
            return False, f"invalid min_words limit {val!r}"
        actual = len(text.split())
        return actual >= limit, f"word count {actual} below min_words={limit}"
    if kind == "valid_json":
        try:
            json.loads(text)
            return True, "valid JSON"
        except json.JSONDecodeError as exc:
            return False, f"invalid JSON: {exc}"
    return None, f"unsupported assertion type {kind!r}"


def _collect_split_prompts(split_obj: Any, split_name: str, split_map: Dict[str, Dict[str, str]]) -> None:
    if isinstance(split_obj, list):
        for idx, item in enumerate(split_obj):
            if isinstance(item, str) and item.strip():
                norm = _normalize_prompt(item)
                split_map[split_name].setdefault(norm, f"{split_name}[{idx}]")
            elif isinstance(item, dict):
                prompt = _extract_prompt(item)
                if prompt:
                    norm = _normalize_prompt(prompt)
                    ref = str(item.get("id") or f"{split_name}[{idx}]")
                    split_map[split_name].setdefault(norm, ref)
    elif isinstance(split_obj, dict):
        for group_key in SPLIT_GROUPS:
            group_val = split_obj.get(group_key)
            if isinstance(group_val, list):
                for idx, item in enumerate(group_val):
                    if isinstance(item, str) and item.strip():
                        norm = _normalize_prompt(item)
                        split_map[split_name].setdefault(norm, f"{split_name}.{group_key}[{idx}]")
                    elif isinstance(item, dict):
                        prompt = _extract_prompt(item)
                        if prompt:
                            norm = _normalize_prompt(prompt)
                            ref = str(item.get("id") or f"{split_name}.{group_key}[{idx}]")
                            split_map[split_name].setdefault(norm, ref)


def _check_split_overlaps(
    split_prompts: Dict[str, Dict[str, str]],
    rel_path: str,
    findings: List[Finding],
) -> None:
    pairs = (("train", "validation"), ("train", "holdout"), ("validation", "holdout"))
    for left, right in pairs:
        left_map = split_prompts.get(left, {})
        right_map = split_prompts.get(right, {})
        overlap = sorted(set(left_map.keys()).intersection(right_map.keys()))
        for norm_prompt in overlap:
            preview = norm_prompt[:60]
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="SPLIT_PROMPT_OVERLAP",
                    path=rel_path,
                    message=(
                        f"Prompt overlap between '{left}' ({left_map[norm_prompt]}) and "
                        f"'{right}' ({right_map[norm_prompt]}): {preview!r}"
                    ),
                    suggestion=f"Deduplicate or replace overlapping prompts so '{left}' and '{right}' stay disjoint.",
                )
            )


def _audit_task_list(
    tasks: List[Dict[str, Any]],
    rel_path: str,
    seen_ids: Dict[str, str],
    split_prompts: Dict[str, Dict[str, str]],
    findings: List[Finding],
) -> Tuple[int, Set[str]]:
    categories_seen: Set[str] = set()
    task_count = 0

    for idx, task in enumerate(tasks):
        if not isinstance(task, dict):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="INVALID_TASK_RECORD",
                    path=f"{rel_path}:task[{idx}]",
                    message="Task entry must be a JSON object.",
                    suggestion="Convert every task entry into a dict with id, prompt, and assertions.",
                )
            )
            continue

        task_count += 1
        raw_id = task.get("id")
        tid = str(raw_id).strip() if raw_id is not None and str(raw_id).strip() else f"task[{idx}]"
        task_ref = f"{rel_path}:{tid}"

        if raw_id is not None and str(raw_id).strip():
            prior = seen_ids.get(tid)
            if prior is not None:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="DUPLICATE_TASK_ID",
                        path=task_ref,
                        message=f"Duplicate task ID {tid!r} (first seen at {prior}).",
                        suggestion="Assign a globally unique identifier to every evaluation task.",
                    )
                )
            else:
                seen_ids[tid] = task_ref

        prompt = _extract_prompt(task)
        if prompt is None:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_PROMPT",
                    path=task_ref,
                    message=f"Task {tid!r} is missing a non-empty 'prompt' or 'input' field.",
                    suggestion="Add a concrete, non-empty prompt or input payload.",
                )
            )
        else:
            split_name = _infer_split(task)
            if split_name in ("train", "validation", "holdout"):
                norm = _normalize_prompt(prompt)
                split_prompts[split_name].setdefault(norm, task_ref)

        assertions = task.get("assertions")
        has_assertions = isinstance(assertions, list) and len(assertions) > 0
        has_expected = _extract_expected_present(task)
        if not has_assertions and not has_expected:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="EMPTY_ASSERTIONS",
                    path=task_ref,
                    message=f"Task {tid!r} defines neither non-empty 'assertions' nor 'expected'.",
                    suggestion="Add deterministic assertions or an explicit expected output specification.",
                )
            )

        oracle = task.get("oracle_output")
        has_oracle = isinstance(oracle, str) and bool(oracle.strip())

        if isinstance(assertions, list):
            for a_idx, assertion in enumerate(assertions):
                if not isinstance(assertion, dict):
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="INVALID_ASSERTION",
                            path=f"{task_ref}:assertion[{a_idx}]",
                            message="Assertion entry must be a JSON object with 'type' and 'value'.",
                            suggestion="Use a deterministic assertion object.",
                        )
                    )
                    continue
                aid = str(assertion.get("id") or f"{assertion.get('type', 'unknown')}[{a_idx}]")
                taut_msg = _check_tautological_assertion(assertion)
                if taut_msg is not None:
                    code = "INVALID_ASSERTION_REGEX" if "Invalid regex" in taut_msg else "TAUTOLOGICAL_ASSERTION"
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code=code,
                            path=f"{task_ref}:{aid}",
                            message=taut_msg,
                            suggestion="Replace with a falsifiable, non-empty assertion targeting task requirements.",
                        )
                    )
                    continue

                if has_oracle:
                    passed, reason = _evaluate_assertion(oracle, assertion)
                    if passed is False:
                        findings.append(
                            Finding(
                                severity="CRITICAL",
                                code="ORACLE_ASSERTION_MISMATCH",
                                path=f"{task_ref}:{aid}",
                                message=f"oracle_output failed assertion {aid!r}: {reason}.",
                                suggestion="Fix the assertion or update oracle_output so ground truth passes deterministically.",
                            )
                        )

        cat = _infer_category(task)
        if cat:
            categories_seen.add(cat)

    return task_count, categories_seen


def _collect_suite_files(suite_path: Path) -> List[Path]:
    if suite_path.is_file():
        return [suite_path]
    files: List[Path] = []
    for item in sorted(suite_path.rglob("*")):
        if not item.is_file():
            continue
        if any(part in SKIP_DIRS for part in item.parts):
            continue
        if item.suffix.lower() in SUITE_EXTENSIONS:
            files.append(item)
    return files


def audit_suite_path(suite_path: Path, dry_run: bool) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    root = suite_path.parent if suite_path.is_file() else suite_path
    files = _collect_suite_files(suite_path)
    if not files:
        return None, f"no JSON/JSONL suite files found under: {suite_path}"

    findings: List[Finding] = []
    seen_ids: Dict[str, str] = {}
    global_splits: Dict[str, Dict[str, str]] = defaultdict(dict)
    total_tasks = 0
    categories_all: Set[str] = set()
    saw_task_suite = False

    for fpath in files:
        rel_path = fpath.relative_to(root).as_posix()
        ext = fpath.suffix.lower()
        try:
            raw = fpath.read_text(encoding="utf-8-sig")
        except OSError as exc:
            return None, f"failed to read {rel_path}: {exc}"

        if ext == ".jsonl":
            tasks: List[Dict[str, Any]] = []
            for lineno, line in enumerate(raw.splitlines(), start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    entry = json.loads(stripped)
                except json.JSONDecodeError as exc:
                    return None, f"invalid JSONL in {rel_path}:{lineno}: {exc}"
                tasks.append(entry)
            saw_task_suite = True
            cnt, cats = _audit_task_list(tasks, rel_path, seen_ids, global_splits, findings)
            total_tasks += cnt
            categories_all.update(cats)
        else:
            try:
                data = json.loads(raw)
            except json.JSONDecodeError as exc:
                return None, f"invalid JSON in {rel_path}: {exc}"

            if isinstance(data, list):
                saw_task_suite = True
                cnt, cats = _audit_task_list(data, rel_path, seen_ids, global_splits, findings)
                total_tasks += cnt
                categories_all.update(cats)
            elif isinstance(data, dict):
                local_splits: Dict[str, Dict[str, str]] = defaultdict(dict)
                for split_key in ("train", "validation", "holdout"):
                    if split_key in data:
                        _collect_split_prompts(data[split_key], split_key, local_splits)
                        _collect_split_prompts(data[split_key], split_key, global_splits)
                if local_splits:
                    _check_split_overlaps(local_splits, rel_path, findings)

                tasks_val = data.get("tasks")
                if isinstance(tasks_val, list):
                    saw_task_suite = True
                    cnt, cats = _audit_task_list(tasks_val, rel_path, seen_ids, global_splits, findings)
                    total_tasks += cnt
                    categories_all.update(cats)
            else:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="INVALID_SUITE_ROOT",
                        path=rel_path,
                        message="Evaluation suite JSON root must be an object or array of tasks.",
                        suggestion="Wrap tasks inside {\"tasks\": [...]} or a top-level array.",
                    )
                )

    if len(files) > 1:
        _check_split_overlaps(global_splits, "<cross-file>", findings)
    elif saw_task_suite:
        _check_split_overlaps(global_splits, files[0].relative_to(root).as_posix(), findings)

    if saw_task_suite and total_tasks > 0:
        if "holdout" not in categories_all:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_HOLDOUT_COVERAGE",
                    path=suite_path.name,
                    message="Evaluation suite contains no 'holdout' tasks for unseen generalization checks.",
                    suggestion="Add holdout tasks (prefix 'holdout-') frozen from prompt tuning.",
                )
            )
        if "regression" not in categories_all:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_REGRESSION_COVERAGE",
                    path=suite_path.name,
                    message="Evaluation suite contains no 'regression' tasks for known failure guardrails.",
                    suggestion="Add regression tasks (prefix 'reg-') covering boundary and failure cases.",
                )
            )

    # Deduplicate identical findings generated from both per-file and global split checks.
    deduped: List[Finding] = []
    seen_finding_keys: Set[Tuple[str, str, str]] = set()
    for item in findings:
        key = (item.code, item.message, item.severity)
        if key in seen_finding_keys:
            continue
        seen_finding_keys.add(key)
        deduped.append(item)

    deduped.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 99), f.code, f.path))
    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in deduped:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif deduped:
        status = "findings"
    else:
        status = "clean"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1
    report: Dict[str, Any] = {
        "status": status,
        "dry_run": dry_run,
        "target": suite_path.as_posix(),
        "summary": {
            "files_scanned": len(files),
            "tasks_scanned": total_tasks,
            "categories_present": sorted(categories_all),
            "total_findings": len(deduped),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in deduped],
        "exit_code": exit_code,
    }
    return report, None


def format_text_report(report: Dict[str, Any]) -> str:
    summary = report["summary"]
    cats = ", ".join(summary["categories_present"]) if summary["categories_present"] else "none"
    lines = [
        f"Eval Harness Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | Tasks: {summary['tasks_scanned']} | Categories: [{cats}]"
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
            lines.append(f"{item['severity']} | {item['code']} | {item['path']} | {item['message']}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    suite_path = Path(args.suite_path).resolve()
    if not suite_path.exists():
        sys.stderr.write(f"error: suite path does not exist: {args.suite_path}\n")
        return 2

    report, err = audit_suite_path(suite_path=suite_path, dry_run=args.dry_run)
    if err is not None or report is None:
        sys.stderr.write(f"error: {err}\n")
        return 2

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
