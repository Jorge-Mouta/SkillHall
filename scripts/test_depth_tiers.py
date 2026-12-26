#!/usr/bin/env python3
"""Unit tests for Quality-First v2.4 depth tiers and honest quality badges.

Stdlib only. Run: python scripts/test_depth_tiers.py
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_catalog  # noqa: E402
import build_site  # noqa: E402


def make_skill(
    root: Path,
    *,
    verifier: bool = False,
    test_only_verifier: bool = False,
    references: bool = False,
    fixtures: bool = False,
) -> Path:
    skill = root / "sample-skill"
    if verifier:
        scripts = skill / "scripts"
        scripts.mkdir(parents=True, exist_ok=True)
        (scripts / "verify_skill.py").write_text("# verifier\n", encoding="utf-8")
    if test_only_verifier:
        scripts = skill / "scripts"
        scripts.mkdir(parents=True, exist_ok=True)
        (scripts / "test_verify.py").write_text("# test only\n", encoding="utf-8")
        (scripts / "_private.py").write_text("# private\n", encoding="utf-8")
    if references:
        refs = skill / "references"
        refs.mkdir(parents=True, exist_ok=True)
        (refs / "guide.md").write_text("# Guide\n", encoding="utf-8")
    if fixtures:
        fx = skill / "fixtures"
        fx.mkdir(parents=True, exist_ok=True)
        (fx / "trigger-suite.json").write_text("{}\n", encoding="utf-8")
        (fx / "eval-suite.json").write_text("{}\n", encoding="utf-8")
    skill.mkdir(parents=True, exist_ok=True)
    return skill


class ComputeDepthTierTests(unittest.TestCase):
    def test_verifier_backed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(Path(tmp), verifier=True, references=True, fixtures=True)
            self.assertEqual(build_catalog.compute_depth_tier(skill), "verifier-backed")
            self.assertEqual(build_site.compute_depth_tier(skill), "verifier-backed")

    def test_playbook_with_references_and_fixtures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(Path(tmp), references=True, fixtures=True)
            self.assertEqual(build_catalog.compute_depth_tier(skill), "playbook")

    def test_playbook_with_verifier_and_fixtures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(Path(tmp), verifier=True, fixtures=True)
            self.assertEqual(build_catalog.compute_depth_tier(skill), "playbook")

    def test_prompt_only_without_fixtures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(Path(tmp), verifier=True, references=True)
            self.assertEqual(build_catalog.compute_depth_tier(skill), "prompt-only")

    def test_prompt_only_bare_skill(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(Path(tmp))
            self.assertEqual(build_catalog.compute_depth_tier(skill), "prompt-only")

    def test_test_and_private_scripts_do_not_count_as_verifier(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(
                Path(tmp), test_only_verifier=True, references=True, fixtures=True
            )
            self.assertEqual(build_catalog.compute_depth_tier(skill), "playbook")

    def test_boolean_triple_form(self) -> None:
        self.assertEqual(build_catalog.compute_depth_tier(True, True, True), "verifier-backed")
        self.assertEqual(build_catalog.compute_depth_tier(False, True, True), "playbook")
        self.assertEqual(build_catalog.compute_depth_tier(True, False, True), "playbook")
        self.assertEqual(build_catalog.compute_depth_tier(True, True, False), "prompt-only")
        self.assertEqual(build_catalog.compute_depth_tier(False, False, False), "prompt-only")


class ComputeQualityBadgeTests(unittest.TestCase):
    def test_all_five_outcomes(self) -> None:
        cases = [
            # (verification_tier, depth_tier, lint_status, status, badge, key, rank)
            ("VERIFIED_2X2", "verifier-backed", "PASS", "VERIFIED", "2\u00d72 Verified", "verified-2x2", 3),
            ("LAYER1_ONLY", "verifier-backed", "PASS", "VERIFIED", "Verifier-Backed", "verifier-backed", 2),
            ("LAYER1_ONLY", "playbook", "PASS", "VERIFIED", "Playbook", "playbook", 1),
            ("LAYER1_ONLY", "prompt-only", "PASS", "VERIFIED", "Lint-Pass", "lint-pass", 0),
            ("LAYER1_ONLY", "verifier-backed", "PASS", "DRAFT", "Draft", "draft", -1),
            ("LAYER1_ONLY", "verifier-backed", "FAIL", "VERIFIED", "Draft", "draft", -1),
            ("VERIFIED_2X2", "verifier-backed", "FAIL", "VERIFIED", "Draft", "draft", -1),
        ]
        for vt, dt, ls, st, badge, key, rank in cases:
            with self.subTest(verification_tier=vt, depth_tier=dt, lint_status=ls, status=st):
                result = build_catalog.compute_quality_badge(vt, dt, ls, st)
                self.assertEqual(result["quality_badge"], badge)
                self.assertEqual(result["quality_badge_key"], key)
                self.assertEqual(result["quality_rank"], rank)
                mirrored = build_site.compute_quality_badge(vt, dt, ls, st)
                self.assertEqual(mirrored, result)

    def test_prompt_only_never_gets_verified_badge(self) -> None:
        result = build_catalog.compute_quality_badge(
            "LAYER1_ONLY", "prompt-only", "PASS", "VERIFIED"
        )
        self.assertEqual(result["quality_badge"], "Lint-Pass")
        self.assertNotEqual(result["quality_badge"], "Verified")
        self.assertNotIn("Verified", result["quality_badge"])


class StatusFromFrontmatterTests(unittest.TestCase):
    def test_draft_not_upgraded_on_lint_pass(self) -> None:
        fm = {"metadata": {"status": "DRAFT"}}
        self.assertEqual(build_site._status_from_frontmatter(fm, lint_status="PASS"), "DRAFT")
        self.assertEqual(build_catalog._status_from_frontmatter(fm, lint_status="PASS"), "DRAFT")

    def test_mock_verified_not_upgraded_on_lint_pass(self) -> None:
        fm = {"metadata": {"status": "MOCK-VERIFIED"}}
        result = build_site._status_from_frontmatter(fm, lint_status="PASS")
        self.assertNotEqual(result, "VERIFIED")
        self.assertEqual(result, "MOCK-VERIFIED")


class DepthSummaryTests(unittest.TestCase):
    def test_depth_summary_counts(self) -> None:
        entries = [
            {"depth_tier": "verifier-backed", "verification_tier": "VERIFIED_2X2"},
            {"depth_tier": "verifier-backed", "verification_tier": "LAYER1_ONLY"},
            {"depth_tier": "playbook", "verification_tier": "LAYER1_ONLY"},
            {"depth_tier": "prompt-only", "verification_tier": "LAYER1_ONLY"},
        ]
        summary = build_catalog.compute_depth_summary(entries)
        self.assertEqual(
            summary,
            {"verifier_backed": 2, "playbook": 1, "prompt_only": 1, "verified_2x2": 1},
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
