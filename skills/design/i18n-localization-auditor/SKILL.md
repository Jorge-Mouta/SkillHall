---
name: i18n-localization-auditor
description: Audit internationalization (i18n) translation bundles (.json locale files) and UI markup or templates for missing locale keys versus the base locale, extra orphan keys, empty or untranslated strings, broken interpolation placeholder mismatches ({count} vs {n} or missing), HTML tag mismatches inside translations, invalid JSON syntax, and missing dir="auto" or logical CSS properties for RTL readiness. Use when reviewing locale JSON bundles, translation PRs, or RTL layout readiness. Do not use for auditing WCAG color contrast ratios, editing English developer marketing copy for hype words, auditing mobile tap-target sizes, or auditing backend API contracts.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "i18n,localization,l10n,translations,rtl,locale,json"
  status: "VERIFIED"
---

# i18n-localization-auditor

Audit internationalization (`i18n`) JSON translation bundles and UI markup for parity gaps, broken placeholders, untranslated copy, malformed markup, and RTL layout readiness. Combine deterministic locale-bundle diffing with targeted review of template directionality and CSS logical properties.

## Inputs Expected

- Target directory (`<locales-dir>`) containing `<locale>.json` files (for example `en.json`, `es.json`, `ar.json`), plus the base locale code (`--base-locale`, default `en`).
- Optional UI markup/template or stylesheet paths when auditing `dir="auto"` / `dir="rtl"` and logical CSS properties.
- Optional glossary or do-not-translate term list (brand names, technical identifiers, product acronyms).

## Abstract Capability Contract

- `list_workspace`: enumerate locale `.json` files and relevant UI template/stylesheet paths without mutating files.
- `read_target`: inspect base and secondary locale bundles, markup `dir` attributes, and directional CSS rules.
- `search_corpus`: locate where translation keys are referenced in code or templates before removing orphan keys or renaming placeholders.
- `run_verifier`: execute `scripts/audit_i18n_bundles.py` in `--dry-run` or strict mode to produce deterministic parity findings.
- `propose_diff`: emit minimal key additions, placeholder repairs, tag fixes, or RTL logical-property replacements; never fabricate translations silently.
- `verify_state`: confirm target paths, raw verifier JSON output, and key/placeholder parity after edits or compaction.
- `emit_report`: deliver a prioritized audit verdict (`PASS`, `FAIL`, `BLOCKED`) with severity-ranked findings and safe remediation steps.

## Execution Protocol

1. Load `references/i18n-localization-checklist.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, placeholder parsing rules, HTML balance checks, and RTL readiness checklist.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_i18n_bundles.py <locales-dir> --base-locale en --dry-run --format json`
   - Pass `--min-untranslated-len <int>` (default `20`) only when project conventions require a different threshold for flagging identical long strings.
   - To enforce a non-zero CI gate on `CRITICAL` findings, re-run without `--dry-run`: `python scripts/audit_i18n_bundles.py <locales-dir> --base-locale en --format json`.
3. Review deterministic bundle parity findings:
   - Fix `INVALID_JSON` syntax or non-object root payloads before comparing keys.
   - Restore `MISSING_LOCALE_KEY` and `EMPTY_TRANSLATION` entries so users do not see raw keys or blank UI labels.
   - Repair `PLACEHOLDER_MISMATCH` (`{var}`, `{{var}}`, `%s`, `%d`) and `HTML_TAG_MISMATCH` so runtime formatters and markup stay valid.
   - Confirm `EXTRA_ORPHAN_KEY` entries via `search_corpus` before proposing deletion.
   - Review `UNTRANSLATED_LONG_STRING` findings against the project's do-not-translate glossary.
4. When UI templates or stylesheets are supplied, inspect RTL readiness via `read_target`:
   - Check root `<html lang="..." dir="...">` wiring for RTL locales (`ar`, `he`, `fa`, `ur`) and `dir="auto"` on user-generated content blocks.
   - Flag physical CSS directional rules (`margin-left`, `padding-right`, `left`, `right`, `text-align: left`) and suggest logical equivalents (`margin-inline-start`, `padding-inline-end`, `inset-inline-start`, `text-align: start`).
5. Present a prioritized remediation plan without inventing unreviewed human translations for missing copy.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt automatic edits or release sign-off instead of guessing when:

1. **Missing or invalid base locale**: `<locales-dir>` does not exist, has no `.json` files, or the requested `--base-locale` file is missing or cannot be parsed.
2. **Fabricated translations requested**: Never silently invent or machine-translate missing customer-facing copy as final production strings without flagging them for translator review.
3. **Orphan key deletion without reference check**: Do not propose deleting `EXTRA_ORPHAN_KEY` entries until `search_corpus` confirms they are unused across runtime templates and dynamic key builders.
4. **Placeholder contract ambiguity**: When base and target disagree on variable names or plural forms and runtime caller arguments are unavailable, stop and escalate rather than guessing which name is canonical.
5. **Post-compaction drift**: During multi-locale audits or after context compaction, stop before approving edits until findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/i18n-localization-checklist.md` manually across supplied base and target JSON payloads, print `python scripts/audit_i18n_bundles.py <locales-dir> --base-locale en --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or many locales:** Audit one secondary locale per pass against the base locale and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOCALE: <code> | KEY: <dot.path> | FIX: <minimal action>`
- **Post-compaction re-anchoring:** After compaction or interrupted multi-locale reviews, re-anchor via `read_target` on the base locale file, active target locale files, and saved audit output, and re-run `verify_state` before proposing further changes.

## Output Contract

```markdown
## i18n & Localization Audit - <target>

### Verdict & Summary
- Verdict: `PASS` | `FAIL` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Base locale: `<base>` | Locales audited: `<list>`
- Counts: `locales=<n> | base_keys=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Locale | Key / Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Blocking bundle fixes (`CRITICAL`)**: invalid JSON, missing keys, empty strings, placeholder and HTML tag mismatches.
2. **Parity & hygiene (`MODERATE` / `MINOR`)**: verify orphan keys via `search_corpus`; route untranslated long strings to translators.
3. **RTL readiness**: `dir="auto"` / `dir="rtl"` and logical CSS property updates where templates were audited.
4. **Verification**: re-run `python scripts/audit_i18n_bundles.py <locales-dir> --base-locale <base> --format json`.

### Escalations & Gaps
- Any `[ESCALATE]` items, unreviewed machine-draft strings, or omitted UI/CSS files.
```

## Gotchas

- Never double-count double-brace placeholders (`{{name}}`) as both `{{name}}` and `{name}` when comparing interpolation sets.
- Placeholder order often legitimately changes across languages for grammar; compare placeholder token counts/multisets, not raw left-to-right string positions.
- Identical short strings (`OK`, `Email`, `API`, `Version`) and brand names frequently match the base locale intentionally; limit untranslated-string noise with `--min-untranslated-len`.
- Treating missing locale keys as harmless because of runtime fallback hides untranslated UI and breaks placeholder consistency during release localization.
- Adding `dir="rtl"` alone does not flip physical `margin-left` / `padding-right` CSS rules; migrate layout spacing to logical properties (`inline-start` / `inline-end`).
