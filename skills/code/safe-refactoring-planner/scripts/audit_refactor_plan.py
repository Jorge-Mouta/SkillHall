#!/usr/bin/env python3
"""Deterministic, offline, read-only safe refactoring plan and diff auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Supports:
  1. JSON refactoring plan (schema in references/safe-refactoring-rules.md)
  2. Markdown refactoring plan (checks baseline tests, mixed scope, callers, rollback, step size)
  3. Unified diff (.diff / .patch) (checks step size, test presence, API removals, mixed scope)
  4. Directory containing refactoring plan or diff files (*refactor*.json, *refactor*.md, *.diff, *.patch)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing path, invalid JSON, or directory with no plan/diff artifacts
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Set, Tuple

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

SEVERITY_RANK: Dict[str, int] = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
MAX_HUNK_LINES = 80

MIXED_SCOPE_RE = re.compile(
    r"(?i)\b(new features?|add(?:ing)? (?:a |an )?(?:new )?(?:endpoint|route|cli flag|feature|behavior)|"
    r"change(?:s|d|ing)? behavior|also fix(?:es|ing)? (?:a |the )?(?:[a-z0-9_-]+\s+)?bug|while we(?:'re| are) here|"
    r"feature\s*\+\s*refactor|bundle(?:d|s)? feature|behavioral change)\b"
)
DEFERRED_CONTEXT_RE = re.compile(
    r"(?i)\b(defer(?:red)?|out of scope|separate (?:pr|commit|task|follow-up)|do not|no behavior|not included|split out|excluded)\b"
)
CHAR_TEST_RE = re.compile(
    r"(?i)\b(characterization tests?|golden masters?|baseline tests?|snapshot tests?|existing test suite passes|lock current behavior)\b"
)
MISSING_CHAR_RE = re.compile(
    r"(?i)\b(no characterization|skip(?:ping)? (?:baseline |characterization )?tests?|without (?:baseline |characterization )?tests?|tests? (?:are |is )?(?:missing|failing|unverified|todo|later))\b"
)
PASSING_BASELINE_RE = re.compile(
    r"(?i)\b(baseline(?: tests?)?\s+(?:pass|passed|passing|green|verified)|tests?\s+(?:pass|passed|passing)\s+before|characterization.*(?:pass|passed|passing|green|verified))\b"
)
CALLER_MAP_RE = re.compile(
    r"(?i)\b(inbound callers?|call[- ]?sites?|callers? mapped|reference checks?|dependency map|search_corpus|consumers? (?:mapped|checked|audited|identified)|blast radius|re-?exports?)\b"
)
UNMAPPED_CALLER_RE = re.compile(
    r"(?i)\b(unmapped callers?|unknown callers?|skip(?:ping)? callers?|didn'?t check callers?|callers? not mapped|external consumers? unknown)\b"
)
PUBLIC_API_CHANGE_RE = re.compile(
    r"(?i)\b(rename public|remove public|break(?:ing)? api|change(?:d)? signature|drop(?:ped)? export|public api change|public contract)\b"
)
ROLLBACK_RE = re.compile(
    r"(?i)\b(rollbacks?|checkpoints?|git revert|revert commits?|reversible|one commit per step|atomic commits?|branch checkpoints?|feature[- ]?independent)\b"
)
NO_ROLLBACK_RE = re.compile(
    r"(?i)\b(no rollback|no checkpoint|cannot revert|without rollback|skip rollback)\b"
)
BIG_BANG_RE = re.compile(
    r"(?i)\b(single[- ]step rewrite|rewrite (?:the )?(?:entire|whole)|big[- ]bang rewrite|one giant (?:pr|commit|step)|all in one (?:pr|commit|step))\b"
)
STEP_SIZE_RE = re.compile(r"(?i)(\d+)\s*(?:lines?|loc)\b")
STEP_FILES_RE = re.compile(r"(?i)(\d+)\s*files?\b")

PUBLIC_DEF_PY_RE = re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+([A-Za-z][A-Za-z0-9_]*)\b")
PUBLIC_DEF_JS_RE = re.compile(
    r"^\s*export\s+(?:default\s+)?(?:async\s+)?(?:function|class|const|let|type|interface)\s+([A-Za-z_][A-Za-z0-9_]*)\b"
)
DIFF_FEATURE_RE = re.compile(
    r"(?i)(?:@(?:app|router)\.(?:get|post|put|delete|patch)\(|add_argument\(\s*['\"]--|TODO:\s*feature|new endpoint)"
)


@dataclass
class Finding:
    severity: str
    code: str
    location: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only safe refactoring plan and diff auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Target JSON plan, Markdown plan, unified diff, or directory with refactor artifacts.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without failing on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    parser.add_argument(
        "--max-step-lines",
        type=int,
        default=200,
        help="Maximum changed lines permitted in a single atomic refactor step (default: 200).",
    )
    parser.add_argument(
        "--max-step-files",
        type=int,
        default=5,
        help="Maximum modified files permitted in a single atomic refactor step (default: 5).",
    )
    return parser.parse_args(argv)


def is_test_path(path_str: str) -> bool:
    name = Path(path_str).name.lower()
    parts = {p.lower() for p in Path(path_str).parts[:-1]}
    if name.startswith("test_") or name.endswith(("_test.py", "_test.go", "_test.rs")):
        return True
    if re.search(r"\.(?:test|spec)\.(?:js|ts|jsx|tsx)$", name):
        return True
    if "tests" in parts or "__tests__" in parts:
        return True
    return False


def audit_json_plan(
    data: Any,
    source_label: str,
    max_step_lines: int,
    max_step_files: int,
    findings: List[Finding],
) -> int:
    if not isinstance(data, dict):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_CHARACTERIZATION_TESTS",
                location=source_label,
                message="Refactoring plan JSON must be an object containing baseline, caller, rollback, and steps fields.",
                suggestion="Follow the JSON schema in references/safe-refactoring-rules.md.",
            )
        )
        return 0

    goal = str(data.get("goal") or data.get("title") or "").strip()
    if len(goal) < 10:
        findings.append(
            Finding(
                severity="MINOR",
                code="VAGUE_REFACTOR_GOAL",
                location=source_label,
                message="Plan goal/title is missing or overly terse.",
                suggestion="State clearly what structure changes and what observable behavior stays invariant.",
            )
        )

    # 1. Characterization tests gate
    char = data.get("characterization_tests")
    if not isinstance(char, dict) or not char:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_CHARACTERIZATION_TESTS",
                location=source_label,
                message="Plan omits characterization_tests metadata locking pre-refactor behavior.",
                suggestion="Add passing characterization tests before executing Step 1.",
            )
        )
    else:
        present = char.get("present")
        status = str(char.get("status", "")).strip().lower()
        passing = char.get("passing")
        if present is False or status in {"missing", "none", "skipped"}:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_CHARACTERIZATION_TESTS",
                    location=source_label,
                    message="Characterization tests are marked missing or skipped.",
                    suggestion="Write baseline tests capturing current behavior before refactoring.",
                )
            )
        elif passing is False or status in {"failing", "failed", "unverified", "pending"}:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNVERIFIED_CHARACTERIZATION_BASELINE",
                    location=source_label,
                    message="Characterization baseline tests are not confirmed passing.",
                    suggestion="Verify baseline tests pass on the untouched code before Step 1.",
                )
            )
        elif passing is not True and status not in {"pass", "passed", "passing", "verified", "green"}:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNVERIFIED_CHARACTERIZATION_BASELINE",
                    location=source_label,
                    message="Characterization tests lack explicit passing verification status.",
                    suggestion="Record passing=true or status='passed' with the baseline test command.",
                )
            )

    # 2. Scope separation check
    scope_type = str(data.get("scope_type", "refactor")).strip().lower()
    behavior_changes = data.get("behavior_changes") or []
    feature_changes = data.get("feature_changes") or []
    mixed_reasons: List[str] = []
    if scope_type in {"mixed", "feature", "feature+refactor", "refactor+feature"}:
        mixed_reasons.append(f"scope_type='{scope_type}'")
    if isinstance(behavior_changes, list) and len(behavior_changes) > 0:
        mixed_reasons.append(f"{len(behavior_changes)} behavior_changes")
    if isinstance(feature_changes, list) and len(feature_changes) > 0:
        mixed_reasons.append(f"{len(feature_changes)} feature_changes")
    if mixed_reasons:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MIXED_FEATURE_AND_REFACTOR_SCOPE",
                location=source_label,
                message=f"Plan mixes behavioral/feature changes with refactoring ({', '.join(mixed_reasons)}).",
                suggestion="Split feature additions and bug fixes into separate follow-up changes.",
            )
        )

    # 3. Inbound callers & public API checks
    callers = data.get("inbound_callers")
    api_changes = data.get("public_api_changes") or []
    callers_mapped = False
    if not isinstance(callers, dict) or not callers:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNMAPPED_INBOUND_CALLERS",
                location=source_label,
                message="Plan omits inbound_callers dependency mapping.",
                suggestion="Search all inbound call sites, imports, re-exports, and tests before edits.",
            )
        )
    else:
        unmapped = callers.get("unmapped", 0)
        try:
            unmapped_count = int(unmapped)
        except (TypeError, ValueError):
            unmapped_count = 1
        if callers.get("mapped") is True and unmapped_count == 0:
            callers_mapped = True
        else:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNMAPPED_INBOUND_CALLERS",
                    location=source_label,
                    message=f"Inbound caller mapping incomplete (mapped={callers.get('mapped')}, unmapped={unmapped_count}).",
                    suggestion="Complete inbound call-site mapping and resolve unmapped consumers first.",
                )
            )

    if isinstance(api_changes, list) and api_changes:
        for item in api_changes:
            if isinstance(item, dict):
                compat = item.get("compatibility_shim") or item.get("callers_updated")
                if not compat and not callers_mapped:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="UNTRACKED_PUBLIC_API_BREAK",
                            location=source_label,
                            message=f"Public API change lacks compatibility shim or mapped caller updates: {item.get('symbol', item)}.",
                            suggestion="Provide a deprecation alias/shim or verify every consumer updates atomically.",
                        )
                    )
                elif item.get("breaking") is True and not item.get("compatibility_shim"):
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="UNTRACKED_PUBLIC_API_BREAK",
                            location=source_label,
                            message=f"Breaking public API change lacks compatibility bridge: {item.get('symbol', item)}.",
                            suggestion="Use expand-migrate-contract with a temporary shim or escalate to consumers.",
                        )
                    )
            else:
                if not callers_mapped:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="UNTRACKED_PUBLIC_API_BREAK",
                            location=source_label,
                            message=f"Public API change declared without verified caller mapping: {item!r}.",
                            suggestion="Map all inbound callers or keep a compatibility wrapper.",
                        )
                    )

    # 4. Rollback checkpoints & steps
    plan_checkpoints = data.get("rollback_checkpoints") or []
    steps = data.get("steps") or []
    has_plan_rollback = isinstance(plan_checkpoints, list) and len(plan_checkpoints) > 0
    step_rollbacks = 0

    if not isinstance(steps, list) or not steps:
        if not has_plan_rollback:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_ROLLBACK_CHECKPOINT",
                    location=source_label,
                    message="Plan has neither steps nor rollback_checkpoints.",
                    suggestion="Break work into atomic steps, each with a git revert/checkpoint.",
                )
            )
        return 0

    for idx, step in enumerate(steps, start=1):
        if not isinstance(step, dict):
            continue
        sid = str(step.get("id") or f"step-{idx}")
        loc = f"{source_label}#{sid}"
        kind = str(step.get("kind") or step.get("type") or "refactor").strip().lower()
        if kind in {"feature", "bugfix", "behavior"}:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MIXED_FEATURE_AND_REFACTOR_SCOPE",
                    location=loc,
                    message=f"Step '{sid}' has behavioral kind '{kind}' inside a refactoring plan.",
                    suggestion="Move behavioral changes to a separate PR/task after structural cleanup.",
                )
            )

        lines_changed = step.get("lines_changed")
        files_changed = step.get("files_changed")
        if isinstance(files_changed, list):
            files_count = len(files_changed)
        else:
            try:
                files_count = int(files_changed) if files_changed is not None else 0
            except (TypeError, ValueError):
                files_count = 0
        try:
            lines_count = int(lines_changed) if lines_changed is not None else 0
        except (TypeError, ValueError):
            lines_count = 0

        if lines_count > max_step_lines or files_count > max_step_files:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="OVERSIZED_REFACTOR_STEP",
                    location=loc,
                    message=(
                        f"Step '{sid}' touches {lines_count} lines / {files_count} files "
                        f"(limit: {max_step_lines} lines, {max_step_files} files)."
                    ),
                    suggestion="Split this step into smaller atomic commits with test gates between them.",
                )
            )

        desc = str(step.get("description") or step.get("title") or "")
        if BIG_BANG_RE.search(desc):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="OVERSIZED_REFACTOR_STEP",
                    location=loc,
                    message=f"Step '{sid}' describes a big-bang single-step rewrite.",
                    suggestion="Decompose into incremental, reversible structural steps.",
                )
            )

        if step.get("has_test_gate") is False:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_STEP_TEST_GATE",
                    location=loc,
                    message=f"Step '{sid}' disables or omits its post-step test gate.",
                    suggestion="Run characterization/unit tests after each atomic step before continuing.",
                )
            )

        rollback = step.get("rollback") or step.get("checkpoint")
        if rollback:
            step_rollbacks += 1
        elif has_plan_rollback:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_STEP_ROLLBACK",
                    location=loc,
                    message=f"Step '{sid}' lacks its own explicit rollback checkpoint.",
                    suggestion="Attach a concrete commit/revert note to this step.",
                )
            )

    if not has_plan_rollback and step_rollbacks == 0:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_ROLLBACK_CHECKPOINT",
                location=source_label,
                message="Refactoring plan defines zero rollback checkpoints.",
                suggestion="Add incremental git commit/revert checkpoints for every step.",
            )
        )
    elif not has_plan_rollback and step_rollbacks < len(steps):
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_STEP_ROLLBACK",
                location=source_label,
                message=f"Only {step_rollbacks}/{len(steps)} steps define rollback checkpoints.",
                suggestion="Ensure every step has an explicit rollback instruction.",
            )
        )

    return len(steps)


def audit_markdown_plan(
    text: str,
    source_label: str,
    max_step_lines: int,
    max_step_files: int,
    findings: List[Finding],
) -> int:
    lines = text.splitlines()
    # 1. Characterization test baseline check
    if MISSING_CHAR_RE.search(text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_CHARACTERIZATION_TESTS",
                location=source_label,
                message="Plan indicates characterization or baseline tests are missing, failing, or skipped.",
                suggestion="Add and verify passing characterization tests before refactoring.",
            )
        )
    elif not CHAR_TEST_RE.search(text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_CHARACTERIZATION_TESTS",
                location=source_label,
                message="Plan makes no mention of pre-refactor characterization or baseline tests.",
                suggestion="Add a test-only baseline step locking observable behavior before Step 1.",
            )
        )
    elif not PASSING_BASELINE_RE.search(text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNVERIFIED_CHARACTERIZATION_BASELINE",
                location=source_label,
                message="Plan mentions characterization tests but does not confirm baseline passes before refactoring.",
                suggestion="Explicitly record passing baseline status before starting structural edits.",
            )
        )

    # 2. Mixed feature + refactor scope check (line-aware to allow deferred/out-of-scope notes)
    mixed_lines: List[str] = []
    for ln in lines:
        if MIXED_SCOPE_RE.search(ln) and not DEFERRED_CONTEXT_RE.search(ln):
            mixed_lines.append(ln.strip())
    if mixed_lines:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MIXED_FEATURE_AND_REFACTOR_SCOPE",
                location=source_label,
                message=f"Plan appears to mix feature/behavior changes with refactoring: {mixed_lines[0]!r}.",
                suggestion="Split behavioral changes into a separate follow-up change outside the refactor.",
            )
        )

    # 3. Inbound callers & public API checks
    if UNMAPPED_CALLER_RE.search(text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNMAPPED_INBOUND_CALLERS",
                location=source_label,
                message="Plan notes unmapped or unchecked inbound callers.",
                suggestion="Trace all inbound call sites and external consumers before editing.",
            )
        )
    elif not CALLER_MAP_RE.search(text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNMAPPED_INBOUND_CALLERS",
                location=source_label,
                message="Plan omits inbound call-site or dependency mapping.",
                suggestion="Run search_corpus and document all callers, imports, and re-exports.",
            )
        )

    if PUBLIC_API_CHANGE_RE.search(text) and not (CALLER_MAP_RE.search(text) and not UNMAPPED_CALLER_RE.search(text)):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNTRACKED_PUBLIC_API_BREAK",
                location=source_label,
                message="Plan changes or breaks public API without complete caller mapping.",
                suggestion="Document compatibility shim or atomic migration of every mapped caller.",
            )
        )

    # 4. Rollback checkpoint check
    if NO_ROLLBACK_RE.search(text) or not ROLLBACK_RE.search(text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_ROLLBACK_CHECKPOINT",
                location=source_label,
                message="Plan lacks incremental rollback or revert checkpoints.",
                suggestion="Define isolated commit checkpoints and revert instructions for each step.",
            )
        )

    # 5. Oversized step / big-bang rewrite check
    if BIG_BANG_RE.search(text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="OVERSIZED_REFACTOR_STEP",
                location=source_label,
                message="Plan proposes a big-bang single-step rewrite.",
                suggestion="Break into small atomic steps bounded by --max-step-lines and --max-step-files.",
            )
        )

    step_matches = re.findall(r"(?im)^(?:[-*]\s*|\d+\.\s*|#{2,4}\s*)\*{0,2}step\s+\d+", text)
    step_count = max(1, len(step_matches))

    for m in STEP_SIZE_RE.finditer(text):
        count = int(m.group(1))
        if count > max_step_lines:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="OVERSIZED_REFACTOR_STEP",
                    location=source_label,
                    message=f"Plan cites a step of {count} lines (exceeds limit {max_step_lines}).",
                    suggestion="Split oversized steps into smaller independently verifiable commits.",
                )
            )
            break

    for m in STEP_FILES_RE.finditer(text):
        count = int(m.group(1))
        if count > max_step_files:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="OVERSIZED_REFACTOR_STEP",
                    location=source_label,
                    message=f"Plan cites a step touching {count} files (exceeds limit {max_step_files}).",
                    suggestion="Limit each atomic step to at most the configured file ceiling.",
                )
            )
            break

    return step_count


def audit_unified_diff(
    text: str,
    source_label: str,
    max_step_lines: int,
    max_step_files: int,
    findings: List[Finding],
) -> int:
    current_file = ""
    files_changed: Set[str] = set()
    test_files_changed: Set[str] = set()
    total_changed_lines = 0
    hunk_lines = 0
    hunk_start_file = ""
    removed_symbols: List[Tuple[str, str]] = []
    added_symbols: Set[str] = set()
    feature_hit: str | None = None

    def flush_hunk() -> None:
        nonlocal hunk_lines
        if hunk_lines > MAX_HUNK_LINES:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="LARGE_DIFF_HUNK",
                    location=f"{source_label}:{hunk_start_file or 'unknown'}",
                    message=f"Single diff hunk has {hunk_lines} changed lines (recommended <= {MAX_HUNK_LINES}).",
                    suggestion="Split large hunks into focused, reviewable structural edits.",
                )
            )
        hunk_lines = 0

    for raw_line in text.splitlines():
        if raw_line.startswith("diff --git "):
            flush_hunk()
            parts = raw_line.split()
            if len(parts) >= 4:
                bpath = parts[3]
                if bpath.startswith("b/"):
                    bpath = bpath[2:]
                current_file = bpath
                files_changed.add(current_file)
                if is_test_path(current_file):
                    test_files_changed.add(current_file)
            continue
        if raw_line.startswith("+++ ") and not raw_line.startswith("+++ /dev/null"):
            bpath = raw_line[4:].strip()
            if bpath.startswith("b/"):
                bpath = bpath[2:]
            current_file = bpath
            files_changed.add(current_file)
            if is_test_path(current_file):
                test_files_changed.add(current_file)
            continue
        if raw_line.startswith("@@ "):
            flush_hunk()
            hunk_start_file = current_file
            continue
        if raw_line.startswith("---") or raw_line.startswith("+++"):
            continue
        if raw_line.startswith("+") or raw_line.startswith("-"):
            total_changed_lines += 1
            hunk_lines += 1
            payload = raw_line[1:]
            if raw_line.startswith("-"):
                m_py = PUBLIC_DEF_PY_RE.match(payload)
                if m_py and not m_py.group(1).startswith("_"):
                    removed_symbols.append((current_file, m_py.group(1)))
                m_js = PUBLIC_DEF_JS_RE.match(payload)
                if m_js:
                    removed_symbols.append((current_file, m_js.group(1)))
            else:
                m_py = PUBLIC_DEF_PY_RE.match(payload)
                if m_py:
                    added_symbols.add(m_py.group(1))
                m_js = PUBLIC_DEF_JS_RE.match(payload)
                if m_js:
                    added_symbols.add(m_js.group(1))
                if feature_hit is None and not is_test_path(current_file) and DIFF_FEATURE_RE.search(payload):
                    feature_hit = payload.strip()

    flush_hunk()

    src_files = files_changed - test_files_changed
    if src_files and not test_files_changed:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_CHARACTERIZATION_TESTS",
                location=source_label,
                message=f"Diff modifies {len(src_files)} source file(s) with zero test file coverage or updates.",
                suggestion="Add or run passing characterization tests in a preparatory commit before structural edits.",
            )
        )

    if total_changed_lines > max_step_lines or len(files_changed) > max_step_files:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="OVERSIZED_REFACTOR_STEP",
                location=source_label,
                message=(
                    f"Diff spans {total_changed_lines} changed lines across {len(files_changed)} files "
                    f"(limit: {max_step_lines} lines, {max_step_files} files)."
                ),
                suggestion="Split into smaller atomic commits with test gates and rollback points.",
            )
        )

    for fpath, sym in removed_symbols:
        if sym not in added_symbols and not is_test_path(fpath):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNTRACKED_PUBLIC_API_BREAK",
                    location=f"{source_label}:{fpath}",
                    message=f"Public symbol '{sym}' removed without matching re-export or replacement in diff.",
                    suggestion="Keep a compatibility alias or confirm all inbound callers were mapped and updated.",
                )
            )

    if feature_hit:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MIXED_FEATURE_AND_REFACTOR_SCOPE",
                location=source_label,
                message=f"Added line appears to introduce new feature/endpoint/flag inside refactor diff: {feature_hit!r}.",
                suggestion="Move new endpoints, flags, or behavioral additions to a separate change.",
            )
        )

    return 1


def discover_dir_artifacts(target_dir: Path) -> List[Path]:
    found: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target_dir, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in DEFAULT_IGNORED_DIRS)
        current = Path(root_str)
        for fname in sorted(filenames):
            low = fname.lower()
            if low.endswith((".diff", ".patch")):
                found.append(current / fname)
            elif "refactor" in low and low.endswith((".json", ".md")):
                found.append(current / fname)
    return found


def build_report(
    target: Path,
    mode: str,
    dry_run: bool,
    findings: List[Finding],
    steps_audited: int,
    max_step_lines: int,
    max_step_files: int,
) -> Dict[str, object]:
    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.location))
    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif findings:
        status = "findings"
    else:
        status = "clean"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1

    return {
        "status": status,
        "mode": mode,
        "dry_run": dry_run,
        "target": target.as_posix(),
        "limits": {
            "max_step_lines": max_step_lines,
            "max_step_files": max_step_files,
        },
        "summary": {
            "steps_audited": steps_audited,
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    limits = report["limits"]
    lines = [
        f"Safe Refactoring Plan Audit: {report['target']} (mode={report['mode']})",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Steps: {summary['steps_audited']} | "
            f"Limits: {limits['max_step_lines']} lines / {limits['max_step_files']} files"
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
                f"{item['severity']} | {item['code']} | {item['location']} | {item['message']}"
            )
    return "\n".join(lines)


def audit_single_file(
    fpath: Path,
    max_step_lines: int,
    max_step_files: int,
    findings: List[Finding],
) -> Tuple[str, int, str | None]:
    try:
        raw = fpath.read_text(encoding="utf-8")
    except OSError as exc:
        return "", 0, f"failed to read file {fpath}: {exc}"

    suffix = fpath.suffix.lower()
    if suffix == ".json":
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            return "", 0, f"invalid JSON in {fpath}: {exc}"
        return "json-plan", audit_json_plan(data, fpath.name, max_step_lines, max_step_files, findings), None
    if suffix in {".diff", ".patch"} or raw.lstrip().startswith("diff --git "):
        return "unified-diff", audit_unified_diff(raw, fpath.name, max_step_lines, max_step_files, findings), None
    return "markdown-plan", audit_markdown_plan(raw, fpath.name, max_step_lines, max_step_files, findings), None


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.max_step_lines <= 0 or args.max_step_files <= 0:
        sys.stderr.write("error: --max-step-lines and --max-step-files must be > 0\n")
        return 2

    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target}\n")
        return 2

    findings: List[Finding] = []
    steps_audited = 0

    if target.is_dir():
        artifacts = discover_dir_artifacts(target)
        if not artifacts:
            sys.stderr.write(
                f"error: no refactoring plan (*refactor*.json/*refactor*.md) or diff (*.diff/*.patch) found in {args.target}\n"
            )
            return 2
        mode = "directory"
        for art in artifacts:
            _, count, err = audit_single_file(art, args.max_step_lines, args.max_step_files, findings)
            if err:
                sys.stderr.write(f"error: {err}\n")
                return 2
            steps_audited += count
    elif target.is_file():
        mode, steps_audited, err = audit_single_file(target, args.max_step_lines, args.max_step_files, findings)
        if err:
            sys.stderr.write(f"error: {err}\n")
            return 2
    else:
        sys.stderr.write(f"error: unsupported target path: {args.target}\n")
        return 2

    report = build_report(
        target=target,
        mode=mode,
        dry_run=args.dry_run,
        findings=findings,
        steps_audited=steps_audited,
        max_step_lines=args.max_step_lines,
        max_step_files=args.max_step_files,
    )
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
