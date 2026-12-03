(async function () {
  const { apiGet, escapeHtml, urgencyBadgeHtml, iconHtml, refreshIcons } = window.KindredAPI;

  const params = new URLSearchParams(window.location.search);
  const condId = params.get("id") || "TouretteSyndrome";
  const bodyEl = document.getElementById("conditionBody");

  function renderListCard(title, eyebrow, items) {
    if (!items || !items.length) return "";
    return `
      <article class="detail-box">
        <div class="eyebrow">${escapeHtml(eyebrow)}</div>
        <h3>${escapeHtml(title)}</h3>
        <ul>${items.map((i) => `<li>${escapeHtml(i)}</li>`).join("")}</ul>
      </article>
    `;
  }

  try {
    const res = await apiGet(`/api/conditions/${encodeURIComponent(condId)}`);
    const c = res.condition;

    document.title = `${c.label} — Kindred Care`;
    document.getElementById("bcName").textContent = c.label;
    document.getElementById("condTitle").textContent = c.label;
    document.getElementById("condAlias").textContent = (c.alt_labels || []).length
      ? `Nama lain / istilah Indonesia: ${c.alt_labels.join(" · ")}`
      : "";
    document.getElementById("condDefinition").textContent = c.definition || "Definisi belum tersedia.";

    // Badges
    const badges = [];
    if (c.urgency) badges.push(urgencyBadgeHtml(c.urgency, `Urgensi Bawaan: ${c.urgency}`));
    (c.legal_categories || []).forEach((lg) => badges.push(`<span class="chip blue">UU 8/2016: ${escapeHtml(lg)}</span>`));
    if (c.evidence_level) badges.push(`<span class="chip green">Evidence: ${escapeHtml(c.evidence_level)}</span>`);
    (c.external_codes || []).forEach((x) => badges.push(`<span class="chip accent">${escapeHtml(x)}</span>`));
    document.getElementById("heroBadges").innerHTML = badges.join("");

    if (c.golden_period_note) {
      document.getElementById("goldenWrap").innerHTML =
        `<div class="golden-box"><span class="inline-icon-text">${iconHtml("clock")} <strong>Periode Emas Intervensi:</strong></span> ${escapeHtml(c.golden_period_note)}</div>`;
    }

    const cp = c.care_pathway || {};

    // External links (EBI OLS4 DOID/HPO)
    const linksHtml = (c.external_links || []).length
      ? `
        <article class="detail-box" style="margin-bottom:20px">
          <div class="eyebrow">Alignment Knowledge Base Eksternal (Linked Data)</div>
          <h3>Tautan Standar Internasional (EBI OLS4 &amp; WHO ICF)</h3>
          <div class="chip-list">
            ${(c.external_codes || []).map((x) => `<span class="chip accent">${escapeHtml(x)}</span>`).join("")}
          </div>
          <ul style="margin-top:10px">
            ${(c.external_links || []).map((u) => `<li><a href="${escapeHtml(u)}" target="_blank" rel="noopener" style="color:var(--blue-800);text-decoration:underline">${escapeHtml(u)} ↗</a></li>`).join("")}
          </ul>
        </article>`
      : "";

    // Signs section
    const coreHtml = (c.core_signs || []).length
      ? c.core_signs.map((s) => `<li><b>${escapeHtml(s.code)}</b>${s.is_red_flag ? ' <span class="mini-tag red">Red Flag</span>' : ""}: ${escapeHtml(s.definition)}</li>`).join("")
      : `<li>Tidak ada ciri inti langsung (lihat subkelas spesifiknya).</li>`;
    const suppHtml = (c.supporting_signs || []).length
      ? c.supporting_signs.map((s) => `<li><b>${escapeHtml(s.code)}</b>${s.is_red_flag ? ' <span class="mini-tag red">Red Flag</span>' : ""}: ${escapeHtml(s.definition)}</li>`).join("")
      : `<li>Tidak ada ciri pendukung langsung.</li>`;

    // DDx & Comorbidities
    const ddxHtml = (c.differential_diagnoses || []).length
      ? c.differential_diagnoses
          .map((d) => `<li><a href="condition.html?id=${encodeURIComponent(d.id)}" style="font-weight:700;color:var(--blue-900);text-decoration:underline">${escapeHtml(d.label)}</a> — ${escapeHtml(d.definition || "")}</li>`)
          .join("")
      : `<li>Belum ada catatan diagnosis banding khusus.</li>`;
    const comorbHtml = (c.comorbidities || []).length
      ? c.comorbidities
          .map((d) => `<li><a href="condition.html?id=${encodeURIComponent(d.id)}" style="font-weight:700;color:var(--blue-900);text-decoration:underline">${escapeHtml(d.label)}</a> — ${escapeHtml(d.definition || "")}</li>`)
          .join("")
      : `<li>Belum ada catatan komorbiditas khusus.</li>`;

    bodyEl.innerHTML = `
      ${linksHtml}

      <div class="section-head" style="margin-bottom:14px">
        <div class="eyebrow">Karakteristik Klinis (${c.total_signs} Ciri Terpetakan)</div>
        <h2 style="font-size:26px">Ciri Inti &amp; Ciri Pendukung</h2>
      </div>
      <div class="detail-grid" style="margin-bottom:28px">
        <article class="detail-box">
          <span class="chip green">Ciri Inti (hasCoreSign · ${c.core_signs.length})</span>
          <h3 style="margin-top:8px">Gejala Utama</h3>
          <ul>${coreHtml}</ul>
        </article>
        <article class="detail-box">
          <span class="chip">Ciri Pendukung (hasSupportingSign · ${c.supporting_signs.length})</span>
          <h3 style="margin-top:8px">Gejala Penyerta</h3>
          <ul>${suppHtml}</ul>
        </article>
      </div>

      <div class="section-head" style="margin-bottom:14px">
        <div class="eyebrow">Alur Penanganan (Pewarisan Ontologi rdfs:subClassOf*)</div>
        <h2 style="font-size:26px">Pemeriksaan, Profesional, Terapi &amp; Dukungan</h2>
      </div>
      <div class="detail-grid" style="margin-bottom:28px">
        ${renderListCard("Instrumen Skrining Awal", "screenedBy", cp.screening_instruments)}
        ${renderListCard("Instrumen Diagnosis Klinis", "diagnosedBy", cp.diagnostic_instruments)}
        ${renderListCard("Dokter & Profesional Terkait", "handledBy", cp.professionals)}
        ${renderListCard("Manajemen & Penanganan Medis", "managedBy", cp.management_approaches)}
        ${renderListCard("Terapi & Intervensi", "treatedBy", cp.therapies)}
        ${renderListCard("Dukungan Pendidikan & Sekolah", "hasEducationSupport", cp.education_supports)}
        ${renderListCard("Alat Bantu (Assistive Tech)", "usesAssistiveTech", cp.assistive_technologies)}
        ${renderListCard("Faktor Risiko Terkait", "hasRiskFactor", cp.risk_factors)}
        ${renderListCard("Domain Perkembangan Terdampak", "affectsDomain", cp.affected_domains)}
        ${renderListCard("Tantangan Umum", "facesChallenge", cp.challenges)}
      </div>

      <div class="section-head" style="margin-bottom:14px">
        <div class="eyebrow">Penalaran Klinis Lanjutan</div>
        <h2 style="font-size:26px">Diagnosis Banding &amp; Komorbiditas</h2>
      </div>
      <div class="detail-grid">
        <article class="detail-box">
          <div class="eyebrow">hasDifferentialDiagnosis</div>
          <h3>Diagnosis Banding (Perlu Disingkirkan)</h3>
          <ul>${ddxHtml}</ul>
        </article>
        <article class="detail-box">
          <div class="eyebrow">hasComorbidity &amp; Role Chain</div>
          <h3>Komorbiditas (Sering Menyertai)</h3>
          <ul>${comorbHtml}</ul>
        </article>
      </div>

      <div class="form-actions" style="margin-top:28px">
        <a class="btn outline" href="library.html">← Kembali ke Pustaka Kondisi</a>
        <a class="btn" href="profile.html">Lakukan Skrining untuk Anak Anda →</a>
      </div>
    `;
    refreshIcons();
  } catch (err) {
    bodyEl.innerHTML = `
      <div class="empty-state" style="color:#b42318">
        <h3>Kondisi "${escapeHtml(condId)}" tidak dapat dimuat</h3>
        <p>${escapeHtml(err.message)}</p>
        <a class="btn outline" href="library.html">← Kembali ke Pustaka</a>
      </div>
    `;
  }
})();
