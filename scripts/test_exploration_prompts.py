#!/usr/bin/env python3
"""Deterministic tests for build_site exploration prompt builder and pack enrichment."""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_catalog  # noqa: E402
import build_site  # noqa: E402

GATE_PREFIXES = {
    "dialectic": "Author-adoption gate",
    "discovery": "Evidence-separation gate",
    "architecture": "Decision-record gate",
}
SOURCE_CHOICES = ("bundle-default", "closed-book", "foils", "web-sourced")


def _prompt_round_budget(raw_value):
    if isinstance(raw_value, int) and not isinstance(raw_value, bool):
        return max(1, min(50, raw_value))
    return 10


def _extract_js_const_block(app_js, const_name):
    marker = "const " + const_name
    assert marker in app_js, const_name + " missing in site/app.js"
    start = app_js.index(marker)
    end = app_js.find("\n};", start)
    assert end != -1, const_name + " block terminator missing in site/app.js"
    return app_js[start : end + 3]


def _js_quoted_value(block, key_pattern, label):
    match = re.search(key_pattern + r'\s*:\s*"((?:\\.|[^"\\])*)"', block)
    assert match, "missing JS string value for " + label
    return json.loads('"' + match.group(1) + '"')


def main() -> None:
    curated = json.loads((ROOT / "spec" / "curated.json").read_text(encoding="utf-8"))
    exp_packs = [p for p in curated["packs"] if isinstance(p.get("exploration"), dict)]
    assert len(exp_packs) >= 20, f"expected at least 20 exploration-enabled packs, got {len(exp_packs)}"
    assert build_site.EXPLORATION_PROFILES == ("dialectic", "discovery", "architecture")
    assert set(build_site.EXPLORATION_PROFILE_RULES) == set(build_site.EXPLORATION_PROFILES)
    assert set(build_site.EXPLORATION_SOURCE_RULES) == {"closed-book", "foils", "web-sourced"}

    fake_skills = {
        sid: {"token_estimate": 1000, "verification": {"tier": "VERIFIED"}}
        for p in exp_packs
        for sid in p["skills"]
    }

    curated_url = "https://pipeline-foundry.github.io/SkillHall/api/v1/curated.json"
    index_url = "https://pipeline-foundry.github.io/SkillHall/api/v1/index.json"

    profiles_seen = set()
    representatives = {}
    for pack in exp_packs:
        pid = pack["id"]
        info = build_site.build_pack_exploration(pack, fake_skills)
        assert info is not None, f"{pid}: build_pack_exploration returned None"
        profile = info["profile"]
        profiles_seen.add(profile)
        representatives.setdefault(profile, pack)
        profile_cfg = build_site.EXPLORATION_PROFILE_RULES[profile]
        assert info["profile_label"] == profile_cfg["label"], f"{pid}: profile_label mismatch"
        expected_skills = sum(len(v) for v in pack["exploration"]["phases"].values())
        assert info["exploration_skill_count"] == len(
            {s for ids in pack["exploration"]["phases"].values() for s in ids}
        ), f"{pid}: phase skill count mismatch"
        assert info["exploration_token_estimate"] == info["exploration_skill_count"] * 1000
        assert info["max_phase_skills"] == max(len(v) for v in pack["exploration"]["phases"].values())

        expected_summary = " -> ".join(
            f"{phase} [{', '.join(info['phases'][phase])}]"
            for phase in build_catalog.EXPLORATION_PHASE_ORDER
            if info["phases"].get(phase)
        )
        assert expected_summary and expected_skills > 0, f"{pid}: empty phase summary"
        expected_rb = _prompt_round_budget(pack["exploration"].get("round_budget", 10))
        phase_count = len(info["phases"])
        max_phase = info["max_phase_skills"]
        title = str(pack.get("title", "")).strip() or pid

        prompts = {}
        for choice in SOURCE_CHOICES:
            prompt = build_site.build_bundle_exploration_prompt(pack, curated_url, index_url, choice)
            prompts[choice] = prompt
            lines = prompt.split("\n")
            assert len(lines) == 9, f"{pid} [{choice}]: expected 9 prompt lines, got {len(lines)}"
            assert lines[0] == (
                f'Equip my project with the "{title}" SkillHall bundle ({pid}) '
                f'in Exploration Mode ({profile_cfg["label"]} profile).'
            ), f"{pid} [{choice}]: header mismatch"
            assert f'in Exploration Mode ({profile_cfg["label"]} profile).' in prompt
            assert profile_cfg["goal"] in prompt
            assert lines[1].startswith("Quality-first staged workflow:")
            assert lines[1] == (
                f'Quality-first staged workflow: {profile_cfg["goal"]} '
                f"Work through each stage deliberately (up to {expected_rb} interactive rounds per topic cluster) "
                "and pause for a [PHASE CHECKPOINT] before advancing."
            )
            assert "Expect more turns and tokens" not in prompt
            assert f"up to {expected_rb} interactive rounds per topic cluster" in prompt
            assert "[PHASE CHECKPOINT]" in prompt
            assert "1. Scope and stage plan:" in prompt
            assert "skill_md_sha256" in prompt, f"{pid}: hash check missing"
            assert "[UNVERIFIED-FETCH]" in prompt, f"{pid} [{choice}]: [UNVERIFIED-FETCH] missing"
            assert "search_corpus" not in prompt, f"{pid} [{choice}]: search_corpus must not appear"
            assert "never fabricate a hash" in prompt
            assert expected_summary in prompt, f"{pid} [{choice}]: phase summary mismatch"
            effective = info["sources_default"] if choice == "bundle-default" else choice
            assert (
                f"3. Source policy ({effective}): " + build_site.EXPLORATION_SOURCE_RULES[effective]
            ) in prompt, f"{pid} [{choice}]: source policy mismatch"
            assert f"4. Stage rotation (1\u2013{max_phase} skills active per stage):" in prompt
            assert f'5. {profile_cfg["divergence"]}' in prompt
            assert f'6. {profile_cfg["gate"]}' in prompt
            assert GATE_PREFIXES[profile] in prompt, f"{pid} [{choice}]: gate prefix missing"
            for other_profile, other_cfg in build_site.EXPLORATION_PROFILE_RULES.items():
                if other_profile != profile:
                    assert other_cfg["gate"] not in prompt, (
                        f"{pid} [{choice}]: foreign gate {other_profile} leaked into prompt"
                    )
            assert (
                f"7. Budget and checkpoints: This bundle spans {info['exploration_skill_count']} "
                f"skills across {phase_count} stages (peak {max_phase} active per stage, ~"
            ) in prompt
            assert (
                "total tokens across all stages). After each stage, emit a concise "
                "[PHASE CHECKPOINT] listing decisions made, open questions, and the next stage "
                "before proceeding."
            ) in prompt

        assert "3. Source policy (" + info["sources_default"] + "):" in prompts["bundle-default"]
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
            p for p in build_catalog.EXPLORATION_PHASE_ORDER if info["phases"].get(p)
        ]

    assert profiles_seen == set(build_site.EXPLORATION_PROFILES), (
        f"expected all 3 exploration profiles, got {sorted(profiles_seen)}"
    )

    # Profile resolution: missing/None/invalid falls back to dialectic; case and
    # surrounding whitespace are normalized.
    base_pack = exp_packs[0]
    profile_cases = []
    missing_profile_pack = dict(base_pack)
    missing_profile_pack["exploration"] = {
        k: v for k, v in base_pack["exploration"].items() if k != "profile"
    }
    profile_cases.append((missing_profile_pack, "dialectic"))
    for raw_profile, expected_profile in (
        (None, "dialectic"),
        ("bogus", "dialectic"),
        (" DISCOVERY ", "discovery"),
        ("Architecture", "architecture"),
    ):
        synth = dict(base_pack)
        synth["exploration"] = {**base_pack["exploration"], "profile": raw_profile}
        profile_cases.append((synth, expected_profile))
    for synth_pack, expected_profile in profile_cases:
        synth_info = build_site.build_pack_exploration(synth_pack, fake_skills)
        assert synth_info is not None
        assert synth_info["profile"] == expected_profile, (expected_profile, synth_info["profile"])
        assert synth_info["profile_label"] == build_site.EXPLORATION_PROFILE_RULES[expected_profile]["label"]
        synth_prompt = build_site.build_bundle_exploration_prompt(
            synth_pack, curated_url, index_url, "bundle-default"
        )
        assert GATE_PREFIXES[expected_profile] in synth_prompt
        assert "[UNVERIFIED-FETCH]" in synth_prompt and "search_corpus" not in synth_prompt

    # Non-exploration packs return None so enriched_packs stay unchanged
    non_exp = next(p for p in curated["packs"] if "exploration" not in p)
    assert build_site.build_pack_exploration(non_exp, fake_skills) is None

    # build_bundle_exploration_prompt edge cases: empty phases must not crash,
    # and round_budget is clamped to 1..50 (non-int falls back to 10).
    empty_phase_pack = dict(base_pack)
    empty_phase_pack["exploration"] = {**base_pack["exploration"], "phases": {}}
    empty_phase_pack["exploration"].pop("max_phase_skills", None)
    empty_prompt = build_site.build_bundle_exploration_prompt(
        empty_phase_pack, curated_url, index_url, "bundle-default"
    )
    assert "in Exploration Mode (" in empty_prompt
    assert "4. Stage rotation (1\u20131 skills active per stage):" in empty_prompt
    assert "[UNVERIFIED-FETCH]" in empty_prompt and "search_corpus" not in empty_prompt
    assert (
        "This bundle spans 0 skills across 0 stages (peak 1 active per stage, "
        "~0 total tokens across all stages)"
    ) in empty_prompt

    empty_disc_pack = dict(empty_phase_pack)
    empty_disc_pack["exploration"] = {**empty_phase_pack["exploration"], "profile": "discovery"}
    empty_disc_prompt = build_site.build_bundle_exploration_prompt(
        empty_disc_pack, curated_url, index_url, "bundle-default"
    )
    assert GATE_PREFIXES["discovery"] in empty_disc_prompt
    assert "in Exploration Mode (Discovery profile)." in empty_disc_prompt

    for rb_value, expected_rb in ((999, 50), (51, 50), (50, 50), (1, 1), (0, 1), (-3, 1)):
        clamp_pack = dict(base_pack)
        clamp_pack["exploration"] = {**base_pack["exploration"], "round_budget": rb_value}
        clamp_prompt = build_site.build_bundle_exploration_prompt(
            clamp_pack, curated_url, index_url, "bundle-default"
        )
        assert f"up to {expected_rb} interactive rounds per topic cluster" in clamp_prompt, rb_value

    for rb_value in ("10", True, False, None, 10.5):
        clamp_pack = dict(base_pack)
        clamp_pack["exploration"] = {**base_pack["exploration"], "round_budget": rb_value}
        clamp_prompt = build_site.build_bundle_exploration_prompt(
            clamp_pack, curated_url, index_url, "bundle-default"
        )
        assert "up to 10 interactive rounds per topic cluster" in clamp_prompt, rb_value

    # Rendered static pack pages: one representative per profile checks the
    # segmented mode bar inside the collapsed advanced disclosure, the plain
    # Agent Prompt window title/meta, and the notes payload.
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

    source_default_labels = {
        "closed-book": "my notes only",
        "foils": "rival views",
        "web-sourced": "web & sources",
    }
    for profile in build_site.EXPLORATION_PROFILES:
        rep_pack = representatives[profile]
        profile_cfg = build_site.EXPLORATION_PROFILE_RULES[profile]
        profile_label = profile_cfg["label"]
        pack_skills = [_skill_fixture(sid) for sid in rep_pack["skills"]]
        skills_by_id = {s["id"]: s for s in pack_skills}
        enriched = dict(rep_pack)
        enriched["total_token_estimate"] = sum(s["token_estimate"] for s in pack_skills)
        enriched["exploration"] = build_site.build_pack_exploration(rep_pack, skills_by_id)
        assert enriched["exploration"] is not None
        assert enriched["exploration"]["profile"] == profile
        pack_html = build_site.render_pack_page(
            pack=enriched,
            pack_skills=pack_skills,
            all_packs=[enriched],
            site_url="https://pipeline-foundry.github.io/SkillHall/",
            repo_url="https://github.com/pipeline-foundry/SkillHall",
            sponsor_url="https://github.com/sponsors/pipeline-foundry",
            css_ver="test",
            used_descriptions=set(),
        )
        assert 'id="packModeStandardBtn"' in pack_html
        assert 'id="packModeAuditBtn"' in pack_html
        assert 'id="packModeExplorationBtn"' in pack_html
        assert 'id="packPromptWindowMeta"' in pack_html
        assert "Prompt prompt" not in pack_html
        assert "Run the CLI from a checkout" not in pack_html
        assert "Paste the agent prompt into any AI coding assistant" in pack_html
        assert 'id="packPromptWindowTitle">Agent Prompt</span>' in pack_html
        assert '>Single-pass</button>' in pack_html
        assert '>Standard prompt</button>' not in pack_html
        assert '>Audit (read-only)</button>' in pack_html
        assert '>Staged workflow (default)</button>' in pack_html
        assert '>Explore prompt</button>' not in pack_html
        assert '<button class="pack-mode-tab" id="packModeExplorationBtn" type="button" aria-pressed="true">Staged workflow (default)</button>' in pack_html
        assert '<button class="pack-mode-tab" id="packModeAuditBtn" type="button" aria-pressed="false">Audit (read-only)</button>' in pack_html
        assert '<button class="pack-mode-tab" id="packModeStandardBtn" type="button" aria-pressed="false">Single-pass</button>' in pack_html
        assert pack_html.index('id="packModeExplorationBtn"') < pack_html.index('id="packModeAuditBtn"') < pack_html.index('id="packModeStandardBtn"')
        assert "Higher turn & token use" not in pack_html
        assert "Higher turn &amp; token use" not in pack_html
        assert "packExplorationCostBadge" not in pack_html
        assert "Uses more turns and tokens" not in pack_html
        assert 'id="packExplorationControls" hidden' not in pack_html
        assert 'id="packExplorationSourcesHelp" hidden' not in pack_html
        assert "new URLSearchParams(window.location.search)" in pack_html
        assert "window.history.replaceState" in pack_html
        assert '<details class="pack-advanced-modes" id="packAdvancedModes">' in pack_html
        assert 'id="packAdvancedModes" open' not in pack_html
        assert "<span>Prompt options (read-only audit, single-pass, source policy)</span>" in pack_html
        assert 'class="pack-advanced-chevron"' in pack_html
        assert 'var advancedEl = document.getElementById("packAdvancedModes");' in pack_html
        assert "advancedEl.open = true" in pack_html
        assert 'var activeMode = hasExplore ? "exploration" : "standard";' in pack_html
        assert 'params.get("mode") === "audit"' in pack_html
        assert 'params.get("mode") === "single"' in pack_html
        assert 'params.get("explore") === "1"' in pack_html
        assert 'url.searchParams.set("mode", "single")' in pack_html
        assert 'url.searchParams.set("mode", "audit")' in pack_html
        assert 'url.searchParams.set("explore", "1")' not in pack_html
        assert '"Agent Prompt"' in pack_html
        assert '"Audit Prompt (Read-Only)"' in pack_html
        assert '"Single-Pass Prompt"' in pack_html
        assert '"Explore Prompt"' not in pack_html
        details_pos = pack_html.index('id="packAdvancedModes"')
        details_close_pos = pack_html.index("</details>")
        assert pack_html.index('id="packAgentPrompt"') < details_pos
        assert details_pos < pack_html.index('id="packExplorationBox"') < details_close_pos
        assert details_pos < pack_html.index('id="packModeStandardBtn"') < details_close_pos
        assert details_pos < pack_html.index('id="packModeAuditBtn"') < details_close_pos
        assert details_pos < pack_html.index('id="packModeExplorationBtn"') < details_close_pos
        assert details_pos < pack_html.index('id="packExplorationControls"') < details_close_pos
        assert details_pos < pack_html.index('id="packExplorationNote"') < details_close_pos
        assert f"Exploration \u00b7 {profile_label}" not in pack_html
        assert "exploration-pill" not in pack_html
        assert "Exploration-ready" not in pack_html

        payload_match = re.search(
            r'<script type="application/json" id="packPromptVariants">(.*?)</script>',
            pack_html,
            re.S,
        )
        assert payload_match, "packPromptVariants payload missing"
        payload = json.loads(payload_match.group(1))
        exp_info = enriched["exploration"]
        expected_total = enriched["total_token_estimate"]
        expected_exp_tokens = exp_info["exploration_token_estimate"]
        expected_phase_count = len(exp_info["phases"])
        expected_quality_meta = build_site._quality_summary(pack_skills)[0] or f"{len(pack_skills)} skills"
        assert payload["meta"] == {
            "exploration": f"{expected_phase_count} stages \u00b7 peak {exp_info['max_phase_skills']} skills/stage",
            "audit": f"{len(pack_skills)} skills \u00b7 read-only",
            "standard": f"{expected_quality_meta} \u00b7 single-pass",
        }
        assert payload["notes"]["standard"] == f"Single-pass prompt ({len(pack_skills)} skills) \u2014 loads all applicable contracts in one pass."
        assert payload["notes"]["audit"] == f"Audit prompt ({len(pack_skills)} skills) \u2014 strict read-only inspection with severity-ranked findings and zero file edits."
        assert payload["notes"]["exploration"] == f"Staged workflow \u00b7 {profile_label} ({expected_phase_count} stages, peak {exp_info['max_phase_skills']} active per stage) \u2014 {profile_cfg['goal']}"
        assert "Verify before finishing:" in payload["standard"]
        expected_default_meta = f"{expected_phase_count} stages \u00b7 peak {exp_info['max_phase_skills']} skills/stage"
        assert f'id="packPromptWindowMeta">{expected_default_meta}</span>' in pack_html
        assert f'id="packExplorationNote">{html.escape(payload["notes"]["exploration"])}</p>' in pack_html
        code_match = re.search(r'<code id="packAgentPrompt">(.*?)</code>', pack_html, re.S)
        assert code_match, "default packAgentPrompt code block missing"
        assert html.unescape(code_match.group(1)) == payload["exploration"]["bundle-default"]
        assert html.unescape(code_match.group(1)) == build_site.build_bundle_exploration_prompt(enriched, curated_url, index_url, "bundle-default")
        assert "Audit Mode (Read-Only)" in payload["audit"]
        assert "DO NOT edit, write, delete, or mutate" in payload["audit"]
        assert "[UNVERIFIED-FETCH]" in payload["audit"]
        assert "[UNVERIFIED-LOCAL-RUN]" in payload["audit"]
        for choice in SOURCE_CHOICES:
            choice_prompt = payload["exploration"][choice]
            assert GATE_PREFIXES[profile] in choice_prompt
            assert "[UNVERIFIED-FETCH]" in choice_prompt
            assert "search_corpus" not in choice_prompt
        assert source_default_labels[exp_info["sources_default"]] in payload["source_help"]["bundle-default"]
        assert "foils" not in payload["source_help"]["bundle-default"]
        assert "foils" not in payload["source_help"]["foils"]
        assert payload["source_help"]["closed-book"].startswith("My notes only")
        assert payload["source_help"]["web-sourced"].startswith("Web & sources")

    # Standard (non-exploration) pack: same collapsed disclosure with the
    # shorter summary, plain Agent Prompt title, and no Explore button.
    std_pack_skills = [_skill_fixture(sid) for sid in non_exp["skills"]]
    std_enriched = dict(non_exp)
    std_enriched["total_token_estimate"] = sum(s["token_estimate"] for s in std_pack_skills)
    std_html = build_site.render_pack_page(
        pack=std_enriched,
        pack_skills=std_pack_skills,
        all_packs=[std_enriched],
        site_url="https://pipeline-foundry.github.io/SkillHall/",
        repo_url="https://github.com/pipeline-foundry/SkillHall",
        sponsor_url="https://github.com/sponsors/pipeline-foundry",
        css_ver="test",
        used_descriptions=set(),
    )
    assert '<details class="pack-advanced-modes" id="packAdvancedModes">' in std_html
    assert 'id="packAdvancedModes" open' not in std_html
    assert "<span>Prompt options (read-only audit)</span>" in std_html
    assert "Prompt options (read-only audit, single-pass, source policy)" not in std_html
    assert "Advanced prompt options (read-only audit)" not in std_html
    assert 'id="packPromptWindowTitle">Agent Prompt</span>' in std_html
    std_quality_meta = build_site._quality_summary(std_pack_skills)[0] or f"{len(std_pack_skills)} skills"
    assert f'id="packPromptWindowMeta">{std_quality_meta}</span>' in std_html
    assert '>Standard prompt</button>' in std_html
    assert '>Audit (read-only)</button>' in std_html
    assert '<button class="pack-mode-tab" id="packModeStandardBtn" type="button" aria-pressed="true">Standard prompt</button>' in std_html
    assert '<button class="pack-mode-tab" id="packModeAuditBtn" type="button" aria-pressed="false">Audit (read-only)</button>' in std_html
    assert 'id="packModeExplorationBtn"' not in std_html
    assert "packExplorationCostBadge" not in std_html
    assert "Higher turn & token use" not in std_html
    assert "exploration-pill" not in std_html
    std_details_pos = std_html.index('id="packAdvancedModes"')
    std_details_close_pos = std_html.index("</details>")
    assert std_html.index('id="packAgentPrompt"') < std_details_pos
    assert std_details_pos < std_html.index('id="packModeStandardBtn"') < std_details_close_pos
    assert std_details_pos < std_html.index('id="packModeAuditBtn"') < std_details_close_pos
    std_payload_match = re.search(
        r'<script type="application/json" id="packPromptVariants">(.*?)</script>',
        std_html,
        re.S,
    )
    assert std_payload_match, "packPromptVariants payload missing (standard pack)"
    std_payload = json.loads(std_payload_match.group(1))
    assert std_payload["meta"] == {
        "standard": std_quality_meta,
        "audit": f"{len(std_pack_skills)} skills \u00b7 read-only",
    }
    assert std_payload["notes"]["standard"] == f"Standard prompt ({len(std_pack_skills)} skills) \u2014 loads all applicable contracts in one pass."
    assert std_payload["notes"]["audit"] == f"Audit prompt ({len(std_pack_skills)} skills) \u2014 strict read-only inspection with severity-ranked findings and zero file edits."
    assert "Verify before finishing:" in std_payload["standard"]
    std_code_match = re.search(r'<code id="packAgentPrompt">(.*?)</code>', std_html, re.S)
    assert std_code_match, "default standard packAgentPrompt code block missing"
    assert html.unescape(std_code_match.group(1)) == std_payload["standard"]
    assert f'id="packExplorationNote">{html.escape(std_payload["notes"]["standard"])}</p>' in std_html

    # JS <-> Python parity: site/app.js must carry the exact same source-rule
    # and profile-rule strings as scripts/build_site.py.
    app_js = (ROOT / "site" / "app.js").read_text(encoding="utf-8")

    source_block = _extract_js_const_block(app_js, "EXPLORATION_SOURCE_RULES")
    js_rule_keys = [
        quoted or bare
        for quoted, bare in re.findall(
            r'(?m)^[ \t]*(?:"([^"]+)"|([A-Za-z_$][A-Za-z0-9_$]*))[ \t]*:', source_block
        )
    ]
    assert set(js_rule_keys) == set(build_site.EXPLORATION_SOURCE_RULES), js_rule_keys
    js_rules = {}
    for rule_key in build_site.EXPLORATION_SOURCE_RULES:
        js_rules[rule_key] = _js_quoted_value(
            source_block,
            r'(?:"' + re.escape(rule_key) + r'"|\b' + re.escape(rule_key) + r'\b)',
            "EXPLORATION_SOURCE_RULES[" + rule_key + "]",
        )
    assert js_rules == build_site.EXPLORATION_SOURCE_RULES, (
        "EXPLORATION_SOURCE_RULES drift between scripts/build_site.py and site/app.js"
    )

    profile_block = _extract_js_const_block(app_js, "EXPLORATION_PROFILE_RULES")
    header_pattern = (
        r'(?m)^[ \t]*(?:"(dialectic|discovery|architecture)"'
        r'|\b(dialectic|discovery|architecture)\b)\s*:\s*\{'
    )
    headers = list(re.finditer(header_pattern, profile_block))
    assert {m.group(1) or m.group(2) for m in headers} == set(build_site.EXPLORATION_PROFILES), (
        "EXPLORATION_PROFILE_RULES keys missing in site/app.js"
    )
    assert len(headers) == len(build_site.EXPLORATION_PROFILES)
    js_profiles = {}
    for idx, header in enumerate(headers):
        js_profile = header.group(1) or header.group(2)
        seg_start = header.end()
        seg_end = headers[idx + 1].start() if idx + 1 < len(headers) else len(profile_block)
        segment = profile_block[seg_start:seg_end]
        js_profiles[js_profile] = {
            field: _js_quoted_value(
                segment,
                r'(?:"' + field + r'"|\b' + field + r'\b)',
                "EXPLORATION_PROFILE_RULES[" + js_profile + "][" + field + "]",
            )
            for field in ("label", "goal", "divergence", "gate")
        }
    assert js_profiles == build_site.EXPLORATION_PROFILE_RULES, (
        "EXPLORATION_PROFILE_RULES drift between scripts/build_site.py and site/app.js"
    )

    print(f"exploration prompt tests: {len(exp_packs)} packs x 4 source modes + profile/edge/render/parity checks passed")


if __name__ == "__main__":
    main()
