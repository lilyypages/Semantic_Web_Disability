(async function () {
  const { apiGet, escapeHtml } = window.KindredAPI;

  const form = document.getElementById("profileForm");
  const sexInput = document.getElementById("childSex");
  const ageYearsEl = document.getElementById("ageYears");
  const ageExtraEl = document.getElementById("ageExtraMonths");
  const agePreviewEl = document.getElementById("agePreview");
  const durationInput = document.getElementById("durationMonths");
  const gestWrap = document.getElementById("gestationalWrap");
  const gestInput = document.getElementById("gestationalWeeks");
  const rfContainer = document.getElementById("riskFactorContainer");
  const errEl = document.getElementById("profileError");

  const draft = JSON.parse(sessionStorage.getItem("kindred_profile") || "null");
  let selectedSettings = new Set((draft && draft.settings) || ["home"]);
  let premState = "no";

  function updateAgePreview() {
    const yrs = Math.max(0, parseInt(ageYearsEl.value || "0", 10));
    const rem = Math.max(0, Math.min(11, parseInt(ageExtraEl.value || "0", 10)));
    const total = yrs * 12 + rem;
    agePreviewEl.textContent = `Total usia: ${total} bulan`;
    return total;
  }
  ageYearsEl.addEventListener("input", updateAgePreview);
  ageExtraEl.addEventListener("input", updateAgePreview);

  // Sex big buttons
  document.querySelectorAll("#sexButtons .big-choice-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      sexInput.value = btn.dataset.sex;
      document.querySelectorAll("#sexButtons .big-choice-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
    });
  });

  // Duration quick buttons
  document.querySelectorAll("#durationQuickBtns .big-choice-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      durationInput.value = btn.dataset.dur;
      document.querySelectorAll("#durationQuickBtns .big-choice-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
    });
  });

  // Settings multi-toggle big buttons
  document.querySelectorAll("#settingsQuickBtns .big-choice-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const val = btn.dataset.setting;
      if (selectedSettings.has(val) && selectedSettings.size > 1) {
        selectedSettings.delete(val);
        btn.classList.remove("active");
      } else {
        selectedSettings.add(val);
        btn.classList.add("active");
      }
    });
  });

  // Prematurity quick buttons
  document.querySelectorAll("#prematureBtns .big-choice-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      premState = btn.dataset.prem;
      document.querySelectorAll("#prematureBtns .big-choice-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      gestWrap.style.display = premState === "yes" ? "block" : "none";
      if (premState === "yes" && !gestInput.value) gestInput.value = "34";
      if (premState !== "yes") gestInput.value = "";
    });
  });

  // Restore draft
  if (draft) {
    document.getElementById("childName").value = draft.child_name || "";
    if (draft.sex) {
      sexInput.value = draft.sex;
      document.querySelectorAll("#sexButtons .big-choice-btn").forEach((b) => {
        b.classList.toggle("active", b.dataset.sex === draft.sex);
      });
    }
    const total = Number(draft.age_months ?? 36);
    ageYearsEl.value = Math.floor(total / 12);
    ageExtraEl.value = total % 12;

    if (draft.duration_months !== null && draft.duration_months !== undefined) {
      durationInput.value = draft.duration_months;
      document.querySelectorAll("#durationQuickBtns .big-choice-btn").forEach((b) => {
        b.classList.toggle("active", Number(b.dataset.dur) === Number(draft.duration_months));
      });
    }
    document.querySelectorAll("#settingsQuickBtns .big-choice-btn").forEach((b) => {
      b.classList.toggle("active", selectedSettings.has(b.dataset.setting));
    });
    if (draft.gestational_age_weeks && Number(draft.gestational_age_weeks) < 37) {
      premState = "yes";
      gestWrap.style.display = "block";
      gestInput.value = draft.gestational_age_weeks;
      document.querySelectorAll("#prematureBtns .big-choice-btn").forEach((b) => {
        b.classList.toggle("active", b.dataset.prem === "yes");
      });
    }
    if (draft.onset_age_months !== null && draft.onset_age_months !== undefined) {
      const om = Number(draft.onset_age_months);
      document.getElementById("onsetYears").value = Math.floor(om / 12);
      document.getElementById("onsetExtraMonths").value = om % 12;
      document.getElementById("optionalDetails").open = true;
    }
    document.getElementById("saveToOntology").checked = draft.save_to_ontology !== false;
  }
  updateAgePreview();

  // Muat faktor risiko dari Fuseki
  try {
    const data = await apiGet("/api/risk-factors");
    const selectedRfs = new Set((draft && draft.risk_factors) || []);
    if (data.risk_factors && data.risk_factors.length) {
      rfContainer.innerHTML = data.risk_factors
        .map((rf) => {
          const checked = selectedRfs.has(rf.id);
          return `
            <label class="rf-chip ${checked ? "selected" : ""}">
              <input type="checkbox" name="risk_factor" value="${escapeHtml(rf.id)}" ${checked ? "checked" : ""}>
              <span>${escapeHtml(rf.label)}</span>
            </label>
          `;
        })
        .join("");
      rfContainer.querySelectorAll('input[name="risk_factor"]').forEach((cb) => {
        cb.addEventListener("change", () => cb.closest(".rf-chip").classList.toggle("selected", cb.checked));
      });
    }
  } catch (err) {
    rfContainer.innerHTML = `<div style="color:var(--muted);font-size:13px">Daftar faktor risiko opsional tidak dapat dimuat (Anda tetap bisa melanjutkan).</div>`;
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    errEl.style.display = "none";

    const childName = document.getElementById("childName").value.trim();
    const sex = sexInput.value;
    const ageMonths = updateAgePreview();
    const durMonths = durationInput.value ? parseInt(durationInput.value, 10) : 6;

    const onsetY = document.getElementById("onsetYears").value.trim();
    const onsetM = document.getElementById("onsetExtraMonths").value.trim();
    let onsetMonths = null;
    if (onsetY !== "" || onsetM !== "") {
      onsetMonths = (parseInt(onsetY || "0", 10) * 12) + parseInt(onsetM || "0", 10);
    }

    let gestWeeks = null;
    if (premState === "yes") {
      gestWeeks = gestInput.value.trim() ? parseInt(gestInput.value, 10) : 34;
    } else if (premState === "no") {
      gestWeeks = 39;
    }

    if (!childName) {
      errEl.textContent = "Mohon isi nama panggilan anak terlebih dahulu.";
      errEl.style.display = "block";
      return;
    }
    if (!sex) {
      errEl.textContent = "Mohon pilih jenis kelamin anak (Laki-laki atau Perempuan).";
      errEl.style.display = "block";
      return;
    }

    const riskFactors = Array.from(document.querySelectorAll('input[name="risk_factor"]:checked')).map((el) => el.value);
    if (premState === "yes" && !riskFactors.includes("RF_Prematurity")) {
      riskFactors.push("RF_Prematurity");
    }

    const profile = {
      child_name: childName,
      sex: sex,
      age_months: ageMonths,
      onset_age_months: onsetMonths,
      duration_months: durMonths,
      gestational_age_weeks: gestWeeks,
      settings: Array.from(selectedSettings),
      settings_count: selectedSettings.size || 1,
      risk_factors: riskFactors,
      save_to_ontology: document.getElementById("saveToOntology").checked,
    };

    // Jika nama anak berbeda dari sesi sebelumnya, bersihkan jawaban kuesioner lama (cegah data tercampur)
    if (draft && draft.child_name && draft.child_name.trim().toLowerCase() !== childName.toLowerCase()) {
      sessionStorage.removeItem("kindred_quiz_answers");
      sessionStorage.removeItem("kindred_last_result");
    }

    sessionStorage.setItem("kindred_profile", JSON.stringify(profile));
    window.location.href = "basics.html";
  });
})();
