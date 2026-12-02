"""Referências do plano §8.6 após ingestão."""

from __future__ import annotations

from pathlib import Path

import pytest

from carcore.db import assert_duckdb_version, connect

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"

CONDICOES_ESPERADAS = {
    "Aguardando análise": 1138,
    "Analisado, aguardando regularização ambiental (Lei nº 12.651/2012)": 893,
    "Analisado, em conformidade com a Lei nº 12.651/2012": 346,
    "Analisado, aguardando atendimento a notificação": 229,
    "Cancelado por decisão administrativa": 202,
    "Em análise": 62,
    "Analisado, em regularização ambiental (Lei nº 12.651/2012)": 21,
    "Cancelado por decisão judicial": 6,
}


def test_duckdb_versao_e_geometry_always_xy(duckdb_path: Path) -> None:
    assert assert_duckdb_version() == "1.5.0"
    con = connect(duckdb_path, read_only=True)
    val = con.execute("SELECT current_setting('geometry_always_xy')").fetchone()
    assert val and str(val[0]).lower() in {"true", "1", "t"}


def test_2897_imoveis_e_contagens_por_condicao(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    n = con.execute(
        "SELECT count(*) FROM imovel WHERE cod_municipio_ibge = '5107925'"
    ).fetchone()[0]
    assert n == 2897
    rows = con.execute(
        "SELECT condicao, count(*) FROM imovel GROUP BY 1 ORDER BY 2 DESC"
    ).fetchall()
    obtido = {c: int(q) for c, q in rows}
    if obtido != CONDICOES_ESPERADAS:
        pytest.fail(
            "Contagens por condição divergem.\n"
            f"esperado={CONDICOES_ESPERADAS}\nobtido={obtido}"
        )


def test_sete_prefixos_outros_presentes(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    n = con.execute(
        """
        SELECT count(*) FROM imovel
        WHERE cod_municipio_ibge = '5107925'
          AND cod_imovel NOT LIKE 'MT-5107925-%'
        """
    ).fetchone()[0]
    assert n == 7


# Cálculo geométrico da área: ver test_area_poligono_r4.py (I13).
