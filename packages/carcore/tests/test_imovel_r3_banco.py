"""I8: R3 materializada no DuckDB na ingestão."""

from __future__ import annotations

from pathlib import Path

from carcore.db import connect

COD_B42 = "MT-5107925-B42AC82FA038429784D951181704FC1A"
COD_7071 = "MT-5107925-7071F85B041742F0ABF96F2B01277937"


def test_imovel_r3_preenchida(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    n = con.execute("SELECT count(*) FROM imovel_r3").fetchone()[0]
    assert n == 2897
    b42 = con.execute(
        "SELECT divergencia_fontes, status, rotulo_escolhido, regra FROM imovel_r3 WHERE cod_imovel = ?",
        [COD_B42],
    ).fetchone()
    assert b42 == (False, "SU", "Analisado, aguardando atendimento a notificação", "R3")
    d7071 = con.execute(
        "SELECT divergencia_fontes FROM imovel_r3 WHERE cod_imovel = ?",
        [COD_7071],
    ).fetchone()
    assert d7071 and d7071[0] is True
    n_div = con.execute(
        "SELECT count(*) FROM imovel_r3 WHERE divergencia_fontes"
    ).fetchone()[0]
    assert n_div == 1
