#!/usr/bin/env python3
"""Deterministic static auditor for developer hero onboarding and quickstart widgets.

Python 3.10+ stdlib only. Offline and read-only.

Checks HTML and JS files under <target-dir> for:
  - MODERATE: Missing onboarding/quickstart/bootstrap/install container in
              index.html (or across HTML files when index.html is absent).
  - CRITICAL: Copy button inside an onboarding container without a visible
              <code> or <pre> preview element.
  - MODERATE: Empty visible <code>/<pre> preview or missing copy button /
              missing accessible copy-button label.
  - CRITICAL: Broken or empty aria-controls on onboarding tabs or preview
              disclosures, or missing/invalid aria-selected / aria-expanded.
  - MODERATE: Multiple onboarding mode-switcher buttons without role="tablist"
              and role="tab" / aria-selected semantics, or preview panel not
              collapsed (missing hidden / aria-hidden="true") on initial load.
  - CRITICAL: Signup-wall phrasing inside the onboarding block (e.g., "Sign up
              to view", "Create account to copy", "Enter email to unlock").
  - INFO:     Client JS hook summary for clipboard copy, aria-selected tab
              switching, keyboard ArrowLeft/ArrowRight navigation,
              aria-expanded toggling, and aria-live announcements.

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

ONBOARDING_TOKEN_RE = re.compile(
    r"(?:^|[\s_-])(bootstrap|quickstart|onboarding|install)(?:$|[\s_-])",
    re.IGNORECASE,
)

COPY_TOKEN_RE = re.compile(r"\b(copy|clipboard)\b", re.IGNORECASE)

MODE_GROUP_RE = re.compile(
    r"(?:^|[\s_-])(tabs?|tablist|modes?|switcher|segmented)(?:$|[\s_-])",
    re.IGNORECASE,
)

SIGNUP_WALL_RE = re.compile(
    r"\b("
    r"sign\s+up\s+to\s+(?:view|copy|unlock|see|access|install)|"
    r"create\s+(?:an\s+)?account\s+to\s+(?:view|copy|unlock|see|access|install)|"
    r"enter\s+(?:your\s+)?email\s+to\s+(?:view|copy|unlock|see|access|install)|"
    r"log\s*in\s+to\s+(?:view|copy|unlock|see|access|install)|"
    r"register\s+to\s+(?:view|copy|unlock|see|access|install)"
    r")\b",
    re.IGNORECASE,
)

DISCLOSURE_TRIGGER_TAGS: Set[str] = {"button", "a", "summary", "div", "span"}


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
    children: Optional[List["ElementNode"]] = None
    text_parts: Optional[List[str]] = None

    def __post_init__(self) -> None:
        if self.children is None:
            self.children = []
        if self.text_parts is None:
            self.text_parts = []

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

    def is_onboarding_container(self) -> bool:
        if self.tag not in ("section", "div", "aside", "article", "header", "main"):
            return False
        ident = " ".join(
            [
                self.attrs.get("id", ""),
                self.attrs.get("class", ""),
                self.attrs.get("aria-label", ""),
            ]
        )
        return bool(ONBOARDING_TOKEN_RE.search(ident))


class DOMTreeBuilder(HTMLParser):
    """Minimal stdlib HTML parser building a parent-linked node tree with line numbers."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = ElementNode(tag="#document", attrs={}, line=1)
        self.stack: List[ElementNode] = [self.root]
        self.nodes: List[ElementNode] = []
        self.ids: Dict[str, ElementNode] = {}

    def _register_node(self, node: ElementNode) -> None:
        parent = self.stack[-1]
        assert parent.children is not None
        parent.children.append(node)
        self.nodes.append(node)
        elem_id = node.attrs.get("id", "").strip()
        if elem_id and elem_id not in self.ids:
            self.ids[elem_id] = node

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        line, _ = self.getpos()
        attr_map: Dict[str, str] = {}
        for k, v in attrs:
            if k:
                attr_map[k.lower()] = "" if v is None else v
        node = ElementNode(tag=tag.lower(), attrs=attr_map, line=line, parent=self.stack[-1])
        self._register_node(node)
        if node.tag not in VOID_ELEMENTS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        line, _ = self.getpos()
        attr_map: Dict[str, str] = {}
        for k, v in attrs:
            if k:
                attr_map[k.lower()] = "" if v is None else v
        node = ElementNode(tag=tag.lower(), attrs=attr_map, line=line, parent=self.stack[-1])
        self._register_node(node)

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        for idx in range(len(self.stack) - 1, 0, -1):
            if self.stack[idx].tag == low:
                del self.stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        if data:
            current = self.stack[-1]
            assert current.text_parts is not None
            current.text_parts.append(data)


def walk_descendants(node: ElementNode, skip_hidden: bool = False) -> List[ElementNode]:
    out: List[ElementNode] = []
    children = node.children or []
    stack = list(reversed(children))
    while stack:
        cur = stack.pop()
        if skip_hidden and cur.is_hidden():
            continue
        out.append(cur)
        if cur.children:
            stack.extend(reversed(cur.children))
    return out


def collect_text(node: ElementNode, skip_hidden: bool = False) -> str:
    parts: List[str] = []
    if skip_hidden and node.is_hidden():
        return ""
    if node.tag in ("script", "style"):
        return ""
    if node.text_parts:
        parts.extend(node.text_parts)
    for child in node.children or []:
        child_text = collect_text(child, skip_hidden=skip_hidden)
        if child_text:
            parts.append(child_text)
    return " ".join(" ".join(parts).split())


def node_label(node: ElementNode) -> str:
    elem_id = node.attrs.get("id", "").strip()
    if elem_id:
        return f"#{elem_id}"
    return f"<{node.tag}>"


def is_copy_button(node: ElementNode) -> bool:
    role = node.attrs.get("role", "").strip().lower()
    if node.tag != "button" and not (node.tag == "a" and role == "button"):
        return False
    attr_blob = " ".join(
        [
            node.attrs.get("id", ""),
            node.attrs.get("class", ""),
            node.attrs.get("aria-label", ""),
            node.attrs.get("title", ""),
        ]
    )
    if COPY_TOKEN_RE.search(attr_blob):
        return True
    for k, v in node.attrs.items():
        if k.startswith("data-") and (COPY_TOKEN_RE.search(k) or COPY_TOKEN_RE.search(v)):
            return True
    text = collect_text(node, skip_hidden=False)
    return bool(COPY_TOKEN_RE.search(text))


def find_outer_onboarding_containers(nodes: List[ElementNode]) -> List[ElementNode]:
    containers: List[ElementNode] = []
    for node in nodes:
        if not node.is_onboarding_container():
            continue
        ancestor = node.parent
        nested = False
        while ancestor is not None:
            if ancestor.is_onboarding_container():
                nested = True
                break
            ancestor = ancestor.parent
        if not nested:
            containers.append(node)
    return containers


def audit_onboarding_container(
    container: ElementNode,
    builder: DOMTreeBuilder,
    rel_path: str,
    stats: Dict[str, int],
) -> List[Finding]:
    findings: List[Finding] = []
    label = node_label(container)
    all_descendants = walk_descendants(container, skip_hidden=False)
    visible_descendants = walk_descendants(container, skip_hidden=True)

    # 1. Copy buttons & accessible labels
    copy_buttons = [n for n in all_descendants if is_copy_button(n)]
    if not copy_buttons:
        findings.append(
            Finding(
                "MODERATE",
                "copy-button-present",
                rel_path,
                container.line,
                f"Onboarding container {label} has no copy button for one-click quickstart activation.",
            )
        )
    else:
        stats["copy_buttons"] += len(copy_buttons)
        for btn in copy_buttons:
            aria_label = btn.attrs.get("aria-label", "").strip()
            visible_text = collect_text(btn, skip_hidden=True).strip()
            if not aria_label and not visible_text:
                findings.append(
                    Finding(
                        "MODERATE",
                        "copy-button-label",
                        rel_path,
                        btn.line,
                        f"Copy button {node_label(btn)} lacks accessible text or aria-label.",
                    )
                )

    # 2. Visible <code> or <pre> preview inside onboarding container
    visible_code_nodes = [
        n
        for n in visible_descendants
        if n.tag in ("code", "pre") and not n.has_hidden_ancestor()
    ]
    non_empty_code_nodes = [n for n in visible_code_nodes if collect_text(n, skip_hidden=True)]
    if visible_code_nodes:
        stats["visible_code_previews"] += len(visible_code_nodes)

    if copy_buttons and not visible_code_nodes:
        stats["missing_code_previews"] += 1
        findings.append(
            Finding(
                "CRITICAL",
                "missing-visible-code-preview",
                rel_path,
                container.line,
                (
                    f"Onboarding container {label} has a copy button without any visible "
                    "<code> or <pre> command/prompt preview."
                ),
            )
        )
    elif copy_buttons and not non_empty_code_nodes:
        findings.append(
            Finding(
                "MODERATE",
                "empty-code-preview",
                rel_path,
                container.line,
                (
                    f"Onboarding container {label} has only empty static <code>/<pre> preview "
                    "elements; render the default command or prompt directly in HTML."
                ),
            )
        )

    # 3. Accessible mode switcher (role="tablist" + role="tab" + aria-selected)
    tablists = [n for n in all_descendants if n.attrs.get("role", "").strip().lower() == "tablist"]
    tab_nodes = [n for n in all_descendants if n.attrs.get("role", "").strip().lower() == "tab"]

    for tablist in tablists:
        stats["tablists"] += 1
        owned_tabs = [
            n
            for n in walk_descendants(tablist, skip_hidden=False)
            if n.attrs.get("role", "").strip().lower() == "tab"
        ]
        if not owned_tabs:
            findings.append(
                Finding(
                    "MODERATE",
                    "onboarding-tablist-empty",
                    rel_path,
                    tablist.line,
                    f"Onboarding tablist {node_label(tablist)} contains no role=\"tab\" buttons.",
                )
            )

    if len(tab_nodes) >= 2 and not tablists:
        findings.append(
            Finding(
                "MODERATE",
                "onboarding-mode-tablist",
                rel_path,
                container.line,
                (
                    f"Onboarding container {label} has {len(tab_nodes)} role=\"tab\" elements "
                    "without an enclosing role=\"tablist\"."
                ),
            )
        )

    # Check mode-switcher button groups that omit tablist semantics
    if not tablists:
        for node in all_descendants:
            if node.tag not in ("div", "nav", "ul"):
                continue
            ident = f"{node.attrs.get('id', '')} {node.attrs.get('class', '')}"
            if not MODE_GROUP_RE.search(ident):
                continue
            mode_btns = [
                c
                for c in (node.children or [])
                if c.tag == "button"
            ]
            if len(mode_btns) >= 2:
                findings.append(
                    Finding(
                        "MODERATE",
                        "onboarding-mode-tablist",
                        rel_path,
                        node.line,
                        (
                            f"Mode switcher {node_label(node)} has {len(mode_btns)} buttons "
                            "without role=\"tablist\", role=\"tab\", and aria-selected semantics."
                        ),
                    )
                )

    for tab in tab_nodes:
        sel = tab.attrs.get("aria-selected", "").strip().lower()
        if sel not in ("true", "false"):
            stats["invalid_aria_state"] += 1
            findings.append(
                Finding(
                    "CRITICAL",
                    "onboarding-tab-aria-selected",
                    rel_path,
                    tab.line,
                    f"Onboarding tab {node_label(tab)} is missing a valid aria-selected ('true' or 'false').",
                )
            )

    # Check aria-controls and aria-expanded on onboarding tabs and preview disclosures
    checked_panels: Set[str] = set()
    for node in all_descendants:
        role = node.attrs.get("role", "").strip().lower()
        has_controls = "aria-controls" in node.attrs
        has_expanded = "aria-expanded" in node.attrs

        if has_controls:
            raw_controls = node.attrs.get("aria-controls", "").split()
            if not raw_controls:
                stats["broken_aria_controls"] += 1
                findings.append(
                    Finding(
                        "CRITICAL",
                        "onboarding-aria-controls",
                        rel_path,
                        node.line,
                        f"{node_label(node)} has an empty aria-controls attribute.",
                    )
                )
            for target_id in raw_controls:
                target_node = builder.ids.get(target_id)
                if target_node is None:
                    stats["broken_aria_controls"] += 1
                    findings.append(
                        Finding(
                            "CRITICAL",
                            "onboarding-aria-controls",
                            rel_path,
                            node.line,
                            f"{node_label(node)} aria-controls references missing id '{target_id}'.",
                        )
                    )
                    continue

                target_role = target_node.attrs.get("role", "").strip().lower()
                is_tab_pair = role == "tab" or target_role == "tabpanel"
                is_dialog_launcher = (
                    node.attrs.get("aria-haspopup", "").strip().lower() == "dialog"
                )
                if not is_tab_pair and not is_dialog_launcher:
                    if not has_expanded and node.tag in DISCLOSURE_TRIGGER_TAGS:
                        stats["invalid_aria_state"] += 1
                        findings.append(
                            Finding(
                                "CRITICAL",
                                "onboarding-aria-expanded",
                                rel_path,
                                node.line,
                                (
                                    f"Preview disclosure {node_label(node)} controlling "
                                    f"'#{target_id}' is missing aria-expanded."
                                ),
                            )
                        )
                    if target_id not in checked_panels:
                        checked_panels.add(target_id)
                        if not target_node.is_hidden() and not target_node.has_hidden_ancestor():
                            findings.append(
                                Finding(
                                    "MODERATE",
                                    "onboarding-preview-collapsed",
                                    rel_path,
                                    target_node.line,
                                    (
                                        f"Onboarding preview panel '#{target_id}' is visible on "
                                        "initial load; add hidden so hero height stays compact."
                                    ),
                                )
                            )

        if has_expanded:
            exp_val = node.attrs.get("aria-expanded", "").strip().lower()
            if exp_val not in ("true", "false"):
                stats["invalid_aria_state"] += 1
                bad_val = node.attrs.get("aria-expanded", "")
                findings.append(
                    Finding(
                        "CRITICAL",
                        "onboarding-aria-expanded",
                        rel_path,
                        node.line,
                        (
                            f"{node_label(node)} has invalid aria-expanded='{bad_val}' "
                            "(expected 'true' or 'false')."
                        ),
                    )
                )

    # 4. Plain-English surface check: forbid signup-wall friction
    surface_text = collect_text(container, skip_hidden=True)
    for match in SIGNUP_WALL_RE.finditer(surface_text):
        stats["signup_walls"] += 1
        phrase = match.group(0)
        findings.append(
            Finding(
                "CRITICAL",
                "signup-wall-friction",
                rel_path,
                container.line,
                (
                    f"Onboarding container {label} contains pre-auth gate phrasing "
                    f"'{phrase}'; quickstart commands must be visible and copyable with zero signup wall."
                ),
            )
        )

    return findings


def audit_html_file(
    html_path: Path,
    rel_path: str,
    require_container: bool,
) -> Tuple[List[Finding], Dict[str, int]]:
    findings: List[Finding] = []
    stats = {
        "onboarding_containers": 0,
        "copy_buttons": 0,
        "visible_code_previews": 0,
        "missing_code_previews": 0,
        "tablists": 0,
        "broken_aria_controls": 0,
        "invalid_aria_state": 0,
        "signup_walls": 0,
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

    containers = find_outer_onboarding_containers(builder.nodes)
    stats["onboarding_containers"] = len(containers)

    if require_container and not containers:
        findings.append(
            Finding(
                "MODERATE",
                "onboarding-container-present",
                rel_path,
                1,
                (
                    "No onboarding/quickstart/bootstrap/install container found in "
                    f"{rel_path}."
                ),
            )
        )
        return findings, stats

    for container in containers:
        findings.extend(audit_onboarding_container(container, builder, rel_path, stats))

    return findings, stats


def audit_js_files(js_files: List[Path], target_dir: Path) -> Tuple[List[Finding], Dict[str, Any]]:
    findings: List[Finding] = []
    hooks = {
        "clipboard_write": False,
        "aria_selected_updates": False,
        "keyboard_tab_nav": False,
        "aria_expanded_updates": False,
        "aria_live_status": False,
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

        found_here: List[str] = []
        if re.search(r"(?:navigator\.clipboard|writeText|execCommand\s*\(\s*['\"]copy)", text):
            hooks["clipboard_write"] = True
            found_here.append("clipboard")
        if re.search(r"aria-selected", text):
            hooks["aria_selected_updates"] = True
            found_here.append("aria-selected")
        if re.search(r"\b(?:ArrowLeft|ArrowRight)\b", text):
            hooks["keyboard_tab_nav"] = True
            found_here.append("keyboard-tab-nav")
        if re.search(r"aria-expanded", text):
            hooks["aria_expanded_updates"] = True
            found_here.append("aria-expanded")
        if re.search(r"aria-live", text):
            hooks["aria_live_status"] = True
            found_here.append("aria-live")
        if found_here:
            file_hits[rel_path] = found_here

    if js_files:
        if not hooks["clipboard_write"]:
            findings.append(
                Finding(
                    "INFO",
                    "clipboard-handler-hook",
                    ".",
                    1,
                    "No clipboard copy handler detected across JS files.",
                )
            )
        if not hooks["aria_selected_updates"]:
            findings.append(
                Finding(
                    "INFO",
                    "tab-aria-selected-hook",
                    ".",
                    1,
                    "No aria-selected update hook detected across JS files.",
                )
            )
        if not hooks["keyboard_tab_nav"]:
            findings.append(
                Finding(
                    "INFO",
                    "tab-keyboard-nav-hook",
                    ".",
                    1,
                    "No ArrowLeft/ArrowRight keyboard navigation hook detected across JS files.",
                )
            )
        if not hooks["aria_live_status"]:
            findings.append(
                Finding(
                    "INFO",
                    "copy-live-region-hook",
                    ".",
                    1,
                    "No aria-live status announcement hook detected across JS files.",
                )
            )

    return findings, {"hooks": hooks, "files": file_hits}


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
    target = payload["target"]
    lines.append(
        f"STATUS: {mode} | target={target} | "
        f"html={counts['html_files']} js={counts['js_files']} | "
        f"critical={counts['critical']} moderate={counts['moderate']} info={counts['info']}"
    )
    if payload.get("dry_run"):
        lines.append("Files planned for inspection:")
        for item in payload.get("planned_files", []):
            lines.append(f"  - {item}")
        return "\n".join(lines)

    for finding in payload["findings"]:
        sev = finding["severity"]
        chk = finding["check"]
        fpath = finding["file"]
        fline = finding["line"]
        msg = finding["message"]
        lines.append(f"  [{sev}] {chk} {fpath}:{fline} - {msg}")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit HTML/JS files for zero-friction developer onboarding and quickstart invariants."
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
    args = parser.parse_args(argv)

    target_dir = Path(args.target_dir)
    if not target_dir.is_dir():
        err = {"error": f"Target directory not found: {target_dir}"}
        if args.format == "json":
            print(json.dumps(err, indent=2))
        else:
            err_msg = err["error"]
            print(f"ERROR: {err_msg}", file=sys.stderr)
        return 2

    html_files, js_files = collect_files(target_dir)

    if args.dry_run:
        planned = [p.relative_to(target_dir).as_posix() for p in html_files + js_files]
        payload: Dict[str, Any] = {
            "target": str(target_dir),
            "dry_run": True,
            "status": "DRY-RUN",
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
        if args.format == "json":
            print(json.dumps(payload, indent=2))
        else:
            print(format_text_report(payload))
        return 0

    all_findings: List[Finding] = []
    totals = {
        "onboarding_containers": 0,
        "copy_buttons": 0,
        "visible_code_previews": 0,
        "missing_code_previews": 0,
        "tablists": 0,
        "broken_aria_controls": 0,
        "invalid_aria_state": 0,
        "signup_walls": 0,
    }

    has_root_index = any(p.relative_to(target_dir).as_posix().lower() == "index.html" for p in html_files)
    for html_path in html_files:
        rel = html_path.relative_to(target_dir).as_posix()
        require_here = has_root_index and rel.lower() == "index.html"
        file_findings, file_stats = audit_html_file(html_path, rel, require_container=require_here)
        all_findings.extend(file_findings)
        for key in totals:
            totals[key] += file_stats[key]

    if not has_root_index and html_files and totals["onboarding_containers"] == 0:
        all_findings.append(
            Finding(
                "MODERATE",
                "onboarding-container-present",
                ".",
                1,
                "No onboarding/quickstart/bootstrap/install container found across scanned HTML files.",
            )
        )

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
    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(format_text_report(payload))
    return 0 if critical_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
