"""I7: filtro DESMATAMENTO% da R6 — mutação «todas as classes» falha."""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from carcore.db import connect
from carcore.fatos import r6_deter as r6
from carcore.fatos.r4_area import LIMIAR_INTERSECAO_HA, sql_area_ha_utm
from carcore.fatos.r6_deter import DETER_AMZ, contar_alertas_por_imovel
from carcore.fatos.r7_corte import data_corte_deter

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"

# Imóvel real de Sorriso com DETER DEGRADACAO (não DESMATAMENTO) após o corte.
COD_COM_DEGRADACAO = "MT-5107925-70E0D7CEDEA746649E439FA1174B0CC1"


def test_carregar_deter_exige_like_desmatamento() -> None:
    src = inspect.getsource(r6._carregar_deter)
    assert "LIKE 'DESMATAMENTO%'" in src


def test_filtro_exclui_degradacao_em_imovel_real() -> None:
    """Com filtro: 0 alertas DESMATAMENTO*; sem filtro: DEGRADACAO entra."""
    com_filtro = contar_alertas_por_imovel(SNAPSHOT, [COD_COM_DEGRADACAO])
    assert com_filtro[COD_COM_DEGRADACAO] == 0

    corte = data_corte_deter()
    con = connect()
    try:
        con.execute(
            "CREATE TABLE imovel AS SELECT cod_imovel, ST_MakeValid(geom) AS geom "
            "FROM ST_Read(?)",
            [str(SNAPSHOT / "sorriso_imoveis.geojson")],
        )
        con.execute(
            "CREATE TABLE alvo AS SELECT * FROM imovel WHERE cod_imovel = ?",
            [COD_COM_DEGRADACAO],
        )
        area_sql = sql_area_ha_utm(
            "ST_MakeValid(ST_Intersection(a.geom, d.geom))",
            ref_geom_expr="a.geom",
        )
        n_outras = con.execute(
            f"""
            WITH hits AS (
              SELECT ({area_sql}) AS ha
              FROM alvo a
              JOIN (
                SELECT ST_MakeValid(geom) AS geom FROM ST_Read(?)
                WHERE CAST(view_date AS DATE) >= ?
                  AND upper(CAST(classname AS VARCHAR)) NOT LIKE 'DESMATAMENTO%'
              ) d ON ST_Intersects(a.geom, d.geom)
            )
            SELECT count(*) FROM hits WHERE ha > {LIMIAR_INTERSECAO_HA}
            """,
            [str(SNAPSHOT / DETER_AMZ), corte],
        ).fetchone()[0]
    finally:
        con.close()
    assert int(n_outras) >= 1


def test_mutacao_todas_as_classes_quebra_filtro(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Prova I7: carregar sem LIKE DESMATAMENTO% inclui DEGRADACAO."""

    def sem_filtro(con, snap_dir, corte):  # noqa: ANN001
        for nome, produto in (
            (r6.DETER_AMZ, "DETER_AMZ"),
            (r6.DETER_CERRADO, "DETER_CERRADO"),
        ):
            con.execute(
                f"""
                CREATE OR REPLACE TABLE deter_{produto} AS
                SELECT
                  CAST(gid AS VARCHAR) AS gid,
                  CAST(classname AS VARCHAR) AS classname,
                  CAST(view_date AS DATE) AS view_date,
                  ST_MakeValid(geom) AS geom,
                  '{produto}' AS produto
                FROM ST_Read(?)
                WHERE CAST(view_date AS DATE) >= ?
                """,
                [str(Path(snap_dir) / nome), corte],
            )
        con.execute(
            """
            CREATE OR REPLACE TABLE deter AS
            SELECT * FROM deter_DETER_AMZ
            UNION ALL
            SELECT * FROM deter_DETER_CERRADO
            """
        )

    monkeypatch.setattr(r6, "_carregar_deter", sem_filtro)
    mutado = contar_alertas_por_imovel(SNAPSHOT, [COD_COM_DEGRADACAO])
    assert mutado[COD_COM_DEGRADACAO] >= 1
    with pytest.raises(AssertionError):
        assert mutado[COD_COM_DEGRADACAO] == 0
