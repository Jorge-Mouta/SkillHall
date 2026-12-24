---
name: project-license-advisor
description: "Maps owner usage constraints to standard SPDX or source-available licenses, documents trade-offs, and audits license parity across repository files, manifests, store listings, and release assets Use when selecting or revising a project software license from explicit operational constraints such as commercial use, modification and forking, redistribution or selling, patent needs, or source-available expectations, or auditing license wording parity across LICENSE, README, package manifests, store listings, and downloadable release assets Do not use for filing or litigating legal advice, auditing third-party dependency license conflicts (route to code/dependency-risk-reviewer), triaging SaaS or vendor contracts (route to research/contract-clause-triager), designing monetization or sponsorship strategy (route to research/oss-monetization-strategist), or approving redistribution without owner authority."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "license-selection,source-available,spdx,license-parity,release-compliance"
  status: "VERIFIED"
---

# Project License Advisor

Turn owner constraints into an explicit decision matrix, recommend a standard license rather than improvised custom wording, and treat every public surface and released asset as a parity target with its own status. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Owner constraints on commercial use, modification, forking, redistribution, selling, patent grant, and open-source expectations
- Current LICENSE file, README license line, package manifests, store listings, and release asset contents
- Project type and distribution surfaces such as repository, package registry, browser extension store, and direct downloads
- Any proposed custom license text or previous license history

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `compare_licenses` to map owner constraints against standard SPDX and source-available options in a decision matrix.
- - `audit_surfaces` to check license wording and identifiers across repository files, manifests, listings, and release assets.
- - `write_artifact` to write the license recommendation memo and parity audit report when an output path is supplied.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Capture the Owner Constraint Matrix verbatim: commercial use by others, modification, public forks, redistribution, selling, patent grant, internal-only versus public, source-available versus OSI open source, and any explicit custom wording; mark missing constraints `[UNRESOLVED]` and ask before recommending.
2. Map Constraints to Standard Options: compare candidates by SPDX identifier, OSI status, modification and derivative permission, commercial-use permission, redistribution and sale permission, patent grant, and notice obligations; reject ambiguous custom licenses as `AMBIGUOUS_CUSTOM_LICENSE` and replace with a standard option that matches intent.
3. Distinguish Source-Available Traps: PolyForm Strict forbids modification and derivatives so it conflicts with public forking; PolyForm Noncommercial allows modification and forking only for noncommercial purposes and is not OSI open source; BSL 1.1 restricts production use until its change date unless an additional use grant applies; Commons Clause adds a no-selling restriction to a base license and is not OSI open source; MIT and Apache-2.0 allow commercial use and selling, with Apache-2.0 adding an express patent grant.
4. Recommend with Trade-offs: present two or three candidates with exact SPDX identifiers, what each allows and forbids, the decisive constraint, and obligations such as attribution, NOTICE files, license inclusion in distributions, and trademark limits; state that this is a documented product decision and not legal advice.
5. Audit Multi-Surface Parity: check the LICENSE identifier and text, README license line, every package manifest license field, store listing copy, and each downloadable release asset bundled LICENSE; tag every surface `PASS`, `STALE`, or `MISSING` with observed text and expected text.
6. Produce a Correction Plan: order fixes from the LICENSE source of truth outward to README, manifests, listings, then a new release asset built from the corrected commit; never edit a published release asset in place; flag owner confirmation before changing the chosen license.
7. Record Final Decision and Receipt: chosen license, constraint-to-license mapping table, parity table with statuses, open `[UNRESOLVED]` items, and correction steps with a release version bump when published assets are stale.

## STOP and escalation
- STOP and emit `[ESCALATE]` when owner constraints are contradictory (for example forbidding derivatives while requiring public forks) or when a custom license text is ambiguous; mark `AMBIGUOUS_CUSTOM_LICENSE` and require an explicit owner decision.
- Never present this output as legal advice or approve redistribution on the owner behalf.
- Never edit or replace LICENSE wording on a published release asset in place; require a new release built from the corrected commit.
- STOP before changing the chosen license when the owner has not explicitly confirmed the trade-off.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Owner Constraint Matrix with `[UNRESOLVED]` markers where intent is missing
- License Option Comparison table (SPDX identifier, OSI status, modification and forking, commercial use, selling, patent grant, obligations)
- Recommendation with decisive trade-offs and explicit not-legal-advice statement
- Multi-Surface Parity Audit table (surface, observed text, expected text, `PASS` / `STALE` / `MISSING`)
- Correction Plan with owner confirmation gate and new-release requirement for stale assets
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the owner supplies only a marketing phrase instead of explicit constraints, translate it into candidate constraints and mark each `[UNRESOLVED]` until confirmed.
- If the full license text is not supplied, compare using SPDX identifiers and note that exact text was not verified.
- If a repository has no LICENSE file, report `MISSING` on that surface and recommend adding the chosen standard text rather than inventing wording.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
