#!/usr/bin/env python3
"""Assemble a deploy-ready static site for GitHub Pages.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_DIR = REPO_ROOT / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import lint_skill  # noqa: E402


def run_build_catalog() -> None:
    import build_catalog

    build_catalog.build_catalog(REPO_ROOT / "skills", REPO_ROOT / "dist", dry_run=False)


def copy_tree(src: Path, dst: Path) -> None:
    if not src.exists():
        return
    if src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return
    for item in src.rglob("*"):
        if item.is_dir():
            continue
        rel = item.relative_to(src)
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


def status_for(skill_dir: Path) -> str:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return "UNVERIFIED"
    text = lint_skill.check_encoding(skill_md, [], skill_md.relative_to(REPO_ROOT).as_posix())
    if text is None:
        return "UNVERIFIED"
    fm, _body, _errs = lint_skill.parse_frontmatter(text)
    metadata = fm.get("metadata", {})
    if isinstance(metadata, dict) and metadata.get("status"):
        status = str(metadata["status"]).upper()
        # Mock results are internal-only; do not present them as public verification.
        if status == "MOCK-VERIFIED":
            return "DRAFT"
        return str(metadata["status"])
    return "UNVERIFIED"


def assemble(out_dir: Path) -> Dict[str, Any]:
    if not (REPO_ROOT / "dist" / "catalog.json").is_file():
        run_build_catalog()

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Site assets.
    site_dir = REPO_ROOT / "site"
    for name in ("index.html", "styles.css", "app.js"):
        src = site_dir / name
        if src.is_file():
            shutil.copy2(src, out_dir / name)

    # Catalog and archives.
    dist_dir = REPO_ROOT / "dist"
    copy_tree(dist_dir / "catalog.json", out_dir / "catalog.json")
    copy_tree(dist_dir / "catalog.ndjson", out_dir / "catalog.ndjson")
    copy_tree(dist_dir / "archives", out_dir / "archives")

    # All-skills pack.
    make_all_skills_zip(REPO_ROOT / "skills", out_dir / "archives" / "all-skills.zip")

    # Skill previews + enriched catalog.
    catalog = json.loads((out_dir / "catalog.json").read_text(encoding="utf-8"))
    skills = catalog.get("skills", [])
    for entry in skills:
        skill_dir = REPO_ROOT / entry["path"]
        preview_rel = f"previews/{entry['domain']}/{entry['name']}/SKILL.md"
        preview_path = out_dir / preview_rel
        preview_path.parent.mkdir(parents=True, exist_ok=True)
        src_skill = skill_dir / "SKILL.md"
        if src_skill.is_file():
            shutil.copy2(src_skill, preview_path)
        entry["preview_url"] = preview_rel
        entry["status"] = status_for(skill_dir)

    packs = [
        {"name": "all-skills", "label": "Download All (.zip)", "url": "archives/all-skills.zip"},
    ]
    for domain in sorted({e.get("domain", "") for e in skills if e.get("domain")}):
        packs.append(
            {
                "name": domain,
                "label": f"{domain} pack",
                "url": f"archives/{domain}.zip",
            }
        )
    catalog["packs"] = packs

    (out_dir / "catalog.json").write_text(
        json.dumps(catalog, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # GitHub Pages compatibility.
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")
    return catalog


def verify(out_dir: Path) -> int:
    catalog_path = out_dir / "catalog.json"
    if not catalog_path.is_file():
        print("ERROR: missing _site/catalog.json", file=sys.stderr)
        return 1
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    errors: List[str] = []

    def exists(rel: str) -> bool:
        return (out_dir / rel).is_file()

    for entry in catalog.get("skills", []):
        for field in ("archive_url", "preview_url"):
            rel = entry.get(field)
            if not isinstance(rel, str) or not rel:
                errors.append(f"{entry.get('name', '?')}: missing {field}")
                continue
            if not exists(rel):
                errors.append(f"{entry.get('name', '?')}: broken {field}: {rel}")
    for pack in catalog.get("packs", []):
        rel = pack.get("url")
        if not isinstance(rel, str) or not rel:
            errors.append(f"pack missing url: {pack}")
            continue
        if not exists(rel):
            errors.append(f"broken pack url: {rel}")

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print(f"Verified {len(catalog.get('skills', []))} skills and {len(catalog.get('packs', []))} packs.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build the Open Skills static site.")
    parser.add_argument("--out", default="_site", help="Output directory")
    parser.add_argument("--verify", action="store_true", help="Verify all referenced files exist")
    args = parser.parse_args(argv)

    out_dir = Path(args.out)
    assemble(out_dir)
    print(f"Site assembled in {out_dir}")

    if args.verify:
        return verify(out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
PY