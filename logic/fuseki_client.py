"""Client Apache Jena Fuseki (SPARQL Query + SPARQL Update INSERT DATA) dengan fallback lokal rdflib super-cepat."""

from __future__ import annotations

import os
import re
import threading
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

BASE_IRI = "http://www.semanticweb.org/ontologies/special-needs-disability#"
FUSEKI_ENV_SET = bool(os.getenv("FUSEKI_URL"))
FUSEKI_BASE_URL = os.getenv("FUSEKI_URL", "http://localhost:3030").rstrip("/")
FUSEKI_DATASET = os.getenv("FUSEKI_DATASET", "abk")
IS_VERCEL = bool(os.getenv("VERCEL"))

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")
SUPABASE_TABLE = os.getenv("SUPABASE_TABLE", "child_cases")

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

_GRAPH_LOCK = threading.RLock()
_local_graph = None
_local_index = None
_rdflib_patched = False
_static_cache: dict[str, Any] = {}

# Cache negatif singkat agar mode lokal tanpa Fuseki tidak menunggu timeout tiap request
_FUSEKI_NEGATIVE_TTL_SEC = 15.0
_fuseki_unavailable_until = 0.0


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


def _safe_int(val: Any) -> int | None:
    if val is None:
        return None
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return None


def _should_try_fuseki() -> bool:
    """Tentukan apakah perlu mencoba koneksi ke Fuseki atau langsung pakai mode lokal."""
    if IS_VERCEL and not FUSEKI_ENV_SET:
        return False
    return time.monotonic() >= _fuseki_unavailable_until


def _mark_fuseki_unavailable() -> None:
    global _fuseki_unavailable_until
    _fuseki_unavailable_until = time.monotonic() + _FUSEKI_NEGATIVE_TTL_SEC


def _mark_fuseki_available() -> None:
    global _fuseki_unavailable_until
    _fuseki_unavailable_until = 0.0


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


def _supabase_enabled() -> bool:
    return bool(SUPABASE_URL and SUPABASE_KEY)


def _supabase_headers() -> dict[str, str]:
    return {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
    }


def _supabase_ttl_header() -> str:
    return (
        f"@prefix : <{BASE_IRI}> .\n"
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n"
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
        "@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n\n"
    )


def _supabase_insert_case(case_id: str, triples_text: str) -> tuple[bool, str | None]:
    if not _supabase_enabled():
        return False, "SUPABASE_URL/SUPABASE_KEY belum diset"
    try:
        resp = httpx.post(
            f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLE}",
            headers={**_supabase_headers(), "Prefer": "return=minimal"},
            json={"case_id": case_id, "turtle_triples": triples_text},
            timeout=6.0,
        )
        resp.raise_for_status()
        return True, None
    except Exception as exc:
        return False, str(exc)


def _supabase_fetch_cases_ttl() -> str:
    if not _supabase_enabled():
        return ""
    try:
        resp = httpx.get(
            f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLE}",
            headers=_supabase_headers(),
            params={"select": "case_id,turtle_triples", "order": "created_at.asc"},
            timeout=8.0,
        )
        resp.raise_for_status()
        rows = resp.json() or []
        if not rows:
            return ""
        parts = [_supabase_ttl_header()]
        for row in rows:
            cid = row.get("case_id", "")
            body = row.get("turtle_triples", "")
            if body:
                parts.append(f"# --- {cid} ---\n{body}\n")
        return "\n".join(parts)
    except Exception:
        return ""


def _supabase_delete_case(case_id: str) -> bool:
    if not _supabase_enabled():
        return False
    try:
        resp = httpx.delete(
            f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLE}",
            headers=_supabase_headers(),
            params={"case_id": f"eq.{case_id}"},
            timeout=6.0,
        )
        resp.raise_for_status()
        return True
    except Exception:
        return False


def _get_local_graph():
    """Muat graf lokal rdflib sekali secara thread-safe sebagai fallback bila Fuseki tidak aktif."""
    global _local_graph
    if _local_graph is not None:
        return _local_graph
    with _GRAPH_LOCK:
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
            try:
                g.parse(str(HISTORY_TTL_PATH), format="turtle")
            except Exception:
                pass
        if _supabase_enabled():
            supa_ttl = _supabase_fetch_cases_ttl()
            if supa_ttl:
                try:
                    g.parse(data=supa_ttl, format="turtle")
                except Exception:
                    pass
        _local_graph = g
        return _local_graph


class _LocalOntologyIndex:
    """
    Indeks graf RDF in-memory (dibangun sekali dalam ~20 ms dari rdflib.Graph).

    Menghindari evaluasi SPARQL Cartesian-product (7-15 OPTIONAL + subClassOf+)
    pada engine Python rdflib yang lambat di Vercel Serverless, sehingga seluruh
    query read-only selesai dalam <15 ms tanpa pernah timeout.
    """

    def __init__(self, g) -> None:
        from rdflib import BNode, Literal, Namespace, URIRef
        from rdflib.namespace import OWL, RDF, RDFS, SKOS

        self.NS = Namespace(BASE_IRI)
        self.RDF = RDF
        self.RDFS = RDFS
        self.OWL = OWL
        self.SKOS = SKOS
        self.OBO_XREF = URIRef("http://www.geneontology.org/formats/oboInOwl#hasDbXref")
        self.SWRL_IMP = URIRef("http://www.w3.org/2003/11/swrl#Imp")

        self.subclasses: dict[Any, set[Any]] = defaultdict(set)
        self.superclasses: dict[Any, set[Any]] = defaultdict(set)
        self.types_of: dict[Any, set[Any]] = defaultdict(set)
        self.instances_of: dict[Any, set[Any]] = defaultdict(set)

        self.labels: dict[Any, list[Any]] = defaultdict(list)
        self.alt_labels: dict[Any, list[str]] = defaultdict(list)
        self.definitions: dict[Any, list[str]] = defaultdict(list)
        self.xrefs: dict[Any, list[str]] = defaultdict(list)
        self.see_also: dict[Any, list[str]] = defaultdict(list)
        self.evidence_level: dict[Any, str] = {}
        self.golden_period: dict[Any, str] = {}

        self.sign_code: dict[Any, str] = {}
        self.code_to_sign: dict[str, Any] = {}
        self.is_red_flag: dict[Any, bool] = {}
        self.milestone_max_age: dict[Any, int] = {}
        self.direct_urgency: dict[Any, Any] = {}

        raw_bnode_subclasses: dict[Any, list[Any]] = defaultdict(list)
        bnode_is_restriction: set[Any] = set()
        bnode_on_prop: dict[Any, Any] = {}
        bnode_has_value: dict[Any, Any] = {}
        bnode_some_values: dict[Any, Any] = {}

        p_sign_code = self.NS.signCode
        p_is_rf = self.NS.isRedFlag
        p_mile = self.NS.milestoneMaxAgeMonths
        p_urg = self.NS.hasUrgency
        p_ev = self.NS.evidenceLevel
        p_gp = self.NS.goldenPeriodNote

        for s, p, o in g.triples((None, None, None)):
            if p == RDFS.subClassOf:
                if isinstance(o, BNode):
                    raw_bnode_subclasses[s].append(o)
                elif isinstance(s, URIRef) and isinstance(o, URIRef):
                    self.subclasses[o].add(s)
                    self.superclasses[s].add(o)
            elif p == RDF.type:
                if isinstance(s, BNode) and o == OWL.Restriction:
                    bnode_is_restriction.add(s)
                else:
                    self.types_of[s].add(o)
                    self.instances_of[o].add(s)
            elif p == OWL.onProperty and isinstance(s, BNode):
                bnode_on_prop[s] = o
            elif p == OWL.hasValue and isinstance(s, BNode):
                bnode_has_value[s] = o
            elif p == OWL.someValuesFrom and isinstance(s, BNode):
                bnode_some_values[s] = o
            elif p == RDFS.label and isinstance(o, Literal):
                self.labels[s].append(o)
            elif p == SKOS.altLabel:
                txt = str(o).strip()
                if txt:
                    self.alt_labels[s].append(txt)
            elif p == SKOS.definition:
                txt = str(o).strip()
                if txt:
                    self.definitions[s].append(txt)
            elif p == self.OBO_XREF:
                txt = str(o).strip()
                if txt:
                    self.xrefs[s].append(txt)
            elif p == RDFS.seeAlso:
                txt = str(o).strip()
                if txt:
                    self.see_also[s].append(txt)
            elif p == p_ev:
                self.evidence_level[s] = str(o)
            elif p == p_gp:
                self.golden_period[s] = str(o)
            elif p == p_sign_code:
                code = str(o).strip()
                self.sign_code[s] = code
                self.code_to_sign[code] = s
            elif p == p_is_rf:
                self.is_red_flag[s] = str(o).strip().lower() == "true"
            elif p == p_mile:
                iv = _safe_int(o)
                if iv is not None:
                    self.milestone_max_age[s] = iv
            elif p == p_urg and isinstance(s, URIRef):
                self.direct_urgency[s] = o

        # Resolve seluruh owl:Restriction per kelas
        self.class_restrictions: dict[Any, list[tuple[Any, str, Any]]] = defaultdict(list)
        for cls, bnodes in raw_bnode_subclasses.items():
            for bn in bnodes:
                if bn not in bnode_is_restriction:
                    continue
                prop = bnode_on_prop.get(bn)
                if prop is None:
                    continue
                if bn in bnode_has_value:
                    self.class_restrictions[cls].append((prop, "hasValue", bnode_has_value[bn]))
                if bn in bnode_some_values:
                    self.class_restrictions[cls].append((prop, "someValuesFrom", bnode_some_values[bn]))

        # Prekomputasi daftar DisabilityCondition & pemetaan gejala/faktor risiko
        self.disability_conditions: list[Any] = [
            c
            for c in self.descendants(self.NS.DisabilityCondition)
            if c != self.NS.StrongSignProfileCondition
        ]

        self.condition_core_signs: dict[Any, set[Any]] = defaultdict(set)
        self.condition_supp_signs: dict[Any, set[Any]] = defaultdict(set)
        self.code_to_cond_roles: dict[str, list[tuple[Any, str]]] = defaultdict(list)

        p_core = self.NS.hasCoreSign
        p_supp = self.NS.hasSupportingSign
        for cond, restrs in self.class_restrictions.items():
            for prop, kind, target in restrs:
                if kind != "hasValue":
                    continue
                if prop == p_core:
                    self.condition_core_signs[cond].add(target)
                elif prop == p_supp:
                    self.condition_supp_signs[cond].add(target)

        for cond in set(self.condition_core_signs.keys()) | set(self.condition_supp_signs.keys()):
            for sign_uri in self.condition_core_signs.get(cond, ()):
                code = self.sign_code.get(sign_uri)
                if code:
                    self.code_to_cond_roles[code].append((cond, "core"))
            for sign_uri in self.condition_supp_signs.get(cond, ()):
                code = self.sign_code.get(sign_uri)
                if code:
                    self.code_to_cond_roles[code].append((cond, "supporting"))

        self.rf_class_to_conditions: dict[Any, set[Any]] = defaultdict(set)
        p_has_rf = self.NS.hasRiskFactor
        for cond in self.disability_conditions:
            for anc in self.ancestors_self(cond):
                for prop, kind, target in self.class_restrictions.get(anc, ()):
                    if prop == p_has_rf and kind == "someValuesFrom":
                        self.rf_class_to_conditions[target].add(cond)

        self.swrl_rule_count: int = len(self.instances_of.get(self.SWRL_IMP, ()))

    def get_label(self, node: Any, prefer_en: bool = False) -> str:
        lits = self.labels.get(node)
        if not lits:
            return ""
        if prefer_en:
            for lit in lits:
                lang = getattr(lit, "language", None)
                if lang in (None, "", "en"):
                    return str(lit)
            return ""
        for lit in lits:
            lang = getattr(lit, "language", None)
            if lang in (None, "", "en", "id"):
                return str(lit)
        return str(lits[0])

    def descendants(self, root: Any) -> set[Any]:
        """Transitive closure rdfs:subClassOf+."""
        visited: set[Any] = set()
        stack = list(self.subclasses.get(root, ()))
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            for child in self.subclasses.get(cur, ()):
                if child not in visited:
                    stack.append(child)
        return visited

    def ancestors_self(self, node: Any) -> set[Any]:
        """Reflexive-transitive closure rdfs:subClassOf*."""
        visited: set[Any] = {node}
        stack = [node]
        while stack:
            cur = stack.pop()
            for parent in self.superclasses.get(cur, ()):
                if parent not in visited:
                    visited.add(parent)
                    stack.append(parent)
        return visited


def _get_local_index() -> _LocalOntologyIndex:
    global _local_index
    if _local_index is not None:
        return _local_index
    with _GRAPH_LOCK:
        if _local_index is not None:
            return _local_index
        g = _get_local_graph()
        _local_index = _LocalOntologyIndex(g)
        return _local_index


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
            _mark_fuseki_available()
            return {
                "connected": True,
                "mode": "fuseki",
                "endpoint": SPARQL_ENDPOINT,
                "triples": triples,
            }
        except Exception as exc:
            _mark_fuseki_unavailable()
            err_msg = str(exc)
    else:
        err_msg = "FUSEKI_URL tidak diset di Vercel; memakai mode lokal rdflib."

    try:
        g = _get_local_graph()
        _get_local_index()
        return {
            "connected": False,
            "mode": "local_rdflib_fallback",
            "ttl_exists": TTL_PATH.exists(),
            "triples": len(g),
            "supabase_enabled": _supabase_enabled(),
            "note": err_msg,
        }
    except Exception as exc2:
        return {
            "connected": False,
            "mode": "error",
            "ttl_exists": TTL_PATH.exists(),
            "error": str(exc2),
        }


def _run_fuseki_select(query: str) -> list[dict[str, str]]:
    """Jalankan SPARQL SELECT langsung ke Apache Jena Fuseki (raise bila gagal)."""
    full_query = query if "PREFIX :" in query else PREFIXES + "\n" + query
    resp = httpx.post(
        SPARQL_ENDPOINT,
        data={"query": full_query},
        headers={"Accept": "application/sparql-results+json"},
        timeout=10.0,
    )
    resp.raise_for_status()
    data = resp.json()
    _mark_fuseki_available()
    rows: list[dict[str, str]] = []
    for binding in data.get("results", {}).get("bindings", []):
        rows.append({k: v.get("value", "") for k, v in binding.items()})
    return rows


def run_sparql_select(query: str) -> tuple[list[dict[str, str]], str]:
    """
    Jalankan SPARQL SELECT ke Fuseki. Jika Fuseki offline (atau di Vercel tanpa FUSEKI_URL),
    otomatis jalankan di rdflib lokal.
    """
    full_query = query if "PREFIX :" in query else PREFIXES + "\n" + query
    if _should_try_fuseki():
        try:
            return _run_fuseki_select(full_query), "fuseki"
        except Exception:
            _mark_fuseki_unavailable()

    g = _get_local_graph()
    with _GRAPH_LOCK:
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
    if _should_try_fuseki():
        try:
            resp = httpx.post(
                UPDATE_ENDPOINT,
                data={"update": full_update},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=10.0,
            )
            resp.raise_for_status()
            _mark_fuseki_available()
            return "fuseki"
        except Exception:
            _mark_fuseki_unavailable()

    g = _get_local_graph()
    with _GRAPH_LOCK:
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


def _local_fetch_all_signs() -> list[dict[str, Any]]:
    cached = _static_cache.get("all_signs")
    if cached is not None:
        return cached
    idx = _get_local_index()
    items: list[dict[str, Any]] = []
    for cat in idx.subclasses.get(idx.NS.Sign, ()):
        cat_label = idx.get_label(cat, prefer_en=True)
        if not cat_label:
            continue
        cat_id = strip_base_iri(str(cat))
        for sign in idx.instances_of.get(cat, ()):
            code = idx.sign_code.get(sign)
            if not code:
                continue
            num_part = int(code[1:]) if len(code) > 1 and code[1:].isdigit() else 0
            urg_node = idx.direct_urgency.get(sign)
            urg_lbl = idx.get_label(urg_node) if urg_node is not None else ""
            hpo_codes = sorted({x for x in idx.xrefs.get(sign, ()) if x.startswith("HP:")})
            items.append({
                "id": strip_base_iri(str(sign)),
                "code": code,
                "sort_key": (code[:1], num_part),
                "category_id": cat_id,
                "category_label": cat_label,
                "category_label_id": SIGN_CATEGORY_LABELS_ID.get(cat_id, cat_label),
                "definition": idx.definitions[sign][0] if idx.definitions.get(sign) else "",
                "is_red_flag": bool(idx.is_red_flag.get(sign, False)),
                "milestone_max_age_months": idx.milestone_max_age.get(sign),
                "default_urgency": urg_lbl or None,
                "hpo_codes": hpo_codes,
            })
    items.sort(key=lambda x: (x["category_label"], x["sort_key"]))
    for it in items:
        it.pop("sort_key", None)
    _static_cache["all_signs"] = items
    return items


def fetch_all_signs() -> tuple[list[dict[str, Any]], str]:
    if _should_try_fuseki():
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
        try:
            rows = _run_fuseki_select(query)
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
                    "milestone_max_age_months": _safe_int(r.get("milestoneMaxAgeMonths")),
                    "default_urgency": r.get("defaultUrgency") or None,
                    "hpo_codes": [c.strip() for c in r.get("hpoCodes", "").split(",") if c.strip()],
                })
            items.sort(key=lambda x: (x["category_label"], x["sort_key"]))
            for it in items:
                it.pop("sort_key", None)
            return items, "fuseki"
        except Exception:
            _mark_fuseki_unavailable()

    return _local_fetch_all_signs(), "local_rdflib_fallback"


def _local_fetch_all_risk_factors() -> list[dict[str, Any]]:
    cached = _static_cache.get("all_risk_factors")
    if cached is not None:
        return cached
    idx = _get_local_index()
    rf_classes = idx.descendants(idx.NS.RiskFactor)
    rf_top_cats = idx.subclasses.get(idx.NS.RiskFactor, set())
    prefix_rf = f"{BASE_IRI}RF_"
    seen: set[tuple[Any, Any]] = set()
    items: list[dict[str, Any]] = []

    for rf_cls in rf_classes:
        cls_lbl = idx.get_label(rf_cls)
        cat_lbl = "Risk Factor"
        for anc in idx.ancestors_self(rf_cls):
            if anc in rf_top_cats:
                lbl_c = idx.get_label(anc)
                if lbl_c:
                    cat_lbl = lbl_c
                    break
        for rf in idx.instances_of.get(rf_cls, ()):
            if not str(rf).startswith(prefix_rf):
                continue
            key = (rf, rf_cls)
            if key in seen:
                continue
            seen.add(key)
            rf_id = strip_base_iri(str(rf))
            items.append({
                "id": rf_id,
                "class_id": strip_base_iri(str(rf_cls)),
                "label": idx.get_label(rf) or cls_lbl or rf_id,
                "category": cat_lbl,
            })

    items.sort(key=lambda x: (x["category"], x["label"]))
    _static_cache["all_risk_factors"] = items
    return items


def fetch_all_risk_factors() -> tuple[list[dict[str, Any]], str]:
    """Query tunggal yang cepat dan kompatibel penuh dengan Fuseki maupun rdflib."""
    if _should_try_fuseki():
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
        try:
            rows = _run_fuseki_select(query)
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
            return items, "fuseki"
        except Exception:
            _mark_fuseki_unavailable()

    return _local_fetch_all_risk_factors(), "local_rdflib_fallback"


def _local_fetch_all_conditions() -> list[dict[str, Any]]:
    cached = _static_cache.get("all_conditions")
    if cached is not None:
        return cached
    idx = _get_local_index()
    top_cats = idx.subclasses.get(idx.NS.DisabilityCondition, set())
    p_urg = idx.NS.hasUrgency
    items: list[dict[str, Any]] = []

    for cond in idx.disability_conditions:
        cid = strip_base_iri(str(cond))
        lbl = idx.get_label(cond) or cid
        alts = sorted(set(idx.alt_labels.get(cond, ())))
        defn = idx.definitions[cond][0] if idx.definitions.get(cond) else ""

        # Cari kategori induk utama di bawah DisabilityCondition
        parent_lbl = ""
        for p in idx.superclasses.get(cond, ()):
            if p in top_cats:
                parent_lbl = idx.get_label(p)
                if parent_lbl:
                    break
        if not parent_lbl:
            for anc in idx.ancestors_self(cond):
                if anc != cond and anc in top_cats:
                    parent_lbl = idx.get_label(anc)
                    if parent_lbl:
                        break

        urgency = None
        for prop, kind, target in idx.class_restrictions.get(cond, ()):
            if prop == p_urg and kind == "hasValue":
                u_lbl = idx.get_label(target)
                if u_lbl:
                    urgency = u_lbl
                    break

        ext_codes = sorted(set(idx.xrefs.get(cond, ())))
        sign_count = len(idx.condition_core_signs.get(cond, set()) | idx.condition_supp_signs.get(cond, set()))

        items.append({
            "id": cid,
            "label": lbl,
            "alt_labels": alts,
            "definition": defn,
            "urgency": urgency,
            "category": parent_lbl or "Disability Condition",
            "external_codes": ext_codes,
            "sign_count": sign_count,
        })

    items.sort(key=lambda x: (x["category"], x["label"]))
    _static_cache["all_conditions"] = items
    return items


def fetch_all_conditions() -> tuple[list[dict[str, Any]], str]:
    if _should_try_fuseki():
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
        try:
            rows = _run_fuseki_select(query)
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
            return items, "fuseki"
        except Exception:
            _mark_fuseki_unavailable()

    return _local_fetch_all_conditions(), "local_rdflib_fallback"


def _local_fetch_condition_detail(cid: str) -> dict[str, Any] | None:
    cache_key = f"condition_detail:{cid}"
    if cache_key in _static_cache:
        return _static_cache[cache_key]

    idx = _get_local_index()
    cond = idx.NS[cid]
    if idx.OWL.Class not in idx.types_of.get(cond, ()):
        return None

    ancs = idx.ancestors_self(cond)
    p_urg = idx.NS.hasUrgency
    p_legal = idx.NS.hasLegalCategory

    urgency = None
    for node in [cond, *[a for a in ancs if a != cond]]:
        for prop, kind, target in idx.class_restrictions.get(node, ()):
            if prop == p_urg and kind == "hasValue":
                u_lbl = idx.get_label(target)
                if u_lbl:
                    urgency = u_lbl
                    break
        if urgency:
            break

    legal_set: set[str] = set()
    for anc in ancs:
        for prop, kind, target in idx.class_restrictions.get(anc, ()):
            if prop == p_legal and kind == "hasValue":
                l_lbl = idx.get_label(target)
                if l_lbl:
                    legal_set.add(l_lbl)

    def _sign_list(sign_uris: set[Any]) -> list[dict[str, Any]]:
        out = []
        for s_uri in sign_uris:
            code = idx.sign_code.get(s_uri)
            if not code:
                continue
            out.append({
                "code": code,
                "definition": idx.definitions[s_uri][0] if idx.definitions.get(s_uri) else "",
                "is_red_flag": bool(idx.is_red_flag.get(s_uri, False)),
            })
        out.sort(key=lambda x: x["code"])
        return out

    core_signs = _sign_list(idx.condition_core_signs.get(cond, set()))
    supp_signs = _sign_list(idx.condition_supp_signs.get(cond, set()))

    pathway_map = {
        idx.NS.screenedBy: "screening_instruments",
        idx.NS.diagnosedBy: "diagnostic_instruments",
        idx.NS.handledBy: "professionals",
        idx.NS.managedBy: "management_approaches",
        idx.NS.treatedBy: "therapies",
        idx.NS.hasEducationSupport: "education_supports",
        idx.NS.usesAssistiveTech: "assistive_technologies",
        idx.NS.hasRiskFactor: "risk_factors",
        idx.NS.facesChallenge: "challenges",
    }
    p_imp = idx.NS.hasDevelopmentalImpact
    p_dom = idx.NS.affectsDomain
    p_ddx = idx.NS.hasDifferentialDiagnosis
    p_com = idx.NS.hasComorbidity
    p_sec = idx.NS.hasSecondaryCondition

    pathway_sets: dict[str, set[str]] = defaultdict(set)
    ddx_targets: set[Any] = set()
    comorb_targets: set[Any] = set()

    for anc in ancs:
        for prop, kind, target in idx.class_restrictions.get(anc, ()):
            if kind != "someValuesFrom":
                continue
            cat_key = pathway_map.get(prop)
            if cat_key:
                lbl = idx.get_label(target)
                if lbl:
                    pathway_sets[cat_key].add(lbl)
            elif prop == p_imp:
                for imp_prop, imp_kind, imp_target in idx.class_restrictions.get(target, ()):
                    if imp_kind != "someValuesFrom":
                        continue
                    if imp_prop == p_dom:
                        lbl = idx.get_label(imp_target)
                        if lbl:
                            pathway_sets["affected_domains"].add(lbl)
                    elif imp_prop == p_sec and imp_target != cond:
                        comorb_targets.add(imp_target)
            elif prop == p_ddx and target != cond:
                ddx_targets.add(target)
            elif prop == p_com and target != cond:
                comorb_targets.add(target)

    care_pathway = {k: sorted(v) for k, v in pathway_sets.items() if v}

    def _build_rel_list(targets: set[Any]) -> list[dict[str, str]]:
        out = []
        for t in targets:
            tid = strip_base_iri(str(t))
            out.append({
                "id": tid,
                "label": idx.get_label(t) or tid,
                "definition": idx.definitions[t][0] if idx.definitions.get(t) else "",
            })
        out.sort(key=lambda x: x["label"])
        return out

    subconditions = []
    for sub in idx.subclasses.get(cond, ()):
        if sub == idx.NS.StrongSignProfileCondition:
            continue
        sub_id = strip_base_iri(str(sub))
        sub_signs = len(idx.condition_core_signs.get(sub, set()) | idx.condition_supp_signs.get(sub, set()))
        subconditions.append({
            "id": sub_id,
            "label": idx.get_label(sub) or sub_id,
            "definition": idx.definitions[sub][0] if idx.definitions.get(sub) else "",
            "sign_count": sub_signs,
        })
    subconditions.sort(key=lambda x: x["label"])

    detail = {
        "id": cid,
        "label": idx.get_label(cond) or cid,
        "alt_labels": sorted(set(idx.alt_labels.get(cond, ()))),
        "definition": idx.definitions[cond][0] if idx.definitions.get(cond) else "",
        "urgency": urgency,
        "evidence_level": idx.evidence_level.get(cond) or None,
        "golden_period_note": idx.golden_period.get(cond) or None,
        "legal_categories": sorted(legal_set),
        "external_codes": sorted(set(idx.xrefs.get(cond, ()))),
        "external_links": sorted(set(idx.see_also.get(cond, ()))),
        "core_signs": core_signs,
        "supporting_signs": supp_signs,
        "total_signs": len(core_signs) + len(supp_signs),
        "subconditions": subconditions,
        "care_pathway": care_pathway,
        "differential_diagnoses": _build_rel_list(ddx_targets),
        "comorbidities": _build_rel_list(comorb_targets),
    }
    _static_cache[cache_key] = detail
    return detail


def fetch_condition_detail(condition_id: str) -> tuple[dict[str, Any] | None, str]:
    cid = sanitize_local_name(condition_id)
    if _should_try_fuseki():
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
        try:
            rows = _run_fuseki_select(profile_q)
            if not rows:
                return None, "fuseki"
            r = rows[0]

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
            s_rows = _run_fuseki_select(signs_q)
            core_signs, supp_signs = [], []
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
            p_rows = _run_fuseki_select(pathway_q)
            care_pathway: dict[str, list[str]] = {}
            for pr in p_rows:
                care_pathway[pr["cat"]] = sorted(
                    {x.strip() for x in pr.get("items", "").split("||") if x.strip()}
                )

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
            d_rows = _run_fuseki_select(ddx_q)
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

            sub_q = f"""
            SELECT ?sub (SAMPLE(?sLbl) AS ?label) (SAMPLE(?sDef) AS ?definition) (COUNT(DISTINCT ?s) AS ?signCount)
            WHERE {{
              ?sub rdfs:subClassOf :{cid} .
              FILTER(?sub != :{cid} && ?sub != :StrongSignProfileCondition)
              OPTIONAL {{ ?sub rdfs:label ?sLbl . }}
              OPTIONAL {{ ?sub skos:definition ?sDef . }}
              OPTIONAL {{
                ?sub rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ?sp ; owl:hasValue ?s ] .
                FILTER(?sp IN (:hasCoreSign, :hasSupportingSign))
              }}
            }}
            GROUP BY ?sub
            """
            sub_rows = _run_fuseki_select(sub_q)
            subconditions = [
                {
                    "id": strip_base_iri(sr.get("sub")),
                    "label": sr.get("label") or strip_base_iri(sr.get("sub")),
                    "definition": sr.get("definition", ""),
                    "sign_count": int(sr.get("signCount", "0")),
                }
                for sr in sub_rows
            ]
            subconditions.sort(key=lambda x: x["label"])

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
                "subconditions": subconditions,
                "care_pathway": care_pathway,
                "differential_diagnoses": ddx_list,
                "comorbidities": comorb_list,
            }
            return detail, "fuseki"
        except Exception:
            _mark_fuseki_unavailable()

    return _local_fetch_condition_detail(cid), "local_rdflib_fallback"


def _local_fetch_risk_factor_condition_matches(risk_factors: list[str]) -> dict[str, list[str]]:
    clean_rfs = [sanitize_local_name(r) for r in dict.fromkeys(risk_factors or [])]
    if not clean_rfs:
        return {}
    idx = _get_local_index()
    mapping: dict[str, set[str]] = defaultdict(set)
    for rf_name in clean_rfs:
        rf_uri = idx.NS[rf_name]
        rf_lbl = idx.get_label(rf_uri)
        if not rf_lbl:
            continue
        for rf_leaf in idx.types_of.get(rf_uri, ()):
            for rf_cls in idx.ancestors_self(rf_leaf):
                for cond in idx.rf_class_to_conditions.get(rf_cls, ()):
                    mapping[strip_base_iri(str(cond))].add(rf_lbl)
    return {cid: sorted(rfs) for cid, rfs in mapping.items() if rfs}


def _fetch_risk_factor_condition_matches(risk_factors: list[str]) -> dict[str, list[str]]:
    """Cocokkan faktor risiko anak (RF_*) ke kondisi disabilitas melalui relasi hasRiskFactor."""
    clean_rfs = [sanitize_local_name(r) for r in dict.fromkeys(risk_factors or [])]
    if not clean_rfs:
        return {}
    if _should_try_fuseki():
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
        try:
            rows = _run_fuseki_select(query)
            mapping: dict[str, list[str]] = {}
            for r in rows:
                cid = strip_base_iri(r.get("cond"))
                rfs = [x.strip() for x in r.get("matchedRFs", "").split("||") if x.strip()]
                if cid and rfs:
                    mapping[cid] = sorted(set(rfs))
            return mapping
        except Exception:
            _mark_fuseki_unavailable()

    return _local_fetch_risk_factor_condition_matches(clean_rfs)


def _format_scored_conditions(
    cond_entries: list[dict[str, Any]],
    yes_set: set[str],
    maybe_set: set[str],
    sex: str | None,
    rf_matches: dict[str, list[str]],
    limit: int,
) -> list[dict[str, Any]]:
    sex_norm = (sex or "").strip().lower()
    results = []
    for entry in cond_entries:
        cid = entry["cid"]
        if sex_norm in ("male", "sex_male", "laki-laki", "l") and cid in FEMALE_ONLY_CONDITIONS:
            continue
        if sex_norm in ("female", "sex_female", "perempuan", "p") and cid in MALE_ONLY_CONDITIONS:
            continue

        core_hits = entry["core_hits"]
        supp_hits = entry["supp_hits"]

        core_yes = [c for c in core_hits if c in yes_set]
        core_maybe = [c for c in core_hits if c in maybe_set]
        supp_yes = [c for c in supp_hits if c in yes_set]
        supp_maybe = [c for c in supp_hits if c in maybe_set]

        ts = max(1, int(entry["total_signs"]))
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
            "label": entry["label"] or cid,
            "definition": entry["definition"],
            "default_urgency": entry["urgency"] or "Routine",
            "golden_period_note": entry["golden_period_note"] or None,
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
    return results[: int(limit)]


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
    yes_set = set(yes_codes)
    maybe_codes = [
        sanitize_sign_code(c)
        for c in dict.fromkeys(possible_codes or [])
        if sanitize_sign_code(c) not in yes_set
    ]
    maybe_set = set(maybe_codes)
    all_codes = yes_codes + maybe_codes
    if not all_codes:
        return [], "none"

    if _should_try_fuseki():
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
        try:
            rows = _run_fuseki_select(query)
            rf_matches = _fetch_risk_factor_condition_matches(risk_factors or [])
            entries = [
                {
                    "cid": strip_base_iri(r.get("cond")),
                    "label": r.get("label") or "",
                    "definition": r.get("definition", ""),
                    "urgency": r.get("urgency") or "Routine",
                    "golden_period_note": r.get("goldenPeriodNote") or None,
                    "total_signs": int(r.get("totalSigns", "1")),
                    "core_hits": [c.strip() for c in r.get("matchedCoreCodes", "").split(",") if c.strip()],
                    "supp_hits": [c.strip() for c in r.get("matchedSuppCodes", "").split(",") if c.strip()],
                }
                for r in rows
            ]
            return _format_scored_conditions(entries, yes_set, maybe_set, sex, rf_matches, limit), "fuseki"
        except Exception:
            _mark_fuseki_unavailable()

    # Fast-path lokal rdflib in-memory index (<10 ms)
    idx = _get_local_index()
    p_urg = idx.NS.hasUrgency
    matched_core_map: dict[Any, set[str]] = defaultdict(set)
    matched_supp_map: dict[Any, set[str]] = defaultdict(set)

    for code in all_codes:
        for cond, role in idx.code_to_cond_roles.get(code, ()):
            if role == "core":
                matched_core_map[cond].add(code)
            else:
                matched_supp_map[cond].add(code)

    hit_conds = set(matched_core_map.keys()) | set(matched_supp_map.keys())
    rf_matches = _local_fetch_risk_factor_condition_matches(risk_factors or [])
    entries = []
    for cond in hit_conds:
        cid = strip_base_iri(str(cond))
        total_signs = len(idx.condition_core_signs.get(cond, set()) | idx.condition_supp_signs.get(cond, set()))
        urg = "Routine"
        for prop, kind, target in idx.class_restrictions.get(cond, ()):
            if prop == p_urg and kind == "hasValue":
                u_lbl = idx.get_label(target)
                if u_lbl:
                    urg = u_lbl
                    break
        entries.append({
            "cid": cid,
            "label": idx.get_label(cond) or cid,
            "definition": idx.definitions[cond][0] if idx.definitions.get(cond) else "",
            "urgency": urg,
            "golden_period_note": idx.golden_period.get(cond) or None,
            "total_signs": max(1, total_signs),
            "core_hits": sorted(matched_core_map.get(cond, ())),
            "supp_hits": sorted(matched_supp_map.get(cond, ())),
        })

    return _format_scored_conditions(entries, yes_set, maybe_set, sex, rf_matches, limit), "local_rdflib_fallback"


def _local_fetch_referral_pathway(start_professional: str | None) -> list[dict[str, str]]:
    cache_key = f"referrals:{start_professional or ''}"
    if cache_key in _static_cache:
        return _static_cache[cache_key]

    idx = _get_local_index()
    p_ref = idx.NS.refersTo
    if start_professional:
        starts = [idx.NS[sanitize_local_name(start_professional)]]
    else:
        starts = [idx.NS.NurseMidwifePosyanduCadre, idx.NS.Pediatrician]

    items: list[dict[str, Any]] = []
    for asal in starts:
        asal_lbl = idx.get_label(asal)
        if not asal_lbl:
            continue
        t1_nodes = [
            target
            for prop, kind, target in idx.class_restrictions.get(asal, ())
            if prop == p_ref and kind == "someValuesFrom"
        ]
        for t1 in t1_nodes:
            t1_lbl = idx.get_label(t1)
            if not t1_lbl:
                continue
            t2_nodes = [
                (target, idx.get_label(target))
                for prop, kind, target in idx.class_restrictions.get(t1, ())
                if prop == p_ref and kind == "someValuesFrom" and idx.get_label(target)
            ]
            if t2_nodes:
                for t2, t2_lbl in t2_nodes:
                    items.append({
                        "from_id": strip_base_iri(str(asal)),
                        "from_label": asal_lbl,
                        "to_id": strip_base_iri(str(t1)),
                        "to_label": t1_lbl,
                        "next_id": strip_base_iri(str(t2)),
                        "next_label": t2_lbl,
                    })
            else:
                items.append({
                    "from_id": strip_base_iri(str(asal)),
                    "from_label": asal_lbl,
                    "to_id": strip_base_iri(str(t1)),
                    "to_label": t1_lbl,
                    "next_id": None,
                    "next_label": None,
                })

    items.sort(key=lambda x: (x["from_label"], x["to_label"], x["next_label"] or ""))
    _static_cache[cache_key] = items
    return items


def fetch_referral_pathway(start_professional: str | None = None) -> tuple[list[dict[str, str]], str]:
    """Ambil jalur rujukan profesional berjenjang (refersTo) dari faskes primer hingga spesialis/terapis."""
    if start_professional:
        sp = sanitize_local_name(start_professional)
        filter_start = f"VALUES ?asal {{ :{sp} }}"
    else:
        sp = None
        filter_start = "VALUES ?asal { :NurseMidwifePosyanduCadre :Pediatrician }"

    if _should_try_fuseki():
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
        try:
            rows = _run_fuseki_select(query)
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
            return items, "fuseki"
        except Exception:
            _mark_fuseki_unavailable()

    return _local_fetch_referral_pathway(sp), "local_rdflib_fallback"


def _local_fetch_ontology_stats() -> dict[str, int]:
    idx = _get_local_index()
    g = _get_local_graph()
    prefix_web = f"{BASE_IRI}Child_Web_"
    with _GRAPH_LOCK:
        total_triples = len(g)
        child_cases = set(g.subjects(idx.RDF.type, idx.NS.ChildCase))
    user_cases = sum(1 for c in child_cases if str(c).startswith(prefix_web))
    return {
        "total_triples": total_triples,
        "total_conditions": len(idx.disability_conditions),
        "total_signs": len(idx.sign_code),
        "total_child_cases": len(child_cases),
        "total_user_history_cases": user_cases,
        "total_swrl_rules": idx.swrl_rule_count,
    }


def fetch_ontology_stats() -> tuple[dict[str, int], str]:
    """Statistik ringkas isi basis pengetahuan di Fuseki/rdflib untuk dashboard/demo."""
    if _should_try_fuseki():
        q_conds = "SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE { ?c rdfs:subClassOf+ :DisabilityCondition . FILTER(?c != :StrongSignProfileCondition) }"
        q_signs = "SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s :signCode ?code }"
        q_cases = "SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE { ?c a :ChildCase }"
        q_user_cases = f'SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE {{ ?c a :ChildCase . FILTER(STRSTARTS(STR(?c), "{BASE_IRI}Child_Web_")) }}'
        q_swrl = "SELECT (COUNT(DISTINCT ?r) AS ?n) WHERE { ?r a <http://www.w3.org/2003/11/swrl#Imp> }"
        try:
            r_co = _run_fuseki_select(q_conds)
            r_sg = _run_fuseki_select(q_signs)
            r_ca = _run_fuseki_select(q_cases)
            r_uc = _run_fuseki_select(q_user_cases)
            r_sw = _run_fuseki_select(q_swrl)
            r_tr = _run_fuseki_select("SELECT (COUNT(?s) AS ?n) WHERE { ?s ?p ?o }")
            return {
                "total_triples": int(r_tr[0]["n"]) if r_tr else 0,
                "total_conditions": int(r_co[0]["n"]) if r_co else 0,
                "total_signs": int(r_sg[0]["n"]) if r_sg else 0,
                "total_child_cases": int(r_ca[0]["n"]) if r_ca else 0,
                "total_user_history_cases": int(r_uc[0]["n"]) if r_uc else 0,
                "total_swrl_rules": int(r_sw[0]["n"]) if r_sw else 0,
            }, "fuseki"
        except Exception:
            _mark_fuseki_unavailable()

    return _local_fetch_ontology_stats(), "local_rdflib_fallback"


def _local_fetch_followup_signs(cid: str, clean_codes: list[str]) -> list[dict[str, str]]:
    idx = _get_local_index()
    cond = idx.NS[cid]
    obs_set = set(clean_codes)
    rows: list[dict[str, str]] = []
    for role, sign_set in (
        ("core", idx.condition_core_signs.get(cond, set())),
        ("supporting", idx.condition_supp_signs.get(cond, set())),
    ):
        for s_uri in sign_set:
            code = idx.sign_code.get(s_uri)
            if not code or code in obs_set:
                continue
            rows.append({
                "code": code,
                "role": role,
                "definition": idx.definitions[s_uri][0] if idx.definitions.get(s_uri) else "",
            })
    rows.sort(key=lambda x: (x["role"], x["code"]))
    return rows[:6]


def fetch_followup_signs(condition_id: str, observed_codes: list[str]) -> list[dict[str, str]]:
    """Negation-as-failure (FILTER NOT EXISTS): cari gejala inti kondisi yang BELUM dilaporkan orang tua."""
    cid = sanitize_local_name(condition_id)
    clean_codes = [sanitize_sign_code(c) for c in dict.fromkeys(observed_codes)]

    if _should_try_fuseki():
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
        try:
            rows = _run_fuseki_select(query)
            return [
                {"code": r["code"], "role": r["role"], "definition": r.get("definition", "")}
                for r in rows
            ]
        except Exception:
            _mark_fuseki_unavailable()

    return _local_fetch_followup_signs(cid, clean_codes)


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
    supa_ok, supa_err = _supabase_insert_case(case_id, "\n".join(triples))
    if supa_ok:
        storage_mode = f"{storage_mode}+supabase"
    elif supa_err:
        storage_mode = f"{storage_mode} (supabase_err: {supa_err})"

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


def _local_fetch_case_history(only_user_cases: bool = False) -> list[dict[str, Any]]:
    idx = _get_local_index()
    g = _get_local_graph()
    ns = idx.NS
    prefix_web = f"{BASE_IRI}Child_Web_"

    p_cname = ns.childName
    p_rec = ns.recordedAt
    p_sex = ns.hasSex
    p_age = ns.patientAgeMonths
    p_onset = ns.onsetAgeMonths
    p_dur = ns.symptomDurationMonths
    p_gest = ns.gestationalAgeWeeks
    p_set = ns.observedSettingsCount
    p_md = ns.needsMultidisciplinaryReview
    p_sum = ns.caseSummaryNote
    p_def = idx.SKOS.definition
    p_obs = ns.hasObservedSign
    p_rf = ns.childHasRiskFactor
    p_urg = ns.hasUrgency
    p_type = idx.RDF.type
    skip_types = {ns.ChildCase, idx.OWL.NamedIndividual}

    items: list[dict[str, Any]] = []
    supa_ttl = _supabase_fetch_cases_ttl() if _supabase_enabled() else ""
    with _GRAPH_LOCK:
        if supa_ttl:
            try:
                g.parse(data=supa_ttl, format="turtle")
            except Exception:
                pass
        child_nodes = list(set(g.subjects(p_type, ns.ChildCase)))
        for ch in child_nodes:
            ch_str = str(ch)
            if only_user_cases and not ch_str.startswith(prefix_web):
                continue
            cid = strip_base_iri(ch_str)
            cname = None
            rec_at = None
            sex_lbl = None
            age_m = None
            onset_m = None
            dur_m = None
            gest_w = None
            settings_c = None
            needs_md = False
            sum_note = None
            def_note = None
            obs_signs: set[str] = set()
            rfs: set[str] = set()
            urgs: set[str] = set()
            inferred: set[str] = set()

            for p, o in g.predicate_objects(ch):
                if p == p_cname:
                    cname = str(o)
                elif p == p_rec:
                    rec_at = str(o)
                elif p == p_sex:
                    sex_lbl = idx.get_label(o) or strip_base_iri(str(o))
                elif p == p_age:
                    age_m = _safe_int(o)
                elif p == p_onset:
                    onset_m = _safe_int(o)
                elif p == p_dur:
                    dur_m = _safe_int(o)
                elif p == p_gest:
                    gest_w = _safe_int(o)
                elif p == p_set:
                    settings_c = _safe_int(o)
                elif p == p_md:
                    needs_md = str(o).strip().lower() == "true"
                elif p == p_sum:
                    sum_note = str(o)
                elif p == p_def:
                    def_note = str(o)
                elif p == p_obs:
                    code = idx.sign_code.get(o)
                    if code:
                        obs_signs.add(code)
                elif p == p_rf:
                    rl = idx.get_label(o)
                    if rl:
                        rfs.add(rl)
                elif p == p_urg:
                    ul = idx.get_label(o)
                    if ul:
                        urgs.add(ul)
                elif p == p_type and o not in skip_types:
                    cls_name = strip_base_iri(str(o))
                    if cls_name:
                        inferred.add(cls_name)

            items.append({
                "case_id": cid,
                "is_user_case": cid.startswith("Child_Web_"),
                "child_name": cname or cid,
                "recorded_at": rec_at,
                "sex": sex_lbl,
                "age_months": age_m,
                "onset_age_months": onset_m,
                "duration_months": dur_m,
                "gestational_age_weeks": gest_w,
                "settings_count": settings_c,
                "needs_multidisciplinary": needs_md,
                "observed_signs": sorted(obs_signs),
                "risk_factors": sorted(rfs),
                "urgencies": sorted(urgs),
                "inferred_classes": sorted(inferred),
                "summary_note": sum_note or def_note or "",
            })

    items.sort(key=lambda x: (x["recorded_at"] or "", x["case_id"]), reverse=True)
    return items


def fetch_case_history(only_user_cases: bool = False) -> tuple[list[dict[str, Any]], str]:
    """Ambil daftar riwayat ChildCase yang tersimpan di Fuseki/ontologi."""
    if _should_try_fuseki():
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
        try:
            rows = _run_fuseki_select(query)
            items = []
            for r in rows:
                cid = strip_base_iri(r.get("child"))
                items.append({
                    "case_id": cid,
                    "is_user_case": cid.startswith("Child_Web_"),
                    "child_name": r.get("childName") or cid,
                    "recorded_at": r.get("recordedAt") or None,
                    "sex": r.get("sex") or None,
                    "age_months": _safe_int(r.get("ageMonths")),
                    "onset_age_months": _safe_int(r.get("onsetMonths")),
                    "duration_months": _safe_int(r.get("durationMonths")),
                    "gestational_age_weeks": _safe_int(r.get("gestWeeks")),
                    "settings_count": _safe_int(r.get("settings")),
                    "needs_multidisciplinary": r.get("needsMultidisciplinary", "false").lower() == "true",
                    "observed_signs": [x.strip() for x in r.get("observedSigns", "").split(",") if x.strip()],
                    "risk_factors": [x.strip() for x in r.get("riskFactors", "").split(",") if x.strip()],
                    "urgencies": [x.strip() for x in r.get("urgencies", "").split(",") if x.strip()],
                    "inferred_classes": [x.strip() for x in r.get("inferredClasses", "").split(",") if x.strip()],
                    "summary_note": r.get("summaryNote") or r.get("definition") or "",
                })
            items.sort(key=lambda x: (x["recorded_at"] or "", x["case_id"]), reverse=True)
            return items, "fuseki"
        except Exception:
            _mark_fuseki_unavailable()

    return _local_fetch_case_history(only_user_cases=only_user_cases), "local_rdflib_fallback"


def delete_case_from_ontology(case_id: str) -> str:
    """Hapus 1 individual ChildCase dari Fuseki (khusus kasus demo Child_Web_*)."""
    cid = sanitize_local_name(case_id)
    if not cid.startswith("Child_Web_"):
        raise ValueError("Hanya kasus riwayat input pengguna (Child_Web_*) yang boleh dihapus.")
    _supabase_delete_case(cid)
    return run_sparql_update(f"DELETE WHERE {{ :{cid} ?p ?o . }}")


def export_ontology_turtle() -> tuple[str, str]:
    """Unduh seluruh ontologi terbaru (termasuk riwayat anak yang diinput) dalam format Turtle."""
    if _should_try_fuseki():
        try:
            resp = httpx.get(
                DATA_ENDPOINT,
                headers={"Accept": "text/turtle"},
                timeout=15.0,
            )
            resp.raise_for_status()
            _mark_fuseki_available()
            return resp.text, "fuseki"
        except Exception:
            _mark_fuseki_unavailable()

    base_ttl = TTL_PATH.read_text(encoding="utf-8") if TTL_PATH.exists() else ""
    hist_ttl = HISTORY_TTL_PATH.read_text(encoding="utf-8") if HISTORY_TTL_PATH.exists() else ""
    supa_ttl = _supabase_fetch_cases_ttl() if _supabase_enabled() else ""
    extra_parts = []
    for raw in (hist_ttl, supa_ttl):
        if raw:
            body = "\n".join(
                line for line in raw.splitlines() if not line.startswith("@prefix")
            )
            if body.strip():
                extra_parts.append(body)
    if extra_parts:
        return base_ttl + "\n\n# === USER CASE HISTORY ===\n" + "\n".join(extra_parts), "local_files"
    return base_ttl, "local_files"
