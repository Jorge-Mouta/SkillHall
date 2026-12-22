---
name: information-architecture-planner
description: "Plans site and app content taxonomy, navigation, user intents, findability, deep links, search and group labels, plus card-sorting and tree-testing research. Use when organizing content or navigation and deciding how items should be grouped, labeled, linked, and tested. Do not use for UI component coding, visual design, or implementing navigation in frontend code."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "information-architecture,taxonomy,navigation,findability,tree-testing,card-sorting"
  status: "VERIFIED"
---

# Information Architecture Planner

Produce an intent-based content taxonomy, navigation/deep-link map, and validation plan for labels and grouping. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Content inventory or representative page/feature list with existing URLs and owners
- Primary user intents and top tasks, including known findability complaints
- Platform constraints (web, app, CMS, routing, localization) and existing navigation/search
- Available research inputs or access to participants for card sorting and tree testing

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory content items and map each to a primary user intent; mark duplicates, orphans, and items that must remain deep-linkable.
2. Draft a candidate hierarchy and label set; keep grouping and depth testable rather than mirroring the org chart.
3. Define navigation entry points, cross-links, and deep-link/URL rules so key items remain reachable outside the main hierarchy.
4. Choose card sorting (open or closed) for grouping or labels and write the exact cards, participant criteria, and analysis question.
5. Write tree-testing tasks with a realistic starting point, target location, success path, and planned evidence; treat metrics as planned, not measured.
6. List search synonyms, group labels, and redirect needs for existing URLs; flag migration risk where routes would change.
7. Review with content and engineering owners; mark untested groupings and labels as provisional assumptions.

## STOP and escalation

- Stop when primary intents have a candidate home, deep links are preserved or migration is specified, and labels/groupings have a concrete test plan.
- If the content inventory is incomplete, proceed with a provisional taxonomy from representative samples and list the missing content as an explicit gap.

## Output contract

- Candidate taxonomy with labels, parent-child relationships, and item-to-intent mapping
- Navigation and deep-link map, including URL rules and redirect/migration risks
- Validation plan for card sorting and tree testing with tasks, participant criteria, and success evidence
- Open assumptions and content gaps that remain unvalidated

## Degraded-mode fallback

- Use a sampled content inventory and existing sitemap labels as provisional clusters when a full audit is unavailable.
- If participants are unavailable, deliver an unvalidated tree-test plan and label assumptions instead of claiming findings.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
