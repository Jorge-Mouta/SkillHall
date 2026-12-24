---
name: link-integrity-auditor
description: "Audits Markdown and HTML link graphs for broken targets, dead anchor fragments, redirect chains, soft-404s, and canonical URL drift across docs, sites, and sitemaps Use when checking a documentation set, static site, or README collection for broken links, missing heading anchors, redirect loops, or links pointing to moved pages before publishing or after a slug migration Do not use for auditing SEO metadata, OpenGraph cards, or sitemap XML structure (route to design/technical-seo-auditor), checking manuscript or citation cross-references (route to writing/cross-reference-integrity), building programmatic landing pages (route to ops/programmatic-seo-architect), or auditing release artifacts (route to ops/package-artifact-auditor)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "link-integrity,dead-anchors,redirect-chains,soft-404,docs-health"
  status: "VERIFIED"
---

# Link Integrity Auditor

Links break silently at anchors, redirects, and soft-404s even when the page still returns 200; extract every target, resolve it against the actual route and heading index, and report exact source locations. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Markdown and HTML source files or a built site directory, plus the base URL or domain
- Redirect map or redirect configuration if available, and the sitemap if available
- Network-probe permission and allowed external domains, or offline mode

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `extract_links` to extract every internal and external link target with source file and line.
- - `resolve_target` to resolve a link against local files, heading anchors, and route rules.
- - `probe_url` to check HTTP status, redirect hops, and final URL when network probing is allowed.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Extract the Link Inventory: collect every href and src target from Markdown and HTML with source file and line, classifying internal relative, internal absolute, fragment-only, and external links; normalize URL encoding and strip tracking query parameters for comparison while keeping the original target.
2. Resolve Internal Targets: map internal paths to actual files and routes including clean URLs and trailing-slash canonical form; missing files are `BROKEN_LINK`; case mismatches and backslash paths are `PATH_CASE_MISMATCH`; missing downloads or assets are `BROKEN_ASSET`.
3. Validate Anchor Fragments: build a heading and ID index per target page and check fragment targets exist using host slug rules, duplicate-heading suffixes, and case; missing anchors are `DEAD_ANCHOR`, which are the most common silent break after heading renames.
4. Check Redirects and Chains: for redirect configs or probed URLs detect multi-hop chains, loops (`REDIRECT_LOOP`), redirects to 404 targets, and internal links still pointing at old redirected paths instead of final URLs (`STALE_REDIRECT_LINK`).
5. Detect Soft-404s and Placeholder Links: flag links returning 200 with not-found content markers or empty shells (`SOFT_404`), leftover localhost or example domains in production docs (`PLACEHOLDER_LINK`), and http links on an https site (`MIXED_CONTENT_LINK`).
6. Respect Offline and Network Mode: when probing is allowed record status code, final URL, redirect chain, and check time per external URL; when offline verify only internal links and mark external reachability `[UNRESOLVED]` rather than assuming valid.
7. Emit the Link Audit Receipt: summary counts (total, internal, external, broken, dead anchors, stale redirects, soft-404s), table of every defect with source file and line, target, defect code, and suggested replacement from verified routes, plus status `PASS` / `FAIL` / `[UNRESOLVED]`.

## STOP and escalation
- STOP before reporting PASS if any internal link or anchor fragment is unresolved; list exact source file and line for every defect.
- Never fabricate replacement URLs; only suggest replacements found in the supplied route map, redirect config, or verified redirect target.
- Do not claim external URLs are reachable unless actually probed; mark offline checks `[UNRESOLVED]`.
- Do not crawl or fetch pages outside supplied domains or perform aggressive requests; respect rate limits and site policies.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Link Inventory summary (total, internal, external, fragment-only)
- Defect table with codes `BROKEN_LINK`, `BROKEN_ASSET`, `PATH_CASE_MISMATCH`, `DEAD_ANCHOR`, `REDIRECT_LOOP`, `STALE_REDIRECT_LINK`, `SOFT_404`, `PLACEHOLDER_LINK`, `MIXED_CONTENT_LINK`
- Source-located evidence (file and line to target) and suggested replacements from verified routes
- Final status `PASS` / `FAIL` / `[UNRESOLVED]` with offline-probe caveats
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If no route map or built site is supplied, audit source links that resolve locally and mark route-dependent checks `[UNRESOLVED]`.
- If external probing is not allowed, verify internal targets and anchors and mark external reachability `[UNRESOLVED]`.
- If heading slug rules differ from defaults, record the assumed rule set and flag uncertain anchors `[UNRESOLVED]`.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
