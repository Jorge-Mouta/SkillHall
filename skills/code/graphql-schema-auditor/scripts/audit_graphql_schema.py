#!/usr/bin/env python3
"""Deterministic, offline, read-only GraphQL schema and resolver auditor.

Python 3.10+ stdlib only. Never modifies files, accesses networks, or runs subprocesses.

Checks:
  - Cyclic object type references (e.g. User -> Post -> User) with no depth/complexity
    limit config in scanned server files [CRITICAL]
  - Unbatched DB lookups (db.query, findOne, findUnique, etc.) inside nested field
    resolvers without DataLoader/batching [CRITICAL]
  - Hardcoded introspection: true / introspection=True in server config [MODERATE]
  - Unbounded list fields ([Item!]!) on Query or object types lacking pagination params
    (first, last, limit, offset, after, before, page, pageSize, skip, take, cursor) [MODERATE]
  - Mutations returning bare Boolean or taking 2+ inline args without an Input type [MINOR]

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target path
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
}

SDL_SUFFIXES: Set[str] = {".graphql", ".gql"}
CODE_SUFFIXES: Set[str] = {".ts", ".js", ".mjs", ".cjs", ".py"}

BUILTIN_SCALARS: Set[str] = {"ID", "String", "Int", "Float", "Boolean"}

PAGINATION_ARGS: Set[str] = {
    "first",
    "last",
    "limit",
    "offset",
    "after",
    "before",
    "page",
    "pagesize",
    "skip",
    "take",
    "cursor",
}

DEPTH_OR_COMPLEXITY_RE = re.compile(
    r"\b("
    r"depthLimit|graphql-depth-limit|maxDepth|QueryDepthLimiter|"
    r"queryComplexity|graphql-query-complexity|createComplexityLimitRule|"
    r"costLimit|complexityLimit|depth_limit|max_depth|complexity_limit"
    r")\b",
    re.IGNORECASE,
)

INTROSPECTION_TRUE_RE = re.compile(
    r"""["']?introspection["']?\s*[:=]\s*(true|True)\b"""
)

DB_LOOKUP_RE = re.compile(
    r"\b("
    r"db\.query|db\.execute|pool\.query|knex\(|prisma\.[a-zA-Z0-9_]+\.find(?:One|Unique|First)|"
    r"findOne|findUnique|findFirst|findById|find_one|find_unique|session\.query|\.objects\.get"
    r")\s*\("
)

BATCHING_MARKER_RE = re.compile(
    r"(\.load\s*\(|\.loadMany\s*\(|\.load_many\s*\(|\bDataLoader\b|\bdataloader\b|\bbatch_load\b|\bloaders\.)"
)

JS_TYPE_BLOCK_RE = re.compile(r"^\s*([A-Z][A-Za-z0-9_]*)\s*:\s*\{")
JS_FIELD_FUNC_RE = re.compile(
    r"^\s*(?:async\s+)?([a-z][A-Za-z0-9_]*)\s*(?::\s*(?:async\s*)?(?:\([^)]*\)|[a-zA-Z0-9_]+)\s*=>|:\s*(?:async\s*)?function\b|\([^)]*\)\s*\{)"
)
PY_RESOLVER_DEF_RE = re.compile(r"^(\s*)(?:async\s+)?def\s+(resolve_[a-zA-Z0-9_]+)\s*\(")
PY_FIELD_DECORATOR_RE = re.compile(r"^\s*@[a-zA-Z0-9_]+\.field\s*\(")
PY_DEF_RE = re.compile(r"^(\s*)(?:async\s+)?def\s+([a-zA-Z0-9_]+)\s*\(")

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    line: int
    evidence: str
    remediation: str


@dataclass
class FieldDef:
    name: str
    raw_type: str
    base_type: str
    is_list: bool
    args: List[Tuple[str, str]]
    line: int


@dataclass
class TypeDef:
    name: str
    fields: List[FieldDef]
    path: str
    line: int


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only GraphQL SDL schema and resolver safety auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Target GraphQL file or directory to audit (default: current directory).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report inventory and findings without failing on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json (default) or text.",
    )
    return parser.parse_args(argv)


def collect_files(target: Path) -> Tuple[List[Path], List[Path], Path]:
    if target.is_file():
        suf = target.suffix.lower()
        sdl = [target] if suf in SDL_SUFFIXES else []
        code = [target] if suf in CODE_SUFFIXES else []
        return sdl, code, target.parent

    sdl_files: List[Path] = []
    code_files: List[Path] = []
    for path in sorted(target.rglob("*")):
        if any(part in IGNORED_DIRS for part in path.parts) or not path.is_file():
            continue
        suf = path.suffix.lower()
        if suf in SDL_SUFFIXES:
            sdl_files.append(path)
        elif suf in CODE_SUFFIXES:
            code_files.append(path)
    return sdl_files, code_files, target


def rel_label(path: Path, base: Path) -> str:
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.name


def strip_sdl_descriptions_and_comments(text: str) -> str:
    """Replace GraphQL descriptions and # comments with spaces/newlines to preserve line numbers."""
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i : i + 3] == '"""':
            end = text.find('"""', i + 3)
            if end == -1:
                end = n
            chunk = text[i : end + 3]
            out.append("".join("\n" if ch == "\n" else " " for ch in chunk))
            i = end + 3
            continue
        if text[i] == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                j += 1
            chunk = text[i:j]
            out.append("".join("\n" if ch == "\n" else " " for ch in chunk))
            i = j
            continue
        if text[i] == "#":
            end = text.find("\n", i)
            if end == -1:
                end = n
            out.append(" " * (end - i))
            i = end
            continue
        out.append(text[i])
        i += 1
    return "".join(out)


def parse_args_list(raw_args: str) -> List[Tuple[str, str]]:
    if not raw_args.strip():
        return []
    args: List[Tuple[str, str]] = []
    # Split respecting nested brackets/braces/parens
    parts: List[str] = []
    buf: List[str] = []
    depth = 0
    for ch in raw_args:
        if ch in "([{":
            depth += 1
        elif ch in ")]}" and depth > 0:
            depth -= 1
        if ch in ",\n" and depth == 0:
            token = "".join(buf).strip()
            if token:
                parts.append(token)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)

    for part in parts:
        if ":" not in part:
            continue
        name_part, type_part = part.split(":", 1)
        arg_name = name_part.strip()
        arg_type = type_part.split("=", 1)[0].strip()
        if arg_name:
            args.append((arg_name, arg_type))
    return args


def parse_sdl(text: str, rel: str) -> Tuple[List[TypeDef], Set[str]]:
    clean = strip_sdl_descriptions_and_comments(text)
    non_object_types: Set[str] = set()
    for m in re.finditer(r"^\s*(?:scalar|enum|input|union)\s+([A-Za-z_][A-Za-z0-9_]*)\b", clean, re.MULTILINE):
        non_object_types.add(m.group(1))

    types: List[TypeDef] = []
    type_header_re = re.compile(
        r"\b(?:extend\s+)?type\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s+implements\s+[^{]+)?\s*\{",
        re.MULTILINE,
    )
    field_re = re.compile(
        r"([a-zA-Z_][a-zA-Z0-9_]*)\s*(?:\(([^)]*)\))?\s*:\s*(\[?\s*\[?\s*[A-Za-z_][A-Za-z0-9_]*[!\s\]]*)",
        re.MULTILINE,
    )

    for match in type_header_re.finditer(clean):
        type_name = match.group(1)
        start_line = clean.count("\n", 0, match.start()) + 1
        brace_start = match.end() - 1
        depth = 0
        brace_end = -1
        for idx in range(brace_start, len(clean)):
            if clean[idx] == "{":
                depth += 1
            elif clean[idx] == "}":
                depth -= 1
                if depth == 0:
                    brace_end = idx
                    break
        if brace_end == -1:
            continue
        body = clean[brace_start + 1 : brace_end]
        body_start_line = clean.count("\n", 0, brace_start + 1) + 1

        fields: List[FieldDef] = []
        # Remove directives like @deprecated(...) for clean field matching
        body_lines = body.splitlines()
        cur_line = body_start_line
        buf_lines: List[Tuple[int, str]] = []
        paren_depth = 0
        for raw_ln in body_lines:
            stripped = raw_ln.strip()
            if stripped:
                buf_lines.append((cur_line, stripped))
                paren_depth += stripped.count("(") - stripped.count(")")
                if paren_depth <= 0:
                    paren_depth = 0
                    joined = " ".join(x[1] for x in buf_lines)
                    f_line = buf_lines[0][0]
                    buf_lines = []
                    joined = re.sub(r"@[A-Za-z_][A-Za-z0-9_]*(?:\([^)]*\))?", "", joined).strip()
                    fm = field_re.match(joined)
                    if fm:
                        f_name = fm.group(1)
                        raw_args = fm.group(2) or ""
                        raw_type = fm.group(3).strip()
                        is_list = "[" in raw_type
                        base_type = raw_type.replace("[", "").replace("]", "").replace("!", "").strip()
                        fields.append(
                            FieldDef(
                                name=f_name,
                                raw_type=raw_type,
                                base_type=base_type,
                                is_list=is_list,
                                args=parse_args_list(raw_args),
                                line=f_line,
                            )
                        )
            cur_line += 1
        types.append(TypeDef(name=type_name, fields=fields, path=rel, line=start_line))
    return types, non_object_types


def find_cycles(object_types: Dict[str, TypeDef], non_object_types: Set[str]) -> List[List[str]]:
    graph: Dict[str, List[str]] = {}
    for tname, tdef in object_types.items():
        if tname in ("Query", "Mutation", "Subscription"):
            continue
        edges: Set[str] = set()
        for fld in tdef.fields:
            target = fld.base_type
            if target in BUILTIN_SCALARS or target in non_object_types:
                continue
            if target in object_types and target not in ("Query", "Mutation", "Subscription"):
                edges.add(target)
        graph[tname] = sorted(edges)

    seen_cycle_keys: Set[Tuple[str, ...]] = set()
    cycles: List[List[str]] = []

    def canonical_cycle(cyc: List[str]) -> Tuple[str, ...]:
        min_idx = min(range(len(cyc)), key=lambda i: cyc[i])
        rotated = cyc[min_idx:] + cyc[:min_idx]
        return tuple(rotated)

    def dfs(node: str, stack: List[str], on_stack: Dict[str, int], visited: Set[str]) -> None:
        visited.add(node)
        on_stack[node] = len(stack)
        stack.append(node)
        for nxt in graph.get(node, []):
            if nxt in on_stack:
                cyc = stack[on_stack[nxt] :]
                key = canonical_cycle(cyc)
                if key not in seen_cycle_keys:
                    seen_cycle_keys.add(key)
                    cycles.append(list(key) + [key[0]])
            elif nxt not in visited:
                dfs(nxt, stack, on_stack, visited)
        stack.pop()
        del on_stack[node]

    visited: Set[str] = set()
    for node in sorted(graph):
        if node not in visited:
            dfs(node, [], {}, visited)
    return cycles


def analyze_sdl_types(
    types: List[TypeDef], non_object_types: Set[str], depth_limit_configured: bool
) -> List[Finding]:
    findings: List[Finding] = []
    object_map: Dict[str, TypeDef] = {}
    for tdef in types:
        if tdef.name in object_map:
            object_map[tdef.name].fields.extend(tdef.fields)
        else:
            object_map[tdef.name] = TypeDef(
                name=tdef.name, fields=list(tdef.fields), path=tdef.path, line=tdef.line
            )

    # 1. Cyclic object type references with no depth/complexity limit config
    cycles = find_cycles(object_map, non_object_types)
    if cycles and not depth_limit_configured:
        for cyc in cycles:
            origin = object_map[cyc[0]]
            cycle_str = " -> ".join(cyc)
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="CYCLIC_TYPE_NO_DEPTH_LIMIT",
                    path=origin.path,
                    line=origin.line,
                    evidence=f"Cyclic object type reference ({cycle_str}) with no depth/complexity limit configured",
                    remediation="Add query depth and complexity validation rules (e.g. graphql-depth-limit or graphql-query-complexity) to the GraphQL server.",
                )
            )

    # 2. Unbounded list fields missing pagination arguments
    for tdef in types:
        is_connection = tdef.name.endswith("Connection")
        is_payload = tdef.name.endswith("Payload")
        is_mutation = tdef.name == "Mutation"
        if is_mutation:
            for fld in tdef.fields:
                ret_base = fld.raw_type.replace("!", "").strip()
                if ret_base == "Boolean":
                    findings.append(
                        Finding(
                            severity="MINOR",
                            code="MUTATION_BARE_BOOLEAN",
                            path=tdef.path,
                            line=fld.line,
                            evidence=f"Mutation.{fld.name} returns bare '{fld.raw_type}' instead of a structured payload type",
                            remediation=f"Return a structured payload type (e.g. {fld.name[:1].upper() + fld.name[1:]}Payload) with domain fields and userErrors.",
                        )
                    )
                has_input_arg = any(
                    aname.lower() == "input" or atype.replace("!", "").strip().endswith("Input")
                    for aname, atype in fld.args
                )
                if len(fld.args) >= 2 and not has_input_arg:
                    findings.append(
                        Finding(
                            severity="MINOR",
                            code="MUTATION_MISSING_INPUT_TYPE",
                            path=tdef.path,
                            line=fld.line,
                            evidence=f"Mutation.{fld.name} accepts {len(fld.args)} inline arguments without an Input object type",
                            remediation="Wrap mutation arguments into a dedicated *Input object type for backward-compatible evolution.",
                        )
                    )
            continue

        if tdef.name == "Subscription":
            continue

        for fld in tdef.fields:
            if not fld.is_list:
                continue
            if is_connection and fld.name == "edges":
                continue
            if is_payload and fld.name.lower() in ("errors", "usererrors"):
                continue
            arg_names = {a[0].lower() for a in fld.args}
            if not arg_names.intersection(PAGINATION_ARGS):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="UNBOUNDED_LIST_FIELD",
                        path=tdef.path,
                        line=fld.line,
                        evidence=f"{tdef.name}.{fld.name}: list field '{fld.raw_type}' lacks pagination arguments (first/limit/offset/after)",
                        remediation="Add bounded pagination arguments (e.g. first: Int = 25, after: String) and enforce a server-side maximum cap.",
                    )
                )

    return findings


def is_comment_line(line: str) -> bool:
    stripped = line.lstrip()
    return stripped.startswith("//") or stripped.startswith("#") or stripped.startswith("*") or stripped.startswith("/*")


def scan_js_ts_resolvers(text: str, rel: str) -> List[Finding]:
    findings: List[Finding] = []
    lines = text.splitlines()
    # Lightweight structural tracker for object type resolver blocks like `User: { posts: async (...) => { ... } }`
    brace_depth = 0
    active_type: str | None = None
    active_type_depth = -1
    field_name: str | None = None
    field_start_line = 0
    field_start_depth = -1
    field_lines: List[str] = []

    def flush_field() -> None:
        nonlocal field_name, field_lines
        if not field_name or not active_type or active_type in ("Query", "Mutation", "Subscription"):
            field_name = None
            field_lines = []
            return
        body = "\n".join(field_lines)
        match = DB_LOOKUP_RE.search(body)
        if match and not BATCHING_MARKER_RE.search(body):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="RESOLVER_N_PLUS_ONE",
                    path=rel,
                    line=field_start_line,
                    evidence=f"{active_type}.{field_name}: unbatched lookup '{match.group(1)}()' inside nested field resolver without DataLoader",
                    remediation="Batch nested lookups using a per-request DataLoader (.load() / .loadMany()) constructed in the request context.",
                )
            )
        field_name = None
        field_lines = []

    for idx, line in enumerate(lines, start=1):
        if is_comment_line(line):
            continue

        if active_type is None:
            tm = JS_TYPE_BLOCK_RE.match(line)
            if tm and tm.group(1) not in ("Query", "Mutation", "Subscription", "Object", "Array", "Promise"):
                # Heuristic: require either `resolvers` earlier in file or uppercase GraphQL-style block
                active_type = tm.group(1)
                active_type_depth = brace_depth
        else:
            if field_name is None and brace_depth == active_type_depth + 1:
                fm = JS_FIELD_FUNC_RE.match(line)
                if fm:
                    field_name = fm.group(1)
                    field_start_line = idx
                    field_start_depth = brace_depth
                    field_lines = [line]
            elif field_name is not None:
                field_lines.append(line)

        brace_depth += line.count("{") - line.count("}")

        if field_name is not None and brace_depth <= field_start_depth:
            flush_field()
        if active_type is not None and brace_depth <= active_type_depth:
            flush_field()
            active_type = None
            active_type_depth = -1

    flush_field()
    return findings


def scan_py_resolvers(text: str, rel: str) -> List[Finding]:
    findings: List[Finding] = []
    lines = text.splitlines()
    n = len(lines)
    i = 0
    while i < n:
        line = lines[i]
        m = PY_RESOLVER_DEF_RE.match(line)
        is_decorated = False
        if not m and i > 0 and PY_FIELD_DECORATOR_RE.match(lines[i - 1]):
            dm = PY_DEF_RE.match(line)
            if dm:
                m = dm
                is_decorated = True
        if not m:
            i += 1
            continue

        indent = len(m.group(1))
        fn_name = m.group(2)
        if fn_name.lower().startswith(("resolve_query", "resolve_mutation", "resolve_subscription")):
            i += 1
            continue

        start_line = i + 1
        body_lines: List[str] = []
        j = i + 1
        while j < n:
            nxt = lines[j]
            if not nxt.strip():
                body_lines.append(nxt)
                j += 1
                continue
            nxt_indent = len(nxt) - len(nxt.lstrip(" "))
            if nxt_indent <= indent:
                break
            body_lines.append(nxt)
            j += 1

        body = "\n".join(body_lines)
        hit = DB_LOOKUP_RE.search(body)
        if hit and not BATCHING_MARKER_RE.search(body):
            label = fn_name if not is_decorated else f"@field {fn_name}"
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="RESOLVER_N_PLUS_ONE",
                    path=rel,
                    line=start_line,
                    evidence=f"{label}: unbatched lookup '{hit.group(1)}()' inside nested resolver without DataLoader",
                    remediation="Batch nested field lookups using a per-request DataLoader (.load() / .load_many()).",
                )
            )
        i = j
    return findings


def sort_findings(findings: List[Finding]) -> List[Finding]:
    return sorted(
        findings,
        key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.path, f.line, f.code),
    )


def build_report(
    target: Path, sdl_files: List[Path], code_files: List[Path], base: Path
) -> Dict[str, Any]:
    findings: List[Finding] = []
    depth_limit_configured = False
    code_cache: List[Tuple[Path, str, str]] = []

    for cpath in code_files:
        rel = rel_label(cpath, base)
        try:
            text = cpath.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            continue
        code_cache.append((cpath, rel, text))
        if DEPTH_OR_COMPLEXITY_RE.search(text):
            depth_limit_configured = True

    all_types: List[TypeDef] = []
    all_non_objects: Set[str] = set()
    for spath in sdl_files:
        rel = rel_label(spath, base)
        try:
            text = spath.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            continue
        types, non_objs = parse_sdl(text, rel)
        all_types.extend(types)
        all_non_objects.update(non_objs)

    if all_types:
        findings.extend(analyze_sdl_types(all_types, all_non_objects, depth_limit_configured))

    for cpath, rel, text in code_cache:
        for idx, line in enumerate(text.splitlines(), start=1):
            if is_comment_line(line):
                continue
            if INTROSPECTION_TRUE_RE.search(line):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="INTROSPECTION_ENABLED",
                        path=rel,
                        line=idx,
                        evidence="Hardcoded introspection enabled in GraphQL server configuration",
                        remediation="Disable introspection in production and gate it behind an explicit development flag.",
                    )
                )

        if cpath.suffix.lower() == ".py":
            findings.extend(scan_py_resolvers(text, rel))
        else:
            findings.extend(scan_js_ts_resolvers(text, rel))

    sorted_findings = sort_findings(findings)
    critical = sum(1 for f in sorted_findings if f.severity == "CRITICAL")
    moderate = sum(1 for f in sorted_findings if f.severity == "MODERATE")
    minor = sum(1 for f in sorted_findings if f.severity == "MINOR")
    verdict = "NEEDS-REMEDIATION" if (critical > 0 or moderate > 0) else "PASS"

    return {
        "target": str(target),
        "verdict": verdict,
        "counts": {
            "sdl_files": len(sdl_files),
            "code_files": len(code_files),
            "depth_limit_configured": depth_limit_configured,
            "critical": critical,
            "moderate": moderate,
            "minor": minor,
        },
        "findings": [asdict(f) for f in sorted_findings],
    }


def render_text(report: Dict[str, Any]) -> str:
    c = report["counts"]
    lines = [
        f"GraphQL Schema & Resolver Audit - {report['target']}",
        f"Verdict: {report['verdict']}",
        (
            f"Counts: sdl_files={c['sdl_files']} | code_files={c['code_files']} "
            f"| depth_limit_configured={str(c['depth_limit_configured']).lower()} "
            f"| critical={c['critical']} | moderate={c['moderate']} | minor={c['minor']}"
        ),
    ]
    if not report["findings"]:
        lines.append("Findings: none")
    else:
        lines.append("Findings:")
        for item in report["findings"]:
            lines.append(
                f"  [{item['severity']}] {item['code']} {item['path']}:{item['line']}: "
                f"{item['evidence']} -> {item['remediation']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target_path)
    if not target.exists():
        msg = f"Target path does not exist: {target}"
        if args.format == "json":
            print(json.dumps({"error": msg}, indent=2))
        else:
            print(f"ERROR: {msg}", file=sys.stderr)
        return 2

    sdl_files, code_files, base = collect_files(target)
    report = build_report(target, sdl_files, code_files, base)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))

    if args.dry_run or report["counts"]["critical"] == 0:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
