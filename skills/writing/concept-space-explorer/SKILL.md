---
name: concept-space-explorer
description: Map the conceptual terrain around a raw philosophical intuition, term, or thesis seed into distinct term senses, rival position families and axes of disagreement, differential thought experiments, limit cases, analogies with breaking points, and an open fork ledger. Use when exploring a half-formed philosophical idea, widening a narrow or polarized question into live alternatives, or finding the sharpest forks to ask an author about before drafting. Do not use for writing manuscript chapters from open questions, attacking a formed thesis with a verdict, verifying citations or external factual claims, or fetching web sources in closed-book or foils mode.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "philosophy,exploration,divergent-thinking,concept-mapping,thought-experiments,fork-ledger"
  status: "VERIFIED"
---

# concept-space-explorer

Map the conceptual space around an author's unformed intuition so questioning can
aim at real fault lines instead of reflecting the seed back. Produce a structured
fork map of candidate senses, rival positions, and differential cases. Never
author the book's position and never draft manuscript prose here.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift.
Layer 1 static contract verification only; empirical lift is unmeasured.

## Inputs Expected

- **Seed**: a raw intuition, question, rough fragment, or outline from the author (`read_target`).
- **Source mode** (one of): `closed-book` (reasoning and supplied text only), `foils` (default: reasoning plus model-knowledge rival positions labeled as unadopted foils, no web), or `web-sourced` (external sources permitted with exact locators).
- **Budget caps** (optional): maximum term senses (default 6), position families (default 6), intuition pumps (default 5).
- **Prior fork map or author rulings** (optional): when extending an existing exploration without reopening settled forks.

## Source Modes & Authority Boundary

- **Closed-book rule**: In `closed-book` and `foils` modes, do not fetch web pages, remote documents, or external citations. In `closed-book` mode also avoid naming historical thinkers or schools; express positions abstractly.
- **Foil labeling**: In `foils` mode, name external positions or schools only as candidate foils tagged `[FOIL]`; tag any remembered attribution not checked against a primary text `[UNVERIFIED-ATTRIBUTION]`. Never quote from memory as a verified quotation.
- **Author authority**: Everything in the output is a candidate provocation. Only `socratic-interlocutor` may later record what the author adopts, and only from explicit author replies. Never pre-mark any fork `ADOPTED`.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `read_target`: read the author seed, prior fork maps, and supplied corpus verbatim.
- `search_corpus`: in `web-sourced` mode, locate external primary or scholarly sources with locators; in all modes, optionally search only the author's supplied local notes if supplied.
- `propose_diff`: draft or extend the fork map structure.
- `run_verifier`: execute `python scripts/check_fork_map.py <fork-map.md> --format json` to check structure, source-mode compliance, and no-fabricated-commitment gates.
- `verify_state`: confirm verifier exit code `0` before emitting the fork map.
- `write_artifact`: persist the verified fork map to the requested Markdown path.
- `emit_report`: deliver the fork map and the highest-leverage open forks for interrogation.

## STOP and Escalation Rules

Halt exploration and emit `[ESCALATE]` instead of guessing when:

1. **Missing seed**: No seed intuition, term, or question is supplied (`[MISSING-EXPLORATION-SEED]`).
2. **Source-mode conflict**: A task explicitly demands external web lookup or primary-text verification while `closed-book` is set (`[SOURCE-MODE-VIOLATION]`). Ask the author to switch modes rather than silently fetching.
3. **Saturated map**: A prior fork map shows two consecutive extensions produced zero new term senses, axes of disagreement, or pumps (`[EXPLORATION-SATURATED]`). Report saturation and recommend interrogation instead of padding synonyms.

When halting, emit: `[ESCALATE] REASON: <tag> | DETAIL: <text> | REQUIRED_DECISION: <choice for author>`.

## Execution Protocol

1. Load `references/exploration-divergence-rubric.md` before constructing sections.
2. **Anchor the seed verbatim**: Quote the author's exact words under `Seed:`. Separate author words from explorer construction on every line with provenance tags (`[AUTHOR-SEED]`, `[EXPLORER-CONSTRUCTION]`, `[FOIL]`, or `[EXTERNAL-SOURCE]`).
3. **Term Sense Map**: Expand 1–4 load-bearing words into distinct senses that differ in truth conditions. For each sense give a concrete inclusion (`In:`) and exclusion (`Out:`) example. Merge any two senses that agree on every test case.
4. **Position Space**: Identify at least two axes of disagreement (such as definition, value priority, scope, or mechanism) and map 3–6 rival position families along them. Include at least one `[ASSUMPTION-DENIER]` family that denies a premise the seed takes for granted. Give each a one-sentence `Steelman:` so no option is a strawman.
5. **Intuition Pumps**: Build at least two concrete cases where two named senses or families yield opposite verdicts. Each pump names `Splits`, `Verdict A:`, `Verdict B:`, and an `Ask:` differential question ending in `?`. Keep scenarios neutral so no verdict is pre-baked by loaded wording.
6. **Limit Cases & Inversions**: Push the seed to extreme scope, invert polarity ("when is the opposite true?"), and shift stake levels to expose boundary lines.
7. **Analogies & Breaking Points**: Provide 1–3 structural parallels, each with a non-trivial `Maps:` mechanism and an honest `Breaks Down Where:` boundary. Never present an analogy with no limits.
8. **Personal-Source Prompts**: Write 2–4 questions asking for the author's own memories, lived cases, relationships, or gut reactions — never for citations.
9. **Fork Ledger**: Compile 3 or more concrete forks (`F-01` upward), each `OPEN` with `Load-bearing: yes` or `Load-bearing: no` and a `From:` link to the senses or pumps that produced it.
10. Run `python scripts/check_fork_map.py <fork-map.md> --format json` via `run_verifier` and confirm exit code `0` via `verify_state`. Fix and re-run on failure rather than bypassing.

## Hard Constraints

- Zero synonym inflation: two wordings of one position count as one position.
- Zero stealth endorsement: never call a position obvious, superior, or clearly correct.
- Zero prose leakage: do not include chapter drafts, polished arguments for a side, or headings outside the Output Contract.
- Respect budget caps: fewer, sharper forks beat exhaustive inventories.

## Output Contract

Produce one Markdown document with exactly these eight top-level `##` headings in order:

1. `## Seed & Source Mode` — `- Source Mode: <mode>`, `- Seed: "<verbatim seed>"`, and budget line.
2. `## Term Sense Map` — `- T1 (<term>): <sense> | In: <example> | Out: <example>` entries.
3. `## Position Space & Axes of Disagreement` — `- Axis A1: <axis>` lines and `- P1 [tag] <position> | Steelman: <reason>` entries.
4. `## Intuition Pumps` — `- E1 Splits <ref> vs <ref>: <scenario> | Verdict A: <a> | Verdict B: <b> | Ask: <question>?` entries.
5. `## Limit Cases & Inversions` — `- L1 <limit or inversion> | Implication: <consequence>` entries (at least 2).
6. `## Analogies & Breaking Points` — `- A1 <analogy> | Maps: <mechanism> | Breaks Down Where: <limit>` entries.
7. `## Personal-Source Prompts` — `- Q1 <question about author's own experience>?` entries (at least 2).
8. `## Fork Ledger` — `- F-01 [OPEN] <fork question> | Load-bearing: yes | From: <refs>` entries (at least 3).

## Degraded-Mode Fallbacks

- **No script execution**: Audit all eight headings, field labels, source-mode bans, and `OPEN`-only fork statuses manually; print `python scripts/check_fork_map.py <fork-map.md> --format json` and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window**: Complete one numbered Output Contract section per pass using compact lines `SECTION: <name> | ITEM: <id> | CONTENT: <text>`, then assemble and verify the full document.
- **Web search unavailable in `web-sourced` mode**: Do not invent locators. Downgrade explicitly to `foils` mode, record `Source Mode: foils`, and tag the header note `[SOURCES-DOWNGRADED-TO-FOILS]`.
- **Post-compaction re-anchoring**: Re-read the saved fork map and the author's current rulings via `read_target` before extending; never reopen forks the author has already settled or repeat existing `T`/`P`/`F` IDs.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/verifier-cases.json`
