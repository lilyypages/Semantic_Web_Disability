(async function () {
  const { apiGet, apiDelete, apiUrl, escapeHtml, urgencyBadgeHtml, formatAgeMonths } = window.KindredAPI;

  const listEl = document.getElementById("historyList");
  const sourceEl = document.getElementById("historySource");
  const tabAll = document.getElementById("tabAll");
  const tabUser = document.getElementById("tabUser");
  document.getElementById("exportTtlTop").href = apiUrl("/api/export/ttl");

  let onlyUser = false;

  async function loadHistory() {
    listEl.innerHTML = `<div class="empty-state">Memuat riwayat dari Fuseki...</div>`;
    try {
      const res = await apiGet(`/api/history?only_user_cases=${onlyUser}`);
      sourceEl.textContent = `${res.total} kasus · Sumber: ${res.source === "fuseki" ? "Apache Jena Fuseki" : "Lokal"}`;

      const cases = res.cases || [];
      if (!cases.length) {
        listEl.innerHTML = `
          <div class="empty-state">
            <h3>Belum ada riwayat input web</h3>
            <p>Coba jalankan 1 skrining di halaman <b>Mulai Skrining</b> — nama anak &amp; hasilnya akan langsung muncul di sini dan masuk ke ontologi!</p>
            <a class="btn" href="profile.html">Mulai Skrining Pertama →</a>
          </div>
        `;
        return;
      }

      listEl.innerHTML = cases
        .map((c) => {
          const urgHtml = (c.urgencies || []).map((u) => urgencyBadgeHtml(u)).join(" ");
          const typeBadge = c.is_user_case
            ? `<span class="chip green">Input Web Baru</span>`
            : `<span class="chip">Kasus Uji Bawaan</span>`;
          const delBtn = c.is_user_case
            ? `<button type="button" class="btn sm outline" data-del="${escapeHtml(c.case_id)}" style="color:#b42318;border-color:#fecdca">Hapus</button>`
            : "";
          const metaParts = [
            `ID: <code>:${escapeHtml(c.case_id)}</code>`,
            c.sex ? `Sex: <b>${escapeHtml(c.sex)}</b>` : null,
            c.age_months !== null ? `Usia: <b>${formatAgeMonths(c.age_months)}</b>` : null,
            c.onset_age_months !== null ? `Onset: <b>${c.onset_age_months} bln</b>` : null,
            c.duration_months !== null ? `Durasi: <b>${c.duration_months} bln</b>` : null,
            c.gestational_age_weeks !== null ? `Gestasi: <b>${c.gestational_age_weeks} mgg</b>` : null,
            c.recorded_at ? `Dicatat: <b>${escapeHtml(c.recorded_at)}</b>` : null,
          ].filter(Boolean);

          return `
            <article class="history-card">
              <div class="history-head">
                <div>
                  <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:4px">
                    ${typeBadge} ${urgHtml}
                    ${c.needs_multidisciplinary ? `<span class="chip accent">Multidisiplin</span>` : ""}
                  </div>
                  <h3 style="font-size:20px">${escapeHtml(c.child_name)}</h3>
                </div>
                <div>${delBtn}</div>
              </div>

              <div class="history-meta">${metaParts.map((m) => `<span>${m}</span>`).join("")}</div>

              ${c.summary_note ? `<p style="font-size:14px;color:var(--ink-soft);margin:0 0 10px">${escapeHtml(c.summary_note)}</p>` : ""}

              <div class="chip-list">
                ${(c.observed_signs || []).map((s) => `<span class="chip">Sign: ${escapeHtml(s)}</span>`).join("")}
                ${(c.risk_factors || []).map((r) => `<span class="chip accent">RF: ${escapeHtml(r)}</span>`).join("")}
                ${(c.inferred_classes || []).map((ic) => `<span class="chip blue">${escapeHtml(ic)}</span>`).join("")}
              </div>
            </article>
          `;
        })
        .join("");

      listEl.querySelectorAll("[data-del]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const cid = btn.dataset.del;
          if (!confirm(`Hapus kasus riwayat ${cid} dari Fuseki?`)) return;
          try {
            await apiDelete(`/api/history/${encodeURIComponent(cid)}`);
            loadHistory();
          } catch (err) {
            alert("Gagal menghapus: " + err.message);
          }
        });
      });
    } catch (err) {
      listEl.innerHTML = `<div class="empty-state" style="color:#b42318">Gagal memuat riwayat (${escapeHtml(err.message)}).</div>`;
    }
  }

  tabAll.addEventListener("click", () => {
    onlyUser = false;
    tabAll.classList.add("active");
    tabUser.classList.remove("active");
    loadHistory();
  });
  tabUser.addEventListener("click", () => {
    onlyUser = true;
    tabUser.classList.add("active");
    tabAll.classList.remove("active");
    loadHistory();
  });

  loadHistory();
})();
