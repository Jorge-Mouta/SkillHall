---
name: programmatic-seo-architect
description: Convert a single-page static catalog into a crawlable programmatic static directory built for both Google Search and AI answer engines (GEO), with pre-rendered HTML pages per skill, domain, and pack, self-referential canonicals, robots.txt, sitemap.xml, build-time SVG OpenGraph cards, noindex draft gates, and strict SoftwareSourceCode and BreadcrumbList JSON-LD matching visible text. Use when designing or generating static catalog route hierarchies and crawlable directory builds. Do not use for paid search ads, off-page backlink campaigns, or prose copywriting.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "programmatic-seo,geo,static-pages,sitemap,json-ld,crawlability"
  status: "VERIFIED"
---

# programmatic-seo-architect

Turn a single-page static catalog into a crawlable programmatic static directory
optimized for search engines and AI answer engines (GEO) while keeping the
interactive JavaScript explorer intact.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Canonical catalog source records (skills, domains, curated packs, draft status).
- Output directory path (for example `_site/`) and confirmed public HTTPS base URL.
- Build template paths for skill, domain, and pack routes plus interactive explorer entry.
- Verification runner availability for static HTML, XML, and JSON-LD checks.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate catalog sources, templates, and generated `_site/` routes.
- `read_target`: inspect route generators, HTML templates, `robots.txt`, and `sitemap.xml`.
- `search_corpus`: locate duplicate titles, deprecated schemas, broken relative paths, or missing canonicals.
- `propose_diff`: prepare minimal template or generator updates for route, meta, or schema defects.
- `write_artifact`: emit pre-rendered static HTML pages, `robots.txt`, `sitemap.xml`, and SVG OpenGraph cards.
- `run_verifier`: execute `scripts/audit_seo_static.py` and capture exit status and JSON/text output.
- `verify_state`: confirm unique metadata, valid JSON-LD, resolved links, and sitemap path parity.
- `emit_report`: deliver the structured programmatic SEO architecture and audit report.

Degraded fallback: if a runner cannot execute Python checks, inspect templates
statically, label results `[STATIC-ONLY]`, and print the exact audit command.

## Execution Protocol

1. Inventory catalog records, domain groupings, packs, and draft statuses via
   `list_workspace` before generating routes.
2. Pre-render real static HTML pages alongside the interactive JS explorer:
   - Skill detail: `_site/skills/<domain>/<name>/index.html`
   - Domain hub: `_site/domains/<domain>/index.html`
   - Curated pack: `_site/packs/<pack>/index.html`
   Include substantive visible content on initial HTML delivery so crawlers and
   answer engines do not depend on client-side hydration.
3. Emit deterministic head metadata on every indexable page:
   - Unique, non-empty `<title>` and unique `<meta name="description">`
   - Self-referential `<link rel="canonical">` matching the page URL
   - Static build-time SVG OpenGraph social cards with descriptive alt text
   - `<meta name="robots" content="noindex,follow">` on thin or unverified drafts
4. Emit strict JSON-LD (`SoftwareSourceCode` on skill pages and `BreadcrumbList`
   on all directory routes) whose fields mirror ONLY visible on-page text.
   Reject deprecated `FAQPage` and `HowTo` schemas outright.
5. Generate `robots.txt` pointing to the canonical `sitemap.xml`, and emit
   `sitemap.xml` listing only indexable canonical URLs (excluding `noindex` drafts).
6. Run `run_verifier` with `scripts/audit_seo_static.py --site-dir <dir> --format json`
   (or `--dry-run --format json` first to preview discovered files) and confirm
   exit code `0` with zero blockers.

## STOP and Escalation Rules

- `STOP` if the public HTTPS base URL is missing when generating canonical links,
  `robots.txt`, or `sitemap.xml` entries; never invent placeholder origins.
- `STOP` if JSON-LD properties assert claims, ratings, or facts absent from
  visible on-page HTML text, or if deprecated `FAQPage` / `HowTo` types appear.
- `STOP` if thin or unverified draft records would be emitted as indexable pages
  without `<meta name="robots" content="noindex,follow">`.
- `STOP` if internal `href`/`src` links fail to resolve to files inside `_site/`
  or if `sitemap.xml` references URLs with no matching generated file.
- `ESCALATE` if hosting redirects, base-path routing, or CDN headers outside the
  repository prevent static directory indexing.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Programmatic SEO architecture report

### Route surface and crawl posture
- Site directory, base URL, counts for skill/domain/pack/noindex pages, sitemap entries

### Audit findings
| ID | Severity | Check | File | Evidence | Minimal fix |
|---|---|---|---|---|---|

### Verification evidence
- Command: `scripts/audit_seo_static.py --site-dir <dir> --format json` and raw exit code/summary, or `[STATIC-ONLY]`

### Escalations and risks
- `[ESCALATE]`, `STOP`, or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If Python execution is unavailable, inspect HTML templates and `sitemap.xml`
  manually and mark results `[STATIC-ONLY]`.
- If a prior session compacts mid-build, perform post-compaction disk
  re-anchoring: re-list `_site/` routes, re-read `sitemap.xml` and canonical
  templates from disk, and re-run `scripts/audit_seo_static.py --dry-run --format json`
  before editing or reporting counts.
- If compact table rendering fails on a small tier, emit tagged lines:
  `FINDING: <id> | SEV: <sev> | CHECK: <check> | FILE: <path> | FIX: <fix>`

## Promotion Gate

`[UNVALIDATED-DRAFT]` may not be removed until all of the following hold:

- static lint passes with 0 blockers
- trigger suite meets Gate 2 cardinality and 0.90 validation thresholds
- at least 3 repeat runs pass on deterministic graders
- at least 2 held-out fixtures and 1 regression fixture pass
- zero `[BLOCKER-STATIC]`, `[BLOCKER-PORTABILITY]`, `[BLOCKER-SECURITY]`, or
  `[BLOCKER-DRIFT]` findings

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
