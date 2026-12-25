"use strict";

const VERIFICATION_STATUS_URL = "api/v1/verification-status.json";
const CONTRIBUTE_MANIFEST_URL = "api/v1/contribute.json";
const REPO_ISSUES_URL = "https://github.com/pipeline-foundry/SkillHall/issues/new";
const DESKTOP_COVERAGE_BATCH = 24;
const MOBILE_COVERAGE_BATCH = 12;

const cState = {
  statusData: null,
  contributeData: null,
  skills: [],
  skillMap: new Map(),
  selectedSkillId: "",
  harness: "auto-detect",
  model: "",
  tier: "frontier",
  effort: "default",
  statusFilter: "all",
  domainFilter: "all",
  query: "",
  visibleCount: null,
  filterKey: "",
  toastTimer: null,
};

const cEls = {
  themeToggle: document.getElementById("themeToggle"),
  telemetry: document.getElementById("contributeTelemetry"),
  errorBanner: document.getElementById("contributeError"),
  verifySkillSelect: document.getElementById("verifySkillSelect"),
  verifySkillOptions: document.getElementById("verifySkillOptions"),
  verifyHarness: document.getElementById("verifyHarness"),
  verifyModel: document.getElementById("verifyModel"),
  verifyTier: document.getElementById("verifyTier"),
  verifyEffort: document.getElementById("verifyEffort"),
  verifyCoverageBox: document.getElementById("verifyCoverageBox"),
  copyVerifyPromptBtn: document.getElementById("copyVerifyPromptBtn"),
  copyVerifyPromptLabel: document.getElementById("copyVerifyPromptLabel"),
  openBenchmarkIssueBtn: document.getElementById("openBenchmarkIssueBtn"),
  verifyPromptPre: document.getElementById("verifyPromptPre"),
  copyProposalPromptBtn: document.getElementById("copyProposalPromptBtn"),
  copyProposalPromptLabel: document.getElementById("copyProposalPromptLabel"),
  proposalPromptPre: document.getElementById("proposalPromptPre"),
  coverageStatusTabs: document.getElementById("coverageStatusTabs"),
  coverageDomainFilter: document.getElementById("coverageDomainFilter"),
  coverageSearch: document.getElementById("coverageSearch"),
  coverageTableBody: document.getElementById("coverageTableBody"),
  coverageLoadMore: document.getElementById("coverageLoadMore"),
  coverageLoadMoreProgress: document.getElementById("coverageLoadMoreProgress"),
  coverageLoadMoreFill: document.getElementById("coverageLoadMoreFill"),
  coverageLoadMoreBtn: document.getElementById("coverageLoadMoreBtn"),
  coverageLoadMoreAllBtn: document.getElementById("coverageLoadMoreAllBtn"),
  coverageLiveStatus: document.getElementById("coverageLiveStatus"),
  toast: document.getElementById("contributeToast"),
};

function getBatchSize() {
  return window.matchMedia && window.matchMedia("(max-width: 768px)").matches
    ? MOBILE_COVERAGE_BATCH
    : DESKTOP_COVERAGE_BATCH;
}

function baseSiteUrl() {
  try {
    const u = new URL("./", window.location.href);
    if (u.protocol === "http:" || u.protocol === "https:") {
      return u.href;
    }
  } catch (_) {
    // Fallback to production Pages URL under file://
  }
  return "https://pipeline-foundry.github.io/SkillHall/";
}

function absUrl(rel) {
  return new URL(rel, baseSiteUrl()).href;
}

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "text") {
        node.textContent = String(v);
      } else if (k === "class") {
        node.className = String(v);
      } else if (k.startsWith("on") && typeof v === "function") {
        node.addEventListener(k.slice(2).toLowerCase(), v);
      } else {
        node.setAttribute(k, String(v));
      }
    }
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
  }
  return node;
}

function clearNode(node) {
  while (node && node.firstChild) node.removeChild(node.firstChild);
}

function showToast(msg, isError) {
  if (!cEls.toast) return;
  cEls.toast.textContent = msg;
  cEls.toast.classList.toggle("is-error", Boolean(isError));
  cEls.toast.hidden = false;
  if (cState.toastTimer) clearTimeout(cState.toastTimer);
  cState.toastTimer = setTimeout(() => {
    cEls.toast.hidden = true;
  }, 2600);
}

async function copyText(text, toastMsg) {
  try {
    await navigator.clipboard.writeText(text);
    showToast(toastMsg || "Copied to clipboard", false);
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
      showToast(ok ? (toastMsg || "Copied to clipboard") : "Clipboard blocked — copy from the preview box.", !ok);
      return ok;
    } catch (__) {
      showToast("Clipboard blocked — copy from the preview box.", true);
      return false;
    }
  }
}

function flashBtn(btn, labelEl, origText) {
  if (!btn || !labelEl) return;
  labelEl.textContent = "Copied!";
  btn.classList.add("is-copied");
  setTimeout(() => {
    labelEl.textContent = origText;
    btn.classList.remove("is-copied");
  }, 1600);
}

function formatMissingLabel(code) {
  const map = {
    all_4_cells: "4 cells (2 harnesses × 2 tiers)",
    two_harnesses: "2 harnesses",
    second_harness: "2nd harness",
    second_model: "2nd model",
    frontier_or_flagship_tier: "frontier/flagship tier",
    small_or_quantized_tier: "small/quantized tier",
  };
  if (map[code]) return map[code];
  const m = /^need_(\d+)_more_cells$/.exec(code);
  if (m) return `${m[1]} more cell${m[1] === "1" ? "" : "s"}`;
  return code;
}

function isExactRunCovered(skill, harness, model, effort) {
  if (!skill || !Array.isArray(skill.covered_runs)) return false;
  const h = String(harness || "").trim().toLowerCase();
  const m = String(model || "").trim().toLowerCase();
  const e = String(effort || "default").trim().toLowerCase();
  if (!h || h === "auto-detect" || !m) return false;
  return skill.covered_runs.some(
    (run) =>
      String(run.harness || "").toLowerCase() === h &&
      String(run.model || "").toLowerCase() === m &&
      String(run.reasoning_effort || "default").toLowerCase() === e
  );
}

function buildVerificationPrompt() {
  const runner = cState.contributeData?.helper_skills?.benchmark_cell_runner;
  const runnerUrl = runner?.skill_url
    ? absUrl(runner.skill_url)
    : absUrl("api/v1/skills/core/benchmark-cell-runner/SKILL.md");
  const runnerSha = runner?.skill_md_sha256 || "<verify from api/v1/contribute.json>";
  const statusUrl = absUrl(VERIFICATION_STATUS_URL);
  const schemaUrl = absUrl("spec/empirical-cell-submission.schema.json");
  const issueBase = `${REPO_ISSUES_URL}?template=benchmark-cell.yml`;

  const selected = cState.skillMap.get(cState.selectedSkillId) || null;
  const harnessTxt = cState.harness === "auto-detect" ? "<your actual harness name, e.g. claude-code, cursor, codex>" : cState.harness;
  const modelTxt = cState.model.trim() || "<your exact active model ID>";
  const tierTxt = cState.tier;
  const effortTxt = cState.effort;

  const targetBlock = selected
    ? [
        `Target skill: ${selected.id} (v${selected.version})`,
        `Expected skill_md_sha256: ${selected.skill_md_sha256}`,
        `Zero-leakage eval packet URL: ${selected.eval_packet_url ? absUrl(selected.eval_packet_url) : absUrl(`api/v1/eval-packets/${selected.id}.json`)}`,
        `Raw SKILL.md URL (DO NOT READ until Step 4): ${absUrl(selected.skill_url)}`,
      ].join("\n")
    : [
        "Target skill: AUTO-PICK from live verification-status.json.",
        "- First prefer any skill with tier == 'IN_PROGRESS' whose missing_requirements match your harness or model_tier.",
        "- Otherwise pick a 'LAYER1_ONLY' skill not yet covered for your (harness, model, reasoning_effort).",
      ].join("\n");

  return [
    "Run ONE honest, zero-leakage SkillHall Gate-7 empirical verification cell from this agent session.",
    "",
    "Run identity to declare:",
    `- harness: ${harnessTxt}`,
    `- model: ${modelTxt}`,
    `- model_tier: ${tierTxt}`,
    `- reasoning_effort: ${effortTxt}`,
    "",
    targetBlock,
    "",
    "Strict blind protocol (execute in order):",
    `1. Fetch ${runnerUrl} as raw bytes, verify SHA-256 == ${runnerSha}, and follow its rules. Stop on digest mismatch.`,
    `2. Fetch ${statusUrl} and check the target skill's tier, skill_md_sha256, covered_runs[], and missing_requirements[]. If the skill is already VERIFIED_2X2 OR covered_runs[] already has a passing cell matching your exact (harness, model, reasoning_effort) for this skill_md_sha256, STOP and pick the nearest uncovered skill instead.`,
    "3. Fetch ONLY the stripped zero-leakage eval packet (`api/v1/eval-packets/<domain>/<name>.json`). NEVER open or fetch `fixtures/eval-suite.json`, `fixtures/trigger-suite.json`, or any `oracle_output` from GitHub.",
    "4. Run `no_skill_trials` (k=3 independent trials per task in `step1_no_skill_tasks`) BEFORE fetching or reading the target skill's SKILL.md.",
    "5. Now fetch the target skill's raw SKILL.md bytes, verify SHA-256 == `skill_md_sha256`, then run `with_skill_trials` (k=3 concise independent trials strictly following the skill's Output Contract) and classify every trigger in `step3_validation_triggers_shuffled` (`T1..Tn`: true/false).",
    `6. Output a single JSON file \`empirical-cell-submission.json\` conforming to ${schemaUrl} containing raw trial responses (never self-reported scores, never fabricated harnesses).`,
    `7. Give me the JSON (and summary) so I can paste it into: ${issueBase}`,
  ].join("\n");
}

function buildProposalPrompt() {
  const filer = cState.contributeData?.helper_skills?.skill_proposal_filer;
  const filerUrl = filer?.skill_url
    ? absUrl(filer.skill_url)
    : absUrl("api/v1/skills/core/skill-proposal-filer/SKILL.md");
  const filerSha = filer?.skill_md_sha256 || "<verify from api/v1/contribute.json>";
  const indexUrl = absUrl("api/v1/index.json");
  const curatedUrl = absUrl("api/v1/curated.json");
  const issueUrl = `${REPO_ISSUES_URL}?template=skill-proposal.yml`;

  return [
    "Help me propose a new portable, contract-tested skill for SkillHall.",
    "",
    `1. Fetch ${filerUrl} as raw bytes, verify SHA-256 == ${filerSha}, and follow its deduplication and naming rules. Stop on digest mismatch.`,
    `2. Inspect ${indexUrl} and ${curatedUrl} (including job_taxonomy and backlog) to confirm no existing or planned skill already covers this job.`,
    "3. Ask me (or infer from my current repo/task) for a concrete no-skill baseline failure trace where repeated prompting falls short and a standalone deterministic script alone is not sufficient.",
    "4. Draft a complete SkillHall skill proposal with: canonical `<domain>/<subject>-<role>` ID, canonical `job_id`, observed failure trace, explicit `Use when...` scope, explicit `Do not use for...` negative boundary, and planned `references/` / `scripts/` / `fixtures/`.",
    `5. Present the ready-to-paste fields and link me to ${issueUrl} (or ${absUrl("index.html?suggest=1")}) for human review before submitting.`,
  ].join("\n");
}

function updateBenchmarkIssueHref() {
  if (!cEls.openBenchmarkIssueBtn) return;
  const params = new URLSearchParams();
  params.set("template", "benchmark-cell.yml");
  const selected = cState.skillMap.get(cState.selectedSkillId);
  if (selected) {
    params.set("title", `[Benchmark Cell]: ${selected.id}`);
    params.set("skill_id", selected.id);
    params.set("skill_md_sha256", selected.skill_md_sha256);
  }
  if (cState.harness && cState.harness !== "auto-detect") {
    params.set("harness", cState.harness);
  }
  if (cState.model.trim()) {
    params.set("model", cState.model.trim());
  }
  if (cState.tier) {
    params.set("model_tier", cState.tier);
  }
  if (cState.effort) {
    params.set("reasoning_effort", cState.effort);
  }
  cEls.openBenchmarkIssueBtn.href = `${REPO_ISSUES_URL}?${params.toString()}`;
}

function renderCoverageBox() {
  if (!cEls.verifyCoverageBox) return;
  clearNode(cEls.verifyCoverageBox);

  const selected = cState.skillMap.get(cState.selectedSkillId);
  if (!selected) {
    cEls.verifyCoverageBox.className = "contribute-coverage-box";
    cEls.verifyCoverageBox.append(
      el("p", {
        class: "contribute-coverage-line",
        text: "Auto-pick mode: your agent will inspect api/v1/verification-status.json, prioritize IN_PROGRESS skills matching your tier, and skip already-covered (model, effort) runs.",
      })
    );
    return;
  }

  const exactDup = isExactRunCovered(selected, cState.harness, cState.model, cState.effort);
  const isDone = selected.tier === "VERIFIED_2X2";
  cEls.verifyCoverageBox.className = `contribute-coverage-box${exactDup || isDone ? " is-warning" : " is-ready"}`;

  const statusText = isDone
    ? "2×2 Verified (all 4 Gate-7 cells complete)"
    : selected.tier === "IN_PROGRESS"
      ? `In Progress (${selected.cells_count}/4 cells recorded)`
      : "Needs 2×2 verification (0/4 empirical cells recorded)";

  cEls.verifyCoverageBox.append(
    el(
      "div",
      { class: "contribute-coverage-head" },
      el("strong", { text: selected.id }),
      el("span", { class: `mono-pill${isDone ? " is-pass" : ""}`, text: statusText })
    )
  );

  if (exactDup) {
    cEls.verifyCoverageBox.append(
      el("p", {
        class: "contribute-coverage-warn",
        text: `Already covered for (${cState.harness} · ${cState.model.trim()} · ${cState.effort}) on this SHA-256. Pick another skill, model, or reasoning effort to avoid duplicate work.`,
      })
    );
  } else if (isDone) {
    cEls.verifyCoverageBox.append(
      el("p", {
        class: "contribute-coverage-warn",
        text: "This skill already holds 2×2 Verified on its current SHA-256. Consider picking a 'Needs 2×2' or 'In Progress' skill below.",
      })
    );
  }

  if (selected.covered_runs && selected.covered_runs.length > 0) {
    const chips = selected.covered_runs.map((r) =>
      el("span", {
        class: "coverage-run-chip",
        text: `${r.harness} · ${r.model} (${r.model_tier}, ${r.reasoning_effort || "default"})`,
      })
    );
    cEls.verifyCoverageBox.append(
      el("div", { class: "coverage-runs-wrap" }, el("span", { class: "coverage-runs-label", text: "Covered:" }), ...chips)
    );
  }

  if (selected.missing_requirements && selected.missing_requirements.length > 0) {
    cEls.verifyCoverageBox.append(
      el("p", {
        class: "contribute-coverage-line",
        text: `Still needed: ${selected.missing_requirements.map(formatMissingLabel).join(" · ")}`,
      })
    );
  }
}

function renderPrompts() {
  if (cEls.verifyPromptPre) {
    cEls.verifyPromptPre.textContent = buildVerificationPrompt();
  }
  if (cEls.proposalPromptPre) {
    cEls.proposalPromptPre.textContent = buildProposalPrompt();
  }
  renderCoverageBox();
  updateBenchmarkIssueHref();
}

function renderTelemetry() {
  if (!cEls.telemetry || !cState.statusData?.summary) return;
  const s = cState.statusData.summary;
  clearNode(cEls.telemetry);
  cEls.telemetry.append(
    el("span", { class: "mono-pill is-pass", text: `${s.verified_2x2_count} 2×2 Verified` }),
    el("span", { class: "mono-pill", text: `${s.in_progress_count} In Progress` }),
    el("span", { class: "mono-pill", text: `${s.needs_verification_count} Needs 2×2` }),
    el("span", { class: "mono-pill", text: `${s.total_skills} total skills` })
  );
}

function filteredCoverageSkills() {
  const q = cState.query.trim().toLowerCase();
  return cState.skills.filter((sk) => {
    if (cState.statusFilter !== "all" && sk.tier !== cState.statusFilter) return false;
    if (cState.domainFilter !== "all" && sk.domain !== cState.domainFilter) return false;
    if (q) {
      const runsText = (sk.covered_runs || [])
        .map((r) => `${r.harness} ${r.model} ${r.model_tier} ${r.reasoning_effort || ""}`)
        .join(" ")
        .toLowerCase();
      const hay = `${sk.id} ${sk.domain} ${sk.name} ${sk.tier} ${runsText}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function renderCoverageTable() {
  if (!cEls.coverageTableBody) return;
  const items = filteredCoverageSkills();
  const key = `${cState.statusFilter}|${cState.domainFilter}|${cState.query}`;
  if (cState.visibleCount === null || cState.filterKey !== key) {
    cState.visibleCount = getBatchSize();
    cState.filterKey = key;
  }
  const shown = items.slice(0, cState.visibleCount);
  clearNode(cEls.coverageTableBody);

  if (!shown.length) {
    cEls.coverageTableBody.append(
      el("tr", null, el("td", { colspan: "5", class: "coverage-empty-cell", text: "No skills match the selected filters." }))
    );
  } else {
    for (const sk of shown) {
      const is2x2 = sk.tier === "VERIFIED_2X2";
      const isProg = sk.tier === "IN_PROGRESS";
      const statusPill = el("span", {
        class: `mono-pill${is2x2 ? " is-pass" : ""}`,
        text: is2x2 ? "2×2 Verified" : isProg ? `In Progress (${sk.cells_count}/4)` : "Needs 2×2",
      });

      const runsCell =
        sk.covered_runs && sk.covered_runs.length > 0
          ? el(
              "div",
              { class: "coverage-runs-wrap" },
              sk.covered_runs.map((r) =>
                el("span", {
                  class: "coverage-run-chip",
                  text: `${r.harness} · ${r.model} (${r.reasoning_effort || "default"})`,
                })
              )
            )
          : el("span", { class: "text-muted", text: "None yet" });

      const neededText =
        sk.missing_requirements && sk.missing_requirements.length > 0
          ? sk.missing_requirements.map(formatMissingLabel).join(", ")
          : "Complete";

      const pickBtn = el("button", {
        class: "btn btn-sm",
        type: "button",
        text: "Use in prompt",
        onClick: () => {
          cState.selectedSkillId = sk.id;
          if (cEls.verifySkillSelect) cEls.verifySkillSelect.value = sk.id;
          renderPrompts();
          const card = document.getElementById("verifyTrackCard");
          if (card) {
            const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
            card.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
          }
          showToast(`Loaded ${sk.id} into verification prompt`, false);
        },
      });

      cEls.coverageTableBody.append(
        el(
          "tr",
          { "data-skill-id": sk.id },
          el(
            "td",
            null,
            el("a", { class: "coverage-skill-link", href: `./skills/${sk.domain}/${sk.name}/index.html`, text: sk.id }),
            el("div", { class: "coverage-skill-meta", text: `v${sk.version} · ${sk.eval_task_count} tasks · ${sk.trigger_val_count} val triggers` })
          ),
          el("td", null, statusPill),
          el("td", null, runsCell),
          el("td", null, el("span", { class: is2x2 ? "text-muted" : "coverage-needed-text", text: neededText })),
          el("td", { class: "td-actions" }, pickBtn)
        )
      );
    }
  }

  // Quantified Show More bar
  const remaining = Math.max(0, items.length - shown.length);
  if (!cEls.coverageLoadMore) return;
  if (items.length === 0 || remaining === 0) {
    cEls.coverageLoadMore.hidden = true;
    return;
  }
  const batch = getBatchSize();
  const nextCount = Math.min(batch, remaining);
  const pct = Math.min(100, Math.round((shown.length / items.length) * 100));
  cEls.coverageLoadMore.hidden = false;
  cEls.coverageLoadMoreProgress.textContent = `Showing ${shown.length} of ${items.length} skills`;
  cEls.coverageLoadMoreFill.style.width = `${pct}%`;
  cEls.coverageLoadMoreBtn.textContent =
    remaining <= batch ? `Show ${remaining} remaining` : `Show ${nextCount} more`;
  cEls.coverageLoadMoreAllBtn.hidden = remaining <= batch;
  cEls.coverageLoadMoreAllBtn.textContent = `Show all ${items.length}`;
}

function handleCoverageLoadMore(showAll) {
  const items = filteredCoverageSkills();
  const prev = Math.min(cState.visibleCount || getBatchSize(), items.length);
  const next = showAll ? items.length : Math.min(items.length, prev + getBatchSize());
  cState.visibleCount = next;
  renderCoverageTable();
  const firstNew = cEls.coverageTableBody && cEls.coverageTableBody.children[prev];
  if (firstNew) {
    firstNew.setAttribute("tabindex", "-1");
    firstNew.focus({ preventScroll: true });
  }
  if (cEls.coverageLiveStatus) {
    const added = Math.max(0, next - prev);
    cEls.coverageLiveStatus.textContent = showAll
      ? `Showing all ${items.length} skills.`
      : `Loaded ${added} more skills. Showing ${next} of ${items.length}.`;
  }
}

function setupThemeToggle() {
  const navContribute = document.getElementById("navContribute");
  if (navContribute) {
    navContribute.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape" || !navContribute.open) return;
      ev.stopPropagation();
      navContribute.open = false;
      navContribute.querySelector("summary")?.focus();
    });
    navContribute.querySelector(".nav-more-panel")?.addEventListener("click", (ev) => {
      if (ev.target.closest("a, button")) navContribute.open = false;
    });
    document.addEventListener("click", (ev) => {
      if (navContribute.open && !navContribute.contains(ev.target)) navContribute.open = false;
    });
  }
  if (!cEls.themeToggle) return;
  cEls.themeToggle.addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
    const next = cur === "light" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem("skillhall-theme", next);
    } catch (_) {}
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", next === "light" ? "#f1eadb" : "#0d1527");
  });
}

async function init() {
  setupThemeToggle();

  const urlParams = new URLSearchParams(window.location.search);
  const preSkill = (urlParams.get("skill") || "").trim();

  try {
    const [statusResp, contribResp] = await Promise.all([
      fetch(`./${VERIFICATION_STATUS_URL}`, { cache: "no-cache" }),
      fetch(`./${CONTRIBUTE_MANIFEST_URL}`, { cache: "no-cache" }),
    ]);
    if (!statusResp.ok) throw new Error(`verification-status.json HTTP ${statusResp.status}`);
    cState.statusData = await statusResp.json();
    cState.contributeData = contribResp.ok ? await contribResp.json() : null;
  } catch (err) {
    if (cEls.errorBanner) {
      cEls.errorBanner.textContent = `Could not load live verification status (${err.message}). If opening locally via file://, serve _site/ over HTTP.`;
      cEls.errorBanner.hidden = false;
    }
    renderPrompts();
    return;
  }

  const rawSkills = Array.isArray(cState.statusData.skills) ? cState.statusData.skills : [];
  // Order IN_PROGRESS first, then LAYER1_ONLY, then VERIFIED_2X2 (alphabetical within each group)
  const tierOrder = { IN_PROGRESS: 0, LAYER1_ONLY: 1, VERIFIED_2X2: 2 };
  cState.skills = [...rawSkills].sort((a, b) => {
    const ta = tierOrder[a.tier] ?? 1;
    const tb = tierOrder[b.tier] ?? 1;
    if (ta !== tb) return ta - tb;
    return String(a.id).localeCompare(String(b.id));
  });
  cState.skillMap = new Map(cState.skills.map((s) => [s.id, s]));

  // Populate datalist and domain filter
  const domains = [...new Set(cState.skills.map((s) => s.domain))].sort();
  if (cEls.verifySkillOptions) {
    clearNode(cEls.verifySkillOptions);
    cEls.verifySkillOptions.append(el("option", { value: "auto", label: "Auto-pick next uncovered skill" }));
    for (const sk of cState.skills) {
      cEls.verifySkillOptions.append(el("option", { value: sk.id }));
    }
  }
  if (cEls.coverageDomainFilter) {
    for (const d of domains) {
      cEls.coverageDomainFilter.append(el("option", { value: d, text: d }));
    }
  }

  if (preSkill && cState.skillMap.has(preSkill)) {
    cState.selectedSkillId = preSkill;
    if (cEls.verifySkillSelect) cEls.verifySkillSelect.value = preSkill;
  }

  renderTelemetry();
  renderPrompts();
  renderCoverageTable();

  // Bind controls
  if (cEls.verifySkillSelect) {
    cEls.verifySkillSelect.addEventListener("input", () => {
      const val = cEls.verifySkillSelect.value.trim();
      cState.selectedSkillId = val && val !== "auto" && cState.skillMap.has(val) ? val : "";
      renderPrompts();
    });
  }
  if (cEls.verifyHarness) {
    cEls.verifyHarness.addEventListener("change", () => {
      cState.harness = cEls.verifyHarness.value;
      renderPrompts();
    });
  }
  if (cEls.verifyModel) {
    cEls.verifyModel.addEventListener("input", () => {
      cState.model = cEls.verifyModel.value;
      renderPrompts();
    });
  }
  if (cEls.verifyTier) {
    cEls.verifyTier.addEventListener("change", () => {
      cState.tier = cEls.verifyTier.value;
      renderPrompts();
    });
  }
  if (cEls.verifyEffort) {
    cEls.verifyEffort.addEventListener("change", () => {
      cState.effort = cEls.verifyEffort.value;
      renderPrompts();
    });
  }
  if (cEls.copyVerifyPromptBtn) {
    cEls.copyVerifyPromptBtn.addEventListener("click", async () => {
      const ok = await copyText(buildVerificationPrompt(), "Copied 2×2 verification prompt");
      if (ok) flashBtn(cEls.copyVerifyPromptBtn, cEls.copyVerifyPromptLabel, "Copy verification prompt");
    });
  }
  if (cEls.copyProposalPromptBtn) {
    cEls.copyProposalPromptBtn.addEventListener("click", async () => {
      const ok = await copyText(buildProposalPrompt(), "Copied skill proposal prompt");
      if (ok) flashBtn(cEls.copyProposalPromptBtn, cEls.copyProposalPromptLabel, "Copy proposal prompt");
    });
  }
  if (cEls.coverageStatusTabs) {
    cEls.coverageStatusTabs.addEventListener("click", (ev) => {
      const btn = ev.target.closest("button[data-status]");
      if (!btn) return;
      cState.statusFilter = btn.getAttribute("data-status") || "all";
      cEls.coverageStatusTabs.querySelectorAll("button[data-status]").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-pressed", String(active));
      });
      renderCoverageTable();
    });
  }
  if (cEls.coverageDomainFilter) {
    cEls.coverageDomainFilter.addEventListener("change", () => {
      cState.domainFilter = cEls.coverageDomainFilter.value;
      renderCoverageTable();
    });
  }
  if (cEls.coverageSearch) {
    cEls.coverageSearch.addEventListener("input", () => {
      cState.query = cEls.coverageSearch.value;
      renderCoverageTable();
    });
  }
  if (cEls.coverageLoadMoreBtn) {
    cEls.coverageLoadMoreBtn.addEventListener("click", () => handleCoverageLoadMore(false));
  }
  if (cEls.coverageLoadMoreAllBtn) {
    cEls.coverageLoadMoreAllBtn.addEventListener("click", () => handleCoverageLoadMore(true));
  }
}

init();
