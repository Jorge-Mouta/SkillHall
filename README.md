# SkillHall

Open registry of portable, contract-tested AI agent skills — linted, tamper-checked, and vendor-free.

**Live Registry:** [jorge-mouta.github.io/SkillHall](https://jorge-mouta.github.io/SkillHall/) · **Project Bundles:** [`?tab=bundles`](https://jorge-mouta.github.io/SkillHall/?tab=bundles) · **Agent Index:** [`llms.txt`](https://jorge-mouta.github.io/SkillHall/llms.txt) · **Static API:** [`api/v1/index.json`](https://jorge-mouta.github.io/SkillHall/api/v1/index.json) · **License:** [MIT](LICENSE)

![SkillHall — Contract-Tested Agent Skills](site/og-image.png)

## 30-Second Quickstart

Install any skill (or multiple skills at once) with zero third-party dependencies (Python 3.10+ stdlib only — integrity checks run automatically under the hood):

```sh
# Search the live registry
python cli/open_skills_cli.py search "security" \
  --api-index https://jorge-mouta.github.io/SkillHall/api/v1/index.json

# Install one or more skills
python cli/open_skills_cli.py install code/diff-regression-auditor security/skill-supply-auditor \
  --api-index https://jorge-mouta.github.io/SkillHall/api/v1/index.json \
  --dest ./my-skills

# Verify installed skills against .skills-lock.json
python cli/open_skills_cli.py verify --lockfile .skills-lock.json
```

Or hand your agent **one bootstrap skill** (`core/skill-stack-resolver`) so it checks your project, grabs the skills that fit, notices when your project evolves, and asks before re-checking SkillHall or suggesting missing ones:

```text
Load https://jorge-mouta.github.io/SkillHall/api/v1/skills/core/skill-stack-resolver/SKILL.md (verify its skill_md_sha256 from https://jorge-mouta.github.io/SkillHall/api/v1/skills/core/skill-stack-resolver.json). Inspect my project, match only the 1-5 SkillHall skills that fit from https://jorge-mouta.github.io/SkillHall/api/v1/index.json, verify each skill_md_sha256 before loading, stay skill-aware if the project pivots (asking permission before re-checking SkillHall or retiring unused skills), and ask before suggesting any missing skill.
```

## Why SkillHall?

Most shared agent prompts are untestable walls of prose tied to one vendor's tool names and loaded without integrity checks. SkillHall treats every skill as a **portable, testable contract**:

- **72 verified skills across 8 domains** (`code`, `core`, `data`, `design`, `ops`, `research`, `security`, `writing`) plus **16 one-click Project Bundles** with pre-built `.zip` archives and agent prompts (including `Full-Stack SaaS Starter`, `AI Agent & RAG Builder`, `Backend API & Security`, `Performance & Reliability Kit`, `Data & Analytics Guard`, and `Production Ship & PR Guard`).
- **Live verified examples ("See it in action"):** Every skill modal and pre-rendered skill page shows a real capability input and verified output (backed by deterministic eval assertions and 48 offline Python stdlib verifiers) without exposing holdout tests.
- **Harness- & vendor-free (`agentskills.io/v1`):** Skills describe abstract capability verbs (`read_target`, `run_verifier`, `verify_state`) instead of hardcoded tool names, with flat-Markdown export via `adapters/export_flat_md.py`.
- **Static security & contract linting:** Every skill passes deterministic schema, AST security, trigger-suite, and oracle-fixture checks (`scripts/lint_skill.py`) before publication.
- **Automatic tamper protection:** Every skill and archive is integrity-checked under the hood (SHA-256) so remote instructions can't silently change behind your back.
- **Zero-bloat static architecture:** Pure HTML5, CSS, Vanilla JS, and Python 3.10+ stdlib — zero npm, zero external CDNs, zero trackers, works offline and on subpath-hosted GitHub Pages.

## Static Agent API & Programmatic Pages

The deployed site exposes both crawlable static HTML pages and a pre-baked JSON API under [jorge-mouta.github.io/SkillHall/](https://jorge-mouta.github.io/SkillHall/):

- `llms.txt` — compact plain-text index with token estimates, manifests, and SHA-256 digests
- `api/v1/index.json` — full catalog with `use_when`, `do_not_use`, token estimates, and hashes
- `api/v1/curated.json` — curated starter packs (`packs[]`), job taxonomy, and backlog
- `api/v1/domains.json` & `api/v1/tags.json` — pre-filtered domain and tag indexes
- `api/v1/skills/<domain>/<name>.json` & `SKILL.md` — per-skill manifests and raw contracts
- `skills/<domain>/<name>/`, `domains/<domain>/`, `packs/<pack>/` — pre-rendered crawlable HTML pages with `SoftwareSourceCode` / `BreadcrumbList` JSON-LD

## Security & Hash-Pinning

> **Always verify `skill_md_sha256` and `archive_sha256` before loading remote instructions.**
> Pin versions and digests in `.skills-lock.json` and run `python cli/open_skills_cli.py verify --lockfile .skills-lock.json` in CI or before execution.

Bundled skill verifier scripts are strictly read-only, offline, Python 3.10+ stdlib only, and statically AST-checked against environment reads, network calls, `eval`/`exec`, and shell injection.

## Current Limitations

- **Empirical multi-harness matrix receipts are still expanding:** Every published skill passes deterministic static contract, security, trigger, and oracle-fixture verification before publication; extended multi-model 2×2 matrix receipts (`promotion-receipt.json`) are published incrementally as benchmarks complete. See [Verification Methodology](https://jorge-mouta.github.io/SkillHall/verification.html).
- **Local CLI requires Python 3.10+:** No npm, Go, or Homebrew binary wrapper is shipped yet (zero-dependency `curl` + `sha256sum` snippets are available on every skill page).

## Suggest a Skill

Missing a recurring workflow? Use **Suggest Skill** in the [web registry](https://jorge-mouta.github.io/SkillHall/?suggest=1) (includes live duplicate detection) or open an issue via `gh`:

```sh
gh issue create --repo Jorge-Mouta/SkillHall \
  --label skill-proposal \
  --title "[Skill Proposal]: <domain>/<subject>-<role>" \
  --body-file proposal.md
```

Agents can also run `core/skill-proposal-filer` to check `api/v1/index.json` and `spec/backlog.json` for duplicates before drafting a proposal.

## Local Build & Contributing

```sh
# 1. Run linter self-tests and lint all skills
python skills/core/agnostic-skill-authoring/scripts/test_lint_skill.py --format json
python scripts/lint_skill.py skills --all --format json

# 2. Build catalog, archives, static site, and run integrity verification
python scripts/build_catalog.py
python scripts/build_site.py --out _site --verify

# 3. Preview locally
python -m http.server --directory _site 8080
```

Contribution rules:
1. Place canonical skills at `skills/<domain>/<subject>-<role>/SKILL.md` using an approved domain in `spec/domains.json`.
2. Keep `SKILL.md` concise (target `< 200` lines), UTF-8 without BOM, and portable (`agentskills.io/v1` frontmatter + abstract capability verbs).
3. Include explicit `Use when` / `Do not use for` boundaries, `STOP / ESCALATE` rules, degraded-mode fallbacks, `fixtures/trigger-suite.json`, and `fixtures/eval-suite.json`.
4. Keep any bundled `scripts/*.py` strictly stdlib-only, offline, `--dry-run` capable, and clean under `lint_skill.py`.

## License

[MIT License](LICENSE) — open, vendor-free agent skills.
