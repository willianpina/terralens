"""R9: APP a recompor por cod_municipio_ibge."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from carcore.fontes.wfs_sicar import imoveis_por_municipio
from carcore.ingest.pipeline import carregar_imoveis_municipio

COD_SORRISO_IBGE = "5107925"


def imoveis_com_prefixo_outro_municipio(
    imoveis: list[dict[str, Any]],
    cod_municipio_ibge: str,
) -> list[dict[str, Any]]:
    """Imóveis do recorte cujo código CAR não usa o IBGE do município no meio."""
    out: list[dict[str, Any]] = []
    for i in imoveis:
        uf = str(i.get("uf") or "MT")
        esperado = f"{uf}-{cod_municipio_ibge}-"
        if not str(i["cod_imovel"]).startswith(esperado):
            out.append(i)
    return out


def contar_app_recompor(snap_dir: Path, cod_municipio_ibge: str) -> dict[str, Any]:
    """Usa a lista de imóveis do município (R9) ∩ CSV app_recompor_por_imovel."""
    imoveis = carregar_imoveis_municipio(snap_dir, cod_municipio_ibge)
    codigos_mun = {i["cod_imovel"] for i in imoveis}

    csv_path = snap_dir / "wfs" / "app_recompor_por_imovel.csv"
    codigos: set[str] = set()
    feicoes = 0
    with csv_path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            cod = (row.get("cod") or "").strip()
            if cod not in codigos_mun:
                continue
            codigos.add(cod)
            feicoes += int(float(row.get("n") or 0))

    # Conferência com attrs (422 feições + cabeçalho)
    attrs = snap_dir / "wfs" / "app_escadinha_rio_ate_10_sorriso_attrs.txt"
    if attrs.is_file():
        linhas = [
            ln
            for ln in attrs.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.lower().startswith("fid,")
        ]
        # Conta feições cujo cod_imovel está no município
        feicoes_attrs = 0
        for ln in linhas:
            partes = ln.split(",")
            if len(partes) < 2:
                continue
            cod = partes[1].strip()
            if cod in codigos_mun:
                feicoes_attrs += 1
        if feicoes_attrs:
            feicoes = feicoes_attrs

    return {
        "imoveis": len(codigos),
        "feicoes": feicoes,
        "codigos": sorted(codigos),
    }


# Reexport para testes que também podem usar a fonte direta
__all__ = [
    "COD_SORRISO_IBGE",
    "contar_app_recompor",
    "imoveis_com_prefixo_outro_municipio",
    "imoveis_por_municipio",
]
