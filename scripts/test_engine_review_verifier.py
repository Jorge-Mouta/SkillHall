"""Run synthetic ledger fixtures against the packaged read-only verifier."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/ops/engine-correctness-review-specialist"


def main():
    cases = json.loads((SKILL / "fixtures/review-cases.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "ledger.json"
        for index, case in enumerate(cases):
            path.write_text(json.dumps(case["input"]), encoding="utf-8")
            initial = path.read_bytes()
            result = subprocess.run(
                [sys.executable, str(SKILL / "scripts/audit_engine_review.py"), "--input", str(path), "--format", "json"],
                capture_output=True, text=True, check=False,
            )
            report = json.loads(result.stdout)
            expected = case["status"]
            assert report["status"] == expected, (index, report)
            assert result.returncode == {"PASS": 0, "WARN": 0, "FAIL": 1, "ERROR": 2}[expected], (index, result)
            if case["kind"]:
                assert case["kind"] in {item["kind"] for item in report["findings"]}, (index, report)
            assert path.read_bytes() == initial
    print(f"{len(cases)} deterministic review-ledger fixture checks passed")


if __name__ == "__main__":
    main()
