---
name: dev-monetization-architect
description: Architect and deterministically verify zero-CLS, disclosure-labeled sponsor and ethical-ad placement slots for developer tools and static catalogs while preserving strict neutrality from verification badges and rankings. Use when configuring monetization manifests, CSS layout reservations, fallback copy, or tracker-gating checks for static developer sites. Do not use for open-source revenue strategy, pricing tier modeling, legal contracts, or general CSS theming.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "monetization,sponsors,ethical-ads,cls,neutrality,slots"
  status: "VERIFIED"
---

# dev-monetization-architect

Architect and verify zero-CLS, clearly labeled sponsor and ethical-ad slots
for static developer catalogs and documentation sites. Enforce strict isolation
between paid placements, verification badges, rankings, and disabled tracking
scripts.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Monetization manifest path (default: `spec/monetization.json`).
- Static site output directory containing stylesheets and markup (default: `site`).
- Enabled stage flags (`sponsor_direct`, `ethical_ads`) and approved disclosure
  labels (`Sponsored` or `Sponsor`).
- Fixed height (`reserved_height_px`) or `aspect_ratio` geometry and static
  fallback copy per slot.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate monetization specs, stylesheets, HTML pages, and scripts.
- `read_target`: inspect `spec/monetization.json`, `site/styles.css`, and `site/index.html`.
- `search_corpus`: locate sponsor slot classes, verification badge classes, and external script tags.
- `propose_diff`: propose minimal diffs for missing reservations, disclosures, or script gates.
- `write_artifact`: emit validated slot specs, fallback copy, or remediation patches.
- `run_verifier`: execute `scripts/verify_monetization_slots.py` and capture raw output and exit status.
- `verify_state`: confirm zero CLS reservation gaps, zero badge/rank overlap, and zero disabled trackers.
- `emit_report`: deliver the structured slot compliance report.

## Execution Protocol

1. Enumerate the manifest, stylesheet, and HTML entrypoints via `list_workspace`.
2. Inspect `spec/monetization.json` via `read_target` to verify stage flags
   (`sponsor_direct`, `ethical_ads`), boolean `enabled` states,
   `allow_third_party_scripts`, disclosure labels (`Sponsored` or `Sponsor`),
   geometry (`reserved_height_px` or `aspect_ratio`), and non-empty
   `fallback_copy`.
3. Inspect `site/styles.css` via `search_corpus` and confirm every declared slot
   class reserves layout space using `height`, `min-height`, or `aspect-ratio`
   to prevent cumulative layout shift (CLS).
4. Inspect `site/index.html` via `search_corpus` to verify:
   - zero disallowed external ad or tracker scripts (`googlesyndication`,
     `doubleclick`, `googletagmanager`),
   - zero `ethicalads.io` script references while `ethical_ads` is disabled,
   - explicit `Sponsored` or `Sponsor` disclosure for enabled placements.
5. Verify strict neutrality boundaries: slot classes and containers must never
   share elements or CSS selector blocks with Gate 7 verification badge or
   ranking classes (`verified`, `status-pill`, `gate7`).
6. Execute `run_verifier` using:
   - `python scripts/verify_monetization_slots.py --config spec/monetization.json --site-dir site --format json`
   - or preview checks before a config exists with:
     `python scripts/verify_monetization_slots.py --dry-run --format json`
7. Emit minimal remediation diffs via `propose_diff` or validated artifacts via
   `write_artifact`, confirm state via `verify_state`, and finish with
   `emit_report`.

## STOP and Escalation Rules

- `STOP` if any monetization slot shares an element, selector, or visual badge
  with Gate 7 verification indicators or rankings (`verified`, `status-pill`,
  `gate7`).
- `STOP` if any declared slot lacks fixed height (`height` / `min-height`) or
  `aspect-ratio` CLS reservation in both config and CSS.
- `STOP` if any slot omits an approved disclosure label (`Sponsored` or
  `Sponsor`).
- `STOP` if external tracking or ad scripts load while the stage is disabled or
  `allow_third_party_scripts` is `false`.
- `ESCALATE` if enabling paid third-party scripts or changing neutrality
  separation requires policy approval.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Monetization slot verification report

### Surface and config state
- Config: <path or missing> | Site dir: <path> | Stages: <sponsor_direct/ethical_ads>

### Slot compliance matrix
| Check | Stage / Target | Status | Evidence |
|---|---|---|---|

### Verification evidence
- Command and raw exit status, or `[STATIC-ONLY]`

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If `spec/monetization.json` does not exist yet, run
  `scripts/verify_monetization_slots.py --dry-run --format text` to print the
  planned check suite and exit cleanly without fabricating pass results.
- If the verifier cannot execute in the current session, apply manual checks
  against the manifest, stylesheet, and HTML, label findings `[STATIC-ONLY]`,
  and emit exact CLI commands for offline confirmation.
- Post-compaction disk re-anchoring: after context summarization or session
  resumption, re-inspect `spec/monetization.json`, `site/styles.css`, and
  `site/index.html` from disk via `read_target` before issuing pass/fail claims;
  never rely on summarized slot states or cached verifier output.
- If table formatting degrades on a compact tier, emit tagged lines:
  `CHECK: <name> | TARGET: <ref> | STATUS: <state> | EVIDENCE: <ref>`

## Promotion Gate

`[UNVALIDATED-DRAFT]` may not be removed until all of the following hold:

- static lint passes with 0 blockers and 0 warnings
- trigger suite meets Gate 2 cardinality and 0.90 validation thresholds
- bundled verifier compiles cleanly and passes `--dry-run`
- at least 3 repeat runs pass on deterministic graders
- at least 2 held-out fixtures and 1 regression fixture pass
- zero `[BLOCKER-STATIC]`, `[BLOCKER-PORTABILITY]`, `[BLOCKER-SECURITY]`, or
  `[BLOCKER-DRIFT]` findings

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/badge-rank-mixing.md`
- `fixtures/missing-cls-reservation.md`
- `fixtures/unapproved-tracker-script.md`
- `fixtures/expected.json`
