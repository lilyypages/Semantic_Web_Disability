(async function () {
  const { apiGet, apiPost, apiUrl, escapeHtml, urgencyBadgeHtml, formatAgeMonths } = window.KindredAPI;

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
          const detailBtn = `<button type="button" class="btn sm outline" data-detail="${escapeHtml(c.case_id)}">Detail Hasil →</button>`;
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
                <div>${detailBtn}</div>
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

      const caseMap = new Map(cases.map((c) => [c.case_id, c]));
      listEl.querySelectorAll("[data-detail]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const c = caseMap.get(btn.dataset.detail);
          if (!c) return;
          const origText = btn.textContent;
          btn.disabled = true;
          btn.textContent = "Memuat...";
          try {
            const sexNorm = String(c.sex || "").toLowerCase().includes("female") || String(c.sex || "").toLowerCase().includes("perempuan")
              ? "Female"
              : String(c.sex || "").toLowerCase().includes("male") || String(c.sex || "").toLowerCase().includes("laki")
              ? "Male"
              : null;
            const payload = {
              child_name: c.child_name || c.case_id,
              sex: sexNorm,
              age_months: c.age_months ?? 36,
              onset_age_months: c.onset_age_months ?? null,
              duration_months: c.duration_months ?? null,
              gestational_age_weeks: c.gestational_age_weeks ?? null,
              settings_count: c.settings_count ?? 1,
              observed_signs: c.observed_signs || [],
              possible_signs: [],
              risk_factors: [],
              save_to_ontology: false,
            };
            const res = await apiPost("/api/analyze", payload);
            sessionStorage.setItem("kindred_last_result", JSON.stringify(res));
            window.location.href = "results.html";
          } catch (err) {
            alert("Gagal memuat detail hasil: " + err.message);
            btn.disabled = false;
            btn.textContent = origText;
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
