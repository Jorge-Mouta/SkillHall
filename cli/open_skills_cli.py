#!/usr/bin/env python3
"""Stdlib-only CLI for discovering, installing, and verifying Open Skills."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Tuple


USER_AGENT = "open-skills-cli/1.0"
HTTP_TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class IndexSource:
    kind: str  # "api_index" or "catalog"
    raw: str
    is_remote: bool
    site_root: str  # base URL (with trailing /) or resolved local directory path
    index_dir: str  # containing URL (with trailing /) or resolved local directory path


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


def is_http_url(value: str) -> bool:
    parsed = urllib.parse.urlparse(value.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _is_api_index_path(norm_path: str) -> bool:
    norm = norm_path.replace("\\", "/")
    return norm == "api/v1/index.json" or norm.endswith("/api/v1/index.json")


def build_index_source(source: str, kind: str) -> IndexSource:
    raw = source.strip()
    if not raw:
        raise ValueError("Index source must not be empty.")
    if is_http_url(raw):
        parsed = urllib.parse.urlparse(raw)
        index_dir = urllib.parse.urljoin(raw, "./")
        if _is_api_index_path(parsed.path):
            site_root = urllib.parse.urljoin(raw, "../../")
        else:
            site_root = index_dir
        return IndexSource(
            kind=kind,
            raw=raw,
            is_remote=True,
            site_root=site_root,
            index_dir=index_dir,
        )
    # Reject non-http URL schemes like file:// or ftp:// when they aren't Windows drive paths.
    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme and len(parsed.scheme) > 1:
        raise ValueError(f"Unsupported URL scheme in source: {raw}")
    index_path = Path(raw).expanduser().resolve()
    index_dir_path = index_path.parent
    if _is_api_index_path(index_path.as_posix()):
        site_root_path = index_path.parent.parent.parent
    else:
        site_root_path = index_dir_path
    return IndexSource(
        kind=kind,
        raw=raw,
        is_remote=False,
        site_root=str(site_root_path),
        index_dir=str(index_dir_path),
    )


def _cache_paths(cache_dir: Path, url: str) -> Tuple[Path, Path]:
    key = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return cache_dir / f"{key}.body", cache_dir / f"{key}.meta.json"


def fetch_url_bytes(
    url: str,
    cache_dir: Optional[Path] = None,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> bytes:
    if not is_http_url(url):
        raise ValueError(f"Unsupported URL (expected http or https): {url}")

    headers: Dict[str, str] = {"User-Agent": USER_AGENT}
    body_path: Optional[Path] = None
    meta_path: Optional[Path] = None
    cached_etag = ""

    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        body_path, meta_path = _cache_paths(cache_dir, url)
        if body_path.is_file() and meta_path.is_file():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                if isinstance(meta, dict):
                    cached_etag = str(meta.get("etag", "")).strip()
            except (json.JSONDecodeError, OSError):
                cached_etag = ""
        if cached_etag:
            headers["If-None-Match"] = cached_etag

    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
            etag = (resp.headers.get("ETag") or "").strip()
            if cache_dir is not None and body_path is not None and meta_path is not None:
                body_path.write_bytes(data)
                meta_path.write_text(
                    json.dumps({"url": url, "etag": etag}, indent=2) + "\n",
                    encoding="utf-8",
                )
            return data
    except urllib.error.HTTPError as exc:
        if exc.code == 304 and body_path is not None and body_path.is_file():
            return body_path.read_bytes()
        raise urllib.error.HTTPError(
            exc.url,
            exc.code,
            f"HTTP {exc.code} fetching {url}: {exc.reason}",
            exc.headers,
            exc.fp,
        ) from exc


def skill_id_for(skill: Dict[str, Any]) -> str:
    explicit = str(skill.get("id", "")).strip()
    if explicit:
        return explicit
    name = str(skill.get("name", "")).strip()
    domain = str(skill.get("domain", "")).strip()
    if domain and name:
        return f"{domain}/{name}"
    return name


def normalize_skill(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("Each skill entry in catalog/index must be a JSON object.")
    skill = dict(raw)
    name = str(skill.get("name", "")).strip()
    domain = str(skill.get("domain", "")).strip()
    skill_id = skill_id_for(skill)
    archive_sha = str(skill.get("archive_sha256") or skill.get("sha256") or "").strip()
    skill_md_sha = str(skill.get("skill_md_sha256") or skill.get("skill_sha256") or "").strip()
    summary = skill.get("summary")
    if summary is None:
        summary = skill.get("description", "")
    tags = skill.get("tags")
    if not isinstance(tags, list):
        tags = []

    skill["id"] = skill_id
    skill["name"] = name
    skill["domain"] = domain
    skill["summary"] = str(summary or "")
    skill["tags"] = tags
    if archive_sha:
        skill["archive_sha256"] = archive_sha
        skill.setdefault("sha256", archive_sha)
    if skill_md_sha:
        skill["skill_md_sha256"] = skill_md_sha
    return skill


def load_skills_from_source(
    source_info: IndexSource,
    cache_dir: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    if source_info.is_remote:
        raw_bytes = fetch_url_bytes(source_info.raw, cache_dir=cache_dir)
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"Index response is not valid UTF-8: {source_info.raw}") from exc
    else:
        path = Path(source_info.raw).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"Catalog/index not found: {path}")
        text = path.read_text(encoding="utf-8")

    data = json.loads(text)
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict) and isinstance(data.get("skills"), list):
        items = data["skills"]
    else:
        raise ValueError("Catalog/index must be a list or an object with a 'skills' array.")
    return [normalize_skill(item) for item in items]


def load_catalog(path: Path) -> List[Dict[str, Any]]:
    """Backward-compatible helper for loading a local catalog.json."""
    return load_skills_from_source(build_index_source(str(path), "catalog"))


def find_skill(skills: List[Dict[str, Any]], selector: str) -> Dict[str, Any]:
    raw = selector.strip()
    if not raw:
        raise ValueError("Skill identifier must not be empty.")
    norm = raw.replace("\\", "/")

    exact_matches = [
        skill
        for skill in skills
        if skill_id_for(skill) == norm
        or (
            skill.get("domain")
            and skill.get("name")
            and f"{skill['domain']}/{skill['name']}" == norm
        )
    ]
    if len(exact_matches) == 1:
        return exact_matches[0]
    if len(exact_matches) > 1:
        ids = ", ".join(sorted(skill_id_for(s) for s in exact_matches))
        raise ValueError(f"Ambiguous skill identifier '{raw}' (matches: {ids}).")

    if "/" in norm:
        raise KeyError(f"Skill not found: {raw}")

    name_matches = [skill for skill in skills if skill.get("name") == norm]
    if not name_matches:
        raise KeyError(f"Skill not found: {raw}")
    if len(name_matches) > 1:
        ids = ", ".join(sorted(skill_id_for(s) for s in name_matches))
        raise ValueError(
            f"Ambiguous bare skill name '{raw}' (matches: {ids}). Specify <domain>/<name>."
        )
    return name_matches[0]


def resolve_archive(
    skill: Dict[str, Any],
    source_info: IndexSource,
    cache_dir: Optional[Path] = None,
) -> Tuple[Path, Optional[Path]]:
    """Resolve a skill archive to a local path.

    Returns (archive_path, temp_dir_to_cleanup).
    """
    url = str(skill.get("archive_url", "")).strip()
    label = skill_id_for(skill) or skill.get("name", "<unknown>")
    if not url:
        raise ValueError(f"Skill has no archive_url: {label}")

    if is_http_url(url):
        target_url = url
    else:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme and len(parsed.scheme) > 1:
            raise ValueError(f"Unsupported archive URL scheme for {label}: {url}")
        target_url = urllib.parse.urljoin(source_info.site_root, url) if source_info.is_remote else ""

    if source_info.is_remote or is_http_url(url):
        data = fetch_url_bytes(target_url, cache_dir=cache_dir)
        tmp_dir = Path(tempfile.mkdtemp(prefix="open-skills-"))
        safe_name = Path(skill.get("name") or "skill").name or "skill"
        local = tmp_dir / f"{safe_name}.zip"
        try:
            local.write_bytes(data)
        except Exception:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            raise
        return local, tmp_dir

    candidates: List[Path] = []
    seen: set[Path] = set()
    for base_str in (source_info.site_root, source_info.index_dir, str(Path.cwd())):
        candidate = (Path(base_str) / url).resolve()
        if candidate not in seen:
            seen.add(candidate)
            candidates.append(candidate)
    for candidate in candidates:
        if candidate.is_file():
            return candidate, None
    raise FileNotFoundError(f"Archive not found for {label}: {url}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_extract(zip_path: Path, dest: Path) -> None:
    dest_resolved = dest.resolve()
    dest_resolved.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.infolist():
            member_name = member.filename.replace("\\", "/")
            if member_name.startswith("/") or os.path.isabs(member.filename):
                raise ValueError(f"Unsafe absolute archive member path: {member.filename}")
            drive, _ = os.path.splitdrive(member.filename)
            if drive:
                raise ValueError(f"Unsafe drive-qualified archive member path: {member.filename}")
            if ".." in PurePosixPath(member_name).parts:
                raise ValueError(f"Unsafe archive member path traversal: {member.filename}")
            mode = (member.external_attr >> 16) & 0o170000
            if mode == stat.S_IFLNK:
                raise ValueError(f"Unsafe symlink archive member: {member.filename}")
            target = (dest_resolved / member_name).resolve()
            if not target.is_relative_to(dest_resolved):
                raise ValueError(f"Unsafe archive member path: {member.filename}")
        zf.extractall(dest_resolved)


def _source_from_args(args: argparse.Namespace) -> Tuple[Optional[IndexSource], bool]:
    """Return (source_info, explicitly_provided)."""
    api_index = getattr(args, "api_index", None)
    catalog = getattr(args, "catalog", None)
    if api_index and catalog:
        raise ValueError("Specify only one of --api-index or --catalog.")
    if api_index:
        return build_index_source(api_index, "api_index"), True
    if catalog:
        return build_index_source(catalog, "catalog"), True
    return None, False


def _required_source_from_args(args: argparse.Namespace) -> IndexSource:
    source_info, _ = _source_from_args(args)
    if source_info is not None:
        return source_info
    return build_index_source(str(default_catalog_path()), "catalog")


def _cache_dir_from_args(args: argparse.Namespace) -> Optional[Path]:
    raw = getattr(args, "cache_dir", None)
    if not raw:
        return None
    return Path(raw).expanduser()


def _source_flag(source_info: IndexSource) -> str:
    flag = "--api-index" if source_info.kind == "api_index" else "--catalog"
    return f"{flag} {source_info.raw}"


def _load_lockfile(lockfile_path: Path) -> Dict[str, Any]:
    if not lockfile_path.is_file():
        return {"skills": {}}
    raw = json.loads(lockfile_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Lockfile must be a JSON object: {lockfile_path}")
    if "skills" not in raw or not isinstance(raw["skills"], dict):
        raise ValueError(f"Lockfile must contain a 'skills' object: {lockfile_path}")
    return raw


def _save_lockfile(lockfile_path: Path, lock: Dict[str, Any]) -> None:
    lockfile_path.parent.mkdir(parents=True, exist_ok=True)
    lockfile_path.write_text(
        json.dumps(lock, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def cmd_search(args: argparse.Namespace) -> int:
    source_info = _required_source_from_args(args)
    cache_dir = _cache_dir_from_args(args)
    skills = load_skills_from_source(source_info, cache_dir=cache_dir)
    query = args.query.lower().strip()
    results: List[Dict[str, Any]] = []
    for skill in skills:
        haystack = " ".join(
            [
                skill_id_for(skill),
                str(skill.get("name", "")),
                str(skill.get("domain", "")),
                str(skill.get("summary", "")),
                str(skill.get("description", "")),
                " ".join(str(t) for t in skill.get("tags", [])),
            ]
        ).lower()
        if query in haystack:
            if args.domain and skill.get("domain") != args.domain:
                continue
            if args.tag and args.tag not in skill.get("tags", []):
                continue
            results.append(skill)
    results.sort(key=lambda s: (skill_id_for(s), s.get("name", "")))
    if args.limit:
        results = results[: args.limit]
    if args.format == "json":
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0
    if not results:
        print("No skills found.")
        return 0
    src_flag = _source_flag(source_info)
    for skill in results:
        sid = skill_id_for(skill)
        print(f"{sid}  [{skill.get('domain', '')}]  v{skill.get('version', '')}")
        print(f"  {skill.get('summary', '')}")
        print(f"  tags: {', '.join(str(t) for t in skill.get('tags', []))}")
        print(f"  install: python cli/open_skills_cli.py install {sid} {src_flag}")
    return 0


def cmd_info(args: argparse.Namespace) -> int:
    source_info = _required_source_from_args(args)
    cache_dir = _cache_dir_from_args(args)
    skills = load_skills_from_source(source_info, cache_dir=cache_dir)
    skill = find_skill(skills, args.skill)
    if args.format == "json":
        print(json.dumps(skill, indent=2, ensure_ascii=False))
        return 0
    sid = skill_id_for(skill)
    print(f"ID:              {sid}")
    print(f"Name:            {skill.get('name')}")
    print(f"Domain:          {skill.get('domain')}")
    print(f"Version:         {skill.get('version')}")
    print(f"Summary:         {skill.get('summary')}")
    print(f"Tags:            {', '.join(str(t) for t in skill.get('tags', []))}")
    if skill.get("path"):
        print(f"Path:            {skill.get('path')}")
    print(f"Archive SHA256:  {skill.get('archive_sha256') or skill.get('sha256', '')}")
    if skill.get("skill_md_sha256"):
        print(f"SKILL.md SHA256: {skill.get('skill_md_sha256')}")
    if skill.get("token_estimate") is not None:
        print(f"Token Estimate:  {skill.get('token_estimate')}")
    if skill.get("verification") is not None:
        print(f"Verification:    {skill.get('verification')}")
    print(f"Archive:         {skill.get('archive_url')}")
    if skill.get("manifest_url"):
        print(f"Manifest URL:    {skill.get('manifest_url')}")
    if skill.get("skill_url"):
        print(f"Skill URL:       {skill.get('skill_url')}")
    print(f"Install:         python cli/open_skills_cli.py install {sid} {_source_flag(source_info)}")
    return 0


def _install_one(
    skill: Dict[str, Any],
    source_info: IndexSource,
    dest: Path,
    cache_dir: Optional[Path],
) -> Dict[str, Any]:
    sid = skill_id_for(skill)
    name = str(skill.get("name", "")).strip()
    if not name or "/" in name or "\\" in name or name in (".", ".."):
        raise ValueError(f"Unsafe or missing skill name for {sid}: {name!r}")

    expected_archive_sha = str(skill.get("archive_sha256") or skill.get("sha256") or "").strip()
    if not expected_archive_sha:
        raise ValueError(f"Skill entry missing archive_sha256/sha256: {sid}")

    archive_path, tmp_dir = resolve_archive(skill, source_info, cache_dir=cache_dir)
    try:
        actual_archive_sha = sha256_file(archive_path)
        if actual_archive_sha != expected_archive_sha:
            raise ValueError(
                f"Archive SHA-256 mismatch for {sid}: "
                f"expected {expected_archive_sha}, got {actual_archive_sha}"
            )
        safe_extract(archive_path, dest)
    finally:
        if tmp_dir is not None:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    skill_dir = dest / name
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        shutil.rmtree(skill_dir, ignore_errors=True)
        raise FileNotFoundError(f"Extracted archive for {sid} missing SKILL.md at {skill_md}")

    actual_skill_md_sha = sha256_file(skill_md)
    expected_skill_md_sha = str(skill.get("skill_md_sha256") or "").strip()
    if expected_skill_md_sha and actual_skill_md_sha != expected_skill_md_sha:
        shutil.rmtree(skill_dir, ignore_errors=True)
        raise ValueError(
            f"SKILL.md SHA-256 mismatch for {sid}: "
            f"expected {expected_skill_md_sha}, got {actual_skill_md_sha}"
        )

    entry: Dict[str, Any] = {
        "id": sid,
        "name": name,
        "version": skill.get("version"),
        "domain": skill.get("domain"),
        "path": str(skill_dir),
        "archive_sha256": expected_archive_sha,
        "skill_md_sha256": actual_skill_md_sha,
        "skill_sha256": actual_skill_md_sha,
        "archive_url": skill.get("archive_url"),
        "source": source_info.raw,
        "installed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    if source_info.kind == "api_index":
        entry["api_index"] = source_info.raw
    else:
        entry["catalog"] = source_info.raw
    return entry


def cmd_install(args: argparse.Namespace) -> int:
    source_info = _required_source_from_args(args)
    cache_dir = _cache_dir_from_args(args)
    skills = load_skills_from_source(source_info, cache_dir=cache_dir)

    # Resolve all requested skills before mutating dest or lockfile.
    selected: List[Dict[str, Any]] = [find_skill(skills, selector) for selector in args.skills]

    dest = Path(args.dest).expanduser()
    dest.mkdir(parents=True, exist_ok=True)
    lockfile_path = Path(args.lockfile).expanduser() if args.lockfile else None
    lock: Optional[Dict[str, Any]] = None
    if lockfile_path is not None:
        lock = _load_lockfile(lockfile_path)

    for skill in selected:
        entry = _install_one(skill, source_info, dest, cache_dir)
        sid = entry["id"]
        if lock is not None and lockfile_path is not None:
            lock["skills"][sid] = entry
            _save_lockfile(lockfile_path, lock)
        print(f"Installed {sid} v{entry.get('version')} to {entry['path']}")

    if lockfile_path is not None:
        print(f"Lockfile updated: {lockfile_path}")
    return 0


def _recorded_source_for_entry(entry: Dict[str, Any]) -> Optional[IndexSource]:
    api_index = entry.get("api_index")
    if isinstance(api_index, str) and api_index.strip():
        return build_index_source(api_index.strip(), "api_index")
    catalog = entry.get("catalog")
    if isinstance(catalog, str) and catalog.strip():
        kind = "api_index" if _is_api_index_path(catalog.strip()) else "catalog"
        return build_index_source(catalog.strip(), kind)
    source = entry.get("source")
    if isinstance(source, str) and source.strip():
        kind = "api_index" if _is_api_index_path(source.strip()) else "catalog"
        return build_index_source(source.strip(), kind)
    return None


def _find_skill_for_lock_entry(
    skills: List[Dict[str, Any]],
    key: str,
    entry: Dict[str, Any],
) -> Dict[str, Any]:
    candidates: List[str] = []
    entry_id = str(entry.get("id", "")).strip()
    if entry_id:
        candidates.append(entry_id)
    domain = str(entry.get("domain", "")).strip()
    name = str(entry.get("name", "")).strip()
    if domain and name:
        candidates.append(f"{domain}/{name}")
    if key.strip():
        candidates.append(key.strip())
    if name:
        candidates.append(name)

    last_error: Optional[Exception] = None
    seen: set[str] = set()
    for selector in candidates:
        if selector in seen:
            continue
        seen.add(selector)
        try:
            return find_skill(skills, selector)
        except KeyError as exc:
            last_error = exc
    if last_error is not None:
        raise last_error
    raise KeyError(f"Skill not found for lockfile entry: {key}")


def cmd_verify(args: argparse.Namespace) -> int:
    lockfile_path = Path(args.lockfile).expanduser()
    if not lockfile_path.is_file():
        raise FileNotFoundError(f"Lockfile not found: {lockfile_path}")
    lock = json.loads(lockfile_path.read_text(encoding="utf-8"))
    if not isinstance(lock, dict):
        raise ValueError("Lockfile must be a JSON object.")
    entries = lock.get("skills", lock)
    if not isinstance(entries, dict):
        raise ValueError("Lockfile must contain a 'skills' object.")

    explicit_source, explicit_provided = _source_from_args(args)
    cache_dir = _cache_dir_from_args(args)
    index_cache: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}

    def get_index_skills(source_info: IndexSource) -> List[Dict[str, Any]]:
        cache_key = (source_info.kind, source_info.raw)
        if cache_key not in index_cache:
            index_cache[cache_key] = load_skills_from_source(source_info, cache_dir=cache_dir)
        return index_cache[cache_key]

    ok = True
    for key, entry in entries.items():
        if not isinstance(entry, dict):
            print(f"{key}: FAIL (invalid lockfile entry)")
            ok = False
            continue

        path = Path(str(entry.get("path", "")))
        skill_md = path / "SKILL.md"
        expected_skill_md_sha = str(
            entry.get("skill_md_sha256") or entry.get("skill_sha256") or ""
        ).strip()
        expected_archive_sha = str(entry.get("archive_sha256") or "").strip()

        status = "PASS"
        if not path.is_dir():
            status = "FAIL (missing directory)"
            ok = False
        elif not skill_md.is_file():
            status = "FAIL (missing SKILL.md)"
            ok = False
        elif not expected_skill_md_sha:
            status = "FAIL (missing skill_md_sha256 in lockfile)"
            ok = False
        else:
            actual_skill_md_sha = sha256_file(skill_md)
            if actual_skill_md_sha != expected_skill_md_sha:
                status = (
                    f"FAIL (SKILL.md SHA-256 mismatch: "
                    f"expected {expected_skill_md_sha}, got {actual_skill_md_sha})"
                )
                ok = False

        if status == "PASS" and expected_archive_sha:
            source_info = explicit_source if explicit_provided else _recorded_source_for_entry(entry)
            if source_info is not None:
                try:
                    skills = get_index_skills(source_info)
                    skill = _find_skill_for_lock_entry(skills, key, entry)

                    index_skill_md_sha = str(skill.get("skill_md_sha256") or "").strip()
                    if index_skill_md_sha and index_skill_md_sha != expected_skill_md_sha:
                        status = (
                            f"FAIL (index skill_md_sha256 mismatch: "
                            f"index {index_skill_md_sha}, lockfile {expected_skill_md_sha})"
                        )
                        ok = False

                    index_archive_sha = str(
                        skill.get("archive_sha256") or skill.get("sha256") or ""
                    ).strip()
                    if status == "PASS" and index_archive_sha and index_archive_sha != expected_archive_sha:
                        status = (
                            f"FAIL (index archive_sha256 mismatch: "
                            f"index {index_archive_sha}, lockfile {expected_archive_sha})"
                        )
                        ok = False

                    if status == "PASS":
                        archive_path, tmp_dir = resolve_archive(skill, source_info, cache_dir=cache_dir)
                        try:
                            actual_archive_sha = sha256_file(archive_path)
                        finally:
                            if tmp_dir is not None:
                                shutil.rmtree(tmp_dir, ignore_errors=True)
                        if actual_archive_sha != expected_archive_sha:
                            status = (
                                f"FAIL (archive SHA-256 mismatch: "
                                f"expected {expected_archive_sha}, got {actual_archive_sha})"
                            )
                            ok = False
                except urllib.error.URLError as exc:
                    if explicit_provided:
                        status = f"FAIL (archive source unreachable: {exc})"
                        ok = False
                    else:
                        status = f"PASS (WARN: offline archive check skipped: {exc})"
                except (FileNotFoundError, KeyError, ValueError, json.JSONDecodeError, OSError) as exc:
                    status = f"FAIL (archive verification error: {exc})"
                    ok = False

        print(f"{key}: {status} ({path})")
    return 0 if ok else 1


def _add_common_source_options(parser: argparse.ArgumentParser, suppress_defaults: bool = False) -> None:
    default_val: Any = argparse.SUPPRESS if suppress_defaults else None
    parser.add_argument("--catalog", default=default_val, help="Path or URL to catalog.json")
    parser.add_argument(
        "--api-index",
        default=default_val,
        help="Path or URL to Static Agent API index.json (e.g. _site/api/v1/index.json)",
    )
    parser.add_argument(
        "--cache-dir",
        default=default_val,
        help="Optional directory for HTTP ETag / If-None-Match caching",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Open Skills CLI")
    _add_common_source_options(parser, suppress_defaults=False)
    sub = parser.add_subparsers(dest="command", required=True)

    p_search = sub.add_parser("search", help="Search skills")
    _add_common_source_options(p_search, suppress_defaults=True)
    p_search.add_argument("query")
    p_search.add_argument("--domain")
    p_search.add_argument("--tag")
    p_search.add_argument("--limit", type=int, default=0)
    p_search.add_argument("--format", choices=("text", "json"), default="text")
    p_search.set_defaults(func=cmd_search)

    p_info = sub.add_parser("info", help="Show skill details")
    _add_common_source_options(p_info, suppress_defaults=True)
    p_info.add_argument("skill")
    p_info.add_argument("--format", choices=("text", "json"), default="text")
    p_info.set_defaults(func=cmd_info)

    p_install = sub.add_parser("install", help="Install one or more skills")
    _add_common_source_options(p_install, suppress_defaults=True)
    p_install.add_argument("skills", nargs="+", help="Skill ID(s) (<domain>/<name> or <name>)")
    p_install.add_argument("--dest", default=".skills", help="Destination directory")
    p_install.add_argument("--lockfile", default=".skills-lock.json", help="Lockfile path")
    p_install.set_defaults(func=cmd_install)

    p_verify = sub.add_parser("verify", help="Verify installed skills")
    _add_common_source_options(p_verify, suppress_defaults=True)
    p_verify.add_argument("--lockfile", default=".skills-lock.json", help="Lockfile path")
    p_verify.set_defaults(func=cmd_verify)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (
        FileNotFoundError,
        KeyError,
        ValueError,
        json.JSONDecodeError,
        zipfile.BadZipFile,
        urllib.error.URLError,
        urllib.error.HTTPError,
        OSError,
    ) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
