#!/usr/bin/env python3
"""Deterministic self-test suite for agnostic-skill-authoring v2.3.

Zero external dependencies (Python 3.10+ stdlib only).
Tests:
  1. Canonical skill self-lint (0 blockers, 0 warnings)
  2. Fixture contracts (audit-bad-skill, valid-multiline-skill)
  3. Full Naming Methodology enforcement:
     - Numeric prefix (03-consistency-auditor)
     - Single-word slug (auditor)
     - Vendor token in name (claude-code-reviewer)
     - Redundant filler prefix (ai-quota-saver)
     - Redundant domain echo (ops/ops-quota-saver)
     - Unapproved domain folder (skills/writing_misc/...)
     - Vague companion filenames (references/notes.md, scripts/helper.py)
     - Non-kebab reference / non-snake script filenames
     - Eval task ID prefix mismatch (capability without cap-)
     - Repo-wide global slug collision across two valid domains (--all)
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import lint_skill  # noqa: E402


def evaluate_fixture(target_dir: Path, expected_path: Path) -> Dict[str, Any]:
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    findings = lint_skill.lint_skill_dir(target_dir)
    blockers = [f for f in findings if f.severity.startswith("[BLOCKER")]
    warnings = [f for f in findings if f.severity == "[WARN]"]
    status = "PASS" if not blockers else "FAIL"

    errors: List[str] = []
    if status != expected["expected_status"]:
        errors.append(f"Expected status {expected['expected_status']}, got {status}")
    if "max_blockers" in expected and len(blockers) > expected["max_blockers"]:
        errors.append(f"Expected <= {expected['max_blockers']} blockers, got {len(blockers)}")
    if "min_blockers" in expected and len(blockers) < expected["min_blockers"]:
        errors.append(f"Expected >= {expected['min_blockers']} blockers, got {len(blockers)}")
    if "max_warnings" in expected and len(warnings) > expected["max_warnings"]:
        errors.append(f"Expected <= {expected['max_warnings']} warnings, got {len(warnings)}")

    for req in expected.get("required_findings", []):
        matched = any(
            (req.get("severity") is None or f.severity == req["severity"])
            and (req.get("file") is None or f.file == req["file"])
            and (req.get("message_contains") is None or req["message_contains"] in f.message)
            for f in findings
        )
        if not matched:
            errors.append(f"Missing required finding: {req}")

    return {
        "name": target_dir.name,
        "passed": len(errors) == 0,
        "status": status,
        "blocker_count": len(blockers),
        "warning_count": len(warnings),
        "errors": errors,
    }


def make_minimal_skill(path: Path, name: str) -> None:
    path.mkdir(parents=True, exist_ok=True)
    body = (
        f"---\n"
        f"name: {name}\n"
        f"description: Use this skill for deterministic checks. Do not use for unrelated prose.\n"
        f"---\n\n"
        f"# {name}\n\n"
        f"## STOP Rules\n\nSTOP and emit [ESCALATE] on missing input.\n\n"
        f"## Degraded-Mode Fallbacks\n\nEmit plain lines.\n\n"
        f"## Output Contract\n\nEmit PASS or FAIL.\n"
    )
    (path / "SKILL.md").write_text(body, encoding="utf-8", newline="\n")


def run_naming_methodology_tests() -> Dict[str, Any]:
    errors: List[str] = []

    def assert_catches(findings: List[lint_skill.Finding], sev: str, substr: str, label: str) -> None:
        if not any(f.severity == sev and substr in f.message for f in findings):
            errors.append(f"[{label}] Missing expected {sev} containing {substr!r}; got {[f.message for f in findings]}")

    with tempfile.TemporaryDirectory() as tmp:
        troot = Path(tmp)
        skills_dir = troot / "skills"

        # 1. Numeric prefix
        p1 = skills_dir / "writing" / "03-consistency-auditor"
        make_minimal_skill(p1, "03-consistency-auditor")
        assert_catches(lint_skill.lint_skill_dir(p1), "[BLOCKER-STATIC]", "Numeric ordering prefix", "numeric-prefix")

        # 2. Single-word slug
        p2 = skills_dir / "writing" / "auditor"
        make_minimal_skill(p2, "auditor")
        assert_catches(lint_skill.lint_skill_dir(p2), "[BLOCKER-STATIC]", "2-5 hyphenated words", "single-word")

        # 3. Vendor token in slug
        p3 = skills_dir / "code" / "claude-diff-reviewer"
        make_minimal_skill(p3, "claude-diff-reviewer")
        assert_catches(lint_skill.lint_skill_dir(p3), "[BLOCKER-PORTABILITY]", "Vendor/model/harness token", "vendor-token")

        # 4. Filler prefix (ai-)
        p4 = skills_dir / "ops" / "ai-quota-saver"
        make_minimal_skill(p4, "ai-quota-saver")
        assert_catches(lint_skill.lint_skill_dir(p4), "[BLOCKER-STATIC]", "Redundant filler prefix", "filler-prefix")

        # 5. Redundant domain echo (ops/ops-quota-saver)
        p5 = skills_dir / "ops" / "ops-quota-saver"
        make_minimal_skill(p5, "ops-quota-saver")
        assert_catches(lint_skill.lint_skill_dir(p5), "[BLOCKER-STATIC]", "Redundant domain prefix", "domain-echo")

        # 6. Unapproved domain folder
        p6 = skills_dir / "writing_misc" / "prose-clarity-auditor"
        make_minimal_skill(p6, "prose-clarity-auditor")
        assert_catches(lint_skill.lint_skill_dir(p6), "[BLOCKER-STATIC]", "Unapproved domain folder", "bad-domain")

        # 7. Companion file naming + eval task prefix
        p7 = skills_dir / "writing" / "prose-clarity-auditor"
        make_minimal_skill(p7, "prose-clarity-auditor")
        (p7 / "references").mkdir()
        (p7 / "scripts").mkdir()
        (p7 / "fixtures").mkdir()
        (p7 / "references" / "notes.md").write_text("# Notes\n", encoding="utf-8", newline="\n")
        (p7 / "references" / "Bad_Ref.md").write_text("# Bad\n", encoding="utf-8", newline="\n")
        (p7 / "scripts" / "helper.py").write_text("def ok():\n    return 1\n", encoding="utf-8", newline="\n")
        (p7 / "scripts" / "bad-script.py").write_text("def ok():\n    return 1\n", encoding="utf-8", newline="\n")
        (p7 / "fixtures" / "eval-suite.json").write_text(json.dumps({
            "tasks": [{
                "id": "wrong-prefix-task",
                "kind": "capability",
                "oracle_output": "PASS",
                "assertions": [{"id": "ok", "type": "contains", "value": "PASS"}]
            }]
        }), encoding="utf-8", newline="\n")
        f7 = lint_skill.lint_skill_dir(p7)
        assert_catches(f7, "[BLOCKER-STATIC]", "Vague reference filename", "vague-ref")
        assert_catches(f7, "[BLOCKER-STATIC]", "lowercase kebab-case", "non-kebab-ref")
        assert_catches(f7, "[BLOCKER-STATIC]", "Vague script filename", "vague-script")
        assert_catches(f7, "[BLOCKER-STATIC]", "lowercase snake_case", "non-snake-script")
        assert_catches(f7, "[BLOCKER-EVAL]", "must start with prefix 'cap-'", "eval-prefix")

        # 8. Repo-wide global slug collision (--all)
        dup_root = troot / "dup_repo" / "skills"
        make_minimal_skill(dup_root / "writing" / "shared-structure-linter", "shared-structure-linter")
        make_minimal_skill(dup_root / "code" / "shared-structure-linter", "shared-structure-linter")
        f_dup = lint_skill.lint_skills_root(dup_root)
        assert_catches(f_dup, "[BLOCKER-STATIC]", "Duplicate global skill slug", "global-collision")

    return {"name": "naming-methodology-suite", "passed": len(errors) == 0, "errors": errors}


def run_context_contract_tests() -> Dict[str, Any]:
    errors: List[str] = []

    with tempfile.TemporaryDirectory() as tmp:
        troot = Path(tmp)
        skill_dir = troot / "skills" / "ops" / "stateful-cache-runner"
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_md = skill_dir / "SKILL.md"

        # 1. Fail path: STOP + caching/reuse + inline "fallback" without dedicated heading
        fail_body = (
            "---\n"
            "name: stateful-cache-runner\n"
            "description: Use this skill to run stateful cached checks. Do not use for unrelated prose.\n"
            "---\n\n"
            "# stateful-cache-runner\n\n"
            "## STOP Rules\n\n"
            "STOP and emit [ESCALATE] when lockfile validation fails. "
            "If caching reuse fails, use a plain fallback summary.\n\n"
            "## Output Contract\n\n"
            "Emit PASS or FAIL.\n"
        )
        skill_md.write_text(fail_body, encoding="utf-8", newline="\n")
        fail_findings = lint_skill.lint_skill_dir(skill_dir)
        expected_msg = "Degraded-Mode or Post-Compaction Re-Anchoring"
        if not any(f.severity == "[WARN]" and expected_msg in f.message for f in fail_findings):
            errors.append(
                f"[context-contract-fail] Missing expected [WARN] containing {expected_msg!r}; "
                f"got {[(f.severity, f.message) for f in fail_findings]}"
            )

        # 2. Pass path: dedicated Degraded-Mode heading
        pass_degraded_body = (
            "---\n"
            "name: stateful-cache-runner\n"
            "description: Use this skill to run stateful cached checks. Do not use for unrelated prose.\n"
            "---\n\n"
            "# stateful-cache-runner\n\n"
            "## STOP Rules\n\n"
            "STOP and emit [ESCALATE] when lockfile validation fails. "
            "Reuse cached outputs only when fresh.\n\n"
            "## Degraded-Mode Fallbacks\n\n"
            "Emit plain lines when optional tools are unavailable.\n\n"
            "## Output Contract\n\n"
            "Emit PASS or FAIL.\n"
        )
        skill_md.write_text(pass_degraded_body, encoding="utf-8", newline="\n")
        pd_findings = lint_skill.lint_skill_dir(skill_dir)
        pd_blockers = [f for f in pd_findings if f.severity.startswith("[BLOCKER")]
        pd_warnings = [f for f in pd_findings if f.severity == "[WARN]"]
        if pd_blockers or pd_warnings:
            errors.append(
                f"[context-contract-degraded-pass] Expected 0 blockers and 0 warnings; "
                f"got {len(pd_blockers)} blocker(s) and {len(pd_warnings)} warning(s): "
                f"{[(f.severity, f.message) for f in pd_findings]}"
            )

        # 3. Pass path: dedicated Post-Compaction Re-Anchoring heading (with fallback guidance)
        pass_reanchor_body = (
            "---\n"
            "name: stateful-cache-runner\n"
            "description: Use this skill to run stateful cached checks. Do not use for unrelated prose.\n"
            "---\n\n"
            "# stateful-cache-runner\n\n"
            "## STOP Rules\n\n"
            "STOP and emit [ESCALATE] when lockfile validation fails. "
            "Reuse cached outputs only when fresh.\n\n"
            "## Post-Compaction Re-Anchoring\n\n"
            "Re-read the lockfile and checkpoint state. If unavailable, emit a plain fallback summary.\n\n"
            "## Output Contract\n\n"
            "Emit PASS or FAIL.\n"
        )
        skill_md.write_text(pass_reanchor_body, encoding="utf-8", newline="\n")
        pr_findings = lint_skill.lint_skill_dir(skill_dir)
        pr_blockers = [f for f in pr_findings if f.severity.startswith("[BLOCKER")]
        pr_warnings = [f for f in pr_findings if f.severity == "[WARN]"]
        if pr_blockers or pr_warnings:
            errors.append(
                f"[context-contract-reanchor-pass] Expected 0 blockers and 0 warnings; "
                f"got {len(pr_blockers)} blocker(s) and {len(pr_warnings)} warning(s): "
                f"{[(f.severity, f.message) for f in pr_findings]}"
            )

    return {"name": "context-contract-suite", "passed": len(errors) == 0, "errors": errors}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run deterministic self-tests for agnostic-skill-authoring.")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    parser.add_argument("--dry-run", action="store_true", help="Read-only test mode (default behavior)")
    args = parser.parse_args(argv)

    results: List[Dict[str, Any]] = []

    # 1. Canonical skill self-lint
    canonical_findings = lint_skill.lint_skill_dir(SKILL_ROOT)
    c_blockers = [f for f in canonical_findings if f.severity.startswith("[BLOCKER")]
    c_warnings = [f for f in canonical_findings if f.severity == "[WARN]"]
    c_errors: List[str] = []
    if c_blockers:
        c_errors.append(f"Canonical skill has {len(c_blockers)} blocker(s): {[f.message for f in c_blockers]}")
    if c_warnings:
        c_errors.append(f"Canonical skill has {len(c_warnings)} warning(s): {[f.message for f in c_warnings]}")
    results.append({
        "name": "canonical-self-lint",
        "passed": len(c_errors) == 0,
        "blocker_count": len(c_blockers),
        "warning_count": len(c_warnings),
        "errors": c_errors,
    })

    # 2. Fixture contract checks
    fixtures_root = SKILL_ROOT / "fixtures"
    for exp_file in sorted(fixtures_root.glob("*/expected.json")):
        results.append(evaluate_fixture(exp_file.parent, exp_file))

    # 3. Naming Methodology enforcement tests
    results.append(run_naming_methodology_tests())

    # 4. Stateful/STOP context contract tests
    results.append(run_context_contract_tests())

    all_passed = all(r["passed"] for r in results)

    if args.format == "json":
        print(json.dumps({"overall": "PASS" if all_passed else "FAIL", "results": results}, indent=2))
    else:
        print(f"OVERALL: {'PASS' if all_passed else 'FAIL'}")
        for r in results:
            mark = "PASS" if r["passed"] else "FAIL"
            print(f"  [{mark}] {r['name']}")
            for err in r["errors"]:
                print(f"    - {err}")

    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
