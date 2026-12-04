"""
Backend API (FastAPI) untuk Sistem Skrining & Edukasi Disabilitas Anak (ABK).
Terhubung ke Apache Jena Fuseki (SPARQL Query + SPARQL Update INSERT DATA)
dengan penyimpanan riwayat ChildCase permanen ke dalam ontologi.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from logic.clinical_rules import evaluate_clinical_rules
from logic.fuseki_client import (
    check_fuseki_health,
    delete_case_from_ontology,
    export_ontology_turtle,
    fetch_all_conditions,
    fetch_all_risk_factors,
    fetch_all_signs,
    fetch_case_history,
    fetch_condition_detail,
    fetch_followup_signs,
    fetch_ontology_stats,
    fetch_referral_pathway,
    save_child_case_to_ontology,
    score_conditions_by_signs,
)

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"
STATIC_DIR = PROJECT_ROOT / "static"

app = FastAPI(
    title="LangkahDini — ABK Semantic Web & Clinical Screening API",
    description=(
        "REST API berbasis FastAPI + Apache Jena Fuseki (SPARQL 1.1) + Ontologi ABK v0.3 "
        "(172 ciri, 85 kondisi >=11 ciri, DOID/HPO/WHO-ICF, 45 aturan OWL DL, 30 aturan SWRL). "
        "Bersifat edukatif & pra-konsultasi, bukan pengganti diagnosis dokter."
    ),
    version="0.3.0",
)

# CORS agar siap bila frontend di-host terpisah (mis. GitHub Pages)
allowed_origins = os.getenv("CORS_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed_origins if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

_CACHEABLE_API_PREFIXES = (
    "/api/conditions",
    "/api/signs",
    "/api/risk-factors",
    "/api/referrals",
)


@app.middleware("http")
async def add_cache_control_headers(request: Request, call_next):
    """Aktifkan caching CDN/browser untuk aset statis & endpoint basis pengetahuan read-only."""
    response = await call_next(request)
    if request.method != "GET" or response.status_code != 200:
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    path = request.url.path
    if path.startswith("/static/"):
        response.headers["Cache-Control"] = "public, max-age=3600, s-maxage=86400, stale-while-revalidate=86400"
    elif path.startswith(_CACHEABLE_API_PREFIXES):
        response.headers["Cache-Control"] = "public, max-age=300, s-maxage=3600, stale-while-revalidate=86400"
    elif path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    else:
        response.headers["Cache-Control"] = "public, max-age=120, s-maxage=1800, stale-while-revalidate=86400"
    return response


# ==============================================================================
# PYDANTIC SCHEMAS
# ==============================================================================

class AnalyzeCaseRequest(BaseModel):
    child_name: str = Field(
        default="Anonim",
        min_length=1,
        max_length=80,
        description="Nama anak (disimpan sebagai :childName pada individual :ChildCase baru di ontologi).",
        examples=["Budi"],
    )
    sex: Literal["Male", "Female"] | None = Field(
        default=None,
        description="Jenis kelamin biologis anak (Male / Female).",
        examples=["Male"],
    )
    age_months: int = Field(
        ...,
        ge=0,
        le=260,
        description="Usia anak saat ini dalam bulan (contoh: 36 = 3 tahun, 180 = 15 tahun).",
        examples=[108],
    )
    onset_age_months: int | None = Field(
        default=None,
        ge=0,
        le=260,
        description="Usia saat gejala pertama kali mulai muncul (dalam bulan).",
        examples=[72],
    )
    duration_months: int | None = Field(
        default=None,
        ge=0,
        le=260,
        description="Lama gejala sudah berlangsung (dalam bulan).",
        examples=[18],
    )
    gestational_age_weeks: int | None = Field(
        default=None,
        ge=22,
        le=44,
        description="Usia kehamilan saat lahir dalam minggu (<37 otomatis memicu RF_Prematurity).",
        examples=[39],
    )
    settings_count: int | None = Field(
        default=None,
        ge=1,
        le=5,
        description="Jumlah lingkungan tempat gejala teramati (mis. 1=rumah saja, 2=rumah & sekolah).",
        examples=[2],
    )
    settings: list[str] = Field(
        default_factory=list,
        description="Opsional: daftar nama setting (mis. ['home', 'school']); otomatis dihitung jika settings_count kosong.",
    )
    observed_signs: list[str] = Field(
        default_factory=list,
        description="Daftar kode gejala yang dijawab 'Ya, Jelas' (bobot penuh).",
        examples=[["F28", "F29", "F30", "K15", "K16", "P42", "F3"]],
    )
    possible_signs: list[str] = Field(
        default_factory=list,
        description="Opsional: daftar kode gejala yang dijawab 'Kadang / Ragu-ragu' (bobot setengah untuk akurasi).",
        examples=[["B5", "P10"]],
    )
    risk_factors: list[str] = Field(
        default_factory=list,
        description="Daftar ID faktor risiko anak (mis. ['RF_Prematurity', 'RF_Rubella']).",
        examples=[["RF_FamilyHistory"]],
    )
    save_to_ontology: bool = Field(
        default=True,
        description="Jika true, kasus ini disimpan permanen sebagai NamedIndividual baru di :ChildCase (Fuseki INSERT DATA + cases_history.ttl).",
    )


# ==============================================================================
# API ENDPOINTS
# ==============================================================================

@app.get("/api/health", tags=["System"])
def api_health():
    """Cek status FastAPI dan koneksi Apache Jena Fuseki."""
    fuseki = check_fuseki_health()
    return {
        "status": "ok",
        "service": "ABK Semantic Web API (FastAPI)",
        "ontology_version": "0.3",
        "fuseki": fuseki,
    }


@app.get("/api/stats", tags=["System"])
def api_stats():
    """Statistik real-time isi basis pengetahuan di Apache Jena Fuseki (triples, kondisi, ciri, SWRL, riwayat kasus)."""
    stats, source = fetch_ontology_stats()
    return {"source": source, "stats": stats}


@app.get("/api/referrals", tags=["Knowledge Base"])
def api_referrals(
    from_role: str | None = Query(
        default=None,
        description="Opsional: nama kelas profesional asal (mis. NurseMidwifePosyanduCadre, Pediatrician, DevelopmentalPediatrician).",
    )
):
    """Jalur rujukan profesional berjenjang (refersTo) dari faskes primer hingga spesialis & terapis."""
    try:
        items, source = fetch_referral_pathway(start_professional=from_role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"source": source, "total": len(items), "referrals": items}


@app.get("/api/signs", tags=["Knowledge Base"])
def api_signs():
    """Ambil seluruh 172 ciri/gejala (Sign) dikelompokkan per 5 kategori domain."""
    signs, source = fetch_all_signs()
    grouped: dict[str, dict] = {}
    red_flags = []
    for s in signs:
        cat_id = s["category_id"]
        if cat_id not in grouped:
            grouped[cat_id] = {
                "category_id": cat_id,
                "category_label": s["category_label"],
                "category_label_id": s["category_label_id"],
                "signs": [],
            }
        grouped[cat_id]["signs"].append(s)
        if s["is_red_flag"]:
            red_flags.append(s)

    return {
        "source": source,
        "total_signs": len(signs),
        "categories": list(grouped.values()),
        "red_flags": red_flags,
    }


@app.get("/api/risk-factors", tags=["Knowledge Base"])
def api_risk_factors():
    """Ambil daftar faktor risiko (RF_*) yang dapat dihubungkan ke ChildCase."""
    items, source = fetch_all_risk_factors()
    return {
        "source": source,
        "total": len(items),
        "risk_factors": items,
    }


@app.get("/api/conditions", tags=["Knowledge Base"])
def api_conditions(q: str | None = Query(default=None, description="Filter pencarian nama/definisi kondisi")):
    """Daftar seluruh kondisi disabilitas (untuk Knowledge Library) lengkap dengan definisi ramah orang tua."""
    items, source = fetch_all_conditions()
    if q:
        ql = q.strip().lower()
        items = [
            it for it in items
            if ql in it["label"].lower()
            or ql in it["definition"].lower()
            or any(ql in alt.lower() for alt in it["alt_labels"])
        ]
    return {
        "source": source,
        "total": len(items),
        "conditions": items,
    }


@app.get("/api/conditions/{condition_id}", tags=["Knowledge Base"])
def api_condition_detail(condition_id: str):
    """Profil lengkap 1 kondisi: definisi orang tua, >=10 ciri, alur penanganan, DDx, komorbiditas, link DOID/HPO/ICF."""
    try:
        detail, source = fetch_condition_detail(condition_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Kondisi '{condition_id}' tidak ditemukan di ontologi.")
    return {
        "source": source,
        "condition": detail,
    }


@app.post("/api/analyze", tags=["Screening & Reasoning"])
def api_analyze(payload: AnalyzeCaseRequest):
    """
    Analisis kasus anak lengkap:
    1. Skor kecocokan gejala (>=10 ciri per disabilitas) via SPARQL Fuseki.
    2. Evaluasi 45 aturan OWL DL + 30 aturan SWRL klinis (triase 4 level, rule-out safety, onset, sex, risk factors).
    3. Pengayaan diagnosis banding (DDx), alur penanganan, & pertanyaan lanjutan (FILTER NOT EXISTS) untuk kondisi teratas.
    4. Simpan riwayat sebagai NamedIndividual baru pada :ChildCase ke Fuseki (SPARQL INSERT DATA).
    """
    settings_count = payload.settings_count
    if settings_count is None:
        settings_count = len(payload.settings) if payload.settings else 1

    if not payload.observed_signs and not payload.possible_signs:
        raise HTTPException(
            status_code=400,
            detail="Pilih minimal 1 gejala ('Ya, Jelas' atau 'Kadang / Ragu-ragu') untuk dianalisis.",
        )

    try:
        # 1. Penalaran klinis lebih dulu (gejala pasti 'Ya, Jelas' memicu aturan SWRL & triase)
        reasoning = evaluate_clinical_rules(
            observed_signs=payload.observed_signs,
            age_months=payload.age_months,
            sex=payload.sex,
            onset_age_months=payload.onset_age_months,
            duration_months=payload.duration_months,
            gestational_age_weeks=payload.gestational_age_weeks,
            settings_count=settings_count,
            risk_factors=payload.risk_factors,
        )

        # 2. Skor kecocokan berbasis >=10 ciri via SPARQL (Ya = bobot penuh, Kadang = bobot 0.5)
        matched_conditions, query_source = score_conditions_by_signs(
            payload.observed_signs,
            possible_codes=payload.possible_signs,
            sex=payload.sex,
            risk_factors=reasoning["effective_risk_factors"],
            limit=12,
        )

        # 3. Ambil detail diagnosis banding, care pathway & follow-up signs (FILTER NOT EXISTS) untuk Top-1
        top_detail = None
        followup_signs = []
        if matched_conditions:
            top_id = matched_conditions[0]["condition_id"]
            top_detail, _ = fetch_condition_detail(top_id)
            followup_signs = fetch_followup_signs(top_id, payload.observed_signs + payload.possible_signs)

        # Ringkasan singkat untuk disimpan di :caseSummaryNote (termasuk gejala Kadang/Ragu)
        top_summary = (
            f"Top: {matched_conditions[0]['label']} ({matched_conditions[0]['total_matched']}/{matched_conditions[0]['total_signs']} ciri, {matched_conditions[0]['match_percent']}%)"
            if matched_conditions
            else "Belum ada kondisi dominan"
        )
        possible_part = (
            f" | Kadang/Ragu: {', '.join(payload.possible_signs)}"
            if payload.possible_signs
            else ""
        )
        summary_note = (
            f"Urgensi: {reasoning['primary_urgency']['code']} | {top_summary}{possible_part} | "
            f"Inferensi: {', '.join(reasoning['inferred_classes']) or 'None'}"
        )

        # 4. Simpan riwayat ke Ontologi (Fuseki SPARQL INSERT DATA + cases_history.ttl)
        saved_record = None
        if payload.save_to_ontology:
            saved_record = save_child_case_to_ontology(
                child_name=payload.child_name,
                sex=payload.sex,
                age_months=payload.age_months,
                onset_age_months=payload.onset_age_months,
                duration_months=payload.duration_months,
                gestational_age_weeks=payload.gestational_age_weeks,
                settings_count=settings_count,
                observed_signs=payload.observed_signs,
                risk_factors=reasoning["effective_risk_factors"],
                inferred_classes=reasoning["inferred_classes"],
                urgency_individuals=reasoning["urgency_individuals"],
                recommended_assessments=reasoning["recommended_assessments"],
                needs_multidisciplinary=reasoning["needs_multidisciplinary"],
                summary_note=summary_note,
            )

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "disclaimer": "Hasil ini merupakan skrining awal & edukasi pra-konsultasi berbasis ontologi, BUKAN diagnosis klinis resmi. Selalu konsultasikan ke dokter spesialis anak/profesional terkait.",
        "source": query_source,
        "patient_input": {
            "child_name": payload.child_name,
            "sex": payload.sex,
            "age_months": payload.age_months,
            "onset_age_months": payload.onset_age_months,
            "duration_months": payload.duration_months,
            "gestational_age_weeks": payload.gestational_age_weeks,
            "settings_count": settings_count,
            "observed_signs": payload.observed_signs,
            "possible_signs": payload.possible_signs,
            "effective_risk_factors": reasoning["effective_risk_factors"],
        },
        "triage": {
            "primary_urgency": reasoning["primary_urgency"],
            "all_urgencies": reasoning["urgency_individuals"],
            "needs_multidisciplinary_review": reasoning["needs_multidisciplinary"],
            "safety_alerts": reasoning["safety_alerts"],
        },
        "reasoning": {
            "inferred_classes": reasoning["inferred_classes"],
            "triggered_rules": reasoning["triggered_rules"],
            "recommended_assessments": reasoning["recommended_assessments"],
            "recommended_assessments_detail": reasoning["recommended_assessments_detail"],
            "recommended_professionals": reasoning["recommended_professionals"],
            "recommended_professionals_detail": reasoning["recommended_professionals_detail"],
        },
        "matched_conditions": matched_conditions,
        "top_condition_detail": top_detail,
        "followup_questions_unobserved_signs": followup_signs,
        "saved_to_ontology": saved_record,
    }


@app.get("/api/history", tags=["Ontology History"])
def api_history(
    only_user_cases: bool = Query(
        default=False,
        description="Set true untuk hanya menampilkan kasus yang diinput dari web (Child_Web_*), false untuk seluruh ChildCase termasuk Child_001..Child_019.",
    )
):
    """Ambil seluruh riwayat kasus anak (:ChildCase) yang tersimpan di Fuseki / Ontologi."""
    items, source = fetch_case_history(only_user_cases=only_user_cases)
    return {
        "source": source,
        "total": len(items),
        "cases": items,
    }


@app.get("/api/history/{case_id}", tags=["Ontology History"])
def api_history_detail(case_id: str):
    """Ambil detail 1 riwayat ChildCase berdasarkan case_id."""
    items, source = fetch_case_history(only_user_cases=False)
    for it in items:
        if it["case_id"] == case_id:
            return {"source": source, "case": it}
    raise HTTPException(status_code=404, detail=f"Riwayat kasus '{case_id}' tidak ditemukan.")


@app.delete("/api/history/{case_id}", tags=["Ontology History"])
def api_history_delete(case_id: str):
    """Hapus 1 kasus riwayat input pengguna (Child_Web_*) dari Fuseki."""
    try:
        mode = delete_case_from_ontology(case_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"deleted": case_id, "storage_mode": mode}


@app.get("/api/export/ttl", tags=["Ontology History"])
def api_export_ttl():
    """Unduh seluruh ontologi terbaru (termasuk riwayat anak yang baru diinput) dalam format Turtle (.ttl) untuk dibuka di Protégé."""
    ttl_text, source = export_ontology_turtle()
    return PlainTextResponse(
        content=ttl_text,
        media_type="text/turtle; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="ABK_Ontology_with_history.ttl"',
            "X-Ontology-Source": source,
        },
    )


# ==============================================================================
# FRONTEND STATIC HTML ROUTES (Kompatibel dengan /index.html maupun /)
# ==============================================================================

def _serve_html(filename: str) -> FileResponse:
    path = FRONTEND_DIR / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Halaman {filename} tidak ditemukan.")
    return FileResponse(str(path), media_type="text/html; charset=utf-8")


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def page_index():
    return _serve_html("index.html")


@app.get("/library", include_in_schema=False)
@app.get("/library.html", include_in_schema=False)
def page_library():
    return _serve_html("library.html")


@app.get("/condition", include_in_schema=False)
@app.get("/condition.html", include_in_schema=False)
def page_condition():
    return _serve_html("condition.html")


@app.get("/profile", include_in_schema=False)
@app.get("/profile.html", include_in_schema=False)
def page_profile():
    return _serve_html("profile.html")


@app.get("/basics", include_in_schema=False)
@app.get("/basics.html", include_in_schema=False)
def page_basics():
    return _serve_html("basics.html")


@app.get("/questions", include_in_schema=False)
@app.get("/questions.html", include_in_schema=False)
def page_questions():
    return _serve_html("questions.html")


@app.get("/results", include_in_schema=False)
@app.get("/results.html", include_in_schema=False)
def page_results():
    return _serve_html("results.html")


@app.get("/history", include_in_schema=False)
@app.get("/history.html", include_in_schema=False)
def page_history():
    return _serve_html("history.html")
