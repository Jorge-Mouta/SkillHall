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
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Tuple


USER_AGENT = "open-skills-cli/1.1"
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


def _safe_path_part(part: str) -> bool:
    # Packages must remain unambiguous on POSIX and Windows.
    reserved = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
    return (
        bool(part) and part not in (".", "..") and not part.endswith((".", " "))
        and not any(ord(ch) < 32 or ch in '<>:"/\\|?*' for ch in part)
        and part.split(".", 1)[0].upper() not in reserved
    )


def safe_extract(zip_path: Path, dest: Path, expected_root: Optional[str] = None) -> Dict[str, str]:
    dest_resolved = dest.resolve()
    with zipfile.ZipFile(zip_path) as zf:
        parsed: List[Tuple[zipfile.ZipInfo, List[str], bool]] = []
        seen_paths: set[str] = set()
        top_roots: set[str] = set()
        for member in zf.infolist():
            raw_name = member.filename
            if not raw_name or '\x00' in raw_name or '\\' in raw_name:
                raise ValueError(f'Unsafe archive member path: {member.filename!r}')
            if raw_name.startswith('/') or os.path.isabs(raw_name):
                raise ValueError(f'Unsafe absolute archive member path: {member.filename}')
            drive, _ = os.path.splitdrive(raw_name)
            if drive:
                raise ValueError(f'Unsafe drive-qualified archive member path: {member.filename}')
            is_dir = raw_name.endswith('/')
            trimmed = raw_name[:-1] if is_dir else raw_name
            if not trimmed:
                raise ValueError(f'Unsafe archive member path: {member.filename}')
            raw_parts = trimmed.split('/')
            if any(not _safe_path_part(part) for part in raw_parts):
                raise ValueError(f'Unsafe archive member path: {member.filename}')
            if PurePosixPath(trimmed).is_absolute():
                raise ValueError(f'Unsafe absolute archive member path: {member.filename}')
            mode = (member.external_attr >> 16) & 0o170000
            if mode == stat.S_IFLNK:
                raise ValueError(f'Unsafe symlink archive member: {member.filename}')
            if mode and mode not in (stat.S_IFREG, stat.S_IFDIR):
                raise ValueError(f'Unsafe special archive member: {member.filename}')
            if mode == stat.S_IFDIR and not is_dir:
                raise ValueError(f'Archive directory member missing trailing slash: {member.filename}')
            if mode == stat.S_IFREG and is_dir:
                raise ValueError(f'Archive file member has trailing slash: {member.filename}')
            if expected_root is not None and raw_parts[0] != expected_root:
                raise ValueError(f'Archive member outside expected skill folder {expected_root!r}: {member.filename}')
            if expected_root is None:
                top_roots.add(raw_parts[0])
            if len(raw_parts) == 1 and not is_dir:
                raise ValueError(f'Archive file outside a top-level skill folder: {member.filename}')
            path_key = '/'.join(raw_parts).casefold()
            if path_key in seen_paths:
                raise ValueError(f'Duplicate archive member path: {member.filename}')
            seen_paths.add(path_key)
            parsed.append((member, raw_parts, is_dir))
        if expected_root is None:
            if len(top_roots) != 1:
                raise ValueError('Archive must contain exactly one top-level skill folder')
            expected_root = next(iter(top_roots))
        canonical_paths: Dict[str, str] = {}
        for _, parts, _ in parsed:
            for index in range(1, len(parts) + 1):
                prefix = "/".join(parts[:index])
                previous = canonical_paths.setdefault(prefix.casefold(), prefix)
                if previous != prefix:
                    raise ValueError(f"Archive path case collision: {previous} and {prefix}")
        file_paths = {'/'.join(parts).casefold() for _, parts, is_dir in parsed if not is_dir}
        for _, parts, _ in parsed:
            member_path = '/'.join(parts)
            for index in range(1, len(parts)):
                ancestor = '/'.join(parts[:index])
                if ancestor.casefold() in file_paths:
                    raise ValueError(f'Archive path collision under file {ancestor}: {member_path}')
        dest_resolved.mkdir(parents=True, exist_ok=True)
        root_dir = dest_resolved / expected_root
        if root_dir.is_symlink() or (root_dir.exists() and not root_dir.is_dir()):
            raise ValueError(f'Unsafe existing archive extraction root: {root_dir}')
        root_dir.mkdir(parents=True, exist_ok=True)
        inventory: Dict[str, str] = {}
        for member, parts, is_dir in parsed:
            target = dest_resolved.joinpath(*parts)
            if not target.resolve(strict=False).is_relative_to(dest_resolved):
                raise ValueError(f'Unsafe archive member path: {member.filename}')
            if is_dir:
                if target.is_symlink():
                    raise ValueError(f'Unsafe symlink directory target: {target}')
                target.mkdir(parents=True, exist_ok=True)
                continue
            target_name = '/'.join(parts)
            if target.exists() or target.is_symlink():
                raise ValueError(f'Archive member collides with existing path: {target_name}')
            target.parent.mkdir(parents=True, exist_ok=True)
            data = zf.read(member)
            with target.open('wb') as fh:
                fh.write(data)
            relative = '/'.join(parts[1:])
            inventory[relative] = hashlib.sha256(data).hexdigest()
        return inventory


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
    text = json.dumps(lock, indent=2, ensure_ascii=False) + '\n'
    _write_bytes_atomic(lockfile_path, text.encode('utf-8'))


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


def _write_bytes_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f'.{path.name}.',
        suffix='.tmp',
        dir=str(path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, 'wb') as fh:
            fh.write(data)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tmp_path, path)
    except BaseException:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        raise

def _restore_lockfile_bytes(lockfile_path: Path, data: Optional[bytes]) -> None:
    if data is None:
        try:
            lockfile_path.unlink()
        except FileNotFoundError:
            pass
        return
    _write_bytes_atomic(lockfile_path, data)

def _scan_skill_tree(skill_dir: Path) -> Dict[str, str]:
    if skill_dir.is_symlink():
        raise ValueError(f'Installed skill path is a symlink: {skill_dir}')
    if not skill_dir.is_dir():
        raise FileNotFoundError(f'Installed skill directory missing: {skill_dir}')
    inventory: Dict[str, str] = {}
    stack: List[Tuple[Path, str]] = [(skill_dir, '')]
    while stack:
        directory, prefix = stack.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                relative = prefix + entry.name
                st = entry.stat(follow_symlinks=False)
                if stat.S_ISLNK(st.st_mode):
                    raise ValueError(f'Installed skill contains symlink: {relative}')
                if stat.S_ISDIR(st.st_mode):
                    stack.append((Path(entry.path), relative + '/'))
                elif stat.S_ISREG(st.st_mode):
                    inventory[relative] = sha256_file(Path(entry.path))
                else:
                    raise ValueError(f'Installed skill contains unsupported file type: {relative}')
    return inventory

def _validated_file_inventory(raw: Any, label: str) -> Dict[str, str]:
    if not isinstance(raw, dict) or not raw:
        raise ValueError(f'{label} must be a non-empty object')
    result: Dict[str, str] = {}
    for relative, digest in raw.items():
        if not isinstance(relative, str) or not isinstance(digest, str):
            raise ValueError(f'{label} entries must map strings to strings')
        if not relative or relative.startswith('/') or '\\' in relative or '\x00' in relative:
            raise ValueError(f'Unsafe path in {label}: {relative!r}')
        parts = relative.split('/')
        if any(not _safe_path_part(part) for part in parts):
            raise ValueError(f'Unsafe path in {label}: {relative!r}')
        digest_value = digest.strip().lower()
        if len(digest_value) != 64:
            raise ValueError(f'Invalid SHA-256 in {label} for {relative}')
        try:
            int(digest_value, 16)
        except ValueError as exc:
            raise ValueError(f'Invalid SHA-256 in {label} for {relative}') from exc
        result[relative] = digest_value
    if 'SKILL.md' not in result:
        raise ValueError(f'{label} missing SKILL.md')
    return result

def _compare_file_inventories(expected: Dict[str, str], actual: Dict[str, str]) -> Optional[str]:
    expected_keys = set(expected)
    actual_keys = set(actual)
    missing = sorted(expected_keys - actual_keys)
    extra = sorted(actual_keys - expected_keys)
    modified = sorted(key for key in expected_keys & actual_keys if expected[key] != actual[key])
    if not missing and not extra and not modified:
        return None
    details: List[str] = []
    if missing:
        details.append('missing: ' + ', '.join(missing))
    if extra:
        details.append('extra: ' + ', '.join(extra))
    if modified:
        details.append('modified: ' + ', '.join(modified))
    return '; '.join(details)


def _install_one(
    skill: Dict[str, Any],
    source_info: IndexSource,
    dest: Path,
    cache_dir: Optional[Path],
    existing_entry: Optional[Dict[str, Any]] = None,
    upgrade: bool = False,
) -> Tuple[Dict[str, Any], Path, Path]:
    sid = skill_id_for(skill)
    name = str(skill.get('name', '')).strip()
    if not _safe_path_part(name):
        raise ValueError(f'Unsafe or missing skill name for {sid}: {name!r}')
    dest.mkdir(parents=True, exist_ok=True)
    skill_dir = dest / name
    if skill_dir.is_symlink() or (skill_dir.exists() and not skill_dir.is_dir()):
        raise ValueError(f'Destination path collision: {skill_dir}')
    expected_archive_sha = str(skill.get('archive_sha256') or skill.get('sha256') or '').strip()
    if not expected_archive_sha:
        raise ValueError(f'Skill entry missing archive_sha256/sha256: {sid}')
    expected_skill_md_sha = str(skill.get('skill_md_sha256') or '').strip()
    old_archive_sha = str((existing_entry or {}).get('archive_sha256') or '').strip()
    old_skill_md_sha = str(
        (existing_entry or {}).get('skill_md_sha256')
        or (existing_entry or {}).get('skill_sha256')
        or ''
    ).strip()
    if existing_entry is not None:
        old_version = existing_entry.get("version")
        if old_version is not None and skill.get("version") != old_version and not upgrade:
            raise ValueError(f"Version pin for {sid} would change; use --upgrade to allow pin changes")
        if old_archive_sha and old_archive_sha != expected_archive_sha and not upgrade:
            raise ValueError(
                f'Archive pin for {sid} would change from {old_archive_sha} '
                f'to {expected_archive_sha}; use --upgrade to allow pin changes'
            )
        if old_skill_md_sha and expected_skill_md_sha and old_skill_md_sha != expected_skill_md_sha and not upgrade:
            raise ValueError(
                f'SKILL.md pin for {sid} would change from {old_skill_md_sha} '
                f'to {expected_skill_md_sha}; use --upgrade to allow pin changes'
            )
    archive_path, tmp_dir = resolve_archive(skill, source_info, cache_dir=cache_dir)
    work_root: Optional[Path] = None
    try:
        actual_archive_sha = sha256_file(archive_path)
        if actual_archive_sha != expected_archive_sha:
            raise ValueError(
                f'Archive SHA-256 mismatch for {sid}: '
                f'expected {expected_archive_sha}, got {actual_archive_sha}'
            )
        work_root = Path(tempfile.mkdtemp(prefix=f'.{name}.work-', dir=str(dest)))
        stage_parent = work_root / 'stage'
        inventory = safe_extract(archive_path, stage_parent, name)
        staged_skill_dir = stage_parent / name
        skill_md = staged_skill_dir / 'SKILL.md'
        if not skill_md.is_file() or skill_md.is_symlink():
            raise FileNotFoundError(f'Extracted archive for {sid} missing SKILL.md at {skill_md}')
        actual_skill_md_sha = inventory.get('SKILL.md', '')
        if not actual_skill_md_sha:
            raise FileNotFoundError(f'Extracted archive for {sid} missing SKILL.md inventory')
        if expected_skill_md_sha and actual_skill_md_sha != expected_skill_md_sha:
            raise ValueError(
                f'SKILL.md SHA-256 mismatch for {sid}: '
                f'expected {expected_skill_md_sha}, got {actual_skill_md_sha}'
            )
        if old_skill_md_sha and actual_skill_md_sha != old_skill_md_sha and not upgrade:
            raise ValueError(
                f'Installed SKILL.md pin for {sid} would change from {old_skill_md_sha} '
                f'to {actual_skill_md_sha}; use --upgrade to allow pin changes'
            )
        entry: Dict[str, Any] = {
            'id': sid,
            'name': name,
            'version': skill.get('version'),
            'domain': skill.get('domain'),
            'path': str(skill_dir),
            'archive_sha256': expected_archive_sha,
            'skill_md_sha256': actual_skill_md_sha,
            'skill_sha256': actual_skill_md_sha,
            'files': dict(sorted(inventory.items())),
            'archive_url': skill.get('archive_url'),
            'source': source_info.raw,
            'installed_at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        }
        if source_info.kind == 'api_index':
            entry['api_index'] = source_info.raw
        else:
            entry['catalog'] = source_info.raw
        return entry, staged_skill_dir, work_root
    except BaseException:
        if work_root is not None:
            shutil.rmtree(work_root, ignore_errors=True)
        raise
    finally:
        if tmp_dir is not None:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def cmd_install(args: argparse.Namespace) -> int:
    source_info = _required_source_from_args(args)
    cache_dir = _cache_dir_from_args(args)
    skills = load_skills_from_source(source_info, cache_dir=cache_dir)
    selected: List[Dict[str, Any]] = [find_skill(skills, selector) for selector in args.skills]
    dest = Path(args.dest).expanduser().resolve()
    dest.mkdir(parents=True, exist_ok=True)
    lockfile_path = Path(args.lockfile).expanduser().absolute() if args.lockfile else None
    if lockfile_path is not None and lockfile_path.is_symlink():
        raise ValueError(f"Lockfile must not be a symlink: {lockfile_path}")
    with ExitStack() as locks:
        if lockfile_path is not None:
            locks.enter_context(_install_guard(lockfile_path.with_name(lockfile_path.name + ".installing")))
        locks.enter_context(_install_guard(dest / ".skillhall-installing"))
        return _install_selected(args, source_info, cache_dir, selected, dest, lockfile_path)


@contextmanager
def _install_guard(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise ValueError(f"Another install is active or interrupted ({path}); inspect it before removing the guard.") from exc
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(str(os.getpid()))
        yield
    finally:
        path.unlink(missing_ok=True)


def _install_selected(args, source_info, cache_dir, selected, dest, lockfile_path):
    lock: Optional[Dict[str, Any]] = None
    if lockfile_path is not None:
        lock = _load_lockfile(lockfile_path)
    upgrade = bool(getattr(args, 'upgrade', False))
    planned_names: set[str] = set()
    for skill in selected:
        sid = skill_id_for(skill)
        name = str(skill.get('name', '')).strip()
        if not _safe_path_part(name):
            raise ValueError(f'Unsafe or missing skill name for {sid}: {name!r}')
        if name.casefold() in planned_names:
            raise ValueError(f'Multiple selected skills target the same destination: {dest / name}')
        planned_names.add(name.casefold())
        planned_dir = dest / name
        if planned_dir.is_symlink() or (planned_dir.exists() and not planned_dir.is_dir()):
            raise ValueError(f'Destination path collision: {planned_dir}')
        existing = lock["skills"].get(sid) if lock is not None else None
        if existing is not None and not isinstance(existing, dict):
            raise ValueError(f"Invalid lockfile entry for {sid}")
        if planned_dir.exists():
            if existing is None or not existing.get("path") or Path(existing["path"]).resolve() != planned_dir.resolve():
                raise ValueError(f"Refusing to overwrite an unmanaged skill directory: {planned_dir}")
        if lock is not None:
            for other_id, other in lock["skills"].items():
                if other_id != sid and isinstance(other, dict) and other.get("path") and Path(other["path"]).resolve() == planned_dir.resolve():
                    raise ValueError(f"Destination is owned by {other_id}: {planned_dir}")
        if lockfile_path is not None:
            lock_resolved = lockfile_path.resolve(strict=False)
            dir_resolved = planned_dir.resolve(strict=False)
            if lock_resolved == dir_resolved or lock_resolved.is_relative_to(dir_resolved):
                raise ValueError(f'Lockfile path collides with skill destination: {lockfile_path}')
    for skill in selected:
        sid = skill_id_for(skill)
        existing_entry = lock['skills'].get(sid) if lock is not None else None
        entry, staged_dir, work_root = _install_one(
            skill,
            source_info,
            dest,
            cache_dir,
            existing_entry=existing_entry,
            upgrade=upgrade,
        )
        skill_dir = Path(entry['path'])
        backup_dir = work_root / 'backup'
        old_lock_bytes: Optional[bytes] = None
        lock_snapshot_taken = False
        moved_old = False
        new_installed = False
        try:
            if skill_dir.is_symlink() or (skill_dir.exists() and not skill_dir.is_dir()):
                raise ValueError(f'Destination path collision: {skill_dir}')
            if lock is not None and lockfile_path is not None:
                old_lock_bytes = lockfile_path.read_bytes() if lockfile_path.is_file() else None
                lock_snapshot_taken = True
                lock['skills'][sid] = entry
            if skill_dir.exists():
                os.replace(skill_dir, backup_dir)
                moved_old = True
            if skill_dir.exists() or skill_dir.is_symlink():
                raise ValueError(f'Destination path collision during install: {skill_dir}')
            os.replace(staged_dir, skill_dir)
            new_installed = True
            if lock is not None and lockfile_path is not None:
                _save_lockfile(lockfile_path, lock)
        except BaseException as exc:
            rollback_errors: List[str] = []
            if new_installed:
                try:
                    if skill_dir.is_symlink():
                        raise OSError(f'Unexpected symlink after install: {skill_dir}')
                    if skill_dir.exists():
                        os.replace(skill_dir, staged_dir)
                except Exception as rollback_exc:
                    rollback_errors.append(f'remove new install: {rollback_exc}')
            if moved_old:
                try:
                    os.replace(backup_dir, skill_dir)
                except Exception as rollback_exc:
                    rollback_errors.append(f'restore backup: {rollback_exc}')
            if lock_snapshot_taken and lockfile_path is not None:
                try:
                    current_lock = lockfile_path.read_bytes() if lockfile_path.is_file() else None
                    if current_lock != old_lock_bytes:
                        _restore_lockfile_bytes(lockfile_path, old_lock_bytes)
                except Exception as rollback_exc:
                    rollback_errors.append(f'restore lockfile: {rollback_exc}')
            if rollback_errors:
                raise OSError(
                    f'Install failed for {sid} and rollback was incomplete. Recovery files: {work_root}. '
                    + '; '.join(rollback_errors)
                ) from exc
            shutil.rmtree(work_root, ignore_errors=True)
            raise
        else:
            shutil.rmtree(work_root, ignore_errors=True)
        installed_version = entry.get('version')
        installed_path = entry['path']
        print(f'Installed {sid} v{installed_version} to {installed_path}')
    if lockfile_path is not None:
        print(f'Lockfile updated: {lockfile_path}')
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
        raise FileNotFoundError(f'Lockfile not found: {lockfile_path}')
    lock = json.loads(lockfile_path.read_text(encoding='utf-8'))
    if not isinstance(lock, dict):
        raise ValueError('Lockfile must be a JSON object.')
    entries = lock.get('skills', lock)
    if not isinstance(entries, dict):
        raise ValueError('Lockfile must contain a skills object.')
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
            print(f'{key}: FAIL (invalid lockfile entry)')
            ok = False
            continue
        if not isinstance(entry.get('path'), str) or not entry['path'].strip():
            print(f'{key}: FAIL (missing installed path)')
            ok = False
            continue
        path = Path(entry['path']).expanduser()
        expected_skill_md_sha = str(
            entry.get('skill_md_sha256') or entry.get('skill_sha256') or ''
        ).strip()
        expected_archive_sha = str(entry.get('archive_sha256') or '').strip()
        inventory_raw = entry.get('files')
        status = 'PASS'
        try:
            actual_inventory = _scan_skill_tree(path)
        except FileNotFoundError as exc:
            status = f'FAIL (missing directory: {exc})'
            ok = False
        except (ValueError, OSError) as exc:
            status = f'FAIL (installed tree check failed: {exc})'
            ok = False
        else:
            if not expected_skill_md_sha:
                status = 'FAIL (missing skill_md_sha256 in lockfile)'
                ok = False
            else:
                actual_skill_md_sha = actual_inventory.get('SKILL.md')
                if actual_skill_md_sha is None:
                    status = 'FAIL (missing SKILL.md)'
                    ok = False
                elif actual_skill_md_sha != expected_skill_md_sha:
                    status = (
                        f'FAIL (SKILL.md SHA-256 mismatch: '
                        f'expected {expected_skill_md_sha}, got {actual_skill_md_sha})'
                    )
                    ok = False
            if status == 'PASS' and inventory_raw is not None:
                try:
                    expected_inventory = _validated_file_inventory(inventory_raw, 'lockfile files inventory')
                except ValueError as exc:
                    status = f'FAIL (invalid file inventory: {exc})'
                    ok = False
                else:
                    difference = _compare_file_inventories(expected_inventory, actual_inventory)
                    if difference is not None:
                        status = f'FAIL (installed files differ from lockfile inventory: {difference})'
                        ok = False
            if status == 'PASS' and (inventory_raw is None or explicit_provided):
                if not expected_archive_sha:
                    status = 'FAIL (insufficient evidence: lockfile lacks file inventory and archive_sha256)'
                    ok = False
                else:
                    source_info = explicit_source if explicit_provided else _recorded_source_for_entry(entry)
                    if source_info is None:
                        status = 'FAIL (insufficient evidence: lockfile lacks file inventory and archive source)'
                        ok = False
                    else:
                        try:
                            skills = get_index_skills(source_info)
                            skill = _find_skill_for_lock_entry(skills, key, entry)
                            index_skill_md_sha = str(skill.get('skill_md_sha256') or '').strip()
                            if index_skill_md_sha and index_skill_md_sha != expected_skill_md_sha:
                                raise ValueError(
                                    f'index skill_md_sha256 mismatch: '
                                    f'index {index_skill_md_sha}, lockfile {expected_skill_md_sha}'
                                )
                            index_archive_sha = str(
                                skill.get('archive_sha256') or skill.get('sha256') or ''
                            ).strip()
                            if index_archive_sha and index_archive_sha != expected_archive_sha:
                                raise ValueError(
                                    f'index archive_sha256 mismatch: '
                                    f'index {index_archive_sha}, lockfile {expected_archive_sha}'
                                )
                            skill_name = str(skill.get('name') or entry.get('name') or '').strip()
                            if not _safe_path_part(skill_name):
                                raise ValueError(f'Unsafe or missing skill name for legacy verification: {skill_name!r}')
                            archive_path, tmp_dir = resolve_archive(skill, source_info, cache_dir=cache_dir)
                            try:
                                actual_archive_sha = sha256_file(archive_path)
                                if actual_archive_sha != expected_archive_sha:
                                    raise ValueError(
                                        f'archive SHA-256 mismatch: '
                                        f'expected {expected_archive_sha}, got {actual_archive_sha}'
                                    )
                                stage_dir = Path(tempfile.mkdtemp(prefix='skill-verify-'))
                                try:
                                    archive_inventory = safe_extract(archive_path, stage_dir, skill_name)
                                finally:
                                    shutil.rmtree(stage_dir, ignore_errors=True)
                            finally:
                                if tmp_dir is not None:
                                    shutil.rmtree(tmp_dir, ignore_errors=True)
                            archive_skill_md_sha = archive_inventory.get('SKILL.md')
                            if archive_skill_md_sha != expected_skill_md_sha:
                                raise ValueError(
                                    f'archive SKILL.md SHA-256 mismatch: '
                                    f'expected {expected_skill_md_sha}, got {archive_skill_md_sha}'
                                )
                            difference = _compare_file_inventories(archive_inventory, actual_inventory)
                            if difference is not None:
                                raise ValueError(f'installed files differ from pinned archive: {difference}')
                        except FileNotFoundError as exc:
                            status = f'FAIL (insufficient evidence: archive source unavailable: {exc})'
                            ok = False
                        except urllib.error.URLError as exc:
                            status = f'FAIL (insufficient evidence: archive source unreachable: {exc})'
                            ok = False
                        except (
                            KeyError,
                            ValueError,
                            json.JSONDecodeError,
                            OSError,
                            zipfile.BadZipFile,
                        ) as exc:
                            status = f'FAIL (legacy archive verification error: {exc})'
                            ok = False
        print(f'{key}: {status} ({path})')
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
    p_install.add_argument(
        "--upgrade",
        action="store_true",
        help="Allow changing existing lockfile pins when reinstalling",
    )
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
