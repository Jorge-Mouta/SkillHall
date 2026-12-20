#!/usr/bin/env python3
"""Build a precomputed skill catalog and per-skill/domain archives.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import lint_skill  # noqa: E402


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


def build_catalog(skills_root: Path, out_dir: Path, dry_run: bool = False) -> dict:
    entries: List[dict] = []
    scanned = scan_skills(skills_root)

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
    parser.add_argument("--dry-run", action="store_true", help="Validate and summarize without writing files")
    args = parser.parse_args(argv)

    skills_root = Path(args.skills_root)
    out_dir = Path(args.out)
    catalog = build_catalog(skills_root, out_dir, dry_run=args.dry_run)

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
PY