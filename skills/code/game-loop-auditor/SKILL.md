---
name: game-loop-auditor
description: Audit real-time game loop code (Unity C# .cs, Godot GDScript .gd, and JavaScript/TypeScript Canvas/WebGL .js/.ts) for frame-rate bugs and GC stutters including missing delta-time scaling on movement, expensive scene lookups or per-frame allocations inside Update/_process/requestAnimationFrame, physics mutations placed in variable-step Update instead of FixedUpdate/_physics_process, and frame-loop log spam. Use when reviewing gameplay scripts, diagnosing frame drops, or gating real-time loop code in CI. Do not use for auditing branching narrative quest/dialogue JSON trees, auditing backend REST API performance, auditing React web components, or auditing SQL queries.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "gamedev,performance,unity,godot,webgl,frame-loop"
  status: "VERIFIED"
---

# game-loop-auditor

Catch frame-rate dependence, physics instability, and garbage-collection stutters inside real-time game loops before playtesting or shipping. Scan hot-loop bodies deterministically, separate `CRITICAL` simulation bugs from `MODERATE` frame-time hygiene issues, and propose minimal, cached or fixed-step fixes.

## Inputs Expected

- Target gameplay script or directory (`<target-path>`) containing Unity C# (`.cs`), Godot GDScript (`.gd`), or Canvas/WebGL JS/TS (`.js`, `.ts`) files.
- Optional extension filter (`--extensions`) when scanning a mixed-language project directory.
- Optional pasted script snippet and engine context when local verifier execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: enumerate source files matching target game-loop extensions while skipping build/cache directories.
- `read_target`: inspect hot-loop methods (`Update`, `LateUpdate`, `FixedUpdate`, `_process`, `_physics_process`, `requestAnimationFrame`) and initialization hooks (`Awake`, `Start`, `_ready`).
- `run_verifier`: execute `scripts/audit_game_loop.py` in `--dry-run` or strict mode to collect deterministic findings.
- `propose_diff`: emit minimal caching, delta-time scaling, fixed-step relocation, or object-pooling edits without changing gameplay intent.
- `verify_state`: confirm raw verifier JSON output, cited line numbers, and post-edit re-scan results on disk.
- `emit_report`: output a prioritized audit verdict (`CLEAN`, `NEEDS-FIXES`, `BLOCKED`) with file, line, loop, and remediation evidence.

## Execution Protocol

1. Load `references/game-loop-performance-rules.md` for the `CRITICAL` / `MODERATE` taxonomy, engine-specific loop contracts, delta-time rules, and GC/pooling guidance.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_game_loop.py <target-path> --dry-run --format json`
   - Pass `--extensions <csv>` (default `.cs,.gd,.js,.ts`) when restricting scanned file types.
   - To enforce a non-zero CI gate on `CRITICAL` findings, omit `--dry-run`: `python scripts/audit_game_loop.py <target-path> --format json`.
3. Verify `CRITICAL` simulation and lookup defects first:
   - **Expensive scene lookups (`EXPENSIVE_SCENE_LOOKUP`)**: `GameObject.Find`, `FindObjectOfType`, `GetComponent`, `get_node`, or DOM queries inside hot loops. Cache references in `Awake`/`Start`, `_ready`, or init.
   - **Physics in variable update (`PHYSICS_IN_VARIABLE_UPDATE`)**: `Rigidbody` force/velocity/move calls or Godot physics impulse/force calls inside `Update`/`LateUpdate`/`_process` instead of `FixedUpdate`/`_physics_process`.
   - **Missing delta-time (`MISSING_DELTA_TIME`)**: position/translation/rotation increments inside variable-step `Update`/`_process`/`requestAnimationFrame` without multiplying by `Time.deltaTime`, `delta`, or `dt`.
4. Review `MODERATE` GC and stutter defects:
   - **Per-frame allocations (`PER_FRAME_ALLOCATION`)**: `new List`/`new Dictionary`/`new Array`/`new RegExp`/`Instantiate`/`.instantiate()` called unconditionally each frame.
   - **Log spam (`FRAME_LOOP_LOG_SPAM`)**: `Debug.Log`, `print`, or `console.log` inside frame loops.
5. Propose minimal engine-idiomatic fixes (cache in init, move physics to fixed step, pre-allocate buffers or pool objects, guard/throttle debug logs) and re-scan after approved changes.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt edit proposals instead of guessing when:

1. **Missing or ambiguous target**: No file path, directory, or script snippet is provided, or the target path does not exist.
2. **Engine/timestep ambiguity**: Custom fixed-timestep accumulators or wrapper loops obscure whether a function runs per-frame or per-fixed-tick; verify call site before moving physics code.
3. **Behavioral risk in physics relocation**: Moving input-polling checks (`GetButtonDown`/`is_action_just_pressed`) directly into `FixedUpdate`/`_physics_process` drops or doubles inputs; escalate before auto-moving mixed input+physics blocks.
4. **Destructive or broad refactor request**: Do not rewrite entire gameplay systems or delete scripts without explicit confirmation and targeted diffs.
5. **Multi-file audit drift**: After context compaction or across large gameplay folders, stop before proposing fixes until findings are re-anchored against the latest verifier JSON on disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/game-loop-performance-rules.md` manually to the supplied code, print `python scripts/audit_game_loop.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large project or tight context window:** Scan one gameplay subdirectory per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE> | CODE: <id> | LOC: <file:line> | LOOP: <name> | FIX: <concise action>`
- **Post-compaction re-anchoring:** After compaction or session reset during a multi-file audit, re-anchor via `read_target` on the flagged files and init hooks, and confirm via `verify_state` against the latest verifier JSON output before issuing further fix diffs.

## Output Contract

```markdown
## Game Loop Audit - <target>

### Verdict & Summary
- Verdict: `CLEAN` | `NEEDS-FIXES` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files_scanned=<n> | loop_files=<n> | loops_found=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Loop | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Recommended Fixes
1. **Critical simulation & lookup fixes**: cache lookups in init, move physics forces/velocities to fixed step, scale variable-step movement by delta time.
2. **GC & log hygiene**: hoist/reuse collections, pool spawned objects, remove or gate frame-loop logs.
3. **Re-verify**: re-run `scripts/audit_game_loop.py` without `--dry-run` and confirm `critical=0`.

### Escalations & Gaps
- Any `[ESCALATE]` items, custom loop wrappers not statically tracked, or input-buffering caveats.
```

## Gotchas

- Moving `Input.GetKeyDown` / `GetButtonDown` from `Update()` into `FixedUpdate()` causes missed inputs on high refresh rates; buffer input flags in `Update()` and consume them in `FixedUpdate()`.
- Double-multiplying by `delta` inside Godot `move_and_slide()` (Godot 4) breaks movement speed because `move_and_slide()` applies physics delta internally.
- `Time.deltaTime` inside Unity `FixedUpdate()` returns `Time.fixedDeltaTime`, whereas `Update()` returns variable frame time; never assume both behave identically.
- Unconditional `new List<T>()` in C# or `new Array()` in JS inside `Update`/`rAF` may pass 60 FPS briefly in editor tests and still trigger severe GC hitches on mobile or WebGL builds.
