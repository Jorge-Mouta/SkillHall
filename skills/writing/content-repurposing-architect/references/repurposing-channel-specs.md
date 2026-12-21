# Repurposing Channel Specifications

Reference guide for `content-repurposing-architect`. Defines channel-native structures, deterministic character limits, banned hype lexicon, placeholder rules, and source-fidelity checks.

## Table of Contents

- [Channel Formats and Ceilings](#channel-formats-and-ceilings)
- [Source Fidelity and Metric Rules](#source-fidelity-and-metric-rules)
- [Placeholder and Hype Filler Policy](#placeholder-and-hype-filler-policy)
- [Derivative JSON Pack Schema](#derivative-json-pack-schema)
- [Finding Severity Taxonomy](#finding-severity-taxonomy)

## Channel Formats and Ceilings

| Channel | Default Limit | Structure Expectations |
| :--- | :--- | :--- |
| Social thread (`thread`) | `<= 280` chars per post | Post 1 states concrete takeaway; middle posts deliver one fact/example each; final post points to source or single action. |
| Newsletter (`newsletter`) | Subject `<= 60` chars | Front-load the topic in the subject line; lead body with the main point; use 2-4 short scannable paragraphs. |
| Executive summary (`summary`) | Concise (typically 120-250 words) | Opening conclusion first; 3-5 factual bullets; explicit scope limits, risks, and next decision. |
| Short video outline (`video_outline`) | Beat-based (30-90 sec target) | Hook (0-5s), 2-4 proof beats with visual cues, concise close. Spoken lines stay plain and concrete. |

Channel-native means restructuring the argument for how readers scan that surface—not chopping a blog post into arbitrary mid-sentence fragments.

## Source Fidelity and Metric Rules

- **Exact numeric matching:** Every percentage (`\d+%`), dollar figure (`$\d+`), and multiplier (`\d+x`) in a derivative must appear verbatim in the source file (ignoring thousands-separator commas and letter case).
- **No silent conversions:** Do not invent derived multipliers (`5x`), rounded percentages (`40%`), or extrapolated savings when only raw numbers appear in the source.
- **Preserve qualifiers:** Keep scope qualifiers intact (`on Linux`, `in our test harness`, `pilot cohort`, `up to`, `draft`). Dropping qualifiers changes a measured fact into a false universal claim.
- **Attribute cleanly:** Keep direct quotes verbatim and never fabricate testimonials, customer logos, or benchmark baselines.
- **Audit with `--source`:** Run `scripts/audit_repurposed_content.py <derivative> --source <source>` so `UNVERIFIED_METRIC` checks catch newly introduced figures automatically.

## Placeholder and Hype Filler Policy

### Banned Placeholders (`CRITICAL`)

Never ship unresolved draft tokens:
- `TBD`, `TODO`, `FIXME`
- `[INSERT ...]`
- `[PLACEHOLDER]`
- `Lorem ipsum`

### Banned AI Hype Filler (`MODERATE`)

Replace empty intensifiers with specific facts from the source:
- `delve`
- `unlock`
- `seamless`
- `supercharge`
- `revolutionize`
- `elevate`
- `game-changing`
- `next-generation`
- `effortlessly`
- `tapestry`
- `unleash`
- `cutting-edge`
- `paradigm shift`
- `synergy`
- `holistic`
- `leverage the power of`

## Derivative JSON Pack Schema

`scripts/audit_repurposed_content.py` accepts either Markdown or structured JSON derivative packs:

```json
{
  "thread": [
    "Concrete hook under 280 characters.",
    "One verified fact or example from the source."
  ],
  "newsletter": {
    "subject": "Concise subject under 60 chars",
    "body": "Short scannable summary grounded in the source."
  },
  "summary": "Executive conclusion with key points and caveats.",
  "video_outline": [
    "0-5s Hook: concrete problem statement.",
    "5-35s Proof: exact fact from the source."
  ]
}
```

Keys recognized inside JSON objects (at root or nested under `channels`):
- Thread post arrays: `thread`, `posts`, `social_thread`
- Subject line strings: `subject`, `subject_line`, `email_subject`

## Finding Severity Taxonomy

| Severity | Code | Meaning |
| :--- | :--- | :--- |
| `CRITICAL` | `PLACEHOLDER_STRING` | Draft contains `TBD`, `TODO`, `FIXME`, `[INSERT ...]`, `[PLACEHOLDER]`, or `Lorem ipsum`. |
| `CRITICAL` | `UNVERIFIED_METRIC` | Derivative introduces a `%`, `$`, or `x` metric absent from the supplied `--source` file. |
| `MODERATE` | `THREAD_POST_TOO_LONG` | Social thread post exceeds `--max-thread-chars` (default `280`). |
| `MODERATE` | `SUBJECT_LINE_TOO_LONG` | Newsletter subject line exceeds `--max-subject-chars` (default `60`). |
| `MODERATE` | `HYPE_FILLER` | Derivative contains banned AI hype filler term. |
