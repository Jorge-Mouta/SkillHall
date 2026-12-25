#!/usr/bin/env python3
"""Deterministic tests for build_site exploration prompt builder and pack enrichment."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_catalog  # noqa: E402
import build_site  # noqa: E402


def main() -> None:
    curated = json.loads((ROOT / "spec" / "curated.json").read_text(encoding="utf-8"))
    exp_packs = [p for p in curated["packs"] if isinstance(p.get("exploration"), dict)]
    assert len(exp_packs) >= 3, f"expected at least 3 exploration-enabled packs, got {len(exp_packs)}"

    fake_skills = {
        sid: {"token_estimate": 1000, "verification": {"tier": "VERIFIED"}}
        for p in exp_packs
        for sid in p["skills"]
    }

    curated_url = "https://pipeline-foundry.github.io/SkillHall/api/v1/curated.json"
    index_url = "https://pipeline-foundry.github.io/SkillHall/api/v1/index.json"

    for pack in exp_packs:
        pid = pack["id"]
        info = build_site.build_pack_exploration(pack, fake_skills)
        assert info is not None, f"{pid}: build_pack_exploration returned None"
        expected_skills = sum(len(v) for v in pack["exploration"]["phases"].values())
        assert info["exploration_skill_count"] == len(
            {s for ids in pack["exploration"]["phases"].values() for s in ids}
        ), f"{pid}: phase skill count mismatch"
        assert info["exploration_token_estimate"] == info["exploration_skill_count"] * 1000
        assert info["max_phase_skills"] == max(len(v) for v in pack["exploration"]["phases"].values())

        expected_summary = " -> ".join(
            f"{phase} [{', '.join(pack['exploration']['phases'][phase])}]"
            for phase in build_catalog.EXPLORATION_PHASE_ORDER
            if pack["exploration"]["phases"].get(phase)
        )
        assert expected_summary and expected_skills > 0, f"{pid}: empty phase summary"

        prompts = {}
        for choice in ("bundle-default", "closed-book", "foils", "web-sourced"):
            prompt = build_site.build_bundle_exploration_prompt(pack, curated_url, index_url, choice)
            prompts[choice] = prompt
            assert "in Exploration Mode." in prompt
            assert "skill_md_sha256" in prompt and "archive_sha256" in prompt, f"{pid}: hash checks missing"
            assert "Phase rotation (never load all bundle skills at once)" in prompt
            assert expected_summary in prompt, f"{pid} [{choice}]: phase summary mismatch"
            assert f"up to {pack['exploration']['round_budget']} interrogation rounds" in prompt
            assert "never my beliefs" in prompt

        assert "3. Source policy (" + pack["exploration"]["sources_default"] + "):" in prompts["bundle-default"]
        assert "3. Source policy (closed-book):" in prompts["closed-book"]
        assert "Do NOT fetch web pages" in prompts["closed-book"]
        assert "3. Source policy (foils):" in prompts["foils"]
        assert "3. Source policy (web-sourced):" in prompts["web-sourced"]
        # Invalid source choice falls back to bundle default
        assert build_site.build_bundle_exploration_prompt(pack, curated_url, index_url, "bogus") == prompts["bundle-default"]

        # Reversed key insertion order in phases dict still renders canonical phase order
        reversed_pack = dict(pack)
        reversed_pack["exploration"] = dict(pack["exploration"])
        reversed_pack["exploration"]["phases"] = dict(reversed(list(pack["exploration"]["phases"].items())))
        assert build_site.build_bundle_exploration_prompt(reversed_pack, curated_url, index_url, "bundle-default") == prompts["bundle-default"]

        # Phase order in summary must start with explore and match phase keys
        phase_order_in_prompt = [p for p in build_catalog.EXPLORATION_PHASE_ORDER if f"{p} [" in prompts["bundle-default"]]
        assert phase_order_in_prompt == [
            p for p in build_catalog.EXPLORATION_PHASE_ORDER if pack["exploration"]["phases"].get(p)
        ]

    # Non-exploration packs return None so enriched_packs stay unchanged
    non_exp = next(p for p in curated["packs"] if "exploration" not in p)
    assert build_site.build_pack_exploration(non_exp, fake_skills) is None

    # build_bundle_exploration_prompt edge cases: empty phases must not crash,
    # and round_budget is clamped to 1..50 (non-int falls back to 10).
    base_pack = exp_packs[0]
    empty_phase_pack = dict(base_pack)
    empty_phase_pack["exploration"] = {**base_pack["exploration"], "phases": {}}
    empty_phase_pack["exploration"].pop("max_phase_skills", None)
    empty_prompt = build_site.build_bundle_exploration_prompt(
        empty_phase_pack, curated_url, index_url, "bundle-default"
    )
    assert "in Exploration Mode." in empty_prompt
    assert "Keep at most 1 skills active" in empty_prompt

    for rb_value, expected_rb in ((999, 50), (51, 50), (50, 50), (1, 1), (0, 1), (-3, 1)):
        clamp_pack = dict(base_pack)
        clamp_pack["exploration"] = {**base_pack["exploration"], "round_budget": rb_value}
        clamp_prompt = build_site.build_bundle_exploration_prompt(
            clamp_pack, curated_url, index_url, "bundle-default"
        )
        assert f"up to {expected_rb} interrogation rounds" in clamp_prompt, rb_value

    for rb_value in ("10", True, None):
        clamp_pack = dict(base_pack)
        clamp_pack["exploration"] = {**base_pack["exploration"], "round_budget": rb_value}
        clamp_prompt = build_site.build_bundle_exploration_prompt(
            clamp_pack, curated_url, index_url, "bundle-default"
        )
        assert "up to 10 interrogation rounds" in clamp_prompt, rb_value

    # Rendered static pack page for dialectic-to-manuscript uses the segmented
    # mode bar, fixed window title/meta, and plain-English notes/meta payload.
    dialectic = next(p for p in curated["packs"] if p["id"] == "dialectic-to-manuscript")

    def _skill_fixture(sid):
        domain, name = sid.split("/", 1)
        return {
            "id": sid,
            "domain": domain,
            "name": name,
            "version": "1.0.0",
            "token_estimate": 1000,
            "runtime_footprint": "markdown",
            "summary": f"Fixture summary for {sid}.",
            "verification": {"lint_status": "PASS", "tier": "VERIFIED"},
        }

    pack_skills = [_skill_fixture(sid) for sid in dialectic["skills"]]
    skills_by_id = {s["id"]: s for s in pack_skills}
    enriched_dialectic = dict(dialectic)
    enriched_dialectic["total_token_estimate"] = sum(s["token_estimate"] for s in pack_skills)
    enriched_dialectic["exploration"] = build_site.build_pack_exploration(dialectic, skills_by_id)
    assert enriched_dialectic["exploration"] is not None
    pack_html = build_site.render_pack_page(
        pack=enriched_dialectic,
        pack_skills=pack_skills,
        all_packs=[enriched_dialectic],
        site_url="https://pipeline-foundry.github.io/SkillHall/",
        repo_url="https://github.com/pipeline-foundry/SkillHall",
        sponsor_url="https://github.com/sponsors/pipeline-foundry",
        css_ver="test",
        used_descriptions=set(),
    )
    assert 'id="packModeStandardBtn"' in pack_html
    assert 'id="packModeExplorationBtn"' in pack_html
    assert 'id="packPromptWindowMeta"' in pack_html
    assert "Prompt prompt" not in pack_html
    assert "Run the CLI from a checkout" not in pack_html
    assert "Paste the agent prompt into any AI coding assistant" in pack_html
    assert 'id="packPromptWindowTitle">Agent Prompt</span>' in pack_html
    assert "new URLSearchParams(window.location.search)" in pack_html
    assert "window.history.replaceState" in pack_html

    payload_match = re.search(
        r'<script type="application/json" id="packPromptVariants">(.*?)</script>',
        pack_html,
        re.S,
    )
    assert payload_match, "packPromptVariants payload missing"
    payload = json.loads(payload_match.group(1))
    exp_info = enriched_dialectic["exploration"]
    expected_total = enriched_dialectic["total_token_estimate"]
    expected_exp_tokens = exp_info["exploration_token_estimate"]
    expected_phase_count = len(exp_info["phases"])
    assert payload["meta"] == {
        "standard": f"~{expected_total} tok",
        "exploration": f"~{expected_exp_tokens} tok \u00b7 {expected_phase_count} stages",
    }
    assert payload["notes"]["standard"] == f"Standard prompt (~{expected_total} tok across {len(pack_skills)} skills) \u2014 fast convergence on clear tasks."
    assert payload["notes"]["exploration"] == f"Exploration prompt (~{expected_exp_tokens} tok across {expected_phase_count} stages, 1\u2013{exp_info['max_phase_skills']} skills active per stage) \u2014 maps rival angles before drafting; uses more turns and tokens."
    assert "rival views" in payload["source_help"]["bundle-default"]
    assert "foils" not in payload["source_help"]["bundle-default"]
    assert "foils" not in payload["source_help"]["foils"]
    assert payload["source_help"]["closed-book"].startswith("My notes only")
    assert payload["source_help"]["web-sourced"].startswith("Web & sources")

    # JS <-> Python EXPLORATION_SOURCE_RULES parity: site/app.js must carry the
    # exact same source-rule strings as scripts/build_site.py.
    app_js = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
    rules_start = app_js.index("const EXPLORATION_SOURCE_RULES")
    rules_end = app_js.index("\n};", rules_start)
    rules_block = app_js[rules_start:rules_end]
    js_rule_keys = [
        quoted or bare
        for quoted, bare in re.findall(
            r'(?m)^[ \t]*(?:"([^"]+)"|([A-Za-z_$][A-Za-z0-9_$]*))[ \t]*:', rules_block
        )
    ]
    assert set(js_rule_keys) == set(build_site.EXPLORATION_SOURCE_RULES), js_rule_keys
    js_rules = {}
    for rule_key in build_site.EXPLORATION_SOURCE_RULES:
        rule_match = re.search(
            r'(?:"' + re.escape(rule_key) + r'"|\b' + re.escape(rule_key) + r'\b)\s*:\s*"((?:\\.|[^"\\])*)"',
            rules_block,
        )
        assert rule_match, f"EXPLORATION_SOURCE_RULES[{rule_key!r}] missing in site/app.js"
        js_rules[rule_key] = json.loads('"' + rule_match.group(1) + '"')
    assert js_rules == build_site.EXPLORATION_SOURCE_RULES, (
        "EXPLORATION_SOURCE_RULES drift between scripts/build_site.py and site/app.js"
    )

    print(f"exploration prompt tests: {len(exp_packs)} packs x 4 source modes + order/fallback/edge/render/parity checks passed")


if __name__ == "__main__":
    main()
