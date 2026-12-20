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

        for job_id, sids in sorted(job_to_active_skills.items()):
            unique_sids = sorted(set(sids))
            for i in range(len(unique_sids)):
                for j in range(i + 1, len(unique_sids)):
                    a, b = unique_sids[i], unique_sids[j]
                    if frozenset((a, b)) not in allowed_pairs:
                        blockers.append(
                            f"Undeclared job_id collision on '{job_id}': '{a}' and '{b}' "
                            f"(add pair to allowed_overlaps or deprecate one)"
                        )

    # Check C: Semantic Jaccard similarity across all pairs of active (non-deprecated) skills.
    active_ids = sorted(sid for sid in known_ids if not lineage[sid]["deprecated"])
    for i in range(len(active_ids)):
        for j in range(i + 1, len(active_ids)):
            a, b = active_ids[i], active_ids[j]
            if frozenset((a, b)) in allowed_pairs:
                continue
            ta, tb = tokens_by_id[a], tokens_by_id[b]
            union = ta | tb
            if not union:
                continue
            jaccard = len(ta & tb) / len(union)
            if jaccard >= JACCARD_BLOCKER_THRESHOLD:
                blockers.append(
                    f"Semantic redundancy (Jaccard={jaccard:.2f} >= {JACCARD_BLOCKER_THRESHOLD:.2f}): "
                    f"'{a}' and '{b}' (add pair to allowed_overlaps or differentiate descriptions/tags)"
                )
            elif jaccard >= JACCARD_WARN_THRESHOLD:
                warnings.append(
                    f"Potential semantic overlap (Jaccard={jaccard:.2f}): '{a}' and '{b}'"
                )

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
        entry = {
            "name": name,
            "domain": domain,
            "version": version_for(fm),
            "summary": str(fm.get("description") or f"Skill: {name}").strip(),
            "tags": tags,
            "sha256": sha,
            "archive_url": archive_rel,
            "path": f"skills/{domain}/{name}",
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
