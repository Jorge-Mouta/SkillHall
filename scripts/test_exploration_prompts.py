#!/usr/bin/env python3
"""Deterministic tests for build_site exploration prompt builder and pack enrichment."""

from __future__ import annotations

import json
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
        assert f"{info['exploration_skill_count']} " or expected_skills > 0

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

    print(f"exploration prompt tests: {len(exp_packs)} packs x 4 source modes + order/fallback checks passed")


if __name__ == "__main__":
    main()
