"""imovel_fato materializada no ingest: município inteiro + lote da triagem."""

from __future__ import annotations

import csv
from pathlib import Path

from carcore.db import connect
from carcore.fatos.imovel_fato import fatos_triagem
from carcore.fatos.r11_ausente import valor_r11

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"
COD_MUNICIPIO = "5107925"

# Mesmos tipos que materializar_imovel_fato grava a partir de fatos_triagem.
TIPOS_TRIAGEM_LN = (
    "condicao_wfs",
    "situacao_wfs",
    "sobreposicoes_csv",
    "embargo_sicar_area_ha",
    "termos_ibama_relacao_geometrica",
    "termos_ibama_localizacao_aproximada",
    "prodes_2020_2025_poligonos_intersectantes",
    "deter_2024_2026_desmatamento_intersectante",
    "app_a_recompor_ha",
    "data_corte_usada",
)


def _codigos_triagem() -> list[str]:
    with (SNAPSHOT / "triagem-publica.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        return [row["registro_car"] for row in csv.DictReader(f, delimiter=";")]


def _valor_esperado_no_banco(linha: dict[str, str], tipo: str) -> str:
    """Espelha o mapeamento em materializar_imovel_fato (sem R13/T-12)."""
    if tipo == "condicao_wfs":
        return str(linha["condicao_wfs"])
    if tipo == "situacao_wfs":
        return str(linha["situacao_wfs"])
    if tipo == "sobreposicoes_csv":
        return str(valor_r11(linha["sobreposicoes_csv"] or None))
    if tipo == "embargo_sicar_area_ha":
        return str(linha["embargo_sicar_area_ha"])
    if tipo == "termos_ibama_relacao_geometrica":
        return str(
            valor_r11(linha["termos_ibama_relacao_geometrica"] or None)
        )
    if tipo == "termos_ibama_localizacao_aproximada":
        return str(
            valor_r11(linha.get("termos_ibama_localizacao_aproximada") or None)
        )
    if tipo == "prodes_2020_2025_poligonos_intersectantes":
        return str(linha["prodes_2020_2025_poligonos_intersectantes"])
    if tipo == "deter_2024_2026_desmatamento_intersectante":
        return str(linha["deter_2024_2026_desmatamento_intersectante"])
    if tipo == "app_a_recompor_ha":
        return str(linha["app_a_recompor_ha"])
    if tipo == "data_corte_usada":
        return str(linha["data_corte_usada"])
    raise AssertionError(f"tipo não mapeado: {tipo}")


def test_imovel_fato_sete_codigos_apos_ingest(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    n_imovel = con.execute(
        "SELECT count(*) FROM imovel WHERE cod_municipio_ibge = ?",
        [COD_MUNICIPIO],
    ).fetchone()[0]
    n_fato = con.execute(
        "SELECT count(DISTINCT cod_imovel) FROM imovel_fato"
    ).fetchone()[0]
    assert n_fato == n_imovel
    assert n_imovel == 2897

    codigos = _codigos_triagem()
    assert len(codigos) == 7
    esperado_ln = {r["registro_car"]: r for r in fatos_triagem(SNAPSHOT, codigos)}

    diffs: list[str] = []
    for cod in codigos:
        presente = con.execute(
            "SELECT 1 FROM imovel_fato WHERE cod_imovel = ? LIMIT 1", [cod]
        ).fetchone()
        if not presente:
            diffs.append(f"{cod}: ausente em imovel_fato")
            continue
        ln = esperado_ln[cod]
        for tipo in TIPOS_TRIAGEM_LN:
            row = con.execute(
                """
                SELECT valor FROM imovel_fato
                WHERE cod_imovel = ? AND tipo_fato = ?
                """,
                [cod, tipo],
            ).fetchone()
            if row is None:
                diffs.append(f"{cod} {tipo}: sem linha no banco")
                continue
            esp = _valor_esperado_no_banco(ln, tipo)
            if str(row[0]) != esp:
                diffs.append(
                    f"{cod} {tipo}: banco={row[0]!r} esperado={esp!r}"
                )
    assert not diffs, (
        "Diff imovel_fato (triagem × ingest):\n"
        + "\n".join(f"  {d}" for d in diffs)
    )
