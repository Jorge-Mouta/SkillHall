---
name: technical-seo-auditor
description: Audit and optimize static and client-rendered web pages for search engine and social crawler discoverability, including canonical metadata, raster OpenGraph and Twitter cards, safely serialized JSON-LD structured data, robots.txt and XML sitemaps, non-JS fallback content, and subpath-safe asset hygiene. Use when reviewing HTML templates, build outputs, social preview metadata, structured data blocks, or crawl configuration. Do not use for keyword stuffing, paid ad campaigns, link-building outreach, or long-form marketing copywriting.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "seo,metadata,json-ld,sitemap,crawlability,opengraph"
  status: "VERIFIED"
---

# technical-seo-auditor

Audit and optimize static and client-rendered web pages for search engine and
social crawler discoverability. Ground every finding in exact file paths, line
ranges, tag selectors, and deterministic verification evidence.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Target web files (HTML templates, static output pages, build generators, `robots.txt`, `sitemap.xml`, and social image assets).
- Canonical public site base URL (required for absolute `canonical`, `og:url`, `og:image`, and `sitemap.xml` `<loc>` entries).
- Deployment path assumptions (root domain or subpath prefix) and rendering mode (static HTML or client-hydrated).
- Optional brand or schema preferences (`WebSite`, `DataCatalog`, `ItemList`, or page-level title template).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate HTML templates, generated pages, crawl files, and social preview assets in scope.
- `read_target`: inspect metadata tags, JSON-LD blocks, `robots.txt`, `sitemap.xml`, and build scripts with line numbers.
- `search_corpus`: locate meta tags, canonical links, `og:image` paths, `application/ld+json` blocks, headings, and external URLs.
- `check_ref`: validate title/description length ranges, Schema.org types, XML syntax, and escaping rules.
- `propose_diff`: prepare minimal patches for metadata, social tags, structured data, or relative asset paths.
- `write_artifact`: generate missing crawl files (`robots.txt`, `sitemap.xml`) or updated static fallback output when authorized.
- `run_verifier`: execute XML, JSON-LD, HTML metadata, or build verification checks and capture raw logs.
- `verify_state`: assert zero blocker defects, valid escaping, and subpath-safe relative runtime references.
- `emit_report`: deliver the structured technical SEO audit report with severity and evidence.

Degraded fallback: if live crawler preview tools or network fetchers are
unavailable, perform deterministic static parsing, mark runtime crawler checks
`[STATIC-ONLY]`, and list manual preview checks required after deployment.

## Execution Protocol

1. Inventory templates, generated HTML, crawl files, and image assets via
   `list_workspace`; locate existing meta, canonical, OpenGraph, and JSON-LD
   declarations via `search_corpus`.
2. Audit canonical and core metadata: verify `<html lang>`, unique `<title>`
   (50-60 chars), `<meta name="description">` (120-160 chars), absolute
   `<link rel="canonical">`, and intentional `<meta name="robots">` directives.
3. Audit social preview cards: verify OpenGraph (`og:title`, `og:description`,
   `og:type`, `og:url`, `og:image`) and Twitter Card (`summary_large_image`).
   Require a raster PNG or JPEG `og:image` with `og:image:width`,
   `og:image:height`, and `og:image:alt` because major social crawlers ignore
   SVG preview images.
4. Audit structured data: parse every `<script type="application/ld+json">`
   block via `check_ref` and `run_verifier`, verify Schema.org structure
   (`WebSite`, `DataCatalog`, or `ItemList`), and confirm `</` is escaped
   (e.g., `<\/`) to prevent script-tag breakout.
5. Audit crawlability and non-JS fallback: verify `robots.txt` declares a valid
   absolute `Sitemap:` URL, `sitemap.xml` parses as valid XML with canonical
   `<loc>` entries, pages keep a single `<h1>` semantic landmark hierarchy, and
   JS-hydrated catalogs ship a build-time `<noscript>` static content fallback.
6. Audit subpath and performance hygiene: keep runtime CSS, JS, and API fetch
   paths relative for subpath hosting, flag render-blocking external CDNs, and
   confirm deterministic checks cover XML, JSON-LD, and core meta tags.
7. Record each finding with `file:line`, observed value, violated rule,
   severity (`[BLOCKER-SEO]`, `[MAJOR-SEO]`, `[MINOR-SEO]`), and minimal fix via
   `propose_diff`; apply new crawl files via `write_artifact` only when base URL
   inputs are confirmed and within scope.

## STOP and Escalation Rules

- `STOP` if the canonical public site base URL is missing when generating or
  validating absolute `canonical`, `og:url`, `og:image`, `robots.txt`, or
  `sitemap.xml` URLs.
- `STOP` if fake metrics, fabricated review/rating schema, cloaking, or keyword
  stuffing are requested.
- `STOP` if no HTML templates, build outputs, or crawl files exist in scope.
- `ESCALATE` if hosting headers, redirects, or CDN rules block crawler access
  outside owned repository paths.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Technical SEO audit

### Scope and base URL
- Files inspected, canonical base URL, rendering mode, and subpath context

### Findings
| ID | Severity | Area / Rule | File:Line | Evidence | Minimal fix |
|---|---|---|---|---|---|

### Crawlability and structured data checklist
- Metadata / OpenGraph raster image / JSON-LD escaping / robots.txt / sitemap.xml / noscript fallback / subpath hygiene

### Verification evidence
- Automated XML/JSON-LD/meta check command and raw result, or `[STATIC-ONLY]`

### Escalations and risks
- `[ESCALATE]`, `STOP`, or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If live HTTP status, robots directives, or social-card scrapers cannot be
  queried, run static file checks and tag live crawler checks `[STATIC-ONLY]`.
- If raster image dimensions cannot be inspected without image libraries, mark
  dimension verification `[UNCERTAIN]` and cite the asset path.
- If compact table rendering fails on a small tier, emit tagged lines:
  `FINDING: <id> | SEV: <sev> | LOC: <file:line> | RULE: <rule> | FIX: <fix>`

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
- `fixtures/svg-only-og-image.md`
- `fixtures/missing-crawl-files.md`
- `fixtures/invalid-jsonld.md`
- `fixtures/expected.json`
