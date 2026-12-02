"""imovel_fato materializada no ingest para os 7 códigos da triagem."""

from __future__ import annotations

from pathlib import Path

from carcore.db import connect

COD_BAFA = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"


def test_imovel_fato_sete_codigos_apos_ingest(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    n_cod = con.execute(
        "SELECT count(DISTINCT cod_imovel) FROM imovel_fato"
    ).fetchone()[0]
    assert n_cod == 7
    rel = con.execute(
        """
        SELECT valor FROM imovel_fato
        WHERE cod_imovel = ? AND tipo_fato = 'termos_ibama_relacao_geometrica'
        """,
        [COD_BAFA],
    ).fetchone()[0]
    assert rel == "739613-E ponto"
    aprox = con.execute(
        """
        SELECT valor FROM imovel_fato
        WHERE cod_imovel = ? AND tipo_fato = 'termos_ibama_localizacao_aproximada'
        """,
        [COD_BAFA],
    ).fetchone()[0]
    assert aprox == "305451-C localização aproximada"
    corte = con.execute(
        """
        SELECT DISTINCT valor FROM imovel_fato
        WHERE tipo_fato = 'data_corte_usada'
        """
    ).fetchone()[0]
    assert corte == "2024-01-01"
