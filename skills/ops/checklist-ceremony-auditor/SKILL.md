---
name: checklist-ceremony-auditor
description: "Audits team checklists, release gates, and review rituals for low-signal ceremony steps, separating non-negotiable safety gates from redundant habits Use when a team complains its release checklist or review ritual has bloated to dozens of steps that people tick off mechanically without catching defects Do not use for automating checklist workflows in CI YAML directly, evaluating sprint velocity or firing staff, or judging legal compliance mandates."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "checklist-audit,ceremony-reduction,signal-to-noise,process-deletion-test,release-rituals"
  status: "VERIFIED"
---

# Checklist Ceremony Auditor

Apply the Gate 0 deletion test to human process: if removing a checklist step never catches anything and nothing breaks, it's ceremony. Keep hard safety gates — especially automate the mechanical ones. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Current checklist items verbatim with checkbox labels and any written descriptions
- Step context: who performs each step, average time spent, and whether manual or tool-checked
- Historical evidence (if available): defects caught by each step in last N releases/incidents, override rates
- Non-negotiable external constraints (regulatory sign-offs, security/compliance mandatory controls, contractual obligations)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to find overlapping steps within one checklist or between linked checklists (PR template vs release runbook vs QA sheet).
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Number all steps (`S01`..`Sn`) and classify by control nature: Hard Safety/Compliance Gate (prevents data loss, security breach, legal breach — protected even if rarely triggered, like fire extinguishers!), Defect-Catching Verification (catches concrete product defects), Coordination/Communication Sync (informs humans — valuable only if reaches right decision-maker), or Ritual/Ceremony (performed by habit with no decision or observable effect).
2. Apply three tests to each non-mandatory step: (1) **Counterfactual Catch Test** — 'Has this step caught a real issue in available evidence, and would its absence plausibly let that defect ship?' (use historical evidence counts when supplied — never invent catch rates!); (2) **Mechanical Substitute Test** — is this purely deterministic checking (grep, version string, checksum, schema format, test pass/fail)? If yes, flag `AUTOMATE_NOT_PERSONAL` — do NOT delete the check, move it into an automated CI/lint script so humans stop ticking boxes for machines' jobs; (3) **Signal Read Test** — does anyone read/use the artifact produced (e.g., weekly status paragraph nobody opens, screenshot attached to ticket nobody views)? Flag `ZERO_CONSUMER_ARTIFACT` if consumer evidence absent or zero.
3. Detect redundancy within and across linked checklists via `search_corpus`: flag near-duplicate steps checking same condition (`S03 verify build passes` in PR template AND `S11 confirm build green` in release sheet) -> `REDUNDANT_CHECK` group with canonical surviving owner step and scope note (only deduplicate if checks run on the SAME commit SHA — release candidate differs from earlier PR commit! State SHA-sameness condition explicitly: dedupe only when verified on identical commit artifact).
4. Respect external/mandatory gates strictly: never propose deleting legally required sign-offs, safety-critical backups, or security gates because historical 'catch count = 0' — tag `MANDATORY_PROTECTED` and note their value is preventing low-frequency/high-severity catastrophes (note: automate evidence collection around them to reduce human clerical burden instead!).
5. Classify disposition per step with reason: `KEEP_MANUAL` (irreducible human judgment: UX feel, threat-model reasoning, architecture tradeoff review), `KEEP_PROTECTION` (rare-trigger high-blast safety gate), `AUTOMATE_TO_CI` (mechanical checks humans shouldn't eyeball), `MERGE_DEDUP` (redundant on same SHA), `DEFER_OR_DROP_CANDIDATE` (low-signal ritual — requires owner sign-off and sunset trial rather than unilateral silent deletion).
6. Design safe Sunset Trial for `DEFER_OR_DROP_CANDIDATE` steps: run 4–6 release cycles (propose default `[ASSUMED]` 6 cycles for team confirmation) with step moved to optional/observation appendix tracking any defect that would have been caught; only permanently retire if zero catches/escapes AND no external mandate violated — never drop silently overnight.
7. Output Before/After effort summary using supplied minutes per step (compute minutes saved per release explicitly from supplied durations, or mark time savings `[UNRESOLVED]` when durations absent — do not invent minutes).

## STOP and escalation
- STOP before deleting `MANDATORY_PROTECTED` legal, security, backup, or safety gates — route any change to protected controls through compliance/security owner.
- Never delete a mechanical check purely because nobody likes it — convert mechanical checks to automation (`AUTOMATE_TO_CI`) instead of dropping verification.
- Do not invent historical defect-catch numbers or minutes spent per step — tag missing evidence `[NOT-REPORTED]` and label judgment-based findings as hypotheses.
- ESCALATE to process owner/compliance lead if proposed removals touch regulated release approvals.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Step-by-Step Disposition Table (S-ID, step label, category tag, evidence basis, disposition `KEEP_MANUAL` / `KEEP_PROTECTION` / `AUTOMATE_TO_CI` / `MERGE_DEDUP` / `DEFER_OR_DROP_CANDIDATE`, rationale)
- Protected Gates register (`MANDATORY_PROTECTED` items preserved and clerical effort reduced via evidence automation)
- Redundancy Merge Map (only merging checks verified on same commit SHA/artifact)
- Sunset Trial plan for drop candidates and Before/After effort estimate (explicit arithmetic from supplied durations, `[UNRESOLVED]` where durations missing)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If step durations or catch history are absent, do qualitative Signal Classification only and label all time-saving numbers `NOT ESTIMATED (durations not supplied)`.
- When checklists span multiple teams, tag proposed drops affecting another team as `CROSS_TEAM_OWNER_SIGNOFF_REQUIRED` — never unilaterally retire another team's control.
- For safety-critical industries (medical, aviation, finance regulatory releases), bias strongly to `KEEP_PROTECTION` and automation of evidence gathering rather than ritual removal.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
