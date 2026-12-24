---
name: threat-intel-triangulator
description: "Triangulates public threat-intelligence reports and actor-attribution claims across independent sources, separating shared-indicator overlap from circular vendor echo and stale IOCs Use when you have multiple threat reports, advisories, or vendor blogs making overlapping claims about a campaign, actor, or indicator and need a calibrated synthesis for defenders Do not use for building system threat models for architecture (route to security/threat-model-facilitator), executing offensive reconnaissance, checking single-PDF internal prose consistency, or operational incident containment."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "threat-intelligence,attribution-confidence,ioc-triage,source-echoes,defensive-research"
  status: "VERIFIED"
---

# Threat Intel Triangulator

Threat intelligence is full of shared victim lists, recycled hashes, and vendors citing each other's attribution guesses. Distinguish independent primary observation from shared telemetry and downgrade attribution language to match evidence. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Threat reports/advisories with titles, publishers, publication dates, and URLs (vendor blogs, CISA/joint advisories, incident disclosures)
- Shared IOCs (hashes, domains, IPs), malware family names, campaign labels, and attributed actor names
- Reported incident timelines, victim counts, and TTP lists
- Confidence wording used by original publishers (e.g., 'assess with moderate confidence')

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to cross-match SHA-256 hashes, domains, victim names, and timestamps across reports.
- - `check_ref` to trace whether vendors cite each other's blogs or share one upstream incident.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Inventory sources by independence tier: Primary incident victim disclosure / law-enforcement advisory with case data vs Vendor with first-party telemetry vs Vendor citing another vendor's public report vs Aggregator/news summary.
2. Build Echo & Origin Graph: link reports citing the same upstream vendor blog, incident victim, or shared sandbox submission — count reports sharing one unconfirmed origin as ONE echo cluster for attribution purposes.
3. Separate Indicator Reuse from Actor Identity: shared infrastructure/IP or malware family family-string overlap proves tooling/infrastructure overlap at best, NOT actor identity (commodity malware or shared hosting/VPS reused by multiple groups -> tag `INFRASTRUCTURE_OVERLAP_ONLY`).
4. Cross-check time periods on IOCs: an IP seen as C2 in 2022 may belong to a different tenant in 2025 (shared hosting/ISP dynamic IP) — flag IOCs older than 90 days or without first-seen/last-seen window for defensive blocklists as `IOC_DECAY_RISK`.
5. Reconcile timeline and victim-count claims using contradiction classes (`DIRECT_CONTRADICTION`, `TIME_PERIOD_MISMATCH`, `DEFINITION_MISMATCH`, `UNRESOLVED_DISCREPANCY`): preserve exact numbers and dates side by side instead of averaging victim counts.
6. Calibrate actor attribution verdict using source consensus wording: preserve publisher hedges (`low/moderate/high confidence` or `suspected`) and never upgrade 'possible overlap with group X' into 'Group X carried out attack' — assign synthesis confidence `SUPPORTED_CONSENSUS` / `SINGLE_SOURCE_CLAIM` / `CONTESTED` / `UNRESOLVED`.
7. Produce defensive action guidance safe for defenders: high-confidence IOCs with fresh last-seen windows for threat-hunting queries (hunt before block), TTP-based detection ideas (behavior over brittle hashes), and escalation note to IR team for active compromise.

## STOP and escalation
- STOP before recommending automatic blocking of shared infrastructure IPs, CDNs, cloud provider ranges, or residential IPs without checking false-positive blast radius — tag `BLOCK_BLAST_RADIUS_HIGH`.
- Never fabricate IOCs, hashes, domains, actor aliases, or report URLs; mark missing first/last-seen dates [UNRESOLVED].
- Do not provide operational attack guidance, target lists, or exploit instructions — strictly defensive synthesis.
- ESCALATE immediately to incident response owner (`[ESCALATE]`) if reports match active compromise indicators in user's own network logs.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Source & Independence Table (source, publisher, date, origin tier, upstream echo links)
- Claim Reconciliation Matrix (claim/IOC, Source A value+date, Source B value+date, classification, status tag)
- Calibrated Attribution Summary (preserved confidence wording, `SUPPORTED_CONSENSUS` / `SINGLE_SOURCE_CLAIM` / `CONTESTED` / `UNRESOLVED` tags)
- Defensive Hunting Recommendations (hunt-before-block guidance, IOC decay flags, TTP focus areas) and escalation items
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- When full reports are behind vendor paywalls and only blog summaries exist, tag claims `SECONDARY-ONLY` and cap attribution confidence below publisher original.
- If IOC timestamps (first-seen/last-seen) are missing, assume decay risk unknown and mark IOCs unsuitable for auto-block until dated telemetry confirmed.
- For large report bundles, reconcile one claim dimension per pass (timeline, victims, IOCs, attribution) and maintain a cumulative source-locator ledger on disk.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
