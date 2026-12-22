---
name: thematic-analysis-auditor
description: "Audits a qualitative codebook, coded excerpts, theme structure, counterexamples, reflexivity, disagreement records, and quote provenance against the underlying data. Use when reviewing a thematic-analysis draft or code report for traceability and overclaiming. Do not use for coding raw transcripts from scratch, inventing participant quotes, or making clinical, legal, or medical judgments; flag what cannot be verified from available artifacts."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "qualitative-audit,codebook-review,thematic-analysis,reflexivity,provenance,negative-cases"
  status: "VERIFIED"
---

# Thematic Analysis Auditor

Check whether themes are traceable to coded excerpts and honestly bounded by counterevidence. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Research question and analytic approach
- Codebook with definitions and inclusion or exclusion rules
- Coded excerpt table or matrix with source IDs
- Theme memo or draft findings

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Verify scope: align the stated analytic approach and research question with what the report claims.
2. Inspect codebook definitions for clarity, boundaries, examples, and overlap; flag codes that absorb everything or lack a priori versus emergent status.
3. Trace each theme claim to coded excerpts by source ID; check quote provenance and whether the quoted text supports the interpretation, not just the code label.
4. Audit theme structure for internal homogeneity, external differentiation, hierarchy, and whether a theme is a topic summary or an analytic claim.
5. Search for counterexamples and negative cases; flag claims that omit them or use frequency language without counts and denominators.
6. Review reflexivity, coder disagreement and resolution, audit trail, and member-checking limits; separate documented process from assumed rigor.
7. Deliver a prioritized audit with exact source IDs or locations, severity, required revisions, and provenance gaps where raw data is unavailable.

## STOP and escalation

- Stop if no coded excerpts or source IDs are provided; issue a provisional codebook and structure audit with a provenance gap.
- Stop if asked to invent quotes, participants, or findings; offer to re-check existing excerpts instead.
- Stop if the request needs psychotherapy, legal, or medical interpretation and refer out; a qualitative audit can continue only on analytic structure.

## Output contract

- Traceability table linking theme, claim, excerpt ID, and support status
- Codebook and theme-structure audit with severity and revisions
- Counterexample, reflexivity, and disagreement findings
- Provenance gaps and limits of the audit

## Degraded-mode fallback

- If only theme summaries exist, audit consistency and boundary claims provisionally and list exactly what excerpt-level evidence is missing.
- If codes lack definitions, flag the analysis as unverifiable and propose a repair list without assigning final themes.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
