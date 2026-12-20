# Developer Launch Playbook

Anti-hype reference guide for planning, auditing, and packaging open-source
developer tool and static registry launches.

## Table of Contents

- [1. Above-the-Fold README Checklist](#1-above-the-fold-readme-checklist)
- [2. Repository and Social Discoverability Metadata](#2-repository-and-social-discoverability-metadata)
- [3. Show HN Title and Maker First Comment Template](#3-show-hn-title-and-maker-first-comment-template)
- [4. Technical Community and Short Social Formats](#4-technical-community-and-short-social-formats)
- [5. Community Launch Etiquette and Anti-Spam Rules](#5-community-launch-etiquette-and-anti-spam-rules)
- [6. Post-Launch Triage Checklist](#6-post-launch-triage-checklist)

## 1. Above-the-Fold README Checklist

First-time readers decide within 15 to 30 seconds whether to install, bookmark,
or leave a repository. Verify these six items before launching:

1. **Plain-English H1 + 1-sentence subtitle:** Name the project and state what it
   does, for whom, and what constraint it satisfies without buzzwords.
2. **Visual or live proof link:** Link directly to a working live demo, static
   registry URL, docs site, or crisp screenshot/terminal output.
3. **Copy-paste 30-second quickstart (within first 80 lines):** Provide a single
   fenced code block that runs locally with copy-pasteable commands and states
   expected output.
4. **Architectural differentiators:** Explain 2 to 4 concrete engineering
   choices (for example offline execution, zero external dependencies, SHA-256
   pinning, or deterministic schema checks) grounded in source files.
5. **Explicit current limitations (radical honesty):** List what the project
   does not do yet, unsupported platforms, or draft/experimental edges.
6. **Clear open-source license stance:** State the exact license (for example
   MIT or Apache-2.0) and link the `LICENSE` file.

Disallowed release-blocking artifacts in READMEs:
- Placeholder strings: `TBD`, `TODO`, `Coming soon`, `Lorem ipsum`.
- Hype superlatives: `revolutionary`, `game-changing`, `supercharge`,
  `world-class`, `10x faster`, `best-in-class`, `unleash`, `next-gen`.
- Uncited benchmarks, star goals, or fabricated user counts.

## 2. Repository and Social Discoverability Metadata

Check every metadata surface before posting any public link:

- **GitHub repository description:** One concrete sentence under 160 characters
  matching the README subtitle.
- **Topic tags:** 3 to 8 lowercase hyphenated tags covering language, runtime,
  domain, and primary workflow (avoid generic filler tags).
- **Static site crawl files (when publishing docs/registry):**
  - `index.html` exists and renders primary title and description text.
  - `robots.txt` explicitly permits intended crawling without broken paths.
  - `sitemap.xml` lists live canonical URLs only.
- **OpenGraph tags in `index.html`:**
  - `og:title`: matches the project name and concise role.
  - `og:description`: plain-English summary (120 to 160 chars).
  - `og:image`: absolute or subpath-valid preview card URL that returns HTTP 200.
- **External links:** Click or verify demo, docs, issue tracker, and archive
  links; remove dead URLs and placeholder domains.

## 3. Show HN Title and Maker First Comment Template

### Title Rules

Format strictly as:

`Show HN: <Name> – <Plain-English description>`

- Maximum length: **80 characters** (hard ceiling).
- Use an en dash (`–`) surrounded by single spaces.
- Describe the concrete artifact or mechanism, not a slogan.
- Zero exclamation marks, emojis, questions, or hype adjectives.

Good examples:
- `Show HN: SkillHall – Offline registry of contract-tested agent skills` (69 chars)
- `Show HN: DiffLens – Static SQL migration lock-risk checker in Python` (68 chars)

Bad examples:
- `Show HN: Revolutionary 10x Faster AI Tool That Supercharges Your Workflow!`
- `Show HN: Check out our next-gen platform (coming soon)`

### Maker First Comment Template

Post within 2 minutes of submission so technical readers have context:

```text
Hi HN — I built <Name> because <specific problem encountered in real work>.

How it works:
- <core architectural choice 1, with file/module or constraint>
- <core architectural choice 2, e.g., offline stdlib, deterministic output>
- <how verification/testing works and what command reproduces it>

Current limitations:
- <honest limitation 1>
- <honest limitation 2>

What I would value feedback on:
- <specific design trade-off, edge case, or stress-test scenario>

Repo: <https://...>
Live demo / docs: <https://...>
License: <SPDX license>
```

## 4. Technical Community and Short Social Formats

### Technical Reddit / Forum Breakdown

Tailor one post per relevant community rather than cross-posting identical copy:

1. **Title:** Concrete engineering statement describing the built tool or
   finding.
2. **Problem context:** 2 to 3 sentences explaining what broke or felt brittle.
3. **Implementation details:** Key data flow, constraints, dependencies, and
   reproducible local command.
4. **Evidence and limits:** Real test output or sample artifact plus known
   gaps.
5. **Invitation:** Ask a focused technical question relevant to that community.

### Short Social / Release Notes Format

Keep short posts scannable in four lines:

```text
Problem: <1 concrete sentence on the failure mode or friction>
Architecture: <1 sentence on how the tool solves it and what it avoids>
Live demo: <URL>
Repo (<License>): <URL>
```

## 5. Community Launch Etiquette and Anti-Spam Rules

- **Disclose affiliation:** Clearly identify yourself as the author/maintainer.
- **No vote rigging or astroturfing:** Never ask groups to upvote, create sock
  accounts, or seed fake testimonials.
- **One thoughtful post per venue:** Space out submissions across distinct
  communities where the tool is directly on-topic.
- **Answer skeptics calmly:** Acknowledge valid trade-offs and link directly to
  source files or open issues instead of arguing defensively.
- **Never automate spam posting:** Posting scripts, mass DMs, and comment bots
  violate community rules and damage project trust.

## 6. Post-Launch Triage Checklist

During the first 24 to 48 hours after publishing:

1. **Track reproducible bugs first:** Label incoming issues with `bug`,
   `docs`, or `good first issue`; prioritize broken quickstarts immediately.
2. **Patch README friction fast:** When 2+ readers ask the same setup question,
   clarify the first 80 lines of `README.md`.
3. **Log feature requests without over-promising:** Capture scope ideas in
   issues; avoid announcing unbuilt timelines as commitments.
4. **Verify static site integrity:** Re-run `scripts/audit_launch_readiness.py`
   after hotfix commits to ensure no placeholders or broken metadata slip in.
5. **Publish a concise follow-up:** Thank contributors, link merged fixes, and
   record real lessons learned without vanity metrics.
