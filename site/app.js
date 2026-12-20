const CATALOG_URL = "./catalog.json";

const state = {
  catalog: null,
  skills: [],
  packs: [],
  query: "",
  domain: "all",
  tag: "all",
  sort: "name",
  modalSkill: null,
  lastFocus: null,
};

const els = {
  search: document.getElementById("search"),
  sort: document.getElementById("sort"),
  grid: document.getElementById("grid"),
  emptyState: document.getElementById("emptyState"),
  resetFilters: document.getElementById("resetFilters"),
  counters: document.getElementById("counters"),
  domainPills: document.getElementById("domainPills"),
  tagPills: document.getElementById("tagPills"),
  domainPacks: document.getElementById("domainPacks"),
  downloadAll: document.getElementById("downloadAll"),
  cloneSnippet: document.getElementById("cloneSnippet"),
  copyClone: document.getElementById("copyClone"),
  errorBanner: document.getElementById("errorBanner"),
  modalBackdrop: document.getElementById("modalBackdrop"),
  modal: document.getElementById("modal"),
  modalTitle: document.getElementById("modalTitle"),
  modalBody: document.getElementById("modalBody"),
  modalClose: document.getElementById("modalClose"),
  themeToggle: document.getElementById("themeToggle"),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function showError(message) {
  els.errorBanner.hidden = false;
  els.errorBanner.textContent = message;
}

function hideError() {
  els.errorBanner.hidden = true;
  els.errorBanner.textContent = "";
}

function normalize(value) {
  return String(value ?? "").toLowerCase();
}

function skillKey(skill) {
  return `${skill.domain}/${skill.name}`;
}

function filteredSkills() {
  const q = state.query.trim().toLowerCase();
  let items = state.skills.filter((skill) => {
    if (state.domain !== "all" && skill.domain !== state.domain) return false;
    if (state.tag !== "all" && !(skill.tags || []).includes(state.tag)) return false;
    if (!q) return true;
    const haystack = [
      skill.name,
      skill.domain,
      skill.summary,
      skill.version,
      ...(skill.tags || []),
    ].join(" ").toLowerCase();
    return haystack.includes(q);
  });

  items.sort((a, b) => {
    if (state.sort === "domain") return String(a.domain).localeCompare(String(b.domain));
    if (state.sort === "version") return String(b.version).localeCompare(String(a.version));
    return String(a.name).localeCompare(String(b.name));
  });
  return items;
}

function renderCounters() {
  const domains = new Set(state.skills.map((s) => s.domain)).size;
  els.counters.innerHTML = `
    <span class="counter">Total Skills: ${state.skills.length}</span>
    <span class="counter">Domains: ${domains}</span>
    <span class="counter">Last Built: ${escapeHtml(state.catalog?.generated_at || "unknown")}</span>
  `;
}

function renderDomainPills() {
  const counts = new Map();
  state.skills.forEach((skill) => counts.set(skill.domain, (counts.get(skill.domain) || 0) + 1));
  const all = `<button class="pill ${state.domain === "all" ? "active" : ""}" data-domain="all" type="button">All (${state.skills.length})</button>`;
  const pills = [...counts.entries()]
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([domain, count]) => `<button class="pill ${state.domain === domain ? "active" : ""}" data-domain="${escapeHtml(domain)}" type="button">${escapeHtml(domain)} (${count})</button>`)
    .join("");
  els.domainPills.innerHTML = all + pills;
  els.domainPills.querySelectorAll("button[data-domain]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.domain = btn.getAttribute("data-domain");
      render();
    });
  });
}

function renderTagPills() {
  const counts = new Map();
  state.skills.forEach((skill) => (skill.tags || []).forEach((tag) => counts.set(tag, (counts.get(tag) || 0) + 1)));
  const topTags = [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, 18);
  const all = `<button class="pill ${state.tag === "all" ? "active" : ""}" data-tag="all" type="button">All tags</button>`;
  const pills = topTags
    .map(([tag, count]) => `<button class="pill ${state.tag === tag ? "active" : ""}" data-tag="${escapeHtml(tag)}" type="button">${escapeHtml(tag)} (${count})</button>`)
    .join("");
  els.tagPills.innerHTML = all + pills;
  els.tagPills.querySelectorAll("button[data-tag]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.tag = btn.getAttribute("data-tag");
      render();
    });
  });
}

function renderBulkActions() {
  const allPack = state.packs.find((p) => p.name === "all-skills");
  if (allPack) els.downloadAll.href = allPack.url;
  els.domainPacks.innerHTML = state.packs
    .filter((p) => p.name !== "all-skills")
    .map((p) => `<a class="btn small" href="${escapeHtml(p.url)}" download>${escapeHtml(p.label || p.name)}</a>`)
    .join("");
}

function statusBadge(status) {
  const normalized = String(status || "UNVERIFIED").toUpperCase();
  const cls = normalized === "VERIFIED" ? "verified" : normalized === "DRAFT" ? "draft" : normalized === "MOCK-VERIFIED" ? "mock" : "unverified";
  return `<span class="badge status ${cls}">${escapeHtml(normalized)}</span>`;
}

function renderGrid() {
  const items = filteredSkills();
  els.grid.innerHTML = "";
  if (!items.length) {
    els.emptyState.hidden = false;
    return;
  }
  els.emptyState.hidden = true;

  els.grid.innerHTML = items.map((skill) => {
    const key = skillKey(skill);
    const tags = (skill.tags || []).map((t) => `<span class="tag">${escapeHtml(t)}</span>`).join("");
    const install = `python cli/open_skills_cli.py install ${skill.name}`;
    return `
      <article class="card">
        <div class="card-head">
          <div class="card-name">${escapeHtml(skill.name)}</div>
          <span class="badge domain">${escapeHtml(skill.domain)}</span>
          <span class="badge">v${escapeHtml(skill.version)}</span>
          ${statusBadge(skill.status)}
        </div>
        <div class="card-summary">${escapeHtml(skill.summary)}</div>
        <div class="tags">${tags}</div>
        <div class="card-actions">
          <button class="btn small" type="button" data-action="copy" data-install="${escapeHtml(install)}">Copy CLI Install</button>
          <a class="btn small" href="${escapeHtml(skill.archive_url)}" download>Download .zip</a>
          <button class="btn small" type="button" data-action="inspect" data-key="${escapeHtml(key)}">Inspect</button>
        </div>
      </article>`;
  }).join("");

  els.grid.querySelectorAll("button[data-action='copy']").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const cmd = btn.getAttribute("data-install");
      try {
        await navigator.clipboard.writeText(cmd);
        const original = btn.textContent;
        btn.textContent = "Copied";
        setTimeout(() => { btn.textContent = original; }, 1200);
      } catch (err) {
        btn.textContent = "Copy failed";
      }
    });
  });

  els.grid.querySelectorAll("button[data-action='inspect']").forEach((btn) => {
    btn.addEventListener("click", () => openModal(btn.getAttribute("data-key")));
  });
}

function render() {
  renderCounters();
  renderDomainPills();
  renderTagPills();
  renderBulkActions();
  renderGrid();
}

function closeModal() {
  els.modalBackdrop.classList.remove("open");
  els.modalBackdrop.setAttribute("aria-hidden", "true");
  if (state.lastFocus) state.lastFocus.focus();
  state.modalSkill = null;
  const url = new URL(window.location.href);
  url.searchParams.delete("skill");
  window.history.replaceState({}, "", url);
}

function trapFocus(event) {
  if (!els.modalBackdrop.classList.contains("open")) return;
  if (event.key !== "Tab") return;
  const focusable = els.modal.querySelectorAll("button, a, input, textarea, select, [tabindex]:not([tabindex='-1'])");
  if (!focusable.length) return;
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}

async function openModal(key) {
  const skill = state.skills.find((s) => skillKey(s) === key);
  if (!skill) return;
  state.lastFocus = document.activeElement;
  state.modalSkill = skill;
  els.modalTitle.textContent = skill.name;
  els.modalBody.innerHTML = `
    <div class="detail-grid">
      <div class="detail-item"><label>Domain</label><div>${escapeHtml(skill.domain)}</div></div>
      <div class="detail-item"><label>Version</label><div>${escapeHtml(skill.version)}</div></div>
      <div class="detail-item"><label>Path</label><div>${escapeHtml(skill.path)}</div></div>
      <div class="detail-item"><label>Status</label><div>${escapeHtml(skill.status || "UNVERIFIED")}</div></div>
      <div class="detail-item"><label>Tags</label><div>${escapeHtml((skill.tags || []).join(", "))}</div></div>
      <div class="detail-item"><label>SHA-256</label><div>${escapeHtml(skill.sha256)}</div></div>
    </div>
    <div>
      <label>CLI install</label>
      <div class="preview">${escapeHtml(`python cli/open_skills_cli.py install ${skill.name}`)}</div>
      <button class="btn small" type="button" id="copyInstall">Copy</button>
    </div>
    <div>
      <label>Flat export</label>
      <div class="preview">${escapeHtml(`python adapters/export_flat_md.py --catalog dist/catalog.json --skills ${skill.name} --out dist/flat-skills`)}</div>
    </div>
    <div>
      <label>SKILL.md preview</label>
      <pre class="preview" id="skillPreview">Loading...</pre>
    </div>
  `;

  const url = new URL(window.location.href);
  url.searchParams.set("skill", key);
  window.history.replaceState({}, "", url);

  els.modalBackdrop.classList.add("open");
  els.modalBackdrop.setAttribute("aria-hidden", "false");
  els.modal.focus();

  const copyInstall = document.getElementById("copyInstall");
  if (copyInstall) {
    copyInstall.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(`python cli/open_skills_cli.py install ${skill.name}`);
        copyInstall.textContent = "Copied";
        setTimeout(() => { copyInstall.textContent = "Copy"; }, 1200);
      } catch (err) {
        copyInstall.textContent = "Copy failed";
      }
    });
  }

  const preview = document.getElementById("skillPreview");
  try {
    const response = await fetch(`./${skill.preview_url}`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const text = await response.text();
    preview.textContent = text;
  } catch (err) {
    preview.textContent = `Could not load preview: ${err.message}`;
  }
}

function openFromUrl() {
  const params = new URLSearchParams(window.location.search);
  const key = params.get("skill");
  if (key) openModal(key);
}

els.search.addEventListener("input", (event) => {
  state.query = event.target.value;
  renderGrid();
});

els.sort.addEventListener("change", (event) => {
  state.sort = event.target.value;
  renderGrid();
});

els.resetFilters.addEventListener("click", () => {
  state.query = "";
  state.domain = "all";
  state.tag = "all";
  state.sort = "name";
  els.search.value = "";
  els.sort.value = "name";
  render();
});

els.copyClone.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(els.cloneSnippet.textContent);
    els.copyClone.textContent = "Copied";
    setTimeout(() => { els.copyClone.textContent = "Copy"; }, 1200);
  } catch (err) {
    els.copyClone.textContent = "Copy failed";
  }
});

els.modalClose.addEventListener("click", closeModal);
els.modalBackdrop.addEventListener("click", (event) => {
  if (event.target === els.modalBackdrop) closeModal();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    if (els.modalBackdrop.classList.contains("open")) closeModal();
    else {
      state.query = "";
      els.search.value = "";
      renderGrid();
    }
  }
  if (event.key === "/" && document.activeElement !== els.search) {
    event.preventDefault();
    els.search.focus();
  }
});
document.addEventListener("keydown", trapFocus);

els.themeToggle.addEventListener("click", () => {
  const root = document.documentElement;
  const current = root.getAttribute("data-theme");
  const next = current === "dark" ? "light" : current === "light" ? "dark" : (window.matchMedia("(prefers-color-scheme: dark)").matches ? "light" : "dark");
  root.setAttribute("data-theme", next);
});

async function main() {
  try {
    const response = await fetch(CATALOG_URL, { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const catalog = await response.json();
    state.catalog = catalog;
    state.skills = Array.isArray(catalog) ? catalog : catalog.skills || [];
    state.packs = Array.isArray(catalog) ? [] : catalog.packs || [];
    hideError();
    render();
    openFromUrl();
  } catch (err) {
    showError(`Could not load ./catalog.json. If opened via file://, run: python -m http.server 8000. Error: ${err.message}`);
  }
}

main();