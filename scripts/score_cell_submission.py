#!/usr/bin/env python3
"""Deterministically score a community empirical-cell submission against repo fixtures.

Offline Python 3.10+ stdlib only. Verifies SHA-256 parity, zero oracle leakage,
unshuffles SHA-seeded validation triggers, scores no_skill vs with_skill trials,
optionally records the scored cell under skills/<domain>/<name>/empirical-cells/,
and promotes to promotion-receipt.json once a full 2x2 matrix passes all gates.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
FRONTIER_TIERS = {"frontier", "flagship"}
SMALL_TIERS = {"small", "quantized"}
VALID_EFFORTS = {"none", "low", "medium", "high", "xhigh", "default", "unknown"}
MIN_K = 3
MIN_REGRESSION = 0.95
MIN_TRIGGER_PR = 0.90
MAX_TOKEN_RATIO = 2.0


def check_assertion(text: str, assertion: Dict[str, Any]) -> bool:
    atype = str(assertion.get("type") or "")
    val = assertion.get("value")
    if atype == "contains":
        return str(val) in text
    if atype == "contains_ci":
        return str(val).lower() in text.lower()
    if atype == "not_contains":
        return str(val) not in text
    if atype == "not_contains_ci":
        return str(val).lower() not in text.lower()
    if atype == "regex":
        return re.search(str(val), text) is not None
    if atype == "not_regex":
        return re.search(str(val), text) is None
    if atype == "min_words":
        return len(text.split()) >= int(val)
    raise ValueError(f"Unsupported assertion type: {atype!r}")


def score_trial(responses: Dict[str, Any], tasks: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], List[str]]:
    total_assertions = 0
    passed_assertions = 0
    task_all_pass: Dict[str, bool] = {}
    reg_total = 0
    reg_passed = 0
    total_chars = 0
    leakage_hits: List[str] = []

    for task in tasks:
        if task.get("subjective"):
            continue
        tid = str(task["id"])
        prompt_text = str(task.get("prompt") or "")
        txt = str(responses.get(tid, "") or "")
        total_chars += len(txt)
        for marker in task.get("leakage_markers", []) or []:
            ms = str(marker or "").strip()
            if ms and ms not in prompt_text and ms in txt:
                leakage_hits.append(f"{tid}:{ms}")
        ok_all = True
        for a in task.get("assertions", []):
            total_assertions += 1
            if check_assertion(txt, a):
                passed_assertions += 1
            else:
                ok_all = False
        task_all_pass[tid] = ok_all
        if str(task.get("kind") or "").lower() == "regression":
            reg_total += 1
            if ok_all:
                reg_passed += 1

    return (
        {
            "assertion_rate": passed_assertions / total_assertions if total_assertions else 0.0,
            "task_all_pass": task_all_pass,
            "reg_rate": reg_passed / reg_total if reg_total else 1.0,
            "chars": total_chars,
        },
        leakage_hits,
    )


def score_shuffled_triggers(
    decisions: Dict[str, Any],
    trig_suite: Dict[str, Any],
    skill_md_sha256: str,
) -> Tuple[float, float, int]:
    val = trig_suite.get("validation", {})
    pos_set = {str(x).strip() for x in val.get("positives", []) if str(x).strip()}
    val_items: List[str] = []
    for bucket in ("positives", "near_miss_negatives", "sibling_distractors"):
        for item in val.get(bucket, []) or []:
            s = str(item or "").strip()
            if s:
                val_items.append(s)

    rng = random.Random(int(skill_md_sha256[:16], 16))
    shuffled = list(val_items)
    rng.shuffle(shuffled)

    tp = fp = fn = 0
    for idx, prompt_text in enumerate(shuffled, start=1):
        tid = f"T{idx}"
        pred = bool(decisions.get(tid, False))
        truth = prompt_text in pos_set
        if truth and pred:
            tp += 1
        elif truth and not pred:
            fn += 1
        elif not truth and pred:
            fp += 1

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    return round(precision, 4), round(recall, 4), len(shuffled)


def slug_part(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", raw.strip().lower()).strip("-") or "unknown"


def score_submission(submission: Dict[str, Any], repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    errors: List[str] = []
    skill_id = str(submission.get("skill_id") or "").strip()
    if "/" not in skill_id:
        return {"status": "FAIL", "errors": ["Invalid skill_id"]}

    skill_dir = repo_root / "skills" / skill_id
    skill_md = skill_dir / "SKILL.md"
    eval_path = skill_dir / "fixtures" / "eval-suite.json"
    trig_path = skill_dir / "fixtures" / "trigger-suite.json"
    if not (skill_md.is_file() and eval_path.is_file() and trig_path.is_file()):
        return {"status": "FAIL", "errors": [f"Skill or fixtures missing for {skill_id}"]}

    live_sha = hashlib.sha256(skill_md.read_bytes()).hexdigest()
    sub_sha = str(submission.get("skill_md_sha256") or "").strip().lower()
    if sub_sha != live_sha:
        errors.append(f"skill_md_sha256 mismatch: submitted {sub_sha}, live {live_sha}")

    harness = str(submission.get("harness") or "").strip()
    model = str(submission.get("model") or "").strip()
    tier = str(submission.get("model_tier") or "").strip().lower()
    effort = str(submission.get("reasoning_effort") or "default").strip().lower()
    contributor = submission.get("contributor")
    contributor_clean = str(contributor).strip() if isinstance(contributor, str) and contributor.strip() else None

    if not harness or "mock" in harness.lower():
        errors.append("Invalid or mock harness")
    if not model or "mock" in model.lower():
        errors.append("Invalid or mock model")
    if tier not in (FRONTIER_TIERS | SMALL_TIERS):
        errors.append(f"Invalid model_tier: {tier!r}")
    if effort not in VALID_EFFORTS:
        errors.append(f"Invalid reasoning_effort: {effort!r}")

    no_trials_raw = submission.get("no_skill_trials")
    with_trials_raw = submission.get("with_skill_trials")
    if not isinstance(no_trials_raw, list) or len(no_trials_raw) < MIN_K:
        errors.append(f"no_skill_trials requires at least {MIN_K} trials")
    if not isinstance(with_trials_raw, list) or len(with_trials_raw) < MIN_K:
        errors.append(f"with_skill_trials requires at least {MIN_K} trials")

    if errors:
        return {"status": "FAIL", "errors": errors}

    eval_suite = json.loads(eval_path.read_text(encoding="utf-8"))
    trig_suite = json.loads(trig_path.read_text(encoding="utf-8"))
    tasks = eval_suite.get("tasks", [])
    scored_tasks = [t for t in tasks if not t.get("subjective")]

    no_scores = []
    with_scores = []
    leakage: List[str] = []
    for tr in no_trials_raw:
        s, lk = score_trial(tr, tasks)
        no_scores.append(s)
        leakage.extend(lk)
    for tr in with_trials_raw:
        s, lk = score_trial(tr, tasks)
        with_scores.append(s)
        leakage.extend(lk)

    if leakage:
        errors.append(f"Oracle leakage markers detected in submission: {sorted(set(leakage))}")

    k = len(with_scores)
    no_avg = round(sum(x["assertion_rate"] for x in no_scores) / len(no_scores), 4)
    with_avg = round(sum(x["assertion_rate"] for x in with_scores) / k, 4)
    delta = round(with_avg - no_avg, 4)
    all_k = sum(
        1 for task in scored_tasks if all(tr["task_all_pass"].get(task["id"], False) for tr in with_scores)
    )
    pass_k = round(all_k / len(scored_tasks), 4) if scored_tasks else 0.0
    reg_avg = round(sum(x["reg_rate"] for x in with_scores) / k, 4)
    avg_no_chars = sum(x["chars"] for x in no_scores) / len(no_scores)
    avg_with_chars = sum(x["chars"] for x in with_scores) / k
    tok_ratio = round(avg_with_chars / max(1.0, avg_no_chars), 2)

    trig_p, trig_r, trig_count = score_shuffled_triggers(
        submission.get("trigger_val") or {},
        trig_suite,
        live_sha,
    )

    if delta <= 0:
        errors.append(f"discrim_delta <= 0 ({delta})")
    if reg_avg < MIN_REGRESSION:
        errors.append(f"regression {reg_avg} < {MIN_REGRESSION}")
    if tok_ratio > MAX_TOKEN_RATIO:
        errors.append(f"token_ratio {tok_ratio} > {MAX_TOKEN_RATIO}")
    if trig_p < MIN_TRIGGER_PR or trig_r < MIN_TRIGGER_PR:
        errors.append(f"validation trigger P/R {trig_p:.2f}/{trig_r:.2f} < {MIN_TRIGGER_PR:.2f}")

    cell_pass = len(errors) == 0
    scored_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cell = {
        "stack": f"{harness} / {model}",
        "harness": harness,
        "model": model,
        "model_tier": tier,
        "reasoning_effort": effort,
        "contributor": contributor_clean,
        "run_at": str(submission.get("submitted_at") or scored_at),
        "k": k,
        "no_skill": no_avg,
        "with_skill": with_avg,
        "discrim_delta": delta,
        "pass_k": pass_k,
        "token_ratio": tok_ratio,
        "val_trigger_precision": trig_p,
        "val_trigger_recall": trig_r,
        "val_trigger_pr": f"{trig_p:.2f}/{trig_r:.2f}",
        "regression": reg_avg,
        "blind_ab": None,
        "status": "PASS" if cell_pass else "FAIL",
    }

    return {
        "schema_version": "1.0.0",
        "skill_id": skill_id,
        "skill_md_sha256": live_sha,
        "scored_at": scored_at,
        "mock": False,
        "trigger_count": trig_count,
        "status": "PASS" if cell_pass else "FAIL",
        "errors": errors,
        "cell": cell,
    }


def try_promote_skill(skill_dir: Path, skill_id: str, live_sha: str) -> Optional[Dict[str, Any]]:
    cells_dir = skill_dir / "empirical-cells"
    if not cells_dir.is_dir():
        return None
    cells: List[Dict[str, Any]] = []
    seen = set()
    for p in sorted(cells_dir.glob("*.json")):
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if doc.get("skill_md_sha256") != live_sha or doc.get("status") != "PASS":
            continue
        cell = doc.get("cell")
        if not isinstance(cell, dict) or cell.get("status") != "PASS":
            continue
        key = (
            str(cell.get("harness", "")).lower(),
            str(cell.get("model", "")).lower(),
            str(cell.get("reasoning_effort", "default")).lower(),
        )
        if key not in seen:
            seen.add(key)
            cells.append(cell)

    harnesses = sorted({c["harness"] for c in cells})
    models = {c["model"] for c in cells}
    has_frontier = any(c["model_tier"] in FRONTIER_TIERS for c in cells)
    has_small = any(c["model_tier"] in SMALL_TIERS for c in cells)
    if len(cells) < 4 or len(harnesses) < 2 or len(models) < 2 or not (has_frontier and has_small):
        return None

    return {
        "schema_version": "1.0.0",
        "skill_id": skill_id,
        "skill_md_sha256": live_sha,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "decision": "APPROVE",
        "mock": False,
        "k": min(int(c["k"]) for c in cells),
        "delta_discriminating": round(sum(float(c["discrim_delta"]) for c in cells) / len(cells), 4),
        "pass_k": round(sum(float(c["pass_k"]) for c in cells) / len(cells), 4),
        "token_ratio_ceiling": MAX_TOKEN_RATIO,
        "harnesses": harnesses,
        "matrix": cells,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministically score a community empirical cell submission against repo fixtures."
    )
    parser.add_argument("submission", help="Path to empirical-cell-submission.json")
    parser.add_argument("--write-cell", action="store_true", help="Write passing scored cell to skills/<id>/empirical-cells/")
    parser.add_argument("--promote", action="store_true", help="Write promotion-receipt.json if >=4 cells complete a 2x2 matrix")
    parser.add_argument("--dry-run", action="store_true", help="Score without writing files")
    args = parser.parse_args(argv)

    sub_path = Path(args.submission)
    if not sub_path.is_file():
        print(json.dumps({"status": "ERROR", "error": f"Submission file not found: {sub_path}"}, indent=2))
        return 1

    submission = json.loads(sub_path.read_text(encoding="utf-8"))
    result = score_submission(submission)

    if result["status"] == "PASS" and args.write_cell and not args.dry_run:
        skill_dir = REPO_ROOT / "skills" / result["skill_id"]
        cells_dir = skill_dir / "empirical-cells"
        cells_dir.mkdir(parents=True, exist_ok=True)
        c = result["cell"]
        fname = f"{slug_part(c['harness'])}__{slug_part(c['model'])}__{slug_part(c['reasoning_effort'])}.json"
        out_path = cells_dir / fname
        out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        result["written_cell_path"] = str(out_path.relative_to(REPO_ROOT).as_posix())

        if args.promote:
            receipt = try_promote_skill(skill_dir, result["skill_id"], result["skill_md_sha256"])
            if receipt is not None:
                rec_path = skill_dir / "promotion-receipt.json"
                rec_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")
                result["promoted_receipt_path"] = str(rec_path.relative_to(REPO_ROOT).as_posix())

    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
