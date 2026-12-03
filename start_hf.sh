#!/usr/bin/env bash
set -euo pipefail

echo "[HF-Start] Menyalakan Apache Jena Fuseki (TDB2 persistent, dataset /abk) di port 3030..."
/opt/fuseki/fuseki-server \
  --port=3030 \
  --tdb2 \
  --loc=/data/tdb2 \
  --update \
  /abk &

FUSEKI_PID=$!

# Tunggu Fuseki siap merespons ping
echo "[HF-Start] Menunggu Fuseki siap..."
for i in $(seq 1 40); do
  if curl -fsS http://127.0.0.1:3030/\$/ping >/dev/null 2>&1; then
    echo "[HF-Start] Fuseki aktif!"
    break
  fi
  sleep 1
done

# Cek jumlah triple di dataset /abk; jika kosong, otomatis unggah ABK_Ontology.ttl
TRIPLE_COUNT=$(curl -fsS -X POST http://127.0.0.1:3030/abk/sparql \
  -H "Accept: text/csv" \
  --data-urlencode "query=SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }" | tail -n 1 | tr -d '\r\n' || echo "0")

echo "[HF-Start] Jumlah triple saat ini di Fuseki /abk: ${TRIPLE_COUNT}"
if [ "${TRIPLE_COUNT}" = "0" ] || [ -z "${TRIPLE_COUNT}" ]; then
  echo "[HF-Start] Mengunggah /app/ontology/ABK_Ontology.ttl ke Fuseki /abk..."
  curl -fsS -X POST http://127.0.0.1:3030/abk/data \
    -H "Content-Type: text/turtle; charset=utf-8" \
    --data-binary @/app/ontology/ABK_Ontology.ttl
  echo "[HF-Start] Unggah ontologi selesai!"
fi

echo "[HF-Start] Menyalakan FastAPI di port 7860..."
exec uvicorn app:app --host 0.0.0.0 --port 7860
