#!/usr/bin/env bash
# Gera manifest.json + SHA256SUMS a partir de snapshot.json.
# Uso (uma vez, depois commit): scripts/montar_snapshot.sh [AAAA-MM-DD]
# Para conferir sem escrever: scripts/verificar_snapshot.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# Mesmo resolvedor de scripts/make.sh (PY / .venv / py -3.12 / python3).
if [[ -n "${PY:-}" ]]; then
  :
elif [[ -x "${ROOT}/.venv/Scripts/python.exe" ]]; then
  PY="${ROOT}/.venv/Scripts/python.exe"
elif [[ -x "${ROOT}/.venv/bin/python" ]]; then
  PY="${ROOT}/.venv/bin/python"
elif command -v py >/dev/null 2>&1 && py -3.12 -c "import sys" >/dev/null 2>&1; then
  PY="py -3.12"
elif python3 -c "import sys" >/dev/null 2>&1; then
  PY="python3"
else
  PY="python"
fi
if ! $PY -c "import sys" >/dev/null 2>&1; then
  echo "interpretador Python ausente: ${PY}" >&2
  exit 1
fi
SNAP_ID="${1:-2026-11-18}"
SNAP_DIR="${ROOT}/data/snapshots/${SNAP_ID}"

if [[ ! -d "${SNAP_DIR}" ]]; then
  echo "Pasta do snapshot não encontrada: ${SNAP_DIR}" >&2
  exit 1
fi

if [[ ! -f "${SNAP_DIR}/snapshot.json" ]]; then
  echo "snapshot.json ausente em ${SNAP_DIR}" >&2
  exit 1
fi

# Windows Python emite \r\n; sem tr -d '\r' o mapfile deixa \r no path
# (arquivo presente vira "Faltando: campo/imovel.geojson\r").
# shellcheck disable=SC2207
mapfile -t FILES < <($PY - "${SNAP_DIR}" <<'PY' | tr -d '\r'
import json, sys
from pathlib import Path
snap = Path(sys.argv[1])
data = json.loads((snap / "snapshot.json").read_text(encoding="utf-8"))
for rel in data.get("arquivos") or []:
    print(rel)
PY
)

# shellcheck disable=SC2207
mapfile -t FORBIDDEN < <($PY - "${SNAP_DIR}" <<'PY' | tr -d '\r'
import json, sys
from pathlib import Path
snap = Path(sys.argv[1])
data = json.loads((snap / "snapshot.json").read_text(encoding="utf-8"))
for rel in data.get("proibidos") or []:
    print(rel)
PY
)

if [[ "${#FILES[@]}" -eq 0 ]]; then
  echo "snapshot.json sem lista de arquivos" >&2
  exit 1
fi

for bad in "${FORBIDDEN[@]}"; do
  if [[ -e "${SNAP_DIR}/${bad}" ]]; then
    echo "Arquivo proibido no snapshot (LGPD): ${bad}" >&2
    exit 1
  fi
done

cd "${SNAP_DIR}"

missing=0
for f in "${FILES[@]}"; do
  if [[ ! -f "${f}" ]]; then
    echo "Faltando: ${f}" >&2
    missing=1
  fi
done
if [[ "${missing}" -ne 0 ]]; then
  exit 1
fi

: > SHA256SUMS
for f in "${FILES[@]}"; do
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "${f}" >> SHA256SUMS
  else
    openssl dgst -sha256 "${f}" | awk -v file="${f}" '{print $2 "  " file}' >> SHA256SUMS
  fi
done

$PY - "${SNAP_ID}" "${SNAP_DIR}" <<'PY'
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

snap_id = sys.argv[1]
snap_dir = Path(sys.argv[2])
meta = json.loads((snap_dir / "snapshot.json").read_text(encoding="utf-8"))
files = list(meta.get("arquivos") or [])
municipio = meta.get("municipio") or {}
br = ZoneInfo("America/Sao_Paulo")
agora = datetime.now(timezone.utc).astimezone(br)

arquivos = []
for rel in files:
    path = snap_dir / rel
    data = path.read_bytes()
    geom = rel.endswith((".geojson",)) or "geom" in rel.lower()
    arquivos.append({
        "caminho": rel.replace("\\", "/"),
        "sha256": hashlib.sha256(data).hexdigest(),
        "tamanho_bytes": len(data),
        "srid_suposto": 4674 if geom else None,
    })

manifest = {
    "snapshot_id": snap_id,
    "coletado_em": meta.get("coletado_em") or snap_id,
    "fuso": "America/Sao_Paulo",
    "municipio": {
        "nome": municipio.get("nome"),
        "uf": municipio.get("uf"),
        "cod_municipio_ibge": str(municipio.get("cod_municipio_ibge")),
    },
    "srid_padrao_suposto": meta.get("srid_padrao_suposto") or 4674,
    "gerado_em": agora.isoformat(),
    "arquivos": arquivos,
    "proibidos_confirmados_ausentes": list(meta.get("proibidos") or []),
    "nota": (
        "Geometrias sem SRID declarado assumem SIRGAS 2000 / EPSG:4674. "
        "Gerado por montar_snapshot.sh a partir de snapshot.json; "
        "use verificar_snapshot.sh para conferir."
    ),
}

(snap_dir / "manifest.json").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
print(f"OK montar snapshot {snap_id}: {len(arquivos)} arquivos (commit SHA256SUMS + manifest).")
PY
