---
name: subtitle-transcript-auditor
description: Audit video and podcast caption files (.srt, .vtt) and podcast RSS XML feeds (.xml, .rss) for playback and readability defects including invalid or inverted cue timestamps, overlapping cues, excessive reading-speed spikes, overly long caption lines, empty cues, and broken podcast RSS metadata. Use when validating subtitle timing before publishing video, checking caption readability thresholds, or auditing podcast RSS enclosures and feed XML integrity. Do not use for writing marketing social threads from transcripts, editing long-form technical prose, auditing web HTML WCAG contrast, or encoding binary video/audio codecs.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "subtitles,captions,srt,vtt,podcast,rss,accessibility,timing"
  status: "VERIFIED"
---

# subtitle-transcript-auditor

Audit `.srt` and `.vtt` caption tracks alongside podcast RSS `.xml`/`.rss` feeds offline without altering source media or transcripts. Run deterministic timestamp, overlap, reading-speed, line-length, and XML enclosure checks first, then return prioritized defects and exact cue/item remediation steps.

## Inputs Expected

- Target caption file, podcast RSS feed file, or directory (`<target-path>`).
- Optional readability thresholds: `--max-cps` (default `21.0`), `--max-line-chars` (default `42`), `--max-lines` (default `2`).
- Optional pasted cue excerpts or RSS XML snippets when local script execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: enumerate `.srt`, `.vtt`, `.xml`, and `.rss` assets inside `<target-path>` without mutating files.
- `read_target`: inspect cue headers, timestamp ranges, caption text lines, and RSS `<channel>`/`<item>` elements.
- `search_corpus`: correlate affected episode GUIDs, file paths, and cue numbers across companion transcripts or release folders.
- `run_verifier`: execute `scripts/audit_subtitles_feed.py` in read-only or `--dry-run` mode to collect deterministic JSON findings.
- `propose_diff`: draft minimal timestamp adjustments, line-wrap breaks, or missing RSS attribute fixes without modifying source files silently.
- `verify_state`: confirm target path, raw verifier JSON output, and post-fix cue/feed validity on disk.
- `emit_report`: output a prioritized media-QA verdict (`PASS`, `NEEDS-FIX`, `BLOCKED`) with actionable remediation guidance.

## Execution Protocol

1. Load `references/subtitle-podcast-specs.md` for the `CRITICAL` / `MODERATE` / `MINOR` severity taxonomy, `.srt`/`.vtt` timestamp grammars, reading-speed formulas, and RSS 2.0 podcast enclosure rules.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_subtitles_feed.py <target-path> --dry-run --format json`
   - Pass `--max-cps <float>`, `--max-line-chars <int>`, or `--max-lines <int>` only when house captioning style guides set stricter limits.
   - To enforce a non-zero exit gate on `CRITICAL` defects in CI or release checks, re-run without `--dry-run`: `python scripts/audit_subtitles_feed.py <target-path> --format json`.
3. Validate caption timing and syntax via `read_target`:
   - Confirm `.vtt` files begin with a valid `WEBVTT` header and ignore `NOTE`, `STYLE`, and `REGION` metadata blocks.
   - Catch malformed timestamps, inverted or zero-duration cues (`end <= start`), and overlapping cue time ranges (`CRITICAL`).
4. Check caption readability and completeness:
   - Strip inline formatting tags (`<i>`, `<b>`, `<c>`, `<v Speaker>`) before computing visible character length and characters per second (CPS).
   - Flag empty cues, CPS exceeding `--max-cps`, lines exceeding `--max-line-chars`, and cues exceeding `--max-lines` (`MODERATE`).
5. Validate podcast RSS XML feeds offline:
   - Catch invalid XML or unsafe DTD entity declarations, missing `<rss>`/`<channel>`, missing `<enclosure>` attributes (`url`, `length`, `type`), non-numeric enclosure lengths, and missing `<guid>` (`CRITICAL`).
   - Flag missing channel `<title>` or `<description>` and missing item `<pubDate>` (`MODERATE`).
6. Produce a prioritized fix list separating playback-blocking `CRITICAL` timing/XML bugs from readability `MODERATE` refinements.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt automated rewrite proposals instead of guessing when:

1. **Missing or unsupported target**: No caption/feed path or excerpt is supplied, the path does not exist, or the file is a binary media container rather than text captions/XML.
2. **Fabricated feed metadata**: Never invent missing podcast enclosure `url`, byte `length`, MIME `type`, `<guid>`, or `<pubDate>` values when real hosting metadata is unavailable.
3. **Destructive mass retiming**: Do not silently shift, delete, or truncate cues or overwrite source files without explicit user confirmation and reference audio timing.
4. **Unsafe XML constructs**: Halt normal XML parsing when `<!ENTITY` declarations appear and report the feed as `BLOCKED` until sanitized.
5. **Multi-file audit drift**: During multi-episode QA batches or after context compaction, stop before proposing further timing changes until state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/subtitle-podcast-specs.md` manually to the supplied cue blocks or XML, print `python scripts/audit_subtitles_feed.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or long feature transcript:** Audit in chunks of 100 cues or 20 RSS items and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <file:cue_or_line> | FIX: <minimal safe action>`
- **Post-compaction re-anchoring:** After compaction or interrupted batch QA, re-anchor via `read_target` on the target file list and saved audit plan, and re-run `verify_state` on the latest verifier JSON output on disk before issuing additional fixes.

## Output Contract

```markdown
## Subtitle & Podcast Feed Audit - <target>

### Verdict & Summary
- Verdict: `PASS` | `NEEDS-FIX` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | cues=<n> | rss_items=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Path | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Prioritized Remediation Plan
1. **Playback blockers (`CRITICAL`)**: fix malformed/inverted/overlapping timestamps and invalid XML, enclosures, or GUIDs.
2. **Readability defects (`MODERATE`)**: wrap long lines, split dense cues, populate empty cues, and add missing feed metadata.
3. **Verification**: re-run `audit_subtitles_feed.py` without `--dry-run` and confirm `critical=0`.

### Escalations & Gaps
- Any `[ESCALATE]` items, missing media metadata, or unverified audio sync.
```

## Gotchas

- Computing reading speed on raw HTML/WebVTT markup (such as `<v Host>` or `<i>...</i>`) inflates CPS and triggers false-positive speed warnings.
- `.srt` requires commas for milliseconds (`00:01:02,500`) whereas `.vtt` requires dots (`00:01:02.500`); swapping delimiters causes silent player failures.
- Treating a UTF-8 BOM before `WEBVTT` as part of the header string triggers false invalid-header errors unless decoded with `utf-8-sig`.
- Back-to-back cues where `next.start == prev.end` are valid; flag only strict overlaps where `next.start < prev.end`.
