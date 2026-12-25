#!/usr/bin/env python3
"""Deterministic verifier tests for concept-space-explorer and socratic-interlocutor.

Runs:
  - verifier-cases.json cases against each skill's checker script (exit codes, JSON status,
    expected error codes, read-only input preservation)
  - missing-file and invalid-UTF-8 I/O error handling (exit code 2, status ERROR)
  - eval-suite.json oracle outputs through both lint_skill.eval_assertion and the
    skill's own structural verifier script (exit 0)
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_catalog  # noqa: E402
import lint_skill  # noqa: E402

PACKAGES = (
    ("concept-space-explorer", "check_fork_map.py"),
    ("socratic-interlocutor", "check_interview_ledger.py"),
)


def run_checker(script: Path, target: Path) -> tuple[int, dict]:
    result = subprocess.run(
        [sys.executable, str(script), str(target), "--format", "json", "--dry-run"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return result.returncode, json.loads(result.stdout)


def verify_package(name: str, script_name: str) -> None:
    package = ROOT / "skills" / "writing" / name
    script = package / "scripts" / script_name
    cases = json.loads((package / "fixtures" / "verifier-cases.json").read_text(encoding="utf-8"))["cases"]
    if len(cases) < 10:
        raise AssertionError(f"{name}: expected at least 10 verifier cases, got {len(cases)}")

    passed = 0
    with tempfile.TemporaryDirectory(prefix="skillhall-dialectic-check-") as temp_dir:
        input_path = Path(temp_dir) / "input.md"
        for case in cases:
            input_path.write_bytes(case["document"].encode("utf-8"))
            original = input_path.read_bytes()
            code, report = run_checker(script, input_path)
            expected = case["expected"]
            expected_code = 0 if expected == "PASS" else 1
            if report["status"] != expected or code != expected_code:
                raise AssertionError(f"{name}/{case['id']}: expected {expected} (exit {expected_code}), got {code}, {report}")
            joined = "\n".join(report.get("errors", []))
            for err_code in case.get("error_codes", []):
                if err_code not in joined:
                    raise AssertionError(f"{name}/{case['id']}: expected error code {err_code!r} in {report['errors']}")
            if input_path.read_bytes() != original:
                raise AssertionError(f"{name}/{case['id']}: checker modified its input file")
            passed += 1

        missing_path = Path(temp_dir) / "does-not-exist.md"
        code, report = run_checker(script, missing_path)
        if code != 2 or report["status"] != "ERROR":
            raise AssertionError(f"{name}: missing file must exit 2 with ERROR, got {code}, {report}")

        input_path.write_bytes(b"\xff\xfeinvalid utf-8")
        code, report = run_checker(script, input_path)
        if code != 2 or report["status"] != "ERROR":
            raise AssertionError(f"{name}: invalid UTF-8 must exit 2 with ERROR, got {code}, {report}")

        # Verify every eval-suite oracle satisfies both its assertions and the structural checker
        eval_suite = json.loads((package / "fixtures" / "eval-suite.json").read_text(encoding="utf-8"))
        for task in eval_suite["tasks"]:
            oracle = task["oracle_output"]
            for a in task["assertions"]:
                if not lint_skill.eval_assertion(oracle, a):
                    raise AssertionError(f"{name} eval {task['id']}: oracle fails assertion {a['id']}")
            input_path.write_text(oracle, encoding="utf-8", newline="\n")
            code, report = run_checker(script, input_path)
            if code != 0 or report["status"] != "PASS":
                raise AssertionError(f"{name} eval {task['id']}: oracle fails structural verifier: {report}")
            passed += 1

    print(f"{name}: {passed} cases/oracles passed (plus 2 error-path checks)")


def verify_exploration_metadata_validation() -> None:
    import copy

    base_pack = {
        "id": "sample-pack",
        "skills": ["writing/a-skill", "writing/b-skill", "writing/c-skill", "writing/d-skill", "writing/e-skill"],
        "exploration": {
            "sources_default": "foils",
            "round_budget": 10,
            "phases": {
                "explore": ["writing/a-skill"],
                "interrogate": ["writing/b-skill"],
            },
        },
    }
    known = {"writing/a-skill", "writing/b-skill", "writing/c-skill", "writing/d-skill", "writing/e-skill"}
    assert build_catalog.validate_exploration_metadata([base_pack], known) == []

    def mutated(fn):
        p = copy.deepcopy(base_pack)
        fn(p)
        return build_catalog.validate_exploration_metadata([p], known)

    assert mutated(lambda p: p["exploration"].update(sources_default="internet")) != []
    assert mutated(lambda p: p["exploration"].update(round_budget=0)) != []
    assert mutated(lambda p: p["exploration"].update(round_budget=True)) != []
    assert mutated(lambda p: p["exploration"]["phases"].pop("explore")) != []
    assert mutated(lambda p: p["exploration"]["phases"].update(unknown_phase=["writing/c-skill"])) != []
    assert mutated(lambda p: p["exploration"]["phases"].pop("interrogate")) != []
    assert mutated(lambda p: p["exploration"]["phases"].update(interrogate=["writing/a-skill"])) != []
    assert mutated(lambda p: p["exploration"]["phases"].update(interrogate=["writing/z-missing"])) != []
    assert mutated(lambda p: p.update(skills=["writing/a-skill"])) != []
    assert build_catalog.validate_exploration_metadata([{"id": "plain", "skills": []}], set()) == []

    for profile in build_catalog.EXPLORATION_PROFILES:
        assert mutated(lambda p, pr=profile: p["exploration"].update(profile=pr)) == []
    assert mutated(lambda p: p["exploration"].update(profile="unknown")) != []
    assert mutated(lambda p: p["exploration"].update(profile=123)) != []
    assert mutated(
        lambda p: p["exploration"]["phases"].update(
            explore=["writing/a-skill", "writing/c-skill", "writing/d-skill"]
        )
    ) == []
    over_cap = mutated(
        lambda p: p["exploration"]["phases"].update(
            explore=["writing/a-skill", "writing/c-skill", "writing/d-skill", "writing/e-skill"]
        )
    )
    assert len(over_cap) == 1 and "at most 3" in over_cap[0], over_cap
    print("exploration metadata validation: 18 positive/negative checks passed")


if __name__ == "__main__":
    for spec in PACKAGES:
        verify_package(*spec)
    verify_exploration_metadata_validation()
