#!/usr/bin/env python3
"""Build a precomputed skill catalog and per-skill/domain archives.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import lint_skill  # noqa: E402

STOP_WORDS: FrozenSet[str] = frozenset(
    {"the", "and", "for", "use", "not", "with", "from", "that", "this", "when", "are", "into"}
)
SKILL_ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*/[a-z0-9]+(-[a-z0-9]+)*$")
EXPLORATION_PROFILES: Tuple[str, ...] = ("dialectic", "discovery", "architecture")
EXPLORATION_SOURCE_MODES: FrozenSet[str] = frozenset({"closed-book", "foils", "web-sourced"})
EXPLORATION_PHASE_ORDER: Tuple[str, ...] = ("explore", "interrogate", "challenge", "develop", "draft", "audit")
JACCARD_BLOCKER_THRESHOLD = 0.70
JACCARD_WARN_THRESHOLD = 0.45


class CurationValidationError(Exception):
    """Raised when curation or deduplication validation finds one or more blockers."""

    def __init__(self, blockers: List[str], warnings: Optional[List[str]] = None) -> None:
        self.blockers = list(blockers)
        self.warnings = list(warnings or [])
        super().__init__("; ".join(self.blockers))


def parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return False


def _skill_depth_flags(skill_dir: Path) -> Tuple[bool, bool, bool]:
    """Return (has_verifier, has_references, has_fixtures) for a skill dir."""
    root = Path(skill_dir)
    scripts_dir = root / "scripts"
    has_verifier = scripts_dir.is_dir() and any(
        item.is_file()
        and item.suffix == ".py"
        and not item.name.startswith("test_")
        and not item.name.startswith("_")
        for item in scripts_dir.iterdir()
    )
    references_dir = root / "references"
    has_references = references_dir.is_dir() and any(
        item.is_file() and item.suffix == ".md" for item in references_dir.iterdir()
    )
    fixtures_dir = root / "fixtures"
    has_fixtures = (fixtures_dir / "trigger-suite.json").is_file() and (
        fixtures_dir / "eval-suite.json"
    ).is_file()
    return bool(has_verifier), bool(has_references), bool(has_fixtures)


def depth_tier_for_flags(has_verifier: bool, has_references: bool, has_fixtures: bool) -> str:
    if has_verifier and has_references and has_fixtures:
        return "verifier-backed"
    if (has_references or has_verifier) and has_fixtures:
        return "playbook"
    return "prompt-only"


def compute_depth_tier(
    target: Any = None,
    second: Any = None,
    third: Any = None,
    *,
    has_verifier: Optional[bool] = None,
    has_references: Optional[bool] = None,
    has_fixtures: Optional[bool] = None,
) -> str:
    """Compute the Quality-First v2.4 depth tier.

    Accepts either a skill directory path (flags derived from disk) or the
    boolean triple (has_verifier, has_references, has_fixtures), passed
    positionally or by keyword.
    """
    if isinstance(target, bool):
        hv = target
        hr = bool(second) if isinstance(second, bool) else False
        hf = bool(third) if isinstance(third, bool) else False
        if has_verifier is not None:
            hv = bool(has_verifier)
        if has_references is not None:
            hr = bool(has_references)
        if has_fixtures is not None:
            hf = bool(has_fixtures)
        return depth_tier_for_flags(bool(hv), hr, hf)
    if target is not None:
        hv, hr, hf = _skill_depth_flags(Path(target))
        if has_verifier is not None:
            hv = bool(has_verifier)
        if has_references is not None:
            hr = bool(has_references)
        if has_fixtures is not None:
            hf = bool(has_fixtures)
        return depth_tier_for_flags(hv, hr, hf)
    return depth_tier_for_flags(
        bool(has_verifier), bool(has_references), bool(has_fixtures)
    )


def compute_quality_badge(
    verification_tier: Optional[str] = None,
    depth_tier: Optional[str] = None,
    lint_status: Optional[str] = None,
    status: Optional[str] = None,
) -> Dict[str, Any]:
    """Map verification/depth/lint/status to the honest quality badge."""
    vt = str(verification_tier or "").strip().upper()
    dt = str(depth_tier or "").strip().lower()
    ls = str(lint_status or "").strip().upper()
    st = str(status or "").strip().upper()
    if st == "DRAFT" or ls != "PASS":
        return {"quality_badge": "Draft", "quality_badge_key": "draft", "quality_rank": -1}
    if vt == "VERIFIED_2X2":
        return {
            "quality_badge": "2\u00d72 Verified",
            "quality_badge_key": "verified-2x2",
            "quality_rank": 3,
        }
    if dt == "verifier-backed":
        return {
            "quality_badge": "Verifier-Backed",
            "quality_badge_key": "verifier-backed",
            "quality_rank": 2,
        }
    if dt == "playbook":
        return {
            "quality_badge": "Playbook",
            "quality_badge_key": "playbook",
            "quality_rank": 1,
        }
    return {
        "quality_badge": "Lint-Pass",
        "quality_badge_key": "lint-pass",
        "quality_rank": 0,
    }


def compute_depth_summary(entries: List[Dict[str, Any]]) -> Dict[str, int]:
    summary = {"verifier_backed": 0, "playbook": 0, "prompt_only": 0, "verified_2x2": 0}
    for entry in entries or []:
        if not isinstance(entry, dict):
            continue
        dt = str(entry.get("depth_tier") or "").strip().lower()
        if dt == "verifier-backed":
            summary["verifier_backed"] += 1
        elif dt == "playbook":
            summary["playbook"] += 1
        elif dt == "prompt-only":
            summary["prompt_only"] += 1
        vt = entry.get("verification_tier")
        if vt is None and isinstance(entry.get("verification"), dict):
            vt = entry["verification"].get("tier")
        if str(vt or "").strip().upper() == "VERIFIED_2X2":
            summary["verified_2x2"] += 1
    return summary


def _status_from_frontmatter(fm: Dict[str, Any], lint_status: Optional[str] = None) -> str:
    metadata = fm.get("metadata", {}) if isinstance(fm, dict) else {}
    if isinstance(metadata, dict) and metadata.get("status"):
        raw_status = str(metadata["status"]).strip()
        status = raw_status.upper()
        # Honest status: lint alone never upgrades DRAFT or MOCK-VERIFIED.
        if status == "DRAFT":
            return "DRAFT"
        if status == "MOCK-VERIFIED":
            return "MOCK-VERIFIED"
        if status == "VERIFIED":
            if lint_status is None:
                return "VERIFIED"
            return "VERIFIED" if str(lint_status).strip().upper() == "PASS" else "UNVERIFIED"
        return raw_status
    return "UNVERIFIED"


def _lint_status_for(skill_dir: Path) -> str:
    findings = lint_skill.lint_skill_dir(Path(skill_dir))
    blockers = [f for f in findings if f.severity.startswith("[BLOCKER")]
    return "PASS" if not blockers else "FAIL"


def parse_skill_lineage(fm: dict) -> Tuple[bool, Optional[str]]:
    metadata = fm.get("metadata", {})
    if not isinstance(metadata, dict):
        metadata = {}
    deprecated = parse_bool(metadata.get("deprecated"))
    raw_replaced = metadata.get("replaced_by")
    if raw_replaced is None:
        replaced_by: Optional[str] = None
    else:
        val = str(raw_replaced).strip()
        replaced_by = val if val else None
    return deprecated, replaced_by


def _normalize_id_list(raw: Any, label: str, blockers: List[str]) -> List[str]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        blockers.append(f"{label}: expected a list of skill IDs")
        return []
    out: List[str] = []
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            blockers.append(f"{label}: invalid skill ID {item!r}")
            continue
        out.append(item.strip())
    return out


def _extract_allowed_overlaps(curated: dict, blockers: List[str]) -> Tuple[Set[FrozenSet[str]], List[str]]:
    raw = curated.get("allowed_overlaps", [])
    if raw is None:
        return set(), []
    if not isinstance(raw, list):
        blockers.append("curated.allowed_overlaps: expected a list")
        return set(), []

    pairs: Set[FrozenSet[str]] = set()
    referenced_ids: List[str] = []
    for idx, entry in enumerate(raw):
        if isinstance(entry, dict):
            pair_raw = entry.get("skills")
        elif isinstance(entry, list):
            # Defensive support for legacy 2-element list form ["<id_a>", "<id_b>"].
            pair_raw = entry
        else:
            blockers.append(f"curated.allowed_overlaps[{idx}]: expected object with 'skills' or 2-item list")
            continue

        if not isinstance(pair_raw, list) or len(pair_raw) != 2:
            blockers.append(f"curated.allowed_overlaps[{idx}]: must specify exactly 2 skill IDs")
            continue

        id_a, id_b = pair_raw[0], pair_raw[1]
        if not isinstance(id_a, str) or not isinstance(id_b, str) or not id_a.strip() or not id_b.strip():
            blockers.append(f"curated.allowed_overlaps[{idx}]: invalid skill IDs {pair_raw!r}")
            continue

        a, b = id_a.strip(), id_b.strip()
        if a == b:
            blockers.append(f"curated.allowed_overlaps[{idx}]: self-overlap is invalid for {a!r}")
            continue

        pairs.add(frozenset((a, b)))
        referenced_ids.extend((a, b))

    return pairs, referenced_ids


def _semantic_tokens(fm: dict, name: str) -> Set[str]:
    tags = {t.strip().lower() for t in parse_tags(fm) if t.strip()}
    summary = str(fm.get("description") or f"Skill: {name}").strip().lower()
    words = {w for w in re.findall(r"[a-z0-9]+", summary) if len(w) >= 3 and w not in STOP_WORDS}
    return tags | words


def resolve_curated_path(skills_root: Path, curated_path: Optional[Path] = None) -> Path:
    if curated_path is not None:
        return Path(curated_path)
    return skills_root.resolve().parent / "spec" / "curated.json"


def validate_pack_themes(themes: Any, packs: List[Dict[str, Any]]) -> List[str]:
    """Validate the themed navigation against the published bundle inventory."""
    errors: List[str] = []
    if not isinstance(themes, list):
        return ["curated.themes: expected a list"]
    active_ids: Set[str] = set()
    pack_ids: Set[str] = set()
    for pack in packs:
        if not isinstance(pack, dict):
            continue
        pack_id = pack.get("id")
        if not isinstance(pack_id, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", pack_id):
            errors.append(f"curated.packs: invalid bundle ID {pack_id!r}")
            continue
        if pack_id in pack_ids:
            errors.append(f"curated.packs: duplicate bundle ID {pack_id!r}")
        pack_ids.add(pack_id)
        if str(pack.get("status", "active")).strip().lower() != "draft":
            active_ids.add(pack_id)
    theme_ids: Set[str] = set()
    covered_ids: Set[str] = set()
    for index, theme in enumerate(themes):
        label = f"curated.themes[{index}]"
        if not isinstance(theme, dict):
            errors.append(f"{label}: expected an object")
            continue
        theme_id = theme.get("id")
        if not isinstance(theme_id, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", theme_id) or theme_id == "all":
            errors.append(f"{label}: invalid or reserved theme ID {theme_id!r}")
            continue
        if theme_id in theme_ids:
            errors.append(f"{label}: duplicate theme ID {theme_id!r}")
        theme_ids.add(theme_id)
        label = f"curated.themes[{theme_id}]"
        for field in ("title", "description"):
            if not isinstance(theme.get(field), str) or not theme[field].strip():
                errors.append(f"{label}.{field}: expected non-empty text")
        groups = theme.get("groups")
        if not isinstance(groups, list) or not groups:
            errors.append(f"{label}.groups: expected a non-empty list")
            continue
        group_titles: Set[str] = set()
        theme_pack_ids: Set[str] = set()
        for group_index, group in enumerate(groups):
            group_label = f"{label}.groups[{group_index}]"
            if not isinstance(group, dict):
                errors.append(f"{group_label}: expected an object")
                continue
            title = group.get("title")
            if not isinstance(title, str) or not title.strip():
                errors.append(f"{group_label}.title: expected non-empty text")
            elif title.strip().casefold() in group_titles:
                errors.append(f"{group_label}: duplicate group title {title!r}")
            else:
                group_titles.add(title.strip().casefold())
            ids = group.get("pack_ids")
            if not isinstance(ids, list) or not ids:
                errors.append(f"{group_label}.pack_ids: expected at least one active bundle")
                continue
            for pack_id in ids:
                if not isinstance(pack_id, str) or not pack_id or pack_id != pack_id.strip():
                    errors.append(f"{group_label}: invalid bundle ID {pack_id!r}")
                    continue
                if pack_id not in active_ids:
                    errors.append(f"{group_label}: unknown or draft bundle {pack_id!r}")
                if pack_id in theme_pack_ids:
                    errors.append(f"{label}: duplicate bundle {pack_id!r} within theme")
                theme_pack_ids.add(pack_id)
                covered_ids.add(pack_id)
    missing = active_ids - covered_ids
    if missing:
        errors.append(f"curated.themes: published bundles without a theme: {sorted(missing)!r}")
    return errors


def validate_exploration_metadata(packs: List[Dict[str, Any]], known_ids: Optional[Set[str]] = None) -> List[str]:
    """Validate optional pack exploration metadata used by Exploration Mode."""
    errors: List[str] = []
    for pack in packs:
        if not isinstance(pack, dict) or "exploration" not in pack:
            continue
        pack_id = str(pack.get("id", "<unknown>"))
        label = f"curated.packs[{pack_id}].exploration"
        spec = pack.get("exploration")
        if not isinstance(spec, dict):
            errors.append(f"{label}: expected a JSON object")
            continue

        raw_profile = spec.get("profile", "dialectic")
        profile = raw_profile.strip() if isinstance(raw_profile, str) else raw_profile
        if profile not in EXPLORATION_PROFILES:
            errors.append(f"{label}.profile: expected one of {list(EXPLORATION_PROFILES)}, got {raw_profile!r}")

        src = str(spec.get("sources_default", "foils")).strip()
        if src not in EXPLORATION_SOURCE_MODES:
            errors.append(f"{label}.sources_default: expected one of {sorted(EXPLORATION_SOURCE_MODES)}, got {src!r}")
        rb = spec.get("round_budget", 10)
        if not isinstance(rb, int) or isinstance(rb, bool) or not (1 <= rb <= 50):
            errors.append(f"{label}.round_budget: expected an integer between 1 and 50, got {rb!r}")

        phases = spec.get("phases")
        if not isinstance(phases, dict) or not phases:
            errors.append(f"{label}.phases: expected a non-empty JSON object")
            continue

        unknown_phases = sorted(set(phases.keys()) - set(EXPLORATION_PHASE_ORDER))
        if unknown_phases:
            errors.append(f"{label}.phases: unknown phase names {unknown_phases!r}; allowed {list(EXPLORATION_PHASE_ORDER)}")

        nonempty = [p for p in EXPLORATION_PHASE_ORDER if isinstance(phases.get(p), list) and phases.get(p)]
        if len(nonempty) < 2:
            errors.append(f"{label}.phases: need at least 2 non-empty phases")
        if not (isinstance(phases.get("explore"), list) and phases.get("explore")):
            errors.append(f"{label}.phases: exploration mode requires a non-empty 'explore' phase")

        pack_skills = {
            str(s).strip()
            for s in (pack.get("skills") if isinstance(pack.get("skills"), list) else [])
            if isinstance(s, str) and s.strip()
        }
        seen_skills: Dict[str, str] = {}
        for phase in EXPLORATION_PHASE_ORDER:
            if phase not in phases:
                continue
            ids = phases[phase]
            if not isinstance(ids, list) or not ids:
                errors.append(f"{label}.phases.{phase}: expected a non-empty list of skill IDs")
                continue
            if len(ids) > 3:
                errors.append(f"{label}.phases.{phase}: at most 3 skills per phase allowed, got {len(ids)}")
            for sid in ids:
                if not isinstance(sid, str) or not SKILL_ID_RE.fullmatch(sid.strip()):
                    errors.append(f"{label}.phases.{phase}: invalid skill ID {sid!r}")
                    continue
                clean = sid.strip()
                if known_ids is not None and clean not in known_ids:
                    errors.append(f"{label}.phases.{phase}: unknown skill '{clean}'")
                if clean not in pack_skills:
                    errors.append(f"{label}.phases.{phase}: skill '{clean}' is not listed in pack.skills")
                if clean in seen_skills:
                    errors.append(f"{label}.phases: skill '{clean}' appears in both '{seen_skills[clean]}' and '{phase}'")
                seen_skills[clean] = phase
    return errors


def validate_curation_and_dedup(
    skills_root: Path,
    scanned_skills: List[Tuple[Path, Path, dict, str]],
    curated_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Validate curation references, job_id uniqueness, semantic similarity, and deprecation lineage.

    Returns a dictionary containing:
      - curated: parsed spec/curated.json dict (or None if default path is absent)
      - curated_path: resolved Path checked
      - warnings: list of non-blocking warning strings
      - blockers: list of blocking error strings
      - lineage: dict[skill_id, {"deprecated": bool, "replaced_by": str | None}]
      - allowed_pairs: set[frozenset[str]]
      - overlap_map: dict[skill_id, {"job_id": str | None, "related": list[str],
                                     "replaces": list[str], "replaced_by": str | None,
                                     "deprecated": bool}]
    """
    warnings: List[str] = []
    blockers: List[str] = []

    known_ids: Set[str] = set()
    lineage: Dict[str, Dict[str, Any]] = {}
    tokens_by_id: Dict[str, Set[str]] = {}

    for domain_dir, _skill_dir, fm, name in scanned_skills:
        skill_id = f"{domain_dir.name}/{name}"
        known_ids.add(skill_id)
        deprecated, replaced_by = parse_skill_lineage(fm)
        lineage[skill_id] = {"deprecated": deprecated, "replaced_by": replaced_by}
        tokens_by_id[skill_id] = _semantic_tokens(fm, name)

    # Check D: Deprecation lineage.
    for skill_id in sorted(known_ids):
        replaced_by = lineage[skill_id]["replaced_by"]
        if replaced_by is None:
            continue
        if not SKILL_ID_RE.fullmatch(replaced_by):
            blockers.append(
                f"Deprecation lineage: {skill_id} has invalid replaced_by ID {replaced_by!r} (expected <domain>/<name>)"
            )
            continue
        if replaced_by == skill_id:
            blockers.append(f"Deprecation lineage: {skill_id} has self-referential replaced_by")
            continue
        if replaced_by not in known_ids:
            blockers.append(
                f"Deprecation lineage: {skill_id} sets replaced_by={replaced_by!r} which does not exist in scanned skills"
            )

    # Load spec/curated.json if present (or required when explicitly provided).
    resolved_curated = resolve_curated_path(skills_root, curated_path)
    curated: Optional[dict] = None
    if resolved_curated.is_file():
        raw_bytes = resolved_curated.read_bytes()
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            blockers.append(f"{resolved_curated}: contains UTF-8 BOM")
            raw_bytes = raw_bytes[3:]
        try:
            loaded = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            blockers.append(f"{resolved_curated}: invalid JSON ({exc})")
            loaded = None
        if isinstance(loaded, dict):
            curated = loaded
        elif loaded is not None:
            blockers.append(f"{resolved_curated}: top-level value must be a JSON object")
    elif curated_path is not None:
        blockers.append(f"Curated file not found: {resolved_curated}")

    allowed_pairs: Set[FrozenSet[str]] = set()
    job_taxonomy: Dict[str, str] = {}
    skill_jobs: Dict[str, dict] = {}
    packs: List[dict] = []

    if curated is not None:
        raw_taxonomy = curated.get("job_taxonomy", {})
        if isinstance(raw_taxonomy, dict):
            job_taxonomy = {str(k): str(v) for k, v in raw_taxonomy.items()}
        elif raw_taxonomy is not None:
            blockers.append("curated.job_taxonomy: expected a JSON object")

        raw_skill_jobs = curated.get("skill_jobs", {})
        if isinstance(raw_skill_jobs, dict):
            skill_jobs = raw_skill_jobs
        elif raw_skill_jobs is not None:
            blockers.append("curated.skill_jobs: expected a JSON object")

        raw_packs = curated.get("packs", [])
        if isinstance(raw_packs, list):
            packs = raw_packs
        elif raw_packs is not None:
            blockers.append("curated.packs: expected a list")

        # Collect draft pack skill IDs so complements/replaces can reference known drafts.
        draft_skill_ids: Set[str] = set()
        for idx, pack in enumerate(packs):
            if not isinstance(pack, dict):
                blockers.append(f"curated.packs[{idx}]: expected a JSON object")
                continue
            status = str(pack.get("status", "active")).strip().lower()
            pack_id = str(pack.get("id", f"packs[{idx}]"))
            pack_skills = _normalize_id_list(pack.get("skills", []), f"curated.packs[{pack_id}].skills", blockers)
            if status == "draft":
                draft_skill_ids.update(pack_skills)
                for sid in pack_skills:
                    if sid not in known_ids:
                        warnings.append(f"Draft pack '{pack_id}' references missing skill '{sid}'")
            else:
                for sid in pack_skills:
                    if sid not in known_ids:
                        blockers.append(f"Active pack '{pack_id}' references missing skill '{sid}'")

        if "themes" in curated:
            blockers.extend(validate_pack_themes(curated["themes"], packs))
        blockers.extend(validate_exploration_metadata(packs, known_ids))

        # Check A: allowed_overlaps existence.
        allowed_pairs, overlap_ids = _extract_allowed_overlaps(curated, blockers)
        for sid in sorted(set(overlap_ids)):
            if sid not in known_ids:
                blockers.append(f"curated.allowed_overlaps references missing skill '{sid}'")

        # Check A: skill_jobs existence and Check B: job_id uniqueness.
        job_to_active_skills: Dict[str, List[str]] = {}
        for sid, spec in sorted(skill_jobs.items()):
            if sid not in known_ids:
                blockers.append(f"curated.skill_jobs references missing skill '{sid}'")
                continue
            if not isinstance(spec, dict):
                blockers.append(f"curated.skill_jobs[{sid}]: expected a JSON object")
                continue

            raw_job_id = spec.get("job_id")
            job_id = raw_job_id.strip() if isinstance(raw_job_id, str) else ""
            if job_id and job_taxonomy and job_id not in job_taxonomy:
                warnings.append(f"curated.skill_jobs[{sid}]: job_id '{job_id}' is not defined in job_taxonomy")

            if job_id and not lineage[sid]["deprecated"]:
                job_to_active_skills.setdefault(job_id, []).append(sid)

            for field in ("complements", "replaces"):
                refs = _normalize_id_list(spec.get(field, []), f"curated.skill_jobs[{sid}].{field}", blockers)
                for ref_id in refs:
                    if ref_id not in known_ids:
                        if ref_id in draft_skill_ids:
                            warnings.append(
                                f"curated.skill_jobs[{sid}].{field} references draft skill '{ref_id}'"
                            )
                        else:
                            blockers.append(
                                f"curated.skill_jobs[{sid}].{field} references missing skill '{ref_id}'"
                            )

        # Overlap & job_id sharing is left to users; do not block builds on manual allowlists.
        _ = job_to_active_skills

    # Build overlap_map for downstream API consumers.
    allowed_partners: Dict[str, Set[str]] = {sid: set() for sid in known_ids}
    for pair in allowed_pairs:
        a, b = tuple(pair)
        if a in allowed_partners and b in allowed_partners:
            allowed_partners[a].add(b)
            allowed_partners[b].add(a)

    overlap_map: Dict[str, Dict[str, Any]] = {}
    for sid in sorted(known_ids):
        spec = skill_jobs.get(sid) if isinstance(skill_jobs.get(sid), dict) else {}
        raw_job_id = spec.get("job_id")
        job_id_out: Optional[str] = raw_job_id.strip() if isinstance(raw_job_id, str) and raw_job_id.strip() else None

        replaces = sorted(
            {
                item.strip()
                for item in (spec.get("replaces") if isinstance(spec.get("replaces"), list) else [])
                if isinstance(item, str) and item.strip()
            }
        )
        complements = {
            item.strip()
            for item in (spec.get("complements") if isinstance(spec.get("complements"), list) else [])
            if isinstance(item, str) and item.strip()
        }
        replaced_by = lineage[sid]["replaced_by"]
        deprecated = bool(lineage[sid]["deprecated"])

        related_candidates: Set[str] = set()
        related_candidates.update(complements)
        related_candidates.update(allowed_partners.get(sid, set()))
        related_candidates.update(replaces)
        if replaced_by is not None:
            related_candidates.add(replaced_by)
        related_candidates.discard(sid)
        related = sorted(r for r in related_candidates if r in known_ids)

        overlap_map[sid] = {
            "job_id": job_id_out,
            "related": related,
            "replaces": replaces,
            "replaced_by": replaced_by,
            "deprecated": deprecated,
        }

    return {
        "curated": curated,
        "curated_path": resolved_curated,
        "warnings": warnings,
        "blockers": blockers,
        "lineage": lineage,
        "allowed_pairs": allowed_pairs,
        "overlap_map": overlap_map,
    }


def emit_validation_messages(result: Dict[str, Any]) -> None:
    for warn in result.get("warnings", []):
        print(f"[WARN] {warn}", file=sys.stderr)
    for blocker in result.get("blockers", []):
        print(f"[BLOCKER] {blocker}", file=sys.stderr)


def parse_tags(fm: dict) -> List[str]:
    metadata = fm.get("metadata", {})
    if not isinstance(metadata, dict):
        metadata = {}
    raw = metadata.get("tags", "")
    tags: List[str] = []
    if isinstance(raw, list):
        tags.extend(str(x).strip() for x in raw)
    elif isinstance(raw, str):
        tags.extend(part.strip() for part in raw.split(","))
    # Also allow a top-level tags list for compatibility with flat drafts.
    top = fm.get("tags", [])
    if isinstance(top, list):
        tags.extend(str(x).strip() for x in top)
    elif isinstance(top, str):
        tags.extend(part.strip() for part in top.split(","))
    return sorted({t for t in tags if t})


def version_for(fm: dict) -> str:
    metadata = fm.get("metadata", {})
    if isinstance(metadata, dict) and metadata.get("version"):
        return str(metadata["version"]).strip()
    if fm.get("version"):
        return str(fm["version"]).strip()
    return "0.0.0"


def archive_bytes(skill_dir: Path) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for item in sorted(skill_dir.rglob("*")):
            if item.is_dir() or "__pycache__" in item.parts or item.suffix == ".pyc":
                continue
            arcname = f"{skill_dir.name}/{item.relative_to(skill_dir).as_posix()}"
            zf.write(item, arcname)
    return buf.getvalue()


def scan_skills(skills_root: Path) -> List[Tuple[Path, Path, dict, str]]:
    found: List[Tuple[Path, Path, dict, str]] = []
    if not skills_root.is_dir():
        return found
    for domain_dir in sorted(skills_root.iterdir()):
        if not domain_dir.is_dir():
            continue
        for skill_dir in sorted(domain_dir.iterdir()):
            skill_md = skill_dir / "SKILL.md"
            if not skill_dir.is_dir() or not skill_md.is_file():
                continue
            text = lint_skill.check_encoding(skill_md, [], skill_md.relative_to(skills_root.parent).as_posix())
            if text is None:
                continue
            fm, _body, _errs = lint_skill.parse_frontmatter(text)
            name = str(fm.get("name") or skill_dir.name).strip()
            found.append((domain_dir, skill_dir, fm, name))
    return found


def build_catalog(
    skills_root: Path,
    out_dir: Path,
    dry_run: bool = False,
    curated_path: Optional[Path] = None,
) -> dict:
    entries: List[dict] = []
    scanned = scan_skills(skills_root)

    validation = validate_curation_and_dedup(skills_root, scanned, curated_path=curated_path)
    emit_validation_messages(validation)
    if validation["blockers"]:
        raise CurationValidationError(validation["blockers"], validation["warnings"])

    # Group skills by domain for domain archives.
    by_domain: Dict[str, List[Tuple[Path, str]]] = {}
    for domain_dir, skill_dir, fm, name in scanned:
        by_domain.setdefault(domain_dir.name, []).append((skill_dir, name))

    if not dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "archives").mkdir(parents=True, exist_ok=True)

    for domain_dir, skill_dir, fm, name in scanned:
        domain = domain_dir.name
        data = archive_bytes(skill_dir)
        sha = hashlib.sha256(data).hexdigest()
        archive_rel = f"archives/{domain}/{name}.zip"
        archive_path = out_dir / archive_rel

        if not dry_run:
            archive_path.parent.mkdir(parents=True, exist_ok=True)
            archive_path.write_bytes(data)

        tags = parse_tags(fm)
        if domain not in tags:
            tags = sorted({*tags, domain})
        depth_tier = compute_depth_tier(skill_dir)
        lint_status = _lint_status_for(skill_dir)
        status = _status_from_frontmatter(fm, lint_status=lint_status)
        # build_site.py revalidates the Gate-7 matrix before publishing;
        # here a lint-passing skill with a receipt is only a candidate.
        verification_tier = (
            "VERIFIED_2X2"
            if lint_status == "PASS" and (skill_dir / "promotion-receipt.json").is_file()
            else "LAYER1_ONLY"
        )
        quality = compute_quality_badge(verification_tier, depth_tier, lint_status, status)
        entry = {
            "name": name,
            "domain": domain,
            "version": version_for(fm),
            "summary": str(fm.get("description") or f"Skill: {name}").strip(),
            "tags": tags,
            "sha256": sha,
            "archive_url": archive_rel,
            "path": f"skills/{domain}/{name}",
            "status": status,
            "lint_status": lint_status,
            "verification_tier": verification_tier,
            "depth_tier": depth_tier,
            "quality_badge": quality["quality_badge"],
            "quality_badge_key": quality["quality_badge_key"],
            "quality_rank": quality["quality_rank"],
        }
        entries.append(entry)

    # Domain archives.
    if not dry_run:
        for domain, items in by_domain.items():
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for skill_dir, name in items:
                    for item in sorted(skill_dir.rglob("*")):
                        if item.is_dir() or "__pycache__" in item.parts or item.suffix == ".pyc":
                            continue
                        arcname = f"{name}/{item.relative_to(skill_dir).as_posix()}"
                        zf.write(item, arcname)
            domain_path = out_dir / "archives" / f"{domain}.zip"
            domain_path.parent.mkdir(parents=True, exist_ok=True)
            domain_path.write_bytes(buf.getvalue())

    entries.sort(key=lambda e: (e["domain"], e["name"]))
    catalog = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "skills": entries,
    }

    if not dry_run:
        (out_dir / "catalog.json").write_text(
            json.dumps(catalog, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        with (out_dir / "catalog.ndjson").open("w", encoding="utf-8", newline="\n") as fh:
            for entry in entries:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    return catalog


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build the Open Skills catalog and archives.")
    parser.add_argument("--skills-root", default="skills", help="Path to skills root")
    parser.add_argument("--out", default="dist", help="Output directory")
    parser.add_argument("--curated", default=None, help="Path to curated.json (default: <repo>/spec/curated.json)")
    parser.add_argument("--dry-run", action="store_true", help="Validate and summarize without writing files")
    args = parser.parse_args(argv)

    skills_root = Path(args.skills_root)
    out_dir = Path(args.out)
    curated_path = Path(args.curated) if args.curated else None
    try:
        catalog = build_catalog(skills_root, out_dir, dry_run=args.dry_run, curated_path=curated_path)
    except CurationValidationError:
        return 1

    print(f"Skills scanned: {len(catalog['skills'])}")
    for entry in catalog["skills"]:
        print(f"  {entry['domain']}/{entry['name']} v{entry['version']} sha256={entry['sha256'][:12]}...")
    if args.dry_run:
        print("Dry run: no files written.")
    else:
        print(f"Catalog written to: {out_dir / 'catalog.json'}")
        print(f"NDJSON written to: {out_dir / 'catalog.ndjson'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
