#!/usr/bin/env python3
"""Assemble a deploy-ready static site and pre-baked v1 Agent API for GitHub Pages.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import random
import re
import shlex
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple
from xml.sax.saxutils import escape as xml_escape

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_DIR = REPO_ROOT / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_catalog  # noqa: E402
import lint_skill  # noqa: E402

API_SCHEMA_VERSION = "1.0.0"
DEFAULT_SITE_URL = "https://pipeline-foundry.github.io/SkillHall/"
DEFAULT_REPO_OWNER = "pipeline-foundry"
DEFAULT_SPONSOR_URL = "https://github.com/sponsors/Jorge-Mouta"
DEFAULT_REPO_NAME = "SkillHall"
REPO_URL = f"https://github.com/{DEFAULT_REPO_OWNER}/{DEFAULT_REPO_NAME}"
DEFAULT_ISSUE_TEMPLATE = "skill-proposal.yml"
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
SITE_URL_PLACEHOLDER = "{{SITE_URL}}"
JSONLD_PLACEHOLDER = "<!-- SKILLHALL_JSONLD -->"
NOSCRIPT_PLACEHOLDER = "<!-- SKILLHALL_NOSCRIPT -->"
SITE_NAME = "SkillHall"
SITE_SUBTITLE = "Browse portable AI agent skills by task. Inspect contract checks and sample outputs, then install a skill with a SHA-256 lockfile."
WORKED_EXAMPLE_LINKS = (
    "./skills/code/diff-regression-auditor/",
    "./domains/code/",
    "./packs/production-ship-guard/",
    "./verification.html",
)
SOCIAL_IMAGE_ALT = "SkillHall title beside a heron carrying a folded contract against a persimmon moon."
SECURITY_NOTE = (
    "Verify SKILL.md bytes against skill_md_sha256 or the archive bytes against archive_sha256 before loading; "
    "review the publisher and contract before trusting the instructions."
)
FORBIDDEN_ROOT_PREFIXES = ("/api/", "/catalog.json", "/dist/", "/archives/")
DEPRECATED_SCHEMA_TYPES = frozenset({"FAQPage", "HowTo"})
HTML_ATTR_ROOT_ABS_RE = re.compile(
    r'\b(?:href|src)\s*=\s*["\'](/[^/"\'][^"\']*)["\']',
    re.IGNORECASE,
)
DOMAIN_TITLES: Dict[str, str] = {
    "core": "Core",
    "writing": "Writing",
    "code": "Code",
    "ops": "Ops",
    "research": "Research",
    "data": "Data",
    "security": "Security",
    "design": "Design",
    "arts": "Arts",
}
SPLIT_S_LOGO_SVG = (
    '<svg viewBox="0 0 32 32" width="22" height="22" fill="none">'
    '<path d="M11 4H26L21.5 9.5H12.5L10.5 11.5V13H18L12.5 18.5H8.5L5 15V10L11 4Z" fill="var(--brand)"/>'
    '<path d="M19.5 13.5H23.5L27 17V22L21 28H6L10.5 22.5H19.5L21.5 20.5V19H14L19.5 13.5Z" fill="currentColor"/>'
    "</svg>"
)
THEME_BOOTSTRAP_SCRIPT = (
    "<script>\n"
    "    (function () {\n"
    "      try {\n"
    '        var saved = localStorage.getItem("skillhall-theme");\n'
    '        var prefersLight = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches;\n'
    '        var theme = saved === "light" || saved === "dark" ? saved : (prefersLight ? "light" : "dark");\n'
    '        document.documentElement.setAttribute("data-theme", theme);\n'
    '        var meta = document.querySelector(\'meta[name="theme-color"]\');\n'
    '        if (meta) meta.setAttribute("content", theme === "light" ? "#f1eadb" : "#0d1527");\n'
    "      } catch (e) {\n"
    '        document.documentElement.setAttribute("data-theme", "dark");\n'
    "      }\n"
    "    })();\n"
    "  </script>"
)
EXCLUDED_SITE_FILES = frozenset({"DESIGN.md", "fonts/README.md"})
NEGATIVE_BOUNDARY_RE = re.compile(r"(?i)\b(?:do not use|not for)\b")
JSONLD_SCRIPT_RE = re.compile(
    r'<script\b[^>]*\btype=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
SITEMAP_DIRECTIVE_RE = re.compile(r"(?im)^Sitemap:\s*(\S+)\s*$")
SECONDARY_HTML_PAGES: Tuple[Tuple[str, str, str], ...] = (
    ("verification.html", "0.8", "monthly"),
    ("contribute.html", "0.8", "weekly"),
    ("about.html", "0.7", "monthly"),
)


def normalize_site_url(raw: str) -> str:
    val = str(raw).strip()
    if not val:
        raise ValueError("site_url must not be empty")
    if not re.match(r"^https?://", val, flags=re.IGNORECASE):
        raise ValueError(f"site_url must start with http:// or https://: {raw!r}")
    if not val.endswith("/"):
        val += "/"
    return val


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_text_utf8(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def write_json(path: Path, payload: Any) -> None:
    write_text_utf8(path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def normalize_relative_url(raw: str) -> str:
    val = str(raw).replace("\\", "/").strip()
    while val.startswith("./"):
        val = val[2:]
    if val.startswith("/"):
        raise ValueError(f"Root-absolute URL is forbidden: {raw!r}")
    return val


def is_safe_relative_url(raw: Any) -> bool:
    if not isinstance(raw, str) or not raw:
        return False
    if raw.startswith("/") or "\\" in raw:
        return False
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", raw):
        return False
    parts = raw.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return False
    return True


def slugify_tag(tag: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", tag.lower()).strip("-")


def parse_use_boundaries(description: str) -> Tuple[Optional[str], Optional[str]]:
    if not description:
        return None, None
    match = NEGATIVE_BOUNDARY_RE.search(description)
    if not match:
        return None, None
    left = description[: match.start()].strip().rstrip(" \t\r\n.;:,-\u2013\u2014")
    right = description[match.start() :].strip()
    return (left or None), (right or None)


def is_real_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _contains_mock_marker(obj: Any) -> bool:
    if isinstance(obj, str):
        return "mock" in obj.lower()
    if isinstance(obj, list):
        return any(_contains_mock_marker(item) for item in obj)
    if isinstance(obj, dict):
        for key in ("stack", "harness", "harnesses", "provider", "model", "name", "id", "runner"):
            if key in obj and _contains_mock_marker(obj[key]):
                return True
        if obj.get("mock") is True:
            return True
    return False


GATE7_FRONTIER_TIERS = {"frontier", "flagship"}
GATE7_SMALL_TIERS = {"small", "quantized"}
GATE7_MIN_K = 3
GATE7_MIN_REGRESSION = 0.95
GATE7_MIN_TRIGGER_PR = 0.90
GATE7_DEFAULT_TOKEN_RATIO_CEILING = 2.0


def _validate_gate7_matrix(
    receipt: Dict[str, Any],
    skill_md_sha256: str,
) -> Optional[Tuple[List[Dict[str, Any]], float, float, int]]:
    """Enforce full documented Gate 7 2x2 thresholds before awarding VERIFIED_2X2."""
    if receipt.get("decision") != "APPROVE":
        return None
    receipt_sha = receipt.get("skill_md_sha256")
    if not isinstance(receipt_sha, str) or receipt_sha.lower() != skill_md_sha256.lower():
        return None
    if bool(receipt.get("mock")):
        return None

    matrix = receipt.get("matrix")
    harnesses_top = receipt.get("harnesses")
    if not isinstance(matrix, list) or len(matrix) < 4:
        return None
    if _contains_mock_marker(matrix) or _contains_mock_marker(harnesses_top):
        return None

    raw_ceiling = receipt.get("token_ratio_ceiling", GATE7_DEFAULT_TOKEN_RATIO_CEILING)
    token_ceiling = (
        float(raw_ceiling)
        if is_real_number(raw_ceiling) and float(raw_ceiling) > 0
        else GATE7_DEFAULT_TOKEN_RATIO_CEILING
    )

    models: Set[str] = set()
    harnesses: Set[str] = set()
    has_frontier = False
    has_small = False
    cell_deltas: List[float] = []
    cell_pass_ks: List[float] = []
    cell_ks: List[int] = []

    for cell in matrix:
        if not isinstance(cell, dict):
            return None
        if str(cell.get("status", "")).upper() != "PASS":
            return None

        model = str(cell.get("model") or "").strip()
        harness = str(cell.get("harness") or "").strip()
        tier = str(cell.get("model_tier") or "").strip().lower()
        if not model or not harness:
            return None
        models.add(model)
        harnesses.add(harness)
        if tier in GATE7_FRONTIER_TIERS:
            has_frontier = True
        elif tier in GATE7_SMALL_TIERS:
            has_small = True
        else:
            return None

        cell_k = cell.get("k")
        if not isinstance(cell_k, int) or isinstance(cell_k, bool) or cell_k < GATE7_MIN_K:
            return None

        no_skill = cell.get("no_skill")
        with_skill = cell.get("with_skill")
        delta = cell.get("discrim_delta")
        cell_pk = cell.get("pass_k")
        tok_ratio = cell.get("token_ratio")
        reg = cell.get("regression")
        trig_p = cell.get("val_trigger_precision")
        trig_r = cell.get("val_trigger_recall")

        if not (
            is_real_number(no_skill)
            and is_real_number(with_skill)
            and is_real_number(delta)
            and is_real_number(cell_pk)
            and is_real_number(tok_ratio)
            and is_real_number(reg)
            and is_real_number(trig_p)
            and is_real_number(trig_r)
        ):
            return None

        if float(delta) <= 0 or float(with_skill) <= float(no_skill):
            return None
        if abs(float(delta) - (float(with_skill) - float(no_skill))) > 0.001:
            return None
        if not (0.0 <= float(cell_pk) <= 1.0):
            return None
        if float(tok_ratio) <= 0 or float(tok_ratio) > token_ceiling:
            return None
        if float(reg) < GATE7_MIN_REGRESSION:
            return None
        if float(trig_p) < GATE7_MIN_TRIGGER_PR or float(trig_r) < GATE7_MIN_TRIGGER_PR:
            return None

        cell_deltas.append(float(delta))
        cell_pass_ks.append(float(cell_pk))
        cell_ks.append(cell_k)

    if len(models) < 2 or len(harnesses) < 2 or not (has_frontier and has_small):
        return None
    if harnesses_top is not None:
        if not isinstance(harnesses_top, list):
            return None
        declared_harnesses = {str(x).strip() for x in harnesses_top if isinstance(x, str) and str(x).strip()}
        if declared_harnesses != harnesses:
            return None

    raw_delta = receipt.get("delta_discriminating")
    raw_pass_k = receipt.get("pass_k")
    raw_k = receipt.get("k")
    if not (
        is_real_number(raw_delta)
        and float(raw_delta) > 0
        and is_real_number(raw_pass_k)
        and 0.0 <= float(raw_pass_k) <= 1.0
        and isinstance(raw_k, int)
        and not isinstance(raw_k, bool)
        and raw_k >= GATE7_MIN_K
    ):
        return None

    mean_delta = sum(cell_deltas) / len(cell_deltas)
    mean_pass_k = sum(cell_pass_ks) / len(cell_pass_ks)
    min_cell_k = min(cell_ks)
    if abs(float(raw_delta) - mean_delta) > 0.001:
        return None
    if abs(float(raw_pass_k) - mean_pass_k) > 0.001:
        return None
    if int(raw_k) > min_cell_k:
        return None

    return matrix, float(raw_delta), float(raw_pass_k), int(raw_k)


def evaluate_verification(
    skill_dir: Path,
    skill_md_sha256: str,
    policy: Dict[str, Any],
) -> Tuple[Dict[str, Any], Optional[List[Any]]]:
    findings = lint_skill.lint_skill_dir(skill_dir, policy=policy)
    blockers = [f for f in findings if f.severity.startswith("[BLOCKER")]
    lint_status = "PASS" if not blockers else "FAIL"

    tier = "LAYER1_ONLY"
    delta_discriminating: Optional[float] = None
    pass_k: Optional[float] = None
    k_val: Optional[int] = None
    gate7_matrix: Optional[List[Any]] = None

    receipt_path = skill_dir / "promotion-receipt.json"
    if lint_status == "PASS" and receipt_path.is_file():
        try:
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            receipt = None

        if isinstance(receipt, dict):
            validated = _validate_gate7_matrix(receipt, skill_md_sha256)
            if validated is not None:
                gate7_matrix, delta_discriminating, pass_k, k_val = validated
                tier = "VERIFIED_2X2"

    verification = {
        "tier": tier,
        "lint_status": lint_status,
        "delta_discriminating": delta_discriminating,
        "pass_k": pass_k,
        "k": k_val,
    }
    return verification, gate7_matrix


def compute_depth_tier(*args: Any, **kwargs: Any) -> str:
    return build_catalog.compute_depth_tier(*args, **kwargs)


def compute_quality_badge(
    verification_tier: Optional[str] = None,
    depth_tier: Optional[str] = None,
    lint_status: Optional[str] = None,
    status: Optional[str] = None,
) -> Dict[str, Any]:
    return build_catalog.compute_quality_badge(
        verification_tier, depth_tier, lint_status, status
    )


def compute_depth_summary(entries: List[Dict[str, Any]]) -> Dict[str, int]:
    return build_catalog.compute_depth_summary(entries)


def _skill_quality(skill: Dict[str, Any]) -> Dict[str, Any]:
    verification = skill.get("verification") if isinstance(skill.get("verification"), dict) else {}
    verification_tier = skill.get("verification_tier") or verification.get("tier") or "LAYER1_ONLY"
    depth_tier = skill.get("depth_tier") or "prompt-only"
    lint_status = skill.get("lint_status") or verification.get("lint_status")
    status = skill.get("status") or ""
    return compute_quality_badge(verification_tier, depth_tier, lint_status, status)


def _quality_badge_html(skill: Dict[str, Any]) -> str:
    verification = skill.get("verification") if isinstance(skill.get("verification"), dict) else {}
    if not (
        skill.get("quality_badge")
        or skill.get("verification_tier")
        or verification.get("tier")
        or skill.get("lint_status")
        or verification.get("lint_status")
        or skill.get("status")
    ):
        return '<span class="mono-pill">Unknown</span>'
    quality = _skill_quality(skill)
    key = str(quality["quality_badge_key"])
    label = str(quality["quality_badge"])
    return (
        f'<span class="status-pill badge-{html.escape(key, quote=True)}">'
        '<span class="status-dot" aria-hidden="true"></span>'
        f"<span>{html.escape(label)}</span></span>"
    )


def _quality_summary(skills: List[Dict[str, Any]]) -> Tuple[str, str]:
    if not skills:
        return "", ""
    ranks = [
        int(_skill_quality(s).get("quality_rank", -1)) for s in skills
    ]
    total = len(ranks)
    verifier_plus = sum(1 for r in ranks if r >= 2)
    playbook_plus = sum(1 for r in ranks if r >= 1)
    lint_pass = sum(1 for r in ranks if r == 0)
    if verifier_plus == total:
        return "All Verifier-Backed", "verifier-backed"
    if verifier_plus > 0:
        return f"{verifier_plus}/{total} Verifier-Backed", "verifier-backed"
    if playbook_plus == total:
        return "All Playbook", "playbook"
    if playbook_plus > 0:
        return f"{playbook_plus}/{total} Playbook+", "playbook"
    if lint_pass == total:
        return "All Lint-Pass", "lint-pass"
    if lint_pass > 0:
        return f"{lint_pass}/{total} Lint-Pass", "lint-pass"
    return "Draft", "draft"


def _quality_summary_badge_html(skills: List[Dict[str, Any]]) -> str:
    label, key = _quality_summary(skills)
    if not label:
        return ""
    return (
        f'<span class="status-pill badge-{html.escape(key, quote=True)}">'
        '<span class="status-dot" aria-hidden="true"></span>'
        f"<span>{html.escape(label)}</span></span>"
    )


def _normalize_covered_run(cell: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    harness = str(cell.get("harness") or "").strip()
    model = str(cell.get("model") or "").strip()
    tier = str(cell.get("model_tier") or "").strip().lower()
    if not harness or not model or tier not in (GATE7_FRONTIER_TIERS | GATE7_SMALL_TIERS):
        return None
    effort_raw = cell.get("reasoning_effort")
    effort = str(effort_raw).strip().lower() if isinstance(effort_raw, str) and effort_raw.strip() else "default"
    contributor_raw = cell.get("contributor")
    contributor = str(contributor_raw).strip() if isinstance(contributor_raw, str) and contributor_raw.strip() else None
    run_at_raw = cell.get("run_at") or cell.get("scored_at")
    run_at = str(run_at_raw).strip() if isinstance(run_at_raw, str) and run_at_raw.strip() else None
    return {
        "harness": harness,
        "model": model,
        "model_tier": tier,
        "reasoning_effort": effort,
        "k": int(cell.get("k")) if isinstance(cell.get("k"), int) and not isinstance(cell.get("k"), bool) else None,
        "status": str(cell.get("status") or "PASS").upper(),
        "discrim_delta": float(cell["discrim_delta"]) if is_real_number(cell.get("discrim_delta")) else None,
        "pass_k": float(cell["pass_k"]) if is_real_number(cell.get("pass_k")) else None,
        "token_ratio": float(cell["token_ratio"]) if is_real_number(cell.get("token_ratio")) else None,
        "val_trigger_pr": str(cell.get("val_trigger_pr") or "") or None,
        "regression": float(cell["regression"]) if is_real_number(cell.get("regression")) else None,
        "contributor": contributor,
        "run_at": run_at,
    }


def collect_empirical_coverage(
    skill_dir: Path,
    skill_md_sha256: str,
    verification: Dict[str, Any],
    gate7_matrix: Optional[List[Any]],
) -> Dict[str, Any]:
    covered_runs: List[Dict[str, Any]] = []
    seen_keys: Set[Tuple[str, str, str]] = set()

    if isinstance(gate7_matrix, list):
        for cell in gate7_matrix:
            if not isinstance(cell, dict):
                continue
            norm = _normalize_covered_run(cell)
            if norm is None:
                continue
            key = (norm["harness"].lower(), norm["model"].lower(), norm["reasoning_effort"].lower())
            if key not in seen_keys:
                seen_keys.add(key)
                covered_runs.append(norm)

    cells_dir = skill_dir / "empirical-cells"
    if cells_dir.is_dir():
        for cell_path in sorted(cells_dir.glob("*.json")):
            try:
                cell_doc = json.loads(cell_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(cell_doc, dict):
                continue
            c_sha = str(cell_doc.get("skill_md_sha256") or "").strip().lower()
            if c_sha != skill_md_sha256.lower() or bool(cell_doc.get("mock")):
                continue
            if _contains_mock_marker(cell_doc):
                continue
            cell_obj = cell_doc.get("cell") if isinstance(cell_doc.get("cell"), dict) else cell_doc
            if str(cell_obj.get("status") or "").upper() != "PASS":
                continue
            norm = _normalize_covered_run(cell_obj)
            if norm is None:
                continue
            key = (norm["harness"].lower(), norm["model"].lower(), norm["reasoning_effort"].lower())
            if key not in seen_keys:
                seen_keys.add(key)
                covered_runs.append(norm)

    harnesses = sorted({c["harness"] for c in covered_runs})
    models = sorted({c["model"] for c in covered_runs})
    tiers = sorted({c["model_tier"] for c in covered_runs})
    has_frontier = any(c["model_tier"] in GATE7_FRONTIER_TIERS for c in covered_runs)
    has_small = any(c["model_tier"] in GATE7_SMALL_TIERS for c in covered_runs)

    is_2x2 = verification.get("tier") == "VERIFIED_2X2"
    if is_2x2:
        coverage_status = "VERIFIED_2X2"
        missing: List[str] = []
    else:
        coverage_status = "IN_PROGRESS" if covered_runs else "LAYER1_ONLY"
        missing = []
        if not covered_runs:
            missing.extend(["all_4_cells", "two_harnesses", "frontier_or_flagship_tier", "small_or_quantized_tier"])
        else:
            if len(covered_runs) < 4:
                missing.append(f"need_{4 - len(covered_runs)}_more_cells")
            if len(harnesses) < 2:
                missing.append("second_harness")
            if len(models) < 2:
                missing.append("second_model")
            if not has_frontier:
                missing.append("frontier_or_flagship_tier")
            if not has_small:
                missing.append("small_or_quantized_tier")

    return {
        "status": coverage_status,
        "cells_count": len(covered_runs),
        "covered_harnesses": harnesses,
        "covered_models": models,
        "covered_tiers": tiers,
        "covered_runs": covered_runs,
        "missing_requirements": missing,
    }


def build_eval_packet(
    skill_dir: Path,
    api_entry: Dict[str, Any],
    coverage: Dict[str, Any],
    generated_at: str,
) -> Optional[Dict[str, Any]]:
    eval_path = skill_dir / "fixtures" / "eval-suite.json"
    trig_path = skill_dir / "fixtures" / "trigger-suite.json"
    if not eval_path.is_file() or not trig_path.is_file():
        return None
    try:
        ev = json.loads(eval_path.read_text(encoding="utf-8"))
        tr = json.loads(trig_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    raw_tasks = ev.get("tasks") if isinstance(ev, dict) and isinstance(ev.get("tasks"), list) else []
    stripped_tasks: List[Dict[str, Any]] = []
    for task in raw_tasks:
        if not isinstance(task, dict):
            continue
        tid = str(task.get("id") or "").strip()
        prompt = str(task.get("prompt") or "").strip()
        if not tid or not prompt:
            continue
        stripped_tasks.append(
            {
                "id": tid,
                "kind": str(task.get("kind") or "capability").strip().lower(),
                "subjective": bool(task.get("subjective", False)),
                "prompt": prompt,
            }
        )

    val_split = tr.get("validation") if isinstance(tr, dict) and isinstance(tr.get("validation"), dict) else {}
    val_items: List[str] = []
    for bucket in ("positives", "near_miss_negatives", "sibling_distractors"):
        entries = val_split.get(bucket)
        if isinstance(entries, list):
            for item in entries:
                s = str(item or "").strip()
                if s:
                    val_items.append(s)

    if not stripped_tasks or not val_items:
        return None

    sha = str(api_entry["skill_md_sha256"])
    rng = random.Random(int(sha[:16], 16))
    shuffled = list(val_items)
    rng.shuffle(shuffled)
    shuffled_triggers = [
        {"tid": f"T{idx}", "prompt": text}
        for idx, text in enumerate(shuffled, start=1)
    ]

    return {
        "schema_version": API_SCHEMA_VERSION,
        "generated_at": generated_at,
        "note": "Zero-leakage prompts-only benchmark packet. Contains NO oracle_output, NO assertions, and NO trigger truth labels.",
        "skill_id": api_entry["id"],
        "version": api_entry["version"],
        "skill_md_sha256": sha,
        "skill_url": api_entry["skill_url"],
        "manifest_url": api_entry["manifest_url"],
        "verification_status": coverage["status"],
        "already_covered_runs": [
            {
                "harness": r["harness"],
                "model": r["model"],
                "model_tier": r["model_tier"],
                "reasoning_effort": r["reasoning_effort"],
                "status": r["status"],
            }
            for r in coverage["covered_runs"]
        ],
        "missing_requirements": list(coverage["missing_requirements"]),
        "step1_no_skill_tasks": stripped_tasks,
        "step3_validation_triggers_shuffled": shuffled_triggers,
    }


def run_build_catalog(curated_path: Optional[Path] = None) -> None:
    build_catalog.build_catalog(
        REPO_ROOT / "skills",
        REPO_ROOT / "dist",
        dry_run=False,
        curated_path=curated_path,
    )


def copy_tree(
    src: Path,
    dst: Path,
    exclude_rel_paths: Optional[Iterable[str]] = None,
) -> None:
    if not src.exists():
        return
    if src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return
    excluded = {p.replace("\\", "/") for p in (exclude_rel_paths or ())}
    for item in src.rglob("*"):
        if item.is_dir():
            continue
        rel = item.relative_to(src)
        if rel.as_posix() in excluded:
            continue
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, target)


def make_all_skills_zip(skills_root: Path, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for skill_md in sorted(skills_root.glob("*/*/SKILL.md")):
            skill_dir = skill_md.parent
            for item in sorted(skill_dir.rglob("*")):
                if item.is_dir() or "__pycache__" in item.parts or item.suffix == ".pyc":
                    continue
                arcname = f"{skill_dir.name}/{item.relative_to(skill_dir).as_posix()}"
                zf.write(item, arcname)


def make_pack_zip(pack_skills: List[str], skills_root: Path, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()
    entries: List[Tuple[str, Path]] = []
    for sid in sorted(set(pack_skills)):
        if "/" not in sid:
            continue
        domain, name = sid.split("/", 1)
        skill_dir = skills_root / domain / name
        if not skill_dir.is_dir():
            continue
        for item in sorted(skill_dir.rglob("*")):
            if item.is_dir() or "__pycache__" in item.parts or item.suffix == ".pyc":
                continue
            arcname = f"{domain}/{name}/{item.relative_to(skill_dir).as_posix()}"
            entries.append((arcname, item))
    entries.sort(key=lambda pair: pair[0])
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for arcname, item in entries:
            info = zipfile.ZipInfo(filename=arcname, date_time=(2025, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, item.read_bytes())


def list_skill_files(skill_dir: Path) -> List[str]:
    files: List[str] = []
    for item in sorted(skill_dir.rglob("*")):
        if item.is_dir() or "__pycache__" in item.parts or item.suffix == ".pyc":
            continue
        files.append(item.relative_to(skill_dir).as_posix())
    return files


def list_verifier_scripts(skill_dir: Path) -> List[str]:
    scripts_dir = skill_dir / "scripts"
    if not scripts_dir.is_dir():
        return []
    return sorted(
        item.relative_to(skill_dir).as_posix()
        for item in scripts_dir.rglob("*.py")
        if item.is_file() and "__pycache__" not in item.parts
    )


def extract_eval_preview(
    skill_dir: Path,
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    suite_path = skill_dir / "fixtures" / "eval-suite.json"
    if not suite_path.is_file():
        return None, None
    try:
        raw_bytes = suite_path.read_bytes()
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            raw_bytes = raw_bytes[3:]
        data = json.loads(raw_bytes.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None, None
    if not isinstance(data, dict):
        return None, None
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        return None, None

    capability_count = 0
    regression_count = 0
    holdout_count = 0
    total_assertions = 0
    first_cap: Optional[Tuple[Dict[str, Any], str]] = None
    first_reg: Optional[Tuple[Dict[str, Any], str]] = None

    for task in tasks:
        if not isinstance(task, dict):
            continue
        tid = str(task.get("id") or "").strip()
        kind = str(task.get("kind") or "").strip().lower()
        is_holdout = kind == "holdout" or tid.startswith("holdout-")
        is_capability = kind == "capability" or tid.startswith("cap-")
        is_regression = kind == "regression" or tid.startswith("reg-")

        raw_assertions = task.get("assertions")
        assertion_count = len(raw_assertions) if isinstance(raw_assertions, list) else 0
        total_assertions += assertion_count

        if is_holdout:
            holdout_count += 1
            continue
        if is_capability:
            capability_count += 1
        elif is_regression:
            regression_count += 1

        prompt = task.get("prompt")
        output = task.get("oracle_output")
        if (
            isinstance(prompt, str)
            and prompt.strip()
            and isinstance(output, str)
            and output.strip()
        ):
            if is_capability and first_cap is None:
                first_cap = (task, "capability")
            elif is_regression and first_reg is None:
                first_reg = (task, "regression")

    eval_summary: Dict[str, Any] = {
        "capability_count": capability_count,
        "regression_count": regression_count,
        "holdout_count": holdout_count,
        "total_tasks": len(tasks),
        "total_assertions": total_assertions,
    }

    chosen = first_cap or first_reg
    sample_example: Optional[Dict[str, Any]] = None
    if chosen is not None:
        chosen_task, fallback_kind = chosen
        chosen_assertions = chosen_task.get("assertions")
        sample_example = {
            "task_id": str(chosen_task.get("id") or ""),
            "kind": str(chosen_task.get("kind") or fallback_kind),
            "prompt": chosen_task["prompt"],
            "output": chosen_task["oracle_output"],
            "assertion_count": len(chosen_assertions) if isinstance(chosen_assertions, list) else 0,
        }
    return sample_example, eval_summary


def load_domain_descriptions() -> Dict[str, str]:
    domains_path = REPO_ROOT / "spec" / "domains.json"
    if not domains_path.is_file():
        return {}
    try:
        data = json.loads(domains_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    domains = data.get("domains") if isinstance(data, dict) else None
    if not isinstance(domains, dict):
        return {}
    return {str(k): str(v) for k, v in domains.items()}


def load_backlog_items() -> List[Dict[str, Any]]:
    backlog_path = REPO_ROOT / "spec" / "backlog.json"
    if not backlog_path.is_file():
        return []
    try:
        data = json.loads(backlog_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    items = data.get("items", []) if isinstance(data, dict) else []
    return items if isinstance(items, list) else []


def _status_from_frontmatter(fm: Dict[str, Any], lint_status: Optional[str] = None) -> str:
    metadata = fm.get("metadata", {})
    if isinstance(metadata, dict) and metadata.get("status"):
        raw_status = str(metadata["status"]).strip()
        status = raw_status.upper()
        # Honest status: static lint alone never upgrades DRAFT or
        # MOCK-VERIFIED to VERIFIED. Those stay non-verified.
        if status == "DRAFT":
            return "DRAFT"
        if status == "MOCK-VERIFIED":
            return "MOCK-VERIFIED"
        if status == "VERIFIED":
            if lint_status is None:
                return "VERIFIED"
            return "VERIFIED" if lint_status == "PASS" else "UNVERIFIED"
        return raw_status
    return "UNVERIFIED"


def _skill_legacy_metadata(
    skill_dir: Path,
    fm: Dict[str, Any],
    line_count: int,
    lint_status: Optional[str] = None,
    verification_tier: Optional[str] = None,
) -> Dict[str, Any]:
    raw_license = fm.get("license")
    license_val = str(raw_license).strip() if raw_license is not None else ""

    fixtures_dir = skill_dir / "fixtures"
    if fixtures_dir.is_dir():
        fixture_count = sum(
            1
            for item in fixtures_dir.rglob("*")
            if item.is_file() and "__pycache__" not in item.parts and item.suffix != ".pyc"
        )
    else:
        fixture_count = 0

    scripts_dir = skill_dir / "scripts"
    has_scripts = scripts_dir.is_dir() and any(
        item.is_file() and item.suffix == ".py" and "__pycache__" not in item.parts
        for item in scripts_dir.rglob("*")
    )

    refs_dir = skill_dir / "references"
    has_references = refs_dir.is_dir() and any(
        item.is_file() and item.suffix == ".md"
        for item in refs_dir.rglob("*")
    )

    status = _status_from_frontmatter(fm, lint_status=lint_status)
    depth_tier = compute_depth_tier(skill_dir)
    quality = compute_quality_badge(
        verification_tier or "LAYER1_ONLY", depth_tier, lint_status, status
    )

    return {
        "status": status,
        "lint_status": lint_status,
        "verification_tier": verification_tier or "LAYER1_ONLY",
        "depth_tier": depth_tier,
        "quality_badge": quality["quality_badge"],
        "quality_badge_key": quality["quality_badge_key"],
        "quality_rank": quality["quality_rank"],
        "license": license_val,
        "line_count": line_count,
        "fixture_count": fixture_count,
        "has_eval_suite": (fixtures_dir / "eval-suite.json").is_file(),
        "has_trigger_suite": (fixtures_dir / "trigger-suite.json").is_file(),
        "has_scripts": has_scripts,
        "has_references": has_references,
    }


def _runtime_footprint(skill_dir: Path) -> str:
    scripts_dir = skill_dir / "scripts"
    if scripts_dir.is_dir() and any(
        item.is_file() and "__pycache__" not in item.parts and item.suffix != ".pyc"
        for item in scripts_dir.rglob("*")
    ):
        return "Offline / Stdlib"
    return "Prompt-only"


def build_allowed_overlaps_index(
    curated: Dict[str, Any],
    known_ids: Set[str],
) -> Dict[str, List[Dict[str, str]]]:
    pairs_by_skill: Dict[str, Dict[str, str]] = {sid: {} for sid in known_ids}
    raw_allowed = curated.get("allowed_overlaps", []) if isinstance(curated, dict) else []
    if isinstance(raw_allowed, list):
        for entry in raw_allowed:
            if not isinstance(entry, dict):
                continue
            reason = str(entry.get("reason") or "").strip()
            raw_skills = entry.get("skills")
            if not isinstance(raw_skills, list):
                continue
            members: List[str] = []
            seen: Set[str] = set()
            for item in raw_skills:
                if not isinstance(item, str):
                    continue
                sid = item.strip()
                if sid and sid not in seen:
                    seen.add(sid)
                    members.append(sid)
            if len(members) < 2:
                continue
            for idx, id_a in enumerate(members):
                if id_a not in pairs_by_skill:
                    continue
                for id_b in members[idx + 1 :]:
                    if id_b not in pairs_by_skill:
                        continue
                    pairs_by_skill[id_a][id_b] = reason
                    pairs_by_skill[id_b][id_a] = reason
    return {
        sid: [
            {"skill": other, "reason": pairs_by_skill[sid][other]}
            for other in sorted(pairs_by_skill[sid].keys())
        ]
        for sid in sorted(known_ids)
    }


def build_pack_exploration(pack: Dict[str, Any], api_skills_by_id: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    raw = pack.get("exploration")
    if not isinstance(raw, dict) or not isinstance(raw.get("phases"), dict):
        return None
    phases: Dict[str, List[str]] = {}
    unique_skills: List[str] = []
    seen: Set[str] = set()
    for phase in build_catalog.EXPLORATION_PHASE_ORDER:
        ids = raw["phases"].get(phase)
        if not isinstance(ids, list) or not ids:
            continue
        clean_ids = [str(s).strip() for s in ids if isinstance(s, str) and str(s).strip()]
        if not clean_ids:
            continue
        phases[phase] = clean_ids
        for sid in clean_ids:
            if sid not in seen:
                seen.add(sid)
                unique_skills.append(sid)
    if "explore" not in phases or len(phases) < 2:
        return None
    sources_default = str(raw.get("sources_default", "foils")).strip()
    if sources_default not in build_catalog.EXPLORATION_SOURCE_MODES:
        sources_default = "foils"
    profile = str(raw.get("profile") or "dialectic").strip().lower()
    if profile not in EXPLORATION_PROFILE_RULES:
        profile = "dialectic"
    rb_raw = raw.get("round_budget", 10)
    round_budget = rb_raw if isinstance(rb_raw, int) and not isinstance(rb_raw, bool) and 1 <= rb_raw <= 50 else 10
    token_est = sum(
        int(api_skills_by_id[sid]["token_estimate"])
        for sid in unique_skills
        if sid in api_skills_by_id and "token_estimate" in api_skills_by_id[sid]
    )
    return {
        "profile": profile,
        "profile_label": EXPLORATION_PROFILE_RULES[profile]["label"],
        "sources_default": sources_default,
        "round_budget": round_budget,
        "phases": phases,
        "exploration_skill_count": len(unique_skills),
        "exploration_token_estimate": token_est,
        "max_phase_skills": max(len(v) for v in phases.values()),
    }


EXPLORATION_PROFILES = ("dialectic", "discovery", "architecture")

EXPLORATION_SOURCE_RULES = {
    "closed-book": (
        "closed-book - Do not fetch web sources, browse the internet, or cite external literature/authors. "
        "Generate candidate options, angles, and objections strictly from reasoning and the files or notes I supply."
    ),
    "foils": (
        "foils - Do not fetch web sources or cite unverified external quotes. You may introduce rival frameworks, "
        "viewpoints, or failure modes from model knowledge ONLY when explicitly labeled [CANDIDATE-FOIL]. "
        "Never promote a foil into my accepted position or decision unless I explicitly approve it."
    ),
    "web-sourced": (
        "web-sourced - External sources and web research are allowed during exploration input stages via your "
        "browsing/search tools or research skills, with exact source URLs or locators and [EXTERNAL-SOURCE] labels. "
        "Never copy external conclusions into my final positions or specs without my explicit approval, never "
        "fabricate citations, URLs, or data, and tag unverifiable claims explicitly."
    ),
}

EXPLORATION_PROFILE_RULES = {
    "dialectic": {
        "label": "Dialectic",
        "goal": "Map conceptual space, rival positions, and hard cases before converging on a manuscript or thesis.",
        "divergence": (
            "Diverge before converging: map rival positions, distinctions, edge cases, and open questions before "
            "taking a stance or drafting prose. Pause after the explore stage with a [PHASE CHECKPOINT] summary "
            "and wait for my direction."
        ),
        "gate": (
            "Author-adoption gate: keep every position, thesis, or claim sourced from my own answers. Mark rival "
            "views as [CANDIDATE-FOIL], never adopt external or rival conclusions into my manuscript without my "
            "explicit approval, and never draft over open load-bearing questions."
        ),
    },
    "discovery": {
        "label": "Discovery",
        "goal": "Map hypotheses, evidence gaps, and rival explanations before synthesizing findings or locking product/research conclusions.",
        "divergence": (
            "Diverge before converging: enumerate competing hypotheses, counter-evidence, and open evidence gaps "
            "before synthesizing conclusions or recommendations. Pause after the explore stage with a "
            "[PHASE CHECKPOINT] summary and wait for my direction."
        ),
        "gate": (
            "Evidence-separation gate: strictly tag raw participant or source data as [EVIDENCE], inferences as "
            "[HYPOTHESIS], and alternatives as [RIVAL]. Never present unverified inferences as validated "
            "user/market facts, and never lock recommendations over unresolved evidence gaps without my explicit sign-off."
        ),
    },
    "architecture": {
        "label": "Architecture",
        "goal": "Map the design space, constraints, failure modes, and at least two genuine architectural alternatives before locking specs or writing implementation code.",
        "divergence": (
            "Diverge before converging: surface constraints, hidden failure modes, and at least two genuine "
            "competing options with explicit trade-offs before recommending a single design. Pause after the "
            "explore stage with a [PHASE CHECKPOINT] summary and wait for my direction."
        ),
        "gate": (
            "Decision-record gate: require explicit trade-off comparison and my approval on load-bearing "
            "constraints before locking an architecture, design system, or implementation plan. Never start coding "
            "or lock final specs over unresolved trade-offs."
        ),
    },
}


def build_bundle_exploration_prompt(
    pack: Dict[str, Any],
    curated_url: str,
    index_url: str,
    sources_choice: str = "bundle-default",
) -> str:
    pack_id = str(pack.get("id", "")).strip()
    title = str(pack.get("title", "")).strip() or pack_id
    exp = pack.get("exploration") if isinstance(pack.get("exploration"), dict) else {}
    profile = str(exp.get("profile") or "dialectic").strip().lower()
    if profile not in EXPLORATION_PROFILE_RULES:
        profile = "dialectic"
    profile_cfg = EXPLORATION_PROFILE_RULES[profile]
    raw_phases = exp.get("phases") if isinstance(exp.get("phases"), dict) else {}
    ordered_phases: List[Tuple[str, List[str]]] = []
    for phase in build_catalog.EXPLORATION_PHASE_ORDER:
        ids = raw_phases.get(phase)
        if isinstance(ids, list):
            clean_ids = [str(s).strip() for s in ids if isinstance(s, str) and str(s).strip()]
            if clean_ids:
                ordered_phases.append((phase, clean_ids))
    phase_plan = " -> ".join(f"{name} [{', '.join(ids)}]" for name, ids in ordered_phases)
    default_sources = str(exp.get("sources_default", "foils")).strip()
    if default_sources not in EXPLORATION_SOURCE_RULES:
        default_sources = "foils"
    choice = sources_choice if sources_choice in ("bundle-default", *EXPLORATION_SOURCE_RULES.keys()) else "bundle-default"
    effective_sources = default_sources if choice == "bundle-default" else choice
    round_budget = exp.get("round_budget", 10)
    if not isinstance(round_budget, int) or isinstance(round_budget, bool):
        round_budget = 10
    round_budget = max(1, min(50, round_budget))
    max_phase_skills = max((len(ids) for _, ids in ordered_phases), default=1)
    phase_count = len(ordered_phases)
    exp_tokens = int(exp.get("exploration_token_estimate") or 0)
    exp_count = int(exp.get("exploration_skill_count") or len({s for _, ids in ordered_phases for s in ids}))

    return "\n".join([
        f'Equip my project with the "{title}" SkillHall bundle ({pack_id}) in Exploration Mode ({profile_cfg["label"]} profile).',
        f'Quality-first staged workflow: {profile_cfg["goal"]} Work through each stage deliberately (up to {round_budget} interactive rounds per topic cluster) and pause for a [PHASE CHECKPOINT] before advancing.',
        f'1. Scope and stage plan: Read the bundle manifest at {curated_url} and skill index at {index_url}. Confirm bundle ID {pack_id} and its exploration.phases mapping. Follow these ordered stages (run only the stages listed here): {phase_plan}.',
        "2. Verify before following each stage's skills: if you have shell or HTTP tools, fetch each active skill's SKILL.md (or archive) from the SkillHall index and verify its skill_md_sha256 digest before loading it. If your environment cannot fetch URLs or compute SHA-256 hashes, state [UNVERIFIED-FETCH] honestly and ask me to paste the active stage's SKILL.md — never fabricate a hash or claim you verified a file you could not fetch.",
        f'3. Source policy ({effective_sources}): {EXPLORATION_SOURCE_RULES[effective_sources]}',
        f"4. Stage rotation (1–{max_phase_skills} skills active per stage): load only the active stage's skills into working instructions so earlier-stage rules do not clutter later work. Persist durable stage outputs (decision log, evidence ledger, fork map, or spec) to files before advancing.",
        f'5. {profile_cfg["divergence"]}',
        f'6. {profile_cfg["gate"]}',
        f'7. Budget and checkpoints: This bundle spans {exp_count} skills across {phase_count} stages (peak {max_phase_skills} active per stage, ~{exp_tokens} total tokens across all stages). After each stage, emit a concise [PHASE CHECKPOINT] listing decisions made, open questions, and the next stage before proceeding.',
    ])


def build_bundle_audit_prompt(
    pack: Dict[str, Any],
    curated_url: str,
    index_url: str,
) -> str:
    pack_id = str(pack.get("id", "")).strip()
    title = str(pack.get("title", "")).strip() or pack_id
    skills = [str(s).strip() for s in pack.get("skills", []) if isinstance(s, str) and str(s).strip()]
    skill_list = ", ".join(skills)
    return "\n".join([
        f'Equip my project with the "{title}" SkillHall bundle ({pack_id}) in Audit Mode (Read-Only).',
        "Strict read-only review is authorized: inspect the workspace, files, or supplied artifacts against these contracts and report concrete findings — DO NOT edit, write, delete, or mutate any repository files or run destructive commands.",
        f"1. Scope and manifest: Read the bundle manifest at {curated_url} and skill index at {index_url}. Confirm bundle ID {pack_id} and evaluate these skills for relevance to my current files: {skill_list}. Skip unrelated entries.",
        "2. Verify before following: if you have shell or HTTP tools, fetch each applicable skill's SKILL.md (or archive) from the SkillHall index and verify its skill_md_sha256 digest before loading it. If your environment cannot fetch URLs or compute SHA-256 hashes, state [UNVERIFIED-FETCH] honestly and ask me to paste the relevant SKILL.md — never fabricate a hash or claim you verified a file you could not fetch.",
        "3. Zero-mutation boundary: read-only inspection only. Do not modify files, auto-fix code, commit changes, or execute state-changing commands. If a check cannot run in read-only mode, report it as [UNVERIFIED-LOCAL-RUN].",
        "4. Output format: emit a concise, severity-ranked audit report (CRITICAL -> MODERATE -> INFO -> PASS) citing exact file paths, line numbers, raw evidence, and concrete minimal fixes for each finding. Stop after reporting and wait for my approval before making any edits.",
    ])


def build_curated_payload(
    generated_at: str,
    dedup: Dict[str, Any],
    api_skills_by_id: Dict[str, Dict[str, Any]],
    backlog: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    curated = dedup.get("curated") if isinstance(dedup.get("curated"), dict) else {}
    raw_taxonomy = curated.get("job_taxonomy", {})
    job_taxonomy = (
        {str(k): str(v) for k, v in raw_taxonomy.items()}
        if isinstance(raw_taxonomy, dict)
        else {}
    )

    enriched_packs: List[Dict[str, Any]] = []
    raw_packs = curated.get("packs", [])
    if isinstance(raw_packs, list):
        for pack in raw_packs:
            if not isinstance(pack, dict):
                continue
            pack_skills = [
                str(s).strip()
                for s in (pack.get("skills") if isinstance(pack.get("skills"), list) else [])
                if isinstance(s, str) and s.strip()
            ]
            skill_urls = {
                sid: api_skills_by_id[sid]["manifest_url"]
                for sid in pack_skills
                if sid in api_skills_by_id
            }
            total_tokens = sum(
                int(api_skills_by_id[sid]["token_estimate"])
                for sid in pack_skills
                if sid in api_skills_by_id
            )
            verified_2x2 = sum(
                1
                for sid in pack_skills
                if sid in api_skills_by_id
                and api_skills_by_id[sid]["verification"]["tier"] == "VERIFIED_2X2"
            )
            status = str(pack.get("status", "active")).strip().lower() or "active"
            entry = {
                "id": str(pack.get("id", "")).strip(),
                "title": str(pack.get("title", "")).strip(),
                "description": str(pack.get("description", "")).strip(),
                "status": status,
                "skills": pack_skills,
                "skill_count": len(pack_skills),
                "total_token_estimate": total_tokens,
                "verified_2x2_count": verified_2x2,
                "skill_urls": skill_urls,
            }
            exp_info = build_pack_exploration(pack, api_skills_by_id)
            if exp_info is not None:
                entry["exploration"] = exp_info
            enriched_packs.append(entry)

    raw_overlap = dedup.get("overlap_map", {})
    overlaps_by_skill = build_allowed_overlaps_index(curated, set(api_skills_by_id.keys()))
    overlap_map = {
        sid: {
            **raw_overlap[sid],
            "overlaps": list(overlaps_by_skill.get(sid, [])),
        }
        for sid in sorted(api_skills_by_id.keys())
        if sid in raw_overlap
    }

    return {
        "schema_version": API_SCHEMA_VERSION,
        "generated_at": generated_at,
        "job_taxonomy": job_taxonomy,
        "packs": enriched_packs,
        **({"themes": [
            {
                **theme,
                "page_url": f"themes/{theme['id']}/index.html",
                "bundle_count": sum(len(group["pack_ids"]) for group in theme["groups"]),
            }
            for theme in curated["themes"]
        ]} if "themes" in curated else {}),
        "overlap_map": overlap_map,
        "backlog": list(backlog) if isinstance(backlog, list) else [],
    }


def build_llms_txt(
    skills: List[Dict[str, Any]],
    curated_packs: Optional[List[Dict[str, Any]]] = None,
    themes: Optional[List[Dict[str, Any]]] = None,
) -> str:
    lines = [
        f"# {SITE_NAME}",
        "",
        f"> {SITE_SUBTITLE}",
        "",
        f"Security pinning warning: {SECURITY_NOTE}",
        "",
        "## API Entrypoints",
        "",
        "- Catalog index: api/v1/index.json",
        "- Curated packs: api/v1/curated.json",
        "- Domains index: api/v1/domains.json",
        "- Tags index: api/v1/tags.json",
        "- Contribute manifest: api/v1/contribute.json",
        "- Live 2x2 verification status & coverage: api/v1/verification-status.json",
        "- Bulk archive: archives/all-skills.zip",
        "- Verification methodology: verification.html",
        "- Contribute hub: contribute.html",
        "- Worked fixture example: skills/code/diff-regression-auditor/",
        "",
        "Evidence: VERIFIED denotes Layer 1 static contract lint passing. VERIFIED_2X2 requires a matching empirical receipt. Public examples contain stored inputs and expected outputs with deterministic assertions.",
        "The sha256 field on each skill line is the raw SKILL.md digest (skill_md_sha256). Check the archive_sha256 field before unpacking its archive.",
        "",
    ]
    active_packs = [
        pack
        for pack in (curated_packs or [])
        if str(pack.get("status", "active")).strip().lower() != "draft"
    ]
    if themes:
        lines.extend(["## Project Bundle Themes", ""])
        for theme in themes:
            lines.append(f"- {theme['id']} ({theme['title']}) — {theme['description']} | page: themes/{theme['id']}/")
            for group in theme["groups"]:
                lines.append(f"  - {group['title']}: {', '.join(group['pack_ids'])}")
        lines.append("")
    if any(pack.get("exploration") for pack in active_packs):
        lines.extend([
            "## Exploration Mode",
            "",
            "Bundles marked exploration: supported expose an exploration object in api/v1/curated.json with ordered phase skill lists, sources_default (closed-book | foils | web-sourced), and round_budget. When the user explicitly opts into Exploration Mode, run phases in order, keep only the current phase's skills active (rotate rather than dumping all skills at once), enforce the source-mode boundary, and never draft over open load-bearing author decisions. Higher token and turn cost is expected and opt-in.",
            "",
        ])
    if active_packs:
        lines.extend(["## Curated Packs", ""])
        for pack in active_packs:
            desc_single_line = " ".join(str(pack.get("description", "")).split())
            skills_csv = ", ".join(str(s) for s in pack.get("skills", []))
            pack_id = str(pack.get("id", "")).strip()
            zip_rel = str(pack.get("archive_url") or (f"archives/pack-{pack_id}.zip" if pack_id else "")).strip()
            zip_segment = f"| zip: {zip_rel} " if zip_rel else ""
            exp = pack.get("exploration") if isinstance(pack.get("exploration"), dict) else None
            exp_segment = ""
            if exp:
                phase_names = [p for p in build_catalog.EXPLORATION_PHASE_ORDER if p in (exp.get("phases") or {})]
                exp_segment = f"| exploration: supported (phases={'>'.join(phase_names)}, default_sources={exp.get('sources_default', 'foils')}) "
            lines.append(
                f"- {pack['id']} ({pack['title']}, {pack['skill_count']} skills, "
                f"~{pack['total_token_estimate']} tok) "
                f"\u2014 {desc_single_line} "
                f"| skills: {skills_csv} "
                f"{zip_segment}"
                f"{exp_segment}"
                f"| curated: api/v1/curated.json"
            )
        lines.append("")

    lines.extend(["## Skills", ""])
    for skill in skills:
        summary_single_line = " ".join(str(skill["summary"]).split())
        verification = skill["verification"]
        if verification.get("tier") == "VERIFIED_2X2":
            status_label = "VERIFIED_2X2"
        elif skill.get("quality_badge"):
            status_label = str(skill["quality_badge"]).upper().replace(" ", "-")
        elif verification.get("lint_status") == "PASS":
            status_label = "LINT-PASS"
        else:
            status_label = str(verification.get("tier") or "UNVERIFIED")
        lines.append(
            f"- {skill['domain']}/{skill['name']} "
            f"(v{skill['version']}, ~{skill['token_estimate']} tok, {status_label}) "
            f"\u2014 {summary_single_line} "
            f"| manifest: {skill['manifest_url']} "
            f"| raw: {skill['skill_url']} "
            f"| sha256: {skill['skill_md_sha256']} "
            f"| archive: {skill['archive_url']} | archive_sha256: {skill['archive_sha256']} "
            f"| page: skills/{skill['domain']}/{skill['name']}/"
        )
    return "\n".join(lines) + "\n"


def build_robots_txt(site_url: str) -> str:
    return f"User-agent: *\nAllow: /\n\nSitemap: {site_url}sitemap.xml\n"


def build_sitemap_xml(
    site_url: str,
    generated_at: str,
    domains: List[str],
    skills: List[Dict[str, Any]],
    packs: Optional[List[Dict[str, Any]]] = None,
    include_verification: bool = False,
    include_contribute: bool = False,
    include_about: bool = False,
    themes: Optional[List[Dict[str, Any]]] = None,
) -> str:
    entries: List[Tuple[str, str, Optional[str]]] = [
        (site_url, "1.0", "weekly"),
    ]
    include_flags = {
        "verification.html": include_verification,
        "contribute.html": include_contribute,
        "about.html": include_about,
    }
    for page_name, priority, changefreq in SECONDARY_HTML_PAGES:
        if include_flags.get(page_name):
            entries.append((f"{site_url}{page_name}", priority, changefreq))
    for domain in sorted(domains):
        entries.append((f"{site_url}domains/{domain}/", "0.8", "weekly"))
    for theme in themes or []:
        entries.append((f"{site_url}themes/{theme['id']}/", "0.8", "weekly"))
    for pack in packs or []:
        pack_id = str(pack.get("id", "")).strip()
        if not pack_id or str(pack.get("status", "active")).strip().lower() == "draft":
            continue
        entries.append((f"{site_url}packs/{pack_id}/", "0.8", "weekly"))
    for skill in skills:
        entries.append(
            (f"{site_url}skills/{skill['domain']}/{skill['name']}/", "0.9", "weekly")
        )

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<urlset xmlns="{SITEMAP_NS}">',
    ]
    for loc, priority, changefreq in entries:
        lines.append("  <url>")
        lines.append(f"    <loc>{xml_escape(loc)}</loc>")
        if changefreq:
            lines.append(f"    <changefreq>{xml_escape(changefreq)}</changefreq>")
        lines.append(f"    <priority>{xml_escape(priority)}</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def format_domain_title(domain: str) -> str:
    return DOMAIN_TITLES.get(domain, domain.replace("-", " ").title())


def _collapse_ws(text: str) -> str:
    return " ".join(str(text or "").split())


def _trim_at_word(text: str, max_len: int) -> str:
    cleaned = _collapse_ws(text)
    if len(cleaned) <= max_len:
        return cleaned
    cut = max(0, max_len - 1)
    head = cleaned[:cut].rstrip(" ,.;:-—–")
    if " " in head and len(head) > int(max_len * 0.6):
        head = head.rsplit(" ", 1)[0].rstrip(" ,.;:-—–")
    return head + "…"


def _ensure_unique_meta_description(
    base_text: str,
    suffix: str,
    pad: str,
    used: Set[str],
    min_len: int = 110,
    max_len: int = 160,
    unique_tag: str = "",
) -> str:
    clean_base = _collapse_ws(base_text)
    clean_suffix = _collapse_ws(suffix)
    if clean_suffix:
        lead_budget = max(32, max_len - len(clean_suffix) - 1)
        desc = f"{_trim_at_word(clean_base, lead_budget)} {clean_suffix}"
    else:
        desc = _trim_at_word(clean_base, max_len)

    if len(desc) < min_len and pad:
        extra = f" {_collapse_ws(pad)}"
        if len(desc) + len(extra) <= max_len:
            desc += extra
        else:
            desc = _trim_at_word(desc + extra, max_len)

    if len(desc) > max_len:
        desc = _trim_at_word(desc, max_len)

    if desc in used and unique_tag:
        tag_part = f" ({unique_tag})"
        desc = _trim_at_word(desc, max_len - len(tag_part)) + tag_part
    used.add(desc)
    return desc


def _collect_schema_types(node: Any) -> List[str]:
    found: List[str] = []
    if isinstance(node, dict):
        tval = node.get("@type")
        if isinstance(tval, str):
            found.append(tval)
        elif isinstance(tval, list):
            for item in tval:
                if isinstance(item, str):
                    found.append(item)
        for v in node.values():
            found.extend(_collect_schema_types(v))
    elif isinstance(node, list):
        for item in node:
            found.extend(_collect_schema_types(item))
    return found


def _render_jsonld_tag(payload: Dict[str, Any]) -> str:
    serialized = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{serialized}</script>'


def _render_static_head(
    *,
    title: str,
    description: str,
    canonical_url: str,
    site_url: str,
    rel_root: str,
    css_ver: str,
    og_type: str,
    og_image_alt: str,
    jsonld_payload: Dict[str, Any],
) -> str:
    title_esc = html.escape(title, quote=True)
    desc_esc = html.escape(description, quote=True)
    canon_esc = html.escape(canonical_url, quote=True)
    og_image_esc = html.escape(f"{site_url}og-image.png", quote=True)
    og_alt_esc = html.escape(og_image_alt, quote=True)
    css_href = f"{rel_root}styles.css?v={css_ver}" if css_ver else f"{rel_root}styles.css"
    favicon_href = f"{rel_root}favicon.svg"
    jsonld_tag = _render_jsonld_tag(jsonld_payload)
    return (
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"  <title>{title_esc}</title>\n"
        f'  <meta name="description" content="{desc_esc}">\n'
        '  <meta name="robots" content="index, follow">\n'
        '  <meta name="author" content="SkillHall Contributors">\n'
        '  <meta name="theme-color" content="#0d1527">\n'
        f'  <link rel="canonical" href="{canon_esc}">\n'
        '  <meta property="og:site_name" content="SkillHall">\n'
        f'  <meta property="og:title" content="{title_esc}">\n'
        f'  <meta property="og:description" content="{desc_esc}">\n'
        f'  <meta property="og:type" content="{html.escape(og_type, quote=True)}">\n'
        f'  <meta property="og:url" content="{canon_esc}">\n'
        f'  <meta property="og:image" content="{og_image_esc}">\n'
        '  <meta property="og:image:type" content="image/png">\n'
        '  <meta property="og:image:width" content="1200">\n'
        '  <meta property="og:image:height" content="630">\n'
        f'  <meta property="og:image:alt" content="{og_alt_esc}">\n'
        '  <meta name="twitter:card" content="summary_large_image">\n'
        f'  <meta name="twitter:title" content="{title_esc}">\n'
        f'  <meta name="twitter:description" content="{desc_esc}">\n'
        f'  <meta name="twitter:image" content="{og_image_esc}">\n'
        f'  <meta name="twitter:image:alt" content="{og_alt_esc}">\n'
        f"  {jsonld_tag}\n"
        f'  <link rel="icon" type="image/svg+xml" href="{html.escape(favicon_href, quote=True)}">\n'
        f"  {THEME_BOOTSTRAP_SCRIPT}\n"
        f'  <link rel="stylesheet" href="{html.escape(css_href, quote=True)}">\n'
        "</head>"
    )


def _render_static_navbar(rel_root: str, repo_url: str, sponsor_url: str) -> str:
    repo_esc = html.escape(repo_url, quote=True)
    sponsor_esc = html.escape(sponsor_url, quote=True)
    home_href = html.escape(f"{rel_root}index.html", quote=True)
    guide_href = html.escape(f"{rel_root}index.html#guide", quote=True)
    ver_href = html.escape(f"{rel_root}verification.html", quote=True)
    contribute_href = html.escape(f"{rel_root}contribute.html", quote=True)
    suggest_href = html.escape(f"{rel_root}index.html?suggest=1", quote=True)
    about_href = html.escape(f"{rel_root}about.html", quote=True)
    return (
        '  <header class="navbar">\n'
        '    <div class="container navbar-inner">\n'
        '      <div class="navbar-left">\n'
        f'        <a class="brand" href="{home_href}" aria-label="SkillHall home">\n'
        f'          <span class="brand-mark" aria-hidden="true">{SPLIT_S_LOGO_SVG}</span>\n'
        '          <span class="brand-name">SkillHall</span>\n'
        "        </a>\n"
        '        <nav class="nav-links" aria-label="Site navigation">\n'
        f'          <a class="nav-link" href="{guide_href}">Guide</a>\n'
        f'          <a class="nav-link" href="{ver_href}">Verification</a>\n'
        f'          <button class="nav-link nav-disclosure-trigger" id="contributeMenuBtn" type="button" aria-haspopup="dialog" data-root="{html.escape(rel_root, quote=True)}">\n'
        '            <svg class="nav-contrib-icon" viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><circle cx="8" cy="8" r="6.25"/><path d="M8 5.25v5.5M5.25 8h5.5"/></svg>\n'
        '            <span>Contribute</span>\n'
        "          </button>\n"
        f'          <a class="nav-link" href="{about_href}">About</a>\n'
        "        </nav>\n"
        "      </div>\n"
        '      <nav class="navbar-actions" aria-label="Primary actions">\n'
        f'        <a class="nav-btn nav-btn-star" href="{repo_esc}" target="_blank" rel="noopener noreferrer" aria-label="Star SkillHall on GitHub" title="Star SkillHall on GitHub">\n'
        '          <svg class="icon icon-star" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.5l2.6 5.27 5.82.85-4.21 4.1.99 5.8L12 16.78 6.8 19.52l.99-5.8-4.21-4.1 5.82-.85L12 3.5z"/></svg>\n'
        '          <span class="nav-label">Star</span>\n'
        "        </a>\n"
        f'        <a class="nav-btn nav-btn-sponsor" href="{sponsor_esc}" target="_blank" rel="noopener noreferrer" aria-label="Support SkillHall via GitHub Sponsors" title="Support SkillHall on GitHub Sponsors">\n'
        '          <svg class="icon icon-heart" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20.2s-7-4.35-9.2-8.55C1.3 8.75 3.1 5.2 6.8 5.2c2.1 0 3.7 1.15 5.2 3 1.5-1.85 3.1-3 5.2-3 3.7 0 5.5 3.55 4 6.45-2.2 4.2-9.2 8.55-9.2 8.55z"/></svg>\n'
        '          <span class="nav-label">Support</span>\n'
        "        </a>\n"
        f'        <a class="nav-btn nav-btn-ghost ver-back-nav" href="{home_href}">\n'
        '          <span aria-hidden="true">\u2190</span>\n'
        "          <span>All Skills</span>\n"
        "        </a>\n"
        '        <button class="nav-icon-btn" id="themeToggle" type="button" aria-label="Toggle color theme" data-tooltip="Toggle theme" title="Toggle color theme">\n'
        '          <svg class="icon icon-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.4M12 19.1v2.4M4.9 4.9l1.7 1.7M17.4 17.4l1.7 1.7M2.5 12h2.4M19.1 12h2.4M4.9 19.1l1.7-1.7M17.4 6.6l1.7-1.7"/></svg>\n'
        '          <svg class="icon icon-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.2 14.4A8.4 8.4 0 0 1 9.6 3.8a8.5 8.5 0 1 0 10.6 10.6z"/></svg>\n'
        "        </button>\n"
        "      </nav>\n"
        "    </div>\n"
        "  </header>"
    )


def _render_static_footer(
    rel_root: str,
    repo_url: str,
    sponsor_url: str,
    domain: Optional[str] = None,
) -> str:
    links: List[str] = [
        f'<a href="{html.escape(rel_root + "index.html", quote=True)}">Registry</a>'
    ]
    if domain:
        links.append(
            f'<a href="{html.escape(rel_root + f"domains/{domain}/index.html", quote=True)}">'
            f"{html.escape(format_domain_title(domain))}</a>"
        )
    links.extend(
        [
            f'<a href="{html.escape(rel_root + "llms.txt", quote=True)}">llms.txt</a>',
            f'<a href="{html.escape(rel_root + "api/v1/index.json", quote=True)}">API v1</a>',
            f'<a href="{html.escape(repo_url, quote=True)}" target="_blank" rel="noopener noreferrer">GitHub</a>',
            f'<a href="{html.escape(rel_root + "about.html#support", quote=True)}">Support maintenance</a>',
        ]
    )
    return (
        '  <footer class="footer">\n'
        '    <div class="container footer-inner">\n'
        '      <div class="footer-left">\n'
        '        <span class="footer-brand">SkillHall</span>\n'
        '        <span class="meta-sep" aria-hidden="true">\u00b7</span>\n'
        "        <span>MIT License</span>\n"
        '        <span class="meta-sep" aria-hidden="true">\u00b7</span>\n'
        "        <span>Contract-verified, SHA-256 pinned agent skills</span>\n"
        "      </div>\n"
        f'      <div class="footer-links">{"".join(links)}</div>\n'
        "    </div>\n"
        "  </footer>\n"
        f'  <script src="{html.escape(rel_root + "nav-menu.js", quote=True)}" defer></script>'
    )


def _render_static_script() -> str:
    return (
        "  <script>\n"
        "    (function () {\n"
        '      var THEME_KEY = "skillhall-theme";\n'
        '      var themeBtn = document.getElementById("themeToggle");\n'
        "      function applyTheme(theme, persist) {\n"
        '        document.documentElement.setAttribute("data-theme", theme);\n'
        '        var meta = document.querySelector(\'meta[name="theme-color"]\');\n'
        '        if (meta) meta.setAttribute("content", theme === "light" ? "#f1eadb" : "#0d1527");\n'
        "        if (themeBtn) {\n"
        '          var label = theme === "dark" ? "Switch to light mode" : "Switch to dark mode";\n'
        '          themeBtn.setAttribute("aria-label", label);\n'
        '          themeBtn.setAttribute("title", label);\n'
        "        }\n"
        "        if (persist) {\n"
        "          try { localStorage.setItem(THEME_KEY, theme); } catch (e) {}\n"
        "        }\n"
        "      }\n"
        '      var initial = document.documentElement.getAttribute("data-theme");\n'
        '      if (initial === "light" || initial === "dark") applyTheme(initial, false);\n'
        "      if (themeBtn) {\n"
        '        themeBtn.addEventListener("click", function () {\n'
        '          var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";\n'
        "          applyTheme(next, true);\n"
        "        });\n"
        "      }\n"
        '      var copyBtns = document.querySelectorAll("[data-copy-target]");\n'
        "      copyBtns.forEach(function (btn) {\n"
        '        btn.addEventListener("click", function () {\n'
        '          var target = document.getElementById(btn.getAttribute("data-copy-target"));\n'
        '          var label = btn.querySelector("[data-copy-label]");\n'
        "          if (!target) return;\n"
        '          var text = target.textContent || "";\n'
        "          var done = function (ok) {\n"
        "            if (!ok) return;\n"
        '            btn.classList.add("is-copied");\n'
        '            if (label) label.textContent = "Copied";\n'
        "            setTimeout(function () {\n"
        '              btn.classList.remove("is-copied");\n'
        '              if (label) label.textContent = "Copy";\n'
        "            }, 1500);\n"
        "          };\n"
        "          if (navigator.clipboard && window.isSecureContext) {\n"
        "            navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });\n"
        "            return;\n"
        "          }\n"
        '          var ta = document.createElement("textarea");\n'
        "          ta.value = text;\n"
        '          ta.setAttribute("readonly", "");\n'
        '          ta.style.position = "fixed";\n'
        '          ta.style.top = "-9999px";\n'
        "          document.body.appendChild(ta);\n"
        "          var ok = false;\n"
        "          try { ta.select(); ok = document.execCommand(\"copy\"); } catch (e) { ok = false; }\n"
        "          document.body.removeChild(ta);\n"
        "          done(ok);\n"
        "        });\n"
        "      });\n"
        "      (function () {\n"
        '        var stdBtn = document.getElementById("packModeStandardBtn");\n'
        '        var auditBtn = document.getElementById("packModeAuditBtn");\n'
        '        var expBtn = document.getElementById("packModeExplorationBtn");\n'
        '        var expSources = document.getElementById("packExplorationSources");\n'
        '        var dataEl = document.getElementById("packPromptVariants");\n'
        '        var promptEl = document.getElementById("packAgentPrompt");\n'
        '        if (!stdBtn || !dataEl || !promptEl) return;\n'
        '        var data = {};\n'
        '        try { data = JSON.parse(dataEl.textContent || "{}"); } catch (e) { return; }\n'
        '        var noteEl = document.getElementById("packExplorationNote");\n'
        '        var titleEl = document.getElementById("packPromptWindowTitle");\n'
        '        var metaEl = document.getElementById("packPromptWindowMeta");\n'
        '        var controlsEl = document.getElementById("packExplorationControls");\n'
        '        var advancedEl = document.getElementById("packAdvancedModes");\n'
        '        var helpEl = document.getElementById("packExplorationSourcesHelp");\n'
        '        var validSources = ["bundle-default", "closed-book", "foils", "web-sourced"];\n'
        '        var hasExplore = Boolean(expBtn && data.exploration);\n'
        '        var activeMode = hasExplore ? "exploration" : "standard";\n'
        '        function syncUrl() {\n'
        '          var url = new URL(window.location.href);\n'
        '          if (activeMode === "exploration" && hasExplore) {\n'
        '            url.searchParams.delete("mode");\n'
        '            url.searchParams.delete("explore");\n'
        '            if (expSources && expSources.value && expSources.value !== "bundle-default") {\n'
        '              url.searchParams.set("expsrc", expSources.value);\n'
        '            } else {\n'
        '              url.searchParams.delete("expsrc");\n'
        '            }\n'
        '          } else if (activeMode === "audit") {\n'
        '            url.searchParams.set("mode", "audit");\n'
        '            url.searchParams.delete("explore");\n'
        '            url.searchParams.delete("expsrc");\n'
        '          } else if (activeMode === "standard" && hasExplore) {\n'
        '            url.searchParams.set("mode", "single");\n'
        '            url.searchParams.delete("explore");\n'
        '            url.searchParams.delete("expsrc");\n'
        '          } else {\n'
        '            url.searchParams.delete("mode");\n'
        '            url.searchParams.delete("explore");\n'
        '            url.searchParams.delete("expsrc");\n'
        '          }\n'
        '          window.history.replaceState({}, "", url);\n'
        '        }\n'
        '        function syncExpPrompt(updateUrl) {\n'
        '          var isAudit = activeMode === "audit";\n'
        '          var isExp = activeMode === "exploration" && hasExplore;\n'
        '          stdBtn.setAttribute("aria-pressed", !isAudit && !isExp ? "true" : "false");\n'
        '          if (auditBtn) auditBtn.setAttribute("aria-pressed", isAudit ? "true" : "false");\n'
        '          if (expBtn) expBtn.setAttribute("aria-pressed", isExp ? "true" : "false");\n'
        '          if (controlsEl) controlsEl.hidden = !isExp;\n'
        '          var key = (expSources && expSources.value) || "bundle-default";\n'
        '          if (helpEl) {\n'
        '            helpEl.hidden = !isExp;\n'
        '            if (isExp && data.source_help) helpEl.textContent = data.source_help[key] || "";\n'
        '          }\n'
        '          var next = data.standard || promptEl.textContent || "";\n'
        '          if (isAudit && data.audit) next = data.audit;\n'
        '          if (isExp && data.exploration && data.exploration[key]) next = data.exploration[key];\n'
        '          promptEl.textContent = next;\n'
        '          if (data.notes && noteEl) noteEl.textContent = isExp ? (data.notes.exploration || "") : isAudit ? (data.notes.audit || "") : (data.notes.standard || "");\n'
        '          if (titleEl) titleEl.textContent = isExp ? "Agent Prompt" : isAudit ? "Audit Prompt (Read-Only)" : hasExplore ? "Single-Pass Prompt" : "Agent Prompt";\n'
        '          if (metaEl && data.meta) metaEl.textContent = isExp ? (data.meta.exploration || "") : isAudit ? (data.meta.audit || "") : (data.meta.standard || "");\n'
        '          if (updateUrl) syncUrl();\n'
        '        }\n'
        '        var params = new URLSearchParams(window.location.search);\n'
        '        var expSrcParam = params.get("expsrc");\n'
        '        var hasExpSrc = hasExplore && expSources && expSrcParam && validSources.indexOf(expSrcParam) !== -1;\n'
        '        if (hasExpSrc) expSources.value = expSrcParam;\n'
        '        if (params.get("mode") === "audit") {\n'
        '          activeMode = "audit";\n'
        '        } else if (params.get("mode") === "single" && hasExplore) {\n'
        '          activeMode = "standard";\n'
        '        } else if (params.get("explore") === "1" && hasExplore) {\n'
        '          activeMode = "exploration";\n'
        '        } else {\n'
        '          activeMode = hasExplore ? "exploration" : "standard";\n'
        '        }\n'
        '        if (advancedEl && (params.get("mode") === "audit" || (params.get("mode") === "single" && hasExplore) || params.get("explore") === "1" || hasExpSrc)) {\n'
        '          advancedEl.open = true;\n'
        '        }\n'
        '        syncExpPrompt(false);\n'
        '        stdBtn.addEventListener("click", function () {\n'
        '          activeMode = "standard";\n'
        '          syncExpPrompt(true);\n'
        '        });\n'
        '        if (auditBtn) {\n'
        '          auditBtn.addEventListener("click", function () {\n'
        '            activeMode = "audit";\n'
        '            syncExpPrompt(true);\n'
        '          });\n'
        '        }\n'
        '        if (expBtn) {\n'
        '          expBtn.addEventListener("click", function () {\n'
        '            activeMode = "exploration";\n'
        '            syncExpPrompt(true);\n'
        '          });\n'
        '        }\n'
        '        if (expSources) {\n'
        '          expSources.addEventListener("change", function () {\n'
        '            syncExpPrompt(true);\n'
        '          });\n'
        '        }\n'
        "      })();\n"
        "    })();\n"
        "  </script>"
    )


def _render_skill_card(skill: Dict[str, Any], rel_root: str) -> str:
    domain = str(skill["domain"])
    name = str(skill["name"])
    version = str(skill["version"])
    tokens = skill["token_estimate"]
    runtime = str(skill["runtime_footprint"])
    summary = _collapse_ws(str(skill["summary"]))
    href = f"{rel_root}skills/{domain}/{name}/index.html"
    badge = _quality_badge_html(skill) if (skill.get("verification") or skill.get("quality_badge")) else '<span class="mono-pill">Unknown</span>'
    return (
        f'          <a class="dir-skill-card" data-domain="{html.escape(domain, quote=True)}" href="{html.escape(href, quote=True)}">\n'
        '            <div class="dir-skill-card-head">\n'
        '              <span class="bookplate" aria-hidden="true"></span>\n'
        f'              <h3 class="dir-skill-card-title">{html.escape(name)}</h3>\n'
        f"              {badge}\n"
        "            </div>\n"
        f'            <p class="dir-skill-card-desc">{html.escape(summary)}</p>\n'
        '            <div class="dir-skill-card-meta">\n'
        f'              <span>{html.escape(domain)}</span>\n'
        '              <span class="meta-sep" aria-hidden="true">\u00b7</span>\n'
        f'              <span>v{html.escape(version)}</span>\n'
        '              <span class="meta-sep" aria-hidden="true">\u00b7</span>\n'
        f"              <span>~{html.escape(str(tokens))} tok</span>\n"
        '              <span class="meta-sep" aria-hidden="true">\u00b7</span>\n'
        f"              <span>{html.escape(runtime)}</span>\n"
        "            </div>\n"
        "          </a>"
    )


def render_skill_page(
    *,
    skill: Dict[str, Any],
    skill_md_text: str,
    files: List[str],
    license_val: str,
    site_url: str,
    repo_url: str,
    sponsor_url: str,
    css_ver: str,
    known_skill_ids: Set[str],
    used_descriptions: Set[str],
    sample_example: Optional[Dict[str, Any]] = None,
    eval_summary: Optional[Dict[str, Any]] = None,
    verifier_scripts: Optional[List[str]] = None,
) -> str:
    rel_root = "../../../"
    domain = str(skill["domain"])
    name = str(skill["name"])
    skill_id = f"{domain}/{name}"
    version = str(skill["version"])
    summary = _collapse_ws(str(skill["summary"]))
    tokens = skill["token_estimate"]
    runtime = str(skill["runtime_footprint"])
    lint_status = (skill.get("verification") or {}).get("lint_status")
    verified = lint_status == "PASS"
    canonical_url = f"{site_url}skills/{domain}/{name}/"

    title = f"{name} ({domain}) \u2014 SkillHall"
    if len(title) > 70:
        title = _trim_at_word(f"{name} ({domain})", 57) + " \u2014 SkillHall"

    description = _ensure_unique_meta_description(
        summary,
        suffix=f"({domain}, {runtime})",
        pad="Contract-verified and SHA-256 pinned in SkillHall.",
        used=used_descriptions,
        unique_tag=skill_id,
    )

    software_node: Dict[str, Any] = {
        "@type": "SoftwareSourceCode",
        "name": skill_id,
        "description": summary,
        "version": version,
        "codeRepository": repo_url,
        "url": canonical_url,
        "runtimePlatform": runtime,
    }
    if license_val:
        software_node["license"] = license_val

    jsonld_payload = {
        "@context": "https://schema.org",
        "@graph": [
            software_node,
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "SkillHall",
                        "item": site_url,
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": domain,
                        "item": f"{site_url}domains/{domain}/",
                    },
                    {
                        "@type": "ListItem",
                        "position": 3,
                        "name": name,
                        "item": canonical_url,
                    },
                ],
            },
        ],
    }

    head = _render_static_head(
        title=title,
        description=description,
        canonical_url=canonical_url,
        site_url=site_url,
        rel_root=rel_root,
        css_ver=css_ver,
        og_type="article",
        og_image_alt=SOCIAL_IMAGE_ALT,
        jsonld_payload=jsonld_payload,
    )
    navbar = _render_static_navbar(rel_root, repo_url, sponsor_url)
    footer = _render_static_footer(rel_root, repo_url, sponsor_url, domain=domain)

    ver_obj = skill.get("verification") if isinstance(skill.get("verification"), dict) else {}
    ver_tier = str(ver_obj.get("tier") or "").upper()
    is_2x2 = verified and ver_tier == "VERIFIED_2X2"
    status_pill = _quality_badge_html(skill)
    if is_2x2:
        delta_v = ver_obj.get("delta_discriminating")
        pass_k_v = ver_obj.get("pass_k")
        k_v = ver_obj.get("k")
        metrics_parts: List[str] = []
        if isinstance(delta_v, (int, float)) and not isinstance(delta_v, bool):
            metrics_parts.append(f"+{delta_v:.4f} discriminating lift")
        if isinstance(pass_k_v, (int, float)) and not isinstance(pass_k_v, bool):
            k_label = f"pass^{k_v}" if isinstance(k_v, int) and not isinstance(k_v, bool) else "pass^k"
            metrics_parts.append(f"{k_label} {pass_k_v:.3f}")
        metrics_clause = f" ({', '.join(metrics_parts)})" if metrics_parts else ""
        verification_note = (
            f"2&times;2 Verified: empirical promotion-receipt.json passed across 2 harnesses &times; 2 model tiers{html.escape(metrics_clause)}."
        )
    else:
        _qkey = str(_skill_quality(skill).get("quality_badge_key") or "")
        if _qkey == "verifier-backed":
            verification_note = "Verifier-Backed: static contract lint passed and this skill ships a verifier script, references, and both fixture suites. Empirical results require a matching 2\u00d72 receipt."
        elif _qkey == "playbook":
            verification_note = "Playbook: static contract lint passed and this skill ships both fixture suites with a verifier script or references. Empirical results require a matching 2\u00d72 receipt."
        elif _qkey == "draft":
            verification_note = "Draft: this skill is not publication-ready (draft status or static contract lint did not pass)."
        else:
            verification_note = "Lint-Pass: static contract lint passed only. This is not a Verified badge; empirical results require a matching 2\u00d72 receipt."
    license_pill = (
        f'<span class="mono-pill">{html.escape(license_val)}</span>'
        if license_val
        else ""
    )

    boundaries_html = ""
    use_when = skill.get("use_when")
    do_not_use = skill.get("do_not_use")
    if use_when or do_not_use:
        cards: List[str] = []
        if use_when:
            cards.append(
                '          <div class="dir-callout is-use">\n'
                '            <span class="notice-title">Use when</span>\n'
                f"            <p>{html.escape(_collapse_ws(str(use_when)))}</p>\n"
                "          </div>"
            )
        if do_not_use:
            cards.append(
                '          <div class="dir-callout is-avoid">\n'
                '            <span class="notice-title">Do not use for</span>\n'
                f"            <p>{html.escape(_collapse_ws(str(do_not_use)))}</p>\n"
                "          </div>"
            )
        boundaries_html = (
            '      <section class="dir-section" aria-label="Trigger boundaries">\n'
            '        <div class="dir-boundary-grid">\n'
            + "\n".join(cards)
            + "\n        </div>\n"
            "      </section>\n"
        )

    install_cmd = f"python cli/open_skills_cli.py install {skill_id} --api-index {shlex.quote(site_url + 'api/v1/index.json')}"
    example_html = ""
    if isinstance(sample_example, dict):
        ex_task_id = str(sample_example.get("task_id") or "").strip()
        ex_kind = str(sample_example.get("kind") or "capability").strip().lower()
        ex_prompt = str(sample_example.get("prompt") or "")
        ex_output = str(sample_example.get("output") or "")
        ex_is_holdout = ex_kind == "holdout" or ex_task_id.startswith("holdout-")
        if ex_prompt.strip() and ex_output.strip() and not ex_is_holdout:
            ex_assertions = sample_example.get("assertion_count", 0)
            if not isinstance(ex_assertions, int) or isinstance(ex_assertions, bool):
                ex_assertions = 0
            assertion_word = "assertion" if ex_assertions == 1 else "assertions"
            meta_items: List[str] = [
                '<span class="mono-pill">Stored fixture</span>',
                f'<span class="mono-pill">{ex_assertions} deterministic {assertion_word}</span>',
            ]
            scripts_list = [
                str(s).strip()
                for s in (verifier_scripts or [])
                if isinstance(s, str) and s.strip()
            ]
            if scripts_list:
                meta_items.append(
                    f'<span class="mono-pill">Offline verifier: {html.escape(scripts_list[0])}</span>'
                )
            example_meta_html = "\n          ".join(meta_items)
            example_html = (
                '      <section class="dir-section" aria-labelledby="skillExampleHeading">\n'
                '        <div class="dir-section-head">\n'
                '          <h2 class="dir-h2" id="skillExampleHeading">Public fixture example</h2>\n'
                "        </div>\n"
                '        <div class="dir-meta-row dir-example-meta">\n'
                f"          {example_meta_html}\n"
                "        </div>\n"
                '        <p class="dir-summary">Assertions check this stored expected output. Model runs and local verifier execution require separate evidence.</p>\n'
                '        <div class="dir-example-prompt">\n'
                '          <span class="dir-example-label">Sample input</span>\n'
                f'          <p id="skillSampleInput">{html.escape(ex_prompt)}</p>\n'
                "        </div>\n"
                '        <div class="code-window">\n'
                '          <div class="code-window-header">\n'
                '            <div class="code-window-meta">\n'
                '              <span class="code-window-title">Expected output</span>\n'
                f'              <span class="code-window-tokens">{html.escape(ex_task_id)}</span>\n'
                "            </div>\n"
                '            <button class="btn btn-sm" type="button" data-copy-target="skillSampleOutput">\n'
                '              <span data-copy-label>Copy</span>\n'
                "            </button>\n"
                "          </div>\n"
                f'          <pre class="code-window-pre wrap"><code id="skillSampleOutput">{html.escape(ex_output)}</code></pre>\n'
                "        </div>\n"
                "      </section>\n"
            )
    files_items = "\n".join(f"          <li>{html.escape(f)}</li>" for f in files)

    related_ids: List[str] = []
    for rid in list(skill.get("related", [])):
        if rid in known_skill_ids and rid != skill_id and rid not in related_ids:
            related_ids.append(rid)
    for ov in list(skill.get("overlaps", [])):
        oid = ov.get("skill") if isinstance(ov, dict) else None
        if oid in known_skill_ids and oid != skill_id and oid not in related_ids:
            related_ids.append(oid)
    related_html = ""
    if related_ids:
        rel_links = "\n".join(
            f'          <a class="dir-related-link" data-domain="{html.escape(rid.split("/", 1)[0], quote=True)}" '
            f'href="{html.escape(f"{rel_root}skills/{rid}/index.html", quote=True)}">{html.escape(rid)}</a>'
            for rid in related_ids
        )
        related_html = (
            '      <section class="dir-section" aria-labelledby="relatedHeading">\n'
            '        <h2 class="dir-h2" id="relatedHeading">Related skills</h2>\n'
            '        <div class="dir-related-list">\n'
            f"{rel_links}\n"
            "        </div>\n"
            "      </section>\n"
        )

    escaped_contract = html.escape(skill_md_text)
    explorer_href = html.escape(f"{rel_root}?skill={skill_id}", quote=True)
    zip_href = html.escape(f"{rel_root}{skill['archive_url']}", quote=True)
    raw_href = html.escape(f"{rel_root}{skill['skill_url']}", quote=True)
    manifest_href = html.escape(f"{rel_root}{skill['manifest_url']}", quote=True)
    domain_href = html.escape(f"{rel_root}domains/{domain}/index.html", quote=True)
    repo_slug = "/".join(repo_url.rstrip("/").split("/")[-2:])
    npx_cmd = f"npx skills add {repo_slug} --skill {name}"
    repo_link_html = (
        f'<a class="btn btn-secondary" href="{html.escape(repo_url, quote=True)}" target="_blank" rel="noopener noreferrer">Source Repository</a>'
    )

    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        f"{head}\n"
        '<body id="top">\n'
        f"{navbar}\n"
        f'  <main data-domain="{html.escape(domain, quote=True)}">\n'
        '    <section class="hero dir-hero" aria-labelledby="skillTitle">\n'
        '      <div class="hero-grid-bg" aria-hidden="true"></div>\n'
        '      <div class="container dir-container">\n'
        '        <nav class="dir-breadcrumb" aria-label="Breadcrumb">\n'
        f'          <a href="{html.escape(rel_root + "index.html", quote=True)}">Registry</a>\n'
        '          <span aria-hidden="true">/</span>\n'
        f'          <a href="{domain_href}">{html.escape(domain)}</a>\n'
        '          <span aria-hidden="true">/</span>\n'
        f'          <span aria-current="page">{html.escape(name)}</span>\n'
        "        </nav>\n"
        '        <span class="bookplate editorial-bookplate" aria-hidden="true"></span>\n'
        f'        <h1 class="dir-title" id="skillTitle"><span class="dir-domain-slash">{html.escape(domain)}/</span>{html.escape(name)}</h1>\n'
        f'        <p class="dir-summary">{html.escape(summary)}</p>\n'
        '        <div class="dir-meta-row">\n'
        f"          {status_pill}\n"
        f'          <span class="dir-domain-pill">{html.escape(domain)}</span>\n'
        f'          <span class="mono-pill">v{html.escape(version)}</span>\n'
        f'          <span class="mono-pill">~{html.escape(str(tokens))} tok</span>\n'
        f'          <span class="mono-pill">{html.escape(runtime)}</span>\n'
        f"          {license_pill}\n"
        "        </div>\n"
        f'        <p class="dir-summary">{verification_note}</p>\n'
        '        <div class="dir-action-strip">\n'
        f'          <a class="btn btn-primary" href="{explorer_href}">Open in Interactive Explorer</a>\n'
        f'          <a class="btn btn-secondary" href="{zip_href}" download>Download .zip</a>\n'
        f'          <a class="btn btn-secondary" href="{raw_href}">Raw SKILL.md</a>\n'
        f'          <a class="btn btn-secondary" href="{manifest_href}">JSON Manifest</a>\n'
        f"          {repo_link_html}\n"
        "        </div>\n"
        "      </div>\n"
        "    </section>\n"
        '    <div class="container dir-container dir-content">\n'
        f"{boundaries_html}"
        '      <section class="dir-section" aria-labelledby="installHeading">\n'
        '        <h2 class="dir-h2" id="installHeading">Install &amp; pin</h2>\n'
        '        <p class="dir-summary">Install directly with <code>npx skills</code> into Claude Code, Cursor, Copilot, Windsurf, Codex, Gemini CLI, or Antigravity — or run the zero-Node Python CLI for strict SHA-256 lockfile verification.</p>\n'
        '        <div class="code-window">\n'
        '          <div class="code-window-header">\n'
        '            <div class="code-window-meta">\n'
        '              <span class="code-window-title">npx skills (one-line install)</span>\n'
        '              <span class="code-window-tokens">shell</span>\n'
        "            </div>\n"
        '            <button class="btn btn-sm" type="button" data-copy-target="npxInstallCmd">\n'
        '              <span data-copy-label>Copy</span>\n'
        "            </button>\n"
        "          </div>\n"
        f'          <pre class="code-window-pre wrap"><code id="npxInstallCmd">{html.escape(npx_cmd)}</code></pre>\n'
        "        </div>\n"
        '        <div class="code-window">\n'
        '          <div class="code-window-header">\n'
        '            <div class="code-window-meta">\n'
        '              <span class="code-window-title">Python CLI + SHA-256</span>\n'
        '              <span class="code-window-tokens">shell</span>\n'
        "            </div>\n"
        '            <button class="btn btn-sm" type="button" data-copy-target="installCmd">\n'
        '              <span data-copy-label>Copy</span>\n'
        "            </button>\n"
        "          </div>\n"
        f'          <pre class="code-window-pre wrap"><code id="installCmd">{html.escape(install_cmd)}</code></pre>\n'
        "        </div>\n"
        '        <div class="dir-hash-list" aria-label="SHA-256 verification digests">\n'
        '          <div class="dir-hash-row">\n'
        '            <span class="dir-hash-label">skill_md_sha256</span>\n'
        f'            <span class="dir-hash-value">{html.escape(str(skill["skill_md_sha256"]))}</span>\n'
        "          </div>\n"
        '          <div class="dir-hash-row">\n'
        '            <span class="dir-hash-label">archive_sha256</span>\n'
        f'            <span class="dir-hash-value">{html.escape(str(skill["archive_sha256"]))}</span>\n'
        "          </div>\n"
        "        </div>\n"
        "      </section>\n"
        f"{example_html}"
        '      <section class="dir-section" aria-labelledby="filesHeading">\n'
        '        <div class="dir-section-head">\n'
        '          <h2 class="dir-h2" id="filesHeading">Package files</h2>\n'
        f'          <span class="mono-pill">{len(files)} files</span>\n'
        "        </div>\n"
        '        <ul class="dir-file-list">\n'
        f"{files_items}\n"
        "        </ul>\n"
        "      </section>\n"
        f"{related_html}"
        '      <section class="dir-section" aria-labelledby="contractHeading">\n'
        '        <div class="dir-section-head">\n'
        '          <h2 class="dir-h2" id="contractHeading">Contract preview (SKILL.md)</h2>\n'
        f'          <span class="mono-pill">{html.escape(str(skill["line_count"]))} lines</span>\n'
        "        </div>\n"
        f'        <pre class="dir-contract-pre"><code>{escaped_contract}</code></pre>\n'
        "      </section>\n"
        "    </div>\n"
        "  </main>\n"
        f"{footer}\n"
        f"{_render_static_script()}\n"
        "</body>\n"
        "</html>\n"
    )


def render_domain_page(
    *,
    domain: str,
    domain_description: str,
    domain_skills: List[Dict[str, Any]],
    all_domains: List[str],
    pack_url: str,
    site_url: str,
    repo_url: str,
    sponsor_url: str,
    css_ver: str,
    used_descriptions: Set[str],
) -> str:
    rel_root = "../../"
    domain_title = format_domain_title(domain)
    count = len(domain_skills)
    canonical_url = f"{site_url}domains/{domain}/"
    title = f"{domain_title} Agent Skills ({count}) \u2014 SkillHall"
    base_desc = domain_description or f"Contract-verified {domain_title.lower()} agent skills."
    description = _ensure_unique_meta_description(
        base_desc,
        suffix=f"{count} {domain} skills in SkillHall.",
        pad="Vendor-free, linted, and SHA-256 pinned for agent workflows.",
        used=used_descriptions,
        unique_tag=domain,
    )

    jsonld_payload = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "name": f"{domain_title} Agent Skills",
                "description": base_desc,
                "url": canonical_url,
                "mainEntity": {
                    "@type": "ItemList",
                    "numberOfItems": count,
                    "itemListElement": [
                        {
                            "@type": "ListItem",
                            "position": idx,
                            "name": str(s["name"]),
                            "url": f"{site_url}skills/{s['domain']}/{s['name']}/",
                        }
                        for idx, s in enumerate(domain_skills, start=1)
                    ],
                },
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "SkillHall",
                        "item": site_url,
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": domain,
                        "item": canonical_url,
                    },
                ],
            },
        ],
    }

    head = _render_static_head(
        title=title,
        description=description,
        canonical_url=canonical_url,
        site_url=site_url,
        rel_root=rel_root,
        css_ver=css_ver,
        og_type="website",
        og_image_alt=SOCIAL_IMAGE_ALT,
        jsonld_payload=jsonld_payload,
    )
    navbar = _render_static_navbar(rel_root, repo_url, sponsor_url)
    footer = _render_static_footer(rel_root, repo_url, sponsor_url, domain=domain)
    cards_html = "\n".join(_render_skill_card(s, rel_root) for s in domain_skills)
    verification_badge = _quality_summary_badge_html(domain_skills)
    other_links = "\n".join(
        f'          <a class="dir-related-link" data-domain="{html.escape(d, quote=True)}" '
        f'href="{html.escape(f"{rel_root}domains/{d}/index.html", quote=True)}">{html.escape(format_domain_title(d))}</a>'
        for d in sorted(all_domains)
        if d != domain
    )
    noun = "skill" if count == 1 else "skills"

    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        f"{head}\n"
        '<body id="top">\n'
        f"{navbar}\n"
        f'  <main data-domain="{html.escape(domain, quote=True)}">\n'
        '    <section class="hero dir-hero" aria-labelledby="domainTitle">\n'
        '      <div class="hero-grid-bg" aria-hidden="true"></div>\n'
        '      <div class="container dir-container">\n'
        '        <nav class="dir-breadcrumb" aria-label="Breadcrumb">\n'
        f'          <a href="{html.escape(rel_root + "index.html", quote=True)}">Registry</a>\n'
        '          <span aria-hidden="true">/</span>\n'
        f'          <span aria-current="page">{html.escape(domain)}</span>\n'
        "        </nav>\n"
        '        <span class="bookplate editorial-bookplate" aria-hidden="true"></span>\n'
        f'        <h1 class="dir-title" id="domainTitle">{html.escape(domain_title)} Agent Skills</h1>\n'
        f'        <p class="dir-summary">{html.escape(base_desc)}</p>\n'
        '        <div class="dir-meta-row">\n'
        f'          <span class="dir-domain-pill">{html.escape(domain)}</span>\n'
        f'          <span class="mono-pill">{count} {noun}</span>\n'
        f"          {verification_badge}\n"
        "        </div>\n"
        '        <div class="dir-action-strip">\n'
        f'          <a class="btn btn-primary" href="{html.escape(f"{rel_root}?domain={domain}", quote=True)}">Filter in Interactive Explorer</a>\n'
        f'          <a class="btn btn-secondary" href="{html.escape(f"{rel_root}{pack_url}", quote=True)}" download>Download Domain Pack (.zip)</a>\n'
        "        </div>\n"
        "      </div>\n"
        "    </section>\n"
        '    <div class="container dir-container dir-content">\n'
        '      <section class="dir-section" aria-labelledby="domainSkillsHeading">\n'
        f'        <h2 class="dir-h2" id="domainSkillsHeading">Published {html.escape(domain)} skills</h2>\n'
        '        <div class="dir-card-grid">\n'
        f"{cards_html}\n"
        "        </div>\n"
        "      </section>\n"
        '      <section class="dir-section" aria-labelledby="otherDomainsHeading">\n'
        '        <h2 class="dir-h2" id="otherDomainsHeading">Browse other domains</h2>\n'
        '        <div class="dir-crosslinks">\n'
        f"{other_links}\n"
        "        </div>\n"
        "      </section>\n"
        "    </div>\n"
        "  </main>\n"
        f"{footer}\n"
        f"{_render_static_script()}\n"
        "</body>\n"
        "</html>\n"
    )


def render_pack_page(
    *,
    pack: Dict[str, Any],
    pack_skills: List[Dict[str, Any]],
    all_packs: List[Dict[str, Any]],
    site_url: str,
    repo_url: str,
    sponsor_url: str,
    css_ver: str,
    used_descriptions: Set[str],
) -> str:
    rel_root = "../../"
    pack_id = str(pack["id"]).strip()
    pack_title = str(pack["title"]).strip()
    pack_desc = _collapse_ws(str(pack.get("description", "")))
    count = len(pack_skills)
    total_tokens = int(pack.get("total_token_estimate", sum(int(s["token_estimate"]) for s in pack_skills)))
    canonical_url = f"{site_url}packs/{pack_id}/"
    title = f"{pack_title} Bundle \u2014 SkillHall"
    description = _ensure_unique_meta_description(
        pack_desc or f"Curated {pack_title} project bundle of portable agent skills.",
        suffix=f"({count} skills, ~{total_tokens} tok).",
        pad="Contract-verified and SHA-256 pinned in SkillHall.",
        used=used_descriptions,
        unique_tag=pack_id,
    )

    jsonld_payload = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "name": f"{pack_title} Bundle",
                "description": pack_desc,
                "url": canonical_url,
                "mainEntity": {
                    "@type": "ItemList",
                    "numberOfItems": count,
                    "itemListElement": [
                        {
                            "@type": "ListItem",
                            "position": idx,
                            "name": str(s["id"]),
                            "url": f"{site_url}skills/{s['domain']}/{s['name']}/",
                        }
                        for idx, s in enumerate(pack_skills, start=1)
                    ],
                },
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "SkillHall",
                        "item": site_url,
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": pack_title,
                        "item": canonical_url,
                    },
                ],
            },
        ],
    }

    head = _render_static_head(
        title=title,
        description=description,
        canonical_url=canonical_url,
        site_url=site_url,
        rel_root=rel_root,
        css_ver=css_ver,
        og_type="website",
        og_image_alt=SOCIAL_IMAGE_ALT,
        jsonld_payload=jsonld_payload,
    )
    navbar = _render_static_navbar(rel_root, repo_url, sponsor_url)
    footer = _render_static_footer(rel_root, repo_url, sponsor_url)

    skill_ids = [str(s["id"]) for s in pack_skills]
    explorer_href = f"{rel_root}?curated={pack_id}"
    archive_url = str(pack.get("archive_url") or "").strip()
    action_links: List[str] = []
    if archive_url:
        bundle_zip_href = f"{rel_root}{archive_url}"
        action_links.append(
            f'          <a class="btn btn-primary" href="{html.escape(bundle_zip_href, quote=True)}" download>Download Bundle (.zip)</a>'
        )
        action_links.append(
            f'          <a class="btn btn-secondary" href="{html.escape(explorer_href, quote=True)}">Open in Explorer</a>'
        )
    else:
        action_links.append(
            f'          <a class="btn btn-primary" href="{html.escape(explorer_href, quote=True)}">Open in Explorer</a>'
        )
    action_strip_html = "\n".join(action_links)

    skills_csv = ", ".join(skill_ids)
    agent_prompt = (
        f'Equip my project with the "{pack_title}" SkillHall bundle ({pack_id}). Carry out these steps now.\n'
        f"1. Inspect my current task and project, then read the bundle manifest at {site_url}api/v1/curated.json and skill index at {site_url}api/v1/index.json. Confirm the bundle ID and membership.\n"
        f"2. Evaluate these listed skills for applicability: {skills_csv}. Check use_when and do_not_use, and skip deprecated or unrelated entries.\n"
        "3. For each applicable skill, fetch its manifest and raw SKILL.md using the index URLs. Compute SHA-256 over the raw bytes and require it to match skill_md_sha256 in both the index and manifest before reading the instructions. Reject missing or mismatched pins; do not load unverifiable content.\n"
        "4. If downloading a ZIP, verify its archive_sha256 before extraction and verify each enclosed SKILL.md separately. Inspect referenced files before use; respect existing lockfile pins and record versions and hashes if installing locally.\n"
        "5. Load only the applicable contracts and follow their protocols within my authorization. If a capability is missing, ask before rechecking SkillHall or drafting a suggestion.\n"
        "6. Verify before finishing: run applicable checks or audits from the loaded contracts, cite raw verification evidence (checks run, files changed, and any remaining risks), and never claim completion without verification. Report loaded skill IDs, versions, digest checks, skipped skills, and any blockers."
    )
    combined_cli = "python cli/open_skills_cli.py install " + " ".join(skill_ids) + f" --api-index {shlex.quote(site_url + 'api/v1/index.json')}"
    cards_html = "\n".join(_render_skill_card(s, rel_root) for s in pack_skills)
    verification_badge = _quality_summary_badge_html(pack_skills)
    quality_label, _quality_key = _quality_summary(pack_skills)
    quality_meta = quality_label or f"{count} skills"
    other_packs = "\n".join(
        f'          <a class="dir-related-link" href="{html.escape(rel_root + "packs/" + str(p["id"]) + "/index.html", quote=True)}">'
        f'{html.escape(str(p["title"]))}</a>'
        for p in all_packs
        if str(p.get("id", "")).strip() != pack_id
    )
    noun = "skill" if count == 1 else "skills"

    curated_url = f"{site_url}api/v1/curated.json"
    index_url = f"{site_url}api/v1/index.json"
    audit_prompt = build_bundle_audit_prompt(pack, curated_url, index_url)
    std_note = f"Standard prompt ({count} skills) \u2014 loads all applicable contracts in one pass."
    audit_note = f"Audit prompt ({count} skills) \u2014 strict read-only inspection with severity-ranked findings and zero file edits."
    prompt_payload: Dict[str, Any] = {
        "standard": agent_prompt,
        "audit": audit_prompt,
        "notes": {"standard": std_note, "audit": audit_note},
        "meta": {"standard": quality_meta, "audit": f"{count} skills \u00b7 read-only"},
    }
    default_prompt = agent_prompt
    default_window_meta = quality_meta
    default_note = std_note
    exp_raw = pack.get("exploration") if isinstance(pack.get("exploration"), dict) else None
    exp_meta = exp_raw if exp_raw and isinstance(exp_raw.get("phases"), dict) and exp_raw.get("phases") else None
    exploration_badge = ""
    explore_tab_html = ""
    explore_controls_inner_html = ""
    if exp_meta:
        profile = str(exp_meta.get("profile") or "dialectic").strip().lower()
        if profile not in EXPLORATION_PROFILE_RULES:
            profile = "dialectic"
        profile_cfg = EXPLORATION_PROFILE_RULES[profile]
        profile_label = profile_cfg["label"]
        src_default = str(exp_meta.get("sources_default", "foils"))
        exp_tok = int(exp_meta.get("exploration_token_estimate", 0))
        max_phase = int(exp_meta.get("max_phase_skills", 1))
        phase_count = len(exp_meta.get("phases") or {})
        source_labels = {
            "closed-book": "my notes only",
            "foils": "rival views",
            "web-sourced": "web & sources",
        }
        default_source_label = source_labels.get(src_default, "rival views")
        exp_note = f"Staged workflow \u00b7 {profile_label} ({phase_count} stages, peak {max_phase} active per stage) \u2014 {profile_cfg['goal']}"
        prompt_payload["exploration"] = {
            choice: build_bundle_exploration_prompt(pack, curated_url, index_url, choice)
            for choice in ("bundle-default", "closed-book", "foils", "web-sourced")
        }
        prompt_payload["notes"]["exploration"] = exp_note
        prompt_payload["notes"]["standard"] = f"Single-pass prompt ({count} skills) \u2014 loads all applicable contracts in one pass."
        default_prompt = prompt_payload["exploration"]["bundle-default"]
        default_window_meta = f"{phase_count} stages \u00b7 peak {max_phase} skills/stage"
        default_note = exp_note
        prompt_payload["source_help"] = {
            "bundle-default": f"Auto (recommended): this bundle defaults to {default_source_label}. Override here if you want a different policy.",
            "closed-book": "My notes only (no web): candidates come from reasoning and the files you supply, with no web research.",
            "foils": "Rival views (no web): alternatives from model knowledge are labeled as candidates only, and nothing becomes your position until you adopt it.",
            "web-sourced": "Web & sources allowed: web research can inform exploration with citations, but nothing external becomes your position without your explicit adoption.",
        }
        prompt_payload["meta"] = {
            "exploration": f"{phase_count} stages \u00b7 peak {max_phase} skills/stage",
            "audit": f"{count} skills \u00b7 read-only",
            "standard": quality_meta + " \u00b7 single-pass",
        }
        explore_tab_html = (
            '              <button class="pack-mode-tab" id="packModeExplorationBtn" type="button" aria-pressed="true">Staged workflow (default)</button>\n'
        )
        explore_controls_inner_html = (
            '          <div class="pack-exploration-controls" id="packExplorationControls">\n'
            '            <label class="sr-only" for="packExplorationSources">Exploration source policy</label>\n'
            '            <select class="pack-exploration-select" id="packExplorationSources" aria-describedby="packExplorationSourcesHelp">\n'
            '              <option value="bundle-default">Sources: Auto (recommended)</option>\n'
            '              <option value="closed-book">Sources: My notes only (no web)</option>\n'
            '              <option value="foils">Sources: Rival views (no web)</option>\n'
            '              <option value="web-sourced">Sources: Web &amp; sources allowed</option>\n'
            '            </select>\n'
            '            <p class="exploration-sources-help" id="packExplorationSourcesHelp"></p>\n'
            '          </div>\n'
        )

    prompt_json = json.dumps(prompt_payload, ensure_ascii=False).replace("<", "\\u003c")
    if exp_meta:
        mode_tabs_html = (
            f"{explore_tab_html}"
            '              <button class="pack-mode-tab" id="packModeAuditBtn" type="button" aria-pressed="false">Audit (read-only)</button>\n'
            '              <button class="pack-mode-tab" id="packModeStandardBtn" type="button" aria-pressed="false">Single-pass</button>\n'
        )
    else:
        mode_tabs_html = (
            '              <button class="pack-mode-tab" id="packModeStandardBtn" type="button" aria-pressed="true">Standard prompt</button>\n'
            '              <button class="pack-mode-tab" id="packModeAuditBtn" type="button" aria-pressed="false">Audit (read-only)</button>\n'
        )
    exploration_controls_html = (
        '        <div class="pack-mode-bar" id="packExplorationBox">\n'
        '          <div class="pack-mode-head">\n'
        '            <div class="pack-mode-tabs" role="group" aria-label="Prompt mode">\n'
        f"{mode_tabs_html}"
        '            </div>\n'
        '          </div>\n'
        f"{explore_controls_inner_html}"
        f'          <p class="pack-exploration-note" id="packExplorationNote">{html.escape(default_note)}</p>\n'
        '        </div>\n'
    )
    advanced_summary_text = (
        "Prompt options (read-only audit, single-pass, source policy)"
        if exp_meta
        else "Prompt options (read-only audit)"
    )
    advanced_modes_html = (
        '        <details class="pack-advanced-modes" id="packAdvancedModes">\n'
        f'          <summary class="pack-advanced-summary"><span>{advanced_summary_text}</span>'
        '<svg class="pack-advanced-chevron" viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path d="M4.25 6.25L8 10l3.75-3.75"/></svg></summary>\n'
        f"{exploration_controls_html}"
        "        </details>\n"
    )
    exploration_variants_script = (
        f'        <script type="application/json" id="packPromptVariants">{prompt_json}</script>\n'
    )

    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        f"{head}\n"
        '<body id="top">\n'
        f"{navbar}\n"
        "  <main>\n"
        '    <section class="hero dir-hero" aria-labelledby="packTitle">\n'
        '      <div class="hero-grid-bg" aria-hidden="true"></div>\n'
        '      <div class="container dir-container">\n'
        '        <nav class="dir-breadcrumb" aria-label="Breadcrumb">\n'
        f'          <a href="{html.escape(rel_root + "index.html", quote=True)}">Registry</a>\n'
        '          <span aria-hidden="true">/</span>\n'
        f'          <span aria-current="page">{html.escape(pack_title)}</span>\n'
        "        </nav>\n"
        '        <span class="bookplate editorial-bookplate bookplate-bundle" aria-hidden="true"></span>\n'
        f'        <h1 class="dir-title" id="packTitle">{html.escape(pack_title)} Bundle</h1>\n'
        f'        <p class="dir-summary">{html.escape(pack_desc)}</p>\n'
        '        <div class="dir-meta-row">\n'
        f'          <span class="mono-pill">{count} {noun}</span>\n'
        f'          <span class="mono-pill">~{total_tokens} tok total</span>\n'
        f"          {exploration_badge}"
        f"          {verification_badge}\n"
        "        </div>\n"
        '        <div class="dir-action-strip">\n'
        f"{action_strip_html}\n"
        "        </div>\n"
        "      </div>\n"
        "    </section>\n"
        '    <div class="container dir-container dir-content">\n'
        '      <section class="dir-section" aria-labelledby="packInstallHeading">\n'
        '        <h2 class="dir-h2" id="packInstallHeading">Install or load this bundle</h2>\n'
        '        <p class="dir-summary">Paste the agent prompt into any AI coding assistant, or install every skill in this bundle via the CLI below.</p>\n'
        '        <div class="code-window">\n'
        '          <div class="code-window-header">\n'
        '            <div class="code-window-meta">\n'
        '              <span class="code-window-title" id="packPromptWindowTitle">Agent Prompt</span>\n'
        f'              <span class="code-window-tokens" id="packPromptWindowMeta">{html.escape(default_window_meta)}</span>\n'
        "            </div>\n"
        '            <button class="btn btn-sm" type="button" data-copy-target="packAgentPrompt">\n'
        '              <span data-copy-label>Copy</span>\n'
        "            </button>\n"
        "          </div>\n"
        f'          <pre class="code-window-pre wrap"><code id="packAgentPrompt">{html.escape(default_prompt)}</code></pre>\n'
        "        </div>\n"
        f"{advanced_modes_html}"
        f"{exploration_variants_script}"
        '        <div class="code-window">\n'
        '          <div class="code-window-header">\n'
        '            <div class="code-window-meta">\n'
        '              <span class="code-window-title">One-line CLI install</span>\n'
        '              <span class="code-window-tokens">shell</span>\n'
        "            </div>\n"
        '            <button class="btn btn-sm" type="button" data-copy-target="packInstallCmd">\n'
        '              <span data-copy-label>Copy</span>\n'
        "            </button>\n"
        "          </div>\n"
        f'          <pre class="code-window-pre wrap"><code id="packInstallCmd">{html.escape(combined_cli)}</code></pre>\n'
        "        </div>\n"
        "      </section>\n"
        '      <section class="dir-section" aria-labelledby="packSkillsHeading">\n'
        f'        <h2 class="dir-h2" id="packSkillsHeading">Included skills ({count})</h2>\n'
        '        <div class="dir-card-grid">\n'
        f"{cards_html}\n"
        "        </div>\n"
        "      </section>\n"
        '      <section class="dir-section" aria-labelledby="otherPacksHeading">\n'
        '        <h2 class="dir-h2" id="otherPacksHeading">More project bundles</h2>\n'
        '        <div class="dir-crosslinks">\n'
        f"{other_packs}\n"
        "        </div>\n"
        "      </section>\n"
        "    </div>\n"
        "  </main>\n"
        f"{footer}\n"
        f"{_render_static_script()}\n"
        "</body>\n"
        "</html>\n"
    )


def render_theme_page(
    theme: Dict[str, Any],
    packs_by_id: Dict[str, Dict[str, Any]],
    site_url: str,
    repo_url: str,
    sponsor_url: str,
    css_ver: str,
    used_descriptions: Set[str],
) -> str:
    rel_root = "../../"
    theme_id = theme["id"]
    title = theme["title"]
    description = theme["description"]
    canonical = f"{site_url}themes/{theme_id}/"
    pack_ids = [pack_id for group in theme["groups"] for pack_id in group["pack_ids"]]
    meta_description = _ensure_unique_meta_description(
        description,
        suffix=f"({len(pack_ids)} project bundles).",
        pad="Explore portable SkillHall project skills.",
        used=used_descriptions,
        unique_tag=theme_id,
    )
    head = _render_static_head(
        title=f"{title} Bundles — SkillHall",
        description=meta_description,
        canonical_url=canonical,
        site_url=site_url,
        rel_root=rel_root,
        css_ver=css_ver,
        og_type="website",
        og_image_alt=SOCIAL_IMAGE_ALT,
        jsonld_payload={
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"{title} Bundles",
            "description": description,
            "url": canonical,
            "mainEntity": {
                "@type": "ItemList",
                "numberOfItems": len(pack_ids),
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": position,
                        "name": packs_by_id[pack_id]["title"],
                        "url": f"{site_url}packs/{pack_id}/",
                    }
                    for position, pack_id in enumerate(pack_ids, start=1)
                ],
            },
        },
    )
    sections = []
    for group in theme["groups"]:
        cards = []
        for pack_id in group["pack_ids"]:
            pack = packs_by_id[pack_id]
            href = html.escape(f"{rel_root}packs/{pack_id}/index.html", quote=True)
            cards.append(
                '<article class="dir-skill-card">'
                f'<h3 class="dir-skill-card-title"><a href="{href}">{html.escape(pack["title"])}</a></h3>'
                f'<p class="dir-skill-card-desc">{html.escape(pack["description"])}</p>'
                f'<div class="dir-skill-card-meta">{pack["skill_count"]} skills · ~{pack["total_token_estimate"]} tok</div>'
                '</article>'
            )
        sections.append(
            f'<section class="dir-section"><h2 class="dir-h2">{html.escape(group["title"])}</h2>'
            '<div class="dir-card-grid">' + "".join(cards) + "</div></section>"
        )
    return (
        '<!doctype html><html lang="en">' + head + '<body id="top">'
        + _render_static_navbar(rel_root, repo_url, sponsor_url)
        + '<main><section class="hero dir-hero"><div class="container dir-container">'
        + f'<nav class="dir-breadcrumb" aria-label="Breadcrumb"><a href="{rel_root}?tab=bundles">Bundle themes</a>'
        + f'<span aria-hidden="true">/</span><span aria-current="page">{html.escape(title)}</span></nav>'
        + '<span class="bookplate editorial-bookplate bookplate-bundle" aria-hidden="true"></span>'
        + f'<h1 class="dir-title">{html.escape(title)}</h1>'
        + f'<p class="dir-summary">{html.escape(description)}</p>'
        + f'<div class="dir-meta-row"><span class="mono-pill">{len(pack_ids)} bundles</span></div>'
        + f'<div class="dir-action-strip"><a class="btn btn-primary" href="{rel_root}?tab=bundles&amp;theme={html.escape(theme_id, quote=True)}">Browse interactive bundles</a></div>'
        + '</div></section><div class="container dir-container dir-content">'
        + "".join(sections)
        + '</div></main>' + _render_static_footer(rel_root, repo_url, sponsor_url)
        + _render_static_script() + '</body></html>'
    )


def build_jsonld_script(
    site_url: str,
    generated_at: str,
    skills: List[Dict[str, Any]],
) -> str:
    item_list_elements: List[Dict[str, Any]] = []
    for position, skill in enumerate(skills, start=1):
        skill_id = str(skill["id"])
        item_list_elements.append(
            {
                "@type": "ListItem",
                "position": position,
                "item": {
                    "@type": "SoftwareSourceCode",
                    "name": str(skill["name"]),
                    "identifier": skill_id,
                    "version": str(skill["version"]),
                    "description": str(skill["summary"]),
                    "url": f"{site_url}skills/{skill['domain']}/{skill['name']}/",
                    "codeRepository": REPO_URL,
                },
            }
        )

    payload = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "name": SITE_NAME,
                "url": site_url,
                "description": SITE_SUBTITLE,
                "potentialAction": {
                    "@type": "SearchAction",
                    "target": {
                        "@type": "EntryPoint",
                        "urlTemplate": f"{site_url}?q={{search_term_string}}",
                    },
                    "query-input": "required name=search_term_string",
                },
            },
            {
                "@type": "DataCatalog",
                "name": "SkillHall Agent Skill Registry",
                "url": site_url,
                "license": "https://opensource.org/licenses/MIT",
            },
            {
                "@type": "ItemList",
                "name": "SkillHall Canonical Skills",
                "numberOfItems": len(skills),
                "itemListElement": item_list_elements,
            },
        ],
    }
    serialized = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{serialized}</script>'


def build_noscript_catalog(
    skills: List[Dict[str, Any]],
    domains: Optional[List[str]] = None,
    packs: Optional[List[Dict[str, Any]]] = None,
    themes: Optional[List[Dict[str, Any]]] = None,
) -> str:
    sections: List[str] = []
    if domains:
        domain_items = "\n".join(
            f'      <li><a href="domains/{html.escape(d, quote=True)}/index.html">{html.escape(format_domain_title(d))}</a></li>'
            for d in sorted(domains)
        )
        sections.append("    <h3>Domains</h3>\n    <ul>\n" + domain_items + "\n    </ul>")
    if themes:
        theme_items = "\n".join(
            f'      <li><a href="themes/{html.escape(t["id"], quote=True)}/index.html">{html.escape(t["title"])}</a></li>'
            for t in themes
        )
        sections.append("    <h3>Project Bundle Themes</h3>\n    <ul>\n" + theme_items + "\n    </ul>")
    if packs:
        pack_items = "\n".join(
            f'      <li><a href="packs/{html.escape(str(p["id"]), quote=True)}/index.html">{html.escape(str(p["title"]))}</a></li>'
            for p in packs
            if str(p.get("id", "")).strip() and str(p.get("status", "active")).strip().lower() != "draft"
        )
        if pack_items:
            sections.append("    <h3>Starter Packs</h3>\n    <ul>\n" + pack_items + "\n    </ul>")

    items: List[str] = []
    for skill in skills:
        domain = html.escape(str(skill["domain"]), quote=True)
        name = html.escape(str(skill["name"]), quote=True)
        version = html.escape(str(skill["version"]), quote=True)
        summary = html.escape(" ".join(str(skill["summary"]).split()), quote=True)
        tokens = html.escape(str(skill["token_estimate"]), quote=True)
        page_url = html.escape(f"skills/{skill['domain']}/{skill['name']}/index.html", quote=True)
        items.append(
            f'      <li><a href="{page_url}">{domain}/{name}</a> '
            f'<span>({domain}, v{version}, ~{tokens} tok)</span> &mdash; {summary}</li>'
        )
    list_html = "\n".join(items)
    sections.append("    <h3>All Skills</h3>\n    <ul>\n" + list_html + "\n    </ul>")
    subtitle_esc = html.escape(SITE_SUBTITLE, quote=True)
    return (
        "<noscript>\n"
        '  <section class="noscript-catalog">\n'
        "    <h2>SkillHall Canonical Skills</h2>\n"
        f"    <p>{subtitle_esc}</p>\n"
        + "\n".join(sections)
        + "\n  </section>\n"
        "</noscript>"
    )


def enrich_index_html(
    index_path: Path,
    site_url: str,
    generated_at: str,
    skills: List[Dict[str, Any]],
    domains: Optional[List[str]] = None,
    packs: Optional[List[Dict[str, Any]]] = None,
    themes: Optional[List[Dict[str, Any]]] = None,
) -> None:
    if not index_path.is_file():
        return
    raw_bytes = index_path.read_bytes()
    has_bom = raw_bytes.startswith(b"\xef\xbb\xbf")
    text = (raw_bytes[3:] if has_bom else raw_bytes).decode("utf-8")

    updated = text
    if SITE_URL_PLACEHOLDER in updated:
        updated = updated.replace(SITE_URL_PLACEHOLDER, site_url)
    if JSONLD_PLACEHOLDER in updated:
        updated = updated.replace(
            JSONLD_PLACEHOLDER,
            build_jsonld_script(site_url, generated_at, skills),
        )
    if NOSCRIPT_PLACEHOLDER in updated:
        updated = updated.replace(
            NOSCRIPT_PLACEHOLDER,
            build_noscript_catalog(skills, domains=domains, packs=packs, themes=themes),
        )

    if updated != text or has_bom:
        write_text_utf8(index_path, updated)


def assemble(
    out_dir: Path,
    rebuild_catalog: bool = False,
    site_url: str = DEFAULT_SITE_URL,
    curated_path: Optional[Path] = None,
    repo_owner: str = DEFAULT_REPO_OWNER,
    repo_name: str = DEFAULT_REPO_NAME,
) -> Dict[str, Any]:
    site_url = normalize_site_url(site_url)
    repo_owner = str(repo_owner).strip()
    repo_name = str(repo_name).strip()
    if not repo_owner:
        raise ValueError("repo_owner must not be empty")
    if not repo_name:
        raise ValueError("repo_name must not be empty")
    repo_url = f"https://github.com/{repo_owner}/{repo_name}"
    dist_dir = REPO_ROOT / "dist"
    skills_root = REPO_ROOT / "skills"

    # Run deduplication & lineage validation before modifying dist/ or out_dir.
    # Print warnings/blockers exactly once.
    if rebuild_catalog or not (dist_dir / "catalog.json").is_file():
        run_build_catalog(curated_path=curated_path)
        scanned = build_catalog.scan_skills(skills_root)
        dedup = build_catalog.validate_curation_and_dedup(skills_root, scanned, curated_path=curated_path)
    else:
        scanned = build_catalog.scan_skills(skills_root)
        dedup = build_catalog.validate_curation_and_dedup(skills_root, scanned, curated_path=curated_path)
        build_catalog.emit_validation_messages(dedup)
        if dedup["blockers"]:
            raise build_catalog.CurationValidationError(dedup["blockers"], dedup["warnings"])

    overlap_map = dedup.get("overlap_map", {})
    curated_raw = dedup.get("curated") if isinstance(dedup.get("curated"), dict) else {}

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    generated_at = utc_now_iso()
    policy = lint_skill.load_naming_policy(REPO_ROOT / "skills")
    domain_descriptions = load_domain_descriptions()

    # 1. Frontend assets & GitHub Pages marker (skip authoring docs).
    copy_tree(REPO_ROOT / "site", out_dir, exclude_rel_paths=EXCLUDED_SITE_FILES)
    write_text_utf8(out_dir / ".nojekyll", "")

    # 2. Archives & all-skills bundle.
    copy_tree(dist_dir / "archives", out_dir / "archives")
    all_skills_zip_rel = "archives/all-skills.zip"
    all_skills_zip_path = out_dir / all_skills_zip_rel
    make_all_skills_zip(REPO_ROOT / "skills", all_skills_zip_path)
    all_skills_sha256 = sha256_file(all_skills_zip_path)

    # 3. Load base catalog from dist/catalog.json.
    base_catalog = json.loads((dist_dir / "catalog.json").read_text(encoding="utf-8"))
    raw_skills = list(base_catalog.get("skills", []))
    raw_skills.sort(key=lambda e: (str(e.get("domain", "")), str(e.get("name", ""))))
    known_skill_ids = {
        f"{str(entry['domain']).strip()}/{str(entry['name']).strip()}"
        for entry in raw_skills
    }
    overlaps_by_skill = build_allowed_overlaps_index(curated_raw, known_skill_ids)

    api_dir = out_dir / "api" / "v1"
    api_dir.mkdir(parents=True, exist_ok=True)

    api_skills: List[Dict[str, Any]] = []
    verification_status_skills: List[Dict[str, Any]] = []
    compat_skills: List[Dict[str, Any]] = []
    skill_render_data: Dict[str, Dict[str, Any]] = {}
    ndjson_lines: List[str] = []
    by_domain: Dict[str, List[Dict[str, Any]]] = {}
    by_tag_slug: Dict[str, Dict[str, Any]] = {}

    for raw_entry in raw_skills:
        domain = str(raw_entry["domain"]).strip()
        name = str(raw_entry["name"]).strip()
        version = str(raw_entry.get("version", "0.0.0")).strip()
        skill_id = f"{domain}/{name}"
        skill_rel_path = normalize_relative_url(raw_entry["path"])
        archive_url = normalize_relative_url(raw_entry["archive_url"])
        skill_dir = REPO_ROOT / skill_rel_path
        src_skill_md = skill_dir / "SKILL.md"

        if not src_skill_md.is_file():
            raise FileNotFoundError(f"Canonical SKILL.md not found for {skill_id}: {src_skill_md}")

        # Exact raw byte copy to api/v1/skills/<domain>/<name>/SKILL.md.
        raw_skill_url = f"api/v1/skills/{domain}/{name}/SKILL.md"
        dst_skill_md = out_dir / raw_skill_url
        dst_skill_md.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_skill_md, dst_skill_md)

        raw_bytes = src_skill_md.read_bytes()
        skill_md_sha256 = sha256_bytes(raw_bytes)
        text_bytes = raw_bytes[3:] if raw_bytes.startswith(b"\xef\xbb\xbf") else raw_bytes
        skill_md_text = text_bytes.decode("utf-8")

        fm, _body, _fm_errors = lint_skill.parse_frontmatter(skill_md_text)
        fm_desc = str(fm.get("description") or raw_entry.get("summary") or f"Skill: {name}").strip()
        tags = sorted({str(t).strip() for t in raw_entry.get("tags", []) if str(t).strip()})

        use_when, do_not_use = parse_use_boundaries(fm_desc)
        token_estimate = max(1, len(skill_md_text) // 4)
        line_count = len(skill_md_text.splitlines())
        runtime_footprint = _runtime_footprint(skill_dir)
        verification, gate7_matrix = evaluate_verification(skill_dir, skill_md_sha256, policy)

        copied_archive_path = out_dir / archive_url
        if not copied_archive_path.is_file():
            raise FileNotFoundError(f"Copied archive not found for {skill_id}: {copied_archive_path}")
        archive_sha256 = sha256_file(copied_archive_path)

        manifest_url = f"api/v1/skills/{domain}/{name}.json"
        lineage_meta = overlap_map.get(skill_id, {})
        depth_tier = compute_depth_tier(skill_dir)
        entry_status = _status_from_frontmatter(fm, lint_status=verification["lint_status"])
        entry_quality = compute_quality_badge(
            verification.get("tier"), depth_tier, verification.get("lint_status"), entry_status
        )

        api_entry: Dict[str, Any] = {
            "id": skill_id,
            "name": name,
            "domain": domain,
            "version": version,
            "summary": fm_desc,
            "tags": tags,
            "use_when": use_when,
            "do_not_use": do_not_use,
            "token_estimate": token_estimate,
            "line_count": line_count,
            "runtime_footprint": runtime_footprint,
            "verification": verification,
            "status": entry_status,
            "lint_status": verification["lint_status"],
            "verification_tier": verification["tier"],
            "depth_tier": depth_tier,
            "quality_badge": entry_quality["quality_badge"],
            "quality_badge_key": entry_quality["quality_badge_key"],
            "quality_rank": entry_quality["quality_rank"],
            "job_id": lineage_meta.get("job_id"),
            "related": list(lineage_meta.get("related", [])),
            "overlaps": list(overlaps_by_skill.get(skill_id, [])),
            "deprecated": bool(lineage_meta.get("deprecated", False)),
            "replaced_by": lineage_meta.get("replaced_by"),
            "skill_md_sha256": skill_md_sha256,
            "archive_sha256": archive_sha256,
            "manifest_url": manifest_url,
            "skill_url": raw_skill_url,
            "archive_url": archive_url,
        }
        api_skills.append(api_entry)
        by_domain.setdefault(domain, []).append(api_entry)

        for tag in tags:
            slug = slugify_tag(tag)
            if not slug:
                continue
            bucket = by_tag_slug.get(slug)
            if bucket is None:
                bucket = {"tag": tag, "slug": slug, "skills_by_id": {}}
                by_tag_slug[slug] = bucket
            elif tag.lower() == slug and bucket["tag"] != tag:
                bucket["tag"] = tag
            bucket["skills_by_id"][skill_id] = api_entry

        # Per-skill manifest & zero-leakage eval packet.
        coverage = collect_empirical_coverage(skill_dir, skill_md_sha256, verification, gate7_matrix)
        eval_packet = build_eval_packet(skill_dir, api_entry, coverage, generated_at)
        eval_packet_url: Optional[str] = None
        eval_task_count = 0
        trigger_val_count = 0
        if eval_packet is not None:
            eval_packet_url = f"api/v1/eval-packets/{domain}/{name}.json"
            write_json(out_dir / eval_packet_url, eval_packet)
            eval_task_count = len(eval_packet["step1_no_skill_tasks"])
            trigger_val_count = len(eval_packet["step3_validation_triggers_shuffled"])

        verification_status_skills.append(
            {
                "id": skill_id,
                "domain": domain,
                "name": name,
                "version": version,
                "skill_md_sha256": skill_md_sha256,
                "skill_url": raw_skill_url,
                "manifest_url": manifest_url,
                "eval_packet_url": eval_packet_url,
                "tier": coverage["status"],
                "lint_status": verification["lint_status"],
                "status": entry_status,
                "verification_tier": coverage["status"],
                "depth_tier": depth_tier,
                "quality_badge": entry_quality["quality_badge"],
                "quality_badge_key": entry_quality["quality_badge_key"],
                "quality_rank": entry_quality["quality_rank"],
                "cells_count": coverage["cells_count"],
                "covered_harnesses": coverage["covered_harnesses"],
                "covered_models": coverage["covered_models"],
                "covered_tiers": coverage["covered_tiers"],
                "covered_runs": coverage["covered_runs"],
                "missing_requirements": coverage["missing_requirements"],
                "eval_task_count": eval_task_count,
                "trigger_val_count": trigger_val_count,
                "delta_discriminating": verification["delta_discriminating"],
                "pass_k": verification["pass_k"],
                "k": verification["k"],
            }
        )

        sample_example, eval_summary = extract_eval_preview(skill_dir)
        verifier_scripts = list_verifier_scripts(skill_dir)
        skill_files = list_skill_files(skill_dir)
        manifest_payload: Dict[str, Any] = {
            "schema_version": API_SCHEMA_VERSION,
            "generated_at": generated_at,
            **api_entry,
            "files": skill_files,
            "verifier_scripts": verifier_scripts,
            "eval_summary": eval_summary,
            "sample_example": sample_example,
            "eval_packet_url": eval_packet_url,
            "empirical_coverage": coverage,
            "gate7_matrix": gate7_matrix,
            "security": {
                "pinning_required": True,
                "note": SECURITY_NOTE,
            },
        }
        write_json(out_dir / manifest_url, manifest_payload)

        # Backward-compatible catalog.json entry (strictly relative URLs).
        compat_entry: Dict[str, Any] = {
            "name": name,
            "domain": domain,
            "version": version,
            "summary": str(raw_entry.get("summary") or fm_desc).strip(),
            "tags": tags,
            "sha256": archive_sha256,
            "archive_url": archive_url,
            "path": skill_rel_path,
            "preview_url": raw_skill_url,
        }
        compat_entry.update(
            _skill_legacy_metadata(
                skill_dir,
                fm,
                line_count,
                lint_status=verification["lint_status"],
                verification_tier=verification.get("tier"),
            )
        )
        compat_skills.append(compat_entry)
        skill_render_data[skill_id] = {
            "skill_md_text": skill_md_text,
            "files": skill_files,
            "license": str(compat_entry.get("license", "")).strip(),
            "sample_example": sample_example,
            "eval_summary": eval_summary,
            "verifier_scripts": verifier_scripts,
        }

        # Backward-compatible catalog.ndjson line (strictly relative URLs).
        ndjson_entry = {
            "name": name,
            "domain": domain,
            "version": version,
            "summary": str(raw_entry.get("summary") or fm_desc).strip(),
            "tags": tags,
            "sha256": archive_sha256,
            "archive_url": archive_url,
            "path": skill_rel_path,
            "status": compat_entry.get("status"),
            "lint_status": compat_entry.get("lint_status"),
            "verification_tier": compat_entry.get("verification_tier"),
            "depth_tier": compat_entry.get("depth_tier"),
            "quality_badge": compat_entry.get("quality_badge"),
            "quality_badge_key": compat_entry.get("quality_badge_key"),
            "quality_rank": compat_entry.get("quality_rank"),
        }
        ndjson_lines.append(json.dumps(ndjson_entry, ensure_ascii=False))

    # 4. api/v1/index.json & api/v1/curated.json
    api_skills_by_id = {str(s["id"]): s for s in api_skills}
    backlog_items = load_backlog_items()
    curated_payload = build_curated_payload(
        generated_at,
        dedup,
        api_skills_by_id,
        backlog=backlog_items,
    )
    for pack in curated_payload["packs"]:
        pack_id = str(pack.get("id", "")).strip()
        status = str(pack.get("status", "active")).strip().lower() or "active"
        if pack_id and status != "draft":
            pack_zip_rel = f"archives/pack-{pack_id}.zip"
            pack_zip_path = out_dir / pack_zip_rel
            make_pack_zip(list(pack.get("skills", [])), skills_root, pack_zip_path)
            pack["archive_url"] = pack_zip_rel
            pack["archive_sha256"] = sha256_file(pack_zip_path)
            pack["page_url"] = f"packs/{pack_id}/index.html"
    write_json(api_dir / "curated.json", curated_payload)

    index_payload = {
        "schema_version": API_SCHEMA_VERSION,
        "generated_at": generated_at,
        "site": {
            "name": SITE_NAME,
            "subtitle": SITE_SUBTITLE,
            "api_version": "v1",
            "repo": {
                "owner": repo_owner,
                "name": repo_name,
                "url": repo_url,
                "issues_url": f"{repo_url}/issues/new",
                "issue_template": DEFAULT_ISSUE_TEMPLATE,
            },
        },
        "bulk": {
            "all_skills_zip": all_skills_zip_rel,
            "all_skills_sha256": all_skills_sha256,
            "curated_url": "api/v1/curated.json",
            "domains_url": "api/v1/domains.json",
            "tags_url": "api/v1/tags.json",
            "llms_txt_url": "llms.txt",
        },
        "depth_summary": compute_depth_summary(api_skills),
        "skills": api_skills,
    }
    write_json(api_dir / "index.json", index_payload)

    # 5. api/v1/domains.json & api/v1/domains/<domain>.json
    domain_summaries: List[Dict[str, Any]] = []
    for domain in sorted(by_domain.keys()):
        domain_skills = by_domain[domain]
        pack_url = f"archives/{domain}.zip"
        pack_path = out_dir / pack_url
        if not pack_path.is_file():
            raise FileNotFoundError(f"Domain pack archive not found: {pack_path}")
        pack_sha256 = sha256_file(pack_path)
        desc = domain_descriptions.get(domain, "")
        domain_url = f"api/v1/domains/{domain}.json"

        domain_summaries.append(
            {
                "domain": domain,
                "description": desc,
                "count": len(domain_skills),
                "url": domain_url,
                "pack_url": pack_url,
                "pack_sha256": pack_sha256,
            }
        )
        write_json(
            out_dir / domain_url,
            {
                "schema_version": API_SCHEMA_VERSION,
                "generated_at": generated_at,
                "domain": domain,
                "description": desc,
                "count": len(domain_skills),
                "pack_url": pack_url,
                "pack_sha256": pack_sha256,
                "skills": domain_skills,
            },
        )

    write_json(
        api_dir / "domains.json",
        {
            "schema_version": API_SCHEMA_VERSION,
            "generated_at": generated_at,
            "domains": domain_summaries,
        },
    )

    # 6. api/v1/tags.json & api/v1/tags/<slug>.json
    tag_summaries: List[Dict[str, Any]] = []
    for slug in sorted(by_tag_slug.keys()):
        bucket = by_tag_slug[slug]
        tag_skills = sorted(bucket["skills_by_id"].values(), key=lambda s: (s["domain"], s["name"]))
        tag_url = f"api/v1/tags/{slug}.json"
        tag_summaries.append(
            {
                "tag": bucket["tag"],
                "slug": slug,
                "count": len(tag_skills),
                "url": tag_url,
            }
        )
        write_json(
            out_dir / tag_url,
            {
                "schema_version": API_SCHEMA_VERSION,
                "generated_at": generated_at,
                "tag": bucket["tag"],
                "slug": slug,
                "count": len(tag_skills),
                "skills": tag_skills,
            },
        )

    write_json(
        api_dir / "tags.json",
        {
            "schema_version": API_SCHEMA_VERSION,
            "generated_at": generated_at,
            "tags": tag_summaries,
        },
    )

    # 6b. api/v1/verification-status.json & api/v1/contribute.json
    depth_summary = compute_depth_summary(verification_status_skills)
    verified_2x2_count = sum(1 for item in verification_status_skills if item["tier"] == "VERIFIED_2X2")
    in_progress_count = sum(1 for item in verification_status_skills if item["tier"] == "IN_PROGRESS")
    needs_verification_count = sum(1 for item in verification_status_skills if item["tier"] == "LAYER1_ONLY")
    write_json(
        api_dir / "verification-status.json",
        {
            "schema_version": API_SCHEMA_VERSION,
            "generated_at": generated_at,
            "summary": {
                "total_skills": len(verification_status_skills),
                "verified_2x2_count": verified_2x2_count,
                "in_progress_count": in_progress_count,
                "needs_verification_count": needs_verification_count,
                "depth_summary": depth_summary,
            },
            "depth_summary": depth_summary,
            "gate7_requirements": {
                "min_cells": 4,
                "min_harnesses": 2,
                "min_models": 2,
                "required_tiers": ["frontier|flagship", "small|quantized"],
                "min_k": GATE7_MIN_K,
                "min_regression": GATE7_MIN_REGRESSION,
                "min_trigger_precision": GATE7_MIN_TRIGGER_PR,
                "min_trigger_recall": GATE7_MIN_TRIGGER_PR,
                "max_token_ratio": GATE7_DEFAULT_TOKEN_RATIO_CEILING,
                "allowed_reasoning_efforts": ["none", "low", "medium", "high", "xhigh", "default", "unknown"],
                "deduplication_key": ["skill_id", "skill_md_sha256", "harness", "model", "reasoning_effort"],
            },
            "skills": verification_status_skills,
        },
    )

    benchmark_runner_entry = api_skills_by_id.get("core/benchmark-cell-runner")
    proposal_filer_entry = api_skills_by_id.get("core/skill-proposal-filer")
    write_json(
        api_dir / "contribute.json",
        {
            "schema_version": API_SCHEMA_VERSION,
            "generated_at": generated_at,
            "contribute_page_url": "contribute.html",
            "verification_status_url": "api/v1/verification-status.json",
            "eval_packet_url_template": "api/v1/eval-packets/<domain>/<name>.json",
            "schemas": {
                "empirical_cell_submission": "spec/empirical-cell-submission.schema.json",
                "promotion_receipt": "spec/promotion-receipt.schema.json",
            },
            "helper_skills": {
                "benchmark_cell_runner": {
                    "id": "core/benchmark-cell-runner",
                    "skill_url": benchmark_runner_entry["skill_url"] if benchmark_runner_entry else None,
                    "manifest_url": benchmark_runner_entry["manifest_url"] if benchmark_runner_entry else None,
                    "skill_md_sha256": benchmark_runner_entry["skill_md_sha256"] if benchmark_runner_entry else None,
                },
                "skill_proposal_filer": {
                    "id": "core/skill-proposal-filer",
                    "skill_url": proposal_filer_entry["skill_url"] if proposal_filer_entry else None,
                    "manifest_url": proposal_filer_entry["manifest_url"] if proposal_filer_entry else None,
                    "skill_md_sha256": proposal_filer_entry["skill_md_sha256"] if proposal_filer_entry else None,
                },
            },
            "submission_channels": {
                "benchmark_cell_issue_url": f"{repo_url}/issues/new?template=benchmark-cell.yml",
                "skill_proposal_issue_url": f"{repo_url}/issues/new?template=skill-proposal.yml",
                "repository_url": repo_url,
            },
        },
    )

    # 7. llms.txt & public Gate-7 schemas
    write_text_utf8(out_dir / "llms.txt", build_llms_txt(api_skills, curated_payload["packs"], curated_payload.get("themes")))
    spec_out_dir = out_dir / "spec"
    spec_out_dir.mkdir(parents=True, exist_ok=True)
    for schema_name in ("promotion-receipt.schema.json", "empirical-cell-submission.schema.json"):
        schema_src = REPO_ROOT / "spec" / schema_name
        if schema_src.is_file():
            shutil.copy2(schema_src, spec_out_dir / schema_name)

    # 8. Backward-compatible catalog.json & catalog.ndjson
    packs = [
        {"name": "all-skills", "label": "Download All (.zip)", "url": all_skills_zip_rel},
    ]
    for domain in sorted(by_domain.keys()):
        packs.append(
            {
                "name": domain,
                "label": f"{domain} pack",
                "url": f"archives/{domain}.zip",
            }
        )

    compat_catalog = {
        "schema_version": base_catalog.get("schema_version", "1.0"),
        "generated_at": generated_at,
        "domain_descriptions": domain_descriptions,
        "packs": packs,
        "skills": compat_skills,
    }
    write_json(out_dir / "catalog.json", compat_catalog)
    write_text_utf8(out_dir / "catalog.ndjson", "\n".join(ndjson_lines) + ("\n" if ndjson_lines else ""))

    # 9. SEO artifacts (robots.txt, sitemap.xml), programmatic static pages & HTML enrichment.
    present_secondary_pages = [
        page_name
        for page_name, _priority, _changefreq in SECONDARY_HTML_PAGES
        if (out_dir / page_name).is_file()
    ]
    active_packs = [
        pack
        for pack in curated_payload["packs"]
        if str(pack.get("id", "")).strip()
        and str(pack.get("status", "active")).strip().lower() != "draft"
    ]
    all_domains_sorted = sorted(by_domain.keys())
    css_ver = sha256_file(out_dir / "styles.css")[:10] if (out_dir / "styles.css").is_file() else ""
    js_ver = sha256_file(out_dir / "app.js")[:10] if (out_dir / "app.js").is_file() else ""
    contribute_js_ver = sha256_file(out_dir / "contribute.js")[:10] if (out_dir / "contribute.js").is_file() else ""
    nav_js_ver = sha256_file(out_dir / "nav-menu.js")[:10] if (out_dir / "nav-menu.js").is_file() else ""
    sponsor_url = DEFAULT_SPONSOR_URL

    write_text_utf8(out_dir / "robots.txt", build_robots_txt(site_url))
    write_text_utf8(
        out_dir / "sitemap.xml",
        build_sitemap_xml(
            site_url,
            generated_at,
            all_domains_sorted,
            api_skills,
            packs=active_packs,
            themes=curated_payload.get("themes"),
            include_verification="verification.html" in present_secondary_pages,
            include_contribute="contribute.html" in present_secondary_pages,
            include_about="about.html" in present_secondary_pages,
        ),
    )
    enrich_index_html(
        out_dir / "index.html",
        site_url,
        generated_at,
        api_skills,
        domains=all_domains_sorted,
        packs=active_packs,
        themes=curated_payload.get("themes"),
    )
    html_pages = ["index.html"] + list(present_secondary_pages)
    for page_name in html_pages:
        page_path = out_dir / page_name
        if not page_path.is_file():
            continue
        raw_page = page_path.read_bytes()
        page_has_bom = raw_page.startswith(b"\xef\xbb\xbf")
        page_text = (raw_page[3:] if page_has_bom else raw_page).decode("utf-8")
        page_updated = page_text.replace(SITE_URL_PLACEHOLDER, site_url)
        if css_ver:
            page_updated = page_updated.replace('href="./styles.css"', f'href="./styles.css?v={css_ver}"')
        if js_ver:
            page_updated = page_updated.replace('src="./app.js"', f'src="./app.js?v={js_ver}"')
        if contribute_js_ver:
            page_updated = page_updated.replace('src="./contribute.js"', f'src="./contribute.js?v={contribute_js_ver}"')
        if nav_js_ver:
            page_updated = page_updated.replace('src="./nav-menu.js"', f'src="./nav-menu.js?v={nav_js_ver}"')
        if page_updated != page_text or page_has_bom:
            write_text_utf8(page_path, page_updated)

    # Seed uniqueness tracker with top-level HTML page meta descriptions.
    used_descriptions: Set[str] = set()
    meta_desc_re = re.compile(r'<meta\s+name=["\']description["\']\s+content=["\']([^"\']*)["\']', re.I)
    for page_name in html_pages:
        page_path = out_dir / page_name
        if page_path.is_file():
            m = meta_desc_re.search(page_path.read_text(encoding="utf-8"))
            if m:
                used_descriptions.add(html.unescape(m.group(1)).strip())

    # 9a. Per-skill static pages: _site/skills/<domain>/<name>/index.html
    for skill in api_skills:
        sid = str(skill["id"])
        rdata = skill_render_data[sid]
        skill_html = render_skill_page(
            skill=skill,
            skill_md_text=rdata["skill_md_text"],
            files=rdata["files"],
            license_val=rdata["license"],
            site_url=site_url,
            repo_url=repo_url,
            sponsor_url=sponsor_url,
            css_ver=css_ver,
            known_skill_ids=set(api_skills_by_id.keys()),
            used_descriptions=used_descriptions,
            sample_example=rdata["sample_example"],
            eval_summary=rdata["eval_summary"],
            verifier_scripts=rdata["verifier_scripts"],
        )
        write_text_utf8(out_dir / "skills" / skill["domain"] / skill["name"] / "index.html", skill_html)

    # 9b. Per-domain hub pages: _site/domains/<domain>/index.html
    for domain in all_domains_sorted:
        domain_html = render_domain_page(
            domain=domain,
            domain_description=domain_descriptions.get(domain, ""),
            domain_skills=by_domain[domain],
            all_domains=all_domains_sorted,
            pack_url=f"archives/{domain}.zip",
            site_url=site_url,
            repo_url=repo_url,
            sponsor_url=sponsor_url,
            css_ver=css_ver,
            used_descriptions=used_descriptions,
        )
        write_text_utf8(out_dir / "domains" / domain / "index.html", domain_html)

    # 9c. Per-curated-pack pages: _site/packs/<pack-id>/index.html
    for pack in active_packs:
        pack_id = str(pack["id"]).strip()
        pack_skills = [api_skills_by_id[sid] for sid in pack.get("skills", []) if sid in api_skills_by_id]
        pack_html = render_pack_page(
            pack=pack,
            pack_skills=pack_skills,
            all_packs=active_packs,
            site_url=site_url,
            repo_url=repo_url,
            sponsor_url=sponsor_url,
            css_ver=css_ver,
            used_descriptions=used_descriptions,
        )
        write_text_utf8(out_dir / "packs" / pack_id / "index.html", pack_html)

    packs_by_id = {pack["id"]: pack for pack in active_packs}
    for theme in curated_payload.get("themes", []):
        theme_html = render_theme_page(
            theme, packs_by_id, site_url, repo_url, sponsor_url, css_ver, used_descriptions
        )
        write_text_utf8(out_dir / "themes" / theme["id"] / "index.html", theme_html)

    return index_payload


class PageEvidenceParser(HTMLParser):
    """Read indexable page contracts without executing their scripts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.canonicals: List[str] = []
        self.visible_links: Set[str] = set()
        self.fields: Dict[str, str] = {}
        self.meta: Dict[str, str] = {}
        self._noscript = False
        self._field: Optional[str] = None

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        attributes = dict(attrs)
        if tag == "noscript":
            self._noscript = True
        if tag == "link" and attributes.get("rel") == "canonical":
            self.canonicals.append(attributes.get("href") or "")
        if tag == "a" and not self._noscript and attributes.get("href"):
            self.visible_links.add(attributes["href"])
        if tag == "meta":
            key = attributes.get("name") or attributes.get("property")
            if key:
                self.meta[key] = attributes.get("content") or ""
        field = attributes.get("id")
        if field in {"installCmd", "packInstallCmd", "skillSampleInput", "skillSampleOutput"}:
            self._field = field
            self.fields[field] = ""

    def handle_data(self, data: str) -> None:
        if self._field:
            self.fields[self._field] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "noscript":
            self._noscript = False
        if tag in {"p", "code"}:
            self._field = None


def verify(out_dir: Path, site_url: str = DEFAULT_SITE_URL) -> int:
    site_url = normalize_site_url(site_url)
    errors: List[str] = []
    out_resolved = out_dir.resolve()

    def check_file(rel: Any, label: str) -> Optional[Path]:
        if not is_safe_relative_url(rel):
            errors.append(f"{label}: invalid or non-relative path {rel!r}")
            return None
        target = (out_dir / rel).resolve()
        try:
            target.relative_to(out_resolved)
        except ValueError:
            errors.append(f"{label}: path escapes output directory: {rel!r}")
            return None
        if not target.is_file():
            errors.append(f"{label}: missing file {rel!r}")
            return None
        return target

    def check_sha(rel: Any, expected_sha: Any, label: str) -> None:
        target = check_file(rel, label)
        if target is None:
            return
        if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
            errors.append(f"{label}: invalid sha256 value {expected_sha!r}")
            return
        actual = sha256_file(target)
        if actual != expected_sha:
            errors.append(f"{label}: sha256 mismatch for {rel!r} (expected {expected_sha}, got {actual})")

    # Required top-level and API assets.
    required_assets = (
        "index.html",
        "styles.css",
        "app.js",
        "art/sheet.svg",
        "art/bundle.svg",
        "art/empty.svg",
        "art/arts.svg",
        "art/code.svg",
        "art/core.svg",
        "art/data.svg",
        "art/design.svg",
        "art/ops.svg",
        "art/research.svg",
        "art/security.svg",
        "art/writing.svg",
        ".nojekyll",
        "robots.txt",
        "sitemap.xml",
        "llms.txt",
        "catalog.json",
        "catalog.ndjson",
        "api/v1/index.json",
        "api/v1/curated.json",
        "api/v1/domains.json",
        "api/v1/tags.json",
        "api/v1/verification-status.json",
        "api/v1/contribute.json",
        "spec/promotion-receipt.schema.json",
        "spec/empirical-cell-submission.schema.json",
    )
    for asset in required_assets:
        check_file(asset, "required asset")

    # Parse every .json file under out_dir and check no BOM.
    parsed_json: Dict[Path, Any] = {}
    for json_path in sorted(out_dir.rglob("*.json")):
        rel_posix = json_path.relative_to(out_dir).as_posix()
        raw_bytes = json_path.read_bytes()
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            errors.append(f"{rel_posix}: contains UTF-8 BOM")
            raw_bytes = raw_bytes[3:]
        try:
            raw_text = raw_bytes.decode("utf-8")
            data = json.loads(raw_text)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            errors.append(f"{rel_posix}: invalid JSON ({exc})")
            continue
        parsed_json[json_path] = data

        # Ensure zero root-absolute URLs in api/v1/ JSON files (exempt prompt prose inside eval-packets).
        if rel_posix.startswith("api/v1/"):
            is_eval_packet = rel_posix.startswith("api/v1/eval-packets/")
            if not is_eval_packet:
                for prefix in FORBIDDEN_ROOT_PREFIXES:
                    if re.search(r"(?<![.\w/-])" + re.escape(prefix), raw_text):
                        errors.append(f"{rel_posix}: contains forbidden root-absolute path prefix {prefix!r}")
            if isinstance(data, dict):
                if data.get("schema_version") != API_SCHEMA_VERSION:
                    errors.append(
                        f"{rel_posix}: expected schema_version {API_SCHEMA_VERSION!r}, got {data.get('schema_version')!r}"
                    )
                if not isinstance(data.get("generated_at"), str) or not data["generated_at"].endswith("Z"):
                    errors.append(f"{rel_posix}: missing or invalid UTC Z generated_at")
                if is_eval_packet:
                    check_file(data.get("skill_url"), f"{rel_posix}.skill_url")
                    check_file(data.get("manifest_url"), f"{rel_posix}.manifest_url")
                    for task in data.get("step1_no_skill_tasks", []):
                        if isinstance(task, dict):
                            for forbidden_key in ("oracle_output", "assertions", "leakage_markers"):
                                if forbidden_key in task:
                                    errors.append(f"{rel_posix}: zero-leakage violation ({forbidden_key} present)")

    # Verify api/v1/index.json references & hashes.
    index_path = out_dir / "api" / "v1" / "index.json"
    index_data = parsed_json.get(index_path)
    seen_timestamps = set()
    index_skill_ids = {
        s.get("id")
        for s in (index_data.get("skills", []) if isinstance(index_data, dict) else [])
        if isinstance(s, dict) and isinstance(s.get("id"), str)
    }
    if isinstance(index_data, dict):
        if isinstance(index_data.get("generated_at"), str):
            seen_timestamps.add(index_data["generated_at"])

        site_obj = index_data.get("site")
        if not isinstance(site_obj, dict):
            errors.append("api/v1/index.json: missing or invalid 'site' object")
        else:
            repo_obj = site_obj.get("repo")
            if not isinstance(repo_obj, dict):
                errors.append("api/v1/index.json: missing or invalid 'site.repo' object")
            else:
                for field in ("owner", "name", "url", "issues_url", "issue_template"):
                    val = repo_obj.get(field)
                    if not isinstance(val, str) or not val.strip():
                        errors.append(
                            f"api/v1/index.json: 'site.repo.{field}' must be a non-empty string"
                        )

        bulk = index_data.get("bulk", {})
        if isinstance(bulk, dict):
            check_sha(bulk.get("all_skills_zip"), bulk.get("all_skills_sha256"), "index.bulk.all_skills_zip")
            check_file(bulk.get("curated_url"), "index.bulk.curated_url")
            check_file(bulk.get("domains_url"), "index.bulk.domains_url")
            check_file(bulk.get("tags_url"), "index.bulk.tags_url")
            check_file(bulk.get("llms_txt_url"), "index.bulk.llms_txt_url")
        else:
            errors.append("api/v1/index.json: missing or invalid 'bulk' object")

        for skill in index_data.get("skills", []):
            sid = skill.get("id", "?")
            check_file(skill.get("manifest_url"), f"index.skills[{sid}].manifest_url")
            check_sha(skill.get("skill_url"), skill.get("skill_md_sha256"), f"index.skills[{sid}].skill_url")
            check_sha(skill.get("archive_url"), skill.get("archive_sha256"), f"index.skills[{sid}].archive_url")

            overlaps = skill.get("overlaps")
            if not isinstance(overlaps, list):
                errors.append(f"index.skills[{sid}].overlaps: must be a list")
            else:
                for idx, ov in enumerate(overlaps):
                    if not isinstance(ov, dict):
                        errors.append(f"index.skills[{sid}].overlaps[{idx}]: must be an object")
                        continue
                    other = ov.get("skill")
                    if not isinstance(other, str) or other not in index_skill_ids:
                        errors.append(
                            f"index.skills[{sid}].overlaps[{idx}].skill: {other!r} not found in api/v1/index.json"
                        )
                    if not isinstance(ov.get("reason"), str):
                        errors.append(f"index.skills[{sid}].overlaps[{idx}].reason: must be a string")

            manifest_rel = skill.get("manifest_url")
            if is_safe_relative_url(manifest_rel):
                m_data = parsed_json.get(out_dir / manifest_rel)
                if isinstance(m_data, dict):
                    if isinstance(m_data.get("generated_at"), str):
                        seen_timestamps.add(m_data["generated_at"])
                    check_file(m_data.get("manifest_url"), f"manifest[{sid}].manifest_url")
                    check_sha(
                        m_data.get("skill_url"),
                        m_data.get("skill_md_sha256"),
                        f"manifest[{sid}].skill_url",
                    )
                    check_sha(
                        m_data.get("archive_url"),
                        m_data.get("archive_sha256"),
                        f"manifest[{sid}].archive_url",
                    )

    # Verify api/v1/curated.json.
    curated_data = parsed_json.get(out_dir / "api" / "v1" / "curated.json")
    if isinstance(curated_data, dict):
        if isinstance(curated_data.get("generated_at"), str):
            seen_timestamps.add(curated_data["generated_at"])
        if curated_data.get("schema_version") != API_SCHEMA_VERSION:
            errors.append(
                f"api/v1/curated.json: expected schema_version {API_SCHEMA_VERSION!r}, "
                f"got {curated_data.get('schema_version')!r}"
            )
        if not isinstance(curated_data.get("job_taxonomy"), dict):
            errors.append("api/v1/curated.json: 'job_taxonomy' must be an object")
        if not isinstance(curated_data.get("overlap_map"), dict):
            errors.append("api/v1/curated.json: 'overlap_map' must be an object")
        if not isinstance(curated_data.get("backlog"), list):
            errors.append("api/v1/curated.json: 'backlog' must be a list")
        packs_list = curated_data.get("packs")
        if not isinstance(packs_list, list):
            errors.append("api/v1/curated.json: 'packs' must be a list")
        else:
            for idx, pack in enumerate(packs_list):
                if not isinstance(pack, dict):
                    errors.append(f"curated.packs[{idx}]: expected object")
                    continue
                pack_id = pack.get("id", f"packs[{idx}]")
                status = str(pack.get("status", "active")).strip().lower()
                pack_skills = pack.get("skills", [])
                if not isinstance(pack_skills, list):
                    errors.append(f"curated.packs[{pack_id}].skills: expected list")
                    pack_skills = []
                if status != "draft":
                    for sid in pack_skills:
                        if sid not in index_skill_ids:
                            errors.append(
                                f"curated.packs[{pack_id}]: active pack skill {sid!r} not found in api/v1/index.json"
                            )
                    check_sha(
                        pack.get("archive_url"),
                        pack.get("archive_sha256"),
                        f"curated.packs[{pack_id}].archive_url",
                    )
                    check_file(
                        pack.get("page_url"),
                        f"curated.packs[{pack_id}].page_url",
                    )
                skill_urls = pack.get("skill_urls", {})
                if not isinstance(skill_urls, dict):
                    errors.append(f"curated.packs[{pack_id}].skill_urls: expected object")
                else:
                    for sid, rel_url in skill_urls.items():
                        check_file(rel_url, f"curated.packs[{pack_id}].skill_urls[{sid}]")

    if isinstance(curated_data, dict) and "themes" in curated_data and isinstance(curated_data.get("packs"), list):
        theme_errors = build_catalog.validate_pack_themes(curated_data["themes"], curated_data["packs"])
        errors.extend(theme_errors)
        if not theme_errors:
            for theme in curated_data["themes"]:
                expected_url = f"themes/{theme['id']}/index.html"
                if theme.get("page_url") != expected_url:
                    errors.append(f"{theme['id']}: incorrect theme page URL")
                check_file(expected_url, f"theme {theme['id']}")
                if theme.get("bundle_count") != sum(len(group["pack_ids"]) for group in theme["groups"]):
                    errors.append(f"{theme['id']}: incorrect theme bundle count")

    # Verify api/v1/domains.json & per-domain payloads.
    domains_data = parsed_json.get(out_dir / "api" / "v1" / "domains.json")
    if isinstance(domains_data, dict):
        if isinstance(domains_data.get("generated_at"), str):
            seen_timestamps.add(domains_data["generated_at"])
        for dom in domains_data.get("domains", []):
            dname = dom.get("domain", "?")
            check_file(dom.get("url"), f"domains[{dname}].url")
            check_sha(dom.get("pack_url"), dom.get("pack_sha256"), f"domains[{dname}].pack_url")
            if is_safe_relative_url(dom.get("url")):
                d_payload = parsed_json.get(out_dir / dom["url"])
                if isinstance(d_payload, dict):
                    if isinstance(d_payload.get("generated_at"), str):
                        seen_timestamps.add(d_payload["generated_at"])
                    check_sha(d_payload.get("pack_url"), d_payload.get("pack_sha256"), f"domain[{dname}].pack_url")
                    for sk in d_payload.get("skills", []):
                        sid = sk.get("id", "?")
                        check_file(sk.get("manifest_url"), f"domain[{dname}].skills[{sid}].manifest_url")
                        check_sha(sk.get("skill_url"), sk.get("skill_md_sha256"), f"domain[{dname}].skills[{sid}].skill_url")
                        check_sha(sk.get("archive_url"), sk.get("archive_sha256"), f"domain[{dname}].skills[{sid}].archive_url")

    # Verify api/v1/tags.json & per-tag payloads.
    tags_data = parsed_json.get(out_dir / "api" / "v1" / "tags.json")
    if isinstance(tags_data, dict):
        if isinstance(tags_data.get("generated_at"), str):
            seen_timestamps.add(tags_data["generated_at"])
        for tag_entry in tags_data.get("tags", []):
            slug = tag_entry.get("slug", "?")
            check_file(tag_entry.get("url"), f"tags[{slug}].url")
            if is_safe_relative_url(tag_entry.get("url")):
                t_payload = parsed_json.get(out_dir / tag_entry["url"])
                if isinstance(t_payload, dict):
                    if isinstance(t_payload.get("generated_at"), str):
                        seen_timestamps.add(t_payload["generated_at"])
                    for sk in t_payload.get("skills", []):
                        sid = sk.get("id", "?")
                        check_file(sk.get("manifest_url"), f"tag[{slug}].skills[{sid}].manifest_url")
                        check_sha(sk.get("skill_url"), sk.get("skill_md_sha256"), f"tag[{slug}].skills[{sid}].skill_url")
                        check_sha(sk.get("archive_url"), sk.get("archive_sha256"), f"tag[{slug}].skills[{sid}].archive_url")

    if len(seen_timestamps) > 1:
        errors.append(f"api/v1 generated_at timestamps are inconsistent: {sorted(seen_timestamps)}")

    # Verify backward-compatible catalog.json.
    compat_catalog = parsed_json.get(out_dir / "catalog.json")
    if isinstance(compat_catalog, dict):
        for entry in compat_catalog.get("skills", []):
            name = entry.get("name", "?")
            check_sha(entry.get("archive_url"), entry.get("sha256"), f"catalog.skills[{name}].archive_url")
            check_file(entry.get("preview_url"), f"catalog.skills[{name}].preview_url")
        for pack in compat_catalog.get("packs", []):
            check_file(pack.get("url"), f"catalog.packs[{pack.get('name', '?')}].url")

    # Verify catalog.ndjson lines parse and use relative archive URLs.
    ndjson_path = out_dir / "catalog.ndjson"
    if ndjson_path.is_file():
        raw_ndjson = ndjson_path.read_bytes()
        if raw_ndjson.startswith(b"\xef\xbb\xbf"):
            errors.append("catalog.ndjson: contains UTF-8 BOM")
            raw_ndjson = raw_ndjson[3:]
        for lineno, line in enumerate(raw_ndjson.decode("utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"catalog.ndjson line {lineno}: invalid JSON ({exc})")
                continue
            check_sha(rec.get("archive_url"), rec.get("sha256"), f"catalog.ndjson[{lineno}].archive_url")

    # Verify llms.txt has no BOM and no forbidden root-absolute prefixes.
    llms_path = out_dir / "llms.txt"
    if llms_path.is_file():
        raw_llms = llms_path.read_bytes()
        if raw_llms.startswith(b"\xef\xbb\xbf"):
            errors.append("llms.txt: contains UTF-8 BOM")
            raw_llms = raw_llms[3:]
        llms_text = raw_llms.decode("utf-8")
        for prefix in FORBIDDEN_ROOT_PREFIXES:
            if prefix in llms_text:
                errors.append(f"llms.txt: contains forbidden root-absolute path prefix {prefix!r}")

    # Verify robots.txt has no BOM and declares a valid Sitemap URL matching site_url.
    robots_path = out_dir / "robots.txt"
    expected_sitemap = f"{site_url}sitemap.xml"
    if robots_path.is_file():
        raw_robots = robots_path.read_bytes()
        if raw_robots.startswith(b"\xef\xbb\xbf"):
            errors.append("robots.txt: contains UTF-8 BOM")
            raw_robots = raw_robots[3:]
        try:
            robots_text = raw_robots.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"robots.txt: invalid UTF-8 ({exc})")
            robots_text = ""
        sitemap_directives = SITEMAP_DIRECTIVE_RE.findall(robots_text)
        if not sitemap_directives:
            errors.append("robots.txt: missing Sitemap directive")
        else:
            for directive in sitemap_directives:
                if not re.match(r"^https?://\S+$", directive, flags=re.IGNORECASE):
                    errors.append(f"robots.txt: invalid Sitemap URL {directive!r}")
            if expected_sitemap not in sitemap_directives:
                errors.append(
                    f"robots.txt: expected Sitemap {expected_sitemap!r}, found {sitemap_directives!r}"
                )

    # Verify sitemap.xml has no BOM and parses cleanly with >= 1 <url>.
    sitemap_url_count = 0
    sitemap_urls: List[str] = []
    sitemap_path = out_dir / "sitemap.xml"
    if sitemap_path.is_file():
        raw_sitemap = sitemap_path.read_bytes()
        if raw_sitemap.startswith(b"\xef\xbb\xbf"):
            errors.append("sitemap.xml: contains UTF-8 BOM")
            raw_sitemap = raw_sitemap[3:]
        try:
            sitemap_text = raw_sitemap.decode("utf-8")
            sitemap_root = ET.fromstring(sitemap_text)
        except (UnicodeDecodeError, ET.ParseError) as exc:
            errors.append(f"sitemap.xml: invalid XML ({exc})")
            sitemap_root = None
        if sitemap_root is not None:
            url_nodes = sitemap_root.findall(f"{{{SITEMAP_NS}}}url")
            sitemap_url_count = len(url_nodes)
            if sitemap_url_count < 1:
                errors.append("sitemap.xml: expected at least 1 <url> entry")
            for idx, node in enumerate(url_nodes, start=1):
                loc = node.find(f"{{{SITEMAP_NS}}}loc")
                if loc is None or not (loc.text or "").strip():
                    errors.append(f"sitemap.xml: <url> entry {idx} is missing a non-empty <loc>")
                else:
                    sitemap_urls.append(loc.text.strip())
                if node.find(f"{{{SITEMAP_NS}}}lastmod") is not None:
                    errors.append("sitemap.xml: lastmod requires page-specific change evidence")
            if len(sitemap_urls) != len(set(sitemap_urls)):
                errors.append("sitemap.xml: duplicate URLs")

    # Verify index.html SEO markers, og-image.png reference, and JSON-LD blocks.
    jsonld_count = 0
    index_html_path = out_dir / "index.html"
    if index_html_path.is_file():
        raw_index = index_html_path.read_bytes()
        if raw_index.startswith(b"\xef\xbb\xbf"):
            errors.append("index.html: contains UTF-8 BOM")
            raw_index = raw_index[3:]
        try:
            index_text = raw_index.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"index.html: invalid UTF-8 ({exc})")
            index_text = ""

        if index_text:
            for marker in (SITE_URL_PLACEHOLDER, JSONLD_PLACEHOLDER, NOSCRIPT_PLACEHOLDER):
                if marker in index_text:
                    errors.append(f"index.html: contains leftover build marker {marker!r}")

            required_html_tokens = (
                '<link rel="canonical"',
                '<meta name="description"',
                '<meta property="og:image"',
                '<meta name="twitter:card"',
            )
            index_lower = index_text.lower()
            for token in required_html_tokens:
                if token.lower() not in index_lower:
                    errors.append(f"index.html: missing required SEO markup {token!r}")

            if "og-image.png" in index_lower:
                check_file("og-image.png", "index.html og-image reference")

            for idx, match in enumerate(JSONLD_SCRIPT_RE.finditer(index_text), start=1):
                jsonld_count += 1
                block = match.group(1).strip()
                try:
                    json.loads(block)
                except json.JSONDecodeError as exc:
                    errors.append(f"index.html: invalid JSON-LD block #{idx} ({exc})")

    # Verify optional secondary HTML pages if present.
    for page_name, _priority, _changefreq in SECONDARY_HTML_PAGES:
        page_html_path = out_dir / page_name
        if not page_html_path.is_file():
            continue
        raw_page = page_html_path.read_bytes()
        if raw_page.startswith(b"\xef\xbb\xbf"):
            errors.append(f"{page_name}: contains UTF-8 BOM")
            raw_page = raw_page[3:]
        try:
            page_text = raw_page.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"{page_name}: invalid UTF-8 ({exc})")
            page_text = ""

        if page_text:
            if SITE_URL_PLACEHOLDER in page_text:
                errors.append(f"{page_name}: contains leftover build marker {SITE_URL_PLACEHOLDER!r}")
            page_lower = page_text.lower()
            for token in ('<link rel="canonical"', '<meta name="description"'):
                if token.lower() not in page_lower:
                    errors.append(f"{page_name}: missing required SEO markup {token!r}")

    # Verify generated programmatic static directory HTML pages.
    static_expected_pages: List[str] = []
    if isinstance(index_data, dict):
        for sk in index_data.get("skills", []):
            if isinstance(sk, dict) and sk.get("domain") and sk.get("name"):
                static_expected_pages.append(f"skills/{sk['domain']}/{sk['name']}/index.html")
    if isinstance(domains_data, dict):
        for dom in domains_data.get("domains", []):
            if isinstance(dom, dict) and dom.get("domain"):
                static_expected_pages.append(f"domains/{dom['domain']}/index.html")
    if isinstance(curated_data, dict) and isinstance(curated_data.get("packs"), list):
        for pack in curated_data["packs"]:
            if (
                isinstance(pack, dict)
                and str(pack.get("id", "")).strip()
                and str(pack.get("status", "active")).strip().lower() != "draft"
            ):
                static_expected_pages.append(f"packs/{str(pack['id']).strip()}/index.html")

    if isinstance(curated_data, dict) and isinstance(curated_data.get("themes"), list):
        for theme in curated_data["themes"]:
            if isinstance(theme, dict) and isinstance(theme.get("id"), str):
                static_expected_pages.append(f"themes/{theme['id']}/index.html")

    static_page_count = 0
    for rel_page in static_expected_pages:
        target_page = check_file(rel_page, "programmatic static page")
        if target_page is None:
            continue
        static_page_count += 1
        raw_page = target_page.read_bytes()
        if raw_page.startswith(b"\xef\xbb\xbf"):
            errors.append(f"{rel_page}: contains UTF-8 BOM")
            raw_page = raw_page[3:]
        try:
            page_text = raw_page.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"{rel_page}: invalid UTF-8 ({exc})")
            continue
        if SITE_URL_PLACEHOLDER in page_text:
            errors.append(f"{rel_page}: contains leftover build marker {SITE_URL_PLACEHOLDER!r}")
        page_lower = page_text.lower()
        for token in ('<link rel="canonical"', '<meta name="description"'):
            if token not in page_lower:
                errors.append(f"{rel_page}: missing required SEO markup {token!r}")
        for match in HTML_ATTR_ROOT_ABS_RE.finditer(page_text):
            errors.append(f"{rel_page}: contains forbidden root-absolute HTML path {match.group(1)!r}")
        ld_blocks = list(JSONLD_SCRIPT_RE.finditer(page_text))
        if not ld_blocks:
            errors.append(f"{rel_page}: missing JSON-LD block")
        for idx, ld_match in enumerate(ld_blocks, start=1):
            try:
                parsed_ld = json.loads(ld_match.group(1).strip())
            except json.JSONDecodeError as exc:
                errors.append(f"{rel_page}: invalid JSON-LD block #{idx} ({exc})")
                continue
            for stype in _collect_schema_types(parsed_ld):
                if stype in DEPRECATED_SCHEMA_TYPES:
                    errors.append(f"{rel_page}: forbidden deprecated schema @type {stype!r}")

    # Verify exact indexable route parity and examples / installer copy from the
    # actual emitted HTML. A noscript-only link does not satisfy Guide discovery.
    canonical_urls: List[str] = []
    page_evidence: Dict[str, PageEvidenceParser] = {}
    for page in sorted(out_dir.rglob("*.html")):
        rel_page = page.relative_to(out_dir).as_posix()
        parser = PageEvidenceParser()
        try:
            parser.feed(page.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"{rel_page}: cannot parse HTML ({exc})")
            continue
        page_evidence[rel_page] = parser
        expected_route = rel_page[:-len("index.html")] if rel_page.endswith("index.html") else rel_page
        expected_canonical = site_url + expected_route
        if parser.canonicals != [expected_canonical]:
            errors.append(f"{rel_page}: expected one canonical {expected_canonical!r}, found {parser.canonicals!r}")
            continue
        if "noindex" not in parser.meta.get("robots", "").lower():
            canonical_urls.append(expected_canonical)
    if len(canonical_urls) != len(set(canonical_urls)):
        errors.append("duplicate indexable canonical URLs")
    if set(canonical_urls) != set(sitemap_urls):
        errors.append(f"canonical/sitemap mismatch: missing={sorted(set(canonical_urls) - set(sitemap_urls))!r}, extra={sorted(set(sitemap_urls) - set(canonical_urls))!r}")

    home = page_evidence.get("index.html")
    if home:
        for key in ("description", "og:description", "twitter:description"):
            if home.meta.get(key) != SITE_SUBTITLE:
                errors.append(f"index.html: {key} must match the registry subtitle")
        for href in WORKED_EXAMPLE_LINKS:
            if href not in home.visible_links:
                errors.append(f"index.html: missing visible worked-example link {href!r}")
            target = href[2:] + ("index.html" if href.endswith("/") else "")
            check_file(target, "worked-example destination")
    verification_page = page_evidence.get("verification.html")
    if verification_page and WORKED_EXAMPLE_LINKS[0] not in verification_page.visible_links:
        errors.append("verification.html: missing visible link to the worked example")

    api_flag = f" --api-index {shlex.quote(site_url + 'api/v1/index.json')}"
    if isinstance(index_data, dict):
        for skill in index_data.get("skills", []):
            skill_id = skill.get("id")
            page = page_evidence.get(f"skills/{skill_id}/index.html")
            if not page:
                continue
            if page.fields.get("installCmd") != f"python cli/open_skills_cli.py install {skill_id}" + api_flag:
                errors.append(f"{skill_id}: static CLI command must install from the configured API index")
            manifest = parsed_json.get(out_dir / str(skill.get("manifest_url", "")), {})
            sample = manifest.get("sample_example") if isinstance(manifest, dict) else None
            if isinstance(sample, dict) and sample.get("prompt") and sample.get("output"):
                if page.fields.get("skillSampleInput") != sample["prompt"] or page.fields.get("skillSampleOutput") != sample["output"]:
                    errors.append(f"{skill_id}: public fixture input/output disagree with manifest")
            elif {"skillSampleInput", "skillSampleOutput"} & page.fields.keys():
                errors.append(f"{skill_id}: rendered example without public fixture evidence")
    if isinstance(curated_data, dict):
        for pack in curated_data.get("packs", []):
            if str(pack.get("status", "active")).lower() == "draft":
                continue
            page = page_evidence.get(f"packs/{pack.get('id')}/index.html")
            if page and page.fields.get("packInstallCmd") != "python cli/open_skills_cli.py install " + " ".join(pack.get("skills", [])) + api_flag:
                errors.append(f"{pack.get('id')}: static bundle CLI command must use the configured API index")

    if isinstance(curated_data, dict) and isinstance(curated_data.get("themes"), list):
        for theme in curated_data["themes"]:
            if not isinstance(theme, dict) or not isinstance(theme.get("groups"), list):
                continue
            page = page_evidence.get(f"themes/{theme.get('id')}/index.html")
            if page:
                for group in theme["groups"]:
                    if not isinstance(group, dict) or not isinstance(group.get("pack_ids"), list):
                        continue
                    for pack_id in group["pack_ids"]:
                        if f"../../packs/{pack_id}/index.html" not in page.visible_links:
                            errors.append(f"{theme.get('id')}: theme page missing bundle link {pack_id!r}")

    social_image = check_file("og-image.png", "shared social image")
    if social_image:
        header = social_image.read_bytes()[:24]
        if header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" or len(header) != 24 or (int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")) != (1200, 630):
            errors.append("og-image.png: expected a raster PNG with a 1200 x 630 IHDR")

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    skill_count = len(index_data.get("skills", [])) if isinstance(index_data, dict) else 0
    domain_count = len(domains_data.get("domains", [])) if isinstance(domains_data, dict) else 0
    tag_count = len(tags_data.get("tags", [])) if isinstance(tags_data, dict) else 0
    pack_count = len(curated_data.get("packs", [])) if isinstance(curated_data, dict) and isinstance(curated_data.get("packs"), list) else 0
    backlog_count = len(curated_data.get("backlog", [])) if isinstance(curated_data, dict) and isinstance(curated_data.get("backlog"), list) else 0
    print(
        f"Verified {skill_count} skills, {domain_count} domains, {tag_count} tags, {pack_count} curated packs, "
        f"{backlog_count} backlog items, {static_page_count} static directory pages, {len(parsed_json)} JSON files, "
        f"{sitemap_url_count} sitemap URLs, and {jsonld_count} JSON-LD blocks in {out_dir}."
    )
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build the SkillHall static site and v1 Agent API.")
    parser.add_argument("--out", default="_site", help="Output directory")
    parser.add_argument(
        "--site-url",
        default=DEFAULT_SITE_URL,
        help=f"Canonical site base URL (default: {DEFAULT_SITE_URL})",
    )
    parser.add_argument(
        "--repo-owner",
        default=DEFAULT_REPO_OWNER,
        help=f"GitHub repository owner (default: {DEFAULT_REPO_OWNER})",
    )
    parser.add_argument(
        "--repo-name",
        default=DEFAULT_REPO_NAME,
        help=f"GitHub repository name (default: {DEFAULT_REPO_NAME})",
    )
    parser.add_argument("--verify", action="store_true", help="Verify all generated JSON, links, and SHA-256 hashes")
    parser.add_argument(
        "--rebuild-catalog",
        action="store_true",
        help="Rebuild dist/catalog.json before assembling the site",
    )
    parser.add_argument(
        "--curated",
        default=None,
        help="Path to curated.json (default: spec/curated.json)",
    )
    args = parser.parse_args(argv)

    site_url = normalize_site_url(args.site_url)
    out_dir = Path(args.out)
    curated_path = Path(args.curated) if args.curated else None
    try:
        assemble(
            out_dir,
            rebuild_catalog=args.rebuild_catalog,
            site_url=site_url,
            curated_path=curated_path,
            repo_owner=args.repo_owner,
            repo_name=args.repo_name,
        )
    except build_catalog.CurationValidationError:
        return 1
    print(f"Site assembled in {out_dir}")

    if args.verify:
        return verify(out_dir, site_url=site_url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
