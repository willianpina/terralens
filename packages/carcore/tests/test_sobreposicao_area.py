"""I6: area_de_conflito carregada com nomes exatos do CSV."""

from __future__ import annotations

from pathlib import Path

from carcore.db import connect

COD_B42 = "MT-5107925-B42AC82FA038429784D951181704FC1A"
COD_BAFA = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"


def test_areas_referencia_triagem(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    n_com_area = con.execute(
        "SELECT count(*) FROM sobreposicao WHERE area_conflito_ha IS NOT NULL"
    ).fetchone()[0]
    assert n_com_area == 816, f"esperado 816 áreas; obtido {n_com_area}"

    b42 = con.execute(
        """
        SELECT area_conflito_ha FROM sobreposicao
        WHERE registro_car = ? AND origem = 'TERRAS DA UNIÃO'
        """,
        [COD_B42],
    ).fetchone()
    assert b42 and abs(float(b42[0]) - 86.5891) < 1e-6

    bafa = con.execute(
        """
        SELECT area_conflito_ha FROM sobreposicao
        WHERE registro_car = ? AND origem = 'ASSENTAMENTOS'
        """,
        [COD_BAFA],
    ).fetchone()
    assert bafa and abs(float(bafa[0]) - 7244.0507) < 1e-4
