# SkillHall

Open, verified AI agent skills — 344 portable `SKILL.md` playbooks across 9 domains and 173 curated project bundles in 13 project themes, with explicit `Use when` / `Do not use for` scope, worked examples, static checks, offline stdlib verifiers where applicable, and dual SHA-256 pins.

**[Browse all 344 skills](https://pipeline-foundry.github.io/SkillHall/)** · **[173 Project Bundles](https://pipeline-foundry.github.io/SkillHall/?tab=bundles)** · **[Verification Methodology](https://pipeline-foundry.github.io/SkillHall/verification.html)** · **[Agent `llms.txt`](https://pipeline-foundry.github.io/SkillHall/llms.txt)** · **[Support SkillHall](https://github.com/sponsors/jmouta)** · **[MIT License](LICENSE)**

**Browse [project bundle themes](https://pipeline-foundry.github.io/SkillHall/?tab=bundles)** to find a workflow for your project. [Game Development](https://pipeline-foundry.github.io/SkillHall/themes/game-development/) includes genre-specific bundles for RPGs, MMOs, action/platformers and strategy/simulation, as well as programming, production, artwork, marketing, discovery and monetization. Existing bundles can appear in more than one relevant theme.

**Explore the [Arts domain](https://pipeline-foundry.github.io/SkillHall/domains/arts/)** for original creative concepts, project-wide art direction, composition, typography, illustration, character design, narrative, storyboards and musical arrangement. The new [Art Direction & Creative Identity bundle](https://pipeline-foundry.github.io/SkillHall/packs/art-direction-creative-identity/) combines the creative and design workflows. Creative quality needs artifact review and subjective evaluation in addition to the static contract checks.

**Start with a worked example:** [Review a billing code change (`code/diff-regression-auditor`, `2×2 Verified`)](https://pipeline-foundry.github.io/SkillHall/skills/code/diff-regression-auditor/). Inspect its stored input, expected output, 4-cell empirical `promotion-receipt.json`, and deterministic assertions before installing.

## Quickstart

### Option 1: One-Line Install via `npx skills` (No Clone Needed)

Installs directly into Claude Code, Cursor, GitHub Copilot, Windsurf, Codex, Gemini CLI, or Antigravity:

```sh
# Install a single skill (e.g. our 2x2 Verified diff-regression-auditor)
npx skills add pipeline-foundry/SkillHall --skill diff-regression-auditor

# Or browse and pick from all 344 SkillHall skills interactively
npx skills add pipeline-foundry/SkillHall
```

### Option 2: Zero-Node Python CLI with SHA-256 Lockfile Verification

Python 3.10+ and Git are sufficient. Run from a checkout of the repository:

```sh
git clone https://github.com/pipeline-foundry/SkillHall.git
cd SkillHall

python cli/open_skills_cli.py search "diff-regression-auditor" --limit 1 --api-index https://pipeline-foundry.github.io/SkillHall/api/v1/index.json
python cli/open_skills_cli.py install code/diff-regression-auditor --dest ./my-skills --api-index https://pipeline-foundry.github.io/SkillHall/api/v1/index.json
python cli/open_skills_cli.py verify --lockfile .skills-lock.json
```

Search returns `code/diff-regression-auditor`. Installation stages the archive, verifies its pins, and records the digest of every installed file in the lockfile. Verification checks the whole installed package offline. Pass an explicit `--api-index` or `--catalog` to also compare against that source. Older lockfiles without per-file digests require the original pinned archive for verification. Reinstalling a package at a changed version or digest requires `install --upgrade`. Review the publisher and the instructions before use.

![The Night Archivist, a heron carrying a folded contract beside the SkillHall title](site/og-image.png)

On the [registry homepage](https://pipeline-foundry.github.io/SkillHall/), select **Copy prompt** in the agent setup section and paste it into your AI agent so it can find, verify and learn skills for your project. The prompt includes the current `core/skill-stack-resolver` SHA-256 pins. You can also use this compact procedure directly from the README:

```text
1. Read the core/skill-stack-resolver manifest at https://pipeline-foundry.github.io/SkillHall/api/v1/skills/core/skill-stack-resolver.json and match its pins against the registry index. Fetch https://pipeline-foundry.github.io/SkillHall/api/v1/skills/core/skill-stack-resolver/SKILL.md as raw bytes. Compute and compare skill_md_sha256 before reading the instructions. If using the package, verify archive_sha256 before extraction and verify the enclosed SKILL.md. Stop on missing or mismatched pins.
2. Inspect my actual project and current task. Extract 1-5 evidence-backed capability needs and consult https://pipeline-foundry.github.io/SkillHall/api/v1/index.json.
3. Use the verified resolver to select at most 5 applicable skills and 10,000 estimated tokens. Respect use_when and do_not_use, and exclude deprecated entries.
4. Compute each raw SKILL.md SHA-256 and compare with its index and manifest pins before reading it. Verify archive_sha256 before any ZIP extraction. Honor existing lockfile pins.
5. Read the verified skill instructions and apply them to the task. Report selected IDs, versions, digest checks, reasons, context budget, gaps and a lockfile pin preview. Continue any authorized work.
6. Ask me before suggesting missing skills or re-checking the registry on a genuine project pivot. On approval, re-resolve and retire unused skills to keep context lean.
```

## Why SkillHall?

Most shared agent prompts are untestable walls of prose tied to one vendor's tool names and loaded without integrity checks. SkillHall treats every skill as a **portable, testable contract**:

- **Nine skill domains and themed project bundles** with `.zip` archives and agent prompts, including [Production Ship & PR Guard](https://pipeline-foundry.github.io/SkillHall/packs/production-ship-guard/).
- **Public fixture examples:** where available, a skill page and inspector show the stored input, expected output and deterministic assertion count. Assertions check the stored output. A live agent run or successful local verifier execution requires separate evidence.
- **Portable contracts (`agentskills.io/v1`):** skills describe abstract capability verbs (`read_target`, `run_verifier`, `verify_state`) with flat-Markdown export via `adapters/export_flat_md.py`.
- **Static contract checks:** before publication, schema, AST security, trigger-suite structure and oracle-fixture checks run via `scripts/lint_skill.py`.
- **SHA-256 pinning:** the CLI checks archive and contract digests during installation and records them and per-file digests in a lockfile. A digest check establishes byte agreement with the recorded reference.
- **Static architecture:** HTML, CSS, vanilla JS and Python 3.10+ stdlib, with no npm dependencies, CDNs or trackers.

## Static Agent API & Programmatic Pages

The deployed site exposes both crawlable static HTML pages and a pre-baked JSON API under [pipeline-foundry.github.io/SkillHall/](https://pipeline-foundry.github.io/SkillHall/):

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

- **Empirical evaluation is separate:** the Verified badge reflects static contract checks. Extended multi-model 2×2 results appear only when a matching `promotion-receipt.json` is available. See [Verification Methodology](https://pipeline-foundry.github.io/SkillHall/verification.html).
- **Local CLI requires Python 3.10+:** No npm, Go, or Homebrew binary wrapper is shipped yet (the interactive inspector also offers POSIX shell commands using `curl` and `sha256sum` when a digest is available).

## Support maintenance

Voluntary sponsorship helps maintain the public catalogue, review new skills, improve examples and keep verification tools working. Skills, tooling and fixes stay available under MIT. Sponsorship buys no placement, verification status or influence over reviews. You can also help by reporting a broken example or contributing a test.

[Support maintenance](https://pipeline-foundry.github.io/SkillHall/about.html#support) · [Sponsor Jorge on GitHub](https://github.com/sponsors/Jorge-Mouta)

## Suggest a Skill

Missing a recurring workflow? Use **Suggest Skill** in the [web registry](https://pipeline-foundry.github.io/SkillHall/?suggest=1) (includes live duplicate detection) or open an issue via `gh`:

```sh
gh issue create --repo pipeline-foundry/SkillHall \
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

# 2. Run deterministic verifier and CLI regressions
python scripts/test_writing_skill_verifiers.py
python scripts/test_extension_skill_verifiers.py
python scripts/test_engine_review_verifier.py
python scripts/test_project_bundle_verifiers.py
python scripts/test_cli_integrity.py

# 3. Build catalog, archives, static site, and run integrity verification
python scripts/build_catalog.py
python scripts/build_site.py --out _site --verify

# 4. Preview locally
python -m http.server --directory _site 8080
```

Contribution rules:
1. Place canonical skills at `skills/<domain>/<subject>-<role>/SKILL.md` using an approved domain in `spec/domains.json`.
2. Keep `SKILL.md` concise (target `< 200` lines), UTF-8 without BOM, and portable (`agentskills.io/v1` frontmatter + abstract capability verbs).
3. Include explicit `Use when` / `Do not use for` boundaries, `STOP / ESCALATE` rules, degraded-mode fallbacks, `fixtures/trigger-suite.json`, and `fixtures/eval-suite.json`.
4. Keep any bundled `scripts/*.py` strictly stdlib-only, offline, `--dry-run` capable, and clean under `lint_skill.py`.

## License

[MIT License](LICENSE) — open, vendor-free agent skills.
