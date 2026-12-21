# i18n and Localization Checklist

Reference taxonomy, bundle parity rules, placeholder validation guidance, and RTL readiness checklist for `i18n-localization-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Key Flattening and Bundle Parity](#key-flattening-and-bundle-parity)
- [Interpolation Placeholder Rules](#interpolation-placeholder-rules)
- [HTML Tag Safety in Translations](#html-tag-safety-in-translations)
- [RTL Layout and Logical CSS Readiness](#rtl-layout-and-logical-css-readiness)
- [Untranslated String Thresholds and Glossary Exemptions](#untranslated-string-thresholds-and-glossary-exemptions)

## Severity Taxonomy

| Severity | Definition | Finding Codes | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Broken bundle syntax, missing/empty user-facing copy, malformed placeholders, or mismatched inline HTML tags that break runtime rendering. | `INVALID_JSON`, `MISSING_LOCALE_KEY`, `EMPTY_TRANSLATION`, `PLACEHOLDER_MISMATCH`, `HTML_TAG_MISMATCH` | Fail CI gate and block release until resolved or formally escalated. |
| `MODERATE` | Structural drift between base and secondary locales that risks dead code or silent divergence. | `EXTRA_ORPHAN_KEY` | Verify runtime callers via `search_corpus` before removing. |
| `MINOR` | Potential untranslated copy or low-risk localization hygiene signal needing human translator review. | `UNTRANSLATED_LONG_STRING` | Route to translator review or mark as an intentional glossary term. |

## Key Flattening and Bundle Parity

- **Root structure:** Each locale file must be valid UTF-8 JSON (without BOM) whose root value is a JSON object (`{ ... }`). Arrays, scalars, or malformed JSON trigger `INVALID_JSON`.
- **Recursive flattening:** Flatten nested JSON objects into dot-separated key paths (for example `checkout.summary.total`) while preserving leaf values (strings, numbers, booleans, lists).
- **Missing keys (`MISSING_LOCALE_KEY`):** Every leaf key present in `--base-locale` must exist in every secondary locale.
- **Extra orphan keys (`EXTRA_ORPHAN_KEY`):** Keys present in a secondary locale but absent from the base locale should be checked for dynamic references (`t("prefix." + key)`) via `search_corpus` before deletion.
- **Empty strings (`EMPTY_TRANSLATION`):** Values that are `""` or whitespace-only when the base locale value is non-empty must be flagged as `CRITICAL`.

## Interpolation Placeholder Rules

Compare interpolation token multisets (sorted lists preserving multiplicity) between base and target strings so translators may reorder tokens for natural grammar without false positives:

- **Double-brace tokens:** `{{name}}`, `{{count}}` (common in i18next, Handlebars, Vue-i18n). Parse these first and mask them before scanning single braces so they are never double-counted.
- **Single-brace tokens:** `{count}`, `{userName}`, `{0}` (common in FormatJS / ICU / Python `.format`).
- **Printf tokens:** `%s`, `%d` (common in gettext, mobile bundles, and legacy JSON catalogs).
- **Failure modes:**
  - Renamed placeholder: `{count}` in `en.json` vs `{n}` in `es.json` -> `PLACEHOLDER_MISMATCH`.
  - Dropped placeholder: `"Hello {name}"` vs `"Hola"` -> `PLACEHOLDER_MISMATCH`.
  - Duplicated or stray placeholder: `"Saved {count}"` vs `"Guardado {count} {count}"` -> `PLACEHOLDER_MISMATCH`.
- Always check runtime caller code before changing placeholder names when base and target conflict.

## HTML Tag Safety in Translations

- Compare opening and closing inline tag names (such as `<strong>`, `<em>`, `<a>`, `<br>`) between base and target strings.
- Self-closing void tags (`<br>`, `<br/>`, `<hr>`) do not require a closing counterpart, but their tag counts should still match when layout depends on them.
- Flag unclosed tags, stray closing tags, or newly introduced tags (for example an unexpected `<script>` or `<a>` absent from base) as `HTML_TAG_MISMATCH` (`CRITICAL`).
- Avoid storing untrusted HTML inside translation bundles when component interpolation (such as `<Trans>` / named slot components) can keep markup in code.

## RTL Layout and Logical CSS Readiness

When UI markup or stylesheets are available alongside locale bundles:

- **Document direction:** Set `<html lang="..." dir="rtl">` dynamically for RTL locales (`ar`, `he`, `fa`, `ur`, `dv`, `ps`, `yi`) and `dir="ltr"` otherwise.
- **Mixed-direction user content:** Apply `dir="auto"` to inputs, comments, usernames, titles, and dynamic text containers whose direction cannot be predicted at build time.
- **Logical CSS properties (replace physical directions):**
  - `margin-left` / `margin-right` -> `margin-inline-start` / `margin-inline-end`
  - `padding-left` / `padding-right` -> `padding-inline-start` / `padding-inline-end`
  - `left` / `right` -> `inset-inline-start` / `inset-inline-end`
  - `text-align: left` / `right` -> `text-align: start` / `end`
  - `border-left` / `border-right` -> `border-inline-start` / `border-inline-end`
- Mirror directional icons (back/forward arrows, chevrons) in RTL contexts, but do not mirror clocks, media playback controls, or checkmarks.

## Untranslated String Thresholds and Glossary Exemptions

- Strings identical to `--base-locale` that meet or exceed `--min-untranslated-len` (default `20` characters) are flagged as `UNTRANSLATED_LONG_STRING` (`MINOR`).
- Short cognates (`OK`, `Menu`, `Total`, `Error`, `Email`), URLs, format tokens, and product/brand names naturally match across locales and should not trigger noisy alerts.
- Maintain a project-level do-not-translate list when reviewing long legal names, command examples, or technical literals that legitimately stay in English.
