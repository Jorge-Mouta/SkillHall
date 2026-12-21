#!/usr/bin/env python3
"""Deterministic, offline, read-only git and PR workflow auditor.

Python 3.10+ stdlib only. Never modifies files, runs git commands, or accesses the network.

Supports auditing:
  - Commit-log text files (one subject per line or `git log --oneline` output)
  - Unified diffs / patches (`.diff`, `.patch`)
  - PR descriptions (`.md`, `.txt`, `.json` with `body`/`description`/`title` fields)

Checks:
  - Unresolved merge conflict markers `<<<<<<<`, `=======`, `>>>>>>>` (CRITICAL)
  - Destructive force-push commands targeting protected/shared branches (CRITICAL)
  - Hook bypass flags `--no-verify` and `git commit -n` (CRITICAL)
  - Non-conventional commit headers (MODERATE)
  - WIP / fixup! / squash! / amend! / DO NOT MERGE commits (MODERATE)
  - Commit subject length exceeding --max-subject-len (MINOR)
  - Oversized diffs vs --max-diff-lines and --max-files (MODERATE)
  - Mixed-concern diffs spanning unrelated top-level buckets (MODERATE/MINOR)
  - Missing PR Summary or Verification/Test Plan evidence (MODERATE)
  - Placeholder markers (TBD/TODO/FIXME/lorem ipsum) in PR body (MODERATE)
  - Unchecked checklist items `- [ ]` in PR body (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing/unreadable target
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

CONVENTIONAL_HEADER_RE = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)"
    r"(\([a-zA-Z0-9._/-]+\))?!?: .+"
)
ONELINE_HASH_RE = re.compile(r"^[0-9a-f]{7,40}\s+(.+)$")
WIP_RE = re.compile(
    r"(?i)^(wip|fixup!|squash!|amend!|temp|tmp)\b|\b(wip|do not merge)\b"
)
MERGE_COMMIT_RE = re.compile(r"^Merge (branch|pull request|remote-tracking branch) ")

CONFLICT_START_RE = re.compile(r"^<{7}(?:\s|$)")
CONFLICT_MID_RE = re.compile(r"^={7}\s*$")
CONFLICT_END_RE = re.compile(r"^>{7}(?:\s|$)")

FORCE_PUSH_RE = re.compile(
    r"(?i)\bgit\s+push\b[^\n]*(?:\s--force(?:-with-lease)?|\s-f\b)[^\n]*"
)
PROTECTED_BRANCH_RE = re.compile(
    r"(?i)(?:^|[\s:/])(main|master|prod|production|release(?:/[a-z0-9._-]+)?)(?:\s|$)"
)
NO_VERIFY_RE = re.compile(
    r"(?i)\bgit\s+(?:commit|push|merge|cherry-pick)\b[^\n]*(?:\s--no-verify\b|\s-[a-zA-Z]*n[a-zA-Z]*\b)"
)
COMMIT_SHORT_N_SAFE_RE = re.compile(r"(?i)\bgit\s+push\b[^\n]*\s-n\b")

PLACEHOLDER_RE = re.compile(
    r"(?i)\b(TBD|TODO|FIXME|lorem ipsum)\b|<fill\s+in>|\[fill\s+in\]"
)
UNCHECKED_BOX_RE = re.compile(r"^\s*[-*]\s+\[\s\]\s+")

PR_SUMMARY_RE = re.compile(
    r"(?im)^#{1,4}\s+(summary|overview|what|why|context|motivation)\b"
)
PR_VERIFY_RE = re.compile(
    r"(?im)^#{1,4}\s+(test\s+plan|verification|verification\s+evidence|testing|checks|how\s+tested)\b"
)
VERIFICATION_CMD_RE = re.compile(
    r"(?i)(`[^`]*(pytest|unittest|npm\s+test|yarn\s+test|cargo\s+test|go\s+test|lint|build|python\s+|make\s+)[^`]*`|"
    r"\b(pass(?:ed)?|exit\s+0|exit\s+code\s+0|ok\b|\d+\s+passed)\b)"
)

CONCERN_MAP: Dict[str, str] = {
    "src": "production",
    "lib": "production",
    "app": "production",
    "pkg": "production",
    "internal": "production",
    "cmd": "production",
    "tests": "tests",
    "test": "tests",
    "fixtures": "tests",
    "docs": "docs",
    "doc": "docs",
    ".github": "infra",
    "infra": "infra",
    "deploy": "infra",
    "ci": "infra",
    "docker": "infra",
    "migrations": "schema",
    "migration": "schema",
    "schema": "schema",
    "scripts": "scripts",
}


@dataclass
class Finding:
    severity: str
    code: str
    location: str
    message: str
    suggestion: str
    evidence: List[str] = field(default_factory=list)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only git and PR workflow auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        help="Path to commit log, unified diff/patch, or PR description (.md/.txt/.json).",
    )
    parser.add_argument(
        "--mode",
        choices=("auto", "commits", "diff", "pr"),
        default="auto",
        help="Input artifact mode (default: auto).",
    )
    parser.add_argument(
        "--max-diff-lines",
        type=int,
        default=400,
        help="Maximum changed lines before flagging oversized diff (default: 400).",
    )
    parser.add_argument(
        "--max-files",
        type=int,
        default=15,
        help="Maximum modified files before flagging oversized diff (default: 15).",
    )
    parser.add_argument(
        "--max-subject-len",
        type=int,
        default=72,
        help="Maximum commit subject length before flagging MINOR (default: 72).",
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
        help="Output format (default: json).",
    )
    return parser.parse_args(argv)


def detect_mode(path: Path, text: str, requested: str) -> str:
    if requested != "auto":
        return requested
    suffix = path.suffix.lower()
    if suffix in (".diff", ".patch"):
        return "diff"
    if suffix == ".json":
        return "pr"
    if suffix == ".md":
        return "pr"
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if any(ln.startswith("diff --git ") or ln.startswith("@@ ") for ln in lines[:60]):
        return "diff"
    if any(re.match(r"^#{1,4}\s+", ln) for ln in lines[:40]):
        return "pr"
    return "commits"


def check_conflict_and_command_hazards(
    text: str, findings: List[Finding], check_diff_prefix: bool = False
) -> None:
    lines = text.splitlines()
    in_conflict = False
    for idx, raw_line in enumerate(lines, start=1):
        line = raw_line[1:] if check_diff_prefix and raw_line.startswith(("+", " ")) else raw_line
        if CONFLICT_START_RE.match(line):
            in_conflict = True
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNRESOLVED_MERGE_CONFLICT",
                    location=f"line:{idx}",
                    message="Unresolved merge conflict start marker detected.",
                    suggestion="Resolve all conflict hunks and remove conflict markers before committing.",
                    evidence=[raw_line[:100]],
                )
            )
        elif in_conflict and CONFLICT_MID_RE.match(line):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNRESOLVED_MERGE_CONFLICT",
                    location=f"line:{idx}",
                    message="Unresolved merge conflict separator marker detected.",
                    suggestion="Resolve the conflict cleanly and re-run checks.",
                    evidence=[raw_line[:100]],
                )
            )
        elif CONFLICT_END_RE.match(line):
            in_conflict = False
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNRESOLVED_MERGE_CONFLICT",
                    location=f"line:{idx}",
                    message="Unresolved merge conflict end marker detected.",
                    suggestion="Resolve all conflict hunks and remove conflict markers before committing.",
                    evidence=[raw_line[:100]],
                )
            )

        if check_diff_prefix and raw_line.startswith("-"):
            continue

        fp_match = FORCE_PUSH_RE.search(line)
        if fp_match:
            cmd = fp_match.group(0).strip()
            is_with_lease = "--force-with-lease" in cmd.lower()
            targets_protected = bool(PROTECTED_BRANCH_RE.search(cmd))
            if targets_protected or not is_with_lease:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="UNSAFE_FORCE_PUSH",
                        location=f"line:{idx}",
                        message=(
                            "Destructive force-push command detected"
                            + (" targeting protected branch." if targets_protected else ".")
                        ),
                        suggestion=(
                            "Use `git revert` on protected branches or coordinate before using "
                            "`--force-with-lease` on a solo feature branch."
                        ),
                        evidence=[cmd[:120]],
                    )
                )
            else:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="FORCE_WITH_LEASE_REVIEW",
                        location=f"line:{idx}",
                        message="Force-with-lease command present; confirm branch is solo and unshared.",
                        suggestion="Ensure no collaborators share this branch before rewriting history.",
                        evidence=[cmd[:120]],
                    )
                )

        if NO_VERIFY_RE.search(line):
            # Distinguish `git push -n` (dry-run on push) from `git commit -n` (--no-verify)
            if COMMIT_SHORT_N_SAFE_RE.search(line) and "--no-verify" not in line.lower():
                continue
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="HOOK_BYPASS_NO_VERIFY",
                    location=f"line:{idx}",
                    message="Hook verification bypass flag (`--no-verify` or `git commit -n`) detected.",
                    suggestion="Remove bypass flags and resolve failing pre-commit or pre-push checks.",
                    evidence=[line.strip()[:120]],
                )
            )


def audit_commits(
    text: str, max_subject_len: int, findings: List[Finding]
) -> Dict[str, int]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    checked = 0
    for idx, line in enumerate(lines, start=1):
        # Skip command hazard lines already audited if file includes example commands
        if line.lower().startswith("git "):
            continue
        match = ONELINE_HASH_RE.match(line)
        subject = match.group(1).strip() if match else line
        checked += 1
        loc = f"commit:{idx}"

        if MERGE_COMMIT_RE.match(subject):
            continue

        if WIP_RE.search(subject):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="WIP_OR_FIXUP_COMMIT",
                    location=loc,
                    message=f"Temporary or unfinished commit marker in subject: {subject[:80]}",
                    suggestion="Squash, fixup, or rewrite into a clean atomic commit before push.",
                    evidence=[subject[:100]],
                )
            )

        if not CONVENTIONAL_HEADER_RE.match(subject):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="NON_CONVENTIONAL_COMMIT",
                    location=loc,
                    message=f"Commit subject does not follow Conventional Commits: {subject[:80]}",
                    suggestion="Rewrite as `<type>(<scope>): <imperative summary>` (e.g., `fix(api): guard empty cursor`).",
                    evidence=[subject[:100]],
                )
            )

        if len(subject) > max_subject_len:
            findings.append(
                Finding(
                    severity="MINOR",
                    code="COMMIT_SUBJECT_TOO_LONG",
                    location=loc,
                    message=f"Commit subject length {len(subject)} exceeds limit {max_subject_len}.",
                    suggestion=f"Shorten subject to <= {max_subject_len} characters and move detail to commit body.",
                    evidence=[subject[:100]],
                )
            )
    return {"commits_checked": checked}


def classify_concern(rel_path: str) -> str:
    clean = rel_path.lstrip("./")
    if not clean:
        return "other"
    first = clean.split("/", 1)[0].lower()
    if first in CONCERN_MAP:
        return CONCERN_MAP[first]
    lower = clean.lower()
    if lower.endswith((".md", ".rst", ".txt")):
        return "docs"
    if lower.endswith((".yml", ".yaml")) and "workflow" in lower:
        return "infra"
    return "other"


def audit_diff(
    text: str,
    max_diff_lines: int,
    max_files: int,
    findings: List[Finding],
) -> Dict[str, int]:
    files_changed: List[str] = []
    seen_files: Set[str] = set()
    concerns: Set[str] = set()
    additions = 0
    deletions = 0

    for raw_line in text.splitlines():
        if raw_line.startswith("diff --git "):
            parts = raw_line.split()
            if len(parts) >= 4:
                b_path = parts[3]
                if b_path.startswith("b/"):
                    b_path = b_path[2:]
                if b_path not in seen_files:
                    seen_files.add(b_path)
                    files_changed.append(b_path)
                    concerns.add(classify_concern(b_path))
        elif raw_line.startswith("+++ b/"):
            b_path = raw_line[6:].strip()
            if b_path not in seen_files:
                seen_files.add(b_path)
                files_changed.append(b_path)
                concerns.add(classify_concern(b_path))
        elif raw_line.startswith("+") and not raw_line.startswith("+++"):
            additions += 1
        elif raw_line.startswith("-") and not raw_line.startswith("---"):
            deletions += 1

    total_lines = additions + deletions
    if total_lines > max_diff_lines:
        findings.append(
            Finding(
                severity="MODERATE",
                code="OVERSIZED_DIFF",
                location="diff",
                message=f"Diff changes {total_lines} lines (limit {max_diff_lines}).",
                suggestion="Split into smaller atomic commits/PRs ordered by dependency.",
                evidence=[f"additions={additions}, deletions={deletions}"],
            )
        )

    if len(files_changed) > max_files:
        findings.append(
            Finding(
                severity="MODERATE",
                code="TOO_MANY_FILES_CHANGED",
                location="diff",
                message=f"Diff modifies {len(files_changed)} files (limit {max_files}).",
                suggestion="Group changes by single concern and separate mechanical renames or docs.",
                evidence=files_changed[:10],
            )
        )

    substantive_concerns = sorted(c for c in concerns if c != "other")
    if len(substantive_concerns) >= 3:
        sev = "MODERATE" if total_lines > max_diff_lines or len(files_changed) > 8 else "MINOR"
        findings.append(
            Finding(
                severity=sev,
                code="MIXED_CONCERN_DIFF",
                location="diff",
                message=(
                    f"Diff mixes {len(substantive_concerns)} distinct concern buckets: "
                    f"{', '.join(substantive_concerns)}."
                ),
                suggestion="Separate unrelated production, docs, infra, and schema edits into distinct commits/PRs.",
                evidence=substantive_concerns,
            )
        )

    return {
        "files_changed": len(files_changed),
        "additions": additions,
        "deletions": deletions,
        "changed_lines": total_lines,
        "concern_buckets": len(substantive_concerns),
    }


def extract_pr_text(path: Path, raw_text: str) -> Tuple[str, str]:
    if path.suffix.lower() != ".json":
        return "", raw_text
    data = json.loads(raw_text)
    if not isinstance(data, dict):
        return "", raw_text
    title = str(data.get("title", "") or "")
    body = str(data.get("body", data.get("description", "")) or "")
    return title, body


def audit_pr(
    title: str,
    body: str,
    max_subject_len: int,
    findings: List[Finding],
) -> Dict[str, int]:
    if title:
        if WIP_RE.search(title):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="WIP_PR_TITLE",
                    location="pr:title",
                    message=f"PR title contains WIP or temporary marker: {title[:80]}",
                    suggestion="Mark as draft or replace with a final conventional PR title.",
                    evidence=[title[:100]],
                )
            )
        if not CONVENTIONAL_HEADER_RE.match(title):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="NON_CONVENTIONAL_PR_TITLE",
                    location="pr:title",
                    message=f"PR title does not follow Conventional Commits: {title[:80]}",
                    suggestion="Use `<type>(<scope>): <imperative summary>`.",
                    evidence=[title[:100]],
                )
            )
        if len(title) > max_subject_len:
            findings.append(
                Finding(
                    severity="MINOR",
                    code="PR_TITLE_TOO_LONG",
                    location="pr:title",
                    message=f"PR title length {len(title)} exceeds limit {max_subject_len}.",
                    suggestion=f"Shorten PR title to <= {max_subject_len} characters.",
                    evidence=[title[:100]],
                )
            )

    if not PR_SUMMARY_RE.search(body):
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_PR_SUMMARY",
                location="pr:body",
                message="PR description is missing a Summary / Why section.",
                suggestion="Add a `## Summary` section explaining what changed and why.",
            )
        )

    verify_match = PR_VERIFY_RE.search(body)
    if not verify_match:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_VERIFICATION_EVIDENCE",
                location="pr:body",
                message="PR description is missing a Verification / Test Plan section.",
                suggestion="Add `## Verification Evidence` with exact commands executed and outcomes.",
            )
        )
    else:
        after_heading = body[verify_match.end() :]
        next_heading = re.search(r"(?m)^#{1,4}\s+", after_heading)
        verify_section = after_heading[: next_heading.start()] if next_heading else after_heading
        if len(verify_section.strip()) < 10 or not VERIFICATION_CMD_RE.search(verify_section):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="WEAK_VERIFICATION_EVIDENCE",
                    location="pr:body",
                    message="Verification / Test Plan section lacks concrete commands or pass/fail evidence.",
                    suggestion="Include exact test/lint/build commands run and their observed outputs.",
                    evidence=[verify_section.strip()[:120]],
                )
            )

    placeholders = 0
    unchecked = 0
    for idx, line in enumerate(body.splitlines(), start=1):
        if PLACEHOLDER_RE.search(line):
            placeholders += 1
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="PR_PLACEHOLDER_TEXT",
                    location=f"pr:line:{idx}",
                    message="Unfilled placeholder marker found in PR description.",
                    suggestion="Replace placeholder with concrete context or remove unused template lines.",
                    evidence=[line.strip()[:100]],
                )
            )
        if UNCHECKED_BOX_RE.match(line):
            unchecked += 1
            findings.append(
                Finding(
                    severity="MINOR",
                    code="UNCHECKED_CHECKLIST_ITEM",
                    location=f"pr:line:{idx}",
                    message="Unchecked PR checklist item remains.",
                    suggestion="Complete and check off the item, or explain why it is not applicable.",
                    evidence=[line.strip()[:100]],
                )
            )

    return {"placeholders": placeholders, "unchecked_items": unchecked}


def build_report(
    target_path: Path,
    mode: str,
    stats: Dict[str, int],
    findings: List[Finding],
    dry_run: bool,
) -> Dict[str, object]:
    findings_sorted = sorted(
        findings, key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.code, f.location)
    )
    counts = {"critical": 0, "moderate": 0, "minor": 0}
    for f in findings_sorted:
        key = f.severity.lower()
        if key in counts:
            counts[key] += 1

    if counts["critical"] > 0:
        verdict = "BLOCKED"
    elif counts["moderate"] > 0 or counts["minor"] > 0:
        verdict = "NEEDS-REVISION"
    else:
        verdict = "READY"

    return {
        "target": target_path.name,
        "mode": mode,
        "dry_run": dry_run,
        "verdict": verdict,
        "counts": counts,
        "stats": stats,
        "findings": [asdict(f) for f in findings_sorted],
    }


def render_text(report: Dict[str, object]) -> str:
    counts = report["counts"]
    assert isinstance(counts, dict)
    lines = [
        f"Git & PR Workflow Audit - {report['target']} (mode={report['mode']})",
        f"Verdict: {report['verdict']} | dry_run={report['dry_run']}",
        f"Counts: critical={counts['critical']} | moderate={counts['moderate']} | minor={counts['minor']}",
    ]
    findings = report["findings"]
    assert isinstance(findings, list)
    if not findings:
        lines.append("Findings: none.")
    else:
        lines.append("Findings:")
        for item in findings:
            lines.append(
                f"  [{item['severity']}] {item['code']} @ {item['location']}: {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target)
    if not target.is_file():
        print(f"Error: target file not found: {target}", file=sys.stderr)
        return 2

    try:
        raw_text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"Error: unable to read target file: {exc}", file=sys.stderr)
        return 2

    mode = detect_mode(target, raw_text, args.mode)
    findings: List[Finding] = []
    stats: Dict[str, int] = {}

    if mode == "diff":
        check_conflict_and_command_hazards(raw_text, findings, check_diff_prefix=True)
        stats = audit_diff(raw_text, args.max_diff_lines, args.max_files, findings)
    elif mode == "commits":
        check_conflict_and_command_hazards(raw_text, findings, check_diff_prefix=False)
        stats = audit_commits(raw_text, args.max_subject_len, findings)
    else:
        try:
            title, body = extract_pr_text(target, raw_text)
        except json.JSONDecodeError as exc:
            print(f"Error: invalid PR JSON: {exc}", file=sys.stderr)
            return 2
        combined = f"{title}\n{body}" if title else body
        check_conflict_and_command_hazards(combined, findings, check_diff_prefix=False)
        stats = audit_pr(title, body, args.max_subject_len, findings)

    report = build_report(target, mode, stats, findings, args.dry_run)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))

    counts = report["counts"]
    assert isinstance(counts, dict)
    if args.dry_run or counts["critical"] == 0:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
