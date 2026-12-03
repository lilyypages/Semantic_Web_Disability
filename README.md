# Kindred Care — Sistem Skrining & Edukasi Disabilitas Anak Berbasis Semantic Web

> Pendamping pra-konsultasi dan basis pengetahuan disabilitas anak (ABK) berbasis **OWL 2 DL, SWRL Reasoning, Apache Jena Fuseki (SPARQL 1.1), dan FastAPI**. Dirancang untuk membantu orang tua memahami tanda tumbuh kembang anak, tingkat urgensi, diagnosis banding, dan langkah persiapan sebelum berkonsultasi dengan dokter profesional — **bukan pengganti diagnosis klinis**.

---

## Arsitektur 5 Tahap

| Tahap | Komponen | File Utama |
| :-: | :--- | :--- |
| **1** | **Ontologi (Protégé)** | `ontology/ABK_Ontology.owl` (`v0.3`) — 628+ kelas, **121/121 kondisi** dengan `skos:definition` ramah orang tua, **172 ciri (`Sign`)**, **85 kondisi klinis dengan 11–15 ciri**, `Sex`, `UrgencyLevel` (4 level), `childHasRiskFactor` (17 `RF_*`), `onsetAgeMonths`, `gestationalAgeWeeks`, serta **98 tautan KB eksternal terverifikasi (40 DOID, 45 HPO via EBI OLS4, 13 WHO ICF)**. |
| **2** | **Penalaran (Reasoning)** | **45 OWL 2 DL `EquivalentClasses`**, **30 aturan SWRL (`SWRL_R01`–`SWRL_R30`)** (triase 4 level, milestone usia/onset/durasi, keamanan diagnosis banding *rule-out*, auto-prematur `<37` minggu, validasi temporal), **35 pasangan `hasDifferentialDiagnosis`**, **8 `DisjointClasses`**, dan **19 kasus uji (`Child_001`–`Child_019`)**. Diuji di Protégé dengan **Pellet / Openllet**. |
| **3** | **Database & Query (Fuseki)** | `ontology/ABK_Ontology.ttl` (W3C RDF 1.1 Turtle) + **10 query SPARQL 1.1** siap pakai di folder `sparql/` + panduan `sparql/FUSEKI_GUIDE.md`. |
| **4** | **Backend API (FastAPI)** | `app.py`, `logic/fuseki_client.py`, `logic/clinical_rules.py` — 12 endpoint REST (`/docs` Swagger UI), skor kecocokan berbobot (*Ya* = penuh, *Kadang/Ragu* = `0.5×`, filter jenis kelamin, *risk factor boost*), penyimpanan riwayat `ChildCase` permanen ke Fuseki via **`SPARQL INSERT DATA`**, export `.ttl` terbaru untuk Protégé, dan fallback otomatis `rdflib`. |
| **5** | **Frontend & Deployment** | `frontend/*.html`, `static/styles.css` (`Source Sans 3` + Lucide Icons), `static/js/*.js` — kuesioner bertahap gaya MBTI (8 pertanyaan/halaman, tombol besar *Ya / Kadang / Tidak*), halaman cetak PDF untuk dokter, Pustaka Kondisi, Detail Kondisi, halaman Riwayat Ontologi, plus `Dockerfile`, `docker-compose.yml`, dan `DEPLOY.md`. |

---

## Cara Menjalankan Lokal

### 1. Jalankan Apache Jena Fuseki (Terminal 1)
```powershell
cd C:\tools\apache-jena-fuseki
.\fuseki-server.bat
```
Buka `http://localhost:3030` → buat dataset **`abk`** (*Persistent TDB2*) → unggah `ontology/ABK_Ontology.ttl`.

### 2. Jalankan FastAPI Backend + Frontend (Terminal 2)
```powershell
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```
- **Aplikasi Web:** `http://localhost:8000`
- **Swagger API Docs:** `http://localhost:8000/docs`
- **Fuseki Web UI:** `http://localhost:3030`

*(Jika Fuseki belum menyala, backend otomatis berjalan dalam mode fallback lokal `rdflib` dan tetap menyimpan riwayat ke `ontology/cases_history.ttl`.)*

Lihat **[DEPLOY.md](DEPLOY.md)** untuk panduan Docker Compose dan deploy gratis (GitHub Pages + Cloud Backend).

---

## Disclaimer Medis
Sistem ini bersifat **edukatif dan pra-konsultasi**. Tidak menggantikan pemeriksaan, diagnosis klinis, maupun resep terapi dari dokter spesialis anak, psikolog klinis, atau tenaga medis profesional.
