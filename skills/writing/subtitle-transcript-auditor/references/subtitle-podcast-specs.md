# Subtitle, Caption, and Podcast RSS Specifications

Reference taxonomy, timestamp grammar, readability formulas, and RSS 2.0 metadata checks for `subtitle-transcript-auditor`. All validation runs offline and read-only using Python standard library parsers.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [SRT and WebVTT Parsing Rules](#srt-and-webvtt-parsing-rules)
- [Readability Thresholds and Formulas](#readability-thresholds-and-formulas)
- [Podcast RSS 2.0 Feed Checks](#podcast-rss-20-feed-checks)
- [Safe Remediation Checklist](#safe-remediation-checklist)

## Severity Taxonomy

| Severity | Code | Scope | Condition |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `INVALID_VTT_HEADER` | `.vtt` | File does not begin with a valid `WEBVTT` signature (after optional UTF-8 BOM). |
| `CRITICAL` | `MALFORMED_TIMESTAMP` | `.srt`, `.vtt` | Cue timestamp line fails grammar or has out-of-range minutes/seconds (`>= 60`). |
| `CRITICAL` | `INVERTED_TIMESTAMP` | `.srt`, `.vtt` | Cue end time is less than or equal to start time (`end <= start`). |
| `CRITICAL` | `OVERLAPPING_CUES` | `.srt`, `.vtt` | Current cue begins strictly before previous cue ends (`curr.start < prev.end`). |
| `CRITICAL` | `INVALID_XML` | `.xml`, `.rss` | Feed XML fails well-formedness parsing or contains unsafe `<!ENTITY` declarations. |
| `CRITICAL` | `MISSING_RSS_CHANNEL` | `.xml`, `.rss` | Root element is not `<rss>` or lacks a `<channel>` child element. |
| `CRITICAL` | `INVALID_ENCLOSURE` | `.xml`, `.rss` | `<item>` lacks `<enclosure>`, misses `url`/`length`/`type`, or uses non-integer `length`. |
| `CRITICAL` | `MISSING_ITEM_GUID` | `.xml`, `.rss` | `<item>` lacks a non-empty `<guid>` element. |
| `MODERATE` | `EMPTY_CUE` | `.srt`, `.vtt` | Cue contains zero visible characters after stripping markup tags and whitespace. |
| `MODERATE` | `EXCESSIVE_CPS` | `.srt`, `.vtt` | Reading speed exceeds `--max-cps` (default `21.0` visible characters/second). |
| `MODERATE` | `LINE_TOO_LONG` | `.srt`, `.vtt` | Any visible caption line exceeds `--max-line-chars` (default `42` characters). |
| `MODERATE` | `TOO_MANY_LINES` | `.srt`, `.vtt` | Cue contains more than `--max-lines` non-empty text lines (default `2`). |
| `MODERATE` | `MISSING_CHANNEL_METADATA` | `.xml`, `.rss` | Channel `<title>` or `<description>` is missing or blank. |
| `MODERATE` | `MISSING_ITEM_PUBDATE` | `.xml`, `.rss` | Episode `<item>` lacks a non-empty `<pubDate>` element. |

## SRT and WebVTT Parsing Rules

### SubRip (`.srt`)

- Blocks are separated by one or more blank lines (`\r\n`, `\n`, or `\r` normalized to `\n`).
- Optional cue index line containing digits may precede the timing line.
- Timing line grammar: `HH:MM:SS,mmm --> HH:MM:SS,mmm` (comma delimiter before 3-digit milliseconds).
- Minutes (`MM`) and seconds (`SS`) must fall in `00..59`.
- Text lines follow immediately after the timing line until the next blank line.

### WebVTT (`.vtt`)

- Strip optional UTF-8 BOM (`utf-8-sig`) before inspecting line 1.
- Line 1 must equal `WEBVTT` or start with `WEBVTT` followed by a space or tab.
- Skip `NOTE`, `STYLE`, and `REGION` blocks entirely without emitting cue findings.
- Optional cue identifier line may precede the timing line.
- Timing line grammar: `(HH:)?MM:SS.mmm --> (HH:)?MM:SS.mmm` followed by optional cue settings (such as `align:start line:85%`).
- Minutes (`MM`) and seconds (`SS`) must fall in `00..59`.

### Overlap Semantics

- Adjacent cues where `curr.start == prev.end` are valid continuous transitions and are not flagged.
- Sort comparisons by cue order as written in the file; flag whenever `curr.start < prev.end`.

## Readability Thresholds and Formulas

1. **Tag stripping:** Remove inline HTML/WebVTT tags matching `<[^>]+>` (for example `<i>`, `</i>`, `<b>`, `<c.yellow>`, `<v Speaker>`) before counting characters.
2. **Line length (`--max-line-chars`, default `42`):** Count visible Unicode characters in each individual non-empty line after trimming trailing spaces.
3. **Line count (`--max-lines`, default `2`):** Count non-empty visible lines inside a single cue block.
4. **Characters per second (`--max-cps`, default `21.0`):**
   - Join non-empty stripped lines with a single space to compute `visible_chars`.
   - Compute `duration_sec = (end_ms - start_ms) / 1000.0`.
   - Compute `cps = visible_chars / duration_sec` when `duration_sec > 0`.
   - Flag `EXCESSIVE_CPS` when `cps > max_cps`.
5. **House-style overrides:** Children's media or accessibility mandates may lower `--max-cps` to `15.0`–`17.0` and `--max-line-chars` to `37`.

## Podcast RSS 2.0 Feed Checks

- Parse offline with `xml.etree.ElementTree.fromstring` after rejecting documents containing `<!ENTITY` declarations (blocks billion-laughs / entity expansion attempts).
- Verify root tag is `rss` (ignoring optional namespace prefix) and contains a `channel` element.
- **Channel checks (`MODERATE`):** `<title>` and `<description>` must exist and contain non-whitespace text.
- **Item checks:**
  - `<guid>` (`CRITICAL`): must exist with non-empty text for stable episode identity across podcast directories.
  - `<enclosure>` (`CRITICAL`): must exist with non-empty `url`, non-empty `type`, and integer non-negative `length` (byte count). Do not fabricate missing URLs or byte lengths.
  - `<pubDate>` (`MODERATE`): should exist with non-empty text for chronological sorting.

## Safe Remediation Checklist

1. Fix `CRITICAL` syntax and timing errors first (`INVALID_VTT_HEADER`, `MALFORMED_TIMESTAMP`, `INVERTED_TIMESTAMP`, `OVERLAPPING_CUES`, `INVALID_XML`, `INVALID_ENCLOSURE`, `MISSING_ITEM_GUID`).
2. Re-balance dense cues by breaking at clause boundaries into 2 balanced lines under `--max-line-chars`, or extending cue end time into trailing silence to lower CPS.
3. Confirm missing RSS metadata (`url`, exact byte `length`, MIME `type`, `<guid>`, `<pubDate>`) against the actual hosting source before editing XML.
4. Re-run `python scripts/audit_subtitles_feed.py <target-path> --format json` without `--dry-run` to confirm exit code `0`.
