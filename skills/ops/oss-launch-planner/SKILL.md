---
name: oss-launch-planner
description: Plan, audit, and package ethical, anti-hype launches for open-source developer tools and static registries across GitHub, Hacker News (Show HN), technical Reddit communities, and developer social channels. Audits above-the-fold README conversion, repository and OpenGraph discoverability, and drafts honest Show HN titles and Maker First Comments while blocking hype buzzwords, placeholders, and fabricated metrics. Use when preparing an OSS repository launch, Show HN post, release announcement, or launch-readiness audit. Do not use for paid ad campaigns, automated spam posting or astroturfing, pricing or licensing revenue modeling, or UI CSS layout engineering.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "launch,open-source,readme,show-hn,distribution,developer-marketing"
  status: "VERIFIED"
---

# oss-launch-planner

Plan, audit, and package ethical, anti-hype launches for open-source developer
tools and static registries across GitHub, Show HN, technical Reddit
communities, and developer social channels. Every claim must map to a verifiable
artifact, metric, or live link in the repository.

## Inputs Expected

- Target repository path (default `.`) containing `README.md`, license file, and source artifacts.
- Optional built static site directory (for example `_site`) containing `index.html`, `robots.txt`, `sitemap.xml`, and OpenGraph metadata.
- Verified facts only: repository URL, live demo/docs URL, real benchmark commands, current limitations, and license name.
- Intended launch channels (GitHub release, Show HN, technical Reddit, or short social notes).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate repository root files, `README.md`, license text, and optional static site output.
- `read_target`: inspect `README.md`, release notes, `index.html` head tags, `robots.txt`, and `sitemap.xml`.
- `search_corpus`: locate placeholder strings, hype superlatives, external demo links, and verified capability claims.
- `run_verifier`: execute `scripts/audit_launch_readiness.py` and capture exit status and structured findings.
- `propose_diff`: draft minimal README, metadata, and launch-copy revisions grounded in repository facts.
- `write_artifact`: produce the launch kit artifact (Show HN, community post, release/social notes) when requested.
- `verify_state`: confirm zero `CRITICAL` readiness blockers, valid Show HN title length, and zero unverified claims.
- `emit_report`: deliver the structured launch-readiness report and channel-tailored anti-hype kit.

## Execution Protocol

1. Load `references/dev-launch-playbook.md` for above-the-fold README criteria,
   Show HN title and Maker First Comment templates, community etiquette, and
   post-launch triage steps.
2. Inventory the repository with `list_workspace` and run `run_verifier`:
   - `python scripts/audit_launch_readiness.py <repo-dir> --dry-run --format json`
   - `python scripts/audit_launch_readiness.py <repo-dir> --site-dir <dir> --format json`
   Omit `--site-dir` when no built static site exists.
3. Audit **above-the-fold README conversion** via `read_target` and
   `search_corpus`:
   - Plain-English 1-sentence H1/subtitle value proposition.
   - Live demo, docs link, or visual proof asset.
   - Copy-paste 30-second quickstart fenced code block within the first 80 lines.
   - Concrete architectural differentiators backed by repository evidence.
   - Explicit current limitations (radical honesty) and open-source license stance.
4. Audit **repository and social discoverability**:
   - Concise GitHub description (under 160 chars) and 3-8 accurate topic tags.
   - OpenGraph metadata (`og:title`, `og:description`, `og:image`), `robots.txt`, and `sitemap.xml` when a static site is published.
   - Clean, working external URLs with zero placeholder stubs.
5. Package the **channel-tailored anti-hype launch kit** using the playbook:
   - **Show HN:** `Show HN: <Name> – <Plain-English description>` (`<= 80` chars, zero buzzwords) plus Maker First Comment (who built it and why, how it works technically, what concrete feedback is requested).
   - **Technical Reddit / Communities:** engineering-first breakdown grounded in verifiable artifacts; never propose astroturfing or mass cross-posting.
   - **Short Social / Release Notes:** problem -> architecture -> live demo URL -> repo URL.
6. Verify every draft against anti-hype rules (zero fabricated stars, users, or
   benchmarks; zero banned superlatives) via `verify_state`, re-run
   `scripts/audit_launch_readiness.py` after any edits, and deliver via `emit_report`.

## STOP and Escalation Rules

- `STOP` if asked to fabricate user counts, star counts, testimonials, uptime claims, or benchmark numbers not backed by reproducible workspace artifacts.
- `STOP` if asked to automate spam posting, astroturfing, vote manipulation, fake engagement accounts, or unsolicited mass cross-posting.
- `STOP` if `README.md` is missing, lacks an H1, or contains placeholder text (`TBD`, `TODO`, `Coming soon`, `Lorem ipsum`) in a release-ready package.
- `STOP` if launch copy contains hype superlatives (`revolutionary`, `game-changing`, `10x`, `supercharge`, `best-in-class`, `world-class`, `unleash`, `next-gen`) or clickbait titles.
- `STOP` after context compaction or handoff until you re-anchor against on-disk `README.md`, `index.html`, and raw `scripts/audit_launch_readiness.py` output.
- `ESCALATE` when public launch timing, trademark/naming conflicts, or disclosure of known security issues requires maintainer sign-off.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Perform all README,
  placeholder, buzzword, and static-site metadata checks manually using
  `read_target`, label results `[STATIC-ONLY]`, and print the exact
  `python scripts/audit_launch_readiness.py <repo-dir> --format json` command.
- **Small context window or table formatting drift:** Emit tagged lines instead
  of Markdown tables:
  `CHECK: <id> | SEVERITY: <CRITICAL|MODERATE|PASS> | TARGET: <file> | ACTION: <fix>`
- **Post-compaction re-anchoring:** Re-read `README.md`, any modified launch
  artifact, and the latest `scripts/audit_launch_readiness.py` JSON output via
  `read_target` and `verify_state` before asserting readiness or editing copy.

## Output Contract

```markdown
## OSS launch readiness report

### Target and verification status
- Repo dir, optional `--site-dir`, exit code, counts (`CRITICAL`, `MODERATE`, `PASS`), or `[STATIC-ONLY]`

### Readiness findings
| ID | Severity | Target | Evidence | Minimal fix |
|---|---|---|---|---|

### Repository and social discoverability
- GitHub description (<= 160 chars), topic tags, OG meta status, `robots.txt`, `sitemap.xml`, external link check

### Channel-tailored launch kit
- **Show HN:** Title (`<= 80` chars) + Maker First Comment (who/why, technical design, feedback requested)
- **Technical community post:** Engineering breakdown + verifiable artifacts
- **Short social / release notes:** Problem -> architecture -> live demo -> repo URL

### Escalations and risks
- `[ESCALATE]`, `STOP`, or explicit current limitations disclosed, or `none`

### Next step
- one concrete action
```

## Gotchas

- Burying the quickstart command beneath long philosophy paragraphs loses technical readers before they understand what the tool does.
- Using Show HN titles longer than 80 characters or adding superlatives triggers immediate community skepticism and moderation edits.
- Cross-posting identical promotional copy across unrelated subreddits reads as spam and harms long-term maintainer reputation.
- Omitting current limitations invites distrust during live Q&A; naming real gaps upfront earns higher-signal technical feedback.
- Launching a static registry without `og:title`, `og:description`, and `og:image` leaves bare links across social and chat previews.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
