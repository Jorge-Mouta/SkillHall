---
name: valid-multiline-skill
description: >
  Use this skill to verify internal cross-references across a long-form philosophical manuscript.
  Trigger when checking chapter callbacks, section anchors, or self-quotes.
  Do not use for external academic bibliography formatting.
license: MIT
metadata:
  version: "1.0.0"
  notes: |
    Multiline metadata note
    preserving line breaks.
---

# valid-multiline-skill

Verify internal references deterministically.

## STOP Rules

STOP and emit `[ESCALATE]` if the target chapter file is missing.

## Protocol

1. Load `references/rules.md`.
2. Run `python scripts/check_refs.py --strict` via `run_verifier`.

## Degraded-Mode Fallbacks

If `run_verifier` is unavailable, inspect references sequentially and emit plain tagged lines.

## Output Contract

Emit `PASS` or `FAIL` with broken reference line numbers.
