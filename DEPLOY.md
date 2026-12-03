# Panduan Menjalankan & Deployment — Kindred Care (ABK Semantic Web)

Arsitektur lengkap 5 tahap proyek ini:
1. **Ontologi (Protégé):** `ontology/ABK_Ontology.owl` (`v0.3`, 172 ciri, 85 kondisi ≥11 ciri, 121 `skos:definition`, 98 link DOID/HPO/WHO-ICF)
2. **Penalaran (Reasoning):** 45 OWL 2 DL `EquivalentClasses` + 30 aturan SWRL (`SWRL_R01`–`SWRL_R30`, uji di Protégé dengan Pellet/Openllet)
3. **Database RDF (Fuseki):** `ontology/ABK_Ontology.ttl` + 10 query SPARQL di `sparql/`
4. **Backend API (FastAPI):** `app.py`, `logic/fuseki_client.py`, `logic/clinical_rules.py`
5. **Frontend & Deployment:** `frontend/*.html`, `static/styles.css`, `static/js/*.js`, `Dockerfile`, `docker-compose.yml`

---

## Opsi A: Menjalankan Lokal (Disarankan untuk Demo Dosen & Uji Dokter)

### 1. Jalankan Apache Jena Fuseki (Terminal 1)
```powershell
cd C:\tools\apache-jena-fuseki
.\fuseki-server.bat
```
- Buka `http://localhost:3030` → **manage → new dataset** → nama **`abk`** (Persistent TDB2).
- Klik **add data** → upload `ontology/ABK_Ontology.ttl`.

### 2. Jalankan FastAPI Backend + Frontend (Terminal 2)
```powershell
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```
- Aplikasi Web: **`http://localhost:8000`**
- Dokumentasi API (Swagger UI): **`http://localhost:8000/docs`**
- *(Catatan: jika Fuseki belum menyala, backend otomatis fallback ke `rdflib` lokal agar web tetap jalan!)*

---

## Opsi B: Menjalankan dengan Docker Compose (1 Perintah)
```powershell
docker compose up --build
```
Setelah Fuseki aktif di `http://localhost:3030`, buat dataset `abk` dan upload `ontology/ABK_Ontology.ttl` sekali saja (tersimpan permanen di volume `fuseki_data`), lalu buka `http://localhost:8000`.

---

## Opsi C: Deploy Gratis (GitHub Pages + Backend Cloud)

Karena **GitHub Pages** hanya melayani file statis (HTML/CSS/JS) dan tidak menjalankan Python/Java:

1. **Deploy Backend FastAPI (Gratis):**
   - Push repo ke GitHub.
   - Buat Web Service baru di **Render.com** / **Railway** / **Hugging Face Spaces (Docker)** menggunakan `Dockerfile` yang sudah tersedia.
   - Set Environment Variable:
     - `CORS_ORIGINS=*` (atau URL GitHub Pages kamu, mis. `https://username.github.io`)
     - Jika tanpa Fuseki terpisah, backend otomatis jalan menggunakan `ontology/ABK_Ontology.ttl` lewat `rdflib` lokal + arsip `ontology/cases_history.ttl`!
   - Catat URL publik backend (contoh: `https://abk-api.onrender.com`).

2. **Deploy Frontend di GitHub Pages (Gratis):**
   - Salin isi `frontend/` dan folder `static/` ke branch `gh-pages` (atau folder `docs/` di repo).
   - Di `static/js/config.js`, ubah nilai default `http://localhost:8000` menjadi URL backend publik kamu (`https://abk-api.onrender.com`).
   - Aktifkan **Settings → Pages** di repositori GitHub.

---

## Alur Demo Cepat di Depan Dosen & Dokter Profesional
1. Buka `http://localhost:8000` → tunjukkan statistik real-time Fuseki (120 kondisi, 172 ciri, 30 aturan SWRL, jumlah RDF triples).
2. Klik **Mulai Skrining Anak** (`profile.html`) → masukkan nama anak (misal `"Rafa"`), jenis kelamin, usia, onset, usia gestasi `<37` minggu, dan faktor risiko.
3. Di Langkah 2 (`basics.html`), cari dan pilih gejala (misal **7 ciri Tourette** atau **jalan jinjit `F8` + `F15`** atau **sulit fokus `B5` + melamun kosong `F38`**) → klik **Analisis & Simpan ke Ontologi**.
4. Di Langkah 3 (`results.html`), tunjukkan:
   - **Triase 4 level** (`Emergency / Urgent / Routine / Monitor`) & **Safety Rule-Out Alerts**,
   - **Skor rasio ≥10 ciri** (`matchedCore` + `matchedSupp` + *Risk Factor Boost*),
   - **Diagnosis Banding (`hasDifferentialDiagnosis`)** & **Follow-up (`FILTER NOT EXISTS`)**,
   - Klik salah satu kondisi untuk menunjukkan penjelasan orang tua + tautan **EBI OLS4 (DOID / HPO)** & **WHO ICF**.
5. Buka **Riwayat Ontologi (`history.html`)** → tunjukkan bahwa nama `"Rafa"` sudah tercatat permanen sebagai `:Child_Web_...` di Fuseki, lalu klik **Unduh `.ttl` (Protégé)** dan buka di Protégé untuk membuktikan riwayat benar-benar masuk ke ontologi!
