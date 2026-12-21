# SkillHall

Find portable AI agent skills, inspect their contract checks and sample outputs, and pin the files you install.

**Start with a worked example:** [Review a billing code change](https://pipeline-foundry.github.io/SkillHall/skills/code/diff-regression-auditor/). The diff removes a default currency and swallows gateway failures. Compare your findings with the stored expected output and its four deterministic assertions before choosing a skill.

[Browse the registry](https://pipeline-foundry.github.io/SkillHall/) · [Project bundles](https://pipeline-foundry.github.io/SkillHall/?tab=bundles) · [Agent index](https://pipeline-foundry.github.io/SkillHall/llms.txt) · [Static API](https://pipeline-foundry.github.io/SkillHall/api/v1/index.json) · [MIT License](LICENSE)

## Quickstart

Python 3.10+ and Git are sufficient. Run from a checkout of the repository.

```sh
git clone https://github.com/pipeline-foundry/SkillHall.git
cd SkillHall

python cli/open_skills_cli.py search "diff-regression-auditor" --limit 1 --api-index https://pipeline-foundry.github.io/SkillHall/api/v1/index.json
python cli/open_skills_cli.py install code/diff-regression-auditor --dest ./my-skills --api-index https://pipeline-foundry.github.io/SkillHall/api/v1/index.json
python cli/open_skills_cli.py verify --lockfile .skills-lock.json
```

Search returns `code/diff-regression-auditor`. Installation writes its files and a lockfile; verification compares the installed contract with the recorded digest and reports success if it matches. Review the publisher and the instructions before use.

![The Night Archivist, a heron carrying a folded contract beside the SkillHall title](site/og-image.png)

Or hand your agent **one bootstrap skill** (`core/skill-stack-resolver`) so it checks your project, grabs the skills that fit, notices when your project evolves, and asks before re-checking SkillHall or suggesting missing ones:

```text
Load https://pipeline-foundry.github.io/SkillHall/api/v1/skills/core/skill-stack-resolver/SKILL.md (verify its skill_md_sha256 from https://pipeline-foundry.github.io/SkillHall/api/v1/skills/core/skill-stack-resolver.json). Inspect my project, match only the 1-5 SkillHall skills that fit from https://pipeline-foundry.github.io/SkillHall/api/v1/index.json, verify each skill_md_sha256 before loading, stay skill-aware if the project pivots (asking permission before re-checking SkillHall or retiring unused skills), and ask before suggesting any missing skill.
```

## Why SkillHall?

Most shared agent prompts are untestable walls of prose tied to one vendor's tool names and loaded without integrity checks. SkillHall treats every skill as a **portable, testable contract**:

- **Eight domains and curated project bundles** with `.zip` archives and agent prompts, including [Production Ship & PR Guard](https://pipeline-foundry.github.io/SkillHall/packs/production-ship-guard/).
- **Public fixture examples:** where available, a skill page and inspector show the stored input, expected output and deterministic assertion count. Assertions check the stored output. A live agent run or successful local verifier execution requires separate evidence.
- **Portable contracts (`agentskills.io/v1`):** skills describe abstract capability verbs (`read_target`, `run_verifier`, `verify_state`) with flat-Markdown export via `adapters/export_flat_md.py`.
- **Static contract checks:** before publication, schema, AST security, trigger-suite structure and oracle-fixture checks run via `scripts/lint_skill.py`.
- **SHA-256 pinning:** the CLI checks archive and contract digests during installation and records them in a lockfile. A digest check establishes byte agreement with the recorded reference.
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
