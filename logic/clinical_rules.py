"""
Engine penalaran klinis yang mencerminkan seluruh aturan OWL 2 DL (45 EquivalentClasses)
dan 30 SWRL Rules (SWRL_R01..SWRL_R30) pada ABK_Ontology.owl v0.3.

Hasil inferensi dari modul ini langsung dimaterialisasi ke Apache Jena Fuseki via
SPARQL INSERT DATA agar setiap kasus anak tersimpan lengkap dengan kelas inferensi,
tingkat urgensi 4 level, dan peringatan keamanan diagnosis banding.
"""

from __future__ import annotations

from typing import Any

URGENCY_ORDER = {
    "Urgency_Emergency": 4,
    "Urgency_Urgent": 3,
    "Urgency_Routine": 2,
    "Urgency_Monitor": 1,
}

URGENCY_LABELS = {
    "Urgency_Emergency": {
        "code": "Emergency",
        "label_id": "Darurat (Segera ke IGD / Dokter Hari Ini)",
        "color": "red",
    },
    "Urgency_Urgent": {
        "code": "Urgent",
        "label_id": "Segera (Rujuk Dokter Spesialis dalam Hitungan Hari–Minggu)",
        "color": "orange",
    },
    "Urgency_Routine": {
        "code": "Routine",
        "label_id": "Terjadwal (Evaluasi Komprehensif ke Dokter/Psikolog/Terapis)",
        "color": "blue",
    },
    "Urgency_Monitor": {
        "code": "Monitor",
        "label_id": "Pantau Berkala (Stimulasi & Skrining Ulang KPSP/SDIDTK)",
        "color": "green",
    },
}

MATERNAL_INFECTION_RFS = {
    "RF_Rubella", "RF_Toxoplasmosis", "RF_Cytomegalovirus", "RF_HerpesSimplex", "RF_Zika"
}
PERINATAL_RFS = {
    "RF_Prematurity", "RF_LowBirthWeight", "RF_HypoxicIschemicInjury", "RF_SevereHyperbilirubinemia"
}

ASSESSMENT_LABELS_ID = {
    "Inst_BERA": "Pemeriksaan BERA (Audiometri Batang Otak)",
    "Inst_OAE": "Skrining Pendengaran OAE",
    "Inst_MCHATRF": "Skrining Autisme M-CHAT-R/F (16–30 bulan)",
    "Inst_EEG": "Pemeriksaan EEG (Elektroensefalografi)",
    "Inst_KPSP": "Kuesioner Pra Skrining Perkembangan (KPSP)",
    "Inst_GMA": "General Movements Assessment (GMA)",
    "Inst_Karyotyping": "Pemeriksaan Sitogenetik / Karyotyping",
    "Inst_YGTSS": "Yale Global Tic Severity Scale (YGTSS)",
    "Inst_Vanderbilt": "NICHQ Vanderbilt ADHD Assessment Scale",
    "Inst_Conners": "Conners Rating Scale",
    "Inst_TOWRE2": "Tes Efisiensi Membaca (TOWRE-2)",
    "Inst_VisualAcuity": "Pemeriksaan Tajam Penglihatan & Refraksi Mata",
    "Inst_NewbornScreening": "Skrining Hipotiroid Kongenital (SHK) & Metabolik Bayi",
}

PROFESSIONAL_LABELS_ID = {
    "Pediatrician": "Dokter Spesialis Anak (Sp.A)",
    "DevelopmentalPediatrician": "Dokter Spesialis Anak Konsultan Tumbuh Kembang (Sp.A(K))",
    "PediatricNeurologist": "Dokter Spesialis Neurologi Anak",
    "ENTSpecialist": "Dokter Spesialis THT-KL",
    "Ophthalmologist": "Dokter Spesialis Mata (Oftalmologis)",
    "PhysiatristRehabMedicine": "Dokter Spesialis Kedokteran Fisik & Rehabilitasi (Sp.KFR)",
    "ChildPsychiatrist": "Dokter Spesialis Kedokteran Jiwa / Psikiater Anak (Sp.KJ)",
    "GeneticEndocrinePediatrician": "Dokter Spesialis Genetika / Endokrinologi Anak",
    "OrthopedicSurgeon": "Dokter Spesialis Ortopedi & Traumatologi (Sp.OT)",
    "ClinicalNutritionist": "Dokter Spesialis Gizi Klinik",
    "ClinicalChildPsychologist": "Psikolog Klinis Anak",
    "EducationalPsychologist": "Psikolog Pendidikan",
    "SpeechLanguagePathologist": "Terapis Wicara (Speech-Language Pathologist)",
    "OccupationalTherapist": "Terapis Okupasi (OT)",
    "PhysicalTherapist": "Fisioterapis (PT)",
    "Audiologist": "Audiolog",
}


def evaluate_clinical_rules(
    *,
    observed_signs: list[str],
    age_months: int,
    sex: str | None = None,
    onset_age_months: int | None = None,
    duration_months: int | None = None,
    gestational_age_weeks: int | None = None,
    settings_count: int | None = None,
    risk_factors: list[str] | None = None,
) -> dict[str, Any]:
    """Jalankan seluruh 45 DL + 30 SWRL clinical rules dan kembalikan hasil inferensi terstruktur."""
    signs = {s.strip().upper() for s in observed_signs}
    rfs = set(risk_factors or [])
    sex_norm = None
    if sex:
        s_low = sex.strip().lower()
        if s_low in ("male", "sex_male", "laki-laki", "l"):
            sex_norm = "Sex_Male"
        elif s_low in ("female", "sex_female", "perempuan", "p"):
            sex_norm = "Sex_Female"

    inferred_classes: set[str] = set()
    urgencies: set[str] = set()
    recommended_assessments: set[str] = set()
    recommended_professionals: set[str] = set()
    safety_alerts: list[dict[str, str]] = []
    triggered_rules: list[str] = []
    inferred_risk_factors: set[str] = set()

    # ------------------------------------------------------------------
    # 1. Validasi Data & Auto-Prematurity (SWRL_R29, SWRL_R30)
    # ------------------------------------------------------------------
    if gestational_age_weeks is not None and gestational_age_weeks < 37:
        rfs.add("RF_Prematurity")
        inferred_risk_factors.add("RF_Prematurity")
        triggered_rules.append("SWRL_R29_GestationalAge_AutoPrematurity")

    if onset_age_months is not None and onset_age_months > age_months:
        inferred_classes.add("InvalidTemporalInputCase")
        triggered_rules.append("SWRL_R30_Validate_OnsetNotAfterAge")
        safety_alerts.append({
            "rule": "SWRL_R30",
            "severity": "warning",
            "title": "Data Usia Onset Tidak Konsisten",
            "message": f"Usia awal muncul gejala ({onset_age_months} bln) lebih besar daripada usia anak saat ini ({age_months} bln). Mohon periksa kembali input usia.",
        })

    # Hitung durasi efektif (bisa dari duration_months langsung atau age - onset)
    effective_duration = duration_months
    if effective_duration is None and onset_age_months is not None and age_months >= onset_age_months:
        effective_duration = age_months - onset_age_months

    # ------------------------------------------------------------------
    # 2. MultiSignCase & RedFlagCase
    # ------------------------------------------------------------------
    needs_multidisciplinary = False
    if len(signs) >= 3:
        inferred_classes.add("MultiSignCase")
        needs_multidisciplinary = True
        recommended_professionals.add("DevelopmentalPediatrician")
        triggered_rules.append("SWRL_R10_MultiSign_Multidisciplinary")

    if signs & {"K6", "P7"}:
        inferred_classes.add("RedFlagCase")
        recommended_professionals.add("Pediatrician")

    # ------------------------------------------------------------------
    # 3. Triase Emergency & Urgent (SWRL_R01..SWRL_R09)
    # ------------------------------------------------------------------
    emergency_hits = signs & {"F4", "F37", "F27", "F39", "P28", "P38"}
    if emergency_hits:
        inferred_classes.add("EmergencyCase")
        urgencies.add("Urgency_Emergency")
        recommended_professionals.add("Pediatrician")
        if signs & {"F4", "F37"}:
            inferred_classes.add("SuspectedSeizureDisorder")
            recommended_assessments.add("Inst_EEG")
            recommended_professionals.add("PediatricNeurologist")
            triggered_rules.append("SWRL_R01/R02_Emergency_Seizure")
            safety_alerts.append({
                "rule": "SWRL_R01/R02",
                "severity": "emergency",
                "title": "Tanda Kejang — Prioritas Gawat Darurat",
                "message": "Kejang / kelojotan / hilang kesadaran memerlukan evaluasi dokter dan pemeriksaan EEG segera.",
            })
        if "F27" in signs:
            triggered_rules.append("SWRL_R03_Emergency_IncreasedICP")
            safety_alerts.append({
                "rule": "SWRL_R03",
                "severity": "emergency",
                "title": "Waspada Peningkatan Tekanan Intrakranial",
                "message": "Ubun-ubun menonjol, muntah proyektil, atau mata sunsetting membutuhkan pemeriksaan medis darurat segera.",
            })
        if "P28" in signs:
            triggered_rules.append("SWRL_R04_Emergency_SelfHarmSuicidality")
            safety_alerts.append({
                "rule": "SWRL_R04",
                "severity": "emergency",
                "title": "Risiko Menyakiti Diri / Ide Bunuh Diri",
                "message": "Segera dampingi anak dan hubungi psikiater anak atau layanan gawat darurat kesehatan jiwa hari ini.",
            })
        if "P38" in signs:
            triggered_rules.append("SWRL_R05_Emergency_Hallucination")
            safety_alerts.append({
                "rule": "SWRL_R05",
                "severity": "emergency",
                "title": "Gejala Halusinasi Akut",
                "message": "Mendengar/melihat hal tidak nyata memerlukan evaluasi segera dari dokter / psikiater anak.",
            })

    if "K6" in signs:
        inferred_classes.add("UrgentCase")
        urgencies.add("Urgency_Urgent")
        triggered_rules.append("SWRL_R06_Urgent_Regression")
        safety_alerts.append({
            "rule": "SWRL_R06",
            "severity": "urgent",
            "title": "Red Flag: Regresi Perkembangan",
            "message": "Kehilangan kemampuan bicara, motorik, atau sosial yang sebelumnya sudah dikuasai perlu evaluasi dokter anak segera.",
        })
    if "P7" in signs:
        inferred_classes.add("UrgentCase")
        urgencies.add("Urgency_Urgent")
        triggered_rules.append("SWRL_R07_Urgent_SevereWithdrawal")

    if "F8" in signs and age_months >= 24:
        inferred_classes.update({"PersistentToeWalkingCase", "UrgentCase"})
        urgencies.add("Urgency_Urgent")
        recommended_professionals.update({"OrthopedicSurgeon", "PhysiatristRehabMedicine"})
        triggered_rules.append("SWRL_R08_Urgent_PersistentToeWalking")
        safety_alerts.append({
            "rule": "SWRL_R08",
            "severity": "urgent",
            "title": "Jalan Jinjit Persisten (>=24 Bulan)",
            "message": "Jalan jinjit yang menetap di atas usia 2 tahun berisiko kontraktur tendon Achilles atau gangguan neuromuskular; perlu evaluasi dokter ortopedi/rehab medik segera.",
        })

    if "F19" in signs:
        inferred_classes.update({"SuspectedClubfoot", "UrgentCase"})
        urgencies.add("Urgency_Urgent")
        recommended_professionals.add("OrthopedicSurgeon")
        triggered_rules.append("SWRL_R09_Urgent_Clubfoot")

    # ------------------------------------------------------------------
    # 4. Milestone Usia, Onset, Durasi & Suspected* (OWL DL + SWRL_R11..R22)
    # ------------------------------------------------------------------
    if "F7" in signs and age_months >= 18:
        inferred_classes.add("DelayedWalkingCase")
        urgencies.add("Urgency_Urgent")
        recommended_professionals.update({"DevelopmentalPediatrician", "PhysicalTherapist"})
        triggered_rules.append("SWRL_R11_DelayedWalking_18m")
        safety_alerts.append({
            "rule": "SWRL_R11",
            "severity": "urgent",
            "title": "Melampaui Milestone Berjalan (>=18 Bulan)",
            "message": f"Usia anak {age_months} bulan dan belum mampu berjalan mandiri (batas normal 12–15 bln, ambang merah 18 bln). Disarankan evaluasi tumbuh kembang & fisioterapi.",
        })

    if "K1" in signs and age_months >= 24 and (effective_duration or 0) >= 6:
        inferred_classes.add("DelayedSpeechCase")
        urgencies.add("Urgency_Urgent")
        recommended_assessments.add("Inst_BERA")
        recommended_professionals.add("SpeechLanguagePathologist")
        triggered_rules.append("SWRL_R12_DelayedSpeech_24m_6mDur")

    # Hearing Loss & DeafBlindness
    if {"K1", "K4", "S1"}.issubset(signs):
        inferred_classes.add("SuspectedHearingLoss")
        recommended_assessments.update({"Inst_BERA", "Inst_OAE"})
        recommended_professionals.update({"ENTSpecialist", "Audiologist"})
        if "S2" not in signs:
            inferred_classes.add("SuspectedHearingLossWithoutVision")

    if {"S1", "S2"}.issubset(signs):
        inferred_classes.add("SuspectedDeafBlindness")
        urgencies.add("Urgency_Urgent")
        recommended_assessments.add("Inst_BERA")
        recommended_professionals.update({"ENTSpecialist", "Ophthalmologist"})

    if "S2" in signs:
        inferred_classes.add("SuspectedVisualImpairment")
        recommended_assessments.add("Inst_VisualAcuity")
        recommended_professionals.add("Ophthalmologist")

    # ASD & M-CHAT age window
    if {"K1", "K3", "P2", "F3"}.issubset(signs) or (
        {"K3", "P2"}.issubset(signs) and bool(signs & {"K1", "K14", "K18", "F31", "P13"})
    ):
        inferred_classes.add("SuspectedASD")
        urgencies.add("Urgency_Routine")
        recommended_professionals.update({"DevelopmentalPediatrician", "ClinicalChildPsychologist"})

    if {"K1", "K3"}.issubset(signs) and 16 <= age_months <= 30:
        recommended_assessments.add("Inst_MCHATRF")
        triggered_rules.append("SWRL_R16_ASD_MCHAT_AgeWindow")

    # ADHD Combined & Inattentive (termasuk kasus onset usia 5 th baru disadari usia 15 th!)
    if {"B5", "P1"}.issubset(signs):
        if (effective_duration or 0) >= 6 and (settings_count or 0) >= 2:
            inferred_classes.add("SuspectedADHDCombined")
            urgencies.add("Urgency_Routine")
            recommended_assessments.update({"Inst_Vanderbilt", "Inst_Conners"})
            recommended_professionals.update({"DevelopmentalPediatrician", "ChildPsychiatrist"})
        elif settings_count is not None and settings_count < 2:
            inferred_classes.add("NeedsMoreObservationCase")
            urgencies.add("Urgency_Monitor")
            triggered_rules.append("SWRL_R15_ADHD_SingleSetting_NeedsObservation")
            safety_alerts.append({
                "rule": "SWRL_R15",
                "severity": "info",
                "title": "Perlu Observasi Lintas Lingkungan (>=2 Setting)",
                "message": "Gejala sulit fokus/hiperaktif baru teramati di 1 tempat. Kriteria ADHD mensyaratkan gejala muncul di minimal 2 lingkungan (misal rumah dan sekolah).",
            })

    if (
        {"B5", "B19"}.issubset(signs)
        and onset_age_months is not None
        and onset_age_months < 144
        and (age_months - onset_age_months) >= 6
        and (settings_count or 0) >= 2
    ):
        inferred_classes.add("SuspectedADHDInattentive")
        urgencies.add("Urgency_Routine")
        recommended_assessments.add("Inst_Vanderbilt")
        recommended_professionals.add("DevelopmentalPediatrician")
        triggered_rules.append("SWRL_R13_ADHD_OnsetElapsed")

    # Dyslexia / Dyscalculia / Dysgraphia & Age Guard (<72 bln)
    if "B1" in signs:
        if age_months >= 72:
            inferred_classes.add("SuspectedDyslexia")
            urgencies.add("Urgency_Routine")
            recommended_assessments.add("Inst_TOWRE2")
            recommended_professionals.add("EducationalPsychologist")
        else:
            inferred_classes.add("MonitorOnlyCase")
            urgencies.add("Urgency_Monitor")
            recommended_assessments.add("Inst_KPSP")
            triggered_rules.append("SWRL_R14_Dyslexia_UnderAge_MonitorOnly")
            safety_alerts.append({
                "rule": "SWRL_R14",
                "severity": "info",
                "title": "Pemantauan Awal Pra-Sekolah (<6 Tahun)",
                "message": "Pada usia di bawah 6 tahun (72 bln), kesulitan huruf belum dapat ditegakkan sebagai disleksia. Lakukan stimulasi fonologis dan pantau berkala.",
            })

    if {"B3", "B14"}.issubset(signs) and age_months >= 72:
        inferred_classes.add("SuspectedDyscalculia")
        urgencies.add("Urgency_Routine")
        recommended_professionals.add("EducationalPsychologist")

    if {"B2", "B11"}.issubset(signs) and age_months >= 72:
        inferred_classes.add("SuspectedDysgraphia")
        urgencies.add("Urgency_Routine")
        recommended_professionals.add("OccupationalTherapist")

    # Language / Speech / Stuttering
    if {"K1", "K4"}.issubset(signs) and bool(signs & {"K8", "K23"}):
        inferred_classes.add("SuspectedLanguageDisorder")
        recommended_professionals.add("SpeechLanguagePathologist")
    if {"K2", "K9"}.issubset(signs):
        inferred_classes.add("SuspectedSpeechSoundDisorder")
        recommended_professionals.add("SpeechLanguagePathologist")
    if "K10" in signs and (effective_duration or 0) >= 6:
        inferred_classes.add("SuspectedStuttering")
        recommended_professionals.add("SpeechLanguagePathologist")

    # ID vs GDD
    if {"B4", "K1", "B23"}.issubset(signs) and age_months >= 60:
        inferred_classes.add("SuspectedIntellectualDisability")
        recommended_professionals.add("ClinicalChildPsychologist")
    if {"F1", "K1", "B4"}.issubset(signs) and age_months < 60:
        inferred_classes.add("SuspectedGlobalDevelopmentalDelay")
        urgencies.add("Urgency_Urgent")
        recommended_professionals.add("DevelopmentalPediatrician")

    # Cerebral Palsy, Muscular Dystrophy, Tourette, Genetic & Sex-linked
    if "F1" in signs and bool(signs & {"F9", "F11", "F43"}):
        inferred_classes.add("SuspectedCerebralPalsy")
        urgencies.add("Urgency_Urgent")
        recommended_assessments.add("Inst_GMA")
        recommended_professionals.update({"PediatricNeurologist", "PhysiatristRehabMedicine"})

    if {"F15", "F16"}.issubset(signs):
        inferred_classes.add("SuspectedMuscularDystrophy")
        urgencies.add("Urgency_Urgent")
        recommended_professionals.add("PediatricNeurologist")

    if {"F28", "K15"}.issubset(signs) and (effective_duration or 0) >= 12:
        inferred_classes.add("SuspectedTouretteSyndrome")
        urgencies.add("Urgency_Routine")
        recommended_assessments.add("Inst_YGTSS")
        recommended_professionals.add("PediatricNeurologist")
        triggered_rules.append("SWRL_R22_Tourette_12m")

    if {"F2", "B4", "F1"}.issubset(signs):
        inferred_classes.add("SuspectedGeneticSyndrome")
        recommended_assessments.add("Inst_Karyotyping")
        recommended_professionals.add("GeneticEndocrinePediatrician")

    if {"F33", "F10", "B4"}.issubset(signs):
        inferred_classes.add("SuspectedDownSyndrome")
        recommended_assessments.add("Inst_Karyotyping")
        recommended_professionals.add("GeneticEndocrinePediatrician")

    if sex_norm == "Sex_Female" and {"F40", "F35"}.issubset(signs):
        inferred_classes.add("SuspectedTurnerSyndrome")
        recommended_assessments.add("Inst_Karyotyping")
        recommended_professionals.add("GeneticEndocrinePediatrician")
        triggered_rules.append("SWRL_R20_SexFemale_TurnerSyndrome")

    if sex_norm == "Sex_Male" and {"F40", "K1", "B1"}.issubset(signs):
        inferred_classes.add("SuspectedKlinefelterSyndrome")
        recommended_assessments.add("Inst_Karyotyping")
        recommended_professionals.add("GeneticEndocrinePediatrician")
        triggered_rules.append("SWRL_R21_SexMale_KlinefelterSyndrome")

    if sex_norm == "Sex_Female" and {"K6", "F32", "F31"}.issubset(signs):
        inferred_classes.add("SuspectedRettSyndrome")
        urgencies.add("Urgency_Urgent")
        recommended_professionals.add("PediatricNeurologist")

    # Mental Health
    if "P5" in signs and (effective_duration or 0) >= 3:
        inferred_classes.add("SuspectedAnxietyDisorder")
        recommended_professionals.add("ClinicalChildPsychologist")
    if {"P6", "P21"}.issubset(signs):
        inferred_classes.add("SuspectedOCD")
        recommended_professionals.add("ChildPsychiatrist")
    if {"P9", "P26"}.issubset(signs):
        inferred_classes.add("SuspectedDepression")
        urgencies.add("Urgency_Urgent")
        recommended_professionals.add("ChildPsychiatrist")
    if "P3" in signs and (effective_duration or 0) >= 6:
        inferred_classes.add("SuspectedOppositionalDefiantDisorder")
        recommended_professionals.add("ClinicalChildPsychologist")
    if {"P4", "P25"}.issubset(signs):
        inferred_classes.add("SuspectedConductDisorder")
        urgencies.add("Urgency_Urgent")
        recommended_professionals.add("ChildPsychiatrist")
    if "P8" in signs and bool(signs & {"P33", "P34", "P35", "P36"}):
        inferred_classes.add("SuspectedEatingDisorder")
        recommended_professionals.update({"ClinicalNutritionist", "ChildPsychiatrist"})

    # ------------------------------------------------------------------
    # 5. Aturan Keamanan Diagnosis Banding & Faktor Risiko (SWRL_R17..R28)
    # ------------------------------------------------------------------
    if "SuspectedASD" in inferred_classes and "S1" in signs:
        inferred_classes.add("NeedsHearingExclusionCase")
        recommended_assessments.add("Inst_BERA")
        recommended_professionals.update({"ENTSpecialist", "Audiologist"})
        triggered_rules.append("SWRL_R17_ASD_HearingExclusion_BERA")
        safety_alerts.append({
            "rule": "SWRL_R17",
            "severity": "urgent",
            "title": "Wajib Singkirkan Gangguan Pendengaran (BERA)",
            "message": "Sebelum menyimpulkan dugaan ASD, anak yang tidak merespons suara wajib menjalani pemeriksaan pendengaran (BERA/THT) terlebih dahulu.",
        })

    if (rfs & MATERNAL_INFECTION_RFS) and "S1" in signs:
        inferred_classes.add("SuspectedHighRiskHearingLoss")
        urgencies.add("Urgency_Urgent")
        recommended_assessments.add("Inst_BERA")
        triggered_rules.append("SWRL_R18_TORCH_HighRiskHearingLoss")

    if (rfs & PERINATAL_RFS) and bool(signs & {"F1", "F7", "K1", "S1", "S2"}):
        inferred_classes.add("HighRiskInfantCase")
        urgencies.add("Urgency_Urgent")
        recommended_assessments.add("Inst_GMA")
        recommended_professionals.add("DevelopmentalPediatrician")
        triggered_rules.append("SWRL_R19_PerinatalRisk_MotorDelay")

    if "RF_PrenatalAlcohol" in rfs and "F34" in signs:
        inferred_classes.add("SuspectedFASD")
        recommended_professionals.add("DevelopmentalPediatrician")

    if {"B5", "F38"}.issubset(signs):
        inferred_classes.add("NeedsSeizureExclusionCase")
        urgencies.add("Urgency_Urgent")
        recommended_assessments.add("Inst_EEG")
        recommended_professionals.add("PediatricNeurologist")
        triggered_rules.append("SWRL_R23_ADHD_AbsenceSeizureExclusion")
        safety_alerts.append({
            "rule": "SWRL_R23",
            "severity": "urgent",
            "title": "Keamanan Klinis: Singkirkan Epilepsi Absans (EEG)",
            "message": "Anak yang tampak sulit fokus disertai tatapan kosong mendadak/melamun tak bisa dipanggil wajib diperiksa EEG oleh dokter neurologi anak sebelum melabeli ADHD.",
        })

    if "SuspectedDyslexia" in inferred_classes and "S2" in signs:
        inferred_classes.add("NeedsVisionExclusionCase")
        recommended_assessments.add("Inst_VisualAcuity")
        recommended_professionals.add("Ophthalmologist")
        triggered_rules.append("SWRL_R24_Dyslexia_VisionExclusion")
        safety_alerts.append({
            "rule": "SWRL_R24",
            "severity": "info",
            "title": "Keamanan Klinis: Periksa Penglihatan Sebelum Disleksia",
            "message": "Pastikan kelainan tajam penglihatan / refraksi sudah diperiksa dokter mata terlebih dahulu sebelum menyimpulkan disleksia.",
        })

    if "PersistentToeWalkingCase" in inferred_classes and "F15" in signs:
        inferred_classes.add("SuspectedMuscularDystrophy")
        urgencies.add("Urgency_Urgent")
        recommended_professionals.add("PediatricNeurologist")
        triggered_rules.append("SWRL_R25_ToeWalking_Gowers_DMD")
        safety_alerts.append({
            "rule": "SWRL_R25",
            "severity": "urgent",
            "title": "Waspada Distrofi Otot (Jalan Jinjit + Gowers Sign)",
            "message": "Kombinasi jalan jinjit persisten dan kesulitan bangun dari lantai (Gowers sign) memerlukan evaluasi neurologi anak (cek CK serum) untuk menyingkirkan Distrofi Otot Duchenne.",
        })

    if "SuspectedLanguageDisorder" in inferred_classes and "S1" in signs:
        inferred_classes.add("NeedsHearingExclusionCase")
        recommended_assessments.add("Inst_BERA")
        triggered_rules.append("SWRL_R26_LanguageDisorder_HearingExclusion")

    if "F41" in signs:
        inferred_classes.add("SuspectedTreatableMetabolicCase")
        urgencies.add("Urgency_Urgent")
        recommended_assessments.add("Inst_NewbornScreening")
        recommended_professionals.add("GeneticEndocrinePediatrician")
        triggered_rules.append("SWRL_R27_Treatable_CongenitalHypothyroidism")
        safety_alerts.append({
            "rule": "SWRL_R27",
            "severity": "urgent",
            "title": "Waspada Hipotiroid Kongenital (Dapat Ditangani Dini)",
            "message": "Segera lakukan pemeriksaan skrining hormon tiroid (TSH/FT4 / SHK). Penanganan dini dengan levotiroksin dapat mencegah keterlambatan perkembangan permanen.",
        })

    if "F42" in signs:
        inferred_classes.add("SuspectedTreatableMetabolicCase")
        urgencies.add("Urgency_Urgent")
        recommended_assessments.add("Inst_NewbornScreening")
        recommended_professionals.add("GeneticEndocrinePediatrician")
        triggered_rules.append("SWRL_R28_Treatable_PKU")
        safety_alerts.append({
            "rule": "SWRL_R28",
            "severity": "urgent",
            "title": "Waspada Fenilketonuria / PKU (Dapat Ditangani Dini)",
            "message": "Bau urine/keringat apek khas memerlukan skrining metabolik segera agar diet khusus dapat melindungi perkembangan otak anak.",
        })

    # Default urgency bila belum ada aturan darurat/urgent/monitor yang memicu
    if not urgencies:
        urgencies.add("Urgency_Routine" if len(signs) >= 3 else "Urgency_Monitor")

    # Pilih tingkat urgensi tertinggi sebagai primary_urgency
    primary_urgency_ind = max(urgencies, key=lambda u: URGENCY_ORDER.get(u, 0))

    sorted_assessments = sorted(recommended_assessments)
    sorted_professionals = sorted(recommended_professionals)

    return {
        "inferred_classes": sorted(inferred_classes),
        "urgency_individuals": sorted(urgencies, key=lambda u: URGENCY_ORDER.get(u, 0), reverse=True),
        "primary_urgency": URGENCY_LABELS[primary_urgency_ind],
        "recommended_assessments": sorted_assessments,
        "recommended_assessments_detail": [
            {"id": a, "label": ASSESSMENT_LABELS_ID.get(a, a)} for a in sorted_assessments
        ],
        "recommended_professionals": sorted_professionals,
        "recommended_professionals_detail": [
            {"id": p, "label": PROFESSIONAL_LABELS_ID.get(p, p)} for p in sorted_professionals
        ],
        "inferred_risk_factors": sorted(inferred_risk_factors),
        "effective_risk_factors": sorted(rfs),
        "needs_multidisciplinary": needs_multidisciplinary,
        "safety_alerts": safety_alerts,
        "triggered_rules": sorted(set(triggered_rules)),
    }
