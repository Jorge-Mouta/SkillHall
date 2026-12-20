# Self-Hosted Fonts (`site/fonts/`)

SkillHall ships with **zero external font CDNs** and **zero fake or empty `.woff2` stubs**.

By default, `site/styles.css` uses crisp system sans and monospace fallback stacks (`Inter` / `JetBrains Mono` when installed locally, falling back cleanly to native UI sans/monospace without broken network requests).

## Optional Self-Hosted `.woff2` Setup

To bundle real open-source `.woff2` font files offline:

1. Download verified SIL OFL 1.1 binaries locally (never commit 0-byte stubs):
   - **Inter (Variable):** `https://github.com/rsms/inter/releases` -> copy `InterVariable.woff2` and `OFL.txt` into `site/fonts/inter/`.
   - **JetBrains Mono:** `https://github.com/JetBrains/JetBrainsMono/releases` -> copy `JetBrainsMono-Regular.woff2`, `JetBrainsMono-Medium.woff2`, and `OFL.txt` into `site/fonts/jetbrains-mono/`.
2. Add local relative `@font-face` rules in `site/styles.css` with `font-display: swap;` and `src: url("./fonts/...") format("woff2");`.
3. Verify font files and token contrast with:
   ```sh
   python skills/design/brand-identity-architect/scripts/check_design_tokens.py --design-doc site/DESIGN.md --styles site/styles.css --fonts-dir site/fonts --format json
   ```
