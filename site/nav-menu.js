"use strict";

(function () {
  let cachedContribute = null;
  let contributePromise = null;
  let cachedStatus = null;
  let statusPromise = null;
  let modalState = null;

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

  async function loadVerificationStatus(relRoot) {
    if (cachedStatus) return cachedStatus;
    if (!statusPromise) {
      statusPromise = fetch(`${relRoot}api/v1/verification-status.json`, { cache: "no-cache" })
        .then((res) => (res.ok ? res.json() : null))
        .then((data) => {
          cachedStatus = data;
          return data;
        })
        .catch(() => null);
    }
    return statusPromise;
  }

  function buildPromptText(kind, relRoot, manifest, targetSkillId) {
    const base = resolveSiteBase(relRoot);
    const abs = (p) => new URL(p, base).href;
    const issuesBase = "https://github.com/pipeline-foundry/SkillHall/issues/new";

    if (kind === "propose") {
      const filer = manifest && manifest.helper_skills && manifest.helper_skills.skill_proposal_filer;
      const filerUrl =
        filer && filer.skill_url ? abs(filer.skill_url) : abs("api/v1/skills/core/skill-proposal-filer/SKILL.md");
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
    const runnerUrl =
      runner && runner.skill_url ? abs(runner.skill_url) : abs("api/v1/skills/core/benchmark-cell-runner/SKILL.md");
    const runnerSha = (runner && runner.skill_md_sha256) || "<verify from api/v1/contribute.json>";
    const cleanTarget = String(targetSkillId || "").trim();
    const targetLines = cleanTarget && cleanTarget !== "auto"
      ? [
          `Target skill: ${cleanTarget}`,
          `- Confirm in verification-status.json that ${cleanTarget} is not already VERIFIED_2X2 or covered for your exact (harness, model, reasoning_effort) on the live skill_md_sha256.`,
        ]
      : [
          "Target skill: AUTO-PICK from live verification-status.json.",
          "- First prefer any skill with tier == 'IN_PROGRESS' whose missing_requirements match your harness or model_tier.",
          "- Otherwise pick a 'LAYER1_ONLY' skill not yet covered for your (harness, model, reasoning_effort).",
        ];

    return [
      "Run ONE honest, zero-leakage SkillHall Gate-7 empirical verification cell from this agent session.",
      "",
      "Run identity to declare:",
      "- harness: <your actual harness name, e.g. claude-code, cursor, codex, windsurf, gemini-cli, opencode, antigravity>",
      "- model: <your exact active model ID>",
      "- model_tier: <frontier | flagship | small | quantized>",
      "- reasoning_effort: <none | low | medium | high | xhigh | default | unknown>",
      "",
      ...targetLines,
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

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      Object.entries(attrs).forEach(([k, v]) => {
        if (v === null || v === undefined || v === false) return;
        if (k === "text") node.textContent = String(v);
        else if (k === "class") node.className = String(v);
        else if (k === "hidden") node.hidden = Boolean(v);
        else node.setAttribute(k, String(v));
      });
    }
    if (children) {
      (Array.isArray(children) ? children : [children]).forEach((child) => {
        if (child === null || child === undefined) return;
        node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
      });
    }
    return node;
  }

  function ensureContributeModal(relRoot) {
    if (modalState) {
      modalState.relRoot = relRoot;
      return modalState;
    }

    const closeBtn = el("button", {
      class: "cm-close-btn",
      type: "button",
      "aria-label": "Close Contribute dialog",
      text: "×",
    });

    const tabVerify = el("button", {
      class: "cm-tab",
      id: "cmTabVerify",
      type: "button",
      role: "tab",
      "aria-selected": "true",
      "aria-controls": "cmPanelVerify",
      text: "Verify a skill (2×2)",
    });

    const tabPropose = el("button", {
      class: "cm-tab",
      id: "cmTabPropose",
      type: "button",
      role: "tab",
      "aria-selected": "false",
      "aria-controls": "cmPanelPropose",
      text: "Suggest a skill",
    });

    const verifyStatusBadge = el("span", {
      class: "cm-status-pill",
      id: "cmVerifyStatusPill",
      text: "Zero-leakage blind benchmark",
    });

    const verifySkillSelect = el("select", {
      class: "cm-select",
      id: "cmVerifySkill",
      "aria-label": "Target skill to verify",
    }, [
      el("option", { value: "auto", text: "Auto-pick next skill needing 2×2 verification" }),
    ]);

    const verifyPreview = el("pre", { class: "cm-prompt-box", id: "cmVerifyPreview" });
    const verifyCopyBtn = el("button", {
      class: "btn btn-primary cm-primary-btn",
      id: "cmCopyVerifyBtn",
      type: "button",
      text: "Copy verification prompt",
    });
    const verifyGithubLink = el("a", {
      class: "btn btn-secondary",
      href: "https://github.com/pipeline-foundry/SkillHall/issues/new?template=benchmark-cell.yml",
      target: "_blank",
      rel: "noopener noreferrer",
      text: "Submit result on GitHub →",
    });
    const verifyHubLink = el("a", {
      class: "cm-quiet-link",
      id: "cmCoverageHubLink",
      href: `${relRoot}contribute.html`,
      text: "Full coverage table →",
    });

    const panelVerify = el("div", {
      class: "cm-panel",
      id: "cmPanelVerify",
      role: "tabpanel",
      "aria-labelledby": "cmTabVerify",
    }, [
      el("div", { class: "cm-steps" }, [
        el("span", { class: "cm-step", text: "1. Pick a skill (or Auto)" }),
        el("span", { class: "cm-step-sep", "aria-hidden": "true", text: "→" }),
        el("span", { class: "cm-step", text: "2. Paste prompt into your AI agent" }),
        el("span", { class: "cm-step-sep", "aria-hidden": "true", text: "→" }),
        el("span", { class: "cm-step", text: "3. Submit JSON on GitHub" }),
      ]),
      el("div", { class: "cm-picker-row" }, [
        el("label", { class: "sr-only", for: "cmVerifySkill", text: "Target skill to verify" }),
        verifySkillSelect,
        verifyStatusBadge,
      ]),
      verifyPreview,
      el("div", { class: "cm-actions" }, [
        verifyCopyBtn,
        verifyGithubLink,
        verifyHubLink,
      ]),
    ]);

    const proposePreview = el("pre", { class: "cm-prompt-box", id: "cmProposePreview" });
    const proposeCopyBtn = el("button", {
      class: "btn btn-primary cm-primary-btn",
      id: "cmCopyProposeBtn",
      type: "button",
      text: "Copy proposal prompt",
    });
    const proposeFormBtn = el("button", {
      class: "btn btn-secondary",
      id: "cmOpenSuggestFormBtn",
      type: "button",
      text: "Open suggestion form",
    });
    const proposeGithubLink = el("a", {
      class: "cm-quiet-link",
      href: "https://github.com/pipeline-foundry/SkillHall/issues/new?template=skill-proposal.yml",
      target: "_blank",
      rel: "noopener noreferrer",
      text: "GitHub template →",
    });

    const panelPropose = el("div", {
      class: "cm-panel",
      id: "cmPanelPropose",
      role: "tabpanel",
      "aria-labelledby": "cmTabPropose",
      hidden: true,
    }, [
      el("div", { class: "cm-steps" }, [
        el("span", { class: "cm-step", text: "1. Copy prompt into your AI agent" }),
        el("span", { class: "cm-step-sep", "aria-hidden": "true", text: "→" }),
        el("span", { class: "cm-step", text: "2. Agent checks overlap & drafts spec" }),
        el("span", { class: "cm-step-sep", "aria-hidden": "true", text: "→" }),
        el("span", { class: "cm-step", text: "3. File via form or GitHub" }),
      ]),
      proposePreview,
      el("div", { class: "cm-actions" }, [
        proposeCopyBtn,
        proposeFormBtn,
        proposeGithubLink,
      ]),
    ]);

    const dialog = el("div", {
      class: "cm-dialog",
      id: "contributeModal",
      role: "dialog",
      "aria-modal": "true",
      "aria-labelledby": "cmModalTitle",
    }, [
      el("div", { class: "cm-head" }, [
        el("div", { class: "cm-head-copy" }, [
          el("h2", { class: "cm-title", id: "cmModalTitle", text: "Contribute to SkillHall" }),
          el("p", {
            class: "cm-subtitle",
            text: "Use your AI agent to verify skills or suggest new ones — no repo clone required.",
          }),
        ]),
        closeBtn,
      ]),
      el("div", { class: "cm-tabs", role: "tablist", "aria-label": "Contribution type" }, [
        tabVerify,
        tabPropose,
      ]),
      panelVerify,
      panelPropose,
    ]);

    const backdrop = el("div", {
      class: "cm-backdrop",
      id: "contributeModalBackdrop",
      hidden: true,
    }, dialog);

    document.body.appendChild(backdrop);

    const stateObj = {
      relRoot,
      triggerBtn: null,
      activeTab: "verify",
      backdrop,
      dialog,
      closeBtn,
      tabVerify,
      tabPropose,
      panelVerify,
      panelPropose,
      verifySkillSelect,
      verifyStatusBadge,
      verifyPreview,
      verifyCopyBtn,
      verifyHubLink,
      proposePreview,
      proposeCopyBtn,
      proposeFormBtn,
      skillsPopulated: false,
    };

    function setTab(next) {
      stateObj.activeTab = next === "propose" ? "propose" : "verify";
      const isVerify = stateObj.activeTab === "verify";
      tabVerify.setAttribute("aria-selected", String(isVerify));
      tabPropose.setAttribute("aria-selected", String(!isVerify));
      panelVerify.hidden = !isVerify;
      panelPropose.hidden = isVerify;
    }

    function refreshPrompts() {
      verifyPreview.textContent = buildPromptText(
        "verify",
        stateObj.relRoot,
        cachedContribute,
        verifySkillSelect.value
      );
      proposePreview.textContent = buildPromptText("propose", stateObj.relRoot, cachedContribute);
      verifyHubLink.setAttribute("href", `${stateObj.relRoot}contribute.html`);
    }

    function closeModal(restoreFocus) {
      if (backdrop.hidden) return;
      backdrop.hidden = true;
      document.body.classList.remove("cm-open");
      if (restoreFocus && stateObj.triggerBtn) {
        stateObj.triggerBtn.focus();
      }
    }

    async function flashCopy(btn, kind) {
      const manifest = await loadContributeManifest(stateObj.relRoot);
      const text = buildPromptText(kind, stateObj.relRoot, manifest, verifySkillSelect.value);
      const ok = await writeClipboard(text);
      const orig = btn.getAttribute("data-orig") || btn.textContent;
      btn.setAttribute("data-orig", orig);
      if (ok) {
        btn.textContent = "Copied!";
        btn.classList.add("is-copied");
        showNavToast(kind === "propose" ? "Copied skill proposal prompt" : "Copied 2×2 verification prompt");
        clearTimeout(btn._resetTimer);
        btn._resetTimer = setTimeout(() => {
          btn.textContent = orig;
          btn.classList.remove("is-copied");
        }, 1600);
      } else {
        showNavToast("Clipboard blocked — select and copy the prompt above.");
      }
    }

    tabVerify.addEventListener("click", () => setTab("verify"));
    tabPropose.addEventListener("click", () => setTab("propose"));
    closeBtn.addEventListener("click", () => closeModal(true));
    backdrop.addEventListener("click", (ev) => {
      if (ev.target === backdrop) closeModal(true);
    });
    verifySkillSelect.addEventListener("change", refreshPrompts);
    verifyCopyBtn.addEventListener("click", () => flashCopy(verifyCopyBtn, "verify"));
    proposeCopyBtn.addEventListener("click", () => flashCopy(proposeCopyBtn, "propose"));
    proposeFormBtn.addEventListener("click", () => {
      closeModal(false);
      if (document.getElementById("suggestBackdrop")) {
        window.dispatchEvent(new CustomEvent("skillhall:open-suggest"));
        return;
      }
      window.location.href = `${stateObj.relRoot}index.html?suggest=1`;
    });

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && !backdrop.hidden) {
        ev.preventDefault();
        closeModal(true);
      }
    });

    stateObj.open = async (triggerBtn, initialTab) => {
      stateObj.triggerBtn = triggerBtn || null;
      setTab(initialTab || "verify");
      refreshPrompts();
      backdrop.hidden = false;
      document.body.classList.add("cm-open");
      closeBtn.focus();

      const [manifest, status] = await Promise.all([
        loadContributeManifest(stateObj.relRoot),
        loadVerificationStatus(stateObj.relRoot),
      ]);
      if (manifest) refreshPrompts();
      if (status && !stateObj.skillsPopulated && Array.isArray(status.skills)) {
        stateObj.skillsPopulated = true;
        const uncovered = status.skills.filter((s) => s.tier !== "VERIFIED_2X2");
        const inProg = status.skills.filter((s) => s.tier === "IN_PROGRESS");
        verifyStatusBadge.textContent = `${uncovered.length} skills need 2×2${inProg.length ? ` · ${inProg.length} in progress` : ""}`;
        const ordered = [
          ...inProg,
          ...status.skills.filter((s) => s.tier === "LAYER1_ONLY"),
        ];
        ordered.forEach((skill) => {
          const tag = skill.tier === "IN_PROGRESS" ? " [In Progress]" : "";
          verifySkillSelect.appendChild(
            el("option", { value: skill.id, text: `${skill.id}${tag}` })
          );
        });
      }
    };

    modalState = stateObj;
    return modalState;
  }

  function initContributeTrigger() {
    const btn = document.getElementById("contributeMenuBtn");
    if (!btn) return;
    const relRoot = btn.getAttribute("data-root") || "./";
    btn.addEventListener("click", (ev) => {
      ev.preventDefault();
      const navMore = document.getElementById("navMore");
      if (navMore && navMore.open) navMore.open = false;
      const modal = ensureContributeModal(relRoot);
      modal.open(btn, "verify");
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initContributeTrigger);
  } else {
    initContributeTrigger();
  }
})();
