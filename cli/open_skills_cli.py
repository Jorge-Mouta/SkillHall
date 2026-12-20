#!/usr/bin/env python3
"""Stdlib-only CLI for discovering and installing Open Skills."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def default_catalog_path() -> Path:
    candidates = [
        Path("dist/catalog.json"),
        Path("catalog.json"),
        Path(__file__).resolve().parents[1] / "dist" / "catalog.json",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return Path("dist/catalog.json")


def load_catalog(path: Path) -> List[dict]:
    if not path.is_file():
        raise FileNotFoundError(f"Catalog not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("skills"), list):
        return data["skills"]
    raise ValueError("Catalog must be a list or an object with a 'skills' array.")


def find_skill(skills: List[dict], name: str) -> dict:
    for skill in skills:
        if skill.get("name") == name:
            return skill
    raise KeyError(f"Skill not found in catalog: {name}")


def resolve_archive(skill: dict, catalog_path: Path) -> Path:
    url = str(skill.get("archive_url", "")).strip()
    if not url:
        raise ValueError(f"Skill has no archive_url: {skill.get('name')}")
    if url.startswith(("http://", "https://")):
        tmp = Path(tempfile.mkdtemp(prefix="open-skills-"))
        local = tmp / f"{skill['name']}.zip"
        urllib.request.urlretrieve(url, local)
        return local
    # Relative to the catalog file first, then current working directory.
    for base in (catalog_path.parent, Path.cwd()):
        candidate = (base / url).resolve()
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Archive not found for {skill.get('name')}: {url}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_extract(zip_path: Path, dest: Path) -> None:
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.infolist():
            target = (dest / member.filename).resolve()
            if not str(target).startswith(str(dest) + os.sep) and target != dest:
                raise ValueError(f"Unsafe archive member path: {member.filename}")
        zf.extractall(dest)


def cmd_search(args: argparse.Namespace) -> int:
    skills = load_catalog(Path(args.catalog))
    query = args.query.lower().strip()
    results = []
    for skill in skills:
        haystack = " ".join(
            [
                str(skill.get("name", "")),
                str(skill.get("domain", "")),
                str(skill.get("summary", "")),
                " ".join(skill.get("tags", [])),
            ]
        ).lower()
        if query in haystack:
            if args.domain and skill.get("domain") != args.domain:
                continue
            if args.tag and args.tag not in skill.get("tags", []):
                continue
            results.append(skill)
    results.sort(key=lambda s: s.get("name", ""))
    if args.limit:
        results = results[: args.limit]
    if args.format == "json":
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0
    if not results:
        print("No skills found.")
        return 0
    for skill in results:
        print(f"{skill['name']}  [{skill.get('domain', '')}]  v{skill.get('version', '')}")
        print(f"  {skill.get('summary', '')}")
        print(f"  tags: {', '.join(skill.get('tags', []))}")
        print(f"  install: python cli/open_skills_cli.py install {skill['name']} --catalog {args.catalog}")
    return 0


def cmd_info(args: argparse.Namespace) -> int:
    skills = load_catalog(Path(args.catalog))
    skill = find_skill(skills, args.skill)
    if args.format == "json":
        print(json.dumps(skill, indent=2, ensure_ascii=False))
        return 0
    print(f"Name:    {skill.get('name')}")
    print(f"Domain:  {skill.get('domain')}")
    print(f"Version: {skill.get('version')}")
    print(f"Summary: {skill.get('summary')}")
    print(f"Tags:    {', '.join(skill.get('tags', []))}")
    print(f"Path:    {skill.get('path')}")
    print(f"SHA256:  {skill.get('sha256')}")
    print(f"Archive: {skill.get('archive_url')}")
    print(f"Install: python cli/open_skills_cli.py install {skill['name']} --catalog {args.catalog}")
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    catalog_path = Path(args.catalog)
    skills = load_catalog(catalog_path)
    skill = find_skill(skills, args.skill)
    dest = Path(args.dest).expanduser()
    dest.mkdir(parents=True, exist_ok=True)

    archive_path = resolve_archive(skill, catalog_path)
    actual_sha = sha256_file(archive_path)
    if actual_sha != skill.get("sha256"):
        raise ValueError(
            f"Archive SHA-256 mismatch for {skill['name']}: "
            f"expected {skill.get('sha256')}, got {actual_sha}"
        )

    safe_extract(archive_path, dest)

    skill_dir = dest / skill["name"]
    skill_md = skill_dir / "SKILL.md"
    skill_sha = sha256_file(skill_md) if skill_md.is_file() else ""

    lockfile_path = Path(args.lockfile).expanduser() if args.lockfile else None
    if lockfile_path is not None:
        lockfile_path.parent.mkdir(parents=True, exist_ok=True)
        lock: Dict[str, Any] = {}
        if lockfile_path.is_file():
            try:
                lock = json.loads(lockfile_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                lock = {}
        if not isinstance(lock, dict):
            lock = {}
        lock.setdefault("skills", {})
        if not isinstance(lock["skills"], dict):
            lock["skills"] = {}
        lock["skills"][skill["name"]] = {
            "version": skill.get("version"),
            "domain": skill.get("domain"),
            "path": str(skill_dir),
            "archive_sha256": skill.get("sha256"),
            "skill_sha256": skill_sha,
            "catalog": str(catalog_path),
            "installed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        lockfile_path.write_text(json.dumps(lock, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Installed {skill['name']} v{skill.get('version')} to {skill_dir}")
    if lockfile_path is not None:
        print(f"Lockfile updated: {lockfile_path}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    lockfile_path = Path(args.lockfile).expanduser()
    if not lockfile_path.is_file():
        raise FileNotFoundError(f"Lockfile not found: {lockfile_path}")
    lock = json.loads(lockfile_path.read_text(encoding="utf-8"))
    entries = lock.get("skills", lock if isinstance(lock, dict) else {})
    if not isinstance(entries, dict):
        raise ValueError("Lockfile must contain a 'skills' object.")
    ok = True
    for name, entry in entries.items():
        path = Path(entry.get("path", ""))
        skill_md = path / "SKILL.md"
        status = "PASS"
        if not path.is_dir():
            status = "FAIL (missing directory)"
            ok = False
        elif not skill_md.is_file():
            status = "FAIL (missing SKILL.md)"
            ok = False
        elif entry.get("skill_sha256"):
            actual = sha256_file(skill_md)
            if actual != entry["skill_sha256"]:
                status = "FAIL (SHA-256 mismatch)"
                ok = False
        print(f"{name}: {status} ({path})")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Open Skills CLI")
    parser.add_argument("--catalog", default=None, help="Path to catalog.json")
    sub = parser.add_subparsers(dest="command", required=True)

    catalog_option = {"default": None, "help": "Path to catalog.json"}

    p_search = sub.add_parser("search", help="Search skills")
    p_search.add_argument("--catalog", **catalog_option)
    p_search.add_argument("query")
    p_search.add_argument("--domain")
    p_search.add_argument("--tag")
    p_search.add_argument("--limit", type=int, default=0)
    p_search.add_argument("--format", choices=("text", "json"), default="text")
    p_search.set_defaults(func=cmd_search)

    p_info = sub.add_parser("info", help="Show skill details")
    p_info.add_argument("--catalog", **catalog_option)
    p_info.add_argument("skill")
    p_info.add_argument("--format", choices=("text", "json"), default="text")
    p_info.set_defaults(func=cmd_info)

    p_install = sub.add_parser("install", help="Install a skill")
    p_install.add_argument("--catalog", **catalog_option)
    p_install.add_argument("skill")
    p_install.add_argument("--dest", default=".skills", help="Destination directory")
    p_install.add_argument("--lockfile", default=".skills-lock.json", help="Lockfile path")
    p_install.set_defaults(func=cmd_install)

    p_verify = sub.add_parser("verify", help="Verify installed skills")
    p_verify.add_argument("--catalog", **catalog_option)
    p_verify.add_argument("--lockfile", default=".skills-lock.json", help="Lockfile path")
    p_verify.set_defaults(func=cmd_verify)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.catalog is None:
        args.catalog = str(default_catalog_path())
    try:
        return args.func(args)
    except (FileNotFoundError, KeyError, ValueError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
PY