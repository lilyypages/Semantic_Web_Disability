# Panduan Tahap 3: Database RDF (Apache Jena Fuseki) & SPARQL

Tahap ini menghubungkan ontologi ABK ke **Apache Jena Fuseki** sebagai *triplestore* (database graf semantik) yang siap diakses lewat Web UI maupun HTTP SPARQL endpoint oleh FastAPI pada Tahap 4.

---

## 1. File Ontologi untuk Fuseki
Apache Jena Fuseki membaca format **Turtle (`.ttl`)** atau **RDF/XML**, bukan OWL/XML. File Turtle sudah disiapkan di:
- `ontology/ABK_Ontology.ttl` (7.635 baris, valid W3C RDF 1.1 Turtle — hasil konversi penuh dari `ontology/ABK_Ontology.owl` termasuk 172 `Sign`, 85 kondisi ≥11 ciri, 121 `skos:definition`, 98 link DOID/HPO/WHO-ICF, 45 `EquivalentClasses`, 30 SWRL `swrl:Imp`, dan 19 `ChildCase`).

> **Tips Penting (Materialized Reasoning):**
> Jika ingin hasil inferensi **Pellet + 30 aturan SWRL** pada `Child_001`–`Child_019` (seperti `hasUrgency`, `needsMultidisciplinaryReview`, `Suspected*`, `HighRiskInfantCase`) ikut tersimpan permanen di Fuseki tanpa menjalankan reasoner berat di Fuseki:
> 1. Buka `ontology/ABK_Ontology.owl` di **Protégé 5.x**.
> 2. Jalankan **Reasoner → Pellet / Openllet → Start reasoner**.
> 3. Pilih **File → Export inferred axioms as ontology...** → centang *Class assertions*, *Object property assertions*, *Data property assertions*, *SubClasses* → simpan sebagai **Turtle Syntax** (`ontology/ABK_Ontology_inferred.ttl`).
> 4. Unggah `ABK_Ontology_inferred.ttl` (atau `ABK_Ontology.ttl`) ke Fuseki.

---

## 2. Menjalankan Apache Jena Fuseki (Windows)

Prasyarat: **Java JDK 17/21** (sudah terpasang di komputer ini: Temurin OpenJDK 21).

1. Unduh **Apache Jena Fuseki** (zip) dari https://jena.apache.org/download/ lalu ekstrak (misalnya ke `C:\tools\apache-jena-fuseki`).
2. Jalankan Fuseki server di PowerShell:
   ```powershell
   cd C:\tools\apache-jena-fuseki
   .\fuseki-server.bat
   ```
3. Buka browser ke **`http://localhost:3030`**.
4. Klik **manage → new dataset**:
   - **Dataset name:** `abk`
   - **Dataset type:** `Persistent (TDB2)`
   - Klik **create dataset**.
5. Klik **add data** pada dataset `abk`:
   - Pilih file `ontology/ABK_Ontology.ttl` (atau `ABK_Ontology_inferred.ttl`) → klik **upload all**.
6. Endpoint SPARQL siap digunakan:
   - **Query Endpoint (GET/POST):** `http://localhost:3030/abk/sparql`
   - **Update Endpoint (POST):** `http://localhost:3030/abk/update`
   - **Graph Store Protocol:** `http://localhost:3030/abk/data`

---

## 3. Daftar 10 Query SPARQL Siap Pakai (`sparql/`)

Semua file `.rq` di folder `sparql/` bisa langsung disalin ke tab **query** di Fuseki Web UI (`http://localhost:3030/#/dataset/abk/query`):

| No | File Query | Fungsi Utama |
| :-: | :--- | :--- |
| 01 | `01_list_all_signs.rq` | Mengambil seluruh **172 gejala (`Sign`)** per kategori (Komunikasi, Sensorik, Motorik, Kognitif, Perilaku) lengkap dengan kode, definisi, red flag, batas milestone, urgensi, dan kode HPO. |
| 02 | `02_diagnose_by_signs_scoring.rq` | **Mesin Skrining & Skor Kecocokan (≥10 ciri):** menghitung `matchedCore`, `matchedSupp`, `totalMatched / totalSigns`, persentase (`matchPercent`), skor berbobot (`Core×2 + Supp×1`), dan kategori (*Tinggi / Sedang / Rendah*). Default contoh uji: **7 ciri Tourette Syndrome**. |
| 03 | `03_condition_full_profile.rq` | Profil lengkap 1 kondisi untuk halaman edukasi orang tua: nama Indonesia/Inggris, `skos:definition`, urgensi, `evidenceLevel`, `goldenPeriodNote`, ragam UU 8/2016, kode & link OLS4 (**DOID / HPO / WHO ICF**), serta daftar gejala inti & pendukung. |
| 04 | `04_condition_care_pathway.rq` | Alur penanganan lengkap dengan pewarisan `rdfs:subClassOf*`: skrining, diagnosis, dokter/profesional, manajemen, terapi, dukungan pendidikan, alat bantu, domain terdampak, faktor risiko, dan tantangan. |
| 05 | `05_differential_diagnosis_and_comorbidity.rq` | Menampilkan **Diagnosis Banding** (`hasDifferentialDiagnosis`) + **Komorbiditas langsung & sekunder** (termasuk *property chain* `hasDevelopmentalImpact → hasSecondaryCondition`). |
| 06 | `06_triage_urgency_and_safety.rq` | Triase urgensi 4 level (`Emergency / Urgent / Routine / Monitor`), status red flag, dan evaluasi **melampaui batas usia milestone** berdasarkan usia anak (`?ageMonths`). |
| 07 | `07_risk_factor_filter.rq` | Menelusuri kondisi yang berkaitan dengan faktor risiko anak (Prematur, BBLR, Asfiksia, TORCH/Rubella, dll.) beserta rekomendasi skrining dini & periode emas. |
| 08 | `08_referral_pathway.rq` | Menelusuri jalur rujukan berjenjang (`refersTo`) dari faskes primer (Posyandu/Bidan/Dokter Anak) ke dokter spesialis dan terapis. |
| 09 | `09_child_cases_audit.rq` | Mengaudit seluruh 19 kasus uji (`Child_001`–`Child_019`) termasuk sex, usia, onset, durasi, gestasi, gejala, faktor risiko, dan urgensi hasil inferensi. |
| 10 | `10_negation_as_failure_check.rq` | Demonstrasi **Closed-World / Negation-as-Failure (`FILTER NOT EXISTS`)**: mencari kasus gangguan dengar tanpa gangguan penglihatan (`Sign_S2`), plus template query gejala yang **belum muncul** untuk *follow-up questions* di frontend. |

---

## 4. Contoh Uji Endpoint Fuseki via `curl` (Persiapan Tahap 4 FastAPI)

```powershell
curl.exe -X POST "http://localhost:3030/abk/sparql" `
  -H "Accept: application/sparql-results+json" `
  --data-urlencode "query@sparql/02_diagnose_by_signs_scoring.rq"
```

Di Tahap 4 (**FastAPI**), backend cukup mengirim query SPARQL terparameterisasi ke `http://localhost:3030/abk/sparql` (misalnya menggunakan `httpx` atau `SPARQLWrapper`) dan menggabungkannya dengan aturan *clinical safety* + *triage* sebelum mengembalikan JSON ke frontend!
