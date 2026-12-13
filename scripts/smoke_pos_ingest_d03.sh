#!/usr/bin/env bash
# Verificação mínima pós-ingestão D03 (cartões + T-12). Ver docs/publicar.md.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DB="${TERRALENS_DUCKDB_PATH:-$ROOT/data/duckdb/carcore-2026-11-18.duckdb}"
export PYTHONPATH="${ROOT}/packages/carcore:${ROOT}/services/api"

if [[ ! -f "$DB" ]]; then
  echo "DuckDB não encontrado: $DB" >&2
  exit 1
fi

python - "$DB" <<'PY'
import json
import sys

import duckdb

db = sys.argv[1]
con = duckdb.connect(db, read_only=True)
n_mb = con.execute(
    "SELECT COUNT(*) FROM imovel_fato WHERE tipo_fato='alertas_mapbiomas_validados'"
).fetchone()[0]
n_ag = con.execute(
    "SELECT COUNT(*) FROM municipio_painel_agregado WHERE cod_municipio_ibge='5107925'"
).fetchone()[0]
row = con.execute(
    "SELECT payload FROM municipio_painel_agregado "
    "WHERE cod_municipio_ibge='5107925' ORDER BY snapshot_id DESC LIMIT 1"
).fetchone()
con.close()
print(f"imovel_fato alertas_mapbiomas_validados: {n_mb}")
print(f"municipio_painel_agregado linhas (5107925): {n_ag}")
if not row:
    raise SystemExit("sem municipio_painel_agregado para Sorriso")
painel = json.loads(row[0])
print(
    "ibama.termos={} deter.alertas={} prodes.ha={}".format(
        painel["ibama"]["termos"],
        painel["deter_2026"]["alertas"],
        painel["prodes_2025"]["area_ha_no_limite"],
    )
)
PY

echo "smoke_pos_ingest_d03: OK"