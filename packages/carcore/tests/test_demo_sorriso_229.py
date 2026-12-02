"""Contagem real de Sorriso aguardando notificação no snapshot (18/11 = 229)."""

from __future__ import annotations

from pathlib import Path

from carcore.db import connect

CONDICAO = "Analisado, aguardando atendimento a notificação"


def test_sorriso_aguardando_notificacao_229_no_duckdb(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    n = con.execute(
        "SELECT count(*) FROM imovel "
        "WHERE cod_municipio_ibge = '5107925' AND condicao = ?",
        [CONDICAO],
    ).fetchone()[0]
    assert n == 229
