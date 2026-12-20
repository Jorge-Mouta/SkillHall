#!/usr/bin/env python3
"""Deterministic static auditor for progressive-disclosure / simple-first UX.

Python 3.10+ stdlib only. Offline and read-only.

Checks HTML and JS files under <target-dir> for:
  - CRITICAL: Broken aria-controls targets (id missing in the same HTML document)
              or missing/invalid aria-expanded on disclosure toggles.
  - MODERATE: Disclosure target panels not collapsed (missing hidden or
              aria-hidden="true") on initial HTML load.
  - MODERATE: Non-hidden toolbar/filter containers exceeding
              --max-visible-toolbar-controls without a disclosure toggle.
  - INFO:     Client JS checks for localStorage persistence, URLSearchParams
              deep-link syncing, aria-expanded updates, and active filter /
              reset hooks.

Exit codes:
  0 = --dry-run or zero CRITICAL findings
  1 = One or more CRITICAL findings
  2 = Invalid arguments or missing target directory
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

VOID_ELEMENTS: Set[str] = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}

TOOLBAR_TOKEN_RE = re.compile(
    r"(?:^|[\s_-])(toolbar|filters?|filterbar|controlbar|controls|actionsbar)(?:$|[\s_-])",
    re.IGNORECASE,
)

DISCLOSURE_TRIGGER_TAGS: Set[str] = {"button", "a", "summary", "div", "span"}
INTERACTIVE_CONTROL_TAGS: Set[str] = {"button", "select", "input"}


@dataclass
class Finding:
    severity: str
    check: str
    file: str
    line: int
    message: str


@dataclass
class ElementNode:
    tag: str
    attrs: Dict[str, str]
    line: int
    parent: Optional["ElementNode"] = None
    children: List["ElementNode"] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.children is None:
            self.children = []

    def is_hidden(self) -> bool:
        if "hidden" in self.attrs:
            return True
        if self.attrs.get("aria-hidden", "").strip().lower() == "true":
            return True
        return False

    def has_hidden_ancestor(self) -> bool:
        cur = self.parent
        while cur is not None:
            if cur.is_hidden():
                return True
            cur = cur.parent
        return False

    def is_toolbar_candidate(self) -> bool:
        if self.attrs.get("role", "").strip().lower() == "toolbar":
            return True
        ident = f"{self.attrs.get('id', '')} {self.attrs.get('class', '')}"
        return bool(TOOLBAR_TOKEN_RE.search(ident))


class DOMTreeBuilder(HTMLParser):
    """Minimal stdlib HTML parser building a parent-linked node tree with line numbers."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = ElementNode(tag="#document", attrs={}, line=1)
        self.stack: List[ElementNode] = [self.root]
        self.nodes: List[ElementNode] = []
        self.ids: Dict[str, ElementNode] = {}

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        line, _ = self.getpos()
        attr_map: Dict[str, str] = {}
        for k, v in attrs:
            if k:
                attr_map[k.lower()] = "" if v is None else v
        node = ElementNode(tag=tag.lower(), attrs=attr_map, line=line, parent=self.stack[-1])
        self.stack[-1].children.append(node)
        self.nodes.append(node)
        elem_id = attr_map.get("id", "").strip()
        if elem_id and elem_id not in self.ids:
            self.ids[elem_id] = node
        if node.tag not in VOID_ELEMENTS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        line, _ = self.getpos()
        attr_map: Dict[str, str] = {}
        for k, v in attrs:
            if k:
                attr_map[k.lower()] = "" if v is None else v
        node = ElementNode(tag=tag.lower(), attrs=attr_map, line=line, parent=self.stack[-1])
        self.stack[-1].children.append(node)
        self.nodes.append(node)
        elem_id = attr_map.get("id", "").strip()
        if elem_id and elem_id not in self.ids:
            self.ids[elem_id] = node

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        for idx in range(len(self.stack) - 1, 0, -1):
            if self.stack[idx].tag == low:
                del self.stack[idx:]
                break


def walk_descendants(node: ElementNode) -> List[ElementNode]:
    out: List[ElementNode] = []
    stack = list(reversed(node.children))
    while stack:
        cur = stack.pop()
        out.append(cur)
        if cur.children:
            stack.extend(reversed(cur.children))
    return out


def count_visible_controls(
    container: ElementNode,
    disclosure_panel_ids: Set[str],
) -> Tuple[int, bool]:
    """Count visible interactive controls inside container and report if it contains a disclosure toggle."""
    count = 0
    has_toggle = False
    stack = list(reversed(container.children))
    while stack:
        cur = stack.pop()
        if cur.is_hidden():
            continue
        cur_id = cur.attrs.get("id", "").strip()
        if cur_id and cur_id in disclosure_panel_ids:
            continue
        if "aria-expanded" in cur.attrs or (
            "aria-controls" in cur.attrs and cur.attrs.get("role", "").lower() != "tab"
        ):
            has_toggle = True
        if cur.tag in INTERACTIVE_CONTROL_TAGS:
            if cur.tag == "input" and cur.attrs.get("type", "").strip().lower() == "hidden":
                pass
            else:
                count += 1
        if cur.children:
            stack.extend(reversed(cur.children))
    return count, has_toggle


def audit_html_file(
    html_path: Path,
    rel_path: str,
    max_visible_controls: int,
) -> Tuple[List[Finding], Dict[str, int]]:
    findings: List[Finding] = []
    stats = {
        "disclosure_toggles": 0,
        "broken_aria_controls": 0,
        "missing_aria_expanded": 0,
        "uncollapsed_panels": 0,
        "dense_toolbars": 0,
    }

    try:
        content = html_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        findings.append(
            Finding("CRITICAL", "read-error", rel_path, 1, f"Unable to read HTML file: {exc}")
        )
        return findings, stats

    builder = DOMTreeBuilder()
    builder.feed(content)
    builder.close()

    disclosure_panel_ids: Set[str] = set()
    checked_panels: Set[str] = set()

    for node in builder.nodes:
        has_controls = "aria-controls" in node.attrs
        has_expanded = "aria-expanded" in node.attrs
        role = node.attrs.get("role", "").strip().lower()

        if has_controls:
            raw_targets = node.attrs.get("aria-controls", "").split()
            if not raw_targets:
                stats["broken_aria_controls"] += 1
                findings.append(
                    Finding(
                        "CRITICAL",
                        "disclosure-aria-controls",
                        rel_path,
                        node.line,
                        f"<{node.tag}> has empty aria-controls attribute.",
                    )
                )
            for target_id in raw_targets:
                target_node = builder.ids.get(target_id)
                if target_node is None:
                    if role == "tab":
                        findings.append(
                            Finding(
                                "INFO",
                                "dynamic-tab-target",
                                rel_path,
                                node.line,
                                (
                                    f"<{node.tag}> with role=\"tab\" references '#{target_id}', "
                                    "which is not present in static HTML (confirm it is injected dynamically)."
                                ),
                            )
                        )
                    else:
                        stats["broken_aria_controls"] += 1
                        findings.append(
                            Finding(
                                "CRITICAL",
                                "disclosure-aria-controls",
                                rel_path,
                                node.line,
                                f"<{node.tag}> aria-controls references missing id '{target_id}'.",
                            )
                        )
                    continue

                target_role = target_node.attrs.get("role", "").strip().lower()
                is_tab_pair = role == "tab" or target_role == "tabpanel"
                is_dialog_launcher = (
                    node.attrs.get("aria-haspopup", "").strip().lower() == "dialog"
                )

                if not is_tab_pair:
                    disclosure_panel_ids.add(target_id)
                    stats["disclosure_toggles"] += 1
                    if not has_expanded and not is_dialog_launcher and node.tag in DISCLOSURE_TRIGGER_TAGS:
                        stats["missing_aria_expanded"] += 1
                        findings.append(
                            Finding(
                                "CRITICAL",
                                "disclosure-aria-expanded",
                                rel_path,
                                node.line,
                                f"<{node.tag}> controlling '#{target_id}' is missing aria-expanded.",
                            )
                        )
                    if target_id not in checked_panels:
                        checked_panels.add(target_id)
                        if not target_node.is_hidden() and not target_node.has_hidden_ancestor():
                            stats["uncollapsed_panels"] += 1
                            findings.append(
                                Finding(
                                    "MODERATE",
                                    "default-collapsed-panel",
                                    rel_path,
                                    target_node.line,
                                    (
                                        f"Disclosure panel '#{target_id}' is visible on initial HTML load; "
                                        "add hidden or aria-hidden=\"true\" to keep the default view calm."
                                    ),
                                )
                            )

        if has_expanded:
            exp_val = node.attrs.get("aria-expanded", "").strip().lower()
            if exp_val not in ("true", "false"):
                stats["missing_aria_expanded"] += 1
                findings.append(
                    Finding(
                        "CRITICAL",
                        "disclosure-aria-expanded",
                        rel_path,
                        node.line,
                        f"<{node.tag}> has invalid aria-expanded='{node.attrs.get('aria-expanded', '')}' (expected 'true' or 'false').",
                    )
                )
            elif not has_controls:
                stats["disclosure_toggles"] += 1

    # Check non-hidden toolbar/filter containers for control density
    for node in builder.nodes:
        if node.is_hidden() or node.has_hidden_ancestor():
            continue
        node_id = node.attrs.get("id", "").strip()
        if node_id and node_id in disclosure_panel_ids:
            continue
        if not node.is_toolbar_candidate():
            continue
        # Skip nested toolbar candidates so counts are attributed to the outer bar
        ancestor = node.parent
        inside_toolbar = False
        while ancestor is not None:
            if ancestor.is_toolbar_candidate() and not ancestor.is_hidden():
                inside_toolbar = True
                break
            ancestor = ancestor.parent
        if inside_toolbar:
            continue

        ctrl_count, has_toggle = count_visible_controls(node, disclosure_panel_ids)
        if ctrl_count > max_visible_controls and not has_toggle:
            stats["dense_toolbars"] += 1
            label = f"#{node_id}" if node_id else f"<{node.tag}>"
            findings.append(
                Finding(
                    "MODERATE",
                    "toolbar-control-density",
                    rel_path,
                    node.line,
                    (
                        f"Visible toolbar {label} contains {ctrl_count} interactive controls "
                        f"(budget: {max_visible_controls}) with no aria-expanded disclosure toggle."
                    ),
                )
            )

    return findings, stats


def audit_js_files(js_files: List[Path], target_dir: Path) -> Tuple[List[Finding], Dict[str, Any]]:
    findings: List[Finding] = []
    combined_hooks = {
        "local_storage": False,
        "url_search_params": False,
        "aria_expanded_updates": False,
        "active_filter_reset_hooks": False,
    }
    file_hits: Dict[str, List[str]] = {}

    for js_path in js_files:
        rel_path = js_path.relative_to(target_dir).as_posix()
        try:
            text = js_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            findings.append(
                Finding("INFO", "js-read-skip", rel_path, 1, f"Skipped unreadable JS file: {exc}")
            )
            continue

        hooks_found: List[str] = []
        if re.search(r"\blocalStorage\b", text):
            combined_hooks["local_storage"] = True
            hooks_found.append("localStorage")
        if re.search(r"\bURLSearchParams\b", text):
            combined_hooks["url_search_params"] = True
            hooks_found.append("URLSearchParams")
        if re.search(r"aria-expanded", text):
            combined_hooks["aria_expanded_updates"] = True
            hooks_found.append("aria-expanded")
        if re.search(r"(?i)(active[-_]?filter|chip|reset[-_]?filter|clear[-_]?filter)", text):
            combined_hooks["active_filter_reset_hooks"] = True
            hooks_found.append("active-filter/reset")
        if hooks_found:
            file_hits[rel_path] = hooks_found

    if js_files:
        if not combined_hooks["local_storage"]:
            findings.append(
                Finding(
                    "INFO",
                    "state-persistence-hook",
                    ".",
                    1,
                    "No localStorage persistence hook detected across JS files for Layer 2 disclosure preference.",
                )
            )
        if not combined_hooks["url_search_params"]:
            findings.append(
                Finding(
                    "INFO",
                    "deeplink-sync-hook",
                    ".",
                    1,
                    "No URLSearchParams hook detected across JS files for deep-link auto-expansion.",
                )
            )
        if not combined_hooks["aria_expanded_updates"]:
            findings.append(
                Finding(
                    "INFO",
                    "aria-expanded-sync-hook",
                    ".",
                    1,
                    "No aria-expanded update hook detected across JS files.",
                )
            )
        if not combined_hooks["active_filter_reset_hooks"]:
            findings.append(
                Finding(
                    "INFO",
                    "active-filter-hook",
                    ".",
                    1,
                    "No active-filter chip or reset hook detected across JS files.",
                )
            )

    return findings, {"hooks": combined_hooks, "files": file_hits}


def collect_files(target_dir: Path) -> Tuple[List[Path], List[Path]]:
    html_files: List[Path] = []
    js_files: List[Path] = []
    for path in sorted(target_dir.rglob("*")):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix in (".html", ".htm"):
            html_files.append(path)
        elif suffix in (".js", ".mjs"):
            js_files.append(path)
    return html_files, js_files


def format_text_report(payload: Dict[str, Any]) -> str:
    lines: List[str] = []
    mode = "DRY-RUN" if payload.get("dry_run") else payload["status"]
    counts = payload["summary"]
    lines.append(
        f"STATUS: {mode} | target={payload['target']} | "
        f"html={counts['html_files']} js={counts['js_files']} | "
        f"critical={counts['critical']} moderate={counts['moderate']} info={counts['info']}"
    )
    if payload.get("dry_run"):
        lines.append("Files planned for inspection:")
        for item in payload.get("planned_files", []):
            lines.append(f"  - {item}")
        return "\n".join(lines)

    for finding in payload["findings"]:
        lines.append(
            f"  [{finding['severity']}] {finding['check']} {finding['file']}:{finding['line']} - {finding['message']}"
        )
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit HTML/JS files for progressive disclosure and simple-first UX invariants."
    )
    parser.add_argument(
        "target_dir",
        nargs="?",
        default="site",
        help="Directory containing HTML and JS files to audit (default: site)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List files that would be scanned without failing on findings (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="text",
        help="Output format (default: text)",
    )
    parser.add_argument(
        "--max-visible-toolbar-controls",
        type=int,
        default=8,
        help="Maximum visible interactive controls inside a non-hidden toolbar without a disclosure toggle (default: 8).",
    )
    args = parser.parse_args(argv)

    if args.max_visible_toolbar_controls < 1:
        err = {"error": "--max-visible-toolbar-controls must be >= 1"}
        if args.format == "json":
            print(json.dumps(err, indent=2))
        else:
            print(f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    target_dir = Path(args.target_dir)
    if not target_dir.is_dir():
        err = {"error": f"Target directory not found: {target_dir}"}
        if args.format == "json":
            print(json.dumps(err, indent=2))
        else:
            print(f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    html_files, js_files = collect_files(target_dir)

    if args.dry_run:
        planned = [p.relative_to(target_dir).as_posix() for p in html_files + js_files]
        payload: Dict[str, Any] = {
            "target": str(target_dir),
            "dry_run": True,
            "status": "DRY-RUN",
            "max_visible_toolbar_controls": args.max_visible_toolbar_controls,
            "planned_files": planned,
            "summary": {
                "html_files": len(html_files),
                "js_files": len(js_files),
                "critical": 0,
                "moderate": 0,
                "info": 0,
            },
            "findings": [],
        }
        print(json.dumps(payload, indent=2) if args.format == "json" else format_text_report(payload))
        return 0

    all_findings: List[Finding] = []
    totals = {
        "disclosure_toggles": 0,
        "broken_aria_controls": 0,
        "missing_aria_expanded": 0,
        "uncollapsed_panels": 0,
        "dense_toolbars": 0,
    }

    for html_path in html_files:
        rel = html_path.relative_to(target_dir).as_posix()
        file_findings, file_stats = audit_html_file(
            html_path,
            rel,
            args.max_visible_toolbar_controls,
        )
        all_findings.extend(file_findings)
        for key in totals:
            totals[key] += file_stats[key]

    js_findings, js_summary = audit_js_files(js_files, target_dir)
    all_findings.extend(js_findings)

    critical_count = sum(1 for f in all_findings if f.severity == "CRITICAL")
    moderate_count = sum(1 for f in all_findings if f.severity == "MODERATE")
    info_count = sum(1 for f in all_findings if f.severity == "INFO")
    status = "PASS" if critical_count == 0 else "FAIL"

    payload = {
        "target": str(target_dir),
        "dry_run": False,
        "status": status,
        "max_visible_toolbar_controls": args.max_visible_toolbar_controls,
        "summary": {
            "html_files": len(html_files),
            "js_files": len(js_files),
            "critical": critical_count,
            "moderate": moderate_count,
            "info": info_count,
            **totals,
        },
        "js_hooks": js_summary,
        "findings": [asdict(f) for f in all_findings],
    }
    print(json.dumps(payload, indent=2) if args.format == "json" else format_text_report(payload))
    return 0 if critical_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
