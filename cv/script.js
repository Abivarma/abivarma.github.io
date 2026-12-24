(() => {
  "use strict";

  const root = document.documentElement;
  const themeBtn = document.getElementById("theme-toggle");
  const themeLabel = themeBtn ? themeBtn.querySelector(".theme-label") : null;
  const storageKey = "abivarma-theme";

  const getPreferredTheme = () => {
    try {
      const saved = localStorage.getItem(storageKey);
      if (saved === "light" || saved === "dark") return saved;
    } catch {
      // Ignore storage access errors
    }
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  };

  const applyTheme = (theme) => {
    root.setAttribute("data-theme", theme);
    if (themeLabel) {
      themeLabel.textContent = theme === "dark" ? "Light" : "Dark";
    }
    if (themeBtn) {
      themeBtn.setAttribute(
        "aria-label",
        theme === "dark" ? "Switch to light mode" : "Switch to dark mode"
      );
    }
  };

  applyTheme(getPreferredTheme());

  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
      try {
        localStorage.setItem(storageKey, next);
      } catch {
        // Ignore storage access errors
      }
    });
  }

  // Card filtering (works for both homepage #project-grid and /blog/ #blog-grid)
  const filterButtons = Array.from(document.querySelectorAll(".filter-btn"));

  filterButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const filter = btn.getAttribute("data-filter") || "all";
      const targetSel = btn.getAttribute("data-filter-target") || "#project-grid .card";
      const group = btn.closest(".filter-group") || document;
      group.querySelectorAll(".filter-btn").forEach((other) => {
        const active = other === btn;
        other.classList.toggle("is-active", active);
        other.setAttribute("aria-pressed", String(active));
      });
      document.querySelectorAll(targetSel).forEach((card) => {
        const tags = (card.getAttribute("data-tags") || "").split(/\s+/);
        const match = filter === "all" || tags.includes(filter);
        card.classList.toggle("is-hidden", !match);
      });
    });
  });

  // Copy email button
  const copyBtn = document.getElementById("copy-email");
  const copyStatus = document.getElementById("copy-status");
  if (copyBtn && copyStatus) {
    copyBtn.addEventListener("click", async () => {
      const email = copyBtn.getAttribute("data-email") || "";
      try {
        await navigator.clipboard.writeText(email);
        copyStatus.textContent = "Email address copied to clipboard.";
      } catch {
        copyStatus.textContent = `Copy manually: ${email}`;
      }
      window.setTimeout(() => {
        copyStatus.textContent = "";
      }, 3500);
    });
  }

  // Print / Save PDF
  const printBtn = document.getElementById("print-resume");
  if (printBtn) {
    printBtn.addEventListener("click", () => {
      window.print();
    });
  }

  // Keep copyright year current
  const yearEl = document.getElementById("year");
  if (yearEl) {
    yearEl.textContent = String(new Date().getFullYear());
  }

  // a step in the text lights up its box in the picture
  document.querySelectorAll(".how li").forEach((li) => {
    const root = li.closest(".case");
    const set = (on) => root && root.querySelectorAll('.case-board g[data-n="' + li.dataset.n + '"]').forEach((g) => g.classList.toggle("on", on));
    li.addEventListener("mouseenter", () => set(true));
    li.addEventListener("mouseleave", () => set(false));
  });
})();
