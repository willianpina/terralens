#!/usr/bin/env bash
# Verifica o snapshot SEM escrever nada.
# Uso: scripts/verificar_snapshot.sh [AAAA-MM-DD|caminho/absoluto/do/snapshot]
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
ARG="${1:-2026-11-18}"

if [[ -d "${ARG}" ]]; then
  SNAP_DIR="$(cd "${ARG}" && pwd)"
else
  SNAP_DIR="${ROOT}/data/snapshots/${ARG}"
fi

if [[ ! -d "${SNAP_DIR}" ]]; then
  echo "Pasta do snapshot não encontrada: ${SNAP_DIR}" >&2
  exit 1
fi

if [[ ! -f "${SNAP_DIR}/snapshot.json" ]]; then
  echo "snapshot.json ausente em ${SNAP_DIR}" >&2
  exit 1
fi

if [[ ! -f "${SNAP_DIR}/SHA256SUMS" ]]; then
  echo "SHA256SUMS ausente em ${SNAP_DIR}" >&2
  exit 1
fi

if [[ ! -f "${SNAP_DIR}/manifest.json" ]]; then
  echo "manifest.json ausente em ${SNAP_DIR}" >&2
  exit 1
fi

# Confere lista de snapshot.json × SHA256SUMS × arquivos presentes (só leitura).
$PY - "${SNAP_DIR}" <<'PY'
import json
import sys
from pathlib import Path

snap = Path(sys.argv[1])
meta = json.loads((snap / "snapshot.json").read_text(encoding="utf-8"))
esperados = [str(x).replace("\\", "/") for x in (meta.get("arquivos") or [])]
if not esperados:
    print("snapshot.json sem lista de arquivos", file=sys.stderr)
    sys.exit(1)

sums_files: list[str] = []
for line in (snap / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    parts = line.split()
    if len(parts) < 2:
        continue
    # formato: HASH  path  ou HASH *path
    rel = parts[-1].lstrip("*").replace("\\", "/")
    sums_files.append(rel)

erros: list[str] = []
if set(esperados) != set(sums_files):
    so_json = sorted(set(esperados) - set(sums_files))
    so_sums = sorted(set(sums_files) - set(esperados))
    if so_json:
        erros.append(f"em snapshot.json e ausentes no SHA256SUMS: {so_json}")
    if so_sums:
        erros.append(f"em SHA256SUMS e ausentes no snapshot.json: {so_sums}")

for rel in esperados:
    if not (snap / rel).is_file():
        erros.append(f"faltando arquivo listado: {rel}")

for bad in meta.get("proibidos") or []:
    if (snap / bad).exists():
        erros.append(f"arquivo proibido presente: {bad}")

mun = meta.get("municipio") or {}
manifest = json.loads((snap / "manifest.json").read_text(encoding="utf-8"))
mun_m = manifest.get("municipio") or {}
for chave in ("nome", "uf", "cod_municipio_ibge"):
    a = str(mun.get(chave) or "")
    b = str(mun_m.get(chave) or "")
    if a and b and a != b:
        erros.append(f"municipio.{chave}: snapshot.json={a!r} manifest={b!r}")

if erros:
    print("Lista do snapshot diverge:", file=sys.stderr)
    for e in erros:
        print(f"  {e}", file=sys.stderr)
    sys.exit(1)
print(f"OK lista snapshot.json: {len(esperados)} arquivos")
PY

# Só leitura: confere hashes commitados.
(
  cd "${SNAP_DIR}"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum -c SHA256SUMS
  else
    # Fallback (Git Bash): openssl. tr -d '\r' evita path com CR (Windows).
    while read -r hash _ file; do
      [[ -z "${hash}" || "${hash}" =~ ^# ]] && continue
      got="$(openssl dgst -sha256 "${file}" | awk '{print $2}')"
      if [[ "${got}" != "${hash}" ]]; then
        echo "${file}: FAILED" >&2
        exit 1
      fi
      echo "${file}: OK"
    done < <(tr -d '\r' < SHA256SUMS)
  fi
)

# Compara sha256 do manifest com os arquivos (sem regravar).
$PY - "${SNAP_DIR}" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

snap = Path(sys.argv[1])
manifest = json.loads((snap / "manifest.json").read_text(encoding="utf-8"))
erros = []
for arq in manifest.get("arquivos") or []:
    rel = arq["caminho"]
    path = snap / rel
    if not path.is_file():
        erros.append(f"faltando: {rel}")
        continue
    dig = hashlib.sha256(path.read_bytes()).hexdigest()
    if dig != arq.get("sha256"):
        erros.append(f"{rel}: manifest={arq.get('sha256')} arquivo={dig}")
    tamanho = path.stat().st_size
    if arq.get("tamanho_bytes") is not None and tamanho != arq["tamanho_bytes"]:
        erros.append(f"{rel}: tamanho manifest={arq['tamanho_bytes']} arquivo={tamanho}")
if erros:
    print("Manifest diverge dos arquivos:", file=sys.stderr)
    for e in erros:
        print(f"  {e}", file=sys.stderr)
    sys.exit(1)
print(f"OK verificar: {snap.name} ({len(manifest.get('arquivos') or [])} arquivos)")
PY
