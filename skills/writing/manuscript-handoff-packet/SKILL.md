---
name: manuscript-handoff-packet
description: Use this skill to compile and verify compaction-proof session handoff packets for long-form technical manuscripts, pinning exact file SHA-256 checksums, active doctrine IDs, open sweep items, locked/untouched files, and the next atomic task. Trigger at session boundaries or before context compaction so the next worker resumes accurately without re-reading the whole corpus. Do not use for writing sweep records, editing prose, or repairing corrupted files.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "manuscript,handoff,sha256,compaction,session-state,verification"
  status: "VERIFIED"
---

# manuscript-handoff-packet

Prevent context-compaction drift and cross-session amnesia by writing and verifying a compact, hash-pinned session handoff packet.

## Inputs Expected

- Active workspace root and list of files touched or referenced in the current session (`read_target`).
- Active `doctrine-register` IDs and open `sweep-record` IDs (`search_corpus`).

## Abstract Capability Contract

- `read_target`: inspect the current handoff packet and modified manuscript files.
- `search_corpus`: gather open sweep IDs and active doctrine IDs relevant to the next task.
- `run_verifier`: execute `scripts/verify_handoff_packet.py` to confirm every referenced path exists and every SHA-256 checksum matches disk.
- `verify_state`: assert zero hash mismatches and zero missing paths before ending or resuming a session.
- `emit_report`: emit the canonical handoff packet and verification receipt.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of resuming blindly when:

1. **Stale checksum mismatch**: A file's on-disk SHA-256 differs from the handoff packet's recorded hash (`[STALE-HANDOFF]`); re-read the changed file before acting.
2. **Missing artifact**: Any file listed under `Touched Files` or `Active Context` does not exist on disk (`[MISSING-ARTIFACT]`).
3. **Vague next task**: A handoff packet whose `Next Atomic Task` lacks a concrete target file and exit condition is invalid (`[AMBIGUOUS-NEXT-STEP]`).

## Execution Protocol

1. Load `references/handoff-contract.md` for packet structure and budget ceilings (keep handoffs under 120 lines).
2. Compute exact SHA-256 checksums of all touched/load-bearing files and list:
   - `## Session State` (ISO timestamp, goal, current phase)
   - `## Pinned Files` (`path | sha256 | role`)
   - `## Active Doctrine & Open Sweeps` (exact `DR-NNN` and `SWEEP-NNN` IDs)
   - `## Do Not Touch / Invariants` (locked files or preservation anchors)
   - `## Next Atomic Task` (single file/scope + exact verification command)
3. Run `python scripts/verify_handoff_packet.py <HANDOFF.md> --root <workspace> --format json` via `run_verifier`.

## Degraded-Mode Fallbacks

- **No local script execution:** Record exact file paths, byte sizes, and line counts in place of SHA-256, print `python scripts/verify_handoff_packet.py <HANDOFF.md> --root <workspace> --format json`, and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Emit one-line records: `PIN: <path> <sha256> | NEXT: <file> <task>`.

## Output Contract

```markdown
# Manuscript Handoff Packet

## Session State
- **Date:** YYYY-MM-DD
- **Phase:** `<phase>`

## Pinned Files
| Path | SHA-256 | Role |
| :--- | :--- | :--- |

## Active Doctrine & Open Sweeps
- Doctrine: `DR-001`, ...
- Open Sweeps: `SWEEP-015`, ...

## Do Not Touch / Invariants
- ...

## Next Atomic Task
- Target: `<path>` | Action: `<single step>` | Exit check: `<verifier>`
```

## Gotchas

- Never paste full chapter prose into a handoff packet; pin paths, IDs, and SHA-256 hashes so context stays lean.
