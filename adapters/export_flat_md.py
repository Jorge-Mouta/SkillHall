#!/usr/bin/env python3
"""Export canonical skills to a flat Markdown folder plus INDEX.md.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import List, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import lint_skill  # noqa: E402


def load_catalog(catalog_path: Optional[Path]) -> List[dict]:
    if catalog_path is None or not catalog_path.is_file():
        return []
    data = json.loads(catalog_path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if isinstance(data.get("skills"), list):
            return data["skills"]
    return []


def discover_skills(repo_root: Path) -> List[dict]:
    skills_root = repo_root / "skills"
    found: List[dict] = []
    if not skills_root.is_dir():
        return found
    for domain_dir in sorted(skills_root.iterdir()):
        if not domain_dir.is_dir():
            continue
        for skill_dir in sorted(domain_dir.iterdir()):
            skill_md = skill_dir / "SKILL.md"
            if not skill_dir.is_dir() or not skill_md.is_file():
                continue
            text = lint_skill.check_encoding(skill_md, [], skill_md.relative_to(repo_root).as_posix())
            if text is None:
                continue
            fm, _body, _errs = lint_skill.parse_frontmatter(text)
            found.append(
                {
                    "name": str(fm.get("name") or skill_dir.name),
                    "domain": domain_dir.name,
                    "version": (
                        (fm.get("metadata", {}) or {}).get("version")
                        if isinstance(fm.get("metadata"), dict)
                        else fm.get("version")
                    )
                    or "0.0.0",
                    "summary": str(fm.get("description") or ""),
                    "tags": [],
                    "path": f"skills/{domain_dir.name}/{skill_dir.name}",
                    "_skill_dir": str(skill_dir),
                }
            )
    return found


def select_skills(all_skills: List[dict], selected: List[str]) -> List[dict]:
    if not selected:
        return all_skills
    wanted = {s.strip() for s in selected}
    return [s for s in all_skills if s.get("name") in wanted]


def export(skills: List[dict], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.md"):
        old.unlink()
    index_lines = ["# Skill Index", "", "| Skill | Domain | Summary |", "|---|---|---|"]
    for skill in skills:
        skill_dir = Path(skill["_skill_dir"]) if "_skill_dir" in skill else None
        if skill_dir is None:
            # Resolve from repo-relative path.
            skill_dir = REPO_ROOT / skill["path"]
        src = skill_dir / "SKILL.md"
        if not src.is_file():
            raise FileNotFoundError(f"Missing SKILL.md for {skill.get('name')}: {src}")
        dest = out_dir / f"{skill['name']}.md"
        shutil.copyfile(src, dest)
        summary = str(skill.get("summary", "")).replace("|", "\\|")
        index_lines.append(f"| {skill['name']} | {skill.get('domain', '')} | {summary} |")
    (out_dir / "INDEX.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Export canonical skills to flat Markdown.")
    parser.add_argument("--catalog", help="Path to catalog.json")
    parser.add_argument("--out", required=True, help="Output directory")
    parser.add_argument("--skills", nargs="*", default=[], help="Optional skill names to export")
    args = parser.parse_args(argv)

    catalog_path = Path(args.catalog) if args.catalog else None
    skills = load_catalog(catalog_path)
    if not skills:
        skills = discover_skills(REPO_ROOT)
    # Attach local paths if catalog entries lack them.
    for skill in skills:
        if "_skill_dir" not in skill:
            skill["_skill_dir"] = str(REPO_ROOT / skill["path"])
    skills = select_skills(skills, args.skills)
    if not skills:
        raise SystemExit("No skills selected for export.")

    out_dir = Path(args.out)
    export(skills, out_dir)
    print(f"Exported {len(skills)} skill(s) to {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
PY