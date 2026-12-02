#!/usr/bin/env bash
# Wrapper para rodar alvos do Makefile sem GNU make (Git Bash / CI).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TARGET="${1:-test}"
cd "${ROOT}"

# PY explícito (env) tem prioridade. Sem isso: .venv → py -3.12 → python.
# (Antes: py -3.12 sobrescrevia PY e engolia o .venv no Windows.)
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

# Evita stdout engolido por buffer cheio em pipes / Git Bash no Windows.
export PYTHONUNBUFFERED=1
export PYTHONIOENCODING="${PYTHONIOENCODING:-utf-8}"

SNAP_ID="${SNAP_ID:-2026-11-18}"
SNAP="${ROOT}/data/snapshots/${SNAP_ID}"
# CAMPO_ID opcional: pasta data/snapshots/<CAMPO_ID> com subpasta campo/
CAMPO_ID="${CAMPO_ID:-}"
# MAPBIOMAS_ID opcional: pasta data/snapshots/<MAPBIOMAS_ID> (snapshot R13 congelado)
MAPBIOMAS_ID="${MAPBIOMAS_ID:-}"

case "${TARGET}" in
  snapshot-verificar)
    bash "${ROOT}/scripts/verificar_snapshot.sh" "${SNAP_ID}"
    ;;
  ingest)
    CAMPO_ARGS=()
    if [[ -n "${CAMPO_ID}" ]]; then
      CAMPO_ARGS=(--campo "${ROOT}/data/snapshots/${CAMPO_ID}")
    fi
    MAPBIOMAS_ARGS=()
    if [[ -n "${MAPBIOMAS_ID}" ]]; then
      MAPBIOMAS_ARGS=(--mapbiomas "${ROOT}/data/snapshots/${MAPBIOMAS_ID}")
    fi
    # Banner imediato (a ingestão municipal é longa; o resumo só sai no fim).
    if [[ -n "${CAMPO_ID}" ]]; then
      echo "Ingest: snapshot=${SNAP_ID} saida=${ROOT}/data/duckdb campo=${CAMPO_ID}"
    else
      echo "Ingest: snapshot=${SNAP_ID} saida=${ROOT}/data/duckdb"
    fi
    # Sem redirecionar stdout/stderr — o resumo do CLI precisa aparecer.
    (cd "${ROOT}/packages/carcore" && ${PY} -m carcore.cli ingest "${SNAP}" --saida "${ROOT}/data/duckdb" "${CAMPO_ARGS[@]}" "${MAPBIOMAS_ARGS[@]}")
    ;;
  textos)
    (cd "${ROOT}" && ${PY} -m carcore.cli textos build)
    ;;
  test)
    (cd "${ROOT}/packages/carcore" && ${PY} -m pytest -q)
    ;;
  lint)
    (cd "${ROOT}/packages/carcore" && ${PY} -m ruff check carcore tests)
    ;;
  *)
    echo "Alvos: snapshot-verificar | ingest | textos | test | lint" >&2
    exit 1
    ;;
esac
