# LangkahDini — Skrining & Edukasi Tumbuh Kembang Anak (ABK)

**Live Web:** https://langkah-dini.vercel.app/

**LangkahDini** adalah aplikasi web berbasis **Semantic Web / Ontologi OWL 2 DL ($\mathcal{SROIQ}(D)$)** untuk membantu orang tua melakukan skrining awal tumbuh kembang anak, memahami kemungkinan kondisi disabilitas, mengetahui tingkat urgensi, serta menyiapkan catatan terstruktur sebelum berkonsultasi dengan dokter atau tenaga profesional.

> **Disclaimer Medis:** Aplikasi ini bersifat edukatif dan persiapan pra-konsultasi — **bukan pengganti diagnosis klinis dokter.**

---

## Fitur Utama

1. **Skrining 2-Tahap Ramah Orang Tua (`profile.html` → `basics.html` → `results.html`):**
   - Pertanyaan otomatis disesuaikan dengan **usia anak** (menggunakan `milestoneMaxAgeMonths` dari ontologi).
   - 3 pilihan jawaban (*Ya, Jelas* / *Kadang, Ragu* / *Tidak*) dengan bobot skor berbeda.
   - Hasil analisis dilengkapi **Triase 4 Level** (*Emergency*, *Urgent*, *Routine*, *Monitor*), peringatan *rule-out* klinis, diagnosis banding, alur rujukan, dan mode cetak PDF.
2. **Pustaka Kondisi (`library.html` & `condition.html`):**
   - Daftar **85 kondisi klinis lengkap** (terurut A–Z) beserta pencarian, filter kategori, dan gambar ilustrasi + keterangan untuk seluruh 85 kondisi.
   - Tampilan khusus untuk **kelas induk / kategori pengelompokan** yang menampilkan kartu sub-kondisi di bawahnya.
   - Tautan langsung ke standar medis internasional (**DOID**, **HPO**, **WHO ICF**).
3. **Riwayat Ontologi & Ekspor `.ttl` (`history.html`):**
   - Menyimpan hasil skrining sebagai individu baru `:ChildCase` ke Apache Jena Fuseki (`SPARQL INSERT DATA`) atau file `.ttl` lokal, dan dapat diunduh untuk dibuka di Protégé.

---

## Task & Competency Questions yang Diselesaikan

| Task | Competency Question |
| --- | --- |
| **Red Flag Detection** | *"Apakah ada tanda yang butuh rujukan segera?"* |
| **Domain Classification** | *"Keluhan ini masuk domain perkembangan apa?"* |
| **Condition Matching** | *"Kondisi apa yang cocok dengan gejala yang teramati?"* |
| **Differential Awareness** | *"Kondisi apa lagi yang mirip, dan bagaimana membedakannya?"* |
| **Assessment Recommendation** | *"Asesmen atau pemeriksaan apa yang relevan?"* |
| **Professional Referral Path** | *"Profesional mana dulu, dan siapa merujuk ke siapa?"* |
| **Therapy Suggestion** | *"Terapi apa yang mungkin relevan?"* |
| **Knowledge Navigation** | *"Saya harus membaca informasi apa selanjutnya?"* |
| **Comorbidity Awareness** | *"Apa yang sering menyertai kondisi ini?"* |
| **Legal Rights Lookup** | *"Hak dan kategori disabilitas anak saya apa (UU No. 8/2016)?"* |
| **Urgency Scoring** | *"Seberapa mendesak kondisi ini (Emergency / Urgent / Routine / Monitor)?"* |
| **Developmental Impact** | *"Apa dampak jangka panjangnya terhadap perkembangan anak?"* |
| **Age & Milestone Filtering** | *"Pertanyaan dan interpretasi apa yang sesuai dengan usia anak saat ini?"* |
| **Risk Factor & Sex Context** | *"Apakah riwayat lahir (prematur/TORCH) atau jenis kelamin memengaruhi risiko kondisi?"* |
| **Unobserved Sign Follow-up** | *"Gejala inti apa lagi yang belum dilaporkan tetapi perlu diperhatikan?"* |

---

## Ringkasan Ontologi & Penalaran (`ABK_Ontology`)

Detail lengkap statistik, daftar 30 aturan SWRL, dan 10 query SPARQL tersedia di [`LAPORAN_ONTOLOGI_ABK.md`](LAPORAN_ONTOLOGI_ABK.md).

| Komponen | Jumlah |
| --- | ---: |
| **Total Axioms** | **7.680** |
| **Logical Axioms** | **3.791** |
| **SubClassOf Axioms** | **2.671** |
| **Classes (`owl:Class`)** | **639** |
| **NamedIndividuals** | **256** |
| **Ciri/Gejala (`Sign_*`)** | **172** (5 domain: `K`, `S`, `F`, `B`, `P`) |
| **Kondisi Klinis Lengkap** | **85** (masing-masing 11–15 ciri unik) |
| **EquivalentClasses (OWL 2 DL)** | **45** |
| **DisjointClasses** | **8** |
| **Aturan SWRL (`DLSafeRule`)** | **30** (`SWRL_R01`–`SWRL_R30`) |
| **Query SPARQL 1.1 (`sparql/*.rq`)** | **10** |
| **Tautan Standar Eksternal** | **98** (40 DOID, 45 HPO, 13 WHO ICF) |

---

## Struktur Proyek

```text
semantic-web-disability/
├── app.py                      # Backend FastAPI + static serving + Cache-Control
├── logic/
│   ├── fuseki_client.py        # Client Fuseki SPARQL + fallback index rdflib in-memory
│   └── clinical_rules.py       # Evaluasi 30 aturan klinis SWRL & triase 4 level
├── ontology/
│   ├── ABK_Ontology.owl        # Ontologi OWL/XML (Protégé)
│   └── ABK_Ontology.ttl        # Ontologi Turtle (Fuseki & rdflib)
├── sparql/                     # 10 query SPARQL 1.1 (.rq) & FUSEKI_GUIDE.md
├── frontend/                   # Halaman HTML (index, profile, basics, results, library, condition, history)
├── static/
│   ├── styles.css              # Gaya dasar bersama
│   ├── css/                    # CSS per bagian (beranda, skrining, pustaka, riwayat)
│   └── js/                     # Logika frontend & CONDITION_IMAGES
├── LAPORAN_ONTOLOGI_ABK.md     # Laporan detail ontologi, SWRL, SPARQL, & referensi
├── vercel.json                 # Konfigurasi deployment all-in-one Vercel
└── requirements.txt            # Dependensi Python
```

---

## Menjalankan Secara Lokal

1. Pastikan Python 3.10+ terpasang, lalu instal dependensi:
   ```powershell
   pip install -r requirements.txt
   ```
2. Jalankan server FastAPI:
   ```powershell
   python -m uvicorn app:app --reload --port 8000
   ```
3. Buka di browser: `http://localhost:8000`
   - *(Opsional)* Jika ingin memakai **Apache Jena Fuseki** lokal, jalankan Fuseki di port `3030` dengan dataset `abk` dan muat `ontology/ABK_Ontology.ttl`. Jika Fuseki tidak aktif, backend otomatis memakai mode lokal `rdflib` in-memory.

---

## Deployment (Vercel)

Proyek ini sudah siap di-deploy ke **Vercel** melalui `vercel.json` (`@vercel/python` untuk FastAPI + file statis `frontend/` & `static/` + `ontology/ABK_Ontology.ttl`) dan sudah terintegrasi dengan **Vercel Web Analytics**.

---

## Sumber & Referensi Utama

- **Standar Ontologi:** DOID (*Human Disease Ontology*), HPO (*Human Phenotype Ontology* via EBI OLS4), WHO ICF.
- **Kedokteran:** DSM-5-TR (APA), ICD-11 (WHO), *Nelson Textbook of Pediatrics*, Pedoman SDIDTK & Buku KIA/KPSP (Kemenkes RI), IDAI.
- **Pendidikan Luar Biasa & Regulasi:** Hallahan, Kauffman, & Pullen (*Exceptional Learners*), IDEA, Permendikbudristek Pendidikan Inklusif, UU No. 8 Tahun 2016 tentang Penyandang Disabilitas.
