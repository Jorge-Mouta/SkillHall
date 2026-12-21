---
name: dynamic-host-dom-adapter
description: "Recover injected browser UI after a host SPA rebuild removes selectors or repeatedly replaces DOM nodes. Use when collecting live structural evidence, excluding lookalike controls, adapting selectors and ensuring idempotent injection through rerender or virtualization. Do not use for greenfield UI design, scraping when a supported API suffices, manifest permission audits, or unauthorized host automation."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "dom,spa,content-script,selectors,idempotence"
  status: "VERIFIED"
---

# Dynamic host DOM adapter

Layer 1 contract and deterministic fixture verification. Empirical Gate 7 is separate.

## Inputs and capability contract

- Expected host control/action, current and failing selectors, owned UI marker, target record identity, authorized sample pages and observations.
- `read_target`: inspect injection and reconciliation paths; `observe_state`: collect bounded DOM structure and node counts; `propose_diff`: update selectors/reconciliation; `run_verifier`: check synthetic and observed snapshots; `verify_state`: rerun after DOM churn; `emit_report`: report evidence and limits.

## Procedure

1. Reproduce the failure on the authorized host. Count target records and old matches, capture only necessary sanitized header/role/attribute structure, and compare the intended native action with lookalikes. Load `references/structural-selector-rules.md`.
2. Select stable app-provided hooks when still available, then a constrained structural fallback relative to the owning record: role, popup semantics, stable anchors and document order. Explicitly exclude decoys based on observed evidence. Verify uniqueness and ownership, including nested records. On ambiguity, skip injection rather than activating the wrong control.
3. Reconcile from current DOM state. Use an owned marker scoped to stable record identity, adopt a surviving container only if it belongs to that record, deduplicate extra owned containers, and rebind stale targets after replacements. Observe bounded mutation batches; handle recycling and removal, disconnect on teardown, and avoid unbounded whole-page sweeps or repeated event registration.
4. Record snapshots before/after rerender and recycle; do not capture real user content unless authorized. The checker accepts `snapshots`, each with `records` containing `id`, `candidates` (IDs with `owner`), `expected_target` established independently or null if ambiguous, `decoys`, `selected_target`, `containers` (IDs with `owner`) and `retained_container` if adoption is expected. Run `scripts/audit_dom_adapters.py --input <path> --format json` against sanitized observations. This verifies recorded invariants, not live selector code.
5. Exercise the real supported host in an authorized test session: native action match, one owned container per intended record, replacement churn, nested records, recycle and teardown; no unintended activation or data exposure. Keep synthetic tests independent of implementation selectors.

## STOP / escalation

- No live structure or independent intended-action evidence: `[ESCALATE]` and request minimal sanitized observations. Do not guess selectors.
- An ambiguous, decoy or cross-record target must be skipped. Duplicate owned controls, leaked listeners or wrong-action activation block readiness until fixed and re-tested.
- Never circumvent host access restrictions or supported API policies.

## Output contract

- Evidence: record counts, old and new match behavior, independently confirmed targets and exclusions.
- Minimal selector/reconciliation changes, lifecycle constraints and tests for churn, nested records and ambiguity.
- Static snapshot verifier result, actual browser evidence or `UNVERIFIED`, remaining defects and decision.

## Degraded-mode fallback

Without live DOM access, use sanitized supplied snapshots and explicitly mark actual browser compatibility unverified. After context loss re-read the implementation and current evidence before judging state.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/dom-cases.json`
