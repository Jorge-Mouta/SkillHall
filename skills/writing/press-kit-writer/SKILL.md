---
name: press-kit-writer
description: "Use when drafting a factual product or company press kit from approved inputs: boilerplate, fact sheet, spokesperson details, proofs, image-rights notes, Q&A, and embargo status. Do not use for media outreach, pitching, press-release distribution, or inventing quotes and metrics; it prepares review-ready source material only."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "press-kit,product-comms,fact-sheet,boilerplate,media-assets"
  status: "VERIFIED"
---

# Press Kit Writer

Draft a review-ready, source-traceable press kit without media outreach. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Approved company and product facts, dates, metrics, and sources
- Spokesperson names, titles, and approved bio or quote status
- Image and logo asset list with usage rights and credit requirements
- Embargo or release timing and any legal or compliance constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory supplied facts and mark each as approved, placeholder, or unverified; do not fill gaps with invented numbers, quotes, or customer names.
2. Draft a one-paragraph boilerplate, then a scannable fact sheet using only approved details and dates with internal source notes.
3. Add the spokesperson section with approved title and bio; if no approved quote exists, insert 'quote pending approval' rather than fabricating one.
4. List proof points and customer references only when permission and source are supplied; note what still needs verification.
5. Record image and logo rights, credit line, allowed uses, and restrictions in a table; flag missing rights.
6. Draft five to seven Q&A covering product, audience, availability, pricing or security only if approved, and likely tough questions; mark unverified answers.
7. Set embargo or release status clearly and verify all names, dates, and claims against supplied inputs; flag legal or PR review needs.

## STOP and escalation

- If approved facts or quotes are missing, deliver a provisional draft with explicit placeholders and a gap list rather than blocking.
- Stop if asked to fabricate metrics or quotes, guarantee coverage, or contact or email media; decline that part and keep drafting.
- If image rights or embargo are unclear, mark them pending review rather than assuming approval.

## Output contract

- Boilerplate, fact sheet, spokesperson bio, proof points, image-rights table, Q&A, and embargo status
- Placeholders and 'needs approval' labels wherever evidence is missing
- Source and claim traceability notes for the reviewer
- Clear out-of-scope note that no media were contacted

## Degraded-mode fallback

- Use a provisional kit with bracketed placeholders and a source-gap checklist.
- If facts conflict, show the conflict and request an authoritative source rather than choosing silently.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
