"""IBAMA: só colunas da lista permitida (LGPD)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

COLUNAS_PERMITIDAS = (
    "NUM_TAD",
    "SER_TAD",
    "DAT_EMBARGO",
    "SIT_CANCELADO",
    "SIT_DESEMBARGO",
    "DAT_DESEMBARGO",
    "COD_MUNICIPIO",
    "UF",
    "QTD_AREA_EMBARGADA",
    "TIPO_AREA",
    "GEOM_AREA_EMBARGADA",
    "NUM_LATITUDE_TAD",
    "NUM_LONGITUDE_TAD",
)


def _extrair_registros(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [r for r in data if isinstance(r, dict)]
    if isinstance(data, dict):
        for chave in ("registros", "data", "items", "embargos"):
            if isinstance(data.get(chave), list):
                return [r for r in data[chave] if isinstance(r, dict)]
        # dict indexado
        vals = list(data.values())
        if vals and all(isinstance(v, dict) for v in vals):
            return vals  # type: ignore[return-value]
    raise ValueError("Formato JSON do IBAMA não reconhecido")


def ler_embargos(
    snap_dir: Path,
    arquivo: str = "ibama_embargos_sorriso_lista_permitida.json",
) -> list[dict[str, Any]]:
    path = snap_dir / arquivo
    data = json.loads(path.read_text(encoding="utf-8"))
    registros = _extrair_registros(data)
    limpos: list[dict[str, Any]] = []
    for reg in registros:
        extras = [k for k in reg if k not in COLUNAS_PERMITIDAS]
        if extras:
            raise ValueError(
                f"Colunas IBAMA não permitidas (LGPD): {sorted(extras)}"
            )
        limpos.append({k: reg.get(k) for k in COLUNAS_PERMITIDAS})
    return limpos
