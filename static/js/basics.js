(async function () {
  const { apiGet, apiPost, escapeHtml, formatAgeMonths, iconHtml, refreshIcons } = window.KindredAPI;

  const PAGE_SIZE = 8;
  // 6 tanda penting keamanan klinis selalu ditampilkan ringkas di Halaman 1
  const PRIORITY_SAFETY_CODES = ["F4", "K6", "F8", "F15", "F38", "P38"];

  const AREA_META = {
    CommunicationSign: {
      icon: "message-circle",
      title: "Bicara, Bahasa & Suara",
      desc: "Terlambat bicara, ucapan kurang jelas, gagap, sulit paham instruksi, ekolalia, atau suara tic.",
    },
    SensoryPerceptionSign: {
      icon: "ear",
      title: "Pendengaran, Penglihatan & Sensori",
      desc: "Tidak menoleh saat dipanggil, mata juling/menabrak, atau sangat sensitif terhadap suara & tekstur.",
    },
    MotorPhysicalSign: {
      icon: "activity",
      title: "Gerak, Motorik & Bentuk Fisik",
      desc: "Belum berjalan sesuai usia, jalan jinjit, otot kaku/lemas, kejang, gerakan tic, atau bentuk kaki/kepala.",
    },
    CognitiveLearningSign: {
      icon: "book-open",
      title: "Belajar, Fokus & Daya Pikir",
      desc: "Sulit membaca/menulis/berhitung, mudah teralih, tugas sekolah tidak selesai, atau lambat memahami.",
    },
    BehavioralSocioEmotionalSign: {
      icon: "heart",
      title: "Perilaku, Emosi, Sosial & Pola Makan",
      desc: "Hiperaktif, sangat kaku rutinitas, sulit berteman, cemas, agresif, murung, atau masalah makan ekstrem.",
    },
  };

  const profile = JSON.parse(sessionStorage.getItem("kindred_profile") || "null");
  const childAgeMonths = profile ? Number(profile.age_months ?? 36) : 36;

  const headingEl = document.getElementById("stepHeading");
  const contextLine = document.getElementById("childContextLine");
  const gateView = document.getElementById("gateView");
  const quizView = document.getElementById("quizView");
  const concernGrid = document.getElementById("concernGrid");
  const startQuizBtn = document.getElementById("startQuizBtn");
  const selectAllBtn = document.getElementById("selectAllAreasBtn");

  const pageLabel = document.getElementById("quizPageLabel");
  const pctLabel = document.getElementById("quizPctLabel");
  const progressFill = document.getElementById("quizProgressFill");
  const sectionSub = document.getElementById("quizSectionSubtitle");
  const answerSummary = document.getElementById("quizAnswerSummary");
  const questionListEl = document.getElementById("quizQuestionList");
  const prevPageBtn = document.getElementById("prevPageBtn");
  const nextPageBtn = document.getElementById("nextPageBtn");
  const finishEarlyBtn = document.getElementById("finishEarlyBtn");
  const backToGateBtn = document.getElementById("backToGateBtn");
  const quickSearchInput = document.getElementById("quickSearchInput");
  const quickSearchResults = document.getElementById("quickSearchResults");

  if (!profile) {
    contextLine.innerHTML = `Belum ada profil anak. <a href="profile.html" style="text-decoration:underline;font-weight:600">Isi Langkah 1 dulu →</a> (atau lanjut langsung sebagai Anonim, usia 36 bln).`;
  } else {
    const sexId = profile.sex === "Male" ? "Laki-laki" : profile.sex === "Female" ? "Perempuan" : "—";
    contextLine.innerHTML = `Skrining untuk <b>${escapeHtml(profile.child_name)}</b> (${sexId}, ${formatAgeMonths(profile.age_months)}). Jawab dengan santai — tidak ada jawaban benar atau salah.`;
  }

  let categories = [];
  let allSigns = [];
  let signByCode = {};
  const selectedAreas = new Set();
  // answers: { code: "yes" | "maybe" | "no" }
  const answers = JSON.parse(sessionStorage.getItem("kindred_quiz_answers") || "{}");

  let pages = []; // [{ title, subtitle, items: [sign...] }]
  let currentPage = 0;

  function saveAnswers() {
    sessionStorage.setItem("kindred_quiz_answers", JSON.stringify(answers));
  }

  function getCounts() {
    let yes = 0, maybe = 0;
    for (const val of Object.values(answers)) {
      if (val === "yes") yes++;
      else if (val === "maybe") maybe++;
    }
    return { yes, maybe, totalPositive: yes + maybe };
  }

  function isAgeAppropriate(sign) {
    if (sign.milestone_max_age_months !== null && sign.milestone_max_age_months !== undefined) {
      // Sembunyikan pertanyaan yang batas usianya masih jauh di atas usia anak saat ini
      return childAgeMonths >= sign.milestone_max_age_months - 12;
    }
    return true;
  }

  function renderConcernGate() {
    concernGrid.innerHTML = categories
      .map((cat) => {
        const meta = AREA_META[cat.category_id] || {
          icon: "stethoscope",
          title: cat.category_label_id || cat.category_label,
          desc: "Pilih bidang ini untuk melihat pertanyaan terkait.",
        };
        const isSel = selectedAreas.has(cat.category_id);
        const ageCount = cat.signs.filter(isAgeAppropriate).length;
        return `
          <button type="button" class="concern-card ${isSel ? "selected" : ""}" data-cat="${escapeHtml(cat.category_id)}">
            <span class="concern-icon">${iconHtml(meta.icon)}</span>
            <span class="concern-title">${escapeHtml(meta.title)}</span>
            <span class="concern-desc">${escapeHtml(meta.desc)}</span>
            <span class="concern-count">${ageCount} pertanyaan sesuai usia (${Math.max(1, Math.ceil(ageCount / PAGE_SIZE))} halaman)</span>
          </button>
        `;
      })
      .join("");
    refreshIcons();

    concernGrid.querySelectorAll(".concern-card").forEach((card) => {
      card.addEventListener("click", () => {
        const cid = card.dataset.cat;
        if (selectedAreas.has(cid)) selectedAreas.delete(cid);
        else selectedAreas.add(cid);
        card.classList.toggle("selected", selectedAreas.has(cid));
        startQuizBtn.disabled = selectedAreas.size === 0;
        const estQ = categories
          .filter((c) => selectedAreas.has(c.category_id))
          .reduce((acc, c) => acc + c.signs.filter(isAgeAppropriate).length, 0);
        startQuizBtn.textContent = selectedAreas.size
          ? `Mulai Jawab (±${estQ + PRIORITY_SAFETY_CODES.length} Pertanyaan Bertahap) →`
          : "Mulai Jawab Pertanyaan →";
      });
    });
  }

  function agePriorityScore(sign) {
    // Urutkan agar gejala paling relevan dengan usia anak & red flag muncul di halaman lebih awal
    let score = 0;
    if (sign.is_red_flag) score += 50;
    if (sign.milestone_max_age_months !== null && sign.milestone_max_age_months !== undefined) {
      if (childAgeMonths >= sign.milestone_max_age_months && childAgeMonths <= sign.milestone_max_age_months + 36) {
        score += 35; // sangat relevan dengan usia anak!
      } else if (childAgeMonths < sign.milestone_max_age_months - 18) {
        score -= 20; // misal soal membaca SD pada bayi 18 bln -> taruh di halaman belakang
      }
    }
    return score;
  }

  function buildPages() {
    pages = [];
    const seen = new Set();

    // Halaman 1: Cek Cepat Tanda Penting (Keamanan Klinis — hanya 6 pertanyaan)
    const safetyItems = PRIORITY_SAFETY_CODES.map((c) => signByCode[c]).filter(Boolean);
    safetyItems.forEach((s) => seen.add(s.code));
    if (safetyItems.length) {
      pages.push({
        title: "Cek Cepat Tanda Penting (Keamanan Klinis)",
        subtitle: "6 pertanyaan singkat untuk memastikan tidak ada tanda bahaya yang terlewat.",
        items: safetyItems,
      });
    }

    // Halaman berikutnya: per bidang yang dipilih, dipecah 8 pertanyaan per halaman
    for (const cat of categories) {
      if (!selectedAreas.has(cat.category_id)) continue;
      const meta = AREA_META[cat.category_id] || { title: cat.category_label_id || cat.category_label };
      const remaining = cat.signs
        .filter((s) => !seen.has(s.code) && isAgeAppropriate(s))
        .slice()
        .sort((a, b) => agePriorityScore(b) - agePriorityScore(a));
      remaining.forEach((s) => seen.add(s.code));

      const totalChunks = Math.ceil(remaining.length / PAGE_SIZE);
      for (let i = 0; i < remaining.length; i += PAGE_SIZE) {
        const chunkIdx = Math.floor(i / PAGE_SIZE) + 1;
        pages.push({
          title: `${meta.title}${totalChunks > 1 ? ` (Bagian ${chunkIdx}/${totalChunks})` : ""}`,
          subtitle: "Pilih Ya, Kadang/Ragu, atau Tidak sesuai keseharian anak.",
          items: remaining.slice(i, i + PAGE_SIZE),
        });
      }
    }
  }

  function formatQuestionText(rawDef) {
    let text = String(rawDef || "").trim();
    // Hapus catatan internal seperti (RED FLAG, rujuk segera) dari teks pertanyaan
    text = text.replace(/\s*\(RED FLAG[^)]*\)/gi, "").trim();
    // Ubah "Regresi: kehilangan..." menjadi kalimat yang lebih natural
    text = text.replace(/^Regresi:\s*/i, "kemunduran atau hilangnya ");
    // Huruf pertama jadi kecil jika disambung setelah "Apakah anak mengalami / menunjukkan"
    if (text.length > 1) {
      text = text.charAt(0).toLowerCase() + text.slice(1);
    }
    text = text.replace(/[?.!]+$/, "");
    return `Apakah anak mengalami atau menunjukkan ${text}?`;
  }

  function renderQuestionRowHtml(s, numLabel) {
    const ans = answers[s.code] || "";
    const rowCls = ans === "yes" ? "ans-yes" : ans === "maybe" ? "ans-maybe" : ans === "no" ? "ans-no" : "";
    const badges = [];
    if (s.is_red_flag) badges.push(`<span class="mini-tag red">Tanda Penting</span>`);
    if (s.milestone_max_age_months !== null && s.milestone_max_age_months !== undefined) {
      badges.push(`<span class="mini-tag blue">Acuan usia ≥${s.milestone_max_age_months} bln</span>`);
    }
    return `
      <div class="quiz-row ${rowCls} ${s.is_red_flag ? "is-redflag-row" : ""}" data-code="${escapeHtml(s.code)}">
        <div class="quiz-q-meta">
          <span class="sign-code">${escapeHtml(numLabel)}</span>
          ${badges.join("")}
        </div>
        <p class="quiz-q-text">${escapeHtml(formatQuestionText(s.definition))}</p>
        <div class="tri-group">
          <button type="button" class="tri-btn yes ${ans === "yes" ? "active" : ""}" data-ans="yes">${iconHtml("check")} Ya, Jelas</button>
          <button type="button" class="tri-btn maybe ${ans === "maybe" ? "active" : ""}" data-ans="maybe">${iconHtml("help-circle")} Kadang / Ragu</button>
          <button type="button" class="tri-btn no ${ans === "no" ? "active" : ""}" data-ans="no">${iconHtml("x")} Tidak</button>
        </div>
      </div>
    `;
  }

  function bindTriButtons(container) {
    container.querySelectorAll(".quiz-row").forEach((row) => {
      const code = row.dataset.code;
      row.querySelectorAll(".tri-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const val = btn.dataset.ans;
          if (answers[code] === val) {
            delete answers[code];
          } else {
            answers[code] = val;
          }
          saveAnswers();

          // Update visual state of this row (and any duplicate in quickSearch)
          document.querySelectorAll(`.quiz-row[data-code="${code}"]`).forEach((r) => {
            const cur = answers[code] || "";
            r.classList.remove("ans-yes", "ans-maybe", "ans-no");
            if (cur) r.classList.add(`ans-${cur}`);
            r.querySelectorAll(".tri-btn").forEach((b) => b.classList.toggle("active", b.dataset.ans === cur));
          });
          updateQuizChrome();
        });
      });
    });
  }

  function updateQuizChrome() {
    const totalPages = pages.length || 1;
    const pct = Math.round(((currentPage + 1) / totalPages) * 100);
    const pg = pages[currentPage];
    const counts = getCounts();

    pageLabel.textContent = `Halaman ${currentPage + 1} dari ${totalPages} · ${pg.title}`;
    pctLabel.textContent = `${pct}%`;
    progressFill.style.width = `${pct}%`;
    sectionSub.textContent = pg.subtitle;
    answerSummary.textContent = `${counts.yes} Ya · ${counts.maybe} Kadang/Ragu`;

    prevPageBtn.disabled = currentPage === 0;
    const isLast = currentPage === totalPages - 1;
    if (isLast) {
      nextPageBtn.textContent = "Lihat Hasil Skrining & Simpan →";
      finishEarlyBtn.style.display = "none";
    } else {
      nextPageBtn.textContent = "Lanjut Halaman Berikutnya →";
      finishEarlyBtn.style.display = counts.totalPositive > 0 ? "inline-flex" : "none";
    }
  }

  function renderCurrentPage() {
    const pg = pages[currentPage];
    if (!pg) return;
    questionListEl.innerHTML = pg.items
      .map((s, idx) => renderQuestionRowHtml(s, `${idx + 1}. (${s.code})`))
      .join("");
    bindTriButtons(questionListEl);
    refreshIcons();
    updateQuizChrome();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function enterQuiz() {
    buildPages();
    currentPage = 0;
    gateView.style.display = "none";
    quizView.style.display = "block";
    headingEl.textContent = "Jawab perlahan sesuai yang terlihat pada anak.";
    renderCurrentPage();
  }

  async function submitAnalysis(triggerBtn) {
    const yesSigns = [];
    const maybeSigns = [];
    for (const [code, val] of Object.entries(answers)) {
      if (val === "yes") yesSigns.push(code);
      else if (val === "maybe") maybeSigns.push(code);
    }

    if (!yesSigns.length && !maybeSigns.length) {
      alert("Pilih minimal 1 gejala ('Ya, Jelas' atau 'Kadang / Ragu') agar sistem bisa menganalisis.");
      return;
    }

    const origText = triggerBtn.textContent;
    triggerBtn.disabled = true;
    triggerBtn.textContent = "Menganalisis & Menyimpan ke Ontologi...";

    const p = profile || {
      child_name: "Anonim",
      sex: null,
      age_months: 36,
      onset_age_months: null,
      duration_months: 6,
      gestational_age_weeks: null,
      settings: ["home"],
      settings_count: 1,
      risk_factors: [],
      save_to_ontology: true,
    };

    try {
      const payload = {
        child_name: p.child_name || "Anonim",
        sex: p.sex || null,
        age_months: Number(p.age_months ?? 36),
        onset_age_months: p.onset_age_months ?? null,
        duration_months: p.duration_months ?? null,
        gestational_age_weeks: p.gestational_age_weeks ?? null,
        settings_count: Number(p.settings_count ?? 1),
        settings: p.settings || ["home"],
        observed_signs: yesSigns,
        possible_signs: maybeSigns,
        risk_factors: p.risk_factors || [],
        save_to_ontology: p.save_to_ontology !== false,
      };
      const result = await apiPost("/api/analyze", payload);
      sessionStorage.setItem("kindred_last_result", JSON.stringify(result));
      window.location.href = "results.html";
    } catch (err) {
      alert("Gagal menjalankan analisis: " + err.message);
      triggerBtn.disabled = false;
      triggerBtn.textContent = origText;
    }
  }

  // Event listeners
  startQuizBtn.addEventListener("click", enterQuiz);
  selectAllBtn.addEventListener("click", () => {
    categories.forEach((c) => selectedAreas.add(c.category_id));
    enterQuiz();
  });

  backToGateBtn.addEventListener("click", () => {
    quizView.style.display = "none";
    gateView.style.display = "block";
    headingEl.textContent = "Apa yang paling Ayah/Bunda khawatirkan saat ini?";
    renderConcernGate();
    window.scrollTo({ top: 0, behavior: "smooth" });
  });

  prevPageBtn.addEventListener("click", () => {
    if (currentPage > 0) {
      currentPage--;
      renderCurrentPage();
    }
  });

  nextPageBtn.addEventListener("click", () => {
    if (currentPage < pages.length - 1) {
      currentPage++;
      renderCurrentPage();
    } else {
      submitAnalysis(nextPageBtn);
    }
  });

  finishEarlyBtn.addEventListener("click", () => submitAnalysis(finishEarlyBtn));

  const resetBtn = document.getElementById("resetAnswersBtn");
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      Object.keys(answers).forEach((k) => delete answers[k]);
      saveAnswers();
      renderCurrentPage();
      quickSearchInput.value = "";
      quickSearchResults.innerHTML = "";
    });
  }

  // Quick search across all 172 signs
  quickSearchInput.addEventListener("input", () => {
    const q = quickSearchInput.value.trim().toLowerCase();
    if (q.length < 2) {
      quickSearchResults.innerHTML = "";
      return;
    }
    const hits = allSigns
      .filter(
        (s) =>
          s.code.toLowerCase().includes(q) ||
          s.definition.toLowerCase().includes(q) ||
          (s.category_label_id || "").toLowerCase().includes(q)
      )
      .slice(0, 8);
    if (!hits.length) {
      quickSearchResults.innerHTML = `<div style="font-size:13.5px;color:var(--muted)">Tidak ditemukan gejala untuk "${escapeHtml(q)}".</div>`;
      return;
    }
    quickSearchResults.innerHTML = hits.map((s) => renderQuestionRowHtml(s, s.code)).join("");
    bindTriButtons(quickSearchResults);
    refreshIcons();
  });

  // Load 172 signs from API
  try {
    const data = await apiGet("/api/signs");
    categories = data.categories || [];
    allSigns = categories.flatMap((c) => c.signs || []);
    allSigns.forEach((s) => {
      signByCode[s.code] = s;
    });
    renderConcernGate();
  } catch (err) {
    concernGrid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;color:#b42318">Gagal memuat pertanyaan dari server (${escapeHtml(err.message)}). Pastikan FastAPI berjalan di port 8000.</div>`;
  }
})();
