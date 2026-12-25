"use strict";

(function () {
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

      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const willOpen = btn.getAttribute("aria-expanded") !== "true";
        closeAll(root);
        const navMore = document.getElementById("navMore");
        if (willOpen && navMore && navMore.open) navMore.open = false;
        btn.setAttribute("aria-expanded", String(willOpen));
        panel.hidden = !willOpen;
        if (willOpen) positionPanel(btn, panel);
      });

      panel.addEventListener("click", (ev) => {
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
