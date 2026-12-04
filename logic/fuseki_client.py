"""Client Apache Jena Fuseki (SPARQL Query + SPARQL Update INSERT DATA) dengan fallback lokal rdflib."""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

BASE_IRI = "http://www.semanticweb.org/ontologies/special-needs-disability#"
FUSEKI_ENV_SET = bool(os.getenv("FUSEKI_URL"))
FUSEKI_BASE_URL = os.getenv("FUSEKI_URL", "http://localhost:3030").rstrip("/")
FUSEKI_DATASET = os.getenv("FUSEKI_DATASET", "abk")
IS_VERCEL = bool(os.getenv("VERCEL"))

SPARQL_ENDPOINT = f"{FUSEKI_BASE_URL}/{FUSEKI_DATASET}/sparql"
UPDATE_ENDPOINT = f"{FUSEKI_BASE_URL}/{FUSEKI_DATASET}/update"
DATA_ENDPOINT = f"{FUSEKI_BASE_URL}/{FUSEKI_DATASET}/data"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TTL_PATH = PROJECT_ROOT / "ontology" / "ABK_Ontology.ttl"
# Di Vercel Serverless filesystem repo bersifat read-only, jadi otomatis pakai /tmp
HISTORY_TTL_PATH = (
    Path("/tmp/cases_history.ttl")
    if os.getenv("VERCEL")
    else PROJECT_ROOT / "ontology" / "cases_history.ttl"
)

PREFIXES = f"""PREFIX :        <{BASE_IRI}>
PREFIX owl:     <http://www.w3.org/2002/07/owl#>
PREFIX rdf:     <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs:    <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:     <http://www.w3.org/2001/XMLSchema#>
PREFIX skos:    <http://www.w3.org/2004/02/skos/core#>
PREFIX oboInOwl:<http://www.geneontology.org/formats/oboInOwl#>""".strip()

_SAFE_LOCAL_RE = re.compile(r"^[A-Za-z0-9_]+$")
_SAFE_CODE_RE = re.compile(r"^[A-Z][0-9]{1,3}$")

_local_graph = None


def sanitize_local_name(name: str) -> str:
    """Validasi ketat local name OWL untuk mencegah SPARQL injection."""
    clean = name.strip().lstrip("#:")
    if not _SAFE_LOCAL_RE.match(clean):
        raise ValueError(f"Nama entitas ontologi tidak valid: {name!r}")
    return clean


def sanitize_sign_code(code: str) -> str:
    """Validasi kode gejala seperti K1, F28, P42."""
    clean = code.strip().upper()
    if not _SAFE_CODE_RE.match(clean):
        raise ValueError(f"Kode gejala tidak valid: {code!r}")
    return clean


def escape_ttl_literal(text: str) -> str:
    """Escape string agar aman di SPARQL / Turtle."""
    return (
        str(text)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", "\\r")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )


def strip_base_iri(uri: str | None) -> str:
    if not uri:
        return ""
    if uri.startswith(BASE_IRI):
        return uri[len(BASE_IRI):]
    if "#" in uri:
        return uri.rsplit("#", 1)[-1]
    return uri


_rdflib_patched = False


def _patch_rdflib_distinct_unbound() -> None:
    """
    Tambalan kompatibilitas rdflib vs Fuseki/Jena.

    Pada agregat DISTINCT (COUNT/GROUP_CONCAT DISTINCT ?x) rdflib melempar
    NotBoundError bila ?x tidak terikat (hasil OPTIONAL kosong), sedangkan standar
    SPARQL & Fuseki hanya mengabaikan baris tersebut. Patch ini menyamakan perilakunya.
    """
    global _rdflib_patched
    if _rdflib_patched:
        return
    from rdflib.plugins.sparql import aggregates
    from rdflib.plugins.sparql.sparql import NotBoundError

    original_use_row = aggregates.Accumulator.use_row

    def safe_use_row(self, row):
        try:
            return original_use_row(self, row)
        except NotBoundError:
            return False

    aggregates.Accumulator.use_row = safe_use_row
    _rdflib_patched = True


def _get_local_graph():
    """Muat graf lokal rdflib sebagai fallback bila Fuseki tidak sedang aktif."""
    global _local_graph
    if _local_graph is not None:
        return _local_graph
    try:
        from rdflib import Graph
    except ImportError as exc:
        raise RuntimeError(
            "Apache Jena Fuseki tidak dapat dihubungi dan paket 'rdflib' belum terpasang."
        ) from exc

    _patch_rdflib_distinct_unbound()
    g = Graph()
    if TTL_PATH.exists():
        g.parse(str(TTL_PATH), format="turtle")
    if HISTORY_TTL_PATH.exists():
        g.parse(str(HISTORY_TTL_PATH), format="turtle")
    _local_graph = g
    return _local_graph


def check_fuseki_health() -> dict[str, Any]:
    """Cek apakah Fuseki server aktif; jika di Vercel tanpa FUSEKI_URL, cek graf lokal rdflib."""
    if not (IS_VERCEL and not FUSEKI_ENV_SET):
        try:
            resp = httpx.post(
                SPARQL_ENDPOINT,
                data={"query": "SELECT (COUNT(*) AS ?triples) WHERE { ?s ?p ?o }"},
                headers={"Accept": "application/sparql-results+json"},
                timeout=3.0,
            )
            resp.raise_for_status()
            bindings = resp.json().get("results", {}).get("bindings", [])
            triples = int(bindings[0]["triples"]["value"]) if bindings else 0
            return {
                "connected": True,
                "mode": "fuseki",
                "endpoint": SPARQL_ENDPOINT,
                "triples": triples,
            }
        except Exception as exc:
            err_msg = str(exc)
    else:
        err_msg = "FUSEKI_URL tidak diset di Vercel; memakai mode lokal rdflib."

    try:
        g = _get_local_graph()
        return {
            "connected": False,
            "mode": "local_rdflib_fallback",
            "ttl_exists": TTL_PATH.exists(),
            "triples": len(g),
            "note": err_msg,
        }
    except Exception as exc2:
        return {
            "connected": False,
            "mode": "error",
            "ttl_exists": TTL_PATH.exists(),
            "error": str(exc2),
        }


def run_sparql_select(query: str) -> tuple[list[dict[str, str]], str]:
    """
    Jalankan SPARQL SELECT ke Fuseki. Jika Fuseki offline (atau di Vercel tanpa FUSEKI_URL),
    otomatis jalankan di rdflib lokal.
    """
    full_query = query if "PREFIX :" in query else PREFIXES + "\n" + query
    if not (IS_VERCEL and not FUSEKI_ENV_SET):
        try:
            resp = httpx.post(
                SPARQL_ENDPOINT,
                data={"query": full_query},
                headers={"Accept": "application/sparql-results+json"},
                timeout=10.0,
            )
            resp.raise_for_status()
            data = resp.json()
            rows: list[dict[str, str]] = []
            for binding in data.get("results", {}).get("bindings", []):
                rows.append({k: v.get("value", "") for k, v in binding.items()})
            return rows, "fuseki"
        except Exception:
            pass

    g = _get_local_graph()
    qres = g.query(full_query)
    var_names = [str(v) for v in qres.vars]
    rows = []
    for r in qres:
        row_dict = {}
        for idx, vn in enumerate(var_names):
            val = r[idx]
            if val is not None:
                row_dict[vn] = str(val)
        rows.append(row_dict)
    return rows, "local_rdflib_fallback"


def run_sparql_update(update_query: str) -> str:
    """Jalankan SPARQL UPDATE (INSERT DATA / DELETE WHERE) ke Fuseki, fallback ke rdflib."""
    full_update = update_query if "PREFIX :" in update_query else PREFIXES + "\n" + update_query
    if not (IS_VERCEL and not FUSEKI_ENV_SET):
        try:
            resp = httpx.post(
                UPDATE_ENDPOINT,
                data={"update": full_update},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=10.0,
            )
            resp.raise_for_status()
            return "fuseki"
        except Exception:
            pass

    g = _get_local_graph()
    g.update(full_update)
    return "local_rdflib_fallback"


# ==============================================================================
# DOMAIN QUERIES (MEMAKAI ONTOLOGI ABK v0.3)
# ==============================================================================

SIGN_CATEGORY_LABELS_ID = {
    "CommunicationSign": "Komunikasi & Bahasa",
    "SensoryPerceptionSign": "Sensorik & Persepsi",
    "MotorPhysicalSign": "Motorik & Fisik",
    "CognitiveLearningSign": "Kognitif & Belajar",
    "BehavioralSocioEmotionalSign": "Perilaku & Sosio-Emosional",
}

FEMALE_ONLY_CONDITIONS = {"TurnerSyndrome", "RettSyndrome"}
MALE_ONLY_CONDITIONS = {"KlinefelterSyndrome"}


def fetch_all_signs() -> tuple[list[dict[str, Any]], str]:
    query = """
    SELECT ?category ?categoryLabel ?code ?sign
           (SAMPLE(?def) AS ?definisi)
           (SAMPLE(?rf) AS ?isRedFlag)
           (SAMPLE(?mile) AS ?milestoneMaxAgeMonths)
           (SAMPLE(?urgLbl) AS ?defaultUrgency)
           (GROUP_CONCAT(DISTINCT ?hpo; SEPARATOR=", ") AS ?hpoCodes)
    WHERE {
      ?sign a ?category ;
            :signCode ?code .
      ?category rdfs:subClassOf :Sign ;
                rdfs:label ?categoryLabel .
      FILTER(LANG(?categoryLabel) = "en" || LANG(?categoryLabel) = "")
      OPTIONAL { ?sign skos:definition ?def . }
      OPTIONAL { ?sign :isRedFlag ?rf . }
      OPTIONAL { ?sign :milestoneMaxAgeMonths ?mile . }
      OPTIONAL { ?sign :hasUrgency ?urg . ?urg rdfs:label ?urgLbl . }
      OPTIONAL {
        ?sign oboInOwl:hasDbXref ?hpo .
        FILTER(STRSTARTS(STR(?hpo), "HP:"))
      }
    }
    GROUP BY ?category ?categoryLabel ?code ?sign
    ORDER BY ?categoryLabel ?code
    """
    rows, mode = run_sparql_select(query)
    items = []
    for r in rows:
        code = r.get("code", "")
        cat_id = strip_base_iri(r.get("category"))
        num_part = int(code[1:]) if len(code) > 1 and code[1:].isdigit() else 0
        items.append({
            "id": strip_base_iri(r.get("sign")),
            "code": code,
            "sort_key": (code[:1], num_part),
            "category_id": cat_id,
            "category_label": r.get("categoryLabel", ""),
            "category_label_id": SIGN_CATEGORY_LABELS_ID.get(cat_id, r.get("categoryLabel", "")),
            "definition": r.get("definisi", ""),
            "is_red_flag": r.get("isRedFlag", "false").lower() == "true",
            "milestone_max_age_months": int(r["milestoneMaxAgeMonths"]) if r.get("milestoneMaxAgeMonths") else None,
            "default_urgency": r.get("defaultUrgency") or None,
            "hpo_codes": [c.strip() for c in r.get("hpoCodes", "").split(",") if c.strip()],
        })
    items.sort(key=lambda x: (x["category_label"], x["sort_key"]))
    for it in items:
        it.pop("sort_key", None)
    return items, mode


def fetch_all_risk_factors() -> tuple[list[dict[str, Any]], str]:
    """Query tunggal yang cepat dan kompatibel penuh dengan Fuseki maupun rdflib."""
    query = f"""
    SELECT ?rf ?rfClass
           (SAMPLE(?lbl) AS ?label)
           (SAMPLE(?clsLbl) AS ?classLabel)
           (SAMPLE(?catLbl) AS ?categoryLabel)
    WHERE {{
      ?rf a ?rfClass .
      ?rfClass rdfs:subClassOf+ :RiskFactor .
      FILTER(STRSTARTS(STR(?rf), "{BASE_IRI}RF_"))
      OPTIONAL {{ ?rf rdfs:label ?lbl . }}
      OPTIONAL {{ ?rfClass rdfs:label ?clsLbl . }}
      OPTIONAL {{
        ?rfClass rdfs:subClassOf* ?cat .
        ?cat rdfs:subClassOf :RiskFactor ;
             rdfs:label ?catLbl .
      }}
    }}
    GROUP BY ?rf ?rfClass
    """
    rows, mode = run_sparql_select(query)
    items = [
        {
            "id": strip_base_iri(r.get("rf")),
            "class_id": strip_base_iri(r.get("rfClass")),
            "label": r.get("label") or r.get("classLabel") or strip_base_iri(r.get("rf")),
            "category": r.get("categoryLabel", "Risk Factor"),
        }
        for r in rows
    ]
    items.sort(key=lambda x: (x["category"], x["label"]))
    return items, mode


def fetch_all_conditions() -> tuple[list[dict[str, Any]], str]:
    query = """
    SELECT ?cond
           (SAMPLE(?lbl) AS ?label)
           (GROUP_CONCAT(DISTINCT ?alt; SEPARATOR=" | ") AS ?altLabels)
           (SAMPLE(?def) AS ?definition)
           (SAMPLE(?urgLbl) AS ?urgency)
           (SAMPLE(?parentLbl) AS ?parentLabel)
           (GROUP_CONCAT(DISTINCT ?xref; SEPARATOR=", ") AS ?xrefs)
           (COUNT(DISTINCT ?s) AS ?signCount)
    WHERE {
      ?cond rdfs:subClassOf+ :DisabilityCondition .
      FILTER(?cond != :StrongSignProfileCondition)
      OPTIONAL { ?cond rdfs:label ?lbl . }
      OPTIONAL { ?cond skos:altLabel ?alt . }
      OPTIONAL { ?cond skos:definition ?def . }
      OPTIONAL {
        ?cond rdfs:subClassOf ?p .
        ?p rdfs:subClassOf :DisabilityCondition ;
           rdfs:label ?parentLbl .
      }
      OPTIONAL {
        ?cond rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :hasUrgency ; owl:hasValue ?u ] .
        ?u rdfs:label ?urgLbl .
      }
      OPTIONAL { ?cond oboInOwl:hasDbXref ?xref . }
      OPTIONAL {
        ?cond rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ?sp ; owl:hasValue ?s ] .
        FILTER(?sp IN (:hasCoreSign, :hasSupportingSign))
      }
    }
    GROUP BY ?cond
    """
    rows, mode = run_sparql_select(query)
    items = [
        {
            "id": strip_base_iri(r.get("cond")),
            "label": r.get("label") or strip_base_iri(r.get("cond")),
            "alt_labels": [a.strip() for a in r.get("altLabels", "").split("|") if a.strip()],
            "definition": r.get("definition", ""),
            "urgency": r.get("urgency") or None,
            "category": r.get("parentLabel") or "Disability Condition",
            "external_codes": [x.strip() for x in r.get("xrefs", "").split(",") if x.strip()],
            "sign_count": int(r.get("signCount", "0")),
        }
        for r in rows
    ]
    items.sort(key=lambda x: (x["category"], x["label"]))
    return items, mode


def fetch_condition_detail(condition_id: str) -> tuple[dict[str, Any] | None, str]:
    cid = sanitize_local_name(condition_id)
    profile_q = f"""
    SELECT ?cond
           (SAMPLE(?lblEn) AS ?namaInggris)
           (GROUP_CONCAT(DISTINCT ?altLbl; SEPARATOR=" | ") AS ?altLabels)
           (SAMPLE(?def) AS ?definition)
           (SAMPLE(?urgLbl) AS ?urgency)
           (SAMPLE(?ev) AS ?evidenceLevel)
           (SAMPLE(?gp) AS ?goldenPeriodNote)
           (GROUP_CONCAT(DISTINCT ?ragamLbl; SEPARATOR=", ") AS ?legalCategories)
           (GROUP_CONCAT(DISTINCT ?xref; SEPARATOR=", ") AS ?xrefs)
           (GROUP_CONCAT(DISTINCT ?extLink; SEPARATOR=" | ") AS ?seeAlso)
    WHERE {{
      VALUES ?cond {{ :{cid} }}
      ?cond a owl:Class .
      OPTIONAL {{ ?cond rdfs:label ?lblEn . }}
      OPTIONAL {{ ?cond skos:altLabel ?altLbl . }}
      OPTIONAL {{ ?cond skos:definition ?def . }}
      OPTIONAL {{ ?cond :evidenceLevel ?ev . }}
      OPTIONAL {{ ?cond :goldenPeriodNote ?gp . }}
      OPTIONAL {{
        ?cond rdfs:subClassOf* ?supU .
        ?supU rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :hasUrgency ; owl:hasValue ?urg ] .
        ?urg rdfs:label ?urgLbl .
      }}
      OPTIONAL {{
        ?cond rdfs:subClassOf* ?supL .
        ?supL rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :hasLegalCategory ; owl:hasValue ?ragam ] .
        ?ragam rdfs:label ?ragamLbl .
      }}
      OPTIONAL {{ ?cond oboInOwl:hasDbXref ?xref . }}
      OPTIONAL {{ ?cond rdfs:seeAlso ?extLink . }}
    }}
    GROUP BY ?cond
    """
    rows, mode = run_sparql_select(profile_q)
    if not rows:
        return None, mode
    r = rows[0]

    # Gejala inti & pendukung
    signs_q = f"""
    SELECT ?role ?code (SAMPLE(?def) AS ?definition) (SAMPLE(?rf) AS ?isRedFlag)
    WHERE {{
      :{cid} rdfs:subClassOf [
        a owl:Restriction ;
        owl:onProperty ?prop ;
        owl:hasValue ?s
      ] .
      FILTER(?prop IN (:hasCoreSign, :hasSupportingSign))
      BIND(IF(?prop = :hasCoreSign, "core", "supporting") AS ?role)
      ?s :signCode ?code .
      OPTIONAL {{ ?s skos:definition ?def . }}
      OPTIONAL {{ ?s :isRedFlag ?rf . }}
    }}
    GROUP BY ?role ?code
    ORDER BY ?role ?code
    """
    s_rows, _ = run_sparql_select(signs_q)
    core_signs = []
    supp_signs = []
    for sr in s_rows:
        item = {
            "code": sr["code"],
            "definition": sr.get("definition", ""),
            "is_red_flag": sr.get("isRedFlag", "false").lower() == "true",
        }
        if sr["role"] == "core":
            core_signs.append(item)
        else:
            supp_signs.append(item)

    # Care pathway (dengan pewarisan rdfs:subClassOf*)
    pathway_q = f"""
    SELECT ?cat (GROUP_CONCAT(DISTINCT ?itemLabel; SEPARATOR="||") AS ?items)
    WHERE {{
      :{cid} rdfs:subClassOf* ?anc .
      {{
        VALUES (?prop ?cat) {{
          (:screenedBy          "screening_instruments")
          (:diagnosedBy         "diagnostic_instruments")
          (:handledBy           "professionals")
          (:managedBy           "management_approaches")
          (:treatedBy           "therapies")
          (:hasEducationSupport "education_supports")
          (:usesAssistiveTech   "assistive_technologies")
          (:hasRiskFactor       "risk_factors")
          (:facesChallenge      "challenges")
        }}
        ?anc rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ?prop ; owl:someValuesFrom ?item ] .
        ?item rdfs:label ?itemLabel .
      }}
      UNION
      {{
        ?anc rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :hasDevelopmentalImpact ; owl:someValuesFrom ?imp ] .
        ?imp rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :affectsDomain ; owl:someValuesFrom ?dom ] .
        ?dom rdfs:label ?itemLabel .
        BIND("affected_domains" AS ?cat)
      }}
    }}
    GROUP BY ?cat
    """
    p_rows, _ = run_sparql_select(pathway_q)
    care_pathway: dict[str, list[str]] = {}
    for pr in p_rows:
        care_pathway[pr["cat"]] = sorted(
            {x.strip() for x in pr.get("items", "").split("||") if x.strip()}
        )

    # Diagnosis banding & komorbiditas
    ddx_q = f"""
    SELECT ?relType ?target (SAMPLE(?tLbl) AS ?label) (SAMPLE(?tDef) AS ?definition)
    WHERE {{
      :{cid} rdfs:subClassOf* ?anc .
      {{
        ?anc rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :hasDifferentialDiagnosis ; owl:someValuesFrom ?target ] .
        BIND("differential_diagnosis" AS ?relType)
      }}
      UNION
      {{
        ?anc rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :hasComorbidity ; owl:someValuesFrom ?target ] .
        BIND("comorbidity" AS ?relType)
      }}
      UNION
      {{
        ?anc rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :hasDevelopmentalImpact ; owl:someValuesFrom ?imp ] .
        ?imp rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :hasSecondaryCondition ; owl:someValuesFrom ?target ] .
        BIND("comorbidity" AS ?relType)
      }}
      FILTER(?target != :{cid})
      OPTIONAL {{ ?target rdfs:label ?tLbl . }}
      OPTIONAL {{ ?target skos:definition ?tDef . }}
    }}
    GROUP BY ?relType ?target
    """
    d_rows, _ = run_sparql_select(ddx_q)
    ddx_list, comorb_list = [], []
    seen_ddx, seen_comorb = set(), set()
    for dr in d_rows:
        tid = strip_base_iri(dr["target"])
        entry = {"id": tid, "label": dr.get("label") or tid, "definition": dr.get("definition", "")}
        if dr["relType"] == "differential_diagnosis" and tid not in seen_ddx:
            seen_ddx.add(tid)
            ddx_list.append(entry)
        elif dr["relType"] == "comorbidity" and tid not in seen_comorb:
            seen_comorb.add(tid)
            comorb_list.append(entry)

    detail = {
        "id": cid,
        "label": r.get("namaInggris") or cid,
        "alt_labels": [a.strip() for a in r.get("altLabels", "").split("|") if a.strip()],
        "definition": r.get("definition", ""),
        "urgency": r.get("urgency") or None,
        "evidence_level": r.get("evidenceLevel") or None,
        "golden_period_note": r.get("goldenPeriodNote") or None,
        "legal_categories": [x.strip() for x in r.get("legalCategories", "").split(",") if x.strip()],
        "external_codes": [x.strip() for x in r.get("xrefs", "").split(",") if x.strip()],
        "external_links": [x.strip() for x in r.get("seeAlso", "").split("|") if x.strip()],
        "core_signs": core_signs,
        "supporting_signs": supp_signs,
        "total_signs": len(core_signs) + len(supp_signs),
        "care_pathway": care_pathway,
        "differential_diagnoses": ddx_list,
        "comorbidities": comorb_list,
    }
    return detail, mode


def _fetch_risk_factor_condition_matches(risk_factors: list[str]) -> dict[str, list[str]]:
    """Cocokkan faktor risiko anak (RF_*) ke kondisi disabilitas melalui relasi hasRiskFactor."""
    clean_rfs = [sanitize_local_name(r) for r in dict.fromkeys(risk_factors or [])]
    if not clean_rfs:
        return {}
    rf_vals = " ".join(f":{rf}" for rf in clean_rfs)
    query = f"""
    SELECT ?cond (GROUP_CONCAT(DISTINCT ?rfLbl; SEPARATOR="||") AS ?matchedRFs)
    WHERE {{
      VALUES ?rfInd {{ {rf_vals} }}
      ?rfInd a ?rfLeaf .
      ?rfLeaf rdfs:subClassOf* ?rfClass .
      ?cond rdfs:subClassOf+ :DisabilityCondition .
      ?cond rdfs:subClassOf* ?anc .
      ?anc rdfs:subClassOf [
        a owl:Restriction ;
        owl:onProperty :hasRiskFactor ;
        owl:someValuesFrom ?rfClass
      ] .
      OPTIONAL {{ ?rfInd rdfs:label ?rfLbl . }}
    }}
    GROUP BY ?cond
    """
    rows, _ = run_sparql_select(query)
    mapping: dict[str, list[str]] = {}
    for r in rows:
        cid = strip_base_iri(r.get("cond"))
        rfs = [x.strip() for x in r.get("matchedRFs", "").split("||") if x.strip()]
        if cid and rfs:
            mapping[cid] = sorted(set(rfs))
    return mapping


def score_conditions_by_signs(
    sign_codes: list[str],
    possible_codes: list[str] | None = None,
    sex: str | None = None,
    risk_factors: list[str] | None = None,
    limit: int = 12,
) -> tuple[list[dict[str, Any]], str]:
    """
    Query inti SPARQL: hitung kecocokan gejala terhadap seluruh 85 kondisi (>=10 ciri),
    mendukung bobot penuh untuk gejala 'Ya, Jelas' (sign_codes) dan bobot setengah
    untuk gejala 'Kadang / Ragu-ragu' (possible_codes), filter jenis kelamin, serta boost faktor risiko.
    """
    yes_codes = [sanitize_sign_code(c) for c in dict.fromkeys(sign_codes)]
    maybe_codes = [
        sanitize_sign_code(c)
        for c in dict.fromkeys(possible_codes or [])
        if sanitize_sign_code(c) not in set(yes_codes)
    ]
    all_codes = yes_codes + maybe_codes
    if not all_codes:
        return [], "none"

    values_str = " ".join(f'"{c}"' for c in all_codes)
    query = f"""
    SELECT ?cond
           (SAMPLE(?lbl) AS ?label)
           (SAMPLE(?urgLbl) AS ?urgency)
           ?totalSigns
           (GROUP_CONCAT(DISTINCT ?coreCode; SEPARATOR=", ") AS ?matchedCoreCodes)
           (GROUP_CONCAT(DISTINCT ?suppCode; SEPARATOR=", ") AS ?matchedSuppCodes)
           (SAMPLE(?def) AS ?definition)
           (SAMPLE(?gp) AS ?goldenPeriodNote)
    WHERE {{
      {{
        SELECT ?cond (COUNT(DISTINCT ?allSign) AS ?totalSigns)
        WHERE {{
          ?cond rdfs:subClassOf [
            a owl:Restriction ;
            owl:onProperty ?pAll ;
            owl:hasValue ?allSign
          ] .
          FILTER(?pAll IN (:hasCoreSign, :hasSupportingSign))
        }}
        GROUP BY ?cond
      }}
      VALUES ?inputCode {{ {values_str} }}
      ?sign :signCode ?inputCode .
      {{
        ?cond rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :hasCoreSign ; owl:hasValue ?sign ] .
        BIND(?inputCode AS ?coreCode)
      }}
      UNION
      {{
        ?cond rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :hasSupportingSign ; owl:hasValue ?sign ] .
        BIND(?inputCode AS ?suppCode)
      }}
      OPTIONAL {{ ?cond rdfs:label ?lbl . }}
      OPTIONAL {{ ?cond skos:definition ?def . }}
      OPTIONAL {{ ?cond :goldenPeriodNote ?gp . }}
      OPTIONAL {{
        ?cond rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :hasUrgency ; owl:hasValue ?urg ] .
        ?urg rdfs:label ?urgLbl .
      }}
    }}
    GROUP BY ?cond ?totalSigns
    """
    rows, mode = run_sparql_select(query)
    rf_matches = _fetch_risk_factor_condition_matches(risk_factors or [])

    yes_set = set(yes_codes)
    maybe_set = set(maybe_codes)
    sex_norm = (sex or "").strip().lower()
    results = []

    for r in rows:
        cid = strip_base_iri(r.get("cond"))
        if sex_norm in ("male", "sex_male", "laki-laki", "l") and cid in FEMALE_ONLY_CONDITIONS:
            continue
        if sex_norm in ("female", "sex_female", "perempuan", "p") and cid in MALE_ONLY_CONDITIONS:
            continue

        core_hits = [c.strip() for c in r.get("matchedCoreCodes", "").split(",") if c.strip()]
        supp_hits = [c.strip() for c in r.get("matchedSuppCodes", "").split(",") if c.strip()]

        core_yes = [c for c in core_hits if c in yes_set]
        core_maybe = [c for c in core_hits if c in maybe_set]
        supp_yes = [c for c in supp_hits if c in yes_set]
        supp_maybe = [c for c in supp_hits if c in maybe_set]

        ts = int(r.get("totalSigns", "1"))
        mc = len(core_yes)
        ms = len(supp_yes)
        maybe_count = len(core_maybe) + len(supp_maybe)
        effective_matched = mc + ms + (0.5 * maybe_count)
        total_matched = mc + ms + maybe_count
        pct = min(100.0, round((effective_matched * 100.0) / ts, 1))

        matched_rfs = rf_matches.get(cid, [])
        rf_boost = len(matched_rfs) * 2
        # Bobot: Core Ya = 2.0, Core Kadang = 1.0, Supp Ya = 1.0, Supp Kadang = 0.5 + Risk Boost
        ws = round((mc * 2.0) + (len(core_maybe) * 1.0) + (ms * 1.0) + (len(supp_maybe) * 0.5) + rf_boost, 1)

        if pct >= 55 and mc >= 3:
            likelihood = "Tinggi (Sangat Mungkin)"
        elif pct >= 30 or mc >= 2:
            likelihood = "Sedang (Kemungkinan)"
        else:
            likelihood = "Rendah (Perlu Pantauan)"

        results.append({
            "condition_id": cid,
            "label": r.get("label") or cid,
            "definition": r.get("definition", ""),
            "default_urgency": r.get("urgency") or "Routine",
            "golden_period_note": r.get("goldenPeriodNote") or None,
            "matched_core": mc,
            "matched_supporting": ms,
            "matched_possible": maybe_count,
            "total_matched": total_matched,
            "total_signs": ts,
            "match_percent": pct,
            "risk_factor_boost": rf_boost,
            "matched_risk_factors": matched_rfs,
            "weighted_score": ws,
            "likelihood": likelihood,
            "matched_codes": sorted(set(core_yes + supp_yes)),
            "matched_possible_codes": sorted(set(core_maybe + supp_maybe)),
        })

    results.sort(key=lambda x: (x["weighted_score"], x["match_percent"], x["matched_core"]), reverse=True)
    return results[: int(limit)], mode


def fetch_referral_pathway(start_professional: str | None = None) -> tuple[list[dict[str, str]], str]:
    """Ambil jalur rujukan profesional berjenjang (refersTo) dari faskes primer hingga spesialis/terapis."""
    filter_start = ""
    if start_professional:
        sp = sanitize_local_name(start_professional)
        filter_start = f"VALUES ?asal {{ :{sp} }}"
    else:
        filter_start = "VALUES ?asal { :NurseMidwifePosyanduCadre :Pediatrician }"

    query = f"""
    SELECT ?asal ?asalLabel ?tujuan1 ?tujuan1Label ?tujuan2 ?tujuan2Label
    WHERE {{
      {filter_start}
      ?asal rdfs:label ?asalLabel .
      ?asal rdfs:subClassOf [
        a owl:Restriction ;
        owl:onProperty :refersTo ;
        owl:someValuesFrom ?tujuan1
      ] .
      ?tujuan1 rdfs:label ?tujuan1Label .
      OPTIONAL {{
        ?tujuan1 rdfs:subClassOf [
          a owl:Restriction ;
          owl:onProperty :refersTo ;
          owl:someValuesFrom ?tujuan2
        ] .
        ?tujuan2 rdfs:label ?tujuan2Label .
      }}
    }}
    ORDER BY ?asalLabel ?tujuan1Label ?tujuan2Label
    """
    rows, mode = run_sparql_select(query)
    items = [
        {
            "from_id": strip_base_iri(r.get("asal")),
            "from_label": r.get("asalLabel", ""),
            "to_id": strip_base_iri(r.get("tujuan1")),
            "to_label": r.get("tujuan1Label", ""),
            "next_id": strip_base_iri(r.get("tujuan2")) or None,
            "next_label": r.get("tujuan2Label") or None,
        }
        for r in rows
    ]
    return items, mode


def fetch_ontology_stats() -> tuple[dict[str, int], str]:
    """Statistik ringkas isi basis pengetahuan di Fuseki/rdflib untuk dashboard/demo."""
    q_conds = "SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE { ?c rdfs:subClassOf+ :DisabilityCondition . FILTER(?c != :StrongSignProfileCondition) }"
    q_signs = "SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s :signCode ?code }"
    q_cases = "SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE { ?c a :ChildCase }"
    q_user_cases = f'SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE {{ ?c a :ChildCase . FILTER(STRSTARTS(STR(?c), "{BASE_IRI}Child_Web_")) }}'
    q_swrl = "SELECT (COUNT(DISTINCT ?r) AS ?n) WHERE { ?r a <http://www.w3.org/2003/11/swrl#Imp> }"

    r_co, mode = run_sparql_select(q_conds)
    r_sg, _ = run_sparql_select(q_signs)
    r_ca, _ = run_sparql_select(q_cases)
    r_uc, _ = run_sparql_select(q_user_cases)
    r_sw, _ = run_sparql_select(q_swrl)

    if mode == "local_rdflib_fallback":
        total_triples = len(_get_local_graph())
    else:
        r_tr, _ = run_sparql_select("SELECT (COUNT(?s) AS ?n) WHERE { ?s ?p ?o }")
        total_triples = int(r_tr[0]["n"]) if r_tr else 0

    return {
        "total_triples": total_triples,
        "total_conditions": int(r_co[0]["n"]) if r_co else 0,
        "total_signs": int(r_sg[0]["n"]) if r_sg else 0,
        "total_child_cases": int(r_ca[0]["n"]) if r_ca else 0,
        "total_user_history_cases": int(r_uc[0]["n"]) if r_uc else 0,
        "total_swrl_rules": int(r_sw[0]["n"]) if r_sw else 0,
    }, mode


def fetch_followup_signs(condition_id: str, observed_codes: list[str]) -> list[dict[str, str]]:
    """Negation-as-failure (FILTER NOT EXISTS): cari gejala inti kondisi yang BELUM dilaporkan orang tua."""
    cid = sanitize_local_name(condition_id)
    clean_codes = [sanitize_sign_code(c) for c in dict.fromkeys(observed_codes)]
    filter_clause = ""
    if clean_codes:
        vals = ", ".join(f'"{c}"' for c in clean_codes)
        filter_clause = f"FILTER(?code NOT IN ({vals}))"

    query = f"""
    SELECT ?role ?code (SAMPLE(?def) AS ?definition)
    WHERE {{
      :{cid} rdfs:subClassOf [
        a owl:Restriction ;
        owl:onProperty ?prop ;
        owl:hasValue ?s
      ] .
      FILTER(?prop IN (:hasCoreSign, :hasSupportingSign))
      BIND(IF(?prop = :hasCoreSign, "core", "supporting") AS ?role)
      ?s :signCode ?code .
      {filter_clause}
      OPTIONAL {{ ?s skos:definition ?def . }}
    }}
    GROUP BY ?role ?code
    ORDER BY ?role ?code
    LIMIT 6
    """
    rows, _ = run_sparql_select(query)
    return [
        {"code": r["code"], "role": r["role"], "definition": r.get("definition", "")}
        for r in rows
    ]


# ==============================================================================
# HISTORY PERSISTENCE KE ONTOLOGI (SPARQL INSERT DATA KE FUSEKI + BACKUP .TTL)
# ==============================================================================

def save_child_case_to_ontology(
    *,
    child_name: str,
    sex: str | None,
    age_months: int,
    onset_age_months: int | None,
    duration_months: int | None,
    gestational_age_weeks: int | None,
    settings_count: int | None,
    observed_signs: list[str],
    risk_factors: list[str],
    inferred_classes: list[str],
    urgency_individuals: list[str],
    recommended_assessments: list[str],
    needs_multidisciplinary: bool,
    summary_note: str,
) -> dict[str, Any]:
    """
    Simpan input kasus anak + hasil inferensi sebagai NamedIndividual baru
    pada class :ChildCase ke Fuseki (SPARQL INSERT DATA) dan cases_history.ttl.
    """
    now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    ts_slug = datetime.now().strftime("%Y%m%d_%H%M%S")
    name_slug = re.sub(r"[^A-Za-z0-9]+", "_", child_name.strip()).strip("_")[:20] or "Anon"
    case_id = f"Child_Web_{ts_slug}_{name_slug}"

    triples: list[str] = [
        f":{case_id} a owl:NamedIndividual , :ChildCase .",
        f':{case_id} rdfs:label "{escape_ttl_literal(child_name)} ({case_id})"@id .',
        f':{case_id} :childName "{escape_ttl_literal(child_name)}" .',
        f':{case_id} :recordedAt "{now_iso}"^^xsd:dateTime .',
        f':{case_id} :patientAgeMonths "{int(age_months)}"^^xsd:integer .',
        f':{case_id} :caseSummaryNote "{escape_ttl_literal(summary_note)}" .',
        f':{case_id} skos:definition "Riwayat skrining orang tua untuk {escape_ttl_literal(child_name)} (usia {int(age_months)} bulan)."@id .',
    ]

    if sex in ("Male", "Female", "Sex_Male", "Sex_Female"):
        sex_ind = sex if sex.startswith("Sex_") else f"Sex_{sex}"
        triples.append(f":{case_id} :hasSex :{sex_ind} .")
    if onset_age_months is not None:
        triples.append(f':{case_id} :onsetAgeMonths "{int(onset_age_months)}"^^xsd:integer .')
    if duration_months is not None:
        triples.append(f':{case_id} :symptomDurationMonths "{int(duration_months)}"^^xsd:integer .')
    if gestational_age_weeks is not None:
        triples.append(f':{case_id} :gestationalAgeWeeks "{int(gestational_age_weeks)}"^^xsd:integer .')
    if settings_count is not None:
        triples.append(f':{case_id} :observedSettingsCount "{int(settings_count)}"^^xsd:integer .')
    if needs_multidisciplinary:
        triples.append(f':{case_id} :needsMultidisciplinaryReview "true"^^xsd:boolean .')

    for code in dict.fromkeys(observed_signs):
        c = sanitize_sign_code(code)
        triples.append(f":{case_id} :hasObservedSign :Sign_{c} .")

    for rf in dict.fromkeys(risk_factors):
        rf_clean = sanitize_local_name(rf)
        triples.append(f":{case_id} :childHasRiskFactor :{rf_clean} .")

    for cls_name in dict.fromkeys(inferred_classes):
        cls_clean = sanitize_local_name(cls_name)
        triples.append(f":{case_id} a :{cls_clean} .")

    for urg in dict.fromkeys(urgency_individuals):
        urg_clean = sanitize_local_name(urg)
        triples.append(f":{case_id} :hasUrgency :{urg_clean} .")

    for inst in dict.fromkeys(recommended_assessments):
        inst_clean = sanitize_local_name(inst)
        triples.append(f":{case_id} :recommendsAssessment :{inst_clean} .")

    block = "\n  ".join(triples)
    update_sparql = f"INSERT DATA {{\n  {block}\n}}"
    storage_mode = run_sparql_update(update_sparql)

    # Backup permanen ke ontology/cases_history.ttl agar bisa dibuka langsung di Protégé juga!
    _append_to_history_ttl(case_id, triples)

    return {
        "case_id": case_id,
        "case_iri": f"{BASE_IRI}{case_id}",
        "recorded_at": now_iso,
        "storage_mode": storage_mode,
        "triples_inserted": len(triples),
    }


def _append_to_history_ttl(case_id: str, triples: list[str]) -> None:
    """Simpan salinan Turtle lokal di cases_history.ttl (otomatis fallback ke /tmp jika read-only)."""
    target = HISTORY_TTL_PATH
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            header = (
                f"@prefix : <{BASE_IRI}> .\n"
                "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
                "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n"
                "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
                "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
                "@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n\n"
            )
            target.write_text(header, encoding="utf-8")

        with target.open("a", encoding="utf-8") as f:
            f.write(f"# --- {case_id} ---\n")
            for t in triples:
                f.write(t + "\n")
            f.write("\n")
    except OSError:
        # Fallback aman untuk serverless read-only filesystem
        tmp_target = Path("/tmp/cases_history.ttl")
        if not tmp_target.exists():
            tmp_target.write_text(f"@prefix : <{BASE_IRI}> .\n\n", encoding="utf-8")
        with tmp_target.open("a", encoding="utf-8") as f:
            f.write(f"# --- {case_id} ---\n")
            for t in triples:
                f.write(t + "\n")
            f.write("\n")


def fetch_case_history(only_user_cases: bool = False) -> tuple[list[dict[str, Any]], str]:
    """Ambil daftar riwayat ChildCase yang tersimpan di Fuseki/ontologi."""
    filter_user = (
        f'FILTER(STRSTARTS(STR(?child), "{BASE_IRI}Child_Web_"))'
        if only_user_cases
        else ""
    )
    query = f"""
    SELECT ?child
           (SAMPLE(?cname) AS ?childName)
           (SAMPLE(?recAt) AS ?recordedAt)
           (SAMPLE(?sexLbl) AS ?sex)
           (SAMPLE(?age) AS ?ageMonths)
           (SAMPLE(?onset) AS ?onsetMonths)
           (SAMPLE(?dur) AS ?durationMonths)
           (SAMPLE(?gest) AS ?gestWeeks)
           (SAMPLE(?set) AS ?settings)
           (SAMPLE(?md) AS ?needsMultidisciplinary)
           (SAMPLE(?sum) AS ?summaryNote)
           (SAMPLE(?def) AS ?definition)
           (GROUP_CONCAT(DISTINCT ?code; SEPARATOR=", ") AS ?observedSigns)
           (GROUP_CONCAT(DISTINCT ?rfLbl; SEPARATOR=", ") AS ?riskFactors)
           (GROUP_CONCAT(DISTINCT ?urgLbl; SEPARATOR=", ") AS ?urgencies)
           (GROUP_CONCAT(DISTINCT ?clsName; SEPARATOR=", ") AS ?inferredClasses)
    WHERE {{
      ?child a :ChildCase .
      {filter_user}
      OPTIONAL {{ ?child :childName ?cname . }}
      OPTIONAL {{ ?child :recordedAt ?recAt . }}
      OPTIONAL {{ ?child :hasSex ?sx . ?sx rdfs:label ?sexLbl . }}
      OPTIONAL {{ ?child :patientAgeMonths ?age . }}
      OPTIONAL {{ ?child :onsetAgeMonths ?onset . }}
      OPTIONAL {{ ?child :symptomDurationMonths ?dur . }}
      OPTIONAL {{ ?child :gestationalAgeWeeks ?gest . }}
      OPTIONAL {{ ?child :observedSettingsCount ?set . }}
      OPTIONAL {{ ?child :needsMultidisciplinaryReview ?md . }}
      OPTIONAL {{ ?child :caseSummaryNote ?sum . }}
      OPTIONAL {{ ?child skos:definition ?def . }}
      OPTIONAL {{ ?child :hasObservedSign ?sg . ?sg :signCode ?code . }}
      OPTIONAL {{ ?child :childHasRiskFactor ?rf . ?rf rdfs:label ?rfLbl . }}
      OPTIONAL {{ ?child :hasUrgency ?ug . ?ug rdfs:label ?urgLbl . }}
      OPTIONAL {{
        ?child a ?cls .
        FILTER(?cls NOT IN (:ChildCase, owl:NamedIndividual))
        BIND(STRAFTER(STR(?cls), "#") AS ?clsName)
      }}
    }}
    GROUP BY ?child
    """
    rows, mode = run_sparql_select(query)
    items = []
    for r in rows:
        cid = strip_base_iri(r.get("child"))
        items.append({
            "case_id": cid,
            "is_user_case": cid.startswith("Child_Web_"),
            "child_name": r.get("childName") or cid,
            "recorded_at": r.get("recordedAt") or None,
            "sex": r.get("sex") or None,
            "age_months": int(r["ageMonths"]) if r.get("ageMonths") else None,
            "onset_age_months": int(r["onsetMonths"]) if r.get("onsetMonths") else None,
            "duration_months": int(r["durationMonths"]) if r.get("durationMonths") else None,
            "gestational_age_weeks": int(r["gestWeeks"]) if r.get("gestWeeks") else None,
            "settings_count": int(r["settings"]) if r.get("settings") else None,
            "needs_multidisciplinary": r.get("needsMultidisciplinary", "false").lower() == "true",
            "observed_signs": [x.strip() for x in r.get("observedSigns", "").split(",") if x.strip()],
            "risk_factors": [x.strip() for x in r.get("riskFactors", "").split(",") if x.strip()],
            "urgencies": [x.strip() for x in r.get("urgencies", "").split(",") if x.strip()],
            "inferred_classes": [x.strip() for x in r.get("inferredClasses", "").split(",") if x.strip()],
            "summary_note": r.get("summaryNote") or r.get("definition") or "",
        })
    items.sort(key=lambda x: (x["recorded_at"] or "", x["case_id"]), reverse=True)
    return items, mode


def delete_case_from_ontology(case_id: str) -> str:
    """Hapus 1 individual ChildCase dari Fuseki (khusus kasus demo Child_Web_*)."""
    cid = sanitize_local_name(case_id)
    if not cid.startswith("Child_Web_"):
        raise ValueError("Hanya kasus riwayat input pengguna (Child_Web_*) yang boleh dihapus.")
    return run_sparql_update(f"DELETE WHERE {{ :{cid} ?p ?o . }}")


def export_ontology_turtle() -> tuple[str, str]:
    """Unduh seluruh ontologi terbaru (termasuk riwayat anak yang diinput) dalam format Turtle."""
    try:
        resp = httpx.get(
            DATA_ENDPOINT,
            headers={"Accept": "text/turtle"},
            timeout=15.0,
        )
        resp.raise_for_status()
        return resp.text, "fuseki"
    except Exception:
        base_ttl = TTL_PATH.read_text(encoding="utf-8") if TTL_PATH.exists() else ""
        hist_ttl = HISTORY_TTL_PATH.read_text(encoding="utf-8") if HISTORY_TTL_PATH.exists() else ""
        if hist_ttl:
            # Strip duplicate @prefix lines from history file before concatenating
            hist_body = "\n".join(
                line for line in hist_ttl.splitlines() if not line.startswith("@prefix")
            )
            return base_ttl + "\n\n# === USER CASE HISTORY ===\n" + hist_body, "local_files"
        return base_ttl, "local_files"
