# Presentasi Proyek — LangkahDini (Sistem Skrining & Edukasi ABK Berbasis Semantic Web)

**Live Web:** https://langkah-dini.vercel.app/

---

## 0. Pendahuluan (*Introduction*)

**LangkahDini** adalah sistem skrining awal dan edukasi tumbuh kembang Anak Berkebutuhan Khusus (ABK) berbasis **Semantic Web (Ontologi OWL 2 DL)** yang dirancang sebagai **pendamping pra-konsultasi bagi orang tua** (bukan pengganti diagnosis klinis dokter).

- **Masalah yang Diselesaikan:** Orang tua sering bingung membedakan tanda keterlambatan tumbuh kembang yang wajar dengan tanda bahaya (*red flags*), tidak tahu istilah medisnya, dan tidak tahu harus berkonsultasi ke profesional mana terlebih dahulu.
- **Solusi Berbasis Ontologi:** LangkahDini memodelkan **85 kondisi disabilitas** beserta **172 ciri perkembangan**, faktor risiko, instrumen skrining, terapi, dan alur rujukan berjenjang ke dalam graf pengetahuan terstandar (**DOID, HPO, WHO ICF**), sehingga sistem dapat melakukan penalaran klinis otomatis (triase 4 level dan *rule-out* keamanan diagnosis) sebelum orang tua menemui dokter.

---

## 1. ONTOLOGY — Ekspresivitas $\mathcal{SROIQ}(D)$

### A. Statistik Ontologi (`ABK_Ontology.owl` & `ABK_Ontology.ttl`)
- **Total Axioms:** `7.680` | **Logical Axioms:** `3.791` | **SubClassOf Axioms:** `2.671`
- **Classes:** `639` (120 kondisi disabilitas, 85 kondisi klinis lengkap dengan 11–15 ciri unik)
- **NamedIndividuals:** `256` (172 ciri `Sign_*`, 17 `RF_*`, 13 `Inst_*`, 19 kasus uji `Child_001`–`Child_019`)
- **ObjectProperties:** `43` | **DataProperties:** `16` | **AnnotationProperties:** `23`

### B. Bukti Ekspresivitas $\mathcal{SROIQ}(D)$ di Ontologi
| Huruf | Arti Logika DL | Bukti Nyata di `ABK_Ontology` |
| --- | --- | --- |
| **$\mathcal{S}$** | $\mathcal{ALC}$ (logika dasar kelas, $\exists R.C$, `DisjointClasses`) + *Transitive Role* | Pembatasan `owl:someValuesFrom` (mis. `:treatedBy someValuesFrom :SpeechTherapy`), **8 `DisjointClasses`**, dan `:canReachViaReferral a owl:TransitiveProperty`. |
| **$\mathcal{R}$** | *Role Hierarchy*, *Role Chain*, & *Disjoint Properties* | **6 `SubObjectPropertyOf`** (mis. `:refersTo rdfs:subPropertyOf :canReachViaReferral`) dan **1 `DisjointObjectProperties`**. |
| **$\mathcal{O}$** | *Nominals* (`owl:hasValue` & `owl:oneOf`) | `owl:hasValue` pada `:Sign_F4`, `:Urgency_Emergency`, `:Sex_Female`, serta `owl:oneOf` pada `:Sex` dan `:UrgencyLevel`. |
| **$\mathcal{I}$** | *Inverse Properties* (`owl:inverseOf`) | **10 `InverseObjectProperties`** (tercatat pada Ontology Metrics Protégé). |
| **$\mathcal{Q}$** | *Qualified Cardinality* | Pembatasan jumlah minimal gejala pada `MultiSignCase` (minimal `3` `:hasObservedSign` bertipe `:Sign`). |
| **$(D)$** | *Datatype Properties* (`xsd:integer`, `xsd:boolean`, `xsd:dateTime`) | **16 `DataProperty`**: `:patientAgeMonths`, `:gestationalAgeWeeks`, `:isRedFlag`, `:recordedAt`, `:onsetAgeMonths`. |

---

## 2. TASK & COMPETENCY QUESTIONS (Beserta Bukti Sistem & Lokasi di Web)

| No | Task | Competency Question | Bukti di Ontologi / SWRL / SPARQL | Lokasi Tampilan di Web |
| --- | --- | --- | --- | --- |
| 1 | **Red Flag Detection** | *"Apakah ada tanda yang butuh rujukan segera?"* | `:isRedFlag "true"` + `SWRL_R01`–`R09` + `06_triage_urgency_and_safety.rq` | **Skrining (`basics.html`)**: Halaman 1 *"Cek Cepat Tanda Penting"* + badge merah `Tanda Penting`; **Hasil (`results.html`)**: kotak *Peringatan Keamanan Klinis*. |
| 2 | **Domain Classification** | *"Keluhan ini masuk domain perkembangan apa?"* | 5 subkelas `:Sign` + `01_list_all_signs.rq` | **Skrining (`basics.html`)**: 5 kartu pilihan bidang (*Bicara & Bahasa*, *Sensori*, *Motorik*, *Belajar*, *Perilaku*). |
| 3 | **Condition Matching** | *"Kondisi apa yang cocok dengan gejala yang teramati?"* | `:hasCoreSign` & `:hasSupportingSign` + `02_diagnose_by_signs_scoring.rq` | **Hasil (`results.html`)**: daftar kartu *Kemungkinan Kondisi Terkait* lengkap dengan persentase kecocokan. |
| 4 | **Differential Awareness** | *"Kondisi apa lagi yang mirip, dan bagaimana membedakannya?"* | `:hasDifferentialDiagnosis` + `SWRL_R17`, `R23`, `R24`, `R26` + `05_*.rq` | **Hasil (`results.html`)**: *Peringatan Rule-Out* (mis. cek BERA/EEG dulu) & **Detail Kondisi (`condition.html`)**: bagian *Diagnosis Banding*. |
| 5 | **Assessment Recommendation** | *"Asesmen atau pemeriksaan apa yang relevan?"* | `:screenedBy`, `:diagnosedBy`, `:recommendsAssessment` + `04_*.rq` | **Hasil (`results.html`)**: bagian *Rekomendasi Pemeriksaan / Asesmen* & **Detail Kondisi (`condition.html`)**: kartu *Instrumen Skrining & Diagnosis*. |
| 6 | **Professional Referral Path** | *"Profesional mana dulu, dan siapa merujuk ke siapa?"* | `:handledBy` & `:refersTo+` + `08_referral_pathway.rq` | **Hasil (`results.html`)**: bagian *Profesional & Alur Rujukan* & **Detail Kondisi (`condition.html`)**: kartu *Dokter & Profesional Terkait*. |
| 7 | **Therapy Suggestion** | *"Terapi apa yang mungkin relevan?"* | `:treatedBy`, `:managedBy`, `:usesAssistiveTech` + `04_*.rq` | **Detail Kondisi (`condition.html`)**: kartu *Manajemen Medis*, *Terapi*, *Dukungan Pendidikan*, & *Alat Bantu*. |
| 8 | **Knowledge Navigation** | *"Saya harus membaca informasi apa selanjutnya?"* | `skos:definition` + `03_condition_full_profile.rq` | **Pustaka (`library.html`)**: daftar kondisi A–Z; **Detail (`condition.html`)**: gambar + keterangan + kartu sub-kondisi + tautan DOID/HPO/ICF. |
| 9 | **Comorbidity Awareness** | *"Apa yang sering menyertai kondisi ini?"* | `:hasComorbidity`, `:hasSecondaryCondition` + `05_*.rq` | **Detail Kondisi (`condition.html`)**: bagian *Komorbiditas / Kondisi Penyerta*. |
| 10 | **Legal Rights Lookup** | *"Hak dan kategori disabilitas anak saya apa?"* | `:hasLegalCategory` (UU No. 8/2016) + `03_*.rq` | **Detail Kondisi (`condition.html`)**: badge biru `UU 8/2016: ...` di bagian atas judul kondisi. |
| 11 | **Urgency Scoring** | *"Seberapa mendesak kondisi ini?"* | 4 Level (`Emergency`, `Urgent`, `Routine`, `Monitor`) + `SWRL_R01`–`R28` | **Hasil (`results.html`)**: *Banner Triase Utama* di paling atas halaman hasil (warna merah/oranye/biru/hijau). |
| 12 | **Developmental Impact** | *"Apa dampak jangka panjangnya?"* | `:hasDevelopmentalImpact` & `:affectsDomain` + `04_*.rq` | **Detail Kondisi (`condition.html`)**: kartu *Domain Perkembangan yang Terdampak*. |
| 13 | **Age & Milestone Filtering** | *"Pertanyaan dan interpretasi apa yang sesuai usia anak?"* | `:milestoneMaxAgeMonths` + `SWRL_R11`–`R16` | **Profil (`profile.html`)** → **Skrining (`basics.html`)**: pertanyaan otomatis disaring sesuai usia anak (misal bayi tidak ditanya soal membaca). |
| 14 | **Risk Factor & Sex Context** | *"Apakah riwayat lahir atau jenis kelamin memengaruhi risiko?"* | `:childHasRiskFactor`, `:hasSex` + `SWRL_R18`–`R21`, `R29` + `07_*.rq` | **Profil (`profile.html`)**: tombol jenis kelamin, lahir prematur, & chip *Faktor Risiko*; **Hasil (`results.html`)**: boost skor faktor risiko. |
| 15 | **Unobserved Sign Follow-up** | *"Gejala inti apa lagi yang belum dilaporkan?"* | `FILTER NOT EXISTS` di `10_negation_as_failure_check.rq` | **Hasil (`results.html`)**: bagian *Pertanyaan Lanjutan untuk Didiskusikan dengan Dokter* (gejala inti yang belum dipilih). |

---

## 3. REASONER (OWL 2 DL)

- **45 `EquivalentClasses`:** Mengklasifikasikan kasus anak (`:ChildCase`) secara otomatis oleh *reasoner* (HermiT / Pellet) menjadi `EmergencyCase`, `UrgentCase`, `DelayedWalkingCase`, `DelayedSpeechCase`, `PersistentToeWalkingCase`, `HighRiskInfantCase`, serta 30+ kelas dugaan kondisi (`SuspectedASD`, `SuspectedADHD`, `SuspectedDyslexia`, dll.).
- **8 `DisjointClasses`:** Menjaga konsistensi logika agar tidak ada kontradiksi (misal `Sex_Male` terpisah dari `Sex_Female`, dan 4 tingkat urgensi saling eksklusif).
- **19 Kasus Uji (`Child_001`–`Child_019`):** Tersedia di dalam ontologi untuk memverifikasi hasil inferensi *reasoner*.

---

## 4. SWRL (`DLSafeRule` — 30 Aturan Klinis)

Seluruh aturan menggunakan `swrl:Imp` / `DLSafeRule` dengan *built-in* W3C (`swrlb:greaterThan`, `swrlb:lessThan`, `swrlb:subtract`):
- **Triase Darurat & Segera (`SWRL_R01`–`R09`):** Kejang (`F4`/`F37`) → `Emergency` + `EEG`; peningkatan TIK (`F27`), *self-harm* (`P28`), halusinasi (`P38`) → `Emergency`; regresi (`K6`), jalan jinjit ≥24 bln (`F8`), *clubfoot* (`F19`) → `Urgent`.
- **Evaluasi Usia, Durasi, & Setting (`SWRL_R10`–`R16`):** ≥3 gejala → tinjauan multidisiplin; belum jalan ≥18 bln (`F7`) → `Urgent`; bicara terlambat ≥24 bln (`K1`) → `BERA`; disleksia <6 th → `MonitorOnlyCase`; ADHD <2 setting → `NeedsMoreObservationCase`; usia 16–30 bln (`K1`+`K3`) → `M-CHAT-R/F`.
- **Faktor Risiko, Jenis Kelamin, & *Rule-Out* Keamanan (`SWRL_R17`–`R30`):**
  - *Rule-out* tuli (`BERA`) sebelum label ASD/bahasa (`R17`, `R26`).
  - *Rule-out* epilepsi absans (`EEG`) pada sulit fokus + melamun kosong (`R23`).
  - *Rule-out* gangguan penglihatan pada dugaan disleksia (`R24`).
  - *Rule-out* DMD pada jalan jinjit + *Gowers sign* (`R25`).
  - Skrining metabolik segera pada hipotiroid kongenital (`R27`) & PKU (`R28`).
  - Otomatisasi `gestationalAgeWeeks < 37` → `RF_Prematurity` (`R29`) & validasi `onsetAgeMonths <= patientAgeMonths` (`R30`).

---

## 5. SPARQL 1.1 (10 Query Tervalidasi di `sparql/`)

1. `01_list_all_signs.rq` — Daftar 172 ciri per 5 kategori domain.
2. `02_diagnose_by_signs_scoring.rq` — Skor kecocokan gejala terhadap 85 kondisi.
3. `03_condition_full_profile.rq` — Profil lengkap kondisi (definisi, DOID/HPO/ICF, *golden period*).
4. `04_condition_care_pathway.rq` — Alur penanganan (`rdfs:subClassOf*`).
5. `05_differential_diagnosis_and_comorbidity.rq` — Diagnosis banding & komorbiditas.
6. `06_triage_urgency_and_safety.rq` — Triase 4 level & *red flags*.
7. `07_risk_factor_filter.rq` — Pemetaan faktor risiko (`RF_*`) ke kondisi.
8. `08_referral_pathway.rq` — Jalur rujukan berjenjang (`refersTo+`).
9. `09_child_cases_audit.rq` — Audit 19 kasus uji (`Child_001`–`Child_019`).
10. `10_negation_as_failure_check.rq` — Cek gejala inti yang belum dilaporkan (`FILTER NOT EXISTS`).
- **SPARQL Update (`INSERT DATA`):** Menyimpan hasil skrining web baru sebagai individu `:ChildCase` permanen.

---

## 6. REFERENSI

- **Standar Ontologi Terbuka (98 Tautan di `.ttl`):** **DOID** (*Human Disease Ontology*, 40 tautan), **HPO** (*Human Phenotype Ontology* via EBI OLS4, 45 tautan), dan **WHO ICF** (13 tautan).
- **Kedokteran & Tumbuh Kembang Anak:** **DSM-5-TR** (APA, 2022), **ICD-11** (WHO, 2022), **Nelson Textbook of Pediatrics** (Kliegman et al., 2020), **Pedoman SDIDTK & Buku KIA/KPSP** (Kemenkes RI, 2022), serta **Rekomendasi/Konsensus IDAI**.
- **Pendidikan Luar Biasa (PLB) & Regulasi:** **Hallahan, Kauffman, & Pullen** (*Exceptional Learners*, 2019), **IDEA** (*13 Disability Categories*), **Permendikbudristek** tentang Pendidikan Inklusif, serta **UU No. 8 Tahun 2016** tentang Penyandang Disabilitas.
