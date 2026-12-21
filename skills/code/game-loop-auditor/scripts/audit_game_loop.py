#!/usr/bin/env python3
"""Deterministic static auditor for real-time game loops (.cs, .gd, .js, .ts).

Zero external dependencies (Python 3.10+ stdlib only). Offline, read-only.
Checks inside Update/LateUpdate/FixedUpdate/_process/_physics_process/requestAnimationFrame:
  - EXPENSIVE_SCENE_LOOKUP (CRITICAL): GameObject.Find, FindObjectOfType, GetComponent, get_node, DOM queries
  - PHYSICS_IN_VARIABLE_UPDATE (CRITICAL): Rigidbody/physics force/velocity calls in Update/LateUpdate/_process
  - MISSING_DELTA_TIME (CRITICAL): position/translation/x/y/z increments in variable-step loops without delta time
  - PER_FRAME_ALLOCATION (MODERATE): new List/Dictionary/Array/RegExp/Instantiate inside hot loops
  - FRAME_LOOP_LOG_SPAM (MODERATE): Debug.Log, print, console.log inside hot loops

Exit codes:
  0 = --dry-run OR critical_count == 0
  1 = critical_count > 0 (when --dry-run is not set)
  2 = invalid usage or missing target path
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional, Sequence, Set, Tuple

DEFAULT_EXTENSIONS = {".cs", ".gd", ".js", ".ts"}
SKIP_DIRS = {
    ".git",
    "node_modules",
    "Library",
    "Temp",
    "Obj",
    "Builds",
    ".godot",
    "dist",
    "build",
    "__pycache__",
    ".pytest_cache",
}

VARIABLE_LOOPS = {"Update", "LateUpdate", "_process", "requestAnimationFrame"}
FIXED_LOOPS = {"FixedUpdate", "_physics_process"}

DELTA_TOKEN_RE = re.compile(
    r"\b(?:Time\.(?:deltaTime|unscaledDeltaTime|smoothDeltaTime)|deltaTime|fixedDeltaTime|delta|dt|elapsed|step)\b"
)

# C# / JS/TS loop header regexes
CS_LOOP_RE = re.compile(r"\b(?:void|IEnumerator)\s+(Update|LateUpdate|FixedUpdate)\s*\([^)]*\)")
GD_LOOP_RE = re.compile(r"^(\s*)func\s+(_process|_physics_process)\s*\([^)]*\)\s*(?:->\s*[^:]+)?\s*:")
JS_RAF_CALL_RE = re.compile(r"\brequestAnimationFrame\s*\(\s*([A-Za-z_$][A-Za-z0-9_$]*)?\s*(?:=>|\(|\)|,)")
JS_RAF_INLINE_RE = re.compile(r"\brequestAnimationFrame\s*\(\s*(?:function\b[^{]*|\([^)]*\)\s*=>|[A-Za-z_$][A-Za-z0-9_$]*\s*=>)\s*\{")
JS_FUNC_DEF_RE = re.compile(
    r"(?:function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\([^)]*\)\s*\{|(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:function\b[^({]*\([^)]*\)|\([^)]*\)\s*=>|[A-Za-z_$][A-Za-z0-9_$]*\s*=>)\s*\{)"
)

# Defect patterns
LOOKUP_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
    ("cs", re.compile(r"\bGameObject\.Find(?:WithTag|GameObjectWithTag|GameObjectsWithTag)?\s*\("), "Avoid GameObject.Find inside hot loops; cache in Awake/Start."),
    ("cs", re.compile(r"\bFind(?:Objects?|FirstObject|AnyObject)(?:OfType|ByType)\b"), "Avoid scene-wide FindObject calls inside hot loops; cache references."),
    ("cs", re.compile(r"\bGetComponents?(?:InChildren|InParent)?\s*(?:<[^>]+>)?\s*\("), "Avoid GetComponent lookups inside hot loops; cache during init."),
    ("gd", re.compile(r"\b(?:get_node|find_child|find_node)\s*\("), "Avoid get_node/find_child inside loops; use @onready or cache in _ready()."),
    ("gd", re.compile(r"\bget_tree\(\)\.get_nodes_in_group\s*\("), "Avoid scanning scene-tree groups every frame."),
    ("js", re.compile(r"\bdocument\.(?:querySelector(?:All)?|getElementById|getElementsBy(?:ClassName|TagName))\s*\("), "Avoid DOM queries inside requestAnimationFrame; cache element references."),
    ("js", re.compile(r"\bscene\.getObjectByName\s*\("), "Avoid scene graph name lookups inside requestAnimationFrame."),
]

PHYSICS_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
    ("cs", re.compile(r"\.\s*(?:AddForce|AddTorque|AddRelativeForce|AddExplosionForce|MovePosition|MoveRotation)\s*\("), "Move Rigidbody force/move calls to FixedUpdate()."),
    ("cs", re.compile(r"\b(?:rb|rigidbody|body|rigidBody|_rb|_body)\s*\.\s*(?:velocity|linearVelocity|angularVelocity)\s*[+\-*/]?="), "Assign Rigidbody velocity inside FixedUpdate() instead of Update()."),
    ("cs", re.compile(r"\bRigidbody(?:2D)?\b.*\.\s*(?:velocity|linearVelocity|angularVelocity)\s*[+\-*/]?="), "Assign Rigidbody velocity inside FixedUpdate()."),
    ("cs", re.compile(r"\.\s*(?:velocity|linearVelocity|angularVelocity)\s*=\s*(?!.*fixedDeltaTime)"), "Velocity mutation inside variable-step Update() may cause frame-rate jitter; verify if Rigidbody belongs in FixedUpdate()."),
    ("gd", re.compile(r"\b(?:apply_force|apply_central_force|apply_impulse|apply_central_impulse|apply_torque)\s*\("), "Move physics force/impulse calls into _physics_process(delta)."),
    ("gd", re.compile(r"\b(?:linear_velocity|angular_velocity)\s*[+\-*/]?="), "Move physics velocity mutations into _physics_process(delta)."),
]

MOVEMENT_PATTERNS: List[re.Pattern[str]] = [
    re.compile(r"\b(?:transform\.)?(?:localPosition|position|global_position|eulerAngles|rotation)\s*(?:\.[xyz])?\s*[+\-]="),
    re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\.(?:position|localPosition|global_position)\s*(?:\.[xyz])?\s*[+\-]="),
    re.compile(r"\btransform\.Translate\s*\("),
    re.compile(r"(?<![A-Za-z0-9_])(?:pos|position|player|entity|hero|camera|sprite|obj)\.[xyz]\s*[+\-]="),
    re.compile(r"(?<![A-Za-z0-9_])(?:x|y|z)\s*[+\-]=\s*[A-Za-z_0-9]"),
]

ALLOC_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
    ("cs", re.compile(r"\bnew\s+(?:List|Dictionary|HashSet|Queue|Stack|LinkedList)\s*<"), "Hoist collection allocation out of hot loop and call Clear() to reuse."),
    ("cs", re.compile(r"\bnew\s+(?:Regex|StringBuilder|GameObject)\s*\("), "Pre-allocate or pool Regex/StringBuilder/GameObject outside hot loops."),
    ("cs", re.compile(r"\bInstantiate\s*(?:<[^>]+>)?\s*\("), "Guard or pool Instantiate() calls instead of spawning unbounded objects in loops."),
    ("gd", re.compile(r"\bRegEx\.new\s*\("), "Compile RegEx once in _ready() instead of per frame."),
    ("gd", re.compile(r"\.\s*(?:duplicate|instantiate)\s*\("), "Avoid per-frame duplicate()/instantiate(); cache or pool instances."),
    ("js", re.compile(r"\bnew\s+(?:Array|Map|Set|RegExp|Float32Array|Image)\s*\("), "Reuse pre-allocated buffers/collections outside requestAnimationFrame."),
]

LOG_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
    ("cs", re.compile(r"\bDebug\.Log(?:Warning|Error)?\s*\("), "Remove or throttle Debug.Log inside frame loops."),
    ("gd", re.compile(r"\b(?:print|printerr|print_debug|push_warning)\s*\("), "Remove or throttle print() inside frame loops."),
    ("js", re.compile(r"\bconsole\.(?:log|warn|debug|info)\s*\("), "Remove or throttle console logging inside requestAnimationFrame."),
]


@dataclass
class LoopBlock:
    name: str
    is_fixed: bool
    lines: List[Tuple[int, str]]  # (1-indexed line number, stripped-comment code)


@dataclass
class Finding:
    severity: str
    code: str
    file: str
    line: int
    loop: str
    message: str
    evidence: str


def strip_c_comments(text: str) -> List[str]:
    """Replace /* */ and // comments with spaces while preserving line numbers."""
    result: List[str] = []
    in_block = False
    for line in text.splitlines():
        out: List[str] = []
        i = 0
        n = len(line)
        in_str: Optional[str] = None
        while i < n:
            ch = line[i]
            nxt = line[i + 1] if i + 1 < n else ""
            if in_block:
                if ch == "*" and nxt == "/":
                    in_block = False
                    i += 2
                    continue
                i += 1
                continue
            if in_str:
                out.append(ch)
                if ch == "\\" and i + 1 < n:
                    out.append(nxt)
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
                i += 1
                continue
            if ch in ('"', "'", "`"):
                in_str = ch
                out.append(ch)
                i += 1
                continue
            if ch == "/" and nxt == "/":
                break
            if ch == "/" and nxt == "*":
                in_block = True
                i += 2
                continue
            out.append(ch)
            i += 1
        result.append("".join(out))
    return result


def strip_gd_comments(text: str) -> List[str]:
    result: List[str] = []
    for line in text.splitlines():
        in_str: Optional[str] = None
        out: List[str] = []
        i = 0
        while i < len(line):
            ch = line[i]
            if in_str:
                out.append(ch)
                if ch == "\\" and i + 1 < len(line):
                    out.append(line[i + 1])
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
                i += 1
                continue
            if ch in ('"', "'"):
                in_str = ch
                out.append(ch)
                i += 1
                continue
            if ch == "#":
                break
            out.append(ch)
            i += 1
        result.append("".join(out))
    return result


def extract_brace_body(lines: List[str], start_line_idx: int) -> List[Tuple[int, str]]:
    """Extract lines from the opening brace on/after start_line_idx to matching closing brace."""
    depth = 0
    started = False
    collected: List[Tuple[int, str]] = []
    for idx in range(start_line_idx, len(lines)):
        ln = lines[idx]
        if not started:
            if "{" not in ln:
                # Avoid drifting far if declaration has no body (abstract/interface)
                if ";" in ln or idx - start_line_idx > 3:
                    return []
                continue
            pos = ln.index("{")
            tail = ln[pos:]
            started = True
            depth += tail.count("{") - tail.count("}")
            if tail.strip() != "{":
                collected.append((idx + 1, tail))
            if depth <= 0:
                return collected
            continue
        depth += ln.count("{") - ln.count("}")
        collected.append((idx + 1, ln))
        if depth <= 0:
            return collected
    return collected


def extract_cs_loops(lines: List[str]) -> List[LoopBlock]:
    loops: List[LoopBlock] = []
    for idx, ln in enumerate(lines):
        m = CS_LOOP_RE.search(ln)
        if not m:
            continue
        name = m.group(1)
        body = extract_brace_body(lines, idx)
        if body:
            loops.append(LoopBlock(name=name, is_fixed=(name in FIXED_LOOPS), lines=body))
    return loops


def extract_gd_loops(lines: List[str]) -> List[LoopBlock]:
    loops: List[LoopBlock] = []
    n = len(lines)
    for idx, ln in enumerate(lines):
        m = GD_LOOP_RE.match(ln)
        if not m:
            continue
        base_indent = len(m.group(1).expandtabs(4))
        name = m.group(2)
        body: List[Tuple[int, str]] = []
        for j in range(idx + 1, n):
            raw = lines[j]
            if not raw.strip():
                continue
            indent = len(raw.expandtabs(4)) - len(raw.expandtabs(4).lstrip(" "))
            if indent <= base_indent:
                break
            body.append((j + 1, raw))
        if body:
            loops.append(LoopBlock(name=name, is_fixed=(name in FIXED_LOOPS), lines=body))
    return loops


def extract_js_loops(lines: List[str]) -> List[LoopBlock]:
    loops: List[LoopBlock] = []
    seen_ranges: Set[Tuple[int, int]] = set()
    raf_targets: Set[str] = set()

    for idx, ln in enumerate(lines):
        for cm in JS_RAF_CALL_RE.finditer(ln):
            if cm.group(1):
                raf_targets.add(cm.group(1))
        if JS_RAF_INLINE_RE.search(ln):
            body = extract_brace_body(lines, idx)
            if body:
                rng = (body[0][0], body[-1][0])
                if rng not in seen_ranges:
                    seen_ranges.add(rng)
                    loops.append(LoopBlock(name="requestAnimationFrame", is_fixed=False, lines=body))

    if raf_targets:
        for idx, ln in enumerate(lines):
            fm = JS_FUNC_DEF_RE.search(ln)
            if not fm:
                continue
            fn_name = fm.group(1) or fm.group(2)
            if fn_name in raf_targets:
                body = extract_brace_body(lines, idx)
                if body:
                    rng = (body[0][0], body[-1][0])
                    if rng not in seen_ranges:
                        seen_ranges.add(rng)
                        loops.append(LoopBlock(name=f"requestAnimationFrame:{fn_name}", is_fixed=False, lines=body))
    return loops


def lang_for_ext(ext: str) -> str:
    if ext == ".cs":
        return "cs"
    if ext == ".gd":
        return "gd"
    return "js"


def audit_loop_block(rel_file: str, lang: str, loop: LoopBlock) -> List[Finding]:
    findings: List[Finding] = []
    for line_no, code in loop.lines:
        stripped = code.strip()
        if not stripped:
            continue

        # 1. Expensive scene/component/DOM lookups
        for p_lang, pat, msg in LOOKUP_PATTERNS:
            if p_lang == lang and pat.search(stripped):
                findings.append(Finding("CRITICAL", "EXPENSIVE_SCENE_LOOKUP", rel_file, line_no, loop.name, msg, stripped[:120]))
                break

        # 2. Physics mutations in variable-step Update/_process
        if not loop.is_fixed and lang in ("cs", "gd"):
            for p_lang, pat, msg in PHYSICS_PATTERNS:
                if p_lang == lang and pat.search(stripped):
                    findings.append(Finding("CRITICAL", "PHYSICS_IN_VARIABLE_UPDATE", rel_file, line_no, loop.name, msg, stripped[:120]))
                    break

        # 3. Movement / position / translation missing delta-time in variable-step loops
        if not loop.is_fixed:
            if any(pat.search(stripped) for pat in MOVEMENT_PATTERNS):
                if not DELTA_TOKEN_RE.search(stripped):
                    findings.append(
                        Finding(
                            "CRITICAL",
                            "MISSING_DELTA_TIME",
                            rel_file,
                            line_no,
                            loop.name,
                            "Movement/position update inside variable-step loop does not multiply by delta time (deltaTime/delta/dt).",
                            stripped[:120],
                        )
                    )

        # 4. Per-frame allocations / unbounded spawns
        for p_lang, pat, msg in ALLOC_PATTERNS:
            if p_lang == lang and pat.search(stripped):
                findings.append(Finding("MODERATE", "PER_FRAME_ALLOCATION", rel_file, line_no, loop.name, msg, stripped[:120]))
                break

        # 5. Frame-loop logging spam
        for p_lang, pat, msg in LOG_PATTERNS:
            if p_lang == lang and pat.search(stripped):
                findings.append(Finding("MODERATE", "FRAME_LOOP_LOG_SPAM", rel_file, line_no, loop.name, msg, stripped[:120]))
                break

    return findings


def collect_source_files(target: Path, extensions: Set[str]) -> List[Path]:
    if target.is_file():
        return [target] if target.suffix.lower() in extensions else []
    files: List[Path] = []
    for item in sorted(target.rglob("*")):
        if not item.is_file():
            continue
        if any(part in SKIP_DIRS for part in item.relative_to(target).parts):
            continue
        if item.suffix.lower() in extensions:
            files.append(item)
    return files


def audit_target(target: Path, extensions: Set[str], dry_run: bool) -> dict:
    files = collect_source_files(target, extensions)
    base = target if target.is_dir() else target.parent
    all_findings: List[Finding] = []
    loop_files = 0
    loops_found = 0

    for fpath in files:
        try:
            text = fpath.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            continue
        ext = fpath.suffix.lower()
        lang = lang_for_ext(ext)
        if lang == "gd":
            clean_lines = strip_gd_comments(text)
            loops = extract_gd_loops(clean_lines)
        elif lang == "cs":
            clean_lines = strip_c_comments(text)
            loops = extract_cs_loops(clean_lines)
        else:
            clean_lines = strip_c_comments(text)
            loops = extract_js_loops(clean_lines)

        if not loops:
            continue
        loop_files += 1
        loops_found += len(loops)
        rel = fpath.relative_to(base).as_posix()
        for loop in loops:
            all_findings.extend(audit_loop_block(rel, lang, loop))

    critical = sum(1 for f in all_findings if f.severity == "CRITICAL")
    moderate = sum(1 for f in all_findings if f.severity == "MODERATE")
    minor = sum(1 for f in all_findings if f.severity == "MINOR")

    if critical > 0:
        verdict = "BLOCKED"
    elif moderate > 0:
        verdict = "NEEDS-FIXES"
    else:
        verdict = "CLEAN"

    return {
        "target": str(target),
        "verdict": verdict,
        "dry_run": dry_run,
        "summary": {
            "files_scanned": len(files),
            "loop_files": loop_files,
            "loops_found": loops_found,
            "critical": critical,
            "moderate": moderate,
            "minor": minor,
        },
        "findings": [asdict(f) for f in all_findings],
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Audit Unity C#, Godot GDScript, and JS/TS Canvas/WebGL game loops for frame-rate bugs and GC stutters.")
    parser.add_argument("target", help="Source file or directory to scan")
    parser.add_argument("--extensions", default=".cs,.gd,.js,.ts", help="Comma-separated file extensions to scan (default: .cs,.gd,.js,.ts)")
    parser.add_argument("--dry-run", action="store_true", help="Read-only audit mode; always exits 0 on valid input")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        err = f"Target path not found: {target}"
        if args.format == "json":
            print(json.dumps({"error": err}, indent=2))
        else:
            print(f"ERROR: {err}", file=sys.stderr)
        return 2

    exts = {e.strip().lower() if e.strip().startswith(".") else f".{e.strip().lower()}" for e in args.extensions.split(",") if e.strip()}
    if not exts:
        exts = set(DEFAULT_EXTENSIONS)

    result = audit_target(target, exts, args.dry_run)

    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        s = result["summary"]
        print(
            f"VERDICT: {result['verdict']} "
            f"(files_scanned={s['files_scanned']}, loop_files={s['loop_files']}, "
            f"loops_found={s['loops_found']}, critical={s['critical']}, "
            f"moderate={s['moderate']}, minor={s['minor']})"
        )
        for item in result["findings"]:
            print(
                f"  [{item['severity']}] {item['code']} {item['file']}:{item['line']} "
                f"({item['loop']}): {item['message']} [{item['evidence']}]"
            )

    if args.dry_run:
        return 0
    return 1 if result["summary"]["critical"] > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
