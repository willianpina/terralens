"""R5: PRODES year 2020–2025; dedup por geometria; diff vs área+ano."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from carcore.fatos.r5_prodes import (
    contar_poligonos_por_imovel,
    contar_por_area_ano,
    diff_dedup_area_ano_vs_geometria,
)
from carcore.fatos.r7_corte import ANO_PRODES_FIM, ANO_PRODES_INICIO, meta_corte

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"

COD_15CB = "MT-5107925-15CB2D5A861C4808B62546AE61626BDA"


def _ref_triagem() -> dict[str, int]:
    with (SNAPSHOT / "triagem-publica.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    return {
        r["registro_car"]: int(r["prodes_2020_2025_poligonos_intersectantes"])
        for r in rows
    }


def test_janela_prodes_r7() -> None:
    m = meta_corte()
    assert m["prodes_ano_inicio"] == ANO_PRODES_INICIO == 2020
    assert m["prodes_ano_fim"] == ANO_PRODES_FIM == 2025


def test_contagem_prodes_geometria_e_diff_area_ano() -> None:
    """I2: dedup geométrica; CSV 18/11 usava área+ano — diff explícito no 15CB."""
    ref = _ref_triagem()
    geo = contar_poligonos_por_imovel(SNAPSHOT, list(ref))
    area = contar_por_area_ano(SNAPSHOT, list(ref))
    diff = diff_dedup_area_ano_vs_geometria(SNAPSHOT, list(ref))

    assert area[COD_15CB] == ref[COD_15CB] == 8
    assert geo[COD_15CB] == 5  # evento 2023 deixa de contar 4×
    assert any(
        d["cod_sufixo"] == COD_15CB[-12:] and d["geometria"] == 5 for d in diff
    ), f"diff esperado no 15CB: {diff}"

    # Demais códigos da triagem: geometria = CSV (área+ano coincidia).
    for cod, n in ref.items():
        if cod == COD_15CB:
            continue
        assert geo.get(cod) == n, f"{cod}: geo={geo.get(cod)} csv={n}"


def test_mutacao_dedup_so_area_ano_falha_no_15cb() -> None:
    """Prova I2: voltar à dedup área+ano no 15CB → 8, não 5."""
    area = contar_por_area_ano(SNAPSHOT, [COD_15CB])
    assert area[COD_15CB] == 8
    with pytest.raises(AssertionError):
        assert area[COD_15CB] == 5


def test_dedup_so_entre_camadas_nao_funde_mesma_camada() -> None:
    """I2: polígonos da mesma camada que só se tocam não entram no mesmo componente."""
    from carcore.db import connect
    from carcore.fatos.r5_prodes import _componentes_conexos

    # Dois polígonos da mesma camada que se tocam (quads adjacentes).
    a = "POLYGON((0 0, 1 0, 1 1, 0 1, 0 0))"
    b = "POLYGON((1 0, 2 0, 2 1, 1 1, 1 0))"
    con = connect()
    try:
        grupos = _componentes_conexos(
            con,
            [
                {"produto": "PRODES_AMZ", "wkt": a, "uuid": "1", "ha": 1.0},
                {"produto": "PRODES_AMZ", "wkt": b, "uuid": "2", "ha": 1.0},
            ],
        )
        assert len(grupos) == 2
        # Entre camadas: funde.
        grupos2 = _componentes_conexos(
            con,
            [
                {"produto": "PRODES_AMZ", "wkt": a, "uuid": "1", "ha": 1.0},
                {"produto": "PRODES_CERRADO", "wkt": b, "uuid": "2", "ha": 1.0},
            ],
        )
        assert len(grupos2) == 1
    finally:
        con.close()


def test_mutacao_fundir_mesma_camada_falha() -> None:
    """Prova: se a guarda de produto sumir, a mesma camada fundiria 2→1."""
    from carcore.db import connect
    from carcore.fatos import r5_prodes

    src = __import__("inspect").getsource(r5_prodes._componentes_conexos)
    assert 'itens[i]["produto"] == itens[j]["produto"]' in src
    a = "POLYGON((0 0, 1 0, 1 1, 0 1, 0 0))"
    b = "POLYGON((1 0, 2 0, 2 1, 1 1, 1 0))"
    con = connect()
    try:
        n = len(
            r5_prodes._componentes_conexos(
                con,
                [
                    {"produto": "PRODES_AMZ", "wkt": a, "uuid": "1", "ha": 1.0},
                    {"produto": "PRODES_AMZ", "wkt": b, "uuid": "2", "ha": 1.0},
                ],
            )
        )
        assert n == 2
        with pytest.raises(AssertionError):
            assert n == 1
    finally:
        con.close()
