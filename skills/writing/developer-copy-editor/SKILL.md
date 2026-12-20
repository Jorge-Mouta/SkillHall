---
name: developer-copy-editor
description: Enforce sharp, concrete, anti-slop developer copy across hero messaging, UI labels, empty states, and documentation by stripping filler lexicon, replacing vague promises with measurable engineering facts, enforcing strict heading, CTA, and meta description length ceilings, and blocking placeholder strings. Use when editing landing pages, product UI microcopy, README hero sections, or developer docs for clarity and precision. Do not use for academic manuscript consistency auditing, CSS layout redesign, or legal contract drafting.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "copywriting,developer-docs,anti-slop,microcopy,editing"
  status: "VERIFIED"
---

# developer-copy-editor

Enforce sharp, concrete, anti-slop developer copy across hero messaging, UI
labels, empty states, and technical documentation. Replace hype with verifiable
engineering facts and enforce deterministic character ceilings.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Target directory containing `.html` and `.md` copy (landing pages, UI strings, docs).
- Verified engineering facts available to cite (token counts, dual SHA-256 digests, `pass^3`, zero-dependency claims).
- Length ceilings if overridden (defaults: `<h1>` `<= 70` chars, CTA `<= 28` chars, meta description `120-160` chars).
- Verification runner availability for deterministic copy hygiene scanning.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate `.html` and `.md` files containing developer-facing copy.
- `read_target`: inspect hero headings, CTAs, empty states, meta descriptions, and docs.
- `search_corpus`: locate banned filler lexicon, placeholder strings, and unsubstantiated claims.
- `propose_diff`: prepare tight rewrites grounded in measurable engineering facts.
- `write_artifact`: apply approved copy edits when modification is requested.
- `run_verifier`: execute `scripts/check_copy_hygiene.py` and capture exit status and report output.
- `verify_state`: confirm zero slop hits, zero placeholders, and passing heading/meta length ceilings.
- `emit_report`: deliver the structured developer copy audit and rewrite summary.

Degraded fallback: if a runner cannot execute Python checks, audit files
manually against the rule table, label output `[STATIC-ONLY]`, and print the
exact scanner command.

## Execution Protocol

1. Inventory `.html` and `.md` files in scope via `list_workspace`.
2. Run `run_verifier` with `scripts/check_copy_hygiene.py --target-dir <dir> --format json`
   (use `--dry-run --format json` to preview scanned files first) to surface
   automated blockers.
3. Strip banned filler lexicon (word-boundary, case-insensitive):
   `delve`, `unlock`, `seamless`, `supercharge`, `revolutionize`, `elevate`,
   `game-changing`, `next-generation`, `effortlessly`.
4. Replace vague promises with measurable engineering facts sourced from the
   workspace (for example token counts, dual SHA-256 verification, `pass^3`
   repeatability, or zero-dependency runtime).
5. Enforce strict length ceilings:
   - Headings (`<h1>`): `<= 70` characters (configurable via `--max-h1-chars`)
   - CTA labels: `<= 28` characters, verb-first and concrete
   - Meta descriptions: `120-160` characters (upper bound via `--max-meta-chars`)
6. Remove all placeholder strings (`Lorem ipsum`, `TBD`, `Coming soon`) before
   release; never ship stub text to user-facing pages.
7. Re-run `scripts/check_copy_hygiene.py --target-dir <dir> --format json` via
   `verify_state` and confirm exit code `0` with zero blockers.

## STOP and Escalation Rules

- `STOP` if a requested rewrite relies on fabricated metrics, unverified
  benchmarks, or unsupported performance claims not backed by workspace facts.
- `STOP` if placeholder strings (`Lorem ipsum`, `TBD`, `Coming soon`) remain
  in release-bound HTML or documentation with no approved replacement copy.
- `STOP` if legal disclaimers, license notices, or verbatim quoted error strings
  would be altered by automated tightening.
- `ESCALATE` if brand positioning or product naming conflicts require owner
  sign-off before rewriting primary hero messaging.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Developer copy audit

### Scope and ceilings
- Target directory, file count, `--max-h1-chars`, `--max-meta-chars`, CTA ceiling (`28`)

### Findings and rewrites
| ID | Rule | File:Line | Before | After / Action |
|---|---|---|---|---|

### Verification evidence
- Command: `scripts/check_copy_hygiene.py --target-dir <dir> --format json` and raw exit code/summary, or `[STATIC-ONLY]`

### Escalations and risks
- `[ESCALATE]`, `STOP`, or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If Python execution is unavailable, inspect `.html` and `.md` files directly
  for banned lexicon, placeholders, and length ceilings, marking results `[STATIC-ONLY]`.
- If a prior session compacts mid-edit, perform post-compaction disk
  re-anchoring: re-list target files, re-read modified headings and meta tags
  from disk, and re-run `scripts/check_copy_hygiene.py --dry-run --format json`
  before reporting final status.
- If compact table rendering fails on a small tier, emit tagged lines:
  `COPY: <id> | RULE: <rule> | LOC: <file:line> | ACTION: <action>`

## Promotion Gate

`[UNVALIDATED-DRAFT]` may not be removed until all of the following hold:

- static lint passes with 0 blockers
- trigger suite meets Gate 2 cardinality and 0.90 validation thresholds
- at least 3 repeat runs pass on deterministic graders
- at least 2 held-out fixtures and 1 regression fixture pass
- zero `[BLOCKER-STATIC]`, `[BLOCKER-PORTABILITY]`, `[BLOCKER-SECURITY]`, or
  `[BLOCKER-DRIFT]` findings

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
