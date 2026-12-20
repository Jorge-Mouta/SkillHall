#!/usr/bin/env python3
"""Static programmatic SEO auditor for generated directories.

Python 3.10+ stdlib only. Zero network calls, zero subprocesses, zero env access.

Checks every .html file under --site-dir:
  - unique non-empty <title>
  - unique non-empty <meta name="description">
  - valid <link rel="canonical">
  - valid JSON-LD <script type="application/ld+json"> (rejects FAQPage and HowTo)
  - every relative internal href/src resolves to a real file inside --site-dir

Checks sitemap.xml under --site-dir:
  - parses via xml.etree.ElementTree
  - every listed <loc> URL path matches a generated file via relative suffix match

Exit codes:
  0 = PASS (or clean --dry-run)
  1 = FAIL (one or more blockers found)
  2 = Usage or I/O error
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

DEPRECATED_SCHEMA_TYPES = {"FAQPage", "HowTo"}
EXTERNAL_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
URL_PATH_RE = re.compile(r"^https?://[^/]+(/.*)?$", re.IGNORECASE)


class PageSEOParser(HTMLParser):
    """Extract SEO metadata, JSON-LD blocks, and internal href/src references."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.title_parts: List[str] = []
        self.descriptions: List[str] = []
        self.canonicals: List[str] = []
        self.in_jsonld = False
        self.jsonld_parts: List[str] = []
        self.jsonld_blocks: List[str] = []
        self.refs: List[Tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()
        if t == "title":
            self.in_title = True
        elif t == "meta":
            if attr_map.get("name", "").strip().lower() == "description":
                self.descriptions.append(attr_map.get("content", "").strip())
        elif t == "link":
            rel_tokens = attr_map.get("rel", "").lower().split()
            if "canonical" in rel_tokens:
                self.canonicals.append(attr_map.get("href", "").strip())
            href = attr_map.get("href", "").strip()
            if href and "canonical" not in rel_tokens:
                self.refs.append(("href", href))
        elif t == "script":
            stype = attr_map.get("type", "").strip().lower()
            if stype == "application/ld+json":
                self.in_jsonld = True
                self.jsonld_parts = []
            src = attr_map.get("src", "").strip()
            if src:
                self.refs.append(("src", src))
        else:
            for key in ("href", "src"):
                if key in attr_map and attr_map[key].strip():
                    self.refs.append((key, attr_map[key].strip()))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self.in_title = False
        elif t == "script" and self.in_jsonld:
            self.in_jsonld = False
            self.jsonld_blocks.append("".join(self.jsonld_parts).strip())
            self.jsonld_parts = []

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_jsonld:
            self.jsonld_parts.append(data)

    @property
    def title(self) -> str:
        return " ".join("".join(self.title_parts).split())


def collect_schema_types(node: Any) -> List[str]:
    """Recursively gather all @type strings from parsed JSON-LD."""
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
            found.extend(collect_schema_types(v))
    elif isinstance(node, list):
        for item in node:
            found.extend(collect_schema_types(item))
    return found


def is_valid_canonical(href: str) -> bool:
    if not href or any(ch.isspace() for ch in href):
        return False
    low = href.lower()
    if low.startswith(("javascript:", "data:", "mailto:", "tel:")):
        return False
    return low.startswith("https://") or low.startswith("http://") or href.startswith("/")


def strip_query_and_fragment(ref: str) -> str:
    return ref.split("#", 1)[0].split("?", 1)[0]


def is_internal_relative_ref(ref: str) -> bool:
    if not ref or ref.startswith("#") or ref.startswith("//"):
        return False
    if EXTERNAL_SCHEME_RE.match(ref):
        return False
    return True


def resolve_internal_ref(ref: str, page_path: Path, site_root: Path) -> Optional[Path]:
    clean = strip_query_and_fragment(ref)
    if not clean:
        return page_path
    if clean.startswith("/"):
        candidate = (site_root / clean.lstrip("/")).resolve()
    else:
        candidate = (page_path.parent / clean).resolve()
    try:
        candidate.relative_to(site_root)
    except ValueError:
        return None
    if candidate.is_file():
        return candidate
    if candidate.is_dir() and (candidate / "index.html").is_file():
        return candidate / "index.html"
    return None


def extract_url_path(loc_text: str) -> str:
    text = strip_query_and_fragment(loc_text.strip())
    m = URL_PATH_RE.match(text)
    if m:
        return m.group(1) or "/"
    return text if text.startswith("/") else f"/{text}"


def build_rel_posix_set(site_root: Path) -> Set[str]:
    rels: Set[str] = set()
    for p in site_root.rglob("*"):
        if p.is_file():
            rels.add(p.relative_to(site_root).as_posix())
    return rels


def sitemap_path_matches(url_path: str, rel_files: Set[str]) -> bool:
    cleaned = url_path.strip("/")
    candidates: List[str] = []
    if not cleaned:
        candidates.append("index.html")
    else:
        candidates.append(cleaned)
        if not cleaned.endswith(".html"):
            candidates.append(f"{cleaned}/index.html")
    for cand in candidates:
        if cand in rel_files:
            return True
        suffix = f"/{cand}"
        for rel in rel_files:
            if rel.endswith(suffix):
                return True
        # Handle hosting subpath prefixes (e.g. /repo/skills/a/index.html -> skills/a/index.html)
        parts = cand.split("/")
        for idx in range(1, len(parts)):
            sub_cand = "/".join(parts[idx:])
            if sub_cand in rel_files:
                return True
    return False


def audit_site(site_root: Path) -> Dict[str, Any]:
    html_files = sorted(site_root.rglob("*.html"))
    rel_files = build_rel_posix_set(site_root)
    blockers: List[Dict[str, str]] = []
    seen_titles: Dict[str, str] = {}
    seen_descs: Dict[str, str] = {}

    if not html_files:
        blockers.append({
            "check": "html_inventory",
            "file": str(site_root),
            "message": "No .html files found under site directory.",
        })

    for page in html_files:
        rel = page.relative_to(site_root).as_posix()
        try:
            content = page.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            blockers.append({"check": "encoding", "file": rel, "message": f"Cannot read UTF-8 HTML: {exc}"})
            continue

        parser = PageSEOParser()
        parser.feed(content)
        parser.close()

        # Title check
        title = parser.title
        if not title:
            blockers.append({"check": "title", "file": rel, "message": "Missing or empty <title>."})
        elif title in seen_titles:
            blockers.append({
                "check": "title_unique",
                "file": rel,
                "message": f"Duplicate <title> also used by {seen_titles[title]}: {title!r}",
            })
        else:
            seen_titles[title] = rel

        # Meta description check
        non_empty_descs = [d for d in parser.descriptions if d]
        if not non_empty_descs:
            blockers.append({
                "check": "meta_description",
                "file": rel,
                "message": "Missing or empty <meta name=\"description\">.",
            })
        else:
            desc = non_empty_descs[0]
            if desc in seen_descs:
                blockers.append({
                    "check": "meta_description_unique",
                    "file": rel,
                    "message": f"Duplicate meta description also used by {seen_descs[desc]}.",
                })
            else:
                seen_descs[desc] = rel

        # Canonical link check
        if not parser.canonicals or not is_valid_canonical(parser.canonicals[0]):
            blockers.append({
                "check": "canonical",
                "file": rel,
                "message": "Missing or invalid <link rel=\"canonical\"> href.",
            })

        # JSON-LD check
        for idx, block in enumerate(parser.jsonld_blocks, start=1):
            try:
                parsed_ld = json.loads(block)
            except json.JSONDecodeError as exc:
                blockers.append({
                    "check": "jsonld_syntax",
                    "file": rel,
                    "message": f"Invalid JSON-LD block #{idx}: {exc.msg} (line {exc.lineno}).",
                })
                continue
            for stype in collect_schema_types(parsed_ld):
                if stype in DEPRECATED_SCHEMA_TYPES:
                    blockers.append({
                        "check": "jsonld_deprecated",
                        "file": rel,
                        "message": f"Deprecated schema @type {stype!r} forbidden in JSON-LD block #{idx}.",
                    })

        # Internal href/src resolution check
        for attr, ref in parser.refs:
            if not is_internal_relative_ref(ref):
                continue
            if resolve_internal_ref(ref, page, site_root) is None:
                blockers.append({
                    "check": "internal_ref",
                    "file": rel,
                    "message": f"Unresolved relative internal {attr}={ref!r}.",
                })

    # Sitemap check
    sitemap_path = site_root / "sitemap.xml"
    sitemap_locs = 0
    if not sitemap_path.is_file():
        blockers.append({
            "check": "sitemap_missing",
            "file": "sitemap.xml",
            "message": "Missing sitemap.xml in site directory.",
        })
    else:
        try:
            tree = ET.parse(sitemap_path)
            root = tree.getroot()
            for elem in root.iter():
                tag_name = elem.tag.rsplit("}", 1)[-1]
                if tag_name == "loc" and elem.text and elem.text.strip():
                    sitemap_locs += 1
                    url_path = extract_url_path(elem.text)
                    if not sitemap_path_matches(url_path, rel_files):
                        blockers.append({
                            "check": "sitemap_url",
                            "file": "sitemap.xml",
                            "message": f"Sitemap URL path {url_path!r} does not match any generated file.",
                        })
        except ET.ParseError as exc:
            blockers.append({
                "check": "sitemap_xml",
                "file": "sitemap.xml",
                "message": f"Malformed sitemap.xml: {exc}",
            })

    return {
        "site_dir": str(site_root),
        "html_count": len(html_files),
        "sitemap_urls": sitemap_locs,
        "status": "PASS" if not blockers else "FAIL",
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit a static programmatic SEO directory for titles, descriptions, canonicals, JSON-LD, internal links, and sitemap.xml."
    )
    parser.add_argument("--site-dir", required=True, help="Root directory of generated static site")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    parser.add_argument("--dry-run", action="store_true", help="List files that would be audited and exit 0")
    args = parser.parse_args(argv)

    site_root = Path(args.site_dir).resolve()
    if not site_root.is_dir():
        msg = f"Site directory not found: {site_root}"
        if args.format == "json":
            print(json.dumps({"error": msg}, indent=2))
        else:
            print(f"ERROR: {msg}", file=sys.stderr)
        return 2

    if args.dry_run:
        html_files = sorted(p.relative_to(site_root).as_posix() for p in site_root.rglob("*.html"))
        has_sitemap = (site_root / "sitemap.xml").is_file()
        payload = {
            "site_dir": str(site_root),
            "dry_run": True,
            "status": "DRY_RUN",
            "html_count": len(html_files),
            "html_files": html_files,
            "has_sitemap": has_sitemap,
        }
        if args.format == "json":
            print(json.dumps(payload, indent=2))
        else:
            print(f"DRY_RUN: {len(html_files)} HTML file(s), sitemap.xml={'present' if has_sitemap else 'missing'}")
            for f in html_files:
                print(f"  - {f}")
        return 0

    result = audit_site(site_root)
    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        print(
            f"STATUS: {result['status']} (html={result['html_count']}, "
            f"sitemap_urls={result['sitemap_urls']}, blockers={result['blocker_count']})"
        )
        for b in result["blockers"]:
            print(f"  [BLOCKER] [{b['check']}] {b['file']}: {b['message']}")

    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
