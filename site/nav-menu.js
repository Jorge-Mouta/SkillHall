"use strict";

(function () {
  let cachedContribute = null;
  let contributePromise = null;

  function resolveRelRoot(panel) {
    const raw = panel && panel.getAttribute("data-root");
    return raw && raw.length ? raw : "./";
  }

  function resolveSiteBase(relRoot) {
    try {
      const u = new URL(relRoot || "./", window.location.href);
      if (u.protocol === "http:" || u.protocol === "https:") return u.href;
    } catch (_) {}
    return "https://pipeline-foundry.github.io/SkillHall/";
  }

  async function loadContributeManifest(relRoot) {
    if (cachedContribute) return cachedContribute;
    if (!contributePromise) {
      contributePromise = fetch(`${relRoot}api/v1/contribute.json`, { cache: "no-cache" })
        .then((res) => (res.ok ? res.json() : null))
        .then((data) => {
          cachedContribute = data;
          return data;
        })
        .catch(() => null);
    }
    return contributePromise;
  }

  function buildPromptText(kind, relRoot, manifest) {
    const base = resolveSiteBase(relRoot);
    const abs = (p) => new URL(p, base).href;
    const issuesBase = "https://github.com/pipeline-foundry/SkillHall/issues/new";

    if (kind === "propose") {
      const filer = manifest && manifest.helper_skills && manifest.helper_skills.skill_proposal_filer;
      const filerUrl = filer && filer.skill_url ? abs(filer.skill_url) : abs("api/v1/skills/core/skill-proposal-filer/SKILL.md");
      const filerSha = (filer && filer.skill_md_sha256) || "<verify from api/v1/contribute.json>";
      return [
        "Help me propose a new portable, contract-tested skill for SkillHall.",
        "",
        `1. Fetch ${filerUrl} as raw bytes, verify SHA-256 == ${filerSha}, and follow its deduplication and naming rules. Stop on digest mismatch.`,
        `2. Inspect ${abs("api/v1/index.json")} and ${abs("api/v1/curated.json")} (including job_taxonomy and backlog) to confirm no existing or planned skill already covers this job.`,
        "3. Ask me (or infer from my current repo/task) for a concrete no-skill baseline failure trace where repeated prompting falls short and a standalone deterministic script alone is not sufficient.",
        "4. Draft a complete SkillHall skill proposal with: canonical `<domain>/<subject>-<role>` ID, canonical `job_id`, observed failure trace, explicit `Use when...` scope, explicit `Do not use for...` negative boundary, and planned `references/` / `scripts/` / `fixtures/`.",
        `5. Present the ready-to-paste fields and link me to ${issuesBase}?template=skill-proposal.yml (or ${abs("index.html?suggest=1")}) for human review before submitting.`,
      ].join("\n");
    }

    const runner = manifest && manifest.helper_skills && manifest.helper_skills.benchmark_cell_runner;
    const runnerUrl = runner && runner.skill_url ? abs(runner.skill_url) : abs("api/v1/skills/core/benchmark-cell-runner/SKILL.md");
    const runnerSha = (runner && runner.skill_md_sha256) || "<verify from api/v1/contribute.json>";
    return [
      "Run ONE honest, zero-leakage SkillHall Gate-7 empirical verification cell from this agent session.",
      "",
      "Run identity to declare:",
      "- harness: <your actual harness name, e.g. claude-code, cursor, codex, windsurf, gemini-cli, opencode, antigravity>",
      "- model: <your exact active model ID>",
      "- model_tier: <frontier | flagship | small | quantized>",
      "- reasoning_effort: <none | low | medium | high | xhigh | default | unknown>",
      "",
      "Target skill: AUTO-PICK from live verification-status.json.",
      "- First prefer any skill with tier == 'IN_PROGRESS' whose missing_requirements match your harness or model_tier.",
      "- Otherwise pick a 'LAYER1_ONLY' skill not yet covered for your (harness, model, reasoning_effort).",
      "",
      "Strict blind protocol (execute in order):",
      `1. Fetch ${runnerUrl} as raw bytes, verify SHA-256 == ${runnerSha}, and follow its rules. Stop on digest mismatch.`,
      `2. Fetch ${abs("api/v1/verification-status.json")} and check the target skill's tier, skill_md_sha256, covered_runs[], and missing_requirements[]. Skip any skill that is already VERIFIED_2X2 or already covered for your exact (harness, model, reasoning_effort) on this skill_md_sha256.`,
      "3. Fetch ONLY the stripped zero-leakage eval packet (`api/v1/eval-packets/<domain>/<name>.json`). NEVER open or fetch `fixtures/eval-suite.json`, `fixtures/trigger-suite.json`, or any `oracle_output` from GitHub.",
      "4. Run `no_skill_trials` (k=3 independent trials per task in `step1_no_skill_tasks`) BEFORE fetching or reading the target skill's SKILL.md.",
      "5. Now fetch the target skill's raw SKILL.md bytes, verify SHA-256 == `skill_md_sha256`, then run `with_skill_trials` (k=3 concise independent trials strictly following the skill's Output Contract) and classify every trigger in `step3_validation_triggers_shuffled` (`T1..Tn`: true/false).",
      `6. Output a single JSON file \`empirical-cell-submission.json\` conforming to ${abs("spec/empirical-cell-submission.schema.json")} containing raw trial responses (never self-reported scores, never fabricated harnesses).`,
      `7. Give me the JSON (and summary) so I can paste it into: ${issuesBase}?template=benchmark-cell.yml`,
    ].join("\n");
  }

  async function writeClipboard(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (_) {
      try {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "true");
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        const ok = document.execCommand("copy");
        ta.remove();
        return ok;
      } catch (__) {
        return false;
      }
    }
  }

  function showNavToast(message) {
    const existingText = document.getElementById("toastText");
    const existingToast = document.getElementById("toast");
    if (existingText && existingToast) {
      existingText.textContent = message;
      existingToast.hidden = false;
      clearTimeout(existingToast._navTimer);
      existingToast._navTimer = setTimeout(() => {
        existingToast.hidden = true;
      }, 2400);
      return;
    }
    const contribToast = document.getElementById("contributeToast");
    if (contribToast) {
      contribToast.textContent = message;
      contribToast.hidden = false;
      clearTimeout(contribToast._navTimer);
      contribToast._navTimer = setTimeout(() => {
        contribToast.hidden = true;
      }, 2400);
    }
  }

  function positionPanel(trigger, panel) {
    if (!trigger || !panel || panel.hidden) return;
    const isNarrow = window.matchMedia && window.matchMedia("(max-width: 760px)").matches;
    if (isNarrow) {
      const rect = trigger.getBoundingClientRect();
      panel.style.position = "fixed";
      panel.style.top = `${Math.round(rect.bottom + 8)}px`;
      panel.style.left = "12px";
      panel.style.right = "12px";
      panel.style.width = "auto";
    } else {
      panel.style.position = "";
      panel.style.top = "";
      panel.style.left = "";
      panel.style.right = "";
      panel.style.width = "";
    }
  }

  function closeAll(exceptRoot) {
    document.querySelectorAll(".nav-disclosure").forEach((root) => {
      if (root === exceptRoot) return;
      const btn = root.querySelector(".nav-disclosure-trigger");
      const panel = root.querySelector(".nav-popover");
      if (btn) btn.setAttribute("aria-expanded", "false");
      if (panel) panel.hidden = true;
    });
  }

  function initHeaderDisclosures() {
    const disclosures = Array.from(document.querySelectorAll(".nav-disclosure"));
    if (!disclosures.length) return;

    disclosures.forEach((root) => {
      const btn = root.querySelector(".nav-disclosure-trigger");
      const panel = root.querySelector(".nav-popover");
      if (!btn || !panel) return;
      const relRoot = resolveRelRoot(panel);

      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const willOpen = btn.getAttribute("aria-expanded") !== "true";
        closeAll(root);
        const navMore = document.getElementById("navMore");
        if (willOpen && navMore && navMore.open) navMore.open = false;
        btn.setAttribute("aria-expanded", String(willOpen));
        panel.hidden = !willOpen;
        if (willOpen) {
          positionPanel(btn, panel);
          loadContributeManifest(relRoot);
        }
      });

      panel.addEventListener("click", async (ev) => {
        const copyBtn = ev.target.closest("button[data-copy-prompt]");
        if (copyBtn) {
          ev.preventDefault();
          ev.stopPropagation();
          const kind = copyBtn.getAttribute("data-copy-prompt");
          const manifest = await loadContributeManifest(relRoot);
          const prompt = buildPromptText(kind, relRoot, manifest);
          const ok = await writeClipboard(prompt);
          const labelSpan = copyBtn.querySelector("span") || copyBtn;
          const prevLabel = copyBtn.getAttribute("data-orig-label") || labelSpan.textContent;
          copyBtn.setAttribute("data-orig-label", prevLabel);
          if (ok) {
            labelSpan.textContent = "Copied!";
            copyBtn.classList.add("is-copied");
            showNavToast(kind === "propose" ? "Copied skill proposal prompt" : "Copied 2×2 verification prompt");
            clearTimeout(copyBtn._resetTimer);
            copyBtn._resetTimer = setTimeout(() => {
              labelSpan.textContent = prevLabel;
              copyBtn.classList.remove("is-copied");
            }, 1600);
          } else {
            showNavToast("Clipboard blocked — open Contribute to copy.");
          }
          return;
        }
        if (ev.target.closest("a, button")) {
          btn.setAttribute("aria-expanded", "false");
          panel.hidden = true;
        }
      });

      root.addEventListener("keydown", (ev) => {
        if (ev.key !== "Escape") return;
        if (btn.getAttribute("aria-expanded") !== "true") return;
        ev.stopPropagation();
        btn.setAttribute("aria-expanded", "false");
        panel.hidden = true;
        btn.focus();
      });
    });

    document.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape") return;
      disclosures.forEach((root) => {
        const btn = root.querySelector(".nav-disclosure-trigger");
        const panel = root.querySelector(".nav-popover");
        if (btn && panel && !panel.hidden) {
          ev.preventDefault();
          btn.setAttribute("aria-expanded", "false");
          panel.hidden = true;
          btn.focus();
        }
      });
    });

    document.addEventListener("click", (ev) => {
      disclosures.forEach((root) => {
        if (!root.contains(ev.target)) {
          const btn = root.querySelector(".nav-disclosure-trigger");
          const panel = root.querySelector(".nav-popover");
          if (btn && btn.getAttribute("aria-expanded") === "true") {
            btn.setAttribute("aria-expanded", "false");
            if (panel) panel.hidden = true;
          }
        }
      });
    });

    window.addEventListener("resize", () => {
      disclosures.forEach((root) => {
        const btn = root.querySelector(".nav-disclosure-trigger");
        const panel = root.querySelector(".nav-popover");
        if (btn && panel && !panel.hidden) positionPanel(btn, panel);
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initHeaderDisclosures);
  } else {
    initHeaderDisclosures();
  }
})();
