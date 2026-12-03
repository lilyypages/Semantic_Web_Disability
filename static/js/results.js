(function () {
  const { apiUrl, escapeHtml, urgencyClass, urgencyBadgeHtml, formatAgeMonths, iconHtml, refreshIcons } = window.KindredAPI;

  const raw = sessionStorage.getItem("kindred_last_result");
  const root = document.getElementById("resultsRoot");

  if (!raw) {
    root.innerHTML = `
      <div class="empty-state">
        <h3>Belum ada hasil skrining</h3>
        <p>Silakan lengkapi profil anak dan pilih ciri yang teramati terlebih dahulu.</p>
        <a class="btn" href="profile.html">Mulai Skrining Sekarang →</a>
      </div>
    `;
    return;
  }

  const data = JSON.parse(raw);
  const p = data.patient_input || {};
  const triage = data.triage || {};
  const reasoning = data.reasoning || {};
  const primUrg = triage.primary_urgency || { code: "Routine", label_id: "Evaluasi Terjadwal" };

  // Header context
  const sexId = p.sex === "Male" ? "Laki-laki" : p.sex === "Female" ? "Perempuan" : "—";
  document.getElementById("resultTitle").textContent = `Ringkasan Skrining untuk ${p.child_name || "Anak"}`;
  const possibleTxt = (p.possible_signs || []).length
    ? ` · ${p.possible_signs.length} ciri kadang/ragu`
    : "";
  document.getElementById("resultSub").textContent =
    `Usia ${formatAgeMonths(p.age_months)} · ${sexId} · ${(p.observed_signs || []).length} ciri jelas${possibleTxt} · Sumber data: ${data.source === "fuseki" ? "Apache Jena Fuseki" : "Mode Lokal"}`;

  // Banner tersimpan ke ontologi
  const savedBanner = document.getElementById("savedBanner");
  if (data.saved_to_ontology && data.saved_to_ontology.case_id) {
    savedBanner.style.display = "flex";
    document.getElementById("savedCaseId").textContent = ":" + data.saved_to_ontology.case_id;
    document.getElementById("savedMode").textContent =
      data.saved_to_ontology.storage_mode === "fuseki" ? "Fuseki SPARQL INSERT DATA" : "Arsip Lokal Turtle";
    document.getElementById("savedTriples").textContent = data.saved_to_ontology.triples_inserted;
    document.getElementById("downloadTtlBtn").href = apiUrl("/api/export/ttl");
  } else {
    savedBanner.style.display = "none";
  }

  // Banner Triase 4 Level
  const banner = document.getElementById("triageBanner");
  banner.className = `triage-banner ${urgencyClass(primUrg.code)}`;
  document.getElementById("triageBadge").innerHTML = urgencyBadgeHtml(primUrg.code, `Tingkat Urgensi: ${primUrg.code}`);
  document.getElementById("triageTitle").textContent = primUrg.label_id;
  const rfText = (p.effective_risk_factors || []).length
    ? `Faktor risiko aktif: ${p.effective_risk_factors.join(", ")}. `
    : "";
  const onsetText = p.onset_age_months !== null && p.onset_age_months !== undefined
    ? `Onset usia ${p.onset_age_months} bln. ` : "";
  document.getElementById("triageMeta").textContent =
    `${rfText}${onsetText}Gejala teramati di ${p.settings_count || 1} lingkungan (${(p.observed_signs || []).join(", ")}).`;

  if (triage.needs_multidisciplinary_review) {
    document.getElementById("multidisciplinaryNote").style.display = "block";
  }

  // Safety Alerts
  const alerts = triage.safety_alerts || [];
  if (alerts.length) {
    document.getElementById("safetyAlertsWrap").style.display = "block";
    document.getElementById("safetyAlerts").innerHTML = alerts
      .map(
        (a) => `
        <div class="safety-card sev-${escapeHtml(a.severity || "info")}">
          <h4>${escapeHtml(a.title)} <span class="mini-tag blue" style="margin-left:6px">${escapeHtml(a.rule || "")}</span></h4>
          <p>${escapeHtml(a.message)}</p>
        </div>`
      )
      .join("");
  }

  // Inferred Classes & Triggered SWRL Rules
  const infEl = document.getElementById("inferredClasses");
  const infClasses = reasoning.inferred_classes || [];
  infEl.innerHTML = infClasses.length
    ? infClasses.map((c) => `<span class="chip blue">${escapeHtml(c)}</span>`).join("")
    : `<span style="color:var(--muted);font-size:13.5px">Tidak ada kelas aturan khusus yang terpicu; lihat skor kecocokan gejala di bawah.</span>`;

  const rules = reasoning.triggered_rules || [];
  if (rules.length) {
    document.getElementById("triggeredRulesWrap").style.display = "block";
    document.getElementById("triggeredRules").innerHTML = rules
      .map((r) => `<span class="chip accent">${escapeHtml(r)}</span>`)
      .join("");
  }

  // Recommendations (Indonesian Labels)
  const profs = reasoning.recommended_professionals_detail || [];
  document.getElementById("recProfessionals").innerHTML = profs.length
    ? profs.map((x) => `<li>${escapeHtml(x.label)}</li>`).join("")
    : `<li>Dokter Spesialis Anak (Sp.A) untuk evaluasi awal tumbuh kembang</li>`;

  const assess = reasoning.recommended_assessments_detail || [];
  document.getElementById("recAssessments").innerHTML = assess.length
    ? assess.map((x) => `<li>${escapeHtml(x.label)}</li>`).join("")
    : `<li>Kuesioner Pra Skrining Perkembangan (KPSP / SDIDTK) sesuai usia</li>`;

  // Matched Conditions (>=10 Ciri)
  const conds = data.matched_conditions || [];
  const condContainer = document.getElementById("matchedConditions");
  if (!conds.length) {
    condContainer.innerHTML = `<div class="empty-state">Tidak ditemukan kecocokan kondisi untuk kombinasi gejala ini.</div>`;
  } else {
    condContainer.innerHTML = conds
      .map((c, idx) => {
        const barCls = c.match_percent >= 55 ? "high" : c.match_percent >= 30 ? "med" : "low";
        const rfBoostHtml = c.matched_risk_factors && c.matched_risk_factors.length
          ? `<span class="chip accent">Risk Boost +${c.risk_factor_boost}: ${escapeHtml(c.matched_risk_factors.join(", "))}</span>`
          : "";
        const gpHtml = c.golden_period_note
          ? `<div class="golden-box"><span class="inline-icon-text">${iconHtml("clock")} <b>Periode Emas:</b></span> ${escapeHtml(c.golden_period_note)}</div>`
          : "";
        return `
          <article class="detail-box" style="margin-bottom:14px">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-start;gap:10px">
              <div>
                <span class="mini-tag blue">#${idx + 1} · ${escapeHtml(c.likelihood)}</span>
                <h3 style="margin-top:6px;font-size:21px">
                  <a href="condition.html?id=${encodeURIComponent(c.condition_id)}" style="text-decoration:underline">${escapeHtml(c.label)}</a>
                </h3>
              </div>
              ${urgencyBadgeHtml(c.default_urgency)}
            </div>

            <div class="score-row">
              <div class="score-bar-track"><div class="score-bar-fill ${barCls}" style="width:${Math.min(100, c.match_percent)}%"></div></div>
              <strong style="font-size:14px;white-space:nowrap">${c.total_matched} / ${c.total_signs} ciri (${c.match_percent}%)</strong>
            </div>

            <p style="font-size:14.5px;color:var(--ink-soft);margin:8px 0">${escapeHtml(c.definition || "Lihat halaman detail untuk penjelasan lengkap.")}</p>

            <div class="chip-list">
              <span class="chip green">Ciri Inti (Ya): ${c.matched_core}</span>
              <span class="chip">Ciri Pendukung (Ya): ${c.matched_supporting}</span>
              ${c.matched_possible ? `<span class="chip accent">Kadang / Ragu: ${c.matched_possible} (bobot 0.5×)</span>` : ""}
              <span class="chip blue">Skor berbobot: ${c.weighted_score}</span>
              <span class="chip">Bukti Ya: ${escapeHtml((c.matched_codes || []).join(", ") || "—")}</span>
              ${(c.matched_possible_codes && c.matched_possible_codes.length) ? `<span class="chip accent">Bukti Kadang: ${escapeHtml(c.matched_possible_codes.join(", "))}</span>` : ""}
              ${rfBoostHtml}
            </div>
            ${gpHtml}
            <div style="margin-top:12px">
              <a class="text-link" href="condition.html?id=${encodeURIComponent(c.condition_id)}">Pelajari detail, terapi, alat bantu &amp; rujukan →</a>
            </div>
          </article>
        `;
      })
      .join("");
  }

  // Diagnosis Banding untuk Top Condition
  const ddxList = (data.top_condition_detail && data.top_condition_detail.differential_diagnoses) || [];
  const ddxEl = document.getElementById("ddxList");
  if (!ddxList.length) {
    ddxEl.innerHTML = `<p style="font-size:13.5px;color:var(--muted)">Tidak ada catatan diagnosis banding spesifik pada kondisi teratas.</p>`;
  } else {
    ddxEl.innerHTML = ddxList
      .map(
        (d) => `
        <div style="padding:10px 0;border-bottom:1px solid var(--line-soft)">
          <a href="condition.html?id=${encodeURIComponent(d.id)}" style="font-weight:700;color:var(--blue-900);text-decoration:underline">${escapeHtml(d.label)}</a>
          <p style="margin:4px 0 0;font-size:13px;color:var(--ink-soft)">${escapeHtml(d.definition || "")}</p>
        </div>`
      )
      .join("");
  }

  // Follow-up Questions (FILTER NOT EXISTS)
  const fu = data.followup_questions_unobserved_signs || [];
  const fuEl = document.getElementById("followupList");
  if (!fu.length) {
    fuEl.innerHTML = `<li>Semua ciri utama kondisi teratas sudah Anda laporkan.</li>`;
  } else {
    fuEl.innerHTML = fu
      .map(
        (f) => `<li><b>${escapeHtml(f.code)}</b> (${f.role === "core" ? "Ciri Inti" : "Pendukung"}): ${escapeHtml(f.definition)}</li>`
      )
      .join("");
  }

  if (data.disclaimer) {
    document.getElementById("disclaimerBox").innerHTML = `<strong>Disclaimer Medis:</strong> ${escapeHtml(data.disclaimer)}`;
  }

  // Tombol Cetak / Simpan PDF untuk dibawa ke dokter
  ["printPdfBtn", "printPdfBtnAlt"].forEach((id) => {
    const btn = document.getElementById(id);
    if (btn) btn.addEventListener("click", () => window.print());
  });

  // Tombol Mulai Skrining Anak Lain: bersihkan seluruh sessionStorage anak sebelumnya
  const newChildBtn = document.getElementById("newChildBtn");
  if (newChildBtn) {
    newChildBtn.addEventListener("click", () => {
      sessionStorage.removeItem("kindred_profile");
      sessionStorage.removeItem("kindred_quiz_answers");
      sessionStorage.removeItem("kindred_selected_signs");
      sessionStorage.removeItem("kindred_last_result");
      window.location.href = "profile.html";
    });
  }

  refreshIcons();
})();
