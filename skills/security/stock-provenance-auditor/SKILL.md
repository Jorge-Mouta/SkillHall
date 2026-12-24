---
name: stock-provenance-auditor
description: "Audits creative asset manifests (stock images, fonts, music loops, brushes, 3D models) for source provenance, license-tier scope, and attribution evidence Use when you have a manifest of third-party creative assets used in a campaign, template, game, or print run and want to verify sources, license fields, and attribution gaps Do not use for auditing software package lockfiles or binaries (route to security/dependency-provenance-reviewer or code/dependency-risk-reviewer), providing legal advice on copyright infringement, or judging artistic quality."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "asset-provenance,stock-licenses,font-licensing,creative-supply-chain,manifest-audit"
  status: "VERIFIED"
---

# Stock Provenance Auditor

Creative files carry hidden supply chains just like code dependencies. Reconcile where each asset came from, which license tier was purchased, and how it is being embedded or redistributed. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Asset manifest CSV/JSON with filenames, asset types, vendor/source URLs, and purchase invoice or order IDs
- Supplied license summaries or license certificates (seat counts, allowed media, redistribution terms)
- Where each asset is embedded (print run size, streaming video, template resale, game build, SaaS UI)
- Required attribution/credit strings and placement notes

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to match each asset filename and hash/provenance ID across license invoices and credit blocks.
- - `check_ref` to cross-check license tier fields (seats, print run, broadcast, redistribution) against actual deployment.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Normalize manifest rows into one ledger per unique asset with asset ID, type (font/image/audio/model/brush), source URL or vendor name, and download/order receipt ID.
2. Classify provenance strength per asset: TIER_A_VERIFIED (direct vendor order/receipt + license text on file), TIER_B_PARTIAL (source URL known, license tier unstated), or TIER_C_UNKNOWN (rehosted file, screenshot, ripped audio, or missing URL).
3. Check license-field alignment against supplied license terms: seat count vs number of machines using a font/brush, print run cap vs planned units, editorial-only restriction vs commercial/ad use, and redistribution/template inclusion.
4. Flag embedded font or raw-file redistribution in client deliverables and source-file handoffs as REDISTRIBUTION_RISK when license text restricts raw asset sharing.
5. Check mandatory attribution fields: credit string verbatim from supplied license, required link placement, and share-alike notices where stated in the supplied license summary.
6. Group remediation by effort: obtain missing invoice/license file, upgrade tier, replace asset with proven-clean source, or add credit line; never fabricate license IDs or download links.
7. Deliver a clean/handoff-ready release gate summary listing exact counts per tier and the top blockers that prevent publication sign-off.

## STOP and escalation
- STOP before giving legal rulings on infringement, fair use, or license enforceability; label outputs operational compliance checks for legal review.
- STOP if asked to invent purchase receipts, fabricate license URLs, or download assets from unauthorized mirrors; refuse and mark TIER_C_UNKNOWN.
- Do not mark an asset TIER_A_VERIFIED without a matching receipt/invoice ID and supplied license terms on file.
- ESCALATE to legal/procurement when licensed print runs or broadcast scopes are exceeded or raw asset redistribution is suspected.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Asset provenance ledger with asset ID, provenance tier (TIER_A_VERIFIED / TIER_B_PARTIAL / TIER_C_UNKNOWN), and source reference
- License-scope mismatch table (seats, print run, editorial-only, redistribution, attribution)
- Missing-evidence and credit-remediation worklist ordered by release impact
- Release gate summary counts and owner handoff (procurement / legal / art producer)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If license terms are behind a login or not supplied, tag license-tier fields [SOURCE-MISSING] and cap verdict at TIER_B_PARTIAL.
- If manifest URLs are shortened or redirected, record them verbatim and mark final vendor domain [UNRESOLVED] rather than guessing the vendor.
- If print quantities or seat counts are missing from the campaign brief, mark those scope checks pending rather than assuming compliance.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
