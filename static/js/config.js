/**
 * Konfigurasi API & helper bersama untuk LangkahDini (FastAPI + Fuseki).
 * Otomatis memakai origin saat ini jika dijalankan lewat FastAPI,
 * atau URL backend kustom (localStorage 'kindred_api_url') jika di-host di GitHub Pages.
 */
(function () {
  // === GANTI URL INI setelah Hugging Face Space kamu live ===
  // Contoh: "https://username-langkahdini-abk-api.hf.space"
  const DEFAULT_REMOTE_API_URL = "http://localhost:8000";

  const savedUrl = (localStorage.getItem("kindred_api_url") || "").replace(/\/+$/, "");
  const host = window.location.hostname;
  const isStaticHost =
    window.location.protocol === "file:" ||
    host.endsWith("pages.dev") ||
    host.endsWith("github.io") ||
    window.location.port === "5500" ||
    window.location.port === "5501" ||
    window.location.pathname.includes("/frontend/");

  const API_BASE = savedUrl || (isStaticHost ? DEFAULT_REMOTE_API_URL.replace(/\/+$/, "") : "");

  function apiUrl(path) {
    return `${API_BASE}${path}`;
  }

  async function apiGet(path, retries = 2) {
    let lastErr;
    for (let attempt = 0; attempt <= retries; attempt++) {
      try {
        const res = await fetch(apiUrl(path), { headers: { Accept: "application/json" } });
        if (res.ok) {
          return await res.json();
        }
        const errText = await res.text();
        const isTransient = res.status === 502 || res.status === 503 || res.status === 504 || res.status === 429;
        lastErr = new Error(`HTTP ${res.status}: ${errText}`);
        if (!isTransient || attempt === retries) {
          throw lastErr;
        }
      } catch (err) {
        lastErr = err;
        const isHttpError = err && typeof err.message === "string" && err.message.startsWith("HTTP ");
        if (isHttpError && !/^HTTP (502|503|504|429):/.test(err.message)) {
          throw err;
        }
        if (attempt === retries) {
          throw lastErr;
        }
      }
      await new Promise((resolve) => setTimeout(resolve, 600 * (attempt + 1)));
    }
    throw lastErr;
  }

  async function apiPost(path, body) {
    const res = await fetch(apiUrl(path), {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) {
      const errText = await res.text();
      throw new Error(`HTTP ${res.status}: ${errText}`);
    }
    return res.json();
  }

  async function apiDelete(path) {
    const res = await fetch(apiUrl(path), { method: "DELETE", headers: { Accept: "application/json" } });
    if (!res.ok) {
      const errText = await res.text();
      throw new Error(`HTTP ${res.status}: ${errText}`);
    }
    return res.json();
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function urgencyClass(code) {
    const c = String(code || "Routine").toLowerCase();
    if (c.includes("emergency")) return "urg-emergency";
    if (c.includes("urgent")) return "urg-urgent";
    if (c.includes("monitor")) return "urg-monitor";
    return "urg-routine";
  }

  function urgencyBadgeHtml(code, customLabel) {
    const cls = urgencyClass(code);
    const label = customLabel || code || "Routine";
    return `<span class="urg-badge ${cls}">${escapeHtml(label)}</span>`;
  }

  function formatAgeMonths(months) {
    if (months === null || months === undefined || Number.isNaN(Number(months))) return "—";
    const m = Number(months);
    if (m < 24) return `${m} bulan`;
    const yrs = Math.floor(m / 12);
    const rem = m % 12;
    return rem ? `${yrs} th ${rem} bln (${m} bln)` : `${yrs} tahun (${m} bln)`;
  }

  function iconHtml(name, extraStyle) {
    const st = extraStyle ? ` style="${extraStyle}"` : "";
    return `<i data-lucide="${escapeHtml(name)}"${st}></i>`;
  }

  function refreshIcons() {
    if (window.lucide && typeof window.lucide.createIcons === "function") {
      window.lucide.createIcons();
    }
  }

  // Sinkronisasi garis bawah aktif & ikon bottom-nav HP di semua halaman
  function syncActiveNavbar() {
    const rawPage = window.location.pathname.split("/").pop() || "index.html";
    const page = rawPage.endsWith(".html") ? rawPage : `${rawPage}.html`;

    const navMap = {
      "index.html": "index.html",
      "profile.html": "profile.html",
      "basics.html": "profile.html",
      "questions.html": "profile.html",
      "results.html": "profile.html",
      "library.html": "library.html",
      "condition.html": "library.html",
      "history.html": "history.html",
    };

    const navIcons = {
      "index.html": "home",
      "profile.html": "clipboard-check",
      "library.html": "book-open",
      "history.html": "history",
    };

    const targetHref = navMap[page] || page;

    document.querySelectorAll(".topbar .navlinks a").forEach((link) => {
      const href = (link.getAttribute("href") || "").split("/").pop();
      const normalizedHref = href.endsWith(".html") ? href : `${href}.html`;

      link.classList.toggle("active", normalizedHref === targetHref);

      // Pastikan tiap menu punya ikon untuk tampilan bottom-bar di HP
      if (!link.querySelector("svg, i") && navIcons[normalizedHref]) {
        const labelText = link.textContent.trim();
        link.innerHTML = `<i data-lucide="${navIcons[normalizedHref]}"></i><span>${escapeHtml(labelText)}</span>`;
      }
    });
  }

  function initVercelAnalytics() {
    if (
      window.location.protocol !== "file:" &&
      host !== "localhost" &&
      host !== "127.0.0.1" &&
      !document.querySelector('script[src="/_vercel/insights/script.js"]')
    ) {
      const s = document.createElement("script");
      s.defer = true;
      s.src = "/_vercel/insights/script.js";
      document.head.appendChild(s);
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    syncActiveNavbar();
    refreshIcons();
    initVercelAnalytics();
  });

  window.KindredAPI = {
    API_BASE,
    apiUrl,
    apiGet,
    apiPost,
    apiDelete,
    escapeHtml,
    urgencyClass,
    urgencyBadgeHtml,
    formatAgeMonths,
    iconHtml,
    refreshIcons,
  };
})();