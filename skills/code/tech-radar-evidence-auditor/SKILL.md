---
name: tech-radar-evidence-auditor
description: "Audits internal engineering technology radar placements (Adopt, Trial, Assess, Hold) for stale evidence, missing trial records, and unverified hearsay Use when an engineering organization maintains a technology radar or approved-library list and needs to verify that each placement is backed by current evidence Do not use for writing a single Architecture Decision Record (route to code/architecture-decision-writer), benchmarking commercial vendor pricing, or performing a general software security scan."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "tech-radar,evidence-freshness,adopt-trial-hold,architecture-governance,engineering-portfolio"
  status: "VERIFIED"
---

# Tech Radar Evidence Auditor

Technology radars decay silently: yesterday's Trial becomes de facto Adopt, and Hold items never get revisited after new releases. Audit placements against dated evidence rather than folklore. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Current radar entries with technology name, current ring (Adopt / Trial / Assess / Hold), and entry date
- Linked ADRs, spike reports, benchmark results, incident notes, or production usage metrics for each entry
- Ring policy definitions (what evidence is required for each ring at your org)
- Current version pins used in production and freshness window policy (e.g., max 12 months for Trial)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to find linked ADRs, trial branches, or incident tickets referenced in radar notes.
- - `check_ref` to verify cited versions, dates, and team owners actually exist in linked records.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Load the organization's ring-evidence policy first (what Adopt/Trial/Assess/Hold mean locally — do not impose generic definitions when house policy differs); if policy missing, state default policy assumptions tagged [ASSUMED].
2. For each radar entry, locate cited evidence and record its date, technology version tested, harness/environment, and sample or production scope — entries citing 'we tried it once' with no linked artifact get EVIDENCE_MISSING.
3. Check freshness against policy window: flag Trial entries older than freshness window (e.g., >12 months old) without a re-validation note as STALE_TRIAL, and Hold entries whose cited blocker was fixed in a newer upstream version (verify version in release notes) as STALE_HOLD_CANDIDATE.
4. Audit ring-vs-evidence mismatch: Adopt entries without production usage evidence or sign-off from owning team -> RING_OVERREACH; Hold entries with widespread unsanctioned production usage -> POLICY_REALITY_GAP (governance out of sync with codebase).
5. Distinguish single-project spike success from organization-wide fit: check whether evidence came from one team's toy prototype (`n=1` team, low traffic) versus multi-team production (`teams` count, traffic scale stated) before supporting Adopt.
6. Assign recommended action per entry (`KEEP`, `REFRESH_EVIDENCE`, `MOVE_TO_TRIAL`, `MOVE_TO_HOLD_REVIEW`, `ESCALATE_GOVERNANCE_GAP`) with exact missing artifact to produce and named owner team.
7. Summarize portfolio drift: count stale entries by ring and identify technologies blocking upgrades because Hold rationale is outdated.

## STOP and escalation
- STOP before changing official technology policy or removing tools from production — radar entries are recommendations to governance owners.
- Never invent benchmark numbers or production adoption counts for missing links; mark linked artifacts [SOURCE-MISSING] and placement evidence [UNRESOLVED].
- Do not rely on external hype or vendor marketing to override internal negative production incidents without primary incident review.
- ESCALATE to architecture review board when Policy Reality Gap shows security/billing-critical technology widely used in production against Hold status.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Radar evidence audit table (technology, ring, evidence date, version tested, evidence tier, finding tag)
- Recommended placement review actions (`KEEP`, `REFRESH_EVIDENCE`, `MOVE_TO_TRIAL`, `MOVE_TO_HOLD_REVIEW`, `ESCALATE_GOVERNANCE_GAP`) with rationale
- Missing-artifact worklist (spike repro commands, benchmark data, ADR owner sign-off) with owner teams
- Portfolio summary counts by finding type (STALE_TRIAL, STALE_HOLD_CANDIDATE, RING_OVERREACH, POLICY_REALITY_GAP)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If production usage metrics are inaccessible, use repository dependency manifests and CODEOWNERS/team manifests as proxy and label production deployment unverified [UNRESOLVED].
- When linked ADRs are superseded by newer ADRs, follow supersession chain to latest accepted ADR and note superseded rationale.
- If freshness window policy is unstated, apply a clearly labeled default of 12 months for Trial and 24 months for Assess marked [ASSUMED].
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
