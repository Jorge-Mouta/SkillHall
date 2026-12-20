---
name: deep-research-protocol
description: Conduct rigorous, decision-grade technical, product, or design research before building or redesigning anything by decomposing broad topics into orthogonal sub-questions, prioritizing primary sources, extracting exact measurable parameters, triangulating across independent references, pairing Do/Avoid rules, and mapping specs to files and verification checks. Use when planning an architecture, evaluating trade-offs, defining UI/system specifications, or compiling an evidence-backed research brief. Do not use for auditing citations in an existing manuscript, checking contradictions between two fixed PDFs, writing marketing copy, or executing code edits directly.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "research,methodology,primary-sources,triangulation,specs,evidence"
  status: "VERIFIED"
---

# deep-research-protocol

Replace shallow single-query summaries and vague adjectives with structured,
decision-grade research briefs grounded in primary specifications, measurable
parameters, triangulated sources, anti-pattern contrasts, and deterministic
verification hooks.

## Inputs Expected

- A concrete technical, product, or design decision topic to research before implementation.
- Target context: repository, component, runtime constraints, or target files that extracted specs must map to.
- Optional constraints: minimum distinct source count, freshness window, version pins, or offline-only corpus boundaries.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `search_corpus`: run targeted queries across specs, official docs, source repositories, and benchmarks for each decomposed sub-question.
- `read_target`: inspect full primary passages, RFC sections, design tokens, API contracts, and version constraints (plus active brief files on disk).
- `check_ref`: compare source authority tiers, cross-check at least two independent references per key rule, and flag conflicts or unverified claims.
- `write_artifact`: write the structured research brief to the requested Markdown path without editing implementation code.
- `run_verifier`: execute `scripts/audit_research_brief.py` to validate sections, source counts, quantitative spec density, and placeholder absence.
- `verify_state`: re-read the saved brief and raw verifier JSON receipt to confirm zero critical defects remain.
- `emit_report`: deliver the structured brief with extracted specs, Do/Avoid rules, open disagreements, and the file-to-check action map.

## Execution Protocol

Load `references/research-methodology.md` before running step 1 for the source
reliability ladder, 4-angle query matrix, spec extraction checklist, and
triangulation template.

1. **Decompose the question (multi-angle plan):** Break any broad topic into
   3-5 concrete, orthogonal sub-questions covering all four angles:
   - (a) authoritative specs, standards, and official docs;
   - (b) leading practitioner implementations or reference source code;
   - (c) measurable tokens, thresholds, latency/size budgets, and tradeoffs;
   - (d) common failure modes, regressions, and anti-patterns.
2. **Filter by source hierarchy:** Run targeted queries via `search_corpus` per
   sub-question. Prioritize Tier 1 primary sources (official specifications,
   RFCs, design systems, vendor docs, empirical benchmarks, source code) over
   Tier 2 engineering writeups; reject SEO listicles and recycled summaries.
   Tag any secondary-only claim without primary backing `[UNVERIFIED]`.
3. **Extract concrete specs:** Inspect primary passages via `read_target` and
   record exact, actionable parameters: numeric thresholds, CSS/API tokens,
   ratios, color values, timing budgets, version bounds, and failure
   conditions. Reject vague phrasing (for example, "use nice spacing" or
   "ensure high performance").
4. **Triangulate and contrast anti-patterns:** Cross-check each key
   recommendation against at least two independent sources via `check_ref`.
   Surface disagreements and tradeoffs side by side instead of silently
   averaging them. Pair every `Do` specification with an explicit `Avoid /
   Anti-Pattern` rule describing the failure mode it prevents.
5. **Translate to action and verification:** Map every extracted spec directly
   to target files or components and to a deterministic verification check
   (test, lint rule, contrast ratio, or runtime assertion) before any code
   edits begin.
6. **Persist and audit the brief:** Write the brief via `write_artifact` when
   a path is requested, then run the deterministic verifier:
   `python scripts/audit_research_brief.py <brief-path> --min-sources 3 --format json`
   (use `--dry-run` for non-gating previews). Confirm the saved state via
   `verify_state` and fix every `CRITICAL` finding before reporting done.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt instead of fabricating or guessing when:

- **Single-query shortcut:** Never stop after one generic query for a
  multi-faceted technical, product, or design specification.
- **Vague adjectives as specs:** Never emit qualitative filler in place of
  numeric bounds, named tokens, version constraints, or testable conditions.
- **Fabricated citations or metrics:** Never invent URLs, RFC/standard IDs,
  version numbers, quotes, or benchmark figures; mark unknowns `[UNVERIFIED]`
  or `[UNVERIFIED-NO-WEB]`.
- **Scope creep:** Stop before editing application source code; hand off the
  verified action map to an implementation workflow.
- **Post-compaction re-anchoring:** After context compaction or multi-turn
  handoff, re-read the active brief and raw verifier receipt on disk via
  `read_target` and `verify_state` before adding claims or issuing a verdict.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **Offline / no-web access:** If `search_corpus` cannot reach external specs
  or primary docs, confine research to accessible workspace docs/source via
  `read_target`, tag every externally unconfirmed claim `[UNVERIFIED-NO-WEB]`,
  and emit exact queries required once network access is restored.
- **Verifier unavailable:** If `run_verifier` cannot execute, audit the brief
  manually against all four checks in `scripts/audit_research_brief.py`,
  print the exact command to run locally, and tag status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context or table drift:** Research one sub-question per pass and emit
  plain tagged lines instead of wide Markdown tables:
  `SPEC: <id> | VALUE: <exact param> | SOURCES: <s1,s2> | AVOID: <anti-pattern> | CHECK: <verify>`
- **Post-compaction recovery:** Re-anchor via `read_target` on the saved brief
  and `verify_state` on the latest audit JSON before summarizing findings.

## Output Contract

```markdown
## Research brief: <topic>
- Status: `[VERIFIED-BRIEF]` | `[UNVERIFIED-NO-WEB]` | `[UNVERIFIED-LOCAL-RUN]`

### Queries / Sub-questions
- Q1 (Spec/Standard): ...
- Q2 (Practitioner Impl): ...
- Q3 (Thresholds/Tradeoffs): ...
- Q4 (Failure Modes): ...

### Sources / References
- [S1] Title | Tier 1/2 | URL or Standard ID | Version/Date

### Extracted Specs / Findings
| ID | Parameter / Exact Value | Units / Bounds | Sources | Status |
|---|---|---|---|---|

### Anti-Patterns / Tradeoffs
- Do: <rule> | Avoid: <anti-pattern> | Failure prevented / Disagreement

### Action Map / Verification
- Target file/component -> Spec ID -> Deterministic verification check

### Escalations and risks
- `[ESCALATE]`, `[UNVERIFIED]`, or `[UNVERIFIED-NO-WEB]` items, or `none`
```

## Gotchas

- Summarizing the first blog hit produces consensus tropes instead of current spec defaults and failure conditions.
- Counting two summaries that cite the same upstream spec as independent sources creates false triangulation.
- Separating recommendations from target files and checks leaves builders guessing how to apply the brief.
- Leaving unresolved placeholder markers or unsourced numbers inside a final brief breaks downstream audits.
- Overlapping sibling boundaries: route existing-manuscript citation audits to `research/citation-scope-verifier`, fixed multi-PDF contradiction checks to `research/source-contradiction-checker`, and prose editing or code implementation elsewhere.
