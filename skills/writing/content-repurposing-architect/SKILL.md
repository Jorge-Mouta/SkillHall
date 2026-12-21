---
name: content-repurposing-architect
description: Adapt verified long-form source material (blog posts, release docs, transcripts, case studies) into channel-native derivatives (social threads, concise newsletters, executive summaries, short video outlines) while preserving factual fidelity, channel length limits, and zero invented claims or hype filler. Use when repurposing an approved article, memo, or transcript across multiple channels with strict source grounding. Do not use for writing open-source Show HN launch plans, auditing academic bibliography scopes, editing raw code documentation against CLI flags, or designing visual slide decks.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "content,repurposing,newsletter,social-thread,summary,writing,editorial"
  status: "VERIFIED"
---

# content-repurposing-architect

Transform one verified long-form source into sharp, channel-native derivatives—social threads, concise newsletters, executive summaries, and short video outlines—without losing factual accuracy, inventing metrics, or slipping into hype filler.

## Inputs Expected

- Verified long-form source file (`--source <file>`): blog post, release doc, transcript, or case study.
- Target channels to produce (social thread, newsletter, executive summary, short video outline) or an existing derivative Markdown/JSON content pack (`<target-file>`) to audit.
- Optional length ceiling overrides (`--max-thread-chars`, default `280`; `--max-subject-chars`, default `60`).

## Abstract Capability Contract

- `list_workspace`: locate approved source documents and existing derivative drafts without mutating files.
- `read_target`: inspect the source text, audience constraints, and any derivative Markdown or JSON pack.
- `search_corpus`: cross-check every metric, percentage, dollar figure, multiplier, quote, and proper noun in each derivative against the source.
- `run_verifier`: execute `scripts/audit_repurposed_content.py` in `--dry-run` or strict mode to detect length overruns, placeholders, hype filler, and unverified metrics.
- `propose_diff`: draft channel-native adaptations or targeted factual/tone edits grounded strictly in the source.
- `write_artifact`: save the approved derivative content pack only when file output is requested.
- `verify_state`: re-run `scripts/audit_repurposed_content.py` paired with `--source` and confirm exit code `0` with zero `CRITICAL` issues.
- `emit_report`: return the derivative pack or prioritized fidelity audit with verdict (`PASS`, `NEEDS-REVISION`, `BLOCKED`).

## Execution Protocol

1. Load `references/repurposing-channel-specs.md` for channel structure templates, character ceilings, banned hype terms, and metric fidelity rules.
2. Read the entire verified source via `read_target` and extract a factual anchor list: core thesis, concrete claims, exact quoted numbers/percentages/prices/multipliers, and explicit caveats or limitations.
3. Shape each requested derivative natively for its channel instead of copy-pasting paragraphs:
   - **Social thread:** one self-contained idea per post, `<= 280` chars each, concrete hook without clickbait.
   - **Newsletter:** subject line `<= 60` chars, single main takeaway, scannable short paragraphs, clear call to read or act.
   - **Executive summary:** decision-ready opening conclusion, 3-5 evidence-backed bullets, explicit limitations/next step.
   - **Short video outline:** timestamped hook, core point beats, visual cue notes, concrete closing line.
4. Preserve source scope and nuance: never generalize a pilot result into a universal claim, drop qualifying caveats, or introduce new statistics (`%`, `$`, `x`).
5. Strip placeholders (`TBD`, `TODO`, `[INSERT ...]`) and AI hype filler (empty intensifiers, buzzwords, unverified promises).
6. Run the deterministic verifier via `run_verifier`:
   - Preview: `python scripts/audit_repurposed_content.py <target-file> --source <source-file> --dry-run --format json`
   - Gate: `python scripts/audit_repurposed_content.py <target-file> --source <source-file> --format json`
   - Optional overrides: `--max-thread-chars <int>` (default `280`), `--max-subject-chars <int>` (default `60`).
7. Resolve every `CRITICAL` and `MODERATE` finding, then confirm clean state via `verify_state`.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt publication-ready output instead of guessing when:

1. **Missing source material**: No long-form source text or reference document is supplied when drafting derivatives or checking factual fidelity.
2. **Requested invented metrics or claims**: User asks to add stats, testimonials, ROI percentages, pricing figures, or customer quotes absent from the source.
3. **Unresolved placeholders**: Draft contains `TBD`, `TODO`, or `[INSERT ...]` markers with no approved source content to fill them.
4. **Source contradiction or caveat stripping**: Source contains conflicting figures, or a requested summary would drop safety/scope limitations that materially alter accuracy.
5. **Multi-channel draft drift**: During multi-channel generation or after context compaction, stop before emitting final derivatives until the original source anchors and saved draft files are re-read from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/repurposing-channel-specs.md` manually against the derivative and source, count thread post and subject line characters explicitly, print `python scripts/audit_repurposed_content.py <target-file> --source <source-file> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or long transcript:** Extract a factual anchor sheet first, then draft or audit one channel per pass using tagged lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <channel_or_line> | ACTION: <minimal fix>`
- **Post-compaction re-anchoring:** After compaction or session interruption, re-anchor via `read_target` on the original source document and latest saved derivative file, rebuild the numeric anchor list via `search_corpus`, and re-run `scripts/audit_repurposed_content.py` via `verify_state` before final delivery.

## Output Contract

```markdown
## Content Repurposing Report - <target>

### Verdict & Summary
- Verdict: `PASS` | `NEEDS-REVISION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `thread_posts=<n> | subjects=<n> | source_checked=<yes|no> | critical=<n> | moderate=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Channel Derivatives
- Channel-native copy (only when drafting or revising is requested).

### Escalations & Gaps
- Any `[ESCALATE]` items, unsupported claims removed, or missing source facts.
```

## Gotchas

- Compressing a long post into a `280`-character thread often drops qualifying conditions ("in beta", "on small repos"); keep scope words intact or trim adjectives instead of caveats.
- Rounding or converting numbers (turning "about a third" into `33%` or "10 seconds vs 2 seconds" into `5x`) introduces unverified numeric tokens; mirror the source figure verbatim or state the raw comparison.
- A newsletter subject line that passes at 65 characters on desktop truncates on mobile clients; keep it `<= 60` characters with the concrete topic front-loaded.
- Auditing derivatives without `--source` catches length, placeholders, and hype filler, but cannot verify numeric fidelity; always pass `--source` whenever source material exists.
