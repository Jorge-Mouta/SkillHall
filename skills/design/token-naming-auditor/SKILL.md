---
name: token-naming-auditor
description: "Audits design-system tokens (color, spacing, radius, motion, elevation, typography) for inconsistent raw-versus-semantic naming and proposes canonical semantic role aliases with deprecation mappings Use when a design system mixes raw palette names like blue-500 with component-specific names like button-blue and unnamed sizes, making theming and component contracts unpredictable Do not use for designing new CSS color ramps from scratch (route to design/web-color-architect), maintaining code component props (route to code/component-library-maintainer), or drawing logo vectors."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "design-tokens,naming-taxonomy,semantic-aliases,token-governance,canonical-naming"
  status: "VERIFIED"
---

# Token Naming Auditor

Tokens are a public naming API. `blue-500` says how something looks today; `color-action-primary` says what role it plays tomorrow. Audit naming layers and map raw usages to semantic aliases without breaking consumers overnight. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Token inventory export (token names, current values hex/px/ms, and current consumers/component bindings if known)
- Intended taxonomy layers or naming convention rules for the design system
- Component/theme contexts (light/dark themes, brand variants, deprecated tokens)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to find duplicate-value tokens (two different names holding identical value used in conflicting contexts) and semantic-synonym duplicates.
- - `propose_diff` to produce old-token -> canonical-alias mapping tables with deprecation notices.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Classify every token into naming layer: **Global/Primitive** (raw palette scale `blue-500`, spacing number `space-16`), **Semantic/Role** (meaning-based `color-bg-surface`, `color-action-primary`, `space-stack-sm`), or **Component** (scoped `button-primary-bg`, `card-padding`) — flag taxonomy violations where raw primitive names are bound directly inside semantic/component layers without role aliases (`PRIMITIVE_LEAK_IN_SEMANTIC`) or component names used across unrelated components (`COMPONENT_TOKEN_OVERREACH`).
2. Audit naming grammar consistency: check segment order pattern (propose standard `<category>-<concept>-<variant>-<state>` or house pattern e.g. `color-text-on-action` vs mixed `text-color-white-on-blue`) — flag mixed word order (`bg-hover-button` vs `button-bg-hover`), abbreviation drift (`bg` vs `background`, `clr` vs `color`), unit encoding in token names (`space-16` vs `spacing-md` — note numeric `space-16` bakes px value into name so renaming needed if spacing changes), and theme-specific names (`dark-bg`, `light-text`) inside theme-agnostic semantic layer (`THEME_LEAK_IN_NAME`).
3. Find semantic duplicate and conflict pairs via `search_corpus`: (a) same value, multiple names (`#2563EB` named `blue-600`, `brand-primary`, `button-blue`, `link-color`) — distinguish legitimate single-primitive referenced by multiple *context-specific* semantic aliases (GOOD: `color-action-primary` and `color-link` may intentionally diverge later!) from unstructured duplicate semantic tokens with identical meaning (`REDUNDANT_SEMANTIC_ALIAS`), and (b) near-same semantic intent holding conflicting values across two token names (`color-danger` `#DC2626` vs `color-error` `#EF4444` both used for form errors -> `SEMANTIC_CONFLICT` — pick one canonical concept or document intentional distinct roles!).
4. Propose canonical alias map respecting canonical naming hygiene: lowercase kebab-case, consistent category prefix (`color-`, `space-`, `radius-`, `motion-`, `elevation-`, `font-`), no vendor tokens, no value literals inside semantic names (`color-brand-500` semantic mixing number? keep `500` only in primitive layer), and clear state suffix (`-hover`, `-focus`, `-disabled`).
5. Plan non-breaking migration: never delete or silently rename published tokens — keep old token as deprecated alias pointing to new canonical token value (`alias: var(--new-canonical)`), write `propose_diff` mapping table (`Old token -> Canonical token | Change type (pure alias / value conflict requires review) | Deprecation note`), and flag consumer migration order (primitives -> semantic aliases -> component aliases -> deprecate redundant names after consumer usage = 0).
6. Verify via `verify_state` that every proposed alias mapping resolves to an explicit value (no unresolved alias chains or cycles like `--a` -> `--b` -> `--a`!) and that value-changing merges (SEMANTIC_CONFLICT merges that alter color/px for existing consumers) are separated from zero-visual-change pure renames so visual regressions aren't smuggled in.

## STOP and escalation
- STOP before renaming or removing existing published tokens without alias/deprecation path — breaking token renames break downstream themes and code.
- Never silently merge two `SEMANTIC_CONFLICT` tokens with different hex/px values as a 'pure rename' — classify value change explicitly as visual change requiring design sign-off.
- STOP before creating circular token references (`token-a` referencing `token-b` referencing `token-a`) — verify alias graph is acyclic.
- ESCALATE to design-system owner when two teams use the same semantic token name for different brand purposes and cannot share a value.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Token Layer Inventory & Grammar Findings (`PRIMITIVE_LEAK_IN_SEMANTIC`, `COMPONENT_TOKEN_OVERREACH`, `THEME_LEAK_IN_NAME`, `VALUE_LITERAL_IN_NAME`)
- Semantic Duplicate & Conflict Table (`REDUNDANT_SEMANTIC_ALIAS` vs `SEMANTIC_CONFLICT` with exact differing values)
- Migration Mapping Table (`propose_diff`): Old token -> Canonical alias, change type (`PURE_ALIAS` zero visual delta vs `VALUE_CHANGE_REVIEW` visual delta!), deprecation note
- Acyclic Alias Graph check result and staged non-breaking rollout order
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If consumer bindings are unknown, mark migration risk on component aliases as `[CONSUMERS-UNKNOWN]` and require code search (`search_corpus` in consumer repos) before deprecation.
- When tokens are exported from multiple files without unified format (CSS vars + JSON + SCSS), normalize into one token table and keep original file path per row.
- For very large token sets (>500), audit by category batches (color first, then space/typography, then motion/elevation) and maintain cross-category convention consistency table on disk.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
