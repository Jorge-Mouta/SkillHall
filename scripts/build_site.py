#!/usr/bin/env python3
"""Assemble a deploy-ready static site and pre-baked v1 Agent API for GitHub Pages.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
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
DEFAULT_SITE_URL = "https://jorge-mouta.github.io/SkillHall/"
DEFAULT_REPO_OWNER = "Jorge-Mouta"
DEFAULT_REPO_NAME = "SkillHall"
REPO_URL = f"https://github.com/{DEFAULT_REPO_OWNER}/{DEFAULT_REPO_NAME}"
DEFAULT_ISSUE_TEMPLATE = "skill-proposal.yml"
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
SITE_URL_PLACEHOLDER = "{{SITE_URL}}"
JSONLD_PLACEHOLDER = "<!-- SKILLHALL_JSONLD -->"
NOSCRIPT_PLACEHOLDER = "<!-- SKILLHALL_NOSCRIPT -->"
SITE_NAME = "SkillHall"
SITE_SUBTITLE = "Contract-tested agent skills \u2014 linted, benchmarked, and vendor-free."
SECURITY_NOTE = (
    "Verify skill_md_sha256 or archive_sha256 before loading; "
    "never silently execute mutable remote instructions."
)
FORBIDDEN_ROOT_PREFIXES = ("/api/", "/catalog.json", "/dist/", "/archives/")
EXCLUDED_SITE_FILES = frozenset({"DESIGN.md", "fonts/README.md"})
NEGATIVE_BOUNDARY_RE = re.compile(r"(?i)\b(?:do not use|not for)\b")
JSONLD_SCRIPT_RE = re.compile(
    r'<script\b[^>]*\btype=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
SITEMAP_DIRECTIVE_RE = re.compile(r"(?im)^Sitemap:\s*(\S+)\s*$")
SECONDARY_HTML_PAGES: Tuple[Tuple[str, str, str], ...] = (
    ("verification.html", "0.8", "monthly"),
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
    if receipt_path.is_file():
        try:
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            receipt = None

        if isinstance(receipt, dict):
            decision = receipt.get("decision")
            receipt_sha = receipt.get("skill_md_sha256")
            matrix = receipt.get("matrix")
            harnesses = receipt.get("harnesses")
            is_mock = bool(receipt.get("mock"))
            has_mock_entry = _contains_mock_marker(matrix) or _contains_mock_marker(harnesses)

            if (
                decision == "APPROVE"
                and isinstance(receipt_sha, str)
                and receipt_sha.lower() == skill_md_sha256
                and not is_mock
                and isinstance(matrix, list)
                and len(matrix) > 0
                and not has_mock_entry
            ):
                tier = "VERIFIED_2X2"
                gate7_matrix = matrix
                raw_delta = receipt.get("delta_discriminating")
                if is_real_number(raw_delta):
                    delta_discriminating = raw_delta
                raw_pass_k = receipt.get("pass_k")
                if is_real_number(raw_pass_k):
                    pass_k = raw_pass_k
                raw_k = receipt.get("k")
                if isinstance(raw_k, int) and not isinstance(raw_k, bool):
                    k_val = raw_k

    verification = {
        "tier": tier,
        "lint_status": lint_status,
        "delta_discriminating": delta_discriminating,
        "pass_k": pass_k,
        "k": k_val,
    }
    return verification, gate7_matrix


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


def list_skill_files(skill_dir: Path) -> List[str]:
    files: List[str] = []
    for item in sorted(skill_dir.rglob("*")):
        if item.is_dir() or "__pycache__" in item.parts or item.suffix == ".pyc":
            continue
        files.append(item.relative_to(skill_dir).as_posix())
    return files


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
        # Never expose MOCK-VERIFIED or DRAFT on published lint-passing catalog entries.
        if status in ("VERIFIED", "MOCK-VERIFIED"):
            if lint_status is None:
                return "VERIFIED" if status == "VERIFIED" else "UNVERIFIED"
            return "VERIFIED" if lint_status == "PASS" else "UNVERIFIED"
        if status == "DRAFT":
            return "VERIFIED" if lint_status == "PASS" else "UNVERIFIED"
        return raw_status
    return "UNVERIFIED"


def _skill_legacy_metadata(
    skill_dir: Path,
    fm: Dict[str, Any],
    line_count: int,
    lint_status: Optional[str] = None,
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

    return {
        "status": _status_from_frontmatter(fm, lint_status=lint_status),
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
            enriched_packs.append(
                {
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
            )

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
        "overlap_map": overlap_map,
        "backlog": list(backlog) if isinstance(backlog, list) else [],
    }


def build_llms_txt(
    skills: List[Dict[str, Any]],
    curated_packs: Optional[List[Dict[str, Any]]] = None,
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
        "- Bulk archive: archives/all-skills.zip",
        "",
    ]
    active_packs = [
        pack
        for pack in (curated_packs or [])
        if str(pack.get("status", "active")).strip().lower() != "draft"
    ]
    if active_packs:
        lines.extend(["## Curated Packs", ""])
        for pack in active_packs:
            desc_single_line = " ".join(str(pack.get("description", "")).split())
            skills_csv = ", ".join(str(s) for s in pack.get("skills", []))
            lines.append(
                f"- {pack['id']} ({pack['title']}, {pack['skill_count']} skills, "
                f"~{pack['total_token_estimate']} tok) "
                f"\u2014 {desc_single_line} "
                f"| skills: {skills_csv} "
                f"| curated: api/v1/curated.json"
            )
        lines.append("")

    lines.extend(["## Skills", ""])
    for skill in skills:
        summary_single_line = " ".join(str(skill["summary"]).split())
        verification = skill["verification"]
        if verification.get("tier") == "VERIFIED_2X2":
            status_label = "VERIFIED_2X2"
        elif verification.get("lint_status") == "PASS":
            status_label = "VERIFIED"
        else:
            status_label = str(verification.get("tier") or "UNVERIFIED")
        lines.append(
            f"- {skill['domain']}/{skill['name']} "
            f"(v{skill['version']}, ~{skill['token_estimate']} tok, {status_label}) "
            f"\u2014 {summary_single_line} "
            f"| manifest: {skill['manifest_url']} "
            f"| raw: {skill['skill_url']} "
            f"| sha256: {skill['skill_md_sha256']}"
        )
    return "\n".join(lines) + "\n"


def build_robots_txt(site_url: str) -> str:
    return f"User-agent: *\nAllow: /\n\nSitemap: {site_url}sitemap.xml\n"


def build_sitemap_xml(
    site_url: str,
    generated_at: str,
    domains: List[str],
    skills: List[Dict[str, Any]],
    include_verification: bool = False,
    include_about: bool = False,
) -> str:
    lastmod = generated_at[:10]
    entries: List[Tuple[str, str, Optional[str]]] = [
        (site_url, "1.0", "weekly"),
    ]
    include_flags = {
        "verification.html": include_verification,
        "about.html": include_about,
    }
    for page_name, priority, changefreq in SECONDARY_HTML_PAGES:
        if include_flags.get(page_name):
            entries.append((f"{site_url}{page_name}", priority, changefreq))
    entries.extend(
        [
            (f"{site_url}llms.txt", "0.8", None),
            (f"{site_url}api/v1/index.json", "0.8", None),
            (f"{site_url}api/v1/curated.json", "0.7", None),
            (f"{site_url}api/v1/domains.json", "0.7", None),
        ]
    )
    for domain in sorted(domains):
        entries.append((f"{site_url}api/v1/domains/{domain}.json", "0.6", None))
    for skill in skills:
        entries.append(
            (f"{site_url}api/v1/skills/{skill['domain']}/{skill['name']}/SKILL.md", "0.7", None)
        )

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<urlset xmlns="{SITEMAP_NS}">',
    ]
    for loc, priority, changefreq in entries:
        lines.append("  <url>")
        lines.append(f"    <loc>{xml_escape(loc)}</loc>")
        lines.append(f"    <lastmod>{xml_escape(lastmod)}</lastmod>")
        if changefreq:
            lines.append(f"    <changefreq>{xml_escape(changefreq)}</changefreq>")
        lines.append(f"    <priority>{xml_escape(priority)}</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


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
                    "url": f"{site_url}?skill={skill_id}",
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
                "dateModified": generated_at,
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


def build_noscript_catalog(skills: List[Dict[str, Any]]) -> str:
    items: List[str] = []
    for skill in skills:
        domain = html.escape(str(skill["domain"]), quote=True)
        name = html.escape(str(skill["name"]), quote=True)
        version = html.escape(str(skill["version"]), quote=True)
        summary = html.escape(" ".join(str(skill["summary"]).split()), quote=True)
        tokens = html.escape(str(skill["token_estimate"]), quote=True)
        skill_url = html.escape(str(skill["skill_url"]), quote=True)
        items.append(
            f'      <li><a href="{skill_url}">{domain}/{name}</a> '
            f'<span>({domain}, v{version}, ~{tokens} tok)</span> &mdash; {summary}</li>'
        )
    list_html = "\n".join(items)
    subtitle_esc = html.escape(SITE_SUBTITLE, quote=True)
    return (
        "<noscript>\n"
        '  <section class="noscript-catalog">\n'
        "    <h2>SkillHall Canonical Skills</h2>\n"
        f"    <p>{subtitle_esc}</p>\n"
        "    <ul>\n"
        f"{list_html}\n"
        "    </ul>\n"
        "  </section>\n"
        "</noscript>"
    )


def enrich_index_html(
    index_path: Path,
    site_url: str,
    generated_at: str,
    skills: List[Dict[str, Any]],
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
            build_noscript_catalog(skills),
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
    compat_skills: List[Dict[str, Any]] = []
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

        # Per-skill manifest.
        manifest_payload: Dict[str, Any] = {
            "schema_version": API_SCHEMA_VERSION,
            "generated_at": generated_at,
            **api_entry,
            "files": list_skill_files(skill_dir),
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
            )
        )
        compat_skills.append(compat_entry)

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

    # 7. llms.txt
    write_text_utf8(out_dir / "llms.txt", build_llms_txt(api_skills, curated_payload["packs"]))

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

    # 9. SEO artifacts (robots.txt, sitemap.xml) & build-time HTML enrichment.
    present_secondary_pages = [
        page_name
        for page_name, _priority, _changefreq in SECONDARY_HTML_PAGES
        if (out_dir / page_name).is_file()
    ]
    write_text_utf8(out_dir / "robots.txt", build_robots_txt(site_url))
    write_text_utf8(
        out_dir / "sitemap.xml",
        build_sitemap_xml(
            site_url,
            generated_at,
            list(by_domain.keys()),
            api_skills,
            include_verification="verification.html" in present_secondary_pages,
            include_about="about.html" in present_secondary_pages,
        ),
    )
    enrich_index_html(out_dir / "index.html", site_url, generated_at, api_skills)
    css_ver = sha256_file(out_dir / "styles.css")[:10] if (out_dir / "styles.css").is_file() else ""
    js_ver = sha256_file(out_dir / "app.js")[:10] if (out_dir / "app.js").is_file() else ""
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
        if page_updated != page_text or page_has_bom:
            write_text_utf8(page_path, page_updated)

    return index_payload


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

        # Ensure zero root-absolute URLs in api/v1/ JSON files.
        if rel_posix.startswith("api/v1/"):
            for prefix in FORBIDDEN_ROOT_PREFIXES:
                if prefix in raw_text:
                    errors.append(f"{rel_posix}: contains forbidden root-absolute path prefix {prefix!r}")
            if isinstance(data, dict):
                if data.get("schema_version") != API_SCHEMA_VERSION:
                    errors.append(
                        f"{rel_posix}: expected schema_version {API_SCHEMA_VERSION!r}, got {data.get('schema_version')!r}"
                    )
                if not isinstance(data.get("generated_at"), str) or not data["generated_at"].endswith("Z"):
                    errors.append(f"{rel_posix}: missing or invalid UTC Z generated_at")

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
                skill_urls = pack.get("skill_urls", {})
                if not isinstance(skill_urls, dict):
                    errors.append(f"curated.packs[{pack_id}].skill_urls: expected object")
                else:
                    for sid, rel_url in skill_urls.items():
                        check_file(rel_url, f"curated.packs[{pack_id}].skill_urls[{sid}]")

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
        f"{backlog_count} backlog items, {len(parsed_json)} JSON files, {sitemap_url_count} sitemap URLs, "
        f"and {jsonld_count} JSON-LD blocks in {out_dir}."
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
