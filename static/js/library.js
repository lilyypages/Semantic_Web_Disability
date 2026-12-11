(async function () {
  const { apiGet, escapeHtml, urgencyBadgeHtml } = window.KindredAPI;

  const searchEl = document.getElementById("libSearch");
  const tabsEl = document.getElementById("catTabs");
  const gridEl = document.getElementById("conditionGrid");
  const countEl = document.getElementById("libCount");
  const onlyWithSignsEl = document.getElementById("onlyWithSigns");

  let allConditions = [];
  let activeCat = "ALL";

  function renderTabs() {
    const cats = Array.from(new Set(allConditions.map((c) => c.category))).sort();
    let html = `<button type="button" class="sign-tab ${activeCat === "ALL" ? "active" : ""}" data-cat="ALL">Semua Kategori</button>`;
    for (const cat of cats) {
      html += `<button type="button" class="sign-tab ${activeCat === cat ? "active" : ""}" data-cat="${escapeHtml(cat)}">${escapeHtml(cat)}</button>`;
    }
    tabsEl.innerHTML = html;
    tabsEl.querySelectorAll(".sign-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeCat = btn.dataset.cat;
        renderTabs();
        renderGrid();
      });
    });
  }

  function renderGrid() {
    const q = searchEl.value.trim().toLowerCase();
    const onlyMapped = onlyWithSignsEl.checked;

    let list = allConditions;
    if (onlyMapped) list = list.filter((c) => (c.sign_count || 0) >= 10);
    if (activeCat !== "ALL") list = list.filter((c) => c.category === activeCat);
    if (q) {
      list = list.filter(
        (c) =>
          c.label.toLowerCase().includes(q) ||
          (c.definition || "").toLowerCase().includes(q) ||
          (c.alt_labels || []).some((a) => a.toLowerCase().includes(q)) ||
          (c.external_codes || []).some((x) => x.toLowerCase().includes(q))
      );
    }

    list = list.slice().sort((a, b) => a.label.localeCompare(b.label, "id"));

    countEl.textContent = `Menampilkan ${list.length} kondisi`;

    if (!list.length) {
      gridEl.innerHTML = `<div class="empty-state" style="grid-column:1/-1">Tidak ada kondisi yang cocok dengan filter saat ini.</div>`;
      return;
    }

    gridEl.innerHTML = list
      .map((c) => {
        const aliasTxt = (c.alt_labels || []).slice(0, 3).join(" · ");
        const extHtml = (c.external_codes || [])
          .slice(0, 2)
          .map((x) => `<span class="mini-tag blue">${escapeHtml(x)}</span>`)
          .join(" ");
        return `
          <article class="condition-card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px">
              <span class="pill">${escapeHtml(c.category)}</span>
              ${c.urgency ? urgencyBadgeHtml(c.urgency) : ""}
            </div>
            <h3><a href="condition.html?id=${encodeURIComponent(c.id)}">${escapeHtml(c.label)}</a></h3>
            ${aliasTxt ? `<div style="font-size:12.5px;color:var(--muted);margin:2px 0 8px">${escapeHtml(aliasTxt)}</div>` : ""}
            <p>${escapeHtml(c.definition || "Klik untuk melihat detail klinis dan panduan dukungan.")}</p>
            <div style="margin:8px 0">${extHtml}</div>
            <a class="text-link" href="condition.html?id=${encodeURIComponent(c.id)}">Buka halaman pengetahuan →</a>
            <div class="card-meta">
              <span>${c.sign_count ? `${c.sign_count} ciri klinis` : "Kategori induk"}</span>
              <span>Detail ↗</span>
            </div>
          </article>
        `;
      })
      .join("");
  }

  searchEl.addEventListener("input", renderGrid);
  onlyWithSignsEl.addEventListener("change", renderGrid);

  try {
    const data = await apiGet("/api/conditions");
    allConditions = data.conditions || [];
    renderTabs();
    renderGrid();
  } catch (err) {
    gridEl.innerHTML = `<div class="empty-state" style="grid-column:1/-1;color:#b42318">Gagal memuat pustaka dari server (${escapeHtml(err.message)}).</div>`;
  }
})();
