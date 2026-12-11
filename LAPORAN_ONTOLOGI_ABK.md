# Laporan Lengkap Ontologi & Basis Pengetahuan — **LangkahDini**

> [!NOTE]
> Dokumen ini merangkum struktur keseluruhan **Ontologi Anak Berkebutuhan Khusus (ABK) v0.3** (`ontology/ABK_Ontology.owl` & `ontology/ABK_Ontology.ttl`) setelah penggabungan 11 kelas medis/risiko dari `ontology_v2`, beserta lapisan penalaran **OWL 2 DL**, **30 aturan SWRL**, **10 query SPARQL 1.1**, dan **daftar referensi**.

---

## 1. Ringkasan Statistik Keseluruhan (*Overalls*)

| Komponen Ontologi | Jumlah | Keterangan |
| --- | ---: | --- |
| **Total Classes (`owl:Class`)** | **639** | Termasuk 120 kondisi disabilitas, 5 domain gejala, faktor risiko (+11 kelas baru dari v2), instrumen, profesional, terapi, dll. |
| **Total NamedIndividuals** | **256** | Mencakup 172 ciri (`Sign_*`), 17 faktor risiko (`RF_*`), 13 instrumen (`Inst_*`), 19 kasus uji (`Child_001`–`Child_019`), dll. |
| **ObjectProperties** | **43** | Relasi semantik seperti `:hasCoreSign`, `:hasSupportingSign`, `:hasUrgency`, `:hasRiskFactor`, `:refersTo`, `:hasDifferentialDiagnosis`. |
| **DataProperties** | **16** | Properti numerik/teks seperti `:signCode`, `:patientAgeMonths`, `:onsetAgeMonths`, `:gestationalAgeWeeks`, `:isRedFlag`. |
| **Ciri/Gejala (`Sign_*`)** | **172** | Terbagi 5 domain: `K1–K30` (Komunikasi), `S1–S26` (Sensorik), `F1–F44` (Motorik/Fisik), `B1–B30` (Kognitif/Belajar), `P1–P42` (Perilaku/Sosio-Emosional). |
| **Kondisi Klinis Utama** | **85** | Masing-masing memiliki **11–15 ciri unik** (`hasCoreSign` + `hasSupportingSign`, 0 tumpang tindih). |
| **Tautan Standar Eksternal** | **98** | **40 DOID**, **45 HPO** (EBI OLS4), dan **13 WHO ICF** (`oboInOwl:hasDbXref` & `rdfs:seeAlso`). |
| **EquivalentClasses (OWL 2 DL)** | **45** | Definisi kelas otomatis untuk inferensi *reasoner* (HermiT / Pellet). |
| **DisjointClasses** | **8** | Pembatasan logika klinis yang saling eksklusif (mis. `Sex_Male` vs `Sex_Female`). |
| **Aturan SWRL (`DLSafeRule`)** | **30** | `SWRL_R01`–`SWRL_R30` untuk triase 4 level, *rule-out* klinis, dan validasi temporal/jenis kelamin. |
| **Query SPARQL 1.1 (`sparql/*.rq`)** | **10** | Query tervalidasi untuk Apache Jena Fuseki & FastAPI. |

---

## 2. Lapisan Penalaran (*Reasoning*): OWL 2 DL

### A. 45 `EquivalentClasses` (Klasifikasi Otomatis)
Digunakan oleh *DL Reasoner* (seperti HermiT / Pellet di Protégé) untuk mengklasifikasikan individu `:ChildCase` secara otomatis berdasarkan fakta yang teramati:
- **Triase & Kasus Khusus:** `EmergencyCase`, `UrgentCase`, `DelayedWalkingCase`, `DelayedSpeechCase`, `PersistentToeWalkingCase`, `HighRiskInfantCase`, `NeedsHearingExclusionCase`, `StrongSignProfileCondition`.
- **Dugaan Kondisi Klinis (`Suspected*`):** `SuspectedASD`, `SuspectedADHD`, `SuspectedADHDInattentive`, `SuspectedDyslexia`, `SuspectedDyscalculia`, `SuspectedDysgraphia`, `SuspectedLanguageDisorder`, `SuspectedSpeechSoundDisorder`, `SuspectedStuttering`, `SuspectedIntellectualDisability`, `SuspectedGlobalDevelopmentalDelay`, `SuspectedCerebralPalsy`, `SuspectedVisualImpairment`, `SuspectedHighRiskHearingLoss`, `SuspectedAnxietyDisorder`, `SuspectedOCD`, `SuspectedDepression`, `SuspectedOppositionalDefiantDisorder`, `SuspectedConductDisorder`, `SuspectedEatingDisorder`, `SuspectedTouretteSyndrome`, `SuspectedDownSyndrome`, `SuspectedClubfoot`, `SuspectedMuscularDystrophy`, `SuspectedTurnerSyndrome`, `SuspectedKlinefelterSyndrome`, `SuspectedRettSyndrome`, `SuspectedFASD`, dll.
- **Enumerasi Nilai:** `Sex` (`Sex_Male`, `Sex_Female`) dan `UrgencyLevel` (`Urgency_Emergency`, `Urgency_Urgent`, `Urgency_Routine`, `Urgency_Monitor`).

### B. 8 `DisjointClasses`
Menjaga konsistensi logika agar tidak ada kontradiksi klinis (misalnya `Sex_Male` tidak mungkin sekaligus `Sex_Female`, tingkat urgensi saling terpisah, dan kategori utama domain terpisah).

---

## 3. Daftar Lengkap 30 Aturan SWRL (`SWRL_R01`–`SWRL_R30`)

### A. Triase Gawat Darurat (*Emergency*) & Segera (*Urgent*)
- **`SWRL_R01_Emergency_Seizure`**: Kejang/kelojotan/hilang kesadaran (`Sign_F4`) → `Urgency_Emergency` + `Inst_EEG`.
- **`SWRL_R02_Emergency_UnprovokedSeizure`**: Kejang berulang tanpa demam (`Sign_F37`) → `Urgency_Emergency` + `Inst_EEG`.
- **`SWRL_R03_Emergency_IncreasedICP`**: Tanda peningkatan tekanan intrakranial (`Sign_F27`) → `Urgency_Emergency`.
- **`SWRL_R04_Emergency_SelfHarmSuicidality`**: Ide bunuh diri/self-harm berat (`Sign_P28`) → `Urgency_Emergency`.
- **`SWRL_R05_Emergency_Hallucination`**: Halusinasi akut (`Sign_P38`) → `Urgency_Emergency`.
- **`SWRL_R06_Urgent_Regression`**: Regresi kemampuan (`Sign_K6`) → `Urgency_Urgent`.
- **`SWRL_R07_Urgent_SevereWithdrawal`**: Penarikan diri drastis/gejala psikotik (`Sign_P7`) → `Urgency_Urgent`.
- **`SWRL_R08_Urgent_PersistentToeWalking`**: Jalan jinjit persisten (`Sign_F8`) usia ≥24 bln → `PersistentToeWalkingCase` + `Urgency_Urgent`.
- **`SWRL_R09_Urgent_Clubfoot`**: Deformitas kaki *clubfoot*/CTEV (`Sign_F19`) → `Urgency_Urgent`.

### B. Evaluasi Usia, Durasi, & Konteks Lingkungan
- **`SWRL_R10_MultiSign_Multidisciplinary`**: Kasus dengan ≥3 tanda teramati → `needsMultidisciplinaryReview = true`.
- **`SWRL_R11_DelayedWalking_18m`**: Usia ≥18 bln belum berjalan (`Sign_F7`) → `DelayedWalkingCase` + `Urgency_Urgent`.
- **`SWRL_R12_DelayedSpeech_24m_6mDur`**: Usia ≥24 bln bicara terlambat (`Sign_K1`) durasi ≥6 bln → `DelayedSpeechCase` + `Inst_BERA`.
- **`SWRL_R13_ADHD_OnsetElapsed`**: Gejala `B5`+`B19`, onset <144 bln (12 th), selisih usia-onset ≥6 bln, ≥2 setting → `SuspectedADHDInattentive` + `Inst_Vanderbilt`.
- **`SWRL_R14_Dyslexia_UnderAge_MonitorOnly`**: Kesulitan membaca (`Sign_B1`) usia <72 bln (6 th) → `MonitorOnlyCase` + `Urgency_Monitor`.
- **`SWRL_R15_ADHD_SingleSetting_NeedsObservation`**: Tanda ADHD (`B5`+`P1`) baru di <2 setting → `NeedsMoreObservationCase` + `Urgency_Monitor`.
- **`SWRL_R16_ASD_MCHAT_AgeWindow`**: Usia 16–30 bln dengan `K1`+`K3` → rekomendasi `Inst_MCHATRF`.

### C. Faktor Risiko, Jenis Kelamin, & *Rule-Out* Keamanan Klinis
- **`SWRL_R17_ASD_HearingExclusion_BERA`**: `SuspectedASD` + tidak merespons suara (`Sign_S1`) → wajib `Inst_BERA` (singkirkan tuli dulu).
- **`SWRL_R18_TORCH_HighRiskHearingLoss`**: Riwayat TORCH + `Sign_S1` → `SuspectedHighRiskHearingLoss` + `Urgency_Urgent` + `Inst_BERA`.
- **`SWRL_R19_PerinatalRisk_MotorDelay`**: Faktor risiko perinatal + keterlambatan motorik (`Sign_F1`) → `HighRiskInfantCase` + `Urgency_Urgent` + `Inst_GMA`.
- **`SWRL_R20_SexFemale_TurnerSyndrome`**: `Sex_Female` + `F40` + `F35` → `SuspectedTurnerSyndrome` + `Inst_Karyotyping`.
- **`SWRL_R21_SexMale_KlinefelterSyndrome`**: `Sex_Male` + `F40` + `K1` + `B1` → `SuspectedKlinefelterSyndrome` + `Inst_Karyotyping`.
- **`SWRL_R22_Tourette_12m`**: Motor tic (`F28`) + vocal tic (`K15`) durasi ≥12 bln → `SuspectedTouretteSyndrome` + `Urgency_Routine` + `Inst_YGTSS`.
- **`SWRL_R23_ADHD_AbsenceSeizureExclusion`**: Sulit fokus (`B5`) + tatapan kosong (`F38`) → wajib `Inst_EEG` (singkirkan epilepsi absans).
- **`SWRL_R24_Dyslexia_VisionExclusion`**: `SuspectedDyslexia` + tanda penglihatan (`S2`) → wajib `Inst_VisualAcuity`.
- **`SWRL_R25_ToeWalking_Gowers_DMD`**: `PersistentToeWalkingCase` + Gowers sign (`F15`) → `SuspectedMuscularDystrophy` + `Urgency_Urgent`.
- **`SWRL_R26_LanguageDisorder_HearingExclusion`**: `SuspectedLanguageDisorder` + `S1` → wajib `Inst_BERA`.
- **`SWRL_R27_Treatable_CongenitalHypothyroidism`**: Tanda hipotiroid kongenital (`F41`) → `SuspectedTreatableMetabolicCase` + `Urgency_Urgent` + `Inst_NewbornScreening`.
- **`SWRL_R28_Treatable_PKU`**: Tanda metabolik PKU (`F42`) → `SuspectedTreatableMetabolicCase` + `Urgency_Urgent` + `Inst_NewbornScreening`.
- **`SWRL_R29_GestationalAge_AutoPrematurity`**: `gestationalAgeWeeks < 37` → otomatis menurunkan `:RF_Prematurity`.
- **`SWRL_R30_Validate_OnsetNotAfterAge`**: `onsetAgeMonths > patientAgeMonths` → `InvalidTemporalInputCase`.

---

## 4. Daftar 10 Query SPARQL 1.1 (`sparql/*.rq`)

1. **`01_list_all_signs.rq`** — Mengambil seluruh 172 ciri/gejala (`Sign`) dikelompokkan per 5 kategori domain untuk kuesioner skrining.
2. **`02_diagnose_by_signs_scoring.rq`** — Menghitung skor kecocokan gejala terhadap seluruh 85 kondisi klinis (rasio ciri inti & pendukung).
3. **`03_condition_full_profile.rq`** — Mengambil profil lengkap 1 kondisi (definisi orang tua, *golden period*, *evidence level*, kode DOID/HPO/ICF).
4. **`04_condition_care_pathway.rq`** — Mengambil alur penanganan lengkap per kondisi (pewarisan `rdfs:subClassOf*`: skrining, diagnosis, profesional, terapi, pendidikan, alat bantu).
5. **`05_differential_diagnosis_and_comorbidity.rq`** — Mengambil diagnosis banding (`hasDifferentialDiagnosis`) & komorbiditas (`hasComorbidity`).
6. **`06_triage_urgency_and_safety.rq`** — Evaluasi triase urgensi 4 level & gejala *red flag* / batas *milestone*.
7. **`07_risk_factor_filter.rq`** — Memetakan faktor risiko anak (`RF_*`) ke kondisi disabilitas terkait.
8. **`08_referral_pathway.rq`** — Menelusuri jalur rujukan profesional berjenjang (*property path* `refersTo+`) dari faskes primer ke spesialis.
9. **`09_child_cases_audit.rq`** — Audit seluruh 19 kasus uji (`Child_001`–`Child_019`) beserta hasil inferensinya.
10. **`10_negation_as_failure_check.rq`** — Pengecekan *Closed-World* menggunakan `FILTER NOT EXISTS` untuk mencari gejala inti yang belum dilaporkan.

---

## 5. Sumber & Referensi Terperinci (Buku, Pedoman Klinis, PLB, Regulasi, & Tautan Ontologi)

### A. Standar Ontologi & Terminologi Medis Terbuka (Tertanam di `.ttl` — 98 Tautan)
Setiap kondisi dan gejala utama di `ABK_Ontology.ttl` ditautkan langsung menggunakan `oboInOwl:hasDbXref` dan `rdfs:seeAlso`:
1. **Human Disease Ontology (DOID — 40 tautan kelas kondisi):**
   - Portal: `https://disease-ontology.org/` & EBI OLS4 (`https://www.ebi.ac.uk/ols4/ontologies/doid`)
   - Contoh pemetaan di ontologi: `:AutismSpectrumDisorder` (`DOID:0060041`), `:ADHD` (`DOID:1094`), `:DownSyndrome` (`DOID:14250`), `:CerebralPalsy` (`DOID:1969`), `:SpasticCP` (`DOID:0050669`), `:DyskineticCP` (`DOID:0050672`), `:TouretteSyndrome` (`DOID:11119`), `:Epilepsy` (`DOID:1826`).
2. **Human Phenotype Ontology (HPO — 45 tautan ciri/gejala):**
   - Portal: `https://hpo.jax.org/` & EBI OLS4 (`https://www.ebi.ac.uk/ols4/ontologies/hp`)
   - Contoh pemetaan di ontologi: `:Sign_K1` (*Delayed speech*, `HP:0000750`), `:Sign_K2` (*Dysarthria*, `HP:0001260`), `:Sign_K6` (*Developmental regression*, `HP:0002376`), `:Sign_K15` (*Vocal tics*, `HP:0100035`), `:Sign_S1` (*Hearing impairment*, `HP:0000365`), `:Sign_S2` (*Visual impairment*, `HP:0000505`).
3. **WHO ICF / ICF-CY (*International Classification of Functioning, Disability and Health* — 13 tautan):**
   - Portal: `https://icd.who.int/` & `https://www.who.int/standards/classifications/international-classification-of-functioning-disability-and-health`
   - Digunakan untuk memetakan dampak fungsional, aktivitas, dan partisipasi anak.

### B. Buku Teks & Pedoman Klinis Kedokteran
- **American Psychiatric Association (APA). (2022).** *Diagnostic and Statistical Manual of Mental Disorders* (5th ed., Text Revision; **DSM-5-TR**). — Acuan kriteria *Neurodevelopmental Disorders* (ASD, ADHD, *Specific Learning Disorder*: Disleksia/Diskalkulia/Disgrafia, *Communication Disorders*, *Developmental Coordination Disorder*, *Intellectual Disability*) & gangguan perilaku/emosi anak.
- **World Health Organization (WHO). (2022).** *International Classification of Diseases, 11th Revision (**ICD-11**)*. `https://icd.who.int/` — Acuan klasifikasi penyakit & kondisi disabilitas sensorik, fisik, neurologis, dan genetik.
- **Kliegman, R. M., St. Geme, J. W., Blum, N. J., et al. (2020).** *Nelson Textbook of Pediatrics* (21st ed.). Elsevier. — Acuan etiologi pediatrik, faktor risiko prenatal/perinatal (TORCH, prematuritas, BBLR, asfiksia/HIE, ikterus/kernikterus, IVH, PVL, ROP), serta *rule-out* diagnosis banding (DMD, hipotiroid kongenital, PKU, epilepsi absans).
- **Kementerian Kesehatan RI. (2022).** *Pedoman Pelaksanaan Stimulasi, Deteksi, dan Intervensi Dini Tumbuh Kembang Anak (**SDIDTK**) di Tingkat Pelayanan Kesehatan Dasar* & *Buku KIA / KPSP*. — Acuan *milestone* perkembangan anak Indonesia dan instrumen skrining primer (`Inst_KPSP`).
- **Ikatan Dokter Anak Indonesia (IDAI).** *Rekomendasi & Konsensus Tumbuh Kembang Pediatri Sosial* (`https://www.idai.or.id/`). — Acuan *red flags* keterlambatan bicara/motorik dan alur rujukan berjenjang (`refersTo`).

### C. Buku Teks & Referensi Pendidikan Luar Biasa (PLB / Pendidikan Khusus)
- **Hallahan, D. P., Kauffman, J. M., & Pullen, P. C. (2019).** *Exceptional Learners: An Introduction to Special Education* (14th ed.). Pearson. — Acuan klasifikasi anak berkebutuhan khusus (ABK), karakteristik belajar, dan strategi intervensi pendidikan.
- **U.S. Department of Education — IDEA (*Individuals with Disabilities Education Act*).** *13 Disability Categories*. — Acuan pengelompokan layanan pendidikan khusus dan akomodasi belajar (`hasEducationSupport`).
- **Permendikbudristek RI** tentang *Penyelenggaraan Pendidikan Inklusif* & *Layanan Pendidikan Khusus*. — Acuan Program Pembelajaran Individual (PPI/IEP) dan dukungan sekolah inklusi di Indonesia.

### D. Regulasi Nasional Disabilitas
- **Undang-Undang Republik Indonesia No. 8 Tahun 2016** tentang *Penyandang Disabilitas*. — Acuan pengelompokan 4 ragam disabilitas di Indonesia (Fisik, Intelektual, Mental, Sensorik, serta Ganda/Multi) yang dipetakan langsung melalui properti `:hasLegalCategory`.
