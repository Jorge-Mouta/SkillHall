# Game Loop Performance Rules

Reference taxonomy, engine-specific loop contracts, delta-time rules, and GC/allocation hygiene guidelines for `game-loop-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Engine Hot-Loop Contracts](#engine-hot-loop-contracts)
- [Delta-Time and Fixed-Timestep Rules](#delta-time-and-fixed-timestep-rules)
- [Lookup Caching and Allocation Hygiene](#lookup-caching-and-allocation-hygiene)
- [Input Buffering and False-Positive Checks](#input-buffering-and-false-positive-checks)

## Severity Taxonomy

| Severity | Defect Code | Definition | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `EXPENSIVE_SCENE_LOOKUP` | Scene-graph, component, or DOM lookup executed inside a per-frame or fixed-step loop (`GameObject.Find`, `FindObjectOfType`, `GetComponent`, `get_node`, `querySelector`). | Cache the reference once during initialization (`Awake`, `Start`, `_ready`, or setup). |
| `CRITICAL` | `PHYSICS_IN_VARIABLE_UPDATE` | Rigid-body force, torque, impulse, or velocity mutation inside variable-step `Update`, `LateUpdate`, or `_process`. | Move physics mutation to `FixedUpdate` or `_physics_process` while buffering discrete inputs in `Update`/`_process`. |
| `CRITICAL` | `MISSING_DELTA_TIME` | Position, translation, or rotation increment inside a variable-step frame loop (`Update`, `LateUpdate`, `_process`, `requestAnimationFrame`) without multiplying by delta time. | Multiply speed/rate by `Time.deltaTime`, `delta`, or `dt` (or move to fixed step where applicable). |
| `MODERATE` | `PER_FRAME_ALLOCATION` | Heap allocation or unbounded spawn inside a hot loop (`new List`, `new Dictionary`, `new Regex`, `new Array`, `Instantiate`, `.instantiate()`). | Hoist reusable collections to instance fields, pre-compile regexes, or use object pooling. |
| `MODERATE` | `FRAME_LOOP_LOG_SPAM` | Unconditional `Debug.Log`, `print`, or `console.log` inside a frame loop causing CPU, I/O, and string-allocation stalls. | Remove debug logs, guard behind one-shot state transitions, or throttle to coarse intervals. |

Never downgrade unscaled variable-step movement or per-frame `GameObject.Find` lookups into `MINOR` warnings. Keep style preferences separate from frame-time defects.

## Engine Hot-Loop Contracts

| Engine / Runtime | Init / Caching Hook | Variable-Step Frame Loop | Fixed-Step Physics Loop | Delta-Time Token |
| :--- | :--- | :--- | :--- | :--- |
| Unity (C# `.cs`) | `Awake()`, `Start()`, `OnEnable()` | `Update()`, `LateUpdate()` | `FixedUpdate()` | `Time.deltaTime` (or `Time.unscaledDeltaTime`, `Time.smoothDeltaTime`) |
| Godot (GDScript `.gd`) | `_ready()`, `@onready var` | `_process(delta)` | `_physics_process(delta)` | `delta` |
| Canvas / WebGL (`.js`, `.ts`) | Module/class setup before loop | `requestAnimationFrame` callback / loop function | Custom fixed-step accumulator tick | `dt` / `delta` / `deltaTime` |

## Delta-Time and Fixed-Timestep Rules

### Variable-Step Movement

- Every continuous position, translation, or rotation increment in `Update()`, `LateUpdate()`, `_process()`, or `requestAnimationFrame` must scale by elapsed frame time so movement speed stays invariant across 30 Hz, 60 Hz, 120 Hz, and 240 Hz displays.
- Examples to catch:
  - Unity C#: `transform.position += Vector3.forward * speed;` (missing `* Time.deltaTime`).
  - Unity C#: `transform.Translate(0, 0, speed);` (missing `* Time.deltaTime`).
  - Godot GDScript: `position.x += speed` (missing `* delta`).
  - JS/TS Canvas: `player.x += speed;` (missing `* dt`).
- Valid patterns:
  - `transform.position += Vector3.forward * speed * Time.deltaTime;`
  - `position.x += speed * delta`
  - `player.x += speed * dt;`

### Fixed-Step Physics

- Continuous forces, torques, impulses, and rigid-body velocity assignments belong in `FixedUpdate()` (Unity) or `_physics_process(delta)` (Godot).
- Placing `rb.AddForce(...)` or `rb.velocity = ...` in `Update()` causes frame-rate-dependent acceleration, jittery collisions, and desynchronized replays.
- In Godot 4, `CharacterBody2D.move_and_slide()` / `CharacterBody3D.move_and_slide()` uses `velocity` directly and internally multiplies by the physics step; do not pre-multiply `velocity` by `delta` for `move_and_slide()`.

## Lookup Caching and Allocation Hygiene

### Scene and Component Lookups

- Avoid `GameObject.Find`, `FindWithTag`, `FindObjectOfType`, `FindFirstObjectByType`, `GetComponent<T>()`, and `GetComponentsInChildren<T>()` inside hot loops. Cache them in `Awake()`/`Start()` or wire serialized references in the Inspector.
- In Godot, replace repeated `get_node("Path")` or `find_child(...)` inside `_process`/`_physics_process` with `@onready var target := $Path` or a cached reference set in `_ready()`.
- In JS/TS Canvas/WebGL loops, cache `document.getElementById`, `querySelector`, and `scene.getObjectByName` outside `requestAnimationFrame`.

### Heap Allocations and Spawning

- Hoist `new List<T>()`, `new Dictionary<K,V>()`, `new HashSet<T>()`, `new StringBuilder()`, `new Regex()`, `new Array()`, `new Map()`, `new Set()`, and `new RegExp()` out of hot loops; call `.Clear()` / `.clear()` when reusing scratch buffers.
- Guard `Instantiate(...)` / `.instantiate()` behind cooldowns, input triggers, or spawn budgets, and prefer object pools for frequent projectiles, particles, or hit effects.

## Input Buffering and False-Positive Checks

- **Commented-out code**: Ignore commented lines (`//`, `/* */`, `#`) so disabled debug code does not trigger false findings.
- **Discrete input buffering**: When relocating physics code out of `Update()`, keep one-shot input queries (`Input.GetKeyDown`, `Input.GetButtonDown`, `Input.is_action_just_pressed`) in `Update()`/`_process()`, store a boolean flag (or timer buffer), and consume it in `FixedUpdate()`/`_physics_process()`.
- **Non-spatial counters**: Counters such as `index += 1`, `score += points`, or `frameCount += 1` are not movement bugs and should not trigger `MISSING_DELTA_TIME`.
- **Custom accumulators**: When a JS/TS game loop implements a manual fixed-timestep accumulator (`while (acc >= FIXED_DT)`), verify the inner physics call before flagging `MISSING_DELTA_TIME`.
