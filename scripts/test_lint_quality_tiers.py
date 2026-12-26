#!/usr/bin/env python3
"""Unit tests for Quality-First Methodology v2.4 depth tiers and --strict-quality.

Stdlib unittest only. Covers compute_depth_tier, strict-quality blockers
([BLOCKER-EVAL] / [BLOCKER-DEPTH] / [BLOCKER-DRIFT] / [BLOCKER-SCRIPT]),
the writing-domain playbook allowance, stdlib/local import allowances,
the canonical agnostic-skill-authoring strict pass, and backward-compatible
default (non-strict) mode for grandfathered prompt-only skills.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import lint_skill  # noqa: E402

LINT_SCRIPT = SCRIPT_DIR / "lint_skill.py"
AGNOSTIC_SKILL = REPO_ROOT / "skills" / "core" / "agnostic-skill-authoring"


def make_trigger_suite(name: str) -> Dict[str, Any]:
    def split(label: str, pos: int, neg: int, sib: int) -> Dict[str, List[str]]:
        return {
            "positives": [f"{label} positive {i} for {name}" for i in range(pos)],
            "near_miss_negatives": [f"{label} near miss {i} for {name}" for i in range(neg)],
            "sibling_distractors": [f"{label} sibling {i} for {name}" for i in range(sib)],
        }

    return {
        "skill": name,
        "version": "1.0",
        "thresholds": {"precision_min": 0.9, "recall_min": 0.9},
        "train": split("train", 5, 5, 2),
        "validation": split("validation", 3, 3, 2),
    }


def make_eval_suite() -> Dict[str, Any]:
    def task(task_id: str, kind: str) -> Dict[str, Any]:
        return {
            "id": task_id,
            "kind": kind,
            "oracle_output": "PASS: deterministic check succeeded",
            "assertions": [{"id": "ok", "type": "contains", "value": "PASS"}],
        }

    return {
        "tasks": [
            task("cap-core-check", "capability"),
            task("cap-second-check", "capability"),
            task("reg-core-check", "regression"),
            task("holdout-alpha-check", "holdout"),
            task("holdout-beta-check", "holdout"),
        ]
    }


def make_skill_md(name: str, *, cite_script: bool = False, cite_ref: bool = False) -> str:
    lines: List[str] = [
        "---",
        f"name: {name}",
        f"description: Use this skill to perform deterministic checks for {name}. Do not use for unrelated prose or one-off prompts.",
        "---",
        "",
        f"# {name}",
        "",
        "## STOP Rules",
        "",
        "STOP and emit [ESCALATE] when the required input is missing.",
        "",
        "## Output Contract",
        "",
        "Emit PASS or FAIL with the checked value.",
        "",
        "## Degraded-Mode Fallbacks",
        "",
        "Emit plain PASS or FAIL lines when optional tooling is unavailable.",
        "",
    ]
    if cite_script:
        lines.append("Run scripts/verifier.py to verify the result deterministically.")
        lines.append("")
    if cite_ref:
        lines.append("Load references/playbook-rules.md for the detailed rules.")
        lines.append("")
    return "\n".join(lines)


def make_thin_skill_md(name: str) -> str:
    return (
        "---\n"
        f"name: {name}\n"
        "description: Use this skill for something.\n"
        "---\n\n"
        f"# {name}\n\n"
        "Do the thing.\n"
    )


VERIFIER_OK = (
    "from __future__ import annotations\n"
    "\n"
    "import json\n"
    "\n"
    "from check_helpers import helper_value\n"
    "\n"
    "\n"
    "def main() -> int:\n"
    "    print(json.dumps({\"ok\": helper_value}))\n"
    "    return 0\n"
)

CHECK_HELPERS = "helper_value = \"enabled\"\n"


def write_skill(
    root: Path,
    domain: str,
    name: str,
    *,
    refs: bool = False,
    scripts: Optional[Dict[str, str]] = None,
    fixtures: bool = False,
    thin: bool = False,
    cite_script: bool = False,
    cite_ref: bool = False,
) -> Path:
    skill_dir = root / "skills" / domain / name
    skill_dir.mkdir(parents=True, exist_ok=True)
    if thin:
        text = make_thin_skill_md(name)
    else:
        text = make_skill_md(name, cite_script=cite_script, cite_ref=cite_ref)
    (skill_dir / "SKILL.md").write_text(text, encoding="utf-8", newline="\n")
    if refs:
        refs_dir = skill_dir / "references"
        refs_dir.mkdir(parents=True, exist_ok=True)
        (refs_dir / "playbook-rules.md").write_text(
            "# Playbook Rules\n\nDeterministic rules for the check.\n", encoding="utf-8", newline="\n"
        )
    if scripts:
        scripts_dir = skill_dir / "scripts"
        scripts_dir.mkdir(parents=True, exist_ok=True)
        for filename, content in scripts.items():
            (scripts_dir / filename).write_text(content, encoding="utf-8", newline="\n")
    if fixtures:
        fixtures_dir = skill_dir / "fixtures"
        fixtures_dir.mkdir(parents=True, exist_ok=True)
        (fixtures_dir / "trigger-suite.json").write_text(
            json.dumps(make_trigger_suite(name), indent=2), encoding="utf-8", newline="\n"
        )
        (fixtures_dir / "eval-suite.json").write_text(
            json.dumps(make_eval_suite(), indent=2), encoding="utf-8", newline="\n"
        )
    return skill_dir


def severities(findings: Sequence[Any]) -> List[str]:
    return [finding.severity for finding in findings]


def blockers(findings: Sequence[Any]) -> List[Any]:
    return [finding for finding in findings if finding.severity.startswith("[BLOCKER")]


def run_cli(args: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(LINT_SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )


class ComputeDepthTierTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def tier_skill(
        self,
        name: str,
        *,
        scripts: Sequence[str] = (),
        refs: bool = False,
        fixtures: bool = False,
    ) -> Path:
        skill_dir = self.root / "skills" / "writing" / name
        skill_dir.mkdir(parents=True, exist_ok=True)
        (skill_dir / "SKILL.md").write_text(f"# {name}\n", encoding="utf-8", newline="\n")
        if scripts:
            scripts_dir = skill_dir / "scripts"
            scripts_dir.mkdir(parents=True, exist_ok=True)
            for filename in scripts:
                (scripts_dir / filename).write_text("# ok\n", encoding="utf-8", newline="\n")
        if refs:
            refs_dir = skill_dir / "references"
            refs_dir.mkdir(parents=True, exist_ok=True)
            (refs_dir / "playbook-rules.md").write_text("# Rules\n", encoding="utf-8", newline="\n")
        if fixtures:
            fixtures_dir = skill_dir / "fixtures"
            fixtures_dir.mkdir(parents=True, exist_ok=True)
            (fixtures_dir / "trigger-suite.json").write_text("{}\n", encoding="utf-8", newline="\n")
            (fixtures_dir / "eval-suite.json").write_text("{}\n", encoding="utf-8", newline="\n")
        return skill_dir

    def test_domain_constants(self) -> None:
        self.assertEqual(lint_skill.TECHNICAL_DOMAINS, {"code", "security", "ops", "data", "design", "core"})
        self.assertEqual(lint_skill.JUDGMENT_DOMAINS, {"writing", "research", "arts"})

    def test_prompt_only_empty_skill(self) -> None:
        skill_dir = self.tier_skill("bare-prompt-skill")
        self.assertEqual(lint_skill.compute_depth_tier(skill_dir), "prompt-only")

    def test_prompt_only_missing_fixtures(self) -> None:
        skill_dir = self.tier_skill("no-fixtures-skill", scripts=("verifier.py",), refs=True)
        self.assertEqual(lint_skill.compute_depth_tier(skill_dir), "prompt-only")

    def test_playbook_scripts_only_without_references(self) -> None:
        skill_dir = self.tier_skill("script-only-skill", scripts=("verifier.py",), fixtures=True)
        self.assertEqual(lint_skill.compute_depth_tier(skill_dir), "playbook")

    def test_playbook_references_only_with_fixtures(self) -> None:
        skill_dir = self.tier_skill("reference-only-skill", refs=True, fixtures=True)
        self.assertEqual(lint_skill.compute_depth_tier(skill_dir), "playbook")

    def test_verifier_backed_full_skill(self) -> None:
        skill_dir = self.tier_skill(
            "full-verifier-skill", scripts=("verifier.py",), refs=True, fixtures=True
        )
        self.assertEqual(lint_skill.compute_depth_tier(skill_dir), "verifier-backed")

    def test_test_and_private_scripts_do_not_count_as_verifier(self) -> None:
        skill_dir = self.tier_skill(
            "test-scripts-skill",
            scripts=("test_verifier.py", "_helpers.py"),
            refs=True,
            fixtures=True,
        )
        self.assertEqual(lint_skill.compute_depth_tier(skill_dir), "playbook")


class StrictQualityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_strict_rejects_thin_skill_only_skill(self) -> None:
        skill_dir = write_skill(self.root, "writing", "thin-prompt-skill", thin=True)
        findings = lint_skill.lint_skill_dir(skill_dir, strict_quality=True)
        found = severities(findings)
        self.assertIn("[BLOCKER-EVAL]", found)
        self.assertIn("[BLOCKER-DEPTH]", found)
        self.assertTrue(blockers(findings))

    def test_strict_rejects_technical_domain_without_scripts(self) -> None:
        skill_dir = write_skill(
            self.root,
            "code",
            "deterministic-cache-checker",
            refs=True,
            fixtures=True,
            cite_ref=True,
        )
        self.assertEqual(lint_skill.compute_depth_tier(skill_dir), "playbook")
        findings = lint_skill.lint_skill_dir(skill_dir, strict_quality=True)
        self.assertIn("[BLOCKER-DEPTH]", severities(findings))

    def test_strict_allows_writing_playbook_without_scripts(self) -> None:
        skill_dir = write_skill(
            self.root,
            "writing",
            "prose-clarity-auditor",
            refs=True,
            fixtures=True,
            cite_ref=True,
        )
        self.assertEqual(lint_skill.compute_depth_tier(skill_dir), "playbook")
        findings = lint_skill.lint_skill_dir(skill_dir, strict_quality=True)
        self.assertEqual(blockers(findings), [], [finding.message for finding in findings])

    def test_strict_rejects_broken_python_syntax(self) -> None:
        skill_dir = write_skill(
            self.root,
            "code",
            "deterministic-cache-checker",
            refs=True,
            scripts={"verifier.py": "def broken(:\n    pass\n"},
            fixtures=True,
            cite_script=True,
            cite_ref=True,
        )
        findings = lint_skill.lint_skill_dir(skill_dir, strict_quality=True)
        self.assertIn("[BLOCKER-SCRIPT]", severities(findings))

    def test_strict_rejects_non_stdlib_import(self) -> None:
        skill_dir = write_skill(
            self.root,
            "code",
            "deterministic-cache-checker",
            refs=True,
            scripts={"verifier.py": "import numpy\n\n\ndef main() -> int:\n    return 0\n"},
            fixtures=True,
            cite_script=True,
            cite_ref=True,
        )
        findings = lint_skill.lint_skill_dir(skill_dir, strict_quality=True)
        self.assertIn("[BLOCKER-SCRIPT]", severities(findings))
        self.assertTrue(any("numpy" in finding.message for finding in findings))

    def test_strict_passes_full_verifier_backed_fixture(self) -> None:
        # Stdlib (json), __future__, and local sibling (check_helpers) imports must pass.
        skill_dir = write_skill(
            self.root,
            "code",
            "deterministic-cache-checker",
            refs=True,
            scripts={"verifier.py": VERIFIER_OK, "check_helpers.py": CHECK_HELPERS},
            fixtures=True,
            cite_script=True,
            cite_ref=True,
        )
        self.assertEqual(lint_skill.compute_depth_tier(skill_dir), "verifier-backed")
        findings = lint_skill.lint_skill_dir(skill_dir, strict_quality=True)
        self.assertEqual(blockers(findings), [], [finding.message for finding in findings])

    def test_strict_passes_agnostic_skill_authoring(self) -> None:
        self.assertTrue(AGNOSTIC_SKILL.is_dir(), f"canonical skill missing: {AGNOSTIC_SKILL}")
        self.assertEqual(lint_skill.compute_depth_tier(AGNOSTIC_SKILL), "verifier-backed")
        findings = lint_skill.lint_skill_dir(AGNOSTIC_SKILL, strict_quality=True)
        self.assertEqual(blockers(findings), [], [finding.message for finding in findings])

    def test_default_mode_backward_compatible_prompt_only(self) -> None:
        skill_dir = write_skill(self.root, "writing", "grandfathered-prompt-skill")
        self.assertEqual(lint_skill.compute_depth_tier(skill_dir), "prompt-only")

        findings = lint_skill.lint_skill_dir(skill_dir)
        self.assertEqual(blockers(findings), [], [finding.message for finding in findings])

        result = run_cli([str(skill_dir), "--format", "json"])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["depth_tier"], "prompt-only")
        self.assertEqual(payload["status"], "PASS")

        text_result = run_cli([str(skill_dir)])
        self.assertEqual(text_result.returncode, 0, text_result.stdout + text_result.stderr)
        self.assertIn("depth_tier=prompt-only", text_result.stdout)

    def test_cli_strict_quality_flag_rejects_thin_skill(self) -> None:
        skill_dir = write_skill(self.root, "writing", "thin-prompt-skill", thin=True)
        result = run_cli([str(skill_dir), "--strict-quality", "--format", "json"])
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["depth_tier"], "prompt-only")
        self.assertIn("[BLOCKER-EVAL]", [finding["severity"] for finding in payload["findings"]])
        self.assertIn("[BLOCKER-DEPTH]", [finding["severity"] for finding in payload["findings"]])


class StrictEvalCompositionTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_strict_rejects_eval_without_holdout_tasks(self) -> None:
        skill_dir = write_skill(
            self.root,
            "writing",
            "prose-clarity-auditor",
            refs=True,
            fixtures=True,
            cite_ref=True,
        )
        eval_path = skill_dir / "fixtures" / "eval-suite.json"
        data = json.loads(eval_path.read_text(encoding="utf-8"))
        data["tasks"] = [task for task in data["tasks"] if task["kind"] != "holdout"]
        eval_path.write_text(json.dumps(data, indent=2), encoding="utf-8", newline="\n")
        findings = lint_skill.lint_skill_dir(skill_dir, strict_quality=True)
        self.assertIn("[BLOCKER-EVAL]", severities(findings))

    def test_strict_rejects_trigger_without_validation_split(self) -> None:
        skill_dir = write_skill(
            self.root,
            "writing",
            "prose-clarity-auditor",
            refs=True,
            fixtures=True,
            cite_ref=True,
        )
        trig_path = skill_dir / "fixtures" / "trigger-suite.json"
        data = json.loads(trig_path.read_text(encoding="utf-8"))
        del data["validation"]
        trig_path.write_text(json.dumps(data, indent=2), encoding="utf-8", newline="\n")
        findings = lint_skill.lint_skill_dir(skill_dir, strict_quality=True)
        self.assertIn("[BLOCKER-EVAL]", severities(findings))


if __name__ == "__main__":
    unittest.main(verbosity=2)
